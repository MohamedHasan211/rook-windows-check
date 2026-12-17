# -*- coding: utf-8 -*-
"""The manifest: a section is found by the role it plays, never by the position it sits in.

Five of his eighteen chapters do not follow the six-step spine - their falsifier is the last section
rather than the fourth - so a loader that counts sections gets one of the two structures wrong, and the
wrong one reaches him as a wrong prompt. This holds the three rules:

- a role resolves through the manifest, and the same role lands on section 6 in one chapter and
  section 4 in another;
- anything the manifest does not map is reported as unmapped, with the word it used, never guessed
  into a role;
- a strategy with no manifest says so in one line and assigns nothing by position.
"""
import json, os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-manifest-')
os.environ['ROOK_DATA'] = data
import strategy, strategy_load, strategy_manifest  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

SRC = tempfile.mkdtemp(prefix='rook-manifest-src-')
os.makedirs(os.path.join(SRC, 'b2c'))

SPINE = [('claim', 'The decision the chapter serves'), ('claim_detail', 'The claim in detail'),
         ('evidence', 'The evidence'), ('method', 'The method'),
         ('falsifier', 'The test that would falsify it'), ('changes', 'What changes in his work'),
         ('empty', 'What stays empty')]
ODD = [('claim', 'The decision the chapter serves'), ('claim_detail', 'The claim in detail'),
       ('evidence', 'The evidence'), ('method', 'The method'),
       ('changes', 'What changes in his work'), ('falsifier', 'The test that would falsify it')]

def write_chapter(track, stem, name, n):
    body = '# %s\n\n' % name
    for role, title in (SPINE if n == 1 else ODD):
        body += '## %s\n\nA line about %s. `[judgement]`\n\n' % (title, role)
    with open(os.path.join(SRC, track, stem + '.md'), 'w', encoding='utf-8') as f:
        f.write(body)
    with open(os.path.join(SRC, track, stem + '.json'), 'w', encoding='utf-8') as f:
        json.dump({'id': '%s-%s' % (track, stem), 'track': track, 'n': n, 'file': stem,
                   'name': name, 'version': '1.0', 'built': '2026-12-17', 'empty': [],
                   'rules': []}, f)

write_chapter('b2c', '01-icp', 'The ICP', 1)
write_chapter('b2c', '02-positioning', 'Positioning', 2)

MANIFEST = {'version': '1.0', 'chapters': {
    'b2c/01-icp': {'shape': 'six-step', 'sections': [
        {'n': i + 1, 'line': 3 + i * 4, 'role': r, 'title': t} for i, (r, t) in enumerate(SPINE)]},
    'b2c/02-positioning': {'shape': 'falsifier-last', 'sections': [
        {'n': i + 1, 'line': 3 + i * 4, 'role': r, 'title': t} for i, (r, t) in enumerate(ODD)] +
        [{'n': 7, 'line': 99, 'role': 'proof-of-something', 'title': 'A role nobody has defined'},
         {'n': 8, 'line': 103, 'title': 'A section with no role at all'}],
        'note': 'no dedicated evidence section: his words are cited inline'}}}

# ---- 1. the same role lands where the manifest says, not where a fixed order would put it
m = strategy_manifest.load(SRC) if False else None
with open(os.path.join(SRC, 'manifest.json'), 'w', encoding='utf-8') as f:
    json.dump(MANIFEST, f)
m = strategy_manifest.load(SRC)
check(m['ok'] and m['present'] and len(m['chapters']) == 2,
      'the manifest was not read: %r' % (m.get('why'),))
spine = strategy_manifest.section_for(m, 'b2c/01-icp', 'falsifier')
odd = strategy_manifest.section_for(m, 'b2c/02-positioning', 'falsifier')
check(spine and spine['n'] == 5 and odd and odd['n'] == 6,
      'the falsifier is not resolved through the manifest: %r / %r' % (spine, odd))
check(strategy_manifest.section_for(m, 'b2c/02-positioning', 'changes')['n'] == 5,
      'a role before the odd chapter\u2019s falsifier was resolved to the wrong section')
check(m['chapters']['b2c/02-positioning']['note'].startswith('no dedicated evidence'),
      'the manifest\u2019s note about a chapter without a dedicated section was dropped')
check(m['shapes'].get('six-step') == 1 and m['shapes'].get('falsifier-last') == 1,
      'the shapes are not counted: %r' % (m['shapes'],))

# ---- 2. what the manifest does not map is named, with the word it used, and never guessed
roles = [u['word'] for u in m['unmapped']]
check('proof-of-something' in roles, 'a role this build does not know was not reported as unmapped')
check('' in roles, 'a section with no role was silently given one')
check(all(u['why'] for u in m['unmapped']), 'an unmapped section has no reason')
line = strategy_manifest.summary(m)['line']
check('2 sections not mapped' in line and 'named below' in line,
      'the one line does not say how many sections are unmapped: %r' % (line,))
check(any('proof-of-something' in u['text'] for u in strategy_manifest.summary(m)['unmapped']),
      'the unmapped list does not name the role word the manifest used')

# ---- 3. the manifest is kept with the chapters it describes, and the screen can read it back
KIT = {'kit': 'Rook', 'kit_sha': 'man1111'}
res = strategy_load.load_strategy(SRC, KIT)
check(res['ok'] and res['manifest']['present'] is True,
      'the import did not read the manifest: %r' % (res.get('manifest'),))
st = strategy.state(KIT)
check(st['manifest']['present'] is True and '2 sections not mapped' in st['manifest']['line'],
      'the manifest is not kept with the strategy, so the screen cannot show it: %r'
      % (st.get('manifest'),))
check(len(st['manifest']['chapters']) == 2,
      'the screen cannot tell which chapter has which shape: %r' % (st['manifest']['chapters'],))

# ---- 4. no manifest: one line, and no role is assigned from position
os.remove(os.path.join(SRC, 'manifest.json'))
none = strategy_manifest.load(SRC)
check(none['present'] is False and none['why'] == strategy_manifest.NO_MANIFEST,
      'a strategy with no manifest does not say so in one line: %r' % (none.get('why'),))
check(none['chapters'] == {} and none['unmapped'] == [],
      'a strategy with no manifest still assigned roles from position')
res2 = strategy_load.load_strategy(SRC, {'kit': 'Rook', 'kit_sha': 'man2222'})
check(res2['manifest']['present'] is False and 'no manifest' in res2['manifest']['line'],
      'the import does not say that the strategy carries no manifest: %r' % (res2.get('manifest'),))
check(strategy_manifest.section_for(none, 'b2c/01-icp', 'falsifier') is None,
      'a role was resolved with no manifest at all')

# ---- 5. his own zip, which carries no manifest yet: the loader says so rather than counting sections
ZIP = '/downloads/rakza-strategy-c53b4fcd.zip'
if os.path.isfile(ZIP):
    real = strategy_manifest.load(strategy_load._unpack(ZIP)[0])
    check(real['present'] is False,
          'his zip was read as carrying a manifest it does not have')
else:
    check(True, '')

if fails:
    print('\n'.join(fails[:20]))
    print('%d of the manifest checks failed' % len(fails))
    sys.exit(1)
print('the manifest resolves a role by what a section is, not by where it sits (the falsifier is '
      'section 5 in one shape and section 6 in the other); a role this build does not know and a section '
      'with no role are both named as unmapped with the reason; the manifest is kept with the chapters so '
      'the screen can show it; and a strategy with no manifest says so in one line and assigns nothing')
