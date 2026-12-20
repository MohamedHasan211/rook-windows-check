'use strict';
/* Rook's vault: the one place a password exists.

   Where the secret lives: the Windows Credential Manager, as a generic credential whose target name
   is `Rook:<platform>` and whose user name is the account he typed. Credential Manager encrypts each
   credential with DPAPI against his Windows account, so nothing is written to the app folder, the
   data folder, a log or a record, and a copy of the app folder on another machine holds nothing.

   How it is reached: `powershell.exe` with the script carried in -EncodedCommand, so no script file
   sits in the app folder to be edited and there is no quoting to get wrong. The operation and the
   target come in the environment; the secret comes in on stdin, never in argv, because argv is
   visible to every process on the machine.

   What this module will not do: log anything, put a secret in an error message, or return a secret
   to the screens. `list()` carries names and platforms only. `get()` is for the sign-in driver in
   main.js and for nothing else.

   The honest limit, which the app states where he types the password: anything running as his
   Windows user can ask Credential Manager for these credentials. The protection is his Windows
   account, not Rook. */
const { spawn } = require('child_process');

const PREFIX = 'Rook:';
const TIMEOUT_MS = 20000;

/* The script. One JSON object on stdout, always; nothing about the secret ever goes into it except
   the secret itself on a `get`. Every failure names a step, not a value. */
const PS = `
$ErrorActionPreference = 'Stop'
$sig = @'
using System;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
public static class RookCred {
  [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
  public struct CREDENTIAL {
    public int Flags;
    public int Type;
    public string TargetName;
    public string Comment;
    public System.Runtime.InteropServices.ComTypes.FILETIME LastWritten;
    public int CredentialBlobSize;
    public IntPtr CredentialBlob;
    public int Persist;
    public int AttributeCount;
    public IntPtr Attributes;
    public string TargetAlias;
    public string UserName;
  }
  [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
  public static extern bool CredWrite(ref CREDENTIAL credential, int flags);
  [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
  public static extern bool CredRead(string target, int type, int flags, out IntPtr credential);
  [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
  public static extern bool CredDelete(string target, int type, int flags);
  [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
  public static extern bool CredEnumerate(string filter, int flags, out int count, out IntPtr credentials);
  [DllImport("advapi32.dll", SetLastError = true)]
  public static extern void CredFree(IntPtr buffer);
  /* A record read back is read field by field, not with Marshal.PtrToStructure: on PowerShell 5.1
     that call throws MethodInvocationException on this struct (the Windows run of 17 December said
     so at the line that called it), and a record is only four fields. The offsets are the
     documented CREDENTIAL layout, computed from the pointer size so 32-bit is right too:
     Flags, Type, TargetName, Comment, LastWritten (FILETIME, 8 bytes), CredentialBlobSize,
     CredentialBlob, Persist, AttributeCount, Attributes, TargetAlias, UserName. */
  public static readonly int OTarget, OUser, OBlobSize, OBlob;
  static RookCred() {
    int sz = IntPtr.Size;
    OTarget = 8;
    int oComment = OTarget + sz;
    int oLast = oComment + sz;
    OBlobSize = oLast + 8;
    OBlob = OBlobSize + 4 + (sz == 8 ? 4 : 0);
    int oPersist = OBlob + sz;
    int oAttrCount = oPersist + 4;
    int oAttrs = oAttrCount + 4;
    int oAlias = oAttrs + sz;
    OUser = oAlias + sz;
  }
  private static string Str(IntPtr p) { return p == IntPtr.Zero ? "" : Marshal.PtrToStringUni(p); }
  public static string TargetOf(IntPtr p) { return Str(Marshal.ReadIntPtr(p, OTarget)); }
  public static string UserOf(IntPtr p) { return Str(Marshal.ReadIntPtr(p, OUser)); }
  public static string SecretOf(IntPtr p) {
    int n = Marshal.ReadInt32(p, OBlobSize);
    if (n <= 0) return "";
    string s = Marshal.PtrToStringUni(Marshal.ReadIntPtr(p, OBlob), n / 2);
    return s == null ? "" : s;
  }
}
'@
function Say($o) { [Console]::Out.WriteLine(($o | ConvertTo-Json -Compress -Depth 4)) }
$step = 'start'
# the operation is read before anything is compiled: if the compile is what fails, the catch still
# has to know whether a secret was in scope before it decides what it may quote
$op = [string]$env:ROOK_VAULT_OP
try {
  $step = 'add-type'
  Add-Type -TypeDefinition $sig -ErrorAction Stop
  $target = [string]$env:ROOK_VAULT_TARGET
  $user = [string]$env:ROOK_VAULT_USER
  if ($op -eq 'selftest') {
    # the script parsed, the C# compiled and the types resolve. Nothing is read and nothing is
    # written, and no secret is in scope, so this is the one operation that may quote the error:
    # a run that fails here has to name the call that failed, not just say 'could not be reached'.
    $step = 'new-object'
    $probe = New-Object -TypeName 'RookCred+CREDENTIAL'
    $step = 'type-literal'
    $t = [RookCred+CREDENTIAL]
    $step = 'say'
    Say @{ ok = $true; api = 'Windows Credential Manager (advapi32 CredRead/CredWrite), DPAPI per user';
           type = [string]$t.FullName; instance = [string]$probe.GetType().Name }
    exit 0
  }
  if ($op -eq 'status') {
    $step = 'status'
    $ptr = [IntPtr]::Zero
    $found = [RookCred]::CredRead('Rook:__probe__', 1, 0, [ref]$ptr)
    if ($ptr -ne [IntPtr]::Zero) { [RookCred]::CredFree($ptr) }
    Say @{ ok = $true; api = 'Windows Credential Manager (advapi32 CredRead/CredWrite), DPAPI per user' }
    exit 0
  }
  if ($op -eq 'put') {
    $step = 'put:read-stdin'
    $raw = [Console]::In.ReadToEnd()
    $body = $raw | ConvertFrom-Json
    $secret = [string]$body.password
    if (-not $secret) { Say @{ ok = $false; why = 'put needs a password' }; exit 0 }
    $bytes = [Text.Encoding]::Unicode.GetBytes($secret)
    $blob = [Runtime.InteropServices.Marshal]::AllocHGlobal($bytes.Length)
    [Runtime.InteropServices.Marshal]::Copy($bytes, 0, $blob, $bytes.Length)
    $cred = New-Object -TypeName 'RookCred+CREDENTIAL'
    $cred.Type = 1
    $cred.TargetName = $target
    $cred.UserName = [string]$body.username
    $cred.CredentialBlob = $blob
    $cred.CredentialBlobSize = $bytes.Length
    $cred.Persist = 2
    $ok = [RookCred]::CredWrite([ref]$cred, 0)
    $code = [Runtime.InteropServices.Marshal]::GetLastWin32Error()
    [Runtime.InteropServices.Marshal]::FreeHGlobal($blob)
    if (-not $ok) { Say @{ ok = $false; why = 'CredWrite refused'; code = $code }; exit 0 }
    Say @{ ok = $true }
    exit 0
  }
  if ($op -eq 'get') {
    $step = 'get'
    $ptr = [IntPtr]::Zero
    $ok = [RookCred]::CredRead($target, 1, 0, [ref]$ptr)
    if (-not $ok) { Say @{ ok = $false; why = 'nothing stored for this platform' }; exit 0 }
    if ($ptr -eq [IntPtr]::Zero) { Say @{ ok = $false; why = 'the vault answered with no record' }; exit 0 }
    $step = 'get:read'
    $who = [RookCred]::UserOf($ptr)
    $secret = [RookCred]::SecretOf($ptr)
    [RookCred]::CredFree($ptr)
    Say @{ ok = $true; username = [string]$who; password = [string]$secret }
    exit 0
  }
  if ($op -eq 'remove') {
    $step = 'remove'
    $ok = [RookCred]::CredDelete($target, 1, 0)
    if (-not $ok) { Say @{ ok = $false; why = 'nothing stored for this platform' }; exit 0 }
    Say @{ ok = $true }
    exit 0
  }
  if ($op -eq 'list') {
    $step = 'list'
    $count = 0
    $ptr = [IntPtr]::Zero
    $ok = [RookCred]::CredEnumerate('Rook:*', 0, [ref]$count, [ref]$ptr)
    if (-not $ok) { Say @{ ok = $true; items = @() }; exit 0 }
    $items = @()
    for ($i = 0; $i -lt $count; $i++) {
      $one = [Runtime.InteropServices.Marshal]::ReadIntPtr($ptr, $i * [IntPtr]::Size)
      if ($one -eq [IntPtr]::Zero) { continue }
      $items += @{ target = [string][RookCred]::TargetOf($one); username = [string][RookCred]::UserOf($one) }
    }
    [RookCred]::CredFree($ptr)
    Say @{ ok = $true; items = @($items) }
    exit 0
  }
  Say @{ ok = $false; why = 'unknown operation' }
} catch {
  # the step is always reported. The message is reported only where no secret is in scope, because a
  # parser error can quote its input and its input may be a password.
  $safe = @('selftest', 'status', 'list')
  $inner = ''
  if ($_.Exception.InnerException) { $inner = [string]$_.Exception.InnerException.GetType().Name }
  $out = @{ ok = $false; why = 'the vault could not be reached'; step = $step;
            error = [string]$_.Exception.GetType().Name; inner = $inner;
            line = [int]$_.InvocationInfo.ScriptLineNumber }
  if ($safe -contains $op) { $out.message = [string]$_.Exception.Message }
  Say $out
}
`;

function encoded() {
  return Buffer.from(PS, 'utf16le').toString('base64');
}

function exe() {
  return process.env.ROOK_VAULT_EXE || 'powershell.exe';
}

function command() {
  const e = exe();
  /* a stand-in is a .js file. A .js path is not a program on Windows, and process.execPath inside
     Electron is the Electron binary, not node: spawning it with a script starts a second app, which
     answers nothing and looks exactly like a vault that hung. ELECTRON_RUN_AS_NODE makes that same
     binary behave as node, on every platform. */
  if (/\.js$/i.test(e)) {
    return { file: process.execPath, before: [e], env: { ELECTRON_RUN_AS_NODE: '1' } };
  }
  return { file: e, before: [], env: {} };
}

function run(op, opts) {
  opts = opts || {};
  return new Promise(function (resolve) {
    const env = Object.assign({}, process.env, {
      ROOK_VAULT_OP: op,
      ROOK_VAULT_TARGET: opts.target || '',
      ROOK_VAULT_USER: opts.username || ''
    });
    /* a secret is only ever on stdin */
    delete env.ROOK_VAULT_SECRET;
    const args = process.platform === 'win32' || process.env.ROOK_VAULT_EXE
      ? ['-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-EncodedCommand', encoded()]
      : ['-NoProfile', '-NonInteractive', '-EncodedCommand', encoded()];
    let child;
    try {
      const cmd = command();
      const childEnv = Object.assign({}, env, cmd.env);
      child = spawn(cmd.file, cmd.before.concat(args), { env: childEnv, windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'] });
    } catch (e) {
      return resolve({ ok: false, why: 'the vault could not be reached' });
    }
    let out = '';
    let err = '';
    let done = false;
    const finish = function (r) {
      if (done) return;
      done = true;
      clearTimeout(timer);
      resolve(r);
    };
    const timer = setTimeout(function () {
      try { child.kill(); } catch (e) {}
      /* no secret can be in this sentence, because it is built here */
      finish({ ok: false, why: 'the vault did not answer in ' + Math.round(TIMEOUT_MS / 1000) + ' seconds' });
    }, TIMEOUT_MS);
    child.stdout.setEncoding('utf8');
    child.stdout.on('data', function (d) { out += d; });
    child.stderr.setEncoding('utf8');
    /* stderr is read and thrown away: a parser error can quote the input, and the input is a secret */
    child.stderr.on('data', function (d) { err += d; if (err.length > 4000) err = err.slice(-4000); });
    child.on('error', function () { finish({ ok: false, why: 'the vault could not be reached' }); });
    child.on('exit', function (code) {
      const line = out.trim().split('\n').filter(function (l) { return l.trim().charAt(0) === '{'; }).pop();
      let parsed = null;
      try { parsed = line ? JSON.parse(line) : null; } catch (e) { parsed = null; }
      if (!parsed) {
        return finish({ ok: false, why: 'the vault answered nothing it could read',
                        code: typeof code === 'number' ? code : -1 });
      }
      /* the script names the call it failed in `step`. Without it the message is only 'the vault
         could not be reached' and says nothing about why, which is what happened on PowerShell 5.1. */
      if (parsed && parsed.ok === false && parsed.step && String(parsed.why || '').indexOf(parsed.step) < 0) {
        parsed = Object.assign({}, parsed, { why: String(parsed.why || 'the vault could not be reached') + ' (' + parsed.step + ')' });
      }
      finish(parsed);
    });
    try {
      if (opts.secret != null) child.stdin.write(JSON.stringify({ username: opts.username || '', password: opts.secret }));
      child.stdin.end();
    } catch (e) {
      finish({ ok: false, why: 'the vault could not be given the password' });
    }
  });
}

function target(platform) {
  return PREFIX + String(platform || '').trim().toLowerCase();
}

function platformOf(t) {
  const s = String(t || '');
  return s.indexOf(PREFIX) === 0 ? s.slice(PREFIX.length) : '';
}

function clean(platform) {
  const p = String(platform || '').trim().toLowerCase();
  return /^[a-z][a-z0-9._-]{0,30}$/.test(p) ? p : '';
}

/* what the script said when it failed: the call, the exception's type and its line. Never the
   message for an operation with a secret in scope, because a parser error can quote its input. */
function saidNothing(r) {
  const parts = [];
  if (r && r.step) parts.push('step: ' + r.step);
  if (r && r.error) parts.push('error: ' + r.error);
  if (r && r.inner) parts.push('inner: ' + r.inner);
  if (r && r.line) parts.push('line: ' + r.line);
  return parts.length ? ' · ' + parts.join(' · ') : '';
}

module.exports = {
  /* the script compiles and its types resolve, with no secret and no vault access. A machine with
     no Credential Manager can still prove this much, and the Windows runner proves it every run. */
  selfTest: async function () {
    const r = await run('selftest', {});
    if (r && r.ok) return { ok: true, api: r.api || 'Windows Credential Manager', type: r.type || '' };
    /* everything the script said, so the run names the call that failed instead of swallowing it */
    const parts = [];
    if (r && r.step) parts.push('step: ' + r.step);
    if (r && r.error) parts.push('error: ' + r.error);
    if (r && r.message) parts.push('message: ' + r.message);
    if (r && r.line) parts.push('line: ' + r.line);
    return { ok: false, why: ((r && r.why) || 'the script did not run') +
      (parts.length ? ' · ' + parts.join(' · ') : ' · the script said nothing at all'),
      detail: r || null };
  },

  /* is there a vault on this machine, and which one */
  status: async function () {
    const r = await run('status', {});
    return r && r.ok ? { ok: true, api: r.api || 'Windows Credential Manager' }
      : { ok: false, why: (r && r.why) || 'the vault could not be reached' };
  },

  /* store one password for one platform. Nothing is returned but whether it worked. */
  put: async function (platform, username, secret) {
    const p = clean(platform);
    if (!p) return { ok: false, why: 'A password needs a platform Rook can read.' };
    if (!secret) return { ok: false, why: 'There is no password to store.' };
    const r = await run('put', { target: target(p), username: String(username || ''), secret: String(secret) });
    return r && r.ok ? { ok: true, platform: p }
      : { ok: false, why: ((r && r.why) || 'the vault refused it') + saidNothing(r) };
  },

  /* the secret, for the sign-in driver only. Never sent to a screen, never logged. */
  get: async function (platform) {
    const p = clean(platform);
    if (!p) return { ok: false, why: 'A password needs a platform Rook can read.' };
    const r = await run('get', { target: target(p) });
    if (!r || !r.ok) return { ok: false, why: ((r && r.why) || 'nothing stored for this platform') + saidNothing(r) };
    return { ok: true, platform: p, username: String(r.username || ''), password: String(r.password || '') };
  },

  /* what Rook holds, by platform and account name, and never by value */
  list: async function () {
    const r = await run('list', {});
    if (!r || !r.ok) return { ok: false, why: ((r && r.why) || 'the vault could not be read') + saidNothing(r), items: [] };
    const items = (r.items || []).map(function (it) {
      return { platform: platformOf(it && it.target), username: String((it && it.username) || '') };
    }).filter(function (it) { return !!it.platform; });
    return { ok: true, items: items };
  },

  remove: async function (platform) {
    const p = clean(platform);
    if (!p) return { ok: false, why: 'A password needs a platform Rook can read.' };
    const r = await run('remove', { target: target(p) });
    return r && r.ok ? { ok: true, platform: p }
      : { ok: false, why: ((r && r.why) || 'the vault refused') + saidNothing(r) };
  },

  /* the target name, for a test that checks nothing else leaks */
  targetName: target
};
