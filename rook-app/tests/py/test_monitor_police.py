# -*- coding: utf-8 -*-
"""The monitor's tick actually runs the brand police, and only counts an alert as told when the system
says it was shown.

This is a real run of monitor.js under node, with the core and the notifier replaced by fakes: the
Electron window cannot run here, but the tick itself is a plain module and the wiring is what matters -
a card that works only when he opens it is a card that does not police anything.
"""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MONITOR = os.path.join(ROOT, 'monitor.js')

DRIVER = r'''
const monitor = require(process.argv[2]);
const mode = process.argv[3];

const calls = [];
const ask = async function (action) {
  if (action === 'seen') {
    return { platforms: mode === 'noplatform' ? [] : ['instagram'] };
  }
  if (action === 'due') return { due: true };
  return { ok: true };
};
const police = async function (action, payload) {
  calls.push([action, payload || {}]);
  if (action === 'monitor') {
    return { alerts: mode === 'noalert' ? [] : [
      { id: 'al-1', post: 'instagram|p1', rules: [{ rule: 'POS-7', chapter: 'positioning', version: 2 }] }] };
  }
  if (action === 'missed') {
    return { missed: mode === 'noplatform' ? [{ date: '2026-12-14', day: 'Monday' }] : [] };
  }
  return { ok: true };
};
const notify = async function (alerts) { calls.push(['notify', alerts.length]); return mode !== 'notshown'; };
const notifyMissed = async function (days) { calls.push(['notifyMissed', days.length]); return true; };
const read = async function () { calls.push(['read', 0]); return { ok: true }; };

monitor.tick({ ask: ask, windowOpen: function () { return true; }, read: read,
               police: police, notify: notify, notifyMissed: notifyMissed, log: function () {} })
  .then(function (out) { console.log(JSON.stringify({ calls: calls, out: out })); });
'''

def run(mode):
    f = tempfile.NamedTemporaryFile('w', suffix='.js', delete=False)
    f.write(DRIVER)
    f.close()
    p = subprocess.run(['node', f.name, MONITOR, mode], capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit('the tick did not run: ' + (p.stderr or '')[-800:])
    return json.loads(p.stdout)

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

# ---- an alert that was shown is delivered, so it never comes back
r = run('alert')
names = [c[0] for c in r['calls']]
check('monitor' in names, 'the tick never asks the brand police to check what it read: %r' % (names,))
check('deliver' in names, 'an alert that was shown was not marked told: %r' % (names,))
delivered = [c for c in r['calls'] if c[0] == 'deliver'][0][1]
check(delivered.get('ids') == ['al-1'], 'the wrong alert was marked told: %r' % (delivered,))

# ---- an alert the system did not show stays waiting
r = run('notshown')
names = [c[0] for c in r['calls']]
check('monitor' in names and 'deliver' not in names,
      'an alert the system did not show was marked told: %r' % (names,))

# ---- with no platform signed in, the missed publishing days are still checked
r = run('noplatform')
names = [c[0] for c in r['calls']]
check('missed' in names and 'told-missed' in names,
      'a missed publishing day was not told when no platform was signed in: %r' % (names,))
told = [c for c in r['calls'] if c[0] == 'told-missed'][0][1]
check(told.get('dates') == ['2026-12-14'], 'the wrong day was marked told: %r' % (told,))

# ---- nothing found, nothing told
r = run('noalert')
names = [c[0] for c in r['calls']]
check('deliver' not in names, 'an alert was delivered when the police found nothing: %r' % (names,))

if fails:
    print('\n'.join(fails[:20]))
    print('%d of the monitor checks failed' % len(fails))
    sys.exit(1)
print('the monitor tick runs the brand police after it reads, hands an alert to the system, marks it '
      'told only when the system says it was shown, and checks the missed publishing days even when no '
      'platform is signed in')
