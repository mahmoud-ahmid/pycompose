"""Zero-dependency desktop 2D backend using Python's built-in Tkinter.

Enables running PyCompose 2D apps directly from VS Code on Windows, macOS,
and Linux without installing any native C libraries.
"""

from __future__ import annotations

import os
import sys
import time
from typing import Any, Callable, List, Tuple

from ..native import Event


def _rgba_to_hex(r: int, g: int, b: int) -> str:
    ri = max(0, min(255, int(r)))
    gi = max(0, min(255, int(g)))
    bi = max(0, min(255, int(b)))
    return f"#{ri:02x}{gi:02x}{bi:02x}"


def is_desktop_tk_available() -> bool:
    """Return True when Tkinter is installed and a desktop display is present."""
    if sys.platform.startswith("linux") and not (
        os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    ):
        return False
    try:
        import tkinter  # noqa: F401
        return True
    except Exception:
        return False


class DesktopTkEngine:
    """Tkinter-backed implementation of PyCompose's 2D engine API."""

    def __init__(self) -> None:
        self._root = None
        self._canvas = None
        self._w = 540
        self._h = 960
        self._color = "#ffffff"
        self._events: List[Event] = []
        self._running = False
        self._t0 = time.monotonic()

    def init(
        self,
        title: str = "PyCompose",
        width: int = 540,
        height: int = 960,
        fullscreen: bool = False,
    ) -> None:
        import tkinter as tk

        self._w = int(width)
        self._h = int(height)
        self._root = tk.Tk()
        self._root.title(title)
        if fullscreen:
            self._root.attributes("-fullscreen", True)
        self._root.geometry(f"{self._w}x{self._h}")
        self._root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._canvas = tk.Canvas(
            self._root, width=self._w, height=self._h, highlightthickness=0, bg="#0b1120"
        )
        self._canvas.pack(fill="both", expand=True)
        self._canvas.bind("<ButtonPress-1>", self._on_down)
        self._canvas.bind("<ButtonRelease-1>", self._on_up)
        self._canvas.bind("<B1-Motion>", self._on_move)
        self._canvas.bind("<Configure>", self._on_resize)
        self._running = True

    def _on_close(self) -> None:
        self._events.append(Event(type=Event.QUIT, id=0, x=0.0, y=0.0))
        self._running = False

    def _on_down(self, ev: Any) -> None:
        self._events.append(Event(type=Event.TOUCH_DOWN, id=1, x=float(ev.x), y=float(ev.y)))

    def _on_up(self, ev: Any) -> None:
        self._events.append(Event(type=Event.TOUCH_UP, id=1, x=float(ev.x), y=float(ev.y)))

    def _on_move(self, ev: Any) -> None:
        self._events.append(Event(type=Event.TOUCH_MOVE, id=1, x=float(ev.x), y=float(ev.y)))

    def _on_resize(self, ev: Any) -> None:
        self._w = max(1, int(ev.width))
        self._h = max(1, int(ev.height))
        self._events.append(Event(type=Event.RESIZE, id=0, x=float(self._w), y=float(self._h)))

    def quit(self) -> None:
        self._running = False
        if self._root is not None:
            try:
                self._root.destroy()
            except Exception:
                pass
            self._root = None

    def size(self) -> Tuple[int, int]:
        return (self._w, self._h)

    def time_ms(self) -> int:
        return int((time.monotonic() - self._t0) * 1000.0)

    def last_error(self) -> str:
        return ""

    def set_orientation(self, mode: int) -> None:
        pass

    def poll_events(self) -> List[Event]:
        if self._root is not None:
            try:
                self._root.update_idletasks()
            except Exception:
                self._events.append(Event(type=Event.QUIT, id=0, x=0.0, y=0.0))
                self._running = False
        evs, self._events = self._events, []
        return evs

    def clear(self, r: int, g: int, b: int, a: int = 255) -> None:
        if self._canvas is not None:
            self._canvas.delete("all")
            self._canvas.configure(bg=_rgba_to_hex(r, g, b))

    def color(self, r: int, g: int, b: int, a: int = 255) -> None:
        self._color = _rgba_to_hex(r, g, b)

    def fill_rect(self, x: float, y: float, w: float, h: float) -> None:
        if self._canvas is not None:
            self._canvas.create_rectangle(x, y, x + w, y + h, fill=self._color, outline="")

    def draw_rect(self, x: float, y: float, w: float, h: float, t: float = 1.0) -> None:
        if self._canvas is not None:
            self._canvas.create_rectangle(
                x, y, x + w, y + h, fill="", outline=self._color, width=max(1.0, t)
            )

    def fill_circle(self, cx: float, cy: float, radius: float) -> None:
        if self._canvas is not None:
            self._canvas.create_oval(
                cx - radius, cy - radius, cx + radius, cy + radius,
                fill=self._color, outline=""
            )

    def line(self, x1: float, y1: float, x2: float, y2: float, thickness: float = 1.0) -> None:
        if self._canvas is not None:
            self._canvas.create_line(
                x1, y1, x2, y2, fill=self._color, width=max(1.0, thickness), capstyle="round"
            )

    def fill_triangle(
        self, x1: float, y1: float, x2: float, y2: float, x3: float, y3: float
    ) -> None:
        if self._canvas is not None:
            self._canvas.create_polygon(x1, y1, x2, y2, x3, y3, fill=self._color, outline="")

    def fill_round_rect(
        self, x: float, y: float, w: float, h: float, radius: float
    ) -> None:
        if self._canvas is None:
            return
        r = max(0.0, min(radius, w * 0.5, h * 0.5))
        pts = [
            x + r, y, x + w - r, y, x + w, y, x + w, y + r,
            x + w, y + h - r, x + w, y + h, x + w - r, y + h,
            x + r, y + h, x, y + h, x, y + h - r, x, y + r, x, y,
        ]
        self._canvas.create_polygon(pts, smooth=True, fill=self._color, outline="")

    def draw_text(self, text: str, x: float, y: float, size_px: float = 24.0) -> None:
        if self._canvas is not None:
            pt = max(8, int(size_px * 0.65))
            self._canvas.create_text(
                x, y, text=text, fill=self._color, anchor="nw", font=("Helvetica", pt)
            )

    def present(self) -> None:
        if self._root is not None:
            try:
                self._root.update_idletasks()
                self._root.update()
            except Exception:
                self._running = False

    def run(
        self,
        update: Callable[[float, List[Event]], None],
        draw: Callable[[Any], None],
        title: str = "PyCompose",
        fullscreen: bool = False,
    ) -> None:
        self.init(title=title, fullscreen=fullscreen)
        last = self.time_ms()
        try:
            while self._running:
                now = self.time_ms()
                dt = min((now - last) / 1000.0, 0.05)
                last = now
                evs = self.poll_events()
                if any(e.type == Event.QUIT for e in evs):
                    break
                update(dt, evs)
                draw(self)
                self.present()
                time.sleep(0.016)
        finally:
            self.quit()
