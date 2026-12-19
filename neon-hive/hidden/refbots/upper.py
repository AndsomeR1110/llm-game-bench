#!/usr/bin/env python3
"""HIDDEN reference bot, upper-medium level: strong params with slower interior flow and no
sideways reinforcement along the front (between medium and strong)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from hive_core import RulePolicy, load_params, run

if __name__ == "__main__":
    params = load_params(os.path.join(HERE, "upper_params.json"))
    run(lambda init: RulePolicy(init, params))
