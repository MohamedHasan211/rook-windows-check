'use strict';
/* Rook's screens. English chrome; the organ names are the only Arabic.
   Every decision is a pick. Free text survives only where the value cannot be a list:
   a number he reads off a platform, the name or link of a piece, a date, and his own
   words about the brand. */

const S = { version: null, state: null, screen: 'today', lang: 'eg_ar', platform: 'instagram',
            brief: null, check: null, update: null, piece: { pillar: null, topic: null, shape: 'post',
            colors: [], published: false }, notify: null, gate: null };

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

function organLine(key) {
  const map = (S.state && S.state.organs && S.state.organs.map) || {};
  const o = map[key];
  if (!o) return null;
  return el('div', { class: 'organ' }, [
    el('b', { dir: 'rtl', text: o.ar }),
    el('span', { text: '· ' + o.state }),
    o.note ? el('span', { text: '· ' + o.note }) : null
  ]);
}
function chips(options, selected, onpick, multi) {
  const box = el('div', { class: 'chips' });
  options.forEach(function (o) {
    const on = multi ? (selected || []).indexOf(o.id) >= 0 : o.id === selected;
    box.appendChild(el('button', { class: 'chip', type: 'button', 'aria-pressed': String(on),
      onclick: function () { onpick(o.id, o); } }, [o.label]));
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
function field(label, input) { return el('div', { class: 'field' }, [el('label', { text: label }), input]); }
function num(id, placeholder) { return el('input', { type: 'number', id: id, min: '0', placeholder: placeholder || 'not recorded yet' }); }
function txt(id, placeholder) { return el('input', { type: 'text', id: id, placeholder: placeholder || '' }); }
function val(id) { const n = document.getElementById(id); return n ? n.value : ''; }
/* a line that has nothing to say is null, and null is skipped: one missing piece of the
   state must not blank the whole screen */
function add(parent, node) { if (node) parent.appendChild(node); return parent; }

/* ------------------------------------------------------------------ today */

function screenToday() {
  const st = S.state || {};
  const t = S.today || {};
  const a = t.assignment || st.assignment || {};
  const s = el('div', { class: 'screen' });
  s.appendChild(el('h1', { text: 'Today' }));
  const pieces = (a.numbers && a.numbers.published_total) || 0;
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
  const pc = el('div', { class: 'card' });
  pc.appendChild(el('h2', { text: 'The prompt for the piece' }));
  pc.appendChild(el('p', { class: 'hint', text: 'Pick the platform and the language the copy should come out in. Rook writes none of it: the prompt is what you take to whatever you write in.' }));
  const plats = (st.platforms || []).map(function (p) { return { id: p.id, label: p.name }; });
  if (plats.length) {
    pc.appendChild(el('h3', { text: 'Platform' }));
    pc.appendChild(chips(plats, S.platform, function (id) { S.platform = id; loadBrief().then(render); }));
  }
  const langs = (S.brief && S.brief.lang_options) || [
    { id: 'eg_ar', label: 'Egyptian Arabic' }, { id: 'msa', label: 'Modern Standard Arabic' },
    { id: 'en_eg', label: 'English for an Egyptian audience' },
    { id: 'en_intl', label: 'English for a foreign audience' },
    { id: 'franco', label: 'Arabic in Latin letters' }
  ];
  pc.appendChild(el('h3', { text: 'Language of the copy' }));
  pc.appendChild(chips(langs, S.lang, function (id) { S.lang = id; loadBrief().then(render); }));
  const b = S.brief || {};
  if (b.text) {
    pc.appendChild(el('pre', { class: 'brief', text: b.text }));
    pc.appendChild(el('div', { class: 'row', style: 'margin-top:10px' }, [
      el('button', { class: 'btn ghost', type: 'button', onclick: function () {
        navigator.clipboard.writeText(b.text).then(function () { toast('The prompt is on the clipboard.'); });
      } }, ['Copy the prompt'])
    ]));
  } else if (b.why) {
    pc.appendChild(el('p', { class: 'hint bad', text: b.why }));
  }
  s.appendChild(pc);
  return s;
}

async function answerDecision(did, answer, missing) {
  const r = await api('decision-answer', { did: did, answer: answer, missing: missing || [] });
  if (!r.ok) { toast(r.error || 'Not recorded.'); return; }
  S.answerPick = ''; S.missingPick = '';
  S.today = await api('today');
  S.state = await api('state');
  toast('Recorded. That is how the tool learns whether it was right.');
  render();
}

/* ------------------------------------------------------------------ readings */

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
  const c = card('From your own records', 'How many strangers have bought, and how many of them bought again without being chased. Numbers you already know, typed once.');
  c.appendChild(field('Strangers who bought', num('rStrangers')));
  c.appendChild(field('Repeat buyers, bought again without being chased', num('rRepeats')));
  c.appendChild(field('The day you counted them', txt('rDate', 'YYYY-MM-DD')));
  c.appendChild(el('p', { class: 'note', text: 'Source: from your own record. No page is asked for, because the number is not off a platform.' }));
  c.appendChild(field('One objection you heard (optional)', txt('rObjection', 'in his words')));
  c.appendChild(el('button', { class: 'big-btn', type: 'button', onclick: async function () {
    const r = await api('reading', { strangers: val('rStrangers'), repeats: val('rRepeats'),
      objection: val('rObjection'), date: val('rDate') });
    if (!r.ok) { toast(r.error || 'Not recorded.'); return; }
    S.state = await api('state');
    S.today = await api('today');
    toast('Recorded.');
    go('today');
  } }, ['Save the numbers']));
  s.appendChild(c);
  return s;
}

/* ------------------------------------------------------------------ piece */

function screenPiece() {
  const st = S.state || {};
  const pillars = ((st.pillars || {}).pillars) || [];
  const s = el('div', { class: 'screen' });
  s.appendChild(el('h1', { text: 'Log a piece' }));
  s.appendChild(el('p', { class: 'sub', text: 'One line per published piece. The gate reads it here, and the judgment counts it.' }));
  add(s, organLine('hand'));

  const c = card('What you published', 'Pick from your own pillars and topics. Nothing here is written for you.');
  const pil = S.piece.pillar || (pillars[0] && pillars[0].id);
  S.piece.pillar = pil;
  c.appendChild(el('h3', { text: 'Pillar' }));
  c.appendChild(chips(pillars.map(function (p) { return { id: p.id, label: p.title }; }), pil, function (id) {
    S.piece.pillar = id; S.piece.topic = null; render();
  }));
  const thePillar = pillars.filter(function (p) { return p.id === pil; })[0];
  const topics = (thePillar && thePillar.topics) || [];
  const top = S.piece.topic || (topics[0] && topics[0].id);
  S.piece.topic = top;
  if (topics.length) {
    c.appendChild(el('h3', { text: 'Topic' }));
    c.appendChild(chips(topics.map(function (t) { return { id: t.id, label: t.title }; }), top, function (id) {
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

  c.appendChild(el('h3', { text: 'The words that went on it' }));
  c.appendChild(el('p', { class: 'hint', text: 'Paste what you wrote. Rook reads it against the locked rules and writes none of it.' }));
  const ta = el('textarea', { id: 'pWords', dir: 'auto', rows: '4', placeholder: 'the words on the surface' });
  ta.style.cssText = 'width:100%;padding:11px 12px;border:1px solid var(--line);border-radius:10px;font:inherit;background:#fff';
  c.appendChild(ta);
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
    c.appendChild(field('Date', txt('rDate', 'YYYY-MM-DD')));
  }
  c.appendChild(el('button', { class: 'big-btn', type: 'button', onclick: async function () {
    const report = S.piece.shape === 'report'
      ? { client: val('rClient'), goal: val('rGoal'), scores: val('rScores'), no: val('rNo'), date: val('rDate') }
      : null;
    const r = await route('piece', {
      pillar: S.piece.pillar, topic: S.piece.topic, shape: S.piece.shape,
      platform: S.platform,
      words: document.getElementById('pWords').value, colors: S.piece.colors,
      published: S.piece.published, report: report
    });
    if (!r.ok) { toast((r.messages || [r.message || 'Not logged.'])[0]); return; }
    S.state = await api('state');
    S.gate = r.check || null;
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
    rc.appendChild(field('The date you read it', txt('jrDate', 'YYYY-MM-DD')));
    rc.appendChild(el('button', { class: 'big-btn', type: 'button', onclick: async function () {
      const r = await api('piece-reading', {
        pid: document.getElementById('jrPid').value,
        platform: readPlat || '',
        reach: val('jrReach'), engagement: val('jrEng'),
        likes: val('jr_likes'), comments: val('jr_comments'), shares: val('jr_shares'), saves: val('jr_saves'),
        source: val('jrSource'), date: val('jrDate')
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
  const pillars = ((st.pillars || {}).pillars) || [];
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
  mc.appendChild(chips(topicOpts.slice(0, 24), picked, function (id, opt) {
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
  c.appendChild(el('button', { class: 'big-btn', type: 'button', onclick: async function () {
    const r = await route('gate', { path: val('gatePath'), text: val('gateText'), platform: S.platform });
    S.gate = r;
    render();
  } }, ['Check it']));
  if (S.gate) {
    const g = S.gate;
    const box = el('div', { style: 'margin-top:14px' });
    if (g.ok === false && g.why) box.appendChild(el('p', { class: 'hint bad', text: g.why }));
    if (g.head) box.appendChild(el('p', { class: 'hint', text: g.head }));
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
            row.fix ? el('div', { class: 'src', text: row.fix }) : null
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

function screenRecord() {
  const st = S.state || {};
  const s = el('div', { class: 'screen' });
  s.appendChild(el('h1', { text: 'The record' }));
  s.appendChild(el('p', { class: 'sub', text: 'What Rook remembers, what it checks before it states a number, and the brand rules it reads.' }));
  add(s, organLine('memory'));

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
        el('div', { text: String(row[1] == null ? 0 : row[1]) })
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
  return s;
}

/* ------------------------------------------------------------------ setup (platforms, notification, self-check, update) */

function screenSetup() {
  const st = S.state || {};
  const s = el('div', { class: 'screen' });
  s.appendChild(el('h1', { text: 'Setup' }));
  s.appendChild(el('p', { class: 'sub', text: 'The accounts you open, the one notification, the checks, and the update.' }));
  add(s, organLine('arteries'));

  const r = st.reality || {};
  const pc = card('The platforms', 'Tick the ones you use. Each tick records the setup, not a read: this build cannot read a platform yet, and each row says so.');
  (r.rows || []).forEach(function (row) {
    const line = el('div', { class: 'trow' }, [
      el('div', { class: 'role', text: row.name }),
      el('div', {}, [
        el('div', { text: row.on ? 'ticked' : 'not ticked' }),
        el('div', { class: 'src', text: row.can_read ? ('read ' + (row.last_read || '')) : 'this build cannot read this platform yet' }),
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

  const specs = card('All ten platforms Rook writes specs for', 'Each row is the platform’s own page, the day it was read, and how many content types it carries. Reading an account is a different thing, and this build cannot do it.');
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

  const nc = card('The one notification', 'Local only: a Windows notification from Rook itself. Telegram stays out.');
  nc.appendChild(el('h3', { text: 'When' }));
  const times = ['06:00', '07:00', '08:00', '09:00', '18:00', '20:00'];
  nc.appendChild(chips(times.map(function (t) { return { id: t, label: t }; }), (S.notify && S.notify.time) || '', function (t) {
    window.rook.notify.set(t).then(function (res) { S.notify = res; toast('Set for ' + t + '.'); render(); });
  }));
  nc.appendChild(el('p', { class: 'note', text: 'It fires while Rook is open. Rook running its own day with nobody there is the feet, and they are not built yet.' }));
  s.appendChild(nc);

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

  const uc = card('Update', 'Rook keeps the build it replaced so it can put it back.');
  const u = S.update || {};
  uc.appendChild(el('p', { class: 'hint', text: 'This copy: ' + ((S.version && S.version.version) || '?') +
    ' · Electron ' + ((S.version && S.version.electron) || '?') }));
  /* where the update comes from is set here, in the app: a folder he chooses, or a path he types */
  uc.appendChild(el('p', { class: 'hint', text: 'The update comes from: ' +
    (u.folder ? u.folder : 'no folder is set yet, so there is nothing to check against') }));
  const uf = txt('updFolder', 'the folder that holds the update zip');
  uf.value = u.folder || '';
  uc.appendChild(field('The update folder', uf));
  uc.appendChild(el('div', { class: 'row' }, [
    el('button', { class: 'btn ghost', type: 'button', onclick: async function () {
      const pick = await window.rook.pickFolder();
      if (!pick || !pick.ok) return;
      const set = await window.rook.update.setFolder(pick.path);
      S.update = Object.assign(S.update || {}, { folder: set.update_dir || pick.path, check: null });
      toast('The update folder is set.');
      render();
    } }, ['Choose the update folder']),
    el('button', { class: 'btn ghost', type: 'button', onclick: async function () {
      const set = await window.rook.update.setFolder(val('updFolder'));
      S.update = Object.assign(S.update || {}, { folder: set.update_dir || '', check: null });
      toast(set.update_dir ? 'The update folder is set.' : 'No folder is set.');
      render();
    } }, ['Use this folder'])
  ]));
  uc.appendChild(el('div', { class: 'row' }, [
    el('button', { class: 'btn ghost', type: 'button', onclick: async function () {
      const res = await window.rook.update.check();
      S.update = Object.assign(S.update || {}, { check: res });
      toast(res.ok ? (res.update ? ('Version ' + res.update.version + ' is offered.') : 'Nothing newer is offered.') : res.error);
      render();
    } }, ['Check for an update']),
    el('button', { class: 'btn ghost', type: 'button', onclick: async function () {
      const res = await window.rook.update.status();
      toast('Installed ' + res.version + (res.status ? (' · last update: ' + res.status) : ' · no update has run here yet'));
    } }, ['What the last update did'])
  ]));
  if (u.check && !u.check.ok) uc.appendChild(el('p', { class: 'hint bad', text: u.check.error }));
  if (u.check && u.check.ok && u.check.update) {
    uc.appendChild(el('p', { class: 'hint', text: 'Version ' + u.check.update.version + ' · ' + Math.round((u.check.update.size || 0) / 1048576) + ' MB' }));
    uc.appendChild(el('button', { class: 'big-btn', type: 'button', onclick: async function () {
      const f = await window.rook.update.fetch(u.check.update);
      if (!f.ok) { toast(f.error || 'The download failed.'); return; }
      const a2 = await window.rook.update.apply({ appDir: f.appDir });
      toast(a2.ok ? 'Rook is closing to put the new build in. It starts again on its own.' : (a2.error || 'The swap did not start.'));
    } }, ['Install it']));
  }
  s.appendChild(uc);
  return s;
}

async function runCheck() {
  const b = document.getElementById('runCheck');
  if (b) { b.disabled = true; b.textContent = 'Running…'; }
  S.check = await api('self-check');
  render();
}

/* ------------------------------------------------------------------ shell */

const STEPS = [
  ['today', 'Today'], ['readings', 'Readings'], ['piece', 'Piece'], ['judgment', 'Judgment'],
  ['plan', 'Plan'], ['gate', 'Gate'], ['record', 'Record'], ['review', 'Review'], ['setup', 'Setup']
];

function go(screen) { S.screen = screen; render(); }

function render() {
  const main = document.getElementById('main');
  const keep = {};
  ['pWords', 'rStrangers', 'rRepeats', 'rObjection', 'mTheme', 'jrReach', 'jrEng', 'jrSource', 'jrDate',
   'jr_likes', 'jr_comments', 'jr_shares', 'jr_saves', 'gatePath', 'gateText', 'shTitle', 'shUrl', 'shQuote',
   'shClaim', 'shTest', 'rClient', 'rGoal', 'rScores', 'rNo', 'rDate'].forEach(function (id) {
    const n = document.getElementById(id);
    if (n) keep[id] = n.value;
  });
  const sel = document.getElementById('jrPid');
  if (sel) keep.jrPid = sel.value;
  main.innerHTML = '';
  const nav = document.getElementById('steps');
  nav.innerHTML = '';
  STEPS.forEach(function (pair) {
    nav.appendChild(el('button', { class: 'step', type: 'button', 'aria-current': String(S.screen === pair[0]),
      onclick: function () { go(pair[0]); } }, [pair[1]]));
  });
  let screen;
  if (S.coreError) screen = screenCoreDown();
  else if (S.screen === 'readings') screen = screenReadings();
  else if (S.screen === 'piece') screen = screenPiece();
  else if (S.screen === 'judgment') screen = screenJudgment();
  else if (S.screen === 'plan') screen = screenPlan();
  else if (S.screen === 'gate') screen = screenGate();
  else if (S.screen === 'record') screen = screenRecord();
  else if (S.screen === 'review') screen = screenReview();
  else if (S.screen === 'setup') screen = screenSetup();
  else screen = screenToday();
  main.appendChild(screen);
  Object.keys(keep).forEach(function (id) {
    const n = document.getElementById(id);
    if (n && keep[id]) n.value = keep[id];
  });
  document.getElementById('ver').textContent = (S.version ? ('Version ' + S.version.version) : '…');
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

async function loadBrief() {
  const a = (S.state && S.state.assignment) || {};
  S.brief = await api('brief', { pillar: a.pillar || null, topic: a.topic || null, platform: S.platform, lang: S.lang });
}

window.rookToast = function (msg) { toast(msg); };

async function boot() {
  try {
  S.version = await window.rook.version();
  const w = await window.rook.worker.status();
  S.worker = w.status;
  S.login = await window.rook.worker.loginGet();
  S.state = await api('state');
  S.today = await api('today');
  S.notify = await window.rook.notify.status();
  const us = await window.rook.update.status();
  S.update = Object.assign(S.update || {}, { folder: (us && us.folder) || '' });
  await loadBrief();
  /* the checks run on every launch; a failure shows as one quiet line, never a modal */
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
  }
  if (S.state && S.state.ok === false) S.coreError = S.state.error || 'The core did not answer.';
  render();
}

boot();
