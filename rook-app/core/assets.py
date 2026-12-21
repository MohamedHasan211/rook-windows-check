# -*- coding: utf-8 -*-
"""The asset library: logos, photos, icons and fonts, with their rights and their hash.

The rule the spec makes explicit and this file enforces: the tool must not invent that an asset exists.
An image layer points at an asset id, and an asset id that is not in the library is a missing asset,
named, not a picture that quietly comes out blank.

What a row carries: the id (from the bytes, so the same picture is the same asset), the file name and
type, the size in pixels when it can be read, the rights note and the uses it is allowed for, the alt
description a screen reader needs, and the tags that find it again.
"""
import hashlib
import json
import os
import re
import struct
import time

DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), 'Rook')
DIR = os.path.join(DATA_DIR, 'assets')
STORE = os.path.join(DIR, 'assets.jsonl')

IMAGE_MIME = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
              '.svg': 'image/svg+xml', '.webp': 'image/webp', '.gif': 'image/gif',
              '.woff': 'font/woff', '.woff2': 'font/woff2', '.ttf': 'font/ttf', '.otf': 'font/otf'}


def _now():
    return time.strftime('%Y-%m-%dT%H:%M:%S')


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
    os.makedirs(DIR, exist_ok=True)
    with open(STORE, 'a', encoding='utf-8') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')
    return row


def _png_size(data):
    if data[:8] != b'\x89PNG\r\n\x1a\n' or len(data) < 24:
        return None
    w, h = struct.unpack('>II', data[16:24])
    return {'width': int(w), 'height': int(h)}


def _svg_size(data):
    head = data[:2000].decode('utf-8', 'replace')
    w = re.search(r'width="([0-9.]+)', head)
    h = re.search(r'height="([0-9.]+)', head)
    if w and h:
        return {'width': int(float(w.group(1))), 'height': int(float(h.group(1)))}
    vb = re.search(r'viewBox="[0-9.\-]+\s+[0-9.\-]+\s+([0-9.]+)\s+([0-9.]+)"', head)
    if vb:
        return {'width': int(float(vb.group(1))), 'height': int(float(vb.group(2)))}
    return None


def dimensions(data, name=''):
    """The size in pixels, when the file says it. A size that cannot be read is not guessed."""
    ext = os.path.splitext(str(name))[1].lower()
    if ext == '.png':
        return _png_size(data)
    if ext == '.svg':
        return _svg_size(data)
    return None


def add(path, rights='', uses=None, alt='', tags=None, kind=''):
    """One file into the library, by its bytes. The same bytes are the same asset, whatever the name."""
    try:
        with open(path, 'rb') as f:
            data = f.read()
    except OSError as e:
        return {'ok': False, 'why': 'the file could not be read: %s' % e}
    if not data:
        return {'ok': False, 'why': 'the file is empty'}
    sha = hashlib.sha256(data).hexdigest()
    for row in _read():
        if row.get('sha256') == sha:
            return {'ok': True, 'already': True, 'asset': row,
                    'why': 'this file is already in the library, unchanged'}
    name = os.path.basename(str(path))
    ext = os.path.splitext(name)[1].lower()
    mime = IMAGE_MIME.get(ext) or 'application/octet-stream'
    size = dimensions(data, name)
    row = {'asset_id': 'ast-' + sha[:12], 'sha256': sha, 'filename': name, 'mime': mime,
           'kind': kind or ('font' if mime.startswith('font/') else 'image'),
           'bytes': len(data), 'width': (size or {}).get('width'),
           'height': (size or {}).get('height'),
           'rights': str(rights or 'user-provided'), 'uses': list(uses or []),
           'alt': str(alt or ''), 'tags': list(tags or []), 'added': _now(),
           'path': os.path.join(DIR, name)}
    try:
        os.makedirs(DIR, exist_ok=True)
        with open(row['path'], 'wb') as f:
            f.write(data)
    except OSError as e:
        return {'ok': False, 'why': 'the file could not be kept: %s' % e}
    _append(row)
    return {'ok': True, 'already': False, 'asset': row}


def get(asset_id):
    for row in _read():
        if row.get('asset_id') == asset_id:
            return {'ok': True, 'asset': row}
    return {'ok': False, 'why': 'no asset %r in the library' % asset_id}


def listing(kind=None, tag=None):
    rows = _read()
    if kind:
        rows = [r for r in rows if r.get('kind') == kind]
    if tag:
        rows = [r for r in rows if tag in (r.get('tags') or [])]
    return rows


def has_file(asset_id):
    got = get(asset_id)
    return bool(got.get('ok') and os.path.isfile(got['asset'].get('path') or ''))
