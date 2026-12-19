"""HIDDEN. v3 rule sweep: round robin of a bot set under several rule variants; prints pace and
style results per variant.  python3 rulesweep3.py SEEDS 'BOT,BOT,..' '{"name": {rules}, ...}'"""
import json
import sys
import os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import arena  # noqa: E402

n = int(sys.argv[1])
bots = sys.argv[2].split(",")
variants = json.loads(sys.argv[3])
for name, rules in variants.items():
    tot = 0
    tl = 0
    meds = []
    rows = []
    for i, a in enumerate(bots):
        for b in bots[i + 1:]:
            r = arena.duel(a, b, range(1, n + 1), rules)
            tot += r["games"]
            tl += r["ends"].get("turn_limit", 0)
            meds.append(r["median_turns"])
            rows.append(f"{a}>{b} {r['score']*100:.0f}% (med {r['median_turns']}, tl {r['ends'].get('turn_limit',0)})")
    meds.sort()
    print(f"== {name}: turn_limit {tl/tot*100:.0f}%  median of medians {meds[len(meds)//2]}")
    print("   " + "; ".join(rows), flush=True)
