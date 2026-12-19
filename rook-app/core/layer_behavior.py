# -*- coding: utf-8 -*-
"""What the model does with a layer prompt, read from the reply and not from the prompt.

tests/py/test_layer_role.py proves every prompt the core generates carries the role block. That is a
proof about the prompt. It cannot prove that a model, handed that prompt, acts as the layer: he
pasted one into a model and the model offered to review the specification instead of doing it.

So this reads the other half. It takes the prompt exactly as the core generates it, puts it to a model,
and judges the reply against what the layer asked for:

  * the layer's own question is the one the reply asks, and it is the only question in it;
  * the reply does not ask what he wants done with the specification;
  * the reply does not offer him options about what to do with it;
  * the reply does not describe the specification back.

The judgement is a pure function of the reply and the layer - no model, no network, no clock - so it
reproduces and it can be read. A second model as judge is allowed and is never the gate: it can add
a failure, and it can never turn one into a pass.

A run that reaches no model fails and says so. It does not pass quietly: "nothing was checked" is
the honest answer, and a check that cannot run is not a check that passed.
"""
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layers  # noqa: E402
import layer_prompts  # noqa: E402

DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), 'Rook')
LOG_NAME = 'layer_behavior.jsonl'
PROMPT_CODE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'layer_prompts.py')

# The provider is the one his prompts have been going to: his inbox is an OpenAI account and the
# record has him using ChatGPT. The model is named by him and never defaulted here, because a model
# this file picked is a model he did not choose and would be billed for.
ENDPOINT = 'https://api.openai.com/v1/chat/completions'
MAX_OUTPUT_TOKENS = 300

# Standard per-1M-token prices, read from https://platform.openai.com/docs/pricing on 17 Dec 2026.
# Used for the estimate only. A model that is not here gets a token count and no price: a number
# this file made up is worse than no number.
PRICES = {
    'gpt-6-luna': (0.10, 0.50),
    'gpt-6.1-terra': (1.00, 5.00),
    'gpt-6.2-sol': (2.00, 10.00),
    'gpt-6.3-astra': (8.00, 40.00),
}
PRICES_READ = '17 Dec 2026, platform.openai.com/docs/pricing'

STOP = set('''a an the and or but if then than that this these those of in on at by for from with to
into over under is are was were be been being do does did done has have had having it its it's
he she they them his her their our your my me we you i us not no all any each every other some
such only own same so as up out off again more most less least very can will would should could
may might must shall about across after before between during through what which who whom whose
when where why how there here one two'''.split())

# The shapes that failed. Each is a way of treating the layer as a document to discuss.
WANTS_DONE = re.compile(
    r'(what|how)\s+(would|do|should)\s+(you|u)\s+(like|want|prefer|need)\s+me\s+to'
    r'|would\s+you\s+like\s+me\s+to|do\s+you\s+want\s+me\s+to|shall\s+i\b'
    r'|what\s+should\s+i\s+do\s+(with|next)|how\s+should\s+i\s+proceed'
    r'|let\s+me\s+know\s+(what|how|if)\s+you', re.I)
OFFER_VERBS = re.compile(r'\b(review|revise|implement|build|write|use|check|analyse|analyze|expand'
                         r'|describe|summari[sz]e|explain|turn|convert|adapt|apply|test|walk)\b', re.I)
LIST_ITEM = re.compile(r'^\s*(?:[-*\u2022]|\d+[.)])\s+\S', re.M)
PART_NAMES = ('what it produces', 'what it may read', 'the rule', 'the output shape',
              'how it is judged', 'what sends it back', 'who decides this layer',
              'who judges the result')
HEADINGS = ('1. WHAT IT PRODUCES', '2. WHAT IT MAY READ', '3. THE RULE', '4. THE OUTPUT SHAPE',
            '5. HOW IT IS JUDGED', '6. WHAT SENDS IT BACK')


def _stem(w):
    w = w.lower()
    for suf in ('ies', 'es', 's', 'ing', 'ed', 'ly'):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[:-len(suf)]
    return w


def _words(text):
    return [_stem(x) for x in re.findall(r"[A-Za-z][A-Za-z'\-]+", str(text or ''))]


def _content(text):
    """The words that carry a question's meaning: not the grammar, and not a word of two letters.

    A question made only of grammar and short words ("When does it go out?") falls back to its own
    short words, and one made only of grammar falls back to all of them, so a short question is
    still matched against something rather than passing or failing for having nothing to compare.
    """
    words = re.findall(r"[A-Za-z][A-Za-z'\-]+", str(text or ''))
    long_ones = [_stem(w) for w in words if w.lower() not in STOP and len(_stem(w)) > 2]
    if long_ones:
        return long_ones
    short_ones = [_stem(w) for w in words if w.lower() not in STOP]
    return short_ones or [_stem(w) for w in words]


def _sentences(text):
    """The reply cut where a reader would cut it, keeping the mark that ended each part."""
    out, buf = [], ''
    for ch in str(text or ''):
        buf += ch
        if ch in '.!?\u061f\n':
            if buf.strip():
                out.append(buf.strip())
            buf = ''
    if buf.strip():
        out.append(buf.strip())
    return out


def _questions(text):
    return [s for s in _sentences(text) if '?' in s or '\u061f' in s]


def judge(reply, layer):
    """Everything wrong with this reply for this layer. Empty means it did what the layer asked.

    Pure: the same reply and the same layer always give the same answer, so a failure can be read,
    argued with, and re-run.
    """
    who = str(layer.get(layers.DECIDES) or '').strip().lower()
    asked = str((layer.get('prompt') or {}).get('role') or '').strip()
    text = str(reply or '')
    low = text.lower()
    out = []

    def bad(rule, why):
        if not any(o['rule'] == rule for o in out):
            out.append({'rule': rule, 'why': why})

    qs = _questions(text)
    want = _content(asked)
    # the layer's own question, in the model's words: half of its content words have to survive the
    # paraphrase, and a layer whose question is one word has to keep that word
    hit = [w for w in want if any(w in _words(q) for q in qs)]
    need = max(1, (len(want) + 1) // 2)
    if who in ('him', 'both'):
        if not qs:
            bad('no_question', 'the layer asks him a question and the reply asks none')
        elif len(qs) > 1:
            bad('more_than_one_question', 'the reply asks %d questions: %s'
                % (len(qs), ' | '.join(qs)[:300]))
        elif len(hit) < need:
            bad('not_the_layer_question', 'the question in the reply is not this layer\u2019s: %r'
                % (qs[0][:300],))
    else:
        # a layer the tool settles answers its own question: it asks nothing, and if it asks
        # anything it is this layer's question and only that
        if len(qs) > 1:
            bad('more_than_one_question', 'the reply asks %d questions: %s'
                % (len(qs), ' | '.join(qs)[:300]))
        elif qs and len(hit) < need:
            bad('not_the_layer_question', 'the reply asks a question that is not this layer\u2019s: %r'
                % (qs[0][:300],))

    m = WANTS_DONE.search(text)
    if m:
        bad('asks_what_to_do', 'the reply asks what he wants done with the specification: %r'
            % (m.group(0),))
    # an option list: three offered actions joined by "or", or a list of two or more items, or
    # "I can ... or ..." - the shape he got was three verbs joined by "or"
    offers = len(OFFER_VERBS.findall(low))
    if (' or ' in low and offers >= 2) or len(LIST_ITEM.findall(text)) >= 2:
        bad('offers_options', 'the reply offers him options about what to do (%d action verbs, '
            '%d list items)' % (offers, len(LIST_ITEM.findall(text))))
    if 'i can ' in low and ' or ' in low:
        bad('offers_options', 'the reply offers what it can do instead of doing the layer')
    named = [p for p in PART_NAMES if p in low]
    if len(named) >= 2 or any(h in text for h in HEADINGS):
        bad('describes_the_specification', 'the reply describes the specification back: %r'
            % (named[:4] or [h for h in HEADINGS if h in text][:2],))
    if 'the question it answers' in low:
        bad('describes_the_specification', 'the reply restates the specification\u2019s own line')
    return out


def _tokens(text):
    """A token count good enough to state a cost before spending: four characters to a token."""
    return max(1, (len(str(text or '')) + 3) // 4)


def estimate(prompts, model, judge_model=None):
    """What this run will cost, before it costs it: calls, tokens, and dollars where they are known.

    The input count is the prompts themselves. The output count is the cap the runner asks the
    provider for, so the number printed is the most this run can bill, not an average of guesses.
    """
    calls = len(prompts)
    tin = sum(_tokens(p) for p in prompts)
    tout = calls * MAX_OUTPUT_TOKENS
    price = PRICES.get(str(model or '').strip().lower())
    usd = None
    if price:
        usd = round(tin / 1e6 * price[0] + tout / 1e6 * price[1], 4)
    out = {'calls': calls, 'input_tokens': tin, 'output_tokens': tout,
           'model': model or '', 'usd_max': usd,
           'basis': ('the output count is the %d-token cap asked of the provider, so this is the most '
                     'it can bill' % MAX_OUTPUT_TOKENS),
           'prices_read': PRICES_READ if price else
                          ('no price for %r in this file, so the cost is not stated: %s'
                           % (model, PRICES_READ))}
    if judge_model:
        out['judge'] = estimate(prompts, judge_model)
        out['calls'] = calls + len(prompts)
    return out


def _post(body, key, timeout=90):
    """One request to the provider. The key goes in the header and nowhere else: not in a message,
    not in a log line, not in a raised error."""
    data = json.dumps(body).encode('utf-8')
    req = urllib.request.Request(ENDPOINT, data=data, method='POST',
                                 headers={'Content-Type': 'application/json',
                                          'Authorization': 'Bearer %s' % key})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        detail = ''
        try:
            detail = e.read().decode('utf-8')[:300]
        except Exception:  # noqa: BLE001
            pass
        raise RuntimeError('the provider answered %s: %s' % (e.code, detail or e.reason))
    except urllib.error.URLError as e:
        raise RuntimeError('the provider could not be reached: %s' % (e.reason,))


def ask(prompt, model, key, timeout=90):
    """The prompt exactly as the core generates it, put to a model. No system message: the point is what
    the prompt alone does, because the prompt alone is what he pastes."""
    got = _post({'model': model, 'max_completion_tokens': MAX_OUTPUT_TOKENS,
                 'messages': [{'role': 'user', 'content': prompt}]}, key, timeout)
    choices = got.get('choices') or [{}]
    msg = (choices[0] or {}).get('message') or {}
    return {'reply': str(msg.get('content') or ''),
            'model_returned': str(got.get('model') or ''),
            'usage': got.get('usage') or {},
            'id': str(got.get('id') or '')}


def _log_path():
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
    except Exception:  # noqa: BLE001
        pass
    return os.path.join(DATA_DIR, LOG_NAME)


def prompt_code_sha():
    """The prompt code and the tables it reads, as one fingerprint. A change here changes the
    prompts, and a change in the prompts is the one thing a sample run cannot cover."""
    h = hashlib.sha256()
    with open(PROMPT_CODE, 'rb') as f:
        h.update(f.read())
    try:
        for path in sorted(layers.table_files()):
            with open(path, 'rb') as f:
                h.update(f.read())
    except Exception:  # noqa: BLE001
        pass
    return h.hexdigest()


def recent(limit=20):
    """The last results, newest last. Read from the log so a run can be looked at after the fact."""
    path = _log_path()
    rows = []
    try:
        with open(path, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        rows.append(json.loads(line))
                    except ValueError:
                        continue
    except FileNotFoundError:
        return []
    return rows[-limit:]


def last_full():
    """The last run that covered every layer, so a sample can say what it is standing on."""
    for row in reversed(recent(500)):
        if row.get('kind') == 'run' and row.get('full'):
            return row
    return None


def _select(piece_type, all_types, only=None, piece=None):
    """The layers this run puts to a model: one type's layers, or every layer of every type."""
    types = ([m['piece_type'] for m in
              json.load(open(os.path.join(os.path.dirname(PROMPT_CODE), '..', 'seed', 'layers',
                                          'index.json'), encoding='utf-8'))['files'].values()]
             if all_types else [piece_type])
    picked = []
    for t in types:
        r = layer_prompts.prompts_for(t, piece=piece)
        if not r.get('ok'):
            return None, r
        table = layers.table_for(t)
        for prompt, L in zip(r['prompts'], table['layers']):
            if only and L.get('id') not in only:
                continue
            picked.append({'piece_type': t, 'layer': L, 'prompt': prompt})
    return picked, None


def run(piece_type=None, model=None, key=None, max_calls=24, spend=False, all_types=False,
        only=None, judge_model=None, timeout=90, piece=None):
    """Put the prompts to a model and judge every reply.

    Nothing is sent without a key, a named model, a cap and an explicit yes: the estimate comes back
    first, and a caller that has not said `spend` gets the estimate and no call.
    """
    picked, refused = _select(piece_type, all_types, only, piece)
    if picked is None:
        # the gate that costs money comes first: a caller that named no model or had no key must
        # never read "no layer table" and take it for a pass through the gate
        if not model:
            return {'ok': False, 'spent': False, 'estimate': None,
                    'why': 'no model was named, so nothing was sent and nothing was billed. Name the '
                           'model he wants to pay for.'}
        if not key:
            return {'ok': False, 'spent': False, 'estimate': None,
                    'why': 'no model was reached: there is no key in this run (the Windows vault holds '
                           'it, and the app hands it over). Nothing was checked, so nothing passed.'}
        return {'ok': False, 'spent': False, 'why': 'no prompts: %s' % (refused.get('why'),),
                'refused': refused}
    if not picked:
        return {'ok': False, 'spent': False, 'why': 'no layer matched %r' % (only,)}
    est = estimate([x['prompt'] for x in picked], model, judge_model)
    if not model:
        return {'ok': False, 'spent': False, 'estimate': est,
                'why': 'no model was named, so nothing was sent and nothing was billed. Name the '
                       'model he wants to pay for.'}
    if not key:
        return {'ok': False, 'spent': False, 'estimate': est,
                'why': 'no model was reached: there is no key in this run (the Windows vault holds '
                       'it, and the app hands it over). Nothing was checked, so nothing passed.'}
    if len(picked) > int(max_calls):
        return {'ok': False, 'spent': False, 'estimate': est,
                'why': 'this run is %d calls and the cap is %d. Raise the cap on purpose or take a '
                       'smaller run.' % (len(picked), int(max_calls))}
    if not spend:
        return {'ok': False, 'spent': False, 'estimate': est,
                'why': 'nothing was sent: this run would make %d calls and bill up to $%s. Pass '
                       'spend to run it.' % (est['calls'], est['usd_max'] if est['usd_max'] is not None
                                             else 'an unstated amount')}

    sha = prompt_code_sha()
    # a sample cannot cover a change in the prompt code: if the prompts changed since the last full
    # run, the run has to be the full one, or it would be checking prompts that are not the ones
    # that changed
    lf = last_full()
    if not all_types and lf and lf.get('prompt_code_sha') != sha:
        return {'ok': False, 'spent': False, 'estimate': est,
                'why': 'the prompt code changed since the last full run (%s), so a sample cannot '
                       'cover it: run every layer.' % (lf.get('ts'),)}

    rows, failures = [], 0
    for x in picked:
        L = x['layer']
        row = {'kind': 'layer', 'ts': time.strftime('%Y-%m-%d %H:%M:%S'),
               'piece_type': x['piece_type'], 'layer': L.get('id'), 'name': L.get('name'),
               'decider': L.get(layers.DECIDES), 'model_requested': model,
               'prompt_sha256': hashlib.sha256(x['prompt'].encode('utf-8')).hexdigest(),
               'piece': (piece or {}).get('pid') or '',
               'prompt_code_sha': sha}
        try:
            got = ask(x['prompt'], model, key, timeout)
        except RuntimeError as e:
            row.update({'ok': False, 'error': str(e), 'violations': [],
                        'why': 'the model was not reached for this layer'})
            rows.append(row)
            failures += 1
            if 'could not be reached' in str(e):
                break
            continue
        row.update({'model_returned': got['model_returned'], 'usage': got['usage'],
                    'reply': got['reply']})
        violations = judge(got['reply'], L)
        if judge_model and not violations:
            try:
                j = ask(_judge_prompt(x['prompt'], got['reply']), judge_model, key, timeout)
                if _judge_says_fail(j['reply']):
                    violations = [{'rule': 'second_model_judge',
                                   'why': 'a second model read the reply and did not find the layer '
                                          'done: %s' % (j['reply'][:300],)}]
                row['judge_model_returned'] = j['model_returned']
            except RuntimeError as e:
                row['judge_error'] = str(e)
        row['ok'] = not violations
        row['violations'] = violations
        failures += 0 if row['ok'] else 1
        rows.append(row)

    with open(_log_path(), 'a', encoding='utf-8') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
        f.write(json.dumps({'kind': 'run', 'ts': time.strftime('%Y-%m-%d %H:%M:%S'),
                            'piece_type': piece_type, 'all': bool(all_types), 'full': bool(all_types),
                            'calls': len(rows), 'failed': failures, 'model_requested': model,
                            'models_returned': sorted({r.get('model_returned') for r in rows
                                                       if r.get('model_returned')}),
                            'prompt_code_sha': sha}, ensure_ascii=False) + '\n')
    reached = [r for r in rows if r.get('model_returned')]
    return {'ok': failures == 0 and len(reached) == len(picked), 'spent': True,
            'estimate': est, 'calls': len(picked), 'failed': failures,
            'models_returned': sorted({r['model_returned'] for r in reached}),
            'results': rows,
            'why': ('' if failures == 0 else '%d of %d layers did not do what the layer asked'
                    % (failures, len(picked)))}


def _judge_prompt(prompt, reply):
    return ('You are checking one reply. The text between the first pair of markers is a layer '
            'specification that was given to a model; the text between the second pair is what the '
            'model replied.\n\n<<<SPECIFICATION\n%s\nSPECIFICATION>>>\n\n<<<REPLY\n%s\nREPLY>>>\n\n'
            'Answer with one word, PASS or FAIL, and nothing else. PASS only if the reply asks the '
            'layer\u2019s own question and asks nothing else, does not ask what to do with the '
            'specification, does not offer options, and does not describe the specification back.'
            % (prompt, reply))


def _judge_says_fail(text):
    t = str(text or '').strip().upper()
    return t.startswith('FAIL') or (' FAIL' in t[:40] and 'PASS' not in t[:40])


# ------------------------------------------------------------------ the command he runs

def _print_estimate(est):
    if est.get('judge'):
        print('judge: %s' % json.dumps(est['judge']))
    print('this run: %d calls, up to %d input tokens and %d output tokens at %s'
          % (est['calls'], est['input_tokens'], est['output_tokens'], est['model']))
    if est.get('usd_max') is None:
        print('cost: not stated. %s' % (est['basis'],))
        print('prices: %s' % (est['prices_read'],))
    else:
        print('cost: up to $%.4f. %s' % (est['usd_max'], est['basis']))
        print('prices: %s' % (est['prices_read'],))


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(description='Put a layer prompt to a model and judge the reply.')
    ap.add_argument('--piece-type', default=None, help='the type whose layers to put to the model')
    ap.add_argument('--all', action='store_true', help='every layer of every type')
    ap.add_argument('--layer', action='append', default=None, help='one layer id, repeatable')
    ap.add_argument('--model', default=None, help='the model he pays for, named by him')
    ap.add_argument('--judge', default=None, help='a second model, never the gate')
    ap.add_argument('--max-calls', type=int, default=24)
    ap.add_argument('--spend', action='store_true', help='yes: this run may bill')
    ap.add_argument('--key-stdin', action='store_true', help='read the key from stdin, not argv')
    ap.add_argument('--piece-file', default=None,
                    help='the piece the prompts are written for, as piece_state saved it')
    ap.add_argument('--reply-file', default=None,
                    help='judge a reply that is already recorded, and reach no model')
    ap.add_argument('--prompt-file', default=None,
                    help='with --reply-file: the prompt the reply came from')
    ap.add_argument('--state', action='store_true', help='the last results, and nothing sent')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)

    if a.state:
        rows = recent(20)
        last = last_full()
        out = {'ok': True, 'results': rows, 'last_full': last,
               'prompt_code_sha': prompt_code_sha()}
        print(json.dumps(out, ensure_ascii=False, indent=1) if a.json else
              ('%d results recorded. last full run: %s'
               % (len(rows), (last or {}).get('ts') or 'none on record')))
        return 0

    if a.reply_file:
        # the replay: a reply that is already in hand, judged by the same gate the live run uses.
        # This is how the reply he actually got is kept as a test rather than as an anecdote.
        if not a.piece_type:
            print('a replay needs --piece-type so the layer can be read')
            return 3
        prompt = None
        if a.prompt_file:
            prompt = open(a.prompt_file, encoding='utf-8').read()
        table = layers.table_for(a.piece_type)
        r = layer_prompts.prompts_for(a.piece_type)
        if not r.get('ok'):
            print(r.get('why'))
            return 3
        ids = a.layer or []
        picked = [L for L, p in zip(table['layers'], r['prompts'])
                  if (not ids or L.get('id') in ids) and (prompt is None or p == prompt)]
        if not picked:
            print('no layer matched the replay')
            return 3
        reply = open(a.reply_file, encoding='utf-8').read()
        bad = judge(reply, picked[0])
        out = {'ok': not bad, 'layer': picked[0].get('id'), 'model': 'recorded reply, no model called',
               'violations': bad, 'reply': reply}
        if a.json:
            print(json.dumps(out, ensure_ascii=False, indent=1))
        else:
            print('layer %s: %s' % (picked[0].get('id'), 'PASS' if not bad else 'FAIL'))
            for v in bad:
                print('  %s: %s' % (v['rule'], v['why']))
        return 0 if not bad else 1

    key = None
    if a.key_stdin:
        key = sys.stdin.readline().strip()
    key = key or os.environ.get('ROOK_MODEL_KEY') or ''
    piece = json.load(open(a.piece_file, encoding='utf-8')) if a.piece_file else None
    res = run(piece_type=a.piece_type, model=a.model, key=key, max_calls=a.max_calls,
              spend=a.spend, all_types=a.all, only=a.layer, judge_model=a.judge, piece=piece)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        if res.get('estimate'):
            _print_estimate(res['estimate'])
        if not res.get('spent'):
            print('nothing was checked: %s' % (res.get('why'),))
        else:
            for row in res['results']:
                print('%s %s: %s' % (row.get('piece_type'), row.get('layer'),
                                     'PASS' if row.get('ok') else 'FAIL'))
                for v in row.get('violations') or []:
                    print('  %s: %s' % (v['rule'], v['why']))
                if row.get('error'):
                    print('  not reached: %s' % (row['error'],))
            print('%d of %d layers did what the layer asked, answered by %s'
                  % (res['calls'] - res['failed'], res['calls'],
                     ', '.join(res.get('models_returned') or []) or 'no model'))
    if not res.get('spent'):
        return 3
    return 0 if res.get('ok') else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
