"""HIDDEN. The bot an AI agent that had never seen the project wrote in 21 minutes from the public bundle only
(its submission is not part of this repo), turned into an in-process policy:
the module-level constants became parameters (DEFAULTS), nothing else changed.
Its idea: simulate each planet's next turns exactly, find the fewest ships to hold it and
the fewest to take a target (binary search), and land several fleets in the same turn.
"""
import math
import heapq  # noqa: F401  (the original imports it inside act)

def speed(n, R):
    if n <= R["fleet_nref"]:
        return R["fleet_vmax"]
    return max(R["fleet_vmin"], R["fleet_vmax"] * (R["fleet_nref"] / n) ** R["fleet_beta"])


def lane_turns(L, n, R):
    return max(1, math.ceil(L / speed(n, R) - 1e-9))


class Bot:
    DEFAULTS = dict(RES_FRAC=0.3, ATK_FRAC=0.0, KW=3.0, CW=5.0, NT=3, HOLDK=8, EMUL=2.0, WEAK=1, HH=6, H=40)

    def __init__(self, init, params=None):
        for k, v in self.DEFAULTS.items():
            setattr(self, k, (params or {}).get(k, v))
        self.me = init["player"]
        self.R = init["rules"]
        self.P = init["planets"]
        self.N = len(self.P)
        self.nb = [p["neighbors"] for p in self.P]
        self.L = {}
        for a, b, l in init["lanes"]:
            self.L[(a, b)] = l
            self.L[(b, a)] = l
        INF = 1e18
        N = self.N
        d = [[INF] * N for _ in range(N)]
        for i in range(N):
            d[i][i] = 0
        for (a, b), l in self.L.items():
            d[a][b] = l
        for k in range(N):
            dk = d[k]
            for i in range(N):
                dik = d[i][k]
                if dik >= INF:
                    continue
                di = d[i]
                for j in range(N):
                    v = dik + dk[j]
                    if v < di[j]:
                        di[j] = v
        self.d = d
        self.minf = self.R["min_fleet"]
        self.plans = []

    # simulate planet pid given arrivals list of (turn, owner, ships)
    def sim(self, pid, owner, ships, prog, arrivals, T, until):
        st = self.P[pid]
        dfn = st["defense"]; cap = st["cap"]; prod = st["prod"]
        by = {}
        for (u, o, n) in arrivals:
            by.setdefault(u, []).append((o, n))
        res = []
        for u in range(T, until + 1):
            if u in by:
                force = {}
                for o, n in by[u]:
                    force[o] = force.get(o, 0) + n
                own = ships + force.pop(owner, 0)
                sides = [(own * dfn, owner, own)] + [(n, o, n) for o, n in force.items()]
                sides.sort(key=lambda s: (-s[0], s[1]))
                e1 = sides[0][0]
                e2 = sides[1][0] if len(sides) > 1 else 0.0
                if len(sides) > 1 and abs(e1 - e2) < 1e-9:
                    ships = 0
                else:
                    w = sides[0][1]
                    if w == owner:
                        ships = int(math.floor((e1 - e2) / dfn + 1e-9))
                    else:
                        ships = int(round(e1 - e2)); owner = w; prog = 0.0
            if owner >= 0 and ships < cap:
                prog += prod
                b = int(prog)
                if b:
                    prog -= b
                    ships = min(cap, ships + b)
            if owner >= 0 and ships > cap:
                ships -= int(math.ceil(0.1 * (ships - cap) - 1e-9))
            res.append((owner, ships))
        return res

    def thr(self, t, a, T, owner, ships):
        if self.ATK_FRAC <= 0:
            return []
        en = 1 - self.me
        out = []
        for q in self.nb[t]:
            if owner[q] == en:
                n = int(ships[q] * self.ATK_FRAC)
                if n >= self.minf:
                    k = lane_turns(self.L[(q, t)], n, self.R)
                    out.append((max(a + 1, T - 1 + k), en, n))
        return out

    def act(self, msg):
        T = msg["turn"]
        me = self.me
        R = self.R
        pl = msg["planets"]
        owner = [p["owner"] for p in pl]
        ships = [p["ships"] for p in pl]
        prog = [p["progress"] for p in pl]
        arr = [[] for _ in range(self.N)]
        for f in msg["fleets"]:
            arr[f["dst"]].append((f["arrive_turn"], f["owner"], f["ships"]))
        enemy = 1 - me
        mine = [i for i in range(self.N) if owner[i] == me]
        orders = []
        keep = []
        pending = {}
        for (lt, s_, t_, n_) in self.plans:
            if lt < T or owner[s_] != me:
                continue
            if lt == T:
                n2 = min(n_, ships[s_])
                if n2 >= self.minf and owner[t_] != me:
                    orders.append([s_, t_, n2])
                    ships[s_] -= n2
                    arr[t_].append((T - 1 + lane_turns(self.L[(s_, t_)], n2, R), me, n2))
            else:
                keep.append((lt, s_, t_, n_))
                pending[s_] = pending.get(s_, 0) + n_
                arr[t_].append((lt - 1 + lane_turns(self.L[(s_, t_)], n_, R), me, n_))
        self.plans = keep
        avail = {}
        reserve = {}
        weak = set()
        # ---- defence: how many ships must stay
        for p in mine:
            lo, hi = 0, ships[p]
            # potential threat from adjacent enemy planets
            extra = []
            for q in self.nb[p]:
                if owner[q] == enemy and ships[q] >= self.minf:
                    n = int(ships[q] * self.RES_FRAC)
                    if n >= self.minf:
                        k = lane_turns(self.L[(q, p)], n, R)
                        extra.append((T + k, enemy, n))
            def ok(keep, ex):
                r = self.sim(p, me, keep, prog[p], arr[p] + ex, T, T + self.H)
                return all(o == me for o, s in r)
            if not ok(ships[p], []):
                reserve[p] = ships[p]
                avail[p] = 0
                continue
            ex = extra if ok(ships[p], extra) else []
            if extra and not ex:
                weak.add(p)
            while lo < hi:
                m = (lo + hi) // 2
                if ok(m, ex):
                    hi = m
                else:
                    lo = m + 1
            reserve[p] = lo
            avail[p] = max(0, ships[p] - lo - pending.get(p, 0))
        # threatened planets -> reinforce
        for p in mine:
            if reserve[p] >= ships[p]:
                r = self.sim(p, me, ships[p], prog[p], arr[p], T, T + self.H)
                fall = None
                for idx, (o, s) in enumerate(r):
                    if o != me:
                        fall = T + idx; break
                if fall is None:
                    continue
                for q in self.nb[p]:
                    if owner[q] != me or avail.get(q, 0) < self.minf:
                        continue
                    n = avail[q]
                    k = lane_turns(self.L[(q, p)], n, R)
                    if T - 1 + k <= fall:
                        # send minimal amount
                        lo, hi = self.minf, n
                        def saved(x):
                            rr = self.sim(p, me, ships[p], prog[p], arr[p] + [(T - 1 + lane_turns(self.L[(q, p)], x, R), me, x)], T, T + self.H)
                            return all(o == me for o, s in rr)
                        if not saved(n):
                            continue
                        while lo < hi:
                            m = (lo + hi) // 2
                            if saved(m):
                                hi = m
                            else:
                                lo = m + 1
                        orders.append([q, p, lo])
                        avail[q] -= lo
                        arr[p].append((T - 1 + lane_turns(self.L[(q, p)], lo, R), me, lo))
                        break
        # ---- attacks
        used_target = set()
        while len(orders) < 12:
            best = None
            for t in range(self.N):
                if owner[t] == me or t in used_target:
                    continue
                srcs = [q for q in self.nb[t] if owner[q] == me and avail.get(q, 0) >= self.minf]
                if not srcs:
                    continue
                r0 = self.sim(t, owner[t], ships[t], prog[t], arr[t], T, T + 25)
                if r0[-1][0] == me:
                    continue
                st = self.P[t]
                val = st["prod"] * (self.EMUL if owner[t] == enemy else 1.0)
                # single source
                for s in srcs:
                    n = avail[s]
                    def cap_ok(x):
                        k = lane_turns(self.L[(s, t)], x, R)
                        a = T - 1 + k
                        r = self.sim(t, owner[t], ships[t], prog[t], arr[t] + [(a, me, x)] + self.thr(t, a, T, owner, ships), T, a + self.HH)
                        return all(o == me for o, sh in r[a - T:])
                    if not cap_ok(n):
                        continue
                    lo, hi = self.minf, n
                    while lo < hi:
                        m = (lo + hi) // 2
                        if cap_ok(m):
                            hi = m
                        else:
                            lo = m + 1
                    k = lane_turns(self.L[(s, t)], lo, R)
                    sc = val / (lo + self.KW * k + self.CW)
                    if best is None or sc > best[0]:
                        best = (sc, t, [(s, lo)])
                # multi source, synchronised arrival (smallest prefix by travel time)
                if len(srcs) > 1:
                    ks = sorted(((s, avail[s], lane_turns(self.L[(s, t)], avail[s], R)) for s in srcs), key=lambda e: e[2])
                    for m in range(2, len(ks) + 1):
                        sub = ks[:m]
                        K = max(k for _, _, k in sub)
                        if K > 8:
                            break
                        fl = [(T - 1 + K, me, n) for _, n, _ in sub]
                        amax = T - 1 + K
                        r = self.sim(t, owner[t], ships[t], prog[t], arr[t] + fl + self.thr(t, amax, T, owner, ships), T, amax + self.HH)
                        if all(o == me for o, sh in r[amax - T:]):
                            tot = sum(n for _, n, _ in sub)
                            sc = val / (tot + self.KW * K + self.CW) * 0.85
                            if best is None or sc > best[0]:
                                best = (sc, t, [(s, n, K - k) for s, n, k in sub])
                            break
            if best is None:
                break
            _, t, plan = best
            used_target.add(t)
            for e in plan:
                s, n = e[0], e[1]
                dl = e[2] if len(e) > 2 else 0
                k = lane_turns(self.L[(s, t)], n, R)
                if dl > 0:
                    self.plans.append((T + dl, s, t, n))
                    avail[s] -= n
                    arr[t].append((T + dl - 1 + k, me, n))
                    continue
                if len(orders) >= 12:
                    break
                orders.append([s, t, n])
                avail[s] -= n
                arr[t].append((T - 1 + k, me, n))
        # ---- logistics: choose staging targets and route surplus there
        mineset = set(mine)
        # dijkstra distance over my planets from each candidate stage
        cand = []
        hold = set()
        for t in range(self.N):
            if owner[t] == me:
                continue
            stages = [q for q in self.nb[t] if owner[q] == me]
            if not stages:
                continue
            r0 = self.sim(t, owner[t], ships[t], prog[t], arr[t], T, T + 20)
            if r0[-1][0] == me:
                continue
            st = self.P[t]
            o2, s2 = r0[min(len(r0) - 1, 8)]
            need = s2 * st["defense"] + 2
            val = st["prod"] * (self.EMUL if owner[t] == enemy else 1.0)
            # total my ships nearby
            for q in stages:
                cand.append((val / (need + 3.0 * self.d[q][t] / 4.0 + 10), t, q))
                if need <= avail.get(q, 0) + self.HOLDK * self.P[q]["prod"]:
                    hold.add(q)
        cand.sort(reverse=True)
        if cand:
            stage_set = []
            seen = set()
            for sc, t, q in cand:
                if t in seen:
                    continue
                seen.add(t)
                stage_set.extend(x for x in self.nb[t] if owner[x] == me)
                if len(seen) >= self.NT:
                    break
            if self.WEAK:
                stage_set.extend(weak)
            import heapq
            dist = {q: 0.0 for q in stage_set}
            h = [(0.0, q) for q in stage_set]
            nxt = {}
            while h:
                dd, u = heapq.heappop(h)
                if dd > dist.get(u, 1e18):
                    continue
                for v in self.nb[u]:
                    if v not in mineset:
                        continue
                    nd = dd + self.L[(u, v)]
                    if nd < dist.get(v, 1e18):
                        dist[v] = nd
                        nxt[v] = u
                        heapq.heappush(h, (nd, v))
            for p in mine:
                if len(orders) >= 12:
                    break
                a = avail.get(p, 0)
                if a < self.minf or p in stage_set or p in hold or p not in nxt:
                    continue
                orders.append([p, nxt[p], a])
                avail[p] -= a
        return orders[:12]




class Policy:
    def __init__(self, init, params=None):
        self.bot = Bot(init, params)

    def act(self, obs):
        return self.bot.act(obs)
