'use strict';
/* Rook — the window. Everything is local: no server, no address, no telemetry.
   The logic lives in the core behind a pipe (see bridge.js); this file opens the
   window, starts the core, and says plainly when either of them is not right. */
const { app, BrowserWindow, ipcMain, dialog, shell, Menu, Notification, Tray, nativeImage, net,
        safeStorage } = require('electron');
const path = require('path');
const connect = require('./connect.js');
const fs = require('fs');
const os = require('os');
const { createBridge } = require('./bridge');
const updater = require('./updater');
const { createWorker } = require('./worker');
const monitor = require('./monitor');
const selfdev = require('./selfdev');
const vault = require('./vault');
const signin = require('./signin');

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
      spellcheck: false,
      /* the suite's window is never looked at, and Chromium throttles page timers in a window like
         that - a fifteen second deadline then never fires. Off for the suite, on for him. */
      backgroundThrottling: process.env.ROOK_TEST_WINDOW === '1' ? false : true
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
   second copy of any of those rules.

   It never opens empty. It carries two pages of its own - a start page and a failure page - built
   here and carried in the URL, so there is no file a package could leave out and no moment where the
   window is a white rectangle with nothing behind it. 17 Dec 2026: it opened empty, and white was
   the only thing he saw. A page that fails now says which page failed and what came back. */
let readerWin = null;
let readerLast = null;       /* the page it last tried to load, and what came back */
let readerOnOwnPage = true;  /* true while the window is showing one of Rook's own pages */
let readerPlats = [];        /* the platforms the core says it can read, as of the last open */

const READER_TITLE = 'Rook \u2014 your account, read only';

/* A platform's own front page. Navigation to it is all this window offers: he signs in there, on the
   platform's page, and Rook never types. A platform the core can read but that has no front page
   here is listed by name and not linked, so the window never offers a page it cannot open. */
/* Where each platform's own sign-in page is. A platform whose sign-in leaves its own host (youtube
   hands off to accounts.google.com) is not typed on: the host check below refuses, and says so,
   rather than putting his password into a page Rook does not recognise. */
const READER_SIGNIN = {
  facebook: 'https://www.facebook.com/login',
  instagram: 'https://www.instagram.com/accounts/login/',
  linkedin: 'https://www.linkedin.com/login',
  tiktok: 'https://www.tiktok.com/login',
  x: 'https://x.com/i/flow/login'
};

const READER_HOME = {
  facebook: 'https://www.facebook.com/',
  instagram: 'https://www.instagram.com/',
  linkedin: 'https://www.linkedin.com/',
  tiktok: 'https://www.tiktok.com/',
  x: 'https://x.com/',
  youtube: 'https://studio.youtube.com/'
};

function readerPartition() {
  const p = settings().reader_partition;
  /* a partition that is not a name the browser can hold is a window with no session of its own, and
     the app's own session is the last place the reader may land: it falls back to the reader's */
  return (typeof p === 'string' && /^persist:[A-Za-z0-9._-]+$/.test(p)) ? p : 'persist:rook-reader';
}

function rEsc(t) {
  return String(t == null ? '' : t).replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function readerHead() {
  return '<!doctype html><html lang="en" dir="ltr"><meta charset="utf-8">' +
    '<title>' + rEsc(READER_TITLE) + '</title>' +
    '<style>' +
    'body{font-family:"Segoe UI",Tahoma,Arial,sans-serif;background:#F2E6CF;color:#24211D;margin:0;' +
    'padding:44px;line-height:1.7}' +
    'h1{font-size:22px;margin:0 0 14px}p{margin:10px 0;max-width:72ch}' +
    'code{background:#e9e1cf;padding:2px 6px;border-radius:6px;font-size:13px;word-break:break-all}' +
    '.box{background:#fff;border:1px solid #e2dccb;border-radius:16px;padding:26px 28px;max-width:820px}' +
    '.brand{font-size:13px;letter-spacing:.14em;text-transform:uppercase;color:#6b6459;margin:0 0 18px}' +
    'ul{margin:10px 0 0;padding-left:20px}li{margin:6px 0}' +
    'a{color:#24211D;text-decoration:underline;text-underline-offset:3px}' +
    '.foot{margin:22px 0 0;font-size:13px;color:#6b6459}' +
    '</style>';
}

function readerPlatList() {
  if (!readerPlats.length) {
    return '<p>Rook could not read its own list of platforms from the core, so this page names none. ' +
      'Open the window again from the Readings screen in Rook.</p>';
  }
  return '<ul>' + readerPlats.map(function (p) {
    const home = READER_HOME[p];
    return home
      ? '<li><a href="' + rEsc(home) + '">' + rEsc(p) + '</a> <code>' + rEsc(home) + '</code></li>'
      : '<li>' + rEsc(p) + ' <code>no page named for this platform in this build</code></li>';
  }).join('') + '</ul>';
}

function readerStartHtml(note) {
  const said = note ? '<p><code>' + rEsc(note) + '</code></p>' : '';
  return readerHead() +
    '<div class="box"><p class="brand">Rook</p>' +
    '<h1>This window reads your account. It does not write to it.</h1>' +
    '<p>You can sign in yourself here, or let Rook sign in with a password you stored for that ' +
    'platform. A stored password is kept in the Windows vault (Credential Manager), never in a file, ' +
    'a log or a record; Rook uses it only to sign in, and forgets it when you press Forget on the ' +
    'Readings screen.</p>' +
    '<p>Anything running as your Windows account can ask the vault for it too, so the real ' +
    'protection is your Windows account, not Rook.</p>' +
    '<p>One platform at a time. Open the platform below, sign in on its own page, go to its ' +
    'analytics or its profile, then come back to Rook and press <b>Read this page</b>. Rook never ' +
    'posts, sends, follows or changes a setting.</p>' +
    readerPlatList() + said +
    '<p class="foot">Nothing has been read yet in this window. A page that fails to load says which ' +
    'page failed and what came back, instead of leaving this window white.</p></div></html>';
}

function readerFailHtml(title, detail, url, extra) {
  return readerHead() +
    '<div class="box"><p class="brand">Rook</p>' +
    '<h1>' + rEsc(title || 'This page did not load') + '</h1>' +
    '<p>The reader tried to load this page:</p>' +
    '<p><code>' + rEsc(url || 'no page was named') + '</code></p>' +
    '<p>What came back: <code>' + rEsc(detail || 'no reason was given') + '</code></p>' +
    (extra ? '<p>' + rEsc(extra) + '</p>' : '') +
    '<p>Nothing was read and nothing was filed.</p>' +
    '<p>What to check: the address, the connection, and whether the platform is refusing this ' +
    'window. Then try it again below.</p>' +
    (url ? '<ul><li><a href="' + rEsc(url) + '">Try that page again</a></li></ul>' : '') +
    '<p>Or open another platform:</p>' + readerPlatList() +
    '<p class="foot">This window only reads. It never posts, sends, or changes a setting.</p></div></html>';
}

function readerOwnUrl(html) {
  return 'data:text/html;charset=utf-8,' + encodeURIComponent(html);
}

async function readerShowStart(note) {
  if (!readerWin || readerWin.isDestroyed()) return { ok: false, why: 'The reader window is not open.' };
  readerOnOwnPage = true;
  try {
    await readerWin.loadURL(readerOwnUrl(readerStartHtml(note)));
    return { ok: true };
  } catch (e) {
    log('reader: the start page did not load: ' + ((e && e.message) || e));
    return { ok: false, why: (e && e.message) || String(e) };
  }
}

async function readerShowFailure(title, detail, url, extra) {
  if (!readerWin || readerWin.isDestroyed()) return;
  readerOnOwnPage = true;
  try {
    await readerWin.loadURL(readerOwnUrl(readerFailHtml(title, detail, url, extra)));
  } catch (e) {
    /* the failure page itself cannot fail silently: it is the last thing that can be said here */
    log('reader: the failure page did not load: ' + ((e && e.message) || e) + ' · for ' + url);
  }
}

async function readerPlatsLoad() {
  /* the window must not wait on a slow core to appear: the list is asked for with a short patience,
     and a list read on an earlier open stands if this one does not answer */
  try {
    const st = await bridge.call('reader', { action: 'status' }, 8000);
    const list = (st && st.pickable) || [];
    if (list.length) readerPlats = list;
  } catch (e) {
    log('reader: the platform list could not be read from the core: ' + ((e && e.message) || e));
  }
  return readerPlats;
}

async function readerLoad(url) {
  if (!readerWin || readerWin.isDestroyed()) return { ok: false, why: 'The reader window is not open.' };
  url = String(url || '').trim();
  if (!url) return { ok: false, why: 'A navigation needs a page.' };
  readerLast = { url: url, at: new Date().toISOString(), error: '' };
  try {
    await readerWin.loadURL(url);
    return { ok: true, url: url };
  } catch (e) {
    const why = (e && e.message) || String(e);
    /* ERR_ABORTED is a navigation taking over from another one, not a page that failed */
    if (!/ERR_ABORTED/.test(why)) {
      readerLast.error = why;
      log('reader: ' + url + ' did not load: ' + why);
      reason('reader', url + ' did not load: ' + why);
      readerShowFailure('This page did not load', why, url);
    }
    return { ok: false, why: why };
  }
}

/* every navigation this window makes goes through here, and the contract is asked first */
async function readerGo(url, doing) {
  try {
    return await readerGoInner(url, doing);
  } catch (e) {
    const why = 'That page could not be opened: ' + ((e && e.message) || e);
    log('reader: ' + why);
    reason('reader', why);
    readerShowFailure('This page did not load', why, String(url || ''));
    return { ok: false, why: why };
  }
}

async function readerGoInner(url, doing) {
  let verdict = null;
  try {
    verdict = await bridge.call('reader', { action: 'refuse', do: doing || 'goto' }, 30000);
  } catch (e) {
    const why = 'The core did not answer, so nothing was loaded: ' + ((e && e.message) || e);
    log('reader: ' + why);
    readerShowFailure('The reader could not check its own rule', why, url);
    return { ok: false, why: why };
  }
  if (verdict && verdict.refused) {
    log('reader: refused ' + String(doing || 'goto') + ' · ' + verdict.refused);
    readerShowFailure('The reader refused that page', verdict.refused, url);
    return { ok: false, refused: verdict.refused };
  }
  return readerLoad(url);
}

/* --------------------------------------------------------------- signing in with a stored password
   The one place a password is used. The rule is asked first, the password comes from the Windows
   vault, the page has to be the platform's own page, and only then are two fields filled. Nothing
   here writes the password anywhere: not to the log, not to a reason, not to a record. */
function signinPage(platform) {
  const base = process.env.ROOK_READER_SIGNIN_BASE;
  if (base) {
    log('reader: a test sign-in base is in force, so sign-in pages come from ' + base);
    return String(base).replace(/\/+$/, '') + '/' + platform + '/login';
  }
  return READER_SIGNIN[platform] || '';
}

function originOf(url) {
  try { return new URL(String(url || '')).origin; } catch (e) { return ''; }
}

function readerWaitSettled(ms) {
  return new Promise(function (resolve) {
    let done = false;
    const finish = function () {
      if (done) return;
      done = true;
      clearTimeout(timer);
      try { readerWin.webContents.removeListener('did-stop-loading', finish); } catch (e) {}
      resolve();
    };
    const timer = setTimeout(finish, ms || 10000);
    try { readerWin.webContents.once('did-stop-loading', finish); } catch (e) { finish(); }
  });
}

async function readerSignIn(platform) {
  const p = String(platform || '').trim().toLowerCase();
  if (!p) return { ok: false, why: 'Pick the platform whose stored password Rook should use.' };
  if (!readerWin || readerWin.isDestroyed()) {
    return { ok: false, why: 'The reader window is not open. Open it first, then sign in.' };
  }
  try {
    /* 1 — the rule, before anything is typed */
    let verdict = null;
    try {
      verdict = await bridge.call('reader', { action: 'refuse', do: 'signin' }, 30000);
    } catch (e) {
      return { ok: false, why: 'The core did not answer, so nothing was typed.' };
    }
    if (verdict && verdict.refused) return { ok: false, refused: verdict.refused };

    /* 2 — the password, from the Windows vault and from nowhere else */
    const held = await vault.get(p);
    if (!held.ok) {
      return { ok: false, why: 'Rook holds no password for ' + p + '. Add one on the Readings ' +
        'screen, or sign in yourself in this window.' };
    }

    /* 3 — the platform's own sign-in page. ROOK_READER_SIGNIN_BASE exists so a test can point this
       at a local page; a real install has no such variable, and one that is set is written to the log
       rather than used quietly. */
    const where = signinPage(p);
    if (!where) {
      return { ok: false, why: 'Rook has no sign-in page for ' + p + ' in this build. Sign in ' +
        'yourself in this window.' };
    }
    const loaded = await readerLoad(where);
    if (!loaded.ok) {
      return { ok: false, why: 'The sign-in page for ' + p + ' did not load, so nothing was typed: ' +
        (loaded.why || '') };
    }

    /* 4 — the password goes only into the page Rook itself opened, and only while the window is
       still on that address. A sign-in that moved elsewhere is not typed on. */
    const pageUrl = String(readerWin.webContents.getURL() || '');
    const here = originOf(pageUrl);
    const there = originOf(where);
    if (!here || here !== there) {
      const why = 'Rook did not type the password: the sign-in page moved from ' + where +
        ' to ' + pageUrl + '. Nothing was typed.';
      log('reader:signin: ' + why);
      reason('reader', why);
      readerShowFailure('Rook did not sign in', why, pageUrl);
      return { ok: false, why: why };
    }
    let target = null;
    try {
      target = await bridge.call('reader', { action: 'target', platform: p, url: pageUrl }, 30000);
    } catch (e) { target = null; }
    if (target && target.ok === true && target.platform && target.platform !== p) {
      const why = 'Rook did not type the password: the page in the window is ' + target.platform +
        ', and the password it holds is for ' + p + '.';
      log('reader:signin: ' + why);
      reason('reader', why);
      readerShowFailure('Rook did not sign in', why, pageUrl);
      return { ok: false, why: why };
    }

    /* 5 — two fields, and a submit */
    const page = {
      js: function (code) { return readerWin.webContents.executeJavaScript(code); }
    };
    const filled = await signin.fillAndSubmit(page, held.username, held.password);
    if (!filled.ok) {
      const why = 'Rook could not find the sign-in form on ' + p + ' (' + filled.why +
        '), so nothing was typed. Sign in yourself in this window.';
      log('reader:signin: ' + why);
      reason('reader', why);
      readerShowFailure('Rook did not sign in', why, pageUrl);
      return { ok: false, why: why };
    }

    /* 6 — let the page answer, then read what it says */
    await new Promise(function (r) { setTimeout(r, 1200); });
    await readerWaitSettled(10000);
    let text = '';
    try {
      text = await readerWin.webContents.executeJavaScript(
        '(document.body && document.body.innerText || "").slice(0, 40000)');
    } catch (e) { text = ''; }
    const after = String(readerWin.webContents.getURL() || pageUrl);

    /* 7 — a check or a warning stops it dead, and is recorded as one */
    let chk = null;
    try { chk = await bridge.call('reader', { action: 'challenge', text: text }, 30000); } catch (e) { chk = null; }
    if (chk && chk.found) {
      const said = 'stopped: ' + (chk.saw || 'a check on the page');
      await bridge.call('reader', { action: 'record', platform: p, view: 'the sign-in', url: after,
        gaps: [{ said: said, what: 'the sign-in stopped here and was not retried' }],
        stopped: { saw: chk.saw || 'a check' } }, 60000).catch(function () {});
      const why = 'Stopped: ' + p + ' asked for a check ("' + (chk.saw || 'a check') + '"). Rook did ' +
        'not try to get past it, and nothing was read.';
      readerShowFailure('Rook stopped at a check', why, after);
      return { ok: false, stopped: true, why: why };
    }

    /* 8 — the password was refused: named, not silent */
    const asking = await signin.stillAsking(page);
    if (signin.refusedIn(text) || asking) {
      const why = 'The platform refused the password Rook holds for ' + p + '. Nothing was read. ' +
        'Change it or forget it on the Readings screen, or sign in yourself in this window.';
      await bridge.call('reader', { action: 'record', platform: p, view: 'the sign-in', url: after,
        gaps: [{ said: 'stopped: the password Rook holds was refused', what: 'the sign-in did not go through' }],
        stopped: { saw: 'the password was refused' } }, 60000).catch(function () {});
      readerShowFailure('The password Rook holds was refused', why, after);
      return { ok: false, refused_password: true, why: why };
    }

    /* 9 — signed in */
    log('reader: signed in on ' + p + ' with the stored password');
    return { ok: true, platform: p, url: after,
             says: 'Signed in on ' + p + '. Go to its analytics or its profile, then press Read this page.' };
  } catch (e) {
    /* a handler that rejects says nothing, and this one must never say anything about the password */
    const why = 'The sign-in stopped: ' + ((e && e.message) || e);
    log('reader:signin failed: ' + ((e && e.message) || e));
    reason('reader', 'the sign-in failed: ' + ((e && e.message) || e));
    return { ok: false, why: why };
  }
}

ipcMain.handle('reader:signin', async function (evt, payload) {
  return readerSignIn((payload || {}).platform || '');
});

/* --------------------------------------------------------------- what Rook holds
   The list is by platform and account name only. There is no call that returns a value to a screen,
   and no field anywhere that could show one. */
ipcMain.handle('vault:status', async function () {
  try { return await vault.status(); } catch (e) { return { ok: false, why: 'the vault could not be reached' }; }
});

ipcMain.handle('vault:list', async function () {
  try { return await vault.list(); } catch (e) { return { ok: false, why: 'the vault could not be read', items: [] }; }
});

ipcMain.handle('vault:put', async function (evt, payload) {
  payload = payload || {};
  const platform = String(payload.platform || '').trim().toLowerCase();
  try {
    const r = await vault.put(platform, payload.username, payload.password);
    /* the platform is named; the value never is, in any branch */
    log(r.ok ? ('vault: a password for ' + r.platform + ' was stored in the Windows vault')
             : ('vault: the password for ' + (platform || '(no platform)') + ' was not stored: ' + r.why));
    return r;
  } catch (e) {
    return { ok: false, why: 'the vault could not be reached' };
  }
});

ipcMain.handle('vault:remove', async function (evt, payload) {
  const platform = String((payload || {}).platform || '').trim().toLowerCase();
  try {
    const r = await vault.remove(platform);
    log(r.ok ? ('vault: the password for ' + r.platform + ' was forgotten')
             : ('vault: the password for ' + (platform || '(no platform)') + ' was not forgotten: ' + r.why));
    return r;
  } catch (e) {
    return { ok: false, why: 'the vault could not be reached' };
  }
});

/* The one state that is a fault in the window rather than a slow page: a window with no page at all,
   which is the white rectangle he saw. It is checked once, five seconds after opening, and the
   answer is Rook's own page rather than nothing. */
function readerGuard(tries) {
  tries = tries || 1;
  try {
    if (!readerWin || readerWin.isDestroyed()) return;
    const url = String(readerWin.webContents.getURL() || '');
    if (!url || url === 'about:blank') {
      /* no page at all: the fault he saw, and the only case that is replaced */
      log('reader: the window had no page after 5s, so the start page was put in it');
      reason('reader', 'the window had no page: ' + JSON.stringify(url));
      readerShowStart('the window had no page of its own, so Rook put its start page in it');
      return;
    }
    if (!readerOnOwnPage) return;
    /* A page with a URL is a page that is loading or has loaded, and a slow machine is not a fault:
       this is the 2.1.0 lesson. Rook's own page is looked at twice, twenty seconds apart, before it is
       replaced, and never while the window is showing a platform's page. */
    readerWin.webContents.executeJavaScript('(document.body && document.body.innerText || "").length')
      .then(function (n) {
        if (n) return;
        if (tries < 2) {
          log('reader: Rook\u2019s own page had drawn nothing yet at ' + (tries === 1 ? '5' : '25') +
              's; it is left alone and looked at again');
          setTimeout(function () { readerGuard(tries + 1); }, 20000);
          return;
        }
        log('reader: Rook\u2019s own page still drew nothing after 25s, so it was put in again');
        readerShowStart('Rook\u2019s own page did not draw, so it was put in again');
      })
      .catch(function (e) {
        log('reader: Rook\u2019s own page could not be read: ' + ((e && e.message) || e));
      });
  } catch (e) {
    /* a guard that throws is a guard that says nothing */
    log('reader: the guard itself failed: ' + ((e && e.message) || e));
  }
}

async function openReaderWindow(payload) {
  payload = payload || {};
  /* the door has no handle: opening the window loads no platform page. The contract is asked first,
     and a navigation is the only thing that ever puts a platform page in it. The window itself is
     never empty, because Rook's own start page goes in before it is shown. */
  let verdict = null;
  try {
    verdict = await bridge.call('reader', { action: 'refuse', do: payload.do || 'open' }, 30000);
  } catch (e) {
    const why = 'The core did not answer, so the reader window was not opened: ' + ((e && e.message) || e);
    log('reader:open: ' + why);
    return { ok: false, why: why };
  }
  if (verdict && verdict.refused) return { ok: false, refused: verdict.refused };
  if (readerWin && !readerWin.isDestroyed()) {
    readerWin.show();
    return { ok: true, reused: true };
  }
  await readerPlatsLoad();
  try {
    readerWin = new BrowserWindow({
      width: 1180, height: 900, title: READER_TITLE, show: true,
      backgroundColor: '#F2E6CF',
      autoHideMenuBar: true,
      webPreferences: {
        partition: readerPartition(),
        contextIsolation: true,
        nodeIntegration: false,
        sandbox: true,
        spellcheck: false
      }
    });
  } catch (e) {
    const why = 'The reader window could not be created: ' + ((e && e.message) || e);
    log('reader:open: ' + why);
    return { ok: false, why: why };
  }
  readerWin.webContents.setWindowOpenHandler(function (details) {
    /* one page at a time: a sign-in that wants a second window is recorded here, so it is a reason
       and not a click that appears to do nothing */
    const where = String(details && details.url || '');
    log('reader: a second window was blocked · ' + where);
    reason('reader', 'a second window was blocked: ' + where);
    return { action: 'deny' };
  });
  readerWin.webContents.on('did-start-navigation', function (e, url) {
    readerOnOwnPage = String(url || '').indexOf('data:') === 0;
  });
  readerWin.webContents.on('did-fail-load', function (e, code, desc, url, isMainFrame) {
    log('reader did-fail-load code=' + code + ' desc=' + desc + ' url=' + url + ' main=' + isMainFrame);
    if (!isMainFrame) return;
    if (code === -3) return;   /* an abort: another navigation took over from this one */
    const why = String(desc || 'the page did not load') + ' (' + code + ')';
    readerLast = { url: String(url || ''), at: new Date().toISOString(), error: why };
    reason('reader', 'did-fail-load ' + why + ' for ' + url);
    readerShowFailure('This page did not load', why, String(url || ''));
  });
  readerWin.webContents.on('render-process-gone', function (e, details) {
    const why = 'the page\u2019s own process ended: ' + ((details && details.reason) || 'unknown');
    log('reader render-process-gone ' + JSON.stringify(details || {}));
    reason('reader', why);
    readerShowFailure('The page stopped running', why,
      (readerLast && readerLast.url) || String(readerWin.webContents.getURL() || ''));
  });
  readerWin.webContents.on('will-navigate', function (evt, url) {
    /* only Rook's own pages are steered: a platform page navigates the way it wants, sign-in forms
       and all, and this handler never stands between him and the page he is on */
    if (!readerOnOwnPage) return;
    evt.preventDefault();
    readerGo(url);
  });
  readerWin.on('closed', function () {
    readerWin = null;
    readerOnOwnPage = true;
    readerLast = null;
  });
  const shown = await readerShowStart('');
  if (!shown || shown.ok !== true) {
    const why = 'The window opened, but its own start page did not load: ' +
      ((shown && shown.why) || 'no reason was given');
    log('reader:open: ' + why);
    reason('reader', why);
    return { ok: false, why: why };
  }
  log('the reader window opened on its own start page \u00b7 partition ' + readerPartition());
  setTimeout(function () { readerGuard(1); }, 5000);
  return { ok: true, reused: false };
}

ipcMain.handle('reader:open', function (evt, payload) { return openReaderWindow(payload); });

ipcMain.handle('reader:navigate', async function (evt, payload) {
  payload = payload || {};
  return readerGo(payload.url, payload.do || 'goto');
});

async function readerRead(chosenPlatform) {
  /* a handler that rejects is a handler that says nothing: every way out of here is a sentence */
  try {
    return await readerReadInner(chosenPlatform);
  } catch (e) {
    const why = 'The page could not be read: ' + ((e && e.message) || e);
    log('reader:read: ' + why);
    reason('reader', why);
    return { ok: false, why: why };
  }
}

async function readerReadInner(chosenPlatform) {
  if (!readerWin || readerWin.isDestroyed()) return { ok: false, why: 'The reader window is not open.' };
  const url = String(readerWin.webContents.getURL() || '');
  if (!url || url.indexOf('data:') === 0) {
    /* Rook's own page is not a page to read: saying so costs nothing and files no gap */
    return { ok: false, why: 'The reader window is on Rook\u2019s own page, not on a platform page. ' +
      'Open a platform in that window and sign in first.' };
  }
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
  let posts = [];
  try {
    posts = await readerWin.webContents.executeJavaScript('(' + readPostsInPage.toString() + ')()');
  } catch (e) { posts = []; }
  const parsed = await bridge.call('reader', { action: 'read-page', platform: target.platform,
    view: target.view, url: url, text: text }, 60000);
  if (!parsed || parsed.ok === false) {
    await bridge.call('reader', { action: 'record', platform: target.platform, view: target.view, url: url,
      gaps: (parsed && parsed.gaps) || [], stopped: parsed && parsed.stopped ? { saw: parsed.saw } : null }, 60000);
    return { ok: false, why: (parsed && parsed.gaps && parsed.gaps[0] && parsed.gaps[0].said) || 'The page could not be read.',
      stopped: !!(parsed && parsed.stopped) };
  }
  const rec = await bridge.call('reader', { action: 'record', platform: target.platform, view: target.view,
    url: url, numbers: parsed.numbers || [], posts: posts, gaps: parsed.gaps || [] }, 60000);
  return { ok: true, read: rec && rec.read, numbers: parsed.numbers || [], posts: posts,
    gaps: parsed.gaps || [], platform: target.platform, view: target.view, says: target.says };
}


/* --------------------------------------------------------------- the material, read in his browser
   He looks something up in the browser Rook already has, and what it read goes into the store with
   its source. Three steps and no more: the site's robots.txt is asked first, the reader window is
   opened or reused and pointed at the page, and the page's own text is read out of it and sent to the
   core, which stores it with the address and the date. Nothing is typed into the page and nothing is
   signed in with this path: it reads, and that is all it does. */
ipcMain.handle('sources:read-page', async function (evt, payload) {
  const p = payload || {};
  const url = String(p.url || '').trim();
  if (!/^https?:\/\//i.test(url)) return { ok: false, why: 'A page to read is an http or https address.' };
  let robots = '';
  try {
    robots = await robotsAllows(url);
    if (robots !== 'allowed') {
      return { ok: false, why: 'robots.txt says this page may not be read: ' + robots };
    }
  } catch (e) {
    return { ok: false, why: 'robots.txt could not be read, so the page was not read: ' +
      ((e && e.message) || e) };
  }
  const opened = await openReaderWindow({ do: 'read a page' });
  if (!opened || !opened.ok) return { ok: false, why: (opened && opened.why) || 'the reader window is not open' };
  const went = await readerGo(url, 'goto');
  if (!went || went.ok === false) return { ok: false, why: (went && went.why) || 'the page did not open' };
  let text = '';
  let title = '';
  try {
    title = String(await readerWin.webContents.executeJavaScript('document.title || ""'));
    text = String(await readerWin.webContents.executeJavaScript(
      'document.body ? document.body.innerText : ""'));
  } catch (e) {
    return { ok: false, why: 'the page was open but its text could not be read: ' + ((e && e.message) || e) };
  }
  try {
    const got = await bridge.call('api', { route: 'sources', body: {
      action: 'from-reader', url: url, title: title, text: text, robots: 'allowed' } }, 60000);
    return got || { ok: false, why: 'the core did not answer' };
  } catch (e) {
    return { ok: false, why: 'the core did not answer, so nothing was stored: ' + ((e && e.message) || e) };
  }
});

/* The site's own rule, asked before the page is read: one request for robots.txt and nothing else. */
function robotsAllows(url) {
  return new Promise(function (resolve, reject) {
    const u = new URL(url);
    const req = net.request({ method: 'GET', url: u.origin + '/robots.txt' });
    let body = '';
    let code = 0;
    req.on('response', function (res) {
      code = res.statusCode;
      res.on('data', function (chunk) { body += chunk.toString(); });
      res.on('end', function () {
        if (code >= 400) return resolve('allowed');
        let agent = null;
        let disallowed = false;
        body.split('\n').forEach(function (line) {
          const l = line.split('#')[0].trim();
          if (!l || l.indexOf(':') < 0) return;
          const k = l.slice(0, l.indexOf(':')).trim().toLowerCase();
          const v = l.slice(l.indexOf(':') + 1).trim();
          if (k === 'user-agent') agent = v.toLowerCase();
          else if (k === 'disallow' && (agent === '*' || agent === 'rook') && v &&
                   (u.pathname || '/').indexOf(v) === 0) disallowed = true;
        });
        resolve(disallowed ? 'Disallow: ' + u.pathname : 'allowed');
      });
    });
    req.on('error', reject);
    req.end();
  });
}

/* The model path, ready and not on a screen: it costs his money, so it needs a key from the vault, a
   model he named and an explicit yes. Nothing calls it today. */
ipcMain.handle('model:run', async function (evt, payload) {
  const p = payload || {};
  if (!p.model) return { ok: false, why: 'No model was named, so nothing was sent and nothing billed.' };
  if (!p.spend) return { ok: false, why: 'Nothing was sent: a run needs an explicit yes, and it states '
    + 'its cost before it bills.' };
  let key = '';
  try {
    const held = await vault.get('model');
    if (held && held.ok) key = held.password;
  } catch (e) {
    return { ok: false, why: 'the vault could not be read: ' + ((e && e.message) || e) };
  }
  if (!key) return { ok: false, why: 'No key is in the Windows vault under Rook:model, so no model was '
    + 'reached and nothing was checked.' };
  if (!bridge) startCore();
  try {
    return { ok: true, result: await bridge.call('model-run', Object.assign({}, p, { key: key }), 300000) };
  } catch (e) {
    return { ok: false, why: 'the core did not answer: ' + ((e && e.message) || e) };
  }
});

/* What a post looks like on the page: the link that opens it, the words around it, and the picture.
   Read only - nothing here clicks, types, likes or sends, and the page is his own list of his own
   posts. It runs inside the page, so it is written as a function and sent as its own text. */
function readPostsInPage() {
  const out = [];
  const seen = {};
  const links = Array.prototype.slice.call(document.querySelectorAll('a[href]'));
  links.forEach(function (a) {
    const h = a.getAttribute('href') || '';
    if (!/\/(p|reel|reels|posts|status|video)\//.test(h)) return;
    const url = h.indexOf('http') === 0 ? h : (location.origin + h);
    if (seen[url]) return;
    let box = a;
    for (let i = 0; i < 4 && box.parentElement; i++) {
      box = box.parentElement;
      if ((box.innerText || '').length > 80) break;
    }
    const text = String(box.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 1200);
    if (!text) return;
    const imgs = Array.prototype.slice.call(box.querySelectorAll('img')).filter(function (im) {
      const r = im.getBoundingClientRect();
      return r.width >= 120 && r.height >= 120;
    });
    imgs.sort(function (x, y) { return (y.naturalWidth || 0) - (x.naturalWidth || 0); });
    seen[url] = 1;
    out.push({ url: url, text: text, image: imgs[0] ? (imgs[0].currentSrc || imgs[0].src || '') : '' });
  });
  return out.slice(0, 24);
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
      police: function (action, payload) {
        return bridge.call('police', Object.assign({ action: action }, payload || {}), 60000);
      },
      notify: tellAlerts,
      notifyMissed: tellMissedDays,
      log: log
    });
  } catch (e) {
    log('monitor tick failed: ' + ((e && e.message) || e));
  }
}

/* One alert per post, as the core composed it: the picture the reader kept, the rule by its id, the
   chapter and the version it was checked against. It resolves true only when the system says it was
   shown, so an alert the machine dropped stays waiting instead of counting as told. */
function tellAlerts(alerts) {
  return new Promise(function (resolve) {
    if (!Notification.isSupported()) { resolve(false); return; }
    let shown = 0;
    let settled = false;
    const done = function () {
      if (settled) return;
      settled = true;
      resolve(shown > 0);
    };
    (alerts || []).forEach(function (a) {
      const rules = (a.rules || []).map(function (r) {
        return r.rule + ' · ' + (r.words || '') + ' · ' + r.chapter + ' v' + r.version;
      }).join('\n');
      try {
        const n = new Notification({
          title: 'Rook: a post breaks ' + ((a.rules || []).length === 1 ? 'a rule' : 'rules') +
                 ' of the brand',
          body: (a.platform || 'a post') + (a.url ? ' · ' + a.url : '') + '\n' + rules,
          silent: false
        });
        n.on('show', function () { shown += 1; done(); });
        n.on('failed', function () { done(); });
        n.show();
      } catch (e) {
        log('an alert could not be shown: ' + ((e && e.message) || e));
      }
    });
    setTimeout(done, 5000);
  });
}

/* A planned publishing day that passed with nothing published: one line, the day and its date. */
function tellMissedDays(days) {
  return new Promise(function (resolve) {
    if (!Notification.isSupported() || !(days || []).length) { resolve(false); return; }
    let shown = 0;
    let settled = false;
    const done = function () { if (!settled) { settled = true; resolve(shown > 0); } };
    (days || []).forEach(function (d) {
      try {
        const n = new Notification({
          title: 'Rook: nothing was published',
          body: d.day + ', ' + d.date + ': it is a day you publish on, and nothing went out.',
          silent: false
        });
        n.on('show', function () { shown += 1; done(); });
        n.on('failed', function () { done(); });
        n.show();
      } catch (e) {
        log('a missed day could not be shown: ' + ((e && e.message) || e));
      }
    });
    setTimeout(done, 5000);
  });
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

/* ------------------------------------------------------------------ the connection and the run */

const connections = connect.makeStore(USER_DIR, safeStorage);

ipcMain.handle('connection:list', function () {
  /* what the screen gets: the name, the provider, the address and the model. Never the key. */
  return { ok: true, connections: connections.list() };
});

ipcMain.handle('connection:save', async function (evt, payload) {
  const r = connections.save(payload || {});
  if (r.ok) {
    /* the key is tested the moment it is saved, with the cheapest call the provider has: a key that
       was revoked is the likeliest thing to be wrong, and he should never have to guess it */
    const conn = connections.get(r.connection.name);
    const key = connections.keyOf(r.connection.name);
    if (conn && key) {
      const check = await connect.checkKey(conn, key);
      connections.setCheck(conn.name, check);
      r.key_check = { ok: check.ok, said: check.said };
      log('connection checked: ' + conn.name + ' · ' + (check.ok ? 'the key works' : check.said));
    }
    /* the log says a connection was saved, and which one. It never says what the key is. */
    log('connection saved: ' + r.connection.name + ' · ' + r.connection.base_url +
        ' · ' + (r.connection.model || 'default model'));
  } else {
    log('connection not saved: ' + r.why);
  }
  return r;
});

ipcMain.handle('connection:remove', function (evt, name) {
  const r = connections.remove(String(name || ''));
  log('connection removed: ' + String(name || ''));
  return r;
});

ipcMain.handle('connection:check', async function (evt, name) {
  const conn = connections.get(String(name || ''));
  if (!conn) return { ok: false, said: 'There is no connection called ' + name + '.' };
  const key = connections.keyOf(conn.name);
  if (!key) return { ok: false, said: 'The key for this connection is not in the secret store. Paste it again.' };
  const check = await connect.checkKey(conn, key);
  connections.setCheck(conn.name, check);
  log('connection checked: ' + conn.name + ' · ' + (check.ok ? 'the key works' : check.said));
  return check;
});

ipcMain.handle('connection:models', async function (evt, name) {
  const conn = connections.get(String(name || ''));
  if (!conn) return { ok: false, why: 'There is no connection called ' + name + '.' };
  const key = connections.keyOf(conn.name);
  if (!key) return { ok: false, why: 'The key for this connection is not in the secret store.' };
  try {
    return { ok: true, models: await connect.models(conn, key) };
  } catch (e) {
    return { ok: false, why: String(e && e.message || e) };
  }
});

/* One button: the chain runs in order through the connection, keeps every answer, and stops at the
   first step whose answer is missing or malformed, naming it. The per-step prompts and boxes stay. */
/* One line per run, kept on disk: what it did, when, and the sentence it stopped with. A stop that
   is only a toast is gone the moment the screen redraws, and he is left guessing. */
const RUNS_FILE = path.join(USER_DIR, 'runs.jsonl');

function keepRun(out) {
  const row = { ts: new Date().toISOString(), connection: (out && out.connection) || '',
                ok: !!(out && out.ok),
                /* produced, not passed over: a step already answered is not a step this run wrote */
                done: ((out && out.done) || []).filter(function (x) { return !x.skipped; }).length,
                skipped: ((out && out.done) || []).filter(function (x) { return x.skipped; }).length,
                stopped: (out && out.stopped) || null };
  try {
    ensureDirs();
    fs.appendFileSync(RUNS_FILE, JSON.stringify(row) + '\n');
  } catch (e) { log('the run record could not be written: ' + e.message); }
  /* the log line carries the connection, the step and the sentence. Never the key. */
  log('chain run on ' + (row.connection || '(none)') + ': '
      + (row.ok ? 'finished ' + row.done + ' steps'
                : 'stopped at ' + ((row.stopped || {}).id || '?') + ' · ' + ((row.stopped || {}).why || '')));
  return Object.assign({}, out, { record: row });
}

function lastRun() {
  try {
    const all = fs.readFileSync(RUNS_FILE, 'utf8').split('\n').filter(Boolean);
    return all.length ? JSON.parse(all[all.length - 1]) : null;
  } catch (e) { return null; }
}

ipcMain.handle('chain:last-run', function () { return { ok: true, run: lastRun() }; });

/* what the run is doing right now, one step at a time, in Arabic: the step's own title, its number
   and how many there are. The screen polls this while the button is busy. */
let runProgress = null;
let runAbort = null;

ipcMain.handle('chain:progress', function () { return { ok: true, progress: runProgress }; });

/* one way to stop it: the request in flight is aborted, and the run stops where it stands */
ipcMain.handle('chain:cancel', function () {
  if (!runAbort) return { ok: false, why: 'There is no run to stop.' };
  try { runAbort.abort(); } catch (e) { /* already stopped */ }
  log('chain run stopped by the person at the screen');
  return { ok: true };
});

ipcMain.handle('chain:run', async function (evt, payload) {
  const name = String((payload && payload.connection) || '').trim();
  const conn = connections.get(name);
  if (!conn) return { ok: false, why: 'Pick a connection first: there is none called ' + (name || '(none)') + '.' };
  const key = connections.keyOf(name);
  if (!key) return { ok: false, why: 'The key for this connection is not in the secret store. Paste it again in Settings.' };
  const body = (payload && payload.body) || {};
  let chain = null;
  try {
    const res = await bridge.call('api', { route: 'layers', body: body }, 120000);
    chain = ((res || {}).result || res || {}).chain || null;
  } catch (e) {
    return { ok: false, why: 'The chain could not be read: ' + e.message };
  }
  if (!chain || !(chain.steps || []).length) return { ok: false, why: 'There is no chain for this piece.' };
  /* the prompts are read again before every step: a prompt written before the step above it ran
     cannot carry what it produced, and carrying it is the whole point of the chain */
  async function freshChain() {
    const res = await bridge.call('api', { route: 'layers', body: body }, 120000);
    return (((res || {}).result) || res || {}).chain || null;
  }
  const steps = chain.steps.map(function (x) {
    return { id: x.id, title: x.title, prompt: x.prompt, answer: x.answer, ready: x.ready,
             blocked_line: x.blocked_line };
  });
  /* the piece has to be about something before a step can write about it: that is a stop with its
     own sentence, not a provider failure dressed up as one */
  const pieceRes = await bridge.call('api', { route: 'piece-state', body: body }, 60000);
  const ready = connect.preflight(((((pieceRes || {}).result) || pieceRes || {}).piece) || {});
  if (!ready.ok) return keepRun({ connection: name, ok: false, done: [], stopped: ready.stopped });
  runProgress = { step: 0, of: steps.length, title: '' };
  runAbort = new AbortController();
  const out = await connect.run({
    connection: conn,
    onStep: function (step, at, total) {
      runProgress = { step: at, of: total, title: step.title || step.id };
    },
    ctx: { connection: name, model: conn.model },
    steps: steps,
    /* the chain is read again before every step, so the prompt sent carries what the step above it
       produced: connect.run takes the step from the fresh chain, not from this first snapshot */
    readChain: freshChain,
    total: steps.length,
    askStep: async function (step) {
      if (!step.ready) {
        /* nothing is skipped and nothing runs on an assumption: a step whose preparation is not there
           stops the run with the chain's own sentence */
        const e = new Error(step.blocked_line || 'This step is waiting for the one before it.');
        e.kind = 'blocked';
        throw e;
      }
      return connect.ask(conn, key, step.prompt, { signal: runAbort ? runAbort.signal : undefined,
                                                   timeoutMs: 120000 });
    },
    check: function (step, text) {
      /* a step that asks him a question is not a step that produced the piece: the run stops rather
         than keeping it as an answer */
      const t = String(text || '').trim();
      if (!t) return { ok: false, why: 'The provider returned nothing for this step.' };
      if (/\?\s*$/.test(t)) return { ok: false, why: 'The answer is a question back, not the content of this step.' };
      return { ok: true };
    },
    save: async function (step, text) {
      try {
        const r = await bridge.call('api', { route: 'piece-state',
                                             body: Object.assign({ action: 'answer', layer: step.id, text: text }, body) },
                                    60000);
        const res = (r || {}).result || r || {};
        return res && res.piece ? { ok: true } : { ok: false, why: (res && res.why) || 'The answer was not kept.' };
      } catch (e) {
        return { ok: false, why: 'The answer could not be kept: ' + e.message };
      }
    }
  });
  runProgress = null;
  runAbort = null;
  return keepRun(Object.assign({ connection: name }, out));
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
    await job('market', async function () {
      /* the market read: no window, no browser, no account. This is the job that produces something
         while he is not at the machine, which is the whole point of the feet. */
      const m = await bridge.call('marsad', { action: 'read' }, 180000);
      return (m && m.line) || 'the market read produced nothing, and claimed nothing';
    });
    await job('selfdev', async function () {
      /* a change of Rook's own code, only when the mode says so: the gate runs either way, and a
         change that fails it is refused here rather than put in */
      const mode = String(settings().selfdev_mode || selfdev.DEFAULT_MODE);
      const q = selfdev.nextProposal(DATA_DIR);
      if (!q) return 'no change is waiting';
      if (mode !== 'apply') return 'a change is waiting for the gate: ' + String(q.why || '').slice(0, 120);
      const r = selfdev.apply(q, { dataDir: DATA_DIR, resourcesDir: path.join(process.resourcesPath || ''),
                                   exePath: app.getPath('exe'), log: log });
      return r && r.ok ? 'a change passed the gate and is being put in'
                       : ('a change was refused: ' + String((r && r.why) || '').slice(0, 140));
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
  /* the feed is the source and the folder is the fallback: both are read on every check, whatever
     folder is set, so a folder can never hide a newer build on the feed */
  const res = await updater.check({ current: app.getVersion(), folder: folder,
                                    repo: process.env.ROOK_UPDATE_REPO || updater.DEFAULT_REPO,
                                    api: process.env.ROOK_UPDATE_API || '' });
  const last = Object.assign({ at: new Date().toISOString() }, res, {
    source: res.source || (folder ? 'folder' : 'feed')
  });
  s.update_last = { at: last.at, ok: !!last.ok, code: last.code || '',
                    feed: last.feed || 'github.com/' + updater.DEFAULT_REPO,
                    folder: folder, version: (last.update && last.update.version) || '',
                    source: last.source || '', error: last.error || '', advice: last.advice || '',
                    read_at: last.read_at || last.at, sources: last.sources || null };
  writeJson(SETTINGS_FILE, s);
  return last;
});

/* One press. Until 2.6.12 the card had a check button and an install button, and nothing happened
   unless both were pressed in the right order: he pressed the first and could not find the second.
   This is the whole update in one call - check, download, verify, unpack, verify again, swap - and
   the answer names the step it stopped at when it stops. */
ipcMain.handle('update:run', async function () {
  const s = settings();
  const folder = s.update_dir || '';
  const resourcesDir = path.join(process.resourcesPath || '');
  const step = function (name, extra) {
    updater.writeProgress(resourcesDir, name, extra || '');
    return { step: name };
  };
  step('check', 'looking for a newer version');
  const chk = await updater.check({ current: app.getVersion(), folder: folder,
                                    repo: process.env.ROOK_UPDATE_REPO || updater.DEFAULT_REPO,
                                    api: process.env.ROOK_UPDATE_API || '' });
  if (!chk || !chk.ok) {
    updater.clearProgress(resourcesDir);
    return { ok: false, step: 'check', error: (chk && chk.error) || 'The check did not answer.',
             advice: (chk && chk.advice) || '' };
  }
  if (!chk.update) { updater.clearProgress(resourcesDir); return { ok: true, update: null, step: 'check' }; }
  step('download', 'downloading ' + chk.update.version);
  const dl = await updater.download(chk.update, {});
  if (!dl || !dl.ok) {
    updater.writeProgress(resourcesDir, 'fail', 'the download failed');
    return { ok: false, step: 'download', error: (dl && dl.error) || 'The download failed.' };
  }
  step('extract', 'unpacking');
  const ex = await updater.extract(dl.file);
  if (!ex || !ex.ok) {
    updater.writeProgress(resourcesDir, 'fail', 'the unpacking failed');
    return { ok: false, step: 'extract', error: (ex && ex.error) || 'The download could not be unpacked.' };
  }
  const appDir = updater.findAppDir(ex.dir);
  step('verify', 'checking the new files');
  const v = updater.verifyTree(appDir, chk.update.version);
  if (!v || !v.ok) {
    updater.writeProgress(resourcesDir, 'fail', 'the new files did not check out');
    return { ok: false, step: 'verify', error: (v && v.error) || 'The new files do not hold together.' };
  }
  step('apply', 'putting the new version in place');
  const res = await updater.apply({ resourcesDir: resourcesDir, exePath: app.getPath('exe'),
                                    newAppDir: appDir, appPid: process.pid });
  if (!res || !res.ok) {
    updater.writeProgress(resourcesDir, 'fail', 'the swap could not start');
    return { ok: false, step: 'apply', error: (res && res.error) || 'The swap could not be started.',
             code: (res && res.code) || '' };
  }
  /* The core is a real program living inside the folder the helper is about to rename. app.exit
     skips before-quit, so this is the only place it can be stopped - and it is waited for, not
     asked. This one line is the fix for what he lived through tonight. */
  const stopped = bridge ? await bridge.stopAndWait(6000) : { stopped: true, why: 'no core was running' };
  log('update: the core before the swap: ' + JSON.stringify(stopped));
  isQuitting = true;
  setTimeout(function () { app.exit(0); }, 600);
  return { ok: true, step: 'restart', version: chk.update.version, core: stopped };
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
    newAppDir: (payload && payload.appDir) || '',
    appPid: process.pid
  });
  /* the helper waits for this process to end before it replaces the files: closing to the
     tray would leave it waiting for an app that never goes away.
     app.exit, not app.quit: quit asks the window and tray handlers first, and anything of ours
     that holds on keeps Rook.exe alive, which is the helper waiting again. exit ends this process
     and nothing else, and the helper restarts Rook when the files are in place. */
  if (res && res.ok) {
    /* the same rule as the one press: the core is stopped and waited for, because it lives inside
       the folder the helper is about to move */
    const stopped = bridge ? await bridge.stopAndWait(6000) : { stopped: true };
    log('update: the core before the swap: ' + JSON.stringify(stopped));
    log('update: the swap helper started; Rook is ending so the files can be replaced');
    isQuitting = true;
    setTimeout(function () { app.exit(0); }, 600);
  }
  return res;
});

ipcMain.handle('update:status', function () {
  const res = path.join(process.resourcesPath || '');
  const st = settings();
  /* reading the outcome does not delete it: it stays until he has seen it and dismissed it, so a
     restart he did not watch still has an answer waiting for him on the next one */
  return { ok: true, status: updater.readStatus(res), version: app.getVersion(),
           pending: updater.swapPending(res), progress: updater.readProgress(res),
           folder: st.update_dir || '', feed: 'github.com/' + updater.DEFAULT_REPO,
           kept: updater.keptFolder(res),
           last_check: st.update_last || null };
});

ipcMain.handle('update:clear-status', function () {
  updater.clearStatus(path.join(process.resourcesPath || ''));
  return { ok: true };
});

ipcMain.handle('update:set-folder', function (evt, folder) {
  const s = settings();
  s.update_dir = String(folder || '');
  writeJson(SETTINGS_FILE, s);
  return { ok: true, update_dir: s.update_dir };
});

ipcMain.handle('selfdev:status', function () {
  return { ok: true, status: selfdev.status({
    dataDir: DATA_DIR, resourcesDir: path.join(process.resourcesPath || ''),
    mode: String(settings().selfdev_mode || selfdev.DEFAULT_MODE) }) };
});

ipcMain.handle('selfdev:set', function (evt, payload) {
  const mode = String((payload && payload.mode) || '');
  if (['off', 'propose', 'apply'].indexOf(mode) < 0) {
    return { ok: false, error: 'A mode is one of: off, propose, apply.' };
  }
  const s = settings();
  s.selfdev_mode = mode;
  writeJson(SETTINGS_FILE, s);
  log('selfdev: the mode is ' + mode);
  return { ok: true, mode: mode };
});

/* ------------------------------------------------------------------ the check that runs by itself

   Until 2.6.11 Rook only looked for an update when he pressed the button, which is why it read as
   dead beside Rakza: nothing in app.whenReady ever asked. Now it asks once, at launch, in the
   background. Three rules, and they are the whole feature:
     - it opens nothing: no window, no dialog, no page. The line goes where he already is.
     - it never blocks the start: it waits six seconds, and the app is up before it runs.
     - it is quiet. One line when there is something newer, said once for that version; nothing at
       all when there is nothing; and silence when the check cannot answer, because a network error
       printed at every launch is noise, not news. */

let launchCheckTimer = null;

function checkUpdateOnLaunch() {
  const s = settings();
  if (s.update_check_on_launch === false) return;
  if (launchCheckTimer) clearTimeout(launchCheckTimer);
  launchCheckTimer = setTimeout(async function () {
    try {
      const folder = s.update_dir || '';
      const res = await updater.check({ current: app.getVersion(), folder: folder,
                                        repo: process.env.ROOK_UPDATE_REPO || updater.DEFAULT_REPO,
                                        api: process.env.ROOK_UPDATE_API || '' });
      if (!res || !res.ok || !res.update) { log('update on launch: nothing newer, and nothing said'); return; }
      const v = String(res.update.version || '');
      if (!v || s.update_seen === v) { log('update on launch: ' + v + ' was already said'); return; }
      s.update_seen = v;
      s.update_last = { at: new Date().toISOString(), ok: true, version: v,
                        source: res.source || (folder ? 'folder' : 'feed'),
                        feed: res.feed || 'github.com/' + updater.DEFAULT_REPO, folder: folder,
                        read_at: res.read_at || '', sources: res.sources || null };
      writeJson(SETTINGS_FILE, s);
      const line = 'Version ' + v + ' is out. Setup → Update installs it.';
      toastToWindow(line);
      try { if (tray) tray.setToolTip('Rook — version ' + v + ' is out'); } catch (e) {}
      log('update on launch: ' + line);
    } catch (e) {
      log('update on launch: no answer (' + ((e && e.message) || e) + ')');
    }
  }, 6000);
}

/* The first start after a change Rook made to itself: if the core cannot answer its own check, the
   build that worked is put back and the app comes up on it. This runs after the app is up, never
   before: a guard that blocks the start is a worse fault than the one it guards against. */
async function selfdevGuard() {
  try {
    const res = await selfdev.afterStart({
      resourcesDir: path.join(process.resourcesPath || ''),
      dataDir: DATA_DIR,
      log: log,
      ask: async function () {
        if (!bridge) return { ok: false, summary: 'the core is not running' };
        return await bridge.call('self-check', {}, 300000);
      },
      relaunch: function () { app.relaunch(); app.exit(0); }
    });
    if (res && res.checked) log('selfdev guard: kept=' + !!res.kept);
  } catch (e) {
    log('selfdev guard failed: ' + ((e && e.message) || e));
  }
}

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
    /* a swap that started and never finished: put the kept folder back before the core is started
       on whatever is there */
    try {
      const rec = updater.startupRecovery(path.join(process.resourcesPath || ''));
      if (rec && rec.found) log('update recovery: ' + JSON.stringify(rec));
    } catch (e) { log('update recovery failed: ' + ((e && e.message) || e)); }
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
    checkUpdateOnLaunch();
    setTimeout(function () { selfdevGuard(); }, 12000);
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
