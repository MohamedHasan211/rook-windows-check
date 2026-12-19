# -*- coding: utf-8 -*-
"""The reader's contract, one test per line, plus the three things that keep it honest: the
allowlist, the gap, and an indicator that cannot exist without a written rule and a source."""
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
os.environ['ROOK_DATA'] = tempfile.mkdtemp(prefix='rook-reader-')
import reader  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


# ---- the contract itself: twelve lines, each with a part, and each part present
check(len(reader.CONTRACT) == 12, 'the contract has %d lines, not 12' % len(reader.CONTRACT))
parts = {c['part'] for c in reader.CONTRACT}
for p in ('rule', 'reject', 'output', 'check'):
    check(p in parts, 'the contract has no %s line' % p)
check([c['n'] for c in reader.CONTRACT] == list(range(1, 13)), 'the contract lines are not numbered 1 to 12')

# 1 and 12: what it produces, and that a decision carries its reading
r = reader.record('instagram', 'the analytics overview', 'https://example.test/insights',
                  numbers=[{'name': 'reach', 'value': 1200}])
check(r['ok'] and r['read']['url'], 'a read was not recorded with its page')
check(r['read']['at'], 'a read was recorded with no time')

# 2 and 3: the numbers carry the page and the time
check(r['read']['numbers'][0]['name'] == 'reach', 'the number was not kept with the read')
check(reader.record('instagram', 'a page', '')['ok'] is False,
      'a read with no page was recorded')

# 4: a screen it does not know is a gap, said in those words, and counted
g = reader.record('tiktok', 'an unknown view', 'https://example.test/x',
                  gaps=[{'said': reader.UNKNOWN_SCREEN, 'what': 'the layout changed'}])
check(g['ok'], 'a gap read was refused')
st = reader.status()
check(st['gaps'] >= 1, 'the gap was not counted')
check(any(reader.UNKNOWN_SCREEN in line for line in st['gap_lines']),
      'the gap line is not the sentence the contract names')

# 5: a challenge stops the read and is written down
c = reader.record('tiktok', 'the analytics page', 'https://example.test/y',
                  stopped={'saw': 'a captcha'})
check(any('stopped: a captcha' in (x['said'] or '') for x in reader.load()['gaps']),
      'a stopped read was not written down')

# 6: one read per platform per hour
again = reader.can_read('instagram')
check(again['ok'] is False, 'a second read inside the hour was allowed')
check('one read per platform per hour' in again['why'].lower() or 'One read per platform per hour' in again['why'],
      'the refusal does not say the rule: %r' % again['why'])
check(reader.can_read('linkedin')['ok'] is True, 'a platform never read was refused')

# ---- what the Setup screen says about reading comes from this list, not from a flag written by hand
import rooklib  # noqa: E402
rows = {r['id']: r for r in rooklib.reality_state()['rows']}
readable = set(reader.platforms())
check(all(rows[p]['can_read'] is True for p in readable if p in rows),
      'a platform the reader has screens for is marked as unreadable on the Setup screen')
check(all(rows[p]['can_read'] is False for p in rows if p not in readable),
      'a platform with no screens is marked as readable')

# 7: the allowlist refuses every write before it reaches the page
for act in ('post', 'publish this', 'send a message', 'change settings', 'delete', 'upload a video',
            'click the like button', 'save'):
    check(bool(reader.refuse(act)), 'the allowlist allowed %r' % act)
for act in ('open', 'goto', 'scroll', 'read', 'wait', 'back'):
    check(reader.refuse(act) == '', 'the allowlist refused navigation %r' % act)
check(bool(reader.refuse('')), 'an empty action was allowed')

# 8: no password of its own. The contract says so, and the card says so where he reads it.
check(any('password' in x.lower() for x in st['does_not']), 'the card does not say it holds no password')

# 9: nothing forecast. The card says so, and there is no function here that estimates.
check(any('forecast' in x.lower() for x in st['does_not']), 'the card does not refuse forecasts')
check(not any(n for n in dir(reader) if 'forecast' in n or 'predict' in n),
      'the reader module carries something that forecasts')

# 10: every uploaded post with its numbers, and a post with none is a gap, never another post's numbers
posts = [
    {'id': 'p1', 'numbers': {'reach': 1000, 'engagement': 50, 'saves': 10, 'shares': 4, 'comments': 6}},
    {'id': 'p2', 'numbers': {'reach': 2000, 'engagement': 100, 'saves': 20, 'shares': 8, 'comments': 12}},
    {'id': 'p3', 'numbers': {}},
]
# 11: an indicator needs a written rule with its source and must say what the ratio is over
nope = reader.indicator('engagement rate', posts, rule='', source='')
check(nope['shown'] is False, 'an indicator with no rule and no source was shown')
nope2 = reader.indicator('engagement rate', posts, rule='engagement divided by reach', source='')
check(nope2['shown'] is False, 'an indicator with no source was shown')
noover = reader.indicator('engagement rate', posts, rule='engagement divided by reach',
                          source='MFM ch 238, read 2026-12-17')
check(noover['shown'] is False, 'an indicator with no ratio named was shown')
good = reader.indicator('engagement rate', posts, rule='engagement divided by reach',
                        source='MFM ch 238, read 2026-12-17', over=('engagement', 'reach'))
check(good['shown'] is True, 'a fully sourced indicator was not shown: %r' % (good.get('why'),))
check(good['posts_covered'] == 2, 'the indicator covers %d posts, not the 2 that carried the numbers'
      % good['posts_covered'])
check(good['over'] == 'engagement, reach', 'the indicator does not say what the ratio is over')

# 12: a decision carries the reading and how many posts it covers, and none is shown without one
bare = reader.decision('Which type works?', 'reel')
check(bare['shown'] is False, 'a decision with no reading was shown')
d = reader.decision('Which type works?', 'reel', reading=good, posts_covered=good['posts_covered'])
check(d['shown'] is True, 'a decision with a reading was refused')
check('2 posts' in d['line'], 'the decision does not say how many posts it covers: %r' % d['line'])
check(good['name'] in d['line'], 'the decision does not name the reading it rests on')
one = reader.decision('Which hook?', 'the problem first', reading=good, posts_covered=1)
check('1 post.' in one['line'], 'a reading over one post does not say one: %r' % one['line'])

# the card: the last read per platform with its time, and the gaps as a count
st = reader.status()
check(any(p['platform'] == 'instagram' and p['last_read'] for p in st['platforms']),
      'the card does not carry the last read per platform with its time')
check(st['gaps'] >= 2, 'the card does not count the gaps')
check(len(st['contract']) == 12, 'the card does not carry the contract')


# ---- the page reader: what it can read, and what it refuses to guess
ok = reader.read_page('instagram', 'the analytics overview', 'https://example.test/a',
                      'Accounts reached 12,400 Impressions 30k Profile visits 890')
check(ok['ok'] is True, 'a known page with numbers was not read: %r' % (ok,))
names = [n['name'] for n in ok['numbers']]
check('accounts reached' in names and ok['numbers'][names.index('accounts reached')]['value'] == 12400,
      'the reach was not read from the page')
check('reach' not in names, 'one number was reported twice under two names: %r' % (names,))
check('impressions' in names and ok['numbers'][names.index('impressions')]['value'] == 30000,
      'the k suffix was not read as thousands')

chal = reader.read_page('instagram', 'the analytics overview', 'https://example.test/b',
                        'Please complete the captcha to continue')
check(chal['ok'] is False and chal['stopped'] is True, 'a challenge did not stop the read')
check('captcha' in (chal.get('saw') or ''), 'the stop does not record what it saw')
check(any('stopped:' in g['said'] for g in chal['gaps']), 'a stopped read did not leave a gap line')

unk = reader.read_page('instagram', 'a page nobody taught it', 'https://example.test/c', 'Reach 100')
check(unk['ok'] is False and any(reader.UNKNOWN_SCREEN in g['said'] for g in unk['gaps']),
      'an unknown screen was guessed at instead of recorded as a gap')

empty = reader.read_page('instagram', 'the analytics overview', 'https://example.test/d', '')
check(empty['ok'] is False and any(reader.UNKNOWN_SCREEN in g['said'] for g in empty['gaps']),
      'an empty page was not recorded as a gap')

known = reader.read_page('tiktok', 'the posts list', 'https://example.test/e',
                         'Views 1,000 Likes 40 Comments 5 Shares 2')
check(known['ok'] is True and len(known['numbers']) >= 3, 'a taught tiktok view was not read')


# ---- which platform and which view, from the page itself
check(reader.platform_of('https://www.tiktok.com/@me/analytics') == 'tiktok',
      'the platform was not taken from the host')
check(reader.platform_of('https://www.instagram.com/insights/') == 'instagram', 'an instagram host was missed')
check(reader.platform_of('https://example.test/x') == '', 'a host it does not know was given a platform')
check(reader.view_of('https://www.instagram.com/insights/') == 'the analytics overview',
      'the view was not taken from the path')
check(reader.view_of('https://www.instagram.com/p/abc123/') == 'a post', 'a post path was not read as a post')
check(reader.view_of('https://www.tiktok.com/@me') == 'the profile', 'a profile path was not read as a profile')

mis = reader.check_target('instagram', 'https://www.tiktok.com/@me/analytics')
check(mis['ok'] is False and mis['platform'] == 'tiktok', 'a pick that does not match the page was allowed')
check('nothing was filed under the wrong account' in mis['why'].lower() or
      'Nothing was filed under the wrong account' in mis['why'],
      'the mismatch does not say nothing was filed: %r' % mis['why'])
match = reader.check_target('tiktok', 'https://www.tiktok.com/@me/analytics')
check(match['ok'] is True and match['platform'] == 'tiktok', 'a matching pick was refused')
check('from the page itself' in match['says'], 'the sentence does not say where the platform came from')
unknown = reader.check_target('', 'https://example.test/whatever')
check(unknown['ok'] is False and 'not on a platform Rook reads' in unknown['why'],
      'a page on no known platform was read')

# the stop line is the sentence the page showed, and the same stop is not counted twice
stop = reader.read_page('instagram', 'the analytics overview', 'https://example.test/z',
                        'Something went wrong. We suspect automated behavior on this account. Try later.')
check(stop['stopped'] is True, 'the warning did not stop the read')
check('We suspect automated behavior' in stop['saw'], 'the stop does not carry the sentence: %r' % stop['saw'])
check(stop['saw'].endswith('.'), 'the stop carries a fragment rather than a sentence: %r' % stop['saw'])
os.environ['ROOK_DATA'] = tempfile.mkdtemp(prefix='rook-reader-dedupe-')
import importlib
importlib.reload(reader)
reader.record('instagram', 'the analytics overview', 'https://example.test/z',
              stopped={'saw': 'We suspect automated behavior on this account.'})
reader.record('instagram', 'the analytics overview', 'https://example.test/z',
              stopped={'saw': 'We suspect automated behavior on this account.'})
gaps = reader.load()['gaps']
check(len([g for g in gaps if 'We suspect' in (g.get('said') or '')]) == 1,
      'the same stop was recorded more than once: %d' % len([g for g in gaps if 'We suspect' in (g.get('said') or '')]))


# ---- when it goes in: varied, inside the hour ceiling, and never shown
os.environ['ROOK_DATA'] = tempfile.mkdtemp(prefix='rook-reader-due-')
importlib.reload(reader)
first = reader.due('instagram')
check(first['due'] is True, 'a platform never read was not due')
reader.record('instagram', 'the analytics overview', 'https://www.instagram.com/insights/')
inside = reader.due('instagram')
check(inside['due'] is False, 'a read was due inside the hour')
check('interval' in inside['reason'], 'the refusal does not say it is inside the varied interval: %r' % inside['reason'])
a = reader._vary('instagram', '2026-12-17T00:00:00')
b = reader._vary('tiktok', '2026-12-17T00:00:00')
c = reader._vary('instagram', '2026-12-18T00:00:00')
check(a >= reader.READ_FLOOR_MIN, 'an interval fell under the one hour floor: %d' % a)
check(a != b, 'two platforms got the same interval, which is a pattern: %d and %d' % (a, b))
check(a != c, 'the same platform got the same interval on another day, which is a pattern: %d and %d' % (a, c))
st2 = reader.status()
check('next' not in st2 and 'next_read' not in st2 and 'due_at' not in st2,
      'the status carries a next read time, which he asked not to see')
check(not any('next' in k.lower() for k in st2.keys()), 'a key on the card names a next time: %r' % list(st2.keys()))
check(reader.platforms_seen() == ['instagram'], 'the platforms it has read are not listed for the monitor')

# ---- the picker and the recognition are the same list: nothing is claimed that cannot be read
can = reader.platforms()
check(bool(can), 'the reader claims no platform at all')
check(can == sorted(reader.SCREENS), 'the list it offers is not the list of screens it was taught')
for host, plat in sorted(reader.HOSTS.items()):
    check(plat in can, 'the reader recognises %s as %r but has no screens for it, so the picker cannot '
                       'offer it and the claim is a promise it cannot keep' % (host, plat))
for plat in can:
    views = reader.SCREENS.get(plat) or {}
    check(bool(views), '%r is offered but has no view it can read' % plat)
    for view, labels in views.items():
        check(bool(labels), '%r on %r was taught no labels, so every read of it is a gap' % (view, plat))
st3 = reader.status()
check(st3.get('pickable') == can, 'the card does not carry the list the picker draws: %r' % (st3.get('pickable'),))
check(reader.check_target('', 'https://www.pinterest.com/whatever')['ok'] is False,
      'a page on a platform it cannot read was accepted')
app_js = open(os.path.join(ROOT, 'ui', 'app.js'), encoding='utf-8').read()
check("const plats = (r.pickable || [])" in app_js,
      'the picker does not draw the reader\'s own list, so a platform could be offered with no screens')
check("['instagram', 'tiktok', 'facebook', 'youtube', 'linkedin', 'x']" not in app_js,
      'the picker still holds a list typed into the screen instead of the reader\'s list')

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the reader: 12 contract lines, the allowlist refuses every write, a gap is a counted state, '
      'one read per platform per hour, and no indicator or decision without a written rule, a source '
      'and the number of posts it covers')
