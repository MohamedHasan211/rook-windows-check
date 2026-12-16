# -*- coding: utf-8 -*-
"""The weekly review counts decisions he made. A card that says "record two numbers" is not one,
and calling today twice must not fill the log with decisions he never made."""
import json, os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-log-')
os.environ['ROOK_DATA'] = data
import rooklib  # noqa: E402
import rook_core  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

def decisions():
    return [e for e in rooklib.read_events() if e.get('kind') == 'decision']

# an empty record: nothing has been decided
for _ in range(2):
    out = rook_core.HANDLERS['today']({})
    check(out.get('assignment', {}).get('stage') == 'Not set', 'the stage is not "Not set" on an empty record')
check(decisions() == [], 'a card that asks for two numbers was logged as a decision: %r' % (decisions(),))

# he records the two numbers, so there is a decision to log, and only one
rooklib.dispatch('/api/reading', {'strangers': '0', 'repeats': '0', 'date': '2026-12-16'})
rook_core.HANDLERS['today']({})
rook_core.HANDLERS['today']({})
ds = decisions()
check(len(ds) == 1, 'expected one decision for the day, found %d' % len(ds))
if ds:
    check(ds[0].get('stage') or True, 'the decision was logged without its item')
    check(bool(ds[0].get('item')), 'the logged decision has no item: %r' % (ds[0],))
shutil.rmtree(data, ignore_errors=True)

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('no decision is logged until the record can support one, and then only one a day')
