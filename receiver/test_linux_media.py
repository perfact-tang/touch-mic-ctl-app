import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import linux_media


class LinuxMediaTest(unittest.TestCase):
    @patch("linux_media._capture_via_portal", return_value=b"\x89PNG\r\n\x1a\nportal")
    @patch("linux_media._capture_via_gnome_shell", return_value=None)
    @patch("linux_media.shutil.which", return_value=None)
    def test_wayland_screenshot_uses_portal_when_cli_missing(self, _which, _gnome, portal):
        with patch.dict(os.environ, {"WAYLAND_DISPLAY": "wayland-0"}, clear=True):
            data = linux_media.capture_screenshot()
        self.assertEqual(data, b"\x89PNG\r\n\x1a\nportal")
        portal.assert_called_once()

    @patch("linux_media.time.sleep")
    @patch("linux_media.subprocess.run")
    @patch("linux_media.shutil.which")
    def test_stage_image_falls_back_from_wl_copy_to_xclip(self, which, run, _sleep):
        which.side_effect = lambda name: f"/usr/bin/{name}" if name in ("wl-copy", "xclip") else None
        run.side_effect = [OSError("wl-copy failed"), None]
        png = b"\x89PNG\r\n\x1a\nfake"
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0"}, clear=True):
                saved, ok = linux_media.stage_image(png, "png", base_dir=Path(tmp))
            self.assertTrue(saved.is_file())
            self.assertTrue(ok)
            self.assertEqual(run.call_count, 2)
            self.assertEqual(run.call_args_list[0].args[0][0], "wl-copy")
            self.assertEqual(run.call_args_list[1].args[0][0], "xclip")


if __name__ == "__main__":
    unittest.main()
