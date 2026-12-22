package fr.pprriieeuurr.bdstyler

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.awaitTouchSlopOrCancellation
import androidx.compose.foundation.gestures.calculateCentroid
import androidx.compose.foundation.gestures.calculatePan
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.drag
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.requiredSize
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Stable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.PointerEventType
import androidx.compose.ui.input.pointer.isCtrlPressed
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChange
import androidx.compose.ui.input.pointer.positionChanged
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import kotlin.math.exp
import kotlin.math.ln
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.roundToInt

/** The least and the most that the menu is magnified: displayed pixels for one pixel of the menu. */
internal const val MIN_ZOOM = 0.05f
internal const val MAX_ZOOM = 8f

/** What is kept of the menu in view when it is pushed aside: it cannot be lost off the screen. */
private const val KEPT_IN_VIEW = 64f

/** How much a notch of the wheel of a mouse pans (dp) and zooms with Ctrl (a share of the zoom). */
private const val WHEEL_PAN = 48f
private const val WHEEL_ZOOM = 0.12f

/**
 * How the menu is seen in the middle of the window: its size on the screen and where it stands.
 * Until the user zooms or pans it follows the window, fitted and centred, as `zoom_fit` of the
 * desktop does; after that it stays as it was set, whatever the size of the window.
 */
@Stable
class CanvasView {
    private var following by mutableStateOf(true)
    private var chosenScale by mutableFloatStateOf(1f)
    private var chosenOrigin by mutableStateOf(Offset.Zero)

    /** The size of the part of the window that shows the menu, in pixels. */
    var viewport by mutableStateOf(IntSize.Zero)

    /** The margin that the menu keeps from the edges when it is fitted, in pixels. */
    var margin = 0f

    /** The fitted scale: all of the menu in view, with its margin. */
    fun fitScale(menu: MenuState): Float {
        val width = (viewport.width - 2 * margin).coerceAtLeast(1f)
        val height = (viewport.height - 2 * margin).coerceAtLeast(1f)
        return min(width / menu.width, height / menu.height).coerceIn(MIN_ZOOM, MAX_ZOOM)
    }

    /** Displayed pixels for one pixel of the menu. */
    fun scaleOf(menu: MenuState): Float = if (following) fitScale(menu) else chosenScale

    /** Where the top-left corner of the menu is, in the pixels of the viewport. */
    fun originOf(menu: MenuState): Offset =
        if (following) centred(menu, fitScale(menu)) else chosenOrigin

    /** The zoom, in per cent, as the status bar says it. */
    fun percent(menu: MenuState): Int = (scaleOf(menu) * 100).roundToInt()

    /** The zoom as a position on a slider from 0 to 1: even steps are even ratios. */
    fun sliderOf(menu: MenuState): Float =
        (ln(scaleOf(menu) / MIN_ZOOM) / ln(MAX_ZOOM / MIN_ZOOM)).coerceIn(0f, 1f)

    fun zoomToSlider(menu: MenuState, position: Float) =
        zoomTo(menu, MIN_ZOOM * (MAX_ZOOM / MIN_ZOOM).pow(position.coerceIn(0f, 1f)), center())

    /** Back to the fitted view. */
    fun fit() {
        following = true
    }

    /** One pixel of the screen for one pixel of the menu. */
    fun actualSize(menu: MenuState) = zoomTo(menu, 1f, center())

    fun zoomBy(menu: MenuState, factor: Float, focal: Offset = center()) =
        zoomTo(menu, scaleOf(menu) * factor, focal)

    /** Moves the menu by `delta` pixels of the screen. */
    fun panBy(menu: MenuState, delta: Offset) {
        val scale = scaleOf(menu)
        chosenOrigin = keptInView(menu, originOf(menu) + delta, scale)
        chosenScale = scale
        following = false
    }

    /** A pinch: the point under the fingers stays under them while the menu is scaled and moved. */
    fun transform(menu: MenuState, focal: Offset, pan: Offset, factor: Float) {
        val old = scaleOf(menu)
        val next = (old * factor).coerceIn(MIN_ZOOM, MAX_ZOOM)
        val origin = originOf(menu)
        val moved = focal - (focal - origin) * (next / old) + pan
        chosenOrigin = keptInView(menu, moved, next)
        chosenScale = next
        following = false
    }

    private fun zoomTo(menu: MenuState, scale: Float, focal: Offset) =
        transform(menu, focal, Offset.Zero, scale / scaleOf(menu))

    private fun center() = Offset(viewport.width / 2f, viewport.height / 2f)

    private fun centred(menu: MenuState, scale: Float) = Offset(
        (viewport.width - menu.width * scale) / 2f,
        (viewport.height - menu.height * scale) / 2f,
    )

    private fun keptInView(menu: MenuState, origin: Offset, scale: Float): Offset {
        val width = menu.width * scale
        val height = menu.height * scale
        val keptX = min(KEPT_IN_VIEW, width)
        val keptY = min(KEPT_IN_VIEW, height)
        return Offset(
            origin.x.coerceIn(keptX - width, max(keptX - width, viewport.width - keptX)),
            origin.y.coerceIn(keptY - height, max(keptY - height, viewport.height - keptY)),
        )
    }
}

/**
 * The middle of the window: the menu on its gray ground, as large as `view` says. A pinch zooms it,
 * a finger on the ground (or a mouse wheel) moves it, a touch on the ground lets go of the element
 * selected; on the menu itself the touches are those of [MenuCanvas].
 */
@Composable
internal fun CanvasViewport(
    editor: EditorContext,
    menu: MenuState,
    element: ElementState?,
    view: CanvasView,
    modifier: Modifier = Modifier,
) {
    val model = editor.model
    val bd = LocalBd.current
    val density = LocalDensity.current
    val pictures by model.pictures.collectAsState()
    val latest by rememberUpdatedState(menu)
    view.margin = with(density) { 24.dp.toPx() }
    val scale = view.scaleOf(menu)
    val origin = view.originOf(menu)
    val wheelPan = with(density) { WHEEL_PAN.dp.toPx() }

    Box(
        modifier
            .background(bd.canvas)
            .clipToBounds()
            .onSizeChanged { view.viewport = it }
            // Two fingers, or a wheel: before the menu and its element see them (Initial pass), so
            // that a pinch does not also drag the element that one finger is on.
            .pointerInput(view) {
                awaitPointerEventScope {
                    while (true) {
                        val event = awaitPointerEvent(PointerEventPass.Initial)
                        if (event.type == PointerEventType.Scroll) {
                            val change = event.changes.first()
                            val delta = change.scrollDelta
                            if (event.keyboardModifiers.isCtrlPressed) {
                                view.zoomBy(latest, exp(-delta.y * WHEEL_ZOOM), change.position)
                            } else {
                                view.panBy(latest, Offset(-delta.x, -delta.y) * wheelPan)
                            }
                            change.consume()
                        } else if (event.changes.count { it.pressed } >= 2) {
                            val zoom = event.calculateZoom()
                            val pan = event.calculatePan()
                            if (zoom != 1f || pan != Offset.Zero) {
                                view.transform(latest, event.calculateCentroid(), pan, zoom)
                            }
                            for (change in event.changes) if (change.positionChanged()) change.consume()
                        }
                    }
                }
            }
            // One finger that no element took: it moves the menu.
            .pointerInput(view) {
                awaitEachGesture {
                    val down = awaitFirstDown(requireUnconsumed = false)
                    val first = awaitTouchSlopOrCancellation(down.id) { change, _ -> change.consume() }
                        ?: return@awaitEachGesture
                    view.panBy(latest, first.positionChange())
                    drag(first.id) { change ->
                        view.panBy(latest, change.positionChange())
                        change.consume()
                    }
                }
            }
            .pointerInput(Unit) { detectTapGestures { model.select(null) } },
    ) {
        Box(
            Modifier
                .offset { IntOffset(origin.x.roundToInt(), origin.y.roundToInt()) }
                .requiredSize(
                    with(density) { (menu.width * scale).toDp() },
                    with(density) { (menu.height * scale).toDp() },
                )
                .border(1.dp, bd.fieldBorder),
        ) {
            MenuCanvas(
                model,
                menu,
                element,
                pictures,
                Modifier.fillMaxSize(),
                film = editor.project.popupOwner(menu.id),
            )
        }
        // Why an element is not drawn: under the menu on the phone, here over the ground, so that it
        // is read at any zoom.
        val errors = pictures.values.mapNotNull { it.error }.distinct()
        if (errors.isNotEmpty()) {
            Column(
                Modifier
                    .align(Alignment.BottomStart)
                    .padding(12.dp)
                    .background(bd.dialog, RoundedCornerShape(8.dp))
                    .padding(horizontal = 12.dp, vertical = 8.dp),
            ) {
                for (error in errors) ErrorText(error)
            }
        }
    }
}
