#!/usr/bin/env python3
"""HIDDEN reference bot, medium level: rule based with hand-set parameters."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hive_core import RulePolicy, MEDIUM_PARAMS, run

if __name__ == "__main__":
    run(lambda init: RulePolicy(init, MEDIUM_PARAMS))
