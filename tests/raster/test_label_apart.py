"""A label apart from the video picture of its button, drawn by Qt and without it (issue #47):
the pictures of its three states are those of its footprint, transparent beside the picture and
the plate of the label, which holds the text; the video is in the box of the picture only.
"""

from __future__ import annotations

import itertools
import math
import sys
import unicodedata
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QRectF, QSizeF, QTextBoundaryFinder
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QPainter,
    QTextLayout,
    QTextOption,
)

from bdstyler.bdmv.plan import compile_project
from bdstyler.core import thumbnail_area
from bdstyler.core.chapter_menus import ChapterMenuOptions, chapter_pages
from bdstyler.core.thumbnail_area import (
    label_font,
    label_plate,
    layout_of,
    plate_pieces,
    plate_text_area,
)
from bdstyler.gui import menu_raster, painting
from bdstyler.gui.chapter_menu_ops import qt_measure
from bdstyler.models import (
    RGBA,
    Button,
    ButtonState,
    ButtonStyle,
    Chapter,
    FontStyle,
    Project,
    Rect,
    StateStyle,
    Title,
)
from bdstyler.raster import RasterError, menus

from .test_menus import difference, project_with
from .thumbnail_support import gradient

#: A video button of 320 × 180, in the middle of the menu.
PICTURE = Rect(800, 450, 320, 180)
#: Its label, from its corner, on each side of the picture, and one away from it at an angle.
SIDES = {
    "below": Rect(0, 188, 320, 60),
    "above": Rect(0, -68, 320, 60),
    "right": Rect(328, 0, 200, 180),
    "left": Rect(-208, 0, 200, 180),
    "corner": Rect(200, 190, 240, 70),
}
#: Each state its own fill, border and text color, opaque: what is where is told by the color.
STYLE = ButtonStyle(
    corner_radius=0,
    normal=StateStyle(
        fill="#102030FF", border_color="#405060FF", border_width=4, text_color="#F0F0F0FF"
    ),
    selected=StateStyle(
        fill="#203040FF", border_color="#FFCC00FF", border_width=4, text_color="#00FF00FF"
    ),
    activated=StateStyle(
        fill="#304050FF", border_color="#FF0000FF", border_width=4, text_color="#00FFFFFF"
    ),
)


def apart(side: str, label: str = "Le grand départ") -> Button:
    """A video button with its label at ``side``, in the letters that both renderers have."""
    font = FontStyle(family="Liberation Sans", size=36)
    button = Button(label=label, rect=PICTURE, style=STYLE, font=font, label_rect=SIDES[side])
    button.thumbnail_title_id = "film"
    return button


def project_of(button: Button) -> Project:
    project = project_with(button)
    button.thumbnail_title_id = project.titles[0].id
    return project


def qt_picture(button: Button, state: ButtonState, hole: bool = True) -> QImage:
    return menu_raster.render_button(button, state, hole=hole)


def our_picture(button: Button, state: ButtonState, fonts: Path, hole: bool = True) -> QImage:
    canvas = menus.draw_button(button, state, fonts, hole=hole)
    pixels = canvas.rgba()
    image = QImage(pixels, canvas.width, canvas.height, QImage.Format.Format_RGBA8888)
    return image.copy().convertToFormat(QImage.Format.Format_ARGB32)


def at(button: Button, image: QImage, x: int, y: int) -> tuple[int, int, int, int]:
    """The pixel of ``image``, a picture of ``button``, at (``x``, ``y``) on the menu."""
    whole = button.footprint()
    color = image.pixelColor(x - whole.x, y - whole.y)
    return (color.red(), color.green(), color.blue(), color.alpha())


def plate_on_menu(button: Button) -> Rect:
    plate = label_plate(button)
    assert plate is not None
    left, top, right, bottom = plate.box
    return Rect(button.rect.x + left, button.rect.y + top, right - left, bottom - top)


def outside(button: Button) -> list[tuple[int, int]]:
    """Points of the footprint that are neither in the picture box nor on the plate."""
    whole, plate = button.footprint(), plate_on_menu(button)
    corners = [
        (whole.x, whole.y),
        (whole.right - 1, whole.y),
        (whole.x, whole.bottom - 1),
        (whole.right - 1, whole.bottom - 1),
    ]
    return [
        (x, y)
        for x, y in corners
        if not any(r.x <= x < r.right and r.y <= y < r.bottom for r in (button.rect, plate))
    ]


@pytest.mark.parametrize("side", SIDES)
def test_each_picture_is_of_the_footprint(fonts: Path, side: str) -> None:
    button = apart(side)
    whole = button.footprint()
    for state in ButtonState:
        assert qt_picture(button, state).size().toTuple() == (whole.width, whole.height)
        canvas = menus.draw_button(button, state, fonts)
        assert (canvas.width, canvas.height) == (whole.width, whole.height)
        assert (canvas.left, canvas.top) == (whole.x - PICTURE.x, whole.y - PICTURE.y)


@pytest.mark.parametrize("side", SIDES)
def test_the_plate_and_the_picture_are_where_they_say(fonts: Path, side: str) -> None:
    button = apart(side)
    plate = plate_on_menu(button)
    label = button.active_label()
    assert plate == label  # inside the menu: the plate is the label
    for state in ButtonState:
        style = STYLE.for_state(state)
        for image in (qt_picture(button, state), our_picture(button, state, fonts)):
            fill, edge = RGBA.from_hex(style.fill), RGBA.from_hex(style.border_color)
            # inside the border of the plate, at its corners, then on its border
            assert at(button, image, plate.x + 6, plate.y + 6) == tuple(fill)
            assert at(button, image, plate.x + 1, plate.y + plate.height // 2) == tuple(edge)
            # the video is elsewhere: a hole in the picture box
            middle = (PICTURE.x + PICTURE.width // 2, PICTURE.y + PICTURE.height // 2)
            assert at(button, image, *middle)[3] == 0
            for x, y in outside(button):
                assert at(button, image, x, y)[3] == 0, (x, y)
            text = QColor(*RGBA.from_hex(style.text_color)).rgba()
            written = {
                image.pixel(x - button.footprint().x, y - button.footprint().y)
                for x in range(plate.x + 8, plate.right - 8)
                for y in range(plate.y + 8, plate.bottom - 8)
            }
            assert text in written


def test_outside_is_not_empty_for_a_label_at_an_angle() -> None:
    assert outside(apart("corner"))  # so that the test above tests what is between them


CORE_TEXT = pytest.mark.skipif(
    sys.platform == "darwin",
    reason="Qt lays text out through Core Text on macOS: other line heights than on Windows "
    "and Linux, which the phone follows",
)


@CORE_TEXT
@pytest.mark.parametrize(
    "label",
    [
        "Un nom de chapitre assez long pour tenir sur deux lignes",
        # French writes a space before these marks, after which Qt wraps as after any other
        "Mamie : bravo ! Papi ? Parfait ; merveilleux ! Superbe ?",
        # where Qt does not cut, between the two years of a range, the phone does not either
        "Souvenirs de vacances 2019–2024, puis les années 2010–2018",
    ],
)
@pytest.mark.parametrize("side", SIDES)
def test_both_draw_the_same(fonts: Path, side: str, label: str) -> None:
    button = apart(side, label)
    for state in ButtonState:
        pair = (qt_picture(button, state), our_picture(button, state, fonts))
        assert difference(pair, 1) < 0.03, state
        assert difference(pair, 96) == 0, state


@CORE_TEXT
def test_both_leave_a_range_of_years_whole_on_a_small_plate(fonts: Path) -> None:
    # Qt does not cut between the two years: on a plate too narrow for them, one line cut
    button = apart("below", "2019–2024")
    button.label_rect = Rect(0, 188, 72, 100)
    plate = plate_on_menu(button)
    for image in (
        qt_picture(button, ButtonState.NORMAL),
        our_picture(button, ButtonState.NORMAL, fonts),
    ):
        rows = [
            y
            for y in range(plate.y, plate.bottom)
            if any(at(button, image, x, y)[0] > 128 for x in range(plate.x, plate.right))
        ]
        assert rows and rows[-1] - rows[0] < 14  # one line of the smallest letters, 12 pixels


def plate_ink(button: Button, fonts: Path) -> tuple[list[int], list[int]]:
    """The columns and the rows of the plate of ``button`` that have light ink, on the phone."""
    plate = plate_on_menu(button)
    image = our_picture(button, ButtonState.NORMAL, fonts)
    inside = 5  # past the border
    points = [
        (x, y)
        for x in range(plate.x + inside, plate.right - inside)
        for y in range(plate.y + inside, plate.bottom - inside)
        if at(button, image, x, y)[0] > 128
    ]
    return sorted({x for x, _ in points}), sorted({y for _, y in points})


@pytest.mark.parametrize(
    ("label", "size", "plate"),
    [("\u25b6 2019\u20132024", 40, (260, 56)), ("2019 \u2192 2024", 36, (200, 60))],
)
def test_the_phone_shrinks_what_liberation_draws_wider_than_counted(
    fonts: Path, label: str, size: int, plate: tuple[int, int]
) -> None:
    # the phone draws "\u25b6" as a wider "\u25ba", and the core counts an arrow too narrow: without
    # shrinking the letters, the second line of the label would be under the plate
    button = apart("below", label)
    button.font = replace(button.font, size=size)
    button.label_rect = Rect(0, 188, *plate)
    columns, rows = plate_ink(button, fonts)
    assert columns[-1] - columns[0] > plate[0] * 0.75  # all of it
    assert rows[-1] - rows[0] < 32  # on one line


def test_the_phone_breaks_a_word_wider_than_its_plate_where_qt_does(fonts: Path) -> None:
    # "Dépenses–€1500" is one piece for the core, wider than the plate even in its smallest letters:
    # Qt breaks it after the dash, so the phone does too
    button = apart("below", "Dépenses\u2013\u20ac1500")
    button.label_rect = Rect(0, 188, 90, 120)
    columns, rows = plate_ink(button, fonts)
    assert rows[-1] - rows[0] > 18  # two lines
    assert columns[0] > plate_on_menu(button).x + 5  # not clipped at the sides


@pytest.mark.parametrize(
    ("text", "pieces"),
    [
        # as Qt cuts: after a dash before a sign, and before an em dash after "%"
        ("Dépenses\u2013\u20ac1500", ["Dépenses\u2013", "\u20ac1500"]),
        ("100%\u2014Vacances", ["100%", "\u2014", "Vacances"]),
        ("Aniversario\u2013\u00bfSorpresa?", ["Aniversario\u2013", "\u00bfSorpresa?"]),
        ("C#\u2014niveau", ["C#", "\u2014", "niveau"]),
        ("\u20132024", ["\u2013", "2024"]),
        # not in a range, not after a dash that starts a word, nor after a no-break space
        ("9h\u201317h", ["9h\u201317h"]),
        ("\u2013Vacances (1999\u2013)", ["\u2013Vacances ", "(1999\u2013)"]),
        ("\u2013\u2192fin", ["\u2013\u2192fin"]),
        ("a\xa0\u2013#3", ["a\xa0\u2013#3"]),
        ("a\xa0\u20135", ["a\xa0\u2013", "5"]),
        ("Été\xa0\u2014 2024", ["Été\xa0\u2014 ", "2024"]),
    ],
)
def test_the_phone_cuts_a_piece_too_wide_only_where_qt_does(
    fonts: Path, text: str, pieces: list[str]
) -> None:
    painter = menus._Painter(1, 1, fonts)  # a plate of 1 pixel: every piece is too wide for it
    assert painter.plate_cut(FontStyle(size=40), 1.0)(text) == pieces


@pytest.mark.parametrize(
    ("text", "plate"),
    [
        # Liberation has no Japanese: refused wherever it is, so that no letter goes missing
        # without a word, on a plate or under a picture (where only the first line is shown)
        ("Mon voisin Totoro \u3068\u306a\u308a\u306e\u30c8\u30c8\u30ed", None),
        ("Les belles images de nos vacances en famille \u5199\u771f", Rect(0, 188, 160, 30)),
        ("Film" + "\n" * 7 + "\u6620", Rect(0, 188, 320, 56)),
    ],
)
def test_the_phone_refuses_a_letter_that_it_lacks(
    fonts: Path, text: str, plate: Rect | None
) -> None:
    button = Button(label=text, rect=Rect(100, 100, 500, 180), font=FontStyle(size=40))
    button.thumbnail_title_id = "film"
    button.label_rect = plate
    with pytest.raises(RasterError):
        menus.draw_button(button, ButtonState.NORMAL, fonts)


def test_a_chapter_name_with_a_range_of_years_stays_whole(fonts: Path) -> None:
    # no line ends inside the range, so what counts is its width, not a letter's on average
    names = ["Highlights (2019–2024)", "The beach"]
    title = Title(
        name="Film",
        source_path=Path("film.mkv"),
        chapters=[Chapter(time_ms=i * 10_000, name=name) for i, name in enumerate(names)],
    )
    project = Project.new("Pages")
    font = FontStyle(family="Liberation Sans", size=40)
    project.main_menu().elements.append(Button(label="Lecture", font=font))
    project.add_title(title)
    options = ChapterMenuOptions(
        columns=4, rows=3, thumbnails=True, label_place="right", standalone=True
    )
    pages = chapter_pages(project, title.id, options, measure=qt_measure())
    buttons = [b for page in pages for b in page.buttons() if b.label_rect is not None]
    assert [b.label for b in buttons] == names


#: A character of the Basic Multilingual Plane where the braces are, stuck to others or apart
#: from them, before and after them.
CONTEXTS = [
    *("中{}", "中 {}", "{}中", "{} 中", "中{}中", "中{}{}中", "中 {}{} 中", "。{}", "{}。"),
    *("（{}", "「{}", "“{}", "{}1中", "a{}", "a {}", "{} a", "a {} b", "1{}", "x {}a"),
    *("a-{}", "a/{}", "a!{}", "a…{}", "—{}", "–{}", "x —{}", "x–{}", "{}—", "x{}—", "x{} —"),
    "„a{} b",
    "{}“中",
]


#: The spaces after which Qt wraps a line.
SPACES = " \t\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2008\u2009\u200a\u200b\u205f\u3000"


def boundaries(text: str) -> Iterator[int]:
    """The line boundaries of Unicode, as Qt finds them."""
    finder = QTextBoundaryFinder(QTextBoundaryFinder.BoundaryType.Line, text)
    finder.toStart()
    while (end := finder.toNextBoundary()) != -1:
        yield end


def qt_ends(text: str) -> set[int]:
    """Where a layout of Qt may end a line of ``text``: at the boundaries of Unicode, and after
    any space. A real layout is not asked: what it does with the letters of a script depends on
    the fonts that are there.
    """
    return {*boundaries(text), *(at + 1 for at, char in enumerate(text) if char in SPACES)}


@pytest.mark.parametrize("context", CONTEXTS)
def test_a_plate_is_cut_only_where_qt_cuts(context: str) -> None:
    # A plate counts its lines by these pieces: were Qt to refuse one of their cuts, a name would
    # take a line more than counted, and lose it
    wrong = []
    for code in range(0x20, 0x10000):
        char = chr(code)
        # what no name holds: controls, private and unused codes, the byte order mark
        if unicodedata.category(char) in ("Cc", "Cn", "Co", "Cs", "Zl", "Zp") or char == "\ufeff":
            continue
        text = context.replace("{}", char)
        cuts = set(itertools.accumulate(map(len, plate_pieces(text)[:-1]))) - {0}
        if not cuts <= qt_ends(text):
            wrong.append(text)
    assert not wrong, (len(wrong), wrong[:10], wrong[-10:])


@pytest.mark.parametrize(
    "text",
    [
        "La plage et la mer : quel bonheur ! « Enfin » ; oui ?",
        "Er sagte „Nein“ am Abend – 2019–2024, so/so…",
        "第三章：北京到上海的高铁旅行（五月），全程记录！",
        "おもいでアルバム、ちょっとコーヒー。",
    ],
)
def test_the_pieces_of_a_plate_are_where_a_layout_wraps(qapp: object, text: str) -> None:
    option = QTextOption()
    option.setWrapMode(QTextOption.WrapMode.WordWrap)
    layout = QTextLayout(text, painting.make_font(FontStyle()))
    layout.setTextOption(option)
    layout.beginLayout()
    starts = []
    while (line := layout.createLine()).isValid():
        line.setLineWidth(1)  # a line for each piece that cannot be cut
        starts.append(line.textStart())
    layout.endLayout()
    assert starts == [0, *itertools.accumulate(map(len, plate_pieces(text)[:-1]))]


def ink(button: Button, image: QImage) -> int:
    """How many pixels of the plate are lighter than its fill: the letters."""
    plate = plate_on_menu(button)
    return sum(
        at(button, image, x, y)[0] > 128  # white letters on a dark fill
        for x in range(plate.x, plate.right)
        for y in range(plate.y, plate.bottom)
    )


def test_a_font_with_taller_lines_than_counted_is_not_cut(
    qapp: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Segoe UI takes 1.33 times its size a line, more than the 1.2 that a plate is fitted by;
    # here the count is made smaller than the line of whatever font the machine has, instead
    font = FontStyle(family="Liberation Sans", size=36)
    line = QFontMetricsF(painting.make_font(font)).lineSpacing() / font.size
    counted = 0.75 * line
    for module in (thumbnail_area, painting):
        monkeypatch.setattr(module, "LINE_HEIGHT", counted)
    words = "HHHHHHH HHHHHHH HHHHHHH"  # a line each
    padding = 8  # of a border of 4 pixels
    just = Rect(0, 188, 240, math.ceil(3 * counted * font.size) + padding)
    button = apart("below", words)
    button.font = font
    found = []
    for label_rect in (just, replace(just, height=4 * just.height)):
        button.label_rect = label_rect
        found.append(ink(button, qt_picture(button, ButtonState.NORMAL)))
    assert found[1] > 0 and found[0] >= 0.95 * found[1]


@pytest.mark.parametrize("leading, spread", [(-1.0, False), (0.0, False), (6.0, True)])
def test_the_room_that_a_font_adds_between_its_lines_counts(
    qapp: object, monkeypatch: pytest.MonkeyPatch, leading: float, spread: bool
) -> None:
    # Nirmala Text and Gabriola add some, which drawText keeps: lines of 40 are then 46 apart
    class Metrics:
        def __init__(self, *args: object) -> None:
            pass

        def leading(self) -> float:
            return leading

    monkeypatch.setattr(painting, "QFontMetricsF", Metrics)
    line = SimpleNamespace(height=lambda: 40.0)
    assert painting._spread([line], QFont(), 43.2, QImage()) is spread  # type: ignore[list-item]
    # and the painter then sets the lines of a plate as far apart as they were counted
    image = QImage(320, 200, QImage.Format.Format_ARGB32)
    painter = QPainter(image)
    area = QRectF(0, 0, 320, 200)
    close = painting._paint_close_lines(
        painter, area, "un deux", painting.make_font(FontStyle(size=36)), 43.2, area
    )
    painter.end()
    assert close is spread


def test_a_plate_holds_only_what_drawtext_sets_inside_it(
    qapp: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    # drawText starts each line on a whole pixel: SimSun takes a few more than its lines add up to
    button = apart("below", "un deux")
    area, image = QRectF(0, 0, 300, 200), QImage(8, 8, QImage.Format.Format_ARGB32)
    assert painting._plate_holds(button, label_font(button), area, image)
    monkeypatch.setattr(painting, "_label_size", lambda *args, **kwargs: QSizeF(100, 201))
    assert not painting._plate_holds(button, label_font(button), area, image)


def test_a_font_wider_than_estimated_is_drawn_smaller_not_cut(
    fonts: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Verdana is wider than the estimate by which the letters of a plate are chosen: here the
    # estimate is made much narrower than any font instead
    monkeypatch.setattr(thumbnail_area, "_letter_width", lambda letter: 0.2)
    button = apart("below", " ".join(["HHHHHHH"] * 6))
    button.label_rect = Rect(0, 188, 240, 140)  # 3 lines of 36
    assert label_font(button).size == 36  # the estimate finds that it fits
    image = qt_picture(button, ButtonState.NORMAL)
    text = plate_text_area(button)
    assert text is not None
    area = QRectF(text.left, text.top, text.width, text.height)
    drawn = painting._plate_letters(button, area, image).size
    assert drawn < 36
    small = ink(button, image)
    button.font = replace(button.font, size=drawn)
    button.label_rect = Rect(0, 188, 240, 600)  # room for all of it at that size
    assert small == pytest.approx(ink(button, qt_picture(button, ButtonState.NORMAL)), rel=0.05)


def drawn_outside(image: QImage, reference: QImage) -> int:
    """How many pixels of ``image`` are drawn where ``reference``, of the same size, has none."""
    return sum(
        image.pixelColor(x, y).alpha() > 0 and reference.pixelColor(x, y).alpha() == 0
        for x in range(image.width())
        for y in range(image.height())
    )


def test_lines_past_a_plate_are_cut_when_a_font_is_taller_than_counted(
    qapp: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    font = FontStyle(family="Liberation Sans", size=36)
    counted = 0.75 * QFontMetricsF(painting.make_font(font)).lineSpacing() / font.size
    for module in (thumbnail_area, painting):
        monkeypatch.setattr(module, "LINE_HEIGHT", counted)
    monkeypatch.setattr(thumbnail_area, "_SMALLEST_PLATE_LETTERS", font.size)  # never smaller
    button = apart("right", ".")
    button.font = font
    # beside the picture and less high than it: there is room under the plate to be drawn on
    button.label_rect = Rect(328, 0, 240, math.ceil(3 * counted * font.size) + 8)
    reference = qt_picture(button, ButtonState.NORMAL)
    button.label = " ".join(["HHHHHHH"] * 8)  # a line each, the last ones below the plate
    assert drawn_outside(qt_picture(button, ButtonState.NORMAL), reference) == 0


@pytest.mark.parametrize("renderer", ["qt", "ours"])
def test_the_letters_of_a_round_plate_stay_inside_it(fonts: Path, renderer: str) -> None:
    def render(button: Button) -> QImage:
        if renderer == "qt":
            return qt_picture(button, ButtonState.NORMAL)
        return our_picture(button, ButtonState.NORMAL, fonts)

    button = apart("right", ".")
    button.style = replace(STYLE, corner_radius=90)  # rounder than the pill of any template
    reference = render(button)
    button.label = " ".join(["HH"] * 40)  # fills the plate, in smaller letters
    assert drawn_outside(render(button), reference) == 0


@pytest.mark.parametrize("side", ["below", "right"])
def test_the_assets_of_a_disc(tmp_path: Path, fonts: Path, side: str) -> None:
    button = apart(side)
    project = project_of(button)
    plan = compile_project(project)
    (planned,) = plan.menus[0].buttons
    whole = button.footprint()
    assert planned.rect == whole
    layout = layout_of(button)
    assert layout is not None and layout.box is not None
    left, top, right, bottom = layout.box
    frames = {(project.menus[0].id, button.id): gradient(right - left, bottom - top)}
    theirs = menu_raster.render_menu_assets(project, plan, tmp_path / "qt", frames=frames)
    ours = menus.render_menu_assets(project, plan, tmp_path / "ours", fonts, frames=frames)
    for written in (theirs, ours):
        background, *states = [QImage(str(path)) for path in written]
        assert all(state.size().toTuple() == (whole.width, whole.height) for state in states)
        # the video in the box of the picture, not under the plate
        corner = background.pixelColor(PICTURE.x + left, PICTURE.y + top)
        assert (corner.red(), corner.green()) == (0, 0)
        plate = plate_on_menu(button)
        beside = background.pixelColor(plate.x + plate.width // 2, plate.y + plate.height // 2)
        assert beside == QColor("#203040")


def test_a_label_moved_since_the_plan_is_refused(tmp_path: Path, fonts: Path) -> None:
    button = apart("below")
    project = project_of(button)
    plan = compile_project(project)
    button.label_rect = SIDES["right"]
    with pytest.raises(menu_raster.RasterError):
        menu_raster.render_menu_assets(project, plan, tmp_path / "qt")
    with pytest.raises(RasterError):
        menus.render_menu_assets(project, plan, tmp_path / "ours", fonts)


@pytest.mark.parametrize("side", SIDES)
def test_the_preview_draws_it_where_it_is(qapp: object, side: str) -> None:
    button = apart(side)
    project = project_of(button)
    image = menu_raster.render_menu_preview(project.menus[0])
    plate = plate_on_menu(button)
    fill = RGBA.from_hex(STYLE.selected.fill)  # the only button, the default one
    pixel = image.pixelColor(plate.x + 6, plate.y + 6)
    assert (pixel.red(), pixel.green(), pixel.blue()) == tuple(fill)[:3]
