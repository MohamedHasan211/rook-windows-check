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
# The plain Egyptian title of every row Rook ships, by id. He said the titles read like a textbook and
# he could not choose from them, and that the ones he sees are in a language he does not use. The ids
# and the chapter each row came from stay as they are; only the wording changes. A kit that already
# carries these ids is shown with these titles, which is how a machine that loaded the kit before this
# file existed shows the new wording.
TITLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      'seed', 'pillar_titles.json')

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


def _merge_renderings(base=None, override=None):
    """Combine two kit rendering maps, with the more specific source taking precedence."""
    base = base if isinstance(base, dict) else {}
    override = override if isinstance(override, dict) else {}
    out = dict(base)
    for key, value in override.items():
        if key in ('pillars', 'topics'):
            merged = dict(base.get(key) or {}) if isinstance(base.get(key) or {}, dict) else {}
            if isinstance(value, dict):
                merged.update(value)
            out[key] = merged
        else:
            out[key] = value
    for key in ('pillars', 'topics'):
        if key in out and not isinstance(out[key], dict):
            out[key] = {}
    return out


def _load(path):
    rows = _doc(path).get('pillars') or []
    return [p for p in rows if isinstance(p, dict)]


def _titles():
    """The plain titles, by id: what the screens say instead of the title in the source file."""
    try:
        with open(TITLES, encoding='utf-8') as f:
            d = json.load(f) or {}
    except (OSError, ValueError):
        return {'pillars': {}, 'topics': {}}
    return {'pillars': d.get('pillars') or {}, 'topics': d.get('topics') or {}}


def _plain(rows, titles):
    """Every row with its plain title, and nothing else touched: id, chapter and topics stay."""
    out, renamed = [], 0
    for p in rows or []:
        p = dict(p)
        got = str(titles.get('pillars', {}).get(str(p.get('id') or '')) or '').strip()
        if got:
            p['title'] = got
            renamed += 1
        topics = []
        for t in p.get('topics') or []:
            t = dict(t)
            got = str(titles.get('topics', {}).get(str(t.get('id') or '')) or '').strip()
            if got:
                t['title'] = got
                renamed += 1
            topics.append(t)
        p['topics'] = topics
        out.append(p)
    return out, renamed


def read():
    """His pillars if he has any, otherwise the examples, and which of the two this is."""
    titles = _titles()
    his = _load(HIS)
    if his:
        doc = _doc(HIS)
        rows, renamed = _plain(his, titles)
        return {'ok': True, 'pillars': rows, 'source': 'his', 'count': len(rows),
                'topics': sum(len(p.get('topics') or []) for p in rows),
                'off_topics': doc.get('off_topics') or [],
                'renderings': doc.get('renderings') or {}, 'why': HIS_LINE,
                'plain_titles': renamed}
    doc = _doc(SEED)
    seed = [p for p in (doc.get('pillars') or []) if isinstance(p, dict)]
    rows, renamed = _plain(seed, titles)
    return {'ok': True, 'pillars': rows, 'source': 'examples', 'count': len(rows),
            'topics': sum(len(p.get('topics') or []) for p in rows),
            'off_topics': doc.get('off_topics') or [], 'renderings': {}, 'why': EXAMPLES,
            'plain_titles': renamed}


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
    brand_doc = _doc(os.path.join(folder, 'brand.json'))
    pillar_doc = {}
    path = os.path.join(folder, 'pillars.json')
    if os.path.isfile(path):
        try:
            with open(path, encoding='utf-8') as f:
                d = json.load(f) or {}
        except (OSError, ValueError) as e:
            return {'ok': False, 'why': 'pillars.json in the kit is not readable: %s' % e}
        rows = d.get('pillars') if isinstance(d, dict) else d
        pillar_doc = d if isinstance(d, dict) else {}
        where = 'pillars.json'
    if rows is None:
        rows = brand_doc.get('pillars')
        where = 'brand.json'
    if not rows:
        return {'ok': False, 'why': NONE_IN_KIT, 'none': True}
    why = _check(rows)
    if why:
        return {'ok': False, 'why': 'The pillars in %s were not used: %s.' % (where, why)}
    renderings = _merge_renderings(brand_doc.get('renderings'), pillar_doc.get('renderings'))
    # the off-topics list belongs to the same brand: his when his kit carries one, and his empty list
    # when it does not - the seed's list is never smuggled in beside his pillars
    if where == 'pillars.json':
        off = pillar_doc.get('off_topics') or []
    else:
        off = brand_doc.get('off_topics') or []
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = HIS + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump({'pillars': rows, 'off_topics': off, 'renderings': renderings,
                   'from': where, 'folder': folder}, f, ensure_ascii=False, indent=1)
    os.replace(tmp, HIS)
    got = read()
    return {'ok': True, 'from': where, 'count': got['count'], 'topics': got['topics'],
            'why': ('%d pillars and %d topics came in from %s, and the screens show them from now on.'
                    % (got['count'], got['topics'], where))}


def state():
    """What the screens need: the list, which source it is, and the line that says so."""
    got = read()
    return got
