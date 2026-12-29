"""Create a Debian binary package and a standalone Linux CLI source archive."""
import io
from pathlib import Path
import tarfile

here = Path(__file__).resolve().parent
root = here.parents[1]
dist = root/'dist'
dist.mkdir(exist_ok=True)
version = "1.4.0"
sources = {name:(here.parent/name).read_bytes() for name in ("linux_receiver.py","touchmic.py","languages.py","media_store.py","linux_media.py","wifi_server.py","wifi_input_linux.py")}
control = f"""Package: touchmic-receiver
Version: {version}
Section: sound
Priority: optional
Architecture: all
Maintainer: TouchMic Project <touchmic@localhost>
Depends: python3 (>= 3.10), python3-dbus, python3-gi, gir1.2-gtk-3.0, bluez, pulseaudio-utils, wl-clipboard, xclip
Recommends: gir1.2-ayatanaappindicator3-0.1 | gir1.2-appindicator3-0.1, gnome-screenshot | grim | scrot, xdotool
Description: TouchMic Bluetooth microphone and text receiver
 Receives microphone audio and Unicode text from a paired Android phone.
 Uses the desktop user's BlueZ and PipeWire-Pulse or PulseAudio session.
"""
postinst = """#!/bin/sh
set -e
if [ "$1" = "configure" ]; then
    modprobe uinput 2>/dev/null || true
    if command -v udevadm >/dev/null 2>&1; then
        udevadm control --reload-rules 2>/dev/null || true
        udevadm trigger --subsystem-match=misc --sysname-match=uinput 2>/dev/null || true
        udevadm trigger --name-match=uinput 2>/dev/null || true
    fi
fi
"""
udev_rule = 'KERNEL=="uinput", SUBSYSTEM=="misc", OPTIONS+="static_node=uinput", MODE="0660", TAG+="uaccess"\n'
desktop = """[Desktop Entry]
Name=TouchMic
Comment=Bluetooth microphone and text receiver
Comment[ja]=スマホのマイクとテキストを Bluetooth で受信
Comment[zh_CN]=接收手机麦克风与文字
Exec=/usr/bin/touchmic --gui
Terminal=false
Icon=touchmic
Type=Application
StartupNotify=false
Categories=AudioVideo;Audio;
"""
autostart_desktop = """[Desktop Entry]
Name=TouchMic
Comment=Bluetooth microphone and text receiver
Comment[ja]=スマホのマイクとテキストを Bluetooth で受信
Comment[zh_CN]=接收手机麦克风与文字
Exec=/usr/bin/touchmic --gui --minimized
Terminal=false
Icon=touchmic
Type=Application
StartupNotify=false
X-GNOME-Autostart-enabled=true
Categories=AudioVideo;Audio;
"""
def pack(files, compression="xz"):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:"+compression, format=tarfile.GNU_FORMAT) as tf:
        folders = {part.as_posix() for name in files for part in Path(name).parents if part.as_posix() != "."}
        for folder in sorted(folders):
            info = tarfile.TarInfo("./"+folder+"/")
            info.type, info.mode = tarfile.DIRTYPE, 0o755
            info.uname = info.gname = "root"
            tf.addfile(info)
        for name, data in files.items():
            info=tarfile.TarInfo("./"+name)
            info.mode = 0o755 if name.endswith(("bin/touchmic","linux_receiver.py","install-deps.sh","postinst")) else 0o644
            info.uid=info.gid=0
            info.uname=info.gname="root"
            info.size=len(data)
            tf.addfile(info,io.BytesIO(data))
    return buf.getvalue()

files={"usr/lib/touchmic/"+k:v for k,v in sources.items()}
files.update({
    "usr/bin/touchmic":b'#!/bin/sh\nexec /usr/bin/python3 -Es /usr/lib/touchmic/linux_receiver.py "$@"\n',
    "usr/share/applications/touchmic.desktop":desktop.encode(),
    "etc/xdg/autostart/touchmic.desktop":autostart_desktop.encode(),
    "usr/share/icons/hicolor/256x256/apps/touchmic.png":(here/'assets/touchmic.png').read_bytes(),
    "usr/share/doc/touchmic-receiver/copyright":(root/"LICENSE").read_bytes(),
    "usr/share/doc/touchmic-receiver/README.md":(here.parent/"README.md").read_bytes(),
    "lib/udev/rules.d/70-touchmic-uinput.rules":udev_rule.encode(),
    "etc/modules-load.d/touchmic-uinput.conf":b"uinput\n",
})
with (dist/f"TouchMic-Ubuntu-{version}_all.deb").open("wb") as deb:
    deb.write(b"!<arch>\n")
    for name,data in [
        ("debian-binary",b"2.0\n"),
        ("control.tar.xz",pack({"control":control.encode(),"postinst":postinst.encode()})),
        ("data.tar.xz",pack(files)),
    ]:
        deb.write(f"{name:<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(data):<10}`\n".encode())
        deb.write(data)
        if len(data)%2:
            deb.write(b"\n")

install_deps = f"""#!/bin/sh
set -eu
sudo apt-get install -y python3 python3-dbus python3-gi gir1.2-gtk-3.0 bluez pulseaudio-utils wl-clipboard xclip gnome-screenshot xdotool
printf '%s' '{udev_rule}' | sudo tee /etc/udev/rules.d/70-touchmic-uinput.rules >/dev/null
printf 'uinput\\n' | sudo tee /etc/modules-load.d/touchmic-uinput.conf >/dev/null
sudo modprobe uinput || true
sudo udevadm control --reload-rules || true
sudo udevadm trigger --subsystem-match=misc --sysname-match=uinput || true
"""
sources.update({"README.md":(here.parent/"README.md").read_bytes(),"LICENSE":(root/"LICENSE").read_bytes(),
    "install-deps.sh":install_deps.encode()})
(dist/f"TouchMic-Linux-CLI-{version}.tar.gz").write_bytes(pack({"TouchMic-CLI/"+n:d for n,d in sources.items()},"gz"))
