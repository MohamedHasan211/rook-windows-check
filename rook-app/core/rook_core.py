#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rook's core: the logic behind the window, spoken as one JSON object per line.

The window's main process starts this file with the interpreter that travels inside
the app, keeps a pipe to it, writes one JSON object per line and reads one back.
Nothing listens on a port and no address is ever shown to him.

    {"id": 1, "cmd": "ping"}                      ->  {"id": 1, "ok": true, "result": {...}}

A command that is not wired yet answers ok=false with a sentence naming it, so the
window can say what is missing instead of showing an empty screen.
"""
import json
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.join(HERE, 'burhan-engine')):
    if p not in sys.path:
        sys.path.insert(0, p)

import rooklib as R

HANDLERS = {}


def cmd(name):
    def deco(fn):
        HANDLERS[name] = fn
        return fn
    return deco


# ------------------------------------------------------------------ basic

@cmd('ping')
def _ping(payload):
    return {'pong': True,
            'app_version': R.APP_VERSION,
            'python': sys.version.split()[0],
            'exe': sys.executable,
            'frozen': bool(getattr(sys, 'frozen', False)),
            'data_dir': R.DATA_DIR,
            'app_dir': R.APP_DIR}


@cmd('state')
def _state(payload):
    """Everything the screens read, in one answer."""
    st = R.build_state('', 0)
    # The window is the app now: there is no LAN address to show him.
    st['phone'] = {'url': '', 'same_wifi': False,
                   'note': 'The window is the app. The phone address went with the browser.'}
    return st


@cmd('judge')
def _judge(payload):
    return R.judge_section()


@cmd('piece-reading')
def _piece_reading(payload):
    return R.add_piece_reading(payload.get('pid'), payload.get('platform'),
                               payload.get('reach'), payload.get('engagement'),
                               payload.get('source'), payload.get('date'),
                               likes=payload.get('likes'), comments=payload.get('comments'),
                               shares=payload.get('shares'), saves=payload.get('saves'))


@cmd('settings')
def _settings(payload):
    if payload.get('set'):
        return R.save_config(payload.get('set') or {})
    return {'ok': True, 'config': R.load_config()}


@cmd('backup')
def _backup(payload):
    return R.backup_now(force=True)


# ------------------------------------------------------------------ self-check

@cmd('self-check')
def _self_check(payload):
    """The real checks, run here, on this machine, with this interpreter.

    Every line carries its numbers. A check that could not run says so; it never
    passes by default.
    """
    import hashlib
    import subprocess
    import tempfile
    import unittest

    lines = []

    def add(name, ok, detail, numbers=None):
        lines.append({'check': name, 'ok': bool(ok), 'detail': detail,
                      'numbers': numbers or {}})

    # 1. the interpreter that is actually running this core
    add('Interpreter', True,
        '%s %s' % (os.path.basename(sys.executable), sys.version.split()[0]),
        {'exe': sys.executable, 'version': sys.version.split()[0],
         'dll': getattr(sys, 'base_prefix', sys.prefix)})

    # 2. the engine is importable and answers
    try:
        import burhan_engine
        add('Engine import', True, 'burhan_engine %s' % burhan_engine.VERSION,
            {'version': burhan_engine.VERSION, 'metrics': len(burhan_engine.METRICS)})
    except Exception as e:  # noqa: BLE001
        add('Engine import', False, '%s: %s' % (type(e).__name__, e))
        burhan_engine = None

    # 3. the engine's own tests, in this interpreter, from the files on disk
    try:
        tests_dir = os.path.join(HERE, 'burhan-engine', 'tests')
        loader = unittest.TestLoader()
        suite = loader.discover(tests_dir)
        if ENGINE_DIR_OK():
            import io
            buf = io.StringIO()
            res = unittest.TextTestRunner(stream=buf, verbosity=0).run(suite)
            ran = res.testsRun
            skipped = len(res.skipped)
            bad = len(res.failures) + len(res.errors)
            add('Engine tests', bad == 0 and ran > 0,
                '%d run, %d skipped, %d failed' % (ran, skipped, bad),
                {'ran': ran, 'skipped': skipped, 'failed': bad})
        else:
            add('Engine tests', False, 'the engine folder is not where the app expects it')
    except Exception as e:  # noqa: BLE001
        add('Engine tests', False, '%s: %s' % (type(e).__name__, e))

    # 4. the data folder is readable and writable, and it is his folder
    try:
        probe = os.path.join(R.DATA_DIR, '.rook-write-probe')
        with open(probe, 'w', encoding='utf-8') as f:
            f.write('ok')
        os.remove(probe)
        ev = 0
        try:
            with open(R.EVENTS, encoding='utf-8') as f:
                ev = sum(1 for ln in f if ln.strip())
        except Exception:  # noqa: BLE001
            ev = 0
        add('Data folder', True, R.DATA_DIR, {'events': ev, 'writable': True})
    except Exception as e:  # noqa: BLE001
        add('Data folder', False, '%s: %s' % (type(e).__name__, e))

    # 5. the app files the window needs, with their sizes
    need = ['ui/rook.html', 'ui/fonts/cairo-400-arabic.woff2', 'seed/brand.json',
            'seed/pillars.json', 'VERSION', 'platforms/01-facebook.json',
            'core/rooklib.py', 'core/burhan-engine/burhan_engine.py']
    missing, sizes = [], {}
    for rel in need:
        full = os.path.join(R.APP_DIR, rel)
        try:
            sizes[rel] = os.path.getsize(full)
            if sizes[rel] <= 0:
                missing.append(rel + ' (0 bytes)')
        except Exception:  # noqa: BLE001
            missing.append(rel)
    add('App files', not missing,
        'all %d present' % len(need) if not missing else 'missing: ' + ', '.join(missing),
        {'files': len(need), 'missing': len(missing), 'sizes': sizes})

    # 6. the judgment actually answers on a real series, and its floor is its own
    if burhan_engine is not None:
        try:
            recs = [{'date': '2026-12-%02d' % (1 + i * 3), 'platform': 'instagram',
                     'values': {'reach': 900 + i * 140, 'engagement': 20 + i * 6}}
                    for i in range(6)]
            res = burhan_engine.judge(recs, settings={'alpha': 0.05, 'power': 0.8})
            states = [j['state_label'] for m in res['metrics'] for g in m['groups']
                      for j in g['judgments']]
            add('Judgment on a six-record series', bool(states),
                '%d cards, %d calcs, states: %s' % (
                    len(states), len(res['calcs']), ', '.join(sorted(set(states)))),
                {'cards': len(states), 'calcs': len(res['calcs'])})
        except Exception as e:  # noqa: BLE001
            add('Judgment on a six-record series', False, '%s: %s' % (type(e).__name__, e))

    # 7. the installed tree matches its manifest, if the app shipped one
    man = os.path.join(R.APP_DIR, 'MANIFEST.json')
    try:
        with open(man, encoding='utf-8') as f:
            doc = json.load(f)
        files = doc.get('files') or {}
        bad = []
        for rel, meta in files.items():
            full = os.path.join(R.APP_DIR, rel)
            try:
                with open(full, 'rb') as fh:
                    h = hashlib.sha256(fh.read()).hexdigest()
                if h != (meta.get('sha256') if isinstance(meta, dict) else meta):
                    bad.append(rel)
            except Exception:  # noqa: BLE001
                bad.append(rel + ' (missing)')
        add('Installed files match the manifest', not bad,
            '%d files checked, %d wrong' % (len(files), len(bad)),
            {'files': len(files), 'wrong': len(bad), 'examples': bad[:5]})
    except FileNotFoundError:
        add('Installed files match the manifest', False,
            'no MANIFEST.json in the app folder, so this check could not run')
    except Exception as e:  # noqa: BLE001
        add('Installed files match the manifest', False, '%s: %s' % (type(e).__name__, e))

    ok = all(x['ok'] for x in lines)
    return {'ok': ok, 'lines': lines,
            'summary': '%d of %d checks passed' % (sum(1 for x in lines if x['ok']), len(lines))}


def ENGINE_DIR_OK():
    return os.path.isdir(os.path.join(HERE, 'burhan-engine', 'tests'))


# ------------------------------------------------------------------ loop

def answer(msg):
    mid = msg.get('id')
    name = str(msg.get('cmd') or '')
    payload = msg.get('payload') or {}
    fn = HANDLERS.get(name)
    if not fn:
        return {'id': mid, 'ok': False,
                'error': 'The core has no command named "%s" yet.' % name}
    try:
        return {'id': mid, 'ok': True, 'result': fn(payload)}
    except Exception as e:  # noqa: BLE001
        return {'id': mid, 'ok': False,
                'error': '%s: %s' % (type(e).__name__, e),
                'trace': traceback.format_exc().splitlines()[-6:]}


def main(argv):
    if '--self-check' in argv:
        out = _self_check({})
        json.dump(out, sys.stdout, ensure_ascii=False)
        sys.stdout.write('\n')
        return 0 if out['ok'] else 1
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception as e:  # noqa: BLE001
            sys.stdout.write(json.dumps({'id': None, 'ok': False,
                                         'error': 'not JSON: %s' % e}) + '\n')
            sys.stdout.flush()
            continue
        sys.stdout.write(json.dumps(answer(msg), ensure_ascii=False) + '\n')
        sys.stdout.flush()
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
