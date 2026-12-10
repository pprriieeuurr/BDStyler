"""The rulers along the view of a menu: their ticks, and where they sit when the view changes."""

from __future__ import annotations

import math
from collections.abc import Iterator

import pytest
from PySide6.QtCore import QPointF, QRect
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.menu_editor.rulers import (
    MARKER_COLOR,
    MIN_LABEL_PX,
    RULER_SIZE,
    TICK_COLOR,
    Rulers,
    tick_step,
)
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView

from .conftest import ZOOM

#: 1, 2, 5, 10, 20, 50, 100…, as a ruler counts.
LADDER = [factor * 10**power for power in range(8) for factor in (1, 2, 5)]


class TestTickStep:
    @pytest.mark.parametrize(
        ("zoom", "expected"),
        [
            (100.0, (1, 1)),
            (50.0, (1, 1)),
            (25.0, (2, 1)),
            (10.0, (5, 1)),
            (8.0, (10, 2)),  # the most the editor zooms in: a number each 10 px
            (2.0, (50, 10)),
            (1.0, (50, 10)),
            (0.5, (100, 20)),
            (0.25, (200, 40)),
            (0.1, (500, 100)),
            (0.05, (1000, 200)),  # the most the editor zooms out
        ],
    )
    def test_the_steps_at_a_zoom(self, zoom: float, expected: tuple[int, int]) -> None:
        assert tick_step(zoom) == expected

    def test_the_step_grows_as_the_zoom_drops(self) -> None:
        zooms = [0.05 * 1.03**n for n in range(300)]  # from the least zoom to beyond the most
        majors = [tick_step(zoom)[0] for zoom in zooms]
        assert majors == sorted(majors, reverse=True)
        assert majors[0] > majors[-1]

    def test_the_step_is_the_smallest_of_the_ladder_that_keeps_the_numbers_apart(self) -> None:
        for n in range(500):
            zoom = 0.02 * 1.03**n
            major, minor = tick_step(zoom)
            assert major in LADDER
            assert major * zoom >= MIN_LABEL_PX - 1e-6
            expected = next(step for step in LADDER if step * zoom >= MIN_LABEL_PX - 1e-9)
            assert major == expected
            assert major % minor == 0 and 1 <= minor <= major

    def test_a_tick_is_a_fifth_of_the_step_when_it_can_be(self) -> None:
        for zoom in (8.0, 4.0, 1.0, 0.5, 0.1, 0.05):
            major, minor = tick_step(zoom)
            assert minor * 5 == major

    @pytest.mark.parametrize("zoom", [0.0, -1.0, math.nan])
    def test_a_zoom_that_is_not_positive_is_refused(self, zoom: float) -> None:
        with pytest.raises(ValueError):
            tick_step(zoom)


@pytest.fixture
def fit_view(qapp: QApplication, doc: ProjectDocument) -> Iterator[MenuView]:
    """The main menu of ``doc`` in a shown view of 1100 × 700 pixels that fits the menu."""
    scene = MenuScene(doc, doc.project.menus[0].id)
    view = MenuView(scene)
    view.resize(1100, 700)
    view.show()
    qapp.processEvents()
    yield view
    view.close()
    scene.dispose()


def viewport_rect(view: MenuView) -> QRect:
    return view.viewport().geometry()


def rulers_of(view: MenuView) -> Rulers:
    return view._rulers


def assert_placed(view: MenuView) -> None:
    """The rulers are along the top and the left of the viewport, wherever it is."""
    rulers = rulers_of(view)
    vp = viewport_rect(view)
    assert rulers.horizontal.geometry() == QRect(
        vp.x(), vp.y() - RULER_SIZE, vp.width(), RULER_SIZE
    )
    assert rulers.vertical.geometry() == QRect(vp.x() - RULER_SIZE, vp.y(), RULER_SIZE, vp.height())
    assert rulers._corner.geometry() == QRect(
        vp.x() - RULER_SIZE, vp.y() - RULER_SIZE, RULER_SIZE, RULER_SIZE
    )
    assert rulers.horizontal.isVisible() and rulers.vertical.isVisible()


class TestHiddenByDefault:
    def test_a_new_view_has_no_rulers_and_the_viewport_it_always_had(
        self, fit_view: MenuView
    ) -> None:
        frame = fit_view.frameWidth()
        assert not fit_view.rulers_visible
        assert fit_view.viewportMargins().left() == fit_view.viewportMargins().top() == 0
        assert viewport_rect(fit_view) == QRect(
            frame, frame, fit_view.width() - 2 * frame, fit_view.height() - 2 * frame
        )
        rulers = rulers_of(fit_view)
        assert not rulers.horizontal.isVisible() and not rulers.vertical.isVisible()
        assert not fit_view.menu_scene.show_guides


class TestPlacement:
    def test_the_viewport_gives_up_a_margin_and_the_rulers_take_it(
        self, qapp: QApplication, fit_view: MenuView
    ) -> None:
        before = viewport_rect(fit_view)
        fit_view.set_rulers_visible(True)
        qapp.processEvents()
        assert fit_view.rulers_visible and fit_view.menu_scene.show_guides
        assert viewport_rect(fit_view) == QRect(
            before.x() + RULER_SIZE,
            before.y() + RULER_SIZE,
            before.width() - RULER_SIZE,
            before.height() - RULER_SIZE,
        )
        assert_placed(fit_view)

    def test_the_rulers_follow_a_resize_of_the_window(
        self, qapp: QApplication, fit_view: MenuView
    ) -> None:
        fit_view.set_rulers_visible(True)
        for size in ((900, 600), (1300, 800), (500, 400)):
            fit_view.resize(*size)
            qapp.processEvents()
            assert_placed(fit_view)

    def test_the_rulers_follow_the_scroll_bars_that_come_and_go(
        self, qapp: QApplication, fit_view: MenuView
    ) -> None:
        fit_view.set_rulers_visible(True)
        assert not fit_view.verticalScrollBar().isVisible()
        fit_view.zoom_by(4.0)  # the menu is larger than the view: scroll bars
        qapp.processEvents()
        assert fit_view.verticalScrollBar().isVisible()
        assert fit_view.horizontalScrollBar().isVisible()
        assert_placed(fit_view)
        fit_view.zoom_by(0.25)
        qapp.processEvents()
        assert_placed(fit_view)

    def test_the_menu_is_fitted_again_in_what_is_left(
        self, qapp: QApplication, fit_view: MenuView
    ) -> None:
        fit = fit_view.zoom
        fit_view.set_rulers_visible(True)
        smaller = fit_view.zoom
        assert smaller < fit
        # what fit_in_view gives for the viewport that is left, whatever the way to it
        fit_view.fit_in_view()
        assert fit_view.zoom == pytest.approx(smaller)
        # and it keeps following the window, as a view that was never zoomed by hand does
        fit_view.resize(800, 500)
        qapp.processEvents()
        assert fit_view.zoom < smaller

    def test_hiding_them_gives_back_the_viewport_and_the_fit_exactly(
        self, qapp: QApplication, fit_view: MenuView
    ) -> None:
        before, fit = viewport_rect(fit_view), fit_view.zoom
        fit_view.set_rulers_visible(True)
        fit_view.set_rulers_visible(False)
        qapp.processEvents()
        assert viewport_rect(fit_view) == before
        assert fit_view.zoom == pytest.approx(fit)
        assert not fit_view.rulers_visible and not fit_view.menu_scene.show_guides
        assert not rulers_of(fit_view).horizontal.isVisible()
        assert not rulers_of(fit_view).vertical.isVisible()

    def test_a_zoom_chosen_by_hand_is_not_changed_by_the_rulers(
        self, qapp: QApplication, editor_view: MenuView
    ) -> None:
        editor_view.set_rulers_visible(True)
        assert editor_view.zoom == ZOOM
        editor_view.set_rulers_visible(False)
        assert editor_view.zoom == ZOOM

    def test_showing_them_twice_or_hiding_them_twice_changes_nothing(
        self, qapp: QApplication, fit_view: MenuView
    ) -> None:
        fit_view.set_rulers_visible(False)
        before = viewport_rect(fit_view)
        fit_view.set_rulers_visible(True)
        shown = viewport_rect(fit_view)
        fit_view.set_rulers_visible(True)
        assert viewport_rect(fit_view) == shown != before

    def test_the_rulers_are_not_there_in_simulation(
        self, qapp: QApplication, fit_view: MenuView
    ) -> None:
        before = viewport_rect(fit_view)
        fit_view.set_rulers_visible(True)
        shown = viewport_rect(fit_view)
        scene = fit_view.menu_scene
        scene.set_simulation(True)
        qapp.processEvents()
        assert not fit_view.rulers_visible and viewport_rect(fit_view) == before
        assert scene.show_guides  # the choice is kept; the guides are not drawn in simulation
        scene.set_simulation(False)
        qapp.processEvents()
        assert fit_view.rulers_visible and viewport_rect(fit_view) == shown
        assert_placed(fit_view)

    def test_a_view_made_while_the_simulation_runs_has_none_until_it_ends(
        self, qapp: QApplication, doc: ProjectDocument
    ) -> None:
        scene = MenuScene(doc, doc.project.menus[0].id)
        scene.set_simulation(True)
        view = MenuView(scene)
        view.resize(800, 500)
        view.show()
        view.set_rulers_visible(True)
        qapp.processEvents()
        assert not view.rulers_visible
        scene.set_simulation(False)
        assert view.rulers_visible
        view.close()
        scene.dispose()


def picture(widget: object) -> QImage:
    image = widget.grab().toImage()  # type: ignore[attr-defined]
    assert not image.isNull()
    return image


#: Lighter than that, a pixel of a ruler is not its background (HSL lightness of 43 and 61) any
#: more: something is written there.
INK = 90


def written(image: QImage, columns: range, rows: range) -> list[tuple[int, int]]:
    """The pixels of a window of a ruler where a number is written.

    A number is drawn with the pixels of its strokes more or less covered, and which ones are
    fully covered is up to the font and its hinting: asking for the exact color of the text would
    ask for a font. The windows are those of the numbers, where no tick of the ruler is.
    """
    return [
        (column, row)
        for column in columns
        for row in rows
        if image.pixelColor(column, row).lightness() > INK
    ]


class TestWhatTheyShow:
    @pytest.fixture
    def view(self, qapp: QApplication, editor_view: MenuView) -> MenuView:
        editor_view.set_rulers_visible(True)
        qapp.processEvents()
        return editor_view

    def at(self, view: MenuView, x: float = 0.0, y: float = 0.0) -> QPointF:
        """Where a place of the menu is in the viewport."""
        return view.viewportTransform().map(QPointF(x, y))

    def test_the_numbers_are_ticks_a_step_apart_in_menu_pixels(self, view: MenuView) -> None:
        image = picture(rulers_of(view).horizontal)
        major, minor = tick_step(view.zoom)
        assert (major, minor) == (100, 20)  # at 50 %
        for position in range(0, 1901, minor):
            x = round(self.at(view, position).x())
            long = position % major == 0
            assert (
                image.pixelColor(x, 2) == TICK_COLOR
                if long
                else image.pixelColor(x, 2) != TICK_COLOR
            )
            assert image.pixelColor(x, RULER_SIZE - 3) == TICK_COLOR  # every tick reaches here
        # between two ticks, nothing
        between = round(self.at(view, 10).x())
        assert image.pixelColor(between, RULER_SIZE - 3) != TICK_COLOR

    def test_the_vertical_ruler_is_the_same_along_the_height(self, view: MenuView) -> None:
        image = picture(rulers_of(view).vertical)
        major, minor = tick_step(view.zoom)
        for position in range(0, 1081, minor):
            y = round(self.at(view, 0, position).y())
            long = position % major == 0
            assert (
                image.pixelColor(2, y) == TICK_COLOR
                if long
                else image.pixelColor(2, y) != TICK_COLOR
            )
            assert image.pixelColor(RULER_SIZE - 3, y) == TICK_COLOR

    def test_the_numbers_are_written_beside_the_long_ticks(self, view: MenuView) -> None:
        image = picture(rulers_of(view).horizontal)
        major, _ = tick_step(view.zoom)
        x = round(self.at(view, 500).x())
        # "500" is drawn right of its tick (three digits of a font fit in 21 pixels)
        assert written(image, range(x + 3, x + 24), range(12))
        # and not between it and the next number, where only short ticks are
        next_x = round(self.at(view, 500 + major).x())
        assert next_x - x > 40
        assert not written(image, range(x + 30, next_x - 4), range(12))

    def test_the_vertical_numbers_are_turned_along_the_ruler(self, view: MenuView) -> None:
        image = picture(rulers_of(view).vertical)
        y = round(self.at(view, 0, 500).y())
        # (the short ticks are in the last pixels of the width: the numbers are in the others)
        columns = range(RULER_SIZE - RULER_SIZE // 4 - 1)
        # the digits of "500" run upwards from the tick: above it, none below
        above = written(image, columns, range(y - 24, y - 2))
        below = written(image, columns, range(y + 2, y + 12))
        assert above and not below

    def test_the_numbers_follow_the_zoom(self, qapp: QApplication, view: MenuView) -> None:
        before = picture(rulers_of(view).horizontal)
        view.set_zoom(1.0)
        qapp.processEvents()
        after = picture(rulers_of(view).horizontal)
        assert before != after
        major, minor = tick_step(1.0)
        assert (major, minor) == (50, 10)
        long_ticks = [
            round(self.at(view, position).x())
            for position in range(0, 1921, major)
            if 0 <= round(self.at(view, position).x()) < after.width()
        ]
        assert len(long_ticks) >= 10
        assert all(after.pixelColor(x, 2) == TICK_COLOR for x in long_ticks)

    def test_the_numbers_follow_the_scrolling(self, qapp: QApplication, view: MenuView) -> None:
        view.set_zoom(2.0)
        qapp.processEvents()
        before = picture(rulers_of(view).horizontal)
        view.horizontalScrollBar().setValue(view.horizontalScrollBar().value() + 137)
        qapp.processEvents()
        assert picture(rulers_of(view).horizontal) != before

    def test_the_mouse_is_marked_on_both_rulers(self, qapp: QApplication, view: MenuView) -> None:
        rulers = rulers_of(view)
        assert rulers.horizontal.cursor_position is None
        view.cursorMoved.emit(300, 220)
        qapp.processEvents()
        assert (rulers.horizontal.cursor_position, rulers.vertical.cursor_position) == (300, 220)
        x = round(self.at(view, 300).x())
        y = round(self.at(view, 0, 220).y())
        assert picture(rulers.horizontal).pixelColor(x, 5) == MARKER_COLOR
        assert picture(rulers.vertical).pixelColor(5, y) == MARKER_COLOR
        view.cursorMoved.emit(400, 220)
        qapp.processEvents()
        assert picture(rulers.horizontal).pixelColor(x, 5) != MARKER_COLOR

    def test_what_is_in_the_menu_is_lighter_than_what_is_beside_it(self, view: MenuView) -> None:
        image = picture(rulers_of(view).horizontal)
        inside = image.pixelColor(round(self.at(view, 1000).x()) + 7, 8)
        outside = image.pixelColor(round(self.at(view, -300).x()), 8)
        assert inside != outside
