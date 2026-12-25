#!/usr/bin/env python3
"""示例 bot：只演示怎么收发消息，打得很弱。走向对手，看见就开火。"""
import json, sys

BUILD = {"legs": "biped", "core": "ranger", "right": "blade", "left": "rifle", "back": "pod"}


def send(o):
    sys.stdout.write(json.dumps(o) + "\n"); sys.stdout.flush()


for line in sys.stdin:
    m = json.loads(line); k = m["type"]
    if k == "init": send({"type": "ready", "build": BUILD})
    elif k == "tick":
        me, en = m["me"], m["enemy"]
        dx, dz = en["pos"][0] - me["pos"][0], en["pos"][2] - me["pos"][2]
        d = (dx * dx + dz * dz) ** 0.5 + 1e-6
        go = 1.0 if d > 18 else 0.0
        send({"n": m["n"], "move": [dx / d * go, dz / d * go], "aim": "core", "lead": d / 175,
              "left": m["los"] and me["heat"] < me["heatcap"] * 0.8, "back": m["los"], "right": d < 14})
    elif k == "round_end" and m["more"]: send({"type": "build", "build": BUILD})
    elif k == "end": break
