package fr.pprriieeuurr.bdstyler

import android.Manifest.permission.POST_NOTIFICATIONS
import android.app.Application
import android.content.pm.PackageManager.PERMISSION_GRANTED
import android.os.Build
import android.os.SystemClock
import android.util.Log
import android.util.Size
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts.RequestMultiplePermissions
import androidx.activity.result.contract.ActivityResultContracts.RequestPermission
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject

private const val TAG = "BDStyler"

/** A template of the core that takes videos: `films_disc.template_choices()`. */
data class Template(val key: String, val name: String, val description: String, val slots: Int)

/** The disc of the chosen videos: not prepared, being prepared (the videos are analyzed), ready
 * (what `bridge.plan_disc()` answers), or the error that stopped it. */
sealed interface Plan {
    data object None : Plan

    data class Running(val video: String = "", val done: Double = 0.0) : Plan

    data class Ready(val plan: JSONObject) : Plan

    data class Failed(val error: Throwable) : Plan
}

/** The videos of the phone offered by the picker: being read, or read (or the error). */
sealed interface Library {
    data object Closed : Library

    data object Loading : Library

    data class Open(val videos: List<Video>, val selected: List<Long>) : Library

    data class Failed(val error: Throwable) : Library
}

/** A disc of the videos of the phone: the videos, a template, the disc prepared, its name and the
 * texts of its menus; the compilation itself is the work of [CompileService]. */
class DiscModel(application: Application) : AndroidViewModel(application) {
    private val _templates = MutableStateFlow<List<Template>>(emptyList())
    private val _chosen = MutableStateFlow<List<Video>>(emptyList())
    private val _template = MutableStateFlow<String?>(null)
    private val _plan = MutableStateFlow<Plan>(Plan.None)
    private val _name = MutableStateFlow("")
    private val _texts = MutableStateFlow<Map<String, String>>(emptyMap())
    private val _draft = MutableStateFlow(false)
    private val _library = MutableStateFlow<Library>(Library.Closed)

    val templates: StateFlow<List<Template>> = _templates
    val chosen: StateFlow<List<Video>> = _chosen
    val template: StateFlow<String?> = _template
    val plan: StateFlow<Plan> = _plan
    val name: StateFlow<String> = _name
    val texts: StateFlow<Map<String, String>> = _texts
    val draft: StateFlow<Boolean> = _draft
    val library: StateFlow<Library> = _library

    /** The most videos that a template takes. */
    val maxVideos: Int get() = _templates.value.maxOfOrNull { it.slots } ?: 0

    private val context: Application get() = getApplication()

    init {
        viewModelScope.launch(Dispatchers.IO) {
            runCatching {
                JSONArray(Core.call(context, "get_templates")).objects().map {
                    Template(
                        it.getString("key"),
                        it.getString("name"),
                        it.getString("description"),
                        it.getInt("slots"),
                    )
                }
            }.onSuccess { _templates.value = it }
                .onFailure { Log.e(TAG, "No templates", it) }
        }
    }

    fun openLibrary() {
        if (_plan.value is Plan.Running) return // the plan would not be that of the videos
        _library.value = Library.Loading
        viewModelScope.launch(Dispatchers.IO) {
            val read = runCatching { queryVideos(context) }
                .onFailure { Log.e(TAG, "The videos could not be read", it) }
            _library.value = read.fold(
                { videos -> Library.Open(videos, _chosen.value.map { it.id }) },
                { Library.Failed(it) },
            )
        }
    }

    fun toggle(video: Video) {
        val open = _library.value as? Library.Open ?: return
        val selected = when {
            video.id in open.selected -> open.selected - video.id
            open.selected.size < maxVideos -> open.selected + video.id
            else -> return
        }
        _library.value = open.copy(selected = selected)
    }

    fun closeLibrary(keep: Boolean) {
        val open = _library.value as? Library.Open
        _library.value = Library.Closed
        if (!keep || open == null) return
        val videos = open.videos.filter { it.id in open.selected }
        if (videos == _chosen.value) return
        _chosen.value = videos
        val fits = _templates.value.filter { it.slots >= videos.size }
        if (fits.none { it.key == _template.value }) {
            val usual = if (videos.size == 1) "movie" else "memories"
            _template.value = (fits.firstOrNull { it.key == usual } ?: fits.firstOrNull())?.key
        }
        _plan.value = Plan.None
    }

    fun chooseTemplate(key: String) {
        if (key == _template.value || _plan.value is Plan.Running) return
        _template.value = key
        _plan.value = Plan.None
    }

    /** Analyzes the videos and prepares the disc (`bridge.plan_disc()`), in the working folder:
     * never while a disc is being compiled from it. */
    fun prepare() {
        val key = _template.value ?: return
        val videos = _chosen.value
        if (videos.isEmpty() || _plan.value is Plan.Running) return
        if (Compilation.state.value is Compilation.Running) return
        _plan.value = Plan.Running()
        viewModelScope.launch(Dispatchers.IO) {
            val listener = ProgressListener { _, message, done ->
                _plan.value = Plan.Running(message, done)
            }
            runCatching {
                val paths = JSONArray(videos.map { it.path }).toString()
                val folder = discWorkFolder(context).path
                JSONObject(Core.call(context, "plan_disc", paths, key, folder, listener))
            }.onSuccess { plan ->
                _name.value = plan.getString("name")
                _texts.value = plan.getJSONArray("texts").objects()
                    .associate { it.getString("id") to it.getString("text") }
                _plan.value = Plan.Ready(plan)
            }.onFailure {
                Log.e(TAG, "The disc could not be prepared", it)
                _plan.value = Plan.Failed(it)
            }
        }
    }

    fun rename(name: String) {
        _name.value = name
    }

    fun setText(id: String, text: String) {
        _texts.value = _texts.value + (id to text)
    }

    fun setDraft(draft: Boolean) {
        _draft.value = draft
    }

    /** Compiles the disc prepared ([CompileService]), into Download/BDStyler. */
    fun compile() {
        val ready = _plan.value as? Plan.Ready ?: return
        if (Compilation.state.value is Compilation.Running) return
        val job = JSONObject()
            .put("work_dir", discWorkFolder(context).path)
            .put("name", _name.value.trim().ifEmpty { ready.plan.getString("name") })
            .put("texts", JSONObject(_texts.value))
            .put("output_dir", discImagesFolder().path)
            .put("draft", _draft.value)
        CompileService.start(context, job)
    }

    fun stop() = CompileService.stop(context)
}

/** The section of the screen for a disc of the videos of the phone. `ready`: ffmpeg and ffprobe
 * work; `busy`: the sample disc is being compiled; `openEditor`: the disc prepared goes to the
 * editor, with its name and texts. */
@Composable
fun DiscSection(
    model: DiscModel,
    ready: Boolean,
    busy: Boolean,
    openEditor: (String, Map<String, String>) -> Unit,
) {
    val context = LocalContext.current
    val templates by model.templates.collectAsState()
    val chosen by model.chosen.collectAsState()
    val template by model.template.collectAsState()
    val plan by model.plan.collectAsState()
    val compilation by Compilation.state.collectAsState()
    // While the videos are analyzed, neither they nor the template change: the plan would not be
    // theirs.
    val locked = busy || compilation is Compilation.Running || plan is Plan.Running
    var refused by remember { mutableStateOf(false) }
    val askVideos = rememberLauncherForActivityResult(RequestMultiplePermissions()) {
        refused = !canReadVideos(context)
        if (!refused) model.openLibrary()
    }

    Text(stringResource(R.string.disc_title), style = MaterialTheme.typography.titleLarge)
    Text(stringResource(R.string.disc_explanation))
    if (!ready) ErrorText(stringResource(R.string.disc_unavailable))
    Button(
        onClick = {
            // Limited to some videos (Android 14), the request lets the user choose others.
            if (seesAllVideos(context)) model.openLibrary() else askVideos.launch(videoPermissions())
        },
        enabled = ready && !locked,
    ) {
        Text(stringResource(R.string.videos_choose))
    }
    if (refused) ErrorText(stringResource(R.string.videos_refused))
    if (chosen.isNotEmpty()) {
        Text(pluralStringResource(R.plurals.videos_chosen, chosen.size, chosen.size))
        for (video in chosen) {
            Text(
                "• ${video.name} — ${duration(video.durationMs)}",
                style = MaterialTheme.typography.bodySmall,
            )
        }
        Templates(model, templates, template, chosen.size, locked)
        Button(
            onClick = model::prepare,
            enabled = template != null && !locked,
        ) {
            Text(stringResource(R.string.disc_prepare))
        }
        when (val current = plan) {
            Plan.None -> {}
            is Plan.Running -> {
                LinearProgressIndicator(progress = { current.done.toFloat() }, Modifier.fillMaxWidth())
                Text(
                    if (current.video.isEmpty()) {
                        stringResource(R.string.phase_analyze)
                    } else {
                        stringResource(R.string.disc_analyzing, current.video)
                    },
                )
            }
            is Plan.Failed -> SelectionContainer {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    ErrorText(stringResource(R.string.disc_not_prepared))
                    StackTrace(current.error)
                }
            }
            is Plan.Ready -> PreparedDisc(model, current.plan, locked, openEditor)
        }
    }
    // Also without videos chosen: the screen may come back during a compilation.
    CompilationView(compilation, model::stop)
}

@Composable
private fun Templates(
    model: DiscModel,
    templates: List<Template>,
    template: String?,
    videos: Int,
    locked: Boolean,
) {
    Text(stringResource(R.string.template_title), style = MaterialTheme.typography.titleMedium)
    for (choice in templates) {
        val enabled = choice.slots >= videos && !locked
        Row(
            Modifier
                .fillMaxWidth()
                .clickable(enabled = enabled) { model.chooseTemplate(choice.key) },
            verticalAlignment = Alignment.CenterVertically,
        ) {
            RadioButton(
                selected = choice.key == template,
                onClick = { model.chooseTemplate(choice.key) },
                enabled = enabled,
            )
            Column {
                Text(
                    choice.name + " — " +
                        pluralStringResource(R.plurals.template_slots, choice.slots, choice.slots),
                )
                Text(choice.description, style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}

@Composable
private fun PreparedDisc(
    model: DiscModel,
    plan: JSONObject,
    locked: Boolean,
    openEditor: (String, Map<String, String>) -> Unit,
) {
    val context = LocalContext.current
    val name by model.name.collectAsState()
    val texts by model.texts.collectAsState()
    val draft by model.draft.collectAsState()
    val askNotifications = rememberLauncherForActivityResult(RequestPermission()) {
        model.compile() // with or without notifications
    }

    val errors = plan.getJSONArray("errors").strings()
    SelectionContainer {
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            for (title in plan.getJSONArray("titles").objects()) {
                Text(
                    "${title.getString("symbol")} ${title.getString("name")} — " +
                        "${title.getString("file")} — ${duration(title.getLong("duration_ms"))}",
                )
                Text(title.getString("status"), style = MaterialTheme.typography.bodySmall)
            }
            val size = if (plan.isNull("size_bound")) null else plan.getLong("size_bound")
            Text(
                stringResource(R.string.disc_frame_rate, plan.getString("frame_rate")) +
                    (size?.let { " — " + stringResource(R.string.disc_size, gigabytes(it)) } ?: ""),
            )
            for (error in errors) ErrorText("✗ $error")
            val room = plan.optJSONObject("room")
            if (room != null && room.getLong("free") < room.getLong("needed")) {
                ErrorText(
                    "⚠ " + stringResource(
                        R.string.disc_room,
                        gigabytes(room.getLong("free")),
                        gigabytes(room.getLong("needed")),
                    ),
                )
            }
            for (warning in plan.getJSONArray("warnings").strings()) {
                Text("⚠ $warning", style = MaterialTheme.typography.bodySmall)
            }
        }
    }

    OutlinedTextField(
        value = name,
        onValueChange = model::rename,
        label = { Text(stringResource(R.string.disc_name)) },
        singleLine = true,
        modifier = Modifier.fillMaxWidth(),
    )
    Text(stringResource(R.string.disc_texts), style = MaterialTheme.typography.titleMedium)
    var menu = ""
    for (element in plan.getJSONArray("texts").objects()) {
        if (element.getString("menu") != menu) {
            menu = element.getString("menu")
            Text(menu, style = MaterialTheme.typography.titleSmall)
        }
        val id = element.getString("id")
        val kind = if (element.getString("kind") == "button") R.string.disc_button else R.string.disc_text
        OutlinedTextField(
            value = texts[id] ?: "",
            onValueChange = { model.setText(id, it) },
            label = { Text(stringResource(kind)) },
            modifier = Modifier.fillMaxWidth(),
        )
    }
    Row(verticalAlignment = Alignment.CenterVertically) {
        Switch(checked = draft, onCheckedChange = model::setDraft)
        Text(stringResource(R.string.disc_draft), Modifier.padding(start = 12.dp))
    }
    Button(
        onClick = {
            val ask = Build.VERSION.SDK_INT >= 33 &&
                context.checkSelfPermission(POST_NOTIFICATIONS) != PERMISSION_GRANTED
            if (ask) askNotifications.launch(POST_NOTIFICATIONS) else model.compile()
        },
        enabled = errors.isEmpty() && !locked,
    ) {
        Text(stringResource(R.string.disc_compile))
    }
    // The menus, titles and settings, to change before compiling.
    OutlinedButton(
        onClick = { openEditor(name.trim().ifEmpty { plan.getString("name") }, texts) },
        enabled = !locked,
    ) {
        Text(stringResource(R.string.disc_edit))
    }
}

/** The compilation of a disc, from [CompileService]: going on, or its outcome. */
@Composable
internal fun CompilationView(compilation: Compilation, stop: () -> Unit) {
    when (compilation) {
        Compilation.Idle -> {}
        is Compilation.Running -> {
            val now by produceState(SystemClock.elapsedRealtime()) {
                while (true) {
                    delay(1_000)
                    value = SystemClock.elapsedRealtime()
                }
            }
            LinearProgressIndicator(progress = { compilation.done.toFloat() }, Modifier.fillMaxWidth())
            Text(
                stringResource(
                    R.string.compile_running,
                    compilation.name,
                    stringResource(phaseName(compilation.phase)),
                    percent(compilation.done),
                    duration(now - compilation.start),
                ),
            )
            if (compilation.message.isNotEmpty()) {
                Text(compilation.message, style = MaterialTheme.typography.bodySmall)
            }
            if (compilation.stopping) {
                Text(stringResource(R.string.compile_stopping))
            } else {
                OutlinedButton(onClick = stop) { Text(stringResource(R.string.compile_stop)) }
            }
            Text(stringResource(R.string.compile_advice), style = MaterialTheme.typography.bodySmall)
        }
        is Compilation.Done -> SelectionContainer {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                CompilationOutcome(compilation)
            }
        }
    }
}

@Composable
private fun CompilationOutcome(done: Compilation.Done) {
    val disc = done.result.getOrNull()
    if (disc == null) {
        ErrorText(stringResource(R.string.compile_error))
        StackTrace(done.result.exceptionOrNull()!!)
        return
    }
    when {
        disc.getBoolean("ok") -> Text(
            "✓ " + stringResource(
                R.string.compile_succeeded,
                disc.getString("iso_path"),
                gigabytes(disc.getLong("iso_bytes")),
                disc.getInt("checks"),
                duration(done.elapsedMs),
            ),
        )
        disc.getString("outcome") == "cancelled" -> Text(stringResource(R.string.compile_cancelled))
        else -> {
            ErrorText("✗ " + stringResource(R.string.compile_failed, disc.getString("message")))
            val failures = disc.getJSONArray("failures").strings()
            if (failures.isNotEmpty()) {
                ErrorText(stringResource(R.string.sample_checks_failed))
                for (failure in failures) ErrorText("✗ $failure")
            }
        }
    }
    for (warning in disc.getJSONArray("warnings").strings()) {
        Text("⚠ $warning", style = MaterialTheme.typography.bodySmall)
    }
}

/** The videos of the phone, to choose those of the disc: the whole screen. */
@Composable
fun VideoPicker(model: DiscModel) {
    val library by model.library.collectAsState()
    BackHandler { model.closeLibrary(keep = false) }
    Column(Modifier.fillMaxSize().safeDrawingPadding()) {
        val selected = (library as? Library.Open)?.selected?.size ?: 0
        Row(
            Modifier.fillMaxWidth().padding(16.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(
                stringResource(R.string.videos_title),
                style = MaterialTheme.typography.titleLarge,
                modifier = Modifier.weight(1f),
            )
            TextButton(onClick = { model.closeLibrary(keep = false) }) {
                Text(stringResource(R.string.videos_cancel))
            }
            Button(onClick = { model.closeLibrary(keep = true) }, enabled = selected > 0) {
                Text(stringResource(R.string.videos_done, selected, model.maxVideos))
            }
        }
        when (val current = library) {
            Library.Closed, Library.Loading -> Box(Modifier.fillMaxSize(), Alignment.Center) {
                CircularProgressIndicator()
            }
            is Library.Failed -> SelectionContainer {
                Column(Modifier.padding(16.dp)) {
                    ErrorText(stringResource(R.string.videos_unreadable))
                    StackTrace(current.error)
                }
            }
            is Library.Open -> if (current.videos.isEmpty()) {
                Text(stringResource(R.string.videos_none), Modifier.padding(16.dp))
            } else {
                LazyColumn(Modifier.fillMaxSize()) {
                    items(current.videos, key = { it.id }) { video ->
                        VideoRow(video, video.id in current.selected, several = true) { model.toggle(video) }
                    }
                }
            }
        }
    }
}

/** A video of the phone: `several` can be chosen (a box), or one at a touch. */
@Composable
internal fun VideoRow(video: Video, checked: Boolean, several: Boolean, toggle: () -> Unit) {
    Row(
        Modifier
            .fillMaxWidth()
            .clickable(onClick = toggle)
            .padding(horizontal = 8.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        if (several) Checkbox(checked = checked, onCheckedChange = { toggle() })
        Thumbnail(video)
        Column(Modifier.weight(1f)) {
            Text(video.name, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text(
                "${video.folder} · ${duration(video.durationMs)} · " +
                    stringResource(R.string.size_gb, gigabytes(video.bytes)),
                style = MaterialTheme.typography.bodySmall,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
    }
}

/** The thumbnail that Android keeps of a video (Android 10 and later; a blank before). */
@Composable
private fun Thumbnail(video: Video) {
    val context = LocalContext.current
    val image by produceState<ImageBitmap?>(null, video.id) {
        if (Build.VERSION.SDK_INT >= 29) {
            value = withContext(Dispatchers.IO) {
                runCatching {
                    context.contentResolver.loadThumbnail(video.uri, Size(320, 180), null)
                        .asImageBitmap()
                }.getOrNull()
            }
        }
    }
    Box(Modifier.size(96.dp, 54.dp).background(MaterialTheme.colorScheme.surfaceVariant)) {
        image?.let {
            Image(it, contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
        }
    }
}
