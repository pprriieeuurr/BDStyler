"""How the layers panel draws a row and edits a name: the kind, the name ("Button: Play"), the
eye, the lock.

The rows are items of a tree; this module holds what a row carries (the columns and the roles of
its cells) and the delegate that paints it. The colors are those of the interface when it has
colors of its own, those of the palette otherwise. With colors of its own, the chosen row and
the one under the mouse have one rounded background across their cells (:func:`paint_row`).
"""

from __future__ import annotations

from typing import NamedTuple

from PySide6.QtCore import (
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QLineEdit,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QWidget,
)
from shiboken6 import isValid

from bdstyler.i18n import tr
from bdstyler.models import ElementKind

from .layer_glyphs import paint_eye, paint_kind, paint_lock
from .layer_rows import Toggle, kind_name

__all__ = [
    "CELL",
    "DIMMED",
    "EYE",
    "ID",
    "IS_GROUP",
    "KIND",
    "KIND_ROOM",
    "LOCK",
    "NAME",
    "OWNER",
    "STATE",
    "LayerColors",
    "LayerDelegate",
    "paint_row",
    "row_text",
]

#: The property of a line for a name: the text that it was last given, or wrote. It holds another
#: one while it is typed in, and False once its row has changed under what is typed: what the line
#: holds is then written, whatever it is.
_KNOWN = "knownName"

#: The columns: name (with the kind), eye, lock.
NAME, EYE, LOCK = 0, 1, 2
#: Width of the columns of the eye and of the lock, and room taken by the kind before the name.
CELL = 26
KIND_ROOM = 24
ROLE = Qt.ItemDataRole.UserRole
#: What each cell carries: the identifier of the element or of the group, whether the row is a
#: group, its kind, whether it is dimmed (hidden), and the group of a member; the state of an
#: eye or of a lock.
ID, IS_GROUP, KIND, DIMMED, OWNER, STATE = (ROLE + n for n in range(6))


def kind_of(index: QModelIndex | QPersistentModelIndex) -> ElementKind | None:
    kind = index.data(KIND)  # of the name cell, which is the one that shows it
    return ElementKind(kind) if kind else None


def row_text(kind: ElementKind | None, name: str) -> str:
    """What a row shows: the kind and the name; the name alone for a group, and for an element
    that has nothing else to show than its kind.
    """
    if kind is None or name == kind_name(kind):
        return name
    return tr("{kind} : {name}").format(kind=kind_name(kind), name=name)


class LayerColors(NamedTuple):
    """The colors of the rows, when the interface has colors of its own."""

    text: QColor
    selected: QColor  # the background of the rows chosen
    selected_text: QColor
    selected_border: QColor | None = None  # around them
    hovered: QColor | None = None  # the background of the row under the mouse
    glyph: QColor | None = None  # the kind, the eye and the lock (``None``: that of the text)


def paint_row(
    painter: QPainter,
    cell: QRect,
    width: int,
    colors: LayerColors,
    *,
    selected: bool,
    hovered: bool,
    enabled: bool,
) -> None:
    """The part of the background of a row of ``width`` that falls in ``cell``: of the chosen
    row, or of the one under the mouse.
    """
    if selected:
        fill, border = colors.selected, colors.selected_border if enabled else None
    elif hovered and enabled and colors.hovered is not None:
        fill, border = colors.hovered, None
    else:
        return
    painter.save()
    painter.setClipRect(cell, Qt.ClipOperation.IntersectClip)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen if border is None else QPen(border, 1))
    painter.setBrush(fill)
    row = QRectF(0, cell.top(), width, cell.height()).adjusted(0.5, 1.5, -0.5, -1.5)
    painter.drawRoundedRect(row, 6, 6)
    painter.restore()


class LayerDelegate(QStyledItemDelegate):
    """Draws a row: the kind and the name, the eye, the lock; a name is edited in a line that
    leaves the kind visible. The name typed is announced, not written: the panel decides what
    becomes of it.
    """

    #: Identifier of the element, text typed.
    renamed = Signal(str, str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        #: The colors of the interface; ``None``: those of the palette of the view.
        self.colors: LayerColors | None = None

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        return QSize(0, max(30, option.fontMetrics.height() + 14))

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        shown = QStyleOptionViewItem(option)
        self.initStyleOption(shown, index)
        shown.text = ""
        enabled = bool(shown.state & QStyle.StateFlag.State_Enabled)
        selected = bool(shown.state & QStyle.StateFlag.State_Selected)
        colors = self.colors
        if colors is not None:
            view = shown.widget
            paint_row(
                painter,
                shown.rect,
                view.viewport().width()
                if isinstance(view, QAbstractItemView)
                else shown.rect.right(),
                colors,
                selected=selected,
                hovered=bool(shown.state & QStyle.StateFlag.State_MouseOver),
                enabled=enabled,
            )
            # The style paints no background of its own over it.
            shown.state &= ~(QStyle.StateFlag.State_Selected | QStyle.StateFlag.State_MouseOver)
        style = shown.widget.style() if shown.widget is not None else QApplication.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, shown, painter, shown.widget)
        color = self._text_color(shown, enabled, selected)
        glyph = QColor(colors.glyph) if colors is not None and colors.glyph else QColor(color)
        if not enabled:
            glyph.setAlphaF(color.alphaF())
        rect = shown.rect
        centre = QPointF(rect.center())
        if index.column() == EYE:
            paint_eye(painter, Toggle(index.data(STATE)), centre, glyph)
        elif index.column() == LOCK:
            paint_lock(painter, Toggle(index.data(STATE)), centre, glyph)
        else:
            if index.data(DIMMED):
                color.setAlphaF(color.alphaF() * 0.65)  # the name of a hidden element still reads
                glyph.setAlphaF(glyph.alphaF() * 0.65)
            kind = kind_of(index)
            kind_centre = QPointF(rect.left() + KIND_ROOM / 2, rect.center().y())
            paint_kind(painter, kind, kind_centre, glyph)
            painter.save()
            painter.setFont(shown.font)
            painter.setPen(color)
            width = rect.width() - KIND_ROOM - 4
            text = shown.fontMetrics.elidedText(
                row_text(kind, str(index.data(Qt.ItemDataRole.DisplayRole))),
                Qt.TextElideMode.ElideRight,
                width,
            )
            painter.drawText(
                rect.adjusted(KIND_ROOM, 0, -4, 0),
                int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
                text,
            )
            painter.restore()

    def _text_color(self, shown: QStyleOptionViewItem, enabled: bool, selected: bool) -> QColor:
        """The color of the text and of the glyphs of the row."""
        colors = self.colors
        if colors is not None:
            color = QColor(colors.selected_text if selected else colors.text)
            if not enabled:
                color.setAlphaF(0.4)
            return color
        if not enabled:
            group = QPalette.ColorGroup.Disabled
        elif shown.state & QStyle.StateFlag.State_Active:
            group = QPalette.ColorGroup.Active
        else:
            group = QPalette.ColorGroup.Inactive
        role = QPalette.ColorRole.HighlightedText if selected else QPalette.ColorRole.Text
        return QColor(shown.palette.color(group, role))

    def createEditor(
        self,
        parent: QWidget,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> QWidget:
        # Only the name is typed; the eye and the lock are clicked. Qt takes no editor for None.
        if index.column() != NAME:
            return None  # type: ignore[return-value]
        editor = super().createEditor(parent, option, index)
        editor.setAccessibleName(tr("Nom"))  # Qt gives the field of a cell no name
        return editor

    def setEditorData(self, editor: QWidget, index: QModelIndex | QPersistentModelIndex) -> None:
        # The row can change while its name is typed (choosing a DVD remakes a standard pop-up
        # menu, whose buttons can be renamed with it): what was typed is kept. A name that was
        # written follows the row again, so that an Undo of it shows.
        line = editor if isinstance(editor, QLineEdit) else None
        if line is not None and line.property(_KNOWN) not in (None, line.text()):
            line.setProperty(_KNOWN, False)
            return
        super().setEditorData(editor, index)
        if line is not None:
            line.setProperty(_KNOWN, line.text())

    def updateEditorGeometry(
        self,
        editor: QWidget,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        editor.setGeometry(option.rect.adjusted(KIND_ROOM - 2, 1, -1, -1))

    def setModelData(
        self,
        editor: QWidget,
        model: object,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        line = editor if isinstance(editor, QLineEdit) else None
        text = line.text() if line is not None else ""
        known = editor.property(_KNOWN)
        if known == text:
            return  # neither typed in nor changed since it was given or written
        if known is False and line is not None and not line.isModified():
            return  # what was typed as the row changed under it was taken back in the line
        self.renamed.emit(str(index.data(ID)), text)
        if isValid(editor):  # the rows may have been built again for the new name
            editor.setProperty(_KNOWN, text)
