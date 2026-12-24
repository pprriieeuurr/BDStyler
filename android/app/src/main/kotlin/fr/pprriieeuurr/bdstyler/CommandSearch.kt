package fr.pprriieeuurr.bdstyler

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.input.key.type
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Popup
import androidx.compose.ui.window.PopupProperties
import java.text.Normalizer
import java.util.Locale

/** At most this many commands are offered under the field. */
private const val MAX_RESULTS = 12

/**
 * A thing that the window can do, as the search for a command offers it (`gui/shell/commands.py`):
 * its name, the group it belongs to (what the search also reads), its icon (a name of
 * `Glyphs.kt`), whether it can be done now, and what it does.
 */
class Command(
    val label: String,
    val group: String,
    val icon: String,
    val enabled: Boolean,
    val run: () -> Unit,
)

/** The text without accents or capitals, to compare what is typed with what the commands are named. */
internal fun folded(text: String): String =
    Normalizer.normalize(text, Normalizer.Form.NFKD).replace(Regex("\\p{M}+"), "").lowercase(Locale.ROOT)
        // the Polish ł has no decomposition: without this, "plyta" would not find "płyta"
        .replace('ł', 'l')

/**
 * The commands that `query` asks for, the best first: every word of the query is in the name or the
 * group; the names that begin with the first word come before the others, and the commands that
 * cannot be done now after those that can. Nothing typed: the first commands.
 */
internal fun searchCommands(commands: List<Command>, query: String): List<Command> {
    val words = folded(query).split(' ').filter { it.isNotEmpty() }
    if (words.isEmpty()) return commands.filter { it.enabled }.take(MAX_RESULTS)
    val found = commands.mapNotNull { command ->
        val name = folded(command.label)
        val group = folded(command.group)
        if (words.any { it !in name && it !in group }) return@mapNotNull null
        val rank = when {
            name.startsWith(words.first()) -> 0
            words.all { it in name } -> 1
            else -> 2
        }
        rank to command
    }
    return found
        .sortedWith(compareBy<Pair<Int, Command>>({ !it.second.enabled }, { it.first }))
        .map { it.second }
        .take(MAX_RESULTS)
}

/**
 * The field of the title bar that finds a command (Alt+Q): what is typed narrows the list that
 * drops under it, Enter does the first command. `done` is called when the search is over, to give
 * the keyboard back to the window; `active` says whether the field has the keyboard (the list is
 * then open). Back, Escape, the cross and a touch elsewhere in the window (`TabletEditor`) end it.
 */
@Composable
internal fun CommandField(
    commands: List<Command>,
    requester: FocusRequester,
    done: () -> Unit,
    active: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
) {
    val bd = LocalBd.current
    val density = LocalDensity.current
    var query by rememberSaveable { mutableStateOf("") }
    var focused by remember { mutableStateOf(false) }
    var width by remember { mutableIntStateOf(0) }
    val results = remember(commands, query) { searchCommands(commands, query) }
    val shape = RoundedCornerShape(10.dp)

    fun finish() {
        query = ""
        done()
    }

    // Back ends the search before it closes the project.
    BackHandler(enabled = focused) { finish() }

    fun runCommand(command: Command) {
        finish()
        command.run()
    }

    Box(modifier.onSizeChanged { width = it.width }) {
        Row(
            Modifier
                .fillMaxWidth()
                .height(40.dp)
                .clip(shape)
                .background(bd.field)
                .border(1.dp, if (focused) bd.accent else bd.fieldBorder, shape)
                .padding(horizontal = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            GlyphIcon("search", tint = bd.muted, size = 18.dp)
            BasicTextField(
                value = query,
                onValueChange = { query = it },
                singleLine = true,
                textStyle = TextStyle(color = bd.text, fontSize = 14.sp),
                cursorBrush = SolidColor(bd.accent),
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Go),
                keyboardActions = KeyboardActions(onGo = { results.firstOrNull { it.enabled }?.let(::runCommand) }),
                modifier = Modifier
                    .weight(1f)
                    .focusRequester(requester)
                    .onFocusChanged {
                        focused = it.isFocused
                        active(it.isFocused)
                    }
                    .onPreviewKeyEvent { event ->
                        val escape = event.type == KeyEventType.KeyDown && event.key == Key.Escape
                        if (escape) finish()
                        escape
                    },
                decorationBox = { field ->
                    Box(contentAlignment = Alignment.CenterStart) {
                        if (query.isEmpty()) {
                            Text(
                                stringResource(R.string.command_search),
                                color = bd.faint,
                                fontSize = 14.sp,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                            )
                        }
                        field()
                    }
                },
            )
            if (focused) {
                Box(
                    Modifier.size(32.dp).clip(CircleShape).clickable(role = Role.Button) { finish() },
                    contentAlignment = Alignment.Center,
                ) {
                    GlyphIcon(
                        "close",
                        tint = bd.muted,
                        size = 16.dp,
                        description = stringResource(R.string.command_close),
                    )
                }
            }
        }
        if (focused) {
            // The list does not take the keyboard from the field: it is a window of its own that
            // cannot be focused, so the text goes on being typed while it is open.
            Popup(
                alignment = Alignment.TopStart,
                offset = IntOffset(0, with(density) { 44.dp.roundToPx() }),
                properties = PopupProperties(focusable = false),
            ) {
                val listShape = RoundedCornerShape(10.dp)
                Column(
                    Modifier
                        .width(with(density) { width.toDp() })
                        .heightIn(max = 440.dp)
                        .shadow(8.dp, listShape)
                        .clip(listShape)
                        .background(bd.toolbar)
                        .border(1.dp, bd.fieldBorder, listShape)
                        .verticalScroll(rememberScrollState())
                        .padding(vertical = 4.dp),
                ) {
                    if (results.isEmpty()) {
                        Text(
                            stringResource(R.string.command_none),
                            color = bd.muted,
                            modifier = Modifier.padding(12.dp),
                        )
                    }
                    for (command in results) CommandRow(command) { runCommand(command) }
                }
            }
        }
    }
}

@Composable
private fun CommandRow(command: Command, click: () -> Unit) {
    val bd = LocalBd.current
    val color = if (command.enabled) bd.text else bd.disabled
    Row(
        Modifier
            .fillMaxWidth()
            .clickable(enabled = command.enabled, onClick = click)
            .padding(horizontal = 12.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        GlyphIcon(command.icon, tint = if (command.enabled) bd.textSoft else bd.disabled, size = 20.dp)
        Text(command.label, color = color, modifier = Modifier.weight(1f), maxLines = 1, overflow = TextOverflow.Ellipsis)
        Text(command.group, color = bd.subtle, fontSize = 12.sp, maxLines = 1)
    }
}
