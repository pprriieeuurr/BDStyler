"""Start dialog: the gallery of templates, and at startup the projects to open again.

Shown when BDStyler starts without a project to open, and by File → New project. Each template
(:mod:`bdstyler.core.templates`) shows its main menu as the screen will show it, its
description and what it holds: video slots to fill, menus. At startup, the recent projects
and "Open a project…" come along, so that the dialog is the way into BDStyler.

The dialog only *chooses*: :class:`StartChoice` says what, and the main window does it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QImage, QPainter, QPixmap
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
    "StartChoice",
    "TemplateDialog",
    "describe_contents",
    "template_preview",
]

#: Size of the previews of the gallery (16:9, like the menus).
PREVIEW_SIZE = QSize(224, 126)
_KEY = Qt.ItemDataRole.UserRole
#: Slots named one by one up to this number; beyond, the first and the last.
_NAMED_SLOTS = 4


@dataclass(frozen=True, slots=True)
class StartChoice:
    """What was chosen: a template to start from, a recent project, or another project."""

    template: str | None = None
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


def template_preview(template: Template, project: Project, ratio: float = 1.0) -> QPixmap:
    """The main menu, reduced; the empty project gets a "+" so as not to look broken.

    Drawn with as many pixels as the screen shows (``ratio``: its device pixel ratio), so that
    the preview stays sharp on a high-density screen.
    """
    size = PREVIEW_SIZE * ratio
    menu = project.main_menu()
    if menu is None:  # every template has one; a blank picture otherwise
        image = QImage(size, QImage.Format.Format_RGB32)
        image.fill(QColor("black"))
    else:
        image = render_menu_preview(menu, size.width())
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
        self._details: dict[str, tuple[str, list[str]]] = {}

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
        for template in templates():
            project = template.build()
            icon = QIcon(template_preview(template, project, ratio))
            item = QListWidgetItem(icon, template.name)
            item.setData(_KEY, template.key)
            item.setToolTip(template.description)
            self.gallery.addItem(item)
            self._details[template.key] = (template.description, describe_contents(project))
        self.gallery.currentItemChanged.connect(self._show_details)
        self.gallery.itemDoubleClicked.connect(self._choose_item)

        self.details_title = QLabel()
        bold = self.details_title.font()
        bold.setBold(True)
        self.details_title.setFont(bold)
        self.details = QLabel()
        self.details.setWordWrap(True)
        self.details.setTextFormat(Qt.TextFormat.PlainText)
        self.details.setMinimumHeight(self.details.fontMetrics().lineSpacing() * 4)
        self.details.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)

        templates_box = QVBoxLayout()
        templates_box.addWidget(intro)
        templates_box.addWidget(self.gallery, 1)
        templates_box.addWidget(self.details_title)
        templates_box.addWidget(self.details)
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
        wanted = QSize(1060 if self.recent_list is not None else 820, 660)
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
        if current is None or key is None:
            self.details_title.clear()
            self.details.clear()
            self.create_button.setEnabled(False)
            return
        description, contents = self._details[key]
        self.details_title.setText(current.text())
        self.details.setText("\n".join([description, *contents]))
        self.create_button.setEnabled(True)

    def _choose_item(self, item: QListWidgetItem) -> None:
        self.gallery.setCurrentItem(item)
        self._choose_template()

    def _choose_template(self, *_args: object) -> None:
        key = self.current_template()
        if self._choice is None and key is not None:
            self._choice = StartChoice(template=key)
            self.accept()

    def _choose_recent(self, item: QListWidgetItem) -> None:
        if self._choice is None:
            self._choice = StartChoice(path=Path(item.data(_KEY)))
            self.accept()

    def _choose_browse(self) -> None:
        if self._choice is None:
            self._choice = StartChoice(browse=True)
            self.accept()
