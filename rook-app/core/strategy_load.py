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
        questions = f['data'].get('open_questions') or []
        res = strategy.add_version(kit, key, body, 'imported', 'imported', data=f['data'],
                                   name=str(f['data'].get('name') or ''), track=track,
                                   questions=questions, doc_id=str(f['data'].get('id') or ''))
        if not res.get('ok'):
            failed.append({'chapter': key, 'why': res.get('why')})
            continue
        added.append({'chapter': key, 'track': track, 'name': (res.get('chapter') or {}).get('name'),
                      'version': (res.get('chapter') or {}).get('current'),
                      'doc_id': str(f['data'].get('id') or ''),
                      'doc_version': f['data'].get('version'),
                      'characters': len(body),
                      'open_questions': len(questions), 'md': md_name})
    st = strategy.state(kit)
    return {'ok': True, 'added': added, 'skipped': skipped, 'failed': failed,
            'count': len(added), 'tracks': st.get('tracks') or [],
            'open_questions': st.get('open_questions') or 0,
            'why': ('%d chapter%s imported, %d already in the store, %d could not be read.'
                    % (len(added), '' if len(added) == 1 else 's', len(skipped), len(failed)))}


def load_kit(path):
    """Load a brand kit from its folder. This is what the gate has been asking for with no way to give it."""
    got = brand_kit.load(path)
    if not got.get('ok'):
        return {'ok': False, 'why': got.get('why') or 'That folder is not a brand kit.'}
    import rooklib
    rooklib.save_config({'brand_kit': got['folder']})
    return {'ok': True, 'folder': got['folder'], 'name': got['name'],
            'summary': brand_kit.summary(got), 'missing': got.get('missing') or []}
