# -*- coding: utf-8 -*-
"""The review: every check this build can run, and one line that names the first thing wrong.

Held here:
  * the format's rules, the brand kit's rules, the evidence and the fact, and repetition against what
    he has published all run in one pass;
  * each finding says which rule, what it found, and where;
  * the first line names a failure before a warning, and a piece with nothing wrong says so;
  * a piece that repeats one of his own pieces is flagged with that piece, not rewritten;
  * a piece that does not carry the fact it was written on fails, and the fact is named.
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['ROOK_DATA'] = tempfile.mkdtemp(prefix='rook-review-')
sys.path.insert(0, os.path.join(ROOT, 'core'))
import formats  # noqa: E402
import review  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


BRAND = json.load(open(os.path.join(ROOT, 'seed', 'brand.json'), encoding='utf-8'))
FMT = formats.get('facebook_text_post')['format']
BRIEF = {'status': 'ok', 'source_ids': ['src-1'],
         'evidence_cards': [{'source_id': 'src-1',
                             'text': 'الناس بتوقف عن الكتابة لأن مفيش حد بيقرا أول صفحة، والأسبوع التاني '
                                     'هو اللي بيكسرهم، واللي بيكمل بيكمل لأن حد رد عليه في أول يوم.'}]}
FACT = 'كتبت 12 صفحة في أسبوعين ووقفت'
GOOD = ('الناس بتوقف عن الكتابة لأن مفيش حد بيقرا أول صفحة، والأسبوع التاني هو اللي بيكسرهم، '
        'واللي بيكمل بيكمل لأن حد رد عليه في أول يوم. أنا كتبت 12 صفحة في أسبوعين ووقفت، '
        'واللي وقف مش الإيد، اللي وقف إن مفيش حد شاف. لو ده حصل معاك، ابعتلي كلمة.')

r = review.review(GOOD, {'platform': 'facebook', 'format_id': 'facebook_text_post@1.0'}, BRIEF, BRAND,
                  FMT, fact=FACT)
check(r['ok'], 'a piece that follows the rules failed the review: %r'
      % [c for c in r['failed']])
check(r['evidence_ids'] == ['src-1'], 'the review did not carry the evidence ids: %r' % r['evidence_ids'])
check(any(c['id'] == 'fmt-words' for c in r['checks']), 'the format rules did not run')
check(r['line'].startswith('مفيش'), 'a clean piece does not say so: %r' % r['line'])

# ---- a banned word from the kit is found, with the word
bad = GOOD.replace('ابعتلي كلمة', 'أفضل تدريب احترافي')
r2 = review.review(bad, {'platform': 'facebook'}, BRIEF, BRAND, FMT, fact=FACT)
check(r2['ok'] is False, 'a piece with a banned word passed')
check(any(c['id'] == 'KIT-1' for c in r2['failed']), 'the banned word was not found: %r' % r2['failed'])
check(any('أفضل' in (c['said'] or '') or 'احترافي' in (c['said'] or '') for c in r2['failed']),
      'the finding does not show the word it found')

# ---- an unsupported quotation is named, and it is the first thing said
quoted = GOOD.replace('ابعتلي كلمة', 'قالوا «الجملة دي محدش قالها في أي مصدر» وده اللي بيفرق')
r3 = review.review(quoted, {'platform': 'facebook'}, BRIEF, BRAND, FMT, fact=FACT)
check(r3['ok'] is False, 'a quotation nothing said passed')
check(any(u['kind'] == 'quotation' for u in r3['unsupported']),
      'the unsupported quotation was not named: %r' % r3['unsupported'])
check('مش مسنود' in r3['line'] or 'traces' in r3['line'], 'the line does not name the unsupported part')

# ---- a piece that does not carry the fact fails, and the fact is named
nofact = ('الناس بتوقف عن الكتابة لأن مفيش حد بيقرا أول صفحة، والأسبوع التاني هو اللي بيكسرهم، '
          'واللي بيكمل بيكمل لأن حد رد عليه في أول يوم، وده اللي بيفرق فعلاً في الشغل. '
          'لو ده حصل معاك ابعتلي كلمة، وأنا هقرا اللي كتبته.')
r4 = review.review(nofact, {'platform': 'facebook'}, BRIEF, BRAND, FMT, fact=FACT)
check(r4['ok'] is False, 'a piece that ignores the fact passed')
check(any(u['kind'] == 'fact' for u in r4['unsupported']), 'the missing fact was not named')

# ---- repetition against his own published pieces, flagged with the piece
prev = [{'text': GOOD, 'ts': '2026-12-19 10:00', 'title': 'the piece from yesterday'}]
r5 = review.review(GOOD, {'platform': 'facebook'}, BRIEF, BRAND, FMT, fact=FACT, previous=prev)
check(r5['duplicates'] and r5['duplicates'][0]['title'] == 'the piece from yesterday',
      'a piece that repeats one of his own was not flagged: %r' % r5['duplicates'])
check(r5['duplicates'][0]['overlap'] > 0.9, 'the overlap with an identical piece is %r'
      % r5['duplicates'][0]['overlap'])
fresh = review.review(GOOD, {'platform': 'facebook'}, BRIEF, BRAND, FMT, fact=FACT, previous=[])
check(fresh['duplicates'] == [], 'a fresh piece was called a duplicate')

# ---- the report counts by state and keeps the lines
rep = review.report(r2)
check(rep['counts'].get('fail'), 'the report counts no failure')
check(rep['line'] and rep['ok'] is False, 'the report has no line or says it passed')

print('\n'.join(fails) if fails else
      'the format, the brand kit, the evidence, the fact and repetition all run in one pass, each '
      'finding names its rule and its evidence, the first line names a failure before a warning, a '
      'repeated piece is flagged with the piece it repeats, and a piece that ignores its fact fails')
sys.exit(1 if fails else 0)
