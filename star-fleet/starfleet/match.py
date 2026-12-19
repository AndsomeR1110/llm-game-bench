"""Run one Star Fleet match and (optionally) write a replay.

CLI examples:
  python3 -m starfleet.match --mode duel --seed 7 \
      --bot public/sample_bot/sample_bot.py --bot "python3 my_bot.py" \
      --replay replays/duel_7.jsonl.gz
  python3 -m starfleet.match --mode ffa --seed 3 --bot A.py --bot B.py --bot C.py --bot D.py
A --bot value ending in .py is run as "python3 <file>".
"""

import argparse
import gzip
import json
import os
import sys
import time

from .config import ENGINE_VERSION, mode_config
from .mapgen import generate_map
from .game import Game
from .bots import ProcessBot

REPLAY_FORMAT = "starfleet-replay/2"


class ReplayWriter:
    def __init__(self, path):
        opener = gzip.open if path.endswith(".gz") else open
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self.f = opener(path, "wt", encoding="utf-8")

    def write(self, obj):
        self.f.write(json.dumps(obj, separators=(",", ":"), ensure_ascii=False) + "\n")

    def close(self):
        self.f.close()


def bot_command(spec):
    return f"{sys.executable} {spec}" if spec.endswith(".py") and " " not in spec.strip() else spec


def replay_header(cfg, seed, names, game):
    return {"type": "header", "format": REPLAY_FORMAT, "engine_version": ENGINE_VERSION,
            "mode": cfg["mode"], "seed": seed, "players": names, "rules": game.rules(),
            "planets": game.static, "lanes": game.lanes, "homes": game.homes,
            "initial": [[i, game.owner[i], game.ships[i]] for i in range(game.np)]}


def changes_since(game, prev_owner, prev_ships):
    ch = []
    for i in range(game.np):
        if game.owner[i] != prev_owner[i] or game.ships[i] != prev_ships[i]:
            ch.append([i, game.owner[i], game.ships[i]])
    return ch


def play_game(cfg, seed, bots, names=None, replay_path=None, verbose=False):
    """Play one game. `bots` are adapters (ProcessBot / InProcessBot) in seat order."""
    cfg = dict(cfg)
    gmap = generate_map(cfg, seed)
    game = Game(gmap, cfg)
    n = cfg["players"]
    assert len(bots) == n, f"mode {cfg['mode']} needs {n} bots, got {len(bots)}"
    names = names or [getattr(b, "name", f"bot{p}") for p, b in enumerate(bots)]
    rw = ReplayWriter(replay_path) if replay_path else None
    t_start = time.time()
    try:
        if rw:
            rw.write(replay_header(cfg, seed, names, game))
        start_status = [b.start(game.init_message(p)) for p, b in enumerate(bots)]
        status_counts = [{"ok": 0, "timeout": 0, "malformed": 0, "crashed": 0} for _ in range(n)]
        while not game.is_over():
            orders = [None] * n
            statuses = ["eliminated"] * n
            ms = [0.0] * n
            active = [p for p in range(n) if game.alive[p]]
            for p in active:
                obs = game.observation(p)
                obs["time_bank_ms"] = getattr(bots[p], "bank_ms", 0)
                bots[p].begin(obs)
            for p in active:
                st, o, t = bots[p].finish()
                statuses[p], orders[p], ms[p] = st, o, round(t, 1)
                status_counts[p][st] += 1
            prev_owner, prev_ships = list(game.owner), list(game.ships)
            fleets_before = {fid: f["ships"] for fid, f in game.fleets.items()}
            frame = game.step(orders)
            if rw:
                frame["type"] = "turn"
                frame["changes"] = changes_since(game, prev_owner, prev_ships)
                frame["fleet_losses"] = [[fid, game.fleets[fid]["ships"]] for fid in sorted(game.fleets)
                                         if fid in fleets_before and game.fleets[fid]["ships"] != fleets_before[fid]]
                frame["status"] = statuses
                frame["ms"] = ms
                frame["bank_ms"] = [getattr(b, "bank_ms", 0) for b in bots]
                rw.write(frame)
            if verbose and (game.turn % 25 == 0 or game.is_over()):
                st = " | ".join(f"{names[p]} planets={a} ships={b} prod={c:g}"
                                for p, (a, b, c) in enumerate(frame["stats"]))
                print(f"turn {game.turn:3d}: {st}", file=sys.stderr)
        res = game.result()
        res.update({"type": "result", "mode": cfg["mode"], "seed": seed, "players": names,
                    "start_status": start_status, "status_counts": status_counts,
                    "wall_seconds": round(time.time() - t_start, 2)})
        if rw:
            rw.write(res)
        for p, b in enumerate(bots):
            b.end({"type": "end", "result": {k: res[k] for k in ("ranks", "winner", "draw", "end", "scores")},
                   "you": p})
        res["score_history"] = game.score_history
        return res
    finally:
        for b in bots:
            try:
                b.close()
            except Exception:
                pass
        if rw:
            rw.close()


def make_process_bots(cfg, cmds, names=None, log_dir=None, cwd=None):
    bots = []
    for p, cmd in enumerate(cmds):
        name = names[p] if names else f"p{p}"
        log = os.path.join(log_dir, f"{p}_{name}.stderr.log") if log_dir else None
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)
        bots.append(ProcessBot(bot_command(cmd), name=name, cwd=cwd, stderr_path=log,
                               time_limit_ms=cfg["time_limit_ms"],
                               init_time_limit_ms=cfg["init_time_limit_ms"],
                               time_bank_ms=cfg.get("time_bank_ms", 0),
                               max_line_bytes=cfg["max_line_bytes"]))
    return bots


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run one Star Fleet match.")
    ap.add_argument("--mode", default="duel", choices=["duel", "ffa"])
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--bot", action="append", required=True,
                    help="bot command, repeat once per seat (2 for duel, 4 for ffa)")
    ap.add_argument("--name", action="append", help="display name per seat")
    ap.add_argument("--replay", help="replay output path (.jsonl or .jsonl.gz)")
    ap.add_argument("--logs", help="folder for each bot's stderr")
    ap.add_argument("--time-limit-ms", type=int)
    ap.add_argument("--time-bank-ms", type=int)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    over = {}
    if a.time_limit_ms:
        over["time_limit_ms"] = a.time_limit_ms
    if a.time_bank_ms is not None:
        over["time_bank_ms"] = a.time_bank_ms
    cfg = mode_config(a.mode, **over)
    names = a.name or [os.path.splitext(os.path.basename(c.split()[-1]))[0] for c in a.bot]
    bots = make_process_bots(cfg, a.bot, names, a.logs)
    res = play_game(cfg, a.seed, bots, names, a.replay, verbose=not a.quiet)
    res.pop("score_history", None)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
