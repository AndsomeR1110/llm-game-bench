#!/usr/bin/env python3
"""Test bot: answers every turn, but sleeps 150 ms on every 4th turn (late answers must be dropped)."""
import json, sys, time
for line in sys.stdin:
    m = json.loads(line)
    if m["type"] == "init":
        print(json.dumps({"type": "ready"}), flush=True)
    elif m["type"] == "turn":
        if m["turn"] % 4 == 0:
            time.sleep(0.15)
        print(json.dumps({"turn": m["turn"], "orders": []}), flush=True)
    else:
        break
