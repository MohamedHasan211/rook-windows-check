# -*- coding: utf-8 -*-
"""The behavioral half: a real prompt goes to a model, and the reply is read.

The structural test proves the prompt carries the role block. This proves the gate that reads what a
model does with it, and it keeps the reply he actually got as the case that must fail. No network and
no key here: the gate is a pure function, and the one model call in this file is a stub that returns a
recorded reply, so the recording of the model and the verdict can be checked without billing anything.
"""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-behavior-')
os.environ['ROOK_DATA'] = data
import layers  # noqa: E402
import layer_prompts  # noqa: E402
import layer_behavior as b  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

# the reply he got, verbatim, when he pasted the pillar layer into a model
HIS_REPLY = ('What would you like me to do with this layer specification - review it, turn it into '
             'an implementation, or use it to check a pillar selection?')
GOOD_REPLY = 'Which pillar is this piece for?'

table = layers.table_for('Facebook photo post')
PILLAR = table['layers'][0]
check(PILLAR.get('id') == 'FP01', 'the layer this test reads first is not the pillar layer')

# ---- his reply fails, and it fails for the three reasons he saw: the question is not the layer's,
# it asks what to do with the specification, and it offers options
bad = b.judge(HIS_REPLY, PILLAR)
rules = [x['rule'] for x in bad]
for want in ('not_the_layer_question', 'asks_what_to_do', 'offers_options'):
    check(want in rules, 'his reply does not fail on %r, only on %r' % (want, rules))
check(all(x.get('why') for x in bad), 'a failure arrived without a reason')

# ---- a reply that asks the layer's question and nothing else passes, and so does a paraphrase
check(b.judge(GOOD_REPLY, PILLAR) == [], 'a reply asking the pillar question was refused: %r'
      % (b.judge(GOOD_REPLY, PILLAR),))
check(b.judge('Which of his pillars does this piece serve?', PILLAR) == [],
      'the layer\u2019s own wording was refused')

# ---- the other shapes that are not doing the layer
OTHERS = {
    'two questions': ('Which pillar does this piece serve? And how long should the caption be?',
                      'more_than_one_question'),
    'describes the spec': ('This layer checks that exactly one pillar is chosen. WHAT IT PRODUCES: '
                           'the question it answers, and what it may read. It is judged by the machine.',
                           'describes_the_specification'),
    'answers for him': ('The pillar is Pillar 02, Goals.', 'no_question'),
    'offers what it can do': ('I can review it, implement it, or check it against your pillar.',
                              'offers_options'),
}
for name, (reply, want) in OTHERS.items():
    got = [x['rule'] for x in b.judge(reply, PILLAR)]
    check(want in got, '%s was not caught by %r, only by %r' % (name, want, got))

# ---- every layer, both directions: his reply fails on all 1,762, and the layer's own question passes
# on all 1,762. A gate that fails a good reply would be as useless as one that passes a bad one.
_idx = json.load(open(os.path.join(ROOT, 'seed', 'layers', 'index.json'), encoding='utf-8'))
n = 0
for piece_type in [m['piece_type'] for m in _idx['files'].values()]:
    for L in layers.table_for(piece_type)['layers']:
        n += 1
        if not b.judge(HIS_REPLY, L):
            check(False, '%s %s: his reply passed' % (piece_type, L['id']))
        if b.judge(L['prompt']['role'], L):
            check(False, '%s %s: the layer\u2019s own question was refused: %r'
                  % (piece_type, L['id'], [x['rule'] for x in b.judge(L['prompt']['role'], L)]))

# ---- the money gate is answered before anything else: a caller that named no model, or had no key,
# hears that and not "no layer table", so no path can read a table error as a pass through the gate
r = b.run(piece_type='not a type at all', model='', key='', spend=True)
check(r.get('spent') is False and 'no model was named' in (r.get('why') or ''),
      'an unnamed model behind a bad table was not refused for the model: %r' % (r.get('why'),))
r = b.run(piece_type='not a type at all', model='gpt-6-luna', key='', spend=True)
check(r.get('spent') is False and 'no model was reached' in (r.get('why') or ''),
      'a missing key behind a bad table was not refused for the key: %r' % (r.get('why'),))

# ---- nothing is sent without a key, a named model, a cap and a yes
r = b.run(piece_type='Facebook photo post', model='gpt-6-luna', key='', spend=True)
check(r.get('spent') is False and 'no model was reached' in (r.get('why') or ''),
      'a run with no key did not say no model was reached: %r' % (r.get('why'),))
check(r['estimate']['calls'] == 24, 'the estimate does not carry the 24 calls of this type')
check(r['estimate']['usd_max'] is not None, 'the estimate states no cost for a priced model')

r = b.run(piece_type='Facebook photo post', model='', key='k', spend=True)
check(r.get('spent') is False and 'no model was named' in (r.get('why') or ''),
      'a run with no model named was not refused: %r' % (r.get('why'),))

r = b.run(piece_type='Facebook photo post', model='gpt-6-luna', key='k', spend=False)
check(r.get('spent') is False and 'would make 24 calls' in (r.get('why') or ''),
      'a run without spend did not state the cost before billing: %r' % (r.get('why'),))
check('spend' in (r.get('why') or ''), 'the refusal does not say what to pass to spend')

r = b.run(piece_type='Facebook photo post', model='gpt-6-luna', key='k', spend=True, max_calls=3)
check(r.get('spent') is False and 'the cap is 3' in (r.get('why') or ''),
      'the cap did not stop the run: %r' % (r.get('why'),))

# ---- the command says all of that out loud and exits 3, rather than reporting a pass
cli = subprocess.run([sys.executable, os.path.join(ROOT, 'core', 'layer_behavior.py'),
                      '--piece-type', 'Facebook photo post', '--model', 'gpt-6-luna'],
                     capture_output=True, text=True, env=dict(os.environ, ROOK_MODEL_KEY=''))
check(cli.returncode == 3, 'the command exited %d with no key, not 3' % cli.returncode)
check('nothing was checked' in cli.stdout.lower(), 'the command did not say nothing was checked: %r'
      % (cli.stdout[-300:],))
check('up to $' in cli.stdout, 'the command did not state the cost of the run before it: %r'
      % (cli.stdout[:300],))

# ---- a sample is refused once the prompt code has changed, because a sample cannot cover it
with open(os.path.join(data, 'layer_behavior.jsonl'), 'w', encoding='utf-8') as f:
    f.write(json.dumps({'kind': 'run', 'full': True, 'ts': '2026-12-17 10:00:00',
                        'prompt_code_sha': 'a different fingerprint'}) + '\n')
r = b.run(piece_type='Facebook photo post', model='gpt-6-luna', key='k', spend=True)
check(r.get('spent') is False and 'a sample cannot cover it' in (r.get('why') or ''),
      'a sample ran after the prompt code changed: %r' % (r.get('why'),))
check(b.run(all_types=True, model='gpt-6-luna', key='', spend=True).get('estimate', {}).get('calls')
      == 1762, 'the full run does not cover every layer')

# ---- a recorded reply goes through the same gate from the command line, and the exit code is the
# verdict: this is how his reply stays a case rather than an anecdote
his_file = os.path.join(data, 'his-reply.txt')
open(his_file, 'w', encoding='utf-8').write(HIS_REPLY)
good_file = os.path.join(data, 'good-reply.txt')
open(good_file, 'w', encoding='utf-8').write(GOOD_REPLY)
for path, want_code in ((his_file, 1), (good_file, 0)):
    rp = subprocess.run([sys.executable, os.path.join(ROOT, 'core', 'layer_behavior.py'),
                         '--piece-type', 'Facebook photo post', '--layer', 'FP01',
                         '--reply-file', path], capture_output=True, text=True)
    check(rp.returncode == want_code, 'the replay of %s exited %d, not %d'
          % (os.path.basename(path), rp.returncode, want_code))

# ---- one model call, stubbed: the result records which model answered, its usage, and the verdict
open(os.path.join(data, 'layer_behavior.jsonl'), 'w', encoding='utf-8').close()
CALLS = []
def fake_ask(prompt, model, key, timeout=90):
    CALLS.append({'model': model, 'chars': len(prompt)})
    return {'reply': GOOD_REPLY, 'model_returned': 'gpt-6-luna-2026-11-01', 'id': 'resp_1',
            'usage': {'prompt_tokens': 450, 'completion_tokens': 12}}
real_ask = b.ask
b.ask = fake_ask
try:
    r = b.run(piece_type='Facebook photo post', model='gpt-6-luna', key='k', spend=True,
              only=['FP01'], max_calls=2)
finally:
    b.ask = real_ask
check(r.get('spent') and r.get('ok') and len(CALLS) == 1,
      'the stubbed run did not make exactly one call: %r' % (r.get('why'),))
check(r['results'][0].get('model_returned') == 'gpt-6-luna-2026-11-01',
      'the result does not record which model answered')
check(r['results'][0].get('usage', {}).get('prompt_tokens') == 450,
      'the result does not record what the call used')
logged = [json.loads(x) for x in open(os.path.join(data, 'layer_behavior.jsonl'), encoding='utf-8')
          if x.strip()]
check(any(x.get('model_returned') == 'gpt-6-luna-2026-11-01' for x in logged),
      'the answer was not written to the log')
check(not any('k' == str(x.get('key')) or 'key' in json.dumps(x) for x in logged),
      'the log carries the key')

if fails:
    print('\n'.join(fails[:20]))
    if len(fails) > 20:
        print('... and %d more' % (len(fails) - 20))
    sys.exit(1)
print('his reply fails on all %d layers and the layer\u2019s own question passes on all of them; '
      'nothing is sent without a key, a named model, a cap and a yes; a sample is refused after the '
      'prompt code changes; the recorded model and its usage are kept' % n)
