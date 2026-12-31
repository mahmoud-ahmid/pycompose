# PyCompose (`0.4.0a2` — Alpha)

> **Important Scope & Server Disclosure:** The Android native GPU rendering server (`ANativeWindow` / GLSL) lives **outside this repository** inside the PyStudio Android app. This package is the Python client library, 2D/3D helpers, and pluggable runtime backend layer. It is **not yet published on PyPI** — install from a local checkout below.

## Local Installation (Not Yet on PyPI)

```bash
# Core library (PyStudio socket client, Tkinter 2D desktop, headless CI)
pip install -e .

# Optional desktop OpenGL 2.1 backend (glfw + PyOpenGL)
pip install -e ".[desktop]"
```

## Quick Start

For a **2D app with text** on desktop IDEs (VS Code, Linux, Windows, macOS), select `desktop_tk` explicitly because `desktop_gl` does not yet implement bitmap text rendering (it emits a `RuntimeWarning`):

```python
from pycompose import create_engine, Event

# On Android inside PyStudio, omit the argument to auto-select 'pystudio'.
# On desktop, pass 'desktop_tk' for 2D text support or 'headless' for CI.
eng = create_engine("desktop_tk")

def update(dt, events):
    for ev in events:
        if ev.type == Event.QUIT:
            eng.quit()

def draw(engine):
    engine.clear(11, 17, 32, 255)
    engine.color(56, 189, 248, 255)
    engine.fill_round_rect(40, 80, 260, 72, 20)
    engine.color(242, 246, 252, 255)
    engine.draw_text("Hello PyCompose!", 72, 102, 24)

eng.run(update=update, draw=draw, title="PyCompose Demo", fullscreen=False)
```

> **Colors:** All 2D/3D drawing methods take **integer RGBA `(0..255)`**.

## Existing Runtime Backends (`pycompose/backends/`)

Only the modules listed below exist in this repository:

| File | Backend Name | Purpose | 2D | Text | 3D |
| :--- | :--- | :--- | :---: | :---: | :---: |
| `base.py` | — | `RenderBackend` protocol & `BackendInfo` | — | — | — |
| `pystudio.py` | `pystudio` | Android GPU socket client (requires live PyStudio info file) | Yes | Yes | Yes |
| `desktop_gl.py` | `desktop_gl` | Optional GLFW + OpenGL 2.1 compatibility window | Yes | Warning only | Meshes/Boxes/Fog |
| `desktop_tk.py` | `desktop_tk` | Built-in Tkinter 2D preview | Yes | Yes | No |
| `registry.py` | `headless` | `create_engine()`, `detect_runtime_backend()`, `available_backends()`, `NullHeadlessEngine` | Yes | No-op | No-op |
| `__init__.py` | — | Package exports | — | — | — |

## Protocol Safety Notes (`pycompose/native.py`)

Wired and unit-tested on the client side:
- Socket timeout after connect: `s.settimeout(DEFAULT_SOCKET_TIMEOUT)` (`5.0s`, replacing `settimeout(None)`).
- Event count bounds check in `present()`: rejects `count < 0` or `count > MAX_PRESENT_EVENTS` (`10,000`) with `ValueError`.
- Boundary-safe UTF-8 truncation (`safe_utf8_bytes`) used in both `draw_text` (4096 bytes) and `load_sound` (2048 bytes).
- **Not yet implemented:** version handshake and session token authentication (requires matching changes in the external PyStudio Android server).

## Build Wheel & Run Tests

```bash
python3 -m unittest discover -s tests -v
python3 -m pip wheel --no-deps --no-build-isolation -w dist .
```
