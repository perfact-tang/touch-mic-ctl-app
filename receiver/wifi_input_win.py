"""Windows native mouse and keyboard injection via Win32 SendInput."""
import ctypes
import ctypes.wintypes as wt
import time

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x1000
MOUSEEVENTF_VIRTUALDESK = 0x4000
MOUSEEVENTF_ABSOLUTE = 0x8000

SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79
DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = ctypes.c_void_p(-4)

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002

WHEEL_DELTA = 120

# Modifier bitmask -> (VK, extended)
MODIFIER_VKS = (
    (1, 0xA2, False),    # LCTRL
    (2, 0xA0, False),    # LSHIFT
    (4, 0xA4, False),    # LALT
    (8, 0x5B, True),     # LWIN
    (16, 0xA3, True),    # RCTRL
    (32, 0xA1, False),   # RSHIFT
    (64, 0xA5, True),    # RALT
    (128, 0x5C, True),   # RWIN
)

# USB HID keyboard usage ID -> (Windows VK, extended)
HID_TO_VK = {}
for _i in range(26):
    HID_TO_VK[4 + _i] = (0x41 + _i, False)  # A-Z
for _i in range(9):
    HID_TO_VK[30 + _i] = (0x31 + _i, False)  # 1-9
HID_TO_VK[39] = (0x30, False)  # 0
HID_TO_VK.update({
    40: (0x0D, False),  # Enter
    41: (0x1B, False),  # Esc
    42: (0x08, False),  # Backspace
    43: (0x09, False),  # Tab
    44: (0x20, False),  # Space
    45: (0xBD, False),  # -
    46: (0xBB, False),  # =
    47: (0xDB, False),  # [
    48: (0xDD, False),  # ]
    49: (0xDC, False),  # \
    50: (0xDC, False),  # #
    51: (0xBA, False),  # ;
    52: (0xDE, False),  # '
    53: (0xC0, False),  # `
    54: (0xBC, False),  # ,
    55: (0xBE, False),  # .
    56: (0xBF, False),  # /
    57: (0x14, False),  # Caps Lock
    70: (0x2C, True),   # Print Screen
    71: (0x91, False),  # Scroll Lock
    72: (0x13, False),  # Pause
    73: (0x2D, True),   # Insert
    74: (0x24, True),   # Home
    75: (0x21, True),   # Page Up
    76: (0x2E, True),   # Delete
    77: (0x23, True),   # End
    78: (0x22, True),   # Page Down
    79: (0x27, True),   # Right
    80: (0x25, True),   # Left
    81: (0x28, True),   # Down
    82: (0x26, True),   # Up
    83: (0x90, True),   # Num Lock
    84: (0x6F, True),   # Keypad /
    85: (0x6A, False),  # Keypad *
    86: (0x6D, False),  # Keypad -
    87: (0x6B, False),  # Keypad +
    88: (0x0D, True),   # Keypad Enter
    98: (0x60, False),  # Keypad 0
    99: (0x6E, False),  # Keypad .
    101: (0x5D, True),  # Menu / Apps
})
for _i in range(12):
    HID_TO_VK[58 + _i] = (0x70 + _i, False)  # F1-F12
for _i in range(9):
    HID_TO_VK[89 + _i] = (0x61 + _i, False)  # Keypad 1-9


ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wt.LONG),
        ("dy", wt.LONG),
        ("mouseData", wt.DWORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wt.WORD),
        ("wScan", wt.WORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wt.DWORD),
        ("wParamL", wt.WORD),
        ("wParamH", wt.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", _MOUSEINPUT),
        ("ki", _KEYBDINPUT),
        ("hi", _HARDWAREINPUT),
    ]


class _INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [
        ("type", wt.DWORD),
        ("u", _INPUT_UNION),
    ]


class WindowsInjector:
    """Injects mouse and keyboard events into Windows via SendInput."""

    def __init__(self):
        self._buttons = 0
        self._user32 = ctypes.windll.user32
        self._enable_dpi_awareness()
        self._user32.SendInput.argtypes = [wt.UINT, ctypes.POINTER(_INPUT), ctypes.c_int]
        self._user32.SendInput.restype = wt.UINT
        self._user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
        self._user32.GetCursorPos.restype = wt.BOOL
        self._user32.GetSystemMetrics.argtypes = [ctypes.c_int]
        self._user32.GetSystemMetrics.restype = ctypes.c_int
        self._user32.MapVirtualKeyW.argtypes = [wt.UINT, wt.UINT]
        self._user32.MapVirtualKeyW.restype = wt.UINT

    def _enable_dpi_awareness(self):
        try:
            fn = self._user32.SetProcessDpiAwarenessContext
            fn.argtypes = [ctypes.c_void_p]
            fn.restype = wt.BOOL
            if fn(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2):
                return
        except Exception:
            pass
        try:
            self._user32.SetProcessDPIAware()
        except Exception:
            pass

    def _move_event(self, dx, dy):
        pt = wt.POINT()
        vw = self._user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
        vh = self._user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
        if vw > 1 and vh > 1 and self._user32.GetCursorPos(ctypes.byref(pt)):
            vx = self._user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
            vy = self._user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
            nx = max(vx, min(vx + vw - 1, pt.x + dx))
            ny = max(vy, min(vy + vh - 1, pt.y + dy))
            norm_x = int(((nx - vx) * 65535 + (vw - 1) // 2) // (vw - 1))
            norm_y = int(((ny - vy) * 65535 + (vh - 1) // 2) // (vh - 1))
            return self._mouse_event(
                MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK,
                dx=norm_x,
                dy=norm_y,
            )
        return self._mouse_event(MOUSEEVENTF_MOVE, dx=dx, dy=dy)

    def _send(self, events):
        if not events:
            return
        arr = (_INPUT * len(events))(*events)
        self._user32.SendInput(len(events), arr, ctypes.sizeof(_INPUT))

    def _mouse_event(self, flags, dx=0, dy=0, data=0):
        inp = _INPUT(type=INPUT_MOUSE)
        inp.mi = _MOUSEINPUT(dx=dx, dy=dy, mouseData=data & 0xFFFFFFFF, dwFlags=flags, time=0, dwExtraInfo=0)
        return inp

    def _key_event(self, vk, extended=False, up=False):
        flags = (KEYEVENTF_EXTENDEDKEY if extended else 0) | (KEYEVENTF_KEYUP if up else 0)
        scan = self._user32.MapVirtualKeyW(vk, 0) & 0xFFFF
        inp = _INPUT(type=INPUT_KEYBOARD)
        inp.ki = _KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=0)
        return inp

    def mouse(self, button=0, dx=0, dy=0, wheel=0, pan=0):
        events = []
        if dx or dy:
            events.append(self._move_event(dx, dy))

        prev = self._buttons
        button &= 0x07
        if button != prev:
            transitions = (
                (1, MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
                (2, MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
                (4, MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP),
            )
            for mask, down_flag, up_flag in transitions:
                was = bool(prev & mask)
                now = bool(button & mask)
                if now and not was:
                    events.append(self._mouse_event(down_flag))
                elif was and not now:
                    events.append(self._mouse_event(up_flag))
            self._buttons = button

        if wheel:
            events.append(self._mouse_event(MOUSEEVENTF_WHEEL, data=wheel * WHEEL_DELTA))
        if pan:
            events.append(self._mouse_event(MOUSEEVENTF_HWHEEL, data=pan * WHEEL_DELTA))
        self._send(events)

    def key(self, mods=0, usage=0, repeat=1):
        mod_keys = [(vk, ext) for bit, vk, ext in MODIFIER_VKS if mods & bit]
        main_key = HID_TO_VK.get(usage) if usage else None
        if not mod_keys and not main_key:
            return
        for idx in range(max(1, min(repeat, 20))):
            if mod_keys:
                self._send([self._key_event(vk, ext, False) for vk, ext in mod_keys])
                time.sleep(0.008)
            if main_key:
                self._send([self._key_event(main_key[0], main_key[1], False)])
                time.sleep(0.008)
                self._send([self._key_event(main_key[0], main_key[1], True)])
            if mod_keys:
                time.sleep(0.008)
                self._send([self._key_event(vk, ext, True) for vk, ext in reversed(mod_keys)])
            if idx + 1 < repeat:
                time.sleep(0.03)

    def release(self):
        if self._buttons:
            self.mouse(button=0)
