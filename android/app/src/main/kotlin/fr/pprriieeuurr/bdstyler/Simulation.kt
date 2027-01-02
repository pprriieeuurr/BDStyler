package fr.pprriieeuurr.bdstyler

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.focusable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.KeyEvent
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.onKeyEvent
import androidx.compose.ui.input.key.type
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import kotlin.math.max

/**
 * The disc of the project tried with the remote control, over the editor: what the player shows (a
 * menu, whose buttons a touch presses, a film or the stop) and the keys of the remote, on the
 * screen and on a keyboard. Nothing of the project can be changed here.
 */
@Composable
internal fun SimulationScreen(editor: EditorContext, played: SimulationState) {
    val model = editor.model
    val keyboard = remember { FocusRequester() }
    BackHandler { model.stopSimulation() }
    LaunchedEffect(Unit) { keyboard.requestFocus() }
    Column(
        Modifier
            .fillMaxSize()
            .safeDrawingPadding()
            .onKeyEvent { remoteKey(it, model) }
            .focusRequester(keyboard)
            .focusable(),
    ) {
        Row(Modifier.padding(start = 16.dp, end = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(
                stringResource(R.string.simulation_title),
                style = MaterialTheme.typography.titleMedium,
                modifier = Modifier.weight(1f),
            )
            TextButton(onClick = { model.stopSimulation() }) { Text(stringResource(R.string.simulation_stop)) }
        }
        if (played.problem.isNotEmpty()) {
            Text(
                played.problem,
                color = MaterialTheme.colorScheme.error,
                style = MaterialTheme.typography.bodyMedium,
                modifier = Modifier.padding(horizontal = 16.dp),
            )
        }
        BoxWithConstraints(Modifier.weight(1f).fillMaxWidth()) {
            // The remote stands beside the screen where there is more width than height.
            if (maxWidth > maxHeight) {
                Row(Modifier.fillMaxSize().padding(8.dp), horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                    Column(
                        Modifier.weight(1f).verticalScroll(rememberScrollState()),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        PlayerScreen(editor, played)
                    }
                    Column(Modifier.width(240.dp).verticalScroll(rememberScrollState())) { Remote(model, played) }
                }
            } else {
                Column(
                    Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(8.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    PlayerScreen(editor, played)
                    Remote(model, played)
                }
            }
        }
    }
}

/** The screen of the player: the menu as the disc shows it, or the film or the stop in words. */
@Composable
private fun PlayerScreen(editor: EditorContext, played: SimulationState) {
    val pictures by editor.model.pictures.collectAsState()
    val menu = editor.project.menu(played.menuId)
    if (menu != null) {
        MenuCanvas(
            editor.model,
            menu,
            emptyList(),
            pictures,
            Modifier.fillMaxWidth().aspectRatio(menu.width.toFloat() / menu.height),
            film = editor.project.popupOwner(menu.id),
            onPress = { editor.model.press(it) },
        )
        // The film that a pop-up menu is over, in words.
        for (line in played.lines) Text(line, style = MaterialTheme.typography.bodySmall)
    } else {
        FilmScreen(played)
    }
    Text(played.message, style = MaterialTheme.typography.bodyMedium)
}

/** A film playing, at its chapter, or the stop: the lines of the player, on a dark screen. */
@Composable
private fun FilmScreen(played: SimulationState) {
    Column(
        Modifier
            .fillMaxWidth()
            .aspectRatio(16f / 9f)
            .background(Color(0xFF101014))
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterVertically),
    ) {
        played.lines.firstOrNull()?.let {
            Text(it, color = Color.White, style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center)
        }
        for ((index, line) in played.lines.drop(1).withIndex()) {
            Text(line, color = Color.LightGray, style = MaterialTheme.typography.bodyMedium, textAlign = TextAlign.Center)
            // The timeline comes under the line that names the chapter.
            if (index == 0 && played.chapters.isNotEmpty()) ChapterBar(played.chapters, played.chapter)
        }
    }
}

/** The chapters of the film on its timeline, the one playing in the color of the application. */
@Composable
private fun ChapterBar(chapters: List<Pair<Float, Float>>, chapter: Int) {
    val playing = MaterialTheme.colorScheme.primary
    Canvas(Modifier.fillMaxWidth().height(8.dp)) {
        val gap = 2.dp.toPx()
        chapters.forEachIndexed { index, (start, end) ->
            drawRect(
                if (index == chapter - 1) playing else Color.Gray,
                Offset(start * size.width + gap / 2, 0f),
                Size(max(0f, (end - start) * size.width - gap), size.height),
            )
        }
    }
}

/** The keys of the remote; those of a film are offered while one plays, and "end" in a menu that ends. */
@Composable
private fun Remote(model: EditorModel, played: SimulationState) {
    val film = played.screen == "movie"
    val menu = played.menuId != null
    Column(
        Modifier.fillMaxWidth(),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedButton(onClick = { model.remote("top_menu") }) {
                Text(stringResource(R.string.remote_top_menu))
            }
            OutlinedButton(onClick = { model.remote("popup") }, enabled = film) {
                Text(stringResource(R.string.remote_popup))
            }
        }
        ArrowKey("▲", stringResource(R.string.remote_up), menu) { model.remote("up") }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            ArrowKey("◀", stringResource(R.string.remote_left), menu) { model.remote("left") }
            Button(
                onClick = { model.ok() },
                enabled = played.focus != null,
                shape = CircleShape,
                modifier = Modifier.size(64.dp),
            ) {
                Text(stringResource(R.string.remote_ok))
            }
            ArrowKey("▶", stringResource(R.string.remote_right), menu) { model.remote("right") }
        }
        ArrowKey("▼", stringResource(R.string.remote_down), menu) { model.remote("down") }
        OutlinedButton(onClick = { model.remote("previous_chapter") }, enabled = film) {
            Text(stringResource(R.string.remote_previous_chapter))
        }
        OutlinedButton(onClick = { model.remote("next_chapter") }, enabled = film) {
            Text(stringResource(R.string.remote_next_chapter))
        }
        OutlinedButton(onClick = { model.remote("end") }, enabled = film || played.menuEnds) {
            Text(stringResource(if (played.menuEnds) R.string.remote_end_menu else R.string.remote_end))
        }
    }
}

@Composable
private fun ArrowKey(symbol: String, description: String, enabled: Boolean, click: () -> Unit) {
    FilledTonalButton(
        onClick = click,
        enabled = enabled,
        shape = CircleShape,
        modifier = Modifier.size(64.dp).semantics { contentDescription = description },
    ) {
        Text(symbol)
    }
}

/**
 * The keys of a keyboard that stand for those of the remote, as in the simulation on the computer,
 * and the OK key of a TV remote. A button of the screen that has the keyboard keeps its own keys.
 */
private fun remoteKey(event: KeyEvent, model: EditorModel): Boolean {
    if (event.type != KeyEventType.KeyDown) return false
    when (event.key) {
        Key.DirectionUp -> model.remote("up")
        Key.DirectionDown -> model.remote("down")
        Key.DirectionLeft -> model.remote("left")
        Key.DirectionRight -> model.remote("right")
        Key.Enter, Key.NumPadEnter, Key.DirectionCenter, Key.Spacebar -> model.ok()
        Key.MoveHome -> model.remote("top_menu")
        Key.PageUp -> model.remote("previous_chapter")
        Key.PageDown -> model.remote("next_chapter")
        Key.MoveEnd -> model.remote("end")
        Key.P -> model.remote("popup")
        Key.Escape, Key.F5 -> model.stopSimulation()
        else -> return false
    }
    return true
}
