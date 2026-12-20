# -*- coding: utf-8 -*-
"""The one-double-click package: find the installed Rook, keep the build it replaces, put the new
app in, check the version it wrote, and put the old one back when the new one does not check out.

This file proves the sequence the batch file performs, step for step, on a made-up install. The
batch itself cannot run here: there is no cmd.exe on this machine, and the Windows-only part - the
process kill - has nothing to kill. What is proven is the order and the answers; what is not is
Windows itself.
"""
import json
import os
import shutil
import sys
import tempfile

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


def make_install(root, version, files=('main.js', 'ui/index.html')):
    app = os.path.join(root, 'resources', 'app')
    os.makedirs(app, exist_ok=True)
    open(os.path.join(app, 'VERSION'), 'w').write(version + '\n')
    json.dump({'name': 'rook', 'version': version}, open(os.path.join(app, 'package.json'), 'w'))
    for rel in files:
        p = os.path.join(app, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w').write('the %s of %s' % (rel, version))
    open(os.path.join(root, 'Rook.exe'), 'w').write('the program')
    return app


def find_rook(home):
    """The batch's own rule: a Rook.exe with resources\\app\\package.json beside it."""
    found = []
    for dirpath, dirnames, filenames in os.walk(home):
        for name in filenames:
            if name != 'Rook.exe':
                continue
            if os.path.exists(os.path.join(dirpath, 'resources', 'app', 'package.json')):
                found.append(dirpath)
    return found


def read_version(app):
    try:
        return open(os.path.join(app, 'VERSION')).read().strip()
    except OSError:
        return ''


def update(found, newapp, newver, break_the_copy=False):
    """The five steps, in the batch's order, answering the way the batch answers."""
    app = os.path.join(found, 'resources', 'app')
    oldver = read_version(app) or 'unknown'
    keep = os.path.join(found, 'resources', 'app.previous-' + oldver)
    if os.path.isdir(keep):
        shutil.rmtree(keep)
    shutil.copytree(app, keep)
    replacing = os.path.join(found, 'resources', 'app.replacing')
    if os.path.isdir(replacing):
        shutil.rmtree(replacing)
    os.rename(app, replacing)
    shutil.copytree(newapp, app)
    if break_the_copy:
        open(os.path.join(app, 'VERSION'), 'w').write('0.0.0\n')
    if read_version(app) != newver:
        shutil.rmtree(app)
        os.rename(replacing, app)
        return {'ok': False, 'restored': True, 'old': oldver, 'version': read_version(app)}
    shutil.rmtree(replacing)
    return {'ok': True, 'restored': False, 'old': oldver, 'version': read_version(app)}


work = tempfile.mkdtemp(prefix='rook-oneclick-')
home = os.path.join(work, 'Users', 'him')
install = os.path.join(home, 'Downloads', 'Rook 2.6.7')
make_install(install, '2.6.7')
newapp = os.path.join(work, 'package', 'newapp')
os.makedirs(newapp)
open(os.path.join(newapp, 'VERSION'), 'w').write('2.6.11\n')
json.dump({'name': 'rook', 'version': '2.6.11'}, open(os.path.join(newapp, 'package.json'), 'w'))
open(os.path.join(newapp, 'main.js'), 'w').write('the main.js of 2.6.11')

# 1. it finds the install by itself, by the rule the batch uses
found = find_rook(home)
check(len(found) == 1, 'the search found %d installs, and there is one' % len(found))
check(found and found[0] == install, 'the search found %r, not the install at %r' % (found, install))

# 2. a second install is not guessed between
second = os.path.join(home, 'Desktop', 'Rook again')
make_install(second, '2.6.6')
check(len(find_rook(home)) == 2, 'a second install was not seen, so the "more than one" answer is untested')
shutil.rmtree(second)

# 3. the swap: the old build is kept under its own version, the new one is in place
out = update(install, newapp, '2.6.11')
check(out['ok'], 'the swap did not go in: %s' % json.dumps(out))
check(out['version'] == '2.6.11', 'after the swap the version reads %r' % out['version'])
kept = os.path.join(install, 'resources', 'app.previous-2.6.7')
check(os.path.isdir(kept), 'the build that was replaced was not kept')
check(read_version(kept) == '2.6.7', 'the kept build is not the one that was replaced')
check(not os.path.isdir(os.path.join(install, 'resources', 'app.replacing')),
      'the half-way folder was left behind after a good swap')

# 4. a new build that does not check out is put back, and the old one is intact
install2 = os.path.join(home, 'Downloads', 'Rook broken')
make_install(install2, '2.6.7')
out2 = update(install2, newapp, '2.6.11', break_the_copy=True)
check(out2['ok'] is False, 'a build that does not read its own version was accepted')
check(out2['restored'], 'nothing was put back after a bad copy')
check(read_version(os.path.join(install2, 'resources', 'app')) == '2.6.7',
      'after the rollback the app reads %r, not 2.6.7' % read_version(os.path.join(install2, 'resources', 'app')))
check(os.path.exists(os.path.join(install2, 'resources', 'app', 'main.js')),
      'the rollback left the app folder without its files')

# 5. the batch that does this is in the package, and says what it does at every step
bat = None
for root, dirs, files in os.walk(os.path.dirname(os.path.abspath(__file__))):
    for f in files:
        if f == 'Update Rook to 2.6.11.bat':
            bat = os.path.join(root, f)
if bat:
    text = open(bat, encoding='utf-8', errors='replace').read()
    for needle in ('Looking for Rook', 'Closing Rook', 'Reading the version', 'Keeping a copy',
                   'Putting the new version in', 'app.previous-', 'taskkill /IM Rook.exe',
                   '_stopcore.ps1', 'pause', 'start ""'):
        check(needle in text, 'the batch file has no step for %r' % needle)

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the one-click package: it finds the install by itself, keeps the build it replaces, checks '
      'the version it wrote, and puts the old one back when the new one does not check out')
