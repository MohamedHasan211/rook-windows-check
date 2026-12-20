# -*- coding: utf-8 -*-
"""Every Arabic string literal in a Python file, as the English-only test reads them.

A file-level label is not enough for the one file that renders text to the screen: rooklib.py holds
thousands of Arabic characters, most of them rules and examples the work needs, and a new Arabic
label added there tomorrow would pass a per-file check. This pulls the literals out so each one can
be labelled.
"""
import re

ARABIC = re.compile('[\u0600-\u06ff]')
_LIT = re.compile(r"'([^'\\\n]*)'" + '|' + r'"([^"\\\n]*)"')


def literals(path):
    with open(path, encoding='utf-8') as f:
        src = f.read()
    out = []
    for a, b in _LIT.findall(src):
        t = a or b
        if ARABIC.search(t):
            out.append(t)
    return out
