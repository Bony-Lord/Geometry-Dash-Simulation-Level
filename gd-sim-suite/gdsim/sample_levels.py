from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .constants import GameMode
from .gmd import Level, LevelObject, save_gmd


@dataclass
class LevelBuilder:
    name: str
    start_mode: GameMode = GameMode.CUBE
    start_mini: bool = False
    start_speed_key: int = 0

    def __post_init__(self) -> None:
        self.objects: list[LevelObject] = []

    def add(self, object_id: int, x: float, y: float, **props: str | int | float) -> None:
        p: dict[int, str] = {1: str(object_id)}
        for key, value in props.items():
            if isinstance(key, str) and key.isdigit():
                p[int(key)] = str(value)
        self.objects.append(LevelObject(object_id=object_id, x=x, y=y, props=p))

    def row(self, object_id: int, x_from: float, x_to: float, y: float) -> None:
        x = x_from
        while x <= x_to + 1e-9:
            self.add(object_id, x, y)
            x += 1.0

    def level(self) -> Level:
        return Level(
            name=self.name,
            objects=list(self.objects),
            start_mode=self.start_mode,
            start_mini=self.start_mini,
            start_speed_key=self.start_speed_key,
        )


def basic_cube_jump() -> Level:
    b = LevelBuilder("basic_cube_jump")
    b.row(1, 0.5, 4.5, 0.5)
    b.add(8, 6.5, 0.5)
    b.row(1, 8.5, 18.5, 0.5)
    return b.level()


def portal_mix() -> Level:
    b = LevelBuilder("portal_mix")
    b.row(1, 0.5, 6.5, 0.5)
    b.add(35, 4.5, 0.25)      # yellow pad
    b.add(202, 8.5, 1.0)      # 2x speed portal
    b.row(1, 8.5, 15.5, 0.5)
    b.add(10, 12.5, 2.0)      # invert gravity
    b.row(1, 16.5, 24.5, 4.5)
    return b.level()


def skip_route() -> Level:
    b = LevelBuilder("skip_route")
    b.row(1, 0.5, 26.5, 0.5)
    # Low route: just stay under the block.
    b.add(1, 12.5, 3.5)
    b.add(1, 13.5, 3.5)
    b.add(1, 14.5, 3.5)
    # Alternate route: hit the red orb to go over the block.
    b.add(1333, 9.5, 1.6)
    return b.level()


def wave_intro() -> Level:
    b = LevelBuilder("wave_intro")
    b.row(1, 0.5, 4.5, 0.5)
    b.add(660, 5.5, 2.0)      # wave portal
    # Ceiling/floor corridor.
    b.row(1, 6.5, 16.5, 6.5)
    b.row(1, 6.5, 16.5, -1.5)
    return b.level()


def bundled_samples() -> dict[str, Level]:
    return {
        "basic_cube_jump": basic_cube_jump(),
        "portal_mix": portal_mix(),
        "skip_route": skip_route(),
        "wave_intro": wave_intro(),
    }


def write_bundled_samples(out_dir: str | Path) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for name, level in bundled_samples().items():
        path = out / f"{name}.gmd"
        save_gmd(level, path)
        written.append(path)
    return written
