#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
root="$PWD"
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
bash receiver/mac/build.sh
mkdir -p "$temp/payload"
ditto "dist/TouchMic Receiver.app" "$temp/payload/TouchMic Receiver.app"
cd "$temp"
pkgbuild --analyze --root payload components.plist
plutil -replace 0.BundleIsRelocatable -bool NO components.plist
pkgbuild --root payload --component-plist components.plist --install-location /Applications \
    --identifier com.vibecodingjapan.touchmicctl.receiver.pkg --version 1.3.0 --ownership recommended TouchMic.pkg
cat > welcome.html <<'HTML'
<html><head><meta charset="utf-8"></head><body style="font:15px -apple-system">
<h2>TouchMic Receiver</h2>
<p>通过蓝牙接收手机文字和麦克风声音。</p>
<p>更新前请先退出菜单栏的 TouchMic。安装完成后，在个人「应用程序」文件夹打开 TouchMic Receiver，并允许蓝牙访问。</p>
<p>文字输入可直接使用。手机收音需要单独安装 BlackHole 2ch，可从 TouchMic 菜单获取。</p>
</body></html>
HTML
cat >distribution.xml <<'XML'
<installer-gui-script minSpecVersion="2">
<title>TouchMic Receiver</title>
<welcome file="welcome.html" mime-type="text/html"/>
<options customize="never" require-scripts="false" hostArchitectures="arm64,x86_64"/>
<domains enable_anywhere="false" enable_currentUserHome="true" enable_localSystem="false"/>
<volume-check><allowed-os-versions><os-version min="13.0"/></allowed-os-versions></volume-check>
<choices-outline><line choice="receiver"/></choices-outline>
<choice id="receiver" title="TouchMic Receiver" visible="false">
<pkg-ref id="com.vibecodingjapan.touchmicctl.receiver.pkg"/>
</choice>
<pkg-ref id="com.vibecodingjapan.touchmicctl.receiver.pkg" version="1.3.0">TouchMic.pkg</pkg-ref>
</installer-gui-script>
XML
mkdir -p resources/{en,ja,zh-Hans}.lproj
mv welcome.html resources/zh-Hans.lproj/
cat >resources/en.lproj/welcome.html <<'HTML'
<html><head><meta charset="utf-8"></head><body style="font:15px -apple-system">
<h2>TouchMic Receiver</h2>
<p>Receive text and microphone audio from your phone over Bluetooth.</p>
<p>Before updating, quit TouchMic from the menu bar. After installing, open TouchMic Receiver from your personal Applications folder and allow Bluetooth access.</p>
<p>Text is ready to use. To use the microphone, install BlackHole 2ch from the TouchMic menu. Choose Language in the same menu to change languages.</p>
</body></html>
HTML
cat >resources/ja.lproj/welcome.html <<'HTML'
<html><head><meta charset="utf-8"></head><body style="font:15px -apple-system">
<h2>TouchMic Receiver</h2>
<p>スマホから Bluetooth でテキストとマイク音声を受信します。</p>
<p>更新前にメニューバーから TouchMic を終了してください。インストール後、ホームの「アプリケーション」から TouchMic Receiver を開き、Bluetooth の使用を許可します。</p>
<p>テキストはすぐに送信できます。マイクを使うには TouchMic メニューから BlackHole 2ch を入手してください。「言語」から表示言語を変更できます。</p>
</body></html>
HTML
productbuild --distribution distribution.xml --package-path . --resources resources "$root/dist/TouchMic-Mac-1.3.0.pkg"
