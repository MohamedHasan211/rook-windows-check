'use strict';
/* Puts the interpreter that travels with the app into core/python/.

   The official CPython embeddable package for Windows: files only, no installer,
   no PyInstaller, no Windows build machine needed. Pinned by sha256 so the same
   interpreter is the same bytes on every machine that builds Rook. */
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const https = require('https');

const VERSION = '3.12.8';
const URL = 'https://www.python.org/ftp/python/' + VERSION + '/python-' + VERSION + '-embed-amd64.zip';
const SHA256 = '8d3f33be9eb810f23c102f08475af2854e50484b8e4e06275e937be61ce3d2fb';
const CACHE = path.join(__dirname, 'cache');

function download(url, file) {
  return new Promise(function (resolve, reject) {
    const tmp = file + '.part';
    const out = fs.createWriteStream(tmp);
    https.get(url, function (res) {
      if (res.statusCode >= 300 && res.statusCode < 400 && res.headers.location) {
        res.resume();
        return download(res.headers.location, file).then(resolve, reject);
      }
      if (res.statusCode !== 200) { res.resume(); return reject(new Error('HTTP ' + res.statusCode + ' from ' + url)); }
      res.pipe(out);
      out.on('finish', function () { out.close(function () { fs.renameSync(tmp, file); resolve(file); }); });
    }).on('error', reject);
  });
}

function sha256(file) {
  return crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
}

async function ensureEmbed(appDir, log) {
  log = log || console.log;
  fs.mkdirSync(CACHE, { recursive: true });
  const zip = path.join(CACHE, 'python-' + VERSION + '-embed-amd64.zip');
  if (!fs.existsSync(zip) || sha256(zip) !== SHA256) {
    log('downloading ' + URL);
    await download(URL, zip);
  }
  const got = sha256(zip);
  if (got !== SHA256) throw new Error('the interpreter download does not match its pinned sha256 (' + got + ')');
  log('interpreter: python ' + VERSION + ' embeddable, sha256 ' + got.slice(0, 16) + '…');

  const dest = path.join(appDir, 'core', 'python');
  fs.rmSync(dest, { recursive: true, force: true });
  fs.mkdirSync(dest, { recursive: true });
  const tmp = path.join(CACHE, 'unpack-' + VERSION);
  fs.rmSync(tmp, { recursive: true, force: true });
  fs.mkdirSync(tmp, { recursive: true });
  const { execFileSync } = require('child_process');
  if (process.platform === 'win32') {
    execFileSync('powershell.exe', ['-NoProfile', '-Command',
      'Expand-Archive -LiteralPath "' + zip + '" -DestinationPath "' + tmp + '" -Force']);
  } else {
    execFileSync('unzip', ['-q', '-o', zip, '-d', tmp]);
  }
  for (const f of fs.readdirSync(tmp)) {
    fs.cpSync(path.join(tmp, f), path.join(dest, f), { recursive: true });
  }

  // The path file: relative entries, so the core imports work wherever he installs it.
  const pth = [
    'python312.zip',
    '.',
    '..',
    '../burhan-engine',
    '',
    '# site stays off: this interpreter runs one core and nothing else',
    '#import site',
    ''
  ].join('\r\n');
  fs.writeFileSync(path.join(dest, 'python312._pth'), pth, 'utf8');

  const need = ['python.exe', 'python312.dll', 'python312.zip', '_ssl.pyd', 'python312._pth'];
  const missing = need.filter(function (f) { return !fs.existsSync(path.join(dest, f)); });
  if (missing.length) throw new Error('the interpreter is missing: ' + missing.join(', '));
  log('interpreter placed in core/python: ' + fs.readdirSync(dest).length + ' files');
  return dest;
}

module.exports = { ensureEmbed: ensureEmbed, VERSION: VERSION, SHA256: SHA256 };

if (require.main === module) {
  ensureEmbed(path.join(__dirname, '..')).catch(function (e) { console.error('FAILED: ' + e.message); process.exit(1); });
}
