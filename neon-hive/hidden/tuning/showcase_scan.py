"""HIDDEN. Find dramatic seeds for showcase replays (in process, same results as subprocess).
  python3 hidden/tuning/showcase_scan.py duel A B SEED_FROM SEED_TO
  python3 hidden/tuning/showcase_scan.py ffa A,B,C,D SEED_FROM SEED_TO
Prints per seed: winner, turns, end, lead changes after turn 10 and the loser's best share late on."""
import json, os, sys, tempfile, gzip
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import arena, spread
from neonhive.config import mode_config
from neonhive.match import play_game
from neonhive.bots import InProcessBot


def drama(path, n):
    lead, changes, best_late = None, 0, [0.0] * n
    turns = [json.loads(l) for l in gzip.open(path, "rt") if '"type":"turn"' in l]
    T = len(turns)
    for f in turns:
        sc = [c + t for c, t in f["stats"]]
        tot = sum(sc) or 1
        top = max(range(n), key=lambda i: sc[i])
        if f["turn"] > 10 and lead is not None and top != lead:
            changes += 1
        lead = top
        if f["turn"] > T * 0.6:
            for i in range(n):
                best_late[i] = max(best_late[i], sc[i] / tot)
    return changes, [round(x, 2) for x in best_late]


def job(a):
    mode, names, seed = a
    cfg = mode_config(mode)
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "r.jsonl.gz")
        res = play_game(cfg, seed, [InProcessBot(spread.make(x), x) for x in names], names, p)
        ch, late = drama(p, len(names))
    return seed, res["winner"], res["turns"], res["end"], ch, late


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "duel":
        names, lo, hi = [sys.argv[2], sys.argv[3]], int(sys.argv[4]), int(sys.argv[5])
    else:
        names, lo, hi = sys.argv[2].split(","), int(sys.argv[3]), int(sys.argv[4])
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(job, [(mode, names, s) for s in range(lo, hi + 1)]):
            print(json.dumps(r), flush=True)
