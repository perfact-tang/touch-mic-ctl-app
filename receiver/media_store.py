"""Shared storage helper for images received from the phone."""
from datetime import datetime
from pathlib import Path
import re

VALID_EXTS = {"jpg", "jpeg", "png", "webp", "gif", "bmp"}


def received_images_dir(base_dir=None):
    """Return ~/Pictures/TouchMic (or custom base_dir) and ensure it exists."""
    folder = Path(base_dir) if base_dir is not None else (Path.home() / "Pictures" / "TouchMic")
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def sanitize_ext(ext):
    cleaned = re.sub(r"[^a-z0-9]", "", (ext or "jpg").lower())
    if cleaned == "jpeg":
        cleaned = "jpg"
    return cleaned if cleaned in VALID_EXTS else "jpg"


def save_received_image(data, ext="jpg", base_dir=None):
    """Save image bytes into ~/Pictures/TouchMic and return the saved Path."""
    folder = received_images_dir(base_dir)
    suffix = sanitize_ext(ext)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    candidate = folder / f"TouchMic-{stamp}.{suffix}"
    counter = 1
    while candidate.exists():
        candidate = folder / f"TouchMic-{stamp}-{counter}.{suffix}"
        counter += 1
    candidate.write_bytes(data)
    return candidate
