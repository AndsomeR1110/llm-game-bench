#!/usr/bin/env python3
"""HIDDEN reference bot, top level: the strong bot plus a short lookahead (see hive_search.py)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from hive_core import run
from hive_search import LookaheadPolicy

if __name__ == "__main__":
    run(lambda init: LookaheadPolicy(init))
