"""Engine tests. Run from the neon-hive folder:  python3 -m pytest -q tests"""

import gzip
import hashlib
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from neonhive.config import mode_config  # noqa: E402
from neonhive.hexmap import generate_map, MOUNTAIN, ENERGY  # noqa: E402
from neonhive.game import Game  # noqa: E402
from neonhive.match import make_process_bots, play_game  # noqa: E402

BAD = os.path.join(ROOT, "tests", "bad_bots")
SAMPLE = os.path.join(ROOT, "public", "sample_bot", "sample_bot.py")
PY = sys.executable


def bot(path):
    return f"{PY} {path}"


# ------------------------------------------------------------------ map
def test_maps_are_symmetric_and_deterministic():
    for mode, group in (("duel", [lambda q, r: (-q, -r)]),
                        ("ffa", [lambda q, r: (-q, -r), lambda q, r: (r, q), lambda q, r: (-r, -q)])):
        cfg = mode_config(mode)
        for seed in range(1, 8):
            m1, m2 = generate_map(cfg, seed), generate_map(cfg, seed)
            assert m1.kinds == m2.kinds and m1.spawns == m2.spawns
            for i, (q, r) in enumerate(m1.coords):
                for f in group:
                    j = m1.index[f(q, r)]
                    assert m1.kinds[i] == m1.kinds[j]
                    assert m1.garrison[i] == m1.garrison[j]
            spawns = {m1.coords[s] for s in m1.spawns}
            for f in group:
                assert {f(*c) for c in spawns} == spawns
            assert len(m1.spawns) == cfg["players"]
            assert all(m1.kinds[s] != MOUNTAIN for s in m1.spawns)
            assert m1.kinds[m1.index[(0, 0)]] == ENERGY


def test_mountains_form_ranges_with_open_passes():
    """Default maps: mountains come in connected ranges (no fragment under 3 cells), about
    20% of the board, and every spawn and the centre are reachable from each other."""
    for mode in ("duel", "ffa"):
        cfg = mode_config(mode)
        assert cfg["mountain_style"] == "ridges"
        for seed in range(1, 11):
            m = generate_map(cfg, seed)
            mtn = {i for i in range(len(m)) if m.kinds[i] == MOUNTAIN}
            assert 0.17 <= len(mtn) / len(m) <= cfg["max_mountain_share"]
            seen = set()
            for i in mtn:
                if i in seen:
                    continue
                comp, stack = 0, [i]
                seen.add(i)
                while stack:
                    x = stack.pop()
                    comp += 1
                    for j in m.nbrs[x]:
                        if j in mtn and j not in seen:
                            seen.add(j)
                            stack.append(j)
                assert comp >= cfg["ridge_min_piece"]
            reach, stack = {m.spawns[0]}, [m.spawns[0]]
            while stack:
                x = stack.pop()
                for j in m.nbrs[x]:
                    if j not in mtn and j not in reach:
                        reach.add(j)
                        stack.append(j)
            assert all(s in reach for s in m.spawns) and m.index[(0, 0)] in reach
            assert reach | mtn == set(range(len(m)))      # no sealed-off pockets


def test_legacy_scattered_mountains_still_available():
    from neonhive.config import MAP_LEGACY
    cfg = mode_config("duel", **MAP_LEGACY)
    assert cfg["collapse_interval"] == 10
    assert generate_map(cfg, 1).kinds != generate_map(mode_config("duel"), 1).kinds


def test_different_seeds_give_different_maps():
    cfg = mode_config("duel")
    assert generate_map(cfg, 1).kinds != generate_map(cfg, 2).kinds


# ------------------------------------------------------------------ rules
def _empty_game(**over):
    cfg = mode_config("duel", mountain_density=0.0, **over)
    g = Game(generate_map(cfg, 1), cfg)
    return g


def _cell(g, q, r):
    return g.map.index[(q, r)]


def test_combat_square_law():
    g = _empty_game()
    a, b = _cell(g, 1, 1), _cell(g, 2, 1)
    g.owner[a], g.troops[a] = 0, 10
    g.owner[b], g.troops[b] = 1, 6
    g.step([[[1, 1, 2, 1, 10]], []])
    assert g.owner[b] == 0 and g.troops[b] == 8 + 1      # sqrt(100 - 36) = 8, then +1 production
    assert g.owner[a] == 0 and g.troops[a] == 0 + 1


def test_square_law_rounds_down():
    g = _empty_game()
    a, b = _cell(g, 1, 1), _cell(g, 2, 1)
    g.owner[a], g.troops[a] = 0, 7
    g.owner[b], g.troops[b] = 1, 6
    g.step([[[1, 1, 2, 1, 7]], []])
    assert g.owner[b] == 0 and g.troops[b] == 3 + 1      # floor(sqrt(49 - 36)) = 3


def test_tie_defender_keeps_cell_with_zero():
    g = _empty_game()
    a, b = _cell(g, 1, 1), _cell(g, 2, 1)
    g.owner[a], g.troops[a] = 0, 6
    g.owner[b], g.troops[b] = 1, 6
    g.step([[[1, 1, 2, 1, 6]], []])
    assert g.owner[b] == 1 and g.troops[b] == 0 + 1


def test_tie_between_two_attackers_leaves_owner():
    # player 0 and player 1 both hit a neutral cell with 4 troops each: it stays neutral at 0
    g = _empty_game()
    a, b, c = _cell(g, 1, 1), _cell(g, 2, 1), _cell(g, 3, 1)
    g.owner[a], g.troops[a] = 0, 4
    g.owner[c], g.troops[c] = 1, 4
    g.owner[b], g.troops[b] = -1, 0
    g.step([[[1, 1, 2, 1, 4]], [[3, 1, 2, 1, 4]]])
    assert g.owner[b] == -1 and g.troops[b] == 0


def test_edge_clash_in_the_middle():
    g = _empty_game()
    a, b = _cell(g, 1, 1), _cell(g, 2, 1)
    g.owner[a], g.troops[a] = 0, 10
    g.owner[b], g.troops[b] = 1, 7
    f = g.step([[[1, 1, 2, 1, 10]], [[2, 1, 1, 1, 7]]])
    assert f["clashes"] == [[1, 1, 2, 1, 10, 7]]
    # floor(sqrt(100 - 49)) = 7 of player 0 survive and enter the now-empty cell b -> captured
    assert g.owner[b] == 0 and g.troops[b] == 7 + 1


def test_reinforcement_and_attack_merge():
    g = _empty_game()
    a, b, c = _cell(g, 1, 1), _cell(g, 2, 1), _cell(g, 3, 1)
    g.owner[a], g.troops[a] = 0, 5
    g.owner[b], g.troops[b] = 1, 3
    g.owner[c], g.troops[c] = 1, 4
    g.step([[[1, 1, 2, 1, 5]], [[3, 1, 2, 1, 4]]])     # defender reinforces 3+4=7 > 5
    assert g.owner[b] == 1 and g.troops[b] == 4 + 1    # floor(sqrt(49 - 25)) = 4


def test_clamping_and_invalid_orders():
    g = _empty_game()
    a = _cell(g, 1, 1)
    g.owner[a], g.troops[a] = 0, 5
    f = g.step([[[1, 1, 2, 1, 3], [1, 1, 1, 2, 100], [1, 1, 3, 1, 1], "x", [1, 1, 2, 1, 1.0]], []])
    assert f["orders"][0] == [[1, 1, 2, 1, 3], [1, 1, 1, 2, 2]]
    assert f["invalid_orders"][0] == 3


def test_collapse_and_elimination():
    cfg = mode_config("duel", collapse_interval=2, ko_ratio=None)
    g = Game(generate_map(cfg, 3), cfg)
    R = g.radius
    g.step([[], []])
    g.step([[], []])
    assert g.radius == R - 1
    assert all(g.void[i] for i, rg in enumerate(g.map.ring) if rg == R)
    # wipe player 1 by hand and check elimination
    for i, o in enumerate(g.owner):
        if o == 1:
            g.owner[i] = -1
            g.troops[i] = 0
    g.step([[], []])
    assert not g.alive[1] and g.is_over() and g.result()["winner"] == 0
    assert g.result()["end"] == "elimination"


def test_knockout_at_three_times_the_score():
    g = _empty_game(ko_from_turn=1, ko_ratio=3.0)
    a, b = _cell(g, 1, 1), _cell(g, -1, -1)
    s0, s1 = g.map.spawns
    g.owner[s0], g.troops[s0] = -1, 0
    g.owner[s1], g.troops[s1] = -1, 0
    g.owner[a], g.troops[a] = 0, 10          # score after production: 1 cell + 11 troops = 12
    g.owner[b], g.troops[b] = 1, 2           # 1 + 3 = 4 -> 12 >= 3 * 4: knockout
    f = g.step([[], []])
    assert f["knockout"] == 0 and g.is_over()
    r = g.result()
    assert r["winner"] == 0 and r["end"] == "knockout" and r["ranks"] == [1, 2]


def test_no_knockout_just_below_three_times():
    g = _empty_game(ko_from_turn=1, ko_ratio=3.0)
    a, b = _cell(g, 1, 1), _cell(g, -1, -1)
    s0, s1 = g.map.spawns
    g.owner[s0], g.troops[s0] = -1, 0
    g.owner[s1], g.troops[s1] = -1, 0
    g.owner[a], g.troops[a] = 0, 9           # 1 + 10 = 11 < 12
    g.owner[b], g.troops[b] = 1, 2
    f = g.step([[], []])
    assert f["knockout"] is None and not g.is_over()


def test_no_knockout_before_ko_from_turn():
    g = _empty_game()                       # default: 20x, counted from turn 10
    a, b = _cell(g, 1, 1), _cell(g, -1, -1)
    s0, s1 = g.map.spawns
    g.owner[s0], g.troops[s0] = -1, 0
    g.owner[s1], g.troops[s1] = -1, 0
    g.owner[a], g.troops[a] = 0, 2000       # far above 20x the whole time
    g.owner[b], g.troops[b] = 1, 1
    for _ in range(9):
        assert g.step([[], []])["knockout"] is None
    assert g.step([[], []])["knockout"] == 0


def test_default_knockout_is_twenty_times():
    from neonhive.config import KO_LEGACY
    cfg = mode_config("duel")
    assert (cfg["ko_ratio"], cfg["ko_from_turn"]) == (20.0, 10)
    assert KO_LEGACY == {"ko_ratio": 3.0, "ko_from_turn": 40}
    g = _empty_game(ko_from_turn=1)
    a, b = _cell(g, 1, 1), _cell(g, -1, -1)
    s0, s1 = g.map.spawns
    g.owner[s0], g.troops[s0] = -1, 0
    g.owner[s1], g.troops[s1] = -1, 0
    g.owner[a], g.troops[a] = 0, 78          # 1 + 79 = 80 = 20 * 4: knockout
    g.owner[b], g.troops[b] = 1, 2           # 1 + 3 = 4
    assert g.step([[], []])["knockout"] == 0
    g = _empty_game(ko_from_turn=1)
    a, b = _cell(g, 1, 1), _cell(g, -1, -1)
    g.owner[g.map.spawns[0]], g.troops[g.map.spawns[0]] = -1, 0
    g.owner[g.map.spawns[1]], g.troops[g.map.spawns[1]] = -1, 0
    g.owner[a], g.troops[a] = 0, 77          # 79 < 80: no knockout
    g.owner[b], g.troops[b] = 1, 2
    assert g.step([[], []])["knockout"] is None


def test_no_knockout_in_ffa():
    cfg = mode_config("ffa")
    assert cfg["ko_ratio"] is None


def test_full_visibility():
    cfg = mode_config("duel")
    g = Game(generate_map(cfg, 2), cfg)
    obs = g.observation(0)
    seen = {(c[0], c[1]) for c in obs["cells"]}
    passable = {g.map.coords[i] for i in range(len(g.map)) if g.passable[i]}
    assert seen == passable
    assert "players" not in obs


# ------------------------------------------------------------------ process protocol
def _play(cmds, seed=4, mode="duel", **over):
    # protocol tests check answer counts, so a knockout must not end them early
    if mode == "duel":
        over.setdefault("ko_ratio", None)
    cfg = mode_config(mode, **over)
    return play_game(cfg, seed, make_process_bots(cfg, cmds, [f"p{k}" for k in range(len(cmds))]))


def test_timeouts_count_as_no_move_and_late_answers_are_dropped():
    res = _play([bot(os.path.join(BAD, "slow_bot.py")), bot(SAMPLE)], max_turns=12, time_bank_ms=0)
    sc = res["status_counts"][0]
    assert sc["timeout"] == 3 and sc["ok"] == 9 and sc["malformed"] == 0
    assert res["status_counts"][1]["timeout"] == 0


def test_time_bank_absorbs_slow_turns():
    # slow turns use about 50 ms of bank each: a 10 s bank covers all of them
    res = _play([bot(os.path.join(BAD, "slow_bot.py")), bot(SAMPLE)], max_turns=12)
    assert res["status_counts"][0]["timeout"] == 0 and res["status_counts"][0]["ok"] == 12


def test_time_bank_runs_out():
    # a 70 ms bank pays for the first slow turn (about 50 ms over), not the second;
    # a late answer empties the bank, so the third slow turn is late as well
    res = _play([bot(os.path.join(BAD, "slow_bot.py")), bot(SAMPLE)], max_turns=12, time_bank_ms=70)
    sc = res["status_counts"][0]
    assert sc["ok"] == 10 and sc["timeout"] == 2


def test_hostile_json_cannot_crash_the_engine():
    res = _play([bot(os.path.join(BAD, "bomb_bot.py")), bot(SAMPLE)], max_turns=20)
    sc = res["status_counts"][0]
    assert sc["ok"] == 4 and sc["malformed"] == 16 and sc["crashed"] == 0


def test_malformed_output_is_survivable():
    res = _play([bot(os.path.join(BAD, "garbage_bot.py")), bot(SAMPLE)], max_turns=24)
    sc = res["status_counts"][0]
    assert sc["malformed"] == 20 and sc["ok"] == 4 and sc["crashed"] == 0


def test_crash_then_no_moves():
    res = _play([bot(os.path.join(BAD, "crash_bot.py")), bot(SAMPLE)], max_turns=20)
    sc = res["status_counts"][0]
    assert sc["ok"] == 4 and sc["crashed"] == 16


def test_silent_bot_and_flood_bot():
    res = _play([bot(os.path.join(BAD, "silent_bot.py")), bot(os.path.join(BAD, "flood_bot.py"))],
                max_turns=5, init_time_limit_ms=500)
    assert res["start_status"][0] == "timeout"
    assert res["status_counts"][0]["timeout"] == 5
    assert res["status_counts"][1]["ok"] == 5


def test_engine_is_fair_with_a_mirrored_strategy():
    for seed in (1, 2):
        res = _play([bot(os.path.join(BAD, "mirror_bot.py"))] * 2, seed=seed, time_limit_ms=1000)
        assert res["end"] == "turn_limit" or res["end"] == "elimination"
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
            x.pop("wall_seconds", None)
        digests.append(hashlib.sha256(json.dumps(lines).encode()).hexdigest())
        assert lines[0]["type"] == "header" and lines[-1]["type"] == "result"
    assert digests[0] == digests[1]


def test_ffa_runs():
    res = _play([bot(SAMPLE)] * 4, seed=2, mode="ffa", max_turns=30)
    assert res["turns"] == 30 and sorted(res["ranks"])[0] == 1


def test_maps_stay_open_at_every_collapse_stage():
    """Default maps: at every radius the board shrinks to, neighbouring spawns' areas are
    joined by at least min_open_paths (3) paths that share no cell."""
    from neonhive.hexmap import openness
    for mode, seeds in (("duel", range(1, 21)), ("ffa", range(1, 6))):
        cfg = mode_config(mode)
        assert cfg["min_open_paths"] == 3
        for seed in seeds:
            m = generate_map(cfg, seed)
            assert openness(m, cfg["min_radius"], cap=3) >= 3, (mode, seed)
