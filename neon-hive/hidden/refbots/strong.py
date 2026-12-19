#!/usr/bin/env python3
"""HIDDEN reference bot, strong level: rule based with self-play tuned parameters."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from hive_core import RulePolicy, load_params, run

if __name__ == "__main__":
    params = load_params(os.path.join(HERE, "strong_params.json"))
    run(lambda init: RulePolicy(init, params))
