"""HIDDEN. Level 1 (weak): greedy grabbing with no prediction, rules v3 (hyperlanes).

Each turn every planet with enough ships sends (garrison x defense + 3) ships at the
cheapest neighbouring planet it does not own that it can beat right now, unless one of its
fleets is already on the way there. A planet with no target next to it and at least 20
ships moves them all one lane closer to the nearest planet it does not own. No defence,
no timing, no production estimate.
"""


class WeakCore:
    def __init__(self, init, params=None):
        self.me = init["player"]
        self.st = init["planets"]
        self.nb = [p["neighbors"] for p in self.st]
        self.minf = init["rules"]["min_fleet"]
        self.maxo = init["rules"]["max_orders"]
        self.keep = (params or {}).get("keep", 0.0)

    def act(self, obs):
        pl = obs["planets"]
        me = self.me
        busy = {f["dst"] for f in obs["fleets"] if f["owner"] == me}
        dist = {p["id"]: 0 for p in pl if p["owner"] != me}
        q = sorted(dist)
        for u in q:
            for v in self.nb[u]:
                if v not in dist:
                    dist[v] = dist[u] + 1
                    q.append(v)
        orders = []
        mine = sorted((p for p in pl if p["owner"] == me), key=lambda p: (-p["ships"], p["id"]))
        for s in mine:
            if len(orders) >= self.maxo:
                break
            avail = int(s["ships"] * (1 - self.keep))
            best = None
            for t in self.nb[s["id"]]:
                if pl[t]["owner"] == me or t in busy:
                    continue
                need = max(self.minf, int(pl[t]["ships"] * self.st[t]["defense"]) + 3)
                if need > avail:
                    continue
                if best is None or (need, t) < best[0]:
                    best = ((need, t), t, need)
            if best:
                orders.append([s["id"], best[1], best[2]])
                busy.add(best[1])
            elif avail >= 20 and s["id"] in dist and all(pl[t]["owner"] == me for t in self.nb[s["id"]]):
                t = min(self.nb[s["id"]], key=lambda v: (dist.get(v, 10 ** 9), v))
                orders.append([s["id"], t, avail])
        return orders


class Policy:
    def __init__(self, init, params=None):
        self.core = WeakCore(init, params)

    def act(self, obs):
        return self.core.act(obs)
