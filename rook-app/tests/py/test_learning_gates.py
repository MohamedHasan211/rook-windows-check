# -*- coding: utf-8 -*-
"""Learning from his edits, and the acceptance gates answered from the record.

Held here:
  * an edit is recorded as a diff: what was removed, what was added, and the words that moved;
  * one edit is not a rule: a proposal needs the words before and after, and it is an uncertain change
    that waits for his approval rather than taking effect;
  * a word he keeps cutting or keeps adding is called a pattern only from the third time;
  * the sixteen gates are answered one by one, each with its evidence, and a gate that has not been
    exercised says "not yet" instead of "met".
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['ROOK_DATA'] = tempfile.mkdtemp(prefix='rook-learn-')
sys.path.insert(0, os.path.join(ROOT, 'core'))
import gates  # noqa: E402
import learning  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


DRAFT = 'الناس بتوقف عن الكتابة\n\nوالأسبوع التاني هو اللي بيكسرهم\n\nابعتلي كلمة'
EDITED = 'الناس بتوقف عن الكتابة\n\nوالأسبوع التاني هو اللي بيكسرهم، مش الإيد\n\nابعتلي كلمة'

d = learning.diff(DRAFT, EDITED)
check(d['changes'] and any(c['change'] == 'added' for c in d['changes']),
      'the diff found no change: %r' % d['changes'])
check('الإيد' in d['added_words'] or 'مش' in d['added_words'],
      'the words he added are not in the diff: %r' % d['added_words'])
check(learning.diff(DRAFT, DRAFT)['same'] is True, 'the same text was reported as changed')

row = learning.record('pc-1', DRAFT, EDITED, 'الوصف مش دقيق')
check(row['reason'] == 'الوصف مش دقيق', 'his reason was not kept')
check(row['draft_sha'] != row['edited_sha'], 'the two versions have the same hash')
check(learning.state()['edits'] >= 1, 'the edit is not in the record')

# ---- one edit is not a rule: a proposal needs the words before and after
no = learning.propose('pc-1', DRAFT, EDITED, 'reason')
check(no['ok'] is False, 'an edit alone became a proposal')
check('before and after' in no['why'], 'the refusal does not say what is missing: %r' % no['why'])
yes = learning.propose('pc-1', DRAFT, EDITED, 'reason', path='seed/brand.json',
                       before='the old line', after='the new line')
check(yes['ok'], 'a proposal with both versions was refused: %r' % yes.get('why'))
check(yes['waits_for_him'] is True, 'a profile proposal did not wait for him')
check(yes['candidate']['risk'] == 'uncertain', 'a profile proposal was rated %r'
      % yes['candidate']['risk'])

# ---- a pattern needs three
for i in range(3):
    learning.record('pc-%d' % i, 'a b c', 'a b c دايماً', 'نفس التعديل')
rep = learning.state()['repeated']
check(any(w == 'دايماً' and n >= 3 for w, n in rep['added']),
      'a word he added three times was not called a pattern: %r' % rep)
check(learning.repeated([{'added_words': ['x'], 'removed_words': []}])['added'] == [],
      'one edit was called a pattern')

# ---- the gates, one by one, with their evidence
g = gates.report(deep=False)
check(len(g['gates']) == 16, 'the gate list holds %d gates, not 16' % len(g['gates']))
check([r['n'] for r in g['gates']] == list(range(1, 17)), 'the gates are not numbered 1 to 16')
check(all(r['evidence'] for r in g['gates']), 'a gate carries no evidence')
check(any(r['met'] == 'not yet' for r in g['gates']),
      'a gate that has not been exercised is not marked as such')
check(g['met'] + g['unmet'] + g['not_yet'] == 16, 'the counts do not add up to sixteen: %r' % g['line'])
check(g['gates'][12]['met'] is True, 'the gate on never publishing is not met')
check(g['gates'][0]['met'] is True, 'the gate on the format catalog is not met')

print('\n'.join(fails) if fails else
      'an edit is a diff with his reason, one edit is not a rule and a proposal waits for his approval, '
      'a pattern needs three, and the sixteen gates are answered one by one with their evidence and '
      '"not yet" where nothing has been exercised')
sys.exit(1 if fails else 0)
