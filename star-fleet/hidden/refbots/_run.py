"""HIDDEN. JSON-lines protocol loop shared by the reference bot launchers."""
import json
import sys


def run(factory):
    """factory(init_msg) -> object with act(turn_msg) -> list of orders."""
    pol = None
    for line in sys.stdin:
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "init":
            pol = factory(msg)
            print(json.dumps({"type": "ready"}), flush=True)
        elif kind == "turn":
            try:
                orders = pol.act(msg)
            except Exception as e:  # an empty turn is better than a dead bot
                print(f"error: {e!r}", file=sys.stderr)
                orders = []
            print(json.dumps({"turn": msg["turn"], "orders": orders}), flush=True)
        elif kind == "end":
            break
