"""Panel of a title: name, file and analysis, end of playback, video, chapters, tracks.

Like the properties panel, it is never the source of truth: each change goes through an
undoable command, and it reads itself again from the model when the model changes elsewhere
(undo, new analysis…). Refusals (impossible track or language) are shown in the panel,
without a modal dialog.

Audio tracks: only the **checked** ones are burned, in the **order** of the table — track 1
of the disc is the one a player usually starts with, and it is this number that the
buttons' "Choose audio track n" actions target. The "On the disc" column says what becomes
of each track (copied as is, or encoded to AC-3).

Subtitles: same principle (checked, in order, numbers targeted by "Choose subtitles n");
separate **SRT files** are added to them. Text tracks are drawn as PGS images at compile
time, PGS tracks are copied as is. "At startup" chooses the track shown from the start of
the title (none by default).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from bdstyler.bdmv.compliance import describe_audio, describe_subtitle
from bdstyler.bdmv.plan import SubtitleSource, audio_plan_for, subtitle_source_for
from bdstyler.core.chapters import format_timecode
from bdstyler.core.media_import import title_status
from bdstyler.core.tracks import TrackError, disc_numbers
from bdstyler.i18n import tr, tr_noop, trn
from bdstyler.models import (
    Action,
    ActionKind,
    EncodingMode,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
)

from . import operations as ops
from .chapter_editor import ChapterEditor
from .commands import SetFieldCommand
from .descriptions import describe_action
from .document import ProjectDocument
from .properties_panel import ValueCombo

__all__ = ["TitlePanel"]

_ENCODINGS = [  # labels translated when displayed
    (EncodingMode.AUTO, tr_noop("Automatique (convertir si nécessaire)")),
    (EncodingMode.TRANSCODE, tr_noop("Toujours ré-encoder")),
    (EncodingMode.REMUX, tr_noop("Remux (pas encore disponible : ré-encodé)")),
]
_ERROR_STYLE = "color: #d32f2f;"
_CHECK, _TRACK, _LANGUAGE, _DISC = range(4)
_READ_ONLY = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable


def _layout(channels: int) -> str:
    names = {1: tr("mono"), 2: tr("stéréo"), 6: "5.1", 8: "7.1"}
    return names.get(channels) or tr("{count} canaux").format(count=channels)


class TitlePanel(QScrollArea):
    """Properties of the title chosen in the project tree."""

    analyzeRequested = Signal(str)  # identifier of the title to analyze again
    reportRequested = Signal(str)  # identifier of the title whose analysis report to show
    chooseVideoRequested = Signal(str)  # identifier of the title whose video to choose

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setMinimumWidth(310)
        self._doc: ProjectDocument | None = None
        self._title_id: str | None = None
        self._loading = False  # true while the panel reads itself again
        self._busy = False  # true during a change coming from the tracks table
        self._pushing = False  # true while the panel pushes a "simple" command
        self._select_audio_after: int | None = None
        self._select_subtitle_after: int | None = None
        # Extension point: replaced by the tests (no file dialog).
        self.choose_subtitle_files: Callable[[], list[Path]] = self._choose_subtitle_files_box

        host = QWidget()
        outer = QVBoxLayout(host)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.setSpacing(8)
        self.empty_label = QLabel(tr("Sélectionnez un titre dans l'arbre du projet."))
        self.empty_label.setWordWrap(True)
        self.empty_label.setEnabled(False)
        outer.addWidget(self.empty_label)
        self.content = QWidget()
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        outer.addWidget(self.content)
        outer.addStretch(1)
        self.setWidget(host)

        layout.addWidget(self._build_identity())
        layout.addWidget(self._build_playback())
        self.chapters_box = QGroupBox(tr("Chapitres"))
        chapters_layout = QVBoxLayout(self.chapters_box)
        self.chapters = ChapterEditor()
        chapters_layout.addWidget(self.chapters)
        layout.addWidget(self.chapters_box)
        layout.addWidget(self._build_audio())
        layout.addWidget(self._build_subtitles())
        self.refresh()

    # -------------------------------------------------------------- construction
    def _build_identity(self) -> QGroupBox:
        box = QGroupBox(tr("Titre"))
        form = QFormLayout(box)
        self.name_edit = QLineEdit()
        self.name_edit.textEdited.connect(self._on_name_edited)
        self.source_label = QLabel()
        self.source_label.setWordWrap(True)
        self.source_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.video_button = QPushButton(tr("Choisir la vidéo…"))
        self.video_button.clicked.connect(self._request_video)
        self.analyze_button = QPushButton(tr("Analyser à nouveau"))
        self.analyze_button.clicked.connect(self._request_analysis)
        self.report_button = QPushButton(tr("Rapport…"))
        self.report_button.clicked.connect(self._request_report)
        buttons = QHBoxLayout()
        buttons.addWidget(self.analyze_button)
        buttons.addWidget(self.report_button)
        buttons.addStretch(1)
        form.addRow(tr("Nom"), self.name_edit)
        form.addRow(tr("Fichier"), self.source_label)
        form.addRow("", self.video_button)
        form.addRow(tr("Analyse"), self.status_label)
        form.addRow("", buttons)
        return box

    def _build_playback(self) -> QGroupBox:
        box = QGroupBox(tr("Lecture"))
        form = QFormLayout(box)
        self.end_combo = ValueCombo()
        self.end_combo.activated.connect(self._on_end_activated)
        self.encoding_combo = ValueCombo()
        self.encoding_combo.set_options([(mode, tr(text)) for mode, text in _ENCODINGS])
        self.encoding_combo.activated.connect(self._on_encoding_activated)
        form.addRow(tr("À la fin"), self.end_combo)
        form.addRow(tr("Vidéo"), self.encoding_combo)
        return box

    def _build_audio(self) -> QGroupBox:
        box = QGroupBox(tr("Pistes audio"))
        layout = QVBoxLayout(box)
        self.audio_table = QTableWidget(0, 4)
        self.audio_table.setHorizontalHeaderLabels(
            [tr("Gravée"), tr("Piste"), tr("Langue"), tr("Sur le disque")]
        )
        header = self.audio_table.horizontalHeader()
        for column in (_CHECK, _LANGUAGE, _DISC):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(_TRACK, QHeaderView.ResizeMode.Stretch)
        self.audio_table.verticalHeader().setVisible(False)
        self.audio_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.audio_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.audio_table.setMinimumHeight(110)
        self.audio_table.itemChanged.connect(self._on_audio_item_changed)
        self.audio_table.itemSelectionChanged.connect(self._update_audio_buttons)
        self.up_button = QToolButton()
        self.up_button.setText("↑")
        self.up_button.setToolTip(
            tr("Monter la piste (elle prend un numéro plus petit sur le disque)")
        )
        self.up_button.clicked.connect(self._move_up)
        self.down_button = QToolButton()
        self.down_button.setText("↓")
        self.down_button.setToolTip(tr("Descendre la piste"))
        self.down_button.clicked.connect(self._move_down)
        self.audio_message = QLabel()
        self.audio_message.setWordWrap(True)
        hint = QLabel(
            tr(
                "Seules les pistes cochées sont gravées, dans cet ordre : la piste 1 est celle "
                "par laquelle un lecteur commence en général, et c'est ce numéro que visent les "
                "actions « Choisir la piste audio n » des boutons."
            )
        )
        hint.setWordWrap(True)
        hint.setEnabled(False)
        buttons = QHBoxLayout()
        buttons.addWidget(self.up_button)
        buttons.addWidget(self.down_button)
        buttons.addStretch(1)
        layout.addWidget(self.audio_table)
        layout.addLayout(buttons)
        layout.addWidget(self.audio_message)
        layout.addWidget(hint)
        return box

    def _build_subtitles(self) -> QGroupBox:
        box = QGroupBox(tr("Sous-titres"))
        layout = QVBoxLayout(box)
        self.subtitle_table = QTableWidget(0, 4)
        self.subtitle_table.setHorizontalHeaderLabels(
            [tr("Gravée"), tr("Piste"), tr("Langue"), tr("Sur le disque")]
        )
        header = self.subtitle_table.horizontalHeader()
        for column in (_CHECK, _LANGUAGE, _DISC):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(_TRACK, QHeaderView.ResizeMode.Stretch)
        self.subtitle_table.verticalHeader().setVisible(False)
        self.subtitle_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.subtitle_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.subtitle_table.setMinimumHeight(110)
        self.subtitle_table.itemChanged.connect(self._on_subtitle_item_changed)
        self.subtitle_table.itemSelectionChanged.connect(self._update_subtitle_buttons)
        self.add_subtitle_button = QPushButton(tr("Ajouter SRT…"))
        self.add_subtitle_button.setToolTip(
            tr("Ajouter des fichiers de sous-titres SRT à ce titre")
        )
        self.add_subtitle_button.clicked.connect(self._add_subtitles)
        self.remove_subtitle_button = QPushButton(tr("Retirer"))
        self.remove_subtitle_button.setToolTip(tr("Retirer le fichier SRT sélectionné"))
        self.remove_subtitle_button.clicked.connect(self._remove_subtitle)
        self.subtitle_up_button = QToolButton()
        self.subtitle_up_button.setText("↑")
        self.subtitle_up_button.setToolTip(tr("Monter la piste (numéro plus petit sur le disque)"))
        self.subtitle_up_button.clicked.connect(self._move_subtitle_up)
        self.subtitle_down_button = QToolButton()
        self.subtitle_down_button.setText("↓")
        self.subtitle_down_button.setToolTip(tr("Descendre la piste"))
        self.subtitle_down_button.clicked.connect(self._move_subtitle_down)
        buttons = QHBoxLayout()
        for widget in (
            self.add_subtitle_button,
            self.remove_subtitle_button,
            self.subtitle_up_button,
            self.subtitle_down_button,
        ):
            buttons.addWidget(widget)
        buttons.addStretch(1)
        self.default_subtitle_combo = ValueCombo()
        self.default_subtitle_combo.setToolTip(
            tr(
                "Piste affichée dès le lancement du titre ; sans elle, le titre démarre sans "
                "sous-titres (le spectateur les active avec sa télécommande ou un bouton de menu)."
            )
        )
        self.default_subtitle_combo.activated.connect(self._on_default_subtitle_activated)
        start_row = QFormLayout()
        start_row.addRow(tr("Au lancement"), self.default_subtitle_combo)
        self.subtitle_message = QLabel()
        self.subtitle_message.setWordWrap(True)
        hint = QLabel(
            tr(
                "Les pistes texte (fichiers SRT, sous-titres texte de la vidéo) sont dessinées en "
                "images à la compilation ; les pistes PGS sont reprises telles quelles. Seules les "
                "pistes cochées sont gravées, dans cet ordre : « Choisir les sous-titres n » vise "
                "ces numéros."
            )
        )
        hint.setWordWrap(True)
        hint.setEnabled(False)
        layout.addWidget(self.subtitle_table)
        layout.addLayout(buttons)
        layout.addLayout(start_row)
        layout.addWidget(self.subtitle_message)
        layout.addWidget(hint)
        return box

    # ----------------------------------------------------------------- context
    def set_context(self, doc: ProjectDocument | None, title_id: str | None) -> None:
        self._doc, self._title_id = doc, title_id
        self._show_audio_message("")
        self._show_subtitle_message("")
        self.chapters.set_context(doc, title_id)
        self.refresh()

    @property
    def title_id(self) -> str | None:
        return self._title_id

    def _title(self) -> Title | None:
        if self._doc is None or self._title_id is None:
            return None
        return self._doc.project.get_title(self._title_id)

    def on_title_changed(self, title_id: str) -> None:
        if title_id == self._title_id and not self._pushing:
            self.refresh()

    def on_title_removed(self, title_id: str) -> None:
        if title_id == self._title_id:
            self.set_context(self._doc, None)

    def on_project_changed(self, *_args: object) -> None:
        """Menus or titles added, renamed, deleted: the possible ends of playback change."""
        if not self._pushing:
            self.refresh()

    # ------------------------------------------------------------------ playback
    def refresh(self) -> None:
        if self._busy or not isValid(self.audio_table):
            return
        title = self._title()
        self.empty_label.setVisible(title is None)
        self.content.setVisible(title is not None)
        if title is None or self._doc is None:
            return
        self._loading = True
        try:
            if self.name_edit.text() != title.name:
                self.name_edit.setText(title.name)
            # The name alone (a long path, without spaces, would widen the whole panel); the full
            # path stays in the tooltip.
            source = title.source_path
            self.source_label.setText(source.name if source else tr("aucun pour l'instant"))
            self.source_label.setToolTip(str(source or ""))
            self.video_button.setText(
                tr("Choisir la vidéo…") if source is None else tr("Remplacer la vidéo…")
            )
            self.video_button.setToolTip(
                tr(
                    "Le titre garde son nom, sa fin de lecture et les boutons qui y mènent ; "
                    "pistes et chapitres suivent la vidéo."
                )
            )
            symbol, status = title_status(title)
            details = f" · {format_timecode(title.duration_ms)}" if title.duration_ms else ""
            self.status_label.setText(f"{symbol} {status}{details}")
            self.analyze_button.setEnabled(source is not None)
            self.report_button.setEnabled(source is not None)
            self._fill_end_actions(title)
            self.encoding_combo.select_value(title.encoding)
            self.chapters_box.setTitle(tr("Chapitres ({count})").format(count=len(title.chapters)))
            self._fill_audio(title)
            self._fill_subtitles(title)
        finally:
            self._loading = False
        self.chapters.refresh()

    def _fill_end_actions(self, title: Title) -> None:
        assert self._doc is not None
        project = self._doc.project
        options: list[tuple[Action, str]] = [
            (Action(kind=ActionKind.JUMP_MENU), tr("Retour au menu principal"))
        ]
        options += [
            (
                Action(kind=ActionKind.JUMP_MENU, menu_id=menu.id),
                tr("Menu « {name} »").format(name=menu.name),
            )
            for menu in project.menus
        ]
        options += [
            (
                Action(kind=ActionKind.JUMP_TITLE, title_id=other.id),
                tr("Lire « {name} »").format(name=other.name),
            )
            for other in project.titles
            if other.id != title.id
        ]
        options.append((Action(kind=ActionKind.NONE), tr("Arrêter la lecture")))
        if all(action != title.end_action for action, _ in options):
            options.append((title.end_action, describe_action(project, title.end_action)))
        self.end_combo.set_options(options)
        self.end_combo.select_value(title.end_action)

    def _fill_audio(self, title: Title) -> None:
        streams = {s.index: s for s in title.media.audio} if title.media is not None else {}
        numbers = disc_numbers(title.audio_tracks)
        self.audio_table.setRowCount(len(title.audio_tracks))
        for row, track in enumerate(title.audio_tracks):
            stream = streams.get(track.stream_index)
            check = QTableWidgetItem()
            check.setFlags(_READ_ONLY | Qt.ItemFlag.ItemIsUserCheckable)
            check.setCheckState(Qt.CheckState.Checked if track.enabled else Qt.CheckState.Unchecked)
            check.setToolTip(
                tr("Graver le flux #{stream_index}").format(stream_index=track.stream_index)
            )
            description = (
                describe_audio(stream, with_language=False)
                if stream is not None
                else track.label or tr("non analysé")
            )
            name = QTableWidgetItem(f"#{track.stream_index} · {description}")
            name.setFlags(_READ_ONLY)
            name.setToolTip(track.label)
            language = QTableWidgetItem(track.language)
            language.setToolTip(tr("Code ISO 639-2 à trois lettres : fre, eng, ger, spa, und…"))
            if track.enabled:
                plan = audio_plan_for(stream, track.language, track.stream_index)
                number = numbers[track.stream_index]
                becomes = tr("copiée") if plan.copy else f"AC-3 {_layout(plan.channels)}"
                disc = QTableWidgetItem(f"{number} · {becomes}")
                if plan.copy:
                    tip = tr("Piste {number} du disque : copiée telle quelle")
                else:
                    tip = tr("Piste {number} du disque : encodée en {becomes}")
                disc.setToolTip(tip.format(number=number, becomes=becomes))
            else:
                disc = QTableWidgetItem("—")
                disc.setToolTip(tr("Non gravée"))
            disc.setFlags(_READ_ONLY)
            for column, item in (
                (_CHECK, check),
                (_TRACK, name),
                (_LANGUAGE, language),
                (_DISC, disc),
            ):
                self.audio_table.setItem(row, column, item)
        for column in (_CHECK, _LANGUAGE, _DISC):  # even if the panel is not displayed yet
            self.audio_table.resizeColumnToContents(column)
        if self._select_audio_after is not None:
            self.audio_table.selectRow(self._select_audio_after)
            self._select_audio_after = None
        if not title.audio_tracks:
            self._show_audio_message(
                tr("Aucune piste audio : analysez la vidéo pour lister ses pistes.")
                if title.media is None
                else tr("Le fichier n'a pas de piste audio : un silence sera ajouté.")
            )
        self._update_audio_buttons()

    def _fill_subtitles(self, title: Title) -> None:
        streams = {s.index: s for s in title.media.subtitles} if title.media is not None else {}
        tracks = title.subtitle_tracks
        self.subtitle_table.setRowCount(len(tracks))
        options: list[tuple[int | None, str]] = [(None, tr("Aucun sous-titre"))]
        number = 0
        for row, track in enumerate(tracks):
            source = subtitle_source_for(track, title.media)
            check = QTableWidgetItem()
            check.setFlags(_READ_ONLY | Qt.ItemFlag.ItemIsUserCheckable)
            check.setCheckState(Qt.CheckState.Checked if track.enabled else Qt.CheckState.Unchecked)
            name = QTableWidgetItem(self._subtitle_name(track, streams))
            name.setFlags(_READ_ONLY)
            name.setToolTip(str(track.path) if track.path is not None else track.label)
            language = QTableWidgetItem(track.language)
            language.setToolTip(tr("Code ISO 639-2 à trois lettres : fre, eng, ger, spa, und…"))
            if not track.enabled:
                disc = QTableWidgetItem("—")
                disc.setToolTip(tr("Non gravée"))
            elif source is None:
                disc = QTableWidgetItem(tr("ignorée"))
                disc.setToolTip(
                    tr(
                        "Ce format n'est pas encore gravé (images DVD/DVB, fichier autre que SRT, "
                        "piste inconnue ou PGS d'une autre taille d'image)."
                    )
                )
            else:
                number += 1
                becomes = tr("copiée") if source is SubtitleSource.PGS else tr("rendue")
                disc = QTableWidgetItem(f"{number} · {becomes}")
                if source is SubtitleSource.PGS:
                    tip = tr("Piste {number} du disque : flux PGS repris tel quel")
                else:
                    tip = tr(
                        "Piste {number} du disque : texte dessiné en images PGS à la compilation"
                    )
                disc.setToolTip(tip.format(number=number))
                label = tr("Piste {number} ({language})")
                options.append((row, label.format(number=number, language=track.language)))
            disc.setFlags(_READ_ONLY)
            for column, item in (
                (_CHECK, check),
                (_TRACK, name),
                (_LANGUAGE, language),
                (_DISC, disc),
            ):
                self.subtitle_table.setItem(row, column, item)
        for column in (_CHECK, _LANGUAGE, _DISC):
            self.subtitle_table.resizeColumnToContents(column)
        default = next(
            (row for row, track in enumerate(tracks) if track.default and track.enabled), None
        )
        if all(value != default for value, _ in options):
            default = None
        self.default_subtitle_combo.set_options(options)
        self.default_subtitle_combo.select_value(default)
        self.default_subtitle_combo.setEnabled(len(options) > 1)
        if self._select_subtitle_after is not None and tracks:
            self.subtitle_table.selectRow(min(self._select_subtitle_after, len(tracks) - 1))
            self._select_subtitle_after = None
        self._update_subtitle_buttons()

    @staticmethod
    def _subtitle_name(track: SubtitleTrack, streams: Mapping[int, SubtitleStreamInfo]) -> str:
        if track.path is not None:
            name = tr("Fichier · {name}").format(name=track.path.name)
            return name if track.path.is_file() else tr("{name} (introuvable)").format(name=name)
        stream = streams.get(track.stream_index) if track.stream_index is not None else None
        description = (
            describe_subtitle(stream) if stream is not None else track.label or tr("non analysée")
        )
        return f"#{track.stream_index} · {description}"

    # ------------------------------------------------------------- changes
    def _push(self, field: str, value: object, text: str, *, mergeable: bool = False) -> None:
        if self._doc is None or self._title_id is None:
            return
        self._pushing = True
        try:
            self._doc.undo_stack.push(
                SetFieldCommand.for_title(
                    self._doc, self._title_id, field, value, text, mergeable=mergeable
                )
            )
        finally:
            self._pushing = False

    def _on_name_edited(self, text: str) -> None:
        if not self._loading and text.strip():
            self._push("name", text, tr("Renommer le titre"), mergeable=True)

    def _on_end_activated(self, index: int) -> None:
        action = self.end_combo.value_at(index)
        title = self._title()
        if not self._loading and title is not None and action != title.end_action:
            self._push("end_action", action, tr("Fin du titre"))

    def _on_encoding_activated(self, index: int) -> None:
        mode = self.encoding_combo.value_at(index)
        title = self._title()
        if not self._loading and title is not None and mode is not title.encoding:
            self._push("encoding", mode, tr("Traitement de la vidéo"))

    def _request_video(self) -> None:
        if self._title_id is not None:
            self.chooseVideoRequested.emit(self._title_id)

    def _request_analysis(self) -> None:
        if self._title_id is not None:
            self.analyzeRequested.emit(self._title_id)

    def _request_report(self) -> None:
        if self._title_id is not None:
            self.reportRequested.emit(self._title_id)

    # -- audio tracks ------------------------------------------------------------
    def _show_audio_message(self, text: str, *, error: bool = False) -> None:
        self.audio_message.setText(text)
        self.audio_message.setStyleSheet(_ERROR_STYLE if error else "")
        self.audio_message.setVisible(bool(text))

    def _selected_audio_row(self) -> int | None:
        rows = {index.row() for index in self.audio_table.selectedIndexes()}
        return rows.pop() if len(rows) == 1 else None

    def _update_audio_buttons(self) -> None:
        row = self._selected_audio_row()
        count = self.audio_table.rowCount()
        self.up_button.setEnabled(row is not None and row > 0)
        self.down_button.setEnabled(row is not None and row < count - 1)

    def _on_audio_item_changed(self, item: QTableWidgetItem) -> None:
        title = self._title()
        if self._loading or self._doc is None or title is None:
            return
        if item.column() not in (_CHECK, _LANGUAGE) or item.row() >= len(title.audio_tracks):
            return
        stream_index = title.audio_tracks[item.row()].stream_index
        self._busy = True
        try:
            if item.column() == _CHECK:
                enabled = item.checkState() == Qt.CheckState.Checked
                ops.set_audio_track_enabled(self._doc, title.id, stream_index, enabled)
            else:
                ops.set_audio_track_language(self._doc, title.id, stream_index, item.text())
        except ValueError as exc:
            self._show_audio_message(str(exc), error=True)
        else:
            self._show_audio_message("")
        finally:
            self._busy = False
        self._select_audio_after = item.row()
        # Never rebuild the table while it emits ``itemChanged``: deferred refresh.
        QTimer.singleShot(0, self.refresh)

    def _move(self, delta: int) -> None:
        title = self._title()
        row = self._selected_audio_row()
        if self._doc is None or title is None or row is None:
            return
        ops.move_audio_track(self._doc, title.id, title.audio_tracks[row].stream_index, delta)
        self._select_audio_after = max(0, min(len(title.audio_tracks) - 1, row + delta))
        self.refresh()

    def _move_up(self) -> None:
        self._move(-1)

    def _move_down(self) -> None:
        self._move(1)

    # -- subtitles --------------------------------------------------------------
    def _show_subtitle_message(self, text: str, *, error: bool = False) -> None:
        self.subtitle_message.setText(text)
        self.subtitle_message.setStyleSheet(_ERROR_STYLE if error else "")
        self.subtitle_message.setVisible(bool(text))

    def _selected_subtitle_row(self) -> int | None:
        rows = {index.row() for index in self.subtitle_table.selectedIndexes()}
        return rows.pop() if len(rows) == 1 else None

    def _update_subtitle_buttons(self) -> None:
        title = self._title()
        row = self._selected_subtitle_row()
        count = self.subtitle_table.rowCount()
        self.subtitle_up_button.setEnabled(row is not None and row > 0)
        self.subtitle_down_button.setEnabled(row is not None and row < count - 1)
        is_file = (
            title is not None
            and row is not None
            and row < len(title.subtitle_tracks)
            and title.subtitle_tracks[row].is_file
        )
        self.remove_subtitle_button.setEnabled(is_file)

    def _on_subtitle_item_changed(self, item: QTableWidgetItem) -> None:
        title = self._title()
        if self._loading or self._doc is None or title is None:
            return
        if item.column() not in (_CHECK, _LANGUAGE) or item.row() >= len(title.subtitle_tracks):
            return
        self._busy = True
        try:
            if item.column() == _CHECK:
                enabled = item.checkState() == Qt.CheckState.Checked
                ops.set_subtitle_track_enabled(self._doc, title.id, item.row(), enabled)
            else:
                ops.set_subtitle_track_language(self._doc, title.id, item.row(), item.text())
        except ValueError as exc:
            self._show_subtitle_message(str(exc), error=True)
        else:
            self._show_subtitle_message("")
        finally:
            self._busy = False
        self._select_subtitle_after = item.row()
        QTimer.singleShot(0, self.refresh)  # never during ``itemChanged`` (see audio)

    def _add_subtitles(self) -> None:
        title = self._title()
        if self._doc is None or title is None:
            return
        paths = self.choose_subtitle_files()
        if not paths:
            return
        added = ops.add_subtitle_files(self._doc, title.id, paths)
        self._show_subtitle_message(
            trn(
                "{count} fichier de sous-titres ajouté.",
                "{count} fichiers de sous-titres ajoutés.",
                added,
            ).format(count=added)
            if added
            else tr("Déjà dans la liste.")
        )
        self._select_subtitle_after = len(title.subtitle_tracks) - 1 if added else None
        self.refresh()

    def _remove_subtitle(self) -> None:
        title = self._title()
        row = self._selected_subtitle_row()
        if self._doc is None or title is None or row is None:
            return
        try:
            ops.remove_subtitle_file(self._doc, title.id, row)
        except TrackError as exc:
            self._show_subtitle_message(str(exc), error=True)
            return
        self._show_subtitle_message("")
        self._select_subtitle_after = row
        self.refresh()

    def _move_subtitle(self, delta: int) -> None:
        title = self._title()
        row = self._selected_subtitle_row()
        if self._doc is None or title is None or row is None:
            return
        ops.move_subtitle_track(self._doc, title.id, row, delta)
        self._select_subtitle_after = max(0, min(len(title.subtitle_tracks) - 1, row + delta))
        self.refresh()

    def _move_subtitle_up(self) -> None:
        self._move_subtitle(-1)

    def _move_subtitle_down(self) -> None:
        self._move_subtitle(1)

    def _on_default_subtitle_activated(self, index: int) -> None:
        title = self._title()
        if self._loading or self._doc is None or title is None:
            return
        position = self.default_subtitle_combo.value_at(index)
        try:
            ops.set_default_subtitle(self._doc, title.id, position)
        except TrackError as exc:
            self._show_subtitle_message(str(exc), error=True)
        self.refresh()

    def _choose_subtitle_files_box(self) -> list[Path]:
        title = self._title()
        start = str(title.source_path.parent) if title and title.source_path else ""
        chosen, _ = QFileDialog.getOpenFileNames(
            self,
            tr("Ajouter des sous-titres"),
            start,
            tr("Sous-titres SRT (*.srt);;Tous les fichiers (*)"),
        )
        return [Path(name) for name in chosen]
