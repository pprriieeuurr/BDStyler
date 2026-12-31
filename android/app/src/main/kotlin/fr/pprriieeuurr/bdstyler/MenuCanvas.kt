package fr.pprriieeuurr.bdstyler

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.drag
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.AwaitPointerEventScope
import androidx.compose.ui.input.pointer.PointerInputChange
import androidx.compose.ui.input.pointer.PointerType
import androidx.compose.ui.input.pointer.changedToUp
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntRect
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

/** Moves and sizes snap to this many pixels of the menu. */
private const val SNAP = 10

/** What stands for the picture of a title that cannot be shown, behind its pop-up menu. */
private const val NO_FILM = "#262626FF"

/** How far a mouse moves before it drags, in dp: more precise than a finger. */
private const val MOUSE_SLOP = 1f

/** The menus of the project: the one shown, its elements, and the properties of what is
 * selected. */
@Composable
fun MenusTab(editor: EditorContext) {
    val model = editor.model
    val menuId by model.menuId.collectAsState()
    val selection by model.selection.collectAsState()
    val menu = editor.project.menu(menuId)
    if (menu == null) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(stringResource(R.string.editor_no_menu))
            Button(onClick = { model.addMenu() }) { Text(stringResource(R.string.menu_add)) }
        }
        return
    }
    val chosen = menu.elements.filter { it.id in selection }
    val properties: @Composable () -> Unit = {
        val element = chosen.singleOrNull()
        when {
            element != null -> ElementProperties(editor, menu, element)
            chosen.isEmpty() -> MenuProperties(editor, menu)
            else -> SelectionProperties(editor, menu, chosen)
        }
    }
    BoxWithConstraints(Modifier.fillMaxSize()) {
        if (maxWidth >= 840.dp) {
            Row(Modifier.fillMaxSize()) {
                Column(Modifier.weight(3f).verticalScroll(rememberScrollState()).padding(8.dp)) {
                    MenuWorkspace(editor, menu, chosen)
                }
                Column(
                    Modifier.weight(2f).verticalScroll(rememberScrollState()).padding(8.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    properties()
                }
            }
        } else {
            Column(
                Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(8.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                MenuWorkspace(editor, menu, chosen)
                properties()
            }
        }
    }
}

/** The choice of the menu, what to add to it or do with the elements selected, and its picture. */
@Composable
private fun MenuWorkspace(editor: EditorContext, menu: MenuState, chosen: List<ElementState>) {
    val model = editor.model
    val project = editor.project
    val buttonState by model.buttonState.collectAsState()
    val pictures by model.pictures.collectAsState()
    val focus = LocalFocusManager.current
    val mainMenu = project.topMenuId
    val owner = project.popupOwner(menu.id) // the title that a pop-up menu is shown over
    val menus = project.menus.map { Choice(it.id, (if (it.id == mainMenu) "★ " else "") + it.name) }.toMutableList()
    for (title in project.titles) {
        if (title.popup != null) menus += Choice(title.popup.id, stringResource(R.string.menu_popup_of, title.name))
    }

    Row(verticalAlignment = Alignment.Bottom) {
        ChoiceField("", menus, menu.id, model::selectMenu, modifier = Modifier.weight(1f))
        SymbolButton("＋", stringResource(R.string.menu_add)) { model.addMenu() }
        MenuButton("⋮") { close ->
            if (owner == null) {
                MenuEntry(stringResource(R.string.menu_duplicate), close) { model.addMenu(menu.id) }
                MenuEntry(stringResource(R.string.menu_delete), close, enabled = project.menus.size > 1) {
                    model.edit("delete_menu", "menu_id" to menu.id)
                }
                MenuEntry(stringResource(R.string.menu_set_main), close, enabled = menu.id != mainMenu) {
                    model.edit("set_top_menu", "menu_id" to menu.id)
                }
            } else {
                MenuEntry(stringResource(R.string.title_popup_remove), close) {
                    model.edit("remove_popup", "title_id" to owner.id)
                }
            }
            MenuEntry(stringResource(R.string.menu_auto_navigation), close) {
                model.edit("auto_navigation", "menu_id" to menu.id)
            }
        }
    }
    ButtonRow {
        Text("＋", style = MaterialTheme.typography.titleMedium)
        TextButton(onClick = { model.addElement(menu.id, "text") }) {
            Text(stringResource(R.string.element_text))
        }
        TextButton(onClick = { model.addElement(menu.id, "button") }) {
            Text(stringResource(R.string.element_button))
        }
        TextButton(onClick = { editor.choose(Purpose.AddImage(menu.id)) }) {
            Text(stringResource(R.string.element_image))
        }
        MenuButton(stringResource(R.string.element_shape)) { close ->
            for (shape in editor.choices.list("shapes")) {
                MenuEntry(shape.name, close) { model.addElement(menu.id, "shape", shape.key) }
            }
        }
    }
    ButtonRow {
        ChoiceField(
            "",
            editor.choices.list("button_states"),
            buttonState,
            model::previewButtons,
            modifier = Modifier.padding(end = 8.dp),
        )
        TextButton(
            onClick = {
                focus.clearFocus() // a value typed is applied first
                model.simulate(menu.id)
            },
        ) {
            Text("▶ " + stringResource(R.string.menu_simulate))
        }
        if (chosen.isNotEmpty()) {
            val unlocked = chosen.any { !it.locked }
            TextButton(onClick = { model.duplicateSelection(menu.id) }) {
                Text(stringResource(R.string.element_duplicate))
            }
            TextButton(onClick = { model.deleteSelection(menu.id) }) { Text(stringResource(R.string.editor_delete)) }
            MenuButton(stringResource(R.string.element_order)) { close ->
                for (order in editor.choices.list("orders")) {
                    MenuEntry(order.name, close) { model.orderSelection(menu.id, order.key) }
                }
            }
            MenuButton(stringResource(R.string.element_align), enabled = unlocked) { close ->
                for (alignment in editor.choices.list("alignments")) {
                    MenuEntry(alignment.name, close) { model.alignSelection(menu.id, alignment.key) }
                }
            }
            if (chosen.size >= 3) {
                MenuButton(stringResource(R.string.element_distribute), enabled = unlocked) { close ->
                    for (distribution in editor.choices.list("distributions")) {
                        MenuEntry(distribution.name, close) { model.distributeSelection(menu.id, distribution.key) }
                    }
                }
            }
            TextButton(onClick = { model.copySelection(menu.id) }) { Text(stringResource(R.string.element_copy)) }
            TextButton(onClick = { model.cutSelection(menu.id) }) { Text(stringResource(R.string.element_cut)) }
        }
        if (project.canPaste) {
            TextButton(onClick = { model.paste(menu.id) }) { Text(stringResource(R.string.element_paste)) }
        }
    }
    MenuCanvas(
        model,
        menu,
        chosen,
        pictures,
        Modifier.fillMaxWidth().aspectRatio(menu.width.toFloat() / menu.height),
        film = owner,
    )
    for (picture in pictures.values.mapNotNull { it.error }.distinct()) ErrorText(picture)
    Text(stringResource(R.string.editor_canvas_hint), style = MaterialTheme.typography.bodySmall)
}

/** A drag of elements selected, shown before the project has it: their boxes, by identifier. */
private data class Drag(val from: MenuState, val rects: Map<String, IntRect>)

/**
 * The menu as the disc shows it, its elements drawn by the core. A touch selects an element, with
 * its group; a long press adds it to the selection or takes it out; what is selected moves when
 * dragged, and the corner of a single element resizes it. `modifier` gives its size: the width of
 * the screen on the phone, the zoomed size of the menu on the tablet. `film`: the title that a
 * pop-up menu is shown over; a frame of it stands behind the menu, whose own background the disc
 * does not use. `onPress`: the disc is being tried, and a touch presses a button; nothing is
 * selected or moved.
 */
@Composable
internal fun MenuCanvas(
    model: EditorModel,
    menu: MenuState,
    selected: List<ElementState>,
    pictures: Map<String, ElementPicture>,
    modifier: Modifier = Modifier,
    film: TitleState? = null,
    onPress: ((String) -> Unit)? = null,
) {
    val background = if (film == null) menu.background else BackgroundState("video", NO_FILM, null, film.path, "contain")
    val frameAt = if (film == null) 0L else film.durationMs / 10 // a film often starts on a black picture
    val backgroundPath = when (background.kind) {
        "image" -> background.image
        "video" -> background.video
        else -> null
    }
    val backgroundImage by produceState<ImageBitmap?>(null, backgroundPath, background.kind, frameAt) {
        value = backgroundPath?.let { model.fileImage(it, video = background.kind == "video", atMs = frameAt) }
    }
    val fileImages = HashMap<String, ImageBitmap?>()
    for (element in menu.elements) {
        val path = (element.content as? ElementContent.Picture)?.path ?: continue
        key(element.id) {
            val image by produceState<ImageBitmap?>(null, path) { value = model.fileImage(path, video = false) }
            fileImages[element.id] = image
        }
    }
    var pending by remember { mutableStateOf<Drag?>(null) }
    val dragged = pending?.takeIf { it.from === menu }
    val latest by rememberUpdatedState(menu to selected)
    val press by rememberUpdatedState(onPress)
    val outline = MaterialTheme.colorScheme.primary
    val haptics = LocalHapticFeedback.current
    // Buttons are drawn over everything else, as on the disc.
    val ordered = menu.elements.sortedBy { it.content is ElementContent.Push }

    Canvas(
        modifier.pointerInput(onPress != null) {
            if (onPress != null) {
                detectTapGestures { position ->
                    val (current, _) = latest
                    val point = position / (size.width.toFloat() / current.width)
                    current.elements
                        .lastOrNull { it.visible && it.content is ElementContent.Push && it.holds(point) }
                        ?.let { press?.invoke(it.id) }
                }
                return@pointerInput
            }
            awaitEachGesture {
                val down = awaitFirstDown(requireUnconsumed = false)
                down.consume() // the ground of the tablet does not take it for a touch on itself
                val (current, chosen) = latest
                val scale = size.width.toFloat() / current.width
                val start = down.position / scale
                val touched = current.elements.sortedBy { it.content is ElementContent.Push }
                    .lastOrNull { it.visible && it.holds(start) }
                // The corner of a single element selected resizes it; a drag that starts on an
                // element selected moves the selection; any other one is for the page or the view.
                val corner = chosen.singleOrNull()?.takeIf {
                    !it.locked && (start - it.bounds().bottomRight).getDistance() <= 28.dp.toPx() / scale
                }
                val held = corner ?: chosen.lastOrNull { !it.locked && it.holds(start) }
                var next = withTimeoutOrNull(viewConfiguration.longPressTimeoutMillis) { awaitTouch(down) }
                // Held still: a long press. Not on the corner that resizes, where a finger waits to
                // be precise.
                if (next == null && corner == null && touched != null) {
                    haptics.performHapticFeedback(HapticFeedbackType.LongPress)
                    if (chosen.none { it.id == touched.id }) {
                        model.toggle(touched.id)
                        consumeUntilUp()
                        return@awaitEachGesture
                    }
                    next = awaitTouch(down) // selected: moved if dragged, else taken out
                    if (next is Touch.Lifted) {
                        next.change.consume()
                        model.toggle(touched.id)
                        return@awaitEachGesture
                    }
                }
                val first = when (val touch = next ?: awaitTouch(down)) {
                    is Touch.Lifted -> {
                        touch.change.consume()
                        model.select(touched?.id)
                        return@awaitEachGesture
                    }
                    is Touch.Moved -> touch.change
                    Touch.Taken -> return@awaitEachGesture
                }
                if (held == null) return@awaitEachGesture // the page scrolls
                first.consume()
                val resizing = corner != null
                // Several elements, or a member of a group alone: moved as `op_move_elements` moves
                // them, the hidden members of a group moved whole with them.
                val together = !resizing && (chosen.size > 1 || current.groups.any { held.id in it })
                val moving = chosen.filter { !it.locked }
                fun preview(position: Offset): Drag {
                    val delta = position / scale - start
                    if (!together) return Drag(current, mapOf(held.id to movedRect(current, held, delta, resizing)))
                    val shift = movedBlock(current, moving, held, delta)
                    val boxes = moving.associate {
                        it.id to IntRect(IntOffset(it.x, it.y) + shift, IntSize(it.width, it.height))
                    }
                    return Drag(current, boxes)
                }
                var shown = preview(first.position)
                pending = shown
                drag(first.id) { change ->
                    shown = preview(change.position)
                    pending = shown
                    change.consume()
                }
                val moved = shown.rects.getValue(held.id)
                if (together) {
                    model.edit(
                        "move_elements",
                        "menu_id" to current.id,
                        "element_ids" to chosen.map { it.id },
                        "dx" to moved.left - held.x,
                        "dy" to moved.top - held.y,
                    )
                } else {
                    model.edit(
                        "set_rect",
                        "menu_id" to current.id,
                        "element_id" to held.id,
                        "x" to moved.left,
                        "y" to moved.top,
                        "width" to moved.width,
                        "height" to moved.height,
                    )
                }
            }
        },
    ) {
        val scale = size.width / menu.width
        val screen = Rect(Offset.Zero, size)
        drawRect(Color.Black)
        // on the disc, what a video does not cover (fit "contain") is of the background color
        if (background.kind == "color" || (film == null && background.kind == "video") ||
            (film != null && backgroundImage == null)
        ) {
            drawRect(projectColor(background.color))
        }
        backgroundImage?.let { drawFitted(it, screen, background.fit) }

        fun place(element: ElementState): Rect {
            val rect = dragged?.rects?.get(element.id)?.toRect() ?: element.bounds()
            return Rect(rect.topLeft * scale, rect.size * scale)
        }
        // A shadow or a shape turned may go beyond the menu, where the disc cuts it.
        clipRect {
            for (element in ordered) {
                if (!element.visible) continue
                val target = place(element)
                if (element.content is ElementContent.Picture) {
                    val image = fileImages[element.id]
                    val opacity = element.content.opacity
                    if (image == null) {
                        drawHatched(target)
                    } else if (opacity > 0) {
                        drawFitted(image, target, element.content.fit, opacity / 100f)
                    }
                } else {
                    val picture = pictures[element.id] ?: continue
                    val image = picture.image
                    if (image != null) {
                        val shown = picture.placed(target, scale)
                        drawImage(image, dstOffset = shown.topLeft.rounded(), dstSize = shown.size.rounded())
                    } else if (picture.error != null) {
                        drawHatched(target)
                    }
                }
            }
        }
        for (element in selected) {
            val target = place(element)
            val effect = if (element.visible) null else PathEffect.dashPathEffect(floatArrayOf(12f, 12f))
            drawRect(outline, target.topLeft, target.size, style = Stroke(2.dp.toPx(), pathEffect = effect))
            // the label apart from the picture is part of the button: it moves with it
            val label = element.labelBounds()
            val rect = dragged?.rects?.get(element.id)
            if (label != null && (rect == null || rect.size == IntSize(element.width, element.height))) {
                val moved = target.topLeft / scale - element.bounds().topLeft
                val dashes = PathEffect.dashPathEffect(floatArrayOf(6f, 6f))
                val stroke = Stroke(1.dp.toPx(), pathEffect = dashes)
                drawRect(outline, (label.topLeft + moved) * scale, label.size * scale, style = stroke)
            }
        }
        // only a single element is resized
        selected.singleOrNull()?.takeIf { !it.locked }?.let {
            val corner = place(it).bottomRight
            drawCircle(outline, 9.dp.toPx(), corner)
            drawCircle(Color.White, 4.dp.toPx(), corner)
        }
    }
}

/** What a finger that touched the canvas does next. */
private sealed class Touch {
    class Lifted(val change: PointerInputChange) : Touch()
    class Moved(val change: PointerInputChange) : Touch()

    /** Another gesture took it: a pinch, a page that scrolls. */
    object Taken : Touch()
}

/** Waits for the finger of `down` to be lifted, to move further than the touch slop, or to be
 * taken by another gesture, a second finger among them (a pinch). */
private suspend fun AwaitPointerEventScope.awaitTouch(down: PointerInputChange): Touch {
    val slop = if (down.type == PointerType.Mouse) MOUSE_SLOP.dp.toPx() else viewConfiguration.touchSlop
    while (true) {
        val changes = awaitPointerEvent().changes
        val change = changes.firstOrNull { it.id == down.id } ?: return Touch.Taken
        if (change.isConsumed || changes.count { it.pressed } > 1) return Touch.Taken
        if (change.changedToUp()) return Touch.Lifted(change)
        if ((change.position - down.position).getDistance() > slop) return Touch.Moved(change)
    }
}

/** Takes what the fingers still do, so that nothing else does it, until they are all lifted. */
private suspend fun AwaitPointerEventScope.consumeUntilUp() {
    do {
        val changes = awaitPointerEvent().changes
        changes.forEach { it.consume() }
    } while (changes.any { it.pressed })
}

private fun ElementState.bounds(): Rect =
    Rect(x.toFloat(), y.toFloat(), (x + width).toFloat(), (y + height).toFloat())

/** The box of the label of a video button apart from its picture, on the menu. */
private fun ElementState.labelBounds(): Rect? = (content as? ElementContent.Push)?.labelBox?.toRect()

/** Whether `point` is on the element: in its box, or on its label apart from it. */
private fun ElementState.holds(point: Offset): Boolean =
    bounds().contains(point) || labelBounds()?.contains(point) == true

/** How far the label apart from the picture goes beyond each side of the box of a button. */
private fun ElementState.labelBeyond(): IntRect {
    val label = (content as? ElementContent.Push)?.labelBox ?: return IntRect(0, 0, 0, 0)
    return IntRect(
        max(0, x - label.left),
        max(0, y - label.top),
        max(0, label.right - x - width),
        max(0, label.bottom - y - height),
    )
}

/**
 * Where a picture goes on the screen when the box of its element is at `box`, a pixel of the menu
 * being `scale` pixels of the screen: at its place from the corner of the box, at its size.
 *
 * A box that is no longer of the size the picture was drawn for (an element being resized, or a
 * shape that a step of its rotation brings to a quarter turn, until the core has drawn it again)
 * has its picture placed by one rule for both ways. A picture that covers its box, reaching both
 * sides of it across and down (a shadow, an outline, a quarter turn, a square turned by 45
 * degrees), takes each way what the box has gained that way: only the part of it that is the box
 * is stretched. A picture that falls short of any side of its box (as a long, thin shape does when
 * it is turned well away from lying flat, but not by a quarter turn: a band 400 by 10 at 30
 * degrees) keeps its size both ways, its middle as far from the middle of the box as it was. See
 * [along].
 */
private fun ElementPicture.placed(box: Rect, scale: Float): Rect {
    val covers = left <= 0 && left + width >= boxWidth && top <= 0 && top + height >= boxHeight
    val (x, across) = along(box.left, box.width, left, width, boxWidth, scale, covers)
    val (y, down) = along(box.top, box.height, top, height, boxHeight, scale, covers)
    return Rect(Offset(x, y), Size(across, down))
}

/**
 * Where a picture starts and how long it is along one axis of the screen, where the box of its
 * element starts at `start` and is `length` long. In pixels of the menu, each `scale` pixels of
 * the screen, the picture is `size` long and starts `offset` from its box, which was `drawnFor`
 * long when it was drawn.
 *
 * A picture that `covers` its box, which it then reaches at both ends along this axis, takes what
 * the box has gained since along it. One that does not keeps its size, and its middle stays where
 * it was from the middle of the box. A box that has gained nothing has its picture at its place
 * and at its size either way, and no length is ever below zero.
 */
private fun along(
    start: Float,
    length: Float,
    offset: Int,
    size: Int,
    drawnFor: Int,
    scale: Float,
    covers: Boolean,
): Pair<Float, Float> {
    val gained = length - drawnFor * scale
    return if (covers) {
        Pair(start + offset * scale, size * scale + gained)
    } else {
        Pair(start + offset * scale + gained / 2, size * scale)
    }
}

private fun IntRect.toRect(): Rect = Rect(left.toFloat(), top.toFloat(), right.toFloat(), bottom.toFloat())

private fun Offset.rounded() = IntOffset(x.roundToInt(), y.roundToInt())

private fun Size.rounded() = IntSize(width.roundToInt(), height.roundToInt())

private fun snapped(value: Float): Int = (value / SNAP).roundToInt() * SNAP

/** Where the element goes, dragged by `delta` (pixels of the menu): moved, or resized. */
private fun movedRect(menu: MenuState, element: ElementState, delta: Offset, resizing: Boolean): IntRect {
    // a label apart from the picture stays inside the menu too (it goes with the box)
    val beyond = element.labelBeyond()
    if (resizing) {
        val width = snapped(element.width + delta.x).coerceIn(1, longest(menu.width, element.x, element.width))
        val height = snapped(element.height + delta.y).coerceIn(1, longest(menu.height, element.y, element.height))
        // one right of the box, or under it, follows the edge that moves
        val wide = if (beyond.right > 0) min(width, max(1, menu.width - element.x - beyond.right)) else width
        val high = if (beyond.bottom > 0) min(height, max(1, menu.height - element.y - beyond.bottom)) else height
        return IntRect(element.x, element.y, element.x + wide, element.y + high)
    }
    val x = snapped(element.x + delta.x).coerceIn(0, max(0, menu.width - element.width))
    val y = snapped(element.y + delta.y).coerceIn(0, max(0, menu.height - element.height))
    val left = x.coerceIn(beyond.left, max(beyond.left, menu.width - element.width - beyond.right))
    val top = y.coerceIn(beyond.top, max(beyond.top, menu.height - element.height - beyond.bottom))
    return IntRect(left, top, left + element.width, top + element.height)
}

/** By how much the elements of `moving`, dragged by `delta` (pixels of the menu), move as one
 * block, as `Editor.op_move_elements` moves them: `held`, the one under the finger, snaps to the
 * grid, and the box of them all, labels apart included, stays inside the menu. */
private fun movedBlock(menu: MenuState, moving: List<ElementState>, held: ElementState, delta: Offset): IntOffset {
    val left = moving.minOf { it.x - it.labelBeyond().left }
    val top = moving.minOf { it.y - it.labelBeyond().top }
    val right = moving.maxOf { it.x + it.width + it.labelBeyond().right }
    val bottom = moving.maxOf { it.y + it.height + it.labelBeyond().bottom }
    val dx = snapped(held.x + delta.x) - held.x
    val dy = snapped(held.y + delta.y) - held.y
    return IntOffset(
        dx.coerceIn(-left, max(-left, menu.width - right)),
        dy.coerceIn(-top, max(-top, menu.height - bottom)),
    )
}

/** The longest that a drag makes a side of a box that starts at `start` along a menu `menu` long
 * and is `length` long: as far as the far edge of the menu, and no longer than what the editor
 * gives a side that is changed, the menu, or the length that the side already has when that is
 * longer. A box that starts before the menu has more room than that to the far edge, and the
 * editor would cut the side to the menu when the finger is lifted. */
private fun longest(menu: Int, start: Int, length: Int): Int = max(1, minOf(menu - start, max(menu, length)))

/** A picture placed as a background or an image element fits it: "cover", "contain", "stretch";
 * `alpha`: how opaque it is drawn, from 0 to 1. */
private fun DrawScope.drawFitted(image: ImageBitmap, target: Rect, fit: String, alpha: Float = 1f) {
    if (target.width < 1f || target.height < 1f) return // nothing to show, and no division by zero
    var from = IntRect(0, 0, image.width, image.height)
    var to = target
    if (fit == "cover") {
        val scale = max(target.width / image.width, target.height / image.height)
        val width = (target.width / scale).roundToInt().coerceIn(1, image.width)
        val height = (target.height / scale).roundToInt().coerceIn(1, image.height)
        val left = (image.width - width) / 2
        val top = (image.height - height) / 2
        from = IntRect(left, top, left + width, top + height)
    } else if (fit == "contain") {
        val scale = min(target.width / image.width, target.height / image.height)
        val size = Size(image.width * scale, image.height * scale)
        to = Rect(target.center - Offset(size.width / 2, size.height / 2), size)
    }
    drawImage(
        image,
        srcOffset = IntOffset(from.left, from.top),
        srcSize = IntSize(from.width, from.height),
        dstOffset = to.topLeft.rounded(),
        dstSize = to.size.rounded(),
        alpha = alpha,
    )
}

/** A box crossed out: a picture missing or that cannot be drawn. */
private fun DrawScope.drawHatched(target: Rect) {
    drawRect(Color(0x66808080), target.topLeft, target.size)
    drawLine(Color.Gray, target.topLeft, target.bottomRight)
    drawLine(Color.Gray, target.topRight, target.bottomLeft)
    drawRect(Color.Gray, target.topLeft, target.size, style = Stroke(1.dp.toPx()))
}
