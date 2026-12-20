# -*- coding: utf-8 -*-
"""The layers that are not passed or failed: money is his, a format can be gone, and a search phrase
is decided before anything is made. The stamp follows all three."""
import json, os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-states-')
os.environ['ROOK_DATA'] = data
import rooklib  # noqa: E402
import layer_prompts  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

rooklib.dispatch('/api/reading', {'strangers': '3', 'repeats': '2', 'date': '2026-12-15'})
tid = rooklib.pillars_data()['pillars'][0]['topics'][0]['id']
COPY = 'الرقم ١٣٠٠ على ٢٠٢٦-١٢-٠٦ كان أوضح. تقدر تبعت كلمة هدف في رسالة؟'

# ---- money: the four paid types carry a layer that waits on him, and it blocks the stamp
MONEY = ['Snapchat single image or video ad', 'Snapchat commercial', 'Snapchat story ad',
         'Pinterest collection pin']
for t in MONEY:
    r = layer_prompts.prompts_for(t)
    check(r.get('ok'), '%s produced no prompts' % t)
    waiting = [x for x in r['blocking'] if x['state'] == 'waiting on him']
    check(bool(waiting), '%s carries no layer waiting on him' % t)
    if waiting:
        check('money is the user\u2019s decision' in waiting[0]['why'],
              '%s does not say the money is his: %r' % (t, waiting[0]['why'][:80]))
        check(any('STATE: WAITING ON HIM' in p for p in r['prompts']),
              '%s: the waiting state is not printed in the prompt' % t)

# ---- a format the table says is gone: unavailable, with the reason
pst = layer_prompts.prompts_for('Pinterest story pin')
check(pst.get('ok'), 'the Pinterest story pin produced no prompts')
check(pst.get('unavailable') is not None, 'the archived format is not marked unavailable')
check('STATE: CAN STOP THE PIECE' in ' '.join(pst['prompts']),
      'the availability state is not printed in the prompt')

# ---- early work: the search layer is decided before the image
for t in ('Pinterest image pin', 'Pinterest video pin', 'Pinterest carousel pin',
          'Pinterest multi-page pin'):
    r = layer_prompts.prompts_for(t)
    check(bool(r.get('early')), '%s does not mark its search layer as early work' % t)
    check(any('STATE: EARLY WORK' in p for p in r['prompts']),
          '%s: the early-work state is not printed in the prompt' % t)

# ---- a plain type carries none of the three
dp = layer_prompts.prompts_for('design post')
check(dp.get('states') == [], 'the design post carries a state it should not: %r' % (dp.get('states'),))
check(dp.get('unavailable') is None, 'the design post is marked unavailable')

# ---- the stamp follows each of them
def piece(layer_type, **extra):
    p = {'pillar': '٠٢', 'topic': tid, 'shape': 'post', 'words': COPY,
         'platform': 'instagram', 'published': True, 'layer_type': layer_type}
    p.update(extra)
    return rooklib.dispatch('/api/piece', p)['stamp']

s1 = piece('Snapchat story ad')
check(s1['state'] == 'waiting on him' and s1['passed'] is False,
      'a piece with an unset budget is not waiting on him: %r' % (s1,))
check('Budget note' in (s1['open_line'] or ''), 'the stamp does not name the budget layer: %r' % (s1['open_line'],))
s2 = piece('Snapchat story ad', budget='300 a day for 7 days, approved by me')
check(s2['state'] == 'passed' and s2['passed'] is True,
      'a piece with the budget recorded is not passed: %r' % (s2,))
s3 = piece('Pinterest story pin')
check(s3['state'] == 'unavailable' and s3['passed'] is False,
      'a piece of an archived format is not unavailable: %r' % (s3,))
check('archiv' in (s3.get('unavailable_why') or '').lower() or 'gone' in (s3.get('unavailable_why') or '').lower(),
      'the unavailable state does not carry the reason: %r' % (s3.get('unavailable_why'),))
s4 = piece('design post')
check(s4['state'] == 'passed' and s4['passed'] is True, 'a plain piece is not passed: %r' % (s4,))

# ---- the pick carries the flags, so the screen can mark them before anything is opened
d = rooklib.dispatch('/api/layers', {'piece_type': 'design post'})
flags = {t['name']: t for t in d['types']}
check(len(flags) == 87, 'the pick holds %d types, not 87' % len(flags))
check(flags['Pinterest story pin']['unavailable'] is True, 'the pick does not mark the archived format')
check(flags['Snapchat story ad']['waits_on_him'] is True, 'the pick does not mark the budget types')
check(flags['Pinterest image pin']['early_work'] is True, 'the pick does not mark the early-work types')
check(flags['design post']['unavailable'] is False and flags['design post']['waits_on_him'] is False,
      'a plain type is flagged')

# ---- consent: the permission, not a courtesy, and unknown is not yes
wa = layer_prompts.prompts_for('WhatsApp text message')
check(wa.get('consent') is not None, 'the WhatsApp type carries no consent layer')
check(any('STATE: WAITING ON HIS CONSENT' in p for p in wa['prompts']),
      'the consent state is not printed in the prompt')
check(any('does not know' in p and 'assume either way' in p for p in wa['prompts']),
      'the consent prompt does not say the tool does not know')
for consent, want_state in (('', 'waiting on him'), ('unknown', 'waiting on him'), ('no', 'waiting on him'),
                            ('yes', 'passed')):
    st = piece('WhatsApp text message', **({'consent': consent} if consent else {}))
    check(st['state'] == want_state,
          'consent %r gave state %r, not %r' % (consent or 'unset', st['state'], want_state))
    check(st['consent_state'] == (consent or 'unknown'),
          'the stamp does not record the consent state: %r' % (st.get('consent_state'),))

# ---- capacity: a number about his day, printed with the sum, and not a pass or a fail
cap = [x for x in wa['states'] if x['state'] == 'reads his day']
check(bool(cap), 'the capacity layer is not marked as reading his day')
check(any('240' in p and '40 chats' in p for p in wa['prompts']),
      'the capacity prompt does not print the book\'s own sum')
check(any('does not invent the hours' in p for p in wa['prompts']),
      'the capacity prompt does not say the tool invents no hours')

# ---- frequency: the rule is printed and the engine says it does not enforce it
tg = layer_prompts.prompts_for('Telegram channel post')
check(tg.get('ok'), 'the Telegram channel post produced no prompts')
check(any('does not enforce it' in p for p in tg['prompts']),
      'the frequency rule is dropped silently rather than printed with its limit')

shutil.rmtree(data, ignore_errors=True)
if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('money waits on him, a gone format is unavailable, a search layer is early work, and the stamp follows all three')
