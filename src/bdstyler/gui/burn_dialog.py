"""The "Burn the disc" dialog: the drive, its disc, the options, the progress, the stop.

BDStyler burns the image itself (:mod:`bdstyler.burn`). Two kinds of threads keep the interface
responsive, as in the "Compile disc" dialog (they are in :mod:`.burn_workers`):

* the burn, and the check of a disc, run in a **worker thread** (:class:`BurnWorker`,
  :class:`VerifyWorker`): the progress comes back as signals, and a stop goes through a
  ``threading.Event`` that the worker reads between two commands;
* the drives and the disc of the chosen one are looked at in a **short-lived thread**
  (:class:`Look`), at the opening, then every two seconds for as long as nothing burns: a
  drive that has just taken a disc can make a command wait, and the window must not. Nothing
  looks at the drive while it burns, or while a disc is checked (the dialog is *busy*, and
  ``is_running`` says so to the windows, which do not quit under it).

What is burned is an ISO image, or a **disc folder** (the one that holds ``BDMV``): the worker
writes the folder as a temporary ISO image first, which is the first part of the progress bar,
and the dialog erases the image once the burn has ended, well or not (a disc is burned from the
same image only once: "Burn another disc" writes it again). Only an image can be handed to the
tool of the system.

An image burned on a disc of the other family — a Blu-ray one on a DVD, which few players read,
an AVCHD one on a Blu-ray disc — is burned only once the user agreed
(:mod:`bdstyler.burn.image_kind`).

A BD-RE that holds data is erased only once the user agreed, in a box that names what it holds:
a burn asked before the compilation asks there too. For a folder the question comes before the
image is written; the worker looks at the disc again afterwards.

The dialog does not close during a burn: Esc or the close button first ask whether to stop it,
for a BD-R whose writing has begun is lost; a check, which writes nothing, is stopped at once.
Once a burn has ended — well or not — another disc can be burned from the same dialog.

**Copies** (:class:`~.burn_series.Series`): the same image is burned on as many discs as the
user asks, one after the other. After a copy the dialog waits for the next disc, which it burns by
itself once it is *another* than the one just burned: the drive was seen empty — the tray open —,
or the disc is of another make; the disc just burned, put back at once, is not taken for it, while
one taken out and put back after the drive was seen empty counts as another (so a BD-RE is burned
again). A BD-RE that holds data is asked about as for any burn, and not asked about again until
the disc changes. A copy that fails, a stop, the end of the series or closing the dialog end the
series.

**Checking a disc** ("Verify a disc"): the disc of the drive, burned before, is read and compared
with the image; nothing is written. It is offered for an ISO image only — the image of a folder
is gone once the disc is burned — and for a disc that holds something (a written BD-R or DVD, a
rewritable disc).

"Tool of the system…" is the other way (:mod:`.burn`): the image is handed to the burning
program of the system, for what BDStyler does not burn itself.

The burner, the speed wished and the ejection of a burn are found again at the next one, in the
preferences of the user (``settings``): never whether the disc is checked afterwards, which is
asked every time. A dialog without ``settings`` keeps nothing.

The message boxes and the system tool are replaceable attributes, so that the tests can drive
the dialog; they give it a burning backend of their own (a simulated drive).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QSize, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QCloseEvent, QGuiApplication, QKeyEvent, QResizeEvent, QShowEvent
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from bdstyler.burn import (
    Backend,
    BurnCancelled,
    BurnOptions,
    BurnReport,
    Disc,
    DiscState,
    Drive,
    VerifyReport,
    automatic_speed,
    format_speed,
    why_not_next,
)
from bdstyler.burn.image_kind import disc_mismatch, disc_version
from bdstyler.burn.job import MAX_COPIES
from bdstyler.burn.system_tool import handed_over
from bdstyler.core.folder_image import (
    TemporaryImage,
    folder_name,
    folder_problem,
    least_image_size,
    left_message,
)
from bdstyler.core.pipeline import format_duration
from bdstyler.core.settings import SettingsStore
from bdstyler.i18n import format_decimal, format_size, tr, trn
from bdstyler.tasks import BackendError

from .burn import Burner
from .burn_series import Series
from .burn_workers import BurnWorker, Look, Sight, VerifyWorker, look_at
from .design import icons
from .design.dialog import SIDE_MARGIN, ShellDialog
from .design.tokens import current
from .design.widgets import separator, set_tone
from .output_parts import (
    LogView,
    SectionHeading,
    add_boxed_row,
    align_form_labels,
    dialog_button,
    repolish,
    set_locked,
    settings_form,
)
from .qt_utils import literal_tooltip
from .screen_fit import FitScrollArea, bounded_height, settle, too_high

__all__ = ["BurnDialog", "BurnWorker", "Look", "Sight", "VerifyWorker", "look_at"]

_LOG = logging.getLogger(__name__)

#: Steps of the progress bar (0.1 %).
_STEPS = 1000
#: Milliseconds between two looks at the drive.
_LOOK_EVERY_MS = 2000
#: Milliseconds between two visits to the look in progress.
_COLLECT_EVERY_MS = 40
#: Seconds given to the look in progress to leave the drive before a burn starts.
_LOOK_PATIENCE = 10.0


def _examine(source: Path, folder: bool) -> tuple[int, str]:
    """The size of what is to be burned — the image, or the files of the folder, which the image
    holds and a little more — and why there is nothing to burn (empty: there is)."""
    if folder:
        problem = folder_problem(source)
        if problem:
            return 0, problem
        try:
            return least_image_size(source), ""
        except BackendError as exc:
            return 0, str(exc)
    try:
        size = source.stat().st_size
    except OSError:
        size = 0
    return size, "" if size > 0 else tr("L'image « {path} » est introuvable.").format(path=source)


# --------------------------------------------------------------------------- #
# Dialog
# --------------------------------------------------------------------------- #
class BurnDialog(ShellDialog):
    """Burns a disc image, or a disc folder: open it with ``open()`` (modal for its parent).

    ``image`` is the ISO image, or the folder that holds ``BDMV``; ``backend`` burns
    (:func:`bdstyler.burn.backend` gives the one of this system);
    ``auto_start``: the burn starts by itself if a disc to burn is in the drive when the
    dialog opens (a drive that is still examining its disc is waited for) — it was asked
    before the compilation; ``settings``: the preferences that remember the burner, the speed and
    the ejection of the last burn (none: the dialog remembers nothing).
    """

    #: Emitted at the end of a burn that succeeded (``BurnReport``).
    burned = Signal(object)

    def __init__(
        self,
        image: Path,
        *,
        backend: Backend,
        auto_start: bool = False,
        settings: SettingsStore | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._source = image
        self._folder = image.is_dir()
        #: What the user calls it: the name of the image, or of the folder.
        self._name = folder_name(image) if self._folder else image.absolute().name or str(image)
        self._backend = backend
        self._auto_start = auto_start
        self._settings = settings
        remembered = settings.settings if settings is not None else None
        #: The drive of the last burn: chosen at the first look, unless the user chooses another.
        self._remembered_drive = remembered.burn_drive if remembered is not None else None
        #: The size of the image, or of the files of the folder (the image is a little larger); why
        #: there is nothing to burn, if there is not.
        self._size, self._unusable = _examine(image, self._folder)
        #: The version of the disc that the image holds (:func:`disc_version`): 0200 of a
        #: Blu-ray, which a DVD takes but few players read, 0100 of an AVCHD disc, made for a DVD;
        #: None when it cannot be told.
        self._image_version = disc_version(image)
        self._mismatch_agreed = False  # to burn it on a disc of the other family
        #: The image of the folder, while it exists: made by a burn, erased when it ends.
        self._temporary: TemporaryImage | None = None
        self._drives: tuple[Drive, ...] = ()
        self._disc: Disc | None = None
        self._problem = ""  # why the disc could not be looked at
        # the speed wished by the user (the last burn's, until another is chosen); None: automatic
        self._wanted_speed = remembered.burn_speed if remembered is not None else None
        self._speed_kind = ""  # the kind of disc that the speeds listed are those of
        self._look: Look | None = None  # the look in progress
        self._look_again: bool | None = None  # a look is wanted after the one in progress
        self._looked = False  # a first look came back
        self._worker: BurnWorker | VerifyWorker | None = None
        self._busy = False  # a burn, or the check of a disc, is in progress
        self._folded = False  # the settings are folded away while it runs (a small screen)
        self._verifying = False  # ... and it is the check
        self._series: Series | None = None  # the copies being burned; None: no series
        self._asking = False  # a question before the burn is being asked
        self._rewritable = False  # the disc being burned is a BD-RE
        self._started = 0.0
        self._step = ""
        self._logged = ""  # the last line of the log
        self._burns = 0  # burns that succeeded here
        #: The last burn that succeeded here.
        self.report: BurnReport | None = None

        # Extension points: replaced by the tests to avoid modal boxes and system programs.
        self.confirm_cancel: Callable[[], bool] = self._confirm_cancel_box
        #: Asks whether what the disc holds may be erased.
        self.confirm_overwrite: Callable[[Disc], bool] = self._confirm_overwrite_box
        #: Asks whether an image may be burned on a disc of the other family, after what it is told.
        self.confirm_mismatch: Callable[[str], bool] = self._confirm_mismatch_box
        #: Hands the image to the burning tool of the system (its attributes are replaceable).
        self.system_burner = Burner(self)

        self.setObjectName("burnDialog")
        self.setWindowTitle(self._idle_title())
        self.setMinimumWidth(640)
        self._build()
        if remembered is not None:
            self.eject_check.setChecked(remembered.burn_eject)
        self._refresh()

        self._look_timer = QTimer(self)
        self._look_timer.setSingleShot(True)
        self._look_timer.setInterval(_LOOK_EVERY_MS)
        self._look_timer.timeout.connect(self._look_in_turn)
        self._collect_timer = QTimer(self)
        self._collect_timer.setInterval(_COLLECT_EVERY_MS)
        self._collect_timer.timeout.connect(self._collect)
        self._clock = QTimer(self)
        self._clock.setInterval(1000)
        self._clock.timeout.connect(self._update_time)
        self._shown = QTimer(self)  # the room that the dialog needs, once it is shown
        self._shown.setSingleShot(True)
        self._shown.timeout.connect(self._make_room)

    # ------------------------------------------------------------------ construction
    def _build(self) -> None:
        # tight: at the end of a burn from a folder, all of it must still fit a 752 px screen
        layout = self.body_layout
        layout.setContentsMargins(24, 10, 24, 10)
        layout.setSpacing(6)

        card = QFrame()
        card.setObjectName("imageCard")
        card_row = QHBoxLayout(card)
        card_row.setContentsMargins(12, 6, 12, 6)
        card_row.setSpacing(10)
        picture = QLabel()
        kind = "folder_disc" if self._folder else "disc"
        picture.setPixmap(icons.pixmap(kind, current().link, 20, self.devicePixelRatioF()))
        card_row.addWidget(picture)
        if self._folder:
            text = tr("Dossier : {name} (≈ {size}, image ISO temporaire)")
        else:
            text = tr("Image : {name} ({size})")
        self.image_label = QLabel(text.format(name=self._name, size=format_size(self._size, 2)))
        self.image_label.setTextFormat(Qt.TextFormat.PlainText)  # a name, not markup
        self.image_label.setToolTip(literal_tooltip(str(self._source)))
        card_row.addWidget(self.image_label, 1)
        layout.addWidget(card)
        self.folder_note = QLabel(
            tr(
                "Le dossier est d'abord écrit en image ISO dans un dossier temporaire, effacé à "
                "la fin de la gravure : il faut de la place pour une image entière, et la "
                "gravure ne commence qu'une fois l'image écrite (plusieurs minutes pour un "
                "disque plein)."
            )
        )
        self.folder_note.setWordWrap(True)
        self.folder_note.setTextFormat(Qt.TextFormat.PlainText)  # a reason may quote a path
        self.folder_note.setVisible(self._folder)
        if self._folder and self._unusable:  # the reason must be seen, not found in a tooltip
            self.folder_note.setText(self._unusable)
            set_tone(self.folder_note, "error")
        layout.addWidget(self.folder_note)

        # The choices before a burn: they scroll where the screen is too short (screen_fit), and
        # fold away while it runs.
        settings = QWidget()
        settings_layout = QVBoxLayout(settings)
        settings_layout.setContentsMargins(0, 0, 0, 0)
        settings_layout.setSpacing(layout.spacing())

        settings_layout.addWidget(SectionHeading(tr("Graveur")))
        drive_holder = QWidget()
        drive_form = settings_form(drive_holder)
        self.drive_combo = QComboBox()
        self.refresh_button = dialog_button(tr("Actualiser"))
        self.refresh_button.setToolTip(tr("Chercher à nouveau les graveurs de la machine"))
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.addWidget(self.drive_combo, 1)
        row_layout.addWidget(self.refresh_button)
        add_boxed_row(drive_form, tr("Graveur :"), row, self.drive_combo)
        self.disc_label = QLabel(tr("Recherche des graveurs…"))
        self.disc_label.setWordWrap(True)
        self.disc_label.setTextFormat(Qt.TextFormat.PlainText)  # the name of the disc
        drive_form.addRow(tr("Disque :"), self.disc_label)
        settings_layout.addWidget(drive_holder)
        settings_layout.addWidget(separator())

        settings_layout.addWidget(SectionHeading(tr("Options")))
        options = QWidget()
        grid = QGridLayout(options)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(6)
        self.speed_combo = QComboBox()
        self.speed_combo.setToolTip(
            tr(
                "Automatique : la vitesse la plus rapide jusqu'à 2× sur un Blu-ray et 4× sur un "
                "DVD (2× sous macOS), la plus sûre ; les autres sont celles que le graveur "
                "annonce pour ce disque"
            )
        )
        speed_label = QLabel(tr("Vitesse :"))
        speed_label.setBuddy(self.speed_combo)
        self.copies_spin = QSpinBox()
        self.copies_spin.setRange(1, MAX_COPIES)
        copies_label = QLabel(tr("Copies :"))
        copies_label.setProperty("role", "muted")
        copies_label.setBuddy(self.copies_spin)
        for column, widget in enumerate(
            (speed_label, self.speed_combo, copies_label, self.copies_spin)
        ):
            grid.addWidget(widget, 0, column)
        grid.setColumnStretch(1, 1)
        self.verify_check = QCheckBox(tr("Vérifier le disque après la gravure"))
        self.verify_check.setChecked(True)
        self.verify_check.setToolTip(
            tr("Le disque gravé est relu en entier et comparé à l'image, octet par octet")
        )
        self.eject_check = QCheckBox(tr("Éjecter le disque à la fin"))
        self.eject_check.setChecked(True)
        checks = QHBoxLayout()
        checks.setSpacing(20)
        checks.addWidget(self.verify_check)
        checks.addWidget(self.eject_check)
        checks.addStretch(1)
        # from the left edge, under the labels: "Comprobar el disco después de la grabación" and
        # the ejection side by side are the widest row of the dialog
        grid.addLayout(checks, 1, 0, 1, 4)
        align_form_labels(drive_form, extra=(speed_label,))
        settings_layout.addWidget(options)
        self._fill_speeds(())

        # The two ways around the burn itself, in the body: with the buttons of the footer, the
        # footer asked for more than the 640 px of the dialog in German, Spanish and Italian.
        self.system_button = dialog_button(tr("Outil du système…"))
        self.system_button.setToolTip(
            tr(
                "L'outil de gravure du système grave une image ISO : un dossier ne peut pas lui "
                "être confié d'ici. Compilez le disque avec son image ISO, ou utilisez « "
                "bdstyler-cli burn --system-tool »."
            )
            if self._folder
            else tr(
                "Confier plutôt l'image à l'outil de gravure du système : pour un autre disque, "
                "ou un graveur que BDStyler ne voit pas"
            )
        )
        self.verify_button = dialog_button(tr("Vérifier un disque"))
        tools = QHBoxLayout()
        tools.setSpacing(10)
        tools.addWidget(self.system_button)
        tools.addWidget(self.verify_button)
        tools.addStretch(1)
        settings_layout.addLayout(tools)

        self.note_label = QLabel(
            tr(
                "BDStyler grave les BD-R et BD-RE, et les DVD (expérimental). Un disque qui ne "
                "s'écrit qu'une fois (BD-R, DVD±R) ne se reprend pas dès que l'écriture a "
                "commencé ; un BD-RE ou un DVD±RW peut être gravé à nouveau."
            )
        )
        self.note_label.setObjectName("burnNote")
        self.note_label.setWordWrap(True)
        settings_layout.addWidget(self.note_label)
        self._settings_area = FitScrollArea(settings)
        layout.addWidget(self._settings_area)

        self.progress_box = QWidget()
        progress_layout = QVBoxLayout(self.progress_box)
        progress_layout.setContentsMargins(0, 0, 0, 0)
        progress_layout.setSpacing(6)
        progress_layout.addWidget(SectionHeading(tr("Progression")))
        self.progress_card = progress_card = QFrame()
        progress_card.setObjectName("progressCard")
        in_card = QVBoxLayout(progress_card)
        in_card.setContentsMargins(12, 8, 12, 8)
        in_card.setSpacing(4)
        step_row = QHBoxLayout()
        self.step_label = QLabel("")
        self.step_label.setObjectName("stepLabel")
        self.step_label.setWordWrap(True)
        self.step_label.setTextFormat(Qt.TextFormat.PlainText)
        self.percent_label = QLabel("")
        self.percent_label.setObjectName("percentLabel")
        step_row.addWidget(self.step_label, 1)
        step_row.addWidget(self.percent_label, 0, Qt.AlignmentFlag.AlignTop)
        in_card.addLayout(step_row)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, _STEPS)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("0,0 %")
        self.time_label = QLabel("")
        self.time_label.setObjectName("timeLabel")
        # in the progress, which the screen always shows while it burns, unlike the settings
        self.safety_label = QLabel(
            tr("Pendant la gravure, ne débranchez pas le graveur et laissez l'ordinateur allumé.")
        )
        self.safety_label.setObjectName("burnSafetyNote")
        self.safety_label.setWordWrap(True)
        self.safety_label.setVisible(False)
        self.log_view = LogView(84)
        for widget in (self.progress_bar, self.time_label, self.safety_label, self.log_view):
            in_card.addWidget(widget)
        progress_layout.addWidget(progress_card, 1)
        self.progress_box.setVisible(False)
        layout.addWidget(self.progress_box, 1)

        self.result_label = QLabel("")
        self.result_label.setObjectName("resultLabel")
        self.result_label.setWordWrap(True)
        self.result_label.setTextFormat(Qt.TextFormat.PlainText)  # a failure quotes paths
        self.result_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.result_label.setVisible(False)
        layout.addStretch(0)  # nothing spreads in a dialog made taller while idle
        self._place_result(below=False)

        self.footer_layout.setContentsMargins(SIDE_MARGIN, 10, SIDE_MARGIN, 10)
        self.close_button = dialog_button(tr("Fermer"))
        self.cancel_button = dialog_button(tr("Arrêter la gravure"), "danger")
        self.cancel_button.setVisible(False)  # while it burns, or a series waits for its next disc
        self.burn_button = dialog_button(tr("Graver"), "primary", "disc_burn")
        self.burn_button.setDefault(True)
        self.footer_layout.addStretch(1)
        self.add_footer(self.cancel_button, self.close_button, self.burn_button)

        self.drive_combo.currentIndexChanged.connect(self._drive_chosen)
        self.speed_combo.currentIndexChanged.connect(self._speed_chosen)
        self.refresh_button.clicked.connect(self._refresh_drives)
        self.copies_spin.valueChanged.connect(self._refresh)
        self.system_button.clicked.connect(self.use_system_tool)
        self.verify_button.clicked.connect(self.verify)
        self.burn_button.clicked.connect(self.start)
        self.cancel_button.clicked.connect(self.request_cancel)
        self.close_button.clicked.connect(self.reject)

    def _place_result(self, *, below: bool) -> None:
        """The result of a burn or of a check above its progress, where it is looked for first;
        ``below`` it while a series waits, where the next disc asked for comes first."""
        layout = self.body_layout
        layout.removeWidget(self.result_label)
        position = layout.indexOf(self.progress_box)
        layout.insertWidget(position + 1 if below else position, self.result_label)

    # ------------------------------------------------------------------ state
    def is_running(self) -> bool:
        """A burn, or the check of a disc, is in progress: the windows do not quit under it."""
        return self._busy

    def is_checking(self) -> bool:
        """The check of a disc is in progress, not a burn: nothing is being written."""
        return self._busy and self._verifying

    def is_looking(self) -> bool:
        """A look at the drive is in progress."""
        return self._look is not None

    def drive(self) -> Drive | None:
        """The drive chosen in the list."""
        index = self.drive_combo.currentIndex()
        return self._drives[index] if 0 <= index < len(self._drives) else None

    def disc(self) -> Disc | None:
        """The disc of the chosen drive, as the last look saw it."""
        return self._disc

    def options(self) -> BurnOptions:
        speed = self.speed_combo.currentData()
        return BurnOptions(
            speed=speed if isinstance(speed, int) else None,
            verify=self.verify_check.isChecked(),
            eject=self.eject_check.isChecked(),
        )

    def obstacle(self) -> str:
        """Why the burn cannot start now; empty: it can."""
        if self._unusable:
            return self._unusable
        if self.drive() is None:
            return tr("Aucun graveur n'a été trouvé.")
        if self._disc is None:
            return self._problem or tr("Le disque du graveur n'a pas encore été examiné.")
        obstacle = self._disc.obstacle(self._size)
        series = self._series
        if not obstacle and series is not None and series.waiting and not series.changed:
            return why_not_next(self._disc) or ""  # it may be the disc that was just burned
        return obstacle or ""

    def verify_obstacle(self) -> str:
        """Why a disc cannot be checked now; empty: it can. The disc has to hold something — a disc
        that was written, a rewritable one — and the image has to be there: that of a folder is
        erased once the disc is burned."""
        disc = self._disc
        if self._folder:
            return tr(
                "Le disque gravé depuis un dossier se compare à l'image temporaire, effacée après "
                "la gravure : cochez « Vérifier le disque après la gravure », ou vérifiez-le à "
                "partir d'une image ISO."
            )
        if self._unusable:
            return self._unusable
        if self.drive() is None:
            return tr("Aucun graveur n'a été trouvé.")
        if disc is None:
            return self._problem or tr("Le disque du graveur n'a pas encore été examiné.")
        if disc.state is DiscState.UNKNOWN:
            return tr(
                "macOS ne relit pas un disque sans le graver : « Vérifier le disque après la "
                "gravure » le fait pendant la gravure."
            )
        if disc.state is DiscState.BLANK:
            return tr("Le disque du graveur est vierge : il n'y a rien à vérifier.")
        if disc.state in (DiscState.NOT_BLANK, DiscState.OVERWRITABLE) and not disc.reserved:
            return ""
        return disc.describe()

    @property
    def _waiting(self) -> bool:
        """A series waits for the disc of its next copy."""
        return self._series is not None and self._series.waiting

    def _unknown(self) -> bool:
        """The system does not say what the disc is (macOS): there is no telling that a disc was
        changed."""
        return self._disc is not None and self._disc.state is DiscState.UNKNOWN

    def _copies(self) -> int:
        """The discs of the series that starts now."""
        return 1 if self._unknown() else self.copies_spin.value()

    def _refresh(self) -> None:
        """Enables what must be enabled depending on what burns and on what the drive holds."""
        idle = not self._busy
        waiting = self._waiting
        set_locked(self._settings_area, not idle or waiting)
        # between two copies, what is asked of the user stands out
        for part in (self.progress_card, self.step_label):
            if bool(part.property("waiting")) != waiting:
                part.setProperty("waiting", waiting)
                repolish(part)
        for widget in (self.refresh_button, self.speed_combo, self.verify_check, self.eject_check):
            widget.setEnabled(idle)
        self._settings_area.setVisible(idle or not self._folded)
        self.drive_combo.setEnabled(idle and not waiting)  # the copies are burned on one drive
        self.copies_spin.setEnabled(idle and not waiting and not self._unknown())
        self.copies_spin.setToolTip(
            tr(
                "Le système ne dit pas si le disque a été changé (macOS) : les copies se font "
                "l'une après l'autre, en relançant la gravure."
            )
            if self._unknown()
            else tr(
                "Nombre de disques gravés l'un après l'autre à partir de la même image : le "
                "graveur éjecte chaque disque, et la gravure reprend d'elle-même quand le "
                "suivant est inséré"
            )
        )
        self.eject_check.setToolTip(
            tr("Entre deux copies, le disque est toujours éjecté : ce choix vaut pour la dernière.")
            if self._copies() > 1
            else ""
        )
        self.system_button.setEnabled(idle and not self._folder)
        reason = self.verify_obstacle()
        self.verify_button.setVisible(not waiting)  # the disc to come is the one to burn
        self.verify_button.setEnabled(idle and not reason)
        self.verify_button.setToolTip(  # a reason may quote the path of the image
            literal_tooltip(reason)
            if reason
            else tr("Relit le disque du graveur et le compare à l'image, sans rien écrire")
        )
        obstacle = self.obstacle()
        self.burn_button.setVisible(idle)
        self.burn_button.setEnabled(idle and not obstacle)
        self.burn_button.setToolTip(literal_tooltip(obstacle))
        self.burn_button.setText(self._burn_text())
        self.cancel_button.setVisible(self._busy or waiting)
        if waiting:  # nothing burns: stopping is giving up the next copies
            self.cancel_button.setEnabled(True)
        self.cancel_button.setText(self._cancel_text())
        self.close_button.setEnabled(idle)
        self._make_room()

    def _burn_text(self) -> str:
        series = self._series
        if series is not None and series.waiting:
            return tr("Graver la copie {number} sur {total}").format(
                number=series.number, total=series.copies
            )
        return tr("Graver un autre disque") if self._burns else tr("Graver")

    def _cancel_text(self) -> str:
        if self._verifying:
            return tr("Arrêter la vérification")
        return tr("Arrêter la gravure") if self._busy else tr("Arrêter la série")

    def _make_room(self, *, roomy: bool = False) -> None:
        """Gives the dialog the height that what it shows needs at its width.

        Qt gives a window the smallest size of its layout, which it computes without the lines
        that a wrapped text takes at the width of the window: the progress box, which appears
        with the burn, was given too little room and its bottom was cut. ``roomy``: a part has
        just appeared, and the dialog grows to the height that its content prefers — no taller
        than the screen unless its content asks for it, and moved up to stay on it; it never
        shrinks by itself.
        """
        layout = self.outer_layout
        # what has just changed inside a box reaches the layout of the dialog through posted
        # events: they are delivered first, as QWidget.adjustSize does
        QCoreApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest.value)
        layout.activate()
        settle(self)  # the settings scroll only where the screen is short
        layout.activate()
        width = self.width()
        # The second is the one that counts where wrapped texts are in view; where none is left
        # outside the settings (the scroll area that holds them asks for no lines), it is the
        # first that gives the minimum.
        # (never more than the screen holds: a message of a tool that fails is as long as it is,
        # and the buttons stay in reach)
        self.setMinimumHeight(
            bounded_height(
                self,
                max(layout.totalMinimumSize().height(), layout.totalMinimumHeightForWidth(width)),
            )
        )
        if roomy:
            asked = layout.totalHeightForWidth(width)
            if asked < 0:  # no wrapped text in view: what the layout prefers
                asked = layout.totalSizeHint().height()
            if self.log_view.isVisibleTo(self):
                asked += self.log_view.comfort()  # the log is roomy: its hint is its minimum
            wanted = bounded_height(self, asked)
            if wanted > self.height():
                self.resize(width, wanted)
            self.keep_inside()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._make_room()  # a wrapped text takes another number of lines at another width

    # ------------------------------------------------------------------ the drives
    def header_decided(self) -> None:
        # the minimum worked out when the dialog was built counted the room of the header
        self._make_room()

    def preferred_size(self) -> QSize:
        """What the content asks for at the width of the concept drawing."""
        return QSize(720, self.outer_layout.totalHeightForWidth(720))

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        # The minimum of the dialog was worked out before it was shown, when the lines that its
        # wrapped texts take were not known: it is worked out again now, not only when the first
        # look at the drive ends (which may take a while), or on a short screen the end of the
        # settings would be cut until then, with no bar to reach it.
        self._shown.start(0)
        if not self._looked and self._look is None:
            self.look(list_drives=True)

    def look(self, *, list_drives: bool = False) -> None:
        """Looks at the disc of the chosen drive — and at the drives of the machine when
        ``list_drives`` — without blocking the window; never while the drive is in use."""
        if self._busy:
            return
        if self._look is not None:  # one look at a time: this one follows
            self._look_again = bool(self._look_again) or list_drives
            return
        self._look_timer.stop()
        self._look = Look(
            self._backend, self.drive(), list_drives=list_drives, prefer=self._remembered_drive
        )
        self._collect_timer.start()

    def _collect(self) -> None:
        """Takes what the look in progress found, if it has ended."""
        look = self._look
        if look is None:
            self._collect_timer.stop()
        elif look.sight is not None:
            self._collect_timer.stop()
            self._look = None
            self._on_seen(look.sight)

    def _look_in_turn(self) -> None:
        if self.isVisible():
            self.look()

    def _refresh_drives(self) -> None:
        self.drive_combo.setPlaceholderText("")
        self.disc_label.setText(tr("Recherche des graveurs…"))
        self.look(list_drives=True)

    def _drive_chosen(self) -> None:
        if self._busy:
            return
        self._forget_disc(tr("Examen du disque…") if self.drive() is not None else "")
        self._fill_speeds(())
        self._refresh()
        self.look()

    def _speed_chosen(self) -> None:
        speed = self.speed_combo.currentData()
        self._wanted_speed = speed if isinstance(speed, int) else None

    def _forget_disc(self, text: str = "") -> None:
        """What the drive holds is not known any more; ``text`` is shown in its place."""
        self._disc = None
        self._problem = ""
        self.disc_label.setText(text)
        set_tone(self.disc_label, None)

    def _on_seen(self, sight: Sight) -> None:
        self._looked = True
        if sight.drives is not None:
            self._fill_drives(sight.drives, sight.drive)
        chosen = self.drive()
        next_disc = False
        if chosen is None:
            self.drive_combo.setPlaceholderText(tr("Aucun graveur"))
            self._forget_disc(
                tr("Aucun graveur n'a été trouvé. Branchez-en un, puis cliquez sur « Actualiser ».")
            )
            set_tone(self.disc_label, "error")
            self._fill_speeds(())
        elif sight.drive is not None and sight.drive.address == chosen.address:
            self._show_disc(sight.disc, sight.problem)
            next_disc = self._is_next_disc(sight)
        self._refresh()
        again, self._look_again = self._look_again, None
        if again is not None:
            self.look(list_drives=again)
        else:
            self._look_timer.start()
        if self._auto_start and not self._settling():
            self._auto_start = False  # once: what the first look of a settled drive finds decides
            if not self.start():
                QApplication.alert(self, 0)  # the burn asked before the compilation waits
        elif next_disc and not self.obstacle():
            self._start_next_copy()

    def _start_next_copy(self) -> None:
        """The disc of the next copy is in the drive: it burns by itself. A BD-RE that holds data
        is asked about; if the erasing is refused, the disc stays untouched and another is awaited
        — the same disc is not asked about every two seconds."""
        series = self._series
        if not self.start() and series is not None:
            series.await_another()

    def _is_next_disc(self, sight: Sight) -> bool:
        """What the look found is, for a series that waits, the disc of its next copy. Every look
        of the drive of the series is told to it, whatever it shows: a change is seen in a look."""
        series = self._series
        if series is None or sight.disc is None or sight.drive is None:
            return False
        return sight.drive.address == series.drive.address and series.seen(sight.disc)

    def _settling(self) -> bool:
        """The drive is still examining the disc that it has just taken."""
        return self._disc is not None and self._disc.state is DiscState.NOT_READY

    def _fill_drives(self, drives: tuple[Drive, ...], chosen: Drive | None) -> None:
        self._drives = drives
        self.drive_combo.blockSignals(True)
        self.drive_combo.setPlaceholderText("")  # with one, the first drive is not chosen
        self.drive_combo.clear()
        for drive in drives:
            self.drive_combo.addItem(drive.label)
        if chosen is not None:
            addresses = [drive.address for drive in drives]
            if chosen.address in addresses:
                self.drive_combo.setCurrentIndex(addresses.index(chosen.address))
        self.drive_combo.blockSignals(False)

    def _show_disc(self, disc: Disc | None, problem: str) -> None:
        self._disc = disc
        self._problem = problem if disc is None else ""
        if disc is None:
            self.disc_label.setText(problem)
            set_tone(self.disc_label, "error")
            self._fill_speeds(())
            return
        obstacle = disc.obstacle(self._size)
        self.disc_label.setText(obstacle or disc.describe())
        burned = (DiscState.NOT_BLANK, DiscState.NO_DISC, DiscState.OVERWRITABLE)
        if self._burns and disc.state in burned and (disc.erases or obstacle):
            # the disc that has just been burned, or its empty place: nothing went wrong
            set_tone(self.disc_label, None)
        elif not obstacle:
            set_tone(self.disc_label, "warning" if disc.erases else "success")
        else:
            set_tone(self.disc_label, "error")
        self._fill_speeds(disc.speeds, disc.kind)

    def _fill_speeds(self, speeds: tuple[int, ...], kind: str = "") -> None:
        """The speeds that the drive offers for its disc of ``kind``, after "Automatic"; the
        speed that the user chose is chosen again whenever the drive offers it."""
        known = [self.speed_combo.itemData(index) for index in range(self.speed_combo.count())]
        if known and known[1:] == list(speeds) and kind == self._speed_kind:
            return
        self._speed_kind = kind
        chosen = self._wanted_speed
        self.speed_combo.blockSignals(True)
        self.speed_combo.clear()
        careful = automatic_speed(speeds, kind)
        if careful is None:
            self.speed_combo.addItem(tr("Automatique"), None)
        else:
            self.speed_combo.addItem(
                tr("Automatique ({speed})").format(speed=format_speed(careful, kind)), None
            )
        for speed in speeds:
            self.speed_combo.addItem(format_speed(speed, kind), speed)
        index = self.speed_combo.findData(chosen) if isinstance(chosen, int) else 0
        self.speed_combo.setCurrentIndex(max(0, index))
        self.speed_combo.blockSignals(False)

    def stop_looking(self, patience: float = 0.0) -> None:
        """What a look in progress finds is dropped, and no other look starts by itself: the
        dialog can burn, or go. ``patience``: seconds given to the look in progress to leave
        the drive."""
        self._look_timer.stop()
        self._collect_timer.stop()
        self._look_again = None
        look, self._look = self._look, None
        if look is not None and patience > 0:
            look.join(patience)

    # ------------------------------------------------------------------ the burn
    def start(self) -> bool:
        """Starts the burn — of the next copy, when a series waits for it — in a worker thread;
        ``False``: it cannot start now, or the user did not agree to erase the disc."""
        drive = self.drive()
        if self._busy or self._asking or drive is None or self.obstacle():
            return False
        self.stop_looking(_LOOK_PATIENCE)  # nothing else talks to the drive while it burns
        disc = self._disc
        series = self._series or Series(self._copies(), drive)
        options = self.options()
        if not series.last:
            options = replace(options, eject=True)  # the next disc is to be put in its place
        warning = disc_mismatch(self._image_version, disc.kind) if disc is not None else ""
        if warning and not self._mismatch_agreed:
            QApplication.alert(self, 0)  # a burn that starts by itself waits for the answer
            self._asking = True
            try:
                self._mismatch_agreed = self.confirm_mismatch(warning)
            finally:
                self._asking = False
            if not self._mismatch_agreed:
                self._look_timer.start()
                return False
        if disc is not None and disc.erases:
            QApplication.alert(self, 0)  # a burn that starts by itself waits for the answer
            self._asking = True
            try:
                agreed = self.confirm_overwrite(disc)
            finally:
                self._asking = False
            if not agreed:
                self._look_timer.start()
                return False
            options = replace(options, overwrite=True)
        self._series = series
        series.start()
        if series.number == 1:
            self._remember(drive)
        self._rewritable = disc is not None and disc.rewritable
        self._begin(verifying=False)
        if series.several:
            self._log(
                tr("Copie {number} sur {total}.").format(number=series.number, total=series.copies)
            )
        self._log(
            tr("Gravure lancée : {image} sur {drive}").format(image=self._source, drive=drive.label)
        )
        if self._disc is not None and self._disc.ready:
            self._log(tr("Disque : {disc}").format(disc=self._disc.describe()))
        self._log(
            tr("Vitesse : {speed} — vérification : {verify} — éjection : {eject}").format(
                speed=self.speed_combo.currentText(),
                verify=tr("oui") if options.verify else tr("non"),
                eject=tr("oui") if options.eject else tr("non"),
            )
        )
        source: Path | TemporaryImage = self._source
        if self._folder:  # one image for the whole series, written by the first copy
            if self._temporary is None:
                self._temporary = TemporaryImage(self._source)
            source = self._temporary
        self._launch(
            BurnWorker(
                self._backend,
                source,
                drive,
                options,
                parent=self,
                confirmed=disc if options.overwrite else None,
            )
        )
        return True

    def verify(self) -> bool:
        """Checks the disc of the drive against the image, in a worker thread: it is read, and
        nothing is written. ``False``: it cannot be checked now."""
        drive = self.drive()
        if self._busy or self._asking or self._waiting or drive is None or self.verify_obstacle():
            return False
        self.stop_looking(_LOOK_PATIENCE)  # nothing else talks to the drive while it is read
        self._rewritable = False
        self._begin(verifying=True)
        self._log(
            tr("Vérification lancée : {image} sur {drive}").format(
                image=self._source, drive=drive.label
            )
        )
        self._launch(
            VerifyWorker(
                self._backend,
                self._source,
                drive,
                eject=self.eject_check.isChecked(),
                parent=self,
            )
        )
        return True

    def _begin(self, *, verifying: bool) -> None:
        """A burn, or a check, starts: the progress appears, and the result of the last one goes."""
        self._busy = True
        self._verifying = verifying
        self._started = time.monotonic()
        self._step = ""
        self.result_label.setVisible(False)
        self.safety_label.setVisible(not verifying)  # before the room that they need is counted
        # Where the screen holds no more, the settings, locked now, give their room to the
        # messages. First: showing a part makes the window as high as its layout asks, at once.
        extra = 0
        if not self.progress_box.isVisibleTo(self):
            extra = self.progress_box.minimumSizeHint().height() + max(
                0, self.body_layout.spacing()
            )
        self._folded = too_high(self, extra)
        self._settings_area.setVisible(not self._folded)
        self.progress_box.setVisible(True)
        self._show_outcome("")
        self._show_fraction(0.0)

    def _launch(self, worker: BurnWorker | VerifyWorker) -> None:
        """Starts ``worker``, which the dialog follows until it has ended."""
        self._refresh()
        self._make_room(roomy=True)  # the progress box has appeared
        self.cancel_button.setEnabled(True)
        # not on "Stop": a key pressed by habit, or still held, would stop the burn with no question
        self.log_view.setFocus()
        worker.progressed.connect(self._on_progress)
        worker.succeeded.connect(self._on_verified if self._verifying else self._on_succeeded)
        worker.failed.connect(self._on_failed)
        worker.stopped.connect(self._on_stopped)
        worker.crashed.connect(self._on_crashed)
        self._worker = worker
        worker.start()
        self._clock.start()
        self._update_time()

    def _remember(self, drive: Drive) -> None:
        """The burner, the speed wished — the user's, which is not always the one that the list
        shows: a disc may not offer it — and the ejection of this burn are found again at the
        next one: those of the user, not the ejection that a series imposes between its copies. A
        profile that cannot be written is no reason not to burn."""
        if self._settings is None:
            return
        error = self._settings.set_burn_choices(
            drive.key, self._wanted_speed, self.eject_check.isChecked()
        )
        if error:
            _LOG.warning("%s", error)

    def request_cancel(self) -> None:
        """Requests a stop; the dialog stays open until the drive is left in order. Between two
        copies nothing burns: the series is given up."""
        worker = self._worker
        if not self._busy:
            if self._waiting:
                self._finish("■", None, self._counted(tr("Série interrompue.")), tr("Arrêté."))
            return
        if worker is None or worker.cancel_requested:
            return
        worker.cancel()
        self.cancel_button.setEnabled(False)
        self._say_step(tr("Arrêt en cours… (le graveur termine ce qu'il a commencé)"))
        self._log(tr("Arrêt demandé."))

    def wait(self, timeout_ms: int = 30_000) -> bool:
        """Waits for the end of the burn, or of the check, and of the look in progress while
        processing events (tests, closing)."""
        deadline = time.monotonic() + timeout_ms / 1000
        while (self._busy or self._look is not None) and time.monotonic() < deadline:
            QGuiApplication.processEvents()
            if self._busy and self._worker is not None:
                self._worker.wait(10)
            elif self._look is not None:
                self._look.join(0.01)
                self._collect()
        QGuiApplication.processEvents()
        return not self._busy and self._look is None

    @Slot(str, float)
    def _on_progress(self, message: str, fraction: float) -> None:
        if not self._busy:
            return
        step = message.split(":", 1)[0]  # "Burning: 12 MB of 300 MB": the step is "Burning"
        if step != self._step:
            self._step = step
            self._log(message)
        if not (self._worker is not None and self._worker.cancel_requested):
            self._say_step(message)
        self._show_fraction(fraction)

    @Slot(object)
    def _on_succeeded(self, report: BurnReport) -> None:
        self.report = report
        self._burns += 1
        series = self._series
        more = series is not None and series.burned(report)
        tone = "success" if report.closed and report.verified is not False else None
        text = f"{report.summary()}\n{report.duration()}"
        if report.ejected:
            text += "\n" + tr("Le disque a été éjecté.")
        step = tr("Terminé.")
        if series is not None and series.several:
            if more:
                step = self._next_disc_step(series, report)
            elif series.done == series.copies:
                text += "\n" + trn(
                    "{count} copie gravée.", "{count} copies gravées.", series.done
                ).format(count=series.done)
            else:  # the drive did not close the disc: the series stops
                text = self._counted(text)
        self._finish("✓", tone, text, step, more=more)
        self._show_fraction(1.0)
        self.burned.emit(report)

    @staticmethod
    def _next_disc_step(series: Series, report: BurnReport) -> str:
        """What is asked of the user between two copies."""
        if report.ejected:
            step = tr("Insérez le disque suivant : copie {number} sur {total}")
        else:
            step = tr(
                "Retirez le disque gravé, puis insérez le suivant : copie {number} sur {total}"
            )
        return step.format(number=series.number, total=series.copies)

    @Slot(object)
    def _on_verified(self, report: VerifyReport) -> None:
        text = f"{report.summary()}\n{report.duration()}"
        if report.ejected:
            text += "\n" + tr("Le disque a été éjecté.")
        self._finish("✓", "success", text, tr("Terminé."))
        self._show_fraction(1.0)

    @Slot(str, bool)
    def _on_failed(self, message: str, written: bool) -> None:
        self._finish("✗", "error", self._counted(message), tr("Échec."))

    @Slot(object)
    def _on_stopped(self, stop: BurnCancelled) -> None:
        self._finish("■", None, self._counted(stop.describe()), tr("Arrêté."))

    @Slot(str)
    def _on_crashed(self, details: str) -> None:
        self._log(details.rstrip())
        if self._verifying:
            text = tr(
                "Erreur interne pendant la vérification (détails dans le journal). Rien n'a été "
                "écrit."
            )
        elif self._rewritable:
            text = tr(
                "Erreur interne pendant la gravure (détails dans le journal). Si l'écriture "
                "avait commencé, le disque est à graver à nouveau."
            )
        else:
            text = tr(
                "Erreur interne pendant la gravure (détails dans le journal). Si l'écriture "
                "avait commencé, le disque est perdu."
            )
        self._finish("✗", "error", self._counted(text), tr("Échec."))

    def _counted(self, text: str) -> str:
        """``text``, said of a series that ends before its last copy: how many discs it burned."""
        series = self._series
        if series is None or not series.several:
            return text
        count = tr("Copies gravées : {done} sur {total}").format(
            done=series.done, total=series.copies
        )
        return f"{text}\n{count}"

    def _finish(
        self, symbol: str, tone: str | None, text: str, step: str, *, more: bool = False
    ) -> None:
        """A burn, or a check, has ended — or the series was given up. ``more``: a copy was
        burned and the disc of the next one is awaited."""
        self._clock.stop()
        if self._worker is not None:
            self._worker.wait()  # "run" has just emitted its last signal: it is ending
            self._worker.deleteLater()
            self._worker = None
        self._busy = self._verifying = False
        self.safety_label.setVisible(False)
        left = [] if more else self._end_series()
        if left:
            text += "\n" + left_message(left)
        self._update_time()
        for line in text.splitlines():
            self._log(line)
        self.step_label.setText(step)
        outcome = {"✓": "succeeded", "■": "cancelled", "✗": "failed"}[symbol]
        # a burn without the tone of success: the drive could not close the disc
        self._show_outcome("doubtful" if symbol == "✓" and tone is None else outcome)
        self.result_label.setText(f"{symbol}  {text}")
        set_tone(self.result_label, tone)
        self._place_result(below=more)
        self.result_label.setVisible(True)
        self.setWindowTitle(self._idle_title())
        # what the drive holds now is not what it held: looked at again, once it has settled
        self._forget_disc(tr("Examen du disque…") if self.drive() is not None else "")
        self._refresh()
        self._make_room(roomy=True)  # the result has appeared
        self.close_button.setFocus()
        self._look_timer.start()
        QApplication.alert(self, 0)  # done, or the disc of the next copy is awaited

    def _end_series(self) -> list[Path]:
        """The series is over, whatever its end: nothing is awaited any more, and the image of a
        folder, which the copies shared, is erased — no worker reads it now. What could not be
        erased is returned."""
        self._series = None
        temporary, self._temporary = self._temporary, None
        return temporary.remove() if temporary is not None else []

    # ------------------------------------------------------------------ the other way
    def use_system_tool(self) -> bool:
        """Hands the image to the burning tool of the system instead; ``False``: nothing was
        opened (a folder is not an image: the button is off)."""
        if self._busy or self._folder:
            return False
        tool = self.system_burner.burn(self._source)
        if tool is None:
            return False
        message = handed_over(tool)
        _LOG.info("%s", message)
        self.result_label.setText(message)
        set_tone(self.result_label, None)
        self.result_label.setVisible(True)
        return True

    # ------------------------------------------------------------------ display
    def _show_fraction(self, fraction: float) -> None:
        value = round(min(1.0, max(0.0, fraction)) * _STEPS)
        self.progress_bar.setValue(value)
        percent = format_decimal(value / 10, 1)
        self.progress_bar.setFormat(tr("{percent} %").format(percent=percent))
        self.percent_label.setText(self.progress_bar.format())
        if self._busy:
            title = (
                tr("{percent} % — Vérification de {name}")
                if self._verifying
                else tr("{percent} % — Gravure de {name}")
            ).format(percent=percent, name=self._name)
            self.setWindowTitle(self._with_copy(title))

    def _idle_title(self) -> str:
        title = tr("Graver le disque — {name}").format(name=self._name)
        series = self._series
        return self._with_copy(title) if series is not None and series.waiting else title

    def _with_copy(self, title: str) -> str:
        """``title``, and the copy of a series that is being burned, or awaited."""
        series = self._series
        if series is None or not series.several:
            return title
        copy = tr("copie {number} sur {total}").format(number=series.number, total=series.copies)
        return f"{title} ({copy})"

    def _show_outcome(self, outcome: str) -> None:
        """The color of the bar: how the burn or the check ended, or empty while it goes on."""
        self.progress_bar.setProperty("outcome", outcome)
        repolish(self.progress_bar)

    def _say_step(self, text: str) -> None:
        self.step_label.setText(text)
        self._make_room()  # a long one takes two lines

    def _elapsed(self) -> float:
        return time.monotonic() - self._started if self._started else 0.0

    def _update_time(self) -> None:
        if self._started:
            self.time_label.setText(
                tr("Écoulé : {duration}").format(duration=format_duration(self._elapsed()))
            )

    def _log(self, text: str) -> None:
        if text == self._logged:  # the last word of the burn, which the dialog says in turn
            return
        self._logged = text
        stamp = format_duration(self._elapsed()) if self._started else "0:00"
        self.log_view.appendPlainText(f"[{stamp}] {text}")
        _LOG.info("[%s] %s", stamp, text)  # the journal keeps what the dialog showed

    # ------------------------------------------------------------------ closing
    def _confirm_cancel_box(self) -> bool:
        if self._rewritable:
            question = tr("Arrêter la gravure ? Le disque devra être gravé à nouveau.")
        else:
            question = tr("Arrêter la gravure ? Un disque dont l'écriture a commencé sera perdu.")
        answer = QMessageBox.question(
            self,
            tr("Gravure en cours"),
            question,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _confirm_overwrite_box(self, disc: Disc) -> bool:
        if disc.label:
            question = tr(
                "Le {kind} du graveur contient « {label} ». La gravure l'effacera "
                "définitivement. Continuer ?"
            ).format(kind=disc.kind, label=disc.label)
        else:
            question = tr(
                "Le {kind} du graveur contient des données. La gravure les effacera "
                "définitivement. Continuer ?"
            ).format(kind=disc.kind)
        answer = QMessageBox.warning(
            self,
            tr("Effacer le disque ?"),
            literal_tooltip(question),  # a message box guesses rich text as a tooltip does
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _confirm_mismatch_box(self, warning: str) -> bool:
        on_dvd = self._disc is not None and self._disc.kind.startswith("DVD")
        title = tr("Un Blu-ray sur un DVD ?") if on_dvd else tr("Un AVCHD sur un Blu-ray ?")
        answer = QMessageBox.warning(
            self,
            title,
            literal_tooltip(warning + "\n\n" + tr("Graver quand même ?")),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def reject(self) -> None:
        """Esc, close button, "Close": while the drive is in use, only stopping is offered."""
        if self._busy:
            worker = self._worker
            asking = worker is not None and not worker.cancel_requested
            # a burn that is stopped can lose its disc, which is asked; a check loses nothing
            if asking and (self._verifying or self.confirm_cancel()):
                self.request_cancel()
            return
        super().reject()

    def done(self, result: int) -> None:
        self.stop_looking()
        left = self._end_series()  # copies that were awaited are not, any more
        if left:
            _LOG.warning("%s", left_message(left))
        super().done(result)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Return typed in a field only takes its value. A dialog gives that key to its default
        button, which would burn at once, and for good on a blank disc. A button that has the focus
        answers it itself.
        """
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            event.accept()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._busy:
            event.ignore()
            self.reject()
            return
        self.stop_looking()
        super().closeEvent(event)
