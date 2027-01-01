import os
import unittest
from pycompose.backends.registry import detect_runtime_backend
from pycompose.native import NativeEngine


class TestHostNeutral(unittest.TestCase):
    def test_explicit_socket_info_env_overrides_pystudio(self) -> None:
        eng = NativeEngine.__new__(NativeEngine)
        old = os.environ.get("PYCOMPOSE_SOCKET_INFO")
        os.environ["PYCOMPOSE_SOCKET_INFO"] = "/custom/host/gpu.info"
        try:
            self.assertEqual(eng._info_path(), "/custom/host/gpu.info")
        finally:
            if old is None:
                os.environ.pop("PYCOMPOSE_SOCKET_INFO", None)
            else:
                os.environ["PYCOMPOSE_SOCKET_INFO"] = old

    def test_generic_host_dir_env_supported(self) -> None:
        eng = NativeEngine.__new__(NativeEngine)
        old_info = os.environ.pop("PYCOMPOSE_SOCKET_INFO", None)
        old_ps = os.environ.pop("PYSTUDIO_ENV_DIR", None)
        old_hd = os.environ.get("PYCOMPOSE_HOST_DIR")
        os.environ["PYCOMPOSE_HOST_DIR"] = "/custom/runner"
        try:
            self.assertTrue(str(eng._info_path()).startswith("/custom/runner"))
        finally:
            if old_info is not None:
                os.environ["PYCOMPOSE_SOCKET_INFO"] = old_info
            if old_ps is not None:
                os.environ["PYSTUDIO_ENV_DIR"] = old_ps
            if old_hd is None:
                os.environ.pop("PYCOMPOSE_HOST_DIR", None)
            else:
                os.environ["PYCOMPOSE_HOST_DIR"] = old_hd

    def test_android_and_native_backend_aliases(self) -> None:
        self.assertEqual(detect_runtime_backend("android"), "pystudio")
        self.assertEqual(detect_runtime_backend("native"), "pystudio")


if __name__ == "__main__":
    unittest.main()
