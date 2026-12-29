package com.vibecodingjapan.touchmicctl

import android.content.Context
import android.content.Intent
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.FileProvider
import kotlinx.coroutines.*
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import java.util.Locale
import kotlin.math.roundToInt

object AppUpdateConfig {
    const val BASE_URL = "https://touch-mic-ctl-app.web.app"
    const val LATEST_METADATA_URL = "$BASE_URL/app_releases/latest.json"
    const val UPDATES_CACHE_SUBDIR = "updates"
    const val MAX_METADATA_BYTES = 256 * 1024
}

data class AppReleaseInfo(
    val versionCode: Int,
    val versionName: String,
    val apkPath: String = "",
    val downloadUrl: String = "",
    val sha256: String = "",
    val releaseNotes: String = "",
    val releaseNotesZh: String = "",
    val releaseNotesJa: String = "",
    val releaseNotesEn: String = "",
) {
    fun localizedNotes(langCode: String): String {
        val code = langCode.lowercase(Locale.US)
        val specific = when {
            code.startsWith("zh") -> releaseNotesZh
            code.startsWith("ja") -> releaseNotesJa
            code.startsWith("en") -> releaseNotesEn
            else -> ""
        }
        return specific.ifBlank { releaseNotes }
    }
}

sealed interface AppUpdateDialogStage {
    data object None : AppUpdateDialogStage
    data object Checking : AppUpdateDialogStage
    data class UpToDate(val currentVersionName: String, val currentVersionCode: Int) : AppUpdateDialogStage
    data class UpdateAvailable(val release: AppReleaseInfo) : AppUpdateDialogStage
    data class Downloading(
        val release: AppReleaseInfo,
        val progress: Float,
        val bytesTransferred: Long,
        val totalBytes: Long,
    ) : AppUpdateDialogStage
    data class InstallPermissionRequired(val release: AppReleaseInfo, val apkFilePath: String) : AppUpdateDialogStage
    data class ReadyToInstall(val release: AppReleaseInfo, val apkFilePath: String) : AppUpdateDialogStage
    data class Error(
        val messageRes: Int,
        val retryRelease: AppReleaseInfo? = null,
    ) : AppUpdateDialogStage
}

internal fun resolveApkDownloadUrl(release: AppReleaseInfo, baseUrl: String = AppUpdateConfig.BASE_URL): String {
    val direct = release.downloadUrl.trim()
    if (direct.startsWith("https://") || direct.startsWith("http://")) return direct
    val trimmed = release.apkPath.trim().trimStart('/')
    val rel = when {
        trimmed.isNotEmpty() -> if (trimmed.contains('/')) trimmed else "app_releases/$trimmed"
        else -> "app_releases/TouchMic-${release.versionName}-preview.apk"
    }
    return "${baseUrl.trimEnd('/')}/$rel"
}

internal fun isNewerVersion(
    currentVersionCode: Int,
    currentVersionName: String,
    remoteVersionCode: Int,
    remoteVersionName: String,
): Boolean {
    if (remoteVersionCode != currentVersionCode) {
        return remoteVersionCode > currentVersionCode
    }
    return compareSemanticVersionNames(remoteVersionName, currentVersionName) > 0
}

internal fun compareSemanticVersionNames(remote: String, current: String): Int {
    val remoteParts = extractNumericVersionParts(remote)
    val currentParts = extractNumericVersionParts(current)
    if (remoteParts.isEmpty() || currentParts.isEmpty()) return 0
    val maxLen = maxOf(remoteParts.size, currentParts.size)
    for (i in 0 until maxLen) {
        val r = remoteParts.getOrElse(i) { 0 }
        val c = currentParts.getOrElse(i) { 0 }
        if (r != c) return r.compareTo(c)
    }
    return 0
}

private fun extractNumericVersionParts(versionName: String): List<Int> {
    val cleaned = versionName.trim().removePrefix("v").removePrefix("V")
    if (cleaned.isEmpty()) return emptyList()
    return cleaned.split('.', '-', '_').mapNotNull { segment ->
        segment.takeWhile { it.isDigit() }.toIntOrNull()
    }
}

internal fun parseReleaseMetadataJson(json: String): AppReleaseInfo? {
    val fields = parseFlatJsonObject(json) ?: return null
    val versionCode = fields["versionCode"]?.toIntOrNull() ?: return null
    if (versionCode <= 0) return null
    val versionName = fields["versionName"]?.trim().orEmpty().ifBlank { "v$versionCode" }
    val apkPath = fields["apkPath"]?.trim().orEmpty().ifBlank { fields["fileName"]?.trim().orEmpty() }
    val downloadUrl = fields["downloadUrl"]?.trim().orEmpty()
    val sha256 = fields["sha256"]?.trim()?.lowercase(Locale.US).orEmpty()
    val releaseNotes = fields["releaseNotes"]?.trim().orEmpty()
    val releaseNotesZh = fields["releaseNotesZh"]?.trim().orEmpty()
    val releaseNotesJa = fields["releaseNotesJa"]?.trim().orEmpty()
    val releaseNotesEn = fields["releaseNotesEn"]?.trim().orEmpty()
    return AppReleaseInfo(
        versionCode = versionCode,
        versionName = versionName,
        apkPath = apkPath,
        downloadUrl = downloadUrl,
        sha256 = sha256,
        releaseNotes = releaseNotes,
        releaseNotesZh = releaseNotesZh,
        releaseNotesJa = releaseNotesJa,
        releaseNotesEn = releaseNotesEn,
    )
}

private fun parseFlatJsonObject(input: String): Map<String, String>? {
    val s = input.trim()
    if (s.length < 2 || s.first() != '{' || s.last() != '}') return null
    val result = linkedMapOf<String, String>()
    var i = 1

    fun skipWs() {
        while (i < s.length && s[i].isWhitespace()) i++
    }

    fun readString(): String? {
        if (i >= s.length || s[i] != '"') return null
        i++
        val sb = StringBuilder()
        while (i < s.length) {
            when (val ch = s[i++]) {
                '"' -> return sb.toString()
                '\\' -> {
                    if (i >= s.length) return null
                    when (val esc = s[i++]) {
                        '"', '\\', '/' -> sb.append(esc)
                        'b' -> sb.append('\b')
                        'f' -> sb.append('\u000C')
                        'n' -> sb.append('\n')
                        'r' -> sb.append('\r')
                        't' -> sb.append('\t')
                        'u' -> {
                            if (i + 4 > s.length) return null
                            val code = s.substring(i, i + 4).toIntOrNull(16) ?: return null
                            sb.append(code.toChar())
                            i += 4
                        }
                        else -> sb.append(esc)
                    }
                }
                else -> sb.append(ch)
            }
        }
        return null
    }

    fun skipNested(openChar: Char, closeChar: Char): Boolean {
        var depth = 0
        while (i < s.length) {
            when (s[i]) {
                '"' -> if (readString() == null) return false
                openChar -> { depth++; i++ }
                closeChar -> {
                    depth--; i++
                    if (depth == 0) return true
                }
                else -> i++
            }
        }
        return false
    }

    while (i < s.length) {
        skipWs()
        if (i < s.length && s[i] == '}') return result
        val key = readString() ?: return null
        skipWs()
        if (i >= s.length || s[i] != ':') return null
        i++
        skipWs()
        if (i >= s.length) return null
        when (s[i]) {
            '"' -> result[key] = readString() ?: return null
            '{' -> if (!skipNested('{', '}')) return null
            '[' -> if (!skipNested('[', ']')) return null
            else -> {
                val start = i
                while (i < s.length && s[i] != ',' && s[i] != '}' && !s[i].isWhitespace()) i++
                val token = s.substring(start, i)
                if (token.isEmpty()) return null
                if (token != "null") result[key] = token
            }
        }
        skipWs()
        if (i < s.length && s[i] == ',') { i++; continue }
        if (i < s.length && s[i] == '}') return result
        return null
    }
    return null
}

class AppUpdateManager(
    private val context: Context,
    val currentVersionCode: Int = BuildConfig.VERSION_CODE,
    val currentVersionName: String = BuildConfig.VERSION_NAME,
    val enabled: Boolean = BuildConfig.SELF_UPDATE_ENABLED,
) {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private var downloadJob: Job? = null
    private var startupCheckStarted = false

    var isChecking by mutableStateOf(false)
        private set
    var dialogStage by mutableStateOf<AppUpdateDialogStage>(AppUpdateDialogStage.None)
        private set

    private fun isOnline(): Boolean {
        val manager = context.getSystemService(ConnectivityManager::class.java) ?: return false
        val network = manager.activeNetwork ?: return false
        val caps = manager.getNetworkCapabilities(network) ?: return false
        return caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
    }

    fun checkOnStartup() {
        if (!enabled || startupCheckStarted) return
        startupCheckStarted = true
        checkForUpdate(isManual = false)
    }

    fun checkForUpdate(isManual: Boolean) {
        if (!enabled || isChecking) return
        if (!isOnline()) {
            if (isManual) dialogStage = AppUpdateDialogStage.Error(R.string.update_offline)
            return
        }
        scope.launch {
            isChecking = true
            if (isManual) dialogStage = AppUpdateDialogStage.Checking
            val result = runCatching { withContext(Dispatchers.IO) { fetchLatestRelease() } }
            isChecking = false
            result.onSuccess { release ->
                if (release != null && isNewerVersion(currentVersionCode, currentVersionName, release.versionCode, release.versionName)) {
                    dialogStage = AppUpdateDialogStage.UpdateAvailable(release)
                } else if (isManual) {
                    dialogStage = AppUpdateDialogStage.UpToDate(currentVersionName, currentVersionCode)
                } else if (dialogStage is AppUpdateDialogStage.Checking) {
                    dialogStage = AppUpdateDialogStage.None
                }
            }.onFailure { err ->
                if (err is CancellationException) throw err
                dialogStage = if (isManual) {
                    AppUpdateDialogStage.Error(R.string.update_check_failed)
                } else {
                    AppUpdateDialogStage.None
                }
            }
        }
    }

    private fun fetchLatestRelease(): AppReleaseInfo? {
        val conn = (URL(AppUpdateConfig.LATEST_METADATA_URL).openConnection() as HttpURLConnection).apply {
            connectTimeout = 10_000
            readTimeout = 10_000
            useCaches = false
            setRequestProperty("Cache-Control", "no-cache")
        }
        return try {
            val code = conn.responseCode
            if (code == HttpURLConnection.HTTP_NOT_FOUND) return null
            if (code !in 200..299) throw IllegalStateException("HTTP $code")
            val bytes = conn.inputStream.use { input ->
                val out = java.io.ByteArrayOutputStream()
                val buf = ByteArray(4096)
                var total = 0
                while (true) {
                    val n = input.read(buf)
                    if (n < 0) break
                    total += n
                    if (total > AppUpdateConfig.MAX_METADATA_BYTES) throw IllegalStateException("Metadata too large")
                    out.write(buf, 0, n)
                }
                out.toByteArray()
            }
            val release = parseReleaseMetadataJson(bytes.toString(Charsets.UTF_8)) ?: return null
            val url = resolveApkDownloadUrl(release)
            if (!url.startsWith("https://")) return null
            release
        } finally {
            conn.disconnect()
        }
    }

    fun startDownloadAndInstall(release: AppReleaseInfo) {
        if (!enabled) return
        if (!isOnline()) {
            dialogStage = AppUpdateDialogStage.Error(R.string.update_offline, retryRelease = release)
            return
        }
        downloadJob?.cancel()
        downloadJob = scope.launch {
            dialogStage = AppUpdateDialogStage.Downloading(release, 0f, 0L, 0L)
            val result = runCatching {
                withContext(Dispatchers.IO) {
                    val updatesDir = File(context.cacheDir, AppUpdateConfig.UPDATES_CACHE_SUBDIR).apply { mkdirs() }
                    updatesDir.listFiles()?.forEach { old ->
                        if (old.name.endsWith(".apk", ignoreCase = true)) old.delete()
                    }
                    val targetFile = File(updatesDir, "TouchMic-ver${release.versionCode}.apk")
                    downloadViaHttp(resolveApkDownloadUrl(release), release, targetFile)
                    targetFile
                }
            }
            result.onSuccess { apkFile ->
                launchInstaller(release, apkFile)
            }.onFailure { err ->
                if (err is CancellationException) return@onFailure
                dialogStage = AppUpdateDialogStage.Error(R.string.update_download_failed, retryRelease = release)
            }
        }
    }

    private suspend fun downloadViaHttp(urlString: String, release: AppReleaseInfo, targetFile: File) {
        val conn = (URL(urlString).openConnection() as HttpURLConnection).apply {
            connectTimeout = 15_000
            readTimeout = 30_000
            instanceFollowRedirects = true
            useCaches = false
        }
        try {
            val code = conn.responseCode
            if (code !in 200..299) throw IllegalStateException("HTTP $code")
            val totalBytes = conn.contentLengthLong.coerceAtLeast(0L)
            var downloaded = 0L
            val digest = if (release.sha256.length == 64) MessageDigest.getInstance("SHA-256") else null
            conn.inputStream.use { input ->
                targetFile.outputStream().use { output ->
                    val buffer = ByteArray(16 * 1024)
                    while (true) {
                        currentCoroutineContext().ensureActive()
                        val read = input.read(buffer)
                        if (read <= 0) break
                        output.write(buffer, 0, read)
                        digest?.update(buffer, 0, read)
                        downloaded += read
                        val progress = if (totalBytes > 0L) (downloaded.toFloat() / totalBytes.toFloat()).coerceIn(0f, 1f) else 0f
                        withContext(Dispatchers.Main) {
                            if (dialogStage is AppUpdateDialogStage.Downloading) {
                                dialogStage = AppUpdateDialogStage.Downloading(release, progress, downloaded, totalBytes)
                            }
                        }
                    }
                }
            }
            if (downloaded <= 0L) throw IllegalStateException("Empty APK")
            if (digest != null) {
                val actual = digest.digest().joinToString("") { "%02x".format(it) }
                if (!actual.equals(release.sha256, ignoreCase = true)) {
                    targetFile.delete()
                    throw IllegalStateException("SHA-256 mismatch")
                }
            }
        } catch (e: Throwable) {
            targetFile.delete()
            throw e
        } finally {
            conn.disconnect()
        }
    }

    fun launchInstaller(release: AppReleaseInfo, apkFile: File) {
        if (!apkFile.exists()) {
            dialogStage = AppUpdateDialogStage.Error(R.string.update_download_failed, retryRelease = release)
            return
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !context.packageManager.canRequestPackageInstalls()) {
            dialogStage = AppUpdateDialogStage.InstallPermissionRequired(release, apkFile.absolutePath)
            return
        }
        runCatching {
            val apkUri = FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", apkFile)
            val intent = Intent(Intent.ACTION_VIEW).apply {
                setDataAndType(apkUri, "application/vnd.android.package-archive")
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            context.startActivity(intent)
        }.onSuccess {
            dialogStage = AppUpdateDialogStage.ReadyToInstall(release, apkFile.absolutePath)
        }.onFailure {
            dialogStage = AppUpdateDialogStage.Error(R.string.update_install_failed, retryRelease = release)
        }
    }

    fun openUnknownSourcesSettings() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val intent = Intent(
                Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                Uri.parse("package:${context.packageName}")
            ).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            runCatching { context.startActivity(intent) }
        }
    }

    fun onHostResumed() {
        val stage = dialogStage
        if (stage is AppUpdateDialogStage.InstallPermissionRequired &&
            (Build.VERSION.SDK_INT < Build.VERSION_CODES.O || context.packageManager.canRequestPackageInstalls())
        ) {
            launchInstaller(stage.release, File(stage.apkFilePath))
        }
    }

    fun retryPendingInstall() {
        when (val stage = dialogStage) {
            is AppUpdateDialogStage.InstallPermissionRequired -> launchInstaller(stage.release, File(stage.apkFilePath))
            is AppUpdateDialogStage.ReadyToInstall -> launchInstaller(stage.release, File(stage.apkFilePath))
            else -> Unit
        }
    }

    fun dismissDialog() {
        downloadJob?.cancel()
        downloadJob = null
        dialogStage = AppUpdateDialogStage.None
    }

    fun close() {
        downloadJob?.cancel()
        downloadJob = null
        scope.cancel()
    }
}

@Composable
fun AppUpdateDialogs(app: MainActivity) {
    val updater = app.updater
    if (!updater.enabled) return
    val langCode = app.language.ifBlank { Locale.getDefault().language }

    when (val stage = updater.dialogStage) {
        AppUpdateDialogStage.None -> Unit

        AppUpdateDialogStage.Checking -> {
            AlertDialog(
                onDismissRequest = {},
                title = { Text(tr(R.string.update_checking_title), fontWeight = FontWeight.Bold) },
                text = {
                    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        Text(tr(R.string.update_checking_body), color = Grey, fontSize = 14.sp)
                        LinearProgressIndicator(Modifier.fillMaxWidth(), color = Lime)
                    }
                },
                confirmButton = {},
                containerColor = Panel,
                titleContentColor = White,
                textContentColor = White,
            )
        }

        is AppUpdateDialogStage.UpToDate -> {
            AlertDialog(
                onDismissRequest = updater::dismissDialog,
                title = { Text(tr(R.string.update_uptodate_title), fontWeight = FontWeight.Bold) },
                text = {
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(tr(R.string.update_uptodate_body), fontSize = 14.sp)
                        Text("v${stage.currentVersionName} (${stage.currentVersionCode})", color = Grey, fontSize = 12.sp)
                    }
                },
                confirmButton = {
                    Button(onClick = updater::dismissDialog) {
                        Text(tr(R.string.done), fontWeight = FontWeight.Bold)
                    }
                },
                containerColor = Panel,
                titleContentColor = White,
                textContentColor = White,
            )
        }

        is AppUpdateDialogStage.UpdateAvailable -> {
            val release = stage.release
            val notes = release.localizedNotes(langCode)
            AlertDialog(
                onDismissRequest = updater::dismissDialog,
                title = { Text(tr(R.string.update_available_title), fontWeight = FontWeight.Bold) },
                text = {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text(tr(R.string.update_available_body), fontSize = 14.sp, lineHeight = 20.sp)
                        Text(
                            "v${updater.currentVersionName} (${updater.currentVersionCode})  →  v${release.versionName} (${release.versionCode})",
                            color = Lime,
                            fontSize = 13.sp,
                            fontWeight = FontWeight.SemiBold,
                        )
                        if (notes.isNotBlank()) {
                            Column(
                                Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(10.dp))
                                    .background(KeyCap)
                                    .border(1.dp, Hairline, RoundedCornerShape(10.dp))
                                    .padding(10.dp),
                                verticalArrangement = Arrangement.spacedBy(4.dp),
                            ) {
                                Text(tr(R.string.update_notes_label), color = Grey, fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
                                Text(notes, color = White, fontSize = 12.sp, lineHeight = 18.sp)
                            }
                        }
                    }
                },
                confirmButton = {
                    Button(onClick = { updater.startDownloadAndInstall(release) }) {
                        Text(tr(R.string.update_download_now), fontWeight = FontWeight.Bold)
                    }
                },
                dismissButton = {
                    TextButton(onClick = updater::dismissDialog) {
                        Text(tr(R.string.update_later), color = Grey)
                    }
                },
                containerColor = Panel,
                titleContentColor = White,
                textContentColor = White,
            )
        }

        is AppUpdateDialogStage.Downloading -> {
            val percent = (stage.progress * 100f).roundToInt().coerceIn(0, 100)
            val downloadedMb = stage.bytesTransferred / (1024f * 1024f)
            val totalMb = stage.totalBytes / (1024f * 1024f)
            AlertDialog(
                onDismissRequest = {},
                title = { Text(tr(R.string.update_downloading_title), fontWeight = FontWeight.Bold) },
                text = {
                    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        Text(tr(R.string.update_downloading_body), color = Grey, fontSize = 14.sp)
                        if (stage.totalBytes > 0L) {
                            LinearProgressIndicator(
                                progress = { stage.progress },
                                modifier = Modifier.fillMaxWidth(),
                                color = Lime,
                            )
                            Text(
                                String.format(Locale.US, "%d%%  (%.1f / %.1f MB)", percent, downloadedMb, totalMb),
                                color = Grey,
                                fontSize = 12.sp,
                            )
                        } else {
                            LinearProgressIndicator(Modifier.fillMaxWidth(), color = Lime)
                        }
                    }
                },
                confirmButton = {},
                dismissButton = {
                    TextButton(onClick = updater::dismissDialog) {
                        Text(tr(R.string.cancel_connect), color = Coral)
                    }
                },
                containerColor = Panel,
                titleContentColor = White,
                textContentColor = White,
            )
        }

        is AppUpdateDialogStage.InstallPermissionRequired -> {
            AlertDialog(
                onDismissRequest = updater::dismissDialog,
                title = { Text(tr(R.string.update_perm_title), fontWeight = FontWeight.Bold) },
                text = {
                    Text(tr(R.string.update_perm_body), fontSize = 14.sp, lineHeight = 20.sp)
                },
                confirmButton = {
                    Button(onClick = updater::openUnknownSourcesSettings) {
                        Text(tr(R.string.open_permissions), fontWeight = FontWeight.Bold)
                    }
                },
                dismissButton = {
                    TextButton(onClick = updater::retryPendingInstall) {
                        Text(tr(R.string.update_continue_install), color = Lime)
                    }
                },
                containerColor = Panel,
                titleContentColor = White,
                textContentColor = White,
            )
        }

        is AppUpdateDialogStage.ReadyToInstall -> {
            AlertDialog(
                onDismissRequest = updater::dismissDialog,
                title = { Text(tr(R.string.update_ready_title), fontWeight = FontWeight.Bold) },
                text = {
                    Text(tr(R.string.update_ready_body), fontSize = 14.sp, lineHeight = 20.sp)
                },
                confirmButton = {
                    Button(onClick = updater::dismissDialog) {
                        Text(tr(R.string.close), fontWeight = FontWeight.Bold)
                    }
                },
                dismissButton = {
                    TextButton(onClick = updater::retryPendingInstall) {
                        Text(tr(R.string.update_reopen_installer), color = Lime)
                    }
                },
                containerColor = Panel,
                titleContentColor = White,
                textContentColor = White,
            )
        }

        is AppUpdateDialogStage.Error -> {
            AlertDialog(
                onDismissRequest = updater::dismissDialog,
                title = { Text(tr(R.string.update_error_title), fontWeight = FontWeight.Bold) },
                text = {
                    Text(tr(stage.messageRes), color = Coral, fontSize = 14.sp, lineHeight = 20.sp)
                },
                confirmButton = {
                    Button(onClick = {
                        val retry = stage.retryRelease
                        if (retry != null) updater.startDownloadAndInstall(retry)
                        else updater.checkForUpdate(isManual = true)
                    }) {
                        Text(tr(R.string.update_retry), fontWeight = FontWeight.Bold)
                    }
                },
                dismissButton = {
                    TextButton(onClick = updater::dismissDialog) {
                        Text(tr(R.string.close), color = Grey)
                    }
                },
                containerColor = Panel,
                titleContentColor = White,
                textContentColor = White,
            )
        }
    }
}
