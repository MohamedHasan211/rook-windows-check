# -*- coding: utf-8 -*-
"""The layer prompts, generated from a table and never from a template.

One prompt per layer, each carrying the six parts the table gives it: what it produces, what it may
read and what it may not, its rule with its source, its output shape with the candidate count and
the ceiling, how its output is judged, and what sends it back. The preparation line is printed
where the table gives one, because that is what makes two types with the same ingredient produce
different prompts. The assembly prompt comes last.

A table that fails the validator produces no prompts: a table that reads forward has not decided its
order, and generating prompts from it would hide that behind a working screen.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layers  # noqa: E402


def _reads(layer, table, declared=None):
    out = []
    for ref in (layer.get('prompt') or {}).get('may_read') or []:
        got, how, _why = layers._resolve(ref, table['layers'], declared)
        if got is None:
            out.append('«%s» (not a layer in this table)' % ref)
            continue
        other = next((L for L in table['layers'] if L['id'] == got), None)
        name = other.get('name') if other else got
        out.append('%s %s' % (got, name) if how == 'exact' else '%s %s (from «%s»)' % (got, name, ref))
    return out


# The three states a layer can carry that are not pass or fail. They come from the table's own
# ingredient, never from a list written here: money is his, a format can be gone, and a search
# phrase is decided before anything is made.
MONEY = 'budget'
AVAILABILITY = 'available'
EARLY = 'search_intent'
CONSENT = 'consent'
CAPACITY = 'capacity'


def layer_state(layer):
    """What this layer is, when it is not something the tool can pass or fail.

    A budget layer is waiting on him: the money is his decision and the tool records it. A layer
    that checks the format still exists can stop the piece: if it is gone, the later layers do not
    apply. A search layer is early work: it changes the brief rather than the copy.
    """
    ing = str(layer.get('ingredient') or '')
    rule = json.dumps(layer.get('prompt') or {}, ensure_ascii=False)
    if ing == MONEY:
        return {'state': 'waiting on him', 'blocks': True,
                'why': 'the money is the user\u2019s decision. The tool records the budget, the '
                       'flight and the '
                       'cap and never sets them, so this layer is not passed or failed and the piece '
                       'cannot be stamped while it is unset.'}
    if ing == AVAILABILITY and re.search(r'archiv|no longer|not a current format', rule, re.I):
        return {'state': 'can stop the piece', 'blocks': True,
                'why': 'the table says this format may be gone. If it is, the piece stops at this '
                       'layer with that reason and the layers after it do not apply.'}
    if ing == CONSENT:
        return {'state': 'waiting on his consent', 'blocks': True,
                'why': 'a business may only start a message to someone who agreed, in a way that can '
                       'be proved. The tool does not know whether this person opted in and does not '
                       'assume either way: with no consent on record the piece cannot be stamped.'}
    if ing == CAPACITY:
        return {'state': 'reads his day', 'blocks': False,
                'why': 'a number about the user\u2019s day, not about the copy: it reads their '
                       'logged hours and '
                       'prints the sum. The tool does not invent the hours, and it does not decide '
                       'how many replies the user can answer.'}
    if ing == EARLY:
        return {'state': 'early work', 'blocks': False,
                'why': 'decided before anything is made: it changes the brief rather than the copy.'}
    return {'state': '', 'blocks': False, 'why': ''}


HOOK = 'hook_shape'


def tool_candidates(layer):
    """How many candidates the layer's own text says the tool produces.

    A layer whose output is one value he supplies gives a count of zero, or names his own record
    ('Pick list', 'His pillars') without a count. That is not a layer the tool proposes anything
    for, and printing the candidate line on it would read as if the tool would write it.
    """
    t = str((layer.get('prompt') or {}).get('candidates') or '').strip().lower()
    if not t or t.startswith('0'):
        return 0
    m = re.search(r'up to (\d+)', t)
    if m:
        return int(m.group(1))
    m = re.match(r'(\d+)\b', t)
    if m:
        return int(m.group(1))
    m = re.search(r'ceiling[^0-9]*(\d+)', t)
    if m:
        return int(m.group(1))
    return 0

# what each decider means for this layer's text, so a layer he decides does not read like a layer
# the tool decides. The tool never asks itself to write his words.
ASKS = {
    'tool': 'The tool decides this one and states its reason; the user can overrule it.',
    'him': 'This one belongs to the user. The tool does not write it: it says what to write and '
           'what it will be judged on, and it checks the edges.',
    'both': 'The tool proposes and the user confirms or changes it. Nothing is settled until the '
            'user does.',
}


# What the model does in this turn, one thing and named. It is read from the layer's own decider and
# never from the type: a layer that is his is a question put to him, a layer the tool settles is
# output to produce, and a layer between the two is a proposal to confirm.
JOBS = {
    'him': 'get the user\u2019s answer to this layer\u2019s question, and nothing more',
    'tool': 'produce this layer\u2019s output, and nothing more',
    'both': 'propose this layer\u2019s output and get the user\u2019s yes or the user\u2019s '
            'change, and nothing more',
}

# The line that closes the opening block, the same on every layer. He took the prompt for one layer
# into a model and the model offered to review the specification, turn it into an implementation or
# use it to check something: it read the layer as a document. So the prompt says what it is, and
# names the shape it must not take.
NOT_A_DOCUMENT = ('Do not describe this specification back to the user, and do not ask the user what '
                  'they want done with it or offer them options about it: it is your job, not a '
                  'document to discuss.')


def role_block(table, layer, n, total):
    """The opening of every layer prompt: what this prompt is, and the one thing to do with it.

    A specification with no role and no instruction is a document to discuss, and a model handed one
    discusses it. This says the model is this layer, names the single action in the layer's own terms,
    puts the layer's own question as the only question it asks, and forbids the reading that failed:
    describing the spec back, or offering options about what to do with it.
    """
    who = str(layer.get(layers.DECIDES) or '').strip().lower()
    q = str((layer.get('prompt') or {}).get('role') or '').strip()
    name = str(layer.get('name') or '').strip()
    L = ['YOU ARE THIS LAYER OF ONE PIECE: LAYER %d OF %d OF A %s, THE %s LAYER.'
         % (n, total, str(table.get('piece_type') or '').upper(), name.upper()),
         # the referent, said once and in the second person: a model reading "he" or "his" in the
         # table below had nothing to attach it to, so it wrote about a person it could not name
         'You write it for the user, who owns this piece. Where the table says \u201che\u201d or '
         '\u201chis\u201d, it means the user.',
         'Your job in this turn is one thing: %s.' % JOBS.get(who, JOBS['him'])]
    if who == 'tool':
        # the layer answers this one itself; the user is asked only what the layer's own text needs
        L.append('This layer\u2019s question is the one you answer yourself: "%s"' % q)
        L.append('Ask the user only what this layer\u2019s rule and output shape need from them, and '
                 'nothing else. ' + NOT_A_DOCUMENT)
    else:
        L.append('The one question you put to the user is this layer\u2019s own, in your own words: '
                 '"%s"' % q)
        L.append('Ask the user nothing else. ' + NOT_A_DOCUMENT)
    return L


_AR_DIGITS = {ord(a): str(i) for i, a in enumerate('\u0660\u0661\u0662\u0663\u0664\u0665\u0666'
                                                      '\u0667\u0668\u0669')}


def latin(x):
    """An id as Latin digits: the prompt is English, and an Arabic numeral in it is not."""
    return str(x).translate(_AR_DIGITS)


def _read_ids(layer, table, declared=None):
    """The layer ids this layer may read, resolved the same way the prompt resolves them."""
    out = []
    for ref in (layer.get('prompt') or {}).get('may_read') or []:
        got, _how, _why = layers._resolve(ref, table['layers'], declared)
        if got and got not in out:
            out.append(got)
    return out


STANDARD = ('The rule in part 3 and the question in part 1 are the standard: they are not yours to '
            'rewrite, and an answer that only restates them is not an answer.')


def _brand_lines(brand, layer):
    """The brand and the kit decisions this layer can break, in the kit's own words."""
    if not brand:
        return []
    ident = brand.get('identity') or {}
    name = str(ident.get('name_latin') or ident.get('name_ar') or brand.get('name') or '').strip()
    out = ['   Brand: %s.' % name] if name else []
    try:
        import brand_exec
        for line in brand_exec.prompt_lines(brand, layer):
            out.append('   %s' % line)
    except Exception:  # noqa: BLE001
        pass
    return out


def _material(source):
    """The material slot: the passage that answers this layer's rule, with its source beside it.

    It belongs to the rule, not to the piece, so it is printed with or without a piece open. With
    nothing in the store that answers the rule, it says so: the nearest paragraph is not the answer.
    """
    out = ['   What the material says, with its source:']
    if source:
        import sources
        out.append('     \u201c%s\u201d' % re.sub(r'\s+', ' ', str(source.get('text') or ''))[:600])
        out.append('     Source: %s' % sources.source_line(source))
        out.append('     This is quoted, not written here. If it does not answer the rule in part 3, say '
                   'so and do not use it.')
    else:
        out.append('     Nothing in the store answers this layer\u2019s rule, so the rule is all there is.')
    return out


def piece_block(table, layer, piece, declared=None, brand=None, memory=None, source=None):
    """What this piece is, and what the layers above it already settled.

    This is the part that makes a prompt belong to one piece. The table's rule and question are the
    standard and are printed unchanged; everything here comes from the piece: its type, the platform
    it goes out on, the subject he picked, and the answers the earlier layers recorded. With no piece
    open the section says so, because a prompt with an invented subject is worse than one that names
    the gap.
    """
    if not piece:
        # the brand is the tool's, not the piece's, so its decisions are printed with or without one
        return (['THIS PIECE',
                 '   No piece is open, so this prompt is the layer\u2019s rule and nothing about a piece. '
                 'Open a piece - its type, platform, pillar and topic - and this section carries them, '
                 'with the answers the earlier layers settled.']
                + _brand_lines(brand, layer) + _material(source) + ['   ' + STANDARD])
    L = ['THIS PIECE, AS IT STANDS']
    # the brand is the first rule of the tool, so every prompt written for a piece carries it: one
    # line, read from the kit he loaded, never restated from memory
    L.extend(_brand_lines(brand, layer))
    bits = ['type %s' % (piece.get('piece_type') or table.get('piece_type') or '')]
    if piece.get('platform'):
        bits.append('platform %s' % piece['platform'])
    if piece.get('format'):
        bits.append('format %s' % piece['format'])
    if piece.get('identity'):
        bits.append('identity %s' % piece['identity'])
    L.append('   %s.' % '; '.join(bits))
    subj = ''
    try:
        import piece_state
        subj = piece_state.subject_line(piece)
    except Exception:  # noqa: BLE001
        subj = ''
    if subj:
        L.append('   About: %s.' % subj)
    ids = _read_ids(layer, table, declared)
    if ids:
        L.append('   The layers above this one, and what they settled:')
        gaps = []
        for lid in ids:
            other = next((x for x in table['layers'] if x['id'] == lid), None)
            name = (other or {}).get('name') or lid
            got = ''
            try:
                import piece_state
                got = piece_state.answered(piece, lid)
            except Exception:  # noqa: BLE001
                got = ''
            if got:
                L.append('     %s %s: %s' % (lid, name, got.replace('\n', ' ')))
            else:
                L.append('     %s %s: not answered yet' % (lid, name))
                gaps.append('%s %s' % (lid, name))
        if gaps:
            L.append('   Not answered yet: %s. That is a gap in this piece, not a blank: this layer '
                     'reads those answers and cannot invent them.' % ', '.join(gaps))
    else:
        L.append('   Nothing is settled above it: this is the first layer, so the subject above is '
                 'all this piece has decided.')
    # what he already published, and what came back: the next piece can avoid repeating itself, and
    # the writing can be informed by what did better - said as association, with the count beside it
    if memory:
        import piece_memory
        said = piece_memory.said_lines(memory)
        L.append('   What the user has already said, so this piece does not say it again:')
        if said:
            for line in said:
                L.append('     %s' % line)
        else:
            L.append('     Nothing yet: no earlier piece for this subject has its words on record.')
        L.append('   What the numbers say, and what they do not:')
        # the module writes these lines and is held to the cause guard; his own lines above are
        # quoted and nothing checks them
        for line in piece_memory.module_lines(memory):
            L.append('     %s' % line)
    L.extend(_material(source))
    L.append('   ' + STANDARD)
    return L


def _def(field, value):
    """The index's own definition of a field's value, printed as the table wrote it."""
    text = str((layers.field_definitions().get(field) or ''))
    m = re.search(r'\b%s: ([^.]*\.)' % re.escape(value), text)
    return m.group(1).strip() if m else text


def layer_prompt(table, layer, declared=None, thin=None, piece=None, brand=None, memory=None,
                 source_for=None):
    p = layer.get('prompt') or {}
    reads = _reads(layer, table, declared)
    n = [L['id'] for L in table['layers']].index(layer['id']) + 1
    L = []
    L.append('LAYER %d OF %d · %s %s' % (n, len(table['layers']), layer['id'], layer.get('name') or ''))
    L.append('Piece type: %s.' % (table.get('piece_type') or ''))
    if thin:
        L.append('THIN TYPE: %s Read this layer\u2019s output harder before you trust it.'
                 % (thin if isinstance(thin, str) else
                    'the book and the platforms publish little for this type.'))
    L.append('')
    L.extend(role_block(table, layer, n, len(table['layers'])))
    L.append('')
    _src = None
    if source_for:
        try:
            _src = source_for(str(p.get('rule') or ''))
        except Exception:  # noqa: BLE001
            _src = None
    L.extend(piece_block(table, layer, piece, declared, brand, memory, _src))
    L.append('')
    L.append('1. WHAT IT PRODUCES')
    L.append('   The question it answers: %s' % p.get('role'))
    L.append('')
    L.append('2. WHAT IT MAY READ')
    L.append('   %s' % (', '.join(reads) if reads else 'Nothing. This is the first layer.'))
    L.append('   It may not read: %s.' % (p.get('must_not_read') or 'the layers after it'))
    ids = _read_ids(layer, table, declared)
    if piece and ids:
        L.append('   What the layers above settled, in the user\u2019s words:')
        for lid in ids:
            other = next((x for x in table['layers'] if x['id'] == lid), None)
            got = ''
            try:
                import piece_state
                got = piece_state.answered(piece, lid)
            except Exception:  # noqa: BLE001
                got = ''
            L.append('     %s %s: %s' % (lid, (other or {}).get('name') or lid,
                                         got.replace('\n', ' ') if got else 'not answered yet'))
    recs = p.get('reads_records') or layer.get('reads_records') or []
    if recs:
        L.append('   It also reads the user\u2019s record, and not a layer: %s.'
                 % ', '.join(str(x) for x in recs))
    L.append('')
    # who chooses and who judges are two different questions, and the table's own definitions are
    # printed with them: a reader who does not know the difference will read one as the other
    who = str(layer.get(layers.DECIDES) or '').strip().lower()
    kind = str(layer.get('kind') or '').strip().lower()
    L.append('WHO DECIDES THIS LAYER: %s. %s' % (who, _def('who_decides', who)))
    L.append('   %s' % ASKS[who])
    L.append('WHO JUDGES THE RESULT: %s. %s' % (kind, _def('kind', kind)))
    if who == 'him' and kind == 'check':
        L.append('   This is a check, not a judgement of the work: the machine reads what is there '
                 'against the rule above and says whether it holds. Whether it is good is the user\u2019s to say.')
    L.append('')
    L.append('3. THE RULE')
    L.append('   %s' % p.get('rule'))
    L.append('   Source: %s (%s).' % (p.get('source'), p.get('basis')))
    reason = layer.get('tool_rule_reason') or layer.get('conditional')
    if reason and 'tool rule' in str(p.get('basis') or ''):
        L.append('   Why it is a rule of this tool: %s' % reason)
    L.append('')
    L.append('4. THE OUTPUT SHAPE')
    L.append('   %s' % (p.get('output_shape') if who != 'him'
                         else 'What the user writes: %s' % p.get('output_shape')))
    L.append('   %s' % p.get('candidates'))
    ncand = tool_candidates(layer)
    if ncand:
        L.append('   Every candidate comes with its reason. A candidate without its reason is not an output.')
    else:
        # one value, and his: the candidate line on this layer would read as if the tool would
        # produce something for him
        L.append('   ' + {'him': 'The user supplies this one. The tool proposes nothing of its own here.',
                          'tool': 'The tool settles this one and states it. There are no candidates to '
                                  'choose between.',
                          'both': 'Nothing to choose between here: the tool states it and the user '
                                  'confirms or changes it.'}.get(who, 'One value, and it is the '
                                                                  'user\u2019s.'))
        machine = (p.get('judged_by') or {}).get('machine')
        if machine:
            L.append('   What it is checked against: %s' % machine)
    if str(layer.get('ingredient') or '') == HOOK and who == 'tool':
        L.append('   The shape and its reason are printed together. A shape on its own is not an '
                 'output, and the tool never prints one without the other.')
    L.append('')
    L.append('5. HOW IT IS JUDGED')
    jb = p.get('judged_by') or {}
    if jb.get('machine'):
        L.append('   Read here: %s' % jb['machine'])
    if jb.get('human'):
        L.append('   Read by the user: %s' % jb['human'])
    L.append('')
    L.append('6. WHAT SENDS IT BACK')
    L.append('   %s' % p.get('sent_back_by'))
    if str(layer.get('preparation') or '').strip():
        L.append('')
        L.append('THE PREPARATION FOR THIS LAYER, IN ITS OWN TERMS')
        L.append('   %s' % layer['preparation'])
    if layer.get('function'):
        L.append('')
        L.append('Its function in the piece: %s.' % layer['function'])
    st = layer_state(layer)
    if st['state']:
        L.append('')
        L.append('STATE: %s. %s' % (st['state'].upper(), st['why']))
    # a rule about how often a type may be used is printed and not enforced: the engine has no
    # notion of frequency, and dropping the rule would be worse than saying so
    if re.search(r'frequency|how often|every post', json.dumps(p, ensure_ascii=False), re.I):
        L.append('')
        L.append('NOTE: this rule is about how often the type may be used, not about how well one '
                 'piece is made. The tool prints the rule and does not enforce it: it has no count '
                 'of what the user has published, and it will not pretend to check it.')
    return '\n'.join(L)


def assembly_prompt(table):
    L = []
    L.append('THE ASSEMBLY · %s' % (table.get('piece_type') or ''))
    L.append('')
    L.append('Collect these, in this order, and nothing else:')
    for i, layer in enumerate(table['layers'], 1):
        L.append('  %d. %s %s · %s' % (i, layer['id'], layer.get('name'),
                                       (layer.get('prompt') or {}).get('output_shape')))
    L.append('')
    steps = table.get('steps_not_layers') or []
    if steps:
        L.append('Then, and not as a layer:')
        for s in steps:
            L.append('  - %s' % s)
    goals = table.get('order_by_goal') or {}
    if goals:
        L.append('')
        L.append('The order the piece reads in, by where the reader starts:')
        for k, v in goals.items():
            L.append('  %s: %s' % (k, v))
    return '\n'.join(L)


# ---------------------------------------------------------------- the write
# The step after the assembly: the prompt that asks a model for the piece itself. It is not a layer
# of the table and is never counted as one - the 24 decide what the piece must be, and this asks for
# the thing he came for. He said it plainly on 20 December: "I wanted the prompt + the ai I'm using
# (arena.ai), to give me the final piece." He did all 24 layers for a reel and the chain ended in a
# production plan, because nothing in it wrote anything.
WRITE_ID = 'write'
WRITE_TITLE = 'Write the piece'
WRITE_TAKEN = ('Copy this, paste it into the model you use, and put what comes back in the box '
               'under it.')


def _arabic_word(term):
    """A trade word in the plain Arabic the tool already keeps for it."""
    try:
        import plain_words
        got = (plain_words.plain(term) or {}).get('word') or ''
        return got or str(term or '')
    except Exception:  # noqa: BLE001
        return str(term or '')


def _cap_for_piece(piece):
    """The word cap the type already carries, so the prompt states a length instead of a guess."""
    try:
        import rooklib
        specs = rooklib.platform_specs()
        spec = next((x for x in specs if x.get('id') == (piece or {}).get('platform')), None)
        fm = None
        if spec:
            fm = next((f for f in (spec.get('formats') or [])
                       if f.get('id') == (piece or {}).get('format')), None)
            if fm is None and spec.get('formats'):
                fm = spec['formats'][0]
        cap, _what = rooklib.cap_for(fm or {})
        return int(cap or 0)
    except Exception:  # noqa: BLE001
        return 0


def write_prompt(table, piece=None, brand=None):
    """One prompt, for one piece, that asks a model for the piece itself.

    It stands on what Rook already holds - the brand and its rules, the pillar, the platform, the
    length and the subject he gave - and not on the 24 layers: he said on 20 December that the
    prompts of the layers are useless to his outcome, and that what he wanted was one prompt and the
    model he uses giving him the final piece. So the 24 are a library under this prompt, and this
    works with none of them filled.

    Written in Egyptian Arabic from the first line to the last, because he is the one who judges the
    answer and a prompt he cannot read is a prompt he approves blind. The brand's own rules are
    quoted under it as they are: they are the brand's words, and a paraphrase of them here would be
    a claim this file is not entitled to make.
    """
    import piece_state
    t = table.get('piece_type') or ''
    L = ['اكتب القطعة نفسها · %s' % _arabic_word(t)]
    if piece and piece.get('platform'):
        L.append('بتتنشر على: %s' % piece.get('platform'))
    L.append('')
    L.append('شغلك في الرد ده حاجة واحدة: تكتب القطعة اللي هينشرها، مش تلخص تعليمات، ومش تسأل سؤال.')
    L.append('')
    name = ''
    if brand:
        ident = brand.get('identity') or {}
        name = str(ident.get('name_ar') or ident.get('name_latin') or brand.get('name') or '').strip()
    L.append('البراند: %s' % (name or 'البراند اللي القطعة دي بتتكلم بصوته'))
    subj = ''
    if piece:
        subj = str(piece.get('subject') or '').strip()
        if not subj:
            bits = []
            if piece.get('pillar_name') or piece.get('pillar'):
                bits.append(str(piece.get('pillar_name') or piece.get('pillar')))
            if piece.get('topic_name') or piece.get('topic'):
                bits.append(str(piece.get('topic_name') or piece.get('topic')))
            subj = ' — '.join([b for b in bits if b])
    L.append('الموضوع: %s' % (subj or 'مكتوب تحت في الإجابات، ولو مش مكتوب اكتبه من غير ما تخترع رقم'))
    if piece and piece.get('platform'):
        L.append('المنصة: %s' % piece.get('platform'))
    cap = _cap_for_piece(piece)
    if cap:
        L.append('الطول: %d كلمة كحد أقصى.' % cap)
    aim = str((piece or {}).get('aim') or '').strip()
    if aim:
        L.append('الهدف: %s' % aim)
    L.append('')
    L.append('المطلوب، بالظبط:')
    L.append('١. سطر الافتتاح زي ما هيظهر على الشاشة، بالكلمات اللي هتتكتب.')
    L.append('٢. المقاطع بالترتيب، وكل مقطع فيه اللي بيتقال فيه بالكلمات نفسها.')
    L.append('٣. الكابشن زي ما هيتلزق، جاهز للنشر.')
    L.append('٤. مقطع القفل: آخر سطر، واللي عايز القارئ يعمله.')
    L.append('')
    L.append('قواعد:')
    L.append('- عربي مصري، بصوت البراند وبنفس قواعده اللي تحت.')
    L.append('- جاهز للنشر زي ما هو: مفيش أقواس، مفيش «اكتب هنا»، مفيش بدائل، مفيش شرح.')
    L.append('- ممنوع ترد بملخص للمواصفات، أو بجدول، أو بإعادة التعليمات. الرد اللي مافيهوش '
             'افتتاح ومقاطع وكابشن وقفل يبقى رد غلط، وابدأ من الأول.')
    L.append('- ممنوع تسأل سؤال، وممنوع تقترح اختيارات. لو ناقصك حاجة، اكتب من اللي فوق.')
    L.append('- الطول اللي فوق هو الحاكم.')
    if brand:
        rules = []
        try:
            import brand_exec
            rules = [str(x) for x in brand_exec.prompt_lines(brand) if str(x).strip()]
        except Exception:  # noqa: BLE001
            rules = []
        if rules:
            L.append('')
            L.append('قواعد البراند زي ما هي، وبتتكلم بصوتها:')
            for line in rules:
                L.append('- %s' % line)
    return '\n'.join(L)


def prompts_for(piece_type, directory=None, piece=None, brand=None, memory=None,
                source_for=None):
    """Every layer prompt for a type, then the assembly prompt. A refused table gives none.

    Two pieces with the same stage, the same subject and the same state produce the same prompt, and
    that is correct behaviour, not a bug: what makes twenty posts a day different is the aim he writes
    for each piece, what he has already said, and what has changed since - all of which are inputs
    here. A prompt that came out identical for two pieces with different aims would be the fault; one
    that came out identical for the same state is the tool being reproducible, which is what makes a
    result auditable.
    """
    import piece_state
    table = layers.table_for(piece_type, directory)
    if table is None:
        return {'ok': False, 'why': 'There is no layer table for %r.' % piece_type}
    declared = layers.declared_for(piece_type, directory)
    thin = layers.thin_for(piece_type, directory)
    v = layers.validate(table, declared)
    if not v['ok']:
        return {'ok': False, 'why': 'The %s table is refused, so it produces no prompts.' % piece_type,
                'problems': v['problems'], 'unresolved': v['unresolved']}
    states = []
    for L in table['layers']:
        st = layer_state(L)
        if st['state']:
            states.append({'id': L['id'], 'name': L.get('name'), 'state': st['state'],
                           'blocks': st['blocks'], 'why': st['why']})
    return {'ok': True, 'piece_type': table.get('piece_type'),
            'prompts': [layer_prompt(table, L, declared, thin, piece, brand, memory, source_for)
                        for L in table['layers']],
            'thin': thin,
            'assembly': assembly_prompt(table), 'layers': len(table['layers']),
            # the write is the step after the assembly and is not a layer: it is not in 'prompts',
            # it does not change 'layers', and the table is untouched
            'write': (write_prompt(table, piece, brand) if piece else ''),
            'write_id': WRITE_ID, 'write_title': WRITE_TITLE, 'write_how': WRITE_TAKEN,
            'write_answer': (piece_state.answered(piece, WRITE_ID) if piece else ''),
            'states': states,
            'blocking': [x for x in states if x['blocks']],
            # a format the table says is gone is unavailable rather than merely blocked: the piece
            # stops at that layer and the layers after it do not apply
            'unavailable': next(({'id': x['id'], 'name': x['name'], 'why': x['why']}
                                 for x in states if x['state'] == 'can stop the piece'), None),
            'consent': next(({'id': x['id'], 'name': x['name'], 'why': x['why']}
                             for x in states if x['state'] == 'waiting on his consent'), None),
            'early': [x for x in states if x['state'] == 'early work']}
