from __future__ import annotations

from tkinter import Canvas

from gdsim.constants import GameMode, MODE_NAMES, hitbox_for
from gdsim.geometry import AABB
from gdsim.physics import WorldObject

# Color helpers intentionally stay simple and dependency-free.
SOLID_FILL = "#6b7280"
SOLID_OUTLINE = "#374151"
HAZARD_FILL = "#ef4444"
HAZARD_OUTLINE = "#991b1b"
PLAYER_FILL = "#60a5fa"
PLAYER_OUTLINE = "#1d4ed8"
GOAL_FILL = "#10b981"
TEXT_FILL = "#f9fafb"
BACKGROUND = "#0f172a"
GRID = "#1e293b"
PORTAL_COLORS = {
    "gravity": "#60a5fa",
    "mode": "#a78bfa",
    "speed": "#f59e0b",
    "mini": "#22c55e",
    "teleport": "#ec4899",
}
PAD_COLORS = {
    "yellow": "#facc15",
    "pink": "#f472b6",
    "red": "#ef4444",
    "gravity": "#60a5fa",
    "spider": "#a78bfa",
}
ORB_COLORS = {
    "yellow": "#fde047",
    "pink": "#f472b6",
    "red": "#ef4444",
    "blue_gravity": "#60a5fa",
    "green_gravity": "#22c55e",
    "black_drop": "#111827",
    "green_dash": "#10b981",
    "pink_dash": "#fb7185",
    "spider": "#a78bfa",
    "teleport": "#ec4899",
}
MODE_PLAYER_COLORS = {
    GameMode.CUBE: ("#60a5fa", "#1d4ed8"),
    GameMode.SHIP: ("#f59e0b", "#b45309"),
    GameMode.BALL: ("#22c55e", "#166534"),
    GameMode.UFO: ("#fb7185", "#be123c"),
    GameMode.WAVE: ("#e879f9", "#a21caf"),
    GameMode.ROBOT: ("#f97316", "#c2410c"),
    GameMode.SPIDER: ("#a78bfa", "#6d28d9"),
    GameMode.SWING: ("#2dd4bf", "#0f766e"),
}


class WorldRenderer:
    def __init__(self, canvas: Canvas) -> None:
        self.canvas = canvas
        self.canvas.configure(background=BACKGROUND, highlightthickness=0)

    def draw(self, session) -> None:
        canvas = self.canvas
        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())
        canvas.delete("all")
        canvas.configure(background=BACKGROUND)

        state = session.state
        world = session.world
        view_height_tiles = 14.0
        view_width_tiles = max(18.0, width / max(1.0, height) * view_height_tiles)
        cam_x = max(view_width_tiles * 0.22, state.x)
        view_x1 = cam_x - view_width_tiles * 0.25
        view_x2 = view_x1 + view_width_tiles
        view_y1 = state.y - view_height_tiles * 0.45
        view_y2 = view_y1 + view_height_tiles
        scale = min(width / view_width_tiles, height / view_height_tiles)

        def sx(x: float) -> float:
            return (x - view_x1) * scale

        def sy(y: float) -> float:
            return height - (y - view_y1) * scale

        self._draw_grid(width, height, sx, sy, view_x1, view_x2, view_y1, view_y2)
        for obj in world.nearby(view_x1 - 1.0, view_x2 + 1.0):
            if obj.bbox.x2 < view_x1 - 1.0 or obj.bbox.x1 > view_x2 + 1.0:
                continue
            if obj.bbox.y2 < view_y1 - 1.0 or obj.bbox.y1 > view_y2 + 1.0:
                continue
            self._draw_object(obj, sx, sy)

        goal_x = world.goal_x
        if view_x1 <= goal_x <= view_x2:
            gx = sx(goal_x)
            canvas.create_line(gx, 0, gx, height, fill=GOAL_FILL, width=2, dash=(6, 4))
            canvas.create_text(gx + 6, 12, anchor="nw", fill=GOAL_FILL, text="goal")

        self._draw_player(session, sx, sy)
        self._draw_overlay(session, width, height)

    def _draw_grid(self, width: int, height: int, sx, sy, view_x1: float, view_x2: float, view_y1: float, view_y2: float) -> None:
        canvas = self.canvas
        gx = int(view_x1)
        while gx <= int(view_x2) + 1:
            x = sx(float(gx))
            canvas.create_line(x, 0, x, height, fill=GRID)
            gx += 1
        gy = int(view_y1)
        while gy <= int(view_y2) + 1:
            y = sy(float(gy))
            canvas.create_line(0, y, width, y, fill=GRID)
            gy += 1

    def _draw_bbox(self, bbox: AABB, sx, sy, fill: str, outline: str, width: int = 1) -> None:
        self.canvas.create_rectangle(sx(bbox.x1), sy(bbox.y2), sx(bbox.x2), sy(bbox.y1), fill=fill, outline=outline, width=width)

    def _draw_object(self, obj: WorldObject, sx, sy) -> None:
        if obj.kind == "solid":
            if obj.attrs.get("shape") == "slope":
                self._draw_slope(obj, sx, sy)
            else:
                self._draw_bbox(obj.bbox, sx, sy, SOLID_FILL, SOLID_OUTLINE)
            return
        if obj.kind == "hazard":
            self._draw_hazard(obj, sx, sy)
            return
        if obj.kind == "portal":
            color = PORTAL_COLORS.get(str(obj.attrs.get("portal_type")), "#a3e635")
            self._draw_bbox(obj.bbox, sx, sy, "", color, width=2)
            cx = sx((obj.bbox.x1 + obj.bbox.x2) / 2.0)
            cy = sy((obj.bbox.y1 + obj.bbox.y2) / 2.0)
            label = str(obj.attrs.get("mode") or obj.attrs.get("speed_key") or obj.attrs.get("portal_type", "P"))[:3]
            self.canvas.create_text(cx, cy, fill=color, text=label)
            return
        if obj.kind == "pad":
            color = PAD_COLORS.get(str(obj.attrs.get("pad_type")), "#facc15")
            self._draw_bbox(obj.bbox, sx, sy, color, color)
            return
        if obj.kind == "orb":
            color = ORB_COLORS.get(str(obj.attrs.get("orb_type")), "#fde047")
            self.canvas.create_oval(sx(obj.bbox.x1), sy(obj.bbox.y2), sx(obj.bbox.x2), sy(obj.bbox.y1), fill=color, outline="#0f172a", width=2)
            return
        if obj.kind == "startpos":
            self._draw_bbox(obj.bbox, sx, sy, "#34d399", "#10b981", width=2)

    def _draw_slope(self, obj: WorldObject, sx, sy) -> None:
        bbox = obj.bbox
        slope = obj.attrs.get("slope")
        if slope == "right_up_45":
            pts = [sx(bbox.x1), sy(bbox.y1), sx(bbox.x2), sy(bbox.y2), sx(bbox.x2), sy(bbox.y1)]
        elif slope == "left_up_45":
            pts = [sx(bbox.x1), sy(bbox.y2), sx(bbox.x2), sy(bbox.y1), sx(bbox.x1), sy(bbox.y1)]
        elif slope == "right_up_26":
            pts = [sx(bbox.x1), sy(bbox.y1), sx(bbox.x2), sy(bbox.y2), sx(bbox.x2), sy(bbox.y1)]
        else:
            pts = [sx(bbox.x1), sy(bbox.y2), sx(bbox.x2), sy(bbox.y1), sx(bbox.x1), sy(bbox.y1)]
        self.canvas.create_polygon(pts, fill=SOLID_FILL, outline=SOLID_OUTLINE)

    def _draw_hazard(self, obj: WorldObject, sx, sy) -> None:
        bbox = obj.bbox
        if obj.attrs.get("shape") == "spike":
            pts = [sx((bbox.x1 + bbox.x2) / 2.0), sy(bbox.y2), sx(bbox.x2), sy(bbox.y1), sx(bbox.x1), sy(bbox.y1)]
            self.canvas.create_polygon(pts, fill=HAZARD_FILL, outline=HAZARD_OUTLINE)
        else:
            self._draw_bbox(bbox, sx, sy, HAZARD_FILL, HAZARD_OUTLINE)

    def _draw_player(self, session, sx, sy) -> None:
        state = session.state
        w, h = hitbox_for(state.mode, state.mini)
        bbox = AABB(state.x - w / 2.0, state.y - h / 2.0, state.x + w / 2.0, state.y + h / 2.0)
        fill, outline = MODE_PLAYER_COLORS.get(state.mode, (PLAYER_FILL, PLAYER_OUTLINE))
        if state.mode in {GameMode.UFO, GameMode.BALL}:
            self.canvas.create_oval(sx(bbox.x1), sy(bbox.y2), sx(bbox.x2), sy(bbox.y1), fill=fill, outline=outline, width=2)
        elif state.mode == GameMode.WAVE:
            points = [sx(bbox.x1), sy(bbox.y1), sx(bbox.x2), sy((bbox.y1 + bbox.y2) / 2.0), sx(bbox.x1), sy(bbox.y2)]
            self.canvas.create_polygon(points, fill=fill, outline=outline, width=2)
        else:
            self.canvas.create_rectangle(sx(bbox.x1), sy(bbox.y2), sx(bbox.x2), sy(bbox.y1), fill=fill, outline=outline, width=2)

    def _draw_overlay(self, session, width: int, height: int) -> None:
        state = session.state
        status = "готов"
        if session.mode == "manual":
            status = "ручная игра"
        elif session.mode == "replay":
            status = "replay маршрута"
        elif state.won:
            status = "уровень пройден"
        elif state.dead:
            status = f"поражение: {state.fail_reason or 'unknown'}"
        info = (
            f"режим: {MODE_NAMES[state.mode]} | mini={state.mini} | gravity={'up' if state.upside_down else 'down'}\n"
            f"t={state.t:.3f}s  x={state.x:.2f}  y={state.y:.2f}  vy={state.vy:.2f}\n"
            f"status: {status}"
        )
        self.canvas.create_rectangle(10, 10, min(width - 10, 440), 74, fill="#020617", outline="#334155")
        self.canvas.create_text(18, 18, anchor="nw", fill=TEXT_FILL, text=info)
