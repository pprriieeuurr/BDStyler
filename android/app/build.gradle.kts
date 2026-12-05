import java.nio.file.Files
import javax.inject.Inject
import org.gradle.api.artifacts.component.ModuleComponentIdentifier
import org.gradle.api.artifacts.result.ResolvedComponentResult
import org.gradle.api.artifacts.result.ResolvedDependencyResult
import org.gradle.process.ExecOperations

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

// That of the desktop applications. The build machine needs the same one: Chaquopy looks for it
// as below, and tools/android_licences.py runs with it.
val pythonVersion = "3.15"
val buildPython = if (System.getProperty("os.name").startsWith("Windows")) {
    listOf("py", "-$pythonVersion")
} else {
    listOf("python$pythonVersion")
}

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
        version = pythonVersion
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

// The licenses of what the application embeds, with their inventory, in its assets (licences/,
// shown by its "Licenses" screen): tools/android_licences.py writes them from what Chaquopy put
// into the application and from the Android libraries of the variant.
androidComponents {
    onVariants { variant ->
        val name = variant.name.replaceFirstChar { it.uppercase() }
        val chaquopyAssets = layout.buildDirectory.dir("python/assets").get().asFile
        val bootstrap = chaquopyAssets.resolve("misc/${variant.name}/chaquopy/bootstrap.imy")
        val requirements = chaquopyAssets.resolve("requirements/${variant.name}/chaquopy")
        val ffmpeg = file("../ffmpeg/out/assets/ffmpeg") // absent: the build has no ffmpeg
        val script = file("../../tools/android_licences.py")
        val licences = tasks.register<Licences>("generate${name}Licences") {
            dependsOn("generate${name}PythonMiscAssets", "generate${name}PythonRequirementsAssets")
            command.set(
                buildPython + listOf(
                    script.path,
                    "--python", pythonVersion,
                    "--chaquopy", libs.versions.chaquopy.get(),
                    "--bootstrap", bootstrap.path,
                    "--requirements", requirements.path,
                    "--ffmpeg", ffmpeg.path,
                ),
            )
            libraries.set(
                variant.runtimeConfiguration.incoming.resolutionResult.rootComponent
                    .map(::embeddedLibraries),
            )
            sources.from(
                script,
                file("../../src/bdstyler/__init__.py"), // the version
                file("../../src/bdstyler/files.py"),
                file("../../LICENSE"),
                file("../../packaging/licenses"),
                file("src/main/python/bdstyler_android/fonts"),
                bootstrap,
                requirements,
                ffmpeg,
            )
        }
        variant.sources.assets?.addGeneratedSourceDirectory(licences, Licences::output)
    }
}

/** Runs tools/android_licences.py, which writes licences/ into [output]. */
abstract class Licences : DefaultTask() {
    /** The command, without the libraries and the output. */
    @get:Input
    abstract val command: ListProperty<String>

    /** The Android libraries of the variant: group:name:version. */
    @get:Input
    abstract val libraries: ListProperty<String>

    /** What the command reads. */
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sources: ConfigurableFileCollection

    @get:OutputDirectory
    abstract val output: DirectoryProperty

    @get:Inject
    abstract val execOperations: ExecOperations

    @TaskAction
    fun write() {
        val list = File(temporaryDir, "libraries.txt")
        list.writeText(libraries.get().joinToString("\n", postfix = "\n"))
        execOperations.exec {
            commandLine(command.get() + listOf("--libraries", list.path, output.get().asFile.path))
        }
    }
}

/** The libraries that a variant embeds, group:name:version: the modules of its graph, without the
 * platforms (BOMs) nor the modules that only point to another one (Kotlin Multiplatform: "ui" to
 * "ui-android"). */
fun embeddedLibraries(root: ResolvedComponentResult): List<String> {
    val seen = LinkedHashSet<ResolvedComponentResult>()
    val queue = ArrayDeque(listOf(root))
    while (queue.isNotEmpty()) {
        val component = queue.removeFirst()
        if (seen.add(component)) {
            component.dependencies.filterIsInstance<ResolvedDependencyResult>().mapTo(queue) { it.selected }
        }
    }
    return seen.mapNotNull { component ->
        val id = component.id as? ModuleComponentIdentifier ?: return@mapNotNull null
        val embedded = component.variants.any { variant ->
            val platform = variant.attributes.keySet().any {
                it.name == "org.gradle.category" && variant.attributes.getAttribute(it).toString() == "platform"
            }
            !variant.externalVariant.isPresent && !platform
        }
        if (embedded) "${id.group}:${id.module}:${id.version}" else null
    }.distinct().sorted()
}

// Some Windows profiles mark every folder of Documents "read-only" (see src/bdstyler/files.py), and
// Gradle cannot delete such a folder: without this, every build after the first one fails.
if (System.getProperty("os.name").startsWith("Windows")) {
    layout.buildDirectory.get().asFile.walk().filter { it.isDirectory }.forEach {
        Files.setAttribute(it.toPath(), "dos:readonly", false)
    }
}
