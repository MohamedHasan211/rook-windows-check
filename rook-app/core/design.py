# -*- coding: utf-8 -*-
"""The design as a chain of decisions, and the renderer that turns them into an image.

He was asked how a design gets made, and answered that it is not a template: "the design is not
template, even the colors, and fonts, and the txt written. the txt will be written by a lot of
prompts." So the design steps return values, not pictures:

  * the colours, as codes inside the brand's rules;
  * the type: family, weight, size and spacing;
  * the placement: where each line sits and how wide it runs;
  * the order and the background.

Rook renders those values at the platform's size. The renderer is the fixed part; the numbers inside
it change with every piece. And Rook never invents a font, a colour or a lockup the kit does not
have: it says what is missing and stops.
"""
import os
import re

HEX = re.compile(r'#[0-9a-fA-F]{6}\b')

# The values a design step returns, and the words it uses for them. The model writes one per line,
# "key: value", so a value is read back the same way every time.
FIELDS = ('background', 'text', 'accent', 'family', 'weight', 'size', 'leading', 'align',
          'order', 'lines')


def _lines(text):
    out = []
    for raw in str(text or '').split('\n'):
        line = raw.strip().lstrip('-*').strip()
        if not line or ':' not in line:
            continue
        k, v = line.split(':', 1)
        out.append((k.strip().lower(), v.strip()))
    return out


def values(piece):
    """Every design value the steps settled, read back as data."""
    import chain
    out = {}
    # the later steps win on a clash: a colour code from the colours step is not overwritten by a
    # layout word that happens to use the same key
    for key in ('layout', 'vertical_frame', 'type', 'colours'):
        got = chain.answer_for(piece, key)
        for k, v in _lines(got):
            out[k] = v
    return out


def kit_fonts(brand):
    """The fonts the kit carries, from its own files: nothing is assumed."""
    fonts = set()
    try:
        for f in (brand or {}).get('fonts') or []:
            fonts.add(str(f.get('family') or f.get('name') or '').strip().lower())
        for f in ((brand or {}).get('identity') or {}).get('fonts') or []:
            fonts.add(str(f).strip().lower())
    except Exception:  # noqa: BLE001
        pass
    return {f for f in fonts if f}


def kit_colours(brand):
    out = set()
    try:
        colours = (brand or {}).get('colors') or (brand or {}).get('colours') or {}
        for v in colours.values():
            if isinstance(v, str) and HEX.match(v):
                out.add(v.lower())
        for v in ((brand or {}).get('identity') or {}).get('colors') or []:
            if isinstance(v, str) and HEX.match(v):
                out.add(v.lower())
    except Exception:  # noqa: BLE001
        pass
    return out


def missing(piece, brand):
    """What the design needs and the piece or the kit does not have.

    A colour the kit does not carry, or a font it does not have, is not substituted: it is named.
    """
    v = values(piece)
    out = []
    for key in ('background', 'text'):
        if not v.get(key):
            out.append('اللون %s' % ('الخلفية' if key == 'background' else 'النص'))
    for key in ('family', 'size'):
        if not v.get(key):
            out.append('الخط' if key == 'family' else 'مقاس الخط')
    for key in ('background', 'text', 'accent'):
        got = str(v.get(key) or '').strip().lower()
        if got and HEX.match(got):
            known = kit_colours(brand)
            if known and got not in known:
                out.append('اللون %s مش في الكيت' % got)
    fam = str(v.get('family') or '').strip().lower()
    if fam:
        known = kit_fonts(brand)
        if known and fam not in known:
            out.append('الخط %s مش في الكيت' % v.get('family'))
    return out


def plan(piece, brand, width, height):
    """The render plan: numbers and strings, no drawing yet."""
    v = values(piece)
    return {
        'width': int(width), 'height': int(height),
        'background': v.get('background') or '',
        'text': v.get('text') or '',
        'accent': v.get('accent') or '',
        'family': v.get('family') or '',
        'weight': v.get('weight') or '400',
        'size': v.get('size') or '',
        'leading': v.get('leading') or '',
        'align': v.get('align') or 'right',
        'safe_top': v.get('safe_top') or '',
        'safe_bottom': v.get('safe_bottom') or '',
        'order': v.get('order') or '',
        'lines': v.get('lines') or '',
    }


def _esc(x):
    return (str(x or '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))



def parts(text):
    """The piece as parts, each part contiguous: a blank line separates one part from the next.

    A part is drawn whole and in one place, so no part can be split across another: the hook's lines
    stay together, the beats stay together, the caption stays together.
    """
    out, cur = [], []
    for raw in str(text or '').split('\n'):
        line = raw.strip()
        if not line:
            if cur:
                out.append(cur)
                cur = []
            continue
        cur.append(line)
    if cur:
        out.append(cur)
    return out


# The words a part of a piece is called by the steps that make it. A line that opens with one of them
# is a label from the chain, not a word on the design, and the renderer will not draw it.
LABELS = ('الافتتاحية', 'الهوك', 'هوك', 'المقاطع', 'المقطع', 'المقطع الأول', 'الكابشن', 'كابشن',
          'القفل', 'الخاتمة', 'التحليل', 'السيو', 'الألوان', 'الخط', 'الترتيب', 'الخلفية', 'الغلاف',
          'التعليق', 'الجملة', 'السطر', 'النص', 'الصوت', 'اللقطات', 'الفكرة', 'الوعد', 'الصوت والنبرة')
_NUM = re.compile(r'^\s*[\(\[]?\s*[0-9\u0660-\u0669]+\s*[\)\].:-]')


def labelled(line):
    """True when the line still carries a label or a number from the chain, not the words themselves."""
    text = str(line or '').strip()
    if _NUM.match(text):
        return True
    if ':' in text:
        head = text.split(':', 1)[0].strip().strip('«»"\'')
        if head and (head in LABELS or any(head == x for x in LABELS) or len(head) <= 24):
            # a short opening word followed by a colon is the step's name, not a line of the piece
            if head in LABELS:
                return True
            if len(head) <= 24 and not any(ch.isdigit() for ch in head):
                return True
    return False


def check(piece_text, order=None):
    """What stops the image from being drawn: a label in the words, or an order that splits a part."""
    bad = []
    blocks = parts(piece_text)
    if not blocks:
        bad.append('مفيش كلام في القطعة')
        return bad
    for block in blocks:
        for line in block:
            if labelled(line):
                bad.append('السطر ده لسه شايل لافتة أو رقم من السلسلة: «%s»' % line[:60])
    names = [x.strip() for x in str(order or '').split(',') if x.strip()]
    # an order that names more parts than the piece has leaves a part of the design with nothing in it
    if names and len(names) > len(blocks):
        bad.append('الترتيب بيسمي %d أجزاء والقطعة فيها %d: الترتيب بيقسّم القطعة' % (len(names), len(blocks)))
    return bad


def _num(v, default=0):
    try:
        return int(re.sub(r'[^0-9]', '', str(v)) or default)
    except Exception:  # noqa: BLE001
        return default


def _positions(p, text):
    """Where each line sits and how wide it may be.

    The lines are wrapped inside the frame, the parts are kept whole, and the parts are spread between
    safe_top and safe_bottom so the frame is used instead of the words crowding the top of it.
    """
    blocks = parts(text)
    lead = _num(p.get('leading')) or (_num(p.get('size'), 64) + 24)
    size = _num(p.get('size'), 64)
    top = _num(p.get('safe_top'), 160)
    bottom = _num(p.get('safe_bottom'), 160)
    side = 80
    right = str(p.get('align', 'right')).lower() in ('end', 'right')
    x = p['width'] - side if right else side
    max_width = p['width'] - 2 * side
    per = max(1, int(max_width / max(1.0, size * 0.5)))
    wrapped = []
    for block in blocks:
        lines = []
        for row in block:
            if len(row) <= per:
                lines.append(row)
                continue
            words, line = row.split(' '), ''
            for w in words:
                if not line:
                    line = w
                elif len(line) + 1 + len(w) <= per:
                    line = line + ' ' + w
                else:
                    lines.append(line)
                    line = w
            if line:
                lines.append(line)
        wrapped.append(lines)
    floor = top
    ceiling = p['height'] - bottom
    usable = max(0, ceiling - floor)
    # the spacing the design asked for, spread so the parts run from safe_top to safe_bottom: the
    # leading grows into the empty frame, and shrinks when the words would run past the bottom
    base = lead
    count = sum(len(b) for b in wrapped)
    gaps = max(0, len(wrapped) - 1)
    lead = base
    if count + gaps * 0.6 > 0:
        lead = int(usable / (count + gaps * 0.6))
    lead = max(min(base, int(base * 0.72)), min(lead, int(base * 1.9)))
    gap = int(lead * 0.6) if gaps else 0
    out = []
    y = floor
    for i, lines in enumerate(wrapped):
        for j, row in enumerate(lines):
            out.append({'line': row, 'y': y + j * lead, 'x': x, 'max_width': max_width})
        y += len(lines) * lead + gap
    filled = (out[-1]['y'] + size - floor) if out else 0
    return {'lines': out, 'filled': filled, 'usable': usable}


def svg(p, piece_text=''):
    """The image: the plan drawn at the platform's size. No font is named that the plan does not
    name, and no colour is drawn that the plan does not carry."""
    w, h = p['width'], p['height']
    size = _num(p.get('size'), 64)
    pos = p.get('positions') or _positions(p, piece_text or p['lines']).get('lines') or []
    anchor = {'right': 'end', 'left': 'start'}.get(str(p['align']).lower(), 'middle')
    body = []
    for at in pos[:40]:
        body.append('<text x="%d" y="%d" font-family="%s" font-weight="%s" font-size="%d" '
                    'fill="%s" text-anchor="%s">%s</text>'
                    % (at['x'], at['y'], _esc(p['family']), _esc(p['weight']), size,
                       _esc(p['text']), anchor, _esc(at['line'])))
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
            '<rect width="%d" height="%d" fill="%s"/>%s</svg>'
            % (w, h, w, h, w, h, _esc(p['background']), ''.join(body)))


def render(piece, brand, piece_text, out_path):
    """Draw the piece into an image file, or say what is missing instead of substituting."""
    gone = missing(piece, brand)
    if gone:
        return {'ok': False, 'why': '؛ '.join(gone), 'missing': gone}
    spec = plan(piece, brand, 1080, 1920)
    spec['lines'] = str(piece_text or '')
    spec['order'] = str(spec.get('order') or '')
    bad = check(spec['lines'], spec['order'])
    if bad:
        return {'ok': False, 'why': '؛ '.join(bad), 'missing': bad}
    laid = _positions(spec, spec['lines'])
    spec['positions'] = laid['lines']
    spec['filled'] = laid['filled']
    spec['usable'] = laid['usable']
    # a layout that leaves more than a third of the frame empty is refused, not shipped
    if laid['usable'] and laid['filled'] and (laid['usable'] - laid['filled']) > laid['usable'] / 3.0:
        why = 'الترتيب سايب أكتر من تلث الكادر فاضي: %d من %d' % (laid['usable'] - laid['filled'], laid['usable'])
        return {'ok': False, 'why': why, 'missing': [why]}
    data = svg(spec, spec['lines'])
    try:
        d = os.path.dirname(out_path)
        if d and not os.path.isdir(d):
            os.makedirs(d)
        with open(out_path, 'w', encoding='utf-8') as f:
            f.write(data)
    except Exception as e:  # noqa: BLE001
        return {'ok': False, 'why': 'The image could not be written: %s' % e}
    return {'ok': True, 'file': out_path, 'plan': spec, 'bytes': len(data.encode('utf-8'))}
