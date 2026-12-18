"""The look of the subtitles drawn from a text: the one place where the settings of the disc become
a :class:`~bdstyler.subtitles.SubtitleStyle`.

No Qt: the Compile dialog (its preview), the compilation (:mod:`bdstyler.core.pipeline`, which
re-exports :func:`subtitle_style`) and the Android editor all read it, and the two renderers take
the style it gives.

The numbers, for a 1080-line picture and, between brackets, a 720-line one (two thirds of each, so
that the subtitles take the same share of the height of the picture):

* the height of the letters: 43, 54 and 65 pixels (29, 36 and 43), 4, 5 and 6 % of the picture;
* the width of the outline, in proportion to the letters: a thirty-sixth, an eighteenth (the
  outline that every disc had until then) or a tenth of their height;
* the distance to the bottom edge, and to the top edge for a subtitle placed there: 60, 72 and 120
  pixels (40, 48 and 80); 72 (48) is what every disc had until then. The side margin, 96 (64),
  does not change. All three distances leave the lines inside the title safe area, the 5 % of the
  height (54 pixels, 36 on a 720-line picture) that a television may cut off: a test draws the
  worst case, accents on the first line and descenders on the last, for each of them, with the
  fonts that BDStyler draws with by default (Liberation Sans, DejaVu Sans). A font of the user's
  own, with taller accents or longer descenders, may leave it at the lowest margin (measured
  with FreeSans: 47 to 52 pixels from the edge instead of 54): the text of the setting says so,
  and the normal and the high margin kept clear of it in every font that was tried.

* the background box (EXPERIMENTAL), when it is on: black, 60 % opaque, larger than each line by
  three tenths of the height of the letters on every side (13, 16 and 20 pixels; 9, 11 and 13 on a
  720-line picture). It grows outward from the text area, which therefore is narrower by twice
  that padding (1696 pixels instead of 1728 on a 1080-line picture, at the usual size): a long
  line may wrap to one more row than it does without the box;
* the font: the family that the project names, for the renderer of a computer (the Qt-free one of
  the Android application draws with Liberation Sans whatever the project says). Without one, the
  usual sans-serif of the machine. A family that the machine lacks is replaced by that same
  sans-serif, and :func:`font_note` says so before the compilation.

The margin is the distance between the edge of the picture and the text. A thicker outline than
the usual one takes its extra width from the room of the text, not from the margin (the outer edge
of the outline stays where that of a normal outline is), and so does the box: it grows outward
from the text, so the margins that the renderers get are the ones above plus its padding, and the
edge of the box sits where the margin says (the padding is more than the extra of any outline,
which therefore is not added again).
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Collection
from typing import Protocol

from bdstyler.i18n import tr
from bdstyler.models import (
    DiscSettings,
    SubtitleColor,
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
    VideoFormat,
)
from bdstyler.subtitles import SubtitleStyle

__all__ = [
    "BOX_PADDING",
    "COLORS",
    "MARGINS",
    "MARGINS_720",
    "OUTLINE_DIVISORS",
    "SIDE_MARGIN",
    "SIDE_MARGIN_720",
    "SIZES",
    "SIZES_720",
    "InstalledFonts",
    "SubtitleOverrides",
    "font_note",
    "installed",
    "subtitle_style",
]

#: Height of the letters (pixels of a 1080-line picture: 4, 5 and 6 % of it).
SIZES = {SubtitleSize.SMALL: 43, SubtitleSize.NORMAL: 54, SubtitleSize.LARGE: 65}
#: The same on a 720-line picture (EXPERIMENTAL): two thirds of each.
SIZES_720 = {SubtitleSize.SMALL: 29, SubtitleSize.NORMAL: 36, SubtitleSize.LARGE: 43}
COLORS = {SubtitleColor.WHITE: "#FFFFFF", SubtitleColor.YELLOW: "#FFE600"}
#: The outline is the height of the letters divided by this.
OUTLINE_DIVISORS = {
    SubtitleOutline.THIN: 36,
    SubtitleOutline.NORMAL: 18,
    SubtitleOutline.THICK: 10,
}
#: Distance from the bottom edge (and from the top edge) of a 1080-line picture, in pixels.
MARGINS = {SubtitleMargin.LOW: 60, SubtitleMargin.NORMAL: 72, SubtitleMargin.HIGH: 120}
#: The same on a 720-line picture: two thirds of each.
MARGINS_720 = {SubtitleMargin.LOW: 40, SubtitleMargin.NORMAL: 48, SubtitleMargin.HIGH: 80}
#: Distance from the left and the right edge: 5 % of the width, whatever the margin chosen.
SIDE_MARGIN = 96
SIDE_MARGIN_720 = 64
#: The padding of the box, in proportion to the height of the letters.
BOX_PADDING = 0.3


#: Lists the font families that the machine can draw with: what the interface reads from Qt (the
#: core stays free of it), as the check of the font is the only one to ask for it.
InstalledFonts = Callable[[], Collection[str]]
#: The foundry that Qt appends to a family that several foundries provide: ``"Helvetica [Adobe]"``.
_FOUNDRY = re.compile(r"\s*\[[^\]]*\]\s*$")


class SubtitleOverrides(Protocol):
    """What one subtitle track may change of the look of the disc: ``None`` is the disc's."""

    @property
    def color(self) -> SubtitleColor | None: ...

    @property
    def size(self) -> SubtitleSize | None: ...


def subtitle_style(disc: DiscSettings, track: SubtitleOverrides | None = None) -> SubtitleStyle:
    """Look of the subtitles drawn from a text, as the project asks for it, for the picture of the
    video format of the disc (1920 × 1080 or 1280 × 720): the height of the letters, their
    outline in proportion to it, their color, the distance to the edges, and the box behind them
    if there is one.

    ``track``: a subtitle track that has a color or a size of its own gets them in place of the
    disc's; the outline and the margins that go with the size follow it.
    """
    color = disc.subtitle_color
    size_choice = disc.subtitle_size
    if track is not None:
        color = color if track.color is None else track.color
        size_choice = size_choice if track.size is None else track.size
    fill = COLORS[color]
    font = disc.subtitle_font.strip()
    if disc.video_format is VideoFormat.HD_720:
        size = SIZES_720[size_choice]
        margin = MARGINS_720[disc.subtitle_margin]
        side = SIDE_MARGIN_720
    else:
        size = SIZES[size_choice]
        margin = MARGINS[disc.subtitle_margin]
        side = SIDE_MARGIN
    outline = size / OUTLINE_DIVISORS[disc.subtitle_outline]
    # What the outline has more than the usual one, in whole pixels: taken from the text area.
    extra = max(0, math.ceil(outline - size / OUTLINE_DIVISORS[SubtitleOutline.NORMAL]))
    # The box grows outward from the text area: the margins are the distance to the box, so the
    # text area is the padding further in. That is also room for the outline (which is less).
    padding = round(size * BOX_PADDING) if disc.subtitle_box else 0
    inset = max(extra, padding)
    width, height = disc.video_format.size
    return SubtitleStyle(
        size_px=size,
        outline_px=outline,
        margin_bottom=margin + inset,
        margin_top=margin + inset,
        margin_side=side + inset,
        fill=fill,
        frame_width=width,
        frame_height=height,
        box=padding,
        font_family=font,
    )


def _family(name: str) -> str:
    """A font family compared with another: without the foundry that Qt may append, in lower case,
    its spaces tidied.
    """
    return " ".join(_FOUNDRY.sub("", name).split()).casefold()


def installed(font: str, families: Collection[str]) -> bool:
    """Whether ``font`` is one of the ``families`` of the machine. Compared as the system does: the
    case of the letters does not matter, nor the foundry that Qt writes after a family that
    several foundries provide (``"Helvetica [Adobe]"``).
    """
    wanted = _family(font)
    return any(_family(each) == wanted for each in families)


def font_note(font: str, drawn: bool, families: InstalledFonts | None) -> str | None:
    """The warning for a font of the subtitles that the machine lacks, or ``None``.

    ``font``: ``DiscSettings.subtitle_font``; ``drawn``: the disc has at least one subtitle track
    that is drawn from a text (otherwise no font is used and the sentence would be noise);
    ``families``: what lists the fonts of the machine, called only when the answer depends on it —
    a project that names no font, or that draws no text, never asks —; ``None``: the machine
    cannot say, nothing is announced (as ``readable`` of the pipeline).
    """
    name = font.strip()
    if not name or not drawn or families is None or installed(name, families()):
        return None
    return tr(
        "La police des sous-titres « {font} » n'est pas installée sur cet appareil : les "
        "sous-titres dessinés à partir d'un texte seront écrits avec la police habituelle."
    ).format(font=name)
