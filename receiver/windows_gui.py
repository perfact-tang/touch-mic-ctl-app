"""TouchMic for Windows. The desktop shortcut runs this with bundled pythonw."""
import languages
from languages import tr
import os
import re
import sys
import threading
import time
from pathlib import Path


def main():
    import win32api
    import win32gui as gui
    import win32con as wc
    import serial
    import serial.tools.list_ports
    import sounddevice as sd
    from touchmic import choose_output, receive
    from windows_bt import BluetoothServer, SocketPort, list_targets, parse_target
    from windows_input import InputSwitch, stage_text

    home = Path(__file__).resolve().parent
    config = home.parent / "port.txt"
    instance = win32api.GetModuleHandle(None)
    title = "TouchMic Receiver"
    existing = gui.FindWindow("TouchMicDesktop", title)
    if existing:
        gui.ShowWindow(existing, wc.SW_RESTORE)
        return

    switcher = InputSwitch()
    running = False
    stop_event = threading.Event()
    active_server = None
    last_status = ("idle", "")
    def show(key, suffix=""):
        nonlocal last_status
        last_status = key, suffix
        if not stop_event.is_set():
            gui.SetWindowText(status, tr(key) + suffix)

    def render_language():
        for number, key in labels.items():
            gui.SetWindowText(gui.GetDlgItem(window, number), tr(key))
        gui.SendMessage(picker, wc.CB_RESETCONTENT, 0, 0)
        for name in languages.names():
            gui.SendMessage(picker, wc.CB_ADDSTRING, 0, name)
        gui.SendMessage(picker, wc.CB_SETCURSEL, languages.OPTIONS.index(languages.choice), 0)
        show(*last_status)

    def stream():
        try:
            out = choose_output(sd.query_devices(), None)
        except SystemExit as err:
            raise OSError(tr("no_cable")) from err
        return sd.RawOutputStream(device=out, samplerate=48000, channels=2, dtype="int16", latency="low")

    class Events:
        def signal(self, event):
            switcher.signal(event)
            show("cable_live" if event != "stop" else "mic_off")

    def serve(kind, target, display):
        nonlocal active_server
        if kind == "bt":
            while not stop_event.is_set():
                server = BluetoothServer(target)
                active_server = server
                try:
                    with server:
                        while not stop_event.is_set():
                            show("waiting_port", display)
                            client = server.accept()
                            try:
                                receive(SocketPort(client), stream, stage_text, Events())
                            except (EOFError, OSError, sd.PortAudioError):
                                pass
                            finally:
                                client.close()
                except (OSError, sd.PortAudioError):
                    if stop_event.is_set():
                        return
                    show("retry_port")
                    time.sleep(2)
                finally:
                    if active_server is server:
                        active_server = None
            return
        while not stop_event.is_set():
            try:
                show("waiting_port", display)
                with serial.Serial(target, 115200, timeout=2, write_timeout=2) as link:
                    receive(link, stream, stage_text, Events())
                    link.flush()
            except (OSError, sd.PortAudioError, serial.SerialException):
                if stop_event.is_set():
                    return
                show("retry_port")
                time.sleep(2)

    def refresh():
        gui.SendMessage(combo, wc.CB_RESETCONTENT, 0, 0)
        targets = list_targets()
        for item in targets:
            gui.SendMessage(combo, wc.CB_ADDSTRING, 0, item)
        saved = config.read_text(encoding="utf-8").strip() if config.exists() else ""
        gui.SetWindowText(combo, saved if saved in targets else (targets[0] if targets else ""))

    def proc(hwnd, msg, wp, lp):
        nonlocal running
        if msg == wc.WM_DESTROY:
            stop_event.set()
            if active_server is not None:
                active_server.close()
            gui.PostQuitMessage(0)
            return 0
        if msg == wc.WM_COMMAND:
            action = wp & 0xffff
            if action == 16 and (wp >> 16) == wc.CBN_SELCHANGE:
                index = gui.SendMessage(picker, wc.CB_GETCURSEL, 0, 0)
                if index in range(len(languages.OPTIONS)):
                    try:
                        languages.select(languages.OPTIONS[index])
                        switcher.refresh_language()
                    except OSError:
                        show("save_error")
                    render_language()
            elif action == 11 and not running:
                raw = gui.GetWindowText(combo).strip()
                parsed = parse_target(raw)
                if not parsed:
                    show("choose_port")
                    return 0
                kind, target = parsed
                display = target if kind == "com" else (raw or f"Bluetooth ({target})")
                config.write_text(display, encoding="utf-8")
                running = True
                for item in (combo, start, scan):
                    gui.EnableWindow(item, False)
                threading.Thread(target=serve, args=(kind, target, display), daemon=True).start()
            elif action == 12 and not running:
                refresh()
            elif action == 13:
                os.startfile("ms-settings:bluetooth")
            elif action == 14:
                os.startfile("https://vb-audio.com/Cable/")
            elif action == 15:
                os.startfile("ms-settings:sound")
            return 0
        return gui.DefWindowProc(hwnd,msg,wp,lp)

    cls = gui.WNDCLASS()
    cls.lpszClassName = "TouchMicDesktop"
    cls.hInstance, cls.lpfnWndProc = instance, proc
    cls.hCursor = gui.LoadCursor(0, wc.IDC_ARROW)
    cls.hIcon = gui.LoadImage(0, str(home / "touchmic.ico"), wc.IMAGE_ICON, 32, 32, wc.LR_LOADFROMFILE)
    cls.hbrBackground = wc.COLOR_WINDOW + 1
    gui.RegisterClass(cls)
    window = gui.CreateWindow(cls.lpszClassName, title,
        wc.WS_OVERLAPPED | wc.WS_CAPTION | wc.WS_SYSMENU | wc.WS_MINIMIZEBOX,
        wc.CW_USEDEFAULT, wc.CW_USEDEFAULT, 526, 405, 0, 0, instance, None)

    def child(kind, label, num, x, y, width, height, style=0):
        item = gui.CreateWindow(kind, label, wc.WS_CHILD | wc.WS_VISIBLE | style, x, y,
                                width, height, window, num, instance, None)
        gui.SendMessage(item, wc.WM_SETFONT, gui.GetStockObject(17), 1)
        return item

    child("STATIC", tr("title"), 1, 24, 18, 455, 22)
    child("STATIC", tr("setup"), 2, 24, 50, 465, 47)
    combo = child("COMBOBOX", "", 10, 24, 110, 222, 220, wc.CBS_DROPDOWN | wc.WS_VSCROLL)
    scan = child("BUTTON", tr("refresh"), 12, 256, 106, 74, 30)
    start = child("BUTTON", tr("start"), 11, 340, 106, 144, 30)
    status = child("STATIC", tr("idle"), 3, 24, 153, 465, 24)
    child("STATIC", tr("audio_help"), 4, 24, 190, 460, 40)
    child("BUTTON", tr("bluetooth"), 13, 24, 240, 135, 34)
    child("BUTTON", tr("sound"), 15, 175, 240, 135, 34)
    child("BUTTON", tr("get_cable"), 14, 327, 240, 155, 34)
    child("STATIC", tr("language"), 5, 24, 309, 150, 26)
    picker = child("COMBOBOX", "", 16, 185, 305, 298, 180, wc.CBS_DROPDOWNLIST | wc.WS_VSCROLL)
    labels = {1: "title", 2: "setup", 4: "audio_help", 5: "language", 11: "start", 12: "refresh",
              13: "bluetooth", 14: "get_cable", 15: "sound"}
    render_language()
    refresh()
    gui.ShowWindow(window, wc.SW_SHOW)
    gui.PumpMessages()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, str(exc), tr("startup_failed"), 16)
