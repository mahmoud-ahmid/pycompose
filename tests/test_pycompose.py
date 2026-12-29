import tempfile
import unittest
from pathlib import Path

import pycompose
from pycompose import (
    Button, Card, Column, Event, Label, NativeEngine,
    ProgressBar, Rect, Row, Slider, Vec2, audio, mesh,
)


class TestPyComposeCore(unittest.TestCase):
    def test_version_and_exports(self):
        self.assertEqual(pycompose.__version__, "0.4.0a1")
        self.assertTrue(hasattr(pycompose, "audio"))
        self.assertTrue(hasattr(pycompose, "mesh"))

    def test_native_info_path_has_no_debug_hardcode(self):
        eng = NativeEngine()
        info = str(eng._info_path())
        self.assertNotIn("com.pystudio.app.debug", info)

    def test_native_docstrings_present(self):
        for name in ("init", "quit", "size", "clear", "color", "fill_rect", "fill_circle", "draw_text", "present"):
            doc = getattr(NativeEngine, name).__doc__
            self.assertTrue(doc and len(doc.strip()) > 10, f"Missing docstring on NativeEngine.{name}")

    def test_vec2_math(self):
        a = Vec2(3.0, 4.0)
        b = Vec2(1.0, -1.0)
        self.assertAlmostEqual(a.length(), 5.0)
        self.assertEqual(a + b, Vec2(4.0, 3.0))
        self.assertAlmostEqual(a.normalized().length(), 1.0)

    def test_rect_contains_and_collide(self):
        r1 = Rect(0, 0, 100, 100)
        r2 = Rect(50, 50, 100, 100)
        r3 = Rect(200, 200, 10, 10)
        self.assertTrue(r1.contains(25, 25))
        self.assertFalse(r1.contains(150, 25))
        self.assertTrue(r1.collide(r2))
        self.assertFalse(r1.collide(r3))

    def test_ui_column_and_row_layout(self):
        btn1 = Button("A", height=60)
        btn2 = Button("B", height=40)
        col = Column([btn1, btn2], gap=10, padding=20)
        col.layout(Rect(0, 0, 400, 300))
        self.assertEqual(btn1.bounds, Rect(20, 20, 360, 60))
        self.assertEqual(btn2.bounds, Rect(20, 90, 360, 40))

        row = Row([Label("1"), Label("2")], gap=20, padding=0, height=50)
        row.layout(Rect(0, 0, 220, 50))
        self.assertAlmostEqual(row.children[0].bounds.w, 100.0)
        self.assertAlmostEqual(row.children[1].bounds.x, 120.0)

    def test_button_click_event(self):
        clicked = []
        btn = Button("Go", on_click=lambda: clicked.append(True))
        btn.layout(Rect(0, 0, 100, 50))
        self.assertTrue(btn.handle_event(Event(Event.TOUCH_DOWN, 1, 10, 10)))
        self.assertTrue(btn.handle_event(Event(Event.TOUCH_UP, 1, 10, 10)))
        self.assertEqual(clicked, [True])

    def test_slider_and_progress_bounds(self):
        pb = ProgressBar(value=1.5)
        self.assertEqual(pb.value, 1.0)
        seen = []
        sl = Slider(value=0.0, on_change=seen.append)
        sl.layout(Rect(0, 0, 100, 40))
        sl.handle_event(Event(Event.TOUCH_DOWN, 2, 75, 20))
        self.assertAlmostEqual(sl.value, 0.75)
        self.assertEqual(len(seen), 1)

    def test_mesh_builders_interleaved_stride(self):
        cyl = mesh.build_cylinder_mesh(segs=8)
        self.assertGreater(len(cyl), 0)
        self.assertEqual(len(cyl) % 8, 0)
        cone = mesh.build_cone_mesh(segs=8)
        self.assertEqual(len(cone) % 8, 0)
        sph = mesh.build_sphere_mesh(lat_segs=6, lon_segs=8)
        self.assertEqual(len(sph) % 8, 0)

    def test_audio_wav_generation(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "shot.wav"
            res = audio.make_gunshot_wav(out)
            self.assertTrue(Path(res).is_file())
            self.assertGreater(Path(res).stat().st_size, 1000)


if __name__ == "__main__":
    unittest.main()
