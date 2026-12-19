# -*- coding: utf-8 -*-
"""One place that counts what a chapter still leaves empty, so three screens cannot disagree.

The chapter files in his strategy carry their gaps under two names: the ICP keeps them in
`open_questions`, and most of the other chapters keep them in `empty`. Counting one name and not the
other reports zero for half the document - which is how a chapter that is full of holes looked finished.

So this is the only counter:

- `open_questions` when the chapter has them, `empty` when it has those instead, and never both for one
  chapter, so nothing is counted twice;
- a chapter that also marks decisions empty inside its own tree - a decision whose claim is `empty` - has
  those counted apart and named in one line, because they are gaps too, and silence about them is what
  made a chapter look complete;
- a chapter that carries neither name says so, rather than reporting zero as if it had been checked.

The screen, the import summary and the empty list all read this, so the number they show is one number.
"""
import re

QUESTION_FIELDS = ('open_questions', 'questions', 'gaps', 'still_empty', 'empty')
EMPTY_MARK = ('claim', 'kind', 'status', 'state', 'confidence')


def _questions(raw):
    for name in QUESTION_FIELDS:
        v = (raw or {}).get(name)
        if isinstance(v, list) and v:
            return name, [str(x).strip() for x in v if str(x).strip()]
        if isinstance(v, str) and v.strip():
            return name, [v.strip()]
    return '', []


def _nested(raw, seen=None):
    """Decisions inside the chapter whose own claim is empty: gaps without a question in words."""
    out = []

    def walk(o, path=''):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in EMPTY_MARK and str(v).strip().lower() == 'empty':
                    out.append(path or k)
                walk(v, path + '/' + k)
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, '%s[%d]' % (path, i))

    walk(raw or {})
    return out


def gaps(raw):
    """What one chapter leaves empty: the questions it asks in words, and the empties it marks."""
    field, questions = _questions(raw)
    nested = _nested(raw)
    out = {'questions': questions, 'count': len(questions), 'field': field, 'nested': nested,
           'nested_count': len(nested)}
    if not field:
        out['says'] = ('This chapter carries no gap list at all, so nothing here says whether it is '
                       'finished.')
    elif nested:
        out['says'] = ('%d question%s, and %d decision%s marked empty inside the chapter and not '
                       'counted as questions.' % (len(questions), '' if len(questions) == 1 else 's',
                                                  len(nested), '' if len(nested) == 1 else 's'))
    else:
        out['says'] = ('%d question%s.' % (len(questions), '' if len(questions) == 1 else 's'))
    return out


def count(chapters):
    """The number for the whole document: the sum of one counter over every chapter."""
    return sum(gaps(c).get('count', 0) for c in (chapters or []))


def empty_md_total(text):
    """What an EMPTY.md of his counts, from its own headings: '### 01-icp (16)' is sixteen.

    The headings sit under a track heading ('## b2c track (live)'), so the track is carried with each
    row: the two tracks both have an 01-icp, and pairing them by name alone compares the wrong two."""
    total, rows, track = 0, [], ''
    for line in str(text or '').split('\n'):
        head = re.match(r'^##\s+(\S+)\s+track', line.strip(), re.I)
        if head:
            track = head.group(1).lower()
            continue
        m = re.match(r'^#+\s+(\S+)\s*\((\d+)\)\s*$', line.strip())
        if m:
            rows.append({'track': track, 'chapter': m.group(1), 'count': int(m.group(2))})
            total += int(m.group(2))
    return {'total': total, 'chapters': rows}
