"""HIDDEN. Tune RulePolicy parameters by self-play with a simple evolution strategy.

Each generation:
  * sample LAMBDA candidates around the current mean (antithetic pairs, normalised space);
  * each candidate plays MAPS maps x 2 seats against the medium bot and the same against
    the current champion (the previous mean), on maps that change every generation;
  * the mean moves toward the best MU candidates (rank weighted); sigma decays slowly.
The champion after the last generation is written to strong_params.json.

Usage: python3 tune.py --gens 70
Phase 2 (what produced the shipped strong bot): start from phase 1 and add the weak bot
to the opponents so the strong level does not trade away defence against greedy play:
       python3 tune.py --gens 30 --start strong_params_phase1.json --vs-weak --sigma 0.08 --seed-base 200000
Phase 3: start again from medium, weight games against weak twice:
       python3 tune.py --gens 40 --vs-weak --weak-weight 2 --sigma 0.10 --seed-base 300000
Rules v2 (square law, knockout, no fog): continue from the v1 strong bot, with weak and
GreedyDrift added as opponents:
       python3 tune.py --gens 40 --start ../refbots/strong_params_v1.json --vs-weak --vs-drift \
           --sigma 0.10 --seed-base 400000 --out strong_params_v2.json --log tune_log_v2.jsonl
"""

import argparse
import json
import math
import os
import random
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from arena import duel, factory  # noqa: E402
from hive_core import MEDIUM_PARAMS, GreedyDriftPolicy, RulePolicy, WeakPolicy, load_params  # noqa: E402

SPACE = {  # name: (low, high)
    "def_frac": (0.0, 2.0),
    "def_sum_frac": (0.0, 1.0),
    "margin_frac": (0.0, 0.6),
    "margin_abs": (0.0, 8.0),
    "w_neutral": (0.2, 3.0),
    "w_enemy": (0.2, 6.0),
    "w_energy": (0.0, 10.0),
    "cost_offset": (0.5, 10.0),
    "push_frac": (0.0, 1.0),
    "neutral_cost": (0.0, 10.0),
    "energy_front_bonus": (0.0, 5.0),
    "weakspot": (0.0, 3.0),
    "flow_frac": (0.3, 1.0),
    "keep_interior": (0.0, 5.0),
    "evac_lead": (1.0, 6.0),
    "front_share": (0.0, 1.0),
    "ahead_aggr": (0.0, 0.9),
}
NAMES = list(SPACE)


def to_unit(params):
    return [(params[k] - SPACE[k][0]) / (SPACE[k][1] - SPACE[k][0]) for k in NAMES]


def from_unit(x):
    return {k: SPACE[k][0] + min(1.0, max(0.0, v)) * (SPACE[k][1] - SPACE[k][0]) for k, v in zip(NAMES, x)}


def _job(args):
    cand_id, params, opp_params, seed = args
    me = lambda init: RulePolicy(init, params)          # noqa: E731
    if opp_params == "weak":
        op = WeakPolicy
    elif opp_params == "drift":
        op = GreedyDriftPolicy
    else:
        op = lambda init: RulePolicy(init, opp_params)  # noqa: E731
    s1, _ = duel(seed, me, op)
    s2, _ = duel(seed, op, me)
    return cand_id, opp_params in ("weak", "drift"), s1 + (1.0 - s2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gens", type=int, default=60)
    ap.add_argument("--lam", type=int, default=12)
    ap.add_argument("--maps", type=int, default=4)
    ap.add_argument("--sigma", type=float, default=0.15)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--out", default=os.path.join(HERE, "..", "refbots", "strong_params.json"))
    ap.add_argument("--log", default=os.path.join(HERE, "tune_log.jsonl"))
    ap.add_argument("--rng", type=int, default=2026)
    ap.add_argument("--start", help="params JSON to start from (default: medium)")
    ap.add_argument("--vs-weak", action="store_true", help="also play every candidate against the weak bot")
    ap.add_argument("--vs-drift", action="store_true", help="also play every candidate against GreedyDrift")
    ap.add_argument("--seed-base", type=int, default=100_000)
    ap.add_argument("--weak-weight", type=float, default=1.0, help="weight of games against the weak bot")
    a = ap.parse_args()

    rng = random.Random(a.rng)
    mean = to_unit(load_params(a.start) if a.start else MEDIUM_PARAMS)
    sigma = a.sigma
    mu = a.lam // 2
    w = [math.log(mu + 0.5) - math.log(i + 1) for i in range(mu)]
    w = [x / sum(w) for x in w]
    log = open(a.log, "a")
    seed_base = a.seed_base
    with Pool(a.jobs) as pool:
        for g in range(a.gens):
            t0 = time.time()
            champ = from_unit(mean)
            eps = []
            for _ in range(a.lam // 2):
                e = [rng.gauss(0, 1) for _ in NAMES]
                eps.append(e)
                eps.append([-x for x in e])
            cands = [from_unit([m + sigma * e for m, e in zip(mean, ei)]) for ei in eps]
            seeds = [seed_base + g * 50 + k for k in range(a.maps)]
            jobs = []
            for cid, c in enumerate(cands):
                for s in seeds:
                    jobs.append((cid, c, MEDIUM_PARAMS, s))
                    jobs.append((cid, c, champ, s))
                    if a.vs_weak:
                        jobs.append((cid, c, "weak", s))
                    if a.vs_drift:
                        jobs.append((cid, c, "drift", s))
            score = [0.0] * len(cands)
            for cid, is_weak, s in pool.imap_unordered(_job, jobs, chunksize=2):
                score[cid] += s * (a.weak_weight if is_weak else 1.0)
            n_games = (4 + 2 * a.weak_weight * (int(a.vs_weak) + int(a.vs_drift))) * a.maps
            order = sorted(range(len(cands)), key=lambda i: -score[i])
            new = [0.0] * len(NAMES)
            for rank, cid in enumerate(order[:mu]):
                x = to_unit(cands[cid])
                for k in range(len(NAMES)):
                    new[k] += w[rank] * x[k]
            mean = [min(1.0, max(0.0, v)) for v in new]
            sigma = max(0.04, sigma * 0.985)
            rec = {"gen": g, "best": score[order[0]] / n_games, "median": sorted(score)[len(score) // 2] / n_games,
                   "sigma": round(sigma, 4), "secs": round(time.time() - t0, 1), "mean": from_unit(mean)}
            log.write(json.dumps(rec) + "\n")
            log.flush()
            print(f"gen {g:3d} best={rec['best']:.2f} median={rec['median']:.2f} sigma={sigma:.3f} "
                  f"{rec['secs']}s", flush=True)
            with open(a.out, "w") as f:
                json.dump({"note": "HIDDEN. Tuned by hidden/tuning/tune.py (self-play ES).",
                           "generation": g, "params": {k: round(v, 4) for k, v in from_unit(mean).items()}},
                          f, indent=2)


if __name__ == "__main__":
    main()
