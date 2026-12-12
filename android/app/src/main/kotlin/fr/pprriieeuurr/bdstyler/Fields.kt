package fr.pprriieeuurr.bdstyler

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Slider
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import java.util.Locale
import kotlin.math.roundToInt

/** A color of a project, "#RRGGBBAA" (or "#RRGGBB"), as Compose draws it. */
fun projectColor(text: String): Color {
    val hex = text.removePrefix("#")
    val value = hex.toLongOrNull(16) ?: return Color.Black
    return when (hex.length) {
        6 -> Color(0xFF000000L or value)
        8 -> Color(((value and 0xFFL) shl 24) or (value shr 8))
        else -> Color.Black
    }
}

private fun channels(text: String): IntArray {
    val color = projectColor(text)
    return intArrayOf(
        (color.red * 255).roundToInt(),
        (color.green * 255).roundToInt(),
        (color.blue * 255).roundToInt(),
        (color.alpha * 255).roundToInt(),
    )
}

private fun hexColor(values: IntArray): String =
    String.format(Locale.ROOT, "#%02X%02X%02X%02X", values[0], values[1], values[2], values[3])

/** A text typed into the project as it is typed (`commit` at each change). While the field has
 * the focus, its text is its own; otherwise it follows `value`, as after an undo (`syncKey`). */
@Composable
fun CommittedTextField(
    label: String,
    value: String,
    syncKey: Any?,
    commit: (String) -> Unit,
    modifier: Modifier = Modifier,
    singleLine: Boolean = true,
) {
    var text by remember(syncKey) { mutableStateOf(value) }
    var focused by remember(syncKey) { mutableStateOf(false) }
    if (!focused && text != value) text = value
    OutlinedTextField(
        value = text,
        onValueChange = {
            text = it
            commit(it)
        },
        label = { Text(label) },
        singleLine = singleLine,
        modifier = modifier.fillMaxWidth().onFocusChanged { focused = it.isFocused },
    )
}

/** A text applied once it is finished (the "done" of the keyboard, or leaving the field), as a
 * time that is no time while it is typed. */
@Composable
fun FinishedTextField(label: String, value: String, syncKey: Any?, apply: (String) -> Unit) {
    var text by remember(syncKey, value) { mutableStateOf(value) }
    var focused by remember { mutableStateOf(false) }
    val focus = LocalFocusManager.current
    OutlinedTextField(
        value = text,
        onValueChange = { text = it },
        label = { Text(label) },
        singleLine = true,
        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
        keyboardActions = KeyboardActions(onDone = { focus.clearFocus() }),
        modifier = Modifier.fillMaxWidth().onFocusChanged {
            if (focused && !it.isFocused && text != value) apply(text)
            focused = it.isFocused
        },
    )
}

/** The keyboard on which a whole number of `range` is typed: that of the numbers, unless the
 * number may be negative. The keyboard of the numbers does not promise a minus sign (Compose has
 * none for signed numbers, and that of some makers shows no such key); the keyboard of the texts
 * always has one, and is asked without the corrections and the capitals of a text. */
private fun keyboardFor(range: IntRange): KeyboardOptions =
    if (range.first < 0) {
        KeyboardOptions(
            capitalization = KeyboardCapitalization.None,
            autoCorrectEnabled = false,
            keyboardType = KeyboardType.Text,
        )
    } else {
        KeyboardOptions(keyboardType = KeyboardType.Number)
    }

/** A whole number in `range`, typed or stepped; a text that is no such number changes nothing.
 * A step stops at the ends of the range or, with `wraps`, goes round them as an angle does (from
 * 359 on to 0); a number typed is judged by the range either way. */
@Composable
fun NumberField(
    label: String,
    value: Int,
    range: IntRange,
    syncKey: Any?,
    commit: (Int) -> Unit,
    enabled: Boolean = true,
    step: Int = 1,
    wraps: Boolean = false,
) {
    var text by remember(syncKey) { mutableStateOf(value.toString()) }
    var focused by remember(syncKey) { mutableStateOf(false) }
    if (!focused && text != value.toString()) text = value.toString()
    fun stepped(by: Int) {
        val next = if (wraps) {
            range.first + (value + by - range.first).mod(range.last - range.first + 1)
        } else {
            (value + by).coerceIn(range.first, range.last)
        }
        if (next != value) {
            text = next.toString()
            commit(next)
        }
    }
    Row(verticalAlignment = Alignment.CenterVertically) {
        OutlinedTextField(
            value = text,
            onValueChange = { typed ->
                text = typed
                typed.trim().toIntOrNull()?.takeIf { it in range }?.let(commit)
            },
            label = { Text(label) },
            singleLine = true,
            enabled = enabled,
            isError = text.trim().toIntOrNull()?.let { it !in range } ?: true,
            keyboardOptions = keyboardFor(range),
            modifier = Modifier.weight(1f).onFocusChanged { focused = it.isFocused },
        )
        SymbolButton("−", "$label −", enabled = enabled && (wraps || value > range.first)) { stepped(-step) }
        SymbolButton("+", "$label +", enabled = enabled && (wraps || value < range.last)) { stepped(step) }
    }
}

/** One value of a list, chosen from a menu. */
@Composable
fun ChoiceField(
    label: String,
    choices: List<Choice>,
    selected: String?,
    choose: (String) -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    var open by remember { mutableStateOf(false) }
    Column(modifier) {
        if (label.isNotEmpty()) Text(label, style = MaterialTheme.typography.labelMedium)
        Box {
            OutlinedButton(onClick = { open = true }, enabled = enabled) {
                Text(
                    (choices.firstOrNull { it.key == selected }?.name ?: selected.orEmpty()) + "  ▾",
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
            }
            DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
                for (choice in choices) {
                    DropdownMenuItem(
                        text = { Text((if (choice.key == selected) "✓ " else "") + choice.name) },
                        onClick = {
                            open = false
                            if (choice.key != selected) choose(choice.key)
                        },
                    )
                }
            }
        }
    }
}

/** A button of one symbol, with what it does for those who do not see it. */
@Composable
fun SymbolButton(symbol: String, description: String, enabled: Boolean = true, click: () -> Unit) {
    TextButton(
        onClick = click,
        enabled = enabled,
        modifier = Modifier.semantics { contentDescription = description },
    ) {
        Text(symbol, style = MaterialTheme.typography.titleLarge)
    }
}

/** A button that opens a menu of actions ("⋮": the others). */
@Composable
fun MenuButton(label: String, enabled: Boolean = true, content: @Composable (close: () -> Unit) -> Unit) {
    var open by remember { mutableStateOf(false) }
    Box {
        TextButton(onClick = { open = true }, enabled = enabled) {
            Text(if (label == "⋮") label else "$label ▾")
        }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) { content { open = false } }
    }
}

@Composable
fun MenuEntry(text: String, close: () -> Unit, enabled: Boolean = true, click: () -> Unit) {
    DropdownMenuItem(
        text = { Text(text) },
        enabled = enabled,
        onClick = {
            close()
            click()
        },
    )
}

/** Buttons side by side, scrolled sideways on a narrow screen. */
@Composable
fun ButtonRow(content: @Composable RowScope.() -> Unit) {
    Row(
        Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
        horizontalArrangement = Arrangement.spacedBy(4.dp),
        verticalAlignment = Alignment.CenterVertically,
        content = content,
    )
}

@Composable
fun SwitchRow(label: String, checked: Boolean, change: (Boolean) -> Unit, enabled: Boolean = true) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Switch(checked = checked, onCheckedChange = change, enabled = enabled)
        Text(label, Modifier.padding(start = 12.dp))
    }
}

@Composable
fun SectionTitle(text: String) {
    Text(text, style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 8.dp))
}

/** A square of a color, over gray so that transparency shows. */
@Composable
fun Swatch(color: String, click: (() -> Unit)? = null) {
    var modifier = Modifier
        .size(40.dp)
        .background(Color.Gray, RoundedCornerShape(6.dp))
        .background(projectColor(color), RoundedCornerShape(6.dp))
        .border(1.dp, MaterialTheme.colorScheme.outline, RoundedCornerShape(6.dp))
    if (click != null) modifier = modifier.clickable(onClick = click)
    Box(modifier.semantics { contentDescription = color })
}

/** A color of an element: its square, and a dialog to change it. */
@Composable
fun ColorField(label: String, color: String, palette: List<PaletteColor>, choose: (String) -> Unit) {
    var open by remember { mutableStateOf(false) }
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Swatch(color) { open = true }
        Column {
            Text(label)
            Text(color, style = MaterialTheme.typography.bodySmall)
        }
    }
    if (open) {
        ColorDialog(color, palette, dismiss = { open = false }) {
            open = false
            choose(it)
        }
    }
}

/** A color typed in hexadecimal, set by its channels or taken from those of the project. */
@Composable
fun ColorDialog(
    initial: String,
    palette: List<PaletteColor>,
    dismiss: () -> Unit,
    withOpacity: Boolean = true,
    choose: (String) -> Unit,
) {
    var values by remember { mutableStateOf(channels(initial)) }
    var typed by remember { mutableStateOf(hexColor(channels(initial))) }
    fun set(next: IntArray) {
        values = next
        typed = hexColor(next)
    }
    val names = listOf(R.string.color_red, R.string.color_green, R.string.color_blue, R.string.color_opacity)
    AlertDialog(
        onDismissRequest = dismiss,
        confirmButton = { TextButton(onClick = { choose(hexColor(values)) }) { Text(stringResource(R.string.editor_ok)) } },
        dismissButton = { TextButton(onClick = dismiss) { Text(stringResource(R.string.videos_cancel)) } },
        title = { Text(stringResource(R.string.color_title)) },
        text = {
            Column(
                Modifier.verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                Box(Modifier.fillMaxWidth().height(40.dp).background(Color.Gray).background(projectColor(hexColor(values))))
                OutlinedTextField(
                    value = typed,
                    onValueChange = { text ->
                        typed = text
                        val hex = text.trim().removePrefix("#")
                        if ((hex.length == 6 || hex.length == 8) && hex.toLongOrNull(16) != null) {
                            values = channels("#$hex")
                        }
                    },
                    label = { Text(stringResource(R.string.color_hex)) },
                    singleLine = true,
                )
                for (index in 0 until if (withOpacity) 4 else 3) {
                    Text("${stringResource(names[index])}  ${values[index]}", style = MaterialTheme.typography.bodySmall)
                    Slider(
                        value = values[index].toFloat(),
                        onValueChange = { set(values.copyOf().also { copy -> copy[index] = it.roundToInt() }) },
                        valueRange = 0f..255f,
                    )
                }
                if (palette.isNotEmpty()) {
                    Text(stringResource(R.string.color_project), style = MaterialTheme.typography.bodySmall)
                    ButtonRow {
                        for (used in palette) {
                            // The palette has no opacity: that of the color edited stays.
                            Swatch(used.color) {
                                val rgb = channels(used.color)
                                set(intArrayOf(rgb[0], rgb[1], rgb[2], values[3]))
                            }
                        }
                    }
                }
            }
        },
    )
}
