import contextlib
import socket
import unittest
from unittest.mock import Mock, patch

from linux_receiver import Interface, Port, SOURCE, stage_text
from touchmic import FRAME, HELLO, READY, TEXT, receive


class LinuxTest(unittest.TestCase):
    def test_rfcomm_mono_and_text(self):
        pcm = (b"\x33\x04" * 320)
        text = "测试 🍊".encode()
        stream, stage = Mock(), Mock()
        left, right = socket.socketpair()
        with left, right:
            left.settimeout(1)
            right.settimeout(1)
            left.sendall(HELLO + (FRAME + pcm)*10 + TEXT + len(text).to_bytes(4,"big") + text)
            receive(Port(right), lambda: contextlib.nullcontext(stream), stage, mono=True)
            self.assertEqual(left.recv(25),READY+b"\x06TMC1INP!TMC1PST!")
            self.assertEqual(stream.write.call_count,10)
            stream.write.assert_called_with(pcm)
            stage.assert_called_once_with(text.decode())

    def test_short_read(self):
        stream = Mock()
        stream.recv.side_effect = [b"x",b"y",b""]
        port = Port(stream)
        self.assertEqual(port.read(2), b"xy")
        with self.assertRaises(EOFError):
            port.read(1)

    @patch("linux_receiver.subprocess.run")
    def test_clipboard_no_shell(self, run):
        for env, program in [({"WAYLAND_DISPLAY":"w"},"wl-copy"),({"DISPLAY":":1"},"xclip")]:
            with patch.dict("os.environ",env,clear=True):
                stage_text("中文\n$HOME")
            self.assertEqual(run.call_args.args[0][0],program)
            self.assertEqual(run.call_args.kwargs["input"],"中文\n$HOME".encode())

    @patch("linux_receiver.pactl")
    @patch("linux_receiver.default_source")
    def test_change_requires_confirmation_and_same_source(self, current, pactl):
        mic = Mock()
        ui = Interface(Mock(),None,Mock(),mic,False)
        ui.prompts = True
        current.return_value = "mic"
        ui.update(0,"sound")
        ui.answer(False)
        pactl.assert_not_called()
        ui.update(0,"sound")
        current.return_value = "headset"
        ui.answer(True)
        pactl.assert_not_called()
        ui.update(0,"sound")
        ui.answer(True)
        pactl.assert_called_once_with("set-default-source",SOURCE)
        current.return_value = SOURCE
        ui.update(0,"stop")
        ui.answer(True)
        pactl.assert_called_with("set-default-source","headset")

    def test_close_hides_to_tray_when_indicator_available(self):
        gtk = Mock()
        window = gtk.Window.return_value
        indicator = Mock()
        loop = Mock()
        ui = Interface(Mock(), gtk, loop, Mock(), False, indicator_module=indicator)
        self.assertIsNotNone(ui.tray)
        self.assertTrue(ui.hide_to_tray())
        window.hide.assert_called_once()
        loop.quit.assert_not_called()
        ui.present_window()
        window.present.assert_called_once()
        ui.quit()
        window.destroy.assert_called_once()
        loop.quit.assert_called_once()
