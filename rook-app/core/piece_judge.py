# -*- coding: utf-8 -*-
import re
"""Judging the finished piece: the file goes in, the table's own layers judge it.

The measurements come from the renderer, which is the only part of the app that can decode an
image or a video. This module never measures anything and never guesses a measurement: it takes
the numbers it is given, applies the rule the table states for that layer, and says one of four
things about it.

  measured and holds     the number, the rule and the rule's source
  measured and fails     the number, the rule, the source, and what to change
  his to settle          only a person can settle it, and the question is printed
  could not judge        the reason, and what would let it judge

A layer that could not be judged is never shown as passed. Nothing here forecasts a result: there
is no reach, no engagement, no number that was not read off the file or out of his record.
"""
import json
import os
import re
import time

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
sys_path = None

import sys  # noqa: E402

sys.path.insert(0, HERE)
import layers  # noqa: E402

PLATFORM_DIR = os.path.join(APP_DIR, 'platforms')
BRAND = os.path.join(APP_DIR, 'seed', 'brand.json')

# WCAG 2.2 SC 1.4.3, read 2026-12-16. A named external source with a URL and a date, which is what
# a threshold has to be before it can enter a rule here. Body text needs 4.5 to 1, large text 3 to 1.
CONTRAST_SOURCE = {
    'url': 'https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html',
    'checked': '2026-12-16',
    'name': 'WCAG 2.2, Success Criterion 1.4.3 (Contrast, Minimum)',
}
CONTRAST_BODY = 4.5
CONTRAST_LARGE = 3.0
LARGE_TEXT_PX = 24

WORDS_INGREDIENTS = ('captions', 'caption', 'script', 'supers', 'pull_line', 'hook_text')


def _read(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return default


def _today():
    """The machine's own date, in his own time, as the day a measurement was taken."""
    return time.strftime('%Y-%m-%d')


def _field(pid, key):
    """One platform field with the value, the page it came from and the date it was read."""
    d = _read(os.path.join(PLATFORM_DIR, '%s.json' % pid), None)
    if not d:
        for n in sorted(os.listdir(PLATFORM_DIR)) if os.path.isdir(PLATFORM_DIR) else []:
            if not n.endswith('.json'):
                continue
            d = _read(os.path.join(PLATFORM_DIR, n), None)
            if d and str(d.get('id')) == str(pid):
                break
            d = None
    if not d:
        return None
    f = (d.get('fields') or {}).get(key) or {}
    if f.get('value') in (None, ''):
        return {'value': None, 'source': f.get('source') or '', 'checked': f.get('checked') or '',
                'note': f.get('note') or '', 'label': f.get('label') or key}
    return {'value': f.get('value'), 'source': f.get('source') or '', 'checked': f.get('checked') or '',
            'note': f.get('note') or '', 'label': f.get('label') or key}


def _seconds(value):
    """A platform field written as '90 s', '15 minutes' or 90, in seconds."""
    if isinstance(value, (int, float)):
        return float(value)
    m = re.search(r'(\d+(?:\.\d+)?)', str(value or ''))
    if not m:
        return None
    n = float(m.group(1))
    if re.search(r'min', str(value), re.I):
        n *= 60
    return n


def _kit_inks():
    b = _read(BRAND, {}) or {}
    out = []
    for k in ('inks', 'colours', 'colors', 'palette'):
        for item in (b.get(k) or []):
            if isinstance(item, dict):
                v = item.get('hex') or item.get('value')
                if v:
                    out.append(str(v).upper())
            elif isinstance(item, str) and item.startswith('#'):
                out.append(item.upper())
    for k, v in (b.get('colour') or b.get('color') or {}).items() if isinstance(b.get('colour') or b.get('color'), dict) else []:
        if isinstance(v, str) and v.startswith('#'):
            out.append(v.upper())
    return sorted(set(out))


def _hex(h):
    h = str(h or '').strip().lstrip('#')
    if len(h) != 6:
        return None
    try:
        return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    except ValueError:
        return None


def _lum(rgb):
    def f(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (f(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a, b):
    ca, cb = _hex(a), _hex(b)
    if not ca or not cb:
        return None
    la, lb = _lum(ca), _lum(cb)
    hi, lo = max(la, lb), min(la, lb)
    return round((hi + 0.05) / (lo + 0.05), 2)


def _near_ink(hexv, inks, tol=30):
    """The kit ink this colour is, within a tolerance, because the renderer reads colours from a
    downscaled frame and a two-point drift is not a different colour."""
    c = _hex(hexv)
    if not c:
        return None
    best, bestd = None, None
    for ink in inks:
        k = _hex(ink)
        if not k:
            continue
        d = max(abs(c[0] - k[0]), abs(c[1] - k[1]), abs(c[2] - k[2])) * 255
        if bestd is None or d < bestd:
            best, bestd = ink, d
    return best if bestd is not None and bestd <= tol else None


def _frame_facts(facts):
    frames = facts.get('frames') or []
    return frames


def _dominant_pair(frames):
    """The two colours that cover the most of the frame, as the renderer measured them."""
    best = None
    for f in frames:
        cols = f.get('colours') or []
        if len(cols) >= 2:
            pair = (str(cols[0].get('hex') or ''), str(cols[1].get('hex') or ''))
            share = (cols[0].get('share') or 0) + (cols[1].get('share') or 0)
            if best is None or share > best[0]:
                best = (share, pair)
    return best[1] if best else None


# ---------------------------------------------------------------- the checks, by ingredient
def _check_rough_cut(facts, layer):
    spec = _field(facts.get('platform') or '', 'video_max_duration')
    dur = facts.get('file', {}).get('duration_s')
    if dur is None:
        return {'state': 'could not judge', 'why': 'This is not a video, so there is no length to '
                                                    'measure. The layer asks about the cut.'}
    if not spec or _seconds(spec['value']) is None:
        return {'state': 'could not judge',
                'why': 'The platform has no duration limit on file with a date, so there is nothing '
                       'to measure the length against. It is not assumed.'}
    limit = _seconds(spec['value'])
    ok = float(dur) <= limit
    return {'state': 'measured and holds' if ok else 'measured and fails',
            'value': '%s s long, the platform limit is %s s' % (round(float(dur), 1), int(limit)),
            'rule': 'The length against the platform limit in the table. The tool has not re-read '
                    'that page; the row carries the page and the day it was read.',
            'source': '%s, read %s%s' % (spec['source'] or 'the platform page', spec['checked'] or 'undated',
                                         ('. The page\u2019s own note: ' + str(spec['note'])[:220])
                                         if spec.get('note') else ''),
            'fix': '' if ok else 'Cut it to %s s or under, or change the platform.' % int(limit)}


def _check_set_and_light(facts, layer):
    frames = _frame_facts(facts)
    if not frames:
        return {'state': 'could not judge', 'why': 'No frame was read from this file.'}
    clip = max(float(f.get('clip_pct') or 0) for f in frames)
    fps = facts.get('file', {}).get('fps')
    parts = ['%.1f%% of the brightest pixels are clipped at the worst frame' % clip]
    if fps:
        parts.append('%s fps' % (round(float(fps), 2)))
    ok = clip <= 2.0
    return {'state': 'measured and holds' if ok else 'measured and fails',
            'value': ', '.join(parts),
            'rule': 'Clipping at the worst sampled frame, and the frame rate as recorded.',
            'source': 'measured on the file by this tool, on the frames it sampled',
            'fix': '' if ok else 'Lower the exposure on the shot that clips, and export again.'}


def _check_sound(facts, layer):
    a = facts.get('audio') or {}
    if str(facts.get('kind') or '') == 'image':
        return {'state': 'could not judge',
                'why': 'This is an image, so it has no sound to measure. The layer is about the '
                       'sound of a video and it does not apply here.'}
    if not a.get('has_track'):
        return {'state': 'measured and fails',
                'value': 'no audio track in the file',
                'rule': 'The sound has to exist before it can be measured.',
                'source': 'measured on the file by this tool',
                'fix': 'Export with the audio, or say the piece is silent and use a type that allows it.'}
    clipped = int(a.get('clipped_samples') or 0)
    ok = clipped == 0
    return {'state': 'measured and holds' if ok else 'measured and fails',
            'value': '%d clipped samples, peak %s dBFS' % (clipped, a.get('peak_dbfs')),
            'rule': 'Clipping in the exported file.',
            'source': 'measured on the file by this tool',
            'fix': '' if ok else 'Lower the level on the loudest part and export again.'}


def _check_mix(facts, layer):
    a = facts.get('audio') or {}
    if str(facts.get('kind') or '') == 'image':
        return {'state': 'could not judge',
                'why': 'This is an image, so there is no mix to measure.'}
    if not a.get('has_track'):
        return {'state': 'could not judge', 'why': 'The file has no audio track.'}
    peak = a.get('peak_dbfs')
    rms = a.get('rms_dbfs')
    ok = peak is not None and float(peak) <= -1.0
    return {'state': 'measured and holds' if ok else 'measured and fails',
            'value': 'peak %s dBFS, average %s dBFS' % (peak, rms),
            'rule': 'The level of the mix as exported. The voice against the music cannot be '
                    'separated from one track, so only the whole mix is measured.',
            'source': 'measured on the file by this tool',
            'fix': '' if ok else 'Bring the peak under -1 dBFS and export again.'}


def _check_colour(facts, layer):
    frames = _frame_facts(facts)
    pair = _dominant_pair(frames)
    if not pair:
        return {'state': 'could not judge', 'why': 'No colours were read from the frames.'}
    ratio = contrast_ratio(pair[0], pair[1])
    inks = _kit_inks()
    in_kit = [c for c in pair if _near_ink(c, inks)]
    if ratio is None:
        return {'state': 'could not judge', 'why': 'The two dominant colours could not be read.'}
    ok = ratio >= CONTRAST_LARGE
    val = ('the two colours covering most of the frame are %s and %s, %s to 1 apart; %d of the two '
           'are kit inks' % (pair[0], pair[1], ratio, len(in_kit)))
    return {'state': 'measured and holds' if ok else 'measured and fails', 'value': val,
            'rule': 'Contrast between the two colours that cover most of the frame, against the '
                    'large-text floor of %s to 1. This is a reading of the frame, not of the text: '
                    'the tool does not find the text, it reads the colours that are there.'
                    % CONTRAST_LARGE,
            'source': '%s, read %s' % (CONTRAST_SOURCE['name'], CONTRAST_SOURCE['checked']),
            'fix': '' if ok else 'Raise the contrast between the panel and the ink it carries.'}


def _check_words_fit(facts, layer):
    w = (facts.get('words') or {})
    if layer.get('ingredient') == 'caption':
        text = str(w.get('caption') or '').strip()
    else:
        text = str(w.get('on_screen') or '').strip() or str(w.get('caption') or '').strip()
    if not text:
        return {'state': 'could not judge',
                'why': 'The %s were not given, so there is nothing to measure here.'
                       % ('caption' if layer.get('ingredient') == 'caption' else 'words'),
                'needs': 'the caption' if layer.get('ingredient') == 'caption' else 'the words'}
    n = len(text.split())
    limit = None
    spec = _field(facts.get('platform') or '', 'caption_char_limit')
    if layer.get('ingredient') == 'caption' and spec and isinstance(spec.get('value'), (int, float)):
        limit = int(spec['value'])
        ok = len(text) <= limit
        return {'state': 'measured and holds' if ok else 'measured and fails',
                'value': 'the caption is %d characters, the platform limit is %d' % (len(text), limit),
                'rule': 'The caption against the character limit.',
                'source': '%s, read %s' % (spec['source'] or 'the platform page', spec['checked'] or 'undated'),
                'fix': '' if ok else 'Cut %d characters.' % (len(text) - limit)}
    field_name = 'the on-screen words' if layer.get('ingredient') != 'caption' else 'the caption'
    return {'state': 'his to settle',
            'value': '%d words in %s' % (n, field_name),
            'question': 'Do these words fit the piece as it stands? The tool can count them and '
                        'check the banned words; whether they land is yours.',
            'rule': 'Word count measured from the words he gave.',
            'source': 'the words he pasted'}


CHECKS = {
    # the table's own ingredient names first: a check wired to a name no table uses is a check that
    # never runs. 'edit', 'set_light', 'sound' and 'music' are the names the video tables carry.
    'edit': _check_rough_cut,
    'set_light': _check_set_and_light,
    'sound': _check_sound,
    'music': _check_mix,
    'rough_cut': _check_rough_cut,
    'set_and_light': _check_set_and_light,
    'sound_setup': _check_sound,
    'mix': _check_mix,
    'colour': _check_colour,
    'hook_text': _check_words_fit,
    'cover': _check_words_fit,
    'caption': _check_words_fit,
    'captions': _check_words_fit,
}


def _default_state(layer, facts):
    """What a layer is when this build cannot measure it."""
    kind = str(layer.get('kind') or '')
    who = str(layer.get('who_decides') or '')
    ing = str(layer.get('ingredient') or '')
    p = layer.get('prompt') or {}
    jb = p.get('judged_by') or {}
    if kind == 'judgement':
        return {'state': 'his to settle',
                'question': p.get('role') or 'This one is his.',
                'rule': 'Only a person can settle this layer.',
                'source': 'the table: this layer is judged by him'}
    if ing in WORDS_INGREDIENTS and not str((facts.get('words') or {}).get('on_screen') or
                                            (facts.get('words') or {}).get('caption') or '').strip():
        return {'state': 'could not judge',
                'why': 'This layer reads the words, and the words were not given.',
                'needs': 'the words'}
    if who == 'him':
        return {'state': 'his to settle',
                'question': p.get('role') or 'This one is his.',
                'rule': 'The decision is his; the tool checks the edges of it.',
                'source': 'the table: who_decides is him'}
    return {'state': 'could not judge',
            'why': 'This build has no reading for this layer yet, so it is not judged rather than '
                   'guessed.'}


def claims(spoken, fact='', sources='', evidence=None, action=''):
    """What in this text is not supported: a quotation nothing said, a number nothing settles, a piece
    that does not carry the fact it was written on, and whether there was evidence at all.

    This is the half of the judge that needs no layer table, so a piece of any type can be reviewed
    with it, and the judge over the table's layers calls it too rather than keeping a second copy.
    """
    import humanizer
    spoken = str(spoken or '')
    cards = ((evidence or {}).get('evidence_cards') or [])
    evidence_text = '\n'.join([str(c.get('text') or '') for c in cards])
    source_text = ('\n'.join([str(sources or ''), str(fact or ''), evidence_text])).strip()
    said = humanizer.judge(spoken, action=action, sources=source_text) if spoken else ''
    missing_fact = ''
    if fact and spoken:
        words_in_fact = [w for w in re.findall(r'\S+', str(fact)) if len(w) > 3]
        nums = re.findall(r'[0-9]+', str(fact))
        carried = sum(1 for w in words_in_fact if w in spoken)
        enough = carried >= min(2, len(words_in_fact)) if words_in_fact else False
        if nums:
            enough = enough and all(n in spoken for n in nums)
        if not enough:
            missing_fact = ('القطعة مش فيها الحقيقة اللي انت كتبتها: «%s». الجزء ده مش مسنود على حاجة '
                            'حصلت، فهو مش من القطعة.' % str(fact)[:160])
            if not said:
                said = missing_fact
    unsupported = []
    if spoken:
        flat = ' '.join(source_text.split())
        for q in re.findall(r'[\u00ab\u201c"]([^\u00bb\u201d"]{12,})[\u00bb\u201d"]', spoken):
            if ' '.join(q.split()) and ' '.join(q.split()) not in flat:
                unsupported.append({'kind': 'quotation', 'text': q[:160],
                                    'why': 'This is quoted as something that was said, and nothing in the '
                                           'evidence or in his fact says it.'})
    evidence_status = str((evidence or {}).get('status') or ('skipped' if evidence is None else ''))
    evidence_note = ''
    if evidence is not None and evidence_status == 'insufficient_evidence' and spoken:
        evidence_note = ('مفيش مصدر في المكتبة على القطعة دي، فكل اللي فيها عن القارئ فرض مش حقيقة.')
    return {'said': said, 'missing_fact': missing_fact, 'unsupported': unsupported,
            'evidence_status': evidence_status, 'evidence_note': evidence_note,
            'evidence_ids': [str(c.get('source_id') or '') for c in cards],
            'hits': (humanizer.check(spoken, action) + humanizer.protect(spoken, sources, action))
                    if spoken else []}


def judge(piece_type, platform, facts, words=None, directory=None, action='', sources='', fact='',
          evidence=None):
    """Every layer of the type's own table, judged against the measurements it was given."""
    table = layers.table_for(piece_type, directory)
    if table is None:
        return {'ok': False, 'why': 'There is no layer table for %r.' % piece_type}
    declared = layers.declared_for(piece_type, directory)
    v = layers.validate(table, declared)
    if not v['ok']:
        return {'ok': False, 'why': 'The %s table is refused, so it cannot judge a piece.' % piece_type,
                'problems': v['problems'], 'unresolved': v['unresolved']}
    facts = dict(facts or {})
    facts['platform'] = platform or ''
    facts['words'] = words or {}
    out = []
    for L in table['layers']:
        ing = str(L.get('ingredient') or '')
        fn = CHECKS.get(ing)
        got = fn(facts, L) if fn else _default_state(L, facts)
        row = {'id': L.get('id'), 'name': L.get('name'), 'ingredient': ing,
               'who_decides': L.get('who_decides'), 'kind': L.get('kind')}
        row.update(got)
        if str(row.get('state') or '').startswith('measured'):
            # every row measured on the file says the day it was measured, not only that it was
            row['measured_on'] = _today()
        out.append(row)
    counts = {'measured and holds': 0, 'measured and fails': 0, 'his to settle': 0, 'could not judge': 0}
    for r in out:
        counts[r['state']] = counts.get(r['state'], 0) + 1
    # the stamp: a piece is not passed while a layer failed or could not be judged
    if counts['measured and fails']:
        state, passed = 'outside the rules', False
    elif counts['could not judge']:
        state, passed = 'could not judge it all', False
    elif counts['his to settle']:
        state, passed = 'waiting on him', False
    else:
        state, passed = 'passed', True
    # the words themselves, run against the list of machine-writing signs: the line that broke a rule
    # is named, so he can see it rather than hear that the text "sounds like a model"
    import humanizer
    spoken = '\n'.join([str((words or {}).get('on_screen') or ''),
                        str((words or {}).get('caption') or '')]).strip()
    got = claims(spoken, fact=fact, sources=sources, evidence=evidence, action=action)
    said, missing_fact = got['said'], got['missing_fact']
    unsupported, evidence_status = got['unsupported'], got['evidence_status']
    evidence_note = got['evidence_note']
    return {'ok': True, 'piece_type': table.get('piece_type'), 'platform': platform or '',
            'measured_on': _today(),
            'writing': {'checked': bool(spoken), 'clean': not said, 'said': said,
                        'fact': str(fact or ''), 'missing_fact': missing_fact,
                        'evidence_status': evidence_status,
                        'evidence_ids': got['evidence_ids'],
                        'evidence_note': evidence_note,
                        'unsupported': unsupported,
                        'hits': got['hits'],
                        'action': action},
            'layers': out, 'counts': counts, 'state': state, 'passed': passed,
            'measured': counts['measured and holds'] + counts['measured and fails'],
            'words_given': bool((words or {}).get('on_screen') or (words or {}).get('caption')),
            'file': facts.get('file') or {},
            # what this build refuses to say, printed on the screen and not only in a report
            'refuses': [
                'Whether it pulls, whether the promise pays off, whether the tone is right.',
                'Whether a claim is true, beyond the number tracing to his record.',
                'How it will perform: no reach, no forecast, no number it did not read.',
                'Whether the music fits, or whether the person on camera is right.',
            ]}
