"""The parts of a window that hold it inside a small screen (issue #32, ``gui/screen_fit.py``).

The policy is tested with made-up geometries: the offscreen platform has one screen of 800x800,
so a smaller one is simulated by replacing ``screen_fit.available_geometry`` (``on_screen``), what
the windows ask. ``SMALL`` is 1024x576 points (1280x720 at 125 %) less a taskbar of 40 px: the
smallest screen that the windows are held to.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator

import pytest
import shiboken6
from PySide6.QtCore import QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QScreen
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollBar,
    QVBoxLayout,
    QWidget,
)

from bdstyler.gui import main_window, screen_fit
from bdstyler.gui.screen_fit import (
    FRAME_ROOM,
    FitLog,
    FitScrollArea,
    FittedDialog,
    moved_inside,
    natural_height,
    room,
    settle,
)

#: 1024x576 points (1280x720 at 125 %), a taskbar of 40 px taken out: the smallest target.
SMALL = QRect(0, 0, 1024, 536)
#: A 1920x1080 screen at 100 %.
LARGE = QRect(0, 0, 1920, 1040)
#: A screen so short that only a few lines of anything are left.
SHORT = QRect(0, 0, 1024, 300)
#: What a window may take on SMALL (its frame and the margin of the screen are left out).
BUDGET = room(SMALL)
#: A text that wraps in several lines at the width of a dialog.
WRAPPED = "mot " * 120


# ---------------------------------------------------------------------- the pure functions
class TestRectangles:
    def test_the_room_of_a_screen_is_what_is_left_of_its_usable_part(self) -> None:
        assert room(SMALL) == QSize(1024 - FRAME_ROOM.width(), 536 - FRAME_ROOM.height())
        assert room(QRect(0, 0, 10, 10)) == QSize(1, 1)  # never nothing

    @pytest.mark.parametrize(
        ("frame", "moved"),
        [
            (QRect(100, 100, 400, 300), QRect(100, 100, 400, 300)),  # inside: nowhere to go
            (QRect(100, 400, 400, 300), QRect(100, 236, 400, 300)),  # its bottom was below
            (QRect(900, 100, 400, 300), QRect(624, 100, 400, 300)),  # its right was beyond
            (QRect(-50, -20, 400, 300), QRect(0, 0, 400, 300)),  # its top left was out
            (QRect(100, 100, 400, 900), QRect(100, 0, 400, 900)),  # taller: the title stays
            (QRect(100, 100, 2000, 300), QRect(0, 100, 2000, 300)),  # wider: the left stays
        ],
    )
    def test_a_frame_is_moved_the_least_to_lie_inside_the_screen(
        self, frame: QRect, moved: QRect
    ) -> None:
        assert moved_inside(frame, SMALL) == moved

    def test_the_estimate_of_a_frame_is_the_one_of_the_main_window(self) -> None:
        """The two cannot import each other (this module is copied as it is): they must agree."""
        assert FRAME_ROOM == main_window._FRAME_ROOM

    def test_a_screen_that_does_not_start_at_the_origin(self) -> None:
        second = QRect(1920, 0, 1280, 680)  # to the right of the first, a taskbar on top: y 40
        assert moved_inside(QRect(1800, 0, 400, 300), QRect(1920, 40, 1280, 680)) == QRect(
            1920, 40, 400, 300
        )
        assert moved_inside(QRect(2900, 500, 400, 300), second) == QRect(2800, 380, 400, 300)


# ---------------------------------------------------------------------- the parts that give way
def form_rows(rows: int, wrapped: str = "") -> tuple[QWidget, QFormLayout, QComboBox]:
    """A form of ``rows`` lines, the first of which is a list, and a text that wraps: what a
    settings box is made of."""
    content = QWidget()
    form = QFormLayout(content)
    combo = QComboBox()
    combo.addItems(["un", "deux", "trois"])
    form.addRow("Choix :", combo)
    for number in range(rows):
        form.addRow(f"Ligne {number} :", QLabel("valeur"))
    if wrapped:
        text = QLabel(wrapped)
        text.setWordWrap(True)
        form.addRow(text)
    return content, form, combo


class Toy(FittedDialog):
    """A dialog with a form that scrolls and a log that is read: what the real ones are made of."""

    def __init__(self, wrapped: str = "") -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        content, self.form, self.combo = form_rows(14, wrapped)
        self.area = FitScrollArea(content)
        layout.addWidget(self.area)
        self.log = FitLog(120)
        layout.addWidget(self.log, 1)
        self.setMinimumWidth(480)


class Message(FittedDialog):
    """A dialog with a text of its own that wraps (the result of an operation) and a log."""

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        self.message = QLabel("court")
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        layout.addWidget(FitLog(120), 1)
        self.setMinimumWidth(400)


class Plain(QDialog):
    """``Toy`` as it would be without this module: the form and the log in the layout."""

    def __init__(self, wrapped: str = "") -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        content, _, _ = form_rows(14, wrapped)
        layout.addWidget(content)
        log = QPlainTextEdit()
        log.setMinimumHeight(120)
        layout.addWidget(log, 1)
        self.setMinimumWidth(480)


@pytest.fixture
def toy(qapp: QApplication) -> Iterator[Callable[..., Toy]]:
    """``toy(wrapped="")``: a dialog, not yet shown (``wrapped``: a text that wraps)."""
    made: list[QDialog] = []

    def make(wrapped: str = "") -> Toy:
        dialog = Toy(wrapped)
        made.append(dialog)
        return dialog

    yield make
    for dialog in made:
        shiboken6.delete(dialog)


class TestTheParts:
    def test_where_the_screen_holds_it_a_dialog_is_what_it_is_without_the_parts(
        self, toy: Callable[..., Toy], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(LARGE)
        dialog, plain = toy(), Plain()
        try:
            for window in (dialog, plain):
                window.show()
                QApplication.processEvents()
            assert dialog.minimumSizeHint() == plain.minimumSizeHint()
            assert dialog.log.minimumHeight() == 120
            assert dialog.area.verticalScrollBar().maximum() == 0  # all of the form is in view
        finally:
            shiboken6.delete(plain)

    def test_where_it_does_not_the_area_scrolls_and_the_log_keeps_a_few_lines(
        self, toy: Callable[..., Toy], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(SHORT)
        dialog = toy()
        dialog.show()
        QApplication.processEvents()
        assert dialog.height() <= room(SHORT).height()
        assert dialog.minimumSizeHint().height() < natural_height(dialog)
        assert dialog.area.verticalScrollBar().maximum() > 0  # what does not fit is reached
        lines = 4 * dialog.log.fontMetrics().lineSpacing()
        assert lines <= dialog.log.minimumHeight() < 120  # the log gives way, to a few lines
        assert dialog.log.height() >= lines
        form = 4 * dialog.area.fontMetrics().height()  # and the form keeps a few lines in view
        assert dialog.area.minimumSizeHint().height() >= form
        assert dialog.area.height() >= form

    def test_the_parts_come_back_to_what_they_were_when_the_screen_holds_them_again(
        self, toy: Callable[..., Toy], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(SHORT)
        dialog = toy()
        dialog.show()
        shrunk = dialog.minimumSizeHint().height()
        on_screen(LARGE)
        settle(dialog)
        assert dialog.minimumSizeHint().height() > shrunk
        assert dialog.minimumSizeHint().height() == natural_height(dialog)
        assert dialog.minimumHeight() == dialog.minimumSizeHint().height()  # at once, not later
        assert dialog.log.minimumHeight() == 120

    def test_the_bar_of_the_area_has_its_room_only_where_the_area_scrolls(
        self, toy: Callable[..., Toy], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(LARGE)
        dialog = toy()
        dialog.show()
        content = dialog.area.widget().minimumSizeHint().width()
        assert dialog.area.minimumSizeHint().width() == content  # as wide as without the area
        on_screen(SHORT)
        settle(dialog)
        assert dialog.area.minimumSizeHint().width() > content  # the bar needs its own room

    def test_an_area_that_has_the_height_it_asks_for_shows_no_bar_for_it_to_ask_less(
        self, qapp: QApplication
    ) -> None:
        """A bar narrows the viewport: a wrapped text takes a line more, and the area, which asks
        for the lines of the width it has without a bar, would ask for too little for ever. So it
        shows no bar where it asks for all of its contents, even when it was squeezed for a moment
        (a part of the dialog that appears)."""
        text = QLabel(WRAPPED)
        text.setWordWrap(True)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(text)
        bar = QScrollBar().sizeHint().width()
        # a width where the bar costs a line to the text
        width = next(
            w for w in range(300, 900) if text.heightForWidth(w - bar) > text.heightForWidth(w)
        )
        area = FitScrollArea(content)
        area.resize(width, 400)
        area.show()
        QApplication.processEvents()
        area.resize(width, 60)  # squeezed
        QApplication.processEvents()
        area.resize(width, area.natural_minimum())  # and given what it asks for
        QApplication.processEvents()
        assert area.verticalScrollBar().maximum() == 0
        shiboken6.delete(area)

    def test_the_area_asks_for_the_lines_that_a_wrapped_text_takes_at_its_width(
        self, toy: Callable[..., Toy], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(LARGE)
        dialog = toy(wrapped=WRAPPED)
        dialog.show()
        QApplication.processEvents()
        area, content = dialog.area, dialog.area.widget()
        layout = content.layout()
        assert layout is not None
        needed = layout.totalMinimumHeightForWidth(area.width())
        assert needed > content.minimumSizeHint().height()  # the text wraps in more lines
        assert area.minimumSizeHint().height() == needed
        assert area.sizeHint().height() == content.heightForWidth(area.width())

    def test_the_area_asks_for_the_height_that_it_gives_its_contents(
        self, qapp: QApplication
    ) -> None:
        """The scroll area gives contents with wrapped texts the height that they prefer at their
        width, which is more than the least of their layout where a widget may be lower than it
        hints (a button that the style sheet allows 30 px, in a font that makes it 32): an area
        that asked for the least would cut the end of its contents off, with no bar to reach it."""
        button = QPushButton("Bouton")
        button.setStyleSheet("min-height: 2px")  # far lower than its text makes it
        text = QLabel(WRAPPED)
        text.setWordWrap(True)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.addWidget(button)
        layout.addWidget(text)
        area = FitScrollArea(content)
        area.resize(400, 800)
        area.show()
        QApplication.processEvents()
        assert layout.totalHeightForWidth(400) > layout.totalMinimumHeightForWidth(400)
        area.resize(400, area.natural_minimum())
        QApplication.processEvents()
        assert area.verticalScrollBar().maximum() == 0
        shiboken6.delete(area)

    def test_the_area_counts_the_bar_that_scrolls_it_sideways(self, qapp: QApplication) -> None:
        """Contents wider than the area (a message with a long path) make it scroll sideways: that
        bar takes room under them, which an area that did not count it would cut off."""
        wide = QWidget()
        wide.setFixedSize(500, 20)
        text = QLabel(WRAPPED)
        text.setWordWrap(True)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.addWidget(wide)
        layout.addWidget(text)
        area = FitScrollArea(content)
        area.resize(400, 800)
        area.show()
        QApplication.processEvents()
        assert area.horizontalScrollBar().isVisible()
        area.resize(400, area.natural_minimum())
        QApplication.processEvents()
        assert area.verticalScrollBar().maximum() == 0
        shiboken6.delete(area)

    def test_the_dialog_follows_the_contents_of_the_area_when_they_ask_for_more(
        self, toy: Callable[..., Toy], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(LARGE)
        dialog = toy()
        dialog.show()
        QApplication.processEvents()
        before = dialog.minimumSizeHint().height()
        dialog.form.addRow("Encore :", QLabel("valeur"))
        QApplication.processEvents()
        assert dialog.minimumSizeHint().height() > before

    def test_the_dialog_follows_the_width_of_the_area_when_a_wrapped_text_changes_lines(
        self, toy: Callable[..., Toy], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(LARGE)
        dialog = toy(wrapped=WRAPPED)
        dialog.show()
        QApplication.processEvents()
        narrow = dialog.minimumSizeHint().height()
        dialog.resize(dialog.width() + 600, dialog.height())
        QApplication.processEvents()
        assert dialog.minimumSizeHint().height() < narrow  # fewer lines

    def test_the_area_paints_nothing_of_its_own_so_that_the_background_of_the_dialog_shows(
        self, toy: Callable[..., Toy], on_screen: Callable[[QRect], None]
    ) -> None:
        """The modern interface gives its dialogs a background by a style sheet, not by the
        palette: an area that filled its viewport with the palette's would be a patch of another
        color in the dialog."""
        on_screen(LARGE)
        dialog = toy()
        dialog.setStyleSheet("QDialog { background: #123456; }")
        dialog.show()
        QApplication.processEvents()
        image = dialog.grab().toImage()
        margin_of_the_form = dialog.area.widget().mapTo(dialog, QPoint(2, 2))
        assert image.pixelColor(2, 2).name() == "#123456"  # the margin of the dialog
        assert image.pixelColor(margin_of_the_form).name() == "#123456"

    def test_the_log_hints_at_its_minimum_and_says_what_a_text_box_asks_above_it(
        self, qapp: QApplication
    ) -> None:
        log = FitLog(120)
        assert log.sizeHint().height() == log.minimumHeight() == 120
        assert log.comfort() > 0  # a text box hints at more than that
        shiboken6.delete(log)

    def test_a_dialog_opens_inside_its_screen(
        self, toy: Callable[..., Toy], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(SMALL)
        dialog = toy()
        dialog.show()
        QApplication.processEvents()
        assert dialog.width() <= BUDGET.width() and dialog.height() <= BUDGET.height()
        assert SMALL.contains(dialog.frameGeometry()), dialog.frameGeometry()

    def test_a_dialog_that_needs_little_opens_as_small_where_the_screen_is_short(
        self, qapp: QApplication, on_screen: Callable[[QRect], None]
    ) -> None:
        """Not stretched to the room that the screen leaves, where Qt would not have made it so
        big: the default size of a window (640x480) is not what it is bounded to."""
        sizes: list[QSize] = []
        for usable in (LARGE, SMALL):
            on_screen(usable)
            dialog = FittedDialog()
            QVBoxLayout(dialog).addWidget(QLabel("x"))
            dialog.show()
            sizes.append(dialog.size())
            shiboken6.delete(dialog)
        assert sizes[0] == sizes[1]
        assert sizes[1].height() < BUDGET.height() // 2

    def test_a_minimum_that_the_window_set_itself_is_lowered_to_what_the_screen_holds(
        self, qapp: QApplication, on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(SMALL)
        dialog = FittedDialog()
        QVBoxLayout(dialog).addWidget(QLabel("x"))
        dialog.setMinimumSize(1200, 700)  # more than the screen holds
        dialog.show()
        assert dialog.minimumSize() == BUDGET
        assert dialog.size() == BUDGET
        shiboken6.delete(dialog)

    def test_a_dialog_that_grows_is_brought_back_inside_its_screen(
        self, toy: Callable[..., Toy], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(SMALL)
        dialog = toy()
        dialog.show()
        dialog.move(300, 380)  # low on the screen
        dialog.resize(dialog.width(), 470)  # and it has grown
        dialog.keep_inside()
        QApplication.processEvents()
        assert SMALL.contains(dialog.frameGeometry()), dialog.frameGeometry()


def no_screen(widget: QWidget) -> QRect:
    raise RuntimeError("the screen cannot be asked")


class TestWhereTheScreenCannotBeAsked:
    """Fitting a dialog is best effort: it is shown, and works, whatever the screen says."""

    @pytest.fixture(autouse=True)
    def broken(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(screen_fit, "available_geometry", no_screen)

    def test_a_dialog_is_shown_although_it_cannot_be_fitted(
        self, toy: Callable[..., Toy], caplog: pytest.LogCaptureFixture
    ) -> None:
        dialog = toy()
        with caplog.at_level(logging.ERROR, logger=screen_fit.__name__):
            dialog.show()
        assert dialog.isVisible()  # a modal dialog that is not shown is waited for for ever
        assert "could not be fitted" in caplog.text

    def test_a_dialog_that_cannot_be_given_its_room_is_left_as_it_is(
        self, toy: Callable[..., Toy], caplog: pytest.LogCaptureFixture
    ) -> None:
        dialog = toy()
        dialog.show()
        size = dialog.size()
        with caplog.at_level(logging.ERROR, logger=screen_fit.__name__):
            dialog.make_room()  # the end of an operation goes on to show its result
        assert dialog.isVisible() and dialog.size() == size
        assert "its room" in caplog.text

    def test_a_dialog_that_cannot_be_brought_back_inside_does_not_fail_in_its_timer(
        self, toy: Callable[..., Toy], caplog: pytest.LogCaptureFixture
    ) -> None:
        dialog = toy()
        dialog.show()
        with caplog.at_level(logging.ERROR, logger=screen_fit.__name__):
            dialog._keep_inside_now()  # an error out of a timer is reported as a crash
        assert "brought back inside" in caplog.text


class TestAScreenThatDoesNotAnswer:
    """The queries that a dialog makes in the middle of an operation never fail: a screen that
    cannot be asked (Qt says that there may be none) puts no limit on the window."""

    @pytest.fixture(autouse=True)
    def unreported(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(screen_fit, "_no_screen_reported", False)

    @pytest.mark.parametrize("failure", ["fails", "none"])
    def test_the_window_is_then_what_it_would_be_without_the_module(
        self,
        qapp: QApplication,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
        failure: str,
    ) -> None:
        def screen_of(widget: QWidget) -> QScreen | None:
            if failure == "fails":
                raise RuntimeError("the screen cannot be asked")
            return None

        monkeypatch.setattr(screen_fit, "_screen_of", screen_of)
        widget = QWidget()
        try:
            with caplog.at_level(logging.ERROR, logger=screen_fit.__name__):
                first = screen_fit.available_geometry(widget)
                second = screen_fit.available_geometry(widget)
            assert first == second
            assert room(first).height() > 10_000  # more than any screen holds
            assert caplog.text.count("could not be asked") == 1  # said once, not at every query
            assert not screen_fit.too_high(widget, extra=5_000)
            assert screen_fit.bounded_height(widget, 4_000) == 4_000
            settle(widget)  # no error
        finally:
            shiboken6.delete(widget)


class TestTheLinesOfAText:
    """Qt leaves the lines that a wrapped text takes out of the minimum of a window."""

    @staticmethod
    def lines(dialog: Message) -> tuple[int, int]:
        """The minimum that the dialog has, and what its layout asks at its width."""
        layout = dialog.layout()
        assert layout is not None
        return layout.totalMinimumSize().height(), layout.totalMinimumHeightForWidth(dialog.width())

    def test_a_dialog_is_made_as_high_as_its_texts_need_where_the_screen_holds_it(
        self, qapp: QApplication, on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(LARGE)
        dialog = Message()
        dialog.show()
        dialog.message.setText(WRAPPED)
        QApplication.processEvents()
        plain, wrapped = self.lines(dialog)
        assert wrapped > plain + 40  # a few lines more than the minimum
        dialog.make_room()
        assert dialog.height() >= wrapped
        shiboken6.delete(dialog)

    def test_and_never_higher_than_the_screen_holds(
        self, qapp: QApplication, on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(SHORT)  # where the log has given way: what the dialog asks for at least
        dialog = Message()
        dialog.show()
        dialog.message.setText(WRAPPED)
        dialog.make_room()
        plain, wrapped = self.lines(dialog)
        shiboken6.delete(dialog)
        assert wrapped > plain + 40
        usable = QRect(0, 0, 1920, (plain + wrapped) // 2 + FRAME_ROOM.height())
        on_screen(usable)  # holds that minimum of the dialog, and not what its texts need
        dialog = Message()
        dialog.show()
        dialog.message.setText(WRAPPED)
        dialog.make_room()
        assert plain <= dialog.height() <= room(usable).height()
        shiboken6.delete(dialog)


class TestTheKeyboard:
    def test_the_area_is_no_stop_of_the_keyboard(
        self, toy: Callable[..., Toy], on_screen: Callable[[QRect], None]
    ) -> None:
        """The first control has the focus when a dialog opens, as without the area, and Tab goes
        from one control to the next: the area is not one of the stops."""
        on_screen(LARGE)
        dialog = toy()
        dialog.show()
        dialog.activateWindow()
        QApplication.processEvents()
        assert dialog.focusWidget() is dialog.combo
        assert dialog.area.focusPolicy() == Qt.FocusPolicy.NoFocus

    def test_a_control_that_shift_tab_reaches_from_below_the_area_is_brought_into_view(
        self, toy: Callable[..., Toy], on_screen: Callable[[QRect], None]
    ) -> None:
        """Qt scrolls an area to the control that Tab reaches inside it, not to the one that
        Shift+Tab reaches from the control after it."""
        on_screen(SHORT)
        dialog = toy()
        last = QLineEdit()
        dialog.form.addRow("Fin :", last)
        dialog.log.setReadOnly(True)  # as the logs of the dialogs are: Tab leaves them
        QWidget.setTabOrder(last, dialog.log)  # the end of the form, then the log
        dialog.show()
        dialog.activateWindow()
        QApplication.processEvents()
        area = dialog.area
        assert area.verticalScrollBar().maximum() > 0
        assert area.verticalScrollBar().value() == 0  # the end of the form is out of view
        dialog.log.setFocus()
        QTest.keyClick(dialog.log, Qt.Key.Key_Backtab)
        assert dialog.focusWidget() is last
        assert area.verticalScrollBar().value() > 0
        top_left = last.mapTo(area.viewport(), QPoint(0, 0))
        assert area.viewport().rect().contains(QRect(top_left, last.size()))

    def test_a_click_does_not_move_the_form_under_the_pointer(
        self, toy: Callable[..., Toy], on_screen: Callable[[QRect], None]
    ) -> None:
        """A control that is partly in view and is clicked takes the focus where it is: the form
        does not slide under the pointer, which would make the click miss."""
        on_screen(SHORT)
        dialog = toy()
        last = QLineEdit()
        dialog.form.addRow("Fin :", last)
        dialog.show()
        dialog.activateWindow()
        QApplication.processEvents()
        last.setFocus(Qt.FocusReason.MouseFocusReason)
        QApplication.processEvents()
        assert dialog.focusWidget() is last
        assert dialog.area.verticalScrollBar().value() == 0


class TestTheWheel:
    @staticmethod
    def turn_over(dialog: QDialog, widget: QWidget) -> None:
        """A wheel turned over ``widget``: it comes from the window system, as a real one does."""
        window = dialog.windowHandle()
        assert window is not None
        QTest.wheelEvent(window, QPointF(widget.mapTo(dialog, QPoint(5, 5))), QPoint(0, -120))
        QApplication.processEvents()

    def test_a_list_that_is_only_passed_over_does_not_change_and_the_area_scrolls(
        self, toy: Callable[..., Toy], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(SHORT)
        dialog = toy()
        dialog.show()
        dialog.activateWindow()
        dialog.log.setFocus()
        QApplication.processEvents()
        assert not dialog.combo.hasFocus()
        self.turn_over(dialog, dialog.combo)
        assert dialog.combo.currentIndex() == 0  # a wheel turned to scroll changes no setting
        assert dialog.area.verticalScrollBar().value() > 0  # it went on to the area

    def test_a_list_that_has_the_focus_takes_the_wheel(
        self, toy: Callable[..., Toy], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(SHORT)
        dialog = toy()
        dialog.show()
        dialog.activateWindow()
        dialog.combo.setFocus()
        QApplication.processEvents()
        assert dialog.combo.hasFocus()
        self.turn_over(dialog, dialog.combo)
        assert dialog.combo.currentIndex() == 1
        assert dialog.area.verticalScrollBar().value() == 0

    def test_where_nothing_scrolls_the_list_is_what_it_was(
        self, toy: Callable[..., Toy], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(LARGE)
        dialog = toy()
        dialog.show()
        dialog.activateWindow()
        dialog.log.setFocus()
        QApplication.processEvents()
        assert dialog.area.verticalScrollBar().maximum() == 0
        assert not dialog.combo.hasFocus()  # unlike in the tabs of the main window
        self.turn_over(dialog, dialog.combo)
        assert dialog.combo.currentIndex() == 1  # a wheel over a list changes it, as in any window
