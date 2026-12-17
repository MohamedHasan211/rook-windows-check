# -*- coding: utf-8 -*-
"""The brand police: a published post checked against the chapters, and nothing alerts until he says so.

He asked for it in his own words: Rook catches a post that breaks a brand rule and sends him the picture
with the rule it broke. Three things decide whether he trusts it, and this holds all three:

- a rule lives in the chapter, and an alert names the chapter version it checked;
- a rule this build cannot check is listed as not checkable yet, with the reason, never skipped;
- the dry run comes first: nothing alerts until he has accepted that rule.
And one thing it must never do: write to a platform. The last check in this file looks for a write path.
"""
import json, os, re, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-police-')
os.environ['ROOK_DATA'] = data
import brand_police as bp  # noqa: E402
import reader  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

KIT = json.load(open(os.path.join(ROOT, 'seed', 'brand.json'), encoding='utf-8'))
CHAPTERS = {'icp': 2, 'positioning': 2, 'plan': 2, 'tone': 0, 'messaging': 0}
BANNED = (KIT.get('banned') or {}).get('words') or []

# ---- every rule is listed, with whether this build can check it, and a reason when it cannot
rules = bp.rules(KIT, CHAPTERS)
ids = [r['id'] for r in rules]
check(len(ids) == len(set(ids)), 'a rule id appears twice')
checkable = [r for r in rules if r['status'] == 'checkable']
cannot = [r for r in rules if r['status'] != 'checkable']
check([r['id'] for r in checkable] == ['KIT-1', 'KIT-2', 'KIT-3', 'POS-5', 'POS-7', 'POS-3',
                                       'CH-3', 'CH-3b'],
      'the checkable list is not what this build can check: %r' % ([r['id'] for r in checkable],))
check(all((r.get('why') or '').strip() for r in cannot),
      'a rule that cannot be checked has no reason: %r' % ([r['id'] for r in cannot if not r.get('why')],))
check(all(r.get('version') for r in checkable),
      'a checkable rule does not carry the chapter version it checks against')
tone = [r for r in rules if r['id'] == 'TONE'][0]
check(tone['status'] != 'checkable' and 'tone chapter is empty' in tone['why'],
      'an empty chapter\u2019s rule is not reported as not checkable, or does not say why')

# ---- the checks fire on what they should, and stay quiet on a clean post
def v(text, platform='instagram'):
    return [x['rule'] for x in bp.check_post({'platform': platform, 'text': text}, KIT, CHAPTERS)]

check('KIT-1' in v('This is the %s way to sell.' % BANNED[0]), 'a banned word was not caught')
check('KIT-1' not in v('A clean line about a written goal and a number.'), 'a clean post was flagged')
check('KIT-2' in v('Guaranteed results in four weeks.'),
      'a promise written without its condition was not caught')
check('KIT-3' in v((KIT.get('tagline') or {}).get('text', 'a line') + '\nand the rest of the post'),
      'the tagline used as a title was not caught')
check('POS-5' in v('A training course for sales teams who want more.'), 'POS-5 did not catch an offer')
check('POS-7' in v('Book a diagnosis and we will start.'), 'POS-7 did not catch the diagnosis sold')
check('POS-3' in v('Our client results speak for themselves: a 40% increase in a quarter.'),
      'POS-3 did not catch a case study that does not exist')
check('CH-3' in v('خطة التدريب بتبدأ بهدف مكتوب', platform='x'), 'CH-3 did not catch Arabic on X')
check('CH-3b' in v('ليس التدريب هو الحل، بل الهدف المكتوب', platform='facebook'),
      'CH-3b did not catch Modern Standard in a hook')
check('CH-3b' not in v('مش عارف انت واقف فين، خلينا نكتب الهدف الأول', platform='facebook'),
      'CH-3b flagged Egyptian colloquial as Modern Standard')

# ---- the dry run over what the reader read: the picture, the rule, the version, the evidence
reader.record('instagram', 'the posts list', 'https://instagram.com/his-account', posts=[
    {'url': 'https://instagram.com/p/one', 'text': 'Book a diagnosis today, and a training session free.',
     'image': 'https://cdn.example/p/one.jpg', 'at': '2026-12-17 10:00'},
    {'url': 'https://instagram.com/p/two', 'text': 'A clean line about a written goal.',
     'image': 'https://cdn.example/p/two.jpg', 'at': '2026-12-16 10:00'}])
run = bp.dry_run(KIT, CHAPTERS)
check(run['count'] == 2, 'the dry run did not find the two posts the reader read: %r' % (run['count'],))
check(run['violations'] >= 2, 'the dry run found no violation in a post that sells the diagnosis')
first = [r for r in run['posts'] if 'diagnosis' in (r['post']['text'] or '')][0]
check(first['post']['image'].endswith('one.jpg'), 'the dry run does not carry the post\u2019s picture')
check(any(x['rule'] == 'POS-7' and x['evidence'] for x in first['violations']),
      'a violation carries no evidence')
check(all(not r['would_alert'] for r in run['posts']),
      'something would alert before he has accepted a rule')

# ---- accepting a rule is what lets it alert, and rejecting it takes that back
bp.accept('POS-7', True)
run2 = bp.dry_run(KIT, CHAPTERS)
check([r['would_alert'] for r in run2['posts'] if 'diagnosis' in (r['post']['text'] or '')] == [True],
      'an accepted rule does not alert on a post that breaks it')
bp.accept('POS-7', False)
run3 = bp.dry_run(KIT, CHAPTERS)
check(all(not r['would_alert'] for r in run3['posts']), 'a rejected rule still alerts')
check('POS-7' not in run3['accepted'], 'a rejected rule is still in the accepted list')

# ---- the caps: one alert per post, three a day, nothing in the night
check(bp.alert_allowed('2026-12-17 15:00')['ok'] is True, 'an ordinary hour was refused')
check(bp.alert_allowed('2026-12-17 23:30')['ok'] is False, 'an alert was allowed at 23:30')
check(bp.alert_allowed('2026-12-17 03:00')['ok'] is False, 'an alert was allowed at 03:00')
d = bp._read(); d['sent'] = [{'post': 'pc-one', 'at': '2026-12-17 10:00'}]; bp._write(d)
check(bp.alert_allowed('2026-12-17 15:00', 'pc-one')['ok'] is False,
      'the same post was allowed to alert twice')
d = bp._read(); d['sent'] = [{'post': 'a', 'at': '2026-12-17 09:00'},
                             {'post': 'b', 'at': '2026-12-17 11:00'},
                             {'post': 'c', 'at': '2026-12-17 13:00'}]; bp._write(d)
check(bp.alert_allowed('2026-12-17 15:00', 'dd')['ok'] is False,
      'a fourth alert was allowed on the same day')
check(bp.alert_allowed('2026-12-18 09:00', 'dd')['ok'] is True, 'the next day was still capped')

# ---- nothing writes to a platform: the only typing in the tree is the sign-in form
CORE = os.path.join(ROOT, 'core')
WRITE = re.compile(r'\b(createPost|publishPost|deletePost|editPost|replyTo|sendMessage|'
                   r'post_status|upload_media|media_publish|delete_media)\b')
offenders = []
for name in sorted(os.listdir(CORE)):
    if not name.endswith('.py'):
        continue
    with open(os.path.join(CORE, name), encoding='utf-8') as f:
        lines = f.read().split('\n')
    for i, line in enumerate(lines):
        if not WRITE.search(line):
            continue
        # a message to him on Telegram is not a write to one of his platforms: that path carries the
        # daily digest, and it goes to his own bot
        if 'tg_call' in line or 'send_digest' in line:
            continue
        offenders.append('%s:%d' % (name, i + 1))
check(not offenders, 'a module can write to a platform: %r' % (offenders,))
main = open(os.path.join(ROOT, 'main.js'), encoding='utf-8').read()
check(not WRITE.search(main), 'the window can write to a platform')
check('readPostsInPage' in main and 'read only' in main,
      'the post reader is not marked read only, or does not exist')
# the one typing path is the sign-in form, and it is the sign-in module
signin = open(os.path.join(ROOT, 'signin.js'), encoding='utf-8').read()
check('fillAndSubmit' in signin, 'the sign-in module no longer holds the only typing path')

if fails:
    print('\n'.join(fails[:20]))
    print('%d of the brand police checks failed' % len(fails))
    sys.exit(1)
print('the brand police lists %d rules, %d of them checkable against the chapters with the version '
      'each alert names and %d marked not checkable yet with the reason; the dry run carries the post, '
      'its picture, the rule and the evidence; nothing alerts until he accepts that rule; the caps hold; '
      'and no code path writes to a platform'
      % (len(rules), len(checkable), len(cannot)))
