"""1v1 evaluation: candidate vs opponent on many maps, both seats per map.

Score = (wins + 0.5 * draws) / games. This is the official scoring rule.

  python3 -m starfleet.evaluate --candidate "python3 my_bot.py" \
      --opponent "python3 public/sample_bot/sample_bot.py" --seeds 1-100 --jobs 2 \
      --out results.json --replays replays/

--opponent can be given several times: the candidate then plays each opponent in turn.
The last lines printed are one summary line per opponent, e.g.
  SUMMARY vs sparring_bot: 31W 2D 7L  score 0.800 (+-0.063)  games 40  timeouts 0  malformed 0  crashed 0  errors 0
where +-0.063 is one standard error of the score (about 0.5 / sqrt(games)).

--seeds accepts "1-50", "3,8,13" or a path to a JSON file containing a list of integers.
Keep --jobs at or below half the CPU cores so bots are not starved of CPU time
(each game runs two bot processes and the 100 ms limit is wall-clock).
"""

import argparse
import json
import math
import os
import statistics
import sys
import traceback
from concurrent.futures import ProcessPoolExecutor

from .config import mode_config
from .match import make_process_bots, play_game


def parse_seeds(spec):
    if os.path.exists(spec):
        with open(spec) as f:
            data = json.load(f)
        return [int(x) for x in (data["seeds"] if isinstance(data, dict) else data)]
    out = []
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-")
            out.extend(range(int(a), int(b) + 1))
        elif part:
            out.append(int(part))
    return out


def _one(args):
    try:
        return _play(args)
    except Exception:
        # one broken game must not abort the whole batch; it is reported, not scored
        return {"seed": args[0], "candidate_seat": args[1], "score": None, "turns": 0,
                "error": traceback.format_exc(limit=5)}


def _play(args):
    seed, cand_seat, cand, opp, names, replay_dir, log_dir, over = args
    cfg = mode_config("duel", **over)
    cmds = [cand, opp] if cand_seat == 0 else [opp, cand]
    nm = [names[0], names[1]] if cand_seat == 0 else [names[1], names[0]]
    replay = os.path.join(replay_dir, f"seed{seed}_seat{cand_seat}.jsonl.gz") if replay_dir else None
    logs = os.path.join(log_dir, f"seed{seed}_seat{cand_seat}") if log_dir else None
    bots = make_process_bots(cfg, cmds, nm, logs)
    res = play_game(cfg, seed, bots, nm, replay)
    if res["draw"]:
        score = 0.5
    else:
        score = 1.0 if res["winner"] == cand_seat else 0.0
    return {"seed": seed, "candidate_seat": cand_seat, "score": score, "turns": res["turns"],
            "end": res["end"], "scores": res["scores"], "winner": res["winner"],
            "candidate_status": res["status_counts"][cand_seat],
            "opponent_status": res["status_counts"][1 - cand_seat],
            "candidate_start": res["start_status"][cand_seat]}


def evaluate(candidate, opponent, seeds, jobs=1, names=("candidate", "opponent"),
             replay_dir=None, log_dir=None, overrides=None, progress=True):
    tasks = [(s, seat, candidate, opponent, list(names), replay_dir, log_dir, overrides or {})
             for s in seeds for seat in (0, 1)]
    games = []
    with ProcessPoolExecutor(max_workers=max(1, jobs)) as ex:
        for k, g in enumerate(ex.map(_one, tasks)):
            games.append(g)
            if progress:
                what = {1.0: 'win', 0.5: 'draw', 0.0: 'loss', None: 'ERROR'}[g['score']]
                print(f"[{k + 1}/{len(tasks)}] seed {g['seed']} seat {g['candidate_seat']}: "
                      f"{what} in {g['turns']} turns {g.get('scores', '')}", file=sys.stderr)
    errors = [g for g in games if g["score"] is None]
    games_ok = [g for g in games if g["score"] is not None]
    by_seed = {}
    for g in games_ok:
        by_seed.setdefault(g["seed"], {})[g["candidate_seat"]] = g["score"]
    # a map "depends on the seat" when the candidate's result changes after swapping seats
    seat_dependent = sorted(s for s, r in by_seed.items() if len(r) == 2 and r[0] != r[1])
    summary = _summary(candidate, opponent, games_ok)
    summary.update({"errors": len(errors), "seat_dependent_maps": len(seat_dependent),
                    "seat_dependent_seeds": seat_dependent})
    return summary, games


def _summary(candidate, opponent, games):
    total = {k: sum(g["candidate_status"][k] for g in games) for k in ("ok", "timeout", "malformed", "crashed")}
    total_opp = {k: sum(g["opponent_status"][k] for g in games) for k in ("ok", "timeout", "malformed", "crashed")}
    summary = {
        "candidate": candidate, "opponent": opponent, "games": len(games),
        "wins": sum(1 for g in games if g["score"] == 1.0),
        "draws": sum(1 for g in games if g["score"] == 0.5),
        "losses": sum(1 for g in games if g["score"] == 0.0),
        "score": round(sum(g["score"] for g in games) / max(1, len(games)), 4),
        "candidate_answers": total, "opponent_answers": total_opp,
        "avg_turns": round(sum(g["turns"] for g in games) / max(1, len(games)), 1),
        "median_turns": statistics.median(g["turns"] for g in games) if games else 0,
        "ends": {e: sum(1 for g in games if g["end"] == e)
                 for e in ("knockout", "elimination", "turn_limit")},
    }
    return summary


def summary_line(name, s):
    """One line per opponent: wins/draws/losses, score with one standard error, problems."""
    n = max(1, s["games"])
    p = s["score"]
    se = math.sqrt(max(p * (1 - p), 0.0625) / n)   # never below 0.25 / sqrt(n), so 0 or 1 still shows noise
    a = s["candidate_answers"]
    return (f"SUMMARY vs {name}: {s['wins']}W {s['draws']}D {s['losses']}L  score {p:.3f} (+-{se:.3f})  "
            f"games {s['games']}  timeouts {a['timeout']}  malformed {a['malformed']}  crashed {a['crashed']}  "
            f"errors {s['errors']}")


def _label(cmd):
    parts = cmd.split()
    base = os.path.basename(parts[-1]) if parts else cmd
    return os.path.splitext(base)[0] or cmd


def main(argv=None):
    ap = argparse.ArgumentParser(description="Evaluate a bot against one or more opponents, 1v1, both seats per map.")
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--opponent", required=True, action="append",
                    help="opponent command; repeat the option to play several opponents")
    ap.add_argument("--seeds", default="1-100")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--names", nargs=2, default=None, help="names for candidate and opponent in replays")
    ap.add_argument("--out", help="write summary + per-game results as JSON (one file; several opponents go under 'by_opponent')")
    ap.add_argument("--replays", help="folder for replay files")
    ap.add_argument("--logs", help="folder for bot stderr logs")
    ap.add_argument("--quiet", action="store_true", help="no per-game progress and no JSON, only the summary lines")
    a = ap.parse_args(argv)
    from .match import bot_command
    seeds = parse_seeds(a.seeds)
    many = len(a.opponent) > 1
    results = []
    used = set()
    for k, opp in enumerate(a.opponent):
        label = _label(opp)
        if label in used:
            label = f"{label}_{k + 1}"
        used.add(label)
        names = a.names or ["candidate", label]
        sub = (lambda d: os.path.join(d, label) if (d and many) else d)
        summary, games = evaluate(bot_command(a.candidate), bot_command(opp), seeds, a.jobs, names,
                                  sub(a.replays), sub(a.logs), progress=not a.quiet)
        if not a.quiet:
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        results.append((label, summary, games))
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w") as f:
            if many:
                json.dump({"by_opponent": {l: {"summary": s_, "games": g} for l, s_, g in results}},
                          f, ensure_ascii=False, indent=2)
            else:
                json.dump({"summary": results[0][1], "games": results[0][2]}, f, ensure_ascii=False, indent=2)
    for label, summary, _ in results:
        print(summary_line(label, summary), flush=True)


if __name__ == "__main__":
    main()
