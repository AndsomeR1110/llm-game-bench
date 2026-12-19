#!/usr/bin/env python3
"""Test bot: plays nothing and exits with an error on turn 5."""
import json, sys
for line in sys.stdin:
    m = json.loads(line)
    if m["type"] == "init":
        print(json.dumps({"type": "ready"}), flush=True)
    elif m["type"] == "turn":
        if m["turn"] == 5:
            raise SystemExit("crash on purpose")
        print(json.dumps({"turn": m["turn"], "orders": []}), flush=True)
