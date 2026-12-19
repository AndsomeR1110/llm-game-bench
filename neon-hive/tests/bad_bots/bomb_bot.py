#!/usr/bin/env python3
"""Test bot: answers that crash a careless JSON reader. Odd turns: nesting 100000 deep
(RecursionError in json.loads). Even turns: an integer with 50000 digits (ValueError on
Python 3.11+). Every 5th turn it sends a valid empty answer."""
import json, sys
for line in sys.stdin:
    m = json.loads(line)
    if m["type"] == "init":
        print(json.dumps({"type": "ready"}), flush=True)
        continue
    if m["type"] != "turn":
        break
    t = m["turn"]
    if t % 5 == 0:
        sys.stdout.write(json.dumps({"turn": t, "orders": []}) + "\n")
    elif t % 2:
        sys.stdout.write('{"turn": %d, "orders": ' % t + "[" * 100000 + "]" * 100000 + "}\n")
    else:
        sys.stdout.write('{"turn": %d, "orders": [[0, 0, 1, 0, %s]]}\n' % (t, "9" * 50000))
    sys.stdout.flush()
