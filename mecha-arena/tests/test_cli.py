"""命令行工具的测试：python3 tests/test_cli.py。每种坏 bot 都要被 check 拦下来。"""
import http.client, json, os, shutil, subprocess, sys, tempfile, threading
R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, R)
from mecha import cli, kit
STARTER = kit.read(os.path.join(R, "public", "starter", "starter_bot.py")).decode("utf-8")
READY = 'import json,sys,time\nB={"legs":"biped","core":"ranger","right":"blade","left":"rifle","back":"pod"}\nfor l in sys.stdin:\n    m=json.loads(l);k=m["type"]\n'
BOTS = {  # 名字: (源码, 检查结果里必须出现的字)
    "good": (STARTER, "自检通过"),
    "crash": (READY + '    if k=="init": print(json.dumps({"type":"ready","build":B}),flush=True)\n    elif k=="tick" and m["n"]>90: raise RuntimeError("boom")\n    elif k=="tick": print(json.dumps({"n":m["n"]}),flush=True)\n', "✗ 程序中途退出了"),
    "syntax": ("def (:\n", "✗ 程序中途退出了"),
    "slow": (READY + '    if k=="init": print(json.dumps({"type":"ready","build":B}),flush=True)\n    elif k=="tick": time.sleep(0.07 if m["n"]%10==0 else 0); print(json.dumps({"n":m["n"]}),flush=True)\n    elif k=="round_end": print(json.dumps({"type":"build","build":B}),flush=True)\n', "✗ 超时 0 次，另有"),
    "timeout": (READY + '    if k=="init": print(json.dumps({"type":"ready","build":B}),flush=True)\n', "✗ 超时"),
    "stuck": ('import time\ntime.sleep(999)\n', "✗ "),
    "garbage": (READY + '    if k=="init": print(json.dumps({"type":"ready","build":B}),flush=True)\n    elif k=="tick": print("hello",flush=True)\n    elif k=="round_end": print(json.dumps({"type":"build","build":B}),flush=True)\n', "✗ 回答格式错了"),
    "illegal": (STARTER.replace('"core": "ranger", "right": "blade"', '"core": "bulwark", "right": "ram"'), "✗ 配装有问题"),
}


def tool(*a, cwd=None, mod=R):
    """像用户那样在外面跑命令，用的是 mod 里的那份工具"""
    e = dict(os.environ, PYTHONPATH=mod, PYTHONIOENCODING="utf-8"); p = subprocess.run([sys.executable, "-m", "mecha.cli", *a], cwd=cwd or tempfile.gettempdir(), env=e, stdout=subprocess.PIPE, stderr=subprocess.STDOUT); return p.returncode, p.stdout.decode("utf-8")


def space(d):
    ws = os.path.join(d, "工作 区"); c, o = tool("init", ws); assert c == 0, o; return ws


def test_init():
    with tempfile.TemporaryDirectory() as d:
        ws = space(d); have = {os.path.relpath(os.path.join(r, f), ws).replace(os.sep, "/") for r, _, fs in os.walk(ws) for f in fs}; assert have == set(kit.files()), have
        c, o = tool("init", ws); assert c and "已经有东西" in o
        a = os.path.join(d, "again"); c, o = tool("init", a, cwd=ws, mod=ws); assert c == 0, o                      # 参赛包自己也能再铺一份一样的
        for k, b in kit.files().items(): assert kit.read(os.path.join(a, *k.split("/"))) == b, k


def test_check():
    with tempfile.TemporaryDirectory() as d:
        ws = space(d)
        for n, (src, want) in BOTS.items():
            b = os.path.join(ws, n); os.makedirs(b)
            with open(os.path.join(b, "bot.py"), "w", encoding="utf-8") as f: f.write(src)
            c, o = tool("check", b, "--seeds", "1", "--limit", "25"); assert want in o and (c == 0) == (n == "good"), (n, c, o); print("  ", n, "→", want)


def test_tamper():
    with tempfile.TemporaryDirectory() as d:
        ws = space(d); b = os.path.join(ws, "my_bot"); p = os.path.join(ws, "mecha", "parts.py"); t = kit.read(p)
        with open(p, "wb") as f: f.write(t.replace(b"\n", b"\r\n"))                                                  # 只有换行变了，不算改
        assert kit.verify(ws)[:2] == ([], [])
        with open(p, "wb") as f: f.write(t + b"\n# x\n")
        c, o = tool("check", b, "--seeds", "1"); assert c and "✗ 引擎被改过" in o and "parts.py" in o
        c, o = tool("check", b, "--seeds", "1", cwd=ws, mod=ws); assert c and "parts.py" in o                          # 工作区自己的工具也能发现
        s = os.path.join(ws, kit.SUMS); u = kit.read(s).decode().replace([l for l in kit.read(s).decode().splitlines() if l.endswith("parts.py")][0], kit.sha(p) + "  mecha/parts.py")
        with open(s, "w") as f: f.write(u)
        c, o = tool("check", b, "--seeds", "1", cwd=ws, mod=ws); assert c == 0 and "只能发现手滑" in o                  # 清单一起改掉，工作区自己的工具就发现不了
        c, o = tool("check", b, "--seeds", "1"); assert c and "parts.py" in o                                          # 外面的工具还是能发现


def test_fight():
    with tempfile.TemporaryDirectory() as d:
        a, b, out = os.path.join(d, "model-v1.5"), os.path.join(d, "x", "my_bot"), os.path.join(d, "out")
        for p in (a, b):
            os.makedirs(p)
            with open(os.path.join(p, "bot.py"), "w", encoding="utf-8") as f: f.write(STARTER)
        c, o = tool("fight", a, "sparring", "--seeds", "1-2", "--out", out); assert c == 0 and "model-v1.5 对 陪练" in o and "共 4 场" in o, o
        l = json.load(open(os.path.join(out, "list.json"), encoding="utf-8")); assert len(l) == 4 and all(os.path.isfile(os.path.join(out, r["url"])) for m in l for r in m["rounds"]) and "第 4 场" in open(os.path.join(out, "report.md"), encoding="utf-8").read()
        s = cli.server(out); threading.Thread(target=s.serve_forever, daemon=True).start(); assert s.server_address[0] == "127.0.0.1"

        def get(p, host=None): h = http.client.HTTPConnection("127.0.0.1", s.server_address[1]); h.request("GET", p, headers={"Host": host} if host else {}); r = h.getresponse(); return r.status, r.read()
        assert get("/viewer.html?list=list.json")[0] == 200 and get("/" + l[0]["rounds"][0]["url"])[1][:2] == b"\x1f\x8b" and json.loads(get("/list.json")[1]) == l
        for p in ("/", "/result.json", "/../model-v1.5/bot.py", "/%2e%2e/x", "/logs/m001/left.log"): assert get(p)[0] == 404, p
        assert get("/list.json", "evil.example:80")[0] == 404; s.shutdown()
        c, o = tool("fight", a, os.path.join(d, "没有")); assert c and "找不到" in o


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("通过", k)
