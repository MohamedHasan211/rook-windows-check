'use strict';
/* Rook — the window. Everything is local: no server, no address, no telemetry.
   The logic lives in the core behind a pipe (see bridge.js); this file opens the
   window, starts the core, and says plainly when either of them is not right. */
const { app, BrowserWindow, ipcMain, dialog, shell, Menu, Notification, Tray, nativeImage } = require('electron');
const path = require('path');
const fs = require('fs');
const os = require('os');
const { createBridge } = require('./bridge');
const updater = require('./updater');
const { createWorker } = require('./worker');
const monitor = require('./monitor');

app.setName('Rook');

let win = null;
let painted = false;
let bridge = null;
let lastProbe = null;
let tray = null;
let worker = null;
let isQuitting = false;
const BACKGROUND = process.argv.indexOf('--background') >= 0;

const USER_DIR = app.getPath('userData');
const DATA_DIR = USER_DIR;                       // his record lives here, outside the app folder
const OLD_DATA = path.join(os.homedir(), 'Rook'); // the browser build kept its record here
const SETTINGS_FILE = path.join(USER_DIR, 'settings.json');
const LOG_FILE = path.join(USER_DIR, 'startup.log');

const UI_DIR = path.join(__dirname, 'ui');
const UI_FILES = ['index.html', 'app.js', 'app.css', 'fonts/cairo-400-arabic.woff2',
                  'fonts/cairo-400-latin.woff2', 'fonts/cairo-400-latin-ext.woff2',
                  'fonts/space-grotesk-500-latin.woff2', 'fonts/space-grotesk-500-latin-ext.woff2',
                  'fonts/amiri-400-arabic.ttf'];
let uiProblems = [];

function ensureDirs() {
  [USER_DIR].forEach(function (d) { try { fs.mkdirSync(d, { recursive: true }); } catch (e) {} });
}

function log(msg) {
  try {
    ensureDirs();
    try {
      if (fs.statSync(LOG_FILE).size > 400000) fs.renameSync(LOG_FILE, LOG_FILE + '.old');
    } catch (e) {}
    fs.appendFileSync(LOG_FILE, new Date().toISOString() + '  ' + msg + '\n');
  } catch (e) {}
}

process.on('uncaughtException', function (e) { log('uncaughtException: ' + (e && e.stack || e)); });
process.on('unhandledRejection', function (e) { log('unhandledRejection: ' + (e && e.stack || e)); });
log('--- start Rook ' + app.getVersion() + ' / electron ' + process.versions.electron +
    ' / ' + process.platform + ' ' + process.arch + ' / python-in-app');

function readJson(file, fallback) {
  try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch (e) { return fallback; }
}

function writeJson(file, obj) {
  const tmp = file + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify(obj, null, 2), 'utf8');
  fs.renameSync(tmp, file);
}

function settings() {
  return readJson(SETTINGS_FILE, {}) || {};
}

function migrateOldRecord() {
  try {
    const oldEvents = path.join(OLD_DATA, 'events.jsonl');
    const newEvents = path.join(DATA_DIR, 'events.jsonl');
    if (fs.existsSync(newEvents) || !fs.existsSync(oldEvents)) return;
    fs.cpSync(OLD_DATA, DATA_DIR, { recursive: true });
    log('record moved in from ' + OLD_DATA);
  } catch (e) { log('record migration failed: ' + (e && e.message || e)); }
}

function checkUiFiles() {
  uiProblems = [];
  UI_FILES.forEach(function (f) {
    const p = path.join(UI_DIR, f);
    try {
      if (!fs.statSync(p).size) uiProblems.push(f + ' (0 bytes)');
    } catch (e) { uiProblems.push(f + ' (missing)'); }
  });
  log('ui folder: ' + UI_DIR + ' · problems: ' + (uiProblems.join(', ') || 'none'));
  return uiProblems;
}

/* the last things the renderer and the bridge said, kept so a failure page can carry the reason
   rather than only the symptom */
const REASONS = [];
/* how many boot steps the renderer has reported. Zero after the guard has waited is the one state
   that is a fault in the machine rather than a slow start: the script never ran. */
let rendererSteps = 0;
const GUARD_MS = Math.max(2000, Number(process.env.ROOK_GUARD_MS || 30000));
function reason(kind, text) {
  try {
    REASONS.push({ at: new Date().toISOString().slice(11, 19), kind: kind, text: String(text || '').slice(0, 400) });
    while (REASONS.length > 40) REASONS.shift();
  } catch (e) {}
  return REASONS;
}

function showFailurePage(title, detail, url) {
  if (!win) return;
  const esc = function (t) { return String(t == null ? '' : t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); };
  const said = REASONS.slice(-8).map(function (r) {
    return '<li><code>' + esc(r.at + ' ' + r.kind + ': ' + r.text) + '</code></li>';
  }).join('');
  const why = said ? '<p>What Rook recorded before this:</p><ul>' + said + '</ul>' : '';
  const list = uiProblems.length
    ? '<p>These files are missing or empty in the app folder:</p><ul>' +
      uiProblems.map(function (p) { return '<li><code>' + esc(p) + '</code></li>'; }).join('') + '</ul>'
    : '';
  const html = '<!doctype html><meta charset="utf-8"><title>Rook</title>' +
    '<style>body{font-family:"Segoe UI",Tahoma,Arial,sans-serif;background:#F2E6CF;color:#24211D;margin:0;padding:44px;line-height:1.7}' +
    'h1{font-size:21px;margin:0 0 14px}p{margin:8px 0;max-width:70ch}code{background:#e9e1cf;padding:2px 6px;border-radius:6px;font-size:13px}' +
    '.box{background:#fff;border:1px solid #e2dccb;border-radius:16px;padding:26px 28px;max-width:760px}</style>' +
    '<div class="box"><h1>' + esc(title) + '</h1>' +
    '<p>The window opened, but the interface could not be loaded.</p>' +
    '<p><code>' + esc(detail || '') + '</code></p><p><code>' + esc(url || '') + '</code></p>' + list +
    why +
    '<p>Unzip the download again, keeping the whole Rook folder together, then open Rook.exe from inside it.</p></div>';
  win.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(html));
  win.show();
}

function probeRenderer() {
  if (!win || win.isDestroyed()) return;
  const code = '(function(){try{' +
    'var m=document.querySelector("main")||document.body;' +
    'return {url:String(location.href),ready:String(document.readyState),' +
    'children:(m?m.children.length:-1),' +
    'bodyLen:(document.body?document.body.innerText.length:-1),' +
    'waiting:!!document.getElementById("firstPaint"),' +
    'head:(document.body?document.body.innerText.replace(/\\s+/g," ").slice(0,140):"")};' +
    '}catch(e){return {probeError:String(e)}}})()';
  win.webContents.executeJavaScript(code).then(function (r) {
    lastProbe = r || {};
    log('renderer probe: ' + JSON.stringify(lastProbe));
  }).catch(function (e) {
    lastProbe = { probeError: (e && e.message) || String(e) };
    log('renderer probe failed: ' + lastProbe.probeError);
  });
}

function startCore() {
  bridge = createBridge({ appDir: __dirname, dataDir: DATA_DIR, log: log });
  const r = bridge.start();
  log('core start: ' + JSON.stringify(r));
  return r;
}

function createWindow() {
  win = new BrowserWindow({
    width: 1320,
    height: 880,
    minWidth: 980,
    minHeight: 680,
    backgroundColor: '#F2E6CF',
    title: 'Rook',
    show: true,
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      spellcheck: false
    }
  });
  Menu.setApplicationMenu(null);
  uiProblems = checkUiFiles();
  if (uiProblems.length) {
    try {
      dialog.showErrorBox('Rook: interface files are missing',
        'These files are missing or empty in:\n' + UI_DIR + '\n\n' + uiProblems.join('\n') +
        '\n\nUnzip the download again, keeping the whole Rook folder together.');
    } catch (e) {}
  }
  win.loadFile(path.join(UI_DIR, 'index.html')).catch(function (e) {
    log('loadFile failed: ' + (e && e.message || e));
    showFailurePage('Rook could not open its interface', (e && e.message) || String(e), path.join(UI_DIR, 'index.html'));
  });
  win.webContents.on('did-fail-load', function (evt, code, desc, url, isMainFrame) {
    log('did-fail-load code=' + code + ' desc=' + desc + ' url=' + url + ' main=' + isMainFrame);
    if (isMainFrame) showFailurePage('Rook could not open its interface', desc, url);
  });
  win.webContents.on('render-process-gone', function (evt, details) { log('render-process-gone ' + JSON.stringify(details)); });
  win.webContents.on('preload-error', function (evt, p, err) {
    log('preload-error ' + p + ' ' + (err && err.message || err));
    reason('preload', p + ' ' + (err && err.message || err));
  });
  win.webContents.on('console-message', function (evt, level, message, line, source) {
    log('renderer console[' + level + '] ' + source + ':' + line + ' ' + message);
    if (String(message || '').indexOf('[start]') === 0) rendererSteps += 1;
    if (Number(level) >= 2) reason('renderer', source + ':' + line + ' ' + message);
  });
  win.once('ready-to-show', function () {
    painted = true;
    log('ready-to-show: first paint');
    if (BACKGROUND) { win.hide(); log('started in the background: the window stays hidden'); }
  });
  win.on('close', function (ev) {
    if (isQuitting) return;
    ev.preventDefault();
    win.hide();
    log('window closed to the tray; the daily run keeps going');
    if (tray && Notification.isSupported()) {
      new Notification({ title: 'Rook is still running',
        body: 'The window is closed. The daily run continues from the tray; quitting from there stops it.' }).show();
    }
  });
  win.webContents.setWindowOpenHandler(function () { return { action: 'deny' }; });
  win.show();
  setTimeout(probeRenderer, 2500);
  /* A window that is still on its start line is a window that is still starting, and the start is
     gated on the core answering. Replacing the page there was what turned a slow start into a dead
     window: the page it replaced was the one that was going to draw. So at 6s it is logged, and only
     at 30s, still not drawn, is it a failure, with the reasons attached. */
  setTimeout(function () {
    if (!lastProbe) {
      log('no probe answer after 6s');
      reason('probe', 'the page never replied to a script call');
    } else {
      log('probe at 6s: ' + JSON.stringify(lastProbe));
      if (lastProbe.probeError || lastProbe.children === 0) {
        reason('probe', 'the window has no content: ' + JSON.stringify(lastProbe));
      }
    }
  }, 6000);
  setTimeout(function () {
    probeRenderer();
    setTimeout(function () {
      const empty = !lastProbe || lastProbe.probeError || lastProbe.children === 0;
      if (!rendererSteps) {
        /* not one boot step, and the guard has waited: the renderer never ran its script */
        log('the renderer reported no boot step in ' + Math.round(GUARD_MS / 1000) + 's: ' +
            JSON.stringify(lastProbe || {}));
        reason('renderer', 'the renderer script never reported a step');
        showFailurePage('The window opened but Rook\u2019s script never ran',
          'Not one start step was reported in ' + Math.round(GUARD_MS / 1000) + 's. ' +
          'That is the machine holding the script back, not a slow start. ' + JSON.stringify(lastProbe || {}),
          win.webContents.getURL());
      } else if (empty) {
        log('interface still empty after ' + Math.round(GUARD_MS / 1000) + 's: ' + JSON.stringify(lastProbe || {}));
        showFailurePage('The window opened but the interface never drew', JSON.stringify(lastProbe || {}),
          win.webContents.getURL());
      } else if (lastProbe.waiting) {
        /* drawn, but still on the start line: the screen says which step it is on, and the log
           says the same. Not a failure page, because the app is still working. */
          log('still starting after ' + Math.round(GUARD_MS / 1000) + 's, on the start line: ' +
            JSON.stringify(lastProbe) + ' · steps reported: ' + rendererSteps);
      }
    }, 400);
  }, GUARD_MS);
}


/* --------------------------------------------------------------- the reader's window
   A window inside Rook that he signs in to himself. It holds no password and stores nothing but its
   own profile folder. Every rule it obeys comes from the core's reader contract, asked before each
   action: the allowlist, the one read per hour, the stop on a challenge. The window does not keep a
   second copy of any of those rules. */
let readerWin = null;

function readerUrl() {
  const p = settings().reader_partition || 'persist:rook-reader';
  return p;
}

ipcMain.handle('reader:open', async function (evt, payload) {
  payload = payload || {};
  /* the door has no handle: opening the window loads nothing. The contract is asked first, and a
     navigation is the only thing that ever puts a page in it. */
  const verdict = await bridge.call('reader', { action: 'refuse', do: payload.do || 'open' }, 30000);
  if (verdict && verdict.refused) return { ok: false, refused: verdict.refused };
  if (readerWin && !readerWin.isDestroyed()) {
    readerWin.show();
    return { ok: true, reused: true };
  }
  readerWin = new BrowserWindow({
    width: 1180, height: 900, title: 'Rook — your account, read only', show: true,
    autoHideMenuBar: true,
    webPreferences: {
      partition: readerUrl(),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      spellcheck: false
    }
  });
  readerWin.webContents.setWindowOpenHandler(function () { return { action: 'deny' }; });
  readerWin.on('closed', function () { readerWin = null; });
  log('the reader window opened, empty · partition ' + readerUrl());
  return { ok: true, reused: false };
});

ipcMain.handle('reader:navigate', async function (evt, payload) {
  payload = payload || {};
  /* the contract decides, before anything reaches the page */
  const verdict = await bridge.call('reader', { action: 'refuse', do: payload.do || 'goto' }, 30000);
  if (verdict && verdict.refused) return { ok: false, refused: verdict.refused };
  if (!readerWin || readerWin.isDestroyed()) return { ok: false, why: 'The reader window is not open.' };
  const url = String(payload.url || '').trim();
  if (!url) return { ok: false, why: 'A navigation needs a page.' };
  try {
    await readerWin.loadURL(url);
    return { ok: true, url: url };
  } catch (e) {
    return { ok: false, why: (e && e.message) || String(e) };
  }
});

async function readerRead(chosenPlatform) {
  if (!readerWin || readerWin.isDestroyed()) return { ok: false, why: 'The reader window is not open.' };
  const url = readerWin.webContents.getURL();
  const target = await bridge.call('reader', { action: 'target', platform: chosenPlatform || '', url: url }, 30000);
  if (!target || target.ok === false) return { ok: false, why: (target && target.why) || 'That page could not be placed.' };
  const gate = await bridge.call('reader', { action: 'can-read', platform: target.platform }, 30000);
  if (gate && gate.ok === false) return { ok: false, why: gate.why };
  let text = '';
  try {
    text = await readerWin.webContents.executeJavaScript('(document.body && document.body.innerText || "").slice(0, 40000)');
  } catch (e) {
    return { ok: false, why: 'The page could not be read: ' + ((e && e.message) || e) };
  }
  const parsed = await bridge.call('reader', { action: 'read-page', platform: target.platform,
    view: target.view, url: url, text: text }, 60000);
  if (!parsed || parsed.ok === false) {
    await bridge.call('reader', { action: 'record', platform: target.platform, view: target.view, url: url,
      gaps: (parsed && parsed.gaps) || [], stopped: parsed && parsed.stopped ? { saw: parsed.saw } : null }, 60000);
    return { ok: false, why: (parsed && parsed.gaps && parsed.gaps[0] && parsed.gaps[0].said) || 'The page could not be read.',
      stopped: !!(parsed && parsed.stopped) };
  }
  const rec = await bridge.call('reader', { action: 'record', platform: target.platform, view: target.view,
    url: url, numbers: parsed.numbers || [], gaps: parsed.gaps || [] }, 60000);
  return { ok: true, read: rec && rec.read, numbers: parsed.numbers || [], gaps: parsed.gaps || [],
    platform: target.platform, view: target.view, says: target.says };
}

ipcMain.handle('reader:read', async function (evt, payload) {
  return readerRead((payload || {}).platform || '');
});



/* --------------------------------------------------------------- the monitor, always on
   It runs while Rook is in the tray, all day, and it has no fixed hour. The only timed thing is when
   it goes into a platform to read, and that interval varies by itself and is never shown: he asked
   not to know it. A read that fails is not retried; it waits for the next varied slot. */
let monitorTimer = null;
const MONITOR_TICK_MS = 5 * 60 * 1000;

async function monitorTick() {
  try {
    /* the tick itself lives in monitor.js, where it can be driven in a test with no screen: it asks
       the core, reads only inside a window that is already open, and never retries a failed read */
    await monitor.tick({
      ask: function (action, payload) {
        return bridge.call('reader', Object.assign({ action: action }, payload || {}), 60000);
      },
      windowOpen: function () { return !!(readerWin && !readerWin.isDestroyed()); },
      read: readerRead,
      log: log
    });
  } catch (e) {
    log('monitor tick failed: ' + ((e && e.message) || e));
  }
}

function startMonitor() {
  if (monitorTimer) clearInterval(monitorTimer);
  monitorTimer = setInterval(monitorTick, MONITOR_TICK_MS);
  setTimeout(monitorTick, 60 * 1000);
  log('the monitor is on: every few minutes, and it reads a platform at varying intervals of an '
      + 'hour or more, never on a fixed hour');
}

/* ------------------------------------------------------------------ the bridge the screens use */

ipcMain.handle('core:call', async function (evt, cmd, payload) {
  if (!bridge) startCore();
  const slow = ['state', 'self-check'].indexOf(String(cmd)) >= 0 ? 180000 : 60000;
  try {
    const result = await bridge.call(String(cmd), payload || {}, slow);
    return { ok: true, result: result };
  } catch (e) {
    log('core call failed: ' + cmd + ' · ' + e.message);
    reason('core', cmd + ' failed: ' + e.message);
    return { ok: false, error: e.message, trace: e.trace || [] };
  }
});

ipcMain.handle('app:version', function () {
  return { ok: true, version: app.getVersion(), electron: process.versions.electron,
           chrome: process.versions.chrome, node: process.versions.node,
           platform: process.platform, arch: process.arch,
           installed: path.basename(path.dirname(process.resourcesPath || '')) !== '',
           resources: process.resourcesPath || '', userData: USER_DIR, data: DATA_DIR };
});

ipcMain.handle('app:status', function () {
  return { ok: true, bridge: bridge ? bridge.status() : { running: false },
           data: DATA_DIR, log: LOG_FILE, painted: painted, lastProbe: lastProbe };
});

ipcMain.handle('app:open-data', function () { shell.openPath(DATA_DIR); return { ok: true, path: DATA_DIR }; });

ipcMain.handle('app:log-tail', function (evt, n) {
  try {
    const lines = fs.readFileSync(LOG_FILE, 'utf8').trim().split('\n');
    return { ok: true, lines: lines.slice(-(n || 40)) };
  } catch (e) { return { ok: false, error: e.message }; }
});

ipcMain.handle('app:relaunch', function () { app.relaunch(); app.exit(0); return { ok: true }; });

ipcMain.handle('app:save-report', async function (evt, text) {
  const r = await dialog.showSaveDialog(win, {
    title: 'Save the check report',
    defaultPath: path.join(app.getPath('downloads') || DATA_DIR, 'rook-check-report.txt'),
    filters: [{ name: 'Text', extensions: ['txt'] }]
  });
  if (r.canceled || !r.filePath) return { ok: false, canceled: true };
  try {
    fs.writeFileSync(r.filePath, String(text || ''), 'utf8');
    return { ok: true, path: r.filePath };
  } catch (e) { return { ok: false, error: e.message }; }
});

ipcMain.handle('worker:status', function () { return { ok: true, status: worker ? worker.status() : null }; });
ipcMain.handle('worker:set', function (evt, payload) {
  const p = payload || {};
  const s = settings();
  if (typeof p.on === 'boolean') { s.worker_on = p.on; writeJson(SETTINGS_FILE, s); if (worker) { p.on ? worker.start() : worker.stop(); } }
  if (p.start || p.end) {
    s.worker_start = p.start || s.worker_start || '06:00';
    s.worker_end = p.end || s.worker_end || '09:00';
    writeJson(SETTINGS_FILE, s);
    if (worker) worker.setWindow(s.worker_start, s.worker_end);
  }
  return { ok: true, status: worker ? worker.status() : null };
});
ipcMain.handle('worker:run', async function () {
  if (!worker) startWorker();
  const r = await worker.runNow();
  return { ok: r.ok, results: r.results, error: r.error, status: worker.status() };
});
ipcMain.handle('login:get', function () {
  let on = false;
  try { on = !!app.getLoginItemSettings().openAtLogin; } catch (e) {}
  return { ok: true, on: on };
});
ipcMain.handle('login:set', function (evt, on) {
  const s = settings();
  s.run_at_login = !!on;
  writeJson(SETTINGS_FILE, s);
  applyLoginItem();
  return { ok: true, on: !!on };
});

ipcMain.handle('app:pick-folder', async function () {
  const r = await dialog.showOpenDialog(win, { title: 'Choose a folder', properties: ['openDirectory', 'createDirectory'] });
  if (r.canceled || !r.filePaths.length) return { ok: false, canceled: true };
  return { ok: true, path: r.filePaths[0] };
});

ipcMain.handle('app:pick-file', async function () {
  const r = await dialog.showOpenDialog(win, {
    title: 'Choose what you made', properties: ['openFile'],
    filters: [{ name: 'What you made', extensions: ['mp4', 'mov', 'png', 'jpg', 'jpeg', 'pdf', 'txt', 'md'] },
              { name: 'Everything', extensions: ['*'] }]
  });
  if (r.canceled || !r.filePaths.length) return { ok: false, canceled: true };
  return { ok: true, path: r.filePaths[0] };
});

/* ------------------------------------------------------------------ the feet: the daily run
   A background process that keeps working while the window is closed. It runs once a
   day inside a window he sets, at a varying hour, and writes down what happened. */

function dailyJobs() {
  return async function () {
    const out = [];
    async function job(name, fn) {
      try {
        const detail = await fn();
        out.push({ job: name, ok: true, detail: String(detail || 'done').slice(0, 240) });
      } catch (e) {
        out.push({ job: name, ok: false, detail: String((e && e.message) || e).slice(0, 240) });
      }
    }
    await job('backup', async function () {
      const b = await bridge.call('backup', {}, 120000);
      return (b && (b.path || b.message)) || 'a copy of the record';
    });
    await job('self-check', async function () {
      const sc = await bridge.call('self-check', {}, 300000);
      return sc.summary || 'the checks ran';
    });
    await job('read', async function () {
      const r = await bridge.call('api', { route: 'read-now' }, 300000);
      const line = (r && r.read && r.read.line) || (r && r.line) || '';
      return line || 'the read recorded nothing, and invented nothing';
    });
    await job('watch', async function () {
      /* the monitor: what can be seen with no accounts. It never claims a platform number. */
      const w = await bridge.call('api', { route: 'watch' }, 120000);
      const lines = ((w && w.watch) || []).map(function (x) { return x.what + ': ' + x.seen; });
      return lines.length ? lines.join(' · ') : 'nothing to watch';
    });
    await job('notification', async function () {
      const st = await bridge.call('state', {}, 180000);
      const duty = (st.assignment && (st.assignment.item || st.assignment.duty)) || 'Rook is ready.';
      if (Notification.isSupported()) new Notification({ title: 'Rook', body: String(duty).slice(0, 180) }).show();
      return duty;
    });
    return out;
  };
}

function startWorker() {
  if (worker) return worker.status();
  worker = createWorker({
    dataDir: DATA_DIR, log: log, runJobs: dailyJobs(),
    windowStart: settings().worker_start || '06:00',
    windowEnd: settings().worker_end || '09:00'
  });
  if (settings().worker_on === false) worker.stop();
  return worker.status();
}

function makeTray() {
  try {
    const img = nativeImage.createFromPath(path.join(__dirname, 'ui', 'tray.png'));
    tray = new Tray(img.isEmpty() ? nativeImage.createEmpty() : img);
    tray.setToolTip('Rook — the daily run is ' + ((worker && worker.status().on) ? 'on' : 'off'));
    const menu = Menu.buildFromTemplate([
      { label: 'Open Rook', click: function () { showWindow(); } },
      { type: 'separator' },
      { label: 'The daily run', enabled: false },
      { label: 'Start it now', click: async function () {
          const st = startWorker();
          toastToWindow('The daily run is on. Next: ' + (st.nextRun || 'not scheduled'));
        } },
      { label: 'Run the day now', click: async function () {
          const r = await worker.runNow();
          toastToWindow(r.ok ? 'The run finished.' : ('The run failed: ' + r.error));
        } },
      { label: 'Stop it', click: function () {
          if (worker) worker.stop();
          toastToWindow('The daily run is off. Rook still works when you open it.');
        } },
      { type: 'separator' },
      { label: 'Quit Rook', click: function () { quitWithConfirm(); } }
    ]);
    tray.setContextMenu(menu);
    tray.on('click', function () { showWindow(); });
  } catch (e) { log('tray failed: ' + (e && e.message || e)); }
}

function toastToWindow(msg) {
  log('tray: ' + msg);
  if (win && !win.isDestroyed()) {
    win.webContents.executeJavaScript('window.rookToast && window.rookToast(' + JSON.stringify(msg) + ')').catch(function () {});
  }
}

function showWindow() {
  if (!win || win.isDestroyed()) { createWindow(); return; }
  if (win.isMinimized()) win.restore();
  win.show(); win.focus();
}

async function quitWithConfirm() {
  const st = worker ? worker.status() : { on: false };
  const r = await dialog.showMessageBox(win || undefined, {
    type: 'question', buttons: ['Keep it running in the tray', 'Quit Rook'], defaultId: 0, cancelId: 0,
    title: 'Quit Rook?',
    message: 'Closing the window is not the same as turning Rook off.',
    detail: st.on
      ? 'If you quit, the daily run stops until you open Rook again. Keeping it in the tray keeps the daily run going.'
      : 'The daily run is already off, so quitting only closes the window.'
  });
  if (r.response === 1) { isQuitting = true; app.quit(); }
}

function applyLoginItem() {
  const want = settings().run_at_login !== false;
  try {
    app.setLoginItemSettings({ openAtLogin: want, args: ['--background'], name: 'Rook' });
    log('start with Windows: ' + want);
  } catch (e) { log('login item failed: ' + (e && e.message || e)); }
}

/* ------------------------------------------------------------------ the daily notification
   Local only: a Windows notification from this window. It fires while Rook is open.
   Rook running its own day with nobody at the keyboard is the feet, and they are not built. */

let notifyTimer = null;

/* The reminder: a time and a line, and an honest record of whether the system took it.
   It lives here, in the main process, so it fires with the window closed and after a restart: the
   timer is rebuilt from the clock at every start, never carried in memory. */
function reminderSettings() {
  const s = settings();
  return {
    on: s.notify_on !== false,
    at: String(s.notify_time || ''),
    text: String(s.notify_text || ''),
    last: s.notify_last || null
  };
}

function recordReminder(ok, why) {
  const s = settings();
  s.notify_last = { at: new Date().toISOString(), ok: !!ok, why: String(why || '') };
  writeJson(SETTINGS_FILE, s);
  log('reminder ' + (ok ? 'shown' : 'not shown') + (why ? ': ' + why : ''));
  return s.notify_last;
}

function fireReminder() {
  return new Promise(function (resolve) {
    const r = reminderSettings();
    const body = r.text || 'Rook is ready.';
    if (!Notification.isSupported()) {
      resolve(recordReminder(false, 'this machine has no notification system that Electron can reach'));
      return;
    }
    let settled = false;
    const settle = function (ok, why) {
      if (settled) return;
      settled = true;
      resolve(recordReminder(ok, why));
    };
    try {
      const n = new Notification({ title: 'Rook', body: body, silent: false });
      n.on('show', function () { settle(true, ''); });
      n.on('failed', function (e, err) {
        /* the system's own words, whatever shape they arrive in */
        const bits = [];
        if (err && err.message) bits.push(err.message);
        if (e && e.error) bits.push(String(e.error));
        if (err && !err.message) bits.push(String(err));
        settle(false, bits.filter(Boolean).join(' · ') || 'the system refused it and said nothing');
      });
      n.show();
      /* the system does not always say whether it took it: then it is not claimed */
      setTimeout(function () { settle(false, 'the system did not confirm it was shown'); }, 5000);
    } catch (e) {
      settle(false, (e && e.message) || String(e));
    }
  });
}

function scheduleNotify() {
  if (notifyTimer) { clearTimeout(notifyTimer); notifyTimer = null; }
  const r = reminderSettings();
  if (!r.on) { log('reminder off'); return; }
  const t = r.at;
  if (!/^\d{1,2}:\d{2}(:\d{2})?$/.test(t)) { log('reminder: no time set'); return; }
  const parts = t.split(':').map(Number);
  const now = new Date();
  const next = new Date(now);
  next.setHours(parts[0], parts[1], parts[2] || 0, 0);
  if (next <= now) next.setDate(next.getDate() + 1);
  const wait = Math.max(2000, next.getTime() - now.getTime());
  reminderNext = next.toISOString();
  log('reminder set for ' + reminderNext);
  notifyTimer = setTimeout(async function () {
    await fireReminder();
    scheduleNotify();
  }, wait);
}

let reminderNext = '';

ipcMain.handle('reminder:get', function () {
  return Object.assign({ ok: true }, ipcHandlersReminder());
});

ipcMain.handle('reminder:set', function (evt, payload) {
  payload = payload || {};
  const s = settings();
  if ('on' in payload) s.notify_on = !!payload.on;
  if ('at' in payload) {
    const at = String(payload.at || '').trim();
    if (at && !/^\d{1,2}:\d{2}(:\d{2})?$/.test(at)) return { ok: false, why: 'A time looks like 09:30.' };
    s.notify_time = at;
  }
  /* a Save with the box empty keeps the line he already wrote rather than wiping it */
  if ('text' in payload) {
    const said = String(payload.text || '').slice(0, 200);
    if (payload.clear_text) s.notify_text = '';
    else if (said || !String(s.notify_text || '').trim()) s.notify_text = said;
  }
  writeJson(SETTINGS_FILE, s);
  scheduleNotify();
  return Object.assign({ ok: true }, ipcHandlersReminder());
});

/* a time a person reads, in his own local clock, with the day named */
function humanTime(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (isNaN(d.getTime())) return '';
  const days = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const p = function (n) { return (n < 10 ? '0' : '') + n; };
  const today = new Date();
  const sameDay = d.getFullYear() === today.getFullYear() && d.getMonth() === today.getMonth() &&
    d.getDate() === today.getDate();
  return (sameDay ? 'today' : days[d.getDay()] + ' ' + d.getDate() + ' ' + months[d.getMonth()]) +
    ', ' + p(d.getHours()) + ':' + p(d.getMinutes());
}

function ipcHandlersReminder() {
  const r = reminderSettings();
  return { on: r.on, at: r.at, text: r.text, next: reminderNext, next_human: humanTime(reminderNext),
    last: r.last, last_human: r.last ? humanTime(r.last.at) : '',
    supported: Notification.isSupported() };
}

ipcMain.handle('reminder:now', async function () {
  const last = await fireReminder();
  return Object.assign({ ok: true, last: last }, ipcHandlersReminder());
});

ipcMain.handle('notify:set', function (evt, payload) {
  const s = settings();
  s.notify_time = String((payload && payload.time) || '');
  writeJson(SETTINGS_FILE, s);
  scheduleNotify();
  return { ok: true, time: s.notify_time };
});

ipcMain.handle('notify:status', function () {
  const s = settings();
  return { ok: true, time: s.notify_time || '', scheduled: !!notifyTimer,
           canShow: Notification.isSupported() };
});

/* ------------------------------------------------------------------ update */

ipcMain.handle('update:check', async function () {
  const s = settings();
  const folder = s.update_dir || '';
  /* the folder is an override; with none, Rook reads its own release feed */
  const res = await updater.check({ current: app.getVersion(), folder: folder,
                                    repo: folder ? '' : (process.env.ROOK_UPDATE_REPO || updater.DEFAULT_REPO) });
  const last = Object.assign({ at: new Date().toISOString() }, res, {
    source: folder ? 'folder' : (res.source || 'feed')
  });
  s.update_last = { at: last.at, ok: !!last.ok, code: last.code || '', feed: last.feed || (folder ? '' : 'github.com/' + updater.DEFAULT_REPO),
                    folder: folder, version: (last.update && last.update.version) || '',
                    error: last.error || '', advice: last.advice || '',
                    read_at: last.read_at || last.at };
  writeJson(SETTINGS_FILE, s);
  return last;
});

ipcMain.handle('update:fetch', async function (evt, info) {
  const r = await updater.download(info, {});
  if (!r.ok) return r;
  const x = await updater.extract(r.file);
  if (!x.ok) return x;
  const appDir = updater.findAppDir(x.dir);
  const v = updater.verifyTree(appDir, info && info.version);
  if (!v.ok) return v;
  return { ok: true, version: v.version, appDir: appDir, dir: x.dir, file: r.file };
});

ipcMain.handle('update:apply', async function (evt, payload) {
  const res = await updater.apply({
    resourcesDir: path.join(process.resourcesPath || ''),
    exePath: app.getPath('exe'),
    newAppDir: (payload && payload.appDir) || ''
  });
  /* the helper waits for this process to end before it replaces the files: closing to the
     tray would leave it waiting for an app that never goes away */
  if (res && res.ok) {
    log('update: the swap helper started; Rook is quitting so the files can be replaced');
    isQuitting = true;
    setTimeout(function () { app.quit(); }, 600);
  }
  return res;
});

ipcMain.handle('update:status', function () {
  const res = path.join(process.resourcesPath || '');
  const st = settings();
  return { ok: true, status: updater.readStatus(res), version: app.getVersion(),
           folder: st.update_dir || '', feed: 'github.com/' + updater.DEFAULT_REPO,
           last_check: st.update_last || null };
});

ipcMain.handle('update:set-folder', function (evt, folder) {
  const s = settings();
  s.update_dir = String(folder || '');
  writeJson(SETTINGS_FILE, s);
  return { ok: true, update_dir: s.update_dir };
});

/* ------------------------------------------------------------------ headless core report

   Rook.exe --core-smoke starts the core through this same file, asks it the three
   questions that prove the bridge, prints them, and exits. No window. The runner
   can call it on an installed build and read the answer. */

function argValue(name) {
  const i = process.argv.indexOf(name);
  if (i >= 0 && process.argv[i + 1]) return process.argv[i + 1];
  const eq = process.argv.find(function (a) { return a.indexOf(name + '=') === 0; });
  return eq ? eq.slice(name.length + 1) : '';
}

async function coreSmoke() {
  /* No tray, no window, no login item, no worker: this path only asks the core and then
     ends the process explicitly with app.exit(), never app.quit(), because quit runs the
     close-to-tray path.

     A Windows GUI-subsystem process cannot be relied on to write to an inherited stdout,
     so every line also goes into a report file when --report is given, and the first and
     last steps are written into startup.log. A crash then still leaves a trace of how far
     it got. */
  const reportPath = argValue('--report');
  const report = [];
  function emit(line) {
    console.log(line);
    report.push(line);
    if (reportPath) {
      try { fs.writeFileSync(reportPath, report.join('\r\n') + '\r\n', 'utf8'); } catch (e) {}
    }
  }
  let code = 1;
  log('smoke: first step');
  emit('ROOK-SMOKE smoke: first step (report ' + (reportPath || 'not requested') + ')');
  ensureDirs();
  migrateOldRecord();
  const started = startCore();
  emit('ROOK-SMOKE start ' + JSON.stringify(started));
  if (!started.ok) {
    emit('ROOK-SMOKE the core could not be started: ' + started.error);
    code = 1;
  } else {
    try {
      const ping = await bridge.call('ping');
      emit('ROOK-SMOKE ping ' + JSON.stringify(ping));
      const state = await bridge.call('state', {}, 180000);
      emit('ROOK-SMOKE state keys=' + Object.keys(state).length +
        ' version=' + state.app.version +
        ' engine=' + ((state.judge || {}).engine_version || 'none'));
      const sc = await bridge.call('self-check', {}, 300000);
      emit('ROOK-SMOKE self-check ' + sc.summary);
      sc.lines.forEach(function (l) {
        emit('ROOK-SMOKE ' + (l.ok ? 'PASS' : 'FAIL') + ' | ' + l.check + ' | ' + l.detail);
      });
      emit('ROOK-SMOKE app ' + JSON.stringify({
        version: app.getVersion(), electron: process.versions.electron,
        platform: process.platform, arch: process.arch,
        resources: process.resourcesPath, data: DATA_DIR }));
      code = sc.ok ? 0 : 2;
    } catch (e) {
      emit('ROOK-SMOKE the core did not answer: ' + ((e && e.message) || e));
      try {
        const lines = fs.readFileSync(LOG_FILE, 'utf8').trim().split('\n').slice(-12);
        lines.forEach(function (l) { emit('ROOK-SMOKE log ' + l); });
      } catch (e2) {}
      code = 1;
    }
  }
  try { if (bridge) bridge.stop(); } catch (e) {}
  emit('ROOK-SMOKE exit path: app.exit(' + code + '), core stopped, no tray, no window, no login item');
  log('smoke: last step, exit ' + code);
  if (reportPath) {
    try {
      fs.appendFileSync(LOG_FILE, new Date().toISOString() + '  smoke report written to ' + reportPath + '\n');
    } catch (e) {}
  }
  setTimeout(function () { app.exit(code); }, 150);
}

/* ------------------------------------------------------------------ start */

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  log('single-instance lock refused');
  try {
    dialog.showErrorBox('Rook is already running',
      'Another Rook window is open, or an earlier copy is still running in the background.\n\n' +
      'Look for Rook in the taskbar. If you cannot find it, open Task Manager, end Rook.exe, then open the app again.');
  } catch (e) {}
  app.quit();
} else {
  app.on('second-instance', function () {
    log('second-instance: focusing the running window');
    if (win) { if (win.isMinimized()) win.restore(); win.show(); win.focus(); }
  });
  app.whenReady().then(function () {
    log('app ready');
    if (process.argv.indexOf('--core-smoke') >= 0) {
      log('smoke mode: no tray, no window, no login item, no worker');
      coreSmoke();
      return;
    }
    ensureDirs();
    migrateOldRecord();
    const started = startCore();
    if (!started.ok) log('core did not start: ' + started.error);
    createWindow();
    startWorker();
    startMonitor();
    makeTray();
    applyLoginItem();
    /* the reminder does not wait on the core: it is set from the clock as soon as the app is up, so
       a restart puts it back before anything else has answered */
    scheduleNotify();
    app.on('activate', function () { if (BrowserWindow.getAllWindows().length === 0) createWindow(); });
  });
  app.on('before-quit', function () {
    isQuitting = true;
    if (worker) worker.shutdown();
    if (bridge) bridge.stop();
  });
  app.on('window-all-closed', function () {
    /* the window closing must never stop the daily run */
    if (isQuitting) { log('window-all-closed while quitting'); app.quit(); }
    else { log('window-all-closed: staying alive in the tray'); }
  });
}
