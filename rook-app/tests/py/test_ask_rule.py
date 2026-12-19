# -*- coding: utf-8 -*-
"""The ask rule, both directions: a real Egyptian ask at the end passes the gate, and a rhetorical
closer is refused even when it carries a request word inside a longer word («برد» is not «رد»).
The brief prints the same rule with the same examples, so a piece written as told cannot fail it."""
import os, re, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-ask-')
os.environ['ROOK_DATA'] = data
import rooklib  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

rooklib.dispatch('/api/reading', {'strangers': '3', 'repeats': '2', 'date': '2026-12-15'})
rooklib.log_event(kind='piece', pid='a1', pillar='٠٢', topic='', platform='instagram',
                  published=True, ts='2026-12-10 10:00')
rooklib.log_event(kind='piece_reading', pid='a1', platform='instagram', reach=1300,
                  source='https://www.instagram.com/p/a1/', date='2026-12-12')

PROOF = 'الرقم اللي وقف قدامي كان ١٣٠٠ على ٢٠٢٦-١٢-٠٦.'

# ---- twenty-four sentences as a person types them. The eight marked (his) are the reviewer's,
# word for word, four that were refused and four that passed. The rest are mine, written the same
# way, and they are here so the rule is not proved on its own examples.
ASKS = [
    'ازاي أقيس اللي بعمله؟',                                  # his
    'هل ينفع تبعتلي التفاصيل؟',                                # his
    'طب ابعتلي اللينك؟',                                      # his
    'ممكن تشرحلي الفكرة ببساطة؟',                              # his
    'نفسك تعرف إزاي تقيس اللي بتعمله؟',
    'عايز الطريقة كاملة؟',
    'قولي إنت بتعمل إيه لما الرقم يقل؟',
    'ابعتلي اسم الكتاب اللي بتتكلم عنه.',
    'لو عايز تعرف أكتر اكتب كلمة هدف في الكومنت.',
    'تحب أبعتهولك على الواتساب؟',
    'ينفع تقولي إزاي بتختار الموضوع؟',
    'مين اللي قالك الطريقة دي؟',
    'فين بتلاقي وقت تكتب فيه؟',
    'كام مرة جربت تبدأ من غير خطة؟',
    'انت جربت الطريقة دي؟',
]
RHET = [
    'انت فاكر إن اللي بعته حد قراه؟',                          # his
    'إنت متأكد إنك بعت الحاجة الصح؟',                          # his
    'هو انت لو بعت الكلام ده هيتغير حاجة؟',                    # his
    'مش ده اللي نفسك فيه؟',                                    # his
    'مش كله بيقول إن السوق واقف؟',
    'ما احنا كلنا عارفين النتيجة؟',
    'إنت شايف إن ده كفاية؟',
    'فاكر إن الشغل هيخلص لوحده؟',
    'مفيش حد بيبدأ من غير خطة؟',
    'هو مش المفروض إننا نبدأ من الأول؟',
]
for a in ASKS:
    kind = rooklib.ask_kind(a)
    check(kind == 'ask', 'a real ask was not read as an ask (%s): %r' % (kind, a))
    out = [b for b in rooklib.brand_check(PROOF + ' ' + a, [], 'post', None)['breaks'] if b['rule'] == 'out']
    check(not out, 'the gate refused a real ask as a rhetorical question: %r -> %r' % (a, out))
for r in RHET:
    kind = rooklib.ask_kind(r)
    check(kind == 'rhetorical', 'a rhetorical closer was not read as rhetorical (%s): %r' % (kind, r))
    out = [b for b in rooklib.brand_check(PROOF + ' ' + r, [], 'post', None)['breaks'] if b['rule'] == 'out']
    check(bool(out), 'a rhetorical question at the end passed the gate: %r' % (r,))
# and one case that fails if any of the twenty-four moves to the wrong side
wrong = [x for x in ASKS if rooklib.ask_kind(x) != 'ask'] + \
        [x for x in RHET if rooklib.ask_kind(x) != 'rhetorical']
check(not wrong, 'these sentences moved to the wrong side: %r' % (wrong,))
# the offer is an ask even though it opens by negating
check(rooklib.ask_kind('مش عايز تجرب بنفسك؟') == 'ask', 'an offer was refused as rhetorical')

# ---- the substring that was wrong in both directions
# «برد» must not match «رد» inside it: the token is one word and its roots are its own
check('رد' not in rooklib._ask_roots('برد'),
      '«برد» still yields «رد» as a root, so a word list can pass it again')
check(rooklib._ask_features('الموضوع كله برد؟')['request'] is False,
      '«برد» was read as a request because it carries «رد»')
check(rooklib.ask_kind('ابعت رد') == 'ask', 'a bare request to reply was not read as an ask')

# ---- the draft check reads the same rule as the gate
d = rooklib.check_draft('a1', PROOF + ' ' + RHET[1], '٠٢', None, 'instagram', 'post')
row = {x['check']: x for x in d['rows']}['One ask, at the end']
check(row['verdict'] == 'fail', 'the draft check passed a rhetorical closer: %r' % (row,))
check('rhetorical' in row['said'], 'the draft check does not say why it failed: %r' % (row,))
# a real ask with positive evidence passes the row; one the rule cannot read comes back to him as
# his, and is never refused
d2 = rooklib.check_draft('a1', PROOF + ' ' + ASKS[0], '٠٢', None, 'instagram', 'post')
row2 = {x['check']: x for x in d2['rows']}['One ask, at the end']
check(row2['verdict'] in ('pass', 'you'),
      'the draft check refused a real ask instead of reading it or handing it to him: %r' % (row2,))
d3 = rooklib.check_draft('a1', PROOF + ' تقدر تبعت كلمة هدف في رسالة؟', '٠٢', None, 'instagram', 'post')
row3 = {x['check']: x for x in d3['rows']}['One ask, at the end']
check(row3['verdict'] == 'pass', 'an ask with a request in it was not passed: %r' % (row3,))

# ---- the brief prints the same rule, and its own examples behave as it says
sp = rooklib.content_spec('٠٢', None, 'instagram', None, 'eg_ar', 'post')
text = sp.get('text') or ''
for ex in rooklib.ASK_EXAMPLES:
    check(ex in text, 'the brief does not print an ask example it calls an ask: %r' % (ex,))
for ex in rooklib.RHET_EXAMPLES:
    check(ex in text, 'the brief does not print a rhetorical example it calls rhetorical: %r' % (ex,))
check('asks them for something' in text, 'the brief never states what makes the last sentence an ask')
check('Known limit' in text, 'the brief does not carry the known limit of the ask rule')
check('put to the' in text.replace('\n', ' ') and 'reader and asks them for something' in text.replace('\n', ' '),
      'the brief never says the ask is put to the reader')

# every example the brief prints behaves the way the brief says, through the gate
for ex in rooklib.ASK_EXAMPLES:
    out = [b for b in rooklib.brand_check(PROOF + ' ' + ex, [], 'post', None)['breaks'] if b['rule'] == 'out']
    check(not out, 'the brief calls %r an ask and the gate refuses it' % (ex,))
for ex in rooklib.RHET_EXAMPLES:
    out = [b for b in rooklib.brand_check(PROOF + ' ' + ex, [], 'post', None)['breaks'] if b['rule'] == 'out']
    check(bool(out), 'the brief calls %r rhetorical and the gate lets it through' % (ex,))

# the old word list is gone: no list of request words is printed as the rule any more
check('request word from the list' not in text, 'the brief still states the old word-list rule')
check(not hasattr(rooklib, 'ASK_MARKERS'), 'the old substring word list is still in the core')

shutil.rmtree(data, ignore_errors=True)
if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the ask rule holds in both directions, and the brief prints the rule the gate uses')
