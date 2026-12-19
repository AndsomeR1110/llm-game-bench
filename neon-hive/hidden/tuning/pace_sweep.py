"""HIDDEN. Compare map / collapse settings on adjacent reference levels (in process).
  python3 hidden/tuning/pace_sweep.py OUT.jsonl N SEED_START JOBS CONFIGS_JSON [PAIRS]
CONFIGS_JSON: {"name": {config overrides}}; PAIRS like "medium:weak,upper:medium,strong:upper".
Per game it records the winner, length, ending, lead changes after turn 10 (by cells+troops)
and the tail: turns from the last moment the eventual winner held under 75% of the total score
to the end (how long the cleanup after the decision takes)."""
import json, os, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import arena, spread
from neonhive.config import mode_config
from neonhive.match import play_game
from neonhive.bots import InProcessBot


def trace_stats(path, n, winner):
    lead, changes, last_open, T = None, 0, 0, 0
    for line in open(path):
        if '"type":"turn"' not in line:
            continue
        f = json.loads(line)
        sc = [c + t for c, t in f["stats"]]
        tot = sum(sc) or 1
        top = max(range(n), key=lambda i: sc[i])
        if f["turn"] > 10 and lead is not None and top != lead:
            changes += 1
        lead = top
        T = f["turn"]
        if winner is not None and sc[winner] / tot < 0.75:
            last_open = f["turn"]
    return changes, T - last_open


def job(a):
    name, over, mode, names, seed = a
    cfg = mode_config(mode, **over)
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "r.jsonl")
        res = play_game(cfg, seed, [InProcessBot(spread.make(x), x) for x in names], names, p)
        ch, tail = trace_stats(p, len(names), res["winner"])
    return {"cfg": name, "mode": mode, "players": names, "seed": seed, "winner": res["winner"],
            "draw": res["draw"], "turns": res["turns"], "end": res["end"], "lead_changes": ch, "tail": tail}


if __name__ == "__main__":
    out, n, start, jobs = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    cfgs = json.loads(sys.argv[5])
    pairs = [p.split(":") for p in (sys.argv[6] if len(sys.argv) > 6 else "medium:weak,upper:medium,strong:upper").split(",")]
    tasks = []
    for name, over in cfgs.items():
        mode = over.pop("mode", "duel")
        for pr in pairs:
            for k in range(n):
                if mode == "duel":
                    tasks += [(name, over, mode, pr, start + k), (name, over, mode, pr[::-1], start + k)]
                else:
                    tasks.append((name, over, mode, pr, start + k))
    with ProcessPoolExecutor(jobs) as ex, open(out, "w") as f:
        for r in ex.map(job, tasks, chunksize=2):
            f.write(json.dumps(r) + "\n")
            f.flush()
