'use strict';
/* Rook's own tests. Each one starts the app and drives it the way a person does.
   Run: node tests/run.js  (needs a display; the runner uses Xvfb)  */
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');
const { boot, makeAppDir, makeHome, ROOT } = require('./harness');

const FIXTURE = process.env.ROOK_TEST_FIXTURE || path.join(__dirname, 'fixture');
const cases = [];
function test(name, fn) { cases.push({ name: name, fn: fn }); }

/* 1 — a renderer that cannot draw its interface must say so, not show a blank window */
test('main.js: a renderer that draws nothing gets a sentence, not a blank window', async function () {
  const app = await boot({
    mutate: function (dir) {
      fs.writeFileSync(path.join(dir, 'ui', 'app.js'), 'throw new Error("the interface script broke");\n');
    }
  });
  try {
    const text = await app.waitFor(
      '(document.body && document.body.innerText.indexOf("interface stayed empty") >= 0) ? document.body.innerText : ""', 14000);
    if (!text) throw new Error('no sentence about the empty interface. The window said: ' +
      JSON.stringify((await app.js('document.body.innerText')).slice(0, 300)));
  } finally { app.close(); }
});

/* 2 — a core that cannot start must produce a sentence and a usable screen */
test('bridge.js: a core that cannot start leaves a sentence and a working screen', async function () {
  const app = await boot({
    mutate: function (dir) {
      const core = path.join(dir, 'core');
      fs.unlinkSync(core);
      fs.mkdirSync(core);            // the core is gone
    }
  });
  try {
    const said = await app.waitFor(
      '(function(){var t=document.body?document.body.innerText:"";' +
      'return t.indexOf("core") >= 0 && document.querySelectorAll(".step").length >= 5 ? t : "";})()', 14000);
    if (!said) throw new Error('the screen did not name the core and keep its steps. It said: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(0, 300)));
  } finally { app.close(); }
});

/* 2b — the failure his machine will actually produce: an interpreter that starts and dies */
test('bridge.js: a core that starts and then dies leaves a sentence, not a blank window', async function () {
  const app = await boot({
    mutate: function (dir) {
      const core = path.join(dir, 'core');
      fs.unlinkSync(core);
      fs.mkdirSync(core);
      fs.writeFileSync(path.join(core, 'rook_core.py'), 'import sys\nsys.exit(3)\n');
    }
  });
  try {
    const said = await app.waitFor(
      '(function(){var t=document.body?document.body.innerText:"";' +
      'return (t.indexOf("could not start its core") >= 0 || t.indexOf("core stopped") >= 0) &&' +
      ' document.querySelectorAll(".step").length >= 5 ? t : "";})()', 20000);
    if (!said) throw new Error('the screen did not say the core stopped. It said: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(0, 300)));
    const core = await app.js('window.rook.call("state",{}).then(function(r){return JSON.stringify({ok:r.ok,err:String(r.error||"")});})');
    const got = JSON.parse(core);
    if (got.ok) throw new Error('a core that died was reported as answering');
    if (!/stopped|core/i.test(got.err)) throw new Error('the failure does not name the core: ' + JSON.stringify(got.err));
  } finally { app.close(); }
});

/* 3 — the year he typed must survive a save */
test('ui/app.js: the year and the month theme are saved, not overwritten with nothing', async function () {
  const seed = fs.mkdtempSync(path.join(require('os').tmpdir(), 'rook-seed-'));
  for (const f of fs.readdirSync(FIXTURE)) fs.copyFileSync(path.join(FIXTURE, f), path.join(seed, f));
  const cfgFile = path.join(seed, 'settings.json');
  const cfg = fs.existsSync(cfgFile) ? JSON.parse(fs.readFileSync(cfgFile, 'utf8')) : {};
  cfg.anchor = 'the year I stop guessing';
  const mkey = new Date().toISOString().slice(0, 7);
  cfg.months = Object.assign({}, cfg.months || {}, { [mkey]: { theme: 'the month I test the offer', topics: [] } });
  fs.writeFileSync(cfgFile, JSON.stringify(cfg, null, 2));
  const app = await boot({ fixture: seed });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 20000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Plan"){s[i].click();return 1;}}return 0;})()');
    /* the year is already in his record when the app opens; he presses Save without touching
       the field, and the save must not wipe what is stored */
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Plan"){s[i].click();return 1;}}return 0;})()');
    const has = await app.waitFor('!!document.getElementById("mAnchor")', 8000);
    if (!has) throw new Error('the plan screen has no year field');
    const shown = await app.js('document.getElementById("mAnchor").value');
    if (shown !== 'the year I stop guessing') throw new Error('the field shows ' + JSON.stringify(shown) + ' instead of the year he saved');
    await app.js('(function(){var b=Array.from(document.querySelectorAll("button")).find(function(x){return /Save the month/.test(x.textContent);});b.click();return 1;})()');
    await new Promise(function (r) { setTimeout(r, 2500); });
    const st = await app.js('window.rook.call("state",{}).then(function(r){return JSON.stringify({anchor:(r.result||{}).anchor,theme:((r.result||{}).month||{}).theme});})');
    const got = JSON.parse(st);
    if (got.anchor !== 'the year I stop guessing') throw new Error('the year came back as ' + JSON.stringify(got.anchor));
    if (got.theme !== 'the month I test the offer') throw new Error('the theme came back as ' + JSON.stringify(got.theme));
  } finally { app.close(); }
});

/* 4 — picking a topic keeps the topic */
test('ui/app.js + rooklib: a topic chip keeps the topic it names', async function () {
  const app = await boot({ fixture: FIXTURE });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 20000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Plan"){s[i].click();return 1;}}return 0;})()');
    const has = await app.waitFor('document.querySelectorAll(".chip").length > 0', 8000);
    if (!has) throw new Error('the plan screen shows no topic chips');
    const label = await app.js('document.querySelectorAll(".chip")[0].textContent');
    await app.js('document.querySelectorAll(".chip")[0].click();1');
    await new Promise(function (r) { setTimeout(r, 2500); });
    const st = JSON.parse(await app.js('window.rook.call("state",{}).then(function(r){var m=(r.result||{}).month||{};return JSON.stringify({n:(m.topics||[]).length,first:((m.topics||[])[0]||{}).title||""});})'));
    if (st.n !== 1) throw new Error('after one pick the month holds ' + st.n + ' topics');
    if (st.first !== label) throw new Error('the topic came back as ' + JSON.stringify(st.first) + ' instead of ' + JSON.stringify(label));
  } finally { app.close(); }
});

/* 6 — a swap helper that cannot start is a failure, not a promise */
test('updater.js: a swap helper that cannot start says so instead of reporting success', function () {
  /* run in its own process: before the fix the missing helper raised an unhandled error event
     and took the whole process down, so this test would otherwise end the suite */
  const script = [
    'const fs=require("fs"),os=require("os"),path=require("path");',
    'const u=require(' + JSON.stringify(path.join(ROOT, 'updater.js')) + ');',
    'const base=fs.mkdtempSync(path.join(os.tmpdir(),"rook-swap-"));',
    'const res=path.join(base,"resources");',
    'fs.mkdirSync(path.join(res,"app"),{recursive:true});',
    'fs.writeFileSync(path.join(res,"app","package.json"),"{}");',
    'const fresh=path.join(base,"new-app"); fs.mkdirSync(fresh);',
    'fs.writeFileSync(path.join(fresh,"main.js"),"// new build");',
    'Promise.resolve(u.apply({resourcesDir:res,exePath:"/nonexistent/Rook.exe",newAppDir:fresh})).then(function(out){',
    '  if(out && out.ok){console.error("a helper that never started was reported as started: "+JSON.stringify(out));process.exit(1);}',
    '  if(!/swap helper/i.test(String(out && out.error))){console.error("the failure does not name the helper: "+JSON.stringify(out));process.exit(1);}',
    '  console.log("refused: "+(out&&out.error));',
    '},function(e){console.error("apply threw: "+e.message);process.exit(1);});'
  ].join('\n');
  const r = spawnSync('node', ['-e', script], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error('the swap-helper check failed: ' + (r.stdout || '') + (r.stderr || ''));
});

/* 5 — a blank box is not a zero */
test('rooklib: a blank reading is not recorded as zero', function () {
  const py = path.join(__dirname, 'py', 'test_reading.py');
  const r = spawnSync('python3', [py], { encoding: 'utf8', env: Object.assign({}, process.env) });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});

/* 7 — the update source can be set from inside the app */
test('Setup: the update folder can be set from inside the app, and the check then finds the update', async function () {
  const os = require('os');
  const feed = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-feed-'));
  fs.writeFileSync(path.join(feed, 'Rook-App-9.9.9.zip'), 'not a real zip, only its name matters here');
  const app = await boot({ fixture: FIXTURE });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 20000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Setup"){s[i].click();return 1;}}return 0;})()');
    const hasButton = await app.waitFor('(function(){var t=document.body.innerText;return /Choose the update folder/.test(t);})()', 8000);
    if (!hasButton) throw new Error('the Setup screen has no way to set the update folder');
    const set = await app.js('window.rook.update.setFolder(' + JSON.stringify(feed) + ').then(function(r){return JSON.stringify(r);})');
    const setRes = JSON.parse(set);
    if (!setRes.ok || setRes.update_dir !== feed) throw new Error('the folder was not stored: ' + set);
    const chk = JSON.parse(await app.js('window.rook.update.check().then(function(r){return JSON.stringify({ok:r.ok,version:((r.update||{}).version)||"",code:r.code||""});})'));
    if (!chk.ok) throw new Error('the check against the chosen folder failed: ' + JSON.stringify(chk));
    if (chk.version !== '9.9.9') throw new Error('the check did not find the zip in the chosen folder: ' + JSON.stringify(chk));
  } finally { app.close(); }
});

/* 8 — a piece that breaks a rule must show the break on the gate, not an empty card */
test('ui/app.js: after logging a piece that breaks a rule, the gate names the break', async function () {
  const app = await boot({ fixture: FIXTURE });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 20000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Piece"){s[i].click();return 1;}}return 0;})()');
    await app.waitFor('document.querySelectorAll(".chip").length >= 2', 8000);
    await app.js('(function(){var c=document.querySelectorAll(".chip");c[0].click();return 1;})()');
    await new Promise(function (r) { setTimeout(r, 1200); });
    await app.js('(function(){var c=document.querySelectorAll(".chip");c[1].click();return 1;})()');
    await new Promise(function (r) { setTimeout(r, 1200); });
    const typed = await app.js('(function(){var t=document.getElementById("pWords");if(!t)return 0;t.value="كلام كتير عن الحلم";return 1;})()');
    if (!typed) throw new Error('the piece screen has no words box');
    await app.js('(function(){var b=Array.from(document.querySelectorAll("button")).find(function(x){return /^Log it$/.test(x.textContent.trim());});b.click();return 1;})()');
    /* the toast says it too, so the check is on the gate card's own rows, not on the page text */
    const rows = await app.waitFor('(function(){var r=Array.from(document.querySelectorAll(".trow .role"));' +
      'return r.filter(function(e){return e.textContent.trim()==="outside the rules";}).length;})()', 12000);
    if (!rows) throw new Error('the gate card showed no break for a piece with a banned word. The page said: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(0, 400)));
  } finally { app.close(); }
});

/* 12 — the decision log holds decisions, not every call to today */
test('rook_core: today does not fill the decision log with cards that decided nothing', function () {
  const py = path.join(__dirname, 'py', 'test_decision_log.py');
  const r = spawnSync('python3', [py], { encoding: 'utf8', env: Object.assign({}, process.env) });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});

/* 9 and 10 — a complete report page passes L9, and no backup lands in the app folder */
test('rooklib: a complete report page passes L9 and the second backup stays out of the app folder', function () {
  const py = path.join(__dirname, 'py', 'test_gate_and_backup.py');
  const r = spawnSync('python3', [py], { encoding: 'utf8', env: Object.assign({}, process.env) });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});

/* 11 — a piece logged through the screen can then be read, and the reading carries a platform.
   This is the case the earlier version of this test missed: it never pressed Record the reading. */
test('Piece then Judgment: a piece logged through the screen can be read, and the reading has a platform', async function () {
  const app = await boot({ fixture: FIXTURE });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 20000);
    const goTo = async function (name) {
      await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()===' + JSON.stringify(name) + '){s[i].click();return 1;}}return 0;})()');
      await new Promise(function (r) { setTimeout(r, 1200); });
    };
    await goTo('Piece');
    await app.waitFor('document.querySelectorAll(".chip").length >= 2', 10000);
    await app.js('document.querySelectorAll(".chip")[0].click();1');
    await new Promise(function (r) { setTimeout(r, 1200); });
    const topicLabel = await app.js('document.querySelectorAll(".chip")[1].textContent.trim()');
    await app.js('document.querySelectorAll(".chip")[1].click();1');
    await new Promise(function (r) { setTimeout(r, 1200); });
    await app.js('(function(){var c=Array.from(document.querySelectorAll(".chip")).find(function(x){return x.textContent.trim()==="Published";});if(c){c.click();return 1;}return 0;})()');
    await new Promise(function (r) { setTimeout(r, 800); });
    await app.js('(function(){var t=document.getElementById("pWords");t.value="كلام على الهدف";return 1;})()');
    await app.js('(function(){var b=Array.from(document.querySelectorAll("button")).find(function(x){return /^Log it$/.test(x.textContent.trim());});b.click();return 1;})()');
    await new Promise(function (r) { setTimeout(r, 2500); });

    /* the piece is in the record, and it carries the platform he picked on Today */
    let ev = fs.readFileSync(path.join(app.home.data, 'events.jsonl'), 'utf8').trim().split('\n').map(function (l) { return JSON.parse(l); });
    const logged = ev.filter(function (e) { return e.kind === 'piece' && e.published && e.platform; });
    if (!logged.length) throw new Error('the piece logged through the screen carries no platform: ' + JSON.stringify(ev.filter(function (e) { return e.kind === 'piece'; }).slice(-1)));
    const pid = logged[logged.length - 1].pid;

    await goTo('Judgment');
    const said = await app.waitFor('(function(){var n=document.getElementById("jrFiled");return n?n.textContent:"";})()', 12000);
    if (!said) throw new Error('the reading form does not say which platform the reading is filed under');
    if (/no platform/i.test(said)) throw new Error('the reading form says it has no platform for the piece: ' + JSON.stringify(said));
    const picked = await app.js('(function(){var s=document.getElementById("jrPid");if(!s)return 0;var o=Array.from(s.options).find(function(x){return x.value===' + JSON.stringify(pid) + ';});if(!o)return 0;s.value=o.value;s.dispatchEvent(new Event("change"));return 1;})()');
    if (!picked) throw new Error('the piece logged through the screen is not offered in the reading form');
    await new Promise(function (r) { setTimeout(r, 800); });
    await app.js('(function(){document.getElementById("jrReach").value="1500";document.getElementById("jrEng").value="40";' +
      'document.getElementById("jrSource").value="https://www.instagram.com/p/' + pid + '/";' +
      'document.getElementById("jrDate").value="2026-12-16";' +
      'var b=Array.from(document.querySelectorAll("button")).find(function(x){return /Record the reading/.test(x.textContent);});b.click();return 1;})()');
    await new Promise(function (r) { setTimeout(r, 3000); });
    ev = fs.readFileSync(path.join(app.home.data, 'events.jsonl'), 'utf8').trim().split('\n').map(function (l) { return JSON.parse(l); });
    const reads = ev.filter(function (e) { return e.kind === 'piece_reading' && e.pid === pid; });
    if (!reads.length) {
      const toastText = await app.js('(function(){var t=document.getElementById("toast");return t?t.textContent:"";})()');
      throw new Error('the reading was not written for the piece he logged. The page said: ' + JSON.stringify(toastText));
    }
    if (!reads[reads.length - 1].platform) throw new Error('the reading was written with no platform: ' + JSON.stringify(reads[reads.length - 1]));
    if (String(reads[reads.length - 1].reach) !== '1500') throw new Error('the reading came back with reach ' + JSON.stringify(reads[reads.length - 1].reach));
  } finally { app.close(); }
});

/* 13 — a record left in the 1.0.0 folder is brought in */
test('main/rooklib: a record in ~/Rakza is brought into the app\u2019s data folder', async function () {
  const home = makeHome();
  const old = path.join(home.home, 'Rakza');
  fs.mkdirSync(old);
  const line = JSON.stringify({ kind: 'piece', pid: 'old-1', platform: 'instagram', published: true, ts: '2026-11-01 10:00' });
  fs.writeFileSync(path.join(old, 'events.jsonl'), line + '\n');
  const app = await boot({ fixture: FIXTURE, home: home });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 20000);
    const moved = path.join(home.data, 'events.jsonl');
    if (!fs.existsSync(moved)) throw new Error('the record was not brought into ' + home.data);
    if (fs.readFileSync(moved, 'utf8').indexOf('old-1') < 0) throw new Error('the old record did not arrive whole');
    if (!fs.existsSync(path.join(old, 'MOVED-TO-ROOK.txt'))) throw new Error('the old folder was not marked as moved');
  } finally { app.close(); }
});

/* 14 — a run missed while the app was closed runs late, it is not skipped */
test('worker.js: a run missed while the app was closed runs late', async function () {
  const os = require('os');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-feet-'));
  const past = new Date(Date.now() - 3 * 3600 * 1000).toISOString();
  fs.writeFileSync(path.join(dir, 'worker.json'), JSON.stringify({ on: true, windowStart: '06:00', windowEnd: '09:00', nextRun: past, runs: 0 }));
  const lines = [];
  const w = require(path.join(ROOT, 'worker.js')).createWorker({
    dataDir: dir, log: function (m) { lines.push(m); }, runJobs: async function () { return ['one job']; }
  });
  w.start();
  const started = Date.now();
  while (Date.now() - started < 12000) {
    await new Promise(function (r) { setTimeout(r, 400); });
    if (w.status().runs >= 1) break;
  }
  const st = w.status();
  w.shutdown();
  if (st.runs < 1) throw new Error('the missed run never happened; the log said: ' + lines.join(' | '));
  if (!lines.some(function (l) { return /late/.test(l); })) throw new Error('the run was not reported as late: ' + lines.join(' | '));
});

/* 15 — every font the stylesheet loads is in the file check and on disk */
test('main.js: every font the stylesheet loads is checked and present', function () {
  const css = fs.readFileSync(path.join(ROOT, 'ui', 'app.css'), 'utf8');
  const loaded = Array.from(new Set((css.match(/fonts\/[A-Za-z0-9._-]+/g) || [])));
  if (!loaded.length) throw new Error('the stylesheet loads no font files');
  const main = fs.readFileSync(path.join(ROOT, 'main.js'), 'utf8');
  const block = /const UI_FILES = \[([\s\S]*?)\];/.exec(main);
  if (!block) throw new Error('main.js has no UI_FILES list');
  const listed = (block[1].match(/'[^']+'/g) || []).map(function (s) { return s.slice(1, -1); });
  loaded.forEach(function (f) {
    if (listed.indexOf(f) < 0) throw new Error('the stylesheet loads ' + f + ' and the file check does not list it');
    if (!fs.existsSync(path.join(ROOT, 'ui', f))) throw new Error('the stylesheet loads ' + f + ' and it is not in ui/');
  });
  listed.filter(function (f) { return f.indexOf('fonts/') === 0; }).forEach(function (f) {
    if (!fs.existsSync(path.join(ROOT, 'ui', f))) throw new Error('the file check lists ' + f + ' and it does not exist');
  });
});

/* ---------- runner ---------- */
(async function () {
  let bad = 0;
  const only = process.env.ROOK_TEST_ONLY || '';
  const list = only ? cases.filter(function (c) { return c.name.indexOf(only) >= 0; }) : cases;
  for (const c of list) {
    const t0 = Date.now();
    try {
      await c.fn();
      console.log('PASS  ' + c.name + '  (' + Math.round((Date.now() - t0) / 1000) + 's)');
    } catch (e) {
      bad++;
      console.log('FAIL  ' + c.name + '  (' + Math.round((Date.now() - t0) / 1000) + 's)');
      console.log('      ' + String(e && e.message || e).split('\n').join('\n      '));
    }
  }
  console.log(bad ? ('\n' + bad + ' of ' + list.length + ' failed') : ('\nall ' + list.length + ' passed'));
  process.exit(bad ? 1 : 0);
})();
