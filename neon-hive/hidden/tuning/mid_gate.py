"""HIDDEN. Tune a level between medium and strong.
  python3 hidden/tuning/mid_gate.py N JOBS SEED_START CANDS_JSON
CANDS_JSON: {"name": {"t": 0.5, "over": {...}}}  t = interpolation medium(0) -> strong(1).
Every candidate plays the four clustered test bots (and medium/strong) on N seeds x 2 seats.
"""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import arena, spread
from hive_core import MEDIUM_PARAMS, load_params

TESTS = ["medium_no_reserve", "strong_es_rejected", "strong_phase1", "strong_v1",
         "medium", "strong", "strong_v1_no_reserve", "blend_medium_strong", "drift"]


def cand_params(spec):
    strong = load_params(arena.STRONG_PATH)
    t = spec.get("t", 0.5)
    base = spec.get("base")
    if base:
        p = dict(spread.variants()[base]) if base in spread.variants() else dict(strong)
    else:
        p = {k: MEDIUM_PARAMS[k] * (1 - t) + strong[k] * t for k in MEDIUM_PARAMS}
    p.update(spec.get("over", {}))
    return p


def job(a):
    cp, test, seed, seat = a
    fc = arena.factory("params", cp)
    ft = spread.make(test)
    if seat == 0:
        s, _ = arena.duel(seed, ft, fc)
    else:
        s2, _ = arena.duel(seed, fc, ft)
        s = 1 - s2
    return s          # score of the TEST bot vs candidate


if __name__ == "__main__":
    n, jobs, start = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    cands = json.loads(sys.argv[4])
    tests = sys.argv[5].split(",") if len(sys.argv) > 5 else TESTS
    with ProcessPoolExecutor(jobs) as ex:
        for name, spec in cands.items():
            cp = cand_params(spec)
            out = {}
            for t in tests:
                tasks = [(cp, t, start + k, seat) for k in range(n) for seat in (0, 1)]
                out[t] = round(sum(ex.map(job, tasks, chunksize=4)) / len(tasks), 3)
            print(json.dumps({"cand": name, "spec": spec, "test_vs_cand": out}), flush=True)
