#!/usr/bin/env python3
"""Render a Shanghai English phrase-collection DOCX from compact JSON."""
import argparse
import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BLUE = "1F4E78"
LIGHT_BLUE = "D9EAF7"
ALT = "F5F9FC"


def is_cjk(char: str) -> bool:
    """Return whether *char* needs the document's Chinese typeface."""
    return "\u3400" <= char <= "\u9fff" or "\uf900" <= char <= "\ufaff"


def set_fonts(run, size=9.5, bold=False, color="1F1F1F", cjk=False):
    font_name = "STSong" if cjk else "Times New Roman"
    run.font.name = font_name
    rfonts = run._element.get_or_add_rPr().get_or_add_rFonts()
    for attribute in ("ascii", "hAnsi", "eastAsia", "cs"):
        rfonts.set(qn(f"w:{attribute}"), font_name)
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)


def add_mixed_text(paragraph, text, size=9.5, bold=False, color="1F1F1F"):
    """Add text in contiguous Chinese/Latin runs with deterministic fonts."""
    if not text:
        return []
    runs = []
    current_is_cjk = is_cjk(text[0])
    current_text = [text[0]]
    for char in text[1:]:
        char_is_cjk = is_cjk(char)
        if char_is_cjk != current_is_cjk:
            run = paragraph.add_run("".join(current_text))
            set_fonts(run, size, bold, color, current_is_cjk)
            runs.append(run)
            current_is_cjk = char_is_cjk
            current_text = [char]
        else:
            current_text.append(char)
    run = paragraph.add_run("".join(current_text))
    set_fonts(run, size, bold, color, current_is_cjk)
    runs.append(run)
    return runs


def shade(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def repeat_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    tr_pr.append(el)


def keep_row(row):
    el = OxmlElement("w:cantSplit")
    row._tr.get_or_add_trPr().append(el)


def set_cell_width(cell, width_cm):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_w = tc_pr.find(qn("w:tcW"))
    if tc_w is None:
        tc_w = OxmlElement("w:tcW")
        tc_pr.insert(0, tc_w)
    tc_w.set(qn("w:w"), str(int(width_cm * 567)))
    tc_w.set(qn("w:type"), "dxa")


def add_page_field(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    begin = OxmlElement("w:fldChar")
    instr = OxmlElement("w:instrText")
    separate = OxmlElement("w:fldChar")
    cached = OxmlElement("w:t")
    end = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    separate.set(qn("w:fldCharType"), "separate")
    cached.text = "1"
    end.set(qn("w:fldCharType"), "end")
    for element in (begin, instr, separate, cached, end):
        run = paragraph.add_run()
        run._r.append(element)
        set_fonts(run, 8.5, color="666666")


def configure(doc):
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.top_margin, sec.bottom_margin = Cm(1.35), Cm(1.3)
    sec.left_margin, sec.right_margin = Cm(1.35), Cm(1.35)
    sec.header_distance, sec.footer_distance = Cm(0.65), Cm(0.6)
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Songti SC")
    normal.font.size = Pt(9.5)
    normal.paragraph_format.space_after = Pt(2)
    normal.paragraph_format.line_spacing = 1.08


def render(data, output):
    doc = Document()
    configure(doc)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(2)
    add_mixed_text(p, data["title"], 17, True, BLUE)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(7)
    add_mixed_text(p, data.get("subtitle", "词组积累与记忆安排"), 12.5, True, BLUE)
    if data.get("usage_note"):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(7)
        add_mixed_text(p, "使用说明：", 9.5, True, BLUE)
        add_mixed_text(p, data["usage_note"], 9.5, color="555555")

    widths = (1.1, 4.2, 3.2, 7.9)
    for section in data["sections"]:
        p = doc.add_paragraph(style="Heading 1")
        p.paragraph_format.space_before = Pt(7)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        heading = section["label"] + (f' {section["title"]}' if section.get("title") else "")
        add_mixed_text(p, heading, 12.5, True, BLUE)
        if section.get("analysis"):
            p = doc.add_paragraph()
            p.paragraph_format.keep_with_next = True
            add_mixed_text(p, "语篇分析：", 9.5, True, BLUE)
            add_mixed_text(p, section["analysis"], 9.5)
        table = doc.add_table(rows=1, cols=4)
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        for column, width in zip(table.columns, widths):
            column.width = Cm(width)
        hdr = table.rows[0]
        repeat_header(hdr)
        for cell, label, width in zip(hdr.cells, ("序号", "词组/表达", "中文意思", "记忆提示/可迁移用法"), widths):
            set_cell_width(cell, width)
            shade(cell, LIGHT_BLUE)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_mixed_text(cell.paragraphs[0], label, 9, True, BLUE)
        for idx, item in enumerate(section.get("phrases", []), 1):
            row = table.add_row()
            keep_row(row)
            if idx % 2 == 0:
                for cell in row.cells:
                    shade(cell, ALT)
            values = (str(idx), item["phrase"], item["meaning"], item["tip"])
            for column_index, (cell, value, width) in enumerate(zip(row.cells, values, widths)):
                set_cell_width(cell, width)
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                cell.paragraphs[0].paragraph_format.space_after = Pt(0)
                if column_index == 0:
                    cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                add_mixed_text(cell.paragraphs[0], str(value), 9.2)
                source_form = item.get("source_form")
                if column_index == 1 and source_form is not None and source_form != item["phrase"]:
                    source_paragraph = cell.add_paragraph()
                    source_paragraph.paragraph_format.space_before = Pt(1)
                    source_paragraph.paragraph_format.space_after = Pt(0)
                    add_mixed_text(source_paragraph, f"原文：{source_form}", 8.0, color="666666")

    meta = data.get("metadata", {})
    header = doc.sections[0].header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    add_mixed_text(header, f'{meta.get("year", "")} {meta.get("district", "")}词组积累'.strip(), 8.2, color="777777")
    add_page_field(doc.sections[0].footer.paragraphs[0])
    doc.save(output)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    data = json.loads(args.input.read_text(encoding="utf-8"))
    if not data.get("title") or not data.get("sections"):
        raise SystemExit("title and non-empty sections are required")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    render(data, args.output)


if __name__ == "__main__":
    main()
