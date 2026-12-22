"""Widgets that the parts of the interface share: collapsible sections, segmented controls,
pills, status dots, thin gauges, labels that cut their text short.

Painted ones read their colors from :func:`~bdstyler.gui.design.tokens.current`.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QAction, QColor, QFontMetrics, QPainter, QPaintEvent, QResizeEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QMenu,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from ..qt_utils import literal_tooltip
from . import icons
from .tokens import current

__all__ = [
    "Dot",
    "ElidedLabel",
    "GaugeBar",
    "IconButton",
    "Pill",
    "Section",
    "SegmentedControl",
    "clear_layout",
    "icon_button",
    "label",
    "menu_heading",
    "menu_headings",
    "separator",
]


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
        shown = metrics.elidedText(self._full, self._mode, width) if width else self._full
        super().setText(shown)
        self.setToolTip(literal_tooltip(self._full) if shown != self._full else "")


class Pill(QLabel):
    """A word in a rounded box, of a kind: "neutral", "accent", "success", "warning" or
    "danger".
    """

    def __init__(self, text: str = "", kind: str = "neutral", parent: QWidget | None = None):
        super().__init__(parent)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setText(text)
        self._kind = kind
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self._style()

    def kind(self) -> str:
        return self._kind

    def set_kind(self, kind: str) -> None:
        if kind != self._kind:
            self._kind = kind
            self._style()

    def restyle(self) -> None:
        """The main color changed: the colors baked into the style sheet are taken again."""
        self._style()

    def _style(self) -> None:
        colors = current()
        background, text, border = {
            "neutral": (colors.control, colors.text_soft, colors.field_border),
            "accent": (colors.accent_soft, colors.link, colors.accent_soft),
            "success": (colors.control, colors.success, colors.field_border),
            "warning": (colors.warning_soft, colors.warning_text, colors.warning),
            "danger": (colors.control, colors.danger, colors.danger),
        }[self._kind]
        self.setStyleSheet(
            f"background: {background}; color: {text}; border: 1px solid {border};"
            " border-radius: 11px; padding: 3px 10px; font-weight: 600; font-size: 12px;"
        )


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
    """A row of choices, one of them chosen, in one rounded box.

    Its segments follow checkable actions (:meth:`add_action`), or are plain buttons of one
    group (:meth:`add_choice`).
    """

    #: A plain segment was chosen: its value.
    chosen = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("segmented")
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(3, 3, 3, 3)
        self._layout.setSpacing(2)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self.buttons: dict[str, QPushButton | QToolButton] = {}
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self._style()

    def add_action(self, key: str, action: QAction) -> QToolButton:
        button = QToolButton()
        button.setDefaultAction(action)
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        button.setObjectName("segmentButton")
        self._layout.addWidget(button)
        self.buttons[key] = button
        return button

    def add_choice(self, key: str, text: str) -> QPushButton:
        button = QPushButton(text)
        button.setCheckable(True)
        button.setAutoDefault(False)
        button.setObjectName("segmentButton")
        self._group.addButton(button)
        button.clicked.connect(lambda _checked=False, k=key: self.chosen.emit(k))
        self._layout.addWidget(button)
        self.buttons[key] = button
        return button

    def set_value(self, key: str) -> None:
        self.buttons[key].setChecked(True)

    def value(self) -> str:
        return next((key for key, button in self.buttons.items() if button.isChecked()), "")

    def restyle(self) -> None:
        """The main color changed: the colors baked into the style sheet are taken again."""
        self._style()

    def _style(self) -> None:
        colors = current()
        self.setStyleSheet(
            f"#segmented {{ background: {colors.canvas}; border: 1px solid {colors.border};"
            " border-radius: 9px; }"
            "#segmented #segmentButton { background: transparent; border: none;"
            f" border-radius: 6px; padding: 4px 18px; color: {colors.muted}; font-weight: 600; }}"
            f"#segmented #segmentButton:hover {{ color: {colors.text}; }}"
            "#segmented #segmentButton:checked {"
            f" background: {colors.accent_strong}; color: {colors.accent_text}; }}"
            f"#segmented #segmentButton:disabled {{ color: {colors.disabled}; }}"
        )


class Section(QWidget):
    """A part of a panel under a title, that a click folds away."""

    toggled = Signal(bool)

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.header = QToolButton()
        self.header.setObjectName("sectionHeader")
        self.header.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.header.setCheckable(True)
        self.header.setChecked(True)
        self.header.setText(title.upper())
        self.header.setAccessibleName(title)
        self.header.setIconSize(QSize(14, 14))
        self.header.setCursor(Qt.CursorShape.PointingHandCursor)
        self.header.setStyleSheet(
            "#sectionHeader { background: transparent; border: none; padding: 10px 0 6px 0;"
            " font-size: 11px; font-weight: 700; }"
            "#sectionHeader:checked { background: transparent; }"
        )
        self.header.toggled.connect(self._follow)
        top = QHBoxLayout()
        top.setContentsMargins(16, 0, 12, 0)
        top.addWidget(self.header)
        top.addStretch(1)
        #: What stands at the right of the title: buttons of the section.
        self.tools = QHBoxLayout()
        self.tools.setSpacing(2)
        top.addLayout(self.tools)
        outer.addLayout(top)
        self.body = QWidget()
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(16, 0, 16, 10)
        outer.addWidget(self.body)
        self._show_arrow(True)

    def set_title(self, title: str) -> None:
        self.header.setText(title.upper())
        self.header.setAccessibleName(title)

    def add_widget(self, widget: QWidget) -> None:
        self.body_layout.addWidget(widget)

    def is_expanded(self) -> bool:
        return self.header.isChecked()

    def set_expanded(self, expanded: bool) -> None:
        self.header.setChecked(expanded)

    def _follow(self, expanded: bool) -> None:
        self.body.setVisible(expanded)
        self._show_arrow(expanded)
        self.toggled.emit(expanded)

    def _show_arrow(self, expanded: bool) -> None:
        name = "chevron_down" if expanded else "chevron_right"
        self.header.setIcon(icons.muted_icon(name, current()))

    def restyle(self) -> None:
        """The colors changed: the arrow is drawn again."""
        self._show_arrow(self.header.isChecked())
