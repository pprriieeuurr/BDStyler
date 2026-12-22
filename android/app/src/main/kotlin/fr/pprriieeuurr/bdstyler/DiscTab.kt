package fr.pprriieeuurr.bdstyler

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.MutableState
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp

/** The disc: its settings and colors, what is wrong with the project, and its compilation.
 * `busy`: the sample disc is being compiled. */
@Composable
fun DiscTab(
    editor: EditorContext,
    busy: Boolean,
    draft: MutableState<Boolean> = rememberSaveable { mutableStateOf(false) },
    jump: (IssueState) -> Unit,
) {
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Missing(editor)
        Settings(editor)
        Colors(editor)
        Issues(editor, jump)
        HorizontalDivider(Modifier.padding(vertical = 8.dp))
        Compiling(editor, busy, draft)
    }
}

@Composable
private fun Settings(editor: EditorContext) {
    val model = editor.model
    val project = editor.project
    val disc = project.disc
    val sync = editor.generation
    fun set(field: String, value: String, merge: String = "") =
        model.edit("set_disc", "field" to field, "value" to value, merge = merge)

    CommittedTextField(stringResource(R.string.disc_project_name), project.name, sync, {
        model.edit("set_name", "name" to it, merge = "project-name")
    })
    CommittedTextField(stringResource(R.string.disc_volume_label), disc.volumeLabel, sync, {
        set("volume_label", it, merge = "volume-label")
    })
    val settings = listOf(
        Triple(R.string.disc_type, "disc_types", "disc_type" to disc.discType),
        Triple(R.string.disc_quality, "video_qualities", "video_quality" to disc.videoQuality),
        Triple(R.string.disc_video_format, "video_formats", "video_format" to disc.videoFormat),
        Triple(R.string.disc_rate, "frame_rates_${disc.videoFormat}", "frame_rate" to disc.frameRate),
        Triple(R.string.disc_subtitle_size, "subtitle_sizes", "subtitle_size" to disc.subtitleSize),
        Triple(R.string.disc_subtitle_color, "subtitle_colors", "subtitle_color" to disc.subtitleColor),
        Triple(R.string.disc_subtitle_outline, "subtitle_outlines", "subtitle_outline" to disc.subtitleOutline),
        Triple(R.string.disc_subtitle_margin, "subtitle_margins", "subtitle_margin" to disc.subtitleMargin),
        Triple(R.string.disc_subtitle_box, "subtitle_box_options", "subtitle_box" to disc.subtitleBox),
        Triple(R.string.disc_ac3_bit_rate, "ac3_bit_rates", "ac3_bit_rate" to disc.ac3BitRate),
        Triple(R.string.disc_normalize_loudness, "normalize_loudness_options", "normalize_loudness" to disc.normalizeLoudness),
    )
    for ((label, list, setting) in settings) {
        val (field, value) = setting
        ChoiceField(stringResource(label), editor.choices.list(list), value, { set(field, it) })
        when (field) {
            "subtitle_box" -> {
                Text(stringResource(R.string.disc_subtitle_box_hint), style = MaterialTheme.typography.bodySmall)
                if (disc.subtitleFont.isNotEmpty()) {
                    Text(stringResource(R.string.disc_subtitle_font_kept, disc.subtitleFont), style = MaterialTheme.typography.bodySmall)
                }
            }
            "normalize_loudness" -> Text(stringResource(R.string.disc_normalize_loudness_hint), style = MaterialTheme.typography.bodySmall)
        }
    }
    FirstPlay(editor)
}

/** What the disc plays when it starts: a menu or a title. */
@Composable
private fun FirstPlay(editor: EditorContext) {
    val project = editor.project
    val options = mutableListOf(Choice("menu:", stringResource(R.string.action_main_menu)))
    for (menu in project.menus) options += Choice("menu:${menu.id}", stringResource(R.string.end_menu, menu.name))
    for (title in project.titles) options += Choice("title:${title.id}", stringResource(R.string.end_title, title.name))
    val current = project.firstPlay
    val selected = when (current.kind) {
        "jump_menu" -> "menu:${current.menuId.orEmpty()}"
        "jump_title" -> "title:${current.titleId.orEmpty()}"
        else -> current.kind
    }
    if (options.none { it.key == selected }) {
        val name = editor.choices.list("action_kinds").firstOrNull { it.key == current.kind }?.name
        options += Choice(selected, name ?: current.kind)
    }
    ChoiceField(stringResource(R.string.disc_first_play), options, selected, { key ->
        val action = if (key.startsWith("title:")) {
            ActionState("jump_title", titleId = key.removePrefix("title:"))
        } else {
            ActionState("jump_menu", menuId = key.removePrefix("menu:").ifEmpty { null })
        }
        editor.model.edit("set_first_play", "action" to action.toMap())
    })
}

/** The colors of the menus, each replaced everywhere at once, and the variants of the template. */
@Composable
internal fun Colors(editor: EditorContext) {
    val project = editor.project
    var replaced by remember { mutableStateOf<String?>(null) }
    if (project.palette.isEmpty() && project.variants.isEmpty()) return
    SectionTitle(stringResource(R.string.disc_colors))
    if (project.palette.isNotEmpty()) {
        Text(stringResource(R.string.disc_colors_hint), style = MaterialTheme.typography.bodySmall)
        ButtonRow {
            for (used in project.palette) {
                Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.padding(4.dp)) {
                    Swatch(used.color) { replaced = used.color }
                    Text("×${used.count}", style = MaterialTheme.typography.labelSmall)
                }
            }
        }
    }
    if (project.variants.isNotEmpty()) {
        ButtonRow {
            for (variant in project.variants) {
                OutlinedButton(
                    onClick = { editor.model.edit("use_variant", "variant" to variant.key) },
                    enabled = !variant.current,
                ) {
                    Text((if (variant.current) "✓ " else "") + variant.name)
                }
            }
        }
    }
    val old = replaced
    if (old != null) {
        ColorDialog(old, project.palette, dismiss = { replaced = null }, withOpacity = false) { new ->
            replaced = null
            editor.model.edit("replace_color", "old" to old, "new" to new)
        }
    }
}

@Composable
private fun Issues(editor: EditorContext, jump: (IssueState) -> Unit) {
    val issues = editor.project.issues
    SectionTitle(stringResource(R.string.disc_problems))
    if (issues.isEmpty()) {
        Text("✓ " + stringResource(R.string.disc_no_problem))
        return
    }
    for (issue in issues) {
        val error = issue.severity == "error"
        Text(
            (if (error) "✗ " else "⚠ ") + issue.message,
            color = if (error) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurface,
            modifier = Modifier.fillMaxWidth().clickable { jump(issue) }.padding(vertical = 4.dp),
        )
    }
}

/** The files that the project needs and that the phone does not have where it says. */
@Composable
private fun Missing(editor: EditorContext) {
    val missing = editor.project.missing
    if (missing.isEmpty()) return
    SectionTitle(stringResource(R.string.editor_missing_title))
    Text(stringResource(R.string.editor_missing_hint), style = MaterialTheme.typography.bodySmall)
    Button(onClick = editor.findFiles) { Text(stringResource(R.string.editor_find_files)) }
    for (file in missing) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(file.name)
                Text(
                    stringResource(R.string.editor_used_by, file.usedBy.joinToString()),
                    style = MaterialTheme.typography.bodySmall,
                )
                Text(file.written, style = MaterialTheme.typography.labelSmall)
            }
            OutlinedButton(onClick = { editor.choose(Purpose.Relink(file.path, file.kind)) }) {
                Text(stringResource(R.string.editor_choose))
            }
        }
    }
    HorizontalDivider(Modifier.padding(vertical = 8.dp))
}

@Composable
private fun Compiling(editor: EditorContext, busy: Boolean, draft: MutableState<Boolean>) {
    val model = editor.model
    val compilation by Compilation.state.collectAsState()
    val check by model.check.collectAsState()
    val tasks by model.busy.collectAsState()
    val compiling = compilation is Compilation.Running

    SwitchRow(stringResource(R.string.disc_draft), draft.value, { draft.value = it })
    ButtonRow {
        OutlinedButton(onClick = model::checkProject, enabled = tasks == 0) {
            Text(stringResource(R.string.disc_check))
        }
        Button(onClick = { editor.compile(draft.value) }, enabled = !busy && !compiling && tasks == 0) {
            Text(stringResource(R.string.disc_compile))
        }
    }
    check?.let { CheckResult(it) }
    CompilationView(compilation, model::stopCompilation)
}

@Composable
private fun CheckResult(check: CheckState) {
    if (check.errors.isEmpty()) Text("✓ " + stringResource(R.string.disc_ready))
    for (error in check.errors) ErrorText("✗ $error")
    for (warning in check.warnings) Text("⚠ $warning", style = MaterialTheme.typography.bodySmall)
    if (check.sizeBound != null) {
        Text(stringResource(R.string.disc_size, gigabytes(check.sizeBound)))
    }
    if (check.free != null && check.needed != null && check.free < check.needed) {
        ErrorText("⚠ " + stringResource(R.string.disc_room, gigabytes(check.free), gigabytes(check.needed)))
    }
}
