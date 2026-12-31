# Changelog

## [0.4.0a2] - Local Alpha

### Fixed
- **Honest README:** Restored top-level disclosure that the PyStudio Android GPU server lives outside this repository; removed premature `pip install pycompose-ui` claim and references to non-existent backend files (`headless.py`, `live_view.py`, `termux_gui.py`).
- **Quick-Start Example:** Fixed desktop text example to specify `desktop_tk` instead of silently showing blank text on `desktop_gl`; added one-time `RuntimeWarning` in `DesktopGLEngine.draw_text()`.
- **Packaging:** Added `pycompose/backends/__init__.py`, bumped version to `0.4.0a2`, added `create_engine` / `detect_runtime_backend` / `available_backends` to `pycompose.__all__`, and updated `pyproject.toml` description and OS classifiers.
- **Protocol Hardening (`pycompose/native.py`):** Added `safe_utf8_bytes()` boundary-safe UTF-8 truncation, socket timeout (`DEFAULT_SOCKET_TIMEOUT = 5.0`), `real `present()` event count guard (`0 <= count <= MAX_PRESENT_EVENTS = 10_000`), active `s.settimeout(DEFAULT_SOCKET_TIMEOUT)` (`5.0s`), `safe_utf8_bytes()` in both `draw_text` (4096B) and `load_sound` (2048B), and removed unused `_read_handshake()`.

## [0.4.0a1] - Local Alpha

### Added
- Initial IDE-independent backend layer (`base.py`, `pystudio.py`, `desktop_tk.py`, `desktop_gl.py`, `registry.py`).
- Optional `desktop` extra (`glfw>=2.7`, `PyOpenGL>=3.1`) in `pyproject.toml`.
