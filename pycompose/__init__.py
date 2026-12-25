"""PyCompose — Android-only native GPU UI & game engine (SDL2 + GLES)."""

__version__ = "2.0.0-android"

from .native import Event, NativeEngine
from .game import Camera, Color, GameApp, Rect, Scene, Sprite, Vec2
from .ui import Button, Card, Column, Label, ProgressBar, Row, Slider, UIApp, Widget

__all__ = [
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
]
