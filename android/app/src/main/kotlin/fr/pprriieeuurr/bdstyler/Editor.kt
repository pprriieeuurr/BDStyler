package fr.pprriieeuurr.bdstyler

import android.app.Application
import android.graphics.Bitmap
import android.net.Uri
import android.util.Log
import android.util.LruCache
import androidx.annotation.StringRes
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import java.io.File
import java.io.IOException
import java.nio.ByteBuffer
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicInteger
import kotlin.coroutines.cancellation.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject

private const val TAG = "BDStyler"

/** A project file is far smaller: a larger one is no project (a video chosen by mistake). */
private const val PROJECT_LIMIT = 20L * 1024 * 1024

/** How long after a change the size of the disc is asked for: an edit often follows another. */
private const val USAGE_DELAY_MS = 250L

/** How long a button pressed in the simulation is drawn activated, as on the computer. */
private const val ACTIVATED_MS = 250L

/** The largest template file imported: the core takes 512 MiB of pictures and musics. */
private const val TEMPLATE_LIMIT = 600L * 1024 * 1024

/** What a dialog says: a failure, or what a long change found. `offerSaveAs`: the file could not
 * be written, so the dialog offers to write it elsewhere. */
data class Notice(@param:StringRes val title: Int, val text: String, val offerSaveAs: Boolean = false)

/** What the user is choosing a file for. */
sealed interface Purpose {
    data object AddVideos : Purpose

    data class TitleVideo(val titleId: String) : Purpose

    data class BackgroundVideo(val menuId: String) : Purpose

    data class AddImage(val menuId: String) : Purpose

    data class ElementImage(val menuId: String, val elementId: String) : Purpose

    /** The picture of a button: that of its `state` alone, or, if `state` is empty, the one that
     * its three states share. */
    data class ButtonImage(val menuId: String, val elementId: String, val state: String) : Purpose

    data class BackgroundImage(val menuId: String) : Purpose

    data class Music(val menuId: String) : Purpose

    data class Subtitle(val titleId: String) : Purpose

    /** A file of chapters for a title (frame numbers, OGM text, Matroska XML…). */
    data class ChapterFile(val titleId: String) : Purpose

    /** The missing file `path`, of `kind` (video, image, audio, subtitle). */
    data class Relink(val path: String, val kind: String) : Purpose
}

/** Something told in passing: the status bar of the tablet shows it for a few seconds, the phone
 * a passing notice. A new message is a new object, even with the same words. */
class Message(val text: String)

/** A template being made of the project: its name and description, and, once found, the name of
 * the template that has it already (`taken`), which it would replace. */
data class TemplateDraft(val name: String, val description: String = "", val taken: String? = null)

/** The videos of the phone offered for `purpose`; `videos` null while they are read. */
data class VideoChoice(
    val purpose: Purpose,
    val videos: List<Video>? = null,
    val selected: List<Long> = emptyList(),
    val error: Throwable? = null,
)

/**
 * The picture of an element of the menu shown, drawn by the core, or what keeps it from being.
 *
 * A picture holds what its element draws beyond its box (a shadow, the outline of a text, a shape
 * turned): `width` and `height` are its size and `left` and `top` where its corner is from the
 * corner of that box, in pixels of the menu, the box being `boxWidth` by `boxHeight` when the
 * picture was drawn. `key` is the name that the core gives the picture, null when it drew none.
 */
data class ElementPicture(
    val image: ImageBitmap?,
    val error: String? = null,
    val key: String? = null,
    val left: Int = 0,
    val top: Int = 0,
    val width: Int = 0,
    val height: Int = 0,
    val boxWidth: Int = 0,
    val boxHeight: Int = 0,
)

/**
 * The editor of a project: the project that the Python core holds (`bridge.editor_*`), what is
 * selected on the screen, and the files that go in and out of it.
 *
 * The core changes the project one call at a time, so every call goes through one thread, in the
 * order of the gestures: a text typed arrives as it was typed.
 */
class EditorModel(application: Application) : AndroidViewModel(application) {
    private val context: Application get() = getApplication()
    private val python = Executors.newSingleThreadExecutor { Thread(it, "editor") }.asCoroutineDispatcher()
    private val files = EditorFiles(application)

    private val _project = MutableStateFlow<ProjectState?>(null)
    private val _generation = MutableStateFlow(0)
    private val _busy = MutableStateFlow(0)
    private val _notice = MutableStateFlow<Notice?>(null)
    private val _choices = MutableStateFlow<Choices?>(null)
    private val _recoverable = MutableStateFlow<List<RecoveryEntry>>(emptyList())
    private val _check = MutableStateFlow<CheckState?>(null)
    private val _menuId = MutableStateFlow<String?>(null)
    private val _selection = MutableStateFlow<List<String>>(emptyList())
    private val _buttonState = MutableStateFlow("normal")
    private val _pictures = MutableStateFlow<Map<String, ElementPicture>>(emptyMap())
    private val _videos = MutableStateFlow<VideoChoice?>(null)
    private val _closing = MutableStateFlow(false)
    private val _saveAsWanted = MutableStateFlow(false)
    private val _usage = MutableStateFlow<UsageState?>(null)
    private val _titleId = MutableStateFlow<String?>(null)
    private val _message = MutableStateFlow<Message?>(null)
    private val _simulation = MutableStateFlow<SimulationState?>(null)
    private val _templateDraft = MutableStateFlow<TemplateDraft?>(null)

    /** The open project, null without one. */
    val project: StateFlow<ProjectState?> = _project

    /** Changes when the fields must show the project again: opened, undone, a change refused. */
    val generation: StateFlow<Int> = _generation

    /** Long tasks going on: analyses of videos, reading and writing files. */
    val busy: StateFlow<Int> = _busy
    val notice: StateFlow<Notice?> = _notice
    val choices: StateFlow<Choices?> = _choices
    val recoverable: StateFlow<List<RecoveryEntry>> = _recoverable
    val check: StateFlow<CheckState?> = _check
    val menuId: StateFlow<String?> = _menuId

    /** The identifiers of the elements selected in the menu shown: none, one or several. */
    val selection: StateFlow<List<String>> = _selection

    /** The state of the buttons shown: normal, selected or activated. */
    val buttonState: StateFlow<String> = _buttonState

    /** The pictures of the elements of the menu shown, by identifier. */
    val pictures: StateFlow<Map<String, ElementPicture>> = _pictures
    val videos: StateFlow<VideoChoice?> = _videos

    /** The user closes a project with unsaved changes: a dialog asks what to do. */
    val closing: StateFlow<Boolean> = _closing

    /** A project never saved is to be saved: the screen asks where. */
    val saveAsWanted: StateFlow<Boolean> = _saveAsWanted

    /** How full the disc may get, asked a moment after each change; null until the first answer. */
    val usage: StateFlow<UsageState?> = _usage

    /** The title whose properties the tablet shows (chosen in its list of titles). */
    val titleId: StateFlow<String?> = _titleId

    /** What is told in passing; the screen calls [dismissMessage] once it has shown it. */
    val message: StateFlow<Message?> = _message

    /** The disc tried with the remote control; null: the editor. */
    val simulation: StateFlow<SimulationState?> = _simulation

    /** The template being made of the project; null: none. */
    val templateDraft: StateFlow<TemplateDraft?> = _templateDraft

    /** What the file being chosen is for: set by the screen, kept while it turns. */
    var purpose: Purpose? = null

    private var afterSave: () -> Unit = {}
    private var playedMenu: String? = null // the last one that the simulation showed
    private val drawn = object : LruCache<String, ImageBitmap>(64 * 1024 * 1024) {
        override fun sizeOf(key: String, value: ImageBitmap) = value.width * value.height * 4
    }
    private val loaded = object : LruCache<String, ImageBitmap>(48 * 1024 * 1024) {
        override fun sizeOf(key: String, value: ImageBitmap) = value.width * value.height * 4
    }
    private val pictureRequests = AtomicInteger()
    private val usageRequests = AtomicInteger()

    @Volatile
    private var usageWanted = false

    override fun onCleared() {
        python.close()
    }

    /** Runs `block` on the thread of the core; what it throws is shown in a dialog. */
    private fun task(
        @StringRes failure: Int = R.string.editor_error,
        slow: Boolean = false,
        offerSaveAs: Boolean = false,
        block: () -> Unit,
    ) {
        if (slow) _busy.update { it + 1 }
        viewModelScope.launch(python) {
            try {
                block()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                Log.e(TAG, "The editor could not go on", e)
                _notice.value = Notice(failure, e.message ?: e.toString(), offerSaveAs)
            } finally {
                if (slow) _busy.update { it - 1 }
            }
        }
    }

    private fun call(name: String, vararg arguments: Any?): JSONObject =
        JSONObject(Core.call(context, name, *arguments))

    /** The lists of the editor, a project left open and the unsaved changes kept from before. */
    fun load() = task {
        if (_choices.value == null) _choices.value = parseChoices(call("editor_choices"))
        if (_project.value == null) call("editor_state").optJSONObject("state")?.let(::opened)
        readRecoverable()
    }

    private fun readRecoverable() {
        _recoverable.value = JSONArray(Core.call(context, "editor_recoverable")).objects().map {
            RecoveryEntry(it.getString("session"), it.getString("name"), it.getString("saved_at"))
        }
    }

    fun newProject(template: String) = task(R.string.editor_not_opened, slow = true) {
        answer(call("editor_new", template, ""))
    }

    fun open(uri: Uri) = task(R.string.editor_not_opened, slow = true) {
        files.keepAccess(uri)
        val (name, size) = files.describe(uri)
        if (size != null && size > PROJECT_LIMIT) throw IOException(context.getString(R.string.editor_not_project, name))
        val copy = File(context.cacheDir, "open.bdstyler")
        files.read(uri, copy, PROJECT_LIMIT)
        val folder = files.pathOf(uri)?.parentFile?.path ?: ""
        answer(call("editor_open", copy.path, name, folder, uri.toString()))
    }

    /** The disc of videos prepared, as a project. */
    fun openPrepared(workDir: File, name: String, texts: Map<String, String>) =
        task(R.string.editor_not_opened, slow = true) {
            answer(call("editor_open_prepared", workDir.path, name, JSONObject(texts).toString()))
        }

    fun restore(session: String) = task(R.string.editor_not_opened, slow = true) {
        answer(call("editor_restore", session))
    }

    fun discardRecovery(session: String) = task {
        Core.call(context, "editor_discard", session)
        readRecoverable()
    }

    private fun answer(response: JSONObject) {
        response.stringOrNull("error")?.let { _notice.value = Notice(R.string.editor_not_opened, it) }
        response.optJSONObject("state")?.let(::opened)
    }

    private fun opened(state: JSONObject) {
        _menuId.value = null
        _selection.value = emptyList()
        _titleId.value = null
        _message.value = null
        _usage.value = null
        _videos.value = null
        _closing.value = false
        _simulation.value = null
        _templateDraft.value = null
        _pictures.value = emptyMap()
        _generation.update { it + 1 }
        show(state)
    }

    /** Shows the project, keeping the menu and the elements selected that are still there. */
    private fun show(state: JSONObject) {
        val project = parseProject(state)
        val menu = project.menu(_menuId.value)
            ?: project.menus.firstOrNull { it.id == project.topMenuId }
            ?: project.menus.firstOrNull()
        _menuId.value = menu?.id
        val there = menu?.elements?.map { it.id }.orEmpty().toSet()
        _selection.update { selected -> selected.filter { it in there } }
        if (project.titles.none { it.id == _titleId.value }) _titleId.value = null
        _check.value = null // of the project as it was
        _project.value = project
        refreshPictures()
        refreshUsage()
    }

    /**
     * Makes the change `operation` of the core (`Editor.op_…`), with its arguments by name. A
     * change with the same `merge` key as the one before is undone with it. `then` gets what the
     * operation answers, unless it refused the change.
     */
    fun edit(
        operation: String,
        vararg arguments: Pair<String, Any?>,
        merge: String = "",
        slow: Boolean = false,
        then: ((Any?) -> Unit)? = null,
    ) {
        val json = JSONObject()
        for ((name, value) in arguments) json.put(name, jsonValue(value))
        task(R.string.editor_refused, slow = slow) {
            val response = call("editor_edit", operation, json.toString(), merge)
            show(response.getJSONObject("state"))
            val error = response.stringOrNull("error")
            if (error != null) {
                _generation.update { it + 1 } // the fields show the values kept
                _notice.value = Notice(R.string.editor_refused, error)
            } else {
                then?.invoke(response.opt("result"))
            }
        }
    }

    fun undo() = task {
        show(call("editor_undo").getJSONObject("state"))
        _generation.update { it + 1 }
    }

    fun redo() = task {
        show(call("editor_redo").getJSONObject("state"))
        _generation.update { it + 1 }
    }

    fun selectMenu(id: String) {
        _menuId.value = id
        _selection.value = emptyList()
        _titleId.value = null // the inspector shows the menu, as on the computer
        refreshPictures()
    }

    /** The menu shown, as the project has it. */
    private fun shownMenu(): MenuState? = _project.value?.menu(_menuId.value)

    private fun choose(ids: List<String>) {
        _selection.value = ids
        if (ids.isNotEmpty()) _titleId.value = null // one thing is chosen at a time: the inspector shows it
    }

    /** Selects the element of that identifier with the others of its group (null: nothing). When
     * they are all selected already, it selects that one alone, as a double click does on the
     * computer. */
    fun select(id: String?) {
        if (id == null) return choose(emptyList())
        val whole = shownMenu()?.withGroup(id) ?: listOf(id)
        choose(if (whole.size > 1 && _selection.value == whole) listOf(id) else whole)
    }

    /** Selects that element alone, from a list of the elements or a problem (null: nothing). */
    fun selectAlone(id: String?) = choose(listOfNotNull(id))

    /** Adds the element to the selection, or takes it out of it: with its group, unless `alone`
     * (from the list of the elements). */
    fun toggle(id: String, alone: Boolean = false) {
        val whole = if (alone) listOf(id) else shownMenu()?.withGroup(id) ?: listOf(id)
        val selected = _selection.value
        choose(if (id in selected) selected - whole.toSet() else selected + (whole - selected.toSet()))
    }

    /** Selects every element of the menu shown that is seen. */
    fun selectAll() {
        choose(shownMenu()?.elements?.filter { it.visible }?.map { it.id }.orEmpty())
    }

    /** Chooses the title whose properties are shown (null: none). */
    fun selectTitle(id: String?) {
        _titleId.value = id
    }

    /** The message has been shown: it goes, unless a newer one has taken its place. */
    fun dismissMessage(message: Message) {
        _message.compareAndSet(message, null)
    }

    fun previewButtons(state: String) {
        _buttonState.value = state
        refreshPictures()
    }

    fun dismissNotice() {
        _notice.value = null
    }

    /** Adds an element of `kind` to the menu, then selects it. */
    fun addElement(menuId: String, kind: String, shape: String = "rectangle") =
        edit("add_element", "menu_id" to menuId, "kind" to kind, "shape" to shape, then = ::selectResult)

    /** Adds an empty slot, a title that waits for its video; the screen is then given its
     * identifier (`show`), on its own thread. */
    fun addSlot(show: (String) -> Unit) = edit("add_slot", then = { result ->
        (result as? String)?.let { id -> viewModelScope.launch { show(id) } }
    })

    /** Selects what an operation made: one element, or several (a paste, copies). */
    private fun selectResult(result: Any?) {
        (result as? JSONObject)?.stringOrNull("element_id")?.let { choose(listOf(it)) }
        (result as? JSONObject)?.optJSONArray("element_ids")?.let { choose(it.strings()) }
    }

    // -- commands on the elements selected ---------------------------------------------

    fun duplicateSelection(menuId: String) = edit(
        "duplicate_elements",
        "menu_id" to menuId,
        "element_ids" to _selection.value,
        then = ::selectResult,
    )

    fun deleteSelection(menuId: String) =
        edit("delete_elements", "menu_id" to menuId, "element_ids" to _selection.value)

    /** `mode`: a key of the list `orders` of the choices. */
    fun orderSelection(menuId: String, mode: String) =
        edit("reorder_elements", "menu_id" to menuId, "element_ids" to _selection.value, "mode" to mode)

    /** `mode`: a key of the list `alignments`. */
    fun alignSelection(menuId: String, mode: String) =
        edit("align_elements", "menu_id" to menuId, "element_ids" to _selection.value, "mode" to mode)

    /** `axis`: a key of the list `distributions`; nothing moves with fewer than three elements. */
    fun distributeSelection(menuId: String, axis: String) =
        edit("distribute_elements", "menu_id" to menuId, "element_ids" to _selection.value, "axis" to axis)

    /** Moves the elements selected by these pixels of the menu, as one block; the arrows of a
     * keyboard pressed again and again are undone in one step. */
    fun moveSelection(menuId: String, dx: Int, dy: Int, merge: String = "") = edit(
        "move_elements",
        "menu_id" to menuId,
        "element_ids" to _selection.value,
        "dx" to dx,
        "dy" to dy,
        merge = merge,
    )

    /** Keeps the elements selected, to be pasted into a menu of this project or of another. */
    fun copySelection(menuId: String) {
        val count = _selection.value.size
        edit("copy_elements", "menu_id" to menuId, "element_ids" to _selection.value) {
            val said = context.resources.getQuantityString(R.plurals.editor_copied, count, count)
            _message.value = Message(said)
        }
    }

    fun cutSelection(menuId: String) =
        edit("cut_elements", "menu_id" to menuId, "element_ids" to _selection.value)

    /** Pastes what was copied or cut into the menu, and selects it. */
    fun paste(menuId: String) = edit("paste_elements", "menu_id" to menuId, then = ::selectResult)

    fun addMenu(menuId: String? = null) {
        val then: (Any?) -> Unit = { result ->
            (result as? JSONObject)?.stringOrNull("menu_id")?.let(::selectMenu)
        }
        if (menuId == null) {
            edit("add_menu", then = then)
        } else {
            edit("duplicate_menu", "menu_id" to menuId, then = then)
        }
    }

    /** Gives a title the standard pop-up menu, in place of the one that it may have, and chooses
     * it; the screen is then told (`shown`), on its own thread. */
    fun createPopup(titleId: String, shown: () -> Unit) = edit("create_popup", "title_id" to titleId) { result ->
        (result as? JSONObject)?.stringOrNull("menu_id")?.let { menuId ->
            selectMenu(menuId)
            viewModelScope.launch { shown() }
        }
    }

    /** Reads the video of a title again, as **Analyze again** does on the computer: what the
     * analysis learned is replaced, and the choices that still hold stay, those of its tracks
     * among them. A video that cannot be read changes nothing. */
    fun analyzeAgain(titleId: String) =
        edit("reanalyze_title", "title_id" to titleId, slow = true, then = ::reportAnalyses)

    // -- saving and closing ------------------------------------------------------------

    /** Writes the project to its file, or asks where if it has none yet. */
    fun save(then: () -> Unit = {}) {
        val uri = _project.value?.uri.orEmpty()
        if (uri.isEmpty()) {
            afterSave = then
            _saveAsWanted.value = true
        } else {
            write(Uri.parse(uri), then)
        }
    }

    /** Writes the project to another file, asked to the user. */
    fun saveAsNew() {
        afterSave = {}
        _saveAsWanted.value = true
    }

    fun saveAsAsked() {
        _saveAsWanted.value = false
    }

    /** The place chosen to save the project; null: the user gave up. */
    fun savedTo(uri: Uri?) {
        val then = afterSave
        afterSave = {}
        if (uri == null) return
        files.keepAccess(uri)
        write(uri, then)
    }

    private fun write(uri: Uri, then: () -> Unit) =
        task(R.string.editor_not_saved, slow = true, offerSaveAs = true) {
            val target = File(context.cacheDir, "save.bdstyler")
            val folder = files.pathOf(uri)?.parentFile?.path ?: ""
            call("editor_export", target.path, folder).stringOrNull("error")?.let { throw IOException(it) }
            files.write(target, uri)
            val (name, _) = files.describe(uri)
            show(call("editor_saved", name, folder, uri.toString()).getJSONObject("state"))
            _message.value = Message(context.getString(R.string.editor_saved_message, name))
            then()
        }

    fun requestClose() = task {
        val state = call("editor_state").optJSONObject("state")
        if (state?.getBoolean("dirty") == true) _closing.value = true else forget()
    }

    fun keepOpen() {
        _closing.value = false
    }

    fun saveAndClose() {
        _closing.value = false
        save { close() }
    }

    /** Closes the project, giving up its unsaved changes. */
    fun close() = task { forget() }

    private fun forget() {
        Core.call(context, "editor_close")
        _closing.value = false
        _videos.value = null
        _project.value = null
        _selection.value = emptyList()
        _menuId.value = null
        _titleId.value = null
        _message.value = null
        _usage.value = null
        _check.value = null
        _simulation.value = null
        _templateDraft.value = null
        _pictures.value = emptyMap()
        readRecoverable()
    }

    // -- the templates of the user ---------------------------------------------------------

    /** Proposes to make a template of the project, under a name asked ([saveTemplate]). */
    fun askTemplate() = task {
        _templateDraft.value = TemplateDraft(call("editor_template_name").getString("name"))
    }

    fun editTemplate(draft: TemplateDraft) {
        _templateDraft.value = draft
    }

    fun dropTemplate() {
        _templateDraft.value = null
    }

    /** Makes a template of the project; where another has this name, it asks first, unless
     * `replace`. */
    fun saveTemplate(name: String, description: String, replace: Boolean) =
        task(R.string.template_not_saved, slow = true) {
            val response = call("editor_save_template", name, description, replace)
            if (response.getBoolean("exists")) {
                _templateDraft.value = TemplateDraft(name, description, taken = response.getString("name"))
            } else {
                _templateDraft.value = null
                if (succeeded(response, R.string.template_not_saved)) {
                    _message.value = Message(context.getString(R.string.template_saved, response.getString("name")))
                    readChoices()
                }
            }
        }

    /** Adds the template of the file chosen to those of the user. */
    fun importTemplate(uri: Uri) = task(R.string.template_not_imported, slow = true) {
        val (name, size) = files.describe(uri)
        if (size != null && size > TEMPLATE_LIMIT) {
            throw IOException(context.getString(R.string.template_too_large, name))
        }
        val copy = File(context.cacheDir, "import.bdtemplate")
        try {
            files.read(uri, copy, TEMPLATE_LIMIT, R.string.template_too_large)
            val response = call("editor_import_template", copy.path)
            val error = response.stringOrNull("error")
            if (error != null) {
                _notice.value = Notice(R.string.template_not_imported, "$name\n\n$error")
            } else {
                val said = if (response.getBoolean("new")) R.string.template_imported else R.string.template_already
                _message.value = Message(context.getString(said, response.getString("name")))
                readChoices()
            }
        } finally {
            copy.delete()
        }
    }

    /** Writes the template `key` to the file chosen, to share it. The picker has made that file
     * already: a failure removes it. */
    fun exportTemplate(key: String, uri: Uri) = task(R.string.template_not_exported, slow = true) {
        val copy = File(context.cacheDir, "export.bdtemplate")
        var begun = false
        var done = false
        try {
            val response = call("editor_export_template", key, copy.path)
            if (succeeded(response, R.string.template_not_exported)) {
                files.write(copy, uri) { begun = true }
                done = true
                _message.value = Message(context.getString(R.string.template_exported, response.getString("name")))
            }
        } finally {
            copy.delete()
            if (!done) files.discard(uri, begun)
        }
    }

    /** Gives the template `key` another name and description; `renamed` is then run on the thread
     * of the screen, unless the core refused (a name that another template has). */
    fun renameTemplate(key: String, name: String, description: String, renamed: () -> Unit) =
        task(R.string.template_not_renamed) {
            val response = call("editor_rename_template", key, name, description)
            if (succeeded(response, R.string.template_not_renamed)) viewModelScope.launch { renamed() }
            readChoices()
        }

    fun deleteTemplate(key: String) = task(R.string.template_not_deleted) {
        val response = call("editor_delete_template", key)
        if (succeeded(response, R.string.template_not_deleted)) {
            _message.value = Message(context.getString(R.string.template_deleted, response.getString("name")))
        }
        readChoices()
    }

    /** Whether what was asked was done; if not, its error is shown in a dialog titled `title`. */
    private fun succeeded(response: JSONObject, @StringRes title: Int): Boolean {
        val error = response.stringOrNull("error") ?: return true
        _notice.value = Notice(title, error)
        return false
    }

    /** The lists of the editor read again: the templates of the user have changed. */
    private fun readChoices() {
        _choices.value = parseChoices(call("editor_choices"))
    }

    // -- the disc tried with the remote control -------------------------------------------

    /** Tries the disc from the menu `menuId` (`bdstyler_android.simulation`). */
    fun simulate(menuId: String) = task(slow = true) {
        playedMenu = null
        played(parseSimulation(call("editor_simulate", "start", menuId)))
    }

    /** A key of the remote but a press on a button: an arrow, Top Menu, a chapter… */
    fun remote(key: String) = task {
        if (_simulation.value != null) played(parseSimulation(call("editor_simulate", key)))
    }

    /** OK: on the button that has the keys once the keys pressed before it have been played,
     * which the screen may not show yet. */
    fun ok() = task { _simulation.value?.focus?.let(::activate) }

    /** A touch on a button of the menu shown. */
    fun press(buttonId: String) = task { activate(buttonId) }

    /** Activates a button, on the thread of the core. One that stays on the screen is drawn
     * activated for a moment, as on the computer. */
    private fun activate(buttonId: String) {
        if (_simulation.value == null) return
        var state = parseSimulation(call("editor_simulate", "activate", buttonId))
        if (state.focus == buttonId) state = state.copy(pressed = true)
        played(state)
        if (state.pressed) {
            viewModelScope.launch {
                delay(ACTIVATED_MS)
                if (_simulation.compareAndSet(state, state.copy(pressed = false))) refreshPictures()
            }
        }
    }

    /** Back to the editor, on the last menu that was played, as the tabs of the computer are. */
    fun stopSimulation() = task {
        _simulation.value = null
        val menu = playedMenu
        if (menu != null && menu != _menuId.value && _project.value?.menu(menu) != null) {
            selectMenu(menu)
        } else {
            refreshPictures()
        }
    }

    private fun played(state: SimulationState) {
        state.menuId?.let { playedMenu = it }
        _simulation.value = state
        refreshPictures()
    }

    // -- pictures ----------------------------------------------------------------------

    /**
     * Draws the elements of the menu shown, or of the one that the simulation shows; only the
     * latest request asked for is served.
     *
     * A picture that the menu shows is taken from the menu, never fetched again: the pictures of
     * one menu may weigh more than `drawn` keeps, which then forgets each of them in turn.
     */
    private fun refreshPictures() {
        val request = pictureRequests.incrementAndGet()
        task {
            if (request != pictureRequests.get()) return@task
            val played = _simulation.value
            val menu = (if (played == null) _menuId.value else played.menuId) ?: return@task
            val answer = if (played == null) {
                call("editor_pictures", menu, _buttonState.value)
            } else {
                // As on a player: the button that has the keys is selected, the others are not.
                val focused = if (played.pressed) "activated" else "selected"
                call("editor_pictures", menu, "normal", played.focus.orEmpty(), focused)
            }
            val shown = _pictures.value.values
                .filter { it.key != null && it.image != null }
                .associate { it.key to it.image }
            val found = HashMap<String, ElementPicture>()
            for (id in answer.keys()) {
                val picture = answer.getJSONObject(id)
                if (picture.has("error")) {
                    found[id] = ElementPicture(null, picture.getString("error"))
                    continue
                }
                val key = picture.getString("key")
                val width = picture.getInt("width")
                val height = picture.getInt("height")
                val image = shown[key]
                    ?: drawn.get(key)
                    ?: bitmap(key, width, height)?.also { drawn.put(key, it) }
                found[id] = ElementPicture(
                    image,
                    key = key,
                    left = picture.getInt("left"),
                    top = picture.getInt("top"),
                    width = width,
                    height = height,
                    boxWidth = picture.getInt("box_width"),
                    boxHeight = picture.getInt("box_height"),
                )
            }
            _pictures.value = found
        }
    }

    /**
     * Whether a window shows the size of the disc: the tablet's does, the phone's editor does not,
     * and asking costs a call to the core after every change.
     */
    fun wantUsage(wanted: Boolean) {
        usageWanted = wanted
        if (wanted) {
            refreshUsage()
        } else {
            usageRequests.incrementAndGet() // an answer on its way is not wanted any more
            _usage.value = null
        }
    }

    /**
     * Asks how full the disc may get, a moment after the last change (an edit often follows another):
     * only the latest request is served, and a failure leaves the gauge as it was.
     */
    private fun refreshUsage() {
        val request = usageRequests.incrementAndGet()
        if (!usageWanted) return
        viewModelScope.launch {
            delay(USAGE_DELAY_MS)
            if (request != usageRequests.get()) return@launch
            task {
                if (request != usageRequests.get() || _project.value == null) return@task
                runCatching { parseUsage(call("editor_usage")) }
                    .onFailure { Log.e(TAG, "The size of the disc could not be told", it) }
                    .getOrNull()
                    // The window may have gone, or the project been closed, while the core worked.
                    ?.let { if (request == usageRequests.get() && usageWanted) _usage.value = it }
            }
        }
    }

    private fun bitmap(key: String, width: Int, height: Int): ImageBitmap? {
        val pixels = Core.bridge(context).callAttr("editor_picture", key).toJava(ByteArray::class.java)
        if (pixels.size != width * height * 4) return null // forgotten meanwhile
        val bitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
        bitmap.copyPixelsFromBuffer(ByteBuffer.wrap(pixels))
        return bitmap.asImageBitmap()
    }

    /** The picture of a file of the user's, or the frame of a video at `atMs` (the first one by
     * default); null if unreadable. */
    suspend fun fileImage(path: String, video: Boolean, atMs: Long = 0): ImageBitmap? = withContext(Dispatchers.IO) {
        val key = "$path|${File(path).lastModified()}|$atMs"
        loaded.get(key)
            ?: runCatching { if (video) files.videoFrame(path, atMs) else files.picture(path) }
                .getOrNull()
                ?.asImageBitmap()
                ?.also { loaded.put(key, it) }
    }

    // -- files ----------------------------------------------------------------------------

    /** The videos of the phone, to choose those of `purpose`. */
    fun chooseVideos(purpose: Purpose) {
        _videos.value = VideoChoice(purpose)
        viewModelScope.launch(Dispatchers.IO) {
            val read = runCatching { queryVideos(context) }
                .onFailure { Log.e(TAG, "The videos could not be read", it) }
            _videos.update { current ->
                if (current?.purpose != purpose) {
                    current
                } else {
                    read.fold({ current.copy(videos = it) }, { current.copy(error = it) })
                }
            }
        }
    }

    /** Several videos can be added at once; the other purposes take one, chosen at a touch. */
    fun toggleVideo(video: Video) {
        val choice = _videos.value ?: return
        if (choice.purpose == Purpose.AddVideos) {
            val selected = if (video.id in choice.selected) choice.selected - video.id else choice.selected + video.id
            _videos.value = choice.copy(selected = selected)
        } else {
            _videos.value = choice.copy(selected = listOf(video.id))
            closeVideos(keep = true)
        }
    }

    fun closeVideos(keep: Boolean) {
        val choice = _videos.value ?: return
        _videos.value = null
        if (!keep) return
        val byId = choice.videos.orEmpty().associateBy { it.id }
        val paths = choice.selected.mapNotNull { byId[it]?.path }
        if (paths.isEmpty()) return
        when (val purpose = choice.purpose) {
            Purpose.AddVideos -> edit("add_videos", "paths" to paths, slow = true, then = ::reportAnalyses)
            is Purpose.TitleVideo -> edit(
                "assign_video",
                "title_id" to purpose.titleId,
                "path" to paths.first(),
                slow = true,
                then = ::reportAnalyses,
            )
            is Purpose.BackgroundVideo -> edit(
                "set_menu",
                "menu_id" to purpose.menuId,
                "field" to "background.video_path",
                "value" to paths.first(),
                slow = true, // its length is measured, which may read the whole file
            )
            is Purpose.Relink -> edit("relink", "old" to purpose.path, "new" to paths.first())
            else -> {}
        }
    }

    fun videosRefused() {
        _notice.value = Notice(R.string.editor_error, context.getString(R.string.videos_refused))
    }

    private fun reportAnalyses(result: Any?) {
        val errors = (result as? JSONObject)?.optJSONArray("errors")?.strings().orEmpty()
        if (errors.isNotEmpty()) _notice.value = Notice(R.string.editor_analysis, errors.joinToString("\n"))
    }

    /** What an import of chapters left out, if anything. */
    private fun reportChapterFile(result: Any?) {
        val warnings = (result as? JSONObject)?.optJSONArray("warnings")?.strings().orEmpty()
        if (warnings.isNotEmpty()) _notice.value = Notice(R.string.chapter_file, warnings.joinToString("\n"))
    }

    /** The file chosen with a picker of Android, for [purpose]. */
    fun picked(uri: Uri?) {
        val purpose = purpose ?: return
        this.purpose = null
        if (uri == null) return
        task(slow = true) {
            // A file of chapters is only read: a copy of it in the cache is enough.
            val path = (if (purpose is Purpose.ChapterFile) files.cacheCopy(uri) else files.localFile(uri)).path
            when (purpose) {
                is Purpose.AddImage -> {
                    val (width, height) = files.pictureSize(path)
                    edit(
                        "add_element",
                        "menu_id" to purpose.menuId,
                        "kind" to "image",
                        "path" to path,
                        "width" to width,
                        "height" to height,
                        then = ::selectResult,
                    )
                }
                is Purpose.ElementImage -> edit(
                    "set_element",
                    "menu_id" to purpose.menuId,
                    "element_id" to purpose.elementId,
                    "field" to "path",
                    "value" to path,
                )
                is Purpose.ButtonImage -> {
                    val field = if (purpose.state.isEmpty()) "style.image_path" else "style.${purpose.state}.image_path"
                    edit(
                        "set_element",
                        "menu_id" to purpose.menuId,
                        "element_id" to purpose.elementId,
                        "field" to field,
                        "value" to path,
                    )
                }
                is Purpose.BackgroundImage -> edit(
                    "set_menu",
                    "menu_id" to purpose.menuId,
                    "field" to "background.image_path",
                    "value" to path,
                )
                is Purpose.Music -> edit("set_music", "menu_id" to purpose.menuId, "path" to path, slow = true)
                is Purpose.Subtitle -> edit("add_subtitle_file", "title_id" to purpose.titleId, "path" to path)
                is Purpose.ChapterFile -> edit(
                    "import_chapter_file",
                    "title_id" to purpose.titleId,
                    "path" to path,
                    then = ::reportChapterFile,
                )
                is Purpose.Relink -> edit("relink", "old" to purpose.path, "new" to path)
                else -> {}
            }
        }
    }

    /** Looks for the missing files among the videos, pictures and sounds of the phone. */
    fun findFiles() = task(slow = true) {
        val candidates = queryMediaPaths(context)
        edit("find_files", "candidates" to candidates, slow = true) { result ->
            val found = result as? Int ?: 0
            _notice.value = Notice(
                R.string.editor_missing_title,
                context.resources.getQuantityString(R.plurals.editor_found, found, found),
            )
        }
    }

    // -- compiling -----------------------------------------------------------------------

    fun checkProject() = task(slow = true) {
        _check.value = parseCheck(call("editor_check", editWorkFolder(context).path))
    }

    /** Compiles the project ([CompileService]), into Download/BDStyler, if nothing prevents it. */
    fun compile(draft: Boolean) = task(slow = true) {
        if (Compilation.state.value is Compilation.Running) return@task
        val folder = editWorkFolder(context)
        val checked = parseCheck(call("editor_check", folder.path))
        _check.value = checked
        if (checked.errors.isNotEmpty()) return@task
        val response = call("editor_write_copy", folder.path)
        response.stringOrNull("error")?.let {
            _notice.value = Notice(R.string.editor_error, it)
            return@task
        }
        CompileService.start(
            context,
            JSONObject()
                .put("project", true)
                .put("work_dir", folder.path)
                .put("name", response.getString("name").ifBlank { "BDStyler" })
                .put("output_dir", discImagesFolder().path)
                .put("draft", draft),
        )
    }

    fun stopCompilation() = CompileService.stop(context)
}

/** A value as JSON takes it: `null` stays, maps and lists become objects and arrays. */
private fun jsonValue(value: Any?): Any = when (value) {
    null -> JSONObject.NULL
    is Map<*, *> -> JSONObject().also { json ->
        for ((name, each) in value) json.put(name as String, jsonValue(each))
    }
    is List<*> -> JSONArray().also { array -> for (each in value) array.put(jsonValue(each)) }
    else -> value
}
