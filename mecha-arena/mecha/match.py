"""一场比赛：三局两胜，局间可以换零件。

  python3 -m mecha.match --seed 1 --bot "python3 我的bot.py" --bot public/sparring_bot/sparring_bot.py --replay replays/

每局一个回放文件（seed1_r1.json.gz ……），用播放器打开。"""
import argparse, gzip, json, os, re, shlex, shutil, subprocess, sys
from .bots import ProcessBot
from .parts import BUDGET, SPARE_HP, SLOTS, LEGS, CORES, WEAPONS, ARENA, RULES, OPTIONS, check
from .sim import Match, DECIDE

DEFAULT = dict(legs="biped", core="ranger", right="blade", left="rifle", back="pod")
TIME_MS, BANK_MS, BUILD_S = 50, 10000, 3.0
PARTS_OK = ("core", "head", "right", "left", "legs", "back")


def rnd(o):
    if isinstance(o, float): return round(o, 3)
    if isinstance(o, dict): return {k: rnd(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [rnd(v) for v in o]
    return o


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and -1e6 < x < 1e6


def clean(o):
    """把选手的指令过一遍，认不得的字段丢掉，坏值当没写。"""
    c = {}
    if not isinstance(o, dict): return c
    for k in ("move", "dash"):
        v = o.get(k)
        if isinstance(v, (list, tuple)) and len(v) == 2 and num(v[0]) and num(v[1]): c[k] = (float(v[0]), float(v[1]))
    for k in ("jump", "hover", "left", "right", "back", "od"):
        if o.get(k) is True or o.get(k) == 1: c[k] = True
    if o.get("aim") in PARTS_OK: c["aim"] = o["aim"]
    if num(o.get("lead")): c["lead"] = max(0.0, min(1.0, float(o["lead"])))
    return c


def swapped(old, new):
    return sum(old[s] != new[s] for s in SLOTS)


def init_msg(seat):
    return dict(type="init", game="mecha-arena", seat=seat, rounds=RULES["rounds"], swap=RULES["swap"], time_ms=TIME_MS, bank_ms=BANK_MS, tick_ms=DECIDE * 1000 / 60,
                budget=BUDGET, spare_hp=SPARE_HP, options=OPTIONS, legs=LEGS, cores=CORES, weapons=WEAPONS, arena=ARENA, rules=RULES)


def play_match(bots, seed=0, names=("A", "B"), replay=None, rounds=None):
    """打一场。bots 是两个 ProcessBot 或 LocalBot。返回结果 dict。"""
    rounds = rounds or RULES["rounds"]; need = rounds // 2 + 1
    builds, notes = [None, None], [[], []]
    for i, b in enumerate(bots):
        st, o = b.ask(init_msg(i), lambda o: isinstance(o, dict) and o.get("type") == "ready", BUILD_S)
        nb = {s: (o.get("build") or {}).get(s) for s in SLOTS} if o and isinstance(o.get("build"), dict) else None
        why = check(nb) if nb else f"没有收到配装（{st}）"
        if why: notes[i].append(f"开局配装不合法，改用默认配装：{why}"); nb = dict(DEFAULT)
        builds[i] = nb
    wins, margin, rows = [0, 0], 0.0, []
    for r in range(1, rounds + 1):
        m = Match(builds, [None, None], seed=seed * 100 + r if seed else 0, record=replay is not None)
        cov = [{k: c[k] for k in ("id", "kind", "x", "z", "r", "h", "hp")} for c in m.covers]
        for i, b in enumerate(bots): b.tell(dict(type="round", round=r, seat=i, my_build=builds[i], enemy_build=builds[1 - i], wins=[wins[i], wins[1 - i]], covers=cov))
        last = [{}, {}]; n = [0]

        def make(i, m=m):
            def f(v):
                k = v["n"] = m.tick
                def accept(o):
                    if not isinstance(o, dict): return False
                    q = o.get("n", k)
                    return True if q == k else None if isinstance(q, int) and q < k else False
                b = bots[i]
                st, o = b.ask(rnd(v) if isinstance(b, ProcessBot) else v, accept)
                if st == "ok": last[i] = clean(o)
                else: last[i] = {k: x for k, x in last[i].items() if k not in ("dash", "jump", "od")}
                return last[i]
            return f
        m.pilots = [make(0), make(1)]
        m.run()
        f = [x.hp["core"] / x.hp0["core"] for x in m.m]
        margin += f[0] - f[1]
        before = list(wins)
        if m.winner is not None: wins[m.winner] += 1
        row = dict(round=r, builds=[dict(b) for b in builds], winner=m.winner, end=m.end, t=round(m.end_t, 2), core=[round(x, 3) for x in f], dealt=[round(x.dealt) for x in m.m])
        rows.append(row)
        if replay:
            os.makedirs(replay, exist_ok=True); p = os.path.join(replay, f"seed{seed}_r{r}.json.gz"); row["replay"] = p
            with gzip.open(p, "wt", encoding="utf-8") as fh: json.dump(m.replay(names, dict(seed=seed, round=r, rounds=rounds, wins=before)), fh, separators=(",", ":"), ensure_ascii=False)
        done = max(wins) >= need or r == rounds
        new = [None, None]
        for i, b in enumerate(bots):
            w = "draw" if m.winner is None else "me" if m.winner == i else "enemy"
            msg = dict(type="round_end", round=r, winner=w, end=m.end, t=m.end_t, wins=[wins[i], wins[1 - i]], my_build=builds[i], enemy_build=builds[1 - i],
                       my_core=f[i], enemy_core=f[1 - i], my_dealt=m.m[i].dealt, enemy_dealt=m.m[1 - i].dealt, more=not done)
            if done: b.tell(rnd(msg)); continue
            st, o = b.ask(rnd(msg), lambda o: isinstance(o, dict) and o.get("type") == "build", BUILD_S)
            nb = {s: o["build"].get(s) for s in SLOTS} if o and isinstance(o.get("build"), dict) else None
            if nb is None: notes[i].append(f"第 {r} 局后没有收到配装（{st}），沿用原来的"); continue
            why = check(nb) or (f"换了 {swapped(builds[i], nb)} 件，最多 {RULES['swap']} 件" if swapped(builds[i], nb) > RULES["swap"] else None)
            if why: notes[i].append(f"第 {r} 局后的配装不合法，沿用原来的：{why}")
            else: new[i] = nb
        if done: break
        builds = [new[i] or builds[i] for i in (0, 1)]
    w = 0 if wins[0] > wins[1] else 1 if wins[1] > wins[0] else None
    if w is None and abs(margin) > 1e-3: w = 0 if margin > 0 else 1
    for i, b in enumerate(bots): b.tell(dict(type="end", winner="draw" if w is None else "me" if w == i else "enemy"))
    return dict(seed=seed, winner=w, wins=wins, rounds=rows, notes=notes, status=[dict(b.stats) for b in bots])


def bot_command(c):
    """把选手写法变成 (命令, 工作目录)。三种写法都行：
    文件夹：里面有 bot.py 就用当前的 Python 跑它；用别的语言就放一个 run.txt，写一行启动命令。命令在这个文件夹里运行
    某个 .py 文件：用当前的 Python 跑
    整条命令：开头的 python3、python、py 会换成当前的 Python"""
    if isinstance(c, (tuple, list)): return c
    p = os.path.abspath(os.path.expanduser(c.strip().strip('"')))
    if os.path.isdir(p):
        r = os.path.join(p, "run.txt")
        if os.path.exists(r): return bot_command(open(r, encoding="utf-8-sig").read().strip())[0], p
        if os.path.exists(os.path.join(p, "bot.py")): return [sys.executable, os.path.join(p, "bot.py")], p
        raise SystemExit(f"{p} 里没有 bot.py，也没有 run.txt")
    if os.path.isfile(p) and p.endswith(".py"): return [sys.executable, p], None
    w = c.strip().split()
    if not w or len(w) == 1 and not shutil.which(w[0]): raise SystemExit(f"找不到：{c}（要写 bot 文件夹、.py 文件或者整条启动命令）")
    me = subprocess.list2cmdline([sys.executable]) if os.name == "nt" else shlex.quote(sys.executable)
    return re.sub(r"^(python3?|py)(\.exe)?(?=\s)", lambda m: me, c.strip()), None


def bot_name(c):
    """从选手写法里取个名字：文件夹名，或者程序文件名"""
    c = c.strip().strip('"').rstrip("/\\")
    if not os.path.exists(c): c = c.split()[-1].strip('"')
    c = os.path.abspath(c); n = os.path.basename(c)
    if not os.path.isdir(c): n = os.path.splitext(n)[0]           # 文件夹名里的点要留着，例如 v1.5
    return n if n not in ("bot", "main", "my_bot") or os.path.isdir(c) else os.path.basename(os.path.dirname(c)) or n


def utf8():
    """Windows 上把输出改成 UTF-8，免得中文报错"""
    for s in (sys.stdout, sys.stderr):
        try: s.reconfigure(encoding="utf-8", errors="replace")
        except Exception: pass


def play_processes(cmds, seed, names, replay=None, logs=None):
    if logs: os.makedirs(logs, exist_ok=True)
    bots = []
    try:
        for i, c in enumerate(cmds): bots.append(ProcessBot(*(lambda q: (q[0], names[i], q[1]))(bot_command(c)), stderr_path=os.path.join(logs, f"seed{seed}_{i}.log") if logs else None, time_ms=TIME_MS, bank_ms=BANK_MS))
        return play_match(bots, seed, names, replay)
    finally:
        for b in bots: b.close()


def main(argv=None):
    utf8()
    ap = argparse.ArgumentParser(description="打一场机甲擂台（三局两胜）")
    ap.add_argument("--bot", action="append", required=True); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--names", nargs=2); ap.add_argument("--replay", help="回放文件夹"); ap.add_argument("--logs", help="选手 stderr 文件夹")
    a = ap.parse_args(argv)
    if len(a.bot) != 2: ap.error("要给两个 --bot")
    names = a.names or [bot_name(c) for c in a.bot]
    r = play_processes(a.bot, a.seed, names, a.replay, a.logs)
    for q in r["rounds"]:
        print(f"第 {q['round']} 局：{'平局' if q['winner'] is None else names[q['winner']] + ' 胜'}，{q['t']} 秒，核心剩 {q['core'][0]:.0%} / {q['core'][1]:.0%}")
        for i in (0, 1): print(f"   {names[i]}：{'-'.join(q['builds'][i][s] for s in SLOTS)}")
    print("整场：", "平" if r["winner"] is None else names[r["winner"]] + " 胜", r["wins"])
    for i in (0, 1):
        for x in r["notes"][i]: print("注意", names[i], x)
        s = r["status"][i]; print(f"{names[i]}：回答 {s['ok']} 次，超时 {s['timeout']}，格式错 {s['malformed']}，崩溃 {s['crashed']}，最慢 {s['max_ms']:.1f} 毫秒")


if __name__ == "__main__":
    main()
