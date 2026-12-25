"""引擎测试：python3 -m pytest -q tests，或者直接 python3 tests/test_engine_v2.py"""
import json, os, random, sys
R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); sys.path[:0] = [R, os.path.join(R, "tools")]
from mecha2.parts import *
from mecha2.sim import Match, make_covers, DT
from mecha2.match import play_processes, clean
from demo_match_v2 import Pilot
A = all_builds(); BAD = f'"{sys.executable}" "{R}/tests/bad_bots/bad.py" '; SPAR = f"{R}/public_v2/sparring_bot/sparring_bot.py"
idle = lambda v: {}


def drive(b, s): p = Pilot(b, s); p.start({}); return p.act
def run(a, b, s=1, seed=0, rec=False): return Match([a, b], [drive(a, s), drive(b, s + 1)], record=rec, seed=seed).run()


def test_builds():
    assert 5000 < len(A) and all(cost(b) <= BUDGET for b in A)
    for s in SLOTS:                                                    # 每件零件都能装上
        assert {b[s] for b in A} == set(OPTIONS[s])
    assert check({}) and check(None) and check(dict(A[0], legs="x")) and check(unkey("raptor-bulwark-ram-gatling-rail"))


def test_deterministic():
    r = random.Random(1)
    for i in range(6):
        a, b = r.choice(A), r.choice(A)
        x, y = run(a, b, i, i, True), run(a, b, i, i, True)
        assert json.dumps(x.replay(["a", "b"])) == json.dumps(y.replay(["a", "b"]))
        z = run(a, b, i, i, False)                                     # 存不存回放不影响结果
        assert (z.end_t, z.winner, z.m[0].hp) == (x.end_t, x.winner, x.m[0].hp)


def test_covers_symmetric():
    for s in range(200):
        c = make_covers(s); assert len(c) == 10
        for i in range(0, 10, 2): assert c[i]["x"] == -c[i + 1]["x"] and c[i]["z"] == -c[i + 1]["z"]
        for a in c:
            assert (a["x"] ** 2 + a["z"] ** 2) ** .5 < 46 - a["r"]
            assert all(a is b or ((a["x"] - b["x"]) ** 2 + (a["z"] - b["z"]) ** 2) ** .5 > a["r"] + b["r"] + 1.5 for b in c), s


def test_invariants():
    r = random.Random(5)
    for i in range(12):
        a, b = r.choice(A), r.choice(A); m = Match([a, b], [drive(a, i), drive(b, i + 9)], record=False, seed=i)
        while m.end is None:
            m.step()
            for q in m.m:
                assert q.x == q.x and (q.x ** 2 + q.z ** 2) ** .5 < 46.01 and -1e-9 <= q.y < 60
                assert 0 <= q.en <= q.C["energy"] + 1e-6 and q.heat >= 0 and all(v >= 0 or q.dead for v in q.hp.values()) and 0 <= q.od <= 100
        assert m.t <= ARENA["limit"] + DT * 2


def test_idle_and_ring():
    m = Match([A[0], A[0]], [idle, idle], record=False).run()          # 都不动：被电网一起烧死
    assert m.end == "double" and m.winner is None


def test_all_parts_hurt():
    """每件攻击武器都真能打出伤害"""
    seen = set(); r = random.Random(3)
    for i in range(110):
        m = run(r.choice(A), r.choice(A), i, i, True); seen |= {e["w"] for e in m.events if e["k"] == "hit"}
    b = next(x for x in A if x["right"] == "shield"); bash = lambda v: {"right": True, "move": [1, 0], "dash": [1, 0], "aim": "core"}          # 盾击要举着盾冲刺撞上
    seen |= {e["w"] for q in (0, 3) for e in Match([b, A[0]], [bash, idle], record=True, seed=q).run().events if e["k"] == "hit"}
    assert seen >= {"blade", "ram", "lance", "shield", "rifle", "gatling", "shotgun", "hook", "pod", "rail", "drones", "flail", "saw", "claw", "flame", "mortar", "beam", "disc", "mine", "leap", "emp"}, seen


def test_new_events():
    """第二版的新机制都真的会发生：起身、爆燃、瞬移、隐身、现身、抓、扔、碾掩体、架炮"""
    seen = set(); r = random.Random(8)
    for i in range(110):
        m = run(r.choice(A), r.choice(A), i, i, True); seen |= {e["k"] for e in m.events}
    assert seen >= {"revive", "blast", "blink", "cloak", "uncloak", "grab", "throw", "siege", "crush", "ignite", "shell", "mine_boom", "crash", "emp", "disc", "bite"}, seen


def test_clean():
    c = clean({"move": [1, "x"], "dash": [float("nan"), 0], "aim": "nose", "lead": 99, "left": 1, "od": "yes", "zzz": 3})
    assert c == {"lead": 1.0, "left": True}


def test_bad_bots():
    for mode, field in (("crash", "crashed"), ("garbage", "malformed"), ("silent", "timeout"), ("slow", None), ("build", None), ("swap", None)):
        r = play_processes([BAD + mode, SPAR], 4, ["bad", "ok"]); s = r["status"]
        assert r["winner"] == 1 and s[1]["timeout"] + s[1]["malformed"] + s[1]["crashed"] == 0, (mode, s)
        if field: assert s[0][field] > 0, (mode, s)
        if mode in ("build", "swap", "silent"): assert r["notes"][0], mode
        print("  ", mode, s[0], r["notes"][0][:1])


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("通过", k)
