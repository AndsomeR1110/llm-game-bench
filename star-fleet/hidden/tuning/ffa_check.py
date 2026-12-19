"""HIDDEN. 4-player FFA sanity check: seat fairness with four equal bots, and a rotated mixed table.
python3 hidden/tuning/ffa_check.py SEEDS START"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import arena
n, start = int(sys.argv[1]), int(sys.argv[2])
seeds = range(start, start + n)
res = arena.run_many([("ffa", s, ["strong"] * 4, None) for s in seeds])
wins = [0.0] * 4
for r in res:
    w = [p for p in range(4) if r["ranks"][p] == 1]
    for p in w:
        wins[p] += 1 / len(w)
turns = sorted(r["turns"] for r in res)
ends = {}
for r in res:
    ends[r["end"]] = ends.get(r["end"], 0) + 1
print("4 x strong: wins by seat", [round(x, 1) for x in wins], "median turns", turns[len(turns) // 2], ends, flush=True)
bots = ["strong", "sniper", "turtle", "rush"]
jobs = []
for s in seeds:
    for rot in range(4):
        jobs.append(("ffa", s, [bots[(i - rot) % 4] for i in range(4)], None))
res = arena.run_many(jobs)
score = {b: [0.0, 0] for b in bots}
for (mode, s, specs, _), r in zip(jobs, res):
    for p, b in enumerate(specs):
        score[b][0] += r["ranks"][p]
        score[b][1] += 1
turns = sorted(r["turns"] for r in res)
print("mixed, mean rank:", {b: round(v[0] / v[1], 2) for b, v in score.items()}, "median turns", turns[len(turns) // 2])
