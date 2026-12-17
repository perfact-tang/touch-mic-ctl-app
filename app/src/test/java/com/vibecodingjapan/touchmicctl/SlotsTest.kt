package com.vibecodingjapan.touchmicctl

import com.google.gson.JsonParser
import org.junit.Assert.*
import org.junit.Test

class SlotsTest {
    @Test fun migrateOldSlots() {
        val profile = Profile()
        val root = JsonParser.parseString(Backup.encode(listOf(profile))).asJsonObject
        root.addProperty("version", 1)
        val entry = root.getAsJsonArray("profiles")[0].asJsonObject
        entry.remove("fourth")
        val keys = entry.getAsJsonArray("keys")
        while (keys.size() > 4) keys.remove(4)
        keys.forEach { it.asJsonObject.remove("icon"); it.asJsonObject.remove("autoLabel") }
        keys[2].asJsonObject.addProperty("label", "我的键")
        val restored = Backup.decode(root.toString()).single()
        assertEquals("我的键", restored.keys[2].label)
        assertTrue(restored.keys[0].autoLabel)
        assertFalse(restored.keys[2].autoLabel)
        assertEquals(8, restored.keys.size)
        assertEquals(3,restored.fourth)
        assertEquals(profile.keys.drop(4),restored.keys.drop(4))
    }

    @Test fun explicitNamesStayFixedInAllLanguages() {
        val p = Profile()
        val keys = p.keys.toMutableList()
        keys[0] = keys[0].copy(autoLabel = false)
        keys[1] = keys[1].copy(key = "X")
        val updated = p.copy(keys = keys)
        assertEquals(updated, Backup.decode(Backup.encode(listOf(updated))).single())
    }

    @Test fun perHostSelectionAndIcons() {
        val p = Profile(os=SystemType.Ubuntu, fourth=7)
        val keys = p.keys.toMutableList()
        keys[7] = keys[7].copy(icon="star",repeat=20)
        val items = listOf(p.copy(keys=keys),Profile("01:02:03:04:05:06"))
        val json = Backup.encode(items)
        val loaded = Backup.decode(json)
        assertEquals(items,loaded)
        assertEquals(listOf(0,1,2,7),(0..3).map(loaded[0]::slot))
        assertEquals(3,loaded[1].slot(3))
        assertThrows(IllegalArgumentException::class.java) { Backup.decode(json.replace("star","fake")) }
        assertThrows(IllegalArgumentException::class.java) { Backup.decode(json.replace("\"fourth\": 7","\"fourth\": 8")) }
        assertEquals(serviceId(SystemType.macOS),serviceId(SystemType.Ubuntu))
        assertNotEquals(serviceId(SystemType.Windows),serviceId(SystemType.Ubuntu))
    }
}
