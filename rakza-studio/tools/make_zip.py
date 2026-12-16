# -*- coding: utf-8 -*-
"""Builds the update zip, and writes the manifest that lets the app check it is one build.

    python3 tools/make_zip.py /path/to/rook-X.Y.Z.zip
"""
import hashlib
import json
import os
import sys
import time
import zipfile

PARTS = ('rook.py', 'VERSION', 'ui', 'seed', 'tools', 'brand-src', 'platforms', 'burhan-engine',
         'README.md', 'NOTES.md', 'JOB.md', 'Rook.bat', 'start.sh', '.gitignore')
SKIP_DIRS = ('__pycache__', '.git', 'tests')
SKIP_NAMES = ('MANIFEST.json',)


def shipped_files(root):
    for part in PARTS:
        p = os.path.join(root, part)
        if os.path.isdir(p):
            for dp, dn, fn in os.walk(p):
                dn[:] = sorted(d for d in dn if d not in SKIP_DIRS)
                for f in sorted(fn):
                    if f in SKIP_NAMES:
                        continue
                    full = os.path.join(dp, f)
                    yield os.path.relpath(full, root).replace(os.sep, '/'), full
        elif os.path.isfile(p):
            yield part, p


def main(out):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, 'VERSION'), encoding='utf-8') as f:
        version = (f.read().splitlines() or [''])[0].strip()
    files = {}
    for rel, full in shipped_files(root):
        with open(full, 'rb') as fh:
            files[rel] = hashlib.sha256(fh.read()).hexdigest()
    manifest = {'version': version, 'built': time.strftime('%Y-%m-%dT%H:%M:%S'), 'files': files}
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for rel, full in shipped_files(root):
            z.write(full, rel)
        z.writestr('MANIFEST.json', json.dumps(manifest, ensure_ascii=False, indent=1))
    print('%s: %d files, version %s' % (out, len(files), version))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    main(sys.argv[1])
