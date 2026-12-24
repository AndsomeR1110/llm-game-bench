"""打一场示例比赛并写回放，挑音效、看画面时用。驾驶程序在公开的陪练基础上改得更爱近身，不是评分用的参考程序。

  python3 tools/demo_match.py 输出文件夹 [--seed 7] [--a raptor-swift-blade-rifle-pod] [--b biped-ranger-ram-gatling-rail] [--names 甲 乙]
  python3 tools/demo_match.py 输出文件夹 --search 200      随机配装打很多场，留下最好看的一场

配装写法：腿-机体-右臂-左臂-背部，代号见题面第 3 节。"""
import argparse, collections, gzip, json, math, multiprocessing as mp, os, random, sys, tempfile
R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, R)
from mecha.local import play
from mecha.parts import all_builds, unkey, key, check, SLOTS
LEAD = {"rifle": 175, "gatling": 165, "shotgun": 140, "hook": 105}; FAR = {"rifle": 26, "gatling": 20, "shotgun": 11, "hook": 17}


class Pilot:
    def __init__(s, build, seed, swap=True): s.b, s.r, s.swap = build, random.Random(seed), swap

    def build(s, init): return s.b

    def start(s, m): s.side, s.flip, s.dodge, s.guard, s.rush = s.r.choice((1, -1)), 0.0, -9.0, -9.0, 0.0; s.b = m.get("my_build", s.b)

    def rebuild(s, m):                                              # 随便换一两件，让每局都不一样
        s.b = m["my_build"]
        if not s.swap: return s.b
        c = [b for b in all_builds() if 1 <= sum(b[k] != s.b[k] for k in SLOTS) <= 2]; return s.r.choice(c)

    def act(s, v):
        me, en, t, r = v["me"], v["enemy"], v["t"], s.r; x, _, z = me["pos"]; dx, dz = en["pos"][0] - x, en["pos"][2] - z; d = math.hypot(dx, dz) + 1e-6; nx, nz = dx / d, dz / d
        if t > s.flip: s.side *= r.choice((1, -1)); s.flip = t + r.uniform(1.2, 2.8); s.rush = r.random()
        gun, arm = s.b["left"], s.b["right"]; far = 12 if s.rush > 0.55 or me["overdrive"] >= 100 else FAR[gun]; k = max(-1.0, min(1.0, (d - far) / 6)); mx, mz = nx * k + nz * s.side * 0.9, nz * k - nx * s.side * 0.9
        for _, cx, cz, q, _h, _hp in v["covers"]:
            ex, ez = x - cx, z - cz; e = math.hypot(ex, ez) + 1e-6
            if e < q + 5 and mx * ex + mz * ez < 0: mx += ex / e * 1.2; mz += ez / e * 1.2
        if math.hypot(x, z) > v["ring"] - 6: mx, mz = -x, -z
        cool = me["heat"] < me["heatcap"] * 0.82; a = {"move": [mx, mz], "aim": "core", "lead": d / LEAD[gun], "left": v["los"] and d < 46 and cool, "back": v["los"] and d > 9 and me["heat"] < me["heatcap"] * 0.6}
        wind = en["melee"] == "windup" and d < 20; opening = en["stagger"] > 0.2 or en["overheated"] or en["melee"] == "recover"
        if arm == "shield":
            if wind or len(v["missiles"]) >= 3 or r.random() < 0.02: s.guard = t + 0.7
            a["right"] = t < s.guard or d < 9
        else: a["right"] = me["melee"] is not None or cool and d < 19 and (opening or wind and r.random() < 0.10 or r.random() < 0.045)
        if (en["charging"] is not None and en["charging"] > 0.8 and v["los"] or wind or len(v["missiles"]) >= 5) and t > s.dodge + 1.0:
            s.dodge = t
            if r.random() < 0.55: a["dash"] = [nz * s.side, -nx * s.side]; a["right"] = arm == "shield"
        a["jump"] = r.random() < 0.006; a["od"] = me["overdrive"] >= 100 and d < 24; return a


def run(j, out=None, names=("甲", "乙")): a, b, s = j; return play(Pilot(unkey(a), s), Pilot(unkey(b), s + 500), seed=s, replay=out, names=names)


def score(j):
    q = run(j)["rounds"]
    if len(q) < 3 or any(x["winner"] is None for x in q): return -99.0, j
    left = [max(x["core"]) for x in q]; parts = {p for x in q for b in x["builds"] for p in b.values()}
    return sum(1 - c for c in left) + (1 - left[2]) + len(parts) * 0.12 + 0.4 * (q[0]["winner"] != q[2]["winner"]) - sum(max(0, x["t"] - 62) + max(0, 32 - x["t"]) for x in q) * 0.05, j


def lively(x):                                                     # 复选：拼刀、掉部件、碎掩体多的更好看，出现的事件种类也算
    with tempfile.TemporaryDirectory() as d:
        c = collections.Counter()
        for q in run(x[1], d)["rounds"]:
            with gzip.open(q["replay"], "rt", encoding="utf-8") as f: c.update(e["k"] + (e.get("w", "") if e["k"] == "slash" else "") for e in json.load(f)["events"])
    return x[0] + 0.45 * min(3, c["clash"]) + 0.25 * min(4, c["break"]) + 0.2 * min(3, c["cover"]) + 0.12 * len(c), x[1]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("out"); ap.add_argument("--seed", type=int, default=7); ap.add_argument("--a", default="raptor-swift-blade-rifle-pod"); ap.add_argument("--b", default="biped-ranger-ram-gatling-rail"); ap.add_argument("--names", nargs=2, default=("甲", "乙")); ap.add_argument("--search", type=int, default=0); ap.add_argument("--jobs", type=int, default=2); g = ap.parse_args(); j = (g.a, g.b, g.seed)
    for k in j[:2]:
        if check(unkey(k)): sys.exit(f"{k}：{check(unkey(k))}")
    if g.search:
        r = random.Random(g.seed); K = [key(b) for b in all_builds()]
        with mp.Pool(g.jobs) as p: L = sorted(p.imap_unordered(score, [(r.choice(K), r.choice(K), r.randrange(1, 9000)) for _ in range(g.search)], chunksize=2), key=lambda x: (-x[0], x[1])); L = sorted(p.map(lively, L[:max(8, g.search // 6)], chunksize=1), key=lambda x: (-x[0], x[1]))
        for x in L[:5]: print(f"{x[0]:.2f}", *x[1])
        j = L[0][1]
    for i, x in enumerate(run(j, g.out, g.names)["rounds"]): print(f"第 {i + 1} 局 {x['t']:.0f} 秒，", " 对 ".join(key(b) for b in x["builds"]), "，胜者", "平" if x["winner"] is None else g.names[x["winner"]], "，核心剩", " ".join(f"{c:.0%}" for c in x["core"]))
