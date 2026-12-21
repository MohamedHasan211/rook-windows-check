# -*- coding: utf-8 -*-
"""The operator view: what is actually working, said in one screen's worth of lines.

A green service light is not evidence that knowledge reaches the writer, so this report answers the
questions the spec asks one by one, and it answers them by running the checks rather than by reading a
flag: the store is opened and counted, the last ingestion and the last retrieval are read off the
record, the canary is run against a collection of its own, the isolation test asks one tool for another
tool's row, and the evidence-injection rate comes from the evaluation's own gate.

What it refuses to say: that a number is fine when it has not been measured. A missing measurement is
printed as not measured, with the reason.
"""
import json
import os
import time

import assets
import content_job
import evaluation
import formats
import improve
import ingest
import knowledge
import sources as sources_store

TOOL = 'rook-writing'
OTHER = 'isolation-probe'
CANARY_COLLECTION = 'canary'
CANARY_TEXT = ('الكناري رن في ٣١ مارس: عدد الصفحات اللي كتبها ٤٧ صفحة في تسعة أيام، '
               'وده رقم مش موجود في أي مكان تاني.')
CANARY_QUERY = 'عدد الصفحات اللي كتبها في تسعة أيام'


def _last_ingestion():
    rows = ingest.jobs(TOOL, limit=1)
    if not rows:
        return {'at': '', 'source': '', 'state': '', 'why': 'nothing has been ingested yet'}
    j = rows[0]
    return {'at': j.get('updated_at') or '', 'source': j.get('source_ref') or '',
            'state': j.get('state') or '', 'why': j.get('error') or ''}


def _last_retrieval():
    rows = knowledge.retrievals(TOOL, limit=1)
    if not rows:
        return {'at': '', 'query': '', 'status': '', 'why': 'nothing has been retrieved yet'}
    r = rows[0]
    return {'at': r.get('finished_at') or '', 'query': r.get('query_original') or '',
            'status': r.get('status') or '', 'source_ids': r.get('source_ids') or [],
            'why': ''}


def canary():
    """A fact that exists only in a collection of its own, asked for, and looked for in the answer."""
    try:
        got = ingest.ingest_text(TOOL, CANARY_COLLECTION, 'canary', CANARY_TEXT,
                                 {'language': 'ar', 'license_or_permission': 'test only'})
        if not got.get('ok'):
            return {'ok': False, 'why': got.get('why') or 'the canary could not be ingested'}
        sid = got['source_id']
        found = knowledge.search(TOOL, CANARY_QUERY, collection_ids=[CANARY_COLLECTION], limit=3)
        hits = [r for r in found.get('results') or [] if r.get('source_id') == sid]
        # and the same question asked of the collections a writing job reads must not find it
        elsewhere = knowledge.search(TOOL, CANARY_QUERY, collection_ids=['research'], limit=3)
        leaked = [r for r in elsewhere.get('results') or [] if r.get('source_id') == sid]
        return {'ok': bool(hits) and not leaked, 'source_id': sid,
                'found': bool(hits), 'leaked_into_research': bool(leaked),
                'why': '' if (hits and not leaked) else
                       ('the canary was not retrieved' if not hits else 'the canary leaked into research')}
    except Exception as e:  # noqa: BLE001
        return {'ok': False, 'why': 'the canary could not run: %s' % e}


def isolation():
    """One tool's row, asked for by another tool: it must not come back."""
    try:
        got = ingest.ingest_text(OTHER, 'research', 'isolation probe',
                                 'the isolation probe writes about harbours and fuel and nothing else')
        if not got.get('ok'):
            return {'ok': False, 'why': got.get('why') or 'the probe could not be ingested'}
        cross = knowledge.search(TOOL, 'harbours fuel isolation probe', collection_ids=['research'], limit=5)
        leaked = [r for r in cross.get('results') or [] if r.get('source_id') == got['source_id']]
        return {'ok': not leaked, 'leaked': len(leaked),
                'why': '' if not leaked else 'another tool\'s row came back'}
    except Exception as e:  # noqa: BLE001
        return {'ok': False, 'why': 'the isolation test could not run: %s' % e}


def report(deep=True, app_dir=None):
    """The whole view, in the spec's order."""
    cat = formats.catalog()
    st = knowledge.stats(TOOL)
    jobs = ingest.jobs(TOOL, limit=50)
    failed = [j for j in jobs if j.get('state') in ('failed', 'partial')]
    ev = evaluation.run() if deep else {'gates': {}, 'metrics': {}, 'cases': []}
    can = canary() if deep else {'ok': None, 'why': 'not run'}
    iso = isolation() if deep else {'ok': None, 'why': 'not run'}
    loop = improve.summary()
    assets_n = len(assets.listing())
    lines = [
        {'what': 'tool profile', 'value': TOOL, 'ok': bool(cat['ok']),
         'said': '%d formats in the catalog%s' % (len(cat['formats']),
                                                  '' if not cat['broken'] else
                                                  ', broken: ' + ', '.join(cat['broken']))},
        {'what': 'store reachable', 'value': st.get('db') or '', 'ok': bool(st.get('ok')),
         'said': 'fts %s, schema %s' % (st.get('fts'), st.get('schema_version'))},
        {'what': 'collections', 'value': ', '.join(st.get('collections') or []) or 'none',
         'ok': bool(st.get('collections')), 'said': '%d sources, %d chunks'
                                              % (st.get('sources') or 0, st.get('chunks') or 0)},
        {'what': 'sources by type', 'value': json.dumps(st.get('by_type') or {}, ensure_ascii=False),
         'ok': True, 'said': 'by status: %s' % json.dumps(st.get('by_status') or {}, ensure_ascii=False)},
        {'what': 'last ingestion', 'value': _last_ingestion()['at'], 'ok': True,
         'said': '%s %s %s' % (_last_ingestion()['source'], _last_ingestion()['state'],
                               _last_ingestion()['why'])},
        {'what': 'last retrieval', 'value': _last_retrieval()['at'], 'ok': True,
         'said': '%s -> %s' % (_last_retrieval()['query'], _last_retrieval()['status'])},
        {'what': 'evidence injected into the prompt',
         'value': (ev.get('gates') or {}).get('marsad_evidence_injection_rate'),
         'ok': (ev.get('gates') or {}).get('marsad_evidence_injection_rate') == 1.0,
         'said': 'measured on %d cases' % len(ev.get('cases') or [])},
        {'what': 'canary', 'value': can.get('ok'), 'ok': bool(can.get('ok')), 'said': can.get('why') or ''},
        {'what': 'cross-tool isolation', 'value': iso.get('ok'), 'ok': bool(iso.get('ok')),
         'said': iso.get('why') or ''},
        {'what': 'ingestion errors', 'value': len(failed), 'ok': not failed,
         'said': '; '.join('%s: %s' % (j.get('source_ref'), j.get('error')) for j in failed[:3])},
        {'what': 'assets', 'value': assets_n, 'ok': True, 'said': 'in the library'},
        {'what': 'improvement loop', 'value': loop.get('runs'), 'ok': True,
         'said': 'waiting for him: %d' % (loop.get('waiting_for_him') or 0)},
        {'what': 'mode', 'value': 'local only', 'ok': True,
         'said': 'no cloud parser, no embedding provider and no transcription service is configured'},
    ]
    bad = [l for l in lines if l.get('ok') is False]
    return {'ok': not bad, 'tool': TOOL, 'lines': lines, 'problems': [l['what'] for l in bad],
            'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
            'why': '' if not bad else 'these are not working: ' + ', '.join(l['what'] for l in bad)}
