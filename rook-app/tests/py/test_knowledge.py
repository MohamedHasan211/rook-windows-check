# -*- coding: utf-8 -*-
"""The knowledge store and ingestion: one sqlite file per tool, FTS5, and every stage on record.

Held here:
  * a source is written once and a second write of the same text says so, by content hash;
  * a chunk keeps its place in the source: heading path, page, modality;
  * the search is BM25 over this tool's collection only, and it never returns another collection's row;
  * the Arabic search form is folded for matching and the stored text is untouched;
  * an ingestion walks the specification's stages in order, and a parser that cannot read a file ends
    the job as failed with the reason, never as a source that was read;
  * a source can be deleted without touching another one.
"""
import json
import os
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['ROOK_DATA'] = tempfile.mkdtemp(prefix='rook-knowledge-')
sys.path.insert(0, os.path.join(ROOT, 'core'))
import ingest  # noqa: E402
import knowledge as K  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


TOOL = 'rook-writing'
TEXT = ('# المقدمة\n\nالناس بتوقف عن الكتابة لأن مفيش حد بيقرا أول صفحة، والأسبوع التاني هو اللي '
        'بيكسرهم.\n\n# الأسباب\n\nواللي بيكمل بيكمل لأن حد رد عليه في أول يوم.')

# ---- the store exists, with FTS5, in its own file for this tool
check(K.fts_available(TOOL), 'FTS5 is not available, so the search is not the one the spec asks for')
check(K.db_path(TOOL).endswith(os.path.join(TOOL, 'marsad.sqlite')),
      'the store is not one file per tool: %r' % K.db_path(TOOL))

# ---- an ingestion, stage by stage
got = ingest.ingest_text(TOOL, 'research', 'ليه الناس بتوقف', TEXT)
check(got['ok'], 'the ingestion failed: %r' % (got.get('why'),))
job = got['job']
check(job['state'] == 'complete', 'the job ended %r, not complete' % job['state'])
order = ['queued', 'fetching', 'parsing', 'extracting', 'normalizing', 'chunking', 'indexing',
         'validating', 'complete']
seen = [s for s in order if s in job['stage_times']]
check(seen == order, 'the stages did not run in the specification\'s order: %r' % seen)
check(all((job['stage_times'][s].get('start') and job['stage_times'][s].get('end')) for s in seen),
      'a stage has no start or no end time')
check(job.get('content_sha256'), 'the job does not record the hash of what it read')

# ---- the source record and the chunks
src = K.get_source(TOOL, got['source_id'])['source']
check(src['source_type'] == 'document' and src['title'] == 'ليه الناس بتوقف',
      'the source record lost its type or its title: %r' % (src.get('title'),))
check(src['canonical_url_or_local_uri'] or src['title'], 'the source has no address and no title')
check(src['retrieved_at'] and src['content_sha256'], 'the source has no read date or no hash')
check(src['extractor_name_and_version'], 'the source does not say which extractor read it')
check(src['language'] == 'unknown' or src['language'], 'the source has no language field')
check(src['chunks'] and src['chunks'][0]['heading_path'] == ['المقدمة'],
      'the chunk lost the heading it sits under: %r' % (src['chunks'][:1],))
check(len(src['chunks']) >= 2, 'the two sections did not become two chunks: %d' % len(src['chunks']))

# ---- the same text twice is one source
again = ingest.ingest_text(TOOL, 'research', 'ليه الناس بتوقف', TEXT)
check(again['ok'] and again.get('already') is not False, 'a second ingestion of the same text was not recognised')
check(K.stats(TOOL)['sources'] == 1, 'the same text was stored twice: %d sources'
      % K.stats(TOOL)['sources'])

# ---- BM25 search over this collection, and the Arabic fold
hit = K.search(TOOL, 'ليه الناس بتوقف عن الكتابة', ['research'])
check(hit['status'] == 'ok' and hit['results'], 'a search for the text in the store found nothing')
check(hit['results'][0]['source_id'] == got['source_id'], 'the search returned another source')
check('[' in (hit['results'][0]['snippet'] or ''), 'the result carries no highlighted snippet')
check(hit['results'][0]['score'] > 0, 'the result carries no score')
# the stored text is untouched by the search form: the original spelling is what a prompt prints
stored = hit['results'][0]['text']
check('الكتابة' in stored, 'the stored text was normalised, so what the prompt prints is not the source')
check(K.ar_norm('إحساس') == K.ar_norm('احساس'), 'the Arabic fold does not treat the two alefs as one letter')

# ---- another tool, and another collection, are never searched
other = K.search(TOOL, 'ليه الناس بتوقف', ['approved_trend_sources'])
check(other['status'] == 'insufficient_evidence', 'a search of an empty collection returned results')
K.db('other-tool').close()
os.makedirs(os.path.dirname(K.db_path('other-tool')), exist_ok=True)
got_other = ingest.ingest_text('other-tool', 'research', 'Shipping', 'shipping rates in the harbour and the fuel')
check(got_other['ok'], 'the other tool could not store its own source')
leak = K.search(TOOL, 'shipping rates harbour', ['research'])
check(not [r for r in leak['results'] if 'harbour' in (r['text'] or '')],
      'a row from another tool came back through this tool\'s search')

# ---- a parser that cannot read the file ends the job as failed, with the reason
pdf = ingest.run(TOOL, 'research', 'x.pdf', 'pdf', b'%PDF-1.4 /Type /Page')
check(pdf['ok'] is False, 'a PDF was reported as read')
check(pdf['job']['state'] == 'failed', 'a PDF ingestion ended %r, not failed' % pdf['job']['state'])
check('PDF' in (pdf['job'].get('error') or ''), 'the failure does not say what could not be read: %r'
      % pdf['job'].get('error'))
check(not [s for s in K.sources(TOOL) if s['title'] == 'x.pdf'], 'a failed ingestion wrote a source')

# ---- DOCX and EPUB, read with the standard library
docx = os.path.join(tempfile.mkdtemp(), 'doc.docx')
with zipfile.ZipFile(docx, 'w') as z:
    z.writestr('word/document.xml',
               '<w:document><w:body>'
               '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>الأسباب</w:t></w:r></w:p>'
               '<w:p><w:r><w:t>الناس بتوقف لأن مفيش حد بيقرا أول صفحة، والأسبوع التاني بيكسرهم.</w:t></w:r></w:p>'
               '</w:body></w:document>')
d = ingest.ingest_file(TOOL, 'research', docx)
check(d['ok'], 'a DOCX could not be read: %r' % (d.get('why'),))
dsrc = K.get_source(TOOL, d['source_id'])['source']
check(dsrc['chunks'][0]['heading_path'] == ['الأسباب'], 'the DOCX heading was not kept: %r'
      % (dsrc['chunks'][:1],))

# ---- delete one source, and only that one
before = K.stats(TOOL)['sources']
gone = K.delete_source(TOOL, got['source_id'])
check(gone['ok'] and gone['chunks_deleted'] >= 2, 'the delete did not take the chunks with it: %r' % gone)
check(K.stats(TOOL)['sources'] == before - 1, 'the delete took another source with it')
check(K.get_source(TOOL, got['source_id'])['ok'] is False, 'the deleted source is still there')
check(K.search('other-tool', 'shipping rates', ['research'])['status'] == 'ok',
      'the other tool lost its own source when this tool deleted one')

print('\n'.join(fails) if fails else
      'the store is one sqlite file per tool with FTS5 and BM25, a source keeps its provenance and its '
      'chunks keep their place, a repeat write is recognised by hash, another tool and another '
      'collection are never searched, the Arabic fold does not touch the stored text, an ingestion '
      'walks the stages in order, a PDF is refused in words instead of being reported as read, and a '
      'delete takes one source and its chunks')
sys.exit(1 if fails else 0)
