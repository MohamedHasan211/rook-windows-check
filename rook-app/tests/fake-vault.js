#!/usr/bin/env node
'use strict';
/* A stand-in for the Windows vault, so the vault code itself can be driven on a machine that has no
   Credential Manager. It speaks the same protocol as the PowerShell script in vault.js: the
   operation and the target in the environment, the secret on stdin, one JSON object on stdout, and
   the store is one file in a folder the test owns.

   This file is never shipped to him: it lives in tests/ and the app only reaches it when
   ROOK_VAULT_EXE points at it. */
const fs = require('fs');
const path = require('path');

const dir = process.env.ROOK_FAKE_VAULT_DIR || '';
const file = path.join(dir, 'vault.json');
const op = String(process.env.ROOK_VAULT_OP || '');
const target = String(process.env.ROOK_VAULT_TARGET || '');
const user = String(process.env.ROOK_VAULT_USER || '');

function load() {
  try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch (e) { return {}; }
}
function save(d) {
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(file, JSON.stringify(d), 'utf8');
}
function say(o) { process.stdout.write(JSON.stringify(o) + '\n'); }

let stdin = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', function (d) { stdin += d; });
process.stdin.on('end', function () {
  const d = load();
  if (op === 'status') return say({ ok: true, api: 'a stand-in vault for tests' });
  if (op === 'put') {
    let body = {};
    try { body = JSON.parse(stdin || '{}'); } catch (e) { body = {}; }
    if (!body.password) return say({ ok: false, why: 'put needs a password' });
    d[target] = { username: body.username || user, password: body.password };
    save(d);
    return say({ ok: true });
  }
  if (op === 'get') {
    if (!d[target]) return say({ ok: false, why: 'nothing stored for this platform' });
    return say({ ok: true, username: d[target].username, password: d[target].password });
  }
  if (op === 'remove') {
    if (!d[target]) return say({ ok: false, why: 'nothing stored for this platform' });
    delete d[target];
    save(d);
    return say({ ok: true });
  }
  if (op === 'list') {
    return say({ ok: true, items: Object.keys(d).map(function (t) { return { target: t, username: d[t].username }; }) });
  }
  return say({ ok: false, why: 'unknown operation' });
});
