'use strict';
/* Rook's feet: the part that works while the window is closed.

   It runs once a day at a varying hour inside a window he sets, does the day's jobs,
   and writes down what happened and why. It is supervised: if a run throws, the
   reason is kept and the next run is scheduled. A heartbeat re-arms the timer if the
   machine slept through it, so a run is late rather than lost. */
const fs = require('fs');
const path = require('path');

function pad(n) { return (n < 10 ? '0' : '') + n; }
function hhmm(d) { return pad(d.getHours()) + ':' + pad(d.getMinutes()); }

function parseTime(t, fallback) {
  const m = /^(\d{1,2}):(\d{2})$/.exec(String(t || ''));
  if (!m) return fallback;
  return { h: Math.min(23, parseInt(m[1], 10)), m: Math.min(59, parseInt(m[2], 10)) };
}

function createWorker(opts) {
  const dataDir = opts.dataDir;
  const log = opts.log || function () {};
  const runJobs = opts.runJobs;
  const file = path.join(dataDir, 'worker.json');

  let state = {
    on: true,
    windowStart: '06:00',
    windowEnd: '09:00',
    nextRun: null,
    lastRun: null,
    lastResult: [],
    lastError: '',
    runs: 0
  };
  let timer = null;
  let heartbeat = null;

  try {
    const saved = JSON.parse(fs.readFileSync(file, 'utf8'));
    Object.assign(state, saved);
  } catch (e) {}

  function save() {
    try { fs.writeFileSync(file, JSON.stringify(state, null, 1), 'utf8'); } catch (e) {}
  }

  function nextOccurrence(now) {
    const s = parseTime(state.windowStart, { h: 6, m: 0 });
    const e = parseTime(state.windowEnd, { h: 9, m: 0 });
    const start = new Date(now);
    start.setHours(s.h, s.m, 0, 0);
    const end = new Date(now);
    end.setHours(e.h, e.m, 0, 0);
    if (end <= start) end.setDate(end.getDate() + 1);
    let from = new Date(Math.max(now.getTime() + 60000, start.getTime()));
    if (from >= end) {
      from = new Date(start);
      from.setDate(from.getDate() + 1);
      end.setDate(end.getDate() + 1);
    }
    const span = Math.max(60000, end.getTime() - from.getTime());
    return new Date(from.getTime() + Math.floor(Math.random() * span));
  }

  function arm() {
    if (timer) { clearTimeout(timer); timer = null; }
    if (!state.on) return;
    const now = new Date();
    let next = state.nextRun ? new Date(state.nextRun) : null;
    if (next && !isNaN(next.getTime()) && next.getTime() <= now.getTime()) {
      /* the time passed while the app was closed: the run is late, not skipped */
      log('feet: the run due at ' + next.toISOString() + ' was missed while the app was closed; running it late');
      timer = setTimeout(run, 5000);
      return;
    }
    if (!next || isNaN(next.getTime())) {
      next = nextOccurrence(now);
      state.nextRun = next.toISOString();
      save();
    }
    const wait = Math.max(5000, next.getTime() - now.getTime());
    log('feet: next run at ' + next.toISOString());
    timer = setTimeout(run, wait);
  }

  async function run() {
    if (!state.on) { state.nextRun = null; save(); return { ok: false, error: 'the daily run is off' }; }
    const startedAt = new Date().toISOString();
    state.lastRun = startedAt;
    state.lastError = '';
    state.lastResult = [];
    log('feet: run started');
    try {
      const results = await runJobs({ log: log });
      state.lastResult = results || [];
      state.runs = (state.runs || 0) + 1;
      log('feet: run finished with ' + state.lastResult.length + ' jobs');
    } catch (e) {
      state.lastError = (e && e.message) || String(e);
      log('feet: run failed: ' + state.lastError);
    }
    state.nextRun = null;
    save();
    arm();
    return { ok: !state.lastError, results: state.lastResult, error: state.lastError };
  }

  function start() {
    state.on = true;
    save();
    arm();
    return status();
  }

  function stop() {
    state.on = false;
    state.nextRun = null;
    save();
    if (timer) { clearTimeout(timer); timer = null; }
    return status();
  }

  function setWindow(s, e) {
    if (parseTime(s, null)) state.windowStart = s;
    if (parseTime(e, null)) state.windowEnd = e;
    state.nextRun = null;
    save();
    if (state.on) arm();
    return status();
  }

  function status() {
    return {
      on: state.on, windowStart: state.windowStart, windowEnd: state.windowEnd,
      nextRun: state.nextRun, lastRun: state.lastRun, lastResult: state.lastResult,
      lastError: state.lastError, runs: state.runs || 0, armed: !!timer
    };
  }

  if (state.on) arm();
  heartbeat = setInterval(function () {
    if (!state.on) return;
    const next = state.nextRun ? new Date(state.nextRun).getTime() : 0;
    if (!next || next < Date.now() - 3600000) { log('feet: heartbeat re-armed the timer'); arm(); }
  }, 5 * 60 * 1000);

  return { start: start, stop: stop, runNow: run, status: status, setWindow: setWindow,
           shutdown: function () { if (timer) clearTimeout(timer); if (heartbeat) clearInterval(heartbeat); } };
}

module.exports = { createWorker: createWorker };
