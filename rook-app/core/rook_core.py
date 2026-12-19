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


@cmd('brief-set')
def _brief_set(payload):
    return R.brief_set(payload.get('count') or 1, payload.get('platform') or None,
                       payload.get('lang') or None, payload.get('shape') or None)


@cmd('brief')
def _brief(payload):
    """The prompt for one piece. The copy's language is a pick, not something he types."""
    b = R.piece_brief(payload.get('pillar'), payload.get('topic'), payload.get('platform'),
                      payload.get('format'), payload.get('lang'))
    if isinstance(b, dict):
        b = dict(b)
        b['lang'] = payload.get('lang') or ''
        b['lang_options'] = [{'id': i, 'label': l} for i, l in R.LANG_OPTIONS]
    return b


@cmd('reading')
def _reading(payload):
    """The two numbers he reads off his own records, through the route that enforces the date."""
    return R.dispatch('/api/reading', payload)


@cmd('layers')
def _layers(payload):
    """The layer prompts for one piece type, generated from its table. A refused table returns the
    refusal with the layers and references it could not order."""
    return R.dispatch('/api/layers', payload)


@cmd('model-run')
def _model_run(payload):
    """The model path: costs his money, so it runs only with a key from the vault, a model he named
    and an explicit yes. No screen reaches it."""
    return R.dispatch('/api/model-run', payload)


@cmd('sources')
def _sources(payload):
    """What Rook read and where it read it: a page goes in with its address, and nothing enters
    without a source. A page his browser read comes in through the same store."""
    return R.dispatch('/api/sources', payload)


@cmd('growth')
def _growth(payload):
    """What Rook has learned: proposals from its own evidence, and nothing adopted unproved."""
    return R.dispatch('/api/growth', payload)


@cmd('reader')
def _reader(payload):
    """The reader: read only, one read an hour, a gap rather than a guess, and no indicator without
    a written rule and a source."""
    return R.dispatch('/api/reader', payload)


@cmd('marsad')
def _marsad(payload):
    """Rook's own Marsad: the market read, and the judgements that carry their source and the day
    they were read. It never touches his record and never invents a number."""
    return R.dispatch('/api/marsad', payload)


@cmd('watch')
def _watch(payload):
    """What the monitor sees with no accounts: the record, the kit, the bank, the platform pages."""
    return R.dispatch('/api/watch', payload)


@cmd('phrases')
def _phrases(payload):
    """His words bank: the phrases he actually uses, each with its source and the day it was read."""
    return R.dispatch('/api/phrases', payload)


@cmd('bank')
def _bank(payload):
    """The material bank: his fonts, marks, photographs, clips, music and templates, with the
    licence, the date and where each came from."""
    return R.dispatch('/api/bank', payload)


@cmd('judge-piece')
def _judge_piece(payload):
    """The finished piece judged by its type's own table, from the measurements the window made."""
    return R.dispatch('/api/judge-piece', payload)


@cmd('api')
def _api(payload):
    """Every route the old server had, through one dispatcher, so there is one implementation."""
    route = str(payload.get('route') or '').strip().strip('/')
    if not route:
        return {'ok': False, 'messages': ['No route named.']}
    return R.dispatch('/api/' + route, payload.get('body') or {})


@cmd('settings')
def _settings(payload):
    if payload.get('set'):
        return R.save_config(payload.get('set') or {})
    return {'ok': True, 'config': R.load_config()}


@cmd('backup')
def _backup(payload):
    return R.backup_now(force=True)


# ------------------------------------------------------------------ the decision log (S22)

ANSWER_PICKS = [
    ('worked', 'It worked'),
    ('did_not', 'It did not work'),
    ('did_not_do', 'I did not do it'),
    ('cannot_tell', 'I cannot tell'),
]
MISSING_PICKS = ['reach', 'engagement', 'likes', 'comments', 'shares', 'saves',
                 'strangers bought', 'repeat buyers', 'sales', 'messages', 'nothing else']


@cmd('today')
def _today(payload):
    """The day's one decision, and the line that records it was given."""
    a = R.decide()
    item = (a.get('item') or '').strip()
    day = R.time.strftime('%Y-%m-%d')
    # A decision is recorded when the record could support one. "Record two numbers" is not a
    # decision he made, and the weekly review must not count it as one.
    decided = bool(item) and (a.get('stage') or 'Not set') != 'Not set'
    if decided:
        ev = R.read_events()
        already = [e for e in ev if e.get('kind') == 'decision' and e.get('day') == day]
        if not already:
            R.log_event(kind='decision', did='d%s' % R.secrets.token_hex(3), day=day, item=item,
                        basis=(a.get('why') or '')[:400], numbers=(a.get('numbers_note') or '')[:200],
                        is_content=bool(a.get('is_content')), pillar=a.get('pillar') or '',
                        topic=a.get('topic') or '')
    due = _decision_due()
    return {'assignment': a, 'due': due, 'answers': [{'id': i, 'label': l} for i, l in ANSWER_PICKS],
            'missing_picks': MISSING_PICKS, 'missing_counts': _missing_counts()}


def _decision_due(days=7):
    ev = R.read_events()
    answered = set(e.get('did') for e in ev if e.get('kind') == 'decision_answer')
    cutoff = R.time.strftime('%Y-%m-%d', R.time.localtime(R.time.time() - days * 86400))
    due = [d for d in ev if d.get('kind') == 'decision' and (d.get('day') or '') <= cutoff
           and d.get('did') not in answered]
    due.sort(key=lambda d: d.get('day') or '')
    return due[0] if due else None


def _missing_counts():
    """Which numbers he could not tell from. These become the readings Rook asks for next."""
    counts = {}
    for e in R.read_events():
        if e.get('kind') == 'decision_answer' and e.get('answer') == 'cannot_tell':
            for m in (e.get('missing') or []):
                counts[m] = counts.get(m, 0) + 1
    return sorted([{'what': k, 'times': v} for k, v in counts.items()], key=lambda x: -x['times'])


@cmd('decision-answer')
def _decision_answer(payload):
    did = str(payload.get('did') or '').strip()
    answer = str(payload.get('answer') or '').strip()
    if not did:
        return {'ok': False, 'error': 'No decision named.'}
    if answer not in [a for a, _ in ANSWER_PICKS]:
        return {'ok': False, 'error': 'Pick one of the four answers.'}
    missing = payload.get('missing') or []
    if answer == 'cannot_tell' and not missing:
        return {'ok': False, 'error': 'Pick which number would have told you.'}
    R.log_event(kind='decision_answer', did=did, answer=answer, missing=list(missing)[:8])
    return {'ok': True, 'missing_counts': _missing_counts()}


# ------------------------------------------------------------------ the weekly review (S24)

@cmd('weekly')
def _weekly(payload):
    ev = R.read_events()
    now = R.time.time()
    week = [e for e in ev if str(e.get('ts') or '')[:10] >=
            R.time.strftime('%Y-%m-%d', R.time.localtime(now - 7 * 86400))]
    pieces = [e for e in week if e.get('kind') == 'piece' and e.get('published')]
    readings = [e for e in week if e.get('kind') == 'reading']
    piece_readings = [e for e in week if e.get('kind') == 'piece_reading']
    answers = [e for e in week if e.get('kind') == 'decision_answer']
    decisions = [e for e in week if e.get('kind') == 'decision']
    wrong = [e for e in answers if e.get('answer') == 'did_not']
    worked = [e for e in answers if e.get('answer') == 'worked']
    judge = R.judge_section()
    states = {}
    res = judge.get('judgment') or {}
    for m in (res.get('metrics') or []):
        for g in (m.get('groups') or []):
            for j in (g.get('judgments') or []):
                states[j.get('state_label') or ''] = states.get(j.get('state_label') or '', 0) + 1
    return {
        'ok': True,
        'pieces': len(pieces), 'readings': len(readings), 'piece_readings': len(piece_readings),
        'decisions': len(decisions), 'answers': len(answers),
        'worked': len(worked), 'did_not': len(wrong), 'cannot_tell': len([e for e in answers if e.get('answer') == 'cannot_tell']),
        'did_not_do': len([e for e in answers if e.get('answer') == 'did_not_do']),
        'states': states,
        'wrong': [{'day': (e.get('ts') or '')[:10], 'did': e.get('did')} for e in wrong][:10],
        'note': ('Where the tool was wrong is answerable only from the answers you gave. '
                 '%d answered, %d said it did not work.' % (len(answers), len(wrong)))
                if answers else 'No decision has been answered yet, so this page cannot say where the tool was wrong.',
    }


# ------------------------------------------------------------------ export (S25)

@cmd('export')
def _export(payload):
    folder = str(payload.get('folder') or '').strip()
    if not folder or not os.path.isdir(folder):
        return {'ok': False, 'error': 'Pick a folder that exists.'}
    stamp = R.time.strftime('%Y%m%d-%H%M')
    ev = R.read_events()
    record = {'app': 'Rook', 'version': R.APP_VERSION, 'exported': R.time.strftime('%Y-%m-%d %H:%M'),
              'data_dir': R.DATA_DIR, 'events': ev}
    jf = os.path.join(folder, 'rook-record-%s.json' % stamp)
    with open(jf, 'w', encoding='utf-8') as f:
        json.dump(record, f, ensure_ascii=False, indent=1)
    lines = ['# Rook — the record, %s' % record['exported'], '',
             'Version %s. %d events.' % (R.APP_VERSION, len(ev)), '']
    for e in ev[-400:]:
        kind = e.get('kind') or ''
        bits = ['%s: %s' % (k, v) for k, v in sorted(e.items())
                if k not in ('kind', 'ts') and not isinstance(v, (dict, list))]
        lines.append('- %s · %s · %s' % (str(e.get('ts') or '')[:16], kind, ' · '.join(bits)[:300]))
    mf = os.path.join(folder, 'rook-summary-%s.md' % stamp)
    with open(mf, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    return {'ok': True, 'json': jf, 'summary': mf, 'events': len(ev)}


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
        probe = os.path.join(R.DATA_DIR, '.rook-probe.txt')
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
    need = ['ui/index.html', 'ui/app.js', 'ui/app.css', 'ui/fonts/cairo-400-arabic.woff2', 'seed/brand.json',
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
