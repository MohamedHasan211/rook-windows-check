# -*- coding: utf-8 -*-
"""One job, written before the first call and kept after the last one.

Held here: the job carries the brand revision, the format and its version, the deliverables and the
approval mode; a job missing any of them is refused by name; a stage writes its state on the job and a
line in the trace; the trace is append-only, so a second run cannot rewrite what the first one did;
and his verdict is kept with his reason.
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['ROOK_DATA'] = tempfile.mkdtemp(prefix='rook-job-')
sys.path.insert(0, os.path.join(ROOT, 'core'))
import content_job  # noqa: E402
import formats  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


BRAND = {'identity': {'name_latin': 'Owner'}, 'source': {'version': '1.0'}}
fmt = formats.for_piece_type('facebook reel')
check(fmt['ok'], 'the reel has no format in the catalog: %s' % fmt.get('why'))
fmt = fmt['format'] if fmt['ok'] else {}

piece = {'pid': 'pc-job-1', 'platform': 'facebook', 'subject': 'ليه الناس بتوقف عن الكتابة',
         'aim': 'زود المتابعين', 'fact': 'كتبت 12 صفحة في أسبوعين ووقفت', 'kit': 'owner-kit',
         'pillar_name': 'الكتابة', 'topic_name': 'الاستمرارية'}
job = content_job.from_piece(piece, BRAND, fmt)

# ---- the job is the spec's job
check(job['schema_version'] == '1.0', 'the job carries no schema version')
check(job['brand_version'] and len(job['brand_version']) == 12,
      'the job carries no brand revision: %r' % job.get('brand_version'))
check(job['format_id'] == 'facebook_reel@1.0', 'the job names the format without its version: %r'
      % job.get('format_id'))
check(job['deliverables'] == ['script', 'caption'], 'the deliverables are %r' % (job.get('deliverables'),))
check(job['approval_mode'] == 'draft_only', 'the job is not set to draft only: %r' % job.get('approval_mode'))
check(job['offer_or_topic'] == piece['subject'], 'the job lost the subject')
check(job['fact'] == piece['fact'], 'the job lost the fact the piece is built on')
check(content_job.validate(job)['ok'], 'a job that has everything was refused: %r'
      % content_job.validate(job)['problems'])

# the same piece and the same brand give the same job, so a run can be repeated
again = content_job.from_piece(piece, BRAND, fmt)
check(again['job_id'] == job['job_id'] and again['brand_version'] == job['brand_version'],
      'the same piece gave a different job')

# ---- a job missing anything the spec requires is refused, by name
for key, why in (('format_id', 'format'), ('platform', 'platform'), ('deliverables', 'deliverable'),
                 ('brand_version', 'brand version'), ('approval_mode', 'draft')):
    broken = dict(job)
    broken[key] = '' if key != 'deliverables' else []
    got = content_job.validate(broken)
    check(got['ok'] is False, 'a job with no %s was accepted' % key)
    check(any(why in p for p in got['problems']),
          'the refusal for %s does not say %r: %r' % (key, why, got['problems']))

# ---- a stage writes its state and a trace line, and the trace is append-only
content_job.save(job)
content_job.stage(job, 'validate_job_and_brand_profile', 'complete', artifact='ok')
content_job.stage(job, 'select_platform_format_spec', 'complete', artifact='facebook_reel@1.0')
rows = content_job.trace(job['job_id'])
check(len(rows) == 2, 'the trace holds %d lines, not 2' % len(rows))
check([r['stage'] for r in rows] == ['validate_job_and_brand_profile', 'select_platform_format_spec'],
      'the trace is not in the order the stages ran: %r' % [r['stage'] for r in rows])
loaded = content_job.load(job['job_id'])
check(loaded['stages']['select_platform_format_spec']['status'] == 'complete',
      'the stage state was not kept on the job')
content_job.stage(job, 'retrieve_or_discover_evidence', 'complete', artifact='brief-1',
                  evidence_ids=['src-aaa', 'src-bbb'])
rows = content_job.trace(job['job_id'])
check(len(rows) == 3, 'a third stage did not append a third line: %d' % len(rows))
check(rows[2]['evidence_ids'] == ['src-aaa', 'src-bbb'],
      'the trace does not say which evidence the stage was given: %r' % rows[2].get('evidence_ids'))
try:
    content_job.stage(job, 'a_stage_nobody_defined', 'complete')
    check(False, 'a stage outside the workflow was accepted')
except ValueError:
    pass
try:
    content_job.stage(job, 'build_evidence_brief', 'nearly done')
    check(False, 'a stage state outside the set was accepted')
except ValueError:
    pass

# ---- his verdict, with his reason
got = content_job.feedback(job['job_id'], 'rejected', 'مش صوتي', draft='الناس بتوقف')
check(got['ok'], 'his verdict was not kept: %r' % got)
check(content_job.trace(job['job_id'])[-1]['status'] == 'rejected', 'the verdict is not in the trace')
check(content_job.feedback(job['job_id'], 'maybe')['ok'] is False, 'a verdict of "maybe" was accepted')

# ---- the format catalog is data, and every format states what it owes
cat = formats.catalog()
check(cat['ok'] and len(cat['formats']) >= 5, 'the catalog holds %d formats' % len(cat['formats']))
for fid, f in cat['formats'].items():
    for key in formats.REQUIRED:
        check(f.get(key), 'the format %r has no %r' % (fid, key))
    check(f.get('validation_rules'), 'the format %r states no rule a check can run' % fid)
bad_dir = tempfile.mkdtemp()
with open(os.path.join(bad_dir, 'broken.json'), 'w', encoding='utf-8') as f:
    f.write('{ not json')
with open(os.path.join(bad_dir, 'nodeliv.json'), 'w', encoding='utf-8') as f:
    f.write('{"schema_version": "1.0", "format_id": "x", "version": "1.0", "platform": "p"}')
broken = formats.catalog(bad_dir)
check(len(broken['broken']) == 2, 'a broken format file was not named: %r' % broken['broken'])
check(formats.get('no-such-format')['ok'] is False, 'a format that is not in the catalog was accepted')

reel = formats.get('facebook_reel')['format']
check(formats.check(reel, 'جزء\n\nجزء تاني\n\nجزء تالت')['ok'], 'a clean reel draft failed the format')
short = formats.check(formats.get('youtube_short')['format'], 'كلمة ' * 200)
check(short['ok'] is False and [c['id'] for c in short['failed']], 'a 200-word short passed')
car = formats.check(formats.get('instagram_carousel')['format'], 'شريحة\n\nشريحة')
check(car['ok'] is False, 'a two-slide carousel passed a three-to-ten rule')

# ---- the package: separate items, the references, and what is missing
job2 = content_job.from_piece(piece, BRAND, reel)
brief = {'brief_id': 'brief-1', 'source_ids': ['src-aaa'], 'evidence_cards': [{'source_id': 'src-aaa'}],
         'confidence_notes': ['one source']}
pkg = content_job.package(job2, draft='جزء\n\nجزء تاني\n\nجزء تالت', brief=brief,
                          checks={'ok': True, 'checks': [{'id': 'fmt-words', 'state': 'pass'}]})
kinds = [i['kind'] for i in pkg['items']]
check('publishable_text' in kinds and 'research_notes' in kinds and 'validation_results' in kinds,
      'the package is missing an item: %r' % kinds)
check(pkg['references'] == ['src-aaa'], 'the package does not carry its references: %r' % pkg.get('references'))
check(pkg['missing'] == [], 'a complete package says something is missing: %r' % pkg['missing'])
empty = content_job.package(job2, draft='', brief={'source_ids': []})
check('the publishable text' in empty['missing'] and 'evidence behind the piece' in empty['missing'],
      'an empty package does not name what is missing: %r' % empty['missing'])
check(json.load(open(os.path.join(content_job.DIR, '%s.package.json' % job2['job_id']),
                     encoding='utf-8'))['package_id'] == empty['package_id'],
      'the package was not kept on disk')

print('\n'.join(fails) if fails else
      'the job carries the brand revision, the format and its version, the deliverables and the mode; '
      'a missing part is refused by name; a stage writes its state and an append-only trace line, and '
      'his verdict is kept with his reason; the catalog states what each format owes and names a '
      'broken file, and the package keeps separate items, its references and what is missing')
sys.exit(1 if fails else 0)
