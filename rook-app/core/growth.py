# -*- coding: utf-8 -*-
"""The brain grows; the code does not.

Nothing here edits a file. It turns the evidence the tool already holds into proposals about its own
rules, layers and prompts, each with what would change, why, the evidence that prompted it, and the
check that would prove it. A proposal is adopted only after that check has been run against his own
past work and recorded; an unproven change to a rule is how a tool starts flattering itself.
"""
import json
import os
import time

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), '.config', 'Rook')
LOG = os.path.join(DATA_DIR, 'growth.json')

import sys  # noqa: E402

sys.path.insert(0, HERE)
import reader  # noqa: E402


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


def load():
    d = _read(LOG, None) or {}
    if 'changes' not in d:
        d = {'changes': []}
    return d


def save(d):
    _write(LOG, d)
    return d


def _now():
    return time.strftime('%Y-%m-%dT%H:%M:%S')


def evidence():
    """What the tool already knows about its own gaps. No new collection, no guessing."""
    out = []
    led = reader.load()
    gaps = {}
    for g in led.get('gaps') or []:
        key = str(g.get('said') or '')
        gaps.setdefault(key, []).append(g)
    for said, items in gaps.items():
        out.append({'kind': 'a gap it recorded', 'said': said, 'count': len(items),
                    'where': items[-1].get('url') or '', 'platform': items[-1].get('platform') or ''})
    # the layer tables' own notes, grouped by the kind of note rather than listed 1,749 times: a
    # screen with a thousand proposals on it is not growth, it is a wall
    try:
        import layers
        import re as _re
        groups = {}
        for v in layers.validate_all():
            for note in (v.get('notes') or []):
                shape = _re.sub(r'^[A-Za-z0-9_-]+ ', '', str(note))
                shape = _re.sub(r'\d+', 'N', shape)[:120]
                g = groups.setdefault(shape, {'count': 0, 'files': []})
                g['count'] += 1
                if len(g['files']) < 3:
                    g['files'].append(v.get('file') or '')
        for shape, g in groups.items():
            out.append({'kind': 'a layer note', 'said': shape, 'count': g['count'],
                        'where': ', '.join(g['files'])})
    except Exception:  # noqa: BLE001
        pass
    return out


def proposals():
    """One proposal per piece of evidence that has not already been proposed, each with its proof."""
    d = load()
    have = {str(c.get('evidence_key')) for c in d['changes']}
    made = []
    for e in evidence():
        key = e['kind'] + '|' + e['said']
        if key in have:
            continue
        what = ''
        why = ''
        proof = ''
        if e['kind'] == 'a gap it recorded':
            if e['said'].startswith('stopped:'):
                what = 'Teach no new rule. Record the stop and leave the page alone until the next slot.'
                why = 'The page showed a challenge or a warning, and the contract already says stop.'
                proof = 'Re-read the same page later: the stop must appear once, not twice, and no number may be filed from it.'
            elif 'I do not know this screen' in e['said']:
                what = 'Add this view to the map for %s, with the labels the page uses.' % (e['platform'] or 'the platform')
                why = 'A page it was not taught is a gap; teaching the view is how the gap closes.'
                proof = 'Replay the recorded page text through the page reader: it must produce the numbers and no gap.'
            else:
                what = 'Record what the page did show, and leave the missing label as a gap.'
                why = 'A label with no number beside it is a gap, not a zero.'
                proof = 'Replay the page text: the numbers it showed must come back, and the missing label must stay a gap.'
        else:
            what = 'Write the missing part of the rule in the table: ' + e['said']
            why = 'A layer that does not say what it may not read cannot be checked against what he asked for.'
            proof = 'Run the validator over the corrected table: the note must disappear and nothing else may change.'
        made.append({'id': 'gr-' + str(len(d['changes']) + len(made) + 1).zfill(3),
                     'at': _now(), 'evidence_key': key, 'evidence': e,
                     'what': what, 'why': why, 'proof': proof, 'state': 'proposed',
                     'proved': None})
    if made:
        d['changes'].extend(made)
        save(d)
    return made


def prove(change_id, passed, note=''):
    """Record the result of the check. Nothing is adopted without one."""
    d = load()
    for c in d['changes']:
        if c['id'] == change_id:
            c['proved'] = {'at': _now(), 'passed': bool(passed), 'note': str(note or '')[:300]}
            c['state'] = 'proved' if passed else 'sent back'
            save(d)
            return {'ok': True, 'change': c}
    return {'ok': False, 'why': 'There is no proposal with that id.'}


def adopt(change_id):
    """A change stands only if it proved itself on his past work."""
    d = load()
    for c in d['changes']:
        if c['id'] == change_id:
            if not c.get('proved'):
                return {'ok': False, 'why': 'This change has not been proved on his past work, so it '
                                            'is not adopted. An unproven change to a rule is how a '
                                            'tool starts flattering itself.'}
            if not c['proved'].get('passed'):
                return {'ok': False, 'why': 'This change was sent back by its own check, so it is not '
                                            'adopted.'}
            c['state'] = 'adopted'
            c['adopted'] = _now()
            save(d)
            return {'ok': True, 'change': c}
    return {'ok': False, 'why': 'There is no proposal with that id.'}


def state():
    """The short screen: what changed, why, and what proved it. Newest first."""
    d = load()
    rows = sorted(d['changes'], key=lambda c: (c.get('state') != 'proposed', c.get('at') or ''),
                  reverse=False)
    counts = {}
    for c in rows:
        counts[c['state']] = counts.get(c['state'], 0) + 1
    # the screen stays short: the open proposals first, then the few most recent that were settled
    open_rows = [c for c in rows if c['state'] in ('proposed', 'proved')]
    settled = [c for c in rows if c['state'] not in ('proposed', 'proved')]
    settled.sort(key=lambda c: c.get('at') or '', reverse=True)
    shown = open_rows[:8] + settled[:4]
    return {'ok': True, 'changes': shown, 'counts': counts, 'total': len(rows),
            'rule': 'It changes its rules, its layers and its prompts, never its own code. A change '
                    'stands only after its check has been run on his past work.',
            'learned': [{'at': c.get('adopted') or c.get('at'), 'what': c['what'], 'why': c['why'],
                         'proved': (c.get('proved') or {}).get('note') or ''}
                        for c in rows if c['state'] == 'adopted'][:20]}
