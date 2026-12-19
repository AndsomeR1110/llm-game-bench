#!/usr/bin/env python3
"""Public sparring bot for Star Fleet (星际舰队): a middle-strength opponent to test against.

It is much stronger than the sample bot and clearly weaker than the hidden reference bot
used for scoring. Use it to see roughly where your bot stands; once you beat it nearly
every game, test against your own earlier versions too.

What it does each turn, using planetsim.py and fleetmath.py (starfleet/):
  1. Defence: for each of its planets, how many ships it can send away and still hold the
     planet over the next 8 turns against the fleets already on their way.
  2. Attack: every planet with ships to spare looks at its neighbours it does not own and
     sends exactly enough ships to take the one that gives the most production per ship
     spent, if it can afford it.
  3. Help: a planet that is about to fall gets ships from its neighbours that can spare them.
  4. Supply: planets with no enemy or neutral neighbour send their spare ships (once there
     are at least 20) one lane closer to the nearest planet it does not own.
It never coordinates several planets into one attack, never intercepts fleets on lanes and
looks only at fleets already launched.

Run it like any bot:  python3 public/sparring_bot/sparring_bot.py
"""
import heapq
import json
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (HERE, os.path.join(HERE, "..", "..", "starfleet")):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.append(_p)
import fleetmath  # noqa: E402
import planetsim  # noqa: E402

HORIZON = 8


class Bot:
    def __init__(self, init):
        self.me = init["player"]
        self.rules = init["rules"]
        self.st = init["planets"]
        self.n = len(self.st)
        self.nb = [p["neighbors"] for p in self.st]
        self.length = {}
        for a, b, L in init["lanes"]:
            self.length[(a, b)] = L
            self.length[(b, a)] = L
        self.dist, self.next_hop = [], []
        for s in range(self.n):
            d = [float("inf")] * self.n
            first = [None] * self.n
            d[s] = 0.0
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
                        heapq.heappush(pq, (nd, v))
            self.dist.append(d)
            self.next_hop.append(first)

    def planet(self, msg, pid):
        st, p = self.st[pid], msg["planets"][pid]
        return planetsim.Planet(p["owner"], p["ships"], p["progress"], st["prod"], st["cap"], st["defense"])

    def act(self, msg):
        me, rules, T = self.me, self.rules, msg["turn"]
        minf, maxo = rules["min_fleet"], rules["max_orders"]
        pl = msg["planets"]
        arr = planetsim.arrivals_from_message(msg)
        mine = [p["id"] for p in pl if p["owner"] == me]
        spare = {}
        for i in mine:
            spare[i] = planetsim.ships_to_spare(self.planet(msg, i), arr.get(i, {}), T, HORIZON, rules)
        orders = []

        def send(src, dst, n):
            n = min(n, spare[src])
            if n >= minf and len(orders) < maxo:
                orders.append([src, dst, n])
                spare[src] -= n
                side = arr.setdefault(dst, {}).setdefault(T - 1 + self._turns(src, dst, n), {})
                side[me] = side.get(me, 0) + n
                return True
            return False

        # 3. help planets that are about to fall (before spending ships on attacks)
        for i in sorted(mine, key=lambda i: -self.st[i]["prod"]):
            if spare[i] >= 0:
                continue
            for j in self.nb[i]:
                if pl[j]["owner"] != me or spare.get(j, 0) < minf:
                    continue
                k = self._turns(j, i, spare[j])
                need = planetsim.ships_to_capture(self.planet(msg, i), arr.get(i, {}), me, T, T - 1 + k,
                                                  rules, hold_turns=2)
                if need:
                    send(j, i, need + 1)
                    if planetsim.ships_to_spare(self.planet(msg, i), arr.get(i, {}), T, HORIZON, rules) >= 0:
                        break
        # 2. attacks: best production per ship spent first
        options = []
        taken = set()
        for i in mine:
            if spare[i] < minf:
                continue
            for j in self.nb[i]:
                if pl[j]["owner"] == me:
                    continue
                n = spare[i]
                need = None
                for _ in range(3):          # bigger fleets are slower: settle the size and the travel time
                    k = self._turns(i, j, n)
                    need = planetsim.ships_to_capture(self.planet(msg, j), arr.get(j, {}), me, T, T - 1 + k,
                                                      rules, hold_turns=1)
                    if need is None or need == 0:
                        break
                    need = max(minf, need + 1)
                    if need == n:
                        break
                    n = need
                if not need or need > spare[i]:
                    continue
                gain = self.st[j]["prod"] * (1.5 if pl[j]["owner"] >= 0 else 1.0)
                options.append((-gain / (need + 4 * k), i, j))
        for _, i, j in sorted(options):
            if j in taken or spare[i] < minf:
                continue
            k = self._turns(i, j, spare[i])
            need = planetsim.ships_to_capture(self.planet(msg, j), arr.get(j, {}), me, T, T - 1 + k, rules, hold_turns=1)
            if need and send(i, j, max(minf, need + 1)):
                taken.add(j)
        # 4. supply: interior planets push spare ships towards the nearest planet it does not own
        targets = [p for p in range(self.n) if pl[p]["owner"] != me]
        if targets:
            for i in mine:
                if spare[i] < max(minf, 20) or any(pl[v]["owner"] != me for v in self.nb[i]):
                    continue
                goal = min(targets, key=lambda t: (self.dist[i][t], t))
                send(i, self.next_hop[i][goal], spare[i])
        return orders

    def _turns(self, a, b, ships):
        return fleetmath.lane_turns(self.length[(a, b)], max(1, ships), self.rules)


def main():
    bot = None
    for line in sys.stdin:
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "init":
            bot = Bot(msg)
            print(json.dumps({"type": "ready"}), flush=True)
        elif kind == "turn":
            try:
                orders = bot.act(msg)
            except Exception:
                print(traceback.format_exc(), file=sys.stderr, flush=True)
                orders = []
            print(json.dumps({"turn": msg["turn"], "orders": orders}), flush=True)
        elif kind == "end":
            break


if __name__ == "__main__":
    main()
