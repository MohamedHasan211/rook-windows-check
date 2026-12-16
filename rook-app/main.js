'use strict';
/* Rook — the window. Everything is local: no server, no address, no telemetry.
   The logic lives in the core behind a pipe (see bridge.js); this file opens the
   window, starts the core, and says plainly when either of them is not right. */
const { app, BrowserWindow, ipcMain, dialog, shell, Menu } = require('electron');
const path = require('path');
const fs = require('fs');
const os = require('os');
const { createBridge } = require('./bridge');
const updater = require('./updater');

app.setName('Rook');

let win = null;
let painted = false;
let bridge = null;
let lastProbe = null;

const USER_DIR = app.getPath('userData');
const DATA_DIR = USER_DIR;                       // his record lives here, outside the app folder
const OLD_DATA = path.join(os.homedir(), 'Rook'); // the browser build kept its record here
const SETTINGS_FILE = path.join(USER_DIR, 'settings.json');
const LOG_FILE = path.join(USER_DIR, 'startup.log');

const UI_DIR = path.join(__dirname, 'ui');
const UI_FILES = ['rook.html', 'fonts/cairo-400-arabic.woff2', 'fonts/cairo-400-latin.woff2',
                  'fonts/space-grotesk-500-latin.woff2'];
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

function showFailurePage(title, detail, url) {
  if (!win) return;
  const esc = function (t) { return String(t == null ? '' : t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); };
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
  win.loadFile(path.join(UI_DIR, 'rook.html')).catch(function (e) {
    log('loadFile failed: ' + (e && e.message || e));
    showFailurePage('Rook could not open its interface', (e && e.message) || String(e), path.join(UI_DIR, 'rook.html'));
  });
  win.webContents.on('did-fail-load', function (evt, code, desc, url, isMainFrame) {
    log('did-fail-load code=' + code + ' desc=' + desc + ' url=' + url + ' main=' + isMainFrame);
    if (isMainFrame) showFailurePage('Rook could not open its interface', desc, url);
  });
  win.webContents.on('render-process-gone', function (evt, details) { log('render-process-gone ' + JSON.stringify(details)); });
  win.webContents.on('preload-error', function (evt, p, err) { log('preload-error ' + p + ' ' + (err && err.message || err)); });
  win.webContents.on('console-message', function (evt, level, message, line, source) {
    log('renderer console[' + level + '] ' + source + ':' + line + ' ' + message);
  });
  win.once('ready-to-show', function () { painted = true; log('ready-to-show: first paint'); });
  win.webContents.setWindowOpenHandler(function () { return { action: 'deny' }; });
  win.show();
  setTimeout(probeRenderer, 2500);
  setTimeout(function () {
    if (!lastProbe) { log('no probe answer after 6s'); showFailurePage('The renderer did not answer', 'The page never replied to a script call.', win.webContents.getURL()); }
    else if (lastProbe.mainChildren === 0) { log('interface still empty after 6s'); showFailurePage('The window opened but the interface stayed empty', JSON.stringify(lastProbe), win.webContents.getURL()); }
  }, 6000);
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

/* ------------------------------------------------------------------ update */

ipcMain.handle('update:check', async function () {
  const s = settings();
  return updater.check({ current: app.getVersion(), folder: s.update_dir || '',
                         repo: process.env.ROOK_UPDATE_REPO || '' });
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

ipcMain.handle('update:apply', function (evt, payload) {
  return updater.apply({
    resourcesDir: path.join(process.resourcesPath || ''),
    exePath: app.getPath('exe'),
    newAppDir: (payload && payload.appDir) || ''
  });
});

ipcMain.handle('update:status', function () {
  const res = path.join(process.resourcesPath || '');
  return { ok: true, status: updater.readStatus(res), version: app.getVersion() };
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

async function coreSmoke() {
  ensureDirs();
  migrateOldRecord();
  const started = startCore();
  console.log('ROOK-SMOKE start ' + JSON.stringify(started));
  if (!started.ok) { console.log('ROOK-SMOKE FAILED ' + started.error); app.exit(1); return; }
  try {
    const ping = await bridge.call('ping');
    console.log('ROOK-SMOKE ping ' + JSON.stringify(ping));
    const state = await bridge.call('state', {}, 180000);
    console.log('ROOK-SMOKE state keys=' + Object.keys(state).length +
      ' version=' + state.app.version +
      ' engine=' + ((state.judge || {}).engine_version || 'none'));
    const sc = await bridge.call('self-check', {}, 300000);
    console.log('ROOK-SMOKE self-check ' + sc.summary);
    sc.lines.forEach(function (l) {
      console.log('ROOK-SMOKE ' + (l.ok ? 'PASS' : 'FAIL') + ' | ' + l.check + ' | ' + l.detail);
    });
    console.log('ROOK-SMOKE app ' + JSON.stringify({
      version: app.getVersion(), electron: process.versions.electron,
      platform: process.platform, arch: process.arch,
      resources: process.resourcesPath, data: DATA_DIR }));
    app.exit(sc.ok ? 0 : 2);
  } catch (e) {
    console.log('ROOK-SMOKE FAILED ' + (e && e.message || e));
    app.exit(1);
  }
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
    if (process.argv.indexOf('--core-smoke') >= 0) { coreSmoke(); return; }
    ensureDirs();
    migrateOldRecord();
    const started = startCore();
    if (!started.ok) log('core did not start: ' + started.error);
    createWindow();
    app.on('activate', function () { if (BrowserWindow.getAllWindows().length === 0) createWindow(); });
  });
  app.on('before-quit', function () { if (bridge) bridge.stop(); });
  app.on('window-all-closed', function () { log('window-all-closed: quitting'); app.quit(); });
}
