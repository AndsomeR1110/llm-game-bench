"""一局对战的模拟。60 Hz 物理，每 3 tick（50 毫秒）向双方要一次指令。没有随机数，散布是固定序列。
坐标：米，y 朝上；朝向 yaw 的前方是 (sin yaw, 0, cos yaw)，右手边是 (-cos yaw, 0, sin yaw)。
双方按 tick 奇偶轮流先结算，同一 tick 同时被打爆算平局，所以左右两边没有先手优势。"""
import math
from .parts import LEGS, CORES, WEAPONS, ARENA, PARTS, RULES as R, SPARE_HP, BUDGET, mass, cost

DT = 1.0 / 60.0
DECIDE = 3
BULLETS = ("rifle", "gatling", "shotgun", "drones")
START = 1.2          # 开场 1.2 秒后才开始要指令
G = ARENA["gravity"]
sin, cos, atan2, sqrt, pi = math.sin, math.cos, math.atan2, math.sqrt, math.pi


def wrap(a):
    while a > pi: a -= 2 * pi
    while a < -pi: a += 2 * pi
    return a


def clamp(x, a, b):
    return a if x < a else b if x > b else x


def make_covers(seed=0):
    """10 座掩体。seed 0 是标准场地；其他种子各有一套摆法。总是绕场心转 180 度对称，两边一样公平。"""
    out = []
    P, B, S = (("pylon", 2.3, 10.5, 620.0), ("block", 2.6, 4.6, 420.0), ("block", 2.4, 4.2, 380.0))
    if not seed:
        spots = [(P, 22.0, pi / 4 + 0.18), (P, 22.0, 3 * pi / 4 + 0.18), (B, 31.0, 0.30), (B, 31.0, pi / 2 + 0.30), (S, 11.236, atan2(10.5, -4.0))]
    else:
        import random
        r = random.Random(f"mecha-{seed}"); spots = []
        while len(spots) < 5:                                          # 一套摆不下就整套重来
            spots = []
            for kind, lo, hi in ((P, 13.0, 27.0), (P, 13.0, 30.0), (B, 14.0, 35.0), (B, 14.0, 35.0), (S, 8.0, 20.0)):
                for _ in range(40):
                    d = lo + (hi - lo) * r.random(); a = 2 * pi * r.random(); x, z = d * sin(a), d * cos(a)
                    if abs(z) < 6 and abs(x) > 24: continue            # 出生点前面留空
                    if all(sqrt((x - s * q * sin(b)) ** 2 + (z - s * q * cos(b)) ** 2) > 9.5 for _k, q, b in spots for s in (1, -1)):
                        spots.append((kind, d, a)); break
    for (kind, rad, h, hp), d, a in spots:
        for s in (1, -1):
            out.append(dict(kind=kind, x=round(s * d * sin(a), 3), z=round(s * d * cos(a), 3), r=rad, h=h, hp=hp, hp0=hp))
    for i, c in enumerate(out): c["id"] = i
    return out


class Mech:
    def __init__(self, idx, build, x, z, yaw):
        L, C = LEGS[build["legs"]], CORES[build["core"]]
        self.i, self.build, self.L, self.C = idx, build, L, C
        self.x, self.y, self.z = x, 0.0, z
        self.vx = self.vy = self.vz = 0.0
        self.yaw = self.tyaw = yaw
        self.pitch = 0.0
        self.mass = mass(build)
        self.r = C["radius"]
        self.scale = 1.0 + (self.r - 2.3) * 0.18
        self.lift = L["lift"]
        self.speed = L["speed"] * (1.05 - 0.15 * (self.mass - L["mass"]) / L["load"])
        self.poise0 = C["poise"] * L["poise"]
        core = C["hp"] + L["armor"] + (BUDGET - cost(build)) * SPARE_HP
        self.hp0 = dict(core=core, head=C["head"], right=C["arm"], left=C["arm"], legs=L["hp"], back=C["arm"] * 0.8)
        self.hp = {k: float(v) for k, v in self.hp0.items()}
        self.wid = {s: build[s] for s in ("right", "left", "back")}
        self.w = {s: WEAPONS[k] for s, k in self.wid.items()}
        self.en = float(C["energy"]); self.heat = 0.0; self.over = 0.0
        self.poise = 0.0; self.poise_t = 0.0; self.stag = 0.0; self.immune = 0.0
        self.od = 0.0; self.od_t = 0.0
        self.dash_t = 0.0; self.dash_cd = 0.0; self.dash_dir = (0.0, 0.0)
        self.boost = False; self.ground = True
        self.cd = dict(right=0.0, left=0.0, back=0.0)
        self.burst = 0; self.burst_t = 0.0; self.spin = 0.0; self.shots = 0
        self.salvo = 0; self.salvo_t = 0.0
        self.charge = -1.0
        self.mel = None
        w = self.w["right"]
        self.shield = float(w["pool"]) if w["kind"] == "shield" else 0.0
        self.shield_up = False; self.shield_t = 0.0; self.shield_down = 0.0; self.shield_torn = 0.0; self.bash_cd = 0.0
        self.barrier = 0.0; self.barrier_t = 0.0
        self.pull_t = 0.0; self.pull_to = None; self.shock_t = 0.0
        self.knock = 0.0
        self.dead = False
        self.dealt = 0.0
        self.cmd = {}
        self._z = None

    def alive(self, p):
        return self.hp[p] > 0

    def fwd(self):
        return sin(self.tyaw), cos(self.tyaw)

    def zones(self):
        """命中区：每个部件一个球（腿两个）。位置没变就用上次算好的。"""
        k = (self.x, self.y, self.z, self.tyaw, self.stag > 0)
        c = self._z
        if c is not None and c[0] == k: return c[1]
        s = self.scale
        fx, fz = sin(self.tyaw), cos(self.tyaw); rx, rz = -fz, fx
        dn = 0.72 if k[4] else 1.0
        x, y, z, hp = self.x, self.y + self.lift * s * dn, self.z, self.hp
        out = [("core", x, y + 5.5 * s * dn, z, 1.75 * s)]
        if hp["head"] > 0:
            out.append(("head", x + fx * 0.5, y + 7.7 * s * dn, z + fz * 0.5, 0.8 * s))
        if hp["right"] > 0:
            out.append(("right", x + rx * 2.6 * s + fx * 0.8, y + 5.1 * s * dn, z + rz * 2.6 * s + fz * 0.8, 1.05 * s))
        if hp["left"] > 0:
            out.append(("left", x - rx * 2.6 * s + fx * 0.8, y + 5.1 * s * dn, z - rz * 2.6 * s + fz * 0.8, 1.05 * s))
        if hp["back"] > 0:
            out.append(("back", x - fx * 1.7 * s, y + 6.6 * s * dn, z - fz * 1.7 * s, 1.1 * s))
        out.append(("legs", x, self.y + 1.3 * s, z, 1.35 * s))
        out.append(("legs", x, self.y + (3.2 + self.lift * 0.6) * s, z, 1.35 * s))
        self._z = (k, out)
        return out

    def center(self):
        return self.x, self.y + (5.5 + self.lift) * self.scale, self.z


class Match:
    """一局。pilots 是两个函数：收到状态 dict，返回指令 dict。record=False 时不存回放，跑得快些。"""

    def __init__(self, builds, pilots, limit=None, record=True, seed=0):
        d = 34.0
        self.m = [Mech(0, builds[0], -d, 0.0, pi / 2), Mech(1, builds[1], d, 0.0, -pi / 2)]
        self.pilots = pilots
        self.rec = record
        self.seed = seed; self.covers = make_covers(seed)
        self.t = 0.0; self.tick = 0
        self.shots = []; self.live = []; self.missiles = []; self.drones = []
        self.events = []; self.frames = []
        self.ring = ARENA["radius"]
        self.limit = limit or ARENA["limit"]
        self.end = None; self.winner = None
        self.end_after = 0.0; self.end_t = None
        self.clash_cd = 0.0
        self.killer = None

    # ---- 事件 ----
    def ev(self, k, **kw):
        if not self.rec: return
        e = dict(t=round(self.t, 4), k=k)
        for a, v in kw.items():
            e[a] = round(v, 3) if isinstance(v, float) else v
        self.events.append(e)

    # ---- 伤害 ----
    def guard(self, tgt, dmg, impact, w, x, y, z, nx, nz):
        """塔盾和力场先吃伤害。nx, nz 是攻击前进的方向。返回剩下的 (伤害, 冲击)。"""
        if tgt.barrier > 0 and tgt.barrier_t > 0:
            a = min(tgt.barrier, dmg); tgt.barrier -= a
            self.ev("absorb", m=tgt.i, by="barrier", d=a, x=x, y=y, z=z)
            if tgt.barrier <= 0:
                tgt.barrier_t = 0.0; self.ev("barrier_break", m=tgt.i)
            f = 1 - a / dmg if dmg > 0 else 0.0
            dmg *= f; impact *= f
            if dmg <= 0.01: return 0.0, 0.0
        if tgt.shield_up and tgt.shield > 0:
            back = atan2(-nx, -nz)
            if abs(wrap(back - tgt.tyaw)) < tgt.w["right"]["arc"]:
                k = tgt.w["right"]["bullets"] if w in BULLETS else 1.0      # 盾面对子弹更耐打
                a = min(tgt.shield, dmg * k); tgt.shield -= a; a = min(dmg, a / k); tgt.shield_t = tgt.w["right"]["delay"]
                self.ev("absorb", m=tgt.i, by="shield", d=a, x=x, y=y, z=z)
                if tgt.shield <= 0:
                    tgt.shield = 0.0; tgt.shield_up = False; tgt.shield_down = tgt.w["right"]["down"]
                    self.ev("shield_break", m=tgt.i, x=x, y=y, z=z)
                f = 1 - a / dmg if dmg > 0 else 0.0
                dmg *= f; impact = impact * f + impact * (1 - f) * 0.25
        return dmg, impact

    def damage(self, src, tgt, part, dmg, impact, w, x, y, z, nx=0.0, nz=0.0, quiet=False):
        if tgt.dead or self.end: return 0
        mul = R["stagger_mul"] if tgt.stag > 0 else 1.0
        if src and src.od_t > 0: mul *= R["od_mul"]
        if self.t > R["rage_t"]: mul *= 1.0 + min(R["rage_max"], R["rage"] * (self.t - R["rage_t"]))      # 越拖越狠
        d = dmg * mul
        if src and (tgt.barrier_t > 0 or tgt.shield_up):
            d, impact = self.guard(tgt, d, impact, w, x, y, z, nx, nz)
            if d <= 0.01 and impact <= 0.01: return 0
        broke = None
        hp = tgt.hp
        if part != "core":
            if hp[part] > 0:
                left = hp[part] - d
                core = d * R["part_leak"]
                if left <= 0:
                    core += -left * 0.5
                    hp[part] = 0.0; broke = part
                else:
                    hp[part] = left
            else:
                core = d * R["broken_mul"]
            hp["core"] -= core
        else:
            hp["core"] -= d
        if src:
            src.dealt += d
            if src.od_t <= 0: src.od = min(100.0, src.od + d * R["od_deal"])
            if tgt.od_t <= 0: tgt.od = min(100.0, tgt.od + d * R["od_take"])
        si = src.i if src else -1
        if not quiet and d > 0:
            self.ev("hit", s=si, m=tgt.i, p=part, d=round(d, 1), w=w, x=x, y=y, z=z)
        if broke:
            self.ev("break", s=si, m=tgt.i, p=broke, w=w, x=x, y=y, z=z, dx=nx, dz=nz)
            impact += 90
            tgt._z = None
            if broke == "back": tgt.charge = -1.0; tgt.salvo = 0
            if broke == "right": tgt.mel = None; tgt.shield_up = False; tgt.shield = 0.0
            if broke == "left": tgt.burst = 0
        if tgt.immune <= 0 and tgt.stag <= 0:
            tgt.poise += impact; tgt.poise_t = 0.9
            if tgt.poise >= tgt.poise0: self.stagger(tgt, si, w)
        if hp["core"] <= 0:
            hp["core"] = 0.0
            if self.killer is None or self.killer[1] is tgt: self.killer = (src, tgt, w, x, y, z, nx, nz)
            tgt.dead = True
        return d

    def stagger(self, m, si, w):
        m.poise = 0.0; m.stag = R["stagger"]; m.immune = R["immune"]
        m.mel = None; m.charge = -1.0; m.salvo = 0; m.burst = 0; m.shield_up = False; m.boost = False; m._z = None
        self.ev("stagger", m=m.i, s=si, w=w)

    def cover_hit(self, c, dmg, x, y, z, dx, dz):
        if c["hp"] <= 0: return
        c["hp"] -= dmg
        if c["hp"] <= 0:
            c["hp"] = 0
            self.ev("cover", c=c["id"], x=x, y=y, z=z, dx=dx, dz=dz)

    def splash(self, src, x, y, z, r, dmg, impact, w):
        for m in self.m:
            if m is src or m.dead: continue
            best = None
            for p, px, py, pz, pr in m.zones():
                d = sqrt((px - x) ** 2 + (py - y) ** 2 + (pz - z) ** 2) - pr
                if best is None or d < best[0]: best = (d, p)
            if best[0] < r:
                f = 1.0 if best[0] <= 0.4 else 1.0 - 0.7 * best[0] / r
                n = sqrt((m.x - x) ** 2 + (m.z - z) ** 2) + 1e-6
                self.damage(src, m, best[1], dmg * f, impact * f, w, x, y, z, (m.x - x) / n, (m.z - z) / n)

    # ---- 射线 ----
    def seg_cover(self, x0, y0, z0, x1, y1, z1):
        """线段碰掩体，返回 (参数 u, 掩体)"""
        best = None
        dx, dz = x1 - x0, z1 - z0
        A = dx * dx + dz * dz
        if A < 1e-9: return None
        for c in self.covers:
            if c["hp"] <= 0: continue
            ox, oz = x0 - c["x"], z0 - c["z"]; rr = c["r"]
            B = ox * dx + oz * dz; Cc = ox * ox + oz * oz - rr * rr
            if B >= 0 and Cc > 0: continue
            D = B * B - A * Cc
            if D < 0: continue
            u = (-B - sqrt(D)) / A if Cc >= 0 else 0.0
            if 0 <= u <= 1 and y0 + (y1 - y0) * u < c["h"]:
                if best is None or u < best[0]: best = (u, c)
        return best

    def seg_mech(self, m, x0, y0, z0, x1, y1, z1, pad=0.0):
        dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
        A = dx * dx + dy * dy + dz * dz
        if A < 1e-9: return None
        # 先用一个大圆柱粗筛
        ox, oz = m.x - x0, m.z - z0
        reach = 5.6 * m.scale + pad
        u = clamp((ox * dx + oz * dz) / A, 0.0, 1.0)
        if (ox - dx * u) ** 2 + (oz - dz * u) ** 2 > reach * reach: return None
        best = None
        for p, px, py, pz, pr in m.zones():
            r = pr + pad
            ox, oy, oz = x0 - px, y0 - py, z0 - pz
            B = ox * dx + oy * dy + oz * dz
            Cc = ox * ox + oy * oy + oz * oz - r * r
            if B >= 0 and Cc > 0: continue
            D = B * B - A * Cc
            if D < 0: continue
            u = (-B - sqrt(D)) / A if Cc >= 0 else 0.0
            if 0 <= u <= 1 and (best is None or u < best[0]): best = (u, p)
        return best

    def los(self, a, b):
        ax, ay, az = a.center(); bx, by, bz = b.center()
        return self.seg_cover(ax, ay, az, bx, by, bz) is None

    # ---- 给驾驶程序看的状态 ----
    def view(self, i):
        def pack(m):
            q = m.w["right"]
            return dict(pos=(m.x, m.y, m.z), vel=(m.vx, m.vy, m.vz), yaw=m.yaw, aim=m.tyaw, hp=dict(m.hp), hp0=m.hp0,
                        energy=m.en, heat=m.heat, heatcap=m.C["heatcap"], overheated=m.over > 0, stagger=max(0.0, m.stag), poise=m.poise / m.poise0,
                        immune=m.immune, overdrive=m.od, overdriving=m.od_t > 0, dashing=m.dash_t > 0, ground=m.ground,
                        charging=(m.charge if m.charge >= 0 else None), melee=(m.mel["phase"] if m.mel else None), cd=dict(m.cd), weapons=m.wid,
                        guarding=m.shield_up, shield=m.shield, shield_down=max(0.0, m.shield_down, m.shield_torn), barrier=m.barrier if m.barrier_t > 0 else 0.0, hooked=m.pull_t > 0)
        me, en = self.m[i], self.m[1 - i]
        return dict(type="tick", t=self.t, me=pack(me), enemy=pack(en), los=self.los(me, en), ring=self.ring,
                    covers=[(c["id"], c["x"], c["z"], c["r"], c["h"], c["hp"]) for c in self.covers if c["hp"] > 0],
                    missiles=[(m["x"], m["y"], m["z"], m["vx"], m["vy"], m["vz"]) for m in self.missiles if m["tgt"] == i],
                    drones=[(d["src"].i == i, d["x"], d["y"], d["z"], d["hp"]) for d in self.drones])

    # ---- 主循环 ----
    def step(self):
        if self.rec and self.tick % 2 == 0: self.record()
        self.tick += 1; self.t = self.tick * DT
        t = self.t
        A = ARENA
        if t > A["ring_t0"]:
            u = clamp((t - A["ring_t0"]) / (A["ring_t1"] - A["ring_t0"]), 0, 1)
            self.ring = A["radius"] + (A["ring_r1"] - A["radius"]) * u
        self.clash_cd -= DT
        a, b = self.m
        order = (a, b) if self.tick & 1 else (b, a)
        if self.end is None:
            if (self.tick - 1) % DECIDE == 0 and t > START:
                a.cmd, b.cmd = self.ask()
            for m in order: self.control(m, self.m[1 - m.i])
        else:
            a.cmd = {}; b.cmd = {}
            if self.winner is not None: w = self.m[self.winner]; self.control(w, self.m[1 - w.i])
        for m in order: self.move(m)
        self.collide()
        for m in order:
            if m.mel: self.melee(m, self.m[1 - m.i])
        self.projectiles()
        if self.drones: self.fly()
        if self.end is None:
            for m in order:
                if m.x * m.x + m.z * m.z > (self.ring + 0.5) ** 2:
                    self.damage(None, m, "core", A["ring_dps"] * DT, 0, "ring", m.x, m.y + 5, m.z, quiet=True)
                    if self.tick % 20 == 0: self.ev("burn", m=m.i)
            self.judge(t)
        else:
            self.end_after += DT

    def ask(self):
        vs = (self.view(0), self.view(1))
        out = []
        for i in (0, 1):
            c = self.pilots[i](vs[i]); out.append(c if isinstance(c, dict) else {})
        return out

    def judge(self, t):
        a, b = self.m
        if a.dead or b.dead:
            self.end_t = t
            if a.dead and b.dead:
                self.end = "double"; self.winner = None
                self.ev("double"); return
            self.end = "ko"; self.winner = 1 if a.dead else 0
            src, tgt, w, x, y, z, nx, nz = self.killer
            self.ev("ko", m=tgt.i, s=self.winner, w=w, x=x, y=y, z=z, dx=nx, dz=nz)
        elif t >= self.limit:
            self.end_t = t
            fa, fb = round(a.hp["core"] / a.hp0["core"], 4), round(b.hp["core"] / b.hp0["core"], 4)
            if fa == fb: fa, fb = a.dealt, b.dealt
            self.end = "time"; self.winner = None if fa == fb else 0 if fa > fb else 1
            self.ev("time", s=-1 if self.winner is None else self.winner)

    def control(self, m, e):
        c = m.cmd
        L, C = m.L, m.C
        hp = m.hp
        # 计时
        cd = m.cd
        for s in cd:
            if cd[s] > 0: cd[s] = max(0.0, cd[s] - DT)
        m.dash_cd -= DT; m.bash_cd -= DT; m.knock = max(0.0, m.knock - DT); m.immune = max(0.0, m.immune - DT)
        if m.poise_t > 0: m.poise_t -= DT
        else: m.poise = max(0.0, m.poise - m.poise0 * 0.16 * DT)
        if m.barrier_t > 0:
            m.barrier_t -= DT
            if m.barrier_t <= 0: m.barrier = 0.0; self.ev("barrier_end", m=m.i)
        if m.od_t > 0:
            m.od_t -= DT; m.od = max(0.0, m.od_t / R["od_time"] * 100)
            if m.od_t <= 0: self.ev("od_end", m=m.i); m.od = 0.0
        od = m.od_t > 0
        m.en = min(C["energy"], m.en + C["regen"] * (1.7 if od else 1.0) * DT * (0.35 if m.boost else 1.0))
        m.heat = max(0.0, m.heat - C["cool"] * (1.6 if od else 1.0) * (1.6 if m.over > 0 else 1.0) * (R["barrier_cool"] if m.barrier_t > 0 else R["guard_cool"] if m.shield_up else 1.0) * DT)
        if m.over > 0:
            m.over -= DT
        elif m.heat >= C["heatcap"]:
            m.over = R["overheat"]; m.burst = 0; m.salvo = 0; m.charge = -1.0
            self.ev("overheat", m=m.i)
        # 塔盾
        w = m.w["right"]
        if w["kind"] == "shield":
            if m.shield_down > 0:
                m.shield_down -= DT
                if m.shield_down <= 0 and hp["right"] > 0: m.shield = w["pool"] * 0.5
            m.shield_t -= DT; m.shield_torn -= DT
            up = bool(c.get("right")) and hp["right"] > 0 and m.shield > 0 and m.shield_torn <= 0 and m.stag <= 0 and m.charge < 0 and not m.dead
            if up != m.shield_up: m.shield_up = up; self.ev("guard", m=m.i, on=up)
            if m.shield_t <= 0 and m.shield_down <= 0 and hp["right"] > 0:
                m.shield = min(w["pool"], m.shield + w["regen"] * DT * (0.35 if up else 1.0))
        # 被钩住
        if m.pull_t > 0:
            m.pull_t -= DT
            tx, tz = m.pull_to.x - m.x, m.pull_to.z - m.z
            d = sqrt(tx * tx + tz * tz) + 1e-6
            v = min(e.w["left"].get("pull", 34.0) if m.pull_to is e else 34.0, max(0.0, d - m.r - m.pull_to.r - 1.5) / DT * 0.3)
            m.vx, m.vz = tx / d * v, tz / d * v
        if m.shock_t > 0:
            m.shock_t -= DT
            self.damage(e, m, "core", e.w["left"].get("shock", 0) * DT, 0, "hook", m.x, m.y + 5, m.z, quiet=True)
        if m.stag > 0:
            m.stag -= DT
            m.boost = False
            if m.ground and m.pull_t <= 0:
                f = 1 - 3.0 * DT; m.vx *= f; m.vz *= f
            if m.stag <= 0: self.ev("recover", m=m.i)
            return
        if c.get("od") and m.od >= 100 and not od and not m.dead:
            m.od_t = R["od_time"]; m.heat = 0.0; m.over = 0.0; m.en = float(C["energy"]); m.poise = 0.0; od = True
            self.ev("overdrive", m=m.i)
        # 朝向
        mel = m.mel
        ex, ey, ez = e.center()
        part = c.get("aim", "core")
        if part != "core":
            for z in e.zones():
                if z[0] == part: ex, ey, ez = z[1], z[2], z[3]; break
        mx, my, mz = m.center()
        if m.charge < 0 and not mel:
            lead = c.get("lead", 0.0)
            ex += e.vx * lead; ey += e.vy * lead * 0.6; ez += e.vz * lead
        dx, dy, dz = ex - mx, ey - my, ez - mz
        dh = sqrt(dx * dx + dz * dz) + 1e-6
        turn = C["turn"] * (1.3 if od else 1.0) * (1.0 if hp["head"] > 0 else R["head_turn"])
        if mel: turn *= 0.8 if mel["phase"] == "windup" else 0.15
        if m.charge >= 0:
            b = m.w["back"]
            turn = 0.0 if m.charge >= b["charge"] - b["lock"] else turn * 0.8
        if m.dead: turn = 0.0
        turn *= DT
        m.tyaw = wrap(m.tyaw + clamp(wrap(atan2(dx, dz) - m.tyaw), -turn, turn))
        m.pitch += clamp(atan2(dy, dh) - m.pitch, -turn, turn)
        # 移动
        busy = mel is not None and mel["phase"] != "recover"
        slow = 1.0
        if m.charge >= 0 and m.build["legs"] != "quad": slow = 0.45
        if m.shield_up: slow *= w["slow"]
        sp = m.speed * (1.0 if hp["legs"] > 0 else R["legs_broken"]) * (1.25 if od else 1.0) * slow
        ux, uz = c.get("move") or (0.0, 0.0)
        n = sqrt(ux * ux + uz * uz)
        if n > 1: ux /= n; uz /= n
        if mel: ux = uz = 0.0
        if m.dash_t > 0:
            m.dash_t -= DT
            v = L["dash"] * (1.12 if od else 1.0) * (0.75 if hp["legs"] <= 0 else 1.0)
            m.vx, m.vz = m.dash_dir[0] * v, m.dash_dir[1] * v
            if m.dash_t <= 0: m.vx *= 0.55; m.vz *= 0.55
        elif not busy and m.pull_t <= 0:
            k = L["accel"] * (1.25 if od else 1.0) * DT * (1.0 if m.ground else 0.45) * (0.25 if m.knock > 0 else 1.0)
            if m.boost: sp *= 1.15
            ax, az = ux * sp - m.vx, uz * sp - m.vz
            a = sqrt(ax * ax + az * az)
            if a > k: ax *= k / a; az *= k / a
            m.vx += ax; m.vz += az
        dd = c.get("dash")
        if dd and m.dash_cd <= 0 and m.en >= R["dash_cost"] and m.dash_t <= 0 and m.charge < 0 and not busy and m.pull_t <= 0:
            n = sqrt(dd[0] ** 2 + dd[1] ** 2)
            if n > 1e-6:
                m.dash_dir = (dd[0] / n, dd[1] / n); m.dash_t = R["dash_time"]; m.dash_cd = R["dash_cd"]; m.en -= R["dash_cost"]
                if m.vy < 0: m.vy = 0.0
                m.mel = None
                self.ev("dash", m=m.i, dx=m.dash_dir[0], dz=m.dash_dir[1], y=m.y)
        if c.get("jump") and m.ground and L["jump"] > 0 and m.dash_t <= 0 and hp["legs"] > 0 and not m.mel and m.en > 15 and m.charge < 0:
            m.vy = L["jump"]; m.ground = False; m.en -= R["jump_cost"]
            self.ev("jump", m=m.i)
        m.boost = bool(c.get("hover")) and not m.ground and m.en > 2 and not m.dead
        if m.boost:
            m.vy += (G + 8.0) * DT if m.vy < 6 else G * DT * 0.6
            m.en -= R["hover_cost"] * DT
        # 腿部朝向（只给画面用）：跟着移动方向，但不超过躯干 60 度
        ty = m.tyaw
        if m.vx * m.vx + m.vz * m.vz > 9:
            d = wrap(atan2(m.vx, m.vz) - m.tyaw)
            if abs(d) > pi / 2: d = wrap(d + pi)
            ty = m.tyaw + clamp(d, -1.0, 1.0)
        m.yaw = wrap(m.yaw + clamp(wrap(ty - m.yaw), -5.0 * DT, 5.0 * DT))
        if self.end is None: self.fire(m, e, c, od)

    def muzzle(self, m, slot):
        fx, fz = m.fwd(); rx, rz = -fz, fx; s = m.scale
        if slot == "left": o = (-2.6, 5.0, 3.6)
        else: o = (1.3, 8.4, 2.0) if m.wid["back"] == "rail" else (0.0, 8.2, -1.0)
        return m.x + rx * o[0] * s + fx * o[2] * s, m.y + (o[1] + m.lift) * s, m.z + rz * o[0] * s + fz * o[2] * s

    def fire(self, m, e, c, od):
        rate = R["od_rate"] if od else 1.0
        ok = m.over <= 0 and not m.dead
        cd = m.cd
        # 左臂
        w = m.w["left"]; k = w["kind"]
        free = m.mel is None or m.mel["phase"] == "recover"
        want = ok and c.get("left") and m.hp["left"] > 0 and free
        if k == "gun":
            if w["spin"]: m.spin = clamp(m.spin + (DT if want else -DT * 1.2), 0, w["spin"])
            if want and cd["left"] <= 0 and m.burst == 0 and m.spin >= w["spin"]:
                m.burst = w["burst"]; m.burst_t = 0.0; cd["left"] = w["cycle"] / rate
            if m.burst > 0 and ok and m.hp["left"] > 0:
                m.burst_t -= DT
                if m.burst_t <= 0:
                    m.burst -= 1; m.burst_t = w["gap"]; self.shoot(m, e, "left", w)
                    m.heat += w["heat"]
        elif want and cd["left"] <= 0 and m.dash_t <= 0:
            cd["left"] = w["cd"] / rate; m.heat += w["heat"]
            self.shoot(m, e, "left", w)
            self.ev("hook", m=m.i)
        # 右臂近战
        w = m.w["right"]
        if w["kind"] == "melee" and ok and c.get("right") and m.hp["right"] > 0 and m.pull_t <= 0:
            if m.mel is None:
                if cd["right"] <= 0 and m.dash_t <= 0.1 and m.charge < 0: self.start_melee(m, e, 0)
            elif m.mel["phase"] == "recover" and m.mel["n"] + 1 < len(w["dmg"]) and m.mel["pt"] > 0.05:
                self.start_melee(m, e, m.mel["n"] + 1)
        # 背部
        w = m.w["back"]; k = w["kind"]
        go = ok and c.get("back") and m.hp["back"] > 0 and cd["back"] <= 0
        if k == "missile":
            if go and m.salvo == 0:
                m.salvo = w["n"]; m.salvo_t = 0.0; cd["back"] = w["cd"] / rate; m.heat += w["heat"]
                self.ev("salvo", m=m.i)
            if m.salvo > 0:
                m.salvo_t -= DT
                if m.salvo_t <= 0:
                    m.salvo -= 1; m.salvo_t = w["gap"]; self.launch(m, e, w, m.salvo)
        elif k == "rail":
            if go and m.charge < 0 and not m.mel and m.dash_t <= 0:
                m.charge = 0.0; self.ev("charge", m=m.i, d=w["charge"])
            if m.charge >= 0:
                was = m.charge; m.charge += DT * rate
                lk = w["charge"] - w["lock"]
                if was < lk <= m.charge: self.ev("lock", m=m.i)
                if m.charge >= w["charge"]: self.rail(m, e, w)
        elif go and k == "barrier":
            m.barrier = float(w["pool"]); m.barrier_t = w["dur"]; cd["back"] = w["cd"] / rate; m.heat += w["heat"]
            self.ev("barrier", m=m.i, d=w["dur"])
        elif go and k == "drones":
            cd["back"] = w["cd"] / rate; m.heat += w["heat"]
            self.ev("drones", m=m.i)
            for j in range(w["n"]):
                x, y, z = self.muzzle(m, "back")
                r = dict(t0=round(self.t, 4), o=m.i, w="drone", path=[]) if self.rec else None
                if r: self.shots.append(r)
                self.drones.append(dict(src=m, k=j, x=x, y=y, z=z, vx=0.0, vy=12.0, vz=0.0, hp=float(w["hp"]), age=0.0, cd=0.7 + 0.18 * j, w=w, rec=r, n=0, shots=0))

    def bullet(self, m, w, wid, x, y, z, dx, dy, dz, k):
        """k 是固定散布序列里的第几发"""
        a = w["spread"] * sin(k * 2.399) * (0.4 + 0.6 * ((k * 7) % 5) / 4); b = w["spread"] * cos(k * 2.399 * 1.3) * 0.7
        if wid != "drones" and m.hp["head"] <= 0: a *= R["head_spread"]; b *= R["head_spread"]
        ca, sa = cos(a), sin(a)
        dx, dz = dx * ca + dz * sa, dz * ca - dx * sa; dy += b
        v = w["speed"]
        s = dict(o=m.i, w=wid, x=x, y=y, z=z, vx=dx * v, vy=dy * v, vz=dz * v, life=w["life"], dmg=w["dmg"], imp=w["impact"], rec=None)
        if self.rec:
            r = s["rec"] = dict(t0=round(self.t, 4), o=m.i, w=wid, p0=[round(x, 2), round(y, 2), round(z, 2)], v=[round(s["vx"], 2), round(s["vy"], 2), round(s["vz"], 2)])
            self.shots.append(r)
        self.live.append(s)
        return s

    def shoot(self, m, e, slot, w):
        x, y, z = self.muzzle(m, slot)
        # 会聚到瞄准点
        ex, ey, ez = e.center()
        dist = max(8.0, sqrt((ex - m.x) ** 2 + (ez - m.z) ** 2))
        fx, fz = m.fwd(); cp, sp = cos(m.pitch), sin(m.pitch)
        mx, my, mz = m.center()
        dx, dy, dz = mx + fx * cp * dist - x, my + sp * dist - y, mz + fz * cp * dist - z
        n = sqrt(dx * dx + dy * dy + dz * dz); dx /= n; dy /= n; dz /= n
        if w["kind"] == "hook":
            s = self.bullet(m, dict(w, spread=0.0, dmg=w["dmg"]), "hook", x, y, z, dx, dy, dz, 0); return
        for _ in range(w["pellets"]):
            m.shots += 1
            self.bullet(m, w, m.wid[slot], x, y, z, dx, dy, dz, m.shots)

    def launch(self, m, e, w, k):
        x, y, z = self.muzzle(m, "back")
        fx, fz = m.fwd(); rx, rz = -fz, fx
        sg = (k % 4 - 1.5) / 1.5; up = 0.9 + 0.25 * (k // 4)
        dx, dy, dz = rx * sg * 0.75 + fx * 0.45, up, rz * sg * 0.75 + fz * 0.45
        n = sqrt(dx * dx + dy * dy + dz * dz)
        v = w["speed0"]
        rec = None
        if self.rec: rec = dict(t0=round(self.t, 4), o=m.i, w="pod", path=[]); self.shots.append(rec)
        self.missiles.append(dict(x=x + rx * sg * 0.9, y=y, z=z + rz * sg * 0.9, vx=dx / n * v, vy=dy / n * v, vz=dz / n * v, age=0.0, src=m, tgt=e.i, w=w, k=k, rec=rec, n=0))

    def rail(self, m, e, w):
        m.charge = -1.0; m.cd["back"] = w["cd"]; m.heat += w["heat"]
        x, y, z = self.muzzle(m, "back")
        fx, fz = m.fwd(); cp, sp = cos(m.pitch), sin(m.pitch)
        mx, my, mz = m.center(); ex, ey, ez = e.center()
        D = max(8.0, sqrt((ex - mx) ** 2 + (ez - mz) ** 2))
        dx, dy, dz = mx + fx * cp * D - x, my + sp * D - y, mz + fz * cp * D - z
        n = sqrt(dx * dx + dy * dy + dz * dz); dx /= n; dy /= n; dz /= n
        far = 110.0
        if dy < -1e-3: far = min(far, y / -dy)
        x1, y1, z1 = x + dx * far, y + dy * far, z + dz * far
        dmg = w["dmg"]; hit = None
        cv = self.seg_cover(x, y, z, x1, y1, z1); mh = self.seg_mech(e, x, y, z, x1, y1, z1, 0.25)
        if cv and (not mh or cv[0] < mh[0]):
            u = cv[0]
            self.cover_hit(cv[1], 420, x + (x1 - x) * u, y + (y1 - y) * u, z + (z1 - z) * u, dx, dz)
            dmg *= 0.5
        if mh:
            u = mh[0]; hx, hy, hz = x + (x1 - x) * u, y + (y1 - y) * u, z + (z1 - z) * u
            hit = mh[1]
        self.ev("rail", m=m.i, x=x, y=y, z=z, x1=x1, y1=y1, z1=z1, hit=hit or "")
        m.vx -= dx * 9; m.vz -= dz * 9
        if mh:
            e.vx += dx * w["knock"]; e.vz += dz * w["knock"]; e.knock = max(e.knock, 0.25)
            self.damage(m, e, hit, dmg, w["impact"], "rail", hx, hy, hz, dx, dz)

    # ---- 近战 ----
    def start_melee(self, m, e, n):
        w = m.w["right"]
        m.mel = dict(n=n, phase="windup", pt=0.0, w=w, hit=False, dir=atan2(e.x - m.x, e.z - m.z))
        m.heat += w["heat"]; m.dash_t = 0.0
        self.ev("melee", m=m.i, w=m.wid["right"], n=n, wu=w["windup"][n], ac=w["active"], rc=w["recover"])

    def melee(self, m, e):
        a = m.mel; w = a["w"]; a["pt"] += DT; n = a["n"]
        dx, dz = e.x - m.x, e.z - m.z; d = sqrt(dx * dx + dz * dz) + 1e-6
        wu = w["windup"][n]
        if a["phase"] != "recover":
            u = a["pt"] / wu if a["phase"] == "windup" else 1.0
            tr = (1.4 if m.wid["right"] == "lance" else 2.4) * DT
            a["dir"] = wrap(a["dir"] + clamp(wrap(atan2(dx, dz) - a["dir"]), -tr, tr))
            gap = d - (m.r + e.r + w["reach"] - 5.3)
            v = 2.0
            if u > w["hot"] or n > 0:
                v = w["lunge"] * (1.0 if a["phase"] == "windup" else 0.45) * (1.1 if m.od_t > 0 else 1.0)
            if gap < 0: v = 0.0
            elif gap < 6: v = min(v, gap / DT * 0.35)
            m.vx, m.vz = sin(a["dir"]) * v, cos(a["dir"]) * v
            if not m.ground or e.y > m.y + 2:
                m.vy = clamp((e.y - m.y) * 9, -40, 30)
                if m.y <= 0.05 and m.vy <= 0: m.vy = 0.0
                else: m.ground = False
        if a["phase"] == "windup" and a["pt"] >= wu:
            a["phase"] = "active"; a["pt"] = 0.0; self.ev("swing", m=m.i, w=m.wid["right"], n=n)
        if a["phase"] == "active":
            nx, nz = dx / d, dz / d
            # 拼刀
            o = e.mel
            if o and self.clash_cd <= 0 and not a["hit"] and d < max(9.5, w["reach"] + 1.5) and (o["phase"] == "active" or (o["phase"] == "windup" and o["pt"] > o["w"]["windup"][o["n"]] - 0.16)):
                self.clash_cd = 0.8
                self.ev("clash", x=(m.x + e.x) / 2, y=(m.y + e.y) / 2 + 5.4, z=(m.z + e.z) / 2, dx=nx, dz=nz)
                m.vx, m.vz = -nx * 24, -nz * 24; e.vx, e.vz = nx * 24, nz * 24
                for q in (m, e):
                    q.mel = None; q.knock = 0.4; q.cd["right"] = 0.55; q.poise = min(q.poise0 * 0.96, q.poise + 90)
                    if q.od_t <= 0: q.od = min(100.0, q.od + 14)
                return
            if not a["hit"] and d < w["reach"] + e.r * 0.6 and abs(wrap(atan2(dx, dz) - a["dir"])) < w["arc"] and abs(e.y - m.y) < 5:
                a["hit"] = True
                hx, hy, hz = e.x - nx * e.r * 0.8, e.y + (5.4 + e.lift) * e.scale, e.z - nz * e.r * 0.8
                # 砍在举起的塔盾上：自己被弹开
                if e.shield_up and abs(wrap(atan2(-nx, -nz) - e.tyaw)) < e.w["right"]["arc"]:
                    self.ev("parry", m=e.i, x=hx, y=hy, z=hz, dx=nx, dz=nz)
                    self.damage(m, e, "core", w["dmg"][n] * e.w["right"]["melee"], w["impact"][n], m.wid["right"], hx, hy, hz, nx, nz)
                    m.vx, m.vz = -nx * 20, -nz * 20; m.knock = 0.4; m.mel = None; m.cd["right"] = w["cd"] + 0.5
                    if m.immune <= 0 and m.stag <= 0:
                        m.poise += e.w["right"]["parry"]; m.poise_t = 0.9
                        if m.poise >= m.poise0: self.stagger(m, e.i, "shield")
                    return
                part = m.cmd.get("aim", "core")
                if part not in e.hp or e.hp[part] <= 0: part = "core"
                k = w["knock"][n] / (0.6 + e.mass / 80.0)
                e.vx = e.vx * 0.2 + nx * k; e.vz = e.vz * 0.2 + nz * k
                if w["knock"][n] > 20: e.knock = 0.55; e.vy = max(e.vy, 4.5 if e.mass > 50 else 7.0); e.ground = False
                self.damage(m, e, part, w["dmg"][n], w["impact"][n], m.wid["right"], hx, hy, hz, nx, nz)
                self.ev("slash", m=m.i, w=m.wid["right"], n=n, x=hx, y=hy, z=hz, dx=nx, dz=nz)
            if m.mel and a["pt"] >= w["active"]:
                a["phase"] = "recover"; a["pt"] = 0.0
        elif a["phase"] == "recover" and a["pt"] >= w["recover"]:
            m.mel = None; m.cd["right"] = w["cd"]

    # ---- 运动和碰撞 ----
    def move(self, m):
        if m.dead and m.ground:
            f = 1 - 2.2 * DT; m.vx *= f; m.vz *= f
        m.x += m.vx * DT; m.z += m.vz * DT
        if not m.ground:
            if m.dash_t <= 0: m.vy -= G * DT
            else: m.vy = 0.0
            m.y += m.vy * DT
            if m.y <= 0:
                v = -m.vy
                m.y = 0.0; m.vy = 0.0; m.ground = True
                if v > 4: self.ev("land", m=m.i, v=v)
        # 场边
        lim = ARENA["radius"] - m.r; d = m.x * m.x + m.z * m.z
        if d > lim * lim:
            d = sqrt(d); nx, nz = m.x / d, m.z / d
            vn = m.vx * nx + m.vz * nz
            m.x, m.z = nx * lim, nz * lim
            if vn > 0:
                m.vx -= vn * nx * 1.3; m.vz -= vn * nz * 1.3
                if vn > 17 and m.knock > 0: self.slam(m, None, vn, m.x + nx * m.r, m.z + nz * m.r, nx, nz)

    def slam(self, m, c, v, x, z, nx, nz):
        self.ev("slam", m=m.i, c=c["id"] if c else -1, v=v, x=x, y=m.y + 4.0, z=z, dx=nx, dz=nz)
        if not m.dead:
            self.damage(self.m[1 - m.i], m, "core", 55 + v * 1.6, 70, "slam", x, m.y + 4, z, nx, nz)
        m.knock = 0.0

    def collide(self):
        for m in self.m:
            for c in self.covers:
                if c["hp"] <= 0 or m.y > c["h"]: continue
                dx, dz = m.x - c["x"], m.z - c["z"]; lim = m.r * 0.8 + c["r"]; d = dx * dx + dz * dz
                if d < lim * lim:
                    d = sqrt(d) + 1e-9
                    nx, nz = dx / d, dz / d
                    vn = -(m.vx * nx + m.vz * nz)
                    if vn > 16 and (m.knock > 0 or m.dead):
                        self.cover_hit(c, 9999, c["x"] + nx * c["r"], m.y + 3.5, c["z"] + nz * c["r"], -nx, -nz)
                        self.slam(m, c, vn, c["x"] + nx * c["r"], c["z"] + nz * c["r"], -nx, -nz)
                        m.vx *= 0.45; m.vz *= 0.45
                    else:
                        m.x, m.z = c["x"] + nx * lim, c["z"] + nz * lim
                        if vn > 0: m.vx += vn * nx; m.vz += vn * nz
                        if m.dash_t > 0 and vn > 20: m.dash_t = min(m.dash_t, 0.05)
        a, b = self.m
        dx, dz = b.x - a.x, b.z - a.z; d = sqrt(dx * dx + dz * dz) + 1e-9; lim = (a.r + b.r) * 0.95
        if d < lim + 1.6 and abs(a.y - b.y) < 7:
            nx, nz = dx / d, dz / d
            # 举盾冲撞
            hit = []
            for m, e, s in ((a, b, 1), (b, a, -1)):
                if m.shield_up and m.dash_t > 0 and m.bash_cd <= 0 and (m.dash_dir[0] * nx + m.dash_dir[1] * nz) * s > 0.6: hit.append((m, e, s))
            for m, e, s in hit:
                w = m.w["right"]; m.bash_cd = w["bash_cd"]; m.dash_t = 0.0
                k = w["knock"] / (0.6 + e.mass / 80.0)
                e.vx, e.vz = nx * s * k, nz * s * k; e.knock = 0.5; m.vx *= 0.2; m.vz *= 0.2
                if e.mel and len(hit) == 1: e.mel = None; e.cd["right"] = 0.8
                x, y, z = (a.x + b.x) / 2, (a.y + b.y) / 2 + 5.2, (a.z + b.z) / 2
                self.ev("bash", m=m.i, x=x, y=y, z=z, dx=nx * s, dz=nz * s)
                self.damage(m, e, "core", w["bash"], w["bash_impact"], "shield", x, y, z, nx * s, nz * s)
            if d < lim:
                o = lim - d; ma, mb = a.mass, b.mass; s = ma + mb
                a.x -= nx * o * mb / s; a.z -= nz * o * mb / s; b.x += nx * o * ma / s; b.z += nz * o * ma / s

    def projectiles(self):
        if self.live:
            keep = []
            for s in self.live:
                x0, y0, z0 = s["x"], s["y"], s["z"]
                x1, y1, z1 = x0 + s["vx"] * DT, y0 + s["vy"] * DT, z0 + s["vz"] * DT
                s["life"] -= DT
                e = self.m[1 - s["o"]]; m = self.m[s["o"]]
                best = None
                cv = self.seg_cover(x0, y0, z0, x1, y1, z1)
                if cv: best = (cv[0], "cover", cv[1])
                mh = self.seg_mech(e, x0, y0, z0, x1, y1, z1)
                if mh and (best is None or mh[0] < best[0]): best = (mh[0], "mech", mh[1])
                if y1 < 0.05 and y0 > y1:
                    u = clamp((y0 - 0.05) / (y0 - y1), 0, 1)
                    if best is None or u < best[0]: best = (u, "ground", None)
                # 打爆来袭导弹和无人机
                for q in self.missiles:
                    if q["src"].i != s["o"] and (q["x"] - x1) ** 2 + (q["y"] - y1) ** 2 + (q["z"] - z1) ** 2 < 4.84 and q["age"] > 0.25:
                        q["dead"] = "shot"; best = (1.0, "missile", None); break
                for q in self.drones:
                    if q["src"].i != s["o"] and (q["x"] - x1) ** 2 + (q["y"] - y1) ** 2 + (q["z"] - z1) ** 2 < 5.8:
                        q["hp"] -= s["dmg"]; best = (1.0, "drone", None); break
                if best or s["life"] <= 0 or x1 * x1 + z1 * z1 > 3600:
                    u = best[0] if best else 1.0
                    hx, hy, hz = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, z0 + (z1 - z0) * u
                    r = s["rec"]
                    if r is not None:
                        r["t1"] = round(self.t - DT + DT * u, 4); r["p1"] = [round(hx, 2), round(hy, 2), round(hz, 2)]
                        r["e"] = best[1] if best else "miss"
                    if best and best[1] == "mech":
                        if r is not None: r["p"] = best[2]
                        n = sqrt(s["vx"] ** 2 + s["vz"] ** 2) + 1e-9; nx, nz = s["vx"] / n, s["vz"] / n
                        if s["w"] == "hook": self.hooked(m, e, best[2], hx, hy, hz, nx, nz)
                        else: self.damage(m, e, best[2], s["dmg"], s["imp"], s["w"], hx, hy, hz, nx, nz)
                    elif best and best[1] == "cover":
                        n = sqrt(s["vx"] ** 2 + s["vz"] ** 2) + 1e-9
                        self.cover_hit(best[2], s["dmg"] * 1.2, hx, hy, hz, s["vx"] / n, s["vz"] / n)
                        if s["w"] == "hook" and best[2]["hp"] > 0 and not m.dead and m.stag <= 0:   # 钩住掩体：把自己拉过去
                            m.pull_t = m.w["left"]["hold"]; m.pull_to = _Anchor(best[2]); m.mel = None; m.charge = -1.0
                            self.ev("grapple", m=m.i, x=hx, y=hy, z=hz)
                    continue
                s["x"], s["y"], s["z"] = x1, y1, z1
                keep.append(s)
            self.live = keep
        if self.missiles: self.guide()

    def hooked(self, m, e, part, x, y, z, nx, nz):
        w = m.w["left"]
        front = e.shield_up and abs(wrap(atan2(-nx, -nz) - e.tyaw)) < e.w["right"]["arc"]
        blocked = e.barrier_t > 0 or front
        self.damage(m, e, part, w["dmg"], w["impact"], "hook", x, y, z, nx, nz)
        self.ev("hooked", m=e.i, s=m.i, x=x, y=y, z=z, ok=not blocked)
        if front and e.barrier_t <= 0: e.shield_torn = w["tear"]          # 钩在盾上：人拉不动，但能把盾扯开一会儿
        if blocked or e.dead: return
        e.pull_t = w["hold"]; e.pull_to = m; e.shock_t = 1.0; e.dash_t = 0.0
        if e.mel: e.mel = None; e.cd["right"] = 0.5
        e.charge = -1.0

    def guide(self):
        keep = []
        for q in self.missiles:
            w = q["w"]; e = self.m[q["tgt"]]
            q["age"] += DT; q["n"] += 1
            if q["rec"] is not None and q["n"] % 3 == 1: q["rec"]["path"].append([round(q["x"], 2), round(q["y"], 2), round(q["z"], 2)])
            v = sqrt(q["vx"] ** 2 + q["vy"] ** 2 + q["vz"] ** 2)
            if q["age"] > 0.28 and not e.dead:
                ex, ey, ez = e.center(); ey -= 1.0
                # 每枚错开一点落点，免得挤成一条线
                k = q["k"]; ex += 1.6 * sin(k * 2.4); ez += 1.6 * cos(k * 2.4)
                dx, dy, dz = ex - q["x"], ey - q["y"], ez - q["z"]; d = sqrt(dx * dx + dy * dy + dz * dz) + 1e-9
                tl = clamp(d / 60, 0, 0.5); dx += e.vx * tl; dz += e.vz * tl; d = sqrt(dx * dx + dy * dy + dz * dz) + 1e-9
                dx, dy, dz = dx / d, dy / d, dz / d
                ux, uy, uz = q["vx"] / v, q["vy"] / v, q["vz"] / v
                ang = math.acos(clamp(ux * dx + uy * dy + uz * dz, -1, 1))
                tr = w["turn"] * DT * (1.0 if q["age"] < 2.0 else 0.6)
                f = 1.0 if ang <= tr else tr / ang
                ux += (dx - ux) * f; uy += (dy - uy) * f; uz += (dz - uz) * f
                n = sqrt(ux * ux + uy * uy + uz * uz) + 1e-9
                v = min(w["speed"], v + 62 * DT)
                q["vx"], q["vy"], q["vz"] = ux / n * v, uy / n * v, uz / n * v
            x0, y0, z0 = q["x"], q["y"], q["z"]
            x1, y1, z1 = x0 + q["vx"] * DT, y0 + q["vy"] * DT, z0 + q["vz"] * DT
            boom = q.get("dead")
            if not boom:
                if y1 <= 0.1: boom = "ground"
                elif q["age"] > 3.4: boom = "fuse"
                else:
                    cv = self.seg_cover(x0, y0, z0, x1, y1, z1)
                    if cv and q["age"] > 0.2: boom = "cover"; self.cover_hit(cv[1], 90, x1, y1, z1, q["vx"] / v, q["vz"] / v)
                    elif not e.dead and self.seg_mech(e, x0, y0, z0, x1, y1, z1, 0.35): boom = "mech"
            q["x"], q["y"], q["z"] = x1, max(0.1, y1), z1
            if boom:
                r = q["rec"]
                if r is not None: r["path"].append([round(q["x"], 2), round(q["y"], 2), round(q["z"], 2)]); r["t1"] = round(self.t, 4); r["e"] = boom
                self.ev("boom", o=q["src"].i, x=q["x"], y=q["y"], z=q["z"], by=boom)
                if boom != "shot": self.splash(q["src"], q["x"], q["y"], q["z"], w["splash"], w["dmg"], w["impact"], "pod")
            else: keep.append(q)
        self.missiles = keep

    def fly(self):
        """无人机：绕着主人飞，各自瞄准开火"""
        keep = []
        for q in self.drones:
            m, w = q["src"], q["w"]; e = self.m[1 - m.i]
            q["age"] += DT; q["n"] += 1; q["cd"] -= DT
            a = self.t * 1.7 + q["k"] * 2 * pi / w["n"] + m.i * pi
            tx, ty, tz = m.x + 6.0 * sin(a), m.y + 9.5 + 0.8 * sin(self.t * 2.3 + q["k"]), m.z + 6.0 * cos(a)
            f = 1 - 4.0 * DT
            q["vx"] = q["vx"] * f + (tx - q["x"]) * 14 * DT; q["vy"] = q["vy"] * f + (ty - q["y"]) * 14 * DT; q["vz"] = q["vz"] * f + (tz - q["z"]) * 14 * DT
            q["x"] += q["vx"] * DT; q["y"] += q["vy"] * DT; q["z"] += q["vz"] * DT
            r = q["rec"]
            gone = "shot" if q["hp"] <= 0 else "fuse" if q["age"] >= w["dur"] or m.dead or self.end else None
            if r is not None and (q["n"] % 3 == 1 or gone): r["path"].append([round(q["x"], 2), round(q["y"], 2), round(q["z"], 2)])
            if gone:
                if r is not None: r["t1"] = round(self.t, 4); r["e"] = gone
                self.ev("drone_down", m=m.i, x=q["x"], y=q["y"], z=q["z"], by=gone)
                continue
            keep.append(q)
            if q["cd"] <= 0 and not e.dead and m.stag <= 0:
                q["cd"] = w["cycle"] / (R["od_rate"] if m.od_t > 0 else 1.0)
                ex, ey, ez = e.center(); dx, dy, dz = ex - q["x"], ey - q["y"], ez - q["z"]
                d = sqrt(dx * dx + dy * dy + dz * dz); tl = d / w["speed"] * 0.6
                dx += e.vx * tl; dz += e.vz * tl; d = sqrt(dx * dx + dy * dy + dz * dz)
                if d < w["speed"] * w["life"] and self.seg_cover(q["x"], q["y"], q["z"], ex, ey, ez) is None:
                    q["shots"] += 1
                    self.bullet(m, w, "drones", q["x"], q["y"], q["z"], dx / d, dy / d, dz / d, q["shots"] * 2 + q["k"])
        self.drones = keep

    def record(self):
        row = []
        for m in self.m:
            fl = (1 if m.ground else 0) | (2 if m.dash_t > 0 else 0) | (4 if m.boost else 0) | (8 if m.stag > 0 else 0) | (16 if m.od_t > 0 else 0) | (32 if m.over > 0 else 0) | (64 if m.charge >= 0 else 0) | (128 if m.mel else 0) | (256 if m.dead else 0) | (512 if (m.spin > 0.05) else 0) | (1024 if m.shield_up else 0) | (2048 if m.barrier_t > 0 else 0) | (4096 if m.pull_t > 0 else 0)
            row.append([round(m.x, 3), round(m.y, 3), round(m.z, 3), round(m.vx, 2), round(m.vy, 2), round(m.vz, 2), round(m.yaw, 4), round(m.tyaw, 4), round(m.pitch, 4), fl,
                        *[round(m.hp[p]) for p in PARTS], round(m.en), round(m.heat), round(m.poise), round(m.od), round(m.shield), round(m.barrier)])
        row.append(round(self.ring, 2))
        self.frames.append(row)

    def run(self, tail=None):
        if tail is None: tail = 6.0 if self.rec else 0.0
        while self.end is None or self.end_after < tail:
            self.step()
        for s in self.live:
            r = s["rec"]
            if r is not None: r.setdefault("t1", round(self.t, 4)); r.setdefault("p1", [round(s["x"], 2), round(s["y"], 2), round(s["z"], 2)]); r.setdefault("e", "miss")
        for q in self.missiles:
            if q["rec"] is not None: q["rec"].setdefault("t1", round(self.t, 4)); q["rec"].setdefault("e", "fuse")
        return self

    def replay(self, names, meta=None):
        from . import __version__
        return dict(format="mecha-replay/2", engine=__version__, dt=1 / 30, arena=dict(ARENA), covers=[{k: c[k] for k in ("id", "kind", "x", "z", "r", "h")} for c in make_covers(self.seed)],
                    parts=dict(legs=LEGS, cores=CORES, weapons=WEAPONS), order=list(PARTS), meta=meta or {},
                    mechs=[dict(build=dict(m.build, id=("a", "b")[m.i], name=names[m.i]), pilot=names[m.i], hp0=m.hp0, scale=m.scale, r=m.r, mass=m.mass, energy=m.C["energy"], heatcap=m.C["heatcap"], poise=m.poise0,
                                shield=m.w["right"].get("pool", 0), barrier=m.w["back"].get("pool", 0), cost=cost(m.build)) for m in self.m],
                    frames=self.frames, shots=self.shots, events=self.events,
                    result=dict(end=self.end, winner=self.winner, t=round(self.end_t, 3)))


class _Anchor:
    def __init__(self, c): self.x, self.z, self.r = c["x"], c["z"], c["r"]
