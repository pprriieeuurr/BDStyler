"""A check box for a field of the disc that is on or off, one of
:data:`~bdstyler.core.disc_choices.DISC_TOGGLES`: the loudness of the disc, the box behind the
subtitles.

It shows the label and the tooltip of its description and changes nothing of the project: it shows
the value it is told (:meth:`ToggleBox.set_value`, which tells nothing back) and says what the user
chose (``chosen``), and the Compile dialog makes the choice a step that can be undone.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QWidget

from bdstyler.core.disc_choices import DiscToggle
from bdstyler.gui.qt_utils import plain_tooltip

__all__ = ["ToggleBox"]


class ToggleBox(QCheckBox):
    """The check box of one toggle of the disc."""

    #: The user checked or unchecked the box: the new value (a ``bool``). Not emitted by
    #: :meth:`set_value`.
    chosen = Signal(bool)

    def __init__(
        self, toggle: DiscToggle, value: bool = False, parent: QWidget | None = None
    ) -> None:
        super().__init__(toggle.name, parent)
        #: What the box is for: its field, its texts (not named ``toggle``: a button has a method of
        #: that name).
        self.description = toggle
        # a long text that Qt must wrap, and that is not to be taken for rich text by chance
        self.setToolTip(plain_tooltip(toggle.tooltip))
        self.setChecked(value)
        self.clicked.connect(self.chosen)  # the user only: ``toggled`` also tells a set_value

    def set_value(self, value: bool) -> None:
        """Shows ``value``, without telling that the user chose it."""
        self.setChecked(value)  # ``clicked`` is the user's: this one tells nothing
