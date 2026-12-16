package fr.pprriieeuurr.bdstyler

import android.util.Log
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.size
import androidx.compose.material3.LocalContentColor
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.RoundRect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

private const val TAG = "BDStyler"

/** The side of the grid on which the icons are drawn (`viewBox` of `icons._HEAD`). */
private const val GRID = 24f

/** The thickness of the strokes of an icon that does not say its own (`icons._HEAD`). */
private const val STROKE_WIDTH = 1.6f

/** One element of an icon: its outline, and how it is painted. */
internal class GlyphPart(
    val outline: Path,
    val strokeWidth: Float,
    val filled: Boolean,
    val dashes: FloatArray?,
)

private val ELEMENT = Regex("""<(path|rect|circle)\s+([^>]*?)/>""")
private val ATTRIBUTE = Regex("([\\w-]+)=\"([^\"]*)\"")

/**
 * The elements of a drawing of [GLYPH_DRAWINGS]: `path`, `rect` and `circle`, with the attributes
 * `d`, `x`, `y`, `width`, `height`, `rx`, `cx`, `cy`, `r`, `fill`, `stroke-width` and
 * `stroke-dasharray`. A drawing carries `stroke` too, as on the computer, and it is not read: the
 * color of an icon is the one that the code gives it. `tests/test_android_glyphs.py` checks that the
 * drawings use no element and no attribute besides these.
 */
internal fun parseGlyph(drawing: String): List<GlyphPart> = ELEMENT.findAll(drawing).map { element ->
    val attributes = ATTRIBUTE.findAll(element.groupValues[2]).associate { it.groupValues[1] to it.groupValues[2] }
    fun number(name: String): Float = attributes[name]?.toFloat() ?: 0f
    val outline = when (element.groupValues[1]) {
        "path" -> PathParser().parsePathString(attributes.getValue("d")).toPath()
        "rect" -> Path().apply {
            val x = number("x")
            val y = number("y")
            val rect = Rect(x, y, x + number("width"), y + number("height"))
            val radius = number("rx")
            if (radius > 0f) addRoundRect(RoundRect(rect, CornerRadius(radius))) else addRect(rect)
        }
        else -> Path().apply { addOval(Rect(Offset(number("cx"), number("cy")), number("r"))) }
    }
    GlyphPart(
        outline,
        strokeWidth = attributes["stroke-width"]?.toFloat() ?: STROKE_WIDTH,
        filled = attributes["fill"].let { it != null && it != "none" },
        dashes = attributes["stroke-dasharray"]?.trim()?.split(Regex("""[\s,]+"""))?.map { it.toFloat() }?.toFloatArray(),
    )
}.toList()

private val parsed = HashMap<String, List<GlyphPart>>()

/**
 * The icon `name` of [GLYPH_DRAWINGS], read once. An icon that does not exist is drawn as nothing
 * rather than crashing the window: `tests/test_android_glyphs.py` sees to the names.
 */
internal fun glyph(name: String): List<GlyphPart> = parsed.getOrPut(name) {
    val drawing = GLYPH_DRAWINGS[name]
    if (drawing == null) {
        Log.e(TAG, "No icon named $name")
        emptyList()
    } else {
        parseGlyph(drawing)
    }
}

/** Paints the icon on the grid of the scope, whatever its size: strokes round and in one color. */
internal fun DrawScope.drawGlyph(parts: List<GlyphPart>, tint: Color) {
    scale(size.minDimension / GRID, pivot = Offset.Zero) {
        for (part in parts) {
            if (part.filled) drawPath(part.outline, tint)
            drawPath(
                part.outline,
                tint,
                style = Stroke(
                    width = part.strokeWidth,
                    cap = StrokeCap.Round,
                    join = StrokeJoin.Round,
                    pathEffect = part.dashes?.let { PathEffect.dashPathEffect(it) },
                ),
            )
        }
    }
}

/**
 * An icon of the window of 2.0 (`gui/design/icons.py`), in one color. `description`: what it says to
 * those who do not see it; none for an icon that a text beside it already names.
 */
@Composable
fun GlyphIcon(
    name: String,
    modifier: Modifier = Modifier,
    tint: Color = LocalContentColor.current,
    size: Dp = 24.dp,
    description: String? = null,
) {
    val parts = glyph(name)
    val described = if (description == null) modifier else modifier.semantics { contentDescription = description }
    Canvas(described.size(size)) { drawGlyph(parts, tint) }
}
