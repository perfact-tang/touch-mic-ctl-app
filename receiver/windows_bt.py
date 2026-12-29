"""Native Windows Bluetooth RFCOMM (SPP) discovery and server support."""
import ctypes
import ctypes.wintypes as wt
import re
import socket

AF_BTH = getattr(socket, "AF_BLUETOOTH", 32)
BTPROTO_RFCOMM = getattr(socket, "BTPROTO_RFCOMM", 3)
BT_PORT_ANY = 0xFFFFFFFF
NS_BTH = 16
RNRSERVICE_REGISTER = 0
RNRSERVICE_DELETE = 2

MAC_RE = re.compile(r"([0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5})")
COM_RE = re.compile(r"COM[1-9][0-9]{0,3}", re.IGNORECASE)
BT_PORT_KEYWORDS = ("BTH", "BLUETOOTH", "蓝牙", "ブルートゥース")


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wt.DWORD),
        ("Data2", wt.WORD),
        ("Data3", wt.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


# Standard Bluetooth Serial Port Profile (SPP) UUID: 00001101-0000-1000-8000-00805F9B34FB
SPP_GUID = _GUID(
    0x00001101,
    0x0000,
    0x1000,
    (ctypes.c_ubyte * 8)(0x80, 0x00, 0x00, 0x80, 0x5F, 0x9B, 0x34, 0xFB),
)


class _BLUETOOTH_FIND_RADIO_PARAMS(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD)]


class _BLUETOOTH_RADIO_INFO(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("address", ctypes.c_uint64),
        ("szName", wt.WCHAR * 248),
        ("ulClassofDevice", wt.ULONG),
        ("lmpSubversion", wt.USHORT),
        ("manufacturer", wt.USHORT),
    ]


class _SOCKADDR_BTH(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("addressFamily", wt.USHORT),
        ("btAddr", ctypes.c_uint64),
        ("serviceClassId", _GUID),
        ("port", wt.ULONG),
    ]


class _SOCKET_ADDRESS(ctypes.Structure):
    _fields_ = [
        ("lpSockaddr", ctypes.c_void_p),
        ("iSockaddrLength", ctypes.c_int),
    ]


class _CSADDR_INFO(ctypes.Structure):
    _fields_ = [
        ("LocalAddr", _SOCKET_ADDRESS),
        ("RemoteAddr", _SOCKET_ADDRESS),
        ("iSocketType", ctypes.c_int),
        ("iProtocol", ctypes.c_int),
    ]


class _WSAQUERYSETW(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("lpszServiceInstanceName", wt.LPWSTR),
        ("lpServiceClassId", ctypes.POINTER(_GUID)),
        ("lpVersion", ctypes.c_void_p),
        ("lpszComment", wt.LPWSTR),
        ("dwNameSpace", wt.DWORD),
        ("lpNSProviderId", ctypes.c_void_p),
        ("lpszContext", wt.LPWSTR),
        ("dwNumberOfProtocols", wt.DWORD),
        ("lpafpProtocols", ctypes.c_void_p),
        ("lpszQueryString", wt.LPWSTR),
        ("dwNumberOfCsAddrs", wt.DWORD),
        ("lpcsaBuffer", ctypes.POINTER(_CSADDR_INFO)),
        ("dwOutputFlags", wt.DWORD),
        ("lpBlob", ctypes.c_void_p),
    ]


def format_bt_addr(address):
    raw = int(address).to_bytes(8, "little")[:6]
    return ":".join(f"{b:02X}" for b in reversed(raw))


def find_radios():
    """Return active local Bluetooth adapters as [(name, mac), ...]."""
    radios = []
    try:
        bth = ctypes.windll.LoadLibrary("bthprops.cpl")
        kernel32 = ctypes.windll.kernel32
    except OSError:
        return radios

    bth.BluetoothFindFirstRadio.argtypes = [
        ctypes.POINTER(_BLUETOOTH_FIND_RADIO_PARAMS),
        ctypes.POINTER(wt.HANDLE),
    ]
    bth.BluetoothFindFirstRadio.restype = wt.HANDLE
    bth.BluetoothFindNextRadio.argtypes = [wt.HANDLE, ctypes.POINTER(wt.HANDLE)]
    bth.BluetoothFindNextRadio.restype = wt.BOOL
    bth.BluetoothFindRadioClose.argtypes = [wt.HANDLE]
    bth.BluetoothFindRadioClose.restype = wt.BOOL
    bth.BluetoothGetRadioInfo.argtypes = [wt.HANDLE, ctypes.POINTER(_BLUETOOTH_RADIO_INFO)]
    bth.BluetoothGetRadioInfo.restype = wt.DWORD
    kernel32.CloseHandle.argtypes = [wt.HANDLE]
    kernel32.CloseHandle.restype = wt.BOOL

    params = _BLUETOOTH_FIND_RADIO_PARAMS(ctypes.sizeof(_BLUETOOTH_FIND_RADIO_PARAMS))
    handle = wt.HANDLE()
    finder = bth.BluetoothFindFirstRadio(ctypes.byref(params), ctypes.byref(handle))
    if not finder:
        return radios
    try:
        while True:
            try:
                info = _BLUETOOTH_RADIO_INFO(dwSize=ctypes.sizeof(_BLUETOOTH_RADIO_INFO))
                if bth.BluetoothGetRadioInfo(handle, ctypes.byref(info)) == 0:
                    radios.append((info.szName, format_bt_addr(info.address)))
            finally:
                kernel32.CloseHandle(handle)
            handle = wt.HANDLE()
            if not bth.BluetoothFindNextRadio(finder, ctypes.byref(handle)):
                break
    finally:
        bth.BluetoothFindRadioClose(finder)
    return radios


def is_bluetooth_port(port_info):
    hwid = (getattr(port_info, "hwid", "") or "").upper()
    desc = (getattr(port_info, "description", "") or "").upper()
    return any(keyword in hwid or keyword in desc for keyword in BT_PORT_KEYWORDS)


def list_bluetooth_ports(comports_fn=None):
    if comports_fn is None:
        import serial.tools.list_ports
        comports_fn = serial.tools.list_ports.comports
    seen = []
    for port in comports_fn():
        if is_bluetooth_port(port) and port.device not in seen:
            seen.append(port.device)
    return seen


def list_targets(radios_fn=find_radios, comports_fn=None):
    """Return selectable targets: native Bluetooth adapters first, then Bluetooth COM ports."""
    targets = []
    for _, mac in radios_fn():
        label = f"Bluetooth ({mac})"
        if label not in targets:
            targets.append(label)
    for port in list_bluetooth_ports(comports_fn=comports_fn):
        if port not in targets:
            targets.append(port)
    return targets


def parse_target(value):
    """Parse combobox input into ('bt', mac_or_any) or ('com', 'COMx'), or None if invalid."""
    text = (value or "").strip()
    if not text:
        return None
    if text.isdigit():
        text = "COM" + text
    if COM_RE.fullmatch(text):
        return ("com", text.upper())
    match = MAC_RE.search(text)
    if match:
        return ("bt", match.group(1).upper())
    if text.upper() in ("BLUETOOTH", "BT", "AUTO") or "BLUETOOTH" in text.upper() or "蓝牙" in text:
        return ("bt", "00:00:00:00:00:00")
    return None


class SocketPort:
    """File-like adapter over an accepted Bluetooth RFCOMM socket for touchmic.receive."""

    def __init__(self, stream):
        self.stream = stream

    def read(self, n):
        data = bytearray()
        while len(data) < n:
            piece = self.stream.recv(n - len(data))
            if not piece:
                raise EOFError("Bluetooth connection closed")
            data.extend(piece)
        return bytes(data)

    def write(self, data):
        self.stream.sendall(data)

    def flush(self):
        pass


class BluetoothServer:
    """Native Windows Bluetooth RFCOMM server advertising standard SPP UUID."""

    def __init__(self, bind_mac="00:00:00:00:00:00"):
        self.bind_mac = bind_mac or "00:00:00:00:00:00"
        self.sock = None
        self._sa = None
        self._cs = None
        self._qs = None
        self._registered = False
        self._ws2 = None

    def start(self):
        sock = socket.socket(AF_BTH, socket.SOCK_STREAM, BTPROTO_RFCOMM)
        try:
            sock.bind((self.bind_mac, BT_PORT_ANY))
            sock.listen(1)
            self.sock = sock
            self._register_sdp()
        except Exception:
            self.close()
            raise

    def _register_sdp(self):
        ws2 = ctypes.windll.ws2_32
        ws2.getsockname.argtypes = [ctypes.c_uint64, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int)]
        ws2.getsockname.restype = ctypes.c_int
        ws2.WSASetServiceW.argtypes = [ctypes.POINTER(_WSAQUERYSETW), ctypes.c_int, wt.DWORD]
        ws2.WSASetServiceW.restype = ctypes.c_int
        ws2.WSAGetLastError.restype = ctypes.c_int
        self._ws2 = ws2

        sa = _SOCKADDR_BTH()
        sa_len = ctypes.c_int(ctypes.sizeof(sa))
        if ws2.getsockname(self.sock.fileno(), ctypes.byref(sa), ctypes.byref(sa_len)) != 0:
            raise OSError(f"getsockname failed: {ws2.WSAGetLastError()}")

        cs = _CSADDR_INFO()
        cs.LocalAddr.lpSockaddr = ctypes.addressof(sa)
        cs.LocalAddr.iSockaddrLength = ctypes.sizeof(sa)
        cs.RemoteAddr.lpSockaddr = ctypes.addressof(sa)
        cs.RemoteAddr.iSockaddrLength = ctypes.sizeof(sa)
        cs.iSocketType = socket.SOCK_STREAM
        cs.iProtocol = BTPROTO_RFCOMM

        qs = _WSAQUERYSETW()
        qs.dwSize = ctypes.sizeof(_WSAQUERYSETW)
        qs.lpszServiceInstanceName = "TouchMic"
        qs.lpServiceClassId = ctypes.pointer(SPP_GUID)
        qs.lpszComment = "TouchMic Receiver"
        qs.dwNameSpace = NS_BTH
        qs.dwNumberOfCsAddrs = 1
        qs.lpcsaBuffer = ctypes.pointer(cs)

        if ws2.WSASetServiceW(ctypes.byref(qs), RNRSERVICE_REGISTER, 0) != 0:
            raise OSError(f"WSASetServiceW failed: {ws2.WSAGetLastError()}")

        # Keep ctypes buffers alive until unregister.
        self._sa = sa
        self._cs = cs
        self._qs = qs
        self._registered = True

    def accept(self):
        client, _ = self.sock.accept()
        client.settimeout(5.0)
        return client

    def close(self):
        if self._registered and self._ws2 and self._qs:
            try:
                self._ws2.WSASetServiceW(ctypes.byref(self._qs), RNRSERVICE_DELETE, 0)
            except OSError:
                pass
            self._registered = False
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *args):
        self.close()
