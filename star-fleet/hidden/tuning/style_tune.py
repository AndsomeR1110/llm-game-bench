"""HIDDEN. Random search for the best version of one style (or level), within its style.

  python3 hidden/tuning/style_tune.py STYLE CANDIDATES '{"rules"...}' OPP1 OPP2 ...
The fitness is the mean win rate against the opponents (both seats, seeds 1001..1012
in the first round; the best 4 are re-checked on seeds 2001..2030).
Writes the winner to hidden/tuning/tuned/<rules-tag>/<style>.json.
"""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "refbots"))
import arena  # noqa: E402

SPACE = {
    "rush": {"margin": [0, 2, 5, 10], "rush_neutral_k": [0, 1, 2, 3, 4, 6], "feed_min": [5, 10, 20, 40]},
    "expand": {"margin": [1, 2, 4, 8], "margin_frac": [0.0, 0.2, 0.5], "reserve": [0.0, 0.15, 0.3, 0.6],
               "reserve_hops": [1, 2], "value_turns": [30, 60, 100], "dist_cost": [0.3, 1.0, 2.0, 4.0],
               "gather": [1, 2, 3, 5], "feed": [0.5, 1.0], "feed_min": [5, 10, 20], "front_hold": [0.0, 0.3, 0.6],
               "verify": [True, False]},
    "turtle": {"reserve": [0.4, 0.8, 1.2, 1.6], "reserve_hops": [1, 2], "enemy_ratio": [0.2, 0.35, 0.5, 0.7],
               "dist_cost": [1.0, 3.0, 6.0], "margin_frac": [0.0, 0.3, 0.6], "front_hold": [0.3, 0.5, 0.8],
               "gather": [1, 2, 3], "verify": [True, False]},
    "sniper": {"neutral_early": [0, 15, 30, 60, 100], "enemy_max_frac": [0.1, 0.2, 0.35, 0.5],
               "snipe_window": [1, 3, 5, 8], "reserve": [0.1, 0.3, 0.6], "enemy_w": [1.5, 2.5, 4.0],
               "margin": [1, 3, 6], "safe_margin": [None, -2, 0, 2], "gather": [1, 2, 3]},
    "full": {"margin": [0, 1, 2, 4], "margin_frac": [0.0, 0.1, 0.3], "reserve": [0.0, 0.1, 0.25, 0.5, 0.8],
             "reserve_hops": [1, 2], "value_turns": [30, 60, 100], "dist_cost": [0.3, 1.0, 2.0],
             "enemy_w": [1.0, 1.6, 2.5, 4.0], "gather": [1, 2, 3, 5], "feed": [0.5, 0.8, 1.0],
             "feed_min": [5, 10, 20, 40], "front_hold": [0.0, 0.3, 0.6], "verify": [True, False],
             "home_bias": [0.0, 0.5, 1.5], "snipe": [True, False], "snipe_window": [1, 3, 5],
             "safe_margin": [None, None, -2, 0, 2], "enemy_max_frac": [0.0, 0.0, 0.35, 0.6],
             "horizon": [30, 40, 60]},
}


def fitness(spec, opps, seeds, rules):
    tot = 0.0
    per = {}
    for o in opps:
        r = arena.duel(spec, o, seeds, rules)
        per[o if isinstance(o, str) else json.dumps(o)] = r["score"]
        tot += r["score"]
    return tot / len(opps), per


def tune(style, n, rules, opps, tag, base_over=None, rng_seed=1):
    rng = random.Random(rng_seed)
    space = SPACE[style]
    cands = [dict(base_over or {})]
    while len(cands) < n:
        c = dict(base_over or {})
        for k, vals in space.items():
            if rng.random() < 0.6:
                c[k] = rng.choice(vals)
        cands.append(c)
    s1 = list(range(1001, 1013))
    scored = []
    for i, c in enumerate(cands):
        f, per = fitness({"base": style, "over": c}, opps, s1, rules)
        scored.append((f, i, c))
        print(f"[{i + 1}/{n}] {f:.3f} {per} {c}", flush=True)
    scored.sort(key=lambda z: -z[0])
    s2 = list(range(2001, 2031))
    final = []
    for f, i, c in scored[:4]:
        f2, per = fitness({"base": style, "over": c}, opps, s2, rules)
        final.append((f2, c, per))
        print(f"recheck {f2:.3f} {per} {c}", flush=True)
    final.sort(key=lambda z: -z[0])
    best = final[0]
    out = os.path.join(HERE, "tuned", tag)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, f"{style}.json"), "w") as fh:
        json.dump({"over": best[1], "fitness": best[0], "per": best[2], "rules": rules,
                   "opps": opps}, fh, ensure_ascii=False, indent=1)
    return best


if __name__ == "__main__":
    style, n, rules = sys.argv[1], int(sys.argv[2]), json.loads(sys.argv[3])
    tag = sys.argv[4]
    opps = [json.loads(o) if o.startswith("{") else o for o in sys.argv[5:]]
    base_over = json.loads(os.environ["BASE_OVER"]) if os.environ.get("BASE_OVER") else None
    print(tune(style, n, rules, opps, tag, base_over))
