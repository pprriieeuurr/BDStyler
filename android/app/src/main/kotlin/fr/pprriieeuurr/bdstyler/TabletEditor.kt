package fr.pprriieeuurr.bdstyler

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.focusable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.MutableState
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.KeyEvent
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.isAltPressed
import androidx.compose.ui.input.key.isCtrlPressed
import androidx.compose.ui.input.key.isMetaPressed
import androidx.compose.ui.input.key.isShiftPressed
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.input.key.type
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.delay

/** A window narrower than this opens with the side panel shut: the menu would be too small. */
private val WIDE_WINDOW = 1000.dp

/** How long a message stays in the status bar. */
private const val MESSAGE_MS = 4_000L

/** The arrows of a keyboard, and the step of a pixel of the menu each makes. */
private val ARROWS = mapOf(
    Key.DirectionLeft to IntOffset(-1, 0),
    Key.DirectionRight to IntOffset(1, 0),
    Key.DirectionUp to IntOffset(0, -1),
    Key.DirectionDown to IntOffset(0, 1),
)

/**
 * The editor on a large screen: the window of 2.0 (`gui/shell`): a title bar with the search for a
 * command, a toolbar with the gauge of the disc, the menus, the titles and the layers on the left,
 * the menu in the middle, the inspector on the right and a status bar with the zoom.
 * `busy`: the sample disc is being compiled; `working`: the core is busy with a long task;
 * `covered`: something is drawn over the window (the list of videos), so its shortcuts must not
 * act on what cannot be seen.
 */
@Composable
fun TabletEditor(editor: EditorContext, busy: Boolean, working: Boolean, covered: Boolean = false) {
    val bd = LocalBd.current
    val model = editor.model
    val project = editor.project
    val menuId by model.menuId.collectAsState()
    val selection by model.selection.collectAsState()
    val titleId by model.titleId.collectAsState()
    val usage by model.usage.collectAsState()
    val message by model.message.collectAsState()
    val closing by model.closing.collectAsState()
    val menu = project.menu(menuId)
    val chosen = menu?.elements?.filter { it.id in selection }.orEmpty()
    val chosenIds = chosen.joinToString(",") { it.id } // one value, which a screen turned keeps
    // The title that the side panel marks: the one chosen there or, a pop-up menu not being among the menus,
    // the one that the menu on the screen is shown over.
    val markedTitle = titleId ?: project.popupOwner(menuId)?.id
    val title = project.title(markedTitle)
    val width = with(LocalDensity.current) { LocalWindowInfo.current.containerSize.width.toDp() }
    val metrics = metricsFor(width)
    val view = remember { CanvasView() }
    var sidebar by rememberSaveable { mutableStateOf(width >= WIDE_WINDOW) }
    var inspector by rememberSaveable { mutableStateOf(true) }
    var tab by rememberSaveable { mutableIntStateOf(INSPECTOR_PROPERTIES) }
    var compile by rememberSaveable { mutableStateOf(false) }
    // Kept here, not in the Compile window: the window steps aside while the videos are listed, and what
    // was chosen in it must still be there when it comes back. A closed window forgets it.
    val draft = rememberSaveable { mutableStateOf(false) }
    LaunchedEffect(compile) { if (!compile) draft.value = false }
    val rootFocus = remember { FocusRequester() }
    val searchFocus = remember { FocusRequester() }
    var rootFocused by remember { mutableStateOf(false) }
    var searching by remember { mutableStateOf(false) }
    // The keyboard goes to the window itself: a field that had it applies what was typed, and the
    // shortcuts of the window work (they do only while the window has the keyboard).
    val toWindow = remember<() -> Unit> { { runCatching { rootFocus.requestFocus() } } }

    // The size of the disc is asked of the core only while a window shows it.
    DisposableEffect(model) {
        model.wantUsage(true)
        onDispose { model.wantUsage(false) }
    }
    // A menu is seen whole when it is chosen.
    LaunchedEffect(menu?.id) { view.fit() }
    // Choosing an element takes the inspector off the tab of a title. It is the change that counts,
    // not what is chosen when the window comes back after the screen has turned.
    var seenElements by rememberSaveable { mutableStateOf(chosenIds) }
    LaunchedEffect(chosenIds) {
        if (chosenIds == seenElements) return@LaunchedEffect
        seenElements = chosenIds
        if (chosenIds.isNotEmpty() && tab == INSPECTOR_TITLE) tab = INSPECTOR_PROPERTIES
    }
    // And a title that is no longer chosen (an element took its place, or the title is gone) leaves
    // the tab of the title: it has nothing to show.
    var seenTitle by rememberSaveable { mutableStateOf(titleId) }
    LaunchedEffect(titleId) {
        if (titleId == seenTitle) return@LaunchedEffect
        seenTitle = titleId
        if (titleId == null && tab == INSPECTOR_TITLE) tab = INSPECTOR_PROPERTIES
    }
    // Whatever takes the place of a field that had the keyboard (another element, another tab, a
    // dialog that is done with) leaves it to the window. A touch on the menu or on the side panel
    // does so first (`takingKeyboardOnPress`), so that a value typed and not yet confirmed is applied
    // to the element it was typed for before another is chosen.
    // Not while something covers the window (the videos, the simulation): it has the keyboard, which
    // comes back to the window as soon as it is closed.
    LaunchedEffect(menuId, chosenIds, titleId, tab, closing, covered) { if (!closing && !covered) toWindow() }
    LaunchedEffect(message) {
        val shown = message ?: return@LaunchedEffect
        delay(MESSAGE_MS)
        model.dismissMessage(shown)
    }

    // A pane that goes takes with it the field that had the keyboard: the window takes it first, so
    // that what was typed is applied and the shortcuts still work.
    val toggleSidebar: () -> Unit = {
        toWindow()
        sidebar = !sidebar
    }
    val toggleInspector: () -> Unit = {
        toWindow()
        inspector = !inspector
    }

    // The title chosen shows in the inspector, which comes back if it was hidden, as on the computer.
    val showTitle: (String) -> Unit = {
        model.selectTitle(it)
        tab = INSPECTOR_TITLE
        inspector = true
    }

    val commands = windowCommands(
        editor,
        menu,
        chosen,
        view,
        toggleSidebar = toggleSidebar,
        toggleInspector = toggleInspector,
        openCompile = { compile = true },
        showTitle = showTitle,
    )

    // Undo, redo, the clipboard, the selection and its arrows, delete and escape are the window's
    // only while no field has the keyboard: in a field they are the field's own.
    fun shortcut(event: KeyEvent): Boolean {
        if (covered || event.type != KeyEventType.KeyDown) return false
        val control = event.isCtrlPressed || event.isMetaPressed
        return when {
            control && event.key == Key.S -> {
                toWindow()
                if (event.isShiftPressed) model.saveAsNew() else model.save()
                true
            }
            control && event.key == Key.Z && rootFocused -> {
                if (event.isShiftPressed) model.redo() else model.undo()
                true
            }
            control && event.key == Key.Y && rootFocused -> {
                model.redo()
                true
            }
            control && event.key == Key.D && rootFocused -> {
                if (menu != null && chosen.isNotEmpty()) model.duplicateSelection(menu.id)
                true
            }
            control && event.key == Key.C && rootFocused -> {
                if (menu != null && chosen.isNotEmpty()) model.copySelection(menu.id)
                true
            }
            control && event.key == Key.X && rootFocused -> {
                if (menu != null && chosen.isNotEmpty()) model.cutSelection(menu.id)
                true
            }
            control && event.key == Key.V && rootFocused -> {
                if (menu != null && project.canPaste) model.paste(menu.id)
                true
            }
            control && event.key == Key.A && rootFocused -> {
                model.selectAll()
                true
            }
            control && event.key == Key.Zero -> {
                view.fit()
                true
            }
            control && event.key == Key.One -> {
                if (menu != null) view.actualSize(menu)
                true
            }
            event.isAltPressed && event.key == Key.Q -> {
                runCatching { searchFocus.requestFocus() }
                true
            }
            event.key == Key.Delete && rootFocused && menu != null && chosen.isNotEmpty() -> {
                model.deleteSelection(menu.id)
                true
            }
            event.key == Key.Escape && rootFocused -> {
                model.select(null)
                model.selectTitle(null)
                true
            }
            event.key == Key.F5 && menu != null -> {
                toWindow() // a value typed is applied first
                model.simulate(menu.id)
                true
            }
            // the arrows move what is selected by a pixel of the menu, by 10 with Shift
            !control && !event.isAltPressed && rootFocused && menu != null && chosen.isNotEmpty() &&
                event.key in ARROWS -> {
                val step = ARROWS.getValue(event.key)
                val times = if (event.isShiftPressed) 10 else 1
                model.moveSelection(menu.id, step.x * times, step.y * times, merge = "nudge-$chosenIds")
                true
            }
            else -> false
        }
    }

    Box(Modifier.fillMaxSize().background(bd.canvas).safeDrawingPadding()) {
        CompositionLocalProvider(LocalKeyboardHome provides toWindow) {
            Column(
                Modifier
                    .fillMaxSize()
                    .onPreviewKeyEvent(::shortcut)
                    .focusRequester(rootFocus)
                    .onFocusChanged { rootFocused = it.isFocused }
                    .focusable(),
            ) {
                TabletTitleBar(
                    editor = editor,
                    metrics = metrics,
                    commands = commands,
                    searchRequester = searchFocus,
                    searching = { searching = it },
                    toWindow = toWindow,
                    sidebar = sidebar,
                    inspector = inspector,
                    toggleSidebar = toggleSidebar,
                    toggleInspector = toggleInspector,
                    openCompile = { compile = true },
                )
                if (working) LinearProgressIndicator(Modifier.fillMaxWidth())
                TabletToolbar(editor, menu, chosen, usage, metrics, simulate = {
                    toWindow() // a value typed is applied first
                    if (menu != null) model.simulate(menu.id)
                }) { compile = true }
                Row(Modifier.weight(1f).fillMaxWidth()) {
                    if (sidebar) {
                        TabletSidebar(
                            editor,
                            menu,
                            chosen,
                            markedTitle,
                            metrics,
                            showTitle = showTitle,
                            modifier = Modifier.width(metrics.sidebarWidth).takingKeyboardOnPress(toWindow),
                        )
                        Hairline(vertical = true)
                    }
                    Column(Modifier.weight(1f).fillMaxHeight()) {
                        if (project.missing.isNotEmpty()) MissingBanner(project.missing.size) { compile = true }
                        if (menu != null) {
                            CanvasViewport(
                                editor,
                                menu,
                                chosen,
                                view,
                                Modifier.weight(1f).fillMaxWidth().takingKeyboardOnPress(toWindow),
                            )
                        } else {
                            NoMenu(editor)
                        }
                    }
                    if (inspector) {
                        Hairline(vertical = true)
                        TabletInspector(
                            editor,
                            menu,
                            chosen,
                            title,
                            tab,
                            { tab = it },
                            Modifier.width(metrics.inspectorWidth),
                        )
                    }
                }
                TabletStatusBar(
                    editor = editor,
                    menu = menu,
                    chosen = chosen,
                    message = message,
                    view = view,
                    metrics = metrics,
                    sidebar = sidebar,
                    inspector = inspector,
                    toggleSidebar = toggleSidebar,
                    toggleInspector = toggleInspector,
                )
            }
        }
        // While the search is open, a touch anywhere under the title bar ends it: a touch on what
        // cannot take the keyboard does not take it from the field, and the list would stay up.
        if (searching) {
            Box(
                Modifier
                    .fillMaxSize()
                    .padding(top = metrics.titleHeight)
                    .pointerInput(Unit) { detectTapGestures { toWindow() } },
            )
        }
    }

    // A dialog is a window of its own, above the screen: it steps aside while the list of videos
    // is shown (the Choose of a missing video), and comes back with what is left to find.
    if (compile && !covered) {
        CompileDialog(editor, usage, busy, draft, dismiss = { compile = false }) { issue ->
            toWindow() // a value typed behind the dialog is applied before the selection moves
            compile = false
            when {
                issue.menuId != null -> {
                    model.selectMenu(issue.menuId)
                    model.selectAlone(issue.elementId)
                    if (issue.elementId == null) {
                        // A problem of the menu is listed with the properties of the menu.
                        tab = INSPECTOR_PROPERTIES
                        inspector = true
                    }
                }
                issue.titleId != null -> {
                    model.selectTitle(issue.titleId)
                    tab = INSPECTOR_TITLE
                    inspector = true
                }
            }
        }
    }
}

/** Files that the project needs and that the phone cannot find: the settings of the disc list them. */
@Composable
private fun MissingBanner(count: Int, show: () -> Unit) {
    val bd = LocalBd.current
    Row(
        Modifier.fillMaxWidth().background(bd.warningSoft).padding(start = 12.dp, end = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        GlyphIcon("warning", tint = bd.warning, size = 18.dp)
        Text(
            pluralStringResource(R.plurals.editor_missing, count, count),
            color = bd.warningText,
            fontSize = 13.sp,
            modifier = Modifier.weight(1f),
        )
        TextButton(onClick = show) { Text(stringResource(R.string.editor_show)) }
    }
}

/** A project without a menu: there is nothing to draw on. */
@Composable
private fun NoMenu(editor: EditorContext) {
    Column(
        Modifier.fillMaxSize().padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(12.dp, Alignment.CenterVertically),
    ) {
        Text(stringResource(R.string.editor_no_menu), color = LocalBd.current.muted)
        Button(onClick = { editor.model.addMenu() }) { Text(stringResource(R.string.menu_add)) }
    }
}

/**
 * The compilation of the disc, in a window over the editor: its settings and colors, what is wrong
 * with the project, and the compilation itself (those of the phone's third tab), under the gauge
 * of the disc in words.
 */
@Composable
private fun CompileDialog(
    editor: EditorContext,
    usage: UsageState?,
    busy: Boolean,
    draft: MutableState<Boolean>,
    dismiss: () -> Unit,
    jump: (IssueState) -> Unit,
) {
    val bd = LocalBd.current
    val shape = RoundedCornerShape(16.dp)
    Dialog(onDismissRequest = dismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        // Nine tenths of the window, and no more than 760 dp: the cap goes before the fill.
        Box(Modifier.fillMaxWidth(0.92f), contentAlignment = Alignment.Center) {
            Column(
                Modifier
                    .widthIn(max = 760.dp)
                    .fillMaxWidth()
                    .fillMaxHeight(0.9f)
                    .clip(shape)
                    .background(bd.dialog)
                    .border(1.dp, bd.border, shape),
            ) {
                Row(
                    Modifier.fillMaxWidth().background(bd.dialogHeader).padding(start = 20.dp, end = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        stringResource(R.string.disc_compile),
                        color = bd.text,
                        fontSize = 16.sp,
                        fontWeight = FontWeight.SemiBold,
                        modifier = Modifier.weight(1f),
                    )
                    IconAction(icon = "close", description = stringResource(R.string.compile_close), onClick = dismiss)
                }
                Hairline()
                if (usage != null && usage.lines.isNotEmpty()) {
                    Column(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 10.dp)) {
                        for (line in usage.lines) Text(line, color = bd.muted, fontSize = 12.sp)
                    }
                    Hairline()
                }
                Box(Modifier.weight(1f).fillMaxWidth()) { DiscTab(editor, busy, draft, jump) }
            }
        }
    }
}

/** The icon of an alignment: `align_` and its key (left, hcenter, right, top, vcenter, bottom). */
private fun alignmentIcon(key: String) = "align_$key"

/** The icon of a distribution: `distribute_h` or `distribute_v`, as the desktop names them. */
private fun distributionIcon(key: String) = if (key == "vertical") "distribute_v" else "distribute_h"

/**
 * What the search for a command offers (`gui/shell/commands.py`): the main actions of the window,
 * each in its group, those that cannot be done now being dimmed.
 */
@Composable
private fun windowCommands(
    editor: EditorContext,
    menu: MenuState?,
    chosen: List<ElementState>,
    view: CanvasView,
    toggleSidebar: () -> Unit,
    toggleInspector: () -> Unit,
    openCompile: () -> Unit,
    showTitle: (String) -> Unit,
): List<Command> {
    val model = editor.model
    val project = editor.project
    val settings = LocalUiSettings.current
    val file = stringResource(R.string.command_group_file)
    val edit = stringResource(R.string.command_group_edit)
    val add = stringResource(R.string.command_group_add)
    val arrange = stringResource(R.string.command_group_arrange)
    val menus = stringResource(R.string.command_group_menu)
    val display = stringResource(R.string.command_group_view)
    val menuId = menu?.id
    val some = menuId != null && chosen.isNotEmpty()
    val movable = some && chosen.any { !it.locked }
    val ofDisc = menuId != null && project.popupOwner(menuId) == null // and not the pop-up menu of a title
    val commands = mutableListOf<Command>()

    commands += Command(
        stringResource(R.string.editor_save), file, icon = "save",
        enabled = project.dirty || project.uri.isEmpty(),
    ) { model.save() }
    commands += Command(stringResource(R.string.editor_save_as), file, icon = "save_as", enabled = true) { model.saveAsNew() }
    commands += Command(stringResource(R.string.template_save_as), file, icon = "template", enabled = true) {
        editor.saveAsTemplate()
    }
    commands += Command(stringResource(R.string.disc_compile), file, icon = "compile", enabled = true, run = openCompile)
    commands += Command(stringResource(R.string.editor_close), file, icon = "arrow_left", enabled = true) {
        model.requestClose()
    }

    commands += Command(stringResource(R.string.editor_undo), edit, icon = "undo", enabled = project.canUndo) { model.undo() }
    commands += Command(stringResource(R.string.editor_redo), edit, icon = "redo", enabled = project.canRedo) { model.redo() }
    commands += Command(stringResource(R.string.element_duplicate), edit, icon = "duplicate", enabled = some) {
        if (menuId != null) model.duplicateSelection(menuId)
    }
    commands += Command(stringResource(R.string.editor_delete), edit, icon = "delete", enabled = some) {
        if (menuId != null) model.deleteSelection(menuId)
    }
    commands += Command(stringResource(R.string.element_copy), edit, icon = "copy", enabled = some) {
        if (menuId != null) model.copySelection(menuId)
    }
    commands += Command(stringResource(R.string.element_cut), edit, icon = "cut", enabled = some) {
        if (menuId != null) model.cutSelection(menuId)
    }
    commands += Command(
        stringResource(R.string.element_paste), edit, icon = "paste",
        enabled = menuId != null && project.canPaste,
    ) {
        if (menuId != null) model.paste(menuId)
    }
    commands += Command(
        stringResource(R.string.element_select_all), edit, icon = "select_all",
        enabled = menu?.elements?.any { it.visible } == true,
    ) { model.selectAll() }

    commands += Command(stringResource(R.string.element_text), add, icon = "text", enabled = menuId != null) {
        if (menuId != null) model.addElement(menuId, "text")
    }
    commands += Command(stringResource(R.string.element_image), add, icon = "image", enabled = menuId != null) {
        if (menuId != null) editor.choose(Purpose.AddImage(menuId))
    }
    commands += Command(stringResource(R.string.element_button), add, icon = "button", enabled = menuId != null) {
        if (menuId != null) model.addElement(menuId, "button")
    }
    for (shape in editor.choices.list("shapes")) {
        commands += Command(
            stringResource(R.string.element_shape) + " · " + shape.name, add, icon = "shape",
            enabled = menuId != null,
        ) {
            if (menuId != null) model.addElement(menuId, "shape", shape.key)
        }
    }
    commands += Command(stringResource(R.string.titles_add_videos), add, icon = "video_add", enabled = true) {
        editor.choose(Purpose.AddVideos)
    }
    commands += Command(stringResource(R.string.titles_add_slot), add, icon = "slot", enabled = true) {
        model.addSlot(showTitle)
    }
    commands += Command(stringResource(R.string.toolbar_new_menu), add, icon = "menu_new", enabled = true) { model.addMenu() }

    for (alignment in editor.choices.list("alignments")) {
        commands += Command(alignment.name, arrange, icon = alignmentIcon(alignment.key), enabled = movable) {
            if (menuId != null) model.alignSelection(menuId, alignment.key)
        }
    }
    for (distribution in editor.choices.list("distributions")) {
        commands += Command(
            distribution.name, arrange, icon = distributionIcon(distribution.key),
            enabled = movable && chosen.size >= 3,
        ) {
            if (menuId != null) model.distributeSelection(menuId, distribution.key)
        }
    }
    for (order in editor.choices.list("orders")) {
        commands += Command(order.name, arrange, icon = order.key, enabled = some) {
            if (menuId != null) model.orderSelection(menuId, order.key)
        }
    }

    commands += Command(stringResource(R.string.menu_duplicate), menus, icon = "duplicate", enabled = ofDisc) {
        if (menuId != null) model.addMenu(menuId)
    }
    commands += Command(
        stringResource(R.string.menu_delete), menus, icon = "delete",
        enabled = ofDisc && project.menus.size > 1,
    ) {
        if (menuId != null) model.edit("delete_menu", "menu_id" to menuId)
    }
    commands += Command(
        stringResource(R.string.menu_set_main), menus, icon = "star",
        enabled = ofDisc && menuId != project.topMenuId,
    ) {
        if (menuId != null) model.edit("set_top_menu", "menu_id" to menuId)
    }
    commands += Command(stringResource(R.string.menu_auto_navigation), menus, icon = "auto_nav", enabled = menuId != null) {
        if (menuId != null) model.edit("auto_navigation", "menu_id" to menuId)
    }

    commands += Command(stringResource(R.string.menu_simulate), menus, icon = "simulation", enabled = menuId != null) {
        if (menuId != null) model.simulate(menuId)
    }

    commands += Command(stringResource(R.string.zoom_in), display, icon = "zoom_in", enabled = menu != null) {
        if (menu != null) view.zoomBy(menu, 1.25f)
    }
    commands += Command(stringResource(R.string.zoom_out), display, icon = "zoom_out", enabled = menu != null) {
        if (menu != null) view.zoomBy(menu, 1f / 1.25f)
    }
    commands += Command(stringResource(R.string.zoom_fit), display, icon = "zoom_fit", enabled = menu != null) { view.fit() }
    commands += Command(stringResource(R.string.zoom_actual), display, icon = "zoom_100", enabled = menu != null) {
        if (menu != null) view.actualSize(menu)
    }
    commands += Command(stringResource(R.string.tablet_sidebar), display, icon = "pane_menus", enabled = true, run = toggleSidebar)
    commands += Command(stringResource(R.string.tablet_inspector), display, icon = "pane_format", enabled = true, run = toggleInspector)
    // Named as the desktop names them ("Dark mode"), so that the search finds them by those words.
    commands += Command(stringResource(R.string.command_appearance_dark), display, icon = "appearance_dark", enabled = true) {
        settings.chooseAppearance(Appearance.DARK)
    }
    commands += Command(stringResource(R.string.command_appearance_light), display, icon = "appearance_light", enabled = true) {
        settings.chooseAppearance(Appearance.LIGHT)
    }
    commands += Command(stringResource(R.string.command_appearance_system), display, icon = "appearance_system", enabled = true) {
        settings.chooseAppearance(Appearance.SYSTEM)
    }
    return commands
}
