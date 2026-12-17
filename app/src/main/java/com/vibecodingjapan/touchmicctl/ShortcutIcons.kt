package com.vibecodingjapan.touchmicctl

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.*
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.*
import androidx.compose.ui.window.Dialog

// Stable identifiers in JSON, independent of the drawable and UI language.
val shortcutIcons by lazy {
    with(Icons.Rounded) {
        linkedMapOf(
            "keyboard" to (R.string.keyboard to Keyboard), "copy" to (R.string.copy to ContentCopy),
            "paste" to (R.string.paste to ContentPaste), "cut" to (R.string.cut to ContentCut),
            "undo" to (R.string.undo to Icons.AutoMirrored.Rounded.Undo),
            "redo" to (R.string.redo to Icons.AutoMirrored.Rounded.Redo),
            "return" to (R.string.enter to Icons.AutoMirrored.Rounded.KeyboardReturn),
            "backspace" to (R.string.backspace to Icons.AutoMirrored.Rounded.Backspace),
            "delete" to (R.string.delete to DeleteOutline), "save" to (R.string.save to Save),
            "select" to (R.string.select_all to SelectAll), "search" to (R.string.search to Search),
            "folder" to (R.string.folder to FolderOpen), "home" to (R.string.home to Home),
            "window" to (R.string.window to WebAsset), "screen" to (R.string.display to DesktopWindows),
            "camera" to (R.string.screenshot to PhotoCamera), "edit" to (R.string.edit to Edit),
            "add" to (R.string.add to AddCircleOutline), "close" to (R.string.close to Close),
            "play" to (R.string.play to PlayArrow), "pause" to (R.string.pause to Pause),
            "next" to (R.string.next to SkipNext), "mute" to (R.string.mute to Icons.AutoMirrored.Rounded.VolumeOff),
            "mic" to (R.string.microphone to Mic), "send" to (R.string.send to Icons.AutoMirrored.Rounded.Send),
            "lock" to (R.string.lock to Lock), "star" to (R.string.favorite to Star),
            "heart" to (R.string.like to Favorite), "bolt" to (R.string.bolt to Bolt),
            "code" to (R.string.code to Code), "done" to (R.string.done to Check)
        )
    }
}

@Composable
fun ShortcutSymbol(k: Shortcut, os: SystemType, color: Color = White) {
    val custom = shortcutIcons[k.icon]?.second
    val single = when {
        k.mods == 0 -> if (k.key.startsWith("Keypad ")) "N " + caption(k.key) else caption(k.key)
        k.key == MOD_ONLY -> modifiers(os, LocalWords.current)[k.mods]
        else -> null
    }
    if (custom != null || single == null) {
        Icon(custom ?: Icons.Rounded.Keyboard, null, Modifier.size(23.dp), tint = color)
    } else {
        Text(single, fontWeight = FontWeight.SemiBold, maxLines = 1, color = color,
            fontSize = when { single.length > 4 -> 12.sp; single.length > 2 -> 15.sp; else -> 21.sp },
            lineHeight = 23.sp)
    }
}

@Composable
fun IconSelector(k: Shortcut, os: SystemType, select: (String) -> Unit) {
    var open by remember { mutableStateOf(false) }
    OutlinedButton(onClick = { open = true }, shape = RoundedCornerShape(12.dp),
        contentPadding = PaddingValues(horizontal = 12.dp), modifier = Modifier.height(55.dp)) {
        ShortcutSymbol(k, os, Lime)
        Spacer(Modifier.width(8.dp))
        Text(tr(R.string.icon))
    }
    if (open) Dialog(onDismissRequest = { open = false }) {
        Surface(shape = RoundedCornerShape(24.dp), color = Panel) {
            Column(Modifier.verticalScroll(rememberScrollState()).padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(tr(R.string.choose_icon), Modifier.weight(1f), fontSize = 20.sp, fontWeight = FontWeight.Bold)
                    IconButton({ open = false }) { Icon(Icons.Rounded.Close, tr(R.string.close)) }
                }
                OutlinedButton({ select("auto"); open = false }, modifier = Modifier.fillMaxWidth()) {
                    Text(if (k.icon == "auto") tr(R.string.auto_active) else tr(R.string.auto_restore))
                }
                shortcutIcons.entries.chunked(4).forEach { row ->
                    Row(horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                        row.forEach { (id, item) ->
                            val selected = k.icon == id
                            val color = if (selected) Ink else White
                            Column(Modifier.weight(1f).clip(RoundedCornerShape(11.dp))
                                .background(if (selected) Lime else KeyCap)
                                .clickable { select(id); open = false }.padding(vertical = 8.dp),
                                horizontalAlignment = Alignment.CenterHorizontally) {
                                Icon(item.second, null, tint = color, modifier = Modifier.size(21.dp))
                                Text(tr(item.first), fontSize = 10.sp, lineHeight = 17.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, color = color)
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun FourthPicker(app: MainActivity) {
    val p = app.profile
    Text(tr(R.string.switcher_hint), color = Grey, fontSize = 13.sp)
    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        for (i in 3..7) {
            val k = p.keys[i]
            val selected = p.fourth == i
            val color = if (selected) Ink else White
            Column(Modifier.weight(1f).clip(RoundedCornerShape(13.dp))
                .background(if (selected) Lime else KeyCap)
                .combinedClickable(onLongClick = { app.edit(i) }, onClick = {
                    if (app.save(p.copy(fourth = i))) app.page = null
                }).padding(vertical = 11.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text("${i+1}", color = color, fontSize = 12.sp)
                Box(Modifier.height(26.dp), contentAlignment = Alignment.Center) { ShortcutSymbol(k, p.os, color) }
                Text(k.displayName(i), fontSize = 12.sp, maxLines = 1, color = color, overflow = TextOverflow.Ellipsis)
            }
        }
    }
    TextButton({ app.page = Page.SETTINGS }) { Text(tr(R.string.edit_all)) }
}
