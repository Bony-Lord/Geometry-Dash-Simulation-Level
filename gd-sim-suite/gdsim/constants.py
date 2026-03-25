from __future__ import annotations

import math
from enum import IntEnum

TILE_SIZE = 30.0  # Geometry Dash editor coordinate units per tile.
SIM_HZ = 240.0
SIM_DT = 1.0 / SIM_HZ
EPS = 1e-9

# Publicly-documented horizontal speeds in tiles/second.
# Source basis: gdeditor speed modifier table and GD Docs enum speed values.
SPEED_TPS = {
    0: 10.386,  # 1x
    1: 8.372,   # 0.5x
    2: 12.914,  # 2x
    3: 15.600,  # 3x
    4: 19.200,  # 4x
}

# Chosen gravity for the analytical simulator, in tiles/s^2.
# This is calibrated so jump distances are plausible at documented horizontal speeds,
# while jump launch velocities are derived from publicly-documented jump heights.
GRAVITY_TPS2 = 80.0

# Approximate player hitbox sizes in tiles.
FORM_HITBOX = {
    "cube": (0.92, 0.92),
    "ship": (0.90, 0.78),
    "ball": (0.92, 0.92),
    "ufo": (0.90, 0.72),
    "wave": (0.70, 0.70),
    "robot": (0.96, 0.96),
    "spider": (0.96, 0.96),
    "swing": (0.90, 0.78),
}
MINI_SCALE = 0.6


class GameMode(IntEnum):
    CUBE = 0
    SHIP = 1
    BALL = 2
    UFO = 3
    WAVE = 4
    ROBOT = 5
    SPIDER = 6
    SWING = 7


MODE_NAMES = {
    GameMode.CUBE: "cube",
    GameMode.SHIP: "ship",
    GameMode.BALL: "ball",
    GameMode.UFO: "ufo",
    GameMode.WAVE: "wave",
    GameMode.ROBOT: "robot",
    GameMode.SPIDER: "spider",
    GameMode.SWING: "swing",
}

# Publicly-documented base mode data / jump heights in tiles.
# Heights come from public wiki sources; the simulator turns these into launch velocities.
# For variable-height forms, tap vs sustained heights are separated.
CUBE_TAP_HEIGHT = 2.1333
CUBE_HOLD_HEIGHT = 2.2330
CUBE_MINI_TAP_HEIGHT = 1.3583
CUBE_MINI_HOLD_HEIGHT = 1.4350

UFO_HOP_HEIGHT = 1.5666
UFO_MINI_HOP_HEIGHT = 1.2000

ROBOT_MAX_HEIGHT = 3.5111
ROBOT_MINI_MAX_HEIGHT = 2.7666
# Robot tap heights are heuristic anchors. The sustained maxima above are public.
ROBOT_TAP_HEIGHT = 1.6500
ROBOT_MINI_TAP_HEIGHT = 1.2500

# Wave slopes are public.
WAVE_SLOPE = 1.0
MINI_WAVE_SLOPE = 2.0

# Hold windows are calibrated heuristics.
CUBE_HOLD_WINDOW = 0.11
ROBOT_HOLD_WINDOW = 0.15

# Ship / swing continuous accelerations are calibrated heuristics.
SHIP_THRUST = 210.0
SHIP_FALL = 90.0
SHIP_MAX_VY = 24.0

SWING_THRUST = 190.0
SWING_FALL = 95.0
SWING_MAX_VY = 22.0

# Ball control is not fully documented publicly. This lift helps detach after a flip.
BALL_FLIP_LIFT = 1.15
BALL_MINI_FLIP_LIFT = 0.85

# Public transporter heights in tiles. Missing forms are omitted or approximated by absence.
PAD_HEIGHTS = {
    "yellow": {
        False: {"cube": 4.5330, "ship": 2.6166, "ball": 2.8500, "ufo": 2.0000, "robot": 4.5330, "spider": 2.7500, "swing": 2.8500},
        True: {"cube": 3.1330, "ship": 3.1660, "ball": 1.6600, "ufo": 2.5166, "robot": 3.6166, "spider": 1.6166, "swing": 2.6170},
    },
    "pink": {
        False: {"cube": 1.9330, "ship": 1.1660, "ball": 1.2833, "ufo": 1.2000, "robot": 2.1366, "spider": 1.1833, "swing": 1.0000},
        True: {"cube": 1.1660, "ship": 0.6500, "ball": 1.8166, "ufo": 0.6500, "robot": 1.3000, "spider": 0.7500, "swing": 0.4200},
    },
    "red": {
        False: {"cube": 6.5330, "ship": 4.2330, "ball": 4.5330, "ufo": 2.9500, "robot": 7.4330, "spider": 4.5330, "swing": 6.2500},
        True: {"cube": 4.5330, "ship": 2.2833, "ball": 2.9000, "ufo": 1.4660, "robot": 4.5330, "spider": 2.8330, "swing": 3.6200},
    },
}

ORB_HEIGHTS = {
    "yellow": {
        False: {"cube": 2.3833, "ship": 2.8500, "ball": 1.7330, "ufo": 2.1000, "robot": 2.1000, "spider": 1.6330, "swing": 2.8500},
        True: {"cube": 1.3500, "ship": 3.5000, "ball": 1.1000, "ufo": 2.2000, "robot": 1.2166, "spider": 1.0500, "swing": 2.6170},
    },
    "pink": {
        False: {"cube": 1.0833, "ship": 0.9000, "ball": 1.0166, "ufo": 0.6600, "robot": 1.2166, "spider": 0.7833, "swing": 1.0000},
        True: {"cube": 0.6833, "ship": 0.5660, "ball": 0.6500, "ufo": 0.3660, "robot": 0.7660, "spider": 0.5000, "swing": 0.4200},
    },
    "red": {
        False: {"cube": 4.5330, "ship": 4.5330, "ball": 3.6600, "ufo": 4.3000, "robot": 4.4330, "spider": 3.5660, "swing": 3.6200},
        True: {"cube": 2.8660, "ship": 3.5000, "ball": 2.2660, "ufo": 2.3166, "robot": 2.7500, "spider": 2.1330, "swing": 1.5500},
    },
}

COMMON_SUPPORT_MESSAGE = (
    "this simulator is source-grounded for common physics objects, but not every 2.2 gameplay object or trigger has a public, precise parity model"
)


def gravity_sign(upside_down: bool) -> float:
    return 1.0 if upside_down else -1.0


def form_name(mode: GameMode) -> str:
    return MODE_NAMES[mode]


def hitbox_for(mode: GameMode, mini: bool) -> tuple[float, float]:
    w, h = FORM_HITBOX[form_name(mode)]
    if mini:
        return w * MINI_SCALE, h * MINI_SCALE
    return w, h


def launch_velocity_for_height(height_tiles: float) -> float:
    return math.sqrt(max(0.0, 2.0 * GRAVITY_TPS2 * height_tiles))


def cubic_hold_boost_accel(v0: float, target_height: float, hold_window: float) -> float:
    """Solve the extra upward acceleration needed during a fixed hold window.

    The formula is evaluated by binary search on the net extra acceleration during hold.
    """
    if hold_window <= 0:
        return 0.0

    def height_for(extra_a: float) -> float:
        # Upward positive, gravity negative.
        a1 = extra_a - GRAVITY_TPS2
        h1 = v0 * hold_window + 0.5 * a1 * hold_window * hold_window
        v1 = v0 + a1 * hold_window
        h2 = (v1 * v1) / (2.0 * GRAVITY_TPS2) if v1 > 0 else 0.0
        return h1 + h2

    lo, hi = 0.0, 1000.0
    for _ in range(80):
        mid = (lo + hi) * 0.5
        if height_for(mid) < target_height:
            lo = mid
        else:
            hi = mid
    return hi


_CUBE_TAP_V = launch_velocity_for_height(CUBE_TAP_HEIGHT)
_CUBE_MINI_TAP_V = launch_velocity_for_height(CUBE_MINI_TAP_HEIGHT)
_ROBOT_TAP_V = launch_velocity_for_height(ROBOT_TAP_HEIGHT)
_ROBOT_MINI_TAP_V = launch_velocity_for_height(ROBOT_MINI_TAP_HEIGHT)

CUBE_HOLD_BOOST = cubic_hold_boost_accel(_CUBE_TAP_V, CUBE_HOLD_HEIGHT, CUBE_HOLD_WINDOW)
CUBE_MINI_HOLD_BOOST = cubic_hold_boost_accel(_CUBE_MINI_TAP_V, CUBE_MINI_HOLD_HEIGHT, CUBE_HOLD_WINDOW)
ROBOT_HOLD_BOOST = cubic_hold_boost_accel(_ROBOT_TAP_V, ROBOT_MAX_HEIGHT, ROBOT_HOLD_WINDOW)
ROBOT_MINI_HOLD_BOOST = cubic_hold_boost_accel(_ROBOT_MINI_TAP_V, ROBOT_MINI_MAX_HEIGHT, ROBOT_HOLD_WINDOW)
