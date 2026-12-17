# -*- coding: utf-8 -*-
"""The strategy's manifest: what each section of a chapter is, by role, instead of by its position.

Five of the eighteen chapters do not follow the six-step spine - their falsifier is the last section
rather than the fourth. A loader that counts sections meets two structures and gets one of them wrong,
and the wrong one reaches him as a wrong prompt. So a role is resolved through the manifest, and
anything the manifest does not map is reported as unmapped rather than guessed into a role.

Three rules:

- nothing is inferred from position. A section with no role is unmapped, not "probably evidence";
- a role this build does not know is unmapped too, with the word the manifest used, so a new role shows
  up in the interface instead of being silently dropped;
- a strategy with no manifest says so in one line. It never falls back to a fixed order.
"""
import json
import os

import strategy_load

# The roles this build knows what to do with. Anything else is unmapped and reported.
KNOWN = ('claim', 'claim_detail', 'evidence', 'method', 'method_detail', 'falsifier', 'changes',
         'empty', 'rules', 'chapter_specific', 'spine_index')

# A role that is a part of another role rather than a thing of its own: the method's own detail
# sections are read with the method, not beside it.
SUB_OF = {'method_detail': 'method'}

# The roles this build knows and does not use as content: the map of the six steps is an index, and a
# chapter's own sections are the chapter's, so neither is ever handed to a prompt as the chapter's body.
NOT_CONTENT = ('spine_index',)

# How a manifest may spell the same role. Only spellings, never a guess at meaning.
ALIASES = {
    'claimdetail': 'claim_detail',
    'claim_details': 'claim_detail',
    'claims': 'claim',
    'proof': 'evidence',
    'evidence_section': 'evidence',
    'the_method': 'method',
    'test': 'falsifier',
    'falsification': 'falsifier',
    'what_changes': 'changes',
    'stays_empty': 'empty',
    'empties': 'empty',
    'rule': 'rules',
    'own': 'chapter_specific',
    'specific': 'chapter_specific',
    'chapter_specifics': 'chapter_specific',
}

ROLE_WORDS = {'claim': 'the claim', 'claim_detail': 'the claim in detail', 'evidence': 'the evidence',
              'method': 'the method', 'falsifier': 'the test that would falsify it',
              'changes': 'what changes in his work', 'empty': 'what stays empty',
              'rules': 'the rules', 'chapter_specific': 'a section of its own'}

NO_MANIFEST = ('This strategy carries no manifest, so no section has a role: Rook reads the chapters '
               'as written and assigns nothing by position.')


def _role(word):
    r = str(word or '').strip().lower()
    for ch in (' ', '-', '.', '/'):
        r = r.replace(ch, '_')
    r = ALIASES.get(r.replace('_', ''), r)
    return r


def _section(one, n):
    """One section, however the manifest spells it. A missing role stays missing."""
    word = ''
    if isinstance(one, dict):
        word = str(one.get('role') or one.get('as') or one.get('kind') or '').strip()
        role = _role(word)
        title = str(one.get('title') or one.get('name') or one.get('heading') or '').strip()
        line = one.get('line', one.get('start', one.get('at')))
        num = one.get('n', n)
        note = str(one.get('note') or '').strip()
    elif isinstance(one, (list, tuple)) and one:
        # [line, role, title] or [role, line, title]: the role is the one word that is a role
        role, title, line, num = '', '', None, n
        for x in one:
            if isinstance(x, int):
                line = x
            elif isinstance(x, str) and _role(x) in KNOWN and not role:
                role = _role(x)
                word = x
            elif isinstance(x, str) and not title:
                title = x
    else:
        role, title, line, num, note = '', '', None, n, ''
    try:
        num = int(num)
    except (TypeError, ValueError):
        num = n
    try:
        line = int(line) if line is not None else None
    except (TypeError, ValueError):
        line = None
    # the word the manifest used is kept beside the role this build understands, so an unknown role is
    # reported in the manifest's own spelling instead of a normalised one he cannot search for
    return {'n': num, 'role': role, 'word': word or role, 'title': title, 'line': line,
            'note': note, 'sub_of': SUB_OF.get(role, '')}


def _chapter_key(key):
    k = str(key or '').strip().replace('\\', '/')
    return k


def load(root):
    """Read manifest.json at the strategy's root. Absent is a state, not a failure."""
    path = ''
    for base, dirs, names in os.walk(root or ''):
        for n in names:
            if n.lower() == 'manifest.json':
                path = os.path.join(base, n)
                break
        if path:
            break
    if not path:
        return {'ok': True, 'present': False, 'chapters': {}, 'unmapped': [], 'shapes': {},
                'why': NO_MANIFEST}
    try:
        with open(path, encoding='utf-8') as f:
            raw = json.load(f)
    except (OSError, ValueError) as e:
        return {'ok': False, 'present': True, 'chapters': {}, 'unmapped': [], 'shapes': {},
                'why': 'The manifest could not be read: %s' % e}
    rows = raw.get('chapters') if isinstance(raw, dict) else raw
    if isinstance(rows, dict):
        items = list(rows.items())
    elif isinstance(rows, list):
        items = []
        for one in rows:
            if not isinstance(one, dict):
                continue
            key = one.get('key') or one.get('id') or ''
            if not key and one.get('track') and one.get('chapter'):
                key = '%s/%s' % (one.get('track'), one.get('chapter'))
            items.append((key, one))
    else:
        return {'ok': False, 'present': True, 'chapters': {}, 'unmapped': [], 'shapes': {},
                'why': 'The manifest has no chapters in it.'}

    chapters, unmapped, shapes, aliases = {}, [], {}, {}
    for key, one in items:
        if not isinstance(one, dict):
            continue
        k = _chapter_key(key)
        if one.get('track') and one.get('path_md'):
            stem = os.path.splitext(os.path.basename(str(one.get('path_md'))))[0]
            store_key = '%s/%s' % (one.get('track'), stem)
            if store_key != k:
                aliases[k] = store_key
            k = store_key
        if one.get('id') and str(one.get('id')) != k:
            aliases[str(one.get('id'))] = k
        sections = [_section(s, i + 1) for i, s in enumerate(one.get('sections') or [])]
        roles = {}
        for s in sections:
            if not s['role']:
                unmapped.append({'chapter': k, 'n': s['n'], 'role': '', 'word': '', 'title': s['title'],
                                 'why': 'the manifest gives this section no role, so it is not used as '
                                        'one'})
                continue
            if s['role'] not in KNOWN:
                unmapped.append({'chapter': k, 'n': s['n'], 'role': s['role'], 'word': s['word'],
                                 'title': s['title'],
                                 'why': 'this build has no use for the role "%s" yet' % s['word']})
                continue
            roles.setdefault(s['role'], s)
        shape = str(one.get('shape') or '').strip() or ('six-step' if len(sections) == 6 else '')
        if shape:
            shapes[shape] = shapes.get(shape, 0) + 1
        chapters[k] = {'key': k, 'shape': shape, 'note': str(one.get('note') or '').strip(),
                       'sections': sections, 'roles': roles,
                       'unmapped': [u for u in unmapped if u['chapter'] == k]}
    if not chapters:
        return {'ok': False, 'present': True, 'chapters': {}, 'unmapped': [], 'shapes': {},
                'why': 'The manifest names no chapter.'}
    return {'ok': True, 'present': True, 'chapters': chapters, 'unmapped': unmapped,
            'shapes': shapes, 'aliases': aliases,
            'why': summary_text(chapters, unmapped, shapes)}


def summary_text(chapters, unmapped, shapes):
    """One line for the screen: how many chapters, which shapes, how many sections unmapped."""
    text = 'The manifest maps %d chapter%s' % (len(chapters), '' if len(chapters) == 1 else 's')
    if shapes:
        text += ': ' + ', '.join('%d on %s' % (n, s) for s, n in sorted(shapes.items(),
                                                                       key=lambda kv: -kv[1]))
    text += '.'
    if unmapped:
        text += (' %d section%s not mapped, and they are named below rather than guessed into a role.'
                 % (len(unmapped), '' if len(unmapped) == 1 else 's'))
    else:
        subs = sum(1 for c in chapters.values() for s in c['sections'] if s.get('sub_of'))
        text += ' Every section has a role this build uses'
        text += (' (%d of them are a detail of another role, read with it rather than beside it).' % subs
                 if subs else '.')
    return text


def _chapter(manifest, chapter):
    m = (manifest or {}).get('chapters') or {}
    key = _chapter_key(chapter)
    one = m.get(key)
    if one:
        return one
    alias = ((manifest or {}).get('aliases') or {}).get(key)
    return m.get(alias) if alias else None


def section_for(manifest, chapter, role):
    """The section that plays this role in this chapter, or None. Never a position."""
    one = _chapter(manifest, chapter)
    if not one:
        return None
    return (one.get('roles') or {}).get(_role(role))


def sections_for(manifest, chapter, role):
    """The section that plays this role and the sections that are a detail of it, in order."""
    one = _chapter(manifest, chapter)
    if not one:
        return []
    role = _role(role)
    out = []
    head = (one.get('roles') or {}).get(role)
    if head:
        out.append(head)
    for s in one.get('sections') or []:
        if s.get('sub_of') == role:
            out.append(s)
    return sorted(out, key=lambda x: x['n'])


def is_content(manifest, chapter, role):
    """Whether this role is content a prompt may carry. An index or a chapter's own section is not."""
    s = section_for(manifest, chapter, role)
    return bool(s) and _role(role) not in NOT_CONTENT


def summary(manifest):
    """What the screen says about the manifest, in one line and a list of what is unmapped."""
    m = manifest or {}
    if not m.get('present'):
        return {'present': False, 'line': m.get('why') or NO_MANIFEST, 'unmapped': [],
                'chapters': []}
    return {'present': True, 'ok': m.get('ok'), 'line': m.get('why') or '',
            'unmapped': [{'chapter': u['chapter'], 'text': '%s, section %s%s: %s'
                          % (u['chapter'], u['n'],
                             (' (' + u['title'] + ')') if u['title'] else '', u['why'])}
                         for u in (m.get('unmapped') or [])],
            'chapters': [{'key': c['key'], 'shape': c['shape'], 'note': c['note'],
                          'unmapped': len(c.get('unmapped') or [])}
                         for c in (m.get('chapters') or {}).values()]}
