"""The main color of the interface, as the user chooses it: the colors offered by name, their
swatches, a color of one's own, and the row of the Preferences (:class:`AccentPicker`).

The colors that follow from it are made by :func:`~bdstyler.gui.design.tokens.theme`.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QButtonGroup,
    QColorDialog,
    QHBoxLayout,
    QPushButton,
    QToolButton,
    QWidget,
)

from bdstyler.core.settings import ACCENT_COLORS
from bdstyler.i18n import tr, tr_noop

from .tokens import contrast

__all__ = ["ACCENT_NAMES", "AccentPicker", "ask_accent", "swatch_icon"]

#: The names of the main colors offered (translated when shown).
ACCENT_NAMES = {
    "blue": tr_noop("Bleu"),
    "teal": tr_noop("Sarcelle"),
    "green": tr_noop("Vert"),
    "purple": tr_noop("Violet"),
    "pink": tr_noop("Rose"),
    "red": tr_noop("Rouge"),
    "orange": tr_noop("Orange"),
    "graphite": tr_noop("Graphite"),
}
_SWATCH = 22


def swatch_icon(color: str, size: int = _SWATCH) -> QIcon:
    """A rounded square of ``color``, with a check mark once chosen."""
    icon = QIcon()
    mark = "#000000" if contrast(color, "#ffffff") < 2 else "#ffffff"
    for scale in (1, 2):
        for checked in (False, True):
            pixmap = QPixmap(size * scale, size * scale)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.scale(scale, scale)
            # A gray edge, faint on either ground: the colors close to it stand out from it.
            painter.setPen(QPen(QColor(128, 128, 128, 90), 1))
            painter.setBrush(QColor(color))
            painter.drawRoundedRect(QRectF(1.5, 1.5, size - 3, size - 3), 5, 5)
            if checked:
                pen = QPen(QColor(mark), size / 9)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                painter.setPen(pen)
                check = [(0.28, 0.52), (0.44, 0.68), (0.73, 0.34)]
                painter.drawPolyline(QPolygonF([QPointF(x * size, y * size) for x, y in check]))
            painter.end()
            state = QIcon.State.On if checked else QIcon.State.Off
            icon.addPixmap(pixmap, QIcon.Mode.Normal, state)
    return icon


def ask_accent(parent: QWidget, accent: str) -> str | None:
    """A color of one's own, from the dialog of the system, starting at ``accent``;
    "#rrggbb", or ``None`` if the user gave up.
    """
    initial = QColor(ACCENT_COLORS.get(accent, accent))
    color = QColorDialog.getColor(initial, parent, tr("Couleur principale"))
    return color.name() if color.isValid() else None


class AccentPicker(QWidget):
    """A row of swatches, one of them chosen: the colors offered, the user's own one if they
    took one, and "Other…".
    """

    def __init__(self, accent: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        #: A color of one's own, or ``None`` (extension point of the tests).
        self.pick_color: Callable[[str], str | None] = lambda initial: ask_accent(self, initial)
        self._accent = accent
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(2)
        group = QButtonGroup(self)
        #: The swatches of the colors offered, by name.
        self.swatches: dict[str, QToolButton] = {}
        for key, color in ACCENT_COLORS.items():
            swatch = self._swatch(group, swatch_icon(color), tr(ACCENT_NAMES[key]))
            swatch.clicked.connect(lambda _checked=False, k=key: self.set_value(k))
            row.addWidget(swatch)
            self.swatches[key] = swatch
        self.own_swatch = self._swatch(group, QIcon(), tr("Couleur personnalisée"))
        row.addWidget(self.own_swatch)
        self.other_button = QPushButton(tr("Autre…"))
        self.other_button.setAutoDefault(False)
        self.other_button.clicked.connect(self.choose_other)
        row.addSpacing(6)
        row.addWidget(self.other_button)
        row.addStretch(1)
        self.set_value(accent)

    def value(self) -> str:
        """The color chosen: a name of the colors offered, or "#rrggbb"."""
        return self._accent

    def set_value(self, accent: str) -> None:
        self._accent = accent
        offered = self.swatches.get(accent)
        if offered is None:
            self.own_swatch.setIcon(swatch_icon(accent))
        self.own_swatch.setVisible(offered is None)
        (self.own_swatch if offered is None else offered).setChecked(True)

    def choose_other(self) -> None:
        chosen = self.pick_color(self._accent)
        if chosen is not None:
            self.set_value(chosen)

    @staticmethod
    def _swatch(group: QButtonGroup, icon: QIcon, name: str) -> QToolButton:
        button = QToolButton()
        button.setObjectName("accentSwatch")
        button.setIcon(icon)
        button.setIconSize(QSize(_SWATCH, _SWATCH))
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setToolTip(name)
        button.setAccessibleName(name)
        group.addButton(button)
        return button
