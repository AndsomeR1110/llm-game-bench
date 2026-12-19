#!/usr/bin/env python3
"""Public sample bot for Star Fleet (星际舰队). Deliberately weak: random raids.

Every few turns each planet with at least 20 ships sends half of them along a random lane
to a neighbouring planet it does not own. It ignores travel time, production, defence and
enemy fleets, and never moves ships forward through its own planets.

Protocol: one JSON object per line on stdin; answer on stdout (see the rules document).
Run it against itself:
  python3 -m starfleet.match --seed 1 --bot public/sample_bot/sample_bot.py --bot public/sample_bot/sample_bot.py
"""
import json
import random
import sys


def main():
    rng = random.Random(12345)
    me = None
    min_fleet = 5
    neighbors = []
    for line in sys.stdin:
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "init":
            me = msg["player"]
            min_fleet = msg["rules"]["min_fleet"]
            neighbors = [p["neighbors"] for p in msg["planets"]]
            print(json.dumps({"type": "ready"}), flush=True)
        elif kind == "turn":
            orders = []
            if msg["turn"] % 5 == 0:
                planets = msg["planets"]
                for p in planets:
                    others = [q for q in neighbors[p["id"]] if planets[q]["owner"] != me]
                    if p["owner"] == me and p["ships"] >= max(20, 2 * min_fleet) and others:
                        orders.append([p["id"], rng.choice(others), p["ships"] // 2])
            print(json.dumps({"turn": msg["turn"], "orders": orders}), flush=True)
        elif kind == "end":
            break


if __name__ == "__main__":
    main()
