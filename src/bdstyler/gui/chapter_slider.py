"""The slider of the frame preview: the length of a title, with a tick at each chapter.

The slider counts in milliseconds, from 0 to the instant of the last picture of the video. It does
not decide what an instant is: a pointer or a key only *asks* (:attr:`ChapterSlider.seekRequested`
for an instant, :attr:`ChapterSlider.stepRequested` for a number of pictures or of seconds), and
the owner answers with :meth:`ChapterSlider.set_time`, once it has snapped the instant to a
picture. Moving the handle that way emits nothing, so the two never answer each other.

Keys (the slider keeps the focus after a click):

* Left / Right: one picture back / forward; with Shift: one second;
* Page down / Page up: ten seconds back / forward; with Ctrl: one minute (a 300 px slider on a
  two-hour title has 24 s to a pixel, so a coarse step is needed to get near);
* Home / End: the start / the last picture.

The mouse wheel is left to the panel that holds the slider: scrolling the panel must not move the
video.
"""

from __future__ import annotations

from collections.abc import Iterable

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QKeyEvent, QMouseEvent, QPainter, QPaintEvent, QPalette, QWheelEvent
from PySide6.QtWidgets import QSlider, QStyle, QStyleOptionSlider, QWidget

from bdstyler.i18n import tr

__all__ = ["MAX_MS", "PAGE_SECONDS", "ChapterSlider"]

#: Width (px) of the tick of a chapter and of the selected chapter.
_TICK_WIDTH = 2
_SELECTED_WIDTH = 4
#: What a tick shows above and below the groove (px).
_TICK_OVERHANG = 4
#: Seconds of Page up / Page down, which the preview has buttons for, and of Ctrl + Page up / down.
PAGE_SECONDS = 10
_COARSE_SECONDS = 60
#: The largest instant (ms) that the widgets count: a 32-bit integer, which is all a ``QSlider`` and
#: a ``Signal(int)`` take (596.5 hours; a longer one raises an ``OverflowError``).
MAX_MS = 2**31 - 1


class ChapterSlider(QSlider):
    """Horizontal slider over a title, in ms, with the chapters marked on it."""

    #: The pointer or Home/End asks for this instant (ms).
    seekRequested = Signal(int)
    #: A key asks to move by ``frames`` pictures and ``seconds`` seconds (one of them is 0).
    stepRequested = Signal(int, int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self._chapters: tuple[int, ...] = ()
        self._selected: int | None = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(tr("Position dans la vidéo"))
        self.setToolTip(
            tr(
                "Flèches : une image. Maj + flèches : une seconde. "
                "Page précédente ou suivante : 10 secondes. "
                "Ctrl + Page précédente ou suivante : une minute. "
                "Début ou Fin : le début ou la dernière image."
            )
        )
        self.set_span(None)

    # ------------------------------------------------------------------ what it shows
    def set_span(self, last_ms: int | None) -> None:
        """The slider covers 0 to ``last_ms``; with nothing to move over (``None``, or a video
        of one picture) it is disabled and its range is empty.
        """
        last = 0 if last_ms is None else min(max(last_ms, 0), MAX_MS)
        self.setRange(0, last)
        self.setEnabled(last > 0)
        self.update()

    def set_time(self, ms: int) -> None:
        """Puts the handle at ``ms`` (kept within the span) and says nothing about it."""
        ms = min(max(ms, self.minimum()), self.maximum())  # ``setValue`` raises on a huge one
        was = self.blockSignals(True)
        try:
            self.setValue(ms)
        finally:
            self.blockSignals(was)

    def set_chapters(self, times_ms: Iterable[int], selected: int | None = None) -> None:
        """Marks the chapters that start at ``times_ms`` (the one at ``selected``, if it is one
        of them, more strongly).
        """
        self._chapters = tuple(times_ms)
        self._selected = selected
        self.update()

    @property
    def chapters(self) -> tuple[int, ...]:
        """The instants (ms) marked, in the order they were given."""
        return self._chapters

    @property
    def selected_chapter(self) -> int | None:
        """The instant of the mark that is stressed, ``None`` if there is none."""
        return self._selected

    def chapter_x(self, ms: int) -> int:
        """Where (px, in the widget) the handle's middle is when the slider is at ``ms``: the
        place of a tick, wherever the style puts the groove.
        """
        option = self._option()
        option.sliderPosition = option.sliderValue = min(max(ms, 0), self.maximum())
        return self._handle(option).center().x()

    # ------------------------------------------------------------------ style geometry
    def _option(self) -> QStyleOptionSlider:
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        return option

    def _groove(self, option: QStyleOptionSlider) -> QRect:
        return self.style().subControlRect(
            QStyle.ComplexControl.CC_Slider, option, QStyle.SubControl.SC_SliderGroove, self
        )

    def _handle(self, option: QStyleOptionSlider) -> QRect:
        return self.style().subControlRect(
            QStyle.ComplexControl.CC_Slider, option, QStyle.SubControl.SC_SliderHandle, self
        )

    def _value_at(self, x: int) -> int:
        """The instant under the pointer: the handle's middle follows it, as in ``QSlider``."""
        option = self._option()
        groove, handle = self._groove(option), self._handle(option)
        first = groove.x()
        room = groove.right() - handle.width() + 1 - first
        return QStyle.sliderValueFromPosition(
            self.minimum(), self.maximum(), x - handle.width() // 2 - first, max(room, 1)
        )

    # ------------------------------------------------------------------ painting
    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        if not self.isEnabled() or not self._chapters:
            return
        option = self._option()
        groove, handle = self._groove(option), self._handle(option)
        group = QPalette.ColorGroup.Active
        ink = self.palette().color(group, QPalette.ColorRole.WindowText)
        painter = QPainter(self)
        for ms in self._chapters:
            selected = ms == self._selected
            width = _SELECTED_WIDTH if selected else _TICK_WIDTH
            top = handle.top() if selected else groove.top() - _TICK_OVERHANG
            bottom = handle.bottom() if selected else groove.bottom() + _TICK_OVERHANG
            left = self.chapter_x(ms) - width // 2
            painter.fillRect(QRect(left, top, width, bottom - top + 1), ink)
        painter.end()

    # ------------------------------------------------------------------ pointer
    def _seek_to(self, point: QPoint) -> None:
        ms = self._value_at(point.x())
        self.set_time(ms)
        self.seekRequested.emit(ms)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            event.ignore()
            return
        self._seek_to(event.position().toPoint())
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if not event.buttons() & Qt.MouseButton.LeftButton:
            event.ignore()
            return
        self._seek_to(event.position().toPoint())
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        event.accept()  # the press was ours, and so is the end of the drag

    def wheelEvent(self, event: QWheelEvent) -> None:
        event.ignore()  # the panel scrolls

    # ------------------------------------------------------------------ keyboard
    def keyPressEvent(self, event: QKeyEvent) -> None:
        modifiers = event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
        key = event.key()
        if key == Qt.Key.Key_Home and not modifiers:
            self.seekRequested.emit(0)
        elif key == Qt.Key.Key_End and not modifiers:
            self.seekRequested.emit(self.maximum())
        else:
            step = _step_of(key, modifiers)
            if step is None:
                event.ignore()  # nothing for the slider: not even QSlider's own moves
                return
            self.stepRequested.emit(*step)
        event.accept()


def _step_of(key: int, modifiers: Qt.KeyboardModifier) -> tuple[int, int] | None:
    """``(pictures, seconds)`` that a key asks for, ``None`` if it asks for no step."""
    forward = {Qt.Key.Key_Right, Qt.Key.Key_Up}
    backward = {Qt.Key.Key_Left, Qt.Key.Key_Down}
    if key in forward | backward:
        sign = 1 if key in forward else -1
        if not modifiers:
            return (sign, 0)
        if modifiers == Qt.KeyboardModifier.ShiftModifier:
            return (0, sign)
    elif key in (Qt.Key.Key_PageUp, Qt.Key.Key_PageDown):
        sign = 1 if key == Qt.Key.Key_PageUp else -1
        if not modifiers:
            return (0, sign * PAGE_SECONDS)
        if modifiers == Qt.KeyboardModifier.ControlModifier:
            return (0, sign * _COARSE_SECONDS)
    return None
