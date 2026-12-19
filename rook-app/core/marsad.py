# -*- coding: utf-8 -*-
"""Rook's Marsad: the market, read.

Rakza's Marsad reads knowledge and feeds a diagnosis. This one is Rook's own, and it reads the market,
because Rook is the part that decides what to write about. Three questions, and nothing else:

  * who competes  - which outlets in his field are publishing, with how much, each one a link;
  * what is being discussed - the words that keep turning up across those outlets;
  * whether a topic is worth a piece - the numbers behind that, stated, never felt.

Every judgement carries the outlet, the page and the day it was read. A judgement with no source is
refused, not softened: it is dropped and counted, and the count is said. When nothing has been read,
the answer is that nothing has been read - not an empty list that reads like a quiet market.

What it will not do:
  * invent a number. Every count here is a count of rows in its own store;
  * read a page a site's robots.txt says not to read. The check happens before the request, and it is
    the same check the material store uses;
  * touch his record. Its store is its own file, marsad.jsonl, beside the record and never inside it;
  * reach the network from a screen. The read is the worker's job, once a day, with the window closed.
"""
import email.utils
import hashlib
import json
import os
import re
import time
import urllib.request
import xml.etree.ElementTree as ET

import sources as sources_store

DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), 'Rook')
STORE = os.path.join(DATA_DIR, 'marsad.jsonl')
AGENT = 'Rook/2.6 (+local; reads public feeds)'

# The outlets, one feed each, all public and all allowing a reader. A feed that stops answering is
# named in the read's own record and the others still run: one dead source does not silence the rest.
FEEDS = [
    {'outlet': 'Marketing Dive', 'url': 'https://www.marketingdive.com/feeds/news/'},
    {'outlet': 'Adweek', 'url': 'https://www.adweek.com/feed/'},
    {'outlet': 'Brandingmag', 'url': 'https://www.brandingmag.com/feed/'},
    {'outlet': 'American Marketing Association', 'url': 'https://www.ama.org/feed/'},
]

WINDOW_DAYS = 14
WORTH_ITEMS = 3      # items that mention a topic
WORTH_OUTLETS = 2    # different outlets that mention it
MAX_PER_FEED = 40

STOP = set('''a an the and or but if then than that this these those of in on at by for from with to
into over under is are was were be been being do does did done has have had having it its he she
they them his her their our your my me we you i us not no all any each every other some such only
own same so as up out off again more most less least very can will would should could may might
must shall about across after before between during through what which who whom whose when where
why how there here one two three new says said say get gets got make makes made use uses used
way ways thing things need needs want wants like just now also into out more than about after
brand brands marketing market markets content media social post posts piece pieces work works
week weeks month months year years day days first last next best top big small own'''.split())


# ------------------------------------------------------------------ the store

def _store_path():
    return STORE


def _rows():
    rows = []
    try:
        with open(_store_path(), encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
    except FileNotFoundError:
        return []
    return rows


def _append(rows):
    if not rows:
        return 0
    os.makedirs(os.path.dirname(_store_path()) or '.', exist_ok=True)
    with open(_store_path(), 'a', encoding='utf-8') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    return len(rows)


def _id(outlet, url, title):
    raw = '%s|%s|%s' % (outlet, url, title)
    return 'mk-' + hashlib.sha256(raw.encode('utf-8')).hexdigest()[:12]


# ------------------------------------------------------------------ reading

def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={'User-Agent': AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.getcode(), r.read().decode('utf-8', 'replace')


def _clean(text):
    text = re.sub(r'(?is)<(script|style)[^>]*>.*?</\1>', ' ', str(text or ''))
    text = re.sub(r'(?s)<[^>]+>', ' ', text)
    text = re.sub(r'&nbsp;', ' ', text)
    text = re.sub(r'&amp;', '&', text)
    text = re.sub(r'&#8217;|&rsquo;', "'", text)
    text = re.sub(r'&#8220;|&#8221;|&ldquo;|&rdquo;', '"', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def _local(tag):
    return str(tag or '').split('}')[-1].lower()


def _date(text):
    """The feed's own date, as YYYY-MM-DD, or nothing. Nothing is a value: the row then carries the
    day it was read, and says which of the two it is."""
    text = str(text or '').strip()
    if not text:
        return ''
    try:
        dt = email.utils.parsedate_to_datetime(text)
        if dt:
            return dt.strftime('%Y-%m-%d')
    except (TypeError, ValueError, IndexError):
        pass
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', text)
    return m.group(0) if m else ''


def parse_feed(xml_text, outlet):
    """One feed into rows: the title, the page, the summary, the date the outlet gave it."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        return {'ok': False, 'why': 'the feed is not readable as XML (%s)' % e, 'items': []}
    items = []
    for node in root.iter():
        if _local(node.tag) not in ('item', 'entry'):
            continue
        title = ''
        link = ''
        summary = ''
        published = ''
        for child in list(node):
            tag = _local(child.tag)
            if tag == 'title' and not title:
                title = _clean(child.text)
            elif tag == 'link' and not link:
                link = (child.get('href') or _clean(child.text) or '').strip()
            elif tag in ('description', 'summary', 'content') and not summary:
                summary = _clean(child.text if child.text else ''.join(child.itertext()))
            elif tag in ('pubdate', 'published', 'updated', 'date') and not published:
                published = _date(child.text)
        if not title or not link:
            continue
        items.append({'outlet': outlet, 'title': title[:300], 'url': link,
                      'summary': summary[:600], 'published': published})
        if len(items) >= MAX_PER_FEED:
            break
    return {'ok': True, 'items': items, 'why': ''}


def configured_feeds():
    """The outlets above, unless something points the read elsewhere.

    ROOK_MARSAD_FEEDS holds a JSON list of {outlet, url}. It exists so the read can be proven against
    a page this machine serves (the suite does exactly that) and so a machine with no route to these
    four outlets is not stuck with a feature it cannot exercise. Unset means the list above."""
    raw = os.environ.get('ROOK_MARSAD_FEEDS') or ''
    if not raw.strip():
        return FEEDS
    try:
        rows = json.loads(raw)
    except ValueError:
        return FEEDS
    out = []
    for row in rows if isinstance(rows, list) else []:
        if isinstance(row, dict) and row.get('url'):
            out.append({'outlet': str(row.get('outlet') or row.get('url')), 'url': str(row['url'])})
    return out or FEEDS


def read(getter=None, feeds=None, today=None, timeout=20):
    """Read the outlets once. No browser, no window: this is the job that runs with the window closed.

    Every feed answers for itself: what was read, how many items, and why it failed when it did. A
    feed whose robots.txt says no is not fetched, and says so."""
    getter = getter or (lambda u: _get(u, timeout))
    feeds = feeds if feeds is not None else configured_feeds()
    day = today or time.strftime('%Y-%m-%d')
    seen = set((r.get('url') or '') for r in _rows())
    out = {'ok': True, 'day': day, 'feeds': [], 'stored': 0, 'seen': 0, 'why': ''}
    fresh = []
    for feed in feeds:
        outlet = feed.get('outlet') or ''
        url = feed.get('url') or ''
        row = {'outlet': outlet, 'url': url, 'ok': False, 'items': 0, 'why': ''}
        allowed = sources_store._robots_allows(url, getter)
        if not allowed.get('ok'):
            row['why'] = allowed.get('why') or 'robots.txt did not allow it'
            out['feeds'].append(row)
            continue
        try:
            code, body = getter(url)
        except Exception as e:  # noqa: BLE001
            row['why'] = 'the feed could not be read: %s' % (e,)
            out['feeds'].append(row)
            continue
        if code >= 400:
            row['why'] = 'the feed answered %s' % code
            out['feeds'].append(row)
            continue
        got = parse_feed(body, outlet)
        if not got.get('ok'):
            row['why'] = got.get('why') or 'the feed could not be parsed'
            out['feeds'].append(row)
            continue
        for item in got['items']:
            if item['url'] in seen:
                out['seen'] += 1
                continue
            seen.add(item['url'])
            item['id'] = _id(outlet, item['url'], item['title'])
            item['read_on'] = day
            item['day'] = item['published'] or day
            item['date_from'] = 'the outlet' if item['published'] else 'the day it was read'
            fresh.append(item)
        row['ok'] = True
        row['items'] = len(got['items'])
        row['why'] = ''
        out['feeds'].append(row)
    out['stored'] = _append(fresh)
    if not any(f['ok'] for f in out['feeds']):
        out['ok'] = False
        out['why'] = 'no outlet could be read: ' + '; '.join(
            '%s: %s' % (f['outlet'], f['why']) for f in out['feeds'])
    return out


# ------------------------------------------------------------------ the judgements

def _words(text):
    out = []
    for w in re.findall(r"[A-Za-z][A-Za-z'\-]+", str(text or '').lower()):
        w = w.strip("'-")
        if len(w) < 4 or w in STOP:
            continue
        out.append(w[:-1] if w.endswith('s') and len(w) > 4 else w)
    return out


def _terms(row):
    title = str(row.get('title') or '')
    body = str(row.get('summary') or '')
    terms = set(_words(title)) | set(_words(body))
    # two-word phrases, so a topic reads as a topic and not as a bag of words
    for part in (title, body):
        ws = [w for w in re.findall(r"[A-Za-z][A-Za-z'\-]+", str(part or '').lower())]
        for a, b in zip(ws, ws[1:]):
            if a in STOP or b in STOP or len(a) < 4 or len(b) < 4:
                continue
            terms.add(a + ' ' + b)
    return terms


def _window(rows, window_days, today):
    """The rows whose own date is inside the window. A row with no date is not counted in a window:
    an undated item cannot be said to be from this fortnight."""
    try:
        end = time.strptime(today, '%Y-%m-%d')
    except (TypeError, ValueError):
        end = time.localtime()
    end_ts = time.mktime(end)
    inside = []
    for row in rows:
        day = str(row.get('day') or row.get('published') or '')
        try:
            ts = time.mktime(time.strptime(day, '%Y-%m-%d'))
        except (TypeError, ValueError):
            continue
        if end_ts - ts <= window_days * 86400 and ts <= end_ts + 86400:
            inside.append(row)
    return inside


def _source(row):
    return {'outlet': row.get('outlet') or '', 'title': row.get('title') or '',
            'url': row.get('url') or '', 'read_on': row.get('read_on') or '',
            'day': row.get('day') or ''}


def _outlets(rows):
    seen = {}
    for row in rows:
        outlet = row.get('outlet') or ''
        seen[outlet] = seen.get(outlet, 0) + 1
    return sorted(seen.items(), key=lambda kv: (-kv[1], kv[0]))


def judgements(window_days=WINDOW_DAYS, today=None, rows=None):
    """What the market says, with the numbers and the sources. Nothing read means nothing claimed."""
    today = today or time.strftime('%Y-%m-%d')
    rows = _rows() if rows is None else rows
    if not rows:
        return {'ok': False, 'judgements': [], 'refused': 0, 'rows': 0,
                'why': 'Nothing has been read from the market yet. A judgement needs a source, and '
                       'there is none: run the read first.'}
    inside = _window(rows, window_days, today)
    if not inside:
        return {'ok': False, 'judgements': [], 'refused': 0, 'rows': len(rows),
                'why': 'Nothing in the store is dated inside the last %d days, so nothing is claimed '
                       'about this fortnight.' % window_days}
    out = []
    refused = 0

    def add(what, numbers, sources, rule):
        nonlocal refused
        clean = [s for s in sources if s.get('url')]
        if not clean:
            refused += 1
            return
        out.append({'what': what, 'numbers': numbers, 'sources': clean[:4], 'rule': rule})

    # who competes: the outlets themselves, by how much they published in the window
    ranking = _outlets(inside)
    for outlet, count in ranking[:3]:
        mine = [r for r in inside if (r.get('outlet') or '') == outlet]
        add('%s published %d %s in the last %d days' %
            (outlet, count, 'item' if count == 1 else 'items', window_days),
            {'items': count, 'outlets': 1, 'window_days': window_days,
             'share': round(count / float(len(inside)), 2)},
            [_source(r) for r in mine], 'who competes: the outlets, counted')

    # what is being discussed, and whether it is worth a piece
    terms = {}
    for row in inside:
        for term in _terms(row):
            terms.setdefault(term, []).append(row)
    ranked = sorted(terms.items(), key=lambda kv: (-len({r.get('url') for r in kv[1]}),
                                                   -len({r.get('outlet') for r in kv[1]}), kv[0]))
    worth = []
    thin = []
    for term, hits in ranked:
        uniq = {}
        for r in hits:
            uniq[r.get('url') or ''] = r
        hits = list(uniq.values())
        outlets = sorted({(r.get('outlet') or '') for r in hits})
        numbers = {'items': len(hits), 'outlets': len(outlets), 'window_days': window_days,
                   'outlet_names': outlets}
        if len(hits) >= WORTH_ITEMS and len(outlets) >= WORTH_OUTLETS:
            worth.append((term, hits, numbers))
        elif len(hits) >= WORTH_ITEMS:
            thin.append((term, hits, numbers))
    for term, hits, numbers in worth[:5]:
        add('"%s": %d items from %d outlets in the last %d days' %
            (term, numbers['items'], numbers['outlets'], window_days),
            numbers, [_source(r) for r in hits],
            'worth a piece: at least %d items from at least %d outlets in %d days'
            % (WORTH_ITEMS, WORTH_OUTLETS, window_days))
    if thin:
        term, hits, numbers = thin[0]
        add('"%s" came up %d times but from %d outlet%s, so it is not a piece yet' %
            (term, numbers['items'], numbers['outlets'], '' if numbers['outlets'] == 1 else 's'),
            numbers, [_source(r) for r in hits],
            'worth a piece needs %d outlets, and this has %d'
            % (WORTH_OUTLETS, numbers['outlets']))

    if not out:
        return {'ok': False, 'judgements': [], 'refused': refused, 'rows': len(rows),
                'why': 'Every judgement this read produced had no source, so all %d were refused.'
                       % refused if refused else
                       'The read produced no judgement: %d items in the window, none of them '
                       'repeating a word enough to be a topic.' % len(inside)}
    return {'ok': True, 'judgements': out, 'refused': refused, 'rows': len(rows),
            'in_window': len(inside), 'window_days': window_days, 'today': today, 'why': ''}


def line(result=None):
    """One line, for the daily run's record: what was read and what it produced."""
    res = result or judgements()
    if not res.get('ok'):
        return res.get('why') or 'the market produced nothing, and claimed nothing'
    js = res.get('judgements') or []
    first = js[0]['what'] if js else ''
    return '%d judgements from %d items; %s' % (len(js), res.get('in_window') or res.get('rows') or 0,
                                                first)


def state():
    """What the store holds, without pretending it is a market read: counts and the newest day."""
    rows = _rows()
    days = sorted({str(r.get('read_on') or '') for r in rows if r.get('read_on')})
    outlets = _outlets(rows)
    return {'ok': True, 'rows': len(rows), 'outlets': [{'outlet': o, 'items': c} for o, c in outlets],
            'last_read': days[-1] if days else '',
            'feeds': [{'outlet': f['outlet'], 'url': f['url']} for f in FEEDS],
            'window_days': WINDOW_DAYS,
            'rule': 'worth a piece: at least %d items from at least %d outlets in %d days'
                    % (WORTH_ITEMS, WORTH_OUTLETS, WINDOW_DAYS),
            'why': '' if rows else 'The store is empty: no outlet has been read yet.'}
