'use strict';
/* installed before any other statement, so a script that stops says so where he is looking: the
   start panel on screen, in plain words, and the same line in startup.log under [start]. Without
   this a throw after the first start line leaves the window sitting on "Starting Rook" forever,
   which is the same dead window in a quieter form. */
(function () {
  function stopped(what) {
    try { console.log('[start] ' + what); } catch (e) {}
    try {
      var line = document.getElementById('firstPaintLine');
      if (line) {
        line.textContent = what;
        if (!document.getElementById('startRetry')) {
          var box = document.getElementById('firstPaint');
          if (box) {
            var b = document.createElement('button');
            b.className = 'btn';
            b.type = 'button';
            b.id = 'startRetry';
            b.textContent = 'Try again';
            b.onclick = function () { location.reload(); };
            box.appendChild(b);
          }
        }
        return;
      }
      /* the screens are already drawn: the fault still goes on the page, above them */
      var main = document.getElementById('main');
      if (!main) return;
      var d = document.getElementById('scriptStopped');
      if (!d) {
        d = document.createElement('section');
        d.className = 'card';
        d.id = 'scriptStopped';
        main.insertBefore(d, main.firstChild);
      }
      d.textContent = what;
    } catch (e) {}
  }
  window.onerror = function (message, source, lineNo, colNo, error) {
    var where = (error && error.stack) ? String(error.stack).split('\n')[1] || '' : '';
    if (!where && source) where = source + ':' + lineNo;
    stopped('Rook\u2019s script stopped: ' + (message || 'an error') +
      (where ? ' (' + String(where).trim().slice(0, 160) + ')' : ''));
    return false;
  };
  window.onunhandledrejection = function (ev) {
    var r = ev && ev.reason;
    var msg = (r && (r.message || String(r))) || 'a step never finished';
    var where = (r && r.stack) ? String(r.stack).split('\n')[1] || '' : '';
    stopped('Rook\u2019s script stopped: ' + msg +
      (where ? ' (' + String(where).trim().slice(0, 160) + ')' : ''));
  };
})();
/* the first line that proves the script ran at all: if this is missing from startup.log, the
   renderer never executed the file, and that is a different fault from a script that ran and
   stopped. Nothing is read, nothing is awaited, nothing can throw here. */
try { console.log('[start] renderer script started'); } catch (e) {}
/* Rook's screens. English chrome; the organ names are the only Arabic.
   Every decision is a pick. Free text survives only where the value cannot be a list:
   a number he reads off a platform, the name or link of a piece, a date, and his own
   words about the brand. */

const S = { version: null, state: null, screen: 'today', lang: 'eg_ar', platform: 'instagram',
            brief: null, briefs: null, pieceCount: 1, check: null, update: null, draftCheck: null,
            newPiece: false,
            piece: { pillar: null, topic: null, shape: 'post',
            colors: [], published: false }, notify: null, gate: null, layerPiece: null, start: null, paste: null, sources: null, aims: null, aimsState: null, aim: '', aimId: '', aimEntry: null };

function el(tag, attrs, kids) {
  const n = document.createElement(tag);
  if (attrs) for (const k in attrs) {
    if (k === 'class') n.className = attrs[k];
    else if (k === 'text') n.textContent = attrs[k];
    else if (k === 'html') n.innerHTML = attrs[k];
    else if (k.slice(0, 2) === 'on') n.addEventListener(k.slice(2), attrs[k]);
    else n.setAttribute(k, attrs[k]);
  }
  (kids || []).forEach(function (c) { if (c) n.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
  return n;
}
function esc(t) { return String(t == null ? '' : t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }
function toast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg; t.classList.add('on');
  setTimeout(function () { t.classList.remove('on'); }, 2800);
}
async function api(cmd, payload) {
  const r = await window.rook.call(cmd, payload || {});
  if (!r || !r.ok) return { ok: false, error: (r && r.error) || 'The core did not answer.' };
  const res = r.result || {};
  if (res.ok === false) {
    const msg = (res.messages && res.messages[0]) || res.message || res.error || 'It was refused.';
    return Object.assign({}, res, { ok: false, error: msg });
  }
  return res;
}
function route(name, body) { return api('api', { route: name, body: body || {} }); }

/* The one way in, from anywhere: the piece screen in its guided order, and the nav cut down to it. */
function startNewPiece() {
  S.newPiece = true;
  S.layerPiece = null;
  go('piece');
}

function organLine(key) {
  const map = (S.state && S.state.organs && S.state.organs.map) || {};
  const o = map[key];
  if (!o) return null;
  return el('div', { class: 'organ' }, [
    el('b', { text: o.name }),
    el('span', { text: '· ' + o.state }),
    o.note ? el('span', { text: '· ' + o.note }) : null
  ]);
}
function chips(options, selected, onpick, multi) {
  const box = el('div', { class: 'chips' });
  options.forEach(function (o) {
    const on = multi ? (selected || []).indexOf(o.id) >= 0 : o.id === selected;
    const b = el('button', { class: 'chip', type: 'button', 'aria-pressed': String(on),
      onclick: function () { onpick(o.id, o); } }, [o.label]);
    if (o.title) b.setAttribute('title', o.title);
    box.appendChild(b);
  });
  return box;
}
function card(title, hint, kids) {
  const c = el('div', { class: 'card' });
  if (title) c.appendChild(el('h2', { text: title }));
  if (hint) c.appendChild(el('p', { class: 'hint', text: hint }));
  (kids || []).forEach(function (k) { if (k) c.appendChild(k); });
  return c;
}
/* A card that has not been answered yet says so. "Nothing yet" and "0 items" are claims about his own
   data, and a card that makes one before the answer arrives is the defect that told him his brand kit
   was not loaded when it was. So null means loading, and only a real answer may say "nothing". */
function loadingLine(what, id) {
  return el('p', { class: 'hint', id: 'loading-' + (id || what), text: 'Reading ' + what + '\u2026' });
}
function field(label, input) { return el('div', { class: 'field' }, [el('label', { text: label }), input]); }
/* a box he has not filled holds nothing: a number input draws a spinner and can be read as a
   zero already in the box, which is the one thing this screen must never imply */
function num(id, placeholder) {
  return el('input', { type: 'text', inputmode: 'numeric', autocomplete: 'off', id: id,
                       placeholder: placeholder || 'not recorded yet' });
}
function txt(id, placeholder) { return el('input', { type: 'text', id: id, placeholder: placeholder || '' }); }
/* the machine's own local date, not a UTC slice of it */
function localToday() {
  const d = new Date();
  const p = function (n) { return (n < 10 ? '0' : '') + n; };
  return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate());
}
function dateIn(id) {
  const n = el('input', { type: 'date', id: id });
  n.value = localToday();
  return n;
}
function val(id) { const n = document.getElementById(id); return n ? n.value : ''; }
/* a line that has nothing to say is null, and null is skipped: one missing piece of the
   state must not blank the whole screen */
function add(parent, node) { if (node) parent.appendChild(node); return parent; }

/* ------------------------------------------------------------------ today */

/* The way in: one step at a time, each marked done by what the record holds, and gone once the
   first piece is logged with a reading. Not a tour, and nothing that stays after the work. */
function firstRunStep(st) {
  const m = st.state || {};          /* the record's own model, under the payload */
  const hasNumbers = (m.strangers !== null && m.strangers !== undefined) &&
                     (m.repeats !== null && m.repeats !== undefined);
  const pieces = m.published_total || 0;
  const readings = m.readings_total || 0;
  if (pieces >= 1 && readings >= 1) return null;
  if (!hasNumbers) return 'numbers';
  const picked = (st.app && st.app.prompt_platform) || '';
  if (!picked) return 'platform';
  const specs = (S.briefs && S.briefs.briefs) || [];
  if (!specs.length) return 'prompt';
  return 'prompt';
}

function firstRunCard(step) {
  const c = el('div', { class: 'card', id: 'firstRun' });
  if (step === 'numbers') {
    c.appendChild(el('h2', { text: 'First: the two numbers' }));
    c.appendChild(el('p', { class: 'hint', text: 'Rook reads the stage from two numbers you already know: how many strangers bought, and how many of them bought again. Nothing on this screen can be decided before they are in.' }));
    c.appendChild(el('button', { class: 'big-btn', type: 'button', onclick: function () { go('readings'); } }, ['Record the two numbers']));
    c.appendChild(el('p', { class: 'note', text: 'Pressing it opens the two boxes. Nothing is filled with a zero: an empty box stays empty.' }));
  } else if (step === 'platform') {
    c.appendChild(el('h2', { text: 'Next: the platform and the language' }));
    c.appendChild(el('p', { class: 'hint', text: 'Pick where this piece goes and what language the copy is in. Rook does not write the copy: it designs the piece here, and checks what you wrote afterwards.' }));
    c.appendChild(el('button', { class: 'big-btn', type: 'button', onclick: function () {
      const box = document.getElementById('promptCard');
      if (box && box.scrollIntoView) box.scrollIntoView({ block: 'start' });
      toast('The platform and the language are picked in the card below.');
    } }, ['Choose the platform and the language']));
    c.appendChild(el('p', { class: 'note', text: 'Pressing it takes you to the two picks. The specification below changes with them.' }));
  } else {
    c.appendChild(el('h2', { text: 'Then: the prompt' }));
    c.appendChild(el('p', { class: 'hint', text: 'Copy the specification, write the piece yourself, then log the piece here so the numbers can be compared against each other later.' }));
    const first = ((S.briefs || {}).briefs || [])[0] || {};
    c.appendChild(el('button', { class: 'big-btn', type: 'button', onclick: function () {
      const text = first.text || ((S.brief || {}).text) || '';
      if (!text) { toast('There is no specification to copy yet.'); return; }
      navigator.clipboard.writeText(text).then(function () { toast('The specification is on the clipboard.'); });
    } }, ['Copy the prompt']));
    c.appendChild(el('p', { class: 'note', text: 'Pressing it copies the whole specification. When you log the piece with its reading, this path disappears.' }));
  }
  return c;
}

function screenToday() {
  const st = S.state || {};
  const t = S.today || {};
  const a = t.assignment || st.assignment || {};
  const s = el('div', { class: 'screen' });
  s.appendChild(el('h1', { text: 'Today' }));
  /* The one way in, first on the screen and named the same everywhere: a new piece is four questions
     and then the layers, and nothing else is on the way. */
  s.appendChild(el('button', { class: 'big-btn', type: 'button', id: 'todayNewPiece',
    onclick: function () { startNewPiece(); } }, ['Make a new piece']));
  s.appendChild(el('p', { class: 'note', id: 'todayNewPieceNote', text:
    'Four questions, then the layers of that piece. The other screens are there when you want them.' }));
  if (a && a.topic_why) s.appendChild(el('p', { class: 'src', id: 'topicFrom', text: a.topic_why }));
  const pieces = (a.numbers && a.numbers.published_total) || 0;
  const step = firstRunStep(st);
  if (step) add(s, firstRunCard(step));
  s.appendChild(el('p', { class: 'sub', text: 'Stage: ' + (a.stage || 'not set') + ' · ' + pieces +
    (pieces === 1 ? ' piece' : ' pieces') + ' in the record' }));
  add(s, organLine('hand'));

  const c = card(null, null, []);
  c.appendChild(el('h2', { text: a.item || a.duty || 'One thing today' }));
  if (a.duty) c.appendChild(el('p', { class: 'hint', text: a.duty }));
  if (a.why) c.appendChild(el('p', { class: 'hint', text: a.why }));
  if (a.numbers_note) c.appendChild(el('p', { class: 'hint', text: a.numbers_note }));
  if (a.trace) {
    const rows = [];
    ['slot', 'stage', 'item'].forEach(function (k) {
      const part = a.trace[k];
      if (!part || !part.items) return;
      part.items.forEach(function (it) {
        rows.push(el('div', { class: 'trow' }, [
          el('div', { class: 'role', text: it.role }),
          el('div', {}, [el('div', { text: it.what + ': ' + it.value }),
                         el('div', { class: 'src', text: it.source })])
        ]));
      });
    });
    if (rows.length) {
      const d = el('details', { class: 'trace' }, [el('summary', { text: 'Why this, and where each line comes from' })]);
      const box = el('div', {});
      rows.forEach(function (r) { box.appendChild(r); });
      d.appendChild(box);
      c.appendChild(d);
    }
  }
  /* one quiet line: the decision from a week ago, and did it work */
  if (t.due) {
    const line = el('div', { class: 'trow', style: 'align-items:center' }, [
      el('div', { class: 'role', text: t.due.day || '' }),
      el('div', {}, [
        el('div', { text: 'A week ago: ' + (t.due.item || '').slice(0, 160) }),
        el('div', { class: 'src', text: 'Did it work?' })
      ])
    ]);
    c.appendChild(line);
    c.appendChild(chips((t.answers || []).map(function (x) { return { id: x.id, label: x.label }; }),
      S.answerPick || '', function (id) {
        S.answerPick = id;
        if (id !== 'cannot_tell') { answerDecision(t.due.did, id, []); return; }
        render();
      }));
    if (S.answerPick === 'cannot_tell') {
      c.appendChild(el('p', { class: 'hint', text: 'Which number would have told you? Pick what was missing; Rook will ask for it next.' }));
      c.appendChild(chips((t.missing_picks || []).map(function (m) { return { id: m, label: m }; }),
        S.missingPick || [], function (m) {
          S.missingPick = (S.missingPick === m) ? '' : m;
          render();
        }));
      c.appendChild(el('button', { class: 'btn ghost', type: 'button', onclick: function () {
        answerDecision(t.due.did, 'cannot_tell', S.missingPick ? [S.missingPick] : []);
      } }, ['That is what was missing']));
    }
  }

  c.appendChild(el('button', { class: 'big-btn', type: 'button',
    onclick: function () { go(a.is_content ? 'piece' : 'readings'); }
  }, [a.is_content ? 'Log the piece you made' : 'Record the two numbers']));
  s.appendChild(c);

  /* the prompt card: platform pick, language pick, the prompt itself */
  const pc = el('div', { class: 'card', id: 'promptCard' });
  pc.appendChild(el('h2', { text: 'The prompt for the piece' }));
  pc.appendChild(el('p', { class: 'hint', text: 'Pick the platform and the language the copy should come out in. Rook does not write the copy: the specification below is what you take with you.' }));
  const plats = (st.platforms || []).map(function (p) { return { id: p.id, label: p.name }; });
  if (plats.length) {
    pc.appendChild(el('h3', { text: 'Platform' }));
    pc.appendChild(chips(plats, S.platform, function (id) {
      S.platform = id;
      route('prompt-choice', { platform: id, lang: S.lang }).then(function () { return loadBriefSet(); }).then(render);
    }));
  }
  pc.appendChild(el('h3', { text: 'How many pieces today' }));
  pc.appendChild(chips([1, 2, 3, 4].map(function (n) { return { id: n, label: n + (n === 1 ? ' piece' : ' pieces') }; }),
    S.pieceCount, function (id) { S.pieceCount = id; loadBriefSet().then(render); }));
  const langs = (S.brief && S.brief.lang_options) || [
    { id: 'eg_ar', label: 'Egyptian Arabic' }, { id: 'msa', label: 'Modern Standard Arabic' },
    { id: 'en_eg', label: 'English for an Egyptian audience' },
    { id: 'en_intl', label: 'English for a foreign audience' },
    { id: 'franco', label: 'Arabic in Latin letters' }
  ];
  pc.appendChild(el('h3', { text: 'Language of the copy' }));
  pc.appendChild(chips(langs, S.lang, function (id) {
    S.lang = id;
    route('prompt-choice', { platform: S.platform, lang: id }).then(function () { return loadBriefSet(); }).then(render);
  }));
  s.appendChild(pc);

  /* one prompt per piece, each with the angle it came from and why */
  const set = S.briefs || {};
  const list = set.briefs || [];
  if (set.short_note) {
    const w = el('div', { class: 'card' });
    w.appendChild(el('p', { class: 'hint bad', text: set.short_note }));
    s.appendChild(w);
  }
  if (!list.length && (set.why || (S.brief && S.brief.why))) {
    const w = el('div', { class: 'card' });
    w.appendChild(el('p', { class: 'hint', text: set.why || S.brief.why }));
    s.appendChild(w);
  }
  /* the briefs are built on the pillar and topic they came from, so when those are the examples the
     card says so once, above them, instead of letting them pass for his */
  if (list.length && S.state && S.state.pillars && S.state.pillars.source !== 'his') {
    s.appendChild(el('p', { class: 'hint', id: 'briefsPillarWhy', text: S.state.pillars.why || '' }));
  }
  list.forEach(function (one, i) {
    const b = one.brief || {};
    const c2 = el('div', { class: 'card' });
    c2.appendChild(el('h2', { text: 'Piece ' + (i + 1) + ' of ' + list.length +
      ' · ' + (one.pillar_title || '') + ' · ' + (one.topic_title || '') }));
    c2.appendChild(el('p', { class: 'src', text: one.reason + ' (from ' + one.source + ')' }));
    if (one.hook) {
      c2.appendChild(el('p', { class: 'src', text: 'This piece opens with a ' + one.hook + ': ' +
        (one.hook_why || '') + ' (from ' + (one.hook_source || 'this tool') + ')' }));
    }
    if (one.cap) {
      c2.appendChild(el('p', { class: 'src', text: 'The cap is ' + one.cap + ' words, the cap for ' +
        (one.cap_what || 'this shape') + '.' }));
    }
    if (b.text) {
      c2.appendChild(el('pre', { class: 'brief', text: b.text }));
      c2.appendChild(el('div', { class: 'row', style: 'margin-top:10px' }, [
        el('button', { class: 'btn ghost', type: 'button', onclick: function () {
          navigator.clipboard.writeText(b.text).then(function () { toast('The prompt is on the clipboard.'); });
        } }, ['Copy the prompt']),
        el('button', { class: 'btn ghost', type: 'button', onclick: function () {
          S.piece.pillar = one.pillar; S.piece.topic = one.topic; S.piece.hook = one.hook || '';
          go('piece');
        } }, ['Log this piece'])
      ]));
    } else if (b.why) {
      c2.appendChild(el('p', { class: 'hint bad', text: b.why }));
    }
    s.appendChild(c2);
  });
  return s;
}

async function answerDecision(did, answer, missing) {
  const r = await api('decision-answer', { did: did, answer: answer, missing: missing || [] });
  if (!r.ok) { toast(r.error || 'Not recorded.'); return; }
  S.answerPick = ''; S.missingPick = '';
  S.today = await api('today');
  S.state = await api('state');
  /* the answer changes the record the brief is built from, so the set is read again before Today is
     drawn: the same staleness the numbers had */
  await loadBriefSet();
  toast('Recorded. That is how the tool learns whether it was right.');
  render();
}

/* ------------------------------------------------------------------ readings */

/* the reader: what it read, when, and the gaps it will not guess past. The contract is on the card,
   and so is what it does not do, because a reader that quietly estimates is worse than no reader. */
function readerCard() {
  const r = S.reader;
  const c = card('The reader', 'It reads your own account in a window inside Rook that you sign in to. Read only, one read per platform per hour, and it stops dead on any challenge.');
  if (!r) {
    c.appendChild(el('p', { class: 'hint', text: 'Reading the ledger…' }));
    return c;
  }
  c.appendChild(el('p', { class: 'hint', id: 'readerState', text: (r.reads || 0) + ' reads recorded · ' +
    (r.gaps || 0) + ' gaps' }));
  /* the monitor is on all day and goes in at times that vary; he asked not to know when, so the card
     says it read and when it last read, and never when it will next go in */
  c.appendChild(el('p', { class: 'hint', id: 'readerMonitor',
    text: 'The monitor is on while Rook is in the tray. It reads only inside the reader window, and ' +
      'only while that window is open and you are signed in there: a slot that comes while it is ' +
      'closed is recorded as a slot with no window, not read. It goes in at times that change each ' +
      'time, never more than once an hour, and it does not say when. A read that fails waits for the ' +
      'next one instead of trying again.' }));
  (r.platforms || []).forEach(function (p) {
    c.appendChild(el('div', { class: 'trow', id: 'reader-' + p.platform }, [
      el('div', { class: 'role' + (p.state === 'stale' ? ' bad' : ''), text: p.state }),
      el('div', {}, [
        el('div', { text: p.platform + ' · last read ' + p.last_read +
          (p.minutes_ago !== null && p.minutes_ago !== undefined ? ' (' + p.minutes_ago + ' minutes ago)' : '') }),
        el('div', { class: 'src', text: (p.view || '') + ' · ' + (p.url || '') })
      ])
    ]));
  });
  /* the first thing he meets, before he has signed in to anything: it says what to do next rather
     than showing a dead card */
  const platSel = el('select', { id: 'readerPlat' });
  /* the list is the reader's own: the platforms it has been taught screens for. A list typed here
     could offer a platform the reader cannot read, which is a promise the tool cannot keep. */
  const plats = (r.pickable || []);
  plats.forEach(function (p) {
    const o = el('option', { value: p, text: p });
    if ((S.readerPlatform || '') === p) o.selected = true;
    platSel.appendChild(o);
  });
  platSel.onchange = function () { S.readerPlatform = platSel.value; };
  S.readerPlatform = platSel.value;
  if (plats.length) {
    c.appendChild(field('Which account this page is', platSel));
    c.appendChild(el('p', { class: 'hint', text: 'It takes the platform from the page itself and says which one it chose. If the page is not the one you picked, it reads nothing and files nothing.' }));
  } else {
    /* no platform is taught to the reader, so there is nothing to pick: the card says that instead of
       drawing an empty list */
    c.appendChild(el('p', { class: 'hint', id: 'readerNoPlatforms', text: 'No platform is set up for the reader yet, so there is no account to pick. Open the window and sign in to one; it is added to the list the moment it is read.' }));
  }
  if (S.readerSays) c.appendChild(el('p', { class: 'hint', id: 'readerSays', text: S.readerSays }));
  const ctl = el('div', { class: 'row', id: 'readerControls' }, [
    el('button', { class: 'btn', type: 'button', id: 'readerOpen', onclick: function () { return openReader(); } },
      ['Open the window and sign in']),
    el('button', { class: 'btn ghost', type: 'button', id: 'readerSignIn', onclick: function () { return signInStored(); } },
      ['Sign in with the stored password']),
    el('button', { class: 'btn ghost', type: 'button', id: 'readerRead', onclick: function () { return readNow(); } },
      ['Read this page'])
  ]);
  c.appendChild(ctl);
  if (!(r.platforms || []).length) {
    c.appendChild(el('p', { class: 'hint', id: 'readerEmpty',
      text: 'Nothing has been read yet, because nothing has been signed in yet. Open the window, sign in to the platform yourself or with a password you stored for it, go to its analytics, then press Read this page.' }));
  }
  if ((r.gap_lines || []).length) {
    const g = el('div', { id: 'readerGaps' });
    g.appendChild(el('h3', { text: 'The gaps: ' + (r.gaps || 0) }));
    r.gap_lines.forEach(function (t) { g.appendChild(el('p', { class: 'src', text: '· ' + t })); });
    c.appendChild(g);
  }
  const d = el('details', {}, [el('summary', { text: 'The contract it obeys, line by line' })]);
  (r.contract || []).forEach(function (line) {
    d.appendChild(el('div', { class: 'src', text: line.n + '. [' + line.part + '] ' + line.line }));
  });
  c.appendChild(d);
  (r.does_not || []).forEach(function (t) { c.appendChild(el('p', { class: 'hint', text: '· ' + t })); });
  return c;
}

async function openReader() {
  let r = null;
  try {
    r = await window.rook.reader.open({});
  } catch (e) {
    S.readerSays = 'The reader window could not open: ' + ((e && e.message) || e);
    toast(S.readerSays);
    render();
    return;
  }
  if (!r || !r.ok) {
    S.readerSays = (r && (r.why || r.refused)) || 'The reader window could not open.';
    toast(S.readerSays);
    render();
    return;
  }
  /* the window carries its own page, so what it is and what to do next is written there as well as
     here: a window that says nothing is the state he reported */
  S.readerSays = 'The reader window is open. It says what it is on its own page: open a platform ' +
    'there, sign in yourself, go to its analytics, then come back and press Read this page.';
  toast('Sign in in that window, then come back and press Read this page.');
  render();
}

async function readNow() {
  const plat = S.readerPlatform || '';
  let r = null;
  try {
    r = await window.rook.reader.read({ platform: plat });
  } catch (e) {
    S.readerSays = 'The page could not be read: ' + ((e && e.message) || e);
    toast(S.readerSays);
    render();
    return;
  }
  if (!r || !r.ok) {
    S.readerSays = (r && r.why) || 'That page could not be read.';
    toast(S.readerSays);
    S.reader = await route('reader', { action: 'status' });
    render();
    return;
  }
  S.readerSays = r.says || ('It read this as ' + r.platform + ', ' + r.view + '.');
  S.reader = await route('reader', { action: 'status' });
  render();
  toast('Read ' + (r.numbers || []).length + ' numbers from ' + r.platform + '.');
}

async function signInStored() {
  const plat = S.readerPlatform || '';
  let r = null;
  try {
    r = await window.rook.reader.signin({ platform: plat });
  } catch (e) {
    S.readerSays = 'The sign-in could not run: ' + ((e && e.message) || e);
    toast(S.readerSays);
    render();
    return;
  }
  if (!r || !r.ok) {
    S.readerSays = (r && r.why) || 'The sign-in did not go through.';
    toast(S.readerSays);
    S.reader = await route('reader', { action: 'status' });
    render();
    return;
  }
  S.readerSays = r.says || ('Signed in on ' + r.platform + '.');
  toast(S.readerSays);
  render();
}

async function loadReader() {
  S.reader = await route('reader', { action: 'status' });
  render();
}

/* --------------------------------------------------------------- the passwords Rook holds
   A list by platform and account name, and never a value: no field here holds a password, nothing
   is revealed, and there is no button that could show one. What he types goes straight to the
   Windows vault through the window's own channel and is cleared from the box. */
async function loadVault() {
  let status = null;
  let list = null;
  try {
    status = await window.rook.vault.status();
    list = await window.rook.vault.list();
  } catch (e) {
    status = { ok: false, why: 'the vault could not be reached' };
    list = { ok: false, items: [] };
  }
  S.vault = { status: status, items: (list && list.items) || [], why: (list && list.why) || '' };
  render();
}

async function storePassword() {
  const plat = (document.getElementById('vaultPlat') || {}).value || '';
  const user = ((document.getElementById('vaultUser') || {}).value || '').trim();
  const pass = ((document.getElementById('vaultPass') || {}).value || '');
  const box = document.getElementById('vaultPass');
  if (!plat) { toast('Pick the platform this password is for.'); return; }
  if (!pass) { toast('There is no password in the box.'); return; }
  let r = null;
  try {
    r = await window.rook.vault.put({ platform: plat, username: user, password: pass });
  } catch (e) {
    r = { ok: false, why: 'the vault could not be reached' };
  }
  /* the box is cleared whether it worked or not, and nothing keeps a copy */
  if (box) box.value = '';
  if (!r || !r.ok) { toast((r && r.why) || 'The password was not stored.'); return; }
  toast('Stored in the Windows vault for ' + plat + '.');
  await loadVault();
}

async function forgetPassword(platform) {
  let r = null;
  try {
    r = await window.rook.vault.remove(platform);
  } catch (e) {
    r = { ok: false, why: 'the vault could not be reached' };
  }
  if (!r || !r.ok) { toast((r && r.why) || 'It was not forgotten.'); return; }
  toast('Forgotten: ' + platform + '.');
  await loadVault();
}

function vaultCard() {
  const v = S.vault || { status: null, items: [], why: '' };
  const c = card('The passwords Rook holds',
    'Kept in the Windows vault (Credential Manager), encrypted against your Windows account. Not in a file, not in a log, not in a record.');
  if (!v.status) {
    c.appendChild(el('p', { class: 'hint', id: 'vaultState', text: 'Reading the vault…' }));
    return c;
  }
  if (!v.status.ok) {
    c.appendChild(el('p', { class: 'hint bad', id: 'vaultState',
      text: 'The Windows vault is not reachable on this machine: ' + (v.status.why || 'no reason given') +
        '. Sign in yourself in the reader window instead; nothing is stored.' }));
    return c;
  }
  c.appendChild(el('p', { class: 'hint', id: 'vaultState',
    text: 'Vault: ' + (v.status.api || 'Windows Credential Manager') + ' · ' + v.items.length +
      (v.items.length === 1 ? ' password held' : ' passwords held') }));
  v.items.forEach(function (it) {
    c.appendChild(el('div', { class: 'trow', id: 'vault-' + it.platform }, [
      el('div', { class: 'role', text: it.platform }),
      el('div', {}, [
        el('div', { text: 'account: ' + (it.username || 'no account name recorded') }),
        el('div', { class: 'src', text: 'stored in the Windows vault · the value is not shown here and cannot be' })
      ]),
      el('button', { class: 'btn ghost', type: 'button', id: 'forget-' + it.platform,
        onclick: function () { return forgetPassword(it.platform); } }, ['Forget'])
    ]));
  });
  const sel = el('select', { id: 'vaultPlat' });
  (S.reader && S.reader.pickable ? S.reader.pickable : []).forEach(function (p) {
    sel.appendChild(el('option', { value: p, text: p }));
  });
  c.appendChild(field('Which platform this password is for', sel));
  c.appendChild(field('The account name on that platform', el('input',
    { type: 'text', id: 'vaultUser', autocomplete: 'off', placeholder: 'the name you sign in with' })));
  c.appendChild(field('The password', el('input',
    { type: 'password', id: 'vaultPass', autocomplete: 'new-password', placeholder: 'typed once, stored in the vault' })));
  c.appendChild(el('button', { class: 'big-btn', type: 'button', id: 'vaultStore', onclick: storePassword },
    ['Store it in the Windows vault']));
  c.appendChild(el('p', { class: 'hint', text: 'Rook uses it only to sign in to that platform, and forgets it when you press Forget. The list above never shows a value, and there is no button anywhere that reveals one.' }));
  c.appendChild(el('p', { class: 'hint', text: 'The honest limit: anything running as your Windows account can ask the vault for these passwords. The protection is your Windows account, not Rook.' }));
  return c;
}

function screenReadings() {
  const s = el('div', { class: 'screen' });
  s.appendChild(el('h1', { text: 'The two numbers' }));
  s.appendChild(el('p', { class: 'sub', text: 'The stage is read from these, not from a feeling. Book Ch 47 §2.' }));
  add(s, organLine('eye'));
  const missing = (S.today && S.today.missing_counts) || [];
  if (missing.length) {
    s.appendChild(el('p', { class: 'hint', text: 'You could not tell whether it worked because ' +
      missing.slice(0, 3).map(function (m) { return m.what; }).join(', ') + ' was missing. That is what Rook asks for now.' }));
  }
  const c = card('From your own records', 'Type the two numbers you already know from your own sales: how many strangers bought, and how many of them bought again without being chased. You can leave the objection empty.');
  c.appendChild(field('Strangers who bought', num('rStrangers')));
  c.appendChild(field('Repeat buyers, bought again without being chased', num('rRepeats')));
  c.appendChild(field('The day you counted them', dateIn('rDate')));
  c.appendChild(el('p', { class: 'note', text: 'Source: from your own record. No page is asked for, because the number is not off a platform.' }));
  c.appendChild(field('One objection you heard (optional)', txt('rObjection', 'in his words')));
  c.appendChild(el('button', { class: 'big-btn', type: 'button', onclick: async function () {
    const r = await api('reading', { strangers: val('rStrangers'), repeats: val('rRepeats'),
      objection: val('rObjection'), date: val('rDate') });
    if (!r.ok) { toast(r.error || 'Not recorded.'); return; }
    S.state = await api('state');
    S.today = await api('today');
    /* the brief set is read again here: the numbers are what the brief is built on, so a set drawn
       before they were saved is a set about the record as it was. Today used to show the old prompts
       until a chip was pressed, and the first thing he saw after saving was the prompt from before. */
    await loadBriefSet();
    toast('Recorded.');
    go('today');
  } }, ['Save the numbers']));
  s.appendChild(c);
  s.appendChild(readerCard());
  s.appendChild(vaultCard());
  return s;
}

/* ------------------------------------------------------------------ piece */

/* A prompt is English with his own Arabic quoted inside it (the kit's banned words, the tagline).
   Left in one left-to-right run, the Arabic breaks into fragments that cannot be read. The Arabic
   part of a line is moved onto its own line, right to left, as one paragraph - not word by word,
   which is what a run-by-run split did when the words were separated by a plain comma. The text is
   not touched and the copy button still copies the prompt exactly as it is. */
const ARABIC = /[\u0621-\u064a]/;
function promptInto(pre, text) {
  String(text || '').split('\n').forEach(function (line, i) {
    if (i) pre.appendChild(document.createTextNode('\n'));
    if (!ARABIC.test(line)) { pre.appendChild(document.createTextNode(line)); return; }
    const at = line.search(ARABIC);
    const head = line.slice(0, at);
    const tail = line.slice(at);
    if (head.trim()) {
      pre.appendChild(document.createTextNode(head.replace(/\s+$/, '') + '\n'));
    }
    const span = document.createElement('span');
    span.setAttribute('dir', 'rtl');
    span.setAttribute('lang', 'ar');
    span.style.cssText = 'display:block;direction:rtl;text-align:right;unicode-bidi:isolate;' +
      'white-space:pre-wrap';
    span.textContent = tail;
    pre.appendChild(span);
    pre.appendChild(document.createTextNode('\n'));
  });
}

/* An owner row carries the chapter it came from, so a chip says where it was read and not only what
   it is called. A row with no chapter says nothing extra rather than a guess. */
function withChapter(title, chapter) {
  const c = String(chapter || '').trim();
  return c ? (String(title || '') + ' \u00b7 ' + c) : String(title || '');
}

/* The piece is the screen. The log of published pieces, and the line under it that says "half built",
   are not: a card that calls itself half finished in his face is worse than no card. They are taken
   off this screen until the log is finished. */
function dropUnfinishedLog(s) {
  const kill = [];
  Array.prototype.forEach.call(s.querySelectorAll('h1, p.sub, .organ, .organs, .organLine'), function (n) {
    const t = String(n.textContent || '').trim();
    if (t === 'Log a piece' || /^One line per published piece/.test(t) || /half built/i.test(t)) kill.push(n);
  });
  kill.forEach(function (n) { if (n.parentNode) n.parentNode.removeChild(n); });
}

function screenPiece() {
  const s = screenPieceRaw();
  dropUnfinishedLog(s);
  return s;
}

function screenPieceRaw() {
  const st = S.state || {};
  const pillars = ((st.pillars || {}).pillars) || [];
  const s = el('div', { class: 'screen' });
  s.appendChild(el('h1', { text: 'Log a piece' }));
  s.appendChild(el('p', { class: 'sub', text: 'One line per published piece. The gate reads it here, and the judgment counts it.' }));
  add(s, organLine('hand'));

  /* what these pillars are: his, from his kit, or the four examples that came with Rook. The card said
     "your own" over a list he never wrote, which is a claim about his own data and not true. */
  const pilSrc = (st.pillars || {}).source || '';
  const pilWhy = (st.pillars || {}).why || '';
  /* Every pillar on the list is a choice, including the four examples that ship with Rook. They used
     to be named and refused: the card said what they were and then offered nothing to pick, so a
     person with no kit of his own could not log a piece at all, and the gate, the record, the
     judgment and the review stayed empty for ever. The line above the chips says which list this is,
     so an example is never taken for his. */
  const ownerPillars = pillars;
  const noOwner = pilSrc === 'examples'
    ? 'No owner pillars or topics are loaded. The four shipped rows are examples from the book: pick '
      + 'one to log this piece against, and load your source chapters to replace them with your own.'
    : 'No owner pillars or topics are loaded. Bring the source chapters before deriving options.';
  const c = card('What you published', ownerPillars.length
    ? (pilSrc === 'his' ? 'Your pillars, from the kit you loaded. Pick one below.'
                        : 'The examples Rook ships with, not yours. Pick one to log this piece against.')
    : noOwner);
  /* with his own pillars the line is the state's own explanation; with none it is the sentence that
     says what the four shipped rows are and what is missing before one can be picked */
  c.appendChild(el('p', { class: 'src', id: 'piecePillarsWhy', text: ownerPillars.length ? (pilWhy || '') : noOwner }));
  const priorPillar = String(S.piece.pillar || '');
  const pil = ownerPillars.some(function (p) { return p.id === priorPillar; })
    ? priorPillar : (ownerPillars[0] && ownerPillars[0].id) || '';
  S.piece.pillar = pil;
  if (ownerPillars.length) {
    c.appendChild(el('h3', { text: 'Pillar' }));
    c.appendChild(chips(ownerPillars.map(function (p) { return { id: p.id, label: withChapter(p.title, p.chapter) }; }), pil, function (id) {
      S.piece.pillar = id; S.piece.topic = null; render();
    }));
  }
  const thePillar = ownerPillars.filter(function (p) { return p.id === pil; })[0];
  const topics = (thePillar && thePillar.topics) || [];
  const priorTopic = String(S.piece.topic || '');
  const top = topics.some(function (t) { return t.id === priorTopic; })
    ? priorTopic : (topics[0] && topics[0].id) || '';
  S.piece.topic = top;
  if (topics.length) {
    c.appendChild(el('h3', { text: 'Topic' }));
    c.appendChild(chips(topics.map(function (t) { return { id: t.id, label: withChapter(t.title, thePillar && thePillar.chapter) }; }), top, function (id) {
      S.piece.topic = id; render();
    }));
  }
  c.appendChild(el('h3', { text: 'Shape' }));
  c.appendChild(chips((st.shapes || ['post']).map(function (x) { return { id: x, label: x }; }), S.piece.shape, function (id) {
    S.piece.shape = id; render();
  }));
  c.appendChild(el('h3', { text: 'Did it go out?' }));
  c.appendChild(chips([{ id: 'yes', label: 'Published' }, { id: 'no', label: 'Not yet' }],
    S.piece.published ? 'yes' : 'no', function (id) { S.piece.published = (id === 'yes'); render(); }));

  /* the layers of this piece: one prompt per layer, from the type's table, and the assembly last.
     The prompts are the tool's output; he takes them wherever he likes and brings the pieces back. */
  const lc = el('div', { class: 'card', id: 'layerCard' });
  lc.appendChild(el('h2', { text: 'The layers of this piece' }));
  lc.appendChild(el('p', { class: 'hint', text: 'One prompt per layer, from the table for this type. Take each one where you like, bring back what it produced, and the check reads what you bring. Rook writes the prompt, never the layer.' }));
  /* no table, no types: the list is the table's, and inventing one here would put a type on the card
     that the table may not have, with a layer count of zero */
  const rawTypes = (S.layers && S.layers.types) || [];
  const types = rawTypes.map(function (t) { return typeof t === 'string' ? { name: t } : t; });
  /* two picks, because 87 types in one list is a reading exercise: the platform first, then the
     type within it, and the layer count is on every line so he knows what he is taking on */
  const platforms = [];
  types.forEach(function (t) {
    const key = t.platform || 'any platform';
    if (platforms.indexOf(key) < 0) platforms.push(key);
  });
  /* the group is a way to find a type, not a claim about it: 'any platform' holds the types that
     run on several platforms and the one that is not a platform entry, and a group made from the
     first word of the name says so on its own line */
  const groupNote = function (key) {
    const inIt = types.filter(function (t) { return (t.platform || 'any platform') === key; });
    const named = inIt.filter(function (t) { return t.platform_from === 'name'; }).length;
    const several = inIt.filter(function (t) { return (t.applies_to || []).length > 1; }).length;
    const parts = [];
    if (named) parts.push(named + (named === 1 ? ' of them is' : ' of them are') +
      ' grouped by the first word of the name, not by a platform the table states');
    if (several) parts.push(several + (several === 1 ? ' runs' : ' run') + ' on several platforms and ' +
      (several === 1 ? 'says' : 'say') + ' which');
    return parts.join('; ');
  };
  const current = types.filter(function (t) { return t.name === (S.layerType || 'design post'); })[0] || types[0];
  const plat = (current && (current.platform || 'any platform').split('(')[0].trim()) || platforms[0];
  if (!types.length) {
    lc.appendChild(el('p', { class: 'hint', id: 'layerNoTable', text:
      'No type table is loaded yet, so there are no types and no prompts to show. The table is the list ' +
      'of post types with the layers each one runs through.' }));
  }
  const psel = el('select', { id: 'layerPlatform' });
  platforms.forEach(function (k) {
    const o = el('option', { value: k, text: k + ' · ' + types.filter(function (t) {
      return (t.platform || 'any platform').split('(')[0].trim() === k; }).length + ' types' });
    if (k === plat) o.selected = true;
    psel.appendChild(o);
  });
  psel.onchange = function () {
    const first = types.filter(function (t) { return (t.platform || 'any platform').split('(')[0].trim() === psel.value; })[0];
    S.layerType = first ? first.name : S.layerType;
    loadLayers().then(function () { render(); });
  };
  if (types.length) lc.appendChild(field('The platform', psel));
  const sel = el('select', { id: 'layerType' });
  types.filter(function (t) { return (t.platform || 'any platform') === plat; })
    .forEach(function (t) {
      const o = el('option', { value: t.name, text: t.name + ' · ' + (t.layers || 0) + ' layers' +
        (t.unavailable ? ' · unavailable' : '') + (t.waits_on_him ? ' · waits on you' : '') +
        ((t.applies_to || []).length > 1 ? ' · runs on ' + t.applies_to.join(', ') : '') });
      if ((S.layerType || 'design post') === t.name) o.selected = true;
      sel.appendChild(o);
    });
  sel.onchange = async function () {
    S.layerType = sel.value;
    /* a piece belongs to one type: keeping it open under another type would write that type's
       prompts about this one's subject */
    if (S.layerPiece && S.layerPiece.piece_type !== S.layerType) S.layerPiece = null;
    await loadLayers(); render();
  };
  if (types.length) lc.appendChild(field('The type', sel));
  const note = types.length ? groupNote(plat) : '';
  if (note) lc.appendChild(el('p', { class: 'hint', id: 'layerGroupNote', text: 'In this group: ' + note + '.' }));

  /* The piece these prompts are written for. A prompt belongs to one piece: with one open, every
     card carries its subject and the answers the layers above settled; with none, every card carries
     the layer's rule and says so on its own line. Nothing here spends anything. */
  const pillarState = (S.state || {}).pillars || {};
  const piecePillars = (pillarState.pillars || []);
  let pickPillar = (S.layerPiece && S.layerPiece.pillar) || (piecePillars[0] && piecePillars[0].id) || '';
  const topicsOf = function (pid) {
    const p = piecePillars.filter(function (x) { return x.id === pid; })[0];
    return ((p && p.topics) || []);
  };
  let pickTopic = (S.layerPiece && S.layerPiece.topic) || ((topicsOf(pickPillar)[0] || {}).id) || '';
  const pieceRow = el('div', { id: 'layerPiece' });
  pieceRow.appendChild(el('h3', { text: 'The piece these prompts are written for' }));
  if (S.layerPiece) {
    const answers = Object.keys(S.layerPiece.answers || {}).length;
    pieceRow.appendChild(el('p', { class: 'hint', id: 'layerPieceOpen', text:
      'Open: ' + (S.layerPiece.piece_type || '') + ' · ' + (psel.value || 'no platform') +
      (S.layerPiece.topic_name ? ' · ' + S.layerPiece.topic_name : '') + '. Answers recorded: ' +
      answers + ' of ' + ((S.layers && S.layers.layers) || 0) + ' layers.' }));
    pieceRow.appendChild(el('p', { class: 'hint', id: 'layerPieceHow', text:
      'Answer a layer in its card and save it: the layers that read it carry it in their prompt from ' +
      'then on. A layer with no answer is named as a gap, not left out.' }));
  } else {
    pieceRow.appendChild(el('p', { class: 'hint', id: 'layerPieceClosed', text: piecePillars.length
      ? ('No piece is open, so these cards carry the layer\u2019s rule and nothing about a piece. The '
         + 'pickers above do not open one: press Open this piece, and from then on every card is '
         + 'written for that piece.')
      : 'No piece is open. The source line below explains what is needed before one can be opened.' }));
    if (piecePillars.length) {
    pieceRow.appendChild(el('p', { class: 'src', id: 'layerPillarWhy', text:
      pillarState.source === 'examples'
        ? 'These are the examples Rook ships with, not your pillars: a piece opened against one is '
          + 'recorded against an example, and the record says so. Load your source chapters to '
          + 'replace them.'
        : (pillarState.why || 'No owner pillar is loaded. Bring the source chapters before deriving one.') }));
    const pilSel = el('select', { id: 'layerPillar' }, piecePillars.map(function (p) {
      return el('option', { value: p.id, text: withChapter(p.title, p.chapter), selected: p.id === pickPillar });
    }));
    pilSel.onchange = function () { pickPillar = pilSel.value; render(); };
    pieceRow.appendChild(field('The pillar', pilSel));
    const topSel = el('select', { id: 'layerTopic' }, topicsOf(pickPillar).map(function (t) {
      return el('option', { value: t.id, text: withChapter(t.title, (piecePillars.filter(function (x) { return x.id === pickPillar; })[0] || {}).chapter), selected: t.id === pickTopic });
    }));
    topSel.onchange = function () { pickTopic = topSel.value; };
    pieceRow.appendChild(field('The topic', topSel));
    pieceRow.appendChild(el('p', { class: 'hint', id: 'layerPiecePlatform', text:
      'The platform is the one picked for this piece above: ' + (psel.value || 'none') + '.' }));
    /* the button is only there when there is a type to open the piece against: a control that cannot
       work is worse than a card that says why it is not ready */
    if (types.length) pieceRow.appendChild(el('button', { class: 'btn', type: 'button', id: 'layerOpenPiece',
      onclick: async function () {
        /* a piece is opened against a type, because its prompts come from that type's table. The type
           is what the pick is showing; when no table has been read yet there is no type to open one
           against, and a piece recorded with none would carry prompts from a table its record does not
           name - so it says that instead of opening one */
        const typeNow = S.layerType || (sel && sel.value) || (types[0] && types[0].name) || '';
        if (!typeNow) {
          toast('No type table is read yet, so a piece cannot be opened: its prompts come from a type.');
          return;
        }
        const r = await route('piece-state', { action: 'open', piece_type: typeNow,
                                               platform: psel.value || S.platform, pillar: pickPillar,
                                               topic: topSel.value });
        if (r && r.piece) {
          S.layerPiece = r.piece;
          await loadLayers();
          render();
          toast('The piece is open. The prompts are written for it now.');
        } else {
          toast((r && r.why) || 'The piece could not be opened.');
        }
      } }, ['Open this piece']));
    }
  }
  lc.appendChild(pieceRow);
  const body = el('div', { id: 'layerList' });
  if (!S.layers) {
    body.appendChild(el('p', { class: 'hint', id: 'layerReading', text: 'Reading the table…' }));
  } else if (S.layers.ok === false) {
    /* a refused table produces no prompts, and says what is wrong with it rather than hiding it */
    body.appendChild(el('p', { class: 'hint bad', id: 'layerRefused', text: S.layers.why || 'This table is refused.' }));
    (S.layers.problems || []).forEach(function (t) {
      body.appendChild(el('div', { class: 'trow' }, [
        el('div', { class: 'role bad', text: 'refused' }), el('div', { text: t })]));
    });
    (S.layers.unresolved || []).forEach(function (u) {
      body.appendChild(el('div', { class: 'trow' }, [
        el('div', { class: 'role bad', text: 'refused' }),
        el('div', {}, [el('div', { text: u.layer + ' reads «' + u.reference + '»' }),
                       el('div', { class: 'src', text: u.fix })])]));
    });
  } else {
    body.appendChild(el('p', { class: 'hint', id: 'layerCount', text: S.layers.layers + ' layers, in the order the table gives, then the assembly.' }));
    const me = types.filter(function (t) { return t.name === (S.layers.piece_type || S.layerType); })[0] || {};
    /* what it means for him, not how the table is built: "the table states no platform" is our
       reasoning and it was on his screen */
    let where;
    if (me.platform_from === 'table') {
      /* the table's own value can carry a note to whoever reads the table - "any (the app's piece
         type, not a platform entry)" - and that note is not for his screen. Nor is a row of the
         table a place he posts: the reel table says "any short vertical video row", so a value is
         read as a platform only when it is the name of one, and otherwise the plain sentence. */
      const stated = String(me.platform_stated || '').replace(/\([^)]*\)/g, '').trim();
      const named = (me.applies_to || []).filter(function (n) {
        return String(n).toLowerCase() === stated.toLowerCase();
      })[0] || '';
      where = named
        ? 'This kind of post goes on ' + named + '.'
        : 'This kind of post can go on any platform.';
    } else if (me.platform_from === 'name') {
      where = 'This kind of post can go on any platform. It is listed under ' + me.platform +
        ' because its name starts with that word, so that you can find it.';
    } else {
      where = 'This kind of post can go on any platform.';
    }
    body.appendChild(el('p', { class: 'hint', id: 'layerPlatformNote', text: where }));
    /* the layers that are not something the tool passes or fails, said before the cards */
    const st = S.layers.states || [];
    if (st.length) {
      const box2 = el('div', { id: 'layerStates' });
      if (S.layers.unavailable) {
        box2.appendChild(el('p', { class: 'hint bad', id: 'layerUnavailable', text:
          'This format is unavailable: ' + S.layers.unavailable.name + ' (' + S.layers.unavailable.id + '). ' +
          S.layers.unavailable.why }));
      }
      st.forEach(function (x) {
        box2.appendChild(el('div', { class: 'trow' }, [
          el('div', { class: 'role' + (x.blocks ? ' bad' : ''), text: x.state }),
          el('div', {}, [el('div', { text: x.id + ' ' + x.name }), el('div', { class: 'src', text: x.why })])
        ]));
      });
      body.appendChild(box2);
    }
    /* The chain, above the layers: a piece is made in steps, every step writes a piece of the
       content, and the next step reads it. The steps run inside the model, so he never sees them -
       what comes back for each one is content, and the last step is the piece. The type's own table
       below is untouched. */
    const ch = S.layers.chain || null;
    if (ch && ch.ok && ch.steps && ch.steps.length) {
      /* One button. He said Rook did not write the piece and he cannot use it: so the screen he lands
         on is the piece. The steps are still here, under a line that opens them, closed by default. */
      const w = ch.words || {};
      const one = el('div', { class: 'card', id: 'pieceCard' });
      one.appendChild(el('h2', { id: 'pieceTitle', text: (w.subject_label || 'What is it about?') }));
      const psub = el('input', { type: 'text', id: 'pieceSubject',
                                 placeholder: (w.subject_placeholder || '') });
      /* a suggestion is already in the box: his own pillar and topic, in Arabic, which he can
         accept or overwrite. An empty box is a question he has to answer before anything runs. */
      const sug = String((S.layerPiece && (S.layerPiece.subject
        || [S.layerPiece.pillar_name, S.layerPiece.topic_name].filter(Boolean).join(' — '))) || '');
      psub.value = sug;
      one.appendChild(field('', psub));
      /* the one thing only he has: what actually happened. It is not optional-silent: an empty fact
         asks him one question, in the field, and nothing runs. */
      const pfact = el('input', { type: 'text', id: 'pieceFact',
                                  placeholder: (w.fact_label || 'What actually happened?') });
      pfact.value = String((S.layerPiece && S.layerPiece.fact) || '');
      const factAsk = el('p', { class: 'hint bad', id: 'pieceFactAsk', text: '' });
      one.appendChild(field('', pfact));
      one.appendChild(factAsk);
      /* the evidence: what the library says about this job, with the id of every source. It is the
         same brief the drafting prompt carries, so what he reads here is what the writer was given. */
      const pieceEvidence = el('div', { id: 'pieceEvidence' });
      const pieceReview = el('p', { class: 'hint', id: 'pieceReview', text: '' });
      const pieceOut = el('div', { id: 'pieceOut' });
      const pieceProgress = el('p', { class: 'src', id: 'pieceProgress', text: '' });
      const writeBtn = el('button', { class: 'btn', type: 'button', id: 'pieceWrite',
        text: (w.run || 'Write the piece') });
      /* one way to stop it: a request that hangs is not a dead button he has to sit in front of */
      const stopBtn = el('button', { class: 'btn ghost', type: 'button', id: 'pieceStop',
        text: 'Stop' });
      stopBtn.style.display = 'none';
      stopBtn.onclick = async function () {
        await window.rook.chain.cancel();
        pieceProgress.textContent = 'Stopping…';
      };
      one.appendChild(el('div', { class: 'row' }, [writeBtn, stopBtn]));
      one.appendChild(pieceProgress);
      one.appendChild(pieceEvidence);
      one.appendChild(pieceReview);
      one.appendChild(pieceOut);

      async function loadEvidence() {
        if (!S.layerPiece) return;
        const r = await route('job', { action: 'state', pid: S.layerPiece.pid });
        const ev = (r && r.evidence) || {};
        pieceEvidence.innerHTML = '';
        if (r && r.ok === false) {
          /* this type is not in Phase 1 yet: said, rather than shown as an empty library */
          pieceEvidence.appendChild(el('p', { class: 'hint bad', id: 'pieceEvidenceLine',
            text: (r.why || '') }));
          return;
        }
        const ids = ev.source_ids || [];
        const cards = ev.cards || [];
        const line = el('p', { class: 'src', id: 'pieceEvidenceLine', text: ids.length
          ? ((w.evidence_label || 'Evidence') + ': ' + ids.length + ' · ' + ids.join(' · '))
          : (w.evidence_none || '') });
        pieceEvidence.appendChild(line);
        cards.forEach(function (c) {
          pieceEvidence.appendChild(el('p', { class: 'hint', text:
            '[' + c.source_id + '] ' + (c.title || '') + (c.read_on ? (' · ' + c.read_on) : '') }));
        });
      }

      async function reviewPiece() {
        if (!S.layerPiece) return;
        const text = String((((S.layerPiece.answers || {})[ch.last] || {}).text) || '');
        const r = await route('job', { action: 'review', pid: S.layerPiece.pid, text: text });
        pieceReview.textContent = (r && r.line) || '';
        pieceReview.className = 'hint' + ((r && r.format && r.format.ok) ? '' : ' bad');
        return r;
      }

      /* the words on the screen are plain lines: a marker from a prompt format is stripped here, and a
         piece that still carries one is refused rather than shown with a pipe in the middle of it */
      function plainPiece(t) {
        return String(t || '').split('\n').map(function (line) {
          return line.replace(/```|\*\*|<<|>>|\{\{|\}\}/g, '').replace(/\|/g, ' ')
            .replace(/\t/g, ' ').replace(/ {2,}/g, ' ').trim();
        }).join('\n').trim();
      }
      function showPiece(text) {
        pieceOut.innerHTML = '';
        const marks = String(text || '').match(/\||```|\*\*|<<|>>/);
        if (text && marks) {
          pieceOut.appendChild(el('p', { class: 'hint bad', id: 'pieceWhy',
            text: 'The last step came back with a marker in it (' + marks[0] + '), not plain words: run '
              + 'it again.' }));
          return;
        }
        if (!text) {
          pieceOut.appendChild(el('p', { class: 'hint', id: 'pieceEmpty', text: (w.empty || '') }));
          return;
        }
        const pre = el('pre', { class: 'layerPrompt', id: 'pieceText', text: text });
        /* the bundled Cairo subset is missing some Arabic letters, and one of them came out as a bar in
           the middle of a line. The piece is his words, so it is set in a font that has them all, and
           the subset stays for the chrome until it is rebuilt with the whole block. */
        pre.style.cssText = 'white-space:pre-wrap;font:16px/1.9 "Segoe UI", "Noto Naskh Arabic", '
          + '"Traditional Arabic", Tahoma, sans-serif;direction:rtl;text-align:right;'
          + 'unicode-bidi:plaintext;margin:10px 0 0';
        pieceOut.appendChild(pre);
        pieceOut.appendChild(el('button', { class: 'btn ghost', type: 'button', id: 'pieceCopy',
          onclick: function () {
            try { navigator.clipboard.writeText(text); toast('Copied.'); }
            catch (e) { toast('Copy did not work: select the words and copy them.'); }
          } }, [w.copy || 'Copy']));
      }
      const answered = plainPiece((((S.layerPiece || {}).answers || {})[ch.last] || {}).text || ch.piece || '');
      showPiece(answered);
      setTimeout(function () { loadEvidence(); }, 0);

      writeBtn.onclick = async function () {
        const fact = String(pfact.value || '').trim();
        if (!fact) {
          /* exactly one question, in the field, and no run */
          factAsk.textContent = (w.fact_ask || 'Write the fact first: what actually happened?');
          pfact.focus();
          return;
        }
        factAsk.textContent = '';
        const name = S.connName || ((S.connections || [])[0] || {}).name || '';
        if (!name) {
          pieceOut.innerHTML = '';
          pieceOut.appendChild(el('p', { class: 'hint bad', id: 'pieceWhy',
            text: 'There is no connection yet: add one in Setup, with a key and a model.' }));
          return;
        }
        const text = String(psub.value || '').trim();
        writeBtn.disabled = true;
        stopBtn.style.display = '';
        pieceProgress.textContent = (w.running || 'Writing…');
        try {
          if (fact !== String((S.layerPiece && S.layerPiece.fact) || '')) {
            const rf = await route('piece-state', { action: 'fact', pid: S.layerPiece.pid, fact: fact });
            if (rf && rf.piece) S.layerPiece = rf.piece;
          }
          if (text !== String((S.layerPiece && S.layerPiece.subject) || '')) {
            const r0 = await route('piece-state', { action: 'subject', pid: S.layerPiece.pid, subject: text });
            if (r0 && r0.piece) S.layerPiece = r0.piece;
          }
          /* the step it is on, in one line, so a slow run does not look like a dead button */
          const tick = setInterval(async function () {
            try {
              const pr = (await window.rook.chain.progress()).progress;
              if (pr && pr.step) {
                pieceProgress.textContent = (w.running || 'Writing…') + ' ' + pr.step + ' / ' + pr.of
                  + (pr.title ? ' · ' + pr.title : '');
              }
            } catch (e) { /* the line keeps what it had */ }
          }, 1500);
          let r = null;
          try {
            r = await window.rook.chain.run({ connection: name,
              body: { piece_type: S.layerType || 'design post',
                      pid: (S.layerPiece && S.layerPiece.pid) || '' } });
          } finally { clearInterval(tick); }
          pieceProgress.textContent = '';
          stopBtn.style.display = 'none';
          await loadLayers();
          if (r && r.ok) {
            const piece = (((S.layerPiece || {}).answers || {})[ch.last] || {}).text || '';
            showPiece(piece);
            try { await loadEvidence(); await reviewPiece(); } catch (e) { /* the screen keeps the piece */ }
            if (!piece) {
              pieceOut.innerHTML = '';
              pieceOut.appendChild(el('p', { class: 'hint bad', id: 'pieceWhy',
                text: 'The steps all came back but the last one was empty: run it again.' }));
            }
          } else {
            const st = (r && r.stopped) || {};
            /* the sentence sits where the piece would have been, in his face, not in a toast */
            pieceOut.innerHTML = '';
            pieceOut.appendChild(el('p', { class: 'hint bad', id: 'pieceWhy',
              text: 'Stopped at «' + (st.title || st.id || '?') + '»: ' + (st.why || (r && r.why) || '') }));
          }
          if (r && r.record) S.lastRun = r.record;
          writeBtn.disabled = false;
          render();
        } catch (e) {
          pieceProgress.textContent = '';
          writeBtn.disabled = false;
          pieceOut.innerHTML = '';
          pieceOut.appendChild(el('p', { class: 'hint bad', id: 'pieceWhy', text: 'The run failed: ' + e.message }));
        }
      };
      /* his verdict on the draft, with the reason he gives. Kept against the job; nothing is learned
         from one piece without his approval of the change. */
      const verdictRow = el('div', { class: 'row' });
      const verdictWhy = el('input', { type: 'text', id: 'pieceWhy2',
                                       placeholder: (w.verdict_why || 'Why? (optional)') });
      const checkBtn = el('button', { class: 'btn ghost', type: 'button', id: 'pieceCheck',
        text: (w.review_btn || 'Check the piece'),
        onclick: async function () { await reviewPiece(); } });
      const okBtn = el('button', { class: 'btn ghost', type: 'button', id: 'pieceApprove',
        text: (w.approve_btn || 'Approve'),
        onclick: async function () {
          await route('job', { action: 'feedback', pid: S.layerPiece.pid, verdict: 'approved',
                               reason: verdictWhy.value });
          toast(w.said_approved || 'Recorded: approved.');
        } });
      const noBtn = el('button', { class: 'btn ghost', type: 'button', id: 'pieceReject',
        text: (w.reject_btn || 'Not usable'),
        onclick: async function () {
          await route('job', { action: 'feedback', pid: S.layerPiece.pid, verdict: 'rejected',
                               reason: verdictWhy.value });
          toast(w.said_rejected || 'Recorded: rejected, with the reason.');
        } });
      verdictRow.appendChild(checkBtn);
      verdictRow.appendChild(okBtn);
      verdictRow.appendChild(noBtn);
      one.appendChild(verdictRow);
      one.appendChild(field('', verdictWhy));

      /* the piece is the screen: the card goes above the log and the layers, not below them */
      s.insertBefore(one, s.children[0] || null);

      /* the steps, exactly as they are, behind one line. Closed by default. */
      const stepsBox = el('details', { id: 'chainSteps' });
      stepsBox.appendChild(el('summary', { id: 'chainStepsOpen', text: (w.steps || 'Show the steps') }));
      const cc2 = el('div', { class: 'card', id: 'chainCard' });
      cc2.appendChild(el('h2', { id: 'chainTitle', text: 'The piece, in steps' }));
      cc2.appendChild(el('p', { class: 'hint', id: 'chainHow', text:
        'Copy this step, paste it into the model, put what comes back in the box; the next step reads it.' }));
      /* the subject, in his words: it is what the whole chain is about */
      const wsub = el('input', { type: 'text', id: 'writeSubject', placeholder: 'The subject, in your words' });
      wsub.value = (S.layerPiece && S.layerPiece.subject) || '';
      cc2.appendChild(field('What it is about', wsub));
      cc2.appendChild(el('button', { class: 'btn ghost', type: 'button', id: 'writeSubjectSave',
        onclick: async function () {
          const r = await route('piece-state', { action: 'subject', pid: S.layerPiece.pid,
                                                 subject: wsub.value });
          if (r && r.piece) {
            S.layerPiece = r.piece;
            await loadLayers();
            render();
            /* the subject is what the library is searched for, so the brief is rebuilt with it */
            try { await loadEvidence(); } catch (e) { /* the screen keeps what it had */ }
            toast('The subject is on the piece.');
          } else {
            toast((r && r.why) || 'The subject was not saved.');
          }
        } }, ['Use this subject']));
      cc2.appendChild(el('p', { class: 'src', id: 'chainCount',
        text: ch.done + ' of ' + ch.of + ' steps done.' }));
      /* one button: the steps run in order through the connection, and the piece comes out at the
         end. The per-step prompts and boxes below stay, so he can still take one step by hand. */
      const conns = S.connections || [];
      const runPick = el('select', { id: 'chainConn' });
      runPick.appendChild(el('option', { value: '', text: conns.length ? 'pick a connection' : 'no connection: add one in Setup' }));
      conns.forEach(function (c) { runPick.appendChild(el('option', { value: c.name, text: c.name })); });
      /* one connection is no choice at all: it is picked, so the button works without a second step */
      if (S.connName) runPick.value = S.connName;
      else if (conns.length === 1) { runPick.value = conns[0].name; S.connName = conns[0].name; }
      cc2.appendChild(field('Run it through', runPick));
      const runState = el('p', { class: 'src', id: 'chainRunState', text: '' });
      cc2.appendChild(el('div', { class: 'row' }, [
        el('button', { class: 'btn', type: 'button', id: 'chainRun', onclick: async function () {
          const name = runPick.value || S.connName || '';
          if (!name) { toast('Add a connection in Setup first.'); return; }
          runState.textContent = 'Running the steps in order…';
          const r = await window.rook.chain.run({ connection: name,
            body: { piece_type: S.layerType || 'design post',
                    pid: (S.layerPiece && S.layerPiece.pid) || '' } });
          const st = (r && r.stopped) || {};
          const why = st.why || (r && r.why) || 'no reason was recorded';
          if (r && r.ok) {
            runState.textContent = 'All ' + (r.done || []).filter(function (x) { return !x.skipped; }).length
              + ' steps came back, and the piece is the last one.';
            toast('The piece is ready.');
          } else {
            runState.textContent = 'Stopped at «' + (st.title || st.id || '?') + '»: ' + why;
            /* the toast carries the sentence too: a stop that only names the step is a stop he guesses at */
            toast('Stopped at «' + (st.title || st.id || '?') + '»: ' + why);
          }
          if (r && r.record) S.lastRun = r.record;
          await loadLayers();
          render();
        } }, ['Run the chain'])
      ]));
      cc2.appendChild(runState);
      /* what the last run did, with the time, kept on the record so a redraw does not wipe it */
      const last = S.lastRun || null;
      if (last) {
        /* the time as he reads it, on his own clock, not the machine's UTC */
        let when = String(last.ts || '');
        try {
          const d = new Date(last.ts);
          when = d.toLocaleDateString(undefined, { day: '2-digit', month: '2-digit' })
            + ' ' + d.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' });
        } catch (e) { when = when.replace('T', ' ').slice(0, 16); }
        const said = last.ok
          ? ('finished ' + (last.done || 0) + ' steps')
          : ('stopped at «' + (((last.stopped || {}).title) || ((last.stopped || {}).id) || '?') + '»: '
             + ((last.stopped || {}).why || 'no reason was recorded'));
        cc2.appendChild(el('p', { class: last.ok ? 'src' : 'hint bad', id: 'chainLastRun',
          text: 'Last run ' + when + ' · ' + said }));
      }
      if (ch.stop && ch.stop.line) {
        cc2.appendChild(el('p', { class: 'hint bad', id: 'chainStop', text: ch.stop.line }));
      }
      let opened = false;
      (ch.steps || []).forEach(function (s) {
        const d = el('details', { class: 'trace', id: 'chainStep-' + s.id });
        if (!s.answer && !opened) { d.setAttribute('open', 'open'); opened = true; }
        d.appendChild(el('summary', { text: (s.label || s.title) + ' · ' + (s.who_ar || '') +
          ' · ' + (s.form_ar || '') + (s.answer ? ' · done' : '') }));
        if (!s.ready) {
          /* the chain cannot skip a piece: this step waits for what it is made from, and says so */
          d.appendChild(el('p', { class: 'hint bad', id: 'chainBlocked-' + s.id, text: s.blocked_line }));
          cc2.appendChild(d);
          return;
        }
        const pre = el('pre', { class: 'layerPrompt', id: 'chainPrompt-' + s.id });
        promptInto(pre, s.prompt);
        pre.style.cssText = 'white-space:pre-wrap;font:12px/1.6 ui-monospace,monospace;' +
          'direction:rtl;text-align:right;unicode-bidi:plaintext;margin:8px 0 0';
        d.appendChild(pre);
        d.appendChild(el('button', { class: 'btn ghost', type: 'button', id: 'chainCopy-' + s.id,
          onclick: function () {
            navigator.clipboard.writeText(s.prompt).then(function () {
              toast('The step is on the clipboard.');
            });
          } }, ['Copy this step']));
        const box = el('textarea', { id: 'chainAnswer-' + s.id, rows: '4',
                                     placeholder: 'What the model gave back' });
        box.value = s.answer || '';
        box.style.cssText = 'width:100%;min-height:80px;margin:6px 0 0;font:13px/1.6 inherit;' +
          'direction:rtl;text-align:right;unicode-bidi:plaintext';
        d.appendChild(el('div', { class: 'field' }, [
          el('label', { text: 'What this step produced' }), box]));
        d.appendChild(el('button', { class: 'btn ghost', type: 'button', id: 'chainSave-' + s.id,
          onclick: async function () {
            const r = await route('piece-state', { action: 'answer', pid: S.layerPiece.pid,
                                                   layer: s.id, text: box.value });
            if (r && r.piece) {
              S.layerPiece = r.piece;
              await loadLayers();
              render();
              toast('Saved. The next step reads it.');
            } else {
              toast((r && r.why) || 'That was not saved.');
            }
          } }, ['Save this step']));
        cc2.appendChild(d);
      });
      stepsBox.appendChild(cc2);
      body.appendChild(stepsBox);
      /* the last step is the piece, and it is the only thing he is meant to read at the end */
      const done = String(ch.piece || '');
      if (done) {
        const pc2 = el('div', { class: 'card', id: 'pieceFinal' });
        pc2.appendChild(el('h2', { text: 'The piece' }));
        const fpre = el('pre', { class: 'layerPrompt', id: 'pieceFinalText' });
        promptInto(fpre, done);
        fpre.style.cssText = 'white-space:pre-wrap;font:14px/1.8 inherit;direction:rtl;' +
          'text-align:right;unicode-bidi:plaintext;margin:8px 0 0';
        pc2.appendChild(fpre);
        pc2.appendChild(el('button', { class: 'btn ghost', type: 'button', id: 'pieceFinalCopy',
          onclick: function () {
            navigator.clipboard.writeText(done).then(function () { toast('The piece is on the clipboard.'); });
          } }, ['Copy the piece']));
        body.appendChild(pc2);
      }
    }
    (S.layers.prompts || []).forEach(function (text, i) {
      const first = String(text).split('\n')[0];
      const d = el('details', { class: 'trace', id: 'layerCard-' + (i + 1) });
      const mine = ((S.layers.states || []).filter(function (x) { return first.indexOf(x.id) >= 0; })[0]);
      /* who chooses and who judges, above the rule: the two answer different questions, and a
         reader who takes one for the other hands the wrong job to the wrong side */
      const wh = ((S.layers.decides || [])[i] || {});
      const defs = S.layers.definitions || {};
      const one = function (field, value) {
        const t = String(defs[field] || '');
        const m = t.match(new RegExp('\\b' + value + ': ([^.]*\\.)'));
        return m ? m[1].trim() : t;
      };
      const label = { tool: 'the tool decides', him: 'his to decide', both: 'the tool proposes, he decides' };
      d.appendChild(el('summary', { text: first + (mine ? '  ·  ' + mine.state : '') +
        (wh.who_decides ? '  ·  ' + (label[wh.who_decides] || wh.who_decides) : '') }));
      if (wh.who_decides) {
        const box = el('div', { class: 'hint', id: 'layerWho-' + (i + 1) });
        box.appendChild(el('div', { text: 'Who decides: ' + wh.who_decides + '. ' + one('who_decides', wh.who_decides) }));
        box.appendChild(el('div', { text: 'Who judges the result: ' + (wh.kind || '') + '. ' + one('kind', wh.kind || '') }));
        d.appendChild(box);
      }
      const pre = el('pre', { class: 'layerPrompt' });
      promptInto(pre, text);
      pre.style.cssText = 'white-space:pre-wrap;font:12px/1.5 ui-monospace,monospace;direction:ltr;text-align:left;margin:8px 0 0';
      d.appendChild(pre);
      d.appendChild(el('button', { class: 'btn ghost', type: 'button', onclick: function () {
        navigator.clipboard.writeText(text).then(function () { toast('The prompt is on the clipboard.'); });
      } }, ['Copy this prompt']));
      /* what this layer settled, kept against the piece so the layers that read it carry it */
      if (S.layerPiece && wh.id) {
        const held = ((S.layerPiece.answers || {})[wh.id] || {}).text || '';
        const box = el('textarea', { id: 'layerAnswer-' + wh.id, rows: '2',
                                     placeholder: 'What this layer settled, in his words' });
        box.value = held;
        box.style.cssText = 'width:100%;min-height:52px;margin:6px 0 0;font:13px/1.5 inherit;' +
          'direction:auto;text-align:start';
        d.appendChild(el('div', { class: 'field' }, [
          el('label', { text: 'The answer this layer settled' }), box]));
        d.appendChild(el('button', { class: 'btn ghost', type: 'button', id: 'layerSave-' + wh.id,
          onclick: async function () {
            const r = await route('piece-state', { action: 'answer', pid: S.layerPiece.pid,
                                                   layer: wh.id, text: box.value });
            if (r && r.piece) {
              S.layerPiece = r.piece;
              await loadLayers();
              render();
              toast('Saved. The layers that read it carry it now.');
            } else {
              toast((r && r.why) || 'The answer was not saved.');
            }
          } }, ['Save this answer']));
      }
      body.appendChild(d);
    });
    if (S.layers.assembly) {
      const d = el('details', { class: 'trace', id: 'layerAssembly' });
      d.appendChild(el('summary', { text: 'The assembly: what to collect and how it goes together' }));
      const pre = el('pre', { class: 'layerPrompt' });
      promptInto(pre, S.layers.assembly);
      pre.style.cssText = 'white-space:pre-wrap;font:12px/1.5 ui-monospace,monospace;direction:ltr;text-align:left;margin:8px 0 0';
      d.appendChild(pre);
      body.appendChild(d);
    }
  }
  lc.appendChild(body);
  /* The way in: he wants to write a post, so the tool asks four plain questions in order and opens
     the piece that post needs. Nothing here spends anything and nothing here needs the network. */
  const startCard = el('div', { class: 'card', id: 'startCard' });
  startCard.appendChild(el('h2', { text: 'Write a post' }));
  const steps = (S.start && S.start.steps) || [];
  const step = function (id) { return steps.filter(function (x) { return x.id === id; })[0] || {}; };
  const A = aimStateNow();
  const kitIn = A.phase === 'loaded';
  /* a draw that lands before the start answer, with nothing on its way, asks for it: the card must
     end up saying something true about the folder, not sit on "reading" because the draw came first */
  if ((A.phase === 'reading' || A.phase === 'failed') && !S.start && !S.aimsAsking &&
      Number(S.aimsTries || 0) < 2) {
    /* bounded: a read that keeps failing must not spin, it must sit in "failed" and say why */
    S.aimsAsking = true;
    S.aimsTries = Number(S.aimsTries || 0) + 1;
    loadLayers().then(function () { S.aimsAsking = false; render(); },
                      function () { S.aimsAsking = false; render(); });
  }
  /* four states, four sentences, and the closed sentence belongs to one of them: a card that is
     reading says so instead of claiming there is no brand, and a read that failed says why */
  startCard.appendChild(el('p', { class: 'hint', id: 'startHint', text: A.hint }));
  /* when the list on this card is the examples, the card says so in its own line, above the picks:
     a fresh install has something to choose from, and it is never taken for his own brand */
  if (step('aim').aim_note) {
    startCard.appendChild(el('p', { class: 'src', id: 'startAimExample', text: step('aim').aim_note }));
  }
  const sPlat = el('select', { id: 'startPlatform' }, (step('platform').choices || []).map(function (c) {
    return el('option', { value: c.id, text: c.label, selected: c.id === S.platform }); }));
  startCard.appendChild(field(step('platform').ask || 'Where does this post go?', sPlat));
  const sType = el('select', { id: 'startType' }, (step('type').choices || []).map(function (c) {
    return el('option', { value: c.id, text: c.label + ' · ' + c.layers + ' steps',
                          selected: c.id === S.layerType }); }));
  startCard.appendChild(field(step('type').ask || 'What kind of post is it?', sType));
  /* The aim is picked from a list he can search, not a sentence he has to invent: he said he does not
     know where the aim gets written or how to choose one, and that he wants a long list with main aims
     and the sub-aims under them. Each entry says where it came from - the goal words Rook already
     uses, an aim he added, or one generated from the brand - and an entry from an earlier brand says
     so instead of passing for a new one. An aim that is not in the list can be added, under the main
     aim he is in, and it is kept for next time. */
  const aimStep = step('aim');
  if (!S.aims && A.phase !== 'reading') {
    S.aims = { tree: A.tree, aims: A.aims, earlier: A.earlier, loaded: kitIn, why: A.why };
  }
  const sAim = el('input', { type: 'hidden', id: 'startAim' });
  const sAimId = el('input', { type: 'hidden', id: 'startAimId' });
  const sAimParent = el('input', { type: 'hidden', id: 'startAimParent' });
  const aimSearch = el('input', { type: 'text', id: 'startAimSearch',
                                  placeholder: 'Search the aims, or type a new one' });
  const aimList = el('div', { id: 'startAimList', class: 'aimlist' });
  const aimChosen = el('div', { class: 'src', id: 'startAimChosen', text: 'Nothing picked yet.' });
  const addParent = function () {
    const e = S.aimEntry;
    if (!e) return '';
    return e.parent || e.id;
  };
  const aimAdd = el('button', { class: 'btn ghost', type: 'button', id: 'startAimAdd',
    onclick: async function () {
      const text = String(aimSearch.value || '').trim();
      const r = await route('start', { action: 'add-aim', aim: text, parent: addParent() });
      if (!r.ok) { toast(r.why || 'That aim was not kept.'); return; }
      S.aims = { tree: r.tree || (S.aims && S.aims.tree) || [],
                 aims: r.aims || (S.aims && S.aims.aims) || [],
                 earlier: (S.aims && S.aims.earlier) || [], loaded: true,
                 why: (S.aims && S.aims.why) || '' };
      aimSearch.value = '';
      const got = (r.aims || []).filter(function (a) { return a.aim === r.aim; })[0];
      pickAim(got || { aim: r.aim, id: r.entry && r.entry.id, parent: (r.entry && r.entry.parent) });
      toast(r.kept ? ('Kept for next time: ' + r.aim) : ('Already in the list: ' + r.aim));
    } }, ['Add it as an aim']);
  const pickAim = function (entry) {
    entry = entry || null;
    S.aimEntry = entry;
    S.aim = entry ? String(entry.aim || '') : '';
    S.aimId = (entry && entry.id) || '';
    sAim.value = S.aim;
    sAimId.value = (entry && entry.id) || '';
    sAimParent.value = (entry && entry.parent) || '';
    aimChosen.textContent = S.aim
      ? ('Aim: ' + S.aim + (entry && entry.parent_aim ? ' \u00b7 under ' + entry.parent_aim : '') +
         (entry && entry.stale ? ' \u00b7 ' + entry.from_older_brand : ''))
      : 'Nothing picked yet.';
    const par = addParent();
    const parName = par ? ((S.aims.aims || []).filter(function (a) { return a.id === par; })[0] || {}).aim : '';
    aimAdd.textContent = parName ? ('Add it under ' + parName) : 'Add it as a main aim';
    drawAims(aimSearch.value);
  };
  const drawAims = function (q) {
    const tree = (S.aims && S.aims.tree) || [];
    const all = (S.aims && S.aims.aims) || [];
    const words = String(q || '').toLowerCase().split(/\s+/).filter(Boolean);
    const hits = function (a) {
      const hay = String((a && a.aim) || '').toLowerCase() + ' ' +
                  String((a && a.parent_aim) || '').toLowerCase();
      return !words.length || words.every(function (w) { return hay.indexOf(w) >= 0; });
    };
    const label = function (a) {
      // short in the chip, and the whole note in the tooltip: a chip is picked, not read out
      return a.aim + (a.stale ? ' \u00b7 earlier brand' : '');
    };
    const take = function (id) {
      const e = all.filter(function (a) { return a.id === id; })[0];
      if (e) pickAim(e);
    };
    aimList.innerHTML = '';
    /* no kit, nothing: the working set is generated from the brand, so the screen says that instead
       of showing a list that is not his brand's */
    if (!(S.aims && S.aims.loaded)) {
      aimList.appendChild(el('div', { class: 'src', id: 'startAimGate',
        text: (S.aims && S.aims.why) || 'No brand kit is loaded, so there are no aims yet.' }));
      aimList.appendChild(el('button', { class: 'btn ghost', type: 'button', id: 'startAimLoadKit',
        style: 'margin-top:8px', onclick: function () { go('record'); } },
        ['Load the brand folder']));
      aimAdd.style.display = 'none';
      return;
    }
    let groups = 0;
    tree.forEach(function (g) {
      const kids = (g.children || []).filter(hits);
      if (!hits(g) && !kids.length) return;
      groups += 1;
      aimList.appendChild(el('div', { class: 'aimgroup', text: label(g) }));
      if (hits(g)) {
        aimList.appendChild(chips([{ id: g.id, label: label(g), title: g.stale ? g.from_older_brand : '' }],
                                  S.aimId, take, false));
      }
      if (kids.length) {
        aimList.appendChild(el('div', { class: 'aimkids' }, [
          chips(kids.map(function (c) {
            return { id: c.id, label: label(c), title: c.stale ? c.from_older_brand : '' };
          }), S.aimId, take, false)]));
      }
    });
    if (!groups) {
      aimList.appendChild(el('div', { class: 'src',
        text: 'No aim in the list matches that. Add it and it is kept for next time.' }));
    }
    /* what was generated from an earlier brand on this machine: kept, never deleted, and shown apart
       so it is never taken for the loaded brand's */
    const old = (S.aims && S.aims.earlier) || [];
    if (old.length) {
      aimList.appendChild(el('div', { class: 'aimgroup', id: 'startAimEarlier',
        text: 'From an earlier brand' }));
      old.forEach(function (g) {
        aimList.appendChild(chips([{ id: g.id, label: label(g), title: g.from_older_brand }],
                                  S.aimId, take, false));
        if ((g.children || []).length) {
          aimList.appendChild(el('div', { class: 'aimkids' }, [
            chips(g.children.map(function (c) {
              return { id: c.id, label: label(c), title: c.from_older_brand };
            }), S.aimId, take, false)]));
        }
      });
    }
    const exact = all.some(function (a) {
      return String(a.aim || '').toLowerCase() === String(q || '').trim().toLowerCase();
    });
    aimAdd.style.display = (String(q || '').trim() && !exact) ? '' : 'none';
  };
  aimSearch.oninput = function () { drawAims(aimSearch.value); };
  const aimBox = el('div', { class: 'aimbox' }, [
    aimSearch,
    aimList,
    el('div', { class: 'row' }, [aimChosen, aimAdd]),
    sAim, sAimId, sAimParent]);
  /* tall enough for the aims the count line names: a box that shows three of four while the line
     says four makes him hunt for the one he cannot see, and he reads the box as the list */
  aimList.style.maxHeight = '60vh';
  aimList.style.overflowY = 'auto';
  startCard.appendChild(field(aimStep.ask || 'What should this post do?', aimBox));
  /* the count is the number of aims the box is about to draw, not the number the core sent: a line
     that says four over a box showing three sends him looking for the one he cannot see */
  const drawn = (S.aims && S.aims.tree || []).reduce(function (n, g) {
    return n + 1 + ((g.children || []).length);
  }, 0);
  const shownAims = drawn || ((S.aims && S.aims.aims) || []).length;
  /* the count, and only when there is a list to count: with no kit the line in the list's place
     already says why, and the same sentence twice is one time too many */
  startCard.appendChild(el('p', { class: 'hint', id: 'startAimHint', text:
    (S.aims && !S.aims.loaded)
      ? ''
      : (((aimStep.help) || '') + ' ' + (((S.aims && S.aims.tree) || []).length) + ' main aims, ' +
         shownAims + ' aims in all' +
         (drawn && drawn < (((S.aims && S.aims.aims) || []).length)
           ? ' (' + (((S.aims.aims || []).length) - drawn) + ' more kept and not shown here)'
           : '') + '.') }));
  pickAim(S.aimEntry || null);
  const sTopic = el('select', { id: 'startTopic' }, (step('topic').choices || []).map(function (c) {
    const parent = ownerPillars.filter(function (p) { return (p.topics || []).some(function (t) { return t.id === c.id; }); })[0];
    const topic = parent && (parent.topics || []).filter(function (t) { return t.id === c.id; })[0];
    const label = topic ? withChapter(topic.title, parent.chapter) : c.label;
    return el('option', { value: c.id, text: label }); }));
  startCard.appendChild(field(step('topic').ask || 'What is it about?', sTopic));
  startCard.appendChild(el('button', { class: 'btn ghost', type: 'button', id: 'startIdeas',
    onclick: async function () {
      /* the four questions live on the core's own route, not as a command: api('start') has no
         handler, which is why the picks came up empty in the window run */
      const r = await route('start', { action: 'ideas' });
      (r.ideas || []).forEach(function (idea) {
        sTopic.appendChild(el('option', { value: idea.topic, text: idea.text }));
      });
      if ((r.ideas || []).length) {
        sTopic.value = r.ideas[0].topic;
        toast('Ideas added to the list. Pick one.');
      } else {
        toast('No ideas yet: no topic in the record has an English wording.');
      }
    } }, ['Give me ideas']));
  const startGo = el('button', { class: 'btn', type: 'button', id: 'startGo',
    onclick: async function () {
      const r = await route('start', { action: 'begin', platform: sPlat.value, type: sType.value,
                                     aim: sAim.value, aim_id: sAimId.value,
                                     aim_parent: sAimParent.value, topic: sTopic.value });
      if (!r.ok) { toast(r.why || 'One answer is missing.'); return; }
      S.layerPiece = r.piece;
      S.layerType = r.type;
      await loadLayers();
      render();
      /* one number for one piece: the chain's own count, which is what the card and the step print */
      const n = ((S.layers && S.layers.chain && S.layers.chain.of) || r.steps || r.layers);
      toast('The piece is open: ' + n + ' steps. The first one is ready to copy.');
    } }, ['Start this post']);
  startGo.disabled = !kitIn;
  startCard.appendChild(startGo);
  /* closed means closed: the four questions and the button are taken off the card rather than shown
     empty, because a picker with nothing in it is a control that cannot work */
  if (!kitIn) {
    Array.prototype.slice.call(startCard.children).forEach(function (n) {
      if (n.id !== 'startHint' && n.tagName !== 'H2') n.remove();
    });
  }
  /* The whole paste at once: every answer he got back, in order, and the layer that fails first.
     Nothing here spends, and nothing guesses a layer it cannot place. */
  const pasteCard = el('div', { class: 'card', id: 'pasteCard' });
  pasteCard.appendChild(el('h2', { text: 'Paste what you got back' }));
  pasteCard.appendChild(el('p', { class: 'hint', id: 'pasteHint', text:
    'Every answer in order, or each one marked with its layer id. Rook names the layer that fails ' +
    'first, the rule it broke, and the line in the paste that broke it.' }));
  const pasteBox = el('textarea', { id: 'pasteBox', rows: '6', placeholder: 'FP01: …' });
  pasteBox.style.cssText = 'width:100%;min-height:120px;font:13px/1.5 ui-monospace,monospace;' +
    'direction:auto;text-align:start';
  pasteCard.appendChild(pasteBox);
  pasteCard.appendChild(el('button', { class: 'btn', type: 'button', id: 'pasteCheck',
    onclick: async function () {
      /* the check is a route on the core, like the piece state: api('paste-check') has no handler */
      S.paste = await route('paste-check', { piece_type: (S.layerType || sel.value), platform: S.platform,
                                           pid: (S.layerPiece && S.layerPiece.pid) || '',
                                           text: pasteBox.value });
      render();
    } }, ['Check the paste']));
  if (S.paste && S.paste.ok === false) {
    pasteCard.appendChild(el('p', { class: 'hint bad', id: 'pasteRefused', text: S.paste.why || 'This could not be read.' }));
  } else if (S.paste) {
    if (S.paste.first) {
      pasteCard.appendChild(el('p', { class: 'hint bad', id: 'pasteFirst', text:
        'Layer ' + S.paste.first.id + ' (' + (S.paste.first.name || '') + ') is the one that fails: ' +
        (S.paste.first.rule || '') + (S.paste.first.line ? ' — ' + S.paste.first.line : '') }));
    } else if (S.paste.clean) {
      pasteCard.appendChild(el('p', { class: 'hint', id: 'pasteClean', text:
        'Every layer has a part and nothing in it breaks a rule of the kit or the platform.' }));
    } else {
      pasteCard.appendChild(el('p', { class: 'hint bad', id: 'pasteUnplaced', text: S.paste.why || '' }));
    }
    const rows = el('div', { id: 'pasteRows' });
    (S.paste.layers || []).forEach(function (row) {
      if (row.state === 'clean') return;
      rows.appendChild(el('div', { class: 'trow' }, [
        el('div', { class: 'role' + (row.state === 'fails' ? ' bad' : ''), text: row.state }),
        el('div', {}, [el('div', { text: row.id + ' ' + (row.name || '') }),
                       el('div', { class: 'src', text: (row.breaks && row.breaks.length)
                         ? (row.breaks[0].rule + (row.breaks[0].line ? ' — ' + row.breaks[0].line : ''))
                         : (row.why || '') })] )
      ]));
    });
    pasteCard.appendChild(rows);
    /* the correction prompt: written for the one layer that failed first, self-contained, to paste on
       its own. Nothing inside Rook is called. */
    if (S.paste.correction && S.paste.correction.ok) {
      pasteCard.appendChild(el('h3', { id: 'pasteCorrectionTitle', text:
        'The correction prompt for ' + S.paste.correction.layer +
        (S.paste.correction.name ? ' (' + S.paste.correction.name + ')' : '') }));
      const cp = el('pre', { class: 'layerPrompt', id: 'pasteCorrection',
                             text: S.paste.correction.prompt });
      cp.style.cssText = 'white-space:pre-wrap;font:12px/1.5 ui-monospace,monospace;' +
        'direction:ltr;text-align:left;margin:8px 0 0';
      pasteCard.appendChild(cp);
      pasteCard.appendChild(el('button', { class: 'btn ghost', type: 'button', id: 'pasteCopy',
        onclick: function () {
          navigator.clipboard.writeText(S.paste.correction.prompt).then(function () {
            toast('The correction prompt is on the clipboard.');
          });
        } }, ['Copy the correction prompt']));
    } else if (S.paste.correction) {
      pasteCard.appendChild(el('p', { class: 'hint', id: 'pasteNoCorrection',
                                      text: S.paste.correction.why }));
    }
    pasteCard.appendChild(el('p', { class: 'hint', id: 'pasteCannot', text:
      'Placed ' + S.paste.placed + ' of ' + S.paste.of + ' layers. ' + (S.paste.cannot || []).join(' ') }));
  }
  /* Look something up: the browser he already has reads the page, and what it read is kept with its
     source. Nothing is typed into the page, nothing is bought, and nothing here calls a model. */
  const lookCard = el('div', { class: 'card', id: 'lookCard' });
  lookCard.appendChild(el('h2', { text: 'Look something up' }));
  lookCard.appendChild(el('p', { class: 'hint', id: 'lookHint', text:
    'Rook reads the page in the browser it already has, and keeps what it read with its source. The ' +
    'site\u2019s robots.txt is asked first, and nothing is typed into the page.' }));
  const lookUrl = el('input', { type: 'text', id: 'lookUrl', placeholder: 'https://…' });
  lookCard.appendChild(field('The page', lookUrl));
  lookCard.appendChild(el('button', { class: 'btn', type: 'button', id: 'lookRead',
    onclick: async function () {
      const r = await window.rook.sources.readPage({ url: lookUrl.value });
      toast(r && r.ok ? ('Kept: ' + ((r.source && (r.source.title || r.source.id)) || 'the page'))
                      : ((r && (r.why || r.error)) || 'The page was not read.'));
      S.sources = await api('sources', {});
      render();
    } }, ['Read it and keep it']));
  if (S.sources && S.sources.count) {
    const list = el('div', { id: 'lookSources' });
    (S.sources.sources || []).slice(-6).forEach(function (x) {
      list.appendChild(el('div', { class: 'trow' }, [
        el('div', { class: 'role', text: x.kind || 'page' }),
        el('div', {}, [el('div', { text: x.title || x.id }),
                       el('div', { class: 'src', text: [x.author, x.url, 'read ' + (x.read_on || '')]
                         .filter(Boolean).join(' · ') })])]));
    });
    lookCard.appendChild(list);
  }
  c.appendChild(lookCard);
  c.appendChild(pasteCard);
  c.appendChild(startCard);
  c.appendChild(lc);
  /* The guided way in: with a new piece in hand the screen carries the four questions, then the
     layers, then the paste - and not the log card, the draft card or the look-up card, which belong
     to a piece that exists. Nothing is removed from the app; the flow just stops showing it. */
  if (S.newPiece) {
    s.appendChild(el('p', { class: 'hint', id: 'flowLine', text:
      'A new piece, in order: answer the four questions, open it, then take the layers one at a time. ' +
      'Logging it, the draft check and the look-up card are on this screen once the piece is open.' }));
    s.appendChild(startCard);
    s.appendChild(lc);
    s.appendChild(pasteCard);
    s.appendChild(el('button', { class: 'btn ghost', type: 'button', id: 'flowLeave',
      onclick: function () { S.newPiece = false; render(); } },
      ['Leave this and show every screen']));
    return s;
  }

  /* consent is the permission, not a courtesy: with nothing recorded the piece is not stamped,
     and the screen says it does not know rather than assuming either way */
  if (S.layers && S.layers.consent) {
    c.appendChild(el('h3', { text: 'Did this person agree to be messaged?' }));
    c.appendChild(el('p', { class: 'hint', id: 'pConsentNote', text: S.layers.consent.name + ' (' +
      S.layers.consent.id + '): ' + S.layers.consent.why }));
    c.appendChild(chips([{ id: 'yes', label: 'Yes, and I can show when and how' },
                         { id: 'no', label: 'No' },
                         { id: 'unknown', label: 'I do not know' }],
      S.piece.consent || 'unknown', function (id) { S.piece.consent = id; render(); }));
  }
  /* a layer that is waiting on him gets its own field: the money is his decision and the tool
     records it, and the piece is not stamped while it is unset */
  const waiting = ((S.layers && S.layers.blocking) || []).filter(function (x) { return x.state === 'waiting on him'; });
  if (waiting.length) {
    c.appendChild(el('h3', { text: 'What it costs, in your words' }));
    c.appendChild(el('p', { class: 'hint', id: 'pBudgetNote', text: waiting[0].name + ' (' + waiting[0].id + '): ' + waiting[0].why }));
    c.appendChild(field('The budget, the flight and the cap', txt('pBudget', '300 a day for 7 days, approved by me')));
  }
  c.appendChild(el('h3', { text: 'The words that went on it' }));
  c.appendChild(el('p', { class: 'hint', text: 'Paste what you wrote. Rook reads it against the locked rules and the specification, and does not write any of it.' }));
  const ta = el('textarea', { id: 'pWords', dir: 'auto', rows: '4', placeholder: 'the words on the surface' });
  ta.style.cssText = 'width:100%;padding:11px 12px;border:1px solid var(--line);border-radius:10px;font:inherit;background:#fff';
  c.appendChild(ta);
  /* the copy he wrote, checked against the specification that was given for it */
  const dc = el('div', { class: 'card', id: 'draftCard' });
  dc.appendChild(el('h2', { text: 'Check what you wrote' }));
  dc.appendChild(el('p', { class: 'hint', text: 'Paste the copy you wrote. Rook checks it against the specification it gave you and names each thing to change. It does not score the writing.' }));
  const dta = el('textarea', { id: 'pDraft', dir: 'auto', rows: '6', placeholder: 'the copy you wrote' });
  dta.style.cssText = 'width:100%;padding:11px 12px;border:1px solid var(--line);border-radius:10px;font:inherit;background:#fff';
  dc.appendChild(dta);
  /* his answer to the one question the rule cannot decide, recorded with the line */
  const runDraftCheck = async function (ask) {
    if (ask) S.piece.ask = ask;
    const r = await route('draft-check', { pid: S.piece.pid || '', draft: val('pDraft'),
      pillar: S.piece.pillar, topic: S.piece.topic, platform: S.platform, shape: S.piece.shape,
      ask: S.piece.ask || '' });
    if (!r.ok) { toast(r.why || 'The copy could not be checked.'); return; }
    S.draftCheck = r; render();
  };
  dc.appendChild(el('div', { class: 'row', style: 'margin-top:10px' }, [
    el('button', { class: 'btn', type: 'button', onclick: function () { return runDraftCheck(); } }, ['Check the copy'])
  ]));
  const dr = S.draftCheck;
  if (dr && dr.rows) {
    const box = el('div', { id: 'draftRows', style: 'margin-top:12px' });
    box.appendChild(el('p', { class: 'hint', text: dr.failed + ' failed · ' + dr.cannot + ' cannot be checked from the text · ' +
      dr.words + ' words' + (dr.previous !== null && dr.previous !== undefined ? (' · the check before this one had ' + dr.previous + ' failed') : '') }));
    dr.rows.forEach(function (row) {
      const role = row.verdict === 'fail' ? 'change this' : (row.verdict === 'pass' ? 'passes'
        : (row.verdict === 'you' ? 'your call' : 'cannot check'));
      const right = el('div', {}, [el('div', { text: row.check }), el('div', { class: 'src', text: row.said })]);
      if (row.verdict === 'you') {
        /* one question, two buttons: the tool does not decide what it cannot know */
        right.appendChild(el('div', { class: 'row', style: 'margin-top:8px' }, [
          el('button', { class: 'btn ghost', type: 'button', id: 'askIsAsk', onclick: function () { return runDraftCheck('ask'); } },
            ['It asks the reader for something']),
          el('button', { class: 'btn ghost', type: 'button', id: 'askIsRhet', onclick: function () { return runDraftCheck('rhetorical'); } },
            ['It asserts something'])
        ]));
      }
      box.appendChild(el('div', { class: 'trow' }, [
        el('div', { class: 'role ' + (row.verdict === 'fail' ? 'bad' : ''), text: role }), right
      ]));
    });
    dc.appendChild(box);
  } else if (st.last_draft && st.last_draft.failed !== undefined) {
    dc.appendChild(el('p', { class: 'note', id: 'draftPrev', text: 'The last check on this record had ' + st.last_draft.failed + ' failed, on ' + (st.last_draft.at || 'an earlier day') + '.' }));
  }
  s.appendChild(dc);

  const pal = ((st.brand || {}).palette) || [];
  if (pal.length) {
    c.appendChild(el('h3', { text: 'The colours on it' }));
    c.appendChild(chips(pal.map(function (p) { return { id: p.id, label: p.id + ' ' + p.hex }; }),
      S.piece.colors, function (id) {
        const i = S.piece.colors.indexOf(id);
        if (i >= 0) S.piece.colors.splice(i, 1); else S.piece.colors.push(id);
        render();
      }, true));
  }
  if (S.piece.shape === 'report') {
    c.appendChild(el('h3', { text: 'The report page needs five things' }));
    c.appendChild(field('Client name', txt('rClient')));
    c.appendChild(field('The goal', txt('rGoal')));
    c.appendChild(field('The scores', txt('rScores')));
    c.appendChild(field('Report number', txt('rNo')));
    c.appendChild(field('Date', dateIn('rDate')));
  }
  c.appendChild(el('button', { class: 'big-btn', type: 'button', onclick: async function () {
    const report = S.piece.shape === 'report'
      ? { client: val('rClient'), goal: val('rGoal'), scores: val('rScores'), no: val('rNo'), date: val('rDate') }
      : null;
    const r = await route('piece', {
      pillar: S.piece.pillar, topic: S.piece.topic, shape: S.piece.shape,
      platform: S.platform, hook: S.piece.hook || '',
      words: document.getElementById('pWords').value, colors: S.piece.colors,
      published: S.piece.published, report: report, ask: S.piece.ask || '',
      layer_type: S.layerType || '', budget: (document.getElementById('pBudget') || {}).value || '',
      consent: S.piece.consent || 'unknown'
    });
    if (!r.ok) { toast((r.messages || [r.message || 'Not logged.'])[0]); return; }
    S.state = await api('state');
    S.gate = r.check || null;
    S.stamp = r.stamp || null;
    const flags = (r.check && r.check.breaks) || [];
    toast(flags.length ? ('Logged. ' + flags.length + ' line' + (flags.length === 1 ? '' : 's') + ' outside the rules, named on the record.') : 'Logged.');
    go('gate');
  } }, ['Log it']));
  s.appendChild(c);
  return s;
}

/* ------------------------------------------------------------------ judgment */

function partsHtml(parts, cm) {
  if (!parts || !parts.length) return '';
  return parts.map(function (p) {
    if (p.text != null) return esc(p.text);
    if (p.calc) {
      const c = cm[p.calc] || {};
      const t = (c.text != null ? c.text : (c.value != null ? c.value : p.calc));
      return '<span class="calcref" data-c="' + esc(p.calc) + '">' + esc(String(t)) + '</span>';
    }
    return '';
  }).join('');
}
function plainText(s, cm) {
  return String(s == null ? '' : s).replace(/<a class="n" data-c="(c\d+)"[^>]*>([\s\S]*?)<\/a>/g,
    function (m, id, inner) { const c = cm[id]; return (c && c.text != null) ? String(c.text) : inner; });
}
function calcRows(ids, cm) {
  return (ids || []).map(function (id) {
    const c = cm[id];
    if (!c) return '';
    const bits = [];
    if (c.formula) bits.push('<div class="b">' + esc(c.formula) + '</div>');
    if (c.substituted) bits.push('<div class="b">' + esc(c.substituted) + '</div>');
    if ((c.steps || []).length) bits.push('<div class="b">' + c.steps.map(esc).join('<br>') + '</div>');
    return '<div class="tri" data-calc="' + esc(c.id || id) + '"><b>' + esc(c.label || id) + '</b> ' +
      esc(String(c.text != null ? c.text : c.value)) + (c.unit ? (' ' + esc(c.unit)) : '') + bits.join('') + '</div>';
  }).join('');
}
function judgeBlock(j, cm) {
  if (!j) return '';
  return '<div class="j"><div class="t">' + esc(j.title) + ' <span class="pill">' + esc(j.state_label || j.state || '') + '</span></div>' +
    '<div class="b">' + partsHtml(j.headline_parts, cm) + '</div>' +
    '<div class="b">' + partsHtml(j.detail_parts, cm) + '</div>' +
    (j.what_would_change ? ('<div class="b">' + esc(plainText(j.what_would_change, cm)) + '</div>') : '') +
    ((j.caveats || []).length ? ('<div class="b">' + j.caveats.map(function (c) { return esc(plainText(c, cm)); }).join(' · ') + '</div>') : '') +
    ((j.calc_ids || []).length ? ('<details class="arithmetic"><summary>The arithmetic</summary><div>' + calcRows(j.calc_ids, cm) + '</div></details>') : '') +
    '</div>';
}
function screenJudgment() {
  const j = (S.state && S.state.judge) || {};
  const res = j.judgment || null;
  const cm = {};
  ((res || {}).calcs || []).forEach(function (c) { cm[c.id] = c; });
  const s = el('div', { class: 'screen' });
  s.appendChild(el('h1', { text: 'The judgment' }));
  s.appendChild(el('p', { class: 'sub', text: 'Burhan judges your own numbers, one platform at a time. Every figure opens to its arithmetic.' }));
  add(s, organLine('mind'));
  const head = el('div', { class: 'card' });
  if (!j.engine) head.appendChild(el('p', { class: 'hint bad', text: j.why || 'The engine is not in this build.' }));
  else {
    const nP = (j.pieces || []).length, nR = j.readings || 0;
    head.appendChild(el('p', { class: 'hint', text: nP + (nP === 1 ? ' piece' : ' pieces') + ' · ' + nR +
      (nR === 1 ? ' reading' : ' readings') + ' · engine ' + (j.engine_version || '') }));
    if (j.refusal) head.appendChild(el('p', { class: 'hint bad', text: j.refusal }));
  }
  const body = el('div', {});
  if (res) {
    (res.metrics || []).forEach(function (m) {
      body.insertAdjacentHTML('beforeend', '<div class="metric">' + esc(m.label) + (m.unit ? (' (' + esc(m.unit) + ')') : '') + '</div>');
      (m.groups || []).forEach(function (g) {
        body.insertAdjacentHTML('beforeend', '<div class="group">' + esc(g.label || g.platform || 'no platform') +
          ' · ' + g.records + (g.records === 1 ? ' record' : ' records') + '</div>');
        (g.judgments || []).forEach(function (jj) { body.insertAdjacentHTML('beforeend', judgeBlock(jj, cm)); });
      });
      (m.comparisons || []).forEach(function (cp) { body.insertAdjacentHTML('beforeend', judgeBlock(cp, cm)); });
    });
    (res.ratios || []).forEach(function (r) {
      if (!r.judgment) return;
      body.insertAdjacentHTML('beforeend', '<div class="metric">' + esc(r.label || r.key) + (r.unit ? (' (' + esc(r.unit) + ')') : '') +
        '</div><div class="group">' + esc(r.formula || '') + '</div>' + judgeBlock(r.judgment, cm));
    });
    if ((res.refusals || []).length) {
      body.insertAdjacentHTML('beforeend', '<h3>The engine did not compute</h3>' +
        res.refusals.map(function (x) { return '<div class="note">' + esc(x) + '</div>'; }).join(''));
    }
  }
  head.appendChild(body);
  s.appendChild(head);

  const rc = el('div', { class: 'card' });
  rc.appendChild(el('h2', { text: 'Read a piece' }));
  rc.appendChild(el('p', { class: 'hint', text: 'Open the platform’s own page for the piece and put in what it shows, with the page and the date. A number with no page is not a reading. Reading the same piece again replaces the earlier reading.' }));
  const pieces = (j.pieces || []);
  if (!pieces.length) {
    rc.appendChild(el('p', { class: 'hint', text: 'No published piece in the record yet, so there is nothing to read. Log a piece first.' }));
  } else {
    /* a reading belongs to the platform the piece went out on. The piece carries it now; the
       pick below is his to change, for a piece logged before this, or one read on a second
       platform. */
    const platOf = {};
    pieces.forEach(function (p) { platOf[p.pid] = p.platform || ''; });
    const sel = el('select', { id: 'jrPid' });
    sel.style.cssText = 'width:100%;padding:11px 12px;border:1px solid var(--line);border-radius:10px;font:inherit;background:#fff';
    pieces.forEach(function (p) { sel.appendChild(new Option(p.date + ' · ' + (p.topic || p.pid), p.pid)); });
    rc.appendChild(field('The piece', sel));
    let readPlat = platOf[sel.value] || S.platform || '';
    const filed = el('p', { class: 'note', id: 'jrFiled' });
    const sayFiled = function () {
      filed.textContent = 'Filed under: ' + (readPlat || 'no platform picked yet') + '.';
    };
    sel.addEventListener('change', function () {
      readPlat = platOf[sel.value] || readPlat;
      sayFiled();
      renderPlat();
    });
    sayFiled();
    rc.appendChild(filed);
    const platBox = el('div', { id: 'jrPlat' });
    const renderPlat = function () {
      platBox.innerHTML = '';
      platBox.appendChild(el('h3', { text: 'The platform this reading is from' }));
      platBox.appendChild(chips(((S.state || {}).platforms || []).map(function (p) { return { id: p.id, label: p.name }; }),
        readPlat, function (id) { readPlat = id; sayFiled(); renderPlat(); }));
    };
    renderPlat();
    rc.appendChild(platBox);
    rc.appendChild(field('Reach or views', num('jrReach', 'from the page')));
    rc.appendChild(field('Engagement', num('jrEng', 'likes and comments')));
    const more = el('details', {}, [el('summary', { text: 'More numbers from the same page (optional)' })]);
    ['likes', 'comments', 'shares', 'saves'].forEach(function (k) {
      more.appendChild(field(k.charAt(0).toUpperCase() + k.slice(1), num('jr_' + k, 'optional')));
    });
    more.appendChild(el('p', { class: 'note', text: 'Leave one empty and it stays empty: nothing is filled in with a zero.' }));
    rc.appendChild(more);
    rc.appendChild(field('The page you read it on', txt('jrSource', 'https://…')));
    rc.appendChild(field('The date you read it', dateIn('jrDate')));
    /* where the number came from travels with it: typed by him, imported from an export, or
       measured by the tool. A number with no origin is not recorded. */
    const orgSel = el('select', { id: 'jrOrigin' });
    ['typed by him', 'imported', 'measured'].forEach(function (o) {
      orgSel.appendChild(el('option', { value: o, text: o }));
    });
    rc.appendChild(field('Where the numbers came from', orgSel));
    rc.appendChild(el('button', { class: 'big-btn', type: 'button', onclick: async function () {
      const r = await api('piece-reading', {
        pid: document.getElementById('jrPid').value,
        platform: readPlat || '',
        reach: val('jrReach'), engagement: val('jrEng'),
        likes: val('jr_likes'), comments: val('jr_comments'), shares: val('jr_shares'), saves: val('jr_saves'),
        source: val('jrSource'), date: val('jrDate'), origin: val('jrOrigin')
      });
      if (!r.ok) { toast(r.message || r.error || 'Not recorded.'); return; }
      S.state = await api('state'); toast('Recorded, with its page and its date.'); render();
    } }, ['Record the reading']));
  }
  s.appendChild(rc);
  return s;
}

/* ------------------------------------------------------------------ plan */

function screenPlan() {
  const st = S.state || {};
  const a = st.assignment || {};
  const s = el('div', { class: 'screen' });
  s.appendChild(el('h1', { text: 'The plan' }));
  s.appendChild(el('p', { class: 'sub', text: 'Year, month, week, today. Every row says what it was chosen from, and every choice is a pick.' }));
  add(s, organLine('hand'));

  /* the chain */
  const chain = card('The chain', 'Each line names what it was chosen from.');
  const rows = [
    ['The year', st.anchor || 'not set yet', 'your words'],
    ['The month theme', (st.month || {}).theme || 'not set yet', 'your words'],
    ['Month topics', (((st.month || {}).topics) || []).length + ' picked', 'from your pillars'],
    ['The week', ((st.week || {}).rhythm || []).length + ' slots set', 'your picks'],
    ['Today', a.item || 'not set', a.is_content ? 'the decision below' : 'a reading is needed first']
  ];
  rows.forEach(function (r) {
    chain.appendChild(el('div', { class: 'trow' }, [
      el('div', { class: 'role', text: r[0] }),
      el('div', {}, [el('div', { text: r[1] }), el('div', { class: 'src', text: r[2] })])
    ]));
  });
  s.appendChild(chain);

  /* month */
  const m = st.month || {};
  const pillarState = st.pillars || {};
  const pillars = pillarState.source === 'his' ? (pillarState.pillars || []) : [];
  const mc = card('The month', 'A direction, not a cage. The theme is your words; the topics are picked from your pillars.');
  const mAnchorInput = txt('mAnchor', 'your words for the year');
  mAnchorInput.value = st.anchor || '';
  mc.appendChild(field('What this year is for', mAnchorInput));
  const mThemeInput = txt('mTheme', 'what this month is about');
  mThemeInput.value = m.theme || '';
  mc.appendChild(field('This month’s theme', mThemeInput));
  const topicOpts = [];
  pillars.forEach(function (p) { (p.topics || []).forEach(function (t) { topicOpts.push({ id: t.id, label: t.title, pillar: p.id }); }); });
  const picked = (m.topics || []).map(function (t) { return t.id || t; });
  /* the title each pick came with, so a topic whose id is no longer in the pillars file is
     still written with its name instead of being dropped in silence */
  const pickedTitles = {};
  (m.topics || []).forEach(function (t) { if (t && t.id) pickedTitles[t.id] = t.title || ''; });
  const topicsPayload = function () {
    return picked.map(function (x) {
      const fromList = topicOpts.find(function (t) { return t.id === x; });
      return { id: x, title: (fromList && fromList.label) || pickedTitles[x] || '' };
    });
  };
  mc.appendChild(el('h3', { text: 'Topics this month' }));
  if (!topicOpts.length) {
    mc.appendChild(el('p', { class: 'hint', id: 'planNoTopics', text: pillarState.source === 'examples'
      ? 'No owner topics are loaded. The four shipped pillars and their topics are examples from the book, not choices for your month. Bring the source chapters before deriving owner options.'
      : (pillarState.why || 'No owner topics are loaded. Bring the source chapters before deriving options.') }));
  }
  /* every topic is offered, in a box that scrolls: a list cut at twenty-four would leave a topic he
     cannot pick and would not say so */
  if (topicOpts.length) mc.appendChild(chips(topicOpts, picked, function (id, opt) {
    const i = picked.indexOf(id);
    if (i >= 0) picked.splice(i, 1); else picked.push(id);
    route('month', { key: m.key, anchor: val('mAnchor'), theme: val('mTheme'),
                     topics: topicsPayload() })
      .then(function (r) { if (!r.ok) { toast('Not saved.'); return; } return api('state').then(function (x) { S.state = x; render(); }); });
  }, true));
  mc.appendChild(el('div', { class: 'row', style: 'margin-top:10px' }, [
    el('button', { class: 'btn ghost', type: 'button', onclick: async function () {
      const r = await route('month', { key: m.key, anchor: val('mAnchor'), theme: val('mTheme'), topics: topicsPayload() });
      if (!r.ok) { toast('Not saved.'); return; }
      S.state = await api('state'); toast('Saved.'); render();
    } }, ['Save the month'])
  ]));
  s.appendChild(mc);

  /* week rhythm */
  const w = st.week || {};
  const days = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  const rhythm = (w.rhythm || []).map(function (r) { return r.day; });
  const wc = card('The week', 'Which days you publish. No fixed number is handed to you: the days are yours, and the record counts what actually happened.');
  wc.appendChild(el('h3', { text: 'Days' }));
  wc.appendChild(chips(days.map(function (d, i) { return { id: i, label: d }; }), rhythm, function (id) {
    const i = rhythm.indexOf(id);
    if (i >= 0) rhythm.splice(i, 1); else rhythm.push(id);
    route('week', { rhythm: rhythm.map(function (d) { return { day: d }; }) }).then(function (r) {
      if (!r.ok) { toast('Not saved.'); return; }
      return api('state').then(function (x) { S.state = x; render(); });
    });
  }, true));
  const mixNow = w.planned_mix || {};
  const mixKeys = Object.keys(mixNow);
  wc.appendChild(el('h3', { text: 'The planned mix' }));
  wc.appendChild(el('p', { class: 'note', text: mixKeys.length
    ? ('Now: ' + mixKeys.map(function (k) { return k + ' ' + mixNow[k] + '%'; }).join(' · '))
    : 'Not set. Pick one of these; the mix is a plan, not a rhythm, and it must add up to 100.' }));
  const pids = pillars.map(function (p) { return p.id; });
  function setMix(rows) {
    const mix = {};
    pids.forEach(function (pid, i) { if (rows[i]) mix[pid] = rows[i]; });
    route('week', { planned_mix: mix }).then(function (r) {
      if (!r.ok) { toast('Not saved.'); return; }
      return api('state').then(function (x) { S.state = x; toast('The mix is set.'); render(); });
    });
  }
  const presets = [
    { id: 'even', label: 'Even across the pillars', rows: pids.map(function () { return Math.round(100 / (pids.length || 1)); }) },
    { id: 'weakest', label: 'More on the emptiest pillar', rows: pids.map(function (p, i) { return i === 0 ? 40 : Math.round(60 / Math.max(1, pids.length - 1)); }) }
  ];
  wc.appendChild(chips(presets.map(function (p) { return { id: p.id, label: p.label }; }), '', function (id) {
    const pr = presets.filter(function (p) { return p.id === id; })[0];
    if (pr) setMix(pr.rows);
  }));
  if (w.cadence || w.arithmetic) {
    const d = el('details', { class: 'trace' }, [el('summary', { text: 'What the cadence arithmetic says' })]);
    d.appendChild(el('div', { class: 'trow' }, [el('div', { class: 'role', text: 'cadence' }), el('div', { text: w.cadence || 'not set' })]));
    if (w.arithmetic) d.appendChild(el('div', { class: 'trow' }, [el('div', { class: 'role', text: 'arithmetic' }), el('div', { text: String(w.arithmetic) })]));
    wc.appendChild(d);
  }
  s.appendChild(wc);

  /* pipeline */
  const pc = card('The pipeline', 'Nine stages. The time box is a pick, and a stage you have not set stays unset rather than guessed.');
  const stages = st.pipe_stages || [];
  const boxes = st.boxes || {};
  const launch = boxes.Launch || {};
  pc.appendChild(el('p', { class: 'note', text: stages.map(function (x) {
    const v = launch[x];
    return x + ': ' + (v == null ? 'not set' : v + ' min');
  }).join(' · ') }));
  const unset = stages.filter(function (x) { return launch[x] == null; });
  pc.appendChild(el('p', { class: 'hint', text: unset.length ? (unset.length + ' stages have no time box. The book gives three; the rest stay empty until you pick one.') : 'Every stage has a time box.' }));
  pc.appendChild(el('h3', { text: 'Pick a time box for a stage' }));
  const stagePick = el('div', { class: 'chips' });
  stages.forEach(function (x) {
    stagePick.appendChild(el('button', { class: 'chip', type: 'button', 'aria-pressed': String(S.stagePick === x),
      onclick: function () { S.stagePick = x; render(); } }, [x + (launch[x] == null ? '' : ' · ' + launch[x] + ' min')]));
  });
  pc.appendChild(stagePick);
  if (S.stagePick) {
    pc.appendChild(el('h3', { text: 'How long ' + S.stagePick + ' takes' }));
    pc.appendChild(chips([15, 30, 45, 60, 90].map(function (v) { return { id: v, label: v + ' min' }; }), launch[S.stagePick], function (v) {
      const next = Object.assign({}, launch);
      next[S.stagePick] = v;
      route('boxes', { Launch: next }).then(function (r) {
        if (!r.ok) { toast('Not saved.'); return; }
        return api('state').then(function (x) { S.state = x; toast('Set.'); render(); });
      });
    }));
  }
  s.appendChild(pc);
  return s;
}

/* ------------------------------------------------------------------ gate */

/* ------------------------------------------------------------------ reading the finished piece
   The window is the only part of Rook that can decode an image or a video, so the measuring
   happens here and the rules stay in the core: this reads numbers off the file and nothing else.
   A frame is downscaled before it is read, so a colour can drift by a point or two; the core
   compares against the kit with that tolerance and never the other way round. */
function measureFrame(img, width, height) {
  /* an unattached video element reports 0 by 0 for width and height, so the size is passed in:
     a frame measured at 1 by 1 is a measurement of nothing that then reads as a pass */
  const nw = Number(width || img.naturalWidth || img.videoWidth || img.width || 0);
  const nh = Number(height || img.naturalHeight || img.videoHeight || img.height || 0);
  if (!(nw > 0) || !(nh > 0)) throw new Error('This frame reported no size, so it cannot be measured.');
  const max = 480;
  const scale = Math.min(1, max / Math.max(nw, nh));
  const w = Math.max(1, Math.round(nw * scale));
  const h = Math.max(1, Math.round(nh * scale));
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  const ctx = c.getContext('2d', { willReadFrequently: true });
  ctx.drawImage(img, 0, 0, w, h);
  const d = ctx.getImageData(0, 0, w, h).data;
  const n = w * h;
  let clip = 0, lum = 0, grad = 0;
  const buckets = new Map();
  for (let i = 0; i < d.length; i += 4) {
    const r = d[i], g = d[i + 1], b = d[i + 2];
    const l = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
    lum += l;
    if (l > 0.98) clip += 1;
    const key = ((r >> 4) << 8) | ((g >> 4) << 4) | (b >> 4);
    const got = buckets.get(key) || { n: 0, r: 0, g: 0, b: 0 };
    got.n += 1; got.r += r; got.g += g; got.b += b;
    buckets.set(key, got);
  }
  for (let y = 0; y < h; y++) {
    for (let x = 1; x < w; x++) {
      const i = (y * w + x) * 4, j = i - 4;
      const l1 = (0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2]) / 255;
      const l0 = (0.2126 * d[j] + 0.7152 * d[j + 1] + 0.0722 * d[j + 2]) / 255;
      grad += Math.abs(l1 - l0);
    }
  }
  const colours = Array.from(buckets.values())
    .sort(function (a, b) { return b.n - a.n; }).slice(0, 4)
    .map(function (v) {
      const hex = '#' + [v.r / v.n, v.g / v.n, v.b / v.n].map(function (x) {
        return Math.round(x).toString(16).padStart(2, '0');
      }).join('').toUpperCase();
      return { hex: hex, share: +(v.n / n).toFixed(3) };
    });
  return { clip_pct: +(100 * clip / n).toFixed(2), mean_lum: +(lum / n).toFixed(3),
    sharpness: +(grad / Math.max(1, n - h)).toFixed(4), colours: colours, read_at: [w, h] };
}

function loadImage(path) {
  return new Promise(function (resolve, reject) {
    const img = new Image();
    img.onload = function () { resolve(img); };
    img.onerror = function () { reject(new Error('The image could not be opened. It may not be an image this machine can read.')); };
    img.src = 'file://' + path.replace(/\\/g, '/');
  });
}

function seekFrame(v, t) {
  return new Promise(function (resolve, reject) {
    const done = function () { v.removeEventListener('seeked', done); resolve(); };
    v.addEventListener('seeked', done);
    v.currentTime = Math.min(Math.max(0, t), Math.max(0, (v.duration || 0) - 0.05));
    setTimeout(function () { v.removeEventListener('seeked', done); resolve(); }, 4000);
  });
}

async function measureFile(path) {
  const isVideo = /\.(mp4|mov|m4v|webm|avi|mkv)$/i.test(String(path || ''));
  if (!isVideo) {
    const img = await loadImage(path);
    const f = measureFrame(img, img.naturalWidth, img.naturalHeight);
    return { kind: 'image', file: { width: img.naturalWidth, height: img.naturalHeight,
      duration_s: null, fps: null }, frames: [f], audio: { has_track: null } };
  }
  const v = document.createElement('video');
  v.preload = 'auto';
  v.muted = true;
  v.src = 'file://' + path.replace(/\\/g, '/');
  await new Promise(function (resolve, reject) {
    v.onloadedmetadata = function () { resolve(); };
    v.onerror = function () { reject(new Error('The video could not be opened. Export it as H.264 MP4 and drop it again.')); };
    setTimeout(function () { reject(new Error('The video did not open in time. Export it as H.264 MP4 and drop it again.')); }, 15000);
  });
  const dur = Number(v.duration) || 0;
  const frames = [];
  const points = [0, dur * 0.15, dur * 0.4, dur * 0.65, Math.max(0, dur - 0.1)];
  for (const t of points) {
    await seekFrame(v, t);
    frames.push(measureFrame(v, v.videoWidth, v.videoHeight));
  }
  let audio = { has_track: null, peak_dbfs: null, rms_dbfs: null, clipped_samples: null };
  try {
    const buf = await (await fetch(v.src)).arrayBuffer();
    const ac = new (window.AudioContext || window.webkitAudioContext)();
    const decoded = await ac.decodeAudioData(buf.slice(0));
    const ch = decoded.getChannelData(0);
    let peak = 0, sum = 0, clipped = 0;
    for (let i = 0; i < ch.length; i++) {
      const a = Math.abs(ch[i]);
      if (a > peak) peak = a;
      if (a >= 0.999) clipped += 1;
      sum += ch[i] * ch[i];
    }
    const db = function (x) { return x > 0 ? +(20 * Math.log10(x)).toFixed(1) : null; };
    audio = { has_track: true, peak_dbfs: db(peak), rms_dbfs: db(Math.sqrt(sum / Math.max(1, ch.length))),
      clipped_samples: clipped };
    ac.close();
  } catch (e) {
    audio = { has_track: null, why: 'The sound could not be decoded from this file.' };
  }
  return { kind: 'video', file: { width: v.videoWidth, height: v.videoHeight, duration_s: dur,
    fps: null }, frames: frames, audio: audio };
}

window.rookMeasure = measureFile;

/* the verdict of a judged piece: what was measured, what is his, what could not be judged, and the
   refusals printed on the screen rather than kept in a report */
function verdictCard(r) {
  const c = card('The verdict on the piece', (r.file_name ? r.file_name + '. ' : '') +
    'Judged as ' + (r.piece_type || '') + (r.platform ? ' on ' + r.platform : '') +
    (r.measured_on ? ', on ' + r.measured_on : '') + '. ' + r.measured + ' of the ' +
    (r.layers || []).length + ' layers were measured; the rest are yours or could not be judged.');
  const head = el('div', { class: 'trow', id: 'verdictState' });
  head.appendChild(el('div', { class: 'role' + (r.passed ? '' : ' bad'), text: r.state }));
  head.appendChild(el('div', { text: r.counts['measured and holds'] + ' measured and holding · ' +
    r.counts['measured and fails'] + ' measured and failing · ' + r.counts['his to settle'] + ' yours · ' +
    r.counts['could not judge'] + ' could not be judged' }));
  c.appendChild(head);
  (r.layers || []).forEach(function (L) {
    if (L.state === 'his to settle' && !L.value) return;      /* the long tail of his calls */
    const row = el('div', { class: 'trow', id: 'verdict-' + L.id });
    row.appendChild(el('div', { class: 'role' + (L.state === 'measured and fails' ? ' bad' : ''), text: L.state }));
    const box = el('div', {});
    box.appendChild(el('div', { text: L.id + ' ' + L.name }));
    if (L.value) box.appendChild(el('div', { class: 'src', text: L.value +
      (L.measured_on ? ' · measured on ' + L.measured_on : '') }));
    if (L.rule) box.appendChild(el('div', { class: 'src', text: L.rule }));
    if (L.source) box.appendChild(el('div', { class: 'src', text: 'Source: ' + L.source }));
    if (L.fix) box.appendChild(el('div', { class: 'src', text: L.fix }));
    if (L.why) box.appendChild(el('div', { class: 'src', text: L.why }));
    row.appendChild(box);
    c.appendChild(row);
  });
  if (S.accent) {
    c.appendChild(el('p', { class: 'hint', id: 'verdictAccent', text: S.accent.used
      ? ('The accent: ' + S.accent.family + ', once, at the closing line. ' + (S.accent.why || ''))
      : ('The accent is not used. ' + (S.accent.why || '')) }));
  }
  const ref = el('div', { id: 'verdictRefuses' });
  ref.appendChild(el('h3', { text: 'What this verdict does not say' }));
  (r.refuses || []).forEach(function (t) { ref.appendChild(el('p', { class: 'hint', text: t })); });
  c.appendChild(ref);
  return c;
}

async function runJudge() {
  const path = val('gatePath');
  S.judgeError = '';
  if (!path) { S.judgeError = 'Choose the piece first.'; S.pieceJudge = null; render(); return; }
  toast('Reading the piece…');
  let facts;
  try {
    facts = await measureFile(path);
  } catch (e) {
    /* the verdict on the last file must not sit under the error as if it were this file's */
    S.pieceJudge = null;
    S.judgeError = String((e && e.message) || e);
    render();
    return;
  }
  const r = await route('judge-piece', { file_path: String(path), file_name: String(path).split(/[\\/]/).pop(),
    piece_type: S.layerType || 'design post',
    platform: S.platform || '', facts: facts,
    words: { on_screen: val('gateWords'), caption: val('gateCaption') } });
  if (r && r.ok === false) {
    /* a refusal is about this file, so the last file's verdict must not stay on screen under it */
    S.pieceJudge = null;
    S.judgeError = r.why || 'The piece could not be judged.';
    render();
    return;
  }
  S.pieceJudge = r;
  /* the accent is asked for where the piece is assembled: one use, at the closing line, or none */
  try { S.accent = await route('accent', { words: val('gateWords') || val('gateCaption') }); } catch (e) { S.accent = null; }
  render();
}

function screenGate() {
  const st = S.state || {};
  const s = el('div', { class: 'screen' });
  s.appendChild(el('h1', { text: 'The gate' }));
  s.appendChild(el('p', { class: 'sub', text: 'Before it goes out. Give it the file or paste the copy; it checks what it can see and says what it could not check.' }));
  add(s, organLine('hand'));
  const c = card('Check a piece', 'A hashtag, a link on the surface, a banned word, the tagline not word for word: each is named by its rule number.');
  const fileRow = el('div', { class: 'row' }, [
    el('button', { class: 'btn ghost', type: 'button', onclick: async function () {
      const r = await window.rook.pickFile();
      if (!r.ok) return;
      document.getElementById('gatePath').value = r.path;
    } }, ['Choose a file']),
    el('span', { class: 'note', id: 'gateChosen', text: 'no file chosen' })
  ]);
  c.appendChild(fileRow);
  c.appendChild(field('Or the path', txt('gatePath', 'C:\\…')));
  const ta = el('textarea', { id: 'gateText', dir: 'auto', rows: '4', placeholder: 'or paste the copy' });
  ta.style.cssText = 'width:100%;padding:11px 12px;border:1px solid var(--line);border-radius:10px;font:inherit;background:#fff';
  c.appendChild(el('h3', { text: 'Or the copy' }));
  c.appendChild(ta);
  /* his answer travels with the check on this path too, or the gate re-decides the same line */
  const runGate = async function (ask) {
    if (ask) S.gateAsk = ask;
    const r = await route('gate', { path: val('gatePath'), text: val('gateText'), platform: S.platform,
      format: S.piece.shape, ask: S.gateAsk || '' });
    S.gate = r;
    render();
  };
  c.appendChild(el('button', { class: 'big-btn', type: 'button', onclick: function () { return runGate(); } }, ['Check it']));
  /* the finished piece: the file is measured here and judged by the type's own table */
  c.appendChild(el('h3', { text: 'The words, if you want them judged' }));
  c.appendChild(el('p', { class: 'hint', text: 'Rook cannot read words off a picture. Paste them and they are measured; leave them out and the layers that need them say so instead of passing.' }));
  const wOn = el('textarea', { id: 'gateWords', dir: 'auto', rows: '2', placeholder: 'the words on screen' });
  const wCap = el('textarea', { id: 'gateCaption', dir: 'auto', rows: '2', placeholder: 'the caption' });
  [wOn, wCap].forEach(function (t) {
    t.style.cssText = 'width:100%;padding:11px 12px;border:1px solid var(--line);border-radius:10px;font:inherit;background:#fff;margin:6px 0';
    c.appendChild(t);
  });
  c.appendChild(el('button', { class: 'big-btn', type: 'button', id: 'judgePiece', onclick: function () { return runJudge(); } },
    ['Judge the piece']));
  if (S.judgeError) c.appendChild(el('p', { class: 'hint bad', id: 'judgeError', text: S.judgeError }));
  if (S.pieceJudge && S.pieceJudge.ok) c.appendChild(verdictCard(S.pieceJudge));
  if (S.gate) {
    const g = S.gate;
    const box = el('div', { style: 'margin-top:14px' });
    if (g.ok === false && g.why) box.appendChild(el('p', { class: 'hint bad', text: g.why }));
    if (g.head) box.appendChild(el('p', { class: 'hint', text: g.head }));
    /* the stamp: when it was judged, under which rules, and who decided the closing question */
    if (S.stamp) {
      const st2 = S.stamp;
      box.appendChild(el('p', { class: 'note', id: 'gateStamp', text: 'Judged ' + (st2.at || '') +
        (st2.rules ? (' under rules ' + st2.rules) : '') + '. The closing question: ' +
        (st2.ask_decided_by === 'you'
          ? ('you decided it reads as ' + (st2.ask_verdict === 'ask' ? 'an ask' : 'a rhetorical question') + ', and that is on the record with the line.')
          : (st2.ask_decided_by === 'the rule' ? ('the rule read it as ' + (st2.ask_verdict || '') + '.')
             : 'nothing was decided about it.')) +
        (st2.state === 'open question'
          ? (' One question is still open on it («' + (st2.open_line || '') + '»), so this is not a pass.')
          : (st2.state === 'waiting on him'
             ? (' Waiting on you: ' + (st2.open_line || '') + '. The money is your decision, so this is not a pass yet.')
             : (st2.state === 'unavailable'
                ? (' Unavailable: ' + (st2.open_line || '') + '. ' + (st2.unavailable_why || ''))
                : (st2.passed ? ' Nothing outside the rules it could read.' : '')))) }));
    }
    const label = { outside: 'outside the rules', you: 'yours to confirm', 'could not': 'could not check', ok: 'passes' };
    const order = { outside: 0, 'could not': 1, you: 2, ok: 3 };
    /* 0 is a rank, not a missing value: read it with a lookup, not with || */
    const rank = function (v) { return Object.prototype.hasOwnProperty.call(order, v) ? order[v] : 9; };
    gateRows(g).slice().sort(function (a, b) { return rank(a.verdict) - rank(b.verdict); })
      .forEach(function (row) {
        box.appendChild(el('div', { class: 'trow' }, [
          el('div', { class: 'role ' + (row.verdict === 'outside' ? 'bad' : ''), text: label[row.verdict] || row.verdict }),
          el('div', {}, [
            el('div', { text: row.check || '' }),
            el('div', { class: 'src', text: (row.found || '') + (row.source ? (' · ' + row.source) : '') }),
            row.fix ? el('div', { class: 'src', text: row.fix }) : null,
            (row.verdict === 'could not' && /your reading of the last line/.test(row.found || ''))
              ? el('div', { class: 'row', style: 'margin-top:8px' }, [
                  el('button', { class: 'btn ghost', type: 'button', id: 'gateAskIsAsk', onclick: function () { return runGate('ask'); } },
                    ['It asks the reader for something']),
                  el('button', { class: 'btn ghost', type: 'button', id: 'gateAskIsRhet', onclick: function () { return runGate('rhetorical'); } },
                    ['It asserts something'])
                ])
              : null
          ])
        ]));
      });
    c.appendChild(box);
  }
  s.appendChild(c);

  /* the reply block */
  const rb = st.reply_block || {};
  const rc = card('The reply block', rb.why || 'After each publish slot, a short fixed period at the keyboard.');
  rc.appendChild(el('p', { class: 'hint', text: rb.quote || '' }));
  rc.appendChild(el('h3', { text: 'How long you stay' }));
  const mins = rb.minutes || null;
  rc.appendChild(chips([5, 10, 15, 20, 30].map(function (m) { return { id: m, label: m + ' min' }; }), mins, function (id) {
    route('reply-block', { minutes: id }).then(function (r) {
      if (!r.ok) { toast(r.message || 'Not saved.'); return; }
      return api('state').then(function (x) { S.state = x; render(); });
    });
  }));
  rc.appendChild(el('p', { class: 'note', text: 'Today: ' + (rb.today || 0) + ' block' + ((rb.today || 0) === 1 ? '' : 's') +
    ' · ' + (rb.published_today || 0) + ' published today' }));
  rc.appendChild(el('button', { class: 'btn', type: 'button', style: 'margin-top:10px', onclick: async function () {
    const r = await route('reply-block', { done: true });
    if (!r.ok) { toast(r.message || 'Not recorded.'); return; }
    S.state = await api('state'); toast('Recorded.'); render();
  } }, ['I did the reply block']));
  s.appendChild(rc);
  return s;
}

/* ------------------------------------------------------------------ record (shelf, memory, brand) */

/* the material bank: his fonts, marks, photographs, clips, music and templates. An item is usable
   in a piece only with a licence, the day it was read or granted, and where it came from; the card
   shows what each one is missing rather than hiding it. */
function bankCard() {
  const c = card('The material bank', 'Every item with a licence, a date and where it came from. Nothing is usable in a piece without those three. A file from here is refused at the piece gate until those three are written, and the refusal names what is missing.');
  if (!S.bank) {
    /* no count is printed before the list is in: "0 items" over a bank he has filled is the same lie
       in a quieter voice */
    c.appendChild(loadingLine('the bank', 'bank'));
    return c;
  }
  const b = S.bank;
  c.appendChild(el('div', { class: 'row' }, [
    txt('bankQ', 'search the bank'),
    el('button', { class: 'btn', type: 'button', id: 'bankSearch', onclick: function () { return loadBank(val('bankQ')); } }, ['Search']),
    el('button', { class: 'btn ghost', type: 'button', id: 'bankScan', onclick: function () { return scanBank(); } }, ['Scan the kit folder'])
  ]));
  c.appendChild(el('p', { class: 'hint', id: 'bankCount', text: (b.count || 0) + ' items, ' +
    (b.usable || 0) + ' usable. ' + ((b.count || 0) - (b.usable || 0)) + ' kept and not usable yet.' }));
  (b.items || []).forEach(function (it) {
    const row = el('div', { class: 'trow', id: 'bank-' + it.id });
    row.appendChild(el('div', { class: 'role' + (it.usable ? '' : ' bad'), text: it.usable ? 'usable' : 'not usable' }));
    const box = el('div', {});
    box.appendChild(el('div', { text: it.name + ' · ' + (it.kind || 'no kind') }));
    box.appendChild(el('div', { class: 'src', text: (it.licence || 'no licence') + ' · ' +
      (it.date || 'no date') + ' · ' + (it.from || 'no source') }));
    if ((it.missing || []).length) {
      box.appendChild(el('div', { class: 'src', text: 'missing: ' + it.missing.join(', ') }));
      box.appendChild(el('div', { class: 'src', id: 'bankRefused-' + it.id,
        text: 'The piece gate refuses this file until those are written.' }));
    }
    if (it.path) box.appendChild(el('div', { class: 'src', text: it.path }));
    box.appendChild(el('div', { class: 'row' }, [
      el('button', { class: 'btn ghost', type: 'button', onclick: function () { return fillBankForm(it); } }, ['Fill it in'])
    ]));
    row.appendChild(box);
    c.appendChild(row);
  });
  /* one form, used to add and to fill in what the kit scan found */
  const f = el('div', { id: 'bankForm' });
  f.appendChild(el('h3', { text: S.bankEdit ? ('Filling in ' + S.bankEdit.name) : 'Add an item' }));
  f.appendChild(field('The name', txt('bkName', 'Cairo 700')));
  const ks = el('select', { id: 'bkKind' });
  ['font', 'mark', 'photo', 'clip', 'music', 'template', 'other'].forEach(function (k) {
    ks.appendChild(el('option', { value: k, text: k }));
  });
  f.appendChild(field('What it is', ks));
  f.appendChild(field('The licence', txt('bkLicence', 'SIL Open Font License 1.1')));
  f.appendChild(field('The day it was read or granted', dateIn('bkDate')));
  f.appendChild(field('Where it came from', txt('bkFrom', 'fonts.google.com, or the invoice number')));
  f.appendChild(el('div', { class: 'row' }, [
    el('button', { class: 'btn ghost', type: 'button', onclick: async function () {
      const r = await window.rook.pickFile();
      if (r.ok) document.getElementById('bkPath').value = r.path;
    } }, ['Choose the file']),
    txt('bkPath', 'or the path')
  ]));
  f.appendChild(el('button', { class: 'btn', type: 'button', id: 'bkSave', onclick: function () { return saveBankItem(); } },
    [S.bankEdit ? 'Save the fields' : 'Add it to the bank']));
  c.appendChild(f);
  return c;
}

async function loadBank(q) {
  S.bank = await route('bank', { action: 'list', q: q || '' });
  render();
}

async function scanBank() {
  const r = await route('bank', { action: 'scan' });
  S.bank = await route('bank', { action: 'list' });
  toast(r.added ? (r.added + ' found in the kit folder, none of them usable until the licence is written.') :
    'Nothing new in the kit folder.');
  render();
}

function fillBankForm(it) {
  S.bankEdit = it;
  render();
  const set = function (id, v) { const n = document.getElementById(id); if (n) n.value = v || ''; };
  set('bkName', it.name); set('bkKind', it.kind); set('bkLicence', it.licence);
  set('bkDate', it.date); set('bkFrom', it.from); set('bkPath', it.path);
}

async function saveBankItem() {
  const payload = { action: S.bankEdit ? 'update' : 'add', id: S.bankEdit ? S.bankEdit.id : '',
    name: val('bkName'), kind: val('bkKind'), licence: val('bkLicence'), date: val('bkDate'),
    from: val('bkFrom'), path: val('bkPath') };
  const r = await route('bank', payload);
  if (r && r.ok === false) { toast(r.message || 'That item was not saved.'); return; }
  S.bankEdit = null;
  S.bank = await route('bank', { action: 'list' });
  toast(r.item && r.item.usable ? 'Saved, and usable in a piece.' : 'Saved. It is still missing something before a piece may use it.');
  render();
}

/* the words bank: his own phrases. The rules are on the card, not buried: an internal line is
   never client copy, an unverified one is never a hook, and where he has no phrase the tool says
   so and offers nothing. */
function phrasesCard() {
  const c = card('The words bank', 'The phrases he actually uses, each with its source and the day it was read. The tool picks from these and never invents one.');
  if (!S.phrases) {
    /* not loaded is an answer; still loading is not. The red line is for the answer. */
    c.appendChild(loadingLine('the words bank', 'phrases'));
    return c;
  }
  const b = S.phrases;
  if (!b.loaded) {
    c.appendChild(el('p', { class: 'hint bad', id: 'phrasesEmpty',
      text: b.why || 'The words bank has not been loaded yet.' }));
    return c;
  }
  const k = b.counts || {};
  c.appendChild(el('p', { class: 'hint', id: 'phrasesCount', text: (k.total || 0) + ' phrases · ' +
    (k.unverified || 0) + ' quoted second-hand · ' + (k.msa || 0) + ' MSA, his reference for what not ' +
    'to write · ' + (k.internal || 0) + ' internal, never client copy · ' + (k.unsure || 0) +
    ' need his eye · ' + (k.empty_slots || 0) + ' concepts he has no phrase for' }));
  c.appendChild(el('div', { class: 'row' }, [
    txt('phQ', 'search his words'),
    el('button', { class: 'btn', type: 'button', id: 'phSearch', onclick: function () { return loadPhrases(val('phQ')); } }, ['Search'])
  ]));
  (b.rules || []).forEach(function (r) { c.appendChild(el('p', { class: 'src', text: '· ' + r })); });
  const rows = (b.rows || []).slice(0, 40);
  rows.forEach(function (r) {
    const bad = r.check === 'unverified' || r.publish === 'internal' || r.register === 'MSA';
    const row = el('div', { class: 'trow', id: 'ph-' + r.id });
    row.appendChild(el('div', { class: 'role' + (bad ? ' bad' : ''), text: r.check === 'unverified' ? 'unverified'
      : r.publish === 'internal' ? 'internal' : r.register === 'MSA' ? 'MSA' : (r.publish || 'safe') }));
    const box = el('div', {});
    box.appendChild(el('div', { dir: 'rtl', text: r.phrase }));
    box.appendChild(el('div', { class: 'src', text: (r.use || []).join(', ') + ' · ' + r.pillar +
      ' · ' + r.source + ' · read ' + r.read_date }));
    row.appendChild(box);
    c.appendChild(row);
  });
  if ((b.counts || {}).shown > rows.length) {
    c.appendChild(el('p', { class: 'hint', text: 'Showing ' + rows.length + ' of ' + b.counts.shown + '. Search to narrow it.' }));
  }
  const o = S.phrasesOffer;
  if (o) {
    const box = el('div', { id: 'phrasesOffer' });
    box.appendChild(el('h3', { text: 'What the bank offers for ' + (o.use || 'a hook') }));
    if (o.empty) {
      box.appendChild(el('p', { class: 'hint bad', text: o.empty + '. ' + (o.why || '') }));
    }
    (o.offers || []).slice(0, 8).forEach(function (r) {
      box.appendChild(el('div', { class: 'trow' }, [
        el('div', { class: 'role', text: 'offered' }),
        el('div', {}, [el('div', { dir: 'rtl', text: r.phrase }),
          el('div', { class: 'src', text: r.source + ' · read ' + r.read_date })])]));
    });
    (o.refused || []).slice(0, 6).forEach(function (r) {
      box.appendChild(el('div', { class: 'trow' }, [
        el('div', { class: 'role bad', text: 'refused' }),
        el('div', {}, [el('div', { dir: 'rtl', text: r.phrase }), el('div', { class: 'src', text: r.why })])]));
    });
    c.appendChild(box);
  }
  return c;
}

async function loadPhrases(q) {
  S.phrases = await route('phrases', { action: 'search', q: q || '' });
  render();
}

async function offerPhrases(use, purpose) {
  S.phrasesOffer = await route('phrases', { action: 'offers', use: use, purpose: purpose || 'hook',
    pillar: (S.state && S.state.assignment && S.state.assignment.pillar) || '' });
  render();
}

function screenRecord() {
  const st = S.state || {};
  const s = el('div', { class: 'screen' });
  s.appendChild(el('h1', { text: 'The record' }));
  s.appendChild(el('p', { class: 'sub', text: 'What Rook remembers, what it checks before it states a number, and the brand rules it reads.' }));
  add(s, organLine('memory'));

  s.appendChild(bankCard());
  s.appendChild(phrasesCard());
  if (!S.state) {
    /* the shelf and the memory are read out of the record: with no record yet, saying "nothing on the
       shelf" would be a claim about his data that has not been read */
    s.appendChild(card('The record', '', [loadingLine('your record', 'record')]));
    return s;
  }
  const sh = st.shelf || {};
  const sc = card('The shelf', sh.note || 'What Rook checks before it states a number.');
  const entries = sh.entries || [];
  if (!entries.length) sc.appendChild(el('p', { class: 'hint', text: 'Nothing on the shelf yet. Add the source you would show if someone asked where a number came from.' }));
  entries.slice(-8).reverse().forEach(function (e) {
    sc.appendChild(el('div', { class: 'trow' }, [
      el('div', { class: 'role', text: e.date || '' }),
      el('div', {}, [el('div', { text: e.title || '' }), el('div', { class: 'src', text: (e.url || '') + ' · ' + (e.claim || '') })])
    ]));
  });
  sc.appendChild(el('h3', { text: 'Add a source' }));
  sc.appendChild(field('What it is', txt('shTitle', 'the page or the study')));
  sc.appendChild(field('Where it is', txt('shUrl', 'https://…')));
  sc.appendChild(field('The quote', txt('shQuote', 'word for word')));
  sc.appendChild(field('What you take from it', txt('shClaim', 'the number or the claim')));
  sc.appendChild(field('How it would be wrong', txt('shTest', 'what would falsify it')));
  sc.appendChild(el('button', { class: 'btn', type: 'button', style: 'margin-top:10px', onclick: async function () {
    const r = await route('shelf', { title: val('shTitle'), url: val('shUrl'), quote: val('shQuote'),
      claim: val('shClaim'), test: val('shTest'), date: new Date().toISOString().slice(0, 10) });
    if (!r.ok) { toast((r.messages || [r.message || 'Not added.'])[0]); return; }
    S.state = await api('state'); toast('On the shelf.'); render();
  } }, ['Put it on the shelf']));
  s.appendChild(sc);

  const mem = st.memory || {};
  const mc = card('What it remembers', mem.note || 'From your own record. It says when the record is too thin to call something a pattern.');
  (mem.lines || []).forEach(function (l) {
    mc.appendChild(el('div', { class: 'trow' }, [el('div', { class: 'role', text: l.kind || '' }), el('div', { text: l.text || '' })]));
  });
  if (!(mem.lines || []).length) mc.appendChild(el('p', { class: 'hint', text: 'Nothing yet. ' + (mem.thin ? 'The record is too thin to call anything a pattern.' : '') }));
  s.appendChild(mc);

  /* the kit is one folder, and this is the one place in the window that writes it. The aims are read
     from the brand, so a window that cannot load a folder can answer the four questions and never
     start a post: the folder he picks here is what the piece screen's aim list is generated from. */
  const bk = S.brandKit || {};
  const kc = card('The brand kit', 'One folder with brand.json in it. The aims and the prompts are read from the brand in that folder.');
  kc.appendChild(el('p', { class: 'hint', id: 'brandKitNow', text: (bk.ok && bk.folder)
    ? ('Loaded from ' + bk.folder)
    : 'No brand folder is loaded yet, so there are no aims to pick from.' }));
  const kitInput = el('input', { type: 'text', id: 'brandKitPath',
                                 placeholder: 'the folder that has brand.json in it' });
  kitInput.value = bk.folder || '';
  kc.appendChild(field('The folder', kitInput));
  const kitRow = el('div', { style: 'display:flex;gap:8px;margin-top:10px;flex-wrap:wrap' });
  kitRow.appendChild(el('button', { class: 'btn ghost', type: 'button', id: 'brandKitPick',
    onclick: async function () {
      const dir = await window.rook.pickFolder();
      if (!dir || !dir.ok) return;
      const f = document.getElementById('brandKitPath');
      if (f) f.value = dir.path;
    } }, ['Choose a folder']));
  kitRow.appendChild(el('button', { class: 'btn', type: 'button', id: 'brandKitLoad',
    onclick: function () {
      const f = document.getElementById('brandKitPath');
      return loadKitFolder(f ? String(f.value || '').trim() : '');
    } }, ['Load this folder']));
  kc.appendChild(kitRow);
  if ((bk.summary || []).length) {
    kc.appendChild(el('p', { class: 'note', id: 'brandKitSummary', text: (bk.summary || []).join(' · ') }));
  }
  s.appendChild(kc);

  const b = st.brand || {};
  const bc = card('The brand rules', 'Read from brand.json, not retyped. The gate and the audit read the same file.');
  bc.appendChild(el('p', { class: 'hint', text: 'brand.json ' + (b.version || '?') + ' · imported ' + (b.imported_at || '?') + ' · source ' + (b.source_sha || '?') }));
  if (b.counts) bc.appendChild(el('p', { class: 'note', text: (b.counts.locked || 0) + ' locked · ' + (b.counts.guided || 0) + ' guided · ' + (b.counts.free || 0) + ' free' }));
  if (b.tagline) {
    bc.appendChild(el('h3', { text: 'The tagline, word for word' }));
    bc.appendChild(el('p', { dir: 'rtl', style: 'font-family:Cairo,sans-serif;font-size:17px;margin:4px 0', text: b.tagline.text || b.tagline }));
  }
  if (b.palette && b.palette.length) {
    bc.appendChild(el('h3', { text: 'The palette it calls by name' }));
    bc.appendChild(el('p', { class: 'note', text: b.palette.map(function (p) { return p.id + ' ' + p.hex; }).join(' · ') }));
    /* the two things the file holds that these screens do not read yet, said rather than filled in */
    bc.appendChild(el('p', { class: 'note', id: 'brandKeysNote', text: 'The colour rules sit under the keys "colors" and "color_rules" in brand.json. The hexes above are the ones the file names, and the gate does read one rule from them: color_rules.max_colors, the most colours one surface may carry. The rest of those keys these screens do not read yet.' }));
    /* the mark is a file now: sallam, the direction he chose. Each file is read from the path
       brand.json names, so a path that does not exist is said here rather than drawn over. */
    const mk = b.mark || {};
    bc.appendChild(el('h3', { text: 'The mark: sallam, the ladder he chose' }));
    const mfiles = el('div', { id: 'brandMarkFiles' });
    ((mk.files) || []).forEach(function (f) {
      const what = f.key === 'mark' ? 'the mark' : (f.key === 'mono' ? 'mono, for dark grounds and print'
        : (f.key === 'lockup_rtl' ? 'lockup, Arabic, mark on the right' : 'lockup, Latin, mark on the left'));
      const said = f.exists
        ? (what + ' \u00b7 ' + f.path + ' \u00b7 ' + f.bytes + ' bytes' +
           (f.same_geometry === true ? ' \u00b7 the same geometry brand.json carries' : '') +
           (f.same_geometry === false ? ' \u00b7 NOT the geometry brand.json carries' : ''))
        : (what + ' \u00b7 ' + (f.why || 'missing'));
      mfiles.appendChild(el('div', { class: 'trow' }, [
        el('div', { class: 'role' + (f.exists ? '' : ' bad'), text: f.exists ? 'here' : 'missing' }),
        el('div', { text: said })
      ]));
    });
    bc.appendChild(mfiles);
    if ((mk.colors_not_in_palette || []).length) {
      bc.appendChild(el('p', { class: 'note bad', id: 'brandMarkColours', text:
        'The mark files carry ' + mk.colors_not_in_palette.join(' and ') + ', and the kit names ' +
        (mk.palette || []).join(' \u00b7 ') + '. One of the two is out of step, and Rook will not pick which.' }));
    }
    bc.appendChild(el('p', { class: 'note', id: 'brandLogoNote', text: (mk.ok
      ? 'All four files are in the app folder and are read from the paths brand.json names. Rook draws none of them and substitutes no font: the Arabic name inside a lockup is drawn as paths in the file.'
      : ('The mark is not where brand.json says: ' + ((mk.missing || []).join(', ')) + '. Rook does not draw one and does not substitute a file.')) +
      (mk.min_px ? (' Smallest size ' + mk.min_px + 'px on the drawn mark itself.') : '') +
      (mk.clear_space ? (' Clear space: ' + mk.clear_space) : '') }));
  }
  if ((b.locked || []).length) {
    const d = el('details', { class: 'trace' }, [el('summary', { text: 'The locked rules (' + b.locked.length + ')' })]);
    b.locked.forEach(function (r) { d.appendChild(el('div', { class: 'trow' }, [el('div', { class: 'role', text: r.id || '' }), el('div', { text: r.text || r.rule || '' })])); });
    bc.appendChild(d);
  }
  s.appendChild(bc);

  const cc = card('What is fixed and what is free', 'The flexibility is governed, not vague: these lines come from brand.json and the pillars file, and nothing here is a rule of mine.');
  const fixed = [];
  (b.locked || []).forEach(function (r) { fixed.push([r.id || '', r.text || '']); });
  if (b.tagline) fixed.push(['tagline', String(b.tagline.text || b.tagline)]);
  if ((b.palette || []).length) fixed.push(['palette', b.palette.map(function (p) { return p.id; }).join(', ')]);
  ((b.banned || {}).words || []).forEach(function (w) { fixed.push(['banned', w]); });
  fixed.forEach(function (row) {
    cc.appendChild(el('div', { class: 'trow' }, [
      el('div', { class: 'role', text: 'fixed · ' + row[0] }),
      el('div', { text: row[1] })
    ]));
  });
  const freeBits = ['which topic from the list', 'which shape (post, story, reel, report)', 'which platform',
                    'the day you publish', 'the words you write'];
  freeBits.forEach(function (x) {
    cc.appendChild(el('div', { class: 'trow' }, [el('div', { class: 'role', text: 'free' }), el('div', { text: x })]));
  });
  s.appendChild(cc);
  return s;
}

/* ------------------------------------------------------------------ review (weekly + export) */

/* what Rook has learned. Short on purpose: what changed, why, and what proved it. It changes its
   rules, its layers and its prompts, never its own code, and nothing is adopted without a check run
   on his past work. */
function growthCard() {
  const g = S.growth;
  const c = card('What Rook has learned', 'It changes its rules, its layers and its prompts, never its own code. A change stands only after its check has been run on your past work.');
  if (!g) {
    c.appendChild(el('p', { class: 'hint', text: 'Reading the log…' }));
    return c;
  }
  c.appendChild(el('p', { class: 'hint', id: 'growthState', text: (g.total || 0) + ' proposals on record · ' +
    ((g.counts || {}).adopted || 0) + ' adopted · ' + ((g.counts || {}).proposed || 0) + ' waiting on proof · ' +
    ((g.counts || {})['sent back'] || 0) + ' sent back by their own check' }));
  c.appendChild(el('div', { class: 'row' }, [
    el('button', { class: 'btn', type: 'button', id: 'growthPropose', onclick: function () { return proposeGrowth(); } },
      ['Look for what to change'])
  ]));
  (g.changes || []).forEach(function (ch) {
    const row = el('div', { class: 'trow', id: 'growth-' + ch.id });
    row.appendChild(el('div', { class: 'role' + (ch.state === 'adopted' ? '' : ' bad'), text: ch.state }));
    const box = el('div', {});
    box.appendChild(el('div', { text: ch.what }));
    box.appendChild(el('div', { class: 'src', text: 'Why: ' + ch.why }));
    const ev = ch.evidence || {};
    box.appendChild(el('div', { class: 'src', text: 'From: ' + (ev.kind || '') + ' · ' + (ev.said || '') +
      (ev.count ? ' · ' + ev.count + ' time' + (ev.count === 1 ? '' : 's') : '') + (ev.where ? ' · ' + ev.where : '') }));
    box.appendChild(el('div', { class: 'src', text: 'What would prove it: ' + (ch.proof || '') }));
    if (ch.proved) {
      box.appendChild(el('div', { class: 'src', text: (ch.proved.passed ? 'Proved' : 'Sent back') + ' at ' +
        String(ch.proved.at || '').replace('T', ' ').slice(0, 16) + (ch.proved.note ? ' · ' + ch.proved.note : '') }));
    }
    row.appendChild(box);
    c.appendChild(row);
  });
  if (!(g.changes || []).length) {
    c.appendChild(el('p', { class: 'hint', id: 'growthEmpty', text: 'Nothing to change yet. It has no gaps and no notes to act on, and it does not invent work for itself.' }));
  }
  return c;
}

async function loadGrowth() {
  S.growth = await route('growth', { action: 'state' });
  render();
}

async function proposeGrowth() {
  const r = await route('growth', { action: 'propose' });
  S.growth = r.state || await route('growth', { action: 'state' });
  toast((r.made || []).length ? ((r.made || []).length + ' proposal(s) from its own evidence.') : 'Nothing new to propose.');
  render();
}

function screenReview() {
  const s = el('div', { class: 'screen' });
  s.appendChild(el('h1', { text: 'The week' }));
  s.appendChild(el('p', { class: 'sub', text: 'How the numbers moved, and where the tool was wrong. One page.' }));
  add(s, organLine('memory'));
  const w = S.weekly || {};
  const c = card('Seven days', 'Counted from your own record, not from a feeling.');
  if (!S.weekly) {
    c.appendChild(el('button', { class: 'big-btn', type: 'button', onclick: async function () {
      S.weekly = await api('weekly'); render();
    } }, ['Read the week']));
  } else {
    [['Pieces published', w.pieces], ['Readings taken', w.readings], ['Piece readings', w.piece_readings],
     ['Decisions given', w.decisions], ['Decisions answered', w.answers],
     ['It worked', w.worked], ['It did not work', w.did_not], ['I could not tell', w.cannot_tell],
     ['I did not do it', w.did_not_do]].forEach(function (row) {
      c.appendChild(el('div', { class: 'trow' }, [
        el('div', { class: 'role', text: row[0] }),
        el('div', { text: row[1] == null ? 'not counted' : String(row[1]) })
      ]));
    });
    const states = w.states || {};
    if (Object.keys(states).length) {
      c.appendChild(el('h3', { text: 'What the judgment said this week' }));
      Object.keys(states).forEach(function (k) {
        c.appendChild(el('div', { class: 'trow' }, [el('div', { class: 'role', text: k }), el('div', { text: String(states[k]) })]));
      });
    }
    c.appendChild(el('p', { class: 'hint', text: w.note || '' }));
    c.appendChild(el('button', { class: 'btn ghost', type: 'button', onclick: async function () {
      S.weekly = await api('weekly'); render();
    } }, ['Read it again']));
  }
  s.appendChild(c);

  const ex = card('Export everything', 'One file you can open outside Rook and hand to a person. Nothing is sent anywhere.');
  ex.appendChild(el('p', { class: 'note', text: 'Writes two files to the folder you pick: the whole record as JSON, and a plain summary.' }));
  ex.appendChild(el('button', { class: 'btn', type: 'button', onclick: async function () {
    const dir = await window.rook.pickFolder();
    if (!dir.ok) return;
    const r = await api('export', { folder: dir.path });
    if (!r.ok) { toast(r.error || 'The export failed.'); return; }
    toast('Written: ' + r.events + ' events.');
    S.exported = r;
  } }, ['Choose a folder and export']));
  if (S.exported) {
    ex.appendChild(el('p', { class: 'note', text: 'JSON: ' + S.exported.json }));
    ex.appendChild(el('p', { class: 'note', text: 'Summary: ' + S.exported.summary }));
  }
  s.appendChild(ex);
  s.appendChild(growthCard());
  return s;
}

/* ------------------------------------------------------------------ setup (platforms, notification, self-check, update) */

async function loadReminder() {
  try { S.reminder = await window.rook.reminder.get(); } catch (e) { S.reminder = {}; }
  try { S.connections = (await window.rook.connection.list()).connections || []; } catch (e) { S.connections = []; }
}

async function saveReminder() {
  const r = await window.rook.reminder.set({ at: val('remAt'), text: val('remText'), on: (S.remOn !== false) });
  if (r && r.ok === false) { toast(r.why || 'That time could not be saved.'); return; }
  S.reminder = r;
  render();
}

async function clearReminderLine() {
  /* clearing is its own act: the empty Save keeps his line, so emptying the box is not the way to
     remove it, and a rule he cannot undo is a trap */
  const r = await window.rook.reminder.set({ text: '', clear_text: true });
  S.reminder = r;
  render();
  toast('The line is cleared. The reminder keeps its time and sends its default line until you write one.');
}

async function sendReminderNow() {
  const r = await window.rook.reminder.now();
  S.reminder = r;
  render();
  const last = (r && r.last) || {};
  toast(last.ok ? 'The system showed it.' : ('The system did not show it: ' + (last.why || 'no reason recorded')));
}

function screenSetup() {
  const st = S.state || {};
  const s = el('div', { class: 'screen' });
  if (!S.state) {
    s.appendChild(el('h1', { text: 'Setup' }));
    s.appendChild(card('Setup', '', [loadingLine('your record', 'setup')]));
    return s;
  }
  s.appendChild(el('h1', { text: 'Setup' }));
  s.appendChild(el('p', { class: 'sub', text: 'The accounts you open, the reminder, the checks, and the update.' }));
  add(s, organLine('arteries'));

  /* the connection: one place where he pastes a key once. The key is kept in the machine's own secret
     store, and once it is saved it is never shown again: the screen says it is there, not what it is. */
  const connCard = card('The connection', 'Where the chain gets its words. One key, pasted once, kept on this '
    + 'machine only: never in the code, never in a log, and not shown again after it is saved.');
  const list = S.connections || [];
  const pick = el('select', { id: 'connPick' });
  pick.appendChild(el('option', { value: '', text: list.length ? 'pick one' : 'no connection yet' }));
  list.forEach(function (c) {
    pick.appendChild(el('option', { value: c.name, text: c.name + ' · ' + (c.model || 'no model') }));
  });
  pick.value = S.connName || '';
  pick.onchange = function () { S.connName = pick.value; };
  connCard.appendChild(field('Saved', pick));
  const nm = el('input', { type: 'text', id: 'connName', placeholder: 'a name, for you: arena' });
  nm.value = S.connName || '';
  connCard.appendChild(field('Name', nm));
  const prov = el('select', { id: 'connProvider' });
  [['arena', 'Arena'], ['openai', 'OpenAI'], ['anthropic', 'Anthropic'], ['other', 'Another provider that speaks the same shape']]
    .forEach(function (x) { prov.appendChild(el('option', { value: x[0], text: x[1] })); });
  prov.value = S.connProvider || 'arena';
  const bases = { arena: 'https://api.arena.ai/v1', openai: 'https://api.openai.com/v1',
                  anthropic: 'https://api.anthropic.com/v1', other: '' };
  const base = el('input', { type: 'text', id: 'connBase', placeholder: 'https://…/v1' });
  base.value = bases[prov.value] || '';
  prov.onchange = function () {
    base.value = bases[prov.value] || '';
    if (prov.value === 'arena') mdl.value = 'arena-auto';
    else if (mdl.value === 'arena-auto') mdl.value = '';
  };
  connCard.appendChild(field('Provider', prov));
  connCard.appendChild(field('Base URL', base));
  /* the model id is the one field a connection cannot work without, so Arena fills it rather than
     hinting at it in grey: a placeholder he never replaced is how a saved connection came to have
     no model at all */
  const mdl = el('input', { type: 'text', id: 'connModel', placeholder: '(required)' });
  mdl.value = S.connModel || (prov.value === 'arena' ? 'arena-auto' : '');
  connCard.appendChild(field('Model', mdl));
  const ky = el('input', { type: 'password', id: 'connKey', autocomplete: 'off',
                           placeholder: 'paste the key once' });
  connCard.appendChild(field('Key', ky));
  connCard.appendChild(el('p', { class: 'hint', text: 'Saved connections keep the key in this machine\'s secret '
    + 'store. After it is saved the key is not shown again, not even to you: saving again without a key '
    + 'keeps the one already there.' }));
  const pickName = S.connName || (list.length === 1 ? list[0].name : '');
  const keyState = S.connCheck || (list.find(function (c) { return c.name === pickName; }) || {}).last_check || null;
  if (keyState) {
    connCard.appendChild(el('p', { class: keyState.ok ? 'hint ok' : 'hint bad', id: 'connKeyState',
      text: (keyState.ok ? 'The key works. ' : 'The key does not work. ') + (keyState.said || '') }));
  }
  connCard.appendChild(el('div', { class: 'row' }, [
    el('button', { class: 'btn', type: 'button', id: 'connSave', onclick: async function () {
      const r = await window.rook.connection.save({ name: nm.value, provider: prov.value,
        base_url: base.value, model: mdl.value, key: ky.value });
      if (r.ok) {
        ky.value = '';
        S.connName = r.connection.name;
        S.connCheck = r.key_check || null;
        S.connections = (await window.rook.connection.list()).connections || [];
        toast(r.key_check && !r.key_check.ok ? ('Saved, but the key does not work: ' + r.key_check.said)
          : 'Saved. The key is in the secret store, and the provider answered with it.');
      } else {
        toast(r.why || 'That was not saved.');
      }
      render();
    } }, ['Save the connection']),
    el('button', { class: 'btn ghost', type: 'button', id: 'connTest', onclick: async function () {
      const name = nm.value || S.connName || '';
      if (!name) { toast('Pick a connection first.'); return; }
      const r = await window.rook.connection.check(name);
      S.connCheck = r;
      toast(r.ok ? 'The key works.' : ('The key does not work: ' + (r.said || '')));
      render();
    } }, ['Test the key']),
    el('button', { class: 'btn ghost', type: 'button', id: 'connModels', onclick: async function () {
      const r = await window.rook.connection.models(nm.value || S.connName || '');
      toast(r.ok ? ('The provider lists ' + (r.models || []).length + ' models: '
        + (r.models || []).slice(0, 6).join(', ')) : (r.why || 'The list could not be read.'));
    } }, ['Read the model list']),
    el('button', { class: 'btn ghost', type: 'button', id: 'connRemove', onclick: async function () {
      const name = nm.value || S.connName || '';
      if (!name) { toast('Pick a connection to remove.'); return; }
      await window.rook.connection.remove(name);
      S.connName = '';
      S.connections = (await window.rook.connection.list()).connections || [];
      toast('Removed ' + name + ', and the key with it.');
      render();
    } }, ['Remove'])
  ]));
  if (list.length) {
    connCard.appendChild(el('p', { class: 'hint', id: 'connList', text: list.map(function (c) {
      return c.name + ' · ' + c.base_url + ' · '
        + (c.model ? ('model ' + c.model) : 'no model: it cannot run a step')
        + ' · ' + (c.has_key ? 'key saved' : 'no key');
    }).join(' · ') }));
  }
  s.appendChild(connCard);

  /* the reminder: a time and a line. It is kept by the window that stays open in the tray, so it
     fires whether or not the window was ever opened that day, and it says plainly whether the
     system took it rather than claiming it did. */
  const rem = S.reminder || {};
  const rc = card('The reminder', 'One line at one time, from the tray. It fires with the window closed, and after a restart it is set again from the clock.');
  rc.appendChild(field('The time', (function () {
    const t = el('input', { id: 'remAt', type: 'time', value: rem.at || '' });
    t.style.cssText = 'padding:9px 11px;border:1px solid var(--line);border-radius:10px;font:inherit;background:#fff';
    return t;
  })()));
  const remTextInput = el('input', { type: 'text', id: 'remText', placeholder: 'one line, in your words' });
  remTextInput.value = rem.text || '';
  rc.appendChild(field('The line', remTextInput));
  const onBtn = el('button', { class: 'chip', type: 'button', id: 'remOn',
    'aria-pressed': String(rem.on !== false), onclick: function () {
      S.remOn = !(S.remOn !== false);
      onBtn.setAttribute('aria-pressed', String(S.remOn));
      onBtn.textContent = S.remOn ? 'On' : 'Off';
    } }, [rem.on !== false ? 'On' : 'Off']);
  S.remOn = rem.on !== false;
  rc.appendChild(el('div', { class: 'chips' }, [onBtn]));
  rc.appendChild(el('div', { class: 'row' }, [
    el('button', { class: 'btn', type: 'button', id: 'remSave', onclick: function () { return saveReminder(); } }, ['Save the reminder']),
    el('button', { class: 'btn ghost', type: 'button', id: 'remNow', onclick: function () { return sendReminderNow(); } }, ['Send it now']),
    el('button', { class: 'btn ghost', type: 'button', id: 'remClear', onclick: function () { return clearReminderLine(); } }, ['Clear the line'])
  ]));
  const said = [];
  if (rem.next) said.push('Next: ' + (rem.next_human || rem.next));
  if (rem.last) {
    said.push('Last attempt ' + (rem.last_human || String(rem.last.at || '').replace('T', ' ').slice(0, 16)) + ': ' +
      (rem.last.ok ? 'shown' : 'not shown, ' + (rem.last.why || 'no reason recorded')));
  }
  if (rem.supported === false) said.push('This machine has no notification system Electron can reach, so the reminder cannot be shown.');
  rc.appendChild(el('p', { class: 'hint', id: 'remState', text: said.join(' · ') || 'No reminder set yet.' }));
  s.appendChild(rc);

  const r = st.reality || {};
  const pc = card('The platforms', 'Tick the ones you use. A tick records the setup, not a read: reading happens on the Readings screen, in Rook\u2019s own window, after you sign in there. A platform with no screen is marked as having none.');
  (r.rows || []).forEach(function (row) {
    const line = el('div', { class: 'trow' }, [
      el('div', { class: 'role', text: row.name }),
      el('div', {}, [
        el('div', { text: row.on ? 'ticked' : 'not ticked' }),
        el('div', { class: 'src', text: row.can_read
          ? ('Rook reads this one \u00b7 ' + (row.last_read ? ('last read ' + row.last_read) : 'nothing read yet'))
          : 'no screen for this platform yet' }),
        el('div', { class: 'src', text: 'steps: ' + (row.steps || []).slice(0, 3).join(' → ') })
      ])
    ]);
    line.style.cursor = 'pointer';
    line.addEventListener('click', async function () {
      const res = await route('platform', { id: row.id, action: 'toggle', on: !row.on });
      if (!res.ok) { toast((res.messages || ['Not saved.'])[0]); return; }
      S.state = await api('state'); render();
    });
    pc.appendChild(line);
  });
  s.appendChild(pc);

  const specs = card('All ten platforms Rook keeps specs for', 'Each row is the platform’s own page, the day it was read, and how many content types it carries. These are the specs, not your account: your own account is read on the Readings screen.');
  (st.platforms || []).forEach(function (pl) {
    const chk = (st.spec_checks || {})[pl.id] || {};
    specs.appendChild(el('div', { class: 'trow' }, [
      el('div', { class: 'role', text: pl.name }),
      el('div', {}, [
        el('div', { text: (pl.types_count || (pl.types || []).length || 0) + ' content types · ' +
          (pl.spec_read ? ('read ' + pl.spec_read) : 'no read date') }),
        el('div', { class: 'src', text: (pl.platform_page || pl.spec_source || '') + (chk.due ? ' · a fresh read is due' : '') })
      ])
    ]));
  });
  s.appendChild(specs);


  const wk = card('The daily run', 'Rook works while the window is closed: once a day, at a varying hour inside this window, it backs up the record, runs the checks, reads what it can, and sends the one notification.');
  const ws = S.worker || {};
  wk.appendChild(el('p', { class: 'hint', text: 'It is ' + (ws.on ? 'on' : 'off') +
    (ws.nextRun ? (' · next run ' + String(ws.nextRun).replace('T', ' ').slice(0, 16)) : ' · nothing scheduled') +
    (ws.lastRun ? (' · last run ' + String(ws.lastRun).replace('T', ' ').slice(0, 16)) : ' · it has not run yet') }));
  (ws.lastResult || []).forEach(function (r) {
    wk.appendChild(el('div', { class: 'trow' }, [
      el('div', { class: 'role ' + (r.ok ? '' : 'bad'), text: r.job }),
      el('div', {}, [el('div', { text: r.detail || '' })])
    ]));
  });
  if (ws.lastError) wk.appendChild(el('p', { class: 'hint bad', text: 'The last run failed: ' + ws.lastError }));
  wk.appendChild(el('h3', { text: 'The window it runs in' }));
  wk.appendChild(chips(['05:00', '06:00', '07:00', '08:00', '09:00', '10:00'].map(function (t) { return { id: t, label: 'from ' + t }; }),
    ws.windowStart || '06:00', function (t) {
      window.rook.worker.set({ start: t }).then(function (r) { S.worker = r.status; toast('The run starts from ' + t + '.'); render(); });
    }));
  wk.appendChild(chips(['07:00', '08:00', '09:00', '10:00', '11:00', '12:00'].map(function (t) { return { id: t, label: 'until ' + t }; }),
    ws.windowEnd || '09:00', function (t) {
      window.rook.worker.set({ end: t }).then(function (r) { S.worker = r.status; toast('The run ends at ' + t + '.'); render(); });
    }));
  wk.appendChild(el('div', { class: 'row', style: 'margin-top:10px' }, [
    el('button', { class: 'btn ghost', type: 'button', onclick: async function () {
      const r = await window.rook.worker.set({ on: !(S.worker && S.worker.on) });
      S.worker = r.status; toast('The daily run is ' + (S.worker.on ? 'on' : 'off') + '.'); render();
    } }, [ws.on ? 'Stop the daily run' : 'Start the daily run']),
    el('button', { class: 'btn ghost', type: 'button', onclick: async function () {
      const r = await window.rook.worker.run();
      S.worker = r.status;
      toast(r.ok ? 'The run finished.' : ('The run failed: ' + (r.error || '')));
      render();
    } }, ['Run the day now'])
  ]));
  wk.appendChild(el('h3', { text: 'Start with Windows' }));
  wk.appendChild(chips([{ id: 'yes', label: 'Start Rook when Windows starts' }, { id: 'no', label: 'Do not start it' }],
    (S.login && S.login.on) ? 'yes' : 'no', function (id) {
      window.rook.worker.loginSet(id === 'yes').then(function (r) {
        S.login = r; toast(r.on ? 'Rook starts with Windows, in the tray.' : 'Rook will not start by itself.'); render();
      });
    }));
  wk.appendChild(el('p', { class: 'note', text: 'Closing the window keeps the run going. Quitting from the tray stops it, and asks you first.' }));
  s.appendChild(wk);

  const cc = card('Self-check', 'The real checks, run here, with the interpreter inside Rook. Every line carries its numbers.');
  cc.appendChild(el('button', { class: 'big-btn', type: 'button', id: 'runCheck', onclick: runCheck }, ['Run the checks']));
  const out = el('div', { id: 'checkOut', style: 'margin-top:14px' });
  if (S.check) {
    out.appendChild(el('p', { class: 'sub', text: S.check.summary || '' }));
    (S.check.lines || []).forEach(function (l) {
      out.appendChild(el('div', { class: 'checkline' }, [
        el('div', { class: 'verdict ' + (l.ok ? 'ok' : 'bad'), text: l.ok ? 'PASS' : 'FAIL' }),
        el('div', {}, [el('div', { text: l.check }), el('div', { class: 'num', text: l.detail || '' })])
      ]));
    });
    const asText = function () {
      const head = 'Rook check report · ' + ((S.version && S.version.version) || '?') +
        ' · ' + new Date().toISOString() + '\n' + (S.check.summary || '') + '\n';
      return head + (S.check.lines || []).map(function (l) {
        return (l.ok ? 'PASS' : 'FAIL') + ' | ' + l.check + ' | ' + (l.detail || '');
      }).join('\n') + '\n';
    };
    out.appendChild(el('div', { class: 'row', style: 'margin-top:12px' }, [
      el('button', { class: 'btn ghost', type: 'button', onclick: function () {
        navigator.clipboard.writeText(asText()).then(function () { toast('The report is on the clipboard.'); });
      } }, ['Copy the report']),
      el('button', { class: 'btn ghost', type: 'button', onclick: async function () {
        const r = await window.rook.saveReport(asText());
        toast(r.ok ? ('Written to ' + r.path) : (r.canceled ? 'Not saved.' : (r.error || 'Not saved.')));
      } }, ['Save the report'])
    ]));
  }
  cc.appendChild(out);
  s.appendChild(cc);

  /* One plain line at the top of the card: which sources were read and what each one holds. The
     folder is a fallback for a machine that cannot reach the feed, never an override, so this line
     cannot let a folder hide a newer build on the feed - and it is on the card itself, not behind
     Advanced, because the line he needed to read was the one under Advanced. */
  const updateSourceLine = function (u) {
    u = u || {};
    const lc = u.check || u.last_check || null;
    const folder = String(u.folder || '');
    const feedName = u.feed || 'github.com/MohamedHasan211/rook-windows-check';
    const src = (lc && lc.sources) || null;
    const feedSrc = src && src.feed ? src.feed : null;
    const folSrc = src && src.folder ? src.folder : null;
    const feedRead = feedSrc ? !!feedSrc.reachable : !!(lc && lc.ok !== false);
    const folderRead = folSrc ? !!folSrc.readable : false;
    const feedHas = feedSrc && feedSrc.newest ? ('has ' + feedSrc.newest) : 'has no Rook-App zip';
    const folderHas = folSrc && folSrc.newest ? ('has ' + folSrc.newest) : 'has no Rook-App zip';
    const why = function (r) {
      const t = String((r && (r.error || r.code)) || '');
      return t ? (' (' + t + ')') : '';
    };
    if (!lc) {
      return folder
        ? ('Your folder is set to ' + folder + '. Rook reads its own feed first and falls back to ' +
           'the folder only when the feed cannot be reached.')
        : ('The update comes from Rook\u2019s own feed: ' + feedName + '. It has not been read on this machine yet.');
    }
    if (folder && !feedRead) {
      return 'Rook\u2019s own feed could not be read' + why(feedSrc || lc) + ', so Rook fell back to the ' +
        'folder you set: ' + folder + '. It ' + folderHas + '.';
    }
    if (folder && !folderRead) {
      return 'Rook\u2019s own feed ' + feedHas + '. The folder you set cannot be read: ' + folder + '.';
    }
    if (folder) {
      const took = lc.version
        ? (' Rook takes ' + lc.version + ' from ' + (lc.source === 'folder' ? 'your folder' : 'its own feed') + '.')
        : (' Neither is newer than this copy' + (((u.version && u.version.version) || '') ? (', ' + u.version.version) : '') + '.');
      return 'Your folder ' + folderHas + '. Rook\u2019s own feed ' + feedHas + '.' + took;
    }
    if (!feedRead) {
      return 'The update comes from Rook\u2019s own feed: ' + feedName + ', and the last read failed' +
        why(feedSrc || lc) + '.';
    }
    return 'The update comes from Rook\u2019s own feed: ' + feedName + '. It ' + feedHas + '.';
  };
  /* the build it replaced sits in a folder beside the app, named by the version it was: the card
     names the folder that is actually there, and says nothing about one that is not */
  const keptName = String((S.update && S.update.kept) || '');
  const uc = card('Update', 'Rook keeps the build it replaced' +
    (keptName ? (' in ' + keptName) : '') + ', named by its version, so it can put it back.');
  const u = S.update || {};
  uc.appendChild(el('p', { class: 'hint', text: 'This copy: ' + ((S.version && S.version.version) || '?') +
    ' · Electron ' + ((S.version && S.version.electron) || '?') }));
  /* where the update comes from is set here, in the app: a folder he chooses, or a path he types */
  /* Rook knows its own source; the card says which feed it read and what the last check found */
  uc.appendChild(el('p', { class: 'hint', id: 'updWhich', text: 'Two files come with a release and they do different jobs. Rook-Setup-<version>.zip is the one you run to install Rook on a machine that has none. Rook-App-<version>.zip is the update payload: the app takes it by itself and there is no program to double-click in it.' }));
  uc.appendChild(el('p', { class: 'hint', id: 'updSource', text: updateSourceLine(u) }));
  /* One press. The card asks by itself when it opens, and the only button that does anything is
     Update now: it downloads, checks, unpacks, checks again, swaps, closes and reopens. The folder
     is still there for a machine with no route to the feed, but it is under Advanced and it is not
     in the way of the one path he uses. */
  const stepWords = function (pr) {
    if (!pr || !pr.step) return '';
    const names = { check: 'looking for a newer version', download: 'downloading', extract: 'unpacking',
                    verify: 'checking the new files', copy: 'copying the new files',
                    apply: 'putting it in place', wait: 'waiting for Rook to close',
                    swap: 'swapping the files', done: 'finished', rollback: 'put back',
                    fail: 'stopped' };
    return (names[pr.step] || pr.step) + (pr.seconds != null ? (' · ' + pr.seconds + 's') : '');
  };
  const runUpdate = async function () {
    const b = document.getElementById('updNow');
    if (b) { b.disabled = true; b.textContent = 'Updating…'; }
    const line = document.getElementById('updStep');
    if (line) line.textContent = 'Starting…';
    /* while it works, the card says which step it is on and how long it has been there: an update
       that says nothing reads as a dead one */
    let polling = true;
    const poll = function () {
      if (!polling) return;
      window.rook.update.status().then(function (st) {
        const l = document.getElementById('updStep');
        if (l && st && st.progress) l.textContent = stepWords(st.progress);
        if (polling) setTimeout(poll, 900);
      }).catch(function () { if (polling) setTimeout(poll, 1500); });
    };
    setTimeout(poll, 700);
    const res = await window.rook.update.run();
    polling = false;
    if (res && res.ok && res.update === null) {
      toast('Nothing newer is offered by ' + ((S.update && S.update.folder) ? 'the feed or your folder.' : 'the feed.'));
      render();
      return;
    }
    if (res && res.ok) { toast('Rook is closing to put ' + (res.version || 'the new version') + ' in. It starts again on its own.'); return; }
    S.update = Object.assign(S.update || {}, { run: res });
    toast((res && (res.error || res.step)) || 'The update stopped.');
    render();
  };
  uc.appendChild(el('div', { class: 'row', style: 'margin-top:6px' }, [
    el('button', { class: 'big-btn', type: 'button', id: 'updNow', onclick: runUpdate }, ['Update now'])
  ]));
  uc.appendChild(el('p', { class: 'hint', id: 'updStep', text: (u.progress ? stepWords(u.progress) : '') }));
  /* A failed check is its own line with its own retry, and it stays until a check answers: the line
     says what the feed answered and what to do next, and the retry is beside it. It is read from the
     check this session made, or from the last one kept in the settings. */
  const checkUpdate = async function () {
    const res = await window.rook.update.check();
    S.update = Object.assign(S.update || {}, { check: res });
    render();
    toast(res.ok ? (res.update ? ('Version ' + res.update.version + ' is offered from ' +
                                    (res.source === 'folder' ? 'your folder.' : 'Rook\u2019s own feed.'))
                              : ('Nothing newer is offered by ' + (u.folder ? 'the feed or your folder.' : 'the feed.')))
                 : ((res.error || 'The check failed.') + (res.advice ? ' ' + res.advice : '')));
  };
  const failedCheck = (u.check && u.check.ok === false) ? u.check
    : ((!u.check && u.last_check && u.last_check.ok === false) ? u.last_check : null);
  if (failedCheck) {
    uc.appendChild(el('p', { class: 'hint bad', id: 'updFailed',
      text: (failedCheck.error || 'The check failed.') + (failedCheck.advice ? ' ' + failedCheck.advice : '') }));
    uc.appendChild(el('button', { class: 'btn ghost', type: 'button', id: 'updRetry', onclick: checkUpdate }, ['Try again']));
  }
  if (u.run && !u.run.ok) {
    uc.appendChild(el('p', { class: 'hint bad', id: 'updFailed',
      text: 'It stopped at ' + (u.run.step || 'the start') + ': ' + (u.run.error || 'no reason given') +
            (u.run.advice ? ' ' + u.run.advice : '') }));
  }
  /* what the last swap did, when it has something to say */
  if (u.status) {
    uc.appendChild(el('p', { class: 'hint', id: 'updLast', text: 'The last update here: ' + u.status }));
  }
  uc.appendChild(el('div', { class: 'row' }, [
    el('button', { class: 'btn ghost', type: 'button', onclick: async function () {
      const res = await window.rook.update.status();
      toast('Installed ' + res.version + (res.status ? (' · last update: ' + res.status) : ' · no update has run here yet'));
    } }, ['What the last update did']),
    el('button', { class: 'btn ghost', type: 'button', id: 'updAdvanced', onclick: function () {
      S.updateAdvanced = !S.updateAdvanced; render();
    } }, [S.updateAdvanced ? 'Hide Advanced' : 'Advanced'])
  ]));
  if (S.updateAdvanced) {
    uc.appendChild(el('p', { class: 'hint', id: 'updWhich', text: 'Two files come with a release and they do different jobs. Rook-Setup-<version>.zip is the one you run to install Rook on a machine that has none. Rook-App-<version>.zip is the update payload: the app takes it by itself and there is no program to double-click in it.' }));
    uc.appendChild(el('p', { class: 'hint', id: 'updFolderWhy', text:
      'The folder is for a machine that cannot reach the feed. Rook reads its own feed first, and ' +
      'uses the folder only when the feed cannot be reached or holds nothing newer than this copy.' }));
    const uf = txt('updFolder', 'the folder that holds the update zip');
    uf.value = u.folder || '';
    uc.appendChild(field('The update folder', uf));
    uc.appendChild(el('div', { class: 'row' }, [
      el('button', { class: 'btn ghost', type: 'button', onclick: async function () {
        const pick = await window.rook.pickFolder();
        if (!pick || !pick.ok) return;
        const set = await window.rook.update.setFolder(pick.path);
        S.update = Object.assign(S.update || {}, { folder: set.update_dir || pick.path });
        toast('The update folder is set.');
        render();
      } }, ['Choose the update folder']),
      el('button', { class: 'btn ghost', type: 'button', onclick: async function () {
        const set = await window.rook.update.setFolder(val('updFolder'));
        S.update = Object.assign(S.update || {}, { folder: set.update_dir || '' });
        toast(set.update_dir ? 'The update folder is set.' : 'No folder is set.');
        render();
      } }, ['Use this folder'])
    ]));
  }
  s.appendChild(uc);
  /* the stores already on his machine: read as they stand, and the one step where one is needed */
  const lc = el('div', { class: 'card', id: 'localCard' });
  lc.appendChild(el('h2', { text: 'What is already on this machine' }));
  lc.appendChild(el('p', { class: 'hint', text:
    'Rook reads what is readable as it stands. Where Windows or an app needs one step, the step is ' +
    'written here as something to do. Nothing here writes to any of these stores.' }));
  lc.appendChild(el('div', { class: 'row' }, [
    el('button', { class: 'btn', type: 'button', id: 'localLook',
                   onclick: function () { return lookAtMachine(); } }, ['Look at this machine'])]));
  if (S.local && S.local.stores) {
    lc.appendChild(el('p', { class: 'src', id: 'localLine', text: S.local.why }));
    (S.local.stores || []).forEach(function (st) {
      lc.appendChild(el('div', { class: 'prow', id: 'localStore_' + st.id }, [
        el('div', { class: 'src', text: st.label + ' · ' + (st.there ? ((st.kindWords || st.kind) + (st.readable ? ' · readable' : '')) : 'not on this machine') }),
        el('div', { class: 'hint', text: st.readable ? ('It reads: ' + st.reads + '. It cannot read: ' + st.cannot + '.') : st.step })]));
    });
    if (S.local.exports) {
      lc.appendChild(el('p', { class: 'src', id: 'localExports', text: S.local.exports.why }));
    }
  }
  s.appendChild(lc);

  /* Rook changing Rook. The gate is not a promise here: it is the suite that guards a release, and a
     change that fails it is put back to the build it replaced on its own. */
  const sd = card('Rook changing Rook',
    'The Marsad can change Rook\'s own code. A change goes in only if it passes the suite that guards a release, and a change that fails is put back to the build it replaced, on its own. It never publishes a release and never touches your record.');
  const sdv = S.selfdev || {};
  sd.appendChild(el('p', { class: 'hint', id: 'selfdevLine', text:
    'It is set to ' + (sdv.mode === 'apply' ? 'apply a change that passes the gate'
      : (sdv.mode === 'off' ? 'do nothing' : 'propose a change and apply nothing')) +
    ' · ' + ((sdv.queued || 0) ? (sdv.queued + ' change(s) waiting') : 'nothing waiting') }));
  sd.appendChild(chips([{ id: 'off', label: 'Off' }, { id: 'propose', label: 'Propose only' },
                        { id: 'apply', label: 'Apply what passes' }],
    sdv.mode || 'propose', function (id) {
      window.rook.selfdev.set(id).then(function (r) {
        if (!r.ok) { toast(r.error || 'That was not saved.'); return; }
        window.rook.selfdev.status().then(function (st) {
          S.selfdev = st.status;
          render();
          toast('Rook changing Rook: ' + id + '.');
        });
      });
    }));
  (sdv.last || []).slice(-3).reverse().forEach(function (r) {
    const line = r.checked
      ? (r.kept ? 'A change was put in and the checks answered.' : 'A change failed its own check and the previous build was put back.')
      : (r.applied ? 'A change passed the gate and was put in.' :
         (r.refused || r.refused === undefined && r.ok === false ? ('A change was refused: ' + (r.why || r.note || '')) :
          (r.dryRun ? 'A change passed the gate, and nothing was applied.' : 'A change was recorded.')));
    sd.appendChild(el('div', { class: 'src', text: String(r.at || '').replace('T', ' ').slice(0, 16) + ' · ' + line }));
  });
  s.appendChild(sd);
  return s;
}

async function runCheck() {
  const b = document.getElementById('runCheck');
  if (b) { b.disabled = true; b.textContent = 'Running…'; }
  S.check = await api('self-check');
  render();
}

/* ------------------------------------------------------------------ the market (Rook's own Marsad)

   Three questions, and every line carries where it came from: who competes, what people in his field
   are discussing, and whether a topic has the numbers behind it to be worth a piece. A judgement with
   no source is refused by the core and is not shown here at all. */

/* ------------------------------------------------------------------ the knowledge store

   What the library actually holds: every source with its type, its address and the day it was read,
   every ingestion with the stage it reached, and a search that answers from this tool's collections
   only. Nothing on this screen is a summary of a summary: it is the rows. */

async function loadKnowledge() {
  S.knowledge = await route('knowledge', { action: 'state' });
  render();
}

function screenKnowledge() {
  const s = el('div', { class: 'screen' });
  s.appendChild(el('h1', { text: 'The library' }));
  s.appendChild(el('p', { class: 'sub', text:
    'Every source the writer can be given, with where it came from and the day it was read. The piece '
    + 'screen quotes from these by their id.' }));
  const kn = S.knowledge || {};
  const stats = kn.stats || {};
  const head = card('What is in it', 'One store for this tool. Another tool has its own file, and a '
    + 'search here never reads it.');
  head.appendChild(el('p', { class: 'src', id: 'knowledgeCount', text:
    (stats.sources || 0) + ' sources, ' + (stats.chunks || 0) + ' passages · fts ' + (stats.fts || '?' )
    + ' · collections: ' + ((stats.collections || []).join(', ') || 'none') }));
  const box = el('input', { type: 'text', id: 'knowledgeQuery', placeholder: 'Search the library' });
  const found = el('div', { id: 'knowledgeHits' });
  head.appendChild(field('', box));
  head.appendChild(el('button', { class: 'btn', type: 'button', id: 'knowledgeSearch', text: 'Search',
    onclick: async function () {
      const r = await route('knowledge', { action: 'search', query: box.value, limit: 5 });
      found.innerHTML = '';
      if (!r || r.status !== 'ok') {
        found.appendChild(el('p', { class: 'hint bad', id: 'knowledgeWhy', text:
          (r && r.why) || 'nothing in the library matches that' }));
        return;
      }
      (r.results || []).forEach(function (x) {
        found.appendChild(el('p', { class: 'hint', text:
          '[' + x.source_id + '] ' + (x.snippet || '') + ' · ' + ((x.source || {}).title || '') }));
      });
    } }));
  head.appendChild(found);
  s.appendChild(head);

  const list = card('The sources', 'A source that failed to parse is not here: it is in the jobs below, '
    + 'with the stage it stopped at.');
  (kn.sources || []).forEach(function (x) {
    list.appendChild(el('div', { class: 'trow' }, [
      el('div', { class: 'role', text: (x.title || x.canonical_url_or_local_uri || x.source_id) }),
      el('div', {}, [el('div', { class: 'num', text: (x.source_type || '') + ' · '
        + (x.processing_status || '') + ' · ' + String(x.retrieved_at || '').slice(0, 10) })])
    ]));
  });
  if (!(kn.sources || []).length) {
    list.appendChild(el('p', { class: 'hint', id: 'knowledgeEmpty', text:
      'The library is empty: nothing has been read into it yet.' }));
  }
  s.appendChild(list);

  const jobs = card('The ingestions', 'Each one says the stage it reached, and why it stopped when it '
    + 'did.');
  (kn.jobs || []).forEach(function (j) {
    jobs.appendChild(el('p', { class: 'hint', id: 'job-' + j.job_id, text:
      (j.source_ref || '') + ' · ' + (j.state || '') + (j.error ? (' · ' + j.error) : '') }));
  });
  if (!(kn.jobs || []).length) {
    jobs.appendChild(el('p', { class: 'hint', text: 'Nothing has been ingested yet.' }));
  }
  s.appendChild(jobs);
  return s;
}

/* ------------------------------------------------------------------ health and the gates

   The operator view: what is working, checked by running it, and the sixteen acceptance gates answered
   one by one with the evidence for each. */

async function loadHealth() {
  S.health = await route('health', { deep: true });
  S.gates = await route('gates', { deep: true });
  S.loop = await route('improve', { action: 'state' });
  render();
}

function screenHealth() {
  const s = el('div', { class: 'screen' });
  s.appendChild(el('h1', { text: 'Health' }));
  s.appendChild(el('p', { class: 'sub', text:
    'What is working, because it was run, and what is not measured said as not measured.' }));
  const h = S.health || {};
  const box = card('The checks', (h.why || 'everything below is working'));
  (h.lines || []).forEach(function (l) {
    box.appendChild(el('p', { class: 'hint' + (l.ok === false ? ' bad' : ''), id: 'health-' + String(l.what).replace(/\s+/g, '-'),
      text: l.what + ': ' + String(l.value) + (l.said ? (' · ' + l.said) : '') }));
  });
  s.appendChild(box);

  const g = S.gates || {};
  const gates = card('The acceptance gates', (g.line || ''));
  (g.gates || []).forEach(function (x) {
    gates.appendChild(el('p', { class: 'hint' + (x.met === false ? ' bad' : ''), id: 'gate-' + x.n,
      text: x.n + '. ' + x.gate + ' · ' + (x.met === true ? 'met' : (x.met === false ? 'not met' : 'not yet'))
        + ' · ' + (x.evidence || '') }));
  });
  s.appendChild(gates);

  const loop = S.loop || {};
  const sum = (loop.summary || {});
  const lp = card('The improvement loop', 'What it may change, and what it never changes.');
  lp.appendChild(el('p', { class: 'src', id: 'loopCount', text:
    (sum.runs || 0) + ' runs · waiting for him: ' + (sum.waiting_for_him || 0)
    + ' · ' + JSON.stringify(sum.by_decision || {}) }));
  s.appendChild(lp);
  return s;
}

async function loadMarket() {
  S.market = await route('marsad', { action: 'state' });
  render();
}

function screenMarket() {
  const s = el('div', { class: 'screen' });
  s.appendChild(el('h1', { text: 'The market' }));
  s.appendChild(el('p', { class: 'sub', text: 'What the outlets in your field are publishing, and whether a topic has enough behind it to be a piece. Every line carries the outlet, the page and the day it was read.' }));

  const mk = S.market || {};
  const j = mk.judgements || {};
  const head = card('The read', 'It reads public feeds only: no account, no browser window, no page of yours. The daily run does it with the window closed.');
  head.appendChild(el('p', { class: 'hint', id: 'marketState', text:
    (mk.rows ? (mk.rows + ' items from ' + ((mk.outlets || []).length) + ' outlets · last read ' + (mk.last_read || 'not yet'))
             : 'Nothing has been read from the market yet.') +
    ' · ' + ((mk.rule || '')) }));
  (mk.outlets || []).forEach(function (o) {
    head.appendChild(el('div', { class: 'trow' }, [
      el('div', { class: 'role', text: o.outlet }),
      el('div', {}, [el('div', { class: 'num', text: o.items + (o.items === 1 ? ' item' : ' items') })])
    ]));
  });
  head.appendChild(el('button', { class: 'btn', type: 'button', id: 'marketRead', onclick: async function () {
    const b = document.getElementById('marketRead');
    if (b) { b.disabled = true; b.textContent = 'Reading…'; }
    const r = await route('marsad', { action: 'read' });
    S.market = r;
    render();
    toast(r.ok ? ('Read ' + (r.stored || 0) + ' new items. ' + (r.line || '')) : (r.why || 'Nothing could be read.'));
  } }, ['Read the market now']));
  s.appendChild(head);

  const out = card('What the numbers say', 'A topic is worth a piece when at least three items from at least two outlets mention it inside fourteen days. The numbers are counted from what was read, never estimated.');
  if (!j.ok) {
    out.appendChild(el('p', { class: 'hint bad', id: 'marketWhy', text: j.why || 'There is nothing to say yet, so nothing is said.' }));
  } else {
    (j.judgements || []).forEach(function (x, i) {
      const box = el('div', { class: 'prow', id: 'mjudge_' + i });
      box.appendChild(el('div', { text: x.what }));
      const n = x.numbers || {};
      box.appendChild(el('div', { class: 'num', text:
        (n.items != null ? (n.items + (n.items === 1 ? ' item' : ' items')) : '') +
        (n.outlets != null ? (' · ' + n.outlets + (n.outlets === 1 ? ' outlet' : ' outlets')) : '') +
        (n.window_days != null ? (' · ' + n.window_days + ' days') : '') }));
      (x.sources || []).slice(0, 2).forEach(function (src) {
        box.appendChild(el('div', { class: 'src', text:
          (src.outlet || '') + ' · ' + (src.title || '') + ' · read ' + (src.read_on || '?') }));
      });
      out.appendChild(box);
    });
    if (j.refused) {
      out.appendChild(el('p', { class: 'hint bad', text: j.refused + ' judgement(s) were refused because they had no source, and are not shown.' }));
    }
  }
  s.appendChild(out);
  return s;
}

/* ------------------------------------------------------------------ the strategy document */

async function loadStrategy() {
  S.strategy = await route('strategy', { action: 'state' });
  S.strategyNeeds = await route('strategy', { action: 'needs-regenerating' });
  S.police = await route('police', { action: 'dry-run' });
  /* what Rook sees about his brand now, and the run that turns accepted rules into alerts */
  S.policeSeen = await route('police', { action: 'seen' });
  S.policeRun = await route('police', { action: 'monitor' });
  render();
}

/* Bring the strategy and the brand inside Rook. Files on his desktop are thrown away; this is the
   screen that makes them part of the tool, and the same screen supplies the kit the aim gate asks for. */
async function importStrategy(how) {
  /* the picker answers with {ok, path}, not with a path: handing the whole answer on made the core
     say "That is not a folder: {ok: True, 'path': ...}" about a folder that was perfectly good */
  let path = '';
  let pick = null;
  try {
    pick = how === 'folder' ? await window.rook.pickFolder() : await window.rook.pickFile();
  } catch (e) { pick = null; }
  if (!pick || !pick.ok || !pick.path) { toast('Nothing was chosen.'); return; }
  path = String(pick.path);
  const r = await route('strategy', { action: 'import-strategy', path: path });
  if (!r.ok) { toast(r.why || 'The strategy was not imported.'); return; }
  S.import = r;
  await loadStrategy();
  toast(r.why || ('Imported ' + r.count + ' chapters.'));
}

/* What is already on this machine: the stores, what is readable as it stands, and the one step where
   Windows or an app needs one - written as something to do, never as a limit. */
async function lookAtMachine() {
  S.local = await route('local', { action: 'probe' });
  render();
  toast((S.local && S.local.why) || 'Looked.');
}

async function decideRule(rule, yes) {
  const r = await route('police', { action: 'accept', rule: rule, yes: yes });
  if (!r.ok) { toast(r.why || 'That decision was not kept.'); return; }
  S.police = await route('police', { action: 'dry-run' });
  render();
  /* the promise carries its condition: an alert can only come from a post the reader has read, so a
     rule accepted today says nothing about a post that has not been read */
  toast(yes
    ? ('You will hear about ' + rule + ' on the posts Rook reads from now on. A post it has not read '
       + 'cannot be checked.')
    : ('You will not hear about ' + rule + '.'));
}

async function saveChapter(cid) {
  const box = document.getElementById('strategyBody_' + cid);
  const body = box ? String(box.value || '') : '';
  if (!body.trim()) { toast('A chapter with nothing in it is not a version.'); return; }
  const r = await route('strategy', { action: 'add-version', chapter: cid, body: body });
  if (!r.ok) { toast(r.why || 'The chapter was not saved.'); return; }
  if (box) box.value = '';
  await loadStrategy();
  const moved = (S.strategyNeeds && S.strategyNeeds.count) || 0;
  toast(moved ? ('Saved. ' + moved + ' thing' + (moved === 1 ? '' : 's') + ' written from the old version now need writing again.')
              : 'Saved as version ' + r.chapter.current + '.');
}

async function confirmChapter(cid) {
  const r = await route('strategy', { action: 'confirm', chapter: cid });
  if (!r.ok) { toast(r.why || 'It was not confirmed.'); return; }
  await loadStrategy();
  toast('Confirmed: this is your words.');
}

/* A chapter is his own markdown, so it is shown as what it is: headings as headings, bullets as
   bullets, and the tags he uses - told, market, judgement, material, empty - kept visible, because
   those tags are how he sees what is his and what is not. */
function docInline(text) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`|\[(?:told|market|judgement|material|empty)\])/g;
  let last = 0;
  let m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(document.createTextNode(text.slice(last, m.index)));
    const tok = m[0];
    if (tok.indexOf('**') === 0) out.push(el('strong', {}, [tok.slice(2, -2)]));
    else if (tok.charAt(0) === '`') out.push(el('code', {}, [tok.slice(1, -1)]));
    else out.push(el('span', { class: 'tag', text: tok.slice(1, -1) }));
    last = m.index + tok.length;
  }
  if (last < text.length) out.push(document.createTextNode(text.slice(last)));
  return out;
}

function docBody(text) {
  const box = el('div', { class: 'doc' });
  const lines = String(text || '').split('\n');
  let para = [];
  let list = null;
  const flushPara = function () {
    if (para.length) { box.appendChild(el('p', {}, docInline(para.join(' ')))); para = []; }
  };
  const flushList = function () {
    if (list) { box.appendChild(list); list = null; }
  };
  lines.forEach(function (raw) {
    const line = raw.trim();
    if (!line) { flushPara(); flushList(); return; }
    const h = /^(#{1,4})\s+(.*)$/.exec(line);
    if (h) {
      flushPara(); flushList();
      box.appendChild(el(h[1].length <= 2 ? 'h3' : 'h4', {}, docInline(h[2])));
      return;
    }
    const li = /^[-*]\s+(.*)$/.exec(line);
    if (li) {
      flushPara();
      if (!list) list = el('ul');
      list.appendChild(el('li', {}, docInline(li[1])));
      return;
    }
    flushList();
    para.push(line);
  });
  flushPara();
  flushList();
  return box;
}

/* The document Rook keeps and studies: eight chapters, each a version, an empty one asking its one
   question, and what a change left needing to be written again. */
function screenStrategy() {
  const s = el('div', { class: 'screen' });
  const st = S.strategy || {};
  s.appendChild(el('h1', { text: 'The strategy document' }));
  s.appendChild(el('p', { class: 'sub', text:
    'Rook keeps it and everything is written out of it. Each chapter is a version with a date and a ' +
    'source, and a change marks what was written from the old one instead of rewriting it.' }));
  /* The way in: the strategy folder or zip, and the brand kit folder. Both are the same hole - nothing
     inside Rook can work until the kit and the chapters are inside Rook. */
  const imp = el('div', { class: 'card', id: 'strategyImport' });
  imp.appendChild(el('h2', { text: 'Bring it inside Rook' }));
  imp.appendChild(el('p', { class: 'hint', text:
    'Files on your desktop are thrown away. Choose the strategy folder or its zip, and the brand kit ' +
    'folder: every chapter goes in, per track, as the current version, and the earlier versions are kept.' }));
  imp.appendChild(el('div', { class: 'row' }, [
    el('button', { class: 'btn', type: 'button', id: 'importZip',
                   onclick: function () { return importStrategy('zip'); } }, ['Choose the strategy zip']),
    el('button', { class: 'btn ghost', type: 'button', id: 'importFolder',
                   onclick: function () { return importStrategy('folder'); } }, ['Choose the strategy folder']),
    el('button', { class: 'btn ghost', type: 'button', id: 'importKit',
                   onclick: function () { return loadKitFolder(); } }, ['Choose the brand kit folder'])]));
  /* three states, not two: the document is being read, no kit is loaded, or the chapters are in. A
     line that says "no brand kit is loaded yet" while the answer is still coming is the same false
     statement the Piece card made. */
  imp.appendChild(el('p', { class: 'src', id: 'importState', text: !S.strategy
    ? 'Reading the document\u2026'
    : (st.loaded ? ('Brand: ' + (S.kitLoaded && S.kitLoaded.name ? S.kitLoaded.name : 'loaded') +
                  ' · ' + (st.chapters || []).length + ' chapters inside Rook · ' +
                  ((st.counts || {}).empty || 0) + ' with no body yet · ' +
                  (st.open_questions || 0) + ' questions still open, counted from the chapters')
               : 'No brand kit is loaded yet, so nothing can be imported into a brand.') }));
  /* what the manifest says about the chapters, in one line: a strategy that carries none says so
     here, and a section the manifest does not map is named rather than guessed into a role */
  if (st.manifest && st.manifest.line) {
    imp.appendChild(el('p', { class: 'src', id: 'manifestLine', text: st.manifest.line }));
    (st.manifest.unmapped || []).forEach(function (u, i) {
      imp.appendChild(el('p', { class: 'hint', id: 'manifestUnmapped_' + i, text: u.text }));
    });
  }
  if (S.import && S.import.reconcile) {
    imp.appendChild(el('p', { class: 'src', id: 'importReconcile', text: S.import.reconcile.why }));
  }
  if (S.import && S.import.ok) {
    /* the tracks are only appended when there are any: a line that ends in "Tracks:" and nothing
       after it reads as a list that failed to arrive */
    const tr = (S.import.tracks || []).map(function (t) {
      return t.track + ' (' + t.state + ') ' + t.chapters.length + ' chapters, ' + t.open_questions + ' open';
    }).join(' · ');
    imp.appendChild(el('p', { class: 'hint', id: 'importResult',
      text: S.import.why + (tr ? ' Tracks: ' + tr + '.' : '') }));
  }
  s.appendChild(imp);
  if (!S.strategy) {
    s.appendChild(card('The document', '', [loadingLine('the strategy document', 'strategy')]));
    return s;
  }
  if (!st.loaded) {
    s.appendChild(el('p', { class: 'hint', text: st.why || 'No brand kit is loaded, so there is no document yet.' }));
    return s;
  }
  /* what landed, per track: the version, whether it is written, and how many questions it still asks */
  (st.tracks || []).forEach(function (t) {
    const tc = el('div', { class: 'card', id: 'trackCard_' + t.track });
    tc.appendChild(el('h2', { text: 'Track ' + t.track + ' · ' + t.state }));
    tc.appendChild(el('p', { class: 'src', id: 'trackLine_' + t.track, text:
      t.chapters.length + ' chapters · ' + t.open_questions + ' questions still open' }));
    t.chapters.forEach(function (c) {
      tc.appendChild(el('div', { class: 'src', id: 'trackChapter_' + c.key.replace(/[^a-z0-9]/gi, '_'),
        text: c.name + ' · v' + c.current + ' · ' + c.status + ' · ' +
              (c.gaps_say || ((c.open_questions || 0) + ' questions')) }));
    });
    s.appendChild(tc);
  });
  const counts = st.counts || {};
  /* what the line counts, said plainly: a chapter with a body is written, not finished, and the
     questions still open are said in the same breath so a written chapter never reads as done */
  s.appendChild(el('p', { class: 'hint', id: 'strategyCounts', text:
    'Chapters with no body yet: ' + (counts.empty || 0) +
    ' · chapters written: ' + (counts.written || 0) +
    ' · chapters you have confirmed: ' + (counts.confirmed || 0) +
    ' · questions still open: ' + (st.open_questions || 0) + '.' }));
  /* the shape the manifest gives each chapter, so a chapter that does not follow the spine reads as
     what it is instead of as a chapter with a section missing */
  const shapes = {};
  ((st.manifest && st.manifest.chapters) || []).forEach(function (m) { shapes[m.key] = m; });
  (st.chapters || []).forEach(function (c) {
    const card = el('div', { class: 'card', id: 'strategyCard_' + c.id });
    card.appendChild(el('h2', { text: c.name }));
    card.appendChild(el('p', { class: 'src', id: 'strategyLine_' + c.id, text:
      c.status === 'empty'
        ? ('Empty. Version 0.')
        : ('Version ' + c.current + ((c.versions || []).length > 1
             ? ' of ' + c.versions.length + ' · earlier versions kept' : '') +
           ' · ' + c.at + ' · ' + c.source +
           ' · ' + String((c.body || '').length) + ' characters' +
           (c.status === 'confirmed' ? ' · confirmed by you' : ' · not confirmed yet')) +
      (shapes[c.id] && shapes[c.id].shape ? ' · shape: ' + shapes[c.id].shape : '') +
      (shapes[c.id] && shapes[c.id].unmapped
        ? ' · ' + shapes[c.id].unmapped + ' section(s) not mapped' : '') }));
    if ((c.versions || []).length > 1) {
      // what the chapter used to say stays in the record, and the card says so: a version is history,
      // not an edit
      card.appendChild(el('p', { class: 'src', id: 'strategyOlder_' + c.id, text:
        'Earlier: ' + c.versions.slice(0, -1).map(function (v) {
          return 'version ' + v.n + ' · ' + v.at + ' · ' + v.source;
        }).join(' | ') }));
    }
    if (c.status === 'empty') {
      card.appendChild(el('p', { class: 'hint', id: 'strategyQ_' + c.id, text: c.question }));
    } else {
      /* the whole document is kept and the whole document is shown, in a box that scrolls: a chapter
         can be tens of thousands of characters, and a card that prints all of it is a card he cannot
         use, but a card that prints a summary of it is a card that lies about what is in it */
      const view = docBody(c.body);
      view.setAttribute('id', 'strategyBodyView_' + c.id);
      card.appendChild(view);
      if (String(c.body || '').length > 1200) {
        card.appendChild(el('p', { class: 'src', id: 'strategyScroll_' + c.id,
          text: 'The whole chapter is in the box above: scroll it to read all of it.' }));
      }
    }
    const box = el('textarea', { id: 'strategyBody_' + c.id, rows: '3',
                                 placeholder: c.status === 'empty' ? 'Answer the question above, in your words'
                                                                   : 'Write a new version' });
    box.style.cssText = 'width:100%;padding:9px 11px;border:1px solid var(--line);border-radius:10px;font:inherit;background:#fff';
    card.appendChild(box);
    const row = el('div', { class: 'row' }, [
      el('button', { class: 'btn', type: 'button', id: 'strategySave_' + c.id,
                     onclick: function () { return saveChapter(c.id); } }, ['Save as a new version'])]);
    if (c.status === 'written') {
      row.appendChild(el('button', { class: 'btn ghost', type: 'button', id: 'strategyOk_' + c.id,
                                     onclick: function () { return confirmChapter(c.id); } },
                           ['This is right']));
    }
    card.appendChild(row);
    s.appendChild(card);
  });
  const needs = S.strategyNeeds || { groups: [], count: 0 };
  const nc = el('div', { class: 'card', id: 'strategyNeeds' });
  nc.appendChild(el('h2', { text: 'What needs writing again' }));
  if (!needs.count) {
    /* two different nothings: nothing has been written yet, or everything written is current. Saying
       "nothing" to both would read as done when nothing exists */
    nc.appendChild(el('p', { class: 'hint', id: 'strategyNeedsNone', text: !(needs.written || 0)
      ? 'Nothing yet: nothing has been written from a chapter, so there is nothing to bring forward.'
      : 'Nothing: all ' + needs.written + ' thing' + (needs.written === 1 ? '' : 's') +
        ' written so far were written from the chapters as they stand.' }));
  } else {
    nc.appendChild(el('p', { class: 'hint', text:
      needs.count + ' of ' + (needs.written || needs.count) + ' things read an older version of a ' +
      'chapter. They are kept as they are, and nothing is rewritten by itself.' }));
    (needs.groups || []).forEach(function (g) {
      nc.appendChild(el('div', { class: 'aimgroup', text: g.name + ' · now version ' + g.current }));
      nc.appendChild(el('div', { class: 'src', text:
        g.things.map(function (t) { return t.kind + ' ' + t.id + ' (read v' + t.recorded + ')'; }).join(', ') }));
    });
  }
  s.appendChild(nc);

  /* The brand police, as a dry run: what the checks would have said about the posts already read, with
     the evidence, and a yes or no per rule. Nothing alerts until he says yes to that rule. */
  const pol = S.police || null;
  const checkable = (pol.rules || []).filter(function (r) { return r.status === 'checkable'; });
  const notCheckable = (pol.rules || []).length - checkable.length;
  const seen = S.policeSeen || null;
  const pc = el('div', { class: 'card', id: 'policeCard' });
  pc.appendChild(el('h2', { text: 'What Rook sees about your brand' }));
  if (!pol || !seen) {
    pc.appendChild(loadingLine('the posts Rook has read', 'police'));
    s.appendChild(pc);
    return s;
  }
  /* the opening line is a count with its source, not a score: it is true on its own, and every line
     under it says where it came from so a wrong one can be argued with */
  pc.appendChild(el('p', { class: 'hint', id: 'policeSeenLine', text: seen.why ||
    'Nothing has been read yet, so there is nothing to see about your brand.' }));
  /* the opening line is the first of these lines, so the rest start at the second: a card that says
     the same sentence twice reads as two facts and makes him check both */
  (seen.lines || []).slice(1).forEach(function (l, i) {
    /* one line and its source, each on its own full width: a two-column row squeezes the sentence
       into a strip and he cannot read it */
    pc.appendChild(el('div', { class: 'prow', id: 'policeSeen_' + i }, [
      el('div', { class: 'src', text: l.text }),
      el('div', { class: 'src', text: l.source })]));
  });

  /* the alerts the caps allowed: the post, the rule it broke, and the chapter version it was checked
     against, so a wrong alert can be argued with */
  const waiting = seen.waiting || [];
  if (waiting.length) {
    pc.appendChild(el('div', { class: 'aimgroup', id: 'policeWaitingHead',
      text: 'Waiting to be shown to you' }));
    waiting.forEach(function (a, i) {
      const box = el('div', { class: 'prow', id: 'policeAlert_' + i });
      box.appendChild(el('div', { class: 'src', text: (a.platform || 'a platform') + ' \u00b7 ' + (a.url || '') }));
      if (a.image) {
        const im = el('img', { src: a.image, alt: 'the post' });
        im.style.cssText = 'max-width:200px;border-radius:8px;border:1px solid var(--line);margin:6px 0';
        box.appendChild(im);
      }
      box.appendChild(el('div', { class: 'hint', text: a.text || '' }));
      (a.rules || []).forEach(function (r) {
        box.appendChild(el('div', { class: 'vrow', id: 'policeAlertRule_' + r.rule, text:
          r.rule + ' \u00b7 ' + (r.words || '') + ' \u00b7 ' + r.chapter + ' v' + r.version +
          ' \u00b7 ' + (r.says || '') + ' \u00b7 evidence: ' + (r.evidence || '') }));
      });
      pc.appendChild(box);
    });
    pc.appendChild(el('button', { class: 'btn ghost', type: 'button', id: 'policeDeliver',
      onclick: async function () {
        await route('police', { action: 'deliver', ids: waiting.map(function (a) { return a.id; }) });
        await loadStrategy();
        toast('Shown. They will not be shown again.');
      } }, ['Show me these now']));
  }
  const run = S.policeRun || {};
  /* only the held-back alerts are said here: what is waiting is already the line above */
  if ((run.held || []).length) {
    pc.appendChild(el('p', { class: 'src', id: 'policeRunLine', text: run.why }));
  }

  /* the days he publishes on: picking them is the one step that starts the missed-day check */
  const cad = seen.cadence || { days: [], choices: [], set: false };
  const cc = el('div', { class: 'prow', id: 'policeCadence' });
  cc.appendChild(el('div', { class: 'src', text: 'Publishing days' }));
  if (!cad.set) {
    cc.appendChild(el('div', { class: 'hint', id: 'policeCadenceLine', text: cad.why || '' }));
    const picked = S.cadencePick || [];
    cc.appendChild(chips((cad.choices || []).map(function (c) { return { id: c.id, label: c.label }; }),
      picked, function (id) {
        const at = picked.indexOf(id);
        S.cadencePick = at >= 0 ? picked.filter(function (x) { return x !== id; }) : picked.concat([id]);
        render();
      }));
    cc.appendChild(el('button', { class: 'btn ghost', type: 'button', id: 'policeCadenceSave',
      onclick: async function () {
        const r = await route('police', { action: 'set-cadence', days: S.cadencePick || [] });
        if (!r.ok) { toast(r.why || 'Those days were not kept.'); return; }
        await loadStrategy();
        toast('Kept. Rook counts a planned day that passes with nothing published.');
      } }, ['These are the days I publish']));
  } else {
    /* the days themselves, each with its date: two Thursdays in one month must not read as one */
    ((seen.missed && seen.missed.missed) || []).forEach(function (m, i) {
      cc.appendChild(el('div', { class: 'hint bad', id: 'policeMissed_' + i,
        text: 'Nothing was published on ' + m.day + ', ' + m.date + '.' }));
    });
    if (!((seen.missed && seen.missed.missed) || []).length) {
      cc.appendChild(el('div', { class: 'src', id: 'policeMissed',
        text: (seen.missed && seen.missed.why) || 'No planned publishing day passed empty.' }));
    }
  }
  pc.appendChild(cc);

  pc.appendChild(el('div', { class: 'aimgroup', text: 'The posts already read, checked' }));
  pc.appendChild(el('p', { class: 'hint', text:
    'Nothing is sent yet. This is what the checks would have said about the posts Rook has read, so you ' +
    'can accept or reject each rule before any alert exists.' }));
  if (!(pol.posts || []).length) {
    pc.appendChild(el('p', { class: 'hint', id: 'policeEmpty',
      text: pol.why || 'No post has been read yet, so there is nothing to check.' }));
  } else {
    (pol.posts || []).forEach(function (row, i) {
      const p = row.post || {};
      const box = el('div', { class: 'prow', id: 'policePost_' + i });
      box.appendChild(el('div', { class: 'src', text:
        (p.platform || 'a platform') + ' · ' + (p.at || '') + (p.url ? ' · ' + p.url : '') }));
      if (p.image) {
        const im = el('img', { src: p.image, alt: 'the post' });
        im.style.cssText = 'max-width:220px;border-radius:8px;border:1px solid var(--line);margin:6px 0';
        box.appendChild(im);
      }
      box.appendChild(el('div', { class: 'hint', text: p.text || '' }));
      (row.violations || []).forEach(function (v) {
        box.appendChild(el('div', { class: 'vrow', id: 'policeV_' + i + '_' + v.rule, text:
          v.rule + ' · ' + (v.says || '') + ' · evidence: ' + (v.evidence || '') }));
      });
      if (!(row.violations || []).length) {
        /* "nothing broken" is only true of the rules that were actually run, so the count and the ones
           that were not run are in the same line rather than a correction further down the card */
        box.appendChild(el('div', { class: 'src', id: 'policeClean_' + i, text:
          'Nothing broken by the ' + checkable.length + ' rule' + (checkable.length === 1 ? '' : 's') +
          ' that can be checked' + (notCheckable
            ? '. ' + notCheckable + ' more cannot be checked yet, and they are listed below.'
            : '.') }));
      }
      pc.appendChild(box);
    });
  }
  const yes = pol.accepted || [];
  pc.appendChild(el('div', { class: 'aimgroup', text: 'The rules that can be checked' }));
  checkable.forEach(function (r) {
    const on = yes.indexOf(r.id) >= 0;
    pc.appendChild(el('div', { class: 'row', id: 'policeRule_' + r.id }, [
      el('div', { class: 'src', text: r.id + ' · ' + r.words + ' · ' + r.chapter + ' v' + r.version }),
      el('button', { class: 'chip', type: 'button', 'aria-pressed': String(on),
                     onclick: function () { return decideRule(r.id, !on); } }, [on ? 'On' : 'Off'])]));
  });
  pc.appendChild(el('div', { class: 'aimgroup', text: 'Not checkable yet, and why' }));
  (pol.rules || []).filter(function (r) { return r.status !== 'checkable'; }).forEach(function (r) {
    pc.appendChild(el('div', { class: 'src', id: 'policeCant_' + r.id, text:
      r.id + ' · ' + r.words + ' · ' + (r.why || 'no check for this rule yet') }));
  });
  s.appendChild(pc);
  return s;
}

/* ------------------------------------------------------------------ shell */

const STEPS = [
  ['today', 'Today'], ['strategy', 'Strategy'], ['readings', 'Readings'], ['piece', 'Piece'], ['judgment', 'Judgment'],
  ['plan', 'Plan'], ['gate', 'Gate'], ['record', 'Record'], ['review', 'Review'], ['market', 'Market'],
  ['knowledge', 'Knowledge'], ['health', 'Health'], ['setup', 'Setup']
];

/* what the update card prints comes from the last check, kept in settings by the window that made
   it: read again whenever the card is about to be looked at, so the line is never a stale one */
function loadUpdateStatus() {
  return window.rook.update.status().then(function (us) {
    S.update = Object.assign(S.update || {}, { folder: (us && us.folder) || '',
      feed: (us && us.feed) || '', kept: (us && us.kept) || '',
      last_check: (us && us.last_check) || null });
    if (S.screen === 'setup') render();
  });
}

function go(screen) {
  S.screen = screen;
  if (screen === 'review' && !S.growth) {
    loadGrowth().catch(function () {});
  }
  if (screen === 'strategy' && !S.strategy) {
    loadStrategy().catch(function () {});
  }
  if (screen === 'readings' && !S.reader) {
    loadReader().catch(function () {});
  }
  if (screen === 'readings' && !S.vault) {
    loadVault().catch(function () {});
  }
  if (screen === 'record' && S.brandKit === undefined) {
    loadBrandKit().catch(function () {});
  }
  if (screen === 'record' && !S.bank) {
    loadBank('').catch(function () {});
    route('phrases', { action: 'search', q: '' }).then(function (r) { S.phrases = r; render(); })
      .catch(function () {});
  }
  if (screen === 'knowledge') { loadKnowledge(); return; }
  if (screen === 'health') { loadHealth(); return; }
  if (screen === 'market') {
    loadMarket().catch(function () {});
  }
  if (screen === 'setup') {
    /* the reminder is kept by the window that stays open, so the screen asks it every time rather
       than trusting what was read at start: a fire since then has to show up here */
    loadReminder().then(function () { render(); });
    /* the update card prints what the last check found, so the last check is asked for again when
       the screen opens: a check made after the app started has to reach the card, not just settings */
    loadUpdateStatus().catch(function () {});
  }
  if (screen === 'piece' && !S.layers) {
    /* the layer table is read once, when the screen opens, not on every render */
    loadLayers().then(function () { render(); });
  }
  render();
}

function render() {
  const main = document.getElementById('main');
  const keep = {};
  ['pWords', 'gateWords', 'gateCaption', 'phQ', 'bankQ', 'bkName', 'bkKind', 'bkLicence', 'bkDate', 'bkFrom', 'bkPath', 'rStrangers', 'rRepeats', 'rObjection', 'mTheme', 'jrReach', 'jrEng', 'jrSource', 'jrDate', 'jrOrigin',
   'jr_likes', 'jr_comments', 'jr_shares', 'jr_saves', 'gatePath', 'gateText', 'shTitle', 'shUrl', 'shQuote',
   'shClaim', 'shTest', 'rClient', 'rGoal', 'rScores', 'rNo', 'rDate', 'pBudget'].forEach(function (id) {
    const n = document.getElementById(id);
    if (n) keep[id] = n.value;
  });
  const sel = document.getElementById('jrPid');
  if (sel) keep.jrPid = sel.value;
  main.innerHTML = '';
  const nav = document.getElementById('steps');
  nav.innerHTML = '';
  /* One way in. While a new piece is being made, the nav carries only the two screens that belong to
     it and a way back to everything else: eleven buttons that all look equally first is the maze he
     described. The other screens are not gone, they stop competing with the first step. */
  const inFlow = !!S.newPiece;
  (inFlow ? STEPS.filter(function (p) { return p[0] === 'today' || p[0] === 'piece'; }) : STEPS)
    .forEach(function (pair) {
      nav.appendChild(el('button', { class: 'step', type: 'button', 'aria-current': String(S.screen === pair[0]),
        onclick: function () { go(pair[0]); } }, [pair[1]]));
    });
  if (inFlow) {
    nav.appendChild(el('button', { class: 'step', type: 'button', id: 'navAllScreens',
      onclick: function () { S.newPiece = false; render(); } }, ['All screens']));
  } else {
    nav.appendChild(el('button', { class: 'step newpiece', type: 'button', id: 'navNewPiece',
      onclick: function () { startNewPiece(); } }, ['New piece']));
  }
  let screen;
  if (S.coreError) screen = screenCoreDown();
  else if (S.screen === 'strategy') screen = screenStrategy();
  else if (S.screen === 'readings') screen = screenReadings();
  else if (S.screen === 'piece') screen = screenPiece();
  else if (S.screen === 'judgment') screen = screenJudgment();
  else if (S.screen === 'plan') screen = screenPlan();
  else if (S.screen === 'gate') screen = screenGate();
  else if (S.screen === 'record') screen = screenRecord();
  else if (S.screen === 'review') screen = screenReview();
  else if (S.screen === 'market') screen = screenMarket();
  else if (S.screen === 'knowledge') screen = screenKnowledge();
  else if (S.screen === 'health') screen = screenHealth();
  else if (S.screen === 'setup') screen = screenSetup();
  else screen = screenToday();
  main.appendChild(screen);
  Object.keys(keep).forEach(function (id) {
    const n = document.getElementById(id);
    if (n && keep[id]) n.value = keep[id];
  });
  document.getElementById('ver').textContent = (S.version ? ('Version ' + S.version.version) : '…');
  const report = document.getElementById('updateReport');
  if (report) {
    const said = updateReportLine(S.updateReport);
    report.textContent = '';
    report.style.display = said ? 'flex' : 'none';
    if (said) {
      report.appendChild(el('span', { id: 'updateReportLine', text: said }));
      report.appendChild(el('button', { class: 'btn ghost', type: 'button', id: 'updateReportDone',
        style: 'margin-left:10px', onclick: async function () {
          await window.rook.update.clearStatus();
          S.updateReport = '';
          render();
        } }, ['Dismiss']));
    }
  }
  if (S.screen === 'judgment') wireCalcClicks();
}

function screenCoreDown() {
  const s = el('div', { class: 'screen' });
  s.appendChild(el('h1', { text: 'Rook could not start its core' }));
  s.appendChild(card('What happened', 'Nothing was lost. Your record is a file on this machine, and it is untouched.',
    [el('p', { class: 'hint', text: String(S.coreError || 'The core did not answer.') }),
     el('p', { class: 'hint', text: 'The screens cannot show a number until the core runs. Everything else in the window still works.' }),
     el('button', { class: 'btn', type: 'button', onclick: function () { S.coreError = null; boot(); } }, ['Try again'])]));
  return s;
}

/* the gate answers in two shapes: the check route sends rows, and the check made when a piece
   is logged sends breaks and unchecked. Both are shown, and a break is never silently dropped. */
function gateRows(g) {
  if (!g) return [];
  if (g.rows) return g.rows;
  const rows = [];
  (g.breaks || []).forEach(function (b) {
    rows.push({ verdict: 'outside', check: b.short || b.line || ('rule ' + b.rule),
                found: (b.kind === 'locked' ? 'locked rule ' : 'rule ') + b.rule, source: '' });
  });
  (g.unchecked || []).forEach(function (u) {
    rows.push({ verdict: 'could not', check: 'could not check: ' + (u.needs || ''),
                found: 'rule ' + u.rule, source: '' });
  });
  return rows;
}

function wireCalcClicks() {
  const head = document.getElementById('main');
  if (!head || head.dataset.wired) return;
  head.dataset.wired = '1';
  head.addEventListener('click', function (ev) {
    const ref = ev.target.closest('.calcref');
    if (!ref) return;
    const line = ref.closest('.j');
    const det = line && line.querySelector('details.arithmetic');
    if (!det) return;
    det.open = true;
    const row = det.querySelector('.tri[data-calc="' + ref.dataset.c + '"]');
    if (row) { row.classList.add('hit'); row.scrollIntoView({ block: 'center' }); setTimeout(function () { row.classList.remove('hit'); }, 2400); }
  });
}

async function loadBriefSet() {
  S.briefs = await api('brief-set', { count: S.pieceCount, platform: S.platform, lang: S.lang,
    shape: S.piece.shape });
  if (!(S.briefs && S.briefs.ok) || !((S.briefs || {}).briefs || []).length) {
    /* nothing to offer today: the single brief still answers why */
    await loadBrief();
  }
}

/* The aims have four states and the card says which one it is in: reading them now, loaded, nothing
   loaded yet, or the read failed with its reason. A draw that lands in the middle of the read shows
   "reading", never a closed card claiming there is no brand - he would be told something false
   about his own folder. */
/* The aim card's state, written as a table instead of grown by accretion.

   Four states, six events, one sentence each. The card prints the sentence of whatever state it is
   in, so a draw can never print nothing, and only "none" prints the closed sentence. The two reads -
   the start answer and the layer table - are independent events: every event has a defined next
   state from every state, so no ordering of them can leave the card stuck. */
const AIM_STATES = ['reading', 'loaded', 'none', 'failed'];
const AIM_EVENTS = ['draw', 'start-answered-with-aims', 'start-answered-empty', 'start-failed',
                    'load-succeeded', 'load-failed'];
const AIM_SENTENCE = {
  reading: 'Reading the aims from the brand now. The four questions open as soon as they arrive.',
  loaded: 'Four questions, in order. The steps of this post come after them, and each one is written for it.',
  none: 'Closed: no brand kit is inside Rook yet, so there are no aims to pick from. Bring the chapters ' +
        'in on the Strategy screen and this card opens.',
  failed: 'The aims could not be read: '
};
/* state + event -> the next state. Every state answers every event, which is the point: nothing is
   left to an ordering assumption between the two reads. */
const AIM_TABLE = {
  reading: { 'draw': 'reading', 'start-answered-with-aims': 'loaded', 'start-answered-empty': 'none',
             'start-failed': 'failed', 'load-succeeded': 'reading', 'load-failed': 'failed' },
  loaded:  { 'draw': 'loaded', 'start-answered-with-aims': 'loaded', 'start-answered-empty': 'none',
             'start-failed': 'failed', 'load-succeeded': 'reading', 'load-failed': 'failed' },
  none:    { 'draw': 'none', 'start-answered-with-aims': 'loaded', 'start-answered-empty': 'none',
             'start-failed': 'failed', 'load-succeeded': 'reading', 'load-failed': 'failed' },
  failed:  { 'draw': 'failed', 'start-answered-with-aims': 'loaded', 'start-answered-empty': 'none',
             'start-failed': 'failed', 'load-succeeded': 'reading', 'load-failed': 'failed' }
};
/* A read that never answers must end as a failure with its reason, well inside the bridge's own
   timeout, so the card says something true and can be asked again. */
const AIM_READ_TIMEOUT_MS = 15000;
function withTimeout(promise, ms, what) {
  return new Promise(function (resolve, reject) {
    let done = false;
    const t = setTimeout(function () {
      if (done) return;
      done = true;
      reject(new Error(what + ' did not answer in ' + Math.round(ms / 1000) + ' seconds.'));
    }, ms);
    Promise.resolve(promise).then(function (v) {
      if (done) return;
      done = true; clearTimeout(t); resolve(v);
    }, function (e) {
      if (done) return;
      done = true; clearTimeout(t); reject(e);
    });
  });
}

function aimNext(state, event) {
  const row = AIM_TABLE[state] || AIM_TABLE.reading;
  return row[event] || state;
}
function aimSentence(state, why) {
  const base = AIM_SENTENCE[state] || AIM_SENTENCE.none;
  return state === 'failed' ? base + (why || 'the reason was not written down.') : base;
}
/* one event in, the next state and its sentence out */
function aimState(state, event, why, data) {
  const phase = aimNext(state && state.phase, event);
  const d = data || {};
  const w = String(why || '');
  return { phase: phase, why: w, hint: aimSentence(phase, w),
           tree: phase === 'reading' ? [] : (d.tree || []),
           aims: phase === 'reading' ? [] : (d.aims || []),
           earlier: phase === 'reading' ? [] : (d.earlier || []) };
}
/* the state the card draws from: the one kept, or one derived from the answer already in hand.
   The four questions are read at launch, so a card drawn before any event can still say the truth
   about the answer that is sitting in S.start. */
function aimStateNow() {
  if (S.aimsState) return S.aimsState;
  if (S.start) return aimState(null, aimStartEvent(S.start), aimStartWhy(S.start), aimStartData(S.start));
  return aimState(null, 'draw');
}

/* which event a start answer is: aims in it, an answer with none, or a read that failed */
function aimStartEvent(start) {
  if (!start) return 'start-failed';
  const steps = start.steps || [];
  const aimStep = steps.filter(function (x) { return x.id === 'aim'; })[0] || null;
  if (!aimStep) return 'start-failed';
  return aimStep.aim_loaded ? 'start-answered-with-aims' : 'start-answered-empty';
}
function aimStartWhy(start) {
  const steps = (start && start.steps) || [];
  const aimStep = steps.filter(function (x) { return x.id === 'aim'; })[0] || {};
  return aimStep.aim_gate || (start && start.why) || '';
}
function aimStartData(start) {
  const steps = (start && start.steps) || [];
  const aimStep = steps.filter(function (x) { return x.id === 'aim'; })[0] || {};
  return { tree: aimStep.aim_groups || [], aims: aimStep.aims || [], earlier: aimStep.aim_earlier || [] };
}
/* the suite drives the table itself, so every cell is proved without a window */
window.rookAimTable = { states: AIM_STATES, events: AIM_EVENTS, next: aimNext, sentence: aimSentence,
                        run: aimState, eventOf: aimStartEvent };
/* the read's own deadline, so the suite can prove a read that never answers ends in a failure */
window.rookAimRead = { withTimeout: withTimeout, timeoutMs: AIM_READ_TIMEOUT_MS,
                       inFlight: function () { return !!layersInFlight; } };
/* what the card's state actually is, for a run that has to say why it is stuck */
window.rookAimDebug = function () {
  return JSON.stringify({ phase: (S.aimsState && S.aimsState.phase) || null, start: !!S.start,
                          asking: !!S.aimsAsking, tries: S.aimsTries || 0, inFlight: !!layersInFlight,
                          screen: S.screen, layers: !!S.layers, hint: (S.aimsState && S.aimsState.hint) || null });
};
/* One read at a time. The screen and the card's own guard both want the answers, and starting two
   reads let whichever answer landed last decide the card - a slow or empty second answer overwrote a
   good first one. A second caller joins the read already in flight. */
let layersInFlight = null;
function loadLayers() {
  if (layersInFlight) return layersInFlight;
  layersInFlight = (async function () {
    try {
      if (!S.start) {
        S.aimsState = aimState(S.aimsState, 'draw');
        try {
          S.start = await withTimeout(route('start', { action: 'steps' }), AIM_READ_TIMEOUT_MS,
                                      'The aims read');
          S.aimsState = aimState(S.aimsState, aimStartEvent(S.start), aimStartWhy(S.start), aimStartData(S.start));
          /* the picker is rebuilt from the answer that just arrived, never from the empty start a
             mid-load draw saw */
          S.aims = null;
        } catch (e) {
          /* a read that does not answer is a failure with its reason, not an endless "reading" */
          S.aimsState = aimState(S.aimsState, 'start-failed', (e && e.message) || 'it did not answer.');
        }
        render();
      } else if (!S.aimsState) {
        /* the answer was already in hand before this call: derive the state from it rather than
           leave the card reading for ever */
        S.aimsState = aimState(null, aimStartEvent(S.start), aimStartWhy(S.start), aimStartData(S.start));
      }
      try {
        S.layers = await api('layers', { piece_type: S.layerType || 'design post',
                                         pid: (S.layerPiece && S.layerPiece.pid) || '' });
        try { S.lastRun = (await window.rook.chain.lastRun()).run; } catch (e) { /* the line stays off */ }
        try { S.connections = (await window.rook.connection.list()).connections || []; } catch (e) { /* the picker keeps what it had */ }
        if (S.layers && S.layers.piece) S.layerPiece = S.layers.piece;
      } catch (e) { /* the table is not the brand: the card keeps what it knows */ }
      try { S.sources = await api('sources', {}); } catch (e) { /* the sources card says its own gap */ }
      render();
    } finally {
      layersInFlight = null;
    }
  })();
  return layersInFlight;
}

/* what the swap helper left behind, in his words. The helper writes one word and, when it put a
   build in, the version it put in: "ok 2.6.5". */
function updateReportLine(txt) {
  const t = String(txt || '').trim();
  if (!t) return '';
  const bits = t.split(/\s+/);
  const code = String(bits[0] || '').toLowerCase();
  const ver = bits.slice(1).join(' ');
  if (code === 'ok') {
    return 'The update finished. Rook is on version ' + (ver || 'the new build') + ' now.';
  }
  if (code === 'closed') {
    return 'The update finished. Rook is on version ' + (ver || 'the new build') +
      ' now, and Rook was closed to put the files in place.';
  }
  if (code === 'rollback') {
    return 'The update did not go in cleanly, so the build it replaced was put back. Nothing of yours was touched.';
  }
  if (code === 'fail') {
    return 'The update did not go in. The build that was here is still here, and nothing of yours was touched.';
  }
  if (code === 'stillopen') {
    return 'The update did not start: Rook was still running. Quit Rook from the tray, then try again.';
  }
  if (code === 'pending') {
    return 'An update was started and did not finish. The build that was here is still here; try again.';
  }
  return 'The last update said: ' + t + '.';
}

async function loadBrandKit() {
  try { S.brandKit = await route('brand-kit', {}); } catch (e) { S.brandKit = { ok: false }; }
}

/* Load one kit folder. The aims come with the four questions and the layer table is read once, so
   both are dropped and read again: the list and the prompts follow the brand he just loaded. */
/* One folder, two doors: the strategy card asks for it with nothing and gets the picker, and the kit
   card hands one in from its own field. Both end in the same load, so the aims, the prompts and the
   strategy are all read from the folder he chose. */
async function loadKitFolder(folder) {
  let path = String(folder || '').trim();
  const fromPicker = !path;
  if (fromPicker) {
    /* the same shape of answer as the strategy door: {ok, path}. The whole answer is not a folder. */
    let pick = null;
    try { pick = await window.rook.pickFolder(); } catch (e) { pick = null; }
    if (!pick || !pick.ok || !pick.path) { toast('Nothing was chosen.'); return null; }
    path = String(pick.path);
  }
  /* the strategy card asks with nothing and goes through the strategy route's own load-kit, which is
     the door that route was built and tested with; the kit card hands in a folder from its field */
  const r = fromPicker
    ? await route('strategy', { action: 'load-kit', path: path })
    : await route('brand-kit', { action: 'load', folder: path });
  if (!r || !r.ok) {
    toast((r && r.why) || 'That folder has no brand.json in it, so nothing was loaded.');
    return r;
  }
  S.brandKit = r;
  S.kitLoaded = r;
  S.start = null;
  S.aims = null;
  S.aimsState = aimState(S.aimsState, 'load-succeeded');
  S.layers = null;
  /* His pillars and topics come in with his kit, and the screens read them from the state. Without
     this fetch the Piece screen still says no owner pillar is loaded after his own kit was just
     loaded, which is a false statement about his folder. */
  try { S.state = await api('state'); } catch (e) { /* the screens keep the state they had */ }
  toast('The brand is loaded from that folder. The aims are read from it now.');
  if (S.screen === 'piece') await loadLayers();
  if (S.screen === 'strategy' && S.strategy) await loadStrategy();
  render();
  return r;
}

async function loadBrief() {
  const a = (S.state && S.state.assignment) || {};
  S.brief = await api('brief', { pillar: a.pillar || null, topic: a.topic || null, platform: S.platform, lang: S.lang });
}

window.rookToast = function (msg) { toast(msg); };
/* the suite drives the line the last update left, so the test proves the same code path the launch
   uses instead of a copy of it */
window.rookUpdateReport = function (txt) { S.updateReport = String(txt || ''); render(); };

/* the line inside #main that is painted before this script runs. Every step of the start writes
   what it is doing, so a slow start reads as a slow start instead of a blank window, and a start
   that never finishes says so where he is looking. */
function startLine(text, stuck) {
  /* every step goes to the console, which main.js writes into startup.log by name: the next log
     names the step that stalled instead of leaving us to guess */
  try { console.log('[start] ' + text); } catch (e) {}
  const n = document.getElementById('firstPaintLine');
  if (!n) return;
  n.textContent = text;
  if (stuck) {
    const box = document.getElementById('firstPaint');
    if (box && !document.getElementById('startRetry')) {
      const b = el('button', { class: 'btn', type: 'button', id: 'startRetry',
        onclick: function () { location.reload(); } }, ['Try again']);
      box.appendChild(b);
    }
  }
}

async function boot() {
  let step = 'the window';
  /* if the start has not finished in 20 seconds, the window says which step it is waiting on
     rather than looking dead. It does not fail the screen: the step may still answer. */
  const watchdog = setTimeout(function () {
    startLine('This is taking longer than it should. Rook is still waiting on ' + step +
      '. Nothing is lost; it will carry on as soon as that answers.', true);
  }, 20000);
  try {
  startLine('Reading the version.');
  S.version = await window.rook.version();
  step = 'the background run';
  startLine('Checking the background run.');
  try {
    const u = await window.rook.update.status();
    S.update = Object.assign(S.update || {}, { status: u.status || '', progress: u.progress || null,
                                               folder: u.folder || '', feed: u.feed || '',
                                               kept: u.kept || '' });
  } catch (e) {}
  const w = await window.rook.worker.status();
  S.worker = w.status;
  try { const sd = await window.rook.selfdev.status(); S.selfdev = sd.status; } catch (e) { S.selfdev = {}; }
  S.login = await window.rook.worker.loginGet();
  step = 'your record';
  startLine('Reading your record.');
  S.state = await api('state');
  step = 'today';
  startLine('Reading today.');
  S.today = await api('today');
  step = 'notifications';
  startLine('Checking notifications.');
  S.notify = await window.rook.notify.status();
  await loadReminder();
  step = 'the update folder';
  startLine('Checking the update folder.');
  const us = await window.rook.update.status();
  S.update = Object.assign(S.update || {}, { folder: (us && us.folder) || '',
    feed: (us && us.feed) || '', kept: (us && us.kept) || '',
    last_check: (us && us.last_check) || null });
  if (S.screen === 'setup') render();
  /* the word the swap helper left on its way out: said here, once, on the launch after it ran,
     rather than behind a button on Setup that he has to know about */
  /* a swap that was started and never finished leaves its mark and no word: said too, so a helper
     that died on the way leaves a sentence instead of silence */
  S.updateReport = (us && us.status) || ((us && us.pending) ? 'pending' : '');
  step = 'the briefs';
  startLine('Reading the briefs.');
  await loadBriefSet();
  /* the checks run on every launch; a failure shows as one quiet line, never a modal */
  step = 'the engine';
  startLine('Checking the engine.');
  const sc = await api('self-check');
  if (sc && sc.ok === false) {
    S.check = sc;
    const bad = (sc.lines || []).filter(function (l) { return !l.ok; });
    const bar = document.getElementById('health');
    if (bar) {
      bar.textContent = 'Check failed: ' + (bad[0] ? bad[0].check : 'see Setup');
      bar.style.display = 'inline-block';
      bar.onclick = function () { go('setup'); };
    }
  }
  } catch (e) {
    S.coreError = String((e && e.message) || e);
  } finally {
    clearTimeout(watchdog);
  }
  if (S.state && S.state.ok === false) S.coreError = S.state.error || 'The core did not answer.';
  /* the screen is drawn whatever happened above: a start that failed ends on a screen that says
     what failed, never on the line it was painted with */
  try {
    render();
  } catch (e) {
    startLine('Rook could not draw its screens: ' + String((e && e.message) || e) +
      '. This is a fault in Rook, not in your record.', true);
  }
}

boot();
