"""Travel-time formulas of Star Fleet (星际舰队), rules v3 (hyperlanes).

The engine uses exactly these functions, so a bot that imports this file gets the same
numbers as the engine. Bots in other languages can port them; the formulas are spelled
out in docs/题面_星际舰队.md, section 3.

Time: "time t" is the state after t turns have been resolved. A fleet launched in turn T
leaves its source planet at time T-1 and lands on the next planet at the end of turn
T-1+k, where k = lane_turns(length of the lane, ships). It moves along the lane at a
constant pace: at time T-1+j it has covered j/k of the lane.
"""

import math


def fleet_speed(ships, rules):
    """Speed (units per turn) of a fleet of `ships` ships."""
    nref = rules["fleet_nref"]
    if ships <= nref:
        return rules["fleet_vmax"]
    return max(rules["fleet_vmin"], rules["fleet_vmax"] * (nref / ships) ** rules["fleet_beta"])


def lane_turns(length, ships, rules):
    """Turns k a fleet of `ships` ships needs to cross a lane of this length: ceil(length / speed), at least 1."""
    return max(1, math.ceil(length / fleet_speed(ships, rules) - 1e-9))


def lane_meeting(a_from, a_to, b_from, b_to):
    """Two fleets on the same lane heading opposite ways. Positions are shares of the lane
    measured from the same end, at the start (*_from) and end (*_to) of one turn; fleet a
    heads towards 1, fleet b towards 0. Returns the moment s in [0, 1] of the turn when they
    meet, or None if they do not meet during this turn."""
    if a_from > b_from + 1e-12:
        return None  # already past each other (cannot happen in a real game)
    gap = b_from - a_from
    close = (a_to - a_from) - (b_to - b_from)  # > 0: a moves up, b moves down
    if close <= 1e-12:
        return None
    s = gap / close
    return s if s <= 1.0 + 1e-12 else None
