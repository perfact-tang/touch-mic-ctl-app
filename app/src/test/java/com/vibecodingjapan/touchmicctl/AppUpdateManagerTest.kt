package com.vibecodingjapan.touchmicctl

import org.junit.Assert.*
import org.junit.Test

class AppUpdateManagerTest {

    @Test
    fun parseReleaseMetadataJsonParsesFullPayload() {
        val json = """
            {
              "versionCode": 8,
              "versionName": "1.5.0",
              "apkPath": "app_releases/TouchMic-1.5.0-preview.apk",
              "downloadUrl": "",
              "sha256": "537E9D1E83C5A49C39FF222A79FCB52671019E907460E6DA9D7AA4811618357D",
              "releaseNotes": "Default notes",
              "releaseNotesZh": "新增自动更新",
              "releaseNotesJa": "自動更新を追加",
              "releaseNotesEn": "Added auto update"
            }
        """.trimIndent()

        val release = parseReleaseMetadataJson(json)
        assertNotNull(release)
        assertEquals(8, release!!.versionCode)
        assertEquals("1.5.0", release.versionName)
        assertEquals("app_releases/TouchMic-1.5.0-preview.apk", release.apkPath)
        assertEquals("537e9d1e83c5a49c39ff222a79fcb52671019e907460e6da9d7aa4811618357d", release.sha256)
        assertEquals("新增自动更新", release.localizedNotes("zh-CN"))
        assertEquals("自動更新を追加", release.localizedNotes("ja"))
        assertEquals("Added auto update", release.localizedNotes("en"))
        assertEquals("Default notes", release.localizedNotes("fr"))
    }

    @Test
    fun parseReleaseMetadataJsonRejectsInvalidPayload() {
        assertNull(parseReleaseMetadataJson("{}"))
        assertNull(parseReleaseMetadataJson("""{"versionCode": 0}"""))
        assertNull(parseReleaseMetadataJson("invalid"))
    }

    @Test
    fun resolveApkDownloadUrlHandlesDirectAndRelativePaths() {
        assertEquals(
            "https://touch-mic-ctl-app.web.app/app_releases/TouchMic-1.5.0-preview.apk",
            resolveApkDownloadUrl(AppReleaseInfo(8, "1.5.0"))
        )
        assertEquals(
            "https://touch-mic-ctl-app.web.app/app_releases/custom.apk",
            resolveApkDownloadUrl(AppReleaseInfo(8, "1.5.0", apkPath = "custom.apk"))
        )
        assertEquals(
            "https://example.com/TouchMic.apk",
            resolveApkDownloadUrl(AppReleaseInfo(8, "1.5.0", downloadUrl = "https://example.com/TouchMic.apk"))
        )
    }

    @Test
    fun isNewerVersionComparesVersionCodeAndSemanticVersion() {
        assertTrue(isNewerVersion(7, "1.4.0", 8, "1.5.0"))
        assertFalse(isNewerVersion(7, "1.4.0", 7, "1.4.0"))
        assertFalse(isNewerVersion(8, "1.5.0", 7, "1.4.0"))
        assertTrue(isNewerVersion(7, "1.4.0", 7, "1.4.1"))
    }
}
