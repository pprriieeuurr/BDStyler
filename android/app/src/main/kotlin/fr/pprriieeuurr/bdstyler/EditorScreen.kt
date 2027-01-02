package fr.pprriieeuurr.bdstyler

import android.Manifest.permission.POST_NOTIFICATIONS
import android.content.pm.PackageManager.PERMISSION_GRANTED
import android.os.Build
import android.widget.Toast
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts.CreateDocument
import androidx.activity.result.contract.ActivityResultContracts.OpenDocument
import androidx.activity.result.contract.ActivityResultContracts.RequestMultiplePermissions
import androidx.activity.result.contract.ActivityResultContracts.RequestPermission
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.PrimaryTabRow
import androidx.compose.material3.Surface
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp

private const val MENUS = 0
private const val TITLES = 1
private const val DISC = 2

/** What the tabs of the editor need: the model, the project it shows, how to choose a file
 * ([Purpose]), to ask for the permission of notifications before compiling, or to bring the menu
 * chosen on the screen (the phone has a tab for the menus, the tablet always shows one). */
class EditorContext(
    val model: EditorModel,
    val project: ProjectState,
    val choices: Choices,
    val generation: Int,
    val choose: (Purpose) -> Unit,
    val findFiles: () -> Unit,
    val compile: (draft: Boolean) -> Unit,
    val showMenu: () -> Unit,
    val saveAsTemplate: () -> Unit,
)

/** The editor of a project, the whole screen. `busy`: the sample disc is being compiled. */
@Composable
fun EditorScreen(model: EditorModel, project: ProjectState, busy: Boolean) {
    val context = LocalContext.current
    val choices by model.choices.collectAsState()
    val generation by model.generation.collectAsState()
    val tasks by model.busy.collectAsState()
    val videos by model.videos.collectAsState()
    val simulation by model.simulation.collectAsState()
    val saveAsWanted by model.saveAsWanted.collectAsState()
    var tab by rememberSaveable { mutableIntStateOf(MENUS) }

    var draftAsked by rememberSaveable { mutableStateOf(false) }
    val askNotifications = rememberLauncherForActivityResult(RequestPermission()) {
        model.compile(draftAsked) // with or without notifications
    }
    // Pictures too through the documents: the photo picker may rename them, and a project finds
    // its files by name.
    val document = rememberLauncherForActivityResult(OpenDocument()) { model.picked(it) }
    val saveAs = rememberLauncherForActivityResult(CreateDocument("application/octet-stream")) {
        model.savedTo(it)
    }
    val askVideos = rememberLauncherForActivityResult(RequestMultiplePermissions()) {
        val purpose = model.purpose
        model.purpose = null
        if (purpose != null) {
            if (canReadVideos(context)) model.chooseVideos(purpose) else model.videosRefused()
        }
    }
    val askMedia = rememberLauncherForActivityResult(RequestMultiplePermissions()) { model.findFiles() }

    LaunchedEffect(saveAsWanted) {
        if (saveAsWanted) {
            model.saveAsAsked()
            saveAs.launch(fileNameFor(project))
        }
    }

    val choose: (Purpose) -> Unit = { purpose ->
        val kind = if (purpose is Purpose.Relink) purpose.kind else null
        model.purpose = purpose
        when {
            purpose is Purpose.AddImage || purpose is Purpose.ElementImage || purpose is Purpose.ButtonImage ||
                purpose is Purpose.BackgroundImage || kind == "image" -> document.launch(arrayOf("image/*"))
            purpose is Purpose.Music || kind == "audio" -> document.launch(arrayOf("audio/*"))
            purpose is Purpose.Subtitle || kind == "subtitle" || purpose is Purpose.ChapterFile ->
                document.launch(arrayOf("*/*"))
            seesAllVideos(context) -> {
                model.purpose = null
                model.chooseVideos(purpose)
            }
            else -> askVideos.launch(videoPermissions())
        }
    }
    val compile: (Boolean) -> Unit = { draft ->
        draftAsked = draft
        val ask = Build.VERSION.SDK_INT >= 33 &&
            context.checkSelfPermission(POST_NOTIFICATIONS) != PERMISSION_GRANTED
        if (ask) askNotifications.launch(POST_NOTIFICATIONS) else model.compile(draft)
    }

    EditorDialogs(model, project, saveAs = { saveAs.launch(fileNameFor(project)) })

    val lists = choices
    if (lists == null) {
        Box(Modifier.fillMaxSize(), Alignment.Center) { CircularProgressIndicator() }
        return
    }
    val focus = LocalFocusManager.current
    // A field that applies its value on leaving it does so before the project is closed.
    val close = {
        focus.clearFocus()
        model.requestClose()
    }
    BackHandler { close() }
    val editor = EditorContext(
        model,
        project,
        lists,
        generation,
        choose,
        findFiles = { askMedia.launch(mediaPermissions()) },
        compile = compile,
        showMenu = { tab = MENUS },
        saveAsTemplate = model::askTemplate,
    )
    val templateDraft by model.templateDraft.collectAsState()
    templateDraft?.let { SaveTemplateDialog(model, it) }
    // The videos, and the simulation of the disc, cover the editor, which stays as it was.
    Box(Modifier.fillMaxSize()) {
        if (LocalTablet.current) {
            TabletEditor(editor, busy, tasks > 0, covered = videos != null || simulation != null)
        } else {
            EditorPages(editor, tab, busy, tasks > 0) { tab = it }
        }
        videos?.let { chosen -> Surface(Modifier.fillMaxSize()) { EditorVideos(model, chosen) } }
        simulation?.let { played -> Surface(Modifier.fillMaxSize()) { SimulationScreen(editor, played) } }
    }
}

@Composable
private fun EditorPages(
    editor: EditorContext,
    tab: Int,
    busy: Boolean,
    working: Boolean,
    show: (Int) -> Unit,
) {
    val model = editor.model
    val project = editor.project
    // What the tablet says in its status bar (a copy, a save), the phone says in a passing notice.
    val context = LocalContext.current
    val message by model.message.collectAsState()
    LaunchedEffect(message) {
        val said = message ?: return@LaunchedEffect
        Toast.makeText(context, said.text, Toast.LENGTH_SHORT).show()
        model.dismissMessage(said)
    }
    Column(Modifier.fillMaxSize().safeDrawingPadding()) {
        EditorHeader(model, project, editor.saveAsTemplate)
        if (working) LinearProgressIndicator(Modifier.fillMaxWidth())
        EditorTabs(tab, show)
        if (project.missing.isNotEmpty() && tab != DISC) {
            Row(
                Modifier.fillMaxWidth().padding(horizontal = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    pluralStringResource(
                        R.plurals.editor_missing,
                        project.missing.size,
                        project.missing.size,
                    ),
                    color = MaterialTheme.colorScheme.error,
                    modifier = Modifier.weight(1f),
                )
                TextButton(onClick = { show(DISC) }) { Text(stringResource(R.string.editor_show)) }
            }
        }
        Box(Modifier.fillMaxSize()) {
            when (tab) {
                MENUS -> MenusTab(editor)
                TITLES -> TitlesTab(editor)
                else -> DiscTab(editor, busy) { issue ->
                    when {
                        issue.menuId != null -> {
                            model.selectMenu(issue.menuId)
                            model.selectAlone(issue.elementId)
                            show(MENUS)
                        }
                        issue.titleId != null -> show(TITLES)
                    }
                }
            }
        }
    }
}

/** The name proposed to save a project: that of its file, or of the project. */
private fun fileNameFor(project: ProjectState): String {
    val name = project.fileName ?: (project.name.ifBlank { "BDStyler" } + ".bdstyler")
    return name.map { if (it in "\"*/:<>?\\|") '_' else it }.joinToString("")
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun EditorTabs(tab: Int, show: (Int) -> Unit) {
    val focus = LocalFocusManager.current
    PrimaryTabRow(selectedTabIndex = tab) {
        val names = listOf(R.string.editor_tab_menus, R.string.editor_tab_titles, R.string.editor_tab_disc)
        names.forEachIndexed { index, name ->
            Tab(
                selected = tab == index,
                onClick = {
                    focus.clearFocus()
                    show(index)
                },
                text = { Text(stringResource(name)) },
            )
        }
    }
}

@Composable
private fun EditorHeader(model: EditorModel, project: ProjectState, saveAsTemplate: () -> Unit) {
    val focus = LocalFocusManager.current
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        SymbolButton("←", stringResource(R.string.editor_close)) {
            focus.clearFocus()
            model.requestClose()
        }
        Text(
            (if (project.dirty) "● " else "") +
                project.name.ifBlank { stringResource(R.string.editor_unnamed) },
            style = MaterialTheme.typography.titleMedium,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f),
        )
        SymbolButton("↶", stringResource(R.string.editor_undo), enabled = project.canUndo) {
            focus.clearFocus()
            model.undo()
        }
        SymbolButton("↷", stringResource(R.string.editor_redo), enabled = project.canRedo) {
            focus.clearFocus()
            model.redo()
        }
        TextButton(
            onClick = {
                focus.clearFocus()
                model.save()
            },
            enabled = project.dirty || project.uri.isEmpty(),
        ) {
            Text(stringResource(R.string.editor_save))
        }
        MenuButton("⋮") { close ->
            MenuEntry(stringResource(R.string.editor_save_as), close) {
                focus.clearFocus()
                model.saveAsNew()
            }
            MenuEntry(stringResource(R.string.template_save_as), close) {
                focus.clearFocus()
                saveAsTemplate()
            }
            MenuEntry(stringResource(R.string.editor_close), close) {
                focus.clearFocus()
                model.requestClose()
            }
        }
    }
}

/** The dialogs of the editor: what went wrong, and whether to save before closing. */
@Composable
private fun EditorDialogs(model: EditorModel, project: ProjectState, saveAs: () -> Unit) {
    NoticeDialog(model, saveAs)
    val closing by model.closing.collectAsState()
    if (closing) {
        AlertDialog(
            onDismissRequest = model::keepOpen,
            title = { Text(stringResource(R.string.editor_close_title)) },
            text = {
                Text(
                    stringResource(
                        R.string.editor_close_text,
                        project.name.ifBlank { stringResource(R.string.editor_unnamed) },
                    ),
                )
            },
            confirmButton = { TextButton(onClick = model::saveAndClose) { Text(stringResource(R.string.editor_save)) } },
            dismissButton = {
                Row {
                    TextButton(onClick = model::close) { Text(stringResource(R.string.editor_discard)) }
                    TextButton(onClick = model::keepOpen) { Text(stringResource(R.string.videos_cancel)) }
                }
            },
        )
    }
}

/** What the editor has to say; also shown on the first screen when a project does not open. */
@Composable
fun NoticeDialog(model: EditorModel, saveAs: (() -> Unit)? = null) {
    val notice by model.notice.collectAsState()
    val shown = notice ?: return
    AlertDialog(
        onDismissRequest = model::dismissNotice,
        title = { Text(stringResource(shown.title)) },
        text = { Text(shown.text) },
        confirmButton = {
            TextButton(onClick = model::dismissNotice) { Text(stringResource(R.string.editor_ok)) }
        },
        dismissButton = if (shown.offerSaveAs && saveAs != null) {
            {
                TextButton(
                    onClick = {
                        model.dismissNotice()
                        saveAs()
                    },
                ) {
                    Text(stringResource(R.string.editor_save_as))
                }
            }
        } else {
            null
        },
    )
}

/** The videos of the phone for the editor: several to add titles, one otherwise. */
@Composable
private fun EditorVideos(model: EditorModel, choice: VideoChoice) {
    val several = choice.purpose == Purpose.AddVideos
    BackHandler { model.closeVideos(keep = false) }
    Column(Modifier.fillMaxSize().safeDrawingPadding()) {
        Row(
            Modifier.fillMaxWidth().padding(16.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                stringResource(R.string.videos_title),
                style = MaterialTheme.typography.titleLarge,
                modifier = Modifier.weight(1f),
            )
            TextButton(onClick = { model.closeVideos(keep = false) }) {
                Text(stringResource(R.string.videos_cancel))
            }
            if (several) {
                Button(onClick = { model.closeVideos(keep = true) }, enabled = choice.selected.isNotEmpty()) {
                    Text(stringResource(R.string.editor_videos_done, choice.selected.size))
                }
            }
        }
        val videos = choice.videos
        when {
            choice.error != null -> Column(Modifier.padding(16.dp)) {
                ErrorText(stringResource(R.string.videos_unreadable))
                StackTrace(choice.error)
            }
            videos == null -> Box(Modifier.fillMaxSize(), Alignment.Center) { CircularProgressIndicator() }
            videos.isEmpty() -> Text(stringResource(R.string.videos_none), Modifier.padding(16.dp))
            else -> LazyColumn(Modifier.fillMaxSize()) {
                items(videos, key = { it.id }) { video ->
                    VideoRow(video, video.id in choice.selected, several) { model.toggleVideo(video) }
                }
            }
        }
    }
}
