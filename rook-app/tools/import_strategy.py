# -*- coding: utf-8 -*-
"""Import his strategy documents into the strategy store, as version 1, marked imported.

The strategy lives inside Rook, not in five documents beside it. This reads the five documents and
writes them where the rest of the tool reads the strategy from:

  icp            <- the ICP document
  positioning    <- the positioning document
  plan           <- the channels, the goals and the number chain, and volume and cadence, as one
                    chapter body with three headed sections in that order

The text goes in as written: each document's own front matter, and its `told` / `material` / `market`
/ `judgement` / `empty` tags, are kept exactly, because those tags are how he sees what is his and what
is not. Nothing is retyped, nothing is summarised, and nothing is inferred into the chapters that stay
empty - the personas, the messaging, the proof, the competitors and the tone are left empty with their
questions.

Run it once, with the kit loaded:

  python tools/import_strategy.py <folder with the five documents>
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'core'))

import strategy  # noqa: E402

# The five documents, by the prefix of their file name, and where each one lands.
DOCS = (
    ('rakza-icp', 'icp', ''),
    ('rakza-positioning', 'positioning', ''),
    ('rakza-channels', 'plan', 'Channels'),
    ('rakza-goals', 'plan', 'Goals and the number chain'),
    ('rakza-volume', 'plan', 'Volume and cadence'),
)

SOURCE = 'imported'


def _find(folder, prefix):
    hits = []
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return []
    for n in names:
        if n.lower().startswith(prefix) and n.lower().endswith('.md'):
            hits.append(os.path.join(folder, n))
    return hits


def read_docs(folder):
    """The five documents, read as written, or the ones that are missing named."""
    got, missing = {}, []
    for prefix, chapter, heading in DOCS:
        files = _find(folder, prefix)
        if not files:
            missing.append(prefix)
            continue
        with open(files[0], encoding='utf-8') as f:
            got.setdefault(chapter, []).append((heading, f.read(), os.path.basename(files[0])))
    return got, missing


def bodies(folder):
    """One body per chapter: the document as written, and for the plan, three headed sections."""
    got, missing = read_docs(folder)
    if missing:
        return {}, missing
    out = {}
    for chapter, parts in got.items():
        if len(parts) == 1 and not parts[0][0]:
            out[chapter] = parts[0][1].strip('\n')
            continue
        pieces = []
        for heading, text, name in parts:
            pieces.append('## %s\n\n%s' % (heading, text.strip('\n')))
        out[chapter] = '\n\n'.join(pieces)
    return out, []


def run(folder, kit=None):
    """Write the documents into the store. Running it twice with the same documents changes nothing."""
    body, missing = bodies(folder)
    if missing:
        return {'ok': False, 'why': 'These documents are not in %s: %s.' % (folder, ', '.join(missing))}
    got = strategy.state(kit)
    if not got.get('loaded'):
        return {'ok': False, 'why': got.get('why') or 'No brand kit is loaded.'}
    done, skipped = [], []
    for chapter in ('icp', 'positioning', 'plan'):
        cur = strategy.chapter(kit, chapter)['chapter']
        if cur['status'] != strategy.EMPTY and (cur.get('body') or '').strip() == body[chapter].strip():
            skipped.append({'chapter': chapter, 'why': 'the current version is the same document'})
            continue
        added = strategy.add_version(kit, chapter, body[chapter], SOURCE, 'imported')
        if not added.get('ok'):
            return {'ok': False, 'why': added.get('why'), 'done': done}
        done.append({'chapter': chapter, 'n': added['chapter']['current'],
                     'characters': len(body[chapter])})
    return {'ok': True, 'done': done, 'skipped': skipped,
            'empty': [c['id'] for c in strategy.state(kit)['chapters'] if c['status'] == strategy.EMPTY]}


def main(argv):
    folder = argv[0] if argv else ''
    if not folder:
        print('Give the folder that holds the five documents.')
        return 2
    import rooklib
    kit = rooklib.aim_list_kit()
    out = run(folder, kit)
    if not out.get('ok'):
        print('Not imported: %s' % out.get('why'))
        return 1
    for d in out['done']:
        print('%s: version %d, %d characters, marked imported' % (d['chapter'], d['n'], d['characters']))
    for s in out['skipped']:
        print('%s: %s' % (s['chapter'], s['why']))
    print('Left empty, with their questions: %s' % ', '.join(out['empty']))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
