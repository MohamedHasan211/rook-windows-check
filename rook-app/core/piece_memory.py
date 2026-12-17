# -*- coding: utf-8 -*-
"""What he published, what came back, and what that can honestly be used for.

Rook made a piece and forgot it. The record held the piece's stamp and the numbers he typed against
it, but nothing joined the two, and nothing looked back at them when the next piece was written. So
every post started from zero and could repeat the one before it.

This reads his own record: the `piece` events (what it was, where, when, whether it went out) and the
`piece_reading` events (the numbers, with the page they were read from, the date, and who read them).
One history per piece, joined on the piece's id.

What it will not do is say why. A handful of posts on one account, with no control and no split, is
association: this one did better than that one, and that is all that can be said. Every line this file
produces carries the count it rests on, and the words it uses are chosen so it cannot be read as
cause: "did better", never "because".
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# The measures a reading can carry, in the order a person would read them.
MEASURES = ('reach', 'engagement', 'likes', 'comments', 'shares', 'saves')
CAUSE_WORDS = re.compile(r'\b(because|caused|causes|due to|led to|leads to|made it|drives|drove)\b', re.I)


def _events():
    """His record, read the way the core reads it. Imported here so this module has no opinion about
    where the file is: the core owns that path."""
    import rooklib
    return rooklib.read_events()


def history(limit=200):
    """One row per piece, newest last: what it was, where and when, and the numbers that came back."""
    pieces, readings = {}, []
    for e in _events():
        if e.get('kind') == 'piece' and e.get('pid'):
            row = pieces.setdefault(e['pid'], {'pid': e['pid'], 'ts': e.get('ts') or '',
                                               'numbers': {}, 'sources': []})
            row.update({'type': e.get('layer_type') or '', 'platform': e.get('platform') or '',
                        'pillar': e.get('pillar') or '', 'topic': e.get('topic') or '',
                        'shape': e.get('shape') or '', 'hook': e.get('hook') or '',
                        'published': bool(e.get('published')),
                        'words': str(e.get('words') or '')[:2000],
                        'stamp': (e.get('stamp') or {}).get('state') or ''})
        elif e.get('kind') == 'piece_reading' and e.get('pid'):
            readings.append(e)
    for r in readings:
        row = pieces.get(r.get('pid'))
        if not row:
            continue
        for m in MEASURES:
            if r.get(m) not in (None, ''):
                row['numbers'][m] = r[m]
        src = str(r.get('source') or '')
        if src and src not in row['sources']:
            row['sources'].append(src)
        row['read_on'] = r.get('date') or row.get('read_on') or ''
        row['origin'] = r.get('origin') or row.get('origin') or ''
    rows = sorted(pieces.values(), key=lambda x: x.get('ts') or '')
    return rows[-limit:]


def _rate(row):
    """One number to compare pieces by, and only when the reading supports it.

    Engagement over reach is the only ratio two pieces can be put side by side on. With no reach there
    is no ratio, and a piece with no ratio is left out of the comparison rather than scored zero.
    """
    n = row.get('numbers') or {}
    try:
        reach = float(n.get('reach') or 0)
        eng = float(n.get('engagement') or 0)
    except (TypeError, ValueError):
        return None
    if reach <= 0 or eng <= 0:
        return None
    return eng / reach


def brief(pillar=None, topic=None, limit=3, same_type=None):
    """What the next piece can use: what he already said, and what did better or worse.

    `said` is the earlier lines themselves, so the writer can avoid repeating them. `best` and
    `weakest` are two pieces with a number, their measure and the size of the sample - and nothing
    about why. With no numbers, `why` says there are none and nothing is compared.
    """
    rows = [r for r in history() if r.get('published') or r.get('words')]
    near = [r for r in rows if (not pillar or r.get('pillar') == pillar)
            and (not topic or r.get('topic') == topic)] or rows
    said = [{'pid': r['pid'], 'ts': r.get('ts'), 'words': r['words']}
            for r in near if r.get('words')][-limit:]
    scored = [r for r in near if _rate(r) is not None]
    out = {'said': said, 'sample': len(scored), 'best': None, 'weakest': None,
           'measure': 'engagement over reach', 'note': '', 'why': ''}
    if not scored:
        out['why'] = ('No piece has numbers that can be compared: nothing has a reach and an '
                      'engagement recorded against it yet. So nothing is said about what did better.')
        return out
    best = max(scored, key=_rate)
    worst = min(scored, key=_rate)
    out['best'] = {'pid': best['pid'], 'ts': best.get('ts'), 'rate': round(_rate(best), 4),
                   'numbers': best.get('numbers'), 'sources': best.get('sources')}
    out['weakest'] = {'pid': worst['pid'], 'ts': worst.get('ts'), 'rate': round(_rate(worst), 4),
                      'numbers': worst.get('numbers'), 'sources': worst.get('sources')}
    out['note'] = ('%d piece%s carry a number that can be compared. With a sample this small, and no '
                   'control, this is association and not cause: it says which piece did better, not '
                   'why, and it must not be written as a reason.'
                   % (len(scored), '' if len(scored) == 1 else 's'))
    return out


def said_lines(briefing, width=160):
    """The earlier lines as the prompt prints them: one line each, cut, with the date they went out."""
    out = []
    for s in (briefing or {}).get('said') or []:
        text = re.sub(r'\s+', ' ', str(s.get('words') or '')).strip()
        if not text:
            continue
        if len(text) > width:
            text = text[:width].rstrip() + '…'
        out.append('%s (%s): %s' % (s.get('pid'), s.get('ts') or 'no date', text))
    return out


def safe(text):
    """True when a sentence about the numbers does not claim cause. Used by the test on every line
    this module writes."""
    return not CAUSE_WORDS.search(str(text or ''))
