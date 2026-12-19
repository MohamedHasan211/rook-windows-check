# -*- coding: utf-8 -*-
"""Every police action the window calls is answered by the route, not refused by it.

The gate found the worst shape of this defect in a window: the monitoring card asked the core for
`seen` and `monitor`, the route answered only `state`, `dry-run` and `accept`, and the card printed the
core's own refusal string - "The brand police has no action called 'seen'." - as if it were the first
line about his brand. No alert could fire, and the button that says "Show me these now" was dead.

So this drives the route itself, action by action, and then reads the window's own source for every
police action it can call and checks each one is answered.
"""
import json, os, re, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-police-route-')
os.environ['ROOK_DATA'] = data
import rooklib  # noqa: E402
import reader  # noqa: E402
import brand_police  # noqa: E402

# The alert caps hold everything between 23:00 and 07:00, so a run of this test at night found the
# alert correctly held and called the route dead. The quiet hours are checked on their own in
# test_brand_police, with the hour passed in; this test is about the route answering, so its run is
# pinned to a daytime hour and the same assertions hold at any hour of the day.
brand_police._now = lambda: '2026-12-17 15:00'

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

def call(action, **payload):
    payload['action'] = action
    got = rooklib.dispatch('/api/police', payload)
    return got

# a kit and a chapter version, so the police has something to check against
rooklib.save_config({'brand_kit': ''})
reader.record('instagram', 'the posts list', 'https://instagram.com/his-account', posts=[
    {'url': 'https://instagram.com/p/one', 'text': 'Book a diagnosis today and get a training session.',
     'image': 'https://cdn.example/one.jpg', 'at': '2026-12-16 10:00'}])

ACTIONS = ['state', 'dry-run', 'seen', 'monitor', 'deliver', 'cadence', 'set-cadence',
           'missed', 'told-missed', 'accept']
for action in ACTIONS:
    got = call(action)
    why = str((got or {}).get('why') or '')
    check('no action called' not in why,
          'the route refused %r: %s' % (action, why))
    check(got is not None and ('ok' in got), 'the route answered %r with nothing usable: %r'
          % (action, got))

# ---- the ones the card needs to draw itself
seen = call('seen')
check(seen.get('ok') is True and (seen.get('lines') or []), 'seen answers with no lines')
check(all((l.get('source') or '').strip() for l in seen['lines']),
      'a line from seen carries no source')
check('cadence' in seen and 'missed' in seen, 'seen does not carry the publishing days')

run = call('monitor')
check(run.get('ok') is True, 'monitor is refused: %r' % (run.get('why'),))
check('alerts' in run and 'held' in run, 'monitor answers without what it made and what it held')

cad = call('set-cadence', days=['mon', 'thu'])
check(cad.get('ok') is True and cad['cadence']['days'] == ['mon', 'thu'],
      'the publishing days cannot be set through the route: %r' % (cad,))
check(call('cadence')['days'] == ['mon', 'thu'], 'the days set through the route do not read back')
check('missed' in call('missed'), 'the missed days cannot be read through the route')

# ---- accepting a rule through the route is what lets it alert, and delivering marks it told
acc = call('accept', rule='POS-7', yes=True)
check(acc.get('ok') is True and 'POS-7' in (acc.get('accepted') or []),
      'a rule cannot be accepted through the route: %r' % (acc,))
made = call('monitor')
check(made.get('count', 0) >= 1, 'an accepted rule through the route made no alert: %r' % (made,))
ids = [a['id'] for a in made.get('alerts') or []]
told = call('deliver', ids=ids)
check(told.get('told') == len(ids), 'the alert was not marked told through the route: %r' % (told,))
check(call('monitor').get('count') == 0, 'a told alert came back on the next run')

# ---- every police action the window can call is one the route answers
APP = open(os.path.join(ROOT, 'ui', 'app.js'), encoding='utf-8').read()
called = set(re.findall(r"route\('police',\s*\{\s*action:\s*'([a-z-]+)'", APP))
called |= set(re.findall(r"police\('([a-z-]+)'", open(os.path.join(ROOT, 'monitor.js'),
                                                      encoding='utf-8').read()))
check(called, 'no police action was found in the window at all')
missing = sorted(a for a in called if a not in ACTIONS)
check(not missing, 'the window calls police actions the route does not answer: %r' % (missing,))

# ---- and no card can print the core's refusal as its own text
refusals = []
for action in sorted(called | set(ACTIONS)):
    got = call(action)
    why = str((got or {}).get('why') or '')
    if 'no action called' in why:
        refusals.append(action)
check(not refusals, 'a card would print the core refusal for: %r' % (refusals,))

if fails:
    print('\n'.join(fails[:20]))
    print('%d of the police route checks failed' % len(fails))
    sys.exit(1)
print('every police action the window calls is answered by the route - seen, monitor, deliver, '
      'cadence, set-cadence, missed, told-missed, accept, dry-run and state - and a card can no longer '
      'print the core\'s own refusal string as its first line')
