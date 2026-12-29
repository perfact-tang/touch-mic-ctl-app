import contextlib
import json
import socket
import struct
import tempfile
import unittest
from unittest.mock import Mock

from media_store import save_received_image
from touchmic import FRAME, HELLO, IMG_OK, IMG_SAVED, PICTURE, READY, SAMPLES, SCREENSHOT
from wifi_server import (
    AUTH_DENY,
    AUTH_OK,
    CTRL_MAGIC,
    KEY_FMT,
    MIC_MAGIC,
    MOUSE_FMT,
    PIC_MAGIC,
    PKT_KEY,
    PKT_MOUSE,
    PKT_PING,
    PKT_RELEASE,
    SCAN_MAGIC,
    SCR_MAGIC,
    TEXT_MAGIC,
    WifiServer,
)


def recv_exact(sock, n):
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise EOFError()
        buf.extend(chunk)
    return bytes(buf)


class WifiServerTest(unittest.TestCase):
    def test_discovery_auth_control_text_and_audio(self):
        injector = Mock()
        staged = []
        audio_out = Mock()
        with tempfile.TemporaryDirectory() as tmp:
            server = WifiServer(
                "Windows",
                tmp,
                injector,
                lambda: contextlib.nullcontext(audio_out),
                staged.append,
                discovery_port=0,
                control_port=0,
            )
            server.start()
            try:
                # 1. UDP discovery
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                    udp.settimeout(2.0)
                    udp.sendto(SCAN_MAGIC, ("127.0.0.1", server.discovery_port))
                    raw, _ = udp.recvfrom(1024)
                info = json.loads(raw.decode("utf-8"))
                self.assertEqual(info["magic"], "TMC1HOST")
                self.assertEqual(info["os"], "Windows")
                self.assertEqual(info["port"], server.control_port)
                self.assertTrue(info["id"].startswith("wifi:"))

                # 2. Wrong PIN rejected
                with socket.create_connection(("127.0.0.1", server.control_port), timeout=2.0) as s:
                    auth = b"PIN:000000" if server.pin != "000000" else b"PIN:999999"
                    s.sendall(CTRL_MAGIC + bytes([len(auth)]) + auth + b"\x04Test")
                    self.assertEqual(recv_exact(s, 8), AUTH_DENY)

                # 3. Valid PIN -> token issued + mouse/key/ping/release
                with socket.create_connection(("127.0.0.1", server.control_port), timeout=2.0) as s:
                    auth = f"PIN:{server.pin}".encode("ascii")
                    s.sendall(CTRL_MAGIC + bytes([len(auth)]) + auth + b"\x05Phone")
                    self.assertEqual(recv_exact(s, 8), AUTH_OK)
                    tok_len = recv_exact(s, 1)[0]
                    token = recv_exact(s, tok_len).decode("ascii")
                    self.assertGreaterEqual(len(token), 16)

                    s.sendall(bytes([PKT_MOUSE]) + MOUSE_FMT.pack(1, 12, -5, 2, -1))
                    s.sendall(bytes([PKT_KEY]) + KEY_FMT.pack(1, 6, 2))
                    s.sendall(bytes([PKT_RELEASE]))
                    s.sendall(bytes([PKT_PING]))
                    self.assertEqual(recv_exact(s, 1), bytes([PKT_PING]))

                injector.mouse.assert_called_with(1, 12, -5, 2, -1)
                injector.key.assert_called_with(1, 6, 2)
                self.assertGreaterEqual(injector.release.call_count, 1)

                # 4. Reconnect with saved token
                with socket.create_connection(("127.0.0.1", server.control_port), timeout=2.0) as s:
                    auth = f"TOK:{token}".encode("ascii")
                    s.sendall(CTRL_MAGIC + bytes([len(auth)]) + auth + b"\x05Phone")
                    self.assertEqual(recv_exact(s, 8), AUTH_OK)

                # 5. Text channel over Wi-Fi
                with socket.create_connection(("127.0.0.1", server.control_port), timeout=2.0) as s:
                    tok_b = token.encode("ascii")
                    payload = "你好 Wi-Fi".encode("utf-8")
                    s.sendall(TEXT_MAGIC + bytes([len(tok_b)]) + tok_b + b"TMC1TXT!")
                    self.assertEqual(recv_exact(s, 8), b"TMC1INP!")
                    s.sendall(struct.pack(">I", len(payload)) + payload)
                    self.assertEqual(recv_exact(s, 8), b"TMC1PST!")
                self.assertEqual(staged, ["你好 Wi-Fi"])

                # 6. Audio channel over Wi-Fi
                with socket.create_connection(("127.0.0.1", server.control_port), timeout=2.0) as s:
                    tok_b = token.encode("ascii")
                    frame = FRAME + SAMPLES.pack(*([100] * 320))
                    s.sendall(MIC_MAGIC + bytes([len(tok_b)]) + tok_b + HELLO)
                    self.assertEqual(recv_exact(s, 8), READY)
                    s.sendall(frame * 10)
                    self.assertEqual(recv_exact(s, 1), b"\x06")
                self.assertEqual(audio_out.write.call_count, 10)
            finally:
                server.stop()

    def test_wifi_screenshot_and_image_upload(self):
        injector = Mock()
        fake_shot = b"\xff\xd8\xff\xe0FAKEJPEGDATA"
        uploaded_img = b"\x89PNG\r\n\x1a\nFAKEPNG"
        clipboard_flag = [True]

        with tempfile.TemporaryDirectory() as tmp:
            def stage_img(data, ext):
                saved = save_received_image(data, ext, base_dir=tmp)
                return saved, clipboard_flag[0]

            server = WifiServer(
                "Windows",
                tmp,
                injector,
                lambda: contextlib.nullcontext(Mock()),
                lambda _: None,
                discovery_port=0,
                control_port=0,
                capture_screen=lambda: fake_shot,
                stage_image=stage_img,
            )
            server.start()
            try:
                token = server.config.issue_token()
                tok_b = token.encode("ascii")

                # 1. Screenshot capture over Wi-Fi
                with socket.create_connection(("127.0.0.1", server.control_port), timeout=2.0) as s:
                    s.sendall(SCR_MAGIC + bytes([len(tok_b)]) + tok_b + SCREENSHOT)
                    self.assertEqual(recv_exact(s, 8), IMG_OK)
                    size = struct.unpack(">I", recv_exact(s, 4))[0]
                    self.assertEqual(recv_exact(s, size), fake_shot)

                # 2. Image upload with clipboard OK -> TMC1PST! + saved to folder
                with socket.create_connection(("127.0.0.1", server.control_port), timeout=2.0) as s:
                    s.sendall(PIC_MAGIC + bytes([len(tok_b)]) + tok_b + PICTURE)
                    self.assertEqual(recv_exact(s, 8), b"TMC1INP!")
                    s.sendall(b"\x03png" + struct.pack(">I", len(uploaded_img)) + uploaded_img)
                    self.assertEqual(recv_exact(s, 8), b"TMC1PST!")

                # 3. Image upload when clipboard fails -> TMC1SAV! + still saved to folder
                clipboard_flag[0] = False
                with socket.create_connection(("127.0.0.1", server.control_port), timeout=2.0) as s:
                    s.sendall(PIC_MAGIC + bytes([len(tok_b)]) + tok_b + PICTURE)
                    self.assertEqual(recv_exact(s, 8), b"TMC1INP!")
                    s.sendall(b"\x03jpg" + struct.pack(">I", len(fake_shot)) + fake_shot)
                    self.assertEqual(recv_exact(s, 8), IMG_SAVED)

                from pathlib import Path
                saved_files = sorted(Path(tmp).glob("TouchMic-*.*"))
                self.assertEqual(len(saved_files), 2)
                self.assertEqual({f.read_bytes() for f in saved_files}, {uploaded_img, fake_shot})
            finally:
                server.stop()


if __name__ == "__main__":
    unittest.main()
