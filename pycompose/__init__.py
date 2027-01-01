"""PyCompose — Lightweight multi-backend OpenGL ES 2D/3D rendering engine.

Modules & exports:
- ``NativeEngine`` / ``Event``: Host-neutral Android GPU socket engine bridge (2D/3D, audio, touch).
- ``GameApp``, ``Scene``, ``Sprite``, ``Camera``, ``Rect``, ``Vec2``, ``Color``: 2D game helpers.
- ``UIApp``, ``Column``, ``Row``, ``Card``, ``Label``, ``Button``, ``Slider``, ``ProgressBar``: GPU UI widgets.
- ``mesh``: Procedural 3D mesh builders (terrain, cylinder, cone, sphere), ``.obj`` loader, and textures.
- ``audio``: Lightweight procedural WAV sound-effect generators.
"""

__version__ = "0.4.0a2"

from . import audio, mesh
from .native import Event, NativeEngine
from .game import Camera, Color, GameApp, Rect, Scene, Sprite, Vec2
from .ui import Button, Card, Column, Label, ProgressBar, Row, Slider, UIApp, Widget

__all__ = [
    "detect_runtime_backend",
    "create_engine",
    "available_backends",
    "__version__",
    "NativeEngine",
    "Event",
    "Color",
    "Vec2",
    "Rect",
    "Camera",
    "Sprite",
    "Scene",
    "GameApp",
    "Widget",
    "Column",
    "Row",
    "Card",
    "Label",
    "Button",
    "ProgressBar",
    "Slider",
    "UIApp",
    "audio",
    "mesh",
]

# Standalone multi-IDE backend factory
from .backends.registry import (  # noqa: E402,F401
    available_backends,
    create_engine,
    detect_runtime_backend,
)
