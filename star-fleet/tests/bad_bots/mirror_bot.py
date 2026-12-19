#!/usr/bin/env python3
"""Test bot for the fairness test. Planet ids are relabelled so that every seat sees the
map as seat 0 does (the map is a rotation of itself), so a deterministic strategy plays
exactly the same game from both seats. Strategy: greedy grabbing of neighbouring planets,
and planets with no target next to them push ships one lane closer to the nearest planet
they do not own."""
import json
import sys

me = 0
np_ = 0
per = 0
static = None
for line in sys.stdin:
    m = json.loads(line)
    if m["type"] == "init":
        me = m["player"]
        static = m["planets"]
        np_ = len(static)
        per = np_ // m["players"]
        minf = m["rules"]["min_fleet"]
        print(json.dumps({"type": "ready"}), flush=True)
    elif m["type"] == "turn":
        def mine_id(i):            # engine id -> my view
            return (i - me * per) % np_

        def eng_id(i):             # my view -> engine id
            return (i + me * per) % np_
        nb = {mine_id(p["id"]): sorted(mine_id(q) for q in p["neighbors"]) for p in static}
        pl = {mine_id(p["id"]): p for p in m["planets"]}
        busy = {mine_id(f["dst"]) for f in m["fleets"] if f["owner"] == me}
        # BFS distance (in lanes) from every planet to the nearest planet I do not own
        dist = {i: 0 for i in pl if pl[i]["owner"] != me}
        q = sorted(dist)
        for u in q:
            for v in nb[u]:
                if v not in dist:
                    dist[v] = dist[u] + 1
                    q.append(v)
        orders = []
        mine = sorted((i for i in pl if pl[i]["owner"] == me), key=lambda i: (-pl[i]["ships"], i))
        for s in mine:
            best = None
            for t in nb[s]:
                if pl[t]["owner"] == me or t in busy:
                    continue
                need = max(minf, int(pl[t]["ships"] * static[eng_id(t)]["defense"]) + 3)
                if need > pl[s]["ships"]:
                    continue
                if best is None or (need, t) < best[0]:
                    best = ((need, t), t, need)
            if best:
                orders.append([eng_id(s), eng_id(best[1]), best[2]])
                busy.add(best[1])
            elif pl[s]["ships"] >= 20 and all(pl[t]["owner"] == me for t in nb[s]) and s in dist:
                t = min(nb[s], key=lambda v: (dist.get(v, 10 ** 9), v))
                orders.append([eng_id(s), eng_id(t), pl[s]["ships"]])
        print(json.dumps({"turn": m["turn"], "orders": orders}), flush=True)
    else:
        break
