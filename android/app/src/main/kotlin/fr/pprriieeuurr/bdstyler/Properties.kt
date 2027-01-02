package fr.pprriieeuurr.bdstyler

import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Checkbox
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp

// The properties of a menu and of its elements. The phone shows them in one column
// (`MenuProperties`, `ElementProperties`); the tablet shows the same fields in the tabs of its
// inspector (`InspectorTabs.kt`), which calls the pieces below: every change of the project is
// asked here, where `tests/test_android_editor_kotlin.py` checks the names of the fields.

/** Changes one field of a project, or of a menu or an element: `set(field, value, merge)`. */
internal typealias FieldSetter = (String, Any?, String) -> Unit

private fun fileName(path: String?): String = path?.substringAfterLast('/') ?: "—"

@Composable
internal fun kindName(kind: String): String = stringResource(
    when (kind) {
        "text" -> R.string.element_text
        "image" -> R.string.element_image
        "shape" -> R.string.element_shape
        else -> R.string.element_button
    },
)

/** Changes the fields of `menu`. */
internal fun menuSetter(model: EditorModel, menu: MenuState): FieldSetter = { field, value, merge ->
    model.edit("set_menu", "menu_id" to menu.id, "field" to field, "value" to value, merge = merge)
}

/** Changes the fields of `element`, an element of `menu`. */
internal fun elementSetter(model: EditorModel, menu: MenuState, element: ElementState): FieldSetter =
    { field, value, merge ->
        model.edit(
            "set_element",
            "menu_id" to menu.id,
            "element_id" to element.id,
            "field" to field,
            "value" to value,
            merge = merge,
        )
    }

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

// -- the menu -------------------------------------------------------------------------

/** The properties of the menu shown, and the list of its elements. */
@Composable
fun MenuProperties(editor: EditorContext, menu: MenuState) {
    val owner = editor.project.popupOwner(menu.id)
    if (owner == null) {
        SectionTitle(stringResource(R.string.menu_title))
        MenuNameField(editor, menu)
        MenuBackgroundFields(editor, menu)
        MenuMusicField(editor, menu)
    } else { // a pop-up menu goes by its title, and is shown over it: no background, no music
        PopupMenu(editor, owner, shown = true)
    }
    MenuDefaultButtonField(editor, menu)

    SectionTitle(stringResource(R.string.menu_elements))
    if (menu.elements.isEmpty()) Text(stringResource(R.string.menu_no_element))
    ElementList(editor, menu, emptyList())
}

/** The elements of the menu, the front one first: a touch selects one alone, a long press adds it
 * to the selection or takes it out; those selected stand out. */
@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun ElementList(editor: EditorContext, menu: MenuState, chosen: List<ElementState>) {
    val selected = chosen.map { it.id }.toSet()
    for (element in menu.elements.asReversed()) {
        val marks = buildString {
            if (element.id == menu.shownDefaultId) append(" ★")
            if (!element.visible) append(" ◌")
            if (element.locked) append(" 🔒")
        }
        val ground = if (element.id in selected) MaterialTheme.colorScheme.secondaryContainer else Color.Transparent
        Text(
            "${kindName(element.kind)} · ${element.summary}$marks",
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier
                .fillMaxWidth()
                .background(ground)
                .combinedClickable(
                    onClick = { editor.model.selectAlone(element.id) },
                    onLongClick = { editor.model.toggle(element.id, alone = true) },
                )
                .padding(vertical = 10.dp),
        )
        HorizontalDivider()
    }
}

/** What several elements selected show on the phone: how many they are, and the elements of the
 * menu, to add others or to take some out. Their commands are above the menu. */
@Composable
fun SelectionProperties(editor: EditorContext, menu: MenuState, chosen: List<ElementState>) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(
            pluralStringResource(R.plurals.editor_selected, chosen.size, chosen.size),
            style = MaterialTheme.typography.titleMedium,
            modifier = Modifier.weight(1f),
        )
        SymbolButton("✕", stringResource(R.string.editor_deselect)) { editor.model.select(null) }
    }
    SectionTitle(stringResource(R.string.menu_elements))
    Text(stringResource(R.string.editor_selection_hint), style = MaterialTheme.typography.bodySmall)
    ElementList(editor, menu, chosen)
}

@Composable
internal fun MenuNameField(editor: EditorContext, menu: MenuState) {
    val set = menuSetter(editor.model, menu)
    CommittedTextField(stringResource(R.string.property_name), menu.name, editor.generation to menu.id, {
        set("name", it, "menu-name-${menu.id}")
    })
}

/** The size of the menu: that of the disc, or another that can be converted to it. */
@Composable
internal fun MenuResolutionFields(editor: EditorContext, menu: MenuState) {
    val set = menuSetter(editor.model, menu)
    val small = editor.project.disc.videoFormat == "720"
    val discWidth = if (small) 1280 else 1920
    val discHeight = if (small) 720 else 1080
    Text(stringResource(R.string.menu_resolution), style = MaterialTheme.typography.labelMedium)
    if (menu.burnable) {
        Text(stringResource(R.string.menu_resolution_disc, menu.width, menu.height))
    } else {
        Text(
            stringResource(R.string.menu_resolution_other, menu.width, menu.height, discWidth, discHeight),
            color = MaterialTheme.colorScheme.error,
        )
        OutlinedButton(onClick = { set("resolution", if (small) "1280x720" else "1920x1080", "") }) {
            Text(stringResource(R.string.menu_convert))
        }
    }
}

/** The kind, the picture or the video, the fit and the color of the background of the menu. */
@Composable
internal fun MenuBackgroundFields(editor: EditorContext, menu: MenuState) {
    val set = menuSetter(editor.model, menu)
    val background = menu.background
    ChoiceField(
        stringResource(R.string.menu_background),
        editor.choices.list("background_kinds"),
        background.kind,
        { set("background.kind", it, "") },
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
            { set("background.fit", it, "") },
        )
    }
    ColorField(stringResource(R.string.property_color), background.color, editor.project.palette) {
        set("background.color", it, "")
    }
}

/** The music of the menu and its fades; what follows the menu, and how long it then is shown or how
 * long the clip of one that moves lasts. */
@Composable
internal fun MenuMusicField(editor: EditorContext, menu: MenuState) {
    val set = menuSetter(editor.model, menu)
    val sync = editor.generation to menu.id
    FileProperty(
        stringResource(R.string.menu_music),
        menu.music,
        choose = { editor.choose(Purpose.Music(menu.id)) },
        remove = if (menu.music == null) null else {
            { editor.model.edit("set_music", "menu_id" to menu.id) }
        },
    )
    if (menu.music != null) { // the fades of that music
        NumberField(stringResource(R.string.menu_fade_in), menu.fadeIn, 0..60, sync, {
            set("music.fade_in", it, "menu-fade-in-${menu.id}")
        })
        NumberField(stringResource(R.string.menu_fade_out), menu.fadeOut, 0..60, sync, {
            set("music.fade_out", it, "menu-fade-out-${menu.id}")
        })
    }
    MenuEndField(editor, menu)
    if (menu.moves) {
        NumberField(stringResource(R.string.menu_clip_duration), menu.clipDuration, 0..3600, sync, {
            set("clip_duration", it, "menu-clip-${menu.id}")
        }, step = 5)
        val hint = if (menu.ends) R.string.menu_end_moving_hint else R.string.menu_clip_hint
        Text(stringResource(hint), style = MaterialTheme.typography.bodySmall)
    } else if (menu.ends) { // a still menu without an end holds one picture: no length
        // none is automatic here: without a length chosen it is shown a minute
        // (DEFAULT_END_AFTER_MS), and the buttons stop at the shortest length offered
        val seconds = if (menu.clipDuration == 0) 60 else menu.clipDuration
        NumberField(stringResource(R.string.menu_end_duration), seconds, 5..3600, sync, {
            set("clip_duration", it, "menu-clip-${menu.id}")
        }, step = 5)
        Text(stringResource(R.string.menu_end_still_hint), style = MaterialTheme.typography.bodySmall)
    }
}

/** What follows the menu once it has been shown for its length, as the desktop offers it. */
@Composable
private fun MenuEndField(editor: EditorContext, menu: MenuState) {
    val project = editor.project
    val stays = stringResource(if (menu.moves) R.string.menu_end_again else R.string.menu_end_stays)
    val options = mutableListOf(Choice("stay", stays), Choice("none", stringResource(R.string.end_stop)))
    for (title in project.titles) options += Choice("title:${title.id}", stringResource(R.string.end_title, title.name))
    if (menu.id != project.topMenuId) options += Choice("menu:", stringResource(R.string.end_main_menu))
    for (other in project.menus) {
        if (other.id != menu.id) options += Choice("menu:${other.id}", stringResource(R.string.end_menu, other.name))
    }
    val current = menu.endAction
    val selected = when (current?.kind) {
        null -> "stay"
        "jump_menu" -> "menu:${current.menuId.orEmpty()}"
        "jump_title" -> "title:${current.titleId.orEmpty()}"
        else -> current.kind
    }
    // An action that this list does not make (from the computer) is shown by its kind.
    if (options.none { it.key == selected }) {
        val kind = current?.kind
        val name = editor.choices.list("action_kinds").firstOrNull { it.key == kind }?.name
        options += Choice(selected, name ?: selected)
    }
    ChoiceField(stringResource(R.string.menu_end), options, selected, { key ->
        val action = when {
            key == "stay" -> null
            key.startsWith("menu:") -> ActionState("jump_menu", menuId = key.removePrefix("menu:").ifEmpty { null })
            key.startsWith("title:") -> ActionState("jump_title", titleId = key.removePrefix("title:"))
            else -> ActionState("none")
        }
        editor.model.edit("set_menu_end_action", "menu_id" to menu.id, "action" to action?.toMap())
    })
}

@Composable
internal fun MenuDefaultButtonField(editor: EditorContext, menu: MenuState) {
    val set = menuSetter(editor.model, menu)
    val buttons = menu.elements.filter { it.content is ElementContent.Push }
    ChoiceField(
        stringResource(R.string.menu_default_button),
        listOf(Choice("", stringResource(R.string.menu_first_button))) +
            buttons.map { Choice(it.id, it.summary) },
        menu.defaultButtonId.orEmpty(),
        { set("default_button_id", it, "") },
    )
}

// -- an element -----------------------------------------------------------------------

/** The properties of the element selected. */
@Composable
fun ElementProperties(editor: EditorContext, menu: MenuState, element: ElementState) {
    val model = editor.model
    val sync = editor.generation to element.id
    val set = elementSetter(model, menu, element)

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
            TextContentField(content, sync, element, set)
            FontProperties(content.font, sync, element.id, set)
            TextColorFields(editor, content, set)
            TextOutlineFields(editor, content.outlineColor, content.outlineWidth, sync, element.id, set)
            ShadowFields(editor, content.shadow, sync, element.id, set)
        }
        is ElementContent.Picture -> PictureFields(editor, menu, element, content, sync, set)
        is ElementContent.Shape -> {
            ShapeKindField(editor, content, set)
            ShapeStyleFields(editor, content, sync, element.id, set)
            ShapeRotationField(content, sync, element.id, set)
            ShapeGradientFields(editor, content, sync, element.id, set)
            ShadowFields(editor, content.shadow, sync, element.id, set)
        }
        is ElementContent.Push -> {
            ButtonLabelField(content, sync, element, set)
            SectionTitle(stringResource(R.string.button_actions))
            ButtonActions(editor, menu, element, content)

            SectionTitle(stringResource(R.string.button_look))
            ButtonLookFields(editor, menu, element, content, sync, set)

            SectionTitle(stringResource(R.string.button_navigation))
            ButtonNavigationFields(editor, menu, element, content)

            // a pop-up menu shows no picture of a video: the section is only there to take one away
            val popup = editor.project.popupOwner(menu.id) != null
            if (!popup || content.thumbnailTitleId != null) {
                SectionTitle(stringResource(R.string.button_thumbnail))
                ButtonThumbnailFields(editor, menu, element, content, sync, set, popup)
            }
        }
    }

    SectionTitle(stringResource(R.string.property_position))
    ElementPositionFields(editor, menu, element)
    ElementNameField(element, sync, set)
    ElementSwitches(element, set)
}

/** X, Y, the width and the height of the element (fixed while it is locked). */
@Composable
internal fun ElementPositionFields(editor: EditorContext, menu: MenuState, element: ElementState) {
    val sync = editor.generation to element.id

    // The box that the element shows, with the number of one field changed. The numbers of one
    // field are one run for the editor, which judges each of them from where the element stood
    // when the run began, and one step of Undo: the key names the field, so that a number is never
    // judged from where the element stood when another field was touched.
    fun place(field: String, number: Int) {
        fun box(name: String, shown: Int) = if (name == field) number else shown
        editor.model.edit(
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

    // A box may start before the menu or be longer than it (a band turned a quarter turn): each
    // field admits what the menu holds, and the number that it shows when that is beyond, as on
    // the computer. The editor cuts a side that is changed to the menu, or to the length that it
    // had when that is longer, and keeps a box inside the menu, around it when it is longer, or no
    // further beyond the menu than it was.
    val xField: @Composable () -> Unit = {
        NumberField(
            "X",
            element.x,
            minOf(0, element.x)..maxOf(menu.width, element.x),
            sync,
            { place("x", it) },
            !element.locked,
            10,
        )
    }
    val yField: @Composable () -> Unit = {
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
    val widthField: @Composable () -> Unit = {
        NumberField(
            stringResource(R.string.property_width),
            element.width,
            1..maxOf(menu.width, element.width),
            sync,
            { place("width", it) },
            !element.locked,
            10,
        )
    }
    val heightField: @Composable () -> Unit = {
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
    if (LocalTablet.current) {
        // The inspector is narrow: a field needs the room of its two buttons, so one under another.
        Column {
            xField()
            yField()
            widthField()
            heightField()
        }
    } else {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Column(Modifier.weight(1f)) {
                xField()
                yField()
            }
            Column(Modifier.weight(1f)) {
                widthField()
                heightField()
            }
        }
    }
}

@Composable
internal fun ElementNameField(element: ElementState, sync: Any, set: FieldSetter) {
    CommittedTextField(stringResource(R.string.property_name), element.name, sync, {
        set("name", it, "name-${element.id}")
    })
}

/** Whether the element is shown, and whether it can be moved. */
@Composable
internal fun ElementSwitches(element: ElementState, set: FieldSetter) {
    SwitchRow(stringResource(R.string.property_visible), element.visible, { set("visible", it, "") })
    SwitchRow(stringResource(R.string.property_locked), element.locked, { set("locked", it, "") })
}

/** The words of a text. */
@Composable
internal fun TextContentField(content: ElementContent.Words, sync: Any, element: ElementState, set: FieldSetter) {
    CommittedTextField(
        stringResource(R.string.property_text),
        content.text,
        sync,
        { set("text", it, "text-${element.id}") },
        singleLine = false,
    )
}

/** The color and the alignment of a text. */
@Composable
internal fun TextColorFields(editor: EditorContext, content: ElementContent.Words, set: FieldSetter) {
    ColorField(stringResource(R.string.property_color), content.color, editor.project.palette) {
        set("color", it, "")
    }
    ChoiceField(
        stringResource(R.string.property_align),
        editor.choices.list("aligns"),
        content.align,
        { set("align", it, "") },
    )
}

/** The outline of a text or of the label of a button: its color and its thickness. */
@Composable
internal fun TextOutlineFields(
    editor: EditorContext,
    outlineColor: String,
    outlineWidth: Int,
    sync: Any,
    elementId: String,
    set: FieldSetter,
) {
    ColorField(stringResource(R.string.property_outline), outlineColor, editor.project.palette) {
        set("outline_color", it, "")
    }
    NumberField(
        stringResource(R.string.property_outline_width),
        outlineWidth,
        0..50,
        sync,
        { set("outline_width", it, "outline-$elementId") },
    )
}

/** The shadow of a text, of a shape or of the label of a button: whether it has one and, if so,
 * its color, how far it falls to the right and down, and its blur. */
@Composable
internal fun ShadowFields(
    editor: EditorContext,
    shadow: ShadowState,
    sync: Any,
    elementId: String,
    set: FieldSetter,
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

/** The picture of an image: its file, how it fits its box, and how opaque it is. */
@Composable
internal fun PictureFields(
    editor: EditorContext,
    menu: MenuState,
    element: ElementState,
    content: ElementContent.Picture,
    sync: Any,
    set: FieldSetter,
) {
    PictureFileField(editor, menu, element, content)
    PictureFitField(editor, content, set)
    PictureOpacityField(content, sync, element.id, set)
}

/** The file of an image, and a warning if the phone cannot find it. */
@Composable
internal fun PictureFileField(
    editor: EditorContext,
    menu: MenuState,
    element: ElementState,
    content: ElementContent.Picture,
) {
    FileProperty(stringResource(R.string.property_file), content.path, {
        editor.choose(Purpose.ElementImage(menu.id, element.id))
    })
    if (content.missing) ErrorText(stringResource(R.string.property_missing_file))
}

/** How an image fits its box. */
@Composable
internal fun PictureFitField(editor: EditorContext, content: ElementContent.Picture, set: FieldSetter) {
    ChoiceField(
        stringResource(R.string.property_fit),
        editor.choices.list("fits"),
        content.fit,
        { set("fit", it, "") },
    )
}

/** How opaque an image is, in percent. */
@Composable
internal fun PictureOpacityField(content: ElementContent.Picture, sync: Any, elementId: String, set: FieldSetter) {
    NumberField(
        stringResource(R.string.property_opacity),
        content.opacity,
        0..100,
        sync,
        { set("opacity", it, "opacity-$elementId") },
        step = 5,
    )
}

/** The size, bold and italic of a text or of the label of a button. */
@Composable
internal fun FontProperties(font: FontState, sync: Any, elementId: String, set: FieldSetter) {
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
internal fun ShapeKindField(editor: EditorContext, shape: ElementContent.Shape, set: FieldSetter) {
    ChoiceField(
        stringResource(R.string.element_shape),
        editor.choices.list("shapes"),
        shape.shape,
        { set("shape", it, "") },
    )
}

/** The fill, the outline, its thickness and the radius of the corners of a shape. */
@Composable
internal fun ShapeStyleFields(
    editor: EditorContext,
    shape: ElementContent.Shape,
    sync: Any,
    elementId: String,
    set: FieldSetter,
) {
    val palette = editor.project.palette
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
}

/** How far a shape is turned, in degrees: past 359, the angle starts again from 0. */
@Composable
internal fun ShapeRotationField(shape: ElementContent.Shape, sync: Any, elementId: String, set: FieldSetter) {
    NumberField(
        stringResource(R.string.property_rotation),
        shape.rotation,
        0..359,
        sync,
        { set("rotation", it, "rotation-$elementId") },
        step = 15,
        wraps = true,
    )
}

/** The gradient of a shape: whether it has one and, if so, the color it ends with and its angle. */
@Composable
internal fun ShapeGradientFields(
    editor: EditorContext,
    shape: ElementContent.Shape,
    sync: Any,
    elementId: String,
    set: FieldSetter,
) {
    SwitchRow(stringResource(R.string.property_gradient), shape.gradient, { set("gradient", it, "") })
    if (shape.gradient) {
        ColorField(stringResource(R.string.property_gradient_color), shape.gradientColor, editor.project.palette) {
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
}

@Composable
internal fun ButtonLabelField(button: ElementContent.Push, sync: Any, element: ElementState, set: FieldSetter) {
    CommittedTextField(stringResource(R.string.property_label), button.label, sync, {
        set("label", it, "label-${element.id}")
    })
}

/** Where the style of a button keeps the outline and the shadow of its label, under the names
 * of those of a text. */
private const val LABEL_EFFECTS = "style.text_"

/** Sets the outline or the shadow of the label of a button from the rows of those of a text. */
private fun ofLabel(set: FieldSetter): FieldSetter = { field, value, merge ->
    set(LABEL_EFFECTS + field, value, merge)
}

/** The look of a button: its font, the outline and the shadow of its label, its corners, and its
 * colors in each of its three states. */
@Composable
internal fun ButtonLookFields(
    editor: EditorContext,
    menu: MenuState,
    element: ElementState,
    button: ElementContent.Push,
    sync: Any,
    set: FieldSetter,
) {
    val model = editor.model
    val palette = editor.project.palette
    FontProperties(button.font, sync, element.id, set)
    TextOutlineFields(editor, button.outlineColor, button.outlineWidth, sync, element.id, ofLabel(set))
    ShadowFields(editor, button.shadow, sync, element.id, ofLabel(set))
    NumberField(
        stringResource(R.string.property_radius),
        button.cornerRadius,
        0..200,
        sync,
        { set("style.corner_radius", it, "radius-${element.id}") },
        step = 2,
    )
    ButtonPictureFields(editor, menu, element, button, set)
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
    ButtonStatePictureField(editor, menu, element, state, look, set)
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
}

/** The picture that a button shows in its three states and how it fits the button; without one,
 * the button is its box alone. A file that is missing is said, the button is then drawn without it. */
@Composable
internal fun ButtonPictureFields(
    editor: EditorContext,
    menu: MenuState,
    element: ElementState,
    button: ElementContent.Push,
    set: FieldSetter,
) {
    FileProperty(
        stringResource(R.string.button_picture),
        button.imagePath,
        choose = { editor.choose(Purpose.ButtonImage(menu.id, element.id, "")) },
        remove = if (button.imagePath != null) ({ set("style.image_path", "", "") }) else null,
    )
    if (button.imageMissing) ErrorText(stringResource(R.string.property_missing_file))
    ChoiceField(
        stringResource(R.string.property_fit),
        editor.choices.list("fits"),
        button.imageFit,
        { set("style.image_fit", it, "") },
    )
}

/** The picture of one state of a button, which that state shows in place of the one that the three
 * states share. */
@Composable
internal fun ButtonStatePictureField(
    editor: EditorContext,
    menu: MenuState,
    element: ElementState,
    state: String,
    look: LookState,
    set: FieldSetter,
) {
    FileProperty(
        stringResource(R.string.button_picture_state),
        look.imagePath,
        choose = { editor.choose(Purpose.ButtonImage(menu.id, element.id, state)) },
        remove = if (look.imagePath != null) ({ set("style.$state.image_path", "", "") }) else null,
    )
    if (look.imageMissing) {
        ErrorText(stringResource(R.string.property_missing_file))
    } else if (look.imagePath == null) {
        Text(stringResource(R.string.button_picture_state_hint), style = MaterialTheme.typography.bodySmall)
    }
}

/** Where the arrows of the remote lead from the button, and the navigation made for the menu. */
@Composable
internal fun ButtonNavigationFields(
    editor: EditorContext,
    menu: MenuState,
    element: ElementState,
    button: ElementContent.Push,
) {
    val model = editor.model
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
}

/** The frame of a title shown in the button, the instant it is taken at and where the label of the
 * button is beside it; in a pop-up menu ([popup]), which shows no picture, the title alone, to take
 * it away. */
@Composable
internal fun ButtonThumbnailFields(
    editor: EditorContext,
    menu: MenuState,
    element: ElementState,
    button: ElementContent.Push,
    sync: Any,
    set: FieldSetter,
    popup: Boolean,
) {
    ChoiceField(
        stringResource(R.string.button_thumbnail_title),
        listOf(Choice("", stringResource(R.string.button_no_thumbnail))) +
            editor.project.titles.map { Choice(it.id, it.name) },
        button.thumbnailTitleId.orEmpty(),
        { set("thumbnail_title_id", it, "") },
    )
    if (!popup && button.thumbnailTitleId != null) {
        FinishedTextField(stringResource(R.string.button_thumbnail_time), button.thumbnailTime, sync) {
            set("thumbnail_time", it, "")
        }
        LabelPlaceField(editor, menu, element, button)
    }
}

/** Where the label of a video button is: in the button, or on a plate apart from the picture, on
 * one side of it. */
@Composable
private fun LabelPlaceField(editor: EditorContext, menu: MenuState, element: ElementState, button: ElementContent.Push) {
    val places = listOf(
        Choice("inside", stringResource(R.string.label_place_inside)),
        Choice("below", stringResource(R.string.label_place_below)),
        Choice("right", stringResource(R.string.label_place_right)),
        Choice("left", stringResource(R.string.label_place_left)),
        Choice("above", stringResource(R.string.label_place_above)),
    )
    // a label placed by hand over the picture (on the desktop) has no place of its own to choose
    val custom = if (button.labelPlace.isEmpty()) listOf(Choice("", stringResource(R.string.label_place_custom))) else emptyList()
    ChoiceField(
        stringResource(R.string.button_label_place),
        places + custom,
        button.labelPlace,
        { editor.model.edit("place_label", "menu_id" to menu.id, "element_id" to element.id, "placement" to it) },
        enabled = !element.locked,
    )
}

/** What the button does, in order, as the player runs the commands. Every button of a pop-up menu
 * closes it: one that does nothing else is its "close" button. */
@Composable
internal fun ButtonActions(editor: EditorContext, menu: MenuState, element: ElementState, button: ElementContent.Push) {
    val actions = button.actions
    val owner = editor.project.popupOwner(menu.id)

    fun put(next: List<ActionState>, merge: String = "") = editor.model.edit(
        "set_actions",
        "menu_id" to menu.id,
        "element_id" to element.id,
        "actions" to next.map { it.toMap() },
        merge = merge,
    )

    if (owner != null && actions.isEmpty()) Text(stringResource(R.string.popup_close))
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
        ActionFields(editor, action, owner, Triple(editor.generation, element.id, index)) { next, merge ->
            put(actions.mapIndexed { each, old -> if (each == index) next else old }, merge)
        }
    }
    TextButton(onClick = {
        val kind = when {
            owner != null -> "play_chapter"
            editor.project.titles.isEmpty() -> "none"
            else -> "jump_title"
        }
        put(actions + defaultAction(editor.project, kind, owner))
    }) {
        Text(stringResource(R.string.action_add))
    }
    if (owner != null) Text(stringResource(R.string.popup_buttons_hint), style = MaterialTheme.typography.bodySmall)
}

private fun <T> List<T>.swapped(first: Int, second: Int): List<T> =
    toMutableList().also {
        it[first] = this[second]
        it[second] = this[first]
    }

/** An action of a kind just chosen, on what it most likely concerns (as on the desktop): for a
 * button of the pop-up menu of `owner`, that title. */
fun defaultAction(project: ProjectState, kind: String, owner: TitleState? = null): ActionState = when (kind) {
    "jump_title", "play_chapter" -> ActionState(kind, titleId = (owner ?: project.titles.firstOrNull())?.id)
    "play_titles" -> ActionState(kind, titleIds = project.titles.map { it.id })
    "set_audio" -> ActionState(kind, streamNumber = 1)
    else -> ActionState(kind)
}

/** The kind of an action and what it concerns; `owner`: the title of the pop-up menu it is in. */
@Composable
private fun ActionFields(
    editor: EditorContext,
    action: ActionState,
    owner: TitleState?,
    sync: Any,
    change: (ActionState, String) -> Unit,
) {
    val project = editor.project
    val close = stringResource(R.string.popup_close)
    // Over a movie there is nothing to resume, but an action read from a file still shows.
    val kinds = editor.choices.list("action_kinds")
        .filter { owner == null || it.key != "resume" || action.kind == "resume" }
    Column(Modifier.padding(start = 8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        ChoiceField(
            stringResource(R.string.action_kind),
            if (owner == null) kinds else kinds.map { if (it.key == "none") Choice(it.key, close) else it },
            action.kind,
            { change(defaultAction(project, it, owner), "") },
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
        if (action.kind == "play_titles") {
            TitleSequence(project, action.titleIds, sync) { change(action.copy(titleIds = it), "") }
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
        if (action.kind == "play_chapter") {
            NumberField(
                stringResource(R.string.action_chapter),
                action.chapterNumber,
                1..999,
                sync,
                { change(action.copy(chapterNumber = it), "action-$sync") },
            )
        }
        if (action.kind == "set_audio" || action.kind == "set_subtitle") {
            TrackFields(editor, action, owner, sync, change)
        }
        if (action.kind == "resume") {
            Text(stringResource(R.string.action_resume_hint), style = MaterialTheme.typography.bodySmall)
        }
    }
}

/** The sound or the subtitles of an action: the number of a track or, in a menu of the disc, a
 * language that every title then plays or shows, whatever the order of its tracks (as on the
 * desktop). A button of a pop-up menu chooses by number, unless it has a language already. */
@Composable
private fun TrackFields(
    editor: EditorContext,
    action: ActionState,
    owner: TitleState?,
    sync: Any,
    change: (ActionState, String) -> Unit,
) {
    val project = editor.project
    val languages = if (action.kind == "set_audio") project.soundLanguages else project.textLanguages
    val language = action.language
    if (owner == null || language != null) {
        ChoiceField(
            stringResource(R.string.action_choose_by),
            listOf(
                Choice("number", stringResource(R.string.action_by_number)),
                Choice("language", stringResource(R.string.track_language)),
            ),
            if (language == null) "number" else "language",
            { by ->
                if (by == "number") {
                    change(defaultAction(project, action.kind, owner), "")
                } else {
                    languages.firstOrNull()?.let { change(action.copy(language = it, streamNumber = null), "") }
                }
            },
            enabled = language != null || languages.isNotEmpty(),
        )
    }
    if (language != null) {
        val offered = languages.map { Choice(it, languageName(editor, it)) }
        val gone = "${languageName(editor, language)} ${stringResource(R.string.action_not_found)}"
        ChoiceField(
            stringResource(R.string.track_language),
            if (language in languages) offered else offered + Choice(language, gone),
            language,
            { change(action.copy(language = it), "") },
        )
    } else if (action.kind == "set_audio") {
        NumberField(
            stringResource(R.string.action_audio),
            action.streamNumber ?: 1,
            1..32,
            sync,
            { change(action.copy(streamNumber = it), "action-$sync") },
        )
    } else {
        NumberField(
            stringResource(R.string.action_subtitle),
            action.streamNumber ?: 0,
            0..32,
            sync,
            { change(action.copy(streamNumber = it.takeIf { number -> number > 0 }), "action-$sync") },
        )
    }
}

/** The titles that an action plays one after the other: each one checked shows its place in the
 * order of play, and the arrows move it past the checked one before or after it (as on the
 * desktop). */
@Composable
private fun TitleSequence(project: ProjectState, titleIds: List<String>, sync: Any, change: (List<String>) -> Unit) {
    val chosen = titleIds.distinct()
    val names = project.titles.associate { it.id to it.name }
    val shown = remember(sync) { mutableListOf<String>() }
    val rows = titleRows(shown, project.titles.map { it.id }, chosen)
    SideEffect {
        shown.clear()
        shown.addAll(rows)
    }
    val checked = rows.filter { it in chosen }

    // the two rows exchange their titles: the others stay where they are
    fun move(from: Int, to: Int) {
        val first = shown.indexOf(checked[from])
        val second = shown.indexOf(checked[to])
        shown[first] = checked[to]
        shown[second] = checked[from]
        change(checked.swapped(from, to))
    }

    Text(stringResource(R.string.action_titles), style = MaterialTheme.typography.labelMedium)
    for (id in rows) {
        val place = checked.indexOf(id)
        val name = names[id] ?: stringResource(R.string.action_not_found)
        Row(verticalAlignment = Alignment.CenterVertically) {
            Checkbox(checked = place >= 0, onCheckedChange = { on ->
                change(rows.filter { if (it == id) on else it in chosen })
            })
            Text(
                if (place >= 0) "${place + 1} · $name" else name,
                Modifier.weight(1f),
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
            SymbolButton("↑", stringResource(R.string.action_title_up, name), enabled = place > 0) {
                move(place, place - 1)
            }
            SymbolButton(
                "↓",
                stringResource(R.string.action_title_down, name),
                enabled = place >= 0 && place < checked.size - 1,
            ) {
                move(place, place + 1)
            }
        }
    }
}

/** The rows of the list of the titles that an action plays in turn: `shown`, those on the screen,
 * while they show the titles of the project (`titles`) with those of the action (`chosen`) in its
 * order; else the titles of the project, those of the action taking their places in its order, then
 * those of the action that the project no longer has. */
private fun titleRows(shown: List<String>, titles: List<String>, chosen: List<String>): List<String> {
    if (shown.toSet() == (titles + chosen).toSet() && shown.filter { it in chosen } == chosen) {
        return shown.toList()
    }
    val known = chosen.filter { it in titles }
    val places = known.iterator()
    return titles.map { if (it in known) places.next() else it } + chosen.filter { it !in titles }
}

/** A reference to something deleted, shown as such. */
@Composable
private fun broken(choices: List<Choice>, selected: String?): List<Choice> =
    if (selected == null || choices.any { it.key == selected }) {
        emptyList()
    } else {
        listOf(Choice(selected, stringResource(R.string.action_not_found)))
    }
