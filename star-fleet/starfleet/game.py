"""Star Fleet (星际舰队) rules engine, rules v3 (hyperlanes). Pure Python, no third-party
packages, deterministic.

Planets stand still and are joined by lanes. Turn T (T = 1, 2, ...) goes from time T-1 to T:
  1. orders: each [src, dst, ships] launches a fleet from an owned planet along the lane to
     the neighbouring planet dst (validated in order)
  2. fleets advance along their lanes
  3. lane battles: hostile fleets on the same lane heading opposite ways meet; earliest
     meeting first, both lose the smaller fleet's ships
  4. landings: per planet, defenders (garrison + owner's arriving ships) count x defense;
     the biggest side wins, keeps (biggest - second) (converted back to ships for defenders);
     a tie for the biggest side leaves the owner in place with 0 ships
  5. production on owned planets below their cap
  5b. over-cap decay: an owned planet holding more than decay_limit x cap ships loses
     ceil(decay_rate x the excess)
  6. elimination (no planet and no fleet), knockout (duel), turn limit
"""

import math

from .fleetmath import lane_turns, lane_meeting


class Game:
    def __init__(self, gmap, cfg):
        self.cfg = cfg
        self.n = cfg["players"]
        self.static = [{k: p[k] for k in ("id", "x", "y", "size", "kind", "radius",
                                          "prod", "cap", "defense", "home_of", "neighbors")}
                       for p in gmap["planets"]]
        self.lanes = [list(l) for l in gmap["lanes"]]
        self.lane_len = {}
        for a, b, L in self.lanes:
            self.lane_len[(a, b)] = L
            self.lane_len[(b, a)] = L
        self.np = len(self.static)
        self.owner = [p["owner"] for p in gmap["planets"]]
        self.ships = [p["ships"] for p in gmap["planets"]]
        self.progress = [0.0] * self.np
        self.homes = list(gmap["homes"])
        self.fleets = {}          # id -> dict
        self.next_fleet = 0
        self.turn = 0             # time: number of turns resolved
        self.alive = [True] * self.n
        self.elim_turn = [None] * self.n
        self.over = False
        self.end = None
        self.winner = None
        self.knockout = None
        self.score_history = []

    # ----- helpers -------------------------------------------------------------------
    @staticmethod
    def fleet_frac(f, t):
        """Share of its lane the fleet has covered at time t."""
        k = f["arrive"] - f["t0"]
        return min(1.0, max(0.0, (t - f["t0"]) / k))

    def fleet_xy(self, f, t):
        a = self.fleet_frac(f, t)
        s, d = self.static[f["src"]], self.static[f["dst"]]
        return s["x"] + (d["x"] - s["x"]) * a, s["y"] + (d["y"] - s["y"]) * a

    def production(self, p):
        return sum(self.static[i]["prod"] for i in range(self.np) if self.owner[i] == p)

    def ships_total(self, p):
        return (sum(self.ships[i] for i in range(self.np) if self.owner[i] == p)
                + sum(f["ships"] for f in self.fleets.values() if f["owner"] == p))

    def score(self, p):
        return self.ships_total(p) + self.cfg["prod_score"] * self.production(p)

    def stats(self):
        """Per player: [planets, ships, production]."""
        out = [[0, 0, 0.0] for _ in range(self.n)]
        for i in range(self.np):
            o = self.owner[i]
            if o >= 0:
                out[o][0] += 1
                out[o][1] += self.ships[i]
                out[o][2] += self.static[i]["prod"]
        for f in self.fleets.values():
            out[f["owner"]][1] += f["ships"]
        return out

    # ----- messages ------------------------------------------------------------------
    def rules(self):
        keys = ("players", "map_radius", "max_turns", "min_fleet", "max_orders", "fleet_vmax", "fleet_vmin",
                "fleet_nref", "fleet_beta", "prod_score", "ko_ratio", "ko_from_turn",
                "time_limit_ms", "time_bank_ms", "decay_limit", "decay_rate")
        return {k: self.cfg.get(k) for k in keys}

    def init_message(self, p):
        from .config import ENGINE_VERSION
        return {"type": "init", "engine_version": ENGINE_VERSION, "mode": self.cfg.get("mode"),
                "player": p, "players": self.n, "rules": self.rules(),
                "planets": self.static, "lanes": self.lanes, "homes": self.homes}

    def observation(self, p):
        t = self.turn
        planets = []
        for i in range(self.np):
            planets.append({"id": i, "owner": self.owner[i], "ships": self.ships[i],
                            "progress": self.progress[i]})
        fleets = []
        for fid in sorted(self.fleets):
            f = self.fleets[fid]
            x, y = self.fleet_xy(f, t)
            fleets.append({"id": fid, "owner": f["owner"], "ships": f["ships"], "src": f["src"],
                           "dst": f["dst"], "launch_turn": f["t0"] + 1, "arrive_turn": f["arrive"],
                           "frac": round(self.fleet_frac(f, t), 6), "x": round(x, 4), "y": round(y, 4)})
        return {"type": "turn", "turn": t + 1, "player": p, "planets": planets, "fleets": fleets,
                "alive": list(self.alive)}

    # ----- one turn ------------------------------------------------------------------
    def step(self, orders_per_player):
        cfg = self.cfg
        t = self.turn
        T = t + 1
        frame = {"turn": T, "launched": [], "invalid_orders": [0] * self.n, "battles": [],
                 "landings": [], "eliminated": [], "knockout": None}
        # 1. orders
        for p in range(self.n):
            orders = orders_per_player[p] if p < len(orders_per_player) else None
            if not self.alive[p] or not isinstance(orders, list):
                continue
            bad = max(0, len(orders) - cfg["max_orders"])
            for od in orders[:cfg["max_orders"]]:
                if not self._launch(p, od, t, frame):
                    bad += 1
            frame["invalid_orders"][p] = bad
        # 2-3. movement and lane battles
        ids = sorted(self.fleets)
        on_lane = {}
        for fid in ids:
            f = self.fleets[fid]
            on_lane.setdefault((min(f["src"], f["dst"]), max(f["src"], f["dst"])), []).append(fid)
        meets = []
        for (lo, hi), fl in on_lane.items():
            if len(fl) < 2:
                continue
            # position measured from planet lo, at time t and T
            pos = {}
            for fid in fl:
                f = self.fleets[fid]
                a0, a1 = self.fleet_frac(f, t), self.fleet_frac(f, T)
                pos[fid] = (a0, a1) if f["src"] == lo else (1 - a0, 1 - a1)
            for i in range(len(fl)):
                fa = self.fleets[fl[i]]
                for j in range(i + 1, len(fl)):
                    fb = self.fleets[fl[j]]
                    if fa["owner"] == fb["owner"] or fa["src"] == fb["src"]:
                        continue
                    up, down = (fl[i], fl[j]) if fa["src"] == lo else (fl[j], fl[i])
                    s_ = lane_meeting(*pos[up], *pos[down])
                    if s_ is not None:
                        meets.append((s_, min(up, down), max(up, down), lo, hi, pos[up][0] + s_ * (pos[up][1] - pos[up][0])))
        meets.sort()
        for s_, a, b, lo, hi, at in meets:
            fa, fb = self.fleets[a], self.fleets[b]
            if fa["ships"] <= 0 or fb["ships"] <= 0:
                continue
            m = min(fa["ships"], fb["ships"])
            P0, P1 = self.static[lo], self.static[hi]
            x = P0["x"] + (P1["x"] - P0["x"]) * at
            y = P0["y"] + (P1["y"] - P0["y"]) * at
            frame["battles"].append([round(x, 3), round(y, 3), a, b, fa["ships"], fb["ships"], round(s_, 3),
                                     lo, hi, round(at, 4)])
            fa["ships"] -= m
            fb["ships"] -= m
        # 4. landings
        arriving = {}
        for fid in ids:
            f = self.fleets[fid]
            if f["arrive"] == T:
                if f["ships"] > 0:
                    arriving.setdefault(f["dst"], []).append(f)
        for pid in sorted(arriving):
            self._land(pid, arriving[pid], frame)
        for fid in ids:
            f = self.fleets[fid]
            if f["arrive"] == T or f["ships"] <= 0:
                del self.fleets[fid]
        # 5. production
        for i in range(self.np):
            o = self.owner[i]
            if o < 0:
                continue
            st = self.static[i]
            if self.ships[i] >= st["cap"]:
                continue
            self.progress[i] += st["prod"]
            built = int(self.progress[i])
            if built:
                self.progress[i] -= built
                self.ships[i] = min(st["cap"], self.ships[i] + built)
        # 5b. over-cap decay
        frame["decay"] = []
        rate = cfg.get("decay_rate", 0.0)
        if rate > 0:
            lim_k = cfg.get("decay_limit", 1.0)
            for i in range(self.np):
                if self.owner[i] < 0:
                    continue
                ex = self.ships[i] - lim_k * self.static[i]["cap"]
                if ex > 0:
                    lost = int(math.ceil(rate * ex - 1e-9))
                    self.ships[i] -= lost
                    frame["decay"].append([i, lost])
        self.turn = T
        # 6. elimination, knockout, end
        has = [False] * self.n
        for i in range(self.np):
            if self.owner[i] >= 0:
                has[self.owner[i]] = True
        for f in self.fleets.values():
            has[f["owner"]] = True
        for p in range(self.n):
            if self.alive[p] and not has[p]:
                self.alive[p] = False
                self.elim_turn[p] = T
                frame["eliminated"].append(p)
        scores = [self.score(p) if self.alive[p] else 0 for p in range(self.n)]
        self.score_history.append(scores)
        alive = [p for p in range(self.n) if self.alive[p]]
        if len(alive) <= 1:
            self.over, self.end = True, "elimination"
        elif self.n == 2 and cfg.get("ko_ratio") and T >= cfg["ko_from_turn"]:
            for p in (0, 1):
                q = 1 - p
                if scores[p] >= cfg["ko_ratio"] * max(scores[q], 1e-9):
                    self.over, self.end, self.knockout = True, "knockout", p
                    frame["knockout"] = p
        if not self.over and T >= cfg["max_turns"]:
            self.over, self.end = True, "turn_limit"
        st = self.stats()
        frame["stats"] = st
        frame["scores"] = [round(s, 2) for s in scores]
        return frame

    def _launch(self, p, od, t, frame):
        try:
            if not isinstance(od, (list, tuple)) or len(od) != 3:
                return False
            src, dst, n = od
            if not all(type(v) is int for v in (src, dst, n)):
                return False
        except Exception:
            return False
        cfg = self.cfg
        if not (0 <= src < self.np and 0 <= dst < self.np) or (src, dst) not in self.lane_len:
            return False
        if self.owner[src] != p:
            return False
        n = min(n, self.ships[src])
        if n < cfg["min_fleet"]:
            return False
        k = lane_turns(self.lane_len[(src, dst)], n, cfg)
        self.ships[src] -= n
        fid = self.next_fleet
        self.next_fleet += 1
        self.fleets[fid] = {"id": fid, "owner": p, "ships": n, "src": src, "dst": dst, "t0": t,
                            "arrive": t + k}
        frame["launched"].append([fid, p, n, src, dst, t + k])
        return True

    def _land(self, pid, fleets, frame):
        owner = self.owner[pid]
        dfn = self.static[pid]["defense"]
        force = {}
        for f in fleets:
            force[f["owner"]] = force.get(f["owner"], 0) + f["ships"]
        own = self.ships[pid] + force.pop(owner, 0)
        sides = [(own * dfn, owner, own)] + [(n, o, n) for o, n in force.items()]
        sides.sort(key=lambda s: (-s[0], s[1]))
        eff1 = sides[0][0]
        eff2 = sides[1][0] if len(sides) > 1 else 0.0
        rec = [pid] + [[o, n] for (_e, o, n) in sides]
        if len(sides) > 1 and abs(eff1 - eff2) < 1e-9:
            self.ships[pid] = 0
            winner = owner
        else:
            winner = sides[0][1]
            if winner == owner:
                self.ships[pid] = int(math.floor((eff1 - eff2) / dfn + 1e-9))
            else:
                self.ships[pid] = int(round(eff1 - eff2))
                self.owner[pid] = winner
                self.progress[pid] = 0.0
        rec.append(winner)
        rec.append(self.ships[pid])
        frame["landings"].append(rec)

    # ----- end -----------------------------------------------------------------------
    def is_over(self):
        return self.over

    def result(self):
        n = self.n
        scores = [self.score(p) if self.alive[p] else 0 for p in range(n)]
        if self.end == "knockout":
            order = [self.knockout, 1 - self.knockout]
            ranks = [0] * n
            ranks[self.knockout], ranks[1 - self.knockout] = 1, 2
        else:
            key = lambda p: (1 if self.alive[p] else 0, scores[p] if self.alive[p] else 0,
                             self.elim_turn[p] or 0)
            order = sorted(range(n), key=key, reverse=True)
            ranks = [0] * n
            r = 1
            for idx, p in enumerate(order):
                if idx and key(p) == key(order[idx - 1]):
                    ranks[p] = ranks[order[idx - 1]]
                else:
                    ranks[p] = idx + 1
        winners = [p for p in range(n) if ranks[p] == 1]
        draw = len(winners) > 1
        return {"turns": self.turn, "end": self.end, "ranks": ranks, "eliminated_at": list(self.elim_turn),
                "winner": None if draw else winners[0], "draw": draw,
                "scores": [round(s, 2) for s in scores], "stats": self.stats()}
