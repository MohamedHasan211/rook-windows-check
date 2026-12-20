'use strict';
/* Builds Rook the way Rakza is built: take the Electron win32-x64 release, unpack
   it, put the app in resources/app, and produce two zips.

     Rook-Setup-<version>.zip   the whole program, for the first install
     Rook-App-<version>.zip     only the app folder, for updates from inside the app

   No electron-builder, no installer framework: files, as in Rakza. */
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const https = require('https');
const { execFileSync } = require('child_process');
const { makeManifest } = require('./make-manifest');
const { extractZip } = require('./unzip');
const { ensureEmbed } = require('./fetch-python');

const ROOT = path.join(__dirname, '..');
const CACHE = path.join(__dirname, 'cache');
const OUT = path.join(__dirname, 'out');
const ELECTRON_VERSION = process.env.ROOK_ELECTRON || '45.6.2';
const ELECTRON_URL = 'https://github.com/electron/electron/releases/download/v' +
  ELECTRON_VERSION + '/electron-v' + ELECTRON_VERSION + '-win32-x64.zip';

const APP_FILES = ['main.js', 'preload.js', 'connect.js', 'updater.js', 'bridge.js', 'worker.js', 'monitor.js', 'selfdev.js', 'vault.js', 'signin.js', 'package.json', 'VERSION',
                   'ui', 'seed', 'brand-src', 'platforms', 'tools', 'core', 'vendor',
                   /* the suite travels with the app: the gate that decides whether Rook may change
                      itself runs it, and a gate whose suite is not in the build refuses everything */
                   'tests'];

function log(m) { console.log('[build] ' + m); }

function download(url, file) {
  return new Promise(function (resolve, reject) {
    const tmp = file + '.part';
    const out = fs.createWriteStream(tmp);
    log('downloading ' + url);
    https.get(url, function (res) {
      if (res.statusCode >= 300 && res.statusCode < 400 && res.headers.location) {
        res.resume();
        return download(res.headers.location, file).then(resolve, reject);
      }
      if (res.statusCode !== 200) { res.resume(); return reject(new Error('HTTP ' + res.statusCode)); }
      let bytes = 0;
      res.on('data', function (c) { bytes += c.length; });
      res.pipe(out);
      out.on('finish', function () { out.close(function () { fs.renameSync(tmp, file); log('downloaded ' + (bytes / 1048576).toFixed(1) + ' MB'); resolve(file); }); });
    }).on('error', reject);
  });
}

function unzip(zip, dir) {
  extractZip(zip, dir, ['electron.exe', path.join('resources', 'default_app.asar')]);
}

function zipDir(dir, outFile) {
  fs.rmSync(outFile, { force: true });
  if (process.platform === 'win32') {
    execFileSync('powershell.exe', ['-NoProfile', '-Command',
      'Compress-Archive -Path "' + path.join(dir, '*') + '" -DestinationPath "' + outFile + '" -Force']);
  } else {
    execFileSync('zip', ['-q', '-r', outFile, '.'], { cwd: dir });
  }
  const st = fs.statSync(outFile);
  return { file: outFile, bytes: st.size, sha256: crypto.createHash('sha256').update(fs.readFileSync(outFile)).digest('hex') };
}

function stampVersion(appDir, version) {
  const pkgFile = path.join(appDir, 'package.json');
  const pkg = JSON.parse(fs.readFileSync(pkgFile, 'utf8'));
  pkg.version = version;
  fs.writeFileSync(pkgFile, JSON.stringify(pkg, null, 2) + '\n', 'utf8');
}

/* The app must carry every local module main.js requires. A build that leaves one
   out still assembles and still matches its own manifest, so check the requires
   against the copied tree and stop the build if one is missing. */
function verifyLocalRequires(dest) {
  const seen = new Set();
  const missing = [];
  const scan = function (dir) {
    for (const name of fs.readdirSync(dir)) {
      const p = path.join(dir, name);
      const st = fs.statSync(p);
      if (st.isDirectory()) {
        if (name === 'node_modules' || name === 'python') continue;
        if (path.dirname(p) === path.join(dest, 'core') && name === 'burhan-engine') continue;
        scan(p);
        continue;
      }
      if (!name.endsWith('.js')) continue;
      const text = fs.readFileSync(p, 'utf8');
      const re = /require\('\.\/([A-Za-z0-9_\-]+)'\)/g;
      let m;
      while ((m = re.exec(text))) {
        const target = path.join(path.dirname(p), m[1]);
        if (!seen.has(target)) {
          seen.add(target);
          const ok = fs.existsSync(target + '.js') || fs.existsSync(target) ||
                     fs.existsSync(path.join(target, 'index.js'));
          if (!ok) missing.push(path.relative(dest, target));
        }
      }
    }
  };
  scan(dest);
  if (missing.length) throw new Error('the build left out local modules: ' + missing.join(', '));
  log('local requires: ' + seen.size + ' checked, all present');
}

function copyApp(dest) {
  fs.mkdirSync(dest, { recursive: true });
  for (const name of APP_FILES) {
    const src = path.join(ROOT, name);
    if (!fs.existsSync(src)) throw new Error('the app is missing ' + name);
    fs.cpSync(src, path.join(dest, name), {
      recursive: true,
      filter: function (p) { return !/[\\/](__pycache__|node_modules|\.git)$/.test(p); }
    });
  }
  return dest;
}

async function main() {
  fs.mkdirSync(CACHE, { recursive: true });
  fs.mkdirSync(OUT, { recursive: true });
  const version = fs.readFileSync(path.join(ROOT, 'VERSION'), 'utf8').split('\n')[0].trim();
  log('version ' + version);

  const embed = await ensureEmbed(ROOT, log);
  log('interpreter ready: ' + embed);

  const ezip = path.join(CACHE, 'electron-v' + ELECTRON_VERSION + '-win32-x64.zip');
  if (!fs.existsSync(ezip) || fs.statSync(ezip).size < 50000000) await download(ELECTRON_URL, ezip);

  const stage = path.join(OUT, 'Rook-' + version);
  fs.rmSync(stage, { recursive: true, force: true });
  unzip(ezip, stage);
  log('electron unpacked');

  const electronExe = path.join(stage, 'electron.exe');
  if (!fs.existsSync(electronExe)) throw new Error('electron.exe is not where it should be after unpacking');
  fs.renameSync(electronExe, path.join(stage, 'Rook.exe'));

  const res = path.join(stage, 'resources');
  fs.rmSync(path.join(res, 'default_app.asar'), { force: true });
  const appDir = path.join(res, 'app');
  fs.rmSync(appDir, { recursive: true, force: true });
  copyApp(appDir);
  stampVersion(appDir, version);
  verifyLocalRequires(appDir);
  log('app assembled in resources/app · package.json version stamped ' + version);

  const doc = makeManifest(appDir, version);
  log('manifest: ' + Object.keys(doc.files).length + ' files');

  const payload = zipDir(appDir, path.join(OUT, 'Rook-App-' + version + '.zip'));
  log('update payload: ' + path.basename(payload.file) + ' · ' +
      (payload.bytes / 1048576).toFixed(1) + ' MB · sha256 ' + payload.sha256.slice(0, 16) + '…');

  if (process.env.ROOK_PAYLOAD_ONLY === '1') {
    log('payload only: the setup zip was skipped');
    fs.writeFileSync(path.join(OUT, 'build.json'), JSON.stringify({
      version: version, electron: ELECTRON_VERSION, python: '3.12.8 embeddable',
      built: new Date().toISOString(), payload: payload, setup: null,
      files: Object.keys(doc.files).length }, null, 1), 'utf8');
    return;
  }
  const setup = zipDir(stage, path.join(OUT, 'Rook-Setup-' + version + '.zip'));
  log('setup package: ' + path.basename(setup.file) + ' · ' +
      (setup.bytes / 1048576).toFixed(1) + ' MB · sha256 ' + setup.sha256.slice(0, 16) + '…');

  const summary = {
    version: version,
    electron: ELECTRON_VERSION,
    python: '3.12.8 embeddable',
    built: new Date().toISOString(),
    payload: payload,
    setup: setup,
    files: Object.keys(doc.files).length
  };
  fs.writeFileSync(path.join(OUT, 'build.json'), JSON.stringify(summary, null, 1), 'utf8');
  console.log(JSON.stringify(summary, null, 1));
}

main().catch(function (e) { console.error('BUILD FAILED: ' + (e && e.stack || e)); process.exit(1); });
