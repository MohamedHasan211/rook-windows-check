# -*- coding: utf-8 -*-
"""The gate says which rules it could not read here and where each one gets its input. A rule that
needs something he enters on another screen is named as not checked, never passed on silence."""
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

# the text-only path: the colours are not supplied here, so the colour rule cannot be read
g = rooklib.gate_report(None, 'instagram', 'post', 'ستة أرقام في التقرير خلّت الشغل أوضح ١٣٠٠.')
rows = {r['check']: r for r in g['rows']}
check('Rules that need something from another screen' in rows,
      'the gate does not say which rules need something he enters elsewhere: %r' % (list(rows),))
said = rows.get('Rules that need something from another screen', {})
check(said.get('verdict') == 'could not',
      'a rule that was not read was not marked as not read: %r' % (said.get('verdict'),))
check('L3' in (said.get('found') or ''), 'the colours rule is not named: %r' % (said.get('found'),))
check('piece screen' in (said.get('found') or ''),
      'the sentence does not say where the colours come from: %r' % (said.get('found'),))
check('not a pass' in (said.get('fix') or ''),
      'the sentence does not say that this is not a pass: %r' % (said.get('fix'),))
check('The copy, unchecked' in rows, 'the unchecked line is gone')

# every rule the gate leaves unread carries a place it comes from
chk = rooklib.brand_check('ستة أرقام في التقرير ١٣٠٠.', [], 'post', None)
for u in chk['unchecked']:
    check(bool(u.get('where')), 'rule %s says what it needs and not where it comes from' % u['rule'])

# with the colours given, the colour rule is read and no longer listed as missing
chk2 = rooklib.brand_check('ستة أرقام في التقرير ١٣٠٠.', ['orange'], 'post', None)
check('L3' not in [u['rule'] for u in chk2['unchecked']],
      'the colour rule is still listed as unread after the colours were given')

shutil.rmtree(data, ignore_errors=True)
if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the gate names the rules it could not read and where each one comes from')
