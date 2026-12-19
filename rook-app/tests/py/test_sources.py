# -*- coding: utf-8 -*-
"""The material: nothing in without a source, the passage that answers a rule, and its source in the prompt.

The charter's rule is that nothing enters without a source. This holds the machinery that rule needs:
a store that refuses a passage with no page, no author and no title; a hash, a date and an author kept
with what was read; a lookup that returns the passage answering a rule and returns nothing when it has
none; a prompt slot that prints the passage with its source beside it; and a fetch that reads
robots.txt before it reads the page. No network here: the fetcher is driven with a stub.
"""
import json, os, re, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-sources-')
os.environ['ROOK_DATA'] = data
import sources  # noqa: E402
import layer_prompts  # noqa: E402
import layers  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

TYPE = 'Facebook photo post'
TABLE = layers.table_for(TYPE)
TEXT = ('A pillar is one big subject a brand stands on. Exactly one pillar per piece keeps the piece '
        'honest and readable, and two pillars in one piece make the reader unsure what it was about.')

# ---- nothing enters without a source
r = sources.add_text(TEXT)
check(r.get('ok') is False and 'Nothing enters the store without one' in (r.get('why') or ''),
      'a passage with no page, author or title was stored: %r' % (r,))
r = sources.add_text('too short', url='https://example.org/x')
check(r.get('ok') is False, 'a three-word fragment was stored as a source')

# ---- a source keeps what was read, its hash, the date, and who wrote it
r = sources.add_text(TEXT, url='https://example.org/pillars', title='Pillars', author='A Writer',
                     read_on='2026-12-17')
check(r.get('ok') is True and r['source']['sha256'], 'the source was not stored with a hash')
check(r['source']['author'] == 'A Writer' and r['source']['read_on'] == '2026-12-17',
      'the author or the date read was not kept')
check(sources.state()['count'] == 1, 'the store holds %d sources, not 1' % sources.state()['count'])
again = sources.add_text(TEXT, url='https://example.org/pillars', title='Pillars', author='A Writer')
check(again.get('already') is True, 'the same text was stored twice')

# ---- the passage that answers the rule, and nothing when there is no answer
got = sources.search('Exactly one pillar from the strategy statement.')
check(bool(got) and 'one big subject' in got[0]['text'], 'the passage answering the rule was not found')
check(got[0]['source']['author'] == 'A Writer' and got[0]['source']['url'],
      'the passage came back without its source')
check(sources.passage_for('the tax treatment of a holding company in another country') is None,
      'a rule the store knows nothing about got a passage anyway')

# ---- the prompt prints the passage with its source beside it, and the rule is still the table's
prompt = layer_prompts.prompts_for(TYPE, source_for=sources.passage_for)['prompts'][0]
check('What the material says, with its source' in prompt, 'the prompt has no material slot')
check('one big subject' in prompt, 'the passage is not in the prompt')
check('Source: Pillars, A Writer, https://example.org/pillars, read 2026-12-17' in prompt,
      'the passage is in the prompt without its source beside it: %r'
      % ([l for l in prompt.split('\n') if 'Source:' in l][:3],))
rule = TABLE['layers'][0]['prompt']['rule']
check(rule in prompt, 'the material slot pushed the table\u2019s rule out of the prompt')
check('This is quoted, not written here' in prompt,
      'the prompt does not say the passage is quoted rather than written')

# ---- with an empty store the prompt says so instead of printing a passage
real = sources._read
sources._read = lambda: []
try:
    empty = layer_prompts.prompts_for(TYPE, source_for=sources.passage_for)['prompts'][0]
finally:
    sources._read = real
check('Nothing in the store answers this layer\u2019s rule' in empty,
      'an empty store did not say it has no answer')

# ---- the fetch asks robots.txt first, and stores only what it was allowed to read
def page_getter(robots_code, robots_body, page_body, page_code=200):
    def get(url):
        if url.endswith('/robots.txt'):
            return robots_code, robots_body
        return page_code, page_body
    return get

PAGE = ('<html><head><title>How pillars work</title></head><body><p>' + TEXT + '</p>'
        '<script>bad()</script></body></html>')
blocked = sources.fetch('https://example.org/private', getter=page_getter(200, 'User-agent: *\nDisallow: /', PAGE))
check(blocked.get('ok') is False and 'robots.txt' in (blocked.get('why') or ''),
      'a page robots.txt disallows was fetched: %r' % (blocked,))
check(sources.state()['count'] == 1, 'a refused fetch stored something')
allowed = sources.fetch('https://example.org/pillars-page',
                        getter=page_getter(200, 'User-agent: *\nDisallow: /admin', PAGE))
check(allowed.get('ok') is True and allowed.get('fetched') is True,
      'an allowed page was not stored: %r' % (allowed.get('why'),))
check(sources.state()['count'] == 2, 'the allowed page is not in the store')
row = [x for x in sources.state()['sources'] if 'pillars-page' in str(x.get('url'))][0]
check(row['title'] == 'How pillars work', 'the page title was not read: %r' % (row['title'],))
check(row['read_on'], 'the date the page was read was not kept')
check('bad()' not in json.dumps(sources.search('pillars')), 'a script from the page is in the store')


# ---- what his browser read goes in through the same store, with its source and how it was read
before = sources.state()['count']
br = sources.from_reader('https://example.org/read-in-browser',
                         'A long enough passage about one subject per piece, read in his own browser '
                         'session so the page is the page he sees.', 'A page', 'A Writer')
check(br.get('ok') is True and br.get('via') == 'his browser session',
      'a page read in the browser was not stored: %r' % (br.get('why'),))
check(sources.state()['count'] == before + 1, 'the browser read is not in the store')
row = [x for x in sources.state()['sources'] if 'read-in-browser' in str(x.get('url'))][0]
check(row['kind'] == 'browser' and row['read_on'], 'the browser read kept no kind or no date')
check(sources.from_reader('', 'text')['ok'] is False, 'a browser read with no address was stored')
check(sources.from_reader('https://example.org/x', 'short')['ok'] is False,
      'a browser read with almost no text was stored')

if fails:
    print('\n'.join(fails[:20]))
    if len(fails) > 20:
        print('... and %d more' % (len(fails) - 20))
    sys.exit(1)
print('nothing enters without a source; the hash, the date and the author are kept; the passage that '
      'answers a rule comes back with its source and a rule with no answer gets none; the prompt prints '
      'it with the source beside it and the table\u2019s rule unchanged; robots.txt is read before the '
      'page')
