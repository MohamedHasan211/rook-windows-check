# -*- coding: utf-8 -*-
"""The brand mark is a file now: sallam, the direction he chose, in four files, read from the paths
brand.json names. The tool reports what the files hold, draws nothing, substitutes nothing, and
says so when a path is wrong."""
import json, os, re, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-mark-')
os.environ['ROOK_DATA'] = data
import rooklib  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

b = json.load(open(os.path.join(ROOT, 'seed', 'brand.json'), encoding='utf-8'))
m = b.get('mark') or {}
files = m.get('files') or {}

# ---- the four files brand.json names, and the paths are real
for key in ('mark', 'mono', 'lockup_rtl', 'lockup_ltr'):
    rel = files.get(key) or ''
    check(bool(rel), 'brand.json names no %s file' % key)
    check(bool(rel) and os.path.isfile(os.path.join(ROOT, rel)),
          'the %s file brand.json names is not in the tree: %r' % (key, rel))
check(m.get('asset') in [files.get('mark')],
      'mark.asset is not the mark file: %r vs %r' % (m.get('asset'), files.get('mark')))

# ---- the files carry the geometry brand.json carries, and the direction is the one he chose
want = str(m.get('path') or '').strip()
check('sallam' in (m.get('direction') or '').lower(), 'brand.json does not name the direction he chose')
for key in ('mark', 'mono', 'lockup_rtl', 'lockup_ltr'):
    rel = files.get(key) or ''
    if not rel or not os.path.isfile(os.path.join(ROOT, rel)):
        continue
    svg = open(os.path.join(ROOT, rel), encoding='utf-8').read()
    got = re.search(r'<path[^>]*\sd="([^"]+)"', svg)
    check(bool(got) and got.group(1).strip() == want,
          'the %s file draws different geometry from brand.json' % key)
    check('<image' not in svg, 'the %s file carries a bitmap, not vectors' % key)

# ---- the tool reports what it found, and finds nothing missing
mk = rooklib.mark_files()
check(mk['ok'] is True, 'the mark is reported missing: %r' % (mk.get('missing'),))
check(mk['missing'] == [], 'a missing mark file: %r' % (mk.get('missing'),))
check(mk['differ'] == [], 'a mark file whose geometry is not the one in brand.json: %r' % (mk.get('differ'),))
check(len(mk['files']) == 4, 'the mark report does not carry four files: %r' % (len(mk['files']),))
by = {f['key']: f for f in mk['files']}
for key in ('mark', 'mono'):
    check(by[key]['same_geometry'] is True, 'the %s file was not matched to brand.json' % key)
check(bool(mk.get('min_px')) and bool(mk.get('clear_space')),
      'the smallest size and the clear space are not carried with the mark')

# ---- a colour the kit does not name is said, not rounded to the nearest palette entry
check('#D85D00' in (mk.get('colors_in_colour_files') or []),
      'the mark file carries the orange the kit names, and the report does not show it')
# the coloured files take the kit's own char and cream: the kit was reviewed, the mark was not
check('#24211D' in (mk.get('colors_in_colour_files') or []),
      'the coloured mark does not carry the kit\'s char #24211D')
check('#F2E6CF' in (mk.get('colors_in_colour_files') or []),
      'the coloured mark does not carry the kit\'s cream #F2E6CF')
check(mk.get('colors_not_in_palette') == [],
      'a colour in the coloured mark is outside the kit: %r' % (mk.get('colors_not_in_palette'),))
for off in mk.get('colors_not_in_palette') or []:
    check(off not in (mk.get('palette') or []), 'a palette colour was reported as off-palette: %r' % (off,))
check('#000000' not in (mk.get('colors_not_in_palette') or []),
      'the mono file\'s own black was reported as a palette question')

# ---- a path that does not exist is a named gap, not a silent pass
tmp = tempfile.mkdtemp(prefix='rook-mark2-')
bad = json.loads(json.dumps(b))
bad['mark']['files']['mark'] = 'brand-src/mark/not-here.svg'
bad_path = os.path.join(tmp, 'brand.json')
json.dump(bad, open(bad_path, 'w', encoding='utf-8'), ensure_ascii=False)
keep = rooklib.BRAND_PATH
rooklib.BRAND_PATH = bad_path
try:
    mk2 = rooklib.mark_files()
finally:
    rooklib.BRAND_PATH = keep
check(mk2['ok'] is False, 'a mark path that does not exist was reported as fine')
check('mark' in mk2['missing'], 'the missing file is not named: %r' % (mk2.get('missing'),))
check('not-here.svg' in (mk2.get('why') or ''),
      'the gap does not name the path it could not find: %r' % (mk2.get('why'),))
check('not in the app folder' in (by2_why := (mk2['files'][0].get('why') or '')),
      'the file row does not say the file is not there: %r' % (by2_why,))

# ---- the state the screens read carries the mark
st = rooklib.build_state('t', 1234)
check(bool((st.get('brand') or {}).get('mark')), 'the state the screens read carries no mark')

shutil.rmtree(data, ignore_errors=True)
shutil.rmtree(tmp, ignore_errors=True)
if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the mark is wired as a file, read from brand.json, and a wrong path is a named gap')
