#!/usr/bin/env python3
"""Test bot for the fairness test. Seat 1 sees the board rotated by 180 degrees,
so a deterministic strategy plays exactly the same game from both seats.
Strategy: the weak reference-style greedy expansion, written against seat-0 coordinates."""
import json, sys
DIRS = ((1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1))
flip = 1
def f(q, r):
    return (q * flip, r * flip)
me = 0
for line in sys.stdin:
    m = json.loads(line)
    if m["type"] == "init":
        me = m["player"]
        flip = -1 if me == 1 else 1
        mountains = {f(*c) for c in m["map"]["mountains"]}
        print(json.dumps({"type": "ready"}), flush=True)
    elif m["type"] == "turn":
        R = m["radius"]
        cells = {f(q, r): (o, t) for q, r, o, t in m["cells"]}
        orders = []
        for (q, r) in sorted(cells):
            o, t = cells[(q, r)]
            if o != me or t <= 0:
                continue
            left = t
            tg = []
            for k, (dq, dr) in enumerate(DIRS):
                c = (q + dq, r + dr)
                if max(abs(c[0]), abs(c[1]), abs(c[0] + c[1])) > R or c in mountains:
                    continue
                oo, tt = cells.get(c, (-1, 0))
                if oo != me:
                    tg.append((tt, c))
            tg.sort()
            for tt, c in tg:
                if left > tt:
                    a, b = f(q, r); x, y = f(*c)
                    orders.append([a, b, x, y, tt + 1])
                    left -= tt + 1
        print(json.dumps({"turn": m["turn"], "orders": orders}), flush=True)
    else:
        break
