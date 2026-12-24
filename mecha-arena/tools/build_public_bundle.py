"""只拷给参赛 AI 的部分：引擎、题面、提示词、公开 bot、播放器。my_bot/ 里放好起手模板。
用法：python3 tools/build_public_bundle.py [输出文件夹]，默认 dist/mecha-arena-public"""
import os, shutil, sys
R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(R, "dist", "mecha-arena-public"))
if os.path.exists(out): sys.exit(f"{out} 已经存在，换个文件夹或先删掉")
ig = shutil.ignore_patterns("__pycache__", "*.pyc"); os.makedirs(out)
for d in ("mecha", "public"): shutil.copytree(os.path.join(R, d), os.path.join(out, d), ignore=ig)
for a, b in (("docs/题面_机甲擂台.md",) * 2, ("docs/回放格式.md",) * 2, ("PROMPT.md",) * 2, ("README_public.md", "README.md"), ("public/starter/starter_bot.py", "my_bot/bot.py"), ("viewer/mecha_viewer.html", "机甲擂台_播放器.html")):
    q = os.path.join(out, *b.split("/")); os.makedirs(os.path.dirname(q), exist_ok=True); shutil.copy(os.path.join(R, *a.split("/")), q)
print(out)
