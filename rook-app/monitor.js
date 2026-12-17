'use strict';
/* The monitor's tick, out of main.js so it can be driven in a test with no screen and no window.
   It holds three rules and nothing else:
   - it never opens the reader window. It reads only inside a window that is already open, and a
     window closed at its slot is one recorded gap, not a window put on his screen;
   - a read that fails is not retried. If the read filed nothing, the failure is filed here, so the
     platform waits for the next varied slot instead of being tried again on the next tick;
   - it asks the core three things (seen, due, record) and never when the next read is, because he
     asked not to see or know that. */

const CLOSED = 'the window was closed at its slot';
const FAILED = 'the read failed and was not retried';

async function tick(deps) {
  const ask = deps.ask;                 /* the core, one question at a time */
  const windowOpen = deps.windowOpen;   /* is the reader window open right now */
  const read = deps.read;               /* one read of one platform, the same path the button uses */
  const log = deps.log || function () {};
  const out = { due: [], closed: [], read: [], failed: [], held: [] };

  const record = function (platform, said, what) {
    return ask('record', { platform: platform, view: 'the monitor', url: 'about:monitor',
      gap_only: true, gaps: [{ said: said, what: what }] });
  };

  const seen = await ask('seen', {});
  const platforms = (seen && seen.platforms) || [];

  for (const platform of platforms) {
    const d = await ask('due', { platform: platform });
    if (!d || !d.due) continue;
    out.due.push(platform);
    if (!windowOpen()) {
      await record(platform, CLOSED, 'the read did not happen and will wait for the next slot');
      out.closed.push(platform);
      log('monitor: ' + platform + ' was due and the window was closed');
      continue;
    }
    const r = await read(platform);
    if (r && r.ok) { out.read.push(platform); continue; }
    out.failed.push(platform);
    /* nothing filed means the platform would come up due again on the next tick, which is a retry
       by another name: it is filed once here, and then it waits */
    const again = await ask('due', { platform: platform });
    if (again && again.due) {
      await record(platform, FAILED, 'the read did not happen and will wait for the next slot');
      out.held.push(platform);
    }
    log('monitor: ' + platform + ' was due and was not read: ' + ((r && r.why) || 'no reason'));
  }
  /* after the reads, the brand police over what was just read. The caps, the quiet hours, the
     one-alert-per-post rule and the chapter versions live in the core; this tick only asks and hands
     over what it was given, and an alert counts as told only when the system says it was shown. */
  const police = deps.police;
  if (police) {
    const run = await police('monitor', {});
    const alerts = (run && run.alerts) || [];
    out.alerts = alerts;
    if (alerts.length && deps.notify) {
      const shown = await deps.notify(alerts);
      if (shown) await police('deliver', { ids: alerts.map(function (a) { return a.id; }) });
    }
    /* the days that passed with nothing published: told once each, never twice */
    const miss = await police('missed', {});
    const days = (miss && miss.missed) || [];
    out.missed = days;
    if (days.length && deps.notifyMissed) {
      const shownDays = await deps.notifyMissed(days);
      if (shownDays) await police('told-missed', { dates: days.map(function (d) { return d.date; }) });
    }
  }
  return out;
}

module.exports = { tick: tick, CLOSED: CLOSED, FAILED: FAILED };
