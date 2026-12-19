"""Game modes and every tunable rule constant of Neon Hive (霓虹蜂巢).

Change numbers here, not inside the engine. Both modes share one rule set;
only the map size, player count, symmetry and pacing differ.
"""

ENGINE_VERSION = "2.3.0"

_COMMON = {
    "plain_production": 1,    # troops added each turn to an owned plain cell
    "energy_production": 3,   # troops added each turn to an owned energy cell (instead of +1)
    "energy_garrison": 20,    # neutral troops sitting on an energy cell at the start
    "center_garrison": 40,    # neutral troops on the centre energy cell at the start
    "start_troops": 5,        # troops on each spawn cell at the start
    "min_radius": 3,          # the map never collapses below this radius
    "time_limit_ms": 100,     # per-turn answer budget
    "time_bank_ms": 10000,    # extra time per game; time beyond the per-turn budget is taken from it
    "init_time_limit_ms": 3000,  # budget for the first "ready" answer (process start-up)
    "max_orders": 2000,       # orders beyond this count in one turn are ignored
    "max_line_bytes": 1_000_000,  # longer output lines are treated as malformed
    "collapse_interval": 12,  # the outermost ring collapses at the end of every 12th turn (10 up to engine 2.1)
    "mountain_density": 0.20,  # share of cells turned into mountain
    "mountain_style": "ridges",  # "ridges": long connected ranges with passes; "scatter": engine <= 2.1 short random walks
    "ridge_pass_every": 7,     # a range leaves a pass after every 7 mountain cells ...
    "ridge_pass_width": 2,     # ... 2 cells wide
    "ridge_length": (0.4, 0.7),  # range length as a share of the map radius (2.2.0 had 0.9-1.4: too closed)
    "ridge_band": 1,           # no mountain where the two nearest spawns are within 1 step of equally far
    "min_open_paths": 3,       # at every collapse stage, neighbouring spawns' areas are joined by >= 3
                               # paths that share no cell; maps that fail are generated again
    "ridge_thick": 0.8,        # chance that a range cell gets a second cell beside it
    "ridge_gap": 1,            # a range never touches another range (corridors between them stay open)
    "ridge_min_piece": 3,      # mountain fragments smaller than this are removed (they look like noise)
    "max_mountain_share": 0.30,  # maps with more mountains (after filling enclosed pockets) are rejected
    "energy_density": 0.025,
}

# Knockout setting of engine 2.0.0 (3x from turn 40). It ended most games exactly at
# turn 40, which looked like a timer. Switch back with mode_config("duel", **KO_LEGACY)
# or match.py --ko-ratio 3 --ko-from-turn 40.
KO_LEGACY = {"ko_ratio": 3.0, "ko_from_turn": 40}

# Map and collapse settings of engine 2.1.0 and earlier (scattered mountains, a ring every
# 10 turns): mode_config("duel", **MAP_LEGACY).
MAP_LEGACY = {"mountain_style": "scatter", "collapse_interval": 10}

MODES = {
    # Official scoring mode: 1v1 against the reference bot.
    "duel": dict(_COMMON,
                 players=2,
                 radius=13,            # hexagon of radius 13 = 547 cells (about 24x24)
                 symmetry="point",     # map is point-symmetric around the centre
                 max_turns=120,        # radius reaches the minimum (3) at turn 120
                 ko_ratio=20.0,        # a score at least 20x the opponent's at the end of a turn wins at once
                 ko_from_turn=10,      # ... counted from this turn on (short grace for slow starters)
                                       # 20x fires when the loser is visibly broken (about 9% of the board left);
                                       # see KO_LEGACY for the earlier setting
                 spawn_ring=(0.55, 0.70)),
    # Showcase mode: 4-player free-for-all.
    "ffa": dict(_COMMON,
                players=4,
                radius=23,             # hexagon of radius 23 = 1657 cells (about 40x40)
                symmetry="klein",      # point symmetry + one mirror: all 4 seats equivalent
                max_turns=240,         # radius reaches the minimum (3) at turn 240
                ko_ratio=None,         # no knockout in free-for-all
                ko_from_turn=None,
                ridge_pass_every=5,    # more passes on the big map: with 4 players, 7 gave fewer lead changes
                spawn_ring=(0.60, 0.72)),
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
