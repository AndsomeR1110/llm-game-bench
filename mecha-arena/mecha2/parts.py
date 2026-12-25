"""第二版规则的零件表和场地数值。引擎只认这里的数，改平衡就改这里。
第一版在 mecha/ 里，原样保留，两版的成绩不能混着比。

cost 配装点数，mass 吨位，load 腿能扛的上限（不含腿自己）。时间单位秒，距离米，角度弧度。
没花完的点数每点换 SPARE_HP 点核心血量。"""
BUDGET = 100
SPARE_HP = 25.0
SLOTS = ("legs", "core", "right", "left", "back")
PARTS = ("core", "head", "right", "left", "legs", "back")

LEGS = {
    "raptor": dict(name="反关节腿", cost=21, mass=9, hp=950, speed=17.0, accel=60.0, dash=50.0, jump=17.0, load=36, poise=1.0, lift=0.0, armor=0),
    "biped":  dict(name="重型双足", cost=20, mass=18, hp=1500, speed=12.0, accel=36.0, dash=38.0, jump=11.0, load=62, poise=1.1, lift=0.0, armor=700),
    "quad":   dict(name="四足底盘", cost=22, mass=22, hp=1900, speed=10.5, accel=44.0, dash=32.0, jump=8.0, load=76, poise=1.4, lift=-0.9, armor=1140),
    "wheel":  dict(name="轮足", cost=20, mass=12, hp=1050, speed=22.0, accel=30.0, dash=44.0, jump=0.0, load=48, poise=0.95, lift=-0.4, armor=580),
    "hover":  dict(name="悬浮底盘", cost=22, mass=10, hp=900, speed=18.0, accel=20.0, dash=42.0, jump=0.0, load=42, poise=0.85, lift=-0.6, armor=760, float=2.2, rise=5.2),
    "tank":   dict(name="履带底盘", cost=20, mass=24, hp=2000, speed=13.0, accel=30.0, dash=30.0, jump=0.0, load=72, poise=1.3, lift=-1.3, armor=1200, siege=0.5, siege_rate=1.3, siege_guard=0.85),
    "blink":  dict(name="闪跃足", cost=22, mass=9, hp=900, speed=15.0, accel=54.0, dash=46.0, jump=13.0, load=38, poise=0.95, lift=0.0, armor=380, blink=12.0, blink_cd=1.0),
}
CORES = {
    "swift":   dict(name="轻型机体", cost=18, mass=10, hp=2990, head=590, arm=810, turn=4.8, energy=158, regen=51, heatcap=100, cool=19, poise=475, radius=2.3),
    "ranger":  dict(name="中型机体", cost=21, mass=16, hp=2930, head=600, arm=850, turn=3.5, energy=112, regen=30, heatcap=120, cool=19, poise=560, radius=2.55),
    "bulwark": dict(name="重型机体", cost=25, mass=24, hp=3080, head=640, arm=920, turn=2.4, energy=92, regen=23, heatcap=140, cool=18, poise=695, radius=2.9),
    "furnace": dict(name="熔炉机体", cost=22, mass=17, hp=2700, head=580, arm=820, turn=3.4, energy=105, regen=28, heatcap=130, cool=16.5, poise=560, radius=2.6, hot=0.35, blast=95, blast_r=11.0, burn_self=90),
    "twin":    dict(name="双心机体", cost=23, mass=15, hp=2030, head=545, arm=780, turn=3.7, energy=112, regen=31, heatcap=115, cool=18.5, poise=490, radius=2.5, revive=0.28, wave=70, wave_r=13.0),
}
WEAPONS = {
    # 右臂
    "blade":   dict(name="热能长刀", kind="melee", slot="right", cost=22, mass=4, dmg=(104, 116, 202), impact=(64, 74, 160), windup=(0.26, 0.17, 0.30), active=0.13, recover=0.42, cd=1.1, lunge=62.0, reach=6.6, arc=1.15, hot=0.15, knock=(7, 7, 26), heat=5),
    "ram":     dict(name="液压冲击拳", kind="melee", slot="right", cost=22, mass=12, dmg=(600,), impact=(430,), windup=(0.52,), active=0.14, recover=0.85, cd=1.6, lunge=52.0, reach=6.4, arc=1.15, hot=0.35, knock=(42,), heat=16),
    "lance":   dict(name="突击长枪", kind="melee", slot="right", cost=22, mass=7, dmg=(315, 368), impact=(120, 190), windup=(0.40, 0.26), active=0.12, recover=0.55, cd=1.4, lunge=70.0, reach=9.6, arc=0.45, hot=0.30, knock=(8, 24), heat=8),
    "shield":  dict(name="塔盾", kind="shield", slot="right", cost=18, mass=11, pool=915, bullets=0.65, melee=1.3, regen=17.6, delay=2.5, down=6.0, arc=1.15, slow=0.80, bash=85, bash_impact=230, bash_cd=2.4, knock=26, parry=90),
    "flail":   dict(name="链锤", kind="melee", slot="right", cost=21, mass=10, dmg=(304, 360), impact=(150, 210), windup=(0.52, 0.40), active=0.20, recover=0.60, cd=1.5, lunge=26.0, reach=10.8, arc=3.2, hot=0.30, knock=(14, 30), heat=9, sweep=True, around=0.6),
    "saw":     dict(name="圆盘锯", kind="saw", slot="right", cost=21, mass=7, dps=81, impact=130, tear=1.5, grind=1.9, reach=7.4, arc=0.7, latch=17.0, grip=0.62, heat=36.0),
    "claw":    dict(name="擒抱爪", kind="melee", slot="right", cost=22, mass=9, dmg=(224,), impact=(120,), windup=(0.42,), active=0.15, recover=0.70, cd=2.4, lunge=66.0, reach=7.0, arc=0.9, hot=0.28, knock=(0,), heat=9, grab=0.62, throw=50.0, throw_dmg=165),
    # 左臂
    "rifle":   dict(name="三连发机炮", kind="gun", slot="left", cost=18, mass=5, dmg=10.1, impact=7, speed=175.0, burst=3, gap=0.07, cycle=0.42, heat=3.0, spin=0.0, spread=0.010, life=1.1, pellets=1),
    "gatling": dict(name="六管转轮炮", kind="gun", slot="left", cost=18, mass=9, dmg=6.4, impact=6, speed=165.0, burst=1, gap=0.0, cycle=0.072, heat=1.7, spin=0.38, spread=0.020, life=1.1, pellets=1),
    "shotgun": dict(name="霰弹炮", kind="gun", slot="left", cost=17, mass=8, dmg=12.4, impact=15, speed=140.0, burst=1, gap=0.0, cycle=0.95, heat=12.0, spin=0.0, spread=0.085, life=0.30, pellets=9),
    "hook":    dict(name="钩锁", kind="hook", slot="left", cost=17, mass=6, dmg=106, impact=170, speed=112.0, life=0.40, cd=3.4, pull=34.0, hold=0.38, tear=1.1, shock=129, heat=6),
    "flame":   dict(name="喷火器", kind="flame", slot="left", cost=17, mass=7, dps=183, impact=55, reach=16.5, arc=0.30, warm=26.0, burn=26, burn_t=2.2, heat=13.0),
    "mortar":  dict(name="榴弹炮", kind="mortar", slot="left", cost=18, mass=9, dmg=283, impact=110, splash=7.6, cd=1.25, heat=10.0, max=75.0),
    "beam":    dict(name="光束炮", kind="beam", slot="left", cost=18, mass=8, dps0=17, dps1=90, ramp=2.2, impact=50, reach=42.0, heat=14.0),
    "disc":    dict(name="回旋飞盘", kind="disc", slot="left", cost=17, mass=5, dmg=77, impact=60, speed=58.0, n=2, cd=0.9, life=2.6, back=1.15, heat=6.0),
    # 背部
    "pod":     dict(name="八联导弹巢", kind="missile", slot="back", cost=18, mass=5, dmg=23.5, impact=24, n=8, gap=0.075, cd=7.5, speed0=24.0, speed=66.0, turn=4.3, splash=3.6, heat=14),
    "rail":    dict(name="磁轨炮", kind="rail", slot="back", cost=16, mass=14, dmg=415, impact=260, charge=1.05, lock=0.16, cd=6.0, heat=34, knock=15),
    "barrier": dict(name="力场发生器", kind="barrier", slot="back", cost=16, mass=8, pool=187, dur=4.0, cd=17.0, heat=10),
    "drones":  dict(name="无人机巢", kind="drones", slot="back", cost=17, mass=7, n=2, dmg=5.5, impact=5, hp=70, dur=9.0, cd=14.0, cycle=0.36, speed=150.0, spread=0.016, life=0.45, heat=10),
    "mine":    dict(name="布雷器", kind="mine", slot="back", cost=15, mass=8, n=3, dmg=221, impact=130, splash=6.4, trig=4.6, arm=0.7, life=20.0, cd=6.5, max=6, heat=6),
    "cloak":   dict(name="隐身装置", kind="cloak", slot="back", cost=16, mass=5, dur=7.5, cd=12.0, ambush=1.7, window=1.7, leak=110, heat=4),
    "leap":    dict(name="火箭跃击", kind="leap", slot="back", cost=17, mass=9, dmg=600, impact=230, splash=9.0, air=1.0, near=7.0, far=36.0, cd=7.0, heat=12, knock=22),
    "emp":     dict(name="脉冲器", kind="emp", slot="back", cost=16, mass=7, dmg=20, impact=110, r=17.0, clear=24.0, drain=42, warm=22, strip=260, jam=1.7, cd=11.0, heat=8),
}
for _w in WEAPONS.values():
    assert _w["slot"] in SLOTS

ARENA = dict(radius=46.0, ring_t0=42.0, ring_t1=84.0, ring_r1=11.0, ring_dps=80.0, limit=110.0, gravity=24.0)
RULES = dict(dash_cost=26, dash_time=0.24, dash_cd=0.42, jump_cost=10, hover_cost=24, stagger=1.45, stagger_mul=1.35, immune=5.0, overheat=2.2,
             part_leak=0.30, broken_mul=0.70, legs_broken=0.52, head_turn=0.72, head_spread=2.6, od_deal=0.013, od_take=0.029, od_time=7.0, od_mul=1.15, od_rate=1.30,
             guard_cool=0.65, barrier_cool=0.45, rage_t=45.0, rage=0.015, rage_max=0.6,
             rounds=3, swap=2)

OPTIONS = dict(legs=list(LEGS), core=list(CORES), **{s: [k for k, w in WEAPONS.items() if w["slot"] == s] for s in ("right", "left", "back")})


def table(slot):
    return LEGS if slot == "legs" else CORES if slot == "core" else WEAPONS


def cost(b):
    return sum(table(s)[b[s]]["cost"] for s in SLOTS)


def mass(b):
    return sum(table(s)[b[s]]["mass"] for s in SLOTS)


def check(b):
    """配装合法返回 None，不合法返回原因。"""
    if not isinstance(b, dict): return "配装要是一个对象"
    for s in SLOTS:
        if b.get(s) not in OPTIONS[s]: return f"{s} 要从 {OPTIONS[s]} 里选，收到 {b.get(s)!r}"
    if cost(b) > BUDGET: return f"总点数 {cost(b)} 超过 {BUDGET}"
    load = mass(b) - LEGS[b["legs"]]["mass"]
    if load > LEGS[b["legs"]]["load"]: return f"载重 {load} 超过 {b['legs']} 的上限 {LEGS[b['legs']]['load']}"
    return None


def all_builds():
    import itertools
    out = []
    for v in itertools.product(*(OPTIONS[s] for s in SLOTS)):
        b = dict(zip(SLOTS, v))
        if check(b) is None: out.append(b)
    return out


def key(b):
    return "-".join(b[s] for s in SLOTS)


def unkey(k):
    return dict(zip(SLOTS, k.split("-")))
