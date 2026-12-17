# -*- coding: utf-8 -*-
"""The aims a post can have: a list he picks from and searches, not a sentence he has to invent.

He said he does not know where he writes the aim or how he picks one, and that he wants the choice to
be a dropdown of every possible aim - fifty, a hundred, two hundred - with a search in it.

So this is that list. Where it comes from, and nothing else:

  * the goal words this tool already acts on when it writes a brief (rooklib.GOALS: be known, save,
    reply, buy). They come first because they are the aims Rook already uses;
  * the aims he adds himself, kept on his disk, so an aim he adds is there next time.

Nothing here invents an aim about his business. An aim this file made up would put a word in his mouth
that he never chose, and every prompt is written from the aim he picked, so a made-up aim would be
written into a post as though it were his.

The order is stable: the goal words first, then his own in the order he added them, so the list does
not move under his hand. A search matches the aim's words in any order and ignores case.
"""
import json
import os
import re

DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), 'Rook')
STORE = os.path.join(DATA_DIR, 'aims.json')

# The goal words the brief already uses. Held here as a copy so this file needs no import of the core,
# and tests/py/test_aims.py fails if the two ever drift apart.
SEED = ('be known', 'save', 'reply', 'buy')
SEED_SOURCE = 'the goal words the brief already uses'
HIS_SOURCE = 'added by him'

MAX_LEN = 120
WORD = re.compile(r"[a-z0-9']+")


def _read():
    try:
        with open(STORE, encoding='utf-8') as f:
            got = json.load(f)
    except (OSError, ValueError):
        return []
    rows = got.get('aims') if isinstance(got, dict) else got
    out = []
    for r in rows or []:
        aim = str((r or {}).get('aim') or '').strip()
        if not aim:
            continue
        out.append({'aim': aim, 'source': str((r or {}).get('source') or HIS_SOURCE),
                    'added_on': str((r or {}).get('added_on') or '')})
    return out


def _write(rows):
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = STORE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump({'aims': rows}, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STORE)


def all_aims():
    """The goal words first, then his own in the order he added them, with no aim twice."""
    out, seen = [], set()
    for g in SEED:
        out.append({'aim': g, 'source': SEED_SOURCE, 'added_on': ''})
        seen.add(g.lower())
    for r in _read():
        if r['aim'].lower() in seen:
            continue
        out.append(r)
        seen.add(r['aim'].lower())
    return out


def find(aim):
    """The entry for this aim, or None. Case and spacing are not the difference between two aims."""
    got = ' '.join(str(aim or '').split()).lower()
    if not got:
        return None
    return next((a for a in all_aims() if a['aim'].lower() == got), None)


def search(q=''):
    """Every aim whose words all appear in the query, in any order. An empty query is the whole list."""
    words = WORD.findall(str(q or '').lower())
    rows = all_aims()
    if not words:
        return rows
    out = []
    for a in rows:
        hay = ' '.join(WORD.findall(a['aim'].lower()))
        if all(w in hay for w in words):
            out.append(a)
    return out


def add(aim):
    """Keep an aim he typed. The same aim twice is the one aim already there, not a second row."""
    text = ' '.join(str(aim or '').split())
    if not text:
        return {'ok': False, 'why': 'An aim with no words in it was not kept.'}
    if len(text) > MAX_LEN:
        return {'ok': False, 'why': 'That aim is %d characters; the list keeps aims up to %d.'
                                    % (len(text), MAX_LEN)}
    there = find(text)
    if there:
        return {'ok': True, 'kept': False, 'aim': there['aim'], 'aims': all_aims(),
                'why': 'That aim is already in the list.'}
    rows = _read()
    rows.append({'aim': text, 'source': HIS_SOURCE,
                 'added_on': __import__('time').strftime('%Y-%m-%d')})
    _write(rows)
    return {'ok': True, 'kept': True, 'aim': text, 'aims': all_aims()}


def state():
    rows = all_aims()
    return {'ok': True, 'count': len(rows), 'seed': len(SEED), 'aims': rows,
            'why': 'The goal words the brief already uses, and the aims he added himself. Nothing '
                   'else is in the list.'}
