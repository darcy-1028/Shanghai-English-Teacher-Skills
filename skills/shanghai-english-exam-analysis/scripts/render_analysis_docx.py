#!/usr/bin/env python3
"""Render a Shanghai English exam analysis DOCX from compact JSON."""
import argparse
import re
import json
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from table_layout import configure_answer_table

BLUE = "1F4E78"
LIGHT_BLUE = "D9EAF7"
TEXT = RGBColor(31, 31, 31)


def set_fonts(run, size=10.5, bold=False, color=None):
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Songti SC")
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = RGBColor.from_string(color) if color else TEXT


def shade(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def repeat_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    tr_pr.append(el)


def keep_row(row):
    tr_pr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:cantSplit")
    tr_pr.append(el)


def add_page_field(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    begin, instr, end = OxmlElement("w:fldChar"), OxmlElement("w:instrText"), OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instr, end])
    set_fonts(run, 9, color="666666")


COLORS = {"clue": "DDF0E6", "contrast": "FFF0B7"}


def prepare(item, section):
    """Support legacy translations with the original prompt before a full-width space."""
    kind = item.get("kind") or section.get("kind")
    translation = kind == "translation" or (not kind and re.search("翻译|translation", section["heading"], re.I))
    if translation and not item.get("prompt"):
        prompt, sep, rest = item["analysis"].partition("　")
        if sep and rest.strip() and re.search(r"[一-鿿].*[（(].*[a-zA-Z].*[）)]$", prompt):
            return dict(item, prompt=prompt, analysis=rest)
        raise ValueError(f"{item['number']} 翻译题缺少中文原题 prompt，请从原卷补齐")
    return item


def spans(text, marks):
    found = []
    for role, terms in marks.items():
        if role not in COLORS or not isinstance(terms, list) or not terms:
            raise ValueError("高亮必须为 clue 或 contrast 的非空短语列表")
        for term in terms:
            if not isinstance(term, str) or not term.strip() or text.count(term) != 1:
                raise ValueError(f"高亮必须在本句唯一定位，请核对或延长短语：{term}")
            start = text.index(term)
            found.append((start, start + len(term), role))
    found.sort()
    if any(x[1] > y[0] for x, y in zip(found, found[1:])):
        raise ValueError("高亮范围重叠")
    return found


def together(paras):
    for i, para in enumerate(paras):
        para.paragraph_format.keep_together = True
        para.paragraph_format.keep_with_next = i < len(paras) - 1


def add_label_paragraph(doc, label, value, marks=None):
    if value is None or value == "" or value == []:
        return
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2.5)
    p.paragraph_format.line_spacing = Pt(16)
    r = p.add_run(f"{label}：")
    set_fonts(r, 10.5, True, BLUE)
    text = "；".join(value) if isinstance(value, list) else str(value)
    cursor = 0
    for start, end, role in spans(text, marks or {}):
        if cursor < start:
            set_fonts(p.add_run(text[cursor:start]), 10.5)
        run = p.add_run(text[start:end])
        set_fonts(run, 10.5, True, BLUE)
        shade_run = OxmlElement("w:shd")
        shade_run.set(qn("w:val"), "clear")
        shade_run.set(qn("w:fill"), COLORS[role])
        run._r.get_or_add_rPr().append(shade_run)
        cursor = end
    if cursor < len(text):
        set_fonts(p.add_run(text[cursor:]), 10.5)


def configure(doc):
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(1.55)
    section.bottom_margin = Cm(1.5)
    section.left_margin = Cm(1.7)
    section.right_margin = Cm(1.7)
    section.header_distance = Cm(0.7)
    section.footer_distance = Cm(0.65)
    styles = doc.styles
    for name, size in (("Normal", 10.5), ("Title", 18), ("Heading 1", 14), ("Heading 2", 11.5)):
        style = styles[name]
        style.font.name = "Times New Roman"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Songti SC")
        style.font.size = Pt(size)
    styles["Normal"].paragraph_format.space_after = Pt(2.5)
    styles["Normal"].paragraph_format.line_spacing = 1.12


def render(data, output):
    doc = Document()
    configure(doc)
    title = doc.add_paragraph()
    title.style = doc.styles["Title"]
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_after = Pt(6)
    set_fonts(title.add_run(data["title"]), 18, True, BLUE)
    if data.get("note"):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_fonts(p.add_run(data["note"]), 9.5, color="666666")

    if data.get("quick_answers"):
        h = doc.add_paragraph()
        h.paragraph_format.keep_with_next = True
        set_fonts(h.add_run("答案速查"), 14, True, BLUE)
        table = doc.add_table(rows=1, cols=2)
        table.style = "Table Grid"
        hdr = table.rows[0]
        repeat_header(hdr)
        for cell, value in zip(hdr.cells, ("题号", "答案")):
            shade(cell, LIGHT_BLUE)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            set_fonts(cell.paragraphs[0].add_run(value), 10, True, BLUE)
        for entry in data["quick_answers"]:
            row = table.add_row()
            keep_row(row)
            for cell, value in zip(row.cells, (entry["label"], entry["value"])):
                set_fonts(cell.paragraphs[0].add_run(str(value)), 10)

        configure_answer_table(table, doc.sections[0])

    for section in data["sections"]:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.page_break_before = bool(section.get("new_page"))
        set_fonts(p.add_run(section["heading"]), 14, True, BLUE)
        if section.get("overview"):
            add_label_paragraph(doc, "本节提示", section["overview"])
        doc.paragraphs[-1].paragraph_format.keep_with_next = True
        group_start = len(doc.paragraphs)
        for raw in section.get("items", []):
            item = prepare(raw, section)
            first = len(doc.paragraphs)
            if item.get("prompt"):
                add_label_paragraph(doc, "原题", item["prompt"])
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(5)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.keep_with_next = True
            set_fonts(p.add_run(f'{item["number"]}. 答案：'), 11, True, BLUE)
            set_fonts(p.add_run(str(item["answer"])), 11, True)
            add_label_paragraph(doc, "解析", item["analysis"])
            pairs = item.get("key_sentences", [])
            if item.get("evidence") not in [pair["english"] for pair in pairs]:
                add_label_paragraph(doc, "证据", item.get("evidence"))
            for pair in pairs:
                add_label_paragraph(doc, "关键句", pair["english"], pair.get("marks"))
                doc.paragraphs[-1].paragraph_format.keep_with_next = True
                doc.paragraphs[-1].paragraph_format.keep_together = True
                add_label_paragraph(doc, "句意", pair["chinese"])
                doc.paragraphs[-1].paragraph_format.keep_together = True
            for c in item.get("collocations", []):
                add_label_paragraph(doc, "固定搭配", f'{c["pattern"]}（{c["meaning"]}）。{c["reason"]}')
                doc.paragraphs[-1].paragraph_format.keep_together = True
            add_label_paragraph(doc, "考点", item.get("point"))
            add_label_paragraph(doc, "易错提醒", item.get("trap"))
            add_label_paragraph(doc, "选项词汇", item.get("vocabulary"))

            for label, content in zip(("主干", "层次", "回扣设空"), item.get("breakdown", [])):
                add_label_paragraph(doc, label, content)
            if item.get("allow_split"):
                for para in doc.paragraphs[first:]:
                    para.paragraph_format.keep_together = True
                doc.paragraphs[first].paragraph_format.keep_with_next = True
            else:
                together(doc.paragraphs[first:])
        if section.get("comparison"):
            comp = section["comparison"]
            add_label_paragraph(doc, "易混辨析", comp["reason"])
            for ex in comp["examples"]:
                start = len(doc.paragraphs)
                add_label_paragraph(doc, "对比例句", ex["english"], ex.get("marks"))
                add_label_paragraph(doc, "辨析", ex["chinese"])
                together(doc.paragraphs[start:])
            if section.get("keep_group", True):
                together(doc.paragraphs[group_start:])

    if data.get("closing_note"):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(8)
        set_fonts(p.add_run(data["closing_note"]), 9.5, color="666666")
    meta = data.get("metadata", {})
    header = doc.sections[0].header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    set_fonts(header.add_run(f'{meta.get("year", "")} {meta.get("district", "")}英语解析'.strip()), 8.5, color="777777")
    add_page_field(doc.sections[0].footer.paragraphs[0])
    doc.save(output)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    data = json.loads(args.input.read_text(encoding="utf-8"))
    if data.get("document_kind") not in {"main", "listening"} or not data.get("sections"):
        raise SystemExit("document_kind must be main/listening and sections must be non-empty")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    render(data, args.output)


if __name__ == "__main__":
    main()
