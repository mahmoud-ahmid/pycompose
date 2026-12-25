from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

try:
    import _pycompose as _cext  # Fast native CPython C extension (works without _ctypes!)
except ImportError:
    _cext = None


@dataclass(frozen=True)
class Event:
    type: int
    id: int
    x: float
    y: float
    dx: float = 0.0
    dy: float = 0.0

    NONE = 0
    QUIT = 1
    TOUCH_DOWN = 2
    TOUCH_UP = 3
    TOUCH_MOVE = 4
    KEY_DOWN = 5
    KEY_UP = 6
    RESIZE = 7


class NativeEngine:
    def __init__(self, lib_path: Optional[str] = None) -> None:
        if _cext is not None:
            self.backend = "c-ext"
            self.lib_path = getattr(_cext, "__file__", "_pycompose (native C)")
            self._c = _cext
        else:
            import ctypes
            import os
            from pathlib import Path

            class _CEvent(ctypes.Structure):
                _fields_ = [
                    ("type", ctypes.c_int32),
                    ("id", ctypes.c_int32),
                    ("x", ctypes.c_float),
                    ("y", ctypes.c_float),
                    ("dx", ctypes.c_float),
                    ("dy", ctypes.c_float),
                ]

            env_dir = os.environ.get("PYCOMPOSE_NATIVE_DIR") or os.environ.get("PYSTUDIO_NATIVE_DIR")
            candidates = []
            if env_dir:
                candidates.append(Path(env_dir) / "libpycompose_native.so")
            here = Path(__file__).resolve().parent
            candidates.extend([here / "libpycompose_native.so", here / "libs" / "arm64-v8a" / "libpycompose_native.so"])
            resolved = next((str(p) for p in candidates if p.is_file()), "libpycompose_native.so")

            L = ctypes.CDLL(resolved)
            L.pc_init.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
            L.pc_init.restype = ctypes.c_int
            L.pc_get_size.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int)]
            L.pc_get_time_ms.restype = ctypes.c_double
            L.pc_clear.argtypes = [ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8]
            L.pc_set_draw_color.argtypes = [ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8]
            L.pc_fill_rect.argtypes = [ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float]
            L.pc_draw_rect.argtypes = [ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float]
            L.pc_draw_line.argtypes = [ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float]
            L.pc_fill_circle.argtypes = [ctypes.c_float, ctypes.c_float, ctypes.c_float]
            L.pc_load_texture.argtypes = [ctypes.c_char_p, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int)]
            L.pc_load_texture.restype = ctypes.c_int
            L.pc_free_texture.argtypes = [ctypes.c_int]
            L.pc_draw_texture.argtypes = [ctypes.c_int, ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_int, ctypes.c_int]
            L.pc_load_font.argtypes = [ctypes.c_char_p, ctypes.c_int]
            L.pc_load_font.restype = ctypes.c_int
            L.pc_draw_text.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_float, ctypes.c_float, ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8]
            L.pc_draw_text.restype = ctypes.c_int
            L.pc_load_sound.argtypes = [ctypes.c_char_p]
            L.pc_load_sound.restype = ctypes.c_int
            L.pc_play_sound.argtypes = [ctypes.c_int, ctypes.c_int]
            L.pc_poll_event.argtypes = [ctypes.POINTER(_CEvent)]
            L.pc_poll_event.restype = ctypes.c_int
            L.pc_last_error.restype = ctypes.c_char_p

            self.backend = "ctypes"
            self.lib_path = resolved
            self._lib = L
            self._CEvent = _CEvent
            self._c = None

    def last_error(self) -> str:
        if self._c:
            return self._c.last_error()
        raw = self._lib.pc_last_error()
        return raw.decode("utf-8", errors="replace") if raw else ""

    def init(self, title: str = "PyCompose", width: int = 720, height: int = 1280, fullscreen: bool = True) -> None:
        if self._c:
            self._c.init(title, width, height, 1 if fullscreen else 0)
            return
        rc = self._lib.pc_init(title.encode("utf-8"), width, height, 1 if fullscreen else 0)
        if rc != 0:
            raise RuntimeError(f"pc_init failed ({rc}): {self.last_error()}")

    def quit(self) -> None:
        if self._c:
            self._c.quit()
        else:
            self._lib.pc_quit()

    def size(self) -> tuple[int, int]:
        if self._c:
            return self._c.size()
        import ctypes
        w, h = ctypes.c_int(0), ctypes.c_int(0)
        self._lib.pc_get_size(ctypes.byref(w), ctypes.byref(h))
        return w.value, h.value

    def time_ms(self) -> float:
        return float(self._c.time_ms() if self._c else self._lib.pc_get_time_ms())

    def clear(self, r: int, g: int, b: int, a: int = 255) -> None:
        (self._c.clear if self._c else self._lib.pc_clear)(r, g, b, a)

    def present(self) -> None:
        (self._c.present if self._c else self._lib.pc_present)()

    def color(self, r: int, g: int, b: int, a: int = 255) -> None:
        (self._c.color if self._c else self._lib.pc_set_draw_color)(r, g, b, a)

    def fill_rect(self, x: float, y: float, w: float, h: float) -> None:
        (self._c.fill_rect if self._c else self._lib.pc_fill_rect)(x, y, w, h)

    def draw_rect(self, x: float, y: float, w: float, h: float) -> None:
        (self._c.draw_rect if self._c else self._lib.pc_draw_rect)(x, y, w, h)

    def line(self, x1: float, y1: float, x2: float, y2: float) -> None:
        (self._c.line if self._c else self._lib.pc_draw_line)(x1, y1, x2, y2)

    def fill_circle(self, cx: float, cy: float, radius: float) -> None:
        (self._c.fill_circle if self._c else self._lib.pc_fill_circle)(cx, cy, radius)

    def load_texture(self, path: str) -> tuple[int, int, int]:
        if self._c:
            return self._c.load_texture(path)
        import ctypes
        w, h = ctypes.c_int(0), ctypes.c_int(0)
        tid = self._lib.pc_load_texture(path.encode("utf-8"), ctypes.byref(w), ctypes.byref(h))
        if tid < 0:
            raise RuntimeError(f"load_texture failed ({tid}): {self.last_error()}")
        return tid, w.value, h.value

    def draw_texture(self, tid: int, x: float, y: float, w: float = 0, h: float = 0, angle: float = 0, flip_x: bool = False, flip_y: bool = False) -> None:
        (self._c.draw_texture if self._c else self._lib.pc_draw_texture)(tid, x, y, w, h, angle, int(flip_x), int(flip_y))

    def load_font(self, path: str, pt_size: int = 28) -> int:
        if self._c:
            return self._c.load_font(path, pt_size)
        fid = self._lib.pc_load_font(path.encode("utf-8"), pt_size)
        if fid < 0:
            raise RuntimeError(f"load_font failed ({fid}): {self.last_error()}")
        return fid

    def draw_text(self, fid: int, text: str, x: float, y: float, rgba: tuple[int, int, int, int] = (255, 255, 255, 255)) -> None:
        r, g, b, a = rgba
        if self._c:
            self._c.draw_text(fid, text, x, y, r, g, b, a)
        else:
            self._lib.pc_draw_text(fid, text.encode("utf-8"), x, y, r, g, b, a)

    def load_sound(self, path: str) -> int:
        if self._c:
            return self._c.load_sound(path)
        sid = self._lib.pc_load_sound(path.encode("utf-8"))
        if sid < 0:
            raise RuntimeError(f"load_sound failed ({sid}): {self.last_error()}")
        return sid

    def play_sound(self, sid: int, loops: int = 0) -> None:
        (self._c.play_sound if self._c else self._lib.pc_play_sound)(sid, loops)

    def poll_events(self) -> list[Event]:
        if self._c:
            return [Event(*t) for t in self._c.poll_events()]
        import ctypes
        events: list[Event] = []
        cev = self._CEvent()
        while self._lib.pc_poll_event(ctypes.byref(cev)):
            events.append(Event(cev.type, cev.id, cev.x, cev.y, cev.dx, cev.dy))
        return events

    def run(
        self,
        update: Callable[[float, list[Event]], None],
        draw: Callable[["NativeEngine"], None],
        title: str = "PyCompose",
        fullscreen: bool = True,
    ) -> None:
        self.init(title=title, fullscreen=fullscreen)
        last = self.time_ms()
        running = True
        try:
            while running:
                now = self.time_ms()
                dt = min((now - last) / 1000.0, 0.1)
                last = now
                evs = self.poll_events()
                for ev in evs:
                    if ev.type == Event.QUIT:
                        running = False
                update(dt, evs)
                draw(self)
                self.present()
        finally:
            self.quit()
