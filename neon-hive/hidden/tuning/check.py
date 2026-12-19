"""HIDDEN. Held-out check: params file vs a level on seeds 900001.. (not used in tuning)."""
import sys, json
from multiprocessing import Pool
from arena import duel, factory
from hive_core import RulePolicy, MEDIUM_PARAMS, WeakPolicy, load_params

def job(a):
    seed, params, opp = a
    me = lambda i: RulePolicy(i, params)
    op = {"medium": lambda i: RulePolicy(i, MEDIUM_PARAMS), "weak": WeakPolicy}[opp]
    s1, r1 = duel(seed, me, op); s2, r2 = duel(seed, op, me)
    return s1 + 1 - s2

OFF = int(__import__("os").environ.get("SEED_OFF", "900000"))
if __name__ == "__main__":
    params = load_params(sys.argv[1]); opp = sys.argv[2]; n = int(sys.argv[3]); jobs = int(sys.argv[4]) if len(sys.argv) > 4 else 2
    with Pool(jobs) as p:
        r = p.map(job, [(OFF + k, params, opp) for k in range(1, n + 1)])
    print(opp, "score", sum(r) / (2 * n), "games", 2 * n)
