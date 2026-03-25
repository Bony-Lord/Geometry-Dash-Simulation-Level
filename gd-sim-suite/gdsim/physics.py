from __future__ import annotations

from dataclasses import dataclass, field, replace
import heapq
import json
import math
from pathlib import Path
from typing import Iterable

from .constants import (
    BALL_FLIP_LIFT,
    BALL_MINI_FLIP_LIFT,
    COMMON_SUPPORT_MESSAGE,
    CUBE_HOLD_BOOST,
    CUBE_HOLD_WINDOW,
    CUBE_MINI_HOLD_BOOST,
    CUBE_MINI_TAP_HEIGHT,
    CUBE_TAP_HEIGHT,
    EPS,
    FORM_HITBOX,
    GRAVITY_TPS2,
    GameMode,
    MINI_SCALE,
    MODE_NAMES,
    ORB_HEIGHTS,
    PAD_HEIGHTS,
    ROBOT_HOLD_BOOST,
    ROBOT_HOLD_WINDOW,
    ROBOT_MAX_HEIGHT,
    ROBOT_MINI_HOLD_BOOST,
    ROBOT_MINI_MAX_HEIGHT,
    SHIP_FALL,
    SHIP_MAX_VY,
    SHIP_THRUST,
    SIM_DT,
    SIM_HZ,
    SPEED_TPS,
    SWING_FALL,
    SWING_MAX_VY,
    SWING_THRUST,
    UFO_HOP_HEIGHT,
    UFO_MINI_HOP_HEIGHT,
    WAVE_SLOPE,
    MINI_WAVE_SLOPE,
    form_name,
    gravity_sign,
    hitbox_for,
    launch_velocity_for_height,
)
from .geometry import AABB, clamp
from .gmd import Level, LevelObject
from .object_registry import ALL_GAMEPLAY_IDS, HAZARD_IDS, SOLID_IDS, get_object_def

PORTAL_HALF_SIZE = (0.55, 1.60)
ORB_HALF_SIZE = (0.45, 0.45)
PAD_HALF_SIZE = (0.60, 0.25)
STARTPOS_HALF_SIZE = (0.30, 0.30)
SPIKE_HITBOX = (0.84, 0.80)
BLOCK_HITBOX = (1.0, 1.0)
SLAB_HITBOX = (1.0, 0.5)
DEFAULT_BUCKET_W = 4.0
INPUT_BUFFER_SECONDS = 0.11
COYOTE_SECONDS = 0.04
DASH_DEFAULT_SPEED = 18.0
DASH_DEFAULT_DURATION = 1.0
MAX_SOLVER_SECONDS = 45.0


@dataclass(frozen=True)
class WorldObject:
    index: int
    source: LevelObject
    kind: str
    name: str
    bbox: AABB
    attrs: dict[str, object]


@dataclass
class World:
    level: Level
    solids: list[WorldObject] = field(default_factory=list)
    hazards: list[WorldObject] = field(default_factory=list)
    portals: list[WorldObject] = field(default_factory=list)
    pads: list[WorldObject] = field(default_factory=list)
    orbs: list[WorldObject] = field(default_factory=list)
    triggers: list[WorldObject] = field(default_factory=list)
    start_positions: list[WorldObject] = field(default_factory=list)
    buckets: dict[int, list[WorldObject]] = field(default_factory=dict)
    unsupported_gameplay_objects: list[LevelObject] = field(default_factory=list)
    unsupported_geometry_objects: list[LevelObject] = field(default_factory=list)

    @property
    def goal_x(self) -> float:
        if not self.level.objects:
            return 8.0
        # Finish a little beyond the last gameplay-relevant object.
        furthest = max((obj.source.x for obj in self.solids + self.hazards + self.portals + self.pads + self.orbs), default=self.level.max_x)
        return furthest + 2.0

    def nearby(self, x1: float, x2: float) -> list[WorldObject]:
        b1 = int(math.floor(x1 / DEFAULT_BUCKET_W))
        b2 = int(math.floor(x2 / DEFAULT_BUCKET_W))
        out: list[WorldObject] = []
        seen: set[int] = set()
        for b in range(b1, b2 + 1):
            for obj in self.buckets.get(b, []):
                if obj.index not in seen:
                    seen.add(obj.index)
                    out.append(obj)
        return out


@dataclass(frozen=True)
class Interaction:
    t: float
    x: float
    y: float
    object_index: int
    object_id: int
    object_name: str
    kind: str


@dataclass
class State:
    t: float
    x: float
    y: float
    vy: float
    mode: GameMode
    mini: bool
    upside_down: bool
    speed_key: int
    input_active: bool = False
    input_buffer: float = 0.0
    coyote: float = 0.0
    jump_hold_remaining: float = 0.0
    dash_time_remaining: float = 0.0
    dash_speed: float = 0.0
    dash_dx: float = 0.0
    dash_dy: float = 0.0
    grounded: bool = False
    dead: bool = False
    won: bool = False
    fail_reason: str | None = None
    consumed: frozenset[int] = field(default_factory=frozenset)
    interactions: tuple[Interaction, ...] = field(default_factory=tuple)

    def copy(self) -> "State":
        return replace(self)


@dataclass
class SimulationResult:
    success: bool
    world: World
    final_state: State
    timeline: list[tuple[float, bool]]
    compatibility: dict[str, object]
    note: str = COMMON_SUPPORT_MESSAGE


@dataclass
class SolveResult:
    success: bool
    world: World
    best_state: State | None
    best_schedule: list[tuple[float, bool]]
    solutions: list[tuple[State, list[tuple[float, bool]]]]
    compatibility: dict[str, object]
    note: str = COMMON_SUPPORT_MESSAGE


def build_world(level: Level) -> World:
    world = World(level=level)
    for index, obj in enumerate(level.objects):
        od = get_object_def(obj.object_id)
        if od is None:
            # Heuristic: objects with explicit trigger-ish props are gameplay-adjacent, otherwise geometry/deco.
            if obj.object_id in ALL_GAMEPLAY_IDS or any(k in obj.props for k in (51, 54, 57, 62, 87, 99, 108, 586)):
                world.unsupported_gameplay_objects.append(obj)
            elif obj.object_id < 2000 and abs(obj.y) < 30:
                world.unsupported_geometry_objects.append(obj)
            continue

        bbox = _bbox_for_object(obj, od.kind, od.attrs)
        wobj = WorldObject(index=index, source=obj, kind=od.kind, name=od.name, bbox=bbox, attrs=dict(od.attrs))
        if od.kind == "solid":
            world.solids.append(wobj)
        elif od.kind == "hazard":
            world.hazards.append(wobj)
        elif od.kind == "portal":
            world.portals.append(wobj)
        elif od.kind == "pad":
            world.pads.append(wobj)
        elif od.kind == "orb":
            world.orbs.append(wobj)
        elif od.kind == "trigger":
            world.triggers.append(wobj)
        elif od.kind == "startpos":
            world.start_positions.append(wobj)

        bucket_from = int(math.floor(wobj.bbox.x1 / DEFAULT_BUCKET_W))
        bucket_to = int(math.floor(wobj.bbox.x2 / DEFAULT_BUCKET_W))
        for b in range(bucket_from, bucket_to + 1):
            world.buckets.setdefault(b, []).append(wobj)

    return world


def _bbox_for_object(obj: LevelObject, kind: str, attrs: dict[str, object]) -> AABB:
    x = obj.x
    y = obj.y
    if kind == "solid":
        shape = attrs.get("shape", "block")
        if shape == "block":
            size = attrs.get("size", BLOCK_HITBOX)
            w, h = size
            return AABB(x - w / 2.0, y - h / 2.0, x + w / 2.0, y + h / 2.0)
        if shape == "slope":
            # Use full-tile/wide-tile envelopes for broadphase; exact surface is handled separately.
            slope = attrs.get("slope", "right_up_45")
            w = 1.0 if "45" in slope else 2.0
            return AABB(x - w / 2.0, y - 0.5, x + w / 2.0, y + 0.5)
    elif kind == "hazard":
        shape = attrs.get("shape", "spike")
        if shape == "spike":
            w, h = SPIKE_HITBOX
            return AABB(x - w / 2.0, y - 0.5, x + w / 2.0, y - 0.5 + h)
        size = attrs.get("size", BLOCK_HITBOX)
        w, h = size
        return AABB(x - w / 2.0, y - h / 2.0, x + w / 2.0, y + h / 2.0)
    elif kind == "portal":
        w, h = PORTAL_HALF_SIZE
        return AABB(x - w, y - h, x + w, y + h)
    elif kind == "pad":
        w, h = PAD_HALF_SIZE
        return AABB(x - w, y - h, x + w, y + h)
    elif kind == "orb":
        w, h = ORB_HALF_SIZE
        return AABB(x - w, y - h, x + w, y + h)
    elif kind == "startpos":
        w, h = STARTPOS_HALF_SIZE
        return AABB(x - w, y - h, x + w, y + h)
    return AABB(x - 0.5, y - 0.5, x + 0.5, y + 0.5)


def compatibility_report(world: World) -> dict[str, object]:
    total = len(world.level.objects)
    supported = len(world.solids) + len(world.hazards) + len(world.portals) + len(world.pads) + len(world.orbs) + len(world.triggers) + len(world.start_positions)
    unsupported_gameplay_ids = sorted({o.object_id for o in world.unsupported_gameplay_objects})
    unsupported_geometry_ids = sorted({o.object_id for o in world.unsupported_geometry_objects})
    coverage = supported / total if total else 1.0
    physics_relevant_total = len(world.portals) + len(world.pads) + len(world.orbs) + len(world.unsupported_gameplay_objects)
    physics_relevant_supported = len(world.portals) + len(world.pads) + len(world.orbs)
    physics_coverage = physics_relevant_supported / physics_relevant_total if physics_relevant_total else 1.0
    return {
        "total_objects": total,
        "supported_objects": supported,
        "supported_ratio": coverage,
        "physics_relevant_supported_ratio": physics_coverage,
        "unsupported_gameplay_object_ids": unsupported_gameplay_ids,
        "unsupported_geometry_object_ids": unsupported_geometry_ids,
        "unsupported_gameplay_object_count": len(world.unsupported_gameplay_objects),
        "unsupported_geometry_object_count": len(world.unsupported_geometry_objects),
        "goal_x": world.goal_x,
    }


def initial_state(world: World) -> State:
    level = world.level
    if world.start_positions:
        sp = min(world.start_positions, key=lambda o: o.source.x)
        x = sp.source.x
        y = sp.source.y
    else:
        x = min((o.source.x for o in world.solids), default=0.5)
        y = 5.0

    state = State(
        t=0.0,
        x=x,
        y=y,
        vy=0.0,
        mode=level.start_mode,
        mini=level.start_mini,
        upside_down=False,
        speed_key=level.start_speed_key,
    )
    _snap_initial_to_surface(world, state)
    return state


def _snap_initial_to_surface(world: World, state: State) -> None:
    box = player_box(state)
    candidates = [s for s in world.nearby(box.x1 - 1.0, box.x2 + 1.0) if s.kind == "solid"]
    if not candidates:
        return
    support_y = None
    for solid in candidates:
        if solid.attrs.get("shape") == "slope":
            if solid.bbox.x1 - 0.5 <= state.x <= solid.bbox.x2 + 0.5:
                sy = slope_surface_y(solid, state.x)
                if sy is not None and (support_y is None or sy > support_y):
                    support_y = sy
            continue
        if solid.bbox.x1 < box.x2 and solid.bbox.x2 > box.x1:
            top = solid.bbox.y2
            if support_y is None or top > support_y:
                support_y = top
    if support_y is not None:
        half_h = hitbox_for(state.mode, state.mini)[1] / 2.0
        state.y = support_y + half_h + 1e-4
        state.grounded = True
        state.coyote = COYOTE_SECONDS


def player_box(state: State) -> AABB:
    w, h = hitbox_for(state.mode, state.mini)
    return AABB(state.x - w / 2.0, state.y - h / 2.0, state.x + w / 2.0, state.y + h / 2.0)


def slope_surface_y(solid: WorldObject, x: float) -> float | None:
    slope = solid.attrs.get("slope")
    if not slope:
        return None
    x1 = solid.bbox.x1
    x2 = solid.bbox.x2
    y1 = solid.bbox.y1
    y2 = solid.bbox.y2
    if x < x1 or x > x2:
        return None
    t = (x - x1) / max(EPS, (x2 - x1))
    if slope == "right_up_45":
        return y1 + t * (y2 - y1)
    if slope == "left_up_45":
        return y1 + (1.0 - t) * (y2 - y1)
    if slope == "right_up_26":
        # Wide slope covers 2 tiles in width and 1 tile in height.
        return y1 + t * (y2 - y1)
    if slope == "left_up_26":
        return y1 + (1.0 - t) * (y2 - y1)
    return None


def _mode_from_name(name: str) -> GameMode:
    for mode, mname in MODE_NAMES.items():
        if mname == name:
            return mode
    return GameMode.CUBE


def _log_interaction(state: State, obj: WorldObject) -> None:
    state.consumed = frozenset(set(state.consumed) | {obj.index})
    state.interactions = state.interactions + (
        Interaction(
            t=state.t,
            x=state.x,
            y=state.y,
            object_index=obj.index,
            object_id=obj.source.object_id,
            object_name=obj.name,
            kind=obj.kind,
        ),
    )


def _safe_support_face(state: State, face: str) -> bool:
    if face not in {"top", "bottom"}:
        return False
    if state.mode in {GameMode.CUBE, GameMode.ROBOT, GameMode.SPIDER}:
        return (face == "top" and not state.upside_down) or (face == "bottom" and state.upside_down)
    if state.mode == GameMode.BALL:
        # Analytical simplification: safe to attach to the gravity-facing surface.
        return (face == "top" and not state.upside_down) or (face == "bottom" and state.upside_down)
    if state.mode in {GameMode.SHIP, GameMode.UFO, GameMode.SWING}:
        return True
    if state.mode == GameMode.WAVE:
        return False
    return False


def _apply_ground_jump(state: State) -> None:
    mode = state.mode
    mini = state.mini
    up = 1.0 if not state.upside_down else -1.0
    if mode == GameMode.CUBE:
        height = CUBE_MINI_TAP_HEIGHT if mini else CUBE_TAP_HEIGHT
        state.vy = up * launch_velocity_for_height(height)
        state.jump_hold_remaining = CUBE_HOLD_WINDOW
        state.grounded = False
        state.coyote = 0.0
    elif mode == GameMode.UFO:
        height = UFO_MINI_HOP_HEIGHT if mini else UFO_HOP_HEIGHT
        state.vy = up * launch_velocity_for_height(height)
        state.grounded = False
        state.coyote = 0.0
    elif mode == GameMode.ROBOT:
        height = 1.25 if mini else 1.65
        state.vy = up * launch_velocity_for_height(height)
        state.jump_hold_remaining = ROBOT_HOLD_WINDOW
        state.grounded = False
        state.coyote = 0.0
    elif mode == GameMode.BALL:
        state.upside_down = not state.upside_down
        lift = BALL_MINI_FLIP_LIFT if mini else BALL_FLIP_LIFT
        state.vy = (-up) * launch_velocity_for_height(lift)
        state.grounded = False
        state.coyote = 0.0
    elif mode == GameMode.SPIDER:
        pass  # Handled separately via teleport.


def _apply_hold_boost(state: State, dt: float) -> None:
    if state.jump_hold_remaining <= 0 or not state.input_active:
        return
    if state.mode == GameMode.CUBE:
        boost = CUBE_MINI_HOLD_BOOST if state.mini else CUBE_HOLD_BOOST
    elif state.mode == GameMode.ROBOT:
        boost = ROBOT_MINI_HOLD_BOOST if state.mini else ROBOT_HOLD_BOOST
    else:
        return
    direction = 1.0 if not state.upside_down else -1.0
    state.vy += direction * boost * dt
    state.jump_hold_remaining = max(0.0, state.jump_hold_remaining - dt)


def _perform_spider_teleport(world: World, state: State) -> bool:
    half_w, half_h = hitbox_for(state.mode, state.mini)
    best_y = None
    target_upside_down = not state.upside_down
    seeking_up = not state.upside_down  # normal gravity spider teleports upward to ceiling
    x_left = state.x - half_w / 2.0 + 0.05
    x_right = state.x + half_w / 2.0 - 0.05
    for solid in world.nearby(state.x - 1.0, state.x + 1.0):
        if solid.kind != "solid":
            continue
        if solid.bbox.x2 <= x_left or solid.bbox.x1 >= x_right:
            continue
        if solid.attrs.get("shape") == "slope":
            continue
        if seeking_up:
            candidate = solid.bbox.y1 - half_h / 2.0 - 1e-4
            if candidate > state.y and (best_y is None or candidate < best_y):
                best_y = candidate
        else:
            candidate = solid.bbox.y2 + half_h / 2.0 + 1e-4
            if candidate < state.y and (best_y is None or candidate > best_y):
                best_y = candidate
    if best_y is None:
        return False
    state.y = best_y
    state.vy = 0.0
    state.upside_down = target_upside_down
    state.grounded = True
    state.coyote = COYOTE_SECONDS
    return True


def _trigger_pad_orb(world: World, state: State, obj: WorldObject, via_orb: bool) -> None:
    od_type = obj.attrs.get("pad_type" if not via_orb else "orb_type")
    if od_type == "gravity":
        state.upside_down = not state.upside_down
        state.vy = 0.0
        _log_interaction(state, obj)
        return
    if od_type == "blue_gravity":
        state.upside_down = not state.upside_down
        state.vy = 0.0
        _log_interaction(state, obj)
        return
    if od_type == "green_gravity":
        state.upside_down = not state.upside_down
        if state.mode != GameMode.WAVE:
            height = ORB_HEIGHTS["yellow"][state.mini].get(form_name(state.mode), 0.0)
            state.vy = (1.0 if not state.upside_down else -1.0) * launch_velocity_for_height(height)
        _log_interaction(state, obj)
        return
    if od_type == "black_drop":
        if state.mode != GameMode.WAVE:
            down_dir = -1.0 if not state.upside_down else 1.0
            state.vy = down_dir * launch_velocity_for_height(2.5 if not state.mini else 1.8)
        _log_interaction(state, obj)
        return
    if od_type == "spider":
        if _perform_spider_teleport(world, state):
            _log_interaction(state, obj)
        return
    if od_type == "teleport":
        state.fail_reason = "teleport objects are not fully modeled"
        return
    if od_type in {"green_dash", "pink_dash"}:
        rot_deg = float(obj.source.props.get(6, "0") or 0.0)
        rad = math.radians(rot_deg)
        dx = math.cos(rad)
        dy = math.sin(rad)
        if abs(dx) < 0.1:
            dx = 1.0
        length = math.hypot(dx, dy)
        dx /= length
        dy /= length
        state.dash_dx = dx
        state.dash_dy = dy
        state.dash_speed = float(obj.source.props.get(586, str(DASH_DEFAULT_SPEED)) or DASH_DEFAULT_SPEED)
        state.dash_time_remaining = float(obj.source.props.get(590, str(DASH_DEFAULT_DURATION)) or DASH_DEFAULT_DURATION)
        if od_type == "pink_dash":
            state.upside_down = not state.upside_down
        _log_interaction(state, obj)
        return

    if via_orb:
        height_table = ORB_HEIGHTS.get(str(od_type))
    else:
        height_table = PAD_HEIGHTS.get(str(od_type))
    if height_table is not None:
        height = height_table[state.mini].get(form_name(state.mode))
        if height is not None:
            state.vy = (1.0 if not state.upside_down else -1.0) * launch_velocity_for_height(height)
            state.grounded = False
            state.coyote = 0.0
            _log_interaction(state, obj)
            return


def _trigger_portal(state: State, obj: WorldObject) -> None:
    ptype = obj.attrs.get("portal_type")
    if ptype == "gravity":
        state.upside_down = bool(obj.attrs.get("upside_down", False))
    elif ptype == "mode":
        state.mode = _mode_from_name(str(obj.attrs["mode"]))
        state.vy = 0.0 if state.mode in {GameMode.WAVE, GameMode.SPIDER} else state.vy
        state.jump_hold_remaining = 0.0
    elif ptype == "speed":
        state.speed_key = int(obj.attrs["speed_key"])
    elif ptype == "mini":
        state.mini = bool(obj.attrs.get("mini", False))
    elif ptype == "teleport":
        state.fail_reason = "teleport portals are not fully modeled"
        return
    _log_interaction(state, obj)


def _apply_continuous_mode_control(state: State, dt: float) -> None:
    dir_up = 1.0 if not state.upside_down else -1.0
    if state.mode == GameMode.SHIP:
        if state.input_active:
            state.vy += dir_up * SHIP_THRUST * dt
        else:
            state.vy -= dir_up * SHIP_FALL * dt
        state.vy = clamp(state.vy, -SHIP_MAX_VY, SHIP_MAX_VY)
    elif state.mode == GameMode.SWING:
        # Swing works by inverting gravity on tap while always being airborne-capable.
        if state.input_active:
            state.vy += dir_up * SWING_THRUST * dt
        else:
            state.vy -= dir_up * SWING_FALL * dt
        state.vy = clamp(state.vy, -SWING_MAX_VY, SWING_MAX_VY)
    elif state.mode == GameMode.WAVE:
        slope = MINI_WAVE_SLOPE if state.mini else WAVE_SLOPE
        if state.input_active:
            state.vy = (1.0 if not state.upside_down else -1.0) * SPEED_TPS[state.speed_key] * slope
        else:
            state.vy = (-1.0 if not state.upside_down else 1.0) * SPEED_TPS[state.speed_key] * slope


def _apply_gravity(state: State, dt: float) -> None:
    if state.mode in {GameMode.SHIP, GameMode.WAVE, GameMode.SWING}:
        return
    g = GRAVITY_TPS2 * gravity_sign(state.upside_down)
    state.vy += g * dt


def _update_input_buffers(state: State, pressed: bool, dt: float) -> bool:
    just_pressed = pressed and not state.input_active
    if just_pressed:
        state.input_buffer = INPUT_BUFFER_SECONDS
    else:
        state.input_buffer = max(0.0, state.input_buffer - dt)
    state.input_active = pressed
    return just_pressed


def _apply_rising_edge_actions(world: World, state: State, just_pressed: bool) -> None:
    if not just_pressed:
        return
    if state.mode in {GameMode.CUBE, GameMode.UFO, GameMode.ROBOT, GameMode.BALL}:
        if state.grounded or state.coyote > 0:
            _apply_ground_jump(state)
    elif state.mode == GameMode.SPIDER:
        if state.grounded or state.coyote > 0:
            _perform_spider_teleport(world, state)
    elif state.mode == GameMode.SWING:
        state.upside_down = not state.upside_down
    # Ship / wave just use hold state.


def _consume_triggers(world: World, state: State) -> None:
    box = player_box(state)
    nearby = world.nearby(box.x1 - 0.5, box.x2 + 0.5)
    # Portals and pads auto-activate on touch.
    for obj in nearby:
        if obj.index in state.consumed:
            continue
        if obj.kind in {"portal", "pad"} and box.intersects(obj.bbox):
            if obj.kind == "portal":
                _trigger_portal(state, obj)
            else:
                _trigger_pad_orb(world, state, obj, via_orb=False)

    # Orbs require input / buffer.
    if state.input_buffer > 0:
        for obj in nearby:
            if obj.index in state.consumed:
                continue
            if obj.kind == "orb" and box.intersects(obj.bbox):
                _trigger_pad_orb(world, state, obj, via_orb=True)


def _check_hazards(world: World, state: State) -> None:
    if state.dead:
        return
    box = player_box(state)
    for obj in world.nearby(box.x1 - 0.5, box.x2 + 0.5):
        if obj.kind == "hazard" and box.intersects(obj.bbox):
            state.dead = True
            state.fail_reason = f"hit hazard {obj.name}"
            return


def _resolve_collisions(world: World, state: State, prev_x: float, prev_y: float) -> None:
    if state.dead:
        return
    box = player_box(state)
    prev_box = box.moved(prev_x - state.x, prev_y - state.y)
    state.grounded = False

    # Slope support first when falling toward support.
    for solid in world.nearby(box.x1 - 0.5, box.x2 + 0.5):
        if solid.kind != "solid" or solid.attrs.get("shape") != "slope":
            continue
        surface = slope_surface_y(solid, state.x)
        if surface is None:
            continue
        half_h = hitbox_for(state.mode, state.mini)[1] / 2.0
        bottom = state.y - half_h
        prev_bottom = prev_y - half_h
        top = state.y + half_h
        prev_top = prev_y + half_h
        if not state.upside_down:
            if prev_bottom >= surface - 0.2 and bottom <= surface + 0.05 and box.x2 > solid.bbox.x1 and box.x1 < solid.bbox.x2:
                state.y = surface + half_h + 1e-4
                state.vy = 0.0
                state.grounded = True
                state.coyote = COYOTE_SECONDS
        else:
            if prev_top <= surface + 0.2 and top >= surface - 0.05 and box.x2 > solid.bbox.x1 and box.x1 < solid.bbox.x2:
                state.y = surface - half_h - 1e-4
                state.vy = 0.0
                state.grounded = True
                state.coyote = COYOTE_SECONDS
        box = player_box(state)

    # Vertical collisions with axis-aligned solids.
    for solid in world.nearby(box.x1 - 0.5, box.x2 + 0.5):
        if solid.kind != "solid" or solid.attrs.get("shape") == "slope":
            continue
        if not box.intersects(solid.bbox):
            continue
        prev_bottom = prev_box.y1
        prev_top = prev_box.y2
        if state.vy < 0 and prev_bottom >= solid.bbox.y2 - 1e-6:
            # Landed on top.
            if _safe_support_face(state, "top"):
                half_h = hitbox_for(state.mode, state.mini)[1] / 2.0
                state.y = solid.bbox.y2 + half_h + 1e-4
                state.vy = 0.0
                state.grounded = True
                state.coyote = COYOTE_SECONDS
                box = player_box(state)
            elif state.mode not in {GameMode.SHIP, GameMode.UFO, GameMode.SWING, GameMode.BALL}:
                state.dead = True
                state.fail_reason = f"crashed into top of solid {solid.name}"
                return
        elif state.vy > 0 and prev_top <= solid.bbox.y1 + 1e-6:
            if _safe_support_face(state, "bottom"):
                half_h = hitbox_for(state.mode, state.mini)[1] / 2.0
                state.y = solid.bbox.y1 - half_h - 1e-4
                state.vy = 0.0
                state.grounded = True
                state.coyote = COYOTE_SECONDS
                box = player_box(state)
            elif state.mode not in {GameMode.SHIP, GameMode.UFO, GameMode.SWING, GameMode.BALL}:
                state.dead = True
                state.fail_reason = f"crashed into underside of solid {solid.name}"
                return

    # Horizontal collisions are lethal for all currently-modeled forms.
    box = player_box(state)
    prev_box = box.moved(prev_x - state.x, prev_y - state.y)
    for solid in world.nearby(box.x1 - 0.5, box.x2 + 0.5):
        if solid.kind != "solid":
            continue
        if not box.intersects(solid.bbox):
            continue
        if solid.attrs.get("shape") == "slope":
            continue
        if prev_box.x2 <= solid.bbox.x1 + 1e-6 or prev_box.x1 >= solid.bbox.x2 - 1e-6:
            state.dead = True
            state.fail_reason = f"hit side of solid {solid.name}"
            return


def step_state(world: World, state: State, pressed: bool, dt: float = SIM_DT) -> State:
    if state.dead or state.won:
        return state

    prev_x = state.x
    prev_y = state.y
    just_pressed = _update_input_buffers(state, pressed, dt)
    state.coyote = max(0.0, state.coyote - dt)
    _apply_rising_edge_actions(world, state, just_pressed)
    _apply_hold_boost(state, dt)
    _apply_continuous_mode_control(state, dt)

    if state.dash_time_remaining > 0:
        state.x += state.dash_dx * state.dash_speed * dt
        state.y += state.dash_dy * state.dash_speed * dt
        state.dash_time_remaining = max(0.0, state.dash_time_remaining - dt)
    else:
        _apply_gravity(state, dt)
        state.x += SPEED_TPS[state.speed_key] * dt
        state.y += state.vy * dt

    _resolve_collisions(world, state, prev_x, prev_y)
    _consume_triggers(world, state)
    _check_hazards(world, state)

    state.t += dt
    if state.x >= world.goal_x and not state.dead:
        state.won = True
    return state


def schedule_to_boolean_series(schedule: Iterable[tuple[float, bool]], total_time: float, dt: float = SIM_DT) -> list[bool]:
    ordered = list(schedule)
    ordered.sort(key=lambda t: t[0])
    out: list[bool] = []
    current = False
    idx = 0
    steps = int(math.ceil(total_time / dt))
    for i in range(steps):
        t = i * dt
        while idx < len(ordered) and ordered[idx][0] <= t + 1e-12:
            current = ordered[idx][1]
            idx += 1
        out.append(current)
    return out


def boolean_series_to_schedule(series: list[bool], dt: float) -> list[tuple[float, bool]]:
    out: list[tuple[float, bool]] = []
    current = False
    for i, pressed in enumerate(series):
        if i == 0 or pressed != current:
            out.append((i * dt, pressed))
            current = pressed
    return out


def simulate_level(level: Level, schedule: list[tuple[float, bool]] | None = None, dt: float = SIM_DT, max_time: float | None = None) -> SimulationResult:
    world = build_world(level)
    compatibility = compatibility_report(world)
    state = initial_state(world)
    if max_time is None:
        min_speed = min(SPEED_TPS.values())
        max_time = min(MAX_SOLVER_SECONDS, max(4.0, (world.goal_x + 4.0) / min_speed * 2.2))
    series = schedule_to_boolean_series(schedule or [], total_time=max_time, dt=dt)
    for pressed in series:
        step_state(world, state, pressed, dt=dt)
        if state.dead or state.won:
            break
    return SimulationResult(
        success=state.won and not state.dead,
        world=world,
        final_state=state,
        timeline=boolean_series_to_schedule(series, dt),
        compatibility=compatibility,
    )


@dataclass(order=True)
class _ScoredNode:
    sort_key: tuple[float, float, int]
    state: State = field(compare=False)
    series: tuple[bool, ...] = field(compare=False)


def _node_score(world: World, state: State) -> tuple[float, float, int]:
    # heapq is min-heap, so negate desirable values.
    progress = -state.x
    stability = abs(state.vy)
    # Do not punish interaction-rich routes here; alternative paths are useful for skip detection.
    return (progress, stability, 0)


def _dedupe_key(state: State) -> tuple[object, ...]:
    signature = tuple(
        inter.object_index for inter in state.interactions if inter.kind in {"orb", "pad", "portal"}
    )
    return (
        int(state.x * 6),
        int(state.y * 6),
        int(state.vy * 4),
        int(state.mode),
        int(state.mini),
        int(state.upside_down),
        int(state.input_active),
        signature,
    )


def solve_level(
    level: Level,
    beam_width: int = 160,
    decision_hz: float = 30.0,
    max_solutions: int = 4,
    max_time: float | None = None,
) -> SolveResult:
    world = build_world(level)
    compatibility = compatibility_report(world)
    root = initial_state(world)
    if max_time is None:
        min_speed = min(SPEED_TPS.values())
        max_time = min(MAX_SOLVER_SECONDS, max(6.0, (world.goal_x + 8.0) / min_speed * 2.6))
    decision_dt = 1.0 / decision_hz
    step_count = int(math.ceil(max_time / decision_dt))

    frontier: list[_ScoredNode] = [_ScoredNode(_node_score(world, root), root, tuple())]
    best_successes: list[tuple[State, list[tuple[float, bool]]]] = []
    success_signatures: set[tuple[int, ...]] = set()
    seen_best: dict[tuple[int, int, int, int, int, int, int], float] = {}

    for _ in range(step_count):
        candidates: list[_ScoredNode] = []
        for node in frontier:
            for pressed in (False, True):
                state = node.state.copy()
                local_steps = max(1, int(round(decision_dt / SIM_DT)))
                for _sub in range(local_steps):
                    step_state(world, state, pressed, dt=SIM_DT)
                    if state.dead or state.won:
                        break
                series = node.series + (pressed,)
                if state.dead:
                    continue
                if state.won:
                    signature = tuple(inter.object_index for inter in state.interactions if inter.kind in {"orb", "pad", "portal"})
                    if signature not in success_signatures:
                        success_signatures.add(signature)
                        best_successes.append((state.copy(), boolean_series_to_schedule(list(series), decision_dt)))
                        best_successes.sort(key=lambda x: (-x[0].x, len(x[0].interactions)))
                        best_successes = best_successes[:max_solutions]
                    continue
                key = _dedupe_key(state)
                prev_best_x = seen_best.get(key)
                if prev_best_x is not None and prev_best_x >= state.x - 0.15:
                    continue
                seen_best[key] = state.x
                candidates.append(_ScoredNode(_node_score(world, state), state, series))

        if not candidates and best_successes:
            break
        if not candidates:
            frontier = []
            break
        frontier = heapq.nsmallest(beam_width, candidates)
        if len(best_successes) >= max_solutions:
            # Keep going a bit only if frontier progress is close to goal; otherwise stop.
            if frontier and frontier[0].state.x > world.goal_x * 0.9:
                break

    if best_successes:
        best_state, best_schedule = max(best_successes, key=lambda x: (x[0].x, -len(x[0].interactions)))
        return SolveResult(
            success=True,
            world=world,
            best_state=best_state,
            best_schedule=best_schedule,
            solutions=best_successes,
            compatibility=compatibility,
        )

    best_state = frontier[0].state if frontier else root
    best_schedule = boolean_series_to_schedule(list(frontier[0].series), decision_dt) if frontier else []
    return SolveResult(
        success=False,
        world=world,
        best_state=best_state,
        best_schedule=best_schedule,
        solutions=[],
        compatibility=compatibility,
    )


def summarize_skips(result: SolveResult) -> dict[str, object]:
    if len(result.solutions) < 2:
        return {
            "skip_like_alternatives": False,
            "distinct_solution_count": len(result.solutions),
            "details": [],
        }
    signatures = [tuple(i.object_index for i in s.interactions if i.kind in {"orb", "pad", "portal"}) for s, _ in result.solutions]
    unique = []
    for sig in signatures:
        if sig not in unique:
            unique.append(sig)
    details = []
    for idx, sig in enumerate(unique[:8], start=1):
        details.append({"route_index": idx, "interaction_signature": list(sig)})
    return {
        "skip_like_alternatives": len(unique) >= 2,
        "distinct_solution_count": len(unique),
        "details": details,
    }


def result_to_report_dict(result: SolveResult) -> dict[str, object]:
    best = result.best_state
    return {
        "success": result.success,
        "goal_x": result.world.goal_x,
        "best_x": best.x if best else None,
        "best_time": best.t if best else None,
        "best_interactions": [interaction.__dict__ for interaction in (best.interactions if best else ())],
        "best_schedule": [{"t": t, "pressed": p} for t, p in result.best_schedule],
        "solution_count": len(result.solutions),
        "skip_summary": summarize_skips(result),
        "compatibility": result.compatibility,
        "note": result.note,
    }


def write_solve_report(result: SolveResult, out_dir: str | Path) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = result_to_report_dict(result)
    (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines: list[str] = []
    lines.append(f"# Solver report: {result.world.level.name}")
    lines.append("")
    lines.append(f"- success: **{result.success}**")
    lines.append(f"- goal x: {result.world.goal_x:.2f}")
    if result.best_state is not None:
        lines.append(f"- best x reached: {result.best_state.x:.2f}")
        lines.append(f"- best simulated time: {result.best_state.t:.3f}s")
        lines.append(f"- interactions: {len(result.best_state.interactions)}")
    lines.append("")
    comp = result.compatibility
    lines.append("## Compatibility")
    lines.append(f"- supported objects: {comp['supported_objects']} / {comp['total_objects']} ({comp['supported_ratio']:.1%})")
    lines.append(f"- physics-relevant supported ratio: {comp['physics_relevant_supported_ratio']:.1%}")
    if comp["unsupported_gameplay_object_ids"]:
        lines.append(f"- unsupported gameplay IDs: {comp['unsupported_gameplay_object_ids']}")
    if comp["unsupported_geometry_object_ids"]:
        lines.append(f"- unsupported geometry IDs: {comp['unsupported_geometry_object_ids'][:30]}")
    lines.append("")
    lines.append("## Route summary")
    if result.solutions:
        for idx, (state, sched) in enumerate(result.solutions, start=1):
            sig = [inter.object_index for inter in state.interactions if inter.kind in {"orb", "pad", "portal"}]
            lines.append(f"- route {idx}: time={state.t:.3f}s, interactions={len(state.interactions)}, signature={sig}")
    else:
        lines.append("- no successful route found by the beam search")
    lines.append("")
    skip = summarize_skips(result)
    lines.append("## Skip / alternative path scan")
    lines.append(f"- skip-like alternatives found: **{skip['skip_like_alternatives']}**")
    lines.append(f"- distinct successful routes: {skip['distinct_solution_count']}")
    if skip["details"]:
        lines.append("```json")
        lines.append(json.dumps(skip["details"], ensure_ascii=False, indent=2))
        lines.append("```")
    lines.append("")
    lines.append("## Best input schedule")
    if result.best_schedule:
        lines.append("```json")
        lines.append(json.dumps([{"t": t, "pressed": p} for t, p in result.best_schedule], ensure_ascii=False, indent=2))
        lines.append("```")
    else:
        lines.append("- empty schedule")
    lines.append("")
    lines.append(f"> Note: {result.note}")
    (out_dir / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_dir / "report.md"
