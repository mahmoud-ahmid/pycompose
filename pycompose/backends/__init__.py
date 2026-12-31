"""Pluggable runtime backends for PyCompose.

Available modules in this package:
- base.py       : RenderBackend protocol and BackendInfo metadata
- pystudio.py   : PyStudio Android ANativeWindow / GLSL socket adapter
- desktop_tk.py : Zero-dependency Tkinter 2D backend
- desktop_gl.py : Optional GLFW + PyOpenGL 2.1 compatibility 2D/3D backend
- registry.py   : Auto-detection and create_engine() factory
"""

from .base import BackendInfo, RenderBackend
from .registry import available_backends, create_engine, detect_runtime_backend

__all__ = [
    "BackendInfo",
    "RenderBackend",
    "available_backends",
    "create_engine",
    "detect_runtime_backend",
]
