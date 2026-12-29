# PyCompose (v0.4.0-alpha)

Android / PyStudio native GPU game and UI engine (**OpenGL ES 2.0 + ANativeWindow + SoundPool**) for Python.

> **Status:** Experimental Alpha (`0.4.0a1`) targeting **PyStudio** on Android (`arm64-v8a`). Earlier experiments (Rust/WGPU/HTTP) have been moved to `legacy/`.

## What Works Today
- **Direct GPU Engine (`NativeEngine`):** 2D/3D rendering, 1024x1024 PCF shadow mapping, procedural skybox, normal mapping, UTF-8 / Arabic RTL text, SoundPool audio, and multi-touch input.
- **Game Helpers (`pycompose.game`):** `GameApp`, `Scene`, `Sprite`, `Camera`, `Rect`, `Vec2`, `Color`.
- **UI Widgets (`pycompose.ui`):** `UIApp`, `Column`, `Row`, `Card`, `Label`, `Button`, `Slider`, `ProgressBar`.
- **3D Meshes & Textures (`pycompose.mesh`):** Smooth terrain, cylinder, cone, sphere/rock, `.obj` loader, procedural noise textures, and tangent-space normal maps.
- **Procedural Audio (`pycompose.audio`):** Zero-asset WAV generators (`make_gunshot_wav`, `make_hit_wav`, `make_jump_wav`, `make_reload_wav`).
- **Editor Autocomplete:** Public methods include type annotations and concise English docstrings (parameters, behavior, and return values) for IDE tooltips in PyStudio and VS Code.

## Quick Start (inside PyStudio)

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
        eng.fill_circle(self.x, self.y, 44.0)

GameApp("PyCompose Demo").run(scene=Demo())
```

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
