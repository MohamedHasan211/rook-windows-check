# -*- coding: utf-8 -*-
"""The words bank: 168 rows loaded, each with its source and its date, and the rules that keep an
internal line out of client copy, an MSA line out of a hook, and a concept he has no phrase for
empty rather than filled with the nearest thing."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
import phrases  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


d = phrases.load()
check(d['loaded'], 'the bank did not load: %r' % (d.get('why'),))
check(d['count'] == 168, 'the bank holds %d rows, not 168' % d['count'])

# every loaded row shows a source and a date, or it is not a phrase he said
for r in d['rows']:
    check(bool(r['source'].strip()), '%s has no source' % r['id'])
    check(bool(r['read_date'].strip()), '%s has no read date' % r['id'])
    check(bool(r['phrase'].strip()), '%s has no phrase' % r['id'])

# the two second-hand rows are loaded, flagged, and never offered for a hook
unver = [r for r in d['rows'] if r['check'].lower() == 'unverified']
check(len(unver) == 2, 'the two second-hand rows are not both in the bank: %d' % len(unver))
check(sorted(r['id'] for r in unver) == ['AR-110', 'AR-111'],
      'the second-hand rows are not AR-110 and AR-111: %r' % [r['id'] for r in unver])
for r in unver:
    check('second-hand' in phrases.why_not(r, 'hook'),
          '%s is not refused as a hook for being unverified' % r['id'])

# MSA is his reference for what not to write: never a hook, whatever its use column says
msa = [r for r in d['rows'] if r['register'] == 'MSA']
check(len(msa) == 3, 'there are %d MSA rows, not 3' % len(msa))
for r in msa:
    check('MSA' in phrases.why_not(r, 'hook'), '%s is offered as a hook' % r['id'])

# internal is his own working talk: never client copy, and never a hook
internal = [r for r in d['rows'] if r['publish'] == 'internal']
check(len(internal) == 17, 'there are %d internal rows, not 17' % len(internal))
for r in internal:
    check('internal' in phrases.why_not(r, 'client'), '%s would be shown as client copy' % r['id'])
    # a hook refuses it too, though the reason may be another one that also holds (MSA, say)
    check(bool(phrases.why_not(r, 'hook')), '%s would be offered as a hook' % r['id'])

# nothing refused ever appears in an offer, for any use the bank carries
uses = set()
for r in d['rows']:
    uses.update(r['use'])
for use in sorted(uses):
    for purpose in ('hook', 'client'):
        got = phrases.offers({'use': use, 'purpose': purpose})
        ids = {x['id'] for x in got['offers']}
        for r in d['rows']:
            if r['id'] in ids:
                check(not phrases.why_not(r, purpose),
                      '%s (%s) is offered for %s and refused: %s' % (r['id'], use, purpose,
                                                                     phrases.why_not(r, purpose)))
        for x in got['offers']:
            check(bool(x['source']) and bool(x['read_date']),
                  'an offered row carries no source or date: %s' % x['id'])

# a concept he has no phrase for says so and offers nothing
slots = d.get('empty_slots') or []
check(len(slots) == 4, 'there are %d empty concepts, not 4' % len(slots))
for slot in slots:
    got = phrases.offers({'use': (slot.get('concept') or '').split()[0].lower()})
    check(got.get('empty') == phrases.EMPTY,
          'a concept with no phrase does not return the empty sentence: %r' % (slot.get('concept'),))
    check(not got['offers'], 'a concept with no phrase offered %d rows' % len(got['offers']))
    check(bool(got.get('why')), 'the empty concept does not say why it is empty')

# the rules are printed for the screen, not only held here
rules = phrases.rules()
check(len(rules) >= 5, 'the bank states %d rules' % len(rules))
check(any('unverified' in r.lower() for r in rules), 'the rules do not mention the unverified rows')
check(any('internal' in r.lower() for r in rules), 'the rules do not mention the internal rows')
check(any(phrases.EMPTY in r for r in rules), 'the rules do not carry the empty sentence')

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the words bank: 168 rows with their sources and dates, the 2 second-hand rows flagged and '
      'never a hook, MSA never a hook, internal never client copy, and the 4 empty concepts empty')
