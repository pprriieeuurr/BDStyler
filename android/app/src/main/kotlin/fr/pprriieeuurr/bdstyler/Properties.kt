package fr.pprriieeuurr.bdstyler

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp

private fun fileName(path: String?): String = path?.substringAfterLast('/') ?: "—"

@Composable
private fun kindName(kind: String): String = stringResource(
    when (kind) {
        "text" -> R.string.element_text
        "image" -> R.string.element_image
        "shape" -> R.string.element_shape
        else -> R.string.element_button
    },
)

/** A file of a property: its name, and how to choose another one. */
@Composable
private fun FileProperty(label: String, path: String?, choose: () -> Unit, remove: (() -> Unit)? = null) {
    Column {
        Text(label, style = MaterialTheme.typography.labelMedium)
        Text(fileName(path), maxLines = 2, overflow = TextOverflow.Ellipsis)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedButton(onClick = choose) { Text(stringResource(R.string.editor_choose)) }
            if (remove != null) TextButton(onClick = remove) { Text(stringResource(R.string.editor_remove)) }
        }
    }
}

/** The properties of the menu shown, and the list of its elements. */
@Composable
fun MenuProperties(editor: EditorContext, menu: MenuState) {
    val model = editor.model
    val sync = editor.generation to menu.id
    fun set(field: String, value: Any?, merge: String = "") =
        model.edit("set_menu", "menu_id" to menu.id, "field" to field, "value" to value, merge = merge)

    SectionTitle(stringResource(R.string.menu_title))
    CommittedTextField(stringResource(R.string.property_name), menu.name, sync, {
        set("name", it, merge = "menu-name-${menu.id}")
    })
    val background = menu.background
    ChoiceField(
        stringResource(R.string.menu_background),
        editor.choices.list("background_kinds"),
        background.kind,
        { set("background.kind", it) },
    )
    if (background.kind == "image") {
        FileProperty(stringResource(R.string.element_image), background.image, {
            editor.choose(Purpose.BackgroundImage(menu.id))
        })
    }
    if (background.kind == "video") {
        FileProperty(stringResource(R.string.menu_video), background.video, {
            editor.choose(Purpose.BackgroundVideo(menu.id))
        })
    }
    if (background.kind != "color") {
        ChoiceField(
            stringResource(R.string.property_fit),
            editor.choices.list("fits"),
            background.fit,
            { set("background.fit", it) },
        )
    }
    ColorField(stringResource(R.string.property_color), background.color, editor.project.palette) {
        set("background.color", it)
    }
    FileProperty(
        stringResource(R.string.menu_music),
        menu.music,
        choose = { editor.choose(Purpose.Music(menu.id)) },
        remove = if (menu.music == null) null else {
            { model.edit("set_music", "menu_id" to menu.id) }
        },
    )
    val buttons = menu.elements.filter { it.content is ElementContent.Push }
    ChoiceField(
        stringResource(R.string.menu_default_button),
        listOf(Choice("", stringResource(R.string.menu_first_button))) +
            buttons.map { Choice(it.id, it.summary) },
        menu.defaultButtonId.orEmpty(),
        { set("default_button_id", it) },
    )

    SectionTitle(stringResource(R.string.menu_elements))
    if (menu.elements.isEmpty()) Text(stringResource(R.string.menu_no_element))
    for (element in menu.elements.asReversed()) { // the front one first
        val marks = buildString {
            if (element.id == menu.shownDefaultId) append(" ★")
            if (!element.visible) append(" ◌")
            if (element.locked) append(" 🔒")
        }
        Text(
            "${kindName(element.kind)} · ${element.summary}$marks",
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier
                .fillMaxWidth()
                .clickable { model.select(element.id) }
                .padding(vertical = 10.dp),
        )
        HorizontalDivider()
    }
}

/** The properties of the element selected. */
@Composable
fun ElementProperties(editor: EditorContext, menu: MenuState, element: ElementState) {
    val model = editor.model
    val sync = editor.generation to element.id
    fun set(field: String, value: Any?, merge: String = "") = model.edit(
        "set_element",
        "menu_id" to menu.id,
        "element_id" to element.id,
        "field" to field,
        "value" to value,
        merge = merge,
    )
    // The box that the element shows, with the number of one field changed. The numbers of one
    // field are one run for the editor, which judges each of them from where the element stood
    // when the run began, and one step of Undo: the key names the field, so that a number is never
    // judged from where the element stood when another field was touched.
    fun place(field: String, number: Int) {
        fun box(name: String, shown: Int) = if (name == field) number else shown
        model.edit(
            "set_rect",
            "menu_id" to menu.id,
            "element_id" to element.id,
            "x" to box("x", element.x),
            "y" to box("y", element.y),
            "width" to box("width", element.width),
            "height" to box("height", element.height),
            merge = "rect-$field-${element.id}",
        )
    }

    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(
            "${kindName(element.kind)} · ${element.summary}",
            style = MaterialTheme.typography.titleMedium,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f),
        )
        SymbolButton("✕", stringResource(R.string.editor_deselect)) { model.select(null) }
    }
    when (val content = element.content) {
        is ElementContent.Words -> {
            CommittedTextField(
                stringResource(R.string.property_text),
                content.text,
                sync,
                { set("text", it, merge = "text-${element.id}") },
                singleLine = false,
            )
            FontProperties(content.font, sync, element.id, ::set)
            ColorField(stringResource(R.string.property_color), content.color, editor.project.palette) {
                set("color", it)
            }
            ChoiceField(
                stringResource(R.string.property_align),
                editor.choices.list("aligns"),
                content.align,
                { set("align", it) },
            )
            ColorField(stringResource(R.string.property_outline), content.outlineColor, editor.project.palette) {
                set("outline_color", it)
            }
            NumberField(
                stringResource(R.string.property_outline_width),
                content.outlineWidth,
                0..50,
                sync,
                { set("outline_width", it, merge = "outline-${element.id}") },
            )
            ShadowProperties(editor, content.shadow, sync, element.id, ::set)
        }
        is ElementContent.Picture -> {
            FileProperty(stringResource(R.string.property_file), content.path, {
                editor.choose(Purpose.ElementImage(menu.id, element.id))
            })
            if (content.missing) ErrorText(stringResource(R.string.property_missing_file))
            ChoiceField(
                stringResource(R.string.property_fit),
                editor.choices.list("fits"),
                content.fit,
                { set("fit", it) },
            )
            NumberField(
                stringResource(R.string.property_opacity),
                content.opacity,
                0..100,
                sync,
                { set("opacity", it, merge = "opacity-${element.id}") },
                step = 5,
            )
        }
        is ElementContent.Shape -> ShapeProperties(editor, content, sync, element.id, ::set)
        is ElementContent.Push -> ButtonProperties(editor, menu, element, content, sync, ::set)
    }

    SectionTitle(stringResource(R.string.property_position))
    // A box may start before the menu or be longer than it (a band turned a quarter turn): each
    // field admits what the menu holds, and the number that it shows when that is beyond, as on
    // the computer. The editor cuts a side that is changed to the menu, or to the length that it
    // had when that is longer, and keeps a box inside the menu, around it when it is longer, or no
    // further beyond the menu than it was.
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Column(Modifier.weight(1f)) {
            NumberField(
                "X",
                element.x,
                minOf(0, element.x)..maxOf(menu.width, element.x),
                sync,
                { place("x", it) },
                !element.locked,
                10,
            )
            NumberField(
                "Y",
                element.y,
                minOf(0, element.y)..maxOf(menu.height, element.y),
                sync,
                { place("y", it) },
                !element.locked,
                10,
            )
        }
        Column(Modifier.weight(1f)) {
            NumberField(
                stringResource(R.string.property_width),
                element.width,
                1..maxOf(menu.width, element.width),
                sync,
                { place("width", it) },
                !element.locked,
                10,
            )
            NumberField(
                stringResource(R.string.property_height),
                element.height,
                1..maxOf(menu.height, element.height),
                sync,
                { place("height", it) },
                !element.locked,
                10,
            )
        }
    }
    CommittedTextField(stringResource(R.string.property_name), element.name, sync, {
        set("name", it, merge = "name-${element.id}")
    })
    SwitchRow(stringResource(R.string.property_visible), element.visible, { set("visible", it) })
    SwitchRow(stringResource(R.string.property_locked), element.locked, { set("locked", it) })
}

/** The size, bold and italic of a text or of the label of a button. */
@Composable
private fun FontProperties(
    font: FontState,
    sync: Any,
    elementId: String,
    set: (String, Any?, String) -> Unit,
) {
    NumberField(
        stringResource(R.string.property_size),
        font.size,
        1..600,
        sync,
        { set("font.size", it, "font-$elementId") },
        step = 2,
    )
    Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
        SwitchRow(stringResource(R.string.property_bold), font.bold, { set("font.bold", it, "") })
        SwitchRow(stringResource(R.string.property_italic), font.italic, { set("font.italic", it, "") })
    }
}

@Composable
private fun ShapeProperties(
    editor: EditorContext,
    shape: ElementContent.Shape,
    sync: Any,
    elementId: String,
    set: (String, Any?, String) -> Unit,
) {
    val palette = editor.project.palette
    ChoiceField(
        stringResource(R.string.element_shape),
        editor.choices.list("shapes"),
        shape.shape,
        { set("shape", it, "") },
    )
    ColorField(stringResource(R.string.property_fill), shape.fill, palette) { set("fill", it, "") }
    ColorField(stringResource(R.string.property_outline), shape.strokeColor, palette) {
        set("stroke_color", it, "")
    }
    NumberField(
        stringResource(R.string.property_thickness),
        shape.strokeWidth,
        0..100,
        sync,
        { set("stroke_width", it, "stroke-$elementId") },
    )
    if (shape.shape == "rectangle" || shape.shape == "speech_bubble") {
        NumberField(
            stringResource(R.string.property_radius),
            shape.cornerRadius,
            0..500,
            sync,
            { set("corner_radius", it, "radius-$elementId") },
            step = 4,
        )
    }
    NumberField(
        stringResource(R.string.property_rotation),
        shape.rotation,
        0..359,
        sync,
        { set("rotation", it, "rotation-$elementId") },
        step = 15,
        wraps = true,
    )
    SwitchRow(stringResource(R.string.property_gradient), shape.gradient, { set("gradient", it, "") })
    if (shape.gradient) {
        ColorField(stringResource(R.string.property_gradient_color), shape.gradientColor, palette) {
            set("gradient_color", it, "")
        }
        NumberField(
            stringResource(R.string.property_gradient_angle),
            shape.gradientAngle,
            0..359,
            sync,
            { set("gradient_angle", it, "gradient-angle-$elementId") },
            step = 15,
            wraps = true,
        )
    }
    ShadowProperties(editor, shape.shadow, sync, elementId, set)
}

/** The shadow of a text or of a shape: whether it has one and, if so, its color, how far it falls
 * to the right and down, and its blur. */
@Composable
private fun ShadowProperties(
    editor: EditorContext,
    shadow: ShadowState,
    sync: Any,
    elementId: String,
    set: (String, Any?, String) -> Unit,
) {
    SwitchRow(stringResource(R.string.property_shadow), shadow.shown, { set("shadow", it, "") })
    if (shadow.shown) {
        ColorField(stringResource(R.string.property_shadow_color), shadow.color, editor.project.palette) {
            set("shadow_color", it, "")
        }
        NumberField(
            stringResource(R.string.property_shadow_dx),
            shadow.dx,
            -200..200,
            sync,
            { set("shadow_dx", it, "shadow-dx-$elementId") },
        )
        NumberField(
            stringResource(R.string.property_shadow_dy),
            shadow.dy,
            -200..200,
            sync,
            { set("shadow_dy", it, "shadow-dy-$elementId") },
        )
        NumberField(
            stringResource(R.string.property_blur),
            shadow.blur,
            0..50,
            sync,
            { set("shadow_blur", it, "shadow-blur-$elementId") },
        )
    }
}

@Composable
private fun ButtonProperties(
    editor: EditorContext,
    menu: MenuState,
    element: ElementState,
    button: ElementContent.Push,
    sync: Any,
    set: (String, Any?, String) -> Unit,
) {
    val model = editor.model
    val palette = editor.project.palette
    CommittedTextField(stringResource(R.string.property_label), button.label, sync, {
        set("label", it, "label-${element.id}")
    })
    Actions(editor, menu, element, button.actions)

    SectionTitle(stringResource(R.string.button_look))
    FontProperties(button.font, sync, element.id, set)
    NumberField(
        stringResource(R.string.property_radius),
        button.cornerRadius,
        0..200,
        sync,
        { set("style.corner_radius", it, "radius-${element.id}") },
        step = 2,
    )
    // The state edited is the one the menu shows.
    val state by model.buttonState.collectAsState()
    ChoiceField(
        stringResource(R.string.button_state),
        editor.choices.list("button_states"),
        state,
        model::previewButtons,
    )
    val look = button.looks.getValue(state)
    ColorField(stringResource(R.string.property_fill), look.fill, palette) { set("style.$state.fill", it, "") }
    ColorField(stringResource(R.string.property_text_color), look.textColor, palette) {
        set("style.$state.text_color", it, "")
    }
    ColorField(stringResource(R.string.property_border), look.borderColor, palette) {
        set("style.$state.border_color", it, "")
    }
    NumberField(
        stringResource(R.string.property_thickness),
        look.borderWidth,
        0..50,
        sync to state,
        { set("style.$state.border_width", it, "border-${element.id}-$state") },
    )
    Column {
        TextButton(onClick = { model.edit("copy_style", "menu_id" to menu.id, "element_id" to element.id) }) {
            Text(stringResource(R.string.button_copy_menu))
        }
        TextButton(onClick = {
            model.edit("copy_style", "menu_id" to menu.id, "element_id" to element.id, "everywhere" to true)
        }) {
            Text(stringResource(R.string.button_copy_project))
        }
    }

    SectionTitle(stringResource(R.string.button_navigation))
    val others = listOf(Choice("", stringResource(R.string.button_no_target))) +
        menu.elements.filter { it.content is ElementContent.Push && it.id != element.id }
            .map { Choice(it.id, it.summary) }
    for (direction in editor.choices.list("directions")) {
        ChoiceField(direction.name, others, button.navigation[direction.key].orEmpty(), {
            model.edit(
                "set_navigation",
                "menu_id" to menu.id,
                "element_id" to element.id,
                "direction" to direction.key,
                "target" to it,
            )
        })
    }
    TextButton(onClick = { model.edit("auto_navigation", "menu_id" to menu.id) }) {
        Text(stringResource(R.string.menu_auto_navigation))
    }

    SectionTitle(stringResource(R.string.button_thumbnail))
    ChoiceField(
        stringResource(R.string.button_thumbnail_title),
        listOf(Choice("", stringResource(R.string.button_no_thumbnail))) +
            editor.project.titles.map { Choice(it.id, it.name) },
        button.thumbnailTitleId.orEmpty(),
        { set("thumbnail_title_id", it, "") },
    )
    if (button.thumbnailTitleId != null) {
        FinishedTextField(stringResource(R.string.button_thumbnail_time), button.thumbnailTime, sync) {
            set("thumbnail_time", it, "")
        }
    }
}

/** What the button does, in order, as the player runs the commands. */
@Composable
private fun Actions(editor: EditorContext, menu: MenuState, element: ElementState, actions: List<ActionState>) {
    fun put(next: List<ActionState>, merge: String = "") = editor.model.edit(
        "set_actions",
        "menu_id" to menu.id,
        "element_id" to element.id,
        "actions" to next.map { it.toMap() },
        merge = merge,
    )

    SectionTitle(stringResource(R.string.button_actions))
    actions.forEachIndexed { index, action ->
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("${index + 1}.", Modifier.weight(1f))
            SymbolButton("↑", stringResource(R.string.editor_move_up), enabled = index > 0) {
                put(actions.swapped(index, index - 1))
            }
            SymbolButton("↓", stringResource(R.string.editor_move_down), enabled = index < actions.size - 1) {
                put(actions.swapped(index, index + 1))
            }
            SymbolButton("✕", stringResource(R.string.action_remove)) {
                put(actions.filterIndexed { each, _ -> each != index })
            }
        }
        ActionFields(editor, action, Triple(editor.generation, element.id, index)) { next, merge ->
            put(actions.mapIndexed { each, old -> if (each == index) next else old }, merge)
        }
    }
    TextButton(onClick = {
        val kind = if (editor.project.titles.isEmpty()) "none" else "jump_title"
        put(actions + defaultAction(editor.project, kind))
    }) {
        Text(stringResource(R.string.action_add))
    }
}

private fun <T> List<T>.swapped(first: Int, second: Int): List<T> =
    toMutableList().also {
        it[first] = this[second]
        it[second] = this[first]
    }

/** An action of a kind just chosen, on what it most likely concerns (as on the desktop). */
fun defaultAction(project: ProjectState, kind: String): ActionState = when (kind) {
    "jump_title", "play_chapter" -> ActionState(kind, titleId = project.titles.firstOrNull()?.id)
    "set_audio" -> ActionState(kind, streamNumber = 1)
    else -> ActionState(kind)
}

/** The kind of an action and what it concerns. */
@Composable
private fun ActionFields(
    editor: EditorContext,
    action: ActionState,
    sync: Any,
    change: (ActionState, String) -> Unit,
) {
    val project = editor.project
    Column(Modifier.padding(start = 8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        ChoiceField(
            stringResource(R.string.action_kind),
            editor.choices.list("action_kinds"),
            action.kind,
            { change(defaultAction(project, it), "") },
        )
        if (action.kind == "jump_title" || action.kind == "play_chapter") {
            val titles = project.titles.map { Choice(it.id, it.name) }
            ChoiceField(
                stringResource(R.string.action_title),
                titles + broken(titles, action.titleId),
                action.titleId.orEmpty(),
                { change(action.copy(titleId = it), "") },
            )
        }
        if (action.kind == "jump_menu") {
            val menus = listOf(Choice("", stringResource(R.string.action_main_menu))) +
                project.menus.map { Choice(it.id, it.name) }
            ChoiceField(
                stringResource(R.string.menu_title),
                menus + broken(menus, action.menuId),
                action.menuId.orEmpty(),
                { change(action.copy(menuId = it.ifEmpty { null }), "") },
            )
        }
        when (action.kind) {
            "play_chapter" -> NumberField(
                stringResource(R.string.action_chapter),
                action.chapterNumber,
                1..999,
                sync,
                { change(action.copy(chapterNumber = it), "action-$sync") },
            )
            "set_audio" -> NumberField(
                stringResource(R.string.action_audio),
                action.streamNumber ?: 1,
                1..32,
                sync,
                { change(action.copy(streamNumber = it), "action-$sync") },
            )
            "set_subtitle" -> NumberField(
                stringResource(R.string.action_subtitle),
                action.streamNumber ?: 0,
                0..32,
                sync,
                { change(action.copy(streamNumber = it.takeIf { number -> number > 0 }), "action-$sync") },
            )
        }
    }
}

/** A reference to something deleted, shown as such. */
@Composable
private fun broken(choices: List<Choice>, selected: String?): List<Choice> =
    if (selected == null || choices.any { it.key == selected }) {
        emptyList()
    } else {
        listOf(Choice(selected, stringResource(R.string.action_not_found)))
    }
