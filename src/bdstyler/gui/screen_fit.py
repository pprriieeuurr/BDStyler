"""Keeps a window inside the screen that it is on.

Qt does not make a window smaller than the minimum that its layout asks for. The compile dialog
asks for 842 px in height while it compiles (Segoe UI, 9 points), more than the usable part of many
laptop screens: the bottom of the dialog, with the messages and the buttons, stays below the
screen. This module is what the windows that report on a long operation use to hold on a small
screen:

* :func:`room` and :func:`moved_inside` are pure functions on rectangles (what a window may take
  of a screen, a frame moved inside it): the policy, testable with made-up geometries;
  :func:`available_geometry` is the one place that asks the screen;
* :class:`FitScrollArea` and :class:`FitLog` are the parts of a window that give way where the
  screen is too short for the window as it is: the settings scroll, the log gets a smaller
  minimum. Where the screen holds the window, they are what they would be without this module
  (:func:`settle`);
* :func:`fit_to_screen` gives a window that is about to be shown a size that its screen holds, and
  :func:`keep_inside` brings back a window that has grown since; :class:`FittedDialog` does both
  for a dialog, which may say the size it prefers (:meth:`FittedDialog.preferred_size`).

All the sizes are logical pixels (device independent), as ``QScreen.availableGeometry()`` gives
them: the scaling of the screen (125 %, 150 %) is already in them.
"""

from __future__ import annotations

import logging

from PySide6.QtCore import QCoreApplication, QEvent, QObject, QRect, QSize, Qt, QTimer
from PySide6.QtGui import (
    QCursor,
    QFocusEvent,
    QGuiApplication,
    QResizeEvent,
    QScreen,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QComboBox,
    QDialog,
    QFrame,
    QPlainTextEdit,
    QScrollArea,
    QSlider,
    QTabBar,
    QWidget,
)

__all__ = [
    "BY_KEYBOARD",
    "FRAME_ROOM",
    "FitLog",
    "FitScrollArea",
    "FittedDialog",
    "WheelGuard",
    "ask_again",
    "available_geometry",
    "bounded_height",
    "fit_to_screen",
    "keep_inside",
    "moved_inside",
    "natural_height",
    "room",
    "settle",
    "too_high",
]

_LOG = logging.getLogger(__name__)

#: What the frame of a window (borders, title bar) and the margin of the screen take from the
#: usable part of the screen: the estimate that is used until the window is shown and its real
#: frame is known. The main window makes the same estimate (``main_window._FRAME_ROOM``): this
#: module imports nothing of the interface, so that it can be copied as it is.
FRAME_ROOM = QSize(32, 64)
#: The usable part of a screen that cannot be asked: more than any screen holds, so that nothing
#: is too high (:func:`available_geometry`), and whether that has been written to the journal.
_NO_LIMIT = QRect(0, 0, 1 << 16, 1 << 16)
_no_screen_reported = False
#: The lines of text that a scroll area, or a log, keeps at least when the window is squeezed.
_MIN_LINES = 4
_MIN_LOG_LINES = 5
#: What brings the focus to a control from the keyboard.
BY_KEYBOARD = (
    Qt.FocusReason.TabFocusReason,
    Qt.FocusReason.BacktabFocusReason,
    Qt.FocusReason.ShortcutFocusReason,
)


# ---------------------------------------------------------------------- pure functions
def room(available: QRect) -> QSize:
    """What the contents of a window may take on a screen whose usable part is ``available``."""
    return QSize(
        max(1, available.width() - FRAME_ROOM.width()),
        max(1, available.height() - FRAME_ROOM.height()),
    )


def moved_inside(frame: QRect, available: QRect) -> QRect:
    """``frame`` (a window with its borders) moved the least to lie inside ``available``.

    A window larger than the screen keeps its top left corner in view: the title bar stays
    reachable.
    """
    width = min(frame.width(), available.width())
    height = min(frame.height(), available.height())
    x = min(max(frame.x(), available.x()), available.x() + available.width() - width)
    y = min(max(frame.y(), available.y()), available.y() + available.height() - height)
    return QRect(x, y, frame.width(), frame.height())


# ---------------------------------------------------------------------- the screen of a window
def _screen_of(widget: QWidget) -> QScreen:
    """The screen that ``widget`` is on. For a window that is not shown: the screen of its parent
    window, else that of the pointer."""
    window = widget.window()
    handle = window.windowHandle()
    if window.isVisible() and handle is not None and handle.screen() is not None:
        return handle.screen()
    parent = window.parentWidget()
    if parent is not None:
        return _screen_of(parent)
    return QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()


def available_geometry(widget: QWidget) -> QRect:
    """The usable part (the taskbar left out) of the screen of ``widget``. The tests replace this
    function to simulate a small screen.

    It never fails: the dialogs ask it in the middle of what they do (the start of a compilation,
    of a burn, the end of one), where an error would leave a dialog that can neither go on nor be
    closed. A screen that cannot be asked (Qt says that there may be none, or the query fails)
    puts no limit on the window, which is then what it would be without this module; the reason
    is written to the journal, once.
    """
    global _no_screen_reported
    try:
        return _screen_of(widget).availableGeometry()
    except Exception:  # best effort, as the rest of this module (see FittedDialog)
        if not _no_screen_reported:
            _no_screen_reported = True
            _LOG.exception("The screen of a window could not be asked: its size is not limited")
        return _NO_LIMIT


def bounded_height(widget: QWidget, height: int) -> int:
    """``height`` cut to what the screen of ``widget`` leaves a window."""
    return min(height, room(available_geometry(widget)).height())


# ---------------------------------------------------------------------- the parts that give way
def ask_again(widget: QWidget) -> None:
    """The minimum of ``widget`` has changed: the boxes that hold it, up to the window, ask for it
    again at once. Qt hands such a change up one box at a time, through events: a window that
    worked out its minimum in the meantime would be told the old one."""
    parent = widget.parentWidget()
    while parent is not None:
        parent.updateGeometry()
        parent = parent.parentWidget()


class Shrinkable:
    """A part of a window whose minimum height drops where the screen is short."""

    _shrunk = False

    def natural_minimum(self) -> int:
        """The minimum height of the part where the screen holds the window with the part in
        full: it is what the window asks for."""
        raise NotImplementedError

    def shrunk_minimum(self) -> int:
        """The minimum height of the part where the screen does not."""
        raise NotImplementedError

    def minimum_changed(self) -> None:
        """Tells the layout that the minimum is another."""
        raise NotImplementedError

    def current_minimum(self) -> int:
        return self.shrunk_minimum() if self._shrunk else self.natural_minimum()

    def extra_when_natural(self) -> int:
        """What the window asks for in addition once the part is no longer shrunk."""
        return max(0, self.natural_minimum() - self.current_minimum())

    def shrink(self, shrunk: bool) -> None:
        if shrunk != self._shrunk:
            self._shrunk = shrunk
            self.minimum_changed()


class FitLog(Shrinkable, QPlainTextEdit):
    """The log of an operation: ``natural`` px high at least, a few lines on a short screen.

    It hints at its minimum, not at the 192 px of a text box. The box that holds it is laid out
    at the height of its hints, whatever its minimum, so that a window that is as small as its
    layout allows is short of the difference: the layout takes it from the biggest part, which
    is the settings, and they scroll where nothing needs to. A window that wants a roomier log
    adds :meth:`comfort`.
    """

    def __init__(self, natural: int, parent: QWidget | None = None) -> None:
        QPlainTextEdit.__init__(self, parent)
        self._natural = natural
        self._lines = _MIN_LOG_LINES
        self.setMinimumHeight(natural)

    def natural_minimum(self) -> int:
        return self._natural

    def shrunk_minimum(self) -> int:
        # a few lines of text, give or take the frame and the margin of the document
        return self._lines * self.fontMetrics().lineSpacing() + 8

    def keep_lines(self, lines: int) -> None:
        """The lines that the log keeps where the screen is short: five, which a log that is read
        by scrolling it needs, or fewer once what it says is also on show elsewhere (the message
        that ends an operation is both in the log and under it)."""
        if lines != self._lines:
            self._lines = lines
            if self._shrunk:
                self.minimum_changed()

    def minimum_changed(self) -> None:
        self.setMinimumHeight(self.current_minimum())
        ask_again(self)

    def sizeHint(self) -> QSize:
        return QSize(super().sizeHint().width(), self._natural)

    def comfort(self) -> int:
        """What a text box hints at above the minimum of the log."""
        return max(0, QPlainTextEdit.sizeHint(self).height() - self._natural)


class WheelGuard(QObject):
    """A list, a number box, a slider or a row of tabs that is only passed over does not take the
    wheel: it goes to the area that holds it (a wheel turned to scroll must not change a setting).
    In a window, that is while the area scrolls: where it has nothing to scroll, they are what
    they always were. With ``always`` (the tabs on the right of the main window), they take the
    wheel only once they have the focus."""

    def __init__(self, area: QScrollArea, *, always: bool = False) -> None:
        super().__init__(area)
        self._area, self._always = area, always

    def protect(self, content: QWidget) -> None:
        """Guards the lists, the number boxes, the sliders and the rows of tabs that ``content``
        holds now: called again for those of a form that is made again."""
        for control in content.findChildren(QWidget):
            if isinstance(control, (QComboBox, QAbstractSpinBox, QSlider)):
                control.installEventFilter(self)
                control.setFocusPolicy(Qt.FocusPolicy.StrongFocus)  # not by the wheel alone
            elif isinstance(control, QTabBar):  # a click on it leaves the keyboard where it was
                control.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            event.type() == QEvent.Type.Wheel
            and isinstance(watched, QWidget)
            and not watched.hasFocus()
            and (self._always or self._area.verticalScrollBar().maximum() > 0)
        ):
            event.ignore()
            return True
        return False


class _FocusFollower(QObject):
    """Brings into view the control that the keyboard reaches. Qt does it for a Tab pressed inside a
    scroll area, not for the Shift+Tab pressed in the control that follows the area. A click does
    not scroll: a control that is half in view would slide away from under the pointer."""

    def __init__(self, area: QScrollArea) -> None:
        super().__init__(area)
        self._area = area

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            event.type() == QEvent.Type.FocusIn
            and isinstance(watched, QWidget)
            and isinstance(event, QFocusEvent)
            and event.reason() in BY_KEYBOARD
        ):
            self._area.ensureWidgetVisible(watched)
        return False


class FitScrollArea(Shrinkable, QScrollArea):
    """The part of a window that scrolls where the screen is too short for everything.

    Where the screen holds the window, the area is as high as its contents at the minimum and
    hints at the height of its contents (a plain scroll area stops at 24 lines of text): the
    window is what it would be without the area, and no bar is shown: it would narrow the
    contents, a wrapped text would take a line more, and the area, which asks for the lines of
    the width that it has, would ask for too little for ever. Where it does not, the minimum is a
    few lines, so that the other parts keep their room, and the area scrolls. The area is no stop
    of the keyboard: its controls are, as they would be without it, and the one that is reached
    is brought into view.
    """

    def __init__(self, content: QWidget, parent: QWidget | None = None) -> None:
        QScrollArea.__init__(self, parent)
        self._content = content
        self.setWidget(content)
        # Nothing of its own is painted: the background is the dialog's, which the palette does not
        # always tell (the modern interface gives it by a style sheet). setWidget turns it on.
        content.setAutoFillBackground(False)
        self.viewport().setAutoFillBackground(False)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._guard = WheelGuard(self)
        self._follower = _FocusFollower(self)
        self._filtered = False
        self._asked = (0, 0)
        content.installEventFilter(self)

    # what the window asks for
    def natural_minimum(self) -> int:
        height = self._content.minimumSizeHint().height()
        layout = self._content.layout()
        if layout is not None and layout.hasHeightForWidth() and self.isVisible():
            # the wrapped texts need the lines that the width of the area leaves them, and the
            # area gives the contents the height that they prefer at that width, which is more
            # than the least of their layout where a widget may be lower than it hints (a button
            # that the style sheet allows 30 px and that a taller font makes 32): the difference
            # would be cut off, with no bar to reach it
            width = max(self.width(), self._content.minimumSizeHint().width())
            height = max(height, self._content.heightForWidth(width))
        if self.isVisible() and self._content.minimumSizeHint().width() > self.width():
            # contents wider than the area (a long path in a message, a wide font) scroll
            # sideways: that bar takes its room under them
            height += self.horizontalScrollBar().sizeHint().height()
        return height

    def shrunk_minimum(self) -> int:
        return _MIN_LINES * self.fontMetrics().height()

    def sizeHint(self) -> QSize:
        hint = self._content.sizeHint()
        height = hint.height()
        if self._content.hasHeightForWidth() and self.isVisible() and self.width() > 0:
            # the wrapped texts take the lines that the width of the area leaves them
            width = max(self.width(), self._content.minimumSizeHint().width())
            height = self._content.heightForWidth(width)
        return QSize(hint.width(), height)

    def minimumSizeHint(self) -> QSize:
        width = self._content.minimumSizeHint().width()
        if self._shrunk:  # where it scrolls, the bar needs its room beside the contents
            width += self.verticalScrollBar().sizeHint().width()
        return QSize(width, self.current_minimum())

    def minimum_changed(self) -> None:
        self.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
            if self._shrunk
            else Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.updateGeometry()
        ask_again(self)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        asked = (self.sizeHint().height(), self.natural_minimum())
        if asked != self._asked:  # another width, other lines for the wrapped texts
            self._asked = asked
            self.updateGeometry()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._content and event.type() == QEvent.Type.LayoutRequest:
            self.updateGeometry()  # the contents changed what they ask for
        return super().eventFilter(watched, event)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if not self._filtered:
            self._filtered = True
            for control in self._content.findChildren(QWidget):
                if control.focusPolicy() != Qt.FocusPolicy.NoFocus:
                    control.installEventFilter(self._follower)
            self._guard.protect(self._content)


# ---------------------------------------------------------------------- what a window asks for
def _parts(widget: QWidget) -> list[Shrinkable]:
    """The parts of ``widget`` that give way and that it shows (or will show)."""
    return [
        child
        for child in widget.findChildren(QWidget)
        if isinstance(child, Shrinkable) and child.isVisibleTo(widget)
    ]


def natural_height(widget: QWidget) -> int:
    """The minimum height that ``widget`` has where its parts do not give way, with the lines that
    its wrapped texts take at its width (Qt leaves them out of the minimum of a window)."""
    height = widget.minimumSizeHint().height()
    layout = widget.layout()
    if layout is not None:
        height = max(height, layout.totalMinimumHeightForWidth(widget.width()))
    return height + sum(part.extra_when_natural() for part in _parts(widget))


def too_high(widget: QWidget, extra: int = 0) -> bool:
    """Whether ``widget``, once ``extra`` px more are asked of it (a part is about to appear),
    would be higher than its screen holds if its parts did not give way."""
    return natural_height(widget) + extra > room(available_geometry(widget)).height()


def settle(widget: QWidget, extra: int = 0) -> None:
    """Where the screen holds ``widget`` with its parts in full, they are: the window is then what
    it would be without them. Where it does not, they give way. ``extra``: a part of that many
    pixels is about to appear (it counts, so that showing it does not make the window higher than
    the screen holds: showing a part makes the window as high as its layout asks, at once)."""
    allowed = room(available_geometry(widget)).height()
    natural = natural_height(widget) + extra
    for child in widget.findChildren(QWidget):
        if isinstance(child, Shrinkable):
            child.shrink(natural > allowed)
    layout = widget.layout()
    if layout is not None:
        layout.activate()


# ---------------------------------------------------------------------- windows
def fit_to_screen(widget: QWidget) -> None:
    """Sizes a window that is about to be shown: what Qt would give it, and never more than the
    screen holds. A minimum size that the window set above what the screen holds is lowered to
    it."""
    allowed = room(available_geometry(widget))
    if not widget.testAttribute(Qt.WidgetAttribute.WA_Resized):
        wanted = widget.preferred_size() if isinstance(widget, FittedDialog) else None
        if wanted is not None:
            widget.ensurePolished()  # the style sheet gives the sizes that the layout asks for
            widget.resize(wanted)
        else:
            widget.adjustSize()  # what Qt does at the first show: the layout, 2/3 of the screen
    settle(widget)
    if widget.minimumWidth() > allowed.width():
        widget.setMinimumWidth(allowed.width())
    if widget.minimumHeight() > allowed.height():
        widget.setMinimumHeight(allowed.height())
    if widget.size() != widget.size().boundedTo(allowed):
        widget.resize(widget.size().boundedTo(allowed))


def keep_inside(widget: QWidget) -> None:
    """Moves a window that is shown, and has grown, back inside its screen."""
    if not widget.isVisible():
        return
    frame = widget.frameGeometry()
    target = moved_inside(frame, available_geometry(widget))
    if target.topLeft() != frame.topLeft():
        widget.move(widget.pos() + target.topLeft() - frame.topLeft())


class FittedDialog(QDialog):
    """A dialog that opens inside its screen and goes back inside it when what it shows makes it
    grow (:meth:`make_room`, to be called after such a change).

    Fitting is a courtesy of the dialog: it is best effort. A defect in it (a screen that cannot be
    asked) is written to the journal and leaves the dialog as it would be without it, shown and
    working: the dialog that reports a crash must show, whatever the screen says.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._fitted = False
        self._inside = QTimer(self)
        self._inside.setSingleShot(True)
        self._inside.timeout.connect(self._keep_inside_now)

    def preferred_size(self) -> QSize | None:
        """The size that the dialog asks for when it is first shown, before its screen has its say
        (never more than the screen holds); ``None``: what Qt gives it, which is what its layout
        asks for, two thirds of the screen at most. A dialog that was resized before it is shown
        keeps that size.
        """
        return None

    def setVisible(self, visible: bool) -> None:
        first = visible and not self._fitted
        if first:
            self._fitted = True
            try:
                fit_to_screen(self)  # before Qt places the dialog: it centers the size it has
            except Exception:  # never a modal dialog that is not shown: exec() would wait for it
                _LOG.exception("A dialog could not be fitted to its screen")
        super().setVisible(visible)
        if first:
            self.keep_inside()  # the frame is known now: what was estimated is checked

    def give_way(self, extra: int) -> None:
        """A part of ``extra`` px is about to appear: the parts give way if the screen could not
        hold the dialog with it, which they must do before it is shown."""
        try:
            settle(self, extra)
        except Exception:  # the end of an operation is shown whatever the screen says
            _LOG.exception("A dialog could not be given its room")

    def make_room(self) -> None:
        """A part has appeared: the parts give way if the screen can no longer hold the dialog, the
        dialog is as high as its texts need at its width (as far as the screen holds it), and it
        comes back inside the screen."""
        try:
            layout = self.layout()
            if layout is not None:
                # What has just changed inside a box reaches the layout of the dialog through
                # posted events: they are delivered first, as QWidget.adjustSize does.
                QCoreApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest.value)
                layout.activate()
            settle(self)
            if layout is not None:
                # Qt grows a window to the minimum of its layout, which leaves out the lines that a
                # wrapped text takes at the width of the window; the layout then takes what is
                # missing from its biggest part, the settings. The Windows platform grows the
                # window by itself, the offscreen platform (the tests) does not.
                wanted = min(
                    layout.totalMinimumHeightForWidth(self.width()),
                    room(available_geometry(self)).height(),
                )
                if self.height() < wanted:
                    self.resize(self.width(), wanted)
        except Exception:  # the end of an operation is shown whatever the screen says
            _LOG.exception("A dialog could not be given its room")
        self.keep_inside()

    def keep_inside(self) -> None:
        """Called after a change that can make the dialog grow: once the layout has settled, the
        dialog is brought back inside the screen."""
        if self.isVisible():
            self._inside.start(0)

    def _keep_inside_now(self) -> None:
        try:
            keep_inside(self)
        except Exception:  # an error out of a timer would be reported as a crash of the program
            _LOG.exception("A dialog could not be brought back inside its screen")
