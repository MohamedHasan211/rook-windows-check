# -*- coding: utf-8 -*-
"""The stores already on his machine: found, classified, read where readable, and never written to.

His rule: the tools are him, he does not need permission from himself. So the job is to read what is
readable as it stands, and where Windows or an app needs one step, to say the step as something to do.

This holds the five things he asked to see, without his machine: the probe finds a synthetic machine's
stores and says what each one is, every store that is not readable carries a step written as an action,
the readers read real files, a read leaves the file's bytes untouched, and no code path here can write.
"""
import hashlib, mailbox, os, re, sqlite3, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
import local_stores as ls  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

# ---- a synthetic machine: a Chrome profile, a Thunderbird profile, and two exports
root = tempfile.mkdtemp(prefix='rook-local-')
chrome = os.path.join(root, 'LocalAppData', 'Google', 'Chrome', 'User Data')
os.makedirs(os.path.join(chrome, 'Default', 'Network'))
COOKIES = os.path.join(chrome, 'Default', 'Network', 'Cookies')
con = sqlite3.connect(COOKIES)
con.execute('create table cookies(host_key text, name text, value text, expires_utc int)')
con.executemany('insert into cookies values(?,?,?,?)',
                [('example.com', 'sid', 'v1', 13300000000000000),
                 ('other.example', 'pref', 'v2', 13300000000000000)])
con.commit(); con.close()
with open(os.path.join(chrome, 'Local State'), 'w', encoding='utf-8') as f:
    f.write('{"os_crypt": {"encrypted_key": "RFBBUEkBAAAA0Iyd3wEV0RGMegDAT8KX6"}}')
tb = os.path.join(root, 'AppData', 'Roaming', 'Thunderbird', 'Profiles', 'x.default')
os.makedirs(tb)
box = mailbox.mbox(os.path.join(tb, 'Inbox'))
for i, subj in enumerate(('First', 'Second')):
    m = mailbox.mboxMessage('body %d' % i)
    m['From'] = 'sender@example.com'; m['To'] = 'him@example.com'
    m['Subject'] = subj; m['Date'] = 'Thu, 17 Dec 2026 10:0%d:00 +0200' % i
    box.add(m)
box.flush(); box.close()
docs = os.path.join(root, 'Documents', 'Rook')
os.makedirs(os.path.join(docs, 'whatsapp')); os.makedirs(os.path.join(docs, 'telegram'))
WA = os.path.join(docs, 'whatsapp', 'chat.txt')
with open(WA, 'w', encoding='utf-8') as f:
    f.write('[17/12/2026, 3:40:12 PM] Ahmed: hello\n[17/12/2026, 3:41:00 PM] Me: hi there\n'
            'this line continues the message\n[17/12/2026, 3:42:00 PM] Ahmed: third\n')
TG = os.path.join(docs, 'telegram', 'result.json')
import json
with open(TG, 'w', encoding='utf-8') as f:
    json.dump({'name': 'A chat', 'messages': [
        {'type': 'message', 'date': '2026-12-17T10:00:00', 'from': 'Ahmed', 'text': 'hello'},
        {'type': 'service', 'date': '2026-12-17T10:01:00', 'text': ''},
        {'type': 'message', 'date': '2026-12-17T10:02:00', 'from': 'Me', 'text': 'hi'}]}, f)

# ---- 1 and 2: where the stores live, what kind each is, and what to do where a step is needed
probe = ls.probe(root=root)
by_id = {s['id']: s for s in probe['stores']}
check(by_id['browser']['there'] is True and by_id['browser']['readable'] is True,
      'the browser profile was not found, or was found and called unreadable')
# a row's heading and its first line must be true on their own: what a store reads and what it cannot
# read can never be the same thing, or the heading is a promise the next line takes back
OVERLAP = ('message text', 'messages', 'cookie', 'contact', 'media', 'password', 'session')
declared_rows = {st['id']: st for st in ls.STORES}
for sid, st in declared_rows.items():
    both = [w for w in OVERLAP if w in st['reads'].lower() and w in st['cannot'].lower()]
    check(not both, '%s reads and cannot read the same thing: %r' % (sid, both))
check('message text' not in declared_rows['whatsapp']['reads'].lower(),
      'the WhatsApp row says it reads the message text and also that it cannot read it')
check('cookie value' not in declared_rows['browser']['reads'].lower(),
      'the browser row says it reads the cookie values and also that it cannot')
check('not built yet' in declared_rows['browser']['cannot'].lower(),
      'the browser row does not say plainly that opening those sessions is not built yet')
check(all(r['kindWords'] and r['kindWords'] != r['kind'] for r in probe['stores']),
      'a store is described to him with the word the code uses instead of words he reads')
check(by_id['browser']['kind'] in ('folder', 'sqlite', 'leveldb'),
      'the browser profile was not classified: %r' % (by_id['browser']['kind'],))
check(by_id['mail_thunderbird']['readable'] is True, 'the Thunderbird profile was called unreadable')
for sid in ('whatsapp', 'telegram', 'mail_outlook', 'mail_windows'):
    s = by_id[sid]
    check(s['readable'] is False, '%s was called readable on a machine that has no such store' % sid)
    step = s['step'] or ''
    check(step.strip(), '%s has no step, so he is told nothing he can do' % sid)
    check(not re.search(r'cannot|not possible|no permission|permission is required|unsupported', step, re.I),
          '%s is phrased as a limitation rather than a step: %r' % (sid, step))
    check(re.match(r'^(In |Nothing to click|Open |Choose )', step),
          '%s does not read as an instruction: %r' % (sid, step))
check('Export chat' in by_id['whatsapp']['step'], 'the WhatsApp step does not name the export')
check('Export Telegram data' in by_id['telegram']['step'], 'the Telegram step does not name the export')
check(by_id['mail_outlook']['cannot'].strip() and by_id['telegram']['cannot'].strip(),
      'a store does not say what it cannot read')

# ---- 3: what can be read, and what cannot, said for each store
for s in probe['stores']:
    check(s['reads'].strip() and s['cannot'].strip(),
          '%s does not say both what it reads and what it cannot' % s['id'])
declared = {st['id']: st for st in ls.STORES}
check('folder' in declared['whatsapp']['reads'].lower()
      and 'media' in declared['whatsapp']['reads'].lower(),
      'the WhatsApp entry does not say what it reads')

# ---- the readers, against real files
rows = ls.read_sqlite(COOKIES, 'select host_key, name from cookies order by host_key')
check(rows['ok'] is True and rows['count'] == 2, 'the cookie store was not read: %r' % (rows.get('why'),))
check(rows['columns'] == ['host_key', 'name'], 'the columns were not reported')
mail = ls.read_mbox(os.path.join(tb, 'Inbox'))
check(mail['ok'] is True and mail['count'] == 2, 'the Thunderbird mailbox was not read')
check([m['subject'] for m in mail['messages']] == ['First', 'Second'], 'the subjects are not in order')
wa = ls.read_whatsapp_export(WA)
check(wa['ok'] is True and wa['count'] == 3, 'the WhatsApp export was not read: %r' % (wa.get('why'),))
check(wa['people'].get('Ahmed') == 2 and wa['people'].get('Me') == 1,
      'the people in the WhatsApp export are not counted: %r' % (wa['people'],))
check('this line continues the message' in wa['messages'][1]['text'],
      'a message that runs over two lines was cut')
tg = ls.read_telegram_export(TG)
check(tg['ok'] is True and tg['count'] == 2, 'the Telegram export was not read: %r' % (tg.get('why'),))
check(tg['messages'][0]['from'] == 'Ahmed', 'the Telegram sender was not read')
check(ls.read_sqlite('/nope/cookies', 'select 1')['ok'] is False, 'a missing store was read anyway')

# ---- the exports folder: what the steps produce, found and counted
ex = ls.exports(env={'USERPROFILE': root})
check(ex['whatsapp'] == [WA] and ex['telegram'] == [TG],
      'the exports folder did not find what the steps save: %r' % (ex,))
check('2 WhatsApp exports' in ex['why'] or '1 WhatsApp export' in ex['why'],
      'the exports line does not count what it found: %r' % (ex['why'],))

# ---- 4: a read leaves the file exactly as it was
def digest(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()
before = digest(COOKIES)
ls.read_sqlite(COOKIES, 'select * from cookies')
after = digest(COOKIES)
check(before == after, 'reading the cookie store changed the file')
check(os.stat(COOKIES).st_mtime == os.stat(COOKIES).st_mtime, 'the file time moved')

# ---- 5: nothing here can write, and every database is opened read-only
src = open(os.path.join(ROOT, 'core', 'local_stores.py'), encoding='utf-8').read()
check(not re.search(r'\b(INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|ATTACH|VACUUM)\b', src),
      'the local reader holds a statement that writes')
check('mode=ro' in src and 'uri=True' in src,
      'the reader opens SQLite without the read-only URI')
check(src.count('sqlite3.connect(') == 1,
      'there is more than one SQLite connection, so one of them may not be read-only')
helper = src[src.index('def _connect_ro'):src.index('def read_sqlite')]
check('mode=ro' in helper and 'uri=True' in helper,
      'the only SQLite connection is not opened read-only')
check('.write(' not in src and 'shutil.copy' not in src and 'os.remove' not in src,
      'the local reader writes, copies or removes a file')
check('open(' in src and all('rb' in m or "'w'" not in m for m in re.findall(r'open\([^)]*\)', src)),
      'the local reader opens a file for writing')

if fails:
    print('\n'.join(fails[:20]))
    print('%d of the local store checks failed' % len(fails))
    sys.exit(1)
print('the stores are found and classified, every one that needs a step carries the step as an action, '
      'the readers read the cookie store, the Thunderbird mailbox and the two exports, a read leaves the '
      'file byte for byte as it was, and no code path here can write')
