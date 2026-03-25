from __future__ import annotations

from dataclasses import dataclass
from math import atan, degrees


@dataclass(frozen=True)
class AABB:
    x1: float
    y1: float
    x2: float
    y2: float

    def intersects(self, other: "AABB") -> bool:
        return not (
            self.x2 <= other.x1 or
            self.x1 >= other.x2 or
            self.y2 <= other.y1 or
            self.y1 >= other.y2
        )

    def moved(self, dx: float, dy: float) -> "AABB":
        return AABB(self.x1 + dx, self.y1 + dy, self.x2 + dx, self.y2 + dy)

    @property
    def width(self) -> float:
        return self.x2 - self.x1

    @property
    def height(self) -> float:
        return self.y2 - self.y1


ANGLE_45 = 45.0
ANGLE_26 = degrees(atan(0.5))


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else hi if v > hi else v
