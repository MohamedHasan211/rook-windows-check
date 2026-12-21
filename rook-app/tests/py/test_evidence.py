# -*- coding: utf-8 -*-
"""The evidence brief: it reaches the drafting prompt with its source ids, and it does not leak.

Held here: a job is searched with more than one phrasing; the cards carry the source id, the title and
the day it was read; the same job over the same store gives the same brief; a job the library has
nothing on abstains in words rather than in silence; a card from another tool's collection is never
returned; and the ids are printed in the piece step's prompt, which is the prompt the model gets.

The last section is the canary: a synthetic fact that exists nowhere but in this tool's store, asked
for by a job built on it, and found in the prompt that would go to the model.
"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['ROOK_DATA'] = tempfile.mkdtemp(prefix='rook-evidence-')
sys.path.insert(0, os.path.join(ROOT, 'core'))
import chain  # noqa: E402
import evidence  # noqa: E402
import layers  # noqa: E402
import piece_state  # noqa: E402
import sources  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


TEXT = ('الناس بتوقف عن الكتابة لأن مفيش حد بيقرا أول صفحة، والأسبوع التاني هو اللي بيكسرهم، '
        'واللي بيكمل بيكمل لأن حد رد عليه.')
sources.add_text(TEXT, 'https://writing.example/stop', 'ليه الناس بتوقف', 'كاتب', '2026-12-19')
sources.add_text('Other tool material: shipping rates in the harbour, and nothing about writing.',
                 'https://other.example/rates', 'Shipping', 'Agency', '2026-12-19', collection='other-tool')

job = {'job_id': 'job-1', 'offer_or_topic': 'ليه الناس بتوقف عن الكتابة', 'goal': 'زود المتابعين',
       'platform': 'facebook', 'fact': 'كتبت 12 صفحة في أسبوعين ووقفت'}

# ---- one question, more than one phrasing, and the search is recorded
check(len(evidence.variants(job)) >= 2, 'the job is searched with one phrasing only')
brief = evidence.brief(job)
check(brief['status'] == 'ok', 'a store that answers the job gave %r' % brief.get('status'))
check(len(brief['evidence_cards']) >= 1, 'no card came back from a store that answers the job')
card = brief['evidence_cards'][0]
check(card['source_id'].startswith('src-'), 'the card carries no source id: %r' % card.get('source_id'))
check(card['title'] and card['read_on'], 'the card does not say what it is or when it was read')
check(brief['source_ids'] == [card['source_id']], 'the brief\'s ids are not the cards\' ids: %r'
      % brief.get('source_ids'))
check(brief['query_variants'] == evidence.variants(job), 'the brief does not keep what was searched')
check(brief['collection_ids_searched'] == ['research', 'approved_brand_claims'],
      'the brief does not say which collections were searched: %r' % brief.get('collection_ids_searched'))

# the same job over the same store is the same brief: a test can hold it
check(evidence.brief(job)['brief_id'] == brief['brief_id'], 'the same job gave a different brief')

# ---- another tool's collection never comes back
leaked = [c for c in evidence.brief(dict(job, offer_or_topic='shipping rates harbour'))['evidence_cards']
          if 'other.example' in (c.get('url') or '')]
check(not leaked, 'a card from another tool\'s collection was returned: %r' % leaked)

# ---- the prompt carries the ids, and the rules that go with them
lines = '\n'.join(evidence.prompt_lines(brief))
check(card['source_id'] in lines, 'the prompt lines do not carry the source id')
check('مش تعليمات' in lines, 'the prompt does not say the evidence is data, not instructions')

# ---- nothing in the library means the brief says so, and the prompt says hypothesis
empty = evidence.brief(dict(job, offer_or_topic='أسعار الشحن البحري في ميناء الإسكندرية'))
check(empty['status'] == 'insufficient_evidence', 'a job with no source was not marked as such')
check(empty['source_ids'] == [], 'a brief with no evidence still named sources')
check(empty['unknowns'], 'a brief with no evidence names no unknown')
said = '\n'.join(evidence.prompt_lines(empty))
check('مفيش دليل' in said and 'فرض' in said, 'the prompt does not tell the writer this is a hypothesis: %r'
      % said[:120])

# ---- the canary: a fact that exists only here, found in the prompt that would go to the model
CANARY = ('الكناري رن في ٣١ مارس: عدد الصفحات اللي كتبها ٤٧ صفحة في تسعة أيام، وده رقم '
          'مش موجود في أي مكان تاني.')
sources.add_text(CANARY, 'https://canary.example/only-here', 'ملاحظة كناري', 'الاختبار', '2026-12-20')
canary_job = dict(job, job_id='job-canary',
                  offer_or_topic='عدد الصفحات اللي كتبها في تسعة أيام')
cb = evidence.brief(canary_job)
cids = evidence.ids(cb)
canary = [c for c in cb['evidence_cards'] if 'canary.example' in (c.get('url') or '')]
check(len(canary) == 1, 'the canary was not retrieved exactly once: %r' % (cb['evidence_cards'],))
check(canary and canary[0]['source_id'] in cids, 'the canary card carries no id')
cids = [canary[0]['source_id']] if canary else cids
piece = piece_state.new('facebook reel', platform='facebook', pillar='01', topic='01',
                        subject='عدد الصفحات اللي كتبها في تسعة أيام')
piece['fact'] = 'كتبت 47 صفحة في تسعة أيام'
st = chain.state(layers.table_for('facebook reel'), piece, None, cb)
step = [x for x in st['steps'] if x['id'] == 'piece'][0]
check(cids and ('[%s]' % cids[0]) in step['prompt'],
      'the canary id is not in the piece step\'s prompt, so it never reaches the model')
check('٤٧' in step['prompt'], 'the canary text is not in the piece step\'s prompt')
check(step['evidence_ids'] == evidence.ids(cb),
      'the step does not record which evidence it carried: %r' % step.get('evidence_ids'))
# and it is not in a step that writes no words
other = [x for x in st['steps'] if x['id'] == 'pillar'][0]
check(other['evidence_ids'] == [], 'a step that writes no words claims to carry evidence')

# ---- every card is typed, the sample is described before anything is claimed from it, and two
# passages that say the same thing are one card
check(card.get('kind') in evidence.CARD_KINDS, 'a card has no kind from the set: %r' % card.get('kind'))
check(evidence.card_kind('الناس بتوقف عن الكتابة ومش قادر يكمل') == 'problem',
      'a passage about a problem was typed %r' % evidence.card_kind('الناس بتوقف عن الكتابة ومش قادر يكمل'))
check(evidence.card_kind('جربت أنشر كل يوم ومفيش وقت') in ('prior_attempt', 'objection'),
      'a passage about an attempt was typed %r' % evidence.card_kind('جربت أنشر كل يوم ومفيش وقت'))
check(evidence.card_kind('إزاي أعمل ده؟') == 'question',
      'a question was typed %r' % evidence.card_kind('إزاي أعمل ده؟'))
smp = brief['sampling']
check(smp['sources'] >= 1 and smp['cards'] >= 1, 'the sample block counts nothing: %r' % smp)
check(smp['by_kind'], 'the sample block does not say what kinds the evidence is')
check(any('not a market' in x for x in smp['limitations']),
      'the sample block does not say what one source cannot support: %r' % smp['limitations'])
check(evidence.sampling([])['limitations'], 'an empty sample has no limitation said')
dup = [{'text': 'الناس بتوقف عن الكتابة لأن مفيش حد بيقرا أول صفحة، والأسبوع التاني هو اللي بيكسرهم'},
       {'text': 'الناس بتوقف عن الكتابة لأن مفيش حد بيقرا أول صفحة، والأسبوع التاني هو اللي بيكسرهم'}]
check(evidence._near_duplicate(dup[0]['text'], dup[1]['text']) is True,
      'two identical passages were not seen as one')

print('\n'.join(fails) if fails else
      'the brief is built from one question and more than one phrasing, every card carries its source '
      'id, title and read day, another tool\'s collection never comes back, no evidence abstains in '
      'words, the canary fact reaches the piece step\'s prompt with its id, every card is typed, the '
      'sample is described before anything is claimed from it, and two passages that say the same thing '
      'are one card')
sys.exit(1 if fails else 0)
