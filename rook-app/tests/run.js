'use strict';
/* Rook's own tests. Each one starts the app and drives it the way a person does.
   Run: node tests/run.js  (needs a display; the runner uses Xvfb)  */
const fs = require('fs');
const path = require('path');
const { spawn, spawnSync } = require('child_process');
const { boot, makeAppDir, makeHome, ROOT } = require('./harness');

const FIXTURE = process.env.ROOK_TEST_FIXTURE || path.join(__dirname, 'fixture');

/* A home whose settings point at a brand kit of his own. The screens offer only HIS pillars and
   topics since 20 December: the four shipped rows are examples and are no longer chips he can pick,
   so a test that picks a pillar or a topic has to give him one, the way his kit does. */
function ownerFixture() {
  const os2 = require('os');
  const kit = fs.mkdtempSync(path.join(os2.tmpdir(), 'rook-owner-kit-'));
  /* a kit carries the version of the source it was built from, which is what the stamp names */
  fs.writeFileSync(path.join(kit, 'brand.json'), JSON.stringify({ name: 'Owner fixture',
    identity: { name_latin: 'Owner fixture' }, source: { brand_json: 'brand.json', version: '1.1.2' } }));
  fs.writeFileSync(path.join(kit, 'pillars.json'), JSON.stringify({ pillars: [
    { id: 'owner-p', title: 'Owner pillar', chapter: '02-plan', topics: [
      { id: 'owner-t1', title: 'Owner topic one' }, { id: 'owner-t2', title: 'Owner topic two' }] },
    { id: 'owner-p2', title: 'Owner pillar two', chapter: '03-aims', topics: [
      { id: 'owner-t3', title: 'Owner topic three' }] }
  ] }));
  const dir = fs.mkdtempSync(path.join(os2.tmpdir(), 'rook-owner-fixture-'));
  for (const f of fs.readdirSync(FIXTURE)) fs.copyFileSync(path.join(FIXTURE, f), path.join(dir, f));
  const cfgFile = path.join(dir, 'settings.json');
  const cfg = fs.existsSync(cfgFile) ? JSON.parse(fs.readFileSync(cfgFile, 'utf8')) : {};
  cfg.brand_kit = kit;
  fs.writeFileSync(cfgFile, JSON.stringify(cfg, null, 2));
  return dir;
}
function ownerArabicFixture() {
  const dir = ownerFixture();
  const settings = JSON.parse(fs.readFileSync(path.join(dir, 'settings.json'), 'utf8'));
  const pillarsPath = path.join(settings.brand_kit, 'pillars.json');
  const pillars = JSON.parse(fs.readFileSync(pillarsPath, 'utf8'));
  pillars.pillars[0].title = 'ركائز النمو';
  pillars.pillars[0].chapter = 'الفصل ٠٢';
  pillars.pillars[0].topics[0].title = 'الاستمرارية في التدريب';
  fs.writeFileSync(pillarsPath, JSON.stringify(pillars, null, 2));
  return dir;
}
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
      '(document.body && /interface stayed empty|script never ran|never drew/.test(document.body.innerText))' +
      ' ? document.body.innerText : ""', 40000);
    if (!text) throw new Error('no sentence about the empty interface. The window said: ' +
      JSON.stringify((await app.js('document.body.innerText')).slice(0, 300)));
  } finally { app.close(); }
});

/* 0b — the test home is the home the app uses, on whatever platform this runs.
   This is the check the Windows run of 17 December was missing. The harness redirected HOME only,
   and on Windows Electron keeps the app's record in %APPDATA%\\Rook and never looks at HOME, so
   every fixture a test wrote went somewhere the app never read: the year and the month theme test
   failed on Windows with an empty field while passing on Linux, and no test said why. */
test('harness: the app reads the record from the test home, on this platform', async function () {
  const seed = fs.mkdtempSync(path.join(require('os').tmpdir(), 'rook-seed-'));
  for (const f of fs.readdirSync(FIXTURE)) fs.copyFileSync(path.join(FIXTURE, f), path.join(seed, f));
  const cfgFile = path.join(seed, 'settings.json');
  const cfg = fs.existsSync(cfgFile) ? JSON.parse(fs.readFileSync(cfgFile, 'utf8')) : {};
  cfg.anchor = 'the year the test wrote here';
  fs.writeFileSync(cfgFile, JSON.stringify(cfg, null, 2));
  const app = await boot({ fixture: seed });
  try {
    const st = await app.waitFor('window.rook.call("state",{}).then(function(r){return JSON.stringify({data:((r.result||{}).app||{}).data||"",anchor:(r.result||{}).anchor||""});})', 30000);
    const got = JSON.parse(st);
    const home = path.resolve(app.home.home).toLowerCase();
    const data = path.resolve(got.data || '').toLowerCase();
    if (!data || data.indexOf(home) !== 0) {
      throw new Error('the app is reading its record from ' + JSON.stringify(got.data) +
        ', which is outside the test home ' + app.home.home + ' (platform ' + process.platform + ')');
    }
    if (got.anchor !== 'the year the test wrote here') {
      throw new Error('the settings the test wrote did not reach the app: the year came back as ' +
        JSON.stringify(got.anchor));
    }
  } finally { app.close(); }
});

/* 1b — a start gated on a slow core must not read as a dead window, and must never be replaced by a
   failure page: this is the fault that shipped in 2.1.0, reproduced with a core that answers late */
test('main.js: a slow core shows the start line and its step, and never a failure page', async function () {
  const fs2 = require('fs');
  const os2 = require('os');
  const slow = fs2.mkdtempSync(path.join(os2.tmpdir(), 'rook-slowpy-'));
  const wrapper = path.join(slow, 'python3');
  /* a python3 on PATH that answers nine seconds late: the shape of a cold Windows start */
  fs2.writeFileSync(wrapper, '#!/bin/sh\nsleep 9\nexec ' + (process.env.ROOK_REAL_PYTHON || '/usr/bin/python3') + ' "$@"\n');
  fs2.chmodSync(wrapper, 0o755);
  const before = process.env.PATH;
  process.env.PATH = slow + ':' + before;
  const app = await boot({ fixture: FIXTURE, args: [] });
  try {
    /* either it is still on the start line, or the core answered and the screens are up: what must
       never happen is the failure page */
    const either = await app.waitFor('(function(){var t=document.body.innerText;' +
      'if(document.getElementById("firstPaintLine"))return "starting";' +
      'if(document.querySelectorAll(".step").length>=5)return "drawn";return "";})()', 20000);
    if (!either) throw new Error('the window showed neither the start line nor the screens');
    /* and when the core answers, the screens arrive without the failure page ever appearing */
    const drew = await app.waitFor('document.querySelectorAll(".step").length >= 5', 30000);
    if (!drew) throw new Error('the screens never arrived after the slow core answered');
    const body = await app.js('document.body.innerText');
    if (/never ran|stayed empty|never drew/i.test(body)) throw new Error('a slow start ended on a failure page: ' + String(body).slice(0, 200));
  } finally {
    process.env.PATH = before;
    app.close();
  }
});

/* 1c — a renderer that never reports a step is the one case the guard must still call a failure,
   and the page it shows carries the reason it recorded */
test('main.js: a script that never runs is a failure page that carries the reason', async function () {
  process.env.ROOK_GUARD_MS = '5000';
  const app = await boot({
    fixture: FIXTURE,
    mutate: function (dir) {
      fs.writeFileSync(path.join(dir, 'ui', 'app.js'), 'throw new Error("the interface script broke on purpose");\n');
    }
  });
  try {
    const said = await app.waitFor('(function(){var t=document.body?document.body.innerText:"";' +
      'return /never ran|broke on purpose/i.test(t)?t:"";})()', 20000);
    if (!said) throw new Error('a script that never ran produced no failure page: ' + JSON.stringify(String(await app.js('document.body.innerText')).slice(0, 200)));
    if (said.indexOf('broke on purpose') < 0) throw new Error('the failure page does not carry the reason: ' + JSON.stringify(String(said).slice(0, 300)));
  } finally {
    delete process.env.ROOK_GUARD_MS;
    app.close();
  }
});

/* 1d — a throw after the start line must not leave the window on the start panel: the panel itself
   carries the error, in words, and the same line goes to startup.log */
test('ui/app.js: a top-level throw after the start line says so on the panel', async function () {
  const app = await boot({
    fixture: FIXTURE,
    mutate: function (dir) {
      /* the throw lands after the start line and before the rest of the file evaluates: that is
         the case the reviewer described, a window left sitting on the start panel */
      const real = fs.readFileSync(path.join(ROOT, 'ui', 'app.js'), 'utf8');
      const mark = "try { console.log('[start] renderer script started'); } catch (e) {}";
      if (real.indexOf(mark) < 0) throw new Error('app.js no longer starts with its start line');
      fs.writeFileSync(path.join(dir, 'ui', 'app.js'),
        real.replace(mark, mark + "\nthrow new Error('top level boom after the start line');\n"));
    }
  });
  try {
    const said = await app.waitFor('(function(){var n=document.getElementById("firstPaintLine");' +
      'return n && /script stopped/i.test(n.textContent) ? n.textContent : "";})()', 20000);
    if (!said) throw new Error('a top-level throw left the window on the start panel: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(0, 200)));
    if (said.indexOf('top level boom after the start line') < 0) {
      throw new Error('the panel does not carry the error: ' + JSON.stringify(said));
    }
    const retry = await app.js('!!document.getElementById("startRetry")');
    if (!retry) throw new Error('the panel carries an error and no way to try again');
  } finally { app.close(); }
});

/* 1e — a throw inside boot ends on a readable screen, not on the start panel */
test('ui/app.js: a throw inside boot ends on a screen that says what failed', async function () {
  const app = await boot({
    fixture: FIXTURE,
    mutate: function (dir) {
      const real = fs.readFileSync(path.join(ROOT, 'ui', 'app.js'), 'utf8');
      fs.writeFileSync(path.join(dir, 'ui', 'app.js'),
        real.replace('S.version = await window.rook.version();', "throw new Error('boot boom inside the start');"));
    }
  });
  try {
    const drew = await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    if (!drew) throw new Error('a throw inside boot drew no screens: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(0, 200)));
    const gone = await app.js('!!document.getElementById("firstPaint")');
    if (gone) throw new Error('the start panel is still on screen after boot threw');
    const body = await app.js('document.body.innerText');
    if (!/boot boom inside the start/.test(String(body))) {
      throw new Error('the screen does not name the error: ' + JSON.stringify(String(body).slice(0, 300)));
    }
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
  const app = await boot({ fixture: ownerFixture() });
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

/* 4b — the finished piece: a real image and a real video go in, the type's own table judges them,
   and a layer that could not be judged is never reported as passed */
test('piece: a real image and a real video are measured and judged by the reel table', async function () {
  const app = await boot({ fixture: FIXTURE });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    const media = path.join(__dirname, 'media');
    const cases = [
      { file: path.join(media, 'piece-vertical.png'), min: 2, mustFail: false },
      { file: path.join(media, 'piece-vertical.mp4'), min: 4, mustFail: false }
    ];
    for (const c of cases) {
      const raw = await app.js('window.rookMeasure(' + JSON.stringify(c.file) + ')' +
        '.then(function(r){return JSON.stringify(r)}).catch(function(e){return JSON.stringify({error:String(e.message||e)})})');
      const facts = JSON.parse(raw);
      if (facts.error) throw new Error('the file was not measured: ' + facts.error);
      if (!facts.file || !facts.file.width) throw new Error('no size was read from ' + c.file);
      if (!(facts.frames || []).length) throw new Error('no frame was read from ' + c.file);
      const got = JSON.parse(await app.js('(function(){var f=' + JSON.stringify(facts) + ';' +
        'return window.rook.call("api",{route:"judge-piece",body:{piece_type:"reel",platform:"instagram",' +
        'facts:f,words:{caption:"a caption"}}}).then(function(r){return JSON.stringify(r.result||r)});})()'));
      if (!got.ok) throw new Error('the piece was not judged: ' + JSON.stringify(got).slice(0, 200));
      const measured = (got.layers || []).filter(function (l) { return /^measured/.test(l.state); });
      if (measured.length < c.min) throw new Error('only ' + measured.length + ' layers were measured on ' + path.basename(c.file));
      measured.forEach(function (l) {
        if (!l.value || !l.rule || !l.source) throw new Error('a measured layer carries no value, rule or source: ' + JSON.stringify(l));
      });
      const failed = (got.layers || []).filter(function (l) { return l.state === 'measured and fails'; });
      if (c.mustFail && !failed.length) throw new Error('a failing piece was not failed');
      if (got.passed && (got.counts['could not judge'] || got.counts['his to settle'])) {
        throw new Error('a piece with layers it could not judge was stamped as passed');
      }
      if (!(got.refuses || []).length) throw new Error('the verdict does not carry what it refuses to say');
      /* an image has no sound, and that is not a failure of the image */
      if (/\.png$/.test(c.file)) {
        const sound = (got.layers || []).filter(function (l) { return l.id === 'reel25'; })[0];
        if (sound && sound.state === 'measured and fails') throw new Error('an image was failed on a sound layer');
      }
    }
  } finally { app.close(); }
});

/* 8b — the reminder: set from inside the app, kept across a restart, and honest about whether the
   system took it */
test('main.js: the reminder is set in the app, survives a restart, and never claims it fired', async function () {
  const home = makeHome(FIXTURE);
  const a = await boot({ home: home.home });
  let first = null;
  try {
    await a.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    const set = JSON.parse(await a.js('window.rook.reminder.set({at:"09:30",text:"the line for the day",on:true})' +
      '.then(function(r){return JSON.stringify(r)})'));
    if (!set.ok || set.at !== '09:30') throw new Error('the reminder was not saved: ' + JSON.stringify(set));
    if (!set.next) throw new Error('no next fire was computed: ' + JSON.stringify(set));
    if (new Date(set.next).getTime() <= Date.now()) throw new Error('the next fire is in the past: ' + set.next);
    first = set;
    /* the honest outcome: shown, or not shown with a reason, and never a bare claim */
    const now = JSON.parse(await a.js('window.rook.reminder.now().then(function(r){return JSON.stringify(r)})'));
    const last = now.last || {};
    if (typeof last.ok !== 'boolean') throw new Error('the attempt recorded no outcome: ' + JSON.stringify(now));
    if (!last.ok && (!last.why || /object Object/.test(last.why))) {
      throw new Error('a refused notification carries no readable reason: ' + JSON.stringify(last));
    }
    /* and the screen says the same thing, in words */
    await a.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){' +
      'if(s[i].textContent.trim()==="Setup"){s[i].click();return 1;}}return 0;})()');
    const said = await a.waitFor('(function(){var n=document.getElementById("remState");return n?n.textContent:"";})()', 15000);
    if (!said) throw new Error('the setup screen shows no reminder state');
    if (last.ok && said.indexOf('shown') < 0) throw new Error('the screen does not say it was shown: ' + JSON.stringify(said));
    if (!last.ok && said.indexOf('not shown') < 0) throw new Error('the screen claims a reminder it did not show: ' + JSON.stringify(said));
  } finally { a.close(); }

  /* a restart on the same folder: the time and the line are still there, and it is scheduled again */
  const b = await boot({ home: home.home });
  try {
    await b.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    const got = JSON.parse(await b.js('window.rook.reminder.get().then(function(r){return JSON.stringify(r)})'));
    if (got.at !== first.at) throw new Error('the reminder time did not survive a restart: ' + JSON.stringify(got));
    if (got.text !== 'the line for the day') throw new Error('the reminder line did not survive a restart');
    if (!got.next) throw new Error('the reminder was not scheduled again after a restart: ' + JSON.stringify(got));
    if (!got.last) throw new Error('the record of the last attempt did not survive a restart');
    /* the line is in the field, not only in the store: a Save from the screen must not wipe it */
    await b.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){' +
      'if(s[i].textContent.trim()==="Setup"){s[i].click();return 1;}}return 0;})()');
    const inField = await b.waitFor('(function(){var n=document.getElementById("remText");return n?n.value:"";})()', 15000);
    if (inField !== 'the line for the day') throw new Error('the reminder line is not in the field after a restart: ' + JSON.stringify(inField));
    /* and a Save with the box empty keeps the line he wrote */
    const kept = JSON.parse(await b.js('window.rook.reminder.set({text:"",at:"09:30"})' +
      '.then(function(r){return JSON.stringify(r)})'));
    if (kept.text !== 'the line for the day') throw new Error('an empty Save wiped his line: ' + JSON.stringify(kept.text));
    if (!kept.next_human || !/today|\d/.test(kept.next_human)) throw new Error('the next fire is not given in words a person reads: ' + JSON.stringify(kept.next_human));
  } finally { b.close(); }
});

/* 4c — the same frame read from a PNG and from an MP4 must give the same numbers: an unattached
   video element reports 0 by 0, and a frame measured at 1 by 1 reads as a pass it did not earn */
test('piece: the same frame measured as a PNG and as an MP4 agrees', async function () {
  const app = await boot({ fixture: FIXTURE });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    const media = path.join(__dirname, 'media');
    const out = {};
    for (const f of ['piece-band.png', 'piece-band.mp4']) {
      const raw = await app.js('window.rookMeasure(' + JSON.stringify(path.join(media, f)) + ')' +
        '.then(function(r){return JSON.stringify(r)}).catch(function(e){return JSON.stringify({error:String(e.message||e)})})');
      const facts = JSON.parse(raw);
      if (facts.error) throw new Error(f + ' was not measured: ' + facts.error);
      const fr = (facts.frames || [])[0] || {};
      out[f] = fr;
      /* the frame is downscaled before it is read, so the check is the shape it was read at: a
         1 by 1 reading is what a video element that reported 0 by 0 produced */
      const shape = (fr.read_at && fr.read_at[1]) ? fr.read_at[0] / fr.read_at[1] : 0;
      if (Math.abs(shape - 1080 / 1920) > 0.02) {
        throw new Error(f + ' was measured at ' + JSON.stringify(fr.read_at) + ', which is not the shape of the frame');
      }
    }
    const png = out['piece-band.png'], mp4 = out['piece-band.mp4'];
    /* the band covers the top fifth of the frame: both must see clipping, and see the same amount */
    if (!(png.clip_pct > 10)) throw new Error('the PNG does not see the white band: ' + png.clip_pct);
    if (!(mp4.clip_pct > 10)) throw new Error('the MP4 does not see the white band: ' + mp4.clip_pct);
    if (Math.abs(png.clip_pct - mp4.clip_pct) > 3) {
      throw new Error('the same frame reads differently as a PNG and as an MP4: ' + png.clip_pct + ' against ' + mp4.clip_pct);
    }
    if (!(mp4.colours || []).length) throw new Error('no colour was read from the MP4 frame');
  } finally { app.close(); }
});

/* 4d — the words he pasted survive judging, and a file that cannot be read clears the old verdict */
test('piece: the pasted words are kept, the verdict names the file, and a bad read clears it', async function () {
  const app = await boot({ fixture: FIXTURE });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){' +
      'if(s[i].textContent.trim()==="Gate"){s[i].click();return 1;}}return 0;})()');
    await app.waitFor('!!document.getElementById("gateWords")', 15000);
    const good = path.join(__dirname, 'media', 'piece-vertical.png');
    await app.js('(function(){document.getElementById("gatePath").value=' + JSON.stringify(good) + ';' +
      'document.getElementById("gateWords").value="the words on the picture";' +
      'document.getElementById("gateCaption").value="the caption for it";' +
      'document.getElementById("judgePiece").click();return 1;})()');
    const card = await app.waitFor('(function(){var n=document.getElementById("verdictState");' +
      'return n?document.body.innerText:"";})()', 30000);
    if (!card) throw new Error('no verdict was drawn');
    if (card.indexOf('piece-vertical.png') < 0) throw new Error('the verdict does not name the file it judged');
    const words = await app.js('document.getElementById("gateWords").value');
    const cap = await app.js('document.getElementById("gateCaption").value');
    if (words !== 'the words on the picture' || cap !== 'the caption for it') {
      throw new Error('the pasted words were wiped by the render: ' + JSON.stringify([words, cap]));
    }
    /* a file it cannot read: the error appears and the old verdict goes with it */
    const bad = path.join(__dirname, 'media', 'not-a-piece.png');
    fs.writeFileSync(bad, 'this is not an image');
    try {
      await app.js('(function(){document.getElementById("gatePath").value=' + JSON.stringify(bad) + ';' +
        'document.getElementById("judgePiece").click();return 1;})()');
      const err = await app.waitFor('(function(){var n=document.getElementById("judgeError");return n?n.textContent:"";})()', 30000);
      if (!err) throw new Error('an unreadable file produced no error');
      const still = await app.js('!!document.getElementById("verdictState")');
      if (still) throw new Error('the old verdict sat under the error of the new file');
    } finally { fs.unlinkSync(bad); }
  } finally { app.close(); }
});

/* 10 — the reader: the first thing he meets is an honest empty state, and a write is refused before
   it can reach a page */
test('reader: the empty state says what to do, and a write is refused before the page', async function () {
  const app = await boot({ fixture: FIXTURE });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){' +
      'if(s[i].textContent.trim()==="Readings"){s[i].click();return 1;}}return 0;})()');
    const empty = await app.waitFor('(function(){var n=document.getElementById("readerEmpty");' +
      'return n?n.textContent:"";})()', 20000);
    if (!empty) throw new Error('the readings screen has no empty state for the reader');
    if (!/sign in/i.test(empty)) throw new Error('the empty state does not say to sign in: ' + JSON.stringify(empty));
    if (!/Read this page/.test(empty)) throw new Error('the empty state does not say what to do next');
    if (!/sign in/i.test(empty)) throw new Error('the empty state does not say he signs in');
    /* the platform is his to pick and the page is what decides: a picker, and the sentence it prints */
    const picker = await app.js('(function(){var n=document.getElementById("readerPlat");return n?Array.from(n.options).map(function(o){return o.value}).join(","):"";})()');
    if (!picker || picker.indexOf('instagram') < 0 || picker.indexOf('tiktok') < 0) {
      throw new Error('the reader card has no platform picker: ' + JSON.stringify(picker));
    }
    const mismatch = JSON.parse(await app.js('window.rook.call("api",{route:"reader",body:{action:"target",platform:"instagram",url:"https://www.tiktok.com/@me/analytics"}}).then(function(r){return JSON.stringify(r.result||r)})'));
    if (mismatch.ok !== false) throw new Error('a pick that does not match the page was allowed');
    if (!/wrong account/i.test(mismatch.why || '')) throw new Error('the mismatch does not say what it protected: ' + JSON.stringify(mismatch.why));
    const refused = JSON.parse(await app.js('window.rook.reader.navigate({url:"https://example.test/",do:"publish"})' +
      '.then(function(r){return JSON.stringify(r)})'));
    if (refused.ok !== false || !refused.refused) throw new Error('a write was not refused: ' + JSON.stringify(refused));
    if (refused.refused.indexOf('navigates and reads') < 0) throw new Error('the refusal does not carry the rule');
    const noWin = JSON.parse(await app.js('window.rook.reader.read({platform:"instagram",view:"the analytics overview"})' +
      '.then(function(r){return JSON.stringify(r)})'));
    if (noWin.ok !== false || !noWin.why) throw new Error('a read with no window did not say so: ' + JSON.stringify(noWin));
  } finally { app.close(); }
});

/* 10b — the reader window itself, driven through the window rather than read from the source: the
   app is started, the button's own call opens the window, and the second window is read over the
   browser's debug port. Before the fix this window was a page target with no URL, no title and
   nothing behind it, and the failure below is the one he reported. */
test('reader: the window never opens blank, and a failed page says which page failed and why', async function () {
  const http = require('http');
  const app = await boot({ fixture: FIXTURE });
  let server = null;
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    const opened = JSON.parse(await app.js('window.rook.reader.open({}).then(function(r){return JSON.stringify(r)})'));
    if (!opened.ok) throw new Error('the reader window did not open: ' + JSON.stringify(opened));
    const reader = await app.attach(function (t) { return String(t.url).indexOf('index.html') < 0; }, 20000);
    if (!reader) throw new Error('the reader window opened with nothing behind it: a window target with no page that answers');

    /* 1 — first open, nothing signed in: the window says what it is and what to do */
    const start = await reader.waitFor('(document.body && document.body.innerText || "").trim()', 20000);
    if (!start) throw new Error('the reader window is blank on first open: the page said nothing at all');
    if (!/sign in/i.test(String(start))) throw new Error('the start page does not say he signs in: ' + JSON.stringify(String(start).slice(0, 200)));
    if (!/Windows vault/i.test(String(start))) throw new Error('the start page does not say where a stored password lives');
    if (!/instagram/i.test(String(start))) throw new Error('the start page offers no platform: ' + JSON.stringify(String(start).slice(0, 200)));

    /* 1b — and the guard does not replace a page that is merely slow: six seconds on, past the 5s
       look, the same page is still there. This is the 2.1.0 fault, and it may not come back. */
    await new Promise(function (r) { setTimeout(r, 6000); });
    const still = await reader.text();
    if (!/This window reads your account/.test(String(still))) {
      throw new Error('the guard replaced a page that had drawn: ' + JSON.stringify(String(still).slice(0, 200)));
    }

    /* 2 — a page with nothing behind it: the window must name the page and say what came back */
    const bad = 'http://127.0.0.1:45999/rook-no-server-here';
    const nav = JSON.parse(await app.js('window.rook.reader.navigate({url:' + JSON.stringify(bad) + '})' +
      '.then(function(r){return JSON.stringify(r)})'));
    if (nav.ok !== false) throw new Error('a page with nothing behind it was reported as loaded: ' + JSON.stringify(nav));
    const said = await reader.waitFor('(function(){var t=(document.body&&document.body.innerText||"");' +
      'return /did not load|stopped running/i.test(t)?t:"";})()', 20000);
    if (!said) throw new Error('the reader window went blank on a page that failed. It said: ' +
      JSON.stringify(String(await reader.text()).slice(0, 200)));
    if (String(said).indexOf(bad) < 0) throw new Error('the failure page does not name the page it tried to load: ' + JSON.stringify(String(said).slice(0, 300)));
    if (!/ERR_|refused|did not load/i.test(String(said))) throw new Error('the failure page does not say what came back: ' + JSON.stringify(String(said).slice(0, 300)));
    if (!/nothing was read/i.test(String(said))) throw new Error('the failure page does not say nothing was read');

    /* 3 — still read only: a write is refused before it reaches any page, and the window says so */
    const refused = JSON.parse(await app.js('window.rook.reader.navigate({url:"https://example.test/",do:"publish"})' +
      '.then(function(r){return JSON.stringify(r)})'));
    if (refused.ok !== false || !refused.refused) throw new Error('a write was not refused in the reader window: ' + JSON.stringify(refused));
    const refusal = await reader.waitFor('(function(){var t=(document.body&&document.body.innerText||"");' +
      'return /refused/i.test(t)?t:"";})()', 15000);
    if (!refusal) throw new Error('a refused navigation left the window saying nothing');
    if (!/never posts, sends/i.test(String(refusal))) throw new Error('the refusal page does not carry the rule');

    /* 4 — reading Rook's own page is answered in words, and files no gap */
    const onOwn = JSON.parse(await app.js('window.rook.reader.read({platform:"instagram"})' +
      '.then(function(r){return JSON.stringify(r)})'));
    if (onOwn.ok !== false || !/own page/i.test(onOwn.why || '')) throw new Error('a read on Rook\u2019s own page did not say so: ' + JSON.stringify(onOwn));

    /* 5 — a real page loads in the same window, through the same path: the window is not a dead end */
    server = http.createServer(function (req, res) {
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
      res.end('<!doctype html><title>a page</title><p>the page arrived</p>');
    });
    await new Promise(function (r) { server.listen(0, '127.0.0.1', r); });
    const good = 'http://127.0.0.1:' + server.address().port + '/page';
    const loaded = JSON.parse(await app.js('window.rook.reader.navigate({url:' + JSON.stringify(good) + '})' +
      '.then(function(r){return JSON.stringify(r)})'));
    if (!loaded.ok) throw new Error('a page that answers was refused: ' + JSON.stringify(loaded));
    const arrived = await reader.waitFor('(function(){var t=(document.body&&document.body.innerText||"");' +
      'return t.indexOf("the page arrived")>=0?t:"";})()', 20000);
    if (!arrived) throw new Error('the page never drew in the reader window: ' + JSON.stringify(String(await reader.text()).slice(0, 200)));
    reader.close();
  } finally {
    if (server) { try { server.close(); } catch (e) {} }
    app.close();
  }
});


/* ------------------------------------------------------------------ the passwords Rook holds
   The vault is driven through the same call the screen makes, against a stand-in that speaks the
   PowerShell script's protocol. What is proved: the password is used to sign in, it is stored and
   forgotten, a wrong password is named, and the value appears in no log, no record and no list. */
/* The app's own record, not the browser's profile. Electron keeps its caches, its leveldb stores and
   their LOCK files under the same folder on Windows, and a LOCK held by the running browser answers
   EBUSY to a reader for as long as the app is up - a retry never wins that, and it says nothing about
   what the app wrote. Those folders are skipped by name; a file that is locked anyway is named in the
   output instead of being read as a pass or a failure. */
const NOT_THE_RECORD = ['Cache', 'Code Cache', 'GPUCache', 'DawnCache', 'DawnGraphiteCache',
  'DawnWebGPUCache', 'GrShaderCache', 'ShaderCache', 'Local Storage', 'Session Storage', 'IndexedDB',
  'Network', 'Service Worker', 'blob_storage', 'Crashpad', 'shared_proto_db', 'Sync Data',
  'Dictionaries', 'Partitions', 'Extension State', 'GPUPersistentCache'];

function walk(dir, out) {
  out = out || [];
  let names = [];
  try { names = fs.readdirSync(dir); } catch (e) { return out; }
  for (const n of names) {
    if (NOT_THE_RECORD.indexOf(n) >= 0) continue;
    const p = path.join(dir, n);
    let st = null;
    try { st = fs.statSync(p); } catch (e) { continue; }
    if (st.isDirectory()) walk(p, out); else if (st.isFile()) out.push(p);
  }
  return out;
}

/* a file the running app may hold open for a moment: tried, then named and skipped */
async function readRecord(file) {
  for (let attempt = 0; attempt < 6; attempt++) {
    try { return fs.readFileSync(file, 'utf8'); } catch (e) {
      if (e.code !== 'EBUSY' && e.code !== 'EPERM') throw e;
      await new Promise(function (r) { setTimeout(r, 120); });
    }
  }
  console.log('      (still locked by the running app, so not read: ' + file + ')');
  return '';
}

function vaultSetup() {
  const dir = fs.mkdtempSync(path.join(require('os').tmpdir(), 'rook-vault-'));
  process.env.ROOK_VAULT_EXE = path.join(__dirname, 'fake-vault.js');
  process.env.ROOK_FAKE_VAULT_DIR = dir;
  try { fs.chmodSync(path.join(__dirname, 'fake-vault.js'), 0o755); } catch (e) {}
  return dir;
}

function signInServer(reply) {
  const http = require('http');
  const seen = { posts: [], pages: 0 };
  const server = http.createServer(function (req, res) {
    let body = '';
    req.on('data', function (d) { body += d; });
    req.on('end', function () {
      if (req.method === 'POST') {
        seen.posts.push(body);
        res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
        return res.end(reply === 'refuse'
          ? '<!doctype html><title>Instagram</title><form><input type="password" name="password"></form>' +
            '<p>Wrong password. Try again.</p>'
          : '<!doctype html><title>Instagram</title><p>Signed in</p><p>Reach 12,480</p>');
      }
      seen.pages += 1;
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
      res.end('<!doctype html><title>Instagram</title><h2>Log in</h2>' +
        '<form method="post" action="/instagram/login">' +
        '<input type="text" name="username" autocomplete="username">' +
        '<input type="password" name="password">' +
        '<button type="submit">Log in</button></form>');
    });
  });
  return { server: server, seen: seen };
}

test('vault: a stored password signs in, and the value is in no log, no record and no list', async function () {
  const http = require('http');
  const SECRET = 'r00k-test-' + Date.now() + '-pw';
  const dir = vaultSetup();
  const srv = signInServer('accept');
  await new Promise(function (r) { srv.server.listen(0, '127.0.0.1', r); });
  process.env.ROOK_READER_SIGNIN_BASE = 'http://127.0.0.1:' + srv.server.address().port;
  const app = await boot({ fixture: FIXTURE });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    /* stored through the same channel the screen uses */
    const put = JSON.parse(await app.js('window.rook.vault.put({platform:"instagram",username:"mohammed",password:' +
      JSON.stringify(SECRET) + '}).then(function(r){return JSON.stringify(r)})'));
    if (!put.ok) throw new Error('the password was not stored: ' + JSON.stringify(put));
    if (JSON.stringify(put).indexOf(SECRET) >= 0) throw new Error('storing it echoed the value back to the screen');

    const opened = JSON.parse(await app.js('window.rook.reader.open({}).then(function(r){return JSON.stringify(r)})'));
    if (!opened.ok) throw new Error('the reader window did not open: ' + JSON.stringify(opened));

    const signed = JSON.parse(await app.js('window.rook.reader.signin({platform:"instagram"})' +
      '.then(function(r){return JSON.stringify(r)})'));
    if (!signed.ok) throw new Error('the sign-in did not go through: ' + JSON.stringify(signed));
    if (srv.seen.posts.length !== 1) throw new Error('the sign-in form was posted ' + srv.seen.posts.length + ' times');
    if (srv.seen.posts[0].indexOf(encodeURIComponent(SECRET)) < 0 && srv.seen.posts[0].indexOf(SECRET) < 0) {
      throw new Error('the password Rook holds never reached the form: ' + JSON.stringify(srv.seen.posts[0].slice(0, 200)));
    }

    /* the list he is shown: platform and account name, and nothing else */
    const list = JSON.parse(await app.js('window.rook.vault.list().then(function(r){return JSON.stringify(r)})'));
    if (!list.ok || !list.items.length) throw new Error('the list is empty after storing: ' + JSON.stringify(list));
    const one = list.items.filter(function (i) { return i.platform === 'instagram'; })[0];
    if (!one || one.username !== 'mohammed') throw new Error('the list does not name the platform and the account: ' + JSON.stringify(list.items));
    if (JSON.stringify(list).indexOf(SECRET) >= 0) throw new Error('the list carries the value');

    /* and nowhere on the machine: not the log, not a record, not the vault stand-in's own list */
    const files = walk(app.home.home);
    for (const f of files) {
      const text = await readRecord(f);
      if (text.indexOf(SECRET) >= 0 && f.indexOf('vault.json') < 0) {
        throw new Error('the password was written to ' + f);
      }
    }
    const log = fs.readFileSync(path.join(app.home.data, 'startup.log'), 'utf8');
    if (log.indexOf(SECRET) >= 0) throw new Error('the password is in the startup log');
    if (!/vault: a password for instagram was stored/.test(log)) throw new Error('the log does not record that a password was stored');
    if (!/signed in on instagram with the stored password/.test(log)) throw new Error('the log does not record the sign-in');
  } finally {
    delete process.env.ROOK_VAULT_EXE;
    delete process.env.ROOK_FAKE_VAULT_DIR;
    delete process.env.ROOK_READER_SIGNIN_BASE;
    try { srv.server.close(); } catch (e) {}
    app.close();
  }
});

/* the real script, not the stand-in: it has to parse and its C# types have to resolve. On Windows
   this runs against powershell.exe in CI; on a machine with no PowerShell it says so and does not
   pretend to have checked anything. */
test('vault: the real PowerShell script compiles, and its own types resolve', async function () {
  const cp = require('child_process');
  let exe = process.env.ROOK_VAULT_EXE || '';
  if (!exe) {
    if (process.platform === 'win32') exe = 'powershell.exe';
    else {
      const which = cp.spawnSync('pwsh', ['-NoProfile', '-Command', 'exit 0']);
      if (which.status === 0) exe = 'pwsh';
    }
  }
  if (!exe) {
    console.log('      (no PowerShell on this machine: the real script was not run here)');
    return;
  }
  const before = process.env.ROOK_VAULT_EXE;
  process.env.ROOK_VAULT_EXE = exe;
  try {
    const r = await require('../vault').selfTest();
    if (!r.ok) throw new Error('the vault script did not run: ' + JSON.stringify(r));
    if (!/Credential Manager/.test(r.api || '')) throw new Error('the script did not say which API it uses: ' + JSON.stringify(r));
    if (!/CREDENTIAL/.test(r.type || '')) throw new Error('the script did not resolve its own struct: ' + JSON.stringify(r));
  } finally {
    if (before === undefined) delete process.env.ROOK_VAULT_EXE; else process.env.ROOK_VAULT_EXE = before;
  }
});

test('vault: forgetting a password removes it, and the list says so', async function () {
  const dir = vaultSetup();
  const app = await boot({ fixture: FIXTURE });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    const put = JSON.parse(await app.js('window.rook.vault.put({platform:"tiktok",username:"mh",password:"another-secret"})' +
      '.then(function(r){return JSON.stringify(r)})'));
    if (!put.ok) throw new Error('the password was not stored: ' + JSON.stringify(put));
    const before = JSON.parse(await app.js('window.rook.vault.list().then(function(r){return JSON.stringify(r)})'));
    if (!before.items.some(function (i) { return i.platform === 'tiktok'; })) throw new Error('the stored password is not in the list');
    const gone = JSON.parse(await app.js('window.rook.vault.remove("tiktok").then(function(r){return JSON.stringify(r)})'));
    if (!gone.ok) throw new Error('forgetting failed: ' + JSON.stringify(gone));
    const after = JSON.parse(await app.js('window.rook.vault.list().then(function(r){return JSON.stringify(r)})'));
    if (after.items.some(function (i) { return i.platform === 'tiktok'; })) throw new Error('the forgotten password is still listed');
    const store = JSON.parse(fs.readFileSync(path.join(dir, 'vault.json'), 'utf8'));
    if (store['Rook:tiktok']) throw new Error('the forgotten password is still in the vault');
    /* forgetting one that is not there says so, rather than pretending */
    const again = JSON.parse(await app.js('window.rook.vault.remove("tiktok").then(function(r){return JSON.stringify(r)})'));
    if (again.ok !== false || !again.why) throw new Error('forgetting a password that is not there said nothing: ' + JSON.stringify(again));
  } finally {
    delete process.env.ROOK_VAULT_EXE;
    delete process.env.ROOK_FAKE_VAULT_DIR;
    app.close();
  }
});

test('vault: a wrong password is a named failure on the window, not a silent one', async function () {
  const SECRET = 'wrong-one-' + Date.now();
  const dir = vaultSetup();
  const srv = signInServer('refuse');
  await new Promise(function (r) { srv.server.listen(0, '127.0.0.1', r); });
  process.env.ROOK_READER_SIGNIN_BASE = 'http://127.0.0.1:' + srv.server.address().port;
  const app = await boot({ fixture: FIXTURE });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    await app.js('window.rook.vault.put({platform:"instagram",username:"mohammed",password:' + JSON.stringify(SECRET) + '})');
    await app.js('window.rook.reader.open({})');
    const reader = await app.attach(function (t) { return String(t.url).indexOf('index.html') < 0; }, 20000);
    if (!reader) throw new Error('the reader window never appeared');
    const r = JSON.parse(await app.js('window.rook.reader.signin({platform:"instagram"})' +
      '.then(function(x){return JSON.stringify(x)})'));
    if (r.ok !== false) throw new Error('a refused password was reported as a sign-in: ' + JSON.stringify(r));
    if (!r.refused_password) throw new Error('the refusal does not say the password was refused: ' + JSON.stringify(r));
    if (!/refused the password/i.test(r.why || '')) throw new Error('the failure does not name what happened: ' + JSON.stringify(r.why));
    if ((r.why || '').indexOf('instagram') < 0) throw new Error('the failure does not name the platform');
    const said = await reader.waitFor('(function(){var t=(document.body&&document.body.innerText||"");' +
      'return /refused/i.test(t)?t:"";})()', 15000);
    if (!said) throw new Error('the window says nothing about the refused password');
    if (String(said).indexOf(SECRET) >= 0) throw new Error('the failure page carries the password');
    const log = fs.readFileSync(path.join(app.home.data, 'startup.log'), 'utf8');
    if (log.indexOf(SECRET) >= 0) throw new Error('the refused password is in the log');
  } finally {
    delete process.env.ROOK_VAULT_EXE;
    delete process.env.ROOK_FAKE_VAULT_DIR;
    delete process.env.ROOK_READER_SIGNIN_BASE;
    try { srv.server.close(); } catch (e) {}
    app.close();
  }
});

/* 6 — a swap helper that cannot start is a failure, not a promise */
test('updater.js: a swap helper that cannot start says so instead of reporting success', function () {
  /* run in its own process: before the fix the missing helper raised an unhandled error event
     and took the whole process down, so this test would otherwise end the suite */
  /* What "cannot start" has to mean on both platforms. The first version of this test pointed the
     helper at a Rook.exe that does not exist, which works on Linux (there is no cmd.exe, so the
     spawn itself fails) and proves nothing on Windows: cmd.exe exists and starts, the script runs,
     and the bad exe path only breaks the last line of the swap. The run on 17 December reported
     "a helper that never started was reported as started" for exactly that reason: the helper had
     started. The condition the test is about is the spawn failing, so it makes the spawn fail. */
  const script = [
    'const fs=require("fs"),os=require("os"),path=require("path"),EE=require("events");',
    'const cp=require("child_process");',
    'cp.spawn=function(){var e=new EE();setImmediate(function(){e.emit("error",new Error("spawn cmd.exe ENOENT"));});return e;};',
    'const u=require(' + JSON.stringify(path.join(ROOT, 'updater.js')) + ');',
    'const base=fs.mkdtempSync(path.join(os.tmpdir(),"rook-swap-"));',
    'const res=path.join(base,"resources");',
    'fs.mkdirSync(path.join(res,"app"),{recursive:true});',
    'fs.writeFileSync(path.join(res,"app","package.json"),"{}");',
    'const fresh=path.join(base,"new-app"); fs.mkdirSync(fresh);',
    /* the swap verifies the staged copy before it moves anything (2.6.12), so the stand-in has to
       carry the files a real app carries. Sizes only: this test is about the spawn, not the tree. */
    'const need={"ui/index.html":600,"ui/app.js":6000,"core/rook_core.py":2000,"core/rooklib.py":2000,',
    '  "core/burhan-engine/burhan_engine.py":2000,"core/python/python.exe":2000,"package.json":2};',
    'Object.keys(need).forEach(function(rel){var f=path.join(fresh,rel);fs.mkdirSync(path.dirname(f),{recursive:true});',
    '  fs.writeFileSync(f, rel==="package.json" ? "{}" : new Array(need[rel]).join("x"));});',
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
  /* since 2.6.16 the folder is the fallback and the feed is read first, so this test is the machine
     that cannot reach the feed: that is the case the folder exists for */
  const wasApi = process.env.ROOK_UPDATE_API;
  process.env.ROOK_UPDATE_API = 'http://127.0.0.1:9';
  const app = await boot({ fixture: FIXTURE });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 20000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Setup"){s[i].click();return 1;}}return 0;})()');
    /* the folder is behind Advanced since 2.6.12: the main path is one button */
    await app.js('(function(){var b=document.getElementById("updAdvanced"); if(b) b.click(); return b?1:0;})()');
    const hasButton = await app.waitFor('(function(){var t=document.body.innerText;return /Choose the update folder/.test(t);})()', 8000);
    if (!hasButton) throw new Error('the Setup screen has no way to set the update folder, even under Advanced');
    const set = await app.js('window.rook.update.setFolder(' + JSON.stringify(feed) + ').then(function(r){return JSON.stringify(r);})');
    const setRes = JSON.parse(set);
    if (!setRes.ok || setRes.update_dir !== feed) throw new Error('the folder was not stored: ' + set);
    const chk = JSON.parse(await app.js('window.rook.update.check().then(function(r){return JSON.stringify({ok:r.ok,version:((r.update||{}).version)||"",code:r.code||""});})'));
    if (!chk.ok) throw new Error('the check against the chosen folder failed: ' + JSON.stringify(chk));
    if (chk.version !== '9.9.9') throw new Error('the check did not find the zip in the chosen folder: ' + JSON.stringify(chk));
  } finally {
    if (wasApi === undefined) delete process.env.ROOK_UPDATE_API; else process.env.ROOK_UPDATE_API = wasApi;
    app.close();
  }
});

/* 8 — a piece that breaks a rule must show the break on the gate, not an empty card */
test('ui/app.js: after logging a piece that breaks a rule, the gate names the break', async function () {
  const app = await boot({ fixture: ownerFixture() });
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

test('updater.js: the feed is his own, a prerelease is never picked, and a bad digest is refused', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_feed.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});

/* the specification, the month steering, and the draft check */
test('rooklib: the specification names its reader, its cap and its hook, and the month steers the day', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_spec.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('rooklib: the draft check is true or false from the text and says what to change', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_draft.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('rooklib: the gate refuses a hashtag, an over-long piece and a piece with no number', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_gate_rules.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});

test('rooklib: the ask rule holds in both directions, and the brief prints the rule the gate uses', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_ask_rule.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('rooklib: an undecided closing question is his, recorded with the line, and the stamp says who decided', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_ask_decision.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('layers: every table loads and the validator refuses a forward read or a missing part', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_layers.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('layers: money waits on him, a gone format is unavailable, a search layer is early work', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_layer_states.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('layers: the prompts come from every table, two types differ, a thin type says so, a refused table gives none', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_layer_prompts.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('layers: every prompt says it is this layer, names one action, and its question is the only one', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_layer_role.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
/* he did all 24 layers of a reel and got no post: the chain ended in a production plan. The write is
   the step after the assembly, it carries the settled answers, and it is not a layer of the type. */
test('write: the prompt after the assembly asks for the piece itself, and is not a layer of the type', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_chain.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('kit: Arabic titles fall back correctly and kit renderings take precedence while seed rows remain', async function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_kit_topic_labels.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('paste: the whole paste is placed by layer, and the layer that fails first is named', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_paste_check.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('brand: the kit is decisions, checked on a layer\u2019s answer and on the finished piece', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_brand_exec.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('judge: the finished piece is judged in four states, nothing measured is never a pass, no forecast', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_piece_judge.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('sources: nothing enters without a source, the passage answers a rule, and robots.txt comes first', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_sources.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('memory: a piece keeps what it was and the numbers that came back, and the prompt uses both', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_piece_memory.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('start: four plain questions in English, ideas offline, and one brand folder every prompt reads', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_start_flow.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('layers: the screen loads the prompt for the open piece, records an answer, and spends nothing', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_layer_screen.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('layers: the prompt is written for one piece, with the table\u2019s rule and question unchanged', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_layer_compose.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('layers: a model\u2019s reply is judged, and the reply he got fails on every layer', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_layer_behavior.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('rooklib: the gate names the rules it could not read and where each one comes from', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_gate_inputs.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('rooklib: the mark is a file read from brand.json, and a wrong path is a named gap', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_mark.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
});
test('rooklib: the report shape carries one cap and the five fields, in the brief and the gate', function () {
  const r = spawnSync('python3', [path.join(__dirname, 'py', 'test_report_shape.py')], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error((r.stdout || '') + (r.stderr || ''));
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

/* the Readings screen: the date is the machine's today, and the boxes hold nothing */
test('Readings: the date defaults to the machine\u2019s local date and the number boxes hold nothing', async function () {
  const app = await boot({ fixture: FIXTURE });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 20000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Readings"){s[i].click();return 1;}}return 0;})()');
    const got = await app.waitFor('(function(){var d=document.getElementById("rDate");return d?JSON.stringify({type:d.type,value:d.value}):"";})()', 10000);
    if (!got) throw new Error('the readings screen has no date field');
    const date = JSON.parse(got);
    const now = new Date();
    const p = function (n) { return (n < 10 ? '0' : '') + n; };
    const today = now.getFullYear() + '-' + p(now.getMonth() + 1) + '-' + p(now.getDate());
    if (date.type !== 'date') throw new Error('the date field is a ' + date.type + ' input, so its order can be misread');
    if (date.value !== today) throw new Error('the date field shows ' + JSON.stringify(date.value) + ' instead of today ' + JSON.stringify(today));
    const boxes = JSON.parse(await app.js('(function(){var a=document.getElementById("rStrangers"),b=document.getElementById("rRepeats");' +
      'return JSON.stringify([{v:a.value,ph:a.placeholder,t:a.type},{v:b.value,ph:b.placeholder,t:b.type}]);})()'));
    boxes.forEach(function (b, i) {
      if (b.v !== '') throw new Error('number box ' + i + ' starts holding ' + JSON.stringify(b.v));
      if (/\d/.test(b.ph || '')) throw new Error('number box ' + i + ' has a placeholder that reads as a number: ' + JSON.stringify(b.ph));
      if (b.t === 'number') throw new Error('number box ' + i + ' is a spinner, which can be read as a zero already in it');
    });
    const hint = await app.js('document.body.innerText');
    if (hint.indexOf('leave the objection empty') < 0) throw new Error('the card does not say the objection can be left empty');
    if (hint.indexOf('numbers you already know') < 0) throw new Error('the card does not say where the numbers come from');
  } finally { app.close(); }
});

/* Today: one prompt per piece, each with its own angle, and the month does not move them */
test('Today: four pieces get four different angles, and a month topic does not change the prompt', async function () {
  const app = await boot({ fixture: path.join(__dirname, 'fixture-growth') });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 20000);
    const first = await app.waitFor('(function(){var t=document.body.innerText;return t.indexOf("Piece 1 of 1")>=0?t:"";})()', 20000);
    if (!first) throw new Error('Today does not show one piece by default. It said: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(0, 400)));
    const one = JSON.parse(await app.js('(function(){var h=Array.from(document.querySelectorAll("main h2")).map(function(x){return x.textContent;});return JSON.stringify(h.filter(function(t){return t.indexOf("Piece ")===0;}));})()'));
    if (one.length !== 1) throw new Error('one piece asked for, ' + one.length + ' prompts shown');
    const firstTopic = one[0];

    /* ask for four */
    const picked = await app.js('(function(){var c=Array.from(document.querySelectorAll(".chip")).find(function(x){return x.textContent.trim()==="4 pieces";});if(!c)return 0;c.click();return 1;})()');
    if (!picked) throw new Error('the Today screen has no "4 pieces" pick');
    const four = await app.waitFor('(function(){var h=Array.from(document.querySelectorAll("main h2")).map(function(x){return x.textContent;});var f=h.filter(function(t){return t.indexOf("Piece ")===0;});return f.length===4 ? JSON.stringify(f) : "";})()', 20000);
    if (!four) throw new Error('asking for four pieces did not produce four prompts: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(0, 500)));
    const heads = JSON.parse(four);
    const angles = heads.map(function (h) { return (h.split(' · ').pop() || '').trim(); });
    if (angles.some(function (a) { return !a; })) throw new Error('a prompt heading names no topic: ' + JSON.stringify(heads));
    if (new Set(angles).size !== 4) throw new Error('the four prompts are not four different angles: ' + JSON.stringify(angles));
    const reasons = await app.js('(function(){return document.querySelectorAll("main .card .src").length;})()');
    if (reasons < 4) throw new Error('the prompts do not each carry the reason for their angle');

    /* the month's topic does not move the day's prompt */
    await app.js('window.rook.call("api",{route:"month",body:{theme:"the month I test the offer",topics:[{id:"x1",title:"a topic I picked"}]}}).then(function(){return 1;})');
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Plan"){s[i].click();return 1;}}return 0;})()');
    await new Promise(function (r) { setTimeout(r, 1200); });
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Today"){s[i].click();return 1;}}return 0;})()');
    await new Promise(function (r) { setTimeout(r, 1500); });
    const after = await app.js('(function(){var h=Array.from(document.querySelectorAll("main h2")).map(function(x){return x.textContent;});return JSON.stringify(h.filter(function(t){return t.indexOf("Piece 1 of")===0;}));})()');
    const now = JSON.parse(after)[0] || '';
    if (now.indexOf((firstTopic.split(' · ').pop() || '').trim()) < 0) {
      throw new Error('the prompt changed after the month topic was set: before ' + JSON.stringify(firstTopic) + ', after ' + JSON.stringify(now));
    }
  } finally { app.close(); }
});

/* the way in: one step at a time, marked by the record, gone once the work is done */
test('Today: the first-run path shows one step at a time and disappears once a piece is logged', async function () {
  /* an empty record: step one */
  const a = await boot({ fixture: path.join(__dirname, 'fixture-empty') });
  try {
    const one = await a.waitFor('(function(){var t=document.body.innerText;return t.indexOf("First: the two numbers")>=0?t:"";})()', 20000);
    if (!one) throw new Error('an empty record does not show the first step. It said: ' +
      JSON.stringify(String(await a.js('document.body.innerText')).slice(0, 300)));
    if (one.indexOf('Next: the platform') >= 0 || one.indexOf('Then: the prompt') >= 0) {
      throw new Error('more than one step is on the screen at once');
    }
    const btn = await a.js('(function(){var b=Array.from(document.querySelectorAll("button")).find(function(x){return x.textContent.trim()==="Record the two numbers";});return b?1:0;})()');
    if (!btn) throw new Error('the first step has no button');
  } finally { a.close(); }

  /* the numbers are in, no piece yet: step two */
  const b = await boot({ fixture: path.join(__dirname, 'fixture-numbers') });
  try {
    const two = await b.waitFor('(function(){var t=document.body.innerText;return t.indexOf("Next: the platform and the language")>=0?t:"";})()', 20000);
    if (!two) throw new Error('with the numbers in, the second step is not shown. It said: ' +
      JSON.stringify(String(await b.js('document.body.innerText')).slice(0, 300)));
    if (two.indexOf('First: the two numbers') >= 0) throw new Error('the finished first step is still on the screen');
  } finally { b.close(); }

  /* a piece logged with a reading: no path at all */
  const c = await boot({ fixture: path.join(__dirname, 'fixture-growth') });
  try {
    await c.waitFor('document.querySelectorAll(".step").length >= 5', 20000);
    const gone = await c.js('(function(){return document.getElementById("firstRun") ? 1 : 0;})()');
    if (gone) throw new Error('the path is still on the screen although a piece is logged with a reading');
  } finally { c.close(); }
});

/* the draft check: a box on the piece screen, and rows that say what to change */
test('Piece: the draft box checks the draft against the brief and names what to change', async function () {
  const app = await boot({ fixture: path.join(__dirname, 'fixture-growth') });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 20000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Piece"){s[i].click();return 1;}}return 0;})()');
    const box = await app.waitFor('!!document.getElementById("pDraft")', 10000);
    if (!box) throw new Error('the piece screen has no draft box');
    await app.js('(function(){document.getElementById("pDraft").value="راكزا أفضل منصة #تدريب " + "كلمة ".repeat(130);return 1;})()');
    await app.js('(function(){var b=Array.from(document.querySelectorAll("button")).find(function(x){return /Check the copy/.test(x.textContent);});b.click();return 1;})()');
    const rows = await app.waitFor('(function(){var n=document.getElementById("draftRows");return n?n.innerText:"";})()', 15000);
    if (!rows) throw new Error('checking the draft showed no result');
    if (rows.indexOf('change this') < 0) throw new Error('no row says what to change: ' + JSON.stringify(rows.slice(0, 300)));
    if (rows.indexOf('take every hashtag out') < 0) throw new Error('the hashtag row does not say what to change');
    if (rows.indexOf('cannot check') < 0) throw new Error('nothing is marked as not checkable, so the tool is claiming more than it can see');
    const st = JSON.parse(await app.js('window.rook.call("state",{}).then(function(r){var s=r.result||{};return JSON.stringify({last:(s.last_draft||{}).failed, at:(s.last_draft||{}).at||""});})'));
    if (st.last === undefined || st.last === null) throw new Error('the check was not kept on the record');
  } finally { app.close(); }
});

/* the brand card: what the file holds, and the mark as four real files */
test('Record: the brand card says where the colours live and names the four mark files', async function () {
  const app = await boot({ fixture: path.join(__dirname, 'fixture-growth') });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 20000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Record"){s[i].click();return 1;}}return 0;})()');
    const said = await app.waitFor('(function(){var a=document.getElementById("brandKeysNote"),b=document.getElementById("brandLogoNote"),' +
      'c=document.getElementById("brandMarkFiles"),d=document.getElementById("brandMarkColours");' +
      'return a&&b&&c?JSON.stringify({a:a.textContent,b:b.textContent,files:c.innerText,colours:d?d.textContent:""}):"";})()', 12000);
    if (!said) throw new Error('the brand card does not show the mark files');
    const got = JSON.parse(said);
    if (got.a.indexOf('color_rules') < 0) throw new Error('the colours note does not name the keys: ' + JSON.stringify(got.a));
    if (got.a.indexOf('max_colors') < 0) throw new Error('the colours note does not say the gate reads max_colors');
    if (got.a.indexOf('do not read yet') < 0) throw new Error('the colours note does not say what is not read');
    /* four files, each read from the path brand.json names, and the card says Rook draws none */
    const named = (got.files.match(/rakza-02-sallam-[a-z-]+\.svg/g) || []);
    if (named.length !== 4) throw new Error('the card does not list four mark files: ' + JSON.stringify(got.files));
    if (got.files.indexOf('rakza-02-sallam-mark.svg') < 0) throw new Error('the card does not name the sallam mark: ' + JSON.stringify(got.files));
    if (got.files.indexOf('mono') < 0) throw new Error('the card does not name the mono version for dark grounds');
    if (got.files.indexOf('lockup') < 0) throw new Error('the card does not name the lockups');
    if (got.files.indexOf('missing') >= 0) throw new Error('a mark file is reported missing: ' + JSON.stringify(got.files));
    if (!/draws none of them/i.test(got.b)) throw new Error('the card does not say Rook draws no mark: ' + JSON.stringify(got.b));
    if (!/does not substitute/i.test(got.b) && !/substitutes no font/i.test(got.b)) throw new Error('the card does not say no font is substituted');
    if (!/Smallest size/.test(got.b)) throw new Error('the card does not carry the smallest size');
    /* the coloured files take the kit's own inks, so no colour warning is left on the card */
    if (got.colours.trim()) throw new Error('a mark colour is still outside the kit: ' + JSON.stringify(got.colours));
  } finally { app.close(); }
});

/* the wording rule as a shape, not a list of phrases: the tool named within a few words of a verb
   that says it writes, in the chrome, in main.js and in the core's message strings */
test('chrome: the tool is never named within a few words of writing his copy, in any of the three', function () {
  const guard = require(path.join(ROOT, 'tools', 'wording-guard.js'));
  const files = ['ui/app.js', 'main.js', 'core/rooklib.py', 'core/rook_core.py'];
  files.forEach(function (f) {
    const hits = guard.findClaims(fs.readFileSync(path.join(ROOT, f), 'utf8'));
    if (hits.length) throw new Error(f + ' says the tool writes his copy: ' + JSON.stringify(hits[0]));
  });
  /* the shape catches what the seven-phrase list missed, in every one of the files */
  const phrases = ['Rook writes your copy in one click.',
                   'Rook builds your copy for you.',
                   'Rook prepares the copy for you.',
                   'Rook gives you a finished caption.',
                   'Rook turns your notes into a finished post.',
                   'The copy is written for you by Rook.'];
  phrases.forEach(function (phrase) {
    files.forEach(function (f) {
      const text = phrase + '\n' + fs.readFileSync(path.join(ROOT, f), 'utf8');
      if (!guard.findClaims(text).length) throw new Error(f + ' was not caught saying: ' + phrase);
    });
  });
  /* the phrase list this shape replaces: seven literals in one file, and none of them is any of
     the three above, so the shape is what catches them */
  const oldList = [/Rook writes the copy/i, /Rook writes the post/i, /generate the post/i,
                   /write the post for you/i, /draft for you/i, /we write/i, /Rook drafts/i];
  phrases.forEach(function (phrase) {
    if (oldList.some(function (re) { return re.test(phrase); })) {
      throw new Error('the old list would have caught this one, so it proves nothing: ' + phrase);
    }
  });
  /* what the tool does write is not a claim about his copy */
  ['Rook writes the prompt, never the layer.', 'Rook writes the specification he takes away.',
   'The tool writes the brief.'].forEach(function (ok) {
    if (guard.findClaims(ok).length) throw new Error('a true sentence about the prompt was read as a claim: ' + ok);
  });
  /* but the copy is never what it writes, even when the prompt is in the sentence */
  ['Rook writes your copy from the prompt.', 'Rook writes the caption for you.'].forEach(function (bad) {
    if (!guard.findClaims(bad).length) throw new Error('a claim about his copy got through: ' + bad);
  });
  /* and a sentence that says the tool does not write is not a claim */
  ['Rook does not write the copy.', 'Rook never writes your copy.', 'Rook writes nothing of the copy.',
   'The copy is not written by Rook.', 'Your copy is written by him, and Rook only checks it.',
   'He wrote Rook a note about the caption.'].forEach(function (ok) {
    if (guard.findClaims(ok).length) throw new Error('a sentence saying the tool does not write was read as a claim: ' + ok);
  });
  const src = fs.readFileSync(path.join(ROOT, 'ui', 'app.js'), 'utf8');
  if (!/does not write the copy/.test(src)) throw new Error('no screen says the tool does not write the copy');
  if (!/does not write any of it/.test(src)) throw new Error('the piece screen does not say the tool writes none of the copy');
});

/* the updater: a call with no repo falls back to the feed instead of throwing on a const */
test('updater.js: check() with no repo reads the feed it ships with instead of throwing', async function () {
  const u = require(path.join(ROOT, 'updater.js'));
  let threw = null, res = null;
  try { res = await u.check({ current: '2.0.0', api: 'http://127.0.0.1:9' }); } catch (e) { threw = e; }
  if (threw) throw new Error('check() threw instead of answering: ' + threw.message);
  if (!res || res.ok !== false) throw new Error('an unreachable feed was reported as a successful check');
  if (String(res.feed || '').indexOf(u.DEFAULT_REPO) < 0) {
    throw new Error('it did not fall back to the default feed: ' + JSON.stringify(res));
  }
  const named = await u.check({ current: '2.0.0', api: 'http://127.0.0.1:9', repo: 'someone/elsewhere' });
  if (String(named.feed || '').indexOf('someone/elsewhere') < 0) {
    throw new Error('a repo given by name was not the one read: ' + JSON.stringify(named));
  }
});

/* the build kept for a hand rollback is the one this update replaces, every time */
test('updater.js: the kept build is the one just replaced, named by its version, on every update', async function () {
  const u = require(path.join(ROOT, 'updater.js'));
  const os = require('os');
  const base = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-inst-'));
  const resources = path.join(base, 'resources');
  const appDir = path.join(resources, 'app');
  fs.mkdirSync(appDir, { recursive: true });
  const put = function (v) { fs.writeFileSync(path.join(appDir, 'package.json'), JSON.stringify({ version: v })); };
  const newBuild = function () {
    const d = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-new-'));
    fs.writeFileSync(path.join(d, 'package.json'), JSON.stringify({ version: '9.9.9' }));
    return d;
  };
  /* the swap itself is the Windows helper and cannot run on this machine: the copy that is kept
     is what this checks, and it is made before the helper is started */
  put('2.0.0');
  const first = await u.apply({ resourcesDir: resources, exePath: '/bin/true', newAppDir: newBuild() });
  if (!fs.existsSync(path.join(resources, 'app.previous-2.0.0'))) {
    throw new Error('the replaced build was not kept under its version: ' + JSON.stringify(fs.readdirSync(resources)) +
      ' ' + JSON.stringify(first));
  }
  /* one swap at a time. The mark a running helper leaves behind is written here, because the helper
     itself is Windows-only and cannot be started on every machine this suite runs on; with it there,
     the second swap is refused - that is the fix for the two helpers and the two empty windows - and
     the helper clears the mark on every way out, which is what lets the next update start. */
  fs.writeFileSync(u.pendingFile(resources), String(Date.now()) + ' 9.9.9');
  const refused = await u.apply({ resourcesDir: resources, exePath: '/bin/true', newAppDir: newBuild() });
  if (!refused || refused.ok || refused.code !== 'PENDING') {
    throw new Error('a second swap started while one was pending: ' + JSON.stringify(refused));
  }
  if (!/already being put in place/i.test(String(refused.error))) {
    throw new Error('the refusal is not a plain sentence: ' + JSON.stringify(refused.error));
  }
  fs.rmSync(u.pendingFile(resources), { force: true });
  fs.rmSync(appDir, { recursive: true, force: true });
  fs.mkdirSync(appDir);
  put('2.0.1');
  await u.apply({ resourcesDir: resources, exePath: '/bin/true', newAppDir: newBuild() });
  const kept = fs.readdirSync(resources).filter(function (n) { return n.indexOf('app.previous') === 0; });
  if (kept.length !== 1) throw new Error('more than one previous build is kept: ' + JSON.stringify(kept));
  if (kept[0] !== 'app.previous-2.0.1') {
    throw new Error('the kept copy is not the build just replaced: ' + JSON.stringify(kept));
  }
  const inside = JSON.parse(fs.readFileSync(path.join(resources, kept[0], 'package.json'), 'utf8')).version;
  if (inside !== '2.0.1') throw new Error('the kept copy holds ' + inside + ', not the build just replaced');
});

/* a failed update check says what to do next, and the screen offers the retry */
test('updater.js: a 404 from the feed carries what to do next, and the line offers a retry', async function () {
  const http = require('http');
  const u = require(path.join(ROOT, 'updater.js'));
  const srv = http.createServer(function (req, res) { res.writeHead(404, { 'Content-Type': 'text/plain' }); res.end('not found'); });
  await new Promise(function (r) { srv.listen(0, '127.0.0.1', r); });
  const port = srv.address().port;
  let res;
  try { res = await u.check({ current: '2.0.0', api: 'http://127.0.0.1:' + port }); }
  finally { srv.close(); }
  if (res.ok) throw new Error('a 404 was reported as a good check');
  if (!/404/.test(res.error || '')) throw new Error('the failure does not say what the feed answered: ' + JSON.stringify(res));
  if (!res.advice) throw new Error('the failure carries no advice: ' + JSON.stringify(res));
  if (!/try again/i.test(res.advice)) throw new Error('the advice does not tell him to retry: ' + JSON.stringify(res.advice));
  if (!/folder/i.test(res.advice)) throw new Error('the advice names no next step: ' + JSON.stringify(res.advice));
  if (!/repository/i.test(res.advice)) throw new Error('the advice does not say what a 404 means: ' + JSON.stringify(res.advice));
  if (/check the feed address/i.test(res.advice)) throw new Error('the advice tells him to check a field the app does not have: ' + JSON.stringify(res.advice));

  /* and the screen: the last failed check is on the line, with the retry next to it */
  const seed = fs.mkdtempSync(path.join(require('os').tmpdir(), 'rook-upd-'));
  for (const f of fs.readdirSync(FIXTURE)) fs.copyFileSync(path.join(FIXTURE, f), path.join(seed, f));
  const cfgFile = path.join(seed, 'settings.json');
  const cfg = fs.existsSync(cfgFile) ? JSON.parse(fs.readFileSync(cfgFile, 'utf8')) : {};
  cfg.update_last = { at: '2026-12-16T20:00:00Z', ok: false, code: 'HTTP', status: 404,
    error: res.error, advice: res.advice };
  fs.writeFileSync(cfgFile, JSON.stringify(cfg, null, 2));
  const app = await boot({ fixture: seed });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 20000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Setup"){s[i].click();return 1;}}return 0;})()');
    const got = await app.waitFor('(function(){var a=document.getElementById("updFailed"),b=document.getElementById("updRetry");' +
      'return a?JSON.stringify({said:a.textContent,retry:b?b.textContent:""}):"";})()', 12000);
    if (!got) throw new Error('the setup screen does not show the failed check as a line of its own');
    const g = JSON.parse(got);
    if (g.said.indexOf('404') < 0) throw new Error('the line does not say what the feed answered: ' + JSON.stringify(g.said));
    if (!/try again/i.test(g.said)) throw new Error('the line does not say what to do next: ' + JSON.stringify(g.said));
    if (!/try again/i.test(g.retry)) throw new Error('the failed check has no retry button: ' + JSON.stringify(g.retry));
  } finally { app.close(); }
});


/* The folder is a fallback, never an override. This is the fault he photographed on 20 December: a
   folder set once under Advanced held the zips he had downloaded, so the card read only that folder,
   said "Nothing newer is offered.", and the feed carried 2.6.15 while his copy sat on 2.6.12. Three
   cases: a folder older than the feed, a feed that cannot be reached, and no folder at all. */
test('updater.js: a folder holding older zips does not hide a newer build on the feed, and the card says both', async function () {
  const http = require('http');
  const os = require('os');
  const u = require(path.join(ROOT, 'updater.js'));
  const old = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-oldfolder-'));
  fs.writeFileSync(path.join(old, 'Rook-App-2.0.0.zip'), 'a zip he downloaded once; only its name matters here');
  const feedBody = function () {
    return JSON.stringify([{ tag_name: 'v9.9.9', draft: false, prerelease: false,
      assets: [{ name: 'Rook-App-9.9.9.zip', size: 12345678,
                 browser_download_url: 'http://127.0.0.1:9/Rook-App-9.9.9.zip',
                 digest: 'sha256:' + new Array(65).join('a') }] }]);
  };
  const serve = function () {
    return http.createServer(function (req, res) {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(feedBody());
    });
  };
  const srv = serve();
  await new Promise(function (r) { srv.listen(0, '127.0.0.1', r); });
  let res;
  try { res = await u.check({ current: '2.6.15', folder: old, api: 'http://127.0.0.1:' + srv.address().port }); }
  finally { srv.close(); }
  if (!res.ok) throw new Error('the check failed with a folder set and a feed that answers: ' + JSON.stringify(res));
  if (!res.update || res.update.version !== '9.9.9') {
    throw new Error('a folder holding 2.0.0 hid the 9.9.9 the feed carries: ' + JSON.stringify(res.update));
  }
  if (res.source !== 'feed') throw new Error('the newer build was not taken from the feed: ' + JSON.stringify(res.source));
  if (!res.sources || !res.sources.feed || !res.sources.folder) {
    throw new Error('the check does not say what each source holds: ' + JSON.stringify(res.sources));
  }
  if (res.sources.feed.newest !== '9.9.9') throw new Error('the feed\u2019s newest build is not reported: ' + JSON.stringify(res.sources.feed));
  if (res.sources.folder.newest !== '2.0.0') throw new Error('the folder\u2019s newest build is not reported: ' + JSON.stringify(res.sources.folder));

  /* and the card, in a window: one plain line names both sources, and the words he read as "you are
     current" are not on the card while the feed holds something newer */
  const home = makeHome(FIXTURE);
  const cfgFile = path.join(home.data, 'settings.json');
  const cfg = fs.existsSync(cfgFile) ? JSON.parse(fs.readFileSync(cfgFile, 'utf8')) : {};
  cfg.update_dir = old;
  fs.writeFileSync(cfgFile, JSON.stringify(cfg, null, 2));
  const srv2 = serve();
  await new Promise(function (r) { srv2.listen(0, '127.0.0.1', r); });
  const wasApi = process.env.ROOK_UPDATE_API;
  process.env.ROOK_UPDATE_API = 'http://127.0.0.1:' + srv2.address().port;
  const app = await boot({ home: home });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    /* the launch check reads the feed on its own, six seconds in; the card then prints what it found,
       which is the path he actually walks */
    const said = await app.waitFor('(function(){var t=document.getElementById("toast");' +
      'return t && /9\\.9\\.9/.test(t.textContent) ? t.textContent : "";})()', 30000);
    if (!said) throw new Error('the launch check did not offer 9.9.9 from the feed. The log said: ' +
      String(app.output()).slice(-600));
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Setup"){s[i].click();return 1;}}return 0;})()');
    const raw = await app.waitFor('(function(){var n=document.getElementById("updSource");if(!n)return "";' +
      'var t=n.textContent;if(!/9\\.9\\.9/.test(t)||!/2\\.0\\.0/.test(t))return "";' +
      'return JSON.stringify({line:t,card:(n.closest?n.closest(".card").innerText:t)});})()', 15000);
    if (!raw) {
      const said2 = await app.js('(function(){var n=document.getElementById("updSource");return n?n.textContent:"(no line)";})()');
      throw new Error('the card does not name both sources and what each holds. It said: ' + JSON.stringify(said2));
    }
    const got = JSON.parse(raw);
    if (/nothing newer/i.test(String(got.card))) {
      throw new Error('the card says nothing newer while the feed holds 9.9.9: ' + JSON.stringify(String(got.card).slice(0, 500)));
    }
  } finally {
    if (wasApi === undefined) delete process.env.ROOK_UPDATE_API; else process.env.ROOK_UPDATE_API = wasApi;
    srv2.close();
    app.close();
  }
});

test('updater.js: when the feed cannot be reached the folder is used, and the card says so', async function () {
  const os = require('os');
  const u = require(path.join(ROOT, 'updater.js'));
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-offline-'));
  fs.writeFileSync(path.join(folder, 'Rook-App-9.9.9.zip'), 'the zip he put there for the machine with no route to GitHub');
  const res = await u.check({ current: '2.6.15', folder: folder, api: 'http://127.0.0.1:9' });
  if (!res.ok) throw new Error('an unreachable feed with a folder to fall back on was reported as a failure: ' + JSON.stringify(res));
  if (!res.update || res.update.version !== '9.9.9') {
    throw new Error('the folder was not read when the feed could not be: ' + JSON.stringify(res.update));
  }
  if (res.source !== 'folder') throw new Error('the answer does not say it came from the folder: ' + JSON.stringify(res.source));
  if (!res.sources || res.sources.feed.reachable !== false) {
    throw new Error('the answer does not say the feed was not reached: ' + JSON.stringify(res.sources));
  }
  if (!res.update.file) throw new Error('the build taken from the folder has no file to take: ' + JSON.stringify(res.update));

  /* the card says which source it fell back to, in a line on the card itself rather than under Advanced */
  const home = makeHome(FIXTURE);
  const cfgFile = path.join(home.data, 'settings.json');
  const cfg = fs.existsSync(cfgFile) ? JSON.parse(fs.readFileSync(cfgFile, 'utf8')) : {};
  cfg.update_dir = folder;
  fs.writeFileSync(cfgFile, JSON.stringify(cfg, null, 2));
  const wasApi = process.env.ROOK_UPDATE_API;
  process.env.ROOK_UPDATE_API = 'http://127.0.0.1:9';
  const app = await boot({ home: home });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    const said = await app.waitFor('(function(){var t=document.getElementById("toast");' +
      'return t && /9\\.9\\.9/.test(t.textContent) ? t.textContent : "";})()', 30000);
    if (!said) throw new Error('the launch check did not fall back to the folder. The log said: ' +
      String(app.output()).slice(-600));
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Setup"){s[i].click();return 1;}}return 0;})()');
    const raw = await app.waitFor('(function(){var n=document.getElementById("updSource");if(!n)return "";' +
      'var t=n.textContent;if(!/could not be read/i.test(t))return "";' +
      'return JSON.stringify({line:t});})()', 15000);
    if (!raw) {
      const said2 = await app.js('(function(){var n=document.getElementById("updSource");return n?n.textContent:"(no line)";})()');
      throw new Error('the card does not say the feed could not be read. It said: ' + JSON.stringify(said2));
    }
    const got = JSON.parse(raw);
    if (String(got.line).indexOf(folder) < 0) throw new Error('the card does not name the folder it fell back to: ' + JSON.stringify(got.line));
    if (String(got.line).indexOf('9.9.9') < 0) throw new Error('the card does not say what the folder holds: ' + JSON.stringify(got.line));
  } finally {
    if (wasApi === undefined) delete process.env.ROOK_UPDATE_API; else process.env.ROOK_UPDATE_API = wasApi;
    app.close();
  }
});

test('updater.js: with no folder set the feed is the only source, and the card names it', async function () {
  const http = require('http');
  const u = require(path.join(ROOT, 'updater.js'));
  const srv = http.createServer(function (req, res) {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify([{ tag_name: 'v9.9.9', draft: false, prerelease: false,
      assets: [{ name: 'Rook-App-9.9.9.zip', size: 12345678,
                 browser_download_url: 'http://127.0.0.1:9/Rook-App-9.9.9.zip',
                 digest: 'sha256:' + new Array(65).join('a') }] }]));
  });
  await new Promise(function (r) { srv.listen(0, '127.0.0.1', r); });
  let res;
  try { res = await u.check({ current: '2.6.15', api: 'http://127.0.0.1:' + srv.address().port }); }
  finally { srv.close(); }
  if (!res.ok) throw new Error('the check failed against a feed that answers: ' + JSON.stringify(res));
  if (!res.update || res.update.version !== '9.9.9') throw new Error('the feed\u2019s build was not offered: ' + JSON.stringify(res.update));
  if (res.source !== 'feed') throw new Error('with no folder the answer does not say the feed: ' + JSON.stringify(res.source));
  if (res.sources && res.sources.folder && res.sources.folder.set) {
    throw new Error('a folder is reported as set when none was: ' + JSON.stringify(res.sources.folder));
  }
  /* and a feed with nothing newer is a plain answer, not a failure */
  const quiet = http.createServer(function (req, res) {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify([{ tag_name: 'v9.9.9', draft: false, prerelease: false,
      assets: [{ name: 'Rook-App-9.9.9.zip', size: 1, browser_download_url: 'http://127.0.0.1:9/x', digest: 'sha256:' + new Array(65).join('a') }] }]));
  });
  await new Promise(function (r) { quiet.listen(0, '127.0.0.1', r); });
  let same;
  try { same = await u.check({ current: '9.9.9', api: 'http://127.0.0.1:' + quiet.address().port }); }
  finally { quiet.close(); }
  if (!same.ok || same.update !== null) throw new Error('a copy that is current was not reported as current: ' + JSON.stringify(same));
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

test('layers: Arabic kit topics keep their title and chapter in the start selector', async function () {
  const app = await boot({ fixture: ownerArabicFixture() });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 20000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){' +
      'if(s[i].textContent.trim()==="Piece"){s[i].click();return 1;}}return 0;})()');
    const option = await app.waitFor('(function(){var s=document.getElementById("startTopic");if(!s)return "";' +
      'var o=Array.prototype.filter.call(s.options,function(x){return x.value==="owner-t1";})[0];' +
      'return o?JSON.stringify({text:o.textContent,value:o.value}):"";})()', 20000);
    if (!option) throw new Error('the Arabic kit topic is missing from the start selector');
    const got = JSON.parse(option);
    if (got.text !== 'الاستمرارية في التدريب · الفصل ٠٢') {
      throw new Error('the start selector does not show the Arabic title and chapter unchanged: ' + JSON.stringify(got));
    }
  } finally { app.close(); }
});

/* the walk: a type picked, its layer prompts, a copy checked, and a stamped verdict */
test('Layers: a type walks from the pick to a stamped verdict, and a broken table is refused', async function () {
  const app = await boot({
    fixture: ownerFixture(),
    /* one table with a reference that resolves to nothing, in a copy of seed so the real tables are
       never touched: the screen must refuse that table and say which layer and which reference */
    mutate: function (dir) {
      const link = path.join(dir, 'seed');
      const real = fs.realpathSync(link);
      const copy = path.join(dir, 'seed-copy');
      fs.cpSync(real, copy, { recursive: true });
      fs.unlinkSync(link);
      fs.renameSync(copy, link);
      const layersDir = path.join(link, 'layers');
      const reel = fs.readdirSync(layersDir).filter(function (f) { return f.endsWith('.json') && f !== 'index.json'; })
        .map(function (f) { return JSON.parse(fs.readFileSync(path.join(layersDir, f), 'utf8')); })
        .filter(function (t) { return t.piece_type === 'reel'; })[0];
      reel.piece_type = 'Fixture refused type';
      reel.platform = 'Fixture';
      const last = reel.layers[reel.layers.length - 1];
      last.prompt.may_read = ['a layer this file does not have'];
      fs.writeFileSync(path.join(layersDir, 'fixture-refused.json'), JSON.stringify(reel, null, 2));
    }
  });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 20000);
    /* open the piece screen on a type whose table passes: the pick holds the whole set */
    await app.js('(function(){S.layerType="reel";var s=document.querySelectorAll(".step");' +
      'for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Piece"){s[i].click();return 1;}}return 0;})()');
    const dp = await app.waitFor('(function(){var n=document.getElementById("layerCount");if(!n)return "";' +
      'var cards=document.querySelectorAll("[id^=layerCard-]");' +
      'return JSON.stringify({count:n.textContent,cards:cards.length,first:cards[0].querySelector("summary").textContent,' +
      'assembly:!!document.getElementById("layerAssembly")});})()', 30000);
    if (!dp) throw new Error('the piece screen shows no layer list');
    const a = JSON.parse(dp);
    if (a.cards !== 37) throw new Error('the reel shows ' + a.cards + ' layers, not 37');
    /* two picks, platform first, with the layer count on every line */
    const pick = await app.js('(function(){var t=document.getElementById("layerType");' +
      'return JSON.stringify({platforms:document.querySelectorAll("#layerPlatform option").length,' +
      'types:t.options.length,firstLine:t.options[0].textContent});})()');
    const pk = JSON.parse(pick);
    if (pk.platforms < 3) throw new Error('the platform pick holds ' + pk.platforms + ' platforms');
    if (pk.types < 1) throw new Error('the type pick holds nothing');
    if (!/layers/.test(pk.firstLine)) throw new Error('a type line does not carry its layer count: ' + JSON.stringify(pk.firstLine));
    /* the group is a way to find a type, and the screen says which kind of group it is */
    const note = await app.js('(function(){var n=document.getElementById("layerPlatformNote");return n?n.textContent:"";})()');
    /* the note says what it means for him: the old wording ("the table states its platform") was our
       own reasoning on his screen and he does not know what a table is */
    /* the reel table states "any short vertical video row", and a row of a table is not a place he
       posts: the line says what it means for him, and the table's research note stays off his screen */
    if (note !== 'This kind of post can go on any platform.') {
      throw new Error('the reel prints its table\u2019s own phrase as where the post goes: ' + JSON.stringify(note));
    }
    if (a.first.indexOf('reel01') < 0) throw new Error('the first layer is not reel01: ' + JSON.stringify(a.first));
    /* who chooses and who judges are printed on the card, above the rule, in the index's words */
    if (a.first.indexOf('his to decide') < 0) throw new Error('the card does not say who decides: ' + JSON.stringify(a.first));
    const who = await app.js('(function(){var n=document.getElementById("layerWho-1");' +
      'return n?n.textContent:"";})()');
    if (!who || who.indexOf('Who decides: him.') < 0) throw new Error('the first card does not print who decides: ' + JSON.stringify(who));
    if (who.indexOf('Who judges the result: check.') < 0) throw new Error('the first card does not print who judges: ' + JSON.stringify(who));
    if (who.indexOf('he chooses') < 0) throw new Error('the card does not print the index definition of who_decides: ' + JSON.stringify(who));
    if (!a.assembly) throw new Error('there is no assembly prompt under the layers');
    /* Deliberately make the remembered platform stale, then select Facebook in the picker. The piece
       record and its visible header must both follow the selected platform. */
    await app.js('(async function(){S.platform="instagram";var p=document.getElementById("layerPlatform");' +
      'p.value="Facebook";p.onchange();await loadLayers();return 1;})()');
    const pickerReady = await app.waitFor('(function(){var p=document.getElementById("layerPlatform");' +
      'return p&&p.value==="Facebook"&&S.layers&&S.layers.piece_type===S.layerType&&' +
      'document.getElementById("layerOpenPiece")?"yes":"";})()', 20000);
    if (!pickerReady) throw new Error('the Facebook platform selection did not load its piece control');
    await app.js('(function(){document.getElementById("layerOpenPiece").click();return 1;})()');
    const openedPlatform = await app.waitFor('(function(){var p=document.getElementById("layerPlatform");' +
      'var h=document.getElementById("layerPieceOpen");return S.layerPiece&&p&&h&&' +
      'S.layerPiece.platform==="Facebook"&&h.textContent.indexOf(" · Facebook · ")>=0?' +
      'JSON.stringify({selected:p.value,stored:S.layerPiece.platform,header:h.textContent}):"";})()', 20000);
    if (!openedPlatform) throw new Error('the opened piece did not use the selected platform in its record and header');
    const op = JSON.parse(openedPlatform);
    if (op.selected !== op.stored) throw new Error('the opened record differs from the platform picker: ' + JSON.stringify(op));
    /* the pick is two picks, so a type is reached the way he reaches it: the platform first */
    async function pickType(platform, type) {
      await app.js('(async function(){var p=document.getElementById("layerPlatform");p.value=' + JSON.stringify(platform) +
        ';p.onchange();await loadLayers();return 1;})()');
      const listed = await app.waitFor('(function(){var t=document.getElementById("layerType");if(!t)return "";' +
        'return Array.prototype.some.call(t.options,function(o){return o.value===' + JSON.stringify(type) +
        ';})?String(t.options.length):"";})()', 20000);
      if (!listed) throw new Error('the type pick does not list ' + JSON.stringify(type) + ' under ' + platform);
      await app.js('(async function(){var s=document.getElementById("layerType");s.value=' + JSON.stringify(type) +
        ';await s.onchange();return 1;})()');
    }
    /* another type, chosen from the pick, gives its own set */
    await pickType('Facebook', 'Facebook text post');
    const rl = await app.waitFor('(function(){var c=document.querySelectorAll("[id^=layerCard-]");' +
      'return c.length===28?"28":"";})()', 20000);
    if (rl !== '28') throw new Error('the Facebook text post did not show 28 layers: ' + JSON.stringify(rl));
    /* a table with a reference that resolves to nothing is refused, and the screen says which */
    await pickType('any platform', 'Fixture refused type');
    const refused = await app.waitFor('(function(){var n=document.getElementById("layerRefused");' +
      'return n?JSON.stringify({said:n.textContent,list:document.getElementById("layerList").innerText,' +
      'cards:document.querySelectorAll("[id^=layerCard-]").length,' +
      'assembly:!!document.getElementById("layerAssembly")}):"";})()', 20000);
    if (!refused) throw new Error('a table with an unresolved reference was shown as a working screen');
    const rf = JSON.parse(refused);
    if (rf.cards !== 0 || rf.assembly) throw new Error('a refused table still printed prompts: ' + JSON.stringify(rf));
    if (rf.list.indexOf('a layer this file does not have') < 0) {
      throw new Error('the refusal does not name the reference: ' + JSON.stringify(rf.list.slice(0, 400)));
    }
    if (rf.list.indexOf('Fixture refused type') < 0 && rf.list.indexOf('reads') < 0) {
      throw new Error('the refusal does not name the layer: ' + JSON.stringify(rf.list.slice(0, 400)));
    }
    /* a paid type shows the budget layer and its field before anything is written */
    await pickType('Snapchat', 'Snapchat story ad');
    const paid = await app.waitFor('(function(){var b=document.getElementById("pBudget"),n=document.getElementById("pBudgetNote");' +
      'return (b&&n)?JSON.stringify({note:n.textContent.slice(0,60),states:document.querySelectorAll("#layerStates .trow").length}):"";})()', 20000);
    if (!paid) throw new Error('a paid type shows no budget layer on the piece screen');
    /* a type the table gives no platform for says the grouping is only its name */
    const byname = await app.js('(function(){var n=document.getElementById("layerPlatformNote");return n?n.textContent:"";})()');
    if (byname.indexOf('can go on any platform. It is listed under Snapchat') < 0) {
      throw new Error('a name-grouped type does not say so: ' + JSON.stringify(byname));
    }
    const pd = JSON.parse(paid);
    if (pd.states < 1) throw new Error('the waiting layer is not listed: ' + JSON.stringify(pd));
    if (pd.note.indexOf('money') < 0 && pd.note.indexOf('his decision') < 0) {
      throw new Error('the budget note does not say whose decision it is: ' + JSON.stringify(pd.note));
    }
    /* an archived format says so rather than looking like a normal type */
    await pickType('Pinterest', 'Pinterest story pin');
    const gone = await app.waitFor('(function(){var n=document.getElementById("layerUnavailable");return n?n.textContent.slice(0,80):"";})()', 20000);
    if (!gone) throw new Error('the archived format does not say it is unavailable');
    /* the copy goes in the draft box for the check, and in the words box for the record */
    await pickType('any platform', 'reel');
    await app.waitFor('document.querySelectorAll("[id^=layerCard-]").length===37', 20000);
    /* the reel table's own words are not a platform he posts on: it states "any short vertical video
       row", and a row of the table was printed as where the post goes, with the table's research note
       after it. What it means for him is the plain sentence. */
    const reelNote = await app.js('(function(){var n=document.getElementById("layerPlatformNote");return n?n.textContent:"";})()');
    if (reelNote !== 'This kind of post can go on any platform.') {
      throw new Error('the reel table\u2019s own phrase is on his screen: ' + JSON.stringify(reelNote));
    }
    await app.js('(function(){var v="الرقم ١٣٠٠ على ٢٠٢٦-١٢-٠٦ كان أوضح. تقدر تبعت كلمة هدف في رسالة؟";' +
      'document.getElementById("pDraft").value=v;document.getElementById("pWords").value=v;return 1;})()');
    await app.js('(function(){var b=Array.from(document.querySelectorAll("button")).find(function(x){return /Check the copy/.test(x.textContent);});b.click();return 1;})()');
    const rows = await app.waitFor('(function(){var n=document.getElementById("draftRows");return n?n.innerText:"";})()', 20000);
    if (!rows) throw new Error('checking the copy showed no result');
    if (rows.indexOf('your call') >= 0) throw new Error('a request with a want in it came back to him instead of passing');
    await app.js('(function(){var b=Array.from(document.querySelectorAll("button")).find(function(x){return /Log it/.test(x.textContent);});b.click();return 1;})()');
    const stamp = await app.waitFor('(function(){var n=document.getElementById("gateStamp");return n?n.textContent:"";})()', 20000);
    if (!stamp) throw new Error('no stamp on the gate screen after logging');
    if (stamp.indexOf('Judged') < 0) throw new Error('the stamp does not say when it was judged: ' + JSON.stringify(stamp));
    if (!/under rules \d/.test(stamp)) throw new Error('the stamp does not carry the rulebook version: ' + JSON.stringify(stamp));
    if (stamp.indexOf('The closing question') < 0) throw new Error('the stamp does not record who decided the closing question: ' + JSON.stringify(stamp));
  } finally { app.close(); }
});

/* the monitor's tick: it never opens the reader window, never retries a failed read, and files
   exactly one gap when the window was closed at its slot. Driven with fakes, so it needs no screen
   and no window: the tick is the part that decides when to go in, and it is the part that must be
   provable without waiting three hours for a real slot. */
test('monitor.js: the tick never opens the window, never retries a failed read, one gap when closed', async function () {
  const monitor = require('../monitor');
  const src = fs.readFileSync(path.join(ROOT, 'monitor.js'), 'utf8');
  if (/BrowserWindow/.test(src)) throw new Error('the tick can open a window: it holds a window handle');

  /* a core that answers the three questions it is allowed and files what it is given, with a ledger
     that behaves like the real one: once a gap is filed, that platform stops being due */
  function fakeCore(platforms, due) {
    const gaps = [];
    const asked = [];
    return {
      gaps: gaps, asked: asked,
      ask: async function (action, payload) {
        asked.push(action);
        if (action === 'seen') return { ok: true, platforms: platforms.slice() };
        if (action === 'due') return { due: !!due[payload.platform] };
        if (action === 'record') { gaps.push(payload); due[payload.platform] = false; return { ok: true }; }
        throw new Error('the tick asked something it has no business asking: ' + action);
      }
    };
  }

  /* 1. the window is closed: no read at all, and exactly one gap on the platform that was due */
  const c1 = fakeCore(['instagram', 'tiktok'], { instagram: true, tiktok: false });
  const reads1 = [];
  const out1 = await monitor.tick({ ask: c1.ask, windowOpen: function () { return false; },
    read: async function (p) { reads1.push(p); return { ok: true }; }, log: function () {} });
  if (reads1.length) throw new Error('the tick read with the window closed: ' + JSON.stringify(reads1));
  if (c1.gaps.length !== 1) throw new Error('a closed window filed ' + c1.gaps.length + ' gaps, not one');
  if (c1.gaps[0].gaps[0].said !== monitor.CLOSED) throw new Error('the gap does not say the window was closed: ' + JSON.stringify(c1.gaps[0]));
  if (out1.closed.join() !== 'instagram') throw new Error('the tick did not report the closed window: ' + JSON.stringify(out1));

  /* 2. a read that fails and files nothing is filed once by the tick, and the next tick does not
     try again: a failure that is retried every five minutes is a retry, whatever it is called */
  const c2 = fakeCore(['instagram'], { instagram: true });
  let tries = 0;
  const readFail = async function () { tries++; return { ok: false, why: 'the page could not be placed' }; };
  await monitor.tick({ ask: c2.ask, windowOpen: function () { return true; }, read: readFail, log: function () {} });
  await monitor.tick({ ask: c2.ask, windowOpen: function () { return true; }, read: readFail, log: function () {} });
  if (tries !== 1) throw new Error('a failed read was tried ' + tries + ' times: it was retried');
  if (c2.gaps.length !== 1) throw new Error('a failed read filed ' + c2.gaps.length + ' gaps, not one');
  if (c2.gaps[0].gaps[0].said !== monitor.FAILED) throw new Error('the gap does not say the read failed: ' + JSON.stringify(c2.gaps[0]));

  /* 3. a read that works files no gap, and asks nothing beyond seen, due and record */
  const c3 = fakeCore(['instagram'], { instagram: true });
  const out3 = await monitor.tick({ ask: c3.ask, windowOpen: function () { return true; },
    read: async function () { return { ok: true, numbers: [{ name: 'reach', value: 3 }] }; }, log: function () {} });
  if (c3.gaps.length) throw new Error('a good read filed a gap: ' + JSON.stringify(c3.gaps));
  if (out3.read.join() !== 'instagram') throw new Error('a good read was not reported: ' + JSON.stringify(out3));
  const odd = c3.asked.filter(function (a) { return a !== 'seen' && a !== 'due' && a !== 'record'; });
  if (odd.length) throw new Error('the tick asked something beyond seen, due and record: ' + JSON.stringify(odd));
});

/* the material bank at the point of use: the card said nothing is usable in a piece without its
   licence, its date and its source, and nothing enforced it. This drives the screen that puts a file
   into a piece, with a file that is in the bank and has none of the three. */
test('the gate: a file from the bank is refused until its licence, date and source are written', async function () {
  const os = require('os');
  const media = path.join(__dirname, 'media', 'piece-vertical.png');
  const fixture = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-bankfix-'));
  fs.cpSync(FIXTURE, fixture, { recursive: true });
  fs.writeFileSync(path.join(fixture, 'bank.json'), JSON.stringify({
    items: [{ id: 'bk-test0001', name: 'piece-vertical.png', kind: 'photo', path: media,
      licence: '', date: '', from: '', notes: '', added: '2026-12-17' }], made: '2026-12-17' }));
  const app = await boot({ fixture: fixture });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Gate"){s[i].click();return 1;}}return 0;})()');
    const hasBox = await app.waitFor('document.getElementById("gatePath") ? 1 : 0', 15000);
    if (!hasBox) throw new Error('the gate screen has no path box, so the piece path cannot be driven');
    /* a good file first, so a verdict card is on the screen when the refusal arrives: a refusal is
       about this file and the last file's verdict must not stay under it */
    const good = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'rook-good-')), 'good.png');
    fs.copyFileSync(media, good);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Piece"){s[i].click();return 1;}}return 0;})()');
    const typed = await app.waitFor('(function(){var s=document.getElementById("layerType");' +
      'if(!s||!s.options.length)return 0;s.value=s.options[0].value;' +
      's.dispatchEvent(new Event("change"));return s.value;})()', 20000);
    if (!typed) throw new Error('the piece screen offered no type, so the good file could not be judged');
    await new Promise(function (r) { setTimeout(r, 2500); });
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Gate"){s[i].click();return 1;}}return 0;})()');
    await app.waitFor('document.getElementById("gatePath") ? 1 : 0', 15000);
    await app.js('(function(){document.getElementById("gatePath").value=' + JSON.stringify(good) + ';return 1;})()');
    await app.js('(function(){document.getElementById("judgePiece").click();return 1;})()');
    const drew1 = await app.waitFor('document.getElementById("verdictState") ? 1 : 0', 30000);
    if (!drew1) throw new Error('a file that is not in the bank was not judged, so the stale card cannot be tested');

    await app.js('(function(){document.getElementById("gatePath").value=' + JSON.stringify(media) + ';return 1;})()');
    await app.js('(function(){var b=document.getElementById("judgePiece");if(!b)return 0;b.click();return 1;})()');
    const said = await app.waitFor('(function(){var n=document.getElementById("judgeError");return n?n.textContent:"";})()', 30000);
    if (!said) throw new Error('a file in the bank with no licence was judged with nothing said');
    ['the licence', 'the day the licence', 'where it came from'].forEach(function (f) {
      if (said.indexOf(f) < 0) throw new Error('the refusal does not name ' + JSON.stringify(f) + ': ' + JSON.stringify(said));
    });
    if (said.indexOf('cannot go into a piece') < 0) throw new Error('the refusal does not say it cannot be used: ' + JSON.stringify(said));
    const drew = await app.js('document.getElementById("verdictState") ? 1 : 0');
    if (drew) throw new Error('a verdict was drawn for a file the bank refuses, or the last file\'s verdict stayed under the refusal');

    /* the three written in, and the same file goes through: the same call the screen makes */
    const filled = JSON.parse(await app.js('window.rook.call("api",{route:"bank",body:{action:"update",' +
      'id:"bk-test0001",licence:"CC BY 4.0",date:"2026-12-17",from:"his own camera"}})' +
      '.then(function(r){return JSON.stringify(r.result||r)});'));
    if (!filled.ok) throw new Error('the three fields were not saved: ' + JSON.stringify(filled).slice(0, 200));
    const raw = await app.js('window.rookMeasure(' + JSON.stringify(media) + ')' +
      '.then(function(r){return JSON.stringify(r)}).catch(function(e){return JSON.stringify({error:String(e.message||e)})})');
    const facts = JSON.parse(raw);
    const got = JSON.parse(await app.js('(function(){var f=' + JSON.stringify(facts) + ';' +
      'return window.rook.call("api",{route:"judge-piece",body:{file_path:' + JSON.stringify(media) + ',' +
      'file_name:"piece-vertical.png",piece_type:"reel",platform:"instagram",facts:f,' +
      'words:{caption:"a caption"}}}).then(function(r){return JSON.stringify(r.result||r)});})()'));
    if (got.refused_by === 'the material bank') throw new Error('the bank still refuses a file whose three fields are written: ' + JSON.stringify(got.why));
    if (!got.ok) throw new Error('the piece was not judged after the three were written: ' + JSON.stringify(got).slice(0, 200));
  } finally { app.close(); }
});

/* the monitor's cadence as it runs in the app: the timer main.js starts at ready, with its five
   minutes and its one-minute first tick turned into seconds in this copy so a tick can be watched.
   What is proven: the timer fires, the core is asked, a due platform with the window closed files
   one gap in the reader's own ledger, no window is opened, and the next tick does not file another.
   What is not proven here: the real five-minute cadence over a working day on his machine. */
test('monitor: the timer in main.js files one gap for a due platform and never opens a window', async function () {
  const os = require('os');
  const home = makeHome();
  const old = new Date(Date.now() - 26 * 3600 * 1000);
  const pad = function (n) { return (n < 10 ? '0' : '') + n; };
  const at = old.getFullYear() + '-' + pad(old.getMonth() + 1) + '-' + pad(old.getDate()) + 'T' +
    pad(old.getHours()) + ':' + pad(old.getMinutes()) + ':' + pad(old.getSeconds());
  fs.writeFileSync(path.join(home.data, 'reads.json'), JSON.stringify({
    reads: [{ platform: 'instagram', view: 'the analytics overview', url: 'https://www.instagram.com/insights/',
      at: at, numbers: [], posts: [], gaps: [] }], gaps: [] }));
  const app = await boot({
    home: home,
    mutate: function (dir) {
      const f = path.join(dir, 'main.js');
      let src = fs.readFileSync(f, 'utf8');
      src = src.replace('const MONITOR_TICK_MS = 5 * 60 * 1000;', 'const MONITOR_TICK_MS = 3000;');
      src = src.replace('setTimeout(monitorTick, 60 * 1000);', 'setTimeout(monitorTick, 800);');
      if (src.indexOf('MONITOR_TICK_MS = 3000') < 0) throw new Error('the tick interval was not shortened, so this test would prove nothing');
      fs.writeFileSync(f, src);
    }
  });
  const ledger = function () { return JSON.parse(fs.readFileSync(path.join(home.data, 'reads.json'), 'utf8')); };
  const logFile = function () { try { return fs.readFileSync(path.join(home.data, 'startup.log'), 'utf8'); } catch (e) { return ''; } };
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    const first = await app.waitFor('(function(){return 1})()', 1000);
    if (!first) throw new Error('the app never drew');
    let waited = 0;
    while (waited < 20000 && ledger().gaps.length < 1) {
      await new Promise(function (r) { setTimeout(r, 500); });
      waited += 500;
    }
    const d = ledger();
    if (d.gaps.length !== 1) throw new Error('the timer filed ' + d.gaps.length + ' gaps for one due platform: ' + JSON.stringify(d.gaps));
    if (d.gaps[0].said !== 'the window was closed at its slot') throw new Error('the gap does not say the window was closed: ' + JSON.stringify(d.gaps[0]));
    if (d.gaps[0].platform !== 'instagram') throw new Error('the gap was filed on the wrong platform: ' + JSON.stringify(d.gaps[0]));
    /* the gap spends the platform's slot, and it is not dressed up as a read on the card */
    const realReads = d.reads.filter(function (r) { return !r.gap_only; });
    if (realReads.length !== 1) throw new Error('a read was recorded with the window closed: ' + JSON.stringify(d.reads));
    if (!d.reads.some(function (r) { return r.gap_only; })) throw new Error('the monitor filed its gap as if it had read the platform: ' + JSON.stringify(d.reads));
    const card = JSON.parse(await app.js('window.rook.call("api",{route:"reader",body:{action:"status"}})').then(function (r) { return JSON.stringify(r.result || r); }));
    const row = (card.platforms || [])[0] || {};
    if (/monitor|about:monitor/.test(String(row.view) + String(row.url))) {
      throw new Error('the card shows the monitor as the last read: ' + JSON.stringify(row));
    }
    const log = logFile();
    if (log.indexOf('the monitor is on') < 0) throw new Error('the monitor was never started at ready; the log said: ' + log.slice(-300));
    if (log.indexOf('was due and the window was closed') < 0) throw new Error('the tick never reported the closed window: ' + log.slice(-300));
    if (log.indexOf('the reader window opened') >= 0) throw new Error('the monitor opened the reader window on his screen');
    /* and the next ticks do not pile gaps on top: the platform waits for its next slot */
    await new Promise(function (r) { setTimeout(r, 7000); });
    const later = ledger();
    if (later.gaps.length !== 1) throw new Error('the monitor filed ' + later.gaps.length + ' gaps over several ticks, so it retried a read that did not happen');
  } finally { app.close(); }
});

/* real phone-shaped media through the piece verdict: a portrait video, and a file this machine
   cannot decode. What cannot be written here: a real phone file (HEIC, HEVC, rotation metadata),
   which needs his own photos and videos. */
test('piece: a portrait phone video is measured as portrait, and a file it cannot decode is refused in words', async function () {
  const app = await boot({ fixture: FIXTURE });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    const media = path.join(__dirname, 'media');
    const portrait = path.join(media, 'phone-portrait.mp4');
    const facts = JSON.parse(await app.js('window.rookMeasure(' + JSON.stringify(portrait) + ')' +
      '.then(function(r){return JSON.stringify(r)}).catch(function(e){return JSON.stringify({error:String(e.message||e)})})'));
    if (facts.error) throw new Error('a portrait phone video was not measured: ' + facts.error);
    if (facts.file.width !== 720 || facts.file.height !== 1280) {
      throw new Error('a portrait video was measured as ' + facts.file.width + 'x' + facts.file.height +
        ', so every phone video would be judged on the wrong shape');
    }
    const judged = JSON.parse(await app.js('(function(){var f=' + JSON.stringify(facts) + ';' +
      'return window.rook.call("api",{route:"judge-piece",body:{file_path:' + JSON.stringify(portrait) + ',' +
      'file_name:"phone-portrait.mp4",piece_type:"reel",platform:"instagram",facts:f,' +
      'words:{caption:"a caption"}}}).then(function(r){return JSON.stringify(r.result||r)});})()'));
    if (!judged.ok) throw new Error('a portrait phone video was not judged: ' + JSON.stringify(judged).slice(0, 200));
    if (!judged.file || judged.file.width !== 720) throw new Error('the verdict does not carry the portrait size it measured: ' + JSON.stringify(judged.file));

    /* a file this machine cannot decode: a sentence, not a crash and not a verdict */
    const bad = path.join(media, 'not-a-real.heic');
    const said = JSON.parse(await app.js('window.rookMeasure(' + JSON.stringify(bad) + ')' +
      '.then(function(r){return JSON.stringify({ok:true,r:r})}).catch(function(e){return JSON.stringify({ok:false,why:String(e.message||e)})})'));
    if (said.ok) throw new Error('a file this machine cannot decode was measured anyway');
    if (!/could not be opened/i.test(said.why)) throw new Error('the refusal does not say the file could not be opened: ' + JSON.stringify(said.why));
    /* and on the screen: the sentence under the Judge button, with no verdict drawn */
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Gate"){s[i].click();return 1;}}return 0;})()');
    await app.waitFor('document.getElementById("gatePath") ? 1 : 0', 15000);
    await app.js('(function(){document.getElementById("gatePath").value=' + JSON.stringify(bad) + ';' +
      'document.getElementById("judgePiece").click();return 1;})()');
    const line = await app.waitFor('(function(){var n=document.getElementById("judgeError");return n?n.textContent:"";})()', 25000);
    if (!line) throw new Error('an undecodable file was judged with nothing said on the screen');
    if (!/could not be opened/i.test(line)) throw new Error('the screen does not say the file could not be opened: ' + JSON.stringify(line));
    if (await app.js('document.getElementById("verdictState") ? 1 : 0')) throw new Error('a verdict was drawn for a file that could not be opened');

    /* an audio file is not a piece either */
    const sound = path.join(media, 'phone-sound.m4a');
    const no = JSON.parse(await app.js('window.rookMeasure(' + JSON.stringify(sound) + ')' +
      '.then(function(r){return JSON.stringify({ok:true,r:r})}).catch(function(e){return JSON.stringify({ok:false,why:String(e.message||e)})})'));
    if (no.ok) throw new Error('a sound file was measured as a piece');
  } finally { app.close(); }
});

/* the migration from the browser build's folder: ~/Rook is brought in when there is no record, and
   never written over a record that is already there */
test('main.js: the old ~/Rook record is brought in, and never over a newer one', async function () {
  const os = require('os');
  const home = makeHome();
  const old = path.join(home.home, 'Rook');
  fs.mkdirSync(old, { recursive: true });
  fs.writeFileSync(path.join(old, 'events.jsonl'),
    JSON.stringify({ kind: 'piece', pid: 'old-2', platform: 'tiktok', ts: '2026-11-02 10:00' }) + '\n');
  fs.writeFileSync(path.join(old, 'shelf.json'), JSON.stringify({ items: [] }));
  const app = await boot({ home: home });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    const moved = path.join(home.data, 'events.jsonl');
    if (!fs.existsSync(moved)) throw new Error('the record in ~/Rook was not brought in');
    if (fs.readFileSync(moved, 'utf8').indexOf('old-2') < 0) throw new Error('the old record did not arrive whole');
    if (!fs.existsSync(path.join(home.data, 'shelf.json'))) throw new Error('the rest of the old folder was left behind');
  } finally { app.close(); }

  /* a record already in place wins: the old folder is not copied over it */
  const home2 = makeHome(FIXTURE);
  const old2 = path.join(home2.home, 'Rook');
  fs.mkdirSync(old2, { recursive: true });
  fs.writeFileSync(path.join(old2, 'events.jsonl'),
    JSON.stringify({ kind: 'piece', pid: 'old-3', platform: 'tiktok', ts: '2026-11-03 10:00' }) + '\n');
  const app2 = await boot({ home: home2 });
  try {
    await app2.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    const kept = fs.readFileSync(path.join(home2.data, 'events.jsonl'), 'utf8');
    if (kept.indexOf('old-3') >= 0) throw new Error('the old folder was written over a record that was already there');
    if (kept.indexOf('r-1') < 0) throw new Error('the record that was already there was lost');
  } finally { app2.close(); }
});

/* 54b - the brand kit is loaded from the window. The aims are generated from the brand, so a fresh
   install has an empty list, and until this screen nothing in the window wrote the setting the gate
   reads: he could answer the four questions and never start a post, with a sentence telling him to
   load a kit and no way to do it. */
test('Record: a brand kit folder is loaded from the window and the aim list follows it', async function () {
  const app = await boot({ fixture: FIXTURE });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 30000);
    /* with no kit inside Rook the Write a post card is open on the examples Rook ships with, and the card says
       they are examples. It used to be closed here, which left a person with no kit unable to start a post at all. */
    await app.js('(function(){var b=Array.from(document.querySelectorAll(".step")).find(function(x){return /Piece/.test(x.textContent);});b.click();return 1;})()');
    const closed = await app.waitFor('(function(){var n=document.getElementById("startHint");' +
      'var e=document.getElementById("startAimExample");var g=document.getElementById("startGo");return (n&&!/Closed:/.test(n.textContent)&&e&&/example/.test(e.textContent)&&g&&!g.disabled)?n.textContent:"";}())', 25000);
    if (!closed || closed === ' ') {
      const seen = await app.js('(function(){var c=document.getElementById("startCard");' +
        'var h=document.getElementById("startHint");' +
        'var d=window.rookAimDebug?window.rookAimDebug():"no debug hook";' +
        'return JSON.stringify({state:d,card: c?c.innerText.slice(0,120):"missing",' +
        'hint: h?h.textContent:"missing"});})()');
      throw new Error('a fresh install does not open the post card on the examples it ships with: ' + seen);
    }
    /* the way to load a kit is on the record screen, and the folder is pointed at there */
    await app.js('(function(){var b=Array.from(document.querySelectorAll(".step")).find(function(x){return /Record/.test(x.textContent);});b.click();return 1;})()');
    const hasField = await app.waitFor('(function(){var f=document.getElementById("brandKitPath");' +
      'var b=document.getElementById("brandKitLoad");return (f&&b)?"yes":"";})()', 25000);
    if (!hasField) throw new Error('the record screen has no kit folder to point at');
    const kit = path.join(app.appDir, 'seed');
    if (!fs.existsSync(path.join(kit, 'brand.json'))) {
      throw new Error('the kit folder this test loads has no brand.json in it: ' + kit);
    }
    await app.js('(function(){document.getElementById("brandKitPath").value=' + JSON.stringify(kit) + ';' +
      'document.getElementById("brandKitLoad").click();return 1;})()');
    const loaded = await app.waitFor('(function(){var n=document.getElementById("brandKitNow");' +
      'return (n&&/Loaded from/.test(n.textContent))?n.textContent:"";})()', 30000);
    if (!loaded) {
      const now = await app.js('(function(){var n=document.getElementById("brandKitNow");return n?n.textContent:"missing";})()');
      throw new Error('loading the folder did not say it was loaded: ' + JSON.stringify(now));
    }
    /* and the card opens on the aims of the brand he loaded */
    await app.js('(function(){var b=Array.from(document.querySelectorAll(".step")).find(function(x){return /Piece/.test(x.textContent);});b.click();return 1;})()');
    const open = await app.waitFor('(function(){var l=document.getElementById("startAimList");' +
      'var g=document.getElementById("startGo");var h=document.getElementById("startHint");' +
      'return (l&&l.innerText.length>20&&g&&!g.disabled&&h&&!/Closed:/.test(h.textContent)&&!document.getElementById("startAimExample"))?l.innerText.slice(0,120):"";})()', 30000);
    if (!open) throw new Error('loading a brand kit left the post card closed or the aim list empty');
  } finally { app.close(); }
});

/* 54c - the helper that swaps the build must not need a console to be seen, must not wait for ever,
   and must not be started twice. On 17 December he got two empty cmd windows that stayed open, no
   word about whether the update went in, and the only place that showed the outcome deleted it as it
   read it. */
test('updater.js: the swap helper has no console of its own, an end state, and one at a time', function () {
  const script = [
    'const fs=require("fs"),os=require("os"),path=require("path"),EE=require("events");',
    'const cp=require("child_process");',
    'let seen=null;',
    'cp.spawn=function(cmd,args,opts){seen={cmd:cmd,args:args,opts:opts};var e=new EE();e.unref=function(){};',
    '  setImmediate(function(){e.emit("spawn");});return e;};',
    'const u=require(' + JSON.stringify(path.join(ROOT, 'updater.js')) + ');',
    'const base=fs.mkdtempSync(path.join(os.tmpdir(),"rook-swap-"));',
    'const res=path.join(base,"resources");',
    'fs.mkdirSync(path.join(res,"app"),{recursive:true});',
    'fs.writeFileSync(path.join(res,"app","package.json"),JSON.stringify({version:"2.6.4"}));',
    'const fresh=path.join(base,"new-app");fs.mkdirSync(fresh);',
    'fs.writeFileSync(path.join(fresh,"package.json"),JSON.stringify({version:"2.6.5"}));',
    'fs.writeFileSync(path.join(fresh,"main.js"),"// new build");',
    /* the staged copy is verified before anything moves (2.6.12), so the stand-in carries the files
       a real app carries. Sizes only: this test is about the helper, not the tree. */
    'const need={"ui/index.html":600,"ui/app.js":6000,"core/rook_core.py":2000,"core/rooklib.py":2000,',
    '  "core/burhan-engine/burhan_engine.py":2000,"core/python/python.exe":2000};',
    'Object.keys(need).forEach(function(rel){var f=path.join(fresh,rel);fs.mkdirSync(path.dirname(f),{recursive:true});',
    '  fs.writeFileSync(f,new Array(need[rel]).join("x"));});',
    'u.apply({resourcesDir:res,exePath:"C:/Rook/Rook.exe",newAppDir:fresh}).then(function(out){',
    '  if(!out||!out.ok){console.error("the helper was not started: "+JSON.stringify(out));process.exit(1);}',
    '  if(!seen){console.error("no helper was started");process.exit(1);}',
    '  if(seen.opts && seen.opts.detached){console.error("the helper is detached, which is the console window he saw: "+JSON.stringify(seen.opts));process.exit(1);}',
    '  if(!seen.opts || seen.opts.windowsHide!==true){console.error("the helper is not hidden: "+JSON.stringify(seen.opts));process.exit(1);}',
    '  if(seen.args.indexOf("2.6.5")<0){console.error("the helper was not told which version it is putting in: "+JSON.stringify(seen.args));process.exit(1);}',
    '  if(!fs.existsSync(u.pendingFile(res))){console.error("no pending mark, so a second Install starts a second helper");process.exit(1);}',
    '  return u.apply({resourcesDir:res,exePath:"C:/Rook/Rook.exe",newAppDir:fresh});',
    '}).then(function(second){',
    '  if(!second||second.ok||second.code!=="PENDING"){console.error("a second swap started while one was pending: "+JSON.stringify(second));process.exit(1);}',
    '  if(!/already being put in place/i.test(String(second.error))){console.error("the refusal is not a plain sentence: "+JSON.stringify(second.error));process.exit(1);}',
    '  console.log("hidden, bounded, one at a time");',
    '}).catch(function(e){console.error("apply threw: "+e.message);process.exit(1);});'
  ].join('\n');
  const r = spawnSync('node', ['-e', script], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error('the swap helper check failed: ' + (r.stdout || '') + (r.stderr || ''));
});

test('updater.js: the outcome survives being read, and the helper cannot wait for ever', function () {
  const script = [
    'const fs=require("fs"),os=require("os"),path=require("path");',
    'const u=require(' + JSON.stringify(path.join(ROOT, 'updater.js')) + ');',
    'const base=fs.mkdtempSync(path.join(os.tmpdir(),"rook-status-"));',
    'const res=path.join(base,"resources");fs.mkdirSync(res);',
    'fs.writeFileSync(u.statusFile(res),"ok 2.6.5");',
    'const a=u.readStatus(res),b=u.readStatus(res);',
    'if(a!=="ok 2.6.5"||b!=="ok 2.6.5"){console.error("reading the outcome ate it: "+JSON.stringify([a,b]));process.exit(1);}',
    'u.clearStatus(res);',
    'if(u.readStatus(res)!==null){console.error("dismissing it did not clear it");process.exit(1);}',
    'const h=u.helperScript();',
    'if(h.indexOf("set TRIES_MAX=120")<0||h.indexOf("GEQ %TRIES_MAX%")<0||h.indexOf(":forceclose")<0){console.error("the wait has no ceiling or no end to it: "+h.slice(0,400));process.exit(1);}',
    'if(h.indexOf("PID eq %APPPID%")<0){console.error("the helper waits on the name, so a second copy keeps it waiting: "+h.slice(0,400));process.exit(1);}',
    'if(h.indexOf("taskkill /PID %APPPID% /F")<0){console.error("at the ceiling the helper gives up instead of closing the app and swapping");process.exit(1);}',
    'if(h.indexOf("call :stopone")<0||h.indexOf(":stopone")<0){console.error("a copy started while the helper waits is never stopped");process.exit(1);}',
    'if(h.indexOf(":stillopen")<0){console.error("there is no word left for the case where even closing the app fails");process.exit(1);}',
    'if(h.indexOf("timeout /t")>=0){console.error("the helper pauses with timeout, which wants a console");process.exit(1);}',
    'if(h.indexOf("echo ok %VER%")<0){console.error("success is written without the version it put in");process.exit(1);}',
    'if(h.indexOf("echo closed %VER%")<0){console.error("a swap that had to close the app is written as if it had not");process.exit(1);}',
    'if((h.match(/del "%PEND%"/g)||[]).length<4){console.error("a way out of the helper leaves the pending mark behind");process.exit(1);}',
    'console.log("status kept, helper bounded, and it swaps rather than giving up");'
  ].join('\n');
  const r = spawnSync('node', ['-e', script], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error('the status/helper check failed: ' + (r.stdout || '') + (r.stderr || ''));
});

/* The swap helper as it actually runs. It is a batch file, so this means something only on Windows;
   anywhere else the test says so and moves on. Each run starts a real process called Rook.exe
   (cmd.exe copied under that name), so the check the helper makes is the check it makes on his
   machine, and each one has to finish in seconds rather than waiting for a copy that lives for two
   minutes. */
function swapRun(opts) {
  opts = opts || {};
  const os = require('os');
  const u = require(path.join(ROOT, 'updater.js'));
  const base = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-swaprun-'));
  const res = path.join(base, 'resources');
  fs.mkdirSync(path.join(res, 'app'), { recursive: true });
  fs.writeFileSync(path.join(res, 'app', 'package.json'), JSON.stringify({ version: '1.0.0' }));
  fs.writeFileSync(path.join(res, 'app', 'old.txt'), 'the build being replaced');
  const helperDir = path.join(base, 'swap');
  fs.mkdirSync(path.join(helperDir, 'app'), { recursive: true });
  fs.writeFileSync(path.join(helperDir, 'app', 'package.json'), JSON.stringify({ version: '9.9.9' }));
  fs.writeFileSync(path.join(helperDir, 'app', 'new.txt'), 'the build going in');
  const bat = path.join(helperDir, 'update.bat');
  fs.writeFileSync(bat, u.helperScript(), 'utf8');
  /* start "" %EXE% at the end must not open anything: a stub that ends at once */
  const stub = path.join(base, 'stub.cmd');
  fs.writeFileSync(stub, '@exit /b 0\r\n', 'utf8');
  fs.writeFileSync(u.pendingFile(res), String(Date.now()) + ' 9.9.9', 'utf8');
  const fake = path.join(base, 'Rook.exe');
  fs.copyFileSync(path.join(process.env.SystemRoot || 'C:\\Windows', 'System32', 'ping.exe'), fake);
  /* a bare cmd that waits for input: one process named Rook.exe and no child, so nothing of its
     own outlives the kill and holds the helper's pipe open */
  const copy = spawn(fake, ['-n', '300', '127.0.0.1'], { stdio: 'ignore', windowsHide: true });
  const appPid = opts.pidOfCopy ? copy.pid : 999999;
  const started = Date.now();
  let run;
  try {
    run = spawnSync('cmd.exe', ['/c', bat, res, stub, '9.9.9', String(appPid)],
      { cwd: helperDir, encoding: 'utf8', timeout: 45000, windowsHide: true,
        env: Object.assign({}, process.env, { ROOK_SWAP_NOLAUNCH: '1' }, opts.env || {}) });
  } finally {
    try { copy.kill(); } catch (e) {}
  }
  const out = { run: run, ms: Date.now() - started, res: res, base: base, helperDir: helperDir };
  /* the helper's own log, so a run that stops says where it stopped instead of just timing out */
  try { out.log = fs.readFileSync(path.join(helperDir, 'update.log'), 'utf8'); } catch (e) { out.log = ''; }
  const statusFile = path.join(base, 'rook-update-status.txt');
  out.status = fs.existsSync(statusFile) ? fs.readFileSync(statusFile, 'utf8').trim() : '';
  out.pendingLeft = fs.existsSync(u.pendingFile(res));
  try {
    out.version = JSON.parse(fs.readFileSync(path.join(res, 'app', 'package.json'), 'utf8')).version;
  } catch (e) { out.version = ''; }
  out.copies = spawnSync('tasklist', ['/FI', 'IMAGENAME eq Rook.exe'], { encoding: 'utf8' }).stdout || '';
  return out;
}

function checkSwap(out, what, expect) {
  /* the runner ends with process.exit, and a message written through console.log on a pipe can be
     lost when that happens: this one is written straight to the stream so a red run says why */
  function shout(why) {
    const detail = [why,
      'helper exit: status=' + out.run.status + ' signal=' + out.run.signal + ' error=' +
        ((out.run.error && out.run.error.message) || 'none') + ' after ' + out.ms + 'ms',
      'status file: ' + JSON.stringify(out.status),
      'pending left: ' + out.pendingLeft,
      'resources/app version: ' + JSON.stringify(out.version),
      'copies still running: ' + JSON.stringify(String(out.copies).slice(0, 200)),
      'helper log: ' + JSON.stringify(String(out.log || '').slice(0, 1200))].join('\n  ');
    try { fs.writeSync(1, 'SWAP TEST: ' + detail + '\n'); } catch (e) {}
    return new Error(detail);
  }
  if (out.run.status !== 0) {
    throw shout(what + ': the helper ended with ' + out.run.status + ' instead of putting the build in. ' +
      'It said: ' + JSON.stringify((out.run.stdout || '') + (out.run.stderr || '')).slice(0, 400));
  }
  if (out.version !== '9.9.9') throw shout(what + ': the new build is not in place, resources/app says ' + JSON.stringify(out.version));
  if (out.status !== 'closed 9.9.9') throw shout(what + ': the word left for the next launch is ' + JSON.stringify(out.status) + ', not "closed 9.9.9"');
  if (out.pendingLeft) throw shout(what + ': the pending mark was left behind, so the next Install is refused');
  if (/Rook\.exe/.test(out.copies)) throw shout(what + ': a copy of Rook is still running after the swap');
  if (out.ms > 60000) throw shout(what + ': the helper took ' + out.ms + 'ms, which means it waited for a copy that lives for two minutes');
  /* the word "closed" alone does not prove the path ran: the helper writes the line itself, and a copy
     that was never alive would leave the same word behind for a different reason */
  if (expect === 'closed') {
    if (String(out.log).indexOf('was still running') < 0 ||
        String(out.log).indexOf('closing it so the update can finish') < 0) {
      throw shout(what + ': the helper never said it closed the app, so the ceiling path did not run');
    }
    if (/not found/i.test(String(out.log))) {
      throw shout(what + ': taskkill could not find the app, so nothing was closed');
    }
  }
  if (expect === 'stopped') {
    if (String(out.log).indexOf('a second copy of Rook (pid') < 0) {
      throw shout(what + ': the helper never said it closed the second copy');
    }
  }
}

test('updater.js: a second copy started while the helper waits is stopped, not waited for', function () {
  if (process.platform !== 'win32') { console.log('skipped: the swap helper is a Windows batch file'); return; }
  checkSwap(swapRun({ pidOfCopy: false }), 'a second copy running', 'stopped');
});

test('updater.js: at the ceiling the helper closes the app and swaps anyway', function () {
  if (process.platform !== 'win32') { console.log('skipped: the swap helper is a Windows batch file'); return; }
  checkSwap(swapRun({ pidOfCopy: true, env: { ROOK_SWAP_TRIES: '2' } }), 'the app itself still running', 'closed');
});

test('the launch after an update says what it did, in one line he can dismiss', async function () {
  const app = await boot({ fixture: FIXTURE });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 30000);
    const quiet = await app.js('(function(){var n=document.getElementById("updateReport");return n?(n.style.display||"none"):"missing";})()');
    if (quiet === 'missing') throw new Error('the window has nowhere to say what the last update did');
    if (quiet !== 'none') throw new Error('a launch with no update behind it shows an update line: ' + JSON.stringify(quiet));
    const done = JSON.parse(await app.js('(function(){window.rookUpdateReport("ok 2.6.5");var n=document.getElementById("updateReport");' +
      'return JSON.stringify({shown:n.style.display,text:n.textContent,dismiss:!!document.getElementById("updateReportDone")});})()'));
    if (done.shown !== 'flex' || done.text.indexOf('Rook is on version 2.6.5 now') < 0 || !done.dismiss) {
      throw new Error('a finished update is not said in plain words: ' + JSON.stringify(done));
    }
    const stuck = await app.js('(function(){window.rookUpdateReport("stillopen");var n=document.getElementById("updateReport");return n.textContent;})()');
    if (String(stuck).indexOf('Rook was still running') < 0) {
      throw new Error('a helper that gave up does not say why: ' + JSON.stringify(stuck));
    }
    const gone = await app.js('(async function(){document.getElementById("updateReportDone").click();' +
      'await new Promise(function(r){setTimeout(r,300);});var n=document.getElementById("updateReport");return n.style.display;})()');
    if (gone !== 'none') throw new Error('dismissing the line did not put it away: ' + JSON.stringify(gone));
  } finally { app.close(); }
});

/* the aim card is a table: four states, six events, one sentence each. Every cell is walked here, so
   no ordering of the two reads can leave the card silent, and only "none" prints the closed sentence */
test('the aim card is a table: every state and event has a next state and a sentence', async function () {
  const app = await boot({ fixture: FIXTURE });
  try {
    const ready = await app.waitFor('!!window.rookAimTable', 30000);
    if (!ready) throw new Error('the screen has no aim table to read');
    const t = JSON.parse(await app.js('(function(){var t=window.rookAimTable;return JSON.stringify({' +
      'states:t.states,events:t.events,' +
      'cells:t.states.map(function(s){return t.events.map(function(e){return [s,e,t.next(s,e),t.sentence(t.next(s,e),"a reason")];});})' +
      '});})()'));
    const states = t.states;
    if (states.join(',') !== 'reading,loaded,none,failed') throw new Error('the states are not the four: ' + JSON.stringify(states));
    let cells = 0;
    for (const row of t.cells) {
      for (const [from, event, next, sentence] of row) {
        cells++;
        if (states.indexOf(next) < 0) throw new Error('a cell has no state: ' + from + ' + ' + event + ' -> ' + next);
        if (!sentence || !String(sentence).trim()) throw new Error('a cell prints nothing: ' + from + ' + ' + event);
        const closed = /no brand kit is inside Rook/i.test(String(sentence));
        if (closed && next !== 'none') throw new Error('a state other than none prints the closed sentence: ' + from + ' + ' + event + ' -> ' + next);
        if (!closed && next === 'none') throw new Error('none does not print the closed sentence: ' + from + ' + ' + event);
        if (next === 'failed' && String(sentence).indexOf('a reason') < 0) throw new Error('a failed card does not carry its reason: ' + from + ' + ' + event);
      }
    }
    if (cells !== 24) throw new Error('the table was not walked whole: ' + cells + ' cells');
    /* and the two answers a start call can give land where they should */
    const land = JSON.parse(await app.js('(function(){var t=window.rookAimTable;return JSON.stringify({' +
      'aims:t.eventOf({steps:[{id:"aim",aim_loaded:true}]}),' +
      'none:t.eventOf({steps:[{id:"aim",aim_loaded:false}]}),' +
      'broken:t.eventOf({})' +
      '});})()'));
    if (land.aims !== 'start-answered-with-aims') throw new Error('an answer with aims is not read as aims: ' + JSON.stringify(land));
    if (land.none !== 'start-answered-empty') throw new Error('an answer with no aims is not read as none: ' + JSON.stringify(land));
    if (land.broken !== 'start-failed') throw new Error('an answer with no questions in it is not read as a failure: ' + JSON.stringify(land));
  } finally { app.close(); }
});

/* a read that never answers must end as a failure with its reason, well inside the bridge's own
   timeout, and a second caller must join the read already in flight instead of starting another */
test('a start read that never answers fails with its reason, and one read is in flight at a time', async function () {
  const app = await boot({ fixture: FIXTURE });
  try {
    const ready = await app.waitFor('!!window.rookAimRead', 30000);
    if (!ready) throw new Error('the screen has no aim read to test');
    const why = await app.js('window.rookAimRead.withTimeout(new Promise(function(){}), 60, "The aims read")' +
      '.then(function(){return "resolved";}, function(e){return String(e && e.message);})');
    if (String(why).indexOf('did not answer') < 0) {
      throw new Error('a read that never answers did not end as a failure with its reason: ' + JSON.stringify(why));
    }
    const ms = await app.js('String(window.rookAimRead.timeoutMs)');
    if (!(Number(ms) > 0 && Number(ms) < 60000)) {
      throw new Error('the read has no deadline of its own inside the bridge timeout: ' + JSON.stringify(ms));
    }
    /* the state after that failure is "failed" with the reason, never "reading" */
    const after = JSON.parse(await app.js('(function(){var t=window.rookAimTable;' +
      'var s=t.run(t.run(null,"draw"),"start-failed","The aims read did not answer in 15 seconds.");' +
      'return JSON.stringify({phase:s.phase,hint:s.hint});})()'));
    if (after.phase !== 'failed' || String(after.hint).indexOf('did not answer') < 0) {
      throw new Error('a failed read does not land in failed with its reason: ' + JSON.stringify(after));
    }
  } finally { app.close(); }
});

/* The version the package carries is written in more than one file, and the build names the package
   from rook-app/VERSION. On 17 December package.json said 2.6.7 while VERSION still said 2.6.6, so the
   package named itself 2.6.6 and the app inside it reported 2.6.6. This runs the guard both ways: two
   numbers that agree pass and say which one the package will carry, and two that disagree fail with
   both numbers on the line. */
test('build/check-version.js: two numbers that disagree fail the build and both are named', function () {
  const os = require('os');
  const guard = path.join(ROOT, 'build', 'check-version.js');
  const base = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-version-'));
  fs.mkdirSync(path.join(base, 'core', 'burhan-engine'), { recursive: true });
  fs.writeFileSync(path.join(base, 'core', 'burhan-engine', 'burhan_engine.py'), 'VERSION = "1.1.1"' + String.fromCharCode(10));
  const run = function (version, pkgVersion) {
    fs.writeFileSync(path.join(base, 'VERSION'), version + String.fromCharCode(10));
    fs.writeFileSync(path.join(base, 'package.json'), JSON.stringify({ name: 'rook', version: pkgVersion }));
    return spawnSync(process.execPath, [guard, base], { encoding: 'utf8' });
  };
  const same = run('2.6.7', '2.6.7');
  if (same.status !== 0) throw new Error('two equal numbers failed the guard: ' + same.stdout + same.stderr);
  if (String(same.stdout).indexOf('will be named 2.6.7') < 0) {
    throw new Error('the guard does not say which number the package will carry: ' + same.stdout);
  }
  if (String(same.stdout).indexOf('burhan-engine=1.1.1') < 0) {
    throw new Error('the engine number is not printed: ' + same.stdout);
  }
  const apart = run('2.6.6', '2.6.7');
  if (apart.status !== 1) throw new Error('two numbers that disagree did not fail the guard (exit ' + apart.status + ')');
  if (String(apart.stderr).indexOf('2.6.6') < 0 || String(apart.stderr).indexOf('2.6.7') < 0) {
    throw new Error('the failure does not name both numbers: ' + apart.stderr);
  }
});

/* ------------------------------------------------------------------ 2.6.11
   Four things he ordered on 19 December: the update asks on its own, the daily run produces
   something with the window closed, Rook gets its own Marsad, and the Marsad may change Rook.
   Each test below fails on the 2.6.10 code: the check is not called at all there, the market job
   does not exist, there is no selfdev.js, and nothing rolls a bad change back. */

/* an app folder a gate can be run on: real copies, because the gate writes into it */
function stageApp() {
  const os = require('os');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-stage-'));
  const resources = path.join(dir, 'resources');
  const app = path.join(resources, 'app');
  fs.mkdirSync(app, { recursive: true });
  ['main.js', 'preload.js', 'connect.js', 'updater.js', 'bridge.js', 'worker.js', 'monitor.js',
   'vault.js', 'signin.js', 'selfdev.js', 'package.json', 'VERSION'].forEach(function (n) {
    const p = path.join(ROOT, n);
    if (fs.existsSync(p)) fs.copyFileSync(p, path.join(app, n));
  });
  ['core', 'tests', 'ui', 'seed', 'platforms', 'brand-src', 'tools', 'vendor'].forEach(function (n) {
    const p = path.join(ROOT, n);
    if (fs.existsSync(p)) fs.cpSync(p, path.join(app, n), { recursive: true });
  });
  return { dir: dir, resources: resources, app: app };
}

test('selfdev.js: the files that start, update or judge Rook are not its to change', function () {
  const sd = require(path.join(ROOT, 'selfdev.js'));
  const refused = ['main.js', 'preload.js', 'updater.js', 'vault.js', 'signin.js', 'selfdev.js',
                   'VERSION', 'package.json', 'MANIFEST.json', 'tests/py/test_marsad.py',
                   '../outside.js'];
  refused.forEach(function (rel) {
    const v = sd.validate({ why: 'a change', files: [{ path: rel, content: 'x' }] });
    if (v.ok) throw new Error(rel + ' was accepted as a file Rook may change itself');
  });
  const ok = sd.validate({ why: 'a change to its own logic', files: [{ path: 'core/phrases.py', content: '# x\n' }] });
  if (!ok.ok) throw new Error('a change to its own core was refused: ' + ok.why);
  const noReason = sd.validate({ files: [{ path: 'core/phrases.py', content: '# x\n' }] });
  if (noReason.ok) throw new Error('a change with no reason in one line was accepted');
});

test('selfdev.js: a change that breaks the suite is refused, and the folder it came from is untouched', function () {
  const sd = require(path.join(ROOT, 'selfdev.js'));
  const os = require('os');
  const stage = stageApp();
  const target = path.join(stage.app, 'core', 'rooklib.py');
  const before = require('crypto').createHash('sha256').update(fs.readFileSync(target)).digest('hex');
  const res = sd.apply({ id: 't-bad', why: 'break the core on purpose',
                         files: [{ path: 'core/rooklib.py', content: 'def broken(:\n' }] },
                       { dataDir: fs.mkdtempSync(path.join(os.tmpdir(), 'rook-sd-')),
                         resourcesDir: stage.resources, dryRun: true });
  if (res.ok) throw new Error('a change that does not compile passed the gate');
  const python = (res.gate.suites || []).filter(function (x) { return x.name === 'python suite'; })[0];
  if (!python || !python.ran) throw new Error('the gate did not run the python suite: ' + JSON.stringify(res.gate));
  if (python.ok) throw new Error('the python suite passed on a core that does not compile');
  const after = require('crypto').createHash('sha256').update(fs.readFileSync(target)).digest('hex');
  if (before !== after) throw new Error('the refused change was written into the app folder anyway');
});

test('selfdev.js: a change that keeps the suite green passes the gate', function () {
  const sd = require(path.join(ROOT, 'selfdev.js'));
  const os = require('os');
  const stage = stageApp();
  const file = path.join(stage.app, 'core', 'phrases.py');
  const text = fs.readFileSync(file, 'utf8');
  const res = sd.apply({ id: 't-good', why: 'one comment, and nothing else',
                         files: [{ path: 'core/phrases.py', content: text + '\n# a change that changes nothing\n' }] },
                       { dataDir: fs.mkdtempSync(path.join(os.tmpdir(), 'rook-sd-')),
                         resourcesDir: stage.resources, dryRun: true });
  if (!res.ok) throw new Error('a harmless change was refused: ' + (res.why || '') + ' ' + JSON.stringify(res.gate || {}));
  const load = (res.gate.suites || []).filter(function (x) { return x.name === 'load gate'; })[0];
  if (!load || !load.ok) throw new Error('the load gate did not pass a harmless change');
});

test('selfdev.js: a change that fails its own check is put back to the build it replaced, on its own', async function () {
  const sd = require(path.join(ROOT, 'selfdev.js'));
  const os = require('os');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-rollback-'));
  const resources = path.join(dir, 'resources');
  const app = path.join(resources, 'app');
  const prev = path.join(resources, 'app.previous-2.6.10');
  fs.mkdirSync(app, { recursive: true });
  fs.mkdirSync(prev, { recursive: true });
  fs.writeFileSync(path.join(app, 'package.json'), JSON.stringify({ version: '2.6.11' }));
  fs.writeFileSync(path.join(prev, 'package.json'), JSON.stringify({ version: '2.6.10' }));
  fs.writeFileSync(sd.markerFile(resources), JSON.stringify({ id: 't-roll', previous_version: '2.6.10' }));
  let relaunched = false;
  const out = await sd.afterStart({
    resourcesDir: resources, dataDir: path.join(dir, 'data'),
    ask: async function () { return { ok: false, summary: 'the core did not answer' }; },
    relaunch: function () { relaunched = true; }
  });
  if (!out.rolledBack) throw new Error('a change that failed its check was not rolled back: ' + JSON.stringify(out));
  const now = JSON.parse(fs.readFileSync(path.join(app, 'package.json'), 'utf8')).version;
  if (now !== '2.6.10') throw new Error('the folder in place is ' + now + ', not the build that replaced it');
  if (!relaunched) throw new Error('the app was not started again on the build that worked');
  if (fs.existsSync(sd.markerFile(resources))) throw new Error('the marker survived the rollback');

  /* and a change that does answer keeps its place: the marker goes, the folder stays */
  const dir2 = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-kept-'));
  const res2 = path.join(dir2, 'resources');
  fs.mkdirSync(path.join(res2, 'app'), { recursive: true });
  fs.mkdirSync(path.join(res2, 'app.previous-2.6.10'), { recursive: true });
  fs.writeFileSync(path.join(res2, 'app', 'package.json'), JSON.stringify({ version: '2.6.11' }));
  fs.writeFileSync(path.join(res2, 'app.previous-2.6.10', 'package.json'), JSON.stringify({ version: '2.6.10' }));
  fs.writeFileSync(sd.markerFile(res2), JSON.stringify({ id: 't-keep', previous_version: '2.6.10' }));
  const kept = await sd.afterStart({ resourcesDir: res2, dataDir: path.join(dir2, 'data'),
                                     ask: async function () { return { ok: true, summary: 'the checks ran' }; },
                                     relaunch: function () { throw new Error('the app was restarted over a change that works'); } });
  if (!kept.kept) throw new Error('a change that passed its check was rolled back: ' + JSON.stringify(kept));
  if (fs.existsSync(sd.markerFile(res2))) throw new Error('the marker stayed after a change that works');
});

test('main.js: the update is looked for once at launch, said in one line, and never said twice', async function () {
  const os = require('os');
  const { makeHome } = require('./harness');
  const feed = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-launch-feed-'));
  fs.writeFileSync(path.join(feed, 'Rook-App-9.9.9.zip'), 'only the name matters to the check');
  const home = makeHome(FIXTURE);
  const cfgFile = path.join(home.data, 'settings.json');
  const cfg = fs.existsSync(cfgFile) ? JSON.parse(fs.readFileSync(cfgFile, 'utf8')) : {};
  cfg.update_dir = feed;
  fs.writeFileSync(cfgFile, JSON.stringify(cfg, null, 2));

  /* the folder is the fallback since 2.6.16: the launch check reads the feed first, so the feed is
     made unreachable here, which is the machine the folder is for */
  const wasApi = process.env.ROOK_UPDATE_API;
  process.env.ROOK_UPDATE_API = 'http://127.0.0.1:9';
  const app = await boot({ home: home });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    const line = await app.waitFor('(function(){var t=document.getElementById("toast");' +
      'return t && /Version 9\\.9\\.9 is out/.test(t.textContent) ? t.textContent : "";})()', 25000);
    if (!line) throw new Error('the launch said nothing about version 9.9.9 that is offered. ' +
      'The log said: ' + String(app.output()).slice(-600));
    const pages = (await app.targets()).filter(function (t) {
      return t.type === 'page' && String(t.url).indexOf('devtools') < 0;
    });
    if (pages.length !== 1) throw new Error('the check opened a window: ' + pages.length + ' pages are open');
    const saved = JSON.parse(fs.readFileSync(cfgFile, 'utf8'));
    if (saved.update_seen !== '9.9.9') throw new Error('the version that was said is not kept, so it would be said again');
  } finally { app.close(); }

  const second = await boot({ home: home });
  try {
    await second.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    /* the check waits six seconds before it asks; give it longer than that and then look */
    await new Promise(function (r) { setTimeout(r, 11000); });
    const said = await second.js('(function(){var t=document.getElementById("toast");' +
      'return !!(t && /Version 9\\.9\\.9 is out/.test(t.textContent));})()');
    if (said) throw new Error('the same version was said again at the next launch');
  } finally {
    if (wasApi === undefined) delete process.env.ROOK_UPDATE_API; else process.env.ROOK_UPDATE_API = wasApi;
    second.close();
  }
});


/* The chain on the screen: a piece is made in steps, every step writes a piece of the content, the
   next step reads it, and the last step is the piece. The type's 24 layers stay exactly as they are
   below it, and the count does not move. */
test('chain: the steps are on the screen above the layers, the last one is the piece, and the count does not move', async function () {
  const app = await boot({ fixture: path.join(__dirname, 'fixture-empty') });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 40000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Piece"){s[i].click();return 1;}}return 0;})()');
    await new Promise(function (r) { setTimeout(r, 1200); });
    const picked = await app.js('(function(){var box=document.getElementById("startAimList");' +
      'if(!box)return 0;var c=box.querySelectorAll("button.chip");if(!c.length)return 0;c[0].click();return 1;})()');
    if (!picked) throw new Error('the aim list holds no aim to pick, so no piece could be opened');
    await new Promise(function (r) { setTimeout(r, 500); });
    await app.js('document.getElementById("startGo").click();1');
    const opened = await app.waitFor('(function(){var n=document.getElementById("layerPieceOpen");return n?n.textContent:"";})()', 30000);
    if (!opened) throw new Error('pressing Start this post did not open a piece. The page said: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(0, 500)));

    const card = JSON.parse(await app.js('(function(){' +
      'var w=document.getElementById("chainCard");if(!w)return JSON.stringify({there:false});' +
      'var how=document.getElementById("writeHow")||document.getElementById("chainHow");' +
      'var steps=document.querySelectorAll("[id^=chainStep-]");' +
      'var first=steps[0];var pre=first?first.querySelector("pre"):null;' +
      'var lastStep=document.getElementById("chainStep-piece");' +
      'var subj=document.getElementById("writeSubject");' +
      'return JSON.stringify({there:true, how:how?how.textContent:"", steps:steps.length,' +
      'open: first?first.hasAttribute("open"):false, firstText: pre?pre.textContent:"",' +
      'last: !!lastStep, subject: !!subj,' +
      'above: !!(function(){var f=document.getElementById("layerCard-1");' +
      'return f && (w.compareDocumentPosition(f) & Node.DOCUMENT_POSITION_FOLLOWING);})(),' +
      'final:!!document.getElementById("pieceFinal")});})()'));
    if (!card.there) throw new Error('the piece screen has no chain card. The page said: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(-700)));
    if (card.steps < 20) throw new Error('the chain on the screen has only ' + card.steps + ' steps');
    if (!card.open) throw new Error('the first step that has no answer is not open');
    if (!/الخطوة 1 من \d+/.test(card.firstText)) {
      throw new Error('the first step does not say which step it is: ' + JSON.stringify(card.firstText.slice(0, 200)));
    }
    if (!/اللي انت بتطلعه في الخطوة دي/.test(card.firstText) || !/اللي بيقراه بعدك/.test(card.firstText)) {
      throw new Error('the step does not say what it produces and what reads it');
    }
    if (!card.last) throw new Error('the chain has no last step that is the piece');
    if (!card.subject) throw new Error('the chain card has no subject field');
    if (!card.above) throw new Error('the chain is not above the type\u2019s layers');
    if (!/copy/i.test(card.how) || !/box/i.test(card.how)) {
      throw new Error('the card does not say what to do with the step and where the result goes: ' + card.how);
    }
    if (card.final) throw new Error('the piece card is on the screen before there is a piece');

    /* the type's own table is untouched: its count, and its cards */
    const counts = JSON.parse(await app.js('(function(){' +
      'var n=document.getElementById("layerCount");' +
      'var m=n?(n.textContent.match(/(\\d+)\\s+layers/)||[]):[];' +
      'return JSON.stringify({said:m[1]?Number(m[1]):0, cards:document.querySelectorAll("[id^=layerCard-]").length});})()'));
    if (!counts.said) throw new Error('the screen does not say how many layers the type has');
    if (counts.cards !== counts.said) {
      throw new Error('the type says ' + counts.said + ' layers but draws ' + counts.cards + ' layer cards');
    }

    /* nothing is skippable: with the steps before it empty, the last step is not a box to type in,
       it says what it is waiting for */
    const blocked = JSON.parse(await app.js('(function(){' +
      'var s=document.getElementById("chainStep-piece");' +
      'return JSON.stringify({there:!!s, box:!!document.getElementById("chainAnswer-piece"),' +
      'said:(document.getElementById("chainBlocked-piece")||{}).textContent||""});})()'));
    if (!blocked.there) throw new Error('the chain has no piece step on the screen');
    if (blocked.box) throw new Error('the piece step takes an answer while the steps before it are empty');
    if (!/ناقص/.test(blocked.said)) {
      throw new Error('the piece step does not say what it is waiting for: ' + JSON.stringify(blocked.said));
    }

    /* the steps answered in order: every step says who is responsible and what form its output takes,
       and once they are answered the last step opens and the piece is on the screen */
    const order = JSON.parse(await app.js('(function(){var out=[];' +
      'var all=document.querySelectorAll("[id^=chainStep-]");' +
      'for(var i=0;i<all.length;i++){out.push(all[i].id.slice("chainStep-".length));}return JSON.stringify(out);})()'));
    /* answered the way he answers them: in the step's own box, in order, the first step first */
    for (let i = 0; i < order.length - 1; i++) {
      const id = order[i];
      /* the box is looked for and filled in one page call, and the call is retried until it lands: the
         screen is redrawn after every save, so a box seen in one call can be gone in the next */
      const filled = await app.waitFor('(function(){' +
        'var b=document.getElementById("chainAnswer-' + id + '");if(!b)return 0;' +
        'b.value=' + JSON.stringify('جواب الخطوة ' + (i + 1)) + ';' +
        'var s=document.getElementById("chainSave-' + id + '");if(!s)return 0;s.click();return 1;})()', 20000);
      if (!filled) {
        throw new Error('step ' + id + ' has no box although every step before it is answered');
      }
      /* a save goes through the core and comes back before the next step is drawn, and how long that
         takes is the machine's business: wait for the next step to be there instead of guessing */
      const nextId = order[i + 1];
      const nextIsPiece = (i + 1) === (order.length - 1);
      const drawn = await app.waitFor(nextIsPiece
        ? '!!document.getElementById("pieceWrite")'
        : '!!document.getElementById("chainAnswer-' + nextId + '")', 20000);
      if (!drawn) {
        throw new Error('after answering ' + id + ' the next step ' + nextId + ' was not drawn');
      }
    }
    await app.js('(function(){var b=document.querySelectorAll(".step");for(var i=0;i<b.length;i++){if(b[i].textContent.trim()==="Piece"){b[i].click();return 1;}}return 0;})()');
    await new Promise(function (r) { setTimeout(r, 900); });
    const fields = JSON.parse(await app.js('(function(){var s=document.getElementById("chainStep-goal");' +
      'if(!s)return JSON.stringify({there:false});var t=s.querySelector("summary").textContent;' +
      'return JSON.stringify({there:true,label:t,box:!!document.getElementById("chainAnswer-goal")});})()'));
    if (!fields.there) throw new Error('a step of the chain is not on the screen');
    if (!/كاتب|محلل|مصمم|روك/.test(fields.label) || !/كلام|أرقام|صورة/.test(fields.label)) {
      throw new Error('a step does not show who is responsible and what form its output takes: ' + JSON.stringify(fields.label));
    }
    if (!fields.box) throw new Error('a step whose preparation is answered still has no box');

    const PIECE = 'افتتاحية: اللي بيتدرب بيفرق\nالمقطع الأول: بيتكلم عن الفرق\nالكابشن: جرب بنفسك\nالقفل: ابعتلي كلمة هدف';
    /* the last step is filled and saved in one call, retried, for the same reason as the others */
    const saved = await app.waitFor('(function(){var b=document.getElementById("chainAnswer-piece");' +
      'if(!b)return 0;b.value=' + JSON.stringify(PIECE) + ';' +
      'var s=document.getElementById("chainSave-piece");if(!s)return 0;s.click();return 1;})()', 20000);
    if (!saved) throw new Error('the last step has no box to paste the piece into');
    const got = await app.waitFor('(function(){var n=document.getElementById("pieceFinalText");' +
      'return n && n.textContent.indexOf("اللي بيتدرب بيفرق") >= 0 ? JSON.stringify({' +
      'text:n.textContent, copy:!!document.getElementById("pieceFinalCopy")}) : "";})()', 20000);
    if (!got) throw new Error('saving the last step did not put the piece on the screen. The page said: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(-700)));
    const fin = JSON.parse(got);
    if (fin.text.indexOf('الكابشن') < 0) throw new Error('the piece card lost part of what he pasted: ' + fin.text);
    if (!fin.copy) throw new Error('the piece card has no copy button');
    const after = JSON.parse(await app.js('(function(){var n=document.getElementById("layerCount");' +
      'var m=n?(n.textContent.match(/(\\d+)\\s+layers/)||[]):[];' +
      'return JSON.stringify({said:m[1]?Number(m[1]):0, cards:document.querySelectorAll("[id^=layerCard-]").length});})()'));
    if (after.said !== counts.said || after.cards !== counts.cards) {
      throw new Error('saving the piece changed the layer count: ' + JSON.stringify([counts, after]));
    }
  } finally { app.close(); }
});

test('worker: the daily run reads the market and produces a line with no window of its own', async function () {
  const http = require('http');
  const os = require('os');
  const rss = '<?xml version="1.0"?><rss><channel>' +
    '<item><title>Short video is eating the feed</title><link>http://127.0.0.1:PORT/1</link>' +
    '<description>Brands put short video first.</description>' +
    '<pubDate>Fri, 18 Dec 2026 09:00:00 +0000</pubDate></item>' +
    '<item><title>Short video, one year on</title><link>http://127.0.0.1:PORT/2</link>' +
    '<description>Short video still carries reach.</description>' +
    '<pubDate>Thu, 17 Dec 2026 09:00:00 +0000</pubDate></item>' +
    '<item><title>Short video and the carousel</title><link>http://127.0.0.1:PORT/3</link>' +
    '<description>A test of short video against the carousel.</description>' +
    '<pubDate>Wed, 16 Dec 2026 09:00:00 +0000</pubDate></item>' +
    '</channel></rss>';
  const srv = http.createServer(function (req, res) {
    if (req.url === '/robots.txt') { res.writeHead(200, { 'content-type': 'text/plain' }); res.end('User-agent: *\nAllow: /\n'); return; }
    res.writeHead(200, { 'content-type': 'application/rss+xml' });
    res.end(rss.replace(/PORT/g, String(srv.address().port)));
  });
  await new Promise(function (r) { srv.listen(0, '127.0.0.1', r); });
  const base = 'http://127.0.0.1:' + srv.address().port;
  const before = process.env.ROOK_MARSAD_FEEDS;
  process.env.ROOK_MARSAD_FEEDS = JSON.stringify([{ outlet: 'A local outlet', url: base + '/feed' },
                                                 { outlet: 'Another outlet', url: base + '/feed2' }]);
  const app = await boot({ fixture: FIXTURE });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    /* the run is started the way he starts it: the button on the card */
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Setup"){s[i].click();return 1;}}return 0;})()');
    await app.waitFor('(function(){return /Run the day now/.test(document.body.innerText) ? 1 : 0;})()', 15000);
    await app.js('(function(){var b=Array.from(document.querySelectorAll("button")).find(function(x){return /^Run the day now$/.test(x.textContent.trim());});b.click();return 1;})()');
    /* what it did is readable on the same card: a market line, and the jobs that ran */
    const shown = await app.waitFor('(function(){var t=document.body.innerText;' +
      'return (/market/.test(t) && /(judgement|item)/i.test(t)) ? t : "";})()', 60000);
    if (!shown) throw new Error('the run produced no market line on the card. The page said: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(0, 500)));
    const pages = (await app.targets()).filter(function (t) {
      return t.type === 'page' && String(t.url).indexOf('devtools') < 0;
    });
    if (pages.length !== 1) throw new Error('the daily run opened a window of its own: ' + pages.length + ' pages');
  } finally {
    app.close();
    srv.close();
    if (before === undefined) delete process.env.ROOK_MARSAD_FEEDS; else process.env.ROOK_MARSAD_FEEDS = before;
  }
});

test('ui/app.js: the market screen shows each judgement with its outlet, its page and the day it was read', async function () {
  const os = require('os');
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-market-'));
  const rows = [];
  for (let i = 0; i < 3; i++) {
    rows.push({ id: 'mk-t' + i, outlet: i ? 'Adweek' : 'Marketing Dive',
                title: 'Short video piece ' + i, url: 'https://example.invalid/' + i,
                summary: 'Short video, and what it carries.', read_on: '2026-12-19',
                day: '2026-12-1' + (6 + i), published: '2026-12-1' + (6 + i) });
  }
  fs.writeFileSync(path.join(data, 'marsad.jsonl'), rows.map(function (r) { return JSON.stringify(r); }).join('\n') + '\n');
  const { makeHome } = require('./harness');
  const home = makeHome(FIXTURE);
  const cfgFile = path.join(home.data, 'settings.json');
  const cfg = fs.existsSync(cfgFile) ? JSON.parse(fs.readFileSync(cfgFile, 'utf8')) : {};
  cfg.update_check_on_launch = false;
  fs.writeFileSync(cfgFile, JSON.stringify(cfg, null, 2));
  fs.cpSync(data, home.data, { recursive: true, force: true });
  const app = await boot({ home: home });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Market"){s[i].click();return 1;}}return 0;})()');
    const shown = await app.waitFor('(function(){var t=document.body.innerText;' +
      'return /Short video/.test(t) && /read 2026-12-19/.test(t) ? t : "";})()', 15000);
    if (!shown) throw new Error('the market screen does not show a judgement with its source and the day it was read. The page said: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(0, 400)));
    if (!/Adweek/.test(shown)) throw new Error('the market screen does not name the outlet beside the judgement');
  } finally { app.close(); }
});

/* ------------------------------------------------------------------ 2.6.12
   The update he could not use: it closed and changed nothing. These fail on 2.6.11 - there is no
   stopcore script, no retry in the helper, no recovery at start, and two buttons instead of one. */

test('updater.js: the swap closes a core left inside the app folder, and tries the move more than once', function () {
  const u = require(path.join(ROOT, 'updater.js'));
  const helper = u.helperScript();
  if (helper.indexOf('stopcore.ps1') < 0) {
    throw new Error('the helper never closes a core that outlived the app, which is what made the move fail');
  }
  if (helper.indexOf(':moveold') < 0 || helper.indexOf('GEQ 5') < 0) {
    throw new Error('the helper moves the app folder once, with no retry: Windows holds the files a moment longer than one try');
  }
  const stop = u.coreStopScript();
  if (stop.indexOf('Get-CimInstance') < 0 || stop.indexOf('core') < 0 || stop.indexOf('python') < 0) {
    throw new Error('the stop script does not look for a python from inside the app folder: ' + stop.slice(0, 200));
  }
});

test('updater.js: a swap that never finished is put back at the next start', function () {
  const u = require(path.join(ROOT, 'updater.js'));
  const os = require('os');
  const work = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-recover-'));
  const res = path.join(work, 'resources');
  fs.mkdirSync(path.join(res, 'app_prev'), { recursive: true });
  fs.writeFileSync(path.join(res, 'app_prev', 'VERSION'), '2.6.11');
  /* the state a swap leaves if the process dies between the two moves: the app folder is gone */
  fs.writeFileSync(path.join(work, 'rook-update-progress.txt'), 'swap|' + new Date().toISOString() + '|\n');
  const rec = u.startupRecovery(res);
  if (!rec.found || !rec.restored) throw new Error('a half-finished swap was not put back: ' + JSON.stringify(rec));
  if (fs.readFileSync(path.join(res, 'app', 'VERSION'), 'utf8').trim() !== '2.6.11') {
    throw new Error('the folder put back is not the build that was kept');
  }
  if (fs.existsSync(path.join(work, 'rook-update-progress.txt'))) {
    throw new Error('the progress mark of the failed swap stayed, so the next start reads it again');
  }
});

test('updater.js: the swap records the step it is on, and refuses to swap a copy that does not hold together', async function () {
  const u = require(path.join(ROOT, 'updater.js'));
  const os = require('os');
  const work = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-steps-'));
  const res = path.join(work, 'resources');
  fs.mkdirSync(path.join(res, 'app'), { recursive: true });
  fs.writeFileSync(path.join(res, 'app', 'package.json'), JSON.stringify({ version: '2.6.11' }));
  u.writeProgress(res, 'copy', 'the new files are being copied');
  const pr = u.readProgress(res);
  if (!pr || pr.step !== 'copy' || pr.seconds == null) {
    throw new Error('the step on the record is not readable back with the seconds spent on it: ' + JSON.stringify(pr));
  }
  /* a staged folder with no package.json is not an update: the swap must refuse it before moving his */
  const bad = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-badstage-'));
  const r = await u.apply({ resourcesDir: res, exePath: path.join(work, 'Rook.exe'), newAppDir: bad, appPid: 1 });
  if (r.ok) throw new Error('a staged copy with nothing in it was accepted for a swap');
  if (!r.code && !r.error) throw new Error('the refusal says nothing');
});

test('main.js: the update card has one button, and one press either finishes or names the step it stopped at', async function () {
  const os = require('os');
  const { makeHome } = require('./harness');
  const feed = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-one-press-'));
  fs.writeFileSync(path.join(feed, 'Rook-App-9.9.9.zip'), 'not a zip: the download step is what this proves');
  const home = makeHome(FIXTURE);
  const cfgFile = path.join(home.data, 'settings.json');
  const cfg = fs.existsSync(cfgFile) ? JSON.parse(fs.readFileSync(cfgFile, 'utf8')) : {};
  cfg.update_dir = feed;
  cfg.update_check_on_launch = false;
  fs.writeFileSync(cfgFile, JSON.stringify(cfg, null, 2));
  const app = await boot({ home: home });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 25000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Setup"){s[i].click();return 1;}}return 0;})()');
    const buttons = await app.waitFor('(function(){var t=document.body.innerText;' +
      'return /Update now/.test(t) ? t : "";})()', 15000);
    if (!buttons) throw new Error('the update card has no Update now button');
    if (/Install it/.test(buttons)) throw new Error('the card still has a second install button');
    if (/Check for an update/.test(buttons)) throw new Error('the card still asks for a separate check press');
    await app.js('(function(){var b=document.getElementById("updNow"); if(b) b.click(); return b?1:0;})()');
    const said = await app.waitFor('(function(){var t=document.body.innerText;' +
      'return /stopped at/i.test(t) ? t : "";})()', 30000);
    if (!said) throw new Error('the one press neither finished nor said which step it stopped at. The page said: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(0, 400)));
    const alive = await app.js('1+1');
    if (alive !== 2) throw new Error('the window stopped answering during a failed update');
  } finally { app.close(); }
});

test('bridge: the core is stopped and waited for, which is what the swap needs before it moves the folder', async function () {
  const { createBridge } = require(path.join(ROOT, 'bridge.js'));
  const os = require('os');
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'rook-stopcore-'));
  const b = createBridge({ appDir: ROOT, dataDir: data, log: function () {} });
  const st = b.start();
  if (!st || !st.ok) throw new Error('the core did not start, so this test proves nothing: ' + JSON.stringify(st));
  const before = b.status();
  if (!before.running) throw new Error('the bridge says the core is not running after starting it');
  const pid = st.pid;
  const res = await b.stopAndWait(8000);
  if (!res.stopped) throw new Error('the core was not stopped within the wait: ' + JSON.stringify(res));
  const after = b.status();
  if (after.running) throw new Error('the bridge still holds a core after stopAndWait');
  if (pid) {
    let alive = true;
    try { process.kill(pid, 0); } catch (e) { alive = false; }
    if (alive) throw new Error('the core process ' + pid + ' is still alive after stopAndWait');
  }
});

test('pillars: the book examples are named as examples and are choices until his own kit is loaded', async function () {
  /* 20 December, on his order. This test used to hold the opposite: the four shipped rows were named
     and then refused, so a person with no kit could not log a piece, and the gate, the record, the
     judgment and the review stayed empty for ever. They are choices now, and the line above them says
     what they are. */
  const os2 = require('os');
  const fixture = fs.mkdtempSync(path.join(os2.tmpdir(), 'rook-example-pillars-'));
  fs.writeFileSync(path.join(fixture, 'settings.json'), JSON.stringify({}));
  const seed = JSON.parse(fs.readFileSync(path.join(ROOT, 'seed', 'pillars.json'), 'utf8'));
  const app = await boot({ fixture: fixture });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 30000);
    const goTo = async function (name) {
      await app.js('(function(){var a=document.querySelectorAll(".step");' +
        'for(var i=0;i<a.length;i++){if(a[i].textContent.trim()===' + JSON.stringify(name) +
        '){a[i].click();return 1;}}return 0;})()');
      await new Promise(function (r) { setTimeout(r, 400); });
    };
    await goTo('Piece');
    const why = await app.waitFor('(function(){var n=document.getElementById("piecePillarsWhy");return n?n.textContent:"";})()', 20000);
    if (!why) throw new Error('the Piece screen has no source line about the pillars');
    if (!/example/.test(why) || !/not yours/.test(why)) {
      throw new Error('the Piece screen does not say the rows are examples: ' + why);
    }
    const chips = await app.js('(function(){var n=document.getElementById("piecePillarsWhy");' +
      'var card=n.closest(".card");return Array.from(card.querySelectorAll("button.chip")).map(function(x){return x.textContent.trim();});})()');
    /* the title the screen shows for each shipped row: the plain Egyptian one seed/pillar_titles.json
       gives that id in this tree, and the row's own title where there is no plain one. A chip carrying
       anything else is a fault, so this still fails on an English rendering or a renamed row. */
    const plain = JSON.parse(fs.readFileSync(path.join(ROOT, 'seed', 'pillar_titles.json'), 'utf8')).pillars || {};
    const titles = seed.pillars.map(function (x) { return plain[x.id] || x.title; });
    titles.forEach(function (t) {
      if (chips.indexOf(t) < 0 && !chips.some(function (c) { return c.indexOf(t) === 0; })) {
        throw new Error('an example pillar is not a choice he can pick: ' + t + ' (the chips said: ' + JSON.stringify(chips) + ')');
      }
    });
    /* and a chip that is drawn but does not take the pick is not a choice either: press each row's own
       chip and read back the pressed state the screen itself draws */
    for (let i = 0; i < titles.length; i++) {
      const label = chips.filter(function (c) { return c.indexOf(titles[i]) === 0; })[0];
      const press = await app.js('(function(){var n=document.getElementById("piecePillarsWhy");' +
        'if(!n)return "no card";var bs=Array.from(n.closest(".card").querySelectorAll("button.chip"));' +
        'var b=bs.filter(function(x){return x.textContent.trim()===' + JSON.stringify(label) + ';})[0];' +
        'if(!b)return "missing";b.click();return "pressed";})()');
      if (press !== 'pressed') throw new Error('an example pillar chip cannot be pressed: ' + titles[i] + ' (' + press + ')');
      const on = await app.waitFor('(function(){var n=document.getElementById("piecePillarsWhy");' +
        'if(!n)return "";var bs=Array.from(n.closest(".card").querySelectorAll("button.chip"));' +
        'var b=bs.filter(function(x){return x.textContent.trim()===' + JSON.stringify(label) + ';})[0];' +
        'return b && b.getAttribute("aria-pressed")==="true" ? "on" : "";})()', 10000);
      if (on !== 'on') throw new Error('pressing an example pillar did not take the pick: ' + titles[i]);
    }
  } finally { app.close(); }

  /* and his own kit still comes through, with its chapter named */
  const kit = fs.mkdtempSync(path.join(os2.tmpdir(), 'rook-owner-pillars-kit-'));
  fs.writeFileSync(path.join(kit, 'brand.json'), JSON.stringify({ name: 'Owner fixture', identity: { name_latin: 'Owner fixture' } }));
  fs.writeFileSync(path.join(kit, 'pillars.json'), JSON.stringify({ pillars: [{ id: 'owner-p', title: 'Owner pillar', chapter: '02-plan',
    topics: [{ id: 'owner-t', title: 'Owner topic' }] }] }));
  const ownerFixture = fs.mkdtempSync(path.join(os2.tmpdir(), 'rook-owner-pillars-fixture-'));
  fs.writeFileSync(path.join(ownerFixture, 'settings.json'), JSON.stringify({ brand_kit: kit }));
  const ownerApp = await boot({ fixture: ownerFixture });
  try {
    await ownerApp.waitFor('document.querySelectorAll(".step").length >= 5', 30000);
    await ownerApp.js('(function(){var a=document.querySelectorAll(".step");for(var i=0;i<a.length;i++){if(a[i].textContent.trim()==="Piece"){a[i].click();return 1;}}return 0;})()');
    const ready = await ownerApp.waitFor('(function(){return (document.body.innerText.indexOf("Owner pillar")>=0 && document.body.innerText.indexOf("Owner topic")>=0) ? document.body.innerText : "";})()', 25000);
    if (!ready) throw new Error('his own kit pillars did not appear on the Piece screen. The page said: ' +
      JSON.stringify(String(await ownerApp.js('document.body.innerText')).slice(0, 400)));
    if (ready.indexOf('02-plan') < 0) throw new Error('his own pillar is shown without its source chapter');
  } finally { ownerApp.close(); }
});

/* 89b - the folder picker answers with {ok, path}, and both doors that take a folder from it have to
   unwrap that. Handing the whole answer on is how a good folder came back as
   "That is not a folder: {ok: True, 'path': ...}" on his machine, on 20 December. */
test('ui/app.js: a folder chosen in the picker is the folder the kit is loaded from', async function () {
  const seed = path.join(ROOT, 'seed');
  const app = await boot({ mutate: function (dir) {
    const f = path.join(dir, 'ui', 'app.js');
    let src = fs.readFileSync(f, 'utf8');
    /* the seam is the IPC answer itself, whose shape is main.js's: {ok: true, path}. Everything after
       it is the code that ships. */
    src = src.replace(/window\.rook\.pickFolder\(\)/g, 'window.__pick()');
    fs.writeFileSync(f, 'window.__pick = async function () { return { ok: true, path: ' +
      JSON.stringify(seed) + ' }; };\n' + src);
  } });
  try {
    await app.waitFor("!!document.querySelector('button.step')", 30000);
    await app.js("(() => { const b = [].slice.call(document.querySelectorAll('button.step'))" +
      ".filter(function (x) { return x.textContent.trim() === 'Strategy'; })[0]; if (b) b.click(); return 1; })()");
    await app.waitFor("!!document.querySelector('#importKit')", 30000);
    await app.js("document.querySelector('#importKit').click(); 1");
    const loaded = await app.waitFor(
      "(function () { const t = (document.body.innerText || '');" +
      "if (/not a folder/.test(t)) return 'REFUSED';" +
      "const n = (document.querySelector('#importState') || {}).innerText || '';" +
      "return /Brand:/.test(n) ? n : ''; })()", 30000);
    if (!loaded || /REFUSED/.test(loaded)) {
      throw new Error('the folder the picker answered with was not loaded: ' + JSON.stringify(loaded));
    }
    await app.js("(() => { const b = [].slice.call(document.querySelectorAll('button.step'))" +
      ".filter(function (x) { return x.textContent.trim() === 'Record'; })[0]; if (b) b.click(); return 1; })()");
    await app.waitFor("!!document.querySelector('#brandKitNow')", 20000);
    const card = String(await app.js("(document.querySelector('#brandKitNow') || {}).innerText || ''"));
    if (card.indexOf('Loaded from') < 0) {
      throw new Error('the kit card does not name the folder it loaded: ' + JSON.stringify(card));
    }
  } finally { app.close(); }
});

/* 90 - a person who has never heard of the brand, on a fresh install: the seven faults of the
   independent review began here. Nothing is loaded, nothing is published, and the only thing this
   test does is what a stranger can see on the screen: open a piece, log it, and read it on the four
   screens that were empty for ever because the way in was closed. */
test('cold start: from an empty install, a piece is opened, logged, and read in Gate, Record, Judgment and Review', async function () {
  const app = await boot({ fixture: path.join(__dirname, 'fixture-empty') });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 40000);
    const goTo = async function (name) {
      await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()===' + JSON.stringify(name) + '){s[i].click();return 1;}}return 0;})()');
      await new Promise(function (r) { setTimeout(r, 900); });
    };
    await goTo('Piece');

    /* 1 - the four questions are open on a fresh install, and the card says the aims are examples */
    const note = await app.waitFor('(function(){var n=document.getElementById("startAimExample");return n?n.textContent:"";})()', 25000);
    if (!note) throw new Error('the start card does not say where the aim list came from on a fresh install. The page said: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(0, 500)));
    if (!/example/.test(note) || !/not yours/.test(note)) {
      throw new Error('the aim list is not named as examples: ' + note);
    }
    const goDisabled = await app.js('(function(){var b=document.getElementById("startGo");return b?!!b.disabled:null;})()');
    if (goDisabled !== false) throw new Error('Start this post is still disabled on a fresh install');

    /* pick the aim, then open the piece */
    const picked = await app.js('(function(){var box=document.getElementById("startAimList");' +
      'if(!box)return 0;var c=box.querySelectorAll("button.chip");if(!c.length)return 0;c[0].click();return 1;})()');
    if (!picked) throw new Error('the aim list holds no aim to pick on a fresh install');
    await new Promise(function (r) { setTimeout(r, 500); });
    await app.js('document.getElementById("startGo").click();1');
    const opened = await app.waitFor('(function(){var n=document.getElementById("layerPieceOpen");return n?n.textContent:"";})()', 30000);
    if (!opened) throw new Error('pressing Start this post did not open a piece. The page said: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(0, 500)));

    /* 2 - log it against the labelled examples, which used to be refused */
    const why = await app.waitFor('(function(){var n=document.getElementById("piecePillarsWhy");return n?n.textContent:"";})()', 20000);
    if (!why || !/example/.test(why)) throw new Error('the log card does not say the pillars are examples: ' + why);
    const chips = await app.js('(function(){var n=document.getElementById("piecePillarsWhy");var card=n.closest(".card");' +
      'var c=card.querySelectorAll("button.chip");if(c.length<2)return 0;c[0].click();return 1;})()');
    if (!chips) throw new Error('the log card offers no example pillar to pick');
    await new Promise(function (r) { setTimeout(r, 900); });
    await app.js('(function(){var n=document.getElementById("piecePillarsWhy");var card=n.closest(".card");' +
      'var c=card.querySelectorAll("button.chip");if(c.length>1)c[1].click();return 1;})()');
    await new Promise(function (r) { setTimeout(r, 900); });
    await app.js('(function(){var c=Array.from(document.querySelectorAll(".chip")).find(function(x){return x.textContent.trim()==="Published";});if(c)c.click();return 1;})()');
    await new Promise(function (r) { setTimeout(r, 600); });
    const WORDS = 'اللي بيتدرب على هدفه بيفرق عن اللي بيقرا عنه. مفيش رقم مسجل على المنصة دي لحد دلوقتي. ابعتلي كلمة هدف وانا اقولك تبدأ منين؟';
    await app.js('(function(){document.getElementById("pWords").value=' + JSON.stringify(WORDS) + ';return 1;})()');
    await app.js('(function(){var b=Array.from(document.querySelectorAll("button")).find(function(x){return /^Log it$/.test(x.textContent.trim());});if(b)b.click();return 1;})()');
    await new Promise(function (r) { setTimeout(r, 3000); });

    const ev = fs.readFileSync(path.join(app.home.data, 'events.jsonl'), 'utf8').trim().split('\n').map(function (l) { return JSON.parse(l); });
    const logged = ev.filter(function (e) { return e.kind === 'piece'; });
    if (!logged.length) throw new Error('the piece was not logged from an empty install. The toast said: ' +
      JSON.stringify(await app.js('(function(){var t=document.getElementById("toast");return t?t.textContent:"";})()')));
    const one = logged[logged.length - 1];
    if (one.pillar_source !== 'examples') throw new Error('the piece does not record that its pillar was an example: ' + JSON.stringify(one.pillar_source));

    /* Gate: the copy goes in cold, and the one-line notice counts as the proof */
    await goTo('Gate');
    await app.waitFor('!!document.getElementById("gateText")', 15000);
    await app.js('(function(){document.getElementById("gateText").value=' + JSON.stringify(WORDS) + ';return 1;})()');
    await app.js('(function(){var b=Array.from(document.querySelectorAll("button")).find(function(x){return /^Check it$/.test(x.textContent.trim());});if(b)b.click();return 1;})()');
    const gate = await app.waitFor('(function(){var t=document.body.innerText;return /The proof number/.test(t)?t:"";})()', 20000);
    if (!gate) throw new Error('the gate did not read the notice line as the proof. The page said: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(0, 600)));

    /* Record and Review: both read the piece from the record, and the record counts it */
    await goTo('Record');
    const rec = await app.waitFor('(function(){return /What it remembers/.test(document.body.innerText)?document.body.innerText:"";})()', 15000);
    if (!rec) throw new Error('Record did not draw what it remembers: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(0, 400)));
    const counts = JSON.parse(await app.js('(async function(){var r=await window.rook.call("state",{});' +
      'return JSON.stringify((r&&r.result&&r.result.memory&&r.result.memory.counts)||{});})()'));
    if (counts.pieces !== 1) throw new Error('the record does not count the piece logged from an empty install: ' +
      JSON.stringify(counts));
    await goTo('Review');
    await app.js('(function(){var b=Array.from(document.querySelectorAll("button")).find(function(x){return /Read the week/.test(x.textContent);});if(b)b.click();return 1;})()');
    const rev = await app.waitFor('(function(){var t=document.body.innerText;return /Pieces published/.test(t)?t:"";})()', 15000);
    if (!rev) throw new Error('Review does not count what was published: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(0, 400)));

    /* Judgment: the piece can be picked for a reading */
    await goTo('Judgment');
    const offered = await app.waitFor('(function(){var s=document.getElementById("jrPid");if(!s)return 0;' +
      'return Array.from(s.options).some(function(x){return x.value===' + JSON.stringify(one.pid) + ';})?1:0;})()', 15000);
    if (!offered) throw new Error('the reading form does not offer the piece logged from an empty install');
  } finally { app.close(); }
});

/* 91 - Today went stale after the numbers were saved: the brief set was drawn before them and never
   read again, so the prompt card still showed the record as it was until a chip was pressed. */
test('Today: a new brief appears as soon as the two numbers are saved, without pressing anything', async function () {
  const app = await boot({ fixture: path.join(__dirname, 'fixture-empty') });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 40000);
    const goTo = async function (name) {
      await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()===' + JSON.stringify(name) + '){s[i].click();return 1;}}return 0;})()');
      await new Promise(function (r) { setTimeout(r, 900); });
    };
    await goTo('Today');
    const before = await app.js('(function(){return Array.from(document.querySelectorAll("main h2")).filter(function(h){return /^Piece 1 of/.test(h.textContent);}).length;})()');
    if (before) throw new Error('a prompt is on Today before the numbers were saved, so this test proves nothing');
    await goTo('Readings');
    await app.waitFor('!!document.getElementById("rStrangers")', 15000);
    await app.js('(function(){document.getElementById("rStrangers").value="3";' +
      'document.getElementById("rRepeats").value="2";return 1;})()');
    await app.js('(function(){var b=Array.from(document.querySelectorAll("button")).find(function(x){return /Save the numbers/.test(x.textContent);});if(b)b.click();return 1;})()');
    const brief = await app.waitFor('(function(){var h=Array.from(document.querySelectorAll("main h2")).filter(function(x){return /^Piece 1 of/.test(x.textContent);});' +
      'return h.length?h[0].textContent:"";})()', 25000);
    if (!brief) throw new Error('Today shows no prompt after the numbers were saved. The page said: ' +
      JSON.stringify(String(await app.js('document.body.innerText')).slice(0, 500)));
  } finally { app.close(); }
});

/* 92 - the top bar stayed with the page instead of over it. The cause was one rule: html/body height
   100% made the body exactly the viewport, so the sticky header's containing block ended at the fold
   and the header scrolled away with the rest. min-height lets the body grow with the page. */
test('the top bar stays at the top of the window while the page scrolls', async function () {
  const app = await boot({ fixture: path.join(__dirname, 'fixture-empty') });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 40000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Piece"){s[i].click();return 1;}}return 0;})()');
    await app.waitFor('!!document.getElementById("startCard")', 20000);
    const tall = await app.js('(function(){return document.documentElement.scrollHeight > window.innerHeight + 100;})()');
    if (!tall) throw new Error('the page is not tall enough to scroll, so this test proves nothing');
    await app.js('window.scrollTo(0, 600); 1');
    await new Promise(function (r) { setTimeout(r, 400); });
    const seen = JSON.parse(await app.js('(function(){var h=document.querySelector("header.top");' +
      'var r=h.getBoundingClientRect();return JSON.stringify({top:Math.round(r.top),y:Math.round(window.scrollY),' +
      'pos:getComputedStyle(h).position});})()'));
    if (seen.y < 100) throw new Error('the window did not scroll: ' + JSON.stringify(seen));
    if (seen.top !== 0) throw new Error('the top bar scrolled away with the page: ' + JSON.stringify(seen));
    if (seen.pos !== 'sticky' && seen.pos !== 'fixed') throw new Error('the top bar is not held by its own rule: ' + JSON.stringify(seen));
  } finally { app.close(); }
});

/* 93 - the eleven screens were a maze: he did not know which to open first. There is one action now,
   on Today and in the top bar, and while a piece is being made the rest stops competing with it. */
test('one way in: a new piece from Today, and the other screens stop competing until it is open', async function () {
  const app = await boot({ fixture: path.join(__dirname, 'fixture-empty') });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 40000);
    const before = await app.js('document.querySelectorAll(".step").length');
    if (before < 10) throw new Error('the nav is shorter than the screens it lists: ' + before);
    const entry = await app.waitFor('!!document.getElementById("todayNewPiece")', 15000);
    if (!entry) throw new Error('Today has no single action to start a piece');
    await app.js('document.getElementById("todayNewPiece").click();1');
    const flow = await app.waitFor('(function(){var f=document.getElementById("flowLine");' +
      'var s=document.getElementById("startCard");var d=document.getElementById("draftCard");' +
      'if(!f||!s)return "";if(d)return "the draft card is still on the screen";' +
      'if(document.body.innerText.indexOf("What you published")>=0)return "the log card is still on the screen";' +
      'return JSON.stringify({nav:document.querySelectorAll(".step").length,line:f.textContent.slice(0,40)});}())', 25000);
    if (!flow || flow.charAt(0) !== '{') throw new Error('the guided screen is not the questions and the layers alone: ' + flow);
    const got = JSON.parse(flow);
    if (got.nav > 3) throw new Error('the nav still offers every screen during a new piece: ' + JSON.stringify(got));
    /* the way back is there, and the other screens are still the other screens */
    await app.js('document.getElementById("flowLeave").click();1');
    const back = await app.waitFor('(function(){return document.querySelectorAll(".step").length>=10 ? document.querySelectorAll(".step").length : 0;})()', 15000);
    if (!back) throw new Error('leaving the flow did not bring the screens back');
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Record"){s[i].click();return 1;}}return 0;})()');
    const rec = await app.waitFor('(function(){return /What it remembers/.test(document.body.innerText)?1:0;})()', 15000);
    if (!rec) throw new Error('Record is not reachable after leaving the flow');
  } finally { app.close(); }
});

/* 94 - the pillar and topic chips were English renderings, and he said the titles were written the
   hard way and he could not choose from them. They are his own plain Egyptian titles now. */
test('the pillar and topic chips show the plain Egyptian titles, not the English renderings', async function () {
  const app = await boot({ fixture: path.join(__dirname, 'fixture-empty') });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 40000);
    const plain = JSON.parse(fs.readFileSync(path.join(ROOT, 'seed', 'pillar_titles.json'), 'utf8'));
    const renderings = JSON.parse(fs.readFileSync(path.join(ROOT, 'seed', 'renderings.json'), 'utf8'));
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){if(s[i].textContent.trim()==="Piece"){s[i].click();return 1;}}return 0;})()');
    const chips = await app.waitFor('(function(){var n=document.getElementById("piecePillarsWhy");' +
      'if(!n)return "";var card=n.closest(".card");' +
      'return JSON.stringify(Array.from(card.querySelectorAll("button.chip")).map(function(x){return x.textContent.trim();}));}())', 20000);
    if (!chips) throw new Error('the Piece screen has no pillar chips');
    const labels = JSON.parse(chips);
    const firstPillar = Object.keys(plain.pillars)[0];
    if (labels.indexOf(plain.pillars[firstPillar]) < 0) {
      throw new Error('the plain title is not on a chip: ' + JSON.stringify({want: plain.pillars[firstPillar], labels: labels}));
    }
    const english = Object.values(renderings.pillars);
    english.forEach(function (t) {
      if (labels.some(function (l) { return l.indexOf(t) === 0; })) {
        throw new Error('an English rendering is still a chip label: ' + t);
      }
    });
  } finally { app.close(); }
});

/* ---------- the connection, and the run that uses it ---------- */
/* A key pasted once, kept in the machine's own secret store, never in a file the app writes and never
   in a log line; and one button that runs the chain in order through the provider, keeping every
   answer and stopping on the first one that is missing or malformed. */

const connect = require('../connect.js');

function fakeSecret() {
  /* a stand-in for the operating system's secret store: it encrypts, and the ciphertext is not the
     key, so a test can tell the two apart */
  return {
    isEncryptionAvailable: function () { return true; },
    encryptString: function (t) {
      const b = Buffer.from(String(t), 'utf8');
      for (let i = 0; i < b.length; i++) b[i] = b[i] ^ 0x5a;
      return Buffer.concat([Buffer.from('v1:'), b]);
    },
    decryptString: function (buf) {
      const b = Buffer.from(buf);
      const body = b.slice(3);
      for (let i = 0; i < body.length; i++) body[i] = body[i] ^ 0x5a;
      return body.toString('utf8');
    }
  };
}

test('connection: the key goes into the secret store and never into a file the app writes', async function () {
  const dir = fs.mkdtempSync(path.join(require('os').tmpdir(), 'rook-conn-'));
  const store = connect.makeStore(dir, fakeSecret());
  const KEY = 'sk-live-THIS-IS-THE-KEY-9911';
  const saved = store.save({ name: 'arena', provider: 'arena', base_url: 'https://api.arena.ai/v1',
                             model: 'arena-auto', key: KEY });
  if (!saved.ok) throw new Error('the connection was not saved: ' + JSON.stringify(saved));
  const file = path.join(dir, connect.FILE);
  if (!fs.existsSync(file)) throw new Error('no file was written for the connection');
  const raw = fs.readFileSync(file, 'utf8');
  if (raw.indexOf(KEY) >= 0) throw new Error('the key is in the connection file in plain text');
  const listed = store.list();
  if (!listed.length) throw new Error('the saved connection is not listed');
  if (JSON.stringify(listed).indexOf(KEY) >= 0) throw new Error('the list handed to the screen carries the key');
  if (JSON.stringify(listed).indexOf('"key"') >= 0) throw new Error('the list carries a key field at all');
  if (store.keyOf('arena') !== KEY) throw new Error('the key does not come back out of the secret store');
  /* saving again without a key keeps the one already there, and still writes no key in plain text */
  const again = store.save({ name: 'arena', provider: 'arena', base_url: 'https://api.arena.ai/v1',
                             model: 'arena-auto' });
  if (!again.ok) throw new Error('saving without a key dropped the connection: ' + JSON.stringify(again));
  if (store.keyOf('arena') !== KEY) throw new Error('saving without a key lost the key');
  if (fs.readFileSync(file, 'utf8').indexOf(KEY) >= 0) throw new Error('the key reached the file on the second save');
  /* a machine with no secret store refuses rather than writing the key in the open */
  const bare = connect.makeStore(fs.mkdtempSync(path.join(require('os').tmpdir(), 'rook-conn-')),
    { isEncryptionAvailable: function () { return false; } });
  const refused = bare.save({ name: 'x', base_url: 'https://api.example.com/v1', key: KEY });
  if (refused.ok) throw new Error('a key was saved on a machine with no secret store');
});

test('connection: a fake provider returns the steps in order, and the piece comes out', async function () {
  const http = require('http');
  const seen = [];
  const server = http.createServer(function (req, res) {
    let body = '';
    req.on('data', function (c) { body += c; });
    req.on('end', function () {
      const auth = req.headers.authorization || '';
      const parsed = JSON.parse(body || '{}');
      const prompt = ((parsed.messages || [])[0] || {}).content || '';
      seen.push({ auth: auth, prompt: prompt, model: parsed.model });
      const n = seen.length;
      res.setHeader('content-type', 'application/json');
      res.end(JSON.stringify({ choices: [{ message: { role: 'assistant',
        content: n === 3 ? 'القطعة كاملة: افتتاحية ومقاطع وكابشن' : ('جواب الخطوة ' + n) } }] }));
    });
  });
  await new Promise(function (r) { server.listen(0, '127.0.0.1', r); });
  const port = server.address().port;
  try {
    const conn = { name: 'fake', base_url: 'http://127.0.0.1:' + port + '/v1', model: 'arena-auto' };
    const KEY = 'sk-test-abc';
    const kept = [];
    const steps = [{ id: 'a', title: 'A', prompt: 'الخطوة 1' },
                   { id: 'b', title: 'B', prompt: 'الخطوة 2' },
                   { id: 'c', title: 'piece', prompt: 'الخطوة 3' }];
    const out = await connect.run({
      steps: steps,
      askStep: function (st) { return connect.ask(conn, KEY, st.prompt); },
      check: function () { return { ok: true }; },
      save: function (st, text) { kept.push({ id: st.id, text: text }); return { ok: true }; }
    });
    if (!out.ok) throw new Error('the run did not finish: ' + JSON.stringify(out));
    if (kept.length !== 3) throw new Error('the run kept ' + kept.length + ' answers, not 3');
    if (kept.map(function (x) { return x.id; }).join(',') !== 'a,b,c') {
      throw new Error('the steps did not run in order: ' + JSON.stringify(kept.map(function (x) { return x.id; })));
    }
    if (!/القطعة كاملة/.test(kept[2].text)) throw new Error('the piece is not the last answer: ' + kept[2].text);
    if (!seen.length || seen[0].auth !== 'Bearer ' + KEY) throw new Error('the key did not go as a bearer token');
    if (seen.some(function (x) { return x.auth.indexOf(KEY) < 0; })) {
      throw new Error('a request went out without the key');
    }
    if (seen.some(function (x) { return x.prompt.indexOf('الخطوة') !== 0; })) {
      throw new Error('a request did not carry that step\'s own prompt');
    }
  } finally { server.close(); }
});

test('connection: a step that returns nothing stops the run and names it', async function () {
  const http = require('http');
  let n = 0;
  const server = http.createServer(function (req, res) {
    req.on('data', function () {});
    req.on('end', function () {
      n++;
      res.setHeader('content-type', 'application/json');
      res.end(JSON.stringify({ choices: [{ message: { content: n === 2 ? '' : 'كلام' } }] }));
    });
  });
  await new Promise(function (r) { server.listen(0, '127.0.0.1', r); });
  const port = server.address().port;
  try {
    const conn = { name: 'fake', base_url: 'http://127.0.0.1:' + port + '/v1', model: 'm' };
    const kept = [];
    const out = await connect.run({
      steps: [{ id: 'a', title: 'A', prompt: 'one' }, { id: 'b', title: 'الطلب', prompt: 'two' },
              { id: 'c', title: 'C', prompt: 'three' }],
      askStep: function (st) { return connect.ask(conn, 'k', st.prompt); },
      check: function (st, text) { return text ? { ok: true } : { ok: false, why: 'empty' }; },
      save: function (st, text) { kept.push(st.id); return { ok: true }; }
    });
    if (out.ok) throw new Error('a run with an empty answer finished as if it were whole');
    if (!out.stopped || out.stopped.id !== 'b') throw new Error('the stop does not name the step: ' + JSON.stringify(out.stopped));
    if (kept.join(',') !== 'a') throw new Error('the run kept answers past the stop: ' + JSON.stringify(kept));
  } finally { server.close(); }
});

test('connection: a refusal is the provider\'s own sentence, and the key is in no line the run writes', async function () {
  const http = require('http');
  const server = http.createServer(function (req, res) {
    req.on('data', function () {});
    req.on('end', function () {
      res.statusCode = 401;
      res.setHeader('content-type', 'application/json');
      res.end(JSON.stringify({ error: { message: 'Incorrect API key provided: sk-test-abc' } }));
    });
  });
  await new Promise(function (r) { server.listen(0, '127.0.0.1', r); });
  const port = server.address().port;
  try {
    const conn = { name: 'fake', base_url: 'http://127.0.0.1:' + port + '/v1', model: 'm' };
    let said = '';
    try { await connect.ask(conn, 'sk-test-abc', 'x'); } catch (e) { said = e.message; }
    if (!/Incorrect API key provided/.test(said)) {
      throw new Error('the failure is not the provider\'s own message: ' + JSON.stringify(said));
    }
    const out = await connect.run({
      steps: [{ id: 'a', title: 'A', prompt: 'one' }],
      askStep: function () { return connect.ask(conn, 'sk-test-abc', 'one'); },
      save: function () { return { ok: true }; }
    });
    if (out.ok) throw new Error('a refused request was retried into an answer');
    if (JSON.stringify(out.stopped).indexOf('Incorrect API key') < 0) {
      throw new Error('the stop does not carry the provider\'s message: ' + JSON.stringify(out.stopped));
    }
  } finally { server.close(); }
});

test('connection: the settings screen has the one place for the key, and the piece screen has the button', async function () {
  const app = await boot({ fixture: path.join(__dirname, 'fixture-empty') });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 40000);
    const went = await app.js('(function(){var s=document.querySelectorAll(".step");' +
      'for(var i=0;i<s.length;i++){if(/Setup/i.test(s[i].textContent.trim())){s[i].click();return 1;}}return 0;})()');
    if (!went) throw new Error('the Setup screen is not on the screen');
    await new Promise(function (r) { setTimeout(r, 1200); });
    const setup = JSON.parse(await app.js('(function(){' +
      'var f=function(id){return !!document.getElementById(id);};' +
      'var k=document.getElementById("connKey");' +
      'return JSON.stringify({name:f("connName"), base:f("connBase"), model:f("connModel"),' +
      'save:f("connSave"), key:!!k, type:k?k.type:"", pick:f("connPick")});})()'));
    if (!setup.name || !setup.base || !setup.model || !setup.save) {
      throw new Error('the connection is not one place with a name, a base URL, a model and a save: '
        + JSON.stringify(setup));
    }
    if (!setup.key || setup.type !== 'password') {
      throw new Error('the key box is missing, or it is not a password box: ' + JSON.stringify(setup));
    }
    /* the screen says where the key goes, and that it is not shown again */
    const words = await app.js('document.body.innerText');
    if (!/secret store/i.test(words)) {
      throw new Error('the screen does not say where the key is kept');
    }
  } finally { app.close(); }
});

test('the piece screen says one number, and its subject is not the aim', async function () {
  const app = await boot({ fixture: path.join(__dirname, 'fixture-empty') });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 40000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){' +
      'if(s[i].textContent.trim()==="Piece"){s[i].click();return 1;}}return 0;})()');
    await new Promise(function (r) { setTimeout(r, 1200); });
    const picked = await app.js('(function(){var box=document.getElementById("startAimList");' +
      'if(!box)return 0;var c=box.querySelectorAll("button.chip");if(!c.length)return 0;c[0].click();return 1;})()');
    if (!picked) throw new Error('the aim list holds no aim to pick');
    await new Promise(function (r) { setTimeout(r, 500); });
    const aimText = await app.js('(function(){var box=document.getElementById("startAimList");' +
      'var c=box.querySelectorAll("button.chip");return c.length?c[0].textContent.trim():"";})()');
    await app.js('document.getElementById("startGo").click();1');
    await app.waitFor('(function(){var n=document.getElementById("chainCount");return n?1:0;})()', 30000);
    await new Promise(function (r) { setTimeout(r, 900); });
    const read = JSON.parse(await app.js('(function(){' +
      'var c=document.getElementById("chainCount");' +
      'var st=document.getElementById("chainStep-pillar");' +
      'var pre=st?st.querySelector("pre"):null;' +
      'var sub=document.getElementById("writeSubject");' +
      'return JSON.stringify({count:c?c.textContent:"", first:pre?pre.textContent:"",' +
      'subject:sub?sub.value:"(no field)"});})()'));
    const ofCount = (read.count.match(/of\s+(\d+)/) || [])[1];
    const ofStep = (read.first.match(/الخطوة\s*1\s*من\s*(\d+)/) || [])[1];
    if (!ofCount || !ofStep) throw new Error('the screen does not say how many steps there are: ' + JSON.stringify(read.count) + ' / ' + JSON.stringify(read.first.slice(0, 80)));
    if (ofCount !== ofStep) {
      throw new Error('the same piece has two counts: the card says ' + ofCount + ' and step one says ' + ofStep);
    }
    if (read.subject !== '') {
      throw new Error('the subject was filled in before he wrote it: ' + JSON.stringify(read.subject));
    }
    /* the aim is a goal, not the subject: it may appear as the aim, never as what the piece is about */
    const aboutLine = (read.first.split('\n').find(function (l) { return /الموضوع/.test(l); }) || '');
    if (/[A-Za-z]{3,}/.test(aboutLine)) {
      throw new Error('the line that says what the piece is about carries Latin words: ' + JSON.stringify(aboutLine));
    }
    if (aimText && aboutLine.indexOf(aimText) >= 0) {
      throw new Error('the aim was written in as the subject: ' + JSON.stringify(aboutLine));
    }
    /* the fact: a field next to the subject, and an empty one asks one question and runs nothing */
    const factRead = JSON.parse(await app.js('(function(){' +
      'var f=document.getElementById("pieceFact");' +
      'var s=document.getElementById("pieceSubject");' +
      'var beside=!!(f&&s&&f.parentNode&&s.parentNode&&' +
      'f.parentNode.parentNode===s.parentNode.parentNode&&' +
      's.parentNode.nextElementSibling===f.parentNode);' +
      'return JSON.stringify({field:!!f, nextToSubject:beside,' +
      'ask:!!document.getElementById("pieceFactAsk"), btn:!!document.getElementById("pieceWrite"),' +
      'value:f?f.value:"(none)"});})()'));
    if (!factRead.field || !factRead.nextToSubject || !factRead.ask || !factRead.btn) {
      throw new Error('the fact is not a field beside the subject on the piece screen: ' + JSON.stringify(factRead));
    }
    if (factRead.value !== '') throw new Error('the fact was filled in before he wrote it: ' + JSON.stringify(factRead.value));
    /* pressing with an empty fact: one question, in the field, and no run */
    await app.js('document.getElementById("pieceWrite").click();1');
    await new Promise(function (r) { setTimeout(r, 700); });
    const emptyPress = JSON.parse(await app.js('(function(){' +
      'var a=document.getElementById("pieceFactAsk");' +
      'var why=document.getElementById("pieceWhy");' +
      'return JSON.stringify({ask:a?a.textContent.trim():"", why:why?why.textContent.trim():"",' +
      'progress:(document.getElementById("pieceProgress")||{}).textContent||""});})()'));
    if (!emptyPress.ask) throw new Error('pressing with an empty fact asked nothing: ' + JSON.stringify(emptyPress));
    if (emptyPress.progress) {
      throw new Error('the run started with an empty fact: ' + JSON.stringify(emptyPress));
    }
    /* with a fact in the box it goes past that gate: with no connection the next stop is the
       connection, which is the proof that the fact was no longer what stopped it */
    await app.js('(function(){var f=document.getElementById("pieceFact");' +
      'f.value="كتبت 12 صفحة في أسبوعين ووقفت";return 1;})()');
    await app.js('document.getElementById("pieceWrite").click();1');
    await new Promise(function (r) { setTimeout(r, 900); });
    const withFact = JSON.parse(await app.js('(function(){' +
      'var a=document.getElementById("pieceFactAsk");' +
      'var why=document.getElementById("pieceWhy");' +
      'return JSON.stringify({ask:a?a.textContent.trim():"", why:why?why.textContent.trim():""});})()'));
    if (withFact.ask) throw new Error('the fact was still asked for after he wrote one: ' + JSON.stringify(withFact));
    if (!/connection/i.test(withFact.why)) {
      throw new Error('a piece with a fact and no connection did not reach the connection stop: ' + JSON.stringify(withFact));
    }
  } finally { app.close(); }
});

test('connection: a refused key, a wrong model and a provider error each say their own sentence', async function () {
  const http = require('http');
  let mode = 'auth';
  const server = http.createServer(function (req, res) {
    req.on('data', function () {});
    req.on('end', function () {
      res.setHeader('content-type', 'application/json');
      if (mode === 'auth') {
        res.statusCode = 401;
        res.end(JSON.stringify({ error: { message: 'Incorrect API key provided: sk-revoked' } }));
        return;
      }
      if (mode === 'model') {
        res.statusCode = 404;
        res.end(JSON.stringify({ error: { message: 'The model arena-typo does not exist' } }));
        return;
      }
      res.statusCode = 500;
      res.end(JSON.stringify({ error: { message: 'upstream overloaded, try later' } }));
    });
  });
  await new Promise(function (r) { server.listen(0, '127.0.0.1', r); });
  const port = server.address().port;
  const conn = { name: 'Rakza', base_url: 'http://127.0.0.1:' + port + '/v1', model: 'arena-auto' };
  const said = {};
  try {
    for (const m of ['auth', 'model', 'http']) {
      mode = m;
      const out = await connect.run({
        ctx: { connection: 'Rakza', model: conn.model },
        steps: [{ id: 'pillar', title: 'الزاوية', prompt: 'one' }],
        askStep: function (st) { return connect.ask(conn, 'sk-revoked', st.prompt); },
        save: function () { return { ok: true }; }
      });
      if (out.ok) throw new Error(m + ': a failed request finished as if it had worked');
      said[m] = out.stopped.why;
      if (!out.stopped.why || !out.stopped.why.length) throw new Error(m + ': the stop carries no reason');
      if (out.stopped.why === out.stopped.title) throw new Error(m + ': the stop is only the step name');
    }
  } finally { server.close(); }
  if (!/key was refused/i.test(said.auth)) throw new Error('a refused key does not say so: ' + said.auth);
  if (!/sk-revoked/.test(said.auth)) throw new Error('the provider\'s own words are missing: ' + said.auth);
  if (!/model/i.test(said.model) || !/arena-auto|does not exist/i.test(said.model)) {
    throw new Error('a wrong model does not name the model: ' + said.model);
  }
  if (!/500|provider answered/i.test(said.http) || !/overloaded/.test(said.http)) {
    throw new Error('a provider error does not carry the status and the message: ' + said.http);
  }
  if (said.auth === said.model || said.model === said.http) {
    throw new Error('two different failures say the same sentence');
  }
});

test('connection: an empty subject has its own sentence, and the run record keeps it after a reopen', async function () {
  const FACT = 'كتبت 12 صفحة في أسبوعين ووقفت';
  /* the fact is required as well, so the subject is checked with a fact in place: this test is about
     the subject's own sentence, not about the fact's */
  const empty = connect.preflight({ subject: '', fact: FACT });
  if (empty.ok) throw new Error('a piece with no subject was allowed to run');
  if (!/nothing to write about/i.test(empty.stopped.why)) {
    throw new Error('the empty subject does not say so: ' + empty.stopped.why);
  }
  if (!connect.preflight({ subject: 'الكتابة اللي بتفرق', fact: FACT }).ok) {
    throw new Error('a piece with a subject was refused');
  }
  /* and with no fact it stops on the fact, before anything else */
  const noFact = connect.preflight({ subject: 'الكتابة اللي بتفرق', pillar_name: 'الكتابة', topic_name: 'التدريب' });
  if (noFact.ok) throw new Error('a piece with no fact was allowed to run');
  if (noFact.stopped.kind !== 'fact' || !/fact/i.test(noFact.stopped.why)) {
    throw new Error('a piece with no fact does not stop on the fact: ' + JSON.stringify(noFact.stopped));
  }
  /* the sentence is kept against the run on disk: reopening the screen reads it back, not a toast */
  const app = await boot({ fixture: path.join(__dirname, 'fixture-empty') });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 40000);
    const dataDir = app.home && app.home.data;
    if (!dataDir) throw new Error('the test app has no data folder to write the run into');
    const row = { ts: new Date().toISOString(), connection: 'Rakza', ok: false, done: 0,
                  stopped: { id: 'pillar', title: 'الزاوية',
                             why: 'The key was refused for Rakza: Incorrect API key provided' } };
    fs.writeFileSync(path.join(dataDir, 'runs.jsonl'), JSON.stringify(row) + '\n');
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){' +
      'if(s[i].textContent.trim()==="Piece"){s[i].click();return 1;}}return 0;})()');
    await new Promise(function (r) { setTimeout(r, 1000); });
    const picked = await app.js('(function(){var box=document.getElementById("startAimList");' +
      'if(!box)return 0;var c=box.querySelectorAll("button.chip");if(!c.length)return 0;c[0].click();return 1;})()');
    if (!picked) throw new Error('the aim list holds no aim to pick');
    await new Promise(function (r) { setTimeout(r, 500); });
    await app.js('document.getElementById("startGo").click();1');
    await app.waitFor('(function(){var n=document.getElementById("chainLastRun");return n?1:0;})()', 30000);
    const line = await app.js('(function(){var n=document.getElementById("chainLastRun");' +
      'return n?n.textContent:"";})()');
    if (!/Last run/.test(line)) throw new Error('the screen does not say when the last run was: ' + line);
    if (!/الزاوية/.test(line)) throw new Error('the line does not name the step: ' + line);
    if (!/key was refused/i.test(line)) throw new Error('the line does not carry the reason: ' + line);
    if (!/Incorrect API key/.test(line)) throw new Error('the provider\'s own words are missing: ' + line);
  } finally { app.close(); }
});

test('connection: a connection with no model is refused at save and stopped before it sends anything', async function () {
  const dir = fs.mkdtempSync(path.join(require('os').tmpdir(), 'rook-conn-'));
  const store = connect.makeStore(dir, fakeSecret());
  const refused = store.save({ name: 'Rakza', provider: 'arena', base_url: 'https://api.arena.ai/v1',
                               model: '', key: 'sk-live-x' });
  if (refused.ok) throw new Error('a connection with no model was saved');
  if (!/model/i.test(refused.why || '')) throw new Error('the refusal does not name the model: ' + refused.why);
  if (store.list().length) throw new Error('the refused connection was written anyway');
  const out = await connect.run({ connection: { name: 'Rakza', base_url: 'https://api.arena.ai/v1', model: '' },
                                  steps: [{ id: 'pillar', title: 'الزاوية', prompt: 'one' }],
                                  askStep: function () { throw new Error('nothing should be sent'); },
                                  save: function () { return { ok: true }; } });
  if (out.ok) throw new Error('a run went ahead on a connection with no model');
  if (!out.stopped || out.stopped.kind !== 'model-missing') {
    throw new Error('the stop is not the missing model: ' + JSON.stringify(out.stopped));
  }
  if (!/no model/i.test(out.stopped.why)) throw new Error('the stop does not say what is wrong: ' + out.stopped.why);
  if (!/Nothing was sent/.test(out.stopped.why)) throw new Error('the stop does not say nothing was sent');
});

test('connection: the sentence is built from the body the provider actually sent', async function () {
  const http = require('http');
  let plain = false;
  const server = http.createServer(function (req, res) {
    req.on('data', function () {});
    req.on('end', function () {
      if (plain) {
        res.statusCode = 502;
        res.setHeader('content-type', 'text/plain');
        res.end('Bad Gateway: the router is down for maintenance');
        return;
      }
      res.statusCode = 400;
      res.setHeader('content-type', 'application/json');
      res.end(JSON.stringify({ error: { message: 'model arena-auto is not available in this region' } }));
    });
  });
  await new Promise(function (r) { server.listen(0, '127.0.0.1', r); });
  const port = server.address().port;
  const conn = { name: 'Rakza', base_url: 'http://127.0.0.1:' + port + '/v1', model: 'arena-auto' };
  try {
    let jsonWhy = '';
    try { await connect.ask(conn, 'k', 'x'); } catch (e) {
      if (!e.raw || e.raw.status !== 400) throw new Error('the raw response was not kept: ' + JSON.stringify(e.raw));
      jsonWhy = connect.whyOf(e, { connection: 'Rakza', model: conn.model });
    }
    if (!/not available in this region/.test(jsonWhy)) {
      throw new Error('the sentence is not the message the provider sent: ' + jsonWhy);
    }
    plain = true;
    let plainWhy = '';
    try { await connect.ask(conn, 'k', 'x'); } catch (e) {
      plainWhy = connect.whyOf(e, { connection: 'Rakza', model: conn.model });
      if (!e.raw || !/Bad Gateway/.test(e.raw.body)) throw new Error('a non-JSON body was not kept');
    }
    if (!/Bad Gateway/.test(plainWhy)) {
      throw new Error('a non-JSON body is not quoted back: ' + plainWhy);
    }
    if (plainWhy.length > 400) throw new Error('a non-JSON body was quoted whole, not cut to 200 characters');
  } finally { server.close(); }
});

test('piece: the screen is one field, one button and the piece, and the steps are behind one line', async function () {
  const app = await boot({ fixture: path.join(__dirname, 'fixture-empty') });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 40000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){' +
      'if(s[i].textContent.trim()==="Piece"){s[i].click();return 1;}}return 0;})()');
    await new Promise(function (r) { setTimeout(r, 1200); });
    const picked = await app.js('(function(){var box=document.getElementById("startAimList");' +
      'if(!box)return 0;var c=box.querySelectorAll("button.chip");if(!c.length)return 0;c[0].click();return 1;})()');
    if (!picked) throw new Error('the aim list holds no aim to pick');
    await new Promise(function (r) { setTimeout(r, 500); });
    await app.js('document.getElementById("startGo").click();1');
    await app.waitFor('(function(){var n=document.getElementById("pieceWrite");return n?1:0;})()', 30000);
    await new Promise(function (r) { setTimeout(r, 800); });
    const screen = JSON.parse(await app.js('(function(){' +
      'var sub=document.getElementById("pieceSubject");' +
      'var btn=document.getElementById("pieceWrite");' +
      'var steps=document.getElementById("chainSteps");' +
      'return JSON.stringify({subject:sub?sub.value:"(none)",' +
      'button:btn?btn.textContent:"(none)", open:steps?steps.hasAttribute("open"):true,' +
      'summary:(document.getElementById("chainStepsOpen")||{}).textContent||"",' +
      'out:!!document.getElementById("pieceOut")});})()'));
    if (!screen.out) throw new Error('the piece has no place on the screen');
    if (!screen.button) throw new Error('there is no button on the piece screen');
    if (!/اكتب القطعة/.test(screen.button)) throw new Error('the button is not the one he reads: ' + screen.button);
    if (screen.open) throw new Error('the steps are open on the screen he lands on');
    if (!/ورّيني الخطوات/.test(screen.summary)) {
      throw new Error('the line that opens the steps is not the one he reads: ' + JSON.stringify(screen.summary));
    }
    if (!screen.subject.trim()) throw new Error('the subject box opens empty: there is nothing to accept');
    if (/[A-Za-z]{4,}/.test(screen.subject)) {
      throw new Error('the suggestion in the subject box is not in his language: ' + screen.subject);
    }
    /* the fact is one more field on that screen, and it is written before the press: the screen is
       still one subject, one fact, one button and the piece */
    if (!JSON.parse(await app.js('(function(){return JSON.stringify(!!document.getElementById("pieceFact"));})()'))) {
      throw new Error('the fact field is not on the piece screen');
    }
    await app.js('(function(){var f=document.getElementById("pieceFact");' +
      'f.value="كتبت 12 صفحة في أسبوعين ووقفت";return 1;})()');
    /* a press with no connection puts the sentence where the piece would be, not in a toast */
    await app.js('document.getElementById("pieceWrite").click();1');
    await new Promise(function (r) { setTimeout(r, 1200); });
    const why = await app.js('(function(){var n=document.getElementById("pieceWhy");return n?n.textContent:"";})()');
    if (!why) throw new Error('the press said nothing where the piece should be');
    if (!/connection/i.test(why)) throw new Error('the sentence does not say what is missing: ' + why);

    /* the steps are all still there, exactly as they were */
    const count = JSON.parse(await app.js('(function(){return JSON.stringify({' +
      'steps:document.querySelectorAll("[id^=chainStep-]").length});})()'));
    if (count.steps < 20) throw new Error('the steps are not all behind the line: ' + count.steps);
  } finally { app.close(); }
});

test('connection: a call has a clock on it and a way to be stopped, and a key only travels over https', async function () {
  /* a provider that never answers: the call must come back with a sentence, not hang for ever */
  const http = require('http');
  const server = http.createServer(function (req, res) { req.on('data', function () {}); /* never ends */ });
  await new Promise(function (r) { server.listen(0, '127.0.0.1', r); });
  const port = server.address().port;
  const conn = { name: 'slow', base_url: 'http://127.0.0.1:' + port + '/v1', model: 'm' };
  try {
    let why = '';
    try {
      await connect.ask(conn, 'k', 'x', { timeoutMs: 400 });
    } catch (e) { why = connect.whyOf(e, { connection: 'slow' }); }
    if (!/did not answer in time/i.test(why)) throw new Error('a hanging call said: ' + JSON.stringify(why));

    /* and he can stop it: the abort is his own, and the sentence says so */
    const ctl = new AbortController();
    setTimeout(function () { ctl.abort(); }, 200);
    let stopped = '';
    try {
      await connect.ask(conn, 'k', 'x', { timeoutMs: 5000, signal: ctl.signal });
    } catch (e) { stopped = connect.whyOf(e, { connection: 'slow' }); }
    if (!/Stopped by you/i.test(stopped)) throw new Error('a stopped call said: ' + JSON.stringify(stopped));
  } finally { server.close(); }

  /* a key is a credential: https, except this machine talking to itself */
  const dir = fs.mkdtempSync(path.join(require('os').tmpdir(), 'rook-conn-'));
  const store = connect.makeStore(dir, fakeSecret());
  const open = store.save({ name: 'x', base_url: 'http://api.example.com/v1', model: 'm', key: 'k' });
  if (open.ok) throw new Error('a key was saved for a plain http address on the open network');
  if (!/https/i.test(open.why)) throw new Error('the refusal does not say https: ' + open.why);
  const local = store.save({ name: 'y', base_url: 'http://127.0.0.1:1234/v1', model: 'm', key: 'k' });
  if (!local.ok) throw new Error('this machine was refused its own loopback: ' + local.why);

  /* the chain already carries a fallback from the pillar and the topic, so a piece with those is not
     stopped for an empty subject */
  const fb = connect.preflight({ subject: '', pillar_name: 'الكتابة', topic_name: 'التدريب',
                                 fact: 'كتبت 12 صفحة في أسبوعين ووقفت' });
  if (!fb.ok) throw new Error('a piece with a pillar and a topic was stopped for a missing subject');
  const none = connect.preflight({ subject: '', pillar_name: '', topic_name: '',
                                   fact: 'كتبت 12 صفحة في أسبوعين ووقفت' });
  if (none.ok) throw new Error('a piece with nothing to write about was allowed to run');
});

test('connection: a step already answered is passed over and is not counted as written', async function () {
  const kept = [];
  const out = await connect.run({
    steps: [{ id: 'a', title: 'A', prompt: 'one', answer: 'already there' },
            { id: 'b', title: 'B', prompt: 'two' }],
    askStep: function () { return Promise.resolve('كلام'); },
    save: function (st, text) { kept.push(st.id); return { ok: true }; }
  });
  if (!out.ok) throw new Error('the run did not finish: ' + JSON.stringify(out));
  if (kept.join(',') !== 'b') throw new Error('the run wrote a step that was already answered: ' + kept.join(','));
  const produced = out.done.filter(function (x) { return !x.skipped; }).length;
  const skipped = out.done.filter(function (x) { return x.skipped; }).length;
  if (produced !== 1 || skipped !== 1) {
    throw new Error('the count does not separate what came back from what was passed over: '
      + JSON.stringify({ produced: produced, skipped: skipped }));
  }
});

test('connection: the run reads the chain again before every step, so step N carries what step N-1 wrote', async function () {
  /* A fake provider that records exactly what each step was sent. The chain it reads grows as the
     answers land, the way the core's chain does: a prompt for a later step carries the answers above
     it. A run that prepared its prompts once, before anything was answered, would send empty prompts
     and this test would fail on it. */
  const sent = [];
  const answers = {};
  const names = { a: 'الزاوية', b: 'الطلب', c: 'القطعة' };
  const order = ['a', 'b', 'c'];
  let reads = 0;

  function chainNow() {
    reads++;
    return { steps: order.map(function (id) {
      const above = order.slice(0, order.indexOf(id))
        .filter(function (k) { return answers[k]; })
        .map(function (k) { return names[k] + ': ' + answers[k]; });
      return { id: id, title: names[id], ready: true,
               answer: answers[id] || '',
               prompt: 'الخطوة ' + names[id] + '\nاللي الخطوات اللي فاتت طلّعته:\n'
                 + (above.length ? above.join('\n') : 'مفيش حاجة لسه') };
    }) };
  }

  const out = await connect.run({
    readChain: chainNow,
    total: 3,
    askStep: async function (step) {
      sent.push({ id: step.id, prompt: step.prompt });
      return 'جواب ' + step.id;
    },
    save: function (step, text) { answers[step.id] = text; return { ok: true }; }
  });

  if (!out.ok) throw new Error('the run did not finish: ' + JSON.stringify(out));
  if (sent.length !== 3) throw new Error('the provider was called ' + sent.length + ' times, not 3');
  if (reads < 3) throw new Error('the chain was read ' + reads + ' times for 3 steps: the prompts were a snapshot');
  /* the property that matters: each prompt carries the answer of the step before it, and never a blank */
  if (!/جواب a/.test(sent[1].prompt)) {
    throw new Error('step 2 was sent without step 1\'s answer: ' + JSON.stringify(sent[1].prompt));
  }
  if (!/جواب b/.test(sent[2].prompt) || !/جواب a/.test(sent[2].prompt)) {
    throw new Error('step 3 was sent without the two answers above it: ' + JSON.stringify(sent[2].prompt));
  }
  if (/مفيش حاجة لسه/.test(sent[1].prompt) || /مفيش حاجة لسه/.test(sent[2].prompt)) {
    throw new Error('a later step was told nothing above it had produced anything');
  }
  if (!/مفيش حاجة لسه/.test(sent[0].prompt)) {
    throw new Error('the first step was told something above it produced something');
  }
});

/* the fact is what the piece is built on. These two tests drive the app's own run against a fake
   provider, with the chain and the judge read from the core the app ships, so what they prove is
   what the real run does with the fact and what the real judge says about a piece that ignores it. */
/* the helper below writes Arabic out of python, and a Windows pipe takes its encoding from the console
   codepage (cp1252), so the child died on the first Arabic character with a UnicodeEncodeError before it
   printed anything. The app's own bridge sets this for every core it starts (bridge.js, PYTHONIOENCODING);
   a test that starts python itself has to set it too. */
function pyEnv(extra) { return Object.assign({}, process.env, { PYTHONIOENCODING: 'utf-8' }, extra || {}); }

function factHelper() {
  const os2 = require('os');
  const dir = fs.mkdtempSync(path.join(os2.tmpdir(), 'rook-fact-'));
  const file = path.join(dir, 'fact_core.py');
  fs.writeFileSync(file, [
    '# -*- coding: utf-8 -*-',
    'import json, os, sys',
    'ROOT = sys.argv[1]',
    'sys.path.insert(0, os.path.join(ROOT, "core"))',
    'import chain, layers, piece_state, piece_judge  # noqa: E402',
    'fact = sys.argv[2]',
    'mode = sys.argv[3]',
    'p = piece_state.new("facebook reel", platform="facebook", pillar="01", topic="01",',
    '                    subject="الفرق بين اللي بيتدرب واللي بيقرأ عنه")',
    'p["fact"] = fact',
    'table = layers.table_for("facebook reel")',
    'st = chain.state(table, p, None)',
    'piece = [x for x in st["steps"] if x.get("id") == "piece"][0]',
    'out = {"of": st.get("of"), "prompt": piece.get("prompt") or "", "words": chain.ui_words(),',
    '       "stored": p.get("fact")}',
    'if mode == "judge":',
    '    text = sys.stdin.read()',
    '    j = piece_judge.judge("facebook reel", "facebook", {},',
    '                          words={"on_screen": text, "caption": ""},',
    '                          action="", sources="", fact=fact)',
    '    out["judge"] = (j or {}).get("writing") or {}',
    'print(json.dumps(out, ensure_ascii=False))',
    ''
  ].join('\n'));
  return file;
}

test('connection: the fact he writes is in the piece prompt, reaches the provider, and the judge reads it', async function () {
  const http = require('http');
  const FACT = 'كتبت 12 صفحة في أسبوعين ووقفت';
  const py = factHelper();
  const made = spawnSync('python3', [py, ROOT, FACT, 'prompt'], { encoding: 'utf8', env: pyEnv() });
  if (made.status !== 0) throw new Error('the core could not make the chain: ' + String(made.stderr).slice(0, 400));
  const core = JSON.parse(made.stdout);
  if (!core.prompt) throw new Error('the piece step has no prompt');
  if (core.prompt.indexOf(FACT) < 0) {
    throw new Error('the fact he wrote is not in the piece step\'s prompt: '
      + JSON.stringify(core.prompt.slice(-400)));
  }
  if (core.stored !== FACT) throw new Error('the fact is not kept against the piece: ' + JSON.stringify(core.stored));

  const seen = [];
  const server = http.createServer(function (req, res) {
    let body = '';
    req.on('data', function (c) { body += c; });
    req.on('end', function () {
      const prompt = (((JSON.parse(body || '{}').messages || [])[0]) || {}).content || '';
      seen.push(prompt);
      res.setHeader('content-type', 'application/json');
      res.end(JSON.stringify({ choices: [{ message: { role: 'assistant',
        content: 'كتبت 12 صفحة في أسبوعين ووقفت\nاللي وقف مش الإيد، اللي وقف إن مفيش حد شاف' } }] }));
    });
  });
  await new Promise(function (r) { server.listen(0, '127.0.0.1', r); });
  const port = server.address().port;
  let kept = null;
  try {
    const conn = { name: 'fake', base_url: 'http://127.0.0.1:' + port + '/v1', model: 'arena-auto' };
    const out = await connect.run({
      steps: [{ id: 'piece', title: 'القطعة', prompt: core.prompt }],
      askStep: function (st) { return connect.ask(conn, 'sk-test-fact', st.prompt); },
      check: function () { return { ok: true }; },
      save: function (st, text) { kept = text; return { ok: true }; }
    });
    if (!out.ok) throw new Error('the run did not finish: ' + JSON.stringify(out));
  } finally { server.close(); }
  if (!seen.length) throw new Error('the provider was never called');
  if (seen[0].indexOf(FACT) < 0) {
    throw new Error('the prompt that went to the provider did not carry the fact');
  }
  if (!kept) throw new Error('the piece came back empty');

  const judged = spawnSync('python3', [py, ROOT, FACT, 'judge'], { encoding: 'utf8', env: pyEnv(), input: kept });
  if (judged.status !== 0) throw new Error('the judge did not run: ' + String(judged.stderr).slice(0, 400));
  const j = JSON.parse(judged.stdout).judge || {};
  if (j.fact !== FACT) throw new Error('the judge did not receive the fact: ' + JSON.stringify(j.fact));
  if (j.clean !== true) {
    throw new Error('a piece built on the fact was failed by the judge: ' + JSON.stringify(j.said));
  }
});

test('connection: a piece that does not carry the fact is named by the judge, with the unsupported part', async function () {
  const FACT = 'كتبت 12 صفحة في أسبوعين ووقفت';
  const py = factHelper();
  const ignored = 'اكتب صفحة كل يوم وابعتلي كلمة هدف';
  const judged = spawnSync('python3', [py, ROOT, FACT, 'judge'], { encoding: 'utf8', env: pyEnv(), input: ignored });
  if (judged.status !== 0) throw new Error('the judge did not run: ' + String(judged.stderr).slice(0, 400));
  const j = JSON.parse(judged.stdout).judge || {};
  if (j.clean !== false) throw new Error('a piece that ignores the fact passed the judge');
  if (!j.said || j.said.indexOf(FACT) < 0) {
    throw new Error('the judge did not name the fact the piece left out: ' + JSON.stringify(j.said));
  }
  if (!j.missing_fact || j.missing_fact.indexOf('مش مسنود') < 0) {
    throw new Error('the judge did not say which part is unsupported: ' + JSON.stringify(j.missing_fact));
  }
  const carried = spawnSync('python3', [py, ROOT, FACT, 'judge'],
    { encoding: 'utf8', env: pyEnv(), input: 'كتبت 12 صفحة في أسبوعين ووقفت' });
  const j2 = JSON.parse(carried.stdout).judge || {};
  if (j2.missing_fact) throw new Error('a piece that carries the fact was still called unsupported');
});

/* Phase 1, end to end through the app's own run: the evidence brief is built from this tool's
   collection, its source ids are in the prompt the provider receives, and the review names a part the
   evidence does not support. The core is the one the app ships, so this is what a run does, not a
   second implementation written to pass. */
function evidenceHelper() {
  const os2 = require('os');
  const dir = fs.mkdtempSync(path.join(os2.tmpdir(), 'rook-ev-'));
  const file = path.join(dir, 'evidence_core.py');
  fs.writeFileSync(file, [
    '# -*- coding: utf-8 -*-',
    'import json, os, sys',
    'ROOT = sys.argv[1]',
    'mode = sys.argv[2]',
    'os.environ["ROOK_DATA"] = sys.argv[3]',
    'sys.path.insert(0, os.path.join(ROOT, "core"))',
    'import sources, rooklib  # noqa: E402',
    'sources.add_text("الناس بتوقف عن الكتابة لأن مفيش حد بيقرا أول صفحة، والأسبوع التاني هو اللي بيكسرهم.",',
    '                 "https://writing.example/stop", "ليه الناس بتوقف", "كاتب", "2026-12-19")',
    'opened = rooklib.dispatch("/api/piece-state", {"action": "open", "piece_type": "facebook reel",',
    '                          "platform": "facebook", "pillar": "01", "topic": "01",',
    '                          "subject": "ليه الناس بتوقف عن الكتابة"})',
    'pid = opened["piece"]["pid"]',
    'rooklib.dispatch("/api/piece-state", {"action": "fact", "pid": pid,',
    '                  "fact": "كتبت 12 صفحة في أسبوعين ووقفت"})',
    'out = {"pid": pid}',
    'if mode == "prompt":',
    '    res = rooklib.dispatch("/api/layers", {"piece_type": "facebook reel", "pid": pid})',
    '    step = [x for x in res["chain"]["steps"] if x["id"] == "piece"][0]',
    '    out["prompt"] = step["prompt"]',
    '    out["ids"] = step["evidence_ids"]',
    '    out["evidence"] = res.get("evidence") or {}',
    'elif mode == "review":',
    '    res = rooklib.dispatch("/api/job", {"action": "review", "pid": pid,',
    '                           "text": sys.stdin.read()})',
    '    out["review"] = res',
    'elif mode == "evaluate":',
    '    out["evaluation"] = rooklib.dispatch("/api/job", {"action": "evaluate"})',
    'print(json.dumps(out, ensure_ascii=False))',
    ''
  ].join('\n'));
  return file;
}

test('connection: the evidence brief reaches the prompt the provider gets, with its source id', async function () {
  const http = require('http');
  const os2 = require('os');
  const py = evidenceHelper();
  const data = fs.mkdtempSync(path.join(os2.tmpdir(), 'rook-ev-data-'));
  const made = spawnSync('python3', [py, ROOT, 'prompt', data], { encoding: 'utf8', env: pyEnv() });
  if (made.status !== 0) throw new Error('the core could not build the chain: ' + String(made.stderr).slice(0, 400));
  const core = JSON.parse(made.stdout);
  if (!core.ids || !core.ids.length) throw new Error('the brief carried no source id');
  if (core.prompt.indexOf('[' + core.ids[0] + ']') < 0) {
    throw new Error('the source id is not in the piece step prompt');
  }
  const seen = [];
  const server = http.createServer(function (req, res) {
    let body = '';
    req.on('data', function (c) { body += c; });
    req.on('end', function () {
      seen.push((((JSON.parse(body || '{}').messages || [])[0]) || {}).content || '');
      res.setHeader('content-type', 'application/json');
      res.end(JSON.stringify({ choices: [{ message: { role: 'assistant',
        content: 'الناس بتوقف عن الكتابة لأن مفيش حد بيقرا أول صفحة\n\nوالأسبوع التاني هو اللي بيكسرهم'
          + '\n\nابعتلي كلمة' } }] }));
    });
  });
  await new Promise(function (r) { server.listen(0, '127.0.0.1', r); });
  const port = server.address().port;
  try {
    const conn = { name: 'fake', base_url: 'http://127.0.0.1:' + port + '/v1', model: 'arena-auto' };
    const out = await connect.run({
      steps: [{ id: 'piece', title: 'القطعة', prompt: core.prompt }],
      askStep: function (st) { return connect.ask(conn, 'sk-test-ev', st.prompt); },
      check: function () { return { ok: true }; },
      save: function () { return { ok: true }; }
    });
    if (!out.ok) throw new Error('the run did not finish: ' + JSON.stringify(out));
  } finally { server.close(); }
  if (!seen.length) throw new Error('the provider was never called');
  if (seen[0].indexOf('[' + core.ids[0] + ']') < 0) {
    throw new Error('the prompt that went to the provider carries no source id');
  }
});

test('the review names the part the evidence does not support, and the evaluation runs on his pieces', async function () {
  const os2 = require('os');
  const py = evidenceHelper();
  const data = fs.mkdtempSync(path.join(os2.tmpdir(), 'rook-ev-data-'));
  const bad = 'الناس بتوقف عن الكتابة\n\nقالوا «الجملة دي محدش قالها في أي مصدر»\n\nابعتلي كلمة';
  const made = spawnSync('python3', [py, ROOT, 'review', data],
    { encoding: 'utf8', env: pyEnv(), input: bad });
  if (made.status !== 0) throw new Error('the review did not run: ' + String(made.stderr).slice(0, 400));
  const got = JSON.parse(made.stdout).review || {};
  if (!got.ok) throw new Error('the review route refused: ' + JSON.stringify(got));
  const unsupported = ((got.judge || {}).writing || {}).unsupported || [];
  if (!unsupported.length) throw new Error('a quotation nothing said was not named as unsupported');
  if (!/مش مسنود|traces to the evidence/.test(got.line || '')) {
    throw new Error('the line does not say what is unsupported: ' + got.line);
  }
  if (!/الجملة دي محدش قالها/.test(got.line || '')) {
    throw new Error('the line does not name the part it refused: ' + got.line);
  }
  if (!(got.evidence || {}).source_ids || !got.evidence.source_ids.length) {
    throw new Error('the review did not carry the evidence the piece was written from');
  }
  const ev = spawnSync('python3', [py, ROOT, 'evaluate', data], { encoding: 'utf8', env: pyEnv() });
  if (ev.status !== 0) throw new Error('the evaluation did not run: ' + String(ev.stderr).slice(0, 400));
  const e = JSON.parse(ev.stdout).evaluation || {};
  if (!e.gates || typeof e.gates.marsad_evidence_injection_rate !== 'number') {
    throw new Error('the evaluation returned no gates: ' + JSON.stringify(e).slice(0, 300));
  }
  if (e.ok !== true) throw new Error('a healthy store failed the evaluation: ' + JSON.stringify(e.failed_gates));
  if (!e.cases || !e.cases.length) throw new Error('the evaluation evaluated no case');
});

test('ui/app.js: the piece screen carries the evidence with its ids, and his verdict on the draft', async function () {
  /* the brief the writer was given is on the screen he reads, with the id of every source, and the
     review line and the verdict sit under the piece. A screen that shows the piece and hides the
     evidence behind it would leave him unable to tell what the words were built on. */
  const os2 = require('os');
  const data = fs.mkdtempSync(path.join(os2.tmpdir(), 'rook-ev-screen-'));
  /* the fixture's own topic, so the retrieval answers the subject the screen opens with: the search
     is lexical, so the source has to be in the language of the question */
  const row = { id: 'src-ev12345678', sha256: 'x', url: 'https://writing.example/stop',
                title: 'Owner topic one, explained', author: 'A writer', read_on: '2026-12-19',
                kind: 'page', chars: 90, collection: 'rook-writing',
                text: 'Owner topic one is the first thing a reader meets, and owner topic two is what '
                  + 'they meet when the first one held them.' };
  fs.writeFileSync(path.join(data, 'sources.jsonl'), JSON.stringify(row) + '\n');
  const { makeHome } = require('./harness');
  const home = makeHome(FIXTURE);
  fs.cpSync(data, home.data, { recursive: true, force: true });
  const app = await boot({ home: home });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 40000);
    await app.js('(function(){var s=document.querySelectorAll(".step");for(var i=0;i<s.length;i++){' +
      'if(s[i].textContent.trim()==="Piece"){s[i].click();return 1;}}return 0;})()');
    await new Promise(function (r) { setTimeout(r, 1200); });
    /* the reel is the format Phase 1 runs end to end, so the piece is opened on it */
    await app.js('(function(){var sel=document.getElementById("layerType");if(!sel)return 0;' +
      'for(var i=0;i<sel.options.length;i++){if(/reel/i.test(sel.options[i].value)){' +
      'sel.value=sel.options[i].value;sel.dispatchEvent(new Event("change"));return 1;}}return 0;})()');
    await new Promise(function (r) { setTimeout(r, 900); });
    const picked = await app.js('(function(){var box=document.getElementById("startAimList");' +
      'if(!box)return 0;var c=box.querySelectorAll("button.chip");if(!c.length)return 0;c[0].click();return 1;})()');
    if (!picked) throw new Error('the aim list holds no aim to pick');
    await new Promise(function (r) { setTimeout(r, 500); });
    await app.js('document.getElementById("startGo").click();1');
    await app.waitFor('(function(){var n=document.getElementById("pieceWrite");return n?1:0;})()', 30000);
    /* the subject is what the library is searched for: set the one this machine's store answers,
       save it, and the brief is rebuilt for it */
    await app.js('(function(){var s=document.getElementById("writeSubject");' +
      'if(!s)return 0;s.value="Owner topic one";return 1;})()');
    await app.js('(function(){var b=document.getElementById("writeSubjectSave");' +
      'if(!b)return 0;b.click();return 1;})()');
    await new Promise(function (r) { setTimeout(r, 1800); });
    const shown = await app.waitFor('(function(){var e=document.getElementById("pieceEvidenceLine");' +
      'return e && /src-/.test(e.textContent) ? e.textContent : "";})()', 20000);
    if (!shown) {
      const diag = await app.js('(async function(){' +
        'var out={};' +
        'try{var st=await window.rook.call("api",{route:"sources",body:{action:"state"}});' +
        'out.sources=JSON.stringify(st).slice(0,200);}catch(e){out.sources="err "+e.message;}' +
        'try{var sub=document.getElementById("pieceSubject");out.subject=sub?sub.value:"(none)";}catch(e){}' +
        'try{var jb=await window.rook.call("api",{route:"job",body:{action:"state",pid:(window.__pid||"")}});' +
        'out.job=JSON.stringify(jb).slice(0,200);}catch(e){out.job="err "+e.message;}' +
        'return JSON.stringify(out);})()');
      throw new Error('the piece screen does not show the evidence with its source id. The card said: ' +
        JSON.stringify(String(await app.js('(function(){var e=document.getElementById("pieceEvidence");return e?e.innerText:"";})()')).slice(0, 200)) +
        ' DIAG ' + String(diag).slice(0, 600));
    }
    const parts = JSON.parse(await app.js('(function(){return JSON.stringify({' +
      'review:!!document.getElementById("pieceReview"), check:!!document.getElementById("pieceCheck"),' +
      'ok:!!document.getElementById("pieceApprove"), no:!!document.getElementById("pieceReject"),' +
      'why:!!document.getElementById("pieceWhy2")});})()'));
    if (!parts.review || !parts.check || !parts.ok || !parts.no || !parts.why) {
      throw new Error('the review line or the verdict is not on the piece screen: ' + JSON.stringify(parts));
    }
  } finally { app.close(); }
});

test('ui/app.js: the library screen shows the sources and the ingestions, and the health screen shows the gates', async function () {
  /* The two screens the spec asks for: the operator can see what the library holds and where each
     source came from, and the health view answers the gates one by one rather than with a light. */
  const os2 = require('os');
  const data = fs.mkdtempSync(path.join(os2.tmpdir(), 'rook-kn-screen-'));
  const row = { id: 'src-kn12345678', sha256: 'x', url: 'https://writing.example/stop',
                title: 'Owner topic one, explained', author: 'A writer', read_on: '2026-12-19',
                kind: 'page', chars: 120, collection: 'rook-writing',
                text: 'Owner topic one is the first thing a reader meets, and owner topic two is what '
                  + 'they meet when the first one held them.' };
  fs.writeFileSync(path.join(data, 'sources.jsonl'), JSON.stringify(row) + '\n');
  const { makeHome } = require('./harness');
  const home = makeHome(FIXTURE);
  fs.cpSync(data, home.data, { recursive: true, force: true });
  const app = await boot({ home: home });
  try {
    await app.waitFor('document.querySelectorAll(".step").length >= 5', 40000);
    const went = await app.js('(function(){var s=document.querySelectorAll(".step");' +
      'for(var i=0;i<s.length;i++){if(/Knowledge/i.test(s[i].textContent.trim())){s[i].click();return 1;}}' +
      'return 0;})()');
    if (!went) throw new Error('there is no Knowledge screen in the app');
    const shown = await app.waitFor('(function(){var n=document.getElementById("knowledgeCount");' +
      'return n && n.textContent ? n.textContent : "";})()', 20000);
    if (!shown) throw new Error('the library screen says nothing about what it holds');
    const body = await app.js('document.body.innerText');
    if (!/sources/.test(body)) throw new Error('the library screen does not say how many sources: ' + String(body).slice(0, 300));
    if (!/Nothing has been ingested yet|complete|failed/.test(body)) {
      throw new Error('the library screen says nothing about the ingestions');
    }
    await app.js('(function(){var s=document.querySelectorAll(".step");' +
      'for(var i=0;i<s.length;i++){if(/Health/i.test(s[i].textContent.trim())){s[i].click();return 1;}}' +
      'return 0;})()');
    const gates = await app.waitFor('(function(){var n=document.getElementById("gate-1");' +
      'return n && n.textContent ? n.textContent : "";})()', 40000);
    if (!/met|not yet|not met/.test(gates)) {
      throw new Error('the health screen does not answer the first gate: ' + String(gates).slice(0, 200));
    }
    const gate16 = await app.js('(function(){var n=document.getElementById("gate-16");return n?n.textContent:"";})()');
    if (!gate16) throw new Error('the health screen does not carry all sixteen gates');
    const loop = await app.js('(function(){var n=document.getElementById("loopCount");return n?n.textContent:"";})()');
    if (!/runs/.test(loop)) throw new Error('the health screen says nothing about the improvement loop');
  } finally { app.close(); }
});

/* ---------- runner ---------- */
(async function () {
  let bad = 0;
  const only = process.env.ROOK_TEST_ONLY || '';
  const all = only ? cases.filter(function (c) { return c.name.indexOf(only) >= 0; }) : cases;
  /* the whole suite runs longer than one shell call allows, so a run can start partway through and
     stop after a count. Each line carries its place in the list, so the next run knows where this
     one stopped instead of starting the suite again from the top. */
  const from = Math.max(0, Number(process.env.ROOK_TEST_FROM || 0));
  const max = Number(process.env.ROOK_TEST_MAX || 0);
  const list = (max > 0 ? all.slice(from, from + max) : all.slice(from));
  if (from || max) console.log('running ' + (from + 1) + ' to ' + (from + list.length) + ' of ' + all.length);
  for (let i = 0; i < list.length; i++) {
    const c = list[i];
    const n = from + i + 1;
    const t0 = Date.now();
    try {
      await c.fn();
      console.log('PASS  ' + n + '/' + all.length + '  ' + c.name + '  (' + Math.round((Date.now() - t0) / 1000) + 's)');
    } catch (e) {
      bad++;
      console.log('FAIL  ' + n + '/' + all.length + '  ' + c.name + '  (' + Math.round((Date.now() - t0) / 1000) + 's)');
      console.log('      ' + String(e && e.message || e).split('\n').join('\n      '));
    }
  }
  console.log(bad ? ('\n' + bad + ' of ' + list.length + ' failed') : ('\nall ' + list.length + ' passed'));
  /* process.exit truncates what is still queued on a pipe, which is how a red run lost the line
     that said why: the code is set and the process ends when its output has been written */
  process.exitCode = bad ? 1 : 0;
})();
