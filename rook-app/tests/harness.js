'use strict';
/* A driver for Rook's own tests: starts the app the way a person does, talks to the page
   over the browser's debug port, and closes it again. No test library, no dependencies. */
const net = require('net');
const crypto = require('crypto');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawn } = require('child_process');

const ROOT = path.join(__dirname, '..');
/* on Windows the file is called electron.exe, and spawn with a path that has no extension
   throws ENOENT, so the path is chosen by the system */
const ELECTRON = path.join(ROOT, 'node_modules', 'electron', 'dist',
  process.platform === 'win32' ? 'electron.exe' : 'electron');
let nextPort = 9500 + (process.pid % 200);

/* ---------- a small websocket client, enough for the debug protocol ---------- */
function connect(url) {
  const u = new URL(url);
  const sock = net.createConnection({ host: u.hostname, port: Number(u.port) });
  const key = crypto.randomBytes(16).toString('base64');
  let buf = Buffer.alloc(0);
  let open = false;
  /* a frame written before the handshake answered is a frame the endpoint may drop, and a dropped
     frame is a request that never comes back: frames wait here until the connection is open */
  const queue = [];
  const waiting = [];
  let seq = 0;

  /* An app that is closed takes its debug port with it, and the reset arrives a moment later. An
     unhandled 'error' on this socket ends the process and with it the rest of the suite, which is
     how one closed window came to look like the suite dying at test 20 on Windows. Every caller
     already treats a lost connection as an answer that never came; this makes it one. */
  let dead = null;
  function die(e) {
    dead = e || new Error('the debug connection closed');
    for (let i = 0; i < waiting.length; i++) {
      const w = waiting[i];
      if (w && typeof w.reject === 'function') { waiting[i] = null; try { w.reject(dead); } catch (e2) {} }
    }
  }
  sock.on('error', die);
  sock.on('close', function () { die(); });

  sock.on('data', function (d) {
    buf = Buffer.concat([buf, d]);
    if (!open) {
      const i = buf.indexOf('\r\n\r\n');
      if (i < 0) return;
      buf = buf.slice(i + 4);
      open = true;
      while (queue.length) sock.write(queue.shift());
    }
    for (;;) {
      if (buf.length < 2) return;
      const fin = (buf[0] & 0x80) !== 0;
      const op = buf[0] & 0x0f;
      let len = buf[1] & 0x7f;
      let off = 2;
      if (len === 126) { if (buf.length < 4) return; len = buf.readUInt16BE(2); off = 4; }
      else if (len === 127) { if (buf.length < 10) return; len = Number(buf.readBigUInt64BE(2)); off = 10; }
      if (buf.length < off + len) return;
      const payload = buf.slice(off, off + len);
      buf = buf.slice(off + len);
      if (!fin) continue;
      if (op === 8) { sock.end(); return; }
      let msg = null;
      try { msg = JSON.parse(payload.toString('utf8')); } catch (e) { continue; }
      if (msg.id && waiting[msg.id]) {
        const w = waiting[msg.id];
        delete waiting[msg.id];
        w.resolve(msg);
      }
    }
  });

  sock.write('GET ' + u.pathname + (u.search || '') + ' HTTP/1.1\r\n' +
    'Host: ' + u.host + '\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n' +
    'Sec-WebSocket-Key: ' + key + '\r\nSec-WebSocket-Version: 13\r\n\r\n');

  function send(obj) {
    return new Promise(function (resolve, reject) {
      const id = ++seq;
      const data = Buffer.from(JSON.stringify(Object.assign({ id: id }, obj)));
      const mask = crypto.randomBytes(4);
      let head;
      if (data.length < 126) head = Buffer.from([0x81, 0x80 | data.length]);
      else if (data.length < 65536) { head = Buffer.alloc(4); head[0] = 0x81; head[1] = 0xfe; head.writeUInt16BE(data.length, 2); }
      else { head = Buffer.alloc(10); head[0] = 0x81; head[1] = 0xff; head.writeBigUInt64BE(BigInt(data.length), 2); }
      const masked = Buffer.alloc(data.length);
      for (let i = 0; i < data.length; i++) masked[i] = data[i] ^ mask[i % 4];
      if (dead) return reject(dead);
      waiting[id] = {
        resolve: function (m) { delete waiting[id]; resolve(m); },
        reject: function (e) { delete waiting[id]; reject(e); }
      };
      const frame = Buffer.concat([head, mask, masked]);
      if (open) sock.write(frame); else queue.push(frame);
      setTimeout(function () { if (waiting[id]) { delete waiting[id]; reject(new Error('no answer to ' + obj.method)); } }, 30000);
    });
  }
  return { send: send, close: function () { try { sock.destroy(); } catch (e) {} } };
}

/* ---------- an app folder a test can bend ---------- */
const COPY = ['main.js', 'preload.js', 'connect.js', 'bridge.js', 'worker.js', 'updater.js', 'monitor.js', 'vault.js', 'signin.js', 'selfdev.js', 'package.json', 'VERSION', 'MANIFEST.json'];
const LINK = ['node_modules', 'core', 'seed', 'brand-src', 'platforms', 'tools', 'build'];

function makeAppDir(mutate) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-app-'));
  COPY.forEach(function (n) {
    const src = path.join(ROOT, n);
    if (fs.existsSync(src)) fs.copyFileSync(src, path.join(dir, n));
  });
  LINK.forEach(function (n) {
    const src = path.join(ROOT, n);
    if (fs.existsSync(src)) fs.symlinkSync(src, path.join(dir, n), 'dir');
  });
  fs.cpSync(path.join(ROOT, 'ui'), path.join(dir, 'ui'), { recursive: true });
  if (mutate) mutate(dir);
  return dir;
}

/* Where this platform's Electron keeps the app's user data, inside a home folder a test owns.
   Linux and macOS: ~/.config/Rook. Windows: %APPDATA%\Rook, and HOME is not consulted there at
   all - which is why a fixture written to ~/.config/Rook never reached the app on Windows, and the
   year and the month theme came back empty in the run on 17 December. */
function appDataDir(home) {
  if (process.platform === 'win32') return path.join(home, 'AppData', 'Roaming', 'Rook');
  return path.join(home, '.config', 'Rook');
}

function makeHome(fixture) {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-home-'));
  const data = appDataDir(home);
  fs.mkdirSync(data, { recursive: true });
  fs.mkdirSync(path.join(home, 'AppData', 'Roaming'), { recursive: true });
  fs.mkdirSync(path.join(home, 'AppData', 'Local'), { recursive: true });
  if (fixture) {
    for (const f of fs.readdirSync(fixture)) fs.copyFileSync(path.join(fixture, f), path.join(data, f));
  }
  return { home: home, data: data };
}

/* ---------- start, drive, stop ---------- */
async function boot(opts) {
  opts = opts || {};
  /* a test may hand in the app's own executable - the packaged Rook.exe - instead of this repo's
     Electron plus a folder: the window the person sees is the one that gets captured */
  const exe = opts.exe || ELECTRON;
  const appDir = opts.exe ? (opts.appDir || null) : (opts.appDir || makeAppDir(opts.mutate));
  /* a test may hand in a home it made earlier, or the path of one: a bare path used to leave every
     path below it undefined, and the app fell back to the real profile of whoever ran the suite */
  let home = opts.home;
  if (typeof home === 'string') {
    const dir = home;
    const data = appDataDir(dir);
    fs.mkdirSync(data, { recursive: true });
    fs.mkdirSync(path.join(dir, 'AppData', 'Roaming'), { recursive: true });
    fs.mkdirSync(path.join(dir, 'AppData', 'Local'), { recursive: true });
    home = { home: dir, data: data };
  }
  home = home || makeHome(opts.fixture);
  const port = nextPort++;
  /* A window nobody is looking at has its page timers throttled by Chromium - a deadline that should
     fire at fifteen seconds can simply not fire, and a screen that waits on a timer then looks stuck
     for ever. These three switches turn that off for the suite, the same way the gate's visible
     window had it off by default. */
  const args = (appDir ? [appDir] : []).concat([
    '--no-sandbox',
    '--remote-debugging-port=' + port,
    '--disable-background-timer-throttling',
    '--disable-renderer-backgrounding',
    '--disable-backgrounding-occluded-windows'
  ], opts.args || []);
  /* every place this platform's Electron and python look for a home points at the test's folder, so
     a test never reads or writes the real profile of whoever is running the suite */
  const env = Object.assign({}, process.env, {
    ROOK_TEST_WINDOW: '1',
    HOME: home.home,
    USERPROFILE: home.home,
    APPDATA: path.join(home.home, 'AppData', 'Roaming'),
    LOCALAPPDATA: path.join(home.home, 'AppData', 'Local'),
    XDG_CONFIG_HOME: path.join(home.home, '.config'),
    DISPLAY: process.env.ROOK_TEST_DISPLAY || process.env.DISPLAY || ':95'
  });
  const proc = spawn(exe, args, { env: env, stdio: ['ignore', 'pipe', 'pipe'], detached: true });
  let out = '';
  proc.stdout.on('data', function (d) { out += d; });
  proc.stderr.on('data', function (d) { out += d; });
  const exited = new Promise(function (resolve) { proc.on('exit', function (code, sig) { resolve({ code: code, signal: sig }); }); });

  /* the window navigates while it loads, and a target that navigates is replaced: connect,
     prove the connection answers, and start again if it does not. */
  let ws = null;
  for (let attempt = 0; attempt < 25 && !ws; attempt++) {
    await new Promise(function (r) { setTimeout(r, 200); });
    let page = null;
    try {
      const list = await fetchJson('http://127.0.0.1:' + port + '/json/list');
      const pages = list.filter(function (t) { return t.type === 'page' && !String(t.url).startsWith('devtools'); });
      page = pages.find(function (t) { return String(t.url).indexOf('index.html') >= 0; }) || pages[0] || null;
    } catch (e) { continue; }
    if (!page) continue;
    const trial = connect(page.webSocketDebuggerUrl);
    try {
      const r = await Promise.race([
        trial.send({ method: 'Runtime.evaluate', params: { expression: '1+1', returnByValue: true } }),
        new Promise(function (_, rej) { setTimeout(function () { rej(new Error('silent')); }, 1200); })
      ]);
      if (r && r.result && r.result.result && r.result.result.value === 2) ws = trial;
      else trial.close();
    } catch (e) { trial.close(); }
  }
  if (!ws) {
    try { process.kill(-proc.pid, 'SIGKILL'); } catch (e) { try { proc.kill('SIGKILL'); } catch (e2) {} }
    if (!opts.retried) {
      /* a killed instance leaves Electron's single-instance lock behind, and the next start
         refuses to open a window because of it */
      ['SingletonLock', 'SingletonCookie', 'SingletonSocket'].forEach(function (n) {
        try { fs.rmSync(path.join(home.data, n), { force: true }); } catch (e) {}
      });
      await new Promise(function (r) { setTimeout(r, 1500); });
      return boot(Object.assign({}, opts, { appDir: appDir, home: home, retried: true }));
    }
    throw new Error('the app did not open a page that answers. output:\n' + out.slice(-1500));
  }
  await ws.send({ method: 'Runtime.enable' });
  await ws.send({ method: 'Page.enable' });

  async function js(code) {
    const r = await ws.send({ method: 'Runtime.evaluate', params: { expression: code, awaitPromise: true, returnByValue: true } });
    if (r.result && r.result.exceptionDetails) {
      throw new Error('page threw: ' + (r.result.exceptionDetails.exception && r.result.exceptionDetails.exception.description || r.result.exceptionDetails.text));
    }
    return r.result && r.result.result ? r.result.result.value : undefined;
  }
  async function waitFor(expr, ms) {
    const until = Date.now() + (ms || 15000);
    for (;;) {
      let v = null;
      try { v = await js(expr); } catch (e) { v = null; }
      if (v) return v;
      if (Date.now() > until) return null;
      await new Promise(function (r) { setTimeout(r, 200); });
    }
  }
  function close() {
    try { ws.close(); } catch (e) {}
    try { process.kill(-proc.pid, 'SIGKILL'); } catch (e) { try { proc.kill('SIGKILL'); } catch (e2) {} }
  }
  async function targets() {
    try { return await fetchJson('http://127.0.0.1:' + port + '/json/list'); } catch (e) { return []; }
  }
  /* attach to another window of the same app, chosen by a predicate on its target */
  async function attach(pred, ms) {
    const until = Date.now() + (ms || 15000);
    for (;;) {
      const pages = (await targets()).filter(function (t) {
        return t.type === 'page' && String(t.url).indexOf('devtools') < 0;
      });
      const t = pred ? pages.filter(pred)[0] : pages[0];
      if (t) {
        const c = connect(t.webSocketDebuggerUrl);
        try {
          await c.send({ method: 'Runtime.enable' });
          await c.send({ method: 'Page.enable' });
          return pageApi(c, t);
        } catch (e) { c.close(); }
      }
      if (Date.now() > until) return null;
      await new Promise(function (r) { setTimeout(r, 200); });
    }
  }
  async function shot(params) {
    const r = await ws.send({ method: 'Page.captureScreenshot', params: Object.assign({ format: 'png' }, params || {}) });
    return (r.result && r.result.data) || '';
  }
  return { appDir: appDir, exe: exe, home: home, port: port, proc: proc, exited: exited, js: js,
           waitFor: waitFor, shot: shot,
           targets: targets, attach: attach, close: close, output: function () { return out; } };
}

function fetchJson(url) {
  return new Promise(function (resolve, reject) {
    const http = require('http');
    const req = http.get(url, function (res) {
      let b = '';
      res.on('data', function (d) { b += d; });
      res.on('end', function () { try { resolve(JSON.parse(b)); } catch (e) { reject(e); } });
    });
    req.on('error', reject);
    req.setTimeout(2000, function () { req.destroy(new Error('timeout')); });
  });
}

/* ---------- a second window ---------- */
/* Rook opens more than one window (the reader is its own). A test that only ever talks to the first
   page cannot see the second one at all, so this attaches to whichever page the predicate picks. */
function pageApi(c, target) {
  async function js(code) {
    const r = await c.send({ method: 'Runtime.evaluate', params: { expression: code, awaitPromise: true, returnByValue: true } });
    if (r.result && r.result.exceptionDetails) {
      throw new Error('page threw: ' + (r.result.exceptionDetails.exception && r.result.exceptionDetails.exception.description || r.result.exceptionDetails.text));
    }
    return r.result && r.result.result ? r.result.result.value : undefined;
  }
  async function waitFor(expr, ms) {
    const until = Date.now() + (ms || 15000);
    for (;;) {
      let v = null;
      try { v = await js(expr); } catch (e) { v = null; }
      if (v) return v;
      if (Date.now() > until) return null;
      await new Promise(function (r) { setTimeout(r, 200); });
    }
  }
  /* the whole window, or one part of the page: params carries the clip and captureBeyondViewport */
  async function shot(params) {
    const r = await c.send({ method: 'Page.captureScreenshot', params: Object.assign({ format: 'png' }, params || {}) });
    return (r.result && r.result.data) || '';
  }
  return {
    target: target, js: js, waitFor: waitFor, shot: shot,
    text: function () { return js('(document.body && document.body.innerText || "")'); },
    url: function () { return js('String(location.href)'); },
    close: function () { try { c.close(); } catch (e) {} }
  };
}

module.exports = { boot: boot, makeAppDir: makeAppDir, makeHome: makeHome, appDataDir: appDataDir, connect: connect, pageApi: pageApi, ROOT: ROOT };
