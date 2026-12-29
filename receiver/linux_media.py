"""Linux/Ubuntu screenshot capture and clipboard image staging + folder saving."""
import contextlib
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.parse import unquote, urlparse

from media_store import save_received_image

MAX_RAW_SCREENSHOT_BYTES = 1 * 1024 * 1024


def _compress_screenshot(raw_bytes):
    """Compress large PNG screenshots to JPEG to stay fast and under the 16 MB limit."""
    if not raw_bytes or len(raw_bytes) <= MAX_RAW_SCREENSHOT_BYTES:
        return raw_bytes
    if raw_bytes.startswith(b"\xff\xd8"):
        return raw_bytes
    try:
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf

        with tempfile.TemporaryDirectory(prefix="touchmic-cmp-") as tmp:
            src = Path(tmp) / "shot.png"
            src.write_bytes(raw_bytes)
            pixbuf = GdkPixbuf.Pixbuf.new_from_file(str(src))
            if pixbuf is not None:
                ok, data = pixbuf.save_to_bufferv("jpeg", ["quality"], ["85"])
                if ok and data and len(data) < len(raw_bytes):
                    return bytes(data)
    except Exception as err:
        print(f"TouchMic: screenshot JPEG compress skipped: {err}", file=sys.stderr, flush=True)
    return raw_bytes


def _capture_via_gnome_shell(out_png):
    """Capture screen silently via org.gnome.Shell.Screenshot (GNOME <= 40 or authorized)."""
    try:
        from gi.repository import Gio, GLib

        conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        res = conn.call_sync(
            "org.gnome.Shell.Screenshot",
            "/org/gnome/Shell/Screenshot",
            "org.gnome.Shell.Screenshot",
            "Screenshot",
            GLib.Variant("(bbs)", (False, False, str(out_png))),
            GLib.VariantType("(bs)"),
            Gio.DBusCallFlags.NONE,
            5000,
            None,
        )
        ok, filename = res.unpack()
        target = Path(filename) if filename else out_png
        if ok and target.is_file() and target.stat().st_size > 0:
            data = target.read_bytes()
            if target != out_png:
                with contextlib.suppress(OSError):
                    target.unlink()
            return data
    except Exception:
        pass
    return None


def _capture_via_portal_direct(timeout_sec=14.0):
    """Capture screen directly via XDG Desktop Portal in the current process."""
    try:
        from gi.repository import Gio, GLib
    except Exception:
        return None

    ctx = GLib.MainContext.new()
    ctx.push_thread_default()
    loop = GLib.MainLoop.new(ctx, False)
    result = {"uri": None}
    sub_id = None
    conn = None

    try:
        conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        sender = conn.get_unique_name().lstrip(":").replace(".", "_")
        token = f"touchmic_{secrets.token_hex(8)}"
        expected_path = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"

        def on_response(_connection, _sender_name, _obj_path, _iface, _sig, params):
            try:
                code, details = params.unpack()
                if code == 0 and isinstance(details, dict):
                    result["uri"] = details.get("uri")
            finally:
                if loop.is_running():
                    loop.quit()

        sub_id = conn.signal_subscribe(
            "org.freedesktop.portal.Desktop",
            "org.freedesktop.portal.Request",
            "Response",
            expected_path,
            None,
            Gio.DBusSignalFlags.NONE,
            on_response,
        )

        options = {
            "handle_token": GLib.Variant("s", token),
            "modal": GLib.Variant("b", False),
            "interactive": GLib.Variant("b", False),
        }
        ret = conn.call_sync(
            "org.freedesktop.portal.Desktop",
            "/org/freedesktop/portal/desktop",
            "org.freedesktop.portal.Screenshot",
            "Screenshot",
            GLib.Variant("(sa{sv})", ("", options)),
            GLib.VariantType("(o)"),
            Gio.DBusCallFlags.NONE,
            5000,
            None,
        )
        actual_path = ret.unpack()[0]
        if actual_path != expected_path:
            conn.signal_unsubscribe(sub_id)
            sub_id = conn.signal_subscribe(
                "org.freedesktop.portal.Desktop",
                "org.freedesktop.portal.Request",
                "Response",
                actual_path,
                None,
                Gio.DBusSignalFlags.NONE,
                on_response,
            )

        timeout_src = GLib.timeout_source_new(int(timeout_sec * 1000))
        timeout_src.set_callback(lambda *_: (loop.quit(), False)[1])
        timeout_src.attach(ctx)
        try:
            loop.run()
        finally:
            timeout_src.destroy()
    except Exception as err:
        print(f"TouchMic: portal screenshot failed: {err}", file=sys.stderr, flush=True)
        return None
    finally:
        if conn is not None and sub_id is not None:
            with contextlib.suppress(Exception):
                conn.signal_unsubscribe(sub_id)
        ctx.pop_thread_default()

    uri = result.get("uri")
    if not uri:
        return None
    parsed = urlparse(uri)
    if parsed.scheme != "file":
        return None
    path = Path(unquote(parsed.path))
    if not path.is_file() or path.stat().st_size == 0:
        return None
    data = path.read_bytes()
    with contextlib.suppress(OSError):
        path.unlink()
    return data


def _capture_via_portal(timeout_sec=14.0):
    """Capture screen via XDG Desktop Portal in a clean transient scope/subprocess.

    Running via `systemd-run --user --scope` moves the helper out of the GUI's
    `app-gnome-touchmic-*.scope` cgroup so xdg-desktop-portal treats it like a
    normal host CLI call instead of associating it with a hidden GTK window.
    """
    helper = [sys.executable, str(Path(__file__).resolve()), "--portal-capture"]
    candidates = []
    systemd_run = shutil.which("systemd-run")
    if systemd_run:
        candidates.append([systemd_run, "--user", "--scope", "--quiet", *helper])
    candidates.append(helper)

    with tempfile.TemporaryDirectory(prefix="touchmic-portal-") as tmp:
        out_file = Path(tmp) / "portal.png"
        for base_cmd in candidates:
            try:
                proc = subprocess.run(
                    [*base_cmd, str(out_file)],
                    timeout=timeout_sec + 2.0,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                if proc.returncode == 0 and out_file.is_file() and out_file.stat().st_size > 0:
                    return out_file.read_bytes()
                if proc.stderr:
                    print(f"TouchMic: portal helper stderr: {proc.stderr.strip()}", file=sys.stderr, flush=True)
            except (OSError, subprocess.SubprocessError) as err:
                print(f"TouchMic: portal helper error: {err}", file=sys.stderr, flush=True)
            with contextlib.suppress(OSError):
                out_file.unlink()
    return _capture_via_portal_direct(timeout_sec=timeout_sec)


def _run_screenshot_commands(commands, out_png, timeout=12):
    for cmd in commands:
        try:
            subprocess.run(
                cmd,
                timeout=timeout,
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if out_png.is_file() and out_png.stat().st_size > 0:
                return out_png.read_bytes()
        except (OSError, subprocess.SubprocessError):
            with contextlib.suppress(OSError):
                out_png.unlink()
            continue
    return None


def capture_screenshot():
    """Capture screen on Linux (Wayland/X11) as PNG/JPEG bytes."""
    is_wayland = bool(os.getenv("WAYLAND_DISPLAY"))
    with tempfile.TemporaryDirectory(prefix="touchmic-shot-") as tmp:
        out_png = Path(tmp) / "screen.png"

        if is_wayland:
            # 1. Silent Wayland compositors (Sway/Hyprland/KDE)
            fast_cmds = []
            if shutil.which("grim"):
                fast_cmds.append(["grim", str(out_png)])
            if shutil.which("spectacle"):
                fast_cmds.append(["spectacle", "-b", "-n", "-o", str(out_png)])
            data = _run_screenshot_commands(fast_cmds, out_png, timeout=8)
            if data:
                return _compress_screenshot(data)

            # 2. GNOME Shell D-Bus (silent where permitted)
            data = _capture_via_gnome_shell(out_png)
            if data:
                return _compress_screenshot(data)

            # 3. XDG Desktop Portal (built-in on Ubuntu 22.04/24.04 GNOME Wayland, zero extra deps)
            data = _capture_via_portal(timeout_sec=14.0)
            if data:
                return _compress_screenshot(data)

            # 4. gnome-screenshot fallback
            if shutil.which("gnome-screenshot"):
                data = _run_screenshot_commands([["gnome-screenshot", "-f", str(out_png)]], out_png, timeout=14)
                if data:
                    return _compress_screenshot(data)
        else:
            # X11 desktop
            x11_cmds = []
            if shutil.which("scrot"):
                x11_cmds.append(["scrot", str(out_png)])
            if shutil.which("gnome-screenshot"):
                x11_cmds.append(["gnome-screenshot", "-f", str(out_png)])
            if shutil.which("spectacle"):
                x11_cmds.append(["spectacle", "-b", "-n", "-o", str(out_png)])
            if shutil.which("import"):
                x11_cmds.append(["import", "-window", "root", str(out_png)])
            if shutil.which("xfce4-screenshooter"):
                x11_cmds.append(["xfce4-screenshooter", "-f", "-s", str(out_png)])
            data = _run_screenshot_commands(x11_cmds, out_png, timeout=10)
            if data:
                return _compress_screenshot(data)

            data = _capture_via_gnome_shell(out_png)
            if data:
                return _compress_screenshot(data)

            data = _capture_via_portal(timeout_sec=14.0)
            if data:
                return _compress_screenshot(data)

            # X11 Gdk fallback (only when running on X11)
            try:
                import gi
                gi.require_version("Gdk", "3.0")
                from gi.repository import Gdk

                root = Gdk.get_default_root_window()
                if root is not None:
                    pixbuf = Gdk.pixbuf_get_from_window(root, 0, 0, root.get_width(), root.get_height())
                    if pixbuf is not None:
                        ok, buf = pixbuf.save_to_bufferv("jpeg", ["quality"], ["85"])
                        if ok and buf:
                            return bytes(buf)
            except Exception:
                pass

    raise OSError("Screenshot capture unavailable on this desktop")


def _to_png_bytes(path, raw_data, ext):
    if (ext or "").lower() == "png" or raw_data.startswith(b"\x89PNG"):
        return raw_data
    try:
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf

        pixbuf = GdkPixbuf.Pixbuf.new_from_file(str(path))
        ok, png_data = pixbuf.save_to_bufferv("png", [], [])
        if ok and png_data:
            return bytes(png_data)
    except Exception:
        pass
    return None


def stage_image(data, ext="jpg", base_dir=None):
    """Save image to ~/Pictures/TouchMic and copy to Wayland/X11 clipboard.

    Returns (saved_path, clipboard_ok).
    """
    saved = save_received_image(data, ext, base_dir=base_dir)
    clipboard_ok = False
    png_data = _to_png_bytes(saved, data, ext)
    mime = "image/png" if png_data is not None else "image/jpeg"
    payload = png_data if png_data is not None else data

    if os.getenv("WAYLAND_DISPLAY") and shutil.which("wl-copy"):
        try:
            subprocess.run(
                ["wl-copy", "--type", mime],
                input=payload,
                timeout=10,
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            clipboard_ok = True
        except (OSError, subprocess.SubprocessError):
            clipboard_ok = False

    if not clipboard_ok and os.getenv("DISPLAY") and shutil.which("xclip"):
        try:
            subprocess.run(
                ["xclip", "-selection", "clipboard", "-t", mime, "-i"],
                input=payload,
                timeout=10,
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            clipboard_ok = True
        except (OSError, subprocess.SubprocessError):
            clipboard_ok = False

    if clipboard_ok:
        # Give wl-copy/xclip and the compositor a brief moment to claim the selection
        # and restore window focus before the phone sends Ctrl+V.
        time.sleep(0.08)

    return saved, clipboard_ok


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--portal-capture":
        captured = _capture_via_portal_direct(timeout_sec=14.0)
        if captured:
            Path(sys.argv[2]).write_bytes(captured)
            sys.exit(0)
        sys.exit(1)
