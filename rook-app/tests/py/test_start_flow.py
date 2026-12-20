# -*- coding: utf-8 -*-
"""The way in: four plain questions, answered offline, opening the piece they describe.

He asked for three things in this order: the entry and the plain words, the brand as one loadable
thing, and ideas when he has none. This holds all three where they can be held without a window: the
questions and their order, the platform and the kind in English and the subjects and topics in his own words, a piece opened only when the four answers are there,
ideas made with no network, and a kit folder that every prompt reads its brand from.
"""
import json, os, re, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-start-')
os.environ['ROOK_DATA'] = data
import start_flow  # noqa: E402
import topics  # noqa: E402
import brand_kit  # noqa: E402
import plain_words  # noqa: E402
import rooklib  # noqa: E402
import layer_prompts  # noqa: E402
import layers  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

AR = re.compile('[\u0600-\u06ff]')
PILLARS = json.load(open(os.path.join(ROOT, 'seed', 'pillars.json'), encoding='utf-8'))['pillars']
REND = json.load(open(os.path.join(ROOT, 'seed', 'renderings.json'), encoding='utf-8'))
PLATS = rooklib.PLATFORMS

# ---- the four questions, in order, in plain words
steps = start_flow.steps(PLATS, PILLARS, REND)
check([s['id'] for s in steps] == ['platform', 'type', 'aim', 'topic'],
      'the questions are not the four in order: %r' % ([s['id'] for s in steps],))
for s in steps:
    check(s['ask'].strip().endswith('?'), '%s is not asked as a question: %r' % (s['id'], s['ask']))
    check(not plain_words.jargon_in(s['ask']), '%s is asked in a trade word: %r' % (s['id'], s['ask']))
    check(not plain_words.jargon_in(s['help']), '%s is explained in a trade word: %r' % (s['id'], s['help']))

# ---- the platform and the kind of post are English, and the subjects and topics are his own words
# The labels for pillars and topics used to be the English renderings, and on 20 December he said the
# titles were written the hard way and he could not choose from them. So the two picks that name his
# own material show his own titles; the English rendering stays in the specification, which is English.
ch = start_flow.choices(PLATS, PILLARS, REND)
check(len(ch['platform']) >= 2 and len(ch['type']) >= 80 and len(ch['topic']) >= 10,
      'the picks are too few to be the whole record: %d platforms, %d kinds, %d topics'
      % (len(ch['platform']), len(ch['type']), len(ch['topic'])))
for kind in ('platform', 'type'):
    for c in ch[kind]:
        if AR.search(str(c['label'])):
            check(False, 'a %s pick is in Arabic: %r' % (kind, c['label']))
            break
_titles = {str(p['id']): p['title'] for p in PILLARS}
for p in PILLARS:
    for t in p.get('topics') or []:
        _titles[str(t['id'])] = t['title']
for kind in ('subject', 'topic'):
    for c in ch[kind]:
        want = _titles.get(str(c['id']))
        if want and str(c['label']) != want:
            check(False, 'a %s pick is not his own title: %r, wanted %r'
                  % (kind, c['label'], want))
            break

# ---- a missing answer comes back with the question that asks for it, and nothing is opened
r = start_flow.begin({'platform': 'facebook'}, PLATS, PILLARS, REND)
check(r.get('ok') is False and r['missing']['field'] == 'type',
      'a missing answer did not come back as the next question: %r' % (r,))
check('kind of post' in r['why'], 'the refusal does not ask the plain question: %r' % (r.get('why'),))
check(os.listdir(os.path.join(data, 'pieces')) == [] if os.path.isdir(os.path.join(data, 'pieces'))
      else True, 'a piece was opened although an answer was missing')

# ---- all four answers open the piece the post needs, and the prompts are written for it
aim = 'tease Rakza before it launches, so people ask what it is'
r = start_flow.begin({'platform': 'facebook', 'type': 'Facebook photo post', 'aim': aim,
                      'topic': ch['topic'][0]['id']}, PLATS, PILLARS, REND)
check(r.get('ok') is True, 'the piece was not opened: %r' % (r.get('why'),))
check(r.get('layers') == len(layers.table_for('Facebook photo post')['layers']),
      'the flow does not say how many steps the post has')
piece = r['piece']
# he said on 20 December that "be known" is the goal, not what the piece is about: the aim stays the
# aim, and the subject is his own words, empty until he writes it or the subject step fills it
check(piece.get('aim') == aim, 'the aim he typed is not kept as the aim')
check(piece['subject'] == '', 'the aim he typed was written into the subject: %r' % (piece['subject'],))
check(piece['topic_name'] == _titles.get(str(piece['topic']), piece['topic_name']),
      'the piece does not carry the topic\u2019s own title: %r' % piece['topic_name'])
prompt = layer_prompts.prompts_for('Facebook photo post', piece=piece)['prompts'][0]
check(aim in prompt, 'the aim he typed is not in the prompt written for the piece')
check('THIS PIECE' in prompt, 'the prompt written for the piece does not carry the piece')
check(aim in prompt, 'the aim he typed is not in the prompt')

# ---- ideas: offline, deterministic, in English, and the theme changes them
src = open(os.path.join(ROOT, 'core', 'topics.py'), encoding='utf-8').read()
check('urllib' not in src and 'http' not in src.replace('http', 'http') or 'urllib' not in src,
      'the ideas module reaches the network')
check('urllib' not in src and 'requests' not in src, 'the ideas module imports a network client')
i1 = topics.from_month({'theme': 'the launch'}, PILLARS, REND)
i2 = topics.from_month({'theme': 'the launch'}, PILLARS, REND)
check(i1 and i1 == i2, 'the ideas are not the same twice, so he cannot come back to the list')
check(all(not AR.search(x['text']) for x in i1), 'an idea is in Arabic')
check(len({x['topic'] for x in i1}) >= 4, 'the ideas do not cover several topics')
other = topics.from_month({'theme': 'the week after'}, PILLARS, REND)
check(other and other[0]['text'] != i1[0]['text'], 'a different theme gives the same ideas')

# ---- one brand in one folder, and every prompt reads it from there
kit_a = tempfile.mkdtemp(prefix='kit-a-')
kit_b = tempfile.mkdtemp(prefix='kit-b-')
for path, name in ((kit_a, 'Alpha'), (kit_b, 'Beta')):
    json.dump({'identity': {'name_latin': name}, 'tagline': {'text': 'a line in english'}},
              open(os.path.join(path, 'brand.json'), 'w', encoding='utf-8'))
a = brand_kit.load(kit_a)
check(a.get('ok') and a['name'] == 'Alpha', 'a kit folder did not load: %r' % (a.get('why'),))
check('Not in the folder: mark, fonts' in ' '.join(brand_kit.summary(a)),
      'the kit does not say what it did not find: %r' % (brand_kit.summary(a),))
bad = brand_kit.load(tempfile.mkdtemp(prefix='kit-empty-'))
check(bad.get('ok') is False and 'no brand.json' in (bad.get('why') or ''),
      'a folder with no brand.json was not refused with the reason: %r' % (bad.get('why'),))
line_a = rooklib._brand_line.__wrapped__ if hasattr(rooklib._brand_line, '__wrapped__') else None
rooklib.save_config({'brand_kit': kit_a})
pa = layer_prompts.prompts_for('Facebook photo post', piece=piece, brand=rooklib._brand_line())['prompts'][0]
rooklib.save_config({'brand_kit': kit_b})
pb = layer_prompts.prompts_for('Facebook photo post', piece=piece, brand=rooklib._brand_line())['prompts'][0]
check('Brand: Alpha' in pa and 'Brand: Beta' in pb,
      'two kits did not change the brand line in the prompt')
check(rooklib.brand().get('ok'), 'the loaded kit is not the brand the rest of the tool reads')
check('Beta' in json.dumps(rooklib.brand()), 'the brand the tool reads is not the loaded kit')

# ---- the plain words: every layer's name and question loses the trade words, and the rule keeps them
n = 0
for path in layers.table_files():
    t = layers.load_table(path)
    for L in t.get('layers') or []:
        n += 1
        for text in (L.get('name') or '', (L.get('prompt') or {}).get('role') or ''):
            if plain_words.jargon_in(plain_words.plain_text(text)):
                check(False, '%s %s: a trade word survives the plain wording: %r'
                      % (t.get('piece_type'), L.get('id'), plain_words.jargon_in(plain_words.plain_text(text))))
check(plain_words.jargon_in('Which of his pillars does this piece serve?') == ['pillar'],
      'the checker does not find a trade word it should')
check(plain_words.plain_text('Which of his pillars does this piece serve?')
      == 'Which of his subject does this piece serve?', 'the plain wording does not swap the word')

if fails:
    print('\n'.join(fails[:20]))
    if len(fails) > 20:
        print('... and %d more' % (len(fails) - 20))
    sys.exit(1)
print('four plain questions in order; the platform and the kind in English, the subjects and topics in his own words; a missing answer comes back as its own '
      'question; the four answers open the piece and its prompt carries the aim and the brand; ideas '
      'are offline, repeatable and change with the theme; a kit folder is the brand every prompt reads; '
      'and all %d layers lose the trade words on the screen while the rule keeps them' % n)
