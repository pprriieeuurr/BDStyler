package fr.pprriieeuurr.bdstyler

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

// The small pictures of the layers list, as `gui/layer_glyphs.py` draws them: the kind of a layer,
// its eye and its lock. Each is drawn around its centre, in a square of 16 units, with the color of
// the text of the row.

/** The side of the square in which the pictures of the desktop are drawn. */
private const val SQUARE = 16f

/** The thickness of their pen. */
private const val PEN = 1.4f

/** Draws `block` around the centre of the scope, in the square of [SQUARE], in `tint` made fainter. */
private fun DrawScope.pictogram(tint: Color, strength: Float, block: DrawScope.(Color, Stroke) -> Unit) {
    val color = tint.copy(alpha = tint.alpha * strength)
    val pen = Stroke(PEN, cap = StrokeCap.Round, join = StrokeJoin.Round)
    translate(size.width / 2, size.height / 2) {
        scale(size.minDimension / SQUARE, pivot = Offset.Zero) { block(color, pen) }
    }
}

private fun DrawScope.line(color: Color, pen: Stroke, x1: Float, y1: Float, x2: Float, y2: Float) =
    drawLine(color, Offset(x1, y1), Offset(x2, y2), strokeWidth = pen.width, cap = StrokeCap.Round)

private fun DrawScope.roundRect(color: Color, pen: Stroke, rect: Rect, radius: Float) =
    drawRoundRect(color, rect.topLeft, rect.size, CornerRadius(radius), style = pen)

/** A dot: filled, and drawn round with the pen, as the desktop's painter does with the pen it holds. */
private fun DrawScope.dot(color: Color, pen: Stroke, radius: Float, center: Offset) {
    drawCircle(color, radius, center)
    drawCircle(color, radius, center, style = pen)
}

/** The kind of an element of a menu: `text`, `image`, `shape`, anything else being a button. */
@Composable
fun KindGlyph(kind: String, tint: Color, modifier: Modifier = Modifier, size: Dp = 20.dp) {
    Canvas(modifier.size(size)) {
        pictogram(tint, 0.8f) { color, pen ->
            when (kind) {
                "text" -> {
                    line(color, pen, -5f, -5f, 5f, -5f)
                    line(color, pen, 0f, -5f, 0f, 5.5f)
                    line(color, pen, -2f, 5.5f, 2f, 5.5f)
                }
                "image" -> {
                    roundRect(color, pen, Rect(-6.5f, -5.5f, 6.5f, 5.5f), 1.5f)
                    val ridge = Path().apply {
                        moveTo(-6f, 4f)
                        lineTo(-2f, -0.5f)
                        lineTo(1f, 2.5f)
                        lineTo(3f, 0.5f)
                    }
                    drawPath(ridge, color, style = pen)
                    dot(color, pen, 1f, Offset(3.5f, -2.5f))
                }
                "shape" -> drawCircle(color, 6f, Offset.Zero, style = pen)
                else -> {
                    roundRect(color, pen, Rect(-7.5f, -5f, 7.5f, 5f), 5f)
                    line(color, pen, -3f, 0f, 3f, 0f)
                }
            }
        }
    }
}

/** An eye: open with its pupil when the layer is shown, crossed out when it is hidden. */
@Composable
fun EyeGlyph(shown: Boolean, tint: Color, modifier: Modifier = Modifier, size: Dp = 20.dp, description: String? = null) {
    val described = if (description == null) modifier else modifier.semantics { contentDescription = description }
    Canvas(described.size(size)) {
        pictogram(tint, if (shown) 0.85f else 0.6f) { color, pen ->
            val outline = Path().apply {
                moveTo(-7.5f, 0f)
                quadraticTo(0f, -8.5f, 7.5f, 0f)
                quadraticTo(0f, 8.5f, -7.5f, 0f)
            }
            drawPath(outline, color, style = pen)
            if (shown) dot(color, pen, 2.3f, Offset.Zero) else line(color, pen, -6f, 6f, 6f, -6f)
        }
    }
}

/** A padlock: closed with its keyhole when the layer is locked, open and faint when it is not. */
@Composable
fun LockGlyph(locked: Boolean, tint: Color, modifier: Modifier = Modifier, size: Dp = 20.dp, description: String? = null) {
    val described = if (description == null) modifier else modifier.semantics { contentDescription = description }
    Canvas(described.size(size)) {
        pictogram(tint, if (locked) 0.95f else 0.35f) { color, pen ->
            val lift = if (locked) 0f else 2.5f // an open lock raises its shackle
            val shackle = Path().apply {
                moveTo(-3f, -1.5f)
                lineTo(-3f, -3.5f - lift)
                arcTo(Rect(-3f, -6.5f - lift, 3f, -0.5f - lift), 180f, 180f, false)
                if (locked) lineTo(3f, -1.5f)
            }
            drawPath(shackle, color, style = pen)
            roundRect(color, pen, Rect(-5f, -1.5f, 5f, 6.5f), 1.6f)
            if (locked) dot(color, pen, 1.1f, Offset(0f, 2.5f))
        }
    }
}
