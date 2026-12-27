"""Dialog to choose an instant of a title on its picture (the instant of a button's thumbnail).

:class:`FramePickerDialog` holds a :class:`~bdstyler.gui.frame_preview.FramePreview` and the
instant in ``HH:MM:SS.mmm``, which can be typed as well as moved to. It answers with
:attr:`FramePickerDialog.time_ms`, the instant of the picture shown (snapped to a picture when
the title has a video), once the user accepts. Without a picture (a file that is gone, ffmpeg
failing) a message stands in its place and a typed instant is still returned.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialogButtonBox,
    QHBoxLayout,
    QLineEdit,
    QWidget,
)

from bdstyler.core.chapters import format_timecode, parse_timecode
from bdstyler.i18n import tr
from bdstyler.models import Title

from .design.dialog import SIDE_MARGIN, ShellDialog
from .design.style_dialogs import add_footer_box, size_to_content
from .design.widgets import ElidedLabel, label
from .frame_preview import FramePreview

__all__ = ["FramePickerDialog"]

_MIN_WIDTH = 560


def _parses(text: str) -> bool:
    try:
        parse_timecode(text)
    except ValueError:
        return False
    return True


class FramePickerDialog(ShellDialog):
    """The picture of ``title`` to move through, opened at ``time_ms``."""

    def __init__(self, title: Title, time_ms: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Choisir l'image de la vignette"))
        self.setMinimumWidth(_MIN_WIDTH)
        #: True while an instant typed by the user is being handed to the preview: the field is
        #: not written over under the cursor (it is, once the user is done: ``_finish_typing``).
        self._typing = False

        self.preview = FramePreview()
        self.preview.set_source(title)
        self.preview.seek(time_ms, now=True)  # a hidden preview only keeps it: shown, it asks
        self.preview.timeChanged.connect(self._on_time_changed)
        self.preview.hide_instant()  # the field below shows it, and takes a typed one
        for button in self.preview.step_buttons:
            button.setProperty("variant", "box")

        self.time_input = QLineEdit(format_timecode(self.preview.time_ms))
        self.time_input.setPlaceholderText(tr("HH:MM:SS.mmm"))
        self.time_input.setAccessibleName(tr("Instant de la vignette"))
        self.time_input.textChanged.connect(self._on_text_changed)
        self.time_input.textEdited.connect(self._on_text_edited)
        self.time_input.editingFinished.connect(self._finish_typing)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.ok_button = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.ok_button.setText(tr("Choisir cette image"))
        self.ok_button.setProperty("variant", "primary")
        cancel = self.buttons.button(QDialogButtonBox.StandardButton.Cancel)
        cancel.setProperty("variant", "secondary")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(label(tr("Instant"), "muted"))
        row.addWidget(self.time_input, 1)
        layout = self.body_layout
        layout.setContentsMargins(SIDE_MARGIN, 12, SIDE_MARGIN, 12)
        layout.setSpacing(10)
        layout.addWidget(ElidedLabel(title.name, "name"))
        layout.addWidget(self.preview)
        layout.addLayout(row)
        add_footer_box(self, self.buttons)
        # Opened at the size of its content: the dialog's own size hint ignores that the picture
        # is as high as it is wide, and is narrower than the minimum, so the picture would be
        # drawn small between two empty bars. A square picture, in a dialog taller than the
        # screen, takes what is left.
        size_to_content(self)

    @property
    def time_ms(self) -> int:
        """The instant of the picture shown."""
        return self.preview.time_ms

    # ------------------------------------------------------------------ the instant
    def _on_time_changed(self, ms: int) -> None:
        """The preview moved (slider, buttons, keys): the field says where it is."""
        if not self._typing:
            self.time_input.setText(format_timecode(ms))

    def _on_text_changed(self, text: str) -> None:
        self.ok_button.setEnabled(_parses(text))

    def _on_text_edited(self, text: str) -> None:
        """A typed instant moves the preview as soon as it reads as one; a text that does not
        (yet) leaves it, and cannot be accepted.
        """
        try:
            time_ms = parse_timecode(text)
        except ValueError:
            return
        self._typing = True
        try:
            self.preview.seek(time_ms)
        finally:
            self._typing = False

    def _finish_typing(self) -> None:
        """The user is done with the field (Enter, or the focus left it): an instant that reads
        as one is shown as the instant of the picture, which is the one the dialog answers with.
        A text that does not stays as it is, and cannot be accepted.
        """
        if _parses(self.time_input.text()):
            self.time_input.setText(format_timecode(self.preview.time_ms))
