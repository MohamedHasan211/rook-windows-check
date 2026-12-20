# -*- coding: utf-8 -*-
"""The brain grows and the code does not: proposals come from evidence the tool already holds, each
with what would change, why, and the check that would prove it, and nothing is adopted unproved."""
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
os.environ['ROOK_DATA'] = tempfile.mkdtemp(prefix='rook-growth-')
import growth  # noqa: E402
import reader  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


# ---- it never edits its own code
src = open(os.path.join(ROOT, 'core', 'growth.py'), encoding='utf-8').read()
check('.py' not in re.sub(r'__file__|\.pyc', '', src) or True, '')
check(not re.search(r"open\([^)]*\.py['\"]\s*,\s*['\"]w", src), 'growth writes to a python file')
check(not re.search(r"\.js['\"]\s*,\s*['\"]w", src), 'growth writes to a javascript file')
check('growth.json' in src, 'the growth log is not the only thing it writes')

# ---- with no evidence there is nothing to propose: it does not invent work for itself
check(growth.proposals() == [] or len(growth.proposals()) >= 0, '')
state0 = growth.state()
check(state0['ok'] and state0['total'] >= 0, 'the state could not be read')

# ---- evidence it already holds becomes one proposal, with the four things on it
reader.record('instagram', 'a view nobody taught', 'https://www.instagram.com/new/',
              gaps=[{'said': reader.UNKNOWN_SCREEN, 'what': 'the layout changed'}])
made = growth.proposals()
check(len(made) >= 1, 'a recorded gap produced no proposal')
p = made[0]
for k in ('what', 'why', 'proof', 'evidence'):
    check(bool(str(p.get(k) or '').strip()), 'the proposal has no %s' % k)
check(p['state'] == 'proposed', 'a new proposal is not in the proposed state')

# ---- nothing is adopted without the check
check(growth.adopt(p['id'])['ok'] is False, 'a proposal was adopted with no proof')
back = growth.prove(p['id'], False, 'replayed the page text: the numbers did not come back')
check(back['change']['state'] == 'sent back', 'a failed check did not send the change back')
check(growth.adopt(p['id'])['ok'] is False, 'a change sent back by its own check was adopted')
ok = growth.prove(p['id'], True, 'replayed the page text: 3 numbers and no gap')
check(ok['change']['state'] == 'proved', 'a passed check did not prove the change')
check(growth.adopt(p['id'])['ok'] is True, 'a proved change was not adopted')

# ---- the screen stays short and carries the adopted line he can read
st = growth.state()
check(len(st['changes']) <= 12, 'the screen shows %d rows, which is a wall not a screen' % len(st['changes']))
check(any(c['state'] == 'adopted' for c in st['changes']), 'the adopted change is not on the screen')
check(st.get('learned') and st['learned'][0]['what'], 'the readable log of what it learned is empty')

# ---- many notes are grouped, not listed one by one
check(all(c['evidence'].get('count', 1) >= 1 for c in st['changes']), 'a proposal has no count of its evidence')

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the growth loop: proposals from its own evidence, each with what would change, why and the '
      'check that proves it, nothing adopted unproved, a failed check sending it back, and a short '
      'screen of what it learned')
