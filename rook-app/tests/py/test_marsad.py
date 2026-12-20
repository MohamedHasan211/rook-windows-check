# -*- coding: utf-8 -*-
"""Rook's own Marsad: the market is read, and every judgement carries its source and the day it was
read. A judgement with no source is refused, not softened; nothing read means nothing claimed, said
in those words rather than shown as a quiet market; and a feed whose robots.txt says no is not
fetched, while the outlets that do answer still run."""
import importlib
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = tempfile.mkdtemp(prefix='rook-marsad-')
os.environ['ROOK_DATA'] = DATA
os.environ.pop('ROOK_MARSAD_FEEDS', None)
sys.path.insert(0, os.path.join(ROOT, 'core'))
marsad = importlib.import_module('marsad')

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


def feed(items, outlet_note=''):
    rows = []
    for title, link, desc, day in items:
        rows.append('<item><title>%s</title><link>%s</link><description>%s</description>'
                    '<pubDate>%s</pubDate></item>' % (title, link, desc, day))
    return ('<?xml version="1.0"?><rss><channel><title>%s</title>%s</channel></rss>'
            % (outlet_note, ''.join(rows)))


A = feed([
    ('Short video is eating the feed', 'https://a.example/1',
     'Brands put short video first, and the numbers show it.', 'Fri, 18 Dec 2026 09:00:00 +0000'),
    ('Why short video beats the carousel', 'https://a.example/2',
     'A test of short video against the carousel over one month.', 'Thu, 17 Dec 2026 09:00:00 +0000'),
    ('A quiet week for brand campaigns', 'https://a.example/3',
     'Nothing much moved in brand campaigns this week.', 'Wed, 16 Dec 2026 09:00:00 +0000'),
], 'Outlet A')

B = feed([
    ('Short video, one year on', 'https://b.example/1',
     'Short video is still the format that carries reach.', 'Fri, 18 Dec 2026 11:00:00 +0000'),
    ('Agency margins under pressure', 'https://b.example/2',
     'Agency margins fell again, and the holding companies said why.', 'Wed, 16 Dec 2026 11:00:00 +0000'),
], 'Outlet B')

# the same topic, three times, from one outlet only: it is talked about, and it is not yet a piece
C = feed([
    ('Short video, again', 'https://c.example/1', 'Short video, and what it costs.', 'Fri, 18 Dec 2026 09:00:00 +0000'),
    ('Short video, still', 'https://c.example/2', 'Short video, and who is watching.', 'Thu, 17 Dec 2026 09:00:00 +0000'),
    ('Short video, once more', 'https://c.example/3', 'Short video, and the price of it.', 'Wed, 16 Dec 2026 09:00:00 +0000'),
], 'Outlet C')

ROBOTS_OK = (200, 'User-agent: *\nAllow: /\n')
ROBOTS_NO = (200, 'User-agent: *\nDisallow: /\n')


def getter_for(feeds):
    def getter(url):
        if url.endswith('/robots.txt'):
            host = url.split('/')[2]
            return feeds.get(host, (200, '')).get('robots', ROBOTS_OK) if isinstance(feeds.get(host), dict) else ROBOTS_OK
        for host, row in feeds.items():
            if url == row['url']:
                return row.get('code', 200), row['body']
        return 404, 'not here'
    return getter


# 1. nothing read: nothing claimed, and said in those words
empty = marsad.judgements(today='2026-12-19')
check(empty['ok'] is False, 'an empty store produced a judgement: %s' % json.dumps(empty)[:200])
check('Nothing has been read' in (empty.get('why') or ''),
      'the empty answer does not say that nothing was read: %r' % (empty.get('why') or ''))

# 2. a read stores what it read, with the outlet and the day it was read
feeds = {
    'a.example': {'url': 'https://a.example/feed', 'body': A},
    'b.example': {'url': 'https://b.example/feed', 'body': B},
}
got = marsad.read(getter=getter_for(feeds), today='2026-12-19',
                  feeds=[{'outlet': 'Outlet A', 'url': 'https://a.example/feed'},
                         {'outlet': 'Outlet B', 'url': 'https://b.example/feed'}])
check(got['stored'] == 5, 'the read stored %d items, not the 5 in the feeds' % got['stored'])
rows = marsad._rows()
check(all(r.get('read_on') == '2026-12-19' for r in rows),
      'a stored item has no read date: %s' % json.dumps(rows[0] if rows else {})[:200])
check(all(r.get('outlet') for r in rows), 'a stored item has no outlet')

again = marsad.read(getter=getter_for(feeds), today='2026-12-19',
                    feeds=[{'outlet': 'Outlet A', 'url': 'https://a.example/feed'},
                           {'outlet': 'Outlet B', 'url': 'https://b.example/feed'}])
check(again['stored'] == 0, 'a second read of the same feeds stored %d items again' % again['stored'])
check(again['seen'] == 5, 'the second read did not recognise the 5 items it had already read')

# 3. the numbers are counted, and a topic is worth a piece on its numbers, not on a feeling
j = marsad.judgements(today='2026-12-19')
check(j['ok'] is True, 'the judgements refused a store with two outlets in the window: %r' % (j.get('why') or ''))
short = [x for x in j['judgements'] if 'short video' in x['what']]
check(bool(short), 'the topic three items from two outlets mention was not judged: %s'
      % json.dumps([x['what'] for x in j['judgements']])[:400])
if short:
    n = short[0]['numbers']
    check(n['items'] == 3, 'short video was counted %r times, and it is in 3 items' % n['items'])
    check(n['outlets'] == 2, 'short video was counted in %r outlets, and it is in 2' % n['outlets'])
    check(len(short[0]['sources']) >= 2, 'the judgement carries fewer than two sources')
    check(all(s.get('url') and s.get('outlet') and s.get('read_on') for s in short[0]['sources']),
          'a source beside a judgement is missing its page, its outlet or the day it was read')
check(j['refused'] == 0, 'a judgement was refused with nothing wrong: %d' % j['refused'])

# 4. one outlet repeating a topic is talked about, and is not yet a piece
DATA2 = tempfile.mkdtemp(prefix='rook-marsad-c-')
marsad.STORE = os.path.join(DATA2, 'marsad.jsonl')
only_c = marsad.read(getter=getter_for({'c.example': {'url': 'https://c.example/feed', 'body': C}}),
                     today='2026-12-19', feeds=[{'outlet': 'Outlet C', 'url': 'https://c.example/feed'}])
check(only_c['stored'] == 3, 'the one-outlet read stored %d items' % only_c['stored'])
jc = marsad.judgements(today='2026-12-19')
said = [x['what'] for x in jc['judgements']]
check(any('not a piece yet' in s for s in said),
      'three items from one outlet were not called not-yet-a-piece: %s' % json.dumps(said)[:300])
check(not any(s.startswith('"short video": ') for s in said),
      'a topic from one outlet only was called worth a piece: %s' % json.dumps(said)[:300])

# 5. a judgement with no source is refused, and counted
DATA3 = tempfile.mkdtemp(prefix='rook-marsad-d-')
marsad.STORE = os.path.join(DATA3, 'marsad.jsonl')
rows = []
for i in range(4):
    rows.append({'id': 'mk-x%d' % i, 'outlet': 'Outlet A', 'title': 'Short video number %d' % i,
                 'url': '', 'summary': 'Short video, and what it carries.', 'read_on': '2026-12-19',
                 'day': '2026-12-18', 'published': '2026-12-18'})
marsad._append(rows)
jr = marsad.judgements(today='2026-12-19')
check(jr['ok'] is False, 'judgements with no page behind them were returned as judgements')
check(jr['refused'] > 0, 'the refusal was not counted')
check(all(x['sources'] for x in jr['judgements']),
      'a judgement with no source survived the refusal')
check('refused' in (jr.get('why') or ''), 'the answer does not say the judgements were refused: %r'
      % (jr.get('why') or ''))

# 6. robots.txt is asked first, and a feed that says no is not fetched
DATA4 = tempfile.mkdtemp(prefix='rook-marsad-e-')
marsad.STORE = os.path.join(DATA4, 'marsad.jsonl')
blocked = {
    'a.example': {'url': 'https://a.example/feed', 'body': A, 'robots': ROBOTS_NO},
    'b.example': {'url': 'https://b.example/feed', 'body': B},
}
got = marsad.read(getter=getter_for(blocked), today='2026-12-19',
                  feeds=[{'outlet': 'Outlet A', 'url': 'https://a.example/feed'},
                         {'outlet': 'Outlet B', 'url': 'https://b.example/feed'}])
a_row = [f for f in got['feeds'] if f['outlet'] == 'Outlet A'][0]
b_row = [f for f in got['feeds'] if f['outlet'] == 'Outlet B'][0]
check(a_row['ok'] is False, 'a feed whose robots.txt says no was read anyway')
check('robots' in (a_row['why'] or ''), 'the refused feed does not say robots.txt refused it: %r' % a_row['why'])
check(b_row['ok'] is True and got['stored'] == 2, 'the outlet that allows reading was not read')

# 7. a feed that answers an error is named, and the others still run; all failing is not a quiet market
DATA5 = tempfile.mkdtemp(prefix='rook-marsad-f-')
marsad.STORE = os.path.join(DATA5, 'marsad.jsonl')
bad = {'a.example': {'url': 'https://a.example/feed', 'body': 'gone', 'code': 500},
       'b.example': {'url': 'https://b.example/feed', 'body': B}}
got = marsad.read(getter=getter_for(bad), today='2026-12-19',
                  feeds=[{'outlet': 'Outlet A', 'url': 'https://a.example/feed'},
                         {'outlet': 'Outlet B', 'url': 'https://b.example/feed'}])
check(got['stored'] == 2, 'a dead feed stopped the live one: stored %d' % got['stored'])
check(any('500' in (f['why'] or '') for f in got['feeds']), 'the dead feed is not named with what it answered')
allbad = marsad.read(getter=getter_for({'a.example': {'url': 'https://a.example/feed', 'body': 'x', 'code': 500}}),
                     today='2026-12-19', feeds=[{'outlet': 'Outlet A', 'url': 'https://a.example/feed'}])
check(allbad['ok'] is False, 'a read where every outlet failed was reported as a success')
check('no outlet could be read' in (allbad.get('why') or ''), 'the failure does not say no outlet could be read')

# 8. the store is its own file, beside the record and never inside it
check(marsad._store_path().endswith('marsad.jsonl'), 'the store is not marsad.jsonl')
check(os.path.dirname(marsad._store_path()) == DATA5, 'the store is not inside the data folder')

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the market: read, counted, sourced; no source means no judgement; robots.txt is asked first; '
      'a dead outlet is named and the live ones still run')
