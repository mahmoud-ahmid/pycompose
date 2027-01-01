import unittest
from pycompose.native import NativeEngine


class TestCoreRegressions(unittest.TestCase):
    def _dummy_engine(self) -> NativeEngine:
        eng = NativeEngine.__new__(NativeEngine)
        eng._buf = bytearray()
        eng._next_tex = 1
        eng._sock = None
        eng._t0 = 0.0
        eng._running = True
        eng.poll_events = lambda: []
        eng.present = lambda: None
        eng.init = lambda *a, **kw: None
        eng.quit = lambda: None
        return eng

    def test_load_texture_rejects_short_buffer(self) -> None:
        eng = self._dummy_engine()
        with self.assertRaises(ValueError):
            eng.load_texture(b"\x00\x01\x02", 10, 10)
        self.assertEqual(len(eng._buf), 0)

    def test_load_texture_repeat_rejects_short_buffer(self) -> None:
        eng = self._dummy_engine()
        with self.assertRaises(ValueError):
            eng.load_texture_repeat(b"\x00\x01\x02", 10, 10)
        self.assertEqual(len(eng._buf), 0)

    def test_load_texture_accepts_valid_rgba(self) -> None:
        eng = self._dummy_engine()
        tid = eng.load_texture(bytes(2 * 2 * 4), 2, 2)
        self.assertEqual(tid, 1)

    def test_run_does_not_swallow_file_not_found(self) -> None:
        eng = self._dummy_engine()

        def boom_update(dt, evs):
            raise FileNotFoundError("missing asset")

        with self.assertRaises(FileNotFoundError):
            eng.run(boom_update, lambda _e: None)

    def test_set_orientation_accepts_int_and_str(self) -> None:
        eng = self._dummy_engine()
        eng.set_orientation(1)
        eng.set_orientation("portrait")
        self.assertGreater(len(eng._buf), 0)


if __name__ == "__main__":
    unittest.main()
