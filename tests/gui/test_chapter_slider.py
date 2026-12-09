"""The slider of the frame preview: where the instants are, what the pointer and the keys ask
for, and the ticks of the chapters.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from bdstyler.gui.chapter_slider import ChapterSlider

SPAN = 60_000
WIDTH = 400


@pytest.fixture
def slider(qapp: QApplication) -> ChapterSlider:
    widget = ChapterSlider()
    widget.resize(WIDTH, 30)
    widget.set_span(SPAN)
    widget.show()
    return widget


class Heard:
    """What the slider asked for, in order."""

    def __init__(self, slider: ChapterSlider) -> None:
        self.seeks: list[int] = []
        self.steps: list[tuple[int, int]] = []
        self.values: list[int] = []
        slider.seekRequested.connect(self.seeks.append)
        slider.stepRequested.connect(lambda frames, seconds: self.steps.append((frames, seconds)))
        slider.valueChanged.connect(self.values.append)


def middle(slider: ChapterSlider, ms: int) -> QPoint:
    return QPoint(slider.chapter_x(ms), slider.height() // 2)


def ink_columns(
    slider: ChapterSlider, chapters: list[int], selected: int | None = None
) -> set[int]:
    """The columns of the row through the groove that painting the chapters changes."""
    row = slider.height() // 2
    slider.set_chapters([])
    before = slider.grab().toImage()
    slider.set_chapters(chapters, selected)
    after = slider.grab().toImage()
    return {x for x in range(before.width()) if before.pixel(x, row) != after.pixel(x, row)}


# --------------------------------------------------------------------------- #
# Span and handle
# --------------------------------------------------------------------------- #
class TestSpan:
    def test_the_slider_covers_the_span(self, slider: ChapterSlider) -> None:
        assert (slider.minimum(), slider.maximum()) == (0, SPAN)
        assert slider.isEnabled()

    @pytest.mark.parametrize("span", [None, 0, -5])
    def test_nothing_to_move_over_disables_it(
        self, slider: ChapterSlider, span: int | None
    ) -> None:
        slider.set_time(40_000)
        slider.set_span(span)
        assert (slider.minimum(), slider.maximum(), slider.value()) == (0, 0, 0)
        assert not slider.isEnabled()
        slider.set_span(1000)  # and a video brings it back
        assert (slider.maximum(), slider.isEnabled()) == (1000, True)

    def test_a_span_beyond_what_a_slider_counts_is_kept_in_range(
        self, slider: ChapterSlider
    ) -> None:
        slider.set_span(2**40)
        assert slider.maximum() == 2**31 - 1

    def test_set_time_moves_the_handle_and_says_nothing(self, slider: ChapterSlider) -> None:
        heard = Heard(slider)
        slider.set_time(12_345)
        assert slider.value() == 12_345
        slider.set_time(10 * SPAN)  # kept within the span
        assert slider.value() == SPAN
        slider.set_time(-1)
        assert slider.value() == 0
        assert (heard.seeks, heard.steps, heard.values) == ([], [], [])

    @pytest.mark.parametrize("ms", [2**31, 2**40, 360_000_000_000_000])
    def test_an_instant_beyond_what_a_slider_counts_is_kept_in_range(
        self, slider: ChapterSlider, ms: int
    ) -> None:
        slider.set_time(ms)  # a 32-bit integer is all ``setValue`` takes
        assert slider.value() == SPAN
        slider.set_span(None)  # nothing to move over, and still no error
        slider.set_time(ms)
        assert slider.value() == 0

    def test_the_slider_has_a_name_for_assistive_technology_and_the_keys_in_its_tip(
        self, slider: ChapterSlider
    ) -> None:
        assert slider.accessibleName()
        assert "Ctrl" in slider.toolTip()


class TestPlaces:
    def test_the_ends_of_the_span_are_the_ends_of_the_groove_and_it_runs_one_way(
        self, slider: ChapterSlider
    ) -> None:
        first, last = slider.chapter_x(0), slider.chapter_x(SPAN)
        assert 0 <= first < 24  # half a handle from the edge
        assert WIDTH - 24 < last <= WIDTH
        places = [slider.chapter_x(ms) for ms in range(0, SPAN + 1, 1000)]
        assert places == sorted(places)
        assert len(set(places)) > 50  # one pixel is about 160 ms here
        assert abs(slider.chapter_x(SPAN // 2) - (first + last) // 2) <= 1

    def test_an_instant_beyond_the_span_is_at_its_end(self, slider: ChapterSlider) -> None:
        assert slider.chapter_x(10 * SPAN) == slider.chapter_x(SPAN)
        assert slider.chapter_x(-5) == slider.chapter_x(0)

    def test_the_place_of_an_instant_gives_the_instant_back_to_the_pointer(
        self, slider: ChapterSlider
    ) -> None:
        heard = Heard(slider)
        for ms in (0, 1000, 31_337, 59_000, SPAN):
            QTest.mouseClick(
                slider,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
                middle(slider, ms),
            )
            assert abs(heard.seeks[-1] - ms) <= 2 * SPAN / WIDTH, ms  # two pixels


# --------------------------------------------------------------------------- #
# Pointer
# --------------------------------------------------------------------------- #
class TestPointer:
    def test_a_click_on_the_groove_jumps_there_and_moves_the_handle(
        self, slider: ChapterSlider
    ) -> None:
        heard = Heard(slider)
        QTest.mouseClick(
            slider,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            QPoint(WIDTH // 2, slider.height() // 2),
        )
        assert len(heard.seeks) == 1
        assert abs(heard.seeks[0] - SPAN // 2) <= 2 * SPAN / WIDTH
        assert slider.value() == heard.seeks[0]  # the handle is where the pointer asked

    def test_a_drag_follows_the_pointer(self, slider: ChapterSlider) -> None:
        heard = Heard(slider)
        row = slider.height() // 2
        left, right = QPoint(slider.chapter_x(5000), row), QPoint(slider.chapter_x(45_000), row)
        QTest.mousePress(slider, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, left)
        QTest.mouseMove(slider, QPoint((left.x() + right.x()) // 2, row))
        QTest.mouseMove(slider, right)
        QTest.mouseRelease(slider, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, right)
        assert heard.seeks == sorted(heard.seeks) and len(heard.seeks) == 3
        assert abs(heard.seeks[0] - 5000) <= 400 and abs(heard.seeks[-1] - 45_000) <= 400

    def test_the_pointer_beyond_the_ends_asks_for_the_ends(self, slider: ChapterSlider) -> None:
        heard = Heard(slider)
        row = slider.height() // 2
        QTest.mousePress(
            slider, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(2, row)
        )
        QTest.mouseMove(slider, QPoint(WIDTH + 200, row))  # dragged out of the widget
        QTest.mouseRelease(
            slider, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(WIDTH, row)
        )
        assert heard.seeks[0] <= SPAN // 20
        assert heard.seeks[1] == SPAN

    def test_the_end_of_a_drag_is_not_passed_on_to_the_panel(self, slider: ChapterSlider) -> None:
        release = QMouseEvent(
            QEvent.Type.MouseButtonRelease,
            QPointF(300, 10),
            QPointF(300, 10),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
        QApplication.sendEvent(slider, release)
        assert release.isAccepted()

    def test_only_the_left_button_drags(self, slider: ChapterSlider) -> None:
        heard = Heard(slider)
        move = QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(300, 10),
            QPointF(300, 10),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.RightButton,
            Qt.KeyboardModifier.NoModifier,
        )
        QApplication.sendEvent(slider, move)
        assert (heard.seeks, move.isAccepted()) == ([], False)

    def test_other_buttons_do_nothing(self, slider: ChapterSlider) -> None:
        heard = Heard(slider)
        QTest.mouseClick(
            slider,
            Qt.MouseButton.RightButton,
            Qt.KeyboardModifier.NoModifier,
            QPoint(WIDTH // 2, slider.height() // 2),
        )
        assert (heard.seeks, slider.value()) == ([], 0)

    def test_the_wheel_is_left_to_the_panel(self, slider: ChapterSlider) -> None:
        heard = Heard(slider)
        slider.set_time(1000)
        event = QWheelEvent(
            QPointF(100, 10),
            QPointF(100, 10),
            QPoint(0, 0),
            QPoint(0, 120),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        QApplication.sendEvent(slider, event)
        assert not event.isAccepted()  # it goes on to the scroll area
        assert (slider.value(), heard.seeks, heard.steps) == (1000, [], [])


# --------------------------------------------------------------------------- #
# Keyboard
# --------------------------------------------------------------------------- #
CTRL, SHIFT = Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.ShiftModifier


class TestKeys:
    @pytest.mark.parametrize(
        ("key", "modifier", "step"),
        [
            (Qt.Key.Key_Right, Qt.KeyboardModifier.NoModifier, (1, 0)),
            (Qt.Key.Key_Left, Qt.KeyboardModifier.NoModifier, (-1, 0)),
            (Qt.Key.Key_Up, Qt.KeyboardModifier.NoModifier, (1, 0)),
            (Qt.Key.Key_Down, Qt.KeyboardModifier.NoModifier, (-1, 0)),
            (Qt.Key.Key_Right, SHIFT, (0, 1)),
            (Qt.Key.Key_Left, SHIFT, (0, -1)),
            (Qt.Key.Key_PageUp, Qt.KeyboardModifier.NoModifier, (0, 10)),
            (Qt.Key.Key_PageDown, Qt.KeyboardModifier.NoModifier, (0, -10)),
            (Qt.Key.Key_PageUp, CTRL, (0, 60)),
            (Qt.Key.Key_PageDown, CTRL, (0, -60)),
            (Qt.Key.Key_Left, Qt.KeyboardModifier.KeypadModifier, (-1, 0)),  # the numeric pad
        ],
    )
    def test_a_key_asks_for_a_step(
        self,
        slider: ChapterSlider,
        key: Qt.Key,
        modifier: Qt.KeyboardModifier,
        step: tuple[int, int],
    ) -> None:
        heard = Heard(slider)
        slider.set_time(30_000)
        QTest.keyClick(slider, key, modifier)
        assert heard.steps == [step]
        assert (heard.seeks, slider.value()) == ([], 30_000)  # the owner moves the handle

    def test_home_and_end_ask_for_the_ends(self, slider: ChapterSlider) -> None:
        heard = Heard(slider)
        QTest.keyClick(slider, Qt.Key.Key_End)
        QTest.keyClick(slider, Qt.Key.Key_Home)
        assert heard.seeks == [SPAN, 0]
        assert heard.steps == []

    @pytest.mark.parametrize(
        ("key", "modifier"),
        [
            (Qt.Key.Key_A, Qt.KeyboardModifier.NoModifier),
            (Qt.Key.Key_Left, Qt.KeyboardModifier.AltModifier),
            (Qt.Key.Key_PageUp, SHIFT),
            (Qt.Key.Key_Right, CTRL),
            (Qt.Key.Key_Home, CTRL),
        ],
    )
    def test_the_other_keys_are_left_alone(
        self, slider: ChapterSlider, key: Qt.Key, modifier: Qt.KeyboardModifier
    ) -> None:
        heard = Heard(slider)
        slider.set_time(30_000)
        QTest.keyClick(slider, key, modifier)
        assert (heard.seeks, heard.steps, heard.values) == ([], [], [])
        assert slider.value() == 30_000  # not even the moves of QSlider itself

    def test_a_slider_with_nothing_to_move_over_hears_no_key(self, slider: ChapterSlider) -> None:
        heard = Heard(slider)
        slider.set_span(None)
        QTest.keyClick(slider, Qt.Key.Key_Right)
        QTest.keyClick(slider, Qt.Key.Key_End)
        assert (heard.seeks, heard.steps) == ([], [])


# --------------------------------------------------------------------------- #
# Chapters
# --------------------------------------------------------------------------- #
class TestChapters:
    def test_a_chapter_is_a_tick_where_its_instant_is(self, slider: ChapterSlider) -> None:
        x = slider.chapter_x(30_000)
        columns = ink_columns(slider, [30_000])
        assert columns == {x - 1, x}  # two pixels wide
        assert ink_columns(slider, [10_000, 50_000]) == {
            slider.chapter_x(ms) + shift for ms in (10_000, 50_000) for shift in (-1, 0)
        }

    def test_the_selected_chapter_is_stronger(self, slider: ChapterSlider) -> None:
        x = slider.chapter_x(30_000)
        assert len(ink_columns(slider, [30_000, 50_000], selected=30_000)) == 4 + 2
        assert {x - 2, x - 1, x, x + 1} <= ink_columns(slider, [30_000], selected=30_000)
        # a selection that is no chapter stresses nothing
        assert len(ink_columns(slider, [30_000], selected=31_000)) == 2

    def test_a_chapter_twice_or_out_of_order_is_one_tick(self, slider: ChapterSlider) -> None:
        assert ink_columns(slider, [50_000, 10_000, 50_000]) == ink_columns(
            slider, [10_000, 50_000]
        )

    def test_the_marks_can_be_read_back(self, slider: ChapterSlider) -> None:
        assert slider.chapters == () and slider.selected_chapter is None
        slider.set_chapters([50_000, 10_000], 10_000)
        assert slider.chapters == (50_000, 10_000) and slider.selected_chapter == 10_000
        slider.set_chapters([])
        assert slider.chapters == () and slider.selected_chapter is None

    def test_no_chapter_no_tick(self, slider: ChapterSlider) -> None:
        assert ink_columns(slider, []) == set()

    def test_without_a_span_there_is_nothing_to_mark(self, slider: ChapterSlider) -> None:
        slider.set_span(None)
        assert ink_columns(slider, [10_000, 50_000], selected=10_000) == set()
        slider.set_span(SPAN)  # the chapters were kept for the next video
        assert ink_columns(slider, [10_000, 50_000]) != set()

    def test_a_chapter_beyond_the_span_is_at_its_end(self, slider: ChapterSlider) -> None:
        columns = ink_columns(slider, [10 * SPAN])
        assert columns <= set(range(slider.chapter_x(SPAN) - 1, slider.chapter_x(SPAN) + 1))
        assert columns
