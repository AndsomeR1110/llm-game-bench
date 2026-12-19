#!/usr/bin/env python3
"""HIDDEN reference bot, level medium (parameters in levels.py)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _run import run  # noqa: E402
import fleet_core, levels  # noqa: E402

if __name__ == "__main__":
    run(lambda init: levels.make_level("medium", init))
