package fr.pprriieeuurr.bdstyler

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts.OpenDocument
import androidx.activity.result.contract.ActivityResultContracts.RequestMultiplePermissions
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp

/** The projects of the editor: open one, start one from a template, or take up unsaved changes. */
@Composable
fun ProjectsSection(model: EditorModel) {
    val choices by model.choices.collectAsState()
    val recoverable by model.recoverable.collectAsState()
    val tasks by model.busy.collectAsState()
    var creating by rememberSaveable { mutableStateOf(false) }
    val context = LocalContext.current
    val picker = rememberLauncherForActivityResult(OpenDocument()) { uri -> uri?.let(model::open) }
    // The files of a project are found where it says only if the application may read them.
    val askMedia = rememberLauncherForActivityResult(RequestMultiplePermissions()) {
        picker.launch(arrayOf("*/*"))
    }
    LaunchedEffect(Unit) { model.load() }
    NoticeDialog(model)

    Text(stringResource(R.string.projects_title), style = MaterialTheme.typography.titleLarge)
    Text(stringResource(R.string.projects_explanation))
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Button(
            onClick = {
                if (needsMediaPermissions(context)) {
                    askMedia.launch(mediaPermissions())
                } else {
                    picker.launch(arrayOf("*/*"))
                }
            },
            enabled = tasks == 0,
        ) {
            Text(stringResource(R.string.projects_open))
        }
        OutlinedButton(onClick = { creating = true }, enabled = tasks == 0) {
            Text(stringResource(R.string.projects_new))
        }
    }
    if (tasks > 0) LinearProgressIndicator(Modifier.fillMaxWidth())
    if (recoverable.isNotEmpty()) {
        Text(stringResource(R.string.projects_unsaved), style = MaterialTheme.typography.titleSmall)
        for (entry in recoverable) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(entry.name.ifBlank { stringResource(R.string.editor_unnamed) })
                    Text(entry.savedAt.replace('T', ' '), style = MaterialTheme.typography.bodySmall)
                }
                TextButton(onClick = { model.restore(entry.session) }, enabled = tasks == 0) {
                    Text(stringResource(R.string.projects_resume))
                }
                TextButton(onClick = { model.discardRecovery(entry.session) }, enabled = tasks == 0) {
                    Text(stringResource(R.string.editor_delete))
                }
            }
        }
    }
    if (creating) {
        NewProjectDialog(choices, dismiss = { creating = false }) {
            creating = false
            model.newProject(it)
        }
    }
}

@Composable
private fun NewProjectDialog(choices: Choices?, dismiss: () -> Unit, create: (String) -> Unit) {
    AlertDialog(
        onDismissRequest = dismiss,
        title = { Text(stringResource(R.string.projects_new_title)) },
        confirmButton = {},
        dismissButton = { TextButton(onClick = dismiss) { Text(stringResource(R.string.videos_cancel)) } },
        text = {
            if (choices == null) {
                CircularProgressIndicator()
            } else {
                Column(Modifier.verticalScroll(rememberScrollState())) {
                    for (template in choices.templates) {
                        Column(
                            Modifier
                                .fillMaxWidth()
                                .clickable { create(template.key) }
                                .padding(vertical = 8.dp),
                        ) {
                            Text(template.name, style = MaterialTheme.typography.titleMedium)
                            Text(template.description, style = MaterialTheme.typography.bodySmall)
                        }
                    }
                }
            }
        },
    )
}
