"""HIDDEN. Play duels with knockout switched off and record, after every turn,
each side's cells and troops and the number of cells still on the board.
Reference bots ignore the knockout rule, so any knockout rule can then be
evaluated offline by cutting each trace at the first turn the rule fires.

  python3 hidden/tuning/ko_trace.py OUT.jsonl SEEDS JOBS pairA:pairB ...
"""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import arena, spread
from neonhive.config import mode_config
from neonhive.hexmap import generate_map
from neonhive.game import Game
from neonhive.bots import InProcessBot


def job(t):
    a, b, seed, seat = t
    names = [a, b] if seat == 0 else [b, a]
    cfg = mode_config("duel", ko_ratio=None, ko_from_turn=None)
    hmap = generate_map(cfg, seed)
    g = Game(hmap, cfg)
    bots = [InProcessBot(spread.make(n), n) for n in names]
    for p, bt in enumerate(bots):
        bt.start(g.init_message(p))
    trace = []
    while not g.is_over():
        orders = []
        for p in range(2):
            orders.append(bots[p].query(g.observation(p))[1] if g.alive[p] else None)
        fr = g.step(orders)
        live = sum(1 for i in range(len(hmap)) if g.passable[i] and not g.void[i])
        (c0, t0), (c1, t1) = fr["stats"]
        trace.append([c0, t0, c1, t1, live])
    r = g.result()
    return {"a": a, "b": b, "seed": seed, "seat": seat, "names": names,
            "winner": r["winner"], "end": r["end"], "turns": r["turns"], "trace": trace}


def main():
    out, nseeds, jobs = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    pairs = [p.split(":") for p in sys.argv[4:]]
    tasks = [(a, b, s, seat) for a, b in pairs for s in range(1, nseeds + 1) for seat in (0, 1)]
    with open(out, "w") as f, ProcessPoolExecutor(jobs) as ex:
        for i, r in enumerate(ex.map(job, tasks, chunksize=2)):
            f.write(json.dumps(r) + "\n")
            if i % 100 == 0:
                print(i, len(tasks), flush=True)


if __name__ == "__main__":
    main()
