"""The "Diagnose a disc" dialog: a finished disc read back, and what was found, in words.

A disc folder (the one that holds ``BDMV``) or an ISO image is diagnosed by
:func:`~bdstyler.core.diagnosis.diagnose`: the independent judges of :mod:`bdstyler.diagnostics`,
then libbluray through ffprobe. The reading runs outside the interface thread
(:func:`~bdstyler.gui.background.run_task`): a full disc takes minutes, and Cancel stops it. A
folder can be compared with what the open project asks of its disc; that is what the "Diagnose
the disc" button of the compilation does, on the disc it has just written.

The report (:func:`~bdstyler.core.diagnosis.report`) is shown section by section, each line after
its mark: ✓ verified, ✗ a problem, • information. None of it proves that a player reads the disc.
The file dialogs are replaceable attributes, so that the tests can drive the dialog.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from html import escape
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QPainter, QPaintEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QTextBrowser,
    QWidget,
)

from bdstyler.core import diagnosis
from bdstyler.diagnostics.semantics import ExpectedDisc
from bdstyler.i18n import tr
from bdstyler.models import Project
from bdstyler.tasks import OperationCancelled

from .background import run_task
from .design.dialog import ShellDialog
from .design.widgets import separator, set_tone
from .output_parts import (
    SectionHeading,
    add_boxed_row,
    align_form_labels,
    dialog_button,
    settings_form,
)
from .qt_utils import tone
from .start_folders import VIDEOS, dialog_start

__all__ = ["DiagnosisDialog"]

#: The mark of a line of the report, and its status color: verified, a problem, information.
_MARKS: dict[bool | None, tuple[str, str | None]] = {
    True: ("✓", "success"),
    False: ("✗", "error"),
    None: ("•", None),
}


class DiagnosisDialog(ShellDialog):
    """Diagnoses a disc folder or an ISO image: open it with ``open()`` (modal for the window).

    ``project``: the open project, which a disc folder can be compared with. ``base_dir``: where
    the file dialogs start while the field is empty. ``path`` and ``compare``: the disc to
    diagnose and whether to compare it, filled in at the opening.
    """

    def __init__(
        self,
        project: Project | None,
        *,
        base_dir: Path,
        path: Path | None = None,
        compare: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._project = project
        self._base_dir = base_dir
        self._found: diagnosis.Diagnosis | None = None

        # Extension points: replaced by the tests to avoid modal dialogs.
        self.choose_folder: Callable[[Path], Path | None] = self._choose_folder_box
        self.choose_image: Callable[[Path], Path | None] = self._choose_image_box

        self.setObjectName("diagnosisDialog")
        self.setWindowTitle(tr("Diagnostiquer un disque"))
        self.setMinimumSize(720, 540)  # where the screen holds less, it is lowered (screen_fit)
        self._build()
        if path is not None:
            self.path_edit.setText(str(path))
        self.compare_check.setChecked(compare)
        self._refresh()

    # ------------------------------------------------------------------ construction
    def _build(self) -> None:
        layout = self.body_layout
        layout.setContentsMargins(24, 14, 24, 16)
        layout.setSpacing(8)
        holder = QWidget()
        form = settings_form(holder)
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText(
            tr("Dossier du disque (celui qui contient BDMV) ou image ISO")
        )
        self.folder_button = dialog_button(tr("Dossier…"), icon="folder")
        self.image_button = dialog_button(tr("Image ISO…"), icon="disc")
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.addWidget(self.path_edit, 1)
        row_layout.addWidget(self.folder_button)
        row_layout.addWidget(self.image_button)
        add_boxed_row(form, tr("Disque :"), row, self.path_edit)
        self.compare_check = QCheckBox(tr("Comparer au projet ouvert"))
        self.compare_check.setToolTip(
            tr(
                "Vérifier aussi que le disque contient ce que demande le projet : titres, "
                "chapitres, menus, boutons et destinations (dossier de disque seulement)"
            )
        )
        form.addRow("", self.compare_check)
        align_form_labels(form)
        layout.addWidget(holder)
        layout.addWidget(separator())
        layout.addWidget(SectionHeading(tr("Vérifications")))

        self.verdict_label = QLabel("")
        self.verdict_label.setObjectName("verdictLabel")
        self.verdict_label.setWordWrap(True)
        self.verdict_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.verdict_label.setVisible(False)
        layout.addWidget(self.verdict_label)

        self.report_view = _ReportView()
        self.report_view.setAccessibleName(tr("Vérifications"))  # the title of its group
        self.report_view.setObjectName("reportView")
        self.report_view.setPlaceholderText(
            tr(
                "Le disque est relu par les juges indépendants de BDStyler, puis ouvert par "
                "libbluray si ffprobe l'embarque. Un disque plein se lit en quelques minutes."
            )
        )
        layout.addWidget(self.report_view, 1)

        self.close_button = dialog_button(tr("Fermer"))
        self.diagnose_button = dialog_button(tr("Diagnostiquer"), "primary", "diagnose")
        self.diagnose_button.setDefault(True)
        self.footer_layout.addStretch(1)
        self.add_footer(self.close_button, self.diagnose_button)

        self.path_edit.textChanged.connect(self._refresh)
        self.folder_button.clicked.connect(self._browse_folder)
        self.image_button.clicked.connect(self._browse_image)
        self.diagnose_button.clicked.connect(self.start)
        self.close_button.clicked.connect(self.reject)

    # ------------------------------------------------------------------ state
    @property
    def found(self) -> diagnosis.Diagnosis | None:
        """The diagnosis shown; ``None`` before the first one, or when none could be made."""
        return self._found

    def _refresh(self) -> None:
        text = self.path_edit.text().strip()
        self.diagnose_button.setEnabled(bool(text))
        # a project asks things of a disc folder: of an image, only the UDF structures are read
        image = bool(text) and Path(text).is_file()
        self.compare_check.setEnabled(self._project is not None and not image)

    def preferred_size(self) -> QSize:
        """Wide as the concept drawing, and as high as its report asks."""
        return QSize(880, 660)

    # ------------------------------------------------------------------ diagnosis
    def start(self) -> None:
        """Diagnoses the disc of the field outside the interface thread, then shows the report.

        Cancel, in the progress dialog, stops the reading.
        """
        text = self.path_edit.text().strip()
        if not text:
            return
        path = Path(text)
        expected: ExpectedDisc | None = None
        if self.compare_check.isEnabled() and self.compare_check.isChecked():
            assert self._project is not None  # the box is only enabled with a project
            try:
                expected = diagnosis.expectations(self._project)
            except diagnosis.PlanError as exc:  # the project gives no disc to compare with
                self._fail(str(exc))
                return
        try:
            found = run_task(
                self,
                tr("Lecture du disque…"),
                lambda context: diagnosis.diagnose(path, expected=expected, context=context),
            )
        except diagnosis.DiagnosisError as exc:
            self._fail(str(exc))
            return
        except OperationCancelled:
            self._clear("■", tr("Diagnostic annulé."), None)
            return
        self._found = found
        problems = bool(found.problems)
        self._show_verdict(
            "✗" if problems else "✓",
            f"{diagnosis.verdict(found)}\n{found.path}",
            "error" if problems else "success",
        )
        self.report_view.setHtml(_html(diagnosis.report(found)))
        self._show_first_problem()

    def _show_first_problem(self) -> None:
        """Brings the first line that reports a problem into view, under the title of its part
        where both fit: the report starts with what the disc holds, which can fill the view.
        """
        view = self.report_view
        document = view.document()
        block = title = document.begin()
        while block.isValid() and not block.text().startswith(_MARKS[False][0]):
            if block.blockFormat().headingLevel():
                title = block
            block = block.next()
        if not block.isValid():
            return
        self.outer_layout.activate()  # the verdict has just appeared above the report
        layout = document.documentLayout()
        top = layout.blockBoundingRect(title).top()
        if layout.blockBoundingRect(block).bottom() - top > view.viewport().height():
            top = layout.blockBoundingRect(block).top()
        view.verticalScrollBar().setValue(int(top))

    def _fail(self, message: str) -> None:
        self._clear("✗", message, "error")

    def _clear(self, symbol: str, text: str, kind: str | None) -> None:
        """Shows ``text`` instead of a diagnosis: the previous report no longer applies."""
        self._found = None
        self.report_view.clear()
        self._show_verdict(symbol, text, kind)

    def _show_verdict(self, symbol: str, text: str, kind: str | None) -> None:
        self.verdict_label.setText(f"{symbol}  {text}")
        set_tone(self.verdict_label, kind)
        self.verdict_label.setVisible(True)

    # ------------------------------------------------------------------ buttons
    def _browse_folder(self) -> None:
        chosen = self.choose_folder(self._browsing_start())
        if chosen is not None:
            self.path_edit.setText(str(chosen))

    def _browse_image(self) -> None:
        chosen = self.choose_image(self._browsing_start())
        if chosen is not None:
            self.path_edit.setText(str(chosen))

    def _browsing_start(self) -> Path:
        """Where a file dialog starts: at the disc of the field, otherwise in ``base_dir``."""
        text = self.path_edit.text().strip()
        return Path(text) if text else self._base_dir

    def _choose_folder_box(self, start: Path) -> Path | None:
        chosen = QFileDialog.getExistingDirectory(
            self,
            tr("Dossier du disque à diagnostiquer"),
            dialog_start(VIDEOS, current=str(start)),
        )
        return Path(chosen) if chosen else None

    def _choose_image_box(self, start: Path) -> Path | None:
        chosen, _ = QFileDialog.getOpenFileName(
            self,
            tr("Image ISO"),
            dialog_start(VIDEOS, current=str(start)),
            tr("Images ISO (*.iso);;Tous les fichiers (*)"),
        )
        return Path(chosen) if chosen else None


# --------------------------------------------------------------------------- #
class _ReportView(QTextBrowser):
    """The report; its placeholder is wrapped, which a ``QTextEdit`` does not do."""

    def paintEvent(self, event: QPaintEvent) -> None:
        if not self.document().isEmpty() or not self.placeholderText():
            super().paintEvent(event)
            return
        painter = QPainter(self.viewport())
        painter.setPen(self.palette().placeholderText().color())
        margin = int(self.document().documentMargin())
        area = self.viewport().rect().adjusted(margin, margin, -margin, -margin)
        flags = Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap
        painter.drawText(area, int(flags), self.placeholderText())


def _html(sections: Sequence[diagnosis.Section]) -> str:
    """The report as rich text: each section under its title, each line after its mark."""
    parts: list[str] = []
    for section in sections:
        parts.append(
            f'<h3 style="margin-top: 12px; margin-bottom: 4px;">{escape(section.title)}</h3>'
        )
        for line in section.lines:
            symbol, kind = _MARKS[line.ok]
            mark = f'<span style="color: {tone(kind)};">{symbol}</span>' if kind else symbol
            text = escape(line.text).replace("\n", "<br>")
            parts.append(
                f'<p style="margin-top: 0; margin-bottom: 4px;">{mark}&nbsp;&nbsp;{text}</p>'
            )
    return "\n".join(parts)
