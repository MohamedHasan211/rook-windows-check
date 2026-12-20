# -*- coding: utf-8 -*-
"""Load the strategy into Rook: a folder or a zip of chapters, and a brand kit.

He said the files on his desktop will be thrown away: the strategy has to live inside Rook or it does
nothing. So this reads the folder or the zip once and writes every chapter into the store - per track,
per chapter, as the current version, with the earlier versions kept - and then the strategy screen shows
what landed, so he can see in one glance that it is inside the tool and not on his disk.

A chapter exists twice in the folder: `.md` to read and `.json` for the tool. The `.md` is kept as the
chapter's body, because that is what he reads on the screen, and the `.json` is kept beside it as the
chapter's data, because that is what the tool reads. Neither is edited: they go in as written.

A chapter that is already in the store gets a new version rather than being overwritten, and the store
marks what read the old one, which it already does for every chapter.
"""
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import strategy  # noqa: E402
import strategy_gaps  # noqa: E402
import brand_kit  # noqa: E402

STEM = re.compile(r'^(\d+)[-_](.+)$')


def _unpack(path):
    """A folder is used as it is; a zip is unpacked somewhere temporary and read from there."""
    path = str(path or '').strip()
    if not path:
        return None, 'No folder or zip was chosen.'
    if os.path.isdir(path):
        return path, ''
    if os.path.isfile(path) and zipfile.is_zipfile(path):
        out = tempfile.mkdtemp(prefix='rook-strategy-')
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if name.startswith('/') or '..' in name.split('/'):
                    continue          # a zip that tries to write outside the folder is not read
                z.extract(name, out)
        return out, ''
    if os.path.isfile(path):
        return None, 'That is a file, and it is not a zip. Choose the strategy folder or its zip.'
    return None, 'That path is not there.'


def _chapter_files(root):
    """Every chapter json in the folder, with the track it sits in."""
    out = []
    for base, dirs, names in os.walk(root):
        dirs[:] = [d for d in sorted(dirs) if not d.startswith('.')]
        for n in sorted(names):
            if not n.lower().endswith('.json'):
                continue
            full = os.path.join(base, n)
            try:
                with open(full, encoding='utf-8') as f:
                    data = json.load(f)
            except (OSError, ValueError):
                continue
            if not isinstance(data, dict) or not data.get('id') or 'version' not in data:
                continue
            rel = os.path.relpath(base, root)
            track = str(data.get('track') or (rel if rel != '.' else '')).strip()
            out.append({'path': full, 'stem': os.path.splitext(n)[0], 'data': data, 'track': track})
    return out


def _body(path):
    md = os.path.splitext(path)[0] + '.md'
    try:
        with open(md, encoding='utf-8') as f:
            return f.read().strip('\n'), os.path.basename(md)
    except OSError:
        return '', ''


def _same(raw, body, data):
    """Whether this chapter already holds exactly this text and this data."""
    versions = (raw or {}).get('versions') or []
    if not versions:
        return False
    cur = versions[-1]
    if (cur.get('body') or '').strip() != (body or '').strip():
        return False
    return json.dumps(cur.get('data') or {}, sort_keys=True, ensure_ascii=False) == \
        json.dumps(data or {}, sort_keys=True, ensure_ascii=False)


def load_strategy(path, kit):
    """Write every chapter in the folder or zip into the store, per track, as the current version."""
    root, why = _unpack(path)
    if not root:
        return {'ok': False, 'why': why}
    files = _chapter_files(root)
    if not files:
        return {'ok': False, 'why': 'No chapter was found in that folder: a chapter is a .json with an '
                                    'id and a version in it.'}
    got = strategy.state(kit)
    if not got.get('loaded'):
        return {'ok': False, 'why': got.get('why') or 'No brand kit is loaded, so there is nowhere to '
                                                      'keep the strategy.'}
    added, skipped, failed = [], [], []
    for f in files:
        track = f['track'] or 'b2c'
        key = '%s/%s' % (track, f['stem'])
        body, md_name = _body(f['path'])
        if not body:
            failed.append({'chapter': key, 'why': 'the .md that goes with it is missing or empty'})
            continue
        cur = (strategy.chapter(kit, key) or {}).get('chapter') or {}
        if _same(({'versions': cur.get('versions') or []}), body, f['data']):
            skipped.append({'chapter': key, 'why': 'already in the store, same text and same data'})
            continue
        gaps = strategy_gaps.gaps(f['data'])
        res = strategy.add_version(kit, key, body, 'imported', 'imported', data=f['data'],
                                   name=str(f['data'].get('name') or ''), track=track,
                                   questions=None, doc_id=str(f['data'].get('id') or ''))
        if not res.get('ok'):
            failed.append({'chapter': key, 'why': res.get('why')})
            continue
        added.append({'chapter': key, 'track': track, 'name': (res.get('chapter') or {}).get('name'),
                      'version': (res.get('chapter') or {}).get('current'),
                      'doc_id': str(f['data'].get('id') or ''),
                      'doc_version': f['data'].get('version'),
                      'characters': len(body),
                      'open_questions': gaps['count'], 'gap_field': gaps['field'],
                      'nested_empties': gaps['nested_count'], 'gaps_say': gaps['says'],
                      'md': md_name})
    # the manifest says what each section of a chapter is, by role, because five of the eighteen do not
    # follow the six-step spine. Absent is a state, said in one line, never a fallback to a fixed order.
    import strategy_manifest
    man = strategy_manifest.load(root)
    strategy.set_manifest(kit, man)
    st = strategy.state(kit)
    return {'ok': True, 'added': added, 'skipped': skipped, 'failed': failed,
            'manifest': strategy_manifest.summary(man),
            'count': len(added), 'tracks': st.get('tracks') or [],
            'open_questions': st.get('open_questions') or 0,
            'reconcile': reconcile(root, st),
            'why': _import_line(added, skipped, failed)}


def _import_line(added, skipped, failed):
    """The line the import card shows. When a chapter could not be read it leads, because a line that
    opens with what landed reads as done while a chapter is still missing."""
    if failed:
        return ('%d chapter%s could not be read; %d went in and %d were already in the store. The '
                'chapter that failed is listed under the card.'
                % (len(failed), '' if len(failed) == 1 else 's', len(added), len(skipped)))
    return ('%d chapter%s imported, %d already in the store, none failed. Imported is not answered: '
            'the questions each chapter still asks are counted under it.'
            % (len(added), '' if len(added) == 1 else 's', len(skipped)))


def reconcile(root, st=None):
    """The one number, and whether his EMPTY.md agrees with it.

    The chapters' count comes from one counter over every chapter's own file. EMPTY.md is his own prose
    count, and where it disagrees this says which chapter it counts differently and by how much, so the
    disagreement is named instead of one of the two being quietly preferred."""
    st = st or {}
    chapters = [c for c in (st.get('chapters') or []) if c.get('track')]
    total = sum(c.get('open_questions') or 0 for c in chapters)
    tracks = {}
    for c in chapters:
        tracks[c['track']] = tracks.get(c['track'], 0) + (c.get('open_questions') or 0)
    md = ''
    for base, dirs, names in os.walk(root):
        for n in names:
            if n.lower() == 'empty.md':
                try:
                    with open(os.path.join(base, n), encoding='utf-8') as f:
                        md = f.read()
                except OSError:
                    md = ''
    got = strategy_gaps.empty_md_total(md) if md else {'total': 0, 'chapters': []}
    by_key = {c['key']: c for c in chapters}
    diff = []
    for row in got['chapters']:
        c = by_key.get('%s/%s' % (row.get('track') or '', row['chapter']))
        if c and (c.get('open_questions') or 0) != row['count']:
            base = c.get('base') or ''
            diff.append({'chapter': row['chapter'],
                         'name': base.upper() if len(base) <= 4 else base.capitalize(),
                         'store': c.get('open_questions') or 0, 'empty_md': row['count']})
    # the line the screen shows, in his words rather than mine: no file names, and the arithmetic said
    if not md:
        why = ('The chapters ask %d questions across %d chapters.' % (total, len(chapters)))
    elif not diff:
        why = ('The chapters ask %d questions across %d chapters, and the count written beside them '
               'agrees.' % (total, len(chapters)))
    else:
        bits = []
        for d in diff:
            extra = d['empty_md'] - d['store']
            bits.append('the %s chapter asks %d and lists %d more of its own rules as unanswered'
                        % (d['name'], d['store'], extra) if extra > 0 else
                        'the %s chapter asks %d and is counted %d times'
                        % (d['name'], d['store'], d['empty_md']))
        joined = '; '.join(bits)
        why = ('The chapters ask %d questions across %d chapters. %s; counting both is where %d comes '
               'from.' % (total, len(chapters), joined[:1].upper() + joined[1:], got['total']))
    return {'chapters_total': total, 'per_track': tracks, 'chapter_count': len(chapters),
            'empty_md_total': got['total'], 'empty_md_present': bool(md),
            'agrees': (got['total'] == total) if md else None, 'differences': diff,
            'why': why}


def load_kit(path):
    """Load a brand kit from its folder. This is what the gate has been asking for with no way to give it."""
    got = brand_kit.load(path)
    if not got.get('ok'):
        return {'ok': False, 'why': got.get('why') or 'That folder is not a brand kit.'}
    import rooklib
    rooklib.save_config({'brand_kit': got['folder']})
    return {'ok': True, 'folder': got['folder'], 'name': got['name'],
            'summary': brand_kit.summary(got), 'missing': got.get('missing') or []}


def empty_list(kit):
    """What is still empty, written from the store by the one counter - the app's own EMPTY.md.

    His EMPTY.md is his document and is not edited. This is the list the app shows, so the number on the
    screen and the list he reads in Rook are the same count, and neither can drift from the chapters."""
    st = strategy.state(kit)
    if not st.get('loaded'):
        return {'ok': False, 'why': st.get('why') or 'No brand kit is loaded.'}
    out, total = [], 0
    for t in st.get('tracks') or []:
        rows = []
        for c in t['chapters']:
            if not c['open_questions']:
                continue
            rows.append({'chapter': c['key'], 'name': c['name'],
                         'count': c['open_questions'], 'field': c.get('gap_field') or '',
                         'nested': c.get('nested_empties') or 0,
                         'questions': c['questions']})
            total += c['open_questions']
        out.append({'track': t['track'], 'state': t['state'], 'chapters': rows,
                    'count': sum(r['count'] for r in rows)})
    return {'ok': True, 'total': total, 'tracks': out,
            'why': '%d question%s still open, counted from the chapters themselves.' %
                   (total, '' if total == 1 else 's')}
