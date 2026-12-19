"""HIDDEN. Hill-climb the parameters of the trial bot (trial_core) to build Max.

Each candidate changes 1-3 parameters of the current best and plays both seats on the
training seeds against each opponent; it replaces the best if its mean score is higher.

  python3 hidden/tuning/max_tune.py ROUNDS SEED0 NSEEDS OPP1 [OPP2 ...] > logs/max_tune.log
"""
import json
import random
import sys

import arena
import trial_core

SPACE = {
    "RES_FRAC": [0.0, 0.15, 0.3, 0.5, 0.7],
    "ATK_FRAC": [0.0, 0.2, 0.4],
    "KW": [1.0, 2.0, 3.0, 5.0],
    "CW": [2.0, 5.0, 10.0],
    "NT": [1, 2, 3, 5],
    "HOLDK": [0, 4, 8, 16],
    "EMUL": [1.0, 1.5, 2.0, 3.0, 4.0],
    "WEAK": [0, 1],
    "HH": [3, 6, 10],
}


def evaluate(over, seeds, opps):
    jobs = []
    for o in opps:
        for s in seeds:
            jobs.append(("duel", s, [{"base": "trial", "over": over}, o], None))
            jobs.append(("duel", s, [o, {"base": "trial", "over": over}], None))
    res = arena.run_many(jobs)
    per = {}
    for i, r in enumerate(res):
        if "error" in r:
            raise RuntimeError(r["error"])
        me = 0 if i % 2 == 0 else 1
        v = 0.5 if r["draw"] else (1.0 if r["winner"] == me else 0.0)
        o = json.dumps(opps[i // (2 * len(seeds))], sort_keys=True)
        per.setdefault(o, []).append(v)
    per = {k: sum(v) / len(v) for k, v in per.items()}
    return sum(per.values()) / len(per), per


def main():
    rounds, s0, ns = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    opps = [json.loads(a) if a.startswith("{") else a for a in sys.argv[4:]]
    seeds = range(s0, s0 + ns)
    rng = random.Random(1)
    best = {}
    bs, per = evaluate(best, seeds, opps)
    print(f"[0/{rounds}] {bs:.3f} {per} {best}", flush=True)
    for i in range(1, rounds + 1):
        cand = dict(best)
        for k in rng.sample(sorted(SPACE), rng.choice([1, 1, 2, 3])):
            cand[k] = rng.choice([v for v in SPACE[k] if v != cand.get(k, trial_core.Bot.DEFAULTS[k])])
        sc, per = evaluate(cand, seeds, opps)
        mark = ""
        if sc > bs:
            best, bs, mark = cand, sc, "  <- best"
        print(f"[{i}/{rounds}] {sc:.3f} {per} {cand}{mark}", flush=True)
    print("BEST", bs, json.dumps(best), flush=True)


if __name__ == "__main__":
    main()
