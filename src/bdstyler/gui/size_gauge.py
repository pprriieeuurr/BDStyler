"""The size gauge: how full the disc may get, at a glance, and a menu to choose the disc and the
quality of the video from it.

A text ("≤ 18,4 Go / BD-25") and a bar, painted by hand (a style sheet cannot hatch). The sizes
are those of :class:`~bdstyler.core.pipeline.DiscUsage`, which are upper bounds: the bar is
hatched until the video is fitted to the disc (then its size is the average the disc is filled
with), and it turns amber above 90 % of the room, red when even a disc of two layers may not hold
it. The tooltip says it in words (:func:`~bdstyler.core.pipeline.usage_lines`).

The gauge never changes the project: its menu *asks* (``choiceRequested``) and the window
answers with a new usage, as it does for any other change, so that the choice is one undoable
step. What the menu offers comes from :mod:`bdstyler.core.disc_choices`: every setting that
``affects_size``, and the gauge reads its current value from the usage under the name of its
field.
"""

from __future__ import annotations

import html
import math
from functools import partial
from typing import NamedTuple

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QBrush,
    QColor,
    QFontMetricsF,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPalette,
    QPen,
    QTextOption,
)
from PySide6.QtWidgets import QMenu, QSizePolicy, QStatusBar, QToolButton, QWidget

from bdstyler.core.disc_choices import DISC_SETTINGS, DiscValue
from bdstyler.core.pipeline import DiscUsage, UsageLevel, usage_lines
from bdstyler.i18n import format_size, tr
from bdstyler.models import DiscType

from .design.widgets import menu_heading
from .qt_utils import tone

__all__ = ["GaugeLook", "SizeGauge", "StatusRoom"]

#: Tone of the bar for each level; the others (no size) leave it empty.
_TONES = {
    UsageLevel.FITS: "success",
    UsageLevel.TIGHT: "warning",
    UsageLevel.MAY_EXCEED: "warning",
    UsageLevel.EXCEEDS: "error",
}
#: Sizes in pixels: edge of the button, space between its parts, bar, chevron.
_PAD = 5
_GAP = 6
_BAR_WIDTH = 44
_BAR_HEIGHT = 8
_MIN_BAR = 24
_CHEVRON = 8
#: Fewest letters of the text kept when the gauge is squeezed (it is elided past that).
_MIN_LETTERS = 4
#: How much of the color of the text the track of the bar, the pointer and a press show.
_TRACK, _HOVER, _PRESS = 45, 28, 56
#: How much of its tone the hatched bar keeps under its hatching (the room it may take).
_HATCH_GROUND = 70
#: Pixels of play before a widget of the status bar that had no room comes back: it cannot come
#: and go at the very width where it fits.
_PLAY = 2
#: What a status bar keeps free around its message: 6 px on the left, 2 before the first widget on
#: its right. Qt gives no way to ask for it; ``test_the_room_of_a_message_is_what_the_bar_paints``
#: draws a message and checks it.
_MESSAGE_EDGES = 8


class GaugeLook(NamedTuple):
    """What the bar of the gauge shows."""

    #: Share of the bar that is filled, from 0 to 1 (a disc over its room fills it).
    fraction: float
    #: Name of the tone of the fill (``qt_utils.tone``), resolved when painting so that it follows
    #: the color scheme; ``None``: no size to show, the bar stays empty.
    tone: str | None
    #: The size is an upper bound (the video is not fitted to the disc): the fill is hatched.
    hatched: bool


class SizeGauge(QToolButton):
    """A button that shows a :class:`~bdstyler.core.pipeline.DiscUsage` and offers the choice of
    the disc and of the quality of the video.

    ``expanding``: for a pane, whose width it takes (the bar takes what the text leaves); not: for
    the status bar, a width of its own that no text changes, so that what is beside it never
    moves (:class:`StatusRoom` takes it out of a bar that has no room for it).
    """

    #: The user chose, in the menu, this value of this field of the disc settings.
    choiceRequested = Signal(str, object)

    def __init__(self, *, expanding: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._expanding = expanding
        self._usage: DiscUsage | None = None
        self._current: dict[str, DiscValue] = {}
        self._lock = ""
        self.setObjectName("sizeGauge")
        self.setAccessibleName(tr("Taille du disque"))
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding if expanding else QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Fixed,
        )
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)

        self._menu = QMenu(self)
        self._menu.setToolTipsVisible(True)  # what each quality does
        #: The action of each choice, by field and by ``DiscOption.key``.
        self.choice_actions: dict[tuple[str, str], QAction] = {}
        self._groups: list[QActionGroup] = []
        for setting in DISC_SETTINGS:
            if not setting.affects_size:
                continue
            menu_heading(self._menu, setting.heading)
            group = QActionGroup(self)
            self._groups.append(group)
            for option in setting.options:
                action = self._menu.addAction(option.name)
                action.setCheckable(True)
                if option.tooltip:
                    action.setToolTip(option.tooltip)
                group.addAction(action)
                action.triggered.connect(partial(self._choose, setting.field, option.value))
                self.choice_actions[(setting.field, option.key)] = action
        self.setMenu(self._menu)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.set_usage(None)

    # ------------------------------------------------------------------ what it shows
    def set_usage(self, usage: DiscUsage | None) -> None:
        """Shows ``usage`` (``None``: no size): the text, the bar, the tooltip and, in the menu,
        the disc and the quality that ``usage`` carries. Asks for nothing.
        """
        self._usage = usage
        self._current = {} if usage is None else self._carried(usage)
        text = self._label(usage)
        self.setText(text)
        self.setAccessibleDescription(text)
        self._show_choices()
        self._show_tooltip()
        self.update()

    def look(self) -> GaugeLook:
        """What the bar shows for the usage now."""
        usage = self._usage
        name = None if usage is None else _TONES.get(usage.level)
        if usage is None or name is None or usage.fraction is None:
            return GaugeLook(0.0, None, False)
        return GaugeLook(max(0.0, min(usage.fraction, 1.0)), name, not usage.fitted)

    @staticmethod
    def _label(usage: DiscUsage | None) -> str:
        if usage is None or usage.size_bound is None:
            return tr("Taille inconnue")
        return tr("≤ {size} / {disc}").format(
            size=format_size(usage.size_bound, 1), disc=usage.disc_type.label
        )

    @staticmethod
    def _carried(usage: DiscUsage) -> dict[str, DiscValue]:
        """The value of each setting of the menu, as the usage carries it (the project's own
        values too when it has no size: the menu shows what is chosen).
        """
        return {
            setting.field: getattr(usage, setting.field)
            for setting in DISC_SETTINGS
            if setting.affects_size
        }

    def _show_choices(self) -> None:
        """Checks in the menu what is chosen: the usage says it, not the last click."""
        for setting in DISC_SETTINGS:
            if setting.affects_size:
                current = self._current.get(setting.field)
                for option in setting.options:
                    action = self.choice_actions[(setting.field, option.key)]
                    action.setChecked(option.value == current)

    def tip_lines(self) -> list[str]:
        """The lines of the tooltip, as plain text: the sentences about the size, then what a
        click does (or why it does nothing).
        """
        lines = [] if self._usage is None else list(usage_lines(self._usage))
        lines.append(self._lock or tr("Cliquez pour choisir le disque et la qualité de la vidéo."))
        return lines

    def _show_tooltip(self) -> None:
        # Qt reads rich text in tooltips, and the sentences hold the name of a title or of a menu,
        # which may look like a tag: everything is escaped, and said to be rich text.
        lines = (html.escape(line).replace("\n", "<br>") for line in self.tip_lines())
        self.setToolTip(f"<qt>{'<br>'.join(lines)}</qt>")

    # ------------------------------------------------------------------ choosing
    def _choose(self, field: str, value: DiscValue, _checked: bool = False) -> None:
        # The exclusive group of the menu says "triggered" for the choice already made too.
        if self._current.get(field) == value:
            return
        self.choiceRequested.emit(field, value)
        self._show_choices()  # the window answers with a usage, if it takes the choice

    def set_locked(self, reason: str) -> None:
        """Takes the choice away, for ``reason`` (shown in the tooltip); ``""``: gives it back."""
        self._lock = reason
        self.setEnabled(not reason)
        for group in self._groups:
            group.setEnabled(not reason)
        self._show_tooltip()

    # ------------------------------------------------------------------ geometry
    def _texts(self) -> list[str]:
        """The longest texts it may show, whatever it shows now."""
        size = format_size(999_900_000_000, 1)
        shown = tr("≤ {size} / {disc}")
        widest = [shown.format(size=size, disc=disc.label) for disc in DiscType]
        return [*widest, tr("Taille inconnue")]

    def _metrics(self) -> QFontMetricsF:
        # Exact, not rounded to the pixel: a text measured by the rounded advance may be elided.
        return QFontMetricsF(self.font())

    def sizeHint(self) -> QSize:
        metrics = self._metrics()
        text = math.ceil(max(metrics.horizontalAdvance(text) for text in self._texts()))
        width = _PAD + text + _GAP + _BAR_WIDTH + _GAP + _CHEVRON + _PAD
        return QSize(width, math.ceil(metrics.height()) + 6)

    def minimumSizeHint(self) -> QSize:
        hint = self.sizeHint()
        if not self._expanding:
            return hint
        # A pane is never made wider by a long text or a long translation: the text is elided.
        letters = math.ceil(_MIN_LETTERS * self._metrics().averageCharWidth())
        width = _PAD + letters + _GAP + _MIN_BAR + _GAP + _CHEVRON + _PAD
        return QSize(width, hint.height())

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange:
            self.updateGeometry()

    def _parts(self) -> tuple[QRectF, QRectF, QRectF]:
        """Where the text, the bar and the chevron go."""
        area = QRectF(self.rect()).adjusted(_PAD, 0, -_PAD, 0)
        chevron = QRectF(area.right() - _CHEVRON, area.top(), _CHEVRON, area.height())
        rest = chevron.left() - _GAP - area.left()  # the text, a gap and the bar
        if self._expanding:
            wanted = self._metrics().horizontalAdvance(self.text())
            text_width = max(0.0, min(wanted, rest - _GAP - _MIN_BAR))
        else:
            text_width = max(0.0, rest - _GAP - _BAR_WIDTH)
        text = QRectF(area.left(), area.top(), text_width, area.height())
        bar_left = text.right() + _GAP
        bar = QRectF(bar_left, 0.0, max(0.0, chevron.left() - _GAP - bar_left), _BAR_HEIGHT)
        bar.moveTop((self.height() - _BAR_HEIGHT) / 2)
        return text, bar, chevron

    def bar_rect(self) -> QRectF:
        """The track of the bar, in the coordinates of the gauge."""
        return self._parts()[1]

    def shown_text(self) -> str:
        """The text as painted: elided on the right if the gauge is too narrow for it."""
        width = self._parts()[0].width()
        return self._metrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, width)

    # ------------------------------------------------------------------ painting
    def paintEvent(self, event: QPaintEvent) -> None:
        group = QPalette.ColorGroup.Active if self.isEnabled() else QPalette.ColorGroup.Disabled
        palette = self.palette()
        ink = palette.color(group, self.foregroundRole())
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._paint_state(painter, ink, palette.color(group, QPalette.ColorRole.Highlight))
        text, bar, chevron = self._parts()
        painter.setPen(ink)
        painter.drawText(
            text,
            self.shown_text(),
            QTextOption(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
        )
        self._paint_bar(painter, bar, ink)
        self._paint_chevron(painter, chevron, ink)
        painter.end()

    def _paint_state(self, painter: QPainter, ink: QColor, highlight: QColor) -> None:
        """Under everything: the pointer, a press and the focus, which a style sheet would paint
        for a plain button but not for this one.
        """
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        shade = _PRESS if self.isDown() else _HOVER if self.underMouse() else 0
        if shade and self.isEnabled():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(_faded(ink, shade))
            painter.drawRoundedRect(rect, 3, 3)
        if self.hasFocus():
            painter.setPen(QPen(highlight, 1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect, 3, 3)

    def _paint_bar(self, painter: QPainter, bar: QRectF, ink: QColor) -> None:
        look = self.look()
        radius = bar.height() / 2
        if not self.isEnabled():
            painter.setOpacity(0.5)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_faded(ink, _TRACK))
        painter.drawRoundedRect(bar, radius, radius)
        if look.tone is None or look.fraction <= 0:
            return
        color = QColor(tone(look.tone))  # now, not when the usage came: the scheme may change
        filled = QRectF(bar.left(), bar.top(), bar.width() * look.fraction, bar.height())
        painter.save()
        track = QPainterPath()
        track.addRoundedRect(bar, radius, radius)
        painter.setClipPath(track)
        if look.hatched:
            painter.fillRect(filled, _faded(color, _HATCH_GROUND))
            painter.fillRect(filled, QBrush(color, Qt.BrushStyle.BDiagPattern))
        else:
            painter.fillRect(filled, color)
        painter.restore()

    @staticmethod
    def _paint_chevron(painter: QPainter, chevron: QRectF, ink: QColor) -> None:
        """The little arrow of a button that opens a menu."""
        middle = chevron.center()
        half = chevron.width() / 4
        painter.setPen(QPen(ink, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPolyline(
            [
                QPointF(middle.x() - half, middle.y() - half / 2),
                QPointF(middle.x(), middle.y() + half / 2),
                QPointF(middle.x() + half, middle.y() - half / 2),
            ]
        )


class StatusRoom(QObject):
    """Keeps a widget in a status bar only while the bar has room for it, and for its message.

    The window gives it what its status bar can do without (the selection and the place of the
    pointer). A window that is narrow, or a language with long words, leaves no room for it beside
    the other widgets of the bar: the layout would squeeze them, buttons included. The widget then
    leaves the bar and comes back with the room. The window also keeps the width the bar needs
    without it.

    The widget is the leftmost of those that stay on the right of the bar while it shows a
    message, so it also takes room from that message: one that the bar would show whole without
    the widget, and that the widget cuts, makes it leave for as long as the message lasts (the
    simulation's keys, a long status tip). Hiding it moves none of the other widgets.

    What the bar needs is measured when it shows no message: a status tip hides the widgets on its
    left and would else make the widget come and go with every button the pointer crosses. During
    a message the last measure is used.
    """

    def __init__(self, status: QStatusBar, widget: QWidget) -> None:
        super().__init__(status)
        self._status = status
        self._widget = widget
        #: What the bar asks for without the widget, as last measured with no message.
        self._without: int | None = None
        #: The bar is wide enough for the widget (what the pixels of play are relative to).
        self._room = True
        status.installEventFilter(self)
        status.messageChanged.connect(self._message_changed)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        # The bar was resized, or one of its widgets changed what it asks for (a text, a font).
        if event.type() in (QEvent.Type.Resize, QEvent.Type.LayoutRequest):
            self.fit()
        return False

    def _message_changed(self, message: str) -> None:
        # What the bar asks for does not change with a message, the layout is not up to date.
        self._decide()

    def fit(self) -> None:
        """Shows the widget if the bar has room for it beside what it holds, else hides it."""
        status = self._status
        if status.isHidden():
            return
        if not status.currentMessage():
            self._measure()
        self._decide()

    def _takes(self) -> int:
        """The width the widget takes in the bar, the space beside it included."""
        layout = self._status.layout()
        return self._widget.sizeHint().width() + (layout.spacing() if layout is not None else 0)

    def _measure(self) -> None:
        """What the bar asks for without the widget; the window is never narrower than that."""
        status, widget = self._status, self._widget
        asked = status.minimumSizeHint().width()  # what the layout asks, the widget included
        self._without = asked - self._takes() if not widget.isHidden() else asked
        status.setMinimumWidth(self._without)

    def _decide(self) -> None:
        status = self._status
        if status.isHidden():
            return
        takes = self._takes()
        if self._without is not None:
            self._room = status.width() >= self._without + takes + (0 if self._room else _PLAY)
        self._widget.setVisible(self._room and not self._cuts(status.currentMessage(), takes))

    def _cuts(self, message: str, takes: int) -> bool:
        """Whether the widget cuts the message, which would be whole without it."""
        status = self._status
        if not message or not status.isVisible():
            return False
        # The message has the bar from the left (6 px) to its first widget on the right (2 px).
        others = [
            each.x()
            for each in status.findChildren(
                QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly
            )
            if each is not self._widget and each.isVisibleTo(status) and not each.isWindow()
        ]
        if not others:
            return False
        needs = math.ceil(QFontMetricsF(status.font()).horizontalAdvance(message)) + _MESSAGE_EDGES
        return min(others) - takes < needs <= min(others)


def _faded(color: QColor, alpha: int) -> QColor:
    """``color`` at ``alpha`` (0 to 255) of its strength."""
    result = QColor(color)
    result.setAlpha(alpha)
    return result
