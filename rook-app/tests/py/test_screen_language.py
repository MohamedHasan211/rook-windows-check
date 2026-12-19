# -*- coding: utf-8 -*-
"""What the screens print is English: his first point, checked on the payload and not on the source.

He reported it on his own machine: the Today screen carried a section line with an Arabic label in
it. The chrome files hold no Arabic, so it came from the engine, and the guard that was meant to
stop that read files and the strings under a list of keys - the label sits in a tuple under no key,
labelled content because the file is content, so it passed nine screens and every test.

This calls the real core the way the window calls it, with a scratch data folder, over every route a
screen reads, and walks the answer with tools/screen_language.py. Arabic anywhere the payload does
not earn it fails, and the failure names the path and the text. It also puts one Arabic label back
into the section list in memory and proves the same check catches it, so the suite shows the guard
biting rather than describing it.
"""
import json
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['ROOK_DATA'] = tempfile.mkdtemp(prefix='rook-screen-')
sys.path.insert(0, os.path.join(ROOT, 'core'))
sys.path.insert(0, os.path.join(ROOT, 'core', 'burhan-engine'))
sys.path.insert(0, os.path.join(ROOT, 'tools'))

import rook_core  # noqa: E402
import rooklib  # noqa: E402
import screen_language  # noqa: E402

ARABIC = re.compile('[\u0600-\u06ff]')
fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


# ---- the routes a screen reads, through the same dispatcher the window uses
ROUTES = ('today', 'state', 'judge', 'phrases', 'bank', 'growth', 'week', 'shelf', 'platform',
          'reply-block', 'month', 'boxes', 'accent', 'gate')

known = []
seen_defects = []
seen_content = []
for name in ROUTES:
    try:
        payload = rook_core.HANDLERS['api']({'route': name, 'body': {}})
    except Exception as e:  # noqa: BLE001
        check(False, 'the route %r did not answer, so nothing is proven about its screen: %s: %s'
              % (name, type(e).__name__, e))
        continue
    got = screen_language.found(payload, name)
    seen_content.extend(got['content'])
    seen_defects.extend(got['defect'])
    known.extend([dict(g, route=name) for g in got['known']])

for d in seen_defects[:12]:
    check(False, 'a screen prints Arabic from the engine: %s = %r. %s'
          % (d['path'], d['text'][:60], d['why']))
check(not seen_defects, '%d Arabic strings reach the screens from the engine' % len(seen_defects))

# the routes above have to be carrying real answers, or this proves nothing: the walk has to reach
# his own Arabic (his pillars, his brand, the words bank) and still find nothing that is chrome
check(len(seen_content) > 0,
      'the walk found none of his own Arabic in any payload, so it is not reading the engine and an '
      'empty result would prove nothing')

# ---- the section line he saw, named here so it cannot come back quietly
for key, name in rooklib.organs_state()['map'].items():
    check(not ARABIC.search(name['name']),
          'the section label for %r is Arabic: %r' % (key, name['name']))
    check(bool(name['name'].strip()), 'the section label for %r is empty' % key)
    check(not ARABIC.search(name['state']), 'the section state for %r is Arabic: %r' % (key, name['state']))
    check(not ARABIC.search(name['note']), 'the section note for %r is Arabic: %r' % (key, name['note']))

# ---- and the guard bites: one Arabic label put back in the section list is caught
kept = rooklib.ORGANS
try:
    rooklib.ORGANS = [('hand', '\u0627\u0644\u0625\u064a\u062f', 'half built', 'the piece and the prompt')]
    proof = rooklib.organs_state()
finally:
    rooklib.ORGANS = kept
bitten = screen_language.found(proof)
caught = [d['path'] for d in bitten['defect']]
check('map.hand.name' in caught,
      'the guard did not catch an Arabic section label put back into the engine: %r' % (bitten,))
check(not ARABIC.search(rooklib.organs_state()['map']['hand']['name']),
      'the section list was left changed by the proof')

if known:
    rows = {}
    for k in known:
        rows.setdefault(screen_language.normalise(k['path'].split(' ', 1)[-1]), k)
    print('%d Arabic strings are still on a screen and are named, not hidden (%d places):'
          % (len(known), len(rows)))
    for path, k in sorted(rows.items()):
        print('  - %s = %r' % (path, k['text'][:50]))

if fails:
    print('\n'.join(fails[:20]))
    sys.exit(1)
print('the screens are English: %d routes walked, no Arabic outside his own content, and an Arabic '
      'label put back in the engine is caught' % len(ROUTES))
