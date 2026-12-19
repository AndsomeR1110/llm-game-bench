"""Map generation, rules v3: fixed planets joined by hyperlanes, rotationally symmetric.

With `symmetry` S (2 for duel, 4 for ffa) one sector of planets is drawn and copied S
times, rotated by 360/S degrees; lanes are added and removed in whole rotation classes, so
every seat sees exactly the same map. Planet id c * per + j is the c-th copy of sector
planet j (per = planets per sector); home of player c is c * per.

Lanes: candidate lanes up to lane_max long are added shortest first (with a little random
jitter) when they cross no lane already there, pass clear of other planets and keep every
degree at most degree[1]. That gives a planar mesh. Lanes are then removed at random while
every planet keeps at least degree[0] lanes (homes home_degree), the map stays connected and
any two homes keep home_paths paths with no planet in common, until the mean degree falls
into avg_degree. Fortresses are placed preferably on chokepoints (high betweenness).
"""

import math
import random

from .config import KINDS


def _rng(cfg, seed):
    return random.Random(f"starfleet-v3-{cfg['mode']}-{int(seed)}")


def planet_stats(cfg, size, kind):
    si = cfg["sizes"].index(size)
    ki = KINDS.index(kind)
    return {
        "radius": cfg["planet_radius"][si],
        "prod": cfg["base_prod"][si] * cfg["kind_prod"][ki],
        "cap": int(round(cfg["cap"][si] * cfg["kind_cap"][ki])),
        "defense": cfg["kind_defense"][ki],
    }


def generate_map(cfg, seed):
    """Returns {"planets": [...], "lanes": [[a, b, length], ...], "homes": [...], "per_sector": per}."""
    for attempt in range(500):
        rng = _rng(cfg, seed) if attempt == 0 else random.Random(f"starfleet-v3-{cfg['mode']}-{int(seed)}-{attempt}")
        m = _try(cfg, rng)
        if m:
            return m
    raise RuntimeError("map generation failed")


# ----------------------------------------------------------------------------- geometry
def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def segments_cross(p1, p2, p3, p4):
    """Proper crossing of segments p1p2 and p3p4 (touching at a shared end does not count)."""
    for a in (p1, p2):
        for b in (p3, p4):
            if abs(a[0] - b[0]) < 1e-9 and abs(a[1] - b[1]) < 1e-9:
                return False
    d1, d2 = _cross(p3, p4, p1), _cross(p3, p4, p2)
    d3, d4 = _cross(p1, p2, p3), _cross(p1, p2, p4)
    return (d1 > 0) != (d2 > 0) and (d3 > 0) != (d4 > 0) and abs(d1) > 1e-9 and abs(d2) > 1e-9 \
        and abs(d3) > 1e-9 and abs(d4) > 1e-9


def point_seg_dist(p, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    L2 = vx * vx + vy * vy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / L2))
    return math.hypot(a[0] + t * vx - p[0], a[1] + t * vy - p[1])


# ----------------------------------------------------------------------------- graph checks
def connected(n, adj):
    seen = {0}
    st = [0]
    while st:
        u = st.pop()
        for v in adj[u]:
            if v not in seen:
                seen.add(v)
                st.append(v)
    return len(seen) == n


def disjoint_paths(n, adj, s, t, need):
    """Number of s-t paths with no inner planet in common (max flow with split nodes), capped at need."""
    # node v -> in = 2v, out = 2v+1; capacity 1 on in->out except s and t
    cap = {}
    nbr = [[] for _ in range(2 * n)]

    def add(u, v, c):
        if (u, v) not in cap:
            nbr[u].append(v)
            nbr[v].append(u)
            cap[(u, v)] = 0
            cap.setdefault((v, u), 0)
        cap[(u, v)] += c

    big = 10 ** 6
    for v in range(n):
        add(2 * v, 2 * v + 1, big if v in (s, t) else 1)
    for u in range(n):
        for v in adj[u]:
            add(2 * u + 1, 2 * v, 1)
    src, snk = 2 * s + 1, 2 * t
    flow = 0
    while flow < need:
        prev = {src: None}
        q = [src]
        for u in q:
            if u == snk:
                break
            for v in nbr[u]:
                if v not in prev and cap[(u, v)] > 0:
                    prev[v] = u
                    q.append(v)
        if snk not in prev:
            break
        v = snk
        while prev[v] is not None:
            u = prev[v]
            cap[(u, v)] -= 1
            cap[(v, u)] += 1
            v = u
        flow += 1
    return flow


def betweenness(n, adj, length):
    """Shortest-path betweenness (lane length as distance), Brandes' algorithm."""
    import heapq
    cb = [0.0] * n
    for s in range(n):
        S = []
        P = [[] for _ in range(n)]
        sigma = [0.0] * n
        sigma[s] = 1.0
        dist = [None] * n
        dist[s] = 0.0
        pq = [(0.0, s)]
        done = [False] * n
        while pq:
            d, v = heapq.heappop(pq)
            if done[v]:
                continue
            done[v] = True
            S.append(v)
            for w in adj[v]:
                nd = d + length[(min(v, w), max(v, w))]
                if dist[w] is None or nd < dist[w] - 1e-9:
                    dist[w] = nd
                    sigma[w] = sigma[v]
                    P[w] = [v]
                    heapq.heappush(pq, (nd, w))
                elif abs(nd - dist[w]) <= 1e-9:
                    sigma[w] += sigma[v]
                    P[w].append(v)
        delta = [0.0] * n
        while S:
            w = S.pop()
            for v in P[w]:
                delta[v] += sigma[v] / sigma[w] * (1 + delta[w])
            if w != s:
                cb[w] += delta[w]
    return cb


# ----------------------------------------------------------------------------- generator
def _try(cfg, rng):
    S = cfg["symmetry"]
    R = cfg["map_radius"]
    lo, hi = cfg["planets"]
    total = rng.choice([n for n in range(lo, hi + 1) if n % S == 0])
    per = total // S
    sector = 2 * math.pi / S
    sizes = cfg["sizes"]
    rad_of = lambda size: cfg["planet_radius"][sizes.index(size)]

    def rot(x, y, c):
        a = c * sector
        return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)

    placed = []  # (x, y, size) of sector 0
    pts = []     # every copy placed so far

    def ok(x, y):
        cps = [rot(x, y, c) for c in range(S)]
        for i in range(S):
            for j in range(i + 1, S):
                if math.dist(cps[i], cps[j]) < cfg["min_sep"]:
                    return None
        for p in pts:
            for q in cps:
                if math.dist(p, q) < cfg["min_sep"]:
                    return None
        return cps

    h = rng.uniform(*cfg["home_orbit"]) * R
    a = rng.uniform(0, 2 * math.pi)
    hx, hy = h * math.cos(a), h * math.sin(a)
    placed.append((hx, hy, cfg["home_size"]))
    pts.extend(rot(hx, hy, c) for c in range(S))
    tries = 0
    while len(placed) < per:
        tries += 1
        if tries > 5000:
            return None
        r = R * math.sqrt(rng.random())
        a = rng.uniform(0, 2 * math.pi)
        x, y = r * math.cos(a), r * math.sin(a)
        cps = ok(x, y)
        if cps is None:
            continue
        size = rng.choices(sizes, weights=cfg["size_weights"])[0]
        placed.append((x, y, size))
        pts.extend(cps)

    N = per * S
    pos = [None] * N
    size_of = [None] * N
    for c in range(S):
        for j, (x, y, size) in enumerate(placed):
            pos[c * per + j] = rot(x, y, c)
            size_of[c * per + j] = size
    rad = [rad_of(s) for s in size_of]

    def rid(i, c):
        return ((i // per + c) % S) * per + i % per

    # candidate lane classes, shortest (with jitter) first
    classes = {}
    for i in range(N):
        for j in range(i + 1, N):
            L = math.dist(pos[i], pos[j])
            if L > cfg["lane_max"]:
                continue
            if any(point_seg_dist(pos[k], pos[i], pos[j]) < rad[k] + cfg["lane_clear"]
                   for k in range(N) if k != i and k != j):
                continue
            key = frozenset(tuple(sorted((rid(i, c), rid(j, c)))) for c in range(S))
            classes[key] = L
    order = sorted(classes.items(), key=lambda kv: (kv[1] * rng.uniform(0.85, 1.15), sorted(kv[0])))
    lo_deg, hi_deg = cfg["degree"]
    deg = [0] * N
    edges = []      # list of (a, b)
    kept = []       # list of classes
    for cls, _L in order:
        add = list(cls)
        inc = [0] * N
        for (a, b) in add:
            inc[a] += 1
            inc[b] += 1
        if any(deg[v] + inc[v] > hi_deg for v in range(N)):
            continue
        bad = False
        for (a, b) in add:
            for (c, d) in edges:
                if segments_cross(pos[a], pos[b], pos[c], pos[d]):
                    bad = True
                    break
            if bad:
                break
        if not bad:
            for x in range(len(add)):
                for y in range(x + 1, len(add)):
                    (a, b), (c, d) = add[x], add[y]
                    if segments_cross(pos[a], pos[b], pos[c], pos[d]):
                        bad = True
        if bad:
            continue
        edges.extend(add)
        kept.append(cls)
        for v in range(N):
            deg[v] += inc[v]

    homes = [c * per for c in range(S)]

    def adj_of(es):
        adj = [set() for _ in range(N)]
        for (a, b) in es:
            adj[a].add(b)
            adj[b].add(a)
        return adj

    def valid(es):
        adj = adj_of(es)
        for v in range(N):
            need = cfg["home_degree"] if v in homes else lo_deg
            if len(adj[v]) < need:
                return False
        if not connected(N, adj):
            return False
        for h in homes[1:]:
            if disjoint_paths(N, adj, homes[0], h, cfg["home_paths"]) < cfg["home_paths"]:
                return False
        return True

    if not valid(edges):
        return None
    target = rng.uniform(*cfg["avg_degree"])
    removable = list(kept)
    rng.shuffle(removable)
    for cls in removable:
        if 2 * len(edges) / N <= target:
            break
        trial = [e for e in edges if e not in cls]
        if valid(trial):
            edges = trial
            kept.remove(cls)
    adj = adj_of(edges)
    length = {tuple(sorted(e)): math.dist(pos[e[0]], pos[e[1]]) for e in edges}

    # kinds: fortresses on chokepoints, docks at random, per sector planet (copies equal)
    cb = betweenness(N, adj, length)
    pool = list(range(1, per))
    n_fort = sum(1 for _ in pool if rng.random() < cfg["kind_weights"][2])
    n_dock = sum(1 for _ in pool if rng.random() < cfg["kind_weights"][1])
    kind = ["normal"] * per
    kind[0] = cfg["home_kind"]
    for _ in range(min(n_fort, len(pool))):
        w = [(cb[j] + 1.0) ** cfg["fortress_choke"] for j in pool]
        j = rng.choices(pool, weights=w)[0]
        kind[j] = "fortress"
        pool.remove(j)
    for _ in range(min(n_dock, len(pool))):
        j = rng.choice(pool)
        kind[j] = "dock"
        pool.remove(j)
    garrison = [None] + [int(round(cfg["neutral_garrison"][sizes.index(placed[j][2])] * cfg["neutral_scale"]
                                   * rng.uniform(0.6, 1.4))) for j in range(1, per)]

    planets = []
    for i in range(N):
        j = i % per
        c = i // per
        st = planet_stats(cfg, size_of[i], kind[j])
        planets.append({
            "id": i, "x": round(pos[i][0], 4), "y": round(pos[i][1], 4),
            "size": size_of[i], "kind": kind[j],
            "radius": st["radius"], "prod": st["prod"], "cap": st["cap"], "defense": st["defense"],
            "home_of": c if j == 0 else -1,
            "neighbors": sorted(adj[i]),
            "owner": c if j == 0 else -1,
            "ships": cfg["start_ships"] if j == 0 else garrison[j],
        })
    lanes = [[a, b, round(length[(a, b)], 4)] for (a, b) in sorted(length)]
    if cfg["players"] != S:
        raise ValueError("players must equal symmetry")
    return {"planets": planets, "lanes": lanes, "homes": homes, "per_sector": per}
