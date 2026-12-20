# -*- coding: utf-8 -*-
"""The prompt is written for one piece, and the rule in it is the table's, unchanged.

He rejected a fixed prompt for a type: the posts change, so a prompt that does not carry this piece
is not a prompt. This holds the two halves of that at once - the rule and the question come from the
table byte for byte and are not the model's to rewrite, and everything around them is this piece's
type, platform, subject and the answers the layers above it settled.
"""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-compose-')
os.environ['ROOK_DATA'] = data
import layers  # noqa: E402
import layer_prompts  # noqa: E402
import piece_state  # noqa: E402
import layer_behavior  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

TYPE = 'Facebook photo post'
TABLE = layers.table_for(TYPE)
IDS = [L['id'] for L in TABLE['layers']]
HEADINGS = ('1. WHAT IT PRODUCES', '2. WHAT IT MAY READ', '3. THE RULE', '4. THE OUTPUT SHAPE',
            '5. HOW IT IS JUDGED', '6. WHAT SENDS IT BACK')


def piece(topic='٠٢-1', **kw):
    p = piece_state.new(TYPE, 'facebook', '٠٢', topic, pillar_name='Goals',
                        topic_name=kw.pop('topic_name', 'training consistency'), **kw)
    return p


P1 = piece()
P2 = piece('٠٢-2', topic_name='the week that went wrong')

# ---- every layer of every type, written for a piece: the rule and the question are the table's,
# byte for byte, and they appear once
_idx = json.load(open(os.path.join(ROOT, 'seed', 'layers', 'index.json'), encoding='utf-8'))
n = 0
for piece_type in [m['piece_type'] for m in _idx['files'].values()]:
    t = layers.table_for(piece_type)
    r = layer_prompts.prompts_for(piece_type, piece=P1)
    check(r.get('ok'), '%s produced no prompts for a piece: %r' % (piece_type, r.get('why')))
    if not r.get('ok'):
        continue
    for prompt, L in zip(r['prompts'], t['layers']):
        n += 1
        rule = (L.get('prompt') or {}).get('rule') or ''
        q = (L.get('prompt') or {}).get('role') or ''
        if rule not in prompt:
            check(False, '%s %s: the table\u2019s rule is not in the prompt unchanged' % (piece_type, L['id']))
        after_head = prompt.split('3. THE RULE', 1)[-1].split('\n', 1)[-1]
        if not after_head.startswith('   %s' % rule):
            check(False, '%s %s: the rule under part 3 is not the table\u2019s rule unchanged'
                  % (piece_type, L['id']))
        if '"%s"' % q not in prompt:
            check(False, '%s %s: the layer\u2019s question is not in the prompt unchanged'
                  % (piece_type, L['id']))
        if 'are the standard: they are not yours to rewrite' not in prompt:
            check(False, '%s %s: the prompt does not say the rule and the question are not the model\u2019s '
                  'to rewrite' % (piece_type, L['id']))
        if 'THIS PIECE' not in prompt:
            check(False, '%s %s: the prompt carries no piece section' % (piece_type, L['id']))
        seen = [h for h in HEADINGS if h in prompt]
        if seen != list(HEADINGS):
            check(False, '%s %s: the six parts are not all there behind the piece section: %r'
                  % (piece_type, L['id'], seen))
        if not prompt.startswith('LAYER ') or 'YOU ARE THIS LAYER' not in prompt:
            check(False, '%s %s: the role block went missing' % (piece_type, L['id']))

# ---- two pieces of the same type are not the same prompt, and the difference is in the piece, not
# in the header
r1 = layer_prompts.prompts_for(TYPE, piece=P1)['prompts']
r2 = layer_prompts.prompts_for(TYPE, piece=P2)['prompts']
def section(prompt):
    return prompt.split('THIS PIECE', 1)[-1].split('1. WHAT IT PRODUCES', 1)[0]


for i in range(len(r1)):
    check(section(r1[i]) != section(r2[i]),
          '%s layer %d: two pieces of the same type give the same piece section, so the prompt is '
          'still a template' % (TYPE, i + 1))
check(any('training consistency' in x for x in r1[0].split('\n')),
      'the first piece\u2019s subject is not in its prompt')
check(any('the week that went wrong' in x for x in r2[0].split('\n')),
      'the second piece\u2019s subject is not in its prompt')
# the same type, one piece with an answer and one without: the piece section differs by the answer
P3 = piece()
piece_state.answer(P3, 'FP02', 'Get him to log one session this week.')
r3 = layer_prompts.prompts_for(TYPE, piece=P3)['prompts']
i5 = IDS.index('FP08')
differ = [x for x in r3[i5].split('\n') if x not in r2[i5].split('\n')]
check(len(differ) >= 2, 'an answer recorded on one piece changes %d lines of the next prompt, so the '
                        'prompt is barely written for the piece' % (len(differ),))

# ---- the same piece in the same state gives the same prompt, byte for byte, whatever the clock says
P1b = json.loads(json.dumps(P1))
P1b['updated'] = '2030-01-01 00:00'
P1b['answers'] = {k: dict(v, at='2030-01-01 00:00') for k, v in (P1.get('answers') or {}).items()}
again = layer_prompts.prompts_for(TYPE, piece=P1b)['prompts']
check(again == r1, 'the same piece in the same state gave a different prompt, so a result cannot be '
                   'reproduced')

# ---- an answer the earlier layer settled is in the later layer\u2019s prompt, and it changes it
before = layer_prompts.prompts_for(TYPE, piece=P1)['prompts'][IDS.index('FP08')]
piece_state.answer(P1, 'FP02', 'Get him to log one session this week.')
after = layer_prompts.prompts_for(TYPE, piece=P1)['prompts'][IDS.index('FP08')]
check('Get him to log one session this week.' in after,
      'an answer settled by an earlier layer is not in the later layer\u2019s prompt')
check(before != after, 'recording an answer did not change the prompt that reads it')
check(after.count('Get him to log one session this week.') >= 1, 'the answer is not printed')

# ---- a layer above this one with no answer is named as a gap, not left out
check('FP03 Reader: not answered yet' in after, 'an unanswered layer above is not named as unanswered')
check('Not answered yet:' in after, 'the prompt does not say the piece has a gap above this layer')
fp05 = [L for L in TABLE['layers'] if L['id'] == 'FP08'][0]
readable = layer_prompts._read_ids(fp05, TABLE)
check('FP02' in readable and 'FP03' in readable,
      'this layer does not read the layers the test is checking: %r' % (readable,))

# ---- at layer 1 there is nothing above it, and the prompt says so instead of inventing a subject
first = layer_prompts.prompts_for(TYPE, piece=P1)['prompts'][0]
check('Nothing is settled above it' in first, 'layer 1 does not say nothing is settled above it')
empty = piece_state.new(TYPE, 'facebook', '٠٢', '٠٢-1')
bare = layer_prompts.prompts_for(TYPE, piece=empty)['prompts'][0]
check('his words for the subject' not in bare, 'a piece with no subject got one from the composer')

# ---- with no piece open, the prompt says that rather than pretending to be about something
catalogue = layer_prompts.prompts_for(TYPE)['prompts'][0]
check('No piece is open' in catalogue, 'the prompt with no piece does not say so')

# ---- the behavioral run puts the composed prompt to the model, not the catalogue one
SEEN = []
real = layer_behavior.ask
layer_behavior.ask = lambda prompt, model, key, timeout=90: (
    SEEN.append(prompt) or {'reply': 'Which pillar does this piece serve?',
                            'model_returned': 'gpt-6-luna-2026-11-01', 'usage': {}, 'id': 'x'})
try:
    open(os.path.join(data, 'layer_behavior.jsonl'), 'w').close()
    layer_behavior.run(piece_type=TYPE, model='gpt-6-luna', key='k', spend=True, only=['FP01'],
                       max_calls=2, piece=P1)
finally:
    layer_behavior.ask = real
check(SEEN and SEEN[0] == layer_prompts.prompts_for(TYPE, piece=P1)['prompts'][0],
      'the behavioral run did not send the prompt written for the piece')
check(SEEN and SEEN[0] != catalogue, 'the behavioral run sent the catalogue prompt')


# ---- the answer he was given, held here: the same state gives the same prompt, and that is correct;
# what makes twenty posts a day different is the aim, what he said already, and what changed
A = piece_state.new(TYPE, 'facebook', '٠٢', '٠٢-1', pillar_name='Goals',
                    topic_name='training consistency')
B = json.loads(json.dumps(A))
check(layer_prompts.prompts_for(TYPE, piece=A)['prompts'] ==
      layer_prompts.prompts_for(TYPE, piece=B)['prompts'],
      'the same piece in the same state gave a different prompt')
P_aim2 = piece_state.new(TYPE, 'facebook', '٠٢', '٠٢-1', pillar_name='Goals',
                         topic_name='training consistency')
P_aim2['subject'] = 'a different aim for the same subject and the same stage'
other = layer_prompts.prompts_for(TYPE, piece=P_aim2)['prompts']
first = layer_prompts.prompts_for(TYPE, piece=A)['prompts']
check(other[0] != first[0], 'a different aim gave the same prompt, which is the fault he described')

if fails:
    print('\n'.join(fails[:20]))
    if len(fails) > 20:
        print('... and %d more' % (len(fails) - 20))
    sys.exit(1)
print('all %d layer prompts are written for the piece with the table\u2019s rule and question unchanged; '
      'two pieces differ, the same piece reproduces, an answer reaches the layers that read it, an '
      'unanswered layer above is named, and the behavioral run sends the composed prompt' % n)
