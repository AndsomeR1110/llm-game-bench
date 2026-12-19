"""HIDDEN. Round robin among named bots: python3 hidden/tuning/matrix.py SEEDS BOT1 BOT2 ... [--rules JSON] [--start N]

Prints the win-rate matrix (row vs column, both seats on every map) and pace metrics.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import arena  # noqa: E402


def matrix(bots, seeds, rules=None, procs=4):
    out = {}
    for i, a in enumerate(bots):
        for b in bots[i + 1:]:
            out[(a, b)] = arena.duel(a, b, seeds, rules, procs)
    return out


def show(bots, res):
    w = max(len(b) for b in bots) + 1
    print(" " * w + "".join(f"{b:>8}" for b in bots))
    for a in bots:
        row = f"{a:<{w}}"
        for b in bots:
            if a == b:
                row += f"{'-':>8}"
            elif (a, b) in res:
                row += f"{res[(a, b)]['score'] * 100:>7.0f}%"
            else:
                row += f"{(1 - res[(b, a)]['score']) * 100:>7.0f}%"
        print(row)
    print()
    for (a, b), r in res.items():
        print(f"{a:>8} vs {b:<8} {r['score']*100:5.1f}%  seat0 {r['seat0']*100:4.0f}%  flips {r['seat_flips']:3d}"
              f"  turns med {r['median_turns']:3d} p90 {r['p90_turns']:3d}  ends {r['ends']}"
              f"  comeback {r['comeback']*100:3.0f}%  leadchg {r['lead_changes']}"
              f"  zero_clash {r.get('zero_clash', 0)*100:.0f}%  quiet50 {r.get('quiet50', 0)*100:.0f}%"
              f"  quiet_med {r.get('median_quiet', 0)}  draws {r.get('draws', 0)}  decayed {r.get('decayed_mean', 0)}  end_by_ko {r.get('end_by_ko')}")


if __name__ == "__main__":
    args = sys.argv[1:]
    rules = None
    start = 1
    if "--rules" in args:
        i = args.index("--rules")
        rules = json.loads(args[i + 1])
        del args[i:i + 2]
    if "--start" in args:
        i = args.index("--start")
        start = int(args[i + 1])
        del args[i:i + 2]
    n = int(args[0])
    bots = args[1:]
    res = matrix(bots, range(start, start + n), rules)
    show(bots, res)
