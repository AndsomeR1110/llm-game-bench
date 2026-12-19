#!/usr/bin/env python3
"""HIDDEN reference bot, weak level: greedy expansion."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hive_core import WeakPolicy, run

if __name__ == "__main__":
    run(WeakPolicy)
