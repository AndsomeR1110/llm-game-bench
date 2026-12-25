"""测胜率：候选 bot 对一个或几个对手，每个种子（掩体摆法）左右各坐一次。

  python3 -m mecha2.evaluate --candidate "python3 我的bot.py" --opponent public_v2/sparring_bot/sparring_bot.py --seeds 1-25 --jobs 2

得分 = (胜场 + 0.5 × 平场) / 总场数。每场是一次三局两胜。--jobs 不要超过 CPU 核数的一半，否则 bot 会因为机器太忙而超时。"""
import argparse, json, math, os, sys, traceback
from concurrent.futures import ProcessPoolExecutor
from .match import play_processes, bot_command, bot_name, utf8


def parse_seeds(spec):
    if os.path.exists(spec):
        d = json.load(open(spec, encoding="utf-8")); return [int(x) for x in (d["seeds"] if isinstance(d, dict) else d)]
    out = []
    for p in spec.split(","):
        a, _, b = p.strip().partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def _one(j):
    seed, seat, cand, opp, names, rep, logs = j
    try:
        sub = f"seed{seed}_seat{seat}"
        cm, nm = ([cand, opp], names) if seat == 0 else ([opp, cand], names[::-1])
        r = play_processes(cm, seed, nm, os.path.join(rep, sub) if rep else None, os.path.join(logs, sub) if logs else None)
        return dict(seed=seed, seat=seat, score=0.5 if r["winner"] is None else float(r["winner"] == seat), wins=[r["wins"][seat], r["wins"][1 - seat]],
                    rounds=[dict(t=q["t"], end=q["end"], builds=[q["builds"][seat], q["builds"][1 - seat]], won=None if q["winner"] is None else q["winner"] == seat) for q in r["rounds"]],
                    status=r["status"][seat], opp_status=r["status"][1 - seat], notes=r["notes"][seat])
    except Exception:
        return dict(seed=seed, seat=seat, score=None, error=traceback.format_exc(limit=5))


def evaluate(cand, opp, seeds, jobs=1, names=("candidate", "opponent"), replays=None, logs=None, progress=False, on_game=None):
    J = [(s, k, cand, opp, list(names), replays, logs) for s in seeds for k in (0, 1)]; G = []
    with ProcessPoolExecutor(max_workers=max(1, jobs)) as ex:
        for g in ex.map(_one, J):
            G.append(g)
            if on_game: on_game(len(G), len(J), g)
            if progress: print(f"[{len(G)}/{len(J)}] 种子 {g['seed']} 座位 {g['seat']}：", "出错" if g["score"] is None else f"{ {1.0: '胜', 0.5: '平', 0.0: '负'}[g['score']] } {g['wins'][0]}:{g['wins'][1]}", file=sys.stderr)
    ok = [g for g in G if g["score"] is not None]; n = max(1, len(ok)); p = sum(g["score"] for g in ok) / n
    st = {k: sum(g["status"][k] for g in ok) for k in ("ok", "timeout", "malformed", "crashed")}
    return dict(candidate=cand, opponent=opp, matches=len(ok), errors=len(G) - len(ok), wins=sum(g["score"] == 1 for g in ok), draws=sum(g["score"] == 0.5 for g in ok), score=round(p, 4),
                stderr=round(math.sqrt(max(p * (1 - p), 0.0625) / n), 4), rounds_won=sum(g["wins"][0] for g in ok), rounds_lost=sum(g["wins"][1] for g in ok), answers=st,
                bad_builds=sum(len(g["notes"]) for g in ok), max_ms=max([g["status"]["max_ms"] for g in ok] or [0])), G


def line(name, s):
    a = s["answers"]
    return f"对 {name}：{s['wins']} 胜 {s['draws']} 平 {s['matches'] - s['wins'] - s['draws']} 负，得分 {s['score']:.3f}（误差 ±{s['stderr']:.3f}），小局 {s['rounds_won']}:{s['rounds_lost']}，超时 {a['timeout']}，格式错 {a['malformed']}，崩溃 {a['crashed']}，配装不合法 {s['bad_builds']}，引擎出错 {s['errors']}"


def main(argv=None):
    utf8()
    ap = argparse.ArgumentParser(description="测胜率"); ap.add_argument("--candidate", required=True); ap.add_argument("--opponent", required=True, action="append"); ap.add_argument("--seeds", default="1-25"); ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--out"); ap.add_argument("--replays"); ap.add_argument("--logs"); ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv); R = {}
    for c in [a.candidate] + a.opponent: bot_command(c)          # 写错路径就早点报
    for o in a.opponent:
        nm = bot_name(o)
        while nm in R: nm += "_"
        s, g = evaluate(a.candidate, o, parse_seeds(a.seeds), a.jobs, ("candidate", nm), a.replays and os.path.join(a.replays, nm), a.logs and os.path.join(a.logs, nm), not a.quiet); R[nm] = dict(summary=s, matches=g)
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); json.dump(R, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for nm, r in R.items(): print(line(nm, r["summary"]), flush=True)


if __name__ == "__main__":
    main()
