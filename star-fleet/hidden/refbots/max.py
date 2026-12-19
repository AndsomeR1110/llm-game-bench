#!/usr/bin/env python3
"""HIDDEN reference bot, Max (the stronger check, played only by candidates that beat Ultra easily; max_core.py, levels.py)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _run import run  # noqa: E402
import levels  # noqa: E402

if __name__ == "__main__":
    run(lambda init: levels.make_level("max", init))
