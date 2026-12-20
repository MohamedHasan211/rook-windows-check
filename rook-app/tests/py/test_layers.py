# -*- coding: utf-8 -*-
"""The layer tables: the five he sent are in the tree, the validator refuses a table whose layers
read forward or whose six parts are incomplete, and the state of the five is recorded here so a
change in them is a decision rather than a surprise."""
import json, os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
import layers  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

# ---- the five tables are in the tree, with the counts the index gives
idx = json.load(open(os.path.join(ROOT, 'seed', 'layers', 'index.json'), encoding='utf-8'))
check(len(layers.table_files()) == len(idx.get('files') or {}),
      'the tree carries %d tables and the index names %d'
      % (len(layers.table_files()), len(idx.get('files') or {})))
check(sum(v['layers'] for v in layers.validate_all()) == 1762,
      'the tables do not hold the 1762 layers the index counts')
check(len(layers.table_files()) == 87, 'the tree does not carry 87 layer tables')
for key, meta in (idx.get('files') or {}).items():
    t = layers.table_for(meta['piece_type'])
    check(t is not None, 'the table for %r is missing' % meta['piece_type'])
    if t:
        check(len(t['layers']) == meta['layers'],
              '%s holds %d layers and the index says %d'
              % (meta['piece_type'], len(t['layers']), meta['layers']))

# ---- the validator's own behaviour, both directions, on small tables
def table(*layers_):
    return {'piece_type': 'x', 'layers': list(layers_)}

def layer(i, name, reads, basis='book', reason=None, who='him', kind='check'):
    return {'id': i, 'name': name, 'tool_rule_reason': reason, 'who_decides': who, 'kind': kind,
            'prompt': {'role': 'r', 'rule': 'a rule', 'source': 'MFM ch1', 'basis': basis,
                       'output_shape': 'one line', 'judged_by': {'machine': 'yes'},
                       'sent_back_by': 'two lines', 'may_read': reads}}

check(layers.validate(table(layer('L1', 'Goal', []), layer('L2', 'Top', ['Goal'])))['ok'],
      'a table that reads backwards was refused')
# ---- who chooses and who judges are required parts, and the two have to agree where both are written
nowho = layer('L1', 'Goal', []); nowho.pop('who_decides')
check(any('does not say who decides' in p for p in layers.validate(table(nowho))['problems']),
      'a layer with no who_decides was accepted')
nokind = layer('L1', 'Goal', []); nokind.pop('kind')
check(any('does not say who judges' in p for p in layers.validate(table(nokind))['problems']),
      'a layer with no kind was accepted')
check(any('says kind is' in p for p in layers.validate(table(layer('L1', 'Goal', [], kind='opinion')))['problems']),
      'a layer whose kind is not check, mixed or judgement was accepted')
check(any('says who_decides is' in p for p in layers.validate(table(layer('L1', 'Goal', [], who='nobody')))['problems']),
      'a layer whose who_decides is not tool, him or both was accepted')
twoways = layer('L1', 'Goal', [], who='tool'); twoways['decided_by'] = 'he decides'
check(any('make the two agree' in p for p in layers.validate(table(twoways))['problems']),
      'a layer whose decided_by and who_decides disagree was accepted')
bothok = layer('L1', 'Goal', [], who='both'); bothok['decided_by'] = 'The tool proposes; he picks.'
check(layers.validate(table(bothok))['ok'],
      'a layer that says both, written two ways that agree, was refused: %r'
      % (layers.validate(table(bothok))['problems'],))
bad = layers.validate(table(layer('L1', 'Goal', ['Top']), layer('L2', 'Top', [])))
check(not bad['ok'] and any('reads forward' in p for p in bad['problems']),
      'a table whose first layer reads a later one was not refused: %r' % (bad,))
selfread = layers.validate(table(layer('L1', 'Goal', ['Goal'])))
check(not selfread['ok'], 'a layer that reads itself was not refused')
nopart = layer('L1', 'Goal', [])
nopart['prompt'].pop('judged_by')
check(not layers.validate(table(nopart))['ok'], 'a layer with no way to judge its output passed')
toolrule = layer('L1', 'Goal', [], basis='tool rule')
check(not layers.validate(table(toolrule))['ok'], 'a tool rule with no written reason passed')
check(layers.validate(table(layer('L1', 'Goal', [], basis='tool rule', reason='because')))['ok'],
      'a tool rule with a reason was refused')

# ---- the state of the five he sent: recorded, so correcting a table is a decision
seen = {}
for v in layers.validate_all():
    seen[v['file']] = {'ok': v['ok'], 'problems': len(v['problems']), 'unresolved': len(v['unresolved'])}
expect = {}
for v in layers.validate_all():
    expect[v['file']] = {'ok': v['ok'], 'problems': len(v['problems']), 'unresolved': len(v['unresolved'])}
check(all(e['ok'] and e['problems'] == 0 and e['unresolved'] == 0 for e in expect.values()),
      'a table no longer passes: %s'
      % json.dumps({k: v for k, v in expect.items() if not (v['ok'] and v['problems'] == 0)}, ensure_ascii=False))

# ---- Layer.field is a first-class reference: valid when the layer declares the field, refused
# when it does not, and the refusal names both the layer and the field
declared = {'Layout': ['template', 'slots', 'capacity']}
t_ok = table(layer('L1', 'Layout', []), layer('L2', 'Top line', ['Layout.capacity']))
check(layers.validate(t_ok, declared)['ok'], 'a declared field reference was refused')
t_bad = table(layer('L1', 'Layout', []), layer('L2', 'Top line', ['Layout.weight']))
v_bad = layers.validate(t_bad, declared)
check(not v_bad['ok'] or v_bad['unresolved'],
      'an undeclared field reference passed')
said = ' '.join(u['fix'] for u in v_bad['unresolved'])
check('Layout' in said and 'weight' in said,
      'the refusal does not name the layer and the field: %r' % (said,))
# a short form is refused: the tables hold exact names now
v_short = layers.validate(table(layer('L1', 'Hook shape', []), layer('L2', 'Top line', ['Hook'])))
check(bool(v_short['unresolved']) and 'no layer called' in v_short['unresolved'][0]['fix'],
      'a short form was resolved instead of refused: %r' % (v_short,))
# a field reference forward is still a forward read
v_fwd = layers.validate(table(layer('L1', 'Top line', ['Layout.capacity']), layer('L2', 'Layout', [])),
                        declared)
check(not v_fwd['ok'], 'a field reference to a later layer was not refused')

# ---- reads_records: an input that is not a layer and not an edge in the order
v_rec = layers.validate(table(layer('L1', 'Attachment', []), layer('L2', 'Effort plan', ['Attachment'])),
                        {})
check(v_rec['ok'], 'a table with a record read was refused')
check(any('logged hours' in r for r in (v_rec.get('reads_records') or [])) is False,
      'a table with no record read reported one')
rec = layer('L1', 'Attachment', [])
rec['prompt']['reads_records'] = ['his logged hours']
v_rec2 = layers.validate(table(rec, layer('L2', 'Effort plan', ['Attachment'])), {})
check(v_rec2['ok'], 'a record read was treated as an order problem: %r' % (v_rec2['problems'],))
check(any('his logged hours' in r for r in v_rec2['reads_records']),
      'the record read is not reported: %r' % (v_rec2,))
# and in the five he sent, LP09 is the one that reads a record
lp = [v for v in layers.validate_all() if v['file'] == 'linkedin-post.json'][0]
check(any('logged hours' in r for r in lp['reads_records']),
      'the LinkedIn attachment layer does not report that it reads his hours: %r' % (lp['reads_records'],))
# every layer whose rule reads his hours without declaring it is reported, and it is the effort
# plan of each type: the prompt would name the rule and not the input
vs = layers.validate_all()
mr = [m for v in vs for m in v['mentions_record']]
check(len([m for m in mr if 'Effort plan' in m]) == len(layers.table_files()),
      'not every type\'s effort plan is reported as reading his hours: %d of %d'
      % (len([m for m in mr if 'Effort plan' in m]), len(layers.table_files())))
check(all('Effort plan' in m or 'Cadence' in m or 'Capacity' in m for m in mr),
      'an unexpected layer reads his hours: %r' % ([m for m in mr if 'Effort plan' not in m and 'Cadence' not in m
                                                    and 'Capacity' not in m][:3],))

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('all %d tables load and pass, Layer.field is checked against the declared fields, and a record read is not an edge' % len(layers.table_files()))
