'use strict';
/* The bridge to Rook's core: one JSON object per line over a pipe.

   The window never sees an address and never opens a browser. It asks the bridge,
   the bridge asks the core, the core answers with one JSON object. If the core
   stops, the bridge says so in a sentence and can start it again. */
const path = require('path');
const fs = require('fs');
const os = require('os');
const { spawn } = require('child_process');

function bundledPython(appDir) {
  const exe = process.platform === 'win32'
    ? path.join(appDir, 'core', 'python', 'python.exe')
    : path.join(appDir, 'core', 'python', 'python3');
  try {
    if (fs.existsSync(exe) && fs.statSync(exe).size > 0) return exe;
  } catch (e) {}
  return null;
}

function systemPython() {
  return process.platform === 'win32' ? 'python' : 'python3';
}

function createBridge(opts) {
  const appDir = opts.appDir;
  const dataDir = opts.dataDir;
  const log = opts.log || function () {};
  const script = path.join(appDir, 'core', 'rook_core.py');

  let child = null;
  let seq = 0;
  let buf = '';
  const pending = new Map();
  let lastError = '';
  let started = 0;

  function interpreter() {
    const bundled = bundledPython(appDir);
    return bundled ? { exe: bundled, kind: 'bundled' } : { exe: systemPython(), kind: 'system' };
  }

  function failAll(reason) {
    pending.forEach(function (entry) { entry.reject(new Error(reason)); });
    pending.clear();
  }

  function start() {
    if (child) return { ok: true, already: true, interpreter: interpreter() };
    const py = interpreter();
    if (!fs.existsSync(script)) {
      return { ok: false, error: 'The core file is missing: ' + script };
    }
    const env = Object.assign({}, process.env, {
      ROOK_DATA: dataDir,
      PYTHONDONTWRITEBYTECODE: '1',
      PYTHONIOENCODING: 'utf-8'
    });
    // a bare name is found on PATH and cannot be checked here; a path that is given must exist
    if (!py.exe || (/[\\/]/.test(py.exe) && !fs.existsSync(py.exe))) {
      lastError = 'there is no Python at ' + (py.exe || '(nothing)');
      return { ok: false, error: 'The core could not start: ' + lastError };
    }
    try {
      child = spawn(py.exe, [script], { cwd: path.join(appDir, 'core'), env: env, windowsHide: true });
    } catch (e) {
      lastError = e && e.message || String(e);
      child = null;
      return { ok: false, error: 'The core could not start: ' + lastError };
    }
    started = Date.now();
    log('core started: ' + py.exe + ' (' + py.kind + ') pid=' + child.pid);
    child.stdout.setEncoding('utf8');
    child.stdout.on('data', function (chunk) {
      buf += chunk;
      let idx;
      while ((idx = buf.indexOf('\n')) >= 0) {
        const line = buf.slice(0, idx).trim();
        buf = buf.slice(idx + 1);
        if (!line) continue;
        let msg;
        try { msg = JSON.parse(line); } catch (e) { log('core said something that is not JSON: ' + line.slice(0, 200)); continue; }
        const entry = pending.get(msg.id);
        if (!entry) { log('core answered an id nobody asked for: ' + msg.id); continue; }
        pending.delete(msg.id);
        if (msg.ok) entry.resolve(msg.result);
        else entry.reject(Object.assign(new Error(msg.error || 'the core refused'), { trace: msg.trace }));
      }
    });
    child.stderr.setEncoding('utf8');
    child.stderr.on('data', function (d) { log('core stderr: ' + String(d).trim().slice(0, 500)); });
    child.on('exit', function (code, signal) {
      log('core exited code=' + code + ' signal=' + signal);
      child = null;
      failAll('The core stopped (code ' + code + ').');
    });
    child.on('error', function (e) {
      lastError = e && e.message || String(e);
      log('core spawn error: ' + lastError);
      child = null;
      failAll('The core could not start: ' + lastError);
    });
    return { ok: true, interpreter: py };
  }

  function call(cmd, payload, timeoutMs) {
    return new Promise(function (resolve, reject) {
      if (!child) {
        const r = start();
        if (!r.ok) return reject(new Error(r.error));
      }
      const id = ++seq;
      const timer = setTimeout(function () {
        if (pending.has(id)) {
          pending.delete(id);
          reject(new Error('The core did not answer "' + cmd + '" within ' +
            Math.round((timeoutMs || 60000) / 1000) + ' seconds.'));
        }
      }, timeoutMs || 60000);
      pending.set(id, {
        resolve: function (v) { clearTimeout(timer); resolve(v); },
        reject: function (e) { clearTimeout(timer); reject(e); }
      });
      try {
        child.stdin.write(JSON.stringify({ id: id, cmd: cmd, payload: payload || {} }) + '\n');
      } catch (e) {
        pending.delete(id);
        clearTimeout(timer);
        reject(new Error('The core pipe is closed: ' + (e && e.message || e)));
      }
    });
  }

  function stop() {
    if (!child) return;
    try { child.stdin.end(); } catch (e) {}
    try { child.kill(); } catch (e) {}
    child = null;
  }

  /* The stop that the update needs. The core is a real process living inside the app folder, and on
     Windows a running program's own file cannot be renamed: the swap moves resources\app, so this
     child has to be gone before the helper starts, not "asked to leave". It resolves when the
     process has actually exited, or when the wait runs out - and the answer says which. */
  function stopAndWait(ms) {
    return new Promise(function (resolve) {
      const proc = child;
      if (!proc) { resolve({ stopped: true, waited: 0, why: 'the core was not running' }); return; }
      const started = Date.now();
      let done = false;
      const finish = function (how) {
        if (done) return;
        done = true;
        clearTimeout(timer);
        try { child = null; } catch (e) {}
        resolve({ stopped: how === 'exit', waited: Date.now() - started, why: how });
      };
      proc.once('exit', function () { finish('exit'); });
      try { proc.stdin.end(); } catch (e) {}
      try { proc.kill(); } catch (e) {}
      /* a child that ignores the first signal is killed outright; Windows has no second signal, so
         kill() there is already a termination */
      setTimeout(function () {
        if (done) return;
        try { proc.kill('SIGKILL'); } catch (e) {}
      }, 1200);
      const timer = setTimeout(function () { finish('timeout'); }, Math.max(500, Number(ms) || 4000));
    });
  }

  function status() {
    return {
      running: !!child,
      interpreter: interpreter(),
      uptimeMs: started ? Date.now() - started : 0,
      pending: pending.size,
      lastError: lastError
    };
  }

  return { start: start, call: call, stop: stop, stopAndWait: stopAndWait, status: status };
}

module.exports = { createBridge: createBridge, bundledPython: bundledPython };
