#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يحوّل ملف الأعمدة (markdown) لملف بيانات seed/pillars.json.

    python3 tools/seed_from_md.py /path/to/rakza-content-pillars.md seed/pillars.json

الملف الناتج هو اللي التطبيق بيقراه. الأعمدة والمواضيع بيانات، مش كود.
"""
import json
import re
import sys

AR_DIGITS = '٠١٢٣٤٥٦٧٨٩'


def clean(s):
    s = s.strip()
    s = re.sub(r'[_*`]', '', s)
    return s.strip()


def parse(md):
    lines = md.splitlines()
    out = {'pillars': [], 'off_topics': [], 'reader': {}}

    # كارت القارئ: أول قسم قبل «## ٢»
    reader = {}
    for ln in lines:
        m = re.match(r'\*\*(.+?):\*\*\s*(.*)', ln.strip())
        if m and not out['pillars']:
            reader[clean(m.group(1))] = clean(m.group(2))
    out['reader'] = reader

    cur = None
    for ln in lines:
        s = ln.strip()
        m = re.match(r'^###\s+([٠-٩\d]{1,2})\s+(.+)$', s)
        if m:
            cur = {'id': m.group(1), 'title': clean(m.group(2)),
                   'promise': '', 'stage': '', 'next': '', 'topics': []}
            out['pillars'].append(cur)
            continue
        if cur is None:
            continue
        m = re.match(r'\*\*(الوعد|المرحلة|بيربط على اللي بعده):\*\*\s*(.*)', s)
        if m:
            key = {'الوعد': 'promise', 'المرحلة': 'stage', 'بيربط على اللي بعده': 'next'}[m.group(1)]
            cur[key] = clean(m.group(2))
            continue
        m = re.match(r'^-\s+\*\*(.+?):\*\*\s*(.*)$', s)
        if m:
            title = clean(m.group(1))
            body = m.group(2)
            qs = re.findall(r'«(.+?)»', body)
            desc = re.sub(r'_?\(«.*?»(\s*·\s*«.*?»)*\)_?', '', body).strip()
            cur['topics'].append({'title': title, 'desc': clean(desc), 'questions': qs})

    # جدول المواضيع برّه — جوّه قسم ٤ بس
    section = None
    for ln in lines:
        s = ln.strip()
        if s.startswith('## '):
            section = s
            continue
        if section is None or not section.startswith('## ٤'):
            continue
        if not s.startswith('|') or set(s) <= set('|-: '):
            continue
        cells = [c.strip() for c in s.strip('|').split('|')]
        if len(cells) >= 2 and cells[0] and not cells[0].startswith('نتايج'):
            out['off_topics'].append({'what': clean(cells[0]), 'why': clean(cells[1])})
    return out


def main():
    src, dst = sys.argv[1], sys.argv[2]
    data = parse(open(src, encoding='utf-8').read())
    data['source'] = src.rsplit('/', 1)[-1]
    for p in data['pillars']:
        for i, t in enumerate(p['topics'], 1):
            t['id'] = '%s-%d' % (p['id'], i)
    json.dump(data, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('pillars: %d · topics: %d · off-topics: %d' % (
        len(data['pillars']), sum(len(p['topics']) for p in data['pillars']), len(data['off_topics'])))


if __name__ == '__main__':
    main()
