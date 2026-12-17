"""Verify a built release against the public site or a preview channel."""
from hashlib import sha256
import io
from pathlib import Path
import sys
from urllib.request import urlopen, Request
from zipfile import ZipFile

from build import CHECKS, DIST, HOST, OUT, PLATFORMS, LANGUAGES, download_name

def verify(host):
    def fetch(path, local, attachment=False):
        with urlopen(Request(host + path, headers={"Cache-Control": "no-cache"}), timeout=60) as response:
            if attachment and response.headers.get_content_disposition() != "attachment":
                raise ValueError(f"Missing attachment header on {path}")
            data = response.read()
        if data != local.read_bytes():
            raise ValueError(f"Content mismatch on {path}")
        print("OK", path, len(data), "bytes")
        return data

    fetch("/", OUT / "index.html")
    fetch("/wishlist/", OUT / "wishlist/index.html")
    for key in LANGUAGES:
        for path in ("privacy", "wishlist"):
            fetch(f"/{key}/{path}/", OUT / key / path / "index.html")
        fetch(f"/{key}/", OUT / key / "index.html")
    for asset in ("site.css", "site.js", "wishlist.js", "choose.js", "wave.svg", "logo.svg", "touchmic.png", "robots.txt", "sitemap.xml"):
        fetch("/" + asset, OUT / asset)

    def get_file(name):
        return fetch("/downloads/" + name, OUT / "downloads" / name, True)

    manifest = get_file(CHECKS).decode()
    hashes = {name: digest for digest, name in (line.split() for line in manifest.splitlines())}
    if set(hashes) != {download_name(row[2]) for row in PLATFORMS}:
        raise ValueError("Unexpected download list")
    for _, _, source in PLATFORMS:
        name = download_name(source)
        data = get_file(name)
        if sha256(data).hexdigest() != hashes[name]:
            raise ValueError(f"Bad SHA-256 for {name}")
        if name.endswith(".zip"):
            with ZipFile(io.BytesIO(data)) as archive:
                if archive.testzip() is not None:
                    raise ValueError("Corrupt ZIP")
                data = archive.read(source)
        if data != (DIST / source).read_bytes():
            raise ValueError(f"Package differs from original {source}")
    print("All four published installers match the original files.")

if __name__ == "__main__":
    verify(sys.argv[1].rstrip("/") if len(sys.argv) > 1 else HOST)
