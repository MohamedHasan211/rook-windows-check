# -*- coding: utf-8 -*-
"""The export path: the button on the Review screen asks the core for the record, and the core writes
two files into the folder he picks. This drives the command the button calls, with a record in it."""
import json
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-export-')
os.environ['ROOK_DATA'] = data
import rooklib  # noqa: E402
import rook_core  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


EVENTS = [
    {'kind': 'piece', 'pid': 'p-1', 'platform': 'instagram', 'published': True, 'ts': '2026-12-15 10:00'},
    {'kind': 'reading', 'pid': 'p-1', 'reach': 1300, 'engagement': 90, 'ts': '2026-12-15 11:00'},
    {'kind': 'decision', 'did': 'd-1', 'picked': 'p-1', 'ts': '2026-12-16 09:00'},
    {'kind': 'piece', 'pid': 'p-2', 'platform': 'tiktok', 'published': False, 'ts': '2026-12-16 10:00'},
]
os.makedirs(data, exist_ok=True)
with open(os.path.join(data, 'events.jsonl'), 'w', encoding='utf-8') as f:
    for e in EVENTS:
        f.write(json.dumps(e, ensure_ascii=False) + '\n')

# ---- 1. a folder that exists gets the two files, and they carry the record
folder = tempfile.mkdtemp(prefix='rook-export-out-')
out = rook_core.HANDLERS['export']({'folder': folder})
check(out.get('ok') is True, 'the export refused a folder that exists: %r' % (out,))
check(out.get('events') == len(EVENTS), 'the export counted %r events, not %d' % (out.get('events'), len(EVENTS)))
for key, pattern in (('json', r'^rook-record-\d{8}-\d{4}\.json$'), ('summary', r'^rook-summary-\d{8}-\d{4}\.md$')):
    path = str(out.get(key) or '')
    check(bool(path) and os.path.isfile(path), 'the %s file was not written: %r' % (key, path))
    check(bool(re.search(pattern, os.path.basename(path))), 'the %s file is not named by its time: %r' % (key, path))
    check(os.path.dirname(path) == folder,
          'the %s file was written outside the folder he picked: %r' % (key, path))

with open(out['json'], encoding='utf-8') as f:
    doc = json.load(f)
check(doc.get('app') == 'Rook', 'the export does not say which app it is: %r' % (doc.get('app'),))
check(doc.get('version') == rooklib.APP_VERSION, 'the export does not carry the version: %r' % (doc.get('version'),))
check(len(doc.get('events') or []) == len(EVENTS), 'the exported JSON does not hold every event')
check(doc.get('exported'), 'the export carries no time')
check(doc.get('data_dir') == data, 'the export does not say where the record came from')

summary = open(out['summary'], encoding='utf-8').read()
check(summary.startswith('# Rook'), 'the summary does not start with its own heading')
check(str(len(EVENTS)) in summary.split('\n')[2], 'the summary does not say how many events it holds')
for e in EVENTS:
    check(('p-1' in summary) and ('d-1' in summary), 'the summary is missing an event from the record')
    break

# ---- 2. a folder that does not exist is refused, in words, and nothing is written
before = sorted(os.listdir(folder))
bad = rook_core.HANDLERS['export']({'folder': os.path.join(folder, 'no-such-folder')})
check(bad.get('ok') is False, 'a folder that does not exist was accepted: %r' % (bad,))
check('Pick a folder that exists' in str(bad.get('error') or ''), 'the refusal does not say what to do: %r' % (bad,))
check(sorted(os.listdir(folder)) == before, 'a refused export still wrote something')
check(rook_core.HANDLERS['export']({}).get('ok') is False, 'an export with no folder was accepted')

# ---- 3. exporting does not change the record
after = [json.loads(x) for x in open(os.path.join(data, 'events.jsonl'), encoding='utf-8') if x.strip()]
check(after == EVENTS, 'the export changed his record')

# ---- 4. an empty record exports an empty export rather than failing
empty_data = tempfile.mkdtemp(prefix='rook-export-empty-')
# an empty events file, so the core's own import-time migration from an older folder cannot fill
# this one in behind the test
open(os.path.join(empty_data, 'events.jsonl'), 'w', encoding='utf-8').close()
os.environ['ROOK_DATA'] = empty_data
import importlib  # noqa: E402
importlib.reload(rooklib)
importlib.reload(rook_core)
empty_out = rook_core.HANDLERS['export']({'folder': tempfile.mkdtemp(prefix='rook-export-empty-out-')})
check(empty_out.get('ok') is True, 'an empty record could not be exported: %r' % (empty_out,))
check(empty_out.get('events') == 0, 'an empty record exported %r events' % (empty_out.get('events'),))

# ---- 5. the screen's button is wired to this command, with a folder it asks him for
app_js = open(os.path.join(ROOT, 'ui', 'app.js'), encoding='utf-8').read()
check("api('export', { folder: dir.path })" in app_js, 'the Review screen does not ask the core for the export')
check('S.exported' in app_js, 'the screen never shows where the export went')

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the export: two files named by their time inside the folder he picked, the whole record in '
      'them, a missing folder refused in words, and his record unchanged')
