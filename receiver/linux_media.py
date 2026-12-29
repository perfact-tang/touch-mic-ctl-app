"""Linux/Ubuntu screenshot capture and clipboard image staging + folder saving."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from media_store import save_received_image


def capture_screenshot():
    """Capture screen on Linux (Wayland/X11) as PNG/JPEG bytes."""
    with tempfile.TemporaryDirectory(prefix="touchmic-shot-") as tmp:
        out_png = Path(tmp) / "screen.png"
        commands = []
        if os.getenv("WAYLAND_DISPLAY"):
            if shutil.which("grim"):
                commands.append(["grim", str(out_png)])
            if shutil.which("gnome-screenshot"):
                commands.append(["gnome-screenshot", "-f", str(out_png)])
            if shutil.which("spectacle"):
                commands.append(["spectacle", "-b", "-n", "-o", str(out_png)])
        if shutil.which("gnome-screenshot") and ["gnome-screenshot", "-f", str(out_png)] not in commands:
            commands.append(["gnome-screenshot", "-f", str(out_png)])
        if shutil.which("scrot"):
            commands.append(["scrot", str(out_png)])
        if shutil.which("import"):
            commands.append(["import", "-window", "root", str(out_png)])
        if shutil.which("xfce4-screenshooter"):
            commands.append(["xfce4-screenshooter", "-f", "-s", str(out_png)])

        for cmd in commands:
            try:
                subprocess.run(
                    cmd,
                    timeout=8,
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                if out_png.is_file() and out_png.stat().st_size > 0:
                    return out_png.read_bytes()
            except (OSError, subprocess.SubprocessError):
                continue

        # Fallback: GNOME Shell D-Bus screenshot or Gdk root window (X11)
        try:
            import gi
            gi.require_version("Gdk", "3.0")
            from gi.repository import Gdk

            root = Gdk.get_default_root_window()
            if root is not None:
                pixbuf = Gdk.pixbuf_get_from_window(root, 0, 0, root.get_width(), root.get_height())
                if pixbuf is not None:
                    ok, data = pixbuf.save_to_bufferv("jpeg", ["quality"], ["85"])
                    if ok and data:
                        return bytes(data)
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
    try:
        if os.getenv("WAYLAND_DISPLAY") and shutil.which("wl-copy"):
            subprocess.run(
                ["wl-copy", "--type", mime],
                input=payload,
                timeout=4,
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            clipboard_ok = True
        elif os.getenv("DISPLAY") and shutil.which("xclip"):
            subprocess.run(
                ["xclip", "-selection", "clipboard", "-t", mime, "-i"],
                input=payload,
                timeout=4,
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            clipboard_ok = True
    except (OSError, subprocess.SubprocessError):
        clipboard_ok = False
    return saved, clipboard_ok
