"""HIDDEN. Max candidate: the lookahead of top_core, with the trial bot's move as one more plan.

Each turn the trial-bot policy (trial_core, tuned parameters) proposes this turn's orders.
That proposal and the usual top_core plans are each played forward `look` turns in a copy of
the engine (after the first turn every plan continues with the ace parameters, the opponent
plays the ace parameters). The plan whose copy ends with the best score margin is played.
If the trial proposal loses, its queued follow-up launches are dropped so they don't fire later.
"""
import copy

from fleet_core import Core
from trial_core import Bot as TrialBot
from top_core import TopCore


class MaxCore(TopCore):
    def __init__(self, init, params):
        params = dict(params)
        trial_params = params.pop("trial", {})
        self.trial_bias = params.pop("trial_bias", 0.0)
        super().__init__(init, params)
        self.trial = TrialBot(init, trial_params)

    def _rollout(self, base, first_orders, pv):
        g = copy.deepcopy(base)
        pols = [Core(self.inits[p], pv if p == self.me else self.params) for p in range(self.n)]
        first = None
        for step in range(self.look):
            if g.is_over():
                break
            orders = [pols[p].act(g.observation(p)) if g.alive[p] else None for p in range(self.n)]
            if step == 0:
                if first_orders is not None:
                    orders[self.me] = first_orders
                first = orders[self.me]
            g.step(orders)
        sc = [g.score(p) if g.alive[p] else 0 for p in range(self.n)]
        others = max(sc[p] for p in range(self.n) if p != self.me)
        return sc[self.me] - others, first

    def act(self, obs):
        base = self.rebuild(obs)
        saved = list(self.trial.plans)
        trial_orders = self.trial.act(obs)
        val, first = self._rollout(base, trial_orders, self.params)
        best = (val + self.trial_bias, "trial", first)
        for vi, v in enumerate(self.variants):
            pv = dict(self.params)
            pv.update(v)
            val, first = self._rollout(base, None, pv)
            if val > best[0]:
                best = (val, vi, first)
        if best[1] != "trial":
            self.trial.plans = saved
        return best[2] or []


class Policy:
    def __init__(self, init, params=None):
        self.core = MaxCore(init, params or {})

    def act(self, obs):
        return self.core.act(obs)
