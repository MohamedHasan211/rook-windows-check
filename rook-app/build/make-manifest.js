'use strict';
/* One list of every file in the app folder with its sha256 and size.

   The window checks the installed folder against it at start, the self-check
   verifies it on his machine, and the updater uses it to prove the swap. */
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

function walk(root, dir, out) {
  for (const name of fs.readdirSync(dir).sort()) {
    const full = path.join(dir, name);
    const st = fs.statSync(full);
    if (st.isDirectory()) {
      if (name === 'node_modules' || name === '.git' || name === '__pycache__' ||
          name === 'build' || name === 'MANIFEST.json') continue;
      walk(root, full, out);
    } else {
      if (name === 'MANIFEST.json') continue;
      const rel = path.relative(root, full).replace(/\\/g, '/');
      out[rel] = {
        sha256: crypto.createHash('sha256').update(fs.readFileSync(full)).digest('hex'),
        bytes: st.size
      };
    }
  }
  return out;
}

function makeManifest(appDir, version) {
  const files = walk(appDir, appDir, {});
  const doc = { version: version, built: new Date().toISOString(), files: files };
  fs.writeFileSync(path.join(appDir, 'MANIFEST.json'), JSON.stringify(doc, null, 1), 'utf8');
  return doc;
}

function verifyManifest(appDir) {
  const doc = JSON.parse(fs.readFileSync(path.join(appDir, 'MANIFEST.json'), 'utf8'));
  const bad = [];
  for (const rel of Object.keys(doc.files)) {
    const full = path.join(appDir, rel.split('/').join(path.sep));
    try {
      const h = crypto.createHash('sha256').update(fs.readFileSync(full)).digest('hex');
      if (h !== doc.files[rel].sha256) bad.push(rel);
    } catch (e) { bad.push(rel + ' (missing)'); }
  }
  return { ok: bad.length === 0, files: Object.keys(doc.files).length, bad: bad };
}

module.exports = { makeManifest: makeManifest, verifyManifest: verifyManifest };

if (require.main === module) {
  const appDir = process.argv[2] || path.join(__dirname, '..');
  const version = fs.readFileSync(path.join(appDir, 'VERSION'), 'utf8').split('\n')[0].trim();
  const doc = makeManifest(appDir, version);
  console.log('MANIFEST.json: ' + Object.keys(doc.files).length + ' files, version ' + version);
}
