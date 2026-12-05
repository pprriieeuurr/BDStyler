import java.nio.file.Files

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.compose.compiler)
    alias(libs.plugins.chaquopy)
}

// The version of the Python package, as for the other applications.
val bdstylerVersion: String = providers
    .fileContents(layout.projectDirectory.file("../../src/bdstyler/__init__.py"))
    .asText.get()
    .let { Regex("""__version__ = "(.+)"""").find(it)!!.groupValues[1] }
val (major, minor, patch) =
    Regex("""\d+""").findAll(bdstylerVersion).map { it.value.toInt() }.toList()

// The key that signs the release, in the environment (in the CI, from the secrets of the
// repository). Without any of these variables, the debug key of the machine signs it: the
// application installs, but cannot update one signed with another key.
val releaseKey = listOf(
    "ANDROID_KEYSTORE_PATH",
    "ANDROID_KEYSTORE_PASSWORD",
    "ANDROID_KEY_ALIAS",
    "ANDROID_KEY_PASSWORD",
).associateWith { providers.environmentVariable(it).getOrElse("") }

android {
    namespace = "fr.pprriieeuurr.bdstyler"
    compileSdk = 35

    defaultConfig {
        applicationId = "fr.pprriieeuurr.bdstyler"
        minSdk = 26
        targetSdk = 35
        versionCode = major * 10_000 + minor * 100 + patch // 0.6.0: 600
        versionName = bdstylerVersion
        ndk {
            abiFilters += "arm64-v8a"
        }
    }

    signingConfigs {
        if (releaseKey.values.any { it.isNotEmpty() }) {
            val missing = releaseKey.filterValues { it.isEmpty() }.keys
            require(missing.isEmpty()) { "Signing of the release: missing $missing" }
            create("release") {
                storeFile = file(releaseKey.getValue("ANDROID_KEYSTORE_PATH"))
                storePassword = releaseKey.getValue("ANDROID_KEYSTORE_PASSWORD")
                keyAlias = releaseKey.getValue("ANDROID_KEY_ALIAS")
                keyPassword = releaseKey.getValue("ANDROID_KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            signingConfig = signingConfigs.findByName("release") ?: signingConfigs.getByName("debug")
        }
    }

    buildFeatures {
        compose = true
    }

    // ffmpeg and ffprobe, from ../ffmpeg/build.sh (the CI runs it; built without them, the
    // application says they are missing). Android only runs programs from the folder where it
    // unpacks the native libraries: hence their names, libffmpeg.so and libffprobe.so, and the
    // unpacking at installation (useLegacyPackaging). Their licenses go into the assets. The ISO
    // image needs no program: udfkit writes UDF 2.50 in Python.
    sourceSets {
        getByName("main") {
            jniLibs.directories += "../ffmpeg/out/jniLibs"
            assets.directories += "../ffmpeg/out/assets"
        }
    }
    packaging {
        jniLibs {
            useLegacyPackaging = true
        }
    }
}

chaquopy {
    defaultConfig {
        // That of the desktop applications. The build machine needs the same one.
        version = "3.15"
        pip {
            // bdmvkit and udfkit: pure Python, verified by their hashes.
            install("-r", "../../requirements-disc.txt")
        }
    }
    sourceSets {
        getByName("main") {
            // BDStyler from its sources, without its Qt interface: pip would install PySide6, which
            // does not exist for Android, with the bdstyler package.
            srcDir("../../src")
            exclude("bdstyler/gui/**")
        }
    }
}

dependencies {
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.material3)
    implementation(libs.activity.compose)
}

// Some Windows profiles mark every folder of Documents "read-only" (see src/bdstyler/files.py), and
// Gradle cannot delete such a folder: without this, every build after the first one fails.
if (System.getProperty("os.name").startsWith("Windows")) {
    layout.buildDirectory.get().asFile.walk().filter { it.isDirectory }.forEach {
        Files.setAttribute(it.toPath(), "dos:readonly", false)
    }
}
