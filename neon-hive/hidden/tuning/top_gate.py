"""HIDDEN. Top level vs another level, in process, on held-out seeds.

  python3 hidden/tuning/top_gate.py N JOBS SEED_OFF OPP [SEARCH_JSON]
Reports top's score, median turns and the slowest decision (ms).
"""
import json, os, sys, statistics
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import arena, spread


def job(t):
    seed, seat, opp, search = t
    from neonhive.config import mode_config
    from neonhive.match import play_game
    from neonhive.bots import InProcessBot
    ft = arena.factory("top_search", search) if search else arena.factory("top")
    fo = spread.make(opp)
    holder = {}

    def ftop(init):
        pol = ft(init)
        holder["p"] = pol
        return pol
    bots = [InProcessBot(ftop, "top"), InProcessBot(fo, opp)]
    if seat == 1:
        bots.reverse()
    cfg = mode_config("duel", **json.loads(os.environ.get("NH_OVERRIDES", "{}")))
    res = play_game(cfg, seed, bots)
    me = 0 if seat == 0 else 1
    s = 0.5 if res["draw"] else (1.0 if res["winner"] == me else 0.0)
    return seed, seat, s, res["turns"], res["end"], holder["p"].max_ms


def main():
    n, jobs, off, opp = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    search = json.loads(sys.argv[5]) if len(sys.argv) > 5 else None
    tasks = [(off + s, seat, opp, search) for s in range(1, n + 1) for seat in (0, 1)]
    with ProcessPoolExecutor(jobs) as ex:
        rows = list(ex.map(job, tasks, chunksize=1))
    sc = sum(r[2] for r in rows) / len(rows)
    ends = {}
    for r in rows:
        ends[r[4]] = ends.get(r[4], 0) + 1
    print(json.dumps({"opp": opp, "seeds": f"{off+1}-{off+n}", "score": round(sc, 3), "games": len(rows),
                      "median_turns": statistics.median(r[3] for r in rows), "ends": ends,
                      "max_ms": round(max(r[5] for r in rows), 1),
                      "p99_ms_proxy": round(sorted(r[5] for r in rows)[int(0.99 * len(rows)) - 1], 1)}))


if __name__ == "__main__":
    main()
