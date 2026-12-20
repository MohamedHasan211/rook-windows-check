# -*- coding: utf-8 -*-
"""His pillars and topics, and the four examples that came with Rook.

The four in seed/pillars.json were written by us from the book and shipped inside the app. He wrote
nothing, so they are examples - and until now every screen called them "your own pillars", which is a
claim about his own data that is not true.

Two sources, in this order:
  * his, written from his own kit when he loads one;
  * the examples, only when his carry nothing.
Whichever is being shown, the screen says which, and when the kit carries no pillars it says that
plainly instead of falling back in silence.
"""
import json
import os

DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), 'Rook')
HIS = os.path.join(DATA_DIR, 'pillars.json')
SEED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    'seed', 'pillars.json')

EXAMPLES = ('Rook carries four example pillars from the book. They are not yours: nothing here was '
            'written by you.')
HIS_LINE = 'These are your pillars, from the kit you loaded.'
NONE_IN_KIT = ('Your kit carries no pillars, so Rook is showing its four examples from the book. They '
               'are not yours.')


def _doc(path):
    """The whole file, because the pillars are not the only thing in it: the off-topics list lives
    beside them and the gate reads it. A reader that kept only the pillars dropped a rule."""
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f) or {}
    except (OSError, ValueError):
        return {}
    if isinstance(d, list):
        return {'pillars': d}
    return d if isinstance(d, dict) else {}


def _load(path):
    rows = _doc(path).get('pillars') or []
    return [p for p in rows if isinstance(p, dict)]


def read():
    """His pillars if he has any, otherwise the examples, and which of the two this is."""
    his = _load(HIS)
    if his:
        doc = _doc(HIS)
        return {'ok': True, 'pillars': his, 'source': 'his', 'count': len(his),
                'topics': sum(len(p.get('topics') or []) for p in his),
                'off_topics': doc.get('off_topics') or [], 'why': HIS_LINE}
    doc = _doc(SEED)
    seed = [p for p in (doc.get('pillars') or []) if isinstance(p, dict)]
    return {'ok': True, 'pillars': seed, 'source': 'examples', 'count': len(seed),
            'topics': sum(len(p.get('topics') or []) for p in seed),
            'off_topics': doc.get('off_topics') or [], 'why': EXAMPLES}


def _check(rows):
    """What is wrong with a pillars list, or nothing. Nothing is written from a list that fails."""
    if not isinstance(rows, list) or not rows:
        return 'no pillars in it'
    seen = set()
    for i, p in enumerate(rows):
        if not isinstance(p, dict):
            return 'pillar %d is not a pillar' % (i + 1)
        pid = str(p.get('id') or '').strip()
        title = str(p.get('title') or '').strip()
        if not pid or not title:
            return 'pillar %d has no id or no title' % (i + 1)
        if pid in seen:
            return 'the id %r is used twice' % pid
        seen.add(pid)
        for j, t in enumerate(p.get('topics') or []):
            if not isinstance(t, dict):
                return 'a topic under %r is not a topic' % title
            tid = str(t.get('id') or '').strip()
            ttitle = str(t.get('title') or '').strip()
            if not tid or not ttitle:
                return 'a topic under %r has no id or no title' % title
            if tid in seen:
                return 'the id %r is used twice' % tid
            seen.add(tid)
    return ''


def write_from_kit(folder):
    """His pillars come in with his kit: pillars.json in the folder, or a pillars key in brand.json.

    A kit with none of that writes nothing and says so; it never falls back to the examples as if they
    were his."""
    folder = str(folder or '').strip()
    if not folder or not os.path.isdir(folder):
        return {'ok': False, 'why': 'No kit folder was given, so no pillars came in.'}
    rows, where = None, ''
    path = os.path.join(folder, 'pillars.json')
    if os.path.isfile(path):
        try:
            with open(path, encoding='utf-8') as f:
                d = json.load(f) or {}
        except (OSError, ValueError) as e:
            return {'ok': False, 'why': 'pillars.json in the kit is not readable: %s' % e}
        rows = d.get('pillars') if isinstance(d, dict) else d
        where = 'pillars.json'
    if rows is None:
        bpath = os.path.join(folder, 'brand.json')
        try:
            with open(bpath, encoding='utf-8') as f:
                brand = json.load(f) or {}
        except (OSError, ValueError):
            brand = {}
        rows = brand.get('pillars')
        where = 'brand.json'
    if not rows:
        return {'ok': False, 'why': NONE_IN_KIT, 'none': True}
    why = _check(rows)
    if why:
        return {'ok': False, 'why': 'The pillars in %s were not used: %s.' % (where, why)}
    # the off-topics list belongs to the same brand: his when his kit carries one, and his empty list
    # when it does not - the seed's list is never smuggled in beside his pillars
    off = []
    if where == 'pillars.json':
        off = (_doc(path).get('off_topics') or [])
    else:
        off = (_doc(os.path.join(folder, 'brand.json')).get('off_topics') or [])
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = HIS + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump({'pillars': rows, 'off_topics': off, 'from': where, 'folder': folder},
                  f, ensure_ascii=False, indent=1)
    os.replace(tmp, HIS)
    got = read()
    return {'ok': True, 'from': where, 'count': got['count'], 'topics': got['topics'],
            'why': ('%d pillars and %d topics came in from %s, and the screens show them from now on.'
                    % (got['count'], got['topics'], where))}


def state():
    """What the screens need: the list, which source it is, and the line that says so."""
    got = read()
    return got
