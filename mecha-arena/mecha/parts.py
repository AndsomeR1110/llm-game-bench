"""零件表和场地数值。引擎只认这里的数，改平衡就改这里。

cost 配装点数，mass 吨位，load 腿能扛的上限（不含腿自己）。时间单位秒，距离米，角度弧度。
没花完的点数每点换 SPARE_HP 点核心血量。"""
BUDGET = 100
SPARE_HP = 25.0
SLOTS = ("legs", "core", "right", "left", "back")
PARTS = ("core", "head", "right", "left", "legs", "back")

LEGS = {
    "raptor": dict(name="反关节腿", cost=21, mass=9, hp=950, speed=17.0, accel=60.0, dash=50.0, jump=17.0, load=36, poise=1.0, lift=0.0, armor=0),
    "biped":  dict(name="重型双足", cost=20, mass=18, hp=1500, speed=12.0, accel=36.0, dash=38.0, jump=11.0, load=62, poise=1.1, lift=0.0, armor=600),
    "quad":   dict(name="四足底盘", cost=22, mass=22, hp=1900, speed=10.5, accel=44.0, dash=32.0, jump=8.0, load=76, poise=1.4, lift=-0.9, armor=940),
    "wheel":  dict(name="轮足", cost=20, mass=12, hp=1050, speed=22.0, accel=30.0, dash=44.0, jump=0.0, load=48, poise=0.95, lift=-0.4, armor=340),
}
CORES = {
    "swift":   dict(name="轻型机体", cost=18, mass=10, hp=2790, head=520, arm=720, turn=4.8, energy=140, regen=45, heatcap=100, cool=17, poise=420, radius=2.3),
    "ranger":  dict(name="中型机体", cost=21, mass=16, hp=2710, head=600, arm=850, turn=3.5, energy=112, regen=30, heatcap=120, cool=19, poise=560, radius=2.55),
    "bulwark": dict(name="重型机体", cost=25, mass=24, hp=3220, head=700, arm=1000, turn=2.4, energy=100, regen=25, heatcap=140, cool=20, poise=760, radius=2.9),
}
WEAPONS = {
    # 右臂
    "blade":   dict(name="热能长刀", kind="melee", slot="right", cost=22, mass=4, dmg=(98, 109, 191), impact=(64, 74, 160), windup=(0.26, 0.17, 0.30), active=0.13, recover=0.42, cd=1.1, lunge=62.0, reach=6.6, arc=1.15, hot=0.15, knock=(7, 7, 26), heat=5),
    "ram":     dict(name="液压冲击拳", kind="melee", slot="right", cost=22, mass=12, dmg=(456,), impact=(430,), windup=(0.52,), active=0.14, recover=0.85, cd=1.6, lunge=52.0, reach=6.4, arc=1.15, hot=0.35, knock=(42,), heat=16),
    "lance":   dict(name="突击长枪", kind="melee", slot="right", cost=22, mass=7, dmg=(246, 288), impact=(120, 190), windup=(0.40, 0.26), active=0.12, recover=0.55, cd=1.4, lunge=70.0, reach=9.6, arc=0.45, hot=0.30, knock=(8, 24), heat=8),
    "shield":  dict(name="塔盾", kind="shield", slot="right", cost=18, mass=11, pool=770, bullets=0.65, melee=1.3, regen=14.9, delay=2.5, down=6.0, arc=1.15, slow=0.80, bash=85, bash_impact=230, bash_cd=2.4, knock=26, parry=90),
    # 左臂
    "rifle":   dict(name="三连发机炮", kind="gun", slot="left", cost=18, mass=5, dmg=11.4, impact=7, speed=175.0, burst=3, gap=0.07, cycle=0.42, heat=3.0, spin=0.0, spread=0.010, life=1.1, pellets=1),
    "gatling": dict(name="六管转轮炮", kind="gun", slot="left", cost=18, mass=9, dmg=7.5, impact=6, speed=165.0, burst=1, gap=0.0, cycle=0.072, heat=1.7, spin=0.38, spread=0.020, life=1.1, pellets=1),
    "shotgun": dict(name="霰弹炮", kind="gun", slot="left", cost=17, mass=8, dmg=10.6, impact=15, speed=140.0, burst=1, gap=0.0, cycle=0.95, heat=12.0, spin=0.0, spread=0.085, life=0.30, pellets=9),
    "hook":    dict(name="钩锁", kind="hook", slot="left", cost=17, mass=6, dmg=100, impact=150, speed=105.0, life=0.40, cd=3.4, pull=34.0, hold=0.38, tear=1.1, shock=152, heat=6),
    # 背部
    "pod":     dict(name="八联导弹巢", kind="missile", slot="back", cost=18, mass=5, dmg=47, impact=24, n=8, gap=0.075, cd=7.5, speed0=24.0, speed=66.0, turn=4.3, splash=3.6, heat=14),
    "rail":    dict(name="磁轨炮", kind="rail", slot="back", cost=16, mass=14, dmg=465, impact=260, charge=1.05, lock=0.16, cd=6.0, heat=34, knock=15),
    "barrier": dict(name="力场发生器", kind="barrier", slot="back", cost=16, mass=8, pool=254, dur=4.0, cd=17.0, heat=10),
    "drones":  dict(name="无人机巢", kind="drones", slot="back", cost=17, mass=7, n=2, dmg=8.3, impact=5, hp=70, dur=9.0, cd=14.0, cycle=0.36, speed=150.0, spread=0.016, life=0.45, heat=10),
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
