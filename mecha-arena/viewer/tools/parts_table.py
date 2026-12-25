#!/usr/bin/env python3
"""把两版规则的零件表写成 src/parts.js，给机库用。改了 mecha/parts.py 或 mecha2/parts.py 以后跑一次。
  python3 viewer/tools/parts_table.py [仓库里 mecha-arena 的路径]"""
import importlib, json, os, sys
R = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..")); sys.path.insert(0, R); out = {}
for v, m in ((1, "mecha"), (2, "mecha2")):
    try: P = importlib.import_module(m + ".parts")
    except ImportError: continue
    out[v] = dict(legs={k: dict(name=x["name"], cost=x["cost"], load=x["load"]) for k, x in P.LEGS.items()}, cores={k: dict(name=x["name"], cost=x["cost"], mass=x["mass"], radius=x["radius"]) for k, x in P.CORES.items()}, weapons={k: dict(name=x["name"], slot=x["slot"], cost=x["cost"], mass=x["mass"]) for k, x in P.WEAPONS.items()})
f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "parts.js"); open(f, "w", encoding="utf-8").write("// 由 tools/parts_table.py 生成，别手改\nexport const PARTS = " + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n"); print({v: len(x["legs"]) + len(x["cores"]) + len(x["weapons"]) for v, x in out.items()})
