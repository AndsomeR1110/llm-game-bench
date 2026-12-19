"""HIDDEN. Fast in-process games between reference policies (no subprocess, no time limit)."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "hidden", "refbots"))
from neonhive.config import mode_config
from neonhive.match import play_game
from neonhive.bots import InProcessBot
from hive_core import WeakPolicy, GreedyDriftPolicy, RulePolicy, MEDIUM_PARAMS, load_params

STRONG_PATH = os.path.join(ROOT, "hidden", "refbots", "strong_params.json")


def factory(level, params=None):
    if level == "weak":
        return WeakPolicy
    if level == "drift":
        return GreedyDriftPolicy
    if level == "medium":
        return lambda init: RulePolicy(init, MEDIUM_PARAMS)
    if level == "strong":
        pr = load_params(STRONG_PATH)
        return lambda init: RulePolicy(init, pr)
    if level == "upper":
        pr = load_params(os.path.join(ROOT, "hidden", "refbots", "upper_params.json"))
        return lambda init: RulePolicy(init, pr)
    if level == "top":
        from hive_search import LookaheadPolicy
        return lambda init: LookaheadPolicy(init)
    if level == "top_search":
        from hive_search import LookaheadPolicy
        return lambda init: LookaheadPolicy(init, search=params)
    if level == "params":
        return lambda init: RulePolicy(init, params)
    raise ValueError(level)


def duel(seed, fa, fb, mode="duel"):
    """Returns score for A in [0, 0.5, 1] and the result."""
    cfg = mode_config(mode, **json.loads(os.environ.get("NH_OVERRIDES", "{}")))
    res = play_game(cfg, seed, [InProcessBot(fa, "A"), InProcessBot(fb, "B")])
    if res["draw"]:
        return 0.5, res
    return (1.0 if res["winner"] == 0 else 0.0), res


def paired(seed, fa, fb):
    """Play both seats on one map; returns A's total score out of 2."""
    s1, _ = duel(seed, fa, fb)
    s2, _ = duel(seed, fb, fa)
    return s1 + (1 - s2)
