# -*- coding: utf-8 -*-
"""Learning from his edits, without turning one correction into a rule.

The spec's rules, kept exactly: compare the draft with what he changed, keep his reason when he gives
one, propose a change to the voice profile, the format guide or the evaluation examples, and require
his approval before any of it takes effect. Nothing here says the model learned anything: no weights
change, and the word "learned" does not appear in anything it writes.

What a change record holds: the draft, his version, the diff, the reason, and the proposal it led to.
A proposal is an improve candidate of an uncertain kind, so it waits in shadow like every other
profile change, and one edit never edits the profile by itself.
"""
import difflib
import json
import os
import re
import time

import improve

DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), 'Rook')
DIR = os.path.join(DATA_DIR, 'learning')
EDITS = os.path.join(DIR, 'edits.jsonl')


def _now():
    return time.strftime('%Y-%m-%dT%H:%M:%S')


def _record(row):
    os.makedirs(DIR, exist_ok=True)
    with open(EDITS, 'a', encoding='utf-8') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')
    return row


def diff(draft, edited):
    """What he changed, line by line: removed, added, and the words that moved."""
    a = [l for l in str(draft or '').split('\n')]
    b = [l for l in str(edited or '').split('\n')]
    out = []
    for line in difflib.unified_diff(a, b, lineterm='', n=0):
        if line.startswith('---') or line.startswith('+++') or line.startswith('@@'):
            continue
        if line.startswith('-'):
            out.append({'change': 'removed', 'text': line[1:].strip()})
        elif line.startswith('+'):
            out.append({'change': 'added', 'text': line[1:].strip()})
    words_a = set(re.findall(r'\S+', str(draft or '')))
    words_b = set(re.findall(r'\S+', str(edited or '')))
    return {'changes': out, 'removed_words': sorted(words_a - words_b)[:40],
            'added_words': sorted(words_b - words_a)[:40],
            'same': str(draft or '') == str(edited or '')}


def record(piece_id, draft, edited, reason='', job_id=''):
    """One edit, with his reason, and the diff that a proposal would be built from."""
    d = diff(draft, edited)
    row = {'at': _now(), 'piece_id': str(piece_id or ''), 'job_id': str(job_id or ''),
           'reason': str(reason or '')[:500], 'same': d['same'],
           'changes': d['changes'][:40], 'added_words': d['added_words'],
           'removed_words': d['removed_words'],
           'draft_sha': _sha(draft)[:16], 'edited_sha': _sha(edited)[:16]}
    return _record(row)


def _sha(text):
    import hashlib
    return hashlib.sha256(str(text or '').encode('utf-8')).hexdigest()


def edits(limit=20):
    rows = []
    try:
        with open(EDITS, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        rows.append(json.loads(line))
                    except ValueError:
                        continue
    except FileNotFoundError:
        return []
    return rows[-int(limit):][::-1]


def repeated(rows=None, times=3):
    """Words he keeps adding or keeps cutting. Three times is a pattern; once is an edit."""
    rows = rows if rows is not None else edits(200)
    add, cut = {}, {}
    for r in rows:
        for w in r.get('added_words') or []:
            add[w] = add.get(w, 0) + 1
        for w in r.get('removed_words') or []:
            cut[w] = cut.get(w, 0) + 1
    return {'added': sorted([(w, n) for w, n in add.items() if n >= times], key=lambda x: -x[1]),
            'removed': sorted([(w, n) for w, n in cut.items() if n >= times], key=lambda x: -x[1])}


def propose(piece_id, draft, edited, reason='', path='seed/brand.json', before=None, after=None):
    """Turn an edit into a candidate for the profile, and hand it to the loop, where it waits for him."""
    row = record(piece_id, draft, edited, reason)
    if before is None or after is None:
        return {'ok': False, 'why': 'a proposal needs the words before and after: an edit alone is not a '
                                    'rule', 'edit': row}
    got = improve.propose('profile_update', path, before, after,
                          'his edit on %s: %s' % (piece_id, str(reason or '')[:200]), [])
    if not got.get('ok'):
        return {'ok': False, 'why': got.get('why'), 'edit': row}
    return {'ok': True, 'edit': row, 'candidate': got['candidate'],
            'waits_for_him': True,
            'why': 'the proposal is an uncertain change, so it waits for his approval like every other '
                   'profile change'}


def state():
    rows = edits(50)
    rep = repeated(rows)
    return {'ok': True, 'edits': len(rows), 'repeated': rep,
            'note': ('These are his edits, not a model learning: nothing here changes the model, and a '
                     'proposal only takes effect when he approves it.'),
            'why': '' if rows else 'he has not edited a draft on this machine yet'}
