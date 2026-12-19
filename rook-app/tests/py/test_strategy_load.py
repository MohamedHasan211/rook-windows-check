# -*- coding: utf-8 -*-
"""Loading the strategy and the brand into Rook, from a folder or a zip.

He said the files on his desktop will be thrown away: the strategy has to live inside Rook or it does
nothing. So this holds the loader where it can be held without his disk: per track, per chapter, the
current version, the earlier versions kept, the .md as the body he reads and the .json as the data the
tool reads, the open questions counted, and a second import writing a new version rather than
overwriting. Nothing in a chapter is edited on the way in.
"""
import json, os, shutil, sys, tempfile, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
data = tempfile.mkdtemp(prefix='rook-load-')
os.environ['ROOK_DATA'] = data
import strategy  # noqa: E402
import strategy_load  # noqa: E402
import rooklib  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

# ---- a strategy folder with two tracks, chapters as .md and .json, the way his own folder is
SRC = tempfile.mkdtemp(prefix='rook-src-')
def chapter(track, stem, name, version, md, questions):
    d = os.path.join(SRC, 'rakza-strategy', track)
    os.makedirs(d, exist_ok=True)
    body = '# %s\n\n%s\n\nA line with a `[told]` tag.\n' % (name, md)
    with open(os.path.join(d, stem + '.md'), 'w', encoding='utf-8') as f:
        f.write(body)
    with open(os.path.join(d, stem + '.json'), 'w', encoding='utf-8') as f:
        json.dump({'id': '%s-rakza-%s' % (stem, track), 'name': name, 'version': version,
                   'track': track, 'track_state': 'on' if track == 'b2c' else 'off',
                   'open_questions': questions, 'segment': {'one_line': 'kept as data'}},
                  f, ensure_ascii=False)
    return body

bodies = {
    'b2c/01-icp': chapter('b2c', '01-icp', 'The ICP', '1.0', 'The live track ICP.', ['Who exactly?']),
    'b2c/03-personas': chapter('b2c', '03-personas', 'The personas', '1.0', 'One persona.', []),
    'b2c/08-plan': chapter('b2c', '08-plan', 'The plan', '1.0', 'The plan.', ['Which days?']),
    'b2b/01-icp': chapter('b2b', '01-icp', 'The ICP', '1.1', 'The future track ICP.', ['Size in?', 'Size out?']),
    'b2b/08-plan-1-goals': chapter('b2b', '08-plan-1-goals', 'The goals', '1.0', 'Goals.', []),
}
ZIP = os.path.join(tempfile.mkdtemp(prefix='rook-zip-'), 'rakza-strategy.zip')
with zipfile.ZipFile(ZIP, 'w') as z:
    for base, dirs, names in os.walk(SRC):
        for n in names:
            full = os.path.join(base, n)
            z.write(full, os.path.relpath(full, os.path.dirname(SRC)))

# ---- no kit, nothing to import into
check(strategy_load.load_strategy(SRC, {'kit': 'R', 'kit_sha': ''})['ok'] is False,
      'the strategy was imported with no kit loaded')
check(strategy_load.load_strategy('', {'kit': 'R', 'kit_sha': 'aaa'})['ok'] is False,
      'an empty path was accepted')
check(strategy_load.load_strategy(os.path.join(SRC, 'rakza-strategy', 'b2c', '01-icp.md'),
                                  {'kit': 'R', 'kit_sha': 'aaa'})['ok'] is False,
      'a file that is not a zip was accepted')

# ---- the kit: the same screen supplies it, and a folder without a brand.json is refused
kitdir = tempfile.mkdtemp(prefix='rook-kit-')
shutil.copyfile(os.path.join(ROOT, 'seed', 'brand.json'), os.path.join(kitdir, 'brand.json'))
check(strategy_load.load_kit(tempfile.mkdtemp())['ok'] is False,
      'a folder with no brand.json was loaded as a kit')
got = strategy_load.load_kit(kitdir)
check(got['ok'] is True and got['name'], 'the kit was not loaded from its folder')
KIT = rooklib.aim_list_kit()
check(KIT['loaded'] is True, 'the kit is not the loaded one after loading it')

# ---- the zip imports per track, per chapter, as the current version
out = strategy_load.load_strategy(ZIP, KIT)
check(out['ok'] is True and out['count'] == 5,
      'the zip did not import its five chapters: %r' % (out.get('why'),))
by_key = {c['key']: c for c in strategy.state(KIT)['chapters'] if c.get('track')}
check(sorted(by_key) == sorted(bodies), 'the chapters are not keyed by track and chapter: %r' % (sorted(by_key),))
for key, body in bodies.items():
    c = by_key[key]
    check(c['body'] == body.strip('\n'), '%s was edited on the way in' % key)
    check(c['current'] == 1 and c['source'] == 'imported', '%s is not version 1 marked imported' % key)
    check(c['status'] == 'written', '%s is not marked written' % key)
check(by_key['b2c/01-icp']['data'].get('segment', {}).get('one_line') == 'kept as data',
      'the .json data did not go in beside the text')
check(by_key['b2b/01-icp']['open_questions'] == 2, 'the open questions were not counted from the chapter')

# ---- two tracks, and the questions across them
st = strategy.state(KIT)
tracks = {t['track']: t for t in st['tracks']}
check(tracks['b2c']['state'] == 'on' and tracks['b2b']['state'] == 'off',
      'the track states are not what the chapters declared')
check(len(tracks['b2c']['chapters']) == 3 and len(tracks['b2b']['chapters']) == 2,
      'the chapters are not grouped by their track')
check(st['open_questions'] == 4, 'the open questions across both tracks are not counted: %r'
      % (st['open_questions'],))

# ---- a canonical name still finds the live track's chapter
check(strategy.require(KIT, ['icp'])['ok'] is True, 'the ICP could not be found by its plain name')
check(strategy.resolve(KIT, 'icp')[0]['key'] == 'b2c/01-icp',
      'the live track\u2019s ICP does not come first')

# ---- importing again writes nothing; a changed chapter writes version 2 and keeps version 1
again = strategy_load.load_strategy(SRC, KIT)
check(again['count'] == 0 and len(again['skipped']) == 5,
      'importing the same chapters twice wrote new versions: %r' % (again['added'],))
p = os.path.join(SRC, 'rakza-strategy', 'b2c', '03-personas.md')
with open(p, 'a', encoding='utf-8') as f:
    f.write('\nA corrected line.\n')
third = strategy_load.load_strategy(SRC, KIT)
check(third['count'] == 1 and third['added'][0]['chapter'] == 'b2c/03-personas',
      'a corrected chapter did not import as one new version: %r' % (third['added'],))
c = strategy.chapter(KIT, 'b2c/03-personas')['chapter']
check(c['current'] == 2 and len(c['versions']) == 2, 'the earlier version was not kept')
check('A corrected line.' in c['body'], 'the new version does not carry the correction')

# ---- a zip that tries to write outside the folder is not followed
bad = os.path.join(tempfile.mkdtemp(prefix='rook-bad-'), 'bad.zip')
with zipfile.ZipFile(bad, 'w') as z:
    z.writestr('../../escaped.txt', 'no')
out = strategy_load.load_strategy(bad, KIT)
check(out['ok'] is False, 'a zip with no chapter in it was accepted')

# ---- one counter for the gaps, whatever field a chapter keeps them in
import strategy_gaps  # noqa: E402
both = {'open_questions': ['a?', 'b?'], 'empty': ['c?', 'd?', 'e?']}
check(strategy_gaps.gaps(both)['count'] == 2 and strategy_gaps.gaps(both)['field'] == 'open_questions',
      'a chapter with both names was counted twice, or the wrong field was read')
only_empty = {'empty': ['c?', 'd?', 'e?']}
check(strategy_gaps.gaps(only_empty)['count'] == 3 and strategy_gaps.gaps(only_empty)['field'] == 'empty',
      'a chapter that keeps its gaps under "empty" was counted as zero')
nested = {'open_questions': ['a?'], 'segment': {'one_line': {'value': '', 'claim': 'empty'}}}
g = strategy_gaps.gaps(nested)
check(g['count'] == 1 and g['nested_count'] == 1 and 'marked empty inside' in g['says'],
      'an empty decision inside a chapter is not counted apart and not named: %r' % (g['says'],))
nothing = {'name': 'a chapter with no gap list at all'}
check(strategy_gaps.gaps(nothing)['count'] == 0 and 'no gap list' in strategy_gaps.gaps(nothing)['says'],
      'a chapter with no gap list reports zero as if it had been checked')

# ---- the screen, the import summary and the empty list are the same number
st = strategy.state(KIT)
summary = sum(c['open_questions'] for c in st['chapters'] if c.get('track'))
listing = strategy_load.empty_list(KIT)
check(st['open_questions'] == summary == listing['total'],
      'the counts disagree: state %r, sum of chapters %r, empty list %r'
      % (st['open_questions'], summary, listing['total']))
for t in listing['tracks']:
    check(t['count'] == sum(c['count'] for c in t['chapters']),
          'a track\u2019s total is not the sum of its chapters')
check(all(c['questions'] for t in listing['tracks'] for c in t['chapters']),
      'the empty list carries a chapter with a count but no questions')

# ---- and his EMPTY.md is compared, not edited: a disagreement is named with its chapter
mdfile = os.path.join(SRC, 'rakza-strategy', 'EMPTY.md')
with open(mdfile, 'w', encoding='utf-8') as f:
    f.write('## b2c track (live): the individual trainee\n\n### 01-icp (3)\n\n- q\n\n'
            '### 03-personas (0)\n\n## b2b track (future)\n\n### 01-icp (2)\n')
rec = strategy_load.reconcile(SRC, strategy.state(KIT))
check(rec['empty_md_present'] is True and rec['agrees'] is False,
      'the EMPTY.md comparison did not run, or claimed agreement when the numbers differ')
d0 = (rec['differences'] or [{}])[0]
check(d0.get('chapter') == '01-icp' and d0.get('store') == 1 and d0.get('empty_md') == 3,
      'the disagreement is not named with the right chapter and track: %r' % (rec['differences'],))
check('The ICP chapter' in rec['why'] and 'EMPTY.md' not in rec['why'] and '.md' not in rec['why'],
      'the reconciliation names a file instead of saying what it means: %r' % (rec['why'],))
check('The ICP chapter asks 1 and lists 2 more of its own rules as unanswered' in rec['why']
      and 'comes from' in rec['why'],
      'the reconciliation does not say where the extra count comes from: %r' % (rec['why'],))
with open(mdfile, 'w', encoding='utf-8') as f:
    f.write('## b2c track (live)\n\n### 01-icp (1)\n\n### 03-personas (0)\n\n### 08-plan (1)\n\n'
            '## b2b track (future)\n\n### 01-icp (2)\n\n### 08-plan-1-goals (0)\n')
rec2 = strategy_load.reconcile(SRC, strategy.state(KIT))
check(rec2['agrees'] is True, 'an EMPTY.md that agrees is reported as disagreeing: %r' % (rec2['why'],))

# ---- the line the import card shows: a chapter that could not be read leads, and "imported" never
# reads as answered
clean = strategy_load._import_line(['a', 'b'], [], [])
check(clean.startswith('2 chapters imported') and 'Imported is not answered' in clean,
      'the import line reads as done: %r' % (clean,))
broken = strategy_load._import_line(['a'], [], [{'chapter': 'x', 'why': 'y'}])
check(broken.startswith('1 chapter could not be read'),
      'the import line does not lead with the chapter that failed: %r' % (broken,))

if fails:
    print('\n'.join(fails[:20]))
    print('%d of the strategy load checks failed' % len(fails))
    sys.exit(1)
print('the strategy loads from a folder or a zip, per track and per chapter, as the current version '
      'with the earlier ones kept; the .md is the body and the .json the data, unedited; the open '
      'questions are counted per chapter and per track; a second import writes nothing and a changed '
      'chapter writes version 2; and the kit loads on the same screen')
