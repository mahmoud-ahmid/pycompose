# PyCompose (`pycompose-ui`)

> **Status: Early Alpha (active development).** APIs may change between minor commits. If you depend on PyCompose, pin a specific commit or release tag.

**PyCompose** is a lightweight Python **2D/3D GPU rendering engine** built around a small OpenGL ES 2.0 native backend (`libpycompose_gpu.so`) on Android (`arm64-v8a`), with `desktop_gl` and `headless` fallback backends for development and testing.

## What PyCompose IS (Today)
- **2D rendering:** rectangles, rounded rects, lines, text, RGBA textures, rotation, alpha blending.
- **3D rendering:** camera (`begin_3d` / `end_3d`), sky & fog, shadow mapping (`begin_shadow` / `end_shadow`), normal mapping (`draw_mesh_normal`), and simplified **PBR + Fresnel + ACES** lighting in `FRAG_MESH`.
- **Zero-dependency mesh tools:**
  - `pycompose.mesh_loader`: load static `.obj`/`.mtl` and `glTF 2.0` / `.glb` models.
  - `pycompose.procedural`: build curved 3D meshes purely in Python (`make_lathe`, `make_bevel_box`, `make_swept_tube`, `make_tapered_blade`, `make_curved_shield`, `compute_smooth_normals`).
- **Safety checks:** strict RGBA byte-length validation in `load_texture`, `ConnectionError`-only loop handling in `NativeEngine.run()` (game errors propagate loudly), single `on_enter` invocation per scene, and `int`/`str` compatibility in `set_orientation`.

## What PyCompose is NOT (Yet)
- **Not a complete general-purpose app UI toolkit yet.** Basic HUD helpers exist, and `GameApp` / `UIApp` are currently tuned around the Android host environment (PyStudio). If you need a mature cross-platform app UI framework today, PyCompose is not ready for that role yet.
- **Not a terminal text/TUI library** (like `rich`). Text rendering targets GPU canvases.
- **Not a skeletal animation or full PBR-authoring suite yet.** Static `.glb`/`.obj` import and procedural meshes are supported; bone animation and standalone Android window hosting outside PyStudio are on the roadmap.

## Quick Verification (Termux / Desktop)
```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

## Roadmap
1. Decouple `GameApp` / `UIApp` from any single IDE host and add explicit `protocol_version` handshake verification.
2. Expand cross-backend compatibility tests (`native`, `desktop_gl`, `headless`).
3. Add skeletal animation support for `glTF 2.0 / .glb` characters.
4. Publish a stabilized release tag to PyPI once core APIs settle.
