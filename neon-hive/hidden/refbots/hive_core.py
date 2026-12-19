"""HIDDEN reference bots for Neon Hive. Never ship this folder to competing agents.

Four levels share this file:
  WeakPolicy  - greedy expansion: every cell grabs whatever neighbour it can beat. No logistics.
  GreedyDriftPolicy - the same, but leaning toward the enemy spawns on ties (level "drift").
  RulePolicy  - rule based: keeps a defensive reserve on the border, pulls troops from the
                interior to the front along shortest paths, masses them, attacks where it can
                win, evacuates rings that are about to collapse.
                Medium = RulePolicy with hand-set parameters (MEDIUM_PARAMS).
                Strong = RulePolicy with parameters tuned by self-play (strong_params.json).

Run a level as a process:  python3 weak.py | drift.py | medium.py | strong.py  (JSON over stdin/stdout).
"""

import heapq
import json
import math
import sys

DIRS = ((1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1))


class Board:
    """Static geometry built from the init message."""

    def __init__(self, init):
        m = init["map"]
        R = m["radius"]
        self.me = init["player"]
        self.n_players = init["num_players"]
        self.rules = init["rules"]
        self.coords = []
        self.index = {}
        for q in range(-R, R + 1):
            for r in range(max(-R, -q - R), min(R, -q + R) + 1):
                self.index[(q, r)] = len(self.coords)
                self.coords.append((q, r))
        n = len(self.coords)
        self.mountain = [False] * n
        for q, r in m["mountains"]:
            self.mountain[self.index[(q, r)]] = True
        self.energy = [False] * n
        for q, r in m["energy"]:
            self.energy[self.index[(q, r)]] = True
        self.ring = [(abs(q) + abs(r) + abs(q + r)) // 2 for q, r in self.coords]
        self.nbrs = []
        for q, r in self.coords:
            lst = []
            for dq, dr in DIRS:
                j = self.index.get((q + dq, r + dr))
                if j is not None and not self.mountain[j]:
                    lst.append(j)
            self.nbrs.append(lst)
        # initial neutral garrisons are public information
        self.garrison = [0] * n
        for q, r in m["energy"]:
            i = self.index[(q, r)]
            self.garrison[i] = self.rules["center_garrison"] if (q, r) == (0, 0) else self.rules["energy_garrison"]
        self.n = n


class Memory:
    """What we believe about every cell, updated from each observation."""

    def __init__(self, board):
        n = board.n
        self.owner = [-1] * n
        self.troops = list(board.garrison)
        self.seen_turn = [-1] * n

    def update(self, board, obs):
        """The whole board is visible; cells missing from obs are mountains or void."""
        n = board.n
        self.owner = [-1] * n
        self.troops = [0] * n
        idx = board.index
        for q, r, o, t in obs["cells"]:
            i = idx[(q, r)]
            self.owner[i] = o
            self.troops[i] = t
            self.seen_turn[i] = obs["turn"]


def emit(obj):
    sys.stdout.write(json.dumps(obj, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def run(policy_factory):
    """Protocol loop shared by all levels."""
    policy = None
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        t = msg.get("type")
        if t == "init":
            policy = policy_factory(msg)
            emit({"type": "ready"})
        elif t == "turn":
            try:
                orders = policy.act(msg)
            except Exception as e:  # never die: an empty turn is better than a crash
                print(f"error on turn {msg.get('turn')}: {e!r}", file=sys.stderr)
                orders = []
            emit({"turn": msg["turn"], "orders": orders})
        elif t == "end":
            break


# ---------------------------------------------------------------------------- weak
class WeakPolicy:
    """Greedy expansion. Each border cell takes the cheapest neighbours it can beat;
    interior cells push all their troops one step toward the nearest border.
    No defence, no massing, no collapse awareness."""

    def __init__(self, init):
        self.b = Board(init)
        self.mem = Memory(self.b)

    def act(self, obs):
        b, mem = self.b, self.mem
        mem.update(b, obs)
        me, R = b.me, obs["radius"]
        mine = [b.index[(q, r)] for q, r, o, t in obs["cells"] if o == me]
        mine_set = set(mine)
        # distance (in our own cells) to the nearest border cell
        dist = {}
        frontier = []
        for i in mine:
            if any(j not in mine_set and b.ring[j] <= R for j in b.nbrs[i]):
                dist[i] = 0
                frontier.append(i)
        k = 0
        while k < len(frontier):
            i = frontier[k]
            k += 1
            for j in b.nbrs[i]:
                if j in mine_set and j not in dist:
                    dist[j] = dist[i] + 1
                    frontier.append(j)
        orders = []
        for i in mine:
            q, r = b.coords[i]
            left = mem.troops[i]
            if left <= 0:
                continue
            if dist.get(i) == 0:
                targets = sorted((mem.troops[j], j) for j in b.nbrs[i]
                                 if j not in mine_set and b.ring[j] <= R)
                for d, j in targets:
                    if left > d:
                        orders.append([q, r, *b.coords[j], d + 1])
                        left -= d + 1
            elif i in dist:
                nxt = min((dist.get(j, 1 << 30), j) for j in b.nbrs[i] if j in mine_set)[1]
                orders.append([q, r, *b.coords[nxt], left])
        return orders


# ---------------------------------------------------------------------------- greedy drift
# Level 2 ("进阶档"), between weak and medium. Same greedy expansion as WeakPolicy, but on
# equal cost it attacks toward, and routes interior troops toward, the enemy spawns.
def hexdist(a, b):
    dq, dr = a[0] - b[0], a[1] - b[1]
    return (abs(dq) + abs(dr) + abs(dq + dr)) // 2


class GreedyDriftPolicy:
    def __init__(self, init):
        self.b = Board(init)
        self.mem = Memory(self.b)
        me = self.b.me
        spawns = [tuple(s) for s in init["map"]["spawns"]]
        enemy = [s for k, s in enumerate(spawns) if k != me]
        self.edist = [min(hexdist(c, s) for s in enemy) for c in self.b.coords]

    def act(self, obs):
        b, mem, ed = self.b, self.mem, self.edist
        mem.update(b, obs)
        me, R = b.me, obs["radius"]
        mine = [b.index[(q, r)] for q, r, o, t in obs["cells"] if o == me]
        mine_set = set(mine)
        dist = {}
        frontier = []
        for i in mine:
            if any(j not in mine_set and b.ring[j] <= R for j in b.nbrs[i]):
                dist[i] = 0
                frontier.append(i)
        k = 0
        while k < len(frontier):
            i = frontier[k]
            k += 1
            for j in b.nbrs[i]:
                if j in mine_set and j not in dist:
                    dist[j] = dist[i] + 1
                    frontier.append(j)
        orders = []
        for i in mine:
            q, r = b.coords[i]
            left = mem.troops[i]
            if left <= 0:
                continue
            if dist.get(i) == 0:
                targets = sorted((mem.troops[j], ed[j], j) for j in b.nbrs[i]
                                 if j not in mine_set and b.ring[j] <= R)
                for d, _e, j in targets:
                    if left > d:
                        orders.append([q, r, *b.coords[j], d + 1])
                        left -= d + 1
            elif i in dist:
                nxt = min((dist.get(j, 1 << 30), ed[j], j) for j in b.nbrs[i] if j in mine_set)[2]
                orders.append([q, r, *b.coords[nxt], left])
        return orders


# ---------------------------------------------------------------------------- rule based
MEDIUM_PARAMS = {
    "def_frac": 0.6,        # border reserve = ceil(def_frac * strongest adjacent enemy cell)
    "def_sum_frac": 0.0,    # + def_sum_frac * sum of all adjacent enemy troops
    "margin_frac": 0.15,    # extra troops on attack, relative to defence
    "margin_abs": 2.0,      # extra troops on attack against an enemy cell
    "w_neutral": 1.0,       # target value: neutral plain cell
    "w_enemy": 2.0,         # target value: enemy plain cell
    "w_energy": 3.0,        # extra value of an energy cell
    "cost_offset": 3.0,     # priority = value / (defence + cost_offset)
    "push_frac": 0.5,       # share of the attackers' leftover spare that follows an attack on an enemy cell
    "neutral_cost": 3.0,    # routing: how much less attractive an expansion front is than an enemy front
    "energy_front_bonus": 1.0,  # routing: expansion fronts next to a neutral energy cell cost this much less
    "weakspot": 0.0,        # routing: enemy fronts cost weakspot*log1p(weakest adjacent enemy troops)
    "flow_frac": 1.0,       # share of an interior cell's spare moved toward the front each turn
    "keep_interior": 0.0,   # troops an interior cell keeps (absolute)
    "evac_lead": 2.0,       # start leaving a ring this many turns before it collapses
    "front_share": 0.0,     # front cells pass this share of spare sideways to the strongest-pressure front cell
    "ahead_aggr": 0.0,      # when our troop total exceeds the enemy's, reduce margins by this factor
}


class RulePolicy:
    def __init__(self, init, params=None):
        self.b = Board(init)
        self.mem = Memory(self.b)
        self.p = dict(MEDIUM_PARAMS)
        if params:
            self.p.update(params)
        self.enemy_seen = False

    # -- helpers
    def act(self, obs):
        b, mem, P = self.b, self.mem, self.p
        mem.update(b, obs)
        me = b.me
        R = obs["radius"]
        turn = obs["turn"]
        nct = obs.get("next_collapse_turn")
        doomed_ring = R if (nct is not None and nct - turn < P["evac_lead"]) else None
        nbrs, ring, coords = b.nbrs, b.ring, b.coords
        owner, troops = mem.owner, mem.troops

        tot = {}
        for _q, _r, o, t in obs["cells"]:
            if o >= 0:
                tot[o] = tot.get(o, 0) + t
        my_tot = tot.get(me, 0)
        en_tot = max([v for k, v in tot.items() if k != me], default=0)
        ahead = 1.0 - P["ahead_aggr"] if (en_tot > 0 and my_tot > 1.3 * en_tot) else 1.0

        def live(j):
            return ring[j] <= R and ring[j] != doomed_ring

        mine = [b.index[(q, r)] for q, r, o, t in obs["cells"] if o == me]
        avail = {i: troops[i] for i in mine}
        reserve = {}
        enemy_adj = {}
        for i in mine:
            mx = 0
            sm = 0
            for j in nbrs[i]:
                o = owner[j]
                if o != me and o != -1 and ring[j] <= R:
                    t = troops[j] if o >= 0 else 1
                    sm += t
                    if t > mx:
                        mx = t
            if sm:
                enemy_adj[i] = mx
                self.enemy_seen = True
            if ring[i] == doomed_ring:
                reserve[i] = 0
            else:
                reserve[i] = min(avail[i], math.ceil(P["def_frac"] * mx + P["def_sum_frac"] * sm))

        orders = []
        out = {}

        def move(i, j, c):
            if c <= 0:
                return
            avail[i] -= c
            out[(i, j)] = out.get((i, j), 0) + c

        # ---- 1. attacks
        mine_set = set(mine)
        targets = {}
        for i in mine:
            for j in nbrs[i]:
                if j in mine_set or not live(j):
                    continue
                targets.setdefault(j, []).append(i)
        scored = []
        for j, atk in targets.items():
            o = owner[j]
            d = troops[j] if o != -2 else 3
            enemy = o >= 0 or o == -2
            val = P["w_enemy"] if enemy else P["w_neutral"]
            if b.energy[j]:
                val += P["w_energy"]
            need = d + 1 + math.ceil((P["margin_frac"] * d + (P["margin_abs"] if enemy else 0.0)) * ahead)
            pri = val / (d + P["cost_offset"])
            scored.append((-pri, j, need, enemy, atk))
        scored.sort()
        for _, j, need, enemy, atk in scored:
            spare = [(avail[i] - reserve[i], i) for i in atk if avail[i] - reserve[i] > 0]
            tot = sum(s for s, _ in spare)
            if tot < need:
                continue
            spare.sort(key=lambda x: (-x[0], x[1]))
            left = need
            for s, i in spare:
                c = min(s, left)
                move(i, j, c)
                left -= c
                if left <= 0:
                    break
            if enemy and P["push_frac"] > 0:
                for s, i in spare:
                    extra = int((avail[i] - reserve[i]) * P["push_frac"])
                    if extra > 0:
                        move(i, j, extra)

        # ---- 2. routing toward the front (multi-source Dijkstra over our live cells)
        dist = {}
        src_cost = {}
        heap = []
        for i in mine:
            if not live(i):
                continue
            c0 = None
            if i in enemy_adj:
                c0 = P["weakspot"] * math.log1p(enemy_adj[i])
            else:
                for j in nbrs[i]:
                    if j not in mine_set and live(j) and owner[j] == -1:
                        cc = P["neutral_cost"] if self.enemy_seen else 0.0
                        if b.energy[j]:
                            cc -= P["energy_front_bonus"]
                        c0 = cc if c0 is None else min(c0, cc)
            if c0 is not None:
                src_cost[i] = c0
                dist[i] = c0
                heapq.heappush(heap, (c0, i))
        while heap:
            d, i = heapq.heappop(heap)
            if d > dist.get(i, 1e18):
                continue
            for j in nbrs[i]:
                if j in mine_set and live(j):
                    nd = d + 1.0
                    if nd < dist.get(j, 1e18):
                        dist[j] = nd
                        heapq.heappush(heap, (nd, j))

        for i in mine:
            spare = avail[i] - reserve[i]
            if spare <= 0:
                continue
            if not live(i):
                # evacuate inward: prefer own inner neighbour, else any live inner neighbour
                best = None
                for j in nbrs[i]:
                    if ring[j] < ring[i] and ring[j] <= R:
                        key = (0 if j in mine_set else 1, dist.get(j, 1e9), j)
                        if best is None or key < best[0]:
                            best = (key, j)
                if best:
                    move(i, best[1], avail[i])
                continue
            di = dist.get(i)
            if di is None:
                continue
            best = None
            for j in nbrs[i]:
                if j in mine_set and live(j):
                    dj = dist.get(j, 1e9)
                    if dj < di - 1e-9:
                        key = (dj, -troops[j], j)
                        if best is None or key < best[0]:
                            best = (key, j)
            if best is None:
                continue
            if di < src_cost.get(i, 1e18) - 1e-9:
                # routed cell: pass troops on toward the front
                amt = int((spare - P["keep_interior"]) * P["flow_frac"])
            elif i in enemy_adj:
                # enemy-front cell next to a better front cell: hand part of the mass sideways
                amt = int(spare * P["front_share"])
            else:
                amt = 0
            if amt > 0:
                move(i, best[1], amt)

        for (i, j), c in out.items():
            if c > 0:
                orders.append([*coords[i], *coords[j], c])
        return orders


def load_params(path):
    with open(path) as f:
        return json.load(f)["params"]
