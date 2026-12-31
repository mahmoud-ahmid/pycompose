"""PyStudio Android ANativeWindow / GLSL socket backend adapter."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from ..native import NativeEngine


def is_pystudio_available() -> bool:
    """Return True only when PyStudio's live GPU socket info file exists.

    Deliberately does NOT treat PYSTUDIO_ENV_DIR alone as available, because
    CLI/test shells inside PyStudio set PYSTUDIO_ENV_DIR without a live GPU viewer.
    """
    try:
        eng = NativeEngine()
        info_path = eng._info_path()
        return bool(info_path and Path(info_path).is_file())
    except Exception:
        return False


def create_pystudio_engine(lib_path: Optional[str] = None) -> NativeEngine:
    """Return the native PyStudio socket GPU engine."""
    return NativeEngine(lib_path=lib_path) if lib_path else NativeEngine()
