#!/bin/bash
set -eu
cd "$(dirname "$0")"
for app in "./TouchMic Receiver.app" "../dist/TouchMic Receiver.app" "$HOME/Applications/TouchMic Receiver.app" "/Applications/TouchMic Receiver.app"; do
    if [ -d "$app" ]; then
        exec open "$app"
    fi
done
if [ -f mac/build.sh ]; then
    bash mac/build.sh
    exec open "../dist/TouchMic Receiver.app"
fi
echo '请安装 TouchMic Receiver.app 后再启动。'
exit 1
