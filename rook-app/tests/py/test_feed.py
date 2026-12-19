# -*- coding: utf-8 -*-
"""Rook knows its own update source, never installs a prerelease, and refuses a file whose
digest does not match the one the feed published."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
script = r'''
const u = require(process.argv[2] + '/updater.js');
const fs = require('fs'), os = require('os'), path = require('path');
const out = {};
const list = [
  { tag_name: 'v2.1.0', draft: false, prerelease: true,
    assets: [{ name: 'Rook-App-2.1.0.zip', browser_download_url: 'x', size: 1, digest: 'sha256:aa' }] },
  { tag_name: 'v2.0.5', draft: true,
    assets: [{ name: 'Rook-App-2.0.5.zip', browser_download_url: 'x', size: 1, digest: 'sha256:bb' }] },
  { tag_name: 'v2.0.9', draft: false, prerelease: false,
    assets: [{ name: 'Rook-App-2.0.9.zip', browser_download_url: 'x', size: 1, digest: 'sha256:cc' }] },
  { tag_name: 'v2.0.3', draft: false, prerelease: false,
    assets: [{ name: 'Rook-App-2.0.3.zip', browser_download_url: 'x', size: 1, digest: 'sha256:dd' }] },
  { tag_name: 'v1.0.0', draft: false, prerelease: false,
    assets: [{ name: 'Rook-App-1.0.0.zip', browser_download_url: 'x', size: 1, digest: 'sha256:ee' }] }
];
out.picked = u.pickRelease(list, '2.0.0');
out.fromNewer = u.pickRelease(list, '2.0.9');
out.defaultRepo = u.DEFAULT_REPO;
const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'feed-')), 'a.zip');
fs.writeFileSync(f, 'hello');
const real = require('crypto').createHash('sha256').update('hello').digest('hex');
out.goodDigest = u.verifyDigest(f, 'sha256:' + real);
out.badDigest = u.verifyDigest(f, 'sha256:' + 'f'.repeat(64));
out.noDigest = u.verifyDigest(f, '');
console.log(JSON.stringify(out));
'''
data = tempfile.mkdtemp(prefix='rook-feed-')
f = os.path.join(data, 'run.js')
open(f, 'w').write(script)
r = subprocess.run(['node', f, ROOT], capture_output=True, text=True)
if r.returncode != 0:
    print(r.stdout + r.stderr)
    sys.exit(1)
out = json.loads(r.stdout)

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

check(out['defaultRepo'] == 'MohamedHasan211/rook-windows-check',
      'the default feed is not his release feed: %r' % (out['defaultRepo'],))
check(out['picked'] and out['picked']['version'] == '2.0.9',
      'the newest non-prerelease was not picked: %r' % (out['picked'],))
check(out['picked'] and out['picked']['digest'] == 'sha256:cc',
      'the digest the feed published was not carried with the pick: %r' % (out['picked'],))
check(out['fromNewer'] is None, 'a release older than the running version was offered: %r' % (out['fromNewer'],))
check(out['goodDigest']['ok'] is True, 'a matching digest was refused: %r' % (out['goodDigest'],))
check(out['badDigest']['ok'] is False and out['badDigest']['code'] == 'DIGEST',
      'a mismatched digest was accepted: %r' % (out['badDigest'],))
check(out['badDigest']['want'] in out['badDigest']['error'] and out['badDigest']['got'] in out['badDigest']['error'],
      'the refusal does not name both digests: %r' % (out['badDigest'],))
check(out['noDigest']['ok'] is False and out['noDigest']['code'] == 'NO_DIGEST',
      'a release with no digest was accepted: %r' % (out['noDigest'],))
if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the feed is his own, a prerelease is never picked, and a bad digest is refused and named')
