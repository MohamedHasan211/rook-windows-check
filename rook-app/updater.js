'use strict';
/* Rook's updater, on Rakza's mechanism: the new build arrives as one zip, is
   unpacked, checked, and swapped in by a small helper that waits for the window to
   close, moves the old app folder aside, puts the new one in, and starts it again.
   If any step fails the old folder goes back and the app says so on its next start.

   Rook knows its own source: his release feed on GitHub, read through the releases API. A folder
   is a fallback for a machine that cannot reach the feed, never an override of it. A release marked
   prerelease is never installed, and a file whose sha256 does not match the one the feed published
   is refused. */
const fs = require('fs');
const path = require('path');
const os = require('os');
const crypto = require('crypto');
const https = require('https');
const http = require('http');
const { spawn } = require('child_process');

const ASSET_RE = /^Rook-App-(\d+\.\d+\.\d+)\.zip$/;
const EXE_NAME = 'Rook.exe';

function newVersionGuess(appDir) {
  try { return String(JSON.parse(fs.readFileSync(path.join(appDir, 'package.json'), 'utf8')).version || ''); }
  catch (e) { return ''; }
}

function cmpVer(a, b) {
  const pa = String(a || '0').replace(/^v/i, '').split('.').map(function (x) { return parseInt(x, 10) || 0; });
  const pb = String(b || '0').replace(/^v/i, '').split('.').map(function (x) { return parseInt(x, 10) || 0; });
  for (let i = 0; i < 3; i++) {
    const x = pa[i] || 0, y = pb[i] || 0;
    if (x !== y) return x > y ? 1 : -1;
  }
  return 0;
}

function request(url, opts, redirects) {
  opts = opts || {};
  redirects = redirects === undefined ? 5 : redirects;
  return new Promise(function (resolve, reject) {
    const u = new URL(url);
    const mod = u.protocol === 'http:' ? http : https;
    const headers = Object.assign({ 'User-Agent': 'Rook-Updater' }, opts.headers || {});
    if (opts.token) headers['Authorization'] = 'Bearer ' + opts.token;
    const req = mod.request({
      protocol: u.protocol, hostname: u.hostname, port: u.port || undefined,
      path: u.pathname + u.search, method: opts.method || 'GET', headers: headers, timeout: 30000
    }, function (res) {
      if (res.statusCode >= 300 && res.statusCode < 400 && res.headers.location && redirects > 0) {
        res.resume();
        return resolve(request(new URL(res.headers.location, url).toString(), opts, redirects - 1));
      }
      if (opts.toFile) {
        if (res.statusCode !== 200) { res.resume(); return reject(Object.assign(new Error('HTTP ' + res.statusCode), { status: res.statusCode })); }
        const tmp = opts.toFile + '.part';
        const out = fs.createWriteStream(tmp);
        let bytes = 0;
        res.on('data', function (c) { bytes += c.length; if (opts.onProgress) opts.onProgress(bytes, Number(res.headers['content-length'] || 0)); });
        res.pipe(out);
        out.on('finish', function () { out.close(function () { try { fs.renameSync(tmp, opts.toFile); } catch (e) { return reject(e); } resolve({ status: 200, bytes: bytes, file: opts.toFile }); }); });
        return;
      }
      let body = '';
      res.setEncoding('utf8');
      res.on('data', function (c) { body += c; });
      res.on('end', function () { resolve({ status: res.statusCode, body: body }); });
    });
    req.on('timeout', function () { req.destroy(new Error('the update server did not answer in time')); });
    req.on('error', reject);
    req.end();
  });
}

/* 1. what is offered */
/* Rook knows where its own updates come from: his release feed. The folder route is the fallback
   for a machine that cannot reach the feed.
   Both sources are read on every check, whatever folder is set, and both are reported as they
   stand. The fault this closes, 20 December: a folder set once in Advanced held his old zips, the
   card read only the folder, and it said "Nothing newer is offered." while the feed carried three
   versions he never saw. So: the feed is used whenever it has something newer, the folder is used
   only when the feed cannot be read or holds nothing newer, and the answer says what each one
   holds, so the screen can print it without opening Advanced. */
const DEFAULT_REPO = 'MohamedHasan211/rook-windows-check';

/* one release list, one answer: newest non-prerelease above the current version, with its digest */
function pickRelease(list, current) {
  let best = null;
  (Array.isArray(list) ? list : []).forEach(function (rel) {
    if (!rel || rel.draft || rel.prerelease) return;      // a prerelease is never installed
    const v = String(rel.tag_name || '').replace(/^v/i, '');
    if (!/^\d+\.\d+\.\d+$/.test(v) || cmpVer(v, current) <= 0) return;
    const asset = (rel.assets || []).filter(function (a) { return ASSET_RE.test(String(a.name || '')); })[0];
    if (!asset) return;
    if (!best || cmpVer(v, best.version) > 0) {
      best = { version: v, name: asset.name, size: asset.size || 0,
               url: asset.browser_download_url, digest: String(asset.digest || ''),
               tag: String(rel.tag_name || ''), published: rel.published_at || '' };
    }
  });
  return best;
}

/* the newest build the feed carries at all, whether or not it is newer than this copy: what the
   card names when it says what the feed holds */
function newestOnFeed(list) {
  let newest = '';
  (Array.isArray(list) ? list : []).forEach(function (rel) {
    if (!rel || rel.draft || rel.prerelease) return;
    const v = String(rel.tag_name || '').replace(/^v/i, '');
    if (!/^\d+\.\d+\.\d+$/.test(v)) return;
    if (!newest || cmpVer(v, newest) > 0) newest = v;
  });
  return newest;
}

async function readFeed(repo, api, token) {
  const readAt = new Date().toISOString();
  const url = (api || 'https://api.github.com') + '/repos/' + repo + '/releases?per_page=20';
  let res;
  try { res = await request(url, { token: token }); } catch (e) {
    return { ok: false, code: 'NETWORK', read_at: readAt,
             error: 'The release feed could not be reached: ' + (e.message || 'network error') };
  }
  if (res.status !== 200) {
    return { ok: false, code: 'HTTP', status: res.status, read_at: readAt,
             error: 'The release feed answered ' + res.status };
  }
  let list;
  try { list = JSON.parse(res.body); } catch (e) {
    return { ok: false, code: 'PARSE', read_at: readAt, error: 'The release feed did not answer with JSON' };
  }
  if (!Array.isArray(list)) {
    return { ok: false, code: 'PARSE', read_at: readAt, error: 'The release feed is not a list' };
  }
  return { ok: true, list: list, read_at: readAt };
}

/* what the folder holds, read as it stands: the newest zip in it, and the newest one above this
   copy. A folder that cannot be read says so rather than reading as an empty one. */
function readFolder(folder, current) {
  const out = { set: !!folder, path: String(folder || ''), readable: false, newest: '', update: null, error: '' };
  if (!folder) return out;
  let names;
  try { names = fs.readdirSync(folder); } catch (e) {
    out.error = 'The update folder cannot be read: ' + folder;
    return out;
  }
  out.readable = true;
  let best = null;
  names.forEach(function (n) {
    const m = ASSET_RE.exec(n);
    if (!m) return;
    const full = path.join(folder, n);
    let size = 0;
    try { size = fs.statSync(full).size; } catch (e) { return; }
    if (!out.newest || cmpVer(m[1], out.newest) > 0) out.newest = m[1];
    if (cmpVer(m[1], current) <= 0) return;
    if (!best || cmpVer(m[1], best.version) > 0) {
      best = { version: m[1], name: n, size: size, file: full };
    }
  });
  out.update = best;
  return out;
}

async function read(opts) {
  opts = opts || {};
  const current = opts.current || '0.0.0';
  const folder = String(opts.folder || '');
  const repo = opts.repo || DEFAULT_REPO;
  const feedTry = await readFeed(repo, opts.api, opts.token);
  const feed = { repo: repo, name: 'github.com/' + repo, reachable: !!feedTry.ok,
                 read_at: feedTry.read_at || new Date().toISOString(),
                 code: feedTry.code || '', status: feedTry.status || 0,
                 error: feedTry.error || '', newest: '', update: null };
  if (feedTry.ok) {
    feed.newest = newestOnFeed(feedTry.list);
    feed.update = pickRelease(feedTry.list, current);
  }
  const fol = readFolder(folder, current);
  /* the one shape every answer carries: what each source holds, and which one was used */
  const facts = { current: current, feed: feed.name, read_at: feed.read_at,
                  sources: { feed: { reachable: feed.reachable, newest: feed.newest,
                                     error: feed.error, code: feed.code, status: feed.status },
                             folder: { set: fol.set, path: fol.path, readable: fol.readable,
                                       newest: fol.newest, error: fol.error } } };
  /* the feed is the source: it is used whenever it has something newer, whatever folder is set */
  if (feed.update) {
    return Object.assign({ ok: true, update: feed.update, source: 'feed' }, facts);
  }
  /* the folder is the fallback: the feed could not be read, or it holds nothing newer than this copy */
  if (fol.update) {
    return Object.assign({ ok: true, update: fol.update, source: 'folder',
                           fell_back: !feed.reachable }, facts);
  }
  /* nothing newer in anything the app could read */
  if (!feed.reachable && !fol.readable) {
    const fail = Object.assign({ ok: false, code: feed.code, status: feed.status,
                                 error: feed.error }, facts);
    if (fol.set) fail.error = feed.error + ' The folder you set could not be read either: ' + fol.path;
    return fail;
  }
  return Object.assign({ ok: true, update: null, source: feed.reachable ? 'feed' : 'folder' }, facts);
}

/* the digest the feed published, against the bytes that arrived */
function verifyDigest(file, digest) {
  const want = String(digest || '').replace(/^sha256:/i, '').toLowerCase();
  if (!want) {
    return { ok: false, code: 'NO_DIGEST',
             error: 'The release carries no sha256 for its file, so Rook will not replace itself with it.' };
  }
  const got = crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
  if (got !== want) {
    return { ok: false, code: 'DIGEST', got: got, want: want,
             error: 'The file that came down does not match the sha256 the feed published: the feed says ' +
                    want + ' and the file is ' + got + '. Nothing was replaced.' };
  }
  return { ok: true, sha256: got };
}

async function check(opts) {
  const res = await read(opts || {});
  if (!res.ok) res.advice = adviceFor(res);
  return res;
}

/* what to do about a check that did not answer: the line he reads next to the code, not the code
   on its own. Every failed check carries one. */
function adviceFor(res) {
  const code = String((res && res.code) || '');
  const status = (res && res.status) || 0;
  if (code === 'NETWORK') return 'Check that this machine is online, then try again.';
  if (code === 'HTTP') {
    if (status === 404) {
      /* there is no field in the app for the feed address, so telling him to check it is advice
         he cannot take: the address is built in, and what he can do is look at the repository
         himself or point Rook at a folder */
      return 'A 404 means there is no release list at ' + ((res && res.feed) || DEFAULT_REPO) +
        '. That address is built into this copy of Rook and there is no field for it here. Look at ' +
        'the repository yourself, or set the update folder to one that holds the zip, then try again.';
    }
    if (status === 403) {
      return 'The feed refused the read (403). That is either a rate limit or a repository that is ' +
        'private or renamed, and GitHub answers the same way for both: its unauthenticated limit ' +
        'is 60 reads an hour. Look at the repository in a browser; if it is private, set the update ' +
        'folder to one that holds the zip, then try again.';
    }
    if (status === 429) {
      return 'The feed rate-limits reads and the hour\u2019s limit is used up: it allows 60 reads an ' +
        'hour, so wait and try again, or set the update folder.';
    }
    if (status >= 500) {
      return 'The feed is answering with an error of its own, so nothing is wrong with this copy: try again in a few minutes.';
    }
    return 'Try again; if it keeps answering ' + status + ', set the update folder to one that holds the zip.';
  }
  if (code === 'PARSE') return 'The feed answered with something that is not a release list: try again, and if it does it twice, set the update folder.';
  if (code === 'FOLDER') return 'Choose the folder again: it cannot be read.';
  return 'Try again in a moment.';
}

/* 2. bring it down, or take it from the folder as it is */
async function download(info, opts) {
  opts = opts || {};
  if (!info) return { ok: false, error: 'There is no update to bring down.' };
  if (info.file && fs.existsSync(info.file)) {
    return { ok: true, file: info.file, bytes: fs.statSync(info.file).size, local: true };
  }
  if (!info.url) return { ok: false, error: 'The update has no file to download.' };
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-dl-'));
  const file = path.join(dir, 'Rook-App-' + info.version + '.zip');
  let r;
  try { r = await request(info.url, { token: opts.token, toFile: file, onProgress: opts.onProgress }); } catch (e) {
    return { ok: false, error: 'The download failed: ' + (e.message || 'network error') };
  }
  if (r.bytes < 1000000) return { ok: false, error: 'What came down is too small to be the app (' + r.bytes + ' bytes).' };
  const fd = fs.openSync(file, 'r');
  const head = Buffer.alloc(2);
  fs.readSync(fd, head, 0, 2, 0);
  fs.closeSync(fd);
  if (head[0] !== 0x50 || head[1] !== 0x4b) return { ok: false, error: 'What came down is not a zip file.' };
  const v = verifyDigest(file, info.digest);
  if (!v.ok) {
    try { fs.rmSync(file, { force: true }); } catch (e) {}
    return { ok: false, code: v.code, error: v.error };
  }
  return { ok: true, file: file, bytes: r.bytes, dir: dir, sha256: v.sha256 };
}

/* 3. unpack and prove it is a build of Rook */
function runCmd(cmd, args) {
  return new Promise(function (resolve) {
    const p = spawn(cmd, args, { windowsHide: true });
    let err = '';
    p.stderr.on('data', function (d) { err += d.toString(); });
    p.on('error', function (e) { resolve({ code: -1, error: e.message }); });
    p.on('close', function (code) { resolve({ code: code, error: err }); });
  });
}

async function extract(zipFile) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-upd-'));
  let r;
  if (process.platform === 'win32') {
    /* tar.exe ships with Windows 10 1803 and later and reads zip. Expand-Archive is not
       used: on PowerShell 7 it can throw and still exit 0 with an empty folder. */
    r = await runCmd('tar.exe', ['-xf', zipFile, '-C', dir]);
    if (r.code !== 0) {
      const q = function (p) { return String(p).replace(/'/g, "''"); };
      r = await runCmd('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command',
        "Add-Type -AssemblyName System.IO.Compression.FileSystem; " +
        "[System.IO.Compression.ZipFile]::ExtractToDirectory('" + q(zipFile) + "','" + q(dir) + "')"]);
    }
  } else {
    r = await runCmd('unzip', ['-q', '-o', zipFile, '-d', dir]);
  }
  if (r.code !== 0) return { ok: false, error: 'Unpacking failed: ' + (r.error || ('code ' + r.code)), dir: dir };
  let names = [];
  try { names = fs.readdirSync(dir); } catch (e) {
    return { ok: false, error: 'The unpacked folder cannot be read: ' + e.message, dir: dir };
  }
  if (!names.length) return { ok: false, error: 'The archive unpacked to an empty folder, so nothing was swapped.', dir: dir };
  return { ok: true, dir: dir, files: names.length };
}

function findAppDir(dir) {
  const a = path.join(dir, 'resources', 'app');
  if (fs.existsSync(path.join(a, 'package.json'))) return a;
  if (fs.existsSync(path.join(dir, 'app', 'package.json'))) return path.join(dir, 'app');
  if (fs.existsSync(path.join(dir, 'package.json'))) return dir;
  return null;
}

function verifyTree(appDir, expectVersion) {
  if (!appDir) return { ok: false, error: 'The zip has no app folder in it.' };
  const pkgFile = path.join(appDir, 'package.json');
  const checks = [
    ['ui/index.html', 500],
    ['ui/app.js', 5000],
    ['core/rook_core.py', 1000],
    ['core/rooklib.py', 1000],
    ['core/burhan-engine/burhan_engine.py', 1000],
    ['core/python/python.exe', 1000]
  ];
  for (const pair of checks) {
    const full = path.join(appDir, pair[0]);
    try {
      if (fs.statSync(full).size < pair[1]) return { ok: false, error: 'The zip is missing a sound ' + pair[0] + '.' };
    } catch (e) { return { ok: false, error: 'The zip is missing ' + pair[0] + '.' }; }
  }
  if (!fs.existsSync(pkgFile)) return { ok: false, error: 'The zip is missing package.json.' };
  let pkg;
  try { pkg = JSON.parse(fs.readFileSync(pkgFile, 'utf8')); } catch (e) { return { ok: false, error: 'package.json in the zip cannot be read.' }; }
  if (expectVersion && String(pkg.version) !== String(expectVersion)) {
    return { ok: false, error: 'The version inside the zip (' + pkg.version + ') is not the one expected (' + expectVersion + ').' };
  }
  return { ok: true, version: pkg.version };
}

/* 4. swap it in once the window is closed */
function statusFile(resourcesDir) { return path.join(path.dirname(resourcesDir), 'rook-update-status.txt'); }

/* Reading the outcome must not eat it. It used to: the file was deleted the moment anything read
   it, so the one place that showed what the update did destroyed the only record of it, and a
   restart that nobody watched left no answer at all. It is cleared by him dismissing it, or by the
   next update starting, and by nothing else. */
function readStatus(resourcesDir) {
  try {
    const f = statusFile(resourcesDir);
    if (!fs.existsSync(f)) return null;
    return fs.readFileSync(f, 'utf8').trim() || null;
  } catch (e) { return null; }
}

function clearStatus(resourcesDir) {
  try { fs.rmSync(statusFile(resourcesDir), { force: true }); return true; } catch (e) { return false; }
}

/* A swap that has started and not finished. A second Install pressed while this is there starts a
   second helper, and two helpers on one folder is how he ended up with two windows and no answer:
   the second one waits for an app that the first one has already replaced. */
function pendingFile(resourcesDir) {
  return path.join(path.dirname(resourcesDir), 'rook-update-pending.txt');
}

const PENDING_MS = 15 * 60 * 1000;

function swapPending(resourcesDir) {
  try {
    const st = fs.statSync(pendingFile(resourcesDir));
    return (Date.now() - st.mtimeMs) < PENDING_MS;
  } catch (e) { return false; }
}

/* The swap helper. Three things it must not do, each of them a fault he lived through on 17
   December: wait for ever, need a console to be seen, and finish without leaving a word he can read.

   - It waits on one process, not on the name. The app hands in its own pid, so a second copy of Rook
     opened while the helper waits is not something it waits for: every other Rook.exe is closed
     before the files are touched, and the word it leaves says so.
   - The wait has a ceiling, and the ceiling is not the end of the job. Two minutes is longer than an
     ordinary close takes; past it, the only thing still holding the old files is the app itself, so
     it is closed and the swap goes ahead. `stillopen` is kept for the case where even that fails.
   - It does not need a console: the pause is `ping`, not `timeout`, because `timeout` wants console
     input and fails when there is none.
   - Every way out writes one word and the version it put in, and clears the pending mark, so the
     next launch can tell him what happened without a button to find. */
/* The core is a separate program living inside the app folder (core\python\python.exe), and on
   Windows a running program's own file cannot be renamed. The swap renames resources\app, so a core
   that outlived the app makes every move fail: the app closes, the update does nothing, and the old
   build comes back. That is the fault of 19 December, and this is the script that closes it. */
function coreStopScript() {
  return [
    '# closes a Rook core that outlived the app.',
    'param([Parameter(Mandatory=$true)][string]$Res)',
    '$want = [System.IO.Path]::Combine($Res, "app", "core", "python")',
    '$killed = 0',
    'try {',
    '  Get-CimInstance Win32_Process -Filter "Name=\'python.exe\'" | ForEach-Object {',
    '    $p = $_.ExecutablePath',
    '    if ($p -and $p.StartsWith($want, [System.StringComparison]::OrdinalIgnoreCase)) {',
    '      Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue',
    '      $killed = $killed + 1',
    '    }',
    '  }',
    '} catch { Write-Output ("stopcore: " + $_.Exception.Message) }',
    'Write-Output ("stopcore: closed " + $killed + " core process(es) under " + $want)',
    'exit 0',
    ''
  ].join('\r\n');
}

/* What the swap is doing, written where the window can read it while it happens: a named step and
   the moment it started. Without this a slow update looks like a dead one. */
function progressFile(resourcesDir) { return path.join(path.dirname(resourcesDir), 'rook-update-progress.txt'); }

function writeProgress(resourcesDir, step, detail) {
  try {
    const line = String(step || '') + '|' + new Date().toISOString() + '|' + String(detail || '').replace(/[\r\n|]/g, ' ');
    fs.writeFileSync(progressFile(resourcesDir), line + '\n', 'utf8');
    return line;
  } catch (e) { return ''; }
}

function readProgress(resourcesDir) {
  try {
    const rows = fs.readFileSync(progressFile(resourcesDir), 'utf8').split('\n').filter(function (l) { return l.trim(); });
    if (!rows.length) return null;
    const parts = rows[rows.length - 1].split('|');
    const at = Date.parse(parts[1] || '');
    return { step: parts[0] || '', at: parts[1] || '', detail: parts[2] || '',
             seconds: isFinite(at) ? Math.max(0, Math.round((Date.now() - at) / 1000)) : null };
  } catch (e) { return null; }
}

function clearProgress(resourcesDir) {
  try { fs.rmSync(progressFile(resourcesDir), { force: true }); } catch (e) {}
}

/* The folder the build that was replaced actually sits in. The card names it, so the name has to be
   one that exists on this machine: a literal in the copy named a folder no update had ever made. */
function keptFolder(resourcesDir) {
  if (!resourcesDir || path.basename(resourcesDir) !== 'resources') return '';
  let names = [];
  try { names = fs.readdirSync(resourcesDir); } catch (e) { return ''; }
  let best = '', at = -1;
  names.forEach(function (n) {
    if (n.indexOf('app.previous') !== 0) return;
    let st = null;
    try { st = fs.statSync(path.join(resourcesDir, n)); } catch (e) { return; }
    if (!st.isDirectory()) return;
    if (st.mtimeMs > at) { at = st.mtimeMs; best = n; }
  });
  return best;
}

/* A swap that started and never finished. Found at the next start, so a half-replaced folder does
   not sit there for ever: if the app folder is gone and the kept one is there, the kept one goes
   back, and the answer says what was found. */
function startupRecovery(resourcesDir) {
  if (!resourcesDir || path.basename(resourcesDir) !== 'resources') return { found: false };
  const p = readProgress(resourcesDir);
  if (!p) return { found: false };
  const finished = ['done', 'fail', 'rollback', 'stillopen'].indexOf(p.step) >= 0;
  const app = path.join(resourcesDir, 'app');
  const prev = path.join(resourcesDir, 'app_prev');
  if (!fs.existsSync(app) && fs.existsSync(prev)) {
    try {
      fs.renameSync(prev, app);
      clearProgress(resourcesDir);
      return { found: true, step: p.step, restored: true,
               why: 'the app folder was missing and the kept one was put back' };
    } catch (e) {
      return { found: true, step: p.step, restored: false, why: 'the kept folder could not be put back: ' + e.message };
    }
  }
  if (finished) { clearProgress(resourcesDir); return { found: true, step: p.step, restored: false, why: '' }; }
  return { found: true, step: p.step, restored: false,
           why: 'a swap started at ' + p.at + ' and did not finish; the app folder is in place' };
}

function helperScript() {
  return [
    '@echo off',
    'setlocal',
    'set RES=%~1',
    'set EXE=%~2',
    'set VER=%~3',
    'set APPPID=%~4',
    'set STATUS=%RES%\\..\\rook-update-status.txt',
    'set PEND=%RES%\\..\\rook-update-pending.txt',
    'set LOG=%~dp0update.log',
    'set PROG=%RES%\..\rook-update-progress.txt',
    'echo start %DATE% %TIME% >> "%LOG%"',
    /* the ceiling, in checks of about two seconds each. The test shortens it through the
       environment; nothing in the app sets that. */
    'set TRIES_MAX=120',
    'if not "%ROOK_SWAP_TRIES%"=="" set TRIES_MAX=%ROOK_SWAP_TRIES%',
    'set /a TRIES=0',
    'set CLOSED=',
    ':wait',
    'tasklist /FI "PID eq %APPPID%" 2>nul | find /I "%APPPID%" >nul',
    'if errorlevel 1 goto swap',
    'set /a TRIES+=1',
    'if %TRIES% GEQ %TRIES_MAX% goto forceclose',
    'ping -n 2 127.0.0.1 >nul',
    'goto wait',
    ':forceclose',
    'echo the app (pid %APPPID%) was still running after %TRIES_MAX% checks; closing it so the update can finish >> "%LOG%"',
    'taskkill /PID %APPPID% /F >> "%LOG%" 2>&1',
    'ping -n 3 127.0.0.1 >nul',
    'tasklist /FI "PID eq %APPPID%" 2>nul | find /I "%APPPID%" >nul',
    'if errorlevel 1 goto closed',
    'goto stillopen',
    ':stillopen',
    'echo Rook could not be closed, so nothing was changed. >> "%LOG%"',
    '>"%STATUS%" echo stillopen',
    'del "%PEND%" >nul 2>&1',
    'exit /b 3',
    ':closed',
    'set CLOSED=1',
    ':swap',
    'if "%APPPID%"=="" goto files',
    "for /f \"tokens=2 delims=,\" %%p in ('tasklist /FI \"IMAGENAME eq " + EXE_NAME + "\" /FO CSV /NH 2^>nul') do call :stopone %%~p",
    'if not defined CLOSED goto files',
    /* a closed copy has to let go of its files before they can be moved */
    'ping -n 3 127.0.0.1 >nul',
    ':files',
    'echo app exited >> "%LOG%"',
    '>"%PROG%" echo swap^|%DATE% %TIME%^|',
    /* the core first: a python.exe still running from inside the app folder is what made the move
       fail on 19 December, and the app now stops it itself - this is the belt to that brace */
    'if exist "%~dp0stopcore.ps1" powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%~dp0stopcore.ps1" "%RES%" >> "%LOG%" 2>&1',
    'ping -n 3 127.0.0.1 >nul',
    'cd /d "%RES%"',
    'if errorlevel 1 goto fail',
    'if exist app_prev rmdir /s /q app_prev',
    /* five tries, three seconds apart: Windows lets go of a closed program's files a moment after
       the process ends, and one try is what turned that moment into a failed update */
    'set /a TRY=0',
    ':moveold',
    'move app app_prev >> "%LOG%" 2>&1',
    'if not errorlevel 1 goto movenew',
    'set /a TRY+=1',
    'if %TRY% GEQ 5 goto fail',
    'echo the old app folder was still held open; trying again (%TRY%) >> "%LOG%"',
    'ping -n 3 127.0.0.1 >nul',
    'goto moveold',
    ':movenew',
    'set /a TRY=0',
    ':moveapp',
    'move "%~dp0app" app >> "%LOG%" 2>&1',
    'if not errorlevel 1 goto moved',
    'set /a TRY+=1',
    'if %TRY% GEQ 5 goto rollback',
    'echo the new app folder could not be put in place; trying again (%TRY%) >> "%LOG%"',
    'ping -n 3 127.0.0.1 >nul',
    'goto moveapp',
    ':moved',
    'if defined CLOSED goto okclosed',
    '>"%STATUS%" echo ok %VER%',
    '>"%PROG%" echo done^|%DATE% %TIME%^|%VER%',
    'goto done',
    ':okclosed',
    '>"%STATUS%" echo closed %VER%',
    '>"%PROG%" echo done^|%DATE% %TIME%^|%VER%',
    ':done',
    'del "%PEND%" >nul 2>&1',
    'if not "%ROOK_SWAP_NOLAUNCH%"=="1" start "" "%EXE%"',
    'exit /b 0',
    ':rollback',
    '>"%STATUS%" echo rollback %VER%',
    '>"%PROG%" echo rollback^|%DATE% %TIME%^|%VER%',
    'if exist app rmdir /s /q app',
    'move app_prev app >> "%LOG%" 2>&1',
    'del "%PEND%" >nul 2>&1',
    'if not "%ROOK_SWAP_NOLAUNCH%"=="1" start "" "%EXE%"',
    'exit /b 2',
    ':fail',
    '>"%STATUS%" echo fail',
    '>"%PROG%" echo fail^|%DATE% %TIME%^|',
    'del "%PEND%" >nul 2>&1',
    'if not "%ROOK_SWAP_NOLAUNCH%"=="1" start "" "%EXE%"',
    'exit /b 1',
    /* one Rook.exe that is not the app this helper is replacing: it was started while the swap was
       waiting, so it is closed and the log says which pid it was */
    ':stopone',
    'if "%~1"=="" goto :eof',
    'if "%~1"=="%APPPID%" goto :eof',
    'echo a second copy of Rook (pid %~1) was closed so the files could be replaced >> "%LOG%"',
    'set CLOSED=1',
    'taskkill /PID %~1 /F >> "%LOG%" 2>&1',
    'goto :eof',
    ''
  ].join('\r\n');
}

async function apply(opts) {
  const resourcesDir = opts.resourcesDir;
  const exePath = opts.exePath;
  const newAppDir = opts.newAppDir;
  /* the helper waits for this pid to end, not for the name Rook.exe: a second copy he opens while it
     waits is then not something it waits for */
  const appPid = opts.appPid || process.pid;
  if (!resourcesDir || path.basename(resourcesDir) !== 'resources') {
    return { ok: false, error: 'This copy of Rook is not running from an installed folder, so the swap is not available.' };
  }
  /* one swap at a time. Two presses started two helpers, and the second one waits for an app the
     first one has already replaced: two windows, no answer, and a rollback waiting to happen. */
  if (swapPending(resourcesDir)) {
    return { ok: false, code: 'PENDING',
             error: 'An update is already being put in place. Rook has to close for that to finish, ' +
                    'so nothing was started a second time.' };
  }
  if (!fs.existsSync(path.join(resourcesDir, 'app', 'package.json'))) {
    return { ok: false, error: 'There is no app folder inside resources to replace.' };
  }
  /* The build it replaced is kept, so a bad update can be put back by hand. It is named by its
     version and written on every update: a copy that is only written when none exists is the
     oldest build on the machine, not the one this update replaced. */
  let kept = '';
  try {
    let keptName = 'app.previous';
    try {
      const pkg = JSON.parse(fs.readFileSync(path.join(resourcesDir, 'app', 'package.json'), 'utf8'));
      const v = String((pkg && pkg.version) || '').trim();
      if (/^\d+\.\d+\.\d+$/.test(v)) keptName = 'app.previous-' + v;
    } catch (e) { keptName = 'app.previous'; }
    kept = path.join(resourcesDir, keptName);
    fs.rmSync(kept, { recursive: true, force: true });
    fs.cpSync(path.join(resourcesDir, 'app'), kept, { recursive: true });
    /* one previous build is kept: the one just replaced */
    fs.readdirSync(resourcesDir).forEach(function (n) {
      if (n.indexOf('app.previous') === 0 && path.join(resourcesDir, n) !== kept) {
        try { fs.rmSync(path.join(resourcesDir, n), { recursive: true, force: true }); } catch (e) {}
      }
    });
  } catch (e) {
    return { ok: false, error: 'The build being replaced could not be kept, so nothing was changed: ' + (e && e.message || e) };
  }
  const helperDir = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-swap-'));
  /* what the new files weigh, and whether the disk has room for them plus a working margin */
  let need = 0;
  try {
    const walk = function (d) {
      for (const n of fs.readdirSync(d)) {
        const p = path.join(d, n);
        const st = fs.statSync(p);
        if (st.isDirectory()) walk(p); else need += st.size;
      }
    };
    walk(newAppDir);
  } catch (e) { need = 0; }
  if (need) {
    try {
      const sf = fs.statfsSync ? fs.statfsSync(os.tmpdir()) : null;
      const free = sf ? Number(sf.bavail) * Number(sf.bsize) : null;
      if (free !== null && free < need + 64 * 1024 * 1024) {
        return { ok: false, code: 'DISK_SPACE',
                 error: 'There is not enough room on the disk: the update needs ' +
                        Math.ceil((need + 64 * 1024 * 1024) / 1048576) + ' MB free and ' +
                        Math.floor(free / 1048576) + ' MB is free.' };
      }
    } catch (e) {}
  }
  /* the step goes on the record before the copy, because the copy is the slow part and a screen
     with nothing to say reads as a dead update */
  writeProgress(resourcesDir, 'copy', 'the new files are being copied');
  try {
    fs.cpSync(newAppDir, path.join(helperDir, 'app'), { recursive: true });
  } catch (e) {
    clearProgress(resourcesDir);
    return { ok: false, error: 'Copying the new files failed: ' + e.message };
  }
  /* the copy is verified before anything of his is moved: a half-copied app is not an update */
  const staged = verifyTree(path.join(helperDir, 'app'), newVersionGuess(newAppDir));
  if (!staged.ok) {
    clearProgress(resourcesDir);
    return { ok: false, code: 'STAGED_VERIFY',
             error: 'The copied files do not hold together, so nothing was swapped: ' + staged.error };
  }
  const bat = path.join(helperDir, 'update.bat');
  fs.writeFileSync(bat, helperScript(), 'utf8');
  /* the script that closes a core that outlived the app, written where the helper can find it */
  try { fs.writeFileSync(path.join(helperDir, 'stopcore.ps1'), '\uFEFF' + coreStopScript(), 'utf8'); } catch (e) {}
  /* the version that goes in, so the word it leaves says which build he is on and not just "ok" */
  let newVersion = '';
  try {
    newVersion = String(JSON.parse(fs.readFileSync(path.join(newAppDir, 'package.json'), 'utf8')).version || '');
  } catch (e) { newVersion = ''; }
  try { fs.writeFileSync(pendingFile(resourcesDir), String(Date.now()) + ' ' + newVersion, 'utf8'); } catch (e) {}
  /* The helper either starts or it does not, and that answer arrives a moment later: wait for
     it, so a blocked helper is a failure here rather than a promise to the person using it. */
  const started = await new Promise(function (resolve) {
    let child;
    let timer = null;
    let settled = false;
    /* one way out of this promise, so the ten-second guard is cleared the moment the answer is
       known: a timer left running holds the process open for ten seconds after a failure, which is
       what made the swap-helper test take ten seconds when the answer had arrived in four */
    function done(result) {
      if (settled) return;
      settled = true;
      if (timer) clearTimeout(timer);
      resolve(result);
    }
    try {
      /* No detached: on Windows that gives the helper a console of its own, and windowsHide does not
         reliably hide it, which is the empty cmd window he was left staring at. Without it the helper
         still outlives this process, because Windows does not end a child when its parent ends, and
         windowsHide gives it no window at all. */
      child = spawn('cmd.exe', ['/c', bat, resourcesDir, exePath, newVersion, String(appPid)],
                    { stdio: 'ignore', windowsHide: true, cwd: helperDir });
    } catch (e) {
      try { fs.rmSync(pendingFile(resourcesDir), { force: true }); } catch (e2) {}
      writeProgress(resourcesDir, 'fail', 'the swap helper could not be started');
      return done({ ok: false, error: 'Starting the swap helper failed: ' + e.message });
    }
    child.on('error', function (e) {
      try { fs.rmSync(pendingFile(resourcesDir), { force: true }); } catch (e2) {}
      done({ ok: false, error: 'Starting the swap helper failed: ' + (e && e.message || e) });
    });
    child.on('spawn', function () {
      try { child.unref(); } catch (e) {}
      done({ ok: true, helperDir: helperDir });
    });
    timer = setTimeout(function () {
      try { fs.rmSync(pendingFile(resourcesDir), { force: true }); } catch (e) {}
      done({ ok: false, error: 'The swap helper did not start within ten seconds.' });
    }, 10000);
  });
  writeProgress(resourcesDir, 'wait', 'waiting for Rook to close');
  started.kept = kept;
  return started;
}

module.exports = {
  cmpVer: cmpVer, check: check, download: download, extract: extract,
  pickRelease: pickRelease, verifyDigest: verifyDigest, DEFAULT_REPO: DEFAULT_REPO,
  findAppDir: findAppDir, verifyTree: verifyTree, apply: apply,
  readStatus: readStatus, clearStatus: clearStatus, statusFile: statusFile, pendingFile: pendingFile,
  swapPending: swapPending, helperScript: helperScript, adviceFor: adviceFor,
  coreStopScript: coreStopScript, progressFile: progressFile, writeProgress: writeProgress,
  readProgress: readProgress, clearProgress: clearProgress, startupRecovery: startupRecovery,
  keptFolder: keptFolder, readFolder: readFolder, newestOnFeed: newestOnFeed,
  ASSET_RE: ASSET_RE, EXE_NAME: EXE_NAME
};
