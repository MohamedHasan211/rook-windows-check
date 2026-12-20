'use strict';
/* The connection, and the run that uses it.

His rule: one place where he pastes a key once. A connection has a name, the provider, the base URL,
the model and the key. The key is kept on this machine only, in the operating system's own secret
store, never in the code, never in a log, and never echoed back on screen after it is saved.

The first provider is Arena, which speaks the OpenAI shape: base URL https://api.arena.ai/v1, the key
as a bearer token, model ids from GET /v1/models, and arena-auto as the router. Any provider that
speaks the same shape works from the same fields.

A run walks the chain in order, one step at a time, and stops on the first step whose answer is
missing or malformed. It never retries a failure into an answer: the provider's own message is what he
sees. The key travels only to the provider he chose.
*/
const fs = require('fs');
const path = require('path');

const FILE = 'connections.json';

function fileIn(dir) { return path.join(dir, FILE); }

function read(dir) {
  try { return JSON.parse(fs.readFileSync(fileIn(dir), 'utf8')) || {}; } catch (e) { return {}; }
}

function write(dir, obj) {
  const f = fileIn(dir);
  const t = f + '.tmp';
  fs.writeFileSync(t, JSON.stringify(obj, null, 2), 'utf8');
  fs.renameSync(t, f);
}

function trimBase(url) { return String(url || '').trim().replace(/\/+$/, ''); }

/* what the provider itself said, so a failure is its sentence and not a guess of ours */
function providerMessage(text) {
  const raw = String(text || '').trim();
  if (!raw) return '';
  try {
    const d = JSON.parse(raw);
    const m = (d && d.error && (d.error.message || d.error)) || d.message || '';
    if (typeof m === 'string' && m.trim()) return m.trim().slice(0, 400);
  } catch (e) { /* not JSON: the body is the message */ }
  return raw.slice(0, 400);
}

function makeStore(dir, safeStorage) {
  function list() {
    return (read(dir).connections || []).map(function (c) {
      return { name: c.name, provider: c.provider, base_url: c.base_url, model: c.model,
               has_key: !!c.key, last_check: c.last_check || null };
    });
  }

  function save(c) {
    const name = String((c && c.name) || '').trim();
    const base = trimBase(c && c.base_url);
    if (!name) return { ok: false, why: 'The connection needs a name.' };
    if (!base) return { ok: false, why: 'The connection needs a base URL.' };
    /* a key is a credential: it may only travel over TLS. The one exception is this machine talking to
       itself, which is how the suite and a local model are reached. */
    const loopback = /^http:\/\/(127\.0\.0\.1|localhost|\[::1\])(:\d+)?(\/|$)/i.test(base);
    if (!/^https:\/\//i.test(base) && !loopback) {
      return { ok: false, why: 'The base URL has to start with https:// so the key is not sent in the '
                             + 'open. Only this machine (127.0.0.1 or localhost) may use http.' };
    }
    /* a connection with no model id cannot answer a single step, so it is not saved as if it could */
    if (!String((c && c.model) || '').trim()) {
      return { ok: false, why: 'The connection needs a model: the id the provider answers with, or '
                             + 'arena-auto for Arena. Without one there is nothing to send the step to.' };
    }
    const all = read(dir);
    const rows = all.connections || [];
    const at = rows.findIndex(function (x) { return x.name === name; });
    const before = at >= 0 ? rows[at] : null;
    const row = { name: name,
                  provider: String((c && c.provider) || 'openai-compatible').trim(),
                  base_url: base,
                  model: String((c && c.model) || '').trim() };
    const key = String((c && c.key) || '').trim();
    if (key) {
      let blob = null;
      try {
        if (!safeStorage.isEncryptionAvailable()) {
          return { ok: false, why: 'This machine has no secret store to keep the key in, so the key is '
                                  + 'not saved. Rook will not write a key in plain text.' };
        }
        blob = safeStorage.encryptString(key).toString('base64');
      } catch (e) {
        return { ok: false, why: 'The key could not be put in the secret store: ' + e.message };
      }
      row.key = blob;
    } else if (before && before.key) {
      row.key = before.key;                     /* saving without a key keeps the one already there */
    } else {
      return { ok: false, why: 'The connection needs a key.' };
    }
    if (at >= 0) rows[at] = row; else rows.push(row);
    write(dir, { connections: rows });
    return { ok: true, connection: { name: row.name, provider: row.provider,
                                     base_url: row.base_url, model: row.model, has_key: true } };
  }

  function remove(name) {
    const all = read(dir);
    const rows = (all.connections || []).filter(function (x) { return x.name !== name; });
    write(dir, { connections: rows });
    return { ok: true };
  }

  /* the key itself, decrypted in memory for the length of one run, and never returned to a screen */
  function keyOf(name) {
    const row = (read(dir).connections || []).find(function (x) { return x.name === name; });
    if (!row || !row.key) return '';
    try { return safeStorage.decryptString(Buffer.from(row.key, 'base64')); } catch (e) { return ''; }
  }

  /* what the provider said the last time the key was tested: kept beside the connection, so the card
     can say whether the key works without testing it again on every open */
  function setCheck(name, res) {
    const all = read(dir);
    const rows = all.connections || [];
    const row = rows.find(function (x) { return x.name === name; });
    if (!row) return { ok: false };
    row.last_check = { at: new Date().toISOString(), ok: !!(res && res.ok),
                       said: String((res && res.said) || '') };
    write(dir, { connections: rows });
    return { ok: true, last_check: row.last_check };
  }

  function lastCheck(name) {
    const row = (read(dir).connections || []).find(function (x) { return x.name === name; });
    return (row && row.last_check) || null;
  }

  function get(name) {
    const row = (read(dir).connections || []).find(function (x) { return x.name === name; });
    if (!row) return null;
    return { name: row.name, provider: row.provider, base_url: row.base_url, model: row.model };
  }

  return { list: list, save: save, remove: remove, keyOf: keyOf, get: get,
           setCheck: setCheck, lastCheck: lastCheck };
}


/* What went wrong, said in one sentence he can act on. A stop that only names the step is a stop he
   has to guess at: the key, the model, the subject and the provider's own refusal are four different
   things and he should be able to tell them apart without trying anything. */
/* The provider's own words: its JSON error message when the body is JSON, otherwise the first 200
   characters of the body as it came. Nothing is inferred from the status alone. */
function saidFromBody(body) {
  const raw = String(body || '').trim();
  if (!raw) return '';
  try {
    const d = JSON.parse(raw);
    const m = (d && d.error && (d.error.message || d.error)) || d.message || d.detail || '';
    if (typeof m === 'string' && m.trim()) return m.trim().slice(0, 400);
  } catch (e) { /* not JSON: the body itself is what it said */ }
  return raw.slice(0, 200);
}

function whyOf(err, ctx) {
  const c = ctx || {};
  const said = String((err && err.said) || (err && err.message) || '').trim();
  const kind = (err && err.kind) || 'provider';
  if (kind === 'unreachable') return 'The provider could not be reached: ' + said;
  if (kind === 'cancelled') return 'Stopped by you. Nothing after that step was sent.';
  if (kind === 'timeout') {
    return 'The provider did not answer in time (' + said + '). The step was not kept, and nothing '
      + 'after it was sent.';
  }
  if (kind === 'auth') {
    return 'The key was refused' + (c.connection ? ' for ' + c.connection : '')
      + (said ? ': ' + said : ' (401 or 403, and the provider said nothing else).');
  }
  if (kind === 'model') {
    return 'The model ' + (c.model ? '«' + c.model + '» ' : '') + 'was not found at this provider'
      + (said ? ': ' + said : ' (404).');
  }
  if (kind === 'http') {
    return 'The provider answered ' + (c.status || 'with an error') + (said ? ': ' + said : '.');
  }
  if (kind === 'empty') return said || 'The provider returned nothing for this step.';
  return said || 'The provider refused the request and said nothing.';
}

function classify(status, said, model) {
  const text = String(said || '');
  const e = new Error(text);
  e.said = text;
  if (status === 401 || status === 403) { e.kind = 'auth'; return e; }
  if (status === 404 || /model[^.]{0,40}(not found|does not exist|unknown)/i.test(text)) {
    e.kind = 'model'; return e;
  }
  e.kind = 'http';
  e.status = status;
  return e;
}


/* The piece has to be about something before a step can write about it. That is a stop with its own
   sentence, and it is checked before the provider is called, so it can never be mistaken for a key
   or a model problem. */
function preflight(piece) {
  /* the fact comes first: the post is built on what actually happened, and nothing else in the app
     knows it. Without it there is nothing to write about, whatever the subject says. */
  const fact = String((piece || {}).fact || '').trim();
  if (!fact) {
    return { ok: false,
             stopped: { id: 'fact', title: 'الحقيقة', kind: 'fact',
                        why: 'There is nothing to build the piece on yet: this piece has no fact - '
                           + 'what actually happened. Write one or two lines in the fact field, then '
                           + 'press again.' } };
  }
  const subject = String((piece || {}).subject || '').trim();
  const fallback = [((piece || {}).pillar_name || (piece || {}).pillar || ''),
                    ((piece || {}).topic_name || (piece || {}).topic || '')].filter(Boolean).join(' — ');
  if (!subject && !fallback) {
    return { ok: false,
             stopped: { id: 'subject', title: 'الموضوع', kind: 'subject',
                        why: 'There is nothing to write about yet: this piece has no subject and no '
                           + 'pillar or topic either. Pick a pillar and a topic, or write the subject.' } };
  }
  return { ok: true };
}

/* one step, one request. The key goes to this URL and nowhere else. */
async function ask(conn, key, prompt, opts) {
  const f = (opts && opts.fetch) || fetch;
  const url = trimBase(conn.base_url) + '/chat/completions';
  /* no call waits for ever: a request that hangs is a dead button, so it has a clock on it and a way
     to be stopped by him */
  const ms = Number((opts && opts.timeoutMs) || 0) || 120000;
  const ctl = new AbortController();
  const timer = setTimeout(function () { ctl.abort(); }, ms);
  if (opts && opts.signal) {
    if (opts.signal.aborted) ctl.abort();
    else opts.signal.addEventListener('abort', function () { ctl.abort(); }, { once: true });
  }
  let r;
  try {
    r = await f(url, { method: 'POST', signal: ctl.signal,
                       headers: { 'content-type': 'application/json',
                                  authorization: 'Bearer ' + key },
                       body: JSON.stringify({ model: conn.model || 'arena-auto',
                                              messages: [{ role: 'user', content: String(prompt || '') }] }) });
  } catch (e) {
    clearTimeout(timer);
    const dead = new Error(e && e.message ? e.message : String(e));
    const stopped = (e && e.name === 'AbortError');
    if (stopped) {
      dead.kind = (opts && opts.signal && opts.signal.aborted) ? 'cancelled' : 'timeout';
      dead.said = (opts && opts.signal && opts.signal.aborted)
        ? 'you stopped it'
        : ('no answer in ' + Math.round(ms / 1000) + ' seconds');
    } else {
      dead.kind = 'unreachable';
    }
    throw dead;
  }
  clearTimeout(timer);
  const text = await r.text();
  if (!r.ok) {
    /* what the provider actually said, kept whole: the sentence he reads is built from this, not
       from a guess about what a status code means */
    const e = classify(r.status, saidFromBody(text), conn.model);
    e.raw = { status: r.status, body: String(text || '').slice(0, 4000),
              headers: { 'x-arena-routing-mode': (r.headers && r.headers.get
                ? r.headers.get('x-arena-routing-mode') : '') || '' } };
    e.conn = conn.name;
    throw e;
  }
  let data = null;
  try { data = JSON.parse(text); } catch (e) { throw new Error('The provider did not answer in JSON.'); }
  /* the model the provider reports back is not the model that was asked for - Arena answers with
     "arena-router" and its own routing header - so nothing here compares the two or reads it */
  const out = (((data || {}).choices || [])[0] || {}).message;
  const content = out && (typeof out.content === 'string' ? out.content
    : Array.isArray(out.content) ? out.content.map(function (x) { return x && x.text || ''; }).join('') : '');
  if (!content || !String(content).trim()) {
    throw new Error('The provider returned nothing for this step.');
  }
  return String(content).trim();
}

/* The cheapest call there is: the model list. It answers one question, whether the key is accepted,
   and it is the question he should never have to answer by guessing. */
async function checkKey(conn, key, opts) {
  try {
    const list = await models(conn, key, opts);
    return { ok: true, said: 'The key works: the provider answered with ' + list.length + ' models.',
             models: list };
  } catch (e) {
    return { ok: false, said: whyOf(e, { connection: conn && conn.name, model: conn && conn.model }),
             kind: (e && e.kind) || 'provider' };
  }
}

async function models(conn, key, opts) {
  const f = (opts && opts.fetch) || fetch;
  const r = await f(trimBase(conn.base_url) + '/models',
                    { headers: { authorization: 'Bearer ' + key } });
  const text = await r.text();
  if (!r.ok) {
    const e = classify(r.status, providerMessage(text), conn && conn.model);
    e.conn = conn && conn.name;
    throw e;
  }
  let data = null;
  try { data = JSON.parse(text); } catch (e) { throw new Error('The provider did not answer in JSON.'); }
  return ((data || {}).data || []).map(function (m) { return m && m.id; }).filter(Boolean);
}

/* The run: the steps in order, each one saved as it comes back, and a stop that names the step.
   `askStep(step)` returns the words; `save(step, text)` keeps them; `check(step, text)` says whether
   the words are usable. Nothing here retries a failure into an answer. */
async function run(opts) {
  /* The chain is read again before every step when a reader is given: a prompt written before the
     step above it ran cannot carry what it produced, and carrying it is the whole point of the chain.
     `readChain` returns the chain as it stands now, with the answers already on the record. */
  const readChain = (opts && opts.readChain) || null;
  const steps = readChain ? [] : ((opts && opts.steps) || []);
  /* a saved connection with no model cannot answer a step: it says so before anything is sent */
  const conn = (opts && opts.connection) || null;
  if (conn && !String(conn.model || '').trim()) {
    return { ok: false, done: [],
             stopped: { id: 'connection', title: 'الاتصال', kind: 'model-missing',
                        why: 'This connection has no model: open Setup, put the model id in (arena-auto '
                           + 'for Arena) and save it again. Nothing was sent.' } };
  }
  const askStep = opts.askStep;
  const save = opts.save;
  const check = opts.check || function () { return { ok: true }; };
  const done = [];
  const total = readChain ? Number((opts && opts.total) || 0) : steps.length;
  for (let i = 0; i < (readChain ? total : steps.length); i++) {
    let step = steps[i];
    if (readChain) {
      const now = (await readChain()) || {};
      const all = now.steps || [];
      step = all[i];
      if (!step) break;
    }
    if (step.answer) { done.push({ id: step.id, skipped: true }); continue; }
    if (typeof opts.onStep === 'function') {
      try { opts.onStep(step, i + 1, total || steps.length); } catch (e) { /* the run does not depend on it */ }
    }
    let text = '';
    try {
      text = await askStep(step);
    } catch (e) {
      return { ok: false, done: done,
               stopped: { id: step.id, title: step.title || step.id,
                          why: whyOf(e, opts.ctx || {}), kind: (e && e.kind) || 'provider' } };
    }
    const verdict = check(step, text) || { ok: true };
    if (!verdict.ok) {
      return { ok: false, done: done,
               stopped: { id: step.id, title: step.title || step.id,
                          why: verdict.why || 'The answer for this step was not usable.' } };
    }
    const kept = await save(step, text);
    if (kept && kept.ok === false) {
      return { ok: false, done: done,
               stopped: { id: step.id, title: step.title || step.id,
                          why: kept.why || 'The answer could not be kept.' } };
    }
    done.push({ id: step.id, chars: String(text).length });
  }
  return { ok: true, done: done, stopped: null };
}

module.exports = { makeStore: makeStore, ask: ask, models: models, checkKey: checkKey, run: run,
                   providerMessage: providerMessage, saidFromBody: saidFromBody, whyOf: whyOf, classify: classify,
                   preflight: preflight, FILE: FILE };
