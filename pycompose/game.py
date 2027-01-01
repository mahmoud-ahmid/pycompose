"""2D game primitives: Color, Vec2, Rect, Camera, Sprite, Scene, and GameApp."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Optional

from .native import Event, NativeEngine

RGBA = tuple[int, int, int, int]


class Color:
    BLACK: RGBA = (0, 0, 0, 255)
    WHITE: RGBA = (255, 255, 255, 255)
    RED: RGBA = (239, 68, 68, 255)
    GREEN: RGBA = (34, 197, 94, 255)
    BLUE: RGBA = (59, 130, 246, 255)
    YELLOW: RGBA = (250, 204, 21, 255)
    CYAN: RGBA = (6, 182, 212, 255)
    PURPLE: RGBA = (168, 85, 247, 255)
    DARK_BG: RGBA = (15, 23, 42, 255)
    SURFACE: RGBA = (30, 41, 59, 255)
    MUTED: RGBA = (148, 163, 184, 255)

    @staticmethod
    def hex(code: str, alpha: int = 255) -> RGBA:
        """Convert a hex color string (e.g. '#38BDF8') to an (r, g, b, a) tuple."""
        c = code.lstrip("#")
        return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha)


@dataclass
class Vec2:
    x: float = 0.0
    y: float = 0.0

    def __add__(self, other: "Vec2") -> "Vec2":
        return Vec2(self.x + other.x, self.y + other.y)

    def __sub__(self, other: "Vec2") -> "Vec2":
        return Vec2(self.x - other.x, self.y - other.y)

    def __mul__(self, scalar: float) -> "Vec2":
        return Vec2(self.x * scalar, self.y * scalar)

    def length(self) -> float:
        """Return the Euclidean length of this vector."""
        return math.hypot(self.x, self.y)

    def normalized(self) -> "Vec2":
        """Return a unit-length copy of this vector, or Vec2(0, 0) if near zero."""
        n = self.length()
        return Vec2(self.x / n, self.y / n) if n > 1e-6 else Vec2(0.0, 0.0)


@dataclass
class Rect:
    x: float
    y: float
    w: float
    h: float

    @property
    def left(self) -> float:
        return self.x

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def top(self) -> float:
        return self.y

    @property
    def bottom(self) -> float:
        return self.y + self.h

    @property
    def center(self) -> Vec2:
        return Vec2(self.x + self.w * 0.5, self.y + self.h * 0.5)

    def contains(self, px: float, py: float) -> bool:
        """Return True if point (px, py) lies inside this rectangle."""
        return self.x <= px <= self.x + self.w and self.y <= py <= self.y + self.h

    def collide(self, other: "Rect") -> bool:
        """Return True if this rectangle overlaps with other."""
        return (
            self.x < other.x + other.w
            and self.x + self.w > other.x
            and self.y < other.y + other.h
            and self.y + self.h > other.y
        )


class Camera:
    def __init__(self, x: float = 0.0, y: float = 0.0) -> None:
        self.x = x
        self.y = y
        self._shake_time = 0.0
        self._shake_mag = 0.0

    def follow(self, target_x: float, target_y: float, view_w: float, view_h: float, smooth: float = 0.12) -> None:
        """Smoothly move the camera toward centering (target_x, target_y) inside (view_w, view_h)."""
        tx = target_x - view_w * 0.5
        ty = target_y - view_h * 0.5
        self.x += (tx - self.x) * smooth
        self.y += (ty - self.y) * smooth

    def world_to_screen(self, wx: float, wy: float) -> tuple[float, float]:
        """Convert world coordinates (wx, wy) to screen coordinates."""
        return wx - self.x, wy - self.y


class Sprite:
    def __init__(
        self,
        engine: NativeEngine,
        image_path: str,
        x: float = 0.0,
        y: float = 0.0,
        scale: float = 1.0,
    ) -> None:
        self.engine = engine
        self.tex_id, tw, th = engine.load_image(image_path)
        self.x = x
        self.y = y
        self.w = tw * scale
        self.h = th * scale
        self.vx = 0.0
        self.vy = 0.0
        self.angle = 0.0
        self.flip_x = False
        self.flip_y = False

    @property
    def rect(self) -> Rect:
        return Rect(self.x, self.y, self.w, self.h)

    def update(self, dt: float) -> None:
        """Integrate sprite velocity over delta time dt (seconds)."""
        self.x += self.vx * dt
        self.y += self.vy * dt

    def draw(self, camera: Optional[Camera] = None) -> None:
        """Draw this sprite on the GPU using an optional Camera offset."""
        sx, sy = camera.world_to_screen(self.x, self.y) if camera else (self.x, self.y)
        self.engine.draw_texture(
            self.tex_id, sx, sy, self.w, self.h,
            angle_deg=self.angle
        )


class Scene:
    def on_enter(self, app: "GameApp") -> None: ...
    def on_event(self, app: "GameApp", ev: Event) -> None: ...
    def update(self, app: "GameApp", dt: float) -> None: ...
    def draw(self, app: "GameApp", eng: NativeEngine) -> None: ...


class GameApp:
    def __init__(self, title: str = "PyCompose Game", fullscreen: bool = True, bg: RGBA = Color.DARK_BG) -> None:
        self.engine = NativeEngine()
        self.title = title
        self.fullscreen = fullscreen
        self.bg = bg
        self.touches: dict[int, Vec2] = {}
        self.scene: Optional[Scene] = None
        self.camera = Camera()
        self.fps = 0.0

    def set_scene(self, scene: Scene) -> None:
        """Switch the active Scene and invoke its on_enter hook."""
        self.scene = scene
        self._scene_entered = True
        scene.on_enter(self)

    def size(self) -> tuple[int, int]:
        """Return current screen size as (width, height)."""
        return self.engine.size()

    def run(
        self,
        scene: Optional[Scene] = None,
        update: Optional[Callable[[float, list[Event]], None]] = None,
        draw: Optional[Callable[[NativeEngine], None]] = None,
    ) -> None:
        if scene is not None:
            self.scene = scene

        def _update(dt: float, evs: list[Event]) -> None:
            if dt > 1e-5:
                self.fps = self.fps * 0.9 + (1.0 / dt) * 0.1
            for ev in evs:
                if ev.type == Event.TOUCH_DOWN:
                    self.touches[ev.id] = Vec2(ev.x, ev.y)
                elif ev.type == Event.TOUCH_MOVE:
                    self.touches[ev.id] = Vec2(ev.x, ev.y)
                elif ev.type == Event.TOUCH_UP:
                    self.touches.pop(ev.id, None)
                if self.scene:
                    self.scene.on_event(self, ev)
            if self.scene:
                self.scene.update(self, dt)
            if update:
                update(dt, evs)

        def _draw(eng: NativeEngine) -> None:
            eng.clear(*self.bg)
            if self.scene:
                self.scene.draw(self, eng)
            if draw:
                draw(eng)

        self.engine.init(title=self.title, fullscreen=self.fullscreen)
        if self.scene:
            if not getattr(self, "_scene_entered", False):
                self._scene_entered = True
                self.scene.on_enter(self)
        last = self.engine.time_ms()
        running = True
        try:
            while running:
                now = self.engine.time_ms()
                dt = min((now - last) / 1000.0, 0.1)
                last = now
                evs = self.engine.poll_events()
                for ev in evs:
                    if ev.type == Event.QUIT:
                        running = False
                _update(dt, evs)
                _draw(self.engine)
                self.engine.present()
        finally:
            self.engine.quit()
