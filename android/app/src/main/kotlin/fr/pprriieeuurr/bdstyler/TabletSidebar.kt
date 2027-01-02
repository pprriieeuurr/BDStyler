package fr.pprriieeuurr.bdstyler

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.max

// The side panel of the window of 2.0 on a tablet: the menus with their pictures, the titles with
// their videos, and the layers of the menu shown.

/** The menus, the titles and the layers, one under the other; each section folds. */
@Composable
internal fun TabletSidebar(
    editor: EditorContext,
    menu: MenuState?,
    chosen: List<ElementState>,
    titleId: String?,
    metrics: BdMetrics,
    showTitle: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    val bd = LocalBd.current
    Column(
        modifier
            .fillMaxHeight()
            .background(bd.panel)
            .verticalScroll(rememberScrollState())
            .padding(bottom = 16.dp),
    ) {
        MenusSection(editor, menu, metrics)
        Hairline(Modifier.padding(vertical = 8.dp))
        TitlesSection(editor, titleId, showTitle)
        if (menu != null) {
            Hairline(Modifier.padding(vertical = 8.dp))
            LayersSection(editor, menu, chosen)
        }
    }
}

/** The heading of a section: its name, whether it is open, and its own buttons. */
@Composable
private fun SectionHeader(
    title: String,
    open: Boolean,
    toggle: () -> Unit,
    actions: @Composable RowScope.() -> Unit = {},
) {
    val bd = LocalBd.current
    Row(
        Modifier.fillMaxWidth().padding(start = 12.dp, end = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Row(
            Modifier.weight(1f).clip(RoundedCornerShape(6.dp)).clickable(onClick = toggle).padding(vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            GlyphIcon(if (open) "chevron_down" else "chevron_right", tint = bd.subtle, size = 14.dp)
            CaptionText(title.uppercase())
        }
        actions()
    }
}

// -- the menus --------------------------------------------------------------------------

@Composable
private fun MenusSection(editor: EditorContext, menu: MenuState?, metrics: BdMetrics) {
    val model = editor.model
    val project = editor.project
    var open by rememberSaveable { mutableStateOf(true) }
    SectionHeader(stringResource(R.string.editor_tab_menus), open, { open = !open }) {
        IconAction(icon = "menu_new", description = stringResource(R.string.menu_add), onClick = { model.addMenu() })
    }
    if (!open) return
    project.menus.forEachIndexed { index, each ->
        MenuCard(editor, each, index + 1, each.id == menu?.id, each.id == project.topMenuId, metrics)
    }
    if (project.menus.isEmpty()) {
        Text(
            stringResource(R.string.editor_no_menu),
            color = LocalBd.current.muted,
            fontSize = 13.sp,
            modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp),
        )
    }
}

/** A menu: its picture, its number, a star if it is the main one, its name. A long touch (or the
 * dots of the chosen one) offers what can be done to it. */
@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun MenuCard(
    editor: EditorContext,
    menu: MenuState,
    number: Int,
    selected: Boolean,
    main: Boolean,
    metrics: BdMetrics,
) {
    val bd = LocalBd.current
    val model = editor.model
    val project = editor.project
    var open by remember { mutableStateOf(false) }
    Box(Modifier.padding(horizontal = 12.dp, vertical = 4.dp)) {
        Row(
            Modifier
                .fillMaxWidth()
                .cardLook(selected)
                .combinedClickable(onClick = { model.selectMenu(menu.id) }, onLongClick = { open = true })
                .padding(8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Box {
                MenuThumbnail(menu, Modifier.width(metrics.thumbnailWidth))
                Text(
                    "$number",
                    color = bd.accentText,
                    fontSize = 10.sp,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier
                        .padding(4.dp)
                        .background(bd.accentStrong, RoundedCornerShape(4.dp))
                        .padding(horizontal = 5.dp, vertical = 1.dp),
                )
            }
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                // The dots are on the line of the name, not beside the column: in the panel of a
                // tablet of 840 to 1500 dp (256 dp), the column of the chosen menu was left with 48
                // dp, which cut "Menu principal" and the mention of the main menu under it.
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        menu.name,
                        color = bd.text,
                        fontSize = 13.sp,
                        fontWeight = FontWeight.Medium,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f),
                    )
                    if (selected) {
                        IconAction(
                            icon = "more",
                            description = stringResource(R.string.menu_actions),
                            onClick = { open = true },
                        )
                    }
                }
                if (main) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                        GlyphIcon("star", tint = bd.warning, size = 14.dp)
                        Text(
                            stringResource(R.string.menu_main_short),
                            color = bd.muted,
                            fontSize = 11.sp,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                }
                if (!menu.burnable) {
                    Text(
                        "${menu.width} × ${menu.height}",
                        color = bd.warning,
                        fontSize = 11.sp,
                        maxLines = 1,
                    )
                }
            }
        }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            @Composable
            fun Entry(icon: String, text: Int, enabled: Boolean = true, click: () -> Unit) {
                DropdownMenuItem(
                    text = { Text(stringResource(text)) },
                    leadingIcon = { GlyphIcon(icon, size = 20.dp) },
                    enabled = enabled,
                    onClick = {
                        open = false
                        click()
                    },
                )
            }
            Entry(icon = "duplicate", text = R.string.menu_duplicate) { model.addMenu(menu.id) }
            Entry(icon = "star", text = R.string.menu_set_main, enabled = !main) {
                model.edit("set_top_menu", "menu_id" to menu.id)
            }
            Entry(icon = "auto_nav", text = R.string.menu_auto_navigation) {
                model.edit("auto_navigation", "menu_id" to menu.id)
            }
            Entry(icon = "delete", text = R.string.menu_delete, enabled = project.menus.size > 1) {
                model.edit("delete_menu", "menu_id" to menu.id)
            }
        }
    }
}

/**
 * The menu in small, drawn from what the project says of it (its background, and each element as
 * a plain box in its own colors): it needs no picture from the core, so every menu has one.
 */
@Composable
internal fun MenuThumbnail(menu: MenuState, modifier: Modifier = Modifier) {
    val bd = LocalBd.current
    Canvas(
        modifier
            .aspectRatio(menu.width.toFloat() / menu.height)
            .clip(RoundedCornerShape(4.dp))
            .border(1.dp, bd.fieldBorder, RoundedCornerShape(4.dp)),
    ) {
        val scale = size.width / menu.width
        val background = menu.background
        if (background.kind == "color") {
            drawRect(projectColor(background.color))
        } else {
            drawRect(Brush.linearGradient(listOf(bd.control, bd.hover))) // a picture or a video
        }
        for (each in menu.elements) {
            if (!each.visible) continue
            val corner = Offset(each.x * scale, each.y * scale)
            val box = Size(each.width * scale, each.height * scale)
            when (val content = each.content) {
                is ElementContent.Words -> {
                    val line = max(1f, box.height * 0.18f)
                    drawRect(
                        projectColor(content.color).copy(alpha = 0.85f),
                        Offset(corner.x, corner.y + (box.height - line) / 2),
                        Size(box.width * 0.85f, line),
                    )
                }
                is ElementContent.Picture -> drawRect(Color(0x99808080), corner, box)
                is ElementContent.Shape -> {
                    drawRoundRect(projectColor(content.fill), corner, box, CornerRadius(content.cornerRadius * scale))
                    if (content.strokeWidth > 0) {
                        drawRoundRect(
                            projectColor(content.strokeColor),
                            corner,
                            box,
                            CornerRadius(content.cornerRadius * scale),
                            style = Stroke(max(1f, content.strokeWidth * scale)),
                        )
                    }
                }
                is ElementContent.Push -> {
                    val look = content.looks["normal"] ?: content.looks.values.firstOrNull()
                    if (look != null) {
                        val radius = CornerRadius(content.cornerRadius * scale)
                        drawRoundRect(projectColor(look.fill), corner, box, radius)
                        if (look.borderWidth > 0) {
                            drawRoundRect(
                                projectColor(look.borderColor),
                                corner,
                                box,
                                radius,
                                style = Stroke(max(1f, look.borderWidth * scale)),
                            )
                        }
                    }
                }
            }
        }
    }
}

// -- the titles -------------------------------------------------------------------------

@Composable
private fun TitlesSection(editor: EditorContext, titleId: String?, showTitle: (String) -> Unit) {
    val bd = LocalBd.current
    val model = editor.model
    val project = editor.project
    var open by rememberSaveable { mutableStateOf(true) }
    SectionHeader(stringResource(R.string.sidebar_titles), open, { open = !open }) {
        if (project.emptySlots > 0) {
            IconAction(
                icon = "slots_remove",
                description = pluralStringResource(R.plurals.titles_remove_slots, project.emptySlots, project.emptySlots),
                onClick = { model.edit("remove_empty_slots") },
            )
        }
        IconAction(
            icon = "slot",
            description = stringResource(R.string.titles_add_slot),
            onClick = { model.addSlot(showTitle) },
        )
        IconAction(
            icon = "video_add",
            description = stringResource(R.string.titles_add_videos),
            onClick = { editor.choose(Purpose.AddVideos) },
        )
    }
    if (!open) return
    if (project.titles.isEmpty()) {
        Text(
            stringResource(R.string.titles_none),
            color = bd.muted,
            fontSize = 13.sp,
            modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp),
        )
    }
    for (title in project.titles) { // no key: a file made by hand may repeat an identifier
        val selected = title.id == titleId
        Row(
            Modifier
                .fillMaxWidth()
                .background(if (selected) bd.accentSoft else Color.Transparent)
                .clickable { showTitle(title.id) }
                .padding(horizontal = 16.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            val tint = if (selected) bd.accent else bd.muted
            if (title.slideshow) { // photos in place of a video
                GlyphIcon("image", tint = tint, size = 20.dp)
            } else {
                GlyphIcon("video", tint = tint, size = 20.dp)
            }
            Column(Modifier.weight(1f)) {
                Text(
                    title.name,
                    color = bd.text,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.Medium,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                Text(
                    buildString {
                        append(title.file.ifEmpty { title.status })
                        if (title.durationMs > 0) append(" — ").append(duration(title.durationMs))
                    },
                    color = if (title.missing) bd.danger else bd.muted,
                    fontSize = 11.sp,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
            Text(title.symbol, color = if (title.missing) bd.danger else bd.subtle, fontSize = 13.sp)
        }
    }
}

// -- the layers -------------------------------------------------------------------------

/** The elements of the menu shown, the one in front first: its eye and its padlock; a touch
 * chooses it, a long press adds it to the selection or takes it out. */
@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun LayersSection(editor: EditorContext, menu: MenuState, chosen: List<ElementState>) {
    val bd = LocalBd.current
    val model = editor.model
    var open by rememberSaveable { mutableStateOf(true) }
    var kind by rememberSaveable { mutableStateOf("") } // the kind shown: none, all of them
    var filtering by remember { mutableStateOf(false) }
    SectionHeader(stringResource(R.string.sidebar_layers), open, { open = !open }) {
        Box {
            IconAction(
                icon = "filter",
                description = stringResource(R.string.layers_filter),
                selected = kind.isNotEmpty(),
                onClick = { filtering = true },
            )
            DropdownMenu(expanded = filtering, onDismissRequest = { filtering = false }) {
                val kinds = listOf(
                    "" to stringResource(R.string.layers_all),
                    "text" to stringResource(R.string.element_text),
                    "image" to stringResource(R.string.element_image),
                    "shape" to stringResource(R.string.element_shape),
                    "button" to stringResource(R.string.element_button),
                )
                for ((key, name) in kinds) {
                    DropdownMenuItem(
                        text = { Text((if (key == kind) "✓ " else "") + name) },
                        onClick = {
                            kind = key
                            filtering = false
                        },
                    )
                }
            }
        }
    }
    if (!open) return
    val shown = menu.elements.asReversed().filter { kind.isEmpty() || it.kind == kind }
    if (shown.isEmpty()) {
        Text(
            stringResource(R.string.menu_no_element),
            color = bd.muted,
            fontSize = 13.sp,
            modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp),
        )
    }
    for (each in shown) {
        val selected = chosen.any { it.id == each.id }
        val tint = if (each.visible) bd.textSoft else bd.faint
        Row(
            Modifier
                .fillMaxWidth()
                .background(if (selected) bd.accentSoft else Color.Transparent)
                .combinedClickable(
                    onClick = { model.selectAlone(each.id) },
                    onLongClick = { model.toggle(each.id, alone = true) },
                )
                .padding(start = 16.dp, end = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            KindGlyph(each.kind, tint, size = 20.dp)
            Text(
                each.summary + if (each.id == menu.shownDefaultId) "  ★" else "",
                color = tint,
                fontSize = 13.sp,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f),
            )
            Box(
                Modifier
                    .size(40.dp)
                    .clickable {
                        model.edit(
                            "set_element",
                            "menu_id" to menu.id,
                            "element_id" to each.id,
                            "field" to "visible",
                            "value" to !each.visible,
                        )
                    },
                contentAlignment = Alignment.Center,
            ) {
                EyeGlyph(each.visible, tint, description = stringResource(R.string.property_visible))
            }
            Box(
                Modifier
                    .size(40.dp)
                    .clickable {
                        model.edit(
                            "set_element",
                            "menu_id" to menu.id,
                            "element_id" to each.id,
                            "field" to "locked",
                            "value" to !each.locked,
                        )
                    },
                contentAlignment = Alignment.Center,
            ) {
                LockGlyph(each.locked, tint, description = stringResource(R.string.property_locked))
            }
        }
    }
}
