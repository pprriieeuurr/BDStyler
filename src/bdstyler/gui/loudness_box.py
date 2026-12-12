"""The box that sets the loudness of a disc: every sound that BDStyler encodes is brought to one
level (since 1.3.0, :mod:`bdstyler.bdmv.loudness`).

A check box with the label and the tooltip of its description
(:data:`~bdstyler.core.disc_choices.NORMALIZE_LOUDNESS`). It changes nothing of the project: it
shows the value it is told and says what the user chose (``chosen``), and the Compile dialog makes
the choice a step that can be undone.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QWidget

from bdstyler.core.disc_choices import NORMALIZE_LOUDNESS
from bdstyler.gui.qt_utils import plain_tooltip

__all__ = ["LoudnessBox"]


class LoudnessBox(QCheckBox):
    """The check box of the loudness of the disc."""

    #: The user checked or unchecked the box: the new value (a ``bool``). Not emitted by
    #: :meth:`set_value`.
    chosen = Signal(bool)

    def __init__(self, value: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(NORMALIZE_LOUDNESS.name, parent)
        # a long text that Qt must wrap, and that is not to be taken for rich text by chance
        self.setToolTip(plain_tooltip(NORMALIZE_LOUDNESS.tooltip))
        self.setChecked(value)
        self.clicked.connect(self.chosen)  # the user only: ``toggled`` also tells a set_value

    def set_value(self, value: bool) -> None:
        """Shows ``value``, without telling that the user chose it."""
        self.setChecked(value)  # ``clicked`` is the user's: this one tells nothing
