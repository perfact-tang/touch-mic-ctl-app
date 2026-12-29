# TouchMic 接收器 1.3.0

## 语言 · Language · 言語

默认跟随系统。Mac 在菜单栏 TouchMic → 语言，Windows 和 Ubuntu 在接收器窗口中选择。可以切换简体中文、日本語、English 或跟随系统。设置保留在当前设备。Linux 命令行可用 `--language zh`、`--language ja`、`--language en` 或 `--language system` 临时指定。

Choose Language in the TouchMic menu on Mac or in the receiver window on Windows and Ubuntu. Select System default to follow the OS. The Linux CLI supports `--language en`, `ja`, `zh` or `system` for one session.

Mac はメニューバーの TouchMic → 言語、Windows と Ubuntu は受信アプリの「言語」から切り替えます。「システムに合わせる」で OS の言語に戻せます。Linux では `--language ja` で今回だけ日本語にできます。

安卓端先配对目标电脑，进入「设定」选对应系统。触控板、普通快捷键和 Fn 导航组合直接通过蓝牙 HID 工作。手机收音、发送文字和 Mac 独立 Fn 需要启动接收器。一次使用一台电脑，只和可信设备配对，结束后可以退出接收器。

## 安装

### Mac · macOS 13 以上，Apple 芯片或 Intel

1. 更新前退出菜单栏已有的 TouchMic。双击 `TouchMic-Mac-1.3.0.pkg`，按安装器提示安装到「应用程序」文件夹（`/Applications`），打开 **TouchMic Receiver**。允许蓝牙访问。菜单栏出现 TouchMic 即可开始。登录后需要重新打开接收器。
2. 使用麦克风需要 [BlackHole 2ch](https://existential.audio/blackhole/)。菜单也提供获取入口。驱动需单独授权安装，确认「音频 MIDI 设置」中为 48,000 Hz 双声道。已有可用驱动可跳过。若没有识别到设备，按驱动提示重启。
3. 若蓝牙服务未就绪，从菜单点「重新连接蓝牙服务」。本地预览版应用使用临时签名，安装包未公证。其他 Mac 如遇安全提示，请核实来源和校验值后使用系统提供的确认流程，或本机从源码构建。

### Windows 10 / 11 · x64

1. 退出旧接收器，双击 `TouchMic-Windows-x64-1.3.0.exe`。安装包包含 Python 和依赖，安装到当前用户并创建桌面快捷方式。此版本未使用商业代码签名证书。可通过系统「已安装的应用」卸载。
2. 打开 TouchMic 后会自动检测本机或 USB 蓝牙适配器，直接选中并点击「启动接收器」。关闭窗口后会隐藏到任务栏托盘继续在后台运行，点击托盘图标可重新显示窗口，右键托盘图标可退出。也可按需在「更多蓝牙设置 → COM 端口」添加 **传入** 端口并在 TouchMic 中选择或输入。需要切换适配器或端口时请先从托盘退出再重开。蓝牙驱动须支持经典蓝牙串口 SPP。
3. 使用收音时先安装 [VB-CABLE](https://vb-audio.com/Cable/) 并按要求重启，建议双声道 48,000 Hz。接收器写入 CABLE Input，录音软件选择 **CABLE Output**。如已重命名设备或有多条虚拟线缆，请手动检查对应关系。程序只在能识别唯一 CABLE Output 时提示切换，保留独立的通信设备设置。
4. 源码方式仍可通过 `Start-Windows.bat` 启动，需要 Python 3、py 启动器和网络安装依赖。若需手工指定虚拟输出，使用 `python touchmic.py --list` 查看，再运行 `python touchmic.py --port COM5 --output 4`，用实际编号替换。指定输出时不提示切换输入，切勿选物理扬声器以免啸叫。

### Ubuntu 桌面 · 建议 24.04 LTS

1. 双击 `TouchMic-Ubuntu-1.3.0_all.deb`，用「应用中心」或「软件安装」打开并确认安装。可能需要联网安装依赖。之后在应用列表打开 **TouchMic**。也可以在安装包目录执行 `sudo apt install ./TouchMic-Ubuntu-1.3.0_all.deb`。
2. 启动后会在任务栏托盘显示图标，关闭窗口后仍保留在后台运行，可从托盘图标重新打开窗口或退出。在系统蓝牙设置里配对手机，首次使用时允许蓝牙服务授权。手机「设定」里选 **Ubuntu**。接收器通过 BlueZ 注册专用蓝牙服务（自动支持内置及 USB 蓝牙适配器），默认使用 RFCOMM 通道 22。若通道冲突，可以运行 `touchmic --gui --channel 23`。请勿同时运行两个接收器。
3. 收音通过 PulseAudio 或带 pulse 兼容服务的 PipeWire 工作。首次收音时创建 **TouchMic** 虚拟输入，退出接收器时卸载。若会议应用在收音前已启动，可能需要刷新输入列表。文字支持 Wayland 的 wl-copy 和 X11 的 xclip。普通输入框使用 Ctrl+V，终端有时使用 Ctrl+Shift+V，可手动粘贴。

### 独立 Linux 命令行版

解压 `TouchMic-Linux-CLI-1.3.0.tar.gz` 后进入 `TouchMic-CLI` 目录。在 Debian / Ubuntu 上可用 `./install-deps.sh` 安装系统依赖。其他发行版请配置 Python 3.10+、dbus-python、PyGObject、BlueZ、pactl、wl-clipboard 或 xclip。

```sh
./linux_receiver.py
./linux_receiver.py --help
```

用当前桌面用户运行，勿以 root 启动。收到提示后输入 y 并回车确认，其余输入取消。可用 `--no-prompts` 关闭提示，Ctrl+C 退出。无图形会话时不能写入桌面剪贴板。系统需要可用的用户音频会话。

## 使用

- **手机收音**。点中间麦克风启动，电脑确认音频设备就绪后才会录音。首次收到非静音音频时，若系统使用其他输入，电脑会询问是否切换。停止或断开时，如果默认输入仍为虚拟麦克风，会询问是否恢复。确认之前不会主动改动设置。独立指定了录音设备的会议应用需要在应用内选对输入，并解除静音。扬声器维持原来的输出。
- **文字**。长按中央按钮切换为橘色键盘，正在进行的收音会停止。先在电脑点选输入框，再在手机点键盘、输入并发送。接收器写入电脑剪贴板后由手机发出 ⌘V 或 Ctrl+V。不会额外发送回车，支持 UTF-8 文字和换行，每次最多 16 KiB。会覆盖原剪贴板，系统历史或第三方剪贴板管理器可能保留文字。不要发送密码。无焦点、禁止粘贴或修改了快捷键的应用可能需要手动粘贴。收不到确认时先检查输入框，避免重复。
- **Fn**。Fn 搭配方向键、退格和回车时映射为 Home、End、Page Up、Page Down、Delete 和数字键盘回车。Mac 单独 Fn 需要停止收音并允许接收器使用辅助功能权限，系统是否响应模拟的 Fn 或地球键取决于设置。Windows 与 Ubuntu 不提供单独硬件 Fn。
- **Wi-Fi 局域网操控**。同一局域网下，在电脑端勾选或开启「允许 Wi-Fi 扫描」后会显示 6 位 PIN 配对码。在手机 App 的连接页点击「扫描局域网设备」（或手动输入电脑局域网 IP），选择目标电脑并输入一次 6 位 PIN 码完成信任配对，之后即可直接通过 Wi-Fi 进行触控板操控、快捷键、文字发送和手机收音。关闭「允许 Wi-Fi 扫描」会立即停止被扫描和 Wi-Fi 连接。
- **传输**。蓝牙模式下音频经配对的蓝牙 RFCOMM 连接传输，16 kHz、单声道、PCM16，每帧 20 毫秒，每十帧确认；Wi-Fi 模式下经局域网 TCP 传输。Mac、Windows 做 48 kHz 双声道转换。应用不保存录音，也不通过网络上传语音或文字。
