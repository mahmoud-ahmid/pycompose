import runpy
import sys
from . import (
    Badge, Button, Card, Column, Divider, Row, State, Switch, Text, TextInput,
    __version__, engine_mode, has_gpu, run,
)
from .backends import detect_backend


def _demo():
    count = State(0)
    dark = State(True)
    name = State("PyCompose")

    def app():
        bg = "#0F172AFF" if dark.value else "#F1F5F9FF"
        card_bg = "#1E293BFF" if dark.value else "#FFFFFFFF"
        fg = "#FFFFFFFF" if dark.value else "#0F172AFF"
        with Column(gap=14, padding=20, width=360, height=800, bg_color=bg):
            with Row(gap=10, width=320, height=36):
                Text(name.value, font_size=24, color="#38BDF8FF", width=210, height=36)
                Badge(f"v{__version__}", width=96, height=28)
            with Card(gap=12, padding=16, width=320, height=220, bg_color=card_bg):
                Text(f"العدد: {count.value}", font_size=22, color=fg, width=288, height=36)
                Divider(width=288)
                with Row(gap=10, width=288, height=48):
                    Button("زيادة +1", on_click=lambda: count.set(count.value + 1), width=139, height=48)
                    Button("تصفير", on_click=lambda: count.set(0), width=139, height=48, bg_color="#DC2626FF")
                with Row(gap=10, width=288, height=36):
                    Text("الوضع الليلي", font_size=15, color=fg, width=220, height=32)
                    Switch(checked=dark.value, on_toggle=lambda: dark.set(not dark.value))
            with Card(gap=10, padding=16, width=320, height=110, bg_color=card_bg):
                Text("تعديل العنوان:", font_size=14, color=fg, width=288, height=24)
                TextInput(value=name.value, on_change=lambda v: name.set(v), width=288, height=44)

    backend = sys.argv[2] if len(sys.argv) > 2 else "auto"
    run(app, backend=backend)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "info"
    if cmd == "info":
        print(f"pycompose-ui v{__version__}")
        print(f"  Engine mode            : {engine_mode()}")
        print(f"  Rust core GPU compiled : {has_gpu()}")
        print(f"  Auto-detected backend  : {detect_backend('auto')}")
    elif cmd == "demo":
        _demo()
    elif cmd == "run" and len(sys.argv) > 2:
        runpy.run_path(sys.argv[2], run_name="__main__")
    else:
        print("Usage: pycompose [info | demo [backend] | run <script.py>]")
