# -*- coding: utf-8 -*-
"""The closing question the rule cannot read: the gate neither passes nor refuses it, it asks him,
records his answer with the line, and follows it. The stamp says who decided."""
import json, os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-askdec-')
os.environ['ROOK_DATA'] = data
import rooklib  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

rooklib.dispatch('/api/reading', {'strangers': '3', 'repeats': '2', 'date': '2026-12-15'})
PROOF = 'الرقم اللي وقف قدامي كان ١٣٠٠ على ٢٠٢٦-١٢-٠٦.'
tid = rooklib.pillars_data()['pillars'][0]['topics'][0]['id']

# ---- the tag question: the rule cannot read it, so it is his
TAG = 'كلنا عارفين النتيجة، صح؟'
cq = rooklib.closing_question(PROOF + ' ' + TAG)
check(cq['verdict'] == 'yours', 'the tag question was decided by the rule: %r' % (cq,))
check('judgement about intent' in cq['why'], 'it does not say why it is his: %r' % (cq['why'],))

# ---- the clear cases stay the rule's
for line, want in (('تقدر تبعت كلمة هدف في رسالة؟', 'ask'),
                   ('انت فاكر إن اللي بعته حد قراه؟', 'rhetorical')):
    got = rooklib.closing_question(PROOF + ' ' + line)
    check(got['verdict'] == want and got['decided_by'] == 'the rule',
          'the rule did not decide a clear case (%r): %r' % (want, got))

# ---- the draft check puts it in front of him, with the two answers, and follows his answer
d = rooklib.dispatch('/api/draft-check', {'pid': 'q1', 'draft': PROOF + ' ' + TAG, 'pillar': '٠٢',
                                          'platform': 'instagram', 'shape': 'post'})
row = {x['check']: x for x in d['rows']}['One ask, at the end']
check(row['verdict'] == 'you', 'the draft check did not hand the question to him: %r' % (row,))
check('asks the reader for something' in row['said'] and 'asserts' in row['said'],
      'the question he is asked is not the two-sided one: %r' % (row['said'],))
d_ask = rooklib.dispatch('/api/draft-check', {'pid': 'q1', 'draft': PROOF + ' ' + TAG, 'pillar': '٠٢',
                                              'platform': 'instagram', 'shape': 'post', 'ask': 'ask'})
check({x['check']: x for x in d_ask['rows']}['One ask, at the end']['verdict'] == 'pass',
      'his answer "an ask" did not pass the row')
d_rhet = rooklib.dispatch('/api/draft-check', {'pid': 'q1', 'draft': PROOF + ' ' + TAG, 'pillar': '٠٢',
                                               'platform': 'instagram', 'shape': 'post', 'ask': 'rhetorical'})
check({x['check']: x for x in d_rhet['rows']}['One ask, at the end']['verdict'] == 'fail',
      'his answer "it asserts" did not fail the row')

# ---- the gate: unanswered is not a pass and not a break, answered is followed, and the stamp says who
un = rooklib.dispatch('/api/piece', {'pillar': '٠٢', 'topic': tid, 'shape': 'post',
                                     'words': PROOF + ' ' + TAG, 'platform': 'instagram',
                                     'published': True})
rules = [b['rule'] for b in un['check']['breaks']]
check('out' not in rules, 'an unanswered closing question was refused by the rule: %r' % (rules,))
check('out' in [u['rule'] for u in un['check']['unchecked']],
      'an unanswered closing question was not named as unread')
check(un['stamp']['ask_decided_by'] == 'yours', 'the stamp does not say it is undecided: %r' % (un['stamp'],))
check(un['stamp']['passed'] is False, 'a piece with an unread rule is stamped as passing')

yes = rooklib.dispatch('/api/piece', {'pillar': '٠٢', 'topic': tid, 'shape': 'post',
                                      'words': PROOF + ' ' + TAG, 'platform': 'instagram',
                                      'published': True, 'ask': 'ask'})
check('out' not in [b['rule'] for b in yes['check']['breaks']], 'his answer "an ask" was refused')
check(yes['stamp']['ask_decided_by'] == 'you' and yes['stamp']['ask_verdict'] == 'ask',
      'the stamp does not record that he decided: %r' % (yes['stamp'],))
check(yes['stamp']['ask_line'] == TAG, 'the stamp does not carry the line he decided: %r' % (yes['stamp'],))
no = rooklib.dispatch('/api/piece', {'pillar': '٠٢', 'topic': tid, 'shape': 'post',
                                     'words': PROOF + ' ' + TAG, 'platform': 'instagram',
                                     'published': True, 'ask': 'rhetorical'})
check('out' in [b['rule'] for b in no['check']['breaks']], 'his answer "it asserts" was not refused')
check(no['stamp']['ask_decided_by'] == 'you', 'the stamp does not record that he decided')
check('as you read it' in ' '.join(b['line'] for b in no['check']['breaks'] if b['rule'] == 'out'),
      'the break does not say the reading was his')

# ---- the brief carries the limit in these words
sp = rooklib.content_spec('٠٢', None, 'instagram', None, 'eg_ar', 'post')
text = (sp.get('text') or '').replace('\n', ' ')
check('Known limit' in text, 'the brief carries no known limit')
check('opens by' in text and 'asserting' in text and 'refused' in text,
      'the brief does not say the rule refuses a question that opens by asserting')
check('carries a request or a want' in text,
      'the brief does not say the rule also decides the ask side on its own')
check('comes back to you' in text, 'the brief does not say the rest comes back to him')
check('كلنا عارفين النتيجة' in text, 'the brief does not name the tag question as the case the rule misses')
check('two buttons' in text, 'the brief does not say the undecided question comes back to him')


# ---- the request verb at the end of a question is not lost to its question mark
check(rooklib.closing_question('مش عايز تجرب؟')['verdict'] == 'ask',
      'the offer with the request at the end came back as %r' % (rooklib.closing_question('مش عايز تجرب؟'),))
check(rooklib.closing_question('تقدر تبعت؟')['verdict'] == 'ask',
      'a request at the end of a question was lost to the question mark: %r' % (rooklib.closing_question('تقدر تبعت؟'),))

# ---- an open question is not a pass, and the stamp names the line that is open
CLEAN = None
for cand in ('الرقم ١٣٠٠ على ٢٠٢٦-١٢-٠٦ كان أوضح. ' + TAG,
             'الرقم ١٣٠٠ كان أوضح في التقرير. ' + TAG,
             'التقرير بقى أوضح بعد ١٣٠٠. ' + TAG):
    c = rooklib.brand_check(cand, [], 'post', None)
    if not c['breaks']:
        CLEAN = cand
        break
check(CLEAN is not None, 'no clean text was found to test the open stamp')
if CLEAN:
    open_piece = rooklib.dispatch('/api/piece', {'pillar': '٠٢', 'topic': tid, 'shape': 'post',
                                                 'words': CLEAN, 'platform': 'instagram',
                                                 'published': True})
    check(open_piece['stamp']['passed'] is False,
          'a piece with an open question is stamped as passing: %r' % (open_piece['stamp'],))
    check(open_piece['stamp']['state'] == 'open question',
          'the stamp has no state for an open question: %r' % (open_piece['stamp'].get('state'),))
    check(open_piece['stamp']['open_line'] == TAG, 'the stamp does not name the open line')
    answered = rooklib.dispatch('/api/piece', {'pillar': '٠٢', 'topic': tid, 'shape': 'post',
                                               'words': CLEAN, 'platform': 'instagram',
                                               'published': True, 'ask': 'ask'})
    check(answered['stamp']['passed'] is True and answered['stamp']['state'] == 'passed',
          'a piece he answered is not stamped as passing: %r' % (answered['stamp'],))

# ---- the gate route follows his answer too, and does not re-decide the line
def gate(ask):
    return rooklib.dispatch('/api/gate', {'text': PROOF + ' ' + TAG, 'platform': 'instagram',
                                          'format': 'post', 'ask': ask})
def out_rows(g):
    return [r for r in g['rows'] if r['check'] == 'The copy: out']
def unread(g):
    # the row that names the rules the gate could not read, under whatever name it carries: it moved
    # from "another screen" to "an input the gate did not get" when the gate screen grew the inputs
    return [r for r in g['rows'] if 'input the gate did not get' in r['check']
            or 'another screen' in r['check']]
g1 = gate('')
check(not out_rows(g1), 'an unanswered closing question was refused by the gate route')
check(bool(unread(g1)) and 'out' in unread(g1)[0]['found'],
      'the gate route does not ask him about the closing line')
g2 = gate('ask')
check(not out_rows(g2), 'his answer "an ask" was refused on the gate path')
check(not (unread(g2) and 'out' in unread(g2)[0]['found']),
      'the gate route re-decided the line after he answered it as an ask')
g3 = gate('rhetorical')
check(bool(out_rows(g3)), 'his answer "it asserts" was not refused on the gate path')

shutil.rmtree(data, ignore_errors=True)
if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('an undecided closing question is his, recorded with the line, and the stamp says who decided')
