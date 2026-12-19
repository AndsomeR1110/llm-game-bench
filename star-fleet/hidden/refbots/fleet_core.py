"""HIDDEN. Shared brain of the Star Fleet reference and style bots, rules v3 (hyperlanes).

One parameterised policy. Every bot (the reference levels and the four extreme styles) is
this policy with different switches and numbers, except `weak` (weak_core.py).

Main idea, as in v2: for every planet a timeline predicts owner and garrison for the next H
turns from the fleets already on the lanes (landing and production rules as in the engine,
lane battles ignored). From that:
  * need(T, k): ships I must land on T at turn t+k to take it;
  * spare(S): ships S can send now without losing it to fleets already on the way;
  * threatened planets get reinforcements from their own neighbours first.
New in v3: a fleet can only go to a neighbouring planet, so
  * attacks come from my planets next to the target (one or several at once);
  * ships that are not needed where they are move one lane per order towards a "sink": the
    planet that gathers for the best target I could not afford yet, or the planets facing
    the enemy. Routes only go through my own planets.
"""

import heapq
import math
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
from starfleet.fleetmath import lane_turns  # noqa: E402

DEFAULTS = {
    "horizon": 40,        # timeline length in turns
    "margin": 2,          # extra ships on top of the exact need
    "margin_frac": 0.10,  # ... plus this share of the need
    "value_turns": 60,    # a planet's value = prod * (value_turns - travel turns)
    "neutral_w": 1.0,     # weight of neutral targets
    "enemy_w": 1.6,       # weight of enemy targets (they also lose the production)
    "dist_cost": 1.0,     # cost per travel turn, in ships
    "reserve": 0.25,      # keep reserve * (enemy ships next door) / defense on a planet
    "reserve_hops": 1,    # enemy planets this many lanes away count for the reserve
    "defend": True,       # send reinforcements to threatened planets
    "multi": True,        # combine several neighbours for one target
    "gather": 2,          # gather ships for this many targets I cannot afford yet
    "feed": 1.0,          # share of a planet's spare ships it moves towards a sink each turn
    "feed_min": 10,       # ... but only if that is at least this many ships
    "feed_hot": True,     # every planet next to the enemy is a sink too (False: only the gather planets)
    "front_hold": 0.0,    # planets next to the enemy keep this share of their spare when feeding
    "verify": False,      # check that a capture still holds at the end of the timeline
    "snipe": False,       # sniper: neutrals only right after an enemy lands on them
    "snipe_window": 3,
    "no_enemy": False,    # never attack enemy planets ("while_neutral": only while neutrals remain)
    "no_neutral_after": 10**9,  # stop taking neutrals after this turn
    "enemy_ratio": 0.0,   # only attack an enemy planet if need <= enemy_ratio * total spare (0 = off)
    "rush": False,        # all-in: everything marches on the enemy home
    "rush_neutral_k": 0,  # rusher still takes this many cheapest neutrals first
    "home_bias": 0.0,     # extra weight on enemy home planets
    "max_orders": None,
    "enemy_max_frac": 0.0,  # only attack enemy planets holding <= this share of their cap (0 = off)
    "neutral_early": 10**9,  # sniper: plain neutral expansion only before this turn
    "safe_margin": None,  # take a neutral only if I land at least this many turns before any
                          # enemy planet next to it could (None = off)
}


class Core:
    def __init__(self, init, params=None):
        self.P = dict(DEFAULTS)
        if params:
            self.P.update(params)
        self.me = init["player"]
        self.n = init["players"]
        self.rules = init["rules"]
        self.st = init["planets"]
        self.np = len(self.st)
        self.homes = init["homes"]
        self.minf = self.rules["min_fleet"]
        self.maxo = self.P["max_orders"] or self.rules["max_orders"]
        self.vmax = self.rules["fleet_vmax"]
        self.nb = [p["neighbors"] for p in self.st]
        self.L = {}
        for a, b, l in init["lanes"]:
            self.L[(a, b)] = l
            self.L[(b, a)] = l
        self._D = None
        self.decay = (self.rules.get("decay_rate") or 0.0) > 0

    @property
    def D(self):
        """All-pairs shortest lane distance (units), computed on first use."""
        if self._D is None:
            N = self.np
            INF = float("inf")
            d = [[INF] * N for _ in range(N)]
            for i in range(N):
                d[i][i] = 0.0
                for j in self.nb[i]:
                    d[i][j] = self.L[(i, j)]
            for k in range(N):
                dk = d[k]
                for i in range(N):
                    dik = d[i][k]
                    if dik == INF:
                        continue
                    di = d[i]
                    for j in range(N):
                        v = dik + dk[j]
                        if v < di[j]:
                            di[j] = v
            self._D = d
        return self._D

    # ------------------------------------------------------------------ observation
    def observe(self, obs):
        self.t = obs["turn"] - 1
        pl = obs["planets"]
        self.owner = [p["owner"] for p in pl]
        self.ships = [p["ships"] for p in pl]
        self.prog = [p["progress"] for p in pl]
        self.fleets = obs["fleets"]
        self.arr = {}
        for f in self.fleets:
            self.arr.setdefault(f["dst"], []).append((f["arrive_turn"] - self.t, f["owner"], f["ships"]))
        self.mine = [i for i in range(self.np) if self.owner[i] == self.me]
        self.enemy = [i for i in range(self.np) if self.owner[i] >= 0 and self.owner[i] != self.me]
        self._tl = {}
        self.any_neutral = any(o < 0 for o in self.owner)

    def eta(self, src, dst, n):
        return lane_turns(self.L[(src, dst)], n, self.rules)

    # ------------------------------------------------------------------ timeline
    def timeline(self, pid, extra=None, minus=0):
        """owner[j], ships[j] for j = 0..H (state at time t+j), from fleets on the lanes
        (+ extra list of (j, owner, ships)); minus: ships leaving pid now."""
        if extra is None and not minus and pid in self._tl:
            return self._tl[pid]
        H = self.P["horizon"]
        st = self.st[pid]
        dfn, cap, prod = st["defense"], st["cap"], st["prod"]
        o, s, pr = self.owner[pid], self.ships[pid] - minus, self.prog[pid]
        by = {}
        for (j, ow, n) in self.arr.get(pid, ()):
            if j <= H:
                by.setdefault(j, []).append((ow, n))
        if extra:
            for (j, ow, n) in extra:
                if j <= H:
                    by.setdefault(j, []).append((ow, n))
        own = [o]
        shp = [s]
        last = max(by) if by else 0
        rate = self.rules.get("decay_rate") or 0.0
        lim = (self.rules.get("decay_limit") or 1.0) * cap if rate > 0 else float("inf")
        for j in range(1, H + 1):
            if j > last and (o < 0 or cap <= s <= lim):
                own.extend([o] * (H + 1 - j))
                shp.extend([s] * (H + 1 - j))
                break
            a = by.get(j)
            if a:
                force = {}
                for ow, n in a:
                    force[ow] = force.get(ow, 0) + n
                mine = s + force.pop(o, 0)
                sides = [(mine * dfn, o, mine)] + [(n, ow, n) for ow, n in force.items()]
                sides.sort(key=lambda z: (-z[0], z[1]))
                e1 = sides[0][0]
                e2 = sides[1][0] if len(sides) > 1 else 0.0
                if len(sides) > 1 and abs(e1 - e2) < 1e-9:
                    s = 0
                elif sides[0][1] == o:
                    s = int(math.floor((e1 - e2) / dfn + 1e-9))
                else:
                    o = sides[0][1]
                    s = int(round(e1 - e2))
                    pr = 0.0
            if o >= 0 and s < cap:
                pr += prod
                b = int(pr)
                if b:
                    pr -= b
                    s = min(cap, s + b)
            if o >= 0 and s > lim:
                s -= int(math.ceil(rate * (s - lim) - 1e-9))
            own.append(o)
            shp.append(s)
        res = (own, shp)
        if extra is None and not minus:
            self._tl[pid] = res
        return res

    def need(self, pid, k):
        """Ships I must land on pid at turn t+k to own it afterwards (0 if I will own it anyway)."""
        H = self.P["horizon"]
        if k > H:
            k = H
        own, shp = self.timeline(pid)
        o, s = own[k - 1], shp[k - 1]
        force = {}
        for (j, ow, n) in self.arr.get(pid, ()):
            if j == k:
                force[ow] = force.get(ow, 0) + n
        mine_already = force.pop(self.me, 0)
        if o == self.me:
            return 0
        dfn = self.st[pid]["defense"]
        best = (s + force.pop(o, 0)) * dfn
        for ow, n in force.items():
            best = max(best, n)
        return max(0, int(math.floor(best + 1e-9)) + 1 - mine_already)

    # ------------------------------------------------------------------ helpers
    def is_enemy(self, i):
        return self.owner[i] >= 0 and self.owner[i] != self.me

    def enemy_near(self, pid, hops):
        """Enemy planets within `hops` lanes of pid."""
        seen = {pid}
        frontier = [pid]
        out = []
        for _ in range(hops):
            nxt = []
            for u in frontier:
                for v in self.nb[u]:
                    if v not in seen:
                        seen.add(v)
                        nxt.append(v)
                        if self.is_enemy(v):
                            out.append(v)
            frontier = nxt
        return out

    def threat(self, pid):
        return sum(self.ships[e] for e in self.enemy_near(pid, self.P["reserve_hops"]))

    def spare_all(self):
        spare = {}
        threatened = []
        for i in self.mine:
            own, shp = self.timeline(i)
            fall = None
            for j, o in enumerate(own):
                if o != self.me:
                    fall = j
                    break
            if fall is not None:
                threatened.append((fall, i))
                spare[i] = 0
                continue
            m = min(shp)
            r = 0
            if self.P["reserve"] > 0 and self.enemy:
                r = int(self.P["reserve"] * self.threat(i) / self.st[i]["defense"])
            sp = max(0, m - r)
            if self.decay and self.ships[i] > sp:
                # ships above the decay limit melt anyway: find the most that can leave now
                # while the planet stays mine with at least r ships all along the timeline
                lo, hi = sp, self.ships[i]
                while lo < hi:
                    mid = (lo + hi + 1) // 2
                    o2, s2 = self.timeline(i, minus=mid)
                    if all(o == self.me for o in o2) and min(s2) >= r:
                        lo = mid
                    else:
                        hi = mid - 1
                sp = lo
            spare[i] = sp
        threatened.sort()
        return spare, threatened

    def holds_with(self, pid, k, x):
        own, _ = self.timeline(pid, extra=[(k, self.me, x)])
        return own[-1] == self.me

    def route(self, sinks):
        """Next hop (through my planets only) from each of my planets to the nearest sink."""
        mine = set(self.mine)
        dist = {}
        nxt = {}
        pq = []
        for s in sinks:
            dist[s] = 0.0
            heapq.heappush(pq, (0.0, s, s))
        while pq:
            d, u, _ = heapq.heappop(pq)
            if d > dist.get(u, float("inf")):
                continue
            for v in self.nb[u]:
                if v not in mine:
                    continue
                nd = d + self.L[(u, v)]
                if nd < dist.get(v, float("inf")) - 1e-9:
                    dist[v] = nd
                    nxt[v] = u
                    heapq.heappush(pq, (nd, v, u))
        return nxt

    # ------------------------------------------------------------------ policy
    def act(self, obs):
        te = self.P.get("think_every", 1)
        if te > 1 and obs["turn"] % te:
            return []
        return self._act(obs)

    def _act(self, obs):
        self.observe(obs)
        if not self.mine:
            return []
        P = self.P
        if P["rush"]:
            return self.act_rush()
        orders = []
        spare, threatened = self.spare_all()
        targeted = set()
        # 1. defence: neighbours reinforce a planet that is about to fall
        if P["defend"]:
            for fall, pid in threatened:
                if len(orders) >= self.maxo:
                    break
                srcs = sorted((s for s in self.nb[pid] if self.owner[s] == self.me and spare.get(s, 0) >= self.minf),
                              key=lambda s: (self.L[(s, pid)], s))
                sent = []
                ok = False
                for s in srcs:
                    x = spare[s]
                    k = self.eta(s, pid, x)
                    if k > fall:
                        continue
                    sent.append((s, x, k))
                    own, _ = self.timeline(pid, extra=[(kk, self.me, xx) for (_s, xx, kk) in sent])
                    if all(o == self.me for o in own):
                        ok = True
                        break
                if not ok:
                    sent = []
                for (s, x, k) in sent:
                    if len(orders) < self.maxo:
                        orders.append([s, pid, x])
                        spare[s] -= x
                if sent:
                    targeted.add(pid)
        # 2. attacks / expansion from neighbouring planets
        total_spare = sum(spare.values())
        cands = []
        failed = []
        for T in range(self.np):
            if T in targeted:
                continue
            srcs_all = [s for s in self.nb[T] if self.owner[s] == self.me]
            if not srcs_all:
                continue
            own, _ = self.timeline(T)
            if own[-1] == self.me:
                continue
            o = self.owner[T]
            enemy_t = (o >= 0 and o != self.me) or (o < 0 and own[-1] >= 0 and own[-1] != self.me)
            if enemy_t and P["no_enemy"] and (P["no_enemy"] != "while_neutral" or self.any_neutral):
                continue
            if not enemy_t and self.t + 1 > P["no_neutral_after"]:
                continue
            w = P["enemy_w"] if enemy_t else P["neutral_w"]
            if enemy_t and self.st[T]["home_of"] >= 0:
                w *= 1 + P["home_bias"]
            if w <= 0:
                continue
            snipe_j = None
            if P["snipe"] and o < 0:
                for j, oo in enumerate(own):
                    if oo >= 0 and oo != self.me:
                        snipe_j = j
                        break
                if snipe_j is None and self.t + 1 > P["neutral_early"]:
                    continue
            if enemy_t and o >= 0 and P["enemy_max_frac"] > 0 and \
                    self.ships[T] > P["enemy_max_frac"] * self.st[T]["cap"]:
                continue
            prod = self.st[T]["prod"]
            best_need = None
            for s in srcs_all:
                x = self.minf
                k = 1
                for _ in range(3):
                    k = self.eta(s, T, x)
                    nd = self.need(T, k)
                    x = max(self.minf, nd + P["margin"] + int(nd * P["margin_frac"]))
                k = self.eta(s, T, x)
                if snipe_j is None and not enemy_t and P["safe_margin"] is not None:
                    ek = min((self.eta(e, T, self.minf) for e in self.nb[T] if self.is_enemy(e)), default=None)
                    if ek is not None and k + P["safe_margin"] > ek:
                        continue
                if snipe_j is not None and (k <= snipe_j or k > snipe_j + P["snipe_window"]):
                    continue
                if enemy_t and P["enemy_ratio"] > 0 and x > P["enemy_ratio"] * total_spare:
                    continue
                val = w * prod * max(1, P["value_turns"] - k)
                score = val / (x + P["dist_cost"] * k)
                cands.append((score, s, T, x, k))
                if best_need is None or score > best_need[0]:
                    best_need = (score, s, x, k)
            if best_need is not None:
                failed.append((best_need[0], T, best_need[1], best_need[2]))
        cands.sort(key=lambda c: (-c[0], c[2], c[1]))
        for score, s, T, x, k in cands:
            if len(orders) >= self.maxo:
                break
            if T in targeted:
                continue
            if spare[s] >= x:
                if P["verify"] and not self.holds_with(T, k, x):
                    continue
                orders.append([s, T, x])
                spare[s] -= x
                targeted.add(T)
        failed = sorted((f for f in failed if f[1] not in targeted), key=lambda f: (-f[0], f[1]))
        # 2b. several neighbours at once
        if P["multi"]:
            for _sc, T, _s, _x in failed:
                if len(orders) >= self.maxo - 1 or T in targeted:
                    continue
                srcs = sorted((s for s in self.nb[T] if self.owner[s] == self.me and spare.get(s, 0) >= self.minf),
                              key=lambda s: (-spare[s], s))
                if len(srcs) < 2:
                    continue
                plan = []
                for s in srcs:
                    x = spare[s]
                    plan.append((s, x, self.eta(s, T, x)))
                    own, _ = self.timeline(T, extra=[(kk, self.me, xx) for (_s, xx, kk) in plan])
                    kmax = max(kk for (_s, _x, kk) in plan)
                    if own[min(kmax, P["horizon"])] == self.me:
                        if len(plan) > 1 and len(orders) + len(plan) <= self.maxo:
                            for (s2, x2, _k2) in plan:
                                orders.append([s2, T, x2])
                                spare[s2] -= x2
                            targeted.add(T)
                        break
        # 3. move idle ships one lane towards a sink
        if P["feed"] > 0 and len(self.mine) > 1 and len(orders) < self.maxo:
            sinks = []
            for _sc, T, s, _x in failed:
                if T in targeted or s in sinks:
                    continue
                if len(sinks) >= P["gather"]:
                    break
                sinks.append(s)
            hot = [i for i in self.mine if any(self.is_enemy(v) for v in self.nb[i])]
            if P["feed_hot"] or not sinks:
                sinks.extend(h for h in hot if h not in sinks)
            if not sinks:
                sinks = [i for i in self.mine if any(self.owner[v] != self.me for v in self.nb[i])]
            if sinks:
                nxt = self.route(sinks)
                sink_set = set(sinks)
                hot_set = set(hot)
                for s in sorted(self.mine, key=lambda i: (-spare.get(i, 0), i)):
                    if len(orders) >= self.maxo:
                        break
                    if s in sink_set or s not in nxt:
                        continue
                    keep = P["front_hold"] if s in hot_set else 0.0
                    x = int(spare.get(s, 0) * P["feed"] * (1 - keep))
                    if x < max(self.minf, P["feed_min"]):
                        continue
                    orders.append([s, nxt[s], x])
                    spare[s] -= x
        return orders

    def act_rush(self):
        """All-in attacker: every planet pushes everything one lane along the shortest path to
        the enemy home; a planet next to a planet it can take attacks it; it only takes
        rush_neutral_k neutrals first."""
        P = self.P
        orders = []
        if not self.enemy:
            return orders
        ehome = [h for h in self.homes if self.is_enemy(h)]
        focus = ehome[0] if ehome else min(self.enemy, key=lambda e: (self.ships[e], e))
        n_own = len(self.mine)
        for s in sorted(self.mine, key=lambda i: (-self.ships[i], i)):
            if len(orders) >= self.maxo:
                break
            x = self.ships[s]
            if x < self.minf:
                continue
            # attack a neighbour I can take: enemy first, then (early) neutrals on the way
            best = None
            for T in self.nb[s]:
                if self.owner[T] == self.me:
                    continue
                if self.owner[T] < 0 and n_own >= 1 + P["rush_neutral_k"] and \
                        self.D[T][focus] >= self.D[s][focus]:
                    continue
                k = self.eta(s, T, x)
                nd = self.need(T, k)
                if 0 < nd + P["margin"] <= x:
                    key = (0 if self.is_enemy(T) else 1, self.D[T][focus], T)
                    if best is None or key < best[0]:
                        best = (key, T)
            if best:
                orders.append([s, best[1], x])
                continue
            # otherwise step towards the focus through my own planets
            step = min(self.nb[s], key=lambda v: (self.L[(s, v)] + self.D[v][focus], v))
            if self.owner[step] == self.me and x >= max(self.minf, P["feed_min"]):
                orders.append([s, step, x])
        return orders


class Policy:
    """In-process adapter: Policy(init, params).act(obs) -> orders."""

    def __init__(self, init, params=None):
        self.core = Core(init, params)

    def act(self, obs):
        return self.core.act(obs)


def run_process(params):
    """Speak the JSON-lines protocol on stdin/stdout with the given parameters."""
    import json
    core = None
    for line in sys.stdin:
        msg = json.loads(line)
        if msg.get("type") == "init":
            core = Core(msg, params)
            print(json.dumps({"type": "ready"}), flush=True)
        elif msg.get("type") == "turn":
            try:
                orders = core.act(msg)
            except Exception as e:  # never crash: an empty turn is better than a dead bot
                print(f"error: {e!r}", file=sys.stderr)
                orders = []
            print(json.dumps({"turn": msg["turn"], "orders": orders}), flush=True)
        elif msg.get("type") == "end":
            break
