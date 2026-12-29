"""Interface language is a local preference. Never translate incoming text or device names."""
import argparse
import ctypes
import locale
import os
from pathlib import Path
import sys
import tempfile

OPTIONS = ("system", "zh", "ja", "en")
BASE = Path(os.getenv("LOCALAPPDATA", Path.home())) if sys.platform == "win32" else Path(
    os.getenv("XDG_CONFIG_HOME", Path.home()/".config"))
PREFERENCE = BASE / "TouchMic" / "language"


def system_language():
    if sys.platform == "win32":
        code = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        raw = locale.windows_locale.get(code, "en")
    else:
        raw = next((os.environ[k] for k in ("LC_ALL","LC_MESSAGES","LANGUAGE","LANG")
                    if os.environ.get(k)), "en")
    lang = raw[:2].lower()
    return lang if lang in OPTIONS else "en"


def saved_language():
    try:
        value = PREFERENCE.read_text(encoding="utf8").strip()
    except (OSError, UnicodeError):
        return "system"
    return value if value in OPTIONS else "system"


choice = saved_language()
active = system_language() if choice == "system" else choice


def select(value, persist=True):
    global choice, active
    if value not in OPTIONS:
        raise ValueError(value)
    if persist:
        PREFERENCE.parent.mkdir(exist_ok=True, parents=True)
        with tempfile.NamedTemporaryFile("w", dir=PREFERENCE.parent, delete=False) as tmp:
            tmp.write(value)
        os.replace(tmp.name, PREFERENCE)
    choice = value
    active = system_language() if value == "system" else value


def tr(key):
    return MESSAGES[key][("en","ja","zh").index(active)]


def names():
    return (tr("system"), "简体中文", "日本語", "English")


def parser(description):
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--language", choices=OPTIONS)
    options, _ = pre.parse_known_args()
    if options.language:
        select(options.language, persist=False)
    result = argparse.ArgumentParser(description=tr(description))
    result.add_argument("--language", choices=OPTIONS, help=tr("language"))
    return result


MESSAGES = {
    "system": ("System default", "システムに合わせる", "跟随系统"),
    "language": ("Language", "言語", "语言"),
    "linux_description": ("TouchMic Bluetooth receiver for Linux", "Linux 用 TouchMic Bluetooth 受信アプリ", "TouchMic Linux 蓝牙接收器"),
    "windows_description": ("TouchMic Bluetooth serial receiver", "TouchMic Bluetooth シリアル受信アプリ", "TouchMic 蓝牙串口接收器"),
    "save_error": ("Could not save the language.", "言語を保存できません。", "无法保存语言选择。"),
    "clipboard_failed": ("Could not update the clipboard. Try again.", "クリップボードに書き込めません。もう一度お試しください。", "无法写入剪贴板，请重试"),
    "receiving": ("Receiving audio · Tap the phone mic to stop", "受信中 · スマホのマイクをタップすると停止します", "接收中 · 在手机上轻点麦克风即可关闭"),
    "stereo": ("Choose a virtual device with at least two output channels.", "出力が 2 チャンネル以上の仮想デバイスを選択してください。", "请选择至少有两个输出声道的虚拟音频设备"),
    "missing_loopback": ("BlackHole 2ch or CABLE Input not found. Install a virtual device or check --list.", "BlackHole 2ch または CABLE Input がありません。仮想デバイスをインストールするか --list で確認してください。", "未发现 BlackHole 2ch 或 CABLE Input。请安装虚拟音频设备，或用 --list 查看输出。"),
    "list_devices": ("List serial ports and audio devices", "シリアルポートとオーディオデバイスを表示", "列出串口和音频设备"),
    "incoming": ("Incoming Bluetooth port, e.g. COM5", "Bluetooth 着信ポート（例 COM5）", "蓝牙传入端口，如 COM5"),
    "output": ("Virtual audio output number", "仮想オーディオ出力番号", "虚拟声卡输出编号"),
    "port_required": ("Use --port COM5 to specify the incoming port.", "--port COM5 のように着信ポートを指定してください。", "请用 --port COM编号 指定传入蓝牙端口"),
    "exit": ("· Ctrl+C to quit", "· Ctrl+C で終了", "· Ctrl+C 退出"),
    "waiting": ("Waiting for text or audio from your phone…", "スマホからのテキストまたは音声を待っています…", "等待手机发送文字或开启麦克风…"),
    "retry": ("Bluetooth or audio unavailable. Retrying…", "Bluetooth またはオーディオが利用できません。再試行中…", "蓝牙或音频设备不可用，正在重试"),
    "stopped": ("Stopped", "停止しました", "\n已停止"),
    "no_cable": ("VB-CABLE not found", "VB-CABLE が見つかりません", "未找到 VB-CABLE"),
    "cable_live": ("Streaming → CABLE Output", "受信中 → CABLE Output", "正在收音 → CABLE Output"),
    "mic_off": ("Microphone stopped", "マイク停止", "已停止收音"),
    "waiting_port": ("Waiting for phone · ", "スマホの接続待ち · ", "等待手机连接 · "),
    "retry_port": ("Check Bluetooth or the COM port and audio device. Retrying…", "Bluetooth・COM ポートと仮想オーディオデバイスを確認してください。再試行中…", "请检查蓝牙适配器、COM 端口或虚拟声卡。正在重试…"),
    "choose_port": ("Choose a Bluetooth adapter or enter an incoming port, e.g. COM5.", "Bluetooth アダプターを選択するか、着信ポートを入力してください（例 COM5）。", "请先选择蓝牙适配器，或输入传入端口（例如 COM5）"),
    "title": ("TouchMic · Phone microphone and text input", "TouchMic · スマホのマイクとテキスト入力", "TouchMic   ·   手机麦克风和文字输入"),
    "setup": ("Select your Bluetooth adapter (or an incoming COM port) and click Start.\nClosing this window keeps TouchMic running in the system tray.", "検出された Bluetooth アダプター（または着信 COM ポート）を選び起動します。\nウインドウを閉じてもトレイに常駐します。終了はトレイアイコンから行います。", "选择已检测到的蓝牙适配器（或传入 COM 端口），点击启动。\n关闭窗口后会保留在任务栏托盘后台运行，右键托盘图标可退出。"),
    "refresh": ("Refresh", "更新", "刷新"),
    "start": ("Start receiver", "受信を開始", "启动接收器"),
    "idle": ("Ready to start", "開始待ち", "等待启动"),
    "audio_help": ("Audio requires VB-CABLE. Select CABLE Output in your meeting app.", "マイクには VB-CABLE が必要です。会議アプリで CABLE Output を選びます。", "收音需要 VB-CABLE。会议软件可直接选择 CABLE Output。"),
    "bluetooth": ("Bluetooth settings", "Bluetooth 設定", "蓝牙设置"),
    "sound": ("Sound settings", "サウンド設定", "声音设置"),
    "get_cable": ("Get VB-CABLE", "VB-CABLE を入手", "获取 VB-CABLE"),
    "startup_failed": ("TouchMic · Startup failed", "TouchMic · 起動できません", "TouchMic · 无法启动"),
    "no_prompt": ("Input prompts unavailable. Select CABLE Output manually.", "切り替え通知を表示できません。手動で CABLE Output を選択してください。", "输入提示不可用，请手动选择 CABLE Output"),
    "manual": ("Switch recording devices manually.", "録音デバイスを手動で切り替えてください。", "请手动切换录音设备"),
    "audio_detected": ("Touch My Mac is receiving audio from your phone", "Touch My Mac がスマホの音声を検出しました", "检测到 Touch My Mac 手机端有声音"),
    "audio_stopped": ("The Touch My Mac phone microphone is off", "Touch My Mac のスマホのマイクがオフになりました", "Touch My Mac 手机端已关闭麦克风"),
    "switch_cable": ("Switch the default recording device to Touch My Mac (CABLE Output)?", "既定の録音デバイスを Touch My Mac（CABLE Output）に切り替えますか？", "将默认录音设备切换到 Touch My Mac（CABLE Output）吗？"),
    "restore": ("Switch the default microphone back to “{title}”?", "既定のマイクを「{title}」に戻しますか？", "将默认录音设备切换回「{title}」吗？"),
    "sound_settings": ("Open sound settings to select another microphone?", "サウンド設定でほかのマイクを選びますか？", "要打开声音设置选择其他麦克风吗？"),
    "later": ("Not now", "今はしない", "暂不切换"),
    "switch": ("Switch", "切り替える", "切换"),
    "sound_manual": ("Choose a recording device in sound settings.", "サウンド設定で録音デバイスを選択してください。", "请在声音设置中手动选择录音设备"),
    "already_running": ("TouchMic input already exists. Check for another receiver.", "TouchMic 入力はすでに存在します。受信アプリが重複していないか確認してください。", "TouchMic 输入已存在，请检查是否重复启动了接收器"),
    "no_desktop": ("No desktop session", "デスクトップセッションがありません", "没有桌面会话"),
    "linux_hint": ("Choose Ubuntu in TouchMic on the phone, then connect via Bluetooth for text and audio. Closing this window keeps TouchMic in the tray.", "スマホの設定で Ubuntu を選び、Bluetooth に接続するとテキストと音声を送信できます。ウインドウを閉じてもトレイに常駐します。", "手机设定中选择 Ubuntu，连接蓝牙后即可发送文字或收音。关闭窗口后会保留在任务栏托盘后台运行，可从托盘图标退出。"),
    "open_bt": ("Open Bluetooth settings", "Bluetooth 設定を開く", "打开蓝牙设置"),
    "linux_manual": ("Choose an input in sound settings.", "サウンド設定で入力を選択してください。", "请在声音设置中手动选择输入设备"),
    "linux_live": ("Receiving audio → TouchMic", "受信中 → TouchMic", "正在收音 → TouchMic"),
    "ready": ("Ready · Waiting for phone", "準備完了 · スマホの接続待ち", "已就绪 · 等待手机连接"),
    "linux_switch": ("Switch the default input to TouchMic?", "既定の入力を TouchMic に切り替えますか？", "将默认输入切换到 TouchMic 吗？"),
    "linux_restore": ("Switch back to the previous microphone?", "元のマイクに戻しますか？", "要切换回之前的麦克风吗？"),
    "linux_failed": ("Audio unavailable. Check PipeWire or PulseAudio and pactl.", "音声を利用できません。PipeWire または PulseAudio と pactl を確認してください。", "收音不可用，请检查 PipeWire / PulseAudio 和 pactl"),
    "bt_ready": ("Bluetooth ready · Waiting for phone", "Bluetooth 準備完了 · スマホの接続待ち", "蓝牙服务已就绪 · 等待手机连接"),
    "bt_failed": ("Bluetooth unavailable. Start BlueZ and close duplicate receivers. ", "Bluetooth を利用できません。BlueZ を起動し、重複した受信アプリを閉じてください。", "蓝牙服务不可用，请启动 BlueZ 并关闭重复的接收器。"),
    "gui": ("Show a desktop window", "デスクトップウインドウを表示", "显示桌面窗口"),
    "no_prompts": ("Receive without prompting to switch inputs", "入力の切り替えを確認せずに受信", "只接收，不提示切换默认输入"),
    "show_window": ("Show window", "ウインドウを表示", "显示窗口"),
    "quit": ("Quit", "終了", "退出"),
    "wifi_allow": ("Allow Wi-Fi scan", "Wi-Fi スキャンを許可", "允许 Wi-Fi 扫描"),
    "wifi_off": ("Wi-Fi off", "Wi-Fi オフ", "Wi-Fi 已关闭"),
    "wifi_ready": ("Wi-Fi ready", "Wi-Fi 待機中", "Wi-Fi 已就绪"),
    "wifi_connected": ("Wi-Fi connected · ", "Wi-Fi 接続中 · ", "Wi-Fi 已连接 · "),
    "wifi_failed": ("Wi-Fi unavailable", "Wi-Fi を開始できません", "Wi-Fi 不可用"),
    "wifi_flag": ("Allow LAN Wi-Fi discovery and control", "同一 LAN からの Wi-Fi 検索と操作を許可", "允许局域网 Wi-Fi 扫描与操控"),
    "wifi_no_input": (" (no uinput permission)", "（uinput 権限なし）", "（缺少 uinput 权限）"),
    "open_images": ("Received images folder", "受信画像フォルダを開く", "打开接收图片文件夹"),
}
