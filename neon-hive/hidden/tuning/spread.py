"""HIDDEN. Official-score spread of many test bots, in process (no time limit; the reference
bots answer in a few ms, so results match the subprocess runs).

  python3 hidden/tuning/spread.py JOBS [SEEDS_JSON]
Each candidate plays the five official levels on every seed, both seats.
Official score = mean of the five win rates.
"""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import arena
from hive_core import MEDIUM_PARAMS, load_params

ROOT = arena.ROOT
LEVELS = ["weak", "medium", "upper", "strong", "top"]   # official set since round 5
# (drift is still a factory level; the round-5 table with all six levels is
#  reports/raw_v3/spread_official_6levels.jsonl)


def variants():
    strong = load_params(arena.STRONG_PATH)
    blend = {k: (MEDIUM_PARAMS[k] + strong[k]) / 2 for k in MEDIUM_PARAMS}
    v = {
        "medium_no_reserve": dict(MEDIUM_PARAMS, def_frac=0.0),
        "medium_cautious": dict(MEDIUM_PARAMS, margin_frac=0.6, margin_abs=8.0),
        "medium_slow_flow": dict(MEDIUM_PARAMS, flow_frac=0.4),
        "blend_medium_strong": blend,
        "strong_phase1": load_params(os.path.join(HERE, "strong_params_phase1.json")),
        "strong_es_rejected": load_params(os.path.join(HERE, "strong_params_v2_rejected.json")),
        "strong_no_push": dict(strong, push_frac=0.0),
        "strong_v1": load_params(os.path.join(ROOT, "hidden", "refbots", "strong_params_v1.json")),
        "strong_v1_no_reserve": load_params(os.path.join(HERE, "strong_params_v2_start.json")),
    }
    return v


def make(name):
    if name in LEVELS or name in ("drift",):
        return arena.factory(name)
    return arena.factory("params", variants()[name])


def job(a):
    cand, lvl, seed, seat = a
    fc, fl = make(cand), make(lvl)
    if seat == 0:
        s, _ = arena.duel(seed, fc, fl)
    else:
        s2, _ = arena.duel(seed, fl, fc)
        s = 1 - s2
    return cand, lvl, s


def main():
    jobs = int(sys.argv[1])
    path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "hidden", "official_seeds_duel.json")
    seeds = json.load(open(path))["seeds"]
    cands = LEVELS + list(variants())
    tasks = [(c, l, s, seat) for c in cands for l in LEVELS for s in seeds for seat in (0, 1)]
    tot = {}
    reuse = os.environ.get("REUSE")      # earlier output: keep its results for games without `ONLY`
    only = os.environ.get("ONLY")
    if reuse and only:
        for line in open(reuse):
            r = json.loads(line)
            if r["bot"] == only:
                continue
            for l, v in r["per_level"].items():
                if l != only:
                    tot.setdefault(r["bot"], {})[l] = [v * 2 * len(seeds), 2 * len(seeds)]
        tasks = [t for t in tasks if only in (t[0], t[1])]
    with ProcessPoolExecutor(jobs) as ex:
        for c, l, s in ex.map(job, tasks, chunksize=8):
            t = tot.setdefault(c, {}).setdefault(l, [0.0, 0])
            t[0] += s
            t[1] += 1
    rows = []
    for c in cands:
        per = {l: round(tot[c][l][0] / tot[c][l][1], 3) for l in LEVELS}
        rows.append({"bot": c, "official_score": round(sum(per.values()) / len(LEVELS), 4), "per_level": per})
    rows.sort(key=lambda r: r["official_score"])
    for r in rows:
        print(json.dumps(r))


if __name__ == "__main__":
    main()
