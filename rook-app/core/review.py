# -*- coding: utf-8 -*-
"""The review stage: every check this build can run, in code first, and one line that names the first
thing wrong.

The spec is exact about the order. Exact rules run in code; a model's opinion is only for what code
cannot decide, and no judge may call a piece on-brand without the rules and the evidence. So this
module composes, in one place and in one order:

  * the format's own rules (word and character counts, slides, labels, markers, duration);
  * the brand kit's rules, through the police that already reads the kit;
  * the evidence and the fact: a quotation or a number that traces to neither is named;
  * repetition against what he has already published, by shingles, with the piece it repeats.

What it will not do: give a score. Every line says which rule, what it found, and where.
"""
import re

import brand_police
import formats
import humanizer
import piece_judge
import piece_memory

DUP_THRESHOLD = 0.55


def _shingles(text, n=4):
    words = re.findall(r'[^\s]+', str(text or '').lower())
    return {' '.join(words[i:i + n]) for i in range(max(0, len(words) - n + 1))}


def _jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / float(len(a | b))


def duplicates(text, previous=None, threshold=DUP_THRESHOLD):
    """Pieces he has already published that this one repeats, nearest first.

    Repetition is measured on four-word shingles, which catches a reworded opening and not a shared
    topic. It is a warning with the piece it is near, never a silent rewrite.
    """
    mine = _shingles(text)
    if not mine:
        return []
    rows = previous
    if rows is None:
        rows = []
        try:
            for row in piece_memory.history(limit=200):
                t = str((row or {}).get('text') or '').strip()
                if t:
                    rows.append({'text': t, 'ts': (row or {}).get('ts') or '',
                                 'title': (row or {}).get('title') or ''})
        except Exception:  # noqa: BLE001
            rows = []
    out = []
    for r in rows:
        s = _jaccard(mine, _shingles(r.get('text')))
        if s >= threshold:
            out.append({'overlap': round(s, 3), 'ts': r.get('ts') or '',
                        'title': r.get('title') or '',
                        'opening': ' '.join(str(r.get('text') or '').split())[:120]})
    out.sort(key=lambda x: -x['overlap'])
    return out


def review(text, job=None, brief=None, brand=None, format_spec=None, fact='', previous=None,
           action=''):
    """Every check, its result, and the one line that says what is wrong first."""
    text = str(text or '').strip()
    # the platform may arrive as the job, or as its name, and the brand checks read it either way
    platform = (job or {}).get('platform') if isinstance(job, dict) else str(job or '')
    job = job if isinstance(job, dict) else {}
    fmt = formats.check(format_spec, text) if format_spec else {'ok': True, 'checks': [], 'failed': [],
                                                                'line': ''}
    kit_hits = brand_police.check_post({'text': text, 'platform': platform or ''}, brand)
    # the claim checks need no layer table: they are about this text, its fact and its evidence
    writing = piece_judge.claims(text, fact=fact, sources='', evidence=brief, action=action)
    unsupported = list(writing.get('unsupported') or [])
    if writing.get('missing_fact'):
        unsupported.append({'kind': 'fact', 'text': str(fact)[:120],
                            'why': 'the piece does not carry the fact he wrote it on'})
    dup = duplicates(text, previous)
    checks = ([{'id': c['id'], 'rule': c['rule'], 'state': c['state'], 'said': c['said']}
               for c in fmt.get('checks') or []] +
              [{'id': h['rule'], 'rule': h['says'], 'state': 'fail', 'said': str(h.get('evidence') or '')[:160]}
               for h in kit_hits] +
              [{'id': 'dup-' + str(i + 1), 'rule': 'it does not repeat a piece he has published',
                'state': 'warn', 'said': 'close to %s (%.2f)' % (d['title'] or d['ts'], d['overlap'])}
               for i, d in enumerate(dup[:2])] +
              [{'id': 'unsupported-' + str(i + 1), 'rule': 'every claim traces to the evidence or his fact',
                'state': 'fail', 'said': (u.get('text') or '')[:120] + ' — ' + (u.get('why') or '')}
               for i, u in enumerate(unsupported)])
    failed = [c for c in checks if c['state'] == 'fail']
    warned = [c for c in checks if c['state'] == 'warn']
    if failed:
        line = '%s: %s' % (failed[0]['rule'], failed[0]['said'])
    elif writing.get('evidence_note'):
        line = writing['evidence_note']
    elif warned:
        line = 'ينفع، بس %s' % warned[0]['said']
    else:
        line = 'مفيش حاجة مش مسنودة: الشكل وقواعد البراند والدليل كله متطابق.'
    return {'ok': not failed, 'checks': checks, 'failed': failed, 'warnings': warned,
            'unsupported': unsupported, 'duplicates': dup, 'line': line,
            'evidence_ids': writing.get('evidence_ids') or [],
            'evidence_status': writing.get('evidence_status') or ''}


def report(res):
    """The review as the diagnostics view shows it: counts by state, and the lines that failed."""
    res = res or {}
    counts = {}
    for c in res.get('checks') or []:
        counts[c['state']] = counts.get(c['state'], 0) + 1
    return {'ok': bool(res.get('ok')), 'counts': counts,
            'failed': res.get('failed') or [], 'warnings': res.get('warnings') or [],
            'line': res.get('line') or '', 'evidence_ids': res.get('evidence_ids') or []}
