"""机甲擂台命令行：铺工作区、自检、互打、看 3D 回放。只用 Python 标准库。

  mecha-arena init 我的文件夹                 铺好参赛工作区，用你的 AI 打开它，说“开始 60 分钟机甲擂台挑战”
  mecha-arena check my_bot                    自检：引擎有没有被改、试跑有没有崩溃、超时、不合法配装
  mecha-arena fight botA botB --seeds 1-5 --open   左右换边互打，报胜率，并在浏览器里打开 3D 回放

不想装：uvx --from "git+https://github.com/AndsomeR1110/llm-game-bench.git#subdirectory=mecha-arena" mecha-arena ……
在参赛工作区里：python3 -m mecha.cli ……（Windows 上用 python）"""
import argparse, ast, collections, functools, http.server, json, math, os, re, shlex, shutil, subprocess, sys, tempfile, threading, time, webbrowser
from concurrent.futures import ProcessPoolExecutor
from . import kit
from .bots import ProcessBot
from .evaluate import parse_seeds
from .match import TIME_MS, BANK_MS, SLOTS, bot_command, bot_name, play_match, utf8
from .summary import load, summary
SHORT = {"sparring": "public/sparring_bot/sparring_bot.py", "starter": "public/starter/starter_bot.py", "sample": "public/sample_bot/sample_bot.py"}


# ---------- 启动 bot ----------
@functools.lru_cache(None)
def python():
    """给 bot 用的 Python：优先用本机原来的那个，不用 uvx 临时环境里的，免得 bot 误用到环境里装着的引擎"""
    b = getattr(sys, "_base_executable", None)
    return b if sys.prefix != sys.base_prefix and b and os.path.isfile(b) else sys.executable


def command(c):
    """选手写法 → (命令, 工作目录)。除了文件夹、.py 文件和整条命令，还可以写 sparring、starter、sample"""
    if c in SHORT and not os.path.exists(c): c = kit.pick(kit.root(), SHORT[c])
    cmd, cwd = bot_command(c)
    if isinstance(cmd, str):
        for q in (shlex.quote(sys.executable), subprocess.list2cmdline([sys.executable])):
            if cmd.startswith(q + " "): cmd = (subprocess.list2cmdline([python()]) if os.name == "nt" else shlex.quote(python())) + cmd[len(q):]; break
    else: cmd = [python() if x == sys.executable else x for x in cmd]
    return cmd, cwd


def title(c): return {"sparring": "陪练", "starter": "起手模板", "sample": "示例"}[c] if c in SHORT and not os.path.exists(c) else bot_name(c)


class Bot(ProcessBot):
    """多记一样东西：每条指令各用了多少毫秒（不算开局选配装，那一步限 3 秒）"""
    def __init__(self, *a, **k): self.ms = []; self.killed = False; ProcessBot.__init__(self, *a, **k)

    def ask(self, msg, accept, limit=None):
        t = time.perf_counter(); r = ProcessBot.ask(self, msg, accept, limit)
        if limit is None and msg["type"] == "tick" and r[0] == "ok": self.ms.append((time.perf_counter() - t) * 1000)
        return r

    def kill(self): self.killed = True; self.proc.kill()


def bout(pair, names, seed, replay=None, logs=None, limit=600.0):
    """打一场三局两胜，返回结果。卡死超过 limit 秒就把程序关掉，按崩溃算"""
    bots = []; w = None
    if logs: os.makedirs(logs, exist_ok=True)
    try:
        for i, (cmd, cwd) in enumerate(pair): bots.append(Bot(cmd, names[i], cwd, stderr_path=os.path.join(logs, ("left.log", "right.log")[i]) if logs else None, time_ms=TIME_MS, bank_ms=BANK_MS))
        w = threading.Timer(limit, lambda: [b.kill() for b in bots]); w.daemon = True; w.start()
        r = play_match(bots, seed, names, replay)
        for i, b in enumerate(bots): r["status"][i].update(slow=sum(x >= TIME_MS for x in b.ms), top=max(b.ms, default=0.0), mean=sum(b.ms) / max(1, len(b.ms)), hung=b.killed)
        return r
    finally:
        if w: w.cancel()
        for b in bots: b.close()


# ---------- init ----------
def cmd_init(a):
    d = os.path.abspath(a.dir); b = kit.busy(d)
    if b: sys.exit(f"{d} 里已经有东西了（{'、'.join(b[:4])}），换个空文件夹")
    fs = kit.files(); kit.write(d, fs); py = "python" if os.name == "nt" else "python3"
    print(f"铺好了：{d}，{len(fs)} 个文件\n\n下一步：用你的 AI（Claude Code、Codex、Cursor 之类）打开这个文件夹，对它说：\n\n    开始 60 分钟机甲擂台挑战\n\n想自己先跑一场：cd 到这个文件夹，运行 {py} -m mecha.cli fight my_bot sparring --seeds 1 --open")


def cmd_clock(a):
    p = "start_time.json"
    try:
        with open(p, encoding="utf-8") as f: d = json.load(f)
        t, m = float(d["start"]), a.minutes or float(d.get("minutes", 60))
    except (OSError, ValueError, KeyError, TypeError): t, m = time.time(), a.minutes or 60; open_new = True
    else: open_new = False
    if open_new or a.minutes:
        with open(p, "w", encoding="utf-8") as f: json.dump(dict(start=t, minutes=m, readable=time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t))), f, ensure_ascii=False)
    u = (time.time() - t) / 60; print(f"开始于 {time.strftime('%H:%M:%S', time.localtime(t))}，已过 {u:.1f} 分钟，" + (f"还剩 {m - u:.1f} 分钟" if u < m else f"已经超过 {m:g} 分钟，该交卷了"))


# ---------- check ----------
def outside(d):
    """粗看一遍 bot 的源码，找第三方库和指向外面的快捷方式。只是提醒，挡不住有意隐藏的写法"""
    std = set(getattr(sys, "stdlib_module_names", ())); own = {os.path.splitext(x)[0] for x in os.listdir(d)}; lib = set(); link = []
    for r, ds, fs in os.walk(d):
        ds[:] = [x for x in ds if x not in ("__pycache__", "node_modules", ".git")]
        for f in fs + ds:
            p = os.path.join(r, f)
            if os.path.islink(p) and not os.path.realpath(p).startswith(os.path.realpath(d) + os.sep): link.append(os.path.relpath(p, d))
            if f.endswith(".py") and os.path.isfile(p):
                try: tr = ast.parse(kit.read(p))
                except (SyntaxError, ValueError): continue
                for n in ast.walk(tr):
                    for m in [x.name for x in n.names] if isinstance(n, ast.Import) else [n.module or ""] if isinstance(n, ast.ImportFrom) and not n.level else []:
                        m = m.split(".")[0]
                        if m and m not in own and (m not in std if std else m == "mecha"): lib.add(m)
    return sorted(lib), sorted(link)


def cmd_check(a):
    t0 = time.time(); d = os.path.abspath(a.bot); bad = []; R = lambda ok, s: (print(("✓ " if ok else "✗ ") + s), None if ok else bad.append(s)); note = lambda s: print("！" + s)
    if not os.path.isdir(d): sys.exit(f"{d} 不是文件夹。check 要的是 bot 文件夹，里面有 bot.py 或者 run.txt")
    print(f"自检 {d}\n")
    ws = os.path.abspath(a.workspace) if a.workspace else next((p for p in (os.path.dirname(d), d, os.path.dirname(os.path.dirname(d)), os.getcwd()) if os.path.isfile(os.path.join(p, "mecha", "sim.py")) or os.path.isfile(os.path.join(p, kit.SUMS))), None)
    if ws is None: note("没找到这个 bot 的工作区（旁边没有 mecha/），引擎有没有被改没法查。用 --workspace 指给我")
    else:
        x, more, same = kit.verify(ws)
        R(not x, "引擎没有被改：mecha/ 的 SHA-256 全部对得上" if not x else f"引擎被改过，或者和这份工具不是同一个版本：{'、'.join(x)}")
        if more: note(f"mecha/ 里多了不认识的东西：{'、'.join(more[:5])}")
        if same: note("现在是拿工作区自己的清单比，清单也能被一起改掉，只能发现手滑。要防有意改动，请在外面用 uvx 跑这条命令")
    if not (os.path.isfile(os.path.join(d, "bot.py")) or os.path.isfile(os.path.join(d, "run.txt"))): R(False, "找不到入口：文件夹里要有 bot.py，或者 run.txt"); return done(bad, t0)
    lib, link = outside(d)
    if "mecha" in lib: note("代码里用到了引擎 mecha，正式评分时 bot 只能读自己文件夹里的文件，这一句会失败"); lib.remove("mecha")
    if lib: note(f"代码里用到了标准库以外的 {'、'.join(lib)}，评分的电脑上不一定有")
    if link: R(False, f"有快捷方式指到了文件夹外面：{'、'.join(link[:5])}")
    seeds = parse_seeds(a.seeds); n = len(seeds) * 2; tot = collections.Counter(); top = 0.0; mean = []; W = [0, 0, 0]; notes = []; errs = ""
    os.environ.pop("PYTHONPATH", None)                                # 免得 bot 借到工作区的引擎
    print(f"\n复制到一个临时文件夹里试跑，对陪练打 {n} 场三局两胜……", flush=True)
    with tempfile.TemporaryDirectory(prefix="mecha_check_", ignore_cleanup_errors=True) if sys.version_info >= (3, 10) else tempfile.TemporaryDirectory(prefix="mecha_check_") as tmp:
        c = os.path.join(tmp, "bot"); shutil.copytree(d, c, symlinks=True, ignore=shutil.ignore_patterns("__pycache__", ".git")); me = command(c); foe = command("sparring"); k = 0; retry = 0
        J = [(s, z) for s in seeds for z in (0, 1)]
        while k < n:
            s, z = J[k]; lg = os.path.join(tmp, "log", str(k)); nm = [os.path.basename(d) or "bot", "陪练"]; r = bout([me, foe] if z == 0 else [foe, me], nm if z == 0 else nm[::-1], s, logs=lg, limit=a.limit); q = r["status"][z]; clean = not (q["timeout"] or q["malformed"] or q["crashed"] or r["notes"][z])
            if clean and 0 < q["slow"] <= 3 and retry < 2: retry += 1; note(f"种子 {s} 有 {q['slow']} 次超过 {TIME_MS} 毫秒（最慢 {q['top']:.0f}），可能是电脑刚好在忙，重打一次"); continue
            for x in ("ok", "timeout", "malformed", "crashed", "slow"): tot[x] += q[x]
            tot["hung"] += q["hung"]; top = max(top, q["top"]); mean.append(q["mean"]); notes += r["notes"][z]; W[1 if r["winner"] is None else 0 if r["winner"] == z else 2] += 1; k += 1
            print(f"  种子 {s} {'左边' if z == 0 else '右边'}：{'平' if r['winner'] is None else '胜' if r['winner'] == z else '负'} {r['wins'][z]}:{r['wins'][1 - z]}", flush=True)
            if (q["crashed"] or q["malformed"]) and not errs:
                with open(os.path.join(lg, ("left.log", "right.log")[z]), "rb") as f: errs = f.read()[-1500:].decode("utf-8", "replace").strip()
            if q["crashed"] or q["timeout"] > 20: break
    print(); R(not tot["crashed"], "没有崩溃" if not tot["crashed"] else "程序中途退出了" if not tot["hung"] else f"程序卡住不动，超过 {a.limit:.0f} 秒被关掉")
    R(not tot["timeout"] and not tot["slow"], f"没有超时，每次都在 {TIME_MS} 毫秒以内" if not tot["timeout"] and not tot["slow"] else f"超时 {tot['timeout']} 次，另有 {tot['slow']} 次超过 {TIME_MS} 毫秒（靠备用时间撑过去的）")
    R(not tot["malformed"], "回答格式都对" if not tot["malformed"] else f"回答格式错了 {tot['malformed']} 次"); R(not notes, "配装都合法" if not notes else f"配装有问题 {len(notes)} 次：{notes[0]}")
    print(f"\n回答 {tot['ok']} 次，平均 {sum(mean) / max(1, len(mean)):.1f} 毫秒，最慢 {top:.1f} 毫秒。对陪练 {W[0]} 胜 {W[1]} 平 {W[2]} 负（只试了几场，不代表水平）")
    if top > 30 and not tot["slow"]: note("最慢一次超过 30 毫秒，换台慢一点的电脑可能会超时")
    if errs: print("\n程序最后打印的错误：\n" + "\n".join("  " + l for l in errs.splitlines()[-12:]))
    return done(bad, t0)


def done(bad, t0): print(f"\n{'自检通过' if not bad else f'没通过，有 {len(bad)} 项要改'}，用时 {time.time() - t0:.0f} 秒"); return 1 if bad else 0


# ---------- fight ----------
def _job(j):
    k, pair, names, seed, seat, out = j
    try:
        r = bout(pair if seat == 0 else pair[::-1], names if seat == 0 else names[::-1], seed, out and os.path.join(out, "replays", f"m{k:03d}"), out and os.path.join(out, "logs", f"m{k:03d}"))
        return dict(k=k, seed=seed, seat=seat, score=0.5 if r["winner"] is None else float(r["winner"] == seat), wins=[r["wins"][seat], r["wins"][1 - seat]], notes=[r["notes"][seat], r["notes"][1 - seat]], status=[r["status"][seat], r["status"][1 - seat]],
                    rounds=[dict(t=q["t"], end=q["end"], winner=None if q["winner"] is None else int(q["winner"] != seat), core=[q["core"][seat], q["core"][1 - seat]], builds=["-".join(q["builds"][i][s] for s in SLOTS) for i in (seat, 1 - seat)], replay=q.get("replay")) for q in r["rounds"]])
    except Exception as e: return dict(k=k, seed=seed, seat=seat, score=None, error=f"{type(e).__name__}：{e}")


def cmd_fight(a):
    pair = [command(a.a), command(a.b)]; N = [title(a.a), title(a.b)]
    if N[0] == N[1]:
        P = [os.path.basename(os.path.dirname(os.path.abspath(x.rstrip("/\\")))) for x in (a.a, a.b)]; N = [f"{p}/{n}" for p, n in zip(P, N)] if P[0] != P[1] else [N[0] + "_A", N[1] + "_B"]
    seeds = parse_seeds(a.seeds); keep = a.open or not a.no_replay; safe = lambda s: re.sub(r'[\\/:*?"<>|\s]+', "_", s); out = os.path.abspath(a.out or os.path.join("fights", f"{safe(a.a if a.a in SHORT else N[0])}_vs_{safe(a.b if a.b in SHORT else N[1])}_{time.strftime('%m%d_%H%M%S')}"))
    if kit.busy(out): sys.exit(f"{out} 里已经有东西了，换个 --out")
    os.makedirs(out, exist_ok=True); J = [(i + 1, pair, N, s, z, out if keep else None) for i, (s, z) in enumerate((s, z) for s in seeds for z in (0, 1))]; G = []; jobs = max(1, a.jobs or min(4, (os.cpu_count() or 2) // 2))
    print(f"{N[0]} 对 {N[1]}：{len(seeds)} 个种子，左右各一场，共 {len(J)} 场\n", flush=True)
    with ProcessPoolExecutor(max_workers=jobs) as ex:
        for g in ex.map(_job, J):
            G.append(g)
            print(f"第 {g['k']} 场 种子 {g['seed']} {N[0]} 在{'左' if g['seat'] == 0 else '右'}边：" + (f"没打成，{g['error']}" if g["score"] is None else f"{'平' if g['score'] == 0.5 else N[g['score'] < 0.5] + ' 胜'} {g['wins'][0]}:{g['wins'][1]}　" + "，".join(f"第 {i + 1} 局{'平' if q['winner'] is None else N[q['winner']]}（{q['t']:.0f} 秒）" for i, q in enumerate(g["rounds"]))), flush=True)
    ok = [g for g in G if g["score"] is not None]; n = max(1, len(ok)); p = sum(g["score"] for g in ok) / n; e = math.sqrt(max(p * (1 - p), 0.0625) / n); w = [sum(g["score"] == 1 for g in ok), sum(g["score"] == 0 for g in ok)]
    L = [f"{N[0]} {w[0]} 胜 {len(ok) - sum(w)} 平 {w[1]} 负，胜率 {p:.0%}（误差大约 ±{e:.0%}），小局 {sum(g['wins'][0] for g in ok)}:{sum(g['wins'][1] for g in ok)}"]
    if len(ok) < 100: L.append(f"只打了 {len(ok)} 场，要分出真实高低建议打 100 场以上，例如 --seeds 1-50")
    for i in (0, 1):
        c = {k: sum(g["status"][i][k] for g in ok) for k in ("timeout", "malformed", "crashed")}; m = sum(len(g["notes"][i]) for g in ok); x = [t for t in (c["crashed"] and "中途崩溃过", c["timeout"] and f"超时 {c['timeout']} 次", c["malformed"] and f"格式错 {c['malformed']} 次", m and f"配装不合法 {m} 次") if t]
        L.append(f"{N[i]}：{'，'.join(x) or '没有崩溃、超时、格式错和不合法配装'}，最慢一次回答 {max([g['status'][i]['top'] for g in ok] or [0]):.0f} 毫秒")
    print("\n" + "\n".join(L))
    if keep:
        T = [f"# {N[0]} 对 {N[1]}", "", *L, "", "| 场 | 种子 | " + N[0] + " 在 | 结果 | 小局 |", "|---|---|---|---|---|"] + [f"| {g['k']} | {g['seed']} | {'左' if g['seat'] == 0 else '右'} | {'平' if g['score'] == 0.5 else N[g['score'] < 0.5] + ' 胜'} | {g['wins'][0]}:{g['wins'][1]} |" for g in ok]; lst = []
        for g in ok:
            rs = []; T += ["", f"## 第 {g['k']} 场，种子 {g['seed']}", ""]
            for i, q in enumerate(g["rounds"]): u = f"replays/m{g['k']:03d}/{os.path.basename(q['replay'])}"; rs.append(dict(url=u, name=f"m{g['k']:03d}_r{i + 1}")); T += [f"回放：{u}", "", "```text", summary(load(q["replay"])), "```", ""]; q["replay"] = u
            lst.append(dict(title=f"第 {g['k']} 场 种子 {g['seed']}：{N[0]} {g['wins'][0]}:{g['wins'][1]} {N[1]}", rounds=rs))
        for f, x in (("report.md", "\n".join(T)), ("list.json", json.dumps(lst, ensure_ascii=False))):
            with open(os.path.join(out, f), "w", encoding="utf-8") as h: h.write(x)
        shutil.copy(kit.pick(kit.root(), "viewer.html", "viewer/mecha_viewer.html"), os.path.join(out, "viewer.html"))
    with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as h: json.dump(dict(a=N[0], b=N[1], score=p, stderr=e, matches=G), h, ensure_ascii=False, indent=1)
    print(f"\n结果在 {out}" + ("\n  report.md 是逐局文字战报，replays/ 是回放。加 --open 可以直接在浏览器里看，看旧的用 mecha-arena watch 文件夹" if keep and not a.open else ""))
    if a.open and ok: watch(out, a.port, not a.no_browser)
    return 0 if ok and len(ok) == len(G) else 1


# ---------- 本机看回放 ----------
def server(out, port=0):
    """只监听 127.0.0.1，只给播放器、对局清单和这批回放，别的文件一律不给"""
    real = os.path.realpath(out); ok = {"/viewer.html": ("viewer.html", "text/html; charset=utf-8"), "/list.json": ("list.json", "application/json")}
    with open(os.path.join(out, "list.json"), encoding="utf-8") as f:
        for b in json.load(f):
            for r in b["rounds"]:
                if os.path.realpath(os.path.join(real, r["url"])).startswith(real + os.sep): ok["/" + r["url"]] = (r["url"], "application/gzip")

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(s):
            f = ok.get(s.path.split("?")[0]); h = (s.headers.get("Host") or "").rsplit(":", 1)[0]
            if not f or h not in ("127.0.0.1", "localhost"): s.send_error(404); return
            with open(os.path.join(real, f[0]), "rb") as g: b = g.read()
            s.send_response(200); s.send_header("Content-Type", f[1]); s.send_header("Content-Length", str(len(b))); s.send_header("Cache-Control", "no-store"); s.end_headers(); s.wfile.write(b)

        def log_message(s, *a): pass
    q = http.server.ThreadingHTTPServer(("127.0.0.1", port), H); q.daemon_threads = True; return q


def watch(out, port=0, browser=True):
    if not os.path.isfile(os.path.join(out, "list.json")): sys.exit(f"{out} 里没有 list.json，要给 fight 生成的结果文件夹")
    s = server(out, port); u = f"http://127.0.0.1:{s.server_address[1]}/viewer.html?list=list.json"; print(f"\n3D 回放：{u}\n看完按 Ctrl+C 关掉", flush=True)
    if browser: threading.Timer(0.3, webbrowser.open, (u,)).start()
    try: s.serve_forever()
    except KeyboardInterrupt: print("\n关掉了")
    finally: s.server_close()


def main(argv=None):
    utf8(); ap = argparse.ArgumentParser(prog="mecha-arena", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sp = ap.add_subparsers(dest="cmd", metavar="命令"); sp.required = True
    q = sp.add_parser("init", help="铺好参赛工作区"); q.add_argument("dir", help="空文件夹，没有就新建"); q.set_defaults(f=cmd_init)
    q = sp.add_parser("check", help="自检一个 bot 文件夹"); q.add_argument("bot"); q.add_argument("--workspace", help="参赛工作区，默认就在 bot 旁边找"); q.add_argument("--seeds", default="1-2", help="试跑用的种子，默认 1-2，左右各一场"); q.add_argument("--limit", type=float, default=240, help="一场最多等几秒"); q.set_defaults(f=cmd_check)
    q = sp.add_parser("fight", help="两个 bot 左右换边互打"); q.add_argument("a"); q.add_argument("b", help="文件夹、.py 文件或整条命令，也可以写 sparring、starter、sample"); q.add_argument("--seeds", default="1-5"); q.add_argument("--jobs", type=int, default=0, help="同时打几场，默认是核数的一半，最多 4"); q.add_argument("--out", help="结果放哪，默认 fights/ 下新建"); q.add_argument("--open", action="store_true", help="打完在浏览器里看 3D 回放"); q.add_argument("--no-browser", action="store_true", help="和 --open 一起用：只起本机服务，不开浏览器"); q.add_argument("--port", type=int, default=0); q.add_argument("--no-replay", action="store_true", help="不存回放和逐局战报，打很多场时用"); q.set_defaults(f=cmd_fight)
    q = sp.add_parser("watch", help="再看一次以前 fight 的回放"); q.add_argument("dir"); q.add_argument("--port", type=int, default=0); q.add_argument("--no-browser", action="store_true"); q.set_defaults(f=lambda a: watch(os.path.abspath(a.dir), a.port, not a.no_browser))
    q = sp.add_parser("clock", help="记开始时间，看还剩几分钟"); q.add_argument("--minutes", type=float); q.set_defaults(f=cmd_clock)
    a = ap.parse_args(argv); return a.f(a) or 0


if __name__ == "__main__": sys.exit(main())
