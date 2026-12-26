# PyCompose (Android)

Android-only native GPU UI and 2D game engine for Python, built directly on **SDL2**, **SDL2_image**, **SDL2_ttf**, **SDL2_mixer**, and **OpenGL ES** (`arm64-v8a`, 16KB page-aligned for Android 15/16).

No WebView. No HTML/HTTP bridge.

## Features

- **Native Core (`libpycompose_native.so`):** Hardware-accelerated renderer with VSync, textures/sprites, TTF UTF-8 text rendering, audio/music mixing, and multi-touch input via native CPython 3.14t C extension (`_pycompose`, zero `ctypes` required; `ctypes` fallback outside PyStudio).
- **Game Engine (`pycompose.game`):** `GameApp`, `Scene`, `Sprite`, `Camera`, `Rect`, `Vec2`, `Color`, fixed-cap delta-time loop.
- **GPU UI (`pycompose.ui`):** `UIApp`, `Column`, `Row`, `Card`, `Label`, `Button`, `Slider`, `ProgressBar`.

## Quick Start (Game + Touch)

```python
from pycompose import Color, Event, GameApp, Scene

class Demo(Scene):
    def on_enter(self, app):
        w, h = app.size()
        self.x, self.y = w * 0.5, h * 0.5

    def on_event(self, app, ev):
        if ev.type == Event.TOUCH_DOWN:
            self.x, self.y = ev.x, ev.y

    def draw(self, app, eng):
        eng.clear(*Color.DARK_BG)
        eng.color(*Color.CYAN)
        eng.fill_circle(self.x, self.y, 40.0)

GameApp("PyCompose Demo").run(scene=Demo())
```

## Native Libraries

Prebuilt `arm64-v8a` libraries (`16KB` page-aligned, NDK r27c, API 26+) are published in **GitHub Releases** under tag `android-arm64-16kb`:
- `libSDL2.so`
- `libSDL2_image.so`
- `libSDL2_ttf.so`
- `libSDL2_mixer.so`
- `libpycompose_native.so`
- `libpy_pycompose.so`

## License

MIT
