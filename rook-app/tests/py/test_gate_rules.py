# -*- coding: utf-8 -*-
"""The gate refuses what it can see: a hashtag, a piece over the word cap, and a piece with no
number in it. And it does not refuse a piece that has none of those."""
import os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-gate2-')
os.environ['ROOK_DATA'] = data
import rooklib  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

def tool_rules(words):
    c = rooklib.brand_check(words, [], 'post', None)
    return [b['rule'] for b in c['breaks'] if b.get('kind') == 'tool']

good = 'ستة أرقام في التقرير خلّت الشغل أوضح. الرقم اللي وقف قدامي كان ١٣٠٠ على ٢٠٢٦-١٢-٠٦.'
check('cap' not in tool_rules(good), 'a short piece with a number was refused by the cap')
check('no-number' not in tool_rules(good), 'a piece with a number was told it has none')

check('cap' in tool_rules('كلمة ' * (rooklib.WORD_CAP + 5)), 'a piece over the word cap passed')
check('no-number' in tool_rules('كلام من غير أي رقم خالص'), 'a piece with no number passed')

g = rooklib.gate_report(None, 'instagram', None, 'كلام #هاشتاج من غير رقم')
gate = [r for r in g['rows'] if r.get('source') == 'brand gate']
said = ' | '.join((r['check'] + ' ' + r['found']) for r in gate)
check('hashtag' in said.lower(), 'the gate did not refuse a hashtag: %r' % (gate,))
check('no number' in said.lower(), 'the gate did not refuse a piece with no number: %r' % (gate,))
check(len([r for r in gate if 'hashtag' in (r['check'] + r['found']).lower()]) == 1,
      'one hashtag was reported more than once: %r' % (gate,))

g2 = rooklib.gate_report(None, 'instagram', None, good)
gate2 = [r for r in g2['rows'] if r.get('source') == 'brand gate']
said2 = ' | '.join((r['check'] + ' ' + r['found']) for r in gate2)
check('hashtag' not in said2.lower(), 'a clean piece was refused for a hashtag: %r' % (gate2,))
check('cap' not in said2.lower(), 'a short piece failed the cap: %r' % (gate2,))
check(good.count('#') == 0 and 'pass' in [r['verdict'] for r in gate2],
      'the gate did not pass a clean piece: %r' % (gate2,))
shutil.rmtree(data, ignore_errors=True)

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the gate refuses a hashtag, an over-long piece and a piece with no number, and passes a clean one')
