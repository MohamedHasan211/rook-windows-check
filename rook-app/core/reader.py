# -*- coding: utf-8 -*-
"""The reader: the role contract, the allowlist, the ledger, the gaps and the indicators.

It reads his own account, his pages, his posts and their numbers, and the analytics, in a browser
window inside Rook that he signs into himself. It never writes anything anywhere. Every rule below
is in the code and has a test, because a rule that only lives in a document is a rule nobody keeps.

The contract is written in the same six parts as a layer: what it produces, what it reads, the rule,
the output, how it is checked, and what rejects it.
"""
import json
import os
import re
import time

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), '.config', 'Rook')
LEDGER = os.path.join(DATA_DIR, 'reads.json')
ONE_HOUR = 3600

UNKNOWN_SCREEN = 'I do not know this screen'
NO_NUMBERS = 'no numbers for this post'

# the twelve lines of the contract: nine from the role, three from what it is for
CONTRACT = [
    {'n': 1, 'part': 'output', 'line': 'One recorded read per platform: the account, the pages, the '
     'posts and their numbers, the analysis and the analytics, each with the page it came from and '
     'the date and time it was read.'},
    {'n': 2, 'part': 'rule', 'line': 'It opens the analytics page or the profile and reads the numbers '
     'it can see.'},
    {'n': 3, 'part': 'rule', 'line': 'Every number is recorded with its source: the page name, the '
     'date and the time.'},
    {'n': 4, 'part': 'rule', 'line': 'A page it has changed or cannot understand is recorded as a gap '
     'saying "' + UNKNOWN_SCREEN + '". It does not guess.'},
    {'n': 5, 'part': 'reject', 'line': 'On any challenge, captcha or warning it stops immediately, '
     'writes down what it saw, and does not try again.'},
    {'n': 6, 'part': 'rule', 'line': 'One read per platform per hour, at human speed.'},
    {'n': 7, 'part': 'reject', 'line': 'It may not write, post, send, change a setting or click '
     'anything other than navigation and the sign-in form on the platform\'s own page.'},
    {'n': 8, 'part': 'rule', 'line': 'It signs in only with the password he chose to store for that '
     'platform, kept in the Windows credential vault. It types nothing else, and no password of his is '
     'written to a file, a log or a record.'},
    {'n': 9, 'part': 'check', 'line': 'It never states a forecast or an estimate. What was not read is '
     'not there.'},
    {'n': 10, 'part': 'rule', 'line': 'It reads every uploaded post, not the account totals alone, '
     'and the numbers of that post: reach, engagement, saves, shares, comments, and when it went out.'},
    {'n': 11, 'part': 'rule', 'line': 'It computes the indicator from those numbers by a written rule '
     'with its source, and says what the ratio is over.'},
    {'n': 12, 'part': 'output', 'line': 'Those readings are what the decisions stand on, and every '
     'decision carries, beside it, the number it was built on and how many posts that reading covers.'},
]

# the only things the driver may do in the page. Anything else is refused before it reaches the page.
NAVIGATION = ('open', 'goto', 'back', 'forward', 'scroll', 'wait', 'read', 'signin')
REFUSED_WORDS = ('post', 'publish', 'send', 'comment', 'like', 'follow', 'message', 'delete',
                 'settings', 'save', 'upload', 'edit', 'share', 'subscribe', 'buy', 'boost')


def refuse(action, detail=''):
    """The allowlist. Returns why the action is refused, or '' when it is navigation and reading."""
    a = str(action or '').strip().lower()
    if not a:
        return 'An empty action is not navigation.'
    for w in REFUSED_WORDS:
        if w in a:
            return ('Refused: %r is a write or an account change. The reader navigates and reads, and '
                    'nothing else.' % a)
    if a not in NAVIGATION:
        return ('Refused: %r is not on the navigation allowlist (%s).' % (a, ', '.join(NAVIGATION)))
    return ''


def _read(path, default):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return default


def _write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def load():
    d = _read(LEDGER, None) or {}
    if 'reads' not in d:
        d = {'reads': [], 'gaps': []}
    return d


def save(d):
    _write(LEDGER, d)
    return d


def _now():
    return time.strftime('%Y-%m-%dT%H:%M:%S')


def can_read(platform, now=None):
    """One read per platform per hour, counted from the last recorded read on that platform."""
    d = load()
    last = None
    for r in reversed(d['reads']):
        if str(r.get('platform')) == str(platform):
            last = r
            break
    if not last:
        return {'ok': True, 'why': ''}
    try:
        was = time.mktime(time.strptime(last['at'], '%Y-%m-%dT%H:%M:%S'))
    except Exception:  # noqa: BLE001
        return {'ok': True, 'why': ''}
    left = ONE_HOUR - (time.time() - was)
    if left > 0:
        return {'ok': False, 'why': 'The last read on %s was at %s, %d minutes ago. One read per '
                'platform per hour, so the next one is in %d minutes.'
                % (platform, last['at'].replace('T', ' '), int((ONE_HOUR - left) / 60),
                   int(left / 60) + 1)}
    return {'ok': True, 'why': ''}


def record(platform, view, url, numbers=None, posts=None, gaps=None, stopped=None, gap_only=False):
    """One read, stored with its page and its time. A read with no page is not a read.

    gap_only is for the monitor: when it cannot go in, it files the gap and the platform waits for
    its next slot, but nothing was read, so the card must not show it as a read."""
    platform = str(platform or '').strip()
    url = str(url or '').strip()
    if not platform or not url:
        return {'ok': False, 'why': 'A read needs the platform and the page it was read from.'}
    at = _now()
    d = load()
    entry = {'platform': platform, 'view': str(view or 'the page'), 'url': url, 'at': at,
             'numbers': numbers or [], 'posts': posts or [], 'gaps': gaps or []}
    if gap_only:
        entry['gap_only'] = True
    d['reads'].append(entry)
    for g in gaps or []:
        d['gaps'].append({'platform': platform, 'url': url, 'at': at, 'said': g.get('said') or UNKNOWN_SCREEN,
                          'what': g.get('what') or ''})
    if stopped:
        said = 'stopped: ' + str(stopped.get('saw') or 'a challenge')
        # the same stop on the same page is one gap, not a pile of them
        if not any(g.get('said') == said and g.get('platform') == platform for g in d['gaps']):
            d['gaps'].append({'platform': platform, 'url': url, 'at': at, 'said': said,
                              'what': 'the read stopped here and was not retried'})
    save(d)
    return {'ok': True, 'read': entry, 'at': at}


def status():
    """The card: the last read per platform with its time, and the gaps as a count."""
    d = load()
    last = {}
    for r in d['reads']:
        if r.get('gap_only'):
            continue                      # nothing was read, so the card has no read to show
        last[str(r.get('platform'))] = {'at': r['at'], 'view': r.get('view'), 'url': r.get('url')}
    rows = []
    for p, v in sorted(last.items()):
        try:
            age = int((time.time() - time.mktime(time.strptime(v['at'], '%Y-%m-%dT%H:%M:%S'))) / 60)
        except Exception:  # noqa: BLE001
            age = None
        rows.append({'platform': p, 'last_read': v['at'].replace('T', ' '), 'minutes_ago': age,
                     'view': v.get('view'), 'url': v.get('url'),
                     'state': 'current' if age is not None and age < 60 else 'stale'})
    return {'ok': True, 'platforms': rows, 'pickable': platforms(),
            'reads': len(d['reads']), 'gaps': len(d['gaps']),
            'gap_lines': [g['said'] + (': ' + g['what'] if g.get('what') else '') for g in d['gaps'][-6:]],
            'contract': CONTRACT, 'unknown_screen': UNKNOWN_SCREEN, 'no_numbers': NO_NUMBERS,
            'does_not': ['No posting, messaging or settings changes: the allowlist refuses them before '
                         'they reach the page.',
                         'No forecasts and no estimates: what was not read is not there.',
                         'No password in a file, a log or a record: a password he stores lives in the '
                         'Windows credential vault, and this card lists what it holds by platform and '
                         'account name, never by value.',
                         'Anything running as his Windows account can ask the vault for those '
                         'passwords: the protection is his Windows account, not Rook.']}


# ------------------------------------------------------------------ the indicators and the decisions
def indicator(name, posts, rule=None, source=None, over=None):
    """An indicator only exists with a written rule and its source. Without them it is not shown."""
    if not str(rule or '').strip() or not str(source or '').strip():
        return {'ok': False, 'shown': False,
                'why': 'This indicator has no written rule and no source, so it is not shown. An '
                       'indicator without a rule is an opinion with a decimal point.'}
    usable = []
    for p in posts or []:
        nums = (p.get('numbers') or {})
        if all(nums.get(k) not in (None, '') for k in (over or [])):
            usable.append(p)
    if not usable:
        return {'ok': True, 'shown': False, 'name': name, 'rule': rule, 'source': source,
                'posts_covered': 0, 'why': 'No post carried the numbers this rule needs, so nothing '
                                           'is computed and nothing is claimed.'}
    if not over:
        return {'ok': False, 'shown': False, 'why': 'The rule does not say what the ratio is over.'}
    vals = []
    for p in usable:
        nums = p['numbers']
        try:
            vals.append(sum(float(nums[k]) for k in over))
        except Exception:  # noqa: BLE001
            continue
    if not vals:
        return {'ok': True, 'shown': False, 'name': name, 'posts_covered': 0,
                'why': 'The numbers could not be added up, so nothing is claimed.'}
    return {'ok': True, 'shown': True, 'name': name, 'value': round(sum(vals) / len(vals), 2),
            'over': ', '.join(over), 'posts_covered': len(vals), 'rule': rule, 'source': source,
            'per_post': [{'post': p.get('id'), 'value': v} for p, v in zip(usable, vals)]}


def decision(question, answer, reading=None, posts_covered=None):
    """A decision is never the tool's opinion: it carries the reading it rests on, and how many posts
    that reading covers. Without a reading there is no decision to show."""
    if not reading or not str(reading.get('name') or '').strip():
        return {'ok': False, 'shown': False,
                'why': 'A decision without a reading behind it is not shown. The tool does not decide '
                       'on its own opinion.'}
    n = int(posts_covered if posts_covered is not None else (reading.get('posts_covered') or 0))
    return {'ok': True, 'shown': True, 'question': question, 'answer': answer,
            'reading': {'name': reading.get('name'), 'value': reading.get('value'),
                        'over': reading.get('over'), 'rule': reading.get('rule'),
                        'source': reading.get('source')},
            'posts_covered': n,
            'line': ('%s It rests on %s = %s over %s, from %d post%s.'
                     % (answer, reading.get('name'), reading.get('value'), reading.get('over'),
                        n, '' if n == 1 else 's'))}


# ------------------------------------------------------------------ the screens it knows
# A view is a page it has been taught: the name, and the labels the numbers sit behind. A page that
# matches none of them is a gap, not a guess, because a platform redesigns its pages constantly and
# a guessed number is worse than a missing one.
SCREENS = {
    'instagram': {
        'the analytics overview': ['accounts reached', 'reach', 'impressions', 'profile visits',
                                   'follows', 'accounts engaged'],
        'the posts list': ['posts', 'reels', 'reach', 'likes', 'comments', 'saves', 'shares'],
        'a post': ['reach', 'likes', 'comments', 'saves', 'shares', 'views'],
        'the audience': ['followers', 'top locations', 'age range', 'gender'],
        'the profile': ['followers', 'following', 'posts'],
    },
    'tiktok': {
        'the analytics overview': ['video views', 'profile views', 'likes', 'comments', 'shares'],
        'the posts list': ['views', 'likes', 'comments', 'shares'],
        'a post': ['views', 'likes', 'comments', 'shares', 'saves'],
        'the profile': ['followers', 'following', 'likes'],
    },
    'facebook': {
        'the page insights': ['reach', 'page visits', 'engagements', 'followers'],
        'the posts list': ['reach', 'reactions', 'comments', 'shares'],
        'a post': ['reach', 'reactions', 'comments', 'shares'],
        'the profile': ['followers', 'likes'],
    },
    'youtube': {
        'the channel analytics': ['views', 'watch time', 'subscribers', 'impressions'],
        'the content list': ['views', 'likes', 'comments'],
        'a video': ['views', 'likes', 'comments'],
    },
    'linkedin': {
        'the analytics': ['impressions', 'members reached', 'engagements', 'followers'],
        'the posts list': ['impressions', 'reactions', 'comments', 'reposts'],
        'the profile': ['followers', 'connections'],
    },
    'x': {
        'the analytics': ['impressions', 'engagements', 'profile visits', 'followers'],
        'the posts list': ['impressions', 'likes', 'reposts', 'replies'],
        'the profile': ['followers', 'following'],
    },
}

CHALLENGE = re.compile(r'(captcha|verify you are human|unusual activity|try again later|'
                       r'rate limit|temporarily blocked|checkpoint|security check|'
                       r'we suspect|automated behavior|confirm it.s you)', re.I)


def challenge(text):
    """Whether the page is asking him to prove he is a person, and the sentence that says so.

    One copy of this rule for the whole app: the read stops on it, and so does a sign-in."""
    body = str(text or '')
    m = CHALLENGE.search(body)
    if not m:
        return {'found': False, 'saw': ''}
    start = max(body.rfind('.', 0, m.start()) + 1, 0)
    end = body.find('.', m.end())
    sentence = re.sub(r'\s+', ' ', body[start:(end + 1) if end != -1 else m.end() + 80]).strip()[:200]
    return {'found': True, 'saw': sentence or m.group(0)}
NUMBER = re.compile(r'([A-Za-z][A-Za-z /\-]{2,28})\s*[:\n]?\s*(\d[\d,.]*\s*[kKmM]?)\b')


def _num(raw):
    t = str(raw or '').replace(',', '').strip()
    mult = 1
    if t[-1:].lower() == 'k':
        mult, t = 1000, t[:-1]
    elif t[-1:].lower() == 'm':
        mult, t = 1000000, t[:-1]
    try:
        return int(round(float(t) * mult))
    except Exception:  # noqa: BLE001
        return None


def _whole(low, label):
    """Where the label sits as a whole word, or -1.

    A page that renames 'accounts reached' to 'reached accounts' still contains the letters of
    'reach', and a label found inside a longer word is a number read off the wrong line: drift has
    to come back as a gap, never as a number under a neighbouring name."""
    start = 0
    while True:
        i = low.find(label, start)
        if i < 0:
            return -1
        before = low[i - 1] if i else ' '
        after = low[i + len(label):i + len(label) + 1] or ' '
        if not before.isalnum() and not after.isalnum():
            return i
        start = i + 1


def found_labels(low, known):
    return [k for k in known if k in low]


def read_page(platform, view, url, text):
    """What the page said, in the tool's own terms: numbers it could read, and the gaps it could not.

    It does not parse a page it was not taught, and it stops dead on a challenge rather than reading
    around one.
    """
    body = str(text or '')
    if not body.strip():
        return {'ok': False, 'stopped': False, 'numbers': [],
                'gaps': [{'said': UNKNOWN_SCREEN, 'what': 'the page came back empty'}]}
    m = CHALLENGE.search(body)
    if m:
        # the sentence the page actually showed, not the fragment that matched
        start = max(body.rfind('.', 0, m.start()) + 1, 0)
        end = body.find('.', m.end())
        sentence = body[start:(end + 1) if end != -1 else m.end() + 80].strip()
        sentence = re.sub(r'\s+', ' ', sentence)[:200] or m.group(0)
        return {'ok': False, 'stopped': True, 'saw': sentence, 'numbers': [],
                'gaps': [{'said': 'stopped: ' + sentence,
                          'what': 'a challenge or a warning on the page; the read stopped and was '
                                  'not retried'}]}
    known = (SCREENS.get(str(platform)) or {}).get(str(view))
    if not known:
        return {'ok': False, 'stopped': False, 'numbers': [],
                'gaps': [{'said': UNKNOWN_SCREEN,
                          'what': 'this build was not taught %r on %s' % (view, platform)}]}
    low = body.lower()
    found, gaps = [], []
    # longest label first, so 'accounts reached' does not also report a bare 'reach' from the same
    # words, which would count one number twice under two names
    for label in sorted(known, key=len, reverse=True):
        if any(label != other and label in other for other in found_labels(low, known)):
            continue
        at = _whole(low, label)
        if at < 0:
            gaps.append({'said': NO_NUMBERS, 'what': 'the page did not show %r' % label})
            continue
        # the number nearest the label, in the text after it
        i = at
        window = body[i:i + 120]
        mm = NUMBER.search(window)
        val = _num(mm.group(2)) if mm else None
        if val is None:
            gaps.append({'said': NO_NUMBERS, 'what': 'the label %r had no number beside it' % label})
        else:
            found.append({'name': label, 'value': val})
    if not found:
        # the contract's fourth line promises this page says 'I do not know this screen', so it does,
        # and the same gap names the labels it looked for, so drift is diagnosable from the ledger
        return {'ok': False, 'stopped': False, 'numbers': [],
                'gaps': [{'said': UNKNOWN_SCREEN,
                          'what': 'no number on the page matched the labels this build was taught for '
                                  '%s on %s: %s' % (view, platform, ', '.join(sorted(set(known))))}]}
    return {'ok': True, 'stopped': False, 'numbers': found, 'gaps': gaps}


# ------------------------------------------------------------------ which platform, which view
# The platform comes from the page it is on, not from his last pick and not from the top of a list:
# numbers filed under the wrong account are worse than no numbers, and they burn that platform's
# hourly read.
# Only the platforms this build has been taught screens for. A host it can name but not read is a
# claim it cannot keep, so the four it used to name and could not read are gone: the picker and the
# recognition both come from SCREENS, which is the one list of what it can actually read.
HOSTS = {
    'instagram.com': 'instagram',
    'tiktok.com': 'tiktok',
    'facebook.com': 'facebook',
    'fb.com': 'facebook',
    'youtube.com': 'youtube',
    'youtu.be': 'youtube',
    'linkedin.com': 'linkedin',
    'x.com': 'x',
    'twitter.com': 'x',
}


def platforms():
    """The platforms this build can read: the ones it has been taught screens for. One list, so
    the picker cannot offer a platform the reader has no screens for."""
    return sorted(SCREENS)


def platform_of(url):
    """The platform the page is on, from its host. Empty when the host is not one it knows."""
    u = str(url or '').strip().lower()
    if not u:
        return ''
    u = re.sub(r'^[a-z]+://', '', u)
    host = u.split('/')[0].split('?')[0]
    for h, p in HOSTS.items():
        if host == h or host.endswith('.' + h):
            return p
    return ''


VIEW_HINTS = (
    ('the analytics overview', ('insights', 'analytics', 'professional_dashboard', 'business suite')),
    ('the audience', ('audience', 'followers', 'demographics')),
    ('a post', ('/p/', '/reel/', '/reels/', '/video/', '/status/', '/posts/')),
    ('the posts list', ('/media', '/content', '/posts', '/videos', '/reels')),
    ('the profile', ('', )),
)


def view_of(url, text=''):
    """The view the page is showing, from its path first and its words second. Never guessed past the
    first hint that fits."""
    u = str(url or '').lower()
    path = re.sub(r'^[a-z]+://[^/]+', '', u)
    for name, hints in VIEW_HINTS:
        for h in hints:
            if h and h in path:
                return name
    low = str(text or '').lower()
    if 'accounts reached' in low or 'impressions' in low or 'video views' in low:
        return 'the analytics overview'
    if 'followers' in low and 'top locations' in low:
        return 'the audience'
    return 'the profile'


def check_target(chosen, url, text=''):
    """What the page is, and whether that is what he picked. A mismatch is refused, not read."""
    found = platform_of(url)
    view = view_of(url, text)
    if not found:
        return {'ok': False, 'platform': '', 'view': view,
                'why': 'This page is not on a platform Rook reads, so nothing was read. It knows: '
                       + ', '.join(sorted(set(HOSTS.values()))) + '.'}
    chosen = str(chosen or '').strip().lower()
    if chosen and chosen != found:
        return {'ok': False, 'platform': found, 'view': view,
                'why': 'You picked %s, but the page in the window is %s. Nothing was read, and '
                       'nothing was filed under the wrong account.' % (chosen, found)}
    return {'ok': True, 'platform': found, 'view': view, 'chosen': chosen,
            'says': 'It read this as %s, %s, from the page itself.' % (found, view)}


# ------------------------------------------------------------------ when it goes in
# The monitor is always on while Rook is in the tray. The only thing with a time is the platform
# read, and that time varies by itself: a fixed hour is a pattern, and a pattern is what a platform
# notices. The interval is chosen here and is never shown to him, because he asked not to know it.
READ_FLOOR_MIN = 60      # the ceiling on reads: one per platform per hour, and it does not move
READ_SPREAD_MIN = 150    # so the interval lands between an hour and about three and a half


def _vary(platform, last_at):
    """A varied interval for this platform, from its own name and the last read, so the same tool
    does not go in at the same minute every day. Not random noise: repeatable for the same inputs,
    different across days and platforms."""
    seed = 0
    for ch in (str(platform) + '|' + str(last_at)):
        seed = (seed * 131 + ord(ch)) % 1000003
    return READ_FLOOR_MIN + (seed % READ_SPREAD_MIN)


def due(platform, now=None):
    """Whether a read is due on this platform. The interval is never returned to the screen."""
    d = load()
    last = None
    for r in reversed(d['reads']):
        if str(r.get('platform')) == str(platform):
            last = r
            break
    if not last:
        return {'due': True, 'reason': 'never read'}
    try:
        was = time.mktime(time.strptime(last['at'], '%Y-%m-%dT%H:%M:%S'))
    except Exception:  # noqa: BLE001
        return {'due': True, 'reason': 'the last read has no time'}
    mins = (time.time() - was) / 60.0
    need = _vary(platform, last['at'])
    return {'due': mins >= need, 'reason': 'inside the varied interval' if mins < need else 'past it'}


def platforms_seen():
    return sorted({str(r.get('platform')) for r in load()['reads']})
