"""Where the picture of a video goes in a button: one geometry for every way of drawing it.

A button that shows a video (``Button.thumbnail_title_id``) keeps the top 62 % of its content for
the picture and what is left, under it, for its label. Where its label is placed apart from the
picture (``Button.label_rect``, since 2.8.0), the picture takes the whole content, and the label
is written on a plate of its own (:func:`label_plate`), whose letters are shrunk to fit it. In a
button of another shape than a rectangle, the content is the room that the shape leaves inside
(:func:`bdstyler.models.shapes.content_box`), and the label may go below it or take room from the
picture, so that the shape does not cut it (where the shape puts the picture off the middle of the
button, the renderers write the label under it). The editor draws the real picture there,
the Qt and the Qt-free renderers draw the play sign where there is none, and the disc carries the
picture in the *background* of the menu while the same area of the three pictures of the button
is made transparent (a hole): the picture of the background and the hole must be the same
rectangle of whole pixels in the three states, and in both renderers. This module is the one
place that says where it is, so that nothing else works out the 62 %, the padding or the
rounding. It draws nothing and imports no Qt.

* :func:`thumbnail_layout`: the area of the picture and of the label as the painters have always
  drawn them (fractions of a pixel, so that a button without a picture is drawn byte for byte as
  before), and the rectangle of whole pixels that the picture and the hole take;
* :func:`label_for`: where a renderer writes the label once it has measured it with the font;
* :func:`label_plate`: where the plate of a label apart from the picture is, and its text;
* :func:`frame_fits`, :func:`frame_box`: whether a picture is the one for that rectangle, and
  where it goes in a button (the same test for pasting a picture and for punching its hole, so
  that they cannot disagree);
* :func:`frames_of`: the pictures that a menu is given, from those of a project;
* :func:`label_font`, :func:`fitting_size`, :func:`label_room`: the font that the label is drawn
  with, which is smaller than the font of the button when one line of it is higher than what a
  rectangle of its size leaves under the picture (a new button is 90 pixels high and its letters
  40: a label that was drawn at that size would have its bottom cut), whatever its shape;
* :func:`one_line_label`: whether that label is drawn on its first line only, which it is in those
  smaller letters;
* :func:`half_up`: the rounding of Qt, which Python's ``round`` is not (it takes ties to the even
  number).

Experimental: a thumbnail burned in the menu, and the large transparent area of the pictures of
its button, have not been tried on a player yet (since 2.2.0).

The padding is that of the *largest* border of the three states, so that the picture does not
move when the selection does. For the border that the buttons of every template have (at most 4
pixels) that is the padding of 8 pixels that they always had in every state; a button whose
border is wider than 4 pixels in one of its states has its picture, its play sign and its label
start a little further in, in all of them.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import replace
from typing import Final, NamedTuple, Protocol

from bdstyler.encoders.ffmpeg import Frame
from bdstyler.models import Button, ButtonState, ButtonStyle, FontStyle, ShapeKind
from bdstyler.models.shapes import (
    ROUNDED,
    box_outline,
    button_figure,
    content_box,
    inside_middle,
    shifted_toward,
)

__all__ = [
    "LINE_HEIGHT",
    "MIN_HEIGHT",
    "MIN_WIDTH",
    "Area",
    "Box",
    "LabelPlate",
    "MenuFrames",
    "ProjectFrames",
    "ThumbnailLayout",
    "estimated_plate_width",
    "estimated_width",
    "fits_lines",
    "fitting_size",
    "frame_box",
    "frame_fits",
    "frames_of",
    "half_up",
    "label_font",
    "label_for",
    "label_plate",
    "label_room",
    "layout_of",
    "one_line_label",
    "plate_height",
    "plate_pieces",
    "plate_text_area",
    "sign_is_cut",
    "smallest_plate_letters",
    "thumbnail_layout",
    "widest_border",
]

#: Whole pixels ``(left, top, right, bottom)``: the right and the bottom edge are not in it.
Box = tuple[int, int, int, int]
#: The picture of each button of a menu that has one, by the id of the button.
MenuFrames = Mapping[str, Frame]
#: The same for a project, by the id of the menu and the id of the button: the ids of two buttons
#: of two menus are not told apart by the button alone.
ProjectFrames = Mapping[tuple[str, str], Frame]

#: The least padding of a button, and what a border takes besides its own width: the room
#: between the edge of the button and what it holds.
_LEAST_PADDING: Final = 8.0
_BORDER_ROOM: Final = 4.0
#: The share of the content that the picture takes, and the gap between it and the label.
_SHARE: Final = 0.62
_GAP: Final = 4.0
#: Where a label may be wrapped, as the renderers wrap it (Qt, and ``_CUTS`` in ``raster.menus``):
#: after spaces, after a sign that joins two words such as a hyphen or a slash, around a dash, and
#: after each Chinese or Japanese character. Korean is wrapped at spaces only, as Qt wraps it (the
#: syllables, and the letters alone of U+3130 to U+318F).
_CUTS: Final = re.compile(
    r"(?<=[ \t])(?=[^ \t])|(?<=\w[-/!?\u2026|])(?=[^\W\d])|(?<=[\u2013\u2014])(?=[^ \t])|(?=\u2014)"
    r"|(?<=[\u2e80-\u312f\u3190-\u9fff\uf900-\ufaff\uff00-\uff60])"
)
#: On a plate, where Qt would not cut at one of :data:`_CUTS`, the text is not cut either, so that
#: no name takes a line more than counted. Qt wraps after any space, even before the "!" or "»"
#: of French. Between characters stuck together, it breaks as Unicode does: never before a closing
#: bracket or quote nor before one of these marks, and never after an opening bracket or quote.
_NEVER_FIRST: Final = (
    "!,./:;?\u037e\u0589\u05c6\u060c\u060d\u061b\u061d\u061e\u061f\u06d4\u07f8\u07f9"
    "\u0f0d\u0f0e\u0f0f\u0f10\u0f11\u0f14\u1802\u1803\u1808\u1809\u1944\u1945\u200b\u2044\u2060"
    "\u2762\u2763\u2cf9\u2cfe\u2e2e\u2e53\u2e54\u3001\u3002\ua60e\ua876\ua877\ufe10\ufe11\ufe12"
    "\ufe15\ufe16\ufe50\ufe52\ufe56\ufe57\ufeff\uff01\uff0c\uff0e\uff1f\uff61\uff64"
)
#: The spaces after which Qt wraps a line, and which it never puts at the start of one.
_SPACES: Final = (
    " \t\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2008\u2009\u200a\u200b\u205f\u3000"
)
#: No-break spaces and hyphen: a quote or a dash after one of them starts a word, as after a space.
_GLUE: Final = "\xa0\u2007\u2011\u202f"
#: Nor after these: the inverted marks of Spanish, the full-width dollar, which goes with what
#: follows it, and a sign of Malayalam written before its letter.
_NEVER_LAST: Final = "\xa1\xbf\u0d4e\u2e18\uff04"
#: Characters of the ranges of :data:`_CUTS` for Chinese and Japanese that Qt wraps as letters of
#: an alphabet: the hexagrams of the Yijing, and numbers on black squares.
_AS_A_LETTER: Final = frozenset(
    "\u3035" + "".join(map(chr, (*range(0x3248, 0x3250), *range(0x4DC0, 0x4E00))))
)
#: What Qt never puts at the start of a line stuck to the text before: the small kana and a few
#: letters of rare scripts, and those of :data:`_AS_A_LETTER` that are numbers.
_STUCK_BEFORE: Final = frozenset(
    "\u3041\u3043\u3045\u3047\u3049\u3063\u3083\u3085\u3087\u308e\u3095\u3096"
    "\u30a1\u30a3\u30a5\u30a7\u30a9\u30c3\u30e3\u30e5\u30e7\u30ee\u30f5\u30f6\u303c"
    "\u09f9\u19da"
    + "".join(map(chr, (*range(0x31F0, 0x3200), *range(0xFF67, 0xFF70), *range(0xAA40, 0xAA4C))))
    + "".join(map(chr, range(0x3248, 0x3250)))
)

#: The shapes whose room ends on a flat edge of the outline, which runs through the letters of a
#: label that goes further down.
_FLAT_FOOT: Final = (ShapeKind.ARROW, ShapeKind.CROSS, ShapeKind.SPEECH_BUBBLE)

#: How many times its size the line of a font is high: what one line of a label needs. An estimate,
#: a little more than Arial, Georgia and Times New Roman have (1.11 to 1.16), less than Verdana or
#: Segoe UI: nothing here measures a font, since a layout is the same for both renderers and for the
#: picture that is taken from the video. The renderers make up for a font that takes more in a shape
#: (:func:`label_for`).
LINE_HEIGHT: Final = 1.2

#: The smallest picture that is extracted: ``frame_command`` refuses a width under 2 pixels, and
#: a picture needs a row. A smaller area keeps the play sign and has no hole.
MIN_WIDTH: Final = 2
MIN_HEIGHT: Final = 1

#: Where a label drawn on one line ends: a line break, or a line or paragraph separator of Unicode.
_BREAKS: Final = re.compile("[\n\u2028\u2029]")
#: How many times the size of its letters the room under a picture has to be for two lines of a
#: label to be drawn: in a lower room they would be cut into their letters, and the label takes
#: one line. A little higher, two lines still lose some of their accents, tails and capitals.
_TWO_LINES: Final = 1.6
#: How wide a figure and an en dash are, in sizes of the font, in Liberation Sans, the font of
#: the phone, and in Arial: less than :func:`_letter_width` counts. A plate counts them so, or a
#: name with a range of years ("2019–2024"), where no line may end, would be cut or made smaller
#: for nothing: the computer checks its plates with Qt anyway.
_FIGURE_WIDTH: Final = 0.56
#: The smallest letters that a label on a plate is shrunk to, so that it fits: below that, it is
#: cut at the edge of its text area instead. Letters that are already smaller are not shrunk.
_SMALLEST_PLATE_LETTERS: Final = 12
#: The roundest corners of a plate, in pixels: with rounder ones, such as the pills that some
#: templates give their buttons, the first and last lines of a text that fills the plate would run
#: out of its outline.
_ROUNDEST_PLATE: Final = 16


class Area(NamedTuple):
    """A rectangle in the coordinates of the button, in pixels that may be fractions."""

    left: float
    top: float
    right: float
    bottom: float

    @property
    def width(self) -> float:
        return self.right - self.left

    @property
    def height(self) -> float:
        return self.bottom - self.top


class _Sized(Protocol):
    """What :func:`frame_fits` asks of a picture (:class:`~bdstyler.encoders.ffmpeg.Frame`)."""

    @property
    def width(self) -> int: ...

    @property
    def height(self) -> int: ...


class ThumbnailLayout(NamedTuple):
    """Where the parts of a button that shows a video are."""

    #: Where the play sign is drawn when there is no picture: the top 62 % of the content, in
    #: fractions of a pixel, as the painters have always taken it.
    sign: Area
    #: What the label has under it: from 4 pixels under the sign to the bottom of the content (in
    #: another shape than a rectangle, the width of a rectangle, and lower if the label needs it).
    label: Area
    #: The picture and its hole, in whole pixels: the sign area rounded half up, or ``None`` when
    #: it is smaller than :data:`MIN_WIDTH` x :data:`MIN_HEIGHT` (nothing is extracted, nothing
    #: is punched, the play sign stays).
    box: Box | None

    @property
    def label_top(self) -> float:
        """Where the label begins: 4 pixels under the sign."""
        return self.label.top

    @property
    def size(self) -> tuple[int, int] | None:
        """Width and height of the picture that fits :attr:`box`, ``None`` without a box."""
        if self.box is None:
            return None
        left, top, right, bottom = self.box
        return right - left, bottom - top


def half_up(value: float) -> int:
    """``value`` rounded to the nearest whole number, a half going up: how Qt rounds. (Python's
    ``round`` takes a half to the even number: 50.5 is 50 and 51.5 is 52.)
    """
    return math.floor(value + 0.5)


def widest_border(style: ButtonStyle) -> int:
    """The widest border of the three states of ``style``, in pixels: what the padding of the
    picture follows, and, with the radius, the outline that cuts the picture (the fill of the
    button, as it is with that border, which goes to the middle of it): the same in every state,
    so that the picture of the background, which the three states share, never shows beyond the
    border of any of them.
    """
    return max(style.for_state(state).border_width for state in ButtonState)


def sign_is_cut(button: Button, sign: Area) -> bool:
    """Whether the play sign, in the box ``sign``, goes beyond the round corners of ``button`` (a
    card rounded like a pill, a speech bubble with wide corners), past the edge of its fill under
    its widest border: both renderers then cut the sign to that edge and draw it under the border,
    as they do with a picture.
    """
    style, width, height = button.style, button.rect.width, button.rect.height
    border = widest_border(style)
    # the content box of any other shape, in which the sign is, is inside its edge
    if style.shape not in ROUNDED or style.corner_radius <= 0 or border >= min(width, height):
        return False
    if sign.right <= sign.left or sign.bottom <= sign.top:
        return False
    if style.shape is ShapeKind.RECTANGLE:
        half = border / 2
        edge = box_outline(half, half, width - half, height - half, style.corner_radius)
    else:
        edge = list(button_figure(style.shape, width, height, style.corner_radius, border).area)
    # the sign has round corners of its own, of 6 pixels
    drawn = box_outline(sign.left + 0.25, sign.top + 0.25, sign.right - 0.25, sign.bottom - 0.25, 6)
    return not all(_inside(x, y, edge) for x, y in drawn)


def _inside(x: float, y: float, outline: Sequence[tuple[float, float]]) -> bool:
    """Whether the point is inside the closed ``outline`` (the even-odd rule)."""
    inside = False
    for (x0, y0), (x1, y1) in zip(outline, [*outline[1:], outline[0]], strict=True):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


def thumbnail_layout(width: int, height: int, style: ButtonStyle) -> ThumbnailLayout:
    """The layout of a button of ``width`` x ``height`` pixels with the look ``style``.

    The padding is the same in the three states: that of the widest of their borders. It is taken
    inside the content box of the shape of the button (the whole of a rectangle). The label of
    another shape than a rectangle has the width that a rectangle gives it (see also
    :func:`layout_of`, which knows the label, and where it is).
    """
    padding = _padding(style)
    left, top, right, bottom = _padded_content(width, height, style)
    sign = Area(left, top, right, top + (bottom - top) * _SHARE)
    label = Area(left, sign.bottom + _GAP, right, bottom)
    if style.shape is not ShapeKind.RECTANGLE:
        label = Area(padding, label.top, width - padding, label.bottom)
    return ThumbnailLayout(sign, label, _whole_pixels(sign))


def _padding(style: ButtonStyle) -> float:
    return max(_LEAST_PADDING, widest_border(style) + _BORDER_ROOM)


def _padded_content(width: int, height: int, style: ButtonStyle) -> Area:
    """What the content box of the shape of a button leaves inside its padding."""
    padding = _padding(style)
    left, top, right, bottom = content_box(style.shape, width, height)
    return Area(left + padding, top + padding / 2, right - padding, bottom - padding / 2)


def _picture_alone(width: int, height: int, style: ButtonStyle) -> ThumbnailLayout:
    """The layout of a button whose label is apart from its picture (``Button.label_rect``): the
    picture takes the whole content, and nothing is left under it for a label (an empty label
    area at its bottom).
    """
    sign = _padded_content(width, height, style)
    label = Area(sign.left, sign.bottom, sign.right, sign.bottom)
    return ThumbnailLayout(sign, label, _whole_pixels(sign))


def _letter_width(letter: str) -> float:
    """About how wide ``letter`` is, in sizes of its font, and rather more than less: Arial and
    Liberation Sans, bold or not, are narrower for most letters. A label that takes more lines than
    counted covers the foot of its picture.
    """
    if letter in " !'()*,-./:;I[]ijl|":
        return 0.36
    if letter in "MWm@%\u2026\u2014\u0152\u00c6\u0153\u00e6":  # with the ellipsis, the long dash
        return 1.0
    # the wide letters of Cyrillic
    if letter in "\u0416\u0424\u0428\u0429\u042b\u042e\u0436\u0444\u0448\u0449\u044b\u044e":
        return 1.0
    if unicodedata.east_asian_width(letter) in ("W", "F"):
        return 1.0
    return 0.8 if letter.isupper() or letter in "w&" else 0.65


def estimated_width(text: str, size: float) -> float:
    """About how wide ``text`` is in a line, in pixels, at ``size`` (see :func:`_letter_width`)."""
    return sum(map(_letter_width, text)) * size


def _plate_letter_width(letter: str) -> float:
    """:func:`_letter_width` as a plate counts it: figures and en dashes as wide as they are."""
    return _FIGURE_WIDTH if letter in "0123456789\u2013" else _letter_width(letter)


def estimated_plate_width(text: str, size: float) -> float:
    """About how wide ``text`` is in a line of a plate, in pixels, at ``size``."""
    return sum(map(_plate_letter_width, text)) * size


def _is_hebrew(letter: str) -> bool:
    return "\u0590" <= letter <= "\u05ff" or "\ufb1d" <= letter <= "\ufb4f"


def _is_east_asian(letter: str) -> bool:
    return bool(letter) and unicodedata.east_asian_width(letter) in ("W", "F")


def _may_start_a_line(before: str, piece: str) -> bool:
    """Whether Qt may wrap a line between ``before``, what comes before in a paragraph, and
    ``piece``, a part of it that :data:`_CUTS` cuts off. Where in doubt, ``False``.
    """
    first = piece[:1]
    if not first or first in _SPACES:
        return False  # a space ends a line, it never starts one
    category = unicodedata.category
    if category(first)[0] == "M" or first in "\u200d\uff9e\uff9f":
        return False  # a mark is part of what comes before it
    last = before[-1:]
    if last and last in _SPACES:
        return True  # Qt wraps after any space
    # stuck together, as after a Chinese character
    follower = piece[1:2]
    # a closing quote ends a quotation, unless a letter follows it
    closing = category(first) == "Pf" and (
        follower in ("", " ", "\t") or category(follower)[0] == "P"
    )
    if closing or category(first) == "Pe" or first in _NEVER_FIRST:
        return False
    base = before  # the marks over a letter are part of it
    while base and category(base[-1])[0] == "M":
        base = base[:-1]
    last = base[-1:]
    if not last or last in _SPACES:  # nothing but marks, which stick to a space
        return False
    if "\u0e00" <= first <= "\u0e7f" or "\u0e00" <= last <= "\u0e7f":
        return False  # Thai, whose words Qt finds with a dictionary where there is one (Linux)
    if last in _AS_A_LETTER or last in _NEVER_LAST or category(last) == "Ps":
        return False
    opens = len(base) < 2 or base[-2] in _SPACES + _GLUE or category(base[-2]) in ("Ps", "Pi")
    # an opening quote, unless it closes one, as "\u201c" does in German
    if category(last) == "Pi" and opens:
        return False
    # a hyphen that starts a word, or a range of numbers ("2019\u20132024")
    if last in "\u2010\u2013" and (opens or first.isdigit()):
        return False
    if last == "/" and _is_hebrew(first):
        return False
    # Hebrew writes a hyphen after a letter of it, with the word that follows ("ה-DVD"), even
    # with a point or a mark of direction between them
    if last in "-\u2010\u2013" and not _is_hebrew(first):
        stem = base[:-1]
        while stem and category(stem[-1]) in ("Mn", "Mc", "Me", "Cf"):
            stem = stem[:-1]
        if _is_hebrew(stem[-1:]):
            return False
    if last == "\uff05" and first < "\u2e80":
        return False  # a full-width percent sign goes with a word after it
    if first == "\u2014":
        ending = category(last)
        return (
            base == before  # not after a mark, which may glue it
            and last not in "\u2014\u2e3a\u2e3b"
            and ((ending[0] in "LN" and ending != "Lm") or ending == "Pe" or last in "!?.,;:\u2026")
        )
    kind = category(first)
    if kind == "Ps":
        return True
    if kind == "Pi":  # Qt wraps before a quote between Chinese or Japanese characters
        return (
            category(last) != "Pe"  # not after a closing bracket or a full stop, though
            and last not in _NEVER_FIRST
            and _is_east_asian(last)
            and _is_east_asian(follower)
        )
    return kind[0] in "LN" and kind != "Lm" and first not in _STUCK_BEFORE


def plate_pieces(paragraph: str) -> list[str]:
    """``paragraph`` cut where a line of a plate may end: at :data:`_CUTS`, where Qt cuts too."""
    pieces: list[str] = []
    for piece in _CUTS.split(paragraph):
        if pieces and not _may_start_a_line(pieces[-1], piece):
            pieces[-1] += piece
        else:
            pieces.append(piece)
    return pieces


def _lines_of(
    text: str,
    size: float,
    width: float,
    cut: Callable[[str], list[str]] = _CUTS.split,
    letter: Callable[[str], float] = _letter_width,
) -> int:
    """How many lines ``text`` takes once wrapped to ``width``, as the renderers wrap it, by the
    widths that ``letter`` gives, each paragraph cut into pieces by ``cut``.
    """
    count = 0
    for paragraph in text.split("\n"):
        count += 1
        line = ""  # what the current line holds
        for piece in cut(paragraph):
            longer = line + piece
            if line and sum(map(letter, longer.rstrip())) * size > width:
                count += 1
                longer = piece
            line = longer
    return count


def _made_taller(label: Area, padding: float, height: int, wanted: float) -> Area:
    """``label``, made ``wanted`` pixels tall in a button ``height`` pixels high if it is lower: it
    then goes further down, as far as the padding of the button allows, and if that is not enough
    further up. Lines that a rectangle of the size of the button cannot hold either get the room
    that the rectangle gives them, so that they are cut as they are there.
    """
    lowest = height - padding / 2
    of_a_rectangle = (height - padding) * (1 - _SHARE) - _GAP
    if wanted > max(lowest - label.top, of_a_rectangle):
        wanted = of_a_rectangle
    if wanted <= label.height:
        return label
    top = min(label.top, lowest - wanted)
    return label._replace(top=top, bottom=top + wanted)


def _with_room_for_the_label(layout: ThumbnailLayout, button: Button) -> ThumbnailLayout:
    """The layout of a button of another shape than a rectangle, whose content box may leave the
    label less room than its lines take. The label then goes further down, as far as the padding
    of the button allows, and if that is not enough the picture is made lower
    (:func:`_made_taller`): a shape never cuts a label that a rectangle shows. Where that would
    take the label across a flat edge of the shape (:data:`_FLAT_FOOT`), the picture is made lower
    first.
    """
    if not one_line_text(button.label):  # nothing that shows: no room to take
        return layout
    padding, height = _padding(button.style), button.rect.height
    width = max(button.rect.width - 2 * padding, 1.0)
    size = label_font(button).size  # what the renderers draw it with
    lines = 1 if one_line_label(button) else _lines_of(button.label, size, width)
    wanted = lines * LINE_HEIGHT * size
    label = _made_taller(layout.label, padding, height, wanted)
    if label == layout.label:
        return layout
    if button.style.shape in _FLAT_FOOT:
        # inside the shape, unless the picture would lose more than half of its height
        top = layout.label.bottom - label.height
        if top - _GAP - layout.sign.top >= layout.sign.height / 2:
            label = layout.label._replace(top=top)
    sign = layout.sign
    # the sign ends above the label; there is none rather than one upside down
    sign = sign._replace(bottom=max(min(sign.bottom, label.top - _GAP), sign.top))
    return ThumbnailLayout(sign, label, _whole_pixels(sign))


def label_for(button: Button, layout: ThumbnailLayout, taken: float, widest: float) -> Area:
    """Where a renderer writes the label of ``button``, ``layout`` being its layout, ``taken``
    what its lines take with the font and ``widest`` how wide the widest of them is. The layout
    counts them without the fonts, which depend on the computer: in another shape than a
    rectangle, where the font takes more than counted, the label box is made as tall as the lines,
    up to what a rectangle gives them. The picture keeps its box, which was taken for it: such a
    label covers its foot rather than being cut.

    Where the shape puts the picture off the middle of the button (an arrow, a narrow chevron),
    the box is also moved sideways under it; further if the widest line would cross the outline
    there and can be inside it (:func:`bdstyler.models.shapes.inside_middle`), as far as that line
    keeps the padding.
    """
    if button.style.shape is ShapeKind.RECTANGLE:
        return layout.label
    padding, rect = _padding(button.style), button.rect
    label = _made_taller(layout.label, padding, rect.height, taken)
    centre, half = (label.top + label.bottom) / 2, min(taken, label.height) / 2
    under = (layout.sign.left + layout.sign.right) / 2
    rows = (centre - half, centre + half)
    middle = inside_middle(
        button.style.shape, rect.width, rect.height, under, rows, widest, padding
    )
    left, right = shifted_toward(label.left, label.right, middle, widest)
    return label._replace(left=left, right=right)


def _whole_pixels(area: Area) -> Box | None:
    """``area`` rounded half up to whole pixels, ``None`` if what is left is too small to hold a
    picture (or if the area is upside down: a button smaller than its padding).
    """
    left, top, right, bottom = (half_up(edge) for edge in area)
    if right - left < MIN_WIDTH or bottom - top < MIN_HEIGHT:
        return None
    return left, top, right, bottom


def frame_fits(frame: _Sized, layout: ThumbnailLayout) -> bool:
    """Whether ``frame`` is a picture for the box of ``layout``: exactly its size. One that is
    not (the button was resized since, or it has no box) is not drawn and gets no hole.
    """
    return layout.size == (frame.width, frame.height)


def layout_of(button: Button) -> ThumbnailLayout | None:
    """The layout of ``button`` if it shows a video, ``None`` for a button that does not: that
    of :func:`thumbnail_layout`, which in another shape than a rectangle leaves the label the
    room it needs.
    """
    if button.thumbnail_title_id is None:
        return None
    width, height, style = button.rect.width, button.rect.height, button.style
    apart = button.label_rect is not None
    layout = (_picture_alone if apart else thumbnail_layout)(width, height, style)
    if apart or style.shape is ShapeKind.RECTANGLE:
        return layout
    return _with_room_for_the_label(layout, button)


class LabelPlate(NamedTuple):
    """The plate of a label placed apart from the picture of its button (since 2.8.0)."""

    #: The plate, in the coordinates of the button (from the corner of its picture box: a plate
    #: left of the box or above it has negative ones). It is drawn as a rectangle button: the fill
    #: of the state, its border, round corners of :attr:`radius`.
    box: Area
    #: Where the label is written in it, centred: inside the padding of the widest of the borders
    #: of the three states (so it does not move with the selection), half of it above and below.
    #: ``None`` when the plate is too small to hold a pixel of text.
    text: Area | None
    #: The radius of its round corners: that of the button, at most :data:`_ROUNDEST_PLATE`.
    radius: int


def label_plate(button: Button) -> LabelPlate | None:
    """The plate of the label of ``button``, if it is placed apart from the picture of its video
    (:attr:`~bdstyler.models.Button.label_rect`) and there is something to write: ``None`` for a
    label inside the box of its button, and for an empty one, which has no plate.
    """
    label = button.label_rect
    if label is None or button.thumbnail_title_id is None or not one_line_text(button.label):
        return None
    box = Area(label.x, label.y, label.x + label.width, label.y + label.height)
    radius = min(button.style.corner_radius, _ROUNDEST_PLATE)
    return LabelPlate(box, plate_text_area(button), radius)


def plate_height(button: Button, lines: int) -> int:
    """How high a plate is that holds ``lines`` lines of the label of ``button``, apart from its
    picture, in its letters.
    """
    return math.ceil(lines * LINE_HEIGHT * button.font.size + _padding(button.style))


def plate_text_area(button: Button) -> Area | None:
    """Where the text of a label apart is written, on a plate at ``Button.label_rect`` (from the
    corner of the picture box), whatever it says: see :class:`LabelPlate`. ``None`` for a label
    inside the box of its button, and for a plate too small to hold a pixel of text.
    """
    label = button.label_rect
    if label is None or button.thumbnail_title_id is None:
        return None
    padding = _padding(button.style)
    area = Area(
        label.x + padding,
        label.y + padding / 2,
        label.x + label.width - padding,
        label.y + label.height - padding / 2,
    )
    return area if area.width >= 1 and area.height >= 1 else None


def fits_lines(text: str, width: float, lines: int, measure: Callable[[str], float]) -> bool:
    """Whether ``text``, wrapped to ``width`` as a plate wraps it (:func:`plate_pieces`), by the
    widths that ``measure`` gives, takes at most ``lines`` lines, none of its pieces being wider
    than ``width``.
    """
    count = 0
    for paragraph in text.split("\n"):
        count += 1
        line = ""  # what the current line holds
        for piece in plate_pieces(paragraph):
            if measure(piece.rstrip()) > width:
                return False
            longer = line + piece
            if line and measure(longer.rstrip()) > width:
                count += 1
                longer = piece
            line = longer
    return count <= lines


def smallest_plate_letters(button: Button) -> int:
    """The size below which the letters of the label of ``button`` on its plate are not made
    smaller."""
    return min(button.font.size, _SMALLEST_PLATE_LETTERS)


def _plate_font(button: Button) -> FontStyle:
    """The font of a label on its plate: that of the button, its letters shrunk until the lines
    of the label, wrapped, fit its text area, and so does its widest piece that cannot be cut
    (both by the estimates of :func:`_plate_letter_width`), down to
    :data:`_SMALLEST_PLATE_LETTERS`: what does not fit even then is cut at the text area.
    """
    plate = label_plate(button)
    if plate is None or plate.text is None:
        return button.font
    low = smallest_plate_letters(button)
    high = button.font.size
    while low < high:  # what fits at a size fits at any smaller one
        middle = (low + high + 1) // 2
        if _fits(button.label, middle, plate.text.width, plate.text.height):
            low = middle
        else:
            high = middle - 1
    return button.font if low == button.font.size else replace(button.font, size=low)


def _fits(text: str, size: float, width: float, height: float) -> bool:
    """Whether the lines of ``text``, wrapped to ``width`` as a plate wraps it, fit ``height`` at
    ``size``, and none of its pieces is wider alone than ``width``.
    """
    lines = _lines_of(text, size, width, plate_pieces, _plate_letter_width)
    if lines * LINE_HEIGHT * size > height:
        return False
    return all(
        estimated_plate_width(piece.rstrip(), size) <= width
        for paragraph in text.split("\n")
        for piece in plate_pieces(paragraph)
    )


def fitting_size(room: float) -> int:
    """The largest size of letters, in pixels, whose line is no higher than ``room``: at least 1."""
    return max(1, int(room / LINE_HEIGHT))


def label_room(width: int, height: int, style: ButtonStyle) -> float:
    """What a rectangle of ``width`` x ``height`` pixels with the look ``style`` leaves its label
    under the picture: what the letters of a video button are fitted to (:func:`label_font`),
    whatever its shape.
    """
    rectangle = replace(style, shape=ShapeKind.RECTANGLE)
    return thumbnail_layout(width, height, rectangle).label.height


def label_font(button: Button) -> FontStyle:
    """The font that the label of ``button`` is drawn with, by both renderers.

    That of the button, as it is. Except under a picture: the label of a button that shows a video
    has only what is left under the picture, and when one line of its letters is higher than that
    (the letters of a new button are 40 pixels in a button that is 90 high, which leaves 27), they
    are drawn as large as that room takes, so that the bottom of the label is not cut. A button of
    another shape than a rectangle has the letters of a rectangle of its size, and its layout makes
    the room for them (:func:`layout_of`): it shows what that rectangle shows. The font of the
    button itself is not changed: it comes back when the button shows no video, or when it is made
    higher. Only the height is looked at for the size: a label that is too wide wraps, as it does
    in any button, except where the room is too low for two lines of its letters, where it stops
    after its first line (:func:`one_line_label`); the chapter menus elide theirs.

    A label apart from the picture is fitted to its plate instead (:func:`_plate_font`).
    """
    if button.thumbnail_title_id is None:
        return button.font
    if button.label_rect is not None:
        return _plate_font(button)
    room = label_room(button.rect.width, button.rect.height, button.style)
    size = min(button.font.size, fitting_size(room))
    return button.font if size == button.font.size else replace(button.font, size=size)


def one_line_label(button: Button) -> bool:
    """Whether the label of ``button`` is drawn on one line only, the first of its wrapped text
    (:func:`one_line_text`): when it shows a video and the room that a rectangle of its size leaves
    its label under the picture (:func:`label_room`, whatever its shape) is less than 1.6 times as
    high as its letters are large, as it always is for the letters that :func:`label_font` made
    smaller. The two lines of a label that wraps would be cut there. Any other label wraps as it
    does in any button, and so does a label on a plate apart from the picture.
    """
    if button.thumbnail_title_id is None or button.label_rect is not None:
        return False
    room = label_room(button.rect.width, button.rect.height, button.style)
    return room < _TWO_LINES * label_font(button).size


def one_line_text(label: str) -> str:
    """What a label drawn on one line (:func:`one_line_label`) is made of: the first of its lines
    that shows something (not only spaces and invisible characters, such as the byte order mark),
    from its first character that does (a space or an invisible character before it, such as a
    zero-width space, could take a line of its own when wrapped, and the line drawn would be
    blank), its tabs and carriage returns read as spaces and without its soft hyphens, so that both
    renderers, and Qt when it measures and when it draws, read it alike.
    """
    text = label.replace("\r\n", "\n").replace("\r", " ").replace("\t", " ").replace("\xad", "")
    lines = (line[_first_shown(line) :] for line in _BREAKS.split(text))
    return next((line for line in lines if line), "")


def _first_shown(line: str) -> int:
    """The place of the first character of ``line`` that draws something (not a space, nor an
    invisible format character), the length of the line without one.
    """
    return next(
        (
            place
            for place, character in enumerate(line)
            if not character.isspace() and unicodedata.category(character) != "Cf"
        ),
        len(line),
    )


def frame_box(button: Button, frame: Frame | None) -> Box | None:
    """Where ``frame`` goes in ``button``, in whole pixels from its corner: its box, if the button
    shows a video and ``frame`` is the picture for that box. ``None`` for no picture, a picture of
    another size, a button that shows no video and a box that is too small: nothing is drawn, no
    hole is punched, and the play sign is what the button shows.
    """
    layout = layout_of(button)
    if frame is None or layout is None or not frame_fits(frame, layout):
        return None
    return layout.box


def frames_of(
    frames: ProjectFrames | None, menu_id: str, planned: Iterable[str]
) -> dict[str, Frame]:
    """The pictures of the buttons of the menu ``menu_id`` that are in ``planned`` (the ones that
    are burned), by the id of the button: what the renderers of a menu are given.
    """
    if not frames:
        return {}
    wanted = set(planned)
    return {
        button_id: frame
        for (menu, button_id), frame in frames.items()
        if menu == menu_id and button_id in wanted
    }
