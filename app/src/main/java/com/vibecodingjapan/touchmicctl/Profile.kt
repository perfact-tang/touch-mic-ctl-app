package com.vibecodingjapan.touchmicctl

import com.google.gson.*
import java.io.InputStream

enum class SystemType { macOS, Windows, Ubuntu }

const val CTRL = 1
const val SHIFT = 2
const val ALT = 4
const val META = 8
const val RIGHT_CTRL = 16
const val RIGHT_SHIFT = 32
const val RIGHT_ALT = 64
const val RIGHT_META = 128
const val FN = 256
const val MOD_ONLY = "Modifier"

fun modifiers(os: SystemType, words: android.content.res.Resources): Map<Int, String> {
    val mac = os == SystemType.macOS
    val system = when (os) {
        SystemType.macOS -> "⌘"
        SystemType.Windows -> "Win"
        SystemType.Ubuntu -> "Super"
    }
    return linkedMapOf(
        FN to "Fn",
        CTRL to words.getString(R.string.left_ctrl), ALT to if (mac) words.getString(R.string.left_option) else words.getString(R.string.left_alt),
        SHIFT to words.getString(R.string.left_shift), META to words.getString(R.string.left_system, system),
        RIGHT_CTRL to words.getString(R.string.right_ctrl), RIGHT_ALT to if (mac) words.getString(R.string.right_option) else words.getString(R.string.right_alt),
        RIGHT_SHIFT to words.getString(R.string.right_shift), RIGHT_META to words.getString(R.string.right_system, system)
    )
}

val fnKeys = mapOf("←" to "Home", "→" to "End", "↑" to "Page Up",
    "↓" to "Page Down", "Backspace" to "Delete", "Enter" to "Keypad Enter")


val keyCodes = buildMap {
    ('A'..'Z').forEachIndexed { i, c -> put(c.toString(), 4 + i) }
    "1234567890".forEachIndexed { i, c -> put(c.toString(), 30 + i) }
    listOf("Enter","Esc","Backspace","Tab","Space","-","=","[","]","\\","#",";","'","`",",",".","/","Caps Lock")
        .forEachIndexed { i, s -> put(s, 40 + i) }
    put("Keypad Enter", 88)
    put("Num Lock", 83)
    listOf("Keypad /","Keypad *","Keypad -","Keypad +").forEachIndexed { i, s -> put(s, 84+i) }
    for (i in 1..9) put("Keypad $i",88+i)
    put("Keypad 0",98)
    put("Keypad .",99)
    put("Menu",101)
    for (i in 1..12) put("F$i", 57 + i)
    listOf("Print Screen","Scroll Lock","Pause","Insert","Home","Page Up","Delete","End","Page Down","→","←","↓","↑")
        .forEachIndexed { i, s -> put(s, 70 + i) }
}

data class Shortcut(val label: String, val key: String, val mods: Int = 0, val repeat: Int = 1, val icon: String = "auto",
    val autoLabel: Boolean = false) {
    val nativeFn get() = mods and FN != 0 && key == MOD_ONLY
    fun valid(mac: Boolean): Boolean {
        if (mods !in 0..511 || repeat !in 1..20) return false
        if (nativeFn) return mac && mods == FN
        if (mods and FN != 0 && key !in fnKeys) return false
        return if (key == MOD_ONLY) mods != 0 else key in keyCodes
    }

    fun chord(os: SystemType, words: android.content.res.Resources) = buildList {
        modifiers(os, words).forEach { (flag, name) -> if (mods and flag != 0) add(name) }
        if (key != MOD_ONLY) add(key)
    }.joinToString(" + ")

}

fun defaults(os: SystemType): List<Shortcut> {
    val mod = if (os == SystemType.macOS) META else CTRL
    return listOf(Shortcut("复制","C",mod), Shortcut("粘贴","V",mod),
        Shortcut("撤销","Z",mod), Shortcut("回车","Enter"),
        Shortcut("退格","Backspace"), Shortcut("删除","Delete"),
        Shortcut("全选","A",mod), Shortcut("保存","S",mod)).map { it.copy(autoLabel = true) }
}

const val TEMPLATE = "default"
data class Profile(
    val address: String = TEMPLATE,
    val name: String = "默认配置",
    val os: SystemType = SystemType.macOS,
    val keys: List<Shortcut> = defaults(os),
    val speed: Int = 100,
    val natural: Boolean = true,
    val fourth: Int = 3
) {
    fun slot(position: Int) = if (position == 3) fourth else position
    val mac get() = os == SystemType.macOS
    fun switchTo(newOs: SystemType): Profile {
        if (newOs == os) return this
        val old = defaults(os)
        val fresh = defaults(newOs)
        return copy(os = newOs, keys = keys.mapIndexed { i, k ->
            when {
                k.mods == old[i].mods && k.key == old[i].key -> k.copy(mods = fresh[i].mods)
                else -> k
            }
        })
    }
}

object Backup {
    const val LIMIT = 512 * 1024
    const val MAX_PROFILES = 128
    private val id = Regex("([0-9A-F]{2}:){5}[0-9A-F]{2}")
    private val wifiId = Regex("wifi:[0-9a-f]{12,32}")
    private val gson = GsonBuilder().setPrettyPrinting().setStrictness(Strictness.STRICT).create()

    fun encode(items: Collection<Profile>): String {
        require(items.size in 1..MAX_PROFILES)
        return gson.toJson(mapOf("format" to "touchmic", "version" to 2, "profiles" to items))
    }

    fun read(stream: InputStream): List<Profile> {
        val bytes = ByteArray(LIMIT + 1)
        var size = 0
        while (size < bytes.size) {
            val n = stream.read(bytes, size, bytes.size - size)
            if (n < 0) break
            size += n
        }
        require(size in 1..LIMIT)
        return decode(bytes.decodeToString(0, size, throwOnInvalidSequence = true))
    }

    private fun JsonObject.str(key: String, limit: Int = 64): String {
        val v = getAsJsonPrimitive(key)
        require(v.isString)
        return v.asString.also { s ->
            require(s.isNotBlank() && s.length <= limit && s.none { it.isISOControl() })
        }
    }

    private fun JsonObject.int(key: String, range: IntRange): Int {
        val v = getAsJsonPrimitive(key)
        require(v.isNumber)
        return v.asString.toInt().also { require(it in range) }
    }

    fun decode(json: String): List<Profile> {
        val obj = gson.fromJson(json, JsonObject::class.java)
        require(obj.str("format") == "touchmic")
        val version = obj.int("version", 1..2)
        val items = obj.getAsJsonArray("profiles")
        require(items.size() in 1..MAX_PROFILES)
        val seen = mutableSetOf<String>()
        return items.map { item ->
            val p = item.asJsonObject
            val address = p.str("address")
            require((address == TEMPLATE || id.matches(address) || wifiId.matches(address)) && seen.add(address))
            val buttons = p.getAsJsonArray("keys")
            require(buttons.size() == if (version == 1) 4 else 8)
            val os = SystemType.valueOf(p.str("os"))
            val presets = defaults(os)
            val keys = buttons.mapIndexed { index, button ->
                val k = button.asJsonObject
                val key = k.str("key")
                val icon = if (version == 1) "auto" else k.str("icon", 32)
                require(icon == "auto" || icon in shortcutIcons)
                val label = k.str("label", 12)
                val mods = k.int("mods", 0..511)
                val preset = presets[index]
                // Older files have Chinese preset labels and no autoLabel flag.
                val autoLabel = label == preset.label && if (k.has("autoLabel")) {
                    k.getAsJsonPrimitive("autoLabel").also { require(it.isBoolean) }.asBoolean
                } else key == preset.key && mods == preset.mods
                Shortcut(label, key, mods, k.int("repeat", 1..20), icon, autoLabel).also {
                    require(it.valid(mac = true)) // Preserve Mac-only Fn when switching platforms.
                }
            }
            val natural = p.getAsJsonPrimitive("natural")
            require(natural.isBoolean)
            Profile(address, p.str("name", 128), os,
                keys + presets.drop(keys.size), p.int("speed", 25..250), natural.asBoolean,
                if (version == 1) 3 else p.int("fourth", 3..7))
        }
    }
}
