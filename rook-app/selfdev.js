'use strict';
/* Rook develops Rook: the gate, and the way back.

   His words, 19 Dec 18:26: "the Marsad develops the tool automatically, without permission". The
   condition that came with it is in this file and is not optional: a change may only go in if it
   passes the same suite that guards a release, and a change that fails is put back to the build it
   replaced, on its own, without him doing anything. Without that, the first bad change kills the
   tool he works in.

   What it may change - its own code, the part that decides and speaks:
     core/**            the logic
     seed/**            the tables and the kit
     platforms/**       the platform pages' rules
     worker.js          what it does with the window closed
     monitor.js         the tick
     ui/app.js, ui/app.css   the screens
   What it may not change, ever, in this build:
     main.js, preload.js, bridge.js   the way it starts and the way the screens reach it
     updater.js                       the update path itself
     vault.js, signin.js              the credentials and the signing in
     selfdev.js                       this gate
     VERSION, package.json, MANIFEST.json   the number a build is named with
     build/**, tests/**               the build and the suite that judges it
   The reason is one line: a change that can edit the thing that judges it, or the thing that
   updates it, is not a change that can be trusted to pass.

   Nothing here publishes. There is no call to the feed in this file, and a proposal that changes
   the files the feed is reached with is refused above.

   Three modes, kept in the app's settings as selfdev_mode:
     off      nothing is proposed and nothing is applied
     propose  a proposal is written down with the gate's verdict, and nothing changes   <- default
     apply    a proposal that passes the gate is put in, with the build it replaced kept beside it
*/
const fs = require('fs');
const path = require('path');
const os = require('os');
const vm = require('vm');
const { spawnSync, spawn } = require('child_process');

const DEFAULT_MODE = 'propose';
const MAX_FILES = 8;
const MAX_BYTES = 400 * 1024;

const ALLOWED = [/^core\//, /^seed\//, /^platforms\//, /^worker\.js$/, /^monitor\.js$/,
                 /^ui\/app\.js$/, /^ui\/app\.css$/];
const DENIED = ['main.js', 'preload.js', 'connect.js', 'bridge.js', 'updater.js', 'vault.js', 'signin.js',
                'selfdev.js', 'VERSION', 'package.json', 'MANIFEST.json'];

function nowIso() { return new Date().toISOString(); }

function queueFile(dataDir) { return path.join(dataDir, 'selfdev-queue.jsonl'); }
function recordFile(dataDir) { return path.join(dataDir, 'selfdev.jsonl'); }
function markerFile(resourcesDir) { return path.join(resourcesDir, 'rook-selfdev-pending.txt'); }

function readJson(file, fallback) {
  try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch (e) { return fallback; }
}

function appendLine(file, row) {
  try {
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.appendFileSync(file, JSON.stringify(row) + '\n', 'utf8');
  } catch (e) {}
}

function readLines(file, limit) {
  const out = [];
  try {
    fs.readFileSync(file, 'utf8').split('\n').forEach(function (l) {
      if (!l.trim()) return;
      try { out.push(JSON.parse(l)); } catch (e) {}
    });
  } catch (e) { return []; }
  return limit ? out.slice(-limit) : out;
}

/* ------------------------------------------------------------------ what a proposal is */

/* A proposal is one object:
     { id, why, at, files: [{ path, content }] }
   `why` is the line a person reads: what changes and what it is for. A proposal with no `why` is
   refused, the same way a judgement with no source is. */
function validate(proposal) {
  const p = proposal || {};
  const why = String(p.why || '').trim();
  if (!why) return { ok: false, why: 'A change needs a reason in one line: what it changes and why.' };
  const files = Array.isArray(p.files) ? p.files : [];
  if (!files.length) return { ok: false, why: 'A change with no files in it is not a change.' };
  if (files.length > MAX_FILES) return { ok: false, why: 'A change may touch at most ' + MAX_FILES + ' files.' };
  let bytes = 0;
  const seen = {};
  for (const f of files) {
    const rel = String((f && f.path) || '').replace(/\\/g, '/').replace(/^\.\//, '');
    if (!rel || rel.indexOf('..') >= 0 || path.isAbsolute(rel)) {
      return { ok: false, why: 'A change names files inside Rook, not ' + JSON.stringify(rel) + '.' };
    }
    if (DENIED.indexOf(rel) >= 0) {
      return { ok: false, why: rel + ' is not Rook\'s to change: it is the part that starts, updates, signs in or is judged by the suite.' };
    }
    if (!ALLOWED.some(function (re) { return re.test(rel); })) {
      return { ok: false, why: rel + ' is outside the files a change may touch.' };
    }
    if (seen[rel]) return { ok: false, why: rel + ' is named twice in one change.' };
    seen[rel] = true;
    const content = f && f.content;
    if (typeof content !== 'string') return { ok: false, why: rel + ' has no new text.' };
    bytes += Buffer.byteLength(content, 'utf8');
  }
  if (bytes > MAX_BYTES) return { ok: false, why: 'A change may carry at most ' + Math.round(MAX_BYTES / 1024) + ' KB of text.' };
  return { ok: true, why: '', files: files.map(function (f) {
    return { path: String(f.path).replace(/\\/g, '/').replace(/^\.\//, ''), content: f.content };
  }) };
}

/* ------------------------------------------------------------------ the gate */

function pythonExe(appDir) {
  const bundled = path.join(appDir, 'core', 'python', process.platform === 'win32' ? 'python.exe' : 'python');
  if (fs.existsSync(bundled)) return bundled;
  for (const name of ['python3', 'python']) {
    const r = spawnSync(name, ['-c', 'print(1)'], { encoding: 'utf8' });
    if (r && r.status === 0) return name;
  }
  return '';
}

function listTestFiles(dir) {
  try {
    return fs.readdirSync(dir).filter(function (n) { return /^test_.*\.py$/.test(n); }).sort();
  } catch (e) { return []; }
}

/* the python suite: every file, one at a time, with the interpreter that travels in the app */
function runPythonSuite(appDir, log) {
  const exe = pythonExe(appDir);
  if (!exe) return { name: 'python suite', ran: false, ok: false, why: 'no python interpreter on this machine' };
  const dir = path.join(appDir, 'tests', 'py');
  const files = listTestFiles(dir);
  if (!files.length) return { name: 'python suite', ran: false, ok: false, why: 'the suite is not in this build' };
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-gate-py-'));
  const env = Object.assign({}, process.env, { ROOK_DATA: data });
  const failed = [];
  for (const f of files) {
    const r = spawnSync(exe, [path.join(dir, f)], { cwd: appDir, env: env, encoding: 'utf8', timeout: 180000 });
    if (!r || r.status !== 0) {
      failed.push(f + ': ' + String((r && (r.stdout || '') + (r.stderr || '')) || 'no output').trim().split('\n').slice(-2).join(' '));
      if (log) log('selfdev gate: ' + f + ' failed');
    }
  }
  try { fs.rmSync(data, { recursive: true, force: true }); } catch (e) {}
  return { name: 'python suite', ran: true, ok: failed.length === 0, files: files.length,
           failed: failed.slice(0, 3), why: failed.length ? failed[0] : '' };
}

/* the load gate: every .js in the candidate compiles, and every local require lands on a file.
   A build that leaves a module out still assembles, so this is the check that notices. */
function runLoadGate(appDir) {
  const bad = [];
  const missing = [];
  const walk = function (dir) {
    let names = [];
    try { names = fs.readdirSync(dir); } catch (e) { return; }
    for (const name of names) {
      if (name === 'node_modules' || name === 'build' || name === 'tests' || name === '.git' || name === 'python') continue;
      const p = path.join(dir, name);
      let st;
      try { st = fs.statSync(p); } catch (e) { continue; }
      if (st.isDirectory()) { walk(p); continue; }
      if (!name.endsWith('.js')) continue;
      const src = fs.readFileSync(p, 'utf8');
      try { new vm.Script(src, { filename: p }); } catch (e) { bad.push(path.relative(appDir, p) + ': ' + e.message); }
      const re = /require\('\.\/([A-Za-z0-9_\-\/]+)'\)/g;
      let m;
      while ((m = re.exec(src))) {
        const target = path.join(path.dirname(p), m[1]);
        const ok = fs.existsSync(target + '.js') || fs.existsSync(target) || fs.existsSync(path.join(target, 'index.js'));
        if (!ok) missing.push(path.relative(appDir, target));
      }
    }
  };
  walk(appDir);
  return { name: 'load gate', ran: true, ok: bad.length === 0 && missing.length === 0,
           why: bad.length ? bad[0] : (missing.length ? ('a require does not land on a file: ' + missing[0]) : ''),
           compiled: true };
}

/* the suite that guards a release: the same tests/run.js, driven with the app's own electron.
   It is heavy and it needs a screen, so it runs only where a machine has one; a change to a .js
   file requires it, and where it cannot run the change is refused rather than waved through. */
function runFullSuite(appDir, log, timeoutMs) {
  const electron = path.join(appDir, 'node_modules', 'electron', 'dist',
                              process.platform === 'win32' ? 'electron.exe' : 'electron');
  const runner = path.join(appDir, 'tests', 'run.js');
  if (!fs.existsSync(runner)) return { name: 'the release suite', ran: false, ok: false, why: 'the suite is not in this build' };
  if (!fs.existsSync(electron)) return { name: 'the release suite', ran: false, ok: false, why: 'no electron in this build, so the release suite cannot run here' };
  const node = spawnSync('node', ['-v'], { encoding: 'utf8' });
  if (!node || node.status !== 0) return { name: 'the release suite', ran: false, ok: false, why: 'no node on this machine' };
  const r = spawnSync('node', [runner], { cwd: appDir, encoding: 'utf8', timeout: timeoutMs || 900000,
    env: Object.assign({}, process.env, { ROOK_TEST_WINDOW: '1' }) });
  const out = String((r && r.stdout) || '');
  const failed = out.split('\n').filter(function (l) { return l.indexOf('FAIL ') === 0; });
  return { name: 'the release suite', ran: true, ok: !!(r && r.status === 0),
           why: failed.length ? failed[0] : (r && r.status === 0 ? '' : 'the suite exited ' + (r && r.status)),
           tests: (out.match(/PASS /g) || []).length };
}

function gate(appDir, opts) {
  opts = opts || {};
  const log = opts.log || function () {};
  const files = opts.files || [];
  const suites = [];
  suites.push(runPythonSuite(appDir, log));
  suites.push(runLoadGate(appDir));
  const touchesJs = files.some(function (f) { return /\.js$/.test(f.path); });
  if (touchesJs) suites.push(runFullSuite(appDir, log, opts.timeoutMs));
  const failed = suites.filter(function (s) { return !s.ok; });
  return { ok: failed.length === 0, suites: suites, why: failed.length ? failed[0].why : '' };
}

/* ------------------------------------------------------------------ applying, and the way back */

function copyApp(src, dest) {
  fs.cpSync(src, dest, {
    recursive: true,
    filter: function (p) {
      return !/[\\/](node_modules|\.git|__pycache__|build[\\/]out|build[\\/]cache)$/.test(p);
    }
  });
}

function versionOf(appDir) {
  try { return String(JSON.parse(fs.readFileSync(path.join(appDir, 'package.json'), 'utf8')).version || ''); }
  catch (e) { return ''; }
}

function record(dataDir, row) { appendLine(recordFile(dataDir), Object.assign({ at: nowIso() }, row)); }

/* A change, all the way through: validate, stage, gate, then swap in through the updater's own
   mechanism - which keeps the build it replaced, named by its version, and starts the helper that
   waits for this process to end. Nothing is published and nothing of his is touched: the staging
   folder holds the app's code only. */
function apply(proposal, opts) {
  opts = opts || {};
  const log = opts.log || function () {};
  const dataDir = opts.dataDir || os.tmpdir();
  const resourcesDir = opts.resourcesDir || '';
  const v = validate(proposal);
  if (!v.ok) {
    record(dataDir, { id: (proposal && proposal.id) || '', applied: false, refused: true, why: v.why });
    return { ok: false, refused: true, why: v.why };
  }
  if (!resourcesDir || path.basename(resourcesDir) !== 'resources') {
    return { ok: false, refused: true, why: 'This copy of Rook is not running from an installed folder, so a change cannot be put in.' };
  }
  const appDir = path.join(resourcesDir, 'app');
  const staging = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-selfdev-'));
  const candidate = path.join(staging, 'app');
  try { copyApp(appDir, candidate); }
  catch (e) {
    return { ok: false, refused: true, why: 'The copy of Rook could not be made: ' + e.message };
  }
  for (const f of v.files) {
    const target = path.join(candidate, f.path.split('/').join(path.sep));
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, f.content, 'utf8');
  }
  const result = gate(candidate, { log: log, files: v.files, timeoutMs: opts.timeoutMs });
  if (!result.ok) {
    try { fs.rmSync(staging, { recursive: true, force: true }); } catch (e) {}
    record(dataDir, { id: proposal.id || '', applied: false, refused: false, gate: result, why: result.why,
                      files: v.files.map(function (f) { return f.path; }) });
    log('selfdev: the change was refused by the gate: ' + result.why);
    return { ok: false, refused: false, gate: result, why: result.why };
  }
  if (opts.dryRun) {
    try { fs.rmSync(staging, { recursive: true, force: true }); } catch (e) {}
    record(dataDir, { id: proposal.id || '', applied: false, dryRun: true, gate: result,
                      files: v.files.map(function (f) { return f.path; }) });
    return { ok: true, dryRun: true, gate: result };
  }
  const updater = opts.updater || require('./updater');
  const res = updater.apply({
    resourcesDir: resourcesDir,
    exePath: opts.exePath || process.execPath,
    newAppDir: candidate,
    appPid: opts.appPid || process.pid
  });
  const marker = {
    at: nowIso(), id: proposal.id || '', files: v.files.map(function (f) { return f.path; }),
    previous_version: versionOf(appDir), gate: { python: true, load: true }
  };
  try { fs.writeFileSync(markerFile(resourcesDir), JSON.stringify(marker), 'utf8'); } catch (e) {}
  record(dataDir, { id: proposal.id || '', applied: !!(res && res.ok), started: !!(res && res.ok),
                    why: (res && res.error) || '', gate: result,
                    files: v.files.map(function (f) { return f.path; }) });
  return Object.assign({}, res, { gate: result, marker: marker });
}

/* The build it replaced is put back. Named by version, so the folder it restores is the one this
   change displaced and not the oldest copy on the machine. */
function restorePrevious(resourcesDir, marker) {
  const app = path.join(resourcesDir, 'app');
  const want = marker && marker.previous_version ? 'app.previous-' + marker.previous_version : '';
  let dirs = [];
  try {
    dirs = fs.readdirSync(resourcesDir).filter(function (n) { return n.indexOf('app.previous') === 0; });
  } catch (e) { return { ok: false, why: 'the folder could not be read: ' + e.message }; }
  const pick = dirs.indexOf(want) >= 0 ? want : dirs[0];
  if (!pick) return { ok: false, why: 'there is no previous build to put back' };
  const broken = path.join(resourcesDir, 'app.selfdev-broken-' + Date.now());
  try {
    fs.renameSync(app, broken);
    fs.renameSync(path.join(resourcesDir, pick), app);
  } catch (e) {
    return { ok: false, why: 'the previous build could not be put back: ' + e.message };
  }
  return { ok: true, restored: pick, broken: broken };
}

/* Called once at start, after the core has answered. A marker means a change was put in and this is
   the first start on it: if the core cannot answer its own check, the change is rolled back and the
   app comes up again on the build that worked. */
async function afterStart(opts) {
  const resourcesDir = opts.resourcesDir || '';
  const dataDir = opts.dataDir || os.tmpdir();
  const log = opts.log || function () {};
  const file = markerFile(resourcesDir);
  if (!fs.existsSync(file)) return { checked: false };
  const marker = readJson(file, {}) || {};
  let good = false;
  let why = '';
  try {
    const sc = await (opts.ask || function () { return { ok: false, why: 'the core did not answer' }; })();
    good = !!(sc && sc.ok !== false && (sc.ok === true || sc.summary));
    why = (sc && (sc.summary || sc.error)) || '';
  } catch (e) {
    good = false;
    why = (e && e.message) || String(e);
  }
  if (good) {
    try { fs.rmSync(file, { force: true }); } catch (e) {}
    record(dataDir, { id: marker.id || '', checked: true, kept: true, why: why });
    log('selfdev: the change is in and the checks answered');
    return { checked: true, kept: true };
  }
  const back = restorePrevious(resourcesDir, marker);
  record(dataDir, { id: marker.id || '', checked: true, kept: false, rolled_back: !!back.ok,
                    why: why, restore: back });
  log('selfdev: the change did not survive its own check, so the previous build was put back: ' +
      (back.ok ? back.restored : back.why));
  try { fs.rmSync(file, { force: true }); } catch (e) {}
  if (back.ok && opts.relaunch) { try { opts.relaunch(); } catch (e) {} }
  return { checked: true, kept: false, rolledBack: !!back.ok, restore: back };
}

/* ------------------------------------------------------------------ the queue */

function propose(proposal, opts) {
  opts = opts || {};
  const dataDir = opts.dataDir || os.tmpdir();
  const v = validate(proposal);
  const row = { at: nowIso(), id: (proposal && proposal.id) || ('chg-' + Date.now()),
                why: (proposal && proposal.why) || '', ok: v.ok, refused: !v.ok,
                note: v.ok ? '' : v.why,
                files: (proposal && proposal.files || []).map(function (f) { return String(f && f.path || ''); }) };
  if (v.ok) appendLine(queueFile(dataDir), { id: row.id, why: row.why, files: proposal.files });
  record(dataDir, row);
  return { ok: v.ok, why: v.why, id: row.id };
}

function nextProposal(dataDir) {
  const rows = readLines(queueFile(dataDir));
  return rows.length ? rows[0] : null;
}

function status(opts) {
  opts = opts || {};
  const dataDir = opts.dataDir || os.tmpdir();
  const resourcesDir = opts.resourcesDir || '';
  const recs = readLines(recordFile(dataDir), 12);
  return {
    ok: true,
    mode: opts.mode || DEFAULT_MODE,
    marker: fs.existsSync(markerFile(resourcesDir)) ? readJson(markerFile(resourcesDir), {}) : null,
    queued: readLines(queueFile(dataDir)).length,
    last: recs,
    rule: 'a change is put in only if it passes the suite that guards a release, and a change that ' +
          'fails is put back to the build it replaced on its own'
  };
}

module.exports = {
  DEFAULT_MODE: DEFAULT_MODE, ALLOWED: ALLOWED, DENIED: DENIED,
  validate: validate, gate: gate, apply: apply, afterStart: afterStart, restorePrevious: restorePrevious,
  propose: propose, nextProposal: nextProposal, status: status, markerFile: markerFile,
  recordFile: recordFile, queueFile: queueFile, versionOf: versionOf, pythonExe: pythonExe
};
