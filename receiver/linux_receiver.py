#!/usr/bin/python3
"""TouchMic via BlueZ Profile1 and a session-local Pulse/PipeWire microphone."""
import languages
from languages import tr
import contextlib
import errno
import fcntl
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time

from linux_media import capture_screenshot, stage_image
from media_store import received_images_dir
from touchmic import receive
from wifi_input_linux import LinuxInjector
from wifi_server import WifiServer

UUID = "a94845f2-540e-4f93-b3e0-a575fb9b1e13"
PATH = "/com/vibecodingjapan/touchmicctl/profile"
PROFILE = "org.bluez.Profile1"
SOURCE = "touchmic_phone"


def pactl(*args):
    return subprocess.check_output(["pactl", *args], text=True, timeout=4,
                                   stderr=subprocess.PIPE).strip()


def default_source():
    try:
        return pactl("get-default-source")
    except (OSError, subprocess.SubprocessError):
        return None


class Microphone:
    def __init__(self):
        self.module = self.fd = self.folder = None
        self.previous = None

    def setup(self):
        if self.fd is not None:
            return
        self.folder = tempfile.TemporaryDirectory(prefix="touchmic-", dir=os.getenv("XDG_RUNTIME_DIR"))
        fifo = os.path.join(self.folder.name, "mono")
        try:
            self.previous = default_source()
            sources = pactl("list", "short", "sources")
            if any(line.split()[1] == SOURCE for line in sources.splitlines() if line.strip()):
                raise OSError(tr("already_running"))
            self.module = pactl("load-module", "module-pipe-source", "source_name=" + SOURCE,
                                "source_properties=device.description=TouchMic", "file=" + fifo,
                                "format=s16le", "rate=16000", "channels=1", "channel_map=mono")
            # PulseAudio creates its own FIFO and rejects a pre-existing one.
            # PipeWire can publish the module before the FIFO reader opens.
            for attempt in range(40):
                try:
                    self.fd = os.open(fifo, os.O_NONBLOCK | os.O_WRONLY | os.O_NOFOLLOW)
                    break
                except OSError as err:
                    if err.errno not in (errno.ENOENT, errno.ENXIO) or attempt == 39:
                        raise
                    time.sleep(.025)
            if hasattr(fcntl, "F_SETPIPE_SZ"):
                with contextlib.suppress(OSError):
                    fcntl.fcntl(self.fd, fcntl.F_SETPIPE_SZ, 4096)
        except Exception:
            self.close()
            raise

    @contextlib.contextmanager
    def stream(self):
        self.setup()
        yield self

    def write(self, data):
        try:
            os.write(self.fd, data)
        except BlockingIOError:
            # A suspended source has no consumer. Never accumulate a delayed recording.
            pass

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        if self.module:
            with contextlib.suppress(OSError, subprocess.SubprocessError):
                pactl("unload-module", self.module)
            self.module = None
        if self.folder:
            self.folder.cleanup()
            self.folder = None


def stage_text(text):
    if os.getenv("WAYLAND_DISPLAY"):
        cmd = ["wl-copy", "--type", "text/plain;charset=utf-8"]
    elif os.getenv("DISPLAY"):
        cmd = ["xclip", "-selection", "clipboard", "-in", "-target", "UTF8_STRING"]
    else:
        raise OSError(tr("no_desktop"))
    # The clipboard owner forks to serve selection requests. Do not pipe its stdout.
    subprocess.run(cmd, input=text.encode("utf-8"), timeout=5, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.05)


class Port:
    def __init__(self, stream):
        self.stream = stream

    def read(self, n):
        data = bytearray()
        while len(data) < n:
            piece = self.stream.recv(n-len(data))
            if not piece:
                raise EOFError()
            data.extend(piece)
        return bytes(data)

    def write(self, data):
        self.stream.sendall(data)


class Interface:
    def __init__(self, glib, gtk, loop, mic, prompts, indicator_module=None, on_wifi_toggle=None, minimized=False):
        self.glib, self.gtk, self.loop, self.mic = glib, gtk, loop, mic
        self.prompts = prompts
        self.on_wifi_toggle = on_wifi_toggle
        self.dialog = self.pending = None
        self.generation = 0
        self.last_status = ("bt_ready", "")
        self.last_wifi_status = ("wifi_off", "")
        self.wifi_toggle = self.wifi_label = None
        self.wifi_updating = False
        self.tray = self.tray_menu = self.tray_status = self.tray_show = self.tray_images = self.tray_quit = None
        if gtk:
            self.window = gtk.Window(title="TouchMic")
            self.window.set_icon_name("touchmic")
            self.window.set_default_size(420, 240)
            self.setup_tray(indicator_module)
            if self.tray is not None:
                self.window.connect("delete-event", self.hide_to_tray)
            else:
                self.window.connect("destroy", lambda *_: loop.quit())
            box = gtk.Box(orientation=gtk.Orientation.VERTICAL, spacing=14, margin=24)
            self.window.add(box)
            title = gtk.Label()
            title.set_markup('<span size="xx-large" weight="bold">TouchMic</span>')
            box.add(title)
            self.status = gtk.Label(wrap=True)
            box.add(self.status)
            self.hint = gtk.Label(label=tr("linux_hint"), wrap=True)
            box.add(self.hint)
            picker = gtk.Box(orientation=gtk.Orientation.HORIZONTAL, spacing=12)
            self.language_label = gtk.Label(label=tr("language"))
            picker.add(self.language_label)
            self.languages = gtk.ComboBoxText()
            self.fill_languages()
            self.languages.connect("changed", self.change_language)
            picker.pack_end(self.languages, True, True, 0)
            box.add(picker)
            wifi_row = gtk.Box(orientation=gtk.Orientation.HORIZONTAL, spacing=12)
            self.wifi_toggle = gtk.CheckButton(label=tr("wifi_allow"))
            self.wifi_toggle.connect("toggled", self._wifi_toggled)
            wifi_row.pack_start(self.wifi_toggle, False, False, 0)
            self.wifi_label = gtk.Label(label=tr("wifi_off"))
            wifi_row.pack_end(self.wifi_label, False, False, 0)
            box.add(wifi_row)
            button = self.bluetooth = gtk.Button(label=tr("open_bt"))
            button.connect("clicked", lambda *_: subprocess.Popen(["gnome-control-center","bluetooth"]))
            if shutil.which("gnome-control-center"):
                box.add(button)
            if not (minimized and self.tray is not None):
                self.window.show_all()
        elif sys.stdin.isatty() and prompts:
            glib.io_add_watch(sys.stdin, glib.IO_IN, self.command)

    def setup_tray(self, indicator_module=None):
        gtk = self.gtk
        menu = gtk.Menu()
        status_item = gtk.MenuItem(label=tr(self.last_status[0]) + self.last_status[1])
        status_item.set_sensitive(False)
        show_item = gtk.MenuItem(label=tr("show_window"))
        show_item.connect("activate", lambda *_: self.present_window())
        images_item = gtk.MenuItem(label=tr("open_images"))
        images_item.connect("activate", lambda *_: subprocess.Popen(["xdg-open", str(received_images_dir())]))
        quit_item = gtk.MenuItem(label=tr("quit"))
        quit_item.connect("activate", lambda *_: self.quit())
        menu.append(status_item)
        menu.append(gtk.SeparatorMenuItem())
        menu.append(show_item)
        if shutil.which("xdg-open"):
            menu.append(images_item)
        menu.append(quit_item)
        menu.show_all()
        self.tray_menu = menu
        self.tray_status = status_item
        self.tray_show = show_item
        self.tray_images = images_item
        self.tray_quit = quit_item

        if indicator_module is not None:
            try:
                ind = indicator_module.Indicator.new(
                    "touchmic-receiver",
                    "touchmic",
                    indicator_module.IndicatorCategory.APPLICATION_STATUS,
                )
                ind.set_status(indicator_module.IndicatorStatus.ACTIVE)
                ind.set_title("TouchMic")
                ind.set_menu(menu)
                self.tray = ind
                return
            except Exception:
                pass

        if hasattr(gtk, "StatusIcon"):
            try:
                icon = gtk.StatusIcon()
                icon.set_from_icon_name("touchmic")
                icon.set_tooltip_text("TouchMic")
                icon.set_visible(True)
                icon.connect("activate", lambda *_: self.present_window())
                icon.connect(
                    "popup-menu",
                    lambda ico, button, activate_time: menu.popup(
                        None, None, gtk.StatusIcon.position_menu, ico, button, activate_time
                    ),
                )
                self.tray = icon
            except Exception:
                self.tray = None

    def hide_to_tray(self, *_):
        self.window.hide()
        return True

    def present_window(self):
        self.window.show_all()
        self.window.present()

    def quit(self):
        self.dismiss()
        if self.gtk:
            self.window.destroy()
        self.loop.quit()

    def fill_languages(self):
        self.filling = True
        self.languages.remove_all()
        for code, label in zip(languages.OPTIONS, languages.names()):
            self.languages.append(code, label)
        self.languages.set_active_id(languages.choice)
        self.filling = False

    def _wifi_toggled(self, button):
        if self.wifi_updating or not self.on_wifi_toggle:
            return
        self.on_wifi_toggle(button.get_active())

    def set_wifi_checked(self, active):
        if self.wifi_toggle is not None:
            self.wifi_updating = True
            self.wifi_toggle.set_active(active)
            self.wifi_updating = False

    def show_wifi(self, key, suffix=""):
        self.last_wifi_status = key, suffix
        message = tr(key) + suffix
        if self.wifi_label is not None:
            self.wifi_label.set_text(message)
        elif not self.gtk:
            print(message, flush=True)

    def change_language(self, combo):
        code = combo.get_active_id()
        if self.filling or not code or code == languages.choice:
            return
        try:
            languages.select(code)
        except OSError:
            self.show("save_error")
            self.fill_languages()
            return
        self.fill_languages()
        self.language_label.set_text(tr("language"))
        self.hint.set_text(tr("linux_hint"))
        self.bluetooth.set_label(tr("open_bt"))
        if self.wifi_toggle:
            self.wifi_toggle.set_label(tr("wifi_allow"))
        if self.tray_show:
            self.tray_show.set_label(tr("show_window"))
        if self.tray_images:
            self.tray_images.set_label(tr("open_images"))
        if self.tray_quit:
            self.tray_quit.set_label(tr("quit"))
        self.show(*self.last_status)
        self.show_wifi(*self.last_wifi_status)
        if self.pending:
            generation, expected, target = self.pending
            self.dismiss()
            self.ask(generation, expected, target)

    def show(self, key, suffix=""):
        self.last_status = key, suffix
        message = tr(key) + suffix
        if self.gtk:
            self.status.set_text(message)
            if self.tray_status:
                self.tray_status.set_label(message)
            if self.tray is not None and hasattr(self.tray, "set_tooltip_text"):
                self.tray.set_tooltip_text(f"TouchMic · {message}")
        else:
            print(message, flush=True)

    def command(self, *_):
        line = sys.stdin.readline()
        if self.pending:
            self.answer(line.lower().strip() == "y")
        return bool(line)

    def dismiss(self):
        self.pending = None
        if self.dialog:
            self.dialog.destroy()
            self.dialog = None

    def answer(self, yes):
        pending = self.pending
        self.dismiss()
        if not pending or not yes:
            return
        gen, expected, target = pending
        if gen != self.generation or default_source() != expected:
            return
        try:
            pactl("set-default-source", target)
        except (OSError, subprocess.SubprocessError):
            self.show("linux_manual")

    def signal(self, event):
        self.generation += 1
        self.glib.idle_add(self.update, self.generation, event)

    def update(self, gen, event):
        if gen != self.generation:
            return
        self.dismiss()
        live = event != "stop"
        self.show("linux_live" if live else "ready")
        current = default_source()
        if live and current and current != SOURCE:
            self.mic.previous = current
        if not self.prompts or event == "start" or not current or (current == SOURCE) == live:
            return
        target = SOURCE if live else self.mic.previous
        if not target or target == current:
            return
        self.ask(gen, current, target)

    def ask(self, gen, current, target):
        live = target == SOURCE
        self.pending = gen, current, target
        title = tr("audio_detected") if live else tr("audio_stopped")
        body = tr("linux_switch") if live else tr("linux_restore")
        if self.gtk:
            gtk = self.gtk
            dialog = gtk.MessageDialog(transient_for=self.window, text=title)
            dialog.set_focus_on_map(False)
            dialog.format_secondary_text(body)
            dialog.add_buttons(tr("later"), gtk.ResponseType.NO, tr("switch"), gtk.ResponseType.YES)
            dialog.connect("response", lambda w, result: self.answer(result == gtk.ResponseType.YES))
            self.dialog = dialog
            dialog.show_all()
        else:
            print(title, body, "[y/N]", flush=True)


def run(args):
    import dbus
    import dbus.service
    from dbus.mainloop.glib import DBusGMainLoop
    from gi.repository import GLib
    gtk = None
    indicator_module = None
    if args.gui:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk as gtk
        for mod_name in ("AyatanaAppIndicator3", "AppIndicator3"):
            try:
                gi.require_version(mod_name, "0.1")
                indicator_module = getattr(__import__("gi.repository", fromlist=[mod_name]), mod_name)
                break
            except (ValueError, ImportError):
                continue
    DBusGMainLoop(set_as_default=True)
    loop = GLib.MainLoop()
    mic = Microphone()
    injector = LinuxInjector()
    wifi = None

    def toggle_wifi(enabled):
        if wifi is None:
            return
        wifi.config.set_enabled(enabled)
        if enabled:
            try:
                wifi.start()
                suffix = f" · PIN {wifi.pin}"
                if not injector.available:
                    suffix += tr("wifi_no_input")
                ui.show_wifi("wifi_ready", suffix)
            except OSError:
                wifi.stop()
                ui.set_wifi_checked(False)
                ui.show_wifi("wifi_failed")
        else:
            wifi.stop()
            ui.show_wifi("wifi_off")

    ui = Interface(
        GLib,
        gtk,
        loop,
        mic,
        not args.no_prompts,
        indicator_module,
        on_wifi_toggle=toggle_wifi,
        minimized=getattr(args, "minimized", False),
    )
    wifi = WifiServer(
        "Ubuntu",
        languages.PREFERENCE.parent,
        injector,
        mic.stream,
        stage_text,
        ui,
        mono=True,
        on_status=lambda k, s="": GLib.idle_add(ui.show_wifi, k, s),
        capture_screen=capture_screenshot,
        stage_image=stage_image,
    )
    if args.wifi or (args.gui and wifi.config.is_enabled()):
        ui.set_wifi_checked(True)
        toggle_wifi(True)

    class Receiver(dbus.service.Object):
        connection = None
        device = None
        worker = None

        def stop(self):
            if self.connection:
                with contextlib.suppress(OSError):
                    self.connection.shutdown(socket.SHUT_RDWR)

        @dbus.service.method(PROFILE, in_signature="", out_signature="")
        def Release(self):
            self.stop()
            loop.quit()

        @dbus.service.method(PROFILE, in_signature="o", out_signature="")
        def RequestDisconnection(self, device):
            if device == self.device:
                self.stop()

        @dbus.service.method(PROFILE, in_signature="oha{sv}", out_signature="", sender_keyword="sender")
        def NewConnection(self, device, fd, props, sender=None):
            if sender != bus.get_name_owner("org.bluez") or (self.worker and self.worker.is_alive()):
                raise dbus.exceptions.DBusException("Busy", name="org.bluez.Error.Rejected")
            peer = bus.get_object("org.bluez", device)
            if not peer.Get("org.bluez.Device1", "Paired", dbus_interface="org.freedesktop.DBus.Properties"):
                raise dbus.exceptions.DBusException("Pair device first", name="org.bluez.Error.Rejected")
            conn = socket.socket(fileno=fd.take())
            conn.settimeout(20)
            self.connection, self.device = conn, device
            self.worker = threading.Thread(target=self.serve, args=(conn,), daemon=True)
            self.worker.start()

        def serve(self, conn):
            with conn:
                try:
                    receive(
                        Port(conn),
                        mic.stream,
                        stage_text,
                        ui,
                        mono=True,
                        capture_screen=capture_screenshot,
                        stage_image=stage_image,
                    )
                except (EOFError, ConnectionError, TimeoutError):
                    pass
                except (OSError, subprocess.SubprocessError):
                    GLib.idle_add(ui.show, "linux_failed")
                finally:
                    self.connection = None

    receiver = None
    try:
        bus = dbus.SystemBus()
        receiver = Receiver(bus, PATH)
        manager = dbus.Interface(bus.get_object("org.bluez", "/org/bluez"), "org.bluez.ProfileManager1")
        manager.RegisterProfile(PATH, UUID, dbus.Dictionary({
            "Name":"TouchMic", "Role":"server", "Channel":dbus.UInt16(args.channel),
            "RequireAuthentication":dbus.Boolean(True), "RequireAuthorization":dbus.Boolean(True)
        }, signature="sv"))
        ui.show("bt_ready")
    except dbus.DBusException as err:
        ui.show("bt_failed", err.get_dbus_name())
        if not gtk:
            return 1

    for sig in (signal.SIGINT,signal.SIGTERM):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, loop.quit)
    try:
        loop.run()
    finally:
        if wifi:
            wifi.stop()
        injector.close()
        if receiver:
            receiver.stop()
            if receiver.worker:
                receiver.worker.join(6)
        mic.close()
    return 0


if __name__ == "__main__":
    parser = languages.parser("linux_description")
    parser.add_argument("--gui", action="store_true", help=tr("gui"))
    parser.add_argument("--minimized", action="store_true", help="Start minimized in system tray")
    parser.add_argument("--channel", type=int, default=22, choices=range(1,31))
    parser.add_argument("--no-prompts", action="store_true", help=tr("no_prompts"))
    parser.add_argument("--wifi", action="store_true", help=tr("wifi_flag"))
    sys.exit(run(parser.parse_args()))
