# -*- coding: utf-8 -*-
"""A blank box on the readings screen is a missing number, not a zero.
The screen two away promises that nothing is filled with zero, and the stage must not flip
on a number he never typed."""
import json, os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-read-')
os.environ['ROOK_DATA'] = data
import rooklib  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

res = rooklib.dispatch('/api/reading', {'strangers': '', 'repeats': '', 'date': '2026-12-16'})
check(res.get('ok') is False, 'a reading with both boxes empty was accepted: %r' % (res.get('messages'),))
check(not rooklib.last_reading(), 'a reading with both boxes empty was written to the record')

# one box filled: the reading is kept, the stage is not decided, and the missing number is named
res1 = rooklib.dispatch('/api/reading', {'strangers': '3', 'repeats': '', 'date': '2026-12-16'})
check(res1.get('ok') is True, 'a reading with one box filled was refused: %r' % (res1.get('messages'),))
st = rooklib.state_model()
check(st.get('strangers') == 3, 'the filled box came back as %r' % (st.get('strangers'),))
check(st.get('repeats') is None, 'the empty box came back as %r instead of unknown' % (st.get('repeats'),))
a = rooklib.decide()
check(a.get('stage') != 'Launch', 'the stage was decided on a reading with a missing number')
check('repeat buyers' in str(a.get('why') or ''), 'the screen does not say which number is missing: %r' % (a.get('why'),))

# a real zero he types himself is still a zero
res2 = rooklib.dispatch('/api/reading', {'strangers': '0', 'repeats': '0', 'date': '2026-12-16'})
check(res2.get('ok') is True, 'a typed zero was refused: %r' % (res2,))
st2 = rooklib.state_model()
check(st2.get('strangers') == 0, 'a typed zero came back as %r' % (st2.get('strangers'),))
shutil.rmtree(data, ignore_errors=True)

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('blank is not zero, and a typed zero is a zero')
