#!/usr/bin/env python3
"""HIDDEN reference bot, drift level (level 2 of 4): greedy expansion leaning toward the enemy."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hive_core import GreedyDriftPolicy, run

if __name__ == "__main__":
    run(GreedyDriftPolicy)
