#!/usr/bin/env python3
"""HIDDEN. Official 1v1 score of a candidate bot.

The candidate plays Ultra (the strongest regular reference bot) on the 100 secret maps in
hidden/official_seeds_duel.json, both seats per map: 200 games. Win = 1, draw = 0.5, loss = 0.
Official score = the win rate against Ultra (0..1).

--max also plays Max, the stronger reference bot, the same way; its win rate is reported on
its own (use it when the candidate clears the "beats Ultra easily" line: a score of at least
0.70 against Ultra, i.e. 140 of 200 points; the result marks this as max_line_cleared). --ladder plays the
four lower levels instead (weak, medium, upper, strong): a diagnostic, not part of the score.

  python3 hidden/official_score.py --candidate "python3 path/to/agent_bot.py" --jobs 2 [--max] \
      --out results/agent_official.json [--replays replays/agent] [--logs logs/agent]
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from starfleet.evaluate import evaluate, parse_seeds  # noqa: E402
from starfleet.match import bot_command  # noqa: E402

ULTRA = ("ultra", "hidden/refbots/ultra.py")
MAX = ("max", "hidden/refbots/max.py")
LADDER = [  # diagnostic only, easiest first
    ("weak", "hidden/refbots/weak.py"),
    ("medium", "hidden/refbots/medium.py"),
    ("upper", "hidden/refbots/upper.py"),
    ("strong", "hidden/refbots/strong.py"),
]
SEEDS = os.path.join(HERE, "official_seeds_duel.json")
MAX_LINE = 0.70  # play Max when the score against Ultra reaches this (decided 2026-12-18)


def official_score(candidate, jobs=2, seeds=SEEDS, replays=None, logs=None, progress=False,
                   with_max=False, ladder=False):
    levels = [ULTRA] + ([MAX] if with_max else []) + (LADDER if ladder else [])
    per = {}
    for name, path in levels:
        summary, _games = evaluate(candidate, bot_command(os.path.join(ROOT, path)), parse_seeds(seeds),
                                   jobs, ("candidate", name),
                                   os.path.join(replays, name) if replays else None,
                                   os.path.join(logs, name) if logs else None, progress=progress)
        per[name] = summary
    return {"candidate": candidate, "official_score": per["ultra"]["score"],
            "max_line_cleared": per["ultra"]["score"] >= MAX_LINE,
            "max_score": per["max"]["score"] if with_max else None,
            "per_level": {n: per[n]["score"] for n, _ in levels}, "details": per}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--seeds", default=SEEDS, help="default: the 100 secret official seeds")
    ap.add_argument("--out")
    ap.add_argument("--replays")
    ap.add_argument("--logs")
    ap.add_argument("--progress", action="store_true")
    ap.add_argument("--max", action="store_true", help="also play Max (reported on its own)")
    ap.add_argument("--ladder", action="store_true", help="also play the four lower levels (diagnostic)")
    a = ap.parse_args()
    res = official_score(bot_command(a.candidate), a.jobs, a.seeds, a.replays, a.logs, a.progress,
                         a.max, a.ladder)
    print(json.dumps({k: res[k] for k in ("candidate", "official_score", "max_line_cleared", "max_score", "per_level")}, ensure_ascii=False, indent=2))
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
