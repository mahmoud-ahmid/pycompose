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
        self.assertEqual(pycompose.__version__, "0.4.0a2")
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


    def test_socket_protocol_field_by_field(self):
        import struct

        class FakeSocket:
            def __init__(self, reply: bytes):
                self.sent = bytearray()
                self._reply = reply
                self._pos = 0

            def sendall(self, data: bytes):
                self.sent.extend(data)

            def recv(self, n: int) -> bytes:
                chunk = self._reply[self._pos:self._pos + n]
                self._pos += len(chunk)
                return chunk

            def close(self):
                pass

        def decode_stream(buf: bytes):
            pos = 0
            cmds = []
            while pos < len(buf):
                op = buf[pos]
                pos += 1
                if op == 1:
                    vals = struct.unpack_from("!4f", buf, pos); pos += 16
                    cmds.append((op, vals))
                elif op == 2:
                    vals = struct.unpack_from("!8f", buf, pos); pos += 32
                    cmds.append((op, vals))
                elif op == 3:
                    vals = struct.unpack_from("!7f", buf, pos); pos += 28
                    cmds.append((op, vals))
                elif op == 4:
                    cmds.append((op, ()))
                elif op == 12:
                    x, y, sz, r, g, b, a, n = struct.unpack_from("!7fi", buf, pos); pos += 32
                    text = buf[pos:pos + n].decode("utf-8"); pos += n
                    cmds.append((op, (x, y, sz, r, g, b, a, text)))
                elif op == 13:
                    vals = struct.unpack_from("!7f", buf, pos); pos += 28
                    cmds.append((op, vals))
                elif op == 14:
                    vals = struct.unpack_from("!13f", buf, pos); pos += 52
                    cmds.append((op, vals))
                elif op == 15:
                    cmds.append((op, ()))
                elif op == 22:
                    sid, n = struct.unpack_from("!2i", buf, pos); pos += 8
                    path = buf[pos:pos + n].decode("utf-8"); pos += n
                    cmds.append((op, (sid, path)))
                elif op == 23:
                    vals = struct.unpack_from("!i2fi", buf, pos); pos += 16
                    cmds.append((op, vals))
                elif op == 28:
                    vals = struct.unpack_from("!4f", buf, pos); pos += 16
                    cmds.append((op, vals))
                elif op == 29:
                    cmds.append((op, ()))
                else:
                    raise AssertionError(f"Unexpected opcode {op} at byte {pos - 1}")
            return cmds

        reply = struct.pack(
            "!3i2i2f2i2f",
            1080, 2179, 2,
            Event.TOUCH_DOWN, 3, 120.5, 240.25,
            Event.TOUCH_MOVE, 3, 150.0, 260.75,
        )
        fake = FakeSocket(reply)

        eng = NativeEngine()
        eng._sock = fake
        eng.clear(0, 51, 255, 128)
        eng.color(255, 102, 0, 255)
        eng.fill_rect(12.5, 34.25, 120.0, 80.5)
        eng.fill_circle(50.0, 75.0, 22.5)
        eng.draw_text("Hello", 10.0, 20.0, 32.0)
        eng.begin_3d(60.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0)
        eng.draw_box_3d(7.0, 8.0, 9.0, 1.5, 2.5, 3.5, 10.0, 20.0, 30.0)
        eng.end_3d()
        eng.begin_shadow(1.0, 2.0, 3.0, 24.0)
        eng.end_shadow()
        sid = eng.load_sound("/sdcard/sfx.wav")
        eng.play_sound(sid, volume=0.75, rate=1.25, loop=2)
        eng.present()

        cmds = decode_stream(bytes(fake.sent))
        self.assertEqual([c[0] for c in cmds], [1, 2, 3, 12, 13, 14, 15, 28, 29, 22, 23, 4])

        # Verify exact field order and values (swapping x/y fails this!)
        cr, cg, cb, ca = cmds[0][1]
        self.assertAlmostEqual(cr, 0.0)
        self.assertAlmostEqual(cg, 51 / 255.0, places=5)
        self.assertAlmostEqual(cb, 1.0)
        self.assertAlmostEqual(ca, 128 / 255.0, places=5)

        fx, fy, fw, fh, fr, fg, fb, fa = cmds[1][1]
        self.assertEqual((fx, fy, fw, fh), (12.5, 34.25, 120.0, 80.5))
        self.assertAlmostEqual(fr, 1.0)
        self.assertAlmostEqual(fg, 102 / 255.0, places=5)
        self.assertAlmostEqual(fb, 0.0)
        self.assertAlmostEqual(fa, 1.0)

        cx, cy, rad = cmds[2][1][:3]
        self.assertEqual((cx, cy, rad), (50.0, 75.0, 22.5))

        tx, ty, tsz = cmds[3][1][:3]
        tstr = cmds[3][1][7]
        self.assertEqual((tx, ty, tsz, tstr), (10.0, 20.0, 32.0, "Hello"))

        self.assertEqual(cmds[4][1], (60.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0))
        self.assertEqual(cmds[5][1][:9], (7.0, 8.0, 9.0, 1.5, 2.5, 3.5, 10.0, 20.0, 30.0))
        self.assertEqual(cmds[7][1], (1.0, 2.0, 3.0, 24.0))
        self.assertEqual(cmds[9][1], (sid, "/sdcard/sfx.wav"))
        self.assertEqual(cmds[10][1], (sid, 0.75, 1.25, 2))

        self.assertEqual(eng.size(), (1080, 2179))
        evs = eng.poll_events()
        self.assertEqual(len(evs), 2)
        self.assertEqual(evs[0], Event(Event.TOUCH_DOWN, 3, 120.5, 240.25))
        self.assertEqual(evs[1], Event(Event.TOUCH_MOVE, 3, 150.0, 260.75))
        self.assertEqual(eng.poll_events(), [])


if __name__ == "__main__":
    unittest.main()
