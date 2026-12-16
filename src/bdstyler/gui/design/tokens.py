"""The colors and sizes of the interface, from the concept drawings of BDStyler 2.0.

The interface is dark, on every system: the menus being edited, and the videos behind them, read
best on a dark ground. The main color, blue by default, is the user's choice (:func:`theme`): the
others that follow from it are made light or dark enough for what they carry to stay readable.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from PySide6.QtGui import QColor

from bdstyler.core.settings import ACCENT_COLORS, DEFAULT_ACCENT

__all__ = [
    "COMFORTABLE",
    "COMPACT",
    "DARK",
    "Metrics",
    "Theme",
    "contrast",
    "current",
    "fits_color",
    "is_warm",
    "metrics_for",
    "mix",
    "set_current",
    "theme",
]


@dataclass(frozen=True, slots=True)
class Theme:
    """The colors of the interface, each named for what it paints."""

    # -- surfaces ----------------------------------------------------------
    canvas: str = "#131418"  # around the menu being edited, and behind the File view
    header: str = "#1a1b20"  # the title bar, and the dock of the New page
    toolbar: str = "#202127"  # the toolbar under the title bar
    panel: str = "#1c1d23"  # the side panels, the inspector, the rail of the File view
    status: str = "#17181d"  # the status bar
    dialog: str = "#18191f"  # the body of a dialog
    dialog_header: str = "#1e2027"  # its header and its footer
    card: str = "#1e2027"  # a card of a gallery, a row raised from its list
    card_selected: str = "#1e2436"  # the chosen card
    field: str = "#23252e"  # text fields and drop-down lists
    control: str = "#252730"  # push buttons
    hover: str = "#2b2e38"
    pressed: str = "#343744"
    border: str = "#2b2d36"  # between the parts of the window
    field_border: str = "#363946"  # around fields and buttons
    # -- text --------------------------------------------------------------
    text: str = "#f3f4f6"
    text_soft: str = "#d1d5db"
    muted: str = "#9ca3af"
    subtle: str = "#8b90a0"
    faint: str = "#6b7280"
    disabled: str = "#4b5563"
    # -- the main color ----------------------------------------------------
    accent: str = "#3b82f6"  # focus, marks of selection, the light end of a primary button
    accent_strong: str = "#2563eb"  # the dark end of a primary button, checked segments
    accent_pressed: str = "#1d4ed8"
    accent_soft: str = "#1e2a44"  # behind the chosen item of a list
    accent_text: str = "#ffffff"  # on the accent
    link: str = "#60a5fa"
    # -- states ------------------------------------------------------------
    success: str = "#10b981"
    warning: str = "#f59e0b"
    warning_soft: str = "#2a2316"
    warning_text: str = "#fde68a"
    danger: str = "#f87171"
    danger_strong: str = "#dc2626"
    scrollbar: str = "#3d4150"
    scrollbar_hover: str = "#555a6b"


DARK = Theme()


@dataclass(frozen=True, slots=True)
class Metrics:
    """The sizes of the parts of the window, in device-independent pixels."""

    compact: bool
    title_height: int
    toolbar_height: int
    status_height: int
    sidebar_width: int
    inspector_width: int
    #: Width of the thumbnails of the menus in the side panel.
    thumbnail_width: int


#: The sizes of the concept drawings: a wide screen.
COMFORTABLE = Metrics(
    compact=False,
    title_height=56,
    toolbar_height=72,
    status_height=36,
    sidebar_width=280,
    inspector_width=372,
    thumbnail_width=120,
)
#: Tighter, for a laptop that shows its 1920 × 1200 screen at 150 % (1280 × 800 pixels, 752 once
#: the taskbar has taken its share). The toolbar is as tall as ever: the label of a button, under
#: its icon, and the caption of its group need 72 pixels, and less cuts the tails of the letters.
COMPACT = Metrics(
    compact=True,
    title_height=48,
    toolbar_height=72,
    status_height=32,
    # Two cards of 104 px fit side by side from 256 px (``sidebar._thumbnail_width``): at 244 the
    # thumbnails got 98 px, and "Menu principale" did not fit under its card in a font as wide
    # as DejaVu Sans.
    sidebar_width=256,
    inspector_width=316,
    thumbnail_width=104,
)
#: A window narrower than this takes :data:`COMPACT`.
_COMPACT_BELOW = 1500


def metrics_for(width: int) -> Metrics:
    """The sizes of a window of ``width`` device-independent pixels."""
    return COMPACT if width < _COMPACT_BELOW else COMFORTABLE


# --------------------------------------------------------------------------- #
# The main color
# --------------------------------------------------------------------------- #
def _luminance(color: str) -> float:
    """Relative luminance of a color (WCAG 2)."""

    def linear(value: float) -> float:
        return value / 12.92 if value <= 0.04045 else float(((value + 0.055) / 1.055) ** 2.4)

    rgb = QColor(color)
    channels = (rgb.redF(), rgb.greenF(), rgb.blueF())
    red, green, blue = (linear(value) for value in channels)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(first: str, second: str) -> float:
    """Contrast ratio of two colors (WCAG 2): 1 for the same color, 21 for black on white."""
    darker, lighter = sorted((_luminance(first), _luminance(second)))
    return (lighter + 0.05) / (darker + 0.05)


def is_warm(color: str) -> bool:
    """Whether ``color`` reads as an alert: a saturated red or orange, up to amber."""
    hsl = QColor(color)
    return hsl.hslSaturation() > 80 and not 45 <= hsl.hslHue() <= 345


def fits_color(colors: Theme) -> str:
    """The fill of a disc that fits: the main color, or the green of a success under a red or
    orange one, which would read as a warning or an error there.
    """
    return colors.success if is_warm(colors.accent) else colors.accent


def mix(first: str, second: str, share: float) -> str:
    """``first`` with ``share`` of ``second``, as "#rrggbb"."""
    a, b = QColor(first), QColor(second)
    channels = ((a.red(), b.red()), (a.green(), b.green()), (a.blue(), b.blue()))
    return QColor(*(round(x + (y - x) * share) for x, y in channels)).name()


def _readable(color: str, background: str, ratio: float) -> str:
    """``color``, darkened or lightened until it reads on ``background`` with that contrast."""
    toward = "#000000" if _luminance(background) > 0.18 else "#ffffff"
    for step in range(21):
        candidate = mix(color, toward, step / 20)
        if contrast(candidate, background) >= ratio:
            return candidate
    return toward


def theme(accent: str = DEFAULT_ACCENT) -> Theme:
    """The colors with ``accent`` as the main one: a name of
    :data:`~bdstyler.core.settings.ACCENT_COLORS` or "#rrggbb". The default one keeps the
    colors of the concept drawings.
    """
    if accent == DEFAULT_ACCENT:
        return DARK
    base = ACCENT_COLORS.get(accent, accent)
    # A primary button carries white words.
    strong = _readable(base, "#ffffff", 4.6)
    light = _readable(mix(strong, "#ffffff", 0.2), DARK.panel, 3.2)
    return replace(
        DARK,
        accent=light,
        accent_strong=strong,
        accent_pressed=mix(strong, "#000000", 0.18),
        accent_soft=mix(DARK.panel, light, 0.2),
        link=_readable(mix(light, "#ffffff", 0.2), DARK.panel, 4.6),
    )


# The colors the painted widgets read: those of the interface shown.
_current = DARK


def current() -> Theme:
    """The colors of the interface, as :func:`set_current` chose them."""
    return _current


def set_current(colors: Theme) -> None:
    global _current
    _current = colors
