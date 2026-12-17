# -*- coding: utf-8 -*-
"""The prompt is a specification: every slot is decided here, the reader is named, the cap is the
one for the shape, and the hook says why it is that one."""
import os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-spec-')
os.environ['ROOK_DATA'] = data
import rooklib  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

r = rooklib.content_spec('٠٢', None, 'instagram', None, 'eg_ar')
check(r.get('ok') is True, 'the specification did not build: %r' % (r.get('why'),))
text = r.get('text') or ''
for slot in ('1. THE GOAL', '2. THE READER', '3. THE HOOK', '4. THE SHAPE AND THE CAP',
             '5. THE STRUCTURE', '6. THE RULES THE GATE WILL CHECK', '7. HOW TO WORK'):
    check(slot in text, 'the specification is missing slot %r' % slot)
check('«' in text and '»' in text, 'the reader is not named in his own words')
check(r.get('hook') in rooklib.HOOKS, 'the hook type is not one of the named ones: %r' % (r.get('hook'),))
check('no logged piece has recorded its hook' in text, 'the hook reason does not say where it comes from')

photo = rooklib.content_spec('٠٢', None, 'instagram', None, 'eg_ar')
reel = rooklib.content_spec('٠٢', None, 'instagram', 'reel', 'eg_ar')
check(reel['cap'] < photo['cap'], 'the reel cap (%r) is not shorter than the photo cap (%r)'
      % (reel['cap'], photo['cap']))
check(('the cap for %s' % reel['cap_what']) in (reel.get('text') or ''), 'the reel does not name which cap applied')

# once a piece records its hook, the next prompt says so and picks a different type
rooklib.log_event(kind='piece', pid='h1', pillar='٠٢', topic='', platform='instagram',
                  published=True, hook='question', ts='2026-12-10 10:00')
rooklib.log_event(kind='piece', pid='h2', pillar='٠٢', topic='', platform='instagram',
                  published=True, hook='question', ts='2026-12-11 10:00')
r2 = rooklib.content_spec('٠٢', None, 'instagram', None, 'eg_ar')
check('the last two pieces opened with question and question' in (r2.get('text') or ''),
      'the prompt does not say what the last two pieces opened with')
check(r2.get('hook') != 'question', 'the hook type repeated although the last two used it')

# the month steers the day (a record that is past launch, so there is a piece to decide)
rooklib.dispatch('/api/reading', {'strangers': '3', 'repeats': '2', 'date': '2026-12-15'})
pillars = rooklib.pillars_data().get('pillars') or []
tid = (pillars[3].get('topics') or [])[0]['id']
rooklib.dispatch('/api/month', {'topics': [{'id': tid, 'title': 'x'}]})
a = rooklib.decide()
check(a.get('topic') == tid, 'the month topic did not become the day\u2019s topic: %r' % (a.get('topic'),))
check(a.get('topic_from') == 'month', 'the day does not say the topic came from the month')
check(a.get('pillar') == pillars[3]['id'], 'the pillar did not follow the month topic: %r' % (a.get('pillar'),))
# a piece written the way the specification says must pass the gate
rooklib.log_event(kind='piece_reading', pid='g1', platform='instagram', reach=1300,
                  source='https://www.instagram.com/p/g1/', date='2026-12-12')
sp = rooklib.content_spec('٠٢', None, 'instagram', None, 'eg_ar')
check('(The programme comes from your work)' in (sp.get('text') or ''),
      'the topic carries no English rendering in the specification')
check('Arabic-Indic' in (sp.get('text') or ''), 'the specification does not say how the number is written in the copy')
spec_shaped = ('بتكتب هدفك قبل التمرين ولا بعده؟ الرقم اللي وقف قدامي كان ١٣٠٠ على ٢٠٢٦-١٢-٠٦. '
               'تقدر تجربها النهاردة وتقولي عملت إيه؟')
c = rooklib.brand_check(spec_shaped, [], 'post', None)
check(c.get('breaks') == [], 'a piece written the way the specification says broke the gate: %r'
      % ([(b['rule'], b['line']) for b in c.get('breaks') or []],))

# one cap, from the shape
reel = rooklib.brand_check('كلمة ' * 93, [], 'reel', None)
caps = [b for b in reel.get('breaks') or [] if b['rule'] == 'cap']
check(caps and '60' in caps[0]['line'], 'the gate did not use the reel cap of 60: %r' % (caps,))

# the gate shows one finding per problem
gg = rooklib.gate_report(None, 'instagram', None, 'كلام #هاشتاج')
hits = [r for r in gg['rows'] if 'hashtag' in (r['check'] + r['found']).lower()]
check(len(hits) == 1, 'one hashtag was reported %d times: %r' % (len(hits), hits))

# the month picks the pillar, so the reason says that instead of claiming a gap
rooklib.dispatch('/api/month', {'topics': [{'id': tid, 'title': 'x'}]})
a2 = rooklib.decide()
check('The month you set picked this topic' in (a2.get('why') or ''),
      'the reason still claims a mix gap when the month picked the pillar: %r' % (a2.get('why'),))
check('furthest below its planned share' not in (a2.get('why') or ''),
      'the reason claims a gap the pillar does not have: %r' % (a2.get('why'),))
bs = rooklib.brief_set(4, 'instagram', 'eg_ar')
check(not any('+' in (b.get('reason') or '') and 'below' in (b.get('reason') or '')
              for b in bs.get('briefs') or []),
      'a piece card says a positive gap is below the plan: %r' % ([b.get('reason') for b in bs.get('briefs') or []],))
# ---- a spec field that holds a number with its source goes through the shelf's check without raising,
# and the number it searches the page for is the number he wrote. Two functions shared one name - one
# returning the numbers as written, one returning integers - so the field check got integers and threw
# on the first field that carried one: a field he fills in, on a path that shipped.
check(rooklib._numbers_in('1,300') == [1300], 'a thousands separator was not read as one number')
check(rooklib._numbers_in('1.5') == [1.5], 'a decimal was split into two numbers')
check(rooklib._numbers_in('\u0661\u0662\u0663\u0664') == [1234],
      'an Arabic-Indic number was not read as a number')
_specs = [{'id': 't1', 'name': 'Test platform',
           'fields': {'price': {'label': 'The price', 'value': '1,300',
                                'source': 'https://example.test/p'}}}]
_old_specs, _old_fetch = rooklib.platform_specs, rooklib._fetch
rooklib.platform_specs = lambda: _specs
rooklib._fetch = lambda url: {'ok': True, 'status': 200, 'bytes': 22, 'sha': 'abc',
                              'text': 'the price is 1,300 today'}
try:
    got = rooklib.check_spec('t1')
finally:
    rooklib.platform_specs, rooklib._fetch = _old_specs, _old_fetch
check(got.get('ok') is True, 'the shelf check refused a platform it was handed: %r' % (got.get('why'),))
row = (got.get('fields') or [{}])[0]
check(str(row.get('verdict') or '').startswith('the page still carries'),
      'a page that still carries the number was not reported as carrying it: %r' % (row.get('verdict'),))
check('1,300' in (row.get('verdict') or ''),
      'the shelf check did not name the number it found: %r' % (row.get('verdict'),))

shutil.rmtree(data, ignore_errors=True)

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the specification names its reader, its cap and its hook, and the month steers the day')
