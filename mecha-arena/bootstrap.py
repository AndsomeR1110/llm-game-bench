#!/usr/bin/env python3
"""机甲擂台自举：把纯净参赛包下载到当前空文件夹，核对校验值，解压，记下开始时间。只用 Python 标准库（3.9 以上）。

  python3 bootstrap.py                 在当前文件夹铺好，时长 60 分钟
  python3 bootstrap.py --dir 新文件夹 --minutes 30

它只做这几件事：下载下面这一个压缩包、解压、写 start_time.json。文件夹不是空的，或者校验值对不上，就停下，什么都不改。"""
import argparse, hashlib, io, json, os, sys, time, urllib.request, zipfile
URL = "https://github.com/AndsomeR1110/llm-game-bench/releases/latest/download/mecha-arena-agent.zip"
SHA256 = "bb983a611f6dd84c28fae220b35530024bb75df1862f64be6e63c4c45671189b"


def main():
    for s in (sys.stdout, sys.stderr):
        try: s.reconfigure(encoding="utf-8", errors="replace")
        except Exception: pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("--dir", default="."); ap.add_argument("--minutes", type=float, default=60); ap.add_argument("--url", default=URL, help=argparse.SUPPRESS); a = ap.parse_args()
    if sys.version_info < (3, 9): sys.exit("需要 Python 3.9 或更新的版本")
    d = os.path.abspath(a.dir); me = os.path.realpath(__file__)
    if os.path.exists(d) and not os.path.isdir(d): sys.exit(f"{d} 不是文件夹")
    old = [x for x in (sorted(os.listdir(d)) if os.path.isdir(d) else []) if not x.startswith(".") and os.path.realpath(os.path.join(d, x)) != me]
    if old: sys.exit(f"停：{d} 里已经有东西了（{'、'.join(old[:4])}）。换个空文件夹，免得覆盖你的文件")
    print("正在下载参赛包……", flush=True)
    try:
        with urllib.request.urlopen(urllib.request.Request(a.url, headers={"User-Agent": "mecha-arena-bootstrap"}), timeout=60) as r: b = r.read(50_000_000)
    except OSError as e: sys.exit(f"下载失败：{e}\n可以改用浏览器或 curl 下载，再解压到这个文件夹：{a.url}")
    h = hashlib.sha256(b).hexdigest()
    if h != SHA256: sys.exit(f"停：校验值对不上，没有解压。\n应该是 {SHA256}\n实际是 {h}\n多半是刚发了新版本，重新下载一份最新的 bootstrap.py 再试")
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        for i in z.infolist():
            if not os.path.realpath(os.path.join(d, i.filename)).startswith(os.path.realpath(d) + os.sep): sys.exit(f"停：压缩包里有不正常的路径 {i.filename}")
        os.makedirs(d, exist_ok=True); z.extractall(d); n = len(z.infolist())
    t = time.time(); s = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t))
    with open(os.path.join(d, "start_time.json"), "w", encoding="utf-8") as f: json.dump(dict(start=t, minutes=a.minutes, readable=s), f)
    py = "python" if os.name == "nt" else "python3"
    print(f"校验通过，{n} 个文件已经铺在 {d}\n开始时间 {s}，时长 {a.minutes:g} 分钟。查看剩余时间：{py} -m mecha.cli clock\n\n接下来读 AGENTS.md 和 PROMPT.md，照着写 my_bot/bot.py。交卷前运行 {py} -m mecha.cli check my_bot")


if __name__ == "__main__": main()
