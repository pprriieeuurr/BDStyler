"""Start dialog: the gallery of templates, and at startup the projects to open again.

Shown when BDStyler starts without a project to open, and by File → New project. Each template
(:mod:`bdstyler.core.templates`) shows its main menu as the screen will show it, its
description and what it holds: video slots to fill, menus. Beside them are its variants, the
same project in other colors. After the empty project come the templates of the user
(:mod:`bdstyler.core.user_templates`), which can be imported, exported, renamed and deleted
there. At startup, the recent projects and "Open a project…" come along, so that the dialog is
the way into BDStyler.

The dialog only *chooses* and asks: :class:`StartChoice` says what was chosen, and its signals
what is to be done with the templates of the user; the main window does it. The interface offers
the same choice on the New page of its File view (:mod:`bdstyler.gui.shell.file_view`), with the
widgets of this module: the cards of the galleries (:class:`CardDelegate`), what the chosen
template holds (:class:`TemplateDetails`) and its colors (:class:`VariantPicker`).
"""

from __future__ import annotations

import html
import logging
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import (
    QEvent,
    QItemSelectionModel,
    QModelIndex,
    QPersistentModelIndex,
    QPointF,
    QRectF,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QIcon,
    QImage,
    QKeyEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QBoxLayout,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from bdstyler.core.slots import empty_slots
from bdstyler.core.templates import BLANK, Template, templates
from bdstyler.core.user_templates import TemplateError, TemplateStore, UserTemplate
from bdstyler.i18n import join_list, tr, trn
from bdstyler.models import Project

from .design.tokens import contrast, current
from .design.widgets import Dot, ElidedLabel, separator
from .menu_raster import render_menu_preview
from .qt_utils import to_qcolor

__all__ = [
    "PREVIEW_SIZE",
    "VARIANT_SIZE",
    "CardDelegate",
    "Choice",
    "Offered",
    "StartChoice",
    "TemplateDetails",
    "TemplateDialog",
    "VariantPicker",
    "caption_label",
    "describe_contents",
    "key_after_refill",
    "offered_templates",
    "preview_icon",
    "template_preview",
    "template_tooltip",
]

_LOG = logging.getLogger(__name__)

#: A template that the galleries offer: of BDStyler, or of the user.
Offered = Template | UserTemplate
#: Characters of the description of a template of the user shown below its name; the rest is
#: in the tooltip.
_DESCRIPTION_SHOWN = 200

#: Size of the previews of the gallery (16:9, like the menus).
PREVIEW_SIZE = QSize(224, 126)
#: Size of the previews of the variants of a template.
VARIANT_SIZE = QSize(128, 72)
#: Variants seen side by side: as many as each template has.
_VARIANTS_SHOWN = 3
_KEY = Qt.ItemDataRole.UserRole
#: What a :class:`VariantPicker` offers: the key of a variant, its name and its preview.
Choice = tuple[str, str, QIcon]
#: Slots named one by one up to this number; beyond, the first and the last.
_NAMED_SLOTS = 4
#: The ground and the "+" of the preview of the empty project.
_BLANK_GROUND = "#111520"
_BLANK_MARK = "#8b95a5"


@dataclass(frozen=True, slots=True)
class StartChoice:
    """What was chosen: a template to start from, in one of its variants, a recent project, or
    another project.
    """

    template: str | None = None
    variant: str | None = None  # None: the usual colors of the template
    path: Path | None = None
    browse: bool = False


def describe_contents(project: Project) -> list[str]:
    """What a template holds, in a few lines: its video slots, then its menus."""
    lines: list[str] = []
    names = [title.name for title in empty_slots(project)]
    if names:
        shown = (
            join_list(names)
            if len(names) <= _NAMED_SLOTS
            else tr("de « {first} » à « {last} »").format(first=names[0], last=names[-1])
        )
        lines.append(
            trn(
                "{count} emplacement vidéo : {names}",
                "{count} emplacements vidéo : {names}",
                len(names),
            ).format(count=len(names), names=shown)
        )
    menus = [menu.name for menu in project.menus]
    lines.append(
        trn("{count} menu : {names}", "{count} menus : {names}", len(menus)).format(
            count=len(menus), names=join_list(menus)
        )
    )
    return lines


def offered_templates(store: TemplateStore | None) -> Iterator[tuple[Offered, Project]]:
    """What the galleries offer, with a project made from each one: the empty project, the
    templates of the user, then those of BDStyler. A template of the user that cannot be read
    is left out.
    """
    blank, *built_in = templates()  # the empty project comes first
    yield blank, blank.build()
    for own in store.templates() if store is not None else []:
        try:
            project = own.build()
        except TemplateError as exc:
            _LOG.warning("Template left aside: %s (%s)", own.path, exc)
            continue
        yield own, project
    for template in built_in:
        yield template, template.build()


def key_after_refill(before: Sequence[str], current: str | None, after: Sequence[str]) -> str:
    """The template to choose once a gallery is filled again: a new one if there is one, else
    the one that was chosen, else the first one.
    """
    new = [key for key in after if key not in before]
    if before and new:
        return new[0]
    return current if current is not None and current in after else after[0]


def template_tooltip(template: Offered) -> str:
    """The description of ``template``, as a tooltip shows it: as plain text, even when it comes
    from someone else.
    """
    text = template.description
    if not text and isinstance(template, UserTemplate):
        text = tr("Un de vos modèles")
    # Qt reads rich text in tooltips: everything is escaped, and said to be rich text.
    return f"<qt>{html.escape(text).replace(chr(10), '<br>')}</qt>" if text else ""


def _summary(description: str) -> str:
    """The description on a few lines at most."""
    text = " ".join(description.split())
    if len(text) <= _DESCRIPTION_SHOWN:
        return text
    return f"{text[: _DESCRIPTION_SHOWN - 1].rstrip()}…"


def template_preview(
    template: Offered | None, project: Project, ratio: float = 1.0, size: QSize = PREVIEW_SIZE
) -> QPixmap:
    """The main menu, reduced; the empty project gets a "+" so as not to look broken.

    Drawn with as many pixels as the screen shows (``ratio``: its device pixel ratio), so that
    the preview stays sharp on a high-density screen.
    """
    pixels = size * ratio
    menu = project.main_menu()
    if template is not None and template.key == BLANK:
        image = _blank_picture(pixels)
    elif menu is None:  # every template has one; a blank picture otherwise
        image = QImage(pixels, QImage.Format.Format_RGB32)
        image.fill(QColor("black"))
    else:
        image = render_menu_preview(menu, pixels.width())
    pixmap = QPixmap.fromImage(image)
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


def _blank_picture(size: QSize) -> QImage:
    """A dark picture with a thin "+" at its center: the empty project."""
    image = QImage(size, QImage.Format.Format_RGB32)
    image.fill(QColor(_BLANK_GROUND))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(_BLANK_MARK), max(1.0, size.height() * 0.016))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    x, y, arm = size.width() / 2, size.height() / 2, size.height() * 0.1
    painter.drawLine(QPointF(x - arm, y), QPointF(x + arm, y))
    painter.drawLine(QPointF(x, y - arm), QPointF(x, y + arm))
    painter.end()
    return image


def preview_icon(
    template: Offered | None, project: Project, ratio: float = 1.0, size: QSize = PREVIEW_SIZE
) -> QIcon:
    """:func:`template_preview` as an icon that keeps its colors when its item is selected."""
    picture = template_preview(template, project, ratio, size)
    icon = QIcon(picture)
    icon.addPixmap(picture, QIcon.Mode.Selected)  # no tint over the preview
    return icon


def _name_font(font: QFont, *, chosen: bool) -> QFont:
    """The font of the name of a card."""
    result = QFont(font)
    result.setWeight(QFont.Weight.DemiBold if chosen else QFont.Weight.Medium)
    return result


class CardDelegate(QStyledItemDelegate):
    """Paints the items of a list as cards: the preview, its corners rounded, above the name. The
    chosen one has the main color around it, and a check when ``badge``.
    """

    RADIUS = 11
    _PREVIEW_RADIUS = 6
    #: Room left of a card and above it: its glow. The rest of the gap is after it.
    MARGIN = 3

    def __init__(
        self, view: QListWidget, *, preview: QSize, gap: int, inset: int = 7, badge: bool = False
    ) -> None:
        super().__init__(view)
        self._view = view
        #: Size at which the previews are shown.
        self.preview = QSize(preview)
        #: Room between two cards.
        self.gap = gap
        self.inset = inset
        self.badge = badge
        #: Only the card that has the keyboard focus is marked: a list where a click is a command.
        self.focus_only = False

    def card_size(self) -> QSize:
        name = QFontMetrics(_name_font(self._view.font(), chosen=True)).height()
        return QSize(
            self.preview.width() + 2 * self.inset,
            self.preview.height() + 2 * self.inset + name + 4,
        )

    def cell_size(self) -> QSize:
        """A card and the room around it: the grid of the list."""
        return self.card_size() + QSize(self.gap, self.gap)

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        return self.cell_size()

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        colors = current()
        state = option.state
        if self.focus_only:
            chosen = bool(state & QStyle.StateFlag.State_HasFocus)
        else:
            chosen = bool(state & QStyle.StateFlag.State_Selected)
        hovered = bool(state & QStyle.StateFlag.State_MouseOver)
        margin, after = self.MARGIN, self.MARGIN - self.gap
        card = QRectF(option.rect.adjusted(margin, margin, after, after))
        preview = QRectF(
            card.x() + self.inset,
            card.y() + self.inset,
            card.width() - 2 * self.inset,
            self.preview.height(),
        )
        painter.save()
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        if chosen:  # a glow around the chosen card, stronger while its list has the focus
            glow = QColor(colors.accent)
            glow.setAlpha(90 if self._view.hasFocus() else 50)
            painter.setPen(QPen(glow, 6))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(card, self.RADIUS, self.RADIUS)
        if chosen:
            fill, edge = colors.card_selected, QPen(QColor(colors.accent), 2)
        elif hovered:
            fill, edge = colors.control, QPen(QColor(colors.field_border), 1)
        else:
            fill, edge = colors.card, QPen(QColor(colors.border), 1)
        painter.setPen(edge)
        painter.setBrush(QColor(fill))
        inner = edge.widthF() / 2
        painter.drawRoundedRect(
            card.adjusted(inner, inner, -inner, -inner), self.RADIUS, self.RADIUS
        )
        icon = index.data(Qt.ItemDataRole.DecorationRole)
        if isinstance(icon, QIcon):
            icon.paint(painter, preview.toRect())
        self._round_corners(painter, preview, QColor(fill))
        self._draw_name(painter, option.font, card, preview, str(index.data()), chosen)
        if chosen and self.badge:
            self._draw_check(painter, QPointF(preview.right() - 14, preview.top() + 14))
        painter.restore()

    def _round_corners(self, painter: QPainter, preview: QRectF, ground: QColor) -> None:
        radius = self._PREVIEW_RADIUS
        corners = QPainterPath()
        corners.addRect(preview.adjusted(-0.5, -0.5, 0.5, 0.5))
        rounded = QPainterPath()
        rounded.addRoundedRect(preview, radius, radius)
        painter.fillPath(corners.subtracted(rounded), ground)
        painter.setPen(QPen(QColor(255, 255, 255, 20), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(preview.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)

    def _draw_name(
        self,
        painter: QPainter,
        font: QFont,
        card: QRectF,
        preview: QRectF,
        name: str,
        chosen: bool,
    ) -> None:
        font = _name_font(font, chosen=chosen)
        painter.setFont(font)
        colors = current()
        painter.setPen(QColor(colors.text if chosen else colors.text_soft))
        room = QRectF(
            card.x() + 6,
            preview.bottom() + 2,
            card.width() - 12,
            card.bottom() - preview.bottom() - 4,
        )
        shown = QFontMetrics(font).elidedText(name, Qt.TextElideMode.ElideRight, int(room.width()))
        painter.drawText(room, Qt.AlignmentFlag.AlignCenter, shown)

    def _draw_check(self, painter: QPainter, center: QPointF) -> None:
        colors = current()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colors.accent))
        painter.drawEllipse(center, 10, 10)
        pen = QPen(QColor(colors.accent_text), 2.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawPolyline(
            QPolygonF(
                [
                    center + QPointF(-4.5, 0.0),
                    center + QPointF(-1.5, 3.0),
                    center + QPointF(4.5, -3.0),
                ]
            )
        )


class VariantPicker(QListWidget):
    """The variants of a template side by side, each one as its main menu looks. One of them is
    always chosen, the usual one at first; a double click, or Enter, asks for it (``chosen``).
    """

    chosen = Signal()

    def __init__(self, parent: QWidget | None = None, *, preview_size: QSize = VARIANT_SIZE):
        super().__init__(parent)
        self.setObjectName("variantPicker")
        self.setAccessibleName(tr("Couleurs"))
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setMovement(QListView.Movement.Static)
        self.setWrapping(False)
        self.setUniformItemSizes(True)
        self.setMouseTracking(True)
        self.setIconSize(preview_size)
        #: The size at which the previews are drawn (see :meth:`set_shown_size`).
        self._drawn = QSize(preview_size)
        self._cards = CardDelegate(self, preview=preview_size, gap=12, inset=6)
        self.setItemDelegate(self._cards)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        #: The previews of each template, drawn when it is first shown.
        self._previews: dict[str, list[Choice]] = {}
        self.set_shown_size(preview_size)
        self.itemDoubleClicked.connect(self._choose_item)

    def set_shown_size(self, size: QSize) -> None:
        """Shows the previews at ``size``, at most the size they are drawn at."""
        self._cards.preview = size.boundedTo(self._drawn)
        cell = self._cards.cell_size()
        self.setGridSize(cell)
        margin = 2 * self.frameWidth() + 2
        self.setFixedSize(_VARIANTS_SHOWN * cell.width() + margin, cell.height() + margin)

    def show_template(self, template: Offered | None) -> None:
        """Offers the variants of ``template``, the usual one chosen; none for ``None``."""
        if template is None:
            self.clear()
            return
        previews = self._previews.get(template.key)
        if previews is None:
            ratio = self.devicePixelRatioF()
            previews = self._previews[template.key] = [
                (
                    variant.key,
                    variant.name,
                    preview_icon(template, template.build(variant.key), ratio, self._drawn),
                )
                for variant in template.variants
            ]
        self.show_choices(previews, previews[0][0] if previews else None)

    def show_choices(self, choices: Sequence[Choice], current: str | None) -> None:
        """Offers ``choices`` (key, name, preview), the one of key ``current`` chosen, or none."""
        self.clear()
        for key, name, icon in choices:
            item = QListWidgetItem(icon, name)
            item.setData(_KEY, key)
            self.addItem(item)
            if key == current:
                self.setCurrentItem(item)

    def variant_keys(self) -> list[str]:
        return [self.item(row).data(_KEY) for row in range(self.count())]

    def current_variant(self) -> str | None:
        item = self.currentItem()
        key = item.data(_KEY) if item is not None else None
        return key if isinstance(key, str) else None

    def select_variant(self, key: str) -> None:
        """Chooses the variant ``key`` (``KeyError`` if the template shown has no such one)."""
        keys = self.variant_keys()
        if key not in keys:
            raise KeyError(key)
        self.setCurrentRow(keys.index(key))

    def selectionCommand(
        self, index: QModelIndex | QPersistentModelIndex, event: QEvent | None = None
    ) -> QItemSelectionModel.SelectionFlag:
        # one variant stays chosen: neither a click beside them nor Ctrl+click clears it
        if index.isValid():
            return QItemSelectionModel.SelectionFlag.ClearAndSelect
        return QItemSelectionModel.SelectionFlag.NoUpdate

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.current_variant():
            self.chosen.emit()
        else:
            super().keyPressEvent(event)

    def _choose_item(self, item: QListWidgetItem) -> None:
        self.setCurrentItem(item)
        self.chosen.emit()


def caption_label(text: str) -> QLabel:
    """A small title in capitals (those of the font: the text stays as written)."""
    label = QLabel(text)
    label.setProperty("role", "caption")
    font = label.font()
    font.setCapitalization(QFont.Capitalization.AllUppercase)
    label.setFont(font)
    return label


def _one_line(text: str = "") -> ElidedLabel:
    """A line that takes the width its text needs, and is cut short when there is less."""
    label = ElidedLabel(text)
    label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
    return label


class _Description(QWidget):
    """What a template is and holds: its description, then one chip for each part of it."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._text = ""
        self.summary = QLabel()
        self.summary.setObjectName("templateSummary")
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        self.summary.setWordWrap(True)
        self._chips: list[tuple[QFrame, Dot, ElidedLabel]] = []
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(6)
        self._layout.addWidget(self.summary)

    def text(self) -> str:
        """Everything shown, one line for each part."""
        return self._text

    def set_contents(self, summary: str, lines: Sequence[str]) -> None:
        self._text = "\n".join(line for line in (summary, *lines) if line)
        self.summary.setText(summary)
        self.summary.setVisible(bool(summary))
        while len(self._chips) < len(lines):
            self._add_chip()
        for number, (chip, _dot, shown) in enumerate(self._chips):
            # The text first: a chip shown is laid out at the width of its text at once.
            shown.setText(lines[number] if number < len(lines) else "")
            chip.setVisible(number < len(lines))

    def set_dots(self, first: str, others: str) -> None:
        for number, (_chip, dot, _shown) in enumerate(self._chips):
            dot.set_color(first if number == 0 else others)

    def clear(self) -> None:
        self.set_contents("", [])

    def _add_chip(self) -> None:
        chip = QFrame()
        chip.setObjectName("templateChip")
        layout = QHBoxLayout(chip)
        layout.setContentsMargins(10, 5, 12, 5)
        layout.setSpacing(8)
        dot = Dot(current().accent, 7)
        layout.addWidget(dot, 0, Qt.AlignmentFlag.AlignVCenter)
        shown = _one_line()
        layout.addWidget(shown)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(chip)
        row.addStretch(1)
        self._layout.addLayout(row)
        self._chips.append((chip, dot, shown))


class TemplateDetails(QWidget):
    """What the chosen template holds and, beside it, the choice of its colors; for a template
    of the user, which has none, what can be done with it. A view can put what creates the
    project in :attr:`actions`, beside the colors or below them (:meth:`set_wide`).
    """

    variantChosen = Signal()  # a variant was double-clicked, or Enter pressed on it
    exportRequested = Signal(str)  # key of a template of the user
    renameRequested = Signal(str)
    deleteRequested = Signal(str)

    def __init__(self, parent: QWidget | None = None, *, variant_size: QSize = VARIANT_SIZE):
        super().__init__(parent)
        self._template: Offered | None = None
        self._own = ""  # key of the template of the user shown, "" for one of BDStyler
        self.title = _one_line()
        self.title.setObjectName("templateName")
        self.badge = QLabel()
        self.badge.setObjectName("resolutionBadge")
        self.badge.setTextFormat(Qt.TextFormat.PlainText)
        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        title_row.addWidget(self.title)
        title_row.addWidget(self.badge, 0, Qt.AlignmentFlag.AlignVCenter)
        title_row.addStretch(1)
        self.text = _Description()
        #: The name and the text of the template.
        self.column = QVBoxLayout()
        self.column.setSpacing(8)
        self.column.addLayout(title_row)
        self.column.addWidget(self.text)
        self.column.addStretch(1)

        self.variants_label = caption_label(tr("Couleurs"))
        self.variants = VariantPicker(preview_size=variant_size)
        self.variants.chosen.connect(self.variantChosen)
        self.variants.currentItemChanged.connect(self._show_dots)
        for widget in (self.variants_label, self.variants):
            policy = widget.sizePolicy()
            policy.setRetainSizeWhenHidden(True)  # the empty project has none: nothing moves
            widget.setSizePolicy(policy)

        self.own_label = caption_label(tr("Votre modèle"))
        self.export_button = QPushButton(tr("Exporter…"))
        self.export_button.setToolTip(tr("Enregistrer ce modèle dans un fichier, pour le partager"))
        self.export_button.clicked.connect(self._export)
        self.rename_button = QPushButton(tr("Renommer…"))
        self.rename_button.setToolTip(tr("Changer le nom et la description de ce modèle"))
        self.rename_button.clicked.connect(self._rename)
        self.delete_button = QPushButton(tr("Supprimer…"))
        self.delete_button.setToolTip(tr("Retirer ce modèle de vos modèles"))
        self.delete_button.setProperty("variant", "danger")
        self.delete_button.clicked.connect(self._delete)
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        for button in (self.export_button, self.rename_button, self.delete_button):
            button.setAutoDefault(False)  # Enter creates the project, wherever the focus is
            buttons.addWidget(button)
        buttons.addStretch(1)

        # Beside the text, one of two pages, as wide as each other: nothing moves.
        self._colors_page = QWidget()
        colors = QVBoxLayout(self._colors_page)
        colors.setContentsMargins(0, 0, 0, 0)
        colors.setSpacing(4)
        colors.addWidget(self.variants_label)
        colors.addWidget(self.variants)
        colors.addStretch(1)
        self._own_page = QWidget()
        own = QVBoxLayout(self._own_page)
        own.setContentsMargins(6, 0, 0, 0)
        own.setSpacing(10)
        own.addWidget(self.own_label)
        own.addLayout(buttons)
        own.addStretch(1)
        self.side = QStackedWidget()
        self.side.addWidget(self._colors_page)
        self.side.addWidget(self._own_page)

        #: What a view does with the template: its buttons. A row below the colors, or a column
        #: at the bottom beside them.
        self.actions = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.actions.setSpacing(12)
        self.actions.addStretch(1)
        self._right = QBoxLayout(QBoxLayout.Direction.TopToBottom)
        self._right.setSpacing(8)
        self._right.addWidget(self.side)
        self._right.addLayout(self.actions)

        layout = QHBoxLayout(self)  # (a spacing here would also be that of the columns)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self.column, 1)
        layout.addSpacing(16)
        layout.addWidget(separator(Qt.Orientation.Vertical))
        layout.addSpacing(16)
        layout.addLayout(self._right)
        self.show_template(None)

    def set_wide(self, wide: bool) -> None:
        """:attr:`actions` beside the colors (``wide``), or below them."""
        across, down = QBoxLayout.Direction.LeftToRight, QBoxLayout.Direction.TopToBottom
        self._right.setDirection(across if wide else down)
        self._right.setSpacing(24 if wide else 6)
        self.actions.setDirection(down if wide else across)

    def show_template(self, template: Offered | None) -> None:
        """Describes ``template`` and offers its variants; empty for ``None``."""
        self._template = template
        if template is None:
            self.title.setText("")
            self.badge.clear()
            self.text.clear()
            self.text.setToolTip("")
        else:
            project = template.build()
            self.title.setText(template.name)
            width, height = project.disc.video_format.size
            self.badge.setText(f"{width} × {height}")
            summary = _summary(template.description)
            self.text.set_contents(summary, describe_contents(project))
            shortened = summary != " ".join(template.description.split())
            self.text.setToolTip(template_tooltip(template) if shortened else "")
        self.badge.setVisible(template is not None)
        self._own = template.key if isinstance(template, UserTemplate) else ""
        self.side.setCurrentWidget(self._own_page if self._own else self._colors_page)
        for widget in (self.own_label, self.export_button, self.rename_button):
            widget.setVisible(bool(self._own))
        self.delete_button.setVisible(bool(self._own))
        self.variants.show_template(template)
        offered = self.variants.count() > 0
        self.variants_label.setVisible(offered)
        self.variants.setVisible(offered)
        self._show_dots()

    def restyle(self) -> None:
        """After the main color changed."""
        self._show_dots()
        self.variants.viewport().update()

    def _show_dots(self, *_args: object) -> None:
        """The dots of the chips: the main color, then that of the template as chosen."""
        colors = current()
        self.text.set_dots(colors.accent, self._template_color() or colors.accent)

    def _template_color(self) -> str:
        """The color of the chosen button of the main menu, "" if it can hardly be seen."""
        if self._template is None:
            return ""
        # While the picker is filled again, it can still hold a variant of another template.
        keys = {variant.key for variant in self._template.variants}
        key = self.variants.current_variant()
        menu = self._template.build(key if key in keys else None).main_menu()
        button = menu.default_button() if menu is not None else None
        if button is None:
            return ""
        for value in (button.style.selected.fill, button.style.selected.border_color):
            color = to_qcolor(value)
            if color.alpha() > 100 and contrast(color.name(), current().field) >= 1.6:
                return color.name()
        return ""

    def _export(self) -> None:
        if self._own:
            self.exportRequested.emit(self._own)

    def _rename(self) -> None:
        if self._own:
            self.renameRequested.emit(self._own)

    def _delete(self) -> None:
        if self._own:
            self.deleteRequested.emit(self._own)


class TemplateDialog(QDialog):
    """Gallery of the templates; at startup (``startup``), the projects to open as well. With a
    ``store``, the templates of the user are offered too, and can be managed.

    The signals ask the window to import, export, rename or delete a template of the user; it
    has done so when they return, and the gallery is filled again.
    """

    importRequested = Signal()
    exportRequested = Signal(str)  # key of the template
    renameRequested = Signal(str)
    deleteRequested = Signal(str)

    def __init__(
        self,
        *,
        startup: bool = False,
        recent: Sequence[Path] = (),
        store: TemplateStore | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Bienvenue dans BDStyler") if startup else tr("Nouveau projet"))
        self._choice: StartChoice | None = None
        self._store = store
        self._templates: dict[str, Offered] = {}

        intro = QLabel(
            tr(
                "Partez d'un modèle : menus, boutons et navigation sont prêts, il ne reste qu'à "
                "ajouter vos vidéos. Tout reste modifiable."
            )
        )
        intro.setWordWrap(True)

        self.gallery = QListWidget()
        self.gallery.setViewMode(QListView.ViewMode.IconMode)
        self.gallery.setIconSize(PREVIEW_SIZE)
        self.gallery.setGridSize(QSize(PREVIEW_SIZE.width() + 24, PREVIEW_SIZE.height() + 46))
        self.gallery.setResizeMode(QListView.ResizeMode.Adjust)
        self.gallery.setMovement(QListView.Movement.Static)
        self.gallery.setWordWrap(True)
        self.gallery.setUniformItemSizes(True)
        self.gallery.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.gallery.currentItemChanged.connect(self._show_details)
        self.gallery.itemDoubleClicked.connect(self._choose_item)

        self.import_button = QPushButton(tr("Importer un modèle…"))
        self.import_button.setToolTip(tr("Ajouter à vos modèles celui d'un fichier reçu"))
        self.import_button.setAutoDefault(False)
        self.import_button.clicked.connect(self._import)

        self.details_panel = TemplateDetails()
        self.details_panel.variantChosen.connect(self._choose_template)
        self.details_panel.exportRequested.connect(self.exportRequested)
        self.details_panel.renameRequested.connect(self._rename)
        self.details_panel.deleteRequested.connect(self._delete)
        self.details_title = self.details_panel.title
        bold = self.details_title.font()
        bold.setBold(True)
        self.details_title.setFont(bold)
        self.details = self.details_panel.text
        self.variants = self.details_panel.variants

        intro_row = QHBoxLayout()
        intro_row.addWidget(intro, 1)
        intro_row.addWidget(self.import_button, 0, Qt.AlignmentFlag.AlignTop)
        self.import_button.setVisible(store is not None and store.available)
        templates_box = QVBoxLayout()
        templates_box.addLayout(intro_row)
        templates_box.addWidget(self.gallery, 1)
        templates_box.addWidget(self.details_panel)
        top = QHBoxLayout()
        top.addLayout(templates_box, 3)

        self.recent_list: QListWidget | None = None
        if startup and recent:
            box = QGroupBox(tr("Projets récents"))
            box_layout = QVBoxLayout(box)
            self.recent_list = QListWidget()
            for path in recent:
                entry = QListWidgetItem(path.name)
                entry.setData(_KEY, str(path))
                entry.setToolTip(str(path))
                self.recent_list.addItem(entry)
            self.recent_list.itemActivated.connect(self._choose_recent)
            hint = QLabel(tr("Double-cliquez sur un projet pour l'ouvrir."))
            hint.setWordWrap(True)
            hint.setEnabled(False)
            box_layout.addWidget(self.recent_list, 1)
            box_layout.addWidget(hint)
            top.addWidget(box, 1)

        buttons = QDialogButtonBox()
        self.create_button = buttons.addButton(
            tr("Créer le projet"), QDialogButtonBox.ButtonRole.AcceptRole
        )
        # Named primary as well: the bold face of ":default" alone is not counted in its width.
        self.create_button.setProperty("variant", "primary")
        self.create_button.setDefault(True)
        self.create_button.clicked.connect(self._choose_template)
        self.open_button: QPushButton | None = None
        if startup:
            self.open_button = buttons.addButton(
                tr("Ouvrir un projet…"), QDialogButtonBox.ButtonRole.ActionRole
            )
            self.open_button.clicked.connect(self._choose_browse)
        buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(top, 1)
        layout.addWidget(buttons)
        self._fill()
        self.gallery.setCurrentRow(0)
        self.gallery.setFocus()
        wanted = QSize(1060 if self.recent_list is not None else 820, 700)
        screen = self.screen()
        if screen is not None:  # a small screen keeps the whole dialog in view
            available = screen.availableGeometry().size()
            wanted = wanted.boundedTo(
                QSize(available.width() * 9 // 10, available.height() * 9 // 10)
            )
        self.resize(wanted)

    # ------------------------------------------------------------------ result
    def choice(self) -> StartChoice | None:
        """What was chosen, once the dialog is accepted (``None`` before, or if cancelled)."""
        return self._choice

    def template_keys(self) -> list[str]:
        """Keys of the templates, in the order of the gallery."""
        return [self.gallery.item(row).data(_KEY) for row in range(self.gallery.count())]

    def select_template(self, key: str) -> None:
        """Makes the template ``key`` the current one (``KeyError`` if it does not exist)."""
        keys = self.template_keys()
        if key not in keys:
            raise KeyError(key)
        self.gallery.setCurrentRow(keys.index(key))

    def current_template(self) -> str | None:
        item = self.gallery.currentItem()
        key = item.data(_KEY) if item is not None else None
        return key if isinstance(key, str) else None

    # ------------------------------------------------------------------ templates
    def _fill(self) -> None:
        self.gallery.clear()
        self._templates.clear()
        ratio = self.devicePixelRatioF()
        for template, project in offered_templates(self._store):
            self._templates[template.key] = template
            item = QListWidgetItem(preview_icon(template, project, ratio), template.name)
            item.setData(_KEY, template.key)
            item.setToolTip(template_tooltip(template))
            self.gallery.addItem(item)

    def reload(self) -> None:
        """Shows the templates again, after those of the user changed: a new one is chosen, or
        else the one that was.
        """
        before, current = self.template_keys(), self.current_template()
        self._fill()
        self.select_template(key_after_refill(before, current, self.template_keys()))

    # The window acts on these signals before they return; the gallery then follows.
    def _import(self) -> None:
        self.importRequested.emit()
        self.reload()

    def _rename(self, key: str) -> None:
        self.renameRequested.emit(key)
        self.reload()

    def _delete(self, key: str) -> None:
        self.deleteRequested.emit(key)
        self.reload()

    # ------------------------------------------------------------------ choices
    def _show_details(self, current: QListWidgetItem | None, _previous: object = None) -> None:
        key = current.data(_KEY) if current is not None else None
        template = self._templates.get(key) if isinstance(key, str) else None
        self.details_panel.show_template(template)
        self.create_button.setEnabled(template is not None)

    def _choose_item(self, item: QListWidgetItem) -> None:
        self.gallery.setCurrentItem(item)
        self._choose_template()

    def _choose_template(self, *_args: object) -> None:
        key = self.current_template()
        if self._choice is None and key is not None:
            self._choice = StartChoice(template=key, variant=self.variants.current_variant())
            self.accept()

    def _choose_recent(self, item: QListWidgetItem) -> None:
        if self._choice is None:
            self._choice = StartChoice(path=Path(item.data(_KEY)))
            self.accept()

    def _choose_browse(self) -> None:
        if self._choice is None:
            self._choice = StartChoice(browse=True)
            self.accept()
