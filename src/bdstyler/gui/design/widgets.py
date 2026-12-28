"""Widgets that the parts of the interface share: segmented controls, pills, status dots, thin
gauges, labels that cut their text short, the ring of the keyboard focus.

Painted ones read their colors from :func:`~bdstyler.gui.design.tokens.current`.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QRectF, QSize, Qt
from PySide6.QtGui import (
    QAction,
    QColor,
    QFocusEvent,
    QFont,
    QFontMetrics,
    QPainter,
    QPaintEvent,
    QPen,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QMenu,
    QSizePolicy,
    QToolButton,
    QWidget,
    QWidgetAction,
)

from ..qt_utils import literal_tooltip
from ..screen_fit import BY_KEYBOARD
from . import icons
from .tokens import current

__all__ = [
    "Dot",
    "ElidedLabel",
    "FocusRing",
    "GaugeBar",
    "IconButton",
    "Pill",
    "SectionHeading",
    "SegmentedControl",
    "clear_layout",
    "icon_button",
    "label",
    "menu_heading",
    "menu_headings",
    "repolish",
    "separator",
    "set_tone",
]


def repolish(widget: QWidget) -> None:
    """Applies the style sheet again, after a property that it reads has changed."""
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


def set_tone(widget: QWidget, tone: str | None) -> None:
    """The words of ``widget`` in the color of a status, "error", "success" or "warning", or in
    their own (``None``): the style sheet of the interface has the colors (property ``tone``).
    """
    if widget.property("tone") != tone:
        widget.setProperty("tone", tone)
        repolish(widget)


def label(text: str = "", role: str = "") -> QLabel:
    """A label with the look of ``role`` (see :mod:`.theme`), its text shown as it is."""
    result = QLabel(text)
    result.setTextFormat(Qt.TextFormat.PlainText)
    if role:
        result.setProperty("role", role)
    return result


def menu_heading(menu: QMenu, text: str) -> QWidgetAction:
    """A small heading over a group of the entries of ``menu``.

    The style sheet of the interface draws the separators of a menu as a line, which is all of
    what a section (``QMenu.addSection``) then shows: its text is lost. The heading is a label,
    in a disabled action: the arrow keys go past it.
    """
    heading = QWidgetAction(menu)
    heading.setText(text)
    heading.setProperty("menuHeading", True)
    caption = label(text.upper(), "caption")
    caption.setContentsMargins(14, 9, 14, 3)
    heading.setDefaultWidget(caption)
    menu.addAction(heading)
    heading.setEnabled(False)
    caption.setEnabled(True)  # the action is disabled for the keys, not to look it
    return heading


def menu_headings(menu: QMenu) -> list[str]:
    """The texts of the headings that :func:`menu_heading` put in ``menu``."""
    return [action.text() for action in menu.actions() if action.property("menuHeading")]


def separator(orientation: Qt.Orientation = Qt.Orientation.Horizontal) -> QFrame:
    """A line one pixel thick."""
    line = QFrame()
    line.setProperty("separator", True)
    if orientation is Qt.Orientation.Horizontal:
        line.setFixedHeight(1)
    else:
        line.setFixedWidth(1)
    return line


def clear_layout(layout: QLayout) -> None:
    """Empties ``layout``, hiding its widgets before they are deleted."""
    while (item := layout.takeAt(0)) is not None:
        if (widget := item.widget()) is not None:
            widget.hide()
            widget.deleteLater()
        elif (inner := item.layout()) is not None:
            clear_layout(inner)


#: The focus that comes back rather than is taken: a widget has it again when its window, or a
#: popup over it, gives it back.
_COMES_BACK = (Qt.FocusReason.ActiveWindowFocusReason, Qt.FocusReason.PopupFocusReason)


class FocusRing(QWidget):
    """A line of the main color inside the edges of ``target`` while the keyboard is on it, for
    what a style sheet cannot ring without moving what it holds: a panel that scrolls, the canvas
    of a menu. A click does not show it.
    """

    def __init__(self, target: QWidget) -> None:
        super().__init__(target)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._by_keyboard = False
        self.hide()
        target.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        kind = event.type()
        if kind == QEvent.Type.FocusIn and isinstance(event, QFocusEvent):
            if event.reason() not in _COMES_BACK:
                self._by_keyboard = event.reason() in BY_KEYBOARD
            self.setVisible(self._by_keyboard)
            self._cover()
        elif kind == QEvent.Type.FocusOut:
            self.hide()
        elif kind == QEvent.Type.Resize:
            self._cover()
        return False

    def _cover(self) -> None:
        target = self.parentWidget()
        assert target is not None  # the ring is made for one, and goes with it
        self.setGeometry(target.rect())
        self.raise_()  # over the viewport, the scroll bars and the rulers

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setPen(QPen(QColor(current().accent), 1))
        painter.drawRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5))


def paint_focus_frame(viewport: QWidget) -> None:
    """The frame of a list that has the keyboard and no current row to mark, painted on its
    ``viewport`` by the paint event of the list.
    """
    painter = QPainter(viewport)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(current().accent), 1))
    painter.drawRoundedRect(QRectF(viewport.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)


class IconButton(QToolButton):
    """A button that shows an icon of the interface alone, in the colors of the theme: drawn
    again when they change (:func:`~bdstyler.gui.design.theme.restyle_all`).
    """

    def __init__(self, name: str, *, muted: bool = True) -> None:
        super().__init__()
        self._name, self._muted = name, muted
        self.restyle()

    def restyle(self) -> None:
        """The colors changed: the icon is drawn again."""
        draw = icons.muted_icon if self._muted else icons.themed_icon
        self.setIcon(draw(self._name, current()))


def icon_button(
    name: str, tooltip: str, *, size: int = 18, variant: str = "icon", muted: bool = True
) -> QToolButton:
    """A button that shows the icon ``name`` alone, with ``tooltip`` as its name."""
    button = IconButton(name, muted=muted)
    button.setIconSize(QSize(size, size))
    button.setToolTip(tooltip)
    button.setAccessibleName(tooltip)
    button.setProperty("variant", variant)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


class ElidedLabel(QLabel):
    """One line of text, cut short with "…" when there is no room, its full text then in a tool
    tip. :meth:`text` still gives the whole text.
    """

    def __init__(
        self,
        text: str = "",
        role: str = "",
        mode: Qt.TextElideMode = Qt.TextElideMode.ElideRight,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self._full = ""
        self._short = ""
        self._mode = mode
        if role:
            self.setProperty("role", role)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setText(text)

    def setText(self, text: str) -> None:
        self._full = text
        self._elide()
        self.updateGeometry()

    def text(self) -> str:
        return self._full

    def set_short(self, text: str) -> None:
        """What is shown in place of the text where that one would be cut, itself cut if need be;
        :meth:`text` and the tool tip still give the whole text.
        """
        self._short = text
        self._elide()

    def sizeHint(self) -> QSize:
        metrics = QFontMetrics(self.font())
        return QSize(metrics.horizontalAdvance(self._full) + 2, metrics.height())

    def minimumSizeHint(self) -> QSize:
        return QSize(QFontMetrics(self.font()).horizontalAdvance("…"), self.sizeHint().height())

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._elide()

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._elide()

    def _elide(self) -> None:
        metrics = QFontMetrics(self.font())
        width = max(0, self.contentsRect().width())
        text = self._full
        if width and self._short and metrics.horizontalAdvance(text) > width:
            text = self._short
        shown = metrics.elidedText(text, self._mode, width) if width else text
        super().setText(shown)
        self.setToolTip(literal_tooltip(self._full) if shown != self._full else "")


class Pill(QLabel):
    """A word in a rounded box, of a kind: "neutral", "accent", "success", "warning" or
    "danger", which the style sheet of the interface draws (property ``pill``).
    """

    def __init__(self, text: str = "", kind: str = "neutral", parent: QWidget | None = None):
        super().__init__(parent)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setText(text)
        self.setProperty("pill", kind)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)

    def kind(self) -> str:
        return str(self.property("pill"))

    def set_kind(self, kind: str) -> None:
        if kind != self.kind():
            self.setProperty("pill", kind)
            repolish(self)


class Dot(QWidget):
    """A small disc of color: a state."""

    def __init__(self, color: str, diameter: int = 8, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = color
        self.setFixedSize(diameter, diameter)

    def color(self) -> str:
        return self._color

    def set_color(self, color: str) -> None:
        self._color = color
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(self._color))
        painter.drawEllipse(self.rect())


class SectionHeading(QWidget):
    """The title of a part of a dialog, in small capitals after a dot of color; widgets added to
    :attr:`row` stand at its right.

    ``title``: the text, or a label of the dialog whose text changes. The capitals are those of
    the font: the text itself stays as written, for the translations and screen readers.
    """

    def __init__(
        self, title: str | QLabel, kind: str = "accent", parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(0, 2, 0, 0)
        self.row.setSpacing(8)
        self._dot = Dot("", 8)
        self.row.addWidget(self._dot)
        self.label = label(title) if isinstance(title, str) else title
        self.label.setObjectName("sectionHeading")
        font = self.label.font()
        font.setPixelSize(11)
        font.setBold(True)
        font.setCapitalization(QFont.Capitalization.AllUppercase)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.8)
        self.label.setFont(font)
        self.row.addWidget(self.label)
        self.row.addStretch(1)
        self.set_kind(kind)

    def set_kind(self, kind: str) -> None:
        """The color of the dot and of the words: "accent", "warning" or "danger"."""
        colors = current()
        color = {"warning": colors.warning, "danger": colors.danger}.get(kind, colors.accent)
        self._dot.set_color(color)
        if self.label.property("kind") != kind:
            self.label.setProperty("kind", kind)
            repolish(self.label)


class GaugeBar(QWidget):
    """How full something is, as a thin bar: the main color, amber near the end, red over it."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ratio = 0.0
        self._warning = 0.9
        self.setFixedHeight(5)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def ratio(self) -> float:
        return self._ratio

    def set_ratio(self, ratio: float, *, warning: float = 0.9) -> None:
        self._ratio, self._warning = max(0.0, ratio), warning
        self.update()

    def color(self) -> str:
        colors = current()
        if self._ratio > 1:
            return colors.danger
        return colors.warning if self._ratio >= self._warning else colors.accent

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        area = QRectF(self.rect())
        radius = area.height() / 2
        painter.setBrush(QColor(current().control))
        painter.drawRoundedRect(area, radius, radius)
        if self._ratio > 0:
            area.setWidth(max(area.height(), area.width() * min(1.0, self._ratio)))
            painter.setBrush(QColor(self.color()))
            painter.drawRoundedRect(area, radius, radius)


class SegmentedControl(QFrame):
    """A row of choices, one of them chosen, in one rounded box: its segments follow checkable
    actions (:meth:`add_action`).
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("segmented")
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(3, 3, 3, 3)
        self._layout.setSpacing(2)
        self.buttons: dict[str, QToolButton] = {}
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)

    def add_action(self, key: str, action: QAction) -> QToolButton:
        button = QToolButton()
        button.setDefaultAction(action)
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        button.setObjectName("segmentButton")
        self._layout.addWidget(button)
        self.buttons[key] = button
        return button

    def set_value(self, key: str) -> None:
        self.buttons[key].setChecked(True)

    def value(self) -> str:
        return next((key for key, button in self.buttons.items() if button.isChecked()), "")
