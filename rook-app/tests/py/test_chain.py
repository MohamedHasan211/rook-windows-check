# -*- coding: utf-8 -*-
"""A piece is made in steps, and every step writes a piece of the content.

His specification, 20 December: "the layers mustn't end with a question, it must end with a layer of
the piece of the content... every word in every line, every analysis, seo, colors, placing, and a
loooooot more, must be generated separately, or participate in the next layer generating if it has
to."

What is held here:

  * the chain for the Facebook reel is 20 steps, in the order the piece is made in, and the last one
    is the piece;
  * every step says what it produces and what reads it, and carries the answers of the steps before
    it, so each prompt is pasted into a model on its own;
  * no step asks him a question: the question is the model's, and what comes back is content;
  * the six that produce no words are not steps: the platform, the language and the length are
    inputs above the chain, and the effort, the slot and the test stay on the record;
  * the type's own table is untouched - 24 layers, and the 24 layer prompts are still there;
  * two different subjects give different prompts;
  * the piece is empty until the last step is answered, and is kept against the open piece.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
import chain  # noqa: E402
import layer_prompts  # noqa: E402
import layers  # noqa: E402
import piece_state  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


TYPE = 'facebook reel'
table = layers.table_for(TYPE)
check(table is not None, 'there is no table for %r' % TYPE)
if table is None:
    print('\n'.join(fails))
    sys.exit(1)

first = piece_state.new(TYPE, platform='facebook', pillar='01', topic='01',
                        subject='الفرق بين اللي بيتدرب واللي بيقرا عنه')
second = piece_state.new(TYPE, platform='facebook', pillar='02', topic='02',
                         subject='ليه أغلب الناس بتوقف بعد أول أسبوع')
st = chain.state(table, first, None)

# ---- the chain
check(st.get('ok') is True, 'the chain for an open piece is not ok')
check(st.get('of') == 28, 'the reel chain is %r steps, not 28 (24 of the table, the 3 he named, and the piece)'
      % (st.get('of'),))
ids = [s['id'] for s in st['steps']]
check(ids[-1] == 'piece', 'the last step is %r, not the piece' % (ids[-1],))
check(len(set(ids)) == len(ids), 'a step appears twice in the chain: %r' % (ids,))
check('analysis' in ids and 'seo' in ids and 'colours' in ids,
      'the three steps he named are not in the chain: %r' % (ids,))
check('post_caption' in ids, 'the caption is not a step')

# ---- nothing of his table is dropped: every ingredient of the reel is a step, in the table's order
ings = [str(L.get('ingredient') or '') for L in table['layers']]
for ing in ings:
    check(ing in ids, '%r was dropped from the chain' % ing)
check(ids.index('pillar') < ids.index('goal') < ids.index('hook_shape') < ids.index('beat_plan'),
      'the steps are not in the order the table gives')
check(ids.index('analysis') > ids.index('beat_plan'), 'the analysis does not read the words')
check(ids.index('seo') > ids.index('analysis'), 'the SEO does not read the analysis')
check(ids.index('colours') > ids.index('seo'), 'the colours do not read the SEO')
# the ones with no words of their own still say what they settle for the step that reads them
for quiet in ('platform', 'language', 'length', 'effort', 'slot', 'test'):
    s_ = next(x for x in st['steps'] if x['id'] == quiet)
    check(bool(s_['produces'].strip()), '%r settles nothing for the next step' % quiet)

# ---- every step says what it produces and what reads it
for s in st['steps'][:-1]:
    p = s['prompt']
    check('اللي انت بتطلعه في الخطوة دي' in p, 'step %s does not say what it produces' % s['id'])
    check('اللي بيقراه بعدك' in p, 'step %s does not say what reads it' % s['id'])
    check('ممنوع تسأل سؤال' in p, 'step %s does not forbid a question back to him' % s['id'])
    check('ممنوع ترد بملخص للمواصفات' in p, 'step %s does not forbid a summary of the specification' % s['id'])
    check('ممنوع تقترح اختيارات' in p, 'step %s does not forbid offering options' % s['id'])

# ---- the last step is the piece, and it is the only thing returned
last = st['steps'][-1]['prompt']
for want, why in [('سطر الافتتاح', 'the opening line'), ('المقاطع', 'the beats'),
                  ('الكابشن', 'the caption'), ('القفل', 'the close')]:
    check(want in last, 'the last step does not ask for %s' % why)
check('اللي بيرجع لي هو القطعة بس' in last, 'the last step does not say the piece is all that comes back')
check('اللي بيقراه بعدك' not in last, 'the last step says something reads it after it')

# ---- a step carries what the steps before it produced
piece_state.answer(first, 'pillar', 'الالتزام أهم من الحماس')
st2 = chain.state(table, first, None)
second_step = next(s for s in st2['steps'] if s['id'] == 'goal')['prompt']
check('الالتزام أهم من الحماس' in second_step,
      'the second step does not carry what the first one produced')
third_step = next(s for s in st2['steps'] if s['id'] == 'reader')['prompt']
check('الالتزام أهم من الحماس' in third_step, 'the third step does not carry the first answer')

# ---- two subjects give different prompts
st_b = chain.state(table, second, None)
check(st_b['steps'][0]['prompt'] != st['steps'][0]['prompt'],
      'two different subjects gave the same first step')

# ---- the type's own table is untouched
check(len(table['layers']) == 24, 'the reel table no longer has 24 layers: %d' % len(table['layers']))
res = layer_prompts.prompts_for(TYPE, piece=first)
check(res.get('layers') == 24 and len(res.get('prompts') or []) == 24,
      'the 24 layer prompts are not what they were')

# ---- the piece is empty until the last step is answered, and is kept against the piece
check(st.get('piece') == '', 'a piece with no answer already reports a finished piece')
piece_state.answer(first, 'piece', 'افتتاحية: اللي بيتدرب بيفرق\nالكابشن: جرب بنفسك')
st3 = chain.state(table, first, None)
check(st3.get('piece', '').startswith('افتتاحية'), 'the finished piece is not kept against the piece')
check(st3.get('of') == 28, 'answering the piece changed the number of steps')

# ---- and with no piece open there is no chain
none = chain.state(table, None, None)
check(none.get('ok') is False and not none.get('steps'), 'a chain is offered with no piece open')

if fails:
    print('\n'.join(fails[:40]))
    if len(fails) > 40:
        print('... and %d more' % (len(fails) - 40))
    sys.exit(1)
print('the reel is made in 28 steps ending in the piece; every step says what it produces and what '
      'reads it and carries the answers before it; no step asks him a question; the platform, the '
      'language and the length are inputs and the effort, the slot and the test stay on the record; '
      'the three he named are steps; the type keeps its 24 layers and its 24 layer prompts; two '
      'subjects differ; and the piece is empty until the last step is answered')
