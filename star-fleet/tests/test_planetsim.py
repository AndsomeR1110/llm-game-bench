"""planetsim must agree with the engine turn by turn. Run:  python3 -m pytest -q tests"""

import os
import random
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from starfleet.config import mode_config  # noqa: E402
from starfleet.mapgen import generate_map  # noqa: E402
from starfleet.game import Game  # noqa: E402
from starfleet import planetsim as ps  # noqa: E402


def _random_orders(game, p, rng):
    obs = game.observation(p)
    out = []
    for pl in obs["planets"]:
        if pl["owner"] == p and pl["ships"] >= 5 and rng.random() < 0.35:
            dst = rng.choice(game.static[pl["id"]]["neighbors"])
            out.append([pl["id"], dst, rng.randint(5, max(5, pl["ships"]))])
    rng.shuffle(out)
    return out[:game.cfg["max_orders"]]


def test_planetsim_matches_the_engine_every_turn():
    checked = captured = 0
    for seed in range(1, 7):
        cfg = mode_config("duel")
        game = Game(generate_map(cfg, seed), cfg)
        init = game.init_message(0)
        rng = random.Random(seed)
        while not game.is_over() and game.turn < 160:
            obs = game.observation(0)
            T = obs["turn"]
            before = [ps.Planet.from_messages(init, obs, i) for i in range(game.np)]
            frame = game.step([_random_orders(game, p, rng) for p in range(game.n)])
            launch = {}
            arr = ps.arrivals_from_message(obs)
            for fid, owner, n, src, dst, at in frame["launched"]:
                launch[src] = launch.get(src, 0) + n
                if at == T:
                    side = arr.setdefault(dst, {}).setdefault(T, {})
                    side[owner] = side.get(owner, 0) + n
            fought = set()
            for b in frame["battles"]:
                fought.update((b[7], b[8]))   # both ends of a lane with a battle
            after = game.observation(0)["planets"]
            for i in range(game.np):
                if i in fought:
                    continue
                got = ps.forecast(before[i], arr.get(i, {}), T, 1, cfg, launch=launch.get(i, 0))[0]
                assert (got.owner, got.ships) == (after[i]["owner"], after[i]["ships"]), (seed, T, i)
                assert abs(got.progress - after[i]["progress"]) < 1e-9
                checked += 1
                captured += got.owner != before[i].owner
    assert checked > 5000 and captured > 50


def test_landing_rounding():
    fort = ps.Planet(-1, 20, 0.0, 0, 30, 1.5)
    assert ps.land(fort.copy(), {0: 31}).owner == 0 and ps.land(fort.copy(), {0: 31}).ships == 1
    tie = ps.land(fort.copy(), {0: 30})
    assert (tie.owner, tie.ships) == (-1, 0)
    # attacker wins by an exact half: Python round goes to the even number
    p = ps.land(ps.Planet(1, 21, 0.0, 2, 30, 1.5), {0: 34})    # 34 - 31.5 = 2.5 -> 2
    assert (p.owner, p.ships) == (0, 2)
    p = ps.land(ps.Planet(1, 21, 0.0, 2, 30, 1.5), {0: 35})    # 3.5 -> 4
    assert (p.owner, p.ships) == (0, 4)
    p = ps.land(ps.Planet(1, 20, 0.0, 2, 30, 1.5), {0: 28})    # defender keeps floor(2 / 1.5) = 1
    assert (p.owner, p.ships) == (1, 1)


def test_capture_and_spare_helpers():
    rules = mode_config("duel")
    p = ps.Planet(1, 10, 0.0, 2.0, 40, 1.0)
    # land at turn 13 when the message is for turn 10: the planet builds 2 a turn until then
    need = ps.ships_to_capture(p, {}, 0, 10, 13, rules)
    assert need == 10 + 2 * 3 + 1
    s = ps.forecast(p, {13: {0: need}}, 10, 4, rules)
    assert s[-1].owner == 0 and s[-2].owner == 1
    assert ps.forecast(p, {13: {0: need - 1}}, 10, 4, rules)[-1].owner == 1
    # an enemy fleet of 15 lands at turn 12
    spare = ps.ships_to_spare(p, {12: {0: 15}}, 10, 5, rules)
    assert all(st.owner == 1 for st in ps.forecast(p, {12: {0: 15}}, 10, 5, rules, launch=spare))
    assert any(st.owner != 1 for st in ps.forecast(p, {12: {0: 15}}, 10, 5, rules, launch=spare + 1))
    assert ps.ships_to_spare(p, {11: {0: 100}}, 10, 5, rules) == -1
