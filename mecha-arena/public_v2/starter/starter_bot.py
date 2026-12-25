#!/usr/bin/env python3
"""起手模板：收发消息、限时、出错保护都写好了，只要改 BUILD、decide() 和 rebuild()。

自测：python3 -m mecha2.match --seed 1 --bot my_bot --bot public_v2/sparring_bot/sparring_bot.py --replay replays --logs logs
坐标：米；朝向角 a 的前方是 (sin a, cos a)，分别对应 x 和 z。"""
import json, math, sys

# 配装：五个位置各选一件，总点数不超过 100，载重不超过腿的上限。零件表在 init 消息里，也在 docs/题面 第 3 节
BUILD = {"legs": "biped", "core": "ranger", "right": "blade", "left": "rifle", "back": "pod"}
BULLET_SPEED = {"rifle": 175, "gatling": 165, "shotgun": 140, "hook": 112, "disc": 58, "flame": 60, "beam": 1e9, "mortar": 60}


class Bot:
    def __init__(self, init):
        self.init = init            # 全部规则数值：init["weapons"]["blade"]["reach"] 之类
        self.side = 1               # 绕圈方向
        self.turn = 0.0             # 下次可以换方向的时间

    def start_round(self, m):
        """每局开打前：m 里有双方配装、比分、掩体位置"""
        self.side = 1; self.turn = 0.0

    def decide(self, s):
        """每 50 毫秒一次。返回指令，不写的字段就是不做。"""
        me, en = s["me"], s["enemy"]
        dx, dz = en["pos"][0] - me["pos"][0], en["pos"][2] - me["pos"][2]
        d = math.hypot(dx, dz) + 1e-6
        nx, nz = dx / d, dz / d                              # 指向对手的方向
        act = {"aim": "core", "lead": d / BULLET_SPEED[me["weapons"]["left"]]}

        # 保持 20 米左右绕圈
        k = max(-1.0, min(1.0, (d - 20) / 8))
        mx, mz = nx * k + nz * self.side, nz * k - nx * self.side
        x, _, z = me["pos"]
        for _id, cx, cz, r, _h, _hp in s["covers"]:           # 快撞上掩体就往外推，并换个方向绕
            ex, ez = x - cx, z - cz; q = math.hypot(ex, ez) + 1e-6
            if q < r + 5 and mx * ex + mz * ez < 0:
                mx += ex / q * 1.5; mz += ez / q * 1.5
                if s["t"] > self.turn: self.side = -self.side; self.turn = s["t"] + 1.5
        act["move"] = [mx, mz]

        # 看得见又不太热就开火
        act["left"] = s["los"] and me["heat"] < me["heatcap"] * 0.8
        act["back"] = s["los"] and me["heat"] < me["heatcap"] * 0.6

        # 对方失衡、过热或挥空时冲上去砍，贴得很近也砍
        opening = en["stagger"] > 0.3 or en["overheated"] or en["melee"] == "recover"
        act["right"] = (opening and d < 20) or d < 9 or me["melee"] is not None

        # 磁轨炮快锁定时横向冲刺躲开
        if en["charging"] is not None and en["charging"] > 0.8 and s["los"]:
            act["dash"] = [nz * self.side, -nx * self.side]

        # 别站到电网外面
        if math.hypot(x, z) > s["ring"] - 4: act["move"] = [-x, -z]

        act["od"] = me["overdrive"] >= 100 and d < 30
        return act

    def rebuild(self, m):
        """一局打完还没分出整场胜负时：m 里有这一局结果和对手配装。最多换 2 件，返回新的配装。"""
        return m["my_build"]


def send(o):
    sys.stdout.write(json.dumps(o) + "\n"); sys.stdout.flush()


def main():
    bot = None
    for line in sys.stdin:
        m = json.loads(line); k = m["type"]
        try:
            if k == "tick":
                out = bot.decide(m) or {}
            elif k == "init":
                bot = Bot(m); send({"type": "ready", "build": BUILD}); continue
            elif k == "round":
                bot.start_round(m); continue
            elif k == "round_end":
                if m["more"]: send({"type": "build", "build": bot.rebuild(m)})
                continue
            elif k == "end":
                break
            else: continue
        except Exception as e:                               # 出错也要回话，错误写到 stderr
            print("出错：", repr(e), file=sys.stderr, flush=True)
            if k == "round_end" and m["more"]: send({"type": "build", "build": m["my_build"]})
            if k != "tick": continue
            out = {}
        out["n"] = m["n"]; send(out)


if __name__ == "__main__":
    main()
