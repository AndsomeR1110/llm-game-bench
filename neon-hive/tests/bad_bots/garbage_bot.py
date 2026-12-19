#!/usr/bin/env python3
"""Test bot: cycles through broken outputs: plain text, invalid JSON, wrong turn number,
orders not a list, binary junk, then one valid answer full of invalid orders."""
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
        mine = [c for c in m["cells"] if c[2] == m["player"]]
        q, r = mine[0][0], mine[0][1]
        bad = [[q, r, q + 2, r, 1],            # not adjacent
               [99, 99, 98, 99, 1],            # off map
               [q, r, q + 1, r, 0],            # zero troops
               [q, r, q + 1, r, 1.5],          # float
               [q, r, q + 1, r, True],         # bool
               [q, r, q + 1, r],               # too short
               "nonsense",
               [q, r, q + 1, r, 10 ** 9]]      # huge count: clamped, valid
        out.write(json.dumps({"turn": t, "orders": bad}) + "\n")
    out.flush()
