# -*- coding: utf-8 -*-
"""The design is an object, and a missing asset is named rather than drawn as a gap.

Held here:
  * a manifest is a canvas and ordered layers, each with a type, a box and a style;
  * a colour or a font the kit does not have is refused by name;
  * text that needs more room than its box has is refused, measured;
  * an image layer whose asset is not in the library is a missing asset, and the render marks it;
  * the same manifest gives the same file, and the file contains the words as text;
  * the asset library is by bytes: the same picture twice is one asset, and its size is read from the
    file when the file says it.
"""
import os
import struct
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['ROOK_DATA'] = tempfile.mkdtemp(prefix='rook-design-')
sys.path.insert(0, os.path.join(ROOT, 'core'))
import assets  # noqa: E402
import design_spec as D  # noqa: E402
import formats  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


BRAND = {'inks': ['#111111', '#F5F5F5'], 'fonts': ['Cairo']}
FMT = formats.get('instagram_carousel')['format']
TEXT = 'الناس بتوقف عن الكتابة\nلأن مفيش حد بيقرا أول صفحة'

doc = D.manifest(TEXT, BRAND, 1080, 1350, '#F5F5F5', format_id='instagram_carousel')
check(doc['schema_version'] == '1.0', 'the manifest has no schema version')
check(doc['canvas']['width'] == 1080 and doc['canvas']['background_color'] == '#F5F5F5',
      'the canvas is not what was asked for: %r' % (doc['canvas'],))
check(doc['layers'] and doc['layers'][0]['type'] == 'text', 'the words are not a text layer')
check(doc['layers'][0]['content'] == TEXT, 'the layer lost the words')
check(doc['layers'][0]['style']['font_family'] == 'Cairo', 'the layer does not use the kit font')
check(D.validate(doc, BRAND, FMT)['ok'], 'a design that follows the kit was refused: %r'
      % D.validate(doc, BRAND, FMT)['problems'])

# ---- a colour and a font the kit does not have are refused, by name
bad = D.manifest(TEXT, BRAND, 1080, 1350, '#F5F5F5', format_id='instagram_carousel')
bad['layers'][0]['style']['color'] = '#FF00FF'
v = D.validate(bad, BRAND, FMT)
check(v['ok'] is False and any('palette' in p for p in v['problems']),
      'a colour outside the palette was accepted: %r' % v['problems'])
bad2 = D.manifest(TEXT, BRAND, 1080, 1350, '#F5F5F5', format_id='instagram_carousel')
bad2['layers'][0]['style']['font_family'] = 'Comic Sans'
v2 = D.validate(bad2, BRAND, FMT)
check(v2['ok'] is False and any('font' in p for p in v2['problems']),
      'a font the kit does not have was accepted: %r' % v2['problems'])

# ---- text that does not fit its box is refused, measured
tight = D.manifest(TEXT, BRAND, 1080, 1350, '#F5F5F5', format_id='instagram_carousel')
tight['layers'][0]['box']['h'] = 40
v3 = D.validate(tight, BRAND, FMT)
check(v3['ok'] is False and any('needs' in p for p in v3['problems']),
      'text that cannot fit its box was accepted: %r' % v3['problems'])

# ---- a layer outside the canvas, and a canvas that is not the format's ratio
out = D.manifest(TEXT, BRAND, 1080, 1350, '#F5F5F5', format_id='instagram_carousel')
out['layers'][0]['box']['x'] = 1000
check(any('outside' in p for p in D.validate(out, BRAND, FMT)['problems']),
      'a layer outside the canvas was accepted')
square = D.manifest(TEXT, BRAND, 1080, 1080, '#F5F5F5', format_id='instagram_carousel')
check(any('ratio' in p or 'format is' in p for p in D.validate(square, BRAND, FMT)['problems']),
      'a square canvas passed a 4:5 format')

# ---- an image layer with no asset in the library is a missing asset, and the render marks it
png = os.path.join(tempfile.mkdtemp(), 'logo.png')
with open(png, 'wb') as f:
    # a real PNG header: the signature, the IHDR chunk, then the width and height at byte 16
    f.write(b'\x89PNG\r\n\x1a\n' + b'\x00\x00\x00\x0dIHDR' + struct.pack('>II', 240, 120)
            + b'\x08\x06\x00\x00\x00')
added = assets.add(png, rights='his own logo', uses=['cover'], alt='the logo', tags=['brand'])
check(added['ok'], 'a real PNG was refused by the library: %r' % (added.get('why'),))
check(added['asset']['width'] == 240 and added['asset']['height'] == 120,
      'the library did not read the size from the file: %r' % added['asset'])
check(assets.add(png)['already'] is True, 'the same file twice made two assets')

withimg = D.manifest(TEXT, BRAND, 1080, 1350, '#F5F5F5', format_id='instagram_carousel')
withimg['layers'].append({'layer_id': 'lyr-img-1', 'type': 'image', 'order': 2, 'z': 2,
                          'asset_id': added['asset']['asset_id'],
                          'box': {'x': 100, 'y': 900, 'w': 240, 'h': 120}, 'style': {}})
okv = D.validate(withimg, BRAND, FMT)
check(okv['ok'], 'a design with an asset that exists was refused: %r' % okv['problems'])

missing = D.manifest(TEXT, BRAND, 1080, 1350, '#F5F5F5', format_id='instagram_carousel')
missing['layers'].append({'layer_id': 'lyr-img-2', 'type': 'image', 'order': 2, 'z': 2,
                          'asset_id': 'ast-nothing', 'box': {'x': 100, 'y': 900, 'w': 240, 'h': 120},
                          'style': {}})
mv = D.validate(missing, BRAND, FMT)
check(mv['ok'] is False and mv['missing_assets'] and mv['missing_assets'][0]['asset_id'] == 'ast-nothing',
      'a missing asset was not named: %r' % (mv,))

# ---- the render writes the file, twice the same, with the words in it as text
one = D.render(withimg, os.path.join(tempfile.mkdtemp(), 'a.svg'), BRAND, FMT)
two = D.render(withimg, os.path.join(tempfile.mkdtemp(), 'b.svg'), BRAND, FMT)
check(one['ok'] and one['sha256'] == two['sha256'], 'the same manifest gave two different files')
body = open(one['path'], encoding='utf-8').read()
check('الناس بتوقف عن الكتابة' in body, 'the words are not in the rendered file as text')
check('<image' in body, 'the asset was not placed in the rendered file')
incomplete = D.render(missing, os.path.join(tempfile.mkdtemp(), 'c.svg'), BRAND, FMT)
check(incomplete['complete'] is False, 'an incomplete design was reported as complete')
check('missing asset' in open(incomplete['path'], encoding='utf-8').read(),
      'the file does not mark the missing asset')

print('\n'.join(fails) if fails else
      'a design is a canvas and typed layers, a colour or font outside the kit is refused by name, '
      'text that cannot fit is measured and refused, a missing asset is named and marked in the file, '
      'the same manifest gives the same file with the words in it as text, and the asset library is by '
      'bytes with the size read from the file')
sys.exit(1 if fails else 0)
