# -*- coding: utf-8 -*-
"""The layer prompts come from the table and never from a template: one prompt per layer with the
six parts, the preparation line printed in its own terms, and the same inputs through two types
producing different prompts. A refused table produces none."""
import json, os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
import layers  # noqa: E402
import layer_prompts  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

HEADINGS = ('1. WHAT IT PRODUCES', '2. WHAT IT MAY READ', '3. THE RULE', '4. THE OUTPUT SHAPE',
            '5. HOW IT IS JUDGED', '6. WHAT SENDS IT BACK')

# ---- the three tables that pass produce one prompt per layer, with the six parts
import json as _json
_idx = _json.load(open(os.path.join(ROOT, 'seed', 'layers', 'index.json'), encoding='utf-8'))
ALL = [_m['piece_type'] for _m in _idx['files'].values()]
for piece_type in ALL:
    r = layer_prompts.prompts_for(piece_type)
    check(r.get('ok') is True, 'no prompts came out of %r: %r' % (piece_type, r.get('why')))
    if not r.get('ok'):
        continue
    t = layers.table_for(piece_type)
    check(len(r['prompts']) == len(t['layers']),
          '%s gave %d prompts for %d layers' % (piece_type, len(r['prompts']), len(t['layers'])))
    for prompt, L in zip(r['prompts'], t['layers']):
        for h in HEADINGS:
            check(h in prompt, '%s %s: the prompt has no %r' % (piece_type, L['id'], h))
        check(('THE PREPARATION FOR THIS LAYER' in prompt) == bool(str(L.get('preparation') or '').strip()),
              '%s %s: the preparation line is printed when the table has none, or left out when it has one'
              % (piece_type, L['id']))
        # the rule always arrives with its source, and a tool rule with its reason
        check('Source: ' in prompt, '%s %s: the rule has no source line' % (piece_type, L['id']))
        if 'tool rule' in str((L.get('prompt') or {}).get('basis') or ''):
            check('Why it is a rule of this tool' in prompt,
                  '%s %s: a tool rule arrived without its reason' % (piece_type, L['id']))
        # the reason is required of a layer that produces candidates, and only of those: a layer
        # whose output is one value he supplies would read as if the tool would write it
        if layer_prompts.tool_candidates(L):
            check('Every candidate comes with its reason' in prompt,
                  '%s %s: the output does not require the reason' % (piece_type, L['id']))
        else:
            check('Every candidate comes with its reason' not in prompt,
                  '%s %s: the candidate line is printed where the tool proposes nothing'
                  % (piece_type, L['id']))
    check('THE ASSEMBLY' in r['assembly'], '%s: no assembly prompt' % piece_type)
    check(r['assembly'].count('\n  ') >= len(t['layers']),
          '%s: the assembly prompt does not list every layer' % piece_type)

# ---- the thin marking covers eleven types, and every prompt of each says so
thin_types = [m['piece_type'] for m in _idx['files'].values() if m.get('thin')]
check(len(thin_types) == 18, 'the index marks %d thin types, not 18' % len(thin_types))
for pt in thin_types:
    r = layer_prompts.prompts_for(pt)
    check(r.get('ok') and all('THIN TYPE' in p for p in r['prompts']),
          'a thin type (%s) does not carry the thin line on every prompt' % pt)

# ---- the same inputs through two types give different prompts
dp = layer_prompts.prompts_for('design post')
rl = layer_prompts.prompts_for('reel')
check(dp['ok'] and rl['ok'], 'one of the two types produced no prompts')
if dp['ok'] and rl['ok']:
    check(len(dp['prompts']) != len(rl['prompts']),
          'the two types have the same number of prompts, so the count is not coming from the tables')
    common = set(dp['prompts']) & set(rl['prompts'])
    check(not common, 'these prompts are identical between the two types: %r' % (list(common)[:2],))
    # the same ingredient, prepared in its own terms in each type
    td, tr = layers.table_for('design post'), layers.table_for('reel')
    dprep = {L.get('ingredient'): (L.get('preparation') or '') for L in td['layers'] if L.get('ingredient')}
    rprep = {L.get('ingredient'): (L.get('preparation') or '') for L in tr['layers'] if L.get('ingredient')}
    shared = [k for k in dprep if k in rprep and dprep[k].strip() and rprep[k].strip()]
    check(bool(shared), 'the two types share no ingredient with a preparation line, so the test proves nothing')
    same = [k for k in shared if dprep[k].strip() == rprep[k].strip()]
    check(not same, 'these ingredients are prepared word for word the same in both types: %r' % (same,))

# ---- all five types produce prompts now, and the LinkedIn attachment layer prints the record it reads
for piece_type in ALL:
    r = layer_prompts.prompts_for(piece_type)
    check(r.get('ok') is True, '%s produced no prompts: %r' % (piece_type, r.get('why')))
    # a thin type says so in every prompt rather than presenting the same confidence
    thin = [k for k, m in _idx['files'].items() if m['piece_type'] == piece_type and m.get('thin')]
    if thin:
        check(all('THIN TYPE' in p for p in (r.get('prompts') or [])),
              '%s is marked thin and its prompts do not say so' % piece_type)
lp = layer_prompts.prompts_for('LinkedIn post')
if lp.get('ok'):
    att = [p for p in lp['prompts'] if "It also reads the user\u2019s record, and not a layer: his logged hours." in p]
    check(len(att) == 1, 'the layer that reads his hours does not say so in its prompt: %r' % (len(att),))

# ---- the candidate line is printed only where the tool produces candidates; a layer whose output
# is one value he supplies says what he supplies and what it is checked against instead
reel = layer_prompts.prompts_for('reel')
if reel.get('ok'):
    one = [x for x in reel['prompts'] if x.startswith('LAYER 1 OF')][0]
    check('The user supplies this one. The tool proposes nothing of its own here.' in one,
          'a layer whose output is one value he supplies still reads as if the tool would produce it')
    check('What it is checked against:' in one,
          'the layer he supplies does not say what it is checked against')
    check('Every candidate comes with its reason' not in one,
          'the candidate line is printed on a layer that produces no candidates')
    cand = [x for x in reel['prompts'] if 'Every candidate comes with its reason' in x]
    check(len(cand) > 0, 'no layer in the reel carries the candidate line at all')
    # and the count the table gives is what decides it, not the decider alone
    table_r = layers.table_for('reel')
    n_cand = sum(1 for L in table_r['layers'] if layer_prompts.tool_candidates(L))
    check(len(cand) == n_cand, 'the candidate line is printed on %d layers and %d produce candidates'
          % (len(cand), n_cand))

# ---- a refused table produces no prompts, and names what is wrong
tmp = tempfile.mkdtemp(prefix='rook-layers-')
bad = {'piece_type': 'broken type', 'layers': [
    dict(layers.table_for('design post')['layers'][0], id='B1', name='Second',
         prompt=dict(layers.table_for('design post')['layers'][0]['prompt'], may_read=['Third'])),
    dict(layers.table_for('design post')['layers'][0], id='B2', name='Third',
         prompt=dict(layers.table_for('design post')['layers'][0]['prompt'], may_read=[]))]}
json.dump(bad, open(os.path.join(tmp, 'broken.json'), 'w', encoding='utf-8'), ensure_ascii=False)
r = layer_prompts.prompts_for('broken type', directory=tmp)
check(r.get('ok') is False, 'a refused table produced prompts')
check('refused' in (r.get('why') or ''), 'the answer does not say it was refused')
said = ' '.join(r.get('problems') or [])
check('reads forward' in said and 'Third' in said,
      'the refusal does not name the layer and the forward read: %r' % (said[:200],))
check('Fix:' in said, 'the refusal says what to do about it')
shutil.rmtree(tmp, ignore_errors=True)

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the prompts come from all %d tables, two types give different prompts, a thin type says so, and a refused table gives none' % len(ALL))
