"""打 Release 用的纯净参赛包：python3 tools/build_release.py [输出文件夹]，默认 dist/

生成 mecha-arena-agent.zip 和 .sha256，并把校验值写进 bootstrap.py。同样的源文件打出来每次一模一样。
改过 mecha/、docs/、public/、PROMPT.md、kit/ 或播放器以后，要重新打包、重新发 Release，再把新的 bootstrap.py 推上去，不然自举脚本会因为校验值对不上而停下。"""
import hashlib, os, re, sys, zipfile
R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); sys.path[:0] = [R, os.path.join(R, "tools")]
from mecha import kit
from build_backend import add
STOP = ("hidden/", "refbots", "official_se", "/mnt/", "/home/", "/tmp/")      # 包里不该出现的字样


def main():
    d = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(R, "dist")); os.makedirs(d, exist_ok=True); fs = kit.files(); p = os.path.join(d, "mecha-arena-agent.zip")
    for k, b in fs.items():
        for w in STOP:
            if w.encode() in b: sys.exit(f"停：{k} 里出现了 {w}")
    with zipfile.ZipFile(p, "w") as z:
        for k, b in fs.items(): add(z, k, b)
    with open(p, "rb") as f: h = hashlib.sha256(f.read()).hexdigest()
    with open(p + ".sha256", "w", newline="\n") as f: f.write(f"{h}  mecha-arena-agent.zip\n")
    b = os.path.join(R, "bootstrap.py"); t = kit.read(b).decode("utf-8"); n = re.sub(r'^SHA256 = ".*"$', f'SHA256 = "{h}"', t, flags=re.M)
    if n != t:
        with open(b, "w", encoding="utf-8", newline="\n") as f: f.write(n)
        print("bootstrap.py 里的校验值已更新")
    print(f"{p}，{len(fs)} 个文件，{os.path.getsize(p) // 1024} KB\nSHA-256 {h}")


if __name__ == "__main__": main()
