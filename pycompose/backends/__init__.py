import importlib.util
import os
import shutil


def detect_backend(preferred=None):
    """Auto-detect the best available renderer for the current OS/environment."""
    if preferred and preferred != "auto":
        return preferred

    # 1. Android / Termux native GUI plugin if installed
    if os.environ.get("TERMUX_VERSION") and importlib.util.find_spec("termuxgui"):
        return "termux-gui"

    # 2. Native GPU renderer (Desktop / Android APK) when wired in
    if importlib.util.find_spec("pycompose_wgpu"):
        return "wgpu"

    # 3. Universal live renderer (works on Android, Linux, Windows, macOS)
    if shutil.which("termux-open-url") or os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY") or os.name == "nt":
        return "live"

    # 4. Headless / CI / Server fallback
    return "headless"


def load_backend(name):
    if name == "headless":
        from .headless import HeadlessBackend
        return HeadlessBackend()
    if name == "termux-gui":
        from .termux_gui import TermuxGUIBackend
        return TermuxGUIBackend()
    if name == "live":
        from .live_view import LiveViewBackend
        return LiveViewBackend()
    raise ValueError(f"Unknown backend: {name}")
