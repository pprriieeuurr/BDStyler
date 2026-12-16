package fr.pprriieeuurr.bdstyler

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

/**
 * The colors of the interface of BDStyler 2.0, each named for what it paints: those of
 * `gui/design/tokens.py`, `DARK` and `LIGHT`. `tests/test_android_glyphs.py` checks that
 * [BD_DARK] and [BD_LIGHT] have the same colors as the window of the desktop.
 */
@Immutable
class BdPalette(
    /** Whether the surfaces are dark. */
    val dark: Boolean,
    // -- surfaces
    val canvas: Color,
    val header: Color,
    val toolbar: Color,
    val panel: Color,
    val status: Color,
    val dialog: Color,
    val dialogHeader: Color,
    val card: Color,
    val cardSelected: Color,
    val field: Color,
    val control: Color,
    val hover: Color,
    val pressed: Color,
    val border: Color,
    val fieldBorder: Color,
    // -- text
    val text: Color,
    val textSoft: Color,
    val muted: Color,
    val subtle: Color,
    val faint: Color,
    val disabled: Color,
    // -- the main color
    val accent: Color,
    val accentStrong: Color,
    val accentPressed: Color,
    val accentSoft: Color,
    val accentText: Color,
    val link: Color,
    // -- states
    val success: Color,
    val warning: Color,
    val warningSoft: Color,
    val warningText: Color,
    val danger: Color,
    val dangerStrong: Color,
    val scrollbar: Color,
    val scrollbarHover: Color,
    // -- sliders
    val handle: Color,
    val handleHover: Color,
)

/** The dark look: as in the concept drawings, the menus being edited read best on a dark ground. */
val BD_DARK = BdPalette(
    dark = true,
    canvas = Color(0xFF131418), // around the menu being edited
    header = Color(0xFF1A1B20), // the title bar
    toolbar = Color(0xFF202127), // the toolbar under the title bar
    panel = Color(0xFF1C1D23), // the side panels, the inspector
    status = Color(0xFF17181D), // the status bar
    dialog = Color(0xFF18191F), // the body of a dialog
    dialogHeader = Color(0xFF1E2027), // its header and its footer
    card = Color(0xFF1E2027), // a card of a gallery, a row raised from its list
    cardSelected = Color(0xFF1E2436), // the chosen card
    field = Color(0xFF23252E), // text fields and drop-down lists
    control = Color(0xFF252730), // push buttons
    hover = Color(0xFF2B2E38),
    pressed = Color(0xFF343744),
    border = Color(0xFF2B2D36), // between the parts of the window
    fieldBorder = Color(0xFF363946), // around fields and buttons
    text = Color(0xFFF3F4F6),
    textSoft = Color(0xFFD1D5DB),
    muted = Color(0xFF9CA3AF),
    subtle = Color(0xFF8B90A0),
    faint = Color(0xFF6B7280),
    disabled = Color(0xFF4B5563),
    accent = Color(0xFF3B82F6), // focus, marks of selection, the light end of a primary button
    accentStrong = Color(0xFF2563EB), // the dark end of a primary button, checked segments
    accentPressed = Color(0xFF1D4ED8),
    accentSoft = Color(0xFF1E2A44), // behind the chosen item of a list
    accentText = Color(0xFFFFFFFF), // on the accent
    link = Color(0xFF60A5FA),
    success = Color(0xFF10B981),
    warning = Color(0xFFF59E0B),
    warningSoft = Color(0xFF2A2316),
    warningText = Color(0xFFFDE68A),
    danger = Color(0xFFF87171),
    dangerStrong = Color(0xFFDC2626),
    scrollbar = Color(0xFF3D4150),
    scrollbarHover = Color(0xFF555A6B),
    handle = Color(0xFFF3F4F6), // the knob of a slider
    handleHover = Color(0xFFFFFFFF),
)

/** The light look: pale, slightly cool grounds, near-black text, deeper colors for the states. */
val BD_LIGHT = BdPalette(
    dark = false,
    canvas = Color(0xFFE8EAEF),
    header = Color(0xFFF2F3F6),
    toolbar = Color(0xFFFBFBFD),
    panel = Color(0xFFF6F7F9),
    status = Color(0xFFEEF0F3),
    dialog = Color(0xFFF6F7F9),
    dialogHeader = Color(0xFFECEEF2),
    card = Color(0xFFFFFFFF),
    cardSelected = Color(0xFFE7EFFF),
    field = Color(0xFFFFFFFF),
    control = Color(0xFFECEEF2),
    hover = Color(0xFFE3E6EB),
    pressed = Color(0xFFD6DAE1),
    border = Color(0xFFDCDFE5),
    fieldBorder = Color(0xFFC3C8D2),
    text = Color(0xFF16181D),
    textSoft = Color(0xFF374151),
    muted = Color(0xFF505A6A),
    subtle = Color(0xFF5D687A),
    faint = Color(0xFF7B8494),
    disabled = Color(0xFFA3A9B5),
    accent = Color(0xFF3B82F6),
    accentStrong = Color(0xFF2563EB),
    accentPressed = Color(0xFF1D4ED8),
    accentSoft = Color(0xFFDBE7FD),
    accentText = Color(0xFFFFFFFF),
    link = Color(0xFF1D4ED8),
    success = Color(0xFF047857),
    warning = Color(0xFFCC6D00),
    warningSoft = Color(0xFFFFF4D6),
    warningText = Color(0xFF7A3E00),
    danger = Color(0xFFC62828),
    dangerStrong = Color(0xFFDC2626),
    scrollbar = Color(0xFFC4C8D1),
    scrollbarHover = Color(0xFF9AA1B0),
    handle = Color(0xFFFFFFFF),
    handleHover = Color(0xFFEEF4FF),
)

/** The colors of the window now: [BD_DARK] until a theme says otherwise. */
val LocalBd = staticCompositionLocalOf { BD_DARK }

/** The window is large enough for the window of 2.0 (a tablet), not for the phone's editor. */
val LocalTablet = compositionLocalOf { false }

/** A window at least this wide and this tall (in dp) gets the window of 2.0. */
val TABLET_MIN_WIDTH = 840.dp
val TABLET_MIN_HEIGHT = 480.dp

/**
 * The colors of `palette` as Material 3 reads them, for the fields, the dialogs and the buttons
 * that the phone's editor and the window of 2.0 share. Each role takes the color that paints the
 * same thing on the desktop: the surfaces from the darkest to the lightest of the dark look, from
 * the whitest to the grayest of the light one.
 */
fun bdColorScheme(palette: BdPalette): ColorScheme {
    val dark = palette.dark
    val onColor = if (dark) palette.canvas else palette.card
    return (if (dark) darkColorScheme() else lightColorScheme()).copy(
        primary = if (dark) palette.accent else palette.accentStrong,
        onPrimary = palette.accentText,
        primaryContainer = palette.accentSoft,
        onPrimaryContainer = palette.link,
        inversePrimary = if (dark) palette.accentStrong else palette.accent,
        secondary = palette.muted,
        onSecondary = onColor,
        secondaryContainer = palette.control,
        onSecondaryContainer = palette.text,
        tertiary = palette.success,
        onTertiary = onColor,
        tertiaryContainer = palette.cardSelected,
        onTertiaryContainer = palette.text,
        background = palette.canvas,
        onBackground = palette.text,
        surface = palette.panel,
        onSurface = palette.text,
        surfaceVariant = palette.field,
        onSurfaceVariant = palette.muted,
        surfaceTint = palette.panel, // no tint over a raised surface
        inverseSurface = palette.text,
        inverseOnSurface = palette.canvas,
        error = palette.danger,
        onError = onColor,
        errorContainer = palette.dangerStrong,
        onErrorContainer = palette.accentText,
        outline = palette.fieldBorder,
        outlineVariant = palette.border,
        scrim = Color.Black,
        surfaceBright = if (dark) palette.hover else palette.card,
        surfaceDim = palette.canvas,
        surfaceContainerLowest = if (dark) palette.status else palette.card,
        surfaceContainerLow = if (dark) palette.header else palette.toolbar,
        surfaceContainer = if (dark) palette.toolbar else palette.panel,
        surfaceContainerHigh = palette.dialog,
        surfaceContainerHighest = palette.control,
    )
}

/**
 * The theme of the application. On a large screen (`tablet`) it is that of the window of 2.0, in
 * the look that the user chose; on a phone it stays that of the system, as the phone's editor has
 * always had it.
 */
@Composable
fun AppTheme(tablet: Boolean, appearance: Appearance, content: @Composable () -> Unit) {
    val system = isSystemInDarkTheme()
    val dark = if (tablet) appearance.isDark(system) else system
    val palette = if (dark) BD_DARK else BD_LIGHT
    val scheme = remember(tablet, dark) {
        if (tablet) bdColorScheme(palette) else if (dark) darkColorScheme() else lightColorScheme()
    }
    CompositionLocalProvider(LocalBd provides palette, LocalTablet provides tablet) {
        MaterialTheme(colorScheme = scheme, content = content)
    }
}

/**
 * The sizes of the parts of the window, in dp (`Metrics` of `gui/design/tokens.py`): the desktop's,
 * with a status bar tall enough for a finger.
 */
class BdMetrics(
    val compact: Boolean,
    val titleHeight: Dp,
    val toolbarHeight: Dp,
    val statusHeight: Dp,
    val sidebarWidth: Dp,
    val inspectorWidth: Dp,
    /** The width of the thumbnails of the menus in the side panel. */
    val thumbnailWidth: Dp,
)

/** The sizes of the concept drawings: a wide screen. */
val COMFORTABLE = BdMetrics(false, 56.dp, 72.dp, 44.dp, 280.dp, 372.dp, 120.dp)

/** Tighter, for a tablet of 840 to 1500 dp. */
val COMPACT = BdMetrics(true, 52.dp, 72.dp, 44.dp, 256.dp, 316.dp, 104.dp)

/** A window narrower than this takes [COMPACT] (`_COMPACT_BELOW` of the desktop). */
private val COMPACT_BELOW = 1500.dp

fun metricsFor(width: Dp): BdMetrics = if (width < COMPACT_BELOW) COMPACT else COMFORTABLE
