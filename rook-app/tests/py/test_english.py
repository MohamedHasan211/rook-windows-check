# -*- coding: utf-8 -*-
"""English only, his first point, held by a test rather than by care.

The chrome holds no Arabic at all. Every Arabic string anywhere else is in the inventory with a
label: content the piece needs, or chrome that should not be there. A file that holds Arabic and is
not in the inventory fails, and so does a file labelled chrome."""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AR = re.compile('[\u0600-\u06ff]')
INV = os.path.join(ROOT, 'tools', 'english-inventory.json')
SKIP = {'node_modules', 'build', '.git', '__pycache__'}

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

inv = json.load(open(INV, encoding='utf-8'))
chrome = inv['chrome_files']
labels = inv['files']

# ---- the chrome is English, with no exception
for rel in chrome:
    path = os.path.join(ROOT, rel.replace('/', os.sep))
    if not os.path.isfile(path):
        check(False, 'the inventory lists a chrome file that is not there: %s' % rel)
        continue
    for i, line in enumerate(open(path, encoding='utf-8').read().split('\n'), 1):
        if AR.search(line):
            check(False, 'Arabic in the chrome: %s line %d: %s' % (rel, i, line.strip()[:90]))

# ---- every other file with Arabic is labelled, and none of them is chrome
found = {}
for root, dirs, files in os.walk(ROOT):
    dirs[:] = [d for d in dirs if d not in SKIP]
    for f in files:
        path = os.path.join(root, f)
        # the inventory's keys are written with forward slashes, and Windows answers with backslashes:
        # without this every labelled file looked unlabelled there and every entry looked stale
        rel = os.path.relpath(path, ROOT).replace(os.sep, '/')
        if rel in chrome or rel == 'tools/english-inventory.json':
            continue
        try:
            if os.path.getsize(path) > 3_000_000:
                continue
            text = open(path, encoding='utf-8').read()
        except Exception:  # noqa: BLE001
            continue
        n = len(AR.findall(text))
        if n:
            found[rel] = n
for rel, n in found.items():
    if rel not in labels:
        check(False, '%s holds %d Arabic characters and is not labelled. Label it content or chrome '
                     'in tools/english-inventory.json.' % (rel, n))
for rel, meta in labels.items():
    label = str(meta.get('label') or '')
    if label not in ('content', 'chrome'):
        check(False, '%s is labelled %r, which is neither content nor chrome' % (rel, label))
    if label == 'chrome':
        check(False, '%s is labelled chrome, and chrome holds no Arabic: fix the file, not the label' % rel)
    if not str(meta.get('why') or '').strip():
        check(False, '%s is labelled without a reason' % rel)
# a file that no longer holds Arabic does not belong in the inventory
for rel in labels:
    if rel not in found:
        check(False, '%s is in the inventory and holds no Arabic any more: take it out' % rel)

# ---- the file that renders text to the screen, checked per string and not per file
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import arabic_strings  # noqa: E402
sl = inv.get('string_labels') or {}
if sl:
    listed = sl['strings']
    unlisted = sorted({t.strip()[:60] for t in arabic_strings.literals(os.path.join(ROOT, sl['file']))
                       if t.strip()[:60] not in listed})
    for t in unlisted[:10]:
        check(False, 'a new Arabic string in %s is not labelled: %r. Label it content or chrome in '
                     'tools/english-inventory.json under string_labels.' % (sl['file'], t))
    for k, meta in listed.items():
        label = str(meta.get('label') or '')
        if label not in ('content', 'chrome'):
            check(False, 'the string %r is labelled %r' % (k, label))
        if label == 'chrome':
            check(False, 'the string %r is chrome in the file that renders, so it must not be there' % k)

# ---- the file that is labelled content and still puts words on the screen
# rooklib is content: his words and the book's words live there. But the messages the screens print
# are built in the same file, and they are chrome. Nothing proved that until now, because the file
# was labelled content and skipped whole. This reads it as a syntax tree and checks only the strings
# under the keys the screens print.
import screen_strings  # noqa: E402
rook = os.path.join(ROOT, 'core', 'rooklib.py')
screen = screen_strings.screen_strings(rook)
check(len(screen) > 100, 'the screen-string reader found only %d strings in rooklib, so it is not '
      'reading the file' % len(screen))
bad = screen_strings.arabic_screen_strings(rook)
for b in bad[:10]:
    check(False, 'a message the screen prints is in Arabic: line %d under %r: %r'
          % (b['line'], b['key'], b['text'][:60]))
check(not bad, 'rooklib prints %d Arabic strings on the screen' % len(bad))
# and the reader would catch one: a synthetic file with an Arabic message must be flagged
import tempfile
sample = tempfile.NamedTemporaryFile('w', suffix='.py', delete=False, encoding='utf-8')
sample.write("x = {'message': 'A reading needs the piece.', 'why': '\u0627\u0644\u0631\u0642\u0645'}\n")
sample.close()
try:
    caught = screen_strings.arabic_screen_strings(sample.name)
    check(len(caught) == 1, 'the reader did not catch an Arabic message in a synthetic file')
finally:
    os.unlink(sample.name)

if fails:
    print('\n'.join(fails[:20]))
    sys.exit(1)
print('the chrome is English, and every Arabic string elsewhere is labelled: %d files, none chrome'
      % len(labels))
