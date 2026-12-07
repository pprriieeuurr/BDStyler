"""Start dialog: the gallery of templates, and at startup the projects to open again.

Shown when BDStyler starts without a project to open, and by File → New project. Each template
(:mod:`bdstyler.core.templates`) shows its main menu as the screen will show it, its
description and what it holds: video slots to fill, menus. Beside them are its variants, the
same project in other colors. At startup, the recent projects and "Open a project…" come along,
so that the dialog is the way into BDStyler.

The dialog only *chooses*: :class:`StartChoice` says what, and the main window does it. The
modern interface offers the same choice in its File view (``modern/backstage.py``), with the
widgets of this module.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import (
    QEvent,
    QItemSelectionModel,
    QModelIndex,
    QPersistentModelIndex,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QIcon, QImage, QKeyEvent, QPainter, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from bdstyler.core.slots import empty_slots
from bdstyler.core.templates import BLANK, Template, templates
from bdstyler.i18n import join_list, tr, trn
from bdstyler.models import Project

from .menu_raster import render_menu_preview

__all__ = [
    "PREVIEW_SIZE",
    "VARIANT_SIZE",
    "StartChoice",
    "TemplateDetails",
    "TemplateDialog",
    "VariantPicker",
    "describe_contents",
    "preview_icon",
    "template_preview",
]

#: Size of the previews of the gallery (16:9, like the menus).
PREVIEW_SIZE = QSize(224, 126)
#: Size of the previews of the variants of a template.
VARIANT_SIZE = QSize(128, 72)
#: Variants seen side by side: as many as each template has.
_VARIANTS_SHOWN = 3
_KEY = Qt.ItemDataRole.UserRole
#: Slots named one by one up to this number; beyond, the first and the last.
_NAMED_SLOTS = 4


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


def template_preview(
    template: Template, project: Project, ratio: float = 1.0, size: QSize = PREVIEW_SIZE
) -> QPixmap:
    """The main menu, reduced; the empty project gets a "+" so as not to look broken.

    Drawn with as many pixels as the screen shows (``ratio``: its device pixel ratio), so that
    the preview stays sharp on a high-density screen.
    """
    pixels = size * ratio
    menu = project.main_menu()
    if menu is None:  # every template has one; a blank picture otherwise
        image = QImage(pixels, QImage.Format.Format_RGB32)
        image.fill(QColor("black"))
    else:
        image = render_menu_preview(menu, pixels.width())
    if template.key == BLANK:
        painter = QPainter(image)
        font = QFont()
        font.setPixelSize(image.height() // 2)
        painter.setFont(font)
        painter.setPen(QColor(255, 255, 255, 140))
        painter.drawText(image.rect(), Qt.AlignmentFlag.AlignCenter, "+")
        painter.end()
    pixmap = QPixmap.fromImage(image)
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


def preview_icon(
    template: Template, project: Project, ratio: float = 1.0, size: QSize = PREVIEW_SIZE
) -> QIcon:
    """:func:`template_preview` as an icon that keeps its colors when its item is selected."""
    picture = template_preview(template, project, ratio, size)
    icon = QIcon(picture)
    icon.addPixmap(picture, QIcon.Mode.Selected)  # no tint over the preview
    return icon


class VariantPicker(QListWidget):
    """The variants of a template side by side, each one as its main menu looks. One of them is
    always chosen, the usual one at first; a double click, or Enter, asks for it (``chosen``).
    """

    chosen = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("variantPicker")
        self.setAccessibleName(tr("Couleurs"))
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setMovement(QListView.Movement.Static)
        self.setWrapping(False)
        self.setWordWrap(True)
        self.setIconSize(VARIANT_SIZE)
        cell = QSize(
            VARIANT_SIZE.width() + 12, VARIANT_SIZE.height() + 2 * self.fontMetrics().height()
        )
        self.setGridSize(cell)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        margin = 2 * self.frameWidth() + 4
        self.setFixedSize(_VARIANTS_SHOWN * cell.width() + margin, cell.height() + margin)
        #: The previews of each template, drawn when it is first shown.
        self._previews: dict[str, list[tuple[str, str, QIcon]]] = {}
        self.itemDoubleClicked.connect(self._choose_item)

    def show_template(self, template: Template | None) -> None:
        """Offers the variants of ``template``, the usual one chosen; none for ``None``."""
        self.clear()
        if template is None:
            return
        previews = self._previews.get(template.key)
        if previews is None:
            ratio = self.devicePixelRatioF()
            previews = self._previews[template.key] = [
                (
                    variant.key,
                    variant.name,
                    preview_icon(template, template.build(variant.key), ratio, VARIANT_SIZE),
                )
                for variant in template.variants
            ]
        for key, name, icon in previews:
            item = QListWidgetItem(icon, name)
            item.setData(_KEY, key)
            self.addItem(item)
        if previews:
            self.setCurrentRow(0)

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


class TemplateDetails(QWidget):
    """What the chosen template holds and, beside it, the choice of its colors."""

    variantChosen = Signal()  # a variant was double-clicked, or Enter pressed on it

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.title = QLabel()
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.text.setTextFormat(Qt.TextFormat.PlainText)
        self.text.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.text.setMinimumHeight(self.text.fontMetrics().lineSpacing() * 4)
        self.variants_label = QLabel(tr("Couleurs"))
        self.variants = VariantPicker()
        self.variants.chosen.connect(self.variantChosen)
        for widget in (self.variants_label, self.variants):
            policy = widget.sizePolicy()
            policy.setRetainSizeWhenHidden(True)  # the empty project has none: nothing moves
            widget.setSizePolicy(policy)

        #: The name and the text of the template; the File view puts its button below them.
        self.column = QVBoxLayout()
        self.column.addWidget(self.title)
        self.column.addWidget(self.text, 1)
        side = QVBoxLayout()
        side.addWidget(self.variants_label)
        side.addWidget(self.variants)
        side.addStretch(1)
        layout = QHBoxLayout(self)  # (a spacing here would also be that of the columns)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self.column, 1)
        layout.addSpacing(18)
        layout.addLayout(side)
        self.show_template(None)

    def show_template(self, template: Template | None) -> None:
        """Describes ``template`` and offers its variants; empty for ``None``."""
        if template is None:
            self.title.clear()
            self.text.clear()
        else:
            self.title.setText(template.name)
            lines = [template.description, *describe_contents(template.build())]
            self.text.setText("\n".join(lines))
        self.variants.show_template(template)
        offered = self.variants.count() > 0
        self.variants_label.setVisible(offered)
        self.variants.setVisible(offered)


class TemplateDialog(QDialog):
    """Gallery of the templates; at startup (``startup``), the projects to open as well."""

    def __init__(
        self,
        *,
        startup: bool = False,
        recent: Sequence[Path] = (),
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Bienvenue dans BDStyler") if startup else tr("Nouveau projet"))
        self._choice: StartChoice | None = None
        self._templates = {template.key: template for template in templates()}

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
        ratio = self.devicePixelRatioF()
        for template in self._templates.values():
            icon = QIcon(template_preview(template, template.build(), ratio))
            item = QListWidgetItem(icon, template.name)
            item.setData(_KEY, template.key)
            item.setToolTip(template.description)
            self.gallery.addItem(item)
        self.gallery.currentItemChanged.connect(self._show_details)
        self.gallery.itemDoubleClicked.connect(self._choose_item)

        self.details_panel = TemplateDetails()
        self.details_panel.variantChosen.connect(self._choose_template)
        self.details_title = self.details_panel.title
        bold = self.details_title.font()
        bold.setBold(True)
        self.details_title.setFont(bold)
        self.details = self.details_panel.text
        self.variants = self.details_panel.variants

        templates_box = QVBoxLayout()
        templates_box.addWidget(intro)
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
