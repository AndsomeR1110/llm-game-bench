"""HIDDEN. Evaluate knockout rules offline on traces from ko_trace.py."""
import json, sys, statistics
from collections import Counter

TR = [json.loads(l) for l in open(sys.argv[1])]


def ratio_rule(K, G):
    def f(t, c0, s0, c1, s1, live):
        if t < G:
            return None
        for p, (a, b) in enumerate([(s0, s1), (s1, s0)]):
            if a >= K * b:
                return p
    return f


def decay_rule(r0, G, drop, rmin):
    def f(t, c0, s0, c1, s1, live):
        if t < G:
            return None
        K = max(rmin, r0 - drop * (t - G))
        for p, (a, b) in enumerate([(s0, s1), (s1, s0)]):
            if a >= K * b:
                return p
    return f


def share_rule(s, G, base="live"):
    def f(t, c0, s0, c1, s1, live):
        if t < G:
            return None
        tot = live if base == "live" else (c0 + c1)
        for p, (a, b) in enumerate([(c0, c1), (c1, c0)]):
            if b < s * tot and a > b:
                return p
    return f


def evaluate(rule):
    rows = []
    for g in TR:
        tr = g["trace"]
        end_t, w, how = len(tr), g["winner"], g["end"]
        for i, (c0, t0, c1, t1, live) in enumerate(tr, 1):
            if c0 == 0 or c1 == 0:
                break
            k = rule(i, c0, c0 + t0, c1, c1 + t1, live)
            if k is not None:
                end_t, w, how = i, k, "ko"
                break
        c0, t0, c1, t1, live = tr[end_t - 1]
        sc = [c0 + t0, c1 + t1]
        cl = [c0, c1]
        loser = None if w is None else 1 - w
        peak = None
        if loser is not None:
            peak = max(x[2 * loser] + x[2 * loser + 1] for x in tr[:end_t])
        rows.append(dict(pair=g["a"] + ":" + g["b"], turns=end_t, same=(w == g["winner"]), how=how,
                         lshare=None if loser is None else cl[loser] / max(1, live),
                         lpeak=None if loser is None else sc[loser] / max(1, peak)))
    return rows


def summary(rows):
    ts = [r["turns"] for r in rows]
    cnt = Counter(ts)
    ls = [r["lshare"] for r in rows if r["lshare"] is not None]
    lp = [r["lpeak"] for r in rows if r["lpeak"] is not None]
    q = statistics.quantiles(ts, n=4)
    return dict(n=len(rows), agree=round(sum(r["same"] for r in rows) / len(rows), 4),
                med=statistics.median(ts), q1=q[0], q3=q[2],
                spike=round(cnt.most_common(1)[0][1] / len(ts), 3), spike_turn=cnt.most_common(1)[0][0],
                ko=round(sum(r["how"] == "ko" for r in rows) / len(rows), 3),
                loser_share_med=round(statistics.median(ls), 3),
                loser_vs_peak_med=round(statistics.median(lp), 3))


RULES = {"none": lambda *a: None, "ratio3_from40 (current)": ratio_rule(3, 40)}
for K in (4, 5, 6, 8):
    for G in (5, 10, 20):
        RULES[f"ratio{K}_from{G}"] = ratio_rule(K, G)
for r0, drop, rmin in ((8, 0.1, 2), (10, 0.1, 3), (6, 0.05, 2), (10, 0.15, 2)):
    RULES[f"decay{r0}-{drop}/turn-min{rmin}_from10"] = decay_rule(r0, 10, drop, rmin)
for s in (0.02, 0.03, 0.05, 0.08, 0.10):
    RULES[f"share_live{s}_from10"] = share_rule(s, 10)
    RULES[f"share_owned{s}_from10"] = share_rule(s, 10, "owned")

def _main():
    pick = sys.argv[2:] or list(RULES)
    for name in pick:
        rows = evaluate(RULES[name])
        s = summary(rows)
        bad = Counter(r["pair"] for r in rows if not r["same"])
        print(json.dumps(dict(rule=name, **s, mismatches=dict(bad)), ensure_ascii=False))


def cellratio_rule(K, G):
    def f(t, c0, s0, c1, s1, live):
        if t < G:
            return None
        for p, (a, b) in enumerate([(c0, c1), (c1, c0)]):
            if a >= K * b:
                return p
    return f


for K in (10, 15, 20, 30):
    for G in (1, 10):
        RULES[f"cells{K}x_from{G}"] = cellratio_rule(K, G)



def both_rule(Kc, Ks, G):
    def f(t, c0, s0, c1, s1, live):
        if t < G:
            return None
        for p, (a, b, x, y) in enumerate([(c0, c1, s0, s1), (c1, c0, s1, s0)]):
            if a >= Kc * b and x >= Ks * y:
                return p
    return f


for K in (10, 15, 20):
    RULES[f"ratio{K}_from10"] = ratio_rule(K, 10)
RULES["cells10x_and_score3x_from10"] = both_rule(10, 3, 10)
RULES["cells10x_and_score5x_from10"] = both_rule(10, 5, 10)


if __name__ == "__main__":
    _main()
