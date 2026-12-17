package com.vibecodingjapan.touchmicctl

import android.annotation.SuppressLint
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothSocket
import android.media.*
import android.os.*
import androidx.compose.runtime.*
import java.io.DataInputStream
import kotlin.concurrent.thread
import kotlin.math.abs

enum class MicState { OFF, CONNECTING, LIVE }

class Microphone(private val failed: (Int) -> Unit) {
    private val main = Handler(Looper.getMainLooper())
    private var socket: BluetoothSocket? = null
    var state by mutableStateOf(MicState.OFF)
        private set
    var level by mutableFloatStateOf(0f)
        private set

    fun stop() {
        val old = socket
        socket = null
        state = MicState.OFF
        level = 0f
        main.removeCallbacksAndMessages(null)
        if (old != null) thread { runCatching { old.close() } }
    }

    private fun abort(s: BluetoothSocket, reason: Int) {
        if (s !== socket) return
        stop()
        failed(reason)
    }

    private fun watchdog(s: BluetoothSocket, delay: Long) {
        main.removeCallbacksAndMessages(s)
        main.postAtTime({ abort(s, R.string.audio_timeout) },
            s, SystemClock.uptimeMillis() + delay)
    }

    @SuppressLint("MissingPermission")
    fun start(host: BluetoothDevice, os: SystemType) {
        stop()
        // macOS and Ubuntu use the native TouchMic service. Windows exposes an incoming SPP port.
        val spp = serviceId(os)
        val s = runCatching { host.createRfcommSocketToServiceRecord(spp) }.getOrElse {
            return failed(R.string.socket_failed)
        }
        socket = s
        state = MicState.CONNECTING
        watchdog(s, 12000)
        thread(name = "TouchMic audio") {
            var recorder: AudioRecord? = null
            var reason = if (os == SystemType.macOS) R.string.mic_mac_failed
                else if (os == SystemType.Ubuntu) R.string.mic_linux_failed
                else R.string.mic_win_failed
            try {
                s.connect()
                val input = DataInputStream(s.inputStream)
                val output = s.outputStream
                reason = R.string.audio_unavailable
                output.write("TMC1MIC!".toByteArray())
                val response = ByteArray(8)
                input.readFully(response)
                check(response.contentEquals("TMC1RDY!".toByteArray()))
                reason = R.string.record_denied
                val min = AudioRecord.getMinBufferSize(16000, AudioFormat.CHANNEL_IN_MONO,
                    AudioFormat.ENCODING_PCM_16BIT)
                require(min > 0)
                val mic = AudioRecord(MediaRecorder.AudioSource.MIC, 16000, AudioFormat.CHANNEL_IN_MONO,
                    AudioFormat.ENCODING_PCM_16BIT, maxOf(min * 2, 3200))
                recorder = mic
                check(s.isConnected)
                mic.startRecording()
                check(mic.recordingState == AudioRecord.RECORDSTATE_RECORDING)
                reason = R.string.audio_lost
                main.post {
                    if (socket === s) {
                        state = MicState.LIVE
                        watchdog(s, 3500)
                    }
                }
                // A heartbeat is emitted only after the computer writes audio to its output.
                thread(name = "TouchMic acknowledgements") {
                    runCatching {
                        while (input.read() == 6) main.post { if (socket === s) watchdog(s, 3500) }
                    }
                    main.post { abort(s, R.string.audio_stopped) }
                }
                val pcm = ShortArray(320)
                val frame = ByteArray(644)
                "PCM!".toByteArray().copyInto(frame)
                var ticks = 0
                while (s.isConnected) {
                    var offset = 0
                    while (offset < pcm.size) {
                        val n = mic.read(pcm, offset, pcm.size - offset, AudioRecord.READ_BLOCKING)
                        check(n > 0)
                        offset += n
                    }
                    var peak = 0
                    pcm.forEachIndexed { i, sample ->
                        val v = sample.toInt()
                        peak = maxOf(peak, abs(v))
                        frame[4 + i * 2] = v.toByte()
                        frame[5 + i * 2] = (v shr 8).toByte()
                    }
                    output.write(frame)
                    if (++ticks % 4 == 0) main.post {
                        if (socket === s) level = (peak / 12000f).coerceAtMost(1f)
                    }
                }
            } catch (failure: Exception) {
                if (s.isConnected) android.util.Log.w("TouchMic", "Audio stopped: ${failure.javaClass.simpleName}")
            } finally {
                runCatching { recorder?.stop() }
                recorder?.release()
                runCatching { s.close() }
                main.post { abort(s, reason) }
            }
        }
    }
}
