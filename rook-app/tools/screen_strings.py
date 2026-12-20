# -*- coding: utf-8 -*-
"""The strings that reach the screen from a file that is otherwise content.

core/rooklib.py holds his words and the rules' words, and it is labelled content, which is right for
most of it. But the same file also builds the messages the screens print: a refusal, a reason, the
label on a row. Those are chrome, they must be English, and until now nothing proved it because the
file was labelled content and skipped.

This reads the file as a syntax tree rather than as text, so a string is only counted when it is
assigned to a key the screens read. A docstring, a comment, a rule quoted from the book or one of
his own examples cannot be mistaken for chrome, and a chrome message written in Arabic cannot hide
among them.
"""
import ast
import re

# the keys whose values the screens print. A string under one of these is chrome.
SCREEN_KEYS = (
    'message', 'messages', 'why', 'check', 'short', 'label', 'found', 'state', 'open_line',
    'verdict', 'hint', 'note', 'detail', 'title', 'fix', 'refused', 'says',
)

ARABIC = re.compile(r'[\u0600-\u06ff]')


def screen_strings(path):
    """Every string literal that sits under a key the screens print, with its line number."""
    with open(path, encoding='utf-8') as f:
        tree = ast.parse(f.read())
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Dict):
            continue
        for k, v in zip(node.keys, node.values):
            if not (isinstance(k, ast.Constant) and isinstance(k.value, str)):
                continue
            if k.value not in SCREEN_KEYS:
                continue
            for n in ast.walk(v):
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.strip():
                    out.append({'line': getattr(n, 'lineno', 0), 'key': k.value, 'text': n.value})
    return out


def arabic_screen_strings(path):
    return [s for s in screen_strings(path) if ARABIC.search(s['text'])]
