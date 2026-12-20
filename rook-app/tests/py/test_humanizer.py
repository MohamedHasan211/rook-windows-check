# -*- coding: utf-8 -*-
"""The signs of machine writing, in his language: forbidden before the words, named after them.

He sent blader/humanizer with no words, right after calling the piece a hundred-percent failure. The
list of patterns is that project's (MIT), drawn from Wikipedia's "Signs of AI writing"; what is held
here is that the list reaches the writing steps as things the words may not contain, that his own
published lines still come first, and that the judge names the line that broke a rule instead of
saying the text "sounds like a model".
"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
os.environ.setdefault('ROOK_DATA', tempfile.mkdtemp(prefix='rook-human-'))

import humanizer  # noqa: E402
import chain  # noqa: E402
import layers  # noqa: E402
import piece_state  # noqa: E402
import piece_judge  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


# ---- the list is the source's, in Arabic, and it says where it came from
check('blader/humanizer' in humanizer.SOURCE and 'MIT' in humanizer.SOURCE,
      'the source of the pattern list is not credited in the module')
numbers = [p['n'] for p in humanizer.PATTERNS]
check(len(numbers) >= 20, 'the list carries %d patterns, which is not the source list' % len(numbers))
check(1 in numbers and 26 in numbers, 'the list does not span the source numbering')
for p in humanizer.PATTERNS:
    check(bool(p.get('ar')), 'pattern %d has no Arabic wording' % p['n'])
    check(any('\u0600' <= ch <= '\u06ff' for ch in p['ar']),
          'pattern %d is not written in Arabic' % p['n'])
    check(not p['ar'].strip().lower().startswith(('do not', "don't", 'avoid')),
          'pattern %d is still an English instruction' % p['n'])

# ---- the checker names the line, and leaves clean words alone
BAD = ('النهارده هنتكلم عن الكتابة — الحقيقة إنها مش مجرد عادة، دي نقلة نوعية. '
       'جدير بالذكر إن الكتابة مما يعكس شخصيتك، وفي النهاية ده اللي يهم.')
hits = humanizer.check(BAD)
check(len(hits) >= 3, 'a text full of the signs came back with %d hits' % len(hits))
for h in hits:
    check(h['line'] and h['line'] in BAD, 'a hit does not carry the line it came from: %r' % (h,))
    check(h['rule'] in [p['ar'] for p in humanizer.PATTERNS], 'a hit carries a rule from nowhere')
said = humanizer.judge(BAD)
check(said.startswith('السطر ده'), 'the judge does not name the line: %r' % said)
check('نقلة نوعية' in said or 'مش مجرد' in said or 'جدير بالذكر' in said,
      'the judge names no rule he can act on: %r' % said)

GOOD = ('اكتب صفحة كل يوم.\nالصفحة اللي محدش شافها هي اللي بتعلمك.\n'
        'لو الكلام وحش، اكتبه تاني بكرة.')
check(humanizer.check(GOOD) == [], 'clean words were flagged: %r' % (humanizer.check(GOOD),))
check(humanizer.judge(GOOD) == '', 'clean words got a sentence from the judge: %r' % humanizer.judge(GOOD))

# a weak sign on its own is not a fault, as the source says: one dash proves nothing
check(humanizer.judge('النهارده كتبت صفحة — وبكرة هكتب صفحة تانية') == '',
      'a single dash was called a fault on its own')

# ---- the writing steps carry the list, after his own lines
table = layers.table_for('facebook reel')
piece = piece_state.new('facebook reel', platform='facebook', pillar='03', topic='05', subject='الكتابة')
for step_id in ('hook_shape', 'beat_plan', 'captions', 'post_caption', 'piece'):
    step = next((x for x in chain.state(table, piece, None)['steps'] if x['id'] == step_id), None)
    check(step is not None, 'the step %r is not in the chain' % step_id)
    if not step:
        continue
    text = step['prompt']
    check('ممنوع' in text, 'the step %r does not carry the list of forbids' % step_id)
    check('مش مجرد' in text, 'the step %r does not carry the first pattern' % step_id)
    if 'صوتك' in text:
        check(text.index('صوتك') < text.index('ممنوع'),
              'the forbids come before his own lines in %r: his voice has to come first' % step_id)

# a step that writes no words does not carry the list
plan = next(x for x in chain.state(table, piece, None)['steps'] if x['id'] == 'colours')
check('مش مجرد' not in plan['prompt'], 'a design step carries the writing forbids')

# ---- what the source calls the harder half: numbers, quotations, and the action the close carries
miss = humanizer.protect('كتبت 3000 كلمة في ساعة. «جملة محدش قالها»', sources='كتبت 2000 كلمة',
                         action='يسألني عن الكتاب اللي بيشتغل عليه')
kinds = [m['why'] for m in miss]
check(any('3000' in w for w in kinds), 'an invented number was not caught: %r' % (kinds,))
check(any('مش موجودة' in w for w in kinds), 'a quotation nobody said was not caught: %r' % (kinds,))
check(any('القفل' in w for w in kinds), 'a close that asks for nothing was not caught: %r' % (kinds,))
kept = humanizer.protect('كتبت 2000 كلمة. «كلمة قالها»\nابعتلي الكتاب اللي بتشتغل عليه',
                         sources='كتبت 2000 كلمة وقال كلمة قالها', action='يسألني عن الكتاب اللي بيشتغل عليه')
check(kept == [], 'words that keep the number, the quotation and the action were flagged: %r' % (kept,))

# the one-line closer is read against the action the goal asked for, not banned on its own
action = 'يسألني عن الكتاب اللي بيشتغل عليه'
check(humanizer.judge('اكتب صفحة النهاردة.\nجرب بنفسك', action) != '',
      'a close that asks for nothing was passed')
check(humanizer.judge('اكتب صفحة النهاردة.\nابعتلي الكتاب اللي بتشتغل عليه', action) == '',
      'a close that carries the action was still called a one-line closer')

# the vendored original is theirs, and it is in the repo with its licence
import os  # noqa: E402
vend = os.path.join(ROOT, 'vendor', 'humanizer')
check(os.path.isfile(os.path.join(vend, 'SKILL.md')), 'the vendored SKILL.md is not in the repo')
check(os.path.isfile(os.path.join(vend, 'LICENSE')), 'the licence is not beside the vendored file')
lic = open(os.path.join(vend, 'LICENSE'), encoding='utf-8').read()
check('MIT License' in lic and 'Siqi Chen' in lic, 'the vendored licence is not the MIT one it came with')
skill = open(os.path.join(vend, 'SKILL.md'), encoding='utf-8').read()
check('5.0.2' in skill and 'What to protect' in skill, 'the vendored file is not the one that was sent')
check(humanizer.VENDORED.endswith('vendor/humanizer/SKILL.md'), 'the module does not point at the vendored file')

# ---- the judge runs over the words and names the line
out = piece_judge.judge('Facebook reel', 'facebook', {},
                        words={'on_screen': 'النهارده هنتكلم عن الكتابة — دي نقلة نوعية.',
                               'caption': 'جدير بالذكر إن الكتابة مهمة.'})
check(out.get('ok') is True, 'the judge refused to run: %r' % (out.get('why'),))
w = out.get('writing') or {}
check(w.get('checked') is True, 'the judge did not check the words at all')
check(w.get('clean') is False, 'the judge passed words that carry the signs')
check('نقلة نوعية' in (w.get('said') or '') or 'جدير بالذكر' in (w.get('said') or ''),
      'the judge does not name the line that broke a rule: %r' % (w.get('said'),))
check(len(w.get('hits') or []) >= 2, 'the judge lists no hits for a text with two')

if fails:
    print('\n'.join(fails[:20]))
    if len(fails) > 20:
        print('... and %d more' % (len(fails) - 20))
    sys.exit(1)
print('the signs of machine writing, %d of them, in Arabic: forbidden in the writing steps after his '
      'own lines, checked in the judge, and the line that broke a rule is named' % len(humanizer.PATTERNS))
