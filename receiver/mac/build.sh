#!/bin/bash
set -eu
cd "$(dirname "$0")"
output="${1:-../../dist/TouchMic Receiver.app}"
mkdir -p "$output/Contents/MacOS"
cp Info.plist "$output/Contents/"
mkdir -p "$output/Contents/Resources"
cp -R en.lproj ja.lproj zh-Hans.lproj "$output/Contents/Resources/"
cp TouchMic.icns "$output/Contents/Resources/"
xcrun clang -arch arm64 -arch x86_64 -O2 -Wall -fobjc-arc -mmacosx-version-min=13.0 -framework Cocoa -framework IOBluetooth -framework AudioToolbox -framework CoreAudio -framework ApplicationServices -framework Security Receiver.m InputSwitch.m Language.m WifiServer.m -o "$output/Contents/MacOS/TouchMicReceiver"
identity="${TOUCHMIC_SIGN_IDENTITY:-}"
if [ -z "$identity" ]; then
    identity="$(security find-identity -v -p codesigning 2>/dev/null | sed -n 's/.*"\(Developer ID Application:[^"]*\)".*/\1/p' | head -n 1 || true)"
fi
if [ -z "$identity" ]; then
    identity="$(security find-identity -v -p codesigning 2>/dev/null | sed -n 's/.*"\(Apple Development:[^"]*\)".*/\1/p' | head -n 1 || true)"
fi
if [ -n "$identity" ]; then
    echo "Signing with: $identity"
    codesign --force --options runtime --sign "$identity" "$output"
else
    echo "Signing ad-hoc (no Developer ID / Apple Development certificate found)"
    codesign --force --sign - "$output"
fi
