# -*- coding: utf-8 -*-
"""The accent is a rule of the type layer, and a rule nothing calls is not a rule: this drives the
route the screen uses, checks what it answers with and without a closing line, and checks that the
screen asks for it rather than holding its own copy of the rule."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
os.environ['ROOK_DATA'] = tempfile.mkdtemp(prefix='rook-accent-')
import rooklib  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


# ---- 1. a caller uses it: the route the screen calls answers with the plan
with_line = rooklib.dispatch('/api/accent', {'words': 'الجملة الأولى.\nتحب تجربها إمتى؟'})
check(with_line.get('used') is True, 'a piece with a closing line got no accent: %r' % (with_line,))
check(with_line.get('family') == 'Amiri', 'the accent is not the kit\'s face: %r' % (with_line.get('family'),))
check(with_line.get('uses') == 1 and with_line.get('max_uses') == 1,
      'the accent is not used once: %r' % ({'uses': with_line.get('uses'), 'max': with_line.get('max_uses')},))
check(with_line.get('line') == 'تحب تجربها إمتى؟',
      'the accent does not name the closing sentence itself: %r' % (with_line.get('line'),))
check(isinstance(with_line.get('line'), str),
      'the accent carries something other than the sentence: %r' % (type(with_line.get('line')),))
check('the closing line' in str(with_line.get('where')), 'the accent does not say where it goes: %r' % (with_line.get('where'),))

# ---- 2. no closing line, no accent, and it says why
empty = rooklib.dispatch('/api/accent', {'words': ''})
check(empty.get('used') is False, 'a piece with no closing line was given an accent')
check('no closing line' in str(empty.get('why')), 'the refusal does not say why: %r' % (empty.get('why'),))
check(empty.get('line') is None, 'an unused accent still carries a line: %r' % (empty.get('line'),))

# ---- 3. a kit that names no accent face: nothing is set in one
real_brand = rooklib.brand
try:
    rooklib.brand = lambda: {'ok': True, 'type': {}, 'rules': []}
    none = rooklib.dispatch('/api/accent', {'words': 'جملة. تحب تجربها إمتى؟'})
    check(none.get('used') is False, 'a kit with no accent face still set an accent: %r' % (none,))
    check('names no accent face' in str(none.get('why')), 'the refusal does not say why: %r' % (none.get('why'),))
finally:
    rooklib.brand = real_brand

# ---- 4. the screen asks the core for it, at the point where the piece is assembled
app_js = open(os.path.join(ROOT, 'ui', 'app.js'), encoding='utf-8').read()
check("route('accent'" in app_js, 'the screen never asks the core for the accent')
check('S.accent.used' in app_js or 'S.accent.family' in app_js,
      'the screen asks for the accent and does not show it')
check('accent_plan' not in app_js, 'the screen holds its own copy of the accent rule')

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the accent: one route, one caller, one use at the closing sentence, and no accent when the '
      'kit names none or the piece has no closing line')
