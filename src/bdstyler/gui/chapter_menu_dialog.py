"""The dialog that asks how the chapter menu of a title is made (since 2.2.0): how many chapter
buttons a page has, which menu its "Retour" button leads to (or none: the pages are then the
disc's menu), whether the buttons show the video, and then where the name of each chapter goes
(it says when there is no room for it there). It only asks; the window generates the pages
(:mod:`bdstyler.gui.chapter_menu_ops`).
"""

from __future__ import annotations

from math import ceil

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from bdstyler.bdmv.bdmvkit_writer import video_menu_estimate
from bdstyler.core.chapter_menus import ChapterMenuOptions, names_stay_inside
from bdstyler.core.chapter_series import is_blank_menu, series_neighbors
from bdstyler.core.pipeline import format_duration
from bdstyler.i18n import format_size, tr, trn
from bdstyler.models import MAX_COLUMNS, MAX_ROWS, Menu, Project, Title, needs_from_start

from .design.dialog import ShellDialog
from .design.style_dialogs import add_footer_box, size_to_content
from .design.widgets import label
from .qt_utils import literal_tooltip
from .screen_fit import FitScrollArea, bounded_height

__all__ = ["PLAYED_BUTTONS", "ChapterMenuDialog", "most_buttons"]

#: The largest number of buttons that a menu was played with on a player (the home menu of the
#: disc B of the qualification, on the LG BD350): a page with more is not known to work.
PLAYED_BUTTONS = 12
#: The widest that the boxes of the grid get (pixels).
_SPIN_WIDTH = 120


def most_buttons(
    items: int, cells: int, *, back: bool = True, before: bool = False, after: bool = False
) -> int:
    """How many buttons the fullest page has, when ``items`` chapter buttons (the start of the
    title counts as one) are laid out in pages of ``cells`` places: the chapters, "Retour" (with
    ``back``), and "Précédent" and "Suivant" where there is a page before and a page after,
    the pages of another title included (``before``, ``after``: there are some).
    """
    pages = max(1, ceil(items / cells))
    return max(
        min(cells, items - (page - 1) * cells)
        + back
        + (page > 1 or before)
        + (page < pages or after)
        for page in range(1, pages + 1)
    )


class ChapterMenuDialog(ShellDialog):
    """The choices for the pages of the chapter menu of ``title``: the grid, the menu that
    "Retour" leads to (or none: the pages are the disc's menu, which is chosen to start with when
    the main menu is a chapter page already), the pictures of the video and, with them, where the
    names go. ``options()`` is what was chosen.
    """

    def __init__(self, project: Project, title: Title, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Générer le menu de chapitres"))
        self.setMinimumWidth(520)
        self._project, self._title_id = project, title.id
        self._items = len(title.chapters) + int(needs_from_start(title))
        self._chapters = len(title.chapters)

        self.columns = QSpinBox()
        self.columns.setRange(1, MAX_COLUMNS)
        self.columns.setValue(ChapterMenuOptions().columns)
        self.rows = QSpinBox()
        self.rows.setRange(1, MAX_ROWS)
        self.rows.setValue(ChapterMenuOptions().rows)
        for spin in (self.columns, self.rows):
            spin.setMaximumWidth(_SPIN_WIDTH)  # a digit or two: not the width of the dialog
        # "Menu principal" first: it is what the pages lead back to by default
        self.back = QComboBox()
        self._back_ids: list[str | None] = []
        if project.menus:  # without one, there is nothing to go back to
            self._back_ids.append(None)
            self.back.addItem(tr("Menu principal"))
            for menu in project.menus:
                self._back_ids.append(menu.id)
                self.back.addItem(menu.name)
        #: The entry for pages that are the disc's menu, the last one.
        self._standalone = len(self._back_ids)
        self._back_ids.append(None)
        self.back.addItem(tr("Aucun : les pages sont le menu du disque"))
        main = project.main_menu()
        if main is not None and main.chapter_pages is not None:
            self.back.setCurrentIndex(self._standalone)
        before, after = series_neighbors(project, title.id)
        self._before, self._after = before is not None, after is not None
        #: The main menu that would stay, led to by nothing, if the pages were the disc's menu.
        self._left = (
            main.name
            if main is not None and main.chapter_pages is None and not is_blank_menu(main)
            else None
        )
        self.back.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.back.setMinimumContentsLength(12)
        self.thumbnails = QCheckBox(tr("Une &image de la vidéo sur chaque bouton (expérimental)"))
        self.thumbnails.setToolTip(
            literal_tooltip(
                tr(
                    "Chaque bouton de chapitre montre l'image de la vidéo au début du chapitre. "
                    "Expérimental : pas encore essayé sur un lecteur."
                )
            )
        )
        #: Where the name of each chapter goes, on buttons that show the video.
        self.labels = QComboBox()
        for text, place in (
            (tr("Dans le bouton"), "inside"),
            (tr("Dessous"), "below"),
            (tr("À droite"), "right"),
            (tr("À gauche"), "left"),
            (tr("Au-dessus"), "above"),
        ):
            self.labels.addItem(text, place)
        self.labels.setToolTip(
            literal_tooltip(
                tr(
                    "Où va le nom de chaque chapitre : dans le bouton, sous l'image, ou sur une "
                    "plaque à part (dessous, à droite, à gauche ou au-dessus de l'image). Sur une "
                    "plaque, les lettres de toutes les pages rapetissent au besoin pour que les "
                    "noms tiennent (à droite ou à gauche, sur plusieurs lignes) ; un nom très long "
                    "reste coupé."
                )
            )
        )
        caption = label(tr("&Texte des boutons :"), role="muted")
        caption.setBuddy(self.labels)
        for widget in (caption, self.labels):
            widget.setEnabled(False)
            self.thumbnails.toggled.connect(widget.setEnabled)
        names = QHBoxLayout()
        names.setSpacing(16)
        names.addWidget(caption)
        names.addWidget(self.labels, 1)
        #: Says that the names stay inside the buttons: no room for them where they are asked.
        self.no_room = self._text(role="dialogWarning")
        self.no_room.setText(
            tr(
                "Avec cette grille et ces boutons, le nom n'a pas la place à cet endroit : il "
                "restera dans le bouton. Essayez moins de colonnes ou de lignes, ou un autre côté."
            )
        )

        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)
        form.addRow(tr("&Colonnes :"), self.columns)
        form.addRow(tr("&Lignes :"), self.rows)
        form.addRow(tr("&Retour mène à :"), self.back)
        for row in range(form.rowCount()):
            item = form.itemAt(row, QFormLayout.ItemRole.LabelRole)
            if item is not None and (name := item.widget()) is not None:
                name.setProperty("role", "muted")

        #: How many pages the grid makes, and how many buttons they hold.
        self.summary = self._text()
        #: Says that a page may have more buttons than a player was tried with.
        self.warning = label(role="dialogWarning")
        self.warning.setWordWrap(True)
        #: Says that the main menu stays and that nothing leads to it any more.
        self.kept_menu = label(role="dialogWarning")
        self.kept_menu.setWordWrap(True)
        #: What is left to do and what is not known: shown whatever is chosen.
        self.notes = self._text(role="subtle")
        self.start_note = self._text(role="subtle")
        self.start_note.setText(
            tr(
                "Le premier chapitre commence après le début de la vidéo : la première page "
                "commence par un bouton « Depuis le début »."
            )
        )
        self.start_note.setVisible(needs_from_start(title))
        #: Says that each page gets the video behind the main menu, and what each takes.
        self.video_note = self._text(role="subtle")
        self._source = main.name if main is not None else ""
        #: How long the clip of a page lasts and the room it may take; ``None``: no video.
        self._page_clip = (
            None
            if main is None
            else video_menu_estimate(
                Menu(background=main.background), avchd=project.disc.disc_type.avchd
            )
        )
        self.video_note.setVisible(self._page_clip is not None)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.accept_button = self.buttons.addButton(
            tr("&Générer"), QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.accept_button.setProperty("variant", "primary")
        cancel = self.buttons.button(QDialogButtonBox.StandardButton.Cancel)
        cancel.setProperty("variant", "secondary")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

        # Everything but the buttons: it scrolls where the screen is too short (screen_fit).
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(12)
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.scroll_area = FitScrollArea(content)
        self.body_layout.addWidget(self.scroll_area)
        layout.addLayout(form)
        layout.addWidget(self.summary)
        layout.addWidget(self.warning)
        layout.addWidget(self.kept_menu)
        layout.addWidget(self.start_note)
        layout.addWidget(self.video_note)
        layout.addWidget(self.thumbnails)
        layout.addLayout(names)
        layout.addWidget(self.no_room)
        layout.addWidget(self.notes)
        layout.addStretch(1)
        add_footer_box(self, self.buttons)
        self.accept_button.setDefault(True)
        cancel.setAutoDefault(False)
        self.columns.valueChanged.connect(self._refresh)
        self.rows.valueChanged.connect(self._refresh)
        self.back.currentIndexChanged.connect(self._refresh)
        self.thumbnails.toggled.connect(self._refresh)
        self.labels.currentIndexChanged.connect(self._refresh)
        self._sized = False
        self._refresh()
        size_to_content(self, scrolled=content)
        self._sized = True

    @staticmethod
    def _text(role: str = "") -> QLabel:
        text = label(role=role)
        text.setWordWrap(True)
        return text

    @staticmethod
    def _notes(standalone: bool) -> str:
        if standalone:
            return tr(
                "La première page, dans l'ordre des titres, devient le menu principal du disque : "
                "aucun bouton n'est à placer. Les pages de plusieurs titres s'enchaînent avec "
                "« Précédent » et « Suivant »."
            )
        return tr(
            "Aucun bouton ne mène encore à ce menu : une fois les pages créées, un bouton "
            "« Aller à un menu » vers la première page reste à placer."
        )

    @property
    def standalone(self) -> bool:
        """Whether the pages are to be the disc's menu, with no "Retour"."""
        return max(0, self.back.currentIndex()) == self._standalone

    @property
    def pages(self) -> int:
        """How many pages the grid makes."""
        return max(1, ceil(self._items / (self.columns.value() * self.rows.value())))

    def options(self) -> ChapterMenuOptions:
        """What was chosen."""
        return ChapterMenuOptions(
            columns=self.columns.value(),
            rows=self.rows.value(),
            back_menu_id=self._back_ids[max(0, self.back.currentIndex())],
            thumbnails=self.thumbnails.isChecked(),
            standalone=self.standalone,
            label_place=self.labels.currentData() if self.thumbnails.isChecked() else "inside",
        )

    def _refresh(self, *_args: object) -> None:
        cells = self.columns.value() * self.rows.value()
        pages = self.pages
        self.summary.setText(
            trn(
                "{chapters} chapitres : {count} page, avec {cells} boutons de chapitre au plus.",
                "{chapters} chapitres : {count} pages, avec {cells} boutons de chapitre au plus "
                "chacune.",
                pages,
            ).format(chapters=self._chapters, count=pages, cells=cells)
        )
        standalone = self.standalone
        buttons = most_buttons(
            self._items,
            cells,
            back=not standalone,
            before=standalone and self._before,
            after=standalone and self._after,
        )
        self.warning.setText(
            tr(
                "Jusqu'à {count} boutons sur une page : le plus grand nombre essayé sur un "
                "lecteur est {played}, au-delà rien n'est garanti."
            ).format(count=buttons, played=PLAYED_BUTTONS)
        )
        self.warning.setVisible(buttons > PLAYED_BUTTONS)
        if self._left is not None:
            self.kept_menu.setText(
                tr(
                    "Le menu principal actuel, « {name} », est conservé, mais plus rien n'y mènera."
                ).format(name=self._left)
            )
        self.kept_menu.setVisible(standalone and self._left is not None)
        if self._page_clip is not None:
            seconds, room = self._page_clip
            self.video_note.setText(
                trn(
                    "La page reprend la vidéo de fond de « {name} » : son clip dure {duration} et "
                    "prend au plus environ {size}.",
                    "Chaque page reprend la vidéo de fond de « {name} » et a son clip de "
                    "{duration} : au plus environ {size} chacune.",
                    pages,
                ).format(
                    name=self._source,
                    duration=format_duration(seconds),
                    size=format_size(room, 1),
                )
            )
        self.notes.setText(self._notes(standalone))
        self.no_room.setVisible(names_stay_inside(self._project, self._title_id, self.options()))
        if self._sized:  # the warning, or a sentence on more lines, asks for room
            self.make_room()
            allowed = bounded_height(self, self.height())
            if allowed < self.height():  # Qt grew it before the area gave way: the area scrolls
                self.resize(self.width(), allowed)
