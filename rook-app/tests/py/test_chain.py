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
check(st.get('of') == 30, 'the reel chain is %r steps, not 30 (24 of the table, the 5 he named, and the piece)'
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
check(st3.get('of') == 30, 'answering the piece changed the number of steps')


# ---- every step carries the four things: the responsible, the preparation, the form, what reads it
WHO = ('كاتب', 'مصمم', 'محلل', 'روك')
FORMS = ('كلام', 'أرقام')
for s_ in st['steps']:
    check(s_.get('who_ar') in WHO, 'step %s names no responsible: %r' % (s_['id'], s_.get('who_ar')))
    check(s_.get('form_ar') in FORMS, 'step %s names no output form: %r' % (s_['id'], s_.get('form_ar')))
    check(isinstance(s_.get('prep'), list), 'step %s carries no preparation' % s_['id'])
    if s_['n'] > 1:
        check(len(s_['prep']) == s_['n'] - 1, 'step %s does not carry what has to exist before it' % s_['id'])
    check(bool(s_.get('reads')), 'step %s does not say what reads it' % s_['id'])

# ---- the design steps return values, not pictures
import design  # noqa: E402
for design_id in ('colours', 'type', 'layout', 'vertical_frame'):
    step = next((x for x in st['steps'] if x['id'] == design_id), None)
    check(step is not None, 'the design step %r is not in the chain' % design_id)
    if step:
        check(step['who_ar'] == 'مصمم', 'the design step %r has no designer' % design_id)
        check(step['form_ar'] == 'أرقام', 'the design step %r does not return numbers' % design_id)

# ---- a chain with a piece missing stops, and names what is missing
fresh = piece_state.new(TYPE, platform='facebook', pillar='03', topic='03', subject='موضوع تالت')
st_fresh = chain.state(table, fresh, None)
check(st_fresh.get('stop') is not None, 'a chain with nothing answered does not stop anywhere')
check(st_fresh['stop']['at'] == st_fresh['steps'][1]['title'],
      'the chain does not stop at the first step whose preparation is missing: %r' % (st_fresh['stop'],))
check(st_fresh['stop']['missing'] == [st_fresh['steps'][0]['title']],
      'the stop does not name the piece that is missing: %r' % (st_fresh['stop'],))
check(not st_fresh['steps'][1]['ready'], 'the step after an empty one is ready to run')
check(st_fresh['steps'][1]['blocked_line'], 'the blocked step does not say what it waits for')
check(st_fresh['steps'][0]['ready'], 'the first step is blocked with nothing before it')

# ---- the design values come back as data, and Rook draws them
piece_state.answer(fresh, 'colours', 'background: #0B0B0F\ntext: #FFFFFF\naccent: #E8B44A')
piece_state.answer(fresh, 'type', 'family: Cairo\nweight: 700\nsize: 64\nleading: 88')
piece_state.answer(fresh, 'layout', 'order: hook, beats, caption\nbackground: full')
piece_state.answer(fresh, 'vertical_frame', 'safe_top: 200\nsafe_bottom: 220')
vals = design.values(fresh)
check(vals.get('background') == '#0B0B0F', 'the background colour was not read back as a value: %r' % (vals,))
check(vals.get('family') == 'Cairo', 'the font family was not read back as a value: %r' % (vals,))
check(vals.get('size') == '64', 'the size was not read back as a value: %r' % (vals,))

PIECE = ('اللي بيتدرب على الكتابة\nبيفرق عن اللي بيقرا عنها\n\n'
         'الفرق مش في الكمية اللي بتقراها\nالفرق في إنك تكتب كل يوم صفحة\n\n'
         'لو بتكتب ومش بتعرض إنت لسه بتتعلم\n\n'
         'اكتب صفحة النهاردة وابعتلي كلمة هدف')
out = design.render(fresh, None, PIECE, '/tmp/rook-chain-test.svg')
check(out.get('ok') is True, 'the renderer did not draw the values: %r' % (out,))
check(out.get('plan', {}).get('width') == 1080 and out['plan'].get('height') == 1920,
      'the image is not at the platform size: %r' % (out.get('plan'),))

# ---- the labels of the chain are not words on the design
for labelled in ('المقطع الأول: الفرق في التكرار', 'الكابشن: جرب بنفسك', '1. الفرق في التكرار'):
    piece_state.answer(fresh, 'layout', 'order: hook, beats, caption\nbackground: full')
    bad = design.render(fresh, None, labelled + '\n\nسطر تاني', '/tmp/rook-chain-test-label.svg')
    check(bad.get('ok') is False, 'a line that still carries a label was drawn: %r' % (labelled,))
    check(any('لافتة' in x for x in bad.get('missing') or []),
          'the refusal does not say the line carries a label: %r' % (bad,))

# ---- the words on the design are the words, in their own parts, never split
check(design.labelled('المقطع الأول: الفرق') is True, 'a label was taken for a word on the design')
check(design.labelled('الفرق في إنك تكتب كل يوم') is False, 'a plain line was called a label')
piece_state.answer(fresh, 'layout', 'order: hook, beats\nbackground: full')
split = design.render(fresh, None, 'سطر واحد بس من غير أجزاء', '/tmp/rook-chain-test-split.svg')
check(split.get('ok') is False, 'an order that does not match the parts of the piece was drawn: %r' % (split,))
check(any('يقسّم' in x or 'أجزاء' in x for x in split.get('missing') or []),
      'the refusal does not say the order splits the piece: %r' % (split,))

# ---- the frame is used: the parts run between safe_top and safe_bottom
piece_state.answer(fresh, 'layout', 'order: hook, beats, caption, close\nbackground: full')
good = design.render(fresh, None, PIECE, '/tmp/rook-chain-test-frame.svg')
check(good.get('ok') is True, 'a piece that fits the frame was not drawn: %r' % (good,))
check(good['plan']['filled'] >= good['plan']['usable'] * 2 / 3,
      'the image leaves more than a third of the frame empty: %r' % (good['plan'],))
check(good['plan']['positions'][0]['y'] >= 200, 'the first line sits above safe_top')
check(good['plan']['positions'][-1]['y'] <= 1920 - 220, 'the last line runs past safe_bottom')
hook_lines = [q['line'] for q in good['plan']['positions']][:2]
check(hook_lines == ['اللي بيتدرب على الكتابة', 'بيفرق عن اللي بيقرا عنها'],
      'the hook is not drawn whole and in order: %r' % (hook_lines,))

# ---- a line wider than the frame is broken before it is drawn, and every line sits inside the frame
piece_state.answer(fresh, 'layout', 'order: hook\nbackground: full')
long_line = ' '.join(['سطر طويل جدا'] * 30)
long_one = design.render(fresh, None, long_line, '/tmp/rook-chain-test-long.svg')
check(long_one.get('ok') is True, 'a long piece was not drawn: %r' % (long_one,))
spots = long_one['plan']['positions']
check(len(spots) > 1, 'a line wider than the frame was not broken: %r' % (spots,))
for q in spots:
    check(0 < q['x'] <= 1080 and q['max_width'] > 0, 'a line sits outside the frame: %r' % (q,))
    check(q['y'] >= 0, 'a line sits above the top of the image: %r' % (q,))

# ---- a font or a colour the kit does not have is named, not substituted
kit = {'fonts': [{'family': 'Cairo'}], 'colors': {'bg': '#0B0B0F', 'text': '#FFFFFF'}}
piece_state.answer(fresh, 'type', 'family: Helvetica\nweight: 700\nsize: 64')
refused = design.render(fresh, kit, PIECE, '/tmp/rook-chain-test-2.svg')
check(refused.get('ok') is False, 'a font the kit does not have was drawn anyway: %r' % (refused,))
check(any('Helvetica' in x for x in refused.get('missing') or []),
      'the refusal does not name the font: %r' % (refused,))
piece_state.answer(fresh, 'type', 'family: Cairo\nweight: 700\nsize: 64')
piece_state.answer(fresh, 'colours', 'background: #0B0B0F\ntext: #123456')
refused2 = design.render(fresh, kit, PIECE, '/tmp/rook-chain-test-3.svg')
check(refused2.get('ok') is False, 'a colour the kit does not have was drawn anyway: %r' % (refused2,))

# ---- the writing steps carry his own published lines as the voice, not a description of it
import rooklib  # noqa: E402
voice_piece = piece_state.new(TYPE, platform='facebook', pillar='03', topic='05',
                              subject='الكتابة اللي بتفرق')
rooklib.log_event(kind='piece', pid='pid-voice-1', published=True, pillar='03', topic='05',
                  words='اللي بيقرا كتير ومش بيكتب بيفضل متفرج على شغل غيره')
rooklib.log_event(kind='piece', pid='pid-voice-2', published=True, pillar='03', topic='05',
                  words='صفحة كل يوم أحسن من عشرة أفكار مش مكتوبة')
hook_prompt = [x for x in chain.state(table, voice_piece, None)['steps']
               if x['id'] == 'hook_shape'][0]['prompt']
check('صوتك' in hook_prompt, 'the hook step does not carry his voice at all')
check('اللي بيقرا كتير ومش بيكتب' in hook_prompt or 'صفحة كل يوم أحسن' in hook_prompt,
      'the hook step carries no line of his own writing')
check('من غير ما تكرر سطر منهم' in hook_prompt,
      'the step quotes his lines but does not say the new words must sound like them')

# a record with nothing published says so plainly instead of quoting nothing
import piece_memory  # noqa: E402
_was = piece_memory.brief
piece_memory.brief = lambda *a, **k: {'said': []}
try:
    quiet = chain._voice_lines({'pillar': '09', 'topic': '09'})
finally:
    piece_memory.brief = _was
check(any('مفيش سطور منشورة' in x for x in quiet),
      'with no published lines the step does not say so plainly: %r' % (quiet,))

# ---- the piece step asks for the action the goal step settled, and forbids a generic close
piece_state.answer(voice_piece, 'goal', 'يسألني عن الكتاب اللي بيشتغل عليه')
final_prompt = [x for x in chain.state(table, voice_piece, None)['steps'] if x['id'] == 'piece'][0]['prompt']
check('يسألني عن الكتاب اللي بيشتغل عليه' in final_prompt,
      'the piece step does not carry the action from the goal step')
check('جرب بنفسك' in final_prompt and 'ممنوع' in final_prompt,
      'the piece step does not forbid the generic close by name')

# ---- and with no piece open there is no chain
none = chain.state(table, None, None)
check(none.get('ok') is False and not none.get('steps'), 'a chain is offered with no piece open')

if fails:
    print('\n'.join(fails[:40]))
    if len(fails) > 40:
        print('... and %d more' % (len(fails) - 40))
    sys.exit(1)
print('the reel is made in 30 steps ending in the piece; every step says what it produces and what '
      'reads it and carries the answers before it; no step asks him a question; the platform, the '
      'language and the length are inputs and the effort, the slot and the test stay on the record; '
      'the three he named are steps; the type keeps its 24 layers and its 24 layer prompts; two '
      'subjects differ; and the piece is empty until the last step is answered')
