#!/usr/bin/env python3
"""HIDDEN. Official 1v1 score of a candidate bot.

The candidate plays each of the five reference levels (weak, medium, upper, strong, top) on the
100 secret maps in hidden/official_seeds_duel.json, both seats per map: 5 x 200 = 1000 games.
Per level: win rate, a draw counts half. Official score = mean of the five win rates (0..1).

  python3 hidden/official_score.py --candidate "python3 path/to/agent_bot.py" --jobs 2 \
      --out results/agent_official.json [--replays replays/agent] [--logs logs/agent]
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from neonhive.evaluate import evaluate, parse_seeds  # noqa: E402
from neonhive.match import bot_command  # noqa: E402

LEVELS = [  # (name, launcher), easiest first
    ("weak", "hidden/refbots/weak.py"),
    ("medium", "hidden/refbots/medium.py"),
    ("upper", "hidden/refbots/upper.py"),
    ("strong", "hidden/refbots/strong.py"),
    ("top", "hidden/refbots/top.py"),
]
SEEDS = os.path.join(HERE, "official_seeds_duel.json")


def official_score(candidate, jobs=2, seeds=SEEDS, replays=None, logs=None, progress=False):
    per = {}
    for name, path in LEVELS:
        summary, _games = evaluate(candidate, bot_command(os.path.join(ROOT, path)), parse_seeds(seeds),
                                   jobs, ("candidate", name),
                                   os.path.join(replays, name) if replays else None,
                                   os.path.join(logs, name) if logs else None, progress=progress)
        per[name] = summary
    score = sum(per[n]["score"] for n, _ in LEVELS) / len(LEVELS)
    return {"candidate": candidate, "official_score": round(score, 4),
            "per_level": {n: per[n]["score"] for n, _ in LEVELS}, "details": per}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--seeds", default=SEEDS, help="default: the 100 secret official seeds")
    ap.add_argument("--out")
    ap.add_argument("--replays")
    ap.add_argument("--logs")
    ap.add_argument("--progress", action="store_true")
    a = ap.parse_args()
    res = official_score(bot_command(a.candidate), a.jobs, a.seeds, a.replays, a.logs, a.progress)
    print(json.dumps({k: res[k] for k in ("candidate", "official_score", "per_level")}, ensure_ascii=False, indent=2))
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
