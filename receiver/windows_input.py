"""Windows clipboard and recording endpoint prompts. Imported lazily for tests."""
from languages import tr
import os
import queue
import threading
import time


def stage_text(value):
    import win32clipboard as clipboard
    import win32con as wc
    import win32gui as gui
    owner = gui.CreateWindowEx(0, "STATIC", "TouchMic", 0, 0, 0, 0, 0, 0, 0, 0, None)
    try:
        for attempt in range(6):
            try:
                clipboard.OpenClipboard(owner)
                break
            except Exception:
                if attempt == 5:
                    raise
                time.sleep(.04)
        try:
            clipboard.EmptyClipboard()
            clipboard.SetClipboardText(value, wc.CF_UNICODETEXT)
        finally:
            clipboard.CloseClipboard()
    finally:
        gui.DestroyWindow(owner)


def endpoint_plan(devices, current, previous, live):
    """devices maps active recording endpoint IDs to their friendly names."""
    cable = [key for key, name in devices.items() if "cable output" in name.lower()]
    if len(cable) != 1:
        return None
    if live:
        return cable[0] if current != cable[0] else None
    if current != cable[0]:
        return None
    if previous in devices and previous != current:
        return previous
    # Don't guess between multiple microphones.
    alternatives = [key for key in devices if key != current]
    return alternatives[0] if len(alternatives) == 1 else ""


class InputSwitch:
    def __init__(self):
        self.events = queue.SimpleQueue()
        self.generation = 0
        threading.Thread(target=self._run, daemon=True, name="TouchMic input").start()

    def signal(self, event):
        self.generation += 1
        self.events.put((self.generation, event))

    def refresh_language(self):
        self.events.put((self.generation, "language"))

    def _run(self):
        try:
            import comtypes
            comtypes.CoInitialize()
            try:
                self._dialogs()
            finally:
                comtypes.CoUninitialize()
        except Exception as err:
            print(tr("no_prompt"), err, flush=True)

    def _dialogs(self):
        import win32con as wc
        import win32gui as gui
        import win32api
        from pycaw.constants import DEVICE_STATE, EDataFlow, ERole
        from pycaw.utils import AudioUtilities as audio

        roles = (ERole.eMultimedia, ERole.eConsole)
        previous = {}
        pending = None
        window = None

        def defaults():
            enum = audio.GetDeviceEnumerator()
            return {r: enum.GetDefaultAudioEndpoint(EDataFlow.eCapture.value, r.value).GetId()
                    for r in roles}

        def devices():
            return {d.id: d.FriendlyName or "" for d in audio.GetAllDevices(
                EDataFlow.eCapture.value, DEVICE_STATE.ACTIVE.value) if d}

        def dismiss():
            nonlocal window
            if window:
                gui.DestroyWindow(window)
                window = None

        def confirm():
            generation, expected, target, live = pending
            if generation != self.generation or defaults() != expected:
                return
            available = devices()
            if not target or target not in available:
                os.startfile("ms-settings:sound")
                return
            # Preserve a separately configured communications endpoint.
            for role in roles:
                desired = target if live else previous.get(role, target)
                if desired not in available or desired == expected[role]:
                    desired = target
                if expected[role] == desired:
                    continue
                if not live and expected[role] != expected[roles[0]]:
                    continue
                try:
                    audio.SetDefaultDevice(desired, [role])
                except OSError:
                    if defaults()[role] != desired:
                        raise

        def proc(hwnd, msg, wp, lp):
            if msg == wc.WM_CLOSE or msg == wc.WM_COMMAND:
                dismiss()
                if msg == wc.WM_COMMAND and wp & 0xffff == 1:
                    try:
                        confirm()
                    except Exception as err:
                        print(tr("manual"), err, flush=True)
                        os.startfile("ms-settings:sound")
                return 0
            return gui.DefWindowProc(hwnd, msg, wp, lp)

        cls = gui.WNDCLASS()
        cls.lpszClassName = "TouchMicInputPrompt"
        cls.hInstance = win32api.GetModuleHandle(None)
        cls.lpfnWndProc = proc
        cls.hbrBackground = wc.COLOR_WINDOW + 1
        cls.hCursor = gui.LoadCursor(0, wc.IDC_ARROW)
        gui.RegisterClass(cls)

        def show(live, title):
            nonlocal window
            width, height = 468, 196
            x, y = ((win32api.GetSystemMetrics(i) - s) // 2 for i, s in enumerate((width, height)))
            # WS_EX_NOACTIVATE keeps the destination editor focused for a later paste.
            window = gui.CreateWindowEx(0x08000000 | wc.WS_EX_TOPMOST | wc.WS_EX_TOOLWINDOW,
                cls.lpszClassName, "TouchMic", wc.WS_CAPTION | wc.WS_SYSMENU | wc.WS_POPUP,
                x, y, width, height, 0, 0, cls.hInstance, None)
            def child(kind, label, i, *bounds):
                handle = gui.CreateWindowEx(0, kind, label, wc.WS_VISIBLE | wc.WS_CHILD,
                    *bounds, window, i, cls.hInstance, None)
                gui.SendMessage(handle, wc.WM_SETFONT, gui.GetStockObject(17), 1)
            child("STATIC", tr("audio_detected") if live else
                  tr("audio_stopped"), 3, 22, 18, 418, 24)
            body = (tr("switch_cable") if live else
                    tr("restore").format(title=title) if title else tr("sound_settings"))
            child("STATIC", body, 4, 22, 49, 418, 48)
            child("BUTTON", tr("later"), 2, 216, 111, 100, 32)
            child("BUTTON", tr("switch") if title else tr("sound"), 1, 330, 111, 100, 32)
            gui.ShowWindow(window, wc.SW_SHOWNOACTIVATE)

        while True:
            gui.PumpWaitingMessages()
            try:
                generation, event = self.events.get(timeout=.05)
            except queue.Empty:
                continue
            if event == "language":
                if window and pending and generation == self.generation:
                    dismiss()
                    try:
                        show(pending[3], devices().get(pending[2]))
                    except Exception:
                        print(tr("sound_manual"), flush=True)
                continue
            dismiss()
            try:
                active, available = defaults(), devices()
                current = active[roles[0]]
                live = event != "stop"
                target = endpoint_plan(available, current, previous.get(roles[0]), live)
                if live and target:
                    previous = active.copy()
                if event != "start" and target is not None and generation == self.generation:
                    pending = generation, active, target, live
                    show(live, available.get(target))
            except Exception as err:
                print(tr("sound_manual"), err, flush=True)
