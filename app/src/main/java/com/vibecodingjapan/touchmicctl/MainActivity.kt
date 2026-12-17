package com.vibecodingjapan.touchmicctl

import android.Manifest.permission.*
import android.annotation.SuppressLint
import android.bluetooth.*
import android.content.Intent
import android.content.pm.PackageManager.PERMISSION_GRANTED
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

enum class Page { DEVICES, SETTINGS, HELP, KEY, MIC, BACKUP, IMPORT, TEXT, PICKER }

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
    private var reconnect = false
    private var resumeAddress: String? = null
    private var foreground = false
    val commands = Commands()
    var keyboardMode by mutableStateOf(false)
        private set
    var draft by mutableStateOf("")
    var sendError by mutableIntStateOf(0)
    val mic = Microphone {
        micError = it
        if (foreground) page = Page.MIC
    }
    val pad by lazy { BluetoothPad(this, ::hostChanged) { message(uiText(it)) } }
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
        val host = pad.active
        if (!granted) {
            micError = R.string.allow_mic
            page = Page.MIC
        } else if (host != null && host.address == requestedHost && foreground) mic.start(host, profile.os)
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
        setContent {
            val config = androidx.compose.ui.platform.LocalConfiguration.current
            val words = remember(config, language) { localizedResources(language) }
            CompositionLocalProvider(LocalWords provides words) { TouchMic(this) }
        }
    }

    override fun onStart() {
        super.onStart()
        foreground = true
        if (reconnect && allowed() && pad.powered) pad.start(resumeAddress)
        resumeAddress = null
        reconnect = false
    }

    override fun onStop() {
        foreground = false
        commands.cancel()
        mic.stop()
        resumeAddress = pad.active?.address
        reconnect = pad.enabled
        if (pad.enabled) pad.stop()
        super.onStop()
    }

    var holdGeneration by mutableIntStateOf(0)
        private set

    fun holdPulse(k: Shortcut) {
        if (!foreground || !hasWindowFocus() || page != null || commands.busy) return
        if (k.nativeFn) pressShortcut(k.copy(repeat = 1)) else pad.pulse(k)
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (!hasFocus) holdGeneration++
    }

    override fun onPause() {
        holdGeneration++
        pad.release()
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

    fun select(address: String) {
        if (address !in profiles || (pad.active != null && pad.active?.address != address)) return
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
        if (selected == TEMPLATE || pad.active != null) return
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
        if (!k.nativeFn) return pad.key(k)
        if (mic.state != MicState.OFF) return message(uiText(R.string.fn_stop_mic))
        val host = pad.active ?: return
        if (!profile.mac) return message(uiText(R.string.fn_unsupported))
        commands.send(host, SystemType.macOS, null, k.repeat) { result ->
            when (result) {
                CommandProtocol.DENIED -> message(uiText(R.string.fn_access))
                CommandProtocol.FN_DONE -> Unit
                else -> message(uiText(R.string.fn_failed))
            }
        }
    }

    fun sendText() {
        val host = pad.active ?: return message(uiText(R.string.connect_first))
        val mac = profile.mac
        val body = draft
        if (body.isEmpty() || commands.busy) return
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
        val host = pad.active
        when {
            mic.state != MicState.OFF -> mic.stop()
            host == null -> {
                micError = 0
                page = Page.MIC
            }
            checkSelfPermission(RECORD_AUDIO) == PERMISSION_GRANTED -> mic.start(host, profile.os)
            else -> {
                requestedHost = host.address
                audioPermission.launch(RECORD_AUDIO)
            }
        }
    }

    fun export(items: List<Profile>) {
        exportJson = Backup.encode(items)
        createFile.launch("TouchMic-${if (items.size == 1) "profile" else "all"}.json")
    }

    fun pickFile() = openFile.launch(arrayOf("application/json", "text/json", "text/plain", "application/octet-stream"))

    fun restore(items: List<Profile>) {
        if (!upsert(items)) return
        if (pad.active == null && items.size == 1) select(items.first().address)
        importing = emptyList()
        page = Page.SETTINGS
        message(uiText(R.string.import_done, items.size))
    }
}
