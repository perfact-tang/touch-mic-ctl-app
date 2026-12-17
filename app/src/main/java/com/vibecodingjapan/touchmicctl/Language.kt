package com.vibecodingjapan.touchmicctl

import android.content.Context
import android.content.res.Configuration
import android.content.res.Resources
import androidx.annotation.StringRes
import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Language
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.util.Locale

val languageOptions = linkedMapOf("" to "", "zh" to "简体中文", "ja" to "日本語", "en" to "English")

// Only localize TouchMic. Restarting the activity would tear down the Bluetooth session.
fun Context.localizedResources(choice: String): Resources {
    val language = choice.ifEmpty { resources.configuration.locales[0].language }
    val locale = when (language) {
        "ja" -> Locale.JAPANESE
        "zh" -> Locale.SIMPLIFIED_CHINESE
        else -> Locale.ENGLISH
    }
    return createConfigurationContext(Configuration().apply { setLocale(locale) }).resources
}

val LocalWords = staticCompositionLocalOf<Resources> { error("Missing language context") }

@Composable
fun tr(@StringRes id: Int, vararg args: Any?): String = LocalWords.current.getString(id, *args)

@Composable
fun Profile.displayName() = if (address == TEMPLATE) tr(R.string.default_profile) else name

// Keep v1/v2 backups, device names and user-defined shortcut text independent of UI language.
private val presetNames = listOf(R.string.copy, R.string.paste, R.string.undo, R.string.enter,
    R.string.backspace, R.string.delete, R.string.select_all, R.string.save)

@Composable
fun Shortcut.displayName(index: Int): String = if (autoLabel) tr(presetNames[index]) else label

@Composable
fun LanguagePicker(app: MainActivity) {
    var open by remember { mutableStateOf(false) }
    val system = tr(R.string.follow_system)
    val label = languageOptions.getValue(app.language).ifEmpty { system }
    Column {
        OutlinedButton(onClick = { open = !open }, modifier = Modifier.fillMaxWidth()) {
            Icon(Icons.Rounded.Language, null, modifier = Modifier.size(19.dp))
            Spacer(Modifier.width(10.dp))
            Text(tr(R.string.language), modifier = Modifier.weight(1f))
            Text(label)
        }
        if (open) {
            for ((code, title) in languageOptions) {
                TextButton(onClick = { app.chooseLanguage(code); open = false },
                    modifier = Modifier.fillMaxWidth()) {
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                        RadioButton(selected = app.language == code, onClick = null)
                        Spacer(Modifier.width(12.dp))
                        Text(title.ifEmpty { system }, fontSize = 16.sp, color = White)
                    }
                }
            }
        }
    }
}
