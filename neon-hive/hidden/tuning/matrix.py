"""HIDDEN. In-process round robin between reference levels under the current rules.

  python3 hidden/tuning/matrix.py SEEDS JOBS [levels...] [--params name=path.json ...]
Prints, per pair, A's score, seat-dependent maps, median turns, end reasons.
"""
import json, os, sys, statistics
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import arena

EXTRA = {}


def make(level):
    if level in EXTRA:
        return arena.factory("params", EXTRA[level])
    return arena.factory(level)


def job(a):
    la, lb, seed, seat, extra = a
    EXTRA.update(extra)
    fa, fb = make(la), make(lb)
    if seat == 0:
        s, res = arena.duel(seed, fa, fb)
    else:
        s2, res = arena.duel(seed, fb, fa)
        s = 1 - s2
    return la, lb, seed, seat, s, res["turns"], res["end"]


def main():
    args = sys.argv[1:]
    extra = {}
    if "--params" in args:
        k = args.index("--params")
        for spec in args[k + 1:]:
            n, p = spec.split("=")
            extra[n] = json.load(open(p))["params"]
        args = args[:k]
    nseeds, jobs = int(args[0]), int(args[1])
    off = int(os.environ.get("SEED_OFF", "0"))
    levels = args[2:] or ["strong", "medium", "weak", "drift"]
    pairs = [(levels[i], levels[j]) for i in range(len(levels)) for j in range(i + 1, len(levels))]
    tasks = [(a, b, off + s, seat, extra) for a, b in pairs for s in range(1, nseeds + 1) for seat in (0, 1)]
    out = {}
    with ProcessPoolExecutor(jobs) as ex:
        for la, lb, seed, seat, s, t, end in ex.map(job, tasks, chunksize=4):
            out.setdefault((la, lb), []).append((seed, seat, s, t, end))
    report = []
    for (la, lb), g in out.items():
        by = {}
        for seed, seat, s, t, end in g:
            by.setdefault(seed, {})[seat] = s
        flips = sum(1 for r in by.values() if r[0] != r[1])
        ends = {}
        for x in g:
            ends[x[4]] = ends.get(x[4], 0) + 1
        row = {"a": la, "b": lb, "score": round(sum(x[2] for x in g) / len(g), 3),
               "games": len(g), "seat_flips": flips,
               "median_turns": statistics.median(x[3] for x in g), "ends": ends}
        report.append(row)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
