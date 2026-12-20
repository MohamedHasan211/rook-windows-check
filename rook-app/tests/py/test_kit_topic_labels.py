# -*- coding: utf-8 -*-
"""Kit labels use the kit's own source titles, with optional kit renderings first."""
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


# Arabic titles with no English rendering remain the labels in both picker lists.
folder, state = load_kit()
renderings = rooklib.renderings_data()
choices = start_flow.choices(rooklib.PLATFORMS, state['pillars'], renderings)
subject = next((x for x in choices['subject'] if x['id'] == PILLAR_ID), None)
topic = next((x for x in choices['topic'] if x['id'] == TOPIC_ID), None)
check(subject is not None and subject['label'] == PILLAR_AR,
      'the pillar picker did not fall back to the Arabic kit title: %r' % (subject,))
check(topic is not None and topic['label'] == TOPIC_AR,
      'the topic picker did not fall back to the Arabic kit title: %r' % (topic,))
check(state.get('renderings') == {}, 'a kit without renderings acquired app-shipped labels')

# A kit's own English rendering overrides the bundled map for its rows, without changing the Arabic source.
kit_renderings = {
    'pillars': {PILLAR_ID: {'title': 'Write the goal before training'}},
    'topics': {TOPIC_ID: {'title': 'Test how the work is carried out'}},
}
_, rendered_state = load_kit(kit_renderings)
combined = rooklib.renderings_data()
rendered_choices = start_flow.choices(rooklib.PLATFORMS, rendered_state['pillars'], combined)
subject_en = next((x for x in rendered_choices['subject'] if x['id'] == PILLAR_ID), None)
topic_en = next((x for x in rendered_choices['topic'] if x['id'] == TOPIC_ID), None)
check(subject_en is not None and subject_en['label'] == 'Write the goal before training',
      'the kit pillar rendering did not reach its picker: %r' % (subject_en,))
check(topic_en is not None and topic_en['label'] == 'Test how the work is carried out',
      'the kit topic rendering did not reach its picker: %r' % (topic_en,))
check(rendered_state['pillars'][0]['title'] == PILLAR_AR and
      rendered_state['pillars'][0]['topics'][0]['title'] == TOPIC_AR,
      'loading English renderings changed the Arabic source titles')

# The default seed rendering remains available for the bundled example IDs.
seed = json.load(open(os.path.join(ROOT, 'seed', 'pillars.json'), encoding='utf-8'))['pillars']
seed_choices = start_flow.choices(rooklib.PLATFORMS, seed, rooklib.renderings_data())
seed_renderings = json.load(open(os.path.join(ROOT, 'seed', 'renderings.json'), encoding='utf-8'))
seed_pillar = seed[0]
seed_topic = seed_pillar['topics'][0]
check(next(x for x in seed_choices['subject'] if x['id'] == seed_pillar['id'])['label'] ==
      seed_renderings['pillars'][seed_pillar['id']],
      'the bundled pillar rendering is no longer the first choice for a seed row')
check(next(x for x in seed_choices['topic'] if x['id'] == seed_topic['id'])['label'] ==
      seed_renderings['topics'][seed_topic['id']]['title'],
      'the bundled topic rendering is no longer the first choice for a seed row')

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('Arabic kit titles reach both pickers when no kit rendering exists; a kit rendering is used when present; seed renderings remain first for seed rows.')
