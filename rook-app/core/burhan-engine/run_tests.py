# -*- coding: utf-8 -*-
"""Runs the engine's own tests from wherever this file sits.

    python3 burhan-engine/run_tests.py

The tests import the engine modules by name, so this puts this folder on the path first.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

if __name__ == '__main__':
    suite = unittest.defaultTestLoader.discover(os.path.join(HERE, 'tests'))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
