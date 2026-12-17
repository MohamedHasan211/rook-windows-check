# -*- coding: utf-8 -*-
"""The kit as decisions a piece can break, checked on the layer's answer and on the finished piece.

A kit is not a description: it says what this brand never does. This holds that the decisions are
read out of the kit and checked - the words it bans, the promise that never goes out without its
condition, the colour ceiling - on the answer a layer settled and on the finished piece's own words,
through one function, so the two checks cannot drift apart. And it holds what is printed but not
checked, so nothing is passed for having been ignored.
"""
import json, os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-brand-')
os.environ['ROOK_DATA'] = data
import brand_exec  # noqa: E402
import piece_judge  # noqa: E402
import layer_prompts  # noqa: E402
import layers  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

KIT = json.load(open(os.path.join(ROOT, 'brand-src', 'brand.json'), encoding='utf-8'))
R = brand_exec.rules(KIT)
check(len(R['banned_words']) > 10, 'the kit\u2019s banned words were not read')
check(R['promise_condition'], 'the kit\u2019s promise condition was not read')
check(R['max_colours'] == 3, 'the kit\u2019s colour ceiling was not read')

BANNED = R['banned_words'][1]          # a word the kit bans
CLEAN = 'هدفك مكتوب قبل ما نبدأ، والمنهج على شغلك، والقياس على تنفيذك.'

# ---- the words: a banned word is refused, and the refusal names the decision and the word
v = brand_exec.check_words('%s %s' % (BANNED, CLEAN), KIT)
check(v and v[0]['rule'] == 'a word this brand never uses', 'a banned word was not refused: %r' % (v,))
check(BANNED in v[0]['quote'] and v[0]['why'], 'the refusal does not name the word and the decision')
check(brand_exec.check_words(CLEAN, KIT) == [], 'clean words were refused')

# ---- the promise never goes out without its condition
promise_layer = next(L for L in layers.table_for('Facebook photo post')['layers']
                     if L.get('ingredient') == 'promise')
check(bool(promise_layer), 'this type has no promise layer, so the test proves nothing')
alone = brand_exec.check_answer(promise_layer, 'مضمون الوصول للهدف.', KIT)
check(any('without its condition' in x['rule'] for x in alone),
      'a promise without its condition was accepted: %r' % (alone,))
with_cond = brand_exec.check_answer(promise_layer, 'مضمون الوصول للهدف. إنك تنفّذ اللي اتفقنا عليه.', KIT)
check(with_cond == [], 'a promise with its condition was refused: %r' % (with_cond,))

# ---- the finished piece goes through the same check, on the words the renderer read
facts = {'kind': 'image', 'file': {'width': 1080, 'height': 1350,
                                   'words': {'on_screen': 'A line', 'caption': BANNED + ' ' + CLEAN}},
         'frames': [{'clip_pct': 0.0}]}
j = piece_judge.judge('Facebook photo post', 'facebook', facts)
breaks = brand_exec.check_piece(j, KIT)
check(any(b['where'] == 'the finished piece' for b in breaks),
      'a banned word in the finished piece was not caught: %r' % (breaks,))
clean_facts = {'kind': 'image', 'file': {'width': 1080, 'height': 1350,
                                         'words': {'on_screen': 'A line', 'caption': CLEAN}},
               'frames': [{'clip_pct': 0.0}]}
check(brand_exec.check_piece(piece_judge.judge('Facebook photo post', 'facebook', clean_facts), KIT) == [],
      'a clean finished piece was refused by the kit')

# ---- the colour ceiling is a decision too
many = {'kind': 'image', 'file': {'width': 1080, 'height': 1350, 'colours': ['teal', 'cream', 'ochre', 'ink'],
                                  'words': {'caption': CLEAN}}, 'frames': [{'clip_pct': 0.0}]}
cb = brand_exec.check_piece(piece_judge.judge('Facebook photo post', 'facebook', many), KIT)
check(any('no more than 3 colours' in x['rule'] for x in cb),
      'a piece over the colour ceiling was accepted: %r' % (cb,))

# ---- the prompt prints the decisions that bear on this layer, and only those
first = layer_prompts.prompts_for('Facebook photo post', brand=KIT)['prompts'][0]
check('Words this brand never uses' in first, 'the prompt does not carry the banned words')
check('No more than 3 colours' in first, 'the prompt does not carry the colour ceiling')
check('without its condition' not in first, 'the promise rule is printed on a layer it cannot break')
promise_prompt = layer_prompts.prompts_for('Facebook photo post', brand=KIT)['prompts'][
    [L['id'] for L in layers.table_for('Facebook photo post')['layers']].index(promise_layer['id'])]
check('without its condition' in promise_prompt, 'the promise layer\u2019s prompt does not carry its rule')

# ---- what the kit decides and this build cannot check is named, never passed
un = brand_exec.unmeasured(KIT)
check(any('layout decisions' in x for x in un), 'the unchecked layout decisions are not named')
check(any('gradient' in x for x in un), 'the unchecked gradient rule is not named')

if fails:
    print('\n'.join(fails[:20]))
    if len(fails) > 20:
        print('... and %d more' % (len(fails) - 20))
    sys.exit(1)
print('the kit is read as decisions: banned words refused with the word named, the promise refused '
      'without its condition, the colour ceiling checked on the finished piece through the same '
      'function, the prompt carrying the decisions this layer can break, and the unchecked ones named')
