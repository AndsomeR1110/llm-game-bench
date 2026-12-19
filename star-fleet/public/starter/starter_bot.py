#!/usr/bin/env python3
"""Starter template for a Star Fleet (星际舰队) bot. Copy this file and write your strategy
in decide(). Everything around it is done for you:

  - reads the init message: planets, lanes, rules;
  - precomputes the map: neighbours, lane lengths, shortest paths (by length) between all
    planets with the next hop on each path, and hop counts;
  - reads each turn message into easy lists (mine / enemy / neutral planets, fleets,
    fleets heading to each planet);
  - never crashes the game: if decide() raises, it logs the error and answers no orders;
  - logs how long each turn took to stderr (the engine keeps stderr in --logs).

It also loads the two helper files you may copy next to your bot:
  fleetmath.py  travel times (lane_turns) and fleet speed, exactly as the engine
  planetsim.py  one planet's next turns: landing battles, production, decay, plus
                ships_to_capture / ships_to_spare
Both live in starfleet/ of the public bundle. Your submission may only read files in its own
folder, so copy them next to this file when you submit (it looks there first).

Run it:
  python3 -m starfleet.match --seed 1 --bot public/starter/starter_bot.py --bot public/sample_bot/sample_bot.py
  python3 -m starfleet.evaluate --candidate "python3 public/starter/starter_bot.py" \
      --opponent "python3 public/sparring_bot/sparring_bot.py" --seeds 1-50 --jobs 2 --quiet
"""
import heapq
import json
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (HERE, os.path.join(HERE, "..", "..", "starfleet")):   # next to this file first
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.append(_p)
import fleetmath  # noqa: E402
import planetsim  # noqa: E402


def log(*a):
    print(*a, file=sys.stderr, flush=True)


class Map:
    """Everything that never changes during a game."""

    def __init__(self, init):
        self.me = init["player"]
        self.rules = init["rules"]
        self.static = init["planets"]           # id, x, y, size, kind, prod, cap, defense, home_of, neighbors
        self.n = len(self.static)
        self.nb = [p["neighbors"] for p in self.static]
        self.length = {}
        for a, b, L in init["lanes"]:
            self.length[(a, b)] = L
            self.length[(b, a)] = L
        self.homes = init["homes"]              # homes[player] = home planet id
        # all-pairs shortest paths by lane length (Dijkstra from every planet; maps are small)
        INF = float("inf")
        self.dist = [[INF] * self.n for _ in range(self.n)]
        self.next_hop = [[None] * self.n for _ in range(self.n)]   # first lane to take from a towards b
        self.hops = [[None] * self.n for _ in range(self.n)]
        for s in range(self.n):
            d, first, hops = self.dist[s], self.next_hop[s], self.hops[s]
            d[s], hops[s] = 0.0, 0
            pq = [(0.0, s)]
            while pq:
                du, u = heapq.heappop(pq)
                if du > d[u]:
                    continue
                for v in self.nb[u]:
                    nd = du + self.length[(u, v)]
                    if nd < d[v] - 1e-9:
                        d[v] = nd
                        first[v] = v if u == s else first[u]
                        hops[v] = hops[u] + 1
                        heapq.heappush(pq, (nd, v))

    def lane_turns(self, a, b, ships):
        """Turns a fleet of `ships` ships needs along the lane a-b (a and b must be neighbours)."""
        return fleetmath.lane_turns(self.length[(a, b)], ships, self.rules)

    def planet(self, msg, pid):
        """planetsim.Planet for planet pid in this turn message."""
        return planetsim.Planet.from_messages({"planets": self.static}, msg, pid)


class State:
    """One turn message, sorted out."""

    def __init__(self, m, msg):
        self.turn = msg["turn"]                 # this turn; the state shown is after turn-1
        self.planets = msg["planets"]           # id, owner, ships, progress
        self.fleets = msg["fleets"]             # id, owner, ships, src, dst, launch_turn, arrive_turn, frac, x, y
        me = m.me
        self.mine = [p["id"] for p in self.planets if p["owner"] == me]
        self.enemy = [p["id"] for p in self.planets if p["owner"] not in (me, -1)]
        self.neutral = [p["id"] for p in self.planets if p["owner"] == -1]
        self.arrivals = planetsim.arrivals_from_message(msg)   # {planet: {arrive_turn: {owner: ships}}}


def decide(m, s, msg):
    """YOUR STRATEGY. Return a list of orders [src, dst, ships] (src and dst joined by a lane).

    The example below only shows how to use the helpers, and it is weak on purpose: a planet
    of yours waits until it is full (ships >= cap), then attacks the cheapest neighbouring
    planet it can take; a full planet with only your own planets around it sends its spare
    ships one lane closer to the nearest planet that is not yours. Replace it."""
    targets = [p for p in range(m.n) if s.planets[p]["owner"] != m.me]
    orders = []
    for src in s.mine:
        here = m.planet(msg, src)
        if here.ships < here.cap:
            continue
        spare = planetsim.ships_to_spare(here, s.arrivals.get(src, {}), s.turn, 6, m.rules)
        if spare < m.rules["min_fleet"]:
            continue
        best = None
        for dst in m.nb[src]:
            if s.planets[dst]["owner"] == m.me:
                continue
            k = m.lane_turns(src, dst, spare)
            need = planetsim.ships_to_capture(m.planet(msg, dst), s.arrivals.get(dst, {}), m.me,
                                              s.turn, s.turn - 1 + k, m.rules)
            if need is None or need == 0:
                continue
            need = max(need + 1, m.rules["min_fleet"])
            if need <= spare and (best is None or need < best[0]):
                best = (need, dst)
        if best:
            orders.append([src, best[1], best[0]])
        elif targets and all(s.planets[v]["owner"] == m.me for v in m.nb[src]):
            goal = min(targets, key=lambda t: m.dist[src][t])
            orders.append([src, m.next_hop[src][goal], spare])
    return orders[:m.rules["max_orders"]]


class Bot:
    """The same bot as an object, for running games inside one Python process (faster
    tests): Bot(init_msg).act(turn_msg) -> orders."""

    def __init__(self, init):
        self.m = Map(init)

    def act(self, msg):
        return decide(self.m, State(self.m, msg), msg)


def main():
    m = None
    for line in sys.stdin:
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "init":
            t0 = time.perf_counter()
            m = Map(msg)
            print(json.dumps({"type": "ready"}), flush=True)
            log(f"init {1000 * (time.perf_counter() - t0):.1f} ms, {m.n} planets, I am player {m.me}")
        elif kind == "turn":
            t0 = time.perf_counter()
            try:
                orders = decide(m, State(m, msg), msg)
            except Exception:
                log(f"turn {msg['turn']}: decide() failed, sending no orders\n{traceback.format_exc()}")
                orders = []
            print(json.dumps({"turn": msg["turn"], "orders": orders}), flush=True)
            ms = 1000 * (time.perf_counter() - t0)
            if ms > 50 or msg["turn"] % 50 == 0:
                log(f"turn {msg['turn']}: {len(orders)} orders, {ms:.1f} ms")
        elif kind == "end":
            log(f"end: {json.dumps(msg)[:300]}")
            break


if __name__ == "__main__":
    main()
