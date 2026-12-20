# -*- coding: utf-8 -*-
"""The startup check must look for every file the interface loads. It listed the five original fonts
and not the accent face, so a build that lost Amiri would have started clean: the check meant to
catch a missing file would not have noticed the one that carries the accent."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


main_js = open(os.path.join(ROOT, 'main.js'), encoding='utf-8').read()
m = re.search(r'const UI_FILES = \[([\s\S]*?)\];', main_js)
check(bool(m), 'main.js has no UI_FILES list, so nothing checks the interface files at start')
listed = re.findall(r"'([^']+)'", m.group(1)) if m else []

css = open(os.path.join(ROOT, 'ui', 'app.css'), encoding='utf-8').read()
loaded = sorted(set(re.findall(r'url\([\'"]?([^\'")]+)[\'"]?\)', css)))
fonts = [u for u in loaded if re.search(r'\.(woff2?|ttf|otf)$', u, re.I)]
check(bool(fonts), 'app.css loads no font, so this check proves nothing')

for f in fonts:
    check(f in listed, 'the interface loads %s and the startup check does not look for it' % f)
check('fonts/amiri-400-arabic.ttf' in listed,
      'the accent face is loaded by the stylesheet and not checked at start')
for f in listed:
    check(os.path.exists(os.path.join(ROOT, 'ui', f)),
          'the startup check looks for %s, which is not in the tree' % f)

# the accent the kit names is the file that ships, and its licence ships beside it
import json  # noqa: E402
brand = json.load(open(os.path.join(ROOT, 'seed', 'brand.json'), encoding='utf-8'))
accent = (brand.get('type') or {}).get('accent') or {}
face = str(accent.get('file') or '')
# the kit names the file from the app root ('ui/fonts/...'); UI_FILES is written from ui/
face_in_ui = face[len('ui/'):] if face.startswith('ui/') else face
check(face_in_ui in listed, 'the kit names %r as the accent face and the startup check does not look for it' % face)
check(os.path.exists(os.path.join(ROOT, face)), 'the accent face the kit names is not in the tree: %r' % face)
check(os.path.exists(os.path.join(ROOT, 'ui', 'fonts', 'OFL-Amiri.txt')),
      'the accent face ships without its licence')

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the interface files: every font the stylesheet loads is checked at start, including the accent '
      'face the kit names, with its licence beside it')
