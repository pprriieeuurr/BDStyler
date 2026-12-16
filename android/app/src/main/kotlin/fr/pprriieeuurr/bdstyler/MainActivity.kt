package fr.pprriieeuurr.bdstyler

import android.app.Application
import android.os.Bundle
import android.os.SystemClock
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.foundation.ScrollState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import java.io.File
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import org.json.JSONObject

private const val TAG = "BDStyler"

/** The editor of projects, a disc of the videos of the phone, a sample disc that the phone compiles
 * and checks, what the Python core says of itself, and the licenses of what the application
 * embeds. */
class MainActivity : ComponentActivity() {
    private val model: MainModel by viewModels()
    private val disc: DiscModel by viewModels()
    private val editor: EditorModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            val settings = remember { UiSettings(applicationContext) }
            // A window of a tablet's size gets the window of 2.0, a phone's keeps its editor: the
            // size is that of the window, so a tablet in split screen may get the phone's.
            BoxWithConstraints(Modifier.fillMaxSize()) {
                val tablet = maxWidth >= TABLET_MIN_WIDTH && maxHeight >= TABLET_MIN_HEIGHT
                AppTheme(tablet, settings.appearance) {
                    SystemBars(tablet, LocalBd.current.dark)
                    CompositionLocalProvider(LocalUiSettings provides settings) {
                        val ground = if (tablet) LocalBd.current.canvas else MaterialTheme.colorScheme.background
                        Surface(Modifier.fillMaxSize(), color = ground) {
                            val environment by model.environment.collectAsState()
                            val sample by model.sample.collectAsState()
                            val library by disc.library.collectAsState()
                            val project by editor.project.collectAsState()
                            val scroll = rememberScrollState() // kept while the videos are chosen
                            var licences by rememberSaveable { mutableStateOf(false) }
                            val open = project
                            when {
                                licences -> LicencesScreen(close = { licences = false })
                                open != null -> EditorScreen(editor, open, busy = sample is SampleDisc.Running)
                                library is Library.Closed -> MainScreen(
                                    environment,
                                    disc,
                                    editor,
                                    sample,
                                    model::compileSampleDisc,
                                    scroll,
                                    openLicences = { licences = true },
                                )
                                else -> VideoPicker(disc)
                            }
                        }
                    }
                }
            }
        }
    }

    /**
     * On a tablet the icons of the bars of the system follow the look of the window, which is not
     * the system's; a phone has the system's own look, as `onCreate` made it.
     */
    @Composable
    private fun SystemBars(tablet: Boolean, dark: Boolean) {
        DisposableEffect(tablet, dark) {
            if (tablet) {
                val transparent = android.graphics.Color.TRANSPARENT
                val style = if (dark) SystemBarStyle.dark(transparent) else SystemBarStyle.light(transparent, transparent)
                enableEdgeToEdge(statusBarStyle = style, navigationBarStyle = style)
            } else {
                enableEdgeToEdge()
            }
            onDispose {}
        }
    }
}

/** What the screen shows: it outlives the activity, recreated when the phone turns. */
class MainModel(application: Application) : AndroidViewModel(application) {
    private val _environment = MutableStateFlow<Result<JSONObject>?>(null)
    private val _sample = MutableStateFlow<SampleDisc>(SampleDisc.Idle)

    /** What `bridge.get_environment_info()` answers, or the error that prevented it; null while
     * Python starts. */
    val environment: StateFlow<Result<JSONObject>?> = _environment
    val sample: StateFlow<SampleDisc> = _sample

    init {
        viewModelScope.launch(Dispatchers.IO) { // the first start unpacks the standard library
            _environment.value = runCatching {
                JSONObject(Core.call(getApplication<Application>(), "get_environment_info"))
            }.onFailure { Log.e(TAG, "The Python core did not start", it) }
        }
    }

    /** Compiles the sample disc (`bridge.compile_sample_disc()`), unless a disc is being compiled. */
    fun compileSampleDisc() {
        if (_sample.value is SampleDisc.Running) return
        if (Compilation.state.value is Compilation.Running) return
        val start = SystemClock.elapsedRealtime()
        _sample.value = SampleDisc.Running(start)
        viewModelScope.launch(Dispatchers.IO) {
            val context = getApplication<Application>()
            val listener = ProgressListener { phase, message, done ->
                _sample.value = SampleDisc.Running(start, phase, message, done)
            }
            val result = runCatching {
                val folder = File(context.cacheDir, "sample-disc").path
                JSONObject(Core.call(context, "compile_sample_disc", folder, listener))
            }.onFailure { Log.e(TAG, "The sample disc stopped", it) }
            _sample.value = SampleDisc.Done(result, SystemClock.elapsedRealtime() - start)
        }
    }
}

/** The sample disc: not asked for yet, being made, or made (or the error that stopped it). */
sealed interface SampleDisc {
    data object Idle : SampleDisc

    /** `phase`: one of `sample_disc.PHASES`; `message`: what the core says of it; `done`: the share
     * of the whole work, from 0 to 1. */
    data class Running(
        val start: Long,
        val phase: String = "film",
        val message: String = "",
        val done: Double = 0.0,
    ) : SampleDisc

    /** What `sample_disc.compile_sample_disc()` answers, or the error that stopped it. */
    data class Done(val result: Result<JSONObject>, val elapsedMs: Long) : SampleDisc
}

/** `environment` is null while Python starts. The texts can be selected (to copy an error), but
 * not around the fields of the disc, which have their own selection. */
@Composable
private fun MainScreen(
    environment: Result<JSONObject>?,
    disc: DiscModel,
    editor: EditorModel,
    sample: SampleDisc,
    compileSample: () -> Unit,
    scroll: ScrollState,
    openLicences: () -> Unit,
) {
    val compilation by Compilation.state.collectAsState()
    // On a tablet the page keeps the width of a page, in the middle of the window.
    Box(
        Modifier.fillMaxSize().verticalScroll(scroll).safeDrawingPadding(),
        contentAlignment = Alignment.TopCenter,
    ) {
        Column(
            modifier = Modifier
                .widthIn(max = 720.dp)
                .fillMaxWidth()
                .padding(24.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(stringResource(R.string.app_name), style = MaterialTheme.typography.headlineLarge)
            when {
                environment == null -> Text(stringResource(R.string.starting))
                environment.isFailure -> SelectionContainer {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        ErrorText(stringResource(R.string.failed))
                        StackTrace(environment.exceptionOrNull()!!)
                    }
                }
                else -> {
                    val info = environment.getOrThrow()
                    val ready = toolsUsable(info)
                    val context = LocalContext.current
                    ProjectsSection(editor)
                    HorizontalDivider(Modifier.padding(vertical = 8.dp))
                    // One disc at a time: the core compiles one, and so does the phone.
                    DiscSection(disc, ready, busy = sample is SampleDisc.Running) { name, texts ->
                        editor.openPrepared(discWorkFolder(context), name, texts)
                    }
                    HorizontalDivider(Modifier.padding(vertical = 8.dp))
                    SelectionContainer {
                        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            SampleDiscSection(ready, compilation is Compilation.Running, sample, compileSample)
                            HorizontalDivider(Modifier.padding(vertical = 8.dp))
                            Environment(info)
                        }
                    }
                }
            }
            // Reachable even if Python does not start.
            TextButton(onClick = openLicences) { Text(stringResource(R.string.licences_title)) }
        }
    }
}

@Composable
private fun Environment(info: JSONObject) {
    Text("BDStyler ${info.getString("bdstyler")}")
    Text("Python ${info.getString("python")}")
    val imports = info.getJSONObject("imports")
    for (name in imports.keys()) {
        if (imports.isNull(name)) Text("✓ $name") else ErrorText("✗ $name — ${imports.getString(name)}")
    }
    val tools = info.getJSONObject("tools")
    for (name in tools.keys()) {
        val tool = tools.getJSONObject(name)
        if (tool.isNull("problem")) {
            Text("✓ $name ${tool.stringOrEmpty("version")}")
        } else {
            ErrorText("✗ $name — ${tool.getString("problem")}")
        }
    }
}

private fun toolsUsable(info: JSONObject): Boolean {
    val tools = info.getJSONObject("tools")
    return tools.keys().asSequence().all { tools.getJSONObject(it).isNull("problem") }
}

/** `busy`: a disc of videos is being compiled. */
@Composable
private fun SampleDiscSection(ready: Boolean, busy: Boolean, sample: SampleDisc, compile: () -> Unit) {
    Text(stringResource(R.string.sample_title), style = MaterialTheme.typography.titleLarge)
    Text(stringResource(R.string.sample_explanation))
    Button(onClick = compile, enabled = ready && !busy && sample !is SampleDisc.Running) {
        Text(stringResource(R.string.sample_start))
    }
    if (!ready) ErrorText(stringResource(R.string.sample_unavailable))
    when (sample) {
        SampleDisc.Idle -> {}
        is SampleDisc.Running -> SampleProgress(sample)
        is SampleDisc.Done -> SampleOutcome(sample)
    }
}

@Composable
private fun SampleProgress(running: SampleDisc.Running) {
    val now by produceState(SystemClock.elapsedRealtime()) {
        while (true) {
            delay(1_000)
            value = SystemClock.elapsedRealtime()
        }
    }
    LinearProgressIndicator(progress = { running.done.toFloat() }, Modifier.fillMaxWidth())
    val seconds = ((now - running.start) / 1_000).toInt()
    Text(stringResource(R.string.sample_running, stringResource(phaseName(running.phase)), seconds))
    if (running.message.isNotEmpty()) {
        Text(running.message, style = MaterialTheme.typography.bodySmall)
    }
}

@Composable
private fun SampleOutcome(done: SampleDisc.Done) {
    val disc = done.result.getOrNull()
    if (disc == null) {
        ErrorText(stringResource(R.string.sample_stopped))
        StackTrace(done.result.exceptionOrNull()!!)
        return
    }
    if (disc.getBoolean("ok")) {
        val megabytes = disc.getLong("iso_bytes") / 1e6
        Text(
            "✓ " + stringResource(
                R.string.sample_succeeded,
                decimal(done.elapsedMs / 1e3),
                decimal(megabytes),
                disc.getInt("checks"),
            ),
        )
    } else {
        ErrorText("✗ " + stringResource(R.string.sample_failed, disc.getString("message")))
        val failures = disc.getJSONArray("failures").strings()
        if (failures.isNotEmpty()) {
            ErrorText(stringResource(R.string.sample_checks_failed))
            for (failure in failures) ErrorText("✗ $failure")
        }
    }
    for (warning in disc.getJSONArray("warnings").strings()) {
        Text("⚠ $warning", style = MaterialTheme.typography.bodySmall)
    }
    val seconds = disc.getJSONObject("seconds")
    for (phase in seconds.keys()) {
        Text(
            stringResource(
                R.string.sample_phase_seconds,
                stringResource(phaseName(phase)),
                decimal(seconds.getDouble(phase)),
            ),
            style = MaterialTheme.typography.bodySmall,
        )
    }
}
