"""The label of a button that shows a video, whole in the room that its picture leaves it.

A button keeps the top 62 % of its content for the picture, and its label has what is left under
it: 27 pixels in a new button, which is 90 pixels high, for letters of 40, whose line is 48. Both
renderers, with and without Qt, draw the label in letters as large as that room takes, so that its
bottom is not cut. What is compared is the rows that the label takes, not the pixels (Qt and the
drawing without it do not write a text alike to the last level on every system): with those of the
same label in a roomy button that shows no video, and from one renderer to the other.
"""

from __future__ import annotations

from bisect import bisect_left
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtGui import QImage, QTransform

from bdstyler.gui.menu_raster import render_button
from bdstyler.models import Button, ButtonState, ButtonStyle, FontStyle, Rect, StateStyle
from bdstyler.raster import menus
from bdstyler.raster.canvas import Canvas

#: A channel that differs from the button with no label by more than this is ink: the edge of a
#: letter, which is half a tone, is not.
INK = 60
RENDERERS = ("Qt", "without Qt")
#: A button that shows a video (width, height) and the size of the letters that its label is drawn
#: in when its font says 40: the room is 38 % of the height less 8 pixels, less 4, and a line of
#: letters is 1.2 times their size.
SIZES = [
    (360, 90, 22),  # a new button: 27 pixels of room
    (360, 120, 32),
    (480, 100, 25),
    (620, 110, 28),
    (200, 80, 19),
    (360, 400, 40),  # high enough: the letters of the button
]


def as_image(canvas: Canvas) -> QImage:
    width, height = canvas.width, canvas.height
    return QImage(canvas.rgba(), width, height, 4 * width, QImage.Format.Format_RGBA8888).copy()


def draw_one(button: Button, state: ButtonState, name: str, fonts: Path) -> QImage:
    """The button as the renderer ``name`` draws it."""
    if name == "Qt":
        return render_button(button, state)
    return as_image(menus.draw_button(button, state, fonts))


def draw(button: Button, state: ButtonState, fonts: Path) -> dict[str, QImage]:
    return {name: draw_one(button, state, name, fonts) for name in RENDERERS}


def rows_of_ink(with_label: QImage, without: QImage) -> tuple[int, int]:
    """The first and the last row where a button differs from the same one with no label."""
    rows = ink_rows(with_label, without)
    return rows[0], rows[-1]


def ink_rows(with_label: QImage, without: QImage) -> list[int]:
    """The rows where the two differ."""
    a, b = (image.convertToFormat(QImage.Format.Format_RGBA8888) for image in (with_label, without))
    assert a.size() == b.size()
    stride = 4 * a.width()
    one, two = bytes(a.constBits()), bytes(b.constBits())
    rows = []
    for row in range(a.height()):
        start, end = row * stride, (row + 1) * stride
        if max(abs(x - y) for x, y in zip(one[start:end], two[start:end], strict=True)) > INK:
            rows.append(row)
    assert rows, "no label was drawn"
    return rows


def label_rows(
    button: Button, fonts: Path, state: ButtonState = ButtonState.NORMAL
) -> dict[str, tuple[int, int]]:
    """The rows that the label takes, for each renderer."""
    bare = replace(button, label="")
    labelled, empty = draw(button, state, fonts), draw(bare, state, fonts)
    return {name: rows_of_ink(labelled[name], empty[name]) for name in RENDERERS}


def height_of(rows: tuple[int, int]) -> int:
    return rows[1] - rows[0] + 1


def lettered(width: int, height: int, label: str) -> Button:
    """A button that shows a video, with letters of 22 pixels."""
    return replace(video(width, height, label), font=FontStyle(size=22, bold=True))


def first_line_columns(button: Button, name: str, fonts: Path) -> tuple[int, int]:
    """The first and the last column of the first line of the label, as ``name`` draws it."""
    drawn = draw_one(button, ButtonState.NORMAL, name, fonts)
    bare = draw_one(replace(button, label=""), ButtonState.NORMAL, name, fonts)
    top = ink_rows(drawn, bare)[0]
    turn = QTransform().rotate(90)  # the rows of a picture turned by a quarter are its columns
    line, empty = (
        image.copy(0, top, image.width(), button.font.size).transformed(turn)
        for image in (drawn, bare)
    )
    columns = ink_rows(line, empty)
    return columns[0], columns[-1]


def narrowest(label: str, name: str, fonts: Path) -> int:
    """The narrowest button in which ``name`` writes ``label``, in letters of 22 pixels, on one
    line where there is room for two.
    """

    def on_one_line(width: int) -> bool:
        button = lettered(width, 200, label)
        bare = draw_one(replace(button, label=""), ButtonState.NORMAL, name, fonts)
        drawn = draw_one(button, ButtonState.NORMAL, name, fonts)
        return height_of(rows_of_ink(drawn, bare)) < 1.5 * 22

    return 100 + bisect_left(range(100, 600), True, key=on_one_line)


def video(width: int, height: int, label: str = "Chapitre 1") -> Button:
    """A button that shows a video, with the letters of a new button (40 pixels)."""
    return Button(
        label=label,
        rect=Rect(0, 0, width, height),
        font=FontStyle(size=40, bold=True),
        thumbnail_title_id="film",
    )


def roomy(button: Button, size: int) -> Button:
    """The same button with no video, in letters of ``size`` pixels, high enough to cut nothing."""
    return replace(
        button,
        rect=Rect(0, 0, button.rect.width, 4 * size + 64),
        font=replace(button.font, size=size),
        thumbnail_title_id=None,
    )


@pytest.mark.parametrize("label", ["Chapitre 1", "Lire", "Épilogue"])
@pytest.mark.parametrize(("width", "height", "size"), SIZES)
def test_the_label_under_a_picture_is_whole(
    width: int, height: int, size: int, label: str, fonts: Path
) -> None:
    button = video(width, height, label)
    found, wanted = label_rows(button, fonts), label_rows(roomy(button, size), fonts)
    for name in RENDERERS:
        assert abs(height_of(found[name]) - height_of(wanted[name])) <= 1, (
            name,
            found[name],
            wanted[name],
        )
    assert button.font.size == 40  # the font of the button is left as it is


@pytest.mark.parametrize(("width", "height"), [(width, height) for width, height, _ in SIZES])
def test_both_renderers_put_the_label_on_the_same_rows(
    width: int, height: int, fonts: Path
) -> None:
    rows = label_rows(video(width, height), fonts)
    (qt_first, qt_last), (other_first, other_last) = rows["Qt"], rows["without Qt"]
    assert abs(qt_first - other_first) <= 2 and abs(qt_last - other_last) <= 2, rows


def test_the_widest_border_of_the_three_states_decides_the_letters_of_all(fonts: Path) -> None:
    # The selected state has a border of 24 pixels: its label has 31 pixels, which take letters of
    # 25, and the two other states, that have more room, are drawn in the same letters.
    button = video(360, 120)
    button.style = ButtonStyle(
        selected=StateStyle(fill="#2563EBE6", border_color="#FBBF24FF", border_width=24)
    )
    for state in ButtonState:
        found = label_rows(button, fonts, state)
        wanted = label_rows(roomy(button, 25), fonts, state)
        for name in RENDERERS:
            assert abs(height_of(found[name]) - height_of(wanted[name])) <= 1, (
                state,
                name,
                found[name],
                wanted[name],
            )


@pytest.mark.parametrize(
    "label",
    [
        "Le grand départ pour les vacances à la mer",
        # Qt counts each of these two characters twice
        "\U0001f3ac\U0001f3ac Le grand départ pour les vacances à la mer",
        "Les vacances\nà la mer",
    ],
)
def test_a_label_too_long_for_one_line_shows_its_first_line_whole(label: str, fonts: Path) -> None:
    """The room under the picture holds one line of the smaller letters: two lines would each
    show half of theirs. The picture is that of the first line alone, with both renderers.
    """
    drawn = draw(video(360, 90, label), ButtonState.NORMAL, fonts)
    words = label.split("\n")[0].split(" ")
    # The beginnings of the label, short of the label itself, in letters of 22 pixels chosen for
    # the button, which are drawn as they are: one of them is its first line.
    beginnings = [" ".join(words[:count]) for count in range(1, len(words) + 1)]
    chosen = FontStyle(size=22, bold=True)
    pictures = [
        draw(replace(video(360, 90, beginning), font=chosen), ButtonState.NORMAL, fonts)
        for beginning in beginnings
        if beginning != label
    ]
    for name in RENDERERS:
        assert any(picture[name] == drawn[name] for picture in pictures), name


@pytest.mark.parametrize(
    ("label", "shown"),
    [
        ("\nRemerciements", "Remerciements"),  # a line break pasted at the start
        ("\r\nVacances", "Vacances"),
        (" Supercalifragilisticexpialidocious", "Supercalifragilisticexpialidocious"),
        ("Chapitre 1\tLa grande baignade", "Chapitre 1 La grande baignade"),
        ("Le\rgrand départ pour les vacances", "Le grand départ pour les vacances"),
        ("Le grand départ\xad pour les vacances", "Le grand départ pour les vacances"),
        ("Vacances\u2028à la mer", "Vacances"),
        # a break after an invisible character left the one line blank
        ("\u200bSupercalifragilisticexpialidocious", "Supercalifragilisticexpialidocious"),
        ("\u200e Extraordinairement", "Extraordinairement"),
    ],
)
def test_a_break_or_a_tab_loses_no_word_of_the_line(label: str, shown: str, fonts: Path) -> None:
    for width in (103, 183, 185, 360):
        found = draw(video(width, 90, label), ButtonState.NORMAL, fonts)
        wanted = draw(video(width, 90, shown), ButtonState.NORMAL, fonts)
        for name in RENDERERS:
            assert found[name] == wanted[name], (name, width)


def test_spaces_after_a_label_past_the_room_do_not_move_it(fonts: Path) -> None:
    # drawn without wrapping, spaces past the room moved the line to the left, its first letters
    # cut or the whole label out of the button
    for width in (140, 200, 360):
        found = draw(video(width, 90, "Chapitre 1" + " " * 40), ButtonState.NORMAL, fonts)
        wanted = draw(video(width, 90, "Chapitre 1"), ButtonState.NORMAL, fonts)
        for name in RENDERERS:
            assert found[name] == wanted[name], (name, width)


@pytest.mark.parametrize("size", [20, 22])
def test_letters_that_leave_no_room_for_two_lines_take_one(size: int, fonts: Path) -> None:
    # 27 pixels of room in a new button: letters of 22 chosen for it are drawn as they are, and
    # the two lines of a label that wraps would each show half of theirs.
    label = "Le grand départ pour les vacances à la mer"
    chosen = FontStyle(size=size, bold=True)
    drawn = draw(replace(video(360, 90, label), font=chosen), ButtonState.NORMAL, fonts)
    words = label.split(" ")
    pictures = [
        draw(
            replace(video(360, 90, " ".join(words[:count])), font=chosen), ButtonState.NORMAL, fonts
        )
        for count in range(1, len(words))
    ]
    for name in RENDERERS:
        assert any(picture[name] == drawn[name] for picture in pictures), name


def test_a_label_still_wraps_where_the_room_holds_two_lines(fonts: Path) -> None:
    # 360 x 200 leaves 69 pixels: two lines of letters of 22
    label = "Le grand départ pour les vacances à la mer"
    button = replace(video(360, 200, label), font=FontStyle(size=22, bold=True))
    for name, rows in label_rows(button, fonts).items():
        assert height_of(rows) > 1.5 * 22, (name, rows)


@pytest.mark.parametrize("height", [200, 220])
def test_two_lines_that_can_be_read_are_both_drawn(height: int, fonts: Path) -> None:
    # 360 x 200 leaves 69 pixels for letters of 40, 220 leaves 77: two lines of them are drawn,
    # cut at their edges or whole
    rows = label_rows(video(360, height, "Chapitre 1\nLa mer"), fonts)
    for name in RENDERERS:
        assert height_of(rows[name]) > 1.5 * 40, (name, rows[name])


def test_the_line_that_qt_measured_is_not_wrapped_again(fonts: Path) -> None:
    # where drawText rounds a width otherwise than the measure does, the line was wrapped once
    # more and two half lines came back, with blank rows between them
    label = "Mariage en an verano A Le nozze Bretagne Marie"
    for width in range(180, 361):
        button = video(width, 90, label)
        found = draw_one(button, ButtonState.NORMAL, "Qt", fonts)
        bare = draw_one(replace(button, label=""), ButtonState.NORMAL, "Qt", fonts)
        rows = ink_rows(found, bare)
        assert rows == list(range(rows[0], rows[-1] + 1)), (width, rows)


def test_the_one_line_is_the_first_line_of_the_wrapped_label(fonts: Path) -> None:
    # Each renderer against itself: what it puts on the first line where there is room for two is
    # what it shows in a low button, at the same columns. Looked at 4 pixels under and over the
    # width that four words take, and for a short label with spaces after it.
    long = "Le grand départ pour les vacances à la mer"
    film = "\U0001f3ac\U0001f3ac "  # Qt counts each of these two characters twice
    for name, start in (("Qt", ""), ("Qt", film), ("without Qt", "")):
        four = narrowest(start + "Le grand départ pour", name, fonts)
        cases = [(start + long, four - 4), (start + long, four + 4), ("Chapitre 1  ", 360)]
        for label, width in cases:
            low = first_line_columns(lettered(width, 90, label), name, fonts)
            roomy = first_line_columns(lettered(width, 200, label), name, fonts)
            assert max(abs(a - b) for a, b in zip(low, roomy, strict=True)) <= 2, (
                name,
                label,
                width,
                low,
                roomy,
            )


def test_a_button_that_shows_no_video_keeps_its_letters(fonts: Path) -> None:
    # The same button without a video, 360 x 90, draws its 40 pixels: the rule is for a label that
    # has only what a picture leaves it.
    plain = Button(label="Chapitre 1", font=FontStyle(size=40, bold=True))
    for name, rows in label_rows(plain, fonts).items():
        assert height_of(rows) > height_of(label_rows(video(360, 90), fonts)[name]) + 10, name
