#!/usr/bin/env python3
"""Test bot: cycles through broken outputs: plain text, invalid JSON, wrong turn number,
orders not a list, binary junk, then one valid answer with 7 invalid orders and 1 valid one."""
import json, sys
k = 0
for line in sys.stdin:
    m = json.loads(line)
    if m["type"] == "init":
        print(json.dumps({"type": "ready"}), flush=True)
        continue
    if m["type"] != "turn":
        break
    t = m["turn"]
    mode = t % 6
    out = sys.stdout
    if mode == 0:
        out.write("hello I am thinking\n")
    elif mode == 1:
        out.write('{"turn": %d, "orders": [[1,2,3' % t + "\n")
    elif mode == 2:
        out.write(json.dumps({"turn": t + 5, "orders": []}) + "\n")
    elif mode == 3:
        out.write(json.dumps({"turn": t, "orders": "attack!"}) + "\n")
    elif mode == 4:
        sys.stdout.buffer.write(b"\xff\xfe\x00junk\n")
    else:
        mine = [p["id"] for p in m["planets"] if p["owner"] == m["player"]]
        src = mine[0] if mine else 0
        bad = [[src, src, 10],                 # to itself
               [src, 999, 10],                 # no such planet
               [src, 1, 0],                    # below the minimum fleet
               [src, 1, 7.5],                  # float
               [src, 1, True],                 # bool
               [src, 1],                       # too short
               "nonsense",
               [src, 1, 10 ** 9]]              # huge count: clamped to the garrison, valid
        out.write(json.dumps({"turn": t, "orders": bad}) + "\n")
    out.flush()
