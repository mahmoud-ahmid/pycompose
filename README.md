# pycompose-ui

A lightweight, zero-dependency declarative UI library for Python (`>=3.10`).

## Install

```bash
pip install pycompose-ui
```

From a local wheel:

```bash
pip install pycompose_ui-1.0.0-py3-none-any.whl
```

## Quick Start

```python
import pycompose as ui

count = ui.State(0)
dark = ui.State(True)

def app():
    return ui.Column(
        ui.Row(
            ui.Text("Counter", size=22, bold=True),
            ui.Badge(f"{count.value}"),
        ),
        ui.Card(
            ui.Text(f"Count: {count.value}", size=28, bold=True),
            ui.Divider(),
            ui.Row(
                ui.Button("+1", on_click=lambda: setattr(count, "value", count.value + 1)),
                ui.Button("Reset", outlined=True, on_click=lambda: setattr(count, "value", 0)),
            ),
            ui.Row(
                ui.Text("Dark mode"),
                ui.Switch(dark, on_change=lambda v: setattr(dark, "value", v)),
            ),
        ),
        gap=12,
    )

ui.run(app, title="Counter", dark=dark)
```

## Tabs, Inputs, Canvas & Dialog

```python
import pycompose as ui

tab = ui.State(0)
volume = ui.State(60)
accepted = ui.State(False)
dialog_open = ui.State(False)
name = ui.State("")

def app():
    if tab.value == 0:
        content = ui.Card(
            ui.Text(f"Volume: {int(volume.value)}%", bold=True),
            ui.Slider(volume, min=0, max=100, on_change=lambda v: setattr(volume, "value", v)),
            ui.Checkbox(accepted, label="Accept terms", on_change=lambda v: setattr(accepted, "value", v)),
            ui.TextInput(name, placeholder="Your name", on_change=lambda v: setattr(name, "value", v)),
            ui.Button("Open dialog", on_click=lambda: setattr(dialog_open, "value", True)),
        )
    else:
        content = ui.Card(
            ui.Canvas([
                {"kind": "rect", "x": 20, "y": 20, "w": 160, "h": 90, "color": "#2F81F7"},
                {"kind": "circle", "x": 290, "y": 75, "r": 50, "color": "#3FB950"},
                {"kind": "line", "x": 20, "y": 140, "x2": 360, "y2": 140, "color": "#FFD700", "stroke": 4},
            ], height=140),
        )

    return ui.Column(
        ui.Tabs(["Controls", "Canvas"], selected=tab, on_change=lambda i: setattr(tab, "value", i)),
        content,
        ui.Dialog(
            open=dialog_open,
            title="Status",
            text=f"Volume is {int(volume.value)}%",
            confirm_text="Close",
            on_dismiss=lambda: setattr(dialog_open, "value", False),
        ),
        gap=12,
    )

ui.run(app, title="Demo")
```

## API Reference

### Core

- `State(initial)` — reactive value container (`.value`).
- `run(app_fn, *, title="PyCompose App", dark=True, backend="auto", port=0, open_browser=True)`
  - `backend`: `"auto"`, `"live"`, `"pystudio"`, or `"headless"`.
- `engine_mode(backend="auto") -> str` — returns the active backend name.
- `Node` — base UI node returned by all components.

### Layout

- `Column(*children, gap=10, padding=0)`
- `Row(*children, gap=8, padding=0)`
- `ScrollRow(*children, gap=8, padding=0)`
- `Card(*children, gap=10, padding=14, bg=None)`
- `ListTile(title, *, subtitle="", trailing="", on_click=None)`
- `Divider()`
- `Spacer(height=8, width=0)`

### Navigation & Overlays

- `Tabs(tabs, selected=0, *, on_change=None)` — `on_change(index: int)`
- `Dialog(*children, open=False, title="", text="", confirm_text="OK", on_dismiss=None)`

### Display

- `Text(text="", *, size=16, bold=False, color=None, align="start")`
- `Badge(text="", *, bg=None, color=None)`
- `ProgressBar(value=None)` — float `0.0..1.0`, or `None` for indeterminate
- `Image(path, alt="")`
- `Canvas(shapes, *, height=180, bg=None)` — shape dicts with `kind` in `"rect"`, `"round_rect"`, `"circle"`, `"oval"`, `"line"`

### Input

- `Button(text="", *, on_click=None, outlined=False, enabled=True, bg=None, color=None)`
- `Switch(checked=False, *, on_change=None)` — `on_change(bool)`
- `Checkbox(checked=False, *, label="", on_change=None)` — `on_change(bool)`
- `Slider(value=0.0, *, min=0.0, max=100.0, on_change=None)` — `on_change(float)`
- `TextInput(value="", *, placeholder="", on_change=None, single_line=True)` — `on_change(str)`

## License

MIT
