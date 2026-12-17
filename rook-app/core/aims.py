# -*- coding: utf-8 -*-
"""The aims a post can have: a list he picks from and searches, not a sentence he has to invent.

He said he does not know where he writes the aim or how he picks one, and that he wants a dropdown of
every possible aim - not two or three, a long list - with main aims and sub-aims inside them, and a
search in it. He also said where the list comes from: the model generates it from the brand. That is
not wired yet, because a model costs his money and he has not named one. So this holds the shape now
and the generation fills it later.

Where an aim in this list comes from, and nothing else:

  * the floor: the goal words the brief already acts on (rooklib.GOALS: be known, save, reply, buy).
    They are main aims, they stay, and nothing replaces them;
  * his own: an aim he adds himself, kept on his disk, so it is there next time;
  * generated: an aim the model writes from the brand kit and the month's theme. None of those exist
    yet. When they do, each one records which kit it came from, so when the brand changes and the
    aims are generated again, an aim from the old brand is marked as belonging to it instead of being
    silently mixed in with the new ones. Nothing is deleted: his published pieces point at these aims.

The shape is one record per aim: an id, its words, the main aim it sits under (empty for a main aim),
where it came from, the kit it came from when it was generated, and when he last picked it. A main aim
can hold sub-aims, and the picker shows them as groups.

The order is stable: the floor first, then his own, then the generated ones, each group in the order
it was written, so the list does not move under his hand.
"""
import hashlib
import json
import os
import re
import time

DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), 'Rook')
STORE = os.path.join(DATA_DIR, 'aims.json')

# The goal words the brief already uses. Held here as a copy so this file needs no import of the core,
# and tests/py/test_aims.py fails if the two ever drift apart.
SEED = ('be known', 'save', 'reply', 'buy')

FLOOR = 'floor'
HIS = 'his'
GENERATED = 'generated'

SOURCE_TEXT = {
    FLOOR: 'the goal words the brief already uses',
    HIS: 'added by him',
    GENERATED: 'generated from the brand',
}

MAX_LEN = 120
WORD = re.compile(r"[a-z0-9']+")


def _norm(v):
    return ' '.join(str(v or '').split())


def aim_id(text):
    """A stable id for one aim: the same words are the same aim, whoever wrote them."""
    return 'am-' + hashlib.sha1(_norm(text).lower().encode('utf-8')).hexdigest()[:10]


def kit_id(folder):
    """Which brand kit an aim came from: the kit's name and a fingerprint of its file.

    A fingerprint, not a date: when the kit is edited the fingerprint changes, so a generated aim can
    be marked as belonging to the brand it was written from, and the picker can say so."""
    path = os.path.join(str(folder or ''), 'brand.json')
    try:
        with open(path, 'rb') as f:
            raw = f.read()
    except OSError:
        return {'kit': '', 'kit_sha': ''}
    try:
        name = str((json.loads(raw.decode('utf-8')) or {}).get('name') or '')
    except (ValueError, UnicodeDecodeError):
        name = ''
    return {'kit': name, 'kit_sha': hashlib.sha1(raw).hexdigest()[:12]}


def _row(aim, source, parent='', kit='', kit_sha='', added_on='', used_on=''):
    text = _norm(aim)
    return {'id': aim_id(text), 'aim': text, 'parent': str(parent or ''),
            'source': source if source in SOURCE_TEXT else HIS,
            'kit': str(kit or ''), 'kit_sha': str(kit_sha or ''),
            'added_on': str(added_on or ''), 'used_on': str(used_on or '')}


def _read():
    """What is on his disk, read so that a file written before aims had ids still loads."""
    try:
        with open(STORE, encoding='utf-8') as f:
            got = json.load(f)
    except (OSError, ValueError):
        return []
    rows = got.get('aims') if isinstance(got, dict) else got
    out = []
    for r in rows or []:
        r = r or {}
        text = _norm(r.get('aim'))
        if not text:
            continue
        src = str(r.get('source') or '')
        if src in (FLOOR, SOURCE_TEXT[FLOOR]):
            src = FLOOR
        elif src in (HIS, SOURCE_TEXT[HIS]):
            src = HIS
        elif src in (GENERATED, SOURCE_TEXT[GENERATED]):
            src = GENERATED
        else:
            src = HIS
        out.append(_row(text, src, r.get('parent') or r.get('parent_id') or '',
                        r.get('kit') or '', r.get('kit_sha') or '',
                        r.get('added_on') or '', r.get('used_on') or ''))
    return out


def _write(rows):
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = STORE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump({'aims': rows}, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STORE)


def _all():
    """The floor first, then his own, then the generated ones, with no aim twice and no parent lost."""
    out, seen = [], set()
    for g in SEED:
        r = _row(g, FLOOR)
        out.append(r)
        seen.add(r['id'])
    stored = _read()
    for want in (HIS, GENERATED, FLOOR):
        for r in stored:
            if r['source'] != want or r['id'] in seen:
                continue
            out.append(r)
            seen.add(r['id'])
    # a parent that is not in the list is not a group: the aim becomes a main aim rather than a child
    # of something that cannot be shown
    ids = {r['id'] for r in out}
    for r in out:
        if r['parent'] and r['parent'] not in ids:
            r['parent'] = ''
        if r['parent'] == r['id']:
            r['parent'] = ''
    return out


def _mark(rows, current_sha=''):
    """Say which entries come from an earlier brand. His own words are never stale: only a generated
    aim can belong to a brand that has since changed."""
    out = []
    for r in rows:
        r = dict(r)
        r['stale'] = bool(r['source'] == GENERATED and r['kit_sha'] and current_sha
                          and r['kit_sha'] != current_sha)
        if r['stale']:
            r['from_older_brand'] = 'from an earlier brand%s' % ((': ' + r['kit']) if r['kit'] else '')
        out.append(r)
    return out


def tree(current_sha=''):
    """The picker's groups: each main aim with the sub-aims under it."""
    rows = _mark(_all(), current_sha)
    mains = [r for r in rows if not r['parent']]
    kids = {}
    for r in rows:
        if r['parent']:
            kids.setdefault(r['parent'], []).append(r)
    out = []
    for m in mains:
        g = dict(m)
        g['children'] = kids.get(m['id'], [])
        out.append(g)
    # a sub-aim whose parent is there always shows under it, so nothing is lost from the picker
    return out


def all_aims(current_sha=''):
    """Every aim, flat, each one carrying the name of the main aim it sits under."""
    rows = _mark(_all(), current_sha)
    names = {r['id']: r['aim'] for r in rows}
    out = []
    for r in rows:
        g = dict(r)
        g['parent_aim'] = names.get(r['parent'], '')
        out.append(g)
    return out


def find(aim='', ident='', current_sha=''):
    """The entry for this aim or id, or None. Case and spacing are not the difference between two."""
    want = _norm(aim).lower()
    for r in all_aims(current_sha):
        if ident and r['id'] == ident:
            return r
        if want and r['aim'].lower() == want:
            return r
    return None


def search(q='', current_sha=''):
    """Every aim whose words all appear in the query, in any order, with its group. An empty query is
    the whole list."""
    words = WORD.findall(_norm(q).lower())
    rows = all_aims(current_sha)
    if not words:
        return rows
    out = []
    for r in rows:
        hay = ' '.join(WORD.findall((r['aim'] + ' ' + r['parent_aim']).lower()))
        if all(w in hay for w in words):
            out.append(r)
    return out


def add(aim, parent='', current_sha=''):
    """Keep an aim he typed, under a main aim when he says which. The same aim twice is the one aim
    already there, not a second row."""
    text = _norm(aim)
    if not text:
        return {'ok': False, 'why': 'An aim with no words in it was not kept.'}
    if len(text) > MAX_LEN:
        return {'ok': False, 'why': 'That aim is %d characters; the list keeps aims up to %d.'
                                    % (len(text), MAX_LEN)}
    there = find(text, current_sha=current_sha)
    if there:
        return {'ok': True, 'kept': False, 'aim': there['aim'], 'entry': there,
                'tree': tree(current_sha), 'aims': all_aims(current_sha),
                'why': 'That aim is already in the list.'}
    par = find(aim=str(parent or ''), ident=str(parent or ''), current_sha=current_sha) if parent else None
    if par and par['parent']:
        par = find(ident=par['parent'], current_sha=current_sha)   # a group is one level deep
    rows = _read()
    rows.append(_row(text, HIS, (par or {}).get('id') or '', '', '',
                     time.strftime('%Y-%m-%d')))
    _write(rows)
    got = find(text, current_sha=current_sha)
    return {'ok': True, 'kept': True, 'aim': text, 'entry': got,
            'tree': tree(current_sha), 'aims': all_aims(current_sha)}


def add_generated(rows, kit=None, parent='', current_sha=''):
    """Keep aims the model generated from the brand. Not wired to a model: this is the door it will
    come through, and the record it leaves - which kit, and under which main aim.

    A generated aim that is already there is not written twice, and an aim he wrote himself is never
    turned into a generated one."""
    kit = kit or {}
    kit_name = str(kit.get('kit') or '')
    kit_sha = str(kit.get('kit_sha') or '')
    have = _all()
    kept, skipped = [], []
    for item in rows or []:
        text = _norm(item.get('aim') if isinstance(item, dict) else item)
        if not text:
            continue
        par = _norm((item or {}).get('parent') if isinstance(item, dict) else '') or _norm(parent)
        hit = next((r for r in have if r['aim'].lower() == text.lower()), None)
        if hit:
            skipped.append({'aim': text, 'why': 'already in the list'})
            continue
        prow = next((r for r in have if r['aim'].lower() == par.lower()), None) if par else None
        row = _row(text, GENERATED, (prow or {}).get('id') or '', kit_name, kit_sha,
                   time.strftime('%Y-%m-%d'))
        have.append(row)
        kept.append(row)
    if kept:
        _write(_read() + kept)
    return {'ok': True, 'kept': kept, 'skipped': skipped, 'count': len(kept),
            'tree': tree(current_sha)}


def pick(ident='', aim='', current_sha=''):
    """The aim he picked, stamped with when he picked it. A generated aim keeps its parent and the
    kit it came from: picking it does not turn it into one of his own words."""
    got = find(aim=aim, ident=ident, current_sha=current_sha)
    if not got:
        return {'ok': False, 'why': 'That aim is not in the list, so nothing was picked.'}
    rows = _read()
    rows.append(_row(got['aim'], got['source'], got['parent'], got['kit'], got['kit_sha'],
                     got['added_on'], time.strftime('%Y-%m-%d')))
    # the newest row for an aim wins, so the stamp is the last one written
    seen, keep = set(), []
    for r in reversed(rows):
        if r['id'] in seen:
            continue
        seen.add(r['id'])
        keep.append(r)
    _write(list(reversed(keep)))
    got = find(ident=got['id'], current_sha=current_sha)
    return {'ok': True, 'entry': got}


def state(current_sha=''):
    rows = all_aims(current_sha)
    groups = tree(current_sha)
    counts = {FLOOR: 0, HIS: 0, GENERATED: 0}
    for r in rows:
        counts[r['source']] = counts.get(r['source'], 0) + 1
    return {'ok': True, 'count': len(rows), 'mains': len(groups), 'counts': counts,
            'stale': sum(1 for r in rows if r['stale']),
            'aims': rows, 'tree': groups,
            'why': 'The goal words the brief already uses, the aims he added, and the aims generated '
                   'from the brand. Nothing else is in the list.'}
