#!/usr/bin/env python3
"""Validate a phrase collection's JSON provenance and generated DOCX contract."""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from docx import Document
from docx.oxml.ns import qn


GENERIC_TIPS = ("重要单词", "需要背诵", "注意记忆", "常用词组", "根据上下文")
REQUIRED_PHRASE_FIELDS = ("phrase", "source_form", "meaning", "tip")
W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def norm(value: Any) -> str:
    """Normalize text for evidence and duplicate comparisons."""
    value = unicodedata.normalize("NFKC", str(value)).casefold()
    return re.sub(r"[\s\u00a0]+", " ", value).strip()


def issue(code: str, message: str, section: str | None = None) -> dict[str, str]:
    result = {"code": code, "message": message}
    if section:
        result["section"] = section
    return result


def section_name(section: dict[str, Any], index: int) -> str:
    return str(section.get("id") or section.get("label") or f"section-{index}")


def iter_runs(document: Document):
    for paragraph in document.paragraphs:
        yield from paragraph.runs
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    yield from paragraph.runs
    for paragraph in document.sections[0].header.paragraphs:
        yield from paragraph.runs
    for paragraph in document.sections[0].footer.paragraphs:
        yield from paragraph.runs


def document_text(document: Document) -> str:
    parts = [paragraph.text for paragraph in document.paragraphs]
    parts.extend(cell.text for table in document.tables for row in table.rows for cell in row.cells)
    return "\n".join(parts)


def is_cjk(value: str) -> bool:
    return any("\u3400" <= char <= "\u9fff" or "\uf900" <= char <= "\ufaff" for char in value)


def is_latin(value: str) -> bool:
    return any(char.isascii() and char.isalnum() for char in value)


def has_expected_fonts(document: Document) -> bool:
    """Check every mixed-text run declared by the renderer uses all font slots."""
    expected_slots = ("ascii", "hAnsi", "eastAsia", "cs")
    for run in iter_runs(document):
        if not run.text or not (is_cjk(run.text) or is_latin(run.text)):
            continue
        expected = "STSong" if is_cjk(run.text) else "Times New Roman"
        rpr = run._element.rPr
        rfonts = rpr.rFonts if rpr is not None else None
        if rfonts is None or any(rfonts.get(qn(f"w:{slot}")) != expected for slot in expected_slots):
            return False
    return True


def has_complete_page_field(docx: Path) -> bool:
    """Require the begin → PAGE → separate → cached value → end field sequence."""
    try:
        with zipfile.ZipFile(docx) as archive:
            footers = [archive.read(name) for name in archive.namelist() if name.startswith("word/footer")]
    except (FileNotFoundError, zipfile.BadZipFile):
        return False
    for footer in footers:
        root = ElementTree.fromstring(footer)
        nodes = []
        for node in root.iter():
            if node.tag == W_NS + "fldChar":
                nodes.append(("fldChar", node.get(W_NS + "fldCharType")))
            elif node.tag == W_NS + "instrText":
                nodes.append(("instrText", node.text or ""))
            elif node.tag == W_NS + "t":
                nodes.append(("text", node.text or ""))
        for start, node in enumerate(nodes):
            if node != ("fldChar", "begin"):
                continue
            tail = nodes[start + 1 :]
            try:
                page = next(index for index, value in enumerate(tail) if value[0] == "instrText" and "PAGE" in value[1])
                separate = next(index for index, value in enumerate(tail[page + 1 :], page + 1) if value == ("fldChar", "separate"))
                cached = next(index for index, value in enumerate(tail[separate + 1 :], separate + 1) if value[0] == "text" and value[1])
                end = next(index for index, value in enumerate(tail[cached + 1 :], cached + 1) if value == ("fldChar", "end"))
            except StopIteration:
                continue
            if page < separate < cached < end:
                return True
    return False


def add_content_issues(data: dict[str, Any], errors: list[dict], warnings: list[dict]) -> tuple[int, dict[str, int]]:
    metadata = data.get("metadata")
    if not isinstance(metadata, dict):
        errors.append(issue("missing_metadata", "metadata must be an object containing year, district and session"))
    else:
        for field in ("year", "district", "session"):
            if not str(metadata.get(field, "")).strip():
                errors.append(issue("missing_metadata_field", f"metadata.{field} is required"))
    fingerprint = str(data.get("source_fingerprint", ""))
    if not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", fingerprint):
        errors.append(issue("invalid_source_fingerprint", "source_fingerprint must use sha256: followed by 64 hexadecimal characters"))

    sections = data.get("sections")
    if not isinstance(sections, list) or not sections:
        errors.append(issue("missing_sections", "sections must be a non-empty list"))
        return 0, {}

    phrases_checked = 0
    section_counts: dict[str, int] = {}
    phrases_seen: dict[str, str] = {}
    source_forms_seen: dict[str, str] = {}
    for index, raw_section in enumerate(sections, 1):
        if not isinstance(raw_section, dict):
            errors.append(issue("invalid_section", "section must be an object", f"section-{index}"))
            continue
        name = section_name(raw_section, index)
        label = str(raw_section.get("label", "")).strip()
        if not label:
            errors.append(issue("missing_section_label", "section.label is required", name))
        if not str(raw_section.get("id", "")).strip():
            warnings.append(issue("missing_section_id", "legacy section has no stable id", name))
        if raw_section.get("include_out_of_scope") is not True:
            scope_text = f"{raw_section.get('id', '')} {label}".casefold()
            if any(marker in scope_text for marker in ("listening", "听力", "guided-writing", "作文")):
                errors.append(issue("out_of_scope_section", "listening and guided-writing sections require include_out_of_scope=true", name))

        source = norm(f"{raw_section.get('source_text', '')} {raw_section.get('official_answer_text', '')}")
        items = raw_section.get("phrases")
        if not isinstance(items, list):
            errors.append(issue("invalid_phrase_list", "section.phrases must be a list", name))
            section_counts[name] = 0
            continue
        section_counts[name] = len(items)
        for item in items:
            phrases_checked += 1
            if not isinstance(item, dict):
                errors.append(issue("invalid_phrase_row", "phrase row must be an object", name))
                continue
            missing = [field for field in REQUIRED_PHRASE_FIELDS if not str(item.get(field, "")).strip()]
            if missing:
                errors.append(issue("incomplete_phrase_row", f"missing required fields: {','.join(missing)}", name))
                continue
            phrase_value = str(item["phrase"])
            source_value = str(item["source_form"])
            phrase_key, source_key = norm(phrase_value), norm(source_value)
            if phrase_key in phrases_seen:
                errors.append(issue("duplicate_phrase", f"duplicate normalized phrase: {phrase_value}", name))
            else:
                phrases_seen[phrase_key] = name
            if source_key in source_forms_seen:
                errors.append(issue("duplicate_source_form", f"duplicate normalized source_form: {source_value}", name))
            else:
                source_forms_seen[source_key] = name
            if source_key not in source:
                errors.append(issue("source_form_not_found", f"source_form not found in section source: {source_value}", name))
            if any(value in str(item["tip"]) for value in GENERIC_TIPS):
                errors.append(issue("generic_tip", f"generic memory tip for phrase: {phrase_value}", name))

    nonempty_counts = [count for count in section_counts.values() if count]
    if len(nonempty_counts) >= 4:
        same_count = max(nonempty_counts.count(count) for count in set(nonempty_counts))
        ordered_counts = sorted(nonempty_counts)
        window_size = (len(ordered_counts) * 4 + 4) // 5  # ceil(80% of sections)
        tight_window = any(
            ordered_counts[start + window_size - 1] - ordered_counts[start] <= 1
            for start in range(len(ordered_counts) - window_size + 1)
        )
        if same_count >= 4 or tight_window:
            warnings.append(issue("suspicious_uniform_counts", "section counts suggest a mechanical quota; review selection quality"))
    if phrases_checked == 0:
        errors.append(issue("no_phrase_rows", "at least one phrase row is required"))
    return phrases_checked, section_counts


def add_docx_issues(data: dict[str, Any], docx: Path, errors: list[dict]) -> None:
    try:
        document = Document(docx)
    except Exception as exc:  # python-docx exposes several implementation-specific exceptions
        errors.append(issue("docx_unreadable", f"cannot read DOCX: {exc}"))
        return
    metadata = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
    year, district = str(metadata.get("year", "")).strip(), str(metadata.get("district", "")).strip()
    if year and district and docx.name != f"{year}{district}词组积累.docx":
        errors.append(issue("metadata_filename_mismatch", f"DOCX filename must be {year}{district}词组积累.docx"))
    section = document.sections[0]
    if abs(section.page_width.cm - 21.0) > 0.03 or abs(section.page_height.cm - 29.7) > 0.03:
        errors.append(issue("invalid_a4_page_size", "DOCX page size must be A4 (21.0 × 29.7 cm)"))

    paragraphs = document.paragraphs
    rendered_text = document_text(document)
    for index, raw_section in enumerate(data.get("sections", []), 1):
        if not isinstance(raw_section, dict):
            continue
        name, label = section_name(raw_section, index), str(raw_section.get("label", "")).strip()
        matches = [paragraph for paragraph in paragraphs if label and label in paragraph.text]
        if not matches:
            errors.append(issue("section_missing_from_docx", f"section missing from DOCX: {label or '<unlabeled>'}", name))
        elif not any(paragraph.style.name == "Heading 1" for paragraph in matches):
            errors.append(issue("missing_heading_1", f"section title must use Heading 1: {label}", name))
        for item in raw_section.get("phrases", []):
            if not isinstance(item, dict):
                continue
            phrase_value = str(item.get("phrase", "")).strip()
            source_form_value = str(item.get("source_form", "")).strip()
            meaning_value = str(item.get("meaning", "")).strip()
            if phrase_value and phrase_value not in rendered_text:
                errors.append(issue("phrase_missing_from_docx", f"phrase missing from DOCX: {phrase_value}", name))
            if source_form_value and source_form_value not in rendered_text:
                errors.append(
                    issue(
                        "source_form_missing_from_docx",
                        f"exact source_form missing from DOCX: {source_form_value}",
                        name,
                    )
                )
            if meaning_value and meaning_value not in rendered_text:
                errors.append(issue("meaning_missing_from_docx", f"meaning missing from DOCX: {meaning_value}", name))

    try:
        with zipfile.ZipFile(docx) as archive:
            xml = archive.read("word/document.xml").decode("utf-8")
    except (FileNotFoundError, KeyError, zipfile.BadZipFile) as exc:
        errors.append(issue("docx_structure_unreadable", f"cannot inspect DOCX XML: {exc}"))
        return
    # `<w:tbl` also matches child nodes such as `<w:tblPr>` and `<w:tblGrid>`.
    table_count = xml.count("<w:tbl>")
    if table_count != len(data.get("sections", [])):
        errors.append(issue("docx_table_count_mismatch", f"expected {len(data.get('sections', []))} tables, found {table_count}"))
    repeat_count = xml.count("w:tblHeader")
    if repeat_count != table_count:
        errors.append(issue("non_repeating_table_header", f"repeating table headers: {repeat_count}/{table_count}"))
    if "w:trHeight" in xml:
        errors.append(issue("fixed_table_row_height", "fixed table row height found"))
    if not has_expected_fonts(document):
        errors.append(issue("mixed_font_contract", "Chinese and Latin runs must declare STSong and Times New Roman in all font slots"))
    if not has_complete_page_field(docx):
        errors.append(issue("incomplete_page_field", "DOCX footer must contain a complete PAGE field"))


def validate_collection(content: Path, docx: Path, ledger: Path | None = None) -> dict[str, Any]:
    """Return stable validation issues for *content*, *docx*, and an optional ledger."""
    errors: list[dict] = []
    warnings: list[dict] = []
    try:
        data = json.loads(content.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(issue("content_json_unreadable", f"cannot read content JSON: {exc}"))
        return {"ok": False, "errors": errors, "warnings": warnings, "phrases_checked": 0, "section_counts": {}}
    if not isinstance(data, dict):
        errors.append(issue("invalid_content_json", "content JSON must be an object"))
        return {"ok": False, "errors": errors, "warnings": warnings, "phrases_checked": 0, "section_counts": {}}

    phrases_checked, section_counts = add_content_issues(data, errors, warnings)
    if ledger is not None:
        try:
            ledger_data = json.loads(ledger.read_text(encoding="utf-8"))
            ledger_fingerprint = str(ledger_data.get("source_fingerprint", "")) if isinstance(ledger_data, dict) else ""
            if ledger_fingerprint != str(data.get("source_fingerprint", "")):
                errors.append(issue("source_fingerprint_mismatch", "content and ledger source_fingerprint values differ"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(issue("ledger_unreadable", f"cannot read ledger JSON: {exc}"))
    add_docx_issues(data, docx, errors)
    return {
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "phrases_checked": phrases_checked,
        "section_counts": section_counts,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("content", type=Path)
    parser.add_argument("docx", type=Path)
    parser.add_argument("--ledger", type=Path, help="optional exam-ledger.json to verify source_fingerprint")
    args = parser.parse_args()
    result = validate_collection(args.content, args.docx, args.ledger)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(1 if result["errors"] else 0)


if __name__ == "__main__":
    main()
