# -*- coding: utf-8 -*-
"""The brand strategy document inside Rook: eight chapters, their versions, and what derived from them.

His rule, in his words: the brand strategy document lives inside Rook, Rook keeps it and studies it, and
everything in Rook is determined and updated from it. So the document is not a page he reads once; it
is the thing the aims, the themes, the tone and the checks are written out of.

The eight chapters are fixed: the ICP, positioning, the personas, the messaging, the proof, the
competitors, the tone, the plan. Channel strategy, the goals and the number chain, and volume and
cadence are content inside the plan - they are not chapters of their own.

A chapter is never one editable field. It is a list of versions, each with its number, its date, where
its content came from, and who wrote it. A chapter with no version is empty: it says so, it carries the
one question that would fill it, and nothing is derived from it - not by a direct call and not from
the aim path or the theme path, which are the two places he will meet it first.

Everything that comes out of the document records which chapter version it read. When a chapter moves
on, what read the old version is marked stale - kept, never deleted, and named with the chapter that
moved and the version it moved from - so the screen can say what needs regenerating. A chapter change
marks; it never rewrites anything by itself.
"""
import hashlib
import json
import os
import re
import time

import strategy_gaps

DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), 'Rook')
STORE = os.path.join(DATA_DIR, 'strategy.json')
LEDGER = os.path.join(DATA_DIR, 'derivations.jsonl')

CHAPTERS = ('icp', 'positioning', 'personas', 'messaging', 'proof', 'competitors', 'tone', 'plan')

NAMES = {
    'icp': 'The ICP',
    'positioning': 'Positioning',
    'personas': 'The personas',
    'messaging': 'The messaging',
    'proof': 'The proof',
    'competitors': 'The competitors',
    'tone': 'The tone',
    'plan': 'The plan',
}

# One question per chapter, in plain words: what would fill it. An empty chapter asks this and nothing
# else, so he is never asked to write a document, only to answer a question.
QUESTIONS = {
    'icp': 'Who is this brand for, and who is it not for?',
    'positioning': 'What does this brand do that nobody else does, in one sentence?',
    'personas': 'Who is the person this brand speaks to: their situation, what they want, what they '
                'fear, and the words they use?',
    'messaging': 'What are the three things this brand always says, and the one thing it never says?',
    'proof': 'What proof does this brand have, and what proof does it not have yet?',
    'competitors': 'Who is this brand compared with, and what is different about it?',
    'tone': 'How does this brand sound when it is warm, and how does it sound when it is formal?',
    'plan': 'What goes out, where, how often, and what is it meant to do?',
}

SOURCES = ('he wrote it', 'imported', 'generated', 'learned from replies')

EMPTY = 'empty'
WRITTEN = 'written'
CONFIRMED = 'confirmed'


def _now():
    return time.strftime('%Y-%m-%d %H:%M')


def _read(path, default):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write(path, obj):
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def _sha(kit):
    """The kit fingerprint: a kit record, a folder, or a bare fingerprint."""
    if isinstance(kit, dict):
        if 'kit_sha' in kit:
            return str(kit.get('kit_sha') or '')
        return ''
    if kit and os.path.isdir(str(kit)):
        from brand_kit import load as load_kit
        got = load_kit(str(kit))
        if not got.get('ok'):
            return ''
        with open(os.path.join(str(kit), 'brand.json'), 'rb') as f:
            return hashlib.sha1(f.read()).hexdigest()[:12]
    return str(kit or '')


def _docs():
    return _read(STORE, {}) or {}


def _blank(sha):
    return {'kit_sha': sha, 'chapters': {c: {'versions': [], 'confirmed': False} for c in CHAPTERS},
            'tracks': {}, 'created': _now()}


def _doc(sha, create=False):
    docs = _docs()
    got = docs.get(sha)
    if got is None and create:
        got = _blank(sha)
        docs[sha] = got
        _write(STORE, docs)
    return got


def base_of(stem):
    """The plain name of a chapter from its file stem: 08-plan-1-goals is a plan chapter."""
    last = str(stem or '').split('/')[-1]
    return re.sub(r'^\d+[-_]?', '', last).split('-')[0].lower()


def _chapter_view(cid, raw):
    raw = raw or {}
    versions = list(raw.get('versions') or [])
    cur = versions[-1] if versions else None
    status = EMPTY if not cur else (CONFIRMED if raw.get('confirmed') else WRITTEN)
    # the gaps are counted in one place, from the chapter's own file, so the screen, the import summary
    # and any empty list can never disagree about how many holes a chapter has
    data = (cur or {}).get('data') or {}
    if data:
        _g = strategy_gaps.gaps(data)
        questions = list(_g['questions'])
        _nested = _g['nested_count']
        _field = _g['field']
        _says = _g['says']
    else:
        questions = list(raw.get('questions') or [])
        _nested = 0
        _field = 'questions' if questions else ''
        _says = ''
    data = (cur or {}).get('data') or {}
    out = {'id': cid, 'key': cid, 'base': raw.get('base') or base_of(cid),
           'track': raw.get('track') or '', 'doc_id': raw.get('doc_id') or '',
           'name': raw.get('name') or NAMES.get(cid, cid), 'status': status,
           'current': (cur or {}).get('n') or 0, 'at': (cur or {}).get('at') or '',
           'source': (cur or {}).get('source') or '', 'body': (cur or {}).get('body') or '',
           'by': (cur or {}).get('by') or '', 'versions': versions,
           'questions': questions, 'open_questions': len(questions),
           'gap_field': _field, 'nested_empties': _nested, 'gaps_say': _says,
           'data': data,
           'question': (questions[0] if questions else QUESTIONS.get(raw.get('base') or cid, ''))}
    if not cur:
        out['says'] = ('This chapter is empty. It is filled by answering: %s' % out['question'])
    elif questions:
        out['says'] = ('%d question%s still open in this chapter.' %
                       (len(questions), '' if len(questions) == 1 else 's'))
    return out


def state(kit=None):
    """The eight chapters as they stand for this brand, empty ones included, with their questions."""
    sha = _sha(kit)
    doc = _doc(sha) if sha else None
    chapters = []
    if not sha:
        # no kit, no document: eight empty chapters would invite writing into nothing
        return {'ok': True, 'kit_sha': '', 'loaded': False, 'chapters': [], 'empty': list(CHAPTERS),
                'counts': {'empty': len(CHAPTERS), 'written': 0, 'confirmed': 0},
                'why': 'No brand kit is loaded, so there is no strategy document yet.'}
    keys = list(CHAPTERS)
    for k in sorted(((doc or {}).get('chapters') or {})):
        if k not in keys:
            keys.append(k)
    for cid in keys:
        raw = (doc or {}).get('chapters', {}).get(cid)
        if raw is None and cid not in CHAPTERS:
            continue
        chapters.append(_chapter_view(cid, raw))
    # an imported chapter fills its plain name: after the strategy is inside Rook, the empty slot that
    # asked "who is this brand for" is not shown again beside the chapter that answered it
    filled = {c.get('base') for c in chapters if c['status'] != EMPTY}
    chapters = [c for c in chapters
                if not (c['status'] == EMPTY and c['id'] in CHAPTERS and c['id'] in filled)]
    empty = [c['id'] for c in chapters if c['status'] == EMPTY]
    tracks = dict((doc or {}).get('tracks') or {})
    for c in chapters:
        if c['track']:
            tracks.setdefault(c['track'], {'state': 'on' if c['track'] == 'b2c' else 'off'})
    grouped = []
    for name in sorted(tracks):
        mine = [c for c in chapters if c['track'] == name]
        if mine:
            grouped.append({'track': name, 'state': tracks[name].get('state') or 'off',
                            'chapters': mine,
                            'open_questions': sum(c['open_questions'] for c in mine)})
    loose = [c for c in chapters if not c['track']]
    return {'ok': True, 'kit_sha': sha, 'loaded': bool(sha), 'chapters': chapters,
            'tracks': grouped, 'untracked': loose, 'empty': empty,
            'open_questions': sum(c['open_questions'] for c in chapters),
            'counts': {'empty': len(empty), 'written': sum(
                1 for c in chapters if c['status'] == WRITTEN),
                'confirmed': sum(1 for c in chapters if c['status'] == CONFIRMED)},
            'manifest': _manifest_view(doc),
            'why': ('No brand kit is loaded, so there is no strategy document yet.' if not sha else '')}


def _manifest_view(doc):
    """The strategy's manifest, as the screen needs it: what shape each chapter has, and what the
    manifest does not map. A strategy with no manifest says so in one line and assigns no role."""
    import strategy_manifest
    return strategy_manifest.summary((doc or {}).get('manifest') or {'present': False})


def set_manifest(kit, manifest):
    """Keep the manifest beside the chapters it describes, in the same document."""
    sha = _sha(kit)
    if not sha:
        return {'ok': False, 'why': 'No brand kit is loaded, so there is no document to keep it with.'}
    docs = _docs()
    doc = docs.get(sha) or _blank(sha)
    doc['manifest'] = manifest or {'present': False}
    docs[sha] = doc
    _write(STORE, docs)
    return {'ok': True, 'manifest': _manifest_view(doc)}


def manifest(kit):
    """What the manifest says, or the one line that says there is none."""
    sha = _sha(kit)
    doc = _doc(sha) if sha else None
    return {'ok': True, 'manifest': _manifest_view(doc)}


def chapter(kit, cid):
    cid = str(cid or '').strip()
    if cid not in CHAPTERS:
        sha0 = _sha(kit)
        known = ((_doc(sha0) or {}).get('chapters') or {}) if sha0 else {}
        if cid not in known:
            return {'ok': False, 'why': 'There is no chapter called %r. The chapters are: %s.'
                                        % (cid, ', '.join(list(CHAPTERS) + sorted(known)))}
    sha = _sha(kit)
    if not sha:
        return {'ok': False, 'loaded': False,
                'why': 'No brand kit is loaded, so there is no strategy document to read.'}
    doc = _doc(sha) or _blank(sha)
    return {'ok': True, 'kit_sha': sha, 'chapter': _chapter_view(cid, doc['chapters'].get(cid))}


def add_version(kit, cid, body, source='he wrote it', by='him', data=None, name='', track='',
                questions=None, doc_id='', allow_same=False):
    """A new version of one chapter. The old ones stay: a version is history, not an edit."""
    cid = str(cid or '').strip()
    if not cid:
        return {'ok': False, 'why': 'A chapter needs a name to be kept under.'}
    sha = _sha(kit)
    if not sha:
        return {'ok': False, 'loaded': False,
                'why': 'No brand kit is loaded, so there is nowhere to keep a chapter.'}
    text = str(body or '').strip()
    if not text:
        return {'ok': False, 'why': 'The chapter was not written: there is nothing in it. An empty '
                                    'chapter is not a version.'}
    docs = _docs()
    doc = docs.get(sha) or _blank(sha)
    raw = doc['chapters'].setdefault(cid, {'versions': [], 'confirmed': False})
    n = (raw['versions'][-1]['n'] if raw['versions'] else 0) + 1
    raw['versions'].append({'n': n, 'at': _now(),
                            'source': source if source in SOURCES else 'he wrote it',
                            'body': text, 'by': str(by or 'him'), 'data': data or {}})
    if name:
        raw['name'] = str(name)
    if track:
        raw['track'] = str(track)
    if questions is not None:
        raw['questions'] = [str(q) for q in (questions or [])]
    if doc_id:
        raw['doc_id'] = str(doc_id)
    raw['base'] = raw.get('base') or base_of(cid)
    if track:
        doc.setdefault('tracks', {}).setdefault(str(track), {'state': 'on' if track == 'b2c' else 'off'})
    # a new version is not confirmed: he confirms the words he has read
    raw['confirmed'] = False
    docs[sha] = doc
    _write(STORE, docs)
    return {'ok': True, 'kit_sha': sha, 'chapter': _chapter_view(cid, raw),
            'stale': needs_regenerating(kit)}


def confirm(kit, cid, n=None):
    """He has read this version and it is his. Confirming marks the current version, nothing else."""
    sha = _sha(kit)
    if not sha:
        return {'ok': False, 'why': 'No brand kit is loaded, so there is no chapter to confirm.'}
    docs = _docs()
    doc = docs.get(sha) or _blank(sha)
    raw = doc['chapters'].get(str(cid or '').strip())
    if not raw or not raw.get('versions'):
        return {'ok': False, 'why': 'That chapter is empty, so there is nothing to confirm yet.'}
    cur = raw['versions'][-1]['n']
    if n is not None and int(n) != cur:
        return {'ok': False, 'why': 'Version %s is not the current one (%s), so it was not confirmed.'
                                    % (n, cur)}
    raw['confirmed'] = True
    docs[sha] = doc
    _write(STORE, docs)
    return {'ok': True, 'chapter': _chapter_view(str(cid), raw)}


def versions(kit):
    """The chapter versions a derivation reads right now, or the ones that are missing."""
    got = state(kit)
    have, missing = {}, []
    for c in got['chapters']:
        if c['status'] == EMPTY:
            missing.append({'chapter': c['id'], 'question': c['question']})
        else:
            have[c['id']] = c['current']
    return have, missing


def resolve(kit, wanted):
    """The chapter keys that answer a canonical name, the live track's first."""
    got = state(kit)
    live = {t['track'] for t in got.get('tracks') or [] if t.get('state') == 'on'}
    hits = []
    for c in got['chapters']:
        if c['status'] == EMPTY:
            continue
        if c['id'] == wanted or c.get('base') == wanted:
            hits.append(c)
    hits.sort(key=lambda c: 0 if c.get('track') in live else 1)
    return hits


def require(kit, ids, used_as=None):
    """Whether a derivation may run: every chapter it needs has a version.

    This is the door the aim path and the theme path go through, so an empty chapter stops them with
    the question that fills it, rather than letting them derive from nothing."""
    ids = [str(x) for x in (ids or [])]
    sha = _sha(kit)
    if not sha:
        return {'ok': False, 'loaded': False, 'missing': [],
                'why': 'No brand kit is loaded, so there is no strategy document to derive from.'}
    have, missing = versions(kit)
    for want in list(ids):
        hits = resolve(kit, want)
        if hits:
            have[want] = hits[0]['current']
    gone = [m for m in missing if m['chapter'] in ids and m['chapter'] not in have]
    if gone:
        return {'ok': False, 'missing': gone, 'have': have,
                'why': 'The strategy document is not ready: %s. %s'
                       % (', '.join(m['chapter'] for m in gone),
                          ' '.join(m['question'] for m in gone))}
    out = {'ok': True, 'have': {k: v for k, v in have.items() if k in ids}, 'used_as': []}
    if used_as:
        # a derivation that used one chapter in place of another says so, with the version it read
        for stand_in, for_what in used_as.items():
            if stand_in not in have:
                return {'ok': False, 'missing': [{'chapter': stand_in,
                                                  'question': QUESTIONS.get(stand_in, '')}],
                        'why': 'The chapter standing in for %s is empty, so nothing can be derived '
                               'from it.' % for_what}
            out['used_as'].append({'chapter': stand_in, 'version': have[stand_in],
                                   'used_as': str(for_what)})
    return out


def stale(chapters, kit):
    """Whether a derivation's recorded chapter versions are still the current ones.

    Returns what moved, and nothing when it all still stands."""
    if not chapters:
        return []
    have, _missing = versions(kit)
    moved = []
    for cid, n in sorted((chapters or {}).items()):
        cur = have.get(cid, 0)
        if cur != n:
            moved.append({'chapter': cid, 'recorded': n, 'current': cur})
    return moved


def record(kind, ident, kit, chapters, used_as=None, extra=None):
    """One line for one derived thing: what it is, and which chapter versions it read.

    The composed prompt is not stored, so this line is what keeps its derivation: the prompt's hash is
    in extra, and the chapter versions are here."""
    sha = _sha(kit)
    line = {'at': _now(), 'kind': str(kind), 'id': str(ident), 'kit_sha': sha,
            'chapters': {str(k): int(v) for k, v in (chapters or {}).items()},
            'used_as': list(used_as or []), 'extra': dict(extra or {})}
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(LEDGER, 'a', encoding='utf-8') as f:
        f.write(json.dumps(line, ensure_ascii=False) + '\n')
    return line


def _lines():
    out = []
    try:
        with open(LEDGER, encoding='utf-8') as f:
            for raw in f:
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    out.append(json.loads(raw))
                except ValueError:
                    continue
    except OSError:
        return []
    return out


def derived(kit=None):
    """Every derived thing, newest line per thing, with whether its chapters have moved since."""
    sha = _sha(kit) if kit is not None else ''
    latest, order = {}, []
    for line in _lines():
        if sha and line.get('kit_sha') != sha:
            continue
        key = (line.get('kind'), line.get('id'))
        prev = latest.get(key)
        cur = dict(line)
        if prev is not None:
            # the older line stays in the file; this is the mark that it was written again
            cur['superseded_by'] = line.get('at')
            cur['previous'] = prev.get('at')
        latest[key] = cur
        if key not in order:
            order.append(key)
    out = []
    for key in order:
        line = dict(latest[key])
        line['moved'] = stale(line.get('chapters'), kit) if kit is not None else []
        line['stale'] = bool(line['moved'])
        out.append(line)
    return out


def needs_regenerating(kit=None):
    """What a chapter change left behind, grouped by the chapter that moved: the screen's list.

    `written` is how many things have been recorded at all, so the screen can tell "nothing has been
    written yet" apart from "everything written is current" instead of saying "nothing" to both."""
    groups = {}
    lines = list(derived(kit))
    for line in lines:
        for m in line.get('moved') or []:
            g = groups.setdefault(m['chapter'], {'chapter': m['chapter'], 'name': NAMES.get(m['chapter'], m['chapter']),
                                                 'current': m['current'], 'things': []})
            g['things'].append({'kind': line.get('kind'), 'id': line.get('id'),
                                'recorded': m['recorded'], 'at': line.get('at')})
    out = [groups[k] for k in CHAPTERS if k in groups]
    return {'ok': True, 'count': sum(len(g['things']) for g in out), 'written': len(lines),
            'groups': out}
