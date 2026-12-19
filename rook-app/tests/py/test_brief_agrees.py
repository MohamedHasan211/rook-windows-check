# -*- coding: utf-8 -*-
"""The brief and the gate are the same rules: one cap from the piece type, the closing question
rule stated in both, every problem shown, and every rule the gate enforces written in the brief."""
import os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-agree-')
os.environ['ROOK_DATA'] = data
import rooklib  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

rooklib.dispatch('/api/reading', {'strangers': '3', 'repeats': '2', 'date': '2026-12-15'})
rooklib.log_event(kind='piece', pid='a1', pillar='٠٢', topic='', platform='instagram',
                  published=True, ts='2026-12-10 10:00')
rooklib.log_event(kind='piece_reading', pid='a1', platform='instagram', reach=1300,
                  source='https://www.instagram.com/p/a1/', date='2026-12-12')

# ---- one cap: the brief's number is the gate's number, for every type
for shape in ('post', 'reel', 'carousel', 'story'):
    sp = rooklib.content_spec('٠٢', None, 'instagram', None, 'eg_ar', shape)
    cap = sp.get('cap')
    copy = ('كلمة ' * (cap + 3)).strip()
    breaks = [b for b in rooklib.brand_check(copy, [], shape, None)['breaks'] if b['rule'] == 'cap']
    check(bool(breaks), 'the gate did not refuse a %s copy of %d words' % (shape, cap + 3))
    if breaks:
        check(str(cap) in breaks[0]['line'],
              'the gate used a different cap from the brief for %s: brief %r, gate %r'
              % (shape, cap, breaks[0]['line']))
    check(('the cap for %s' % sp.get('cap_what')) in (sp.get('text') or '') or
          ('Hard cap: %d words' % cap) in (sp.get('text') or ''),
          'the brief does not state the cap for %s' % shape)

# ---- the closing question: the ask passes, the rhetorical one does not
ask = 'الرقم اللي وقف قدامي كان ١٣٠٠ على ٢٠٢٦-١٢-٠٦. تقدر تبعت كلمة هدف في رسالة؟'
rhet = 'الرقم اللي وقف قدامي كان ١٣٠٠ على ٢٠٢٦-١٢-٠٦. ومش ده اللي نفسك فيه؟'
check(not [b for b in rooklib.brand_check(ask, [], 'post', None)['breaks'] if b['rule'] == 'out'],
      'a closing ask was refused as a rhetorical question')
check([b for b in rooklib.brand_check(rhet, [], 'post', None)['breaks'] if b['rule'] == 'out'],
      'a rhetorical question at the end passed the gate')

# ---- every problem is shown, and the count equals the rows
many = ('راكزا هي أفضل منصة #تدريب في مصر، اسعارنا 100 جنيه، شوف اللينك https://x.com/a، '
        'ومش ده اللي كلنا بنعمله؟') 
g = rooklib.gate_report(None, 'instagram', 'post', many)
gate = [r for r in g['rows'] if r.get('source') == 'brand gate' and r['verdict'] == 'outside']
check(len(gate) >= 5, 'the sample did not produce enough problems to test the slice: %r' % (gate,))
d = rooklib.check_draft('a1', many, '٠٢', None, 'instagram', 'post')
check(len([x for x in d['rows'] if x['verdict'] == 'fail']) == d['failed'],
      'the count of failures does not equal the rows: %r vs %r' % (d['failed'], len([x for x in d['rows'] if x['verdict'] == 'fail'])))

# ---- every rule the gate enforces is written in the brief
sp = rooklib.content_spec('٠٢', None, 'instagram', None, 'eg_ar', 'post')
text = sp.get('text') or ''
for marker in ('Arabic-Indic', 'one connected word', 'word for word', 'no link',
               'no sentence longer than', 'at most', 'rhetorical question', 'no hashtags',
               'none of these words', 'the rules the gate will check'):
    check(marker.lower() in text.lower(), 'the brief never states %r, which the gate enforces' % marker)
check('20 words' in text, 'the brief does not state the sentence cap the gate enforces')
shutil.rmtree(data, ignore_errors=True)

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the brief states what the gate checks, one cap, and the closing question rule in both')
