# -*- coding: utf-8 -*-
"""Executing the kit: its decisions checked against a layer's answer and against the finished piece.

A kit is not a description. It says what this brand never does, and every line of it is a decision a
piece can break: a word it never uses, a promise it never makes without its condition, a layout it
never prints, more than three colours, a gradient on the mark. This reads those decisions out of the
kit and checks them - on the answer a layer settled, and on the finished piece's own words - with one
function, so the layer check and the finished-piece check cannot drift apart.

What it can check without eyes: the words, the promise's condition, and the colours the renderer
measured. What it cannot check: whether a picture is a stock photo, a handshake or a gradient. Those
are named as unmeasured, never passed.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _txt(v):
    return str(v or '').strip()


def rules(kit):
    """The kit's decisions as data: the words it bans, the promise's condition, the colour ceiling."""
    b = kit or {}
    banned = (b.get('banned') or {})
    colours = b.get('color_rules') or {}
    return {
        'banned_words': [_txt(x) for x in (banned.get('words') or []) if _txt(x)],
        'banned_layout': [_txt(x) for x in (banned.get('layout') or []) if _txt(x)],
        'max_colours': colours.get('max_colors'),
        'forbidden_pairs': [list(p) for p in (colours.get('forbidden_pairs') or [])],
        'gradients': colours.get('gradients'),
        'promise_condition': _txt((b.get('promise') or {}).get('condition')),
        'promise_never': _txt((b.get('promise') or {}).get('never')),
        'tagline': _txt((b.get('tagline') or {}).get('text')),
        'tagline_never': _txt((b.get('tagline') or {}).get('never')),
    }


def _promise_break(text, r, where):
    """The promise written without its condition: the kit's own sentence, and "guaranteed" alone.

    The condition is the kit's, so the test is whether the answer carries any of the condition's own
    words - not whether it says the word "condition".
    """
    t = _txt(text)
    if not (r.get('promise_condition') and t):
        return []
    low = t.lower()
    if not ('مضمون' in t or 'guaranteed' in low):
        return []
    cond = [w for w in re.findall(r'[\u0600-\u06ffA-Za-z]{4,}', r['promise_condition'])][:6]
    if any(w in t for w in cond):
        return []
    return [{'rule': 'the promise is never written without its condition',
             'why': r.get('promise_never') or 'The kit says the promise never goes out alone. '
                    'The condition is: %s' % r.get('promise_condition'),
             'quote': 'مضمون' if 'مضمون' in t else 'guaranteed', 'where': where}]


def check_words(text, kit, where='the words'):
    """Every decision of the kit this text breaks, each with the decision named and the text quoted."""
    r = rules(kit)
    t = _txt(text)
    out = []
    if not t:
        return out
    low = t.lower()
    for w in r['banned_words']:
        if w and w in t:
            out.append({'rule': 'a word this brand never uses', 'why': 'The kit bans %r.' % w,
                        'quote': w, 'where': where})
    out.extend(_promise_break(t, r, where))
    # the tagline is not a title
    if r['tagline'] and t.strip() == r['tagline']:
        out.append({'rule': 'the tagline is never used as a title',
                    'why': r['tagline_never'] or 'The kit says where the tagline goes and where not.',
                    'quote': r['tagline'], 'where': where})
    return out


def check_answer(layer, text, kit):
    """One layer's answer against the kit. The promise layer also has to carry its condition."""
    out = check_words(text, kit, where='the answer to %s' % (layer.get('id') or 'the layer'))
    ing = str(layer.get('ingredient') or '')
    r = rules(kit)
    if ing == 'promise' and _txt(text):
        out.extend(_promise_break(text, r, 'the answer to %s' % (layer.get('id') or 'the layer')))
    return out


def check_piece(judge_result, kit):
    """The finished piece, measured by the piece judge, against the same decisions.

    The words the renderer read off the file are checked here with the same function the layer answers
    go through; the colours are checked against the kit's ceiling when the renderer measured them.
    """
    r = rules(kit)
    out = []
    facts = (judge_result or {}).get('file') or {}
    words = facts.get('words') or (judge_result or {}).get('words') or {}
    text = ' '.join([_txt(words.get('on_screen')), _txt(words.get('caption'))])
    out.extend(check_words(text, kit, where='the finished piece'))
    out.extend(_promise_break(text, r, 'the finished piece'))
    used = facts.get('colours') or (judge_result or {}).get('colours') or []
    if r['max_colours'] and len(used) > int(r['max_colours']):
        out.append({'rule': 'no more than %s colours in one piece' % r['max_colours'],
                    'why': 'The renderer read %d colours in the file.' % len(used),
                    'quote': ', '.join(str(x) for x in used[:6]), 'where': 'the finished piece'})
    for pair in r['forbidden_pairs']:
        if len(pair) == 2 and all(str(p) in [str(x) for x in used] for p in pair):
            out.append({'rule': 'two colours that are never used together',
                        'why': 'The kit forbids %s with %s.' % (pair[0], pair[1]),
                        'quote': '%s + %s' % (pair[0], pair[1]), 'where': 'the finished piece'})
    return out


def prompt_lines(kit, layer=None):
    """What the prompt says about the kit for this layer: the decisions that bear on it, in its own
    words. The whole kit is not pasted; the decisions that can be broken here are."""
    r = rules(kit)
    out = []
    if r['banned_words']:
        out.append('Words this brand never uses: %s.' % ', '.join(r['banned_words']))
    if layer and str(layer.get('ingredient') or '') == 'promise' and r['promise_condition']:
        out.append('The promise is never written without its condition: %s' % r['promise_condition'])
    if r['max_colours']:
        out.append('No more than %s colours in one piece.' % r['max_colours'])
    if r['tagline_never']:
        out.append('The tagline is not a title: %s' % r['tagline_never'])
    return out


def unmeasured(kit):
    """What the kit decides that this build cannot check without eyes, said rather than passed."""
    r = rules(kit)
    out = []
    if r['banned_layout']:
        out.append('%d layout decisions are printed and not checked: they need the file, not the text.'
                   % len(r['banned_layout']))
    if r['gradients'] is False:
        out.append('No gradients: the renderer does not measure a gradient yet, so this is printed '
                   'and not checked.')
    return out
