import sys, json
from multiprocessing import Pool
from arena import duel
from hive_core import RulePolicy, MEDIUM_PARAMS, WeakPolicy, load_params
def job(a):
    seed, params, opp = a
    me = lambda i: RulePolicy(i, params)
    op = {"medium": lambda i: RulePolicy(i, MEDIUM_PARAMS), "weak": WeakPolicy}[opp]
    s1, _ = duel(seed, me, op); s2, _ = duel(seed, op, me)
    return s1 + 1 - s2
OPPS = ("weak", "medium")
if __name__ == "__main__":
    base = load_params(sys.argv[1]); n = int(sys.argv[2])
    variants = json.loads(sys.argv[3])
    if len(sys.argv) > 4: OPPS = tuple(sys.argv[4].split(","))
    with Pool(4) as p:
        for name, ov in variants.items():
            P = dict(base); P.update(ov)
            out = []
            for opp in OPPS:
                r = p.map(job, [(900000 + k, P, opp) for k in range(1, n + 1)])
                out.append(f"{opp} {sum(r)/(2*n):.3f}")
            print(name, *out, flush=True)
