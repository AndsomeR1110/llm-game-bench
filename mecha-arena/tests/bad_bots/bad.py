#!/usr/bin/env python3
"""故意出错的 bot：python3 bad.py 模式。crash 中途退出；garbage 各种坏输出；silent 不说话；slow 慢；build 配装不合法；swap 局间换太多"""
import json, sys, time
mode = sys.argv[1]; n = 0
OK = {"legs": "biped", "core": "ranger", "right": "blade", "left": "rifle", "back": "pod"}
def w(s): sys.stdout.write(s + "\n"); sys.stdout.flush()
for l in sys.stdin:
    m = json.loads(l); k = m["type"]
    if mode == "silent": continue
    if k == "init": w(json.dumps({"type": "ready", "build": {"legs": "raptor", "core": "bulwark", "right": "ram", "left": "gatling", "back": "rail"} if mode == "build" else OK}))
    elif k == "round_end" and m["more"]: w(json.dumps({"type": "build", "build": {"legs": "raptor", "core": "swift", "right": "lance", "left": "hook", "back": "drones"} if mode == "swap" else OK}))
    elif k == "tick":
        n += 1; t = m["n"]
        if mode == "crash" and n > 50: sys.exit(3)
        if mode == "slow": time.sleep(0.2 if n % 40 == 0 else 0)
        if mode == "garbage":
            q = n % 7
            if q == 0: w("你好，我在想")
            elif q == 1: w('{"n": %d, "move": [1,' % t)
            elif q == 2: w(json.dumps({"n": t, "move": ["a", None], "aim": 5, "lead": "x", "dash": [1, 2, 3], "left": "yes"}))
            elif q == 3: w(json.dumps({"n": t, "move": [1e999, 0], "lead": -5}).replace("Infinity", "1e999"))
            elif q == 4: sys.stdout.buffer.write(b"\xff\xfe\x00junk\n"); sys.stdout.flush()
            elif q == 5: w("[" * 5000)
            else: w(json.dumps({"n": t, "move": [0.5, 0.5], "left": True}))
        else: w(json.dumps({"n": t, "move": [0, 0]}))
    elif k == "end": break
