# -*- coding: utf-8 -*-
"""The gate can reach a pass on the copy path, and the piece says why when it cannot.

Before 20 December it could not. Four rules were unreachable from the copy path - L2 and L10 wanted a
picture, L3 wanted colours from a screen the gate screen does not have, L9 wanted a report page the
gate screen does not draw - and every one of them was counted as a check that did not run. On top of
that the checks that are his to make (is the post live, is the account and time zone right, does the
tracked address land where he meant) could only ever say "not a pass": there was no way to answer
them.

Now: a rule that does not apply to the piece is not applicable, with the reason; a rule that is his
to answer is asked on the gate screen and, once he answers it, is on the record as his; and a rule the
gate cannot read from what it was given still says so and still blocks the pass. This holds all three,
and the pass itself, from a cold record with no kit, no piece and nothing published.
"""
import os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-copy-pass-')
os.environ['ROOK_DATA'] = data
import rooklib  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

# a cold record: the two numbers, and nothing else. No kit, no piece, no reading on any platform.
rooklib.dispatch('/api/reading', {'strangers': '3', 'repeats': '2', 'date': '2026-12-15'})

# ---- the copy the brief asks for: no number on record, so the notice line stands in for it
spec = rooklib.content_spec(platform='instagram', shape='post')
check(spec.get('ok') is True, 'the brief could not be written: %r' % (spec.get('why'),))
check(spec.get('number') is None, 'the record already holds a number, so this is not the cold case')
check(rooklib.NO_NUMBER_LINE in (spec.get('text') or ''),
      'the brief does not print the one-line notice it asks for')
check(spec.get('no_number_line') == rooklib.NO_NUMBER_LINE,
      'the brief does not carry the notice it printed')

COPY = ('اللي بيتدرب على هدفه بيفرق عن اللي بيقرا عنه، والفرق بيبان في الورق. '
        + rooklib.NO_NUMBER_LINE + ' '
        'ابعتلي كلمة هدف وانا اقولك تبدأ منين؟')

# ---- nothing outside, so the only thing left is what is his to confirm
g = rooklib.gate_report(None, 'instagram', 'post', COPY)
rows = {r['check']: r for r in g['rows']}
check(g['outside'] == 0, 'a clean copy came back with %d breaks: %r'
      % (g['outside'], [r['found'] for r in g['rows'] if r['verdict'] == 'outside']))
check(rows.get('The proof number', {}).get('verdict') == 'pass',
      'the notice line was not read as the proof: %r' % (rows.get('The proof number'),))
check(rooklib.NO_NUMBER_LINE.rstrip('.') in (rows.get('The proof number', {}).get('found') or ''),
      'the gate does not say which line it read as the notice: %r'
      % (rows.get('The proof number', {}).get('found'),))
check(g['pass'] is False, 'a piece nobody confirmed passed on its own')
check(set(g['yours_to_confirm']) >= {'The post is live', 'The account and time zone'},
      'the checks that are his are not named for him: %r' % (g['yours_to_confirm'],))
check('yours to confirm' in g['head'], 'the head does not say what is left: %r' % (g['head'],))

# ---- he answers them on the screen, and the piece passes
again = rooklib.gate_report(None, 'instagram', 'post', COPY, confirmed=g['yours_to_confirm'])
check(again['pass'] is True, 'the copy path cannot reach a pass even after he confirmed every check: '
      '%r; %r' % (again['head'], [(r['check'], r['verdict']) for r in again['rows']]))
check('Every check that applied ran and passed' in again['head'],
      'the head does not say the piece passed: %r' % (again['head'],))
check(all(r['source'] == 'your confirmation' for r in again['rows']
          if r['check'] in g['yours_to_confirm']),
      'a confirmed check is not on the record as his')

# ---- the colour rule, answered the same way, and the pass still holds
with_colour = rooklib.gate_report(None, 'instagram', 'post', COPY, colors=['orange'],
                                  confirmed=g['yours_to_confirm'])
check(with_colour['pass'] is True,
      'the piece stopped passing when the colours were named: %r' % (with_colour['head'],))

# ---- a rule the gate cannot read still blocks, and says why: a picture it cannot see inside
png = os.path.join(data, 'piece.png')
with open(png, 'wb') as f:
    f.write(b'\x89PNG\r\n\x1a\n' + b'\x00' * 64)
pictured = rooklib.gate_report(png, 'instagram', 'post', COPY,
                               confirmed=g['yours_to_confirm'])
check(pictured['pass'] is False,
      'a piece with a picture the gate cannot read passed anyway: %r' % (pictured['head'],))
check(any(r['check'] == 'The copy, unchecked' and 'L2' in (r['found'] or '')
          for r in pictured['rows']),
      'the mark rule is not named as unreadable when a picture was given: %r'
      % ([(r['check'], r['verdict'], r['found'][:60]) for r in pictured['rows']],))

# ---- the other half of item 4: an omission with no notice is still refused, and so is a piece that
# drops a number the record actually holds
omitted = rooklib.brand_check('اللي بيتدرب على هدفه بيفرق عن اللي بيقرا عنه. '
                              'ابعتلي كلمة هدف وانا اقولك تبدأ منين؟', [], 'post', None)
check('no-number' in [b['rule'] for b in omitted['breaks']],
      'a piece that simply left the number out was not refused: %r' % (omitted['breaks'],))

rooklib.dispatch('/api/piece-reading', {}) if False else None
rooklib.add_piece_reading('p-cold', 'instagram', '1300', '', 'from the platform', '2026-12-15')
held = rooklib.brand_check('اللي بيتدرب على هدفه بيفرق عن اللي بيقرا عنه. '
                           + rooklib.NO_NUMBER_LINE + ' '
                           'ابعتلي كلمة هدف وانا اقولك تبدأ منين؟', [], 'post', None,
                           platform='instagram')
check('no-number' in [b['rule'] for b in held['breaks']],
      'the notice was accepted on a platform that has a number on record, so the proof was skipped')

shutil.rmtree(data, ignore_errors=True)
if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('a cold copy reaches a pass once the checks that are his are confirmed, the notice line counts '
      'as the proof only where no number is on record, an omission with no notice is still refused, '
      'and a rule the gate cannot read still blocks with its reason')
