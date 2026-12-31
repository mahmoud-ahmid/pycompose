"""Behavioral & contract tests for PyCompose standalone backends and protocol helpers."""

import os
import tempfile
import unittest
import warnings
from pathlib import Path

import pycompose
from pycompose.backends import (
    available_backends,
    create_engine,
    detect_runtime_backend,
)
from pycompose.backends.desktop_gl import DesktopGLEngine
from pycompose.backends.pystudio import is_pystudio_available
from pycompose.backends.registry import NullHeadlessEngine
from pycompose.native import (
    DEFAULT_SOCKET_TIMEOUT,
    MAX_PRESENT_EVENTS,
    PROTOCOL_VERSION,
    NativeEngine,
    safe_utf8_bytes,
)


def _public_methods(cls) -> set[str]:
    return {
        name for name, val in vars(cls).items()
        if not name.startswith("_") and callable(val)
    }


class TestStandaloneBackends(unittest.TestCase):
    def test_version_and_all_exports(self):
        self.assertEqual(pycompose.__version__, "0.4.0a2")
        for sym in ("available_backends", "create_engine", "detect_runtime_backend"):
            self.assertIn(sym, pycompose.__all__)
            self.assertTrue(hasattr(pycompose, sym))

    def test_backends_init_exists(self):
        self.assertTrue(Path("pycompose/backends/__init__.py").is_file())

    def test_available_backends_lists_all(self):
        names = {b.name for b in available_backends()}
        self.assertEqual(names, {"pystudio", "desktop_gl", "desktop_tk", "headless"})

    def test_explicit_headless_runs_quickstart_loop(self):
        self.assertEqual(detect_runtime_backend("headless"), "headless")
        eng = create_engine("headless")
        self.assertIsInstance(eng, NullHeadlessEngine)
        drawn = []
        eng.run(
            update=lambda dt, evs: drawn.append(("u", dt)),
            draw=lambda e: (
                e.clear(11, 17, 32, 255),
                e.color(56, 189, 248, 255),
                e.fill_round_rect(40, 80, 260, 72, 20),
                e.draw_text("Hello", 72, 102, 24),
                drawn.append(("d", e.draw_calls)),
            ),
            title="Test",
            fullscreen=False,
        )
        self.assertEqual(drawn[0][0], "u")
        self.assertGreaterEqual(drawn[1][1], 4)

    def test_env_override_and_invalid_backend(self):
        old = os.environ.get("PYCOMPOSE_BACKEND")
        try:
            os.environ["PYCOMPOSE_BACKEND"] = "headless"
            self.assertEqual(detect_runtime_backend(), "headless")
        finally:
            if old is None:
                os.environ.pop("PYCOMPOSE_BACKEND", None)
            else:
                os.environ["PYCOMPOSE_BACKEND"] = old
        with self.assertRaises(ValueError):
            detect_runtime_backend("nonexistent_gpu")

    def test_pystudio_env_dir_without_socket_is_false(self):
        old = os.environ.get("PYSTUDIO_ENV_DIR")
        with tempfile.TemporaryDirectory() as td:
            try:
                os.environ["PYSTUDIO_ENV_DIR"] = td
                self.assertFalse(is_pystudio_available())
            finally:
                if old is None:
                    os.environ.pop("PYSTUDIO_ENV_DIR", None)
                else:
                    os.environ["PYSTUDIO_ENV_DIR"] = old

    def test_desktop_gl_draw_text_warns_once(self):
        eng = DesktopGLEngine()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            eng.draw_text("Hello", 10, 10, 20)
            eng.draw_text("World", 10, 40, 20)
        self.assertEqual(len(caught), 1)
        self.assertTrue(issubclass(caught[0].category, RuntimeWarning))

    def test_protocol_constants_and_safe_utf8_truncation(self):
        self.assertEqual(PROTOCOL_VERSION, 1)
        self.assertGreater(DEFAULT_SOCKET_TIMEOUT, 0)
        self.assertEqual(MAX_PRESENT_EVENTS, 10_000)
        arabic = "مرحبا بالعالم 🚀" * 10
        out = safe_utf8_bytes(arabic, max_bytes=15)
        self.assertLessEqual(len(out), 15)
        # Must decode cleanly without UnicodeDecodeError
        decoded = out.decode("utf-8")
        self.assertTrue(arabic.startswith(decoded))

    def test_native_api_parity(self):
        self.assertEqual(_public_methods(NativeEngine) - _public_methods(NullHeadlessEngine), set())
        self.assertEqual(_public_methods(NativeEngine) - _public_methods(DesktopGLEngine), set())


    def test_native_has_no_settimeout_none(self):
        src = Path("pycompose/native.py").read_text(encoding="utf-8")
        self.assertNotIn("settimeout(None)", src)
        self.assertIn("settimeout(DEFAULT_SOCKET_TIMEOUT)", src)
        self.assertNotIn("_read_handshake", src)

    def test_present_rejects_absurd_event_count(self):
        import struct

        class FakeSock:
            def __init__(self, payload: bytes) -> None:
                self._data = payload
                self._pos = 0
                self.sent = bytearray()

            def sendall(self, b) -> None:
                self.sent.extend(b)

            def recv(self, n: int) -> bytes:
                chunk = self._data[self._pos : self._pos + n]
                self._pos += len(chunk)
                return chunk

        for bad_count in (-1, MAX_PRESENT_EVENTS + 1, 999_999):
            eng = NativeEngine()
            eng._sock = FakeSock(struct.pack("!3i", 720, 1280, bad_count))
            with self.assertRaises(ValueError):
                eng.present()

    def test_draw_text_and_load_sound_safe_utf8(self):
        import struct

        eng = NativeEngine()
        long_ar = "اختبار نص عربي 🚀 " * 400
        eng.draw_text(long_ar, 0, 0, 24)
        _, _, _, _, _, _, _, _, raw_len = struct.unpack("!B7fi", eng._buf[:33])
        payload = bytes(eng._buf[33 : 33 + raw_len])
        self.assertLessEqual(raw_len, 4096)
        self.assertTrue(long_ar.startswith(payload.decode("utf-8")))

        eng._buf.clear()
        long_path = "/tmp/" + ("مجلد_" * 600) + ".wav"
        eng.load_sound(long_path)
        _, _, plen = struct.unpack("!B2i", eng._buf[:9])
        ppayload = bytes(eng._buf[9 : 9 + plen])
        self.assertLessEqual(plen, 2048)
        self.assertTrue(long_path.startswith(ppayload.decode("utf-8")))

if __name__ == "__main__":
    unittest.main()
