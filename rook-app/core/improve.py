# -*- coding: utf-8 -*-
"""The improvement loop, section 12.1: propose, gate, promote or wait, and record every run.

What may change on its own: the words of a prompt, how retrieval ranks, a routing threshold, a profile
field, an evaluation example. What may never change on its own: application code. A `.js` file, the
version, the manifest, the updater, the vault, the sign-in, selfdev itself: all refused here by name,
before anything is written, because a model that can rewrite the program that runs it has no gate at
all.

A run is one attempt, with a record: the change, its reason, the sources behind it, the tests, the
evaluation, the target metric and every protected metric, the decision, and the way back.

The decisions are four, and one of them is a success:
  * promote: low risk, every hard gate passed, the target metric improved by at least its floor, and no
    protected metric regressed past its tolerance. The change is written, with the old file kept.
  * shadow: anything uncertain or high impact. It is staged, measured, and waits for him.
  * no_change: the measurement did not improve. That is the loop working, not failing, and it is
    recorded as such.
  * refused: the change is outside the surface, or a hard gate failed.
"""
import json
import os
import re
import shutil
import time

DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), 'Rook')
DIR = os.path.join(DATA_DIR, 'improve')
RUNS = os.path.join(DIR, 'runs.jsonl')

SURFACE = {
    'prompt_wording': {'risk': 'low', 'paths': (r'^seed/', r'^core/chain\.py$')},
    'retrieval_ranking': {'risk': 'low', 'paths': (r'^core/evidence\.py$', r'^core/knowledge\.py$')},
    'routing_threshold': {'risk': 'low', 'paths': (r'^seed/.*\.json$',)},
    'profile_update': {'risk': 'uncertain', 'paths': (r'^seed/brand\.json$', r'^seed/formats/.*\.json$')},
    'evaluation_example': {'risk': 'low', 'paths': (r'^seed/evaluations/.*\.json$',)},
}
FORBIDDEN = ['main.js', 'preload.js', 'connect.js', 'bridge.js', 'updater.js', 'vault.js', 'signin.js',
             'selfdev.js', 'improve.js', 'VERSION', 'package.json', 'MANIFEST.json']

DEFAULT_GATES = {
    'target_metric': 'evidence_injection_rate',
    'target_floor': 0.02,
    'protected': {'schema_validity': 0.0, 'source_traceability_rate': 0.0,
                  'unsupported_claim_rate': 0.0, 'job_failure_rate': 0.02},
    'protected_direction': {'schema_validity': 'up', 'source_traceability_rate': 'up',
                            'unsupported_claim_rate': 'down', 'job_failure_rate': 'down'},
}


def _now():
    return time.strftime('%Y-%m-%dT%H:%M:%S')


def _sha(text):
    import hashlib
    return hashlib.sha256(str(text or '').encode('utf-8')).hexdigest()


def surface(kind):
    return SURFACE.get(str(kind or ''))


def allowed_path(kind, path):
    """Whether a change of this kind may touch this path. The application code is never on the list."""
    p = str(path or '').replace('\\', '/').lstrip('./')
    if os.path.basename(p) in FORBIDDEN:
        return {'ok': False, 'why': '%s is application code, and this loop never changes application '
                                    'code' % os.path.basename(p)}
    if p.endswith('.js'):
        return {'ok': False, 'why': 'a .js file is application code: refused'}
    spec = surface(kind)
    if not spec:
        return {'ok': False, 'why': 'there is no such change kind: %r' % (kind,)}
    if not any(re.search(rx, p) for rx in spec['paths']):
        return {'ok': False, 'why': 'a %s change may not touch %s' % (kind, p)}
    return {'ok': True, 'why': ''}


def propose(kind, path, before, after, reason='', source_ids=None, risk=None):
    """One candidate change, with its risk taken from what it touches and how much of it changes."""
    got = allowed_path(kind, path)
    if not got['ok']:
        return {'ok': False, 'why': got['why'], 'candidate': None}
    if str(before) == str(after):
        return {'ok': False, 'why': 'the change changes nothing', 'candidate': None}
    spec = surface(kind) or {}
    size = abs(len(str(after)) - len(str(before)))
    level = risk or spec.get('risk') or 'uncertain'
    if level == 'low' and size > 4000:
        level = 'uncertain'   # a large rewrite of a prompt is not a low-risk edit
    cand = {'change_id': 'chg-' + _sha('%s|%s|%s' % (kind, path, after))[:10], 'kind': kind,
            'path': str(path), 'before_sha': _sha(before)[:16], 'after_sha': _sha(after)[:16],
            'before': str(before), 'after': str(after), 'reason': str(reason or '')[:500],
            'source_ids': [str(x) for x in (source_ids or [])], 'risk': level,
            'created': _now()}
    return {'ok': True, 'candidate': cand, 'why': ''}


def _improved(name, before, after, floor):
    """The target has to get better by at least its floor: staying still is not an improvement."""
    if before is None or after is None:
        return {'name': name, 'ok': False, 'why': 'no measurement for %s' % name}
    delta = float(after) - float(before)
    ok = delta >= abs(float(floor))
    return {'name': name, 'ok': ok, 'before': before, 'after': after, 'delta': round(delta, 4),
            'why': '' if ok else '%s went from %s to %s, which is not an improvement of %s'
                             % (name, before, after, floor)}


def _no_regression(name, direction, before, after, tolerance):
    """A protected metric may not get worse than its tolerance allows."""
    if before is None or after is None:
        return {'name': name, 'ok': False, 'why': 'no measurement for %s' % name}
    delta = float(after) - float(before)
    ok = (delta >= -abs(float(tolerance))) if direction == 'up' else (delta <= abs(float(tolerance)))
    return {'name': name, 'ok': ok, 'before': before, 'after': after, 'delta': round(delta, 4),
            'why': '' if ok else '%s went from %s to %s, past its tolerance %s'
                             % (name, before, after, tolerance)}


def run(candidate, evaluate, gates=None):
    """One improvement run: measure the baseline, measure the change, decide, and record.

    `evaluate(candidate)` returns the metrics for the candidate, and the same call with `None` returns
    the baseline. Nothing is written to the tree here except by a promotion, and a promotion keeps the
    file it replaced.
    """
    gates = dict(DEFAULT_GATES, **(gates or {}))
    cand = candidate or {}
    row = {'run_id': 'imp-' + _sha('%s|%s' % (cand.get('change_id'), time.time()))[:10],
           'at': _now(), 'change_id': cand.get('change_id') or '', 'kind': cand.get('kind') or '',
           'path': cand.get('path') or '', 'risk': cand.get('risk') or '',
           'reason': cand.get('reason') or '', 'source_ids': cand.get('source_ids') or [],
           'target': gates['target_metric'], 'gates': {}, 'decision': '', 'why': '',
           'rollback': '', 'before_sha': cand.get('before_sha') or '',
           'after_sha': cand.get('after_sha') or ''}
    base = evaluate(None) or {}
    after = evaluate(cand) or {}
    checks = []
    for name in ('schema_validity', 'source_traceability_rate', 'unsupported_claim_rate',
                 'job_failure_rate'):
        if name in gates['protected']:
            checks.append(_no_regression(name, gates['protected_direction'].get(name, 'up'),
                                       (base.get('metrics') or {}).get(name),
                                       (after.get('metrics') or {}).get(name),
                                       gates['protected'][name]))
    target_ok = _improved(gates['target_metric'],
                          (base.get('metrics') or {}).get(gates['target_metric']),
                          (after.get('metrics') or {}).get(gates['target_metric']),
                          gates['target_floor'])
    hard = {'tests': bool(after.get('tests_ok')), 'evidence_present': bool(after.get('evidence_ok', True)),
            'schema': bool(after.get('schema_ok', True))}
    row['gates'] = {'hard': hard, 'protected': checks, 'target': target_ok,
                    'baseline': (base.get('metrics') or {}), 'candidate': (after.get('metrics') or {})}
    if not all(hard.values()):
        row['decision'] = 'refused'
        row['why'] = 'a hard gate failed: ' + ', '.join(k for k, v in hard.items() if not v)
    elif not target_ok['ok']:
        row['decision'] = 'no_change'
        row['why'] = ('the measurement did not improve: %s stayed at %s'
                      % (gates['target_metric'], target_ok.get('after')))
    elif not all(c['ok'] for c in checks):
        row['decision'] = 'no_change'
        row['why'] = next(c['why'] for c in checks if not c['ok'])
    elif cand.get('risk') != 'low':
        row['decision'] = 'shadow'
        row['why'] = 'the change is %s risk, so it is staged and waits for him' % cand.get('risk')
    else:
        row['decision'] = 'promote'
        row['why'] = ('%s improved from %s to %s, and no protected metric regressed'
                      % (gates['target_metric'], target_ok.get('before'), target_ok.get('after')))
    if row['decision'] == 'promote':
        row['rollback'] = _write(cand)
        if not row['rollback']:
            row['decision'] = 'refused'
            row['why'] = 'the change could not be written, so it was not promoted'
    _record(row)
    return row


def _write(cand):
    """Write the change, keeping the file it replaced. The way back is a path, not a promise."""
    app = os.environ.get('ROOK_APP_DIR') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    target = os.path.join(app, cand['path'])
    if not os.path.isfile(target):
        return ''
    try:
        os.makedirs(DIR, exist_ok=True)
        keep = os.path.join(DIR, 'previous-%s-%s' % (cand['change_id'],
                                                     os.path.basename(target)))
        shutil.copyfile(target, keep)
        with open(target, 'w', encoding='utf-8', newline='') as f:
            f.write(str(cand['after']))
        return keep
    except OSError:
        return ''


def _record(row):
    os.makedirs(DIR, exist_ok=True)
    with open(RUNS, 'a', encoding='utf-8') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')
    return row


def runs(limit=20):
    rows = []
    try:
        with open(RUNS, encoding='utf-8') as f:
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


def summary():
    """The loop's own state: how many runs, what they decided, and whether anything waits for him."""
    rows = runs(200)
    counts = {}
    for r in rows:
        counts[r.get('decision') or '?'] = counts.get(r.get('decision') or '?', 0) + 1
    waiting = [r for r in rows if r.get('decision') == 'shadow']
    return {'ok': True, 'runs': len(rows), 'by_decision': counts,
            'waiting_for_him': len(waiting),
            'last': rows[0] if rows else None,
            'surface': sorted(SURFACE), 'forbidden': list(FORBIDDEN),
            'why': '' if rows else 'the loop has not run yet'}
