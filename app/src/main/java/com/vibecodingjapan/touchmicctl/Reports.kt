package com.vibecodingjapan.touchmicctl

import kotlin.math.abs

object Reports {
    const val MOUSE = 1
    const val KEYBOARD = 2
    // Mouse: three buttons, relative X/Y, vertical wheel and Consumer AC Pan.
    // Keyboard: modifier bitmap, reserved byte, six key usages, LED output.
    val descriptor = """
        05 01 09 02 A1 01 85 01 09 01 A1 00
        05 09 19 01 29 03 15 00 25 01 95 03 75 01 81 02
        95 01 75 05 81 03
        05 01 09 30 09 31 09 38 15 81 25 7F 75 08 95 03 81 06
        05 0C 0A 38 02 95 01 81 06 C0 C0
        05 01 09 06 A1 01 85 02
        05 07 19 E0 29 E7 15 00 25 01 75 01 95 08 81 02
        95 01 75 08 81 03
        05 08 19 01 29 05 95 05 75 01 91 02 95 01 75 03 91 03
        05 07 19 00 29 65 15 00 25 65 75 08 95 06 81 00 C0
    """.trim().split(Regex("\\s+")).map { it.toInt(16).toByte() }.toByteArray()

    fun keyboard(k: Shortcut): ByteArray {
        val key = if (k.mods and FN != 0) fnKeys.getValue(k.key) else k.key
        val usage = if (key == MOD_ONLY) 0 else keyCodes.getValue(key)
        return byteArrayOf((k.mods and 255).toByte(), 0, usage.toByte(), 0, 0, 0, 0, 0)
    }

    fun mouse(button: Int, x: Int, y: Int, wheel: Int, pan: Int, send: (ByteArray) -> Unit) {
        val n = (maxOf(abs(x), abs(y), abs(wheel), abs(pan)) + 126) / 127
        val steps = maxOf(n, 1)
        for (i in 1..steps) {
            fun part(v: Int) = (v * i / steps - v * (i - 1) / steps).toByte()
            send(byteArrayOf(button.toByte(), part(x), part(y), part(wheel), part(pan)))
        }
    }
}
