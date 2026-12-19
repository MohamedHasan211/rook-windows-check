# -*- coding: utf-8 -*-
"""The layer engine's table side: the five layer tables, read and checked.

A layer is his definition (16 Dec 20:43): one decision no other layer takes, a rule with a source,
and an output that can pass or fail. A table is refused on load if a layer reads forward, because
the input list is the edge in the order: a layer must come after everything it reads and before
everything that reads it, and the table's own order is the tie-break.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
LAYER_DIR = os.path.join(APP_DIR, 'seed', 'layers')
SIX_PARTS = ('role', 'rule', 'source', 'output_shape', 'judged_by', 'sent_back_by')
# the seventh thing a layer must carry, and the reason it is required: his specification says the
# tool decides the hook and states it, and that is only true where the layer names who decides
DECIDES = 'who_decides'
DECIDED_BY = 'decided_by'      # the older field, kept so the two can be compared rather than trusted
WHO = ('tool', 'him', 'both')
KINDS = ('check', 'mixed', 'judgement')


def field_definitions(directory=None):
    """The index's own words for who_decides and kind, so the screen prints the definitions the
    data carries rather than a sentence written here."""
    _decl, idx = index_declared(directory)
    return idx.get('field_definitions') or {}


def _norm(s):
    s = str(s or '').strip().lower()
    s = re.sub(r'[^a-z0-9 ]+', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def table_files(directory=None):
    d = directory or LAYER_DIR
    out = []
    for name in sorted(os.listdir(d)):
        if not name.endswith('.json') or name == 'index.json':
            continue
        out.append(os.path.join(d, name))
    return out


# the tables are read on every screen and there are eighty-seven of them, so a table is kept in
# memory until the file on disk changes. The key carries the file's own stamp, so a corrected table
# that he drops in is read again rather than served from the old one.
_CACHE = {}
_INDEX_CACHE = {}


def load_table(path):
    try:
        st = os.stat(path)
        key = (os.path.abspath(path), st.st_mtime_ns, st.st_size)
    except OSError:
        key = None
    if key is not None and key in _CACHE:
        return _CACHE[key]
    with open(path, encoding='utf-8') as f:
        t = json.load(f)
    if key is not None:
        if len(_CACHE) > 400:
            _CACHE.clear()
        _CACHE[key] = t
    return t


def index_declared(directory=None):
    """The declared fields and the index itself. The index keys them by file (design-post), and a
    layer may also declare its own fields in its entry, which wins; the index is where the five
    tables state them today."""
    path = os.path.join(directory or LAYER_DIR, 'index.json')
    try:
        st = os.stat(path)
        key = (os.path.abspath(path), st.st_mtime_ns, st.st_size)
    except OSError:
        return {}, {}
    if key in _INDEX_CACHE:
        return _INDEX_CACHE[key]
    try:
        with open(path, encoding='utf-8') as f:
            idx = json.load(f)
    except Exception:  # noqa: BLE001
        return {}, {}
    got = (idx.get('declared_fields') or {}, idx)
    _INDEX_CACHE.clear()
    _INDEX_CACHE[key] = got
    return got


def declared_for_key(key, directory=None):
    """The declared fields for one table, found by its file key (design-post) or its piece type."""
    decl, idx = index_declared(directory)
    if key in decl:
        return decl[key]
    for k, meta in (idx.get('files') or {}).items():
        if _norm(meta.get('piece_type')) == _norm(key):
            return decl.get(k) or {}
    return {}


def _declared_fields(layers, declared=None):
    """The fields each layer declares: its own entry first, then the index for this file."""
    out = {}
    declared = declared or {}
    for L in layers:
        p = L.get('prompt') or {}
        fields = p.get('declared_fields') or L.get('declared_fields') or declared.get(L.get('name')) or []
        if fields:
            out[L['id']] = [str(f) for f in fields]
    return out


def _resolve(ref, layers, declared=None):
    """A reference in may_read, against the layer names. Returns (layer id or None, how, why).

    Two forms are allowed and nothing else: a layer's name exactly as it appears in the same file,
    and Layer.field, which resolves to that layer only when the layer declares the field. A short
    form or a guess is refused, because an input list that cannot be read is not an order.
    """
    r = str(ref or '').strip()
    if not r:
        return None, None, 'the reference is empty'
    if '.' in r:
        base, field = r.split('.', 1)
        base, field = base.strip(), field.strip()
        hit = next((L for L in layers if L.get('name') == base), None)
        if hit is None:
            return None, None, 'there is no layer called %r in this table' % base
        fields = [f.lower() for f in _declared_fields(layers, declared).get(hit['id'], [])]
        if field.lower() not in fields:
            return None, None, ('%s (%s) does not declare a field %r; it declares %s'
                                % (hit['id'], hit.get('name'), field,
                                   ', '.join(fields) or 'no fields'))
        return hit['id'], 'the %s field of it' % field, None
    hit = next((L for L in layers if L.get('name') == r), None)
    if hit is None:
        near = [L.get('name') for L in layers if str(L.get('name') or '').lower().startswith(r.lower())]
        return None, None, ('there is no layer called %r in this table%s'
                            % (r, ('; the nearest names are ' + ', '.join(near[:3])) if near else ''))
    return hit['id'], 'exact', None


def validate(table, declared=None):
    """Everything a table has to satisfy before a prompt is generated from it."""
    layers = table.get('layers') or []
    problems, notes = [], []
    ids = [L.get('id') for L in layers]
    if len(set(ids)) != len(ids):
        problems.append('two layers share an id')
    if not layers:
        problems.append('the table holds no layers')

    order = {L['id']: i for i, L in enumerate(layers)}
    by_id = {L['id']: L for L in layers}
    unresolved, read_as, reads_records, mentions_record = [], [], [], []
    for i, L in enumerate(layers):
        p = L.get('prompt') or {}
        who = str(L.get(DECIDES) or '').strip().lower()
        if not who:
            problems.append('%s (%s) does not say who decides it. Fix: fill who_decides with tool, '
                            'him or both, because a layer that does not name its decider cannot be '
                            'checked against what he asked for.' % (L.get('id'), L.get('name')))
        elif who not in WHO:
            problems.append('%s (%s) says who_decides is %r. Fix: tool, him or both, and nothing '
                            'else.' % (L.get('id'), L.get('name'), L.get(DECIDES)))
        kind = str(L.get('kind') or '').strip().lower()
        if not kind:
            problems.append('%s (%s) does not say who judges the result. Fix: fill kind with check, '
                            'mixed or judgement; who decides and who judges are different '
                            'questions.' % (L.get('id'), L.get('name')))
        elif kind not in KINDS:
            problems.append('%s (%s) says kind is %r. Fix: check, mixed or judgement, and nothing '
                            'else.' % (L.get('id'), L.get('name'), L.get('kind')))
        old = str(L.get(DECIDED_BY) or '').strip()
        if who in WHO and old:
            low = old.lower()
            got = ('both' if ('propos' in low or 'overrul' in low)
                   else 'tool' if low.startswith('tool decides')
                   else 'him' if low.startswith('he') else '')
            if got and got != who:
                problems.append('%s (%s) says who_decides is %s and decided_by is %r, which reads as '
                                '%s. Fix: make the two agree; the layer has one decider.'
                                % (L.get('id'), L.get('name'), who, old, got))
        for part in SIX_PARTS:
            if not str(p.get(part) or '').strip():
                problems.append('%s (%s) has no %s in its prompt. Fix: the table needs that part '
                                'written for this layer.' % (L.get('id'), L.get('name'), part))
        # condition 2: a rule with a source, and a tool rule carries its reason
        basis = str(p.get('basis') or '')
        if not basis:
            problems.append('%s (%s) names no basis for its rule. Fix: book, a named external '
                            'source, or "tool rule" with its reason.' % (L.get('id'), L.get('name')))
        # a tool rule carries its reason, and the tables write it in one of two places
        reason = str(L.get('tool_rule_reason') or L.get('conditional') or '').strip()
        if 'tool rule' in basis and not reason:
            problems.append('%s (%s) is a tool rule with no written reason. Fix: write the reason '
                            'in tool_rule_reason or in conditional, or give it a source.'
                            % (L.get('id'), L.get('name')))
        # condition 3: an output that can be judged
        jb = p.get('judged_by') or {}
        if not isinstance(jb, dict) or not (jb.get('machine') or jb.get('human')):
            problems.append('%s (%s) has no way to judge its output. Fix: say what the machine '
                            'reads, or what he reads, or both.' % (L.get('id'), L.get('name')))
        # the order: nothing may read forward
        for ref in p.get('may_read') or []:
            got, how, why = _resolve(ref, layers, declared)
            if got is None:
                unresolved.append({
                    'layer': '%s (%s)' % (L['id'], L['name']), 'reference': ref,
                    'fix': 'Fix: %s. Either rename the reference to a layer that exists in this '
                           'file, or add the layer; a field is written Layer.field and is valid '
                           'only when that layer declares it.' % why})
                continue
            if got == L['id']:
                problems.append('%s (%s) reads itself («%s»). Fix: a layer cannot take its input '
                                'from its own output; name the layer that decides it.'
                                % (L['id'], L['name'], ref))
                continue
            if order[got] >= i:
                other = by_id[got]
                problems.append(
                    '%s (%s) reads forward: it reads «%s», which is %s (%s) at position %d, after '
                    'it at position %d. Fix: either rename the reference to the layer that already '
                    'decides this input, or decide which of the two layers takes the decision and '
                    'move the other one; the order is the consequence of that decision.'
                    % (L['id'], L['name'], ref, other.get('id'), other.get('name'),
                       order[got] + 1, i + 1))
            elif how != 'exact':
                read_as.append('%s reads «%s» as %s (%s), by %s'
                               % (L['id'], ref, by_id[got].get('id'), by_id[got].get('name'), how))
        # a record is not a layer and is not an edge in the order, but it is still an input
        recs = p.get('reads_records') or L.get('reads_records') or []
        for rec in recs:
            if not str(rec or '').strip():
                problems.append('%s (%s) lists an empty record. Fix: name the record it reads.'
                                % (L['id'], L['name']))
        if recs:
            reads_records.append('%s (%s) reads his record: %s'
                                 % (L['id'], L['name'], ', '.join(str(x) for x in recs)))
        elif re.search(r'(logged hours|hours he has|hours available|his hours)', json.dumps(p, ensure_ascii=False), re.I):
            # the rule talks about his record and the input list does not declare it: the prompt
            # would print the rule without telling him what it needs. Reported, not refused, because
            # only the author of the table can say whether it is an input or just how the rule reads.
            mentions_record.append('%s (%s) mentions his record in its rule and does not declare '
                                   'reads_records' % (L['id'], L['name']))
        if not str(p.get('must_not_read') or '').strip():
            notes.append('%s names no must_not_read' % L['id'])
    # a reference that resolves to nothing is not a note: the table cannot be ordered, so it is
    # refused the same way a forward read is. A typo caught here never reaches his screen.
    ok = not problems and not unresolved
    return {'ok': ok, 'problems': problems, 'unresolved': unresolved, 'notes': notes,
            'read_as': read_as, 'reads_records': reads_records,
            'mentions_record': mentions_record,
            'piece_type': table.get('piece_type'), 'layers': len(layers)}


def validate_all(directory=None):
    out = []
    decl, _idx = index_declared(directory)
    for path in table_files(directory):
        t = load_table(path)
        key = os.path.basename(path)[:-5]
        v = validate(t, decl.get(key) or declared_for_key(t.get('piece_type'), directory))
        v['file'] = os.path.basename(path)
        out.append(v)
    return out


def thin_for(piece_type, directory=None):
    """The index's thin marking for a type, or None. A thin type is one where the book and the
    platforms publish little, so its prompts say so rather than presenting the same confidence."""
    decl, idx = index_declared(directory)
    for k, meta in (idx.get('files') or {}).items():
        if _norm(meta.get('piece_type')) == _norm(piece_type):
            return meta.get('thin') or None
    return None


def declared_for(piece_type, directory=None):
    return declared_for_key(piece_type, directory)


def table_for(piece_type, directory=None):
    for path in table_files(directory):
        t = load_table(path)
        if _norm(t.get('piece_type')) == _norm(piece_type):
            return t
    return None
