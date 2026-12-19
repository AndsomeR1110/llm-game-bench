"""HIDDEN. Fast in-process arena for balance tests: no subprocesses, no time limit.

A bot spec is a name from BOTS below, or a dict {"base": name, "over": {...params}}.
Rule overrides are passed as cfg overrides (any key of starfleet/config.py).

  python3 hidden/tuning/arena.py duel weak medium 50      # quick head-to-head, both seats
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "hidden", "refbots"))

from starfleet.config import mode_config  # noqa: E402
from starfleet.mapgen import generate_map  # noqa: E402
from starfleet.game import Game  # noqa: E402
import fleet_core  # noqa: E402
import weak_core  # noqa: E402
import levels  # noqa: E402


def resolve(spec):
    """'tuned:TAG/STYLE' -> the tuned spec saved by style_tune.py; a JSON string -> its object."""
    if isinstance(spec, str) and spec.startswith("{"):
        return json.loads(spec)
    if isinstance(spec, str) and spec.startswith("tuned:"):
        tag, style = spec[6:].split("/")
        with open(os.path.join(HERE, "tuned", tag, style + ".json")) as f:
            return {"base": style, "over": json.load(f)["over"]}
    return spec


_FILE_BOTS = {}


def make_policy(spec, init):
    """spec: a level name (levels.TIERS), a parameter-set name (levels.PARAMS), 'tuned:TAG/STYLE',
    or {"base": name, "over": {...}}; base "top" = top_core over the ace parameters."""
    spec = resolve(spec)
    if isinstance(spec, str) and spec.startswith("file:"):
        # a bot file with a class Bot(init) whose act(msg) returns orders (e.g. the public sparring bot)
        import importlib.util
        path = os.path.abspath(spec[5:])
        mod = _FILE_BOTS.get(path)
        if mod is None:
            sp = importlib.util.spec_from_file_location("filebot_%d" % len(_FILE_BOTS), path)
            mod = importlib.util.module_from_spec(sp)
            sp.loader.exec_module(mod)
            _FILE_BOTS[path] = mod
        return mod.Bot(init)
    if isinstance(spec, str):
        if spec in levels.TIERS:
            return levels.make_level(spec, init)
        spec = {"base": spec, "over": {}}
    base = spec["base"]
    over = spec.get("over", {})
    if base == "weak":
        return weak_core.Policy(init, over)
    if base == "trial":
        import trial_core
        return trial_core.Policy(init, over)
    if base == "max":
        import max_core
        params = dict(levels.PARAMS["ace"])
        params.update(over)
        return max_core.Policy(init, params)
    if base == "top":
        import top_core
        params = dict(levels.PARAMS["ace"])
        params.update(over)
        return top_core.Policy(init, params)
    params = dict(levels.PARAMS[base])
    params.update(over)
    return fleet_core.Policy(init, params)


def lead_changes(hist, margin=1.10, skip=10):
    """Count changes of the clear leader (score at least `margin` x the other's), duel only."""
    leader = None
    n = 0
    for turn, sc in enumerate(hist, 1):
        if turn <= skip or len(sc) != 2:
            continue
        a, b = sc
        cur = 0 if a >= margin * b and a > 0 else (1 if b >= margin * a and b > 0 else None)
        if cur is None:
            continue
        if leader is not None and cur != leader:
            n += 1
        leader = cur
    return n


def play(mode, seed, specs, rules=None):
    cfg = mode_config(mode, **(rules or {}))
    g = Game(generate_map(cfg, seed), cfg)
    pols = [make_policy(s, g.init_message(p)) for p, s in enumerate(specs)]
    clashes = 0
    decayed = 0
    quiet = 0
    run = 0
    while not g.is_over():
        orders = [pols[p].act(g.observation(p)) if g.alive[p] else None for p in range(g.n)]
        prev = list(g.owner)
        fr = g.step(orders)
        c0 = clashes
        clashes += len(fr["battles"])
        for rec in fr["landings"]:
            pid = rec[0]
            sides = {o for o, _n in rec[1:-2] if o >= 0}
            if prev[pid] >= 0:
                sides.add(prev[pid])
            if len(sides) >= 2:
                clashes += 1
        decayed += sum(x[1] for x in fr.get("decay", []))
        if g.turn > 30:
            if clashes == c0:
                run += 1
                quiet = max(quiet, run)
            else:
                run = 0
    r = g.result()
    r["clashes"] = clashes
    r["decayed"] = decayed
    r["quiet"] = quiet
    # first turn (from 10) at which one side's score reached R x the other's: what a lower
    # knockout ratio would have done (the game is identical up to that turn)
    for R in (3, 5, 10):
        r[f"ko{R}"] = next((i + 1 for i, sc in enumerate(g.score_history) if i + 1 >= 10 and len(sc) == 2 and
                            max(sc) >= R * max(min(sc), 1e-9)), None)
    hist = g.score_history
    # who led at 30% of the game; did the leader at that point win?
    q = hist[max(0, int(len(hist) * 0.3) - 1)]
    r["lead30"] = max(range(len(q)), key=lambda p: q[p]) if len(set(q)) > 1 else None
    r["lead_changes"] = lead_changes(hist)
    # leader at turn T (a shorter turn limit would have ended the game there)
    r["lead_at"] = {}
    for T in (150, 200):
        if len(hist) >= T and len(set(hist[T - 1])) > 1:
            r["lead_at"][T] = max(range(len(hist[T - 1])), key=lambda p: hist[T - 1][p])
    r["seed"] = seed
    return r


def _job(a):
    mode, seed, specs, rules = a
    try:
        return play(mode, seed, specs, rules)
    except Exception:
        import traceback
        return {"error": traceback.format_exc(), "seed": seed}


def run_many(jobs, procs=4):
    with ProcessPoolExecutor(max_workers=procs) as ex:
        return list(ex.map(_job, jobs, chunksize=2))


def duel(a, b, seeds, rules=None, procs=4):
    """a vs b on each seed, both seats. Returns dict with score for a, details."""
    jobs = []
    for s in seeds:
        jobs.append(("duel", s, [a, b], rules))
        jobs.append(("duel", s, [b, a], rules))
    res = run_many(jobs, procs)
    errs = [r for r in res if "error" in r]
    if errs:
        raise RuntimeError(errs[0]["error"])
    score = 0.0
    seat_a = [0.0, 0.0]
    by_seed = {}
    for i, r in enumerate(res):
        a_seat = 0 if i % 2 == 0 else 1
        v = 0.5 if r["draw"] else (1.0 if r["winner"] == a_seat else 0.0)
        score += v
        seat_a[a_seat] += v
        by_seed.setdefault(r["seed"], []).append(v)
    n = len(res)
    turns = sorted(r["turns"] for r in res)
    ends = {}
    for r in res:
        ends[r["end"]] = ends.get(r["end"], 0) + 1
    # seat-0 win rate over all games (seat advantage, independent of who is stronger)
    seat0 = sum((0.5 if r["draw"] else (1.0 if r["winner"] == 0 else 0.0)) for r in res) / n
    flips = sum(1 for v in by_seed.values() if len(v) == 2 and v[0] != v[1])
    comeback = [r for r in res if r["lead30"] is not None and not r["draw"]]
    cb = sum(1 for r in comeback if r["winner"] != r["lead30"]) / max(1, len(comeback))
    return {"score": round(score / n, 4), "games": n, "seat0": round(seat0, 3),
            "a_as_seat0": round(seat_a[0] / (n / 2), 3), "a_as_seat1": round(seat_a[1] / (n / 2), 3),
            "seat_flips": flips, "median_turns": turns[n // 2], "p90_turns": turns[int(n * 0.9)],
            "ends": ends, "comeback": round(cb, 3),
            "lead_changes": round(sum(r["lead_changes"] for r in res) / n, 2),
            "zero_clash": round(sum(1 for r in res if r.get("clashes", 1) == 0) / n, 3),
            "draws": sum(1 for r in res if r["draw"]),
            "median_clashes": sorted(r.get("clashes", 0) for r in res)[n // 2],
            "quiet50": round(sum(1 for r in res if r.get("quiet", 0) >= 50) / n, 3),
            "median_quiet": sorted(r.get("quiet", 0) for r in res)[n // 2],
            "end_by_ko": {R: round(sum(1 for r in res if (r.get(f"ko{R}") or 10**9) <= r["turns"] or
                                     r["end"] in ("knockout", "elimination")) / n, 3) for R in (3, 5, 10)},
            "same_winner_if_limit": {T: round(sum(1 for r in res if r["end"] == "turn_limit" and not r["draw"]
                                                  and r["lead_at"].get(T) == r["winner"]) /
                                              max(1, sum(1 for r in res if r["end"] == "turn_limit" and not r["draw"])), 3)
                                     for T in (150, 200)},
            "decayed_mean": round(sum(r.get("decayed", 0) for r in res) / n, 1)}


if __name__ == "__main__":
    mode, a, b, n = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
    rules = json.loads(sys.argv[5]) if len(sys.argv) > 5 else None
    print(json.dumps(duel(a, b, range(1, n + 1), rules), ensure_ascii=False))
