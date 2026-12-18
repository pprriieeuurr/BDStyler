"""The font of the subtitles drawn from a text, in the Compile dialog: a list of the font families
of the machine, the usual sans-serif first.

The list holds what the machine has (``QFontDatabase.families()``, given by the dialog: the
widget asks Qt for nothing). The project may hold a family that this machine lacks, because it was
made on another computer: it stays chosen, as the first item of the list, shown as not found here
and impossible to choose again, as the frame rate of a disc that BDStyler does not write is in
:class:`~bdstyler.gui.disc_combos.RateChoice` — nothing is changed behind the user's back, and the
dialog says in its checks that the subtitles will be drawn with the usual font.

The widget changes nothing of the project: it shows the font it is told (:meth:`show_font`, which
tells nothing back) and says what the user chose (``chosen``: the family, empty for the usual font),
and the Compile dialog makes the choice a step that can be undone.
"""

from __future__ import annotations

from collections.abc import Collection

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtGui import QStandardItemModel
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QWidget

from bdstyler.core.subtitle_look import installed
from bdstyler.gui.qt_utils import plain_tooltip
from bdstyler.i18n import tr

__all__ = ["FontChoice"]

#: How many families the open list shows before it scrolls.
_VISIBLE_FAMILIES = 14
#: The width of the closed list, in characters: a family of the machine, however long its name,
#: never widens the dialog (the width of a list follows its longest item otherwise, and the
#: fonts of a machine are nobody's business to the layout).
_CONTENTS_LENGTH = 16


class FontChoice(QWidget):
    """The font family of the subtitles, as a list: the usual font, then the families of the
    machine, and the family of the project when the machine lacks it.
    """

    #: The user chose this family (``""``: the usual font).
    chosen = Signal(str)

    def __init__(
        self, current: str, families: Collection[str], parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.combo = QComboBox()
        self.combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.combo.setMinimumContentsLength(_CONTENTS_LENGTH)
        self.combo.setMaxVisibleItems(_VISIBLE_FAMILIES)
        layout.addWidget(self.combo)
        self.setFocusProxy(self.combo)  # the label of the row names the list
        self._has_missing_item = False  # the first item is the family that the machine lacks
        self._fill(families)
        self.show_font(current)
        self.combo.currentIndexChanged.connect(self._picked)

    def show_font(self, current: str, families: Collection[str] | None = None) -> None:
        """Shows ``current`` as the font chosen (``""``: the usual one), with ``families`` as the
        list if it is given. Asks for nothing.
        """
        if families is not None:
            self._fill(families)
        current = current.strip()
        with QSignalBlocker(self.combo):
            self._drop_missing()
            index = self._find(current)
            if index < 0:
                self._insert_missing(current)
                index = 0
            self.combo.setCurrentIndex(index)
        self.combo.setToolTip(self.combo.currentData(Qt.ItemDataRole.ToolTipRole) or "")

    def _fill(self, families: Collection[str]) -> None:
        """The list: the usual font, then each family of the machine once, in alphabetical order
        (what the machine says, the case aside).
        """
        names = sorted(
            {name.strip() for name in families if name.strip()},
            key=lambda name: (name.casefold(), name),  # a total order: the set has none
        )
        self._has_missing_item = False
        with QSignalBlocker(self.combo):
            self.combo.clear()
            self.combo.addItem(tr("Police par défaut"), "")
            self.combo.setItemData(
                0,
                plain_tooltip(
                    tr(
                        "La première des polices sans empattement habituelles que la machine "
                        "possède (Arial, Helvetica, Liberation Sans, DejaVu Sans, Segoe UI) : "
                        "celle de tous les disques faits jusqu'ici."
                    )
                ),
                Qt.ItemDataRole.ToolTipRole,
            )
            for name in names:
                self.combo.addItem(name, name)

    def _find(self, current: str) -> int:
        """The place in the list of ``current`` (``""`` is the usual font), ``-1`` if it has none:
        a family is found as the machine finds it, whatever the case of its letters.
        """
        if not current:
            return 0
        for index in range(self.combo.count()):
            data = self.combo.itemData(index)
            if data and installed(current, [data]):
                return index
        return -1

    def _drop_missing(self) -> None:
        if self._has_missing_item:
            self.combo.removeItem(0)
            self._has_missing_item = False

    def _insert_missing(self, family: str) -> None:
        """``family``, which the machine lacks, as the first item: kept, shown as not found here,
        never chosen again.
        """
        self.combo.insertItem(0, tr("{font} (absente)").format(font=family), family)
        self.combo.setItemData(
            0,
            plain_tooltip(
                tr(
                    "Le projet garde cette police, mais elle n'est pas installée ici : les "
                    "sous-titres seront dessinés avec la police habituelle. Choisissez-en une "
                    "autre dans la liste, ou ouvrez le projet sur un ordinateur qui l'a."
                )
            ),
            Qt.ItemDataRole.ToolTipRole,
        )
        model = self.combo.model()
        assert isinstance(model, QStandardItemModel)
        item = model.item(0)
        assert item is not None
        item.setEnabled(False)  # shown, never chosen
        self._has_missing_item = True

    def _picked(self) -> None:
        self.combo.setToolTip(self.combo.currentData(Qt.ItemDataRole.ToolTipRole) or "")
        self.chosen.emit(str(self.combo.currentData()))
