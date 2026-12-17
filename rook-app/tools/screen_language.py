# -*- coding: utf-8 -*-
"""Every Arabic string the engine hands the screens, read off the payload the screens print.

The test that came before this one (tests/py/test_english.py) reads files: a chrome file that holds
Arabic fails, and in core/rooklib.py it reads the syntax tree and checks the strings under a list of
keys. That is a grep with a shape, and it missed the one thing he saw on his own screen: the section
label in `ORGANS` is the second item of a tuple, under no key at all, and it was labelled content in
tools/english-inventory.json because the file is content. The label went out in Arabic on all nine
screens and every test passed.

So this reads the other end: it runs the real core against a scratch data folder, calls every read
route the window calls, and walks the answer. The answer is what the screens print. Any string with
Arabic in it fails unless the path it sits on is named below with a reason. Default deny: a new
Arabic field anywhere, under any key, fails the suite and names its path.

Two tables, and the difference between them is the point:

  CONTENT  his own words and his own work, which are Arabic because the work is Arabic: his pillars
           and topics, his brand text, the words bank, the prompt that quotes them. Allowed, and it
           stays allowed.
  KNOWN    Arabic that is on a screen as a label and should not be. Each entry is a defect with the
           reason it was not fixed here, printed on every run so it cannot quietly become permanent.

A path is matched with its list indices taken out: `.organs.map.eye.name` is written as it is, and
`.assignment.numbers.per_pillar[0].pillar` as `.assignment.numbers.per_pillar[].pillar`.
"""
import re

ARABIC = re.compile('[\u0600-\u06ff]')
_INDEX = re.compile(r'\[\d+\]')

# His own words and his own work. Arabic here is the content the tool is for, not the tool speaking.
CONTENT = {
    'assignment.mix.titles':
        'the month\'s pillars, by the titles he wrote for them',
    'assignment.numbers.per_pillar[].title':
        'the same pillar titles, counted beside the number',
    'brief':
        'the prompt for one piece: it quotes his copy, his brand name and his own examples, which are '
        'the material the prompt is written about',
    'brand':
        'his brand kit: the tagline, the locked rules, the mark\'s own notes',
    'pillars':
        'his pillars, topics, questions and the reader he wrote for them',
    'phrases':
        'the words bank: his own speech, kept word for word with its source',
    'empty_slots':
        'the words bank\'s gaps, each naming the phrase it has no entry for',
}

# Arabic that reaches a screen as a label and should not be. Reported on every run, never silently
# allowed: these are the ones still to settle, with what it would take.
KNOWN = {
    'assignment.numbers.per_pillar[].pillar':
        'his pillar id, printed as a row label on Plan beside its share. The id comes from '
        'seed/pillars.json and every topic id and every logged piece refers to it, so writing it in '
        'Latin digits is a change to his pillars file and his record, not to a string: it needs his '
        'word before anything is re-keyed.',
    'assignment.mix{key}':
        'the same pillar id as the key of every row of the month mix (titles, planned, gaps, labels), '
        'which the Plan screen prints before each share. Same cause and same fix as the row above.',
    'pillars.reader{key}':
        'the reader\'s rows in seed/pillars.json are keyed in Arabic. No screen '
        'prints those keys today; the Record card prints the values. Left because the file is his '
        'content and the keys are its shape, and named here so a screen that starts printing them is '
        'seen rather than shipped.',
}


def walk(obj, path=''):
    """Every string leaf in the payload that holds Arabic, as (path, text, is_key)."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            kpath = '%s%s' % (path + '.' if path else '', k)
            if isinstance(k, str) and ARABIC.search(k):
                yield (kpath, k, True)
            for got in walk(v, kpath):
                yield got
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            for got in walk(v, '%s[%d]' % (path, i)):
                yield got
    elif isinstance(obj, str) and ARABIC.search(obj):
        yield (path, obj, False)


def normalise(path):
    """A path with its list indices taken out, so one line covers every row."""
    return _INDEX.sub('[]', path)


def _under(path, head):
    """True when `head` is the start of the path or of any of its suffixes.

    A payload is nested under the route's own name as often as not (`week` answers with a `week`
    object), so the tables name the field, not the way the answer happens to be wrapped.
    """
    segs = path.split('.')
    for i in range(len(segs)):
        tail = '.'.join(segs[i:])
        if tail == head or tail.startswith(head + '.') or tail.startswith(head + '['):
            return True
    return False


def classify(path, is_key):
    """('content' | 'known' | 'defect', the reason). Default deny."""
    p = normalise(path)
    if is_key:
        for pattern, why in KNOWN.items():
            if pattern.endswith('{key}') and _under(p, pattern[:-5]):
                return ('known', why)
        return ('defect', 'an Arabic key the screens would print as a label')
    for pattern, why in CONTENT.items():
        if _under(p, pattern):
            return ('content', why)
    for pattern, why in KNOWN.items():
        if pattern.endswith('{key}'):
            continue
        if _under(p, pattern):
            return ('known', why)
    return ('defect', 'Arabic on a path that is not his content')


def found(payload, root=''):
    """Group every Arabic string in one payload by its verdict, keeping the route on each path."""
    out = {'content': [], 'known': [], 'defect': []}
    for path, text, is_key in walk(payload):
        verdict, why = classify(('%s.%s' % (root, path)) if root else path, is_key)
        shown = ('%s %s' % (root, path)).strip()
        out[verdict].append({'path': shown, 'text': text, 'why': why})
    return out
