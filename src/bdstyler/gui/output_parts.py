"""The parts that the dialogs of compiling, burning and diagnosing share: the headings of their
groups, the pill of their header, their forms and buttons, the rows of the checks, the size in the
footer and the log and the checks that shrink on a short screen. Their look is in
:mod:`bdstyler.gui.design.style_output`.
"""

from __future__ import annotations

from PySide6.QtCore import (
    QModelIndex,
    QPersistentModelIndex,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
)
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QPainter, QResizeEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListView,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from bdstyler.i18n import tr

from .design import icons
from .design.tokens import current
from .design.widgets import Dot, ElidedLabel, GaugeBar, SectionHeading, label, repolish
from .qt_utils import tone
from .screen_fit import FitLog, Shrinkable, ask_again

__all__ = [
    "CheckDelegate",
    "CheckList",
    "Estimate",
    "HeaderPill",
    "LogView",
    "SectionHeading",
    "add_boxed_row",
    "align_form_labels",
    "dialog_button",
    "repolish",
    "set_locked",
    "settings_form",
]


class HeaderPill(QFrame):
    """What a dialog is about, in its header: a dot of color and a few words."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("headerPill")
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 4, 12, 4)
        row.setSpacing(7)
        self.dot = Dot(current().success, 8)
        row.addWidget(self.dot)
        self.words = label()
        row.addWidget(self.words)

    def show_state(self, text: str, color: str) -> None:
        self.words.setText(text)
        self.dot.set_color(color)


class LogView(FitLog):
    """The log of a run, read-only: ``natural`` px high at least, a few lines on a short screen
    (:class:`~bdstyler.gui.screen_fit.FitLog`); its last lines stay in sight when its height
    changes, as when the result appears under it."""

    def __init__(self, natural: int, parent: QWidget | None = None) -> None:
        super().__init__(natural, parent)
        self.setObjectName("runLog")
        self.setAccessibleName(tr("Journal"))
        self.setReadOnly(True)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)

    def resizeEvent(self, event: QResizeEvent) -> None:
        bar = self.verticalScrollBar()
        at_end = bar.value() >= bar.maximum()
        super().resizeEvent(event)
        if at_end:
            bar.setValue(bar.maximum())


class CheckList(Shrinkable, QListWidget):
    """The checks of a dialog, a tinted row each: ``natural`` px high at least where the screen
    holds the dialog, ``shrunk`` where it does not (:class:`~bdstyler.gui.screen_fit.Shrinkable`:
    a row, which the list scrolls). It gives way only once the dialog says so with
    :meth:`set_minimums`: until then the list keeps its ``natural`` minimum on a short screen too.
    Whatever its height, what it shows at its top ends with a row: the room that would show a part
    of the next one is left empty there. Once scrolled, it shows all the room that it has.
    """

    def __init__(self, natural: int, parent: QWidget | None = None) -> None:
        QListWidget.__init__(self, parent)
        self._natural = natural
        self._shrunk_to: int | None = None
        self._most: int | None = None  # set by ``show_whole_rows``
        self._to_one_row = True  # what it keeps of them where the screen is short, set there too
        self.verticalScrollBar().valueChanged.connect(lambda _value: self._end_with_a_row())
        self.setMinimumHeight(natural)

    def set_minimums(self, natural: int, shrunk: int) -> None:
        """The least that the list asks for where the screen holds the dialog, and where it does
        not (``shrunk`` is never above ``natural``)."""
        self._natural = natural
        self._shrunk_to = shrunk
        self.minimum_changed()

    def natural_minimum(self) -> int:
        return self._natural

    def shrunk_minimum(self) -> int:
        if self._shrunk_to is None:
            return self._natural
        return min(self._natural, self._shrunk_to)

    def minimum_changed(self) -> None:
        self.setMinimumHeight(self.current_minimum())
        ask_again(self)

    def height_for(self, width: int) -> int:
        """The height that shows every row whole where the list is ``width`` px wide."""
        self.ensurePolished()  # the frame of the style sheet
        return sum(self._row_heights(width - 2 * self.frameWidth())) + 2 * self.frameWidth()

    def show_whole_rows(self, most: int, *, to_one_row: bool = True) -> None:
        """From now on, the list is as high as its first rows that hold whole in ``most`` px (the
        first one at least), never a row cut in its middle, and as its rows change where it is
        made narrower; where the screen is short, one row is what it keeps (``to_one_row``), or
        it keeps them all and another part of the window gives way."""
        self._most, self._to_one_row = most, to_one_row
        self._fit_rows()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if self._most is not None and event.size().width() != event.oldSize().width():
            self._fit_rows()
        self._end_with_a_row()

    def updateGeometries(self) -> None:
        super().updateGeometries()  # the rows are laid out: they are others, maybe
        self._end_with_a_row()

    def _end_with_a_row(self) -> None:
        """Keeps the viewport of the top of the list, under its margin, to the rows that hold
        whole in it; a first row that is taller than the list has all of it, and scrolls."""
        below = self.viewportMargins().bottom()
        room = self.viewport().height() + below
        shown = 0
        for height in self._row_heights(self.viewport().width()) if self.count() else []:
            if shown + height > room:
                break
            shown += height
        else:
            shown = room  # they all hold: nothing to leave out
        rest = room - shown if shown and not self.verticalScrollBar().value() else 0
        if rest != below:
            self.setViewportMargins(0, 0, 0, rest)

    def _fit_rows(self) -> None:
        most = self._most
        if most is None or not self.count():
            return
        frame = 2 * self.frameWidth()
        heights = self._row_heights(self.width() - frame)
        if sum(heights) + frame > most:  # a scroll bar takes its room beside the rows
            bar = self.verticalScrollBar().sizeHint().width()
            heights = self._row_heights(self.width() - frame - bar)
        height = first = heights[0] + frame
        for row in heights[1:]:
            if height + row > most:
                break
            height += row
        self.setMaximumHeight(max(height, self.maximumHeight()))  # never below the minimum
        self.set_minimums(height, first if self._to_one_row else height)
        self.setMaximumHeight(height)

    def _row_heights(self, inside: int) -> list[int]:
        """The height of each row in a viewport ``inside`` px wide."""
        delegate = self.itemDelegate()
        assert isinstance(delegate, CheckDelegate)
        return [
            delegate.row_height(self.font(), delegate.parts(self.item(row).text())[2], inside)
            for row in range(self.count())
        ]


def set_locked(area: QWidget, locked: bool) -> None:
    """The settings of ``area``, shown while a disc is made, are locked: their values stay
    readable, unlike those of a control that is off for another reason (property ``locked``)."""
    if bool(area.property("locked")) == locked:
        return
    area.setProperty("locked", locked)
    for widget in (area, *area.findChildren(QWidget)):
        repolish(widget)


def settings_form(holder: QWidget) -> QFormLayout:
    """The form of a group of settings, in ``holder``."""
    form = QFormLayout(holder)
    form.setContentsMargins(0, 0, 0, 0)
    form.setHorizontalSpacing(16)
    form.setVerticalSpacing(6)
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    return form


def add_boxed_row(form: QFormLayout, label: str, box: QWidget, field: QWidget) -> None:
    """A row of ``form`` whose field, ``field``, stands in ``box`` with what goes with it. The
    label of a row names ``box`` only, which a screen reader does not follow into it: ``field``
    takes the label as its name, and a list of choices as its description too (Linux and macOS
    take the value of a list for its name)."""
    field.setAccessibleName(label)
    if isinstance(field, QComboBox):
        field.setAccessibleDescription(label)
    form.addRow(label, box)


def align_form_labels(*forms: QFormLayout, extra: tuple[QLabel, ...] = ()) -> None:
    """One column of quiet labels for the forms of a dialog: their fields start on one line."""
    labels = list(extra)
    for form in forms:
        for row in range(form.rowCount()):
            item = form.itemAt(row, QFormLayout.ItemRole.LabelRole)
            if item is not None and isinstance(widget := item.widget(), QLabel):
                labels.append(widget)
    width = max((each.sizeHint().width() for each in labels), default=0)
    for each in labels:
        each.setProperty("role", "muted")
        each.setMinimumWidth(width)


def dialog_button(text: str, variant: str = "secondary", icon: str = "") -> QPushButton:
    """A button of a dialog, with the look of ``variant`` and the icon ``icon``, if any."""
    button = QPushButton(text)
    button.setProperty("variant", variant)
    if icon:
        draw = icons.primary_icon if variant == "primary" else icons.themed_icon
        button.setIcon(draw(icon, current()))
        button.setIconSize(QSize(16, 16))
    return button


# --------------------------------------------------------------------------- #
# The rows of the checks
# --------------------------------------------------------------------------- #
#: For each mark of a line of the checks: its icon, and its color in the theme.
_MARKS = {
    "✗": ("error", "danger"),
    "⚠": ("warning", "warning"),
    "✓": ("check", "success"),
    "•": ("info", "muted"),
}
_ICON = 16
#: Around the icon and the text of a row, and between two rows.
_PAD_X, _PAD_Y, _GAP, _BETWEEN = 10, 7, 10, 2


class CheckDelegate(QStyledItemDelegate):
    """A line of the checks as a tinted row: an icon for its mark, its text wrapped beside it.

    The item keeps the mark in its text ("⚠  …"), which the icon stands for on screen; a color
    given to the item is that of its text.
    """

    def __init__(self, view: QListView) -> None:
        super().__init__(view)
        self._view = view

    @staticmethod
    def parts(text: str) -> tuple[str, str, str]:
        """The icon of the line ``text``, the name of its color, and its words."""
        mark, separator, words = text.partition("  ")
        if not separator or mark not in _MARKS:
            return "info", "muted", text
        return (*_MARKS[mark], words)

    def row_height(self, font: QFont, words: str, viewport_width: int) -> int:
        """The height of the row of ``words`` in a view ``viewport_width`` px wide."""
        width = viewport_width - 2 * _PAD_X - _ICON - _GAP
        area = QRect(0, 0, max(80, width), 100_000)
        flags = Qt.TextFlag.TextWordWrap
        text = QFontMetrics(font).boundingRect(area, flags, words).height()
        return max(_ICON, text) + 2 * (_PAD_Y + _BETWEEN)

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        words = self.parts(str(index.data()))[2]
        width = self._view.viewport().width()
        return QSize(width, self.row_height(option.font, words, width))

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        icon_name, color_name, words = self.parts(str(index.data()))
        colors = current()
        color = str(getattr(colors, color_name))
        area = QRectF(option.rect).adjusted(0, _BETWEEN, 0, -_BETWEEN)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        tint = QColor(color)
        tint.setAlpha(26)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(tint)
        painter.drawRoundedRect(area, 6, 6)
        picture = icons.pixmap(icon_name, color, _ICON, painter.device().devicePixelRatioF())
        line = QFontMetrics(option.font).height()
        painter.drawPixmap(
            QPointF(area.left() + _PAD_X, area.top() + _PAD_Y + (line - _ICON) / 2), picture
        )
        ink = index.data(Qt.ItemDataRole.ForegroundRole)
        if isinstance(ink, QBrush):
            painter.setPen(ink.color())
        else:
            plain = {"warning": colors.warning_text, "danger": tone("error")}
            painter.setPen(QColor(plain.get(color_name, colors.text_soft)))
        painter.setFont(option.font)
        text_area = area.adjusted(_PAD_X + _ICON + _GAP, _PAD_Y, -_PAD_X, -_PAD_Y)
        painter.drawText(text_area, int(Qt.TextFlag.TextWordWrap), words)
        painter.restore()


# --------------------------------------------------------------------------- #
# The size of the disc, in a footer
# --------------------------------------------------------------------------- #
class _LevelBar(GaugeBar):
    """A gauge in the color given with its ratio."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = current().accent

    def set_level(self, ratio: float, color: str) -> None:
        self._color = color
        self.set_ratio(ratio)

    def color(self) -> str:
        return self._color


class Estimate(QWidget):
    """The most the disc may take, beside the buttons of a footer: a line and a thin bar."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(5)
        column.addStretch(1)
        self.words = ElidedLabel(role="muted")
        column.addWidget(self.words)
        self.bar = _LevelBar()
        column.addWidget(self.bar)
        column.addStretch(1)
        self.setFixedWidth(200)

    def show_size(self, text: str, ratio: float, color: str, tip: str) -> None:
        self.words.setText(text)
        self.bar.set_level(ratio, color)
        self.setToolTip(tip)
