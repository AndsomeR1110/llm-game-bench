"""Copy only the agent-facing parts of Star Fleet into a clean folder (default: dist/star-fleet-public).

Included: starfleet/ (engine and runners), docs/, public/ (sample bot), README_public.md as README.md.
Excluded: hidden/ (reference bots, tuning, official seeds), tests/, reports/, tools/, dist/.
"""
import os
import shutil
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "dist", "star-fleet-public"))
if os.path.exists(out):
    shutil.rmtree(out)
os.makedirs(out)
ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
for d in ("starfleet", "docs", "public"):
    shutil.copytree(os.path.join(ROOT, d), os.path.join(out, d), ignore=ignore)
shutil.copy(os.path.join(ROOT, "README_public.md"), os.path.join(out, "README.md"))
for dirpath, _, files in os.walk(out):
    for f in files:
        text = open(os.path.join(dirpath, f), "rb").read()
        if b"HIDDEN" in text or b"hidden/" in text:
            sys.exit(f"refusing: {os.path.join(dirpath, f)} mentions hidden material")
print(out)
