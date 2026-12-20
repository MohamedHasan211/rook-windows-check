# -*- coding: utf-8 -*-
"""The labels on the pickers are his own words, in the language he uses, and the English stays for the
prompt.

On 20 December he said the pillar and topic titles are written the hard way, in a language he does not
use, so he cannot choose from them. The screens were showing the English rendering of every row, and
the rendering came first. The rule is now the row's own title first - the plain Egyptian wording, from
seed/pillar_titles.json for the rows Rook ships - and the English rendering is what the specification
is written in, not what he picks from.

So this holds: a kit row's own title reaches both pickers, with or without a kit rendering; the seed
rows show the plain titles; and the English rendering is still there, in the prompt, where it belongs.
"""
import json, os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CORE = os.path.join(ROOT, 'core')
sys.path.insert(0, CORE)
os.environ['ROOK_DATA'] = tempfile.mkdtemp(prefix='rook-kit-labels-')
import pillars  # noqa: E402
import rooklib  # noqa: E402
import start_flow  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

PILLAR_ID = 'kit-pillar-ar'
TOPIC_ID = 'kit-topic-ar'
PILLAR_AR = 'الهدف مكتوب قبل التدريب'
TOPIC_AR = 'اختبر التنفيذ في الشغل'


def load_kit(renderings=None):
    folder = tempfile.mkdtemp(prefix='rook-label-kit-')
    brand = {
        'identity': {'name_latin': 'Rakza'},
        'pillars': [{
            'id': PILLAR_ID,
            'title': PILLAR_AR,
            'chapter': 'Chapter 414: Designing a training program',
            'topics': [{
                'id': TOPIC_ID,
                'title': TOPIC_AR,
                'chapter': 'Chapter 417: Measuring training results',
                'section': '§4 Level three: behavior and transfer',
            }],
        }],
    }
    if renderings is not None:
        brand['renderings'] = renderings
    with open(os.path.join(folder, 'brand.json'), 'w', encoding='utf-8') as f:
        json.dump(brand, f, ensure_ascii=False)
    result = pillars.write_from_kit(folder)
    if not result.get('ok'):
        raise AssertionError('the fixture kit did not load: %r' % result)
    return folder, pillars.state()


# ---- a kit row's own title is the label, with no rendering at all
folder, state = load_kit()
renderings = rooklib.renderings_data()
choices = start_flow.choices(rooklib.PLATFORMS, state['pillars'], renderings)
subject = next((x for x in choices['subject'] if x['id'] == PILLAR_ID), None)
topic = next((x for x in choices['topic'] if x['id'] == TOPIC_ID), None)
check(subject is not None and subject['label'] == PILLAR_AR,
      'the pillar picker did not use the kit\u2019s own title: %r' % (subject,))
check(topic is not None and topic['label'] == TOPIC_AR,
      'the topic picker did not use the kit\u2019s own title: %r' % (topic,))
check(state.get('renderings') == {}, 'a kit without renderings acquired app-shipped labels')

# ---- and it is still the label when the kit carries an English rendering: he picks from his words
kit_renderings = {
    'pillars': {PILLAR_ID: {'title': 'Write the goal before training'}},
    'topics': {TOPIC_ID: {'title': 'Test how the work is carried out'}},
}
_, rendered_state = load_kit(kit_renderings)
combined = rooklib.renderings_data()
rendered_choices = start_flow.choices(rooklib.PLATFORMS, rendered_state['pillars'], combined)
subject_en = next((x for x in rendered_choices['subject'] if x['id'] == PILLAR_ID), None)
topic_en = next((x for x in rendered_choices['topic'] if x['id'] == TOPIC_ID), None)
check(subject_en is not None and subject_en['label'] == PILLAR_AR,
      'an English rendering took the pillar label away from his own words: %r' % (subject_en,))
check(topic_en is not None and topic_en['label'] == TOPIC_AR,
      'an English rendering took the topic label away from his own words: %r' % (topic_en,))
check(rendered_state['pillars'][0]['title'] == PILLAR_AR and
      rendered_state['pillars'][0]['topics'][0]['title'] == TOPIC_AR,
      'loading English renderings changed the source titles')
# the rendering is not lost: it is what the specification is written in
_rend = combined['pillars'].get(PILLAR_ID)
_rend = _rend.get('title') if isinstance(_rend, dict) else _rend
check(_rend == 'Write the goal before training',
      'the kit rendering is gone from the renderings the prompt reads: %r' % (_rend,))
spec = rooklib.content_spec(pillar=PILLAR_ID, topic_id=TOPIC_ID, platform='instagram', shape='post')
check(spec.get('ok') is True and 'Test how the work is carried out' in (spec.get('text') or ''),
      'the English rendering of the topic no longer reaches the specification')

# ---- the rows Rook ships show the plain titles from seed/pillar_titles.json, through the same read
# the screens use: no kit on this machine, so the examples are the list
seed = json.load(open(os.path.join(ROOT, 'seed', 'pillars.json'), encoding='utf-8'))['pillars']
plain = json.load(open(os.path.join(ROOT, 'seed', 'pillar_titles.json'), encoding='utf-8'))
try:
    os.remove(pillars.HIS)
except OSError:
    pass
example_state = pillars.read()
check(example_state['source'] == 'examples', 'with no kit the examples are not the list')
for p in example_state['pillars']:
    check(p['title'] == plain['pillars'].get(p['id'], p['title']),
          'pillar %s is not shown with its plain title: %r' % (p['id'], p['title']))
    for t in p.get('topics') or []:
        check(t['title'] == plain['topics'].get(t['id'], t['title']),
              'topic %s is not shown with its plain title: %r' % (t['id'], t['title']))
check(example_state.get('plain_titles', 0) >= len(plain['pillars']) + len(plain['topics']),
      'the read did not say how many rows it gave a plain title: %r'
      % (example_state.get('plain_titles'),))
seed_choices = start_flow.choices(rooklib.PLATFORMS, example_state['pillars'], rooklib.renderings_data())
seed_pillar = example_state['pillars'][0]
seed_topic = seed_pillar['topics'][0]
check(next(x for x in seed_choices['subject'] if x['id'] == seed_pillar['id'])['label'] ==
      plain['pillars'][seed_pillar['id']],
      'a seed pillar is not shown with its plain title')
check(next(x for x in seed_choices['topic'] if x['id'] == seed_topic['id'])['label'] ==
      plain['topics'][seed_topic['id']],
      'a seed topic is not shown with its plain title')

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the pickers show the row\u2019s own words - the plain Egyptian titles for the rows Rook ships, '
      'and the kit\u2019s own title for a kit - and the English rendering is what the specification is '
      'written in')
