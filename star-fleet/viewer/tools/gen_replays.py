"""Play reference-bot games in-process and write replays, plus a summary of how 'watchable' each is.
Usage: python3 viewer/tools/gen_replays.py OUTDIR  (run from the star-fleet folder)"""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "hidden", "refbots"))
from starfleet.config import mode_config
from starfleet.match import play_game
from starfleet.bots import InProcessBot
import levels
NAMES = {"weak": "弱档", "medium": "中档", "upper": "中强档", "strong": "强档", "top": "顶级档"}

def job(a):
    mode, seed, tiers, out = a
    cfg = mode_config(mode)
    bots = [InProcessBot(lambda init, t=t: levels.make_level(t, init), name=NAMES[t], bank_ms=cfg["time_bank_ms"]) for t in tiers]
    path = os.path.join(out, f"{mode}_{'_'.join(tiers)}_s{seed}.jsonl.gz")
    res = play_game(cfg, seed, bots, [NAMES[t] for t in tiers], path)
    hist = res.pop("score_history")
    # watchability (replay format 2: battles carry lane + position)
    import gzip
    big = 0; nb = 0; maxb = 0; land = 0; caps = 0; quiet_run = 0; longest_quiet = 0; last_action = 0; maxstock = 0
    for line in gzip.open(path, "rt"):
        o = json.loads(line)
        if o.get("type") == "header":
            np_ = len(o["planets"]); own = {i: o2 for i, o2, _ in o["initial"]}
            continue
        if o.get("type") != "turn": continue
        act = False
        for b in o["battles"]:
            m = min(b[4], b[5]); nb += 1; maxb = max(maxb, m); big += m >= 30; act = act or m >= 10
        for l in o["landings"]:
            sides = l[1:-2]
            if len(sides) >= 2: land += 1; act = True
        for pid, ow, sh in o["changes"]:
            if ow != own.get(pid) and own.get(pid, -1) >= 0 and ow >= 0: caps += 1
            own[pid] = ow; maxstock = max(maxstock, sh)
        if act: quiet_run = 0; last_action = o["turn"]
        else: quiet_run += 1; longest_quiet = max(longest_quiet, quiet_run)
    leader = None; lc = 0
    for t, sc in enumerate(hist, 1):
        if t < 10: continue
        cur = max(range(len(sc)), key=lambda p: sc[p])
        if sorted(sc)[-1] < 1.08 * sorted(sc)[-2]: continue
        if leader is not None and cur != leader: lc += 1
        leader = cur
    return {"file": os.path.basename(path), "mode": mode, "seed": seed, "tiers": tiers, "turns": res["turns"], "end": res["end"],
            "winner": res["winner"], "lead_changes": lc, "battles": nb, "big_battles": big, "max_battle": maxb, "contested_landings": land,
            "enemy_captures": caps, "longest_quiet": longest_quiet, "last_action": last_action, "max_stock": maxstock}

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    jobs = []
    for s in range(1, 17):
        for pair in (["top", "strong"], ["strong", "upper"], ["top", "upper"], ["upper", "medium"]):
            jobs.append(("duel", s, pair, out))
    for s in range(1, 9):
        jobs.append(("ffa", s, ["medium", "upper", "strong", "top"], out))
        jobs.append(("ffa", 100 + s, ["weak", "medium", "upper", "strong"], out))
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(job, jobs):
            print(json.dumps(r, ensure_ascii=False), flush=True)
