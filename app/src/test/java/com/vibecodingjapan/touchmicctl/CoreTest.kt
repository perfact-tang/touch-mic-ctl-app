package com.vibecodingjapan.touchmicctl

import org.junit.Assert.*
import org.junit.Test

class CoreTest {
    private val mouse = mutableListOf<List<Int>>()
    private val keys = mutableListOf<Shortcut>()
    private val sink = object : InputSink {
        override fun mouse(button: Int, x: Int, y: Int, wheel: Int, pan: Int) {
            mouse.add(listOf(button,x,y,wheel,pan))
        }
        override fun key(shortcut: Shortcut) { keys += shortcut }
    }
    private val g = Gestures(Profile(),sink)
    private fun points(n: Int, dx: Int = 0, dy: Int = 0, gap: Int = 40) =
        List(n) { Point((it * gap + dx).toFloat(), dy.toFloat()) }

    @Test fun taps() {
        g.down(points(1),0)
        g.up(true,90)
        g.down(points(1),200)
        g.down(points(2),210)
        g.up(false,245)
        g.move(points(1, 100))
        g.up(true,300)
        assertEquals(listOf(1,0,2,0),mouse.map { it[0] })
    }

    @Test fun holdDragReleaseAndCancel() {
        for (n in 1..2) {
            mouse.clear()
            g.down(points(n),0)
            g.hold()
            g.move(points(n,30))
            if (n == 1) g.cancel() else g.up(false,500)
            g.up(true,550)
            assertEquals(listOf(1,1,0), mouse.map { it[0] })
            assertTrue(mouse[1][1] > 0)
        }
    }

    @Test fun moveDoesNotBecomeHoldOrTap() {
        g.down(points(1),0)
        g.move(points(1,12))
        g.hold()
        g.up(true,120)
        assertEquals(1,mouse.size)
        assertEquals(0,mouse.first().first())
    }

    @Test fun pinchLocksUntilLift() {
        g.down(points(2),0)
        g.move(points(2,-22,gap=84))
        g.move(points(2,-22,100,gap=84))
        g.move(points(2,0,100,gap=40))
        g.up(true,150)
        assertTrue(mouse.isEmpty())
        assertEquals(listOf("=","-"),keys.map { it.key })
        assertEquals(listOf(2,2), keys.map { it.repeat })
    }

    @Test fun scrollTwoAxesAndReverse() {
        for (natural in listOf(true,false)) {
            val gesture = Gestures(Profile(natural=natural),sink)
            gesture.down(points(2),0)
            gesture.move(points(2,28,14))
            gesture.up(true,90)
        }
        assertEquals(listOf(-1,1),mouse.map { it[3] })
        assertEquals(listOf(2,-2),mouse.map { it[4] })
        assertTrue(keys.isEmpty())
    }

    @Test fun swipeFiresOnceAndUsesOS() {
        for (os in SystemType.entries) {
            val gestures = Gestures(Profile(os=os),sink)
            for (n in 3..4) {
                for ((x,y) in listOf(60 to 0, -60 to 0, 0 to 60, 0 to -60)) {
                    gestures.down(points(n),0)
                    gestures.move(points(n,x,y))
                    gestures.move(points(n,x*2,y*2))
                    gestures.up(false,70)
                    gestures.up(true,120)
                }
            }
        }
        assertTrue(mouse.isEmpty())
        assertEquals(24,keys.size)
        assertEquals(META,keys[0].mods)
        assertEquals(ALT,keys[8].mods)
        assertEquals(CTRL or META, keys[12].mods)
        assertEquals("Tab",keys[15].key)
        assertEquals(MOD_ONLY,keys.last().key)
    }

    @Test fun mouseDeltasSplitWithoutWrapping() {
        val reports = mutableListOf<ByteArray>()
        Reports.mouse(1,438,-400,3,1) { reports.add(it) }
        assertTrue(reports.all { it.size == 5 && it[0].toInt() == 1 })
        assertEquals(listOf(438,-400,3,1),(1..4).map { i -> reports.sumOf { it[i].toInt() } })
    }

    @Test fun keyboardReportAndModifiers() {
        val action = Shortcut("截屏","4",META or SHIFT)
        assertArrayEquals(byteArrayOf(10,0,33,0,0,0,0,0),Reports.keyboard(action))
        assertEquals(40,keyCodes["Enter"])
        assertEquals(82,keyCodes["↑"])
        assertEquals(68,keyCodes["F11"])
        val keys = defaults(SystemType.macOS).toMutableList()
        keys[1] = action
        val pc = Profile(keys=keys).switchTo(SystemType.Windows)
        assertEquals(CTRL,pc.keys[0].mods)
        assertEquals(action,pc.keys[1])
    }

    @Test fun backupRoundTripAllAndIndividual() {
        val all = listOf(Profile(), Profile("11:22:33:44:55:66","书房",SystemType.Windows),
            Profile("55:66:77:88:99:00","Mac",speed=175,natural=false))
        for (selection in listOf(all, all.takeLast(1))) {
            val encoded = Backup.encode(selection)
            assertEquals(selection,Backup.read(encoded.byteInputStream()))
        }
    }

    @Test fun rejectsBadInput() {
        val json = Backup.encode(listOf(Profile()))
        for (bad in listOf(
            json.replace("\"repeat\": 1", "\"repeat\": 21"),
            json.replace("\"mods\": 8", "\"mods\": -1"),
            json.replace("\"speed\": 100", "\"speed\": 2.2"),
            json.replace("\"version\": 2", "\"version\": 3"),
            json.replace("\"key\": \"C\"", "\"key\": \"unknown\""),
            json.replace("\"default\"","\"abc\""),json.dropLast(1),
            Backup.encode(listOf(Profile(),Profile())), " ".repeat(Backup.LIMIT) + json
        )) assertTrue(runCatching { Backup.read(bad.byteInputStream()) }.isFailure)
    }
}
