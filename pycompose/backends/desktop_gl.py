"""Real GLFW + PyOpenGL desktop 2D/3D backend for PyCompose.

Install optional dependencies with:
    pip install "pycompose-ui[desktop]"

Targets OpenGL 2.1 compatibility profile (macOS Core Profile requires future shader pass).
Supports:
- Window lifecycle & HiDPI-safe viewport via GLFW
- Mouse & window close mapped to PyCompose Event (TOUCH_DOWN/MOVE/UP, QUIT)
- 2D drawing using 0..255 integer RGBA (rect, outline, circle, line, triangle, round_rect)
- 3D rendering (begin_3d, end_3d, draw_box_3d, upload_mesh, draw_mesh, set_fog, set_sun)
- Graceful fallback error when optional desktop dependencies are absent
"""

from __future__ import annotations

import importlib.util
import math
import time
import warnings
from typing import Any, Callable, Dict, List, Optional, Tuple

from ..native import Event


def is_desktop_gl_available() -> bool:
    """Return True when both glfw and PyOpenGL are installed."""
    return (
        importlib.util.find_spec("glfw") is not None
        and importlib.util.find_spec("OpenGL") is not None
    )


def _norm_color(r: int, g: int, b: int, a: int = 255) -> Tuple[float, float, float, float]:
    return (
        max(0.0, min(1.0, float(r) / 255.0)),
        max(0.0, min(1.0, float(g) / 255.0)),
        max(0.0, min(1.0, float(b) / 255.0)),
        max(0.0, min(1.0, float(a) / 255.0)),
    )


class DesktopGLEngine:
    """GLFW + PyOpenGL implementation of PyCompose's 2D/3D engine API."""

    def __init__(self) -> None:
        self._glfw = None
        self._gl = None
        self._glu = None
        self._window = None
        self._w = 960
        self._h = 540
        self._rgba = (1.0, 1.0, 1.0, 1.0)
        self._in_3d = False
        self._events: List[Event] = []
        self._mouse_down = False
        self._t0 = time.monotonic()
        self._next_mesh_id = 1
        self._meshes: Dict[int, List[float]] = {}
        self._sun = (0.5, 0.8, 0.4)
        self._warned_text = False

    def init(
        self,
        title: str = "PyCompose",
        width: int = 960,
        height: int = 540,
        fullscreen: bool = False,
    ) -> None:
        if not is_desktop_gl_available():
            raise RuntimeError(
                "Desktop OpenGL backend requires optional packages: "
                "pip install 'pycompose-ui[desktop]' (glfw + PyOpenGL)."
            )
        import glfw  # type: ignore
        from OpenGL import GL, GLU  # type: ignore

        self._glfw = glfw
        self._gl = GL
        self._glu = GLU

        if not glfw.init():
            raise RuntimeError("Failed to initialize GLFW windowing system.")

        monitor = glfw.get_primary_monitor() if fullscreen else None
        if fullscreen and monitor is not None:
            mode = glfw.get_video_mode(monitor)
            width, height = int(mode.size.width), int(mode.size.height)

        self._w = int(width)
        self._h = int(height)
        self._window = glfw.create_window(self._w, self._h, title, monitor, None)
        if not self._window:
            glfw.terminate()
            raise RuntimeError("Failed to create GLFW OpenGL window.")

        glfw.make_context_current(self._window)
        glfw.swap_interval(1)

        glfw.set_mouse_button_callback(self._window, self._on_mouse_button)
        glfw.set_cursor_pos_callback(self._window, self._on_cursor_pos)
        glfw.set_framebuffer_size_callback(self._window, self._on_resize)

        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        self._setup_2d()

    def _on_mouse_button(self, _win: Any, button: int, action: int, _mods: int) -> None:
        if self._glfw is None or button != self._glfw.MOUSE_BUTTON_LEFT:
            return
        x, y = self._glfw.get_cursor_pos(self._window)
        if action == self._glfw.PRESS:
            self._mouse_down = True
            self._events.append(Event(type=Event.TOUCH_DOWN, id=1, x=float(x), y=float(y)))
        elif action == self._glfw.RELEASE:
            self._mouse_down = False
            self._events.append(Event(type=Event.TOUCH_UP, id=1, x=float(x), y=float(y)))

    def _on_cursor_pos(self, _win: Any, x: float, y: float) -> None:
        if self._mouse_down:
            self._events.append(Event(type=Event.TOUCH_MOVE, id=1, x=float(x), y=float(y)))

    def _on_resize(self, _win: Any, w: int, h: int) -> None:
        self._w = max(1, int(w))
        self._h = max(1, int(h))
        self._events.append(Event(type=Event.RESIZE, id=0, x=float(self._w), y=float(self._h)))

    def _setup_2d(self) -> None:
        GL = self._gl
        GL.glViewport(0, 0, self._w, self._h)
        GL.glDisable(GL.GL_DEPTH_TEST)
        GL.glDisable(GL.GL_LIGHTING)
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glLoadIdentity()
        GL.glOrtho(0.0, float(self._w), float(self._h), 0.0, -1.0, 1.0)
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glLoadIdentity()

    def quit(self) -> None:
        if self._window is not None and self._glfw is not None:
            self._glfw.destroy_window(self._window)
            self._glfw.terminate()
            self._window = None

    def size(self) -> Tuple[int, int]:
        return (self._w, self._h)

    def time_ms(self) -> int:
        return int((time.monotonic() - self._t0) * 1000.0)

    def last_error(self) -> str:
        return ""

    def set_orientation(self, mode: int) -> None:
        pass

    def poll_events(self) -> List[Event]:
        if self._glfw is not None and self._window is not None:
            self._glfw.poll_events()
            if self._glfw.window_should_close(self._window):
                self._events.append(Event(type=Event.QUIT, id=0, x=0.0, y=0.0))
        evs, self._events = self._events, []
        return evs

    def present(self) -> None:
        if self._glfw is not None and self._window is not None:
            self._glfw.swap_buffers(self._window)

    # ---- 2D Drawing ----
    def clear(self, r: int, g: int, b: int, a: int = 255) -> None:
        GL = self._gl
        rc, gc, bc, ac = _norm_color(r, g, b, a)
        GL.glClearColor(rc, gc, bc, ac)
        GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)
        self._setup_2d()

    def color(self, r: int, g: int, b: int, a: int = 255) -> None:
        self._rgba = _norm_color(r, g, b, a)
        if self._gl is not None:
            self._gl.glColor4f(*self._rgba)

    def fill_rect(self, x: float, y: float, w: float, h: float) -> None:
        GL = self._gl
        GL.glColor4f(*self._rgba)
        GL.glBegin(GL.GL_QUADS)
        GL.glVertex2f(x, y)
        GL.glVertex2f(x + w, y)
        GL.glVertex2f(x + w, y + h)
        GL.glVertex2f(x, y + h)
        GL.glEnd()

    def draw_rect(self, x: float, y: float, w: float, h: float, t: float = 1.0) -> None:
        GL = self._gl
        GL.glLineWidth(max(1.0, float(t)))
        GL.glColor4f(*self._rgba)
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex2f(x, y)
        GL.glVertex2f(x + w, y)
        GL.glVertex2f(x + w, y + h)
        GL.glVertex2f(x, y + h)
        GL.glEnd()

    def fill_circle(self, cx: float, cy: float, radius: float) -> None:
        GL = self._gl
        segs = 28
        GL.glColor4f(*self._rgba)
        GL.glBegin(GL.GL_TRIANGLE_FAN)
        GL.glVertex2f(cx, cy)
        for i in range(segs + 1):
            ang = 2.0 * math.pi * i / segs
            GL.glVertex2f(cx + math.cos(ang) * radius, cy + math.sin(ang) * radius)
        GL.glEnd()

    def line(self, x1: float, y1: float, x2: float, y2: float, thickness: float = 1.0) -> None:
        GL = self._gl
        GL.glLineWidth(max(1.0, float(thickness)))
        GL.glColor4f(*self._rgba)
        GL.glBegin(GL.GL_LINES)
        GL.glVertex2f(x1, y1)
        GL.glVertex2f(x2, y2)
        GL.glEnd()

    def fill_triangle(
        self, x1: float, y1: float, x2: float, y2: float, x3: float, y3: float
    ) -> None:
        GL = self._gl
        GL.glColor4f(*self._rgba)
        GL.glBegin(GL.GL_TRIANGLES)
        GL.glVertex2f(x1, y1)
        GL.glVertex2f(x2, y2)
        GL.glVertex2f(x3, y3)
        GL.glEnd()

    def fill_round_rect(
        self, x: float, y: float, w: float, h: float, radius: float
    ) -> None:
        GL = self._gl
        r = max(0.0, min(radius, w * 0.5, h * 0.5))
        if r <= 0.5:
            self.fill_rect(x, y, w, h)
            return
        corners = [
            (x + w - r, y + r, -math.pi * 0.5, 0.0),
            (x + w - r, y + h - r, 0.0, math.pi * 0.5),
            (x + r, y + h - r, math.pi * 0.5, math.pi),
            (x + r, y + r, math.pi, math.pi * 1.5),
        ]
        GL.glColor4f(*self._rgba)
        GL.glBegin(GL.GL_POLYGON)
        for cx, cy, a0, a1 in corners:
            for s in range(7):
                ang = a0 + (a1 - a0) * (s / 6.0)
                GL.glVertex2f(cx + math.cos(ang) * r, cy + math.sin(ang) * r)
        GL.glEnd()

    def draw_text(self, text: str, x: float, y: float, size_px: float = 24.0) -> None:
        if not self._warned_text:
            self._warned_text = True
            warnings.warn(
                "DesktopGLEngine.draw_text() is not yet implemented on OpenGL 2.1; "
                "use backend='desktop_tk' for 2D text previews or 'pystudio' on Android.",
                RuntimeWarning,
                stacklevel=2,
            )

    # ---- 3D Rendering ----
    def begin_3d(
        self,
        fov_deg: float,
        cam_x: float,
        cam_y: float,
        cam_z: float,
        tx: float,
        ty: float,
        tz: float,
    ) -> None:
        GL, GLU = self._gl, self._glu
        self._in_3d = True
        GL.glViewport(0, 0, self._w, self._h)
        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glEnable(GL.GL_LIGHTING)
        GL.glEnable(GL.GL_LIGHT0)
        GL.glEnable(GL.GL_COLOR_MATERIAL)
        GL.glColorMaterial(GL.GL_FRONT_AND_BACK, GL.GL_AMBIENT_AND_DIFFUSE)
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_POSITION, (*self._sun, 0.0))

        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glLoadIdentity()
        aspect = float(self._w) / max(1.0, float(self._h))
        GLU.gluPerspective(float(fov_deg), aspect, 0.1, 400.0)
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glLoadIdentity()
        GLU.gluLookAt(cam_x, cam_y, cam_z, tx, ty, tz, 0.0, 1.0, 0.0)

    def end_3d(self) -> None:
        self._in_3d = False
        if self._gl is not None:
            self._setup_2d()

    def set_sun(self, x: float, y: float, z: float) -> None:
        self._sun = (float(x), float(y), float(z))

    def set_fog(self, r: int, g: int, b: int, start: float, end: float) -> None:
        GL = self._gl
        if GL is None:
            return
        GL.glEnable(GL.GL_FOG)
        GL.glFogi(GL.GL_FOG_MODE, GL.GL_LINEAR)
        GL.glFogfv(GL.GL_FOG_COLOR, _norm_color(r, g, b, 255))
        GL.glFogf(GL.GL_FOG_START, float(start))
        GL.glFogf(GL.GL_FOG_END, float(end))

    def disable_fog(self) -> None:
        if self._gl is not None:
            self._gl.glDisable(self._gl.GL_FOG)

    def draw_box_3d(
        self,
        x: float, y: float, z: float,
        sx: float, sy: float, sz: float,
        rx: float = 0.0, ry: float = 0.0, rz: float = 0.0,
    ) -> None:
        GL = self._gl
        GL.glPushMatrix()
        GL.glTranslatef(x, y, z)
        GL.glRotatef(math.degrees(ry), 0.0, 1.0, 0.0)
        GL.glRotatef(math.degrees(rx), 1.0, 0.0, 0.0)
        GL.glRotatef(math.degrees(rz), 0.0, 0.0, 1.0)
        GL.glScalef(sx * 0.5, sy * 0.5, sz * 0.5)
        GL.glColor4f(*self._rgba)
        faces = [
            ((0, 0, 1),  [(-1,-1,1), (1,-1,1), (1,1,1), (-1,1,1)]),
            ((0, 0, -1), [(1,-1,-1), (-1,-1,-1), (-1,1,-1), (1,1,-1)]),
            ((0, 1, 0),  [(-1,1,1), (1,1,1), (1,1,-1), (-1,1,-1)]),
            ((0, -1, 0), [(-1,-1,-1), (1,-1,-1), (1,-1,1), (-1,-1,1)]),
            ((1, 0, 0),  [(1,-1,1), (1,-1,-1), (1,1,-1), (1,1,1)]),
            ((-1, 0, 0), [(-1,-1,-1), (-1,-1,1), (-1,1,1), (-1,1,-1)]),
        ]
        GL.glBegin(GL.GL_QUADS)
        for n, verts in faces:
            GL.glNormal3f(*n)
            for v in verts:
                GL.glVertex3f(*v)
        GL.glEnd()
        GL.glPopMatrix()

    def upload_mesh(self, flat_floats: List[float]) -> int:
        mid = self._next_mesh_id
        self._next_mesh_id += 1
        self._meshes[mid] = list(flat_floats)
        return mid

    def draw_mesh(
        self,
        mesh_id: int, tex_id: int,
        x: float, y: float, z: float,
        sx: float = 1.0, sy: float = 1.0, sz: float = 1.0,
        rx: float = 0.0, ry: float = 0.0, rz: float = 0.0,
    ) -> None:
        data = self._meshes.get(mesh_id)
        if not data or self._gl is None:
            return
        GL = self._gl
        GL.glPushMatrix()
        GL.glTranslatef(x, y, z)
        GL.glRotatef(math.degrees(ry), 0.0, 1.0, 0.0)
        GL.glRotatef(math.degrees(rx), 1.0, 0.0, 0.0)
        GL.glRotatef(math.degrees(rz), 0.0, 0.0, 1.0)
        GL.glScalef(sx, sy, sz)
        GL.glColor4f(*self._rgba)
        GL.glBegin(GL.GL_TRIANGLES)
        # Interleaved format: [px,py,pz, nx,ny,nz, u,v] (8 floats per vertex)
        stride = 8
        for i in range(0, len(data) - stride + 1, stride):
            GL.glNormal3f(data[i + 3], data[i + 4], data[i + 5])
            GL.glVertex3f(data[i], data[i + 1], data[i + 2])
        GL.glEnd()
        GL.glPopMatrix()

    def delete_mesh(self, mesh_id: int) -> None:
        self._meshes.pop(mesh_id, None)

    def draw_sky(self, time_sec: float) -> None:
        pass

    def begin_shadow(self, cx: float, cy: float, cz: float, half_extent: float) -> None:
        pass

    def end_shadow(self) -> None:
        pass

    # ---- Texture & Audio Parity Stubs (prevent AttributeError across games) ----
    def load_texture(self, rgba_bytes: bytes, w: int, h: int) -> int:
        return 0

    def load_image(self, path: str) -> tuple[int, int, int]:
        return (0, 0, 0)

    def load_texture_repeat(self, rgba_bytes: bytes, w: int, h: int) -> int:
        return 0

    def load_image_repeat(self, path: str) -> tuple[int, int, int]:
        return (0, 0, 0)

    def draw_texture(
        self, tex_id: int, x: float, y: float, w: float, h: float,
        angle_deg: float = 0.0, alpha: float = 1.0,
    ) -> None:
        pass

    def delete_texture(self, tex_id: int) -> None:
        pass

    def draw_mesh_normal(
        self, mesh_id: int, tex_id: int, normal_tex_id: int,
        x: float, y: float, z: float,
        sx: float = 1.0, sy: float = 1.0, sz: float = 1.0,
        rx: float = 0.0, ry: float = 0.0, rz: float = 0.0,
    ) -> None:
        self.draw_mesh(mesh_id, tex_id, x, y, z, sx, sy, sz, rx, ry, rz)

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
        last = self.time_ms()
        try:
            while True:
                now = self.time_ms()
                dt = min((now - last) / 1000.0, 0.05)
                last = now
                evs = self.poll_events()
                if any(e.type == Event.QUIT for e in evs):
                    break
                update(dt, evs)
                draw(self)
                self.present()
        finally:
            self.quit()


def create_desktop_gl_engine() -> DesktopGLEngine:
    """Create the GLFW + PyOpenGL desktop 2D/3D engine."""
    if not is_desktop_gl_available():
        raise RuntimeError(
            "Desktop OpenGL backend requires optional packages: "
            "pip install 'pycompose-ui[desktop]' (glfw + PyOpenGL)."
        )
    return DesktopGLEngine()
