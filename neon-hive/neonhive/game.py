"""Core rules of Neon Hive. Pure and deterministic: no clocks, no randomness.

One turn, in order:
  1. Read every player's orders (simultaneous). Invalid orders are dropped,
     over-sized orders are clamped to the troops left in the source cell.
  2. All moving troops leave their source cells at once.
  3. Edge clashes: if two different players move troops along the same edge in
     opposite directions, the two groups fight there first (bigger survives
     with floor(sqrt(a^2 - b^2)), equal groups both die).
  4. Cell battles: at every cell that received troops, the owner's remaining
     troops plus the owner's arrivals defend; every other player's arrivals
     attack; a neutral garrison defends for the neutral side. The largest force
     wins and keeps floor(sqrt(largest^2 - second^2)) (square law). On a tie
     for the largest force the cell stays with its owner (a neutral cell stays
     neutral) and its troops become 0.
  5. Production: every owned plain cell +1, every owned energy cell +3.
  6. Collapse: on turns that are multiples of collapse_interval the outermost
     remaining ring becomes void; troops and ownership there are lost.
  7. A player that owns no cell is eliminated.
  8. Knockout (duel only, ko_ratio set): from turn ko_from_turn on, if one
     player's score is at least ko_ratio times the other's, that player wins at once.
The whole board is visible to every player (no fog of war).
"""

from math import isqrt

from .hexmap import ENERGY, MOUNTAIN, KIND_NAMES

NEUTRAL = -1


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def square_law(big, small):
    """Troops the winner keeps when `big` beats `small` (big > small >= 0)."""
    return isqrt(big * big - small * small)


class Game:
    def __init__(self, hmap, cfg):
        self.map = hmap
        self.cfg = cfg
        self.n_players = cfg["players"]
        n = len(hmap)
        self.owner = [NEUTRAL] * n
        self.troops = list(hmap.garrison)
        self.void = [False] * n
        self.radius = hmap.radius
        self.turn = 0                      # number of turns already resolved
        self.alive = [True] * self.n_players
        self.eliminated_at = [None] * self.n_players
        self.ko_winner = None
        for p, s in enumerate(hmap.spawns):
            self.owner[s] = p
            self.troops[s] = cfg["start_troops"]
        self.passable = [k != MOUNTAIN for k in hmap.kinds]

    # ------------------------------------------------------------------ info
    def next_collapse_turn(self):
        k = self.cfg["collapse_interval"]
        if self.radius <= self.cfg["min_radius"]:
            return None
        nxt = (self.turn // k + 1) * k
        return nxt if nxt <= self.cfg["max_turns"] else None

    def player_stats(self):
        cells = [0] * self.n_players
        troops = [0] * self.n_players
        for i, o in enumerate(self.owner):
            if o >= 0:
                cells[o] += 1
                troops[o] += self.troops[i]
        return cells, troops

    def scores(self):
        cells, troops = self.player_stats()
        return [cells[p] + troops[p] for p in range(self.n_players)]

    def is_over(self):
        if self.ko_winner is not None or self.turn >= self.cfg["max_turns"]:
            return True
        return sum(self.alive) <= 1

    # --------------------------------------------------------------- messages
    def init_message(self, p):
        c = self.cfg
        return {
            "type": "init",
            "engine_version": c.get("engine_version", ""),
            "mode": c["mode"],
            "player": p,
            "num_players": self.n_players,
            "map": self.map.to_json(),
            "rules": {k: c.get(k) for k in (
                "max_turns", "collapse_interval", "min_radius", "ko_ratio", "ko_from_turn",
                "plain_production", "energy_production", "energy_garrison",
                "center_garrison", "start_troops", "time_limit_ms", "time_bank_ms",
                "max_orders")},
        }

    def observation(self, p):
        """What player p sees at the start of the next turn: the whole board."""
        q = self.map.coords
        return {
            "type": "turn",
            "turn": self.turn + 1,
            "player": p,
            "radius": self.radius,
            "next_collapse_turn": self.next_collapse_turn(),
            "cells": [[q[i][0], q[i][1], self.owner[i], self.troops[i]]
                      for i in range(len(q)) if self.passable[i] and not self.void[i]],
        }

    # ----------------------------------------------------------------- orders
    def parse_orders(self, p, raw):
        """Turn a bot's raw order list into [(src, dst, count)]; returns (moves, n_invalid)."""
        moves = []
        invalid = 0
        if not isinstance(raw, list):
            return moves, (0 if raw is None else 1)
        idx = self.map.index
        avail = {}
        for o in raw[: self.cfg["max_orders"]]:
            try:
                if not (isinstance(o, list) and len(o) == 5 and all(_is_int(x) for x in o)):
                    invalid += 1
                    continue
                fq, fr, tq, tr, cnt = o
                src, dst = idx.get((fq, fr)), idx.get((tq, tr))
                if (src is None or dst is None or cnt < 1 or self.owner[src] != p or self.void[dst]
                        or not self.passable[dst] or dst not in self.map.nbrs[src]):
                    invalid += 1
                    continue
            except Exception:
                invalid += 1
                continue
            left = avail.get(src, self.troops[src])
            c = min(cnt, left)
            if c <= 0:
                continue           # source already emptied by earlier orders: silently skipped
            avail[src] = left - c
            moves.append((src, dst, c))
        invalid += max(0, len(raw) - self.cfg["max_orders"])
        return moves, invalid

    # ------------------------------------------------------------------- step
    def step(self, orders):
        """orders: list (one entry per player) of raw order lists or None.

        Returns a frame dict describing what happened (used for replays).
        """
        assert not self.is_over()
        coords = self.map.coords
        before_owner = list(self.owner)
        before_troops = list(self.troops)

        flow = {}          # (src, dst) -> troops, merged per edge
        executed = [[] for _ in range(self.n_players)]
        invalid = [0] * self.n_players
        for p in range(self.n_players):
            if not self.alive[p]:
                continue
            moves, bad = self.parse_orders(p, orders[p] if p < len(orders) else None)
            invalid[p] = bad
            for src, dst, c in moves:
                flow[(src, dst)] = flow.get((src, dst), 0) + c
                executed[p].append([*coords[src], *coords[dst], c])

        # 2. departures
        for (src, _dst), c in flow.items():
            self.troops[src] -= c

        # 3. edge clashes
        clashes = []
        for (src, dst) in sorted(flow):
            if src < dst and (dst, src) in flow and before_owner[src] != before_owner[dst]:
                a, b = flow[(src, dst)], flow[(dst, src)]
                if a > b:
                    flow[(src, dst)], flow[(dst, src)] = square_law(a, b), 0
                elif b > a:
                    flow[(src, dst)], flow[(dst, src)] = 0, square_law(b, a)
                else:
                    flow[(src, dst)] = flow[(dst, src)] = 0
                clashes.append([*coords[src], *coords[dst], a, b])

        # 4. arrivals and battles
        arrivals = {}
        for (src, dst), c in sorted(flow.items()):
            if c > 0:
                p = before_owner[src]
                arrivals.setdefault(dst, {})
                arrivals[dst][p] = arrivals[dst].get(p, 0) + c
        fights = []
        for cell in sorted(arrivals):
            forces = dict(arrivals[cell])
            o = self.owner[cell]
            stay = self.troops[cell]
            if o >= 0:
                forces[o] = forces.get(o, 0) + stay
            elif stay > 0:
                forces[NEUTRAL] = forces.get(NEUTRAL, 0) + stay
            if len(forces) == 1:
                (side, amount), = forces.items()
                self.owner[cell] = side
                self.troops[cell] = amount
                continue
            ranked = sorted(forces.items(), key=lambda kv: (-kv[1], kv[0]))
            (s1, f1), (s2, f2) = ranked[0], ranked[1]
            if sum(1 for _, f in ranked if f > 0) >= 2:
                fights.append([*coords[cell], *[[s, f] for s, f in ranked]])
            if f1 > f2:
                self.owner[cell] = s1
                self.troops[cell] = square_law(f1, f2)
            else:
                self.troops[cell] = 0      # tie: the cell stays with its owner (or neutral)

        # 5. production
        pp, ep = self.cfg["plain_production"], self.cfg["energy_production"]
        kinds = self.map.kinds
        for i, o in enumerate(self.owner):
            if o >= 0:
                self.troops[i] += ep if kinds[i] == ENERGY else pp

        self.turn += 1

        # 6. collapse
        collapsed_ring = None
        k = self.cfg["collapse_interval"]
        if self.turn % k == 0 and self.radius > self.cfg["min_radius"]:
            collapsed_ring = self.radius
            for i, rg in enumerate(self.map.ring):
                if rg == self.radius:
                    self.void[i] = True
                    self.owner[i] = NEUTRAL
                    self.troops[i] = 0
            self.radius -= 1

        # 7. elimination
        cells, troops = self.player_stats()
        newly_out = []
        for p in range(self.n_players):
            if self.alive[p] and cells[p] == 0:
                self.alive[p] = False
                self.eliminated_at[p] = self.turn
                newly_out.append(p)

        # 8. knockout (duel)
        ko = None
        ratio = self.cfg.get("ko_ratio")
        if (ratio and self.n_players == 2 and all(self.alive)
                and self.turn >= (self.cfg.get("ko_from_turn") or 0)):
            sc = [cells[p] + troops[p] for p in range(2)]
            for p in range(2):
                if sc[p] >= ratio * sc[1 - p]:
                    ko = self.ko_winner = p

        changes = []
        for i in range(len(coords)):
            if self.owner[i] != before_owner[i] or self.troops[i] != before_troops[i]:
                changes.append([*coords[i], self.owner[i], self.troops[i]])
        return {
            "turn": self.turn,
            "orders": executed,
            "invalid_orders": invalid,
            "clashes": clashes,
            "fights": fights,
            "collapsed_ring": collapsed_ring,
            "eliminated": newly_out,
            "knockout": ko,
            "changes": changes,
            "stats": [[cells[p], troops[p]] for p in range(self.n_players)],
        }

    # ----------------------------------------------------------------- result
    def result(self):
        """Final ranking. A knockout winner ranks first. Otherwise survivors rank
        by score (cells + troops); eliminated players rank below them, later
        elimination ranks higher."""
        sc = self.scores()
        cells, troops = self.player_stats()
        keys = []
        for p in range(self.n_players):
            if self.ko_winner is not None:
                keys.append((1, 1 if p == self.ko_winner else 0))
            elif self.alive[p]:
                keys.append((1, sc[p]))
            else:
                keys.append((0, self.eliminated_at[p]))
        ranks = [1 + sum(1 for q in range(self.n_players) if keys[q] > keys[p])
                 for p in range(self.n_players)]
        winners = [p for p in range(self.n_players) if ranks[p] == 1]
        if self.ko_winner is not None:
            end = "knockout"
        elif sum(self.alive) <= 1:
            end = "elimination"
        else:
            end = "turn_limit"
        return {
            "turns": self.turn,
            "ranks": ranks,
            "winner": winners[0] if len(winners) == 1 else None,
            "draw": len(winners) > 1,
            "end": end,
            "scores": sc,
            "cells": cells,
            "troops": troops,
            "alive": list(self.alive),
            "eliminated_at": list(self.eliminated_at),
        }


def kind_name(k):
    return KIND_NAMES[k]
