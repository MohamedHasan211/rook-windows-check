# -*- coding: utf-8 -*-
"""The gate says which rules it could not read here and where each one gets its input. A rule that
needs something he enters on another screen is named as not checked, never passed on silence.

Two rules changed on 20 December, and this file holds the new behaviour. L2 and L10 are about a
picture; a piece that is copy only has no picture, so they do not apply to it and are said to be not
applicable instead of unreadable - counted as unreadable they kept every copy from ever passing. L3 is
about the colours on the surface: with no picture and no colour named there is nothing to compare, so
it is his to answer on the gate screen, and his answer puts it on the record.
"""
import os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-inputs-')
os.environ['ROOK_DATA'] = data
import rooklib  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

rooklib.dispatch('/api/reading', {'strangers': '3', 'repeats': '2', 'date': '2026-12-15'})
TEXT = 'ستة أرقام في التقرير خلّت الشغل أوضح ١٣٠٠.'

# the copy-only path: no picture, so the picture rules do not apply, and the colour rule is his
g = rooklib.gate_report(None, 'instagram', 'post', TEXT)
rows = {r['check']: r for r in g['rows']}
check(rows.get('The copy: L2', {}).get('verdict') == 'n/a',
      'the mark rule is not said to be not applicable on a piece with no picture: %r'
      % (rows.get('The copy: L2'),))
check(rows.get('The copy: L10', {}).get('verdict') == 'n/a',
      'the photo rule is not said to be not applicable on a piece with no picture')
check(rows.get('The copy: L9', {}).get('verdict') == 'n/a',
      'the report rule is not said to be not applicable to a post')
check(rows.get('The copy: L3', {}).get('verdict') == 'you',
      'the colour rule is not put to him when no colour was named: %r' % (rows.get('The copy: L3'),))
check('palette chips on this screen' in (rows.get('The copy: L3', {}).get('fix') or ''),
      'the colour rule does not name the control that answers it: %r'
      % (rows.get('The copy: L3', {}).get('fix'),))
check('The copy, unchecked' not in rows,
      'a rule that does not apply is still counted as unread: %r' % (list(rows),))

# every rule the gate leaves unread carries a place its input comes from, and that place is a control
chk = rooklib.brand_check(TEXT, [], 'post', None)
for u in chk['unchecked']:
    check(bool(u.get('where')), 'rule %s says what it needs and not where it comes from' % u['rule'])
for u in chk.get('mine') or []:
    check(bool(u.get('ask')), 'rule %s is his to answer and does not say what to do' % u['rule'])

# with the colours given, the colour rule is read and no longer put to him
chk2 = rooklib.brand_check(TEXT, ['orange'], 'post', None)
check('L3' not in [u['rule'] for u in chk2['unchecked']],
      'the colour rule is still listed as unread after the colours were given')
check('L3' not in [u['rule'] for u in chk2.get('mine') or []],
      'the colour rule is still put to him after the colours were given')

# a picture changes what applies: the mark and the photo become rules the gate cannot read
chk3 = rooklib.brand_check(TEXT, [], 'post', None, surface=True)
check('L2' in [u['rule'] for u in chk3['unchecked']],
      'with a picture given, the mark rule is not listed as unreadable')

shutil.rmtree(data, ignore_errors=True)
if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the gate names the rules it could not read and where each one comes from, says which do not '
      'apply to a piece with no picture, and puts the colour rule to him with the control that answers it')
