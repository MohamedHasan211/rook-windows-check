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



def _positions(p, text):
    """Where each line sits and how wide it may be: numbers the renderer draws, so the same renderer
    serves every piece and only these numbers change."""
    rows = [x for x in str(text or '').split('\n') if x.strip()]
    try:
        lead = int(re.sub(r'[^0-9]', '', str(p.get('leading'))) or 0)
    except Exception:  # noqa: BLE001
        lead = 0
    if not lead:
        try:
            lead = int(re.sub(r'[^0-9]', '', str(p.get('size'))) or 64) + 24
        except Exception:  # noqa: BLE001
            lead = 88
    try:
        top = int(re.sub(r'[^0-9]', '', str(p.get('safe_top'))) or 160)
    except Exception:  # noqa: BLE001
        top = 160
    side = 80
    # a line wider than the frame is wrapped before it is drawn, so nothing runs off the edge
    try:
        size = int(re.sub(r'[^0-9]', '', str(p.get('size'))) or 64)
    except Exception:  # noqa: BLE001
        size = 64
    per = max(1, int((p['width'] - 2 * side) / max(1.0, size * 0.56)))
    wrapped = []
    for row in rows:
        if len(row) <= per:
            wrapped.append(row)
            continue
        words, line = row.split(' '), ''
        for w in words:
            if not line:
                line = w
            elif len(line) + 1 + len(w) <= per:
                line = line + ' ' + w
            else:
                wrapped.append(line)
                line = w
        if line:
            wrapped.append(line)
    out = []
    for i, row in enumerate(wrapped):
        out.append({'line': row, 'y': top + i * lead,
                    'x': p['width'] - side
                    if str(p.get('align', 'right')).lower() in ('end', 'right') else side,
                    'max_width': p['width'] - 2 * side})
    return out


def svg(p, piece_text=''):
    """The image: the plan drawn at the platform's size. No font is named that the plan does not
    name, and no colour is drawn that the plan does not carry."""
    w, h = p['width'], p['height']
    size = 64
    try:
        size = int(re.sub(r'[^0-9]', '', str(p['size'])) or 64)
    except Exception:  # noqa: BLE001
        size = 64
    lead = size + 24
    try:
        lead = int(re.sub(r'[^0-9]', '', str(p['leading'])) or lead)
    except Exception:  # noqa: BLE001
        lead = size + 24
    rows = [x for x in str(piece_text or p['lines'] or '').split('\n') if x.strip()]
    pos = p.get('positions') or _positions(p, piece_text or p['lines'])
    anchor = {'right': 'end', 'left': 'start'}.get(str(p['align']).lower(), 'middle')
    x = w - 80 if anchor == 'end' else (80 if anchor == 'start' else w // 2)
    body = []
    # the wrapped lines are what is drawn: a line that did not fit is broken before it reaches here
    draw = [q['line'] for q in pos] if pos else rows
    for i, row in enumerate(draw[:24]):
        at = pos[i] if i < len(pos) else {'x': x, 'y': 160 + i * lead}
        body.append('<text x="%d" y="%d" font-family="%s" font-weight="%s" font-size="%d" '
                    'fill="%s" text-anchor="%s">%s</text>'
                    % (at['x'], at['y'], _esc(p['family']), _esc(p['weight']), size,
                       _esc(p['text']), anchor, _esc(row)))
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
    spec['positions'] = _positions(spec, spec['lines'])
    data = svg(spec, piece_text)
    try:
        d = os.path.dirname(out_path)
        if d and not os.path.isdir(d):
            os.makedirs(d)
        with open(out_path, 'w', encoding='utf-8') as f:
            f.write(data)
    except Exception as e:  # noqa: BLE001
        return {'ok': False, 'why': 'The image could not be written: %s' % e}
    return {'ok': True, 'file': out_path, 'plan': spec, 'bytes': len(data.encode('utf-8'))}
