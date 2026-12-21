# -*- coding: utf-8 -*-
"""The operator view says what works because it ran it, and says what it could not measure.

Held here:
  * every line the spec asks for is present, in its order;
  * the canary is run against a collection of its own, found there, and not found in the collections a
    writing job reads;
  * the isolation test asks this tool for another tool's row and gets nothing;
  * the evidence-injection rate comes from the evaluation's own gate, not from a flag;
  * a store with nothing in it reports the empty state honestly rather than a green light.
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['ROOK_DATA'] = tempfile.mkdtemp(prefix='rook-health-')
sys.path.insert(0, os.path.join(ROOT, 'core'))
import health  # noqa: E402
import ingest  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


WANTED = ['tool profile', 'store reachable', 'collections', 'sources by type', 'last ingestion',
          'last retrieval', 'evidence injected into the prompt', 'canary', 'cross-tool isolation',
          'ingestion errors', 'assets', 'improvement loop', 'mode']

# ---- an empty machine: the lines are there, and the empty state is said
empty = health.report(deep=False)
check([l['what'] for l in empty['lines']] == WANTED,
      'the report does not hold the spec\'s lines in order: %r' % [l['what'] for l in empty['lines']])
check('nothing has been ingested' in json.dumps(empty['lines'], ensure_ascii=False),
      'an empty store does not say nothing was ingested')
check(empty['lines'][-1]['value'] == 'local only', 'the report does not say the mode')

# ---- one source in, and the report says what it is
ingest.ingest_text('rook-writing', 'research', 'ليه الناس بتوقف',
                   '# المقدمة\n\nالناس بتوقف عن الكتابة لأن مفيش حد بيقرا أول صفحة، والأسبوع التاني '
                   'هو اللي بيكسرهم.')
got = health.report(deep=True)
check(got['ok'], 'a healthy machine reported problems: %r' % got['problems'])
cols = [l for l in got['lines'] if l['what'] == 'collections'][0]
check('research' in str(cols['value']), 'the collections line does not name the collection: %r' % cols)
check('1 sources' in cols['said'], 'the collections line does not count the sources: %r' % cols['said'])
last = [l for l in got['lines'] if l['what'] == 'last ingestion'][0]
check(last['value'], 'the last ingestion line has no time')
check('complete' in last['said'], 'the last ingestion does not say its state: %r' % last['said'])

# ---- the canary: found where it lives, absent from where a writing job reads
can = [l for l in got['lines'] if l['what'] == 'canary'][0]
check(can['ok'] is True, 'the canary did not pass: %r' % can)
iso = [l for l in got['lines'] if l['what'] == 'cross-tool isolation'][0]
check(iso['ok'] is True, 'the isolation test did not pass: %r' % iso)
inj = [l for l in got['lines'] if l['what'] == 'evidence injected into the prompt'][0]
check(inj['value'] == 1.0, 'the injection rate is not the evaluation\'s gate: %r' % inj)
check('measured on' in inj['said'], 'the injection line does not say what it was measured on')

# ---- a failed ingestion is counted, with its reason
bad = ingest.run('rook-writing', 'research', 'a.pdf', 'pdf', b'%PDF-1.4 /Type /Page')
check(bad['ok'] is False, 'a PDF was ingested')
again = health.report(deep=False)
errs = [l for l in again['lines'] if l['what'] == 'ingestion errors'][0]
check(errs['ok'] is False and int(errs['value']) >= 1, 'a failed ingestion is not counted: %r' % errs)
check('PDF' in errs['said'], 'the failure is not named with its reason: %r' % errs['said'])
check('ingestion errors' in again['problems'], 'a failure is not named as a problem')

print('\n'.join(fails) if fails else
      'the report holds every line the spec asks for, an empty machine says so, a source is counted '
      'with its state, the canary is found in its own collection and not in the writing ones, the '
      'isolation test gets nothing, the injection rate is the evaluation\'s gate, and a failed '
      'ingestion is counted with its reason')
sys.exit(1 if fails else 0)
