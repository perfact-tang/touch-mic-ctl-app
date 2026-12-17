package com.vibecodingjapan.touchmicctl

import java.io.ByteArrayOutputStream
import java.io.DataInputStream
import org.junit.Assert.*
import org.junit.Test

class InputTest {
    @Test fun modifierReports() {
        fun bytes(mods: Int, key: String = MOD_ONLY) =
            Reports.keyboard(Shortcut("key", key, mods)).map { it.toInt() and 255 }
        assertEquals(listOf(8,0,0,0,0,0,0,0),bytes(META))
        assertEquals(listOf(128,0,0,0,0,0,0,0),bytes(RIGHT_META))
        assertEquals(listOf(240,0,6,0,0,0,0,0),bytes(240,"C"))
        assertEquals(bytes(RIGHT_SHIFT,"End"),bytes(FN or RIGHT_SHIFT,"→"))
        assertFalse(Shortcut("Fn","C",FN).valid(true))
        assertFalse(Shortcut("none",MOD_ONLY).valid(true))
    }

    @Test fun backupNativeFnAndSides() {
        val fn = Shortcut("Fn",MOD_ONLY,FN,2)
        assertFalse(fn.valid(false))
        val p = Profile(keys = listOf(fn,Shortcut("右",MOD_ONLY,RIGHT_META),
            Shortcut("组合","↑",FN or RIGHT_CTRL),Shortcut("数字","Keypad 9")) + defaults(SystemType.macOS).drop(4))
        for (profile in listOf(p,p.switchTo(SystemType.Windows))) {
            assertEquals(profile,Backup.decode(Backup.encode(listOf(profile))).single())
        }
        assertEquals(p,p.switchTo(SystemType.Windows).switchTo(SystemType.macOS))
    }

    @Test fun utf8AndLimits() {
        for (text in listOf("你好\nテスト 😁","a".repeat(16384))) {
            val out = ByteArrayOutputStream()
            val result = CommandProtocol.exchange("TMC1INP!TMC1PST!".byteInputStream(),out,text,1)
            assertEquals(CommandProtocol.STAGED,result)
            val sent = DataInputStream(out.toByteArray().inputStream())
            assertEquals("TMC1TXT!",ByteArray(8).also { sent.readFully(it) }.decodeToString())
            assertEquals(text.encodeToByteArray().size,sent.readInt())
            assertEquals(text,sent.readBytes().decodeToString())
        }
        for (text in listOf("", "a\u0000b","中".repeat(5500))) {
            assertThrows(IllegalArgumentException::class.java) {
                CommandProtocol.exchange("".byteInputStream(),ByteArrayOutputStream(),text,1)
            }
        }
    }

    @Test fun handshakeBeforeContent() {
        val out = ByteArrayOutputStream()
        assertThrows(IllegalStateException::class.java) {
            CommandProtocol.exchange("TMC1RDY!".byteInputStream(),out,"private",1)
        }
        assertEquals("TMC1TXT!",out.toString())
        out.reset()
        assertEquals(CommandProtocol.DENIED,
            CommandProtocol.exchange("TMC1INP!TMC1AX!!".byteInputStream(),out,null,3))
        assertEquals("TMC1FUN!\u0003",out.toString())
    }
}
