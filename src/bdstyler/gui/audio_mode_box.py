"""The choice of what the disc does with the sound of an audio track, under the table of the audio
tracks of the title panel: a list (converted to AC-3 if needed, or the original sound kept —
EXPERIMENTAL), and, when the original sound was asked for and the format cannot take it, the
reason, so that the user is not left to find it in the warnings.

Like the other widgets of the panels, it shows what it is told and says what the user chose
(``chosen``): the panel makes the choice a step that can be undone, then shows the track again.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from bdstyler.core.audio_choices import AUDIO_MODE_OPTIONS, audio_mode_option
from bdstyler.i18n import tr
from bdstyler.models import AudioMode

from .properties_panel import ValueCombo
from .qt_utils import WrappedLabel, tone

__all__ = ["AudioModeBox"]


class AudioModeBox(QWidget):
    """The sound of the track selected: its list, and under it why the original sound cannot be
    kept, when it cannot.
    """

    #: The user chose this sound (an ``AudioMode``) for the selected track.
    chosen = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        # The name of the list stands above it: beside it, it would widen the panel in some
        # languages (the panel has no room, see ``TitlePanel._build_playback``).
        self.label = QLabel(tr("Son de la piste sélectionnée"))
        self.combo = ValueCombo()
        self.combo.set_options([(option.value, option.name) for option in AUDIO_MODE_OPTIONS])
        for index, option in enumerate(AUDIO_MODE_OPTIONS):
            self.combo.setItemData(index, option.tooltip, Qt.ItemDataRole.ToolTipRole)
        self.label.setBuddy(self.combo)
        self.reason = WrappedLabel()
        layout.addWidget(self.label)
        layout.addWidget(self.combo)
        layout.addWidget(self.reason)
        self.combo.activated.connect(self._activated)
        self.restyle()
        self.show_track(None)

    def restyle(self) -> None:
        """The sentence takes the tone of warnings of the mode that is on, light or dark."""
        self.reason.setStyleSheet(f"color: {tone('warning')};")

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange:
            self.restyle()  # the system went from light to dark, or back

    def show_track(self, mode: AudioMode | None, refusal: str = "") -> None:
        """Shows ``mode`` as the sound of the track selected; ``None``: no track can be chosen
        (none is selected, or it is not burned), the list is shown disabled. ``refusal``: the
        sentence that says that the original sound cannot be kept and what the disc does instead
        (empty: nothing to say). Asks for nothing.
        """
        shown = AudioMode.AUTO if mode is None else mode
        self.combo.select_value(shown)
        self.combo.setToolTip(audio_mode_option(shown).tooltip)
        self.combo.setEnabled(mode is not None)
        self.reason.setText(refusal if mode is not None else "")
        self.reason.setVisible(bool(self.reason.text()))

    def _activated(self, index: int) -> None:
        mode = self.combo.value_at(index)
        if isinstance(mode, AudioMode):
            self.chosen.emit(mode)
