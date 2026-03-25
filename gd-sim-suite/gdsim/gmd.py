from __future__ import annotations

import base64
import gzip
from dataclasses import dataclass, field
from pathlib import Path
import xml.etree.ElementTree as ET

from .constants import GameMode, TILE_SIZE
from .object_registry import get_object_def


@dataclass
class LevelObject:
    object_id: int
    x: float  # tiles
    y: float  # tiles
    props: dict[int, str] = field(default_factory=dict)

    @property
    def object_def(self):
        return get_object_def(self.object_id)


@dataclass
class Level:
    name: str
    objects: list[LevelObject]
    start_mode: GameMode = GameMode.CUBE
    start_mini: bool = False
    start_speed_key: int = 0
    meta: dict[str, str] = field(default_factory=dict)

    @property
    def max_x(self) -> float:
        if not self.objects:
            return 0.0
        return max(o.x for o in self.objects)

    @property
    def min_x(self) -> float:
        if not self.objects:
            return 0.0
        return min(o.x for o in self.objects)


def _b64_decode_guess(s: str) -> bytes:
    s = (s or "").strip()
    if not s:
        raise ValueError("empty k4")
    for urlsafe in (False, True):
        t = s.replace("-", "+").replace("_", "/") if urlsafe or "-" in s or "_" in s else s
        t += "=" * ((4 - (len(t) % 4)) % 4)
        try:
            return base64.b64decode(t)
        except Exception:
            continue
    raise ValueError("failed to base64 decode k4")


def _b64_encode_urlsafe(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def parse_level_string(level_string: str, name: str = "(unnamed)", meta: dict[str, str] | None = None) -> Level:
    parts = level_string.split(";")
    if not parts:
        return Level(name=name, objects=[], meta=meta or {})

    start_part = parts[0]
    start_kv: dict[str, str] = {}
    if start_part.strip():
        a = start_part.split(",")
        for i in range(0, len(a) - 1, 2):
            start_kv[a[i]] = a[i + 1]

    objects: list[LevelObject] = []
    for raw in parts[1:]:
        raw = raw.strip()
        if not raw:
            continue
        items = raw.split(",")
        props: dict[int, str] = {}
        for i in range(0, len(items) - 1, 2):
            try:
                key = int(items[i])
            except Exception:
                continue
            props[key] = items[i + 1]
        if 1 not in props:
            continue
        try:
            object_id = int(props[1])
            x = float(props.get(2, "0")) / TILE_SIZE
            y = float(props.get(3, "0")) / TILE_SIZE
        except Exception:
            continue
        objects.append(LevelObject(object_id=object_id, x=x, y=y, props=props))

    try:
        start_mode = GameMode(int(start_kv.get("kA2", "0")))
    except Exception:
        start_mode = GameMode.CUBE
    start_mini = start_kv.get("kA3", "0") in {"1", "true", "True"}
    try:
        start_speed = int(start_kv.get("kA4", "0"))
    except Exception:
        start_speed = 0

    return Level(
        name=name,
        objects=objects,
        start_mode=start_mode,
        start_mini=start_mini,
        start_speed_key=start_speed,
        meta=meta or {},
    )


def build_level_string(level: Level) -> str:
    start_pairs = [
        "kA2", str(int(level.start_mode)),
        "kA3", "1" if level.start_mini else "0",
        "kA4", str(level.start_speed_key),
    ]
    head = ",".join(start_pairs)
    body: list[str] = []
    for obj in level.objects:
        props = dict(obj.props)
        props[1] = str(obj.object_id)
        props[2] = _format_num(obj.x * TILE_SIZE)
        props[3] = _format_num(obj.y * TILE_SIZE)
        items: list[str] = []
        for key in sorted(props.keys()):
            items.extend([str(key), str(props[key])])
        body.append(",".join(items))
    return head + ";" + ";".join(body) + (";" if body else "")


def _format_num(value: float) -> str:
    iv = int(round(value))
    if abs(value - iv) < 1e-9:
        return str(iv)
    return f"{value:.6f}".rstrip("0").rstrip(".")


def load_gmd(path: str | Path) -> Level:
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="ignore")
    root = ET.fromstring(text)
    d = root.find("dict")
    if d is None:
        raise ValueError("plist missing <dict>")
    items = list(d)
    kv: dict[str, str] = {}
    for i in range(0, len(items), 2):
        key = items[i].text or ""
        value = items[i + 1].text or ""
        kv[key] = value
    raw = _b64_decode_guess(kv.get("k4", ""))
    try:
        level_string = gzip.decompress(raw).decode("utf-8", errors="ignore")
    except Exception:
        # Some community files use zlib headers or plain text; fall back conservatively.
        try:
            level_string = raw.decode("utf-8", errors="ignore")
        except Exception as exc:  # pragma: no cover - defensive
            raise ValueError(f"failed to decode level string: {exc}") from exc
    name = kv.get("k2", path.stem)
    return parse_level_string(level_string, name=name, meta=kv)


def save_gmd(level: Level, path: str | Path) -> Path:
    path = Path(path)
    level_string = build_level_string(level)
    encoded = _b64_encode_urlsafe(gzip.compress(level_string.encode("utf-8")))

    meta = {
        "kCEK": "4",
        "k2": level.name,
        "k4": encoded,
        "k48": str(len(level.objects)),
    }
    meta.update({k: v for k, v in level.meta.items() if k not in meta})

    plist = ET.Element("plist", version="1.0")
    d = ET.SubElement(plist, "dict")
    for key, value in meta.items():
        k = ET.SubElement(d, "key")
        k.text = key
        v = ET.SubElement(d, "string")
        v.text = value

    xml = ET.tostring(plist, encoding="utf-8")
    header = b'<?xml version="1.0" encoding="UTF-8"?>\n' \
             b'<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
    path.write_bytes(header + xml)
    return path
