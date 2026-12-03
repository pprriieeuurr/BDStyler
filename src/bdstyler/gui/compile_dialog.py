"""Boîte « Compiler le disque » : sorties, vérifications, progression, annulation.

La compilation tourne dans un **fil de travail** (``QThread``) : l'interface reste réactive
pendant des heures d'encodage et le bouton « Annuler » agit tout de suite. Répartition :

* fil de l'interface : vérifications (:func:`~bdstyler.core.pipeline.assess`), puis
  :func:`~bdstyler.core.pipeline.prepare` — qui rasterise les menus avec Qt, ce qui *doit* se
  faire ici — puis affichage de la progression ;
* fil de travail (:class:`CompileWorker`, un ``QThread`` dont ``run`` exécute
  :func:`~bdstyler.core.pipeline.execute`) : la compilation ne connaît que des rappels Python ; le
  travailleur les traduit en signaux, que Qt achemine vers le fil de l'interface (connexion mise
  en file d'attente, car émise d'un autre fil). L'annulation passe par un ``threading.Event`` :
  sûr d'un fil à l'autre, et consulté par le lanceur de ffmpeg plusieurs fois par seconde.

Pendant la compilation, la boîte ne se ferme pas : Échap ou la croix demandent d'abord s'il faut
interrompre (des heures d'encodage ne se perdent pas sur une touche). Les boîtes de message et
l'ouverture du dossier sont des attributs remplaçables, pour que les tests pilotent la boîte.
"""

from __future__ import annotations

import threading
import time
import traceback
from collections.abc import Callable
from enum import Enum, auto
from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QBrush, QCloseEvent, QColor, QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from bdstyler.core import pipeline
from bdstyler.core.pipeline import (
    BdmvWriter,
    CompileJob,
    CompileReport,
    CompileSettings,
    IsoBackend,
    Outcome,
    PipelineError,
    RenderAssets,
    RenderSubtitles,
    assess,
    check_outputs,
    disc_label,
    format_duration,
    prepare,
    suggest_outputs,
)
from bdstyler.i18n import format_decimal, tr, tr_noop, trn
from bdstyler.models import Project

from .menu_raster import render_menu_assets
from .subtitle_raster import render_screen

__all__ = ["CompileDialog", "CompileWorker", "Phase", "default_output_base"]

#: Graduations de la barre de progression (0,1 % : un long encodage avance visiblement).
_STEPS = 1000
_DRAFT_NOTE = tr_noop(  # traduit à l'affichage
    "Mode brouillon : vidéo encodée en profil Baseline, NON conforme Blu-ray — à ne pas graver."
)
#: Couleurs (thème clair, thème sombre) : lisibles sur les deux fonds.
_TONES = {"error": ("#b3261e", "#f28b82"), "success": ("#1e7b34", "#81c995")}


def default_output_base(project_path: Path | None) -> Path:
    """Dossier proposé pour les sorties : celui du projet, sinon « Vidéos », sinon l'accueil."""
    if project_path is not None:
        return project_path.parent
    movies = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MoviesLocation)
    return Path(movies) if movies else Path.home()


# --------------------------------------------------------------------------- #
# Fil de travail
# --------------------------------------------------------------------------- #
class CompileWorker(QThread):
    """Fil de travail d'une compilation préparée : ``start()`` exécute ``run`` dans le fil.

    L'objet lui-même vit dans le fil de l'interface (rien n'est déplacé d'un fil à l'autre) ;
    seuls ``run`` et les signaux qu'il émet appartiennent au fil de travail.
    """

    progressed = Signal(str, float)
    reported = Signal(object)  # CompileReport, quelle que soit l'issue
    crashed = Signal(str)  # défaut du programme : trace complète, pour le journal

    #: Délai minimal (s) entre deux signaux de progression portant le même message.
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
        """Demande l'arrêt ; appelée depuis le fil de l'interface (``threading.Event`` est sûr)."""
        self._stop.set()

    @property
    def cancel_requested(self) -> bool:
        return self._stop.is_set()

    def run(self) -> None:  # fil de travail
        execute = self._execute or pipeline.execute
        try:
            report = execute(self._job, progress=self._progress, cancel=self._stop.is_set)
        except Exception:  # un défaut ne doit pas figer l'interface : on le rapporte
            self.crashed.emit(traceback.format_exc())
            return
        self.reported.emit(report)

    def _progress(self, message: str, fraction: float) -> None:
        # ffmpeg rend compte deux fois par seconde, la correction des ATS bien plus souvent :
        # on limite le débit des signaux sans jamais perdre un changement d'étape ni la fin
        now = time.monotonic()
        if (
            message != self._last_message
            or fraction >= 1.0
            or now - self._last_emit >= self.THROTTLE_S
        ):
            self._last_message, self._last_emit = message, now
            self.progressed.emit(message, fraction)


# --------------------------------------------------------------------------- #
# Boîte de dialogue
# --------------------------------------------------------------------------- #
class Phase(Enum):
    SETUP = auto()  # réglages modifiables
    RUNNING = auto()  # compilation en cours
    FINISHED = auto()  # terminée, annulée ou en échec : il ne reste qu'à fermer


class CompileDialog(QDialog):
    """Compile le projet : à ouvrir avec ``open()`` (modale pour la fenêtre principale)."""

    #: Émis à la fin de la compilation, quelle qu'en soit l'issue (``CompileReport``).
    compiled = Signal(object)

    def __init__(
        self,
        project: Project,
        *,
        base_dir: Path,
        writer: BdmvWriter,
        iso_backend: IsoBackend | None,
        render_assets: RenderAssets | None = None,
        render_subtitles: RenderSubtitles | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._project = project
        self._writer = writer
        self._iso_backend = iso_backend
        self._render_assets = render_assets or render_menu_assets
        # rendu des sous-titres : appelé depuis le fil de travail (QImage seulement)
        self._render_subtitles = render_subtitles or render_screen
        self._assessment = assess(project, writer=writer, iso_backend=iso_backend)
        self._phase = Phase.SETUP
        self._worker: CompileWorker | None = None
        self._report: CompileReport | None = None
        self._started = 0.0
        self._fraction = 0.0
        self._message = ""

        # Points d'extension : remplacés par les tests pour éviter les boîtes modales.
        self.confirm_cancel: Callable[[], bool] = self._confirm_cancel_box
        self.open_folder: Callable[[Path], None] = _open_folder
        self.choose_folder: Callable[[Path], Path | None] = self._choose_folder_box
        self.choose_iso: Callable[[Path], Path | None] = self._choose_iso_box

        self.setWindowTitle(tr("Compiler le disque — {name}").format(name=project.name))
        self.setMinimumWidth(720)
        self._build()
        disc_dir, iso_path = suggest_outputs(base_dir, disc_label(project))
        self.folder_edit.setText(str(disc_dir))
        self.iso_edit.setText(str(iso_path))
        self.iso_check.setChecked(iso_backend is not None and not self._assessment.iso_errors)
        self.iso_check.setEnabled(iso_backend is not None)
        self._fill_checks()
        self._refresh()

        self._clock = QTimer(self)
        self._clock.setInterval(1000)
        self._clock.timeout.connect(self._update_times)

    # ------------------------------------------------------------------ construction
    def _build(self) -> None:
        layout = QVBoxLayout(self)

        outputs = QGroupBox(tr("Sortie"))
        form = QFormLayout(outputs)
        self.folder_edit = QLineEdit()
        self.folder_button = QPushButton(tr("Parcourir…"))
        form.addRow(tr("Dossier du disque :"), _row(self.folder_edit, self.folder_button))
        self.iso_check = QCheckBox(tr("Créer aussi une image ISO (UDF 2.50, relue et vérifiée)"))
        form.addRow("", self.iso_check)
        self.iso_edit = QLineEdit()
        self.iso_button = QPushButton(tr("Parcourir…"))
        form.addRow(tr("Image ISO :"), _row(self.iso_edit, self.iso_button))
        self.draft_check = QCheckBox(tr("Mode brouillon : encodage rapide, NON conforme (essais)"))
        self.draft_check.setToolTip(tr(_DRAFT_NOTE))
        form.addRow("", self.draft_check)
        self.output_label = QLabel()
        self.output_label.setWordWrap(True)
        self.output_label.setStyleSheet(f"color: {_tone('error')};")
        form.addRow("", self.output_label)
        layout.addWidget(outputs)

        # Avant le départ, les vérifications prennent la place libre ; ensuite, c'est le journal.
        self._layout = layout
        self._checks_box = QGroupBox(tr("Vérifications"))
        checks_layout = QVBoxLayout(self._checks_box)
        self.checks_list = QListWidget()
        self.checks_list.setWordWrap(True)
        checks_layout.addWidget(self.checks_list)
        layout.addWidget(self._checks_box, 1)

        self.progress_box = QGroupBox(tr("Progression"))
        progress_layout = QVBoxLayout(self.progress_box)
        self.step_label = QLabel("")
        self.step_label.setWordWrap(True)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, _STEPS)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("0,0 %")
        self.time_label = QLabel("")
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMinimumHeight(120)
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
        self.open_button = QPushButton(tr("Ouvrir le dossier"))
        self.open_button.setVisible(False)
        buttons.addWidget(self.open_button)
        buttons.addStretch(1)
        self.compile_button = QPushButton(tr("Compiler"))
        self.compile_button.setDefault(True)
        self.cancel_button = QPushButton(tr("Annuler la compilation"))
        self.cancel_button.setVisible(False)
        self.close_button = QPushButton(tr("Fermer"))
        for button in (self.compile_button, self.cancel_button, self.close_button):
            buttons.addWidget(button)
        layout.addLayout(buttons)

        self.folder_edit.textChanged.connect(self._refresh)
        self.iso_edit.textChanged.connect(self._refresh)
        self.iso_check.toggled.connect(self._refresh)
        self.iso_check.toggled.connect(self._fill_checks)
        self.draft_check.toggled.connect(self._fill_checks)
        self.folder_button.clicked.connect(self._browse_folder)
        self.iso_button.clicked.connect(self._browse_iso)
        self.compile_button.clicked.connect(self.start)
        self.cancel_button.clicked.connect(self.request_cancel)
        self.close_button.clicked.connect(self.reject)
        self.open_button.clicked.connect(self._open_result)

    # ------------------------------------------------------------------ état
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

    def _fill_checks(self) -> None:
        """Liste des vérifications : erreurs, dégradations annoncées, mode brouillon."""
        assessment = self._assessment
        self.checks_list.clear()
        for error in assessment.errors:
            self._add_check("✗", error, _tone("error"))
        if self.iso_check.isChecked():
            for error in assessment.iso_errors:
                self._add_check("✗", error, _tone("error"))
        if self.draft_check.isChecked():
            self._add_check("⚠", tr(_DRAFT_NOTE), _tone("error"))
        for warning in assessment.warnings:
            self._add_check("⚠", warning, None)
        if assessment.ready(iso=self.iso_check.isChecked()):
            plan = assessment.plan
            assert plan is not None
            films, menus = len(plan.titles), len(plan.menus)
            self._add_check(
                "✓",
                tr("Prêt : {films}, {menus}, volume « {volume} ».").format(
                    films=trn("{count} film", "{count} films", films).format(count=films),
                    menus=trn("{count} menu", "{count} menus", menus).format(count=menus),
                    volume=plan.volume_label,
                ),
                _tone("success"),
            )

    def _add_check(self, symbol: str, text: str, color: str | None) -> None:
        item = QListWidgetItem(f"{symbol}  {text}")
        item.setToolTip(text)
        if color is not None:
            item.setForeground(QBrush(QColor(color)))
        self.checks_list.addItem(item)

    def _refresh(self) -> None:
        """Active ce qui doit l'être selon la phase et la validité des réglages."""
        setup = self._phase is Phase.SETUP
        iso_wanted = self.iso_check.isChecked()
        for widget in (self.folder_edit, self.folder_button, self.draft_check):
            widget.setEnabled(setup)
        self.iso_check.setEnabled(setup and self._iso_backend is not None)
        self.iso_edit.setEnabled(setup and iso_wanted)
        self.iso_button.setEnabled(setup and iso_wanted)
        problems = check_outputs(self.settings()) if setup else []
        self.output_label.setText("\n".join(problems))
        self.output_label.setVisible(bool(problems))
        ready = self._assessment.ready(iso=iso_wanted)
        self.compile_button.setVisible(setup)
        self.compile_button.setEnabled(setup and ready and not problems)
        self.cancel_button.setVisible(self._phase is Phase.RUNNING)
        self.close_button.setEnabled(self._phase is not Phase.RUNNING)

    # ------------------------------------------------------------------ compilation
    def start(self) -> bool:
        """Prépare (ici, fil de l'interface) puis lance la compilation dans un fil de travail."""
        if self._phase is not Phase.SETUP or not self.compile_button.isEnabled():
            return False
        settings = self.settings()
        QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            job = prepare(
                self._project,
                settings,
                render_assets=self._render_assets,
                writer=self._writer,
                iso_backend=self._iso_backend if settings.iso_path is not None else None,
                render_subtitles=self._render_subtitles,
            )
        except PipelineError as exc:
            self.output_label.setText("\n".join(exc.problems))
            self.output_label.setVisible(True)
            return False
        finally:
            QGuiApplication.restoreOverrideCursor()

        self._phase = Phase.RUNNING
        self._started = time.monotonic()
        self._fraction, self._message = 0.0, ""
        self.checks_list.setMaximumHeight(96)
        self._layout.setStretchFactor(self._checks_box, 0)
        self.progress_box.setVisible(True)
        self._log(tr("Compilation lancée : {folder}").format(folder=settings.disc_dir))
        if settings.iso_path is not None:
            self._log(tr("Image ISO demandée : {path}").format(path=settings.iso_path))
        if settings.draft:
            self._log(tr(_DRAFT_NOTE))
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

    def request_cancel(self) -> None:
        """Demande l'arrêt ; la boîte reste ouverte jusqu'à ce que le travail s'arrête."""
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
        """Attend la fin de la compilation en traitant les événements (tests, fermeture)."""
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
            self._worker.wait()  # « run » vient d'émettre son dernier signal : il se termine
        self._phase = Phase.FINISHED
        self._report = report
        if report.outcome is Outcome.SUCCEEDED:
            self._show_fraction(1.0)
        for warning in report.warnings:
            self._log(tr("Avertissement : {warning}").format(warning=warning))
        self._log(report.message)
        symbol, color = {
            Outcome.SUCCEEDED: ("✓", _tone("success")),
            Outcome.CANCELLED: ("■", None),
            Outcome.FAILED: ("✗", _tone("error")),
        }[report.outcome]
        self.step_label.setText(
            {
                Outcome.SUCCEEDED: tr("Terminé."),
                Outcome.CANCELLED: tr("Annulé."),
                Outcome.FAILED: tr("Échec."),
            }[report.outcome]
        )
        # « Disque compilé … : <dossier> — image ISO : <image> » : une ligne par chemin
        self.result_label.setText(f"{symbol}  " + report.message.replace(" — ", "\n"))
        self.result_label.setStyleSheet(f"color: {color};" if color else "")
        self.result_label.setVisible(True)
        self.open_button.setVisible(report.disc_dir is not None)
        self._update_times()
        self.setWindowTitle(tr("Compiler le disque — {name}").format(name=self._project.name))
        self._refresh()
        self.close_button.setFocus()
        self.compiled.emit(report)

    # ------------------------------------------------------------------ affichage
    def _show_fraction(self, fraction: float) -> None:
        value = round(fraction * _STEPS)
        self.progress_bar.setValue(value)
        percent = format_decimal(value / 10, 1)
        self.progress_bar.setFormat(tr("{percent} %").format(percent=percent))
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

    # ------------------------------------------------------------------ boutons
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
            target = target.parent  # le dossier qui contient le disque et son image
        self.open_folder(target)

    def _choose_folder_box(self, start: Path) -> Path | None:
        chosen = QFileDialog.getExistingDirectory(
            self, tr("Dossier du disque (vide ou nouveau)"), str(start.parent)
        )
        if not chosen:
            return None
        folder = Path(chosen)
        # un dossier non vide choisi : on propose d'y créer le disque sous son nom de volume
        if folder.is_dir() and any(folder.iterdir()):
            return suggest_outputs(folder, disc_label(self._project))[0]
        return folder

    def _choose_iso_box(self, start: Path) -> Path | None:
        chosen, _ = QFileDialog.getSaveFileName(
            self, tr("Image ISO"), str(start), tr("Images ISO (*.iso);;Tous les fichiers (*)")
        )
        if not chosen:
            return None
        path = Path(chosen)
        return path if path.suffix.lower() == ".iso" else path.with_name(path.name + ".iso")

    # ------------------------------------------------------------------ fermeture
    def _confirm_cancel_box(self) -> bool:
        answer = QMessageBox.question(
            self,
            tr("Compilation en cours"),
            tr("Interrompre la compilation ? Les fichiers déjà écrits seront supprimés."),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def reject(self) -> None:
        """Échap, croix, « Fermer » : pendant la compilation, on propose seulement d'arrêter."""
        if self._phase is Phase.RUNNING:
            asking = self._worker is not None and not self._worker.cancel_requested
            if asking and self.confirm_cancel():
                self.request_cancel()
            return
        super().reject()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._phase is Phase.RUNNING:
            event.ignore()
            self.reject()
            return
        super().closeEvent(event)


# --------------------------------------------------------------------------- #
def _row(edit: QLineEdit, button: QPushButton) -> QWidget:
    widget = QWidget()
    layout = QHBoxLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(edit, 1)
    layout.addWidget(button)
    return widget


def _tone(kind: str) -> str:
    """Couleur « error » ou « success » adaptée au thème courant (fond clair ou sombre)."""
    dark = QGuiApplication.palette().window().color().lightness() < 128
    return _TONES[kind][int(dark)]


def _open_folder(path: Path) -> None:
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
