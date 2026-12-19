"""Single-planet forecast for Star Fleet (星际舰队), rules v3 (hyperlanes + over-cap decay).

What happens to ONE planet over the next few turns, given the fleets already known to be
heading to it. The landing battle, production (fractional, capped) and over-cap decay are
computed exactly as the engine does (starfleet/game.py, steps 4 to 6), including its
rounding, so you do not need to read the engine. Copy this file next to your bot if you
like: it needs only the standard library.

What it does NOT know:
  - fleets that are launched later (by anyone), including ships leaving this planet;
  - lane battles (section 3.4 of the rules): a fleet that meets an enemy fleet on its lane
    lands with fewer ships, or not at all. Subtract those losses yourself if it matters.

Time: the message for turn T shows the state after turn T-1. A fleet with
arrive_turn = a lands in step 4 of turn a. forecast(...) starts from the state in the
message you just received and returns the state after each of the next turns.

Example (inside your bot, with msg = the turn message and init = the init message):

    from planetsim import Planet, arrivals_from_message, forecast, ships_to_capture, ships_to_spare
    arr = arrivals_from_message(msg)                   # {planet: {turn: {owner: ships}}}
    p = Planet.from_messages(init, msg, pid)
    states = forecast(p, arr.get(pid, {}), msg["turn"], 10, init["rules"])
    # states[0] = after turn msg["turn"], states[9] = after turn msg["turn"] + 9
    need = ships_to_capture(p, arr.get(pid, {}), me, msg["turn"], arrive_turn, init["rules"])
    spare = ships_to_spare(p, arr.get(pid, {}), msg["turn"], 10, init["rules"])
"""

import math

NEUTRAL = -1


class Planet:
    """State of one planet: owner (-1 = neutral), ships (int), progress (fraction of the next
    ship already built), plus the fixed prod, cap and defense from the init message."""

    __slots__ = ("owner", "ships", "progress", "prod", "cap", "defense")

    def __init__(self, owner, ships, progress, prod, cap, defense):
        self.owner = owner
        self.ships = ships
        self.progress = progress
        self.prod = prod
        self.cap = cap
        self.defense = defense

    @classmethod
    def from_messages(cls, init, msg, pid):
        st = init["planets"][pid]
        p = msg["planets"][pid]
        return cls(p["owner"], p["ships"], p["progress"], st["prod"], st["cap"], st["defense"])

    def copy(self):
        return Planet(self.owner, self.ships, self.progress, self.prod, self.cap, self.defense)

    def __repr__(self):
        return f"Planet(owner={self.owner}, ships={self.ships}, progress={self.progress:.3f})"


def arrivals_from_message(msg):
    """All fleets in a turn message, grouped as {planet: {arrive_turn: {owner: ships}}}.
    Lane battles are ignored (see the module notes)."""
    out = {}
    for f in msg["fleets"]:
        by_turn = out.setdefault(f["dst"], {})
        side = by_turn.setdefault(f["arrive_turn"], {})
        side[f["owner"]] = side.get(f["owner"], 0) + f["ships"]
    return out


def land(planet, landing):
    """Step 4 for one planet. landing = {owner: ships} landing this turn (fleets of the same
    owner already added up). Changes planet in place and returns it.

    Defenders = planet's ships + its owner's landing ships, counted x defense (neutral too).
    Every other owner is one attacking side. The biggest side wins and keeps
    (biggest - second): defenders keep floor((biggest - second) / defense + 1e-9) ships;
    an attacker that wins takes the planet with round(biggest - second) ships (Python round:
    an exact .5 goes to the even number, e.g. 2.5 -> 2, 3.5 -> 4) and progress drops to 0.
    If the two biggest sides are equal, the owner stays and the planet is left with 0 ships.
    """
    if not landing:
        return planet
    force = dict(landing)
    own = planet.ships + force.pop(planet.owner, 0)
    sides = [(own * planet.defense, planet.owner, own)] + [(n, o, n) for o, n in force.items() if n > 0]
    sides.sort(key=lambda s: (-s[0], s[1]))
    eff1 = sides[0][0]
    eff2 = sides[1][0] if len(sides) > 1 else 0.0
    if len(sides) > 1 and abs(eff1 - eff2) < 1e-9:
        planet.ships = 0
    elif sides[0][1] == planet.owner:
        planet.ships = int(math.floor((eff1 - eff2) / planet.defense + 1e-9))
    else:
        planet.ships = int(round(eff1 - eff2))
        planet.owner = sides[0][1]
        planet.progress = 0.0
    return planet


def produce(planet):
    """Step 5. Owned planets below their cap add prod to progress and build the whole ships,
    never going above cap. At or above cap: nothing is built and progress does not grow."""
    if planet.owner == NEUTRAL or planet.ships >= planet.cap:
        return planet
    planet.progress += planet.prod
    built = int(planet.progress)
    if built:
        planet.progress -= built
        planet.ships = min(planet.cap, planet.ships + built)
    return planet


def decay(planet, rules):
    """Step 6. An owned planet holding more than decay_limit x cap ships loses
    ceil(decay_rate x excess) ships. Neutral planets and fleets never decay."""
    rate = rules.get("decay_rate", 0.0)
    if planet.owner == NEUTRAL or rate <= 0:
        return planet
    ex = planet.ships - rules.get("decay_limit", 1.0) * planet.cap
    if ex > 0:
        planet.ships -= int(math.ceil(rate * ex - 1e-9))
    return planet


def step(planet, landing, rules):
    """One whole turn for one planet: landing, then production, then decay."""
    land(planet, landing)
    produce(planet)
    decay(planet, rules)
    return planet


def forecast(planet, arrivals, turn, turns, rules, launch=0):
    """States of the planet after turns turn, turn+1, ..., turn+turns-1.

    planet: state from the message of turn `turn` (left unchanged).
    arrivals: {arrive_turn: {owner: ships}} for this planet (see arrivals_from_message).
    launch: ships the owner sends away from this planet this turn (step 1, before landing).
    Returns a list of Planet copies, one per turn.
    """
    p = planet.copy()
    if launch:
        p.ships -= min(launch, p.ships)
    out = []
    for t in range(turn, turn + turns):
        step(p, arrivals.get(t, {}), rules)
        out.append(p.copy())
    return out


def _with_extra(arrivals, at, who, n):
    arr = {t: dict(side) for t, side in arrivals.items()}
    side = arr.setdefault(at, {})
    side[who] = side.get(who, 0) + n
    return arr


def ships_to_capture(planet, arrivals, player, turn, arrive_turn, rules, hold_turns=0, limit=100000):
    """Fewest ships `player` must land at arrive_turn (on top of the fleets already on their
    way) so that `player` owns the planet right after that landing and still owns it
    `hold_turns` turns later, counting only the fleets already known. None if even `limit`
    ships are not enough. If player already owns it and keeps it, returns 0."""
    def ok(n):
        states = forecast(planet, _with_extra(arrivals, arrive_turn, player, n) if n else arrivals,
                          turn, arrive_turn - turn + 1 + hold_turns, rules)
        return all(s.owner == player for s in states[arrive_turn - turn:])
    if ok(0):
        return 0
    if not ok(limit):
        return None
    lo, hi = 0, limit          # ok(lo) is False, ok(hi) is True
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if ok(mid):
            hi = mid
        else:
            lo = mid
    return hi


def ships_to_spare(planet, arrivals, turn, turns, rules):
    """Most ships the owner can send away from this planet this turn and still own it after
    each of the next `turns` turns, counting only the fleets already known. Returns -1 if
    the planet is lost even when nothing leaves (send reinforcements, or evacuate)."""
    owner = planet.owner
    def ok(n):
        return all(s.owner == owner for s in forecast(planet, arrivals, turn, turns, rules, launch=n))
    if not ok(0):
        return -1
    if ok(planet.ships):
        return planet.ships
    lo, hi = 0, planet.ships   # ok(lo) True, ok(hi) False
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if ok(mid):
            lo = mid
        else:
            hi = mid
    return lo
