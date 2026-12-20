# -*- coding: utf-8 -*-
"""Every layer prompt says what it is and what to do with it.

He took the prompt Rook generated for one layer into a model, and the model offered to review the
specification, turn it into an implementation, or use it to check something. The specification was
complete and said nothing about being a job, so it read as a document to discuss. This test holds the
three things that stop that: the prompt says it is this layer, names the one action in this turn, and
forbids the reading that failed - and the layer's own question is the only question in it.

The control is in the test and runs every time: the same prompt with the opening block cut out, which
is the prompt as it was before this block existed, must fail the same checks. A test that passes on a
prompt carrying no role and no instruction would prove nothing.
"""
import json, os, sys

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
HEADINGS = ('1. WHAT IT PRODUCES', '2. WHAT IT MAY READ', '3. THE RULE', '4. THE OUTPUT SHAPE',
            '5. HOW IT IS JUDGED', '6. WHAT SENDS IT BACK')

# the one action, in the layer's own terms: his answer, the layer's output, or a proposal to confirm
JOB = {'him': 'get his answer to this layer\u2019s question',
       'tool': 'produce this layer\u2019s output',
       'both': 'propose this layer\u2019s output and get his yes or his change'}

# the reading that failed, named so the model cannot take it
FORBID = ('do not ask what he wants done with it',
          'or offer him options about it',
          'Do not describe this specification back to him')

BLOCK_MAX_LINES = 5      # a short opening, not a second specification
BLOCK_MAX_CHARS = 700
ADDED_LINES = 5          # four lines of instruction and the blank after them


def opening(prompt):
    """The opening block: the segment between the header and the specification, or ''."""
    for part in prompt.split('\n\n'):
        if part.startswith(OPEN):
            return part
    return ''


def without_block(prompt):
    """The prompt as it was before this block existed: the header and the specification, unchanged."""
    return '\n\n'.join(p for p in prompt.split('\n\n') if not p.startswith(OPEN))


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
            out.append('the layer\u2019s own question is not the one put to him: %r' % (q,))
        if b.count('?') != 1:
            out.append('the opening holds %d questions, and the layer\u2019s own is the only one allowed'
                       % b.count('?'))
        for f in FORBID:
            if f not in b:
                out.append('the opening does not forbid the shape that failed: %r' % (f,))
        if len(b.split('\n')) > BLOCK_MAX_LINES:
            out.append('the opening is %d lines, over the %d a short opening takes'
                       % (len(b.split('\n')), BLOCK_MAX_LINES))
        if len(b) > BLOCK_MAX_CHARS:
            out.append('the opening is %d characters, over the %d a short opening takes'
                       % (len(b), BLOCK_MAX_CHARS))
        # the wrong job must not be offered on the way past: a layer that is his is not output to produce
        if who == 'him' and JOB['tool'] in b:
            out.append('a layer that is his is told to produce output instead of asking him')
    # the specification is unchanged behind the block, and it is still the six parts in order
    after = without_block(prompt)
    if SPEC not in after:
        out.append('the specification is gone from behind the opening block')
    if '   The question it answers: %s' % q not in after:
        out.append('section 1 no longer carries the layer\u2019s question as the table wrote it')
    seen = [h for h in HEADINGS if h in after]
    if seen != list(HEADINGS):
        out.append('the six parts are not all there in order behind the block: %r' % (seen,))
    if after.count('\n') + 1 != (prompt.count('\n') + 1) - ADDED_LINES:
        out.append('the opening block adds %d lines, not the %d a short opening takes'
                   % ((prompt.count('\n') + 1) - (after.count('\n') + 1), ADDED_LINES))
    return out


# ---- every layer of every type: the prompt says what it is, names one action, and forbids the
# reading that failed. The first line stays the header the screen reads for the card and its state.
_idx = json.load(open(os.path.join(ROOT, 'seed', 'layers', 'index.json'), encoding='utf-8'))
ALL = [_m['piece_type'] for _m in _idx['files'].values()]
n_layers = 0
for piece_type in ALL:
    r = layer_prompts.prompts_for(piece_type)
    check(r.get('ok') is True, 'no prompts came out of %r: %r' % (piece_type, r.get('why')))
    if not r.get('ok'):
        continue
    t = layers.table_for(piece_type)
    for i, (prompt, L) in enumerate(zip(r['prompts'], t['layers']), 1):
        n_layers += 1
        for w in wrong(prompt, L):
            check(False, '%s %s: %s' % (piece_type, L['id'], w))
        check(prompt.split('\n')[0] == 'LAYER %d OF %d \u00b7 %s %s'
              % (i, len(t['layers']), L['id'], L.get('name') or ''),
              '%s %s: the first line is no longer the header the screen reads: %r'
              % (piece_type, L['id'], prompt.split('\n')[0]))
    # the assembly is not a layer: it collects what the layers produced and says nothing about being one
    check(OPEN not in r['assembly'], '%s: the assembly prompt carries a layer\u2019s opening block' % piece_type)
    check(r['assembly'].startswith('THE ASSEMBLY'), '%s: the assembly prompt no longer opens as it did' % piece_type)

# ---- the control: the prompt as it was before this block existed must fail these checks, or they
# prove nothing. This is the defect he hit, held in the test.
fpp = layer_prompts.prompts_for('Facebook photo post')
check(fpp.get('ok'), 'the Facebook photo post produced no prompts')
if fpp.get('ok'):
    t = layers.table_for('Facebook photo post')
    first, L1 = fpp['prompts'][0], t['layers'][0]
    before = without_block(first)
    missing = wrong(before, L1)
    check(bool(missing), 'the control passed: the prompt with no opening block still satisfies the '
                         'checks, so this test proves nothing about the defect')
    for want in ('no opening block', 'the one action'):
        check(any(want in m for m in missing),
              'the control fails for the wrong reason: %r is not among %r' % (want, missing))
    # the layer he pasted is the one that was answered with an offer to review it: layer 1, the pillar
    check(L1.get('id') == 'FP01' and 'pillar' in str(L1.get('name')).lower(),
          'the layer this test reads first is not the pillar layer he pasted: %r' % (L1.get('id'),))
    check('Which of his pillars does this piece serve?' in opening(first),
          'the pillar layer\u2019s own question is not the one the opening puts to him')

if fails:
    # a tree that lost the block fails on every layer, so the first few say it and the count is the rest
    print('\n'.join(fails[:20]))
    if len(fails) > 20:
        print('... and %d more' % (len(fails) - 20))
    sys.exit(1)
print('all %d layer prompts over %d types say what they are, name one action, put the layer\u2019s own '
      'question as the only one, and forbid the offer to review the specification; the prompt without '
      'that opening fails the same checks' % (n_layers, len(ALL)))
