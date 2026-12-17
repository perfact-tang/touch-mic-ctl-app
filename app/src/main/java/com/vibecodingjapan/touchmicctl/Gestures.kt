package com.vibecodingjapan.touchmicctl

import kotlin.math.*

data class Point(val x: Float, val y: Float) {
    operator fun minus(p: Point) = Point(x - p.x, y - p.y)
    val length get() = hypot(x, y)
}

interface InputSink {
    fun mouse(button: Int = 0, x: Int = 0, y: Int = 0, wheel: Int = 0, pan: Int = 0)
    fun key(shortcut: Shortcut)
}

// Coordinates are in dp. Commit to one gesture until every finger has lifted.
class Gestures(private val profile: Profile, private val out: InputSink) {
    private enum class Mode { WAIT, MOVE, DRAG, SCROLL, PINCH, DONE }
    private var mode = Mode.WAIT
    private var count = 0
    private var start = Point(0f,0f)
    private var last = start
    private var initialSpan = 0f
    private var lastSpan = 0f
    private var began = 0L
    private var remainderX = 0f
    private var remainderY = 0f
    private var lifting = false

    fun down(points: List<Point>, time: Long) {
        if (points.size == 1) {
            cancel()
            began = time
        }
        if (lifting || mode == Mode.DONE) return
        if (mode == Mode.DRAG) out.mouse()
        count = points.size
        start = center(points)
        last = start
        initialSpan = span(points)
        lastSpan = initialSpan
        remainderX = 0f
        remainderY = 0f
        mode = if (count > 4) Mode.DONE else Mode.WAIT
    }

    fun hold(): Boolean {
        if (!lifting && mode == Mode.WAIT && count in 1..2) {
            mode = Mode.DRAG
            out.mouse(button = 1)
            return true
        }
        return false
    }

    fun move(points: List<Point>) {
        if (lifting || count == 0 || count != points.size || mode == Mode.DONE) return
        val here = center(points)
        val delta = here - start
        val span = span(points)
        if (mode == Mode.WAIT) {
            mode = when {
                count >= 3 && delta.length >= 48 -> {
                    out.key(swipe(count, delta))
                    Mode.DONE
                }
                count == 1 && delta.length >= 4 -> Mode.MOVE
                count == 2 && abs(span - initialSpan) > max(10f, delta.length * 1.2f) -> Mode.PINCH
                count == 2 && delta.length >= 8 -> Mode.SCROLL
                else -> return
            }
        }
        val step = here - last
        last = here
        when (mode) {
            Mode.MOVE, Mode.DRAG -> {
                val speed = profile.speed / 100f * (1.25f + min(step.length / 14f, 1.6f))
                accumulate(step.x * speed, step.y * speed) { dx, dy ->
                    out.mouse(if (mode == Mode.DRAG) 1 else 0, dx, dy)
                }
            }
            Mode.SCROLL -> {
                // macOS normally reverses the wheel at the OS level.
                val factor = if (profile.natural.xor(profile.mac)) 1f / 14 else -1f / 14
                accumulate(-step.x * factor, step.y * factor) { dx, dy ->
                    out.mouse(wheel = dy, pan = dx)
                }
            }
            Mode.PINCH -> {
                val ticks = ((span - lastSpan) / 22f).toInt().coerceIn(-3,3)
                if (ticks != 0) {
                    lastSpan += ticks * 22
                    out.key(Shortcut("缩放", if (ticks > 0) "=" else "-",
                        if (profile.mac) META else CTRL, abs(ticks)))
                }
            }
            else -> Unit
        }
    }

    private fun accumulate(dx: Float, dy: Float, send: (Int, Int) -> Unit) {
        remainderX += dx
        remainderY += dy
        val x = remainderX.toInt()
        val y = remainderY.toInt()
        remainderX -= x
        remainderY -= y
        if (x != 0 || y != 0) send(x, y)
    }

    private fun swipe(n: Int, d: Point): Shortcut {
        val mac = profile.mac
        val right = d.x > 0
        val horizontal = abs(d.x) > abs(d.y)
        return when {
            horizontal && n == 3 -> Shortcut("切换应用","Tab",
                (if (mac) META else ALT) or (if (right) 0 else SHIFT))
            horizontal && profile.os == SystemType.Ubuntu ->
                Shortcut("切换工作区", if (right) "Page Down" else "Page Up", META)
            profile.os == SystemType.Ubuntu && d.y < 0 -> Shortcut("活动概览", MOD_ONLY, META)
            profile.os == SystemType.Ubuntu -> Shortcut("显示桌面","D", META)
            horizontal -> Shortcut("切换桌面",if (right) "→" else "←", if (mac) CTRL else META or CTRL)
            d.y < 0 && mac -> Shortcut("调度中心","↑",CTRL)
            d.y < 0 -> Shortcut("任务视图","Tab",META)
            n == 3 && mac -> Shortcut("应用窗口","↓",CTRL)
            mac -> Shortcut("显示桌面","F11")
            else -> Shortcut("显示桌面","D",META)
        }
    }

    fun up(final: Boolean, time: Long) {
        lifting = true
        if (mode == Mode.DRAG) {
            out.mouse()
            mode = Mode.DONE
        }
        if (final) {
            if (mode == Mode.WAIT && count in 1..2 && time - began in 0..320) {
                out.mouse(button = count)
                out.mouse()
            }
            cancel()
        }
    }

    fun cancel() {
        if (mode == Mode.DRAG) out.mouse()
        mode = Mode.WAIT
        count = 0
        lifting = false
    }

    private fun center(p: List<Point>) = Point(p.sumOf { it.x.toDouble() }.toFloat() / p.size,
        p.sumOf { it.y.toDouble() }.toFloat() / p.size)
    private fun span(p: List<Point>) = if (p.size == 2) (p[0] - p[1]).length else 0f
}
