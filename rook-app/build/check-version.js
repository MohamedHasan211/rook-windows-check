#!/usr/bin/env node
/* check-version.js - the number the package is named with and the number package.json says must match.

   What happened on 17 December: package.json went to 2.6.7 and rook-app/VERSION stayed 2.6.6, and the
   build takes the number from VERSION, so the whole package named itself 2.6.6 and the app inside it
   reported 2.6.6 - the updater would have offered the same version for ever. The number is written in
   more than one place, and this comparison is what stops the two drifting apart unnoticed.

   burhan_engine.py has its own VERSION (the engine's number, not the app's): it is printed on the line
   so it is visible, and it is not part of the comparison.

   Usage: node build/check-version.js [appDir]   (default: the app folder above build) */
'use strict';
const fs = require('fs');
const path = require('path');

const appDir = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '..');

function read(file, what) {
  try { return fs.readFileSync(file, 'utf8'); }
  catch (e) { throw new Error('could not read ' + what + ' at ' + file + ': ' + ((e && e.message) || e)); }
}

let version = '';
let pkgVersion = '';
let engineVersion = '';
try {
  version = String(read(path.join(appDir, 'VERSION'), 'rook-app/VERSION')).split('\n')[0].trim();
  const pkg = JSON.parse(read(path.join(appDir, 'package.json'), 'rook-app/package.json'));
  pkgVersion = String((pkg && pkg.version) || '').trim();
  const eng = read(path.join(appDir, 'core', 'burhan-engine', 'burhan_engine.py'), 'burhan_engine.py');
  const m = eng.match(/^VERSION\s*=\s*["']([^"']+)["']/m);
  engineVersion = m ? m[1] : '';
} catch (e) {
  console.error('version check could not run: ' + ((e && e.message) || e));
  process.exit(2);
}

console.log('version: rook-app/VERSION=' + (version || '(empty)') +
            ' rook-app/package.json=' + (pkgVersion || '(empty)') +
            ' burhan-engine=' + (engineVersion || '(not found)') +
            ' (the engine number is a different number and is not compared)');

if (!version || !pkgVersion) {
  console.error('version check failed: one of the two numbers is missing, so the package cannot say what it is');
  process.exit(1);
}
if (version !== pkgVersion) {
  console.error('version check failed: rook-app/VERSION says ' + version +
                ' and rook-app/package.json says ' + pkgVersion +
                ' - the build names the package from VERSION, so they have to be the same number');
  process.exit(1);
}
console.log('the package will be named ' + version + ' (taken from rook-app/VERSION), and both files agree');
