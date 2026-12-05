package fr.pprriieeuurr.bdstyler

import android.app.Application
import android.os.Bundle
import android.os.LocaleList
import android.os.SystemClock
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.annotation.StringRes
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.produceState
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.io.File
import java.util.Locale
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject

private const val TAG = "BDStyler"

/** What the Python core says of itself, and a sample disc that the phone compiles and checks. */
class MainActivity : ComponentActivity() {
    private val model: MainModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            MaterialTheme(if (isSystemInDarkTheme()) darkColorScheme() else lightColorScheme()) {
                Surface(Modifier.fillMaxSize()) {
                    val environment by model.environment.collectAsState()
                    val sample by model.sample.collectAsState()
                    MainScreen(environment, sample, model::compileSampleDisc)
                }
            }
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
            val context = getApplication<Application>()
            _environment.value = runCatching {
                val bridge = bridge(context)
                bridge.callAttr(
                    "set_up",
                    context.applicationInfo.nativeLibraryDir,
                    context.filesDir.path,
                    LocaleList.getDefault().toLanguageTags(),
                )
                JSONObject(bridge.callAttr("get_environment_info").toString())
            }.onFailure { Log.e(TAG, "The Python core did not start", it) }
        }
    }

    /** Compiles the sample disc (`bridge.compile_sample_disc()`), unless it is being compiled. */
    fun compileSampleDisc() {
        if (_sample.value is SampleDisc.Running) return
        val start = SystemClock.elapsedRealtime()
        _sample.value = SampleDisc.Running(start)
        viewModelScope.launch(Dispatchers.IO) {
            val context = getApplication<Application>()
            val listener = ProgressListener { phase, message, done ->
                _sample.value = SampleDisc.Running(start, phase, message, done)
            }
            val result = runCatching {
                val folder = File(context.cacheDir, "sample-disc").path
                JSONObject(bridge(context).callAttr("compile_sample_disc", folder, listener).toString())
            }.onFailure { Log.e(TAG, "The sample disc stopped", it) }
            _sample.value = SampleDisc.Done(result, SystemClock.elapsedRealtime() - start)
        }
    }
}

/** What the Python side calls while it works: see `bridge.ProgressListener`. */
fun interface ProgressListener {
    fun report(phase: String, message: String, done: Double)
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

/** The Python module that the Kotlin code calls; Python starts once per process. */
@Synchronized
private fun bridge(context: Application): PyObject {
    if (!Python.isStarted()) Python.start(AndroidPlatform(context))
    return Python.getInstance().getModule("bdstyler_android.bridge")
}

/** `environment` is null while Python starts. */
@Composable
private fun MainScreen(environment: Result<JSONObject>?, sample: SampleDisc, compile: () -> Unit) {
    SelectionContainer {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .safeDrawingPadding()
                .padding(24.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(stringResource(R.string.app_name), style = MaterialTheme.typography.headlineLarge)
            when {
                environment == null -> Text(stringResource(R.string.starting))
                environment.isFailure -> {
                    ErrorText(stringResource(R.string.failed))
                    StackTrace(environment.exceptionOrNull()!!)
                }
                else -> {
                    val info = environment.getOrThrow()
                    Environment(info)
                    HorizontalDivider(Modifier.padding(vertical = 8.dp))
                    SampleDiscSection(toolsUsable(info), sample, compile)
                }
            }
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

@Composable
private fun SampleDiscSection(ready: Boolean, sample: SampleDisc, compile: () -> Unit) {
    Text(stringResource(R.string.sample_title), style = MaterialTheme.typography.titleLarge)
    Text(stringResource(R.string.sample_explanation))
    Button(onClick = compile, enabled = ready && sample !is SampleDisc.Running) {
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

@StringRes
private fun phaseName(phase: String): Int = when (phase) {
    "film" -> R.string.phase_film
    "compile" -> R.string.phase_compile
    else -> R.string.phase_check
}

/** `value` with one decimal, as the language of the phone writes it (1.5, 1,5). */
private fun decimal(value: Double): String = String.format(Locale.getDefault(), "%.1f", value)

private fun JSONObject.stringOrEmpty(name: String): String = if (isNull(name)) "" else getString(name)

private fun JSONArray.strings(): List<String> = List(length()) { getString(it) }

@Composable
private fun ErrorText(text: String) = Text(text, color = MaterialTheme.colorScheme.error)

@Composable
private fun StackTrace(error: Throwable) = Text(
    error.stackTraceToString(),
    fontFamily = FontFamily.Monospace,
    style = MaterialTheme.typography.bodySmall,
)
