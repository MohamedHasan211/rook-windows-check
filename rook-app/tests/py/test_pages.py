# -*- coding: utf-8 -*-
"""The picker, and what a page has to look like for the reader to read it.

What this can prove: the reader reads every label it was taught, out of a page laid out the way a
page lays numbers out; and a page that renames a label comes back as a gap that names the label,
never as a number under a neighbouring name. What it cannot prove: that today's live pages still
carry those labels. That needs a read of his own signed-in accounts, and there is no way to write
that here without them.
"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
os.environ['ROOK_DATA'] = tempfile.mkdtemp(prefix='rook-pages-')
import reader  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


def page(labels):
    """A page shaped the way a page prints numbers: the label, then the number under it."""
    out = []
    for i, lab in enumerate(labels):
        out.append(lab.upper())
        out.append('%d' % (1200 + i * 37))
        out.append('')
    return '\n'.join(out)


# ---- 1. every platform the picker offers has at least one view it was taught, with labels
offered = reader.platforms()
check(bool(offered), 'the picker offers no platform')
for plat in offered:
    views = reader.SCREENS.get(plat) or {}
    check(bool(views), '%r is offered with no view' % plat)
    for view, labels in views.items():
        check(bool(labels), '%r on %r was taught no labels' % (view, plat))

# ---- 2. every taught view reads its own labels out of a page that carries them
for plat in offered:
    for view, labels in sorted((reader.SCREENS.get(plat) or {}).items()):
        got = reader.read_page(plat, view, 'https://example.test/page', page(labels))
        check(got['ok'] is True, '%s / %s: a page carrying every taught label was not read: %r'
              % (plat, view, got.get('gaps', [])[:2]))
        names = [n['name'] for n in got.get('numbers') or []]
        check(bool(names), '%s / %s: no number came out of a page carrying every taught label' % (plat, view))
        for n in names:
            check(n in labels, '%s / %s: a number was filed under %r, which was never taught'
                  % (plat, view, n))
            check(isinstance(n, str) and n == n.lower(), '%s / %s: a label came back not as taught: %r'
                  % (plat, view, n))
        for g in got.get('gaps') or []:
            check(g['said'] == reader.NO_NUMBERS,
                  '%s / %s: a page it was taught came back as an unknown screen: %r' % (plat, view, g))
            check('did not show' in g.get('what', ''),
                  '%s / %s: a gap does not say which label the page did not show: %r' % (plat, view, g))

# ---- 3. drift: a renamed label is a gap that names it, not a number under a neighbour
# 'accounts reached' renamed to 'reached accounts' still holds the letters of 'reach'. Before this
# test, the reader reported 'reach' from that line, which is a number read off the wrong metric.
drift = page(['accounts reached', 'impressions']).replace('ACCOUNTS REACHED', 'REACHED ACCOUNTS')
got = reader.read_page('instagram', 'the analytics overview', 'https://example.test/page', drift)
names = [n['name'] for n in got.get('numbers') or []]
check('reach' not in names, 'a renamed label was read as a neighbouring label: %r' % (names,))
check('accounts reached' not in names, 'a renamed label still produced its own number: %r' % (names,))
check(any('accounts reached' in (g.get('what') or '') for g in got.get('gaps') or []),
      'the renamed label did not come back as a gap naming it: %r' % (got.get('gaps'),))
check('impressions' in names, 'a label that was still on the page was lost because another drifted: %r' % (names,))

# the same for a label swallowed by a longer word on the page
swallowed = page(['views', 'likes']).replace('VIEWS', 'PREVIEWS')
got2 = reader.read_page('tiktok', 'a post', 'https://example.test/p', swallowed)
check('views' not in [n['name'] for n in got2.get('numbers') or []],
      'a label inside a longer word was read as the label: %r' % (got2.get('numbers'),))

# ---- 4. a page with none of the taught labels is a gap in the tool's own words, not a zero
nothing = reader.read_page('instagram', 'the analytics overview', 'https://example.test/x',
                           'Something else entirely\n42\n')
check(nothing['ok'] is False, 'a page with no taught label was read anyway')
check(nothing['gaps'][0]['said'] == reader.UNKNOWN_SCREEN,
      'a page it does not know is not reported as an unknown screen: %r' % (nothing['gaps'],))

# ---- 5. a page it was never taught for that view is a gap, not the nearest view
wrong_view = reader.read_page('instagram', 'the audience', 'https://example.test/x', page(['reach']))
check(any(g['said'] == reader.UNKNOWN_SCREEN or 'did not show' in g.get('what', '')
          for g in wrong_view.get('gaps') or []),
      'a page read as the wrong view did not come back as a gap: %r' % (wrong_view,))

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the pages: every offered platform has views it was taught, every taught label is read from a '
      'page that carries it, and a renamed label is a named gap rather than a number under a '
      'neighbouring name')
