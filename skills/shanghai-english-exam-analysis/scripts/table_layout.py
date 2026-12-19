"""Keep the quick-answer table geometry consistent across Word renderers."""
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Twips


def usable_width_twips(section):
    return round((section.page_width - section.left_margin - section.right_margin
                  - (section.gutter or 0)) / 635)


def configure_answer_table(table, section):
    """Apply after adding every row; header tcW must also match tblGrid."""
    available = usable_width_twips(section)
    # A small inset keeps borders safely inside the text area.
    total = available - Cm(0.4).twips
    if total <= 0:
        raise ValueError("Page margins leave no usable answer-table width")
    first = min(Cm(2).twips, total // 4)
    widths = [first, total - first]
    if len(table.columns) != 2:
        raise ValueError("The quick-answer table must have two columns")
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    pr = table._tbl.tblPr
    preferred = pr.find(qn("w:tblW"))
    if preferred is None:
        preferred = OxmlElement("w:tblW")
        pr.insert_element_before(preferred, "w:jc", "w:tblCellSpacing", "w:tblInd",
                                 "w:tblBorders", "w:shd", "w:tblLayout", "w:tblLook")
    preferred.set(qn("w:type"), "dxa")
    preferred.set(qn("w:w"), str(total))
    indent = pr.find(qn("w:tblInd"))
    if indent is None:
        indent = OxmlElement("w:tblInd")
        pr.insert_element_before(indent, "w:tblBorders", "w:shd", "w:tblLayout",
                                 "w:tblCellMar", "w:tblLook")
    indent.set(qn("w:type"), "dxa")
    indent.set(qn("w:w"), "0")
    for column, width in zip(table.columns, widths):
        column.width = Twips(width)
    for row in table.rows:
        for cell, width in zip(row.cells, widths):
            cell.width = Twips(width)
    return widths


def answer_table_errors(table, section):
    """Detect conflicting width declarations even if a preview appears to fit."""
    errors = []
    grid = [int(el.get(qn("w:w"), "0")) for el in table._tbl.tblGrid]
    if len(grid) != 2 or any(width <= 0 for width in grid):
        return ["answer table: expected two positive grid-column widths"]
    preferred = table._tbl.tblPr.find(qn("w:tblW"))
    if (preferred is None or preferred.get(qn("w:type")) != "dxa"
            or int(preferred.get(qn("w:w"), "0")) != sum(grid)):
        errors.append("answer table: preferred width must be explicit and equal the grid width")
    if table.autofit:
        errors.append("answer table: disable autofit so long answers wrap inside cells")
    indent = table._tbl.tblPr.find(qn("w:tblInd"))
    offset = int(indent.get(qn("w:w"), "0")) if indent is not None else 0
    if offset < 0 or sum(grid) + offset > usable_width_twips(section):
        errors.append("answer table: width or indentation exceeds the page text area")
    for index, row in enumerate(table.rows):
        actual = [cell.width.twips if cell.width is not None else 0 for cell in row.cells]
        if actual != grid:
            errors.append(f"answer table row {index}: cell widths disagree with the grid")
    return errors
