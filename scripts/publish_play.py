#!/usr/bin/env python3
"""Build and publish the Google Play AAB via Google Play Android Developer API v3.

Reads configuration from local.properties (or environment variables):
  TOUCHMIC_PLAY_SERVICE_ACCOUNT=/path/to/play-service-account.json
  TOUCHMIC_STORE_FILE=/path/to/upload-keystore.jks
  TOUCHMIC_STORE_PASSWORD=...
  TOUCHMIC_KEY_ALIAS=...
  TOUCHMIC_KEY_PASSWORD=...

Usage examples:
  python3 scripts/publish_play.py --track internal
  python3 scripts/publish_play.py --track alpha --notes-zh "新增截图与 Wi-Fi 优化"
  python3 scripts/publish_play.py --track production
"""
import argparse
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_NAME = "com.vibecodingjapan.touchmicctl"
DEFAULT_AAB = ROOT / "app/build/outputs/bundle/playRelease/app-play-release.aab"
SCOPE = "https://www.googleapis.com/auth/androidpublisher"
API_BASE = f"https://androidpublisher.googleapis.com/androidpublisher/v3/applications/{PACKAGE_NAME}"


def load_local_properties():
    props = {}
    prop_file = ROOT / "local.properties"
    if prop_file.is_file():
        for raw in prop_file.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            props[k.strip()] = v.strip().replace("\\:", ":").replace("\\\\", "\\")
    return props


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def sign_rs256(private_key_pem: str, signing_input: bytes) -> bytes:
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding

        key = serialization.load_pem_private_key(private_key_pem.encode("utf-8"), password=None)
        return key.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())
    except ImportError:
        with tempfile.NamedTemporaryFile("w", suffix=".pem", delete=False) as kf:
            kf.write(private_key_pem)
            key_path = kf.name
        try:
            os.chmod(key_path, 0o600)
            proc = subprocess.run(
                ["openssl", "dgst", "-sha256", "-sign", key_path],
                input=signing_input,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True,
            )
            return proc.stdout
        finally:
            try:
                os.remove(key_path)
            except OSError:
                pass


def get_access_token(sa_path: Path) -> str:
    sa = json.loads(sa_path.read_text(encoding="utf-8"))
    now = int(time.time())
    header = b64url(json.dumps({"alg": "RS256", "typ": "JWT"}).encode("utf-8"))
    claim = b64url(
        json.dumps(
            {
                "iss": sa["client_email"],
                "scope": SCOPE,
                "aud": sa.get("token_uri", "https://oauth2.googleapis.com/token"),
                "iat": now,
                "exp": now + 3600,
            }
        ).encode("utf-8")
    )
    signing_input = f"{header}.{claim}".encode("ascii")
    sig = b64url(sign_rs256(sa["private_key"], signing_input))
    assertion = f"{header}.{claim}.{sig}"

    body = urllib.parse.urlencode(
        {"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion}
    ).encode("ascii")
    req = urllib.request.Request(
        sa.get("token_uri", "https://oauth2.googleapis.com/token"),
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))["access_token"]


def api_request(token: str, method: str, url: str, payload=None, content_type="application/json"):
    data = None
    headers = {"Authorization": f"Bearer {token}"}
    if payload is not None:
        if isinstance(payload, (bytes, bytearray)):
            data = payload
        else:
            data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = content_type
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            raw = resp.read()
            return json.loads(raw.decode("utf-8")) if raw else {}
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Google Play API {method} {url} failed ({err.code}):\n{detail}") from err


def build_bundle():
    gradlew = ROOT / ("gradlew.bat" if os.name == "nt" else "gradlew")
    env = os.environ.copy()
    mac_jbr = Path("/Applications/Android Studio.app/Contents/jbr/Contents/Home")
    if "JAVA_HOME" not in env and mac_jbr.is_dir():
        env["JAVA_HOME"] = str(mac_jbr)
    print("Building :app:bundlePlayRelease ...")
    subprocess.run([str(gradlew), ":app:bundlePlayRelease"], cwd=str(ROOT), env=env, check=True)


def main():
    parser = argparse.ArgumentParser(description="Publish TouchMic AAB to Google Play")
    parser.add_argument("--track", default="alpha", choices=["internal", "alpha", "beta", "production"],
                        help="Target track: internal, alpha (closed testing), beta (open testing), or production")
    parser.add_argument("--status", default="completed", choices=["completed", "draft"],
                        help="Release status (use 'draft' if your Play app is not yet fully published)")
    parser.add_argument("--aab", type=Path, default=None, help="Path to existing .aab (skips gradle build if set)")
    parser.add_argument("--notes-en", default="", help="Release notes (en-US)")
    parser.add_argument("--notes-ja", default="", help="Release notes (ja-JP)")
    parser.add_argument("--notes-zh", default="", help="Release notes (zh-CN)")
    args = parser.parse_args()

    props = load_local_properties()
    sa_raw = os.getenv("TOUCHMIC_PLAY_SERVICE_ACCOUNT") or props.get("TOUCHMIC_PLAY_SERVICE_ACCOUNT")
    if not sa_raw:
        sys.exit("Missing TOUCHMIC_PLAY_SERVICE_ACCOUNT in local.properties or environment.")
    sa_path = Path(sa_raw).expanduser()
    if not sa_path.is_absolute():
        sa_path = (ROOT / sa_path).resolve()
    if not sa_path.is_file():
        sys.exit(f"Service account JSON not found: {sa_path}")

    if args.aab is None:
        if not (os.getenv("TOUCHMIC_STORE_FILE") or props.get("TOUCHMIC_STORE_FILE")):
            sys.exit("Missing TOUCHMIC_STORE_FILE in local.properties (upload keystore required for Play AAB).")
        build_bundle()
        aab_path = DEFAULT_AAB
    else:
        aab_path = args.aab.resolve()

    if not aab_path.is_file():
        sys.exit(f"AAB not found: {aab_path}")

    print("Authenticating with Google Play Android Developer API ...")
    token = get_access_token(sa_path)

    print("Creating Play edit session ...")
    edit = api_request(token, "POST", f"{API_BASE}/edits", {})
    edit_id = edit["id"]

    print(f"Uploading {aab_path.name} ({aab_path.stat().st_size} bytes) ...")
    upload_url = (
        f"https://androidpublisher.googleapis.com/upload/androidpublisher/v3/applications/"
        f"{PACKAGE_NAME}/edits/{edit_id}/bundles?uploadType=media"
    )
    bundle = api_request(token, "POST", upload_url, aab_path.read_bytes(), "application/octet-stream")
    version_code = bundle["versionCode"]
    print(f"Uploaded bundle versionCode={version_code}")

    release_notes = []
    for lang, text in (("en-US", args.notes_en), ("ja-JP", args.notes_ja), ("zh-CN", args.notes_zh)):
        if text.strip():
            release_notes.append({"language": lang, "text": text.strip()})

    release_obj = {"versionCodes": [str(version_code)], "status": args.status}
    if release_notes:
        release_obj["releaseNotes"] = release_notes

    print(f"Assigning versionCode={version_code} to track '{args.track}' (status={args.status}) ...")
    api_request(token, "PUT", f"{API_BASE}/edits/{edit_id}/tracks/{args.track}",
                {"track": args.track, "releases": [release_obj]})

    print("Committing edit ...")
    api_request(token, "POST", f"{API_BASE}/edits/{edit_id}:commit")
    print(f"SUCCESS: Published versionCode={version_code} to Google Play track '{args.track}'.")


if __name__ == "__main__":
    main()
