"""Game modes and every tunable rule constant of Star Fleet (星际舰队), rules v3 (hyperlanes).

Change numbers here, not inside the engine. Both modes share one rule set; only the
map size, player count, symmetry and pacing differ. Values marked "tuned" were set by
the balance tests in reports/平衡测试报告.md.
"""

ENGINE_VERSION = "2.1.0"

KINDS = ("normal", "dock", "fortress")

_COMMON = {
    # --- planets -------------------------------------------------------------------
    "sizes": (1, 2, 3),                  # small / medium / large
    "size_weights": (0.45, 0.35, 0.20),  # how often each size is generated
    "planet_radius": (1.6, 2.2, 2.8),    # drawing radius per size
    "base_prod": (1.0, 2.0, 3.0),        # ships per turn per size, before the kind multiplier
    "cap": (30, 60, 90),                 # garrison cap per size: no production while ships >= cap
    "kind_weights": (0.6, 0.2, 0.2),     # normal / dock / fortress
    "kind_prod": (1.0, 1.5, 0.5),        # production multiplier per kind
    "kind_defense": (1.0, 0.75, 1.5),    # defenders count this many times in a landing battle
    "kind_cap": (1.0, 1.0, 1.0),         # cap multiplier per kind
    "neutral_garrison": (12, 28, 48),    # tuned (was 6/14/24): mean neutral garrison per size, x 0.6..1.4,
                                         # symmetric copies equal. Dearer neutrals make an early attack viable
    "neutral_scale": 1.0,                # multiplies neutral_garrison
    # --- homes ----------------------------------------------------------------------
    "home_size": 2,
    "home_kind": "normal",
    "start_ships": 25,
    # --- map and hyperlanes ------------------------------------------------------------
    "min_sep": 10.0,                     # planet centres are at least this far apart
    "lane_max": 30.0,                    # no lane is longer than this
    "lane_clear": 2.0,                   # a lane passes at least this far from other planets' edges
    "degree": (2, 4),                    # every planet has 2..4 lanes
    "home_degree": 3,                    # a home has at least 3 lanes
    "home_paths": 3,                     # homes are joined by at least this many paths with no planet in common
    "avg_degree": (2.6, 3.2),            # lanes are thinned at random until the mean degree is in this range
    "fortress_choke": 1.5,               # fortresses go to chokepoints: pick weight = betweenness ** this
    # --- fleets ---------------------------------------------------------------------
    "fleet_vmax": 6.0,                   # tuned (v2: 5): speed of a fleet of fleet_nref ships or fewer
    "fleet_vmin": 2.0,                   # speed never drops below this
    "fleet_nref": 10,
    "fleet_beta": 0.35,                  # speed = vmax * (nref / n) ** beta for n > nref, at least vmin
    "min_fleet": 5,                      # a fleet must carry at least this many ships
    "max_orders": 12,                    # orders per player per turn beyond this are ignored
    # --- over-cap decay (anti-stalemate) -----------------------------------------------
    "decay_limit": 1.0,                  # a planet may hold decay_limit x cap ships without loss
    "decay_rate": 0.1,                   # each turn it loses ceil(decay_rate x ships above that); 0 = off
        # --- scoring --------------------------------------------------------------------
    "prod_score": 20,                    # score = ships + prod_score * production per turn
    "ko_ratio": 20.0,
    "ko_from_turn": 10,
    # --- protocol -------------------------------------------------------------------
    "time_limit_ms": 100,
    "time_bank_ms": 10000,
    "init_time_limit_ms": 3000,
    "max_line_bytes": 1_000_000,
}

MODES = {
    "duel": dict(_COMMON,
                 players=2,
                 symmetry=2,               # point symmetry: rotate by 180 degrees
                 planets=(20, 30),         # total planet count range (a multiple of `symmetry`)
                 map_radius=60.0,          # planets lie within this distance of the centre
                 home_orbit=(0.6, 0.8),    # home distance from the centre, as a share of map_radius
                 max_turns=250),
    "ffa": dict(_COMMON,
                players=4,
                symmetry=4,               # rotate by 90 degrees: all four seats equivalent
                planets=(28, 36),
                map_radius=80.0,
                home_orbit=(0.6, 0.8),
                max_turns=350,
                ko_ratio=None,
                ko_from_turn=None),
}


def mode_config(mode, **overrides):
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode!r}; choose one of {sorted(MODES)}")
    cfg = dict(MODES[mode])
    cfg["mode"] = mode
    for k, v in overrides.items():
        if k not in cfg:
            raise ValueError(f"unknown config key {k!r}")
        cfg[k] = v
    return cfg
