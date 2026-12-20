# -*- coding: utf-8 -*-
"""Every layer prompt says what it is, who it is for, and what to do with it.

Two faults are held here, and the second one is why this file was rewritten on 20 December.

The first: he took the prompt Rook generated for one layer into a model, and the model offered to
review the specification, turn it into an implementation, or use it to check something. The
specification was complete and said nothing about being a job, so it read as a document to discuss.
The prompt now says it is this layer, names the one action in this turn, and forbids that reading -
and the layer's own question is the only question in it.

The second: the opening and the piece block spoke about him in the third person - "get his answer",
"let him pick one", "Ask him only what this layer needs from him" - and a model handed that has no
referent for "him". He is not in the conversation the prompt creates; the model is. So both blocks
now address the model in the second person and name the person the work is for: the user. The
table's own text still says "he", because the table is the source of the rule and is printed
unchanged; the opening defines that word once, so the model has something to attach it to.

What this does not change, and checks that it has not: who decides each layer, and what the gate
reads. Every layer keeps the decider the table gives it.

The control is in the test and runs every time: the same prompt with the opening block cut out, which
is the prompt as it was before this block existed, must fail the same checks. A test that passes on a
prompt carrying no role and no instruction would prove nothing.
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
import layers  # noqa: E402
import layer_prompts  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

OPEN = 'YOU ARE THIS LAYER OF ONE PIECE:'
SPEC = '1. WHAT IT PRODUCES'

# the one action, in the layer's own terms: the user's answer, the layer's output, or a proposal to
# confirm. The person is named, not left as "him".
JOB = {'him': 'get the user\u2019s answer to this layer\u2019s question',
       'tool': 'produce this layer\u2019s output',
       'both': 'propose this layer\u2019s output and get the user\u2019s yes or the user\u2019s change'}

# the reading that failed, named so the model cannot take it
FORBID = ('do not ask the user what they want done with it',
          'or offer them options about it',
          'Do not describe this specification back to the user')

# the line that gives the table's third person a referent, and the only line allowed to say "he"
REFERENT = re.compile(r'^You write it for the user.*it means the user\.$')

BLOCK_MAX_LINES = 5      # a short opening, not a second specification
BLOCK_MAX_CHARS = 700
ADDED_LINES = 6          # five lines of instruction and the blank after them

# third person, about the person the work is for. In a prompt written by this tool there is no such
# person in the conversation: the model is the only one addressed.
THIRD = re.compile(r'\b(his|him|he|himself|she|her)\b', re.I)


def opening(prompt):
    """The opening block: the segment between the header and the specification, or ''."""
    for part in prompt.split('\n\n'):
        if part.startswith(OPEN):
            return part
    return ''


def without_block(prompt):
    """The prompt as it was before this block existed: the header and the specification, unchanged."""
    return '\n\n'.join(p for p in prompt.split('\n\n') if not p.startswith(OPEN))


def pieces(prompt):
    """The piece block: what the tool says about this piece, between the opening and part 1."""
    out = []
    for part in prompt.split('\n\n'):
        if part.startswith('THIS PIECE'):
            out.append(part)
    return out


def third_person(text, question=''):
    """Every third-person pronoun in a block, with the line it is on.

    Two things are exempt and nothing else. The referent line, which is the one place the tool says
    "he" on purpose, because the table says it and the line says what it means. And the layer's own
    question, quoted from the table: "Which of his pillars does this piece serve?" is the table's
    sentence, printed unchanged, and the referent line is what makes its "his" readable.
    """
    body = str(text or '')
    if question:
        body = body.replace('"%s"' % question, '"[the layer question]"')
    bad = []
    for line in body.split('\n'):
        if REFERENT.match(line.strip()):
            continue
        for m in THIRD.finditer(line):
            bad.append((m.group(0), line.strip()[:160]))
    return bad


def wrong(prompt, layer):
    """Everything this prompt is missing. Empty means it says what it is and what to do with it."""
    who = str(layer.get(layers.DECIDES) or '').strip().lower()
    q = str((layer.get('prompt') or {}).get('role') or '').strip()
    b = opening(prompt)
    out = []
    if not b:
        out.append('no opening block: the prompt never says it is this layer, and never names the '
                   'one action, so it reads as a document to discuss')
    else:
        if JOB.get(who, JOB['him']) not in b:
            out.append('the opening does not name the one action (%r)' % (who,))
        if '"%s"' % q not in b:
            out.append('the layer\u2019s own question is not the one put to the user: %r' % (q,))
        if b.count('?') != 1:
            out.append('the opening holds %d questions, and the layer\u2019s own is the only one allowed'
                       % b.count('?'))
        for f in FORBID:
            if f not in b:
                out.append('the opening does not forbid the shape that failed: %r' % (f,))
        if 'You write it for the user' not in b:
            out.append('the opening never says who the work is for, so the table\u2019s \u201che\u201d '
                       'has no referent')
        if len(b.split('\n')) > BLOCK_MAX_LINES:
            out.append('the opening is %d lines, over the %d a short opening takes'
                       % (len(b.split('\n')), BLOCK_MAX_LINES))
        if len(b) > BLOCK_MAX_CHARS:
            out.append('the opening is %d characters, over the %d a short opening takes'
                       % (len(b), BLOCK_MAX_CHARS))
    return out


# ---- every table, every layer: the opening and the piece block, checked on what they say
types = 0
prompts = 0
for path in layers.table_files():
    table = layers.load_table(path)
    if not table:
        continue
    types += 1
    ids = [L['id'] for L in table['layers']]
    for i, layer in enumerate(table['layers']):
        prompts += 1
        where = '%s %s' % (table.get('piece_type'), layer.get('id'))
        full = layer_prompts.layer_prompt(table, layer)
        for problem in wrong(full, layer):
            check(False, '%s: %s' % (where, problem))
        # the prompt with the opening cut out is the prompt as it was, and must fail the same checks
        if not wrong(without_block(full), layer):
            check(False, '%s: the control passed - a prompt with no opening block was accepted, so '
                         'these checks prove nothing' % where)
        # the header and the specification survive the block untouched
        for heading in ('1. WHAT IT PRODUCES', '2. WHAT IT MAY READ', '3. THE RULE',
                        '4. THE OUTPUT SHAPE', '5. HOW IT IS JUDGED', '6. WHAT SENDS IT BACK'):
            if heading not in full:
                check(False, '%s: the block removed part of the specification: %r' % (where, heading))
        if full.split(SPEC)[-1] != without_block(full).split(SPEC)[-1]:
            check(False, '%s: the block changed the specification after it' % where)
        # the second fault: nobody is spoken about in the third person
        for block in [opening(full)] + pieces(full):
            for word, line in third_person(block,
                                           str((layer.get('prompt') or {}).get('role') or '')):
                check(False, '%s: the prompt speaks about the user in the third person (%r): %r'
                             % (where, word, line))
        # the opening addresses the model, not the tool's author
        if 'You ' not in opening(full) and 'you ' not in opening(full):
            check(False, '%s: the opening does not address the model in the second person' % where)
        # who decides is the table's, and the block did not touch it
        if ('WHO DECIDES THIS LAYER: %s.' % str(layer.get(layers.DECIDES)).lower()) not in full:
            check(False, '%s: the layer no longer states the decider the table gives it' % where)

# ---- the referent line is the only place "he" is allowed, and it is on every prompt
t = layers.table_for('design post')
b = opening(layer_prompts.layer_prompt(t, t['layers'][0]))
check(any(REFERENT.match(l.strip()) for l in b.split('\n')),
      'the opening does not define the word the table uses for the user: %r' % (b,))

# ---- and the reading that failed is still named in the block, not left to the table
check('not a document to discuss' in b, 'the opening no longer forbids reading the prompt as a document')

if fails:
    print('\n'.join(fails[:40]))
    if len(fails) > 40:
        print('... and %d more' % (len(fails) - 40))
    sys.exit(1)
print('all %d layer prompts over %d types say what they are, name one action, put the layer\u2019s own '
      'question as the only one, address the model in the second person and name the person the work '
      'is for, forbid the offer to review the specification, and keep the table\u2019s decider; the '
      'prompt without that opening fails the same checks' % (prompts, types))
