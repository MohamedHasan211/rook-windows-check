# -*- coding: utf-8 -*-
"""The whole paste at once: which layer each part belongs to, which one fails first, and why.

He runs the prompts elsewhere and pastes everything back in one box. This holds the four answers it
has to give: the layer that fails first with the rule and the line, a clean paste, a paste with layers
missing, and a paste it cannot place - which it says rather than guessing.
"""
import json, os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-paste-')
os.environ['ROOK_DATA'] = data
import paste_check  # noqa: E402
import layers  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

TYPE = 'Facebook photo post'
TABLE = layers.table_for(TYPE)
IDS = [L['id'] for L in TABLE['layers']]
KIT = json.load(open(os.path.join(ROOT, 'brand-src', 'brand.json'), encoding='utf-8'))
BANNED = (KIT.get('banned') or {}).get('words')[1]

def full(**override):
    parts = []
    for i in IDS:
        parts.append('%s: the answer for %s' % (i, i))
    for k, v in override.items():
        parts[IDS.index(k)] = '%s: %s' % (k, v)
    return '\n\n'.join(parts)

# ---- a marked paste: the failing layer is named, with the rule and the line that broke it
r = paste_check.check(full(FP06='%s training' % BANNED), TYPE, 'facebook', KIT)
check(r['ok'] is True, 'the check refused a real type: %r' % (r.get('why'),))
check(r['how'] == 'markers', 'the ids in the paste were not used to place the parts: %r' % (r['how'],))
check(r['first'] and r['first']['id'] == 'FP06',
      'the first failing layer is %r, not FP06' % ((r['first'] or {}).get('id'),))
check(r['first'] and 'never uses' in (r['first']['rule'] or ''),
      'the failure does not name the rule it broke: %r' % ((r['first'] or {}).get('rule'),))
check(r['first'] and BANNED in (r['first']['line'] or ''),
      'the failure does not quote the line that broke it: %r' % ((r['first'] or {}).get('line'),))
check(r['clean'] is False, 'a paste with a broken layer was called clean')

# ---- a clean paste: every layer has a part and nothing breaks
c = paste_check.check(full(), TYPE, 'facebook', KIT)
check(c['clean'] is True and c['first'] is None, 'a clean paste was not clean: %r' % (c['first'],))
check(c['placed'] == c['of'], 'a clean paste did not place every layer')

# ---- a paste with layers missing: they are named, and it is not clean
short = '\n\n'.join('%s: ok' % i for i in IDS[:5])
m = paste_check.check(short, TYPE, 'facebook', KIT)
check(m['how'] == 'none' or m['placed'] < m['of'], 'a paste with five parts placed them all')
check(m['clean'] is False, 'a paste missing nineteen layers was called clean')
if m['how'] == 'none':
    check('cannot be told' in (m['split_why'] or ''), 'the unplaceable paste does not say why')

# ---- the order case: no marker, and the parts line up one for one
ordered = '\n\n'.join('the answer for layer %d' % i for i in range(len(IDS)))
o = paste_check.check(ordered, TYPE, 'facebook', KIT)
check(o['how'] == 'order', 'a paste with one block per layer was not read in order: %r' % (o['how'],))
check(o['placed'] == o['of'], 'the order case did not place every layer')

# ---- the case it cannot place: it says so instead of guessing
guess = paste_check.check('one\n\ntwo\n\nthree', TYPE, 'facebook', KIT)
check(guess['how'] == 'none', 'three blocks were placed on a 24 layer table')
check(len(guess['unplaced']) == 3, 'the unplaced parts are not reported')
check('cannot be told' in (guess['split_why'] or ''), 'the answer does not say it cannot tell')
check(guess['clean'] is False, 'a paste it could not place was called clean')
check('Nothing in this paste could be placed' in (guess['why'] or ''),
      'the answer does not lead with the fact that nothing was placed: %r' % (guess['why'],))

# ---- a layer that came back empty is not clean
e = paste_check.check(full(FP09=''), TYPE, 'facebook', KIT)
row = [x for x in e['layers'] if x['id'] == 'FP09'][0]
check(row['state'] == 'empty', 'an empty layer came back %r' % (row['state'],))
check(e['clean'] is False, 'a paste with an empty layer was called clean')

# ---- and it says what it cannot say
check(len(r.get('cannot') or []) >= 3, 'the answer does not say what it cannot judge')
check(any('any good' in x for x in r['cannot']), 'the answer does not leave the judgement to him')


# ---- the correction prompt: written for the layer that failed first, and self-contained
c = r['correction']
check(c.get('ok') is True and c.get('layer') == 'FP06',
      'no correction was written for the failing layer: %r' % (c.get('why'),))
cp = c.get('prompt') or ''
L6 = [L for L in TABLE['layers'] if L['id'] == 'FP06'][0]
check((L6.get('prompt') or {}).get('rule') in cp, 'the correction does not carry the rule in the table\u2019s words')
check('"%s"' % (L6.get('prompt') or {}).get('role') in cp,
      'the correction does not carry the layer\u2019s question')
check((L6.get('prompt') or {}).get('output_shape') in cp,
      'the correction does not say what to produce instead')
check(BANNED in cp, 'the correction does not quote the part he pasted')
check('never uses' in cp, 'the correction does not name the decision that was broken')
check('the original prompt' not in cp.lower(),
      'the correction refers to another prompt instead of carrying everything itself')

# ---- several failures: one correction, for the first, and it says why only one
two = paste_check.check(full(FP06=BANNED, FP09=BANNED), TYPE, 'facebook', KIT)
check(two['correction']['layer'] == 'FP06', 'two failures did not correct the first one')
check('depend on each other' in two['correction']['prompt'],
      'the correction does not say why only one layer is corrected')

# ---- nothing to correct: a clean paste, and a paste with layers missing
check(paste_check.check(full(), TYPE, 'facebook', KIT)['correction']['ok'] is False,
      'a clean paste still produced a correction prompt')
short_r = paste_check.check('\n\n'.join('%s: ok' % i for i in IDS[:5]), TYPE, 'facebook', KIT)
check(short_r['correction']['ok'] is False and 'nothing in the paste at all' in short_r['correction']['why'],
      'a paste missing layers produced a correction about a layer nobody wrote: %r'
      % (short_r['correction'].get('why'),))
check(guess['correction']['ok'] is False and 'could be placed' in guess['correction']['why'],
      'a paste it could not place produced a correction prompt')

# ---- the two marker forms the tables actually write. The ids are not one shape: FP01 is a letter
# run and two digits, TGSTORY01 is a longer run, and design-post01 is words joined by hyphens. The
# marker pattern read only the first two, so the 97 layers of design-post, facebook-text-post,
# linkedin-post and TGSTORY could never be placed from a marked paste, and the box's own example
# placeholder named an id from another table.
for _type in ('design post', 'Facebook photo post'):
    _tbl = layers.table_for(_type)
    _ids = [L['id'] for L in _tbl['layers']]
    _marked = '\n\n'.join('%s: the answer for %s' % (i, i) for i in _ids)
    _r = paste_check.check(_marked, _type, '', KIT)
    check(_r['how'] == 'markers' and _r['placed'] == len(_ids),
          'the ids of %s are not read as markers: placed %d of %d (%r)'
          % (_type, _r['placed'], len(_ids), _r.get('split_why')))
    check(all(L['id'] in _marked for L in _tbl['layers']), 'a table lost its own id')

# the two forms by name, so a later change to the pattern that keeps only one of them fails here
check(paste_check.MARK_ID.match('FP01: the goal').group(1) == 'FP01',
      'the FP01 form is not a marker')
check(paste_check.MARK_ID.match('design-post01: the goal').group(1) == 'design-post01',
      'the design-post01 form is not a marker')
check(paste_check.MARK_ID.match('TGSTORY01: the goal').group(1) == 'TGSTORY01',
      'the TGSTORY01 form is not a marker')

if fails:
    print('\n'.join(fails[:20]))
    if len(fails) > 20:
        print('... and %d more' % (len(fails) - 20))
    sys.exit(1)
print('the whole paste is placed by its own markers or by its order, the failing layer is named with '
      'the rule and the line, a clean paste is clean, missing and empty layers are named, a paste it '
      'cannot place is said rather than guessed, the correction prompt is written for the first '
      'failing layer alone, self-contained, and every id form the tables write - FP01, TGSTORY01 and '
      'design-post01 - is read as a marker')
