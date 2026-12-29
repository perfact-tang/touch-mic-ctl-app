"""Linux mouse and keyboard injection via /dev/uinput with ydotool/xdotool fallback."""
import fcntl
import os
import shutil
import struct
import subprocess
import sys
import time

# Linux input event constants (linux/input-event-codes.h)
EV_SYN = 0x00
EV_KEY = 0x01
EV_REL = 0x02

SYN_REPORT = 0
REL_X = 0x00
REL_Y = 0x01
REL_HWHEEL = 0x06
REL_WHEEL = 0x08

BTN_LEFT = 0x110
BTN_RIGHT = 0x111
BTN_MIDDLE = 0x112

# uinput ioctl numbers (linux/uinput.h)
UI_DEV_CREATE = 0x5501
UI_DEV_DESTROY = 0x5502
UI_SET_EVBIT = 0x40045564
UI_SET_KEYBIT = 0x40045565
UI_SET_RELBIT = 0x40045566

# Modifier bitmask -> Linux KEY_* code
MODIFIER_KEYS = (
    (1, 29),    # KEY_LEFTCTRL
    (2, 42),    # KEY_LEFTSHIFT
    (4, 56),    # KEY_LEFTALT
    (8, 125),   # KEY_LEFTMETA
    (16, 97),   # KEY_RIGHTCTRL
    (32, 54),   # KEY_RIGHTSHIFT
    (64, 100),  # KEY_RIGHTALT
    (128, 126), # KEY_RIGHTMETA
)

# USB HID usage ID -> Linux KEY_* code
HID_TO_LINUX = {
    4: 30, 5: 48, 6: 46, 7: 32, 8: 18, 9: 33, 10: 34, 11: 35, 12: 23, 13: 36,
    14: 37, 15: 38, 16: 50, 17: 49, 18: 24, 19: 25, 20: 16, 21: 19, 22: 31, 23: 20,
    24: 22, 25: 47, 26: 17, 27: 45, 28: 21, 29: 44,
    30: 2, 31: 3, 32: 4, 33: 5, 34: 6, 35: 7, 36: 8, 37: 9, 38: 10, 39: 11,
    40: 28,   # Enter
    41: 1,    # Esc
    42: 14,   # Backspace
    43: 15,   # Tab
    44: 57,   # Space
    45: 12,   # -
    46: 13,   # =
    47: 26,   # [
    48: 27,   # ]
    49: 43,   # \
    50: 43,   # #
    51: 39,   # ;
    52: 40,   # '
    53: 41,   # `
    54: 51,   # ,
    55: 52,   # .
    56: 53,   # /
    57: 58,   # Caps Lock
    58: 59, 59: 60, 60: 61, 61: 62, 62: 63, 63: 64, 64: 65, 65: 66, 66: 67, 67: 68, 68: 87, 69: 88,
    70: 99,   # SysRq/PrintScreen
    71: 70,   # Scroll Lock
    72: 119,  # Pause
    73: 110,  # Insert
    74: 102,  # Home
    75: 104,  # Page Up
    76: 111,  # Delete
    77: 107,  # End
    78: 109,  # Page Down
    79: 106,  # Right
    80: 105,  # Left
    81: 108,  # Down
    82: 103,  # Up
    83: 69,   # Num Lock
    84: 98,   # KP /
    85: 55,   # KP *
    86: 74,   # KP -
    87: 78,   # KP +
    88: 96,   # KP Enter
    89: 79, 90: 80, 91: 81, 92: 75, 93: 76, 94: 77, 95: 71, 96: 72, 97: 73, 98: 82, 99: 83,
    101: 127, # Compose/Menu
}

# xdotool fallback key names
HID_TO_X11 = {
    40: "Return", 41: "Escape", 42: "BackSpace", 43: "Tab", 44: "space",
    45: "minus", 46: "equal", 47: "bracketleft", 48: "bracketright",
    49: "backslash", 50: "numbersign", 51: "semicolon", 52: "apostrophe",
    53: "grave", 54: "comma", 55: "period", 56: "slash", 57: "Caps_Lock",
    70: "Print", 71: "Scroll_Lock", 72: "Pause", 73: "Insert", 74: "Home",
    75: "Page_Up", 76: "Delete", 77: "End", 78: "Page_Down",
    79: "Right", 80: "Left", 81: "Down", 82: "Up", 101: "Menu",
}
for _i in range(26):
    HID_TO_X11[4 + _i] = chr(ord("a") + _i)
for _i in range(9):
    HID_TO_X11[30 + _i] = str(_i + 1)
HID_TO_X11[39] = "0"
for _i in range(12):
    HID_TO_X11[58 + _i] = f"F{_i + 1}"

MODIFIER_X11 = (
    (1, "Control_L"), (2, "Shift_L"), (4, "Alt_L"), (8, "Super_L"),
    (16, "Control_R"), (32, "Shift_R"), (64, "Alt_R"), (128, "Super_R"),
)

# struct input_event on 64-bit Linux: long tv_sec, long tv_usec, u16 type, u16 code, s32 value
_EVENT_FMT = struct.Struct("llHHi")


class _UInputBackend:
    def __init__(self):
        self.fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        try:
            fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_SYN)
            fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_KEY)
            fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_REL)
            for rel in (REL_X, REL_Y, REL_WHEEL, REL_HWHEEL):
                fcntl.ioctl(self.fd, UI_SET_RELBIT, rel)
            keys = {BTN_LEFT, BTN_RIGHT, BTN_MIDDLE}
            keys.update(code for _, code in MODIFIER_KEYS)
            keys.update(HID_TO_LINUX.values())
            for code in keys:
                fcntl.ioctl(self.fd, UI_SET_KEYBIT, code)
            # struct uinput_user_dev: 80-byte name + input_id(4*u16) + ff_effects_max(u32) + abs arrays(4*64*s32)
            name = b"TouchMic Wi-Fi Input".ljust(80, b"\x00")
            header = struct.pack("80sHHHHI", name, 0x06, 0x1209, 0x70C1, 1, 0)
            os.write(self.fd, header + bytes(4 * 64 * 4))
            fcntl.ioctl(self.fd, UI_DEV_CREATE)
        except Exception:
            os.close(self.fd)
            raise

    def emit(self, ev_type, code, value):
        os.write(self.fd, _EVENT_FMT.pack(0, 0, ev_type, code, value))

    def syn(self):
        self.emit(EV_SYN, SYN_REPORT, 0)

    def close(self):
        if self.fd is not None:
            try:
                fcntl.ioctl(self.fd, UI_DEV_DESTROY)
            except OSError:
                pass
            try:
                os.close(self.fd)
            except OSError:
                pass
            self.fd = None


class LinuxInjector:
    """Injects mouse and keyboard events via /dev/uinput (Wayland+X11), ydotool, or xdotool (X11)."""

    def __init__(self):
        self._buttons = 0
        self._uinput = None
        self._ydotool = shutil.which("ydotool")
        self._xdotool = shutil.which("xdotool")
        self._last_probe = 0.0
        self.last_error = None
        self._ensure_backend(force=True)
        if not self.available:
            print(
                f"TouchMic: /dev/uinput unavailable ({self.last_error}); "
                "mouse/keyboard injection over Wi-Fi requires uinput permission.",
                file=sys.stderr,
                flush=True,
            )

    @property
    def backend_name(self):
        if self._uinput is not None:
            return "uinput"
        if self._ydotool:
            return "ydotool"
        if self._xdotool and os.getenv("DISPLAY") and not os.getenv("WAYLAND_DISPLAY"):
            return "xdotool"
        return None

    @property
    def available(self):
        return self.backend_name is not None

    def _ensure_backend(self, force=False):
        if self._uinput is not None:
            return
        now = time.monotonic()
        if not force and now - self._last_probe < 3.0:
            return
        self._last_probe = now
        try:
            self._uinput = _UInputBackend()
            self.last_error = None
        except OSError as err:
            self._uinput = None
            self.last_error = err

    def _reset_uinput(self, err):
        self.last_error = err
        if self._uinput is not None:
            self._uinput.close()
            self._uinput = None

    def mouse(self, button=0, dx=0, dy=0, wheel=0, pan=0):
        button &= 0x07
        self._ensure_backend()
        if self._uinput is not None:
            try:
                changed = False
                if dx:
                    self._uinput.emit(EV_REL, REL_X, dx)
                    changed = True
                if dy:
                    self._uinput.emit(EV_REL, REL_Y, dy)
                    changed = True
                if button != self._buttons:
                    for mask, code in ((1, BTN_LEFT), (2, BTN_RIGHT), (4, BTN_MIDDLE)):
                        was, now = bool(self._buttons & mask), bool(button & mask)
                        if now != was:
                            self._uinput.emit(EV_KEY, code, 1 if now else 0)
                            changed = True
                    self._buttons = button
                if wheel:
                    self._uinput.emit(EV_REL, REL_WHEEL, wheel)
                    changed = True
                if pan:
                    self._uinput.emit(EV_REL, REL_HWHEEL, pan)
                    changed = True
                if changed:
                    self._uinput.syn()
                return
            except OSError as err:
                self._reset_uinput(err)

        if self._ydotool:
            try:
                if dx or dy:
                    subprocess.run(
                        [self._ydotool, "mousemove", "--", str(dx), str(dy)],
                        timeout=2,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                if button != self._buttons:
                    for mask, down_code, up_code in ((1, "0x40", "0x80"), (2, "0x41", "0x81"), (4, "0x42", "0x82")):
                        was, now = bool(self._buttons & mask), bool(button & mask)
                        if now and not was:
                            subprocess.run([self._ydotool, "click", down_code], timeout=2,
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        elif was and not now:
                            subprocess.run([self._ydotool, "click", up_code], timeout=2,
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    self._buttons = button
                if wheel or pan:
                    subprocess.run(
                        [self._ydotool, "mousemove", "-w", "--", str(pan), str(wheel)],
                        timeout=2,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                return
            except (OSError, subprocess.SubprocessError):
                pass

        if not self._xdotool or not os.getenv("DISPLAY"):
            return
        try:
            if dx or dy:
                subprocess.run([self._xdotool, "mousemove_relative", "--", str(dx), str(dy)],
                               timeout=2, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if button != self._buttons:
                for mask, btn in ((1, "1"), (2, "3"), (4, "2")):
                    was, now = bool(self._buttons & mask), bool(button & mask)
                    if now and not was:
                        subprocess.run([self._xdotool, "mousedown", btn], timeout=2,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    elif was and not now:
                        subprocess.run([self._xdotool, "mouseup", btn], timeout=2,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self._buttons = button
            if wheel:
                btn = "4" if wheel > 0 else "5"
                subprocess.run([self._xdotool, "click", "--repeat", str(abs(wheel)), btn],
                               timeout=2, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if pan:
                btn = "7" if pan > 0 else "6"
                subprocess.run([self._xdotool, "click", "--repeat", str(abs(pan)), btn],
                               timeout=2, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            pass

    def key(self, mods=0, usage=0, repeat=1):
        self._ensure_backend()
        if self._uinput is not None:
            mod_codes = [code for bit, code in MODIFIER_KEYS if mods & bit]
            main_code = HID_TO_LINUX.get(usage) if usage else None
            if not mod_codes and not main_code:
                return
            try:
                for idx in range(max(1, min(repeat, 20))):
                    if mod_codes:
                        for c in mod_codes:
                            self._uinput.emit(EV_KEY, c, 1)
                        self._uinput.syn()
                        time.sleep(0.008)
                    if main_code:
                        self._uinput.emit(EV_KEY, main_code, 1)
                        self._uinput.syn()
                        time.sleep(0.008)
                        self._uinput.emit(EV_KEY, main_code, 0)
                        self._uinput.syn()
                    if mod_codes:
                        time.sleep(0.008)
                        for c in reversed(mod_codes):
                            self._uinput.emit(EV_KEY, c, 0)
                        self._uinput.syn()
                    if idx + 1 < repeat:
                        time.sleep(0.03)
                return
            except OSError as err:
                self._reset_uinput(err)

        if self._ydotool:
            mod_codes = [code for bit, code in MODIFIER_KEYS if mods & bit]
            main_code = HID_TO_LINUX.get(usage) if usage else None
            if mod_codes or main_code:
                seq = [f"{c}:1" for c in mod_codes]
                if main_code:
                    seq.extend([f"{main_code}:1", f"{main_code}:0"])
                seq.extend([f"{c}:0" for c in reversed(mod_codes)])
                try:
                    for _ in range(max(1, min(repeat, 20))):
                        subprocess.run([self._ydotool, "key", *seq], timeout=3,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return
                except (OSError, subprocess.SubprocessError):
                    pass

        if not self._xdotool or not os.getenv("DISPLAY"):
            return
        parts = [name for bit, name in MODIFIER_X11 if mods & bit]
        if usage and usage in HID_TO_X11:
            parts.append(HID_TO_X11[usage])
        if parts:
            combo = "+".join(parts)
            try:
                subprocess.run([self._xdotool, "key", "--repeat", str(max(1, min(repeat, 20))), combo],
                               timeout=3, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except (OSError, subprocess.SubprocessError):
                pass

    def release(self):
        if self._buttons:
            self.mouse(button=0)

    def close(self):
        self.release()
        if self._uinput is not None:
            self._uinput.close()
            self._uinput = None
