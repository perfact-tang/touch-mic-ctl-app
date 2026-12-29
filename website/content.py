"""Localized product copy. Keep the same order as the platform and feature lists."""

ZH = dict(
    title="TouchMic ｜ 手机蓝牙触控板与麦克风",
    nav=["功能", "下载", "连接指南", "常见问题"], menu="菜单", language="切换语言",
    tagline="把手机变成触控板和麦克风",
    description="用 Android 手机通过蓝牙或同一局域网 Wi-Fi 操控 Mac、Windows 或 Ubuntu 电脑。滑动光标、输入文字，也能用手机为会议收音。",
    download="下载电脑端", guide="如何连接", play="Android 版计划在 Google Play 上架",
    connected="已连接", keys=["复制","粘贴","删除","回车"], hint="长按中间按钮切换键盘",
    features=[
        ("多指触控", "双指滚动、缩放，三指切换应用，四指切换桌面。"),
        ("手机麦克风", "轻点开启收音，在会议软件中使用手机麦克风。"),
        ("文字输入", "在手机上打字或粘贴，直接发送到电脑光标处。"),
        ("自定义快捷键", "每台电脑可设置 8 个按键，自选图标、组合键和连击次数。")
    ],
    downloads="下载电脑接收器", preview="预览版",
    intro="触控板和普通快捷键只需蓝牙配对。使用手机麦克风、发送文字或在 Mac 上单独使用 Fn 键时，请安装接收器。",
    platforms=["Apple 芯片和 Intel","64 位系统","推荐 24.04 LTS","命令行版"],
    install="安装说明", notice="Mac 安装包尚未公证。Windows 请先解压 ZIP，内含未签名的 .exe 安装程序。", get="下载", checksums="下载 SHA-256 校验文件",
    steps=[
        ["双击安装包，安装到当前用户目录。从个人「应用程序」文件夹打开 TouchMic Receiver，允许访问蓝牙。菜单栏出现 TouchMic 后即可使用。",
         "使用麦克风需另外安装 {blackhole}，在「音频 MIDI 设置」中确认双声道、48,000 Hz。会议软件的输入设备请选择 BlackHole 2ch。",
         "此预览版安装包未经 Apple 公证，macOS 可能阻止安装。"],
        ["先解压 ZIP，再双击其中的 .exe 安装程序。TouchMic 会自动检测内置或 USB 蓝牙适配器（也支持在「更多蓝牙设置 → COM 端口」添加的传入端口）。蓝牙适配器需支持经典蓝牙串口（SPP）。",
         "在 TouchMic 中选中检测到的蓝牙适配器或端口并启动接收器。关闭窗口后会留在任务栏托盘后台运行，右键托盘图标可退出。收音需另装 {cable}，按驱动提示重启，录音设备选择 CABLE Output。",
         "此预览版未使用代码签名证书，Windows 可能显示安全提示。"],
        ["用应用中心打开 .deb 文件并安装，可能需要联网获取依赖。从应用列表启动 TouchMic，关闭窗口后会留在任务栏托盘后台运行。",
         "在手机设定中选择 Ubuntu，按提示允许蓝牙服务（自动支持内置与 USB 蓝牙适配器）。收音需要 PulseAudio 或带 PulseAudio 兼容服务的 PipeWire。开始收音后，在会议软件中选择 TouchMic。"],
        ["解压后进入 TouchMic-CLI 目录。在 Debian 或 Ubuntu 上可运行 ./install-deps.sh 安装依赖。",
         "在桌面会话中以普通用户运行 ./linux_receiver.py，按 Ctrl+C 退出。其他发行版需配置 Python 3.10+、BlueZ、dbus-python、PyGObject、pactl 和 wl-copy 或 xclip。"]
    ],
    start="连接指南", setup=[
        ("开启蓝牙", "手机需要 Android 9 或以上版本，并支持经典蓝牙 HID 设备模式。打开电脑蓝牙设置，在 TouchMic 中开启蓝牙模式，按提示授权。"),
        ("配对电脑", "在手机上搜索附近的电脑，选择目标电脑，在两端核对配对码并确认。在手机「设定」中选择对应系统。"),
        ("开始使用", "保持 TouchMic 在手机前台，单指滑动移动指针，轻点单击，两指轻点右击。要收音或发送文字，请先启动电脑接收器。")
    ],
    faq=[
        ("为什么搜不到电脑？","保持电脑蓝牙设置窗口打开，从手机发起搜索。已配对的设备请在已配对列表中查找。也可在手机上选择「让电脑搜索手机」。部分机型无法同时使用触控板和收音所需的蓝牙服务。"),
        ("如何使用手机麦克风？","先按上方安装说明准备好音频设备，再轻点手机中央的麦克风。收到声音后，电脑可提示切换默认输入，关闭时可提示恢复。确认后才会切换。若会议软件单独指定了设备，请在软件中选择对应输入并解除静音。离开手机应用或断开连接会停止收音。"),
        ("怎样把手机文字发到电脑？","先点选电脑上的输入框。长按手机中央的麦克风，切换到橙色键盘并停止收音。轻点键盘，输入或粘贴文字后发送。此操作会覆盖电脑剪贴板，不会自动按回车。如果应用拦截了粘贴快捷键，可以手动粘贴。"),
        ("怎么使用全部 8 个快捷键？","在「设定」的可视键盘上选择单键或组合键，设置 1 至 20 次连击。长按第三键可连续执行，长按第四键可从第 4 至 8 键中选择常驻按键。支持按电脑导入或导出 JSON 配置，换手机后需重新配对。"),
        ("手势和笔记本触控板完全一样吗？","手机把触控手势转换成蓝牙鼠标和键盘操作。单指或双指按住再滑动可拖拽。缩放、切换应用和切换桌面的效果取决于电脑的系统快捷键和当前应用。"),
        ("语音和文字如何传输？","语音和文字通过已配对设备间的蓝牙连接传输。TouchMic 不保存录音，也不将语音或文字上传至云端。系统剪贴板历史可能保留发送的文字，请勿发送密码。")
    ],
    top="返回顶部",
)

JA = dict(
    title="TouchMic ｜ スマホを Bluetooth トラックパッドとマイクに",
    nav=["機能", "ダウンロード", "接続方法", "よくある質問"], menu="メニュー", language="言語を変更",
    tagline="スマホがトラックパッドとマイクに",
    description="Android スマホから Bluetooth または同一 LAN の Wi-Fi で Mac、Windows、Ubuntu を操作。カーソルの移動や文字入力はもちろん、会議のマイクにも使えます。",
    download="PC 版をダウンロード", guide="接続方法", play="Android 版は Google Play で公開予定",
    connected="接続済み", keys=["コピー","ペースト","削除","改行"], hint="中央のボタンを長押ししてキーボードに切り替え",
    features=[
        ("マルチタッチ", "2 本指でスクロールやズーム。3 本指でアプリ、4 本指でデスクトップを切り替え。"),
        ("スマホマイク", "タップして集音を開始。オンライン会議でスマホをマイクとして使えます。"),
        ("テキスト入力", "スマホで入力した文章やコピーした文字を、パソコンのカーソル位置に貼り付け。"),
        ("ショートカット", "パソコンごとに 8 つのキーを設定。アイコン、キーの組み合わせ、連打回数も選べます。")
    ],
    downloads="受信アプリをダウンロード", preview="プレビュー版",
    intro="トラックパッドと通常のショートカットは Bluetooth のペアリングだけで使えます。マイク、テキスト送信、Mac の Fn キー単独操作には受信アプリが必要です。",
    platforms=["Apple シリコン / Intel","64 ビット版","24.04 LTS 推奨","コマンドライン版"],
    install="インストール手順", notice="Mac 版は未公証です。Windows 版は ZIP を展開すると未署名の .exe インストーラーが入っています。", get="ダウンロード", checksums="SHA-256 チェックサムをダウンロード",
    steps=[
        ["パッケージをダブルクリックし、現在のユーザ用にインストールします。ホームの「アプリケーション」から TouchMic Receiver を開き、Bluetooth の使用を許可します。メニューバーに TouchMic が表示されます。",
         "マイクを使う場合は別途 {blackhole} をインストールし、「Audio MIDI 設定」で 2 チャンネル、48,000 Hz を確認します。会議アプリの入力に BlackHole 2ch を指定してください。",
         "プレビュー版のパッケージは Apple の公証を受けていないため、macOS がインストールをブロックする場合があります。"],
        ["ZIP を展開して中の .exe をダブルクリックします。TouchMic は内蔵および USB Bluetooth アダプターを自動検出します（「その他の Bluetooth 設定 → COM ポート」で追加した着信ポートも利用可能）。アダプターは SPP 対応が必要です。",
         "TouchMic で検出された Bluetooth アダプターまたはポートを選択して受信を開始します。ウィンドウを閉じてもタスクバーのトレイでバックグラウンド動作します（終了はトレイアイコンから）。マイクを使う場合は別途 {cable} をインストールし、指示に従って再起動した後、入力に CABLE Output を選択します。",
         "このプレビュー版は未署名のため、Windows が警告を表示する場合があります。"],
        ["アプリセンターで .deb ファイルを開き、インストールします。依存パッケージの取得にネット接続が必要な場合があります。アプリ一覧から TouchMic を起動すると、ウィンドウを閉じてもトレイでバックグラウンド動作します。",
         "スマホの設定で Ubuntu を選択し、Bluetooth サービスを許可します（内蔵・USB Bluetooth アダプター両対応）。マイクには PulseAudio または PulseAudio 互換の PipeWire が必要です。集音開始後に会議アプリで TouchMic を選択してください。"],
        ["展開後、TouchMic-CLI ディレクトリに移動します。Debian と Ubuntu では ./install-deps.sh で依存パッケージをインストールできます。",
         "デスクトップセッションで一般ユーザーとして ./linux_receiver.py を実行します。終了は Ctrl+C です。他のディストリビューションでは Python 3.10 以降、BlueZ、dbus-python、PyGObject、pactl、wl-copy または xclip が必要です。"]
    ],
    start="接続方法", setup=[
        ("Bluetooth をオンにする", "Android 9 以降でクラシック Bluetooth の HID デバイスモードに対応したスマホが必要です。パソコンの Bluetooth 設定を開き、TouchMic の Bluetooth モードをオンにして権限を許可します。"),
        ("パソコンとペアリング", "スマホから近くのパソコンを検索して選択します。両端末のペアリングコードを確認して接続し、スマホの「設定」でパソコンの OS を選びます。"),
        ("操作を始める", "スマホで TouchMic を開いたまま、1 本指で移動やタップ、2 本指で右クリック。マイクやテキスト送信を使うときは、先に受信アプリを起動します。")
    ],
    faq=[
        ("パソコンが見つかりません。","パソコンの Bluetooth 設定を開いたままスマホから検索します。接続したことがある場合はペアリング済みの一覧も確認してください。スマホを検出可能にしてパソコンから探す方法もあります。一部の機種ではトラックパッドとマイクの Bluetooth 接続を同時に利用できません。"),
        ("スマホをマイクとして使うには？","上の手順でオーディオ機器を準備し、スマホ中央のマイクをタップします。音声を検出すると入力の切り替えを、停止時には元の入力への復帰を確認するダイアログが表示される場合があります。承認後に切り替わります。会議アプリ独自の入力設定とミュートも確認してください。スマホで別のアプリに移動したり、接続が切れたりすると集音は停止します。"),
        ("文字を送るには？","パソコンの入力欄をクリックします。スマホ中央のマイクを長押しして集音を停止し、オレンジ色のキーボードに切り替えます。タップして文章を入力または貼り付け、送信します。パソコンのクリップボードは上書きされます。Enter キーは自動で押されません。貼り付けを制限するアプリでは手動で貼り付けてください。"),
        ("8 つのショートカットを使うには？","「設定」のキーボードで単一キーや組み合わせを選び、連打回数を 1〜20 回に設定できます。3 番目は長押しで連打、4 番目は長押しで 4〜8 番のどれを表示するか選べます。各パソコンの設定は JSON で移行できます。機種変更後は再度ペアリングしてください。"),
        ("ノートパソコンのトラックパッドと同じですか？","スマホがジェスチャーを Bluetooth のマウス操作やキー入力に変換します。1 本または 2 本の指で長押しして動かすとドラッグできます。ズームやアプリ、デスクトップの切り替えは OS とアプリのショートカット設定に依存します。"),
        ("音声やテキストはどこに送られますか？","音声とテキストはペアリング済みの端末間で Bluetooth 経由で転送されます。TouchMic は録音を保存せず、音声やテキストをクラウドに送信しません。クリップボード履歴に文章が残ることがあるため、パスワードは送らないでください。")
    ],
    top="トップに戻る",
)

EN = dict(
    title="TouchMic | Bluetooth trackpad and microphone for Android",
    nav=["Features", "Downloads", "Setup", "FAQ"], menu="Menu", language="Change language",
    tagline="Your phone, now a trackpad and mic.",
    description="Control your Mac, Windows or Ubuntu computer from Android over Bluetooth or local Wi-Fi. Move the cursor, send text or use your phone as a meeting mic.",
    download="Get the receiver", guide="How to connect", play="Coming to Google Play for Android",
    connected="Connected", keys=["Copy","Paste","Delete","Enter"], hint="Hold the center button for the keyboard",
    features=[
        ("Multi-touch gestures", "Scroll and zoom with two fingers. Swipe with three to switch apps or four to change desktops."),
        ("Phone microphone", "Tap to start capturing audio and use your phone as a microphone in meetings."),
        ("Text input", "Type or paste on your phone and send the text straight to the active field on your computer."),
        ("Custom shortcuts", "Set up eight shortcuts per computer. Choose icons, key combinations and repeat counts.")
    ],
    downloads="Download the receiver", preview="Preview",
    intro="The trackpad and standard shortcuts work over Bluetooth alone. Install the receiver for microphone audio, text transfer or the standalone Fn key on Mac.",
    platforms=["Apple silicon and Intel","64-bit","24.04 LTS recommended","Command line"],
    install="Installation guide", notice="The Mac package is not notarized. Extract the Windows ZIP to find the unsigned .exe installer.", get="Download", checksums="Download SHA-256 checksums",
    steps=[
        ["Double-click the package and install for the current user. Open TouchMic Receiver from your personal Applications folder and allow Bluetooth access. Look for TouchMic in the menu bar.",
         "For audio, install {blackhole} separately. Check for two channels at 48,000 Hz in Audio MIDI Setup. Select BlackHole 2ch as the input in your meeting app.",
         "This preview package is not notarized by Apple. macOS may block installation."],
        ["Extract the ZIP and double-click the .exe inside. TouchMic automatically detects built-in and USB Bluetooth adapters (incoming ports added in More Bluetooth settings → COM Ports are also supported). Your Bluetooth adapter must support the Serial Port Profile (SPP).",
         "Select the detected Bluetooth adapter or port in TouchMic and start the receiver. Closing the window keeps TouchMic running in the system tray (right-click the tray icon to quit). For audio, install {cable} separately, restart as instructed and select CABLE Output as the recording device.",
         "This preview installer is unsigned. Windows may display a security warning."],
        ["Open the .deb file in App Center and install it. You may need internet access to fetch dependencies. Launch TouchMic from the app list; closing the window keeps it running in the system tray.",
         "Select Ubuntu in the phone settings and allow Bluetooth services when prompted (supports both built-in and USB Bluetooth adapters). Audio requires PulseAudio or PipeWire with PulseAudio support. Select TouchMic in your meeting app after starting the microphone."],
        ["Extract the archive and open the TouchMic-CLI directory. On Debian or Ubuntu, run ./install-deps.sh to install dependencies.",
         "Run ./linux_receiver.py as a regular user in your desktop session. Press Ctrl+C to quit. Other distributions need Python 3.10+, BlueZ, dbus-python, PyGObject, pactl and either wl-copy or xclip."]
    ],
    start="How to connect", setup=[
        ("Turn on Bluetooth", "Use a phone with Android 9 or later and classic Bluetooth HID Device support. Open Bluetooth settings on your computer, enable Bluetooth mode in TouchMic and grant the requested permissions."),
        ("Pair your computer", "Search for nearby computers from your phone. Select yours, check that the codes match and confirm on both devices. Choose the computer’s operating system in TouchMic settings."),
        ("Start using TouchMic", "Keep TouchMic open on your phone. Slide one finger to move the pointer, tap to click or tap with two fingers to right-click. For audio or text, launch the receiver on your computer first.")
    ],
    faq=[
        ("Why can’t my phone find my computer?", "Keep Bluetooth settings open on the computer while searching from the phone. Check the paired devices list or make your phone discoverable in TouchMic and search from the computer. Some phones cannot run the Bluetooth services for the trackpad and microphone at the same time."),
        ("How do I use my phone as a microphone?", "Set up audio using the installation guide above, then tap the center microphone button. Your computer may offer to switch the default input when it detects sound and restore the previous input when you stop. It only switches with your approval. Check the input and mute settings in your meeting app. Leaving TouchMic on your phone or disconnecting stops audio capture."),
        ("How do I send text?", "Click the target field on your computer. Hold the center microphone button to stop audio and switch to the orange keyboard. Tap it, type or paste text, then send. This replaces the computer’s clipboard and does not press Enter. If an app blocks the shortcut, paste manually."),
        ("How do I access all eight shortcuts?", "Use the visual keyboard in Settings to assign a key or combination and choose 1 to 20 repeats. Hold the third button for continuous repeat. Hold the fourth to pin one of shortcuts 4–8. You can transfer individual computer profiles as JSON. Pair again after changing phones."),
        ("Does it work exactly like a laptop trackpad?", "TouchMic translates gestures into Bluetooth mouse and keyboard events. Hold with one or two fingers and move to drag. Zoom, app switching and desktop switching depend on system shortcuts and the active app."),
        ("Where do audio and text go?", "Audio and text travel over Bluetooth between paired devices. TouchMic does not store recordings or upload audio or text to the cloud. Clipboard history may retain sent text, so avoid sending passwords.")
    ],
    top="Back to top",
)

LANGUAGES = {"zh": ("zh-Hans", "简体中文", ZH), "ja": ("ja", "日本語", JA), "en": ("en", "English", EN)}
