# -*- coding: utf-8 -*-
"""The evaluation: it measures the pipeline, and it can say no.

A scorecard that always passes is worse than none, so this test holds both directions:
  * on a healthy store the gates are all one, the fixtures written to break a rule are all caught, and
    a job the library has nothing on abstains;
  * when the evidence stops reaching the prompt, the evaluation FAILS, and names the gate;
  * when a check goes blind and stops catching a broken fixture, the evaluation FAILS, and names it;
  * a real piece from his own record is evaluated as it stands, so the numbers are about work he asked
    for and not about examples written to pass.
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = tempfile.mkdtemp(prefix='rook-eval-')
os.environ['ROOK_DATA'] = DATA
sys.path.insert(0, os.path.join(ROOT, 'core'))
import chain  # noqa: E402
import evaluation  # noqa: E402
import sources  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


sources.add_text('الناس بتوقف عن الكتابة لأن مفيش حد بيقرا أول صفحة، والأسبوع التاني هو اللي بيكسرهم.',
                 'https://writing.example/stop', 'ليه الناس بتوقف', 'كاتب', '2026-12-19')
os.makedirs(os.path.join(DATA, 'pieces'), exist_ok=True)
with open(os.path.join(DATA, 'pieces', 'pc-real-1.json'), 'w', encoding='utf-8') as f:
    json.dump({'pid': 'pc-real-1', 'piece_type': 'facebook reel', 'platform': 'facebook',
               'subject': 'ليه الناس بتوقف عن الكتابة', 'fact': 'كتبت 12 صفحة في أسبوعين ووقفت',
               'updated': '2026-12-20 20:00',
               'answers': {'piece': {'text': 'الناس بتوقف عن الكتابة لأن مفيش حد بيقرا أول صفحة'
                                             '\n\nوالأسبوع التاني هو اللي بيكسرهم\n\nابعتلي كلمة'}}}, f,
              ensure_ascii=False)

# ---- the healthy run: the gates are one, and the fixtures are all caught
got = evaluation.run()
check(got['ok'] is True, 'a healthy store did not pass: %r' % (got.get('failed_gates'),))
check(got['gates']['marsad_evidence_injection_rate'] == 1.0,
      'the evidence did not reach the prompt in every case: %r' % got['gates'])
check(got['gates']['source_traceability_rate'] == 1.0,
      'a card was not traceable to its id: %r' % got['gates'])
check(got['gates']['abstention_correct'] == 1.0, 'a job with no evidence did not abstain: %r' % got['gates'])
check(got['gates']['detector_recall_on_fixtures'] == 1.0,
      'a fixture written to break a rule was not caught: %r'
      % [c['id'] for c in got['cases'] if c['fixture'] and c['clean']])
real = [c for c in got['cases'] if not c['fixture']]
check(len(real) == 1 and real[0]['id'] == 'pc-real-1', 'his own piece was not evaluated: %r' % real)
check(real and real[0]['source_ids'], 'his piece was evaluated without the evidence behind it')

# ---- the evaluation can say no: with the evidence kept out of the prompt, the injection gate fails
real_state = chain.state


def without_evidence(table, piece=None, brand=None, brief=None):
    st = real_state(table, piece, brand, brief)
    for s in st.get('steps') or []:
        s['prompt'] = s['prompt'].replace('[src-', '[x-')
    return st


chain.state = without_evidence
try:
    bad = evaluation.run()
finally:
    chain.state = real_state
check(bad['ok'] is False, 'the evaluation passed with the evidence kept out of the prompt')
check('marsad_evidence_injection_rate' in bad['failed_gates'],
      'the failure does not name the injection gate: %r' % (bad.get('failed_gates'),))
check(bad['gates']['marsad_evidence_injection_rate'] < 1.0,
      'the injection rate stayed at one with no id in the prompt')

# ---- and it can say no the other way: a check that stops catching a broken fixture fails the run
import piece_judge  # noqa: E402
real_judge = piece_judge.judge


def blind_judge(*a, **k):
    out = real_judge(*a, **k)
    out['writing']['unsupported'] = []
    out['writing']['clean'] = True
    out['writing']['said'] = ''
    return out


piece_judge.judge = blind_judge
try:
    blind = evaluation.run()
finally:
    piece_judge.judge = real_judge
check(blind['ok'] is False, 'the evaluation passed with a judge that catches nothing')
check('detector_recall_on_fixtures' in blind['failed_gates'],
      'the failure does not name the detector gate: %r' % (blind.get('failed_gates'),))

print('\n'.join(fails) if fails else
      'the gates are one on a healthy store, his own piece is evaluated with its evidence, the '
      'fixtures written to break a rule are all caught, and the evaluation fails by name when the '
      'evidence is kept out of the prompt or a check goes blind')
sys.exit(1 if fails else 0)
