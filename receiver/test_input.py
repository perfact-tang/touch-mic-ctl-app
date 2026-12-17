import io
import unittest
from contextlib import nullcontext
from unittest.mock import Mock, call

from touchmic import receive, TEXT, FRAME, HELLO, READY
from windows_input import endpoint_plan


def message(text):
    data = text.encode("utf-8")
    return TEXT + len(data).to_bytes(4, "big") + data


class InputTest(unittest.TestCase):
    def setUp(self):
        self.port, self.stage, self.switcher = Mock(), Mock(), Mock()
        self.out = Mock()
        self.stream = Mock(return_value=nullcontext(self.out))

    def run_input(self, data):
        self.port.read = io.BytesIO(data).read
        receive(self.port, self.stream, self.stage, self.switcher)
        return [args[0][0] for args in self.port.write.call_args_list]

    def test_utf8_no_audio_dependency(self):
        text = "中文\n日本語 🍊"
        self.assertEqual(self.run_input(message(text)), [b"TMC1INP!", b"TMC1PST!"])
        self.stage.assert_called_once_with(text)
        self.stream.assert_not_called()
        self.switcher.signal.assert_not_called()

    def test_reject_invalid_length_encoding_and_nul(self):
        for size, payload in [(0,b""), (16385,b"x"*16385), (3,b"x"), (1,b"\xff"), (1,b"\0")]:
            self.port.reset_mock()
            self.assertEqual(self.run_input(TEXT + size.to_bytes(4,"big") + payload), [b"TMC1INP!"])
        self.stage.assert_not_called()

    def test_no_paste_after_clipboard_error(self):
        self.stage.side_effect = OSError
        self.assertEqual(self.run_input(message("hi")), [b"TMC1INP!"])

    def test_mic_to_keyboard_without_port_timeout(self):
        silence = FRAME + bytes(640)
        sound = FRAME + b"\1" * 640
        replies = self.run_input(HELLO + silence + sound * 3 + message("ok"))
        self.assertEqual(replies, [READY, b"TMC1INP!", b"TMC1PST!"])
        self.assertEqual(self.switcher.signal.call_args_list, [call("start"),call("sound"),call("stop")])
        self.stage.assert_called_once_with("ok")

    def test_silence_never_prompts_to_start(self):
        self.run_input(HELLO + FRAME + bytes(640))
        self.assertEqual(self.switcher.signal.call_args_list, [call("start"), call("stop")])

    def test_stop_after_error(self):
        self.out.write.side_effect = OSError
        with self.assertRaises(OSError):
            self.run_input(HELLO + FRAME + bytes(640))
        self.switcher.signal.assert_called_with("stop")

    def test_switch_only_when_relevant(self):
        d = {"mic":"内置", "usb":"耳麦", "virtual":"CABLE Output (VB-Audio Virtual Cable)"}
        self.assertEqual(endpoint_plan(d,"usb",None,True),"virtual")
        self.assertIsNone(endpoint_plan(d,"virtual","usb",True))
        self.assertEqual(endpoint_plan(d,"virtual","usb",False),"usb")
        self.assertIsNone(endpoint_plan(d,"mic","usb",False))
        self.assertEqual(endpoint_plan(d,"virtual","removed",False),"")
        del d["usb"]
        self.assertEqual(endpoint_plan(d,"virtual","usb",False),"mic")
        del d["virtual"]
        self.assertIsNone(endpoint_plan(d,"mic",None,True))
