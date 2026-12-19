#!/usr/bin/env python3
"""Test bot: writes a 3 MB line without newline-friendly content every turn, then a valid answer."""
import json, sys
for line in sys.stdin:
    m = json.loads(line)
    if m["type"] == "init":
        print(json.dumps({"type": "ready"}), flush=True)
    elif m["type"] == "turn":
        sys.stdout.write("x" * 3_000_000 + "\n")
        sys.stdout.write(json.dumps({"turn": m["turn"], "orders": []}) + "\n")
        sys.stdout.flush()
    else:
        break
