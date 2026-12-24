"""参赛包：列出里面有哪些文件，铺到文件夹，算引擎的校验值。命令行工具、Release 压缩包、pip 安装包都从这里取同一份清单。"""
import hashlib, os
HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = ("__init__.py", "bots.py", "evaluate.py", "local.py", "match.py", "parts.py", "sim.py", "summary.py")      # 影响胜负和计分的文件
TOOLS = ("cli.py", "kit.py")
SUMS = "SHA256SUMS"
REN = {"docs/题面_机甲擂台.md": "docs/rules.md", "docs/回放格式.md": "docs/replay_format.md", "机甲擂台_播放器.html": "viewer.html", "docs/题面 第": "docs/rules.md 第"}      # 包里的文件名都用英文，免得有的终端显示不出来


def root():
    """找到材料放在哪：安装后在 mecha/_kit/，在仓库或参赛包里就是上一级文件夹"""
    k = os.path.join(HERE, "_kit"); return k if os.path.isdir(k) else os.path.dirname(HERE)


def read(p):
    """读文本并统一成 LF 换行，免得 Windows 上的换行转换让校验值对不上"""
    with open(p, "rb") as f: return f.read().replace(b"\r\n", b"\n")


def sha(p): return hashlib.sha256(read(p)).hexdigest()


def pick(r, *names):
    for n in names:
        p = os.path.join(r, *n.split("/"))
        if os.path.isfile(p): return p
    raise SystemExit(f"缺文件：{names[0]}（在 {r} 里找）")


def text(p, rename=True):
    b = read(p)
    if rename and not p.endswith(".html"):
        t = b.decode("utf-8")
        for x, y in REN.items(): t = t.replace(x, y)
        b = t.encode("utf-8")
    return b


def files():
    """参赛包的全部内容：{包里的路径: 字节}"""
    r = root(); o = {"mecha/" + n: read(os.path.join(HERE, n)) for n in sorted(ENGINE + TOOLS)}
    for d, x in (("my_bot/bot.py", ("public/starter/starter_bot.py",)), ("public/starter/starter_bot.py", ("public/starter/starter_bot.py",)), ("public/sparring_bot/sparring_bot.py", ("public/sparring_bot/sparring_bot.py",)), ("public/sample_bot/sample_bot.py", ("public/sample_bot/sample_bot.py",)),
                 ("docs/rules.md", ("docs/rules.md", "docs/题面_机甲擂台.md")), ("docs/replay_format.md", ("docs/replay_format.md", "docs/回放格式.md")), ("PROMPT.md", ("PROMPT.md",)),
                 ("AGENTS.md", ("kit/AGENTS.md", "AGENTS.md")), ("CLAUDE.md", ("kit/AGENTS.md", "AGENTS.md")), ("viewer.html", ("viewer.html", "viewer/mecha_viewer.html"))): o[d] = text(pick(r, *x))
    o[SUMS] = "".join(f"{hashlib.sha256(o[k]).hexdigest()}  {k}\n" for k in sorted(o) if k.startswith("mecha/")).encode()
    return dict(sorted(o.items()))


def write(dst, fs):
    for k, b in fs.items():
        p = os.path.join(dst, *k.split("/")); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f: f.write(b)


def busy(dst):
    """文件夹里已经有什么。.git、.claude 这类点开头的不算"""
    return sorted(x for x in os.listdir(dst) if not x.startswith(".")) if os.path.isdir(dst) else [os.path.basename(dst)] if os.path.exists(dst) else []


def verify(ws):
    """工作区的引擎和这份工具自带的比。返回 (改过或缺的文件, 多出来的文件, 是不是只能和工作区自己的清单比)"""
    m = os.path.join(ws, "mecha"); same = os.path.realpath(m) == os.path.realpath(HERE); ref = {}
    if same:
        p = os.path.join(ws, SUMS)
        if not os.path.isfile(p): return [f"{SUMS} 不见了"], [], True
        for l in read(p).decode("utf-8", "replace").splitlines():
            h, _, n = l.partition("  ")
            if n.startswith("mecha/"): ref[n[6:]] = h
        for n in ENGINE: ref.setdefault(n, "")
    else: ref = {n: sha(os.path.join(HERE, n)) for n in ENGINE}
    bad = [n for n in sorted(ref) if n in ENGINE and (not os.path.isfile(os.path.join(m, n)) or sha(os.path.join(m, n)) != ref[n])]
    more = sorted(x for x in os.listdir(m) if x not in ENGINE + TOOLS + ("__pycache__",)) if os.path.isdir(m) else []
    return bad, more, same
