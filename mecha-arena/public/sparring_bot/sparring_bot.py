#!/usr/bin/env python3
"""陪练 bot：中等偏弱。会绕圈、躲磁轨炮和近战、抓破绽，不会换零件。拿它检验自己的 bot 有没有基本功。"""
import json, math, random, sys

BUILD = {"legs": "biped", "core": "ranger", "right": "lance", "left": "gatling", "back": "pod"}
rng = random.Random(7); mem = {"side": 1, "flip": 0.0, "dodge": -9.0}


def decide(s):
    me, en, t = s["me"], s["enemy"], s["t"]
    x, _, z = me["pos"]; dx, dz = en["pos"][0] - x, en["pos"][2] - z; d = math.hypot(dx, dz) + 1e-6; nx, nz = dx / d, dz / d
    if t > mem["flip"]:
        mem["side"] *= rng.choice((1, -1)); mem["flip"] = t + rng.uniform(1.5, 3)
    sd = mem["side"]; k = max(-1.0, min(1.0, (d - 18) / 7)); mx, mz = nx * k + nz * sd * 0.9, nz * k - nx * sd * 0.9
    for _, cx, cz, r, _h, _hp in s["covers"]:                     # 绕开掩体
        ex, ez = x - cx, z - cz; q = math.hypot(ex, ez) + 1e-6
        if q < r + 5 and mx * ex + mz * ez < 0: mx += ex / q * 1.2; mz += ez / q * 1.2
    if math.hypot(x, z) > s["ring"] - 6: mx, mz = -x, -z
    a = {"n": s["n"], "move": [mx, mz], "aim": "core", "lead": d / 165}
    cool = me["heat"] < me["heatcap"] * 0.8
    a["left"] = s["los"] and d < 45 and cool
    a["back"] = s["los"] and d > 14 and me["heat"] < me["heatcap"] * 0.55
    opening = en["stagger"] > 0.3 or en["overheated"] or en["melee"] == "recover"
    a["right"] = me["melee"] is not None or (opening and d < 20 and cool) or (d < 14 and rng.random() < 0.02)
    danger = (en["charging"] is not None and en["charging"] > 0.82 and s["los"]) or (en["melee"] == "windup" and d < 20) or len(s["missiles"]) >= 5
    if danger and t > mem["dodge"] + 0.9:
        mem["dodge"] = t
        if rng.random() < 0.6: a["dash"] = [nz * sd, -nx * sd]; a["right"] = False
    a["od"] = me["overdrive"] >= 100 and d < 28
    return a


for line in sys.stdin:
    m = json.loads(line); k = m["type"]; o = None
    if k == "tick": o = decide(m)
    elif k == "init": o = {"type": "ready", "build": BUILD}
    elif k == "round_end" and m["more"]: o = {"type": "build", "build": BUILD}
    elif k == "round": mem.update(side=1, flip=0.0, dodge=-9.0)
    elif k == "end": break
    if o: sys.stdout.write(json.dumps(o) + "\n"); sys.stdout.flush()
