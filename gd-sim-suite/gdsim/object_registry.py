from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ObjectDef:
    object_id: int
    name: str
    kind: str
    attrs: dict[str, Any] = field(default_factory=dict)


# Hand-curated, publicly-sourced gameplay-affecting IDs and a limited set of geometry IDs.
# IDs are sourced from public documentation (GD Info Explorer / community references).
OBJECT_DEFS: dict[int, ObjectDef] = {
    # Basic geometry / hazards used by bundled sample levels.
    1: ObjectDef(1, "black gradient square", "solid", {"shape": "block", "size": (1.0, 1.0)}),
    8: ObjectDef(8, "black gradient spike", "hazard", {"shape": "spike", "size": (1.0, 1.0)}),
    9: ObjectDef(9, "pit spike", "hazard", {"shape": "block", "size": (1.0, 1.0)}),
    40: ObjectDef(40, "black gradient slab", "solid", {"shape": "block", "size": (1.0, 0.5)}),
    62: ObjectDef(62, "wavy black slab", "solid", {"shape": "block", "size": (1.0, 0.5)}),
    67: ObjectDef(67, "blue gravity pad", "pad", {"pad_type": "gravity"}),
    99: ObjectDef(99, "green size portal", "portal", {"portal_type": "mini", "mini": True}),
    101: ObjectDef(101, "pink size portal", "portal", {"portal_type": "mini", "mini": False}),
    140: ObjectDef(140, "pink jump pad", "pad", {"pad_type": "pink"}),
    144: ObjectDef(144, "invisible spike", "hazard", {"shape": "spike", "size": (1.0, 1.0)}),
    145: ObjectDef(145, "small invisible spike", "hazard", {"shape": "spike", "size": (0.5, 0.5)}),
    146: ObjectDef(146, "invisible square", "solid", {"shape": "block", "size": (1.0, 1.0)}),
    147: ObjectDef(147, "invisible slab", "solid", {"shape": "block", "size": (1.0, 0.5)}),

    # Level control.
    31: ObjectDef(31, "start position", "startpos", {}),

    # Gravity / mode / speed portals.
    10: ObjectDef(10, "blue gravity portal", "portal", {"portal_type": "gravity", "upside_down": True}),
    11: ObjectDef(11, "yellow gravity portal", "portal", {"portal_type": "gravity", "upside_down": False}),
    12: ObjectDef(12, "cube portal", "portal", {"portal_type": "mode", "mode": "cube"}),
    13: ObjectDef(13, "ship portal", "portal", {"portal_type": "mode", "mode": "ship"}),
    47: ObjectDef(47, "ball portal", "portal", {"portal_type": "mode", "mode": "ball"}),
    111: ObjectDef(111, "ufo portal", "portal", {"portal_type": "mode", "mode": "ufo"}),
    200: ObjectDef(200, "yellow slow speed portal", "portal", {"portal_type": "speed", "speed_key": 1}),
    201: ObjectDef(201, "blue normal speed portal", "portal", {"portal_type": "speed", "speed_key": 0}),
    202: ObjectDef(202, "green fast speed portal", "portal", {"portal_type": "speed", "speed_key": 2}),
    203: ObjectDef(203, "pink fast speed portal", "portal", {"portal_type": "speed", "speed_key": 3}),
    660: ObjectDef(660, "wave portal", "portal", {"portal_type": "mode", "mode": "wave"}),
    745: ObjectDef(745, "robot portal", "portal", {"portal_type": "mode", "mode": "robot"}),
    747: ObjectDef(747, "linked teleport portals", "portal", {"portal_type": "teleport"}),
    1331: ObjectDef(1331, "spider portal", "portal", {"portal_type": "mode", "mode": "spider"}),
    1334: ObjectDef(1334, "red fast speed portal", "portal", {"portal_type": "speed", "speed_key": 4}),
    1933: ObjectDef(1933, "swing portal", "portal", {"portal_type": "mode", "mode": "swing"}),

    # Pads.
    35: ObjectDef(35, "yellow jump pad", "pad", {"pad_type": "yellow"}),
    1332: ObjectDef(1332, "red jump pad", "pad", {"pad_type": "red"}),
    3005: ObjectDef(3005, "spider pad", "pad", {"pad_type": "spider"}),

    # Orbs.
    36: ObjectDef(36, "yellow jump orb", "orb", {"orb_type": "yellow"}),
    84: ObjectDef(84, "blue gravity orb", "orb", {"orb_type": "blue_gravity"}),
    141: ObjectDef(141, "pink jump orb", "orb", {"orb_type": "pink"}),
    1022: ObjectDef(1022, "green gravity orb", "orb", {"orb_type": "green_gravity"}),
    1330: ObjectDef(1330, "black drop orb", "orb", {"orb_type": "black_drop"}),
    1333: ObjectDef(1333, "red jump orb", "orb", {"orb_type": "red"}),
    1704: ObjectDef(1704, "green dash orb", "orb", {"orb_type": "green_dash"}),
    1751: ObjectDef(1751, "pink gravity dash orb", "orb", {"orb_type": "pink_dash"}),
    3004: ObjectDef(3004, "spider orb", "orb", {"orb_type": "spider"}),
    3027: ObjectDef(3027, "teleport orb", "orb", {"orb_type": "teleport"}),

    # Some triggers used for support analysis / alpha invisibility checks.
    899: ObjectDef(899, "color trigger", "trigger", {}),
    901: ObjectDef(901, "pulse trigger", "trigger", {}),
    1006: ObjectDef(1006, "move trigger", "trigger", {}),
    1007: ObjectDef(1007, "alpha trigger", "trigger", {}),
    1346: ObjectDef(1346, "rotate trigger", "trigger", {}),
    1347: ObjectDef(1347, "follow trigger", "trigger", {}),
    1932: ObjectDef(1932, "player control trigger", "trigger", {}),
}

# Curated extra geometry IDs that are interpreted as solid or slope shapes.
# These are intentionally limited; unsupported gameplay-affecting objects are surfaced in reports.
SOLID_IDS = {
    1, 40, 62, 63, 64, 65, 66, 70, 71, 72, 73, 74, 75,
    76, 77, 78, 80, 81, 82, 83, 90, 91, 92, 93, 94, 95, 96,
    116, 117, 118, 119, 120, 121, 122, 146, 147,
    160, 161, 162, 163, 164, 165, 166, 167, 168, 169,
    175, 176, 192, 207, 208, 209, 210, 211, 212, 213, 215, 219, 220,
    752, 753, 754, 755, 756, 757, 758, 759,
}

HAZARD_IDS = {
    8, 9, 39, 61, 88, 89, 98, 135, 144, 145,
    1701, 1702, 1703, 1715, 1716, 1717, 1718, 1719, 1720, 1721,
    1722, 1723, 1724, 1725, 1726, 1727, 1728, 1729, 1730, 1731,
    1732, 1733,
}

SLOPE_45_RIGHT_UP_IDS = {289, 665, 762, 1338, 1743}
SLOPE_26_RIGHT_UP_IDS = {291, 666, 763, 1339, 1744}

# Older mirrored slope IDs occasionally seen in imported data.
SLOPE_45_LEFT_UP_IDS = {299, 1745}
SLOPE_26_LEFT_UP_IDS = {301, 1746}

ALL_GAMEPLAY_IDS = {
    oid for oid, obj in OBJECT_DEFS.items() if obj.kind in {"portal", "pad", "orb", "startpos", "trigger"}
}


def get_object_def(object_id: int) -> ObjectDef | None:
    if object_id in OBJECT_DEFS:
        return OBJECT_DEFS[object_id]
    if object_id in SOLID_IDS:
        return ObjectDef(object_id, f"solid-{object_id}", "solid", {"shape": "block", "size": (1.0, 1.0)})
    if object_id in HAZARD_IDS:
        return ObjectDef(object_id, f"hazard-{object_id}", "hazard", {"shape": "spike", "size": (1.0, 1.0)})
    if object_id in SLOPE_45_RIGHT_UP_IDS:
        return ObjectDef(object_id, f"slope45ru-{object_id}", "solid", {"shape": "slope", "slope": "right_up_45"})
    if object_id in SLOPE_26_RIGHT_UP_IDS:
        return ObjectDef(object_id, f"slope26ru-{object_id}", "solid", {"shape": "slope", "slope": "right_up_26"})
    if object_id in SLOPE_45_LEFT_UP_IDS:
        return ObjectDef(object_id, f"slope45lu-{object_id}", "solid", {"shape": "slope", "slope": "left_up_45"})
    if object_id in SLOPE_26_LEFT_UP_IDS:
        return ObjectDef(object_id, f"slope26lu-{object_id}", "solid", {"shape": "slope", "slope": "left_up_26"})
    return None
