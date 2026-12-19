# -*- coding: utf-8 -*-
"""The strategy document inside Rook: eight chapters, versions, and what was written from which one.

His rule: the document lives inside Rook, Rook keeps it and studies it, and everything is determined and
updated from it. So the record has to hold the chapters as versions, and every thing written out of them
has to record the version it read - otherwise a change to the document is a silent rewrite of everything
downstream, which is the failure this test exists to prevent.

Five properties, in the order he asked for them, with no model and no window:
1. a chapter change marks exactly what read the old version, and nothing else;
2. an empty chapter refuses derivation and asks its one question, from the aim path and the theme path;
3. a thing written again records the new version and the old line stays, marked superseded;
4. a derivation that used one chapter in place of another says so, with the version it read;
5. nothing is deleted by a chapter change.
"""
import json, os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-strategy-')
os.environ['ROOK_DATA'] = data
import strategy  # noqa: E402
import rooklib  # noqa: E402
import aims  # noqa: E402
import piece_state  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

# ---- the chapter set is the eight he named, and it does not widen
check(strategy.CHAPTERS == ('icp', 'positioning', 'personas', 'messaging', 'proof', 'competitors',
                            'tone', 'plan'),
      'the chapter set is not the eight he named: %r' % (strategy.CHAPTERS,))
check(len(strategy.QUESTIONS) == 8 and all(strategy.QUESTIONS[c].strip().endswith('?')
                                           for c in strategy.CHAPTERS),
      'a chapter has no question to ask when it is empty')
check(strategy.chapter('kit', 'channel strategy')['ok'] is False,
      'a chapter outside the eight was accepted')

KIT = {'kit': 'Rook', 'kit_sha': 'aaaa1111'}
OTHER = {'kit': 'Another brand', 'kit_sha': 'bbbb2222'}

# ---- no kit, no document; a kit, eight empty chapters that say so
check(strategy.state()['loaded'] is False and strategy.state()['chapters'] == [],
      'a document exists with no kit loaded')
st = strategy.state(KIT)
check(st['loaded'] is True and st['counts']['empty'] == 8,
      'a new brand did not start with eight empty chapters: %r' % (st['counts'],))
for c in st['chapters']:
    check(c['status'] == 'empty' and c['current'] == 0 and c['question'].endswith('?'),
          'an empty chapter does not say it is empty or does not ask its question: %r' % (c,))

# ---- property 2: an empty chapter refuses derivation, and says which question is missing
gate = strategy.require(KIT, ['personas', 'messaging'])
check(gate['ok'] is False, 'a derivation ran with empty chapters')
check([m['chapter'] for m in gate['missing']] == ['personas', 'messaging'],
      'the refusal does not name the empty chapters: %r' % (gate['missing'],))
check(all(m['question'].endswith('?') for m in gate['missing']),
      'the refusal does not carry the question that fills the chapter')
check(strategy.require(None, ['personas'])['ok'] is False, 'a derivation ran with no kit at all')

# ---- a version: written, dated, sourced, and not confirmed until he says so
v1 = strategy.add_version(KIT, 'personas', 'Owns a shop; wants repeats; says "I do not know where I stand".',
                          'he wrote it')
check(v1['ok'] is True and v1['chapter']['current'] == 1 and v1['chapter']['status'] == 'written',
      'the first version was not written: %r' % (v1.get('why'),))
check(v1['chapter']['at'] and v1['chapter']['source'] == 'he wrote it',
      'the version carries no date or no source')
check(strategy.add_version(KIT, 'personas', '   ')['ok'] is False,
      'an empty chapter body became a version')
check(strategy.confirm(KIT, 'personas')['chapter']['status'] == 'confirmed',
      'confirming the chapter did not mark it as his')
v2 = strategy.add_version(KIT, 'personas', 'Owns a shop; wants repeats; two personas, one for each side.')
check(v2['chapter']['current'] == 2 and v2['chapter']['status'] == 'written',
      'a new version did not move the chapter to version 2, or stayed confirmed without him reading it')
check([x['n'] for x in v2['chapter']['versions']] == [1, 2], 'the versions are not both kept')

# ---- property 1: a chapter change marks exactly what read the old version, and nothing else
strategy.add_version(KIT, 'tone', 'Warm to a neighbour; formal to a client.')
strategy.add_version(KIT, 'messaging', 'Three lines it always says.')
have, missing = strategy.versions(KIT)
check(have.get('tone') == 1 and have.get('messaging') == 1 and missing,
      'the versions read right now are not what the document holds')
strategy.record('aim', 'am-one', KIT, {'tone': 1})
strategy.record('aim', 'am-two', KIT, {'messaging': 1})
strategy.record('theme', 'th-one', KIT, {'tone': 1, 'messaging': 1})
before = strategy.derived(KIT)
check(all(not x['stale'] for x in before), 'a fresh derivation was already marked stale')
strategy.add_version(KIT, 'tone', 'Warm to a neighbour; formal to a client; never jokey with either.')
after = {x['id']: x for x in strategy.derived(KIT)}
check(after['am-one']['stale'] is True, 'a thing that read tone v1 was not marked after tone moved')
check(after['am-two']['stale'] is False,
      'a thing that never read tone was marked stale by a tone change')
check(after['th-one']['stale'] is True, 'a thing that read both chapters was not marked')
moved = {m['chapter']: (m['recorded'], m['current']) for m in after['am-one']['moved']}
check(moved == {'tone': (1, 2)}, 'the mark does not say which chapter moved and from what to what: %r' % (moved,))
need = strategy.needs_regenerating(KIT)
check([g['chapter'] for g in need['groups']] == ['tone'],
      'what needs regenerating is not grouped by the chapter that moved: %r' % (need['groups'],))
check(sorted(t['id'] for t in need['groups'][0]['things']) == ['am-one', 'th-one'],
      'the list of what needs regenerating is wrong: %r' % (need['groups'][0]['things'],))
# the screen has to tell "nothing written yet" apart from "everything written is current", so the list
# carries how many things exist at all, not only how many moved
check(need.get('written') == len(strategy.derived(KIT)),
      'the needs list does not say how many things have been written at all: %r' % (need.get('written'),))
check(need['written'] > need['count'],
      'the needs list cannot tell a stale thing from a written one in this fixture')

# ---- property 3: written again, the new version is recorded and the old line stays, marked superseded
strategy.record('aim', 'am-one', KIT, {'tone': 2})
fresh = {x['id']: x for x in strategy.derived(KIT)}
check(fresh['am-one']['stale'] is False, 'a thing written again is still marked stale')
check(fresh['am-one']['chapters'] == {'tone': 2}, 'the new line does not record the new version')
check(fresh['am-one'].get('superseded_by'),
      'the older line was not kept and marked superseded')
lines = [json.loads(x) for x in open(os.path.join(data, 'derivations.jsonl'), encoding='utf-8') if x.strip()]
check(len([x for x in lines if x['id'] == 'am-one']) == 2,
      'the older line was deleted instead of kept')

# ---- property 4: a chapter standing in for another says so, with the version it read
stand = strategy.require(KIT, ['messaging'], used_as={'messaging': 'tone'})
check(stand['ok'] is True and stand['used_as'] == [{'chapter': 'messaging', 'version': 1,
                                                    'used_as': 'tone'}],
      'a stand-in chapter was used without recording it: %r' % (stand.get('used_as'),))
check(strategy.require(KIT, ['messaging'], used_as={'proof': 'tone'})['ok'] is False,
      'an empty chapter stood in for another and nothing refused it')

# ---- property 5: nothing is deleted by a chapter change
docs = json.load(open(os.path.join(data, 'strategy.json'), encoding='utf-8'))
check(len(docs['aaaa1111']['chapters']['personas']['versions']) == 2 and
      len(docs['aaaa1111']['chapters']['tone']['versions']) == 2,
      'a chapter change deleted a version')
check(len([json.loads(x) for x in open(os.path.join(data, 'derivations.jsonl'), encoding='utf-8') if x.strip()]) >= 4,
      'a chapter change deleted a derivation line')

# ---- two brands on one machine: two documents, and neither reads the other
o = strategy.state(OTHER)
check(o['counts']['empty'] == 8, 'another brand inherited the first brand\u2019s chapters')
check(strategy.require(OTHER, ['personas'])['ok'] is False,
      'a derivation for the second brand read the first brand\u2019s chapter')

# ---- the aim path and the theme path are where he meets the refusal
kitdir = tempfile.mkdtemp(prefix='rook-kit-')
shutil.copyfile(os.path.join(ROOT, 'seed', 'brand.json'), os.path.join(kitdir, 'brand.json'))
rooklib.save_config({'brand_kit': kitdir})
g = rooklib.dispatch('/api/start', {'action': 'generate-aims'})
check(g.get('ok') is False and [m['chapter'] for m in g.get('missing', [])] == ['personas', 'messaging'],
      'the aim path did not refuse on empty chapters: %r' % (g.get('why'),))
gt = rooklib.dispatch('/api/start', {'action': 'generate-themes'})
check(gt.get('ok') is False and [m['chapter'] for m in gt.get('missing', [])] == ['icp', 'personas', 'plan'],
      'the theme path did not refuse on empty chapters: %r' % (gt.get('why'),))
lst = rooklib.dispatch('/api/start', {'action': 'aims'})
check([m['chapter'] for m in lst.get('needs') or []] == ['personas', 'messaging'],
      'the aim list does not say which chapter it needs before it can grow')
for cid, body in (('icp', 'Shop owners who sell to people they already know.'),
                  ('personas', 'Owns a shop; wants repeats; says "I do not know where I stand".'),
                  ('messaging', 'Three lines it always says.'),
                  ('plan', 'Two posts a week, one reel, one photo.'),
                  ('tone', 'Warm to a neighbour; formal to a client.')):
    got = rooklib.dispatch('/api/strategy', {'action': 'add-version', 'chapter': cid, 'body': body})
    check(got.get('ok') is True, 'the route did not save chapter %s: %r' % (cid, got.get('why')))
g2 = rooklib.dispatch('/api/start', {'action': 'generate-aims'})
check(g2.get('ok') is True and g2.get('count') == 0 and g2['derived_from'].get('personas') == 1,
      'the aim door did not open once the chapters were written: %r' % (g2.get('why'),))
check('no model is named' in (g2.get('why') or ''),
      'the door claims something was generated when no model is named')
g3 = rooklib.dispatch('/api/start', {'action': 'generate-themes'})
check(g3.get('ok') is True and g3['derived_from'].get('icp') == 1,
      'the theme door did not open once the chapters were written: %r' % (g3.get('why'),))

# ---- a piece opened now carries the chapter versions, and a prompt written for it records them
b = rooklib.dispatch('/api/start', {'action': 'begin', 'platform': 'facebook',
                                    'type': 'Facebook photo post', 'topic': 'tone',
                                    'aim': 'be known'})
check(b.get('ok') is True and b['piece']['derived_from'].get('tone') == 1,
      'the piece does not carry the chapter versions it was written under: %r'
      % (b.get('piece', {}).get('derived_from'),))
rooklib.dispatch('/api/layers', {'piece_type': 'Facebook photo post', 'pid': b['piece']['pid']})
lines = [json.loads(x) for x in open(os.path.join(data, 'derivations.jsonl'), encoding='utf-8') if x.strip()]
prompts = [x for x in lines if x['kind'] == 'prompt']
check(prompts and all(x['extra'].get('prompt_sha256') for x in prompts),
      'the composed prompts were not recorded with their hash')
check(all(x['chapters'] == b['piece']['derived_from'] for x in prompts),
      'the prompt lines do not record the chapter versions they were written from')
need = rooklib.dispatch('/api/strategy', {'action': 'needs-regenerating'})
check(need['count'] == 0, 'a fresh document already needs regenerating: %r' % (need.get('groups'),))
rooklib.dispatch('/api/strategy', {'action': 'add-version', 'chapter': 'tone',
                                   'body': 'Warm to a neighbour; formal to a client; never jokey.'})
need2 = rooklib.dispatch('/api/strategy', {'action': 'needs-regenerating'})
kinds = sorted({t['kind'] for g in need2['groups'] for t in g['things']})
check('piece' in kinds and 'prompt' in kinds,
      'a tone change did not add the piece and its prompts to what needs regenerating: %r' % (kinds,))
check(need2['count'] > need['count'], 'a tone change left nothing to regenerate')

if fails:
    print('\n'.join(fails[:20]))
    print('%d of the strategy checks failed' % len(fails))
    sys.exit(1)
print('the strategy document holds eight chapters as versions; an empty one refuses derivation from '
      'the aim path and the theme path with its question; a change marks exactly what read the old '
      'version (%d thing%s here), keeps everything, and says which chapter moved' %
      (need2['count'], '' if need2['count'] == 1 else 's'))
