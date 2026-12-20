# -*- coding: utf-8 -*-
"""The draft check: true or false from the text, a sentence that says what to change, and a line
for what it cannot check instead of a score."""
import os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-draft-')
os.environ['ROOK_DATA'] = data
import rooklib  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

# a record with numbers, so the brief names a proof number
rooklib.dispatch('/api/reading', {'strangers': '3', 'repeats': '2', 'date': '2026-12-15'})
rooklib.log_event(kind='piece', pid='d1', pillar='٠٢', topic='', platform='instagram',
                  published=True, ts='2026-12-10 10:00')
rooklib.log_event(kind='piece_reading', pid='d1', platform='instagram', reach=1300,
                  source='https://www.instagram.com/p/d1/', date='2026-12-12')

bad = ('راكزا هي أفضل منصة في مصر #تدريب ' + 'كلمة ' * 130)
r = rooklib.check_draft('d1', bad, '٠٢', None, 'instagram', None)
check(r.get('ok') is True, 'the check did not run: %r' % (r.get('why'),))
rows = {x['check']: x for x in r['rows']}
for name in ('The hook is in the first eight words', 'Inside the word cap', 'No hashtag',
             "None of the brand's banned words", 'The proof number is the one he was given'):
    check(rows.get(name, {}).get('verdict') == 'fail', 'a bad draft did not fail %r: %r' % (name, rows.get(name)))
check('cut' in rows['Inside the word cap']['said'], 'the cap sentence does not say what to change')
check('take every hashtag out' in rows['No hashtag']['said'], 'the hashtag sentence does not say what to change')
check('أفضل' in rows["None of the brand's banned words"]['said'], 'the banned-word sentence does not name the word')
check(rows['One idea only']['verdict'] == 'cannot', 'the idea count was scored instead of named as uncheckable')
check(r['failed'] >= 5, 'the count of failures is wrong: %r' % (r['failed'],))

good = 'بتكتب هدفك قبل التمرين ولا بعده؟ الرقم اللي وقف قدامي كان 1300 على 2026-12-06، وهو اللي خلاني أقسّم الأسبوع. تقدر تجربها النهاردة وتقولي عملت إيه؟'
g = rooklib.check_draft('d1', good, '٠٢', None, 'instagram', None)
grows = {x['check']: x for x in g['rows']}
check(grows['Inside the word cap']['verdict'] == 'pass', 'a short draft failed the cap')
check(grows['No hashtag']['verdict'] == 'pass', 'a draft with no hashtag was refused')
check(grows['The proof number is the one he was given']['verdict'] == 'pass', 'the number from the brief was not recognised')
check(grows['One ask, at the end']['verdict'] == 'pass', 'one question at the end was not recognised as the ask')

# a changed number is caught
changed = 'بتكتب هدفك قبل التمرين؟ الرقم اللي وقف قدامي كان 900 على 2026-12-06. تقدر تجربها النهاردة؟'
c = rooklib.check_draft('d1', changed, '٠٢', None, 'instagram', None)
crows = {x['check']: x for x in c['rows']}
check(crows['The proof number is the one he was given']['verdict'] == 'fail', 'a changed number passed')
check('1,300' in crows['The proof number is the one he was given']['said'], 'the sentence does not name the number from the brief')

# the result stays on the record, and the next check knows the one before it
last = rooklib.last_draft_check('d1')
check(last is not None and last.get('pid') == 'd1', 'the check was not kept on the piece')
again = rooklib.check_draft('d1', good, '٠٢', None, 'instagram', None)
check(again.get('previous') is not None, 'the second check does not know the first one')
shutil.rmtree(data, ignore_errors=True)

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the draft check is true or false from the text, says what to change, and keeps its result')
