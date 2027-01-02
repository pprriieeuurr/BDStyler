package fr.pprriieeuurr.bdstyler

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.Checkbox
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import java.util.Locale

/** The longest shift of a subtitle track, in milliseconds either way: the bound of the core. */
private const val MAX_SUBTITLE_OFFSET_MS = 3_600_000

/** What the minus and plus buttons move a shift by, in milliseconds. */
private const val SUBTITLE_OFFSET_STEP_MS = 100

/** The name of a track language: that of Android for the ISO codes it knows. */
@Composable
internal fun languageName(editor: EditorContext, code: String): String {
    if (code == "und") return stringResource(R.string.language_undetermined)
    val two = editor.choices.languages.firstOrNull { it.code == code }?.two ?: return code
    val locale = LocalConfiguration.current.locales[0]
    val name = Locale.forLanguageTag(two).getDisplayLanguage(locale)
    return name.replaceFirstChar { it.titlecase(locale) }.ifBlank { code }
}

@Composable
private fun LanguageField(editor: EditorContext, code: String, choose: (String) -> Unit) {
    val languages = editor.choices.languages.map { Choice(it.code, languageName(editor, it.code)) }
    val known = languages.any { it.key == code }
    ChoiceField(
        stringResource(R.string.track_language),
        if (known) languages else languages + Choice(code, code),
        code,
        choose,
        modifier = Modifier,
    )
}

/** The titles of the disc: their videos, chapters, tracks and what follows each. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun TitlesTab(editor: EditorContext) {
    val project = editor.project
    var open by rememberSaveable { mutableStateOf("") }
    val list = rememberLazyListState()
    val focus = LocalFocusManager.current
    // The slot just added is the last one of the list: it opens, and the list goes to it.
    var added by remember { mutableStateOf("") }
    LaunchedEffect(added, project.titles.size) {
        val index = project.titles.indexOfFirst { it.id == added }
        if (index < 0) return@LaunchedEffect
        list.animateScrollToItem(index + 1) // after the buttons
        added = ""
    }
    LazyColumn(
        Modifier.fillMaxSize().padding(horizontal = 8.dp),
        state = list,
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        item {
            Column {
                // The buttons wrap: a phone is too narrow for the three of them.
                FlowRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    Button(onClick = { editor.choose(Purpose.AddVideos) }) {
                        Text(stringResource(R.string.titles_add_videos))
                    }
                    TextButton(onClick = {
                        focus.clearFocus() // a value typed is applied first
                        editor.model.addSlot {
                            open = it
                            added = it
                        }
                    }) {
                        Text(stringResource(R.string.titles_add_slot))
                    }
                    if (project.emptySlots > 0) {
                        TextButton(onClick = { editor.model.edit("remove_empty_slots") }) {
                            Text(
                                pluralStringResource(
                                    R.plurals.titles_remove_slots,
                                    project.emptySlots,
                                    project.emptySlots,
                                ),
                            )
                        }
                    }
                }
                if (project.titles.isEmpty()) Text(stringResource(R.string.titles_none))
            }
        }
        items(project.titles) { title -> // no key: a file made by hand may repeat an identifier
            TitleCard(editor, title, title.id == open) { open = if (open == title.id) "" else title.id }
        }
    }
}

@Composable
private fun TitleCard(editor: EditorContext, title: TitleState, open: Boolean, toggle: () -> Unit) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(Modifier.fillMaxWidth().clickable(onClick = toggle), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("${title.symbol} ${title.name}", style = MaterialTheme.typography.titleMedium)
                    Text(
                        buildString {
                            append(title.file.ifEmpty { title.status })
                            if (title.durationMs > 0) append(" — ").append(duration(title.durationMs))
                        },
                        style = MaterialTheme.typography.bodySmall,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                    if (title.missing) ErrorText(stringResource(R.string.property_missing_file))
                }
                Text(if (open) "▴" else "▾")
            }
            if (open) TitleDetails(editor, title)
        }
    }
}

@Composable
private fun TitleDetails(editor: EditorContext, title: TitleState) {
    TitleNameField(editor, title)
    TitleVideoRow(editor, title)
    if (!title.slideshow) TitleEncodingFields(editor, title)
    EndAction(editor, title)
    Chapters(editor, title)
    if (!title.slideshow) Audio(editor, title) // its music, chosen on the computer, is its sound
    Subtitles(editor, title)
    PopupMenu(editor, title)
    TitleActions(editor, title)
}

// The pieces of the properties of a title: the phone shows them one under the other, the
// tablet in the sections of the tab of its inspector.

@Composable
internal fun TitleNameField(editor: EditorContext, title: TitleState) {
    fun set(field: String, value: String, merge: String = "") =
        editor.model.edit("set_title", "title_id" to title.id, "field" to field, "value" to value, merge = merge)

    CommittedTextField(stringResource(R.string.property_name), title.name, editor.generation to title.id, {
        set("name", it, merge = "title-name-${title.id}")
    })
}

/** What the analysis says of the video of the title, how to choose another one, and how to read
 * it again; of a slideshow, what it shows, and how to put a video in its place. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun TitleVideoRow(editor: EditorContext, title: TitleState) {
    Text(title.status, style = MaterialTheme.typography.bodySmall)
    for (line in title.details) Text(line, style = MaterialTheme.typography.bodySmall)
    if (title.slideshow) {
        ReplaceSlideshow(editor, title)
        return
    }
    // The two buttons wrap: the inspector of a tablet is too narrow for both in some languages.
    FlowRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        OutlinedButton(onClick = { editor.choose(Purpose.TitleVideo(title.id)) }) {
            Text(stringResource(R.string.title_choose_video))
        }
        // Choosing a video makes the tracks again; reading this one again keeps the choices.
        TextButton(onClick = { editor.model.analyzeAgain(title.id) }, enabled = title.path != null) {
            Text(stringResource(R.string.title_analyze_again))
        }
    }
}

/** A slideshow is made and changed on the computer. A video can take its place here, once
 * confirmed: the photos would go with it. */
@Composable
private fun ReplaceSlideshow(editor: EditorContext, title: TitleState) {
    var asked by rememberSaveable(title.id) { mutableStateOf(false) }
    Text(stringResource(R.string.title_slideshow_hint), style = MaterialTheme.typography.bodySmall)
    OutlinedButton(onClick = { asked = true }) { Text(stringResource(R.string.title_replace_slideshow)) }
    if (!asked) return
    AlertDialog(
        onDismissRequest = { asked = false },
        title = { Text(stringResource(R.string.slideshow_replace_title)) },
        text = { Text(stringResource(R.string.slideshow_replace_text, title.name)) },
        confirmButton = {
            TextButton(onClick = {
                asked = false
                editor.choose(Purpose.TitleVideo(title.id))
            }) {
                Text(stringResource(R.string.title_choose_video))
            }
        },
        dismissButton = { TextButton(onClick = { asked = false }) { Text(stringResource(R.string.videos_cancel)) } },
    )
}

/** How the video of the title is encoded, and whether its fields are woven again. */
@Composable
internal fun TitleEncodingFields(editor: EditorContext, title: TitleState) {
    fun set(field: String, value: String, merge: String = "") =
        editor.model.edit("set_title", "title_id" to title.id, "field" to field, "value" to value, merge = merge)

    ChoiceField(
        stringResource(R.string.title_encoding),
        editor.choices.list("encodings"),
        title.encoding,
        { set("encoding", it) },
    )
    ChoiceField(
        stringResource(R.string.title_deinterlace),
        editor.choices.list("deinterlaces"),
        title.deinterlace,
        { set("deinterlace", it) },
    )
}

/** The menu that the Pop-up key of the remote shows over the title: made, opened, made again or
 * removed; `titled`: with its heading (the tablet puts its own above); `shown`: among the
 * properties of that menu, which is then on the screen already. */
@Composable
internal fun PopupMenu(editor: EditorContext, title: TitleState, titled: Boolean = true, shown: Boolean = false) {
    val model = editor.model
    val popup = title.popup
    val focus = LocalFocusManager.current
    val home = LocalKeyboardHome.current
    // Leaves the field that has the keyboard: the phone goes to another tab, and the shortcuts of the tablet
    // work only while its window has the keyboard.
    val leaveField = { if (home != null) home() else focus.clearFocus() }
    val create = {
        leaveField()
        model.createPopup(title.id, editor.showMenu)
    }

    if (titled) SectionTitle(stringResource(R.string.title_popup))
    Text(stringResource(R.string.title_popup_hint), style = MaterialTheme.typography.bodySmall)
    if (popup == null) {
        OutlinedButton(onClick = create) { Text(stringResource(R.string.title_popup_create)) }
        return
    }
    Text(stringResource(R.string.title_popup_again_hint), style = MaterialTheme.typography.bodySmall)
    Column { // not a row: three such names are wider than a phone and than the inspector
        if (!shown) {
            OutlinedButton(onClick = {
                leaveField()
                model.selectMenu(popup.id)
                editor.showMenu()
            }) {
                Text(stringResource(R.string.title_popup_edit))
            }
        }
        TextButton(onClick = create) { Text(stringResource(R.string.title_popup_again)) }
        TextButton(onClick = { model.edit("remove_popup", "title_id" to title.id) }) {
            Text(stringResource(R.string.title_popup_remove), color = MaterialTheme.colorScheme.error)
        }
    }
}

/** The title moved up or down the list of the disc, or deleted. */
@Composable
internal fun TitleActions(editor: EditorContext, title: TitleState) {
    val model = editor.model
    ButtonRow {
        TextButton(onClick = { model.edit("move_title", "title_id" to title.id, "delta" to -1) }) {
            Text("↑ " + stringResource(R.string.editor_move_up))
        }
        TextButton(onClick = { model.edit("move_title", "title_id" to title.id, "delta" to 1) }) {
            Text("↓ " + stringResource(R.string.editor_move_down))
        }
        TextButton(
            onClick = { model.edit("delete_title", "title_id" to title.id) },
            enabled = editor.project.titles.isNotEmpty(),
        ) {
            Text(stringResource(R.string.title_delete), color = MaterialTheme.colorScheme.error)
        }
    }
}

/** What follows the title: a menu, another title, or nothing (as the desktop offers it). */
@Composable
internal fun EndAction(editor: EditorContext, title: TitleState) {
    val project = editor.project
    val options = mutableListOf(Choice("menu:", stringResource(R.string.end_main_menu)))
    for (menu in project.menus) options += Choice("menu:${menu.id}", stringResource(R.string.end_menu, menu.name))
    for (other in project.titles) {
        if (other.id != title.id) options += Choice("title:${other.id}", stringResource(R.string.end_title, other.name))
    }
    options += Choice("none", stringResource(R.string.end_stop))
    val current = title.endAction
    val selected = when (current.kind) {
        "jump_menu" -> "menu:${current.menuId.orEmpty()}"
        "jump_title" -> "title:${current.titleId.orEmpty()}"
        "none" -> "none"
        else -> current.kind
    }
    // An action that this list does not make (from another editor) is shown by its kind.
    if (options.none { it.key == selected }) {
        val name = editor.choices.list("action_kinds").firstOrNull { it.key == current.kind }?.name
        options += Choice(selected, name ?: current.kind)
    }
    ChoiceField(stringResource(R.string.title_end), options, selected, { key ->
        val action = when {
            key.startsWith("menu:") -> ActionState("jump_menu", menuId = key.removePrefix("menu:").ifEmpty { null })
            key.startsWith("title:") -> ActionState("jump_title", titleId = key.removePrefix("title:"))
            else -> ActionState("none")
        }
        editor.model.edit("set_end_action", "title_id" to title.id, "action" to action.toMap())
    })
}

/** The chapters of the title; `titled`: with its heading (the tablet puts its own above). */
@Composable
internal fun Chapters(editor: EditorContext, title: TitleState, titled: Boolean = true) {
    val model = editor.model
    var edited by remember { mutableStateOf<Int?>(null) }
    var minutes by rememberSaveable { mutableIntStateOf(5) }
    if (titled) SectionTitle(stringResource(R.string.title_chapters, title.chapters.size))
    title.chapters.forEachIndexed { index, chapter ->
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                "${index + 1}.  ${chapter.time}  ${chapter.name}",
                modifier = Modifier.weight(1f).clickable { edited = index },
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            SymbolButton("✎", stringResource(R.string.chapter_edit)) { edited = index }
            if (!title.slideshow) {
                SymbolButton("✕", stringResource(R.string.editor_delete)) {
                    model.edit("delete_chapter", "title_id" to title.id, "index" to index)
                }
            }
        }
    }
    if (title.slideshow) {
        Text(stringResource(R.string.slideshow_chapters_hint), style = MaterialTheme.typography.bodySmall)
    } else {
        ButtonRow {
            TextButton(onClick = { model.edit("add_chapter", "title_id" to title.id) }) {
                Text(stringResource(R.string.chapter_add))
            }
            if (title.sourceChapters > 0) {
                TextButton(onClick = { model.edit("import_chapters", "title_id" to title.id) }) {
                    Text(stringResource(R.string.chapter_import, title.sourceChapters))
                }
            }
        }
        // a row of its own: with the two others it would be wider than the screen of a phone
        ButtonRow {
            TextButton(onClick = { editor.choose(Purpose.ChapterFile(title.id)) }) {
                Text(stringResource(R.string.chapter_file))
            }
        }
        val minutesField: @Composable () -> Unit = {
            NumberField(stringResource(R.string.chapter_minutes), minutes, 1..120, title.id, { minutes = it })
        }
        val autoButton: @Composable () -> Unit = {
            TextButton(onClick = {
                model.edit("auto_chapters", "title_id" to title.id, "minutes" to minutes)
            }) {
                Text(stringResource(R.string.chapter_auto))
            }
        }
        if (LocalTablet.current) {
            // The inspector is narrow: the field keeps its width, and the button goes under it.
            Column {
                minutesField()
                autoButton()
            }
        } else {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Column(Modifier.weight(1f)) { minutesField() }
                autoButton()
            }
        }
    }
    // The chapter menu: its pages are generated once, then brought up to date with the chapters.
    val menuReady = title.chapterMenuReason.isEmpty()
    ButtonRow {
        if (title.chapterMenuPages > 0) {
            TextButton(onClick = { model.edit("update_chapter_menu", "title_id" to title.id) }, enabled = menuReady) {
                Text(stringResource(R.string.chapter_menu_update))
            }
        } else {
            TextButton(onClick = { model.edit("generate_chapter_menu", "title_id" to title.id) }, enabled = menuReady) {
                Text(stringResource(R.string.chapter_menu_generate))
            }
        }
    }
    val menuHint = stringResource(
        if (title.chapterMenuPages > 0) R.string.chapter_menu_update_hint else R.string.chapter_menu_generate_hint,
    )
    Text(title.chapterMenuReason.ifEmpty { menuHint }, style = MaterialTheme.typography.bodySmall)
    val index = edited
    if (index != null) {
        val chapter = title.chapters.getOrNull(index)
        if (chapter == null) {
            edited = null
        } else {
            ChapterDialog(chapter, timed = !title.slideshow, dismiss = { edited = null }) { time, name ->
                edited = null
                model.edit(
                    "edit_chapter",
                    "title_id" to title.id,
                    "index" to index,
                    "time" to time,
                    "name" to name,
                )
            }
        }
    }
}

/** The time (empty when it cannot change: `timed` false, a slideshow) and the name of a chapter. */
@Composable
private fun ChapterDialog(chapter: ChapterState, timed: Boolean, dismiss: () -> Unit, apply: (String, String) -> Unit) {
    var time by remember { mutableStateOf(chapter.time) }
    var name by remember { mutableStateOf(chapter.name) }
    AlertDialog(
        onDismissRequest = dismiss,
        title = { Text(stringResource(R.string.chapter_edit)) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                if (timed) {
                    OutlinedTextField(
                        value = time,
                        onValueChange = { time = it },
                        label = { Text(stringResource(R.string.chapter_time)) },
                        singleLine = true,
                    )
                }
                OutlinedTextField(
                    value = name,
                    onValueChange = { name = it },
                    label = { Text(stringResource(R.string.property_name)) },
                    singleLine = true,
                )
            }
        },
        confirmButton = {
            TextButton(onClick = { apply(if (timed) time.trim() else "", name) }) { Text(stringResource(R.string.editor_ok)) }
        },
        dismissButton = { TextButton(onClick = dismiss) { Text(stringResource(R.string.videos_cancel)) } },
    )
}

/** The audio tracks of the title; `titled`: with its heading. */
@Composable
internal fun Audio(editor: EditorContext, title: TitleState, titled: Boolean = true) {
    val model = editor.model
    if (titled) SectionTitle(stringResource(R.string.title_audio))
    if (title.audio.isEmpty()) Text(stringResource(R.string.title_no_audio), style = MaterialTheme.typography.bodySmall)
    title.audio.forEachIndexed { position, track ->
        Row(verticalAlignment = Alignment.CenterVertically) {
            Checkbox(checked = track.enabled, onCheckedChange = {
                model.edit("set_audio", "title_id" to title.id, "stream_index" to track.streamIndex, "enabled" to it)
            })
            Column(Modifier.weight(1f)) {
                Text(
                    listOfNotNull(
                        track.number?.let { stringResource(R.string.track_number, it) },
                        track.label.ifEmpty { null },
                    ).joinToString(" — ").ifEmpty { "—" },
                )
                LanguageField(editor, track.language) {
                    model.edit("set_audio", "title_id" to title.id, "stream_index" to track.streamIndex, "language" to it)
                }
                ChoiceField(
                    stringResource(R.string.track_sound),
                    editor.choices.list("audio_modes"),
                    track.mode,
                    { model.edit("set_audio", "title_id" to title.id, "stream_index" to track.streamIndex, "audio_mode" to it) },
                    enabled = track.enabled,
                )
                if (track.becomes.isNotEmpty()) {
                    Text(stringResource(R.string.track_sound_on_disc, track.becomes), style = MaterialTheme.typography.bodySmall)
                }
                if (track.why.isNotEmpty()) {
                    Text(track.why, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                }
                if (track.mode == "keep") {
                    Text(stringResource(R.string.track_sound_experimental), style = MaterialTheme.typography.bodySmall)
                }
            }
            SymbolButton("↑", stringResource(R.string.editor_move_up), enabled = position > 0) {
                model.edit("move_audio", "title_id" to title.id, "stream_index" to track.streamIndex, "delta" to -1)
            }
            SymbolButton("↓", stringResource(R.string.editor_move_down), enabled = position < title.audio.size - 1) {
                model.edit("move_audio", "title_id" to title.id, "stream_index" to track.streamIndex, "delta" to 1)
            }
        }
    }
}

/** The subtitle tracks of the title; `titled`: with its heading. */
@Composable
internal fun Subtitles(editor: EditorContext, title: TitleState, titled: Boolean = true) {
    val model = editor.model
    if (titled) SectionTitle(stringResource(R.string.title_subtitles))
    title.subtitles.forEachIndexed { position, track ->
        // The settings of a track take the whole width, under the row of its checkbox, its name and its
        // buttons: beside them they had what the buttons leave (62 to 176 dp on a phone), too little for a
        // list or for a number with its two buttons.
        Column(Modifier.fillMaxWidth()) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Checkbox(checked = track.enabled, onCheckedChange = {
                    model.edit("set_subtitle", "title_id" to title.id, "position" to position, "enabled" to it)
                })
                Text(
                    listOfNotNull(
                        track.number?.let { stringResource(R.string.track_number, it) },
                        track.label.ifEmpty { null },
                    ).joinToString(" — ").ifEmpty { "—" },
                    Modifier.weight(1f),
                )
                SymbolButton("↑", stringResource(R.string.editor_move_up), enabled = position > 0) {
                    model.edit("move_subtitle", "title_id" to title.id, "position" to position, "delta" to -1)
                }
                SymbolButton("↓", stringResource(R.string.editor_move_down), enabled = position < title.subtitles.size - 1) {
                    model.edit("move_subtitle", "title_id" to title.id, "position" to position, "delta" to 1)
                }
                if (track.file) {
                    SymbolButton("✕", stringResource(R.string.editor_remove)) {
                        model.edit("remove_subtitle", "title_id" to title.id, "position" to position)
                    }
                }
            }
            Column(Modifier.padding(start = 16.dp)) {
                LanguageField(editor, track.language) {
                    model.edit("set_subtitle", "title_id" to title.id, "position" to position, "language" to it)
                }
                ChoiceField(
                    stringResource(R.string.subtitle_track_color),
                    editor.choices.list("subtitle_track_colors"),
                    track.color,
                    { model.edit("set_subtitle", "title_id" to title.id, "position" to position, "color" to it) },
                    enabled = track.enabled && track.drawn,
                )
                ChoiceField(
                    stringResource(R.string.subtitle_track_size),
                    editor.choices.list("subtitle_track_sizes"),
                    track.size,
                    { model.edit("set_subtitle", "title_id" to title.id, "position" to position, "size" to it) },
                    enabled = track.enabled && track.drawn,
                )
                if (track.enabled && !track.drawn) {
                    Text(stringResource(R.string.subtitle_track_not_drawn), style = MaterialTheme.typography.bodySmall)
                }
                NumberField(
                    stringResource(R.string.subtitle_track_offset),
                    track.offsetMs,
                    -MAX_SUBTITLE_OFFSET_MS..MAX_SUBTITLE_OFFSET_MS,
                    Triple(editor.generation, title.id, position),
                    {
                        model.edit(
                            "set_subtitle",
                            "title_id" to title.id,
                            "position" to position,
                            "offset_ms" to it,
                            merge = "subtitle-offset-${title.id}-$position",
                        )
                    },
                    enabled = track.enabled && track.onDisc,
                    step = SUBTITLE_OFFSET_STEP_MS,
                )
                Text(stringResource(R.string.subtitle_track_offset_hint), style = MaterialTheme.typography.bodySmall)
                SwitchRow(
                    stringResource(R.string.subtitle_track_forced),
                    track.forced,
                    { model.edit("set_subtitle", "title_id" to title.id, "position" to position, "forced" to it) },
                    enabled = track.enabled && track.forceable,
                )
                Text(stringResource(R.string.subtitle_track_forced_hint), style = MaterialTheme.typography.bodySmall)
                SwitchRow(
                    stringResource(R.string.subtitle_track_keep_styles),
                    track.keepStyles,
                    { model.edit("set_subtitle", "title_id" to title.id, "position" to position, "keep_styles" to it) },
                    enabled = track.enabled && track.styled,
                )
                Text(stringResource(R.string.subtitle_track_keep_styles_hint), style = MaterialTheme.typography.bodySmall)
            }
        }
    }
    val enabled = title.subtitles.withIndex().filter { it.value.enabled }
    if (enabled.isNotEmpty()) {
        val none = stringResource(R.string.subtitles_off)
        val choices = listOf(Choice("", none)) + enabled.map { (position, track) ->
            Choice(
                position.toString(),
                listOfNotNull(
                    track.number?.let { stringResource(R.string.track_number, it) },
                    languageName(editor, track.language),
                ).joinToString(" — "),
            )
        }
        val selected = title.subtitles.indexOfFirst { it.default && it.enabled }
        ChoiceField(
            stringResource(R.string.subtitles_at_start),
            choices,
            if (selected < 0) "" else selected.toString(),
            { model.edit("default_subtitle", "title_id" to title.id, "position" to it.toIntOrNull()) },
        )
    }
    TextButton(onClick = { editor.choose(Purpose.Subtitle(title.id)) }) {
        Text(stringResource(R.string.subtitles_add_file))
    }
}
