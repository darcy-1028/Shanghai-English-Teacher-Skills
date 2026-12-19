#!/usr/bin/env python3
"""Machine-check content coverage and DOCX structure for analysis output."""
import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

from docx import Document

from table_layout import answer_table_errors

FORBIDDEN = ("根据上下文可知", "放回原文检查语义", "详见原卷对应句", "选项与上下文形成闭合", "答案：—")


def doc_text(path):
    doc = Document(path)
    parts = [p.text for p in doc.paragraphs]
    parts.extend(cell.text for table in doc.tables for row in table.rows for cell in row.cells)
    return "\n".join(parts)


def teaching_checks(data, doc, errors):
    from render_analysis_docx import prepare, spans, COLORS
    from docx.oxml.ns import qn
    paras = doc.paragraphs
    positions = {p.text:i for i,p in enumerate(paras)}
    for sec in data["sections"]:
        comp = sec.get("comparison")
        roles = set()
        for raw in sec.get("items", []):
            try:
                item = prepare(raw, sec)
            except ValueError as exc:
                errors.append(str(exc))
                continue
            n = item["number"]
            index = positions.get(f"{n}. 答案：{item['answer']}")
            if index is None:
                errors.append(f"{n} 答案行不匹配")
                continue
            if not paras[index].paragraph_format.keep_with_next:
                errors.append(f"{n} 答案行未与解析相连")
            if "prompt" in item:
                if (not re.search("[一-鿿]", item["prompt"]) or not index
                        or paras[index-1].text != "原题："+item["prompt"]
                        or not paras[index-1].paragraph_format.keep_with_next):
                    errors.append(f"{n} 中文原题未完整单列在答案前")
            if "breakdown" in item:
                arr = item["breakdown"]
                if (not isinstance(arr, list) or len(arr)!=3 or
                    any(not isinstance(v,str) or not v.strip() or label+"："+v not in positions
                        for label,v in zip(("主干","层次","回扣设空"),arr))):
                    errors.append(f"{n} 长句拆解缺项")
            for pair in item.get("key_sentences", []):
                if not isinstance(pair,dict):
                    continue
                marks = pair.get("marks", {})
                roles.update(marks)
                try:
                    ranges = spans(pair.get("english",""),marks)
                except ValueError as exc:
                    errors.append(f"{n} {exc}")
                    continue
                if ranges:
                    line = "关键句：" + pair["english"]
                    p = next((p for p in paras[index:] if p.text == line), None)
                    for a,b,role in ranges:
                        if p is None or not any(r.text==pair["english"][a:b] and
                            r._r.xpath("./w:rPr/w:shd/@w:fill")==[COLORS[role]] for r in p.runs):
                            errors.append(f"{n} 证据标色与原句不符")
        if comp is not None:
            ex = comp.get("examples", [])
            if (len(sec["items"])<2 or not comp.get("reason","").strip()
                or "易混辨析："+comp["reason"] not in positions or roles!=set(COLORS)):
                errors.append("易混题组需有多题、两色原句依据及排除理由")
            if len(set(x.get("english","") for x in ex))<2 or any(
                not x.get("english") or not x.get("chinese") or
                "对比例句："+x["english"] not in positions or "辨析："+x["chinese"] not in positions for x in ex):
                errors.append("易混组需要至少两条不同的中英对比例句")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("content", type=Path)
    parser.add_argument("docx", type=Path)
    args = parser.parse_args()
    data = json.loads(args.content.read_text(encoding="utf-8"))
    errors, warnings = [], []
    text = doc_text(args.docx)
    document = Document(args.docx)
    teaching_checks(data, document, errors)
    if data.get("quick_answers"):
        if not document.tables:
            errors.append("missing quick-answer table")
        else:
            errors.extend(answer_table_errors(document.tables[0], document.sections[0]))
    items = [item for section in data.get("sections", []) for item in section.get("items", [])]
    if data.get("document_kind") == "main":
        blocks = {}
        current = []
        for para in document.paragraphs:
            match = re.match(r"^(.+?)\. 答案：", para.text)
            if match:
                current = blocks.setdefault(match[1], [])
            current.append(para.text)
        for sec in data["sections"]:
            heading = sec.get("heading", "")
            kind = sec.get("kind", "")
            entries = sec.get("items", [])
            needs_pairs = kind in {"grammar","vocabulary","cloze","reading","six-choice","summary"} or re.search(
                r"语法|选词|完形|阅读|六选四|概要|grammar|vocabulary|cloze|reading|summary", heading, re.I)
            if entries and needs_pairs and not any(i.get("key_sentences") for i in entries):
                errors.append(f"{heading} 缺少关键句中英对照")
            for item in entries:
                n = str(item["number"])
                body = "\n".join(blocks.get(n, []))
                grammar = item.get("kind", kind) == "grammar" or (
                    not item.get("kind", kind) and re.search(r"语法填空|^grammar$", heading.strip(), re.I))
                if grammar and "collocations" not in item:
                    errors.append(f"{n} 未判断固定搭配考点")
                for key, fields in (("key_sentences", ("english","chinese")),
                                    ("collocations", ("pattern","meaning","reason"))):
                    rows = item.get(key, [])
                    if not isinstance(rows, list):
                        errors.append(f"{n} {key} 应为数组")
                        continue
                    for row in rows:
                        if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k].strip() for k in fields):
                            errors.append(f"{n} {key} 字段不完整")
                            continue
                        a, b, *rest = [row[k] for k in fields]
                        expected = (f"关键句：{a}\n句意：{b}" if not rest else
                                    f"固定搭配：{a}（{b}）。{rest[0]}")
                        if not re.search("[a-zA-Z]", a) or not re.search("[一-鿿]", b) or expected not in body:
                            errors.append(f"{n} {key} 缺少中英内容或未在对应题目中完整呈现")
    seen = set()
    for item in items:
        number, answer = str(item.get("number", "")).strip(), str(item.get("answer", "")).strip()
        if not number or not answer or not str(item.get("analysis", "")).strip():
            errors.append(f"incomplete item: {number or '<unnumbered>'}")
        if number in seen:
            errors.append(f"duplicate item number: {number}")
        seen.add(number)
        if number and f"{number}. 答案：" not in text:
            errors.append(f"missing item in DOCX: {number}")
        if answer and answer not in text:
            errors.append(f"missing answer in DOCX: {number}={answer}")
    for phrase in FORBIDDEN:
        if phrase in text or phrase in json.dumps(data, ensure_ascii=False):
            errors.append(f"forbidden filler: {phrase}")
    if data.get("document_kind") == "main" and any("听力" in s.get("heading", "") for s in data.get("sections", [])):
        errors.append("listening section leaked into main document")
    detailed = {str(i["number"]): str(i["answer"]).strip() for i in items if i.get("number") and i.get("answer")}
    for entry in data.get("quick_answers", []):
        for num, ans in re.findall(r"(\d+)\s*[:：\-]\s*([^,，;；\s]+)", str(entry.get("value", ""))):
            if num in detailed and detailed[num].casefold() != ans.strip().casefold():
                errors.append(f"quick/detail mismatch: {num} ({ans} != {detailed[num]})")
    with zipfile.ZipFile(args.docx) as zf:
        xml = zf.read("word/document.xml").decode("utf-8")
        if "w:trHeight" in xml:
            warnings.append("fixed table row height found")
    result = {"ok": not errors, "errors": errors, "warnings": warnings, "items_checked": len(items)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if not errors else 1)


if __name__ == "__main__":
    main()

