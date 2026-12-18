"""The box that sets the loudness of a disc: every sound that BDStyler encodes is brought to one
level (since 1.3.0, :mod:`bdstyler.bdmv.loudness`).

A check box with the label and the tooltip of its description
(:data:`~bdstyler.core.disc_choices.NORMALIZE_LOUDNESS`): the
:class:`~bdstyler.gui.toggle_box.ToggleBox` of that toggle.
"""

from __future__ import annotations

from PySide6.QtWidgets import QWidget

from bdstyler.core.disc_choices import NORMALIZE_LOUDNESS
from bdstyler.gui.toggle_box import ToggleBox

__all__ = ["LoudnessBox"]


class LoudnessBox(ToggleBox):
    """The check box of the loudness of the disc."""

    def __init__(self, value: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(NORMALIZE_LOUDNESS, value, parent)
