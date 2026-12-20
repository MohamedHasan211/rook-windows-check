# -*- coding: utf-8 -*-
"""His pillars, and the four examples that came with Rook.

The four in seed/pillars.json were written by us from the book. He wrote nothing, and every screen
called them "your own pillars" - a claim about his own data that is not true. This holds two things:
the source is read and named, and a kit with no pillars says so instead of falling back in silence.
"""
import json, os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-pillars-')
os.environ['ROOK_DATA'] = data
import pillars  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

# ---- with nothing of his, the examples are shown and named as examples
got = pillars.state()
check(got['source'] == 'examples' and got['count'] == 4,
      'the shipped pillars are not reported as examples: %r' % (got['source'],))
check('not yours' in got['why'] and 'example' in got['why'].lower(),
      'the line does not say in his words that these are examples and not his: %r' % (got['why'],))
check(got['topics'] > 0, 'the example pillars report no topics')

# ---- a kit with pillars writes them, and from then on his are what the screens read
kit = tempfile.mkdtemp(prefix='rook-kit-')
json.dump({'name': 'His brand', 'identity': {'name_latin': 'His brand'}}, open(os.path.join(kit, 'brand.json'), 'w'))
HIS = {'pillars': [
    {'id': 'p1', 'title': 'The price he cannot defend', 'topics': [
        {'id': 't1', 'title': 'What a wrong price costs'}, {'id': 't2', 'title': 'The number on the wall'}]},
    {'id': 'p2', 'title': 'The programme he runs', 'topics': [{'id': 't3', 'title': 'Who it is for'}]},
    {'id': 'p3', 'title': 'The proof he has', 'topics': []},
    {'id': 'p4', 'title': 'The room he is in', 'topics': []},
    {'id': 'p5', 'title': 'The question he keeps hearing', 'topics': []}]}
json.dump(HIS, open(os.path.join(kit, 'pillars.json'), 'w'))
wrote = pillars.write_from_kit(kit)
check(wrote['ok'] and wrote['count'] == 5 and wrote['topics'] == 3,
      'his kit pillars were not written: %r' % (wrote,))
after = pillars.state()
check(after['source'] == 'his' and after['count'] == 5,
      'the screens still read the examples after his pillars came in: %r' % (after['source'],))
check([p['title'] for p in after['pillars']][0] == 'The price he cannot defend',
      'his own words did not survive the import')
check('your pillars' in after['why'].lower(), 'the line does not say these are his: %r' % (after['why'],))

# ---- topics belong under a pillar and come in the same way
check(all(isinstance(p.get('topics'), list) for p in after['pillars']),
      'a pillar came in without its topics list')
check(sum(len(p['topics']) for p in after['pillars']) == 3, 'the topics did not come in under their pillars')

# ---- a kit with no pillars writes nothing and says so, and the examples are not passed off as his
empty = tempfile.mkdtemp(prefix='rook-kit-empty-')
json.dump({'name': 'No pillars here', 'identity': {'name_latin': 'No pillars here'}},
          open(os.path.join(empty, 'brand.json'), 'w'))
none = pillars.write_from_kit(empty)
check(none['ok'] is False and none.get('none') is True and 'example' in none['why'].lower(),
      'a kit with no pillars does not say so plainly: %r' % (none,))
check(pillars.state()['source'] == 'his',
      'a kit with no pillars wiped the ones he already had')

# ---- a broken list is refused with the reason, and nothing is written
bad = tempfile.mkdtemp(prefix='rook-kit-bad-')
json.dump({'name': 'Bad', 'identity': {'name_latin': 'Bad'}}, open(os.path.join(bad, 'brand.json'), 'w'))
json.dump({'pillars': [{'id': 'x', 'title': 'One'}, {'id': 'x', 'title': 'Two'}]},
          open(os.path.join(bad, 'pillars.json'), 'w'))
refused = pillars.write_from_kit(bad)
check(refused['ok'] is False and 'used twice' in refused['why'],
      'a list with a repeated id was not refused: %r' % (refused,))
check(pillars.state()['count'] == 5, 'a refused list overwrote his pillars')

# ---- brand.json may carry them instead of a pillars.json
bonly = tempfile.mkdtemp(prefix='rook-kit-brand-')
json.dump({'name': 'B', 'identity': {'name_latin': 'B'},
           'pillars': [{'id': 'b1', 'title': 'From brand.json', 'topics': []}]},
          open(os.path.join(bonly, 'brand.json'), 'w'))
got2 = pillars.write_from_kit(bonly)
check(got2['ok'] and got2['count'] == 1 and got2['from'] == 'brand.json',
      'pillars in brand.json were not read: %r' % (got2,))

# ---- the screens never call the examples his
APP = open(os.path.join(ROOT, 'ui', 'app.js'), encoding='utf-8').read()
check('Pick from your own pillars and topics' not in APP,
      'the Piece card still calls the list "your own pillars"')
check("id: 'layerPillarWhy'" in APP, 'the layer card does not say which pillar list it is showing')
check("id: 'briefsPillarWhy'" in APP, 'the briefs do not say which pillar list they were built on')

if fails:
    print('\n'.join(fails[:20]))
    print('%d of the pillar checks failed' % len(fails))
    sys.exit(1)
print('the four shipped pillars are read and named as examples, not his; his own pillars and topics '
      'come in from his kit as written, with their topics under them, and the screens read his from then '
      'on; a kit with no pillars says so instead of falling back in silence; a broken list is refused '
      'and nothing is written')
