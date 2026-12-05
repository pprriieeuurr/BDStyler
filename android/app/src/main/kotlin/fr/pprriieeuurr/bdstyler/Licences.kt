package fr.pprriieeuurr.bdstyler

import android.content.res.AssetManager
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/** The licenses in the assets: those that tools/android_licences.py writes, with their inventory,
 * and those of ffmpeg and x264, from android/ffmpeg/build.sh. */
private const val LICENCES = "licences"
private const val FFMPEG = "ffmpeg"
private const val INVENTORY = "$LICENCES/README.txt"

/** The license files, by their paths in the assets: the inventory, then the others in the order
 * of their paths. Empty in a build without them. */
fun licenceFiles(assets: AssetManager): List<String> {
    fun walk(path: String): List<String> {
        val children = assets.list(path).orEmpty()
        return if (children.isEmpty()) listOf(path) else children.sorted().flatMap { walk("$path/$it") }
    }
    val files = listOf(LICENCES, FFMPEG).filter { !assets.list(it).isNullOrEmpty() }.flatMap(::walk)
    return files.sortedBy { it != INVENTORY }
}

/** A path as the inventory writes it, from licences/: "BDStyler/LICENSE", "../ffmpeg/README.txt". */
private fun shown(path: String): String =
    if (path.startsWith("$LICENCES/")) path.removePrefix("$LICENCES/") else "../$path"

/** The licenses of what the application embeds: their files, then the one opened. The whole
 * screen. */
@Composable
fun LicencesScreen(close: () -> Unit) {
    val assets = LocalContext.current.assets
    val files by produceState<List<String>?>(null) {
        value = withContext(Dispatchers.IO) { licenceFiles(assets) }
    }
    var opened by rememberSaveable { mutableStateOf<String?>(null) }
    val back = { if (opened != null) opened = null else close() }
    BackHandler(onBack = back)
    Column(Modifier.fillMaxSize().safeDrawingPadding()) {
        Row(
            Modifier.fillMaxWidth().padding(16.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(
                opened?.let(::shown) ?: stringResource(R.string.licences_title),
                style = MaterialTheme.typography.titleLarge,
                modifier = Modifier.weight(1f),
            )
            TextButton(onClick = back) { Text(stringResource(R.string.licences_back)) }
        }
        val current = opened
        val list = files
        when {
            current != null -> LicenceText(assets, current)
            list == null -> Box(Modifier.fillMaxSize(), Alignment.Center) { CircularProgressIndicator() }
            list.isEmpty() -> Text(stringResource(R.string.licences_none), Modifier.padding(16.dp))
            else -> LazyColumn(Modifier.fillMaxSize()) {
                items(list) { path ->
                    Text(
                        shown(path),
                        Modifier
                            .fillMaxWidth()
                            .clickable { opened = path }
                            .padding(horizontal = 16.dp, vertical = 12.dp),
                    )
                }
            }
        }
    }
}

/** The text of a license file, which can be selected (to copy it). */
@Composable
private fun LicenceText(assets: AssetManager, path: String) {
    val text by produceState<Result<String>?>(null, path) {
        value = withContext(Dispatchers.IO) {
            runCatching { assets.open(path).bufferedReader().use { it.readText() } }
        }
    }
    val current = text
    when {
        current == null -> Box(Modifier.fillMaxSize(), Alignment.Center) { CircularProgressIndicator() }
        current.isFailure -> SelectionContainer {
            Column(Modifier.padding(16.dp)) { StackTrace(current.exceptionOrNull()!!) }
        }
        else -> SelectionContainer {
            Text(
                current.getOrThrow(),
                Modifier
                    .fillMaxSize()
                    .verticalScroll(rememberScrollState())
                    .padding(horizontal = 16.dp),
                fontFamily = FontFamily.Monospace,
                style = MaterialTheme.typography.bodySmall,
            )
        }
    }
}
