"""The "Compile disc" dialog: outputs, checks, progress, cancellation.

The compilation runs in a **worker thread** (``QThread``): the interface stays responsive
during hours of encoding and the "Cancel" button acts at once. Division of work:

* interface thread: checks (:func:`~bdstyler.core.pipeline.assess`), then
  :func:`~bdstyler.core.pipeline.prepare` — which rasterizes the menus with Qt, which *must*
  happen here — then display of the progress;
* worker thread (:class:`CompileWorker`, a ``QThread`` whose ``run`` executes
  :func:`~bdstyler.core.pipeline.execute`): the compilation only knows Python callbacks; the
  worker translates them into signals, which Qt delivers to the interface thread (queued
  connection, since they are emitted from another thread). Cancellation goes through a
  ``threading.Event``: safe from one thread to another, and polled by the ffmpeg launcher
  several times a second.

During the compilation, the dialog does not close: Esc or the close button first ask whether
to interrupt (hours of encoding are not lost to a keystroke). The message boxes and the
opening of the folder are replaceable attributes, so that the tests can drive the dialog.

Once the disc is compiled with its ISO image, "Burn the disc" opens the burn dialog on that
image (:mod:`.burn_dialog`) — which starts by itself, if a blank disc is in the drive, when the
burn was asked before the compilation. Where BDStyler burns nothing itself, the image is handed
to the burning tool of the system instead (:mod:`.burn`). A draft is not burned: it is not a
compliant disc.

The outputs are proposed in the folder chosen for the discs in the preferences, set from here with
the star next to the disc folder, else in the project's (:func:`default_output_base`); "Also create
an ISO image" is as the person chose it last.

The disc to burn on, the video format of the disc (720p is EXPERIMENTAL), its frame rate, the
encoding of the movies, the bit rate of their AC-3 sound and whether every sound that is encoded
is brought to one level (:mod:`bdstyler.gui.loudness_box`) are chosen here too: they belong to
the project (``DiscSettings``), which
the dialog changes through ``set_disc_field`` — in the main window, a command that can be undone,
which for the video format also converts the menus and moves the rate — before checking
everything again. So is the look of the subtitles drawn from a text, size, color, outline, margin,
the box behind the text (EXPERIMENTAL) and the font, in a group of its own with a preview
(:mod:`bdstyler.gui.subtitle_look_box`): the box and the font add a warning to the checks (a font
that the machine lacks, ``installed_fonts``), so they check everything again, and the others change
none of them; the preview is drawn again after every choice of the dialog.

The dialog has two columns, for it to be no higher than a screen of 768 lines allows: the output
and the encoding at the left, the subtitles with their preview at the right (:data:`MIN_WIDTH`).
Where the screen is shorter still, the settings scroll and the checks and the messages stay in
view (:mod:`bdstyler.gui.screen_fit`).
"""

from __future__ import annotations

import logging
import os
import re
import threading
import time
import traceback
from collections.abc import Callable
from dataclasses import replace
from enum import Enum, auto
from pathlib import Path

from PySide6.QtCore import QSize, QStandardPaths, Qt, QThread, QTimer, Signal, Slot
from PySide6.QtGui import QBrush, QCloseEvent, QColor, QGuiApplication
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from bdstyler import burn as burning
from bdstyler.burn import Backend, BurnReport
from bdstyler.burn.system_tool import handed_over
from bdstyler.core import pipeline
from bdstyler.core.disc_choices import (
    AC3_BIT_RATE,
    DISC_TYPE,
    SUBTITLE_BOX,
    SUBTITLE_FONT_FIELD,
    VIDEO_QUALITY,
    DiscValue,
)
from bdstyler.core.frames import extract_for_preview
from bdstyler.core.media_import import suggest_disc_frame_rate
from bdstyler.core.pipeline import (
    BdmvWriter,
    CompileJob,
    CompileReport,
    CompileSettings,
    DiscUsage,
    InstalledFonts,
    IsoBackend,
    Outcome,
    PipelineError,
    ReadablePicture,
    RenderAssets,
    RenderSubtitles,
    UsageLevel,
    assess,
    capacity_caution,
    check_outputs,
    check_space,
    disc_label,
    format_duration,
    prepare,
    size_outlook,
    suggest_outputs,
    video_outlook,
)
from bdstyler.core.settings import SettingsStore
from bdstyler.core.slots import empty_slots
from bdstyler.core.thumbnails import (
    ExtractFrame,
    ThumbnailBatch,
    extract_thumbnails,
    wanted_thumbnails,
    with_frames,
)
from bdstyler.core.video_format import apply_video_format, picture_name
from bdstyler.files import folder_found
from bdstyler.i18n import format_decimal, format_size, tr, tr_noop, trn
from bdstyler.models import (
    Ac3BitRate,
    DiscType,
    FrameRate,
    Project,
    VideoFormat,
    VideoQuality,
)
from bdstyler.tasks import OperationCancelled

from . import links
from .background import run_task
from .burn import Burner
from .burn_dialog import BurnDialog
from .design.dialog import ShellDialog
from .design.tokens import current, fits_color
from .design.widgets import Pill, label, separator, set_tone
from .disc_combos import FormatChoice, RateChoice, option_combo
from .loudness_box import LoudnessBox
from .menu_raster import render_menu_assets
from .output_parts import (
    CheckDelegate,
    CheckList,
    Estimate,
    HeaderPill,
    LogView,
    SectionHeading,
    add_boxed_row,
    align_form_labels,
    dialog_button,
    repolish,
    set_locked,
    settings_form,
)
from .qt_utils import installed_fonts as machine_fonts
from .qt_utils import literal_tooltip, picture_readable, plain_tooltip, tone
from .screen_fit import FitScrollArea, too_high
from .start_folders import VIDEOS, dialog_start
from .subtitle_look_box import SubtitleLookBox
from .subtitle_raster import render_screen

__all__ = [
    "CompileDialog",
    "CompileWorker",
    "DiscChoice",
    "Phase",
    "SetDiscField",
    "default_output_base",
    "folder_of_discs",
]

#: Narrowest the dialog can be (pixels): the output and the encoding on the left, the subtitles
#: and their preview on the right. A test checks that the layouts fit in every language.
MIN_WIDTH = 1000
#: Steps of the progress bar (0.1 %: a long encode visibly advances).
_STEPS = 1000
#: How high the list of the checks is at most while the compilation runs: two or three lines,
#: whole ones.
_RUNNING_CHECKS_HEIGHT = 96
#: The lines of the log that stay in view where the screen is short and the result is shown: the
#: message of the result is the last line of the log, and the rest of it scrolls.
_LOG_LINES_AT_THE_END = 2
_DRAFT_NOTE = tr_noop(  # translated when displayed
    "Mode brouillon : vidéo encodée en profil Baseline, NON conforme Blu-ray — à ne pas graver."
)
_BURN_TIP = tr_noop(
    "Une fois le disque compilé, graver son image ISO : la gravure commence d'elle-même si un "
    "disque à graver est dans le graveur, après confirmation si elle doit l'effacer"
)
#: A choice of the dialog kept in the project's disc settings: a value of a list, that of a box, or
#: a text (the font of the subtitles).
DiscChoice = DiscValue | bool | str
#: Changes a field of the project's disc settings (``"disc_type"``, ``"video_quality"``,
#: ``"subtitle_size"``, ``"subtitle_color"``, ``"subtitle_outline"``, ``"subtitle_margin"``,
#: ``"subtitle_box"``, ``"subtitle_font"``, ``"video_format"``, ``"frame_rate"``,
#: ``"ac3_bit_rate"``, ``"normalize_loudness"``): the main window makes it a command that can be
#: undone.
SetDiscField = Callable[[str, DiscChoice], None]


def default_output_base(project_path: Path | None, preferred: Path | None = None) -> Path:
    """Folder proposed for the outputs: the one chosen for the discs (``preferred``) if it is
    there, otherwise the project's, otherwise "Videos", otherwise home.
    """
    if preferred is not None and folder_found(preferred):
        return preferred
    if project_path is not None:
        return project_path.parent
    movies = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MoviesLocation)
    return Path(movies) if movies else Path.home()


def folder_of_discs(disc_dir: Path, label: str) -> Path:
    """The folder that the star keeps for the next discs when the disc of volume ``label`` goes in
    ``disc_dir``: the one that holds it, or ``disc_dir`` itself when it is an empty folder that is
    not named after the disc (one chosen to hold the discs). The name of the disc is matched as
    BDStyler writes it, in capitals: a folder "BDStyler" of one's own is not the disc "BDSTYLER".
    """
    named_after_the_disc = re.fullmatch(rf"{re.escape(label)}(_[0-9]+)?", disc_dir.name)
    if named_after_the_disc is None:
        try:
            if disc_dir.is_dir() and next(disc_dir.iterdir(), None) is None:
                return disc_dir
        except OSError:
            pass
    return disc_dir.parent


def _same_folder(first: Path, second: Path) -> bool:
    """One folder, written two ways (case ignored where the system ignores it)."""
    return os.path.normcase(os.path.abspath(first)) == os.path.normcase(os.path.abspath(second))


_LOG = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Worker thread
# --------------------------------------------------------------------------- #
class CompileWorker(QThread):
    """Worker thread of a prepared compilation: ``start()`` executes ``run`` in the thread.

    The object itself lives in the interface thread (nothing is moved from one thread to
    another); only ``run`` and the signals it emits belong to the worker thread.
    """

    progressed = Signal(str, float)
    reported = Signal(object)  # CompileReport, whatever the outcome
    crashed = Signal(str)  # program defect: full traceback, for the log

    #: Minimum delay (s) between two progress signals carrying the same message.
    THROTTLE_S = 0.1

    def __init__(
        self,
        job: CompileJob,
        execute: Callable[..., CompileReport] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._job = job
        self._execute = execute
        self._stop = threading.Event()
        self._last_message = ""
        self._last_emit = 0.0

    def cancel(self) -> None:
        """Requests a stop; called from the interface thread (``threading.Event`` is safe)."""
        self._stop.set()

    @property
    def cancel_requested(self) -> bool:
        return self._stop.is_set()

    def run(self) -> None:  # worker thread
        execute = self._execute or pipeline.execute
        try:
            report = execute(self._job, progress=self._progress, cancel=self._stop.is_set)
        except Exception:  # a defect must not freeze the interface: it is reported
            self.crashed.emit(traceback.format_exc())
            return
        self.reported.emit(report)

    def _progress(self, message: str, fraction: float) -> None:
        # ffmpeg reports twice a second, the ATS correction much more often: the rate of
        # signals is limited without ever losing a change of step or the end
        now = time.monotonic()
        if (
            message != self._last_message
            or fraction >= 1.0
            or now - self._last_emit >= self.THROTTLE_S
        ):
            self._last_message, self._last_emit = message, now
            self.progressed.emit(message, fraction)


# --------------------------------------------------------------------------- #
# Dialog
# --------------------------------------------------------------------------- #
class Phase(Enum):
    SETUP = auto()  # editable settings
    RUNNING = auto()  # compilation in progress
    FINISHED = auto()  # finished, canceled or failed: it makes no other disc


class CompileDialog(ShellDialog):
    """Compiles the project: open it with ``open()`` (modal for the main window).

    ``set_disc_field`` changes the disc and the encoding chosen in the project (by default,
    directly); ``readable`` says whether Qt reads a picture of the menus (by default,
    :func:`~.qt_utils.picture_readable`); ``installed_fonts`` lists the font families of the
    machine, for the list of fonts and for the check of the font of the subtitles (by default,
    :func:`~.qt_utils.installed_fonts`, read once, when the dialog opens); ``extract_frame``: what
    gets the picture of a video for a button that shows one, before the menus are drawn (by
    default, :func:`~bdstyler.core.frames.extract_for_preview`: ffmpeg; the tests give another);
    ``settings_store``: the preferences that hold the folder chosen for the discs and whether an
    ISO image is made, and that its burn dialog uses to remember the burner, the speed and the
    ejection (none: it remembers nothing).
    """

    #: Emitted at the end of the compilation, whatever the outcome (``CompileReport``).
    compiled = Signal(object)
    #: "Diagnose the disc", after a success: the disc folder (``Path``); the dialog is closed.
    diagnosis_requested = Signal(object)
    #: "Add videos", offered while titles wait for one; the dialog is closed.
    videos_requested = Signal()
    #: "Back to the settings", after a failure or a cancellation: the dialog, closed, whose
    #: choices a new one takes over (:meth:`take_over`).
    retry_requested = Signal(object)

    def __init__(
        self,
        project: Project,
        *,
        base_dir: Path,
        writer: BdmvWriter,
        iso_backend: IsoBackend | None,
        render_assets: RenderAssets | None = None,
        render_subtitles: RenderSubtitles | None = None,
        set_disc_field: SetDiscField | None = None,
        readable: ReadablePicture | None = None,
        installed_fonts: InstalledFonts | None = None,
        extract_frame: ExtractFrame | None = None,
        settings_store: SettingsStore | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._project = project
        self._settings_store = settings_store
        self._writer = writer
        self._iso_backend = iso_backend
        self._render_assets = render_assets or render_menu_assets
        #: Gets the picture of a video: asked, one at a time, in a worker thread, before the menus
        #: are drawn (the renderer of the menus never runs ffmpeg).
        self._extract_frame: ExtractFrame = extract_frame or extract_for_preview
        self._extracting = False  # the pictures of the buttons are being got: nothing else happens
        # subtitle rendering: called from the worker thread (QImage only)
        self._render_subtitles = render_subtitles or render_screen
        self._set_disc_field = set_disc_field or self._set_directly
        self._readable = readable or picture_readable
        #: The font families of the machine, read once: the list of fonts and the check of the font
        #: of the subtitles (``assess`` and ``prepare`` ask for them through :meth:`_families`).
        self._font_families = tuple((installed_fonts or machine_fonts)())
        self._assessment = assess(
            project,
            writer=writer,
            iso_backend=iso_backend,
            readable=self._readable,
            fonts=self._families,
        )
        self._phase = Phase.SETUP
        self._worker: CompileWorker | None = None
        self._report: CompileReport | None = None
        self._started = 0.0
        self._fraction = 0.0
        self._message = ""
        self._draft = False  # what is being compiled, or was, is a draft
        preferences = settings_store.settings if settings_store is not None else None
        kept = preferences.output_dir if preferences is not None else None
        #: The folder chosen for the discs, when it cannot be reached: the checks say so.
        self._missing_default = kept if kept is not None and not folder_found(kept) else None
        #: The person ticked or unticked "Create an ISO image": kept when the compilation starts.
        self._iso_chosen = False

        # Extension points: replaced by the tests to avoid modal dialogs.
        self.report_settings_error: Callable[[str], None] = self._show_settings_error_box
        self.confirm_cancel: Callable[[], bool] = self._confirm_cancel_box
        self.open_folder: Callable[[Path], None] = _open_folder
        self.choose_folder: Callable[[Path], Path | None] = self._choose_folder_box
        self.choose_iso: Callable[[Path], Path | None] = self._choose_iso_box
        #: What burns on this system; ``None``: only the tool of the system does.
        self.burn_backend: Callable[[], Backend | None] = burning.backend
        #: Hands the image to the burning tool of the system (its attributes are replaceable).
        self.burner = Burner(self)
        #: The burn dialog opened last.
        self.burn_dialog: BurnDialog | None = None

        self.setObjectName("compileDialog")
        self.setWindowTitle(tr("Compiler le disque — {name}").format(name=project.name))
        self.setMinimumWidth(MIN_WIDTH)
        self._build()
        #: The disc folders proposed here, or to the dialogs taken over (:meth:`take_over`), with a
        #: number: folder -> the name that the number was added to.
        self._numbered: dict[Path, str] = {}
        disc_dir, iso_path = self._suggest(base_dir, disc_label(project))
        #: The ISO image proposed first: the one that follows when the star moves the outputs.
        self._proposed_iso = iso_path
        self.folder_edit.setText(str(disc_dir))
        self.iso_edit.setText(str(iso_path))
        self.iso_check.setChecked(
            iso_backend is not None
            and not self._assessment.iso_errors
            and (preferences is None or preferences.compile_iso)
        )
        self.iso_check.setEnabled(iso_backend is not None)
        self._fill_checks()
        self._refresh()

        self._clock = QTimer(self)
        self._clock.setInterval(1000)
        self._clock.timeout.connect(self._update_times)

    # ------------------------------------------------------------------ construction
    def _build(self) -> None:
        self.format_pill = HeaderPill()
        self.header.extras.addWidget(self.format_pill)
        layout = self.body_layout
        layout.setContentsMargins(24, 10, 24, 12)
        layout.setSpacing(8)

        # What is chosen before the start, then makes room for the messages: it scrolls where the
        # screen is too short (screen_fit). It has two columns, each about as high as the other:
        # the output and the encoding of the disc, and the subtitles with their preview. One
        # column would be too high for a screen of 768 lines, or of 720 once the system scales it.
        self._settings_box = QWidget()
        rows = QVBoxLayout(self._settings_box)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(6)
        columns = QHBoxLayout()
        columns.setSpacing(28)
        rows.addLayout(columns)
        settings = QVBoxLayout()
        settings.setContentsMargins(0, 0, 0, 0)
        settings.setSpacing(6)
        columns.addLayout(settings, 1)
        outputs = QWidget()
        outputs_form = settings_form(outputs)
        self.folder_edit = QLineEdit()
        self.folder_button = dialog_button(tr("Parcourir…"), icon="folder")
        #: The star: the discs are proposed in the folder that holds this one.
        self.default_folder_button = dialog_button("", icon="star")
        self.default_folder_button.setCheckable(True)
        # not the button that Enter presses once it was clicked: that would untick it
        self.default_folder_button.setAutoDefault(False)
        self.default_folder_button.setAccessibleName(
            tr("Proposer les prochains disques dans ce dossier")
        )
        if self._settings_store is None:
            self.default_folder_button.hide()
        folder_row = _row(self.folder_edit, self.folder_button, self.default_folder_button)
        add_boxed_row(outputs_form, tr("Dossier du disque :"), folder_row, self.folder_edit)
        self.iso_check = QCheckBox(tr("Créer aussi une image ISO (UDF 2.50, relue et vérifiée)"))
        outputs_form.addRow("", self.iso_check)
        self.iso_edit = QLineEdit()
        self.iso_button = dialog_button(tr("Parcourir…"), icon="disc")
        iso_row = _row(self.iso_edit, self.iso_button)
        add_boxed_row(outputs_form, tr("Image ISO :"), iso_row, self.iso_edit)
        self.output_label = QLabel()
        self.output_label.setWordWrap(True)
        set_tone(self.output_label, "error")
        outputs_form.addRow("", self.output_label)  # under the paths that it is about
        self.burn_check = QCheckBox(tr("Graver le disque à la fin de la compilation"))
        outputs_form.addRow("", self.burn_check)
        settings.addWidget(SectionHeading(tr("Sortie")))
        settings.addWidget(outputs)
        settings.addWidget(separator())

        encoding = QWidget()
        form = settings_form(encoding)
        disc = self._project.disc
        self.disc_combo = option_combo(DISC_TYPE, disc.disc_type)
        self.disc_combo.setToolTip(
            tr(
                "Le disque à graver : la taille du disque compilé lui est comparée, et la vidéo "
                "« Ajustée au disque » le remplit"
            )
        )
        form.addRow(tr("Disque :"), self.disc_combo)
        self.quality_combo = option_combo(VIDEO_QUALITY, disc.video_quality)
        self._show_quality()
        form.addRow(tr("Vidéo :"), self.quality_combo)
        self.format_choice = FormatChoice(disc.video_format)
        self.format_combo = self.format_choice.combo
        add_boxed_row(form, tr("Format vidéo :"), self.format_choice, self.format_combo)
        self.rate_choice = RateChoice(
            disc.frame_rate,
            suggest_disc_frame_rate(self._project.titles, disc.video_format, disc.disc_type.avchd),
            disc.video_format,
        )
        self.rate_combo = self.rate_choice.combo
        add_boxed_row(form, tr("Cadence :"), self.rate_choice, self.rate_combo)
        self.ac3_combo = option_combo(AC3_BIT_RATE, disc.ac3_bit_rate)
        self._show_ac3()
        form.addRow(tr("Débit AC-3 :"), self.ac3_combo)
        self.loudness_box = LoudnessBox(disc.normalize_loudness)
        form.addRow("", self.loudness_box)
        self.draft_check = QCheckBox(tr("Mode brouillon : encodage rapide, NON conforme (essais)"))
        self.draft_check.setToolTip(tr(_DRAFT_NOTE))
        form.addRow("", self.draft_check)
        settings.addWidget(SectionHeading(tr("Encodage")))
        settings.addWidget(encoding)
        settings.addStretch(1)
        align_form_labels(outputs_form, form)

        subtitles = QVBoxLayout()
        subtitles.setSpacing(6)
        columns.addLayout(subtitles)
        self.subtitle_look = SubtitleLookBox(disc, self._font_families)
        # The heading above is the title of the group: the style sheet leaves the box without one,
        # and without the margins of a frame, like the other sections.
        self.subtitle_look.setObjectName("subtitleLook")
        inside = self.subtitle_look.layout()
        if inside is not None:
            inside.setContentsMargins(0, 0, 0, 0)
        self.subtitle_size_combo = self.subtitle_look.size_combo
        self.subtitle_color_combo = self.subtitle_look.color_combo
        self.subtitle_outline_combo = self.subtitle_look.outline_combo
        self.subtitle_margin_combo = self.subtitle_look.margin_combo
        self.subtitle_box_check = self.subtitle_look.box_check
        self.subtitle_font_combo = self.subtitle_look.font_choice.combo
        subtitles.addWidget(SectionHeading(tr("Sous-titres")))
        subtitles.addWidget(self.subtitle_look)
        subtitles.addStretch(1)
        rows.addWidget(separator())
        self._settings_area = FitScrollArea(self._settings_box)
        layout.addWidget(self._settings_area)

        # Before the start, the checks take the free space; afterwards, the log does.
        self._layout = layout
        self._checks_box = QWidget()
        checks_layout = QVBoxLayout(self._checks_box)
        checks_layout.setContentsMargins(0, 0, 0, 0)
        checks_layout.setSpacing(8)
        self.checks_heading = heading = SectionHeading(tr("Vérifications"), "warning")
        #: How many lines of the checks report a problem, and a warning.
        self.errors_pill = Pill(kind="danger")
        self.warnings_pill = Pill(kind="warning")
        heading.row.addWidget(self.errors_pill)
        heading.row.addWidget(self.warnings_pill)
        # titles without a video are what a new project has in its way: at hand here
        self.videos_button = dialog_button(tr("Ajouter des vidéos…"), "link")
        heading.row.addWidget(self.videos_button)
        checks_layout.addWidget(heading)
        self.checks_list = CheckList(96)
        self.checks_list.setObjectName("checkList")
        self.checks_list.setAccessibleName(tr("Vérifications"))  # the title of their group
        self.checks_list.setWordWrap(True)
        self.checks_list.setItemDelegate(CheckDelegate(self.checks_list))
        self.checks_list.setResizeMode(QListView.ResizeMode.Adjust)
        self.checks_list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.checks_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.checks_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        checks_layout.addWidget(self.checks_list)
        layout.addWidget(self._checks_box, 1)

        self.progress_box = QWidget()
        progress_layout = QVBoxLayout(self.progress_box)
        progress_layout.setContentsMargins(0, 0, 0, 0)
        progress_layout.setSpacing(8)
        progress_layout.addWidget(SectionHeading(tr("Progression")))
        card = QFrame()
        card.setObjectName("progressCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(14, 12, 14, 12)
        card_layout.setSpacing(8)
        step_row = QHBoxLayout()
        self.step_label = QLabel("")
        self.step_label.setObjectName("stepLabel")
        self.step_label.setWordWrap(True)
        self.percent_label = QLabel("")
        self.percent_label.setObjectName("percentLabel")
        step_row.addWidget(self.step_label, 1)
        step_row.addWidget(self.percent_label, 0, Qt.AlignmentFlag.AlignTop)
        card_layout.addLayout(step_row)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, _STEPS)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("0,0 %")
        self.time_label = QLabel("")
        self.time_label.setObjectName("timeLabel")
        self.log_view = LogView(120)
        for widget in (self.progress_bar, self.time_label, self.log_view):
            card_layout.addWidget(widget)
        progress_layout.addWidget(card, 1)
        self.progress_box.setVisible(False)
        layout.addWidget(self.progress_box, 1)

        self.result_label = QLabel("")
        self.result_label.setObjectName("resultLabel")
        self.result_label.setWordWrap(True)
        self.result_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.result_label.setVisible(False)
        # above the progress: the verdict is what is looked for once it is over
        layout.insertWidget(layout.indexOf(self.progress_box), self.result_label)

        #: The most the disc may take, in the footer, before the start.
        self.estimate = Estimate()
        self.open_button = dialog_button(tr("Ouvrir le dossier"), icon="folder")
        self.open_button.setVisible(False)
        self.diagnose_button = dialog_button(tr("Diagnostiquer le disque"), icon="diagnose")
        self.diagnose_button.setToolTip(
            tr(
                "Relire le disque écrit et le comparer au projet : juges indépendants, puis "
                "libbluray"
            )
        )
        self.diagnose_button.setVisible(False)
        self.preparing_label = label(tr("Préparation des menus…"), role="muted")
        self.preparing_label.setVisible(False)
        self.cancel_button = dialog_button(tr("Annuler la compilation"), "danger")
        self.cancel_button.setVisible(False)
        self.retry_button = dialog_button(tr("Revenir aux réglages"), "primary")
        self.retry_button.setVisible(False)
        self.close_button = dialog_button(tr("Fermer"))
        self.compile_button = dialog_button(tr("Compiler"), "primary", "bolt")
        self.compile_button.setDefault(True)
        self.burn_button = dialog_button(tr("Graver le disque…"), "primary", "disc_burn")
        self.burn_button.setVisible(False)
        for part in (self.estimate, self.open_button, self.diagnose_button, self.preparing_label):
            self.footer_layout.addWidget(part)
        self.footer_layout.addStretch(1)
        self.add_footer(
            self.cancel_button,
            self.close_button,
            self.retry_button,
            self.compile_button,
            self.burn_button,
        )

        self.folder_edit.textChanged.connect(self._refresh)
        self.iso_edit.textChanged.connect(self._refresh)
        self.folder_edit.textChanged.connect(self._fill_checks)  # the free space of the volume
        self.iso_edit.textChanged.connect(self._fill_checks)
        self.iso_check.toggled.connect(self._refresh)
        self.iso_check.toggled.connect(self._fill_checks)
        self.draft_check.toggled.connect(self._fill_checks)
        self.draft_check.toggled.connect(self._refresh)
        self.disc_combo.currentIndexChanged.connect(self._disc_chosen)
        self.quality_combo.currentIndexChanged.connect(self._quality_chosen)
        self.format_choice.chosen.connect(self._format_chosen)
        self.rate_choice.chosen.connect(self._rate_chosen)
        self.subtitle_look.chosen.connect(self._subtitles_chosen)
        self.ac3_combo.currentIndexChanged.connect(self._ac3_chosen)
        self.loudness_box.chosen.connect(self._loudness_chosen)
        self.folder_button.clicked.connect(self._browse_folder)
        self.default_folder_button.clicked.connect(self._keep_default_folder)
        self.iso_check.clicked.connect(self._iso_ticked)
        self.iso_button.clicked.connect(self._browse_iso)
        self.compile_button.clicked.connect(self.start)
        self.cancel_button.clicked.connect(self.request_cancel)
        self.close_button.clicked.connect(self.reject)
        self.open_button.clicked.connect(self._open_result)
        self.diagnose_button.clicked.connect(self._request_diagnosis)
        self.videos_button.clicked.connect(self._request_videos)
        self.retry_button.clicked.connect(self._request_retry)
        self.burn_button.clicked.connect(self.burn)

    # ------------------------------------------------------------------ state
    @property
    def phase(self) -> Phase:
        return self._phase

    @property
    def report(self) -> CompileReport | None:
        return self._report

    def is_running(self) -> bool:
        return self._phase is Phase.RUNNING

    def settings(self) -> CompileSettings:
        iso = self.iso_edit.text().strip() if self.iso_check.isChecked() else ""
        return CompileSettings(
            disc_dir=Path(self.folder_edit.text().strip()),
            iso_path=Path(iso) if iso else None,
            draft=self.draft_check.isChecked(),
        )

    def _disc_chosen(self) -> None:
        self._choose("disc_type", DiscType(self.disc_combo.currentData()))
        disc = self._project.disc
        # a copy beyond the standard counts for the rate on a DVD, which does not take it
        self.rate_choice.show_rate(
            disc.frame_rate,
            suggest_disc_frame_rate(self._project.titles, disc.video_format, disc.disc_type.avchd),
        )

    def _quality_chosen(self) -> None:
        self._show_quality()
        self._choose("video_quality", VideoQuality(self.quality_combo.currentData()))

    def _format_chosen(self, video_format: VideoFormat) -> None:
        """The video format of the disc: into the project, with the frame rate and the menus that
        go with it (one step), the list of the rates changed to those of the format, and
        everything checked again.
        """
        self._choose("video_format", video_format)
        disc = self._project.disc
        self.format_choice.show_format(disc.video_format)  # the note, whatever the window did
        self.rate_choice.show_format(
            disc.video_format,
            disc.frame_rate,
            suggest_disc_frame_rate(self._project.titles, disc.video_format, disc.disc_type.avchd),
        )

    def _rate_chosen(self, rate: FrameRate) -> None:
        """The frame rate of the disc: into the project, everything checked again (the videos at
        another rate are converted, or refused), and the suggestion shown or not.
        """
        self._choose("frame_rate", rate)
        disc = self._project.disc
        self.rate_choice.show_rate(
            disc.frame_rate,
            suggest_disc_frame_rate(self._project.titles, disc.video_format, disc.disc_type.avchd),
        )

    def _subtitles_chosen(self, name: str, value: DiscChoice) -> None:
        """The look of the subtitles: into the project, and the sample drawn again. It changes
        none of the checks, but the box behind the text, which the plan warns about, and the font,
        which the machine may lack (the warning comes and goes with them): those two check
        everything again.
        """
        if name in (SUBTITLE_BOX.field, SUBTITLE_FONT_FIELD):
            self._choose(name, value)
            return
        if getattr(self._project.disc, name) != value:
            self._set_disc_field(name, value)
        self.subtitle_look.show_disc(self._project.disc)

    def _ac3_chosen(self) -> None:
        """The bit rate of the AC-3 sound of the converted tracks: into the project, everything
        checked again (the sound is part of the size of the disc and of what the picture gets).
        """
        self._show_ac3()
        self._choose("ac3_bit_rate", Ac3BitRate(self.ac3_combo.currentData()))

    def _loudness_chosen(self, normalize: bool) -> None:
        """Every sound that is encoded brought to one level, or not: into the project, everything
        checked again (an AC-3 that would be copied is encoded again, which changes the size of the
        disc and what it announces).
        """
        self._choose("normalize_loudness", normalize)

    def _show_quality(self) -> None:
        """The closed list says what the encoding chosen does, as the open list does for each."""
        self.quality_combo.setToolTip(self.quality_combo.currentData(Qt.ItemDataRole.ToolTipRole))

    def _show_ac3(self) -> None:
        """The same for the bit rate of the AC-3 sound: what it applies to, and what it does not."""
        self.ac3_combo.setToolTip(self.ac3_combo.currentData(Qt.ItemDataRole.ToolTipRole))

    def _choose(self, name: str, value: DiscChoice) -> None:
        """A choice of disc or of encoding: into the project, then everything checked again."""
        if getattr(self._project.disc, name) != value:
            self._set_disc_field(name, value)
        self._assessment = assess(
            self._project,
            writer=self._writer,
            iso_backend=self._iso_backend,
            readable=self._readable,
            fonts=self._families,
        )
        self.subtitle_look.show_disc(self._project.disc)  # the picture of the disc may have changed
        self._fill_checks()
        self._refresh()

    def _families(self) -> tuple[str, ...]:
        """The font families of the machine (``InstalledFonts``): what the dialog read once."""
        return self._font_families

    def _set_directly(self, name: str, value: DiscChoice) -> None:
        if name == "video_format":
            assert isinstance(value, VideoFormat)
            apply_video_format(self._project, value)  # the rate and the menus go with it
        else:
            setattr(self._project.disc, name, value)

    def _fill_checks(self) -> None:
        """List of checks: errors, announced degradations, draft mode, room, encoding of the
        movies and disc size.
        """
        assessment = self._assessment
        plan = assessment.plan
        draft = self.draft_check.isChecked()
        bound = assessment.bound(draft=draft)
        self.checks_list.clear()
        for error in assessment.errors:
            self._add_check("✗", error, tone("error"))
        if self.iso_check.isChecked():
            for error in assessment.iso_errors:
                self._add_check("✗", error, tone("error"))
        if self._missing_default is not None:
            self._add_check(
                "⚠",
                tr(
                    "Le dossier choisi pour les disques est introuvable : « {folder} » (disque "
                    "amovible débranché ?). Le disque est proposé ailleurs."
                ).format(folder=self._missing_default),
                None,
            )
        if draft:
            self._add_check("⚠", tr(_DRAFT_NOTE), tone("error"))
        for warning in assessment.all_warnings(draft=draft):
            self._add_check("⚠", warning, None)
        for warning in check_space(self.settings(), bound, plan):
            self._add_check("⚠", warning, None)
        if plan is not None and not draft:  # a draft is encoded as such: its note says so
            self._add_check("•", video_outlook(plan, assessment.video_rates), None)
        if plan is not None and bound is not None:
            fits, text = size_outlook(bound, plan)
            caution = capacity_caution(bound, plan)  # a disc nearly full is not a sure thing
            self._add_check("✓" if fits and not caution else "⚠", text, None)
            if caution:
                self._add_check("⚠", caution, None)
        if assessment.ready(iso=self.iso_check.isChecked()):
            assert plan is not None
            films, menus = len(plan.titles), len(plan.menus)
            self._add_check(
                "✓",
                tr("Prêt : {films}, {menus}, volume « {volume} ».").format(
                    films=trn("{count} film", "{count} films", films).format(count=films),
                    menus=trn("{count} menu", "{count} menus", menus).format(count=menus),
                    volume=plan.volume_label,
                ),
                tone("success"),
            )
        self._show_outline(bound, draft)

    def _add_check(self, symbol: str, text: str, color: str | None) -> None:
        item = QListWidgetItem(f"{symbol}  {text}")
        item.setToolTip(plain_tooltip(text))
        if color is not None:
            item.setForeground(QBrush(QColor(color)))
        self.checks_list.addItem(item)

    def _show_outline(self, bound: int | None, draft: bool) -> None:
        """What sums up the checks: their count above them, the format in the header and the
        size of the disc in the footer.
        """
        marks = [self.checks_list.item(row).text()[0] for row in range(self.checks_list.count())]
        errors, warnings = marks.count("✗"), marks.count("⚠")
        self.errors_pill.setText(
            trn("{count} erreur", "{count} erreurs", errors).format(count=errors)
        )
        self.errors_pill.setVisible(errors > 0)
        self.warnings_pill.setText(
            trn("{count} avertissement", "{count} avertissements", warnings).format(count=warnings)
        )
        self.warnings_pill.setVisible(warnings > 0)
        self.checks_heading.set_kind("danger" if errors else "warning")
        self._show_format_pill(draft)
        self._show_estimate(bound, draft)

    def _show_format_pill(self, draft: bool) -> None:
        """The disc and its picture, in the header, after a dot: amber for a 720p disc and for a
        DVD (AVCHD), which are experimental, and for a draft, which is not compliant.
        """
        disc = self._project.disc
        experimental = disc.video_format is VideoFormat.HD_720 or disc.disc_type.avchd
        sure = not draft and not experimental
        colors = current()
        self.format_pill.show_state(
            f"{disc.disc_type.label} · {picture_name(disc)}",
            colors.success if sure else colors.warning,
        )

    def _show_estimate(self, bound: int | None, draft: bool) -> None:
        """The most the disc may take, as the size gauge of the window says it."""
        plan = self._assessment.plan
        colors = current()
        if plan is None or bound is None:
            self.estimate.show_size(tr("Taille inconnue"), 0.0, colors.accent, "")
            return
        usage = DiscUsage(
            plan.disc_type,
            VideoQuality.STANDARD if draft else plan.video_quality,  # a draft fits nothing
            size_bound=bound,
            video_rates=None if draft else self._assessment.video_rates,
            plan=plan,
        )
        color = {
            UsageLevel.TIGHT: colors.warning,
            UsageLevel.MAY_EXCEED: colors.warning,
            UsageLevel.EXCEEDS: colors.danger,
        }.get(usage.level, fits_color(colors))
        text = tr("≤ {size} / {disc}").format(size=format_size(bound, 1), disc=plan.disc_type.label)
        self.estimate.show_size(
            text, usage.fraction or 0.0, color, plain_tooltip(size_outlook(bound, plan)[1])
        )

    def _refresh(self) -> None:
        """Enables what must be enabled depending on the phase and the validity of the settings."""
        setup = self._phase is Phase.SETUP
        iso_wanted = self.iso_check.isChecked()
        set_locked(self._settings_area, not setup)
        for widget in (
            self.folder_edit,
            self.folder_button,
            self.disc_combo,
            self.quality_combo,
            self.format_choice,
            self.rate_choice,
            self.subtitle_look,
            self.ac3_combo,
            self.loudness_box,
            self.draft_check,
        ):
            widget.setEnabled(setup)
        self.iso_check.setEnabled(setup and self._iso_backend is not None)
        self.iso_edit.setEnabled(setup and iso_wanted)
        self.iso_button.setEnabled(setup and iso_wanted)
        # the image is what gets burned, and a draft is not to be burned
        draft = self.draft_check.isChecked()
        self.burn_check.setEnabled(setup and iso_wanted and not draft)
        self.burn_check.setToolTip(
            f"{tr(_BURN_TIP)}\n\n{tr(_DRAFT_NOTE)}" if draft else tr(_BURN_TIP)
        )
        problems = check_outputs(self.settings()) if setup else []
        self.output_label.setText("\n".join(problems))
        self.output_label.setVisible(bool(problems))
        ready = self._assessment.ready(iso=iso_wanted)
        self.videos_button.setVisible(setup and bool(empty_slots(self._project)))
        self.compile_button.setVisible(setup)
        possible = ready and not problems
        self.compile_button.setEnabled(setup and possible)
        reasons = [
            *self._assessment.errors,
            *(self._assessment.iso_errors if iso_wanted else ()),
            *problems,
        ]
        # why it is off, at the button: the checks and the line under the paths say the rest
        self.compile_button.setToolTip(
            "" if possible or not reasons else literal_tooltip(reasons[0])
        )
        self.cancel_button.setVisible(self._phase is Phase.RUNNING)
        self.close_button.setEnabled(self._phase is not Phase.RUNNING)
        # Once started, the size makes room for the buttons. The settings stay in view, locked,
        # where the screen holds the whole dialog; where it does not, ``start`` puts the area that
        # holds them away (hiding only what is inside it would leave an empty area, which takes
        # the room of the messages).
        self.estimate.setVisible(setup)
        self._show_default_folder()

    # ------------------------------------------------------------ the folder of the discs
    def _show_default_folder(self) -> None:
        """The star: ticked when the disc goes in the folder chosen for the discs; its tip says
        which folder it keeps.
        """
        store = self._settings_store
        if store is None:
            return
        button = self.default_folder_button
        text = self.folder_edit.text().strip()
        current = Path(text) if text else None
        if current is None or not current.is_absolute():
            button.setChecked(False)
            button.setEnabled(False)
            button.setToolTip("")
            return
        base = folder_of_discs(current, disc_label(self._project))
        kept = store.settings.output_dir
        ticked = kept is not None and _same_folder(kept, base)
        button.setChecked(ticked)
        button.setEnabled(self._phase is Phase.SETUP)
        if ticked:
            tip = tr(
                "Les prochains disques sont proposés dans « {folder} ». Cliquer pour les proposer "
                "de nouveau à côté de leur projet."
            )
        else:
            tip = tr("Proposer les prochains disques dans « {folder} »")
        button.setToolTip(plain_tooltip(tip.format(folder=base)))

    def _keep_default_folder(self, keep: bool) -> None:
        """The star: the folder that holds the disc becomes the one proposed for the next discs,
        or (unticked) they are proposed next to their project again. Saved at once.
        """
        store = self._settings_store
        if store is None:
            return
        if keep:
            current = Path(self.folder_edit.text().strip())
            if not current.is_absolute():  # the star is disabled then
                return
            base = folder_of_discs(current, disc_label(self._project))
            error = store.set_output_dir(base)
            self._missing_default = None
            if base == current:  # an empty folder chosen for the discs: this one goes in it too
                self._propose_in(base)
        else:
            error = store.set_output_dir(None)
            self._missing_default = None
        if error is not None:
            self.report_settings_error(error)
        self._show_default_folder()
        self._fill_checks()

    def _propose_in(self, base: Path) -> None:
        """The outputs proposed in ``base``. The ISO image follows when it was the one proposed or
        the one next to the disc folder, not one chosen elsewhere.
        """
        previous = self.folder_edit.text().strip()
        disc_dir, iso_path = self._suggest(base, disc_label(self._project))
        if self.iso_edit.text().strip() in (str(self._proposed_iso), previous + ".iso"):
            self.iso_edit.setText(str(iso_path))
            self._proposed_iso = iso_path  # BDStyler's own: it follows the next move too
        self.folder_edit.setText(str(disc_dir))

    def _iso_ticked(self) -> None:
        self._iso_chosen = True

    # ------------------------------------------------------------------ compilation
    def start(self) -> bool:
        """Prepares (here, interface thread), then starts the compilation in a worker thread."""
        if self._phase is not Phase.SETUP or not self.compile_button.isEnabled():
            return False
        if self._missing_default is not None and folder_found(self._missing_default):
            self._missing_default = None  # plugged in since the dialog opened: see take_over
        settings = self.settings()
        batch: ThumbnailBatch | None = None  # a project without thumbnails: nothing changes
        if wanted_thumbnails(self._project):
            try:
                batch = self._get_thumbnails()
            except OperationCancelled:
                return False  # stopped before anything was made: the dialog is as it was
        QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        # preparing holds the interface for seconds: said, and painted now, before it does
        self.preparing_label.setVisible(True)
        self.footer_layout.activate()
        self.footer.repaint()
        try:
            job = prepare(
                self._project,
                settings,
                render_assets=(
                    self._render_assets
                    if batch is None
                    else with_frames(self._render_assets, batch)
                ),
                writer=self._writer,
                iso_backend=self._iso_backend if settings.iso_path is not None else None,
                render_subtitles=self._render_subtitles,
                readable=self._readable,
                fonts=self._families,
            )
        except PipelineError as exc:
            self.output_label.setText("\n".join(exc.problems))
            self.output_label.setVisible(True)
            return False
        finally:
            QGuiApplication.restoreOverrideCursor()
            self.preparing_label.setVisible(False)

        self._phase = Phase.RUNNING
        self._draft = settings.draft
        self._started = time.monotonic()
        self._fraction, self._message = 0.0, ""
        # The checks were made: while it works, their list is a few rows that scroll, which leaves
        # more of the screen to the progress and the messages.
        self.checks_list.show_whole_rows(_RUNNING_CHECKS_HEIGHT)
        self._layout.setStretchFactor(self._checks_box, 0)
        # The settings are locked now: where the screen holds no more, they give their room to the
        # messages. First: showing a part makes the window as high as its layout asks, at once.
        extra = self.progress_box.minimumSizeHint().height() + max(0, self._layout.spacing())
        if too_high(self, extra):
            self._settings_area.setVisible(False)
            self._layout.activate()  # else the height asked still counts the settings
            # the messages at their full height: the log, hidden still, may be shrunk
            if too_high(self, extra + self.log_view.extra_when_natural()):
                self.checks_list.show_whole_rows(0)  # one row, before the messages give way
        else:
            # The settings stay in view: where the result asks for more room at the end, they
            # scroll, which the checks do not have to do
            self.checks_list.show_whole_rows(_RUNNING_CHECKS_HEIGHT, to_one_row=False)
        self.progress_box.setVisible(True)
        self.make_room()
        self._log(tr("Compilation lancée : {folder}").format(folder=settings.disc_dir))
        if settings.iso_path is not None:
            self._log(tr("Image ISO demandée : {path}").format(path=settings.iso_path))
            if self.burn_check.isChecked() and not settings.draft:  # its box is hidden now
                self._log(tr("Le disque sera gravé à la fin de la compilation."))
        if settings.draft:
            self._log(tr(_DRAFT_NOTE))
        else:
            self._log(video_outlook(job.plan, job.video_rates))
        if batch is not None:
            self._log(batch.log_line())
            for warning in batch.warnings:
                self._log(tr("Avertissement : {warning}").format(warning=warning))
        if self._iso_chosen and self._settings_store is not None:
            error = self._settings_store.set_compile_iso(self.iso_check.isChecked())
            if error is not None:
                self._log(error)
        self._refresh()
        self.cancel_button.setEnabled(True)
        self.cancel_button.setFocus()

        worker = CompileWorker(job, parent=self)
        worker.progressed.connect(self._on_progress)
        worker.reported.connect(self._on_reported)
        worker.crashed.connect(self._on_crashed)
        self._worker = worker
        worker.start()
        self._clock.start()
        self._update_times()
        return True

    def _get_thumbnails(self) -> ThumbnailBatch:
        """The pictures of the buttons that show a video, got one at a time in a worker thread
        behind a dialog that can stop them (``OperationCancelled``: the user did).

        The menus are drawn after, in this thread, from these pictures: the renderer never runs
        ffmpeg. The dialog stays in its setup state, and cannot be closed meanwhile.
        """
        self._extracting = True
        try:
            return run_task(
                self,
                tr("Extraction des vignettes…"),
                lambda context: extract_thumbnails(
                    self._project, extract=self._extract_frame, context=context
                ),
            )
        finally:
            self._extracting = False

    def request_cancel(self) -> None:
        """Requests a stop; the dialog stays open until the work stops."""
        if self._worker is None or self._phase is not Phase.RUNNING:
            return
        if self._worker.cancel_requested:
            return
        self._worker.cancel()
        self.cancel_button.setEnabled(False)
        self.step_label.setText(
            tr("Arrêt en cours… (ffmpeg est arrêté, les fichiers sont nettoyés)")
        )
        self._log(tr("Annulation demandée."))

    def wait(self, timeout_ms: int = 30_000) -> bool:
        """Waits for the end of the compilation while processing events (tests, closing)."""
        deadline = time.monotonic() + timeout_ms / 1000
        while self._phase is Phase.RUNNING and time.monotonic() < deadline:
            QGuiApplication.processEvents()
            if self._worker is not None:
                self._worker.wait(10)
        QGuiApplication.processEvents()
        return self._phase is not Phase.RUNNING

    @Slot(str, float)
    def _on_progress(self, message: str, fraction: float) -> None:
        if self._phase is not Phase.RUNNING:
            return
        if message != self._message:
            self._message = message
            self._log(message)
        if not (self._worker is not None and self._worker.cancel_requested):
            self.step_label.setText(message)
        self._fraction = max(self._fraction, fraction)
        self._show_fraction(self._fraction)
        self._update_times()

    @Slot(object)
    def _on_reported(self, report: CompileReport) -> None:
        self._finish(report)

    @Slot(str)
    def _on_crashed(self, details: str) -> None:
        self._log(details.rstrip())
        message = tr("Erreur interne pendant la compilation (détails dans le journal).")
        self._finish(CompileReport(Outcome.FAILED, message, elapsed_s=self._elapsed()))

    def _finish(self, report: CompileReport) -> None:
        self._clock.stop()
        if self._worker is not None:
            self._worker.wait()  # "run" has just emitted its last signal: it is ending
        self._phase = Phase.FINISHED
        self._report = report
        if report.outcome is Outcome.SUCCEEDED:
            self._show_fraction(1.0)
        self.progress_bar.setProperty("outcome", report.outcome.value)
        repolish(self.progress_bar)
        for warning in report.warnings:
            self._log(tr("Avertissement : {warning}").format(warning=warning))
        self._log(report.message)
        symbol, kind = {
            Outcome.SUCCEEDED: ("✓", "success"),
            Outcome.CANCELLED: ("■", None),
            Outcome.FAILED: ("✗", "error"),
        }[report.outcome]
        self.step_label.setText(
            {
                Outcome.SUCCEEDED: tr("Terminé."),
                Outcome.CANCELLED: tr("Annulé."),
                Outcome.FAILED: tr("Échec."),
            }[report.outcome]
        )
        # "Disc compiled…: <folder> — ISO image: <image>": one line per path
        self.result_label.setText(f"{symbol}  " + report.message.replace(" — ", "\n"))
        set_tone(self.result_label, kind)
        # the result takes room: where the screen holds no more, the messages give way first, down
        # to the two lines of a log that says again what the result says
        self.log_view.keep_lines(_LOG_LINES_AT_THE_END)
        self.give_way(self.result_label.sizeHint().height() + max(0, self._layout.spacing()))
        self.result_label.setVisible(True)
        self.make_room()
        self.open_button.setVisible(report.disc_dir is not None)
        succeeded = report.outcome is Outcome.SUCCEEDED and report.disc_dir is not None
        self.diagnose_button.setVisible(succeeded)
        self.retry_button.setVisible(report.outcome is not Outcome.SUCCEEDED)
        obstacle = self._burn_obstacle()
        self.burn_button.setVisible(succeeded)
        self.burn_button.setEnabled(not obstacle)
        self.burn_button.setToolTip(obstacle or self._burn_tip(report.iso is not None))
        self._update_times()
        self.setWindowTitle(tr("Compiler le disque — {name}").format(name=self._project.name))
        self._refresh()
        self.close_button.setFocus()
        self.compiled.emit(report)
        if succeeded and not obstacle and report.iso is not None and self.burn_check.isChecked():
            self.burn(auto_start=True)  # asked before the compilation: it burns the image
        else:
            QApplication.alert(self, 0)  # it can take long: the window may be left aside

    # ------------------------------------------------------------------ display
    def _show_fraction(self, fraction: float) -> None:
        value = round(fraction * _STEPS)
        self.progress_bar.setValue(value)
        percent = format_decimal(value / 10, 1)
        self.progress_bar.setFormat(tr("{percent} %").format(percent=percent))
        self.percent_label.setText(self.progress_bar.format())
        if self._phase is Phase.RUNNING:
            self.setWindowTitle(
                tr("{percent} % — Compilation de {name}").format(
                    percent=percent, name=self._project.name
                )
            )

    def _update_times(self) -> None:
        if not self._started:
            return
        elapsed = self._elapsed() if self._phase is Phase.RUNNING else self._final_elapsed()
        text = tr("Écoulé : {duration}").format(duration=format_duration(elapsed))
        if self._phase is Phase.RUNNING and 0.01 <= self._fraction < 1.0:
            remaining = elapsed * (1.0 - self._fraction) / self._fraction
            text += " · " + tr("restant estimé : {duration}").format(
                duration=format_duration(remaining)
            )
        self.time_label.setText(text)

    def _elapsed(self) -> float:
        return time.monotonic() - self._started if self._started else 0.0

    def _final_elapsed(self) -> float:
        return self._report.elapsed_s if self._report is not None else self._elapsed()

    def _log(self, text: str) -> None:
        stamp = format_duration(self._elapsed()) if self._started else "0:00"
        self.log_view.appendPlainText(f"[{stamp}] {text}")
        _LOG.info("[%s] %s", stamp, text)  # the journal keeps what the dialog showed

    # ------------------------------------------------------------------ buttons
    def _browse_folder(self) -> None:
        chosen = self.choose_folder(Path(self.folder_edit.text().strip() or Path.home()))
        if chosen is not None:
            self.folder_edit.setText(str(chosen))

    def _browse_iso(self) -> None:
        chosen = self.choose_iso(Path(self.iso_edit.text().strip() or Path.home()))
        if chosen is not None:
            self.iso_edit.setText(str(chosen))

    def _open_result(self) -> None:
        report = self._report
        if report is None or report.disc_dir is None:
            return
        target = report.disc_dir
        if report.iso is not None and report.iso.path.parent == target.parent:
            target = target.parent  # the folder that contains the disc and its image
        self.open_folder(target)

    def _burn_tip(self, has_image: bool) -> str:
        """What the Burn button does, on the discs that take the disc just compiled."""
        if self._project.disc.disc_type.avchd:
            if has_image:
                return tr("Graver l'image ISO du disque sur un DVD enregistrable")
            return tr(
                "Graver le dossier du disque sur un DVD enregistrable : BDStyler en écrit "
                "d'abord l'image ISO, puis l'efface"
            )
        if has_image:
            return tr("Graver l'image ISO du disque sur un BD-R ou un BD-RE")
        return tr(
            "Graver le dossier du disque sur un BD-R ou un BD-RE : BDStyler en écrit "
            "d'abord l'image ISO, puis l'efface"
        )

    def _burn_obstacle(self) -> str:
        """Why the disc just compiled cannot be burned from here; empty: it can."""
        if self._draft:
            return tr("Disque compilé en mode brouillon : non conforme, à ne pas graver.")
        return ""

    def burn(self, *, auto_start: bool = False) -> bool:
        """Opens the burn dialog on the disc just compiled: its ISO image, or, when none was
        made, its folder (BDStyler writes the image of that one itself, burns it, and erases
        it). ``auto_start``: the burn starts by itself if a disc to burn is in the drive. Where
        BDStyler burns nothing itself, the image is handed to the burning tool of the system;
        a folder cannot be, and the reason is said.

        ``False``: nothing was opened (nothing to burn, no tool, or the user declined).
        """
        report = self._report
        if report is None or self._burn_obstacle():
            return False
        source = report.iso.path if report.iso is not None else report.disc_dir
        if source is None:
            return False
        backend = self.burn_backend()
        if backend is None:
            if report.iso is None:
                self.burner.refuse_folder()
                return False
            tool = self.burner.burn(source)
            if tool is None:
                return False
            message = handed_over(tool)
            self._log(message)
            self.step_label.setText(message)
            return True
        previous = self.burn_dialog
        if previous is not None and isValid(previous):
            previous.deleteLater()  # dialog of a previous burn, already closed
        dialog = BurnDialog(
            source,
            backend=backend,
            auto_start=auto_start,
            settings=self._settings_store,
            parent=self,
        )
        dialog.system_burner = self.burner
        dialog.burned.connect(self._on_burned)
        self.burn_dialog = dialog
        dialog.open()
        return True

    def is_burning(self) -> bool:
        """A burn started from here is in progress."""
        dialog = self.burn_dialog
        return dialog is not None and isValid(dialog) and dialog.is_running()

    @Slot(object)
    def _on_burned(self, report: BurnReport) -> None:
        self._log(report.summary())
        self.step_label.setText(report.summary())

    def _request_diagnosis(self) -> None:
        report = self._report
        if report is None or report.disc_dir is None:
            return
        self.accept()
        self.diagnosis_requested.emit(report.disc_dir)

    def _request_videos(self) -> None:
        self.accept()
        self.videos_requested.emit()

    def _request_retry(self) -> None:
        self.accept()
        self.retry_requested.emit(self)

    def take_over(self, earlier: CompileDialog) -> None:
        """The outputs and the boxes chosen in ``earlier``, which this dialog tries again; the
        rest is in the project. A disc folder written to since (when the image fails, the disc
        is kept) gives way to a free one beside it, and an image path that cannot be used any
        more to this dialog's own, as does what lay in the folder chosen for the discs if that
        folder is gone since (a drive unplugged).
        """
        self._numbered.update(earlier._numbered)
        self.draft_check.setChecked(earlier.draft_check.isChecked())
        self.iso_check.setChecked(earlier.iso_check.isChecked())
        self.burn_check.setChecked(earlier.burn_check.isChecked())
        own_folder, own_image = self.folder_edit.text(), self.iso_edit.text()
        gone = self._missing_default if earlier._missing_default is None else None
        for edit, before in (
            (self.folder_edit, earlier.folder_edit),
            (self.iso_edit, earlier.iso_edit),
        ):
            if gone is None or not Path(before.text().strip()).is_relative_to(gone):
                edit.setText(before.text())
        chosen = self.settings()
        if check_outputs(replace(chosen, iso_path=None)):  # the folder alone
            self._move_beside(chosen.disc_dir)
        if check_outputs(self.settings()):
            self.iso_edit.setText(own_image)
        if check_outputs(self.settings()):
            self.folder_edit.setText(own_folder)
        if self.iso_edit.text() == str(earlier._proposed_iso):
            self._proposed_iso = earlier._proposed_iso  # BDStyler's own still: the star moves it

    def _move_beside(self, folder: Path) -> None:
        """A free disc folder beside ``folder``, numbered after it; an image named like
        ``folder`` follows it.
        """
        # A NAME_2 that a dialog proposed goes on from NAME. Any other number is part of the name
        # (a year, the volume name "Serie 2"): the new number comes after it
        name = self._numbered.get(folder, folder.name)
        free, image = self._suggest(folder.parent, name or disc_label(self._project))
        self.folder_edit.setText(str(free))
        if Path(self.iso_edit.text().strip()) == folder.parent / f"{folder.name}.iso":
            self.iso_edit.setText(str(image))

    def _suggest(self, base: Path, name: str) -> tuple[Path, Path]:
        """``suggest_outputs``, noting the name of a folder that it had to number."""
        disc_dir, iso_path = suggest_outputs(base, name)
        if disc_dir.name != name:
            self._numbered[disc_dir] = name
        return disc_dir, iso_path

    def _choose_folder_box(self, start: Path) -> Path | None:
        chosen = QFileDialog.getExistingDirectory(
            self,
            tr("Dossier du disque (vide ou nouveau)"),
            dialog_start(VIDEOS, current=str(start.parent)),
        )
        if not chosen:
            return None
        folder = Path(chosen)
        # a non-empty folder chosen: propose to create the disc in it under its volume name
        if folder.is_dir() and any(folder.iterdir()):
            return self._suggest(folder, disc_label(self._project))[0]
        return folder

    def _choose_iso_box(self, start: Path) -> Path | None:
        chosen, _ = QFileDialog.getSaveFileName(
            self,
            tr("Image ISO"),
            dialog_start(VIDEOS, current=str(start)),
            tr("Images ISO (*.iso);;Tous les fichiers (*)"),
        )
        if not chosen:
            return None
        path = Path(chosen)
        return path if path.suffix.lower() == ".iso" else path.with_name(path.name + ".iso")

    def _show_settings_error_box(self, text: str) -> None:
        QMessageBox.warning(self, tr("Préférences"), text)

    # ------------------------------------------------------------------ closing
    def _confirm_cancel_box(self) -> bool:
        answer = QMessageBox.question(
            self,
            tr("Compilation en cours"),
            tr("Interrompre la compilation ? Les fichiers déjà écrits seront supprimés."),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def preferred_size(self) -> QSize:
        """Wide as the concept drawing, tall as its content, both as the screen allows."""
        width = max(940, self.minimumWidth())
        height = max(self.outer_layout.totalHeightForWidth(width), self.sizeHint().height())
        # The list of the checks hints at the height of a list, whatever it holds: what its lines
        # lack at that width is asked for, so that they are all in view where the screen allows.
        margins = self.body_layout.contentsMargins()
        inside = width - margins.left() - margins.right()
        height += max(0, self.checks_list.height_for(inside) - self.checks_list.sizeHint().height())
        return QSize(width, height)

    def reject(self) -> None:
        """Esc, close button, "Close": during the compilation, only stopping is offered (and, while
        the pictures of the videos are got, only the dialog of that work, which stops it)."""
        if self._extracting:
            return
        if self._phase is Phase.RUNNING:
            asking = self._worker is not None and not self._worker.cancel_requested
            if asking and self.confirm_cancel():
                self.request_cancel()
            return
        super().reject()

    def closeEvent(self, event: QCloseEvent) -> None:
        # While the pictures are got, ``QDialog`` asks ``reject``, which refuses: it stays open.
        if self._phase is Phase.RUNNING:
            event.ignore()
            self.reject()
            return
        super().closeEvent(event)


# --------------------------------------------------------------------------- #
def _row(edit: QLineEdit, *buttons: QPushButton) -> QWidget:
    widget = QWidget()
    layout = QHBoxLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(edit, 1)
    for button in buttons:
        layout.addWidget(button)
    return widget


def _open_folder(path: Path) -> None:
    links.open_folder(path)
