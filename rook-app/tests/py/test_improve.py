# -*- coding: utf-8 -*-
"""The improvement loop: it may change the words and the configuration, and never the program.

Held here, in both directions:
  * application code is refused by name, including every .js file, before anything is written;
  * a low-risk change that improves the target metric and regresses no protected metric is promoted,
    and the file it replaced is kept so there is a way back;
  * a change that does not improve the measurement is recorded as no_change, which is a success;
  * a change that regresses a protected metric is not promoted;
  * a change that fails a hard gate is refused;
  * an uncertain or high-impact change is staged in shadow and waits for him, never promoted;
  * every run is a record with its gates, its decision and its rollback path.
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = tempfile.mkdtemp(prefix='rook-improve-')
os.environ['ROOK_DATA'] = DATA
os.environ['ROOK_APP_DIR'] = ROOT
sys.path.insert(0, os.path.join(ROOT, 'core'))
import improve  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


def metrics(rate, **over):
    m = {'evidence_injection_rate': rate, 'schema_validity': 1.0, 'source_traceability_rate': 1.0,
         'unsupported_claim_rate': 0.0, 'job_failure_rate': 0.0}
    m.update(over)
    return m


def ev(base_rate=0.8, cand_rate=0.9, base_over=None, cand_over=None):
    """A fake measurement: the baseline and the candidate are measured separately, so a regression in a
    protected metric can be written into the test."""
    def run(cand):
        return {'metrics': metrics(cand_rate if cand else base_rate,
                                   **((cand_over if cand else base_over) or {})), 'tests_ok': True}
    return run


# ---- the surface: code is never on it
for path in ('ui/app.js', 'main.js', 'connect.js', 'updater.js', 'vault.js', 'selfdev.js',
             'VERSION', 'package.json', 'core/rooklib.js'):
    got = improve.allowed_path('prompt_wording', path)
    check(got['ok'] is False, 'application code was allowed to change: %s' % path)
check(improve.allowed_path('prompt_wording', 'seed/prompts/hook.txt')['ok'],
      'a prompt file was refused')
check(improve.allowed_path('retrieval_ranking', 'core/evidence.py')['ok'],
      'the retrieval ranking was refused')
check(improve.allowed_path('prompt_wording', 'core/evidence.py')['ok'] is False,
      'a prompt change was allowed to touch the retrieval code')
check(improve.propose('no_such_kind', 'seed/x.txt', 'a', 'b')['ok'] is False,
      'a change kind that does not exist was accepted')
check(improve.propose('prompt_wording', 'seed/prompts/hook.txt', 'same', 'same')['ok'] is False,
      'a change that changes nothing was accepted')

# ---- a low-risk change that improves the target is promoted, and the old file is kept
probe = os.path.join(ROOT, 'seed', 'prompts')
os.makedirs(probe, exist_ok=True)
target = os.path.join(probe, '_probe.txt')
with open(target, 'w', encoding='utf-8') as f:
    f.write('the old line')
cand = improve.propose('prompt_wording', 'seed/prompts/_probe.txt', 'the old line',
                       'the new line', 'a clearer instruction', ['src-1'])['candidate']
got = improve.run(cand, ev())
check(got['decision'] == 'promote', 'a good low-risk change was %r' % got['decision'])
check(open(target, encoding='utf-8').read() == 'the new line', 'the promoted change was not written')
check(got['rollback'] and os.path.isfile(got['rollback']), 'the file it replaced was not kept')
check(open(got['rollback'], encoding='utf-8').read() == 'the old line',
      'the kept file is not the one that was replaced')
os.remove(target)

# ---- no improvement is a successful no_change
with open(target, 'w', encoding='utf-8') as f:
    f.write('same line')
same = improve.propose('prompt_wording', 'seed/prompts/_probe.txt', 'same line', 'another line',
                       'no gain', [])['candidate']
got2 = improve.run(same, ev(base_rate=0.9, cand_rate=0.9))
check(got2['decision'] == 'no_change', 'a change that did not improve anything was %r' % got2['decision'])
check('did not improve' in got2['why'], 'the no_change run does not say why: %r' % got2['why'])
os.remove(target)

# ---- a protected metric that gets worse stops the promotion
with open(target, 'w', encoding='utf-8') as f:
    f.write('line')
reg = improve.propose('prompt_wording', 'seed/prompts/_probe.txt', 'line', 'line two', 'gain but a '
                      'regression', [])['candidate']
got3 = improve.run(reg, ev(base_rate=0.8, cand_rate=0.95, cand_over={'unsupported_claim_rate': 0.2}))
check(got3['decision'] == 'no_change', 'a change that raised unsupported claims was %r' % got3['decision'])
check(any('unsupported_claim_rate' in (c['name'] or '') and not c['ok'] for c in got3['gates']['protected']),
      'the regression on the protected metric was not named')
os.remove(target)

# ---- a hard gate that fails refuses the change
with open(target, 'w', encoding='utf-8') as f:
    f.write('line')
bad = improve.propose('prompt_wording', 'seed/prompts/_probe.txt', 'line', 'line three', 'tests fail',
                      [])['candidate']


def failing(cand):
    return {'metrics': metrics(0.9 if cand else 0.8), 'tests_ok': False}


got4 = improve.run(bad, failing)
check(got4['decision'] == 'refused', 'a change that failed its tests was %r' % got4['decision'])
check('hard gate' in got4['why'], 'the refusal does not name the gate: %r' % got4['why'])
check(open(target, encoding='utf-8').read() == 'line', 'a refused change was written anyway')
os.remove(target)

# ---- an uncertain change is staged and waits for him
unc = improve.propose('profile_update', 'seed/brand.json', 'a', 'b', 'a profile change', [])['candidate']
got5 = improve.run(unc, ev())
check(got5['decision'] == 'shadow', 'a profile change was %r' % got5['decision'])
check('waits for him' in got5['why'], 'the shadow run does not say it waits: %r' % got5['why'])

# ---- every run is a record, and the summary counts the decisions
rows = improve.runs(20)
check(len(rows) >= 5, 'the loop recorded %d runs' % len(rows))
check(all(r.get('run_id') and r.get('decision') and 'gates' in r for r in rows),
      'a run record is missing its id, its decision or its gates')
summ = improve.summary()
check(summ['by_decision'].get('promote') == 1 and summ['by_decision'].get('no_change') == 2
      and summ['by_decision'].get('refused') == 1 and summ['by_decision'].get('shadow') == 1,
      'the summary does not count the decisions: %r' % summ['by_decision'])
check(summ['waiting_for_him'] == 1, 'the summary does not say what waits for him: %r' % summ)
check('main.js' in summ['forbidden'], 'the summary does not name the forbidden files')

print('\n'.join(fails) if fails else
      'application code is refused by name, a good low-risk change is promoted and keeps the file it '
      'replaced, no improvement is a recorded no_change, a protected regression and a failed hard gate '
      'both stop it, an uncertain change waits in shadow, and every run is a record')
sys.exit(1 if fails else 0)
