#!/usr/bin/env python3
"""HIDDEN. GreedyDrift, kept here under its gate-bot name. The policy now lives in
refbots/hive_core.py (GreedyDriftPolicy) and is the official level "drift" (refbots/drift.py)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "refbots"))
from hive_core import GreedyDriftPolicy, run  # noqa: E402,F401

if __name__ == "__main__":
    run(GreedyDriftPolicy)
