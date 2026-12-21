# -*- coding: utf-8 -*-
"""The material: what Rook has read, where each piece of it came from, and which passage answers a rule.

The rule in the charter is that nothing enters without a source. Until now that meant the book's
chapters, baked into the layer tables. This is the other half: a store he can put a page or a file
into, with the hash of what was read, the date it was read, and who wrote it, and a lookup that finds
the passage answering a layer's rule and prints it in the prompt with its source beside it.

Three things it will not do:
  * store anything without a source. A passage with no page, no author and no title is refused, and the
    refusal is the point of the piece;
  * fetch a page a site's robots.txt says not to fetch. The check happens before the request;
  * answer a rule it has nothing for. No match means no passage, and the prompt says so rather than
    printing the nearest paragraph as if it were the answer.
"""
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), 'Rook')
STORE = os.path.join(DATA_DIR, 'sources.jsonl')
AGENT = 'Rook/2.6 (+local; reads public pages)'

STOP = set('''a an the and or but if then than that this these those of in on at by for from with to
into over under is are was were be been being do does did done has have had having it its he she
they them his her their our your my me we you i us not no all any each every other some such only
own same so as up out off again more most less least very can will would should could may might
must shall about across after before between during through what which who whom whose when where
why how there here one two'''.split())


TASHKEEL = re.compile('[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06dc\u06df-\u06e8\u06ea-\u06ed\u0640]')


def ar_norm(word):
    """The search form of an Arabic word: no diacritics, and the letter variants that are the same
    letter to a reader folded to one. It is used for matching only; the stored text keeps its own
    spelling, so what the prompt prints is what the source wrote."""
    w = TASHKEEL.sub('', str(word or ''))
    for a, b in (('\u0623', '\u0627'), ('\u0625', '\u0627'), ('\u0622', '\u0627'),
                 ('\u0649', '\u064a'), ('\u0629', '\u0647')):
        w = w.replace(a, b)
    return w


def _words(text):
    out = []
    for w in re.findall(r"[A-Za-z][A-Za-z'\-]+", str(text or '').lower()):
        if w in STOP or len(w) < 3:
            continue
        out.append(w[:-1] if w.endswith('s') and len(w) > 4 else w)
    for w in re.findall('[\u0600-\u06ff]+', str(text or '')):
        n = ar_norm(w)
        if len(n) >= 3:
            out.append(n)
    return out


def _sha(text):
    return hashlib.sha256(str(text).encode('utf-8')).hexdigest()


def _read():
    rows = []
    try:
        with open(STORE, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        rows.append(json.loads(line))
                    except ValueError:
                        continue
    except FileNotFoundError:
        return []
    return rows


def _append(row):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(STORE, 'a', encoding='utf-8') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')
    return row


def add_text(text, url='', title='', author='', read_on='', kind='page', collection='rook-writing'):
    """One thing read, with its source. A passage with no page, no author and no title is refused."""
    text = str(text or '').strip()
    if len(text) < 40:
        return {'ok': False, 'why': 'There is not enough text here to be a source: at least a paragraph.'}
    url = str(url or '').strip()
    title = str(title or '').strip()
    author = str(author or '').strip()
    if not (url or (title and author)):
        return {'ok': False, 'why': 'A source needs the page it came from, or a title and an author. '
                                    'Nothing enters the store without one.'}
    sha = _sha(text)
    for row in _read():
        if row.get('sha256') == sha:
            return {'ok': True, 'already': True, 'source': row,
                    'why': 'This text is already in the store, unchanged.'}
    row = {'id': 'src-' + sha[:12], 'sha256': sha, 'url': url, 'title': title, 'author': author,
           'collection': str(collection or 'rook-writing'),
           'read_on': str(read_on or '').strip() or time.strftime('%Y-%m-%d'),
           'kind': kind, 'chars': len(text), 'text': text,
           'added': time.strftime('%Y-%m-%d %H:%M')}
    _append(row)
    return {'ok': True, 'source': {k: v for k, v in row.items() if k != 'text'}}


def _robots_allows(url, getter):
    """Ask the site before reading it. A robots.txt that cannot be read is not permission."""
    parts = urllib.parse.urlsplit(url)
    if not parts.scheme.startswith('http'):
        return {'ok': False, 'why': 'Only a public http or https page can be fetched: %s' % url}
    robots_url = '%s://%s/robots.txt' % (parts.scheme, parts.netloc)
    try:
        code, body = getter(robots_url)
    except Exception as e:  # noqa: BLE001
        return {'ok': False, 'why': 'robots.txt could not be read (%s), so the page was not fetched.'
                                    % (e,)}
    if code >= 400:
        return {'ok': True, 'why': 'the site publishes no robots.txt'}
    agent_ok = None
    rules = []
    current = None
    for line in str(body or '').split('\n'):
        line = line.split('#')[0].strip()
        if not line or ':' not in line:
            continue
        key, val = line.split(':', 1)
        key = key.strip().lower()
        val = val.strip()
        if key == 'user-agent':
            current = val.lower()
        elif key == 'disallow' and current in ('*', 'rook'):
            rules.append(val)
    path = parts.path or '/'
    for r in rules:
        if r and path.startswith(r):
            return {'ok': False, 'why': 'robots.txt says %s may not be read (Disallow: %s)' % (url, r)}
    return {'ok': True, 'why': 'robots.txt allows it'}


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={'User-Agent': AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.getcode(), r.read().decode('utf-8', 'replace')


def _to_text(page):
    page = re.sub(r'(?is)<(script|style|noscript)[^>]*>.*?</\1>', ' ', str(page or ''))
    page = re.sub(r'(?is)<br\s*/?>|</p>|</div>|</li>|</h[1-6]>', '\n', page)
    page = re.sub(r'(?s)<[^>]+>', ' ', page)
    page = html.unescape(page)
    page = re.sub(r'[ \t]+', ' ', page)
    return re.sub(r'\n\s*\n+', '\n\n', page).strip()


def fetch(url, title='', author='', getter=None, timeout=20):
    """Read one public page, if the site allows it, and store it with its source. The only part of
    Rook that reaches the network for material, and it says where every passage came from."""
    getter = getter or (lambda u: _get(u, timeout))
    allowed = _robots_allows(url, getter)
    if not allowed.get('ok'):
        return {'ok': False, 'why': allowed.get('why'), 'fetched': False}
    try:
        code, body = getter(url)
    except Exception as e:  # noqa: BLE001
        return {'ok': False, 'why': 'The page could not be read: %s' % (e,), 'fetched': False}
    if code >= 400:
        return {'ok': False, 'why': 'The page answered %s, so nothing was stored.' % code,
                'fetched': False}
    text = _to_text(body)
    got = add_text(text, url=url, title=title or _title_of(body), author=author,
                   read_on=time.strftime('%Y-%m-%d'), kind='page')
    got['fetched'] = True
    got['robots'] = allowed.get('why')
    return got


def _title_of(page):
    m = re.search(r'(?is)<title[^>]*>(.*?)</title>', str(page or ''))
    return html.unescape(re.sub(r'\s+', ' ', m.group(1)).strip()) if m else ''


def passages(row):
    """A source cut where a reader would cut it: paragraphs, with the short ones dropped."""
    out = []
    for p in re.split(r'\n\s*\n|\r\n\s*\r\n', str(row.get('text') or '')):
        p = re.sub(r'\s+', ' ', p).strip()
        if len(p) >= 80:
            out.append(p)
    return out


def search(query, limit=3, min_score=0.12, collection='rook-writing'):
    """The passages that answer this query, best first, with their source beside them.

    Scoring is overlap with the query's own words, so it is the same answer every time and it can be
    argued with. A passage under the floor is not returned: no match means no passage.
    """
    want = _words(query)
    if not want:
        return []
    scored = []
    for row in _read():
        # a row with no collection was written before collections existed, and belongs to the writing
        # tool: that is the only store there was
        if str(row.get('collection') or 'rook-writing') != str(collection or 'rook-writing'):
            continue
        for p in passages(row):
            have = set(_words(p))
            hit = [w for w in want if w in have]
            if not hit:
                continue
            score = len(hit) / float(len(want))
            if score < min_score:
                continue
            scored.append({'score': round(score, 3), 'text': p,
                           'source': {k: row.get(k) for k in ('id', 'title', 'author', 'url',
                                                              'read_on', 'kind', 'collection')}})
    scored.sort(key=lambda x: (-x['score'], x['source']['id']))
    return scored[:limit]


def passage_for(rule, limit=1):
    """The one passage the prompt prints for a rule, or nothing when the store has no answer."""
    got = search(rule, limit=limit, min_score=0.2)
    return got[0] if got else None


def source_line(passage):
    """The line that goes beside a passage: who wrote it, where it was read, and when."""
    s = (passage or {}).get('source') or {}
    bits = [s.get('title') or s.get('url') or s.get('id') or 'unknown source']
    if s.get('author'):
        bits.append(s['author'])
    if s.get('url'):
        bits.append(s['url'])
    if s.get('read_on'):
        bits.append('read %s' % s['read_on'])
    return ', '.join(bits)


def state():
    """What is in the store, without the text: the count, the sources, and the newest date."""
    rows = _read()
    return {'count': len(rows),
            'sources': [{k: r.get(k) for k in ('id', 'title', 'author', 'url', 'read_on', 'kind',
                                               'chars')} for r in rows],
            'why': '' if rows else 'The store is empty: no page or file has been read into it yet.'}


def from_reader(url, text, title='', author='', read_on='', robots=''):
    """A page his browser read, stored with its source.

    This is the same store as `fetch`, with one difference: the page was read in the browser session he
    already has open, not by a bare request from this process. What that means is said rather than
    implied: the answer records that it came through his browser, and the robots verdict the window
    checked before it navigated is kept beside the passage.
    """
    url = str(url or '').strip()
    text = str(text or '').strip()
    if not url:
        return {'ok': False, 'why': 'A page read in the browser needs its address: a passage with no '
                                    'page is not a source.'}
    if len(text) < 40:
        return {'ok': False, 'why': 'The page returned almost nothing to read (%d characters), so '
                                    'nothing was stored.' % len(text)}
    got = add_text(text, url=url, title=title, author=author, read_on=read_on, kind='browser')
    if got.get('ok') and not got.get('already'):
        got['via'] = 'his browser session'
        if robots:
            got['robots'] = robots
    return got
