# -*- coding: utf-8 -*-
"""The aim is a list he picks from and searches, not a sentence he has to invent.

He said he does not know where he writes the aim or how he picks one, and asked for a dropdown of every
possible aim with a search in it, long enough that he would not run out. This holds the list where it
can be held without a window: where every aim comes from, the search, an aim he adds being kept, and
the aim he picks reaching the piece and the prompt exactly as before.
"""
import json, os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-aims-')
os.environ['ROOK_DATA'] = data
import aims  # noqa: E402
import rooklib  # noqa: E402
import start_flow  # noqa: E402
import layer_prompts  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

PILLARS = json.load(open(os.path.join(ROOT, 'seed', 'pillars.json'), encoding='utf-8'))['pillars']
REND = json.load(open(os.path.join(ROOT, 'seed', 'renderings.json'), encoding='utf-8'))
PLATS = rooklib.PLATFORMS

# ---- every aim comes from somewhere: the goal words the brief already acts on, and nothing invented
check(tuple(aims.SEED) == tuple(rooklib.GOALS),
      'the list and the goal words the brief uses have drifted apart: %r vs %r'
      % (aims.SEED, rooklib.GOALS))
st = aims.state()
check(st['count'] == len(aims.SEED), 'the list does not start as the goal words alone: %d' % st['count'])
for a in st['aims']:
    check(a['source'].strip(), 'an aim came with no source: %r' % (a,))
check(all(a['source'] == aims.SEED_SOURCE for a in st['aims']),
      'a seed aim does not say where it came from')

# ---- the search: words in any order, ignoring case, and an empty search is the whole list
check(len(aims.search('')) == st['count'], 'an empty search does not return the whole list')
check([a['aim'] for a in aims.search('REPLY')] == ['reply'], 'the search is not case-blind')
check([a['aim'] for a in aims.search('known be')] == ['be known'],
      'the search does not match the words in any order')
check(aims.search('nothing like this is in the list') == [], 'the search returned an aim it should not')

# ---- an aim he adds is kept for next time, and the same aim twice is one aim
first = aims.add('get a message from a past client')
check(first.get('kept') is True, 'an aim he added was not kept: %r' % (first.get('why'),))
check(aims.state()['count'] == st['count'] + 1, 'the added aim is not in the list')
again = aims.add('  Get   a message from A past client ')
check(again.get('kept') is False and aims.state()['count'] == st['count'] + 1,
      'the same aim twice became two rows')
check(aims.find('get a message from a past client'), 'the added aim cannot be found again')
check(aims.add('')['ok'] is False, 'an aim with no words was kept')
check(aims.add('x' * (aims.MAX_LEN + 1))['ok'] is False, 'an aim longer than the list allows was kept')
# the list survives being read again from the disk, which is what "next time" means
check(any(a['aim'] == 'get a message from a past client' for a in aims.all_aims()),
      'the added aim did not survive a fresh read of the list')

# ---- the question carries the list, so the screen paints it without another call
step = [s for s in start_flow.steps(PLATS, PILLARS, REND) if s['id'] == 'aim'][0]
check(step.get('picker', {}).get('search') is True and step['picker'].get('add') is True,
      'the aim question is not a picker he can search and add to')
check(len(step.get('aims') or []) >= len(aims.SEED), 'the aim question carries no list')

# ---- the aim he picks is what the piece records, and the same aim on the same subject finds it again
base = {'platform': 'facebook', 'type': 'Facebook photo post', 'topic': PILLARS[0]['topics'][0]['id']}
one = start_flow.begin(dict(base, aim='save'), PLATS, PILLARS, REND)
check(one.get('ok') is True and one['piece']['subject'] == 'save',
      'the aim he picked is not what the piece records: %r' % (one.get('why'),))
two = start_flow.begin(dict(base, aim='save'), PLATS, PILLARS, REND)
check(two['piece']['pid'] == one['piece']['pid'], 'the same aim opened a different piece')
three = start_flow.begin(dict(base, aim='be known'), PLATS, PILLARS, REND)
check(three['piece']['pid'] != one['piece']['pid'], 'a different aim opened the same piece')
check(three['piece']['subject'] == 'be known', 'the second aim was not recorded as chosen')

# ---- a second aim on the same subject is a second post, and it does not write over the first one
import piece_state  # noqa: E402
kept = piece_state.load(one['piece']['pid'])
kept['answers'] = {'FP02': 'the answer he gave on the first aim'}
piece_state.save(kept)
start_flow.begin(dict(base, aim='reply'), PLATS, PILLARS, REND)
back = piece_state.load(one['piece']['pid'])
check(back and back['answers'].get('FP02') == 'the answer he gave on the first aim',
      'a second aim on the same subject wrote over the first piece\u2019s answers')
check(back and back.get('aim') == 'save', 'the piece does not record the aim he picked')

# ---- and it reaches the prompt exactly as it did before: the composed prompt names the aim he chose
got = layer_prompts.prompts_for('Facebook photo post', piece=one['piece'])
check(got.get('prompts'), 'no prompt was composed for the piece: %r' % (got.get('why'),))
check('save' in got['prompts'][0], 'the composed prompt does not carry the aim he picked')

# ---- the routes the screen uses answer with the same list
r = rooklib.dispatch('/api/start', {'action': 'aims'})
check(r.get('ok') is True and r['count'] == aims.state()['count'],
      'the aims route does not answer with the list')
r2 = rooklib.dispatch('/api/start', {'action': 'add-aim', 'aim': 'say one clear thing'})
check(r2.get('ok') is True and r2.get('kept') is True, 'the add-aim route did not keep the aim')
check(any(a['aim'] == 'say one clear thing' for a in r2['aims']), 'the add-aim route did not return it')

if fails:
    print('\n'.join(fails[:20]))
    print('%d of the aims checks failed' % len(fails))
    sys.exit(1)
print('the aim is a list he picks from and searches: %d aim%s, the search matches words in any order, '
      'an aim he adds is kept, and the one he picks reaches the piece and the prompt'
      % (aims.state()['count'], '' if aims.state()['count'] == 1 else 's'))
