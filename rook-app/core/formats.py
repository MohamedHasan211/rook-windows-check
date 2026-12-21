# -*- coding: utf-8 -*-
"""The platform formats, as data, one file each.

A format is not a prompt and not a constant in the engine: it is a row that says what the piece must
contain and what it must not, with a version. Adding a second format is adding a second file here.

What a format is used for:
  * the deliverables a job asks for, so the pipeline knows what it owes him;
  * the constraints the drafting prompt states, so the model is told the same rule the checks run;
  * the deterministic checks themselves, run in code after the draft comes back.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
# the catalog lives under seed/, which travels with the app everywhere it is copied (the harness, the
# gate's staged copy, the packaged build): a folder of its own at the root would go missing in one of them
DIR = os.path.join(os.path.dirname(HERE), 'seed', 'formats')

REQUIRED = ('schema_version', 'format_id', 'version', 'platform', 'deliverables', 'constraints')


def _read(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return None


def catalog(directory=None):
    """Every format on disk, by id. A file that will not read is named, not skipped in silence."""
    directory = directory or DIR
    out, broken = {}, []
    if not os.path.isdir(directory):
        return {'ok': False, 'formats': {}, 'broken': [], 'why': 'There is no formats folder.'}
    for name in sorted(os.listdir(directory)):
        if not name.endswith('.json'):
            continue
        got = _read(os.path.join(directory, name))
        if not got or not isinstance(got, dict):
            broken.append(name)
            continue
        problems = [k for k in REQUIRED if not got.get(k)]
        if problems:
            broken.append('%s: missing %s' % (name, ', '.join(problems)))
            continue
        out[str(got['format_id'])] = got
    return {'ok': bool(out), 'formats': out, 'broken': broken,
            'why': '' if out else 'No format file could be read.'}


def get(format_id, directory=None):
    """One format, or the reason there is none. Never a default: a job on a format that is not in the
    catalog stops rather than running under rules nobody wrote."""
    cat = catalog(directory)
    got = (cat['formats'] or {}).get(str(format_id or ''))
    if got:
        return {'ok': True, 'format': got, 'why': ''}
    return {'ok': False, 'format': None,
            'why': 'There is no format %r in the catalog (%s).' %
                   (format_id, ', '.join(sorted(cat['formats'])) or 'it is empty')}


def for_piece_type(piece_type, directory=None):
    """The format that writes this type of piece. A format names every type it writes, because the
    same shape of piece is called `reel` in one table and `Facebook reel` in another."""
    want = str(piece_type or '').strip().lower()
    for f in (catalog(directory)['formats'] or {}).values():
        names = [str(f.get('piece_type') or '')] + [str(x) for x in (f.get('piece_types') or [])]
        if want and want in [n.strip().lower() for n in names if n.strip()]:
            return {'ok': True, 'format': f, 'why': ''}
    return {'ok': False, 'format': None,
            'why': 'No format in the catalog writes %r.' % (piece_type,)}


def stamp(fmt):
    """The id the trace records: a format and the version it was written under."""
    return '%s@%s' % ((fmt or {}).get('format_id') or '', (fmt or {}).get('version') or '')


def check(fmt, text):
    """The deterministic half of the review: the format's own rules, in code, each with its result.

    Nothing here reads the words for quality. It counts them, looks for the parts, and refuses a label
    or a marker, which are the four things a format can be wrong about without an opinion."""
    t = str(text or '').strip()
    c = (fmt or {}).get('constraints') or {}
    words = [w for w in t.split() if w.strip()]
    parts = [p for p in t.split('\n\n') if p.strip()]
    out = []

    def row(rid, rule, state, said):
        out.append({'id': rid, 'rule': rule, 'state': state, 'said': said})

    cap = c.get('max_words')
    if cap:
        row('fmt-words', 'at most %d words' % cap,
            'pass' if len(words) <= cap else 'fail',
            '%d words' % len(words) if len(words) <= cap else
            '%d words, and the format allows %d' % (len(words), cap))
    low = c.get('min_parts')
    if low:
        row('fmt-parts', 'at least %d parts' % low,
            'pass' if len(parts) >= low else 'fail',
            '%d parts' % len(parts) if len(parts) >= low else
            '%d parts, and the format needs %d' % (len(parts), low))
    if c.get('no_labels'):
        bad = [p for p in parts if p.strip().startswith(('المقطع', 'الخطوة', 'الجزء', 'Hook', 'Beat'))]
        row('fmt-labels', 'no part opens with a label',
            'pass' if not bad else 'fail',
            'no label opens a part' if not bad else 'a part opens with a label: %s' % bad[0][:60])
    if c.get('no_markers'):
        marks = t.count('|') + t.count('```') + t.count('**')
        row('fmt-markers', 'no marker from a prompt format survives',
            'pass' if not marks else 'fail',
            'none' if not marks else '%d markers survived into the piece' % marks)
    failed = [r for r in out if r['state'] == 'fail']
    return {'ok': not failed, 'checks': out, 'failed': failed,
            'line': 'the format holds' if not failed else failed[0]['said']}
