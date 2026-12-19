#!/usr/bin/env python3
"""HIDDEN reference bot, Ultra (the scoring opponent; same as level top): the ace parameters plus a 10-turn lookahead (top_core.py, levels.py)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _run import run  # noqa: E402
import levels  # noqa: E402

if __name__ == "__main__":
    run(lambda init: levels.make_level("ultra", init))
