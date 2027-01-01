"""Runtime backend auto-detection and factory for IDE-independent PyCompose."""

from __future__ import annotations

import os
import time
from typing import Any, Callable, List, Optional, Tuple

from ..native import Event
from .base import BackendInfo
from .desktop_gl import create_desktop_gl_engine, is_desktop_gl_available
from .desktop_tk import DesktopTkEngine, is_desktop_tk_available
from .pystudio import create_pystudio_engine, is_pystudio_available


class NullHeadlessEngine:
    """Headless no-op engine implementing the 2D PyCompose API for CI & tests."""

    def __init__(self, width: int = 720, height: int = 1280) -> None:
        self._w = int(width)
        self._h = int(height)
        self._t0 = time.monotonic()
        self.draw_calls = 0

    def init(
        self, title: str = "PyCompose", width: int = 720, height: int = 1280, fullscreen: bool = False
    ) -> None:
        self._w, self._h = int(width), int(height)

    def quit(self) -> None:
        pass

    def size(self) -> Tuple[int, int]:
        return (self._w, self._h)

    def time_ms(self) -> int:
        return int((time.monotonic() - self._t0) * 1000.0)

    def last_error(self) -> str:
        return ""

    def set_orientation(self, mode: int) -> None:
        pass

    def present(self) -> None:
        pass

    def poll_events(self) -> List[Event]:
        return []

    def clear(self, r: int, g: int, b: int, a: int = 255) -> None:
        self.draw_calls += 1

    def color(self, r: int, g: int, b: int, a: int = 255) -> None:
        self.draw_calls += 1

    def fill_rect(self, x: float, y: float, w: float, h: float) -> None:
        self.draw_calls += 1

    def draw_rect(self, x: float, y: float, w: float, h: float, t: float = 1.0) -> None:
        self.draw_calls += 1

    def fill_circle(self, cx: float, cy: float, radius: float) -> None:
        self.draw_calls += 1

    def line(self, x1: float, y1: float, x2: float, y2: float, thickness: float = 1.0) -> None:
        self.draw_calls += 1

    def fill_triangle(
        self, x1: float, y1: float, x2: float, y2: float, x3: float, y3: float
    ) -> None:
        self.draw_calls += 1

    def fill_round_rect(self, x: float, y: float, w: float, h: float, radius: float) -> None:
        self.draw_calls += 1

    def draw_text(self, text: str, x: float, y: float, size_px: float = 24.0) -> None:
        self.draw_calls += 1

    # ---- Texture, 3D & Audio No-Op Parity ----
    def load_texture(self, rgba_bytes: bytes, w: int, h: int) -> int:
        return 0

    def load_image(self, path: str) -> int:
        return 0

    def load_texture_repeat(self, rgba_bytes: bytes, w: int, h: int) -> int:
        return 0

    def load_image_repeat(self, path: str) -> int:
        return 0

    def draw_texture(
        self, tex_id: int, x: float, y: float, w: float, h: float,
        angle_deg: float = 0.0, alpha: float = 1.0,
    ) -> None:
        self.draw_calls += 1

    def delete_texture(self, tex_id: int) -> None:
        pass

    def begin_3d(
        self, fov_deg: float, cam_x: float, cam_y: float, cam_z: float,
        tx: float, ty: float, tz: float,
    ) -> None:
        self.draw_calls += 1

    def end_3d(self) -> None:
        pass

    def draw_box_3d(
        self, x: float, y: float, z: float,
        sx: float, sy: float, sz: float,
        rx: float = 0.0, ry: float = 0.0, rz: float = 0.0,
    ) -> None:
        self.draw_calls += 1

    def set_fog(self, r: int, g: int, b: int, start: float, end: float) -> None:
        pass

    def disable_fog(self) -> None:
        pass

    def upload_mesh(self, flat_floats: list) -> int:
        self.draw_calls += 1
        return 1

    def draw_mesh(
        self, mesh_id: int, tex_id: int,
        x: float, y: float, z: float,
        sx: float = 1.0, sy: float = 1.0, sz: float = 1.0,
        rx: float = 0.0, ry: float = 0.0, rz: float = 0.0,
    ) -> None:
        self.draw_calls += 1

    def draw_mesh_normal(
        self, mesh_id: int, tex_id: int, normal_tex_id: int,
        x: float, y: float, z: float,
        sx: float = 1.0, sy: float = 1.0, sz: float = 1.0,
        rx: float = 0.0, ry: float = 0.0, rz: float = 0.0,
    ) -> None:
        self.draw_calls += 1

    def delete_mesh(self, mesh_id: int) -> None:
        pass

    def set_sun(self, x: float, y: float, z: float) -> None:
        pass

    def draw_sky(self, time_sec: float) -> None:
        self.draw_calls += 1

    def begin_shadow(self, cx: float, cy: float, cz: float, half_extent: float) -> None:
        pass

    def end_shadow(self) -> None:
        pass

    def load_sound(self, path: str) -> int:
        return 0

    def play_sound(
        self, sound_id: int, volume: float = 1.0, rate: float = 1.0, loop: int = 0
    ) -> None:
        pass

    def stop_sound(self, sound_id: int) -> None:
        pass

    def unload_sound(self, sound_id: int) -> None:
        pass

    def run(
        self,
        update: Callable[[float, List[Event]], None],
        draw: Callable[[Any], None],
        title: str = "PyCompose",
        fullscreen: bool = False,
    ) -> None:
        self.init(title=title, fullscreen=fullscreen)
        update(0.016, [])
        draw(self)
        self.present()


def available_backends() -> List[BackendInfo]:
    """Return metadata and live availability for all runtime backends."""
    return [
        BackendInfo(
            name="pystudio",
            description="PyStudio Android ANativeWindow / GLSL GPU socket engine",
            available=is_pystudio_available(),
            supports_3d=True,
            supports_audio=True,
        ),
        BackendInfo(
            name="desktop_gl",
            description="Desktop GLFW + PyOpenGL backend (pip install pycompose-ui[desktop])",
            available=is_desktop_gl_available(),
            supports_3d=True,
            supports_audio=False,
        ),
        BackendInfo(
            name="desktop_tk",
            description="Zero-dependency desktop 2D backend (built-in Tkinter)",
            available=is_desktop_tk_available(),
            supports_3d=False,
            supports_audio=False,
        ),
        BackendInfo(
            name="headless",
            description="Headless CI/testing engine (no window required)",
            available=True,
            supports_3d=False,
            supports_audio=False,
        ),
    ]


def detect_runtime_backend(preferred: Optional[str] = None) -> str:
    """Resolve the best available backend name.

    Precedence: explicit argument > PYCOMPOSE_BACKEND env var > auto-detection
    (pystudio -> desktop_gl -> desktop_tk -> headless).
    """
    choice = (preferred or os.environ.get("PYCOMPOSE_BACKEND") or "").strip().lower()
    if choice:
        if (preferred or "").strip().lower() in ("android", "native"):
            return "pystudio"
        valid = {"pystudio", "android", "native", "desktop_gl", "desktop_tk", "headless"}
        if choice not in valid:
            raise ValueError(f"Unknown PyCompose backend: {choice!r}. Valid: {sorted(valid)}")
        return choice
    if is_pystudio_available():
        return "pystudio"
    if is_desktop_gl_available():
        return "desktop_gl"
    if is_desktop_tk_available():
        return "desktop_tk"
    return "headless"


def create_engine(backend: Optional[str] = None):
    """Instantiate a PyCompose runtime engine for any IDE or environment."""
    name = detect_runtime_backend(backend)
    if name == "pystudio":
        return create_pystudio_engine()
    if name == "desktop_gl":
        return create_desktop_gl_engine()
    if name == "desktop_tk":
        return DesktopTkEngine()
    return NullHeadlessEngine()
