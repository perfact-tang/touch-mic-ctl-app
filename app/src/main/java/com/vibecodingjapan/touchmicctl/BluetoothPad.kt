package com.vibecodingjapan.touchmicctl

import android.annotation.SuppressLint
import android.bluetooth.*
import android.content.*
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import androidx.compose.runtime.*

@SuppressLint("MissingPermission")
class BluetoothPad(
    private val context: Context,
    private val onHost: (BluetoothDevice?) -> Unit,
    private val notify: (Int) -> Unit
) : InputSink {
    private val adapter = context.getSystemService(BluetoothManager::class.java)?.adapter
    val available get() = adapter != null
    val powered get() = adapter?.isEnabled == true
    val localName get() = adapter?.name
    private val timer = Handler(Looper.getMainLooper())
    private val keys = Handler(Looper.getMainLooper())
    private var nextKey = 0L
    private var generation = 0
    private var proxy: BluetoothHidDevice? = null
    private var connectionAttempt = 0
    var enabled by mutableStateOf(false)
        private set
    var ready by mutableStateOf(false)
        private set
    var error by mutableIntStateOf(0)
        private set
    var paired by mutableStateOf(listOf<BluetoothDevice>())
        private set
    var connected by mutableStateOf(listOf<BluetoothDevice>())
        private set
    var active by mutableStateOf<BluetoothDevice?>(null)
        private set
    var pending by mutableStateOf<BluetoothDevice?>(null)
        private set
    private var switchingFrom: BluetoothDevice? = null
    var scanning by mutableStateOf(false)
        private set
    var searched by mutableStateOf(false)
        private set
    var nearby by mutableStateOf(listOf<BluetoothDevice>())
        private set
    var bonding by mutableStateOf<BluetoothDevice?>(null)
        private set
    var pairingHint by mutableIntStateOf(0)
        private set

    private val scanTimeout = Runnable { stopSearch() }
    private val bondTimeout = Runnable {
        bonding = null
        refresh()
        pairingHint = R.string.pair_timeout
    }

    fun search() {
        if (!ready || scanning || bonding != null || pending != null || adapter == null) return
        nearby = emptyList()
        searched = true
        pairingHint = 0
        scanning = runCatching { adapter?.startDiscovery() == true }.getOrDefault(false)
        if (scanning) timer.postDelayed(scanTimeout, 22000)
        else pairingHint = R.string.scan_failed
    }

    fun stopSearch() {
        timer.removeCallbacks(scanTimeout)
        if (scanning) runCatching { adapter?.cancelDiscovery() }
        scanning = false
    }

    fun pairByAddress(address: String) {
        val value = address.trim().uppercase().replace('-', ':')
        if (!BluetoothAdapter.checkBluetoothAddress(value)) {
            pairingHint = R.string.invalid_address
            return
        }
        adapter?.getRemoteDevice(value)?.let { pair(it) }
    }

    fun pair(device: BluetoothDevice) {
        if (!ready || bonding != null || pending != null) return
        stopSearch()
        if (device.bondState == BluetoothDevice.BOND_BONDED) return connect(device)
        pairingHint = 0
        bonding = device
        if (!runCatching { device.createBond() }.getOrDefault(false)) {
            bonding = null
            pairingHint = R.string.pair_failed
            return
        }
        timer.postDelayed(bondTimeout, 45000)
    }

    private val receiver = object : BroadcastReceiver() {
        @Suppress("DEPRECATION")
        override fun onReceive(context: Context, intent: Intent) {
            if (!enabled) return
            if (!powered) {
                stop()
                error = R.string.bt_system_off
                return
            }
            when (intent.action) {
                BluetoothDevice.ACTION_FOUND -> {
                    if (!scanning) return
                    val device = intent.getParcelableExtra<BluetoothDevice>(BluetoothDevice.EXTRA_DEVICE) ?: return
                    // HID uses classic Bluetooth. Skip LE-only advertisements.
                    if (device.type != BluetoothDevice.DEVICE_TYPE_LE && device !in paired &&
                        device !in nearby && (device.name != null || isComputer(device))) {
                        nearby = (nearby + device).sortedByDescending { isComputer(it) }
                    }
                }
                BluetoothAdapter.ACTION_DISCOVERY_FINISHED -> {
                    timer.removeCallbacks(scanTimeout)
                    scanning = false
                }
                BluetoothDevice.ACTION_BOND_STATE_CHANGED -> {
                    val device = intent.getParcelableExtra<BluetoothDevice>(BluetoothDevice.EXTRA_DEVICE) ?: return
                    refresh()
                    val requested = bonding == device
                    when (device.bondState) {
                        BluetoothDevice.BOND_BONDED -> {
                            if (requested) {
                                timer.removeCallbacks(bondTimeout)
                                bonding = null
                            }
                            nearby = nearby - device
                            if (!requested && !isComputer(device)) return
                            if (active != null) {
                                pairingHint = if (active == device) 0 else R.string.pair_done
                                return
                            }
                            pairingHint = R.string.pair_wait
                            timer.postDelayed({
                                pairingHint = 0
                                if (ready && pending == null && active == null && device in paired) connect(device)
                            }, 1400)
                        }
                        BluetoothDevice.BOND_NONE -> if (requested) {
                            timer.removeCallbacks(bondTimeout)
                            bonding = null
                            pairingHint = R.string.codes_mismatch
                        }
                    }
                }
                else -> refresh()
            }
        }
    }

    fun isComputer(device: BluetoothDevice) =
        device.bluetoothClass?.majorDeviceClass == BluetoothClass.Device.Major.COMPUTER

    fun refresh() {
        paired = adapter?.bondedDevices.orEmpty().sortedBy { it.name ?: it.address }
        connected = proxy?.connectedDevices.orEmpty()
    }

    fun start(resumeAddress: String? = null) {
        if (enabled || adapter == null || !powered) return
        enabled = true
        error = 0
        val session = ++generation
        val filter = IntentFilter(BluetoothAdapter.ACTION_STATE_CHANGED).apply {
            addAction(BluetoothDevice.ACTION_BOND_STATE_CHANGED)
            addAction(BluetoothDevice.ACTION_FOUND)
            addAction(BluetoothAdapter.ACTION_DISCOVERY_FINISHED)
        }
        if (android.os.Build.VERSION.SDK_INT >= 33)
            context.registerReceiver(receiver, filter, Context.RECEIVER_EXPORTED)
        else context.registerReceiver(receiver, filter)
        refresh()
        val service = object : BluetoothProfile.ServiceListener {
            override fun onServiceConnected(profile: Int, service: BluetoothProfile) {
                if (session != generation) {
                    adapter.closeProfileProxy(profile, service)
                    return
                }
                val hid = service as BluetoothHidDevice
                proxy = hid
                val info = BluetoothHidDeviceAppSdpSettings("TouchMic", "Keyboard and pointer",
                    "VibeCodingJapan", BluetoothHidDevice.SUBCLASS1_COMBO, Reports.descriptor)
                if (!hid.registerApp(info, null, null, context.mainExecutor, callbacks(session, hid, resumeAddress)))
                    fail(R.string.hid_failed)
            }
            override fun onServiceDisconnected(profile: Int) {
                if (session == generation) fail(R.string.bt_service_lost)
            }
        }
        if (!adapter.getProfileProxy(context, service, BluetoothProfile.HID_DEVICE))
            fail(R.string.hid_unsupported)
        else timer.postDelayed({
            if (!ready && session == generation) fail(R.string.hid_timeout)
        }, 8000)
    }

    private fun callbacks(session: Int, hid: BluetoothHidDevice, resumeAddress: String?) = object : BluetoothHidDevice.Callback() {
        override fun onAppStatusChanged(plugged: BluetoothDevice?, registered: Boolean) {
            if (session != generation) return
            if (!registered) return fail(R.string.hid_unregistered)
            ready = true
            refresh()
            connected.firstOrNull()?.let { select(it) }
            if (resumeAddress != null && active == null) {
                paired.firstOrNull { it.address == resumeAddress }?.let { connect(it) }
            }
        }

        override fun onConnectionStateChanged(device: BluetoothDevice, state: Int) {
            if (session != generation) return
            refresh()
            when (state) {
                BluetoothProfile.STATE_CONNECTED -> {
                    if (device !in connected) connected = connected + device
                    if (pending == device || (pending == null && active == null)) select(device)
                }
                BluetoothProfile.STATE_DISCONNECTED -> {
                    connected = connected - device
                    if (active == device) select(null)
                    when (device) {
                        switchingFrom -> {
                            switchingFrom = null
                            pending?.let { requestConnection(it) }
                        }
                        pending -> connectionFailed()
                    }
                }
            }
        }

        override fun onGetReport(device: BluetoothDevice, type: Byte, id: Byte, bufferSize: Int) {
            if (session != generation) return
            val length = when {
                type == BluetoothHidDevice.REPORT_TYPE_INPUT && id.toInt() == Reports.MOUSE -> 5
                type == BluetoothHidDevice.REPORT_TYPE_INPUT && id.toInt() == Reports.KEYBOARD -> 8
                type == BluetoothHidDevice.REPORT_TYPE_OUTPUT && id.toInt() == Reports.KEYBOARD -> 1
                else -> {
                    hid.reportError(device, BluetoothHidDevice.ERROR_RSP_INVALID_RPT_ID)
                    return
                }
            }
            hid.replyReport(device, type, id, ByteArray(length))
        }

        override fun onSetReport(device: BluetoothDevice, type: Byte, id: Byte, data: ByteArray) {
            if (session == generation) hid.reportError(device,
                if (type == BluetoothHidDevice.REPORT_TYPE_OUTPUT && id.toInt() == Reports.KEYBOARD)
                    BluetoothHidDevice.ERROR_RSP_SUCCESS else BluetoothHidDevice.ERROR_RSP_UNSUPPORTED_REQ)
        }
    }

    private fun fail(reason: Int) {
        stop()
        error = reason
    }

    private fun select(next: BluetoothDevice?) {
        if (next != null) {
            stopSearch()
            pairingHint = 0
            pending = null
            switchingFrom = null
        }
        if (active == next) return
        release()
        active = next
        onHost(next)
        if (next != null) release()
    }

    fun connect(device: BluetoothDevice) {
        if (!ready || pending != null || bonding != null) return
        stopSearch()
        pairingHint = 0
        refresh()
        if (device in connected) return select(device)
        val old = active
        select(null)
        val attempt = ++connectionAttempt
        pending = device
        switchingFrom = old
        if (old == null || old !in connected || proxy?.disconnect(old) != true) {
            switchingFrom = null
            requestConnection(device)
        }
        timer.postDelayed({ if (attempt == connectionAttempt && pending == device) connectionFailed() }, 15000)
    }

    private fun requestConnection(device: BluetoothDevice) {
        if (proxy?.connect(device) != true) connectionFailed()
    }

    private fun connectionFailed() {
        pending = null
        switchingFrom = null
        refresh()
        select(connected.firstOrNull())
        pairingHint = R.string.connection_failed
        notify(pairingHint)
    }

    fun disconnect() {
        val old = active ?: return
        select(null)
        if (proxy?.disconnect(old) != true) {
            refresh()
            if (old in connected) select(old)
        }
    }

    fun release() {
        keys.removeCallbacksAndMessages(null)
        nextKey = 0L
        active?.let {
            proxy?.sendReport(it, Reports.KEYBOARD, ByteArray(8))
            proxy?.sendReport(it, Reports.MOUSE, ByteArray(5))
        }
    }

    fun stop() {
        generation++
        stopSearch()
        nearby = emptyList()
        searched = false
        bonding = null
        pairingHint = 0
        if (enabled) context.unregisterReceiver(receiver)
        timer.removeCallbacksAndMessages(null)
        select(null)
        proxy?.let { hid ->
            connected.forEach { hid.disconnect(it) }
            hid.unregisterApp()
            adapter?.closeProfileProxy(BluetoothProfile.HID_DEVICE, hid)
        }
        proxy = null
        enabled = false
        ready = false
        pending = null
        switchingFrom = null
        connected = emptyList()
    }

    override fun mouse(button: Int, x: Int, y: Int, wheel: Int, pan: Int) {
        val host = active ?: return
        Reports.mouse(button, x, y, wheel, pan) { proxy?.sendReport(host, Reports.MOUSE, it) }
    }

    fun paste(host: BluetoothDevice, mac: Boolean): Boolean {
        if (active != host || !ready || nextKey > SystemClock.uptimeMillis()) return false
        val report = Reports.keyboard(Shortcut("粘贴", "V", if (mac) META else CTRL))
        if (proxy?.sendReport(host, Reports.KEYBOARD, report) != true) return false
        nextKey = SystemClock.uptimeMillis() + 60
        keys.postDelayed({ proxy?.sendReport(host, Reports.KEYBOARD, ByteArray(8)) }, 36)
        return true
    }

    // Never queue a burst behind a held key. Only the release can outlive the press.
    fun pulse(shortcut: Shortcut) {
        if (nextKey <= SystemClock.uptimeMillis()) key(shortcut.copy(repeat = 1))
    }

    override fun key(shortcut: Shortcut) {
        val host = active ?: return
        val now = SystemClock.uptimeMillis()
        if (nextKey > now + 2000) return
        nextKey = maxOf(nextKey, now)
        repeat(shortcut.repeat) {
            keys.postAtTime({ proxy?.sendReport(host, Reports.KEYBOARD, Reports.keyboard(shortcut)) }, nextKey)
            keys.postAtTime({ proxy?.sendReport(host, Reports.KEYBOARD, ByteArray(8)) }, nextKey + 28)
            nextKey += 72
        }
    }
}
