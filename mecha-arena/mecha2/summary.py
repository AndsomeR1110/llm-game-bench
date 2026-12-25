"""把回放变成文字战报，不用看画面也能知道是怎么输的：

  python3 -m mecha2.summary replays/seed1_r1.json.gz [更多回放……]      （加 --step 2 每 2 秒一行，默认 5 秒）

列出双方每件武器打出的伤害、被挡掉的伤害、命中率、过热和失衡次数，再按时间列出距离、血量和大事。"""
import argparse, collections, gzip, json, math
from .match import utf8
PN = dict(core="核心", head="头", right="右臂", left="左臂", legs="腿", back="背")
KN = dict(stagger="失衡", overheat="过热", overdrive="开过载", shield_break="塔盾被打崩", barrier="开力场", barrier_break="力场被打穿", rail="磁轨炮发射", salvo="导弹齐射", drones="放无人机", parry="举盾弹开近战", bash="举盾撞人", slam="撞墙", ko="被击毁")


def load(p):
    with gzip.open(p, "rt", encoding="utf-8") as f: return json.load(f)


def summary(d, step=5.0):
    N = [m["pilot"] for m in d["mechs"]]; r = d["result"]; out = [f"第 {d['meta'].get('round', 1)} 局：{'平局' if r['winner'] is None else N[r['winner']] + ' 胜'}，{r['t']:.1f} 秒，结束方式 {r['end']}"]
    dmg = [collections.Counter(), collections.Counter()]; cnt = [collections.Counter(), collections.Counter()]; cut = [0.0, 0.0]; log = []
    for e in d["events"]:
        k, m, t = e["k"], e.get("m"), e["t"]
        if k == "hit" and e["s"] in (0, 1): dmg[e["s"]][e["w"]] += e["d"]
        elif k == "absorb": cut[1 - m] += e["d"]
        elif k == "break": log.append((t, f"{N[m]} 的{PN[e['p']]}被打掉（{e['w']}）"))
        elif k == "clash": log.append((t, "拼刀"))
        elif k == "hooked": log.append((t, f"{N[m]} 被钩中" + ("" if e["ok"] else "，但被挡住")))
        elif k == "slash": cnt[m]["近战命中"] += 1; log.append((t, f"{N[m]} 近战命中（{e['w']}）"))
        if k == "swing": cnt[m]["近战出手"] += 1
        elif k in ("stagger", "overheat", "dash"): cnt[m][{"stagger": "失衡", "overheat": "过热", "dash": "冲刺"}[k]] += 1
        if k in KN and m in (0, 1): log.append((t, f"{N[m]} {KN[k]}"))
    shot = [collections.Counter(), collections.Counter()]; hit = [collections.Counter(), collections.Counter()]
    for s in d["shots"]:
        if "p0" in s: shot[s["o"]][s["w"]] += 1; hit[s["o"]][s["w"]] += s.get("e") == "mech"
    F = d["frames"]; dt = d["dt"]; od = d["order"]; ic = 10 + od.index("core")
    for i in (0, 1):
        b = d["mechs"][i]["build"]; T = sum(dmg[i].values())
        out.append(f"{N[i]}：{'-'.join(b[s] for s in ('legs', 'core', 'right', 'left', 'back'))}，核心 {F[min(len(F) - 1, int(r['t'] / dt) + 2)][i][ic]:.0f} / {d['mechs'][i]['hp0']['core']:.0f}")
        out.append(f"   打出伤害 {T:.0f}（" + "，".join(f"{w} {v:.0f}" + (f" 命中率 {hit[i][w] / shot[i][w]:.0%}" if shot[i][w] else "") for w, v in dmg[i].most_common()) + f"），另有 {cut[i]:.0f} 被盾或力场挡掉")
        out.append("   " + "，".join(f"{k} {v}" for k, v in cnt[i].items()))
    out.append("时间   距离  " + "  ".join(f"{n} 核心/能量/热量" for n in N)); log.sort(); j = 0; t = 0.0
    while t <= r["t"] + step:
        q = F[min(len(F) - 1, int(min(t, r["t"]) / dt))]; a, b = q[0], q[1]
        out.append(f"{min(t, r['t']):5.1f}  {math.hypot(a[0] - b[0], a[2] - b[2]):4.0f}  " + "  ".join(f"{x[ic]:5.0f}/{x[16]:3.0f}/{x[17]:3.0f}" for x in (a, b)))
        while j < len(log) and log[j][0] <= t + step: out.append(f"         {log[j][0]:5.1f} {log[j][1]}"); j += 1
        t += step
    return "\n".join(out)


def main(argv=None):
    utf8(); ap = argparse.ArgumentParser(description="回放的文字战报"); ap.add_argument("replay", nargs="+"); ap.add_argument("--step", type=float, default=5.0); a = ap.parse_args(argv)
    for p in a.replay: print(f"== {p}"); print(summary(load(p), a.step))


if __name__ == "__main__":
    main()
