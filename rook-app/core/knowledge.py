# -*- coding: utf-8 -*-
"""The knowledge store: one sqlite file per tool, with FTS5, and a record for every source and chunk.

This is the store the specification asks for, and it replaces nothing by halves: a source is a row
with its provenance (type, address, publisher, dates, language, licence, content hash, extractor and
its version, processing status), a chunk is a row with its place in that source (heading path, page
range, timecodes, modality, language, confidence), and the search is FTS5 with BM25 ranking, snippets
and highlighting, in the store itself rather than in a Python loop.

Three rules it keeps:
  * one file per tool, and every row carries the tool and the collection it belongs to, so a search
    for one tool's collection can never return another's;
  * the original text and the search form are two columns: Arabic is normalised for matching, never
    for display, and what the prompt prints is what the source wrote;
  * a search that finds nothing returns nothing. There is no nearest paragraph, and the caller is the
    one that has to say it found no evidence.
"""
import hashlib
import json
import os
import re
import sqlite3
import time

DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), 'Rook')
ROOT = os.path.join(DATA_DIR, 'marsad')

SCHEMA_VERSION = '1.0'

TASHKEEL = re.compile('[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06dc\u06df-\u06e8\u06ea-\u06ed\u0640]')


def ar_norm(word):
    """The search form of an Arabic word: diacritics off, and the letter variants a reader treats as
    one letter folded together. Used for the search column only."""
    w = TASHKEEL.sub('', str(word or ''))
    for a, b in (('\u0623', '\u0627'), ('\u0625', '\u0627'), ('\u0622', '\u0627'),
                 ('\u0649', '\u064a'), ('\u0629', '\u0647')):
        w = w.replace(a, b)
    return w


def search_form(text):
    """The searchable form of a text: Latin words lowercased and stemmed of a trailing s, Arabic words
    normalised. Every token is kept in order, so a phrase can still be matched."""
    out = []
    for tok in re.findall(r"[A-Za-z][A-Za-z'\-]+|[\u0600-\u06ff]+", str(text or '')):
        if re.match(r'[A-Za-z]', tok):
            w = tok.lower()
            if w.endswith('s') and len(w) > 4:
                w = w[:-1]
            out.append(w)
        else:
            n = ar_norm(tok)
            if len(n) >= 2:
                out.append(n)
    return ' '.join(out)


def _sha(text):
    return hashlib.sha256(str(text or '').encode('utf-8')).hexdigest()


def _now():
    return time.strftime('%Y-%m-%dT%H:%M:%S')


def db_path(tool_id, root=None):
    return os.path.join(root or ROOT, str(tool_id or '').replace('/', '-'), 'marsad.sqlite')


def db(tool_id, root=None):
    """The connection for one tool, with the schema in place. Every row is stamped with the tool."""
    path = db_path(tool_id, root)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.executescript('''
        CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE IF NOT EXISTS sources (
            source_id TEXT PRIMARY KEY, tool_id TEXT, collection_id TEXT, source_type TEXT,
            title TEXT, author_or_publisher TEXT, canonical_url_or_local_uri TEXT,
            published_at TEXT, retrieved_at TEXT, language TEXT, license_or_permission TEXT,
            content_sha256 TEXT, extractor_name_and_version TEXT, processing_status TEXT,
            source_quality_notes TEXT, previous_source_id TEXT, created_at TEXT);
        CREATE TABLE IF NOT EXISTS chunks (
            chunk_id TEXT PRIMARY KEY, source_id TEXT, tool_id TEXT, collection_id TEXT,
            text_original TEXT, text_search_normalized TEXT, heading_path TEXT,
            page_start INTEGER, page_end INTEGER, time_start_seconds REAL, time_end_seconds REAL,
            modality TEXT, language TEXT, extraction_confidence REAL, created_at TEXT);
        CREATE TABLE IF NOT EXISTS jobs (
            job_id TEXT PRIMARY KEY, tool_id TEXT, collection_id TEXT, source_ref TEXT,
            source_id TEXT, state TEXT, stage_times TEXT, retry_count INTEGER, error TEXT,
            warnings TEXT, content_sha256 TEXT, created_at TEXT, updated_at TEXT);
        CREATE TABLE IF NOT EXISTS retrievals (
            trace_id TEXT PRIMARY KEY, tool_id TEXT, task_id TEXT, query_original TEXT,
            query_variants TEXT, collection_ids TEXT, retrieved_chunk_ids TEXT, source_ids TEXT,
            context_chunk_ids TEXT, status TEXT, started_at TEXT, finished_at TEXT);
        CREATE INDEX IF NOT EXISTS chunks_source ON chunks(source_id);
        CREATE INDEX IF NOT EXISTS chunks_collection ON chunks(tool_id, collection_id);
    ''')
    cols = [r['name'] for r in conn.execute('PRAGMA table_info(sources)').fetchall()]
    if 'previous_source_id' not in cols:
        conn.execute('ALTER TABLE sources ADD COLUMN previous_source_id TEXT')
    try:
        conn.execute('CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5('
                     'text_search_normalized, chunk_id UNINDEXED, source_id UNINDEXED, '
                     'tool_id UNINDEXED, collection_id UNINDEXED)')
        conn.commit()
        conn.execute("INSERT OR REPLACE INTO meta(k, v) VALUES ('fts', '5')")
    except sqlite3.OperationalError as e:  # noqa: BLE001
        conn.execute("INSERT OR REPLACE INTO meta(k, v) VALUES ('fts', ?)", ('none: %s' % e,))
    conn.execute("INSERT OR REPLACE INTO meta(k, v) VALUES ('schema_version', ?)", (SCHEMA_VERSION,))
    conn.commit()
    return conn


def fts_available(tool_id, root=None):
    conn = db(tool_id, root)
    try:
        row = conn.execute("SELECT v FROM meta WHERE k='fts'").fetchone()
        return bool(row and row['v'] == '5')
    finally:
        conn.close()


def source_id_for(tool_id, url, title, sha):
    raw = '%s|%s|%s|%s' % (tool_id, url or '', title or '', sha or '')
    return 'src-' + _sha(raw)[:12]


def chunk_id_for(source_id, index, text):
    return 'chk-' + _sha('%s|%d|%s' % (source_id, index, text))[:12]


def add_source(tool_id, collection_id, record, chunks, root=None):
    """One source and its chunks, in one transaction, idempotent by the content hash.

    `record` is the specification's source record; `chunks` is a list of the chunk records. A source
    whose hash is already in this collection is not written twice, and says so.
    """
    conn = db(tool_id, root)
    try:
        sha = str(record.get('content_sha256') or '')
        if not sha:
            return {'ok': False, 'why': 'a source needs the hash of what was read'}
        if not str(record.get('canonical_url_or_local_uri') or '') and not str(record.get('title') or ''):
            return {'ok': False, 'why': 'a source needs an address or a title: nothing enters without one'}
        dup = conn.execute('SELECT source_id FROM sources WHERE tool_id=? AND collection_id=? '
                           'AND content_sha256=?', (tool_id, collection_id, sha)).fetchone()
        if dup:
            return {'ok': True, 'already': True, 'source_id': dup['source_id'],
                    'chunks': conn.execute('SELECT count(*) c FROM chunks WHERE source_id=?',
                                           (dup['source_id'],)).fetchone()['c'],
                    'why': 'this text is already in the collection, unchanged'}
        sid = str(record.get('source_id') or source_id_for(tool_id, record.get('canonical_url_or_local_uri'),
                                                           record.get('title'), sha))
        # a page that changed is a new version beside the old one, never over it: the earlier evidence
        # stays readable, and the new row says which one it replaces
        url = str(record.get('canonical_url_or_local_uri') or '')
        prev = None
        if url:
            prev = conn.execute('SELECT source_id FROM sources WHERE tool_id=? AND collection_id=? '
                                'AND canonical_url_or_local_uri=? AND content_sha256<>? '
                                'ORDER BY created_at DESC', (tool_id, collection_id, url, sha)).fetchone()
        conn.execute('INSERT INTO sources (source_id, tool_id, collection_id, source_type, title, '
                     'author_or_publisher, canonical_url_or_local_uri, published_at, retrieved_at, '
                     'language, license_or_permission, content_sha256, extractor_name_and_version, '
                     'processing_status, source_quality_notes, created_at) '
                     'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                     (sid, tool_id, collection_id, str(record.get('source_type') or 'document'),
                      str(record.get('title') or ''), str(record.get('author_or_publisher') or ''),
                      str(record.get('canonical_url_or_local_uri') or ''),
                      str(record.get('published_at') or ''), str(record.get('retrieved_at') or _now()),
                      str(record.get('language') or 'unknown'),
                      str(record.get('license_or_permission') or ''),
                      sha, str(record.get('extractor_name_and_version') or ''),
                      str(record.get('processing_status') or 'complete'),
                      json.dumps(record.get('source_quality_notes') or [], ensure_ascii=False), _now()))
        if prev:
            conn.execute('UPDATE sources SET previous_source_id=? WHERE source_id=?',
                         (prev['source_id'], sid))
        n = 0
        for i, c in enumerate(chunks or []):
            text = str(c.get('text_original') or '').strip()
            if not text:
                continue
            cid = str(c.get('chunk_id') or chunk_id_for(sid, i, text))
            conn.execute('INSERT OR REPLACE INTO chunks (chunk_id, source_id, tool_id, collection_id, '
                         'text_original, text_search_normalized, heading_path, page_start, page_end, '
                         'time_start_seconds, time_end_seconds, modality, language, '
                         'extraction_confidence, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                         (cid, sid, tool_id, collection_id, text,
                          str(c.get('text_search_normalized') or search_form(text)),
                          json.dumps(c.get('heading_path') or [], ensure_ascii=False),
                          c.get('page_start'), c.get('page_end'), c.get('time_start_seconds'),
                          c.get('time_end_seconds'), str(c.get('modality') or 'text'),
                          str(c.get('language') or record.get('language') or 'unknown'),
                          c.get('extraction_confidence'), _now()))
            try:
                conn.execute('INSERT INTO chunks_fts (text_search_normalized, chunk_id, source_id, '
                             'tool_id, collection_id) VALUES (?,?,?,?,?)',
                             (str(c.get('text_search_normalized') or search_form(text)), cid, sid,
                              tool_id, collection_id))
            except sqlite3.OperationalError:
                pass
            n += 1
        conn.commit()
        return {'ok': True, 'already': False, 'source_id': sid, 'chunks': n}
    finally:
        conn.close()


def _row_source(r):
    return {'source_id': r['source_id'], 'tool_id': r['tool_id'], 'collection_id': r['collection_id'],
            'source_type': r['source_type'], 'title': r['title'],
            'author_or_publisher': r['author_or_publisher'],
            'canonical_url_or_local_uri': r['canonical_url_or_local_uri'],
            'published_at': r['published_at'], 'retrieved_at': r['retrieved_at'],
            'language': r['language'], 'license_or_permission': r['license_or_permission'],
            'content_sha256': r['content_sha256'],
            'extractor_name_and_version': r['extractor_name_and_version'],
            'processing_status': r['processing_status'],
            'source_quality_notes': json.loads(r['source_quality_notes'] or '[]'),
            'previous_source_id': r['previous_source_id'] if 'previous_source_id' in r.keys() else ''}


def search(tool_id, query, collection_ids=None, limit=5, root=None):
    """BM25 over the chunks of the collections asked for, with a snippet and the place in the source.

    Only the collections named are searched, and only this tool's rows. No match is an empty list.
    """
    conn = db(tool_id, root)
    try:
        cols = [str(c) for c in (collection_ids or []) if str(c)]
        q = search_form(query)
        if not q.strip():
            return {'ok': True, 'results': [], 'status': 'insufficient_evidence',
                    'why': 'the query has no searchable word in it'}
        match = ' OR '.join(['"%s"' % w for w in q.split() if w])
        sql = ('SELECT f.chunk_id, f.source_id, f.collection_id, bm25(chunks_fts) AS rank, '
               'snippet(chunks_fts, 0, "[", "]", "…", 12) AS snip, c.text_original, c.heading_path, '
               'c.page_start, c.page_end, c.time_start_seconds, c.time_end_seconds, c.modality, '
               'c.language FROM chunks_fts f JOIN chunks c ON c.chunk_id = f.chunk_id '
               'JOIN sources s ON s.source_id = f.source_id '
               'WHERE chunks_fts MATCH ? AND f.tool_id = ?')
        args = [match, tool_id]
        if cols:
            sql += ' AND f.collection_id IN (%s)' % ','.join(['?'] * len(cols))
            args.extend(cols)
        sql += ' ORDER BY rank LIMIT ?'
        args.append(int(limit))
        rows = conn.execute(sql, args).fetchall()
        out = []
        for r in rows:
            src = conn.execute('SELECT * FROM sources WHERE source_id=?', (r['source_id'],)).fetchone()
            out.append({'chunk_id': r['chunk_id'], 'source_id': r['source_id'],
                        'collection_id': r['collection_id'],
                        'score': round(-float(r['rank']), 6),
                        'snippet': r['snip'], 'text': r['text_original'],
                        'heading_path': json.loads(r['heading_path'] or '[]'),
                        'page_start': r['page_start'], 'page_end': r['page_end'],
                        'time_start_seconds': r['time_start_seconds'],
                        'time_end_seconds': r['time_end_seconds'], 'modality': r['modality'],
                        'language': r['language'],
                        'source': _row_source(src) if src else {}})
        return {'ok': True, 'results': out,
                'status': 'ok' if out else 'insufficient_evidence',
                'why': '' if out else 'nothing in these collections matches the query',
                'collections_searched': cols}
    finally:
        conn.close()


def get_source(tool_id, source_id, root=None):
    conn = db(tool_id, root)
    try:
        r = conn.execute('SELECT * FROM sources WHERE tool_id=? AND source_id=?',
                         (tool_id, source_id)).fetchone()
        if not r:
            return {'ok': False, 'why': 'no source %r in this tool' % source_id}
        chunks = conn.execute('SELECT chunk_id, heading_path, page_start, page_end, modality, '
                              'text_original FROM chunks WHERE source_id=? ORDER BY rowid',
                              (source_id,)).fetchall()
        out = _row_source(r)
        out['chunks'] = [{'chunk_id': c['chunk_id'],
                          'heading_path': json.loads(c['heading_path'] or '[]'),
                          'page_start': c['page_start'], 'page_end': c['page_end'],
                          'modality': c['modality'],
                          'chars': len(c['text_original'] or '')} for c in chunks]
        return {'ok': True, 'source': out}
    finally:
        conn.close()


def sources(tool_id, collection_id=None, root=None):
    conn = db(tool_id, root)
    try:
        if collection_id:
            rows = conn.execute('SELECT * FROM sources WHERE tool_id=? AND collection_id=? '
                                'ORDER BY created_at DESC', (tool_id, collection_id)).fetchall()
        else:
            rows = conn.execute('SELECT * FROM sources WHERE tool_id=? ORDER BY created_at DESC',
                                (tool_id,)).fetchall()
        return [_row_source(r) for r in rows]
    finally:
        conn.close()


def delete_source(tool_id, source_id, root=None):
    """One source and its chunks, and nothing else: deleting it cannot touch another source or another
    tool's rows."""
    conn = db(tool_id, root)
    try:
        got = conn.execute('SELECT source_id FROM sources WHERE tool_id=? AND source_id=?',
                           (tool_id, source_id)).fetchone()
        if not got:
            return {'ok': False, 'why': 'no source %r in this tool' % source_id}
        ids = [r['chunk_id'] for r in conn.execute(
            'SELECT chunk_id FROM chunks WHERE source_id=?', (source_id,)).fetchall()]
        for cid in ids:
            try:
                conn.execute('DELETE FROM chunks_fts WHERE chunk_id=?', (cid,))
            except sqlite3.OperationalError:
                pass
        conn.execute('DELETE FROM chunks WHERE source_id=?', (source_id,))
        conn.execute('DELETE FROM sources WHERE tool_id=? AND source_id=?', (tool_id, source_id))
        conn.commit()
        return {'ok': True, 'chunks_deleted': len(ids)}
    finally:
        conn.close()


def stats(tool_id, root=None):
    conn = db(tool_id, root)
    try:
        by_type = {}
        for r in conn.execute('SELECT source_type, count(*) c FROM sources WHERE tool_id=? '
                              'GROUP BY source_type', (tool_id,)).fetchall():
            by_type[r['source_type']] = r['c']
        by_status = {}
        for r in conn.execute('SELECT processing_status, count(*) c FROM sources WHERE tool_id=? '
                              'GROUP BY processing_status', (tool_id,)).fetchall():
            by_status[r['processing_status']] = r['c']
        return {'ok': True, 'tool_id': tool_id, 'db': db_path(tool_id, root),
                'sources': conn.execute('SELECT count(*) c FROM sources WHERE tool_id=?',
                                        (tool_id,)).fetchone()['c'],
                'chunks': conn.execute('SELECT count(*) c FROM chunks WHERE tool_id=?',
                                       (tool_id,)).fetchone()['c'],
                'by_type': by_type, 'by_status': by_status,
                'collections': [r['collection_id'] for r in conn.execute(
                    'SELECT DISTINCT collection_id FROM sources WHERE tool_id=?', (tool_id,)).fetchall()],
                'last_source': (conn.execute('SELECT max(created_at) t FROM sources WHERE tool_id=?',
                                             (tool_id,)).fetchone()['t'] or ''),
                'fts': (conn.execute("SELECT v FROM meta WHERE k='fts'").fetchone() or {'v': ''})['v'],
                'schema_version': SCHEMA_VERSION}
    finally:
        conn.close()


def log_retrieval(tool_id, task_id, query_original, query_variants, collection_ids, retrieved,
                  context_ids, status, started_at='', trace_id=None, root=None):
    """What was searched, what came back, and exactly what was put in front of the model."""
    conn = db(tool_id, root)
    try:
        tid = trace_id or ('tr-' + _sha('%s|%s|%s' % (tool_id, task_id, time.time()))[:12])
        conn.execute('INSERT OR REPLACE INTO retrievals (trace_id, tool_id, task_id, query_original, '
                     'query_variants, collection_ids, retrieved_chunk_ids, source_ids, '
                     'context_chunk_ids, status, started_at, finished_at) '
                     'VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                     (tid, tool_id, str(task_id or ''), str(query_original or ''),
                      json.dumps(query_variants or [], ensure_ascii=False),
                      json.dumps(collection_ids or [], ensure_ascii=False),
                      json.dumps([r.get('chunk_id') for r in (retrieved or [])], ensure_ascii=False),
                      json.dumps(sorted({r.get('source_id') for r in (retrieved or []) if r.get('source_id')}),
                                 ensure_ascii=False),
                      json.dumps(context_ids or [], ensure_ascii=False), str(status or ''),
                      str(started_at or _now()), _now()))
        conn.commit()
        return {'ok': True, 'trace_id': tid}
    finally:
        conn.close()


def retrievals(tool_id, limit=20, root=None):
    conn = db(tool_id, root)
    try:
        rows = conn.execute('SELECT * FROM retrievals WHERE tool_id=? ORDER BY finished_at DESC '
                            'LIMIT ?', (tool_id, int(limit))).fetchall()
        return [{'trace_id': r['trace_id'], 'task_id': r['task_id'], 'query_original': r['query_original'],
                 'status': r['status'], 'source_ids': json.loads(r['source_ids'] or '[]'),
                 'context_chunk_ids': json.loads(r['context_chunk_ids'] or '[]'),
                 'started_at': r['started_at'], 'finished_at': r['finished_at']} for r in rows]
    finally:
        conn.close()
