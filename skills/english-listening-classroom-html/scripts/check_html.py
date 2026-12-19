"""Read-only checks for classroom HTML using the bundled example schema.

Usage: python3 check_html.py classroom.html
Does not verify teaching correctness, sound quality, or browser behavior.
"""
import argparse
import json
import math
from html.parser import HTMLParser
from pathlib import Path


class Extractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts = {}
        self.current = None
        self.external = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'script':
            self.current = a.get('id')
            if self.current:
                self.scripts[self.current] = ''
        for key in ('src', 'href'):
            value = a.get(key, '')
            if tag in ('script', 'link', 'audio', 'source', 'img', 'iframe') and value and not value.startswith(('data:', '#')):
                self.external.append(value)

    def handle_data(self, data):
        if self.current:
            self.scripts[self.current] += data

    def handle_endtag(self, tag):
        if tag == 'script':
            self.current = None


def require(ok, message):
    if not ok:
        raise ValueError(message)


def interval(value, duration):
    require(isinstance(value, list) and len(value) == 2, 'Expected [start,end]')
    a, b = value
    require(all(isinstance(x, (int, float)) and math.isfinite(x) for x in (a, b, duration)), 'Non-finite time')
    require(0 <= a < b <= duration + 0.1, f'Invalid range {value} / {duration}')


def validate(path):
    parser = Extractor()
    parser.feed(Path(path).read_text(encoding='utf-8'))
    require(not parser.external, 'External runtime resources: ' + str(parser.external[:5]))
    require('lesson-data' in parser.scripts, 'Missing lesson-data JSON (this checker requires bundled schema)')
    d = json.loads(parser.scripts['lesson-data'])
    seen = set()
    if 'texts' in d:
        texts = {t['id']: t for t in d['texts']}
        require(len(texts) == len(d['texts']), 'Duplicate Text ids')
        for t in texts.values():
            require(t['audio']['src'].startswith('data:audio/'), 'Text audio not embedded')
            for line in t['lines']:
                require(line['en'] and line['cn'], 'Empty transcript/translation')
                interval(line['time'], t['audio']['duration'])
        for q in d['questions']:
            require(q['id'] not in seen, 'Duplicate question id')
            seen.add(q['id'])
            t = texts[q['textId']]
            require(q['id'] in t['qids'], 'Text/question mapping mismatch')
            require(q['answer'] in [o['letter'] for o in q['options']], 'Answer not in options')
            require(all(o.get('why') for o in q['options']), 'Missing option reasoning')
            require(len(q['evidenceLines']) == len(q['evidenceRanges']) > 0, 'Evidence mapping mismatch')
            require(all(0 <= i < len(t['lines']) for i in q['evidenceLines']), 'Evidence line out of bounds')
            for value in q['evidenceRanges']:
                interval(value, t['audio']['duration'])
            qa = q['questionAudio']
            if 'range' in qa:
                interval(qa['range'], t['audio']['duration'])
            else:
                require(qa['src'].startswith('data:audio/'), 'Question audio not embedded')
        require(seen == {n for t in texts.values() for n in t['qids']}, 'Unmapped question id')
        return f'PASS static: {len(texts)} Texts, {len(seen)} questions; embedded audio and ranges checked'
    if 'groups' in d:
        groups = {g['id']: g for g in d['groups']}
        require(len(groups) == len(d['groups']), 'Duplicate group ids')
        for g in groups.values():
            require(g['qids'], 'Group without question ids')
            require(len(g['paragraphs']) == len(g['chinese']) > 0, 'Paragraph/chinese mismatch')
            require(all(p and c for p, c in zip(g['paragraphs'], g['chinese'])), 'Empty paragraph/translation')
            require(g['audio']['src'].startswith('data:audio/'), 'Group audio not embedded')
            require(isinstance(g['audio']['duration'], (int, float)) and math.isfinite(g['audio']['duration']) and g['audio']['duration'] > 0, 'Invalid group audio duration')
        for q in d['questions']:
            require(q['id'] not in seen, 'Duplicate question id')
            seen.add(q['id'])
            g = groups[q['groupId']]
            require(q['id'] in g['qids'], 'Group/question mapping mismatch')
            require(q.get('stem'), 'Missing question stem')
            require(isinstance(q['options'], list) and q['options'] and all(isinstance(o, str) and o for o in q['options']), 'Invalid options')
            require(q['answer'] in 'ABCD'[:len(q['options'])], 'Answer not in options')
            require(q.get('explanation'), 'Missing explanation')
            require(q['evidence'], 'Missing evidence')
            for ev in q['evidence']:
                require(ev['mark'] and ev['mark'] in ev['text'], f'Evidence mark not in text Q{q["id"]}')
                interval(ev['range'], g['audio']['duration'])
            qa = q['questionAudio']
            if 'range' in qa:
                interval(qa['range'], g['audio']['duration'])
            else:
                require(qa['src'].startswith('data:audio/'), 'Question audio not embedded')
                require(isinstance(qa['duration'], (int, float)) and math.isfinite(qa['duration']) and qa['duration'] > 0, 'Invalid question audio duration')
        require(seen == {n for g in groups.values() for n in g['qids']}, 'Unmapped question id')
        return f'PASS static: {len(groups)} Groups, {len(seen)} questions; embedded audio and ranges checked'
    require('sections' in d, 'Unknown lesson schema')
    for section in d['sections']:
        for q in section['questions']:
            require(q['id'] not in seen, 'Duplicate question id')
            seen.add(q['id'])
            require(q['answer'] in [o['letter'] for o in q['options']], 'Answer not in options')
            require(all(o.get('why') for o in q['options']), 'Missing option reasoning')
            for evidence in q['evidence']:
                p = evidence['paragraph'] - 1
                require(0 <= p < len(section['paragraphs']), 'Evidence paragraph out of bounds')
                require(evidence['quote'] in section['paragraphs'][p], f'Unmatched evidence Q{q["id"]}')
    if 'prep-seed' in parser.scripts:
        seed = json.loads(parser.scripts['prep-seed'])
        require(seed.get('bundle') and isinstance(seed.get('phrases'), dict), 'Invalid preparation seed')
    counts = ''
    if d.get('summary'):
        summary = d['summary']
        official = len(summary['official'].split())
        model = len(' '.join(x['text'] for x in summary['model']).split())
        counts = f'; summary whitespace counts official={official}, model={model} (compare actual limit manually)'
    return f'PASS static: {len(seen)} reading questions; evidence matched{counts}'


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('html')
    args = cli.parse_args()
    try:
        print(validate(args.html))
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        cli.exit(1, f'FAIL: {exc}\n')
