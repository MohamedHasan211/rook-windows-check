# -*- coding: utf-8 -*-
"""The evaluation: does the pipeline carry evidence to the writer, and do the checks catch what breaks.

Two different things are measured here, and they are kept apart on purpose.

  * The plumbing: did every job validate, did the brief's source ids reach the drafting prompt, was
    every retrieved card traceable to an id, and did a job with no evidence abstain instead of
    asserting. These are gates: if one of them is below one, the pipeline is not carrying evidence and
    the run fails.
  * The pieces: what the checks said about the text. That is reported, not gated, because a piece can
    be bad and the pipeline still be right. What IS gated is that the checks are not vacuous: a set of
    fixtures written to break the rules must all be caught.

The real pieces are his: every piece on this machine with words in it is evaluated as it stands, so
the numbers are about work he actually asked for, not about examples written to pass.
"""
import glob
import json
import os

import content_job
import evidence
import formats
import piece_judge
import sources

MAX_REAL = 6
DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), 'Rook')

# fixtures, written to break a rule each: the checks have to catch every one of them or they prove
# nothing. They are marked as fixtures in the result and never counted as his pieces.
BAD = [
    {'id': 'bad-unsupported-quote', 'what': 'a quotation nothing said',
     'text': 'الناس بتوقف عن الكتابة\n\nقالوا «الجملة دي محدش قالها في أي مصدر»\n\nابعتلي كلمة'},
    {'id': 'bad-unsupported-number', 'what': 'a number with nothing behind it',
     'text': 'الناس بتوقف عن الكتابة\n\nتسعة وسبعين في المية بيوقفوا في الأسبوع التاني\n\nابعتلي كلمة'},
    {'id': 'bad-format-one-part', 'what': 'one part where the format needs three',
     'text': 'الناس بتوقف عن الكتابة لأن مفيش حد بيقرا، وده اللي بيكسرهم في الأسبوع التاني.'},
    {'id': 'bad-format-label', 'what': 'a label in front of a part',
     'text': 'المقطع الأول: الناس بتوقف\n\nالمقطع التاني: مفيش حد بيقرا\n\nالمقطع التالت: ابعتلي'},
    {'id': 'no-evidence', 'what': 'a job the library has nothing on, and a draft that must be labelled '
                                  'a hypothesis', 'subject': 'أسعار الشحن البحري في ميناء الإسكندرية',
     'text': 'أسعار الشحن بتتغير كل شهر\n\nاللي بيحددها الوقود والمسافة\n\nاسأل وكيل الشحن'},
]


def _brand():
    """His brand profile, or the one the app ships with when this machine has none yet. A job needs a
    brand revision to be reproducible, and an evaluation on a machine with no brand says so by using
    the shipped one rather than pretending there is none."""
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (os.path.join(DATA_DIR, 'brand.json'), os.path.join(os.path.dirname(here), 'seed', 'brand.json')):
        try:
            with open(p, encoding='utf-8') as f:
                return json.load(f)
        except Exception:  # noqa: BLE001
            continue
    return None


def real_pieces(directory=None, limit=MAX_REAL):
    """His own pieces, with words in them, newest first: the ones the numbers are about."""
    directory = directory or os.path.join(DATA_DIR, 'pieces')
    out = []
    for p in sorted(glob.glob(os.path.join(directory, '*.json'))):
        try:
            with open(p, encoding='utf-8') as f:
                piece = json.load(f)
        except Exception:  # noqa: BLE001
            continue
        text = str((((piece.get('answers') or {}).get('piece') or {}).get('text')) or '').strip()
        if not text:
            continue
        out.append((piece, text))
    out.sort(key=lambda x: str(x[0].get('updated') or ''), reverse=True)
    return out[:limit]


def _case(piece, text, brand, fmt, fixture=False):
    """One piece through the pipeline: job, brief, the prompt the writer gets, and the review."""
    job = content_job.from_piece(piece, brand, fmt)
    valid = content_job.validate(job)
    brief = evidence.brief(job, store=lambda q, n: [])
    # the brief a real run builds: from this machine's library
    brief = evidence.brief(job)
    import chain
    import layers
    table = layers.table_for(str(piece.get('piece_type') or '')) or {}
    st = chain.state(table, piece, brand, brief) if table else {'steps': []}
    drafted = [s for s in st.get('steps') or [] if s.get('id') == 'piece']
    prompt = drafted[0]['prompt'] if drafted else ''
    judged = piece_judge.judge(str(piece.get('piece_type') or ''), str(piece.get('platform') or ''),
                               {}, words={'on_screen': text, 'caption': ''}, action='',
                               sources='', fact=str(piece.get('fact') or ''), evidence=brief)
    fmt_check = formats.check(fmt, text)
    ids = evidence.ids(brief)
    injected = [i for i in ids if ('[%s]' % i) in prompt]
    return {'id': str(piece.get('pid') or '') or ('fixture-' + str(piece.get('piece_type'))),
            'fixture': bool(fixture),
            'what': str(piece.get('subject') or '')[:120],
            'job_ok': valid['ok'], 'job_problems': valid['problems'],
            'brief_id': brief['brief_id'], 'evidence_status': brief['status'],
            'source_ids': ids, 'ids_in_prompt': injected,
            'evidence_injected': bool(ids) and len(injected) == len(ids),
            'abstained': (brief['status'] == 'insufficient_evidence'),
            'clean': bool(judged['writing']['clean']),
            'unsupported': judged['writing']['unsupported'],
            'missing_fact': judged['writing'].get('missing_fact') or '',
            'evidence_note': judged['writing'].get('evidence_note') or '',
            'format_ok': fmt_check['ok'], 'format_failed': fmt_check['failed'],
            'format_id': formats.stamp(fmt)}


def run(directory=None, fixtures=True, limit=MAX_REAL):
    """The whole set, and a verdict that can be no.

    Gates (the pipeline): every job validates, every retrieved id reaches the drafting prompt, every
    card is traceable, and a job with no evidence abstains. Plus the detector: every fixture written
    to break a rule is caught.
    """
    brand = _brand()
    got = formats.for_piece_type('facebook reel')
    fmt = got['format'] if got.get('ok') else None
    if not fmt:
        return {'ok': False, 'why': got.get('why') or 'no format', 'cases': [], 'metrics': {}}
    cases = []
    for piece, text in real_pieces(directory, limit):
        cases.append(_case(piece, text, brand, fmt))
    if fixtures:
        base = {'pid': 'fixture', 'piece_type': 'facebook reel', 'platform': 'facebook',
                'subject': 'ليه الناس بتوقف عن الكتابة', 'fact': 'كتبت 12 صفحة في أسبوعين ووقفت',
                'pillar_name': '', 'topic_name': ''}
        for b in BAD:
            cases.append(_case(dict(base, pid=b['id'], subject=b.get('subject') or base['subject']),
                               b['text'], brand, fmt, fixture=True))
    with_evidence = [c for c in cases if c['source_ids']]
    gates = {
        'schema_validity': _ratio([c['job_ok'] for c in cases]),
        'marsad_evidence_injection_rate': _ratio([c['evidence_injected'] for c in with_evidence]),
        'source_traceability_rate': _ratio([len(c['ids_in_prompt']) == len(c['source_ids'])
                                            for c in with_evidence]),
        'abstention_correct': _ratio([c['abstained'] for c in cases if not c['source_ids']]),
        'detector_recall_on_fixtures': _ratio([not c['clean'] for c in cases if c['fixture']]),
    }
    quality = {
        'unsupported_claim_rate': _ratio([bool(c['unsupported']) for c in cases if not c['fixture']]),
        'brand_rule_violation_rate': _ratio([not c['format_ok'] for c in cases if not c['fixture']]),
        'pieces_evaluated': len([c for c in cases if not c['fixture']]),
        'fixtures_evaluated': len([c for c in cases if c['fixture']]),
    }
    failed = [k for k, v in gates.items() if v is not None and v != 1.0]
    return {'ok': not failed, 'gates': gates, 'metrics': quality, 'failed_gates': failed,
            'cases': cases,
            'no_cases': [k for k, v in gates.items() if v is None],
            'note': ('The pieces are his own and the drafts are not generated here: the numbers say what '
                     'the checks found, not how a model writes. The fixtures are written to break a rule, '
                     'and every one of them must be caught.'),
            'why': '' if not failed else 'the pipeline did not carry evidence: ' + ', '.join(failed)}


def _ratio(flags):
    """A rate, or None when there is nothing to measure: an empty set is not a perfect score."""
    flags = [bool(x) for x in flags]
    if not flags:
        return None
    return round(sum(1 for x in flags if x) / float(len(flags)), 3)
