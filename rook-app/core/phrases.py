# -*- coding: utf-8 -*-
"""The words bank: the phrases he actually uses, loaded from the files, never invented.

Every entry carries a source and the date it was read. Two entries are quoted second-hand and say
so; three are MSA, which is his reference for what not to write; seventeen are internal, his own
working talk, which must never reach a client. The bank never reaches for the nearest thing: where
he has no phrase for a concept, it says so and offers nothing.
"""
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
CSV = os.path.join(APP_DIR, 'seed', 'phrases', 'phrase-bank.csv')
JSON_FILE = os.path.join(APP_DIR, 'seed', 'phrases', 'phrase-bank.json')

HOOK_USES = ('headline', 'problem_name')
EMPTY = 'no phrase in his material'


def _rows():
    out = []
    try:
        with open(CSV, encoding='utf-8-sig') as f:
            for r in csv.DictReader(f):
                if not (r.get('phrase_ar') or '').strip():
                    continue
                out.append({
                    'id': (r.get('id') or '').strip(),
                    'phrase': (r.get('phrase_ar') or '').strip(),
                    'meaning': (r.get('meaning_en') or '').strip(),
                    'use': [x.strip() for x in (r.get('use') or '').split('|') if x.strip()],
                    'pillar': (r.get('pillar') or '').strip(),
                    'register': (r.get('register') or '').strip(),
                    'source_type': (r.get('source_type') or '').strip(),
                    'source': (r.get('source_ref') or '').strip(),
                    'source_date': (r.get('source_date') or '').strip(),
                    'read_date': (r.get('read_date') or '').strip(),
                    'publish': (r.get('publish') or '').strip(),
                    'check': (r.get('check') or '').strip(),
                    'note': (r.get('note') or '').strip(),
                })
    except Exception:  # noqa: BLE001
        return []
    return out


def _meta():
    try:
        with open(JSON_FILE, encoding='utf-8') as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return {}


def load(directory=None):
    """The bank as the tool holds it, with the verdict on each row kept beside it."""
    rows = _rows()
    if not rows:
        return {'ok': False, 'loaded': False, 'count': 0, 'rows': [],
                'why': 'The words bank has not been loaded. The file it reads is seed/phrases/phrase-bank.csv.'}
    meta = _meta()
    return {'ok': True, 'loaded': True, 'count': len(rows), 'rows': rows,
            'pillars': meta.get('pillars') or {},
            'empty_slots': meta.get('empty_slots') or [],
            'conflicts': meta.get('conflicts') or [],
            'meta': meta.get('meta') or {},
            'rules': rules()}


def rules():
    """What the bank will and will not do, printed on the screen and not only held in code."""
    return [
        'A row quoted second-hand says unverified, and the tool never offers it for a hook until he '
        'confirms it.',
        'MSA rows are his reference for what not to write: never offered as a hook.',
        'Internal rows are his own working talk: never shown as client copy.',
        'Unsure rows are shown and marked for his eye.',
        'Every row carries its source and the day it was read.',
        'Where he has no phrase for a concept, the tool says "' + EMPTY + '" and offers nothing.',
    ]


def why_not(row, purpose='hook'):
    """Why this row may not be offered for this purpose. Empty means it may."""
    if not str(row.get('source') or '').strip() or not str(row.get('read_date') or '').strip():
        return 'it carries no source and no date'
    if str(row.get('check') or '').lower() == 'unverified':
        return 'it is quoted second-hand and unverified'
    if purpose == 'hook':
        if str(row.get('register') or '') == 'MSA':
            return 'it is MSA, which is his reference for what not to write'
        if str(row.get('publish') or '') == 'internal':
            return 'it is internal, his own working talk'
        if not set(row.get('use') or []) & set(HOOK_USES):
            return 'it is not a headline or a problem name'
    if purpose == 'client':
        if str(row.get('publish') or '') == 'internal':
            return 'it is internal, his own working talk'
    return ''


def offers(payload=None, directory=None):
    """What the bank offers for a use and a pillar, and what it refuses and why."""
    payload = payload or {}
    d = load(directory)
    if not d['loaded']:
        return {'ok': True, 'loaded': False, 'why': d['why'], 'offers': [], 'refused': [],
                'empty': EMPTY}
    use = str(payload.get('use') or '').strip()
    pillar = str(payload.get('pillar') or '').strip()
    purpose = str(payload.get('purpose') or 'hook').strip()
    rows = d['rows']
    if use:
        rows = [r for r in rows if use in (r.get('use') or [])]
    if pillar:
        rows = [r for r in rows if r.get('pillar') == pillar]
    offers, refused = [], []
    for r in rows:
        why = why_not(r, purpose)
        if why:
            refused.append({'id': r['id'], 'phrase': r['phrase'], 'why': why})
        else:
            offers.append(r)
    out = {'ok': True, 'loaded': True, 'use': use, 'pillar': pillar, 'purpose': purpose,
           'offers': offers, 'refused': refused, 'count': len(offers)}
    if not rows:
        # a concept he has no phrase for is not a gap to fill with the nearest thing
        empty = [e for e in (d.get('empty_slots') or [])
                 if use and use.lower() in json.dumps(e, ensure_ascii=False).lower()]
        out['empty'] = EMPTY
        out['why'] = (empty[0].get('why_empty') if empty else
                      'Nothing in his material for this use, so the tool offers nothing rather '
                      'than the nearest thing.')
    return out


def search(q, directory=None):
    d = load(directory)
    q = str(q or '').strip().lower()
    if not d['loaded']:
        return d
    rows = d['rows']
    if q:
        rows = [r for r in rows if q in json.dumps(r, ensure_ascii=False).lower()]
    counts = {'total': d['count'], 'shown': len(rows),
              'unverified': len([r for r in d['rows'] if str(r.get('check')).lower() == 'unverified']),
              'msa': len([r for r in d['rows'] if r.get('register') == 'MSA']),
              'internal': len([r for r in d['rows'] if r.get('publish') == 'internal']),
              'unsure': len([r for r in d['rows'] if r.get('publish') == 'unsure']),
              'empty_slots': len(d.get('empty_slots') or []),
              'conflicts': len(d.get('conflicts') or [])}
    return {'ok': True, 'loaded': True, 'rows': rows, 'counts': counts, 'rules': rules(),
            'pillars': d.get('pillars') or {}, 'empty_slots': d.get('empty_slots') or [],
            'conflicts': d.get('conflicts') or [], 'meta': d.get('meta') or {}}
