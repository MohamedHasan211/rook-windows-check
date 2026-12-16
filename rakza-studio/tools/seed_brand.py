#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يستورد البراند من مصدره إلى seed/brand.json — قراية، مش كتابة.

    python3 tools/seed_brand.py                       # من brand-src/ جوّه مجلد التطبيق
    python3 tools/seed_brand.py /path/to/brand.json /path/to/GOVERNANCE.md

القواعد والمارك والبالِت والتاجلاين بتتقرا من الملفين وتتكتب هنا زي ما هي.
مفيش جملة بتتكتب بإيد في الملف الناتج، فمفيش حاجة تقدر تختلف مع المصدر.

الملف الناتج فيه بصمة (sha256) وأرقام إصدار المصدر، فالتطبيق بيقدر يقول
لو brand.json اتحرك وهو لسه شايل نسخة قديمة.
"""
import hashlib
import json
import os
import re
import sys
import tempfile
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
DEFAULT_JSON = os.path.join(APP, 'brand-src', 'brand.json')
DEFAULT_GOV = os.path.join(APP, 'brand-src', 'GOVERNANCE.md')
OUT = os.path.join(APP, 'seed', 'brand.json')


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()[:16]


def clean(s):
    return re.sub(r'[_*`]', '', (s or '')).strip()


def parse_rules(md):
    """جدولين في GOVERNANCE.md: المقفولة (L) والموجّهة (G)، وفقرة الحرة (F)."""
    locked, guided, free = [], [], []
    for ln in md.splitlines():
        s = ln.strip()
        m = re.match(r'^\|\s*(L\d+)\s*\|\s*(.+?)\s*\|\s*$', s)
        if m:
            locked.append({'id': m.group(1), 'text': clean(m.group(2))})
            continue
        m = re.match(r'^\|\s*(G\d+)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*$', s)
        if m:
            guided.append({'id': m.group(1), 'text': clean(m.group(2)),
                           'range': clean(m.group(3))})
    # «### حرة» — الفقرة اللي فيها F1 … F4 في سطر واحد
    block = ''
    for ln in md.splitlines():
        if ln.strip().startswith('F1') or re.match(r'^F\d+\s', ln.strip()):
            block = ln.strip()
            break
    for part in re.split(r'\s*(?=F\d+\s)', block):
        m = re.match(r'^(F\d+)\s+(.+)$', part.strip())
        if m:
            free.append({'id': m.group(1), 'text': clean(m.group(2)).rstrip('.')})
    return locked, guided, free


def dedupe(items):
    out = []
    for x in items:
        if x not in out:
            out.append(x)
    return out


def quoted(s):
    """الاقتباسات «...» اللي جوّه نص المصدر، زي كلمات الجمهور الممنوعة."""
    return [q.strip() for q in re.findall(r'«([^»]+)»', s or '') if q.strip()]


def resolve(path):
    """يقبل مجلد الباكدج أو الـ zip، ويرجّع brand.json و GOVERNANCE.md جوّاه."""
    if os.path.isdir(path):
        bj = os.path.join(path, 'brand.json')
        gv = os.path.join(path, 'governance', 'GOVERNANCE.md')
        if os.path.isfile(bj) and os.path.isfile(gv):
            return bj, gv
        raise SystemExit('No brand.json and governance/GOVERNANCE.md in %s' % path)
    if path.lower().endswith('.zip'):
        tmp = tempfile.mkdtemp(prefix='rakza-brand-')
        with zipfile.ZipFile(path) as z:
            z.extractall(tmp)
        for root, _, files in os.walk(tmp):
            bj = os.path.join(root, 'brand.json')
            gv = os.path.join(root, 'governance', 'GOVERNANCE.md')
            if os.path.isfile(bj) and os.path.isfile(gv):
                return bj, gv
        raise SystemExit('No brand.json and governance/GOVERNANCE.md in %s' % path)
    raise SystemExit('%s is not a folder or a zip.' % path)


def main():
    if len(sys.argv) > 1 and not sys.argv[1].endswith('.json'):
        bj, gp = resolve(sys.argv[1])
    else:
        bj = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_JSON
        gp = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_GOV
    with open(bj, encoding='utf-8') as f:
        b = json.load(f)
    with open(gp, encoding='utf-8') as f:
        md = f.read()

    locked, guided, free = parse_rules(md)
    if not locked or not guided or not free:
        raise SystemExit('GOVERNANCE.md: read %d locked, %d guided, %d free. Expected all three.'
                         % (len(locked), len(guided), len(free)))

    pal = [{'id': c['id'], 'hex': c['hex'], 'role': c.get('role', ''),
            'usage': c.get('usage', ''), 'text_on_it': c.get('text_on_it', '')}
           for c in b.get('colors') or []]
    hexes = {c['hex'].upper() for c in pal}
    if len(hexes) != len(pal):
        raise SystemExit('brand.json: two palette colours share a hex.')

    aud = b.get('audience') or {}
    voice = b.get('voice') or {}
    out = {
        'source': {
            'brand_json': os.path.relpath(bj, APP) if bj.startswith(APP) else bj,
            'governance': os.path.relpath(gp, APP) if gp.startswith(APP) else gp,
            'version': str(b.get('version') or ''),
            'updated': str(b.get('updated') or ''),
            'sha_brand': sha(bj),
            'sha_governance': sha(gp),
            'seeded_at': time.strftime('%Y-%m-%d %H:%M'),
            'note': ('Imported by tools/seed_brand.py. Nothing in this file is written by hand; '
                     'if it disagrees with brand.json or GOVERNANCE.md, they win.'),
        },
        'identity': b.get('identity') or {},
        'tagline': b.get('tagline') or {},
        'promise': b.get('promise') or {},
        'proof': b.get('proof') or {},
        'audience': {'definition': aud.get('definition', ''),
                     'excluded_terms': dedupe(quoted(aud.get('excluded', '')) +
                                              quoted(aud.get('note_for_tools', ''))),
                     'excluded': aud.get('excluded', ''),
                     'note_for_tools': aud.get('note_for_tools', '')},
        'mark': b.get('mark') or {},
        'palette': pal,
        'color_rules': b.get('color_rules') or {},
        'type': b.get('type') or {},
        'layout': b.get('layout') or {},
        'voice': voice,
        'banned': b.get('banned') or {},
        'templates': b.get('templates') or [],
        'platforms': b.get('platforms') or {},
        'copy_assets': {'contact': (b.get('copy_assets') or {}).get('contact'),
                        'hashtags': (b.get('copy_assets') or {}).get('hashtags') or [],
                        'cta': (b.get('copy_assets') or {}).get('cta') or {}},
        'locked': locked,
        'guided': guided,
        'free': free,
        'counts': {'locked': len(locked), 'guided': len(guided), 'free': len(free),
                   'palette': len(pal)},
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    tmp = OUT + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    os.replace(tmp, OUT)
    print('seed/brand.json ← brand.json %s + GOVERNANCE.md' % out['source']['version'])
    print('%d locked · %d guided · %d free · %d colours · %d banned words'
          % (len(locked), len(guided), len(free), len(pal),
             len((b.get('banned') or {}).get('words') or [])))


if __name__ == '__main__':
    main()
