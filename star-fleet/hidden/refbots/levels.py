"""HIDDEN. Parameters of every named bot built on fleet_core.Core, and the five reference
levels, rules v3 (hyperlanes). See TIERS at the end.
"""
import copy

PARAMS = {
    # ---- plain full bot (defaults) ----
    "full": {},
    # ---- extreme styles ----
    # rush: everything marches along the shortest path to the enemy home
    "rush": {"rush": True, "rush_neutral_k": 1},
    # expand: neutrals only while any are left, light defence
    "expand": {"no_enemy": "while_neutral", "neutral_w": 1.0, "reserve": 0.15, "multi": True, "defend": True},
    # turtle: big reserves facing the enemy, attacks only when crushing
    "turtle": {"reserve": 0.8, "reserve_hops": 2, "enemy_ratio": 0.35, "dist_cost": 3.0, "defend": True,
               "multi": True, "verify": True, "front_hold": 0.5},
    # sniper: neutrals only right after the enemy lands on them (early on, cheap ones too);
    # hits enemy planets that just emptied themselves
    "sniper": {"snipe": True, "enemy_w": 2.5, "neutral_w": 1.0, "reserve": 0.3, "defend": True, "multi": True,
               "neutral_early": 25, "enemy_max_frac": 0.3},
}
# v3 tuning (tuning/logs/style_r1_*.log): each style's best version against the ace and the other styles
PARAMS["rush"].update({"feed_min": 5})
PARAMS["turtle"].update({"reserve_hops": 1, "enemy_ratio": 0.5, "dist_cost": 3.0, "gather": 2, "verify": True})
PARAMS["sniper"].update({"neutral_early": 100, "enemy_max_frac": 0.5, "snipe_window": 1, "margin": 1,
                         "safe_margin": 2, "gather": 3})

# over-cap decay tuning (tuning/logs/style_d1_*.log): each style re-tuned under the decay rule
PARAMS["rush"].update({"rush_neutral_k": 0})
PARAMS["expand"].update({"margin_frac": 0.0, "reserve": 0.0, "feed": 0.5, "feed_min": 10, "front_hold": 0.0})
PARAMS["turtle"].update({"reserve": 0.4, "dist_cost": 6.0, "margin_frac": 0.0, "front_hold": 0.8, "gather": 3})
PARAMS["sniper"].update({"snipe_window": 8, "enemy_w": 1.5, "safe_margin": -2, "gather": 3})
# second round against the re-tuned turtle (tuning/logs/style_d3_*.log; rush found nothing better)
PARAMS["expand"].update({"margin": 1, "value_turns": 60, "dist_cost": 0.3, "gather": 3, "front_hold": 0.0})
PARAMS["sniper"].update({"enemy_max_frac": 0.5, "snipe_window": 3, "reserve": 0.1, "margin": 1, "gather": 2})

# medium: the full bot limited to 2 orders a turn
PARAMS["medium"] = dict(PARAMS["full"], max_orders=2)
# "ace": the full bot tuned under the decay rule against the previous ace and the four
# re-tuned styles (tuning/logs/full_d2.log; it beats the previous ace 65%).
# The ace before the decay rule (tuning/logs/full_r1.log) is kept as "ace_nodecay".
PARAMS["ace_nodecay"] = dict(PARAMS["full"], **{"margin": 0, "margin_frac": 0.0, "reserve": 0.25,
                                                "value_turns": 30, "dist_cost": 2.0, "enemy_w": 2.5,
                                                "front_hold": 0.6, "verify": False, "snipe": True,
                                                "snipe_window": 5, "safe_margin": 0, "horizon": 60})
PARAMS["ace"] = dict(PARAMS["full"], **{"margin": 0, "margin_frac": 0.0, "reserve": 0.1, "value_turns": 30,
                                        "dist_cost": 2.0, "enemy_w": 4.0, "front_hold": 0.0, "verify": False,
                                        "snipe": False, "snipe_window": 1, "safe_margin": -2, "horizon": 30,
                                        "gather": 5, "feed": 0.5, "home_bias": 0.0})

TOP_VARIANTS_3 = [{}, {"reserve": 0.0, "front_hold": 0.0}, {"reserve": 0.8, "enemy_w": 0.8}]

# level name -> (kind, params); kind is weak (weak_core), fleet (fleet_core) or top (top_core)
TIERS = {
    "weak": ("weak", {}),
    "medium": ("fleet", PARAMS["medium"]),
    "upper": ("fleet", PARAMS["ace"]),
    "strong": ("top", dict(PARAMS["ace"], look=2, variants=TOP_VARIANTS_3)),
    "top": ("top", dict(PARAMS["ace"], look=10, variants=TOP_VARIANTS_3)),
}
# Scoring: candidates play Ultra only (= top). Max is the stronger check, used only for a
# candidate that beats Ultra easily (see reports/平衡测试报告.md).
TIERS["ultra"] = TIERS["top"]
MAX_PARAMS = dict(PARAMS["ace"], look=10, variants=TOP_VARIANTS_3, trial={})
TIERS["max"] = ("max", MAX_PARAMS)
LEVEL_ORDER = ["weak", "medium", "upper", "strong", "top"]


def make_level(name, init):
    """A policy object (act(obs) -> orders) for one reference level."""
    kind, params = TIERS[name]
    if kind == "weak":
        import weak_core
        return weak_core.Policy(init, dict(params))
    if kind == "top":
        import top_core
        return top_core.Policy(init, dict(params))
    if kind == "max":
        import max_core
        return max_core.Policy(init, copy.deepcopy(params))
    import fleet_core
    return fleet_core.Policy(init, dict(params))
