# -*- coding: utf-8 -*-
"""One brand in one folder, and every prompt reads it from there.

The brand is the first rule of the tool: every line it prints follows it. That only holds if the brand
is one thing he can point at. A kit is a folder with a `brand.json` in it, and optionally the mark and
the fonts beside it. Loading a second brand, or moving to a second laptop, is then one step: point the
tool at the folder, and everything that follows the brand follows the new one.

Nothing here writes a brand or edits one. It reads a folder, says what it found and what is missing,
and hands back the brand record the rest of the tool already knows how to read.
"""
import json
import os

MANIFEST = 'brand.json'
OPTIONAL = ('mark', 'fonts', 'brand-src')


def load(folder):
    """Read a kit folder. A folder with no brand.json is refused with the reason, not half-loaded."""
    folder = str(folder or '').strip()
    if not folder:
        return {'ok': False, 'why': 'No folder was given, so no brand was loaded.'}
    if not os.path.isdir(folder):
        return {'ok': False, 'why': 'That is not a folder: %s' % folder}
    path = os.path.join(folder, MANIFEST)
    if not os.path.isfile(path):
        return {'ok': False, 'why': 'The folder has no %s in it, so there is no brand to load.' % MANIFEST}
    try:
        with open(path, encoding='utf-8') as f:
            brand = json.load(f)
    except ValueError as e:
        return {'ok': False, 'why': '%s is not readable as a brand: %s' % (MANIFEST, e)}
    if not isinstance(brand, dict) or not brand:
        return {'ok': False, 'why': '%s is empty, so there is no brand in it.' % MANIFEST}
    ident = brand.get('identity') or {}
    # the English name first: he asked for no Arabic word in the tool, and a kit's name is a word
    name = str(ident.get('name_latin') or brand.get('name') or ident.get('name_ar') or '').strip()
    if not name:
        return {'ok': False, 'why': 'The brand in %s has no name in it.' % path}
    files = {'manifest': path}
    for extra in OPTIONAL:
        p = os.path.join(folder, extra)
        if os.path.exists(p):
            files[extra] = p
    tag = str((brand.get('tagline') or {}).get('text') or '').strip()
    return {'ok': True, 'folder': folder, 'brand': brand, 'name': name,
            'tagline': tag if tag.isascii() else '',
            'tagline_arabic': bool(tag) and not tag.isascii(),
            'files': files,
            'missing': [x for x in OPTIONAL if x not in files]}


def summary(kit):
    """What the screen says about a loaded kit: what it found, and what it did not."""
    if not kit or not kit.get('ok'):
        return ['No brand is loaded: %s' % ((kit or {}).get('why') or 'nothing was read.')]
    out = ['Brand: %s' % kit['name']]
    if kit.get('tagline'):
        out.append('Its line: %s' % kit['tagline'])
    elif kit.get('tagline_arabic'):
        out.append('Its line is in Arabic only, so the tool does not print it.')
    out.append('Folder: %s' % kit['folder'])
    if kit.get('missing'):
        out.append('Not in the folder: %s. The tool works without them and says so where it needs '
                   'them.' % ', '.join(kit['missing']))
    return out
