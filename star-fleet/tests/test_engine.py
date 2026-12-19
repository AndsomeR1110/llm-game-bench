"""Engine tests. Run from the star-fleet folder:  python3 -m pytest -q tests"""

import gzip
import hashlib
import json
import math
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from starfleet.config import mode_config  # noqa: E402
from starfleet.mapgen import generate_map, planet_stats  # noqa: E402
from starfleet.game import Game  # noqa: E402
from starfleet.fleetmath import lane_turns, fleet_speed  # noqa: E402
from starfleet.match import make_process_bots, play_game  # noqa: E402

BAD = os.path.join(ROOT, "tests", "bad_bots")
SAMPLE = os.path.join(ROOT, "public", "sample_bot", "sample_bot.py")
PY = sys.executable


def bot(path):
    return f"{PY} {path}"


def make_game(specs, lanes, **over):
    """specs: list of dicts with x, y, owner, ships, optional size, kind, prod, cap.
    lanes: list of (a, b); a lane's length is the distance between its planets.
    Every fleet flies 10 units per turn unless overridden."""
    over.setdefault("ko_ratio", None)
    over.setdefault("decay_rate", 0.0)    # over-cap decay off unless a test turns it on
    over.setdefault("fleet_vmax", 10.0)   # one speed for every fleet: 10 units per turn
    over.setdefault("fleet_vmin", 10.0)
    cfg = mode_config("duel", **over)
    nb = [[] for _ in specs]
    lane_list = []
    for a, b in lanes:
        nb[a].append(b)
        nb[b].append(a)
        lane_list.append([min(a, b), max(a, b), math.dist((specs[a]["x"], specs[a].get("y", 0)),
                                                          (specs[b]["x"], specs[b].get("y", 0)))])
    planets = []
    for i, s in enumerate(specs):
        size, kind = s.get("size", 2), s.get("kind", "normal")
        st = planet_stats(cfg, size, kind)
        planets.append({"id": i, "x": s["x"], "y": s.get("y", 0.0),
                        "size": size, "kind": kind, "radius": st["radius"], "prod": s.get("prod", st["prod"]),
                        "cap": s.get("cap", st["cap"]), "defense": st["defense"], "home_of": -1,
                        "neighbors": sorted(nb[i]), "owner": s["owner"], "ships": s["ships"]})
    return Game({"planets": planets, "lanes": sorted(lane_list), "homes": [0, 1]}, cfg)


FAR1 = {"x": 500, "y": 500, "owner": 1, "ships": 1, "cap": 1}   # keeps player 1 alive (no lanes)


def run_until(g, turn, orders_at=None):
    orders_at = orders_at or {}
    frames = []
    while g.turn < turn and not g.is_over():
        frames.append(g.step(orders_at.get(g.turn + 1, [[], []])))
    return frames


def adj(lanes, n):
    a = [set() for _ in range(n)]
    for x, y, _l in lanes:
        a[x].add(y)
        a[y].add(x)
    return a


# ------------------------------------------------------------------ map
def test_maps_are_rotationally_symmetric_and_deterministic():
    for mode in ("duel", "ffa"):
        cfg = mode_config(mode)
        S = cfg["symmetry"]
        for seed in range(1, 15):
            m1, m2 = generate_map(cfg, seed), generate_map(cfg, seed)
            assert m1 == m2
            pl = m1["planets"]
            per = len(pl) // S
            N = len(pl)
            assert N % S == 0 and cfg["planets"][0] <= N <= cfg["planets"][1]
            ang = 2 * math.pi / S
            for i, p in enumerate(pl):
                q = pl[(i + per) % N]
                for k in ("size", "kind", "prod", "cap", "defense", "radius"):
                    assert p[k] == q[k]
                if p["owner"] < 0:
                    assert p["ships"] == q["ships"]
                rx = p["x"] * math.cos(ang) - p["y"] * math.sin(ang)
                ry = p["x"] * math.sin(ang) + p["y"] * math.cos(ang)
                assert abs(rx - q["x"]) < 1e-3 and abs(ry - q["y"]) < 1e-3
                assert sorted((v + per) % N for v in p["neighbors"]) == q["neighbors"]
            assert [pl[h]["home_of"] for h in m1["homes"]] == list(range(S))


def test_lane_network_rules():
    from starfleet.mapgen import segments_cross, disjoint_paths, connected, point_seg_dist
    for mode in ("duel", "ffa"):
        cfg = mode_config(mode)
        for seed in range(1, 25):
            m = generate_map(cfg, seed)
            pl, lanes = m["planets"], m["lanes"]
            N = len(pl)
            a = adj(lanes, N)
            assert [sorted(x) for x in a] == [p["neighbors"] for p in pl]
            for i, p in enumerate(pl):
                lo = cfg["home_degree"] if i in m["homes"] else cfg["degree"][0]
                assert lo <= len(a[i]) <= cfg["degree"][1]
            assert connected(N, a)
            for h in m["homes"][1:]:
                assert disjoint_paths(N, a, m["homes"][0], h, 9) >= cfg["home_paths"]
            xy = [(p["x"], p["y"]) for p in pl]
            for i in range(len(lanes)):
                x, y, L = lanes[i]
                assert abs(math.dist(xy[x], xy[y]) - L) < 1e-3 and L <= cfg["lane_max"] + 1e-6
                for k in range(N):
                    if k not in (x, y):
                        assert point_seg_dist(xy[k], xy[x], xy[y]) >= pl[k]["radius"] + cfg["lane_clear"] - 1e-6
                for j in range(i + 1, len(lanes)):
                    u, v, _ = lanes[j]
                    assert not segments_cross(xy[x], xy[y], xy[u], xy[v])
            for i in range(N):
                for j in range(i + 1, N):
                    assert math.dist(xy[i], xy[j]) >= cfg["min_sep"] - 1e-3


def test_fortresses_lean_to_chokepoints():
    from starfleet.mapgen import betweenness
    hi = lo = 0.0
    for seed in range(1, 40):
        m = generate_map(mode_config("duel"), seed)
        pl = m["planets"]
        a = adj(m["lanes"], len(pl))
        L = {(x, y): l for x, y, l in m["lanes"]}
        cb = betweenness(len(pl), a, L)
        f = [cb[p["id"]] for p in pl if p["kind"] == "fortress"]
        o = [cb[p["id"]] for p in pl if p["kind"] != "fortress" and p["home_of"] < 0]
        if f and o:
            hi += sum(f) / len(f)
            lo += sum(o) / len(o)
    assert hi > 1.3 * lo


def test_different_seeds_give_different_maps():
    cfg = mode_config("duel")
    assert generate_map(cfg, 1) != generate_map(cfg, 2)


# ------------------------------------------------------------------ fleets
def test_fleet_speed_curve():
    cfg = mode_config("duel")
    assert fleet_speed(cfg["fleet_nref"], cfg) == cfg["fleet_vmax"]
    speeds = [fleet_speed(n, cfg) for n in range(cfg["min_fleet"], 2000, 7)]
    assert all(a >= b for a, b in zip(speeds, speeds[1:]))
    assert min(speeds) >= cfg["fleet_vmin"]
    v = cfg["fleet_vmax"]
    assert lane_turns(3 * v, 5, cfg) == 3 and lane_turns(3 * v + 0.01, 5, cfg) == 4 and lane_turns(1.0, 5, cfg) == 1


def test_launch_lands_on_the_announced_turn():
    cfg = mode_config("duel")
    gm = generate_map(cfg, 5)
    g = Game(gm, cfg)
    src = g.homes[0]
    dst = g.static[src]["neighbors"][0]
    L = [l for a, b, l in gm["lanes"] if {a, b} == {src, dst}][0]
    obs = g.observation(0)
    fr = g.step([[[src, dst, 20]], []])
    fid, owner, n, s, d, arrive = fr["launched"][0]
    assert arrive == lane_turns(L, 20, cfg) and (owner, n, s, d) == (0, 20, src, dst)
    assert obs["turn"] == 1
    while g.turn < arrive - 1:
        g.step([[], []])
        f = [f for f in g.observation(1)["fleets"] if f["id"] == fid][0]
        assert f["arrive_turn"] == arrive and abs(f["frac"] - g.turn / arrive) < 1e-6
    fr = g.step([[], []])
    assert fid not in g.fleets
    assert any(l[0] == dst for l in fr["landings"])


def test_orders_only_along_lanes():
    # 0 -- 1 -- 2: player 0 on 0 cannot jump to 2, must hop through 1
    g = make_game([{"x": 0, "owner": 0, "ships": 50, "cap": 1000}, {"x": 10, "owner": -1, "ships": 0},
                   {"x": 20, "owner": -1, "ships": 0}, FAR1], [(0, 1), (1, 2)])
    fr = g.step([[[0, 2, 20]], []])
    assert fr["invalid_orders"][0] == 1 and not fr["launched"]
    fr = g.step([[[0, 1, 20]], []])
    assert g.owner[1] == 0
    fr = g.step([[[1, 2, 10]], []])
    assert g.owner[2] == 0


# ------------------------------------------------------------------ landings
def test_attacker_takes_neutral_with_the_difference():
    g = make_game([{"x": 10, "owner": 0, "ships": 50}, {"x": 20, "owner": -1, "ships": 12}, FAR1], [(0, 1)])
    g.step([[[0, 1, 20]], []])
    run_until(g, 10)
    assert g.owner[1] == 0 and g.ships[1] >= 8   # 20 - 12 = 8, then production


def test_landing_exact_numbers_and_tie():
    for attack, owner_after, ships_after in ((20, 0, 8), (12, -1, 0), (11, -1, 1)):
        g = make_game([{"x": 10, "owner": 0, "ships": 50}, {"x": 15, "owner": -1, "ships": 12, "prod": 0}, FAR1],
                      [(0, 1)])
        g.step([[[0, 1, attack]], []])   # 5 units: one turn at any speed
        assert (g.owner[1], g.ships[1]) == (owner_after, ships_after), attack


def test_fortress_defenders_count_one_and_a_half():
    # 10 fortress defenders count as 15: 15 attackers tie (owner keeps it with 0),
    # 16 attackers take it with 1 left, 14 attackers leave floor((15 - 14) / 1.5) = 0
    for attack, owner_after, ships_after in ((15, 1, 0), (16, 0, 1), (14, 1, 0)):
        g = make_game([{"x": 10, "owner": 0, "ships": 50},
                       {"x": 15, "owner": 1, "ships": 10, "kind": "fortress", "prod": 0}], [(0, 1)])
        g.step([[[0, 1, attack]], []])
        assert (g.owner[1], g.ships[1]) == (owner_after, ships_after), attack


def test_three_sides_biggest_minus_second():
    # neutral 10, player 0 lands 30, player 1 lands 25 on the same turn: 0 keeps 30 - 25 = 5
    g = make_game([{"x": 10, "owner": 0, "ships": 50}, {"x": 20, "owner": 1, "ships": 50},
                   {"x": 15, "owner": -1, "ships": 10, "cap": 1000}], [(0, 2), (1, 2)])
    fr = g.step([[[0, 2, 30]], [[1, 2, 25]]])
    assert fr["battles"] == []                      # different lanes: no lane battle
    land = [l for l in fr["landings"] if l[0] == 2][0]
    assert land[1:4] == [[0, 30], [1, 25], [-1, 10]] and land[-2:] == [0, 5]
    assert g.owner[2] == 0 and g.ships[2] == 5 + 2  # + production of a medium planet


def test_reinforcements_add_up():
    g = make_game([{"x": 10, "owner": 0, "ships": 50}, {"x": 15, "owner": 0, "ships": 3, "cap": 1000}, FAR1],
                  [(0, 1)])
    g.step([[[0, 1, 20]], []])
    assert g.ships[1] == 3 + 20 + 2


# ------------------------------------------------------------------ lane battles
def test_head_on_fleets_fight_on_the_lane():
    # planets at x = -40 and x = +40 joined by one lane: the fleets meet in the middle
    g = make_game([{"x": -40, "owner": 0, "ships": 100}, {"x": 40, "owner": 1, "ships": 100}], [(0, 1)])
    g.step([[[0, 1, 30]], [[1, 0, 20]]])
    frames = run_until(g, 30)
    battles = [b for f in frames for b in f["battles"]]
    assert len(battles) == 1
    x, y, a, b, na, nb, s, lo, hi, at = battles[0]
    assert abs(x) < 1e-6 and (na, nb) == (30, 20) and (lo, hi) == (0, 1) and abs(at - 0.5) < 1e-6
    assert g.owner[1] == 1                          # 10 survivors of 30 cannot take 100+


def test_meeting_point_with_different_speeds_and_start_times():
    # lane 80 long; A (10/turn) leaves at time 0, B (10/turn) leaves at time 4: A is at 40, B at 80;
    # they close 20 per turn and meet at 60 after 2 more turns
    g = make_game([{"x": 0, "owner": 0, "ships": 100}, {"x": 80, "owner": 1, "ships": 100}], [(0, 1)])
    g.step([[[0, 1, 10]], []])
    run_until(g, 4)
    frames = [g.step([[], [[1, 0, 25]]])] + run_until(g, 12)
    battles = [(f["turn"], b) for f in frames for b in f["battles"]]
    assert len(battles) == 1
    turn, b = battles[0]
    assert turn == 6 and abs(b[0] - 60) < 1e-6 and b[4:6] == [10, 25]
    assert g.owner[0] == 0 and g.ships[0] == 90 - 15   # 15 survivors land on 90 (above cap: no production)


def test_same_direction_and_other_lanes_do_not_fight():
    # 0 -> 1 and 2 -> 1 on different lanes, and 0 -> 1 by both players on the same lane: no lane battle
    g = make_game([{"x": 0, "owner": 0, "ships": 100}, {"x": 40, "owner": -1, "ships": 0, "cap": 1000},
                   {"x": 40, "y": 40, "owner": 1, "ships": 100}], [(0, 1), (1, 2)])
    frames = [g.step([[[0, 1, 20]], [[2, 1, 15]]])] + run_until(g, 10)
    assert all(not f["battles"] for f in frames)
    assert g.owner[1] == 0


# ------------------------------------------------------------------ production, orders
def test_production_cap_and_fractions():
    g = make_game([{"x": 10, "owner": 0, "ships": 0, "prod": 1.5, "cap": 10},
                   {"x": 20, "owner": 1, "ships": 0}], [(0, 1)])
    seen = []
    for _ in range(9):
        g.step([[], []])
        seen.append(g.ships[0])
    assert seen[:4] == [1, 3, 4, 6] and seen[-1] == 10


def test_invalid_orders_and_clamping():
    g = make_game([{"x": 10, "owner": 0, "ships": 30, "cap": 1000}, {"x": 20, "owner": 1, "ships": 50}],
                  [(0, 1)], max_orders=8, min_fleet=5)
    bad = [[0, 0, 10], [0, 7, 10], [1, 0, 10], [0, 1, 4], [0, 1, 7.5], [0, 1, True], [0, 1], "x",
           [0, 1, 10 ** 9]]
    fr = g.step([bad, []])
    # 8 orders read (the 9th is beyond max_orders), all invalid
    assert fr["invalid_orders"][0] == 9 and not fr["launched"]
    fr = g.step([[[0, 1, 10 ** 9]], []])
    assert fr["launched"][0][2] == 32            # clamped to the garrison (30 + 2 produced)
    assert g.ships[0] == 2


def test_order_limit():
    g = make_game([{"x": 10, "owner": 0, "ships": 100, "cap": 1000}, {"x": 20, "owner": 1, "ships": 50}],
                  [(0, 1)], max_orders=3)
    fr = g.step([[[0, 1, 5]] * 5, []])
    assert len(fr["launched"]) == 3 and fr["invalid_orders"][0] == 2


# ------------------------------------------------------------------ end of game
def test_elimination():
    g = make_game([{"x": 10, "owner": 0, "ships": 100, "cap": 1000}, {"x": 15, "owner": 1, "ships": 5}], [(0, 1)])
    g.step([[[0, 1, 60]], []])  # 5 units: lands this turn
    assert g.is_over() and g.result()["winner"] == 0 and g.result()["end"] == "elimination"


def test_knockout():
    g = make_game([{"x": 10, "owner": 0, "ships": 900, "cap": 1000, "prod": 0},
                   {"x": 15, "owner": 1, "ships": 5, "cap": 5, "prod": 0}], [(0, 1)], ko_ratio=20.0, ko_from_turn=2)
    g.step([[], []])
    assert not g.is_over()                         # turn 1 < ko_from_turn
    g.step([[], []])
    # scores 900 + 0 vs 5: 180x
    assert g.is_over() and g.result()["end"] == "knockout" and g.result()["winner"] == 0


def test_turn_limit_scores_production():
    g = make_game([{"x": 10, "owner": 0, "ships": 60, "cap": 60, "prod": 1},
                   {"x": 20, "owner": 1, "ships": 10, "cap": 10, "prod": 3}], [(0, 1)], max_turns=3, prod_score=20)
    run_until(g, 3)
    r = g.result()
    assert r["end"] == "turn_limit" and r["scores"] == [80, 70] and r["winner"] == 0


# ------------------------------------------------------------------ protocol
def _play(cmds, seed=1, mode="duel", **over):
    if mode == "duel":
        over.setdefault("ko_ratio", None)
    cfg = mode_config(mode, **over)
    return play_game(cfg, seed, make_process_bots(cfg, cmds, [f"p{k}" for k in range(len(cmds))]))


def test_timeouts_count_as_no_move_and_late_answers_are_dropped():
    res = _play([bot(os.path.join(BAD, "slow_bot.py")), bot(SAMPLE)], max_turns=12, time_bank_ms=0)
    sc = res["status_counts"][0]
    assert sc["timeout"] == 3 and sc["ok"] == 9 and sc["malformed"] == 0


def test_time_bank_absorbs_slow_turns():
    res = _play([bot(os.path.join(BAD, "slow_bot.py")), bot(SAMPLE)], max_turns=12)
    assert res["status_counts"][0]["timeout"] == 0 and res["status_counts"][0]["ok"] == 12


def test_hostile_json_cannot_crash_the_engine():
    res = _play([bot(os.path.join(BAD, "bomb_bot.py")), bot(SAMPLE)], max_turns=20)
    sc = res["status_counts"][0]
    assert sc["crashed"] == 0 and sc["ok"] + sc["malformed"] == 20 and sc["malformed"] > 0


def test_malformed_output_is_survivable():
    res = _play([bot(os.path.join(BAD, "garbage_bot.py")), bot(SAMPLE)], max_turns=24)
    sc = res["status_counts"][0]
    assert sc["malformed"] == 20 and sc["ok"] == 4 and sc["crashed"] == 0


def test_crash_then_no_moves():
    res = _play([bot(os.path.join(BAD, "crash_bot.py")), bot(SAMPLE)], max_turns=20)
    sc = res["status_counts"][0]
    assert sc["crashed"] > 0 and sc["ok"] + sc["crashed"] == 20


def test_silent_bot_and_flood_bot():
    res = _play([bot(os.path.join(BAD, "silent_bot.py")), bot(os.path.join(BAD, "flood_bot.py"))],
                max_turns=5, init_time_limit_ms=500)
    assert res["start_status"][0] == "timeout"
    assert res["status_counts"][0]["timeout"] == 5
    assert res["status_counts"][1]["ok"] == 5


def test_engine_is_fair_with_a_mirrored_strategy():
    for seed in (1, 2, 3):
        res = _play([bot(os.path.join(BAD, "mirror_bot.py"))] * 2, seed=seed, time_limit_ms=1000)
        assert res["scores"][0] == res["scores"][1] and res["draw"], res


def test_replays_are_deterministic(tmp_path):
    digests = []
    for k in range(2):
        cfg = mode_config("duel", time_limit_ms=1000)
        path = str(tmp_path / f"r{k}.jsonl.gz")
        play_game(cfg, 9, make_process_bots(cfg, [bot(SAMPLE), bot(os.path.join(BAD, "mirror_bot.py"))],
                                            ["a", "b"]), ["a", "b"], path)
        with gzip.open(path, "rt") as f:
            lines = [json.loads(x) for x in f]
        for x in lines:
            x.pop("ms", None)
            x.pop("bank_ms", None)
            x.pop("wall_seconds", None)
        digests.append(hashlib.sha256(json.dumps(lines).encode()).hexdigest())
        assert lines[0]["type"] == "header" and lines[-1]["type"] == "result"
    assert digests[0] == digests[1]


def test_replay_rebuilds_the_game(tmp_path):
    """A viewer that applies `changes` turn by turn ends with the engine's final state."""
    cfg = mode_config("duel", time_limit_ms=1000, max_turns=80)
    path = str(tmp_path / "r.jsonl")
    play_game(cfg, 4, make_process_bots(cfg, [bot(os.path.join(BAD, "mirror_bot.py")), bot(SAMPLE)], ["a", "b"]),
              ["a", "b"], path)
    with open(path) as f:
        lines = [json.loads(x) for x in f]
    owner = {i: o for i, o, s in lines[0]["initial"]}
    ships = {i: s for i, o, s in lines[0]["initial"]}
    for fr in lines[1:-1]:
        for i, o, s in fr["changes"]:
            owner[i], ships[i] = o, s
    last = lines[-2]
    st = [[0, 0, 0.0], [0, 0, 0.0]]
    for i in owner:
        if owner[i] >= 0:
            st[owner[i]][0] += 1
            st[owner[i]][2] += lines[0]["planets"][i]["prod"]
    assert [[a, c] for a, _b, c in st] == [[a, c] for a, _b, c in last["stats"]]


def test_ffa_runs():
    res = _play([bot(SAMPLE)] * 4, seed=2, mode="ffa", max_turns=30)
    assert res["turns"] == 30 and sorted(res["ranks"])[0] == 1


# ------------------------------------------------------------------ over-cap decay
def test_over_cap_decay_loses_a_tenth_of_the_excess_rounded_up():
    g = make_game([{"x": 0, "owner": 0, "ships": 100, "cap": 30},
                   {"x": 20, "owner": -1, "ships": 80, "cap": 30},
                   {"x": 40, "owner": 0, "ships": 31, "cap": 30}, FAR1], [(0, 1), (1, 2)],
                  decay_rate=0.1, decay_limit=1.0)
    fr = g.step([[], []])
    assert g.ships[0] == 93          # 70 over the cap -> loses 7
    assert g.ships[1] == 80          # neutral planets never decay
    assert g.ships[2] == 30          # 1 over -> loses ceil(0.1) = 1
    assert sorted(fr["decay"]) == [[0, 7], [2, 1]]
    g.step([[], []])
    assert g.ships[0] == 93 - 7      # 63 over -> ceil(6.3) = 7


def test_decay_limit_scales_the_cap_and_rate_zero_turns_it_off():
    g = make_game([{"x": 0, "owner": 0, "ships": 100, "cap": 30}, FAR1], [], decay_rate=0.2, decay_limit=2.0)
    g.step([[], []])
    assert g.ships[0] == 100 - 8      # 40 over 2 x 30 -> loses 8
    g = make_game([{"x": 0, "owner": 0, "ships": 100, "cap": 30}, FAR1], [], decay_rate=0.0)
    fr = g.step([[], []])
    assert g.ships[0] == 100 and fr["decay"] == []


def test_ships_in_flight_do_not_decay_and_landing_comes_first():
    # 100 ships fly 2 turns; the planet they land on decays only after the landing
    g = make_game([{"x": 0, "owner": 0, "ships": 100, "cap": 30},
                   {"x": 20, "owner": 0, "ships": 30, "cap": 30}, FAR1], [(0, 1)],
                  decay_rate=0.1, decay_limit=1.0)
    g.step([[[0, 1, 100]], []])
    assert g.ships[0] == 2 and g.ships[1] == 30   # planet 0 built 2 after the launch
    assert sum(f["ships"] for f in g.fleets.values()) == 100
    g.step([[], []])
    assert g.ships[1] == 130 - 10


def test_decay_is_in_the_rules_sent_to_bots():
    cfg = mode_config("duel")
    g = Game(generate_map(cfg, 3), cfg)
    r = g.init_message(0)["rules"]
    assert r["decay_rate"] == cfg["decay_rate"] > 0 and r["decay_limit"] == cfg["decay_limit"]


# --------------------------------------------- behaviours the rules text spells out (section 4)
def test_neutral_fortress_uses_its_defense_factor():
    # 20 neutral ships on a fortress count as 30: 31 take it with 1 left, 30 is a tie
    for sent, owner, left in ((31, 0, 1), (30, -1, 0)):
        g = make_game([{"x": 0, "owner": 0, "ships": sent, "size": 1},
                       {"x": 10, "owner": -1, "ships": 20, "size": 1, "kind": "fortress"}, FAR1], [(0, 1)])
        g.step([[[0, 1, sent]], []])
        assert (g.owner[1], g.ships[1]) == (owner, left)


def test_a_planet_taken_this_turn_builds_for_its_new_owner_the_same_turn():
    g = make_game([{"x": 0, "owner": 0, "ships": 30},
                   {"x": 10, "owner": -1, "ships": 10, "size": 2}, FAR1], [(0, 1)])
    g.step([[[0, 1, 30]], []])       # lands the same turn (one turn of flight)
    assert g.owner[1] == 0 and g.ships[1] == 20 + 2


def test_production_stops_at_the_cap():
    g = make_game([{"x": 0, "owner": 0, "ships": 29, "cap": 30, "prod": 2.0}, FAR1], [])
    g.step([[], []])
    assert g.ships[0] == 30
    g.step([[], []])
    assert g.ships[0] == 30
