"""HIDDEN. Coordinate search for the strong level under rules v2.

Start from a params file; for each parameter try a step up and a step down; a change is kept
when the new params beat the current champion on training maps (seeds 500001..) by at least
--accept. Repeats for --rounds with halving steps. Writes the champion after every acceptance.

  python3 coord.py start.json out.json --rounds 3 --maps 50 --jobs 4
"""
import argparse, json, os, sys
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import arena
from tune import SPACE, NAMES
from hive_core import load_params


def _g(a):
    pa, pb, seed = a
    return arena.paired(seed, arena.factory("params", pa), arena.factory("params", pb))


def match(ex, pa, pb, seeds):
    return sum(ex.map(_g, [(pa, pb, s) for s in seeds])) / (2 * len(seeds))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("start")
    ap.add_argument("out")
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--maps", type=int, default=50)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--accept", type=float, default=0.56)
    ap.add_argument("--step", type=float, default=0.15)
    ap.add_argument("--seed-base", type=int, default=500000)
    a = ap.parse_args()
    champ = load_params(a.start)
    log = open(os.path.join(HERE, "coord_log.jsonl"), "a")
    step = a.step
    gen = 0
    with ProcessPoolExecutor(a.jobs) as ex:
        for rnd in range(a.rounds):
            for k in NAMES:
                lo, hi = SPACE[k]
                for sgn in (1, -1):
                    v = min(hi, max(lo, champ[k] + sgn * step * (hi - lo)))
                    if abs(v - champ[k]) < 1e-9:
                        continue
                    cand = dict(champ, **{k: round(v, 4)})
                    seeds = [a.seed_base + gen * 100 + i for i in range(1, a.maps + 1)]
                    gen += 1
                    sc = match(ex, cand, champ, seeds)
                    rec = {"round": rnd, "param": k, "value": round(v, 4), "score_vs_champ": sc}
                    log.write(json.dumps(rec) + "\n"); log.flush()
                    print(rec, flush=True)
                    if sc >= a.accept:
                        champ = cand
                        with open(a.out, "w") as f:
                            json.dump({"note": "HIDDEN. Coordinate search under rules v2 (hidden/tuning/coord.py).",
                                       "params": champ}, f, indent=2)
                        break
            step /= 2
    with open(a.out, "w") as f:
        json.dump({"note": "HIDDEN. Coordinate search under rules v2 (hidden/tuning/coord.py).",
                   "params": champ}, f, indent=2)


if __name__ == "__main__":
    main()
