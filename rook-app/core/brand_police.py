# -*- coding: utf-8 -*-
"""Rook polices the brand: a published post is checked against the chapters, and he hears about it.

He asked for this in his own words: Rook tracks his platforms and pages, catches a post that breaks a
brand rule, and sends him a picture of the post with the rule it broke. A brand management tool: the
strategy he wrote forces him to follow it.

Three rules govern the file.

A rule lives in the chapter, not here. The chapters carry their rules as tables with ids - POS-5, CH-3,
VOL-4 and the rest - so this file holds a check *type* keyed to a rule id, never the rule's words. An
alert names the chapter version it checked against, and a chapter that moves on marks the alert stale.

A rule the code cannot check is shown as not checkable yet, with the reason, and is never skipped
quietly: the list of what it cannot check is worth more to him than the list of what it can.

Nothing here writes to a platform. It reads what the reader read and it compares text; the only typing
in the whole tree is the sign-in form.

The dry run comes first. Before any alert is switched on, the checks are run over the posts already
read, and he accepts or rejects each rule. Only an accepted rule can alert.
"""
import json
import os
import re
import time

DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), 'Rook')
STATE = os.path.join(DATA_DIR, 'brand_police.json')

AR = re.compile('[\u0600-\u06ff]')
MONEY = re.compile(r'(?:\d[\d,\.]*\s*(?:egp|جنيه|ج\.م|le\b|k\b|\$|usd)|(?:\$|egp)\s*\d[\d,\.]*)', re.I)
CASE = re.compile(r'\bcase stud(y|ies)\b|\bclient results?\b|\bour clients? (got|made|grew)\b'
                  r'|\b\d+\s?%\s?(increase|growth|uplift)\b', re.I)
DIAG = re.compile(r'\bdiagnos(is|es|tic)\b|تشخيص', re.I)
SELL_DIAG = re.compile(r'(book|buy|pay for|order|purchase|price of)\s+(a|an|the|your)?\s*(diagnos|تشخيص)'
                       r'|diagnos(is|tic)\s+(package|price|fee|cost)\s*[:=]?'
                       r'|سعر\s*ال?تشخيص', re.I)
OFFER_WORDS = re.compile(r'\b(training|course|session|workshop)\b', re.I)
GUARANTEE = re.compile(r'\bguarantee[ds]?\b|\bguaranty\b|مضمون|ضمان', re.I)
MSA = re.compile(r'\b(ليس|ليست|إنّ|إنما|الذي|التي|يمكنك|عليك أن|سوف|لماذا|كيف يمكن)\b')

# The check types this build can run. A rule whose id has no entry here is not checkable yet, and says
# so: the code never quietly ignores a rule the document holds.
CHECKS = ('banned_words', 'promise_condition', 'tagline_as_title', 'offer_in_first_line',
          'diagnosis_as_product', 'case_study_before_one_exists', 'script_for_platform',
          'msa_in_hook')

# The rules, as the chapters hold them. `chapter` is where the rule lives; `check` is the check type
# that runs it; `words` is the rule in its own short form, for the alert.
RULES = (
    {'id': 'KIT-1', 'chapter': 'kit', 'check': 'banned_words',
     'words': 'the words this brand never uses'},
    {'id': 'KIT-2', 'chapter': 'kit', 'check': 'promise_condition',
     'words': 'the promise is never written without its condition'},
    {'id': 'KIT-3', 'chapter': 'kit', 'check': 'tagline_as_title',
     'words': 'the tagline is not a title'},
    {'id': 'POS-5', 'chapter': 'positioning', 'check': 'offer_in_first_line',
     'words': 'the first line never offers training, course, session or workshop as the thing bought'},
    {'id': 'POS-7', 'chapter': 'positioning', 'check': 'diagnosis_as_product',
     'words': 'the diagnosis is never the product, the thing bought, or the reason to pay'},
    {'id': 'POS-3', 'chapter': 'positioning', 'check': 'case_study_before_one_exists',
     'words': 'no case study until one exists'},
    {'id': 'CH-3', 'chapter': 'plan', 'check': 'script_for_platform',
     'words': 'English only on X, and never Modern Standard for a hook'},
    {'id': 'CH-3b', 'chapter': 'plan', 'check': 'msa_in_hook',
     'words': 'never Modern Standard for a hook'},

    # the ones this build cannot check, each with the reason it cannot
    {'id': 'POS-1', 'chapter': 'positioning', 'check': None,
     'words': 'aimed at the company buyer, never a corporate or a freelancer',
     'why': 'whether a piece is aimed at the right buyer is a judgement about meaning, and a word list '
            'would raise false alarms'},
    {'id': 'POS-2', 'chapter': 'positioning', 'check': None,
     'words': 'the hook names the team\u2019s inability to defend a price',
     'why': 'the positive half of this rule is a judgement; only the banned phrasings are checkable'},
    {'id': 'POS-4', 'chapter': 'positioning', 'check': None,
     'words': 'a comparison may name a category, never a company',
     'why': 'no list of company names has been taken from the competitors chapter yet, so there is '
            'nothing to check a comparison against'},
    {'id': 'POS-6', 'chapter': 'positioning', 'check': None,
     'words': 'no company-facing output while the fork is unresolved',
     'why': 'this decides whether a piece may be made, not whether a published one broke a rule'},
    {'id': 'POS-8', 'chapter': 'positioning', 'check': None,
     'words': 'a programme piece names the written goal and the source of the curriculum',
     'why': 'whether a sentence names the goal is a judgement; a keyword check would pass a piece that '
            'mentions the words and says nothing'},
    {'id': 'CH-2', 'chapter': 'plan', 'check': None,
     'words': 'the format and aspect the platform requires, one native version, never the same crop',
     'why': 'this build cannot read an image\u2019s pixels yet, so the aspect and the crop cannot be '
            'measured'},
    {'id': 'CH-7', 'chapter': 'plan', 'check': None,
     'words': 'a watched platform keeps its reply path and one pinned proof item',
     'why': 'it needs a read of the profile page, which the reader has screens for but does not visit '
            'on this path yet'},
    {'id': 'CH-9', 'chapter': 'plan', 'check': None,
     'words': 'Reddit is research only, never a promotional post',
     'why': 'no Reddit account is read, so there is nothing to check'},
    {'id': 'VOL-4', 'chapter': 'plan', 'check': None,
     'words': 'two pieces with the same purpose never land in one week',
     'why': 'it needs the planned calendar, and the plan records the publishing days as empty'},
    {'id': 'GOAL-11', 'chapter': 'plan', 'check': None,
     'words': 'while phase two is off, no diagnosis price is shown anywhere',
     'why': 'the phase-two switch is not recorded in the store, so there is no state to check against'},
    {'id': 'TONE', 'chapter': 'tone', 'check': None,
     'words': 'the tone map',
     'why': 'the tone chapter is empty, so there is no rule to check'},
    {'id': 'MSG', 'chapter': 'messaging', 'check': None,
     'words': 'the three things the brand always says, and the one it never says',
     'why': 'the messaging chapter is empty, so there is no rule to check'},
)


def _now():
    return time.strftime('%Y-%m-%d %H:%M')


def _read():
    try:
        with open(STATE, encoding='utf-8') as f:
            return json.load(f) or {}
    except (OSError, ValueError):
        return {}


def _write(d):
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = STATE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STATE)


def _kit_rules(kit):
    """The kit's own decisions, as the checks read them."""
    b = kit or {}
    banned = (b.get('banned') or {})
    return {
        'banned_words': [str(x).strip() for x in (banned.get('words') or []) if str(x).strip()],
        'promise_condition': str(((b.get('promise') or {}).get('condition')) or '').strip(),
        'tagline': str(((b.get('tagline') or {}).get('text')) or '').strip(),
        'has_client_results': bool(((b.get('proof') or {}).get('has_client_results')) in (True, 'True')),
    }


def rules(kit=None, chapters=None):
    """Every rule with whether this build can check it, and why not when it cannot."""
    chapters = chapters or {}
    k = _kit_rules(kit)
    out = []
    for r in RULES:
        got = dict(r)
        got['version'] = 0
        if r['chapter'] == 'kit':
            got['version'] = 1 if (k['banned_words'] or k['promise_condition'] or k['tagline']) else 0
            if not got['version']:
                got['status'] = 'not checkable yet'
                got['why'] = 'no brand kit is loaded, so the kit has no decisions to check'
            else:
                got['status'] = 'checkable'
            out.append(got)
            continue
        got['version'] = int((chapters or {}).get(r['chapter']) or 0)
        if not got['version']:
            got['status'] = 'not checkable yet'
            got['why'] = ('the %s chapter is empty, so there is no rule to check'
                          % r['chapter'])
        elif r['check'] is None:
            got['status'] = 'not checkable yet'
        else:
            got['status'] = 'checkable'
        out.append(got)
    return out


def _first_line(text):
    for line in str(text or '').split('\n'):
        if line.strip():
            return line.strip()
    return ''


def check_post(post, kit=None, chapters=None):
    """What this one published post breaks, with the evidence for each, and nothing else."""
    text = str((post or {}).get('text') or '')
    platform = str((post or {}).get('platform') or '').strip().lower()
    k = _kit_rules(kit)
    low = text.lower()
    found = []

    def hit(rule, evidence, says):
        found.append({'rule': rule, 'evidence': evidence, 'says': says})

    for w in k['banned_words']:
        m = re.search(r'(?<![a-z\u0600-\u06ff])' + re.escape(w.lower()) + r'(?![a-z\u0600-\u06ff])', low)
        if m:
            hit('KIT-1', text[max(0, m.start() - 40):m.end() + 40].strip(), 'it uses "%s"' % w)
    if k['promise_condition'] and GUARANTEE.search(text):
        cond = k['promise_condition'].lower()
        if cond[:40] not in low and not re.search(r'\b(if|when|شرط)\b', low):
            hit('KIT-2', _first_line(text)[:160],
                'it promises without the condition the kit attaches to the promise')
    if k['tagline'] and _first_line(text).lower().strip(' .') == k['tagline'].lower().strip(' .'):
        hit('KIT-3', _first_line(text)[:160], 'the tagline is used as the title of the piece')
    first = _first_line(text)
    m = OFFER_WORDS.search(first)
    if m:
        hit('POS-5', first[:160], 'the first line offers "%s" as the thing being bought' % m.group(0).lower())
    m = SELL_DIAG.search(text)
    if m:
        hit('POS-7', text[max(0, m.start() - 40):m.end() + 40].strip(),
            'it sells the diagnosis: "%s"' % m.group(0).strip())
    if not k['has_client_results']:
        m = CASE.search(text)
        if m:
            hit('POS-3', text[max(0, m.start() - 40):m.end() + 40].strip(),
                'it claims a case study or client results, and none exist yet')
    if platform == 'x' and AR.search(text):
        hit('CH-3', text[:160], 'X is English only for this brand, and the post is in Arabic')
    if platform in ('facebook', 'instagram', 'linkedin') and AR.search(text):
        m = MSA.search(first)
        if m:
            hit('CH-3b', first[:160],
                'the hook opens in Modern Standard ("%s"), and this brand never opens in it' % m.group(0))
    return found


def _posts():
    """What the reader has read: one entry per post, newest first."""
    path = os.path.join(DATA_DIR, 'reads.json')
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f) or {}
    except (OSError, ValueError):
        return []
    out = []
    for r in d.get('reads') or []:
        for p in r.get('posts') or []:
            if not isinstance(p, dict):
                continue
            q = dict(p)
            q.setdefault('platform', r.get('platform'))
            q.setdefault('read_at', r.get('at'))
            q.setdefault('page', r.get('url'))
            out.append(q)
    out.sort(key=lambda x: str(x.get('at') or x.get('read_at') or ''), reverse=True)
    return out


def dry_run(kit=None, chapters=None, limit=20):
    """What the checks would have said about the posts already read, and nothing is sent.

    A rule alerts only after he has accepted it here."""
    state = _read()
    accepted = state.get('accepted') or []
    posts = _posts()[:int(limit)]
    rows = []
    for p in posts:
        v = check_post(p, kit, chapters)
        rows.append({'post': {'platform': p.get('platform'), 'url': p.get('url') or p.get('page'),
                              'image': p.get('image') or '', 'at': p.get('at') or p.get('read_at'),
                              'text': str(p.get('text') or '')[:400]},
                     'violations': v, 'would_alert': bool(v) and any(x['rule'] in accepted for x in v)})
    return {'ok': True, 'posts': rows, 'count': len(rows),
            'violations': sum(len(r['violations']) for r in rows),
            'accepted': accepted, 'rules': rules(kit, chapters),
            'why': ('' if posts else
                    'No post has been read yet, so there is nothing to check. The dry run needs one '
                    'read of your posts list on your own machine.')}


def accept(rule, yes=True):
    """He has read the dry run and accepts, or rejects, one rule. Only accepted rules can alert."""
    d = _read()
    acc = set(d.get('accepted') or [])
    rej = set(d.get('rejected') or [])
    if yes:
        acc.add(str(rule))
        rej.discard(str(rule))
    else:
        rej.add(str(rule))
        acc.discard(str(rule))
    d['accepted'] = sorted(acc)
    d['rejected'] = sorted(rej)
    d['decided_at'] = _now()
    _write(d)
    return {'ok': True, 'accepted': d['accepted'], 'rejected': d['rejected']}


def alert_allowed(now=None, post_id=''):
    """The caps: one alert per post ever, three a day, nothing between 23:00 and 07:00."""
    d = _read()
    today = (now or _now())[:10]
    hour = int((now or _now())[11:13] or '12')
    if hour >= 23 or hour < 7:
        return {'ok': False, 'why': 'it is between 23:00 and 07:00, so the alert waits for the morning'}
    sent = d.get('sent') or []
    if post_id and any(s.get('post') == post_id for s in sent):
        return {'ok': False, 'why': 'this post has already been alerted once'}
    if len([s for s in sent if str(s.get('at') or '')[:10] == today]) >= 3:
        return {'ok': False, 'why': 'three alerts have gone today, so this one waits for tomorrow'}
    return {'ok': True, 'why': ''}


# --------------------------------------------------------------------------------------------------
# The run behind the card: what Rook sees now, what it would tell him, and the days that went by
# empty.

QUIET_FROM, QUIET_TO = 23, 7      # Cairo time: nothing arrives in the night
DAY_CAP = 3                       # alerts a day, then they wait for tomorrow
RULE_WEEK_CAP = 5                 # a rule that fires this often in a week is a rule that is wrong
CUTOFF = '22:00'                  # a planned day is missed once this hour passes with no post
WEEKDAYS = ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')
DAY_NAMES = {'mon': 'Monday', 'tue': 'Tuesday', 'wed': 'Wednesday', 'thu': 'Thursday',
             'fri': 'Friday', 'sat': 'Saturday', 'sun': 'Sunday'}


def _reads():
    """The reads themselves, newest first: where each one was read from and when."""
    path = os.path.join(DATA_DIR, 'reads.json')
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f) or {}
    except (OSError, ValueError):
        return []
    out = [r for r in (d.get('reads') or []) if isinstance(r, dict) and not r.get('gap_only')]
    out.sort(key=lambda x: str(x.get('at') or ''), reverse=True)
    return out


def post_key(post):
    """One post, named the same way every run, so it is never told twice."""
    p = post or {}
    url = str(p.get('url') or p.get('page') or '').strip()
    if url:
        return '%s|%s' % (str(p.get('platform') or '').strip().lower(), url)
    return '%s|%s|%s' % (str(p.get('platform') or '').strip().lower(),
                         str(p.get('at') or p.get('read_at') or '').strip(),
                         str(p.get('text') or '')[:60])


def _rule_index(kit=None, chapters=None):
    return {r['id']: r for r in rules(kit, chapters)}


def _fired(kit=None, chapters=None, limit=20):
    """What the checks find on the posts already read: rule id -> the posts it fired on."""
    out = {}
    for p in _posts()[:int(limit)]:
        for v in check_post(p, kit, chapters):
            out.setdefault(v['rule'], []).append(post_key(p))
    return out


def _chapter_versions(rows):
    """The chapters once each, with the version the checks read, in the order they were met."""
    out = []
    for r in rows:
        one = '%s v%s' % (r.get('chapter') or '', r.get('version') or 0)
        if r.get('version') and one not in out:
            out.append(one)
    return out


def seen(kit=None, chapters=None, now=None, limit=20):
    """What Rook sees about his brand right now, every line with where it came from.

    This is what the card opens on. It is not a score: each line is a count with its source beside it,
    and the rules are split into the ones this build can check and the ones it cannot, with the reason.
    """
    now = now or _now()
    reads = _reads()
    posts = _posts()
    idx = _rule_index(kit, chapters)
    checkable = [r for r in idx.values() if r['status'] == 'checkable']
    cannot = [r for r in idx.values() if r['status'] != 'checkable']
    fired = _fired(kit, chapters, limit)
    d = _read()
    cad = cadence(now)
    missed_rows = missed(now)
    waiting = [a for a in (d.get('pending') or []) if a.get('status') == 'waiting']

    platforms = []
    seen_plats = []
    for r in reads:
        plat = str(r.get('platform') or '')
        if plat in seen_plats:
            continue
        seen_plats.append(plat)
        platforms.append({'platform': plat, 'at': r.get('at') or '', 'url': r.get('url') or '',
                          'posts': len(r.get('posts') or [])})

    lines = []
    if posts:
        newest = str(posts[0].get('at') or posts[0].get('read_at') or '')
        lines.append({'text': '%d post%s read across %d platform%s, the newest %s.'
                              % (len(posts), '' if len(posts) == 1 else 's', len(platforms),
                                 '' if len(platforms) == 1 else 's', newest or 'at no stated time'),
                      'source': 'the posts lists Rook read: ' +
                                ', '.join('%s at %s' % (p['platform'], p['at'] or 'no time')
                                          for p in platforms)})
    else:
        lines.append({'text': 'No post has been read yet, so there is nothing to check.',
                      'source': 'the reader has not read a posts list on this machine yet'})
    lines.append({'text': '%d rule%s can be checked against the chapters, and %d cannot yet.'
                          % (len(checkable), '' if len(checkable) == 1 else 's', len(cannot)),
                  'source': 'the chapters as they stand now: ' +
                            (', '.join(_chapter_versions(checkable)) or 'no chapter is loaded')})
    if fired:
        worst = sorted(fired.items(), key=lambda kv: -len(kv[1]))[:3]
        lines.append({'text': 'On the posts already read, %d rule%s fired: %s.'
                              % (len(fired), '' if len(fired) == 1 else 's',
                                 '; '.join('%s on %d post%s' % (k, len(v), '' if len(v) == 1 else 's')
                                           for k, v in worst)),
                      'source': 'the same posts and the same chapters, checked again just now'})
    else:
        lines.append({'text': 'No rule fired on the posts already read.',
                      'source': 'the same posts and the same chapters, checked again just now'})
    if waiting:
        lines.append({'text': '%d alert%s waiting to be shown to you.' % (len(waiting),
                                                                        '' if len(waiting) == 1 else 's'),
                      'source': 'alerts the caps allowed and the night did not hold back'})
    else:
        lines.append({'text': 'No alert is waiting.', 'source': 'nothing the caps allowed is unsent'})
    lines.append({'text': cad['why'], 'source': cad['source']})
    if missed_rows['missed']:
        lines.append({'text': '%d publishing day%s passed with nothing published: %s.'
                              % (len(missed_rows['missed']),
                                 '' if len(missed_rows['missed']) == 1 else 's',
                                 ', '.join('%s %s' % (str(m.get('day') or '')[:3], m['date'])
                                           for m in missed_rows['missed'][:5])),
                      'source': missed_rows['source']})
    return {'ok': True, 'why': lines[0]['text'], 'lines': lines, 'platforms': platforms,
            'posts': {'count': len(posts),
                      'newest': str(posts[0].get('at') or '') if posts else ''},
            'rules': {'checkable': len(checkable), 'cannot': len(cannot),
                      'list': [{'id': r['id'], 'chapter': r['chapter'], 'version': r['version']}
                               for r in checkable]},
            'fired': [{'rule': k, 'posts': len(v)} for k, v in fired.items()],
            'waiting': waiting, 'cadence': cad, 'missed': missed_rows,
            'accepted': d.get('accepted') or []}


def _quiet_rules(sent, now):
    """Rules that fired five times in a week: they go quiet and ask whether they are written right."""
    now = now or _now()
    day = now[:10]
    try:
        y, m, dd = [int(x) for x in day.split('-')]
    except ValueError:
        return {}
    week = []
    for s in sent or []:
        at = str(s.get('at') or '')[:10]
        if not at:
            continue
        try:
            sy, sm, sd = [int(x) for x in at.split('-')]
        except ValueError:
            continue
        delta = (y - sy) * 372 + (m - sm) * 31 + (dd - sd)
        if 0 <= delta < 7:
            week.append(s)
    out = {}
    for s in week:
        for r in s.get('rules') or []:
            rid = r.get('rule') if isinstance(r, dict) else r
            out[rid] = out.get(rid, 0) + 1
    return {k: v for k, v in out.items() if v >= RULE_WEEK_CAP}


def monitor(kit=None, chapters=None, now=None, limit=20):
    """The run: check what the reader read, and keep the alerts the caps allow.

    One message per post, never twice; at most three a day; nothing in the night; a rule that fires on
    most of his posts goes quiet and asks whether it is written right. Everything held says why.
    """
    now = now or _now()
    d = _read()
    accepted = set(d.get('accepted') or [])
    sent = d.get('sent') or []
    pending = [a for a in (d.get('pending') or []) if a.get('status') == 'waiting']
    already = {s.get('post') for s in sent} | {a.get('post') for a in pending}
    quiet = _quiet_rules(sent, now)
    idx = _rule_index(kit, chapters)
    made, held = [], []
    for p in _posts()[:int(limit)]:
        key = post_key(p)
        v = [x for x in check_post(p, kit, chapters) if x['rule'] in accepted]
        if not v:
            continue
        if key in already:
            held.append({'post': key, 'why': 'this post has already been told to you once'})
            continue
        if quiet:
            before = len(v)
            v = [x for x in v if x['rule'] not in quiet]
            for rid in quiet:
                held.append({'post': key, 'rule': rid,
                             'why': 'this rule has fired %d times this week, so it has gone quiet: it '
                                    'is more likely written wrong than broken %d times' % (RULE_WEEK_CAP,
                                                                                          RULE_WEEK_CAP)})
            if not v and before:
                continue
        gate = alert_allowed(now, key)
        if not gate['ok']:
            held.append({'post': key, 'why': gate['why']})
            continue
        rules_in = []
        for x in v:
            r = idx.get(x['rule']) or {}
            rules_in.append({'rule': x['rule'], 'says': x['says'], 'evidence': x['evidence'],
                             'words': r.get('words') or '', 'chapter': r.get('chapter') or '',
                             'version': r.get('version') or 0})
        made.append({'id': 'al-%s' % key[-24:].replace('|', '-').replace(' ', '-').lower(),
                     'at': now, 'post': key, 'platform': str(p.get('platform') or ''),
                     'url': str(p.get('url') or p.get('page') or ''),
                     'image': str(p.get('image') or ''),
                     'text': str(p.get('text') or '')[:300],
                     'rules': rules_in, 'status': 'waiting'})
    if made:
        d = _read()
        d['pending'] = [a for a in (d.get('pending') or []) if a.get('status') == 'waiting'] + made
        d['ran_at'] = now
        _write(d)
    return {'ok': True, 'alerts': made, 'held': held, 'count': len(made),
            'why': ('%d alert%s waiting, %d held back.' % (len(made), '' if len(made) == 1 else 's',
                                                           len(held)))
            if (made or held) else 'Nothing to tell you: no accepted rule fired on a post you have not '
                                   'already been told about.'}


def deliver(ids=None, now=None):
    """The window showed these alerts, so they are no longer waiting, and they count against the caps."""
    now = now or _now()
    d = _read()
    ids = [str(x) for x in (ids or [])]
    keep, sent_now = [], []
    for a in d.get('pending') or []:
        if a.get('status') != 'waiting':
            keep.append(a)
            continue
        if ids and a.get('id') not in ids:
            keep.append(a)
            continue
        a['status'] = 'told'
        a['told_at'] = now
        sent_now.append({'post': a.get('post'), 'at': now,
                         'rules': [r['rule'] for r in a.get('rules') or []]})
    d['pending'] = keep
    d['sent'] = (d.get('sent') or []) + sent_now
    _write(d)
    return {'ok': True, 'told': len(sent_now), 'sent': d['sent']}


def cadence(now=None):
    """The days he publishes on, and whether they are set. Until they are, the missed-day check says
    so in one line and asks for the days - it never guesses which day was a publishing day."""
    d = _read()
    c = d.get('cadence') or {}
    days = [x for x in (c.get('days') or []) if x in WEEKDAYS]
    at = str(c.get('at') or CUTOFF)
    if days:
        why = ('Publishing days: %s. A day that passes with nothing published is counted after %s.'
               % (', '.join(DAY_NAMES[x] for x in days), at))
        source = 'the days you picked in Rook'
    else:
        why = ('Publishing days: none set yet. Pick the days you publish below, and Rook counts a day '
               'that passes with nothing published after %s.' % at)
        source = 'no publishing day has been set in Rook yet'
    return {'ok': True, 'days': days, 'at': at, 'set': bool(days), 'why': why, 'source': source,
            'choices': [{'id': k, 'label': DAY_NAMES[k]} for k in WEEKDAYS]}


def set_cadence(days=None, at=None):
    """The days he publishes on. Picking them is the one step that starts the missed-day check."""
    clean = []
    for x in days or []:
        x = str(x).strip().lower()[:3]
        if x in WEEKDAYS and x not in clean:
            clean.append(x)
    d = _read()
    d['cadence'] = {'days': [k for k in WEEKDAYS if k in clean],
                    'at': str(at or (d.get('cadence') or {}).get('at') or CUTOFF),
                    'set_at': _now()}
    _write(d)
    return {'ok': True, 'cadence': cadence()}


def _dates_back(days, now=None):
    """The last N dates, oldest first, ending on the day `now` falls, as (date, weekday key)."""
    now = now or _now()
    out = []
    y, m, d = [int(x) for x in now[:10].split('-')]
    for i in range(int(days), -1, -1):
        t2 = time.localtime(time.mktime((y, m, d - i, 12, 0, 0, 0, 0, -1)))
        key = WEEKDAYS[t2.tm_wday]
        out.append((time.strftime('%Y-%m-%d', t2), key))
    return out


def missed(now=None, days=14):
    """A planned day that passed with nothing published on it, and the days already told about."""
    now = now or _now()
    cad = cadence(now)
    if not cad['days']:
        return {'ok': True, 'missed': [], 'why': cad['why'], 'source': cad['source'], 'set': False}
    dates = {str(p.get('at') or p.get('read_at') or '')[:10] for p in _posts()}
    today = now[:10]
    hour = int(now[11:13] or '12')
    cutoff_h = int(cad['at'].split(':')[0])
    d = _read()
    told = set(d.get('missed_told') or [])
    rows = []
    for date, key in _dates_back(days, now):
        if key not in cad['days']:
            continue
        if date > today:
            continue
        if date == today and hour < cutoff_h:
            continue
        if date in dates or date in told:
            continue
        rows.append({'date': date, 'day': DAY_NAMES[key],
                     'why': 'it is a %s, a day you publish on, and nothing was published' % DAY_NAMES[key]})
    return {'ok': True, 'missed': rows, 'set': True, 'at': cad['at'],
            'why': ('%d planned day%s passed with nothing published.' % (len(rows),
                                                                        '' if len(rows) == 1 else 's')
                    if rows else 'No planned publishing day passed empty.'),
            'source': 'the days you picked, against the posts Rook has read'}


def told_missed(dates=None, now=None):
    """The missed days the window showed, so the same day is never counted twice."""
    d = _read()
    have = list(d.get('missed_told') or [])
    for x in dates or []:
        if str(x) not in have:
            have.append(str(x))
    d['missed_told'] = have
    _write(d)
    return {'ok': True, 'missed_told': have}
