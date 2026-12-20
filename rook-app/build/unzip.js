'use strict';
/* One place that unpacks an archive, because Expand-Archive has burned this project twice.

   On Windows, PowerShell 7's Archive module throws "Cannot find an overload for
   ExtractToDirectory and the argument count: 3" and can still exit 0 with an empty
   folder. So: tar.exe first (it ships with Windows 10 1803 and later and reads zip),
   then the .NET two-argument overload, and never Expand-Archive. Every extraction is
   checked for the files it was supposed to produce, so a bad unpack fails here rather
   than three steps later. */
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');

function run(cmd, args) {
  return execFileSync(cmd, args, { stdio: 'pipe' });
}

function extractZip(zip, dir, required) {
  if (!fs.existsSync(zip)) throw new Error('the archive is not there: ' + zip);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(dir, { recursive: true });
  const tried = [];
  if (process.platform === 'win32') {
    try {
      tried.push('tar.exe');
      run('tar.exe', ['-xf', zip, '-C', dir]);
    } catch (e1) {
      tried.push('ZipFile::ExtractToDirectory');
      const q = function (p) { return String(p).replace(/'/g, "''"); };
      run('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command',
        "Add-Type -AssemblyName System.IO.Compression.FileSystem; " +
        "[System.IO.Compression.ZipFile]::ExtractToDirectory('" + q(zip) + "','" + q(dir) + "')"]);
    }
  } else {
    tried.push('unzip');
    run('unzip', ['-q', '-o', zip, '-d', dir]);
  }
  const got = fs.readdirSync(dir);
  if (!got.length) {
    throw new Error('the archive unpacked to an empty folder (' + tried.join(' then ') + '): ' + zip);
  }
  (required || []).forEach(function (rel) {
    if (!fs.existsSync(path.join(dir, rel))) {
      throw new Error('the archive unpacked but ' + rel + ' is not in it (' + tried.join(' then ') + '): ' + zip);
    }
  });
  return got;
}

module.exports = { extractZip: extractZip };
