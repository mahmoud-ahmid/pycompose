"""Unified runtime backend contract for PyCompose.

Allows the exact same PyCompose code to run inside PyStudio (Android GPU),
VS Code / desktop IDEs (OpenGL or Tkinter), browser LiveView, or headless CI.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, List, Optional, Protocol, Tuple

from ..native import Event


@dataclass(frozen=True)
class BackendInfo:
    name: str
    description: str
    available: bool
    supports_3d: bool = False
    supports_audio: bool = False


class RenderBackend(Protocol):
    """Protocol implemented by every PyCompose runtime engine backend."""

    def init(
        self,
        title: str = "PyCompose",
        width: int = 720,
        height: int = 1280,
        fullscreen: bool = False,
    ) -> None: ...

    def quit(self) -> None: ...
    def size(self) -> Tuple[int, int]: ...
    def time_ms(self) -> int: ...
    def present(self) -> None: ...
    def poll_events(self) -> List[Event]: ...

    # 2D drawing (0..255 integer RGBA)
    def clear(self, r: int, g: int, b: int, a: int = 255) -> None: ...
    def color(self, r: int, g: int, b: int, a: int = 255) -> None: ...
    def fill_rect(self, x: float, y: float, w: float, h: float) -> None: ...
    def draw_rect(self, x: float, y: float, w: float, h: float, t: float = 1.0) -> None: ...
    def fill_circle(self, cx: float, cy: float, radius: float) -> None: ...
    def line(self, x1: float, y1: float, x2: float, y2: float, thickness: float = 1.0) -> None: ...
    def fill_triangle(
        self, x1: float, y1: float, x2: float, y2: float, x3: float, y3: float
    ) -> None: ...
    def fill_round_rect(
        self, x: float, y: float, w: float, h: float, radius: float
    ) -> None: ...
    def draw_text(self, text: str, x: float, y: float, size_px: float = 24.0) -> None: ...

    def run(
        self,
        update: Callable[[float, List[Event]], None],
        draw: Callable[[Any], None],
        title: str = "PyCompose",
        fullscreen: bool = False,
    ) -> None: ...
