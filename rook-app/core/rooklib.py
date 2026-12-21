#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rook — one decision a day, from numbers.

A local web app. Python 3 standard library only, no installs, no account, no internet.
It does not make content and does not write it: it decides what to make, and why,
and prints one assignment with the numbers behind it.

    python3 rook.py       (or double-click Rook.bat)

Layout on disk, and the updater keeps them apart:
    code   studio.py · rook.py · ui/ · seed/ · VERSION · Rook.bat
    data   ~/Rakza/  (settings.json · events.jsonl · update.log · backups/)
"""
import hashlib
import json
import os
import re
import random
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.parse
import urllib.request
import zipfile

# The brand kit is imported at the top of the module. The start route asks which kit is loaded before
# it picks a branch, and an import inside one branch left the name unbound for the rest of them.
import brand_kit

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # core/ sits inside the app folder, so the app folder is one level up
APP_NAME = 'Rook'
VERSION_PATH = os.path.join(APP_DIR, 'VERSION')
UI_PATH = os.path.join(APP_DIR, 'ui', 'rook.html')
PILLARS_PATH = os.path.join(APP_DIR, 'seed', 'pillars.json')
BRAND_PATH = os.path.join(APP_DIR, 'seed', 'brand.json')
BRAND_SRC_JSON = os.path.join(APP_DIR, 'brand-src', 'brand.json')


def read_version():
    try:
        with open(VERSION_PATH, encoding='utf-8') as f:
            lines = [ln.strip() for ln in f.read().splitlines() if ln.strip()]
        return lines[0], (lines[1] if len(lines) > 1 else '')
    except Exception:  # noqa: BLE001
        return '0.0.0', ''


APP_VERSION, VERSION_NOTE = read_version()

DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), 'Rook')
OLD_DATA = os.path.join(os.path.expanduser('~'), 'Rakza')
try:
    os.makedirs(DATA_DIR, exist_ok=True)
    # الترحيل من مجلد 1.0.0. الشرط هو إن مفيش سجل، مش إن المجلد مش موجود: البرنامج بينشئ
    # مجلد البيانات قبل ما الكور يشتغل، فلو الشرط كان على وجود المجلد كان الترحيل مش بيحصل أبدًا.
    if not os.path.isfile(os.path.join(DATA_DIR, 'events.jsonl')) and os.path.isdir(OLD_DATA):
        moved = 0
        for _name in ('events.jsonl', 'settings.json', 'shelf.json', 'exceptions.jsonl'):
            _src = os.path.join(OLD_DATA, _name)
            _dst = os.path.join(DATA_DIR, _name)
            if os.path.isfile(_src) and not os.path.exists(_dst):
                shutil.copy2(_src, _dst)
                moved += 1
        if moved:
            with open(os.path.join(OLD_DATA, 'MOVED-TO-ROOK.txt'), 'w', encoding='utf-8') as f:
                f.write('Rook keeps its data in %s now. This folder is a copy from the 1.0.0 install.\n'
                        % DATA_DIR)
except Exception:  # noqa: BLE001
    DATA_DIR = os.path.join(tempfile.gettempdir(), 'Rakza')
    os.makedirs(DATA_DIR, exist_ok=True)
CONFIG_PATH = os.path.join(DATA_DIR, 'settings.json')
UPDATE_LOG = os.path.join(DATA_DIR, 'update.log')
EVENTS = os.path.join(DATA_DIR, 'events.jsonl')
BACKUPS = os.path.join(DATA_DIR, 'backups')
EXC_PATH = os.path.join(DATA_DIR, 'exceptions.jsonl')
EXC_MD = os.path.join(DATA_DIR, 'exceptions-log.md')
LOCK = threading.Lock()
CFG_LOCK = threading.Lock()

SHAPES = ['post', 'story', 'reel', 'report']
_AR = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')


def ad(x):
    """أي رقم بيتكتب في الواجهة إنجليزي، حتى لو المعرّف جاي بأرقام عربية."""
    return str(x).translate(_AR)


def say(msg):
    try:
        print(msg, flush=True)
    except Exception:  # noqa: BLE001
        print(str(msg).encode('ascii', 'replace').decode('ascii'), flush=True)


def read_json(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return default


def write_json(path, data):
    """كتابة ذرّية: ملف مؤقت، تفريغ على القرص، وبعدين استبدال. مش نص ملف أبدًا."""
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    try:
        dfd = os.open(os.path.dirname(path) or '.', os.O_DIRECTORY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except Exception:  # noqa: BLE001
        pass


def append_line(path, obj):
    """سطر واحد في سطر واحد: كتابة واحدة على ملف مفتوح بالإضافة، ومفيش تعديل في مكانه."""
    line = (json.dumps(obj, ensure_ascii=False) + '\n').encode('utf-8')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, line)
        os.fsync(fd)
    finally:
        os.close(fd)


def load_config():
    return read_json(CONFIG_PATH, {}) or {}


def save_config(upd):
    with CFG_LOCK:
        cfg = load_config()
        cfg.update(upd)
        write_json(CONFIG_PATH, cfg)
        return cfg


# ------------------------------------------------------------------ السجل
def aim_list_kit():
    """The loaded brand kit's identity, the record every derivation is stamped with."""
    import aims as aim_list
    return aim_list.kit_state((load_config() or {}).get('brand_kit'))


def log_event(**kw):
    kw['ts'] = time.strftime('%Y-%m-%d %H:%M')
    try:
        append_line(EVENTS, kw)
    except Exception:  # noqa: BLE001
        pass


def read_events(limit=5000):
    out = []
    try:
        with open(EVENTS, encoding='utf-8') as f:
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    out.append(json.loads(ln))
                except Exception:  # noqa: BLE001
                    continue
    except Exception:  # noqa: BLE001
        return []
    return out[-limit:]


def pillars_data():
    """His pillars when his kit brought any, otherwise the examples that ship with Rook, and which of
    the two it is. The screens say which; nothing here pretends the examples are his.

    The kit is where his pillars come from, and until now nothing called write_from_kit when a kit was
    loaded: the four examples were the only list that could ever appear. Now a kit that is set and
    carries pillars is written the first time the state is asked for, once, and from then on his own
    list is what the screens read."""
    import pillars as pillars_mod
    st = pillars_mod.state()
    if st.get('source') != 'his':
        kit = str(load_config().get('brand_kit') or '').strip()
        if kit and os.path.isdir(kit):
            try:
                wrote = pillars_mod.write_from_kit(kit)
            except Exception:  # noqa: BLE001
                wrote = None
            if wrote and wrote.get('ok') and (wrote.get('pillars') or wrote.get('count')):
                st = pillars_mod.state()
    return st


# ------------------------------------------------------------------ الحالة
def last_reading():
    rs = [e for e in read_events() if e.get('kind') == 'reading']
    return rs[-1] if rs else None


def state_model():
    """القراءات الخمسة من سجله هو. اللي مش متسجل بيبقى None، ومش صفر."""
    r = last_reading() or {}
    ev = [e for e in read_events() if e.get('kind') == 'piece']
    published = [e for e in ev if e.get('published')]
    per_pillar, per_shape, per_topic = {}, {}, {}
    for e in published:
        per_pillar[e.get('pillar')] = per_pillar.get(e.get('pillar'), 0) + 1
        per_shape[e.get('shape')] = per_shape.get(e.get('shape'), 0) + 1
        key = '%s/%s' % (e.get('pillar'), e.get('topic'))
        per_topic[key] = per_topic.get(key, 0) + 1
    last = None
    for e in published:
        if not last or str(e.get('ts')) > str(last):
            last = e.get('ts')
    objections = [e.get('text') for e in read_events() if e.get('kind') == 'objection' and e.get('text')]
    prs = piece_readings()

    def _latest(metric):
        rows = [x for x in prs if metric in (x.get('values') or {})]
        if not rows:
            return None
        newest = max(rows, key=lambda x: (x.get('date') or '', x.get('checked') or ''))
        return {'n': len(rows), 'value': newest['values'][metric],
                'date': newest.get('date') or ''}

    return {
        'has_readings': bool(r),
        'strangers': r.get('strangers'),
        'repeats': r.get('repeats'),
        'objections': len(objections),
        'last_objections': objections[-3:][::-1],
        'published_total': len(published),
        'per_pillar': per_pillar,
        'per_shape': per_shape,
        'per_topic': per_topic,
        'last_published': last,
        'readings_total': len(prs),
        'reach': _latest('reach'),
        'engagement': _latest('engagement'),
    }


def _fig(v):
    """A number as it is read off the record: ASCII digits, comma above a thousand."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    return format(int(f), ',') if f == int(f) else ('%g' % f)


def _numbers_note(st):
    """The one line about published, reach and engagement. A reading that is in the
    record is named with its count and its newest date; only a metric that no reading
    carries is called unknown, and then the record is the reason."""
    n = st.get('published_total') or 0
    reach = st.get('reach')
    eng = st.get('engagement')
    items = [{'what': 'published', 'value': n,
              'source': 'your record: %d published pieces' % n}]
    if not reach and not eng:
        items.append({'what': 'reach and engagement', 'value': 'unknown',
                      'source': 'your record: no reading carries them yet'})
        return ('%d published · reach unknown · engagement unknown' % n), _basis(*items)
    parts = ['%d published' % n]
    if reach:
        parts.append('reach in %d readings, newest %s on %s'
                     % (reach['n'], _fig(reach['value']), reach['date']))
        items.append({'what': 'reach', 'value': _fig(reach['value']),
                      'source': 'your record: %d readings carry reach, newest %s'
                                % (reach['n'], reach['date'])})
    else:
        parts.append('reach unknown')
        items.append({'what': 'reach', 'value': 'unknown',
                      'source': 'your record: no reading carries reach yet'})
    if eng:
        parts.append('engagement in %d readings, newest %s on %s'
                     % (eng['n'], _fig(eng['value']), eng['date']))
        items.append({'what': 'engagement', 'value': _fig(eng['value']),
                      'source': 'your record: %d readings carry engagement, newest %s'
                                % (eng['n'], eng['date'])})
    else:
        parts.append('engagement unknown')
        items.append({'what': 'engagement', 'value': 'unknown',
                      'source': 'your record: no reading carries engagement yet'})
    return ' · '.join(parts), _basis(*items)


def _numbers_line(base, st):
    text, b = _numbers_note(st)
    _line(base, 'numbers_note', text, b)


DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
PIPE = ['idea', 'brief', 'capture', 'edit', 'caption and language check', 'review',
        'schedule', 'publish check', 'reply']
# صندوق الوقت بيتحسب على مرحلة البزنس، مش جدول واحد. الأمثلة اللي في الكتاب بس هي اللي متعبّية.
# مفيش أرقام هنا: الكتاب مبيقولش كام ساعة لكل مرحلة، فالخانة بتفضل فاضية لحد ما هو يملاها.
BOX_DEFAULTS = {}


def month_key(ts=None):
    t = time.localtime() if ts is None else ts
    return time.strftime('%Y-%m', t)


def months():
    return load_config().get('months') or {}


def current_month():
    key = month_key()
    m = months().get(key) or {}
    return {'key': key, 'theme': m.get('theme') or '',
            'topics': m.get('topics') or []}


def topic_by_id(tid):
    for m in months().values():
        for t in m.get('topics') or []:
            if t.get('id') == tid:
                return t
    for p in pillars_data().get('pillars') or []:
        for t in p.get('topics') or []:
            if t.get('id') == tid:
                return {'id': t['id'], 'title': t.get('title', ''), 'pillar': p['id']}
    return None


# Ch 238 §4: الحاجات اللي الكتاب بيقولها عن بلوك الرد، بنصها.
REPLY_SOURCE = 'book Ch 238 §4'
REPLY_QUOTE = ('Each publish slot is followed by a reply block, a short fixed period when someone '
               'answers comments and messages.')
REPLY_WHY = ('Replies from the first hours often decide whether a conversation starts, and a reply '
             'block makes sure someone is at the keyboard.')
REPLY_MISTAKE = 'No reply block. The post goes out and nobody stays to answer.'


SHELF_PATH = os.path.join(DATA_DIR, 'shelf.json')


API_PATHS = ('/doc/', '/docs/', '/api/', '/documentation/', 'bots/api')
ADS_PATHS = ('ads-guide', '/business/', 'businesshelp.')
API_HOSTS = ('developers.', 'core.telegram.org')


def url_flags(url):
    """الراية من اللينك نفسه: صفحة مطوّرين أو إعلانات بتاخد رايتها لوحدها، صفحة مساعدة لأ."""
    u = str(url or '').lower()
    host = u.split('//')[-1].split('/')[0] if '//' in u else u.split('/')[0]
    if any(x in u for x in ADS_PATHS):
        return ['ads only']
    if any(host.startswith(h) for h in API_HOSTS) or any(x in u for x in API_PATHS):
        return ['api only']
    return []


def _shelf_seed():
    """الرف بيفتح بالحاجة الحقيقية الوحيدة اللي عندنا: صفحات المنصات نفسها، بتاريخها."""
    out = []
    for s_ in platform_specs():
        if not s_.get('spec_source'):
            continue
        fields = [f for f in (s_.get('fields') or {}).values()
                  if f.get('value') not in (None, '') and f.get('quote')]
        if not fields:
            continue
        clean = [f for f in fields if not (f.get('flags') or [])]
        pick = (clean or sorted(fields, key=lambda f: len(f.get('flags') or [])))[0]
        url = pick.get('source') or ''
        flags = list(pick.get('flags') or [])
        for f in url_flags(url):
            if f not in flags:
                flags.append(f)
        out.append({
            'id': 'platform-%s' % s_['id'],
            'kind': 'platform source',
            'title': '%s, as the platform publishes it' % s_.get('name'),
            'claim': '',
            'quote': (pick.get('quote') or pick.get('note') or '')[:400],
            'url': url,
            'date': pick.get('checked') or s_.get('spec_read') or '',
            'flags': flags,
            'values': len(fields),
            'test': None,
            'added': s_.get('spec_read') or '',
        })
    return out


def judge_claim(c, st=None):
    """الحكم من سجله هو. مش بيتحدد بإيد، ومش بيتحدد مني."""
    if c.get('kind') == 'platform source':
        return ('a dated platform source',
                'read from the platform\'s own page on %s; it is a fact with a date, not a claim'
                % (c.get('date') or 'an unrecorded date'))
    test = c.get('test') or {}
    st = st or state_model()
    kind = test.get('kind')
    if not kind:
        return ('too early to tell', 'no test in his record can settle this yet')
    if kind == 'pieces_at_least':
        n = st.get('published_total') or 0
        if n >= int(test.get('n') or 0):
            return ('confirmed', '%d published pieces, and the claim asks for %d'
                    % (n, int(test.get('n') or 0)))
        return ('too early to tell', '%d published pieces so far, and the claim asks for %d'
                % (n, int(test.get('n') or 0)))
    if kind == 'objection_repeats':
        counts = {}
        for e in read_events():
            if e.get('kind') == 'objection' and e.get('text'):
                counts[e['text']] = counts.get(e['text'], 0) + 1
        top = max(counts.values()) if counts else 0
        if top >= 2:
            return ('confirmed', 'the same objection has come back %d times' % top)
        return ('too early to tell', 'no objection has come back twice yet')
    return ('too early to tell', 'the test %r is not one this build can run' % kind)


def shelf():
    """الرف: ادعاءات بمصدرها ونصها، وحكمها من السجل. اللي سجله ناقضه بيتشال وبيتسجل إنه اتشال."""
    data = read_json(SHELF_PATH, None)
    if not isinstance(data, dict) or not data.get('entries'):
        data = {'entries': _shelf_seed(), 'dropped': [], 'seeded': time.strftime('%Y-%m-%d')}
        write_json(SHELF_PATH, data)
    st = state_model()
    live, dropped = [], list(data.get('dropped') or [])
    for c in data['entries']:
        verdict, why = judge_claim(c, st)
        if verdict == 'contradicted':
            dropped.append({'id': c.get('id'), 'title': c.get('title'), 'why': why,
                            'at': time.strftime('%Y-%m-%d %H:%M')})
            continue
        row = dict(c)
        row['verdict'] = verdict
        row['why'] = why
        live.append(row)
    if len(dropped) != len(data.get('dropped') or []):
        data['dropped'] = dropped
        data['entries'] = [c for c in data['entries'] if c.get('id') not in
                           [d['id'] for d in dropped]]
        write_json(SHELF_PATH, data)
        log_event(kind='shelf_drop', n=len(dropped))
    return {'entries': live, 'dropped': dropped,
            'note': ('Sources, not opinions. A claim enters with the sentence it came from, and its '
                     'verdict is read from your record, never set by hand. An entry taken from an '
                     'ads or developer page carries that flag beside its quote.')}


def add_claim(title, url, date, quote, claim, test=None):
    """ادعاء من غير جملة منقولة مبيخشش: النقل بالمعنى هو اللي بيحصل فيه الاختراع."""
    title = str(title or '').strip()
    url = str(url or '').strip()
    date = str(date or '').strip()
    quote = str(quote or '').strip()
    if not title or not url or not quote:
        return {'ok': False, 'message': 'A claim needs a title, the page it came from, and the '
                                        'sentence you took it from. A paraphrase is not enough.'}
    if not re.match(r'^\d{4}-\d{2}-\d{2}$', date):
        return {'ok': False, 'message': 'The date you read it, as YYYY-MM-DD.'}
    # a number with no origin does not get stored: it is the one thing that would make the tool
    # look as if it invents numbers
    origin = str(origin or 'typed by him').strip()
    if origin not in ORIGINS:
        return {'ok': False, 'message': 'Every number says where it came from: ' + ', '.join(ORIGINS) + '.'}
    data = read_json(SHELF_PATH, {}) or {'entries': _shelf_seed(), 'dropped': []}
    entry = {'id': 'claim-%s' % secrets.token_hex(4), 'kind': 'claim', 'title': title,
             'claim': str(claim or '').strip(), 'quote': quote[:600], 'url': url, 'date': date,
             'test': test if isinstance(test, dict) else None,
             'added': time.strftime('%Y-%m-%d %H:%M')}
    data.setdefault('entries', []).append(entry)
    write_json(SHELF_PATH, data)
    log_event(kind='shelf_add', title=title, url=url)
    return {'ok': True, 'shelf': shelf()}


# الأجهزة بكلامه هو، من 12 ديسمبر: «عين وإيد وعقل وذاكرة وقدامين وجسد ودماء وأعصاب
# وشرايين وأعضاء». كل قسم في التطبيق بيقول هو تبع أنهي جهاز، وحالته بصراحة.
# The name beside every state is English. His words above stay as the record of where the ten names
# come from; the app never speaks Arabic, and these ten are printed on all nine screens. 17 Dec, on
# his report of an Arabic section label on Today. tools/screen_language.py holds the rule.
ORGANS = [
    ('eye', 'Eye', 'half built',
     'reads his own platforms inside the window he signs in to: the post lists and the numbers on '
     'their analytics pages. The comments and anything behind a second check are not read'),
    ('mind', 'Mind', 'built', 'Burhan judges the number'),
    ('memory', 'Memory', 'built', "his own record, on this machine"),
    ('hand', 'Hand', 'half built', 'the piece and the prompt'),
    ('soul', 'Soul', 'half built',
     'brand.json is read here and by the approval gate; the rest of the brand bundle is still outside Rook'),
    ('blood', 'Blood', 'typed in by hand', 'the data moving between the organs'),
    ('nerves', 'Nerves', 'not built', "no organ reads another organ's data yet"),
    ('arteries', 'Arteries', 'built', 'the updater'),
    ('feet', 'Feet', 'half built', 'the message sends; the tool does not run its day alone'),
    ('body', 'Body', 'built', 'the same app on the phone'),
]


def organs_state():
    return {'map': {key: {'name': name, 'state': state, 'note': note}
                    for key, name, state, note in ORGANS},
            'list': [{'key': key, 'name': name, 'state': state, 'note': note}
                     for key, name, state, note in ORGANS]}


JUDGE_METRICS = ('reach', 'engagement')          # اللي القسم بيحكم عليه
READING_METRICS = ('reach', 'engagement', 'likes', 'comments', 'shares', 'saves')


def piece_readings():
    """قراية واحدة لكل قطعة لكل منصة: الأرقام اللي اتقريت فعلًا، بتاريخها ومصدرها.

    قراية تانية لنفس القطعة على نفس المنصة بتحل مكان اللي قبلها، مش بتتضاف عليها،
    عشان القطعة متتحسبش مرتين في السلسلة.
    """
    kept = {}
    for e in read_events():
        if e.get('kind') != 'piece_reading':
            continue
        vals = {k: e.get(k) for k in READING_METRICS if e.get(k) not in (None, '')}
        if not vals:
            continue
        row = {'pid': e.get('pid'), 'platform': e.get('platform'),
               'date': str(e.get('date') or e.get('ts') or '')[:10],
               'values': vals, 'source': e.get('source') or '',
               'checked': str(e.get('ts') or '')}
        key = (row['pid'], row['platform'])
        old = kept.get(key)
        if old is None or (row['date'], row['checked']) >= (old['date'], old['checked']):
            kept[key] = row
    return list(kept.values())


def judge_records(platform=None):
    """سجلات المحرك من سجله هو: قطعة واحدة = سطر واحد، والمنصة هي اللي بتنفصل، مش بتتجمع."""
    pieces = {}
    for e in read_events():
        if e.get('kind') == 'piece' and e.get('published') and e.get('pid'):
            pieces[e['pid']] = {'platform': e.get('platform') or '', 'date': str(e.get('ts') or '')[:10]}
    recs = []
    for r in piece_readings():
        if platform and r['platform'] != platform:
            continue
        recs.append({'date': r['date'], 'platform': r['platform'], 'values': r['values'],
                     'pid': r['pid'], 'source': r['source']})
    recs.sort(key=lambda x: (x['platform'], x['date']))
    return recs


ENGINE_DIR = os.path.join(APP_DIR, 'burhan-engine')
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)


def judge_engine():
    """المحرك واحد. لو مش في البيلد، القسم بيقول كده ومبيكدبش."""
    try:
        import burhan_engine
        return burhan_engine, ''
    except Exception as e:  # noqa: BLE001
        return None, ('The judgment engine is not in this build (%s). Nothing here is '
                      'guessed in its place.' % type(e).__name__)


def judge_section():
    recs = judge_records()
    by_platform = {}
    for r in recs:
        by_platform.setdefault(r['platform'] or 'unknown', []).append(r)
    eng, why = judge_engine()
    out = {'ok': True, 'records': len(recs), 'engine': bool(eng), 'why': why,
           'platforms': [{'platform': k, 'records': len(v),
                          'first': v[0]['date'], 'last': v[-1]['date'],
                          'metrics': sorted({m for r in v for m in r['values']})}
                         for k, v in sorted(by_platform.items())],
           'readings': len(piece_readings()), 'pieces': []}
    reads = {}
    for r in piece_readings():
        reads[r['pid']] = r
    for e in read_events():
        if e.get('kind') != 'piece' or not e.get('published'):
            continue
        t = topic_by_id(e.get('topic')) or {}
        r = reads.get(e.get('pid'))
        out['pieces'].append({
            'pid': e.get('pid'), 'date': str(e.get('ts') or '')[:10],
            'topic': t.get('title') or e.get('topic') or '',
            'platform': (r or {}).get('platform') or e.get('platform') or '',
            'read': ({'values': r['values'], 'source': r['source'], 'date': r['date']} if r else None),
        })
    out['pieces'].sort(key=lambda x: x['date'], reverse=True)
    out['pieces'] = out['pieces'][:20]
    out['engine_version'] = getattr(eng, 'VERSION', '') if eng else ''
    if eng:
        try:
            out['judgment'] = eng.judge(recs, settings={'alpha': 0.05, 'power': 0.8},
                                       metrics=list(JUDGE_METRICS))
        except Exception as e:  # noqa: BLE001
            # رفض المحرك بيتقال بكلام المحرك نفسه، مش بكلامي
            out['refusal'] = str(e)
    return out


ORIGINS = ('typed by him', 'imported', 'measured')


def add_piece_reading(pid, platform, reach, engagement, source, date,
                      likes=None, comments=None, shares=None, saves=None, origin=None):
    """الأرقام بتتكتب بس لو معاها الصفحة اللي اتقريت منها والتاريخ."""
    pid = str(pid or '').strip()
    platform = str(platform or '').strip()
    source = str(source or '').strip()
    date = str(date or '').strip() or time.strftime('%Y-%m-%d')
    if not pid or not platform:
        return {'ok': False, 'message': 'A reading needs the piece and the platform.'}
    if not source:
        return {'ok': False, 'message': 'A reading needs the page it was read from. A number with '
                                        'no page is not a reading.'}
    if not re.match(r'^\d{4}-\d{2}-\d{2}$', date):
        return {'ok': False, 'message': 'The date you read it, as YYYY-MM-DD.'}
    # a number with no origin does not get stored: it is the one thing that would make the tool
    # look as if it invents numbers
    origin = str(origin or 'typed by him').strip()
    if origin not in ORIGINS:
        return {'ok': False, 'message': 'Every number says where it came from: ' + ', '.join(ORIGINS) + '.'}
    vals = {}
    for k, v in (('reach', reach), ('engagement', engagement),
                 ('likes', likes), ('comments', comments),
                 ('shares', shares), ('saves', saves)):
        if v in (None, ''):
            continue
        try:
            num = float(v)
        except Exception:  # noqa: BLE001
            return {'ok': False, 'message': 'The %s has to be a number.' % k}
        if num < 0:
            return {'ok': False, 'message': 'The %s cannot be below zero.' % k}
        vals[k] = num
    if not vals:
        return {'ok': False, 'message': 'Put in at least one number, or there is nothing to judge.'}
    log_event(kind='piece_reading', pid=pid, platform=platform, source=source, date=date,
              origin=origin, **vals)
    return {'ok': True, 'section': judge_section()}


def watch_state():
    """What the tool can watch with no accounts: his record, the kit, the bank's licences, and the
    platform pages going past the day they were read. It says nothing about his platforms' numbers,
    because it cannot see them and a greyed promise is still a promise."""
    out = {'ok': True, 'watch': [], 'why': 'Nothing here reads a platform. These are the four things '
           'this build can see on its own.'}
    # 1. the record
    ev = read_events()
    pieces = [e for e in ev if e.get('kind') == 'piece']
    out['watch'].append({'what': 'the record', 'seen': '%d pieces logged' % len(pieces),
                         'state': 'holding' if pieces else 'empty'})
    # 2. the kit
    b = brand()
    out['watch'].append({'what': 'the kit', 'seen': ('brand.json read, %d rules' % len(b.get('rules') or []))
                         if b.get('ok') else ('the kit could not be read: %s' % (b.get('why') or '')),
                         'state': 'holding' if b.get('ok') else 'broken'})
    # 3. the bank's licences
    try:
        import bank as _bank
        items = _bank.load()['items']
        stale = [x for x in items if not x.get('date')]
        out['watch'].append({'what': 'the bank', 'seen': '%d items, %d with no date' % (len(items), len(stale)),
                             'state': 'needs him' if stale else 'holding'})
    except Exception as e:  # noqa: BLE001
        out['watch'].append({'what': 'the bank', 'seen': 'could not be read: %s' % e, 'state': 'broken'})
    # 4. the platform pages against the day they were read
    old = []
    for spec in platform_specs():
        chk = str(spec.get('checked') or spec.get('spec_read') or '')
        if chk and chk < time.strftime('%Y-%m-%d', time.localtime(time.time() - 30 * 86400)):
            old.append(spec.get('name') or spec.get('id'))
    out['watch'].append({'what': 'the platform pages',
                         'seen': ('%d past 30 days: %s' % (len(old), ', '.join(old[:4]))) if old
                         else 'all read inside the last 30 days',
                         'state': 'needs a read' if old else 'holding'})
    return out


def reply_block_state():
    """بلوك الرد: بعد النشر على طول، وطوله هو اللي يحدده. الكتاب مبيقولش طول."""
    ev = read_events()
    today = time.strftime('%Y-%m-%d')
    blocks = [e for e in ev if e.get('kind') == 'reply_block']
    today_blocks = [e for e in blocks if str(e.get('ts') or '').startswith(today)]
    pub = [e for e in ev if e.get('kind') == 'piece' and e.get('published')
           and str(e.get('ts') or '').startswith(today)]
    cfg = load_config()
    last = blocks[-1] if blocks else None
    return {'minutes': cfg.get('reply_minutes'), 'today': len(today_blocks),
            'last_ts': (last or {}).get('ts'), 'last_minutes': (last or {}).get('minutes'),
            'published_today': len(pub), 'quote': REPLY_QUOTE, 'why': REPLY_WHY,
            'mistake': REPLY_MISTAKE, 'source': REPLY_SOURCE}


def box_for(biz_stage, stage):
    boxes = (load_config().get('boxes') or {}).get(biz_stage) or BOX_DEFAULTS.get(biz_stage) or {}
    return boxes.get(stage)


def pipeline_state(biz_stage):
    """القطع في النهر: فين كل واحدة، ومين ماسكها، وقد إيه في نفس المرحلة."""
    ev = [e for e in read_events() if e.get('kind') in ('piece', 'stage')]
    pieces = {}
    order = []
    for e in ev:
        pid = e.get('pid')
        if not pid:
            continue
        if pid not in pieces:
            pieces[pid] = {'pid': pid, 'topic': e.get('topic'), 'format': e.get('format'),
                           'identity': e.get('identity') or 'personal', 'stage': 'idea',
                           'entered': e.get('ts')}
            order.append(pid)
        if e.get('kind') == 'stage':
            pieces[pid]['stage'] = e.get('stage')
            pieces[pid]['entered'] = e.get('ts')
    out = []
    now = time.time()
    for pid in order:
        pc = pieces[pid]
        box = box_for(biz_stage, pc['stage'])
        age_h = None
        try:
            age_h = round((now - time.mktime(time.strptime(pc['entered'], '%Y-%m-%d %H:%M'))) / 3600, 1)
        except Exception:  # noqa: BLE001
            pass
        stuck = bool(box is not None and age_h is not None and age_h > box)
        tt = topic_by_id(pc['topic']) or {}
        out.append({'pid': pid, 'topic': tt.get('title') or pc['topic'], 'format': pc['format'],
                    'identity': pc['identity'], 'stage': pc['stage'],
                    'age_hours': age_h, 'box_hours': box, 'stuck': stuck,
                    'waiting_on': ('a decision' if pc['stage'] in ('review', 'schedule') else 'work')
                    if stuck else None})
    return out


def pillar_label(pid):
    """اسم البيلار في كل حتة: الرقم بس، مكتوب إنجليزي."""
    return ad(pid)


def pillar_ids():
    return [p['id'] for p in pillars_data().get('pillars') or []]


def planned_mix(ids=None):
    """الخطة: هو اللي كاتباها، وإلا قسمة متساوية كبداية من الأداة نفسها، ومعلّمة إنها كده."""
    ids = ids or pillar_ids()
    if not ids:
        return {}, False
    pm = load_config().get('planned_mix') or {}
    given = {}
    for k, v in pm.items():
        if k not in ids:
            continue
        try:
            f = float(v)
        except Exception:  # noqa: BLE001
            continue
        if f > 0:
            given[k] = f
    total = sum(given.values())
    if given and total > 0:
        return {k: round(v / total * 100.0, 1) for k, v in given.items()}, False
    equal = round(100.0 / len(ids), 1)
    return {i: equal for i in ids}, True


def week_state():
    """الأسبوع من إعداداته: السعة، والإيقاع، والخطة، والفجوة."""
    cfg = load_config()
    cap = cfg.get('capacity_hours')
    per = cfg.get('hours_per_piece')
    setup = cfg.get('setup_minutes')
    buf = cfg.get('buffer_pct')
    cadence = None
    arithmetic = ''
    zeroed = []
    if cap and per and float(per) > 0:
        # معادلة الكتاب (Ch 238 §2): ((ساعات × 60 ÷ (1 + البفر)) − الإعداد) ÷ دقايق القطعة
        hours = float(cap)
        per_min = float(per) * 60.0
        setup_min = float(setup) if setup not in (None, '') else 0.0
        buf_f = (float(buf) / 100.0) if buf not in (None, '') else 0.0
        if setup in (None, ''):
            zeroed.append('setup')
        if buf in (None, ''):
            zeroed.append('buffer')
        usable = (hours * 60.0) / (1.0 + buf_f)
        after = usable - setup_min
        cadence = int(after // per_min) if after > 0 else 0
        arithmetic = ('%g hours × 60 ÷ %g = %g minutes · minus %g setup = %g · ÷ %g minutes a '
                      'piece = %g, so %d a week'
                      % (hours, 1 + buf_f, usable, setup_min, after, per_min,
                         (after / per_min) if per_min else 0, cadence))
    rhythm = cfg.get('rhythm') or []
    planned = cfg.get('planned_mix') or {}
    st = state_model()
    total = st['published_total'] or 0
    gaps = []
    for pid, share in planned.items():
        actual = (st['per_pillar'].get(pid, 0) / total * 100) if total else 0.0
        gaps.append({'pillar': pid, 'planned': float(share), 'actual': round(actual, 1),
                     'gap': round(actual - float(share), 1)})
    today = time.localtime().tm_wday
    known = pillar_ids()
    for r in rhythm:
        t = topic_by_id(r.get('topic')) if r.get('topic') else None
        r['topic_title'] = (t or {}).get('title', '')
        pid = (t or {}).get('pillar') or r.get('pillar') or ''
        r['pillar'] = pid if pid in known else ''
        r['pillar_label'] = pillar_label(r['pillar']) if r['pillar'] else ''
    slot = next((r for r in rhythm if r.get('day') == today), None)
    # the mix is printed row by row, so the id on each row is written the way the interface writes
    # numbers. The stored id is untouched: ad() is a label, and the config keeps his ids as they are.
    return {'capacity_hours': cap, 'hours_per_piece': per, 'setup_minutes': setup,
            'buffer_pct': buf, 'zeroed': zeroed, 'cadence': cadence,
            'arithmetic': arithmetic, 'rhythm': rhythm,
            'planned_mix': {ad(k): v for k, v in planned.items()},
            'gaps': [dict(g, pillar=ad(g['pillar'])) for g in gaps],
            'today_slot': slot, 'days': DAYS,
            'has_rhythm': bool(rhythm)}


def stage_word_for(strangers, repeats):
    if strangers == 0 or repeats == 0:
        return 'Launch'
    return 'Growth'


# المصادر الأربعة، بأسمائها. مفيش مصدر تاني، واللي مبيقولش هو من مين مبيظهرش.
ROLE_BRAND = 'the brand file'
ROLE_BOOK = 'the book'
ROLE_PLATFORM = 'the platforms'
ROLE_RECORD = 'his record'
ROLE_TOOL = 'this tool'
ROLES = (ROLE_BRAND, ROLE_BOOK, ROLE_PLATFORM, ROLE_RECORD, ROLE_TOOL)


def _role_for(src):
    """الدور من كلام المصدر نفسه، عشان كل سطر يقول هو جاي من مين."""
    t = str(src or '')
    if t.startswith('book ') or 'from the book' in t:
        return ROLE_BOOK
    if 'brand.json' in t or 'brand-src' in t:
        return ROLE_BRAND
    if t.startswith('platforms/') or 'own page' in t:
        return ROLE_PLATFORM
    if 'written for this tool' in t or t.startswith('a rule of this tool') or 'this build' in t:
        return ROLE_TOOL
    if 'your record' in t or 'your settings' in t or 'the rhythm you set' in t:
        return ROLE_RECORD
    return ''


def _basis(*items, **kw):
    """أساس السطر: كل حاجة بقيمة ومصدرها. اللي مالهاش مصدر بتتشال."""
    out = []
    for i in items:
        if not isinstance(i, dict):
            continue
        what = str(i.get('what') or '').strip()
        src = str(i.get('source') or '').strip()
        role = str(i.get('role') or '').strip() or _role_for(src)
        if role not in ROLES:
            role = ''
        if not what or not src or not role:
            continue
        out.append({'role': role, 'what': what, 'value': i.get('value'), 'source': src})
    return {'items': out, 'thin': bool(kw.get('thin')), 'warn': str(kw.get('warn') or '')}


def _line(base, key, text, basis):
    """سطر من غير أساس مبيظهرش خالص. اللي مالوش قراية ولا قاعدة ولا سجل رأي، والكارت مش بيشيل آراء."""
    items = (basis or {}).get('items') or []
    if not text or not items:
        base[key] = ''
        base['trace'][key] = {'items': [], 'thin': False, 'warn': '', 'dropped': True}
        return ''
    base[key] = text
    base['trace'][key] = {'items': items, 'thin': bool((basis or {}).get('thin')),
                          'warn': (basis or {}).get('warn') or '', 'dropped': False}
    return text


def decide():
    """القرار من خريطة المرحلة، مش من عدد المنشور. أول فرع حقيقي بيكسب، وكل سطر معاه أساسه."""
    st = state_model()
    pillars = pillars_data().get('pillars') or []
    ids = [p['id'] for p in pillars]
    names = {p['id']: p.get('title') or '' for p in pillars}
    mix, mix_is_default = planned_mix(ids)
    total_pub = st['published_total'] or 0
    gaps = {}
    for i in ids:
        actual = (st['per_pillar'].get(i, 0) / total_pub * 100.0) if total_pub else 0.0
        gaps[i] = round(actual - mix.get(i, 0.0), 1)
    strangers = st['strangers']
    repeats = st['repeats']
    reading_ev = last_reading() or {}
    has_reading = strangers is not None and repeats is not None
    rec_src = ('your record: the reading you entered on %s' % reading_ev.get('ts')
               if reading_ev else 'your record: no reading entered yet')
    customers = (strangers or 0) + (repeats or 0)
    hypothesis = has_reading and customers < 100

    wk = week_state()
    slot = wk['today_slot']
    pipe = pipeline_state(stage_word_for(strangers or 0, repeats or 0))
    base = {
        'ok': True,
        'trace': {},
        'slot': ({'day': DAYS[slot.get('day', 0)] if slot.get('day') is not None else '',
                  'pillar': slot.get('pillar'), 'format': slot.get('format'),
                  'time': slot.get('time'), 'reactive': bool(slot.get('reactive')),
                  'topic_title': slot.get('topic_title') or '',
                  'pillar_label': slot.get('pillar_label') or '',
                  'reply': slot.get('reply')} if slot else None),
        'has_rhythm': wk['has_rhythm'],
        # every key and every id below is a label the screen prints, so it carries Latin digits.
        # The ids in seed/pillars.json, in the config and in his record stay exactly as they are.
        'mix': ({'planned': {ad(k): v for k, v in mix.items()}, 'is_default': mix_is_default,
                 'gaps': {ad(k): v for k, v in gaps.items()},
                 'labels': {ad(i): pillar_label(i) for i in ids},
                 'titles': {ad(i): names.get(i, '') for i in ids}} if ids else {}),
        'week': {'cadence': wk['cadence'], 'arithmetic': wk['arithmetic'],
                 'gaps': wk['gaps']},
        'pipeline': pipe,
        'month': current_month(),
        'readings': {'strangers': st['strangers'], 'repeats': st['repeats'],
                     'objections': st['objections'], 'pieces': st['published_total']},
        'hypothesis': hypothesis,
        'has_readings': st['has_readings'],
        'unknown': ['reach', 'engagement'],
        'numbers': {
            'published_total': st['published_total'],
            'per_pillar': [{'pillar': ad(i), 'title': names.get(i, ''),
                            'n': st['per_pillar'].get(i, 0)} for i in ids],
            'per_shape': [{'shape': sh, 'n': st['per_shape'].get(sh, 0)} for sh in SHAPES],
            'last_published': st['last_published'],
        },
    }

    # ---- بلوك الوقت: من إعداداته هو، والحساب ظاهر
    if slot:
        parts = [{'what': 'the rhythm row',
                  'value': '%s · pillar %s · %s' % (DAYS[slot.get('day', 0)] if slot.get('day') is not None else '',
                                                    slot.get('pillar_label') or 'none',
                                                    slot.get('time') or 'no time'),
                  'source': 'the rhythm you set, in your settings'},
                 {'what': 'the rhythm itself',
                  'value': 'a fixed assignment of pillar, format and time slot to the days of '
                           'the week',
                  'source': 'book Ch 238 §4'}]
        if wk.get('arithmetic'):
            parts.insert(0, {'what': 'the cadence arithmetic', 'value': wk['arithmetic'],
                             'source': 'book Ch 238 §2: ((weekly hours × 60 ÷ (1 + buffer)) '
                                       'minus setup) divided by minutes a piece'})
            parts.insert(0, {'what': 'capacity hours', 'value': wk.get('capacity_hours'),
                             'source': 'your settings (capacity_hours)'})
            parts.insert(1, {'what': 'hours a piece', 'value': wk.get('hours_per_piece'),
                             'source': 'your settings (hours_per_piece)'})
            parts.insert(2, {'what': 'setup minutes', 'value': wk.get('setup_minutes') or 0,
                             'source': 'your settings (setup_minutes)%s'
                                       % (' · not set, counted as zero'
                                          if 'setup' in (wk.get('zeroed') or []) else '')})
            parts.insert(3, {'what': 'buffer', 'value': '%s%%' % (wk.get('buffer_pct') or 0),
                             'source': 'your settings (buffer_pct)%s'
                                       % (' · not set, counted as zero'
                                          if 'buffer' in (wk.get('zeroed') or []) else '')})
        base['trace']['slot'] = {'items': _basis(*parts)['items'], 'thin': False, 'warn': '',
                                 'dropped': False}
    else:
        base['trace']['slot'] = {
            'items': _basis({'what': 'the rhythm', 'value': 'none set yet',
                             'source': 'your settings: no rhythm rows yet'})['items'],
            'thin': False, 'warn': '', 'dropped': False}

    # ---- مفيش قراية: مفيش مرحلة، ومفيش شغل النهارده غير إنه يسجّل القراية
    if not has_reading:
        b = _basis(
            {'what': 'strangers who bought', 'value': 'not recorded', 'source': rec_src},
            {'what': 'repeat buyers', 'value': 'not recorded', 'source': rec_src},
            {'what': 'the rule', 'value': 'the stage is read from readings taken from your own '
                                          'records, not from a feeling',
             'source': 'book Ch 47 §2'})
        base['stage'] = 'Not set'
        _line(base, 'stage', 'Not set', b)
        _line(base, 'item', 'Record two numbers: how many strangers have bought, and how many of '
                            'them bought again.', b)
        _line(base, 'duty', 'Every line on this card is decided from your record. With no reading '
                            'in it there is no stage to set and no work to choose.', b)
        if reading_ev:
            missing = [w for w, v in (('strangers who bought', strangers),
                                      ('repeat buyers', repeats)) if v is None]
            _line(base, 'why', 'The reading entered on %s does not carry %s, so the stage cannot '
                               'be decided on it.' % (reading_ev.get('ts'), ' or '.join(missing)), b)
        else:
            _line(base, 'why', 'No reading has been entered yet, so the stage cannot be decided.', b)
        _line(base, 'reading', 'strangers bought: %s · repeat buyers: %s · '
                               'objections recorded: %d · pieces: %d'
              % ('not recorded' if strangers is None else strangers,
                 'not recorded' if repeats is None else repeats,
                 st['objections'], st['published_total']),
              _basis({'what': 'objections recorded', 'value': st['objections'],
                      'source': 'your record: %d objection lines' % st['objections']},
                     {'what': 'pieces', 'value': st['published_total'],
                      'source': 'your record: %d published pieces' % st['published_total']}))
        base.update({'shape': None, 'pillar': None, 'topic': None, 'topic_title': '',
                     'topic_desc': '', 'is_content': False, 'hypothesis_note': ''})
        _numbers_line(base, st)
        return base

    stage_rule = {'what': 'the rule that sets the stage',
                  'value': 'people outside your circle must buy again without being chased, '
                           'or the stage is launch',
                  'source': 'book Ch 47 §3, the second question of the decision map'}
    readings_basis = _basis(
        {'what': 'strangers who bought', 'value': strangers, 'source': rec_src},
        {'what': 'repeat buyers', 'value': repeats, 'source': rec_src},
        stage_rule)

    if hypothesis:
        base['hypothesis_note'] = 'Under a hundred customers the stage is a hypothesis, not a fact.'
        readings_basis = _basis(
            {'what': 'strangers who bought', 'value': strangers, 'source': rec_src},
            {'what': 'repeat buyers', 'value': repeats, 'source': rec_src},
            stage_rule,
            {'what': 'customers so far', 'value': customers,
             'source': 'your record: strangers plus repeat buyers'},
            {'what': 'the threshold', 'value': 'under a hundred customers',
             'source': 'book Ch 47 §2'})
        base['trace']['hypothesis_note'] = {'items': [], 'thin': False, 'warn': '',
                                            'dropped': True}
    else:
        base['hypothesis_note'] = ''
        base['trace']['hypothesis_note'] = {'items': [], 'thin': False, 'warn': '', 'dropped': True}

    if strangers == 0:
        base['stage'] = 'Launch'
        _line(base, 'stage', 'Launch', readings_basis)
        _line(base, 'item', 'One stranger, one sale, and write down the objection you heard.',
              _basis({'what': 'strangers who bought', 'value': 0, 'source': rec_src},
                     stage_rule))
        _line(base, 'duty', 'Sell it yourself, in person. The objection only shows up in the room.',
              _basis({'what': 'the work of launch',
                      'value': 'the beachhead segment, the founding customer offer, interviews '
                               'and the smoke test',
                      'source': 'book Ch 47 §3, which sends launch work to chapters 41 and 42'},
                     {'what': 'strangers who bought', 'value': 0, 'source': rec_src}))
        _line(base, 'why', 'Nobody outside your circle has bought yet, so the business is at launch.',
              _basis({'what': 'strangers who bought', 'value': 0, 'source': rec_src},
                     stage_rule))
        _line(base, 'reading', 'strangers bought: 0 · repeat buyers: %d · objections recorded: %d'
              % (repeats, st['objections']),
              _basis({'what': 'strangers who bought', 'value': 0, 'source': rec_src},
                     {'what': 'repeat buyers', 'value': repeats, 'source': rec_src},
                     {'what': 'objections recorded', 'value': st['objections'],
                      'source': 'your record: %d objection lines' % st['objections']}))
        base.update({'shape': None, 'pillar': None, 'topic': None, 'topic_title': '',
                     'topic_desc': '', 'is_content': False})
        _numbers_line(base, st)
        return base

    if repeats == 0:
        base['stage'] = 'Launch'
        _line(base, 'stage', 'Launch', readings_basis)
        _line(base, 'item', 'Go back to the buyer and get the second sale. Write the objection '
                            'that stopped it.',
              _basis({'what': 'strangers who bought', 'value': strangers, 'source': rec_src},
                     {'what': 'repeat buyers', 'value': 0, 'source': rec_src},
                     stage_rule))
        _line(base, 'duty', 'The offer is what is being tested now, not the reach.',
              _basis({'what': 'repeat buyers', 'value': 0, 'source': rec_src},
                     {'what': 'the work of launch',
                      'value': 'the founding customer offer and the interviews',
                      'source': 'book Ch 47 §3, which sends launch work to chapters 41 and 42'}))
        _line(base, 'why', 'A stranger bought once and nobody has bought again, so the business '
                           'is still at launch.',
              _basis({'what': 'strangers who bought', 'value': strangers, 'source': rec_src},
                     {'what': 'repeat buyers', 'value': 0, 'source': rec_src},
                     stage_rule))
        _line(base, 'reading', 'strangers bought: %d · repeat buyers: 0 · objections recorded: %d'
              % (strangers, st['objections']),
              _basis({'what': 'strangers who bought', 'value': strangers, 'source': rec_src},
                     {'what': 'repeat buyers', 'value': 0, 'source': rec_src},
                     {'what': 'objections recorded', 'value': st['objections'],
                      'source': 'your record: %d objection lines' % st['objections']}))
        base.update({'shape': None, 'pillar': None, 'topic': None, 'topic_title': '',
                     'topic_desc': '', 'is_content': False})
        _numbers_line(base, st)
        return base

    # المرحلة اتعدّت: الكونتنت بقى شغل اليوم
    if not pillars:
        return {'ok': False, 'why': 'No pillars file next to the app (seed/pillars.json).'}
    # الشهر بيوجّه اليوم: لو اختار مواضيع للشهر، اليوم بيجي منها، والأقل استخدامًا أولًا.
    # ولو مفيش، القاعدة القديمة: العمود الأبعد عن نصيبه المخطط.
    month = current_month() or {}
    month_topic_ids = [t.get('id') for t in (month.get('topics') or []) if t.get('id')]
    pillar_of_topic = {}
    topic_by_id = {}
    for _p in pillars:
        for _t in _p.get('topics') or []:
            pillar_of_topic[_t['id']] = _p['id']
            topic_by_id[_t['id']] = _t
    topic_from = 'mix'
    month_choice = None
    if month_topic_ids:
        live = [tid for tid in month_topic_ids if tid in topic_by_id]
        if live:
            month_choice = sorted([(st['per_topic'].get('%s/%s' % (pillar_of_topic[tid], tid), 0),
                                    n, tid) for n, tid in enumerate(live)], key=lambda x: (x[0], x[1]))[0]
            topic_from = 'month'
    if month_choice:
        used, _, _tid = month_choice
        topic = topic_by_id[_tid]
        pillar = pillar_of_topic[_tid]
        _ptopics = (next((x for x in pillars if x['id'] == pillar), {}) or {}).get('topics') or []
        counts = sorted([(st['per_topic'].get('%s/%s' % (pillar, t2['id']), 0), n, t2)
                         for n, t2 in enumerate(_ptopics)], key=lambda x: (x[0], x[1]))
    else:
        pillar = sorted(ids, key=lambda i: (gaps[i], ids.index(i)))[0]
        topics = (next((p for p in pillars if p['id'] == pillar), {}) or {}).get('topics') or []
        if not topics:
            return {'ok': False, 'why': 'Pillar %s has no topics in the pillars file.' % ad(pillar)}
        counts = sorted([(st['per_topic'].get('%s/%s' % (pillar, t['id']), 0), n, t)
                         for n, t in enumerate(topics)], key=lambda x: (x[0], x[1]))
        used, _, topic = counts[0]
    mix_txt = ' · '.join('%s %g%%' % (pillar_label(i), mix.get(i, 0.0)) for i in ids)
    gap_txt = ' · '.join('%s %+.1f' % (pillar_label(i), gaps[i]) for i in ids)
    pillar_rule = {'what': 'the rule that picks the pillar',
                   'value': 'the mix gap: the actual share of posts in a pillar minus its planned '
                            'share. The pillar furthest below its share comes first',
                   'source': 'book Ch 238 §3'}
    mix_item = {'role': ROLE_TOOL if mix_is_default else ROLE_RECORD,
                'what': 'the planned mix', 'value': mix_txt,
                'source': ('an equal split across the pillars, a starting point set by this tool, '
                           'not the book, and changeable in Settings' if mix_is_default
                           else 'your settings (planned_mix)')}
    gap_item = {'what': 'the mix gap now', 'value': gap_txt,
                'source': 'your record: %d published pieces, against the planned mix above'
                          % total_pub}
    topic_rule = {'what': 'the rule that picks the topic inside the pillar',
                  'value': 'the topic used least',
                  'source': 'a rule of this tool, not the book'}
    per_pillar_txt = ' · '.join('%s %d' % (ad(p['id']), st['per_pillar'].get(p['id'], 0))
                                for p in pillars)
    pillar_basis = _basis(mix_item, gap_item, pillar_rule)
    base.update({
        'stage': 'Growth',
        'is_content': True,
        'topic_from': topic_from,
        'pillar': pillar, 'pillar_title': names.get(pillar, ''),
        'topic': topic['id'], 'topic_title': topic.get('title', ''),
        'topic_desc': topic.get('desc', ''),
        'shape': 'post',
    })
    _line(base, 'stage', 'Growth', readings_basis)
    _line(base, 'item', 'Make one piece from pillar %s.' % pillar_label(pillar), pillar_basis)
    _line(base, 'duty', 'Show the step working, and the outcome it writes down.',
          _basis({'what': 'the pillar', 'value': names.get(pillar, '') + ' · ' + pillar_label(pillar),
                  'source': 'the pillars file, seed/pillars.json, imported from the book'},
                 {'what': "content is the day's work because",
                  'value': 'a stranger bought again, so the stage moved',
                  'source': 'book Ch 47 §3'}))
    if topic_from == 'month':
        _line(base, 'why', 'A stranger has bought again, so content is the day\'s work. The month '
                           'you set picked this topic, so the piece follows it into pillar %s.'
              % pillar_label(pillar), pillar_basis)
    else:
        _line(base, 'why', 'A stranger has bought again, so the stage moved and content is the day\'s '
                           'work. Pillar %s is furthest below its planned share: %+.1f points.'
              % (pillar_label(pillar), gaps[pillar]), pillar_basis)
    per_topic_txt = ' · '.join('«%s» %d' % (t.get('title') or t['id'],
                                            st['per_topic'].get('%s/%s' % (pillar, t['id']), 0))
                               for _n, _i, t in counts)
    if topic_from == 'month':
        _line(base, 'topic_why', 'This topic came from the month you set: «%s», the least used of '
                                 'the month\'s topics.' % (topic.get('title') or topic['id']),
              _basis({'what': 'the month\'s topics', 'value': ' · '.join('«%s»' % (topic_by_id[t].get('title') or t) for t in month_topic_ids if t in topic_by_id),
                      'source': 'your settings: the topics you picked for this month'},
                     {'what': 'pieces per topic', 'value': used,
                      'source': 'your record: %d published pieces' % st['published_total']},
                     {'what': 'the rule that picks inside the month', 'value': 'the topic used least',
                      'source': 'a rule of this tool, not the book'}))
    else:
        _line(base, 'topic_why', 'Inside pillar %s, this topic has %d published pieces, the fewest.'
          % (pillar_label(pillar), used),
          _basis({'what': 'pieces per topic inside %s' % pillar_label(pillar),
                  'value': per_topic_txt,
                  'source': 'your record: %d published pieces' % st['published_total']},
                 {'what': 'the topic list', 'value': 'the topics of this pillar',
                  'source': 'the pillars file, seed/pillars.json, imported from the book'},
                 topic_rule))
    _line(base, 'reading', 'strangers bought: %d · repeat buyers: %d · objections recorded: %d '
                           '· pieces: %d' % (strangers, repeats, st['objections'],
                                             st['published_total']),
          _basis({'what': 'strangers who bought', 'value': strangers, 'source': rec_src},
                 {'what': 'repeat buyers', 'value': repeats, 'source': rec_src},
                 {'what': 'objections recorded', 'value': st['objections'],
                  'source': 'your record: %d objection lines' % st['objections']},
                 {'what': 'pieces', 'value': st['published_total'],
                  'source': 'your record: %d published pieces' % st['published_total']}))
    _note_text, _note_basis = _numbers_note(st)
    _note_items = [{'what': 'published', 'value': st['published_total'],
                    'source': 'your record: %d published pieces' % st['published_total']},
                   {'what': 'in this pillar', 'value': st['per_pillar'].get(pillar, 0),
                    'source': 'your record, counted by pillar'}] + list(_note_basis['items'])[1:]
    _line(base, 'numbers_note',
          '%d published · %d in this pillar · %s'
          % (st['published_total'], st['per_pillar'].get(pillar, 0),
             _note_text.split(' · ', 1)[1] if ' · ' in _note_text else _note_text),
          _basis(*_note_items))
    return base


# ------------------------------------------------------------------ البراند
# القواعد مستوردة من brand.json ودليل الحكم بـ tools/seed_brand.py.
# مفيش قاعدة مكتوبة هنا بإيد، والفحص بسمّي، مش بيمنع.
_AR_MARKS = re.compile(r'[\u0610-\u061a\u064b-\u0652\u0670\u0640\u200c]')
_NUM = re.compile(r'[\u0660-\u06690-9]')
LINK_RE = re.compile(r'(https?://\S+|www\.\S+|[A-Za-z0-9][A-Za-z0-9-]*\.'
                     r'(?:com|net|org|eg|io|co|me|shop|store)\b|t\.me/\S+'
                     r'|@[A-Za-z0-9_]{3,})', re.I)
CUST_RE = re.compile(r'(عميل|عملاء|نتايج|نتيجة|نتائج)')

# When the platform has no reading on record there is no number to prove with, and the brief asks for
# one line saying so. The gate then counted that line as a piece with no number and failed it, so the
# first piece every user wrote failed a rule the brief had told them to satisfy. The line is written
# here once, printed in the specification, and read back by the gate: the same sentence in both
# places, so the brief and the gate cannot disagree about it.
NO_NUMBER_LINE = 'مفيش رقم مسجل على المنصة دي لحد دلوقتي.'
# A notice has to name the number and its absence, in one short line. Narrow on purpose: a piece that
# simply forgot the number, or dropped it while cutting for length, carries none of these.
ABSENCE_NOTICE = ('مفيش رقم', 'مافيش رقم', 'مش فيه رقم', 'لا يوجد رقم', 'مفيش ارقام',
                  'لا توجد ارقام', 'مفيش رقم مسجل', 'مش مسجل رقم', 'الرقم مش مسجل',
                  'no number is recorded', 'no recorded number', 'no number yet')


def absence_notice(words):
    """The one-line notice that this platform has no number yet, or ''.

    Read sentence by sentence, not only line by line: the brief asks for one line, and a writer who
    puts that sentence in the middle of a paragraph has still said it. A sentence long enough to be
    an argument rather than a notice is not read as one.
    """
    for line in re.split(r'[\n.!?\u061f]+', str(words or '')):
        l = nrm(line)
        if not l or len(l.split()) > 14:
            continue
        if any(nrm(p) in l for p in ABSENCE_NOTICE):
            return line.strip()
    return ''


def nrm(s):
    """تطبيع عربي للمقارنة: من غير تشكيل ولا علامات، وة=ه وى=ي."""
    s = _AR_MARKS.sub('', str(s or ''))
    for a, b in (('أ', 'ا'), ('إ', 'ا'), ('آ', 'ا'), ('ى', 'ي'), ('ة', 'ه'),
                 ('ؤ', 'و'), ('ئ', 'ي')):
        s = s.replace(a, b)
    s = re.sub(r'[^\u0600-\u06ff0-9A-Za-z%]+', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def overlap(needle, hay):
    nt = nrm(needle).split()
    if not nt:
        return 0.0
    ht = set(nrm(hay).split())
    return sum(1 for t in nt if t in ht) / float(len(nt))


BRAND_LOOK = ('brand-src/brand.json', 'rakza-brand/brand.json', 'brand.json')


def brand_sources():
    """الأماكن اللي ممكن يكون فيها brand.json أحدث جنب التطبيق."""
    out = []
    for rel in BRAND_LOOK:
        p = os.path.join(APP_DIR, rel)
        if os.path.isfile(p):
            d = read_json(p, {}) or {}
            if d.get('version'):
                out.append({'where': rel, 'version': str(d['version'])})
    return out


def brand():
    # one brand in one folder: when he has loaded a kit, every reader of the brand reads that folder
    # and not the copy that came with the app. No kit loaded means the app's own copy, as before.
    _kit = str((load_config() or {}).get('brand_kit') or '').strip()
    _path = os.path.join(_kit, 'brand.json') if _kit else BRAND_PATH
    b = read_json(_path, {}) or {}
    if _kit and (b.get('identity') or b.get('name')):
        # a kit he loaded is his brand: it does not need the app's own lock flag to be read
        b['ok'] = True
        return b
    if not b.get('locked'):
        return {'ok': False, 'why': 'seed/brand.json is missing or empty. Run tools/seed_brand.py.'}
    src = read_json(BRAND_SRC_JSON, {}) or {}
    carried = str((b.get('source') or {}).get('version') or '')
    moved = str(src.get('version') or '')
    if moved and carried and moved != carried:
        b['drift'] = {'carried': carried, 'source': moved}
    b['ok'] = True
    return b


def off_topic_hits(words, ask=''):
    """المواضيع اللي برّه. العلامة بتتاخد من نص البند نفسه، مش من قايمة مخترعة."""
    w = str(words or '')
    nw = nrm(w)
    out = []
    for o in pillars_data().get('off_topics') or []:
        what = o.get('what') or ''
        hit = ''
        if 'بلاغي' in what or 'أسئلة' in what:
            # A piece written the way the specification asks opens with a hook and ends with one
            # ask; those two are allowed to be questions. A question anywhere else is the
            # rhetorical kind the list is about.
            _sents = [x for x in re.split(r'(?<=[.!?؟])\s+', w.strip()) if x.strip()]
            _middle = _sents[1:-1] if len(_sents) > 2 else []
            _last = _sents[-1] if _sents else ''
            if any(('؟' in x or '?' in x) for x in _middle):
                hit = 'a question that is not the hook and not the ask'
            elif _last and ('؟' in _last or '?' in _last):
                # the last question: the rule decides the clear cases, and where it cannot he does
                cq = closing_question(_last, ask)
                if cq['verdict'] == 'rhetorical':
                    hit = ('a rhetorical question at the end' if cq['decided_by'] == 'the rule'
                           else 'a rhetorical question at the end, as you read it')
            elif re.search(r'(تخيل معايا|تخيل معي|لو كنت مكانك|إيه رأيك في)', w):
                hit = 'a rhetorical opener'
        elif 'الإنجليزي' in what and re.search(r'[A-Za-z]{3,}', w):
            hit = 'Latin letters in the copy'
        elif 'أسعار' in what and re.search(r'(جنيه|ريال|دولار|درهم|\$)', w):
            hit = 'a price'
        elif 'وعود بمدة' in what and re.search(
                r'[\u0660-\u06690-9]\s*(يوم|أيام|ايام|أسبوع|اسبوع|شهر|سنة|سنه)', w):
            hit = 'a promise with a duration'
        elif ('لينك' in what or 'دومين' in what) and LINK_RE.search(w):
            hit = 'a link or a domain'
        if not hit:
            for q in re.findall(r'«([^»]+)»', what):
                if nrm(q) and nrm(q) in nw:
                    hit = '«%s»' % q
                    break
        if hit:
            out.append({'what': what, 'why': o.get('why') or '', 'marker': hit})
    return out


def accent_plan(words):
    """Which line carries the calligraphic accent, from the kit's own rule: the closing line, once.

    The type layer owns this, not taste: the kit names one accent face, one place for it, and one
    use per piece. A piece with no closing line gets no accent and the plan says why.
    """
    b = brand()
    t = (b.get('type') or {}) if b.get('ok') else {}
    a = t.get('accent') or {}
    if not a:
        return {'used': False, 'why': 'The kit names no accent face, so nothing is set in one.'}
    uses = int(a.get('uses_per_piece') or 1)
    # closing_question answers with a verdict and the sentence inside it: the accent is set on the
    # sentence, and a piece whose last sentence is empty has no closing line to set anything on
    cq = closing_question(str(words or '')) if 'closing_question' in globals() else {}
    line = str((cq or {}).get('line') or '').strip()
    if not line:
        return {'used': False, 'family': a.get('family'), 'why': 'There is no closing line in this '
                'piece, so the accent is not used. The kit allows %d use per piece, at %s.'
                % (uses, a.get('where') or 'closing line')}
    return {'used': True, 'family': a.get('family'), 'where': a.get('where') or 'the closing line',
            'uses': 1, 'max_uses': uses, 'line': line,
            'sizes': a.get('sizes') or {}, 'licence': a.get('licence') or '',
            'why': 'One use, at the closing line, because the kit says %d and the type layer is what '
                   'holds it.' % uses}


def brand_check(words, colors, shape, report, ask='', platform=None, surface=False):
    """بيفحص القطعة على القواعد المقفولة. بيرجّع اللي كسره واللي مش قادر يشوفه.

    `surface` says whether the gate was given a picture of the surface. A piece that is copy only has
    no picture, so the rules about the picture (the mark's geometry, the photo) do not apply to it and
    are said to be not applicable rather than unreadable: a rule counted as unreadable on every copy
    is a piece that can never pass, which is what the copy path was.
    """
    b = brand()
    if not b.get('ok'):
        return {'ok': False, 'why': b.get('why'), 'breaks': [], 'unchecked': [], 'na': [],
                'noticed': ''}
    w = str(words or '')
    nw = nrm(w)
    breaks, unchecked, na, mine = [], [], [], []
    noticed = ''

    def brk(rule, line, kind='locked', short=None, rtl=None):
        row = {'rule': rule, 'line': line, 'kind': kind, 'short': short or line}
        if rtl:
            row['rtl'] = rtl
        breaks.append(row)

    # L1 — الاسم كلمة واحدة
    if re.search(r'ر[\s\u0640\u200c\-]+ا[\s\u0640\u200c\-]+ك[\s\u0640\u200c\-]+ز[\s\u0640\u200c\-]+ا', w):
        brk('L1', 'the name is written broken apart')

    # L2 — هندسة المارك: محتاجة السطح. قطعة من غير صورة ملهاش مارك، فالقاعدة مش منطبقة عليها
    if surface:
        unchecked.append({'rule': 'L2', 'needs': 'the mark in the picture you gave the gate',
                          'where': 'the picture itself: Rook reads its size and its colours, and '
                                   'cannot measure where the mark sits in it'})
    else:
        na.append({'rule': 'L2', 'why': 'no picture was given, and a piece that is copy only has no '
                                        'mark on it'})

    # L3 — الألوان
    pal = b.get('palette') or []
    by_id = {c['id']: c['hex'].upper() for c in pal}
    hexes = set(by_id.values())
    chosen = [str(c).strip() for c in (colors or []) if str(c or '').strip()]
    outside = [c for c in chosen if c not in by_id and c.upper() not in hexes]
    if outside:
        brk('L3', 'a colour outside the palette: ' + ', '.join(outside[:3]))
    elif not chosen:
        if surface:
            unchecked.append({'rule': 'L3', 'needs': 'the colours you used',
                              'where': 'the colour chips on the gate screen, beside the copy box'})
        else:
            # nothing to read and nothing he has said: this one is his to answer, not a rule that
            # went unread for ever. The gate screen asks it, and his answer puts it on the record.
            mine.append({'rule': 'L3',
                         'why': 'No colour was named and no picture was given, so the palette was '
                                'not compared with anything.',
                         'ask': 'This piece carries no colour, or pick the colours you used from '
                                'the palette chips on this screen and run the gate again.'})

    # L4 — التاجلاين
    tag = (b.get('tagline') or {}).get('text') or ''
    ntag = nrm(tag)
    if ntag:
        n = nw.count(ntag)
        if n > 1:
            brk('L4', 'the tagline is on it %d times' % n)
        elif n == 0 and overlap(tag, w) >= 0.6:
            brk('L4', 'the tagline is on it, but not word for word')

    # L5 — الوعد بشرطه
    conds = ['لو نفذت', 'انك تنفذ', 'لو التزمت', 'بشرط']
    has_cond = any(nrm(c) in nw for c in conds)
    if not has_cond:
        if nrm('مضمون') in nw:
            brk('L5', '«مضمون» is on it with no condition next to it')
        else:
            stmt = ((b.get('promise') or {}).get('statement') or '').split('.')[0]
            if stmt and overlap(stmt, w) >= 0.6:
                brk('L5', 'the promise is on it without its condition')

    # الأرقام في الكوبي عربية هندية
    m = re.search(r'[0-9]+', w)
    if m:
        brk('digits', 'Latin digits in the copy: %s' % m.group(0), 'banned')

    # L6 — رقم عميل
    for m in CUST_RE.finditer(w):
        seg = w[max(0, m.start() - 30):m.end() + 30].strip()
        if _NUM.search(seg) or '%' in seg:
            brk('L6', 'a number sits next to a customer word: «%s»' % seg)
            break

    # L7 — لينك أو دومين أو هاندل
    m = LINK_RE.search(w)
    if m:
        brk('L7', 'a link, domain or handle is on it: %s' % m.group(0))

    # L8 — الجمهور من المهنة
    for term in (b.get('audience') or {}).get('excluded_terms') or []:
        if nrm(term) and nrm(term) in nw:
            brk('L8', 'the audience is named by the trade: «%s»' % term)
            break

    # L9 — حقول التقرير
    if shape == 'report':
        rep = report or {}
        num = rep.get('report_no') if rep.get('report_no') not in (None, '') else rep.get('no')
        missing = [k for k in ('client', 'goal', 'scores', 'date')
                   if not str(rep.get(k) or '').strip()]
        if not str(num or '').strip():
            missing.append('report_no')
        if missing:
            brk('L9', 'the report page is missing: ' + ', '.join(missing))
    else:
        # a post is not a report page: the rule does not apply to this shape, and counting it as
        # unreadable is what made every post look like a check that never ran
        na.append({'rule': 'L9', 'why': 'this shape is not a report page, so there is no report '
                                        'page to check'})

    # ---- the three this tool can check on the words themselves. Not the book: named as tool rules.
    # the cap is checked on every shape, the report included: the brief prints a cap for every
    # shape, so a shape the gate left out is a brief that promises something nothing enforces
    if w.strip():
        # a hashtag is already a brand rule of its own above; these two are the tool's
        _words = [x for x in re.split(r'\s+', w.strip()) if x]
        _cap, _cap_what = FORMAT_CAPS.get(shape, (WORD_CAP, 'this shape'))
        if len(_words) > _cap:
            brk('cap', 'the copy runs to %d words; the cap for %s is %d'
                % (len(_words), _cap_what, _cap), kind='tool')
        # a report page carries its scores and its date, not the proof number, so this one is for
        # the content shapes only
        if shape != 'report' and not re.search(r'[0-9\u0660-\u0669]', w):
            # the brief asks for the notice when there is no number on record, so the gate reads
            # that notice as the proof line. A number on record means the piece must carry it, and
            # an omission with neither the number nor the notice is still a break.
            _notice = absence_notice(w)
            _have = _record_number(platform)
            if _notice and not _have:
                noticed = _notice
            elif _have:
                brk('no-number', 'no number is in the piece, and the record holds one for this '
                                 'platform: %s %s (%s).' % (_have['what'], _fig(_have['value']),
                                                           _have.get('date') or 'no date'),
                    kind='tool')
            else:
                brk('no-number', 'no number is in the piece and no line says why: one number from '
                                 'his record, with its page and its date, is the proof, and where '
                                 'there is none the piece says so in one line', kind='tool')

    # the closing question the rule cannot read: it is not a pass and not a break, it is his
    _sents_all = [x for x in re.split(r'(?<=[.!?؟])\s+', w.strip()) if x.strip()]
    if _sents_all and shape != 'report':
        _cq = closing_question(_sents_all[-1], ask)
        if _cq['verdict'] == 'yours':
            unchecked.append({'rule': 'out', 'needs': 'your reading of the last line',
                              'where': 'the last line on this screen, with the two buttons',
                              'line': _cq['line'],
                              'question': 'Does this line ask the reader for something, or does it assert something?'})

    # L10 — الهدوم والصورة: زي L2، محتاجة صورة
    if surface:
        unchecked.append({'rule': 'L10', 'needs': 'the photo in the picture you gave the gate',
                          'where': 'the picture itself: reading what is in a photo is not something '
                                   'Rook can do from the words'})
    else:
        na.append({'rule': 'L10', 'why': 'no picture was given, and a piece that is copy only has '
                                         'no photo on it'})

    # الممنوع من brand.json
    banned = [x for x in (b.get('banned') or {}).get('words') or []
              if nrm(x) and nrm(x) in nw]
    banned = [x for x in banned
              if not any(x != y and nrm(x) in nrm(y) for y in banned)]
    if banned:
        brk('banned', 'a banned word: ' + ', '.join('«%s»' % x for x in banned[:3]), 'banned')

    # هاشتاج: مفيش هاشتاجات في البراند
    m = re.search(r'#[\w\u0600-\u06ff]{1,}', w)
    if m:
        brk('hashtags', 'a hashtag is on it: %s' % m.group(0), 'banned')

    # اللي برّه
    for o in off_topic_hits(w, ask):
        brk('out', 'on the topics-out list: %s' % o['marker'], 'out',
            short='on the topics-out list: %s' % o['marker'], rtl=o['what'])

    # الموجّهة، اللي بتتحسب من الأرقام
    sent_max = int(((b.get('voice') or {}).get('sentence') or {}).get('max_words') or 0)
    if sent_max and w.strip():
        for s in re.split(r'[.!؟?\n]+', w):
            n = len(nrm(s).split())
            if n > sent_max:
                brk('G6', 'a sentence runs to %d words; brand.json caps it at %d (the book '
                          'flags at 30)' % (n, sent_max), 'guided')
                break
    cmax = int(((b.get('color_rules') or {}).get('max_colors') or 0) or 0)
    if cmax and len(chosen) > cmax:
        brk('G2', '%d colours on one surface; the range is up to %d' % (len(chosen), cmax),
            'guided')

    order = {'locked': 0, 'banned': 1, 'out': 2, 'guided': 3}
    breaks.sort(key=lambda x: order.get(x.get('kind'), 9))
    return {'ok': True, 'breaks': breaks, 'unchecked': unchecked, 'na': na, 'mine': mine,
            'noticed': noticed,
            'brand_version': (b.get('source') or {}).get('version')}


def mark_files():
    """The mark's files, as the brand file names them: the mark, the mono version for dark grounds,
    and the two lockups. Each one is resolved against the app folder and read here, so a path that
    does not exist is a named gap on screen instead of a picture the tool pretends to have.
    Nothing is drawn and nothing is substituted: what the file holds is what is reported."""
    b = read_json(BRAND_PATH, {}) or {}
    m = b.get('mark') or {}
    files = m.get('files') or {}
    out = []
    for key in ('mark', 'mono', 'lockup_rtl', 'lockup_ltr'):
        rel = str(files.get(key) or '')
        row = {'key': key, 'path': rel, 'exists': False, 'bytes': 0, 'geometry': '',
               'same_geometry': None}
        if not rel:
            row['why'] = 'brand.json names no %s file' % key
            out.append(row)
            continue
        full = rel if os.path.isabs(rel) else os.path.join(APP_DIR, rel)
        if not os.path.isfile(full):
            row['why'] = 'the file named in brand.json is not in the app folder: %s' % rel
            out.append(row)
            continue
        try:
            with open(full, encoding='utf-8') as f:
                svg = f.read()
        except Exception as e:  # noqa: BLE001
            row['why'] = 'the file cannot be read: %s' % e
            out.append(row)
            continue
        row['exists'] = True
        row['bytes'] = len(svg.encode('utf-8'))
        row['colors'] = sorted({c.upper() for c in re.findall(r'#[0-9A-Fa-f]{6}', svg)})
        pm = re.search(r'<path[^>]*\sd="([^"]+)"', svg)
        row['geometry'] = (pm.group(1) if pm else '')
        if key in ('mark', 'mono'):
            row['same_geometry'] = bool(row['geometry']) and \
                row['geometry'].strip() == str(m.get('path') or '').strip()
        out.append(row)
    missing = [r['key'] for r in out if not r['exists']]
    differ = [r['key'] for r in out if r.get('same_geometry') is False]
    # the colours in the files, against the ones the kit names: a mark that carries a hex the kit
    # does not name is a question for him, not something to round to the nearest palette entry
    pal = {str(c.get('hex') or '').upper() for c in b.get('palette') or []}
    used = sorted({c for r in out for c in (r.get('colors') or [])})
    # the mono version is one ink on one ground by design, so its black and white are not palette
    # questions; every other colour a file carries should be a colour the kit names
    coloured = sorted({c for r in out if r.get('key') != 'mono' for c in (r.get('colors') or [])})
    off = [c for c in coloured if c not in pal]
    return {'ok': not missing, 'files': out, 'missing': missing, 'differ': differ,
            'colors': used, 'colors_in_colour_files': coloured, 'colors_not_in_palette': off,
            'palette': sorted(pal),
            'direction': m.get('direction') or '',
            'min_px': m.get('min_px'), 'clear_space': m.get('clear_space') or '',
            'rules': m.get('rules') or [],
            'why': ('The mark is not where brand.json says: ' + '; '.join(
                '%s (%s)' % (r['key'], r['path'] or 'no path in brand.json')
                for r in out if not r['exists'])) if missing else ''}

def brand_state():
    b = brand()
    if not b.get('ok'):
        return b
    carried = str((b.get('source') or {}).get('version') or '')
    newer = None
    for src in brand_sources():
        if parse_version(src['version']) > parse_version(carried):
            if not newer or parse_version(src['version']) > parse_version(newer['version']):
                newer = src
    return {'ok': True,
            'version': carried,
            'imported_at': (b.get('source') or {}).get('seeded_at') or '',
            'source_sha': (b.get('source') or {}).get('sha_brand') or '',
            'newer': newer,
            'looked_in': [x['where'] for x in brand_sources()],
            'updated': (b.get('source') or {}).get('updated') or '',
            'counts': b.get('counts') or {},
            'tagline': (b.get('tagline') or {}).get('text') or '',
            'palette': [{'id': c['id'], 'hex': c['hex'], 'role': c.get('role', '')}
                        for c in b.get('palette') or []],
            'locked': [{'id': r['id'], 'text': r['text']} for r in b.get('locked') or []],
            'contact': (b.get('copy_assets') or {}).get('contact'),
            'off_topics': len(pillars_data().get('off_topics') or []),
            'mark': mark_files(),
            'drift': b.get('drift')}


# ------------------------------------------------------------------ البرومبت
# البرومبت بالإنجليزي، والكوبي عربي. كل سطر متغيّر بيتقرا من البيانات،
# والإنجليزي في السطور العربية مكتوب إنه ترجمة، والنص العربي هو الأصل.
RENDERINGS_PATH = os.path.join(APP_DIR, 'seed', 'renderings.json')


def renderings_data():
    """Seed renderings for bundled rows, plus renderings carried by the loaded owner kit."""
    seed = read_json(RENDERINGS_PATH, {}) or {}
    own = pillars_data().get('renderings') or {}
    merged = dict(seed) if isinstance(seed, dict) else {}
    if isinstance(own, dict):
        for group in ('pillars', 'topics'):
            values = dict(seed.get(group) or {}) if isinstance(seed.get(group) or {}, dict) else {}
            if isinstance(own.get(group), dict):
                values.update(own[group])
            merged[group] = values
        for key, value in own.items():
            if key not in ('pillars', 'topics'):
                merged[key] = value
    return merged


PLATFORM_DIR = os.path.join(APP_DIR, 'platforms')
PLATFORM_SAVE = os.path.join(DATA_DIR, 'platforms.json')
BRIEF_RULES = (
    ('L1', 'The name «%s» is one connected word.'),
    ('L4', 'The tagline «%s» word for word, once per surface, never as a title.'),
    ('L7', 'No link, domain or handle anywhere on the surface.'),
    ('L5', 'Never «مضمون» on its own: the promise always carries its condition.'),
    ('digits', 'Numbers in the copy are Arabic-Indic: ٠١٢٣٤٥٦٧٨٩.'),
    ('out', 'No foreign terms in the copy.'),
)


def ard(x):
    return str(x).translate(_AR_D)


def _tpl(b, tid):
    for t in b.get('templates') or []:
        if t.get('id') == tid:
            return t
    return {}


def _wrap(items, width=84):
    out, line = [], ''
    for x in items:
        piece = (x if not line else ' · ' + x)
        if len(line) + len(piece) > width and line:
            out.append(line)
            line = x
        else:
            line += piece
    if line:
        out.append(line)
    return out


# الحقول اللي بتتغير من صفحة المنصة، لكل نوع بوست لوحده.
TYPE_FIELDS = (
    ('ratio', 'Ratio'),
    ('duration', 'Longest run time'),
    ('items', 'Most items in one post'),
    ('link', 'A link in the copy'),
    ('sticker', 'Stickers or captions'),
)


def _blank_fields(pairs):
    return {k: {'label': lab, 'value': None, 'source': '', 'checked': None} for k, lab in pairs}


def platform_specs():
    """كل منصة في ملف لوحدها، وتاريخ آخر قراية بيظهر على الشاشة."""
    saved = read_json(PLATFORM_SAVE, {}) or {}
    out = []
    try:
        names = sorted(os.listdir(PLATFORM_DIR))   # 01-facebook.json … keep the book's order
    except Exception:  # noqa: BLE001
        names = []
    for n in names:
        if not n.endswith('.json'):
            continue
        s = read_json(os.path.join(PLATFORM_DIR, n), None)
        if not s or not s.get('id'):
            continue
        s['file'] = n
        ov = saved.get(s['id']) or {}
        if ov.get('checked'):
            s['checked'] = ov['checked']
        if ov.get('platform_page'):
            s['platform_page'] = ov['platform_page']
        for k, v in (ov.get('fields') or {}).items():
            if k in (s.get('fields') or {}):
                s['fields'][k].update({kk: vv for kk, vv in v.items() if vv})
        if (s.get('types') or []) and not (s.get('formats') or []):
            core = s.get('fields') or {}
            def from_core(key, label, *names):
                for n in names:
                    f = core.get(n) or {}
                    if f.get('value') not in (None, ''):
                        return {'label': label, 'value': f.get('value'), 'source': f.get('source') or '',
                                'checked': f.get('checked'), 'note': f.get('note') or '',
                                'flags': f.get('flags') or []}
                for n in names:
                    f = core.get(n) or {}
                    if f.get('note'):
                        return {'label': label, 'value': None, 'source': f.get('source') or '',
                                'checked': f.get('checked'), 'note': f.get('note') or '',
                                'flags': f.get('flags') or []}
                return {'label': label, 'value': None, 'source': '', 'checked': None,
                        'note': '', 'flags': []}
            made = []
            for t in s['types']:
                vid = t.get('gate_shape') == 'reel'
                made.append({
                    'id': t['id'], 'name': t['name'], 'note': t.get('specs') or '',
                    'gate_shape': t.get('gate_shape') or 'post',
                    'book_strongest': bool(t.get('book_strongest')),
                    'book_rank': t.get('book_rank'), 'book_name': t.get('book_name') or t['name'],
                    'ratio': None, 'book_lengths': [], 'mistakes': [],
                    'spec_source': t.get('source') or '', 'spec_checked': t.get('checked'),
                    'fields': {},
                })
                nm = t['name'].lower()
                moving = t.get('gate_shape') == 'reel' or 'video' in nm or 'reel' in nm
                order = (('video_aspect_ratio', 'image_aspect_ratio') if moving
                         else ('image_aspect_ratio', 'video_aspect_ratio'))
                made[-1]['fields'] = {
                    'ratio': from_core('ratio', 'Ratio', *order),
                    'duration': from_core('duration', 'Longest run time', 'video_max_duration',
                                          'story_max_duration_per_frame'),
                    'items': from_core('items', 'Most items in one post', 'carousel_max_items'),
                    'link': from_core('link', 'A link or sticker', 'story_link_sticker'),
                    'sticker': from_core('sticker', 'Story frame count',
                                         'story_frame_count_guidance'),
                }
            s['formats'] = made
        types_saved = ov.get('types') or {}
        for fm in (s.get('formats') or []):
            flds = fm.get('fields')
            if not isinstance(flds, dict) or not flds:
                flds = _blank_fields(TYPE_FIELDS)
            else:
                for k, lab in TYPE_FIELDS:
                    flds.setdefault(k, {'label': lab, 'value': None, 'source': '', 'checked': None})
            bk = fm.get('ratio') or {}
            if bk.get('value') and not (flds.get('ratio') or {}).get('value'):
                flds['ratio'] = {'label': (flds.get('ratio') or {}).get('label') or 'Ratio',
                                 'value': bk['value'], 'source': bk.get('source') or '',
                                 'checked': None}
            for k, v in ((types_saved.get(fm.get('id')) or {}).get('fields') or {}).items():
                if k in flds:
                    flds[k].update({kk: vv for kk, vv in v.items() if vv})
            fm['fields'] = flds
            fm['ratio_target'] = (flds.get('ratio') or {}).get('value')
            fm['verified'] = [dict(k=k, **v) for k, v in flds.items() if v.get('value')]
            fm['unknown'] = [v.get('label') for k, v in flds.items() if not v.get('value')]
            fm.setdefault('book_strongest', False)
        s['formats'] = sorted((s.get('formats') or []),
                              key=lambda f: (0 if f.get('book_strongest') else 1,
                                             f.get('book_rank') or 99,
                                             str(f.get('name') or '')))
        s['types_count'] = len(s['formats'])
        s['types_checked'] = ov.get('types_checked') or s.get('types_checked') or ''
        s['types_source'] = ov.get('types_source') or s.get('types_source') or ''
        s['verified'] = [dict(k=k, **v) for k, v in (s.get('fields') or {}).items() if v.get('value')]
        days = [str(v.get('checked')) for v in (s.get('fields') or {}).values()
                if v.get('value') and v.get('checked')]
        if s.get('checked'):
            days.append(str(s['checked']))
        s['last_read'] = max(days) if days else None
        s['age_days'] = None
        if s.get('last_read'):
            try:
                t = time.mktime(time.strptime(str(s['last_read']), '%Y-%m-%d'))
                s['age_days'] = int((time.time() - t) / 86400)
            except Exception:  # noqa: BLE001
                pass
        out.append(s)
    return out


def save_platform_spec(pid, checked=None, platform_page=None, fields=None):
    saved = read_json(PLATFORM_SAVE, {}) or {}
    cur = saved.get(pid) or {}
    if checked:
        cur['checked'] = str(checked)
    if platform_page is not None:
        cur['platform_page'] = str(platform_page).strip()
    if fields:
        have = cur.get('fields') or {}
        for k, v in fields.items():
            if v and (v.get('value') or v.get('source') or v.get('checked')):
                have[k] = v
        cur['fields'] = have
    saved[pid] = cur
    write_json(PLATFORM_SAVE, saved)
    log_event(kind='platform_spec', platform=pid, checked=cur.get('checked') or '')
    return platform_specs()


SPEC_CHECKS = os.path.join(DATA_DIR, 'spec-checks.json')


def _fetch(url, timeout=20):
    """بنسحب صفحة المنصة نفسها وبس. مفيش أي حاجة تانية بتتقري من النت."""
    req = urllib.request.Request(url, headers={'User-Agent': 'Rook/1.6 (+local)'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(2 * 1024 * 1024)
            status = getattr(r, 'status', 200)
            ctype = r.headers.get('content-type') or ''
    except Exception as e:  # noqa: BLE001
        return {'ok': False, 'why': '%s' % type(e).__name__, 'status': None}
    try:
        text = raw.decode('utf-8', 'replace')
    except Exception:  # noqa: BLE001
        text = ''
    text = re.sub(r'<script[\s\S]*?</script>|<style[\s\S]*?</style>', ' ', text)
    text = re.sub(r'<[^>]+>', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return {'ok': True, 'status': status, 'ctype': ctype, 'bytes': len(raw),
            'sha': hashlib.sha256(text.encode('utf-8')).hexdigest()[:16], 'text': text}


def check_spec(pid):
    """بيقرا صفحات المنصة ويقارن. مش بيكتب أي رقم، ومبيكتبش حاجة لو الصفحة مقروتش."""
    specs = platform_specs()
    spec = next((s for s in specs if s['id'] == pid), None)
    if not spec:
        return {'ok': False, 'why': 'Unknown platform.'}
    have = read_json(SPEC_CHECKS, {}) or {}
    prev = have.get(pid) or {}
    urls = []
    for f in (spec.get('fields') or {}).values():
        for src in ([f.get('source')] if f.get('source') else []):
            if src not in urls:
                urls.append(src)
    if not urls:
        return {'ok': False, 'why': 'This platform has no page recorded yet, so there is nothing to '
                                    'check. Fill in a value with its page first.'}
    out = {'ok': True, 'platform': spec['name'], 'at': time.strftime('%Y-%m-%d %H:%M'),
           'pages': [], 'fields': [], 'changed': 0, 'unread': 0}
    texts = {}
    for u in urls:
        got = _fetch(u)
        if not got.get('ok'):
            out['unread'] += 1
            out['pages'].append({'url': u, 'ok': False, 'why': got.get('why')})
            continue
        texts[u] = got['text']
        before = (prev.get('pages') or {}).get(u) or {}
        moved = bool(before.get('sha')) and before.get('sha') != got['sha']
        out['pages'].append({'url': u, 'ok': True, 'status': got['status'], 'bytes': got['bytes'],
                             'sha': got['sha'], 'changed': moved,
                             'first_seen': before.get('first_seen') or out['at']})
        if moved:
            out['changed'] += 1
    for key, f in (spec.get('fields') or {}).items():
        if f.get('value') in (None, '') or not f.get('source'):
            continue
        text = texts.get(f['source'])
        nums = _numbers_in(f['value'])
        if text is None:
            verdict = 'could not read the page'
        elif not nums:
            verdict = 'no number in the stored value to look for'
        elif all(len(str(n)) <= 1 for n in nums):
            verdict = ('the stored value is a single digit, too short to search a page for. '
                       'Check it yourself.')
        else:
            flat = _ar_to_latin_digits(text).replace(',', '')
            found = [n for n in nums if str(n) in flat]
            verdict = ('the page still carries ' + ', '.join(_fig(n) for n in found)) if found else \
                      ('the page no longer carries ' + ', '.join(_fig(n) for n in nums) +
                       '. The value is unchanged until you confirm it.')
        out['fields'].append({'key': key, 'label': f.get('label'), 'value': f.get('value'),
                              'source': f.get('source'), 'verdict': verdict})
    have[pid] = {'at': out['at'],
                 'pages': {p['url']: {'sha': p.get('sha'), 'first_seen': p.get('first_seen')}
                           for p in out['pages'] if p.get('ok')}}
    write_json(SPEC_CHECKS, have)
    log_event(kind='spec_check', platform=pid, pages=len(urls), changed=out['changed'],
              unread=out['unread'])
    out['last_at'] = out['at']
    return out


def spec_check_state(pid):
    """When this platform's specs were last read, and whether a fresh read is due.
    A page read today is not due again today: when this app holds no re-check of its own,
    the read date in the platform file is the date that counts, and it is named."""
    have = (read_json(SPEC_CHECKS, {}) or {}).get(pid) or {}
    at = have.get('at')
    src = 'the re-check recorded in this app'
    if not at:
        spec = next((x for x in platform_specs() if x['id'] == pid), None) or {}
        at = spec.get('spec_read') or ''
        src = 'the read date in the platform file'
    if not at:
        return {'checked': None, 'days': None, 'due': True, 'from': 'no read date anywhere'}
    t = None
    for fmt, cut in (('%Y-%m-%d %H:%M', 16), ('%Y-%m-%d', 10)):
        try:
            t = time.mktime(time.strptime(str(at)[:cut], fmt))
            break
        except Exception:  # noqa: BLE001
            continue
    if t is None:
        return {'checked': at, 'days': None, 'due': True, 'from': src}
    days = int((time.time() - t) / 86400)
    return {'checked': at, 'days': days, 'due': days >= 30, 'from': src}


def save_type_spec(pid, tid, fields=None, types_checked=None, types_source=None):
    saved = read_json(PLATFORM_SAVE, {}) or {}
    cur = saved.get(pid) or {}
    types = cur.get('types') or {}
    if tid:
        one = types.get(tid) or {}
        have = one.get('fields') or {}
        for k, v in (fields or {}).items():
            if v and (v.get('value') or v.get('source') or v.get('checked')):
                have[k] = v
        one['fields'] = have
        types[tid] = one
        cur['types'] = types
    if types_checked:
        cur['types_checked'] = str(types_checked)
    if types_source is not None:
        cur['types_source'] = str(types_source).strip()
    saved[pid] = cur
    write_json(PLATFORM_SAVE, saved)
    log_event(kind='type_spec', platform=pid, type=tid or '', checked=cur.get('types_checked') or '')
    return platform_specs()


LANG_LINES = {
    'eg_ar': 'Copy language: plain Egyptian Arabic.',
    'msa': 'Copy language: Modern Standard Arabic.',
    'en_eg': 'Copy language: English, written for an Egyptian audience.',
    'en_intl': 'Copy language: English, written for an audience outside Egypt.',
    'franco': 'Copy language: Egyptian Arabic written in Latin letters (franco).',
}
LANG_OPTIONS = [
    ('eg_ar', 'Egyptian Arabic'),
    ('msa', 'Modern Standard Arabic'),
    ('en_eg', 'English for an Egyptian audience'),
    ('en_intl', 'English for a foreign audience'),
    ('franco', 'Arabic in Latin letters'),
]


# ------------------------------------------------------------------ وصفة القطعة
# The prompt is a specification with fixed slots, not a request: the slots are what stop the
# model writing freely, and every slot is decided here from what the app already knows.
GOALS = ('be known', 'save', 'reply', 'buy')
HOOKS = ('common mistake', 'question', 'before/after', 'specific promise', 'surprising number')
# A cap per shape. These are rules of this tool, not the book: a photo caption is read, a reel
# is spoken and shorter, a carousel has room for more. The platform's own limit is printed with
# each one as the ceiling behind it.
FORMAT_CAPS = {'post': (120, 'a photo caption'), 'photo': (120, 'a photo caption'),
               'reel': (60, 'a spoken reel'), 'video': (60, 'a spoken video'),
               'carousel': (200, 'a carousel'), 'story': (40, 'a story frame'),
               'report': (120, 'a client report')}
WORD_CAP = 120          # the default when the shape is not one of those


def cap_for(fm):
    shape = ((fm or {}).get('gate_shape') or (fm or {}).get('id') or 'post')
    cap, what = FORMAT_CAPS.get(shape, (WORD_CAP, 'this shape'))
    return cap, what


def _goal_for(stage):
    if stage == 'Launch':
        return 'buy', ('at launch the piece is there to get the first sale, so the ask is a buy')
    if stage == 'Growth':
        return 'reply', ('past launch the piece is there to start a conversation, so the ask is a reply')
    return 'be known', 'the stage names no sale yet, so the piece is there to be known'


def _hook_history():
    """The hook each of the last pieces opened with, newest first, when it was recorded."""
    out = []
    for e in reversed(read_events()):
        if e.get('kind') != 'piece' or not e.get('hook'):
            continue
        out.append(e.get('hook'))
        if len(out) == 2:
            break
    return out


def _hook_for(pillar):
    """A hook type, and the sentence that says why, from what the last pieces actually used."""
    history = _hook_history()
    ids = [p['id'] for p in (pillars_data().get('pillars') or [])]
    try:
        i = ids.index(pillar)
    except ValueError:
        i = 0
    pick = HOOKS[i % len(HOOKS)]
    if history:
        for h in HOOKS[i % len(HOOKS):] + HOOKS[:i % len(HOOKS)]:
            if h not in history:
                pick = h
                break
        if len(history) == 1:
            why = ('the last piece opened with %s, so this one opens with %s' % (history[0], pick))
        else:
            why = ('the last two pieces opened with %s and %s, so this one opens with %s'
                   % (history[0], history[1], pick))
        src = 'your record: the hook each logged piece opened with'
    else:
        why = ('no logged piece has recorded its hook yet, so the type rotates with the pillar: '
               'pillar %s takes %s' % (ad(pillar), pick))
        src = 'a rule of this tool, not the book'
    return pick, why, src


def _record_number(platform):
    """The newest reading on this platform, with its page and its date. Nothing invented."""
    rows = [r for r in piece_readings()
            if (not platform or r.get('platform') == platform) and (r.get('values') or {})]
    if not rows:
        return None
    newest = max(rows, key=lambda r: (r.get('date') or '', r.get('checked') or ''))
    vals = newest['values']
    for key in ('reach', 'engagement'):
        if key in vals:
            return {'what': key, 'value': vals[key], 'date': newest.get('date') or '',
                    'source': newest.get('source') or ''}
    k = sorted(vals)[0]
    return {'what': k, 'value': vals[k], 'date': newest.get('date') or '',
            'source': newest.get('source') or ''}


def content_spec(pillar=None, topic_id=None, platform=None, format_id=None, lang=None, shape=None):
    """The specification he takes to whatever he writes in: slots, caps, and the bans."""
    b = brand()
    if not b.get('ok'):
        return {'ok': False, 'why': b.get('why') or 'The brand file is not there.'}
    pillars = pillars_data().get('pillars') or []
    if not pillars:
        return {'ok': False, 'why': 'No pillars file next to the app (seed/pillars.json).'}
    p = next((x for x in pillars if x['id'] == pillar), None) or pillars[0]
    topics = p.get('topics') or []
    if not topics:
        return {'ok': False, 'why': 'Pillar %s has no topics in the pillars file.' % ad(p['id'])}
    t = next((x for x in topics if x['id'] == topic_id), None) or topics[0]
    specs = platform_specs()
    spec = next((x for x in specs if x['id'] == platform), None) or (specs[0] if specs else None)
    if not spec:
        return {'ok': False, 'why': 'No platform specs next to the app.'}
    fm = None
    for f in spec.get('formats') or []:
        if (format_id and f.get('id') == format_id) or (not format_id and f.get('gate_shape') == 'post'):
            fm = f
            break
    fm = fm or ((spec.get('formats') or [None])[0])
    # the cap belongs to the piece type he will log, so the brief and the gate cannot disagree
    shape = shape or ((fm or {}).get('gate_shape') or 'post')
    st = state_model()
    stage = stage_word_for((st.get('strangers') or 0), (st.get('repeats') or 0))
    goal, goal_why = _goal_for(stage)
    hook, hook_why, hook_src = _hook_for(p['id'])
    cap, cap_what = FORMAT_CAPS.get(shape, (WORD_CAP, 'this shape'))
    num = _record_number(spec.get('id'))
    r = renderings_data()
    tt = (r.get('topics') or {}).get(t['id']) or {}
    t_en, d_en = tt.get('title') or '', tt.get('desc') or ''
    words = (b.get('banned') or {}).get('words') or []
    reader = (p.get('stage') or '').strip()
    cap_field = None
    for src in ((fm or {}).get('fields') or {}, spec.get('fields') or {}):
        for k, v in src.items():
            if v.get('value') and v.get('checked') and 'caption' in k:
                cap_field = v
                break
        if cap_field:
            break

    L = []
    L.append('ROOK - SPECIFICATION FOR ONE PIECE')
    L.append('')
    L.append('Fill every slot below, in this order. Do not add a slot, and do not write anything')
    L.append('the slots do not ask for.')
    L.append('')
    L.append('1. THE GOAL')
    L.append('   Goal: %s. One goal only: this piece does nothing else.' % goal)
    L.append('   Why this one: %s. (a rule of this tool, not the book)' % goal_why)
    L.append('')
    L.append('2. THE READER')
    if reader:
        L.append('   One person, in his words, from the pillar: «%s»' % reader)
        L.append('   Write to that one person only. Not to everyone who might read it.')
    else:
        L.append('   This pillar carries no reader of its own. Write to a stranger who has never')
        L.append('   heard of him: no shared history, no inside words, nothing assumed.')
    L.append('')
    L.append('3. THE HOOK')
    L.append('   Type: %s.' % hook)
    L.append('   The first eight words must carry the hook and must not describe the brand.')
    L.append('   Why this type: %s. (from %s)' % (hook_why, hook_src))
    L.append('')
    L.append('4. THE SHAPE AND THE CAP')
    L.append('   One platform: %s. Format: %s.' % (spec.get('name'), (fm or {}).get('name') or ''))
    L.append('   Hard cap: %d words, the cap for %s.' % (cap, cap_what))
    if cap_field:
        L.append('   The cap is a rule of this tool. The ceiling behind it is %s\'s own: %s %s '
                 '(read %s, %s).' % (spec.get('name'), cap_field.get('label'), cap_field.get('value'),
                                     cap_field.get('checked') or 'no date',
                                     cap_field.get('source') or 'no source'))
    L.append('   Over the cap is a failed piece, not a long one.')
    L.append('')
    L.append('5. THE STRUCTURE, ONCE EACH, IN THIS ORDER')
    L.append('   a. Hook: one sentence, the type above.')
    L.append('   b. One idea: %s' % (('«%s»  (%s)' % (t['title'], t_en)) if t_en else ('«%s»' % t['title'])))
    if d_en:
        L.append('      What it is about: %s' % d_en)
    _promise = (p.get('promise') or '').strip()
    if _promise:
        L.append('      What the piece must claim, from the pillar: «%s»' % _promise)
    L.append('      Every sentence serves that claim. Nothing else is introduced, and there is')
    L.append('      no second idea.')
    if num:
        _plain = ('%d' % int(float(num['value']))) if float(num['value']) == int(float(num['value'])) else str(num['value'])
        _ar_fig = ''.join(AR_DIGITS[int(ch)] if ch.isdigit() else ch for ch in _plain)
        L.append('   c. Proof: one number from his own record, with its page and its date: %s %s '
                 '(read %s, %s).' % (num['what'], _fig(num['value']), num['date'],
                                     num['source'] or 'no page'))
        L.append('      In the copy it is written in Arabic-Indic digits: %s. The brand file allows '
                 'no Latin digits.' % _ar_fig)
        L.append('      Use that number or none. Do not round it into a different number.')
    else:
        L.append('   c. Proof: no number on this platform yet. Say so in one line, in these words or '
                 'close to them: «%s» The gate reads that line as the proof, and invent none.'
                 % NO_NUMBER_LINE)
    L.append('   d. One ask: the goal above, in one sentence at the end. The ask is put to the')
    L.append('      reader and asks them for something: a request (send, tell, write, share, reply,')
    L.append('      comment, try, pick) or something they want:')
    L.append('        «%s»' % ASK_EXAMPLES[0])
    L.append('        «%s»' % ASK_EXAMPLES[1])
    L.append('      A question that opens by asserting - a negation, or a claim about what you')
    L.append('      think or know - is rhetorical and the gate refuses it:')
    L.append('        «%s»' % RHET_EXAMPLES[0])
    L.append('        «%s»' % RHET_EXAMPLES[1])
    L.append('      No closing question after the ask, and no second ask.')
    L.append('      Known limit, said exactly: it decides when the question opens by')
    L.append('      asserting, which is refused, and when it carries a request or a want, which')
    L.append('      passes. Everything else comes back to you with two buttons, the tag question')
    L.append('      «كلنا عارفين النتيجة، صح؟» among them, because that is a judgement about intent')
    L.append('      and the tool does not pretend to make it.')
    if shape == 'report':
        L.append('   e. The report page, all five, or the gate refuses the piece: the client\'s name,')
        L.append('      the goal, the scores, the report number and the date. Rook asks for the five')
        L.append('      on the piece screen when you log it.')
    L.append('')
    L.append('6. THE RULES THE GATE WILL CHECK, IN FULL')
    L.append('   Every rule below is checked on the copy you hand back. Nothing is checked that is')
    L.append('   not written here.')
    L.append('   - No hashtags at all.')
    L.append('   - No motivational filler, no generic advice, no "you can do it".')
    L.append('   - None of these words: %s' % ' · '.join(words))
    L.append('   - No number that is not the one in slot 5, with its page and its date.')
    L.append('   - Digits in the copy are Arabic-Indic: %s. No Latin digits anywhere.' % AR_DIGITS)
    L.append('   - The name «%s» is one connected word, never broken apart.'
             % (((b.get('identity') or {}).get('name_ar')) or 'راكزا'))
    L.append('   - The tagline «%s» is never a title, and if it appears it is word for word, once.'
             % ((b.get('tagline') or {}).get('text') or ''))
    _promise_ar = (((b.get('promise') or {}).get('text')) if isinstance(b.get('promise'), dict) else '') or ''
    if _promise_ar:
        L.append('   - The promise «%s» carries its condition whenever it appears.' % _promise_ar[:120])
    L.append('   - No link, no domain and no handle anywhere in the copy.')
    L.append('   - No customer count and no result that is not his own number from slot 5.')
    if shape == 'report':
        L.append('   - The report page carries all five: the client\'s name, the goal, the scores,')
        L.append('     the report number and the date. One missing and the piece is refused.')
    L.append('   - The audience is never named by a trade. Not these: %s.'
             % ' · '.join('«%s»' % x for x in ((b.get('audience') or {}).get('excluded_terms') or [])[:6]))
    _smax = int((((b.get('voice') or {}).get('sentence') or {}).get('max_words')) or 0)
    if _smax:
        L.append('   - No sentence longer than %d words. This is a hard cap, not advice.' % _smax)
    _cmax = int((((b.get('color_rules') or {}).get('max_colors')) or 0))
    if _cmax:
        L.append('   - At most %d colours on one surface, one ground and one accent.' % _cmax)
    L.append('   - No rhetorical question. A question is allowed in the first sentence (the hook)')
    L.append('     and in the last one unless it opens by asserting: a negation, or a claim about')
    L.append('     what the reader thinks or knows. A question word at the front never makes it')
    L.append('     rhetorical. Slot 5d shows both directions.')
    _outs = [o.get('what') or '' for o in pillars_data().get('off_topics') or []]
    if _outs:
        L.append('   - None of the topics-out list, in his file: %s.' % ' · '.join(_outs))
    L.append('')
    L.append('7. HOW TO WORK')
    L.append('   Step one: three hooks of the type in slot 3, three different openings. Nothing else.')
    L.append('   Stop there and let him pick one.')
    L.append('   Step two: write the body under the hook he picked, to the structure and the cap.')
    L.append('   Do not write the body before a hook is picked.')
    return {'ok': True, 'text': '\n'.join(L), 'goal': goal, 'hook': hook, 'hook_why': hook_why,
            'hook_source': hook_src, 'stage': stage, 'reader': reader, 'shape': shape,
            'pillar': p['id'], 'topic': t['id'], 'platform': spec.get('id'),
            'format': (fm or {}).get('id') or '', 'cap': cap, 'cap_what': cap_what,
            'number': num, 'no_number_line': '' if num else NO_NUMBER_LINE}


# ------------------------------------------------------------------ فحص المسودة
# The second half of the loop: the brief sets the shape, and this says whether the draft has it.
# Every line is true or false from the text itself. Nothing here scores the writing.
AR_DIGITS = '\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669'
# ------------------------------------------------------------------ is the last sentence an ask
# A word list cannot tell an ask from a rhetorical question: «برد» carries «رد» inside it, so the
# old substring match let a rhetorical closer through, and a real ask phrased the way people ask
# carries no word from any list at all. The difference is who the sentence is put to and whether it
# asks them for something, so the rule is those two things and nothing else:
#   - put to the reader: a second-person form is in it (انت، ـك، نفسك، معاك، ليك، عندك، عايز);
#   - asks them for something: a request verb in the reader's form (send, tell, write, share,
#     reply, comment, try, pick, follow), or a want or an offer (نفسك تعرف، عايز، تحب).
# A question that carries neither asserts something instead of asking, and that is the rhetorical
# question the brand file bans.
# This is a rule of this tool, not the book: the book bans the rhetorical question and does not
# say how to tell one from an ask.
ASK_EXAMPLES = ('ممكن تشرحلي الفكرة ببساطة؟', 'تقدر تبعت كلمة هدف في رسالة؟')
RHET_EXAMPLES = ('انت فاكر إن اللي بعته حد قراه؟', 'مش ده اللي نفسك فيه؟')

# The request verbs, as roots. A token matches when it is one of these, or one of these behind a
# verb prefix, and with an enclitic on the end. Prefixes are the verb ones only: بـ is left out on
# purpose, because it is what turned «برد» into «رد».
REQUEST_ROOTS = ('بعت', 'قول', 'كتب', 'شارك', 'رد', 'كلم', 'ختار', 'جرب', 'سجل', 'بدا',
                 'دخل', 'قرا', 'حمل', 'شوف', 'بص', 'خلي', 'تعال', 'كمل', 'عمل', 'ستخدم',
                 'علق', 'دوس', 'تابع', 'حجز', 'طلب', 'ضيف', 'سيب', 'سأل', 'شير', 'شرح')
# a want, an offer or a softener: the reader wants something, or is asking politely
WANT_ROOTS = ('نفس', 'عايز', 'عاوز', 'تحب', 'محتاج', 'ممكن', 'ياريت', 'سمحت', 'فضلك',
              'تقدر', 'ينفع')
# the want forms that are second person on their own
READER_WANT = ('عايز', 'عاوز', 'تحب', 'محتاج', 'عايزه', 'عاوزه', 'ممكن', 'ياريت', 'ينفع')
# the reader, in forms that carry no verb of their own
READER_WORDS = ('انت', 'انتي', 'انتم', 'انتوا', 'انتو', 'معاك', 'معاكم', 'ليك', 'ليكي',
                'لكم', 'عندك', 'عندكم', 'بتاعك', 'بتاعتك', 'منك', 'فيك', 'عليك', 'عليكي',
                'حضرتك')
# A question is rhetorical only when it opens by asserting something: a negation, or a factive
# claim about what the reader thinks or knows. These are the openers that do that.
RHET_OPENERS = ('مش', 'ما', 'مفيش', 'لا', 'الا', 'هو', 'وانت', 'فاكر', 'متاكد', 'شايف', 'عارف')
# «انت» on its own is not an assertion - «انت جربت الطريقة دي؟» is a real ask. It asserts when the
# next word is a factive: what the reader thinks, knows or is sure of.
FACTIVE = ('فاكر', 'فاكره', 'متاكد', 'متاكده', 'شايف', 'شايفه', 'عارف', 'عارفه', 'مقتنع',
           'حاسس', 'حاسه')
# The question words. They make a sentence a question and never a rhetorical one, so a question
# that opens with one of these is an ask and is read for what it is asking: «ازاي أقيس؟» is an
# ask, and treating the question word itself as the assertion is what refused real asks before.
QUESTION_WORDS = ('ازاي', 'هل', 'ليه', 'فين', 'كام', 'امتى', 'مين', 'ايه', 'طب', 'امتي')
_VERB_PREFIXES = ('وال', 'فال', 'لت', 'و', 'ف', 'ا', 'ت', 'ي', 'ن', 'ه')
_ENCLITICS = ('لنا', 'لهم', 'لي', 'كم', 'كو', 'نا', 'ها', 'ك', 'ه', 'ي', 'وا')


def _ask_roots(tok):
    """Every root one token could be, with a verb prefix or an enclitic taken off. One token at a
    time, so a root can never match across a word boundary or inside a longer word."""
    forms = {tok}
    for p in _VERB_PREFIXES:
        if tok.startswith(p) and len(tok) - len(p) >= 3:
            forms.add(tok[len(p):])
    out = set()
    for f in forms:
        out.add(f)
        for e in _ENCLITICS:
            if f.endswith(e) and len(f) - len(e) >= 2:
                out.add(f[:-len(e)])
    return out


def _opener_token(toks):
    """The first word, with a conjunction in front of it taken off: «ومش ده اللي نفسك فيه؟» opens
    the way «مش ده…» opens."""
    if not toks:
        return ''
    t = toks[0]
    known = set(RHET_OPENERS) | set(QUESTION_WORDS) | {'انت', 'انتي'}
    if t in known:
        return t
    for p in ('و', 'ف'):
        if t.startswith(p) and t[len(p):] in known:
            return t[len(p):]
    return t


# the Arabic question mark and its neighbours sit inside the Arabic block, so a range test does not
# remove them: they are named here
_TOKEN_PUNCT = re.compile('[\u061f\u060c\u061b\u066b\u066c\u061d!?.,;:\\"\u00ab\u00bb()\-\u2013\u2014]+')


def _ask_features(sent):
    t = nrm(sent)
    # the question mark rides on the last token («تجرب؟»), so it is stripped before any root is
    # matched: without this the request verb at the end of a question is invisible
    toks = [_TOKEN_PUNCT.sub('', x) for x in t.split()]
    toks = [x for x in toks if x]
    op = _opener_token(toks)
    roots = set()
    for x in toks:
        roots |= _ask_roots(x)
    reader = any(x in READER_WORDS for x in toks) or any(x in READER_WANT for x in toks) or \
        any(x.endswith('ك') and x[:-1] in WANT_ROOTS for x in toks)
    return {'tokens': toks, 'roots': roots,
            'reader': reader,
            'request': bool(roots & set(REQUEST_ROOTS)),
            'want': bool(roots & set(WANT_ROOTS)),
            'question': ('?' in str(sent)) or ('\u061f' in str(sent)),
            'opener': op,
            'opens_asserting': bool(op) and (op in RHET_OPENERS or
                                             (op in ('انت', 'انتي') and len(toks) > 1
                                              and toks[1] in FACTIVE)),
            'opens_question_word': bool(op) and op in QUESTION_WORDS}


def ask_kind(sent):
    """'ask' | 'rhetorical' | 'statement'.

    A question is rhetorical only when it opens by asserting: a negation, or a factive claim about
    what the reader thinks or knows («انت فاكر…»، «مش ده اللي نفسك فيه؟»). A question word at the
    front makes a sentence a question and never a rhetorical one, so «ازاي أقيس اللي بعمله؟» and
    «هل ينفع تبعتلي التفاصيل؟» are asks. One exception cuts the other way: an asserting opener
    with a want and a request inside it is a real offer («مش عايز تجرب؟»).
    """
    f = _ask_features(sent)
    if f['question']:
        if f['opens_asserting'] and not (f['want'] and f['request']):
            return 'rhetorical'
        return 'ask'
    if f['opens_asserting'] and not (f['want'] and f['request']):
        return 'statement'
    if f['request'] or (f['reader'] and f['want']):
        return 'ask'
    return 'statement'


def closing_question(sent, decision=''):
    """What the last sentence is, and who decided it.

    A question that opens by asserting (a negation, or a claim about what the reader thinks or
    knows) is rhetorical, and the ban refuses it: the rule decided. A question that asks the reader
    for something, a request or a want, is the ask, and the rule decided that too. Everything else
    is a judgement about intent that no rule carries: it comes back as 'yours', with the line, and
    he answers it with two buttons. His answer is recorded with the line and the gate follows it.
    """
    sent = str(sent or '').strip()
    # it is the closing sentence that is being read, so a whole copy passed in is read from its
    # last sentence rather than from its first word
    _parts = [x for x in re.split(r'(?<=[.!?؟])\s+', sent) if x.strip()]
    if _parts:
        sent = _parts[-1]
    f = _ask_features(sent)
    out = {'line': sent, 'question': f['question'], 'verdict': 'none', 'why': '', 'decided_by': ''}
    if not sent or not f['question']:
        return out
    if f['opens_asserting'] and not (f['want'] and f['request']):
        out.update(verdict='rhetorical', decided_by='the rule',
                   why='it opens by asserting rather than asking, so it is the rhetorical question '
                       'the brand bans')
        return out
    if f['request'] or (f['reader'] and f['want']):
        out.update(verdict='ask', decided_by='the rule',
                   why='it is put to the reader and asks them for something')
        return out
    if decision in ('ask', 'rhetorical'):
        out.update(verdict=decision, decided_by='you',
                   why='you read it as %s' % ('an ask' if decision == 'ask' else 'a rhetorical question'))
        return out
    out.update(verdict='yours',
               why='whether this asks the reader for something or asserts something is a judgement '
                   'about intent, and the rule does not carry it')
    return out


def _is_ask_sentence(sent):
    return ask_kind(sent) == 'ask'


def _ar_to_latin_digits(t):
    return ''.join(str(AR_DIGITS.index(ch)) if ch in AR_DIGITS else ch for ch in str(t or ''))


def _sentences(t):
    parts = re.split(r'(?<=[.!?؟])\s+', str(t or '').strip())
    return [x.strip() for x in parts if x.strip()]


def _words(t):
    return [x for x in re.split(r'\s+', str(t or '').strip()) if x]


def _numbers_in(t):
    """Every number written in the text, Latin or Arabic-Indic, as numbers.

    One function with one meaning. There were two with this name - one returning the numbers as they
    were written, one returning integers - and whichever was defined last won, so the shelf's spec
    check, which searches a page for the number he recorded, was handed integers and threw on the first
    field that carried one. Decimals and thousands separators are read as one number, and Arabic-Indic
    digits are read as the number they are."""
    out = []
    for m in re.finditer(r'[0-9][0-9,]*(?:\.[0-9]+)?', _ar_to_latin_digits(t)):
        raw = m.group(0).replace(',', '').rstrip('.')
        try:
            v = float(raw)
        except ValueError:
            continue
        out.append(int(v) if v == int(v) else v)
    return out


def check_draft(pid, draft, pillar=None, topic=None, platform=None, format_id=None, shape=None,
                ask=''):
    """Check a draft against the brief that was given for it. True or false from the text."""
    text = str(draft or '').strip()
    if not text:
        return {'ok': False, 'why': 'There is no draft to check yet.'}
    if not pillar or not topic:
        for e in reversed(read_events()):
            if e.get('kind') == 'piece' and e.get('pid') == pid:
                pillar = pillar or e.get('pillar')
                topic = topic or e.get('topic')
                platform = platform or e.get('platform')
                format_id = format_id or e.get('format')
                break
    spec = content_spec(pillar, topic, platform, format_id, None, shape)
    if not spec.get('ok'):
        return {'ok': False, 'why': spec.get('why') or 'The brief for this piece could not be rebuilt.'}
    b = brand()
    words = _words(text)
    first8 = ' '.join(words[:8])
    rows = []

    def row(name, verdict, said):
        rows.append({'check': name, 'verdict': verdict, 'said': said})

    hook = spec.get('hook') or ''
    if hook == 'question':
        ok = '?' in first8 or '\u061f' in first8
        row('The hook is in the first eight words', 'pass' if ok else 'fail',
            ('The first eight words ask the question.' if ok else
             'The first eight words do not ask anything: make the first sentence a question, and keep it inside eight words.'))
    elif hook == 'surprising number':
        ok = bool(_numbers_in(first8))
        row('The hook is in the first eight words', 'pass' if ok else 'fail',
            ('The first eight words carry a number.' if ok else
             'No number is in the first eight words: put the number that surprises him first, inside eight words.'))
    elif hook == 'before/after':
        marks = ('قبل', 'بعد', 'before', 'after')
        ok = any(m in first8.lower() for m in marks)
        row('The hook is in the first eight words', 'pass' if ok else 'fail',
            ('The first eight words carry the before or the after.' if ok else
             'The first eight words do not carry a before or an after: say the before in one word and the after in the next.'))
    else:
        row('The hook is in the first eight words', 'cannot',
            'The %s hook cannot be told from the text alone: it is a judgement about the writing, and this tool does not score writing.' % (hook or 'chosen'))

    cap = spec.get('cap') or WORD_CAP
    if len(words) > cap:
        row('Inside the word cap', 'fail',
            'The draft runs to %d words and the cap is %d: cut %d words, starting with the second idea.' % (len(words), cap, len(words) - cap))
    else:
        row('Inside the word cap', 'pass', '%d words of %d.' % (len(words), cap))

    if '#' in text:
        row('No hashtag', 'fail', 'A hashtag is in the draft: take every hashtag out, the copy carries none.')
    else:
        row('No hashtag', 'pass', 'No hashtag in the draft.')

    banned = [x for x in ((b.get('banned') or {}).get('words') or []) if nrm(x) and nrm(x) in nrm(text)]
    if banned:
        row('None of the brand\'s banned words', 'fail',
            'These words are on the brand\'s banned list: %s. Write the sentence without them.' % ' · '.join(banned[:4]))
    else:
        row('None of the brand\'s banned words', 'pass', 'None of the banned words is in the draft.')

    num = spec.get('number') or {}
    if num:
        want = num.get('value')
        try:
            want_n = float(want)
        except (TypeError, ValueError):
            want_n = None
        found = _numbers_in(text)
        if want_n is not None and any(abs(f - want_n) < 1e-9 for f in found):
            row('The proof number is the one he was given', 'pass',
                'The number %s is in the draft.' % _fig(want))
        elif found:
            row('The proof number is the one he was given', 'fail',
                'The brief gave one number, %s, and the draft carries %s instead: put the number from the brief back, with its page and its date.'
                % (_fig(want), ', '.join(str(f) for f in found[:3])))
        else:
            row('The proof number is the one he was given', 'fail',
                'No number is in the draft: the proof is %s from his own record, with its page and its date.' % _fig(want))
    else:
        row('The proof number is the one he was given', 'cannot',
            'No reading on this platform yet, so the brief named no number to check against.')

    sents = _sentences(text)
    last = sents[-1] if sents else ''
    # the hook may be a question of its own; the ask is counted in the sentences after it
    body_asks = len([x for x in sents[1:] if ('?' in x or '\u061f' in x)])
    # the same rule the gate uses: put to the reader, and asking them for something
    _cq = closing_question(last, ask) if last else {'verdict': 'none', 'why': '', 'decided_by': ''}
    last_kind = {'ask': 'ask', 'rhetorical': 'rhetorical'}.get(_cq['verdict'], 'statement')
    if not last:
        row('One ask, at the end', 'cannot', 'There is no sentence to check at the end.')
    elif len(sents) == 1:
        row('One ask, at the end', 'cannot',
            'The draft is one sentence, so the ask at the end cannot be told from the hook: this line is yours to check.')
    elif last_kind == 'ask':
        row('One ask, at the end', 'pass' if body_asks == 1 else 'fail',
            ('The last sentence is the one ask.' if body_asks == 1 else
             'There are %d questions after the hook and one ask is allowed: keep the last one and turn the others into statements.' % body_asks))
    elif last_kind == 'rhetorical':
        row('One ask, at the end', 'fail',
            'The last sentence is a question that asserts something instead of asking for it, and '
            'the brand refuses the rhetorical question. Ask the reader for something: a request '
            '(send, tell, write, share, reply, comment, try, pick) or something they want.')
    elif _cq['verdict'] == 'yours':
        row('One ask, at the end', 'you',
            _cq['why'] + '. Does this line ask the reader for something, or does it assert '
            'something? Your answer is recorded with the line and the gate follows it.')
    else:
        row('One ask, at the end', 'cannot',
            'The last sentence is not a question and carries no request, so whether it is an ask '
            'cannot be told from the text: this line is yours to check.')

    row('One idea only', 'cannot',
        'How many ideas a draft carries is a judgement about the writing, and this tool does not score writing.')

    fails = [r for r in rows if r['verdict'] == 'fail']
    res = {'ok': True, 'pid': pid, 'rows': rows, 'failed': len(fails),
           'checked': len([r for r in rows if r['verdict'] != 'cannot']),
           'cannot': len([r for r in rows if r['verdict'] == 'cannot']),
           'at': time.strftime('%Y-%m-%d %H:%M'), 'hook': hook, 'cap': cap,
           'words': len(words)}
    prev = [e for e in read_events() if e.get('kind') == 'draft_check' and e.get('pid') == pid]
    res['previous'] = (prev[-1].get('failed') if prev else None)
    log_event(kind='draft_check', pid=pid, failed=res['failed'], checked=res['checked'],
              words=len(words), hook=hook, at=res['at'],
              said=[r['check'] for r in fails])
    return res


def last_draft_check(pid=None):
    rows = [e for e in read_events() if e.get('kind') == 'draft_check']
    if pid:
        rows = [e for e in rows if e.get('pid') == pid]
    return rows[-1] if rows else None


def brief_set(count=1, platform=None, lang=None, shape=None):
    """Several pieces for one day, each with a different angle.

    The angles come from what the record already knows: the pillar furthest below its planned
    share, the least used topic inside it, then the next pillars by the same rule. Nothing about
    his numbers is invented, and if the pillars cannot supply as many different angles as he
    asked for, it says so instead of printing one brief with a number on it."""
    try:
        count = max(1, min(4, int(count)))
    except Exception:  # noqa: BLE001
        count = 1
    a = decide()
    if not a.get('ok') or not a.get('is_content'):
        return {'ok': True, 'asked': count, 'count': 0, 'briefs': [], 'short': False,
                'why': (a.get('why') or 'Today is not a content day: the stage is not past launch.'),
                'short_note': ''}
    pillars = pillars_data().get('pillars') or []
    ids = [p['id'] for p in pillars]
    names = {p['id']: p.get('title') or '' for p in pillars}
    st = state_model()
    mix, mix_is_default = planned_mix(ids)
    total = st['published_total'] or 0
    gaps = {}
    for i in ids:
        actual = (st['per_pillar'].get(i, 0) / total * 100.0) if total else 0.0
        gaps[i] = round(actual - mix.get(i, 0.0), 1)
    picks, used = [], set()

    def add(pillar, topic_id, topic_title, reason, source):
        if len(picks) >= count:
            return
        if (pillar, topic_id) in used:
            return
        used.add((pillar, topic_id))
        picks.append({'pillar': pillar, 'pillar_title': names.get(pillar, ''),
                      'topic': topic_id, 'topic_title': topic_title or '',
                      'reason': reason, 'source': source})

    def _gap_words(pillar):
        g = gaps.get(pillar, 0.0)
        if g < 0:
            return 'pillar %s is %.1f points below its planned share' % (pillar_label(pillar), abs(g))
        if g > 0:
            return 'pillar %s is already %.1f points above its planned share' % (pillar_label(pillar), g)
        return 'pillar %s is level with its planned share' % pillar_label(pillar)

    if a.get('topic_from') == 'month':
        first_reason = ('today’s decision: the month you set picked this topic, and it is the least '
                        'used of the month’s topics')
    else:
        first_reason = ('today’s decision: %s and this is its least used topic'
                        % _gap_words(a.get('pillar')))
    add(a.get('pillar'), a.get('topic'), a.get('topic_title'), first_reason,
        'your record against the planned mix')
    # one topic from each pillar in turn, the furthest-behind pillar first, so the angles differ
    # by pillar as well as by topic
    by_pillar = {}
    for pillar in sorted(ids, key=lambda i: (gaps[i], ids.index(i))):
        topics = (next((p for p in pillars if p['id'] == pillar), {}) or {}).get('topics') or []
        by_pillar[pillar] = sorted([(st['per_topic'].get('%s/%s' % (pillar, t['id']), 0), n, t)
                                    for n, t in enumerate(topics)], key=lambda x: (x[0], x[1]))
    deepest = max([len(v) for v in by_pillar.values()] or [0])
    for rank in range(deepest):
        for pillar in by_pillar:
            if len(picks) >= count:
                break
            rows = by_pillar[pillar]
            if rank >= len(rows):
                continue
            used_n, _n, t = rows[rank]
            add(pillar, t['id'], t.get('title'),
                '%s; this topic has %d published pieces' % (_gap_words(pillar), used_n),
                'your record against the planned mix')
    out = []
    for p in picks:
        sp = content_spec(p['pillar'], p['topic'], platform, None, lang, shape)
        out.append(dict(p, brief=sp, text=(sp or {}).get('text') or '',
                        hook=(sp or {}).get('hook') or '', hook_why=(sp or {}).get('hook_why') or '',
                        hook_source=(sp or {}).get('hook_source') or '',
                        cap=(sp or {}).get('cap'), cap_what=(sp or {}).get('cap_what') or ''))
    short = len(out) < count
    note = ''
    if short:
        note = ('Only %d different angle%s exist in the pillars today, so %d %s offered rather than '
                'the same brief with a number on it.'
                % (len(out), '' if len(out) == 1 else 's', len(out),
                   'is' if len(out) == 1 else 'are'))
    return {'ok': True, 'asked': count, 'count': len(out), 'briefs': out, 'short': short,
            'short_note': note, 'why': '', 'mix_is_default': mix_is_default}


def _judge_piece(piece, text, brief):
    """The judge over a finished piece, with the evidence it was written from."""
    import piece_judge
    goal = ''
    try:
        import chain as _chain
        goal = _chain.answer_for(piece, 'goal')
    except Exception:  # noqa: BLE001
        goal = ''
    return piece_judge.judge(piece.get('piece_type') or '', piece.get('platform') or '', {},
                             words={'on_screen': text, 'caption': ''}, action=goal, sources='',
                             fact=piece.get('fact') or '', evidence=brief)


def _review_line(fmt_check, judged):
    """One line for the screen: what the review found, the unsupported part first."""
    w = (judged or {}).get('writing') or {}
    if w.get('unsupported'):
        u = w['unsupported'][0]
        return 'الجزء ده مش مسنود: «%s» — %s' % (str(u.get('text') or '')[:80], u.get('why') or '')
    if not w.get('clean') and w.get('said'):
        return w['said']
    if not (fmt_check or {}).get('ok'):
        return (fmt_check or {}).get('line') or 'the format does not hold'
    if w.get('evidence_note'):
        return w['evidence_note']
    return 'مفيش حاجة مش مسنودة: الشكل والقواعد والدليل كله متطابق.'


def _ingest_captions(payload):
    import ingest as _ing
    return _ing.ingest_captions(str(payload.get('tool') or 'rook-writing'),
                                str(payload.get('collection') or 'research'),
                                payload.get('path') or '',
                                {'title': payload.get('title') or ''},
                                language=payload.get('language') or 'unknown')


def _ev_state(brief):
    import evidence as _ev
    return _ev.state(brief)


def _source_for():
    """The lookup the prompt uses for its material slot: the passage that answers a rule, or nothing."""
    import sources
    return sources.passage_for


def _memory(piece=None):
    """What he published and what came back, for the prompt: the pieces near this one when there is a
    piece, and his whole record when there is not."""
    import piece_memory
    if piece:
        return piece_memory.brief(piece.get('pillar') or None, piece.get('topic') or None,
                                  same_type=piece.get('piece_type') or None)
    return piece_memory.brief()


def _brand_line():
    """The brand as a prompt reads it: its name and its line, or nothing when there is no brand."""
    b = brand()
    if not b.get('ok'):
        return None
    ident = b.get('identity') or {}
    name = str(ident.get('name_latin') or ident.get('name_ar') or '').strip()
    if not name:
        return None
    # the whole kit, not a trimmed line: the prompt prints the decisions this layer can break, and
    # the same kit is what checks the answer
    return b


def _rendered(v):
    """A rendering in the record is sometimes the words and sometimes a small record holding them."""
    if isinstance(v, dict):
        return str(v.get('text') or v.get('title') or v.get('rendering') or '').strip()
    return str(v or '').strip()


def piece_brief(pillar=None, topic_id=None, platform=None, format_id=None, lang=None):
    """البريَيف اللي بياخده معاه. إنجليزي، والكوبي عربي، وكل رقم متشيك أو غايب."""
    b = brand()
    if not b.get('ok'):
        return {'ok': False, 'why': b.get('why') or 'No brand file next to the app.'}
    pillars = pillars_data().get('pillars') or []
    if not pillars:
        return {'ok': False, 'why': 'No pillars file next to the app (seed/pillars.json).'}
    r = renderings_data()
    specs = platform_specs()
    if not specs:
        return {'ok': False, 'why': 'No platform file next to the app (platforms/).'}
    spec = next((s for s in specs if s['id'] == platform), None) or specs[0]
    fm = next((f for f in spec.get('formats') or [] if f['id'] == format_id), None)
    if not fm and spec.get('formats'):
        fm = spec['formats'][0]
    if not fm:
        return {'ok': False, 'why': 'Platform %s has no formats.' % spec.get('id')}
    shape = fm.get('gate_shape') or 'post'
    p = next((x for x in pillars if x['id'] == pillar), None) or pillars[0]
    topics = p.get('topics') or []
    if not topics:
        return {'ok': False, 'why': 'Pillar %s has no topics in the pillars file.' % ad(p['id'])}
    t = next((x for x in topics if x['id'] == topic_id), None) or topics[0]

    name_ar = (b.get('identity') or {}).get('name_ar') or 'راكزا'
    name_en = ((b.get('identity') or {}).get('name_latin') or 'rakza').title()
    aud_en = r.get('audience_definition') or ''
    tag = (b.get('tagline') or {}).get('text') or ''
    p_en = (r.get('pillars') or {}).get(p['id']) or ''
    tt = (r.get('topics') or {}).get(t['id']) or {}
    t_en, d_en = tt.get('title') or '', tt.get('desc') or ''
    terms = (b.get('audience') or {}).get('excluded_terms') or []
    pal = b.get('palette') or []
    words = (b.get('banned') or {}).get('words') or []
    outs = [o.get('what') or '' for o in pillars_data().get('off_topics') or []]

    L = ['ROOK - BRIEF FOR ONE PIECE', '']
    if lang and lang in LANG_LINES:
        L.append(LANG_LINES[lang])
    L.append('Brand: %s. Platform: %s. Format: %s.' % (name_en, spec.get('name'), fm.get('name')))
    L.append('Pillar: %s%s' % (p_en, ('  (Arabic: «%s»)' % p['title']) if p_en else ''))
    L.append('Topic: %s%s' % (t_en, ('  (Arabic: «%s»)' % t['title']) if t_en else ''))
    L.append('')
    L.append('Lines in English are renderings of the Arabic originals. The Arabic is the original.')
    L.append('')
    L.append('AUDIENCE')
    if aud_en:
        L.append(aud_en)
    if terms:
        L.append('Never by trade: %s.' % ' · '.join('«%s»' % x for x in terms[:3]))
    L.append('')
    L.append('WHAT THE PIECE HAS TO SAY')
    if d_en:
        L.append(d_en)
    L.append('Arabic original, from the pillars file: «%s»' % (t.get('desc') or t.get('title') or ''))
    L.append('')
    L.append('SHAPE AND LENGTH')
    ratio = (fm.get('ratio') or {}).get('value')
    bits = []
    if ratio:
        bits.append('Ratio %s (book default, Ch 171 section 2).' % ratio)
    for bl in fm.get('book_lengths') or []:
        bits.append('The book plans a %s (Ch 171 section 3).' % bl)
    if fm.get('note'):
        # the format's own line carries its page and its read date, like every other figure
        bits.append('%s (read %s, %s).' % (str(fm['note']).rstrip('.'),
                                           fm.get('spec_checked') or 'no date',
                                           fm.get('spec_source') or 'no source'))
    if bits:
        L.append(' '.join(bits))
    organic = [v for v in (spec.get('verified') or []) if 'ads only' not in (v.get('flags') or [])
               and 'api only' not in (v.get('flags') or [])]
    flds = fm.get('fields') or {}
    tver_all = [dict(k=k, **v) for k, v in flds.items() if v.get('value') and v.get('checked')]
    # A figure is printed once. The same fact reaches this card from the platform file and
    # from the per-format spec, and a fact published in both the ads guide and the developer
    # API used to land in two groups. The key is the figure and the page it was read from.
    _seen = set()

    def _fresh(rows):
        out = []
        for r in rows:
            key = (re.sub(r'\s+', ' ', str(r.get('value') or '')).strip().lower(),
                   str(r.get('source') or '').strip().lower())
            if key in _seen:
                continue
            _seen.add(key)
            out.append(r)
        return out

    def _facts(rows):
        return '; '.join('%s %s (read %s, %s)'
                         % (v.get('label'), v.get('value'), v.get('checked') or 'no date',
                            v.get('source') or 'no source') for v in rows)

    _spec_ads = [v for v in (spec.get('verified') or []) if 'ads only' in (v.get('flags') or [])
                 and 'api only' not in (v.get('flags') or [])]
    _spec_api = [v for v in (spec.get('verified') or []) if 'api only' in (v.get('flags') or [])]
    tver = _fresh([v for v in tver_all if 'ads only' not in (v.get('flags') or [])
                   and 'api only' not in (v.get('flags') or [])])
    if tver:
        L.append('From %s\'s own page for %s: %s.' % (spec.get('name'), fm.get('name'), _facts(tver)))
    ads_only = _fresh(_spec_ads + [v for v in tver_all if 'ads only' in (v.get('flags') or [])
                                   and 'api only' not in (v.get('flags') or [])])
    api_only = _fresh(_spec_api + [v for v in tver_all if 'api only' in (v.get('flags') or [])])
    for label, group in (('Published for ads only, not for organic posts', ads_only),
                         ('Published in the platform\'s developer API, not in its consumer help',
                          api_only)):
        if group:
            L.append('%s: %s.' % (label, _facts(group)))
    tunk = [v.get('label') for k, v in flds.items()
            if not v.get('value') and not (k == 'ratio' and ratio)]
    if tunk:
        L.append('Not verified for this piece yet: %s. Rook does not guess these.'
                 % ', '.join(tunk))
    ver = _fresh(organic)
    if ver:
        L.append('From %s\'s own page: %s.' % (spec.get('name'), _facts(ver)))
    unknown = [v.get('label') for v in (spec.get('fields') or {}).values()
               if not v.get('value') and v.get('label') not in tunk]
    if unknown:
        L.append('Not verified yet: %s. Rook does not guess these.'
                 % ', '.join(unknown))
    L.append('')
    L.append('LANGUAGE')
    L.append('The copy is Arabic, written in Egyptian Arabic, for an Arabic audience. '
             'No Latin words inside the copy.')
    L.append('')
    L.append('HASHTAGS')
    L.append('None. The copy carries no hashtags at all.')
    L.append('')
    L.append('RULES IT MUST MEET')
    for rid, text in BRIEF_RULES:
        if '%s' in text:
            text = text % (tag if rid == 'L4' else name_ar)
        L.append('- ' + text)
    L.append('')
    L.append('COLOURS, BY NAME ONLY')
    L.append(' · '.join('%s %s' % (c['id'], c['hex']) for c in pal
                        if c['id'] not in ('app_bg', 'app_panel', 'teal_deep')))
    L.append('One dominant ground, at most three colours, orange is one element, no gradients.')
    L.append('')
    L.append('NEVER')
    L.append('- No customer number and no result that is not real.')
    if words:
        wl = _wrap(words)
        L.append('- None of these Arabic words: ' + wl[0])
        for extra in wl[1:]:
            L.append('  ' + extra)
    if outs:
        L.append('- None of these subjects (Arabic, the topics-out list):')
        for x in outs:
            L.append('  - ' + x)
    L += ['', 'One idea only.']
    text = '\n'.join(L)
    bsrc = b.get('source') or {}
    files = [
        {'role': ROLE_BRAND, 'what': 'the fence', 'value': 'brand.json %s' % (bsrc.get('version') or 'no version'),
         'source': 'brand-src/brand.json, imported into seed/brand.json by tools/seed_brand.py%s'
                   % ((' · sha %s' % bsrc['sha_brand']) if bsrc.get('sha_brand') else '')},
        {'role': ROLE_BOOK, 'what': 'the method',
         'value': '%d pillars · this topic: «%s»' % (len(pillars), t.get('title') or ''),
         'source': 'the book, through seed/pillars.json'},
        {'role': ROLE_PLATFORM, 'what': 'the moving numbers',
         'value': '%s · %s' % (spec.get('name'), fm.get('name')),
         'source': 'platforms/%s%s' % (spec.get('file') or (spec.get('id') + '.json'),
                                       (' · read %s' % spec['last_read']) if spec.get('last_read')
                                       else ' · not read yet')},
        {'role': ROLE_TOOL, 'what': 'the English lines, which are not a source',
         'value': '%d topic renderings' % len(r.get('topics') or {}),
         'source': "seed/renderings.json — written for this tool, not the book's words"},
    ]
    return {'ok': True, 'text': text, 'platform': spec['id'], 'format': fm['id'],
            'shape': shape, 'pillar': p['id'], 'topic': t['id'], 'files': files,
            'brand_version': (b.get('source') or {}).get('version')}


# ------------------------------------------------------------------ الاستثناءات
def exceptions_list():
    out = []
    try:
        with open(EXC_PATH, encoding='utf-8') as f:
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    out.append(json.loads(ln))
                except Exception:  # noqa: BLE001
                    continue
    except Exception:  # noqa: BLE001
        return []
    return out


def write_exc_md(rows):
    """نفس شكل سجل الدليل، وبيتكتب من السجل نفسه، فمفيش نسختين بيختلفوا."""
    head = ('# سجل الاستثناءات — راكزا\n\n'
            '**Rook بيكتب الصف هنا لما تحتفظ بالكسر وتكتب السبب.** '
            'قاعدة الدليل: الاستثناء بيتكتب، مش بيتقال.\n\n'
            '| التاريخ | السطح | رقم القاعدة | الاستثناء | السبب | مين وافق | مراجعة |\n'
            '|---|---|---|---|---|---|---|\n')
    body = ''
    for r in rows:
        body += '| %s | %s | %s | %s | %s | %s | %s |\n' % (
            r.get('date', ''), r.get('surface', ''), r.get('rule', ''),
            r.get('what', ''), r.get('reason', ''), r.get('by', ''), r.get('review', ''))
    tail = ('\n**تلات استثناءات على نفس القاعدة = القاعدة بتتصلح، مش الاستثناء الرابع '
            'بيترفض.**\n')
    try:
        with open(EXC_MD, 'w', encoding='utf-8') as f:
            f.write(head + body + tail)
    except Exception:  # noqa: BLE001
        pass


def add_exception(rule, surface, what, reason):
    row = {'ts': time.strftime('%Y-%m-%d %H:%M'),
           'date': time.strftime('%Y-%m-%d'),
           'review': time.strftime('%Y-%m-%d', time.localtime(time.time() + 30 * 86400)),
           'rule': rule, 'surface': surface, 'what': what, 'reason': reason, 'by': 'owner'}
    try:
        append_line(EXC_PATH, row)
    except Exception:  # noqa: BLE001
        pass
    log_event(kind='exception', rule=rule, surface=surface, reason=reason)
    write_exc_md(exceptions_list())
    return row


def audit(days=7):
    """بدل ورقة الفحص: بيقرا اللي اتنشر ويقول اللي برّه. ولو مفيش حاجة، بيسكت."""
    ev = [e for e in read_events() if e.get('kind') == 'piece']
    now = time.time()

    def t(e):
        try:
            return time.mktime(time.strptime(e.get('ts'), '%Y-%m-%d %H:%M'))
        except Exception:  # noqa: BLE001
            return None

    pub = [e for e in ev if (t(e) or 0) >= now - days * 86400 and e.get('published')]
    if not brand().get('ok'):
        return {'days': days, 'pieces': len(pub), 'unchecked': [], 'exceptions': {},
                'fix_rule': [],
                'lines': [{'text': 'No brand file to check against, so nothing was checked. '
                                   'Run tools/seed_brand.py.', 'quiet': True}]}
    order = {'locked': 0, 'banned': 1, 'out': 2, 'guided': 3}
    per_rule, unchecked = {}, {}
    for e in pub:
        for f in e.get('flags') or []:
            r = f.get('rule')
            d = per_rule.setdefault(r, {'rule': r, 'n': 0,
                                        'line': f.get('short') or f.get('line') or '',
                                        'kind': f.get('kind') or 'locked'})
            d['n'] += 1
        for u in e.get('unchecked') or []:
            k = u.get('rule')
            d = unchecked.setdefault(k, {'rule': k, 'n': 0, 'needs': u.get('needs') or ''})
            d['n'] += 1
    exc = {}
    for r in exceptions_list():
        exc[r.get('rule')] = exc.get(r.get('rule'), 0) + 1
    lines = []
    if not pub:
        lines.append({'text': 'No published piece in the last %d days, so there is nothing to '
                              'audit.' % days, 'quiet': True})
    elif not per_rule:
        lines.append({'text': 'Nothing fell outside the locked rules it could read in the last '
                              '%d days.' % days, 'quiet': True})
    else:
        for r in sorted(per_rule.values(), key=lambda x: (order.get(x['kind'], 9), -x['n'])):
            label = {'out': 'topics-out', 'banned': 'banned',
                     'digits': 'digits'}.get(r['rule'], r['rule'])
            lines.append({'text': '%s · %d of %d pieces: %s'
                                  % (label, r['n'], len(pub), r['line']),
                          'quiet': False})
    return {'days': days, 'pieces': len(pub), 'lines': lines,
            'unchecked': [unchecked[k] for k in
                          sorted(unchecked,
                                 key=lambda k: (k[:1], int(re.sub(r'\D', '', k) or 0)))],
            'exceptions': exc,
            'fix_rule': [k for k, n in exc.items() if n >= 3]}


# ------------------------------------------------------------------ الذاكرة
def _drawn_from(evs, what):
    """السجل اللي اتسحبت منه الجملة: كام حدث، وإمتى."""
    stamps = sorted(str(e.get('ts') or '') for e in evs if e.get('ts'))
    one = {'role': ROLE_RECORD, 'what': what, 'n': len(evs),
           'when': (stamps[0] if len(stamps) == 1 else
                    ('%s to %s' % (stamps[0], stamps[-1]) if stamps else ''))}
    return [one]


def memory():
    """اللي السجل بيقدر يقوله بجد. ولو السجل رفيع، بيقول إنه رفيع."""
    ev = read_events()
    pieces = [e for e in ev if e.get('kind') == 'piece']
    readings = [e for e in ev if e.get('kind') == 'reading']
    objections = [e for e in ev if e.get('kind') == 'objection' and e.get('text')]
    stages = [e for e in ev if e.get('kind') == 'stage']
    if not ev:
        return {'lines': [], 'span_days': 0, 'thin': True,
                'note': 'The record is empty. Nothing true can be said about a pattern yet.'}

    def ts(e):
        try:
            return time.mktime(time.strptime(e.get('ts'), '%Y-%m-%d %H:%M'))
        except Exception:  # noqa: BLE001
            return None

    stamps = [ts(e) for e in ev if ts(e)]
    span_days = int((max(stamps) - min(stamps)) / 86400) if len(stamps) > 1 else 0
    now = time.time()
    lines = []
    thin_all = span_days < 21

    # اللي بيتجنبه: عمود من غير قطع
    ids = [p['id'] for p in pillars_data().get('pillars') or []]
    per = {}
    for e in pieces:
        per[e.get('pillar')] = per.get(e.get('pillar'), 0) + 1
    empty = [pid for pid in ids if per.get(pid, 0) == 0]
    if empty and span_days >= 7:
        if len(empty) == 1:
            said = 'Pillar %s has had no piece' % ad(empty[0])
        elif len(empty) == len(ids):
            said = 'No pillar has had a piece'
        else:
            said = 'Pillars %s and %s have had no piece' % (
                ', '.join(ad(x) for x in empty[:-1]), ad(empty[-1]))
        lines.append({'text': '%s in %d days of record.' % (said, span_days),
                      'thin': thin_all, 'basis': '%d days of record' % span_days,
                      'from': _drawn_from(pieces, 'published piece events')})

    # موضوع واقف في الفكرة
    for e in pieces:
        if e.get('published'):
            continue
        t = ts(e)
        if not t:
            continue
        later = [x for x in stages if x.get('pid') == e.get('pid')]
        if not later and (now - t) / 86400 >= 7:
            tt = topic_by_id(e.get('topic')) or {}
            name = tt.get('title') or e.get('topic') or ''
            if not name:
                name = 'the piece logged %s' % str(e.get('ts') or '')[:10]
            lines.append({'text': ('«%s» has sat in idea for %d days.' if not name.startswith('the piece logged')
                                   else '%s has sat in idea for %d days.')
                                  % (name, int((now - t) / 86400)),
                          'thin': thin_all, 'basis': 'one piece, %d days' % int((now - t) / 86400),
                          'from': _drawn_from([e], 'the piece event') +
                                  _drawn_from(later, 'stage events for it')})

    # اللي بيسمعه متكرر
    counts = {}
    for o in objections:
        counts[o['text']] = counts.get(o['text'], 0) + 1
    for text, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        if n >= 2:
            how = 'twice' if n == 2 else ('%d times' % n)
            lines.append({'text': 'You have heard the same objection %s: «%s»' % (how, text),
                          'thin': thin_all, 'basis': '%d recorded objections' % len(objections),
                          'from': _drawn_from([o for o in objections if o.get('text') == text],
                                              'objection lines with that text')})

    # اللي قال إنه هيعمله ولم يعمله: شرائح عدّت من غير قطعة
    wk = week_state()
    rhythm = [r for r in wk.get('rhythm') or [] if r.get('topic')]
    if rhythm and span_days >= 7:
        days_with_piece = set()
        for e in pieces:
            t = ts(e)
            if t:
                days_with_piece.add(time.strftime('%Y-%m-%d', time.localtime(t)))
        missed = 0
        for i in range(min(span_days, 28)):
            d = time.localtime(now - i * 86400)
            wd = d.tm_wday
            if any(r.get('day') == wd for r in rhythm) and time.strftime('%Y-%m-%d', d) not in days_with_piece:
                missed += 1
        if missed:
            lines.append({'text': '%d scheduled days in the last %d passed with nothing logged.'
                                  % (missed, min(span_days, 28)),
                          'thin': thin_all, 'basis': '%d days of record' % span_days,
                          'from': [{'what': 'rhythm rows', 'n': len(rhythm),
                                    'when': 'from your settings'},
                                   {'what': 'days with a logged piece', 'n': len(days_with_piece),
                                    'when': '%d days of record' % span_days}]})

    note = ''
    if not lines:
        note = ('The record is %d days old. Nothing repeats yet, and I will not call a first '
                'occurrence a pattern.' % span_days)
    return {'lines': lines[:4], 'span_days': span_days, 'thin': thin_all, 'note': note,
            'counts': {'pieces': len(pieces), 'readings': len(readings),
                       'objections': len(objections)}}


# ------------------------------------------------------------------ الحفظ
# نسخة كل يوم في مكانين، وفحص للسجل عند كل تشغيل. السجل نفسه ملفات بالإضافة.
BACKUP_DIR = os.path.join(os.path.expanduser('~'), 'Rook-backups')
BACKUP_KEEP = 14


def second_backup_dir():
    """النسخة التانية في مجلد تاني. لو اتحدد مسار في الإعدادات، هو اللي يمشي.
    ومكانها الافتراضي جوه مجلد بياناته، مش جوه مجلد البرنامج: التحديث بيستبدل مجلد
    البرنامج، ولو البرنامج متسطب في Program Files الكتابة هناك بتفشل في صمت."""
    d = str(load_config().get('backup_dir') or '').strip()
    return os.path.expanduser(d) if d else os.path.join(DATA_DIR, 'backups')


def data_files():
    return [p for p in (CONFIG_PATH, EVENTS, EXC_PATH) if os.path.isfile(p)]


def backups_in(d):
    out = []
    try:
        for n in os.listdir(d):
            if n.startswith('rook-') and n.endswith('.zip'):
                p = os.path.join(d, n)
                out.append((os.path.getmtime(p), p))
    except Exception:  # noqa: BLE001
        return []
    return sorted(out, reverse=True)


def newest_backup():
    """أحدث نسخة، ولو الاتنين موجودين بنفس الاسم، اللي في مجلد النسخ هو اللي يتعرض."""
    cands = []
    for i, d in enumerate((BACKUP_DIR, second_backup_dir())):
        for m, p in backups_in(d):
            cands.append((os.path.basename(p), -i, m, p))
    if not cands:
        return None
    cands.sort(reverse=True)
    return (cands[0][2], cands[0][3])


def prune(d, keep=BACKUP_KEEP):
    for _, p in backups_in(d)[keep:]:
        try:
            os.remove(p)
        except Exception:  # noqa: BLE001
            pass


def backup_now(force=False):
    """نسخة اليوم: zip في مجلد النسخ، ونسخة تانية في مجلد تاني. القديم بيتشال بعد 14."""
    files = data_files()
    if not files:
        return {'ok': False, 'why': 'Nothing to back up yet.'}
    try:
        os.makedirs(BACKUP_DIR, exist_ok=True)
    except Exception as e:  # noqa: BLE001
        return {'ok': False, 'why': 'No backup folder: %s' % e}
    dst = os.path.join(BACKUP_DIR, 'rook-%s.zip' % time.strftime('%Y-%m-%d'))
    if os.path.exists(dst) and not force:
        # نسخة اليوم بتتحدث لو السجل اتغير بعدها، فمش نسخة من أول الصبح وبس
        newest_data = max(os.path.getmtime(x) for x in files)
        if os.path.getmtime(dst) >= newest_data:
            return {'ok': True, 'path': dst, 'skipped': True}
    tmp = dst + '.tmp'
    try:
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as z:
            for p in files:
                z.write(p, os.path.basename(p))
        os.replace(tmp, dst)
    except Exception as e:  # noqa: BLE001
        try:
            os.remove(tmp)
        except Exception:  # noqa: BLE001
            pass
        return {'ok': False, 'why': 'The backup did not finish: %s' % e}
    second = second_backup_dir()
    copied = ''
    if os.path.abspath(second) != os.path.abspath(BACKUP_DIR):
        try:
            os.makedirs(second, exist_ok=True)
            target = os.path.join(second, os.path.basename(dst))
            shutil.copy2(dst, target)
            copied = target
        except Exception:  # noqa: BLE001
            copied = ''
    prune(BACKUP_DIR)
    if copied:
        prune(second)
    return {'ok': True, 'path': dst, 'second': copied, 'files': len(files)}


def backup_watch():
    while True:
        try:
            backup_now()
        except Exception:  # noqa: BLE001
            pass
        time.sleep(1800)


def data_health():
    """بيفحص السجل عند كل تشغيل، ويقول اللي لقاه ومكان النسخة. مش بيفتح فاضي."""
    h = {'ok': True, 'missing': False, 'findings': [], 'data_dir': DATA_DIR,
         'events_path': EVENTS, 'settings_path': CONFIG_PATH,
         'events': 0, 'unreadable': 0, 'bytes': 0,
         'backup_dir': BACKUP_DIR, 'second': second_backup_dir(), 'newest': None}
    nb = newest_backup()
    if nb:
        h['newest'] = {'path': nb[1],
                       'when': time.strftime('%Y-%m-%d %H:%M', time.localtime(nb[0]))}

    def where_backup():
        if h['newest']:
            return 'The newest backup is %s from %s.' % (h['newest']['path'], h['newest']['when'])
        return 'There is no backup yet, so nothing can be put back.'

    if os.path.isfile(CONFIG_PATH) and read_json(CONFIG_PATH, None) is None:
        h['ok'] = False
        h['findings'].append({'level': 'bad', 'text':
            'settings.json cannot be read. It is untouched at %s. %s'
            % (CONFIG_PATH, where_backup())})
    if not os.path.isfile(EVENTS):
        if h['newest']:
            # كان فيه سجل، ومش موجود، وفيه نسخة: ده مش تشغيل جديد، ده حاجة ضاعت
            h['ok'] = False
            h['missing'] = True
            h['findings'].append({'level': 'bad', 'text':
                'The record file is not there: %s. Nothing has been created in its place. %s'
                % (EVENTS, where_backup())})
        return h
    try:
        h['bytes'] = os.path.getsize(EVENTS)
        with open(EVENTS, encoding='utf-8', errors='replace') as f:
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                h['events'] += 1
                try:
                    json.loads(ln)
                except Exception:  # noqa: BLE001
                    h['unreadable'] += 1
    except Exception as e:  # noqa: BLE001
        h['ok'] = False
        h['findings'].append({'level': 'bad', 'text':
            'The record at %s could not be read: %s. %s' % (EVENTS, e, where_backup())})
        return h
    if h['unreadable']:
        h['ok'] = False
        h['findings'].append({'level': 'bad', 'text':
            ('%d of %d lines in the record cannot be read, so one write was cut short. '
             'The file is untouched at %s and every other line still counts. %s'
             % (h['unreadable'], h['events'], EVENTS, where_backup()))})
    return h


def restore_from_backup(path=None):
    """بيرجّع نسخة فوق البيانات، وبيحتفظ بالحالي جنبه قبل ما يلمسه."""
    src = path or ((newest_backup() or (None, None))[1])
    if not src or not os.path.isfile(src):
        return {'ok': False, 'why': 'No backup file to restore from.'}
    stamp = time.strftime('%Y%m%d-%H%M%S')
    kept = []
    for p in data_files():
        try:
            dst = p + '.before-restore-' + stamp
            shutil.copy2(p, dst)
            kept.append(dst)
        except Exception:  # noqa: BLE001
            pass
    names = (os.path.basename(CONFIG_PATH), os.path.basename(EVENTS),
             os.path.basename(EXC_PATH))
    try:
        with zipfile.ZipFile(src) as z:
            for n in z.namelist():
                base = os.path.basename(n)
                if base not in names:
                    continue
                target = os.path.join(DATA_DIR, base)
                tmp = target + '.tmp'
                with open(tmp, 'wb') as f:
                    f.write(z.read(n))
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp, target)
    except Exception as e:  # noqa: BLE001
        return {'ok': False, 'why': 'The restore stopped: %s' % e}
    log_event(kind='restore', source=src)
    return {'ok': True, 'from': src, 'kept': kept}


# ------------------------------------------------------------------ الواقع
# الطبقة التالتة: قراية اللي حصل من الحسابات. الشكل بس: مفيش اتصال، ومفيش ادعاء.
PLATFORMS = (
    {'id': 'instagram', 'name': 'Instagram',
     'needs': 'a signed-in browser session',
     'steps': ['Pick the account the pieces go out from.',
               'It has to be a professional account: the counts only exist there.',
               'Keep the login ready: Rook reads this one inside its own window, after you sign '
               'in there.']},
    {'id': 'facebook', 'name': 'Facebook page',
     'needs': 'a signed-in browser session',
     'steps': ['The pieces go out from a Page, not a personal profile.',
               'The counts live in the Page insights.',
               'Keep the login ready: Rook reads this one inside its own window, after you sign '
               'in there.']},
    {'id': 'tiktok', 'name': 'TikTok',
     'needs': 'a signed-in browser session',
     'steps': ['Pick the account the pieces go out from.',
               'The counts live in the account analytics.',
               'Keep the login ready: Rook reads this one inside its own window, after you sign '
               'in there.']},
)
READ_SCOPE = ('It reads two things and nothing else: the counts that move the stage, and '
              'whether each published piece got any response at all.')


def read_window(cfg=None):
    cfg = cfg if cfg is not None else load_config()
    return {'start': str(cfg.get('read_start') or '06:00'),
            'end': str(cfg.get('read_end') or '09:00')}


def pick_read_time(cfg=None, day_offset=0):
    """دقيقة عشوائية جوّه الشباك، كل يوم حاجة تانية، مش معاد ثابت."""
    w = read_window(cfg)
    try:
        sh, sm = [int(x) for x in w['start'].split(':')]
        eh, em = [int(x) for x in w['end'].split(':')]
    except Exception:  # noqa: BLE001
        sh, sm, eh, em = 6, 0, 9, 0
    lo, hi = sh * 60 + sm, eh * 60 + em
    if hi <= lo:
        hi = lo + 60
    m = random.randint(lo, hi - 1)
    base = time.time() + day_offset * 86400
    t = time.localtime(base)
    ts = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, m // 60, m % 60, 0, 0, 0, -1))
    return time.strftime('%Y-%m-%d %H:%M', time.localtime(ts))


def reality_state():
    cfg = load_config()
    saved = cfg.get('platforms') or {}
    # which platforms this build can actually read is the reader's own list of screens, not a flag
    # written here: a card that said "this build cannot read a platform yet" while the reader reads
    # six of them told him the tool could not do what it can
    try:
        import reader as reader_mod
        readable = set(reader_mod.platforms())
    except Exception:  # noqa: BLE001
        readable = set()
    rows = []
    for p in PLATFORMS:
        s = saved.get(p['id']) or {}
        rows.append({'id': p['id'], 'name': p['name'], 'steps': list(p['steps']),
                     'can_read': p['id'] in readable, 'needs': p['needs'],
                     'on': bool(s.get('on')), 'account': s.get('account') or '',
                     'confirmed_at': s.get('confirmed_at') or '',
                     'last_read': s.get('last_read') or '',
                     'last_result': s.get('last_result') or ''})
    return {'rows': rows, 'window': read_window(cfg),
            'next_read': cfg.get('next_read') or '',
            'last_read': cfg.get('read_last') or '',
            'scope': READ_SCOPE,
            'any_on': any(r['on'] for r in rows)}


def set_platform(pid, on=None, account=None):
    cfg = load_config()
    saved = cfg.get('platforms') or {}
    cur = saved.get(pid) or {}
    if on is not None:
        cur['on'] = bool(on)
    if account is not None:
        cur['account'] = str(account).strip()
        cur['confirmed_at'] = time.strftime('%Y-%m-%d %H:%M') if str(account).strip() else ''
    saved[pid] = cur
    cfg['platforms'] = saved
    save_config(cfg)
    log_event(kind='platform', platform=pid, on=cur.get('on'),
              account=cur.get('account') or '')
    return reality_state()


def do_read(force=False):
    """القراية: بتسجّل اللي حصل. طالما مفيش اتصال، بتقول إنها مقراتش، ومش بتخترع رقم."""
    cfg = load_config()
    rows = reality_state()['rows']
    on = [r for r in rows if r['on']]
    when = time.strftime('%Y-%m-%d %H:%M')
    if not on:
        cfg['read_last'] = '%s · nothing was on, so nothing was read' % when
        cfg['next_read'] = pick_read_time(cfg, 1)
        save_config(cfg)
        log_event(kind='read', result='nothing on', platforms=[])
        return {'ok': True, 'read': [], 'line': cfg['read_last']}
    results = []
    saved = cfg.get('platforms') or {}
    for r in on:
        cur = saved.get(r['id']) or {}
        cur['last_read'] = when
        cur['last_result'] = ('not read: the reader reads inside the window you open and sign in to, '
                              'and this run had no window')
        saved[r['id']] = cur
        results.append({'id': r['id'], 'result': cur['last_result']})
    cfg['platforms'] = saved
    cfg['read_last'] = ('%s · %d on, none read: the reader reads only inside the window you open, and '
                        'this run had no window' % (when, len(on)))
    cfg['next_read'] = pick_read_time(cfg, 1)
    save_config(cfg)
    log_event(kind='read', result='not readable', platforms=[x['id'] for x in on])
    return {'ok': True, 'read': results, 'line': cfg['read_last']}


def read_watch():
    while True:
        try:
            cfg = load_config()
            nxt = str(cfg.get('next_read') or '')
            if not nxt:
                save_config({'next_read': pick_read_time(cfg)})
            elif time.strftime('%Y-%m-%d %H:%M') >= nxt:
                do_read()
        except Exception:  # noqa: BLE001
            pass
        time.sleep(60)


# ------------------------------------------------------------------ البوابة
# فحص قبل النشر، من قائمة الفحص في الكتاب (Ch 238) زايد اللي البوابة تقدر تشوفه.
# مفيش pass غير لما الفحص يشتغل فعلًا ويعدّي. اللي مشافهوش بيتكتب إنه مشافهوش.
VERDICTS = ('pass', 'outside', 'could not', 'you', 'n/a')


def _png_info(data):
    import struct
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        return None
    pos, w, h, depth, ctype, inter = 8, 0, 0, 0, 0, 0
    idat = b''
    while pos + 8 <= len(data):
        ln = struct.unpack('>I', data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + ln]
        if typ == b'IHDR':
            w, h, depth, ctype, _c, _f, inter = struct.unpack('>IIBBBBB', chunk[:13])
        elif typ == b'IDAT':
            idat += chunk
        elif typ == b'IEND':
            break
        pos += 12 + ln
    return {'w': w, 'h': h, 'depth': depth, 'ctype': ctype, 'interlace': inter, 'idat': idat}


def _png_colours(info, limit=2400000):
    import zlib
    if not info or info['depth'] != 8 or info['interlace'] or info['ctype'] not in (2, 6):
        return None
    ch = 3 if info['ctype'] == 2 else 4
    w, h = info['w'], info['h']
    if w * h > limit:
        return None
    try:
        raw = zlib.decompress(info['idat'])
    except Exception:  # noqa: BLE001
        return None
    stride = w * ch
    prev = bytearray(stride)
    counts = {}
    pos = 0
    for _y in range(h):
        if pos >= len(raw):
            break
        f = raw[pos]
        line = bytearray(raw[pos + 1:pos + 1 + stride])
        pos += 1 + stride
        if len(line) < stride:
            break
        for i in range(stride):
            a = line[i - ch] if i >= ch else 0
            bb = prev[i]
            c = prev[i - ch] if i >= ch else 0
            x = line[i]
            if f == 1:
                x = (x + a) & 0xFF
            elif f == 2:
                x = (x + bb) & 0xFF
            elif f == 3:
                x = (x + ((a + bb) >> 1)) & 0xFF
            elif f == 4:
                p = a + bb - c
                pa, pb, pc = abs(p - a), abs(p - bb), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (bb if pb <= pc else c)
                x = (x + pr) & 0xFF
            line[i] = x
        prev = line
        for i in range(0, stride, ch):
            key = (line[i], line[i + 1], line[i + 2])
            counts[key] = counts.get(key, 0) + 1
    total = sum(counts.values()) or 1
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:8]
    return [{'hex': '#%02X%02X%02X' % k, 'share': round(v * 100.0 / total, 1)} for k, v in top]


def _jpeg_size(data):
    if data[:2] != b'\xff\xd8':
        return None
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        m = data[i + 1]
        if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB):
            h = (data[i + 5] << 8) + data[i + 6]
            w = (data[i + 7] << 8) + data[i + 8]
            return {'w': w, 'h': h}
        ln = (data[i + 2] << 8) + data[i + 3]
        i += 2 + ln
    return None


def _mp4_info(data):
    import struct
    if len(data) < 32 or data[4:8] != b'ftyp':
        return None
    dur, w, h = None, None, None
    i = data.find(b'mvhd')
    if i > 0:
        ver = data[i + 4]
        try:
            if ver == 0:
                ts, du = struct.unpack('>II', data[i + 16:i + 24])
            else:
                ts = struct.unpack('>I', data[i + 24:i + 28])[0]
                du = struct.unpack('>Q', data[i + 28:i + 36])[0]
            dur = round(du / float(ts), 2) if ts else None
        except Exception:  # noqa: BLE001
            pass
    j = data.find(b'tkhd')
    if j > 0:
        try:
            ver = data[j + 4]
            off = j + (80 if ver == 0 else 88)
            w = struct.unpack('>I', data[off:off + 4])[0] >> 16
            h = struct.unpack('>I', data[off + 4:off + 8])[0] >> 16
        except Exception:  # noqa: BLE001
            pass
    return {'duration': dur, 'w': w, 'h': h}


def _pdf_info(data):
    if b'%PDF' not in data[:1024]:
        return None
    pages = len(re.findall(rb'/Type\s*/Page[^s]', data))
    m = re.search(rb'/MediaBox\s*\[\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)', data)
    box = None
    if m:
        x0, y0, x1, y1 = [float(x) for x in m.groups()]
        box = (round(x1 - x0), round(y1 - y0))
    return {'pages': pages, 'box': box}


def _ratio_label(w, h):
    if not w or not h:
        return ''
    import math
    g = math.gcd(int(w), int(h)) or 1
    return '%d:%d' % (w // g, h // g)


def _nearest_palette(hexes, pal):
    def rgb(x):
        return tuple(int(x.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4))
    out = []
    for item in hexes:
        c = rgb(item['hex'])
        best, dist = None, 1e9
        for p in pal:
            q = rgb(p['hex'])
            d = sum((a - b) ** 2 for a, b in zip(c, q)) ** 0.5
            if d < dist:
                best, dist = p, d
        out.append({'hex': item['hex'], 'share': item['share'],
                    'nearest': best['id'] if best else '', 'distance': round(dist, 1)})
    return out


# سطر واحد جنب كل كسر: اللي يعمله، مش بس اللي غلط.
COPY_FIX = {
    'L1': 'Write the name as one word, the way brand.json writes it.',
    'L3': 'Name a colour that is in the palette, or leave the colour out.',
    'L4': 'Write the tagline exactly as brand.json has it, once.',
    'L5': 'Put the promise\'s condition next to it, or take the promise out.',
    'L6': 'Take the number out, or take the customer word out of that line.',
    'L7': 'Take the link, domain or handle out of the copy.',
    'L8': 'Name the audience the way brand.json names them, not by their trade.',
    'L9': 'Add the report page, or take the claim out.',
    'banned': 'Replace that word with your own wording, then run this again.',
    'digits': 'Write that number in Arabic digits, or take the number out.',
    'hashtags': 'Take the hashtag out. The copy carries none.',
    'out': 'That one is on the topics-out list; pick another topic.',
    'G6': 'Cut that sentence down to the cap brand.json sets, then run this again.',
    'G2': 'Cut the surface back to the colours brand.json allows.',
    'any': 'Change that line so it stays inside the rule, then run this again.',
}


def gate_report(path=None, platform=None, format_id=None, text='', ask='', colors=None,
                report=None, confirmed=None):
    """كل سطر: الفحص، اللي اتشاف، والحكم. pass معناها إن الفحص اشتغل وعدّى.

    Three inputs the copy path did not have before, and without them it could never pass: `colors`,
    the palette chips picked on the gate screen, so L3 has something to read; `report`, the five
    report fields, so L9 has a page to check; and `confirmed`, the checks the person confirmed on the
    screen, so a check that is his to make stops being a permanent "not a pass" once he has made it.
    A copy-only piece has no picture, so the rules about the picture are not applicable to it rather
    than unreadable.
    """
    specs = platform_specs()
    spec = next((s for s in specs if s['id'] == platform), None) or (specs[0] if specs else None)
    fm = None
    if spec:
        fm = next((f for f in spec.get('formats') or [] if f['id'] == format_id), None) \
            or (spec.get('formats') or [None])[0]
    b = brand()
    rows = []
    said = [str(x).strip() for x in (confirmed or []) if str(x or '').strip()]
    surface = bool(path and os.path.isfile(path))

    def row(name, found, verdict, source='', fix=''):
        if verdict not in VERDICTS:
            raise ValueError('verdict %r is not one of %s' % (verdict, VERDICTS))
        if verdict in ('pass', 'n/a') and fix:
            raise ValueError('a row that passed or did not apply cannot carry a fix: %r' % name)
        rows.append({'check': name, 'found': found, 'verdict': verdict, 'source': source,
                     'fix': fix})

    def mine(name, found, source, fix):
        """A check that is his to make: asked until he confirms it, then on the record as his."""
        if name in said:
            row(name, 'You confirmed this on the gate screen, and it is on the record with the '
                      'piece.', 'pass', 'your confirmation')
        else:
            row(name, found, 'you', source, fix)

    # ---- قائمة الفحص من الكتاب (Ch 238 §8)
    mine('The post is live', 'Only you can see that on the platform.', 'book Ch 238 §8',
         'Open the platform and confirm the post is live, then tick it here.')
    if text:
        if LINK_RE.search(text):
            row('The link works', 'The copy carries a link, and L7 keeps links off the surface. '
                'Rook cannot open a page from here.', 'you', 'book Ch 238 §8',
                'Take the link out of the copy, or open it yourself and confirm where it lands.')
        else:
            row('The link works', 'There is no link in the copy, so there is nothing to open.',
                'n/a', 'book Ch 238 §8')
    else:
        row('The link works', 'No copy was given, so I did not look for a link.', 'could not',
            'book Ch 238 §8', 'Paste the copy you wrote, then run this again.')
    if text:
        latin = re.findall(r'[A-Za-z]{2,}', text)
        if latin:
            row('The text direction is right', 'Latin words sit inside the Arabic: %s'
                % ', '.join(sorted(set(latin))[:4]), 'outside', 'book Ch 238 §8',
                'Write those words in Arabic, or move them out of the copy.')
        else:
            row('The text direction is right', 'No Latin run inside the copy.', 'pass',
                'book Ch 238 §8')
    else:
        row('The text direction is right', 'No copy was given, so I did not look.',
            'could not', 'book Ch 238 §8', 'Paste the copy you wrote, then run this again.')
    mine('The account and time zone', 'This machine is %s. Rook cannot see which account will '
         'publish.' % time.strftime('%Z'), 'book Ch 238 §8',
         'Check the account and the time on the platform before you press publish.')
    mine('The tracked address opens the right page', 'Rook cannot open a page from here. This one '
         'is yours to confirm.', 'book Ch 238 §8',
         'Open the tracked address yourself and confirm it lands on the page you meant.')

    # ---- اللي البوابة تقدر تشوفه في الملف
    if path and os.path.isfile(path):
        try:
            size = os.path.getsize(path)
            with open(path, 'rb') as f:
                head = f.read(4096)
                f.seek(0)
                data = f.read(min(size, 8 * 1024 * 1024))
        except Exception as e:  # noqa: BLE001
            row('The file', 'Could not be read: %s' % e, 'could not', '',
                'Check the file opens on this machine, then run this again.')
            return {'ok': True, 'rows': rows, 'file': path, 'head': 'The file could not be read.',
                    'outside': 0, 'could_not': 1, 'yours': 0, 'na': 0}
        kind = ('png' if head[:8] == b'\x89PNG\r\n\x1a\n' else
                'jpeg' if head[:2] == b'\xff\xd8' else
                'mp4' if head[4:8] == b'ftyp' else
                'pdf' if b'%PDF' in head[:1024] else 'other')
        row('The file', '%s, %s bytes.' % (kind.upper(), format(size, ',')), 'pass')
        want = ((fm or {}).get('ratio_target')
                or ((fm or {}).get('ratio') or {}).get('value'))
        if not re.match(r'^\d{1,2}:\d{1,2}$', str(want or '')):
            want = None          # جملة مش نسبة: مش هدف يتقاس عليه
        if kind == 'png':
            info = _png_info(data)
            if info and info['w']:
                got = _ratio_label(info['w'], info['h'])
                if want:
                    same = got == want
                    row('The size and ratio', '%d by %d, ratio %s. The book default for %s is %s.'
                        % (info['w'], info['h'], got, (fm or {}).get('name') or 'this piece', want),
                        'pass' if same else 'outside', 'book Ch 171 §2',
                        '' if same else
                        'Recut it at %s, or pick a piece for this platform that fits %s.'
                        % (want, got))
                else:
                    row('The size and ratio', '%d by %d, ratio %s. The book sets no ratio for this '
                        'piece, so there was nothing to compare it to.'
                        % (info['w'], info['h'], got), 'n/a', 'book Ch 171 §2')
                cols = _png_colours(info)
                if cols:
                    pal = (b.get('palette') or []) if b.get('ok') else []
                    near = _nearest_palette(cols, pal) if pal else []
                    off = [x for x in near if x['distance'] > 12 and x['share'] >= 2]
                    line = ' · '.join(
                        '%s %s%% (%s)' % (x['hex'], x['share'],
                                          ('palette %s' % x['nearest']) if x['distance'] <= 12
                                          else 'no palette colour, nearest %s is %s off'
                                               % (x['nearest'], x['distance']))
                        for x in near[:4])
                    row('The colours', line, 'outside' if off else 'pass', 'brand.json palette',
                        'Repaint the off-palette parts with a colour from brand.json, then run it '
                        'again.' if off else '')
                else:
                    row('The colours', 'This PNG type cannot be decoded here, so I did not count '
                        'them.', 'could not', 'brand.json palette')
            else:
                row('The size and ratio', 'The PNG header could not be read.', 'could not')
            row('The text on the surface', 'Reading text out of a picture needs OCR, which Rook '
                'does not carry.', 'could not', 'L1, L4',
                'Read the text on the picture yourself before you publish.')
            row('The mark', 'The mark is drawn inside the file; Rook cannot measure its geometry '
                'or clear space.', 'could not', 'L2',
                'Check the mark and its clear space yourself before you publish.')
        elif kind == 'jpeg':
            j = _jpeg_size(data)
            if j and want:
                got = _ratio_label(j['w'], j['h'])
                same = got == want
                row('The size and ratio', '%d by %d, ratio %s. The book default for %s is %s.'
                    % (j['w'], j['h'], got, (fm or {}).get('name') or 'this piece', want),
                    'pass' if same else 'outside', 'book Ch 171 §2',
                    '' if same else
                    'Recut it at %s, or pick a piece for this platform that fits %s.'
                    % (want, got))
            elif j:
                row('The size and ratio', '%d by %d, ratio %s. The book sets no ratio for this '
                    'piece, so there was nothing to compare it to.'
                    % (j['w'], j['h'], _ratio_label(j['w'], j['h'])), 'n/a', 'book Ch 171 §2')
            else:
                row('The size and ratio', 'The JPEG header could not be read.', 'could not')
            row('The colours', 'Counting colours in a JPEG means decoding it, which Rook does not '
                'carry. I did not look.', 'could not', 'brand.json palette',
                'Export a PNG if you want the colours counted, or check them yourself.')
            row('The text on the surface', 'Reading text out of a picture needs OCR.', 'could not',
                'L1, L4', 'Read the text on the picture yourself before you publish.')
        elif kind == 'mp4':
            m = _mp4_info(data)
            if m and m.get('w') and want:
                got = _ratio_label(m['w'], m['h'])
                same = got == want
                row('The size and ratio', '%d by %d, ratio %s, %s seconds. The book default for %s '
                    'is %s.' % (m['w'], m['h'], got, m.get('duration'),
                                (fm or {}).get('name') or 'this piece', want),
                    'pass' if same else 'outside', 'book Ch 171 §2',
                    '' if same else
                    'Recut it at %s, or pick a piece for this platform that fits %s.'
                    % (want, got))
            elif m and m.get('w'):
                row('The size and ratio', '%d by %d, ratio %s, %s seconds. The book sets no ratio '
                    'for this piece.' % (m['w'], m['h'], _ratio_label(m['w'], m['h']),
                                         m.get('duration')), 'n/a', 'book Ch 171 §2')
            else:
                row('The size and ratio', 'The video header could not be read.', 'could not')
            row('What is in the video', 'Watching it, reading its captions or hearing its sound is '
                'beyond this build. I did not look.', 'could not', 'L1, L4, G6',
                'Watch it once yourself before you publish.')
            row('The colours', 'A video is decoded frame by frame; Rook does not carry that.',
                'could not', 'brand.json palette',
                'Check the colours yourself, or run the gate on a still from it.')
        elif kind == 'pdf':
            d = _pdf_info(data)
            if d:
                row('The pages', '%d pages, page size %s.' % (d['pages'], d['box'] or 'not read'),
                    'pass')
            else:
                row('The pages', 'The PDF structure could not be read.', 'could not')
            row('The typography', 'Reading the fonts and sizes inside a PDF is beyond this build.',
                'could not', 'brand.json type',
                'Check the fonts and sizes yourself before you publish.')
            row('The colours', 'Not extracted from a PDF here.', 'could not', 'brand.json palette',
                'Check the colours yourself, or run the gate on an exported picture.')
        else:
            row('The file', 'This type is not one Rook can measure.', 'could not')
    elif text:
        pass
    else:
        row('What you made', 'Nothing was given, so nothing was checked.', 'could not', '',
            'Give the gate the copy or the file, then run this again.')

    if text:
        chk = brand_check(text, colors or [], (fm or {}).get('gate_shape') or 'post', report, ask,
                          platform=(spec or {}).get('id') or platform, surface=surface)
        if chk.get('ok'):
            if chk['breaks']:
                for x in chk['breaks']:
                    row('The copy: %s' % x['rule'], x['line'], 'outside', 'brand gate',
                        COPY_FIX.get(x['rule'], COPY_FIX['any']))
            else:
                row('The copy', 'Nothing outside the rules it could read.', 'pass', 'brand gate')
            # the proof line: a piece with no number on record carries the notice the brief asks for,
            # and the gate says it read that notice rather than passing on silence
            if chk.get('noticed'):
                row('The proof number', 'No number is recorded for this platform, and the copy says '
                    'so in one line: «%s»' % chk['noticed'], 'pass', 'brand gate')
            # a rule that does not apply to this piece is said to be not applicable, with the reason.
            # Counting it as unreadable is what kept every copy from ever passing.
            for x in chk.get('na') or []:
                row('The copy: %s' % x['rule'], x['why'], 'n/a', 'brand gate')
            # rules that are his to answer rather than the gate's to read: asked on this screen, and
            # once he ticks one it is on the record as his
            for x in chk.get('mine') or []:
                mine('The copy: %s' % x['rule'], x['why'], 'brand gate', x['ask'])
            un = [u['rule'] for u in chk['unchecked']]
            if un:
                row('The copy, unchecked', 'Not read: %s.' % ', '.join(un), 'could not',
                    'brand gate',
                    'Check those rules yourself before you publish; the gate does not read them.')
                # the sentence that keeps the brief and the gate the same rules: a rule the gate
                # cannot read here is a rule that needs an input, and it names the input he can give
                named = ['%s %s' % (u['rule'], u.get('needs') or '') for u in chk['unchecked']]
                where = ['%s: %s' % (u['rule'], u.get('where') or 'not given') for u in chk['unchecked']]
                row('Rules that need an input the gate did not get',
                    '%s. Where each one comes from: %s.' % (', '.join(named), '; '.join(where)),
                    'could not', 'this tool, not the book',
                    'Give it on this screen, then run this again. Until then these rules are not '
                    'checked, and this is not a pass.')

    outside = [r for r in rows if r['verdict'] == 'outside']
    could = [r for r in rows if r['verdict'] == 'could not']
    you = [r for r in rows if r['verdict'] == 'you']
    na = [r for r in rows if r['verdict'] == 'n/a']
    # a piece passes when nothing that applies is outside and nothing that applies went unread. The
    # checks that are his to make are asked here, and once he ticks one it is on the record as his:
    # before that, a check nobody can make for him was a piece that could never pass.
    if outside:
        head = '%d failed. It does not pass as it stands.' % len(outside)
    elif could:
        head = ('Nothing I could see is outside. %d check%s could not run here, so this is not a '
                'pass: %s.' % (len(could), '' if len(could) == 1 else 's',
                               ', '.join(r['check'] for r in could[:4])))
    elif you:
        head = ('Nothing I could see is outside. %d check%s yours to confirm: %s. Tick %s on this '
                'screen and the piece passes.'
                % (len(you), ' is' if len(you) == 1 else 's are',
                   ', '.join(r['check'] for r in you[:4]), 'it' if len(you) == 1 else 'them'))
    else:
        head = ('Every check that applied ran and passed%s. %d did not apply.'
                % ((', and %d you confirmed %s on the record' % (len(said), 'is' if len(said) == 1
                                                                else 'are')) if said else '',
                   len(na)))
    return {'ok': True, 'rows': rows, 'head': head, 'file': path or '',
            'outside': len(outside), 'could_not': len(could), 'yours': len(you), 'na': len(na),
            'pass': (not outside and not could and not you),
            'yours_to_confirm': [r['check'] for r in you],
            'confirmed': said, 'surface': surface}


# ------------------------------------------------------------------ التحديث
APP_PARTS = ('rook.py', 'studio.py', 'VERSION', 'ui', 'seed', 'tools', 'brand-src',
             'platforms', 'README.md', 'NOTES.md', 'JOB.md', 'Rook.bat', 'start.sh', '.gitignore')


def parse_version(text):
    """أرقام كأرقام، مش نص: 1.10.0 أحدث من 1.2.0. ومتساوية الطول دايمًا."""
    nums = [int(n) for n in re.findall(r'\d+', str(text or ''))][:3]
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums)


def update_log_lines(limit=12):
    try:
        with open(UPDATE_LOG, encoding='utf-8') as f:
            return [ln.rstrip('\n') for ln in f if ln.strip()][-limit:]
    except Exception:  # noqa: BLE001
        return []


MANIFEST_PATH = os.path.join(APP_DIR, 'MANIFEST.json')


def verify_tree():
    """الملفات اللي في الفولدر زي ما الزيب سابها؟ لو مش زي بعضها، ده نصّ تحديث."""
    if not os.path.isfile(MANIFEST_PATH):
        return {'ok': None, 'why': 'This copy carries no manifest, so the folder cannot be checked.'}
    man = read_json(MANIFEST_PATH, None)
    if not isinstance(man, dict) or not isinstance(man.get('files'), dict):
        return {'ok': False, 'bad': ['MANIFEST.json is unreadable'], 'version': None}
    bad, gone = [], []
    for rel, want in man['files'].items():
        p = os.path.join(APP_DIR, rel.replace('/', os.sep))
        if not os.path.isfile(p):
            gone.append(rel)
            continue
        h = hashlib.sha256(open(p, 'rb').read()).hexdigest()
        if h != want:
            bad.append(rel)
    return {'ok': not bad and not gone, 'bad': sorted(bad)[:12], 'gone': sorted(gone)[:12],
            'version': man.get('version'), 'built': man.get('built')}


TREE_STATE = {'ok': None}


def tree_state(refresh=False):
    if refresh or TREE_STATE.get('ok') is None:
        try:
            TREE_STATE.clear()
            TREE_STATE.update(verify_tree())
        except Exception as e:  # noqa: BLE001
            TREE_STATE.clear()
            TREE_STATE.update({'ok': None, 'why': 'The folder check did not finish (%s).'
                                                      % type(e).__name__})
    return TREE_STATE


UPDATE_DIR = os.path.join(DATA_DIR, 'updates')
UPDATE_MARK = os.path.join(UPDATE_DIR, 'in-progress.json')


def _copy_tree(src_root, dst_root, parts):
    """ينسخ جزء جزء، وكل ملف بيوصل كامل أو مبيوصلش: كتابة في .new وبعدها replace."""
    for name in parts:
        src = os.path.join(src_root, name)
        dst = os.path.join(dst_root, name)
        if not os.path.exists(src):
            continue
        if os.path.isdir(src):
            for dirpath, _dirs, files in os.walk(src):
                rel = os.path.relpath(dirpath, src)
                target = dst if rel == '.' else os.path.join(dst, rel)
                os.makedirs(target, exist_ok=True)
                for fn in files:
                    s1 = os.path.join(dirpath, fn)
                    d1 = os.path.join(target, fn)
                    tmp = d1 + '.new'
                    shutil.copy2(s1, tmp)
                    os.replace(tmp, d1)
        else:
            os.makedirs(os.path.dirname(dst) or '.', exist_ok=True)
            tmp = dst + '.new'
            shutil.copy2(src, tmp)
            os.replace(tmp, dst)


def _sweep_new_files():
    """أي .new اتقطع في نصه بيتشال. الملف الأصلي فضل زي ما هو."""
    gone = 0
    for dirpath, _dirs, files in os.walk(APP_DIR):
        for fn in files:
            if fn.endswith('.new'):
                try:
                    os.remove(os.path.join(dirpath, fn))
                    gone += 1
                except Exception:  # noqa: BLE001
                    pass
    return gone


def repair_update_if_needed():
    """التحديث اللي اتقطع: الكود القديم يرجع مكانه قبل ما أي حاجة تانية تشتغل."""
    _sweep_new_files()
    if not os.path.isfile(UPDATE_MARK):
        return {'repaired': False}
    st = read_json(UPDATE_MARK, {}) or {}
    roll = st.get('rollback') or ''
    parts = st.get('parts') or list(APP_PARTS)
    out = {'repaired': True, 'from': st.get('from'), 'to': st.get('to')}
    if roll and os.path.isdir(roll):
        try:
            _copy_tree(roll, APP_DIR, parts)
            out['restored'] = True
        except Exception as e:  # noqa: BLE001
            out['restored'] = False
            out['error'] = str(e)
    else:
        out['restored'] = False
        out['error'] = 'no copy of the previous build'
    try:
        os.remove(UPDATE_MARK)
    except Exception:  # noqa: BLE001
        pass
    _sweep_new_files()
    line = '%s · the update to %s did not finish. %s' % (
        time.strftime('%Y-%m-%d %H:%M'), out.get('to') or 'the new build',
        'The previous build is back in place.' if out.get('restored')
        else 'The previous build could not be put back automatically (%s).' % out.get('error'))
    try:
        with open(UPDATE_LOG, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:  # noqa: BLE001
        pass
    log_event(kind='update_repaired', **{'from': out.get('from') or '', 'to': out.get('to') or ''})
    out['line'] = line
    return out


def do_update(zip_path):
    """نسخة أحدث: فحص، نسخة من الكود الحالي، تبديل ملف ملف، وتحقق. البيانات برّه خالص."""
    res = {'ok': False, 'messages': []}
    if not zip_path or not os.path.isfile(zip_path):
        res['messages'].append('No file at that path.')
        return res
    tmp = tempfile.mkdtemp(prefix='rook-update-')
    try:
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(tmp)
    except Exception as e:  # noqa: BLE001
        res['messages'].append('That file is not a zip Rook can read. (%s)' % e)
        return res
    root = tmp
    entries = [e for e in os.listdir(tmp) if not e.startswith('__MACOSX')]
    if len(entries) == 1 and os.path.isdir(os.path.join(tmp, entries[0])):
        root = os.path.join(tmp, entries[0])
    for need in ('rook.py', 'VERSION', os.path.join('ui', 'rook.html')):
        if not os.path.isfile(os.path.join(root, need)):
            res['messages'].append('That zip is not Rook: %s is not in it. Nothing was changed.'
                                   % need.replace(os.sep, '/'))
            return res
    new_ver, new_note = '0', ''
    vp = os.path.join(root, 'VERSION')
    with open(vp, encoding='utf-8') as f:
        lines = [ln.strip() for ln in f.read().splitlines() if ln.strip()]
    new_ver = lines[0] if lines else '0'
    new_note = lines[1] if len(lines) > 1 else ''
    if parse_version(new_ver) <= parse_version(APP_VERSION):
        res['messages'].append('That is version %s, and this is %s. Nothing newer to install.'
                               % (new_ver, APP_VERSION))
        return res
    try:
        with open(os.path.join(root, 'rook.py'), encoding='utf-8') as f:
            compile(f.read(), 'rook.py', 'exec')
    except Exception as e:  # noqa: BLE001
        res['messages'].append('The new build does not compile, so nothing was changed. (%s)'
                               % type(e).__name__)
        return res
    stamp = time.strftime('%Y%m%d-%H%M%S')
    stage = os.path.join(UPDATE_DIR, 'staging-' + stamp)
    roll = os.path.join(UPDATE_DIR, 'rollback-' + stamp)
    try:
        os.makedirs(UPDATE_DIR, exist_ok=True)
        pack_parts = [n for n in os.listdir(root) if not n.startswith('__MACOSX')]
        os.makedirs(stage, exist_ok=True)
        _copy_tree(root, stage, pack_parts)
        _copy_tree(APP_DIR, roll, APP_PARTS)
    except Exception as e:  # noqa: BLE001
        res['messages'].append('The update stopped before touching anything: %s' % e)
        return res
    write_json(UPDATE_MARK, {'from': APP_VERSION, 'to': new_ver, 'rollback': roll,
                             'stage': stage, 'parts': list(APP_PARTS), 'at': stamp})
    try:
        # المانيفست آخر حاجة: لغاية ما يوصل، الفولدر ما بيدّعيش إنه النسخة الجديدة
        body = [n for n in pack_parts if n != 'MANIFEST.json']
        _copy_tree(stage, APP_DIR, body)
        with open(VERSION_PATH, encoding='utf-8') as f:
            got = (f.read().splitlines() or [''])[0].strip()
        if parse_version(got) != parse_version(new_ver):
            raise RuntimeError('the folder says %s after the copy' % (got or 'nothing'))
        if 'MANIFEST.json' in pack_parts:
            _copy_tree(stage, APP_DIR, ['MANIFEST.json'])
            chk = verify_tree()
            if chk.get('ok') is False:
                raise RuntimeError('the files do not match the manifest: %s'
                                   % ', '.join((chk.get('bad') or []) + (chk.get('gone') or [])))
    except Exception as e:  # noqa: BLE001
        back = True
        try:
            _copy_tree(roll, APP_DIR, APP_PARTS)
            _sweep_new_files()
        except Exception:  # noqa: BLE001
            back = False
        try:
            os.remove(UPDATE_MARK)
        except Exception:  # noqa: BLE001
            pass
        res['messages'].append('The update stopped while copying (%s). %s'
                               % (e, 'The previous build is back in place.' if back
                                  else 'The previous build could not be put back; the copy is in %s.'
                                  % roll))
        return res
    try:
        os.remove(UPDATE_MARK)
    except Exception:  # noqa: BLE001
        pass
    line = '%s · %s → %s · %s' % (time.strftime('%Y-%m-%d %H:%M'), APP_VERSION, new_ver,
                                  (new_note or 'no note').strip())
    try:
        with open(UPDATE_LOG, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:  # noqa: BLE001
        pass
    _keep_rollbacks()
    tree_state(refresh=True)
    res.update({'ok': True, 'from': APP_VERSION, 'to': new_ver, 'note': new_note,
                'backup': roll, 'line': line})
    return res


def restore_code():
    """يرجّع آخر نسخة كود اتسابت. البيانات مش بتتلمس."""
    try:
        names = sorted(n for n in os.listdir(UPDATE_DIR) if n.startswith('rollback-'))
    except Exception:  # noqa: BLE001
        names = []
    if not names:
        return {'ok': False, 'message': 'There is no copy of a previous build to put back.'}
    src = os.path.join(UPDATE_DIR, names[-1])
    try:
        _copy_tree(src, APP_DIR, APP_PARTS)
        _sweep_new_files()
    except Exception as e:  # noqa: BLE001
        return {'ok': False, 'message': 'Putting the previous build back stopped: %s' % e}
    with open(os.path.join(src, 'VERSION'), encoding='utf-8') as f:
        got = (f.read().splitlines() or [''])[0].strip()
    line = '%s · the folder was put back to %s from %s' % (time.strftime('%Y-%m-%d %H:%M'), got, names[-1])
    try:
        with open(UPDATE_LOG, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:  # noqa: BLE001
        pass
    log_event(kind='code_restored', version=got)
    return {'ok': True, 'message': line, 'version': got}


def _keep_rollbacks(keep=4):
    """نسخ الكود القديم اللي التحديث سابها: آخر أربعة وبس."""
    try:
        names = sorted(n for n in os.listdir(UPDATE_DIR) if n.startswith('rollback-'))
        for n in names[:-keep]:
            shutil.rmtree(os.path.join(UPDATE_DIR, n), ignore_errors=True)
        names = sorted(n for n in os.listdir(UPDATE_DIR) if n.startswith('staging-'))
        for n in names:
            shutil.rmtree(os.path.join(UPDATE_DIR, n), ignore_errors=True)
    except Exception:  # noqa: BLE001
        pass


def restart_app():
    try:
        subprocess.Popen([sys.executable, os.path.join(APP_DIR, 'rook.py')], cwd=APP_DIR)
    except Exception:  # noqa: BLE001
        return False
    time.sleep(0.8)
    os._exit(0)


# ------------------------------------------------------------------ رسالة الصبح
TG_API = 'https://api.telegram.org/bot%s/%s'


def tg_call(token, method, params=None):
    """نداء تليجرام. أي رسالة خطأ بترجع من غير التوكن ومن غير اللينك."""
    data = urllib.parse.urlencode(params or {}).encode()
    req = urllib.request.Request(TG_API % (token, method), data=data)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = json.loads(r.read().decode('utf-8'))
        if not body.get('ok'):
            return {'ok': False, 'message': 'Telegram said: %s' % (body.get('description') or 'no reason')}
        return {'ok': True, 'result': body.get('result')}
    except Exception as e:  # noqa: BLE001
        return {'ok': False, 'message': 'Could not reach Telegram (%s).' % type(e).__name__}


def digest_text(late=False, at=None):
    """أربع سطور، بنفس كلام الشاشة."""
    a = decide()
    if not a.get('ok'):
        return 'Rook has no decision today: %s' % a.get('why', '')
    n = a['numbers']
    if a.get('is_content'):
        where = 'Pillar %s · %s' % (ad(a['pillar']), a['topic_title'])
        shape = 'Shape: %s' % a['shape']
    else:
        where = 'Pillar: none. This is not a piece.'
        shape = 'Shape: none'
    sl = a.get('slot') or {}
    if sl.get('reactive'):
        slot_line = 'Slot: reactive, kept empty until the week needs it.'
    elif sl:
        slot_line = 'Slot: %s · pillar %s · %s' % (sl.get('time') or '', ad(sl.get('pillar') or ''),
                                                   sl.get('format') or '')
    else:
        slot_line = 'Slot: none set for today.'
    lines = [ln for ln in [
        ('Today: %s' % a['item']) if a.get('item') else '',
        ('Stage: %s · %s' % (a['stage'], a['reading'])) if (a.get('stage') and a.get('reading')) else '',
        slot_line,
        where,
        shape,
        ('Numbers: %s' % _numbers_note(state_model())[0])
        if (a.get('numbers_note') or n.get('published_total') is not None) else '',
    ] if ln]
    if late:
        lines.append('Sent late: the laptop was off at %s.' % (at or 'the set time'))
    return '\n'.join(lines)


def send_digest(cfg, late=False):
    token = cfg.get('tg_token')
    chat = cfg.get('tg_chat')
    if not token or not chat:
        return {'ok': False, 'message': 'No bot connected.'}
    res = tg_call(token, 'sendMessage', {'chat_id': chat, 'text': digest_text(late, cfg.get('tg_time'))})
    if res.get('ok'):
        save_config({'tg_last': time.strftime('%Y-%m-%d')})
        log_event(kind='digest', late=late)
    return res


def digest_due(cfg):
    """(مستحق؟، متأخر؟) — لو الوقت فات واللابتوب كان مقفول، تتبعت متأخرة."""
    t = (cfg.get('tg_time') or '').strip()
    if not cfg.get('tg_token') or not cfg.get('tg_chat') or not t:
        return None
    m = re.match(r'^(\d{1,2}):(\d{2})$', t)
    if not m:
        return None
    hh, mm = int(m.group(1)), int(m.group(2))
    now = time.localtime()
    today = time.strftime('%Y-%m-%d')
    if cfg.get('tg_last') == today:
        return None
    minutes_now = now.tm_hour * 60 + now.tm_min
    due_at = hh * 60 + mm
    if minutes_now < due_at:
        return None
    return {'late': minutes_now > due_at + 5}


def digest_watch():
    while True:
        try:
            cfg = load_config()
            d = digest_due(cfg)
            if d:
                res = send_digest(cfg, late=d['late'])
                say('[digest] %s' % ('sent' if res.get('ok') else res.get('message')))
        except Exception:  # noqa: BLE001
            pass
        time.sleep(30)


# ------------------------------------------------------------------ الشبكة
def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:  # noqa: BLE001
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:  # noqa: BLE001
            return None


# ------------------------------------------------------------------ الحالة للصفحة
def telegram_state():
    cfg = load_config()
    return {'has_token': bool(cfg.get('tg_token')),
            'connected': bool(cfg.get('tg_token') and cfg.get('tg_chat')),
            'chat_id': str(cfg.get('tg_chat') or ''),
            'time': cfg.get('tg_time') or '',
            'last_sent': cfg.get('tg_last') or '',
            'preview': digest_text(False)}


def build_state(token, port):
    ip = lan_ip()
    a = decide()
    brief = piece_brief(a.get('pillar') if a.get('is_content') else None,
                        a.get('topic') if a.get('is_content') else None)
    return {
        'app': {'name': APP_NAME, 'version': APP_VERSION, 'note': VERSION_NOTE,
                'dir': APP_DIR, 'data': DATA_DIR,
                'prompt_platform': (load_config().get('prompt_platform') or ''),
                'prompt_lang': (load_config().get('prompt_lang') or '')},
        'phone': {'url': ('http://%s:%d/t/%s/' % (ip, port, token)) if ip else '',
                  'same_wifi': True},
        'assignment': a,
        'brief': brief,
        'memory': memory(),
        'brand': brand_state(),
        'audit': audit(),
        'reality': reality_state(),
        'platforms': platform_specs(),
        'health': data_health(),
        'backup': {'dir': BACKUP_DIR, 'second': second_backup_dir(),
                   'newest': data_health().get('newest')},
        'week': week_state(),
        'state': state_model(),
        'shapes': SHAPES,
        'pillars': pillars_data(),
        'anchor': load_config().get('anchor') or '',
        'month': current_month(),
        'months': months(),
        'pipe_stages': PIPE,
        'boxes': (load_config().get('boxes') or {}),
        'update': {'log': update_log_lines(), 'log_path': UPDATE_LOG},
        'tree': tree_state(),
        'spec_checks': {s['id']: spec_check_state(s['id']) for s in platform_specs()},
        'shelf': shelf(),
        'last_draft': last_draft_check(),
        'judge': judge_section(),
        'organs': organs_state(),
        'reply_block': reply_block_state(),
        'telegram': telegram_state(),
    }


# ------------------------------------------------------------------ السيرفر
def _json_passthrough(obj, code=200):
    """The routes below were written for the HTTP server and return a body plus a code.
    In the window there is no code, so the body is the whole answer."""
    return obj


def _platform_names():
    """The platform names the app already holds, longest first, for grouping the type pick."""
    out = []
    try:
        for n in sorted(os.listdir(PLATFORM_DIR)):
            if not n.endswith('.json'):
                continue
            s = read_json(os.path.join(PLATFORM_DIR, n), None) or {}
            if s.get('name'):
                out.append(str(s['name']))
                # the app calls one platform 'WhatsApp Business' and the type names say 'WhatsApp',
                # so the first word of the app's own name is also a way in
                out.append(str(s['name']).split(' ')[0])
    except Exception:  # noqa: BLE001
        return []
    return sorted(set(out), key=len, reverse=True)


def dispatch(path, payload):
    """One dispatcher for every route: the old server and the window's core both call it."""
    payload = payload or {}

    if path == '/api/draft-check':
        res = check_draft((payload.get('pid') or '').strip(), payload.get('draft'),
                          (payload.get('pillar') or '').strip() or None,
                          (payload.get('topic') or '').strip() or None,
                          (payload.get('platform') or '').strip() or None,
                          (payload.get('format') or '').strip() or None,
                          (payload.get('shape') or '').strip() or None,
                          (payload.get('ask') or '').strip())
        return _json_passthrough(res)

    if path == '/api/prompt-choice':
        # the platform and the language he picked for the piece he is about to write. It is a
        # choice, not a reading, so it lives in the settings and not in the record.
        cfg = load_config()
        if 'platform' in payload:
            cfg['prompt_platform'] = (payload.get('platform') or '').strip()
        if 'lang' in payload:
            cfg['prompt_lang'] = (payload.get('lang') or '').strip()
        save_config(cfg)
        return _json_passthrough({'ok': True, 'platform': cfg.get('prompt_platform') or '',
                                  'lang': cfg.get('prompt_lang') or ''})

    if path == '/api/piece':
        pillar = (payload.get('pillar') or '').strip()
        topic = (payload.get('topic') or '').strip()
        shape = (payload.get('shape') or 'post').strip()
        if not pillar or not topic:
            return _json_passthrough({'ok': False, 'messages': [
                'Pick a pillar and a topic. Until your own kit is loaded, the four examples Rook '
                'ships with are the choices, and they are marked as examples on the screen.']})
        if shape not in SHAPES:
            return _json_passthrough({'ok': False, 'messages': ['Unknown shape: %s' % shape]})
        pid = (payload.get('pid') or '').strip() or ('p%s%s' % (time.strftime('%y%m%d%H%M%S'),
                                                               secrets.token_hex(2)))
        # الفحص بسمّي اللي برّه وبيسجّله مع القطعة. مش بيرفض، ومش بيمنع اللوج.
        ask = (payload.get('ask') or '').strip()
        chk = brand_check(payload.get('words'), payload.get('colors'), shape,
                          payload.get('report'), ask,
                          platform=(payload.get('platform') or '').strip() or None,
                          surface=bool(payload.get('surface')))
        # which list the pillar came from: his own kit, or the examples Rook ships with. A piece
        # logged against an example says so, instead of reading later as though he had written it.
        _pil = pillars_data()
        _pil_ids = [x.get('id') for x in (_pil.get('pillars') or [])]
        _pillar_source = (_pil.get('source') if pillar in _pil_ids else 'not in the list') or ''
        # the stamp: when it was judged, under which rules, and who decided the closing question
        _sent = [x for x in re.split(r'(?<=[.!?؟])\s+', str(payload.get('words') or '').strip()) if x.strip()]
        _cq = closing_question(_sent[-1], ask) if _sent else {'verdict': 'none', 'decided_by': '',
                                                              'line': '', 'why': ''}
        _open = [u for u in (chk.get('unchecked') or []) if u.get('rule') == 'out']
        # a layer that is waiting on him blocks the stamp, the way an open question does: the money
        # is his decision, so a piece with an unset budget is not passed and says so
        _blocking, _unavailable = [], None
        try:
            import layer_prompts
            _lt = (payload.get('layer_type') or '').strip()
            if _lt:
                _res = layer_prompts.prompts_for(_lt)
                if _res.get('ok'):
                    _unavailable = _res.get('unavailable')
                    _consent = _res.get('consent')
                    _has_consent = str(payload.get('consent') or '').strip()
                    for b in _res.get('blocking') or []:
                        if b['state'] == 'waiting on him' and not str(payload.get('budget') or '').strip():
                            _blocking.append(b)
                        # consent is the permission, not a courtesy: unrecorded is not yes
                        if b['state'] == 'waiting on his consent' and _has_consent != 'yes':
                            _blocking.append(b)
        except Exception:  # noqa: BLE001
            _blocking, _unavailable = [], None
        _brand_breaks = []
        try:
            import brand_exec
            _kit = brand()
            if _kit.get('ok'):
                _brand_breaks = brand_exec.check_words(payload.get('words'), _kit)
                _lt2 = (payload.get('layer_type') or '').strip()
                _layer2 = (payload.get('layer_answer_layer') or '').strip()
                if _lt2 and _layer2:
                    _tbl = (layer_prompts.layers.table_for(_lt2) or {}).get('layers') or []
                    _L2 = next((x for x in _tbl if x.get('id') == _layer2), None)
                    if _L2:
                        _brand_breaks += brand_exec.check_answer(_L2, payload.get('layer_answer'), _kit)
        except Exception:  # noqa: BLE001
            _brand_breaks = []
        stamp = {'at': time.strftime('%Y-%m-%d %H:%M'),
                 'brand_breaks': _brand_breaks,
                 'state': ('outside the brand' if _brand_breaks
                           else ('outside the rules' if (chk.get('breaks') or [])
                                 else ('unavailable' if _unavailable
                                       else ('open question' if _open
                                             else ('waiting on him' if _blocking else 'passed'))))),
                 'open_line': (_brand_breaks[0]['rule'] if _brand_breaks else
                               (_open[0].get('line') if _open
                                else (('%s %s' % (_unavailable['id'], _unavailable['name']))
                                      if _unavailable
                                      else ('%s %s' % (_blocking[0]['id'], _blocking[0]['name'])
                                            if _blocking else '')))),
                 'rules': (brand() or {}).get('brand_version') or
                          (((brand() or {}).get('source') or {}).get('version') or ''),
                 'ask_decided_by': (_cq.get('decided_by') or
                                    ('yours' if _cq.get('verdict') == 'yours' else '')),
                 'ask_verdict': _cq.get('verdict') or '',
                 'ask_line': _cq.get('line') or '',
                 'passed': ((not (chk.get('breaks') or [])) and not _open and not _blocking
                            and not _unavailable and not _brand_breaks),
                 'unavailable_why': (_unavailable or {}).get('why') or '',
                 'waiting_on_him': [b['id'] for b in _blocking],
                 'consent_asked': bool(_consent) if _lt else False,
                 'consent_state': (str(payload.get('consent') or '').strip() or 'unknown')}
        log_event(kind='piece', pid=pid, pillar=pillar, topic=topic, shape=shape,
                  words=str(payload.get('words') or '')[:2000],
                  identity=(payload.get('identity') or 'personal'),
                  platform=(payload.get('platform') or '').strip(),
                  hook=(payload.get('hook') or '').strip(),
                  published=bool(payload.get('published')),
                  ask=ask, stamp=stamp, layer_type=(payload.get('layer_type') or '').strip(),
                  pillar_source=_pillar_source,
                  budget=(payload.get('budget') or '').strip(),
                  flags=chk.get('breaks') or [], unchecked=chk.get('unchecked') or [])
        return _json_passthrough({'ok': True, 'pid': pid, 'check': chk, 'stamp': stamp, 'audit': audit(),
                           'assignment': decide(), 'state': state_model(),
                           'pillar_source': _pillar_source})

    if path == '/api/platform':
        pid = (payload.get('id') or '').strip()
        if pid not in [p['id'] for p in PLATFORMS]:
            return _json_passthrough({'ok': False, 'messages': ['Unknown platform.']})
        act = (payload.get('action') or '').strip()
        if act == 'toggle':
            st = set_platform(pid, on=bool(payload.get('on')))
        elif act == 'account':
            st = set_platform(pid, account=payload.get('account') or '')
        else:
            return _json_passthrough({'ok': False, 'messages': ['Unknown action.']})
        return _json_passthrough({'ok': True, 'reality': st})

    if path == '/api/read-window':
        cfg = load_config()
        for k, key in (('start', 'read_start'), ('end', 'read_end')):
            v = str(payload.get(k) or '').strip()
            if v:
                if not re.match(r'^\d{1,2}:\d{2}$', v):
                    return _json_passthrough({'ok': False,
                                       'messages': ['The window is a time, like 06:00.']})
                cfg[key] = v
        cfg['next_read'] = pick_read_time(cfg)
        save_config(cfg)
        return _json_passthrough({'ok': True, 'reality': reality_state()})

    if path == '/api/read-now':
        return _json_passthrough({'ok': True, 'read': do_read(True), 'reality': reality_state()})

    if path == '/api/brief':
        return _json_passthrough(piece_brief((payload.get('pillar') or '').strip() or None,
                                      (payload.get('topic') or '').strip() or None,
                                      (payload.get('platform') or '').strip() or None,
                                      (payload.get('format') or '').strip() or None))

    if path == '/api/layers':
        # the layer prompts for one type, generated from its table; a refused table returns the
        # refusal rather than prompts, and names what is wrong with it
        import layer_prompts, piece_state
        want = (payload.get('piece_type') or 'design post').strip()
        # a prompt is written for a piece: with a piece open the cards carry its subject and the
        # answers the layers above settled; with none they carry the layer's rule and say so
        _pid = (payload.get('pid') or '').strip()
        _piece = piece_state.load(_pid) if _pid else None
        res = layer_prompts.prompts_for(want, piece=_piece, brand=_brand_line(), memory=_memory(),
                                        source_for=_source_for())
        res['piece'] = _piece
        # the chain: a piece is made in steps, and every step writes a piece of the content. The
        # type's own table is untouched; the steps are chosen from it, and the ones that produce no
        # words become inputs above the chain instead of steps.
        import chain as _chain
        _brief = None
        if _piece:
            # the evidence brief for this piece, built from this tool's own collection, and the two
            # stages that produce it are recorded against the job before any prompt is written
            import content_job as _cj, evidence as _ev, formats as _fm
            _fmt = _fm.for_piece_type(want)
            if _fmt.get('ok'):
                _job = _cj.from_piece(_piece, brand(), _fmt['format'])
                _v = _cj.validate(_job)
                _cj.stage(_job, 'validate_job_and_brand_profile',
                          'complete' if _v['ok'] else 'failed', artifact=_v['why'] or 'ok',
                          why=_v['why'])
                _cj.stage(_job, 'select_platform_format_spec', 'complete',
                          artifact=_fm.stamp(_fmt['format']))
                _brief = _ev.brief(_job)
                _cj.stage(_job, 'retrieve_or_discover_evidence', 'complete',
                          artifact=_brief['brief_id'], evidence_ids=_brief['source_ids'],
                          why='' if _brief['status'] == 'ok' else 'insufficient evidence')
                _cj.stage(_job, 'build_evidence_brief', 'complete', artifact=_brief['brief_id'],
                          evidence_ids=_brief['source_ids'])
        res['chain'] = _chain.state(layer_prompts.layers.table_for(want), _piece, _brand_line(), _brief)
        res['evidence'] = _ev_state(_brief) if _piece else None
        # a prompt is not stored, so one line keeps its derivation: the prompt's hash, the layer, and the
        # chapter versions the piece was written under. The hash is what finds the prompt again.
        if _piece:
            import hashlib as _h
            import strategy as strategy_doc
            _ids = [L.get('id') for L in (layer_prompts.layers.table_for(want) or {}).get('layers') or []]
            _derived = _piece.get('derived_from') or {}
            for _i, _text in enumerate(res.get('prompts') or []):
                if not isinstance(_text, str):
                    continue
                strategy_doc.record('prompt', '%s:%s' % (_piece.get('pid'),
                                                         _ids[_i] if _i < len(_ids) else _i),
                                    aim_list_kit(), _derived,
                                    extra={'prompt_sha256': _h.sha256(_text.encode('utf-8')).hexdigest(),
                                           'piece_type': want,
                                           'layer': _ids[_i] if _i < len(_ids) else ''})
        # the pick, with the platform and the layer count, so a list of 45 can be grouped by
        # where the piece goes rather than read as one long alphabet
        _types = []
        _names = _platform_names()
        for p in layer_prompts.layers.table_files():
            t = layer_prompts.layers.load_table(p)
            # the states are read from the table's own ingredients, without building the prompts
            _st = [layer_prompts.layer_state(L)['state'] for L in (t.get('layers') or [])]
            # where the piece goes. The table's own platform wins when it states one. Where it
            # names several, the type is filed under 'any platform' and the line says which ones,
            # rather than being put under one of them. Where it states none, the group comes from
            # the first word of the type's name and says so, because a name grouping is a way to
            # find a type in a list and is not a claim about the table.
            _stated = str(t.get('platform') or '').strip()
            _pt = str(t.get('piece_type') or '')
            _applies = [n for n in _names if re.search(r'(?<![A-Za-z])' + re.escape(n) + r'(?![A-Za-z])',
                                                       _stated, re.I)] if _stated else []
            _applies = sorted(set(_applies), key=len, reverse=True)
            if len(_applies) >= 2:
                _plat, _from = 'any platform', 'table'
            elif len(_applies) == 1:
                _plat, _from = _applies[0], 'table'
            elif _stated:
                _plat, _from = 'any platform', 'table'
            else:
                _named = next((n for n in _names if _pt.lower().startswith(n.lower())), '')
                _plat, _from = (_named or 'any platform'), ('name' if _named else 'none')
            _types.append({'name': t.get('piece_type'), 'platform': _plat, 'platform_from': _from,
                           'platform_stated': _stated, 'applies_to': _applies,
                           'layers': len(t.get('layers') or []),
                           'unavailable': 'can stop the piece' in _st,
                           'waits_on_him': 'waiting on him' in _st,
                           'early_work': 'early work' in _st})
        res['types'] = _types
        res['piece_type'] = want
        # who chooses and who judges, per layer, with the index's own definitions: the card prints
        # both above the rule, because one read as the other is a wrong job for him
        res['decides'] = [{'id': L.get('id'), 'name': L.get('name'),
                           'who_decides': L.get('who_decides'), 'kind': L.get('kind')}
                          for L in (layer_prompts.layers.table_for(want) or {}).get('layers') or []] \
            if res.get('ok') else []
        res['definitions'] = layer_prompts.layers.field_definitions()
        return _json_passthrough(res)

    if path == '/api/piece-state':
        # One piece in progress. A layer prompt is written from this, so what a layer settles here is
        # what the next layer reads; an answer taken back is a gap again, not a blank.
        import piece_state
        action = str(payload.get('action') or 'state').strip()
        if action == 'open':
            pillar = (payload.get('pillar') or '').strip()
            topic = (payload.get('topic') or '').strip()
            pl = next((x for x in (pillars_data().get('pillars') or []) if x['id'] == pillar), None)
            tp = next((x for x in ((pl or {}).get('topics') or []) if x['id'] == topic), None)
            rend = renderings_data()
            piece = piece_state.new((payload.get('piece_type') or '').strip(),
                                    (payload.get('platform') or '').strip(), pillar, topic,
                                    (payload.get('identity') or 'personal').strip(),
                                    (payload.get('format') or '').strip(),
                                    pid=(payload.get('pid') or '').strip() or None,
                                    subject=(payload.get('subject') or '').strip(),
                                    pillar_name=_rendered((rend.get('pillars') or {}).get(pillar))
                                    or (pl or {}).get('title') or '',
                                    topic_name=_rendered((rend.get('topics') or {}).get(topic))
                                    or (tp or {}).get('title') or '')
            piece_state.save(piece)
            log_event(kind='piece_state', pid=piece['pid'], what='opened',
                      piece_type=piece['piece_type'], pillar=piece['pillar'], topic=piece['topic'])
            return _json_passthrough({'ok': True, 'piece': piece})
        pid = (payload.get('pid') or '').strip()
        piece = piece_state.load(pid)
        if not piece:
            return _json_passthrough({'ok': False, 'why': 'No piece %r is open.' % pid})
        if action == 'answer':
            piece_state.answer(piece, (payload.get('layer') or '').strip(),
                               payload.get('text') or '', payload.get('by') or 'him')
            piece = piece_state.load(pid)
            log_event(kind='piece_state', pid=pid, what='answered',
                      layer=(payload.get('layer') or '').strip())
            if (payload.get('layer') or '').strip() == 'piece':
                # the drafting stage is done when the words land, and the trace says which evidence
                # ids the prompt that produced them carried
                try:
                    import content_job as _cj, evidence as _ev, formats as _fm
                    _fmt = _fm.for_piece_type(piece.get('piece_type') or '')
                    if _fmt.get('ok'):
                        _job = _cj.from_piece(piece, brand(), _fmt['format'])
                        _brief = _ev.brief(_job)
                        _cj.stage(_job, 'generate_text_deliverables', 'complete',
                                  artifact=payload.get('text') or '',
                                  evidence_ids=_brief['source_ids'],
                                  model=str(payload.get('model') or ''))
                except Exception:  # noqa: BLE001
                    pass
        if action == 'subject':
            # the subject the piece is written about, in his words: the write prompt carries it, and
            # an empty one clears it rather than leaving the last subject on the piece
            piece['subject'] = str(payload.get('subject') or '').strip()[:400]
            piece_state.save(piece)
            piece = piece_state.load(pid)
            log_event(kind='piece_state', pid=pid, what='subject')
        if action == 'fact':
            # the one thing only he has: what actually happened, in his own words. The piece step is
            # built on it and the judge names a post that does not carry it.
            piece['fact'] = str(payload.get('fact') or '').strip()[:600]
            piece_state.save(piece)
            piece = piece_state.load(pid)
            log_event(kind='piece_state', pid=pid, what='fact')
        return _json_passthrough({'ok': True, 'piece': piece})

    if path == '/api/layer-prompt':
        # The prompt for one layer of one piece, written at run time from the layer's rule and the
        # piece's state. The rule and the question come from the table unchanged; everything else
        # comes from the piece, and a layer above this one with no answer is named as a gap.
        import layer_prompts, piece_state
        pid = (payload.get('pid') or '').strip()
        piece = piece_state.load(pid) if pid else None
        if pid and not piece:
            return _json_passthrough({'ok': False, 'why': 'No piece %r is open.' % pid})
        want_type = (payload.get('piece_type') or (piece or {}).get('piece_type') or '').strip()
        r = layer_prompts.prompts_for(want_type, piece=piece, brand=_brand_line(), memory=_memory(piece),
                                      source_for=_source_for())
        if not r.get('ok'):
            return _json_passthrough(r)
        ids = [L['id'] for L in (layer_prompts.layers.table_for(want_type) or {}).get('layers') or []]
        want = (payload.get('layer') or '').strip()
        if not want:
            return _json_passthrough(dict(r, piece=piece, ids=ids))
        if want not in ids:
            return _json_passthrough({'ok': False, 'why': '%r is not a layer of %s.' % (want, want_type)})
        i = ids.index(want)
        gaps = [x for x in ids[:i] if not (piece_state.answered(piece, x) if piece else '')]
        return _json_passthrough({'ok': True, 'piece': piece, 'layer': want, 'position': i + 1,
                                  'of': len(ids), 'prompt': r['prompts'][i],
                                  'unanswered_above': gaps})

    if path == '/api/start':
        # The way in: four plain questions in order, the picks in English, ideas when he has none, and
        # a piece opened only when all four are answered. Nothing here touches the network: the only
        # step that needs one is pasting the prompt into a model, and that is his.
        import start_flow, topics as topic_ideas, aims as aim_list
        action = str(payload.get('action') or 'steps').strip()
        _pil = pillars_data().get('pillars') or []
        _rend = renderings_data()
        # which brand kit is loaded now: the aims are generated from it, and nothing from another
        # brand's kit is mixed into the list
        _kit = aim_list.kit_state((load_config() or {}).get('brand_kit'))
        if action == 'steps':
            _cfg = load_config() or {}
            # the summary is the lines the screen prints about the kit; the record is what the aim list
            # is generated from. They are two different things, and the record is the one that is kept:
            # a summary is a list of strings, and a list of strings is not a kit.
            _kit_summary = (brand_kit.summary(brand_kit.load(_cfg.get('brand_kit')))
                            if _cfg.get('brand_kit') else [])
            return _json_passthrough({'ok': True,
                                      'steps': start_flow.steps(PLATFORMS, _pil, _rend,
                                                                aim_list.state(_kit)),
                                      'brand': _kit_summary})
        if action == 'aims':
            # the aims are a list he picks from and searches, not a sentence he has to invent: main
            # aims with the sub-aims under them, and each one saying where it came from
            import strategy as strategy_doc
            _st = aim_list.state(_kit)
            _st['needs'] = strategy_doc.require(_kit, ['personas', 'messaging']).get('missing') or []
            return _json_passthrough(_st)
        if action == 'generate-aims':
            # the door the model will come through. It refuses before anything else when the chapters
            # it reads are empty: the aim path is where he meets the refusal first
            import strategy as strategy_doc
            _gate = strategy_doc.require(_kit, ['personas', 'messaging'])
            if not _gate.get('ok'):
                return _json_passthrough(_gate)
            return _json_passthrough({'ok': True, 'count': 0, 'aims': aim_list.all_aims(_kit),
                                      'derived_from': _gate['have'], 'used_as': _gate['used_as'],
                                      'why': 'The door is open and the chapters are read: %s. Nothing '
                                             'was generated because no model is named yet, and a model '
                                             'costs his money.' % _gate['have']})
        if action == 'generate-themes':
            # the same door for the month's theme, which reads the ICP, the personas and the plan
            import strategy as strategy_doc
            _gate = strategy_doc.require(_kit, ['icp', 'personas', 'plan'])
            if not _gate.get('ok'):
                return _json_passthrough(_gate)
            return _json_passthrough({'ok': True, 'count': 0, 'themes': [],
                                      'derived_from': _gate['have'], 'used_as': _gate['used_as'],
                                      'why': 'The door is open and the chapters are read: %s. Nothing '
                                             'was generated because no model is named yet.' % _gate['have']})
        if action == 'add-aim':
            # an aim that is not in the list is kept for next time, under the main aim he is in, and
            # the same aim twice is one aim
            return _json_passthrough(aim_list.add(payload.get('aim'), payload.get('parent') or '',
                                                  _kit))
        if action == 'ideas':
            _theme = str(payload.get('theme') or (load_config() or {}).get('month_theme') or '').strip()
            return _json_passthrough({'ok': True,
                                      'ideas': topic_ideas.from_month({'theme': _theme}, _pil, _rend)})
        # the aim he picked is stamped as picked, and the piece keeps its place in the list: a
        # generated aim stays linked to the main aim it came under, and to the kit it came from
        _picked = aim_list.pick(ident=str(payload.get('aim_id') or '').strip(),
                                aim=str(payload.get('aim') or '').strip(), kit=_kit)
        if _picked.get('ok'):
            _e = _picked['entry']
            payload = dict(payload, aim=_e['aim'], aim_id=_e['id'], aim_parent=_e['parent'])
        # the piece carries the brand it was written under, like the aims it was chosen from, and the
        # chapter versions the document stood at when it was opened
        import strategy as strategy_doc
        _have, _miss = strategy_doc.versions(_kit)
        payload = dict(payload, kit=_kit.get('kit') or '', kit_sha=_kit.get('kit_sha') or '',
                       derived_from=_have)
        _begun = start_flow.begin(payload, PLATFORMS, _pil, _rend, aim_list.state(_kit))
        if _begun.get('ok'):
            # the piece is a derived thing: a chapter that moves marks it, so the screen can say what
            # needs writing again
            import strategy as strategy_doc
            strategy_doc.record('piece', _begun['piece']['pid'], _kit,
                                _begun['piece'].get('derived_from') or {},
                                extra={'piece_type': _begun['piece'].get('piece_type'),
                                       'aim': _begun['piece'].get('aim')})
        return _json_passthrough(_begun)

    if path == '/api/local':
        # What is already on his machine: the stores, what is readable as it stands, and the one step
        # where Windows or an app needs one. Reading only - every database is opened read-only.
        import local_stores
        action = str(payload.get('action') or 'probe').strip()
        if action == 'probe':
            got = local_stores.probe()
            got['exports'] = local_stores.exports()
            return _json_passthrough(got)
        if action == 'read-whatsapp':
            return _json_passthrough(local_stores.read_whatsapp_export(payload.get('path')))
        if action == 'read-telegram':
            return _json_passthrough(local_stores.read_telegram_export(payload.get('path')))
        if action == 'read-mail':
            return _json_passthrough(local_stores.read_mbox(payload.get('path')))
        if action == 'read-sqlite':
            return _json_passthrough(local_stores.read_sqlite(payload.get('path'),
                                                              payload.get('query') or ''))
        return _json_passthrough({'ok': False, 'why': 'There is no local action called %r.' % action})

    if path == '/api/police':
        # The brand police: the published posts the reader read, checked against the chapters. The dry
        # run comes first - nothing alerts until he has accepted a rule - and a rule this build cannot
        # check is listed as not checkable yet, with the reason.
        import brand_police, strategy as strategy_doc
        import brand_kit as brand_kit_mod
        action = str(payload.get('action') or 'state').strip()
        _kit = aim_list_kit()
        _loaded = brand_kit_mod.load(_kit.get('folder')) if _kit.get('loaded') else {'ok': False}
        # a rule names its chapter by its plain name, and the chapter may have come in from a track, so
        # the map is keyed by that name: the police finds the rule's chapter however it was imported
        _chapters = {}
        if _kit.get('loaded'):
            for _c in strategy_doc.state(_kit)['chapters']:
                if _c['status'] != 'empty':
                    _chapters.setdefault(_c.get('base') or _c['id'], _c['current'])
        _brand = _loaded.get('brand') if _loaded.get('ok') else {}
        _lim = int(payload.get('limit') or 20)
        if action in ('state', 'dry-run'):
            return _json_passthrough(brand_police.dry_run(_brand, _chapters, _lim))
        if action == 'accept':
            return _json_passthrough(brand_police.accept(payload.get('rule'),
                                                         payload.get('yes', True) is not False))
        # the card opens on this: what Rook sees now, every line with its source
        if action == 'seen':
            return _json_passthrough(brand_police.seen(_brand, _chapters, limit=_lim))
        # the run behind the card: the alerts the caps allow, and why the rest wait
        if action == 'monitor':
            return _json_passthrough(brand_police.monitor(_brand, _chapters, limit=_lim))
        if action == 'deliver':
            return _json_passthrough(brand_police.deliver(payload.get('ids')))
        # the days he publishes on, and the days that passed with nothing published
        if action == 'cadence':
            return _json_passthrough(brand_police.cadence())
        if action == 'set-cadence':
            return _json_passthrough(brand_police.set_cadence(payload.get('days'), payload.get('at')))
        if action == 'missed':
            return _json_passthrough(brand_police.missed())
        if action == 'told-missed':
            return _json_passthrough(brand_police.told_missed(payload.get('dates')))
        return _json_passthrough({'ok': False,
                                  'why': 'The brand police has no action called %r.' % action})

    if path == '/api/strategy':
        # The brand strategy document inside Rook: eight chapters, each a list of versions, and what was
        # derived from which version. A chapter that is empty says so and carries its one question.
        import strategy as strategy_doc
        action = str(payload.get('action') or 'state').strip()
        _kit_rec = aim_list_kit()
        if action == 'state':
            return _json_passthrough(strategy_doc.state(_kit_rec))
        if action == 'chapter':
            return _json_passthrough(strategy_doc.chapter(_kit_rec, payload.get('chapter')))
        if action == 'add-version':
            got = strategy_doc.add_version(_kit_rec, payload.get('chapter'), payload.get('body'),
                                           payload.get('source') or 'he wrote it',
                                           payload.get('by') or 'him')
            if got.get('ok'):
                log_event(kind='strategy_chapter', chapter=str(payload.get('chapter') or ''),
                          n=(got.get('chapter') or {}).get('current'))
            return _json_passthrough(got)
        if action == 'confirm':
            return _json_passthrough(strategy_doc.confirm(_kit_rec, payload.get('chapter'),
                                                          payload.get('n')))
        if action == 'import-strategy':
            # the folder or the zip he chose: every chapter goes in, per track, as the current version
            import strategy_load
            return _json_passthrough(strategy_load.load_strategy(payload.get('path'), _kit_rec))
        if action == 'empty-list':
            # the app's own list of what is still empty, written from the chapters by the one counter
            import strategy_load
            return _json_passthrough(strategy_load.empty_list(_kit_rec))
        if action == 'load-kit':
            # the same screen closes the kit gate: a kit folder is what the gate has been asking for
            import strategy_load
            got = strategy_load.load_kit(payload.get('path'))
            if got.get('ok'):
                log_event(kind='brand_kit', folder=got.get('folder'), name=got.get('name'))
            return _json_passthrough(got)
        if action == 'needs-regenerating':
            # what a chapter change left behind, grouped by the chapter that moved
            return _json_passthrough(strategy_doc.needs_regenerating(_kit_rec))
        return _json_passthrough({'ok': False,
                                  'why': 'The strategy document has no action called %r.' % action})

    if path == '/api/brand-kit':
        # One brand in one folder. Loading a kit points every reader of the brand at that folder; a
        # folder with no brand.json in it is refused with the reason rather than half-loaded.
        action = str(payload.get('action') or 'state').strip()
        if action == 'load':
            kit = brand_kit.load(payload.get('folder'))
            if kit.get('ok'):
                save_config({'brand_kit': kit['folder']})
                log_event(kind='brand_kit', folder=kit['folder'], name=kit['name'])
            return _json_passthrough({'ok': bool(kit.get('ok')), 'why': kit.get('why') or '',
                                      'folder': kit.get('folder') or '',
                                      'summary': brand_kit.summary(kit)})
        _folder = (load_config() or {}).get('brand_kit') or ''
        kit = brand_kit.load(_folder) if _folder else {'ok': False, 'why': 'No brand folder is loaded yet.'}
        return _json_passthrough({'ok': bool(kit.get('ok')), 'folder': _folder,
                                  'summary': brand_kit.summary(kit)})

    if path == '/api/model-run':
        # The model path, ready and not wired to a button. It costs his money, so it does nothing until
        # he names the model and puts a key in the vault: the key comes from the window, a named model
        # is required, and the run states its cost before it bills. Nothing here is on a screen.
        import layer_behavior
        action = str(payload.get('action') or 'state').strip()
        if action == 'state':
            return _json_passthrough({'ok': True, 'results': layer_behavior.recent(20),
                                      'model': (load_config() or {}).get('model_name') or '',
                                      'prices_read': layer_behavior.PRICES_READ,
                                      'why': 'No screen reaches this. It is here so the path exists '
                                             'when he answers on the key.'})
        _model = str(payload.get('model') or (load_config() or {}).get('model_name') or '').strip()
        if _model:
            save_config({'model_name': _model})
        return _json_passthrough(layer_behavior.run(
            piece_type=(payload.get('piece_type') or '').strip() or None,
            model=_model, key=str(payload.get('key') or ''),
            max_calls=int(payload.get('max_calls') or 24),
            spend=bool(payload.get('spend')), all_types=bool(payload.get('all')),
            only=payload.get('layers') or None))

    if path == '/api/paste-check':
        # the whole paste at once: which layer each part belongs to, what each part breaks, and the
        # layer that fails first with the line in his paste that broke it. Nothing here spends, and
        # nothing here guesses a layer it cannot place.
        import paste_check, piece_state
        _pid = (payload.get('pid') or '').strip()
        _piece = piece_state.load(_pid) if _pid else None
        _type = (payload.get('piece_type') or (_piece or {}).get('piece_type') or '').strip()
        return _json_passthrough(paste_check.check(payload.get('text'), _type,
                                                   (payload.get('platform') or
                                                    (_piece or {}).get('platform') or '').strip(),
                                                   brand(), piece=_piece))

    if path == '/api/sources':
        # the material: a page or a file in, with its hash, its date and who wrote it; the passage that
        # answers a rule out; and a fetch that reads robots.txt before it reads the page
        import sources
        action = str(payload.get('action') or 'state').strip()
        if action == 'add':
            return _json_passthrough(sources.add_text(payload.get('text'), payload.get('url'),
                                                      payload.get('title'), payload.get('author'),
                                                      payload.get('read_on'), 'file'))
        if action == 'fetch':
            return _json_passthrough(sources.fetch(payload.get('url'), payload.get('title'),
                                                   payload.get('author')))
        if action == 'search':
            return _json_passthrough({'ok': True, 'passages': sources.search(payload.get('query') or '')})
        if action == 'from-reader':
            # what his browser read: the window fetched and read the page, this stores it with its
            # source. Nothing here reaches the network on its own.
            return _json_passthrough(sources.from_reader(payload.get('url'), payload.get('text'),
                                                         payload.get('title'), payload.get('author'),
                                                         payload.get('read_on'),
                                                         payload.get('robots') or ''))
        return _json_passthrough(dict(sources.state(), ok=True))

    if path == '/api/growth':
        # the brain grows, the code does not: proposals from its own evidence, each with the check
        # that would prove it, and nothing adopted without that check
        import growth
        action = str(payload.get('action') or 'state').strip()
        if action == 'propose':
            made = growth.proposals()
            return _json_passthrough({'ok': True, 'made': made, 'state': growth.state()})
        if action == 'prove':
            return _json_passthrough(growth.prove(payload.get('id'), payload.get('passed'), payload.get('note')))
        if action == 'adopt':
            return _json_passthrough(growth.adopt(payload.get('id')))
        return _json_passthrough(growth.state())

    if path == '/api/reader':
        # the reader: the allowlist, the ledger, the gaps, the indicators and the decisions. The
        # browser window itself is the next step; every rule it will obey is here and tested.
        import reader
        action = str(payload.get('action') or 'status').strip()
        if action == 'refuse':
            return _json_passthrough({'ok': True, 'refused': reader.refuse(payload.get('do'))})
        if action == 'can-read':
            return _json_passthrough(reader.can_read(payload.get('platform')))
        if action == 'challenge':
            # one copy of the challenge rule for the read and for the sign-in
            return _json_passthrough(reader.challenge(payload.get('text')))
        if action == 'due':
            return _json_passthrough(reader.due(payload.get('platform')))
        if action == 'seen':
            return _json_passthrough({'ok': True, 'platforms': reader.platforms_seen()})
        if action == 'target':
            return _json_passthrough(reader.check_target(payload.get('platform'),
                                                         payload.get('url'), payload.get('text')))
        if action == 'read-page':
            return _json_passthrough(reader.read_page(payload.get('platform'), payload.get('view'),
                                                      payload.get('url'), payload.get('text')))
        if action == 'record':
            return _json_passthrough(reader.record(payload.get('platform'), payload.get('view'),
                                                   payload.get('url'), payload.get('numbers'),
                                                   payload.get('posts'), payload.get('gaps'),
                                                   payload.get('stopped'),
                                                   bool(payload.get('gap_only'))))
        if action == 'indicator':
            return _json_passthrough(reader.indicator(payload.get('name'), payload.get('posts'),
                                                      payload.get('rule'), payload.get('source'),
                                                      payload.get('over')))
        if action == 'decision':
            return _json_passthrough(reader.decision(payload.get('question'), payload.get('answer'),
                                                     payload.get('reading'), payload.get('posts_covered')))
        return _json_passthrough(reader.status())

    if path == '/api/watch':
        # what the monitor can see with the window closed and no accounts
        return _json_passthrough(watch_state())

    if path == '/api/phrases':
        # the words bank: his own phrases, with their sources and dates, and the rules that keep an
        # internal line out of client copy and an unverified one out of a hook
        import phrases
        action = str(payload.get('action') or 'search').strip()
        if action == 'offers':
            return _json_passthrough(phrases.offers(payload))
        return _json_passthrough(phrases.search(payload.get('q') or ''))

    if path == '/api/bank':
        # the material bank: every item with its licence, its date and where it came from, and
        # nothing usable in a piece until it has those three
        import bank
        action = str(payload.get('action') or 'list').strip()
        if action == 'list':
            return _json_passthrough(bank.listing(payload))
        if action == 'add':
            return _json_passthrough(bank.add(payload))
        if action == 'update':
            return _json_passthrough(bank.update(payload))
        if action == 'remove':
            return _json_passthrough(bank.remove(payload))
        if action == 'scan':
            return _json_passthrough(bank.scan())
        if action == 'use':
            # the point of use: may this file go into a piece
            return _json_passthrough(bank.check_use(payload))
        return _json_passthrough({'ok': False, 'message': 'The bank does not do %r.' % action})

    if path == '/api/judge-piece':
        # the finished piece: the renderer measured the file, this applies the type's own table to
        # what it measured. A layer that could not be judged is never reported as passed.
        import piece_judge
        import bank as _bank
        # the point of use for the material bank: a file that is in the bank may not go into a piece
        # until it carries its licence, the day it was read, and where it came from. Refused here,
        # before anything is measured, with the missing fields named.
        _use = _bank.check_use({'path': payload.get('file_path') or ''})
        if isinstance(_use, dict) and _use.get('ok') is False:
            _use['file_name'] = str(payload.get('file_name') or '')
            return _json_passthrough(_use)
        _goal, _sources, _fact = '', '', ''
        _pid = str(payload.get('pid') or '').strip()
        if _pid:
            try:
                import chain as _chain, piece_state as _ps
                _p = _ps.load(_pid)
                _goal = _chain.answer_for(_p, 'goal')
                _fact = str(_p.get('fact') or '')
                _sources = '\n'.join(str(((_p.get('answers') or {}).get(k) or {}).get('text') or '')
                                     for k in (_p.get('answers') or {}))
            except Exception:  # noqa: BLE001
                _goal, _sources = '', ''
        _j = piece_judge.judge((payload.get('piece_type') or '').strip(),
                               (payload.get('platform') or '').strip(),
                               payload.get('facts') or {},
                               payload.get('words') or {},
                               action=_goal, sources=_sources, fact=_fact)
        if isinstance(_j, dict):
            _j['file_name'] = str(payload.get('file_name') or '')
            try:
                import brand_exec
                _kit = brand()
                if _kit.get('ok'):
                    _bb = brand_exec.check_piece(_j, _kit)
                    _j['brand'] = {'breaks': _bb, 'unmeasured': brand_exec.unmeasured(_kit)}
                    if _bb:
                        _j['passed'] = False
                        _j['state'] = 'outside the brand'
            except Exception:  # noqa: BLE001
                _j['brand'] = {'breaks': [], 'unmeasured': []}
        return _json_passthrough(_j)

    if path == '/api/accent':
        # the accent is a rule of the type layer, and this is where a piece asks for it
        return _json_passthrough(accent_plan(payload.get('words') or ''))

    if path == '/api/gate':
        res = gate_report((payload.get('path') or '').strip() or None,
                          (payload.get('platform') or '').strip() or None,
                          (payload.get('format') or '').strip() or None,
                          payload.get('text') or '',
                          (payload.get('ask') or '').strip(),
                          colors=payload.get('colors') or [],
                          report=payload.get('report') or {},
                          confirmed=payload.get('confirmed') or [])
        return _json_passthrough(res)

    if path == '/api/pick-file':
        code = ('import tkinter as tk\n'
                'from tkinter import filedialog\n'
                'r=tk.Tk(); r.withdraw(); r.attributes("-topmost", True)\n'
                'p=filedialog.askopenfilename(title="Choose what you made")\n'
                'print(p or "")\n')
        try:
            pr = subprocess.run([sys.executable, '-c', code], capture_output=True,
                                text=True, timeout=300)
            chosen = (pr.stdout or '').strip()
            return _json_passthrough({'ok': bool(chosen), 'path': chosen})
        except Exception:  # noqa: BLE001
            return _json_passthrough({'ok': False, 'message': 'No file picker on this machine. '
                                                      'Type the path instead.'})

    if path == '/api/platform-spec':
        pid = (payload.get('id') or '').strip()
        raw = payload.get('fields')
        if not isinstance(raw, dict):
            raw = {}
        page = str(payload.get('platform_page') or '').strip()
        day = str(payload.get('checked') or '').strip()
        clean, refused, bad_date = {}, [], []
        for k, v in raw.items():
            if not isinstance(v, dict):
                continue
            val = str(v.get('value') or '').strip()
            if not val:
                continue
            src = str(v.get('source') or '').strip() or page
            chk = str(v.get('checked') or '').strip() or day
            if not src:
                refused.append(k)
                continue
            try:
                time.strptime(chk, '%Y-%m-%d')
            except Exception:  # noqa: BLE001
                bad_date.append(k)
                continue
            clean[k] = {'value': val, 'source': src, 'checked': chk}
        specs = save_platform_spec(pid, checked=day, platform_page=page, fields=clean)
        msgs = []
        if refused:
            msgs.append('Not saved: %s has no page. A number with no page behind it is not saved.'
                        % ', '.join(sorted(refused)))
        if bad_date:
            msgs.append('Not saved: %s needs the date you read the page, as YYYY-MM-DD.'
                        % ', '.join(sorted(bad_date)))
        return _json_passthrough({'ok': not msgs, 'specs': specs, 'messages': msgs})

    if path == '/api/type-spec':
        pid = (payload.get('id') or '').strip()
        tid = (payload.get('type') or '').strip()
        raw = payload.get('fields')
        if not isinstance(raw, dict):
            raw = {}
        page = str(payload.get('source') or '').strip()
        day = str(payload.get('checked') or '').strip()
        clean, refused, bad_date = {}, [], []
        for k, v in raw.items():
            if not isinstance(v, dict):
                continue
            val = str(v.get('value') or '').strip()
            if not val:
                continue
            src = str(v.get('source') or '').strip() or page
            if src.startswith('book:'):
                continue          # الكتاب مش صفحة منصة، ومش بيتحفظ كقراية
            chk = str(v.get('checked') or '').strip() or day
            if not src:
                refused.append(k)
                continue
            try:
                time.strptime(chk, '%Y-%m-%d')
            except Exception:  # noqa: BLE001
                bad_date.append(k)
                continue
            clean[k] = {'value': val, 'source': src, 'checked': chk}
        specs = save_type_spec(pid, tid, fields=clean,
                               types_checked=(day if payload.get('list') else None),
                               types_source=(page if payload.get('list') else None))
        msgs = []
        if refused:
            msgs.append('Not saved: %s has no page. A number with no page behind it is not saved.'
                        % ', '.join(sorted(refused)))
        if bad_date:
            msgs.append('Not saved: %s needs the date you read the page, as YYYY-MM-DD.'
                        % ', '.join(sorted(bad_date)))
        return _json_passthrough({'ok': not msgs, 'specs': specs, 'messages': msgs})

    if path == '/api/exception':
        rule = (payload.get('rule') or '').strip()
        reason = (payload.get('reason') or '').strip()
        if not rule:
            return _json_passthrough({'ok': False, 'messages': ['No rule to keep.']})
        if not reason:
            return _json_passthrough({'ok': False,
                               'messages': ['Write the reason in one line, then keep it.']})
        row = add_exception(rule, (payload.get('surface') or '').strip(),
                            (payload.get('what') or '').strip(), reason)
        return _json_passthrough({'ok': True, 'row': row, 'audit': audit()})

    if path == '/api/telegram':
        cfg = load_config()
        tok = (payload.get('token') or '').strip()
        if tok:
            cfg['tg_token'] = tok
            cfg.pop('tg_chat', None)          # توكن جديد = ربط جديد
        if payload.get('time'):
            cfg['tg_time'] = payload['time'].strip()
        if payload.get('chat_id'):
            cfg['tg_chat'] = payload['chat_id'].strip()
        save_config(cfg)
        if payload.get('action') == 'connect':
            tok = load_config().get('tg_token')
            if not tok:
                return _json_passthrough({'ok': False, 'message': 'Paste the bot token first.'})
            upd = tg_call(tok, 'getUpdates', {'limit': 20})
            if not upd.get('ok'):
                return _json_passthrough({'ok': False, 'message': upd.get('message')})
            chat = None
            for u in reversed(upd.get('result') or []):
                msg = u.get('message') or u.get('channel_post') or {}
                if msg.get('chat', {}).get('id'):
                    chat = msg['chat']['id']
                    break
            if chat is None:
                return _json_passthrough({'ok': False, 'message':
                                   'No chat yet. Open your bot in Telegram, send it any message, then press Connect again.'})
            save_config({'tg_chat': chat})
            res = send_digest(load_config(), late=False)
            return _json_passthrough({'ok': bool(res.get('ok')),
                               'message': 'Connected. A test message is on its way.' if res.get('ok')
                               else res.get('message'),
                               'state': telegram_state()})
        if payload.get('action') == 'send':
            res = send_digest(load_config(), late=False)
            return _json_passthrough({'ok': bool(res.get('ok')),
                               'message': res.get('message') or 'Sent.',
                               'state': telegram_state()})
        return _json_passthrough({'ok': True, 'state': telegram_state()})

    if path == '/api/month':
        cfg = load_config()
        key = (payload.get('key') or month_key()).strip()
        ms = cfg.get('months') or {}
        m = ms.get(key) or {}
        if 'theme' in payload:
            m['theme'] = (payload.get('theme') or '').strip()
        if 'anchor' in payload:
            cfg['anchor'] = (payload.get('anchor') or '').strip()
        if 'topics' in payload and isinstance(payload['topics'], list):
            known = {}
            for p_ in pillars_data().get('pillars') or []:
                for tp in p_.get('topics') or []:
                    known[tp.get('id')] = (tp.get('title') or '', p_.get('id') or '')
            rows = []
            for t in payload['topics'][:40]:
                tid = t.get('id') or ''
                title = (t.get('title') or '').strip()
                pillar = (t.get('pillar') or '').strip()
                if not title and tid in known:
                    title, kp = known[tid]
                    pillar = pillar or kp
                if not title:
                    continue
                rows.append({'id': tid or ('m%s-%d' % (key.replace('-', ''), len(rows) + 1)),
                             'title': title, 'pillar': pillar})
            m['topics'] = rows
        ms[key] = m
        cfg['months'] = ms
        save_config(cfg)
        return _json_passthrough({'ok': True, 'month': current_month(),
                           'assignment': decide(), 'week': week_state()})

    if path == '/api/stage':
        pid = (payload.get('pid') or '').strip()
        stage = (payload.get('stage') or '').strip()
        if pid and stage in PIPE:
            log_event(kind='stage', pid=pid, stage=stage)
        return _json_passthrough({'ok': True, 'assignment': decide()})

    if path == '/api/boxes':
        cfg = load_config()
        boxes = cfg.get('boxes') or {}
        for biz in ('Launch', 'Growth'):
            if isinstance(payload.get(biz), dict):
                boxes[biz] = {k: (float(v) if str(v).strip() not in ('', 'None') else None)
                              for k, v in payload[biz].items()}
        cfg['boxes'] = boxes
        save_config(cfg)
        return _json_passthrough({'ok': True, 'assignment': decide(), 'boxes': boxes})

    if path == '/api/week':
        cfg = load_config()
        if 'capacity_hours' in payload:
            cfg['capacity_hours'] = payload.get('capacity_hours') or None
        if 'hours_per_piece' in payload:
            cfg['hours_per_piece'] = payload.get('hours_per_piece') or None
        if 'setup_minutes' in payload:
            cfg['setup_minutes'] = payload.get('setup_minutes') or None
        if 'buffer_pct' in payload:
            cfg['buffer_pct'] = payload.get('buffer_pct') or None
        if 'rhythm' in payload and isinstance(payload['rhythm'], list):
            rows = []
            for r in payload['rhythm'][:7]:
                rows.append({'day': int(r.get('day') or 0),
                             'topic': (r.get('topic') or '').strip(),
                             'format': (r.get('format') or '').strip(),
                             'time': (r.get('time') or '').strip(),
                             'reactive': bool(r.get('reactive')),
                             'reply': (r.get('reply') or '').strip()})
            cfg['rhythm'] = rows
        if 'planned_mix' in payload and isinstance(payload['planned_mix'], dict):
            vals = {}
            for k, v in payload['planned_mix'].items():
                try:
                    f = float(v)
                except Exception:  # noqa: BLE001
                    continue
                if f > 0:
                    vals[k] = f
            total = sum(vals.values())
            if abs(total - 100) > 0.01:
                return _json_passthrough({'ok': False, 'messages': [
                    'The mix has to add up to 100. It adds up to %g now, %s %g.'
                    % (round(total, 1), 'short by' if total < 100 else 'over by',
                       round(abs(100 - total), 1))], 'total': round(total, 1)})
            cfg['planned_mix'] = vals
        save_config(cfg)
        return _json_passthrough({'ok': True, 'week': week_state(), 'assignment': decide()})

    if path == '/api/reading':
        # A box he left empty is a number he did not give. It stays unknown: it is not a zero,
        # and the stage is not decided on it.
        def _count(name):
            raw = payload.get(name)
            if raw is None or str(raw).strip() == '':
                return None
            try:
                v = int(float(str(raw).strip()))
            except Exception:  # noqa: BLE001
                raise ValueError(name)
            if v < 0:
                raise ValueError(name)
            return v
        try:
            strangers = _count('strangers')
            repeats = _count('repeats')
        except ValueError:  # noqa: BLE001
            return _json_passthrough({'ok': False, 'messages': ['The readings are numbers.']})
        date = str(payload.get('date') or '').strip()
        if not re.match(r'^\d{4}-\d{2}-\d{2}$', date):
            return _json_passthrough({'ok': False, 'messages': [
                'A number with no date cannot be compared. Put the day you counted them, as YYYY-MM-DD.']})
        if strangers is None and repeats is None:
            return _json_passthrough({'ok': False, 'messages': [
                'Two boxes are empty: strangers who bought, and repeat buyers. Nothing is filled '
                'with a zero here, so nothing was recorded.']})
        log_event(kind='reading', strangers=strangers, repeats=repeats, date=date,
                  source='from your own record')
        obj = (payload.get('objection') or '').strip()
        if obj:
            log_event(kind='objection', text=obj)
        return _json_passthrough({'ok': True, 'assignment': decide(), 'state': state_model()})

    if path == '/api/backup':
        res = backup_now(force=True)
        return _json_passthrough({'ok': bool(res.get('ok')), 'result': res,
                           'health': data_health()})

    if path == '/api/restore':
        res = restore_from_backup((payload.get('path') or '').strip() or None)
        return _json_passthrough({'ok': bool(res.get('ok')), 'result': res,
                           'health': data_health(), 'assignment': decide(),
                           'state': state_model()})

    if path == '/api/update':
        try:
            with LOCK:
                res = do_update((payload.get('zip') or '').strip())
        except Exception:  # noqa: BLE001
            res = {'ok': False, 'messages': ['The update stopped: ' + traceback.format_exc()]}
        say('[update] %s' % (res.get('line') or res.get('messages')))
        return _json_passthrough(res)

    if path == '/api/piece-reading':
        # a reading belongs to the platform the piece went out on: if the screen does not say
        # which, the piece's own record does
        _plat = (payload.get('platform') or '').strip()
        if not _plat:
            for _e in read_events():
                if (_e.get('kind') == 'piece' and _e.get('pid') == payload.get('pid')
                        and _e.get('platform')):
                    _plat = _e.get('platform')
                    break
        res = add_piece_reading(payload.get('pid'), _plat,
                                payload.get('reach'), payload.get('engagement'),
                                payload.get('source'), payload.get('date'),
                                likes=payload.get('likes'), comments=payload.get('comments'),
                                shares=payload.get('shares'), saves=payload.get('saves'),
                                origin=payload.get('origin'))
        return _json_passthrough(res)

    if path == '/api/shelf':
        res = add_claim(payload.get('title'), payload.get('url'), payload.get('date'),
                        payload.get('quote'), payload.get('claim'), payload.get('test'))
        return _json_passthrough(res)

    if path == '/api/refresh-spec':
        pid = (payload.get('id') or '').strip()
        try:
            res = check_spec(pid)
        except Exception:  # noqa: BLE001
            res = {'ok': False, 'why': 'The check stopped: %s'
                                       % traceback.format_exc().splitlines()[-1]}
        res['state'] = spec_check_state(pid)
        return _json_passthrough(res)

    if path == '/api/reply-block':
        mins = str(payload.get('minutes') or '').strip()
        cfg = load_config()
        if mins:
            try:
                n = int(float(mins))
            except Exception:  # noqa: BLE001
                return _json_passthrough({'ok': False, 'message': 'The minutes have to be a number.'})
            if n <= 0 or n > 600:
                return _json_passthrough({'ok': False,
                                   'message': 'The minutes have to be between 1 and 600.'})
            cfg['reply_minutes'] = n
            save_config(cfg)
        if payload.get('done'):
            if not cfg.get('reply_minutes'):
                return _json_passthrough({'ok': False,
                                   'message': 'Put in how long you stayed, in minutes, then log it.'})
            log_event(kind='reply_block', minutes=cfg['reply_minutes'],
                      published_today=reply_block_state().get('published_today') or 0)
            return _json_passthrough({'ok': True, 'state': reply_block_state(),
                               'message': 'Logged: %d minutes at the keyboard.' % cfg['reply_minutes']})
        return _json_passthrough({'ok': True, 'state': reply_block_state(), 'message': 'Saved.'})

    if path == '/api/restore-code':
        res = restore_code()
        tree_state(refresh=True)
        return _json_passthrough(res)

    if path == '/api/restart':
        _json_passthrough({'ok': True})
        restart_app()
        return

    if path == '/api/pick-zip':
        code = ('import tkinter as tk\n'
                'from tkinter import filedialog\n'
                'r=tk.Tk(); r.withdraw(); r.attributes("-topmost", True)\n'
                'p=filedialog.askopenfilename(title="Choose the update zip",'
                ' filetypes=[("Zip","*.zip")])\n'
                'print(p or "")\n')
        try:
            pr = subprocess.run([sys.executable, '-c', code], capture_output=True,
                                text=True, timeout=180)
            chosen = (pr.stdout or '').strip()
            return _json_passthrough({'ok': bool(chosen), 'path': chosen,
                               'message': '' if chosen else 'No file chosen.'})
        except Exception:  # noqa: BLE001
            return _json_passthrough({'ok': False,
                               'message': 'No file picker on this machine. Type the path.'})
    if path == '/api/gates':
        # The acceptance gates, answered from the code and the record, and the ones not met named.
        import gates as _gates
        return _json_passthrough(_gates.report(deep=bool(payload.get('deep', True))))

    if path == '/api/learning':
        # His edits, the pattern in them, and a proposal that waits for his approval.
        import learning as _learn
        action = str(payload.get('action') or 'state').strip()
        if action == 'state':
            return _json_passthrough(_learn.state())
        if action == 'record':
            return _json_passthrough(_learn.record(payload.get('pid') or '', payload.get('draft') or '',
                                                   payload.get('edited') or '',
                                                   payload.get('reason') or '',
                                                   payload.get('job_id') or ''))
        if action == 'propose':
            return _json_passthrough(_learn.propose(payload.get('pid') or '', payload.get('draft') or '',
                                                    payload.get('edited') or '',
                                                    payload.get('reason') or '',
                                                    payload.get('path') or 'seed/brand.json',
                                                    payload.get('before'), payload.get('after')))
        return _json_passthrough({'ok': False, 'why': 'Unknown action for learning: %s' % action})

    if path == '/api/connectors':
        # Read only, through a documented method, and never a post. What is not authorised says so.
        import connectors as _cn
        action = str(payload.get('action') or 'state').strip()
        if action == 'state':
            return _json_passthrough(_cn.state())
        if action == 'authorise':
            return _json_passthrough(_cn.authorise(payload.get('connector_id') or '',
                                                   payload.get('token_ref') or '',
                                                   payload.get('scopes') or []))
        if action == 'revoke':
            return _json_passthrough(_cn.revoke(payload.get('connector_id') or ''))
        if action == 'monitor':
            import piece_memory
            return _json_passthrough(_cn.monitor(piece_memory.history(limit=200)))
        if action == 'refuse':
            return _json_passthrough(_cn.refuse(payload.get('what') or ''))
        return _json_passthrough({'ok': False, 'why': 'Unknown action for the connectors: %s' % action})

    if path == '/api/media':
        # The media contract: which modality sources a job uses, and what this build cannot read.
        import media as _md
        action = str(payload.get('action') or 'state').strip()
        if action == 'state':
            return _json_passthrough(_md.adapter_state())
        if action == 'plan':
            return _json_passthrough(_md.plan(payload.get('mode') or 'AUDIO_ONLY',
                                              bool(payload.get('requires_visual'))))
        if action == 'captions':
            return _json_passthrough(_ingest_captions(payload))
        return _json_passthrough({'ok': False, 'why': 'Unknown action for media: %s' % action})

    if path == '/api/health':
        # The operator view: what is working, checked by running it, and what is not measured said so.
        import health as _health
        return _json_passthrough(_health.report(deep=bool(payload.get('deep', True))))

    if path == '/api/improve':
        # Section 12.1's loop: what it may change, what it refuses, and every run it has made. A run is
        # only started by the worker or by him; this route reports and records.
        import improve as _im
        action = str(payload.get('action') or 'state').strip()
        if action == 'state':
            return _json_passthrough({'ok': True, 'summary': _im.summary(),
                                      'runs': _im.runs(int(payload.get('limit') or 20)),
                                      'surface': _im.SURFACE, 'forbidden': _im.FORBIDDEN})
        if action == 'propose':
            return _json_passthrough(_im.propose(payload.get('kind') or '',
                                                 payload.get('path') or '',
                                                 payload.get('before') or '',
                                                 payload.get('after') or '',
                                                 payload.get('reason') or '',
                                                 payload.get('source_ids') or []))
        return _json_passthrough({'ok': False, 'why': 'Unknown action for the loop: %s' % action})

    if path == '/api/knowledge':
        # The knowledge store: one sqlite file per tool, FTS5, and an ingestion that keeps every stage.
        # Every action names the tool and the collection; nothing defaults to a global library.
        import knowledge as _kn, ingest as _ing
        action = str(payload.get('action') or 'state').strip()
        tool = str(payload.get('tool') or 'rook-writing').strip()
        collection = str(payload.get('collection') or 'research').strip()
        if action == 'state':
            return _json_passthrough({'ok': True, 'stats': _kn.stats(tool),
                                      'sources': _kn.sources(tool, collection or None),
                                      'jobs': _ing.jobs(tool),
                                      'retrievals': _kn.retrievals(tool)})
        if action == 'search':
            return _json_passthrough(_kn.search(tool, payload.get('query') or '',
                                                collection_ids=[collection] if collection else None,
                                                limit=int(payload.get('limit') or 5)))
        if action == 'source':
            return _json_passthrough(_kn.get_source(tool, payload.get('source_id') or ''))
        if action == 'delete':
            return _json_passthrough(_kn.delete_source(tool, payload.get('source_id') or ''))
        if action == 'ingest-text':
            return _json_passthrough(_ing.ingest_text(
                tool, collection, payload.get('title') or 'a note', payload.get('text') or '',
                {'language': payload.get('language') or 'unknown',
                 'license_or_permission': payload.get('license') or 'user-provided'}))
        if action == 'ingest-file':
            return _json_passthrough(_ing.ingest_file(
                tool, collection, payload.get('path') or '',
                {'language': payload.get('language') or 'unknown',
                 'license_or_permission': payload.get('license') or 'user-provided'}))
        if action == 'ingest-url':
            return _json_passthrough(_ing.ingest_url(
                tool, collection, payload.get('url') or '',
                {'language': payload.get('language') or 'unknown',
                 'license_or_permission': payload.get('license') or 'user-provided'}))
        if action == 'retry':
            return _json_passthrough(_ing.retry(tool, payload.get('job_id') or ''))
        return _json_passthrough({'ok': False, 'why': 'Unknown action for the knowledge store: %s' % action})

    if path == '/api/job':
        # One content job: the typed record of what was asked for, the stages it ran, and the trace.
        # The evaluation runs here too, because the only honest place for a number about the pipeline
        # is beside the job it was measured on.
        import content_job as _cj, evidence as _ev, formats as _fm, piece_state
        action = str(payload.get('action') or 'state').strip()
        if action == 'evaluate':
            import evaluation as _eval
            return _json_passthrough(_eval.run())
        if action == 'catalog':
            return _json_passthrough(_fm.catalog())
        pid = (payload.get('pid') or '').strip()
        piece = piece_state.load(pid)
        if not piece:
            return _json_passthrough({'ok': False, 'why': 'No piece %r is open.' % pid})
        fmt = _fm.for_piece_type(piece.get('piece_type') or '')
        if not fmt.get('ok'):
            return _json_passthrough({'ok': False, 'why': fmt.get('why') or 'no format'})
        job = _cj.from_piece(piece, brand(), fmt['format'])
        valid = _cj.validate(job)
        if action in ('state', ''):
            brief = _ev.brief(job)
            return _json_passthrough({'ok': True, 'job': job, 'validation': valid,
                                      'evidence': _ev.state(brief), 'trace': _cj.trace(job['job_id']),
                                      'format': _fm.stamp(fmt['format'])})
        if action == 'evidence':
            brief = _ev.brief(job)
            _cj.stage(job, 'retrieve_or_discover_evidence',
                      'complete' if brief['status'] == 'ok' else 'skipped',
                      artifact=brief['brief_id'], evidence_ids=brief['source_ids'],
                      why='' if brief['status'] == 'ok' else 'nothing in the library answers this job')
            _cj.stage(job, 'build_evidence_brief', 'complete', artifact=brief['brief_id'],
                      evidence_ids=brief['source_ids'])
            return _json_passthrough({'ok': True, 'evidence': _ev.state(brief), 'brief': brief})
        if action == 'review':
            # the review stage: the format's rules in code, then the judge over the words, and the
            # things it cannot support are named one by one
            text = str(payload.get('text') or '').strip()
            if not text:
                text = str((((piece.get('answers') or {}).get('piece') or {}).get('text')) or '').strip()
            brief = _ev.brief(job)
            fmt_check = _fm.check(fmt['format'], text)
            judged = _judge_piece(piece, text, brief)
            # every check this build can run, in one pass: the format, the brand kit, the evidence and
            # the fact, and repetition against what he has already published
            import review as _review
            full = _review.review(text, job, brief, brand(), fmt['format'], fact=piece.get('fact') or '')
            _cj.stage(job, 'run_brand_claim_policy_and_format_checks',
                      'complete' if full['ok'] else 'failed',
                      artifact=text, evidence_ids=brief['source_ids'],
                      why='' if full['ok'] else full['line'])
            _cj.stage(job, 'package_draft_with_sources_and_trace', 'complete', artifact=text,
                      evidence_ids=brief['source_ids'])
            return _json_passthrough({'ok': True, 'format': fmt_check, 'judge': judged,
                                      'evidence': _ev.state(brief),
                                      'review': _review.report(full),
                                      'checks': full['checks'], 'duplicates': full['duplicates'],
                                      'line': full['line']})
        if action == 'package':
            text = str(payload.get('text') or '').strip() or \
                str((((piece.get('answers') or {}).get('piece') or {}).get('text')) or '').strip()
            brief = _ev.brief(job)
            fmt_check = _fm.check(fmt['format'], text)
            judged = _judge_piece(piece, text, brief)
            checks = dict(fmt_check)
            checks['unsupported'] = ((judged.get('writing') or {}).get('unsupported') or [])
            doc = _cj.package(job, draft=text, brief=brief, checks=checks)
            return _json_passthrough({'ok': True, 'package': doc})
        if action == 'feedback':
            got = _cj.feedback(job['job_id'], payload.get('verdict'), payload.get('reason') or '',
                               payload.get('text') or '')
            return _json_passthrough(got)
        return _json_passthrough({'ok': False, 'why': 'Unknown action for the job: %s' % action})

    if path == '/api/marsad':
        # Rook's own Marsad: the market, read. Its judgements carry the outlet, the page and the day
        # each one was read; a judgement with no source is refused and counted, never softened.
        import marsad
        action = str(payload.get('action') or 'state').strip()
        if action == 'read':
            res = marsad.read()
            res['judgements'] = marsad.judgements()
            res['line'] = marsad.line(res['judgements'])
            return _json_passthrough(res)
        if action == 'judgements':
            return _json_passthrough(marsad.judgements())
        if action in ('state', ''):
            st = marsad.state()
            st['judgements'] = marsad.judgements()
            return _json_passthrough(st)
        return _json_passthrough({'ok': False,
                                  'messages': ['Unknown action for the market: %s' % action]})

    return {'ok': False, 'messages': ['Unknown request: %s' % path]}



# The HTTP server, its request handler and the browser launcher were removed when Rook became
# an installed window: the core speaks JSON over a pipe, nothing listens on a port, and no
# address is ever shown. The routes they served live on in dispatch() above, unchanged.
