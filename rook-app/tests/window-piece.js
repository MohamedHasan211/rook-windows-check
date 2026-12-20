'use strict';
/* The Piece screen, seen: the packaged app is started the way a person starts it, the Piece screen
   is opened, a piece is opened from the row that names it, and a picture is taken of that row and
   the first layer card under it.

   The piece is opened after his kit is loaded, not before: since 20 December the pillar pick on that
   screen comes only from his own kit, because the four shipped rows are examples and not choices for
   his month. A run that opened the pick first found it empty - correctly - and stopped there.

   Why this exists: the prompts on that screen were only ever checked as text. The author of the
   patch has no Electron and no display, so the only proof that the row is on the screen, that the
   button opens a piece, and that the cards carry that piece's prompt is a window that was opened
   and photographed. That is this script, run by the Windows workflow.

   Usage: node tests/window-piece.js <path to Rook.exe> <path to the png>
   Exit 0 only if the piece row appeared, a piece opened, and the picture was written. */
const fs = require('fs');
const path = require('path');
const harness = require('./harness');

const exe = process.argv[2] || path.join(process.env.ROOK_STAGE || '', 'Rook.exe');
const out = process.argv[3] || path.join(__dirname, 'window-piece.png');

function say(line) { console.log(line); }

(async function () {
  if (!exe || !fs.existsSync(exe)) {
    say('FAIL: no executable to start at ' + exe);
    process.exit(1);
  }
  say('starting: ' + exe);
  /* ROOK_WINDOW_APPDIR is for a run on the machine that builds Rook: there is no packaged Rook.exe
     here, so the window is this repo's own folder started with this repo's Electron. The workflow
     passes the packaged exe and needs neither variable. */
  const app = await harness.boot({ exe: exe, appDir: process.env.ROOK_WINDOW_APPDIR || null });
  try {
    /* the window is up when the nav is drawn */
    const nav = await app.waitFor("!!document.querySelector('button.step')", 30000);
    if (!nav) {
      say('FAIL: the window opened but drew no nav. body text:');
      say(String(await app.js('(document.body && document.body.innerText || "").slice(0, 800)')));
      process.exit(1);
    }
    const clicked = await app.js(
      "(() => { const b = [].slice.call(document.querySelectorAll('button.step'))" +
      ".filter(function (x) { return x.textContent.trim() === 'Piece'; })[0];" +
      "if (!b) return 'no Piece button in: ' + [].slice.call(document.querySelectorAll('button.step'))" +
      ".map(function (x) { return x.textContent.trim(); }).join(' | ');" +
      "b.click(); return 'clicked'; })()");
    say('nav: ' + clicked);
    if (clicked !== 'clicked') {
      say('FAIL: the Piece screen has no nav button');
      process.exit(1);
    }


    /* ---- the way in: the "Write a post" card, drawn, with its four questions ---- */
    const startRow = await app.waitFor("!!document.querySelector('#startCard')", 30000);
    if (!startRow) {
      say('FAIL: the Piece screen drew no "Write a post" card');
      say(String(await app.js('(document.body && document.body.innerText || "").slice(-1200)')));
      process.exit(1);
    }
    const readCard =
      "(function () { const c = document.querySelector('#startCard'); if (!c) return null;" +
      "const labels = [].slice.call(c.querySelectorAll('label')).map(function (l) { return l.innerText.trim(); });" +
      "const ids = ['startPlatform', 'startType', 'startAim', 'startTopic'];" +
      "return { labels: labels, drawn: ids.filter(function (i) { return !!document.getElementById(i); })," +
      " platformChoices: (document.querySelector('#startPlatform') || { options: [] }).options.length," +
      " typeChoices: (document.querySelector('#startType') || { options: [] }).options.length," +
      " topicChoices: (document.querySelector('#startTopic') || { options: [] }).options.length," +
      " hasIdeas: !!document.querySelector('#startIdeas'), hasGo: !!document.querySelector('#startGo')," +
      " hasWayIn: !!document.querySelector('#startAimLoadKit')," +
      " example: (document.querySelector('#startAimExample') || {}).innerText || ''," +
      " hint: (document.querySelector('#startHint') || {}).innerText || '' }; })()";

    /* the card as a fresh install draws it: nothing inside Rook is a brand yet, and the card is open on
       the four examples Rook ships with - the four questions drawn, the button live, and a line above
       them saying they are examples and not his. It used to be closed here, which left a person with no
       kit unable to start a post at all. This run starts in exactly that state, so it is asserted here
       rather than stepped over. */
    /* the card draws once, says it is reading the aims, and draws again when they arrive. Reading it
       in that first moment reads a card that has not answered yet, so the settled card is waited for -
       the same assertions, on the card as it is when the screen has finished. */
    const settled = await app.waitFor(
      "(function () { var h = (document.querySelector('#startHint') || {}).innerText || '';" +
      "return /Reading the aims/.test(h) ? '' : 'settled'; })()", 30000);
    if (!settled) say('(the card still said it was reading the aims after 30s, so it is read as it stands)');
    const fresh = await app.js(readCard);
    say('start card, no brand inside Rook: ' + JSON.stringify(fresh));
    if (!fresh) {
      say('FAIL: the "Write a post" card could not be read');
      process.exit(1);
    }
    /* a card that came back closed is the fault this block exists for: with no kit he must still be
       able to start a post, on the examples, and the card must say they are examples */
    if (/^Closed:/.test(String(fresh.hint || '').trim())) {
      say('FAIL: the card came back closed with no brand inside Rook. hint: ' + fresh.hint);
      process.exit(1);
    }
    const missing = ['startPlatform', 'startType', 'startAim', 'startTopic']
      .filter(function (i) { return fresh.drawn.indexOf(i) < 0; });
    if (fresh.drawn.length !== 4 || missing.length) {
      say('FAIL: the open card is missing a question with no brand inside Rook: ' +
        JSON.stringify({ drawn: fresh.drawn, missing: missing }));
      process.exit(1);
    }
    if (!fresh.hasIdeas || !fresh.hasGo) {
      say('FAIL: the open card drew no ideas or no button with no brand inside Rook: ' +
        JSON.stringify({ hasIdeas: fresh.hasIdeas, hasGo: fresh.hasGo }));
      process.exit(1);
    }
    if (!/example/i.test(String(fresh.example || ''))) {
      say('FAIL: the card does not say the rows it offers are examples. its line: ' + fresh.example);
      process.exit(1);
    }
    const shot0 = await shootCard(out.replace(/piece/, 'start-examples'),
      'the open Write a post card, on the examples Rook ships with');
    if (!shot0) {
      say('FAIL: the open Write a post card could not be captured');
      process.exit(1);
    }

    /* the way in. The card's own line names the screen the brand comes in on, and the
       door there is a native folder picker a script cannot press. So the screen it names is checked
       for its door, and the folder is handed in on the Record screen's kit card, which takes a typed
       folder. The brand itself is the seed folder that ships inside the package. */
    const seed = process.env.ROOK_WINDOW_SEED || path.join(path.dirname(exe), 'resources', 'app', 'seed');
    if (!fs.existsSync(path.join(seed, 'brand.json'))) {
      say('FAIL: the packaged app has no seed brand to load at ' + seed);
      process.exit(1);
    }
    const navTo = function (label) {
      const q = JSON.stringify(label);
      return "(() => { const b = [].slice.call(document.querySelectorAll('button.step'))" +
        ".filter(function (x) { return x.textContent.trim() === " + q + "; })[0];" +
        "if (!b) return 'no nav button for ' + " + q + ";" +
        "b.click(); return 'clicked'; })()";
    };
    const toStrategy = await app.js(navTo('Strategy'));
    say('to the Strategy screen: ' + toStrategy);
    if (toStrategy !== 'clicked') {
      say('FAIL: ' + toStrategy);
      process.exit(1);
    }
    const door = await app.waitFor(
      "(function () { const c = document.querySelector('#strategyImport');" +
      "return c && document.querySelector('#importKit') ? 'there' : ''; })()", 30000);
    if (!door) {
      say('FAIL: the screen the card names has no card to bring a brand in');
      say(String(await app.js('(document.body && document.body.innerText || "").slice(-1200)')));
      process.exit(1);
    }
    say('the Strategy screen has the door the card names');
    const toRecord = await app.js(navTo('Record'));
    say('to the Record screen: ' + toRecord);
    if (toRecord !== 'clicked') {
      say('FAIL: ' + toRecord);
      process.exit(1);
    }
    const field = await app.waitFor("!!document.querySelector('#brandKitPath')", 30000);
    if (!field) {
      say('FAIL: the Record screen drew no kit folder field');
      say(String(await app.js('(document.body && document.body.innerText || "").slice(-1200)')));
      process.exit(1);
    }
    const load = await app.js(
      "(() => { const f = document.querySelector('#brandKitPath'); const b = document.querySelector('#brandKitLoad');" +
      "if (!f || !b) return 'no kit card'; f.value = " + JSON.stringify(seed) + "; b.click(); return 'clicked'; })()");
    say('load the seed brand: ' + load);
    if (load !== 'clicked') {
      say('FAIL: the kit card has no field and button to load a folder');
      process.exit(1);
    }
    /* the kit card already carries a summary before anything is loaded ("No brand folder is loaded
       yet"), so waiting for "a summary" waits for nothing. What is waited for here is a summary that
       says a brand came in, or the card's own line that says which folder it was loaded from. */
    const loadedNow = await app.waitFor(
      "(function () { const s = (document.querySelector('#brandKitSummary') || {}).innerText || '';" +
      "const n = (document.querySelector('#brandKitNow') || {}).innerText || '';" +
      "const ok = /Brand:/.test(s) || /Loaded from/.test(n);" +
      "return ok ? (s + ' | ' + n) : ''; })()", 40000);
    const summary = String(loadedNow || '').replace(/\s+/g, ' ').trim();
    say('kit card after Load: ' + (summary || 'still says nothing is loaded'));
    if (!loadedNow) {
      say('FAIL: the kit card never said a brand came in, so the seed folder was not read');
      say(String(await app.js('(document.body && document.body.innerText || "").slice(-1200)')));
      process.exit(1);
    }
    /* the card has to name the folder it read, not just say a brand arrived */
    if (summary.indexOf(seed) < 0) {
      say('FAIL: the kit card does not name the folder it loaded. it says: ' + summary);
      process.exit(1);
    }

    /* back to the Piece screen: with a brand inside Rook the card is open, the four questions and the
       buttons, which is what the card promised with no brand inside Rook */
    const backToPiece = await app.js(navTo('Piece'));
    say('back to Piece: ' + backToPiece);
    if (backToPiece !== 'clicked') {
      say('FAIL: the nav has no Piece button after the brand was loaded');
      process.exit(1);
    }
    /* the moment the screen comes back: while the aims are still being read the card must say it is
       reading, never that there is no brand inside Rook. The brand is in, and telling him otherwise is
       a false statement about his own folder. */
    const early = String(await app.js("(document.querySelector('#startHint') || {}).innerText || ''")).replace(/\s+/g, ' ').trim();
    say('card the moment the screen came back: ' + early);
    if (!early) {
      say('FAIL: the card printed nothing the moment the screen came back');
      process.exit(1);
    }
    if (/no brand kit is inside Rook/.test(early) || /could not be read/.test(early)) {
      say('FAIL: the card says there is no brand, or that the read failed, while the aims are being read: ' + early);
      process.exit(1);
    }
    if (!/Reading the aims/.test(early)) say('(the answer landed before the first draw, so the reading sentence was not seen)');
    const opened2 = await app.waitFor(
      "(function () { const ids = ['startPlatform', 'startType', 'startAim', 'startTopic'];" +
      "return ids.every(function (i) { return !!document.getElementById(i); }) &&" +
      " document.querySelector('#startIdeas') && document.querySelector('#startGo') ? 'open' : ''; })()", 40000);
    const asks = await app.js(readCard);
    say('start card, brand loaded: ' + JSON.stringify(asks));
    if (!opened2 || !asks || asks.drawn.length !== 4 || !asks.hasIdeas || !asks.hasGo) {
      say('FAIL: the card is missing one of the four questions, the ideas button or the start button');
      process.exit(1);
    }

    async function shootCard(file, label) {
      const c = await app.js(
        "(function () { const card = document.querySelector('#startCard'); if (!card) return null;" +
        "card.scrollIntoView({ block: 'start' });" +
        "const a = card.getBoundingClientRect();" +
        "return { x: Math.max(0, a.left + window.scrollX - 10), y: Math.max(0, a.top + window.scrollY - 10)," +
        " width: Math.min(document.documentElement.scrollWidth, a.width + 20), height: a.height + 20, scale: 1 }; })()");
      if (!c || !c.width || !c.height) return null;
      const png = await app.shot({ clip: c, captureBeyondViewport: true });
      if (!png) return null;
      fs.writeFileSync(file, Buffer.from(png, 'base64'));
      say('screenshot: ' + label + ' ' + file + ' (' + fs.statSync(file).size + ' bytes)');
      return file;
    }

    const startPng = out.replace(/piece/, 'start');
    const shot1 = await shootCard(startPng, 'the Write a post card');
    if (!shot1) {
      say('FAIL: the Write a post card could not be captured');
      process.exit(1);
    }

    /* the row that names the piece, and the two picks it holds */
    const row = await app.waitFor("!!document.querySelector('#layerPiece')", 30000);
    if (!row) {
      say('FAIL: the Piece screen drew no "the piece these prompts are written for" row');
      say(String(await app.js('(document.body && document.body.innerText || "").slice(0, 1200)')));
      process.exit(1);
    }
    const pillars = await app.waitFor(
      "(function () { const s = document.querySelector('#layerPillar');" +
      "return s ? s.options.length : 0; })()", 30000);
    if (!pillars) {
      say('FAIL: the pillar pick is empty, so no piece can be opened');
      say(String(await app.js("(document.querySelector('#layerPiece') || {}).innerText || ''")));
      process.exit(1);
    }
    const picked = await app.js(
      "(() => { const p = document.querySelector('#layerPillar'); const t = document.querySelector('#layerTopic');" +
      "return { pillar: p ? p.value : null, pillarLabel: p && p.options[p.selectedIndex] ? p.options[p.selectedIndex].text : ''," +
      "topic: t ? t.value : null, topicLabel: t && t.options[t.selectedIndex] ? t.options[t.selectedIndex].text : ''," +
      "pillars: p ? p.options.length : 0, topics: t ? t.options.length : 0 }; })()");
    say('picks: ' + JSON.stringify(picked));

    /* the button is drawn once a type table is read, because a piece is opened against a type: waiting
       for it here is waiting for the screen to be ready, not a way round the check below */
    const ready = await app.waitFor("document.querySelector('#layerOpenPiece') ? 'ready' : ''", 30000);
    if (!ready) {
      say('FAIL: no "Open this piece" button was drawn, so no type table was read');
      say(String(await app.js("(document.querySelector('#layerCard') || {}).innerText || ''")));
      process.exit(1);
    }
    const open = await app.js("(() => { const b = document.querySelector('#layerOpenPiece');" +
      "if (!b) return 'no open button'; b.click(); return 'clicked'; })()");
    say('open: ' + open);
    if (open !== 'clicked') {
      say('FAIL: the row has no "Open this piece" button');
      process.exit(1);
    }
    const opened = await app.waitFor(
      "(document.querySelector('#layerPieceOpen') || {}).textContent || ''", 40000);
    if (!opened) {
      say('FAIL: the button was pressed and no piece opened. row text now:');
      say(String(await app.js("(document.querySelector('#layerPiece') || {}).innerText || ''")));
      process.exit(1);
    }
    say('open row: ' + String(opened).replace(/\s+/g, ' ').trim());
    if (/^Open:\s*·/.test(String(opened).replace(/\s+/g, ' ').trim())) {
      say('FAIL: the piece opened with no type, so its record names none while its prompts come from a table');
      process.exit(1);
    }

    /* every card must now carry this piece's prompt, not the type's. The cards are <details>
       elements and their prompt is inside, so the first one is opened before it is read. */
    const cards = await app.waitFor(
      "(function () { const l = document.querySelector('#layerList');" +
      "return l ? l.querySelectorAll('details.trace').length : 0; })()", 30000);
    const firstCard = await app.js(
      "(function () { const c = document.querySelector('#layerCard-1') || document.querySelector('#layerList details.trace');" +
      "if (!c) return null; c.open = true;" +
      "const pre = c.querySelector('pre.layerPrompt');" +
      "const t = ((pre && pre.innerText) || c.innerText || '').replace(/\\s+/g, ' ');" +
      "return { heading: (c.querySelector('summary') || {}).innerText || ''," +
      " hasThisPiece: t.indexOf('THIS PIECE') >= 0," +
      " hasSubject: t.indexOf('Subject:') >= 0, text: t.slice(0, 300) }; })()");
    say('cards: ' + cards);
    say('first card: ' + JSON.stringify(firstCard));
    if (!firstCard || !firstCard.hasThisPiece) {
      say('FAIL: the first layer card does not carry the piece section');
      process.exit(1);
    }

    /* the picture: the piece row and the first card under it, in one frame */
    const clip = await app.js(
      "(function () { const row = document.querySelector('#layerPiece');" +
      "const card = document.querySelector('#layerCard-1') || (document.querySelector('#layerList') || {}).firstElementChild;" +
      "if (!row || !card) return null;" +
      "const a = row.getBoundingClientRect(); const b = card.getBoundingClientRect();" +
      "const left = Math.min(a.left, b.left) + window.scrollX; const top = Math.min(a.top, b.top) + window.scrollY;" +
      "const right = Math.max(a.right, b.right) + window.scrollX; const bottom = Math.max(a.bottom, b.bottom) + window.scrollY;" +
      "return { x: Math.max(0, left - 14), y: Math.max(0, top - 14)," +
      " width: Math.min(document.documentElement.scrollWidth, right - left + 28)," +
      " height: bottom - top + 28, scale: 1 }; })()");
    if (!clip || !clip.width || !clip.height) {
      say('FAIL: could not measure the piece row and the first card');
      process.exit(1);
    }
    const data = await app.shot({ clip: clip, captureBeyondViewport: true });
    if (!data) {
      say('FAIL: the browser answered the capture with nothing');
      process.exit(1);
    }
    fs.mkdirSync(path.dirname(out), { recursive: true });
    fs.writeFileSync(out, Buffer.from(data, 'base64'));
    say('screenshot: ' + out + ' (' + fs.statSync(out).size + ' bytes, clip ' + JSON.stringify(clip) + ')');
    say('RESULT: the Piece screen opened a piece and its first layer card carries that piece\'s prompt.');

    const before = asks.topicChoices;
    await app.js("(() => { const b = document.querySelector('#startIdeas'); if (b) b.click(); return 1; })()");
    const ideas = await app.waitFor(
      "(function () { const t = document.querySelector('#startTopic');" +
      "return t && t.options.length > " + before + " ? [].slice.call(t.options).map(function (o) { return o.text; }) : 0; })()",
      20000);
    say('ideas: ' + (ideas ? JSON.stringify(ideas.slice(0, 6)) : 'none arrived in the topic pick'));
    if (ideas) {
      const shot2 = await shootCard(out.replace(/piece/, 'start-ideas'), 'the card after Give me ideas');
      if (!shot2) say('(the card could not be captured a second time)');
    }
    say('RESULT: the Write a post card is drawn with its four questions' +
        (ideas ? ', and Give me ideas fills the topic pick.' : ', but Give me ideas put nothing in the topic pick.'));
  } finally {
    app.close();
  }
})().catch(function (e) {
  console.log('FAIL: ' + (e && e.stack || e));
  process.exit(1);
});
