# -*- coding: utf-8 -*-
"""One content job: the typed record of what was asked for, which stage ran, and what it produced.

The chain could already run a piece through the model. What it could not do is say, in one place and
in a fixed shape, what the job was, which stages ran in which order, what each stage returned, and
which evidence reached the model. Without that, "the piece got better" is an impression.

So a job is written before the first call and kept after the last one:
  * the job: the brand and its version, the platform, the format and its version, the goal, the
    subject, the deliverables, the constraints, and the approval mode;
  * the stages: each one's state, the artifact digest it produced, and the evidence ids it was given;
  * the trace: one line per stage, append-only, so a later run cannot rewrite what an earlier one did.

Nothing here calls a model or reads the network. The model stages are the chain's; this records them.
"""
import hashlib
import json
import os
import time

DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), 'Rook')
DIR = os.path.join(DATA_DIR, 'jobs')
SCHEMA = '1.0'
COLLECTION = 'rook-writing'

# the spec's workflow, in its order, with the stages Phase 1 actually runs marked in `PHASE1`
STAGES = ['validate_job_and_brand_profile', 'select_platform_format_spec',
          'retrieve_or_discover_evidence', 'build_evidence_brief', 'propose_content_angles',
          'choose_angle', 'generate_text_deliverables', 'run_brand_claim_policy_and_format_checks',
          'package_draft_with_sources_and_trace']
PHASE1 = ['validate_job_and_brand_profile', 'select_platform_format_spec',
          'retrieve_or_discover_evidence', 'build_evidence_brief', 'propose_content_angles',
          'choose_angle', 'generate_text_deliverables', 'run_brand_claim_policy_and_format_checks',
          'package_draft_with_sources_and_trace']
STATES = ('pending', 'running', 'complete', 'failed', 'skipped')


def _now():
    return time.strftime('%Y-%m-%dT%H:%M:%S')


def _sha(text):
    return hashlib.sha256(str(text or '').encode('utf-8')).hexdigest()


def job_id(pid):
    return 'job-' + hashlib.sha1(('%s|%s' % (COLLECTION, str(pid or ''))).encode('utf-8')).hexdigest()[:12]


def path(jid):
    return os.path.join(DIR, '%s.json' % str(jid or '').replace('/', '-'))


def trace_path(jid):
    return os.path.join(DIR, '%s.trace.jsonl' % str(jid or '').replace('/', '-'))


def brand_version(brand):
    """The revision of the brand the job was written under: a hash of the profile it was read from."""
    if not brand:
        return ''
    return _sha(json.dumps(brand, sort_keys=True, ensure_ascii=False))[:12]


def from_piece(piece, brand=None, fmt=None):
    """The job this piece is. Deterministic: the same piece and the same brand give the same job."""
    piece = piece or {}
    fmt = fmt or {}
    constraints = (fmt.get('constraints') or {})
    return {
        'schema_version': SCHEMA,
        'job_id': job_id(piece.get('pid')),
        'piece_id': str(piece.get('pid') or ''),
        'brand_id': str(piece.get('kit') or 'rook-brand'),
        'brand_version': brand_version(brand),
        'platform': str(piece.get('platform') or fmt.get('platform') or ''),
        'format_id': '%s@%s' % (fmt.get('format_id') or '', fmt.get('version') or ''),
        'goal': str(piece.get('aim') or '').strip(),
        'offer_or_topic': str(piece.get('subject') or '').strip() or
                          ' — '.join([x for x in (piece.get('pillar_name'), piece.get('topic_name')) if x]),
        'audience_segment_id': str(piece.get('aim_parent') or ''),
        'discover_audience_problem': True,
        'duration_target_seconds': None,
        'language_and_register': str(constraints.get('language') or 'ar-EG'),
        'deliverables': list(fmt.get('deliverables') or []),
        'visual_asset_requirements': [],
        'constraints': [str((r or {}).get('rule') or '') for r in (fmt.get('validation_rules') or [])],
        'approval_mode': 'draft_only',
        'fact': str(piece.get('fact') or ''),
        'created': _now(),
        'stages': {name: {'status': 'pending', 'at': '', 'artifact': '', 'evidence_ids': []}
                   for name in PHASE1},
    }


def validate(job):
    """Everything a job must carry before a stage runs. A problem here stops the pipeline."""
    problems = []
    job = job or {}
    if str(job.get('schema_version') or '') != SCHEMA:
        problems.append('the job says schema %r, and this build writes %r'
                        % (job.get('schema_version'), SCHEMA))
    if not str(job.get('job_id') or ''):
        problems.append('the job has no id')
    if not str(job.get('platform') or ''):
        problems.append('the job names no platform')
    fmt = str(job.get('format_id') or '')
    if '@' not in fmt or fmt.startswith('@') or fmt.endswith('@'):
        problems.append('the job names no format and version (%r)' % fmt)
    if not job.get('deliverables'):
        problems.append('the job asks for no deliverable')
    if not str(job.get('language_and_register') or ''):
        problems.append('the job names no language')
    if not str(job.get('brand_version') or ''):
        problems.append('the job was written under no brand version, so it cannot be reproduced')
    if str(job.get('approval_mode') or '') != 'draft_only':
        problems.append('the job is set to %r, and this build only drafts' % job.get('approval_mode'))
    return {'ok': not problems, 'problems': problems,
            'why': '' if not problems else problems[0]}


def save(job):
    os.makedirs(DIR, exist_ok=True)
    job = dict(job or {})
    job['updated'] = _now()
    with open(path(job.get('job_id')), 'w', encoding='utf-8') as f:
        json.dump(job, f, ensure_ascii=False, indent=2)
    return job


def load(jid):
    try:
        with open(path(jid), encoding='utf-8') as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return None


def stage(job, name, status, artifact=None, evidence_ids=None, model='', why=''):
    """One stage's outcome: kept on the job and appended to the trace, never overwritten in the trace."""
    if str(name) not in PHASE1:
        raise ValueError('unknown stage %r' % (name,))
    if str(status) not in STATES:
        raise ValueError('unknown stage state %r' % (status,))
    job = job or {}
    row = {'at': _now(), 'stage': str(name), 'status': str(status),
           'artifact_sha': _sha(artifact)[:16] if artifact is not None else '',
           'evidence_ids': [str(x) for x in (evidence_ids or [])],
           'model': str(model or ''), 'why': str(why or '')}
    job.setdefault('stages', {})[str(name)] = {'status': str(status), 'at': row['at'],
                                               'artifact': row['artifact_sha'],
                                               'evidence_ids': row['evidence_ids'],
                                               'why': row['why']}
    save(job)
    os.makedirs(DIR, exist_ok=True)
    with open(trace_path(job.get('job_id')), 'a', encoding='utf-8') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')
    return row


def trace(jid):
    rows = []
    try:
        with open(trace_path(jid), encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
    except FileNotFoundError:
        return []
    return rows


def feedback(jid, verdict, reason='', draft=''):
    """His verdict on the draft, with his reason. It is a record, not a rule: nothing is learned from
    one piece without his approval of the change."""
    v = str(verdict or '').strip().lower()
    if v not in ('approved', 'rejected', 'changed'):
        return {'ok': False, 'why': 'a verdict is approved, rejected or changed, not %r' % verdict}
    job = load(jid)
    if not job:
        return {'ok': False, 'why': 'there is no job %r' % jid}
    row = {'at': _now(), 'stage': 'feedback', 'status': v,
           'artifact_sha': _sha(draft)[:16] if draft else '', 'evidence_ids': [],
           'model': '', 'why': str(reason or '')[:500]}
    os.makedirs(DIR, exist_ok=True)
    with open(trace_path(jid), 'a', encoding='utf-8') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')
    job.setdefault('feedback', []).append(row)
    save(job)
    return {'ok': True, 'row': row}


def package(job, draft='', brief=None, checks=None, design=None, files=None):
    """The final package: separate items, each with an id and a version, and the references beside them.

    A prompt or a plan is not a deliverable, so the items are named by what they are: the publishable
    text, the research notes with their source ids, the design layers, the validation results. The
    package records which of them is missing rather than leaving it out silently.
    """
    job = job or {}
    brief = brief or {}
    checks = checks or {}
    items = []
    version = 1
    if draft:
        items.append({'item_id': 'item-text-1', 'kind': 'publishable_text', 'version': version,
                      'deliverable': (job.get('deliverables') or ['text'])[0],
                      'sha256': _sha(draft), 'chars': len(draft), 'text': draft})
    items.append({'item_id': 'item-research-1', 'kind': 'research_notes', 'version': version,
                  'brief_id': brief.get('brief_id') or '',
                  'source_ids': list(brief.get('source_ids') or []),
                  'cards': len(brief.get('evidence_cards') or []),
                  'confidence_notes': list(brief.get('confidence_notes') or [])})
    if design:
        items.append({'item_id': 'item-design-1', 'kind': 'design_layers', 'version': version,
                      'design_id': design.get('design_id') or '',
                      'layers': len(design.get('layers') or []),
                      'rendered': design.get('rendered') or ''})
    items.append({'item_id': 'item-checks-1', 'kind': 'validation_results', 'version': version,
                  'format_ok': bool(checks.get('ok')), 'checks': checks.get('checks') or [],
                  'unsupported': checks.get('unsupported') or []})
    for f in files or []:
        items.append({'item_id': 'item-asset-%d' % (len(items) + 1), 'kind': 'asset', 'version': version,
                      'path': f.get('path') or '', 'sha256': f.get('sha256') or '',
                      'alt': f.get('alt') or ''})
    missing = []
    if not draft:
        missing.append('the publishable text')
    if (job.get('visual_asset_requirements') or []) and not design and not files:
        missing.append('the visual asset the job asks for')
    if not (brief.get('source_ids') or []):
        missing.append('evidence behind the piece')
    doc = {'schema_version': SCHEMA, 'package_id': 'pkg-' + _sha('%s|%s' % (job.get('job_id'), draft))[:10],
           'job_id': job.get('job_id'), 'brand_id': job.get('brand_id'),
           'brand_version': job.get('brand_version'), 'format_id': job.get('format_id'),
           'items': items, 'references': list(brief.get('source_ids') or []),
           'missing': missing, 'approval_mode': job.get('approval_mode') or 'draft_only',
           'created': _now()}
    os.makedirs(DIR, exist_ok=True)
    with open(os.path.join(DIR, '%s.package.json' % job.get('job_id')), 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    return doc


def state(jid):
    job = load(jid)
    if not job:
        return {'ok': False, 'why': 'there is no job %r' % jid, 'job': None, 'trace': []}
    return {'ok': True, 'job': job, 'trace': trace(jid), 'why': ''}
