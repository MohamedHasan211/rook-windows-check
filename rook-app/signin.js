'use strict';
/* The sign-in driver: one password Rook holds, typed into the platform's own sign-in form.

   It does four things and nothing else: find the form, fill the two fields, submit it, and say what
   came back. It never types anywhere but the platform's own sign-in page (main.js checks the host
   before calling this), it never reads a value back out of the page, and it never touches a field
   other than the account and the password.

   A page it cannot find a password field on is a named failure, not a guess: a driver that hunts for
   something that looks like a form on a page it does not recognise is how a password ends up in a
   search box. */

const FILL = function (username, password) {
  return '(function(){' +
    'var USER=' + JSON.stringify(String(username || '')) + ';' +
    'var PASS=' + JSON.stringify(String(password || '')) + ';' +
    'function vis(n){if(!n)return false;var r=n.getBoundingClientRect();var s=getComputedStyle(n);' +
    'return r.width>4&&r.height>4&&s.visibility!=="hidden"&&s.display!=="none"&&!n.disabled;}' +
    'function set(n,v){var proto=(n.tagName==="TEXTAREA")?window.HTMLTextAreaElement.prototype:' +
    'window.HTMLInputElement.prototype;var d=Object.getOwnPropertyDescriptor(proto,"value");' +
    'n.focus();if(d&&d.set){d.set.call(n,v);}else{n.value=v;}' +
    'n.dispatchEvent(new Event("input",{bubbles:true}));' +
    'n.dispatchEvent(new Event("change",{bubbles:true}));}' +
    'var pw=Array.prototype.filter.call(document.querySelectorAll("input[type=password]"),vis)[0];' +
    'if(!pw)return {ok:false,why:"no password field on this page"};' +
    'var scope=pw.form||document;' +
    'var sel="input[type=text],input[type=email],input[autocomplete=username],' +
    'input[name*=user i],input[name*=email i],input[name*=login i],input[id*=user i],input[id*=email i]";' +
    'var cands=Array.prototype.filter.call(scope.querySelectorAll(sel),vis);' +
    'var user=null;for(var i=0;i<cands.length;i++){if(cands[i].compareDocumentPosition(pw)&Node.DOCUMENT_POSITION_FOLLOWING){user=cands[i];}}' +
    'if(!user&&cands.length)user=cands[0];' +
    'if(user&&USER)set(user,USER);' +
    'set(pw,PASS);' +
    'var btn=null;if(pw.form){btn=pw.form.querySelector("button[type=submit],input[type=submit],button:not([type])");}' +
    'if(!btn){var bs=Array.prototype.filter.call(document.querySelectorAll("button,input[type=submit]"),vis);btn=bs[0]||null;}' +
    'var sent=false;' +
    'try{if(pw.form&&pw.form.requestSubmit){pw.form.requestSubmit(btn&&btn.form===pw.form?btn:undefined);sent=true;}}catch(e){}' +
    'if(!sent&&btn){btn.click();sent=true;}' +
    'if(!sent){pw.dispatchEvent(new KeyboardEvent("keydown",{key:"Enter",keyCode:13,which:13,bubbles:true}));sent=true;}' +
    'return {ok:true,user:!!user,sent:sent};' +
    '})()';
};

const STILL_HAS_PASSWORD_FIELD =
  '(function(){var n=document.querySelectorAll("input[type=password]");' +
  'for(var i=0;i<n.length;i++){var r=n[i].getBoundingClientRect();' +
  'if(r.width>4&&r.height>4)return true;}return false;})()';

/* The phrases a platform uses when it will not take the password. Kept short and specific: a false
   "wrong password" on a good password would send him to change a password that works. */
const REFUSED = [
  /wrong password/i, /incorrect password/i, /password (?:you entered )?(?:is|was) incorrect/i,
  /password you entered is incorrect/i, /couldn't find your account/i, /could not find your account/i,
  /check your password/i, /invalid (?:password|credentials|username)/i, /login (?:failed|was unsuccessful)/i,
  /the password you entered/i, /try again/i,
  /\u0643\u0644\u0645\u0629 \u0627\u0644\u0645\u0631\u0648\u0631 \u063a\u064a\u0631 \u0635\u062d\u064a\u062d\u0629/i,
  /\u062e\u0637\u0623 \u0641\u064a \u0643\u0644\u0645\u0629 \u0627\u0644\u0645\u0631\u0648\u0631/i
];

function refusedIn(text) {
  const t = String(text || '');
  for (const re of REFUSED) {
    if (re.test(t)) return true;
  }
  return false;
}

/* fill and submit through a page object that has .js(code) — the reader window's webContents, in the
   app, and a stand-in in a test */
async function fillAndSubmit(page, username, password) {
  if (!page || typeof page.js !== 'function') return { ok: false, why: 'there was no page to sign in on' };
  let r = null;
  try {
    r = await page.js(FILL(username, password));
  } catch (e) {
    return { ok: false, why: 'the sign-in form could not be filled' };
  }
  if (!r || r.ok !== true) return { ok: false, why: (r && r.why) || 'the sign-in form could not be filled' };
  return { ok: true, user: !!r.user, sent: !!r.sent };
}

async function stillAsking(page) {
  try {
    return !!(await page.js(STILL_HAS_PASSWORD_FIELD));
  } catch (e) {
    return false;
  }
}

module.exports = { fillAndSubmit: fillAndSubmit, refusedIn: refusedIn, stillAsking: stillAsking };
