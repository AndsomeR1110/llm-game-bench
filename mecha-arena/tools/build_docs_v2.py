"""把第二版 parts.py 里的数值填进题面。模板是 tools/题面模板_第二版.md，结果写到 docs/题面_第二版.md。改数值以后跑一次。"""
import os, sys
R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, R)
from mecha2.parts import *
from mecha2.match import TIME_MS, BANK_MS, BUILD_S
f = lambda x: f"{x:g}"


def table(head, rows): return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])
def dash(v): return " / ".join(f(x) for x in v)


T = ["### 腿\n", table(["名称", "代号", "点数", "自重", "载重", "跑速", "加速", "冲刺", "跳", "腿血", "附加核心血", "韧性倍数"],
     [[L["name"], f"`{k}`", L["cost"], L["mass"], L["load"], f(L["speed"]), f(L["accel"]), f(L["dash"]), f(L["jump"]) if L["jump"] else "不能跳", L["hp"], L["armor"], f(L["poise"])] for k, L in LEGS.items()]),
     "\n四足蓄力时不减速。\n\n### 机体\n", table(["名称", "代号", "点数", "重量", "核心血", "头血", "手臂血", "转身（弧度每秒）", "能量", "回能", "热量上限", "散热", "韧性"],
     [[c["name"], f"`{k}`", c["cost"], c["mass"], c["hp"], c["head"], c["arm"], f(c["turn"]), c["energy"], c["regen"], c["heatcap"], c["cool"], c["poise"]] for k, c in CORES.items()]),
     "\n背部血量是手臂的八成。\n\n### 右臂\n"]
W = WEAPONS
T.append(table(["名称", "代号", "点数", "重量", "伤害", "冲击", "前摇（秒）", "收招", "冷却", "距离（米）", "突进速度", "热量"],
     [[w["name"], f"`{k}`", w["cost"], w["mass"], dash(w["dmg"]), dash(w["impact"]), dash(w["windup"]), f(w["recover"]), f(w["cd"]), f(w["reach"]), f(w["lunge"]), w["heat"]] for k, w in W.items() if w["kind"] == "melee"]))
z = W["saw"]
T.append(f"\n**{z['name']}** `saw`：{z['cost']} 点，重 {z['mass']}。每秒 {f(z['dps'])} 伤害、{f(z['impact'])} 冲击，够得到 {f(z['reach'])} 米，咬住时每秒 {f(z['heat'])} 热量，空转减半。")
s = W["shield"]
T.append(f"\n**{s['name']}** `shield`：{s['cost']} 点，重 {s['mass']}。盾量 {s['pool']}，不挨打 {f(s['delay'])} 秒后每秒回 {f(s['regen'])}（举着只有三成五），破盾后 {f(s['down'])} 秒恢复一半。举盾跑速 {s['slow']:.0%}。冲撞伤害 {s['bash']}、冲击 {s['bash_impact']}，间隔 {f(s['bash_cd'])} 秒。弹开近战时给对手 {s['parry']} 冲击。\n\n### 左臂\n")
T.append(table(["名称", "代号", "点数", "重量", "单发伤害", "单发冲击", "弹速", "节奏", "每次热量", "射程（米）"],
     [[w["name"], f"`{k}`", w["cost"], w["mass"], f(w["dmg"]) + (f" × {w['pellets']} 颗" if w["pellets"] > 1 else ""), w["impact"], f(w["speed"]), (f"每 {f(w['cycle'])} 秒 {w['burst']} 发" if w["burst"] > 1 else f"每 {f(w['cycle'])} 秒 1 发") + (f"，先转 {f(w['spin'])} 秒" if w["spin"] else ""), f(w["heat"]), f(round(w["speed"] * w["life"]))] for k, w in W.items() if w["kind"] == "gun"]))
fl, mo, be, di = W["flame"], W["mortar"], W["beam"], W["disc"]
T.append("\n" + table(["名称", "代号", "点数", "重量", "伤害", "冲击", "射程（米）", "冷却（秒）", "热量"], [
    [fl["name"], "`flame`", fl["cost"], fl["mass"], f"每秒 {f(fl['dps'])}，越远越弱，点着后每秒 {f(fl['burn'])}", f"每秒 {f(fl['impact'])}", f(fl["reach"]), "按住就喷", f"每秒 {f(fl['heat'])}"],
    [mo["name"], "`mortar`", mo["cost"], mo["mass"], f"{f(mo['dmg'])}，爆炸半径 {f(mo['splash'])} 米", f(mo["impact"]), "全场", f(mo["cd"]), f(mo["heat"])],
    [be["name"], "`beam`", be["cost"], be["mass"], f"每秒 {f(be['dps0'])} 升到 {f(be['dps1'])}", f"每秒 {f(be['impact'])}", f(be["reach"]), "按住就照", f"每秒 {f(be['heat'])}"],
    [di["name"], "`disc`", di["cost"], di["mass"], f"{f(di['dmg'])}，去和回各一次", f(di["impact"]), f(round(di["speed"] * di["back"])), f(di["cd"]), f(di["heat"])]]))
h = W["hook"]
T.append(f"\n**{h['name']}** `hook`：{h['cost']} 点，重 {h['mass']}。伤害 {h['dmg']}，钩中再电 {h['shock']}（1 秒内），冲击 {h['impact']}，弹速 {f(h['speed'])}，射程 {h['speed']*h['life']:.0f} 米，拉拽 {f(h['hold'])} 秒，冷却 {f(h['cd'])} 秒，热量 {h['heat']}。\n\n### 背部\n")
p, q, b, d = W["pod"], W["rail"], W["barrier"], W["drones"]
T.append(table(["名称", "代号", "点数", "重量", "效果", "冷却（秒）", "热量"], [
    [p["name"], "`pod`", p["cost"], p["mass"], f"{p['n']} 枚追踪导弹，每枚 {p['dmg']} 伤害、{p['impact']} 冲击，爆炸半径 {f(p['splash'])} 米", f(p["cd"]), p["heat"]],
    [q["name"], "`rail`", q["cost"], q["mass"], f"蓄力 {f(q['charge'])} 秒，{q['dmg']} 伤害、{q['impact']} 冲击", f(q["cd"]), q["heat"]],
    [b["name"], "`barrier`", b["cost"], b["mass"], f"护罩吸收 {b['pool']} 伤害，最多 {f(b['dur'])} 秒", f(b["cd"]), b["heat"]],
    [d["name"], "`drones`", d["cost"], d["mass"], f"{d['n']} 架，每架每 {f(d['cycle'])} 秒一发，每发 {f(d['dmg'])} 伤害，飞 {f(d['dur'])} 秒，每架 {d['hp']} 血", f(d["cd"]), d["heat"]]]))
mi, cl, le, em = W["mine"], W["cloak"], W["leap"], W["emp"]
T.append("\n" + table(["名称", "代号", "点数", "重量", "效果", "冷却（秒）", "热量"], [
    [mi["name"], "`mine`", mi["cost"], mi["mass"], f"{mi['n']} 颗地雷，每颗 {f(mi['dmg'])} 伤害、{f(mi['impact'])} 冲击，炸 {f(mi['splash'])} 米", f(mi["cd"]), mi["heat"]],
    [cl["name"], "`cloak`", cl["cost"], cl["mass"], f"隐身 {f(cl['dur'])} 秒，现身后 {f(cl['window'])} 秒内伤害 {f(cl['ambush'])} 倍", f"{f(cl['cd'])}（隐身结束后算起）", cl["heat"]],
    [le["name"], "`leap`", le["cost"], le["mass"], f"砸落 {f(le['dmg'])} 伤害、{f(le['impact'])} 冲击，半径 {f(le['splash'])} 米", f(le["cd"]), le["heat"]],
    [em["name"], "`emp`", em["cost"], em["mass"], f"{f(em['dmg'])} 伤害、{f(em['impact'])} 冲击，半径 {f(em['r'])} 米，附带干扰", f(em["cd"]), em["heat"]]]))
pc = lambda x: f"{x:.0%}"
hv, tk, bk, fu, tw, fa, cw = LEGS["hover"], LEGS["tank"], LEGS["blink"], CORES["furnace"], CORES["twin"], W["flail"], W["claw"]
notes = f"""新的腿和机体：

- **悬浮底盘**：一直离地 {f(hv['float'])} 米，不会踩雷，按住 `hover` 升到 {f(hv['rise'])} 米可以越过矮掩体。刹车和转向慢。
- **履带底盘**：站住 {f(tk['siege'])} 秒就架好，左臂射速变成 {f(tk['siege_rate'])} 倍，受到的伤害变成 {pc(tk['siege_guard'])}；一动就收起来。快速开过去能碾碎矮掩体。
- **闪跃足**：`dash` 变成瞬移 {f(bk['blink'])} 米，能穿过掩体和对手，也能挣脱钩锁，冷却 {f(bk['blink_cd'])} 秒。
- **熔炉机体**：热量越高伤害越高，满热时加 {pc(fu['hot'])}。到上限不停火，而是炸出一圈热浪：对手掉最多 {f(fu['blast'])}，自己掉 {f(fu['burn_self'])}。
- **双心机体**：核心第一次被打空时，带着 {pc(tw['revive'])} 的核心血重新站起来，顺便震开周围的人。每局一次。"""
A = ARENA; r = RULES
txt = open(os.path.join(R, "tools", "题面模板_第二版.md"), encoding="utf-8").read().format(
    nparts=len(LEGS) + len(CORES) + len(W), legnotes=notes, around=pc(fa["around"]), latch=f(z["latch"]), grip=pc(z["grip"]), tear2=f(z["tear"]), grind=f(z["grind"]), grabt=f(cw["grab"]), flr=f(fl["reach"]), flt=f(fl["burn_t"]), bmr=f(be["reach"]), bmt=f(be["ramp"]), dn=di["n"], mn=mi["n"], marm=f(mi["arm"]), mmax=mi["max"], cd=f(cl["dur"]), cw=f(cl["window"]), ca=f(cl["ambush"]), cl=f(cl["leak"]), ln=f(le["near"]), lf=f(le["far"]), la=f(le["air"]), lr=f(le["splash"]), ec=f(em["clear"]), er=f(em["r"]), ed=f(em["drain"]), es=f(em["strip"]), ej=f(em["jam"]), blinkd=f(bk["blink"]),
    limit=f(A["limit"]), swap=r["swap"], radius=f(A["radius"]), ring_t0=f(A["ring_t0"]), ring_t1=f(A["ring_t1"]), ring_r1=f(A["ring_r1"]), ring_dps=f(A["ring_dps"]), gravity=f(A["gravity"]),
    budget=BUDGET, spare=f(SPARE_HP), nbuilds=len(all_builds()), tables="\n".join(T), leak=pc(r["part_leak"]), broken=pc(r["broken_mul"]), legs_broken=pc(r["legs_broken"]), head_turn=pc(r["head_turn"]), head_spread=f(r["head_spread"]),
    stagger=f(r["stagger"]), stagger_mul=f(r["stagger_mul"]), immune=f(r["immune"]), dash_cost=r["dash_cost"], jump_cost=r["jump_cost"], hover_cost=r["hover_cost"], overheat=f(r["overheat"]), od_deal=f(r["od_deal"]), od_take=f(r["od_take"]),
    od_time=f(r["od_time"]), od_mul=f(r["od_mul"]), od_rate=f(r["od_rate"]), rail_charge=f(q["charge"]), rail_lock=f(q["lock"]), bcool=pc(r["guard_cool"]), barc=pc(r["barrier_cool"]), melee=pc(s["melee"]), rage_t=f(r["rage_t"]), rage=f"{r['rage']:.1%}", rage_max=pc(r["rage_max"]), tear=f(h["tear"]), bul=pc(s["bullets"]), build_s=f(BUILD_S), time_ms=TIME_MS, bank_s=BANK_MS // 1000)
open(os.path.join(R, "docs", "题面_第二版.md"), "w", encoding="utf-8").write(txt); print(len(txt), "字")
