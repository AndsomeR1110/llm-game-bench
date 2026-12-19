"""4-player free-for-all league with TrueSkill-style ratings (showcase mode).

  python3 -m starfleet.league --bot sample=public/sample_bot/sample_bot.py \
      --bot a="python3 a.py" --bot b="node b.js" --bot c="./c" \
      --games 40 --seed-start 1 --jobs 1 --out league.json --replays replays/ffa

Each game draws 4 entrants (or takes all 4 if exactly 4 are given) and shuffles the seats,
deterministically from --rng. With fewer than 4 entrants, pad with --filler (for example
a reference bot) so that a game always has 4 seats.

Rating: no third-party package is used. Ratings follow TrueSkill's update for each pair of
neighbours in the finishing order (1st vs 2nd, 2nd vs 3rd, 3rd vs 4th), all computed from
the pre-game ratings and then added up. This matches TrueSkill's chain of rank-difference
factors to a good approximation. The table is sorted by the conservative rating mu - 3*sigma.
"""

import argparse
import json
import math
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor

from .config import mode_config
from .match import bot_command, make_process_bots, play_game

MU0 = 25.0
SIGMA0 = MU0 / 3
BETA = SIGMA0 / 2
TAU = SIGMA0 / 100
DRAW_EPS = 0.1  # small draw margin in performance units


def _pdf(x):
    return math.exp(-x * x / 2) / math.sqrt(2 * math.pi)


def _cdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _v_win(t, e):
    d = _cdf(t - e)
    return _pdf(t - e) / d if d > 1e-12 else -(t - e)


def _w_win(t, e):
    v = _v_win(t, e)
    return v * (v + t - e)


def _v_draw(t, e):
    a, b = -e - t, e - t
    den = _cdf(b) - _cdf(a)
    if den < 1e-12:
        return -t
    return (_pdf(a) - _pdf(b)) / den


def _w_draw(t, e):
    a, b = -e - t, e - t
    den = _cdf(b) - _cdf(a)
    if den < 1e-12:
        return 1.0
    v = _v_draw(t, e)
    return v * v + (b * _pdf(b) - a * _pdf(a)) / den


def rate(ratings, ranks):
    """ratings: list of (mu, sigma) per seat; ranks: 1 = best, ties share a rank.
    Returns new ratings."""
    n = len(ratings)
    pre = [(mu, math.sqrt(s * s + TAU * TAU)) for mu, s in ratings]
    dmu = [0.0] * n
    dsig2 = [0.0] * n
    order = sorted(range(n), key=lambda p: ranks[p])
    for a, b in zip(order, order[1:]):
        (mu_a, s_a), (mu_b, s_b) = pre[a], pre[b]
        c = math.sqrt(2 * BETA * BETA + s_a * s_a + s_b * s_b)
        t = (mu_a - mu_b) / c
        e = DRAW_EPS / c
        if ranks[a] == ranks[b]:
            v, w = _v_draw(t, e), _w_draw(t, e)
        else:
            v, w = _v_win(t, e), _w_win(t, e)
        dmu[a] += s_a * s_a / c * v
        dmu[b] -= s_b * s_b / c * v
        dsig2[a] += s_a ** 4 / (c * c) * w
        dsig2[b] += s_b ** 4 / (c * c) * w
    out = []
    for p in range(n):
        mu, s = pre[p]
        out.append((mu + dmu[p], math.sqrt(max(s * s - dsig2[p], 1e-6))))
    return out


def _game(args):
    gid, seed, seats, cmds, replay_dir, log_dir = args
    cfg = mode_config("ffa")
    replay = os.path.join(replay_dir, f"ffa_g{gid}_seed{seed}.jsonl.gz") if replay_dir else None
    logs = os.path.join(log_dir, f"g{gid}") if log_dir else None
    res = play_game(cfg, seed, make_process_bots(cfg, cmds, seats, logs), seats, replay)
    return {"game": gid, "seed": seed, "seats": seats, "ranks": res["ranks"], "scores": res["scores"],
            "turns": res["turns"], "eliminated_at": res["eliminated_at"], "status_counts": res["status_counts"]}


def main(argv=None):
    ap = argparse.ArgumentParser(description="4-player free-for-all league.")
    ap.add_argument("--bot", action="append", required=True, help="name=command, repeatable")
    ap.add_argument("--filler", help="command used to fill empty seats when fewer than 4 bots")
    ap.add_argument("--games", type=int, default=20)
    ap.add_argument("--seed-start", type=int, default=1)
    ap.add_argument("--rng", type=int, default=0)
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--out")
    ap.add_argument("--replays")
    ap.add_argument("--logs")
    a = ap.parse_args(argv)
    entrants = {}
    for spec in a.bot:
        name, cmd = spec.split("=", 1)
        entrants[name] = bot_command(cmd)
    if len(entrants) < 4:
        if not a.filler:
            ap.error("fewer than 4 bots: give --filler")
        k = 1
        while len(entrants) < 4:
            entrants[f"filler{k}"] = bot_command(a.filler)
            k += 1
    rng = random.Random(a.rng)
    names = sorted(entrants)
    tasks = []
    for g in range(a.games):
        seats = rng.sample(names, 4)
        tasks.append((g, a.seed_start + g, seats, [entrants[s] for s in seats], a.replays, a.logs))
    results = []
    with ProcessPoolExecutor(max_workers=max(1, a.jobs)) as ex:
        for r in ex.map(_game, tasks):
            results.append(r)
            print(f"game {r['game']} seed {r['seed']}: " +
                  ", ".join(f"{s}#{k}" for s, k in sorted(zip(r['seats'], r['ranks']), key=lambda x: x[1])),
                  file=sys.stderr)
    ratings = {n: (MU0, SIGMA0) for n in names}
    for r in sorted(results, key=lambda x: x["game"]):
        new = rate([ratings[s] for s in r["seats"]], r["ranks"])
        for s, rt in zip(r["seats"], new):
            ratings[s] = rt
    table = []
    for n in names:
        played = [r for r in results if n in r["seats"]]
        avg_rank = sum(r["ranks"][r["seats"].index(n)] for r in played) / max(1, len(played))
        wins = sum(1 for r in played if r["ranks"][r["seats"].index(n)] == 1)
        mu, s = ratings[n]
        table.append({"bot": n, "rating": round(mu - 3 * s, 2), "mu": round(mu, 2), "sigma": round(s, 2),
                      "games": len(played), "firsts": wins, "avg_rank": round(avg_rank, 2)})
    table.sort(key=lambda x: -x["rating"])
    print(json.dumps(table, ensure_ascii=False, indent=2))
    if a.out:
        with open(a.out, "w") as f:
            json.dump({"table": table, "games": results}, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
