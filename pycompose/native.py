from __future__ import annotations

import os
import socket
import struct
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional



PROTOCOL_VERSION = 1
MAX_PRESENT_EVENTS = 10_000
DEFAULT_SOCKET_TIMEOUT = 5.0


def safe_utf8_bytes(text: str, max_bytes: int = 1024) -> bytes:
    """Encode text as UTF-8 and truncate safely on a character boundary."""
    raw = str(text).encode("utf-8")
    if len(raw) <= max_bytes:
        return raw
    return raw[:max_bytes].decode("utf-8", errors="ignore").encode("utf-8")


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
    """Connects Python to any Android ANativeWindow GLSL 2D/3D GPU host server."""

    def __init__(self, lib_path: Optional[str] = None) -> None:
        self.backend = "android-glsl-gpu-v4"
        self.lib_path = "ANativeWindow + OpenGL ES 2.0 2D/3D (libpycompose_gpu.so)"
        self._sock: Optional[socket.socket] = None
        self._buf = bytearray()
        self._w = 1080
        self._h = 2179
        self._cr, self._cg, self._cb, self._ca = 1.0, 1.0, 1.0, 1.0
        self._events: list[Event] = []
        self._t0 = time.perf_counter()
        self._next_tex = 1
        self._next_mesh = 1
        self._next_sound = 1

    def _info_path(self) -> Path:
        explicit = os.environ.get("PYCOMPOSE_SOCKET_INFO")
        if explicit:
            return explicit
        base = (
            os.environ.get("PYCOMPOSE_HOST_DIR")
            or os.environ.get("PYSTUDIO_ENV_DIR")
            or os.path.abspath(os.path.join(os.environ.get("PYTHONHOME", os.getcwd()), ".."))
        )
        return Path(base) / "pycompose_gpu.info"

    def init(self, title: str = "PyCompose", width: int = 1080, height: int = 2179, fullscreen: bool = True) -> None:
        """Open the GPU surface and connect to PyStudio. Args: title, width, height, fullscreen. Returns: None."""
        if self._sock is not None:
            return

        info_file = self._info_path()
        try:
            if info_file.is_file():
                info_file.unlink()
        except OSError:
            pass

        try:
            import pystudio_device as dev
            dev.sdl_open(title)
        except Exception:
            pass

        port = 0
        sock = None
        last_err = "no attempt"
        deadline = time.time() + 10.0
        while time.time() < deadline:
            try:
                if info_file.is_file():
                    parts = info_file.read_text(encoding="utf-8").strip().split(",")
                    if len(parts) == 3:
                        p_num = int(parts[0])
                        self._w = int(parts[1])
                        self._h = int(parts[2])
                        if p_num > 0:
                            port = p_num
            except Exception:
                pass

            if port > 0:
                for fam, addr in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
                    try:
                        s = socket.socket(fam, socket.SOCK_STREAM)
                        s.settimeout(0.5)
                        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                        s.connect((addr, port))
                        s.settimeout(DEFAULT_SOCKET_TIMEOUT)
                        sock = s
                        break
                    except OSError as e:
                        last_err = f"{addr}:{port} -> {type(e).__name__}: {e}"
                        try:
                            s.close()
                        except Exception:
                            pass
                if sock is not None:
                    break
            time.sleep(0.06)

        if port <= 0:
            raise RuntimeError("GPU surface server did not start in time.")
        if sock is None:
            raise RuntimeError(f"Could not connect to PyCompose GPU surface on port {port} ({last_err})")
        self._sock = sock
        self._buf.clear()

    def quit(self) -> None:
        """Close the GPU surface connection and release the socket. Takes no arguments."""
        if self._sock is not None:
            try:
                self._sock.sendall(b"\x05")
            except OSError:
                pass
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None

    def size(self) -> tuple[int, int]:
        """Return current surface dimensions as (width, height). Takes no arguments."""
        return self._w, self._h

    def time_ms(self) -> float:
        """Return elapsed monotonic time in milliseconds since engine creation. Takes no arguments."""
        return (time.perf_counter() - self._t0) * 1000.0

    # --- 2D Primitives ---
    def clear(self, r: int, g: int, b: int, a: int = 255) -> None:
        """Clear the screen with RGBA color (0-255). Args: r, g, b, a=255."""
        self._buf.extend(struct.pack("!B4f", 1, r / 255.0, g / 255.0, b / 255.0, a / 255.0))

    def color(self, r: int, g: int, b: int, a: int = 255) -> None:
        """Set the active RGBA draw color (0-255). Args: r, g, b, a=255."""
        self._cr, self._cg, self._cb, self._ca = r / 255.0, g / 255.0, b / 255.0, a / 255.0

    def fill_rect(self, x: float, y: float, w: float, h: float) -> None:
        """Draw a filled rectangle using the current color. Args: x, y, w, h."""
        self._buf.extend(struct.pack("!B8f", 2, x, y, w, h, self._cr, self._cg, self._cb, self._ca))

    def draw_rect(self, x: float, y: float, w: float, h: float, t: float = 3.0) -> None:
        """Draw a rectangle outline with stroke thickness t. Args: x, y, w, h, t=3.0."""
        self.fill_rect(x, y, w, t)
        self.fill_rect(x, y + h - t, w, t)
        self.fill_rect(x, y, t, h)
        self.fill_rect(x + w - t, y, t, h)

    def fill_circle(self, cx: float, cy: float, radius: float) -> None:
        """Draw a filled circle centered at (cx, cy). Args: cx, cy, radius."""
        self._buf.extend(struct.pack("!B7f", 3, cx, cy, radius, self._cr, self._cg, self._cb, self._ca))

    def line(self, x1: float, y1: float, x2: float, y2: float, thickness: float = 3.0) -> None:
        """Draw a line segment between (x1, y1) and (x2, y2). Args: x1, y1, x2, y2, thickness=3.0."""
        self._buf.extend(struct.pack("!B9f", 6, x1, y1, x2, y2, thickness, self._cr, self._cg, self._cb, self._ca))

    def fill_triangle(self, x1: float, y1: float, x2: float, y2: float, x3: float, y3: float) -> None:
        """Draw a filled triangle from three vertices (x1, y1), (x2, y2), (x3, y3)."""
        self._buf.extend(struct.pack("!B10f", 7, x1, y1, x2, y2, x3, y3, self._cr, self._cg, self._cb, self._ca))

    def fill_round_rect(self, x: float, y: float, w: float, h: float, radius: float = 16.0) -> None:
        """Draw a filled rounded rectangle. Args: x, y, w, h, radius=16.0."""
        self._buf.extend(struct.pack("!B9f", 8, x, y, w, h, radius, self._cr, self._cg, self._cb, self._ca))

    # --- Textures / Sprites (RGBA) ---
    def load_texture(self, rgba_bytes: bytes, w: int, h: int) -> int:
        """Upload raw RGBA pixel bytes to the GPU and return its texture ID (int)."""
        iw, ih = int(w), int(h)
        if iw <= 0 or ih <= 0:
            raise ValueError(f"Texture dimensions must be positive, got {iw}x{ih}")
        expected = iw * ih * 4
        if len(rgba_bytes) != expected:
            raise ValueError(f"RGBA buffer mismatch: got {len(rgba_bytes)} bytes, expected {expected} ({iw}x{ih}x4)")
        tid = self._next_tex
        self._next_tex += 1
        self._buf.extend(struct.pack("!B3i", 9, tid, iw, ih))
        self._buf.extend(rgba_bytes)
        return tid

    def load_image(self, path: str) -> tuple[int, int, int]:
        """Load an image file (via Pillow) onto the GPU. Returns (tex_id, width, height)."""
        from PIL import Image
        im = Image.open(path).convert("RGBA")
        w, h = im.size
        tid = self.load_texture(im.tobytes(), w, h)
        return tid, w, h

    def draw_texture(self, tex_id: int, x: float, y: float, w: float, h: float, angle_deg: float = 0.0, alpha: float = 1.0) -> None:
        """Draw a 2D GPU texture. Args: tex_id, x, y, w, h, angle_deg=0.0, alpha=1.0."""
        self._buf.extend(struct.pack("!Bi6f", 10, int(tex_id), x, y, w, h, angle_deg, alpha))

    def delete_texture(self, tex_id: int) -> None:
        """Delete a texture from GPU memory by its tex_id."""
        self._buf.extend(struct.pack("!Bi", 11, int(tex_id)))

    # --- Text (UTF-8 + Arabic RTL cached on GPU) ---
    def draw_text(self, text: str, x: float, y: float, size_px: float = 40.0) -> None:
        """Draw UTF-8 text (Arabic RTL supported) at (x, y). Args: text, x, y, size_px=40.0."""
        raw = safe_utf8_bytes(text, 4096)
        self._buf.extend(struct.pack("!B7fi", 12, x, y, size_px, self._cr, self._cg, self._cb, self._ca, len(raw)))
        self._buf.extend(raw)

    # --- Real Lit 3D (depth buffer + perspective camera + directional lighting) ---
    def begin_3d(self, fov_deg: float, cam_x: float, cam_y: float, cam_z: float, tx: float = 0.0, ty: float = 0.0, tz: float = 0.0) -> None:
        """Enter 3D rendering mode with perspective camera at (cam_x, cam_y, cam_z) looking at (tx, ty, tz)."""
        self._buf.extend(struct.pack("!B7f", 13, fov_deg, cam_x, cam_y, cam_z, tx, ty, tz))

    def draw_box_3d(
        self,
        x: float, y: float, z: float,
        sx: float = 1.0, sy: float = 1.0, sz: float = 1.0,
        rx: float = 0.0, ry: float = 0.0, rz: float = 0.0,
    ) -> None:
        self._buf.extend(struct.pack("!B13f", 14, x, y, z, sx, sy, sz, rx, ry, rz, self._cr, self._cg, self._cb, self._ca))

    def end_3d(self) -> None:
        """Exit 3D rendering mode and return to 2D drawing. Takes no arguments."""
        self._buf.append(15)

    # --- v3.0: Tiled Textures, Distance Fog, VBO Meshes, Orientation ---
    def load_texture_repeat(self, rgba_bytes: bytes, w: int, h: int) -> int:
        iw, ih = int(w), int(h)
        if iw <= 0 or ih <= 0:
            raise ValueError(f"Texture dimensions must be positive, got {iw}x{ih}")
        expected = iw * ih * 4
        if len(rgba_bytes) != expected:
            raise ValueError(f"RGBA buffer mismatch: got {len(rgba_bytes)} bytes, expected {expected} ({iw}x{ih}x4)")
        tid = self._next_tex
        self._next_tex += 1
        self._buf.extend(struct.pack("!B3i", 21, tid, iw, ih))
        self._buf.extend(rgba_bytes)
        return tid

    def load_image_repeat(self, path: str) -> tuple[int, int, int]:
        from PIL import Image
        im = Image.open(path).convert("RGBA")
        w, h = im.size
        tid = self.load_texture_repeat(im.tobytes(), w, h)
        return tid, w, h

    def set_fog(self, r: int, g: int, b: int, start: float, end: float) -> None:
        """Enable linear distance fog with RGB color (0-255) between start and end distances."""
        self._buf.extend(struct.pack("!B5f", 16, r / 255.0, g / 255.0, b / 255.0, float(start), float(end)))

    def disable_fog(self) -> None:
        """Disable 3D atmospheric distance fog. Takes no arguments."""
        self._buf.extend(struct.pack("!B5f", 16, 0.0, 0.0, 0.0, 0.0, 0.0))

    def upload_mesh(self, flat_floats) -> int:
        """Upload interleaved [px,py,pz, nx,ny,nz, u,v] vertices as a static GPU VBO."""
        mid = self._next_mesh
        self._next_mesh += 1
        fcount = len(flat_floats)
        self._buf.extend(struct.pack("!B2i", 17, mid, fcount))
        self._buf.extend(struct.pack(f"!{fcount}f", *flat_floats))
        return mid

    def draw_mesh(
        self,
        mesh_id: int,
        tex_id: int = 0,
        x: float = 0.0, y: float = 0.0, z: float = 0.0,
        sx: float = 1.0, sy: float = 1.0, sz: float = 1.0,
        rx: float = 0.0, ry: float = 0.0, rz: float = 0.0,
    ) -> None:
        self._buf.extend(
            struct.pack(
                "!B2i13f", 18, int(mesh_id), int(tex_id),
                x, y, z, sx, sy, sz, rx, ry, rz,
                self._cr, self._cg, self._cb, self._ca,
            )
        )

    # --- v4.0: Atmospheric Skybox, PCF Shadows, Normal Mapping, Sun Control ---
    def set_sun(self, x: float, y: float, z: float) -> None:
        """Set the 3D directional sun light vector (x, y, z)."""
        self._buf.extend(struct.pack("!B3f", 26, float(x), float(y), float(z)))

    def draw_sky(self, time_sec: float = 0.0) -> None:
        """Render the procedural atmospheric skybox with moving clouds. Args: time_sec=0.0."""
        self._buf.extend(struct.pack("!Bf", 27, float(time_sec)))

    def begin_shadow(self, cx: float, cy: float, cz: float, half_extent: float = 28.0) -> None:
        """Begin a 1024x1024 PCF shadow depth pass centered at (cx, cy, cz)."""
        self._buf.extend(struct.pack("!B4f", 28, float(cx), float(cy), float(cz), float(half_extent)))

    def end_shadow(self) -> None:
        """End the shadow depth pass and restore main framebuffer rendering. Takes no arguments."""
        self._buf.append(29)

    def draw_mesh_normal(
        self,
        mesh_id: int,
        tex_id: int = 0,
        normal_tex_id: int = 0,
        x: float = 0.0, y: float = 0.0, z: float = 0.0,
        sx: float = 1.0, sy: float = 1.0, sz: float = 1.0,
        rx: float = 0.0, ry: float = 0.0, rz: float = 0.0,
    ) -> None:
        self._buf.extend(
            struct.pack(
                "!B3i13f", 30, int(mesh_id), int(tex_id), int(normal_tex_id),
                x, y, z, sx, sy, sz, rx, ry, rz,
                self._cr, self._cg, self._cb, self._ca,
            )
        )

    def delete_mesh(self, mesh_id: int) -> None:
        """Delete an uploaded GPU mesh VBO by its mesh_id."""
        self._buf.extend(struct.pack("!Bi", 19, int(mesh_id)))

    def set_orientation(self, mode: str | int = "landscape") -> None:
        if isinstance(mode, int):
            mode = {0: "portrait", 1: "landscape", 2: "sensor"}.get(mode, "landscape")
        """mode: 'auto' | 'portrait' | 'landscape'"""
        m = {"auto": 0, "portrait": 1, "landscape": 2}.get(mode.lower(), 0)
        self._buf.extend(struct.pack("!Bi", 20, m))

    def _recv_exact(self, n: int) -> bytes:
        assert self._sock is not None
        out = bytearray()
        while len(out) < n:
            chunk = self._sock.recv(n - len(out))
            if not chunk:
                raise ConnectionError("GPU surface closed")
            out.extend(chunk)
        return bytes(out)

    def present(self) -> None:
        """Flush the current frame commands to the GPU and fetch pending touch events. Takes no arguments."""
        if self._sock is None:
            return
        self._buf.append(4)
        self._sock.sendall(self._buf)
        self._buf.clear()

        hdr = self._recv_exact(12)
        self._w, self._h, count = struct.unpack("!3i", hdr)
        if not (0 <= count <= MAX_PRESENT_EVENTS):
            raise ValueError(f"Invalid event count from GPU server: {count}")
        for _ in range(count):
            ev_raw = self._recv_exact(16)
            etype, eid, ex, ey = struct.unpack("!2i2f", ev_raw)
            self._events.append(Event(etype, eid, ex, ey))

    def poll_events(self) -> list[Event]:
        """Return and clear the list of Event objects collected since the last frame. Takes no arguments."""
        evs = self._events
        self._events = []
        return evs

    # --- Real Android SoundPool Audio (WAV / OGG / MP3) ---
    def load_sound(self, path: str) -> int:
        """Load an audio file (WAV/OGG/MP3) via Android SoundPool and return its sound_id (int)."""
        sid = self._next_sound
        self._next_sound += 1
        raw = safe_utf8_bytes(str(path), 2048)
        self._buf.extend(struct.pack("!B2i", 22, sid, len(raw)))
        self._buf.extend(raw)
        return sid

    def play_sound(self, sound_id: int, volume: float = 1.0, rate: float = 1.0, loop: int = 0) -> None:
        """Play a loaded sound. Args: sound_id, volume=1.0, rate=1.0, loop=0."""
        if sound_id <= 0:
            return
        self._buf.extend(struct.pack("!Bi2fi", 23, int(sound_id), float(volume), float(rate), int(loop)))

    def stop_sound(self, sound_id: int) -> None:
        """Stop playback of the specified sound_id."""
        if sound_id <= 0:
            return
        self._buf.extend(struct.pack("!Bi", 24, int(sound_id)))

    def unload_sound(self, sound_id: int) -> None:
        """Release a loaded sound_id from SoundPool memory."""
        if sound_id <= 0:
            return
        self._buf.extend(struct.pack("!Bi", 25, int(sound_id)))

    def last_error(self) -> str:
        return ""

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
                dt = min((now - last) / 1000.0, 0.05)
                last = now
                evs = self.poll_events()
                for ev in evs:
                    if ev.type == Event.QUIT:
                        running = False
                update(dt, evs)
                draw(self)
                self.present()
        except ConnectionError as e:
            print(f"[pycompose] Connection closed: {e}")
        finally:
            self.quit()
