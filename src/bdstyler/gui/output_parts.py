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

from .design import icons
from .design.tokens import current
from .design.widgets import Dot, ElidedLabel, GaugeBar, label
from .qt_utils import tone
from .screen_fit import FitLog, Shrinkable, ask_again

__all__ = [
    "CheckDelegate",
    "CheckList",
    "Estimate",
    "HeaderPill",
    "LogView",
    "SectionHeading",
    "align_form_labels",
    "dialog_button",
    "repolish",
    "settings_form",
]


class SectionHeading(QWidget):
    """The title of a group of a dialog, in small capitals after a dot of color; widgets added to
    :attr:`row` stand at its right.
    """

    def __init__(self, title: str, kind: str = "accent", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(0, 2, 0, 0)
        self.row.setSpacing(8)
        colors = current()
        self.row.addWidget(Dot(colors.warning if kind == "warning" else colors.accent, 8))
        self.label = label(title)
        self.label.setObjectName("sectionHeading")
        self.label.setProperty("kind", kind)
        font = self.label.font()
        font.setPixelSize(11)
        font.setBold(True)
        # capitals by the font: the text stays as translated
        font.setCapitalization(QFont.Capitalization.AllUppercase)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.8)
        self.label.setFont(font)
        self.row.addWidget(self.label)
        self.row.addStretch(1)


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
    """

    def __init__(self, natural: int, parent: QWidget | None = None) -> None:
        QListWidget.__init__(self, parent)
        self._natural = natural
        self._shrunk_to: int | None = None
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

    def one_row(self) -> int:
        """A row of the list, its frame included: what it keeps on a short screen."""
        row = self.sizeHintForRow(0) if self.count() else self.fontMetrics().lineSpacing() + 18
        return row + 2 * self.frameWidth()


def settings_form(holder: QWidget) -> QFormLayout:
    """The form of a group of settings, in ``holder``."""
    form = QFormLayout(holder)
    form.setContentsMargins(0, 0, 0, 0)
    form.setHorizontalSpacing(16)
    form.setVerticalSpacing(6)
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    return form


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


def repolish(widget: QWidget) -> None:
    """Applies the style sheet again, after a property that it reads has changed."""
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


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

    def _height(self, font: QFont, words: str) -> int:
        width = self._view.viewport().width() - 2 * _PAD_X - _ICON - _GAP
        area = QRect(0, 0, max(80, width), 100_000)
        flags = Qt.TextFlag.TextWordWrap
        text = QFontMetrics(font).boundingRect(area, flags, words).height()
        return max(_ICON, text) + 2 * (_PAD_Y + _BETWEEN)

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        words = self.parts(str(index.data()))[2]
        return QSize(self._view.viewport().width(), self._height(option.font, words))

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
