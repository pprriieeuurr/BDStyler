"""How a row of the layers panel is drawn: the colors of the interface or of the palette, the
selected row, a hidden element, a disabled panel, and what the delegate lets the user edit.

The rows are read back from a grab of the viewport: what the user sees, not what was asked.
"""

from __future__ import annotations

import statistics
from collections.abc import Callable
from functools import partial

import pytest
from PySide6.QtCore import QModelIndex, QPointF, QRect
from PySide6.QtGui import QColor, QImage, QPainter, QPalette
from PySide6.QtWidgets import QApplication, QLineEdit, QStyleOptionViewItem

from bdstyler.gui.design import theme as design_theme
from bdstyler.gui.design import tokens
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.layer_delegate import (
    DIMMED,
    EYE,
    ID,
    KIND,
    LOCK,
    NAME,
    LayerColors,
    kind_of,
)
from bdstyler.gui.layer_glyphs import paint_eye, paint_lock
from bdstyler.gui.layer_ops import set_flag
from bdstyler.gui.layer_rows import Toggle
from bdstyler.gui.layers_panel import LayersPanel
from bdstyler.models import ElementKind, Menu, Project

from .conftest import GROUP
from .layers_support import click, row

#: Colors that nothing else in the panel has, to find them in a grab.
COLORS = LayerColors(
    text=QColor("#102030"), selected=QColor("#c01060"), selected_text=QColor("#f0f0a0")
)


@pytest.fixture
def menu(named_project: Project, doc: ProjectDocument) -> Menu:
    return doc.project.menus[0]


def grab(panel: LayersPanel) -> QImage:
    panel.flush()
    QApplication.processEvents()
    return panel.viewport().grab().toImage()


def band(panel: LayersPanel, ident: str, column: int) -> QRect:
    """The cell of a row, in the viewport."""
    rect = panel.visualItemRect(row(panel, ident))
    header = panel.header()
    return QRect(
        header.sectionViewportPosition(column),
        rect.top(),
        header.sectionSize(column),
        rect.height(),
    )


def colors_in(image: QImage, rect: QRect) -> set[str]:
    """The colors of the pixels of ``rect``."""
    return {
        QColor(image.pixel(x, y)).name()
        for x in range(rect.left(), rect.right() + 1)
        for y in range(rect.top(), rect.bottom() + 1)
    }


def distance(one: QColor, other: QColor) -> int:
    """How far apart two colors are: the largest difference of a channel."""
    return max(
        abs(one.red() - other.red()),
        abs(one.green() - other.green()),
        abs(one.blue() - other.blue()),
    )


def closest(image: QImage, rect: QRect, color: QColor) -> int:
    """The distance of ``color`` to the nearest pixel of ``rect`` (text is antialiased: a color
    that was asked for is found near, not always exactly).
    """
    return min(
        distance(QColor(image.pixel(x, y)), color)
        for x in range(rect.left(), rect.right() + 1)
        for y in range(rect.top(), rect.bottom() + 1)
    )


def middle(image: QImage, rect: QRect) -> QColor:
    """The color that most of ``rect`` has: the median of each channel of its pixels (an edge or
    a shade that the style draws on a part of it does not change it).
    """
    pixels = [
        QColor(image.pixel(x, y))
        for x in range(rect.left(), rect.right() + 1)
        for y in range(rect.top(), rect.bottom() + 1)
    ]
    return QColor(
        int(statistics.median(color.red() for color in pixels)),
        int(statistics.median(color.green() for color in pixels)),
        int(statistics.median(color.blue() for color in pixels)),
    )


def reddest(image: QImage, rect: QRect) -> int:
    """How red the reddest pixel of ``rect`` is: its red above the mean of its green and blue.

    A text in a color is drawn with pixels that are more or less covered (and which ones are fully
    is up to the font, its size and its hinting): the colors found there are the blends of it
    with the background, which have the hue of the color, less of it. Black text has none.
    """
    return max(
        QColor(image.pixel(x, y)).red()
        - (QColor(image.pixel(x, y)).green() + QColor(image.pixel(x, y)).blue()) // 2
        for x in range(rect.left(), rect.right() + 1)
        for y in range(rect.top(), rect.bottom() + 1)
    )


def darkest(image: QImage, rect: QRect) -> int:
    """The lowest lightness found in ``rect`` (0 black, 255 white)."""
    return min(
        QColor(image.pixel(x, y)).lightness()
        for x in range(rect.left(), rect.right() + 1)
        for y in range(rect.top(), rect.bottom() + 1)
    )


def seen_at_best(paint: Callable[..., None], ground: str, color: str) -> float:
    """The contrast on ``ground`` of the most telling pixel of a glyph, drawn four times its
    size so that the heart of a stroke is whole.
    """
    image = QImage(80, 80, QImage.Format.Format_RGB32)
    image.fill(QColor(ground))
    painter = QPainter(image)
    painter.scale(4, 4)
    paint(painter, QPointF(10, 10), QColor(color))
    painter.end()
    return max(
        tokens.contrast(image.pixelColor(x, y).name(), ground)
        for x in range(80)
        for y in range(80)
    )


class TestContrast:
    @pytest.mark.parametrize("scheme", tokens.SCHEMES)
    def test_an_open_lock_and_a_closed_eye_are_seen(self, scheme: str) -> None:
        """Both are toggles that one clicks: under 3:1, the open lock was all but unseen."""
        colors = tokens.theme("blue", scheme)
        for ground in (colors.panel, colors.hover, colors.accent_soft):
            for paint in (paint_eye, paint_lock):
                off = partial(lambda draw, *a: draw(a[0], Toggle.OFF, a[1], a[2]), paint)
                assert seen_at_best(off, ground, colors.muted) >= 3, (paint.__name__, ground)

    def test_the_name_of_a_hidden_element_reads_in_light(
        self, qapp: QApplication, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        colors = tokens.theme("blue", "light")
        design_theme.apply(qapp, colors)
        try:
            layers.set_colors(
                LayerColors(
                    text=QColor(colors.text_soft),
                    selected=QColor(colors.accent_soft),
                    selected_text=QColor(colors.text),
                    glyph=QColor(colors.muted),
                )
            )
            layers.clearSelection()
            set_flag(doc, menu.id, ["logo"], "visible", False)

            image = grab(layers)

            cell = band(layers, "logo", NAME)
            ground = image.pixelColor(cell.right() - 1, cell.center().y()).name()
            best = max(
                tokens.contrast(image.pixelColor(x, y).name(), ground)
                for x in range(cell.left(), cell.right() + 1)
                for y in range(cell.top(), cell.bottom() + 1)
            )
            assert best >= 3
        finally:
            design_theme.ensure(qapp, tokens.DARK)


class TestColors:
    def test_the_selected_row_has_the_color_of_the_interface(self, layers: LayersPanel) -> None:
        layers.set_colors(COLORS)
        click(layers, "logo")

        image = grab(layers)

        for column in (NAME, EYE, LOCK):
            assert COLORS.selected.name() in colors_in(image, band(layers, "logo", column))

    def test_the_other_rows_do_not_have_it(self, layers: LayersPanel) -> None:
        layers.set_colors(COLORS)
        click(layers, "logo")

        image = grab(layers)

        for ident in ("titre", "btn-play"):
            assert COLORS.selected.name() not in colors_in(image, band(layers, ident, NAME))

    def test_the_text_of_the_selected_row_has_the_color_of_the_interface(
        self, layers: LayersPanel
    ) -> None:
        layers.set_colors(COLORS)
        click(layers, "logo")
        image = grab(layers)

        row_cells = band(layers, "logo", NAME)
        assert closest(image, row_cells, COLORS.selected_text) <= 40
        # and not the white that the palette of the style gives to a selected text
        assert closest(image, row_cells, QColor("white")) > 60

    def test_the_text_of_the_other_rows_has_the_color_of_the_interface(
        self, layers: LayersPanel
    ) -> None:
        layers.clearSelection()
        cells = band(layers, "titre", NAME)
        palette_text = reddest(grab(layers), cells)  # (the text of the palette is not red)

        # a red that the palette does not have
        red = LayerColors(
            text=QColor("#d00000"), selected=COLORS.selected, selected_text=COLORS.selected_text
        )
        layers.set_colors(red)

        # (a hairline of a font covers half of the pixels it falls on: that is 100 of red)
        assert reddest(grab(layers), cells) > palette_text + 60

    def test_without_colors_of_its_own_the_palette_is_used(self, layers: LayersPanel) -> None:
        assert layers.colors is None
        click(layers, "logo")
        highlight = layers.palette().color(QPalette.ColorGroup.Active, QPalette.ColorRole.Highlight)

        # (the highlight, to a shade: a native style paints a selection with a gradient)
        assert closest(grab(layers), band(layers, "logo", NAME), highlight) <= 12

    def test_the_colors_can_be_given_back(self, layers: LayersPanel) -> None:
        layers.set_colors(COLORS)
        assert layers.colors == COLORS

        layers.set_colors(None)
        click(layers, "logo")

        assert layers.colors is None
        assert COLORS.selected.name() not in colors_in(grab(layers), band(layers, "logo", NAME))

    def test_the_branch_area_of_a_group_has_the_color_too(
        self, grouped_layers: LayersPanel
    ) -> None:
        # The strip with the arrow is drawn by the view, not by the delegate: the style shades it.
        grouped_layers.setCurrentItem(row(grouped_layers, GROUP))
        # (three pixels wide: the arrow starts on the fourth, a little higher or lower with the
        # height that the font gives the row)
        strip = QRect(0, band(grouped_layers, GROUP, NAME).top() + 4, 3, 10)

        grouped_layers.set_colors(None)
        palette_strip = middle(grab(grouped_layers), strip)
        grouped_layers.set_colors(COLORS)
        image = grab(grouped_layers)

        assert closest(image, strip, COLORS.selected) <= 8
        # most of it, not all: the style may draw an edge on a part of the strip
        assert distance(middle(image, strip), COLORS.selected) <= 50
        assert distance(palette_strip, COLORS.selected) > 50  # (what it would be without them)


class TestDimmedAndDisabled:
    def test_the_name_of_a_hidden_element_is_fainter(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        layers.set_colors(COLORS)
        layers.clearSelection()
        before = darkest(grab(layers), band(layers, "logo", NAME))

        set_flag(doc, menu.id, ["logo"], "visible", False)
        after = darkest(grab(layers), band(layers, "logo", NAME))

        assert row(layers, "logo").data(NAME, DIMMED) is True
        assert after > before

    def test_the_other_rows_are_not_fainter(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        layers.set_colors(COLORS)
        layers.clearSelection()
        before = darkest(grab(layers), band(layers, "titre", NAME))

        set_flag(doc, menu.id, ["logo"], "visible", False)

        assert darkest(grab(layers), band(layers, "titre", NAME)) == before

    def test_a_disabled_panel_is_fainter(self, layers: LayersPanel) -> None:
        layers.set_colors(COLORS)
        layers.clearSelection()
        before = darkest(grab(layers), band(layers, "titre", NAME))

        layers.setEnabled(False)

        assert darkest(grab(layers), band(layers, "titre", NAME)) > before

    def test_a_disabled_panel_keeps_the_selection_in_sight_with_a_fainter_text(
        self, layers: LayersPanel
    ) -> None:
        layers.set_colors(COLORS)
        click(layers, "logo")
        enabled = closest(grab(layers), band(layers, "logo", NAME), COLORS.selected_text)

        layers.setEnabled(False)
        image = grab(layers)

        assert COLORS.selected.name() in colors_in(image, band(layers, "logo", NAME))
        assert closest(image, band(layers, "logo", NAME), COLORS.selected_text) > enabled


class TestEditing:
    def test_a_name_is_edited_in_a_line_that_leaves_the_kind_visible(
        self, layers: LayersPanel
    ) -> None:
        layers.set_colors(COLORS)
        click(layers, "titre")

        layers.editItem(row(layers, "titre"), NAME)
        QApplication.processEvents()

        editor = layers.findChild(QLineEdit)
        assert editor is not None
        cell = band(layers, "titre", NAME)
        placed = editor.geometry()
        assert placed.left() > cell.left() + 16  # the kind has its room
        assert placed.right() <= cell.right() and placed.top() >= cell.top()

    def test_only_the_name_has_an_editor(self, layers: LayersPanel) -> None:
        delegate = layers.itemDelegate()
        option = QStyleOptionViewItem()
        item = row(layers, "titre")
        model = layers.model()

        for column in (EYE, LOCK):
            index = model.index(layers.indexOfTopLevelItem(item), column, QModelIndex())
            assert delegate.createEditor(layers.viewport(), option, index) is None
        name = model.index(layers.indexOfTopLevelItem(item), NAME, QModelIndex())
        assert isinstance(delegate.createEditor(layers.viewport(), option, name), QLineEdit)

    def test_the_kind_of_a_row_is_read_from_its_name_cell(self, layers: LayersPanel) -> None:
        model = layers.model()
        kinds = {
            ident: kind_of(model.index(layers.indexOfTopLevelItem(row(layers, ident)), NAME))
            for ident in ("btn-play", "titre", "logo", "bandeau")
        }

        assert kinds == {
            "btn-play": ElementKind.BUTTON,
            "titre": ElementKind.TEXT,
            "logo": ElementKind.IMAGE,
            "bandeau": ElementKind.SHAPE,
        }
        assert row(layers, "titre").data(NAME, KIND) == ElementKind.TEXT.value
        assert row(layers, "titre").data(NAME, ID) == "titre"

    def test_the_name_typed_is_announced_with_the_identifier_of_the_row(
        self, layers: LayersPanel
    ) -> None:
        heard: list[tuple[str, str]] = []
        layers.itemDelegate().renamed.connect(lambda ident, text: heard.append((ident, text)))  # type: ignore[attr-defined]
        click(layers, "titre")
        layers.editItem(row(layers, "titre"), NAME)
        QApplication.processEvents()
        editor = layers.findChild(QLineEdit)
        assert editor is not None

        editor.setText("Nouveau")
        layers.itemDelegate().commitData.emit(editor)  # type: ignore[attr-defined]

        assert heard == [("titre", "Nouveau")]
