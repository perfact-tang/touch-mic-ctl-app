# TouchMic

将 Android 手机用作 Mac、Windows 或 Ubuntu 电脑的蓝牙触控板、快捷键面板、文字输入器和外置麦克风。包名为 `com.vibecodingjapan.touchmicctl`，最低 Android 9（API 28）。手机需支持经典蓝牙 HID Device 模式，厂商可能关闭此功能。

[竖屏](docs/portrait.png) · [横屏](docs/landscape.png) · [快捷键设定](docs/settings.png) · [导入配置](docs/import.png)

## 语言 · Language · 言語

1.3.0 将简体中文、日语、英语放在同一个安装包内。手机和电脑各自默认跟随系统，不支持的语言回退到英语。手机从「设定 → 语言」切换，Mac 从菜单栏 TouchMic → 语言切换，Windows 与 Ubuntu 在接收器窗口选择。语言保存在本机，切换时保留自定义键名、设备名和已输入的文字。快捷键备份可选字段 `autoLabel` 表示随界面翻译的预设名称。

On Android, open Settings → Language. On Mac, choose TouchMic → Language in the menu bar. Windows and Ubuntu have a language selector in the receiver window. Choose System default to follow the OS. Custom names are preserved.

Android は「設定 → 言語」、Mac はメニューバーの「TouchMic → 言語」、Windows と Ubuntu は受信アプリの「言語」で変更できます。「システムに合わせる」で OS の言語に戻せます。自分で付けた名前は変更されません。

## 第一次连接

1. 安装预览版 APK，打开 TouchMic，点击「开启蓝牙模式」。Android 12 及以上系统请允许访问附近设备。若系统蓝牙已关，按提示打开。
2. 首次连接 Mac 时，先在 Mac 打开「系统设置 → 蓝牙」并保持窗口打开。在手机点「搜索附近的电脑」，选择自己的 Mac，核对两端提示并确认配对。Windows 也可以从手机搜索。Android 9–11 搜索时需要位置权限，Android 12 及以上使用附近设备权限，应用不推断位置。
   - 已经配对的电脑在下方的已配对列表中。若设备类型不明确，点「显示其他蓝牙设备」。
   - 如果手机没有发现电脑，可以输入电脑的蓝牙地址（Mac 的「系统信息 → 蓝牙 → 控制器」），或点「让电脑搜索手机」，同意在 120 秒内可见。在电脑端找手机的蓝牙名称。部分 Mac 的附近设备列表不显示手机，这时请从手机搜索 Mac。只接受自己电脑发出的配对请求。
3. 若没有自动连接，在左上角列表中点「刷新列表」，再点目标电脑。第一次连接后确认系统类型，避免把 Mac 的 ⌘ 键发成 Windows 的 Ctrl 键。
4. 保持应用在前台。横屏时快捷键竖排在右侧，竖屏时横排在底部。左上角可切换目标电脑，右上角可打开手势指南和设定。
5. 外置麦克风、文字输入和 Mac 独立 Fn 需要[电脑接收器](receiver/README.md)。触控板和普通快捷键无需桌面软件，也无需录音权限。

“已连接”显示 Android HID 服务当前报告的主机数量，区别于已配对列表和已保存的配置。一次控制一台电脑。切换时会释放按键和拖拽，关闭录音。若手机只支持一个 HID 连接，会先断开之前的电脑。离开应用会停止录音和蓝牙 HID 服务，返回后会尝试重连原电脑，录音须手动开启。若更新应用后电脑缓存了旧 HID 描述符，可在两端移除旧配对后重配。

## 安装包

在 dist 目录选用 1.3.0 版。Android 端安装 `TouchMic-1.3.0-preview.apk`。电脑端按平台选一个版本。

| 平台 | 安装文件 | 入口 |
| --- | --- | --- |
| macOS 13+ | TouchMic-Mac-1.3.0.pkg | 个人「应用程序」中的 TouchMic Receiver，支持 Intel 和 Apple 芯片 |
| Windows x64 | TouchMic-Windows-x64-1.3.0.exe | 桌面 TouchMic 图标，自带 Python |
| Ubuntu 桌面 | TouchMic-Ubuntu-1.3.0_all.deb | 在应用中心安装后打开 TouchMic |
| Linux 命令行 | TouchMic-Linux-CLI-1.3.0.tar.gz | 解压后运行 `./linux_receiver.py` |

## 手势

| 操作 | macOS | Windows |
| --- | --- | --- |
| 单指滑动、轻点、连点两下 | 移动指针、左键、双击 | 同左 |
| 两指轻点 | 右键 | 右键 |
| 一指或两指静止按住约 360 毫秒，再移动 | 拖拽，抬起释放 | 同左 |
| 双指平移 | 纵向和横向滚动 | 同左 |
| 双指张开或捏合 | ⌘ 与 = 或 - | Ctrl 与 = 或 - |
| 三指左右滑 | ⌘ Tab，反向加 Shift | Alt Tab，反向加 Shift |
| 三指或四指上滑 | 调度中心，Ctrl ↑ | 任务视图，Win Tab |
| 三指下滑 | 应用窗口，Ctrl ↓ | 显示桌面，Win D |
| 四指左右滑 | 切换空间，Ctrl ← / → | 虚拟桌面，Win Ctrl ← / → |
| 四指下滑 | 显示桌面，F11 | 显示桌面，Win D |

Ubuntu 使用 Ctrl 缩放、Alt+Tab 切换应用、Super+Page Up 或 Page Down 切换工作区、单独 Super 打开活动概览、Super+D 显示桌面。按 GNOME 常用布局映射，实际效果取决于桌面环境的按键设置。

手势由手机识别，通过[蓝牙 HID 组合键鼠](https://developer.android.com/reference/android/bluetooth/BluetoothHidDevice)发送。电脑不会将它识别为 Apple 原生多点触控板或 Windows Precision Touchpad。缩放以快捷键步进，各应用和键盘布局的支持有差异。桌面切换需要预先创建多个桌面并启用相关系统快捷键，手机系统的三指截屏手势也可能拦截操作。

## 快捷键和换机

- 「设定」列出 8 个快捷键。前两键长按编辑。第 3 键点按执行设置的 1–20 次连击，按住后每约 96 毫秒发送一次，松开即停。长按第 4 键可在第 4–8 键中选一个常驻，长按面板中的键可直接编辑。选择只改变配置，不触发按键。
- 可视键盘包含主键、功能与符号、数字小键盘。左右 Command、Option、Shift、Ctrl、Win 或 Super 可以分别选择。再次点选主键可取消主键。单键默认显示键名，组合键默认显示键盘图标。点击名称旁的「图标」可以从 32 个图标中挑选或恢复自动。Fn 适配范围见[接收器说明](receiver/README.md)。
- 电脑配置以蓝牙地址区分。新电脑继承默认配置。可单独调整系统类型、指针速度和滚动方向。系统类型切换时会调整仍使用默认组合的复制、粘贴和撤销键。
- 在「设定 → 导入或导出 JSON」中选全部或单台。导入时先校验，再选择要恢复的条目并确认。同一地址会被覆盖，未选条目保持原样。配置最多 128 份（含默认），单文件最大 512 KiB。
- JSON 包含电脑名称和蓝牙地址，请妥善保管。不会导出系统配对密钥、权限或录音。换手机后需重新配对。电脑蓝牙地址改变时会被视为新设备。
- v2 文件包含 `format=touchmic`、`version=2` 和 `profiles`。配置含 `address`、`name`、`os`、`keys`、`speed`、`natural`、`fourth`（从 0 开始计数，取 3–7）。每个快捷键含 `label`、`key`、`mods`、`repeat` 和 `icon`。左 Ctrl、Shift、Alt、Command/Win/Super 的位值为 1、2、4、8，右侧依次为 16、32、64、128，Fn 为 256。可导入原有 v1 四键文件，缺少的键将自动补全。旧版无法读取 v2 文件。

## 收音和文字

- 点中间麦克风开始或停止。收到声音时，电脑接收器会询问是否切换默认输入。关闭时如系统仍在使用虚拟麦克风，会询问是否恢复。Mac 需要 BlackHole 2ch，Windows 需要 VB-CABLE，Ubuntu 接收器通过 PipeWire-Pulse 或 PulseAudio 创建输入。
- 长按中间按钮切换为橘色键盘并停止收音，再次长按可切回。先在电脑选中输入框，手机点键盘后输入文字，点击「发送」。手机在接收器确认写入剪贴板后发送粘贴快捷键，支持中日文和表情，不额外按回车。发送会覆盖电脑剪贴板。
- 手机和电脑通过蓝牙 RFCOMM 传输，音频连续约 3.5 秒未获确认时停止录音。会议软件若有独立的输入设备或静音设置，需要在软件中调整。

## 构建与验证

使用 Android Studio、Android SDK 36 和 JDK 17 或更高的兼容 JDK。配置 ANDROID_HOME 或在本机 local.properties 中设置 sdk.dir。

```sh
./gradlew assemblePreview testDebugUnitTest lintDebug
python3 -m unittest discover -s receiver
```

可安装预览包在 `app/build/outputs/apk/preview/app-preview.apk`，经过 R8 压缩，使用本机调试签名。商店发布需为 release 构建配置独立签名。仓库不含私钥。

验证环境为 Android 15 模拟器和两个 [Bumble 虚拟蓝牙主机](https://google.github.io/bumble/transports/android_emulator.html)。测试覆盖配对、HID 按键和指针报文、切换主机、前后台重连、JSON 选择性迁移、并行蓝牙音频以及接收器失去响应时停录。音频测试通过伪串口接入本项目接收器，使用模拟音频输出。1.0.1 另在 Samsung SC-53E（Android 17）和 MacBook Air 上验证了手机主动搜索电脑、配对和蓝牙 HID 事件接收。1.0.2 在相同实体设备上用 Mac 原生接收器将手机麦克风传到 BlackHole 2ch，连续两次开关都实测到输入音量变化并在关闭时归零。Windows 实机、特定会议软件和端到端延迟仍待验证。

### 构建桌面安装包

在项目根目录运行。Mac 打包需要 Xcode 命令行工具。Windows 打包脚本支持 macOS 或 Linux 构建主机，要求 PATH 中有 NSIS 3 的 makensis，Python 带 pip。参数为单独的下载缓存目录，脚本校验嵌入式 Python 和依赖哈希。Linux 打包只使用 Python 标准库。

```sh
bash receiver/packaging/mac.sh
python3 receiver/packaging/windows.py dist/windows-cache
python3 receiver/packaging/linux.py
```

### 1.2.0 实测范围

- Samsung SC-53E 与 MacBook Air 上验证四键配置迁移、长按连续删除和松开停发、第 4 与第 8 键来回切换、图标库和六行输入框。Mac 用户目录安装器已完成安装。该版本沿用 1.1.0 已实测的中文粘贴、手机收音与两次切换提示。
- Ubuntu 24.04 ARM64 虚拟机通过 dpkg 安装和更新，测试包含桌面文件校验、GTK 窗口、命令行入口、X11 中文剪贴板、PulseAudio 和 PipeWire 1.0.5 的虚拟麦克风信号回读。用独立 D-Bus 会话模拟 BlueZ 注册、传递连接和返回粘贴确认。未实测 Ubuntu 物理蓝牙链路、Wayland 或不同桌面环境。
- Windows x64 版校验了安装包、模拟串口协议、文本确认和录音设备选择逻辑。Windows 系统安装、真实 COM 端口、虚拟麦克风切换仍需实机验证。


### 1.3.0 实测范围

- Android 真机在蓝牙连接期间分别切换英语、日语并恢复跟随系统，验证了已保存的自定义按键名称。模拟器验证了重启后保留所选语言。
- Mac 完成安装和启动，检验了三种语言的菜单和提示资源，系统日语下接收器已就绪。
- Ubuntu 24.04 虚拟机完成 GTK 界面与命令行三语检查、偏好保存、PipeWire 音频回读、X11 剪贴板及模拟 BlueZ 连接测试。
- Windows 通过安装包完整性、翻译资源与协议测试，未进行 Windows 实机验证。
