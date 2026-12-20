# -*- coding: utf-8 -*-
"""Importing his strategy documents into the strategy store, as version 1, marked imported.

The strategy lives inside Rook, not in five documents beside it. This holds the import where it can be
held without the real files: the mapping (the ICP to the ICP, the positioning to the positioning, the
channels and the goals and the volume to the plan as one body with three headed sections in that
order), the text going in as written with its own front matter and its [told] / [market] /
[judgement] tags, the five chapters that stay empty and keep their questions, and nothing inferred.
"""
import os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
data = tempfile.mkdtemp(prefix='rook-import-')
os.environ['ROOK_DATA'] = data
import strategy  # noqa: E402
import import_strategy  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

KIT = {'kit': 'Rook', 'kit_sha': 'aaaa1111'}
FOLDER = tempfile.mkdtemp(prefix='rook-docs-')
ICP = '# The ICP\n\nOne line: a company of 50 to 200. `[judgement]`\n\n- Size, in. `[told]`\n'
POS = '# Positioning\n\nWho we serve, and against whom. `[market]`\n'
CHA = '# Channels\n\n- Conversation. WhatsApp. `[material]`\n'
GOA = '# Goals\n\n- Business aim. `[empty]` **(empty: what is the aim?)**\n'
VOL = '# Volume\n\nA posting number chosen from taste. `[judgement]`\n'
for name, body in (('rakza-icp-061bc012.md', ICP), ('rakza-positioning-98b59ac2.md', POS),
                   ('rakza-channels-8bca9f44.md', CHA), ('rakza-goals-dd7d09da.md', GOA),
                   ('rakza-volume-88d220e9.md', VOL)):
    with open(os.path.join(FOLDER, name), 'w', encoding='utf-8') as f:
        f.write(body)

# ---- no kit, nothing imported
check(import_strategy.run(FOLDER, {'kit': 'Rook', 'kit_sha': ''})['ok'] is False,
      'the documents were imported with no kit loaded')

# ---- the five land where he said, as version 1, marked imported, and not confirmed by him
out = import_strategy.run(FOLDER, KIT)
check(out['ok'] is True, 'the import did not run: %r' % (out.get('why'),))
check([d['chapter'] for d in out['done']] == ['icp', 'positioning', 'plan'],
      'the documents did not land in the ICP, the positioning and the plan: %r' % (out['done'],))
for cid in ('icp', 'positioning', 'plan'):
    c = strategy.chapter(KIT, cid)['chapter']
    check(c['current'] == 1 and c['source'] == 'imported' and c['status'] == 'written',
          '%s is not version 1 marked imported and unconfirmed: %r' % (cid, (c['current'], c['source'], c['status'])))

# ---- the text goes in as written, tags and all
check(strategy.chapter(KIT, 'icp')['chapter']['body'] == ICP.strip('\n'),
      'the ICP text was not imported as written')
plan = strategy.chapter(KIT, 'plan')['chapter']['body']
check(plan.startswith('## Channels\n\n') and plan.count('## Channels') == 1,
      'the plan does not open with the channels section')
i_cha, i_goa, i_vol = plan.index('## Channels'), plan.index('## Goals and the number chain'), plan.index('## Volume and cadence')
check(i_cha < i_goa < i_vol, 'the plan sections are not in the order he named')
for tag in ('[judgement]', '[material]', '[empty]'):
    check(tag in plan, 'the plan lost the %s tag' % tag)
check('[told]' in strategy.chapter(KIT, 'icp')['chapter']['body'],
      'the ICP lost its [told] tag')
check('[market]' in strategy.chapter(KIT, 'positioning')['chapter']['body'],
      'the positioning lost its [market] tag')
check('**(' in plan and 'empty:' in plan, 'the plan lost the empty markers that ask him a question')

# ---- the five that stay empty, with their questions, and nothing inferred into them
st = strategy.state(KIT)
empty = [c['id'] for c in st['chapters'] if c['status'] == 'empty']
check(empty == ['personas', 'messaging', 'proof', 'competitors', 'tone'],
      'the wrong chapters are empty after the import: %r' % (empty,))
for cid in empty:
    c = strategy.chapter(KIT, cid)['chapter']
    check(c['body'] == '' and c['question'].endswith('?'),
          '%s was filled by the import, or lost its question' % cid)

# ---- running it again changes nothing
again = import_strategy.run(FOLDER, KIT)
check(again['done'] == [] and len(again['skipped']) == 3,
      'importing the same documents twice wrote a second version: %r' % (again['done'],))
check(strategy.chapter(KIT, 'icp')['chapter']['current'] == 1, 'the second run moved the ICP version')

# ---- a missing document is named, and nothing is imported half way
with open(os.path.join(FOLDER, 'rakza-goals-dd7d09da.md'), 'w', encoding='utf-8') as f:
    f.write('')
os.remove(os.path.join(FOLDER, 'rakza-goals-dd7d09da.md'))
before = strategy.state(KIT)['counts']
missing = import_strategy.run(FOLDER, KIT)
check(missing['ok'] is False and 'rakza-goals' in (missing.get('why') or ''),
      'a missing document was not named: %r' % (missing.get('why'),))
check(strategy.state(KIT)['counts'] == before,
      'a partial import wrote chapters even though a document was missing: %r -> %r'
      % (before, strategy.state(KIT)['counts']))

if fails:
    print('\n'.join(fails[:20]))
    print('%d of the import checks failed' % len(fails))
    sys.exit(1)
print('the five documents import into the ICP, the positioning and the plan (three headed sections in '
      'his order), as version 1 marked imported and not confirmed, with their own front matter and '
      'their tags; the personas, messaging, proof, competitors and tone stay empty with their '
      'questions; a second run writes nothing; a missing document names itself and imports nothing')
