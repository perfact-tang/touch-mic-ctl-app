import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.plugin.compose")
}

val localProps = Properties().apply {
    val file = rootProject.file("local.properties")
    if (file.isFile) file.inputStream().use { load(it) }
}
fun prop(key: String): String? =
    localProps.getProperty(key)?.takeIf { it.isNotBlank() } ?: System.getenv(key)?.takeIf { it.isNotBlank() }

android {
    namespace = "com.vibecodingjapan.touchmicctl"
    compileSdk = 36
    bundle { language { enableSplit = false } }
    defaultConfig {
        applicationId = "com.vibecodingjapan.touchmicctl"
        minSdk = 28
        targetSdk = 36
        versionCode = 8
        versionName = "1.5.0"
    }
    val storePath = prop("TOUCHMIC_STORE_FILE")
    val uploadSigning = if (storePath != null && rootProject.file(storePath).isFile) {
        signingConfigs.create("upload") {
            storeFile = rootProject.file(storePath)
            storePassword = prop("TOUCHMIC_STORE_PASSWORD")
            keyAlias = prop("TOUCHMIC_KEY_ALIAS")
            keyPassword = prop("TOUCHMIC_KEY_PASSWORD") ?: prop("TOUCHMIC_STORE_PASSWORD")
        }
    } else null
    flavorDimensions += "channel"
    productFlavors {
        create("direct") {
            dimension = "channel"
            isDefault = true
            buildConfigField("boolean", "SELF_UPDATE_ENABLED", "true")
        }
        create("play") {
            dimension = "channel"
            buildConfigField("boolean", "SELF_UPDATE_ENABLED", "false")
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            if (uploadSigning != null) signingConfig = uploadSigning
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
        create("preview") {
            initWith(getByName("release"))
            signingConfig = signingConfigs.getByName("debug")
            matchingFallbacks += listOf("release")
        }
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    implementation("androidx.activity:activity-compose:1.12.4")
    implementation(platform("androidx.compose:compose-bom:2026.02.01"))
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended:1.7.8")
    implementation("com.google.code.gson:gson:2.11.0")
    testImplementation("junit:junit:4.13.2")
}
