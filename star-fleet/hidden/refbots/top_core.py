"""HIDDEN. Level 5 (top): the strong policy plus a short lookahead.

Each turn it rebuilds the game from the observation, and for each of a few plans (the
strong parameters and some variants) plays the next `look` turns in a copy of the engine,
itself with that plan and every opponent with the strong parameters. It then plays this
turn's orders of the plan whose copy ends with the best score margin. The amount of work
depends only on the position, not on the clock, so results are reproducible.
"""
import copy
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
from starfleet.game import Game  # noqa: E402
from fleet_core import Core  # noqa: E402

VARIANTS = [
    {},
    {"reserve": 0.0, "front_hold": 0.0},     # all-out
    {"reserve": 0.8, "enemy_w": 0.8},        # hold
    {"enemy_w": 3.0, "home_bias": 1.5},      # go for the enemy
    {"value_turns": 30, "dist_cost": 2.0},   # near targets only
]


class TopCore:
    def __init__(self, init, params):
        self.init = init
        self.params = dict(params)
        self.look = self.params.pop("look", 6)
        self.variants = self.params.pop("variants", VARIANTS)
        self.me = init["player"]
        self.n = init["players"]
        cfg = dict(init["rules"])
        cfg.setdefault("max_turns", 10 ** 9)
        self.cfg = cfg
        self.inits = []
        for p in range(self.n):
            m = dict(init)
            m["player"] = p
            self.inits.append(m)

    def rebuild(self, obs):
        planets = []
        for s, p in zip(self.init["planets"], obs["planets"]):
            d = dict(s)
            d["owner"] = p["owner"]
            d["ships"] = p["ships"]
            planets.append(d)
        g = Game({"planets": planets, "lanes": self.init["lanes"], "homes": self.init["homes"]}, self.cfg)
        g.turn = obs["turn"] - 1
        g.progress = [p["progress"] for p in obs["planets"]]
        g.alive = list(obs.get("alive", [True] * self.n))
        for f in obs["fleets"]:
            g.fleets[f["id"]] = {"id": f["id"], "owner": f["owner"], "ships": f["ships"], "src": f["src"],
                                 "dst": f["dst"], "t0": f["launch_turn"] - 1, "arrive": f["arrive_turn"]}
        g.next_fleet = max([f["id"] for f in obs["fleets"]], default=-1) + 1
        return g

    def act(self, obs):
        base = self.rebuild(obs)
        best = None
        for vi, v in enumerate(self.variants):
            pv = dict(self.params)
            pv.update(v)
            g = copy.deepcopy(base)
            pols = [Core(self.inits[p], pv if p == self.me else self.params) for p in range(self.n)]
            first = None
            for step in range(self.look):
                if g.is_over():
                    break
                orders = [pols[p].act(g.observation(p)) if g.alive[p] else None for p in range(self.n)]
                if step == 0:
                    first = orders[self.me]
                g.step(orders)
            sc = [g.score(p) if g.alive[p] else 0 for p in range(self.n)]
            others = max(sc[p] for p in range(self.n) if p != self.me)
            val = sc[self.me] - others
            if best is None or val > best[0]:
                best = (val, vi, first)
        return best[2] or []


class Policy:
    def __init__(self, init, params=None):
        self.core = TopCore(init, params or {})

    def act(self, obs):
        return self.core.act(obs)
