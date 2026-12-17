import io
import unittest
from contextlib import nullcontext
from unittest.mock import Mock

from touchmic import FRAME, HELLO, READY, SAMPLES, STEREO, choose_output, receive, stereo


class ReceiverTest(unittest.TestCase):
    def test_interpolation_and_channel_order(self):
        frame = SAMPLES.pack(*([-300] * 320))
        output, last = stereo(frame, 0)
        self.assertEqual(len(output), 3840)
        self.assertEqual(STEREO.unpack(output)[:6], (-100, -100, -200, -200, -300, -300))
        self.assertEqual(last, -300)

    def test_handshake_frames_and_heartbeat(self):
        sent = []
        port = Mock()
        frame = FRAME + SAMPLES.pack(*range(320))
        port.read = io.BytesIO(b"old" + HELLO + frame * 20 + FRAME + b"x").read
        port.write = sent.append
        output = Mock()
        receive(port, lambda: nullcontext(output))
        self.assertEqual(sent, [READY, b"\x06", b"\x06"])
        self.assertEqual(output.write.call_count, 20)

    def test_no_handshake_until_audio_open(self):
        port = Mock()
        port.read = io.BytesIO(HELLO).read
        with self.assertRaises(OSError):
            receive(port, Mock(side_effect=OSError))
        port.write.assert_not_called()

    def test_fail_closed_without_loopback(self):
        devices = [dict(name="Speakers", max_output_channels=2)]
        with self.assertRaises(SystemExit):
            choose_output(devices, None)
        for name in ("BlackHole 2ch", "CABLE Input (VB-Audio Virtual Cable)"):
            self.assertEqual(choose_output(devices + [dict(name=name, max_output_channels=2)], None), 1)

    def test_output_failure_stops_heartbeat(self):
        sent = []
        port = Mock()
        port.read = io.BytesIO(HELLO + (FRAME + bytes(640)) * 10).read
        port.write = sent.append
        output = Mock()
        output.write.side_effect = OSError
        with self.assertRaises(OSError):
            receive(port, lambda: nullcontext(output))
        self.assertEqual(sent, [READY])


if __name__ == "__main__":
    unittest.main()
