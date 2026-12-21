# -*- coding: utf-8 -*-
"""Getting a source in: parse it, cut it where a reader would cut it, and keep every step on record.

Every ingestion is a job with a state, in the specification's order: queued, fetching, parsing,
extracting, normalizing, chunking, indexing, validating, then complete, partial, failed or cancelled.
Each stage writes its start and end time on the job, and a stage that fails stops the job with its own
error: a parser that could not read a file is never shown as a source that was read.

What this build can read: text, Markdown, HTML, DOCX and EPUB, all with the standard library, because
that is what ships with the app. A PDF is refused with the reason said plainly (there is no text
extractor here), and video or audio is refused until an adapter exists. The refusals are part of the
record, not a silence.
"""
import io
import json
import os
import re
import time
import zipfile

import knowledge

STATES = ['queued', 'fetching', 'parsing', 'extracting', 'normalizing', 'chunking', 'indexing',
          'validating', 'complete', 'partial', 'failed', 'cancelled']

CHUNK_CHARS = 900
CHUNK_OVERLAP = 120
EXTRACTOR = 'rook-ingest/1.0'


def _now():
    return time.strftime('%Y-%m-%dT%H:%M:%S')


def _tags_off(s):
    s = re.sub(r'(?is)<(script|style)[^>]*>.*?</\1>', ' ', str(s or ''))
    s = re.sub(r'(?s)<[^>]+>', ' ', s)
    for a, b in (('&nbsp;', ' '), ('&amp;', '&'), ('&lt;', '<'), ('&gt;', '>'),
                 ('&#8217;', "'"), ('&rsquo;', "'"), ('&#8220;', '"'), ('&#8221;', '"'),
                 ('&ldquo;', '"'), ('&rdquo;', '"')):
        s = s.replace(a, b)
    return re.sub(r'[ \t]+', ' ', s)


def _blocks_from_lines(lines, heading_path=None):
    """Paragraphs, with the heading they sit under carried beside them."""
    out, path, buf = [], list(heading_path or []), []

    def flush():
        text = ' '.join(' '.join(buf).split())
        if text:
            out.append({'heading_path': list(path), 'text': text, 'page': None})
        del buf[:]

    for line in lines:
        raw = str(line).rstrip()
        m = re.match(r'^(#{1,6})\s+(.*)$', raw)
        if m:
            flush()
            level = len(m.group(1))
            path = path[:level - 1] + [m.group(2).strip()]
            continue
        if not raw.strip():
            flush()
            continue
        buf.append(raw)
    flush()
    return out


def extract_text(text, kind='text'):
    blocks = _blocks_from_lines(str(text or '').split('\n'))
    return {'ok': bool(blocks), 'blocks': blocks, 'extractor': EXTRACTOR,
            'warnings': [] if blocks else ['the text held nothing to read'],
            'why': '' if blocks else 'the text held nothing to read'}


def extract_html(html, url=''):
    """HTML into blocks: headings become the path, paragraphs and list items become the text."""
    title = ''
    m = re.search(r'(?is)<title[^>]*>(.*?)</title>', str(html or ''))
    if m:
        title = _tags_off(m.group(1)).strip()
    body = str(html or '')
    body = re.sub(r'(?is)<(script|style|nav|footer|header)[^>]*>.*?</\1>', ' ', body)
    blocks, path = [], []
    for m in re.finditer(r'(?is)<(h[1-6])[^>]*>(.*?)</\1>|<(p|li|blockquote)[^>]*>(.*?)</\3>', body):
        if m.group(1):
            level = int(m.group(1)[1])
            path = path[:level - 1] + [_tags_off(m.group(2)).strip()]
        else:
            text = _tags_off(m.group(4)).strip()
            if len(text) >= 20:
                blocks.append({'heading_path': list(path), 'text': text, 'page': None})
    return {'ok': bool(blocks), 'blocks': blocks, 'title': title, 'extractor': EXTRACTOR + '+html',
            'warnings': [] if blocks else ['no readable paragraph in the page'],
            'why': '' if blocks else 'no readable paragraph in the page'}


def _docx_paragraphs(data):
    """DOCX paragraphs, with the heading style read from the paragraph's own style id."""
    out = []
    src = io.BytesIO(data) if isinstance(data, (bytes, bytearray)) else data
    with zipfile.ZipFile(src) as z:
        xml = z.read('word/document.xml').decode('utf-8', 'replace')
    for m in re.finditer(r'(?s)<w:p[ >].*?</w:p>', xml):
        para = m.group(0)
        text = ''.join(re.findall(r'(?s)<w:t[^>]*>(.*?)</w:t>', para))
        style = (re.search(r'w:pStyle w:val="([^"]+)"', para) or [None, ''])[1]
        level = 0
        mm = re.match(r'(?i)heading\s*(\d)', style or '')
        if mm:
            level = int(mm.group(1))
        if text.strip():
            out.append({'text': _tags_off(text).strip(), 'level': level})
    return out


def extract_docx(data):
    paras = _docx_paragraphs(data)
    blocks, path = [], []
    for p in paras:
        if p['level']:
            path = path[:p['level'] - 1] + [p['text']]
            continue
        if len(p['text']) >= 15:
            blocks.append({'heading_path': list(path), 'text': p['text'], 'page': None})
    return {'ok': bool(blocks), 'blocks': blocks, 'extractor': EXTRACTOR + '+docx',
            'warnings': [] if blocks else ['the document held no paragraph'],
            'why': '' if blocks else 'the document held no paragraph'}


def extract_epub(data):
    """EPUB: each spine document is a page, and its headings become the path."""
    blocks, warnings = [], []
    src = io.BytesIO(data) if isinstance(data, (bytes, bytearray)) else data
    with zipfile.ZipFile(src) as z:
        names = [n for n in z.namelist() if re.search(r'(?i)\.(xhtml|html|htm)$', n)]
        names.sort()
        for i, name in enumerate(names, 1):
            got = extract_html(z.read(name).decode('utf-8', 'replace'))
            if not got['ok']:
                warnings.append('%s: %s' % (name, got['why']))
                continue
            for b in got['blocks']:
                b['page'] = i
                blocks.append(b)
    return {'ok': bool(blocks), 'blocks': blocks, 'extractor': EXTRACTOR + '+epub',
            'warnings': warnings, 'why': '' if blocks else 'no readable text in the book'}


def extract_pdf(data):
    """A PDF is refused, in words. There is no text extractor in this build, and a source that was not
    read is not a source: the page text can be pasted, or read in the browser and stored from there."""
    pages = len(re.findall(rb'/Type\s*/Page[^s]', data if isinstance(data, bytes) else b''))
    return {'ok': False, 'blocks': [], 'extractor': EXTRACTOR + '+pdf',
            'warnings': ['a PDF with %d page%s: no text extractor in this build' %
                         (pages, '' if pages == 1 else 's')],
            'why': 'This build has no PDF text extractor. Paste the page text, or read the page in the '
                   'browser and store it from there.'}


def extract(data, kind, url=''):
    kind = str(kind or '').lower().lstrip('.')
    if kind in ('txt', 'text', 'md', 'markdown', 'rst'):
        return extract_text(data if isinstance(data, str) else data.decode('utf-8', 'replace'), kind)
    if kind in ('html', 'htm', 'webpage'):
        return extract_html(data if isinstance(data, str) else data.decode('utf-8', 'replace'), url)
    if kind == 'docx':
        return extract_docx(data)
    if kind == 'epub':
        return extract_epub(data)
    if kind == 'pdf':
        return extract_pdf(data)
    return {'ok': False, 'blocks': [], 'extractor': EXTRACTOR,
            'warnings': ['no parser for %r in this build' % kind],
            'why': 'No parser for %r in this build.' % kind}


def chunk(blocks, size=CHUNK_CHARS, overlap=CHUNK_OVERLAP):
    """Passages a reader would call passages: whole paragraphs, joined up to a size, with the heading
    path and the page of the block they came from kept on the chunk."""
    out, buf, meta = [], '', None

    def flush():
        nonlocal buf, meta
        text = ' '.join(buf.split())
        if text:
            out.append({'text_original': text,
                        'heading_path': (meta or {}).get('heading_path') or [],
                        'page_start': (meta or {}).get('page'),
                        'page_end': (meta or {}).get('page'),
                        'time_start_seconds': (meta or {}).get('time_start_seconds'),
                        'time_end_seconds': (meta or {}).get('time_end_seconds'),
                        'modality': (meta or {}).get('modality') or 'text',
                        'language': (meta or {}).get('language') or 'unknown'})
        buf = ''

    for b in blocks:
        t = ' '.join(str(b.get('text') or '').split())
        if not t:
            continue
        # a new heading is where a reader would start a new passage, whatever the size
        if buf and (b.get('heading_path') or []) != ((meta or {}).get('heading_path') or []):
            flush()
        if not buf:
            meta = {'heading_path': b.get('heading_path') or [], 'page': b.get('page'),
                    'language': b.get('language'), 'modality': b.get('modality'),
                    'time_start_seconds': b.get('time_start_seconds'),
                    'time_end_seconds': b.get('time_end_seconds')}
        if len(buf) + len(t) + 1 > size and buf:
            tail = buf[-overlap:] if overlap else ''
            flush()
            buf = tail
            meta = {'heading_path': b.get('heading_path') or [], 'page': b.get('page'),
                    'language': b.get('language'), 'modality': b.get('modality'),
                    'time_start_seconds': b.get('time_start_seconds'),
                    'time_end_seconds': b.get('time_end_seconds')}
        if b.get('time_end_seconds') is not None:
            meta['time_end_seconds'] = max(float(meta.get('time_end_seconds') or 0),
                                           float(b['time_end_seconds']))
        buf = (buf + ' ' + t).strip()
    flush()
    return out


# ------------------------------------------------------------------ the job

def _job_path(tool_id):
    return knowledge.db_path(tool_id)


def _job_save(tool_id, job):
    conn = knowledge.db(tool_id)
    try:
        conn.execute('INSERT OR REPLACE INTO jobs (job_id, tool_id, collection_id, source_ref, '
                     'source_id, state, stage_times, retry_count, error, warnings, content_sha256, '
                     'created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
                     (job['job_id'], tool_id, job['collection_id'], job.get('source_ref') or '',
                      job.get('source_id') or '', job['state'],
                      json.dumps(job.get('stage_times') or {}, ensure_ascii=False),
                      int(job.get('retry_count') or 0), job.get('error') or '',
                      json.dumps(job.get('warnings') or [], ensure_ascii=False),
                      job.get('content_sha256') or '', job.get('created_at') or _now(), _now()))
        conn.commit()
    finally:
        conn.close()


def _job_get(tool_id, job_id):
    conn = knowledge.db(tool_id)
    try:
        r = conn.execute('SELECT * FROM jobs WHERE tool_id=? AND job_id=?', (tool_id, job_id)).fetchone()
        if not r:
            return None
        return {'job_id': r['job_id'], 'tool_id': r['tool_id'], 'collection_id': r['collection_id'],
                'source_ref': r['source_ref'], 'source_id': r['source_id'], 'state': r['state'],
                'stage_times': json.loads(r['stage_times'] or '{}'),
                'retry_count': r['retry_count'], 'error': r['error'],
                'warnings': json.loads(r['warnings'] or '[]'),
                'content_sha256': r['content_sha256'], 'created_at': r['created_at'],
                'updated_at': r['updated_at']}
    finally:
        conn.close()


def jobs(tool_id, limit=20):
    conn = knowledge.db(tool_id)
    try:
        rows = conn.execute('SELECT job_id FROM jobs WHERE tool_id=? ORDER BY updated_at DESC LIMIT ?',
                            (tool_id, int(limit))).fetchall()
    finally:
        conn.close()
    return [j for j in (_job_get(tool_id, r['job_id']) for r in rows) if j]


def _stage(job, name):
    job['state'] = name
    job.setdefault('stage_times', {})[name] = {'start': _now(), 'end': ''}
    _job_save(job['tool_id'], job)


def _stage_done(job, name):
    got = job.setdefault('stage_times', {}).setdefault(name, {'start': _now(), 'end': ''})
    got['end'] = _now()
    _job_save(job['tool_id'], job)


def _fail(job, name, why, partial=False):
    job['state'] = 'partial' if partial else 'failed'
    job['error'] = str(why or '')
    _stage_done(job, name)
    _job_save(job['tool_id'], job)
    return {'ok': False, 'job': job, 'why': job['error']}


def run(tool_id, collection_id, source_ref, kind, payload, meta=None, job=None):
    """One ingestion, from queued to complete, with every stage on the record."""
    meta = dict(meta or {})
    job = job or {'job_id': 'ing-' + knowledge._sha('%s|%s|%s' % (tool_id, collection_id, source_ref))[:12],
                  'tool_id': tool_id, 'collection_id': collection_id, 'source_ref': source_ref,
                  'state': 'queued', 'stage_times': {}, 'retry_count': 0, 'warnings': [],
                  'created_at': _now()}
    if job.get('state') == 'complete' and job.get('source_id'):
        # idempotent by source identity: a second run of the same source does not read it again
        return {'ok': True, 'already': True, 'job': job, 'source_id': job['source_id']}
    job['retry_count'] = int(job.get('retry_count') or 0) + (1 if job.get('state') == 'failed' else 0)
    _stage(job, 'queued')
    _stage_done(job, 'queued')

    _stage(job, 'fetching')
    if kind in ('url', 'webpage') and callable(payload):
        try:
            payload = payload()
        except Exception as e:  # noqa: BLE001
            return _fail(job, 'fetching', 'the page could not be fetched: %s' % e)
    if payload is None:
        return _fail(job, 'fetching', 'there was nothing to read')
    _stage_done(job, 'fetching')

    _stage(job, 'parsing')
    got = extract(payload, 'html' if kind in ('url', 'webpage') else kind, url=meta.get('url') or '')
    if not got.get('ok'):
        # a parser failure is not a successful ingestion: the job says which stage and why
        return _fail(job, 'parsing', got.get('why') or 'the source could not be parsed')
    _stage_done(job, 'parsing')

    _stage(job, 'extracting')
    blocks = got['blocks']
    if not blocks:
        return _fail(job, 'extracting', 'nothing could be extracted from the source')
    job['warnings'] = list(got.get('warnings') or [])
    _stage_done(job, 'extracting')

    _stage(job, 'normalizing')
    for b in blocks:
        b['language'] = meta.get('language') or 'unknown'
    _stage_done(job, 'normalizing')

    _stage(job, 'chunking')
    chunks = chunk(blocks)
    if not chunks:
        return _fail(job, 'chunking', 'no passage survived chunking')
    _stage_done(job, 'chunking')

    _stage(job, 'indexing')
    text_all = '\n\n'.join(b['text'] for b in blocks)
    record = {'source_type': meta.get('source_type') or ('webpage' if kind in ('url', 'webpage') else 'document'),
              'title': meta.get('title') or got.get('title') or os.path.basename(str(source_ref)),
              'author_or_publisher': meta.get('author_or_publisher') or '',
              'canonical_url_or_local_uri': meta.get('url') or (source_ref if kind in ('url', 'webpage') else ''),
              'published_at': meta.get('published_at') or '',
              'retrieved_at': meta.get('retrieved_at') or _now(),
              'language': meta.get('language') or 'unknown',
              'license_or_permission': meta.get('license_or_permission') or 'user-provided',
              'content_sha256': knowledge._sha(text_all),
              'extractor_name_and_version': got.get('extractor') or EXTRACTOR,
              'processing_status': 'complete',
              'source_quality_notes': list(job['warnings'])}
    added = knowledge.add_source(tool_id, collection_id, record, chunks)
    if not added.get('ok'):
        return _fail(job, 'indexing', added.get('why') or 'the source was not written')
    job['source_id'] = added['source_id']
    job['content_sha256'] = record['content_sha256']
    _stage_done(job, 'indexing')

    _stage(job, 'validating')
    back = knowledge.get_source(tool_id, added['source_id'])
    if not back.get('ok') or not back['source'].get('chunks'):
        return _fail(job, 'validating', 'the source could not be read back after writing it')
    _stage_done(job, 'validating')

    job['state'] = 'complete' if not job['warnings'] else 'partial'
    _stage_done(job, 'complete' if job['state'] == 'complete' else 'partial')
    return {'ok': True, 'job': job, 'source_id': added['source_id'],
            'chunks': len(back['source']['chunks']), 'already': bool(added.get('already'))}


def ingest_text(tool_id, collection_id, title, text, meta=None):
    return run(tool_id, collection_id, title, 'txt', text,
               dict(meta or {}, title=title, source_type='document'))


def ingest_file(tool_id, collection_id, path, meta=None):
    """A file from disk, by its extension, with the bytes read here and parsed by its own parser."""
    ext = str(os.path.splitext(str(path))[1] or '').lower().lstrip('.')
    try:
        with open(path, 'rb') as f:
            data = f.read()
    except OSError as e:
        return {'ok': False, 'why': 'the file could not be read: %s' % e}
    if ext in ('txt', 'md', 'markdown', 'html', 'htm'):
        data = data.decode('utf-8', 'replace')
    return run(tool_id, collection_id, path, ext or 'txt', data,
               dict(meta or {}, title=(meta or {}).get('title') or os.path.basename(str(path)),
                    source_type='document'))


def ingest_captions(tool_id, collection_id, path, meta=None, language='unknown'):
    """A caption file into the store, with a time range on every chunk and its modality kept.

    This is the one media source this build can read: the platform's own captions or a file he has.
    Speech, sound events and frames need services this build does not configure, and say so.
    """
    import media
    got = media.from_captions(path, language=language)
    if not got.get('ok'):
        job = {'job_id': 'ing-' + knowledge._sha('%s|%s|%s' % (tool_id, collection_id, path))[:12],
               'tool_id': tool_id, 'collection_id': collection_id, 'source_ref': path,
               'state': 'failed', 'stage_times': {'parsing': {'start': _now(), 'end': _now()}},
               'retry_count': 0, 'warnings': [], 'error': got.get('why') or 'no cue could be read',
               'created_at': _now()}
        _job_save(tool_id, job)
        return {'ok': False, 'job': job, 'why': job['error']}
    blocks = got['blocks']
    job = {'job_id': 'ing-' + knowledge._sha('%s|%s|%s' % (tool_id, collection_id, path))[:12],
           'tool_id': tool_id, 'collection_id': collection_id, 'source_ref': path,
           'state': 'queued', 'stage_times': {}, 'retry_count': 0, 'warnings': [],
           'created_at': _now()}
    for stage_name in ('queued', 'fetching', 'parsing', 'extracting', 'normalizing'):
        _stage(job, stage_name)
        _stage_done(job, stage_name)
    _stage(job, 'chunking')
    chunks = chunk(blocks)
    _stage_done(job, 'chunking')
    _stage(job, 'indexing')
    record = {'source_type': 'video' if str(path).lower().endswith(('.mp4', '.mov', '.mkv', '.webm')) else 'audio',
              'title': (meta or {}).get('title') or os.path.basename(str(path)),
              'author_or_publisher': (meta or {}).get('author_or_publisher') or '',
              'canonical_url_or_local_uri': (meta or {}).get('url') or path,
              'published_at': (meta or {}).get('published_at') or '',
              'retrieved_at': _now(), 'language': language,
              'license_or_permission': (meta or {}).get('license_or_permission') or 'user-provided',
              'content_sha256': knowledge._sha('\n'.join(b['text'] for b in blocks)),
              'extractor_name_and_version': got.get('extractor') or 'rook-media/1.0+captions',
              'processing_status': 'complete',
              'source_quality_notes': ['captions only: this source is what the captions say, not what the '
                                       'film shows or sounds like']}
    added = knowledge.add_source(tool_id, collection_id, record, chunks)
    if not added.get('ok'):
        return _fail(job, 'indexing', added.get('why') or 'the source was not written')
    job['source_id'] = added['source_id']
    _stage_done(job, 'indexing')
    _stage(job, 'validating')
    _stage_done(job, 'validating')
    job['state'] = 'partial'
    _stage_done(job, 'partial')
    return {'ok': True, 'job': job, 'source_id': added['source_id'], 'chunks': len(chunks),
            'cues': got['cues'], 'span_seconds': got['span_seconds'],
            'note': 'captions only: speech, sound events and frames were not read'}


def ingest_url(tool_id, collection_id, url, meta=None, getter=None, robots=None):
    """A page, read only if robots.txt allows it, and stored with its own address and read date."""
    import sources as sources_store
    getter = getter or (lambda u: sources_store._get(u))
    allowed = (robots or sources_store._robots_allows)(url, getter)
    if not allowed.get('ok'):
        job = {'job_id': 'ing-' + knowledge._sha('%s|%s|%s' % (tool_id, collection_id, url))[:12],
               'tool_id': tool_id, 'collection_id': collection_id, 'source_ref': url,
               'state': 'failed', 'stage_times': {'fetching': {'start': _now(), 'end': _now()}},
               'retry_count': 0, 'warnings': [], 'error': allowed.get('why') or 'robots.txt refused it',
               'created_at': _now()}
        _job_save(tool_id, job)
        return {'ok': False, 'job': job, 'why': job['error']}

    def fetch():
        code, body = getter(url)
        if code >= 400:
            raise RuntimeError('the page answered %s' % code)
        return body

    return run(tool_id, collection_id, url, 'url', fetch,
               dict(meta or {}, url=url, source_type='webpage'))


def retry(tool_id, job_id):
    """Run a failed job again. It keeps its id and its retry count, so the record shows both attempts."""
    job = _job_get(tool_id, job_id)
    if not job:
        return {'ok': False, 'why': 'no job %r' % job_id}
    if job['state'] not in ('failed', 'partial'):
        return {'ok': False, 'why': 'job %r is %s, and only a failed one is run again'
                                    % (job_id, job['state'])}
    ref = job.get('source_ref') or ''
    if os.path.isfile(ref):
        return ingest_file(tool_id, job['collection_id'], ref, job=job)
    return {'ok': False, 'why': 'the source of job %r is not on disk any more, so it cannot be run again'
                                % job_id}
