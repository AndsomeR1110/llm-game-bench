"""HIDDEN reference bot, top level ("顶级档"): the strong rule bot plus a short lookahead.

Each turn it copies the board into the real engine, and for each of a few candidate
plans (the strong bot's parameters plus a handful of variants: more aggressive, more
defensive, and so on) plays the next few turns forward: itself with that plan, the
opponent modelled as the strong bot. It then plays the first turn of the plan that
ends with the best score difference. How many plans it tries depends only on the
position (a work budget counted in owned cells x simulated turns: all 6 early on, about
3 in a crowded mid-game), never on the clock, so play is deterministic. That budget is
about 60 ms on the test machine; a wall-clock safety cut-off at 85 ms stops the search
early only on a much slower machine. The strong bot's own plan is always evaluated first. In 4-player games it plays exactly like the strong bot.

Never ship this file to competing agents.
"""

import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

from hive_core import RulePolicy, load_params          # noqa: E402
from neonhive.hexmap import HexMap, PLAIN, ENERGY, MOUNTAIN   # noqa: E402
from neonhive.game import Game                           # noqa: E402

STRONG_PATH = os.path.join(HERE, "strong_params.json")

DEFAULT_SEARCH = {
    "horizon": 4,          # turns simulated per plan
    "work_units": 4500,    # deterministic work budget per turn (see act); about 60 ms here
    "unit_base": 60,       # one simulated turn costs (owned cells on the board + unit_base) units
    "budget_ms": 85.0,     # wall-clock safety cut-off; normally never reached
    "variants": [          # changes applied to the strong parameters, one plan each, most useful first
        {},
        {"front_share": 0.8},
        {"weakspot": 2.0},
        {"margin_frac": 0.0, "margin_abs": 0.0, "push_frac": 1.0},
        {"neutral_cost": 1.0, "w_neutral": 4.0},
        {"def_frac": 0.6},
    ],
}


def _map_from_init(init):
    m = init["map"]
    R = m["radius"]
    hm = HexMap(R, None, [], None)
    kinds = [PLAIN] * len(hm)
    for q, r in m["mountains"]:
        kinds[hm.index[(q, r)]] = MOUNTAIN
    for q, r in m["energy"]:
        kinds[hm.index[(q, r)]] = ENERGY
    hm.kinds = kinds
    hm.spawns = [hm.index[(q, r)] for q, r in m["spawns"]]
    return hm


class LookaheadPolicy:
    def __init__(self, init, params=None, search=None):
        self.init = init
        self.me = init["player"]
        self.opp = 1 - self.me if init.get("num_players", 2) == 2 else None
        base = dict(params or load_params(STRONG_PATH))
        self.search = dict(DEFAULT_SEARCH)
        if search:
            self.search.update(search)
        self.plans = [RulePolicy(init, dict(base, **v)) for v in self.search["variants"]]
        opp_init = dict(init, player=self.opp if self.opp is not None else 0)
        self.opp_model = RulePolicy(opp_init, base)
        self.hmap = _map_from_init(init)
        rules = init["rules"]
        self.cfg = dict(rules, players=2, mode=init.get("mode", "duel"))
        self.fallback = RulePolicy(init, base)
        self.max_ms = 0.0

    # -- engine state from an observation
    def _game(self, obs):
        g = Game(self.hmap, self.cfg)
        n = len(self.hmap)
        g.owner = [-1] * n
        g.troops = [0] * n
        R = obs["radius"]
        g.radius = R
        g.void = [self.hmap.ring[i] > R for i in range(n)]
        idx = self.hmap.index
        for q, r, o, t in obs["cells"]:
            i = idx[(q, r)]
            g.owner[i] = o
            g.troops[i] = t
        g.turn = obs["turn"] - 1
        return g

    @staticmethod
    def _clone(g):
        h = Game.__new__(Game)
        h.__dict__.update(g.__dict__)
        h.owner = list(g.owner)
        h.troops = list(g.troops)
        h.void = list(g.void)
        h.alive = list(g.alive)
        h.eliminated_at = list(g.eliminated_at)
        return h

    def _value(self, g):
        me, opp = self.me, self.opp
        if g.ko_winner is not None or not all(g.alive):
            win = g.ko_winner if g.ko_winner is not None else (me if g.alive[me] else opp)
            return (1e9 - g.turn) if win == me else (-1e9 + g.turn)
        sc = g.scores()
        return sc[me] - sc[opp]

    def _obs(self, g, p):
        return g.observation(p)

    def act(self, obs):
        if self.init.get("num_players", 2) != 2:      # lookahead is for 1v1 only
            return self.fallback.act(obs)
        t0 = time.perf_counter()
        deadline = t0 + self.search["budget_ms"] / 1000.0
        opp_obs = dict(obs, player=self.opp)
        try:
            root = self._game(obs)
            opp_first = self.opp_model.act(opp_obs)
        except Exception:
            return self.fallback.act(obs)
        flag = self.opp_model.enemy_seen          # real flag after the real observation
        best, best_val = None, None
        H = self.search["horizon"]
        # deterministic work budget: a simulated turn costs about (owned cells + base) units,
        # so the number of plans tried depends only on the position, not on the clock
        owned = sum(1 for c in obs["cells"] if c[2] >= 0)
        plan_cost = H * (owned + self.search["unit_base"])
        n_plans = max(1, min(len(self.plans), int(self.search["work_units"] // plan_cost)))
        for k, plan in enumerate(self.plans[:n_plans]):
            if k > 0 and time.perf_counter() > deadline:
                break
            first = plan.act(obs)
            pflag_after = plan.enemy_seen
            g = self._clone(root)
            orders = [None, None]
            orders[self.me], orders[self.opp] = first, opp_first
            g.step(orders)
            h = 1
            while h < H and not g.is_over():
                if time.perf_counter() > deadline:
                    break
                orders = [None, None]
                orders[self.me] = plan.act(self._obs(g, self.me))
                orders[self.opp] = self.opp_model.act(self._obs(g, self.opp))
                g.step(orders)
                h += 1
            plan.enemy_seen = pflag_after
            self.opp_model.enemy_seen = flag
            v = self._value(g)
            if best_val is None or v > best_val:
                best, best_val = first, v
        ms = (time.perf_counter() - t0) * 1000
        if ms > self.max_ms:
            self.max_ms = ms
        return best
