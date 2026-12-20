# -*- coding: utf-8 -*-
"""The memory of what he published and what came back, and the limit of what it may say.

Rook made a piece and forgot it. This holds the record that fixes that: what the piece was, where and
when it went out, the numbers that came back with their page and their date, and the next piece's
prompt carrying both - what he already said, and what did better. It also holds the limit: with a
sample this small, and no control, that is association, and every sentence the memory writes has to
say so and stay clear of cause.
"""
import json, os, re, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-memory-')
os.environ['ROOK_DATA'] = data
import rooklib  # noqa: E402
import piece_memory  # noqa: E402
import layer_prompts  # noqa: E402
import layers  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

TYPE = 'Facebook photo post'
TABLE = layers.table_for(TYPE)

def piece(pid, words, reach=None, eng=None, pillar='02', topic='02-1', published=True, date='2026-12-10'):
    rooklib.log_event(kind='piece', pid=pid, pillar=pillar, topic=topic, shape='post',
                      platform='facebook', published=published, words=words, layer_type=TYPE)
    if reach is not None:
        rooklib.log_event(kind='piece_reading', pid=pid, platform='facebook',
                          source='https://facebook.example/p/%s' % pid, date=date,
                          origin='read by the reader', reach=reach, engagement=eng)


# ---- a record with numbers: the history joins the piece to its numbers, and says where they came from
piece('p1', 'First post: three sessions this week.', 1000, 40)
piece('p2', 'Second post: the week that went wrong.', 1000, 95)
piece('p3', 'Third post: a short note.', 800, 10, date='2026-12-11')
h = piece_memory.history()
check(len(h) == 3, 'the history holds %d pieces, not 3' % len(h))
check(h[0]['words'].startswith('First post'), 'the history does not keep what he wrote')
check(h[0]['numbers'].get('reach') == 1000, 'the numbers are not joined to the piece')
check(h[0]['sources'] == ['https://facebook.example/p/p1'], 'the page a number was read from is lost')
check(h[0].get('read_on') == '2026-12-10', 'the date a number was read is lost')

# ---- the brief: what he said, and what did better, with the count and the limit
b = piece_memory.brief('02', '02-1')
check(b['sample'] == 3, 'the brief counts %d comparable pieces, not 3' % b['sample'])
check(b['best']['pid'] == 'p2' and b['weakest']['pid'] == 'p3',
      'the brief picked %r and %r, not the piece that did better and the one that did weakest'
      % ((b['best'] or {}).get('pid'), (b['weakest'] or {}).get('pid')))
check('3 pieces' in b['note'] and 'association and not cause' in b['note'],
      'the brief does not carry its own sample size and its limit: %r' % (b['note'],))
for text in [b['note'], json.dumps(b['best']), json.dumps(b['weakest'])]:
    check(piece_memory.safe(text), 'the brief claims cause: %r' % (text[:120],))
check(piece_memory.safe('the reach fell because the hook was weak') is False,
      'the cause check passes a sentence that claims cause')
# the narrow shapes a person could write by accident, each checked on a real sentence
for sentence in ('It performed better, so the audience liked the music.',
                 'The reach rose therefore the hook worked.',
                 'That resulted in more saves.',
                 'Thanks to the short first line it did better.',
                 'This proves the picture matters.',
                 'Fewer words means that people read it.'):
    check(piece_memory.safe(sentence) is False,
          'a cause sentence passed the guard: %r' % (sentence,))
# and the two "so" shapes that are not cause
for sentence in ('So far, two pieces have numbers.', 'Short lines so that people finish it.'):
    check(piece_memory.safe(sentence) is True,
          'ordinary prose was refused as cause: %r' % (sentence,))
# the guard is the module's, not his: every line the module writes is safe, and his words are not
# checked at all - a sentence of his with "so" in it goes into the prompt untouched
check(all(piece_memory.safe(x) for x in piece_memory.module_lines(b)),
      'the module writes a line that claims cause: %r'
      % ([x for x in piece_memory.module_lines(b) if not piece_memory.safe(x)],))
piece('p5', 'I trained four times so I could sleep better.', 1000, 30)
b3 = piece_memory.brief('02', '02-1')
check(any('so I could sleep better' in (x.get('words') or '') for x in b3['said']),
      'his own sentence with "so" was dropped from what he said')
pp = {'pid': 'pc-his-words', 'piece_type': TYPE, 'platform': 'facebook', 'identity': 'personal',
      'pillar': '02', 'topic': '02-1', 'pillar_name': 'Goals', 'topic_name': 'training consistency',
      'subject': 'a note about training', 'answers': {}}
p3 = layer_prompts.prompts_for(TYPE, piece=pp, memory=b3)['prompts'][7]
check('I trained four times so I could sleep better.' in p3,
      'his own sentence was not quoted in the prompt as he wrote it')

# ---- a piece with a reach and no engagement is not scored, rather than scored zero
piece('p4', 'Fourth post, no engagement recorded.', 900, None)
check(len([r for r in piece_memory.history() if r['pid'] == 'p4'][0]['numbers']) == 1,
      'a reading with one number did not keep it')
check(piece_memory._rate([r for r in piece_memory.history() if r['pid'] == 'p4'][0]) is None,
      'a piece with no engagement was scored anyway')

# ---- the prompt carries both, and the rule and question are still the table's, byte for byte
p = {'pid': 'pc-test', 'piece_type': TYPE, 'platform': 'facebook', 'identity': 'personal',
     'pillar': '02', 'topic': '02-1', 'pillar_name': 'Goals', 'topic_name': 'training consistency',
     'subject': 'a teaser before launch', 'answers': {}}
mem = piece_memory.brief('02', '02-1')
prompt = layer_prompts.prompts_for(TYPE, piece=p, memory=mem)['prompts'][7]
check('What the user has already said' in prompt, 'the prompt does not carry what he already said')
check('I trained four times so I could sleep better.' in prompt,
      'an earlier line is not in the prompt')
check('association and not cause' in prompt, 'the prompt does not carry the limit of the comparison')
check('Did better: p2' in prompt, 'the prompt does not name the piece that did better')
L = TABLE['layers'][7]
check((L.get('prompt') or {}).get('rule') in prompt,
      'the memory section pushed the table\u2019s rule out of the prompt')
check('"%s"' % (L.get('prompt') or {}).get('role') in prompt,
      'the memory section pushed the layer\u2019s question out of the prompt')

# ---- with no numbers at all, the prompt says so instead of comparing nothing
_real_history = piece_memory.history
piece_memory.history = lambda limit=200: [{'pid': 'q1', 'ts': '2026-12-12 10:00', 'pillar': '02',
                                           'topic': '02-1', 'type': TYPE, 'words': 'Only a post, no numbers.',
                                           'numbers': {}, 'sources': [], 'published': True}]
try:
    b2 = piece_memory.brief('02', '02-1')
finally:
    piece_memory.history = _real_history
check(b2['best'] is None and 'No piece has numbers' in b2['why'],
      'a record with no numbers did not say there is nothing to compare: %r' % (b2.get('why'),))
p2 = layer_prompts.prompts_for(TYPE, piece=p, memory=b2)['prompts'][7]
check('No piece has numbers that can be compared' in p2,
      'the prompt does not say there are no numbers to compare')
check('Only a post, no numbers.' in p2, 'the prompt lost the earlier line he did write')

if fails:
    print('\n'.join(fails[:20]))
    if len(fails) > 20:
        print('... and %d more' % (len(fails) - 20))
    sys.exit(1)
print('the history joins each piece to its numbers and their page and date; the brief names what did '
      'better with its count and its limit; nothing claims cause; the prompt carries what he said and '
      'what the numbers say, and the rule and question stay the table\u2019s')
