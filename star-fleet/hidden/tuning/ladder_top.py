"""HIDDEN. Re-run only the pairs that involve the top level: python3 hidden/tuning/ladder_top.py SEEDS START"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import arena
n, start = int(sys.argv[1]), int(sys.argv[2])
for o in ["weak", "medium", "upper", "strong"]:
    r = arena.duel("top", o, range(start, start + n))
    print(f"top vs {o:<7} {r['score']*100:5.1f}%  seat0 {r['seat0']*100:4.0f}%  flips {r['seat_flips']:3d}"
          f"  turns med {r['median_turns']:3d} p90 {r['p90_turns']:3d}  ends {r['ends']}"
          f"  comeback {r['comeback']*100:3.0f}%  leadchg {r['lead_changes']}", flush=True)
