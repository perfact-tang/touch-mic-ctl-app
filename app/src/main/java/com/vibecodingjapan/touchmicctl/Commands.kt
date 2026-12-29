package com.vibecodingjapan.touchmicctl

import android.annotation.SuppressLint
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothSocket
import android.os.Handler
import android.os.Looper
import androidx.compose.runtime.*
import java.io.Closeable
import java.io.DataInputStream
import java.io.DataOutputStream
import java.io.InputStream
import java.io.OutputStream
import java.net.InetSocketAddress
import java.net.Socket
import java.util.UUID
import kotlin.concurrent.thread

fun serviceId(os: SystemType): UUID = UUID.fromString(if (os != SystemType.Windows)
    "a94845f2-540e-4f93-b3e0-a575fb9b1e13" else "00001101-0000-1000-8000-00805F9B34FB")

object CommandProtocol {
    const val MAX_BYTES = 16384
    const val MAX_IMAGE_BYTES = 16 * 1024 * 1024
    const val STAGED = "TMC1PST!"
    const val SAVED_ONLY = "TMC1SAV!"
    const val FN_DONE = "TMC1OK!!"
    const val DENIED = "TMC1AX!!"

    fun exchange(input: InputStream, output: OutputStream, text: String?, repeat: Int): String {
        val reader = DataInputStream(input)
        val writer = DataOutputStream(output)
        fun response() = ByteArray(8).also { reader.readFully(it) }.decodeToString()
        val bytes = text?.encodeToByteArray(throwOnInvalidSequence = true)
        if (bytes != null) require(bytes.size in 1..MAX_BYTES && 0.toByte() !in bytes)
        else require(repeat in 1..20)
        writer.writeBytes(if (bytes != null) "TMC1TXT!" else "TMC1FUN!")
        writer.flush()
        // Do not forward text to a generic serial service or an old receiver.
        check(response() == "TMC1INP!")
        if (bytes != null) {
            writer.writeInt(bytes.size)
            writer.write(bytes)
        } else writer.writeByte(repeat)
        writer.flush()
        return response()
    }

    fun captureScreenshot(input: InputStream, output: OutputStream): ByteArray? {
        val reader = DataInputStream(input)
        val writer = DataOutputStream(output)
        writer.writeBytes("TMC1SCR!")
        writer.flush()
        val header = ByteArray(8).also { reader.readFully(it) }.decodeToString()
        if (header != "TMC1IMG!") return null
        val size = reader.readInt()
        if (size !in 1..MAX_IMAGE_BYTES) return null
        return ByteArray(size).also { reader.readFully(it) }
    }

    fun sendImage(input: InputStream, output: OutputStream, ext: String, bytes: ByteArray): String {
        require(bytes.size in 1..MAX_IMAGE_BYTES)
        val cleanExt = ext.lowercase().filter { it.isLetterOrDigit() }.take(8).ifEmpty { "jpg" }
        val extBytes = cleanExt.toByteArray(Charsets.US_ASCII)
        val reader = DataInputStream(input)
        val writer = DataOutputStream(output)
        fun response() = ByteArray(8).also { reader.readFully(it) }.decodeToString()
        writer.writeBytes("TMC1PIC!")
        writer.flush()
        check(response() == "TMC1INP!")
        writer.writeByte(extBytes.size)
        writer.write(extBytes)
        writer.writeInt(bytes.size)
        writer.write(bytes)
        writer.flush()
        return response()
    }
}

@SuppressLint("MissingPermission")
class Commands {
    private var socket: Closeable? = null
    private val main = Handler(Looper.getMainLooper())
    var busy by mutableStateOf(false)
        private set
    fun cancel() {
        main.removeCallbacksAndMessages(null)
        val current = socket
        socket = null
        busy = false
        if (current != null) thread { runCatching { current.close() } }
    }

    fun send(host: BluetoothDevice, os: SystemType, text: String?, repeat: Int, done: (String?) -> Unit) {
        if (busy) return
        val connection = runCatching { host.createRfcommSocketToServiceRecord(serviceId(os)) }
            .getOrNull() ?: return done(null)
        busy = true
        socket = connection
        fun finish(reply: String?) {
            if (socket !== connection) return
            cancel()
            done(reply)
        }
        main.postDelayed({ finish(null) }, 10000)
        thread(name = "TouchMic input") {
            val reply = runCatching {
                connection.connect()
                CommandProtocol.exchange(connection.inputStream, connection.outputStream, text, repeat)
            }.getOrNull()
            main.post { finish(reply) }
        }
    }

    fun sendWifi(host: WifiHost, token: String, text: String?, repeat: Int, done: (String?) -> Unit) {
        if (busy) return
        val connection = Socket()
        busy = true
        socket = connection
        fun finish(reply: String?) {
            if (socket !== connection) return
            cancel()
            done(reply)
        }
        main.postDelayed({ finish(null) }, 10000)
        thread(name = "TouchMic Wi-Fi input") {
            val reply = runCatching {
                connection.tcpNoDelay = true
                connection.connect(InetSocketAddress(host.host, host.port), 5000)
                connection.soTimeout = 8000
                val out = connection.getOutputStream()
                val tokBytes = token.toByteArray(Charsets.US_ASCII)
                out.write((if (text != null) "TMC1WTXT" else "TMC1WFUN").toByteArray())
                out.write(tokBytes.size)
                out.write(tokBytes)
                out.flush()
                CommandProtocol.exchange(connection.getInputStream(), out, text, repeat)
            }.getOrNull()
            main.post { finish(reply) }
        }
    }

    fun captureScreenshot(host: BluetoothDevice, os: SystemType, done: (ByteArray?) -> Unit) {
        if (busy) return done(null)
        val connection = runCatching { host.createRfcommSocketToServiceRecord(serviceId(os)) }
            .getOrNull() ?: return done(null)
        busy = true
        socket = connection
        fun finish(data: ByteArray?) {
            if (socket !== connection) return
            cancel()
            done(data)
        }
        main.postDelayed({ finish(null) }, 25000)
        thread(name = "TouchMic BT screenshot") {
            val data = runCatching {
                connection.connect()
                CommandProtocol.captureScreenshot(connection.inputStream, connection.outputStream)
            }.getOrNull()
            main.post { finish(data) }
        }
    }

    fun captureScreenshotWifi(host: WifiHost, token: String, done: (ByteArray?) -> Unit) {
        if (busy) return done(null)
        val connection = Socket()
        busy = true
        socket = connection
        fun finish(data: ByteArray?) {
            if (socket !== connection) return
            cancel()
            done(data)
        }
        main.postDelayed({ finish(null) }, 20000)
        thread(name = "TouchMic Wi-Fi screenshot") {
            val data = runCatching {
                connection.tcpNoDelay = true
                connection.connect(InetSocketAddress(host.host, host.port), 5000)
                connection.soTimeout = 18000
                val out = connection.getOutputStream()
                val tokBytes = token.toByteArray(Charsets.US_ASCII)
                out.write("TMC1WSCR".toByteArray())
                out.write(tokBytes.size)
                out.write(tokBytes)
                out.flush()
                CommandProtocol.captureScreenshot(connection.getInputStream(), out)
            }.getOrNull()
            main.post { finish(data) }
        }
    }

    fun sendImage(host: BluetoothDevice, os: SystemType, ext: String, bytes: ByteArray, done: (String?) -> Unit) {
        if (busy) return done(null)
        val connection = runCatching { host.createRfcommSocketToServiceRecord(serviceId(os)) }
            .getOrNull() ?: return done(null)
        busy = true
        socket = connection
        fun finish(reply: String?) {
            if (socket !== connection) return
            cancel()
            done(reply)
        }
        main.postDelayed({ finish(null) }, 30000)
        thread(name = "TouchMic BT image") {
            val reply = runCatching {
                connection.connect()
                CommandProtocol.sendImage(connection.inputStream, connection.outputStream, ext, bytes)
            }.getOrNull()
            main.post { finish(reply) }
        }
    }

    fun sendImageWifi(host: WifiHost, token: String, ext: String, bytes: ByteArray, done: (String?) -> Unit) {
        if (busy) return done(null)
        val connection = Socket()
        busy = true
        socket = connection
        fun finish(reply: String?) {
            if (socket !== connection) return
            cancel()
            done(reply)
        }
        main.postDelayed({ finish(null) }, 25000)
        thread(name = "TouchMic Wi-Fi image") {
            val reply = runCatching {
                connection.tcpNoDelay = true
                connection.connect(InetSocketAddress(host.host, host.port), 5000)
                connection.soTimeout = 20000
                val out = connection.getOutputStream()
                val tokBytes = token.toByteArray(Charsets.US_ASCII)
                out.write("TMC1WPIC".toByteArray())
                out.write(tokBytes.size)
                out.write(tokBytes)
                out.flush()
                CommandProtocol.sendImage(connection.getInputStream(), out, ext, bytes)
            }.getOrNull()
            main.post { finish(reply) }
        }
    }
}
