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
               has_key: !!c.key };
    });
  }

  function save(c) {
    const name = String((c && c.name) || '').trim();
    const base = trimBase(c && c.base_url);
    if (!name) return { ok: false, why: 'The connection needs a name.' };
    if (!base) return { ok: false, why: 'The connection needs a base URL.' };
    if (!/^https?:\/\//i.test(base)) return { ok: false, why: 'The base URL has to start with https://' };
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

  function get(name) {
    const row = (read(dir).connections || []).find(function (x) { return x.name === name; });
    if (!row) return null;
    return { name: row.name, provider: row.provider, base_url: row.base_url, model: row.model };
  }

  return { list: list, save: save, remove: remove, keyOf: keyOf, get: get };
}

/* one step, one request. The key goes to this URL and nowhere else. */
async function ask(conn, key, prompt, opts) {
  const f = (opts && opts.fetch) || fetch;
  const url = trimBase(conn.base_url) + '/chat/completions';
  let r;
  try {
    r = await f(url, { method: 'POST',
                       headers: { 'content-type': 'application/json',
                                  authorization: 'Bearer ' + key },
                       body: JSON.stringify({ model: conn.model || 'arena-auto',
                                              messages: [{ role: 'user', content: String(prompt || '') }] }) });
  } catch (e) {
    throw new Error('The provider could not be reached: ' + (e && e.message ? e.message : e));
  }
  const text = await r.text();
  if (!r.ok) throw new Error(providerMessage(text) || ('The provider refused the request (' + r.status + ').'));
  let data = null;
  try { data = JSON.parse(text); } catch (e) { throw new Error('The provider did not answer in JSON.'); }
  const out = (((data || {}).choices || [])[0] || {}).message;
  const content = out && (typeof out.content === 'string' ? out.content
    : Array.isArray(out.content) ? out.content.map(function (x) { return x && x.text || ''; }).join('') : '');
  if (!content || !String(content).trim()) {
    throw new Error('The provider returned nothing for this step.');
  }
  return String(content).trim();
}

async function models(conn, key, opts) {
  const f = (opts && opts.fetch) || fetch;
  const r = await f(trimBase(conn.base_url) + '/models',
                    { headers: { authorization: 'Bearer ' + key } });
  const text = await r.text();
  if (!r.ok) throw new Error(providerMessage(text) || ('The provider refused the request (' + r.status + ').'));
  let data = null;
  try { data = JSON.parse(text); } catch (e) { throw new Error('The provider did not answer in JSON.'); }
  return ((data || {}).data || []).map(function (m) { return m && m.id; }).filter(Boolean);
}

/* The run: the steps in order, each one saved as it comes back, and a stop that names the step.
   `askStep(step)` returns the words; `save(step, text)` keeps them; `check(step, text)` says whether
   the words are usable. Nothing here retries a failure into an answer. */
async function run(opts) {
  const steps = (opts && opts.steps) || [];
  const askStep = opts.askStep;
  const save = opts.save;
  const check = opts.check || function () { return { ok: true }; };
  const done = [];
  for (let i = 0; i < steps.length; i++) {
    const step = steps[i];
    if (step.answer) { done.push({ id: step.id, skipped: true }); continue; }
    let text = '';
    try {
      text = await askStep(step);
    } catch (e) {
      return { ok: false, done: done, stopped: { id: step.id, title: step.title || step.id,
                                                 why: String(e && e.message || e) } };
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

module.exports = { makeStore: makeStore, ask: ask, models: models, run: run,
                   providerMessage: providerMessage, FILE: FILE };
