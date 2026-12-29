package com.vibecodingjapan.touchmicctl

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.*

@Composable
fun TextComposer(app: MainActivity) {
    val focus = remember { FocusRequester() }
    val wide = LocalConfiguration.current.orientation == android.content.res.Configuration.ORIENTATION_LANDSCAPE
    val busy = app.commands.busy
    val connected = app.connected
    val bytes = app.draft.encodeToByteArray().size
    val valid = bytes in 1..CommandProtocol.MAX_BYTES && '\u0000' !in app.draft
    Column(verticalArrangement = Arrangement.spacedBy(if (wide) 5.dp else 10.dp)) {
        if (connected && !wide) Text(tr(R.string.recipient, app.profile.name), color = Amber, fontSize = 14.sp)
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            OutlinedTextField(value = app.draft, onValueChange = {
                app.draft = it
                app.sendError = 0
            }, placeholder = { Text(if (wide) tr(R.string.input_wide) else tr(R.string.placeholder), fontSize = 14.sp) },
                textStyle = MaterialTheme.typography.bodyMedium.copy(fontSize = 15.sp, lineHeight = 21.sp),
                minLines = if (wide) 1 else 6, maxLines = if (wide) 3 else 9, readOnly = busy,
                modifier = Modifier.weight(1f).focusRequester(focus),
                colors = OutlinedTextFieldDefaults.colors(focusedBorderColor = Amber, cursorColor = Amber))
            if (wide && connected) SendButton(app, valid, Modifier)
        }
        val warning = when {
            app.draft.isNotEmpty() && !valid -> tr(R.string.invalid_text)
            else -> if (app.sendError != 0) tr(app.sendError) else ""
        }
        if (warning.isNotEmpty()) Text(warning, color = Coral, fontSize = 13.sp)
        Text(tr(R.string.clipboard_warning), color = Grey,
            fontSize = 13.sp, lineHeight = 19.sp)
        if (!connected) {
            Button(onClick = app::startBluetooth, modifier = Modifier.fillMaxWidth()) { Text(tr(R.string.connect)) }
        } else {
            if (!wide) SendButton(app, valid, Modifier.fillMaxWidth())
            OutlinedButton(
                onClick = app::pickAndSendImage,
                enabled = !busy,
                modifier = Modifier.fillMaxWidth()
            ) {
                Icon(Icons.Rounded.Image, null, Modifier.size(18.dp))
                Spacer(Modifier.width(8.dp))
                Text(tr(R.string.send_image))
            }
            Text(tr(R.string.send_image_hint), color = Grey, fontSize = 12.sp, lineHeight = 18.sp)
        }
    }
    LaunchedEffect(Unit) { if (connected) focus.requestFocus() }
}

@Composable
private fun SendButton(app: MainActivity, valid: Boolean, modifier: Modifier) {
    val busy = app.commands.busy
    Button(onClick = app::sendText, enabled = valid && !busy,
        colors = ButtonDefaults.buttonColors(containerColor = Amber, contentColor = Ink),
        modifier = modifier) {
        if (busy) CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp)
        else Icon(Icons.Rounded.Keyboard, null, Modifier.size(20.dp))
        Spacer(Modifier.width(8.dp))
        Text(if (busy) tr(R.string.sending) else tr(R.string.send))
    }
}

private val mainRows = listOf(
    "1234567890".map { it.toString() },
    "QWERTYUIOP".map { it.toString() },
    "ASDFGHJKL".map { it.toString() },
    "ZXCVBNM".map { it.toString() } + "Backspace",
    listOf("Tab", "Space", "Enter", "←", "↑", "↓", "→")
)
private val moreRows = listOf(
    (1..6).map { "F$it" }, (7..12).map { "F$it" },
    listOf("Esc","Caps Lock","Insert","Delete","Home","End"),
    listOf("Page Up","Page Down","Menu","Pause","Print Screen","Scroll Lock"),
    listOf("`","-","=","[","]","\\","#",";","'",",",".","/")
)
private val numRows = listOf(
    listOf("Num Lock","Keypad /","Keypad *","Keypad -"),
    listOf("Keypad 7","Keypad 8","Keypad 9","Keypad +"),
    listOf("Keypad 4","Keypad 5","Keypad 6","Keypad Enter"),
    listOf("Keypad 1","Keypad 2","Keypad 3","Keypad 0","Keypad .")
)

@Composable
fun caption(k: String) = when (k) {
    "Backspace" -> "⌫"
    "Space" -> tr(R.string.space)
    "Enter" -> "↵"
    "Caps Lock" -> "Caps"
    "Page Down" -> "PgDn"
    "Page Up" -> "PgUp"
    "Print Screen" -> "PrtSc"
    "Scroll Lock" -> "ScrLk"
    "Num Lock" -> "Num"
    "Delete" -> "Del"
    "Insert" -> "Ins"
    else -> k.removePrefix("Keypad ")
}

@Composable
private fun RowScope.KeyFace(name: String, label: String, active: Boolean, width: Float = 1f, press: () -> Unit) {
    val shape = RoundedCornerShape(7.dp)
    Box(Modifier.weight(width).height(41.dp).clip(shape)
        .background(if (active) Lime else KeyCap)
        .border(1.dp, if (active) Lime else Hairline, shape)
        .semantics { contentDescription = name; selected = active }
        .clickable(onClick = press), contentAlignment = Alignment.Center) {
        Text(label, fontSize = if (label.length > 3) 12.sp else 15.sp, maxLines = 1,
            color = if (active) Ink else White, fontWeight = FontWeight.Medium)
    }
}

@Composable
fun ShortcutKeyboard(k: Shortcut, os: SystemType, update: (Shortcut) -> Unit) {
    val mac = os == SystemType.macOS
    var tab by remember { mutableIntStateOf(0) }
    val flags = modifiers(os, LocalWords.current)
    val fn = k.mods and FN != 0
    val rows = when (tab) { 0 -> mainRows; 1 -> moreRows; else -> numRows }
    Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(k.chord(os, LocalWords.current).ifEmpty { tr(R.string.choose_key) }, Modifier.weight(1f), color = Lime,
                fontWeight = FontWeight.SemiBold, fontSize = 16.sp)
            TextButton({ update(k.copy(key = MOD_ONLY, mods = 0)) }) { Text(tr(R.string.clear)) }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(5.dp)) {
            listOf(tr(R.string.main_keys),tr(R.string.function_keys),tr(R.string.numpad)).forEachIndexed { i, label ->
                KeyFace(label, label, tab == i) { tab = i }
            }
        }
        Spacer(Modifier.height(2.dp))
        rows.forEachIndexed { i, row ->
            val indent = if (tab == 0) when (i) { 2 -> 13.dp; 3 -> 23.dp; else -> 0.dp } else 0.dp
            Row(Modifier.fillMaxWidth().padding(horizontal = indent), horizontalArrangement = Arrangement.spacedBy(3.dp)) {
                row.forEach { name ->
                    KeyFace(name, caption(name), k.key == name, if (name == "Space") 2.6f else 1f) {
                        update(k.copy(key = if (k.key == name) MOD_ONLY else name))
                    }
                }
            }
        }
        HorizontalDivider(Modifier.padding(vertical = 4.dp), color = Hairline)
        val order = if (mac) listOf(CTRL, ALT, META, SHIFT) else listOf(CTRL, META, ALT, SHIFT)
        for (side in 0..1) {
            Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                for (bit in order.map { it shl (4 * side) } + if (side == 0) listOf(FN) else emptyList()) {
                    val label = flags.getValue(bit)
                    KeyFace(label, label, k.mods and bit != 0) {
                        val clear = bit == FN && !fn && k.key !in fnKeys
                        update(k.copy(mods = if (clear) FN else k.mods xor bit,
                            key = if (clear) MOD_ONLY else k.key))
                    }
                }
            }
        }
        Spacer(Modifier.height(2.dp))
        Text(when {
            k.nativeFn && mac && k.mods == FN -> tr(R.string.fn_help)
            fn && k.key !in fnKeys -> tr(R.string.fn_combos)
            fn -> tr(R.string.fn_mapping, fnKeys[k.key])
            else -> tr(R.string.key_hint)
        }, color = if (fn && !k.valid(mac)) Coral else Grey, fontSize = 12.sp, lineHeight = 17.sp)
    }
}
