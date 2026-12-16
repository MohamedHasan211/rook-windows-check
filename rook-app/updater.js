'use strict';
/* Rook's updater, on Rakza's mechanism: the new build arrives as one zip, is
   unpacked, checked, and swapped in by a small helper that waits for the window to
   close, moves the old app folder aside, puts the new one in, and starts it again.
   If any step fails the old folder goes back and the app says so on its next start.

   Where an update comes from is a setting, not an assumption: a folder he chooses
   (a synced folder, a USB stick) or a GitHub release feed if one is ever configured.
   With no source set, the app says exactly that and offers nothing. */
const fs = require('fs');
const path = require('path');
const os = require('os');
const https = require('https');
const http = require('http');
const { spawn } = require('child_process');

const ASSET_RE = /^Rook-App-(\d+\.\d+\.\d+)\.zip$/;
const EXE_NAME = 'Rook.exe';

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
async function check(opts) {
  opts = opts || {};
  const current = opts.current || '0.0.0';
  const folder = opts.folder || '';
  const repo = opts.repo || '';
  if (!folder && !repo) {
    return { ok: false, code: 'NO_SOURCE', current: current,
             error: 'No update source is set. Point Rook at a folder that holds the update zip, or set a release feed.' };
  }
  if (folder) {
    let names;
    try { names = fs.readdirSync(folder); } catch (e) {
      return { ok: false, code: 'FOLDER', current: current, error: 'The update folder cannot be read: ' + folder };
    }
    let best = null;
    names.forEach(function (n) {
      const m = ASSET_RE.exec(n);
      if (!m) return;
      if (cmpVer(m[1], current) <= 0) return;
      if (!best || cmpVer(m[1], best.version) > 0) {
        const full = path.join(folder, n);
        best = { version: m[1], name: n, size: fs.statSync(full).size, file: full };
      }
    });
    return { ok: true, current: current, update: best, source: 'folder' };
  }
  const api = (opts.api || 'https://api.github.com') + '/repos/' + repo + '/releases?per_page=20';
  let res;
  try { res = await request(api, { token: opts.token }); } catch (e) {
    return { ok: false, code: 'NETWORK', current: current, error: 'The release feed could not be reached: ' + (e.message || 'network error') };
  }
  if (res.status !== 200) return { ok: false, code: 'HTTP', status: res.status, current: current, error: 'The release feed answered ' + res.status };
  let list;
  try { list = JSON.parse(res.body); } catch (e) { return { ok: false, code: 'PARSE', current: current, error: 'The release feed did not answer with JSON' }; }
  if (!Array.isArray(list)) return { ok: false, code: 'PARSE', current: current, error: 'The release feed is not a list' };
  let best = null;
  list.forEach(function (rel) {
    if (!rel || rel.draft) return;
    const v = String(rel.tag_name || '').replace(/^v/i, '');
    if (!/^\d+\.\d+\.\d+$/.test(v) || cmpVer(v, current) <= 0) return;
    const asset = (rel.assets || []).filter(function (a) { return ASSET_RE.test(String(a.name || '')); })[0];
    if (!asset) return;
    if (!best || cmpVer(v, best.version) > 0) best = { version: v, name: asset.name, size: asset.size || 0, url: asset.browser_download_url };
  });
  return { ok: true, current: current, update: best, source: 'feed' };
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
  return { ok: true, file: file, bytes: r.bytes, dir: dir };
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

function readStatus(resourcesDir) {
  try {
    const f = statusFile(resourcesDir);
    if (!fs.existsSync(f)) return null;
    const txt = fs.readFileSync(f, 'utf8').trim();
    fs.unlinkSync(f);
    return txt || null;
  } catch (e) { return null; }
}

function helperScript() {
  return [
    '@echo off',
    'setlocal',
    'set RES=%~1',
    'set EXE=%~2',
    'set STATUS=%RES%\\..\\rook-update-status.txt',
    'set LOG=%~dp0update.log',
    'echo start %DATE% %TIME% >> "%LOG%"',
    ':wait',
    'tasklist /FI "IMAGENAME eq ' + EXE_NAME + '" 2>nul | find /I "' + EXE_NAME + '" >nul',
    'if not errorlevel 1 (',
    '  timeout /t 1 /nobreak >nul',
    '  goto wait',
    ')',
    'echo app exited >> "%LOG%"',
    'cd /d "%RES%"',
    'if errorlevel 1 goto fail',
    'if exist app_prev rmdir /s /q app_prev',
    'move app app_prev >> "%LOG%" 2>&1',
    'if errorlevel 1 goto fail',
    'move "%~dp0app" app >> "%LOG%" 2>&1',
    'if errorlevel 1 goto rollback',
    'echo ok > "%STATUS%"',
    'start "" "%EXE%"',
    'exit /b 0',
    ':rollback',
    'echo rollback > "%STATUS%"',
    'if exist app rmdir /s /q app',
    'move app_prev app >> "%LOG%" 2>&1',
    'start "" "%EXE%"',
    'exit /b 2',
    ':fail',
    'echo fail > "%STATUS%"',
    'start "" "%EXE%"',
    'exit /b 1',
    ''
  ].join('\r\n');
}

async function apply(opts) {
  const resourcesDir = opts.resourcesDir;
  const exePath = opts.exePath;
  const newAppDir = opts.newAppDir;
  if (!resourcesDir || path.basename(resourcesDir) !== 'resources') {
    return { ok: false, error: 'This copy of Rook is not running from an installed folder, so the swap is not available.' };
  }
  if (!fs.existsSync(path.join(resourcesDir, 'app', 'package.json'))) {
    return { ok: false, error: 'There is no app folder inside resources to replace.' };
  }
  const helperDir = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-swap-'));
  try {
    fs.cpSync(newAppDir, path.join(helperDir, 'app'), { recursive: true });
  } catch (e) {
    return { ok: false, error: 'Copying the new files failed: ' + e.message };
  }
  const bat = path.join(helperDir, 'update.bat');
  fs.writeFileSync(bat, helperScript(), 'utf8');
  /* The helper either starts or it does not, and that answer arrives a moment later: wait for
     it, so a blocked helper is a failure here rather than a promise to the person using it. */
  const started = await new Promise(function (resolve) {
    let child;
    try {
      child = spawn('cmd.exe', ['/c', bat, resourcesDir, exePath], { detached: true, stdio: 'ignore', windowsHide: true, cwd: helperDir });
    } catch (e) {
      return resolve({ ok: false, error: 'Starting the swap helper failed: ' + e.message });
    }
    let settled = false;
    child.on('error', function (e) {
      if (settled) return;
      settled = true;
      resolve({ ok: false, error: 'Starting the swap helper failed: ' + (e && e.message || e) });
    });
    child.on('spawn', function () {
      if (settled) return;
      settled = true;
      try { child.unref(); } catch (e) {}
      resolve({ ok: true, helperDir: helperDir });
    });
    setTimeout(function () {
      if (settled) return;
      settled = true;
      resolve({ ok: false, error: 'The swap helper did not start within ten seconds.' });
    }, 10000);
  });
  return started;
}

module.exports = {
  cmpVer: cmpVer, check: check, download: download, extract: extract,
  findAppDir: findAppDir, verifyTree: verifyTree, apply: apply,
  readStatus: readStatus, statusFile: statusFile, helperScript: helperScript,
  ASSET_RE: ASSET_RE, EXE_NAME: EXE_NAME
};
