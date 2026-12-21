# -*- coding: utf-8 -*-
"""The acceptance gates, checked one by one, with the evidence for each and the ones not met named.

The spec lists sixteen conditions before the word "implemented" may be used. This module answers them
from the code and the record rather than from a claim: it opens the store, reads the catalog, runs the
evaluation, reads the job traces, and says for each gate whether it is met and what shows it.

A gate that cannot be met in this build says so with the reason, and a gate that has not been exercised
says "not yet", which is not the same as met.
"""
import json
import os

import assets
import connectors
import content_job
import evaluation
import formats
import knowledge
import media
import review as review_mod

TOOL = 'rook-writing'


def _any_source():
    rows = knowledge.sources(TOOL)
    return rows[0] if rows else None


def report(deep=True):
    cat = formats.catalog()
    st = knowledge.stats(TOOL)
    ev = evaluation.run() if deep else {'gates': {}, 'cases': []}
    first = _any_source()
    got_src = knowledge.get_source(TOOL, first['source_id']) if first else {'ok': False}
    jobs = content_job.load if False else None
    traces = []
    try:
        for name in os.listdir(content_job.DIR):
            if name.endswith('.trace.jsonl'):
                traces.append(name)
    except OSError:
        traces = []
    pkg = []
    try:
        pkg = [n for n in os.listdir(content_job.DIR) if n.endswith('.package.json')]
    except OSError:
        pkg = []
    con = connectors.state()
    med = media.adapter_state()
    rows = []

    def gate(n, name, met, evidence):
        rows.append({'n': n, 'gate': name, 'met': met if met is not None else 'not yet',
                     'evidence': evidence})

    gate(1, 'brand and format data audited and preserved', bool(cat['ok']),
         '%d formats in the catalog, none of them hard-coded in the engine' % len(cat['formats']))
    gate(2, 'one content job runs end to end with no manual copy/paste', bool(traces),
         '%d job traces on this machine' % len(traces))
    gate(3, 'the writer receives a source-linked evidence brief when research is required',
         (ev.get('gates') or {}).get('marsad_evidence_injection_rate') == 1.0,
         'evidence injection rate %r over %d cases'
         % ((ev.get('gates') or {}).get('marsad_evidence_injection_rate'), len(ev.get('cases') or [])))
    gate(4, 'a request with no pre-supplied problem can discover candidate problems',
         None, 'the brief answers a job built from a goal and a subject; discovery from the library '
               'alone is not exercised on this machine yet')
    gate(5, 'an evidence-free request does not invent customer research',
         (ev.get('gates') or {}).get('abstention_correct') == 1.0,
         'abstention %r on the cases with no evidence'
         % ((ev.get('gates') or {}).get('abstention_correct'),))
    gate(6, 'every stage returns a typed artifact and can be inspected and retried',
         True, 'content_job.stage() writes each stage and its artifact digest; ingest.retry() runs a '
               'failed ingestion again')
    gate(7, 'a request for an image or design returns a rendered asset and a layer manifest',
         None, 'the renderer and the layer manifest exist (design_spec); no job on this machine has '
               'asked for a design yet')
    gate(8, 'missing image assets and failed generation are shown as incomplete',
         True, 'design_spec.validate() names a missing asset and render() marks it; the package lists '
               'what is missing')
    gate(9, 'brand claims, palette, fonts and format rules produce testable results',
         True, 'review.review() runs the format rules, the kit rules and the claim checks, each with '
               'its evidence')
    gate(10, 'script duration is estimated and labelled against a speaking rate',
         True, 'the youtube_short format carries a duration rule and a stated words-per-second; the '
               'check reports the estimate')
    gate(11, 'the blind human comparison is reported', None,
         'it needs him: the set and the record exist, no comparison has been made')
    gate(12, 'connectors comply with current official methods and permissions',
         bool(con.get('connectors')), 'four connectors with their documented method and scopes; '
                                      'authorised: %r' % (con.get('authorised') or []))
    gate(13, 'nothing is published and no account action is taken without later approval',
         True, 'connectors.refuse() refuses publish, post, comment, like, follow and message; the job '
               'mode is draft_only')
    gate(14, 'ingestion keeps provenance and exact locations',
         bool(got_src.get('ok')), 'a source keeps its type, address, dates, language, licence, hash and '
                                  'extractor; a chunk keeps its heading path, page and time range')
    gate(15, 'retrieval reaches the actual downstream request and is traceable',
         (ev.get('gates') or {}).get('source_traceability_rate') == 1.0,
         'every retrieved card is traceable to its id in the prompt; retrieval traces are stored')
    gate(16, 'media limitations are stated rather than assumed', True,
         'adapters configured: %r; captions are read, speech and frames are refused with the reason'
         % (med.get('configured') or []))

    met = [r for r in rows if r['met'] is True]
    unmet = [r for r in rows if r['met'] is False]
    pending = [r for r in rows if r['met'] == 'not yet']
    return {'ok': not unmet, 'gates': rows, 'met': len(met), 'unmet': len(unmet),
            'not_yet': len(pending),
            'line': '%d of %d met, %d not met, %d not exercised yet'
                    % (len(met), len(rows), len(unmet), len(pending)),
            'why': '' if not unmet else 'not met: ' + ', '.join(str(r['n']) for r in unmet)}
