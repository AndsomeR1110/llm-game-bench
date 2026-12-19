#!/usr/bin/env python3
"""HIDDEN. Launcher for a test variant from spread.py:  python3 hidden/tuning/variant_bot.py strong_v1"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import spread
from hive_core import run

if __name__ == "__main__":
    run(spread.make(sys.argv[1]))
