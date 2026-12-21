# -*- coding: utf-8 -*-
"""The design as a typed object: a canvas, and layers that are things, not sentences.

The spec's complaint is exact: "make it red" in a prompt is not a red picture. So a design here is a
manifest with a canvas and an ordered list of layers, each one a type (text, image, shape, logo), its
content or its asset id, its box, and its style. It can be validated without drawing it, and it can be
drawn by code that has no opinion: the same manifest gives the same file every time.

What it refuses:
  * a colour or a font the brand kit does not have, named;
  * an image layer whose asset is not in the library: a missing asset is reported, not drawn as a gap;
  * text that does not fit its box at its own size, measured, not hoped;
  * a canvas whose ratio is not the format's.
"""
import hashlib
import json
import os
import re
import time

import assets as assets_store

SCHEMA_VERSION = '1.0'
TYPES = ('text', 'image', 'shape', 'logo')


def _now():
    return time.strftime('%Y-%m-%dT%H:%M:%S')


def _esc(s):
    return (str(s or '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))


def manifest(text, brand=None, width=1080, height=1350, background='#FFFFFF', layers=None,
             format_id=''):
    """A design for a piece of text: the words as one layer, and whatever else the caller adds."""
    brand = brand or {}
    kit = _kit(brand)
    ink = (kit['colours'] or ['#111111'])[0]
    font = (kit['fonts'] or ['sans-serif'])[0]
    out = {
        'schema_version': SCHEMA_VERSION,
        'design_id': 'dsg-' + hashlib.sha256(('%s|%d|%d|%s' % (text, width, height, format_id)).encode('utf-8')).hexdigest()[:10],
        'format_id': str(format_id or ''),
        'canvas': {'width': int(width), 'height': int(height), 'unit': 'px',
                   'background_color': str(background or '#FFFFFF')},
        'layers': list(layers or []),
        'created': _now(),
    }
    if text and not out['layers']:
        out['layers'].append({
            'layer_id': 'lyr-text-1', 'type': 'text', 'order': 1, 'z': 1,
            'content': str(text), 'asset_id': None,
            'box': {'x': int(width * 0.08), 'y': int(height * 0.12),
                    'w': int(width * 0.84), 'h': int(height * 0.62)},
            'style': {'font_family': font, 'font_size': max(28, int(width / 22)),
                      'font_weight': '600', 'color': ink, 'line_height': 1.6, 'align': 'right',
                      'direction': 'rtl'},
        })
    return out


def _kit(brand):
    cols, fonts = [], []
    b = brand or {}
    for k in ('inks', 'colours', 'colors', 'palette'):
        for item in (b.get(k) or []):
            if isinstance(item, dict) and (item.get('hex') or item.get('value')):
                cols.append(str(item.get('hex') or item.get('value')).upper())
            elif isinstance(item, str) and item.startswith('#'):
                cols.append(item.upper())
    for k in ('fonts', 'typefaces', 'families'):
        for item in (b.get(k) or []):
            if isinstance(item, dict) and (item.get('family') or item.get('name')):
                fonts.append(str(item.get('family') or item.get('name')))
            elif isinstance(item, str):
                fonts.append(item)
    typ = b.get('typography') or {}
    if isinstance(typ, dict):
        for v in typ.values():
            if isinstance(v, dict) and v.get('family'):
                fonts.append(str(v['family']))
    return {'colours': sorted(set(cols)), 'fonts': sorted(set(fonts))}


def _lines_for(text, box, style):
    """How many lines the words take at this size in this box: a measured estimate, not a guess at the
    look. Arabic and Latin are measured by their characters, which is enough to catch an overflow."""
    per_line = max(1, int(box['w'] / max(1.0, float(style['font_size']) * 0.55)))
    total = 0
    for para in str(text or '').split('\n'):
        total += max(1, -(-len(para) // per_line))
    return total, per_line


def validate(doc, brand=None, format_spec=None):
    """Every rule the manifest can be held to without drawing it. A missing asset is named here."""
    doc = doc or {}
    problems, missing_assets = [], []
    canvas = doc.get('canvas') or {}
    if not canvas.get('width') or not canvas.get('height'):
        problems.append('the canvas has no size')
    kit = _kit(brand)
    ratio = ((format_spec or {}).get('constraints') or {}).get('aspect_ratio')
    if ratio and canvas.get('width') and canvas.get('height'):
        want = [float(x) for x in str(ratio).split(':')]
        got = float(canvas['width']) / float(canvas['height'])
        if want and abs(got - (want[0] / want[1])) > 0.02:
            problems.append('the canvas is %.2f:1 and the format is %s' % (got, ratio))
    layers = doc.get('layers') or []
    if not layers:
        problems.append('the design has no layers')
    seen_ids = set()
    for L in layers:
        lid = str(L.get('layer_id') or '')
        if not lid or lid in seen_ids:
            problems.append('a layer has no id, or two layers share one (%r)' % lid)
        seen_ids.add(lid)
        if str(L.get('type') or '') not in TYPES:
            problems.append('layer %r is %r, which is not a layer type' % (lid, L.get('type')))
        box = L.get('box') or {}
        for k in ('x', 'y', 'w', 'h'):
            if box.get(k) is None:
                problems.append('layer %r has no %s' % (lid, k))
        if box.get('x') is not None and canvas.get('width') and \
                (box['x'] < 0 or box['x'] + (box.get('w') or 0) > canvas['width']):
            problems.append('layer %r sits outside the canvas across' % lid)
        if box.get('y') is not None and canvas.get('height') and \
                (box['y'] < 0 or box['y'] + (box.get('h') or 0) > canvas['height']):
            problems.append('layer %r sits outside the canvas down' % lid)
        style = L.get('style') or {}
        colour = style.get('color')
        if colour and kit['colours'] and str(colour).upper() not in kit['colours']:
            problems.append('layer %r uses %s, which is not in the kit palette' % (lid, colour))
        fam = style.get('font_family')
        if fam and kit['fonts'] and fam not in kit['fonts']:
            problems.append('layer %r uses the font %r, which the kit does not have' % (lid, fam))
        if L.get('type') == 'text':
            n, per = _lines_for(L.get('content'), box, {'font_size': style.get('font_size') or 16})
            need = n * float(style.get('font_size') or 16) * float(style.get('line_height') or 1.4)
            if need > float(box.get('h') or 0):
                problems.append('layer %r needs %.0fpx and has %spx' % (lid, need, box.get('h')))
        if L.get('type') in ('image', 'logo'):
            aid = L.get('asset_id')
            if not aid:
                missing_assets.append({'layer_id': lid, 'why': 'the layer names no asset'})
            elif not assets_store.has_file(aid):
                missing_assets.append({'layer_id': lid, 'asset_id': aid,
                                       'why': 'the asset is not in the library'})
    return {'ok': not problems and not missing_assets, 'problems': problems,
            'missing_assets': missing_assets,
            'why': '' if (not problems and not missing_assets)
                   else (missing_assets[0]['why'] if missing_assets else problems[0]),
            'incomplete': bool(missing_assets)}


def svg(doc):
    """The design as an SVG: text as text, shapes as shapes, an image as its file when it exists."""
    canvas = doc.get('canvas') or {'width': 1080, 'height': 1350}
    w, h = int(canvas.get('width') or 1080), int(canvas.get('height') or 1350)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
           % (w, h, w, h),
           '<rect width="%d" height="%d" fill="%s"/>' % (w, h, _esc(canvas.get('background_color') or '#FFFFFF'))]
    for L in sorted(doc.get('layers') or [], key=lambda x: (x.get('z') or 0, x.get('order') or 0)):
        box, style = L.get('box') or {}, L.get('style') or {}
        if L.get('type') in ('image', 'logo'):
            got = assets_store.get(L.get('asset_id') or '')
            if got.get('ok'):
                out.append('<image href="%s" x="%s" y="%s" width="%s" height="%s"/>'
                           % (_esc(got['asset'].get('path')), box.get('x'), box.get('y'),
                              box.get('w'), box.get('h')))
            else:
                # a missing asset is drawn as a marked placeholder, so the file never lies about itself
                out.append('<rect x="%s" y="%s" width="%s" height="%s" fill="none" stroke="#CC0000" '
                           'stroke-dasharray="8 6"/>' % (box.get('x'), box.get('y'), box.get('w'), box.get('h')))
                out.append('<text x="%s" y="%s" font-size="18" fill="#CC0000">missing asset: %s</text>'
                           % (int(box.get('x') or 0) + 8, int(box.get('y') or 0) + 24,
                              _esc(L.get('asset_id') or L.get('layer_id'))))
            continue
        if L.get('type') == 'shape':
            out.append('<rect x="%s" y="%s" width="%s" height="%s" fill="%s"/>'
                       % (box.get('x'), box.get('y'), box.get('w'), box.get('h'),
                          _esc(style.get('fill') or style.get('color') or '#000000')))
            continue
        size = float(style.get('font_size') or 32)
        lh = float(style.get('line_height') or 1.4)
        per = max(1, int((box.get('w') or 400) / max(1.0, size * 0.55)))
        lines = []
        for para in str(L.get('content') or '').split('\n'):
            while para:
                lines.append(para[:per])
                para = para[per:]
        anchor = {'right': 'end', 'center': 'middle'}.get(str(style.get('align') or 'right'), 'start')
        x = int(box.get('x') or 0) + (int(box.get('w') or 0) if anchor == 'end' else 0)
        out.append('<g font-family="%s" font-size="%d" font-weight="%s" fill="%s" '
                   'direction="%s" text-anchor="%s">'
                   % (_esc(style.get('font_family') or 'sans-serif'), int(size),
                      _esc(style.get('font_weight') or '400'), _esc(style.get('color') or '#111111'),
                      _esc(style.get('direction') or 'rtl'), anchor))
        for i, line in enumerate(lines):
            y = int(box.get('y') or 0) + int(size) + int(i * size * lh)
            out.append('<text x="%d" y="%d">%s</text>' % (x, y, _esc(line)))
        out.append('</g>')
    out.append('</svg>')
    return '\n'.join(out)


def render(doc, out_path, brand=None, format_spec=None):
    """Validate, then write the file. An incomplete design still writes, and says what is missing."""
    got = validate(doc, brand, format_spec)
    body = svg(doc)
    os.makedirs(os.path.dirname(str(out_path)) or '.', exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(body)
    return {'ok': True, 'path': out_path, 'bytes': len(body.encode('utf-8')),
            'sha256': hashlib.sha256(body.encode('utf-8')).hexdigest(),
            'validation': got, 'complete': got['ok']}


def save(doc, path):
    os.makedirs(os.path.dirname(str(path)) or '.', exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    return {'ok': True, 'path': path}
