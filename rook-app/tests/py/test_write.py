# -*- coding: utf-8 -*-
"""The piece comes out at the end, and the step that writes it is not a layer.

He did all 24 layers of a Facebook reel on 2.6.16 and got no post: the 24 are specifications, the
assembly collects them, and nothing in the chain wrote anything. Then he said the thing that decided
the shape: "i saw that the prompts are useless to my final outcome." What he wanted was the prompt
and the model he uses giving him the final piece.

So the write prompt stands on what Rook already holds - the brand and its rules, the pillar, the
platform, the length and the subject he gave - and not on the 24 answers. What is held here:

  * one prompt, in Egyptian Arabic, that asks for the piece itself: the hook line as it appears on
    screen, the beats and what is said in each, the caption as it will be pasted, the close beat;
  * it carries the piece's own subject, platform and length, and it works with none of the 24
    answers filled - that is the whole point of the change;
  * it forbids the three answers that are not the piece: a summary of the specification, a question
    back to him, and a set of options;
  * two different pieces give materially different prompts;
  * the write is not a layer: the type keeps its count, the table is untouched, and the write is not
    among the layer prompts;
  * the finished piece is empty until he puts one in, and is kept against the open piece when he
    does.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
import layer_prompts  # noqa: E402
import layers  # noqa: E402
import piece_state  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


def arabic_share(text):
    letters = [c for c in str(text) if c.isalpha()]
    if not letters:
        return 0.0
    ar = [c for c in letters if '\u0600' <= c <= '\u06ff']
    return float(len(ar)) / float(len(letters))


TYPE = 'facebook reel'
table = layers.table_for(TYPE)
check(table is not None, 'there is no table for %r, so nothing here can be checked' % TYPE)
if table is None:
    print('\n'.join(fails))
    sys.exit(1)
ids = [L['id'] for L in table['layers']]

# ---- two pieces of the same type, and neither of them has a single layer answered
first = piece_state.new(TYPE, platform='facebook', pillar='01', topic='01',
                        subject='الفرق بين اللي بيتدرب واللي بيقرا عنه')
second = piece_state.new(TYPE, platform='facebook', pillar='02', topic='02',
                         subject='ليه أغلب الناس بتوقف بعد أول أسبوع')
check(not (first.get('answers') or {}), 'the first piece arrived with answers already on it')

one = layer_prompts.write_prompt(table, first, None)
two = layer_prompts.write_prompt(table, second, None)

check(bool(one) and bool(two), 'a piece produced no write prompt')
check(one != two, 'two different pieces of the same type produced the same write prompt')

# ---- it stands on what the piece holds, not on the layers
check('الفرق بين اللي بيتدرب واللي بيقرا عنه' in one,
      'the prompt does not carry the subject he gave')
check('ليه أغلب الناس بتوقف بعد أول أسبوع' in two,
      'the second prompt does not carry its own subject')
check('facebook' in one, 'the prompt does not carry the platform')
check('كلمة كحد أقصى' in one, 'the prompt does not state a length')
for lid in ids:
    check(lid not in one, 'the write prompt still depends on the layer answers: it names %s' % lid)
    check(lid not in two, 'the write prompt still depends on the layer answers: it names %s' % lid)
check('FR19' not in one and 'Post caption' not in one,
      'the write prompt carries a layer of the table')

# ---- with a brand loaded, the kit's own rules are in the prompt, quoted as they are
kit = {'identity': {'name_ar': 'راكزا'},
       'banned': {'words': ['مجاني', 'مضمون']},
       'color_rules': {'max_colors': 3}}
with_brand = layer_prompts.write_prompt(table, first, kit)
check('راكزا' in with_brand, 'the prompt does not name the brand')
check('مجاني' in with_brand, 'the prompt does not carry the words the brand never uses')
check('No more than 3 colours' in with_brand, 'the prompt does not carry the kit\u2019s colour rule')
check('الفرق بين اللي بيتدرب واللي بيقرا عنه' in with_brand, 'the prompt lost the subject when a brand was loaded')

# ---- the pillar is in it even when he has not typed a subject yet
no_subject = piece_state.new(TYPE, platform='facebook', pillar='01', topic='01')
no_subject['pillar_name'] = 'الالتزام'
bare = layer_prompts.write_prompt(table, no_subject, None)
check('الالتزام' in bare, 'the prompt does not carry the pillar when there is no subject yet')

# ---- the four things the piece is made of are demanded, in Arabic
for want, why in [
        ('سطر الافتتاح', 'the hook line'),
        ('المقاطع', 'the beats'),
        ('الكابشن', 'the caption'),
        ('مقطع القفل', 'the close beat')]:
    check(want in one, 'the write prompt does not ask for %s (%s)' % (why, want))

# ---- the three answers that are not the piece are forbidden
check('ملخص للمواصفات' in one, 'the prompt does not forbid answering with a summary of the specification')
check('ممنوع تسأل سؤال' in one, 'the prompt does not forbid asking him a question')
check('ممنوع تقترح اختيارات' in one, 'the prompt does not forbid offering options')
check('عربي مصري' in one, 'the prompt does not ask for Egyptian Arabic')

# ---- and it is Arabic, not English with an Arabic line at the top: he judges what he can read
check(arabic_share(one) > 0.9,
      'the write prompt is mostly not Arabic (%.2f of its letters)' % arabic_share(one))

# ---- the write is not a layer of the type
check(len(table['layers']) == 24, 'the reel table no longer has 24 layers: %d' % len(table['layers']))
check(layer_prompts.WRITE_ID not in ids, 'the write has become a layer of the table')
res = layer_prompts.prompts_for(TYPE, piece=first)
check(res.get('ok') is True, 'the prompts for the reel were refused')
check(res.get('layers') == 24, 'the type now reports %r layers' % (res.get('layers'),))
check(len(res.get('prompts') or []) == 24, 'the type now produces %d layer prompts' % len(res.get('prompts') or []))
check(all(layer_prompts.WRITE_ID != (L.get('id') or '') for L in table['layers']),
      'a layer of the table carries the write id')
check(res.get('write') == one, 'the write prompt in the prompt set is not the one written for the piece')
check((res.get('write') or '').split('\n')[0] not in [p.split('\n')[0] for p in res.get('prompts') or []],
      'the write prompt is printed as one of the layer prompts')

# ---- the finished piece is empty until he puts one in, and is kept against the piece when he does
check(res.get('write_answer') == '', 'a piece with no write answer already reports a finished piece')
piece_state.answer(first, layer_prompts.WRITE_ID, 'البوست اللي رجع من الموديل')
again = layer_prompts.prompts_for(TYPE, piece=first)
check(again.get('write_answer') == 'البوست اللي رجع من الموديل',
      'the finished piece is not kept against the open piece: %r' % (again.get('write_answer'),))
check(again.get('layers') == 24, 'saving a piece changed the layer count to %r' % (again.get('layers'),))

# ---- and with no piece open there is nothing to write for
none = layer_prompts.prompts_for(TYPE)
check(none.get('write') == '', 'a write prompt is offered with no piece open')

if fails:
    print('\n'.join(fails[:40]))
    if len(fails) > 40:
        print('... and %d more' % (len(fails) - 40))
    sys.exit(1)
print('the write prompt stands on the brand, the pillar, the platform, the length and the subject he '
      'gave, with none of the %d layers answered; it is Arabic, it demands the hook line, the beats, '
      'the caption and the close beat, it forbids a summary of the specification, a question and a set '
      'of options, two pieces give materially different prompts, the type keeps its %d layers and the '
      'write is not one of them, and the finished piece is empty until he puts one in'
      % (len(ids), len(ids)))
