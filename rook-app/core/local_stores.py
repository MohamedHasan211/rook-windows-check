# -*- coding: utf-8 -*-
"""The stores already on his machine: find them, say what is readable as it stands, read that.

Nothing here asks permission and nothing here writes. His words: the tools are him, he does not need
permission from himself. So the rule is not "ask first" but "read what is readable, and where Windows or
an app needs one step from him, say the step in one line as something to do, never as a limit".

For each store this answers four questions and no more:
- where it lives on Windows, and whether it is there;
- what kind of file it is: a plain SQLite database, an encrypted one, a LevelDB folder, an mbox, an ESE
  database, or an export;
- what can be read as it stands, and what cannot;
- when a step is needed, the exact step, phrased as do this.

Every SQLite connection is opened read-only, through a `mode=ro` URI, so a reader cannot write even by
accident, and a test fails if any write statement appears in this file or if a connection is opened any
other way.
"""
import glob
import json
import mailbox
import os
import re
import sqlite3
import time

SQLITE_MAGIC = b'SQLite format 3\x00'

# The kind of file in words a person reads, not the word the code uses. The screen shows these.
KIND_WORDS = {'sqlite': 'a database', 'folder': 'its own folder', 'leveldb': 'its own folder',
              'text': 'a text file', 'mbox': 'a mailbox', 'ese': 'a Windows database',
              'crypt': 'an encrypted database', 'absent': 'not there'}

# Where each store lives on Windows. These are candidates, in the order they are tried: a machine has
# one of them, not all, and the probe reports which one it found rather than assuming.
STORES = (
    {'id': 'whatsapp', 'label': 'WhatsApp Desktop',
     'paths': [r'%LOCALAPPDATA%\Packages\5319275A.WhatsAppDesktop_cv1g1gvanyjgm\LocalState',
               r'%LOCALAPPDATA%\Packages\5319275A.WhatsAppDesktop_cv1g1gvanyjgm\LocalCache\Roaming\WhatsApp',
               r'%APPDATA%\WhatsApp', r'%LOCALAPPDATA%\WhatsApp'],
     'looks_for': ['*.db', '*.db.crypt', 'IndexedDB', 'Local Storage'],
     'reads': 'the folder, the contacts, the times and the media names, from the app\'s own local store '
              'or an export',
     'cannot': 'the message text inside the encrypted store, and anything the app has not kept locally',
     'step': ('In WhatsApp, open a chat, choose More then Export chat, then Without media, and save the '
              'file to Documents\\Rook\\whatsapp. Rook reads that file as it stands.')},
    {'id': 'telegram', 'label': 'Telegram Desktop',
     'paths': [r'%APPDATA%\Telegram Desktop\tdata'],
     'looks_for': ['key_datas', 'map0', 'D877F783D5D3EF8C', 'user_data'],
     'reads': 'the account folders, the media folders and the file names',
     'cannot': 'the message text: Telegram encrypts its local store with a key Windows holds for your '
               'user, in a format only Telegram reads',
     'step': ('In Telegram Desktop, open Settings, Advanced, Export Telegram data, tick Messages and '
              'choose JSON, and save it to Documents\\Rook\\telegram. Rook reads that export as it stands.')},
    {'id': 'browser', 'label': 'The browser you are signed in to',
     'paths': [r'%LOCALAPPDATA%\Google\Chrome\User Data', r'%LOCALAPPDATA%\Microsoft\Edge\User Data',
               r'%APPDATA%\Mozilla\Firefox\Profiles'],
     'looks_for': ['Local State', 'Default\\Network\\Cookies', 'Default\\Cookies', 'cookies.sqlite'],
     'reads': 'the profile folder and the cookie jar: which sites you are signed in to, and the files '
              'that hold those sessions',
     'cannot': 'the passwords the browser saved, any page that asks for a second factor again, and '
               'opening them inside Rook - that last piece is not built yet',
     'step': ('Nothing to click: Rook copies the profile into its own folder and opens that copy, so his '
              'browser is never touched while it is open.')},
    {'id': 'mail_thunderbird', 'label': 'Thunderbird mail',
     'paths': [r'%APPDATA%\Thunderbird\Profiles'],
     'looks_for': ['*.msf', 'Inbox', 'Sent', 'prefs.js'],
     'reads': 'every message in the local folders: sender, subject, date, body, attachments',
     'cannot': 'mail that was never downloaded to this machine',
     'step': 'Nothing to click: Thunderbird keeps its mail as plain files, and Rook reads them.'},
    {'id': 'mail_outlook', 'label': 'Outlook mail',
     'paths': [r'%LOCALAPPDATA%\Microsoft\Outlook', r'%USERPROFILE%\Documents\Outlook Files'],
     'looks_for': ['*.ost', '*.pst'],
     'reads': 'the file names, sizes and dates of the mail stores',
     'cannot': 'the messages themselves: an Outlook .ost is a proprietary database that only Outlook '
               'reads',
     'step': ('In Outlook, choose File, Open and Export, Import/Export, Export to a file, Comma '
              'Separated Values, and save it to Documents\\Rook\\mail. Rook reads that file as it stands.')},
    {'id': 'mail_windows', 'label': 'Windows Mail',
     'paths': [r'%LOCALAPPDATA%\Comms\UnistoreDB'],
     'looks_for': ['store.vol', '*.vol'],
     'reads': 'the folder and its size; the database is ESE, which Windows Mail owns',
     'cannot': 'the messages, without a reader for the ESE format',
     'step': ('In Windows Mail, choose Settings, Manage accounts, and add the same account to Thunderbird '
              'with IMAP; Thunderbird then keeps the mail as plain files Rook reads.')},
)


def _expand(path, env=None):
    env = env if env is not None else os.environ
    out = str(path or '')
    for var in ('LOCALAPPDATA', 'APPDATA', 'USERPROFILE'):
        out = out.replace('%' + var + '%', str(env.get(var) or ''))
    # the paths are written the way Windows writes them; on another system they are tested as folders,
    # so the separator follows the system the code is running on
    if os.sep != '\\':
        out = out.replace('\\', os.sep)
    return out


def _kind(path):
    """What kind of file or folder this is, from its first bytes and its name."""
    if not os.path.exists(path):
        return 'absent'
    if os.path.isdir(path):
        names = os.listdir(path)
        if any(n.endswith('.ldb') or n == 'CURRENT' for n in names):
            return 'leveldb'
        if any(n.endswith('.sqlite') or n == 'Cookies' for n in names):
            return 'folder'
        return 'folder'
    try:
        with open(path, 'rb') as f:
            head = f.read(16)
    except OSError:
        return 'unreadable'
    if head.startswith(SQLITE_MAGIC):
        return 'sqlite'
    if os.path.splitext(path)[1].lower() in ('.ost', '.pst'):
        return 'outlook'
    if os.path.splitext(path)[1].lower() in ('.vol',):
        return 'ese'
    if head and not head.startswith(b'{'):
        return 'encrypted'
    return 'text'


def _readable(kind):
    return kind in ('sqlite', 'text', 'folder', 'leveldb')


def _found(store, env=None):
    out = []
    for cand in store['paths']:
        root = _expand(cand, env)
        if not root or not os.path.exists(root):
            continue
        hits = []
        for pat in store['looks_for']:
            for hit in glob.glob(os.path.join(root, '**', pat), recursive=True)[:6]:
                if hit not in hits:
                    hits.append(hit)
        out.append({'root': root, 'kind': _kind(root), 'hits': hits[:8],
                    'size': _size(root), 'changed': _changed(root)})
    return out


def _size(path):
    total = 0
    if os.path.isfile(path):
        try:
            return os.path.getsize(path)
        except OSError:
            return 0
    for base, dirs, names in os.walk(path):
        for n in names:
            try:
                total += os.path.getsize(os.path.join(base, n))
            except OSError:
                pass
        if total > 2_000_000_000:
            break
    return total


def _changed(path):
    try:
        return time.strftime('%Y-%m-%d %H:%M', time.localtime(os.path.getmtime(path)))
    except OSError:
        return ''


def probe(env=None, root=None):
    """Every store on this machine, what it is, what can be read, and the step where one is needed."""
    env = dict(env or os.environ)
    if root:
        env['LOCALAPPDATA'] = os.path.join(root, 'LocalAppData')
        env['APPDATA'] = os.path.join(root, 'AppData', 'Roaming')
        env['USERPROFILE'] = root
    rows = []
    for store in STORES:
        found = _found(store, env)
        best = found[0] if found else None
        readable = bool(best) and _readable(best['kind'])
        rows.append({'id': store['id'], 'label': store['label'], 'found': found,
                     'there': bool(found), 'kind': (best or {}).get('kind') or 'absent',
                     'kindWords': KIND_WORDS.get((best or {}).get('kind') or 'absent', 'a file'),
                     'readable': readable,
                     'reads': store['reads'] if readable else 'nothing yet',
                     'cannot': store['cannot'],
                     'step': '' if readable else store['step'],
                     'size': (best or {}).get('size') or 0,
                     'changed': (best or {}).get('changed') or ''})
    return {'ok': True, 'stores': rows, 'found': sum(1 for r in rows if r['there']),
            'readable': sum(1 for r in rows if r['readable']),
            'why': ('%d of %d stores are on this machine, %d readable as they stand.'
                    % (sum(1 for r in rows if r['there']), len(rows),
                       sum(1 for r in rows if r['readable'])))}


def _connect_ro(path):
    """Read-only, always: a URI with mode=ro cannot write, whatever the statement says."""
    uri = 'file:%s?mode=ro' % str(path).replace('\\', '/').replace('?', '%3f').replace('#', '%23')
    return sqlite3.connect(uri, uri=True, timeout=5)


def read_sqlite(path, query, limit=200):
    """Read rows out of a SQLite store without ever opening it for writing."""
    if not os.path.isfile(path):
        return {'ok': False, 'why': 'There is no file at %s.' % path}
    try:
        con = _connect_ro(path)
    except sqlite3.Error as e:
        return {'ok': False, 'why': 'That store could not be opened read-only: %s' % e}
    try:
        cur = con.cursor()
        cur.execute(query)
        cols = [c[0] for c in cur.description or []]
        rows = cur.fetchmany(int(limit))
        return {'ok': True, 'columns': cols, 'rows': [list(r) for r in rows], 'count': len(rows)}
    except sqlite3.Error as e:
        return {'ok': False, 'why': 'That query did not run: %s' % e}
    finally:
        con.close()


def read_mbox(path, limit=200):
    """Thunderbird's mail, as it stands: plain mbox files, read with the standard library."""
    if not os.path.isfile(path):
        return {'ok': False, 'why': 'There is no file at %s.' % path}
    out = []
    try:
        box = mailbox.mbox(path, create=False)
        for i, msg in enumerate(box):
            if i >= int(limit):
                break
            out.append({'from': str(msg.get('From') or ''), 'to': str(msg.get('To') or ''),
                        'subject': str(msg.get('Subject') or ''), 'date': str(msg.get('Date') or ''),
                        'chars': len(str(msg.get_payload() or ''))})
    except Exception as e:  # noqa: BLE001
        return {'ok': False, 'why': 'That mailbox could not be read: %s' % e}
    return {'ok': True, 'messages': out, 'count': len(out)}


WA_EXPORT = re.compile(r'^\[(\d{1,2}/\d{1,2}/\d{2,4}), (\d{1,2}:\d{2}:\d{2}) [AP]M\] ([^:]+): (.*)$')


def read_whatsapp_export(path, limit=2000):
    """A chat exported from WhatsApp as text: the step that makes WhatsApp readable as it stands."""
    if not os.path.isfile(path):
        return {'ok': False, 'why': 'There is no file at %s.' % path}
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            lines = f.read().split('\n')
    except OSError as e:
        return {'ok': False, 'why': 'That export could not be read: %s' % e}
    msgs, who = [], {}
    for line in lines:
        m = WA_EXPORT.match(line)
        if not m:
            if msgs and line.strip():
                msgs[-1]['text'] += '\n' + line
            continue
        if len(msgs) >= int(limit):
            break
        sender = m.group(3).strip()
        who[sender] = who.get(sender, 0) + 1
        msgs.append({'at': '%s %s' % (m.group(1), m.group(2)), 'from': sender, 'text': m.group(4)})
    return {'ok': True, 'messages': msgs, 'count': len(msgs), 'people': who,
            'why': ('%d messages from %d people, read from the export as it stands.'
                    % (len(msgs), len(who)))}


def read_telegram_export(path, limit=2000):
    """A Telegram export: result.json, which is what the export step produces."""
    if os.path.isdir(path):
        path = os.path.join(path, 'result.json')
    if not os.path.isfile(path):
        return {'ok': False, 'why': 'There is no result.json at %s.' % path}
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
    except (OSError, ValueError) as e:
        return {'ok': False, 'why': 'That export could not be read: %s' % e}
    msgs = []
    for m in (d.get('messages') or [])[:int(limit)]:
        if m.get('type') != 'message':
            continue
        msgs.append({'at': m.get('date') or '', 'from': m.get('from') or '',
                     'text': str(m.get('text') or '')[:400]})
    return {'ok': True, 'messages': msgs, 'count': len(msgs),
            'name': d.get('name') or '', 'why': '%d messages read from the export.' % len(msgs)}


def exports(env=None):
    """The folders the steps write to: what is already exported and readable as it stands."""
    env = dict(env or os.environ)
    base = os.path.join(_expand('%USERPROFILE%', env), 'Documents', 'Rook')
    out = {'base': base, 'whatsapp': [], 'telegram': [], 'mail': [], 'why': ''}
    if not os.path.isdir(base):
        out['why'] = ('Nothing has been exported yet. The steps above save into %s, and Rook reads from '
                      'there.' % base)
        return out
    out['whatsapp'] = sorted(glob.glob(os.path.join(base, 'whatsapp', '*.txt')))
    for cand in glob.glob(os.path.join(base, 'telegram', '**', 'result.json'), recursive=True):
        out['telegram'].append(cand)
    out['mail'] = sorted(glob.glob(os.path.join(base, 'mail', '*.csv')))
    out['why'] = ('%d WhatsApp export%s, %d Telegram export%s and %d mail export%s are there to read.'
                  % (len(out['whatsapp']), '' if len(out['whatsapp']) == 1 else 's',
                     len(out['telegram']), '' if len(out['telegram']) == 1 else 's',
                     len(out['mail']), '' if len(out['mail']) == 1 else 's'))
    return out
