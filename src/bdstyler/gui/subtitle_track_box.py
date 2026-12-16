"""The look of one subtitle track, under the table of the subtitle tracks of the title panel: its
color and its size, each a list whose first entry is "like the disc" (what a track has until it is
given one of its own), and, for a track that is copied from the video, the sentence that says that
it keeps the pictures it has.

Like the other widgets of the panels, it shows what it is told and says what the user chose
(``chosen``): the panel makes the choice a step that can be undone, then shows the track again.
Only a track that is drawn from a text has a look to choose; for the others the lists are shown
disabled, with the values the project holds (a track that is not checked keeps its look).
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFormLayout, QLabel, QVBoxLayout, QWidget

from bdstyler.core.subtitle_choices import (
    SUBTITLE_TRACK_COLORS,
    SUBTITLE_TRACK_SIZES,
    TrackLookOption,
    track_look_option,
)
from bdstyler.i18n import tr
from bdstyler.models import SubtitleColor, SubtitleSize

from .properties_panel import ValueCombo
from .qt_utils import WrappedLabel, tone

__all__ = ["SubtitleTrackBox"]


class SubtitleTrackBox(QWidget):
    """The color and the size of the subtitle track selected: two lists, and under them what the
    track keeps of its own when it cannot have a look of its own.
    """

    #: The user chose a color and a size (a ``SubtitleColor`` and a ``SubtitleSize``, or ``None``
    #: for the disc's) for the selected track: both lists, as they stand after the choice.
    chosen = Signal(object, object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.label = QLabel(tr("Aspect de la piste sélectionnée"))
        self.color_combo = _combo(SUBTITLE_TRACK_COLORS)
        self.size_combo = _combo(SUBTITLE_TRACK_SIZES)
        # The name of each list stands above it, as in the playback group of the panel: beside
        # it, a name would widen a panel that has no room.
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        form.addRow(tr("Couleur"), self.color_combo)
        form.addRow(tr("Taille"), self.size_combo)
        self.reason = WrappedLabel()
        self.reason.setStyleSheet(f"color: {tone('warning')};")
        layout.addWidget(self.label)
        layout.addLayout(form)
        layout.addWidget(self.reason)
        self.color_combo.activated.connect(self._activated)
        self.size_combo.activated.connect(self._activated)
        self.show_none()

    def show_track(
        self,
        color: SubtitleColor | None,
        size: SubtitleSize | None,
        *,
        editable: bool = True,
        reason: str = "",
    ) -> None:
        """Shows the look of the track selected: its ``color`` and ``size`` (``None``: the
        disc's). ``editable`` False: the lists are shown disabled (the track is not checked, or it
        is copied), and ``reason`` is the sentence that says why when there is one to say. Asks for
        nothing.
        """
        self._show(self.color_combo, SUBTITLE_TRACK_COLORS, color)
        self._show(self.size_combo, SUBTITLE_TRACK_SIZES, size)
        self.color_combo.setEnabled(editable)
        self.size_combo.setEnabled(editable)
        self.reason.setText(reason)
        self.reason.setVisible(bool(reason))

    def show_none(self) -> None:
        """No track can be chosen (none is selected): the lists are disabled, on "like the disc"."""
        self.show_track(None, None, editable=False)

    @staticmethod
    def _show(
        combo: ValueCombo,
        options: tuple[TrackLookOption, ...],
        value: SubtitleColor | SubtitleSize | None,
    ) -> None:
        combo.select_value(value)
        combo.setToolTip(track_look_option(options, value).tooltip)

    def _activated(self, _index: int) -> None:
        color = self.color_combo.value_at(self.color_combo.currentIndex())
        size = self.size_combo.value_at(self.size_combo.currentIndex())
        self.chosen.emit(color, size)


def _combo(options: tuple[TrackLookOption, ...]) -> ValueCombo:
    combo = ValueCombo()
    combo.set_options([(option.value, option.name) for option in options])
    for index, option in enumerate(options):
        combo.setItemData(index, option.tooltip, Qt.ItemDataRole.ToolTipRole)
    return combo
