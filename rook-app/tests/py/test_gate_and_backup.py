# -*- coding: utf-8 -*-
"""Two things the screens promise: a complete report page passes L9, and the second backup
is not written inside the folder the update replaces."""
import json, os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-gate-')
os.environ['ROOK_DATA'] = data
import rooklib  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

# --- 9: the screen sends the report number as "no"
res = rooklib.dispatch('/api/piece', {
    'pillar': '٠١', 'topic': 't1', 'shape': 'report', 'words': 'كلام عادي', 'colors': [],
    'published': True,
    'report': {'client': 'a client', 'goal': 'the goal', 'scores': '4 of 5',
               'no': 'R-14', 'date': '2026-12-16'}})
txt = json.dumps(res, ensure_ascii=False)
check(res.get('ok') is True, 'the piece route did not answer ok: ' + txt[:400])
chk = res.get('check') or {}
check(isinstance(chk.get('breaks'), list), 'the check did not come back with a break list: ' + txt[:400])
check(chk.get('breaks') == [], 'a complete report page broke a rule: ' + txt[:400])
# what the check could not read is a list, and every entry says where its input comes from. A complete
# report page can now have nothing unread at all - the picture rules do not apply to a piece with no
# picture, and the report rule is checked - so the list is allowed to be empty; what is not allowed is
# an unread rule that does not say where it comes from.
check(isinstance(chk.get('unchecked'), list), 'the check did not come back with an unread list: ' + txt[:400])
for u in chk.get('unchecked') or []:
    check(bool(u.get('where')), 'an unread rule does not say where its input comes from: %r' % (u,))
check(isinstance(chk.get('na'), list), 'the check did not come back with a not-applicable list')
check(chk.get('brand_version'), 'the check came back with no brand version: ' + txt[:200])

# --- 11: a reading with no platform given is filed under the piece's own platform
rooklib.log_event(kind='piece', pid='p1', platform='instagram', published=True, ts='2026-12-10 10:00')
rooklib.dispatch('/api/piece-reading', {'pid': 'p1', 'platform': '',
                                        'reach': '1500', 'source': 'https://www.instagram.com/p/p1/',
                                        'date': '2026-12-16'})
rows = [r for r in rooklib.piece_readings() if r['pid'] == 'p1']
check(len(rows) == 1, 'the reading was not written: %r' % (rows,))
if rows:
    check(rows[0]['platform'] == 'instagram',
          'the reading was filed under %r instead of the piece platform' % (rows[0]['platform'],))

# --- 10: the second backup lives outside the app folder
second = rooklib.second_backup_dir()
app_dir = os.path.abspath(rooklib.APP_DIR)
check(os.path.abspath(second) != app_dir and not os.path.abspath(second).startswith(app_dir + os.sep),
      'the second backup folder is inside the app folder: ' + second)

# a real backup lands in both places and the second one is outside the app
rooklib.log_event(kind='objection', text='the price')
b = rooklib.backup_now(force=True)
check(b.get('ok') is True, 'the backup did not run: %r' % (b,))
check(bool(b.get('path')), 'the first backup path came back empty: %r' % (b,))
check(bool(b.get('second')), 'the second backup path came back empty: %r' % (b,))
for key in ('path', 'second'):
    p = b.get(key) or ''
    check(bool(p), 'the %s backup path is empty' % key)
    if p:
        check(os.path.isfile(p), 'the %s backup file is not on disk: %s' % (key, p))
        check(not os.path.abspath(p).startswith(app_dir + os.sep),
              'the backup was written inside the app folder: ' + p)
check(os.path.abspath(b.get('path') or '') != os.path.abspath(b.get('second') or ''),
      'both backups were written to the same folder: %r' % (b,))
shutil.rmtree(data, ignore_errors=True)

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('a complete report page passes L9, and no backup lands in the app folder')
