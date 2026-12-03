"""Éditeur de chapitres d'un titre : saisie ``HH:MM:SS.mmm``, ajout, suppression, chapitrage
automatique, reprise des chapitres du fichier.

Le widget ne garde aucun état propre : il lit les chapitres du titre dans le document et pousse
chaque modification par :mod:`bdstyler.gui.operations` (une étape d'annulation chacune). Un refus
— doublon, instant au-delà de la vidéo, timecode illisible — s'affiche sous le tableau, sans
boîte modale, et le tableau revient à l'état du modèle.

Les numéros de ligne sont les numéros de chapitre (ordre chronologique). Le disque commence
toujours par un chapitre à 0 s : s'il manque, la compilation l'ajoute (et décale les numéros).
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDoubleSpinBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from bdstyler.core.chapters import format_timecode, parse_timecode
from bdstyler.i18n import format_decimal, tr, trn
from bdstyler.models import Title

from . import operations as ops
from .document import ProjectDocument

_ERROR_STYLE = "color: #d32f2f;"
_TIME_COLUMN, _NAME_COLUMN = 0, 1


class ChapterEditor(QWidget):
    """Tableau des chapitres d'un titre et outils pour les créer."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._doc: ProjectDocument | None = None
        self._title_id: str | None = None
        self._loading = False
        self._busy = False  # vrai pendant une modification venue du tableau lui-même
        self._select_after: int | None = None

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels([tr("Début"), tr("Nom")])
        header = self.table.horizontalHeader()
        # Largeur fixe calculée sur le format : un timecode n'est jamais tronqué.
        header.setSectionResizeMode(_TIME_COLUMN, QHeaderView.ResizeMode.Fixed)
        timecode_width = QFontMetrics(self.table.font()).horizontalAdvance("00:00:00.000")
        self.table.setColumnWidth(_TIME_COLUMN, timecode_width + 28)
        header.setStretchLastSection(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setMinimumHeight(140)
        self.table.itemChanged.connect(self._on_item_changed)
        self.table.itemSelectionChanged.connect(self._update_buttons)

        self.time_input = QLineEdit()
        self.time_input.setPlaceholderText(tr("HH:MM:SS.mmm (vide : après le dernier)"))
        self.time_input.returnPressed.connect(self._add)
        self.add_button = QPushButton(tr("Ajouter"))
        self.add_button.clicked.connect(self._add)
        self.remove_button = QPushButton(tr("Supprimer"))
        self.remove_button.clicked.connect(self._remove)

        self.interval_input = QDoubleSpinBox()
        self.interval_input.setRange(0.5, 240.0)
        self.interval_input.setDecimals(1)
        self.interval_input.setSingleStep(1.0)
        self.interval_input.setValue(5.0)
        self.interval_input.setSuffix(tr(" min"))
        self.auto_button = QPushButton(tr("Chapitrer"))
        self.auto_button.setToolTip(tr("Remplace les chapitres par un toutes les N minutes."))
        self.auto_button.clicked.connect(self._auto)
        self.import_button = QPushButton(tr("Reprendre ceux du fichier"))
        self.import_button.setToolTip(tr("Remplace les chapitres par ceux que contient la vidéo."))
        self.import_button.clicked.connect(self._import)

        self.message_label = QLabel()
        self.message_label.setWordWrap(True)
        self.info_label = QLabel()
        self.info_label.setWordWrap(True)
        self.info_label.setEnabled(False)  # texte grisé : simple information

        add_row = QHBoxLayout()
        add_row.addWidget(self.time_input, 1)
        add_row.addWidget(self.add_button)
        add_row.addWidget(self.remove_button)
        auto_row = QHBoxLayout()
        auto_row.addWidget(QLabel(tr("Toutes les")))
        auto_row.addWidget(self.interval_input)
        auto_row.addWidget(self.auto_button, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.table)
        layout.addLayout(add_row)
        layout.addLayout(auto_row)
        layout.addWidget(self.import_button)
        layout.addWidget(self.message_label)
        layout.addWidget(self.info_label)
        self.refresh()

    # ----------------------------------------------------------------- contexte
    def set_context(self, doc: ProjectDocument | None, title_id: str | None) -> None:
        self._doc, self._title_id = doc, title_id
        self._show("")
        self.refresh()

    def _title(self) -> Title | None:
        if self._doc is None or self._title_id is None:
            return None
        return self._doc.project.get_title(self._title_id)

    def refresh(self) -> None:
        """Relit les chapitres du modèle (après une modification, une annulation…)."""
        if self._busy or not isValid(self.table):
            return  # pendant une édition du tableau : la relecture est différée (voir plus bas)
        title = self._title()
        chapters = sorted(title.chapters, key=lambda c: c.time_ms) if title is not None else []
        self._loading = True
        try:
            self.table.setRowCount(len(chapters))
            for row, chapter in enumerate(chapters):
                time_item = QTableWidgetItem(format_timecode(chapter.time_ms))
                time_item.setTextAlignment(
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                )
                self.table.setItem(row, _TIME_COLUMN, time_item)
                self.table.setItem(row, _NAME_COLUMN, QTableWidgetItem(chapter.name))
            if self._select_after is not None and 0 <= self._select_after < len(chapters):
                self.table.selectRow(self._select_after)
            self._select_after = None
        finally:
            self._loading = False
        enabled = title is not None
        for widget in (self.table, self.time_input, self.add_button, self.interval_input):
            widget.setEnabled(enabled)
        duration = title.duration_ms if title is not None else None
        self.auto_button.setEnabled(bool(duration))
        self.auto_button.setToolTip(
            tr("Remplace les chapitres par un toutes les N minutes.")
            if duration
            else tr("Durée inconnue : analysez d'abord la vidéo.")
        )
        has_source_chapters = bool(title is not None and title.media and title.media.chapters)
        self.import_button.setEnabled(has_source_chapters)
        self.info_label.setText(self._info(title, len(chapters)))
        self._update_buttons()

    @staticmethod
    def _info(title: Title | None, count: int) -> str:
        if title is None:
            return ""
        parts = [trn("{count} chapitre", "{count} chapitres", count).format(count=count)]
        if title.duration_ms:
            parts.append(
                tr("durée de la vidéo : {timecode}").format(
                    timecode=format_timecode(title.duration_ms)
                )
            )
        text = " — ".join(parts) + "."
        times = [chapter.time_ms for chapter in title.chapters]
        if times and min(times) > 0:
            text += " " + tr(
                "Un chapitre à 00:00:00.000 sera ajouté à la compilation (le disque l'exige)."
            )
        return text

    def _update_buttons(self) -> None:
        self.remove_button.setEnabled(bool(self._selected_rows()) and self._title() is not None)

    def _selected_rows(self) -> list[int]:
        return sorted({index.row() for index in self.table.selectedIndexes()})

    # ----------------------------------------------------------------- messages
    def _show(self, text: str, *, error: bool = False) -> None:
        self.message_label.setText(text)
        self.message_label.setStyleSheet(_ERROR_STYLE if error else "")
        self.message_label.setVisible(bool(text))

    # ---------------------------------------------------------------- actions
    def _add(self) -> None:
        if self._doc is None or self._title_id is None:
            return
        text = self.time_input.text().strip()
        try:
            time_ms = parse_timecode(text) if text else None
            index = ops.add_chapter(self._doc, self._title_id, time_ms)
        except ValueError as exc:
            self._show(str(exc), error=True)
            return
        self.time_input.clear()
        self._show("")
        self._select_after = index
        self.refresh()

    def _remove(self) -> None:
        rows = self._selected_rows()
        if self._doc is None or self._title_id is None or not rows:
            return
        ops.delete_chapters(self._doc, self._title_id, rows)
        self._show("")
        self.refresh()

    def _auto(self) -> None:
        if self._doc is None or self._title_id is None:
            return
        try:
            count = ops.auto_chapter_title(self._doc, self._title_id, self.interval_input.value())
        except ValueError as exc:
            self._show(str(exc), error=True)
            return
        minutes = self.interval_input.value()
        interval = format_decimal(minutes, 0 if minutes.is_integer() else 1)
        self._show(
            trn(
                "{count} chapitre créé, un toutes les {interval} min.",
                "{count} chapitres créés, un toutes les {interval} min.",
                count,
            ).format(count=count, interval=interval)
        )
        self.refresh()

    def _import(self) -> None:
        if self._doc is None or self._title_id is None:
            return
        try:
            count = ops.import_source_chapters(self._doc, self._title_id)
        except ValueError as exc:
            self._show(str(exc), error=True)
            return
        self._show(
            trn(
                "{count} chapitre repris du fichier.", "{count} chapitres repris du fichier.", count
            ).format(count=count)
        )
        self.refresh()

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._loading or self._doc is None or self._title_id is None:
            return
        row, column, text = item.row(), item.column(), item.text()
        self._busy = True
        try:
            if column == _TIME_COLUMN:
                position = ops.update_chapter(
                    self._doc, self._title_id, row, time_ms=parse_timecode(text)
                )
            else:
                position = ops.update_chapter(self._doc, self._title_id, row, name=text)
        except ValueError as exc:
            self._show(str(exc), error=True)
            position = row
        else:
            self._show("")
        finally:
            self._busy = False
        self._select_after = position
        # Jamais reconstruire le tableau pendant qu'il émet ``itemChanged`` (l'édition en cours
        # y fait encore référence) : on relit le modèle au prochain tour de boucle.
        QTimer.singleShot(0, self.refresh)
