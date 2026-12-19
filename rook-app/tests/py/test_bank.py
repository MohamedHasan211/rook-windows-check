# -*- coding: utf-8 -*-
"""The bank's rule at the point of use: a file from the bank cannot go into a piece until it carries
its licence, the day it was read or granted, and where it came from. The card said so and nothing
enforced it, which makes the sentence a lie the moment an item is used."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
os.environ['ROOK_DATA'] = tempfile.mkdtemp(prefix='rook-bank-')
import bank  # noqa: E402
import rooklib  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


PIECE = os.path.join(tempfile.mkdtemp(prefix='rook-bank-media-'), 'piece.png')
open(PIECE, 'wb').write(b'not really a png')

# ---- 1. an item missing the three is refused at the point of use, and the fields are named
added = bank.add({'name': 'piece.png', 'kind': 'photo', 'path': PIECE})
check(added['ok'] is True, 'the item was not added: %r' % (added,))
use = bank.check_use({'path': PIECE})
check(use['ok'] is False, 'a file with no licence went into a piece')
check(use.get('in_bank') is True, 'the refusal does not say the file is in the bank')
check(use.get('refused_by') == 'the material bank', 'the refusal does not name who refused it')
check('cannot go into a piece yet' in use.get('why', ''), 'the refusal does not say it cannot be used: %r' % use.get('why'))
for field in ('the licence', 'the day the licence was read or granted', 'where it came from'):
    check(field in use.get('why', ''), 'the refusal does not name %r: %r' % (field, use.get('why')))
    check(any(field in m for m in use.get('missing', [])),
          'the missing list does not carry %r: %r' % (field, use.get('missing')))
check('Nothing was judged and nothing was filed' in use.get('why', ''),
      'the refusal does not say nothing happened: %r' % use.get('why'))

# ---- 2. one field at a time: it stays refused until all three are written
item_id = added['item']['id']
bank.update({'id': item_id, 'licence': 'SIL Open Font License 1.1'})
part = bank.check_use({'path': PIECE})
check(part['ok'] is False, 'the file was allowed with only the licence written')
check('the licence' not in part.get('missing', []), 'a written licence is still reported missing')
check('where it came from' in part.get('missing', []), 'the source is not reported missing')
bank.update({'id': item_id, 'date': '2026-12-17'})
still = bank.check_use({'path': PIECE})
check(still['ok'] is False, 'the file was allowed with the source still empty')
bank.update({'id': item_id, 'from': 'his own camera, 2026-12-17'})
good = bank.check_use({'path': PIECE})
check(good['ok'] is True, 'a file with all three was refused: %r' % (good,))
check(good.get('in_bank') is True, 'an allowed item does not say it is in the bank')

# ---- 3. a file that is not in the bank is not the bank's to refuse
outside = bank.check_use({'path': os.path.join(os.path.dirname(PIECE), 'not-in-the-bank.png')})
check(outside['ok'] is True and outside.get('in_bank') is False,
      'the bank refused a file it does not hold: %r' % (outside,))
check(bank.check_use({'path': ''})['ok'] is True, 'the bank refused when no file was named')

# ---- 4. the point of use itself: the verdict refuses before it measures anything
os.environ['ROOK_DATA'] = tempfile.mkdtemp(prefix='rook-bank-gate-')
import importlib  # noqa: E402
importlib.reload(bank)
second = os.path.join(tempfile.mkdtemp(prefix='rook-bank-media2-'), 'unlicensed.png')
open(second, 'wb').write(b'not really a png either')
rooklib.dispatch('/api/bank', {'action': 'add', 'name': 'unlicensed.png', 'kind': 'photo', 'path': second})
refused = rooklib.dispatch('/api/judge-piece', {'file_path': second, 'file_name': 'unlicensed.png',
                                               'piece_type': 'reel', 'platform': 'instagram',
                                               'facts': {}})
check(refused.get('ok') is False, 'the verdict judged a piece whose file the bank refuses: %r' % (refused,))
check(refused.get('refused_by') == 'the material bank', 'the verdict refusal does not name the bank')
check('the licence' in refused.get('why', ''), 'the verdict refusal does not name the fields: %r' % refused.get('why'))
check('layers' not in refused, 'the verdict was still built for a refused file')
check(refused.get('file_name') == 'unlicensed.png', 'the refusal does not name the file')

# and the same call gets past the bank once the three are written
items = bank.load()['items']
bank.update({'id': items[0]['id'], 'licence': 'CC BY 4.0', 'date': '2026-12-17',
             'from': 'his own camera, 2026-12-17'})
past = rooklib.dispatch('/api/judge-piece', {'file_path': second, 'file_name': 'unlicensed.png',
                                            'piece_type': 'reel', 'platform': 'instagram',
                                            'facts': {}})
check(past.get('refused_by') != 'the material bank',
      'the bank refused a file whose three fields are written: %r' % (past.get('why'),))

# ---- 5. the card says where the rule is kept, and the screen sends the path the gate reads
app_js = open(os.path.join(ROOT, 'ui', 'app.js'), encoding='utf-8').read()
check('refused at the piece gate' in app_js, 'the bank card does not say where the rule is enforced')
check("file_path: String(path)" in app_js, 'the screen does not send the path the gate matches on')
check("route('bank'" in app_js, 'the bank card never asks the core for the bank')

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the bank at the point of use: a file from the bank is refused until its licence, its date and '
      'its source are written, the fields are named, and the verdict refuses before it measures')
