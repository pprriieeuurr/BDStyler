package fr.pprriieeuurr.bdstyler

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

// The small parts that the bars and the panels of the window of 2.0 are made of.

/** A line between two parts of the window, as the desktop draws it. */
@Composable
internal fun Hairline(modifier: Modifier = Modifier, vertical: Boolean = false) {
    val line = if (vertical) Modifier.width(1.dp).fillMaxHeight() else Modifier.height(1.dp).fillMaxWidth()
    Box(modifier.then(line).background(LocalBd.current.border))
}

/** A button of one icon: what it does is said to those who do not see it (`description`). */
@Composable
internal fun IconAction(
    icon: String,
    description: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    selected: Boolean = false,
    tint: Color? = null,
) {
    val bd = LocalBd.current
    val color = when {
        !enabled -> bd.disabled
        selected -> bd.accent
        else -> tint ?: bd.textSoft
    }
    Box(
        modifier
            .size(44.dp)
            .clip(RoundedCornerShape(8.dp))
            .background(if (selected) bd.accentSoft else Color.Transparent)
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .semantics { contentDescription = description },
        contentAlignment = Alignment.Center,
    ) {
        GlyphIcon(icon, tint = color, size = 22.dp)
    }
}

/** The line of the name of a button of the toolbar, and of the name of a group (see [CaptionText]). */
internal val TOOL_LABEL_LINE = 14.sp
internal val CAPTION_LINE = 12.sp

/** A button of the toolbar: its icon over its name. */
@Composable
internal fun ToolButton(
    icon: String,
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    dropdown: Boolean = false,
) {
    val bd = LocalBd.current
    val color = if (enabled) bd.textSoft else bd.disabled
    Column(
        modifier
            .clip(RoundedCornerShape(8.dp))
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .padding(horizontal = 8.dp, vertical = 4.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(2.dp),
    ) {
        GlyphIcon(icon, tint = color, size = 22.dp)
        Row(verticalAlignment = Alignment.CenterVertically) {
            // A line of its own: a text that gives its size alone has the 24 sp line of the theme.
            Text(label, color = color, fontSize = 11.sp, lineHeight = TOOL_LABEL_LINE, maxLines = 1, overflow = TextOverflow.Ellipsis)
            if (dropdown) GlyphIcon("chevron_down", tint = color, size = 12.dp)
        }
    }
}

/** A button of the toolbar that opens a menu: `items` are its entries, `close` shuts it. */
@Composable
internal fun ToolMenuButton(
    icon: String,
    label: String,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    items: @Composable (close: () -> Unit) -> Unit,
) {
    var open by remember { mutableStateOf(false) }
    Box(modifier) {
        ToolButton(icon = icon, label = label, onClick = { open = true }, enabled = enabled, dropdown = true)
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) { items { open = false } }
    }
}

/** The name of a group of the toolbar or of a section of the side panel, in small capitals. */
@Composable
internal fun CaptionText(text: String, modifier: Modifier = Modifier) {
    Text(
        text,
        modifier,
        color = LocalBd.current.subtle,
        fontSize = 10.sp,
        lineHeight = CAPTION_LINE,
        fontWeight = FontWeight.SemiBold,
        letterSpacing = 0.8.sp,
        maxLines = 1,
        overflow = TextOverflow.Ellipsis,
    )
}

/**
 * Before what a finger touches here reacts, `take` gives the keyboard to the window: a field that
 * was being typed in applies its value first, so that choosing something else does not drop it. The
 * touch itself is not consumed.
 */
@Composable
internal fun Modifier.takingKeyboardOnPress(take: () -> Unit): Modifier {
    val latest by rememberUpdatedState(take)
    return pointerInput(Unit) {
        awaitPointerEventScope {
            while (true) {
                val event = awaitPointerEvent(PointerEventPass.Initial)
                if (event.changes.any { it.pressed && !it.previousPressed }) latest()
            }
        }
    }
}

/** A card of the side panel: raised from the panel, with an accent border when it is the chosen one. */
@Composable
internal fun Modifier.cardLook(selected: Boolean, radius: Dp = 8.dp): Modifier {
    val bd = LocalBd.current
    val shape = RoundedCornerShape(radius)
    return this
        .clip(shape)
        .background(if (selected) bd.cardSelected else bd.card, shape)
        .border(if (selected) 2.dp else 1.dp, if (selected) bd.accent else bd.border, shape)
}
