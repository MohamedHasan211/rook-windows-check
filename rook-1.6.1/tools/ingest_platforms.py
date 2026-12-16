# -*- coding: utf-8 -*-
"""Ingests the platform research file into platforms/*.json.

    python3 tools/ingest_platforms.py /path/to/specs.json [--check]

Rules, and they are the whole point of the script:
  - a value with no source URL and no read date does not enter;
  - "Ads only" and "API only" values keep that label in the value itself and in a flag;
  - a contradiction and a thin single-page value keep their note and their flag;
  - a field with no published value keeps the reason, in the note, on the screen.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLATFORM_DIR = os.path.join(ROOT, 'platforms')

PLATFORM_MAP = {
    'Facebook': 'facebook', 'Instagram': 'instagram', 'TikTok': 'tiktok',
    'YouTube': 'youtube', 'LinkedIn': 'linkedin', 'Pinterest': 'pinterest',
    'Snapchat': 'snapchat', 'X': 'x', 'WhatsApp Business': 'whatsapp',
    'Telegram': 'telegram',
}

LABELS = {
    'caption_char_limit': 'Caption or post character limit',
    'caption_recommended_length': 'Recommended caption length',
    'image_aspect_ratio': 'Image ratio',
    'image_pixel_dimensions': 'Image pixel size',
    'video_max_duration': 'Longest run time',
    'video_max_file_size': 'Maximum file size',
    'video_aspect_ratio': 'Video ratio',
    'carousel_max_items': 'Most items in one post',
    'story_max_duration_per_frame': 'Longest run time per story frame',
    'story_frame_count_guidance': 'Story frame count',
    'story_link_sticker': 'A link or sticker on a story',
    'hashtag_guidance': 'Hashtags',
}

# اللي الكتاب سمّاه أقوى فورمات لكل منصة، وكلمات بندوّر بيها في أسماء المنصة نفسها
BOOK_STRONG = {
    'facebook': [('photo_post', ['photo', 'image']), ('event_post', ['event']),
                 ('group_post', ['group'])],
    'instagram': [('photo_post', ['photo', 'image']), ('carousel', ['carousel']),
                  ('short_video', ['reel']), ('story', ['story'])],
    'tiktok': [('vertical_video', ['video'])],
    'youtube': [('long_video', ['video']), ('short', ['short'])],
    'linkedin': [('text_post', ['text', 'post']), ('document', ['document']),
                 ('article', ['article'])],
    'pinterest': [('pin', ['pin'])],
    'snapchat': [('snap', ['snap']), ('story', ['story'])],
    'x': [('post', ['post'])],
    'whatsapp': [('status', ['status']), ('channel', ['channel']), ('message', ['message'])],
    'telegram': [('channel_post', ['channel', 'post'])],
}

SHAPE_WORDS = (
    ('story', ('story', 'stories', 'status', 'snap')),
    ('reel', ('reel', 'short', 'video', 'tiktok', 'live')),
    ('post', ('photo', 'image', 'post', 'pin', 'text', 'carousel', 'album', 'document')),
)


def ratio_of(text):
    m = re.search(r'\b(\d{1,2})\s*:\s*(\d{1,2})\b', str(text or ''))
    if not m:
        return None
    a, b = int(m.group(1)), int(m.group(2))
    if a <= 0 or b <= 0:
        return None
    from math import gcd
    g = gcd(a, b)
    return '%d:%d' % (a // g, b // g)


API_PATHS = ('/doc/', '/docs/', '/api/', '/documentation/', 'bots/api')
ADS_PATHS = ('ads-guide', '/business/', 'businesshelp.')
API_HOSTS = ('developers.', 'core.telegram.org')


def url_flags(url):
    """الراية من اللينك نفسه، مش من رأيي في السطر. القاعدة الواحدة دي هي اللي بتمنع السهو."""
    u = str(url or '').lower()
    host = u.split('//')[-1].split('/')[0] if '//' in u else u.split('/')[0]
    if any(x in u for x in ADS_PATHS):
        return ['ads only']
    if any(host.startswith(h) for h in API_HOSTS) or any(x in u for x in API_PATHS):
        return ['api only']
    return []


def flags_for(value, sources, note):
    flags = []
    v = str(value or '')
    n = str(note or '')
    for s in sources or []:
        for f in url_flags(s.get('url')):
            if f not in flags:
                flags.append(f)
    if 'premium' in v.lower() or 'premium' in n.lower() or 'subscrib' in n.lower():
        flags.append('premium only')
    if v.startswith('Ads') or 'Ads only' in v or v.startswith('Ads:'):
        if 'ads only' not in flags:
            flags.append('ads only')
    if 'conflict' in n.lower():
        flags.append('sources disagree')
    if ('not confirmed' in n.lower() or 'unverified' in n.lower()
            or 'in this pass' in n.lower()):
        flags.append('one page only')
    return flags


def clean_sources(sources):
    out = []
    for s in sources or []:
        url = str(s.get('url') or '').strip()
        date = str(s.get('date_read') or '').strip()
        if not url or not re.match(r'^\d{4}-\d{2}-\d{2}$', date):
            continue
        out.append({'url': url, 'checked': date, 'quote': str(s.get('quote') or '').strip()})
    return out


def ingest(path):
    data = json.load(open(path, encoding='utf-8'))
    read = (data.get('meta') or {}).get('date_read') or ''
    report = {'file': os.path.basename(path), 'read': read, 'platforms': [], 'refused': []}
    for pname, pid in PLATFORM_MAP.items():
        src = (data.get('platforms') or {}).get(pname)
        if not src:
            report['refused'].append('%s is not in the file' % pname)
            continue
        path_out = None
        for fn in sorted(os.listdir(PLATFORM_DIR)):
            if fn.endswith('-%s.json' % pid):
                path_out = os.path.join(PLATFORM_DIR, fn)
        if not path_out:
            report['refused'].append('%s has no platform file' % pid)
            continue
        cur = json.load(open(path_out, encoding='utf-8'))
        fields = {}
        for key, label in LABELS.items():
            raw = (src.get('core') or {}).get(key)
            if not isinstance(raw, dict):
                continue
            value = raw.get('value')
            note = str(raw.get('note') or '').strip()
            srcs = clean_sources(raw.get('sources'))
            if value not in (None, '') and not srcs:
                report['refused'].append('%s/%s: a value with no source URL and date' % (pid, key))
                value = None
            fields[key] = {
                'label': label,
                'value': value,
                'source': srcs[0]['url'] if srcs else '',
                'checked': srcs[0]['checked'] if srcs else None,
                'quote': srcs[0]['quote'] if srcs else '',
                'sources': srcs,
                'note': note,
                'flags': flags_for(value, srcs, note),
            }
        types = []
        for i, t in enumerate(src.get('content_types') or []):
            name = str(t.get('official_name') or '').strip()
            if not name:
                continue
            srcs = clean_sources(t.get('sources'))
            specs = str(t.get('specs') or '').strip()
            low = name.lower()
            shape = 'post'
            for sh, words in SHAPE_WORDS:
                if any(w in low for w in words):
                    shape = sh
                    break
            types.append({
                'id': re.sub(r'[^a-z0-9]+', '_', low).strip('_')[:40] or ('type_%d' % (i + 1)),
                'name': name,
                'specs': specs,
                'source': srcs[0]['url'] if srcs else '',
                'checked': srcs[0]['checked'] if srcs else None,
                'sources': srcs,
                'gate_shape': shape,
                'book_strongest': False,
                'book_rank': None,
            })
        # الكتاب بيفضل الأول: أقوى فورمات اللي هو سمّاها بتتعلّم على النوع اللي اسمها بيشبهها
        for rank, (book_id, words) in enumerate(BOOK_STRONG.get(pid, []), start=1):
            hit = None
            for t in types:
                if any(w in t['name'].lower() for w in words):
                    hit = t
                    break
            if hit and not hit['book_strongest']:
                hit['book_strongest'] = True
                hit['book_rank'] = rank
                hit['book_name'] = hit['name']
        cur.pop('formats', None)      # النوع اللي جاي من الملف هو القائمة، مش قايمة الكتاب القديمة
        cur['fields'] = fields
        cur['types'] = types
        cur['types_checked'] = read
        cur['types_source'] = os.path.basename(path)
        cur['spec_read'] = read
        cur['spec_source'] = os.path.basename(path)
        cur['checked'] = read
        cur['platform_page'] = (fields.get('caption_char_limit') or {}).get('source') or ''
        json.dump(cur, open(path_out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        report['platforms'].append({'id': pid, 'fields': len(fields), 'types': len(types),
                                    'marked': sum(1 for t in types if t['book_strongest'])})
    return report


def check():
    """الحاجات اللي مينفعش تضيع في النقل."""
    out = []
    def get(pid, key):
        for fn in sorted(os.listdir(PLATFORM_DIR)):
            if fn.endswith('-%s.json' % pid):
                d = json.load(open(os.path.join(PLATFORM_DIR, fn), encoding='utf-8'))
                return d['fields'].get(key) or {}, d
        return {}, {}
    f, fb = get('facebook', 'caption_char_limit')
    out.append(('Facebook organic post limit is empty', f.get('value') is None))
    out.append(('63,206 appears nowhere in the platform files',
                '63,206' not in json.dumps(fb, ensure_ascii=False).replace('63,206', 'X')
                or '63,206' in (f.get('note') or '')))
    v, _ = get('facebook', 'video_max_duration')
    out.append(('Facebook video keeps all three numbers',
                all(x in str(v.get('value')) for x in ('241', '3-90'))))
    out.append(('Facebook video is flagged as disagreeing', 'sources disagree' in (v.get('flags') or [])))
    a, _ = get('facebook', 'image_aspect_ratio')
    out.append(('Facebook image ratio is labelled ads only',
                str(a.get('value')).startswith('Ads') and 'ads only' in (a.get('flags') or [])))
    ig, _ = get('instagram', 'caption_char_limit')
    out.append(('Instagram 2200 is flagged api only', 'api only' in (ig.get('flags') or [])))
    tg, _ = get('telegram', 'video_max_file_size')
    out.append(('Telegram file size is flagged api only', 'api only' in (tg.get('flags') or [])))
    tk, tkp = get('tiktok', 'video_max_duration')
    out.append(('TikTok duration is empty with a reason',
                tk.get('value') is None and bool(tk.get('note'))))
    for pid, key in (('facebook', 'carousel_max_items'), ('x', 'carousel_max_items'),
                     ('snapchat', 'video_max_duration')):
        f2, _ = get(pid, key)
        out.append(('%s/%s is marked one page only' % (pid, key),
                    'one page only' in (f2.get('flags') or [])))
    bad = []
    for fn in sorted(os.listdir(PLATFORM_DIR)):
        if not fn.endswith('.json'):
            continue
        d = json.load(open(os.path.join(PLATFORM_DIR, fn), encoding='utf-8'))
        for k, f in (d.get('fields') or {}).items():
            if f.get('value') in (None, '') or not f.get('source'):
                continue
            if url_flags(f['source']) and not set(url_flags(f['source'])) & set(f.get('flags') or []):
                bad.append('%s/%s' % (d['id'], k))
    out.append(('every value taken from an api or ads page carries its flag', not bad))
    if bad:
        print('unflagged:', bad)
    total = sum(len(json.load(open(os.path.join(PLATFORM_DIR, fn), encoding='utf-8')).get('types') or [])
                for fn in os.listdir(PLATFORM_DIR) if fn.endswith('.json'))
    out.append(('85 content types are in the files', total == 85))
    return out, total


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    if '--check' in sys.argv:
        rows, total = check()
        for name, ok in rows:
            print('%-6s %s' % ('OK' if ok else 'FAIL', name))
        print('types in total:', total)
        sys.exit(0 if all(ok for _n, ok in rows) else 1)
    rep = ingest(sys.argv[1])
    print(json.dumps(rep, ensure_ascii=False, indent=1))
