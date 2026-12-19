#!/usr/bin/env python3
"""Neon Hive public sample bot: simple random expansion.

It is deliberately weak. Use it to check that your own bot speaks the
protocol and to practise against. Strategy:
  - every owned cell with troops looks at its neighbours;
  - if one of them is not ours and we have more troops than it holds,
    send just enough troops to take it (prefer the cheapest target);
  - otherwise, with some chance, push half of the troops to a random
    passable neighbour of ours.
Logs go to stderr; stdout carries only protocol JSON.
"""

import json
import random
import sys

DIRS = ((1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1))


def send(obj):
    sys.stdout.write(json.dumps(obj, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def main():
    rng = random.Random(12345)
    me = None
    radius = None
    mountains = set()
    for line in sys.stdin:
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "init":
            me = msg["player"]
            radius = msg["map"]["radius"]
            mountains = {tuple(c) for c in msg["map"]["mountains"]}
            send({"type": "ready"})
        elif kind == "turn":
            cur_radius = msg["radius"]
            seen = {(q, r): (o, t) for q, r, o, t in msg["cells"]}

            def passable(c):
                q, r = c
                return (abs(q) + abs(r) + abs(q + r)) // 2 <= cur_radius and c not in mountains

            orders = []
            for (q, r), (o, t) in seen.items():
                if o != me or t <= 0:
                    continue
                left = t
                nbrs = [(q + dq, r + dr) for dq, dr in DIRS]
                nbrs = [c for c in nbrs if passable(c)]
                targets = []
                for c in nbrs:
                    owner, troops = seen.get(c, (-1, 0))
                    if owner != me:
                        targets.append((troops, c))
                targets.sort()
                for troops, c in targets:
                    if left > troops:
                        orders.append([q, r, c[0], c[1], troops + 1])
                        left -= troops + 1
                own = [c for c in nbrs if seen.get(c, (-1, 0))[0] == me]
                if left >= 2 and own and rng.random() < 0.3:
                    c = rng.choice(own)
                    orders.append([q, r, c[0], c[1], left // 2])
            send({"turn": msg["turn"], "orders": orders})
        elif kind == "end":
            break


if __name__ == "__main__":
    main()
