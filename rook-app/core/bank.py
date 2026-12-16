# -*- coding: utf-8 -*-
"""The material bank: everything he owns, with the three things that make it usable.

An item is a font, a mark, a photograph, a clip, a piece of music or a template. It is in the bank
with its name, where it came from, and what it may be used for. It becomes usable only when it
carries a licence, the day that licence was read or granted, and where it came from. An item
without those three is kept and shown as not usable, because a bank that quietly drops what it
cannot vouch for is worse than one that says what it is missing.
"""
import json
import os
import re
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), '.config', 'Rook')
BANK = os.path.join(DATA_DIR, 'bank.json')
KIT = os.path.join(APP_DIR, 'brand-src')

KINDS = ('font', 'mark', 'photo', 'clip', 'music', 'template', 'other')
DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def _read(path, default):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return default


def _write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def _today():
    return time.strftime('%Y-%m-%d')


def load():
    d = _read(BANK, None) or {}
    if 'items' not in d:
        d = {'items': [], 'made': _today()}
    return d


def save(d):
    _write(BANK, d)
    return d


def missing(item):
    """What this item still needs before a piece may use it. Empty means usable."""
    out = []
    if not str(item.get('licence') or '').strip():
        out.append('the licence')
    if not DATE.match(str(item.get('date') or '')):
        out.append('the day the licence was read or granted, as YYYY-MM-DD')
    if not str(item.get('from') or '').strip():
        out.append('where it came from')
    if not str(item.get('kind') or '').strip() or str(item.get('kind')) not in KINDS:
        out.append('what it is: ' + ', '.join(KINDS))
    if not str(item.get('name') or '').strip():
        out.append('a name')
    return out


def shape(item):
    """One item as the screen shows it, with the verdict on whether it is usable."""
    miss = missing(item)
    out = dict(item)
    out['usable'] = not miss
    out['missing'] = miss
    return out


def refusal(item):
    """Why this item cannot go into a piece yet, in the words the screen shows, or ''."""
    miss = missing(item)
    if not miss:
        return ''
    return ('This file is in the material bank and cannot go into a piece yet. It needs: %s. '
            'Write them on the bank card and it can be used.' % '; '.join(miss))


def _key(path):
    return os.path.normcase(os.path.abspath(str(path or '').strip()))


def check_use(payload=None):
    """The gate at the point of use: may this file go into a piece.

    A file that is not in the bank is not the bank's to refuse, and it is not refused here. A file
    that is in the bank is refused until it carries its licence, the day it was read or granted,
    and where it came from, and the refusal names what is missing rather than saying no."""
    payload = payload or {}
    want = str(payload.get('path') or '').strip()
    if not want:
        return {'ok': True, 'in_bank': False, 'why': 'No file was named, so the bank has nothing to '
                'refuse.'}
    hit = None
    for it in load()['items']:
        p = str(it.get('path') or '').strip()
        if p and _key(p) == _key(want):
            hit = it
            break
    if hit is None:
        return {'ok': True, 'in_bank': False}
    why = refusal(hit)
    if not why:
        return {'ok': True, 'in_bank': True, 'item': shape(hit)}
    return {'ok': False, 'in_bank': True, 'refused_by': 'the material bank',
            'missing': missing(hit), 'item': shape(hit),
            'why': why + ' Nothing was judged and nothing was filed.'}


def add(payload, directory=None):
    d = load()
    name = str(payload.get('name') or '').strip()
    if not name:
        return {'ok': False, 'message': 'An item needs a name.'}
    kind = str(payload.get('kind') or '').strip().lower()
    if kind and kind not in KINDS:
        return {'ok': False, 'message': 'What it is has to be one of: ' + ', '.join(KINDS) + '.'}
    item = {
        'id': 'bk-' + uuid.uuid4().hex[:10],
        'name': name,
        'kind': kind,
        'path': str(payload.get('path') or '').strip(),
        'licence': str(payload.get('licence') or '').strip(),
        'date': str(payload.get('date') or '').strip(),
        'from': str(payload.get('from') or '').strip(),
        'notes': str(payload.get('notes') or '').strip()[:400],
        'added': _today(),
    }
    if item['date'] and not DATE.match(item['date']):
        return {'ok': False, 'message': 'The date looks like 2026-12-17.'}
    d['items'].append(item)
    save(d)
    return {'ok': True, 'item': shape(item), 'items': len(d['items'])}


def update(payload, directory=None):
    d = load()
    want = str(payload.get('id') or '')
    for it in d['items']:
        if it.get('id') == want:
            for k in ('name', 'kind', 'path', 'licence', 'date', 'from', 'notes'):
                if k in payload:
                    it[k] = str(payload.get(k) or '').strip()
            if it.get('date') and not DATE.match(it['date']):
                return {'ok': False, 'message': 'The date looks like 2026-12-17.'}
            save(d)
            return {'ok': True, 'item': shape(it)}
    return {'ok': False, 'message': 'There is no item with that id in the bank.'}


def remove(payload, directory=None):
    d = load()
    want = str(payload.get('id') or '')
    before = len(d['items'])
    d['items'] = [x for x in d['items'] if x.get('id') != want]
    if len(d['items']) == before:
        return {'ok': False, 'message': 'There is no item with that id in the bank.'}
    save(d)
    return {'ok': True, 'items': len(d['items'])}


def scan(directory=None):
    """The kit folder is the bank's first shelf: its fonts and its marks, with no licence written
    yet, so they appear as not usable until he fills the three fields in."""
    d = load()
    have = {str(x.get('path') or '') for x in d['items']}
    added = 0
    root = KIT if os.path.isdir(KIT) else ''
    if root:
        for base, _dirs, files in os.walk(root):
            for f in files:
                p = os.path.join(base, f)
                if p in have:
                    continue
                low = f.lower()
                if low.endswith(('.ttf', '.otf', '.woff', '.woff2')):
                    kind = 'font'
                elif low.endswith('.svg'):
                    kind = 'mark'
                elif low.endswith(('.png', '.jpg', '.jpeg', '.webp')):
                    kind = 'photo'
                elif low.endswith(('.mp4', '.mov', '.webm')):
                    kind = 'clip'
                elif low.endswith(('.mp3', '.wav', '.m4a', '.aac')):
                    kind = 'music'
                else:
                    continue
                d['items'].append({'id': 'bk-' + uuid.uuid4().hex[:10], 'name': f, 'kind': kind,
                                   'path': p, 'licence': '', 'date': '', 'from': '', 'notes': '',
                                   'added': _today()})
                added += 1
    save(d)
    return {'ok': True, 'added': added, 'items': len(d['items'])}


def listing(payload=None, directory=None):
    payload = payload or {}
    q = str(payload.get('q') or '').strip().lower()
    items = [shape(x) for x in load()['items']]
    if q:
        items = [x for x in items if q in json.dumps(x, ensure_ascii=False).lower()]
    items.sort(key=lambda x: (not x['usable'], str(x.get('kind') or ''), str(x.get('name') or '')))
    return {'ok': True, 'items': items, 'count': len(items),
            'usable': len([x for x in items if x['usable']]),
            'kinds': list(KINDS),
            'rule': 'An item is usable in a piece only with a licence, the day it was read or '
                    'granted, and where it came from. Everything else is kept and shown as not '
                    'usable.'}
