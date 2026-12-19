"""Hexagon map geometry and deterministic, symmetric map generation.

Coordinates are axial (q, r). The six neighbours of (q, r) are
(q+1,r) (q+1,r-1) (q,r-1) (q-1,r) (q-1,r+1) (q,r+1).
Distance between two cells = (|dq| + |dr| + |dq+dr|) / 2.
The map is a hexagon of radius R centred on (0, 0).
"""

import random
from collections import deque

DIRS = ((1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1))

PLAIN, ENERGY, MOUNTAIN = 0, 1, 2
KIND_NAMES = {PLAIN: "plain", ENERGY: "energy", MOUNTAIN: "mountain"}


def hex_dist(q1, r1, q2, r2):
    dq, dr = q1 - q2, r1 - r2
    return (abs(dq) + abs(dr) + abs(dq + dr)) // 2


def ring_of(q, r):
    """Distance from the centre."""
    return (abs(q) + abs(r) + abs(q + r)) // 2


# Symmetry groups. Each transform maps (q, r) -> (q', r').
_POINT = [lambda q, r: (q, r), lambda q, r: (-q, -r)]
# Klein four-group: identity, point reflection, mirror (swap two cube coords), mirror o point.
_KLEIN = [lambda q, r: (q, r), lambda q, r: (r, q), lambda q, r: (-q, -r), lambda q, r: (-r, -q)]
SYMMETRIES = {"point": _POINT, "klein": _KLEIN}


class HexMap:
    """Static map: geometry, terrain and spawns. Never changes during a game."""

    def __init__(self, radius, kinds, spawns, garrison):
        self.radius = radius
        self.coords = []
        self.index = {}
        for q in range(-radius, radius + 1):
            for r in range(max(-radius, -q - radius), min(radius, -q + radius) + 1):
                self.index[(q, r)] = len(self.coords)
                self.coords.append((q, r))
        n = len(self.coords)
        self.ring = [ring_of(q, r) for q, r in self.coords]
        self.nbrs = []
        for q, r in self.coords:
            self.nbrs.append([self.index[(q + dq, r + dr)] for dq, dr in DIRS
                              if (q + dq, r + dr) in self.index])
        self.kinds = list(kinds) if kinds is not None else [PLAIN] * n
        self.spawns = list(spawns)
        self.garrison = list(garrison) if garrison is not None else [0] * n

    def __len__(self):
        return len(self.coords)

    def within(self, i, d):
        """Cell ids within distance d of cell i (including i), in id order."""
        q0, r0 = self.coords[i]
        out = []
        for dq in range(-d, d + 1):
            for dr in range(max(-d, -dq - d), min(d, -dq + d) + 1):
                j = self.index.get((q0 + dq, r0 + dr))
                if j is not None:
                    out.append(j)
        out.sort()
        return out

    def to_json(self):
        """Terrain description sent to bots and written to replays."""
        return {
            "radius": self.radius,
            "mountains": [list(self.coords[i]) for i in range(len(self)) if self.kinds[i] == MOUNTAIN],
            "energy": [list(self.coords[i]) for i in range(len(self)) if self.kinds[i] == ENERGY],
            "spawns": [list(self.coords[i]) for i in self.spawns],
        }


def _orbit(group, q, r):
    seen = []
    for f in group:
        c = f(q, r)
        if c not in seen:
            seen.append(c)
    return seen


def _ridges(cfg, rng, coords, idx, kinds, protected, group, place, target):
    """Long connected mountain ranges with passes.

    Each range walks mostly straight (it may bend by 60 degrees at a time but keeps a main
    heading), is one or two cells thick, and leaves a pass of `ridge_pass_width` cells
    every `ridge_pass_every` cells. Ranges are added until the mountain share reaches the
    target, so the total amount of mountain stays the same as with scattered walks."""
    R = cfg["radius"]
    every = cfg.get("ridge_pass_every", 7)
    width = cfg.get("ridge_pass_width", 2)
    lo, hi = cfg.get("ridge_length", (0.6, 1.1))

    def ok(c):
        return all(cc in idx and idx[cc] not in protected for cc in _orbit(group, *c))

    def count():
        return sum(1 for k in kinds if k == MOUNTAIN)

    def prune(min_size):
        """Turn mountain fragments smaller than min_size cells back into plain."""
        seen = set()
        for c in coords:
            if kinds[idx[c]] != MOUNTAIN or c in seen:
                continue
            comp, stack = [c], [c]
            seen.add(c)
            while stack:
                x = stack.pop()
                for dq, dr in DIRS:
                    y = (x[0] + dq, x[1] + dr)
                    if y in idx and y not in seen and kinds[idx[y]] == MOUNTAIN:
                        seen.add(y)
                        comp.append(y)
                        stack.append(y)
            if len(comp) < min_size:
                for x in comp:
                    kinds[idx[x]] = PLAIN

    tries = 0
    for _round in range(4):
        _add_ranges(cfg, rng, coords, idx, kinds, group, place, target, count, ok, every, width, lo, hi)
        prune(cfg.get("ridge_min_piece", 3))
        if count() >= 0.95 * target:
            break


def _add_ranges(cfg, rng, coords, idx, kinds, group, place, target, count, ok, every, width, lo, hi):
    R = cfg["radius"]
    gap = cfg.get("ridge_gap", 2)

    def clear(c, own):
        """No mountain of another range within `gap` cells of c or its mirror images,
        so ranges stay apart and the corridors between them stay open."""
        for o in _orbit(group, *c):
            for dq in range(-gap, gap + 1):
                for dr in range(max(-gap, -dq - gap), min(gap, -dq + gap) + 1):
                    x = (o[0] + dq, o[1] + dr)
                    if x in idx and kinds[idx[x]] == MOUNTAIN and x not in own:
                        return False
        return True

    tries = 0
    while count() < target and tries < 400:
        tries += 1
        c = rng.choice(coords)
        if ring_of(*c) > R - 2 or not ok(c):
            continue
        base = rng.randrange(6)
        heading = base
        side = rng.choice((1, -1))           # thick side of the range
        length = max(4, int(rng.uniform(lo, hi) * R))
        phase = rng.randrange(every + width)  # where along the range the first pass falls
        own = set()
        if not clear(c, own):
            continue
        for step in range(length):
            if not clear(c, own):
                break                        # would run into another range: end here
            k = (step + phase) % (every + width)
            if k < every and ok(c):          # k >= every: leave the pass open
                place(c, MOUNTAIN)
                own.update(_orbit(group, *c))
                if rng.random() < cfg.get("ridge_thick", 0.5):
                    dq, dr = DIRS[(heading + side) % 6]
                    t = (c[0] + dq, c[1] + dr)
                    if ok(t) and clear(t, own):
                        place(t, MOUNTAIN)
                        own.update(_orbit(group, *t))
            if count() >= target:
                break
            r = rng.random()
            if r < 0.2:
                heading = (base + rng.choice((1, -1))) % 6   # bend, but stay near the main heading
            elif r < 0.5:
                heading = base
            dq, dr = DIRS[heading]
            nc = (c[0] + dq, c[1] + dr)
            if nc not in idx:
                break
            c = nc


def _disjoint_paths(cells, src, snk, cap):
    """Number of paths from any cell of src to any cell of snk that share no cell, moving
    only through `cells` (counting stops at cap). Max flow with capacity 1 per cell."""
    order = sorted(cells)
    ix = {c: i for i, c in enumerate(order)}
    n = len(order)
    S, T = 2 * n, 2 * n + 1
    g = [dict() for _ in range(2 * n + 2)]

    def add(u, v):
        g[u][v] = g[u].get(v, 0) + 1
        g[v].setdefault(u, 0)

    for c in order:
        i = ix[c]
        add(2 * i, 2 * i + 1)                      # entering a cell uses its one unit
        for dq, dr in DIRS:
            j = ix.get((c[0] + dq, c[1] + dr))
            if j is not None:
                add(2 * i + 1, 2 * j)
    for c in sorted(src):
        add(S, 2 * ix[c])
    for c in sorted(snk):
        add(2 * ix[c] + 1, T)
    flow = 0
    while flow < cap:
        prev = [-1] * (2 * n + 2)
        prev[S] = S
        q = deque([S])
        while q and prev[T] < 0:
            u = q.popleft()
            for v, r in g[u].items():
                if r > 0 and prev[v] < 0:
                    prev[v] = u
                    q.append(v)
        if prev[T] < 0:
            break
        v = T
        while v != S:
            u = prev[v]
            g[u][v] -= 1
            g[v][u] += 1
            v = u
        flow += 1
    return flow


def openness(hmap, min_radius, cap=10, margin=2):
    """Smallest number of cell-disjoint paths between two neighbouring spawns' areas, over
    every radius the map collapses to (radius .. min_radius).

    A spawn's area = open cells at least `margin` closer to that spawn than to any other.
    Neighbouring spawns: in 1v1 the two spawns; with more players, each spawn and its
    nearest spawns (paths between opposite players run through the others anyway)."""
    sp = [hmap.coords[s] for s in hmap.spawns]
    pairs = []
    for a in range(len(sp)):
        d = [hex_dist(*sp[a], *sp[b]) for b in range(len(sp))]
        near = min(d[b] for b in range(len(sp)) if b != a)
        pairs += [(a, b) for b in range(a + 1, len(sp)) if d[b] <= near + 1]
    worst = cap
    for r in range(hmap.radius, min_radius - 1, -1):
        cells = {c for i, c in enumerate(hmap.coords) if hmap.kinds[i] != MOUNTAIN and hmap.ring[i] <= r}
        area = [{c for c in cells if all(hex_dist(*c, *sp[k]) + margin <= hex_dist(*c, *o)
                                        for j, o in enumerate(sp) if j != k)} for k in range(len(sp))]
        for a, b in pairs:
            if area[a] and area[b]:
                worst = min(worst, _disjoint_paths(cells, area[a], area[b], worst))
                if worst == 0:
                    return 0
    return worst


def generate_map(cfg, seed):
    """Build the map for (mode, seed). Same inputs always give the same map."""
    R = cfg["radius"]
    n_players = cfg["players"]
    group = SYMMETRIES[cfg["symmetry"]]
    rng = random.Random(f"neonhive/{cfg['mode']}/{R}/{seed}")
    base = HexMap(R, None, [], None)
    coords = base.coords
    idx = base.index

    for _attempt in range(200):
        # 1. Spawns: one orbit of exactly n_players cells on a mid ring.
        lo, hi = cfg["spawn_ring"]
        cand = [c for c in coords if round(lo * R) <= ring_of(*c) <= round(hi * R)]
        cand = [c for c in cand if len(_orbit(group, *c)) == n_players]
        scored = []
        for c in cand:
            orb = _orbit(group, *c)
            md = min(hex_dist(*a, *b) for k, a in enumerate(orb) for b in orb[k + 1:])
            scored.append((md, c))
        best = max(s for s, _ in scored)
        pool = sorted(c for s, c in scored if s >= best - 2)
        p0 = rng.choice(pool)
        # Seat order: orbit in group order, so seat k gets transform k of p0.
        spawn_coords = [f(*p0) for f in group][:n_players]
        spawn_ids = [idx[c] for c in spawn_coords]

        kinds = [PLAIN] * len(coords)
        garrison = [0] * len(coords)
        protected = set()
        for s in spawn_ids:
            protected.update(base.within(s, 2))
        protected.add(idx[(0, 0)])

        def place(c, kind):
            for cc in _orbit(group, *c):
                kinds[idx[cc]] = kind

        # 2. Mountains, mirrored by the symmetry group.
        target = int(cfg["mountain_density"] * len(coords))
        guard = 0
        if cfg.get("mountain_style", "scatter") == "ridges":
            # No mountain on the line halfway between two spawns: a range running along it
            # would wall one side off from the other.
            band = set()
            for c in coords:
                d = sorted(hex_dist(*c, *coords[sp]) for sp in spawn_ids)
                if d[1] - d[0] <= cfg.get("ridge_band", 1):
                    band.add(idx[c])
            _ridges(cfg, rng, coords, idx, kinds, protected | band, group, place, target)
            guard = 10_000      # skip the scattered walks below
        while sum(1 for k in kinds if k == MOUNTAIN) < target and guard < 10_000:
            guard += 1
            c = rng.choice(coords)
            length = rng.randint(2, 6)
            for _ in range(length):
                if idx[c] not in protected and all(idx[cc] not in protected for cc in _orbit(group, *c)):
                    place(c, MOUNTAIN)
                dq, dr = rng.choice(DIRS)
                nc = (c[0] + dq, c[1] + dr)
                if nc in idx:
                    c = nc

        # 3. Energy cells: centre plus a few symmetric orbits, spread apart.
        kinds[idx[(0, 0)]] = ENERGY
        garrison[idx[(0, 0)]] = cfg["center_garrison"]
        energy_target = max(1, int(cfg["energy_density"] * len(coords)))
        energy_cells = [(0, 0)]
        tries = 0
        while len(energy_cells) < energy_target and tries < 5000:
            tries += 1
            c = rng.choice(coords)
            if kinds[idx[c]] != PLAIN or ring_of(*c) >= R - 1:
                continue
            orb = _orbit(group, *c)
            if any(hex_dist(*o, *coords[s]) < 3 for o in orb for s in spawn_ids):
                continue
            if any(hex_dist(*o, *e) < 4 for o in orb for e in energy_cells):
                continue
            if any(hex_dist(*a, *b) < 4 for k, a in enumerate(orb) for b in orb[k + 1:]):
                continue
            for o in orb:
                kinds[idx[o]] = ENERGY
                garrison[idx[o]] = cfg["energy_garrison"]
                energy_cells.append(o)

        # 4. Connectivity: cells unreachable from spawn 0 become mountains.
        seen = {spawn_ids[0]}
        dq_ = deque([spawn_ids[0]])
        while dq_:
            i = dq_.popleft()
            for j in base.nbrs[i]:
                if j not in seen and kinds[j] != MOUNTAIN:
                    seen.add(j)
                    dq_.append(j)
        if not all(s in seen for s in spawn_ids) or idx[(0, 0)] not in seen:
            continue
        for i in range(len(coords)):
            if i not in seen and kinds[i] != MOUNTAIN:
                kinds[i] = MOUNTAIN
                garrison[i] = 0
        # 5. Reject maps where filling enclosed pockets made too much of the map mountain.
        if sum(1 for k in kinds if k == MOUNTAIN) > cfg.get("max_mountain_share", 1.0) * len(coords):
            continue
        hmap = HexMap(R, kinds, spawn_ids, garrison)
        # 6. Openness: at every size the map shrinks to, neighbouring spawns' areas must be
        #    joined by at least `min_open_paths` paths that share no cell.
        need = cfg.get("min_open_paths", 0)
        if need and openness(hmap, cfg["min_radius"], cap=need) < need:
            continue
        return hmap
    raise RuntimeError("map generation failed")
