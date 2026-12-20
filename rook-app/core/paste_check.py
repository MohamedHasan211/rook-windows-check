# -*- coding: utf-8 -*-
"""What he pasted back, layer by layer: which prompt produced the error, and what it broke.

He runs the prompts elsewhere and gets text back, in order. This takes the whole paste at once, works
out which layer each part belongs to, and checks each part against that layer's rule and the brand
kit's decisions. Then it names the layer that fails first, with the rule it broke and the line in his
paste that broke it.

Three things it refuses to do:
  * guess a layer. If the paste carries no marker and the blocks do not line up with the layers one
    for one, the parts it cannot place are reported as unplaced, not assigned to the nearest layer;
  * pass a layer that came back empty. An empty part produced nothing, and that is said;
  * call a missing layer clean. A layer with no part in the paste is named as missing.

It checks what text can be checked: the brand's banned words, the promise's condition, an empty part,
and the length limits the platform file carries. Whether the writing is any good is his, and the
report says so instead of scoring it.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layers  # noqa: E402

MARK_LAYER = re.compile(r'(?im)^[^\S\n]*(?:LAYER|layer)\s+(\d{1,3})\b')
# A marker is a layer's own id at the start of a line, then a colon. The ids in the tables are written
# three ways: FP01 (a letter run and two digits), TGSTORY01 (a long letter run and two digits), and
# design-post01 (words joined by hyphens). All three are markers, so the pattern reads a word that
# ends in up to three digits and the check below keeps only the ids this table actually has - the id
# decides, not the shape of the letters. Before this, design-post01, facebook-text-post01,
# linkedin-post01 and TGSTORY01 were not read at all, so 97 of the 1,762 layers could never be placed
# from a marked paste.
MARK_ID = re.compile(r'(?im)^[^\S\n]*[\(\[]?([A-Za-z][A-Za-z-]*\d{1,3})[\)\]]?\s*[:.)-]?')
MARK_NUM = re.compile(r'(?im)^[^\S\n]*(\d{1,3})[.)]\s')


def split(text, table):
    """Which part of the paste belongs to which layer, and which parts cannot be placed.

    A marker he wrote himself wins; then the order, but only when the blocks and the layers line up
    one for one; otherwise the parts are unplaced and the answer says why.
    """
    ids = [L['id'] for L in (table.get('layers') or [])]
    text = str(text or '')
    if not text.strip():
        return {'parts': [], 'how': 'empty', 'why': 'Nothing was pasted.'}

    hits = []
    for m in MARK_ID.finditer(text):
        if m.group(1) in ids:
            # the answer starts after the marker itself, so "FP09:" with nothing after it is empty
            hits.append((m.start(), m.end(), ids.index(m.group(1))))
    if not hits:
        for m in MARK_LAYER.finditer(text):
            n = int(m.group(1))
            if 1 <= n <= len(ids):
                body = text.find('\n', m.end())
                hits.append((m.start(), len(text) if body < 0 else body + 1, n - 1))
    if len(hits) >= 2:
        hits.sort()
        parts = []
        for i, (pos, body_at, idx) in enumerate(hits):
            end = hits[i + 1][0] if i + 1 < len(hits) else len(text)
            parts.append({'layer': ids[idx], 'text': text[body_at:end].strip()})
        return {'parts': parts, 'how': 'markers', 'why': ''}

    blocks = [b.strip() for b in re.split(r'\n\s*\n|\n\s*-{3,}\s*\n', text) if b.strip()]
    if len(blocks) == len(ids):
        return {'parts': [{'layer': ids[i], 'text': b} for i, b in enumerate(blocks)],
                'how': 'order', 'why': 'No marker in the paste, so the %d parts were read in the '
                                        'table\u2019s order: they line up one for one.' % len(blocks)}
    return {'parts': [{'layer': None, 'text': b} for b in blocks], 'how': 'none',
            'why': 'No marker in the paste and %d parts for %d layers, so nothing was placed: which '
                   'part belongs to which layer cannot be told from this text.' % (len(blocks), len(ids))}


def _field(platform, key):
    """The platform's own value for a limit, with its page and the day it was read."""
    try:
        import piece_judge
        return piece_judge._field(platform, key)
    except Exception:  # noqa: BLE001
        return None


def _limit(platform, key):
    """A limit the platform file carries, as a number, with its page and the day it was read.

    The value is the platform's own sentence ("2,200 characters", "1 s to 241 min"), so the number is
    read out of it rather than assumed: the first whole number in it is the limit this checks.
    """
    got = _field(platform, key)
    if not got:
        return None
    m = re.search(r'\d[\d,]*', str(got.get('value') or ''))
    if not m:
        return None
    try:
        return int(m.group(0).replace(',', '')), got
    except ValueError:
        return None


def _line_with(text, needle):
    for line in str(text or '').split('\n'):
        if needle and needle in line:
            return line.strip()[:200]
    return ''


CORRECTION_OPEN = ('YOU ARE CORRECTING ONE LAYER OF ONE PIECE: %s.')


def correction(result, table, kit=None, piece=None):
    """The prompt that corrects the layer that failed first, and nothing about any other layer.

    It is written for that one layer and is self-contained: the rule in the table's words with its
    source, the layer's question, the part he pasted quoted, what it broke, and the output shape to
    produce instead. He pastes it on its own, without the original prompt, and a model can answer it.

    One correction only, and the reason is printed: the layers depend on each other, so correcting a
    later one on top of a broken earlier one is wasted work. With nothing placed, or nothing failing,
    there is nothing to correct and the answer says that instead of writing about a layer nobody
    identified.
    """
    ids = [L['id'] for L in (table.get('layers') or [])]
    if not result or result.get('ok') is False:
        return {'ok': False, 'why': 'There is nothing to correct: the paste could not be read.'}
    if result.get('how') == 'none' or (result.get('unplaced') and not result.get('placed')):
        return {'ok': False, 'why': 'There is nothing to correct: no part of this paste could be placed '
                                    'on a layer, so there is no layer to write a correction for.'}
    # a correction is written for a layer that produced something wrong or nothing at all, not for a
    # layer the paste never reached: a missing part has no text to quote and no answer to correct
    bad = [x for x in result['layers'] if x.get('state') in ('fails', 'empty')]
    if not bad:
        missing = [x['id'] for x in result['layers'] if x.get('state') == 'missing']
        if missing:
            return {'ok': False, 'why': 'There is nothing to correct: %d layer%s came back with nothing '
                                        'in the paste at all (%s). Paste those too and check again.'
                                        % (len(missing), '' if len(missing) == 1 else 's',
                                           ', '.join(missing[:6]))}
        return {'ok': False, 'why': 'There is nothing to correct: every layer that was placed is clean.'}
    row = bad[0]
    L = next((x for x in table['layers'] if x.get('id') == row.get('id')), None)
    if L is None:
        return {'ok': False, 'why': 'The failing layer is not in this table, so no correction was written.'}
    p = L.get('prompt') or {}
    n = ids.index(L['id']) + 1
    body = str(row.get('text') or '')
    brk = (row.get('breaks') or [{}])[0]
    out = []
    out.append(CORRECTION_OPEN % ('LAYER %d OF %d · %s %s' % (n, len(ids), L['id'],
                                                                  L.get('name') or '')))
    out.append('Your job in this turn is one thing: produce this layer’s output again, corrected, '
               'and nothing more.')
    if piece:
        bits = ['type %s' % (piece.get('piece_type') or '')]
        if piece.get('platform'):
            bits.append('platform %s' % piece['platform'])
        out.append('The piece: %s.' % '; '.join(bits))
        try:
            import piece_state
            subj = piece_state.subject_line(piece)
        except Exception:  # noqa: BLE001
            subj = ''
        if subj:
            out.append('Its subject: %s.' % subj)
    out.append('')
    out.append('THE RULE THIS LAYER IS HELD TO, IN THE TABLE’S WORDS')
    out.append('   %s' % (p.get('rule') or ''))
    out.append('   Source: %s (%s).' % (p.get('source'), p.get('basis')))
    out.append('')
    out.append('THE QUESTION THIS LAYER ANSWERS')
    out.append('   "%s"' % (p.get('role') or ''))
    out.append('')
    out.append('WHAT YOU PRODUCED LAST TIME, QUOTED')
    for line in (body.split('\n')[:12] or ['']):
        out.append('   | %s' % line[:300])
    out.append('')
    out.append('WHAT IT BROKE')
    out.append('   %s' % (brk.get('rule') or 'It did not answer the rule above.'))
    if brk.get('why'):
        out.append('   %s' % brk['why'])
    if brk.get('line'):
        out.append('   The line: %s' % str(brk['line'])[:300])
    if kit:
        try:
            import brand_exec
            for line in brand_exec.prompt_lines(kit, L):
                out.append('   %s' % line)
        except Exception:  # noqa: BLE001
            pass
    out.append('')
    out.append('WHAT TO PRODUCE INSTEAD')
    out.append('   %s' % (p.get('output_shape') or ''))
    out.append('   %s' % (p.get('candidates') or ''))
    if (p.get('judged_by') or {}).get('machine'):
        out.append('   It is checked against: %s' % p['judged_by']['machine'])
    out.append('')
    out.append('Do not describe this specification back, do not offer options about what to do with it, '
               'and do not ask what he wants done with it. Produce the corrected output and nothing else.')
    if len(bad) > 1:
        out.append('')
        out.append('NOTE: more than one layer failed in this paste, and only this one is corrected here: '
                   'the layers depend on each other, so a later layer corrected on top of a broken '
                   'earlier one is wasted work. Correct this one, run it, then check the paste again.')
    return {'ok': True, 'layer': L['id'], 'name': L.get('name'), 'prompt': '\n'.join(out),
            'why': ''}


def check(text, piece_type, platform='', kit=None, directory=None, piece=None):
    """The whole paste, checked layer by layer. `first` is the layer that fails first, in table order."""
    table = layers.table_for(piece_type, directory)
    if table is None:
        return {'ok': False, 'why': 'There is no layer table for %r.' % piece_type}
    got = split(text, table)
    ids = [L['id'] for L in table['layers']]
    by_id = {L['id']: L for L in table['layers']}
    parts = got['parts']
    placed = {p['layer']: p['text'] for p in parts if p['layer']}
    rows, failures = [], []
    for lid in ids:
        L = by_id[lid]
        p = placed.get(lid)
        row = {'id': lid, 'name': L.get('name'), 'state': 'clean', 'breaks': [], 'text': ''}
        if p is None:
            row['state'] = 'missing'
            row['why'] = 'This layer has no part in the paste.'
        elif not str(p).strip():
            row['state'] = 'empty'
            row['why'] = 'This layer came back empty: it produced nothing.'
        else:
            row['text'] = str(p)
            if kit:
                import brand_exec
                for b in brand_exec.check_words(p, kit, where='%s %s' % (lid, L.get('name') or '')):
                    b['line'] = _line_with(p, b.get('quote'))
                    row['breaks'].append(b)
            cap = _limit(platform, 'caption_char_limit') if str(L.get('ingredient') or '') in (
                'caption', 'captions', 'hook_text', 'cover') else None
            if cap and len(str(p)) > cap[0]:
                row['breaks'].append({'rule': 'the caption limit of the platform',
                                      'why': '%d characters, the limit is %d (%s, read %s)'
                                             % (len(str(p)), int(cap[0]), cap[1].get('source') or '',
                                                cap[1].get('checked') or ''),
                                      'quote': '', 'line': str(p)[:200], 'where': lid})
            if row['breaks']:
                row['state'] = 'fails'
        if row['state'] in ('fails', 'empty', 'missing'):
            failures.append(row)
        rows.append(row)
    first = failures[0] if failures else None
    unplaced = [p['text'][:160] for p in parts if not p['layer']]
    out = {'ok': True, 'piece_type': table.get('piece_type'), 'platform': platform,
            'how': got['how'], 'split_why': got['why'],
            'layers': rows, 'placed': len(placed), 'of': len(ids),
            'unplaced': unplaced,
            'first': ({'id': first['id'], 'name': first['name'], 'state': first['state'],
                       'rule': (first['breaks'][0]['rule'] if first['breaks'] else first.get('why')),
                       'line': (first['breaks'][0].get('line') if first['breaks'] else '')}
                      if first else None),
            'clean': (first is None and not unplaced and len(placed) == len(ids)),
            'why': ('Every layer has a part and nothing in it breaks a rule of the kit or the '
                    'platform.' if (first is None and not unplaced and len(placed) == len(ids))
                    else ('Nothing in this paste could be placed on a layer: %s' % got['why']
                          if unplaced and not placed
                          else ('Some parts of the paste could not be placed: %d of them.' % len(unplaced)
                                if unplaced else ''))),
            # what this cannot say, printed with the answer and not kept in a report
            'cannot': ['Whether the writing is any good: that is his to say.',
                       'Whether a claim is true, beyond the brand\u2019s own banned words.',
                       'Which layer a part belongs to when the paste carries no marker and the '
                       'blocks do not line up.']}
    out['correction'] = correction(out, table, kit, piece)
    return out
