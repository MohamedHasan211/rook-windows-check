'use strict';
/* Proves the bridge, without a window: start the core, ask it three things,
   print what came back. This is the same bridge module main.js uses. */
const path = require('path');
const os = require('os');
const fs = require('fs');
const { createBridge } = require('../bridge');

const appDir = path.join(__dirname, '..');
const dataDir = process.env.ROOK_DATA || path.join(os.tmpdir(), 'rook-smoke-data');
fs.mkdirSync(dataDir, { recursive: true });

const bridge = createBridge({
  appDir: appDir,
  dataDir: dataDir,
  log: function (m) { console.log('[core] ' + m); }
});

(async function () {
  const start = bridge.start();
  console.log('start:', JSON.stringify(start));
  if (!start.ok) process.exit(1);
  try {
    const ping = await bridge.call('ping');
    console.log('ping:', JSON.stringify(ping));
    const state = await bridge.call('state');
    console.log('state keys:', Object.keys(state).length,
      '| version:', state.app.version,
      '| engine:', (state.judge || {}).engine_version,
      '| pieces:', (state.judge || {}).pieces ? state.judge.pieces.length : 0);
    const sc = await bridge.call('self-check', {}, 180000);
    console.log('self-check:', sc.summary);
    sc.lines.forEach(function (l) {
      console.log('  ' + (l.ok ? 'PASS' : 'FAIL') + ' | ' + l.check + ' | ' + l.detail);
    });
    console.log('bridge status:', JSON.stringify(bridge.status()));
  } catch (e) {
    console.log('FAILED:', e.message, e.trace || '');
    process.exitCode = 1;
  } finally {
    bridge.stop();
  }
})();
