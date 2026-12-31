package fr.pprriieeuurr.bdstyler

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

// The bars of the window of 2.0 on a tablet: the title bar with its search for a command, the
// toolbar with the gauge of the disc, and the status bar with the zoom.

// -- the title bar ----------------------------------------------------------------------

/** The lines of the name of the project and of its state: a text that gives its size alone has the
 * line of the theme, 24 sp, and the two asked for 48 dp in a bar of 52. */
private val NAME_LINE = 18.sp
private val STATE_LINE = 14.sp

/** The name of the project, what became of it, the file menu, the search and the panes. */
@Composable
internal fun TabletTitleBar(
    editor: EditorContext,
    metrics: BdMetrics,
    commands: List<Command>,
    searchRequester: FocusRequester,
    searching: (Boolean) -> Unit,
    toWindow: () -> Unit,
    sidebar: Boolean,
    inspector: Boolean,
    toggleSidebar: () -> Unit,
    toggleInspector: () -> Unit,
    openCompile: () -> Unit,
) {
    val bd = LocalBd.current
    val model = editor.model
    val project = editor.project
    val saveable = project.dirty || project.uri.isEmpty()
    val state = when {
        project.dirty -> R.string.tablet_state_unsaved
        project.uri.isEmpty() -> R.string.tablet_state_new
        else -> R.string.tablet_state_saved
    }
    val name = project.name.ifBlank { stringResource(R.string.editor_unnamed) }

    Row(
        Modifier
            .fillMaxWidth()
            .height(metrics.titleHeight)
            .background(bd.header)
            .padding(horizontal = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        IconAction(icon = "arrow_left", description = stringResource(R.string.editor_close), onClick = {
            toWindow()
            model.requestClose()
        })
        Box(
            Modifier
                .size(28.dp)
                .clip(RoundedCornerShape(8.dp))
                .background(Brush.linearGradient(listOf(bd.accent, bd.accentStrong))),
            contentAlignment = Alignment.Center,
        ) {
            GlyphIcon("disc", tint = bd.accentText, size = 18.dp)
        }
        Column(Modifier.widthIn(max = 220.dp).padding(horizontal = 4.dp)) {
            Text(
                stringResource(R.string.tablet_title, name),
                color = bd.text,
                fontSize = 14.sp,
                lineHeight = NAME_LINE,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            Text(
                stringResource(state),
                color = if (project.dirty) bd.warning else bd.subtle,
                fontSize = 11.sp,
                lineHeight = STATE_LINE,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
        FileMenu(editor, saveable, toWindow, openCompile)
        IconAction(
            icon = "undo",
            description = stringResource(R.string.editor_undo),
            enabled = project.canUndo,
            onClick = {
                toWindow()
                model.undo()
            },
        )
        IconAction(
            icon = "redo",
            description = stringResource(R.string.editor_redo),
            enabled = project.canRedo,
            onClick = {
                toWindow()
                model.redo()
            },
        )
        IconAction(
            icon = "save",
            description = stringResource(R.string.editor_save),
            enabled = saveable,
            onClick = {
                toWindow()
                model.save()
            },
        )
        Box(Modifier.weight(1f), contentAlignment = Alignment.Center) {
            CommandField(
                commands,
                searchRequester,
                toWindow,
                searching,
                Modifier.widthIn(min = 160.dp, max = 440.dp).fillMaxWidth(),
            )
        }
        IconAction(
            icon = "pane_menus",
            description = stringResource(R.string.tablet_sidebar),
            selected = sidebar,
            onClick = toggleSidebar,
        )
        IconAction(
            icon = "pane_format",
            description = stringResource(R.string.tablet_inspector),
            selected = inspector,
            onClick = toggleInspector,
        )
    }
}

/** Save, save as, compile, close; the window has the keyboard again once one is chosen. */
@Composable
private fun FileMenu(editor: EditorContext, saveable: Boolean, toWindow: () -> Unit, openCompile: () -> Unit) {
    val bd = LocalBd.current
    val model = editor.model
    var open by remember { mutableStateOf(false) }

    @Composable
    fun Entry(icon: String, text: Int, enabled: Boolean = true, click: () -> Unit) {
        DropdownMenuItem(
            text = { Text(stringResource(text)) },
            leadingIcon = { GlyphIcon(icon, size = 20.dp) },
            enabled = enabled,
            onClick = {
                open = false
                toWindow()
                click()
            },
        )
    }

    Box {
        Row(
            Modifier
                .clip(RoundedCornerShape(8.dp))
                .clickable { open = true }
                .padding(horizontal = 10.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(2.dp),
        ) {
            Text(stringResource(R.string.tablet_file), color = bd.textSoft, fontSize = 14.sp)
            GlyphIcon("chevron_down", tint = bd.muted, size = 14.dp)
        }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            Entry(icon = "save", text = R.string.editor_save, enabled = saveable) { model.save() }
            Entry(icon = "save_as", text = R.string.editor_save_as) { model.saveAsNew() }
            Entry(icon = "template", text = R.string.template_save_as) { editor.saveAsTemplate() }
            Entry(icon = "compile", text = R.string.disc_compile) { openCompile() }
            Entry(icon = "arrow_left", text = R.string.editor_close) { model.requestClose() }
        }
    }
}

// -- the toolbar ------------------------------------------------------------------------

/**
 * What to add, the media and the menus, the clipboard, how to arrange the elements selected; the
 * gauge of the disc and the button that compiles it stay at the right.
 */
@Composable
internal fun TabletToolbar(
    editor: EditorContext,
    menu: MenuState?,
    chosen: List<ElementState>,
    usage: UsageState?,
    metrics: BdMetrics,
    simulate: () -> Unit,
    openCompile: () -> Unit,
) {
    val bd = LocalBd.current
    val model = editor.model
    val menuId = menu?.id

    Column(Modifier.fillMaxWidth().background(bd.toolbar)) {
        // As tall as the desktop's, and taller where its texts need it (a larger font): a text
        // that has less room than it asks for is cut, as the names of the groups were.
        Row(
            Modifier.fillMaxWidth().heightIn(min = metrics.toolbarHeight),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Row(
                Modifier.weight(1f).horizontalScroll(rememberScrollState()).padding(horizontal = 8.dp, vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                ToolGroup(stringResource(R.string.toolbar_add)) {
                    ToolButton(
                        icon = "text",
                        label = stringResource(R.string.element_text),
                        enabled = menuId != null,
                        onClick = { if (menuId != null) model.addElement(menuId, "text") },
                    )
                    ToolButton(
                        icon = "image",
                        label = stringResource(R.string.element_image),
                        enabled = menuId != null,
                        onClick = { if (menuId != null) editor.choose(Purpose.AddImage(menuId)) },
                    )
                    ToolMenuButton(
                        icon = "shape",
                        label = stringResource(R.string.element_shape),
                        enabled = menuId != null,
                    ) { close ->
                        for (shape in editor.choices.list("shapes")) {
                            MenuEntry(shape.name, close) {
                                if (menuId != null) model.addElement(menuId, "shape", shape.key)
                            }
                        }
                    }
                    ToolButton(
                        icon = "button",
                        label = stringResource(R.string.element_button),
                        enabled = menuId != null,
                        onClick = { if (menuId != null) model.addElement(menuId, "button") },
                    )
                }
                GroupDivider()
                ToolGroup(stringResource(R.string.toolbar_media)) {
                    ToolButton(
                        icon = "video_add",
                        label = stringResource(R.string.titles_add_videos),
                        onClick = { editor.choose(Purpose.AddVideos) },
                    )
                    ToolButton(
                        icon = "menu_new",
                        label = stringResource(R.string.toolbar_new_menu),
                        onClick = { model.addMenu() },
                    )
                }
                GroupDivider()
                ToolGroup(stringResource(R.string.toolbar_clipboard)) {
                    val some = menuId != null && chosen.isNotEmpty()
                    ToolButton(
                        icon = "copy",
                        label = stringResource(R.string.element_copy),
                        enabled = some,
                        onClick = { if (menuId != null) model.copySelection(menuId) },
                    )
                    ToolButton(
                        icon = "cut",
                        label = stringResource(R.string.element_cut),
                        enabled = some,
                        onClick = { if (menuId != null) model.cutSelection(menuId) },
                    )
                    ToolButton(
                        icon = "paste",
                        label = stringResource(R.string.element_paste),
                        enabled = menuId != null && editor.project.canPaste,
                        onClick = { if (menuId != null) model.paste(menuId) },
                    )
                }
                GroupDivider()
                ToolGroup(stringResource(R.string.toolbar_arrange)) {
                    val free = menuId != null && chosen.isNotEmpty()
                    val unlocked = free && chosen.any { !it.locked }
                    ToolMenuButton(
                        icon = "align_left",
                        label = stringResource(R.string.element_align),
                        enabled = unlocked,
                    ) { close ->
                        for (alignment in editor.choices.list("alignments")) {
                            MenuEntry(alignment.name, close) {
                                if (menuId != null) model.alignSelection(menuId, alignment.key)
                            }
                        }
                    }
                    ToolMenuButton(
                        icon = "distribute_h",
                        label = stringResource(R.string.element_distribute),
                        enabled = unlocked && chosen.size >= 3,
                    ) { close ->
                        for (distribution in editor.choices.list("distributions")) {
                            MenuEntry(distribution.name, close) {
                                if (menuId != null) model.distributeSelection(menuId, distribution.key)
                            }
                        }
                    }
                    for ((mode, icon, name) in orderButtons()) {
                        ToolButton(
                            icon = icon,
                            label = name,
                            enabled = free,
                            onClick = { if (menuId != null) model.orderSelection(menuId, mode) },
                        )
                    }
                }
            }
            ToolButton(
                icon = "simulation",
                label = stringResource(R.string.menu_simulate),
                enabled = menuId != null,
                onClick = simulate,
            )
            DiscMeter(usage, openCompile, Modifier.padding(horizontal = 8.dp))
            CompileButton(openCompile, Modifier.padding(end = 12.dp))
        }
        Hairline()
    }
}

/** The four moves in depth, in the order of the desktop's toolbar and with its short captions: the
 * key of each is the mode that the core takes and also its icon. */
@Composable
private fun orderButtons(): List<Triple<String, String, String>> = listOf(
    Triple("front", "front", stringResource(R.string.toolbar_front)),
    Triple("back", "back", stringResource(R.string.toolbar_back)),
    Triple("forward", "forward", stringResource(R.string.toolbar_forward)),
    Triple("backward", "backward", stringResource(R.string.toolbar_backward)),
)

@Composable
private fun ToolGroup(name: String, content: @Composable () -> Unit) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Row(horizontalArrangement = Arrangement.spacedBy(2.dp)) { content() }
        CaptionText(name.uppercase())
    }
}

@Composable
private fun GroupDivider() {
    Hairline(Modifier.padding(horizontal = 10.dp).height(40.dp), vertical = true)
}

/** The primary button: it opens the compilation of the disc. */
@Composable
private fun CompileButton(click: () -> Unit, modifier: Modifier = Modifier) {
    val bd = LocalBd.current
    Row(
        modifier
            .clip(RoundedCornerShape(10.dp))
            .background(Brush.horizontalGradient(listOf(bd.accent, bd.accentStrong)))
            .clickable(onClick = click)
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        GlyphIcon("compile", tint = bd.accentText, size = 20.dp)
        Text(stringResource(R.string.tablet_compile), color = bd.accentText, fontWeight = FontWeight.SemiBold, maxLines = 1)
    }
}

/**
 * The gauge of the disc: its type and the format of the video, how big the disc may get against
 * what it holds (`bridge.editor_usage`), and a bar that fills as it does. Touched, it opens the
 * settings of the disc.
 */
@Composable
private fun DiscMeter(usage: UsageState?, click: () -> Unit, modifier: Modifier = Modifier) {
    val bd = LocalBd.current
    val shape = RoundedCornerShape(10.dp)
    // Wider with larger text, as the desktop's gauge is with its font.
    val width = 250.dp * LocalDensity.current.fontScale.coerceIn(1f, 1.4f)
    val title = if (usage == null) {
        stringResource(R.string.gauge_disc)
    } else {
        stringResource(R.string.gauge_title, usage.disc, usage.picture)
    }
    // The disc and its format alone, where the whole title does not fit.
    val short = when {
        usage == null -> title
        usage.picture.isEmpty() -> usage.disc
        else -> "${usage.disc} (${usage.picture})"
    }
    var cut by remember(title, width) { mutableStateOf(false) }
    val amounts = when {
        usage == null -> ""
        usage.sizeBound == null -> stringResource(R.string.gauge_unknown, gigabytes(usage.room))
        else -> stringResource(R.string.gauge_amounts, gigabytes(usage.sizeBound), gigabytes(usage.room))
    }
    val tone = when (usage?.level) {
        "fits" -> bd.accent // the main color, as `fits_color` of the desktop gives it (blue here)
        "tight", "may_exceed" -> bd.warning
        "exceeds" -> bd.danger
        else -> null
    }
    val fraction = usage?.fraction?.toFloat()?.coerceIn(0f, 1f) ?: 0f
    val hatched = usage != null && !usage.fitted

    Column(
        modifier
            .width(width)
            .clip(shape)
            .background(bd.field)
            .border(1.dp, bd.fieldBorder, shape)
            .clickable(onClick = click)
            .padding(horizontal = 12.dp, vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(
                if (cut) short else title,
                color = bd.text,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                onTextLayout = { if (it.hasVisualOverflow) cut = true },
                modifier = Modifier.weight(1f),
            )
            Text(amounts, color = bd.muted, fontSize = 11.sp, maxLines = 1)
        }
        Canvas(Modifier.fillMaxWidth().height(8.dp).clip(RoundedCornerShape(4.dp))) {
            drawRect(bd.muted.copy(alpha = 0.3f))
            if (tone != null && fraction > 0f) {
                val filled = maxOf(size.height, size.width * fraction).coerceAtMost(size.width)
                drawRect(tone, size = Size(filled, size.height))
                if (hatched) {
                    clipRect(0f, 0f, filled, size.height) {
                        val step = 6.dp.toPx()
                        var x = -size.height
                        while (x < filled) {
                            drawLine(
                                color = bd.field.copy(alpha = 0.6f),
                                start = Offset(x, size.height),
                                end = Offset(x + size.height, 0f),
                                strokeWidth = 2.dp.toPx(),
                            )
                            x += step
                        }
                    }
                }
            }
        }
    }
}

// -- the status bar ---------------------------------------------------------------------

/**
 * What to say now (a message, what is selected, or a hint), the menu shown, what to display, and
 * the zoom of the menu.
 */
@Composable
internal fun TabletStatusBar(
    editor: EditorContext,
    menu: MenuState?,
    chosen: List<ElementState>,
    message: Message?,
    view: CanvasView,
    metrics: BdMetrics,
    sidebar: Boolean,
    inspector: Boolean,
    toggleSidebar: () -> Unit,
    toggleInspector: () -> Unit,
) {
    val bd = LocalBd.current
    val project = editor.project
    val element = chosen.singleOrNull()
    val said = when {
        message != null -> message.text
        element != null ->
            "${kindName(element.kind)} · ${element.summary}   X ${element.x} · Y ${element.y} · ${element.width} × ${element.height}"
        chosen.size > 1 -> pluralStringResource(R.plurals.editor_selected, chosen.size, chosen.size)
        else -> stringResource(R.string.editor_canvas_hint)
    }

    Column(Modifier.fillMaxWidth().background(bd.status)) {
        Hairline()
        Row(
            Modifier.fillMaxWidth().height(metrics.statusHeight).padding(horizontal = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(
                said,
                color = if (message != null) bd.text else bd.muted,
                fontSize = 12.sp,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f),
            )
            if (menu != null) {
                val number = project.menus.indexOfFirst { it.id == menu.id } + 1
                val owner = project.popupOwner(menu.id)
                Text(
                    if (owner == null) {
                        stringResource(R.string.status_menu, number, project.menus.size)
                    } else {
                        stringResource(R.string.menu_popup_of, owner.name)
                    },
                    color = bd.muted,
                    fontSize = 12.sp,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    // The name of a title may be long: the zoom keeps its place beside it.
                    modifier = Modifier.widthIn(max = 260.dp),
                )
            }
            ViewMenu(editor, menu, view, sidebar, inspector, toggleSidebar, toggleInspector)
            if (menu != null) ZoomControls(menu, view)
        }
    }
}

/** What the window shows: its panels, its look, the state of the buttons, the size of the menu. */
@Composable
private fun ViewMenu(
    editor: EditorContext,
    menu: MenuState?,
    view: CanvasView,
    sidebar: Boolean,
    inspector: Boolean,
    toggleSidebar: () -> Unit,
    toggleInspector: () -> Unit,
) {
    val bd = LocalBd.current
    val settings = LocalUiSettings.current
    val model = editor.model
    val buttonState by model.buttonState.collectAsState()
    var open by remember { mutableStateOf(false) }

    @Composable
    fun Heading(text: String) {
        Box(Modifier.padding(horizontal = 16.dp, vertical = 6.dp)) { CaptionText(text) }
    }

    @Composable
    fun Entry(icon: String, text: String, checked: Boolean, enabled: Boolean = true, click: () -> Unit) {
        DropdownMenuItem(
            text = { Text(text) },
            leadingIcon = { GlyphIcon(icon, size = 20.dp) },
            trailingIcon = { if (checked) GlyphIcon("check", tint = bd.accent, size = 18.dp) },
            enabled = enabled,
            onClick = {
                open = false
                click()
            },
        )
    }

    Box {
        Row(
            Modifier
                .clip(RoundedCornerShape(8.dp))
                .clickable { open = true }
                .padding(horizontal = 10.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            GlyphIcon("view_options", tint = bd.textSoft, size = 18.dp)
            Text(stringResource(R.string.status_view), color = bd.textSoft, fontSize = 12.sp, maxLines = 1)
        }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            Heading(stringResource(R.string.view_panels))
            Entry(icon = "pane_menus", text = stringResource(R.string.tablet_sidebar), checked = sidebar) {
                toggleSidebar()
            }
            Entry(icon = "pane_format", text = stringResource(R.string.tablet_inspector), checked = inspector) {
                toggleInspector()
            }
            Heading(stringResource(R.string.view_appearance))
            Entry(icon = "appearance_dark", text = stringResource(R.string.appearance_dark), checked = settings.appearance == Appearance.DARK) {
                settings.chooseAppearance(Appearance.DARK)
            }
            Entry(icon = "appearance_light", text = stringResource(R.string.appearance_light), checked = settings.appearance == Appearance.LIGHT) {
                settings.chooseAppearance(Appearance.LIGHT)
            }
            Entry(icon = "appearance_system", text = stringResource(R.string.appearance_system), checked = settings.appearance == Appearance.SYSTEM) {
                settings.chooseAppearance(Appearance.SYSTEM)
            }
            Heading(stringResource(R.string.button_state))
            for (state in editor.choices.list("button_states")) {
                val icon = when (state.key) {
                    "selected" -> "state_selected"
                    "activated" -> "state_activated"
                    else -> "state_normal"
                }
                Entry(icon = icon, text = state.name, checked = state.key == buttonState) {
                    model.previewButtons(state.key)
                }
            }
            if (menu != null) {
                Heading(stringResource(R.string.status_zoom))
                Entry(icon = "zoom_100", text = stringResource(R.string.zoom_actual), checked = false) {
                    view.actualSize(menu)
                }
                Entry(icon = "zoom_fit", text = stringResource(R.string.zoom_fit), checked = false) { view.fit() }
            }
        }
    }
}

/** Smaller, a slider, larger, the zoom in per cent (a touch makes it 100 %), and the fitted view. */
@Composable
private fun ZoomControls(menu: MenuState, view: CanvasView) {
    val bd = LocalBd.current
    Row(verticalAlignment = Alignment.CenterVertically) {
        IconAction(icon = "zoom_out", description = stringResource(R.string.zoom_out), onClick = { view.zoomBy(menu, 1f / 1.25f) })
        Slider(
            value = view.sliderOf(menu),
            onValueChange = { view.zoomToSlider(menu, it) },
            modifier = Modifier.width(140.dp),
            colors = SliderDefaults.colors(
                thumbColor = bd.handle,
                activeTrackColor = bd.accent,
                inactiveTrackColor = bd.control,
            ),
        )
        IconAction(icon = "zoom_in", description = stringResource(R.string.zoom_in), onClick = { view.zoomBy(menu, 1.25f) })
        Text(
            "${view.percent(menu)} %",
            color = bd.textSoft,
            fontSize = 12.sp,
            maxLines = 1,
            modifier = Modifier
                .clip(RoundedCornerShape(6.dp))
                .clickable { view.actualSize(menu) }
                .widthIn(min = 48.dp)
                .padding(horizontal = 6.dp, vertical = 10.dp),
        )
        IconAction(icon = "zoom_fit", description = stringResource(R.string.zoom_fit), onClick = { view.fit() })
    }
}
