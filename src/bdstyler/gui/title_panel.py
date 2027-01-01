"""Panel of a title: name, file and analysis (or the photos of a slideshow), whether it starts the
disc, end of playback, video, pop-up menu, chapters, tracks.

Like the properties panel, it is never the source of truth: each change goes through an
undoable command, and it reads itself again from the model when the model changes elsewhere
(undo, new analysis…). Refusals (impossible track or language) are shown in the panel,
without a modal dialog.

The pop-up menu (EXPERIMENTAL) is drawn in the editor, like any menu: the panel says whether the
title has one, and asks the window to make it, open it, make it again or take it away.

A slideshow (EXPERIMENTAL) has its photos in a section of its own
(:mod:`bdstyler.gui.slideshow_editor`); what only a video has — its encoding, its
deinterlacing, its audio tracks, a new analysis — is not shown for it.

Audio tracks: only the **checked** ones are burned, in the **order** of the table — track 1
of the disc is the one a player usually starts with, and it is this number that the
buttons' "Choose audio track n" actions target. The "Disc" column says what becomes
of each track (copied as is, encoded to AC-3, or — EXPERIMENTAL — its original sound kept, as DTS
copied or as LPCM), and the list under the table chooses it for the track selected.

Subtitles: same principle (checked, in order, numbers targeted by "Choose subtitles n");
separate **subtitle files** (SRT, ASS, SSA or WebVTT) are added to them. Text tracks are drawn
as PGS images at compile time, PGS tracks are copied as is. "At startup" chooses the track shown
from the start of the title (none by default). Under the table, the color and the size of the
letters of the track selected, when it is drawn from a text, in place of the disc's.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path

from PySide6.QtCore import QEvent, QModelIndex, Qt, QTimer, Signal
from PySide6.QtGui import QKeyEvent, QResizeEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from bdstyler.bdmv.audio_chain import core_channels, describe_briefly, layout_name, sound_name
from bdstyler.bdmv.compliance import describe_audio, describe_subtitle
from bdstyler.bdmv.plan import (
    FORCEABLE_SOURCES,
    MAX_AUDIO_TRACKS,
    MAX_SUBTITLE_TRACKS,
    AudioDecision,
    SubtitleSource,
    audio_decision,
    subtitle_source_for,
    subtitle_styled,
)
from bdstyler.core.chapters import format_timecode
from bdstyler.core.disc_start import starts_disc
from bdstyler.core.media_import import title_status
from bdstyler.core.slots import is_slot
from bdstyler.core.subtitle_choices import look_summary
from bdstyler.core.tracks import TrackError, disc_numbers
from bdstyler.core.video_choices import DEINTERLACE_OPTIONS, deinterlace_option
from bdstyler.i18n import tr, tr_noop, trn
from bdstyler.models import (
    Action,
    ActionKind,
    AudioMode,
    EncodingMode,
    SubtitleColor,
    SubtitleSize,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
)
from bdstyler.subtitle_files import dialog_patterns

from . import operations as ops
from .audio_mode_box import AudioModeBox
from .chapter_editor import ChapterEditor
from .chapter_menu_entry import chapter_menu_entry
from .commands import SetFieldCommand
from .descriptions import describe_action
from .design.widgets import FocusRing, repolish
from .document import ProjectDocument
from .pending_entry import enter_typed_field, hold_keys, is_plain_key, view_of_editor
from .properties_panel import FormSection, ValueCombo, align_names
from .qt_utils import BreakableLabel, WrappedLabel, literal_tooltip
from .screen_fit import WheelGuard
from .slideshow_editor import SlideshowEditor
from .start_folders import VIDEOS, dialog_start, last_folder, remember_folder
from .subtitle_track_box import SubtitleTrackBox
from .track_table import TrackRow, TrackTable

__all__ = ["TitlePanel"]

_ENCODINGS = [  # labels translated when displayed
    (EncodingMode.AUTO, tr_noop("Automatique (convertir si nécessaire)")),
    (EncodingMode.TRANSCODE, tr_noop("Toujours ré-encoder")),
    (EncodingMode.REMUX, tr_noop("Copier sans ré-encoder (expérimental)")),
]


def _disc_tip(number: int, decision: AudioDecision, normalize: bool = False) -> str:
    """The tooltip of the "Disc" cell of an audio track: what the disc does with it, and,
    when its original sound was asked for and cannot be kept, why it is converted. With
    ``normalize`` (the volume of the disc is set): that an AC-3 that would be copied is encoded
    again, or that a sound that is kept as it is is not touched.
    """
    plan = decision.plan
    core = ""
    if plan.codec == "lpcm":
        tip = tr("Piste {number} du disque : le son d'origine est gardé en {sound} (expérimental)")
    elif plan.codec == "truehd":
        core = layout_name(core_channels(plan.channels))
        tip = tr(
            "Piste {number} du disque : copiée telle quelle en {sound} (expérimental), avec un "
            "cœur AC-3 {core} pour les platines et les amplis qui ne lisent pas le TrueHD"
        )
    elif plan.codec == "ac3" and plan.copy:
        tip = tr("Piste {number} du disque : copiée telle quelle")
    elif plan.copy:
        tip = tr("Piste {number} du disque : copiée telle quelle en {sound} (expérimental)")
    elif decision.reencoded:
        tip = tr(
            "Piste {number} du disque : ce son AC-3 serait copié ; pour en régler le volume, il "
            "est ré-encodé en {sound}, avec une petite perte"
        )
    else:
        tip = tr("Piste {number} du disque : encodée en {sound}")
    tip = tip.format(number=number, sound=sound_name(plan), core=core)
    if normalize and (plan.copy or plan.codec == "lpcm"):
        tip += " — " + tr(
            "gardée telle quelle, elle n'est pas touchée par la normalisation du volume"
        )
    if decision.reason:
        tip += " — " + tr("le son d'origine ne peut pas être gardé : {reason}").format(
            reason=decision.reason
        )
    return tip


def _subtitle_fate(source: SubtitleSource, number: int) -> tuple[str, str]:
    """What the "Disc" cell of a subtitle track that is burned says (after its number),
    and its tooltip: the track is copied, converted from pictures (EXPERIMENTAL), or drawn from
    a text.
    """
    if source is SubtitleSource.PGS:
        tip = tr("Piste {number} du disque : flux PGS repris tel quel")
        return tr("copiée"), tip.format(number=number)
    if source is SubtitleSource.BITMAP:
        tip = tr(
            "Piste {number} du disque : images DVD ou DVB converties en PGS à la compilation. "
            "EXPÉRIMENTAL : jamais essayé sur une platine (images agrandies, plusieurs couleurs "
            "par image)."
        )
        return tr("convertie"), tip.format(number=number)
    tip = tr("Piste {number} du disque : texte dessiné en images PGS à la compilation")
    return tr("rendue"), tip.format(number=number)


def _name_tip(name: str, label: str) -> str:
    """The tooltip of a track's ``name``, which a row cuts after three lines: the whole of it, then
    the track's own title, ``label``, if it has one that the name does not show.
    """
    return name if label in name else f"{name}\n{label}"


class _Hint(WrappedLabel):
    """A quiet explanation under a list of tracks, which keeps all its lines: when the settings
    above it changed, the form of its section gave it the height of a wider text, and cut it."""

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.setMinimumHeight(self.heightForWidth(self.width()))


def _hint(text: str, more: str = "") -> QLabel:
    """A quiet explanation under a list of tracks; ``more``, which need not stay in sight, is its
    tooltip."""
    label = _Hint(text)
    label.setProperty("role", "subtle")
    label.setToolTip(more)
    return label


class TitlePanel(QScrollArea):
    """Properties of the title chosen in the panel on the left."""

    analyzeRequested = Signal(str)  # identifier of the title to analyze again
    reportRequested = Signal(str)  # identifier of the title whose analysis report to show
    chooseVideoRequested = Signal(str)  # identifier of the title whose video to choose
    choosePhotosRequested = Signal(str)  # … of a title without a video, to fill with photos
    popupRequested = Signal(str)  # … whose pop-up menu to open, made first if there is none
    popupAgainRequested = Signal(str)  # … whose pop-up menu to make again
    popupRemovalRequested = Signal(str)  # … whose pop-up menu to take away
    #: The chapter menu of the title is to be generated, or updated when it has pages.
    chapterMenuRequested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        FocusRing(self)  # a panel that scrolls is a stop of the keyboard of its own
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
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.empty_label = QLabel(tr("Sélectionnez un titre dans le volet de gauche."))
        self.empty_label.setWordWrap(True)
        self.empty_label.setProperty("role", "muted")
        self.empty_label.setContentsMargins(16, 16, 16, 16)
        outer.addWidget(self.empty_label)
        self.content = QWidget()
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        outer.addWidget(self.content)
        outer.addStretch(1)
        self.setWidget(host)

        layout.addWidget(self._build_identity())
        layout.addWidget(self._build_slideshow())
        layout.addWidget(self._build_playback())
        layout.addWidget(self._build_popup())
        chapters = FormSection(tr("Chapitres"))
        self.chapters_box = chapters.box  # its title counts the chapters
        self.chapters = ChapterEditor()
        chapters.form.addRow(self.chapters)
        self.chapter_menu_button = QPushButton(tr("Générer le menu de chapitres…"))
        self.chapter_menu_button.clicked.connect(self._request_chapter_menu)
        chapters.form.addRow(self.chapter_menu_button)
        layout.addWidget(chapters)
        layout.addWidget(self._build_audio())
        subtitles = self._build_subtitles()
        subtitles.rule.hide()  # the last one of the panel
        layout.addWidget(subtitles)
        self._align_names()
        self._wheel = WheelGuard(self, always=True)  # the wheel changes what has the focus
        self._wheel.protect(host)
        self.refresh()

    # --------------------------------------------------------------------- keys
    def event(self, event: QEvent) -> bool:
        """The plain keys and Delete of the panel are no shortcuts of the window: they would
        change the menu behind it (Delete removes an element, T and B add a text or a button).
        A field takes its own before they get here; the function keys and the shortcuts with
        Ctrl, Alt or Meta go on to the window.
        """
        if (
            event.type() == QEvent.Type.ShortcutOverride
            and isinstance(event, QKeyEvent)
            and is_plain_key(event)
        ):
            event.accept()
            return True
        return super().event(event)

    # -------------------------------------------------------------- construction
    def _build_identity(self) -> FormSection:
        section = FormSection(tr("Titre"))
        form = section.form
        self.name_edit = QLineEdit()
        self.name_edit.textEdited.connect(self._on_name_edited)
        self.source_label = BreakableLabel()
        self.source_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.video_button = QPushButton(tr("Choisir la vidéo…"))
        self.video_button.clicked.connect(self._request_video)
        self.photos_button = QPushButton(tr("Choisir des photos…"))
        self.photos_button.setToolTip(
            tr(
                "Le titre devient un diaporama de ces photos (expérimental) ; il garde son nom, "
                "sa fin de lecture et les boutons qui y mènent."
            )
        )
        self.photos_button.clicked.connect(self._request_photos)
        self.analyze_button = QPushButton(tr("Analyser à nouveau"))
        self.analyze_button.clicked.connect(self._request_analysis)
        self.report_button = QPushButton(tr("Rapport…"))
        self.report_button.clicked.connect(self._request_report)
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addWidget(self.analyze_button)
        buttons.addWidget(self.report_button)
        buttons.addStretch(1)
        form.addRow(tr("Nom"), self.name_edit)
        form.addRow(tr("Fichier"), self.source_label)
        form.addRow(self.video_button)
        form.addRow(self.photos_button)
        form.addRow(tr("Analyse"), self.status_label)
        form.addRow(buttons)
        self._identity_form, self._analysis_buttons = form, buttons
        return section

    def _build_slideshow(self) -> FormSection:
        section = FormSection(tr("Photos"))
        self.slideshow = SlideshowEditor()
        section.form.addRow(self.slideshow)
        section.form.addRow(
            _hint(
                tr("Expérimental : jamais essayé sur une platine."),
                tr(
                    "Chaque photo a son chapitre : la télécommande passe de l'une à l'autre avec "
                    "les touches Suivant et Précédent."
                ),
            )
        )
        self.slideshow_section = section
        section.hide()  # shown for a slideshow only
        return section

    def _show_photos_section(self, slideshow: bool) -> None:
        """A slideshow shows its photos in place of the audio tracks, which the music replaces."""
        if slideshow != self.slideshow_section.isHidden():
            return
        self.audio_section.setVisible(not slideshow)
        self.slideshow_section.setVisible(slideshow)
        self._align_names()

    def _align_names(self) -> None:
        """One width for the names of the rows of the sections shown: some names of the photos
        are long in some languages, and would widen those of a video.
        """
        shown = (s for s in self.content.findChildren(FormSection) if not s.isHidden())
        align_names(*shown)

    def _build_playback(self) -> FormSection:
        section = FormSection(tr("Lecture"))
        form = section.form
        self._playback_form = form
        self.start_check = QCheckBox(tr("Lire au démarrage du disque"))
        self.start_check.setToolTip(
            tr(
                "Le disque démarre par ce titre, avant tout menu ; ensuite, il suit « À la fin » "
                "(par défaut, le menu principal). Un seul titre à la fois ; décoché, le disque "
                "démarre sur le menu principal."
            )
        )
        self.start_check.clicked.connect(self._on_start_clicked)
        self.end_combo = ValueCombo()
        self.end_combo.activated.connect(self._on_end_activated)
        self.encoding_combo = ValueCombo()
        self.encoding_combo.set_options([(mode, tr(text)) for mode, text in _ENCODINGS])
        self.encoding_combo.activated.connect(self._on_encoding_activated)
        self.unchecked_check = QCheckBox(tr("Forcer la copie (à vos risques)"))
        self.unchecked_check.setToolTip(
            tr(
                "Copie la vidéo même si elle échoue aux contrôles : une platine peut la refuser. "
                "Codec, taille, balayage et cadence doivent rester ceux du disque, sauf, hors de "
                "la norme, pour une vidéo 1920×1080 progressive à 25 ou 29.97 i/s (sur un disque "
                "1080 de même cadence, qui la déclare en 1080p) ou à 50 ou 59.94 i/s (sur un "
                "disque Blu-ray 1080)."
            )
        )
        self.unchecked_check.clicked.connect(self._on_unchecked_clicked)
        self.deinterlace_combo = ValueCombo()
        self.deinterlace_combo.set_options(
            [(option.value, option.name) for option in DEINTERLACE_OPTIONS]
        )
        for index, option in enumerate(DEINTERLACE_OPTIONS):  # as the lists of the Compile dialog
            self.deinterlace_combo.setItemData(index, option.tooltip, Qt.ItemDataRole.ToolTipRole)
        self.deinterlace_combo.activated.connect(self._on_deinterlace_activated)
        form.addRow(self.start_check)
        form.addRow(tr("À la fin"), self.end_combo)
        form.addRow(tr("Vidéo"), self.encoding_combo)
        form.addRow(self.unchecked_check)
        form.addRow(tr("Désentrelacement"), self.deinterlace_combo)
        # The name of each row stands above its list: beside it, "Désentrelacement" would widen
        # the group (measured: up to 73 px, by language and font) in a panel that has no room.
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        return section

    def _build_popup(self) -> FormSection:
        section = FormSection(tr("Menu pop-up"))
        form = section.form
        self._popup_form = form
        self.popup_label = QLabel()
        self.popup_label.setWordWrap(True)
        self.popup_button = QPushButton()  # makes the menu, or opens the one there is
        self.popup_button.clicked.connect(self._request_popup)
        self.popup_again_button = QPushButton(tr("Refaire le menu pop-up"))
        self.popup_again_button.setToolTip(
            tr(
                "Fait de nouveau le menu standard, à partir des pistes et des chapitres que le "
                "titre a maintenant. Ce qui a été changé à la main est perdu ; « Annuler » le "
                "fait revenir."
            )
        )
        self.popup_again_button.clicked.connect(self._request_popup_again)
        self.popup_remove_button = QPushButton(tr("Retirer le menu pop-up"))
        self.popup_remove_button.clicked.connect(self._request_popup_removal)
        form.addRow(self.popup_label)
        form.addRow(self.popup_button)
        form.addRow(self.popup_again_button)
        form.addRow(self.popup_remove_button)
        form.addRow(
            _hint(
                tr("Expérimental : essayé sur très peu de platines."),
                tr(
                    "Le film continue pendant que le menu est affiché, et chaque bouton referme "
                    "le menu."
                ),
            )
        )
        return section

    def _build_audio(self) -> FormSection:
        section = self.audio_section = FormSection(tr("Pistes audio"))
        form = section.form
        self.audio_tracks = TrackTable()
        self.audio_tracks.table.setAccessibleName(tr("Pistes audio"))
        self.audio_tracks.burnToggled.connect(self._on_audio_burn_toggled)
        self.audio_tracks.languageEdited.connect(self._on_audio_language_edited)
        self.audio_tracks.moveRequested.connect(self._move_audio)
        self.audio_tracks.selectionChanged.connect(self._show_audio_mode)
        form.addRow(self.audio_tracks)
        self.audio_mode_box = AudioModeBox()
        self.audio_mode_box.chosen.connect(self._on_audio_mode_chosen)
        form.addRow(self.audio_mode_box)
        form.addRow(
            _hint(
                tr("Seules les pistes cochées sont gravées, dans cet ordre."),
                tr(
                    "La piste 1 est celle par laquelle un lecteur commence en général, et c'est ce "
                    "numéro que visent les actions « Choisir la piste audio n » des boutons."
                ),
            )
        )
        return section

    def _build_subtitles(self) -> FormSection:
        section = FormSection(tr("Sous-titres"))
        form = section.form
        self._subtitles_form = form
        self.subtitle_tracks = TrackTable()
        self.subtitle_tracks.table.setAccessibleName(tr("Sous-titres"))
        self.subtitle_tracks.burnToggled.connect(self._on_subtitle_burn_toggled)
        self.subtitle_tracks.languageEdited.connect(self._on_subtitle_language_edited)
        self.subtitle_tracks.moveRequested.connect(self._move_subtitle)
        self.subtitle_tracks.selectionChanged.connect(self._update_remove_button)
        self.subtitle_tracks.selectionChanged.connect(self._show_subtitle_look)
        self.add_subtitle_button = QPushButton(tr("Ajouter…"))
        self.add_subtitle_button.setToolTip(
            tr("Ajouter des fichiers de sous-titres (SRT, ASS, SSA ou WebVTT) à ce titre")
        )
        self.add_subtitle_button.clicked.connect(self._add_subtitles)
        self.remove_subtitle_button = QPushButton(tr("Retirer"))
        self.remove_subtitle_button.setToolTip(tr("Retirer le fichier de sous-titres sélectionné"))
        self.remove_subtitle_button.clicked.connect(self._remove_subtitle)
        self.subtitle_tracks.add_buttons(self.add_subtitle_button, self.remove_subtitle_button)
        self.default_subtitle_combo = ValueCombo()
        self.default_subtitle_combo.setToolTip(
            tr(
                "Piste affichée dès le lancement du titre ; sans elle, le titre démarre sans "
                "sous-titres (le spectateur les active avec sa télécommande ou un bouton de menu). "
                "Le choix fait par un bouton de menu passe avant, si le titre a la piste choisie."
            )
        )
        self.default_subtitle_combo.activated.connect(self._on_default_subtitle_activated)
        start_row = QFormLayout()
        start_row.addRow(tr("Au lancement"), self.default_subtitle_combo)
        self.subtitle_tracks.add_row(start_row)
        form.addRow(self.subtitle_tracks)
        self.subtitle_track_box = SubtitleTrackBox()
        self.subtitle_track_box.chosen.connect(self._on_subtitle_look_chosen)
        self.subtitle_track_box.offsetChosen.connect(self._on_subtitle_offset_chosen)
        self.subtitle_track_box.forcedChosen.connect(self._on_subtitle_forced_chosen)
        self.subtitle_track_box.stylesChosen.connect(self._on_subtitle_styles_chosen)
        form.addRow(self.subtitle_track_box)
        form.addRow(
            _hint(
                tr(
                    "Les pistes texte (fichiers SRT, ASS, SSA ou WebVTT, sous-titres texte de la "
                    "vidéo) sont dessinées en images à la compilation ; les pistes PGS sont "
                    "reprises telles quelles ; "
                    "les pistes image (DVD, DVB) sont converties en PGS (expérimental)."
                )
                + " "
                + tr("Seules les pistes cochées sont gravées, dans cet ordre."),
                tr(
                    "« Choisir les sous-titres n » vise ces numéros, et le disque retient le "
                    "numéro d'un titre à l'autre."
                ),
            )
        )
        return section

    # ----------------------------------------------------------------- context
    def set_context(self, doc: ProjectDocument | None, title_id: str | None) -> None:
        with self._keeping_the_keys():  # the chapter editor is emptied before the panel is read
            self._change_context(doc, title_id)

    def _change_context(self, doc: ProjectDocument | None, title_id: str | None) -> None:
        if doc is not None and doc is self._doc and title_id != self._title_id and self._title():
            # Another title comes without the focus having moved (the pop-up menu of another
            # title brought back by a Redo): what is being typed is written to the one shown,
            # unless that write would take away steps still to redo.
            if not doc.undo_stack.redo_remains:
                enter_typed_field(self)
            self._select_audio_after = self._select_subtitle_after = None
        self._doc, self._title_id = doc, title_id
        self.audio_tracks.show_message("")
        self.subtitle_tracks.show_message("")
        self.chapters.set_context(doc, title_id)
        self.slideshow.set_context(doc, title_id)
        self.refresh()

    @property
    def title_id(self) -> str | None:
        return self._title_id

    def _title(self) -> Title | None:
        if self._doc is None or self._title_id is None:
            return None
        return self._doc.project.get_title(self._title_id)

    def on_title_changed(self, title_id: str) -> None:
        if title_id != self._title_id:
            self._refresh_end_actions()  # another title, renamed: its name is among the ends
            return
        if self._pushing:
            # The panel's own change is shown by the control that made it, but the chapter
            # editor's note about a copied video follows the encoding, and its picture the
            # deinterlacing, which this may be. The box of the forced copy is open only while the
            # video is copied, and it is this very list that says so.
            self.chapters.refresh_video_handling()
            title = self._title()
            if title is not None:
                self._show_forced_copy(title)
                self._show_status(title)
        else:
            self.refresh()

    def on_element_changed(self, menu_id: str, _element_id: str) -> None:
        """An element of a menu was added, removed or changed: of the pop-up menu of the title,
        the buttons are counted again, and nothing else is read."""
        title = self._title()
        if title is not None and title.popup is not None and title.popup.id == menu_id:
            self._show_popup(title)

    def on_title_removed(self, title_id: str) -> None:
        if title_id == self._title_id:
            self.set_context(self._doc, None)

    def on_project_changed(self, *_args: object) -> None:
        """Menus or titles added, renamed, deleted: the possible ends of playback change."""
        if not self._pushing:
            self.refresh()

    # ------------------------------------------------------------------ playback
    def refresh(self) -> None:
        if self._busy or not isValid(self.audio_tracks.table):
            return
        with self._keeping_the_keys():
            self._read_again()

    def _read_again(self) -> None:
        title = self._title()
        if title is None and self._control_in_use() is not None:
            self._keep_the_keys()  # before the content, which has the focus, goes
        self.empty_label.setVisible(title is None)
        self.content.setVisible(title is not None)
        if title is None or self._doc is None:
            return
        self._loading = True
        try:
            if self.name_edit.text() != title.name:
                self.name_edit.setText(title.name)
            # The name alone: a path would take many lines; it is in the tooltip.
            source, show, slot = title.source_path, title.slideshow, is_slot(title)
            if show is not None:
                count = len(show.slides)
                said = trn("diaporama de {count} photo", "diaporama de {count} photos", count)
                self.source_label.setText(said.format(count=count))
            else:
                self.source_label.setText(source.name if source else tr("aucun pour l'instant"))
            self.source_label.setToolTip(literal_tooltip(str(source or "")))
            self.video_button.setText(
                tr("Choisir la vidéo…")
                if slot
                else tr("Remplacer par une vidéo…")
                if show is not None
                else tr("Remplacer la vidéo…")
            )
            # the one thing to do with a title that has none: it stands out
            self.video_button.setProperty("variant", "primary" if slot else "")
            repolish(self.video_button)
            self.video_button.setToolTip(
                tr(
                    "Le titre garde son nom, sa fin de lecture et les boutons qui y mènent ; "
                    "pistes et chapitres suivent la vidéo."
                )
            )
            self._show_status(title)
            self._identity_form.setRowVisible(self.photos_button, slot)
            self.analyze_button.setEnabled(source is not None)
            self.report_button.setEnabled(not slot)
            # without a file there is nothing to analyze: the two buttons give their room up
            self._identity_form.setRowVisible(self._analysis_buttons, not slot)
            # a slideshow has no video to analyze (after setRowVisible, which shows both)
            self.analyze_button.setVisible(show is None and not slot)
            self.start_check.setChecked(starts_disc(self._doc.project, title.id))
            self._fill_end_actions(title)
            self.encoding_combo.select_value(title.encoding)
            self.encoding_combo.setEnabled(show is None)  # a slideshow is always encoded
            self._show_forced_copy(title)
            self.deinterlace_combo.select_value(title.deinterlace)
            self.deinterlace_combo.setEnabled(show is None)
            self._show_deinterlace_hint()
            # what only a video has; its audio tracks give way to the music of the photos
            for widget in (self.encoding_combo, self.unchecked_check, self.deinterlace_combo):
                self._playback_form.setRowVisible(widget, show is None)
            self._show_photos_section(show is not None)
            if show is not None:
                said = tr("Photos ({count})").format(count=len(show.slides))
                self.slideshow_section.box.setTitle(said)
            self._show_popup(title)
            self.chapters_box.setTitle(tr("Chapitres ({count})").format(count=len(title.chapters)))
            self._show_chapter_menu_button(title)
            self._fill_audio(title)
            self._fill_subtitles(title)
        finally:
            self._loading = False
        self.chapters.refresh()
        self.slideshow.refresh()

    def _show_status(self, title: Title) -> None:
        """The state of the video, as the list of titles says it: it depends on the encoding and
        on the forced copy, which this panel changes itself, and on the disc.
        """
        assert self._doc is not None  # a title is shown only in the context of its project
        disc = self._doc.project.disc
        symbol, status = title_status(
            title, disc.frame_rate, disc.video_format, disc.disc_type.avchd
        )
        details = f" · {format_timecode(title.duration_ms)}" if title.duration_ms else ""
        self.status_label.setText(f"{symbol} {status}{details}")

    def _show_forced_copy(self, title: Title) -> None:
        """The box of the forced copy follows the title: ticked as the title says, and open to a
        click only while the video is copied (and says so in its tooltip when it is not).
        """
        copied = title.encoding is EncodingMode.REMUX
        self.unchecked_check.setChecked(title.copy_unchecked)
        self.unchecked_check.setEnabled(copied)
        what = tr(
            "Copie la vidéo même si elle échoue aux contrôles : une platine peut la refuser. "
            "Codec, taille, balayage et cadence doivent rester ceux du disque, sauf, hors de la "
            "norme, pour une vidéo 1920×1080 progressive à 25 ou 29.97 i/s (sur un disque 1080 "
            "de même cadence, qui la déclare en 1080p) ou à 50 ou 59.94 i/s (sur un disque "
            "Blu-ray 1080)."
        )
        when = tr("Disponible quand la vidéo est copiée sans ré-encodage.")
        starts = tr(
            "Une vidéo qui commence par une image I qui n'est pas une image IDR (un film coupé au "
            "milieu d'un groupe d'images) en voit la première image devenir une, sans ré-encodage."
        )
        stops = tr("Si la copie est impossible, la compilation s'arrête et dit pourquoi.")
        both = f"{what} {starts} {stops}"
        self.unchecked_check.setToolTip(both if copied else f"{both} {when}")

    def _show_popup(self, title: Title) -> None:
        """Whether the title has a pop-up menu, with how many buttons — those that show: without
        any, the disc does not have the menu —, and what can be done with it."""
        popup = title.popup
        shown = sum(button.visible for button in popup.buttons()) if popup is not None else 0
        if popup is None:
            text = tr("La touche Pop-up de la télécommande ne fait rien pendant ce titre.")
        elif shown:
            text = trn(
                "{count} bouton, que la touche Pop-up de la télécommande affiche sur le film.",
                "{count} boutons, que la touche Pop-up de la télécommande affiche sur le film.",
                shown,
            ).format(count=shown)
        else:
            text = tr("Aucun bouton visible : ce menu ne sera pas sur le disque.")
        self.popup_label.setText(text)
        self.popup_button.setText(
            tr("Créer le menu pop-up") if popup is None else tr("Modifier le menu pop-up")
        )
        self.popup_button.setToolTip(
            tr(
                "Fait un menu standard à partir des pistes et des chapitres du titre : le son, "
                "les sous-titres, les chapitres, le menu principal. Il se modifie ensuite comme "
                "les autres menus."
            )
            if popup is None
            else ""
        )
        for button in (self.popup_again_button, self.popup_remove_button):
            self._popup_form.setRowVisible(button, popup is not None)

    def _refresh_end_actions(self) -> None:
        """The ends of playback alone, read again: the rest of the panel shows the title only,
        and is left as it is (another title changes whenever its analysis ends)."""
        title = self._title()
        if self._busy or self._pushing or title is None or self._doc is None:
            return
        if not isValid(self.end_combo):
            return
        self._loading = True
        try:
            self._fill_end_actions(title)
        finally:
            self._loading = False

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

    def _normalizing(self) -> bool:
        """The volume of the disc is set: an AC-3 that would be copied is encoded again."""
        return self._doc is not None and self._doc.project.disc.normalize_loudness

    def _on_dvd(self) -> bool:
        """The disc is a DVD (AVCHD): a DTS asked to be kept is converted."""
        return self._doc is not None and self._doc.project.disc.disc_type.avchd

    def _fill_audio(self, title: Title) -> None:
        streams = {s.index: s for s in title.media.audio} if title.media is not None else {}
        numbers = disc_numbers(title.audio_tracks)
        rows: list[TrackRow] = []
        for track in title.audio_tracks:
            stream = streams.get(track.stream_index)
            description = (
                describe_audio(stream, with_language=False)
                if stream is not None
                else track.label or tr("non analysé")
            )
            disc = disc_tip = ""
            if track.enabled and numbers[track.stream_index] > MAX_AUDIO_TRACKS:
                disc = tr("ignorée")
                disc_tip = tr("Un titre du disque a au plus {count} pistes audio.").format(
                    count=MAX_AUDIO_TRACKS
                )
            elif track.enabled:
                decision = audio_decision(
                    stream,
                    track.language,
                    track.stream_index,
                    track.audio_mode,
                    normalize=self._normalizing(),
                    avchd=self._on_dvd(),
                )
                number = numbers[track.stream_index]
                disc = f"{number} · {describe_briefly(decision.plan)}"
                disc_tip = _disc_tip(number, decision, self._normalizing())
            burn_tip = tr("Graver le flux #{stream_index}")
            rows.append(
                TrackRow(
                    burned=track.enabled,
                    name=f"#{track.stream_index} · {description}",
                    language=track.language,
                    disc=disc,
                    name_tip=_name_tip(f"#{track.stream_index} · {description}", track.label),
                    disc_tip=disc_tip,
                    burn_tip=burn_tip.format(stream_index=track.stream_index),
                )
            )
        self.audio_tracks.set_rows(
            rows,
            select=self._select_audio_after,
            keys=[
                (self._doc, title.id, title.source_path, track.stream_index)
                for track in title.audio_tracks
            ],
        )
        self._select_audio_after = None
        self._show_audio_mode()
        if not title.audio_tracks:
            self.audio_tracks.show_message(
                tr("Le son d'un diaporama est sa musique ; sans musique, il est silencieux.")
                if title.slideshow is not None
                else tr("Aucune piste audio : analysez la vidéo pour lister ses pistes.")
                if title.media is None
                else tr("Le fichier n'a pas de piste audio : un silence sera ajouté.")
            )

    def _fill_subtitles(self, title: Title) -> None:
        assert self._doc is not None
        frame = self._doc.project.disc.video_format.size  # a PGS track is kept at this size only
        streams = {s.index: s for s in title.media.subtitles} if title.media is not None else {}
        tracks = title.subtitle_tracks
        options: list[tuple[int | None, str]] = [(None, tr("Aucun sous-titre"))]
        rows: list[TrackRow] = []
        number = 0
        for position, track in enumerate(tracks):
            source = subtitle_source_for(track, title.media, frame)
            disc = disc_tip = ""
            if track.enabled and source is None:
                disc = tr("ignorée")
                disc_tip = tr(
                    "Ce format n'est pas gravé (XSUB, fichier de sous-titres inconnu, piste "
                    "inconnue ou PGS d'une autre taille d'image)."
                )
            elif track.enabled and number == MAX_SUBTITLE_TRACKS:
                disc = tr("ignorée")
                disc_tip = tr("Un titre du disque a au plus {count} pistes de sous-titres.").format(
                    count=MAX_SUBTITLE_TRACKS
                )
            elif track.enabled and source is not None:
                number += 1
                becomes, disc_tip = _subtitle_fate(source, number)
                disc = f"{number} · {becomes}"
                # a track with its own pictures, copied or converted: what it holds of a look is
                # not applied
                drawn = source in (SubtitleSource.FILE, SubtitleSource.TEXT)
                keeps = drawn and track.keep_styles and subtitle_styled(track, title.media)
                # the colors of a track that keeps its styles are the file's, not the look's
                look = look_summary(None if keeps else track.color, track.size) if drawn else ""
                if look:  # on a second line: the column must not take the room of the track's name
                    disc += f"\n{look}"
                    disc_tip += "\n" + tr(
                        "Aspect propre à cette piste : {look} (le reste suit le disque)."
                    ).format(look=look)
                if track.offset_ms:  # in the tip only: a longer cell widens its column
                    disc_tip += "\n" + tr(
                        "Décalage de cette piste : {offset:+d} ms (un nombre positif la retarde)."
                    ).format(offset=track.offset_ms)
                if track.forced and source in FORCEABLE_SOURCES:  # a copied track keeps its flags
                    disc_tip += "\n" + tr(
                        "Piste forcée (expérimental) : chaque sous-titre porte l'indicateur "
                        "« forcé » (jamais essayé sur une platine)."
                    )
                if keeps:
                    disc_tip += "\n" + tr(
                        "Styles du fichier gardés (expérimental) : couleurs, alignement, marges "
                        "et positions (jamais essayé sur une platine)."
                    )
                label = tr("Piste {number} ({language})")
                options.append((position, label.format(number=number, language=track.language)))
            name = self._subtitle_name(track, streams)
            rows.append(
                TrackRow(
                    burned=track.enabled,
                    name=name,
                    language=track.language,
                    disc=disc,
                    name_tip=(
                        str(track.path) if track.path is not None else _name_tip(name, track.label)
                    ),
                    disc_tip=disc_tip,
                )
            )
        self.subtitle_tracks.set_rows(
            rows,
            select=self._select_subtitle_after,
            keys=[
                (self._doc, title.id, title.source_path, track.stream_index, track.path)
                for track in tracks
            ],
        )
        self._select_subtitle_after = None
        self._show_subtitle_look()
        default = next(
            (row for row, track in enumerate(tracks) if track.default and track.enabled), None
        )
        if all(value != default for value, _ in options):
            default = None
        self.default_subtitle_combo.set_options(options)
        self.default_subtitle_combo.select_value(default)
        self.default_subtitle_combo.setEnabled(len(options) > 1)
        self._update_remove_button()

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

    def _on_start_clicked(self, checked: bool) -> None:
        if self._loading or self._doc is None or self._title_id is None:
            return
        self._pushing = True  # the box shows the result itself, as for the changes of the title
        try:
            ops.set_disc_start(self._doc, self._title_id, checked)
        finally:
            self._pushing = False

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

    def _on_unchecked_clicked(self, checked: bool) -> None:
        if not self._loading and self._title() is not None:
            self._push("copy_unchecked", checked, tr("Traitement de la vidéo"))

    def _on_deinterlace_activated(self, index: int) -> None:
        choice = self.deinterlace_combo.value_at(index)
        title = self._title()
        if not self._loading and title is not None and choice is not title.deinterlace:
            self._push("deinterlace", choice, tr("Désentrelacement"))
        self._show_deinterlace_hint()

    def _show_deinterlace_hint(self) -> None:
        """The closed list says what the choice made does, as the open list does for each."""
        choice = self.deinterlace_combo.value_at(self.deinterlace_combo.currentIndex())
        self.deinterlace_combo.setToolTip(
            "" if choice is None else deinterlace_option(choice).tooltip
        )

    def _request_video(self) -> None:
        if self._title_id is not None:
            self.chooseVideoRequested.emit(self._title_id)

    def _request_photos(self) -> None:
        if self._title_id is not None:
            self.choosePhotosRequested.emit(self._title_id)

    def _request_analysis(self) -> None:
        if self._title_id is not None:
            self.analyzeRequested.emit(self._title_id)

    def _request_report(self) -> None:
        if self._title_id is not None:
            self.reportRequested.emit(self._title_id)

    def _request_popup(self) -> None:
        if self._title_id is not None:
            self.popupRequested.emit(self._title_id)

    def _request_popup_again(self) -> None:
        if self._title_id is not None:
            self.popupAgainRequested.emit(self._title_id)

    def _request_popup_removal(self) -> None:
        if self._title_id is not None:
            self.popupRemovalRequested.emit(self._title_id)

    def _request_chapter_menu(self) -> None:
        if self._title_id is not None:
            self.chapterMenuRequested.emit(self._title_id)

    def on_menu_edited(self, menu_id: str, *_args: object) -> None:
        """An element or a setting of a menu changed: if that menu is a page of the chapter menu
        of the title, the button says again whether the pages are up to date.
        """
        title = self._title()
        menu = self._doc.project.get_menu(menu_id) if self._doc is not None else None
        if title is not None and menu is not None and menu.chapter_pages is not None:
            self._show_chapter_menu_button(title)

    def _show_chapter_menu_button(self, title: Title) -> None:
        """The button of the chapter menu says what it does for this title, and why not when it
        cannot (the same as the command of the window and the right click on the title).
        """
        assert self._doc is not None  # a title is shown only in the context of its project
        entry = chapter_menu_entry(self._doc.project, title.id)
        if entry is not None:
            self.chapter_menu_button.setText(entry.text)
            self.chapter_menu_button.setEnabled(entry.enabled)
            self.chapter_menu_button.setToolTip(literal_tooltip(entry.tip))

    # -- audio tracks ------------------------------------------------------------
    def _on_audio_burn_toggled(self, row: int, burned: bool) -> None:
        self._edit_audio(row, burned=burned)

    def _on_audio_language_edited(self, row: int, language: str) -> None:
        self._edit_audio(row, language=language)

    def _on_audio_mode_chosen(self, mode: AudioMode) -> None:
        row = self.audio_tracks.selected_row()
        if row is not None:
            self._edit_audio(row, audio_mode=mode)

    def _show_audio_mode(self) -> None:
        """Shows, under the table, the sound chosen for the audio track selected: its list is
        disabled when no track is selected or the track is not burned, and says why the original
        sound cannot be kept when it was asked for and cannot.
        """
        title = self._title()
        row = self.audio_tracks.selected_row()
        if title is None or row is None or row >= len(title.audio_tracks):
            self.audio_mode_box.show_track(None)
            return
        track = title.audio_tracks[row]
        number = disc_numbers(title.audio_tracks).get(track.stream_index, 0)
        if not track.enabled or number > MAX_AUDIO_TRACKS:  # not burned: nothing to choose
            self.audio_mode_box.show_track(None)
            return
        streams = title.media.audio if title.media is not None else []
        stream = next((s for s in streams if s.index == track.stream_index), None)
        decision = audio_decision(
            stream,
            track.language,
            track.stream_index,
            track.audio_mode,
            normalize=self._normalizing(),
            avchd=self._on_dvd(),
        )
        refusal = ""
        if decision.reason:
            refusal = tr(
                "Le son d'origine ne peut pas être gardé ({reason}) : la piste sera convertie "
                "en {sound}."
            ).format(reason=decision.reason, sound=sound_name(decision.plan))
        self.audio_mode_box.show_track(track.audio_mode, refusal)

    def _edit_audio(
        self,
        row: int,
        *,
        burned: bool | None = None,
        language: str = "",
        audio_mode: AudioMode | None = None,
    ) -> None:
        """Burns the track of the row ``row`` or not (``burned``), changes what the disc does
        with its sound (``audio_mode``), or else changes its language.
        """
        title = self._title()
        if self._loading or self._doc is None or title is None or row >= len(title.audio_tracks):
            return
        stream_index = title.audio_tracks[row].stream_index
        self._busy = True
        try:
            if burned is not None:
                ops.set_audio_track_enabled(self._doc, title.id, stream_index, burned)
            elif audio_mode is not None:
                ops.set_audio_track_mode(self._doc, title.id, stream_index, audio_mode)
            else:
                ops.set_audio_track_language(self._doc, title.id, stream_index, language)
        except ValueError as exc:
            self.audio_tracks.show_message(str(exc), error=True)
        else:
            self.audio_tracks.show_message("")
        finally:
            self._busy = False
        # A language is entered by leaving its cell, for another row maybe: the selection stays
        # where the user put it (it goes with its track). Else the row changed is selected.
        if burned is not None or audio_mode is not None:
            self._select_audio_after = row
        if audio_mode is None:
            # Never rebuild the table while it emits ``itemChanged``: deferred refresh.
            QTimer.singleShot(0, self.refresh)
        else:  # the list of the sound is not the table: the same, at once
            self.refresh()

    def _move_audio(self, row: int, delta: int) -> None:
        title = self._title()
        if self._doc is None or title is None or row >= len(title.audio_tracks):
            return
        ops.move_audio_track(self._doc, title.id, title.audio_tracks[row].stream_index, delta)
        self._select_audio_after = max(0, min(len(title.audio_tracks) - 1, row + delta))
        self.refresh()

    # -- subtitles --------------------------------------------------------------
    def _update_remove_button(self) -> None:
        title = self._title()
        row = self.subtitle_tracks.selected_row()
        is_file = (
            title is not None
            and row is not None
            and row < len(title.subtitle_tracks)
            and title.subtitle_tracks[row].is_file
        )
        self.remove_subtitle_button.setEnabled(is_file)

    def _on_subtitle_burn_toggled(self, row: int, burned: bool) -> None:
        self._edit_subtitle(row, burned=burned)

    def _on_subtitle_language_edited(self, row: int, language: str) -> None:
        self._edit_subtitle(row, language=language)

    def _on_subtitle_look_chosen(
        self, color: SubtitleColor | None, size: SubtitleSize | None
    ) -> None:
        row = self.subtitle_tracks.selected_row()
        if row is not None:
            self._edit_subtitle(row, look=(color, size))

    def _on_subtitle_offset_chosen(self, offset_ms: int) -> None:
        row = self.subtitle_tracks.selected_row()
        if row is not None:
            self._edit_subtitle(row, offset=offset_ms)

    def _on_subtitle_forced_chosen(self, forced: bool) -> None:
        row = self.subtitle_tracks.selected_row()
        if row is not None:
            self._edit_subtitle(row, forced=forced)

    def _on_subtitle_styles_chosen(self, keep_styles: bool) -> None:
        row = self.subtitle_tracks.selected_row()
        if row is not None:
            self._edit_subtitle(row, styles=keep_styles)

    def _show_subtitle_look(self) -> None:
        """Shows, under the table, the color, the size, the offset, the forced flag and the styles
        of the subtitle track selected. The lists are disabled when no track is selected, when the
        track is not burned, and when it has its own pictures, copied from the video or converted
        from a DVD or a DVB recording (they say so: it keeps the pictures it has); the offset, for
        every track that is on the disc, a copied one included; the forced flag, for every track
        that is on the disc but a copied one, which keeps the flags it has (it says so); the
        styles, for an ASS or SSA track that is on the disc: its colors come from the file then,
        so the list of colors is disabled (it says so). A control of this box that had the focus
        and that an Undo or a Redo takes away with its track (gone, or no longer on the disc)
        leaves the keys with the list of tracks; so does one other than the offset when another
        track comes to be shown (the offset stays: typing replaces that of the new track). A
        control of the look alone taken away (the colors come from the file again) leaves them
        with the panel, the track still selected.
        """
        box = self.subtitle_track_box
        focused = self.window().focusWidget()
        in_use = focused if focused is not None and box.isAncestorOf(focused) else None
        track = box.track_key
        self._show_subtitle_look_of_the_track()
        if in_use is not None:
            taken = not (in_use.isEnabled() and in_use.isVisibleTo(self))
            another = box.track_key != track and in_use is not box.offset_spin
            # A track on the disc keeps its offset: with it, only a control of its look was taken
            if another or (taken and not box.offset_spin.isEnabled()):
                self._keep_the_keys_with_the_subtitle_tracks()
            elif taken:
                self._keep_the_keys()
        # The box has gained or lost sentences, which wrap: the form measures its rows again at
        # the width of the panel (it kept the height that the paragraph under the box needed
        # before, and cut its last lines).
        self._subtitles_form.invalidate()

    def _control_in_use(self) -> QWidget | None:
        """The control of the panel that has the keys, ``None``: none. A cell being typed in counts
        as its table, which opens it again once filled.
        """
        focused = self.window().focusWidget()
        if focused is None or not self.content.isAncestorOf(focused):
            return None
        view = view_of_editor(focused)
        return view if view is not None else focused

    @contextmanager
    def _keeping_the_keys(self) -> Iterator[None]:
        """Keeps the keys in the panel when what is done inside takes away the control that had
        them (an Undo, a Redo, the action of the button itself): disabled or hidden, it passes
        them to another control or to the menu, and Delete pressed there removes an element of the
        menu. The settings of a subtitle track say where theirs go (:meth:`_show_subtitle_look`).
        """
        control = self._control_in_use()
        yield
        if control is None:
            return
        focused = self.window().focusWidget()
        taken = not (control.isEnabled() and control.isVisibleTo(self))
        if (
            focused is None
            or not self.isAncestorOf(focused)  # gone to the menu
            or (taken and not self.subtitle_track_box.isAncestorOf(control))
        ):
            self._keep_the_keys()

    def _keep_the_keys(self) -> None:
        """Keeps the keys in the panel: those still coming would be those of the menu
        (:func:`~.pending_entry.hold_keys`).
        """
        self.setFocus()
        hold_keys(self)

    def _keep_the_keys_with_the_subtitle_tracks(self) -> None:
        """Gives the focus to the list of subtitle tracks with no row chosen: the keys still
        coming are not those of the menu (Delete would remove an element of it) until a row is
        chosen, or the list left (:func:`~.pending_entry.hold_keys`).
        """
        table = self.subtitle_tracks.table
        table.clearSelection()
        table.setCurrentIndex(QModelIndex())
        table.setFocus()
        hold_keys(table)

    def _show_subtitle_look_of_the_track(self) -> None:
        title = self._title()
        self.subtitle_track_box.setVisible(title is not None and bool(title.subtitle_tracks))
        row = self.subtitle_tracks.selected_row()
        if self._doc is None or title is None or row is None or row >= len(title.subtitle_tracks):
            self.subtitle_track_box.show_none()
            return
        track = title.subtitle_tracks[row]
        source = subtitle_source_for(track, title.media, self._doc.project.disc.video_format.size)
        reason = ""
        if track.enabled and source is SubtitleSource.PGS:
            reason = tr(
                "Cette piste PGS est reprise telle quelle : elle garde l'aspect qu'elle a, "
                "on ne peut pas le changer ici."
            )
        elif track.enabled and source is SubtitleSource.BITMAP:
            reason = tr(
                "Cette piste image est convertie en PGS avec ses couleurs : on ne peut pas "
                "changer son aspect ici."
            )
        drawn = track.enabled and source in (SubtitleSource.FILE, SubtitleSource.TEXT)
        styled = drawn and subtitle_styled(track, title.media)
        if styled and track.keep_styles:
            reason = tr(
                "Les couleurs viennent du fichier de sous-titres : la couleur choisie ici ne "
                "sert pas."
            )
        self.subtitle_track_box.show_track(
            track.color,
            track.size,
            key=(self._doc, title.id, title.source_path, track.stream_index, track.path),
            editable=drawn,
            color_editable=drawn and not (styled and track.keep_styles),
            keep_styles=track.keep_styles,
            keep_styles_editable=styled,
            reason=reason,
            offset_ms=track.offset_ms,
            offset_editable=track.enabled and source is not None,
            forced=track.forced,
            forced_editable=track.enabled and source in FORCEABLE_SOURCES,
            forced_reason=(
                tr("Cette piste PGS est reprise telle quelle : elle garde ses propres indicateurs.")
                if track.enabled and source is SubtitleSource.PGS
                else ""
            ),
        )

    def _edit_subtitle(
        self,
        row: int,
        *,
        burned: bool | None = None,
        language: str = "",
        look: tuple[SubtitleColor | None, SubtitleSize | None] | None = None,
        offset: int | None = None,
        forced: bool | None = None,
        styles: bool | None = None,
    ) -> None:
        """Burns the track of the row ``row`` or not (``burned``), gives it a color and a size of
        its own (``look``), shifts it in time (``offset``, in milliseconds), flags it as forced or
        not (``forced``), has it keep the styles of its file or not (``styles``), or else changes
        its language.
        """
        title = self._title()
        if self._loading or self._doc is None or title is None:
            return
        if row >= len(title.subtitle_tracks):
            return
        self._busy = True
        try:
            if burned is not None:
                ops.set_subtitle_track_enabled(self._doc, title.id, row, burned)
            elif look is not None:
                ops.set_subtitle_track_look(self._doc, title.id, row, color=look[0], size=look[1])
            elif offset is not None:
                ops.set_subtitle_track_offset(self._doc, title.id, row, offset, mergeable=True)
            elif forced is not None:
                ops.set_subtitle_track_forced(self._doc, title.id, row, forced)
            elif styles is not None:
                ops.set_subtitle_track_keep_styles(self._doc, title.id, row, styles)
            else:
                ops.set_subtitle_track_language(self._doc, title.id, row, language)
        except ValueError as exc:
            self.subtitle_tracks.show_message(str(exc), error=True)
        else:
            self.subtitle_tracks.show_message("")
        finally:
            self._busy = False
        settings = (
            look is not None or offset is not None or forced is not None or styles is not None
        )
        if settings or burned is not None:  # not for a language (see audio)
            self._select_subtitle_after = row
        if not settings:
            QTimer.singleShot(0, self.refresh)  # never during ``itemChanged`` (see audio)
        else:  # the lists, the offset and the check box are not the table: the same, at once
            self.refresh()

    def _add_subtitles(self) -> None:
        title = self._title()
        if self._doc is None or title is None:
            return
        paths = self.choose_subtitle_files()
        if not paths:
            return
        added = ops.add_subtitle_files(self._doc, title.id, paths)
        self.subtitle_tracks.show_message(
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
        row = self.subtitle_tracks.selected_row()
        if self._doc is None or title is None or row is None:
            return
        try:
            ops.remove_subtitle_file(self._doc, title.id, row)
        except TrackError as exc:
            self.subtitle_tracks.show_message(str(exc), error=True)
            return
        self.subtitle_tracks.show_message("")
        self._select_subtitle_after = row
        self.refresh()

    def _move_subtitle(self, row: int, delta: int) -> None:
        title = self._title()
        if self._doc is None or title is None or row >= len(title.subtitle_tracks):
            return
        ops.move_subtitle_track(self._doc, title.id, row, delta)
        self._select_subtitle_after = max(0, min(len(title.subtitle_tracks) - 1, row + delta))
        self.refresh()

    def _on_default_subtitle_activated(self, index: int) -> None:
        title = self._title()
        if self._loading or self._doc is None or title is None:
            return
        position = self.default_subtitle_combo.value_at(index)
        try:
            ops.set_default_subtitle(self._doc, title.id, position)
        except TrackError as exc:
            self.subtitle_tracks.show_message(str(exc), error=True)
        self.refresh()

    def _choose_subtitle_files_box(self) -> list[Path]:
        title = self._title()
        video = title.source_path.parent if title and title.source_path else None
        project = self._doc.path if self._doc else None
        start = dialog_start(
            VIDEOS, video, last_folder(VIDEOS), project.parent if project else None
        )
        chosen, _ = QFileDialog.getOpenFileNames(
            self,
            tr("Ajouter des sous-titres"),
            start,
            tr("Sous-titres ({patterns});;Tous les fichiers (*)").format(
                patterns=dialog_patterns()
            ),
        )
        if chosen:
            remember_folder(VIDEOS, chosen[0])
        return [Path(name) for name in chosen]
