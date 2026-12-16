package fr.pprriieeuurr.bdstyler

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.focusable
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
import androidx.compose.runtime.LaunchedEffect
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
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.delay

/** A window narrower than this opens with the side panel shut: the menu would be too small. */
private val WIDE_WINDOW = 1000.dp

/** How long a message stays in the status bar. */
private const val MESSAGE_MS = 4_000L

/**
 * The editor on a large screen: the window of 2.0 (`gui/shell`): a title bar with the search for a
 * command, a toolbar with the gauge of the disc, the menus, the titles and the layers on the left,
 * the menu in the middle, the inspector on the right and a status bar with the zoom.
 * `busy`: the sample disc is being compiled; `working`: the core is busy with a long task.
 */
@Composable
fun TabletEditor(editor: EditorContext, busy: Boolean, working: Boolean) {
    val bd = LocalBd.current
    val model = editor.model
    val project = editor.project
    val focus = LocalFocusManager.current
    val menuId by model.menuId.collectAsState()
    val elementId by model.elementId.collectAsState()
    val titleId by model.titleId.collectAsState()
    val usage by model.usage.collectAsState()
    val message by model.message.collectAsState()
    val menu = project.menus.firstOrNull { it.id == menuId }
    val element = menu?.elements?.firstOrNull { it.id == elementId }
    val title = project.title(titleId)
    val width = with(LocalDensity.current) { LocalWindowInfo.current.containerSize.width.toDp() }
    val metrics = metricsFor(width)
    val view = remember { CanvasView() }
    var sidebar by rememberSaveable { mutableStateOf(width >= WIDE_WINDOW) }
    var inspector by rememberSaveable { mutableStateOf(true) }
    var tab by rememberSaveable { mutableIntStateOf(INSPECTOR_PROPERTIES) }
    var compile by rememberSaveable { mutableStateOf(false) }
    val rootFocus = remember { FocusRequester() }
    val searchFocus = remember { FocusRequester() }
    var rootFocused by remember { mutableStateOf(false) }

    // A menu is seen whole when it is chosen; the title or the element that is chosen is the one
    // that the inspector shows.
    LaunchedEffect(menu?.id) { view.fit() }
    LaunchedEffect(titleId) { if (titleId != null) tab = INSPECTOR_TITLE }
    LaunchedEffect(elementId) { if (elementId != null && tab == INSPECTOR_TITLE) tab = INSPECTOR_PROPERTIES }
    // Choosing something else leaves the field being typed in (it applies its value), and the
    // shortcuts of the window work again.
    LaunchedEffect(menuId, elementId) { runCatching { rootFocus.requestFocus() } }
    LaunchedEffect(message) {
        val shown = message ?: return@LaunchedEffect
        delay(MESSAGE_MS)
        model.dismissMessage(shown)
    }
    // The window has the keyboard, so that its shortcuts work before any field is touched.
    LaunchedEffect(Unit) { runCatching { rootFocus.requestFocus() } }

    val commands = windowCommands(
        editor,
        menu,
        element,
        view,
        toggleSidebar = { sidebar = !sidebar },
        toggleInspector = { inspector = !inspector },
        openCompile = { compile = true },
    )

    // Undo, redo, duplicate, delete and escape are the window's only while no field has the
    // keyboard: in a field they are the field's own.
    fun shortcut(event: KeyEvent): Boolean {
        if (event.type != KeyEventType.KeyDown) return false
        val control = event.isCtrlPressed || event.isMetaPressed
        return when {
            control && event.key == Key.S -> {
                focus.clearFocus()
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
                if (menu != null && element != null) model.duplicateElement(menu.id, element.id)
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
            event.key == Key.Delete && rootFocused && menu != null && element != null -> {
                model.edit("delete_element", "menu_id" to menu.id, "element_id" to element.id)
                true
            }
            event.key == Key.Escape && rootFocused -> {
                model.select(null)
                model.selectTitle(null)
                true
            }
            else -> false
        }
    }

    Column(
        Modifier
            .fillMaxSize()
            .background(bd.canvas)
            .safeDrawingPadding()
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
            searchDone = { runCatching { rootFocus.requestFocus() } },
            sidebar = sidebar,
            inspector = inspector,
            toggleSidebar = { sidebar = !sidebar },
            toggleInspector = { inspector = !inspector },
            openCompile = { compile = true },
        )
        if (working) LinearProgressIndicator(Modifier.fillMaxWidth())
        TabletToolbar(editor, menu, element, usage, metrics) { compile = true }
        Row(Modifier.weight(1f).fillMaxWidth()) {
            if (sidebar) {
                TabletSidebar(editor, menu, element, titleId, metrics, Modifier.width(metrics.sidebarWidth))
                Hairline(vertical = true)
            }
            Column(Modifier.weight(1f).fillMaxHeight()) {
                if (project.missing.isNotEmpty()) MissingBanner(project.missing.size) { compile = true }
                if (menu != null) {
                    CanvasViewport(editor, menu, element, view, Modifier.weight(1f).fillMaxWidth())
                } else {
                    NoMenu(editor)
                }
            }
            if (inspector) {
                Hairline(vertical = true)
                TabletInspector(
                    editor,
                    menu,
                    element,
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
            element = element,
            message = message,
            view = view,
            metrics = metrics,
            sidebar = sidebar,
            inspector = inspector,
            toggleSidebar = { sidebar = !sidebar },
            toggleInspector = { inspector = !inspector },
        )
    }

    if (compile) {
        CompileDialog(editor, usage, busy, dismiss = { compile = false }) { issue ->
            compile = false
            when {
                issue.menuId != null -> {
                    model.selectMenu(issue.menuId)
                    model.select(issue.elementId)
                }
                issue.titleId != null -> model.selectTitle(issue.titleId)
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
    dismiss: () -> Unit,
    jump: (IssueState) -> Unit,
) {
    val bd = LocalBd.current
    val shape = RoundedCornerShape(16.dp)
    Dialog(onDismissRequest = dismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Column(
            Modifier
                .fillMaxWidth(0.92f)
                .widthIn(max = 760.dp)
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
            Box(Modifier.weight(1f).fillMaxWidth()) { DiscTab(editor, busy, jump) }
        }
    }
}

/** The icon of an alignment: `align_` and its key (left, hcenter, right, top, vcenter, bottom). */
private fun alignmentIcon(key: String) = "align_$key"

/**
 * What the search for a command offers (`gui/shell/commands.py`): the actions of the window, each
 * in its group, those that cannot be done now being dimmed.
 */
@Composable
private fun windowCommands(
    editor: EditorContext,
    menu: MenuState?,
    element: ElementState?,
    view: CanvasView,
    toggleSidebar: () -> Unit,
    toggleInspector: () -> Unit,
    openCompile: () -> Unit,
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
    val elementId = element?.id
    val commands = mutableListOf<Command>()

    commands += Command(
        stringResource(R.string.editor_save), file, icon = "save",
        enabled = project.dirty || project.uri.isEmpty(),
    ) { model.save() }
    commands += Command(stringResource(R.string.editor_save_as), file, icon = "save_as", enabled = true) { model.saveAsNew() }
    commands += Command(stringResource(R.string.disc_compile), file, icon = "compile", enabled = true, run = openCompile)
    commands += Command(stringResource(R.string.editor_close), file, icon = "arrow_left", enabled = true) {
        model.requestClose()
    }

    commands += Command(stringResource(R.string.editor_undo), edit, icon = "undo", enabled = project.canUndo) { model.undo() }
    commands += Command(stringResource(R.string.editor_redo), edit, icon = "redo", enabled = project.canRedo) { model.redo() }
    commands += Command(
        stringResource(R.string.element_duplicate), edit, icon = "duplicate",
        enabled = menuId != null && elementId != null,
    ) {
        if (menuId != null && elementId != null) model.duplicateElement(menuId, elementId)
    }
    commands += Command(
        stringResource(R.string.editor_delete), edit, icon = "delete",
        enabled = menuId != null && elementId != null,
    ) {
        if (menuId != null && elementId != null) {
            model.edit("delete_element", "menu_id" to menuId, "element_id" to elementId)
        }
    }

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
    commands += Command(stringResource(R.string.toolbar_new_menu), add, icon = "menu_new", enabled = true) { model.addMenu() }

    val arranged = menuId != null && elementId != null
    for (alignment in editor.choices.list("alignments")) {
        commands += Command(
            alignment.name, arrange, icon = alignmentIcon(alignment.key),
            enabled = arranged && element?.locked == false,
        ) {
            if (menuId != null && elementId != null) {
                model.edit(
                    "align_element",
                    "menu_id" to menuId,
                    "element_id" to elementId,
                    "mode" to alignment.key,
                )
            }
        }
    }
    for (order in editor.choices.list("orders")) {
        commands += Command(order.name, arrange, icon = order.key, enabled = arranged) {
            if (menuId != null && elementId != null) {
                model.edit(
                    "reorder_element",
                    "menu_id" to menuId,
                    "element_id" to elementId,
                    "mode" to order.key,
                )
            }
        }
    }

    commands += Command(stringResource(R.string.menu_duplicate), menus, icon = "duplicate", enabled = menuId != null) {
        if (menuId != null) model.addMenu(menuId)
    }
    commands += Command(
        stringResource(R.string.menu_delete), menus, icon = "delete",
        enabled = menuId != null && project.menus.size > 1,
    ) {
        if (menuId != null) model.edit("delete_menu", "menu_id" to menuId)
    }
    commands += Command(
        stringResource(R.string.menu_set_main), menus, icon = "star",
        enabled = menuId != null && menuId != project.topMenuId,
    ) {
        if (menuId != null) model.edit("set_top_menu", "menu_id" to menuId)
    }
    commands += Command(stringResource(R.string.menu_auto_navigation), menus, icon = "auto_nav", enabled = menuId != null) {
        if (menuId != null) model.edit("auto_navigation", "menu_id" to menuId)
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
    commands += Command(stringResource(R.string.appearance_dark), display, icon = "appearance_dark", enabled = true) {
        settings.chooseAppearance(Appearance.DARK)
    }
    commands += Command(stringResource(R.string.appearance_light), display, icon = "appearance_light", enabled = true) {
        settings.chooseAppearance(Appearance.LIGHT)
    }
    commands += Command(stringResource(R.string.appearance_system), display, icon = "appearance_system", enabled = true) {
        settings.chooseAppearance(Appearance.SYSTEM)
    }
    return commands
}
