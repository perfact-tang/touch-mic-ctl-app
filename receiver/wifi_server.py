"""LAN Wi-Fi discovery, PIN/token authentication, and TCP control/audio/text server."""
import json
import os
from pathlib import Path
import secrets
import socket
import struct
import threading

from touchmic import receive

DISCOVERY_PORT = 47821
CONTROL_PORT = 47822
SCAN_MAGIC = b"TMC1SCAN"
CTRL_MAGIC = b"TMC1WIF1"
TEXT_MAGIC = b"TMC1WTXT"
MIC_MAGIC = b"TMC1WMIC"
SCR_MAGIC = b"TMC1WSCR"
PIC_MAGIC = b"TMC1WPIC"
AUTH_OK = b"TMC1AUTH"
AUTH_DENY = b"TMC1DENY"

PKT_MOUSE = 1
PKT_KEY = 2
PKT_RELEASE = 3
PKT_PING = 4

MOUSE_FMT = struct.Struct("!Bhhhh")
KEY_FMT = struct.Struct("!HBB")
MAX_TOKENS = 32


class StreamPort:
    """File-like adapter over a TCP socket for touchmic.receive."""

    def __init__(self, sock):
        self.sock = sock

    def read(self, n):
        data = bytearray()
        while len(data) < n:
            chunk = self.sock.recv(n - len(data))
            if not chunk:
                raise EOFError("Wi-Fi connection closed")
            data.extend(chunk)
        return bytes(data)

    def write(self, data):
        self.sock.sendall(data)

    def flush(self):
        pass


class WifiConfig:
    """Persists device ID, trusted client tokens, and Wi-Fi scan preference."""

    def __init__(self, directory):
        self.dir = Path(directory)
        self.id_file = self.dir / "wifi_id.txt"
        self.tokens_file = self.dir / "wifi_tokens.json"
        self.enabled_file = self.dir / "wifi_enabled.txt"
        self._lock = threading.Lock()
        self.device_id = self._load_id()
        self.tokens = self._load_tokens()

    def _load_id(self):
        try:
            value = self.id_file.read_text(encoding="utf-8").strip()
            if value.startswith("wifi:") and len(value) >= 17:
                return value
        except OSError:
            pass
        value = "wifi:" + secrets.token_hex(6)
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            self.id_file.write_text(value, encoding="utf-8")
        except OSError:
            pass
        return value

    def _load_tokens(self):
        try:
            data = json.loads(self.tokens_file.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return [str(x) for x in data if isinstance(x, str) and len(x) >= 16][-MAX_TOKENS:]
        except (OSError, ValueError):
            pass
        return []

    def is_enabled(self):
        try:
            return self.enabled_file.read_text(encoding="utf-8").strip() == "1"
        except OSError:
            return False

    def set_enabled(self, value):
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            self.enabled_file.write_text("1" if value else "0", encoding="utf-8")
        except OSError:
            pass

    def has_token(self, token):
        with self._lock:
            return bool(token) and token in self.tokens

    def issue_token(self):
        token = secrets.token_hex(16)
        with self._lock:
            self.tokens = (self.tokens + [token])[-MAX_TOKENS:]
            try:
                self.dir.mkdir(parents=True, exist_ok=True)
                self.tokens_file.write_text(json.dumps(self.tokens), encoding="utf-8")
            except OSError:
                pass
        return token


class WifiServer:
    """Runs UDP LAN discovery responder and TCP control/text/audio server."""

    def __init__(
        self,
        os_name,
        config_dir,
        injector,
        make_stream,
        stage_text,
        switcher=None,
        mono=False,
        on_status=None,
        discovery_port=DISCOVERY_PORT,
        control_port=CONTROL_PORT,
        capture_screen=None,
        stage_image=None,
    ):
        self.os_name = os_name
        self.config = WifiConfig(config_dir)
        self.injector = injector
        self.make_stream = make_stream
        self.stage_text = stage_text
        self.switcher = switcher
        self.mono = mono
        self.on_status = on_status
        self.discovery_port = discovery_port
        self.control_port = control_port
        self.capture_screen = capture_screen
        self.stage_image = stage_image
        self.pin = f"{secrets.randbelow(1_000_000):06d}"
        self.hostname = socket.gethostname() or f"TouchMic-{os_name}"
        self._stop = threading.Event()
        self._udp = None
        self._tcp = None
        self._threads = []
        self._clients = set()
        self._clients_lock = threading.Lock()
        self._control_lock = threading.Lock()
        self._active_control = None
        self._running = False

    @property
    def running(self):
        return self._running

    def start(self):
        if self._running:
            return
        self._stop.clear()
        self.pin = f"{secrets.randbelow(1_000_000):06d}"

        tcp = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        tcp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        tcp.bind(("0.0.0.0", self.control_port))
        tcp.listen(8)
        tcp.settimeout(1.0)
        self.control_port = tcp.getsockname()[1]

        udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        udp.bind(("0.0.0.0", self.discovery_port))
        udp.settimeout(1.0)
        self.discovery_port = udp.getsockname()[1]

        self._tcp = tcp
        self._udp = udp
        self._running = True

        t_udp = threading.Thread(target=self._udp_loop, daemon=True, name="TouchMic-WiFi-UDP")
        t_tcp = threading.Thread(target=self._tcp_loop, daemon=True, name="TouchMic-WiFi-TCP")
        self._threads = [t_udp, t_tcp]
        t_udp.start()
        t_tcp.start()

    def stop(self):
        if not self._running:
            return
        self._running = False
        self._stop.set()
        for s in (self._udp, self._tcp):
            if s is not None:
                try:
                    s.close()
                except OSError:
                    pass
        self._udp = None
        self._tcp = None
        with self._clients_lock:
            clients = list(self._clients)
        for c in clients:
            try:
                c.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                c.close()
            except OSError:
                pass
        for t in self._threads:
            t.join(timeout=2.0)
        self._threads = []
        try:
            self.injector.release()
        except Exception:
            pass

    def _notify(self, key, suffix=""):
        if self.on_status:
            try:
                self.on_status(key, suffix)
            except Exception:
                pass

    def _announcement(self):
        return json.dumps(
            {
                "magic": "TMC1HOST",
                "id": self.config.device_id,
                "name": self.hostname,
                "os": self.os_name,
                "port": self.control_port,
                "version": "1.4.0",
            },
            separators=(",", ":"),
        ).encode("utf-8")

    def _udp_loop(self):
        while not self._stop.is_set():
            udp = self._udp
            if udp is None:
                break
            try:
                data, addr = udp.recvfrom(256)
            except TimeoutError:
                continue
            except OSError:
                break
            if data.strip() == SCAN_MAGIC:
                try:
                    udp.sendto(self._announcement(), addr)
                except OSError:
                    pass

    def _tcp_loop(self):
        while not self._stop.is_set():
            tcp = self._tcp
            if tcp is None:
                break
            try:
                client, addr = tcp.accept()
            except TimeoutError:
                continue
            except OSError:
                break
            try:
                client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except OSError:
                pass
            with self._clients_lock:
                self._clients.add(client)
            threading.Thread(
                target=self._handle_client,
                args=(client, addr),
                daemon=True,
                name="TouchMic-WiFi-Client",
            ).start()

    def _handle_client(self, client, addr):
        port = StreamPort(client)
        is_control = False
        try:
            client.settimeout(5.0)
            magic = port.read(8)
            if magic == CTRL_MAGIC:
                auth_len = port.read(1)[0]
                auth = port.read(auth_len).decode("utf-8", errors="strict")
                name_len = port.read(1)[0]
                peer_name = port.read(name_len).decode("utf-8", errors="replace").strip() or addr[0]
                token = self._authenticate(auth)
                if not token:
                    port.write(AUTH_DENY)
                    return
                port.write(AUTH_OK + bytes([len(token)]) + token.encode("ascii"))
                is_control = True
                self._serve_control(client, port, peer_name)
            elif magic in (TEXT_MAGIC, MIC_MAGIC, SCR_MAGIC, PIC_MAGIC):
                tok_len = port.read(1)[0]
                token = port.read(tok_len).decode("ascii", errors="strict")
                if not self.config.has_token(token):
                    port.write(AUTH_DENY)
                    return
                if magic in (SCR_MAGIC, PIC_MAGIC):
                    client.settimeout(20.0)
                receive(
                    port,
                    self.make_stream,
                    self.stage_text,
                    self.switcher,
                    mono=self.mono,
                    capture_screen=self.capture_screen,
                    stage_image=self.stage_image,
                )
        except (EOFError, OSError, UnicodeError, ValueError):
            pass
        finally:
            if is_control:
                with self._control_lock:
                    if self._active_control is client:
                        self._active_control = None
                try:
                    self.injector.release()
                except Exception:
                    pass
                self._notify("wifi_ready", f" · PIN {self.pin}")
            with self._clients_lock:
                self._clients.discard(client)
            try:
                client.close()
            except OSError:
                pass

    def _authenticate(self, auth):
        if auth.startswith("PIN:"):
            if secrets.compare_digest(auth[4:], self.pin):
                return self.config.issue_token()
            return None
        if auth.startswith("TOK:"):
            tok = auth[4:]
            if self.config.has_token(tok):
                return tok
            return None
        return None

    def _serve_control(self, client, port, peer_name):
        with self._control_lock:
            previous = self._active_control
            self._active_control = client
        if previous is not None and previous is not client:
            try:
                previous.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                previous.close()
            except OSError:
                pass

        client.settimeout(15.0)
        self._notify("wifi_connected", peer_name)
        while not self._stop.is_set():
            pkt_type = port.read(1)[0]
            if pkt_type == PKT_MOUSE:
                button, dx, dy, wheel, pan = MOUSE_FMT.unpack(port.read(MOUSE_FMT.size))
                self.injector.mouse(button, dx, dy, wheel, pan)
            elif pkt_type == PKT_KEY:
                mods, usage, repeat = KEY_FMT.unpack(port.read(KEY_FMT.size))
                self.injector.key(mods, usage, max(1, min(repeat, 20)))
            elif pkt_type == PKT_RELEASE:
                self.injector.release()
            elif pkt_type == PKT_PING:
                port.write(bytes([PKT_PING]))
            else:
                break
