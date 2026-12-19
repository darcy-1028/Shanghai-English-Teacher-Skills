"""Fill the bundled bilingual Word template from a reviewed highlight ledger."""
import argparse
import csv
import json
import re
from copy import deepcopy
from itertools import groupby
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor
from docx.table import Table
from lxml import etree


def put_text(paragraph, text, size, bold=False):
    paragraph.clear()
    for segment in re.findall(r'[\x00-\x7f]+|[^\x00-\x7f]+', text):
        font = 'Times New Roman' if segment.isascii() else 'Songti SC'
        run = paragraph.add_run(segment)
        run.font.name = font
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = RGBColor(0, 0, 0)
        fonts = run._element.get_or_add_rPr().get_or_add_rFonts()
        for slot in ('ascii', 'hAnsi', 'eastAsia', 'cs'):
            fonts.set(qn('w:' + slot), font)


def is_word(entry):
    kind = entry.get('类型', '').strip()
    if kind:
        return kind == '单词'
    return bool(re.fullmatch(r"[A-Za-z]+(?:[-’'][A-Za-z]+)*", entry['英文词组'].strip()))


def word_columns(entries, requested):
    if requested != 'auto':
        return int(requested)
    longest = max(sum(1 if char.isascii() else 2 for char in
                      entry['英文词组'] + ' ' + entry['中文意思']) for entry in entries)
    return 4 if longest <= 20 else 2


def fill_word_table(element, entries, columns):
    grid = element.find(qn('w:tblGrid'))
    width = sum(int(column.get(qn('w:w'))) for column in grid)
    grid.clear()
    for _ in range(columns):
        column = etree.SubElement(grid, qn('w:gridCol'))
        column.set(qn('w:w'), str(width // columns))
    prototype = deepcopy(element.findall(qn('w:tr'))[1])
    for row in element.findall(qn('w:tr')):
        element.remove(row)
    texts = [entry['英文词组'] + '  ' + entry['中文意思'] for entry in entries]
    for start in range(0, len(texts), columns):
        row = deepcopy(prototype)
        cell_model = deepcopy(row.findall(qn('w:tc'))[0])
        for cell in row.findall(qn('w:tc')):
            row.remove(cell)
        for offset in range(columns):
            cell = deepcopy(cell_model)
            cell.find(qn('w:tcPr')).find(qn('w:tcW')).set(qn('w:w'), str(width // columns))
            row.append(cell)
        element.append(row)
    return texts


def build(ledger, title, output, notes, words_per_row='auto'):
    template = Path(__file__).resolve().parents[1] / 'assets/phrase-template.docx'
    with ledger.open(encoding='utf-8-sig', newline='') as source:
        rows = list(csv.DictReader(source, delimiter='\t'))
    required = ('板块', '扫描页', '高亮或补注原文', '英文词组', '中文意思')
    if not rows or any(not row.get(key, '').strip() for row in rows for key in required):
        raise ValueError('台账为空或缺少必要内容')
    if any(row.get('类型', '').strip() not in ('', '单词', '词组') for row in rows):
        raise ValueError('类型仅支持单词或词组')
    grouped = [(key, list(group)) for key, group in groupby(rows, lambda row: row['板块'])]
    if len({key for key, _ in grouped}) != len(grouped):
        raise ValueError('同一板块的条目必须连续排列')
    headings = {key for key, _ in grouped}
    if set(notes) - headings or any(not isinstance(v, list) or any(not isinstance(s, str) for s in v) for v in notes.values()):
        raise ValueError('补注必须为现有板块对应的字符串列表')
    if any(len({row['英文词组'] for row in group}) != len(group) for _, group in grouped):
        raise ValueError('请先合并同板块重复英文条目')
    document = Document(template)
    body = document.element.body
    heading_model = deepcopy(document.paragraphs[1]._p)
    note_model = deepcopy(next(p._p for p in document.paragraphs if p.style.name == 'Normal'))
    table_model = deepcopy(document.tables[0]._tbl)
    for element in list(body)[1:-1]:
        body.remove(element)
    put_text(document.paragraphs[0], title, 17, True)
    for index, (heading, entries) in enumerate(grouped):
        body.insert_element_before(deepcopy(heading_model), 'w:sectPr')
        paragraph = document.paragraphs[-1]
        paragraph.paragraph_format.page_break_before = bool(index)
        put_text(paragraph, heading, 12.5, True)
        for single_words, consecutive in groupby(entries, is_word):
            chunk = list(consecutive)
            element = deepcopy(table_model)
            if single_words:
                columns = word_columns(chunk, words_per_row)
                texts = fill_word_table(element, chunk, columns)
                body.insert_element_before(element, 'w:sectPr')
                table = Table(element, document)
                for cell, text in zip(
                    (cell for row in table.rows for cell in row.cells),
                    texts + [''] * ((-len(texts)) % columns), strict=True
                ):
                    put_text(cell.paragraphs[0], text, 11.5)
            else:
                prototype = deepcopy(element.findall(qn('w:tr'))[1])
                for row in element.findall(qn('w:tr'))[1:]:
                    element.remove(row)
                for _ in chunk:
                    element.append(deepcopy(prototype))
                body.insert_element_before(element, 'w:sectPr')
                table = Table(element, document)
                for row, entry in zip(table.rows[1:], chunk, strict=True):
                    for cell, key in zip(row.cells, ('英文词组', '中文意思'), strict=True):
                        put_text(cell.paragraphs[0], entry[key], 11.5)
            document.add_paragraph().paragraph_format.space_after = Pt(0)
        for note in notes.get(heading, []):
            body.insert_element_before(deepcopy(note_model), 'w:sectPr')
            put_text(document.paragraphs[-1], note, 11)
    with ZipFile(template) as before:
        core = etree.fromstring(before.read('docProps/core.xml'))
        core.find('{http://purl.org/dc/elements/1.1/}title').text = title
        edits = {
            'word/document.xml': document.part.blob,
            'docProps/core.xml': etree.tostring(core, encoding='UTF-8', standalone=True),
        }
        with ZipFile(output, 'x') as after:
            for part in before.infolist():
                after.writestr(part, edits.get(part.filename, before.read(part)))
    result = Document(output)
    tables = iter(result.tables)
    for _, entries in grouped:
        for single_words, consecutive in groupby(entries, is_word):
            chunk = list(consecutive)
            table = next(tables)
            if single_words:
                actual = [cell.text for row in table.rows for cell in row.cells if cell.text]
                assert actual == [row['英文词组'] + '  ' + row['中文意思'] for row in chunk]
            else:
                actual = [tuple(cell.text for cell in row.cells) for row in table.rows[1:]]
                assert actual == [(row['英文词组'], row['中文意思']) for row in chunk]
    assert next(tables, None) is None
    with ZipFile(output) as package:
        assert package.testzip() is None
    print(json.dumps({'output': str(output), 'entries': len(rows), 'sections': len(grouped)}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ledger', required=True, type=Path)
    parser.add_argument('--title', required=True)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--notes', type=Path)
    parser.add_argument('--words-per-row', choices=('auto', '2', '4'), default='auto')
    args = parser.parse_args()
    notes = json.loads(args.notes.read_text(encoding='utf-8')) if args.notes else {}
    if not isinstance(notes, dict):
        parser.error('--notes must contain a JSON object')
    build(args.ledger, args.title, args.output, notes, args.words_per_row)
