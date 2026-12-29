package com.vibecodingjapan.touchmicctl

import android.Manifest.permission.*
import android.annotation.SuppressLint
import android.bluetooth.*
import android.content.ContentValues
import android.content.Intent
import android.content.pm.PackageManager.PERMISSION_GRANTED
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.provider.MediaStore
import androidx.core.net.toUri
import android.os.*
import android.provider.Settings
import android.view.WindowManager
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts.*
import androidx.compose.runtime.*
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.*
import java.io.ByteArrayOutputStream
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

enum class Page { DEVICES, SETTINGS, HELP, KEY, MIC, BACKUP, IMPORT, TEXT, PICKER, SCREENSHOT }

@SuppressLint("MissingPermission")
class MainActivity : ComponentActivity() {
    private val prefs by lazy { getSharedPreferences("TouchMic", MODE_PRIVATE) }
    var language by mutableStateOf("")
        private set

    fun chooseLanguage(tag: String) {
        if (tag !in languageOptions) return
        language = tag
        prefs.edit().putString("interfaceLanguage", tag).apply()
    }

    private fun uiText(id: Int, vararg args: Any?) = localizedResources(language).getString(id, *args)
    private var profiles by mutableStateOf(mapOf(TEMPLATE to Profile()))
    var selected by mutableStateOf(TEMPLATE)
        private set
    val profile get() = profiles.getValue(selected)
    val saved get() = profiles.values.toList()
    var page by mutableStateOf<Page?>(null)
    var keyIndex = 0
    var importing by mutableStateOf(emptyList<Profile>())
    var micError by mutableIntStateOf(0)
    private var exportJson: String? = null
    private var requestedHost: String? = null
    private var foreground = false
    val commands = Commands()
    val updater by lazy { AppUpdateManager(this) }
    var keyboardMode by mutableStateOf(false)
        private set
    var draft by mutableStateOf("")
    var sendError by mutableIntStateOf(0)
    var screenshotBytes by mutableStateOf<ByteArray?>(null)
    var screenshotLoading by mutableStateOf(false)
    var screenshotError by mutableIntStateOf(0)
    var screenshotFullscreen by mutableStateOf(false)
    var screenshotSaving by mutableStateOf(false)
    val mic = Microphone {
        micError = it
        if (foreground) page = Page.MIC
    }
    val pad by lazy { BluetoothPad(this, ::hostChanged) { message(uiText(it)) } }
    val wifi by lazy { WifiPad(this, ::wifiHostChanged) { message(uiText(it)) } }
    val connected get() = pad.active != null || wifi.active != null
    val activeAddress get() = wifi.active?.id ?: pad.active?.address
    val activeSink: InputSink get() = if (wifi.active != null) wifi else pad
    private val permissions = if (Build.VERSION.SDK_INT >= 31)
        arrayOf(BLUETOOTH_CONNECT, BLUETOOTH_ADVERTISE) else emptyArray()

    private val bluetoothPermissions = registerForActivityResult(RequestMultiplePermissions()) {
        if (allowed()) startBluetooth() else {
            message(uiText(R.string.allow_nearby))
            page = Page.DEVICES
        }
    }
    private val scanPermission = registerForActivityResult(RequestPermission()) { granted ->
        if (granted) pad.search() else message(uiText(R.string.no_scan))
    }

    fun searchComputers() {
        val required = if (Build.VERSION.SDK_INT >= 31) BLUETOOTH_SCAN else ACCESS_FINE_LOCATION
        if (checkSelfPermission(required) == PERMISSION_GRANTED) pad.search()
        else scanPermission.launch(required)
    }

    private val power = registerForActivityResult(StartActivityForResult()) {
        if (allowed() && pad.powered) startBluetooth() else message(uiText(R.string.bluetooth_disabled))
    }
    private val visible = registerForActivityResult(StartActivityForResult()) {
        if (it.resultCode > 0) message(uiText(R.string.choose_phone, pad.localName ?: uiText(R.string.this_phone)))
    }
    private val audioPermission = registerForActivityResult(RequestPermission()) { granted ->
        val btHost = pad.active
        val wfHost = wifi.active
        if (!granted) {
            micError = R.string.allow_mic
            page = Page.MIC
        } else if (foreground) {
            if (wfHost != null && wfHost.id == requestedHost) {
                wifi.savedToken(wfHost.id)?.let { mic.startWifi(wfHost, it) }
            } else if (btHost != null && btHost.address == requestedHost) {
                mic.start(btHost, profile.os)
            }
        }
        requestedHost = null
    }
    private val createFile = registerForActivityResult(CreateDocument("application/json")) { uri ->
        val json = exportJson
        exportJson = null
        if (uri == null) return@registerForActivityResult
        if (json == null) return@registerForActivityResult message(uiText(R.string.export_cancel))
        lifecycleScope.launch {
            val result = withContext(Dispatchers.IO) {
                runCatching { checkNotNull(contentResolver.openOutputStream(uri, "wt")).use {
                    it.write(json.toByteArray())
                } }
            }
            message(if (result.isSuccess) uiText(R.string.export_done) else uiText(R.string.write_failed))
        }
    }
    private val openFile = registerForActivityResult(OpenDocument()) { uri ->
        if (uri == null) return@registerForActivityResult
        lifecycleScope.launch {
            val data = withContext(Dispatchers.IO) {
                runCatching { checkNotNull(contentResolver.openInputStream(uri)).use(Backup::read) }.getOrNull()
            }
            if (data == null) message(uiText(R.string.invalid_backup))
            else {
                importing = data
                page = Page.IMPORT
            }
        }
    }
    private val pickImage = registerForActivityResult(GetContent()) { uri ->
        if (uri == null) return@registerForActivityResult
        if (!connected) return@registerForActivityResult message(uiText(R.string.connect_first))
        if (commands.busy) return@registerForActivityResult message(uiText(R.string.send_wait))
        sendError = 0
        lifecycleScope.launch {
            val prepared = withContext(Dispatchers.IO) { prepareImageForUpload(uri) }
            if (prepared == null) {
                sendError = R.string.image_read_failed
                return@launch
            }
            val (ext, bytes) = prepared
            val mac = profile.mac
            val wf = wifi.active
            if (wf != null) {
                val tok = wifi.savedToken(wf.id) ?: return@launch message(uiText(R.string.connect_first))
                commands.sendImageWifi(wf, tok, ext, bytes) { result ->
                    if (wifi.active != wf || !foreground) return@sendImageWifi
                    when (result) {
                        CommandProtocol.STAGED -> {
                            wifi.paste(mac)
                            page = null
                            message(uiText(R.string.image_pasted_saved))
                        }
                        CommandProtocol.SAVED_ONLY -> {
                            page = null
                            message(uiText(R.string.image_saved_only))
                        }
                        else -> sendError = R.string.image_send_failed
                    }
                }
                return@launch
            }
            val host = pad.active ?: return@launch message(uiText(R.string.connect_first))
            commands.sendImage(host, profile.os, ext, bytes) { result ->
                if (pad.active != host || !foreground) return@sendImage
                when (result) {
                    CommandProtocol.STAGED -> {
                        pad.paste(host, mac)
                        page = null
                        message(uiText(R.string.image_pasted_saved))
                    }
                    CommandProtocol.SAVED_ONLY -> {
                        page = null
                        message(uiText(R.string.image_saved_only))
                    }
                    else -> sendError = R.string.image_send_failed
                }
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        language = prefs.getString("interfaceLanguage", "")?.takeIf { it in languageOptions }.orEmpty()
        enableEdgeToEdge(SystemBarStyle.dark(0), SystemBarStyle.dark(0))
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        prefs.getString("profiles", null)?.let { json ->
            runCatching { Backup.decode(json) }.onSuccess { upsert(it) }
                .onFailure { message(uiText(R.string.read_failed)) }
        }
        selected = prefs.getString("selected", TEMPLATE)?.takeIf { it in profiles } ?: TEMPLATE
        updater.checkOnStartup()
        setContent {
            val config = androidx.compose.ui.platform.LocalConfiguration.current
            val words = remember(config, language) { localizedResources(language) }
            CompositionLocalProvider(LocalWords provides words) { TouchMic(this) }
        }
    }

    override fun onStart() {
        super.onStart()
        foreground = true
    }

    override fun onResume() {
        super.onResume()
        updater.onHostResumed()
    }

    override fun onDestroy() {
        updater.close()
        super.onDestroy()
    }

    override fun onStop() {
        foreground = false
        commands.cancel()
        mic.stop()
        if (pad.enabled) pad.stop()
        if (wifi.active != null || wifi.pending != null) wifi.disconnect(silent = true)
        super.onStop()
    }

    var holdGeneration by mutableIntStateOf(0)
        private set

    fun holdPulse(k: Shortcut) {
        if (!foreground || !hasWindowFocus() || page != null || commands.busy) return
        if (k.nativeFn) pressShortcut(k.copy(repeat = 1))
        else if (wifi.active != null) wifi.pulse(k)
        else pad.pulse(k)
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (!hasFocus) holdGeneration++
    }

    override fun onPause() {
        holdGeneration++
        pad.release()
        wifi.release()
        super.onPause()
    }

    fun message(text: String) = Toast.makeText(this, text, Toast.LENGTH_SHORT).show()

    fun allowed() = permissions.all { checkSelfPermission(it) == PERMISSION_GRANTED }

    fun startBluetooth() {
        page = Page.DEVICES
        when {
            !pad.available -> message(uiText(R.string.no_adapter))
            !allowed() -> bluetoothPermissions.launch(permissions)
            !pad.powered -> runCatching { power.launch(Intent(BluetoothAdapter.ACTION_REQUEST_ENABLE)) }
                .onFailure { message(uiText(R.string.enable_system_bt)) }
            else -> pad.start()
        }
    }

    fun discoverable() {
        runCatching { visible.launch(Intent(BluetoothAdapter.ACTION_REQUEST_DISCOVERABLE)
            .putExtra(BluetoothAdapter.EXTRA_DISCOVERABLE_DURATION, 120)) }
            .onFailure { message(uiText(R.string.open_system_bt)) }
    }

    fun settings() {
        startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, "package:$packageName".toUri()))
    }

    private fun hostChanged(host: BluetoothDevice?) {
        mic.stop()
        commands.cancel()
        if (page == Page.TEXT) page = null
        draft = ""
        sendError = 0
        requestedHost = null
        if (host == null) return
        if (wifi.active != null) wifi.disconnect(silent = true)
        val address = host.address
        if (address !in profiles) {
            val name = host.name.orEmpty().filterNot { it.isISOControl() }.take(128).ifBlank { address }
            val base = profiles.getValue(TEMPLATE)
            val os = when {
                name.contains("ubuntu", true) || name.contains("linux", true) -> SystemType.Ubuntu
                name.contains("mac", true) -> SystemType.macOS
                name.startsWith("DESKTOP-", true) || name.startsWith("LAPTOP-", true) -> SystemType.Windows
                else -> base.os
            }
            if (!upsert(listOf(base.switchTo(os).copy(address = address, name = name)))) {
                pad.disconnect()
                return
            }
            page = Page.SETTINGS
            message(uiText(R.string.confirm_os, name))
        } else if (page == Page.DEVICES) page = null
        select(address)
    }

    private fun wifiHostChanged(host: WifiHost?) {
        mic.stop()
        commands.cancel()
        if (page == Page.TEXT) page = null
        draft = ""
        sendError = 0
        requestedHost = null
        if (host == null) return
        if (pad.active != null) pad.disconnect()
        val address = host.id
        if (address !in profiles) {
            val base = profiles.getValue(TEMPLATE)
            if (!upsert(listOf(base.switchTo(host.os).copy(address = address, name = host.name)))) {
                wifi.disconnect()
                return
            }
        }
        if (page == Page.DEVICES) page = null
        select(address)
    }

    fun openWifiScan() {
        page = Page.DEVICES
        wifi.scan()
    }

    fun select(address: String) {
        if (address !in profiles || (activeAddress != null && activeAddress != address)) return
        selected = address
        prefs.edit().putString("selected", address).apply()
    }

    private fun upsert(items: List<Profile>): Boolean {
        val next = profiles + items.associateBy { it.address }
        if (next.size > Backup.MAX_PROFILES) {
            message(uiText(R.string.profile_limit))
            return false
        }
        profiles = next
        prefs.edit().putString("profiles", Backup.encode(next.values)).apply()
        return true
    }

    fun save(p: Profile) = upsert(listOf(p))
    fun forget() {
        if (selected == TEMPLATE || connected) return
        val address = selected
        select(TEMPLATE)
        profiles = profiles - address
        prefs.edit().putString("profiles", Backup.encode(profiles.values)).apply()
    }

    fun edit(index: Int) {
        keyIndex = index
        page = Page.KEY
    }

    fun toggleKeyboardMode() {
        if (commands.busy) return
        mic.stop()
        requestedHost = null
        keyboardMode = !keyboardMode
        message(if (keyboardMode) uiText(R.string.text_mode) else uiText(R.string.mic_mode))
    }

    fun pressShortcut(k: Shortcut) {
        if (!k.nativeFn) return activeSink.key(k)
        if (mic.state != MicState.OFF) return message(uiText(R.string.fn_stop_mic))
        if (!profile.mac) return message(uiText(R.string.fn_unsupported))
        val onDone: (String?) -> Unit = { result ->
            when (result) {
                CommandProtocol.DENIED -> message(uiText(R.string.fn_access))
                CommandProtocol.FN_DONE -> Unit
                else -> message(uiText(R.string.fn_failed))
            }
        }
        val wf = wifi.active
        if (wf != null) {
            val tok = wifi.savedToken(wf.id) ?: return message(uiText(R.string.fn_failed))
            commands.sendWifi(wf, tok, null, k.repeat, onDone)
            return
        }
        val host = pad.active ?: return
        commands.send(host, SystemType.macOS, null, k.repeat, onDone)
    }

    fun sendText() {
        val mac = profile.mac
        val body = draft
        if (body.isEmpty() || commands.busy) return
        val wf = wifi.active
        if (wf != null) {
            val tok = wifi.savedToken(wf.id) ?: return message(uiText(R.string.connect_first))
            sendError = 0
            commands.sendWifi(wf, tok, body, 1) { result ->
                if (wifi.active != wf || page != Page.TEXT || !foreground) return@sendWifi
                if (result == CommandProtocol.STAGED) {
                    if (wifi.paste(mac)) {
                        draft = ""
                        page = null
                        message(uiText(R.string.paste_sent))
                    } else sendError = R.string.paste_manual
                } else sendError = R.string.paste_unconfirmed
            }
            return
        }
        val host = pad.active ?: return message(uiText(R.string.connect_first))
        sendError = 0
        commands.send(host, profile.os, body, 1) { result ->
            if (pad.active != host || page != Page.TEXT || !foreground) return@send
            if (result == CommandProtocol.STAGED) {
                if (pad.paste(host, mac)) {
                    draft = ""
                    page = null
                    message(uiText(R.string.paste_sent))
                } else sendError = R.string.paste_manual
            } else sendError = R.string.paste_unconfirmed
        }
    }

    fun toggleMic() {
        if (commands.busy) return message(uiText(R.string.send_wait))
        keyboardMode = false
        val wf = wifi.active
        val host = pad.active
        when {
            mic.state != MicState.OFF -> mic.stop()
            wf == null && host == null -> {
                micError = 0
                page = Page.MIC
            }
            checkSelfPermission(RECORD_AUDIO) == PERMISSION_GRANTED -> {
                if (wf != null) {
                    val tok = wifi.savedToken(wf.id)
                    if (tok != null) mic.startWifi(wf, tok) else { micError = R.string.wifi_connect_failed; page = Page.MIC }
                } else if (host != null) {
                    mic.start(host, profile.os)
                }
            }
            else -> {
                requestedHost = wf?.id ?: host?.address
                audioPermission.launch(RECORD_AUDIO)
            }
        }
    }

    fun export(items: List<Profile>) {
        exportJson = Backup.encode(items)
        createFile.launch("TouchMic-${if (items.size == 1) "profile" else "all"}.json")
    }

    fun pickFile() = openFile.launch(arrayOf("application/json", "text/json", "text/plain", "application/octet-stream"))

    fun pickAndSendImage() {
        if (!connected) {
            message(uiText(R.string.connect_first))
            page = Page.DEVICES
            return
        }
        if (commands.busy) return message(uiText(R.string.send_wait))
        sendError = 0
        pickImage.launch("image/*")
    }

    private fun prepareImageForUpload(uri: android.net.Uri): Pair<String, ByteArray>? {
        return runCatching {
            val mime = contentResolver.getType(uri).orEmpty().lowercase()
            val raw = checkNotNull(contentResolver.openInputStream(uri)).use { it.readBytes() }
            if (raw.isEmpty()) return null
            if (raw.size <= 2 * 1024 * 1024 && (mime.contains("jpeg") || mime.contains("jpg") || mime.contains("png"))) {
                val ext = if (mime.contains("png")) "png" else "jpg"
                return ext to raw
            }
            val bmp = BitmapFactory.decodeByteArray(raw, 0, raw.size) ?: return null
            val maxDim = 2048
            val scaled = if (bmp.width > maxDim || bmp.height > maxDim) {
                val ratio = minOf(maxDim.toFloat() / bmp.width, maxDim.toFloat() / bmp.height)
                Bitmap.createScaledBitmap(bmp, (bmp.width * ratio).toInt().coerceAtLeast(1),
                    (bmp.height * ratio).toInt().coerceAtLeast(1), true)
            } else bmp
            val out = ByteArrayOutputStream()
            scaled.compress(Bitmap.CompressFormat.JPEG, 88, out)
            if (scaled !== bmp) scaled.recycle()
            bmp.recycle()
            val encoded = out.toByteArray()
            if (encoded.size in 1..CommandProtocol.MAX_IMAGE_BYTES) "jpg" to encoded else null
        }.getOrNull()
    }

    fun captureScreenshot() {
        if (!connected) {
            message(uiText(R.string.connect_first))
            page = Page.DEVICES
            return
        }
        if (commands.busy) return message(uiText(R.string.send_wait))
        screenshotLoading = true
        screenshotError = 0
        screenshotBytes = null
        screenshotFullscreen = false
        page = Page.SCREENSHOT
        val onDone: (ByteArray?) -> Unit = { data ->
            screenshotLoading = false
            if (data != null && data.isNotEmpty()) {
                screenshotBytes = data
            } else {
                screenshotError = R.string.screenshot_failed
            }
        }
        val wf = wifi.active
        if (wf != null) {
            val tok = wifi.savedToken(wf.id)
            if (tok != null) commands.captureScreenshotWifi(wf, tok, onDone)
            else onDone(null)
            return
        }
        val host = pad.active
        if (host != null) commands.captureScreenshot(host, profile.os, onDone)
        else onDone(null)
    }

    fun saveScreenshotToGallery() {
        val data = screenshotBytes ?: return
        if (screenshotSaving) return
        screenshotSaving = true
        val isPng = data.size >= 4 && data[0] == 0x89.toByte() && data[1] == 0x50.toByte()
        val ext = if (isPng) "png" else "jpg"
        val mime = if (isPng) "image/png" else "image/jpeg"
        val stamp = SimpleDateFormat("yyyyMMdd-HHmmss", Locale.US).format(Date())
        val name = "TouchMic-$stamp.$ext"
        lifecycleScope.launch {
            val ok = try {
                withContext(Dispatchers.IO) {
                    runCatching {
                        val values = ContentValues().apply {
                            put(MediaStore.Images.Media.DISPLAY_NAME, name)
                            put(MediaStore.Images.Media.MIME_TYPE, mime)
                            if (Build.VERSION.SDK_INT >= 29) {
                                put(MediaStore.Images.Media.RELATIVE_PATH, Environment.DIRECTORY_PICTURES + "/TouchMic")
                                put(MediaStore.Images.Media.IS_PENDING, 1)
                            }
                        }
                        val uri = checkNotNull(contentResolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, values))
                        checkNotNull(contentResolver.openOutputStream(uri)).use { it.write(data) }
                        if (Build.VERSION.SDK_INT >= 29) {
                            values.clear()
                            values.put(MediaStore.Images.Media.IS_PENDING, 0)
                            contentResolver.update(uri, values, null, null)
                        }
                        true
                    }.getOrDefault(false)
                }
            } finally {
                screenshotSaving = false
            }
            if (ok) {
                message(uiText(R.string.screenshot_saved))
                screenshotFullscreen = false
                if (page == Page.SCREENSHOT) page = null
            } else {
                message(uiText(R.string.write_failed))
            }
        }
    }

    fun restore(items: List<Profile>) {
        if (!upsert(items)) return
        if (!connected && items.size == 1) select(items.first().address)
        importing = emptyList()
        page = Page.SETTINGS
        message(uiText(R.string.import_done, items.size))
    }
}
