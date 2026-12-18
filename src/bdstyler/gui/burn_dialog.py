"""The "Burn the disc" dialog: the drive, its disc, the options, the progress, the stop.

BDStyler burns the image itself (:mod:`bdstyler.burn`). Two kinds of threads keep the interface
responsive, as in the "Compile disc" dialog:

* the burn runs in a **worker thread** (:class:`BurnWorker`): its progress comes back as
  signals, and a stop goes through a ``threading.Event`` that the burn reads between two
  commands;
* the drives and the disc of the chosen one are looked at in a **short-lived thread**
  (:class:`Look`), at the opening, then every two seconds for as long as nothing burns: a
  drive that has just taken a disc can make a command wait, and the window must not. It is a
  plain Python thread that knows nothing of Qt — the dialog comes and takes what it found —
  so that the dialog can close, or go, without waiting for a drive that does not answer.
  Nothing looks at the drive while it burns.

A BD-RE that holds data is erased only once the user agreed, in a box that names what it holds:
a burn asked before the compilation asks there too.

The dialog does not close during a burn: Esc or the close button first ask whether to stop it,
for a BD-R whose writing has begun is lost. Once a burn has ended — well or not — another disc
can be burned from the same dialog.

"Tool of the system…" is the other way (:mod:`.burn`): the image is handed to the burning
program of the system, for what BDStyler does not burn itself.

The message boxes and the system tool are replaceable attributes, so that the tests can drive
the dialog; they give it a burning backend of their own (a simulated drive).
"""

from __future__ import annotations

import logging
import threading
import time
import traceback
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, Qt, QThread, QTimer, Signal, Slot
from PySide6.QtGui import QCloseEvent, QGuiApplication, QResizeEvent, QShowEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from bdstyler.burn import (
    Backend,
    BurnCancelled,
    BurnError,
    BurnOptions,
    BurnReport,
    Disc,
    DiscState,
    Drive,
    automatic_speed,
    format_speed,
)
from bdstyler.burn.system_tool import handed_over
from bdstyler.core.pipeline import format_duration
from bdstyler.i18n import format_decimal, format_size, tr
from bdstyler.tasks import TaskContext, ToolError

from .burn import Burner
from .qt_utils import tone
from .screen_fit import FitLog, FitScrollArea, FittedDialog, bounded_height, settle, too_high

__all__ = ["BurnDialog", "BurnWorker", "Look", "Sight", "look_at"]

_LOG = logging.getLogger(__name__)

#: Steps of the progress bar (0.1 %).
_STEPS = 1000
#: Milliseconds between two looks at the drive.
_LOOK_EVERY_MS = 2000
#: Milliseconds between two visits to the look in progress.
_COLLECT_EVERY_MS = 40
#: Seconds given to the look in progress to leave the drive before a burn starts.
_LOOK_PATIENCE = 10.0


# --------------------------------------------------------------------------- #
# Threads
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class Sight:
    """What a look at the drives found."""

    #: The drives of the machine; ``None``: they were not listed this time.
    drives: tuple[Drive, ...] | None
    #: The drive whose disc was looked at; ``None``: there is no drive.
    drive: Drive | None
    #: Its disc; ``None``: it could not be looked at, and ``problem`` says why.
    disc: Disc | None
    problem: str = ""


def look_at(backend: Backend, drive: Drive | None, *, list_drives: bool) -> Sight:
    """Looks once at the drives (when ``list_drives``) and at the disc of ``drive`` — of the
    first drive when ``drive`` is ``None`` or has gone. Never raises."""
    drives: tuple[Drive, ...] | None = None
    disc: Disc | None = None
    problem = ""
    try:
        if list_drives:
            drives = tuple(backend.drives())
            if drive is None or all(known.address != drive.address for known in drives):
                drive = drives[0] if drives else None
        if drive is not None:
            disc = backend.disc(drive)
    except BurnError as exc:
        problem = str(exc)
    except Exception:  # a defect must not leave the dialog waiting for an answer
        _LOG.exception("looking at the drives")
        problem = tr("Erreur interne en interrogeant le graveur (détails dans le journal).")
    return Sight(drives, drive, disc, problem)


class Look:
    """A look at the drives, in a thread of its own: ``sight`` is what it found, ``None`` for
    as long as it looks.

    The thread holds nothing of Qt: a look that nobody waits for any more ends by itself and
    is forgotten, wherever the dialog has gone.
    """

    def __init__(self, backend: Backend, drive: Drive | None, *, list_drives: bool) -> None:
        self.sight: Sight | None = None
        self._thread = threading.Thread(
            target=self._run, args=(backend, drive, list_drives), name="burn-look", daemon=True
        )
        self._thread.start()

    def _run(self, backend: Backend, drive: Drive | None, list_drives: bool) -> None:
        self.sight = look_at(backend, drive, list_drives=list_drives)

    def join(self, timeout: float) -> None:
        """Waits for the look, ``timeout`` seconds at most."""
        self._thread.join(timeout)


class BurnWorker(QThread):
    """Worker thread of a burn: ``start()`` executes ``run`` in the thread."""

    progressed = Signal(str, float)
    succeeded = Signal(object)  # BurnReport
    failed = Signal(str, bool)  # the message; the disc received data
    stopped = Signal(object)  # BurnCancelled
    crashed = Signal(str)  # program defect: full traceback, for the log

    def __init__(
        self,
        backend: Backend,
        image: Path,
        drive: Drive,
        options: BurnOptions,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._backend = backend
        self._image = image
        self._drive = drive
        self._options = options
        self._stop = threading.Event()

    def cancel(self) -> None:
        """Requests a stop; called from the interface thread (``threading.Event`` is safe)."""
        self._stop.set()

    @property
    def cancel_requested(self) -> bool:
        return self._stop.is_set()

    def run(self) -> None:  # worker thread
        context = TaskContext(progress=self.progressed.emit, cancel=self._stop.is_set)
        try:
            report = self._backend.burn(self._image, self._drive, self._options, context)
        except BurnCancelled as exc:
            self.stopped.emit(exc)
            return
        except ToolError as exc:
            self.failed.emit(str(exc), bool(getattr(exc, "written", False)))
            return
        except Exception:  # a defect must not freeze the interface: it is reported
            self.crashed.emit(traceback.format_exc())
            return
        self.succeeded.emit(report)


# --------------------------------------------------------------------------- #
# Dialog
# --------------------------------------------------------------------------- #
class BurnDialog(FittedDialog):
    """Burns a disc image: open it with ``open()`` (modal for its parent).

    ``backend`` burns (:func:`bdstyler.burn.backend` gives the one of this system);
    ``auto_start``: the burn starts by itself if a disc to burn is in the drive when the
    dialog opens (a drive that is still examining its disc is waited for) — it was asked
    before the compilation.
    """

    #: Emitted at the end of a burn that succeeded (``BurnReport``).
    burned = Signal(object)

    def __init__(
        self,
        image: Path,
        *,
        backend: Backend,
        auto_start: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._image = image
        self._backend = backend
        self._auto_start = auto_start
        try:
            self._size = image.stat().st_size
        except OSError:
            self._size = 0
        self._drives: tuple[Drive, ...] = ()
        self._disc: Disc | None = None
        self._problem = ""  # why the disc could not be looked at
        self._wanted_speed: int | None = None  # the speed chosen by the user; None: automatic
        self._look: Look | None = None  # the look in progress
        self._look_again: bool | None = None  # a look is wanted after the one in progress
        self._looked = False  # a first look came back
        self._worker: BurnWorker | None = None
        self._burning = False
        self._folded = False  # the settings are folded away while it runs (a small screen)
        self._asking = False  # whether the disc may be erased is being asked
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
        #: Hands the image to the burning tool of the system (its attributes are replaceable).
        self.system_burner = Burner(self)

        self.setWindowTitle(tr("Graver le disque — {name}").format(name=image.name))
        self.setMinimumWidth(640)
        self._build()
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
        layout = self._layout = QVBoxLayout(self)

        self.image_label = QLabel(
            tr("Image : {name} ({size})").format(
                name=self._image.name, size=format_size(self._size, 2)
            )
        )
        self.image_label.setToolTip(str(self._image))
        layout.addWidget(self.image_label)

        settings = QWidget()  # the choices before a burn: scroll where the screen is small
        settings_layout = QVBoxLayout(settings)
        settings_layout.setContentsMargins(0, 0, 0, 0)

        drive_box = QGroupBox(tr("Graveur"))
        form = QFormLayout(drive_box)
        self.drive_combo = QComboBox()
        self.refresh_button = QPushButton(tr("Actualiser"))
        self.refresh_button.setToolTip(tr("Chercher à nouveau les graveurs de la machine"))
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.addWidget(self.drive_combo, 1)
        row_layout.addWidget(self.refresh_button)
        form.addRow(tr("Graveur :"), row)
        self.disc_label = QLabel(tr("Recherche des graveurs…"))
        self.disc_label.setWordWrap(True)
        form.addRow(tr("Disque :"), self.disc_label)
        settings_layout.addWidget(drive_box)

        options_box = QGroupBox(tr("Options"))
        form = QFormLayout(options_box)
        self.speed_combo = QComboBox()
        self.speed_combo.setToolTip(
            tr(
                "Automatique : la vitesse la plus rapide jusqu'à 2×, la plus sûre ; les autres "
                "sont celles que le graveur annonce pour ce disque"
            )
        )
        form.addRow(tr("Vitesse :"), self.speed_combo)
        self.verify_check = QCheckBox(tr("Vérifier le disque après la gravure"))
        self.verify_check.setChecked(True)
        self.verify_check.setToolTip(
            tr("Le disque gravé est relu en entier et comparé à l'image, octet par octet")
        )
        form.addRow("", self.verify_check)
        self.eject_check = QCheckBox(tr("Éjecter le disque à la fin"))
        self.eject_check.setChecked(True)
        form.addRow("", self.eject_check)
        settings_layout.addWidget(options_box)
        self._fill_speeds(())

        self.note_label = QLabel(
            tr(
                "BDStyler grave les BD-R vierges et les BD-RE. Un BD-R dont l'écriture a commencé "
                "ne se reprend pas, un BD-RE peut être gravé à nouveau. Pendant la gravure, ne "
                "débranchez pas le graveur et laissez l'ordinateur allumé."
            )
        )
        self.note_label.setWordWrap(True)
        settings_layout.addWidget(self.note_label)
        self._settings_area = FitScrollArea(settings)
        layout.addWidget(self._settings_area)

        self.progress_box = QGroupBox(tr("Progression"))
        progress_layout = QVBoxLayout(self.progress_box)
        self.step_label = QLabel("")
        self.step_label.setWordWrap(True)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, _STEPS)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("0,0 %")
        self.time_label = QLabel("")
        self.log_view = FitLog(110)
        self.log_view.setReadOnly(True)
        self.log_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        for widget in (self.step_label, self.progress_bar, self.time_label, self.log_view):
            progress_layout.addWidget(widget)
        self.progress_box.setVisible(False)
        layout.addWidget(self.progress_box, 1)

        self.result_label = QLabel("")
        self.result_label.setWordWrap(True)
        self.result_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.result_label.setVisible(False)
        layout.addWidget(self.result_label)

        buttons = QHBoxLayout()
        self.system_button = QPushButton(tr("Outil du système…"))
        self.system_button.setToolTip(
            tr(
                "Confier plutôt l'image à l'outil de gravure du système : pour un autre disque, "
                "ou un graveur que BDStyler ne voit pas"
            )
        )
        buttons.addWidget(self.system_button)
        buttons.addStretch(1)
        self.burn_button = QPushButton(tr("Graver"))
        self.burn_button.setDefault(True)
        self.cancel_button = QPushButton(tr("Arrêter la gravure"))
        self.cancel_button.setVisible(False)
        self.close_button = QPushButton(tr("Fermer"))
        for button in (self.burn_button, self.cancel_button, self.close_button):
            buttons.addWidget(button)
        layout.addLayout(buttons)

        self.drive_combo.currentIndexChanged.connect(self._drive_chosen)
        self.speed_combo.currentIndexChanged.connect(self._speed_chosen)
        self.refresh_button.clicked.connect(self._refresh_drives)
        self.system_button.clicked.connect(self.use_system_tool)
        self.burn_button.clicked.connect(self.start)
        self.cancel_button.clicked.connect(self.request_cancel)
        self.close_button.clicked.connect(self.reject)

    # ------------------------------------------------------------------ state
    def is_running(self) -> bool:
        """A burn is in progress."""
        return self._burning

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
        if self._size <= 0:
            return tr("L'image « {path} » est introuvable.").format(path=self._image)
        if self.drive() is None:
            return tr("Aucun graveur n'a été trouvé.")
        if self._disc is None:
            return self._problem or tr("Le disque du graveur n'a pas encore été examiné.")
        return self._disc.obstacle(self._size) or ""

    def _refresh(self) -> None:
        """Enables what must be enabled depending on what burns and on what the drive holds."""
        idle = not self._burning
        for widget in (
            self.drive_combo,
            self.refresh_button,
            self.speed_combo,
            self.verify_check,
            self.eject_check,
            self.system_button,
        ):
            widget.setEnabled(idle)
        self._settings_area.setVisible(idle or not self._folded)
        obstacle = self.obstacle()
        self.burn_button.setVisible(idle)
        self.burn_button.setEnabled(idle and not obstacle)
        self.burn_button.setToolTip(obstacle)
        self.burn_button.setText(tr("Graver un autre disque") if self._burns else tr("Graver"))
        self.cancel_button.setVisible(self._burning)
        self.close_button.setEnabled(idle)
        self._make_room()

    def _make_room(self, *, roomy: bool = False) -> None:
        """Gives the dialog the height that what it shows needs at its width.

        Qt gives a window the smallest size of its layout, which it computes without the lines
        that a wrapped text takes at the width of the window: the progress box, which appears
        with the burn, was given too little room and its bottom was cut. ``roomy``: a part has
        just appeared, and the dialog grows to the height that its content prefers; it never
        shrinks by itself.
        """
        layout = self._layout
        # what has just changed inside a box reaches the layout of the dialog through posted
        # events: they are delivered first, as QWidget.adjustSize does
        QCoreApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest.value)
        layout.activate()
        settle(self)  # the settings scroll only where the screen is short
        layout.activate()
        width = self.width()
        # -1 for the second where no wrapped text is left outside the settings (the scroll area
        # that holds them asks for no lines): the first is then the minimum
        self.setMinimumHeight(
            max(layout.totalMinimumSize().height(), layout.totalMinimumHeightForWidth(width))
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
        ``list_drives`` — without blocking the window; never during a burn."""
        if self._burning:
            return
        if self._look is not None:  # one look at a time: this one follows
            self._look_again = bool(self._look_again) or list_drives
            return
        self._look_timer.stop()
        self._look = Look(self._backend, self.drive(), list_drives=list_drives)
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
        self.disc_label.setText(tr("Recherche des graveurs…"))
        self.look(list_drives=True)

    def _drive_chosen(self) -> None:
        if self._burning:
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
        self.disc_label.setStyleSheet("")

    def _on_seen(self, sight: Sight) -> None:
        self._looked = True
        if sight.drives is not None:
            self._fill_drives(sight.drives, sight.drive)
        chosen = self.drive()
        if chosen is None:
            self._forget_disc(
                tr("Aucun graveur n'a été trouvé. Branchez-en un, puis cliquez sur « Actualiser ».")
            )
            self.disc_label.setStyleSheet(f"color: {tone('error')};")
            self._fill_speeds(())
        elif sight.drive is not None and sight.drive.address == chosen.address:
            self._show_disc(sight.disc, sight.problem)
        self._refresh()
        again, self._look_again = self._look_again, None
        if again is not None:
            self.look(list_drives=again)
        else:
            self._look_timer.start()
        if self._auto_start and not self._settling():
            self._auto_start = False  # once: what the first look of a settled drive finds decides
            self.start()

    def _settling(self) -> bool:
        """The drive is still examining the disc that it has just taken."""
        return self._disc is not None and self._disc.state is DiscState.NOT_READY

    def _fill_drives(self, drives: tuple[Drive, ...], chosen: Drive | None) -> None:
        self._drives = drives
        self.drive_combo.blockSignals(True)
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
            self.disc_label.setStyleSheet(f"color: {tone('error')};")
            self._fill_speeds(())
            return
        obstacle = disc.obstacle(self._size)
        self.disc_label.setText(obstacle or disc.describe())
        burned = (DiscState.NOT_BLANK, DiscState.NO_DISC, DiscState.OVERWRITABLE)
        if self._burns and disc.state in burned and (disc.erases or obstacle):
            # the disc that has just been burned, or its empty place: nothing went wrong
            self.disc_label.setStyleSheet("")
        elif not obstacle:
            kind = "warning" if disc.erases else "success"
            self.disc_label.setStyleSheet(f"color: {tone(kind)};")
        else:
            self.disc_label.setStyleSheet(f"color: {tone('error')};")
        self._fill_speeds(disc.speeds)

    def _fill_speeds(self, speeds: tuple[int, ...]) -> None:
        """The speeds that the drive offers for its disc, after "Automatic"; the speed that
        the user chose is chosen again whenever the drive offers it."""
        known = [self.speed_combo.itemData(index) for index in range(self.speed_combo.count())]
        if known and known[1:] == list(speeds):
            return
        chosen = self._wanted_speed
        self.speed_combo.blockSignals(True)
        self.speed_combo.clear()
        careful = automatic_speed(speeds)
        if careful is None:
            self.speed_combo.addItem(tr("Automatique"), None)
        else:
            self.speed_combo.addItem(
                tr("Automatique ({speed})").format(speed=format_speed(careful)), None
            )
        for speed in speeds:
            self.speed_combo.addItem(format_speed(speed), speed)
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
        """Starts the burn in a worker thread; ``False``: it cannot start now, or the user did
        not agree to erase the disc."""
        drive = self.drive()
        if self._burning or self._asking or drive is None or self.obstacle():
            return False
        self.stop_looking(_LOOK_PATIENCE)  # nothing else talks to the drive while it burns
        disc = self._disc
        options = self.options()
        if disc is not None and disc.erases:
            self._asking = True
            try:
                agreed = self.confirm_overwrite(disc)
            finally:
                self._asking = False
            if not agreed:
                self._look_timer.start()
                return False
            options = replace(options, overwrite=True)
        self._rewritable = disc is not None and disc.rewritable
        self._burning = True
        self._started = time.monotonic()
        self._step = ""
        self.result_label.setVisible(False)
        # Where the screen holds no more, the settings, locked now, give their room to the messages.
        # First: showing a part makes the window as high as its layout asks, at once.
        extra = 0
        if not self.progress_box.isVisibleTo(self):
            extra = self.progress_box.minimumSizeHint().height() + max(0, self._layout.spacing())
        self._folded = too_high(self, extra)
        self._settings_area.setVisible(not self._folded)
        self.progress_box.setVisible(True)
        self._show_fraction(0.0)
        self._log(
            tr("Gravure lancée : {image} sur {drive}").format(image=self._image, drive=drive.label)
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
        self._refresh()
        self._make_room(roomy=True)  # the progress box has appeared
        self.cancel_button.setEnabled(True)
        self.cancel_button.setFocus()

        worker = BurnWorker(self._backend, self._image, drive, options, parent=self)
        worker.progressed.connect(self._on_progress)
        worker.succeeded.connect(self._on_succeeded)
        worker.failed.connect(self._on_failed)
        worker.stopped.connect(self._on_stopped)
        worker.crashed.connect(self._on_crashed)
        self._worker = worker
        worker.start()
        self._clock.start()
        self._update_time()
        return True

    def request_cancel(self) -> None:
        """Requests a stop; the dialog stays open until the drive is left in order."""
        worker = self._worker
        if worker is None or not self._burning or worker.cancel_requested:
            return
        worker.cancel()
        self.cancel_button.setEnabled(False)
        self._say_step(tr("Arrêt en cours… (le graveur termine ce qu'il a commencé)"))
        self._log(tr("Arrêt demandé."))

    def wait(self, timeout_ms: int = 30_000) -> bool:
        """Waits for the end of the burn and of the look in progress while processing events
        (tests, closing)."""
        deadline = time.monotonic() + timeout_ms / 1000
        while (self._burning or self._look is not None) and time.monotonic() < deadline:
            QGuiApplication.processEvents()
            if self._burning and self._worker is not None:
                self._worker.wait(10)
            elif self._look is not None:
                self._look.join(0.01)
                self._collect()
        QGuiApplication.processEvents()
        return not self._burning and self._look is None

    @Slot(str, float)
    def _on_progress(self, message: str, fraction: float) -> None:
        if not self._burning:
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
        color = tone("success") if report.closed and report.verified is not False else None
        text = f"{report.summary()}\n{report.duration()}"
        if report.ejected:
            text += "\n" + tr("Le disque a été éjecté.")
        self._finish("✓", color, text, tr("Terminé."))
        self._show_fraction(1.0)
        self.burned.emit(report)

    @Slot(str, bool)
    def _on_failed(self, message: str, written: bool) -> None:
        self._finish("✗", tone("error"), message, tr("Échec."))

    @Slot(object)
    def _on_stopped(self, stop: BurnCancelled) -> None:
        self._finish("■", None, stop.describe(), tr("Arrêté."))

    @Slot(str)
    def _on_crashed(self, details: str) -> None:
        self._log(details.rstrip())
        self._finish(
            "✗",
            tone("error"),
            tr(
                "Erreur interne pendant la gravure (détails dans le journal). Si l'écriture "
                "avait commencé, le disque est à graver à nouveau."
            )
            if self._rewritable
            else tr(
                "Erreur interne pendant la gravure (détails dans le journal). Si l'écriture "
                "avait commencé, le disque est perdu."
            ),
            tr("Échec."),
        )

    def _finish(self, symbol: str, color: str | None, text: str, step: str) -> None:
        self._clock.stop()
        if self._worker is not None:
            self._worker.wait()  # "run" has just emitted its last signal: it is ending
            self._worker.deleteLater()
            self._worker = None
        self._burning = False
        self._update_time()
        for line in text.splitlines():
            self._log(line)
        self.step_label.setText(step)
        self.result_label.setText(f"{symbol}  {text}")
        self.result_label.setStyleSheet(f"color: {color};" if color else "")
        self.result_label.setVisible(True)
        self.setWindowTitle(tr("Graver le disque — {name}").format(name=self._image.name))
        # what the drive holds now is not what it held: looked at again, once it has settled
        self._forget_disc()
        self._refresh()
        self._make_room(roomy=True)  # the result has appeared
        self.close_button.setFocus()
        self._look_timer.start()

    # ------------------------------------------------------------------ the other way
    def use_system_tool(self) -> bool:
        """Hands the image to the burning tool of the system instead; ``False``: nothing was
        opened."""
        if self._burning:
            return False
        tool = self.system_burner.burn(self._image)
        if tool is None:
            return False
        message = handed_over(tool)
        _LOG.info("%s", message)
        self.result_label.setText(message)
        self.result_label.setStyleSheet("")
        self.result_label.setVisible(True)
        return True

    # ------------------------------------------------------------------ display
    def _show_fraction(self, fraction: float) -> None:
        value = round(min(1.0, max(0.0, fraction)) * _STEPS)
        self.progress_bar.setValue(value)
        percent = format_decimal(value / 10, 1)
        self.progress_bar.setFormat(tr("{percent} %").format(percent=percent))
        if self._burning:
            self.setWindowTitle(
                tr("{percent} % — Gravure de {name}").format(percent=percent, name=self._image.name)
            )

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
            question,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def reject(self) -> None:
        """Esc, close button, "Close": during a burn, only stopping is offered."""
        if self._burning:
            asking = self._worker is not None and not self._worker.cancel_requested
            if asking and self.confirm_cancel():
                self.request_cancel()
            return
        super().reject()

    def done(self, result: int) -> None:
        self.stop_looking()
        super().done(result)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._burning:
            event.ignore()
            self.reject()
            return
        self.stop_looking()
        super().closeEvent(event)
