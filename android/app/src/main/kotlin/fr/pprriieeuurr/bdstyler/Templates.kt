package fr.pprriieeuurr.bdstyler

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp

/** The longest name and description of a template, as the core keeps them. */
private const val NAME_LENGTH = 100
private const val DESCRIPTION_LENGTH = 1000

/**
 * Makes a template of the project: its name and its description, then, where a template has the
 * name already, whether to replace it.
 */
@Composable
internal fun SaveTemplateDialog(model: EditorModel, draft: TemplateDraft) {
    val tasks by model.busy.collectAsState()
    val taken = draft.taken
    if (taken != null) {
        AlertDialog(
            onDismissRequest = model::dropTemplate,
            title = { Text(stringResource(R.string.template_save_title)) },
            text = { Text(stringResource(R.string.template_replace_question, taken)) },
            confirmButton = {
                TextButton(
                    onClick = { model.saveTemplate(draft.name, draft.description, replace = true) },
                    enabled = tasks == 0,
                ) {
                    Text(stringResource(R.string.template_replace))
                }
            },
            dismissButton = {
                TextButton(onClick = { model.editTemplate(draft.copy(taken = null)) }) {
                    Text(stringResource(R.string.videos_cancel))
                }
            },
        )
        return
    }
    var name by rememberSaveable(draft) { mutableStateOf(draft.name) }
    var description by rememberSaveable(draft) { mutableStateOf(draft.description) }
    AlertDialog(
        onDismissRequest = model::dropTemplate,
        title = { Text(stringResource(R.string.template_save_title)) },
        text = {
            NameFields(name, { name = it }, description, { description = it }) {
                Text(stringResource(R.string.template_save_note), style = MaterialTheme.typography.bodyMedium)
            }
        },
        confirmButton = {
            TextButton(
                onClick = { model.saveTemplate(name, description, replace = false) },
                enabled = tasks == 0 && name.isNotBlank(),
            ) {
                Text(stringResource(R.string.template_save))
            }
        },
        dismissButton = {
            TextButton(onClick = model::dropTemplate) { Text(stringResource(R.string.videos_cancel)) }
        },
    )
}

/** The name and the description of a template, below `note`. */
@Composable
private fun NameFields(
    name: String,
    typeName: (String) -> Unit,
    description: String,
    typeDescription: (String) -> Unit,
    note: @Composable () -> Unit = {},
) {
    Column(
        Modifier.verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        note()
        OutlinedTextField(
            name,
            { typeName(it.take(NAME_LENGTH)) },
            Modifier.fillMaxWidth(),
            label = { Text(stringResource(R.string.template_name)) },
            singleLine = true,
        )
        OutlinedTextField(
            description,
            { typeDescription(it.take(DESCRIPTION_LENGTH)) },
            Modifier.fillMaxWidth(),
            label = { Text(stringResource(R.string.template_description)) },
            minLines = 2,
        )
    }
}

/** The templates of the user, each with what can be done with it, and the one that imports. */
@Composable
internal fun OwnTemplates(
    templates: List<TemplateChoice>,
    create: (String) -> Unit,
    import: () -> Unit,
    export: (TemplateChoice) -> Unit,
    rename: (TemplateChoice) -> Unit,
    delete: (TemplateChoice) -> Unit,
) {
    if (templates.isNotEmpty()) {
        Text(stringResource(R.string.template_mine), style = MaterialTheme.typography.titleSmall)
    }
    for (template in templates) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            TemplateEntry(template, Modifier.weight(1f)) { create(template.key) }
            MenuButton("⋮") { close ->
                MenuEntry(stringResource(R.string.template_export), close) { export(template) }
                MenuEntry(stringResource(R.string.template_rename), close) { rename(template) }
                MenuEntry(stringResource(R.string.editor_delete), close) { delete(template) }
            }
        }
    }
    TextButton(onClick = import) { Text(stringResource(R.string.template_import)) }
}

/** A template offered for a new project: its name and its description. */
@Composable
internal fun TemplateEntry(template: TemplateChoice, modifier: Modifier = Modifier, click: () -> Unit) {
    Column(modifier.fillMaxWidth().clickable { click() }.padding(vertical = 8.dp)) {
        Text(template.name, style = MaterialTheme.typography.titleMedium)
        if (template.description.isNotBlank()) {
            Text(template.description, style = MaterialTheme.typography.bodySmall)
        }
    }
}

@Composable
internal fun RenameTemplateDialog(model: EditorModel, template: TemplateChoice, done: () -> Unit) {
    var name by rememberSaveable(template.key) { mutableStateOf(template.name) }
    var description by rememberSaveable(template.key) { mutableStateOf(template.description) }
    AlertDialog(
        onDismissRequest = done,
        title = { Text(stringResource(R.string.template_rename_title)) },
        text = { NameFields(name, { name = it }, description, { description = it }) },
        confirmButton = {
            // The dialog stays, with what was typed, where the core refuses the name.
            TextButton(
                onClick = { model.renameTemplate(template.key, name, description, done) },
                enabled = name.isNotBlank(),
            ) {
                Text(stringResource(R.string.template_rename_confirm))
            }
        },
        dismissButton = { TextButton(onClick = done) { Text(stringResource(R.string.videos_cancel)) } },
    )
}

@Composable
internal fun DeleteTemplateDialog(model: EditorModel, template: TemplateChoice, done: () -> Unit) {
    AlertDialog(
        onDismissRequest = done,
        title = { Text(stringResource(R.string.template_delete_title)) },
        text = { Text(stringResource(R.string.template_delete_question, template.name)) },
        confirmButton = {
            TextButton(
                onClick = {
                    model.deleteTemplate(template.key)
                    done()
                },
            ) {
                Text(stringResource(R.string.editor_delete))
            }
        },
        dismissButton = { TextButton(onClick = done) { Text(stringResource(R.string.videos_cancel)) } },
    )
}
