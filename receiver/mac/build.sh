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
codesign --force --sign - "$output"
