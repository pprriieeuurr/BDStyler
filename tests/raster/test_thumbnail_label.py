"""The label of a button that shows a video, in the room that its picture leaves it (since 2.2.0).

A button keeps the top 62 % of its content for the picture, and a label has what is left under it:
27 pixels in a new button, which is 90 pixels high, whose letters are 40 pixels (a line of them is
48). Both renderers draw the label in letters as large as the room takes when those of the button
do not fit (``label_font``), so that its bottom is not cut: the same size and the same rows, held
here to the label of the same text in a roomy button that has no picture, in the letters that the
rule gives.

What each renderer draws is compared with itself and with the other by the *rows* that the label
takes, not by pixels: Qt and the drawing without it do not write a text alike to the last level on
every system.
"""

from __future__ import annotations

import math
from bisect import bisect_left
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtGui import QImage, QTransform

from bdstyler.core.thumbnail_area import label_font, layout_of
from bdstyler.gui.menu_raster import render_button
from bdstyler.models import Button, ButtonState, FontStyle, Rect, ShapeKind
from bdstyler.raster import menus
from bdstyler.raster.canvas import Canvas

#: A channel that differs from the button with no label by more than this is ink: the edge of a
#: letter, which is half a tone, is not.
INK = 60
RENDERERS = ("Qt", "without Qt")


def as_image(canvas: Canvas) -> QImage:
    width, height = canvas.width, canvas.height
    return QImage(canvas.rgba(), width, height, 4 * width, QImage.Format.Format_RGBA8888).copy()


def draw_one(button: Button, name: str, fonts: Path) -> QImage:
    """The button as the renderer ``name`` draws it, in its normal state."""
    if name == "Qt":
        return render_button(button, ButtonState.NORMAL)
    return as_image(menus.draw_button(button, ButtonState.NORMAL, fonts))


def draw(button: Button, fonts: Path) -> dict[str, QImage]:
    """The button as each renderer draws it, in its normal state."""
    return {name: draw_one(button, name, fonts) for name in RENDERERS}


def rows_of_ink(with_label: QImage, without: QImage) -> tuple[int, int]:
    """The first and the last row where a button with its label differs from the same one with no
    label, by more than :data:`INK` levels in a channel.
    """
    rows = ink_rows(with_label, without)
    return rows[0], rows[-1]


def ink_rows(with_label: QImage, without: QImage) -> list[int]:
    """The rows where the two differ by more than :data:`INK` levels in a channel."""
    a = with_label.convertToFormat(QImage.Format.Format_RGBA8888)
    b = without.convertToFormat(QImage.Format.Format_RGBA8888)
    assert a.size() == b.size()
    stride = 4 * a.width()
    first, second = bytes(a.constBits()), bytes(b.constBits())
    rows = []
    for row in range(a.height()):
        one, two = (
            first[row * stride : (row + 1) * stride],
            second[row * stride : (row + 1) * stride],
        )
        if one != two and max(abs(x - y) for x, y in zip(one, two, strict=True)) > INK:
            rows.append(row)
    assert rows, "no label was drawn"
    return rows


def label_rows(button: Button, fonts: Path) -> dict[str, tuple[int, int]]:
    """The rows that the label takes, for each renderer."""
    bare = replace(button, label="")
    labelled, empty = draw(button, fonts), draw(bare, fonts)
    return {name: rows_of_ink(labelled[name], empty[name]) for name in RENDERERS}


def video(width: int, height: int, label: str, size: int = 40) -> Button:
    return Button(
        label=label,
        rect=Rect(0, 0, width, height),
        font=FontStyle(size=size, bold=True),
        thumbnail_title_id="film",
    )


def reference(button: Button, fonts: Path) -> dict[str, tuple[int, int]]:
    """The rows of the same label in the letters that the rule gives, in a button that has no
    picture and is high enough for them: nothing is cut there.
    """
    size = label_font(button).size
    roomy = Button(
        label=button.label,
        rect=Rect(0, 0, button.rect.width, 4 * size + 16),
        font=replace(button.font, size=size),
    )
    return label_rows(roomy, fonts)


def height_of(rows: tuple[int, int]) -> int:
    return rows[1] - rows[0] + 1


def first_line_columns(button: Button, name: str, fonts: Path) -> tuple[int, int]:
    """The first and the last column of the first line of the label, as ``name`` draws it."""
    drawn = draw_one(button, name, fonts)
    bare = draw_one(replace(button, label=""), name, fonts)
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
        button = video(width, 200, label, size=22)
        bare = draw_one(replace(button, label=""), name, fonts)
        return height_of(rows_of_ink(draw_one(button, name, fonts), bare)) < 1.5 * 22

    return 100 + bisect_left(range(100, 600), True, key=on_one_line)


SIZES = [(360, 90), (360, 120), (480, 100), (620, 110), (200, 80), (360, 400)]


@pytest.mark.usefixtures("fonts")
class TestTheLabelIsWhole:
    @pytest.mark.parametrize("label", ["Chapitre 1", "Lire", "Épilogue"])
    @pytest.mark.parametrize(("width", "height"), SIZES)
    def test_it_is_as_high_as_the_same_label_in_a_roomy_button(
        self, width: int, height: int, label: str, fonts: Path
    ) -> None:
        button = video(width, height, label)
        found, wanted = label_rows(button, fonts), reference(button, fonts)
        for name in RENDERERS:
            assert abs(height_of(found[name]) - height_of(wanted[name])) <= 1, (
                name,
                found[name],
                wanted[name],
            )

    @pytest.mark.parametrize(("width", "height"), SIZES)
    def test_it_is_inside_the_room_under_the_picture(
        self, width: int, height: int, fonts: Path
    ) -> None:
        button = video(width, height, "Chapitre 1")
        layout = layout_of(button)
        assert layout is not None
        for name, (first, last) in label_rows(button, fonts).items():
            assert math.floor(layout.label.top) <= first, name
            assert last < math.ceil(layout.label.bottom), name

    def test_a_new_button_does_not_have_its_label_cut_any_more(self, fonts: Path) -> None:
        # 360 x 90, letters of 40 pixels: 27 pixels of room for a line of 48. The ink of a label
        # of 40 pixels is about 37 rows high; it took the whole room, cut at both ends.
        button = Button(label="Chapitre 1", thumbnail_title_id="film")
        assert (button.rect.width, button.rect.height, button.font.size) == (360, 90, 40)
        layout = layout_of(button)
        assert layout is not None
        for name, rows in label_rows(button, fonts).items():
            assert height_of(rows) < layout.label.height - 3, (name, rows)
            assert height_of(rows) > 10, (name, rows)  # and it is a label, not a dot

    @pytest.mark.parametrize(
        "label",
        [
            "Le grand départ pour les vacances à la mer",
            # Qt counts each of these two characters twice
            "\U0001f3ac\U0001f3ac Le grand départ pour les vacances à la mer",
            "Les vacances\nà la mer",
        ],
    )
    @pytest.mark.parametrize("shape", [ShapeKind.RECTANGLE, ShapeKind.ELLIPSE])
    def test_a_label_too_long_for_one_line_shows_its_first_line_whole(
        self, label: str, shape: ShapeKind, fonts: Path
    ) -> None:
        # The room under the picture holds one line of the smaller letters: two lines would each
        # show half of theirs. The picture is that of the first line alone, with both renderers.
        def shaped(button: Button) -> Button:
            return replace(button, style=replace(button.style, shape=shape))

        drawn = draw(shaped(video(360, 90, label)), fonts)
        words = label.split("\n")[0].split(" ")
        # The beginnings of the label, short of the label itself, in letters of 22 pixels chosen
        # for the button, which are drawn as they are: one of them is its first line.
        beginnings = [" ".join(words[:count]) for count in range(1, len(words) + 1)]
        chosen = FontStyle(size=22, bold=True)
        pictures = [
            draw(shaped(replace(video(360, 90, beginning), font=chosen)), fonts)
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
    def test_a_break_or_a_tab_loses_no_word_of_the_line(
        self, label: str, shown: str, fonts: Path
    ) -> None:
        for width in (103, 183, 185, 360):
            found = draw(video(width, 90, label), fonts)
            wanted = draw(video(width, 90, shown), fonts)
            for name in RENDERERS:
                assert found[name] == wanted[name], (name, width)

    def test_spaces_after_a_label_past_the_room_do_not_move_it(self, fonts: Path) -> None:
        # drawn without wrapping, spaces past the room moved the line to the left, its first
        # letters cut or the whole label out of the button
        for width in (140, 200, 360):
            found = draw(video(width, 90, "Chapitre 1" + " " * 40), fonts)
            wanted = draw(video(width, 90, "Chapitre 1"), fonts)
            for name in RENDERERS:
                assert found[name] == wanted[name], (name, width)

    @pytest.mark.parametrize("size", [20, 22])
    def test_letters_that_leave_no_room_for_two_lines_take_one(
        self, size: int, fonts: Path
    ) -> None:
        # 27 pixels of room in a new button: letters of 22 chosen for it are drawn as they are,
        # and the two lines of a label that wraps would each show half of theirs.
        label = "Le grand départ pour les vacances à la mer"
        chosen = FontStyle(size=size, bold=True)
        drawn = draw(replace(video(360, 90, label), font=chosen), fonts)
        words = label.split(" ")
        pictures = [
            draw(replace(video(360, 90, " ".join(words[:count])), font=chosen), fonts)
            for count in range(1, len(words))
        ]
        for name in RENDERERS:
            assert any(picture[name] == drawn[name] for picture in pictures), name

    def test_a_label_still_wraps_where_the_room_holds_two_lines(self, fonts: Path) -> None:
        # 360 x 200 leaves 69 pixels: two lines of letters of 22
        label = "Le grand départ pour les vacances à la mer"
        rows = label_rows(video(360, 200, label, size=22), fonts)
        for name in RENDERERS:
            assert height_of(rows[name]) > 1.5 * 22, (name, rows[name])

    @pytest.mark.parametrize("height", [200, 220])
    def test_two_lines_that_can_be_read_are_both_drawn(self, height: int, fonts: Path) -> None:
        # 360 x 200 leaves 69 pixels for letters of 40, 220 leaves 77: two lines of them are
        # drawn, as in 2.2.0, cut at their edges or whole
        rows = label_rows(video(360, height, "Chapitre 1\nLa mer"), fonts)
        for name in RENDERERS:
            assert height_of(rows[name]) > 1.5 * 40, (name, rows[name])

    def test_the_line_that_qt_measured_is_not_wrapped_again(self, fonts: Path) -> None:
        # where drawText rounds a width otherwise than the measure does, the line was wrapped
        # once more and two half lines came back, with blank rows between them
        label = "Mariage en an verano A Le nozze Bretagne Marie"
        for width in range(180, 361):
            button = video(width, 90, label)
            found = draw_one(button, "Qt", fonts)
            bare = draw_one(replace(button, label=""), "Qt", fonts)
            rows = ink_rows(found, bare)
            assert rows == list(range(rows[0], rows[-1] + 1)), (width, rows)

    def test_the_one_line_is_the_first_line_of_the_wrapped_label(self, fonts: Path) -> None:
        # Each renderer against itself: what it puts on the first line where there is room for two
        # is what it shows in a low button, at the same columns. Looked at 4 pixels under and over
        # the width that four words take, and for a short label with spaces after it.
        long = "Le grand départ pour les vacances à la mer"
        film = "\U0001f3ac\U0001f3ac "  # Qt counts each of these two characters twice
        for name, start in (("Qt", ""), ("Qt", film), ("without Qt", "")):
            four = narrowest(start + "Le grand départ pour", name, fonts)
            cases = [(start + long, four - 4), (start + long, four + 4), ("Chapitre 1  ", 360)]
            for label, width in cases:
                low = first_line_columns(video(width, 90, label, size=22), name, fonts)
                roomy = first_line_columns(video(width, 200, label, size=22), name, fonts)
                assert max(abs(a - b) for a, b in zip(low, roomy, strict=True)) <= 2, (
                    name,
                    label,
                    width,
                    low,
                    roomy,
                )

    @pytest.mark.parametrize(("width", "height"), SIZES)
    def test_both_renderers_put_it_on_the_same_rows(
        self, width: int, height: int, fonts: Path
    ) -> None:
        rows = label_rows(video(width, height, "Chapitre 1"), fonts)
        (qt_first, qt_last), (raster_first, raster_last) = rows["Qt"], rows["without Qt"]
        assert abs(qt_first - raster_first) <= 2, rows
        assert abs(qt_last - raster_last) <= 2, rows


@pytest.mark.usefixtures("fonts")
class TestTheLettersOfTheButtonAreLeftAloneWhenTheyFit:
    @pytest.mark.parametrize("label", ["Chapitre 1", "Lire"])
    def test_a_label_that_fits_is_drawn_as_it_always_was(self, label: str, fonts: Path) -> None:
        # 620 x 110 leaves 34.76 pixels: letters of 28 pixels fit, those of the qualification discs
        button = video(620, 110, label, size=28)
        assert label_font(button) is button.font
        found = label_rows(button, fonts)
        wanted = label_rows(
            Button(label=label, rect=Rect(0, 0, 620, 200), font=FontStyle(size=28, bold=True)),
            fonts,
        )
        for name in RENDERERS:
            assert height_of(found[name]) == height_of(wanted[name]), name

    def test_a_button_that_shows_no_video_keeps_its_letters_in_a_low_button(
        self, fonts: Path
    ) -> None:
        # the same button without a video, 360 x 90, draws its 40 pixels: the rule is for a label
        # that has only what a picture leaves it
        plain = Button(label="Chapitre 1", font=FontStyle(size=40, bold=True))
        shown = video(360, 90, "Chapitre 1")
        for name in RENDERERS:
            assert (
                height_of(label_rows(plain, fonts)[name])
                > height_of(label_rows(shown, fonts)[name]) + 10
            ), name
