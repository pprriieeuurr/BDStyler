package fr.pprriieeuurr.bdstyler

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.key
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

// The inspector of the window of 2.0 on a tablet: four tabs on the right of the menu. They show the
// same fields as the phone's editor (`Properties.kt` and `TitlesTab.kt` hold the fields and ask
// the core for every change); here they are sorted by what they are for.

/** The tabs of the inspector, by their place in the row. */
internal const val INSPECTOR_PROPERTIES = 0
internal const val INSPECTOR_TITLE = 1
internal const val INSPECTOR_NAVIGATION = 2
internal const val INSPECTOR_STYLE = 3

/**
 * The inspector: `tab` says which of its four tabs is open. What a tab shows follows what is
 * selected (`chosen`): one element, several, else the menu; the title chosen in the side panel has
 * its own tab.
 */
@Composable
internal fun TabletInspector(
    editor: EditorContext,
    menu: MenuState?,
    chosen: List<ElementState>,
    title: TitleState?,
    tab: Int,
    selectTab: (Int) -> Unit,
    modifier: Modifier = Modifier,
) {
    val bd = LocalBd.current
    val element = chosen.singleOrNull()
    val several = chosen.size > 1
    // What another tab, another element or another title shows starts at its top.
    val scroll = key(tab, menu?.id, element?.id, title?.id) { rememberScrollState() }
    Column(modifier.fillMaxHeight().background(bd.panel)) {
        InspectorTabRow(tab, selectTab)
        Hairline()
        Column(
            Modifier
                .weight(1f)
                .fillMaxWidth()
                .verticalScroll(scroll)
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            when {
                tab == INSPECTOR_TITLE -> TitleTab(editor, title)
                several && menu != null && tab == INSPECTOR_PROPERTIES -> SelectionTab(editor, menu, chosen)
                several -> Hint(stringResource(R.string.inspector_several))
                tab == INSPECTOR_NAVIGATION -> NavigationTab(editor, menu, element)
                tab == INSPECTOR_STYLE -> StyleTab(editor, menu, element)
                else -> PropertiesTab(editor, menu, element)
            }
        }
    }
}

@Composable
private fun InspectorTabRow(tab: Int, select: (Int) -> Unit) {
    val bd = LocalBd.current
    val names = listOf(
        R.string.inspector_tab_properties,
        R.string.inspector_tab_title,
        R.string.inspector_tab_navigation,
        R.string.inspector_tab_style,
    )
    Row(Modifier.fillMaxWidth()) {
        names.forEachIndexed { index, name ->
            val chosen = index == tab
            Box(
                Modifier
                    .weight(1f)
                    .clickable { select(index) }
                    .padding(top = 14.dp),
                contentAlignment = Alignment.TopCenter,
            ) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(
                        stringResource(name),
                        color = if (chosen) bd.accent else bd.muted,
                        fontSize = 13.sp,
                        fontWeight = if (chosen) FontWeight.SemiBold else FontWeight.Normal,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                    Box(
                        Modifier
                            .padding(top = 12.dp)
                            .fillMaxWidth()
                            .height(2.dp)
                            .background(if (chosen) bd.accent else Color.Transparent),
                    )
                }
            }
        }
    }
}

/** A group of fields under its name, in small capitals, and a line. */
@Composable
internal fun FormSection(title: String, content: @Composable ColumnScope.() -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        CaptionText(title.uppercase())
        Hairline()
        content()
    }
}

@Composable
private fun Hint(text: String) {
    Text(text, color = LocalBd.current.muted, fontSize = 13.sp)
}

// -- Properties -------------------------------------------------------------------------

@Composable
private fun PropertiesTab(editor: EditorContext, menu: MenuState?, element: ElementState?) {
    when {
        menu == null -> Hint(stringResource(R.string.editor_no_menu))
        element == null -> MenuPropertiesTab(editor, menu)
        else -> ElementPropertiesTab(editor, menu, element)
    }
}

/** What nothing selected shows: the menu itself, how many things it holds, and whether a disc can have it. */
@Composable
private fun MenuPropertiesTab(editor: EditorContext, menu: MenuState) {
    val bd = LocalBd.current
    val buttons = menu.elements.count { it.content is ElementContent.Push }
    val issues = editor.project.issues.filter { it.menuId == menu.id }
    val owner = editor.project.popupOwner(menu.id)
    if (owner == null) {
        FormSection(stringResource(R.string.menu_title)) {
            MenuNameField(editor, menu)
        }
    } else {
        FormSection(stringResource(R.string.title_popup)) {
            PopupMenu(editor, owner, titled = false, shown = true)
        }
    }
    FormSection(stringResource(R.string.inspector_information)) {
        InfoRow(stringResource(R.string.menu_elements), "${menu.elements.size}")
        InfoRow(stringResource(R.string.inspector_buttons), "$buttons")
        if (issues.isEmpty()) {
            InfoRow(stringResource(R.string.inspector_bluray), "✓ " + stringResource(R.string.inspector_compatible), bd.success)
        } else {
            InfoRow(stringResource(R.string.inspector_bluray), "${issues.size}", bd.warning)
            for (issue in issues) {
                val error = issue.severity == "error"
                Text(
                    (if (error) "✗ " else "⚠ ") + issue.message,
                    color = if (error) bd.danger else bd.warning,
                    fontSize = 12.sp,
                    modifier = Modifier.clickable { issue.elementId?.let(editor.model::selectAlone) },
                )
            }
        }
        MenuResolutionFields(editor, menu)
    }
    if (owner == null) {
        FormSection(stringResource(R.string.menu_music)) {
            MenuMusicField(editor, menu)
        }
    }
}

@Composable
private fun InfoRow(label: String, value: String, color: Color = Color.Unspecified) {
    val bd = LocalBd.current
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text(label, color = bd.muted, fontSize = 13.sp, modifier = Modifier.weight(1f))
        Text(value, color = if (color == Color.Unspecified) bd.text else color, fontSize = 13.sp)
    }
}

/** Duplicate and delete what is selected, or select nothing: beside its name. */
@Composable
private fun SelectionIcons(model: EditorModel, menu: MenuState) {
    IconAction(
        icon = "duplicate",
        description = stringResource(R.string.element_duplicate),
        onClick = { model.duplicateSelection(menu.id) },
    )
    IconAction(
        icon = "delete",
        description = stringResource(R.string.editor_delete),
        onClick = { model.deleteSelection(menu.id) },
    )
    IconAction(icon = "close", description = stringResource(R.string.editor_deselect), onClick = { model.select(null) })
}

/** Several elements selected: how many, and how to add others or take some out. Their other
 * commands are in the toolbar. */
@Composable
private fun SelectionTab(editor: EditorContext, menu: MenuState, chosen: List<ElementState>) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(
            pluralStringResource(R.plurals.editor_selected, chosen.size, chosen.size),
            color = LocalBd.current.text,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
            modifier = Modifier.weight(1f),
        )
        SelectionIcons(editor.model, menu)
    }
    Hint(stringResource(R.string.editor_selection_hint))
}

/** The element selected: what it is made of, where it is, its name, whether it shows and moves. */
@Composable
private fun ElementPropertiesTab(editor: EditorContext, menu: MenuState, element: ElementState) {
    val model = editor.model
    val bd = LocalBd.current
    val sync = editor.generation to element.id
    val set = elementSetter(model, menu, element)

    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(
            "${kindName(element.kind)} · ${element.summary}",
            color = bd.text,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f),
        )
        SelectionIcons(model, menu)
    }
    when (val content = element.content) {
        is ElementContent.Words -> FormSection(stringResource(R.string.element_text)) {
            TextContentField(content, sync, element, set)
        }
        is ElementContent.Picture -> FormSection(stringResource(R.string.element_image)) {
            PictureFileField(editor, menu, element, content)
        }
        is ElementContent.Shape -> FormSection(stringResource(R.string.element_shape)) {
            ShapeKindField(editor, content, set)
            ShapeRotationField(content, sync, element.id, set)
        }
        is ElementContent.Push -> {
            FormSection(stringResource(R.string.element_button)) {
                ButtonLabelField(content, sync, element, set)
            }
            FormSection(stringResource(R.string.button_actions)) {
                ButtonActions(editor, menu, element, content)
            }
        }
    }
    FormSection(stringResource(R.string.property_position)) {
        ElementPositionFields(editor, menu, element)
    }
    FormSection(stringResource(R.string.inspector_element)) {
        ElementNameField(element, sync, set)
        ElementSwitches(element, set)
    }
}

// -- Title ------------------------------------------------------------------------------

/** The title chosen in the side panel: its video, its chapters, its tracks, what follows it. */
@Composable
private fun TitleTab(editor: EditorContext, title: TitleState?) {
    if (title == null) {
        Hint(stringResource(R.string.inspector_title_hint))
        return
    }
    FormSection(stringResource(R.string.inspector_tab_title)) {
        TitleNameField(editor, title)
        TitleVideoRow(editor, title)
        if (!title.slideshow) TitleEncodingFields(editor, title)
    }
    FormSection(stringResource(R.string.title_end)) {
        EndAction(editor, title)
    }
    FormSection(stringResource(R.string.title_chapters, title.chapters.size)) {
        Chapters(editor, title, titled = false)
    }
    if (!title.slideshow) { // its music, chosen on the computer, is its sound
        FormSection(stringResource(R.string.title_audio)) {
            Audio(editor, title, titled = false)
        }
    }
    FormSection(stringResource(R.string.title_subtitles)) {
        Subtitles(editor, title, titled = false)
    }
    FormSection(stringResource(R.string.title_popup)) {
        PopupMenu(editor, title, titled = false)
    }
    TitleActions(editor, title)
}

// -- Navigation -------------------------------------------------------------------------

/** Where the arrows of the remote lead, and which button the menu opens on. */
@Composable
private fun NavigationTab(editor: EditorContext, menu: MenuState?, element: ElementState?) {
    if (menu == null) {
        Hint(stringResource(R.string.editor_no_menu))
        return
    }
    val button = element?.content as? ElementContent.Push
    if (element != null && button != null) {
        FormSection(stringResource(R.string.button_navigation)) {
            ButtonNavigationFields(editor, menu, element, button)
        }
        FormSection(stringResource(R.string.menu_default_button)) {
            SwitchRow(
                stringResource(R.string.nav_default),
                menu.shownDefaultId == element.id,
                {
                    editor.model.edit(
                        "set_menu",
                        "menu_id" to menu.id,
                        "field" to "default_button_id",
                        "value" to if (it) element.id else "",
                    )
                },
            )
        }
    } else {
        Hint(stringResource(R.string.inspector_navigation_hint))
        FormSection(stringResource(R.string.menu_default_button)) {
            MenuDefaultButtonField(editor, menu)
            TextButton(onClick = { editor.model.edit("auto_navigation", "menu_id" to menu.id) }) {
                Text(stringResource(R.string.menu_auto_navigation))
            }
        }
    }
}

// -- Style ------------------------------------------------------------------------------

/** How the element looks (its font, its colors, its corners), or, with none selected, the menu's background and colors. */
@Composable
private fun StyleTab(editor: EditorContext, menu: MenuState?, element: ElementState?) {
    if (menu == null) {
        Hint(stringResource(R.string.editor_no_menu))
        return
    }
    if (element == null) {
        if (editor.project.popupOwner(menu.id) == null) { // behind a pop-up menu is its title
            FormSection(stringResource(R.string.menu_background)) {
                MenuBackgroundFields(editor, menu)
            }
        }
        Colors(editor)
        return
    }
    val sync = editor.generation to element.id
    val set = elementSetter(editor.model, menu, element)
    when (val content = element.content) {
        is ElementContent.Words -> {
            FormSection(stringResource(R.string.inspector_font)) { FontProperties(content.font, sync, element.id, set) }
            FormSection(stringResource(R.string.property_color)) { TextColorFields(editor, content, set) }
            FormSection(stringResource(R.string.property_outline)) {
                TextOutlineFields(editor, content.outlineColor, content.outlineWidth, sync, element.id, set)
            }
            FormSection(stringResource(R.string.property_shadow)) {
                ShadowFields(editor, content.shadow, sync, element.id, set)
            }
        }
        is ElementContent.Picture -> {
            FormSection(stringResource(R.string.property_fit)) { PictureFitField(editor, content, set) }
            FormSection(stringResource(R.string.property_opacity)) {
                PictureOpacityField(content, sync, element.id, set)
            }
        }
        is ElementContent.Shape -> {
            FormSection(stringResource(R.string.element_shape)) {
                ShapeStyleFields(editor, content, sync, element.id, set)
            }
            FormSection(stringResource(R.string.property_gradient)) {
                ShapeGradientFields(editor, content, sync, element.id, set)
            }
            FormSection(stringResource(R.string.property_shadow)) {
                ShadowFields(editor, content.shadow, sync, element.id, set)
            }
        }
        is ElementContent.Push -> {
            FormSection(stringResource(R.string.button_look)) {
                ButtonLookFields(editor, menu, element, content, sync, set)
            }
            // as on the phone, a pop-up menu shows no picture of a video
            val popup = editor.project.popupOwner(menu.id) != null
            if (!popup || content.thumbnailTitleId != null) {
                FormSection(stringResource(R.string.button_thumbnail)) {
                    ButtonThumbnailFields(editor, menu, element, content, sync, set, popup)
                }
            }
        }
    }
}
