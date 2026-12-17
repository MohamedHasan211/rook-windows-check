'use strict';
/* The Piece screen, seen: the packaged app is started the way a person starts it, the Piece screen
   is opened, a piece is opened from the row that names it, and a picture is taken of that row and
   the first layer card under it.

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
  const app = await harness.boot({ exe: exe });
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

    /* every card must now carry this piece's prompt, not the type's */
    const cards = await app.waitFor(
      "(function () { const l = document.querySelector('#layerList');" +
      "return l ? l.querySelectorAll('.card, .layer, article, section').length : 0; })()", 30000);
    const firstCard = await app.js(
      "(function () { const l = document.querySelector('#layerList'); if (!l) return null;" +
      "const c = l.firstElementChild; if (!c) return null;" +
      "const t = (c.innerText || '').replace(/\\s+/g, ' ');" +
      "return { heading: (c.querySelector('h3, h2, h4') || {}).innerText || ''," +
      " hasThisPiece: t.indexOf('THIS PIECE') >= 0 || t.indexOf('as it stands') >= 0," +
      " hasSubject: t.indexOf('Subject:') >= 0, text: t.slice(0, 400) }; })()");
    say('cards: ' + cards);
    say('first card: ' + JSON.stringify(firstCard));
    if (!firstCard || !firstCard.hasThisPiece) {
      say('FAIL: the first layer card does not carry the piece section');
      process.exit(1);
    }

    /* the picture: the piece row and the first card under it, in one frame */
    const clip = await app.js(
      "(function () { const row = document.querySelector('#layerPiece');" +
      "const list = document.querySelector('#layerList'); if (!row || !list) return null;" +
      "const card = list.firstElementChild; if (!card) return null;" +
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
  } finally {
    app.close();
  }
})().catch(function (e) {
  console.log('FAIL: ' + (e && e.stack || e));
  process.exit(1);
});
