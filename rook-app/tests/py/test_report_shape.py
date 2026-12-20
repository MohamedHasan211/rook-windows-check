# -*- coding: utf-8 -*-
"""The report shape: the brief prints a cap and the five things the report page carries, and the
gate enforces exactly those. The brief's own header promises nothing is checked that is not
written there, so the header's promise is the test."""
import os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-report-')
os.environ['ROOK_DATA'] = data
import rooklib  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

rooklib.dispatch('/api/reading', {'strangers': '3', 'repeats': '2', 'date': '2026-12-15'})

sp = rooklib.content_spec('٠٢', None, 'instagram', None, 'eg_ar', 'report')
check(sp.get('ok') is True, 'the report brief did not build: %r' % (sp.get('why'),))
text = sp.get('text') or ''
cap = sp.get('cap')

# ---- the cap: printed in the brief, and enforced by the gate at the same number
check(isinstance(cap, int) and cap > 0, 'the report brief carries no cap: %r' % (cap,))
check(('Hard cap: %d words' % cap) in text, 'the brief does not print the report cap')
long_copy = ('كلمة ' * (cap + 40)).strip()
breaks = rooklib.brand_check(long_copy, [], 'report',
                             {'client': 'a client', 'goal': 'the goal', 'scores': '8/10',
                              'no': 'R-14', 'date': '2026-12-16'})['breaks']
caps = [b for b in breaks if b['rule'] == 'cap']
check(bool(caps), 'a report copy of %d words passed a brief that prints a cap of %d'
      % (cap + 40, cap))
if caps:
    check(str(cap) in caps[0]['line'],
          'the gate used a different cap from the brief: brief %r, gate %r' % (cap, caps[0]['line']))

# ---- the five fields: named in the brief, refused by the gate when one is missing
for word in ('client', 'goal', 'scores', 'report number', 'date'):
    check(word in text.lower(), 'the brief never names the report field %r the gate refuses' % (word,))
check('report page' in text.lower(), 'the brief never says the report page carries five things')
full = {'client': 'a client', 'goal': 'the goal', 'scores': '8/10', 'no': 'R-14', 'date': '2026-12-16'}
check(not [b for b in rooklib.brand_check('نص قصير ١٤', [], 'report', full)['breaks']
           if b['rule'] == 'L9'], 'a complete report page was refused')
for k in full:
    part = dict(full)
    part.pop(k)
    hit = [b for b in rooklib.brand_check('نص قصير ١٤', [], 'report', part)['breaks'] if b['rule'] == 'L9']
    check(bool(hit), 'a report page without %r passed the gate' % (k,))

# ---- every rule the gate can refuse a report for is written in the brief
check('Nothing is checked that is' in text, 'the brief no longer carries its own promise')
for phrase in ('the report page carries all five', 'one missing'):
    check(phrase in text.lower(), 'the brief does not state the five-field rule the gate enforces')

# the same promise for the other shapes still holds
for shape in ('post', 'reel', 'carousel', 'story'):
    s2 = rooklib.content_spec('٠٢', None, 'instagram', None, 'eg_ar', shape)
    check(('Hard cap: %d words' % s2['cap']) in (s2.get('text') or ''),
          'the brief for %s does not print its cap' % shape)

shutil.rmtree(data, ignore_errors=True)
if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the report shape: one cap in the brief and the gate, and the five fields named in both')
