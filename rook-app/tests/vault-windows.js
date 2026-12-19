#!/usr/bin/env node
'use strict';
/* CI only: the real Windows Credential Manager, not the stand-in.

   vault.js talks to Windows through advapi32 P/Invoke from a PowerShell -EncodedCommand script.
   The rest of the suite drives a stand-in that speaks the same protocol, so the part that actually
   touches Windows is never exercised there. This script exercises exactly that part on a Windows
   runner: it writes a throwaway credential, lists it, reads it back, checks the value is in no file
   the app wrote, deletes it, and checks it is gone.

   It writes one credential named Rook:ci-test and removes it again. Nothing else is touched.
   Run: node tests/vault-windows.js */
const fs = require('fs');
const path = require('path');
const vault = require('../vault');

const PLATFORM = 'ci-test';
const ACCOUNT = 'rook-ci';
const SECRET = 'rook-ci-throwaway-' + process.pid + '-' + Date.now();

let checks = 0;
let failed = 0;
function ok(cond, what, extra) {
  checks++;
  if (cond) { console.log('PASS ' + what); return true; }
  failed++;
  console.log('FAIL ' + what + (extra ? ' - ' + extra : ''));
  return false;
}

function filesUnder(root) {
  const out = [];
  (function walk(dir) {
    let entries = [];
    try { entries = fs.readdirSync(dir, { withFileTypes: true }); } catch (e) { return; }
    for (const e of entries) {
      const p = path.join(dir, e.name);
      try {
        if (e.isDirectory()) walk(p);
        else out.push(p);
      } catch (err) {}
    }
  })(root);
  return out;
}

(async function () {
  if (process.platform !== 'win32') {
    console.log('not Windows: the real vault cannot be exercised here');
    process.exit(2);
  }
  const st = await vault.status();
  if (!ok(st.ok === true, 'the Windows vault answers', st.why)) {
    console.log('vault-windows: ' + checks + ' checks, ' + failed + ' failed');
    process.exit(1);
  }
  console.log('     vault: ' + st.api);

  /* a leftover from an earlier run must not make this one pass by accident */
  await vault.remove(PLATFORM);

  const put = await vault.put(PLATFORM, ACCOUNT, SECRET);
  ok(put.ok === true, 'a credential was written under ' + vault.targetName(PLATFORM), put.why);

  const list = await vault.list();
  const row = (list.items || []).filter(function (i) { return i.platform === PLATFORM; })[0];
  /* the list's own reason, so a failure here says why and not only that */
  const listWhy = list.ok === false ? ('list said: ' + list.why) : ('list items: ' + JSON.stringify(list.items || []));
  ok(!!row, 'the name comes back in the list', listWhy);
  ok(!!row && row.username === ACCOUNT, 'the account name comes back in the list', listWhy);
  ok(JSON.stringify(list).indexOf(SECRET) === -1, 'the list carries no value');

  const got = await vault.get(PLATFORM);
  ok(got.ok === true, 'the credential reads back', got.why);
  ok(got.password === SECRET, 'the value read back is the value written');
  ok(got.username === ACCOUNT, 'the account read back is the account written');

  /* the value must be in the vault and nowhere else */
  const roots = [process.env.APPDATA, process.env.LOCALAPPDATA, process.env.USERPROFILE]
    .filter(function (p) { return p; })
    .map(function (p) { return path.join(p, 'Rook'); })
    .filter(function (p) { return fs.existsSync(p); });
  let hits = [];
  roots.forEach(function (r) {
    filesUnder(r).forEach(function (f) {
      let text = '';
      try { if (fs.statSync(f).size > 8 * 1024 * 1024) return; text = fs.readFileSync(f, 'utf8'); } catch (e) { return; }
      if (text.indexOf(SECRET) !== -1) hits.push(f);
    });
  });
  ok(hits.length === 0, 'the value is in no file the app wrote' + (roots.length ? ' (looked in ' + roots.join(', ') + ')' : ' (no app folder exists yet)'), hits.join(', '));

  const rm = await vault.remove(PLATFORM);
  ok(rm.ok === true, 'the credential was deleted', rm.why);

  const after = await vault.get(PLATFORM);
  ok(after.ok === false, 'reading it again says it is gone');

  const list2 = await vault.list();
  ok(!(list2.items || []).some(function (i) { return i.platform === PLATFORM; }), 'it is gone from the list too');

  console.log('vault-windows: ' + checks + ' checks, ' + failed + ' failed');
  process.exit(failed === 0 ? 0 : 1);
})().catch(function (e) {
  console.log('FAIL the round trip threw: ' + (e && e.message));
  console.log('vault-windows: ' + checks + ' checks, ' + (failed + 1) + ' failed');
  process.exit(1);
});
