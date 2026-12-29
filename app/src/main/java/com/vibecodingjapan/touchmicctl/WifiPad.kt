package com.vibecodingjapan.touchmicctl

import android.content.Context
import android.os.Build
import android.os.Handler
import android.os.Looper
import androidx.compose.runtime.*
import com.google.gson.JsonParser
import java.io.DataInputStream
import java.io.OutputStream
import java.net.*
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread

data class WifiHost(
    val id: String,
    val name: String,
    val host: String,
    val port: Int = WifiPad.CONTROL_PORT,
    val os: SystemType = SystemType.Windows
)

class WifiPad(
    context: Context,
    private val onHost: (WifiHost?) -> Unit,
    private val notify: (Int) -> Unit
) : InputSink {
    companion object {
        const val DISCOVERY_PORT = 47821
        const val CONTROL_PORT = 47822
        private val SCAN_MAGIC = "TMC1SCAN".toByteArray()
        private val CTRL_MAGIC = "TMC1WIF1".toByteArray()
        private val AUTH_OK = "TMC1AUTH".toByteArray()
    }

    private val prefs = context.getSharedPreferences("TouchMicWifi", Context.MODE_PRIVATE)
    private val main = Handler(Looper.getMainLooper())

    var scanning by mutableStateOf(false)
        private set
    var searched by mutableStateOf(false)
        private set
    var discovered by mutableStateOf(listOf<WifiHost>())
        private set
    var active by mutableStateOf<WifiHost?>(null)
        private set
    var pending by mutableStateOf<WifiHost?>(null)
        private set
    var pinRequired by mutableStateOf<WifiHost?>(null)
        private set
    var error by mutableIntStateOf(0)
        private set

    @Volatile private var scanToken = 0
    @Volatile private var connGeneration = 0
    @Volatile private var socket: Socket? = null
    private val sendQueue = LinkedBlockingQueue<ByteArray>(128)

    fun savedToken(hostId: String): String? = prefs.getString("tok_$hostId", null)

    fun lastHost(hostId: String, name: String, os: SystemType): WifiHost? {
        val ip = prefs.getString("ip_$hostId", null) ?: return null
        val port = prefs.getInt("port_$hostId", CONTROL_PORT)
        return WifiHost(hostId, name, ip, port, os)
    }

    private fun saveToken(hostId: String, token: String) {
        prefs.edit().putString("tok_$hostId", token).apply()
    }

    private fun saveLastEndpoint(host: WifiHost) {
        prefs.edit()
            .putString("ip_${host.id}", host.host)
            .putInt("port_${host.id}", host.port)
            .apply()
    }

    private fun clearToken(hostId: String) {
        prefs.edit().remove("tok_$hostId").apply()
    }

    fun clearPinPrompt() {
        pinRequired = null
        error = 0
    }

    fun scan() {
        if (scanning) return
        val token = ++scanToken
        scanning = true
        searched = true
        error = 0
        discovered = emptyList()
        thread(name = "TouchMic-WiFi-Scan") {
            val found = linkedMapOf<String, WifiHost>()
            val udp = runCatching {
                DatagramSocket().apply {
                    broadcast = true
                    soTimeout = 350
                }
            }.getOrNull()
            if (udp == null) {
                main.post {
                    if (scanToken == token) {
                        scanning = false
                        error = R.string.wifi_scan_failed
                    }
                }
                return@thread
            }
            try {
                val targets = broadcastAddresses()
                val buf = ByteArray(1024)
                val deadline = System.currentTimeMillis() + 4500L
                var nextProbe = 0L
                while (scanToken == token && System.currentTimeMillis() < deadline) {
                    val now = System.currentTimeMillis()
                    if (now >= nextProbe) {
                        targets.forEach { addr ->
                            runCatching {
                                udp.send(DatagramPacket(SCAN_MAGIC, SCAN_MAGIC.size, addr, DISCOVERY_PORT))
                            }
                        }
                        nextProbe = now + 900L
                    }
                    val pkt = DatagramPacket(buf, buf.size)
                    try {
                        udp.receive(pkt)
                        val host = parseAnnouncement(pkt.data, pkt.length, pkt.address.hostAddress ?: continue)
                        if (host != null && found.put(host.id, host) == null) {
                            val snapshot = found.values.toList()
                            main.post { if (scanToken == token) discovered = snapshot }
                        }
                    } catch (_: SocketTimeoutException) {
                    }
                }
            } finally {
                runCatching { udp.close() }
                main.post { if (scanToken == token) scanning = false }
            }
        }
    }

    fun stopScan() {
        scanToken++
        scanning = false
    }

    fun connectByIp(rawIp: String) {
        val ip = rawIp.trim()
        if (ip.isEmpty()) return
        val parts = ip.split(":")
        val hostStr = parts[0]
        val port = parts.getOrNull(1)?.toIntOrNull()?.takeIf { it in 1..65535 } ?: CONTROL_PORT
        val fallbackId = "wifi:" + hostStr.replace(".", "").padEnd(12, '0').take(12).lowercase()
        val existing = discovered.firstOrNull { it.host == hostStr }
        if (existing != null) {
            connect(existing)
            return
        }
        // Probe the specific IP first to get real host ID and OS, or connect directly.
        val gen = ++connGeneration
        pending = WifiHost(fallbackId, hostStr, hostStr, port, SystemType.Windows)
        error = 0
        thread(name = "TouchMic-WiFi-Probe") {
            var probed: WifiHost? = null
            runCatching {
                DatagramSocket().use { udp ->
                    udp.soTimeout = 1200
                    val addr = InetAddress.getByName(hostStr)
                    udp.send(DatagramPacket(SCAN_MAGIC, SCAN_MAGIC.size, addr, DISCOVERY_PORT))
                    val buf = ByteArray(1024)
                    val pkt = DatagramPacket(buf, buf.size)
                    udp.receive(pkt)
                    probed = parseAnnouncement(pkt.data, pkt.length, hostStr)
                }
            }
            val target = probed ?: WifiHost(fallbackId, hostStr, hostStr, port, SystemType.Windows)
            main.post {
                if (connGeneration == gen) {
                    pending = null
                    connect(target)
                }
            }
        }
    }

    fun connect(host: WifiHost, pin: String? = null) {
        stopScan()
        val token = savedToken(host.id)
        if (pin == null && token == null) {
            pinRequired = host
            error = 0
            return
        }
        disconnect(silent = true)
        val gen = ++connGeneration
        pending = host
        error = 0
        val authStr = if (pin != null) "PIN:${pin.trim()}" else "TOK:$token"
        val deviceName = (Build.MODEL ?: "Android").take(48)

        thread(name = "TouchMic-WiFi-Connect") {
            var s: Socket? = null
            try {
                s = Socket()
                s.tcpNoDelay = true
                s.connect(InetSocketAddress(host.host, host.port), 5000)
                s.soTimeout = 6000
                val out = s.getOutputStream()
                val inp = DataInputStream(s.getInputStream())
                val authBytes = authStr.toByteArray(Charsets.UTF_8)
                val nameBytes = deviceName.toByteArray(Charsets.UTF_8)
                out.write(CTRL_MAGIC)
                out.write(authBytes.size)
                out.write(authBytes)
                out.write(nameBytes.size)
                out.write(nameBytes)
                out.flush()

                val reply = ByteArray(8)
                inp.readFully(reply)
                if (!reply.contentEquals(AUTH_OK)) {
                    runCatching { s.close() }
                    clearToken(host.id)
                    main.post {
                        if (connGeneration == gen) {
                            pending = null
                            pinRequired = host
                            error = if (pin != null) R.string.wifi_pin_wrong else R.string.wifi_pin_needed
                        }
                    }
                    return@thread
                }
                val tokLen = inp.readUnsignedByte()
                val tokBytes = ByteArray(tokLen)
                inp.readFully(tokBytes)
                val issuedToken = tokBytes.decodeToString()
                saveToken(host.id, issuedToken)
                saveLastEndpoint(host)

                if (connGeneration != gen) {
                    runCatching { s.close() }
                    return@thread
                }
                socket = s
                sendQueue.clear()
                main.post {
                    if (connGeneration == gen) {
                        pending = null
                        pinRequired = null
                        error = 0
                        active = host
                        onHost(host)
                    }
                }
                runIoLoops(gen, s, inp, out)
            } catch (_: Exception) {
                runCatching { s?.close() }
                main.post {
                    if (connGeneration == gen) {
                        val wasActive = active == host
                        pending = null
                        if (wasActive) {
                            active = null
                            onHost(null)
                        }
                        error = R.string.wifi_connect_failed
                        notify(R.string.wifi_connect_failed)
                    }
                }
            }
        }
    }

    private fun runIoLoops(gen: Int, s: Socket, inp: DataInputStream, out: OutputStream) {
        val reader = thread(name = "TouchMic-WiFi-Read") {
            try {
                s.soTimeout = 15000
                while (connGeneration == gen && !s.isClosed) {
                    val b = inp.read()
                    if (b < 0) break
                }
            } catch (_: Exception) {
            } finally {
                if (connGeneration == gen) {
                    runCatching { s.close() }
                    sendQueue.offer(ByteArray(0))
                }
            }
        }
        try {
            var lastPingNs = System.nanoTime()
            val pingIntervalNs = TimeUnit.SECONDS.toNanos(5)
            while (connGeneration == gen && !s.isClosed) {
                val now = System.nanoTime()
                val waitNs = (pingIntervalNs - (now - lastPingNs)).coerceAtLeast(1L)
                val pkt = sendQueue.poll(waitNs, TimeUnit.NANOSECONDS)
                if (pkt != null) {
                    if (pkt.isEmpty()) break
                    out.write(pkt)
                    out.flush()
                }
                val after = System.nanoTime()
                if (pkt == null || after - lastPingNs >= pingIntervalNs) {
                    out.write(4) // Ping keepalive
                    out.flush()
                    lastPingNs = after
                }
            }
        } catch (_: Exception) {
        } finally {
            runCatching { s.close() }
            reader.interrupt()
            if (connGeneration == gen) {
                socket = null
                main.post {
                    if (connGeneration == gen && active != null) {
                        active = null
                        onHost(null)
                    }
                }
            }
        }
    }

    fun disconnect(silent: Boolean = false) {
        connGeneration++
        val s = socket
        socket = null
        sendQueue.clear()
        if (s != null) {
            thread(name = "TouchMic-WiFi-Close") {
                runCatching {
                    s.getOutputStream().write(3)
                    s.getOutputStream().flush()
                }
                runCatching { s.close() }
            }
        }
        val wasActive = active != null
        pending = null
        active = null
        if (wasActive && !silent) onHost(null)
    }

    fun release() {
        if (active != null) enqueue(byteArrayOf(3))
    }

    override fun mouse(button: Int, x: Int, y: Int, wheel: Int, pan: Int) {
        if (active == null) return
        val dx = x.coerceIn(-32767, 32767)
        val dy = y.coerceIn(-32767, 32767)
        val w = wheel.coerceIn(-32767, 32767)
        val p = pan.coerceIn(-32767, 32767)
        val pkt = byteArrayOf(
            1,
            (button and 0x07).toByte(),
            (dx shr 8).toByte(), (dx and 0xFF).toByte(),
            (dy shr 8).toByte(), (dy and 0xFF).toByte(),
            (w shr 8).toByte(), (w and 0xFF).toByte(),
            (p shr 8).toByte(), (p and 0xFF).toByte()
        )
        enqueue(pkt, droppable = (button == 0 && w == 0 && p == 0))
    }

    override fun key(shortcut: Shortcut) {
        if (active == null) return
        val resolved = if (shortcut.mods and FN != 0) fnKeys.getValue(shortcut.key) else shortcut.key
        val usage = if (resolved == MOD_ONLY) 0 else keyCodes.getValue(resolved)
        val mods = shortcut.mods and 0xFF
        val rep = shortcut.repeat.coerceIn(1, 20)
        enqueue(byteArrayOf(
            2,
            (mods shr 8).toByte(), (mods and 0xFF).toByte(),
            usage.toByte(),
            rep.toByte()
        ))
    }

    fun pulse(shortcut: Shortcut) = key(shortcut.copy(repeat = 1))

    fun paste(mac: Boolean): Boolean {
        if (active == null) return false
        key(Shortcut("粘贴", "V", if (mac) META else CTRL))
        return true
    }

    private fun enqueue(pkt: ByteArray, droppable: Boolean = false) {
        if (droppable && sendQueue.remainingCapacity() < 8) return
        if (!sendQueue.offer(pkt)) {
            sendQueue.poll()
            sendQueue.offer(pkt)
        }
    }

    private fun broadcastAddresses(): List<InetAddress> {
        val result = linkedSetOf<InetAddress>()
        runCatching { result.add(InetAddress.getByName("255.255.255.255")) }
        runCatching {
            val ifaces = NetworkInterface.getNetworkInterfaces()
            while (ifaces.hasMoreElements()) {
                val iface = ifaces.nextElement()
                if (!iface.isUp || iface.isLoopback) continue
                iface.interfaceAddresses.forEach { ia ->
                    ia.broadcast?.let { result.add(it) }
                }
            }
        }
        return result.toList()
    }

    private fun parseAnnouncement(data: ByteArray, length: Int, ip: String): WifiHost? {
        return runCatching {
            val text = data.decodeToString(0, length)
            val obj = JsonParser.parseString(text).asJsonObject
            if (obj.get("magic")?.asString != "TMC1HOST") return null
            val id = obj.get("id")?.asString?.takeIf { it.startsWith("wifi:") } ?: return null
            val name = obj.get("name")?.asString?.filterNot { it.isISOControl() }?.take(64).orEmpty().ifBlank { ip }
            val osStr = obj.get("os")?.asString ?: "Windows"
            val os = SystemType.entries.firstOrNull { it.name.equals(osStr, ignoreCase = true) } ?: SystemType.Windows
            val port = obj.get("port")?.asInt?.takeIf { it in 1..65535 } ?: CONTROL_PORT
            WifiHost(id, name, ip, port, os)
        }.getOrNull()
    }
}
