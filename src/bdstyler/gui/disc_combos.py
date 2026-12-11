"""The lists of the choices of the disc, as widgets (the tables are in
:mod:`bdstyler.core.disc_choices`): the combo of a setting, and the row of the frame rate of the
disc, which also says what suits the videos of the project.

Neither changes the project: they show what they are told and say what the user chose (``chosen``),
and the Compile dialog makes the choice a step that can be undone.
"""

from __future__ import annotations

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtGui import QStandardItemModel
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from bdstyler.core.disc_choices import (
    FRAME_RATE,
    DiscSetting,
    DiscValue,
    frame_rate_key,
    frame_rate_name,
)
from bdstyler.i18n import tr
from bdstyler.models import FrameRate

__all__ = ["RateChoice", "option_combo"]


def _fill(combo: QComboBox, setting: DiscSetting) -> None:
    """The options of ``setting``: each item has the name of its option, its key as data and, if
    the option says what it does, that as its tooltip.
    """
    for option in setting.options:
        combo.addItem(option.name, option.key)
        if option.hint:
            combo.setItemData(combo.count() - 1, option.tooltip, Qt.ItemDataRole.ToolTipRole)


def option_combo(setting: DiscSetting, current: DiscValue) -> QComboBox:
    """The list of the options of ``setting``, with ``current`` chosen."""
    combo = QComboBox()
    _fill(combo, setting)
    combo.setCurrentIndex(combo.findData(setting.option(current).key))
    return combo


class RateChoice(QWidget):
    """The frame rate of the disc: its list, and under it, when the videos of the project suit
    another rate than the one chosen, that rate and a button to take it.

    A rate that a disc cannot have (a project file written by hand, or by an older Android
    application) is the first item of the list, shown as not supported and impossible to choose
    again: the user sees what the project holds, and the disc writer's refusal is understood.
    """

    #: The user chose this rate (a ``FrameRate``), in the list or with the suggestion's button.
    chosen = Signal(object)

    def __init__(
        self, current: FrameRate, suggestion: FrameRate | None, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._rates = {
            option.key: option.value
            for option in FRAME_RATE.options
            if isinstance(option.value, FrameRate)
        }
        self._suggestion: FrameRate | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.combo = QComboBox()
        _fill(self.combo, FRAME_RATE)
        if self.combo.findData(frame_rate_key(current)) < 0:
            self._insert_unsupported(current)
        layout.addWidget(self.combo)
        self.setFocusProxy(self.combo)  # the label of the row names the list

        self.suggestion = QWidget()
        row = QHBoxLayout(self.suggestion)
        row.setContentsMargins(0, 0, 0, 0)
        self.suggestion_label = QLabel()
        self.suggestion_label.setWordWrap(True)
        self.suggestion_button = QPushButton()
        row.addWidget(self.suggestion_label, 1)
        row.addWidget(self.suggestion_button)
        layout.addWidget(self.suggestion)

        self.show_rate(current, suggestion)
        self.combo.currentIndexChanged.connect(self._picked)
        self.suggestion_button.clicked.connect(self._take_suggestion)

    def _insert_unsupported(self, rate: FrameRate) -> None:
        self.combo.insertItem(
            0,
            tr("{rate} (non prise en charge)").format(rate=frame_rate_name(rate)),
            frame_rate_key(rate),
        )
        self.combo.setItemData(
            0,
            tr(
                "BDStyler n'écrit pas de disque à cette cadence : choisissez-en une autre dans "
                "la liste"
            ),
            Qt.ItemDataRole.ToolTipRole,
        )
        model = self.combo.model()
        assert isinstance(model, QStandardItemModel)
        item = model.item(0)
        assert item is not None
        item.setEnabled(False)  # shown, never chosen

    def show_rate(self, current: FrameRate, suggestion: FrameRate | None) -> None:
        """Shows ``current`` as the rate chosen and ``suggestion`` as the one that suits the
        videos (``None``, or the rate chosen: nothing is suggested). Asks for nothing.
        """
        with QSignalBlocker(self.combo):
            self.combo.setCurrentIndex(self.combo.findData(frame_rate_key(current)))
        self.combo.setToolTip(self.combo.currentData(Qt.ItemDataRole.ToolTipRole) or "")
        suggested = suggestion if suggestion is not None and suggestion != current else None
        self._suggestion = suggested
        self.suggestion.setVisible(suggested is not None)
        if suggested is not None:
            name = frame_rate_name(suggested)
            self.suggestion_label.setText(
                tr("Suggestion pour vos vidéos : {rate}").format(rate=name)
            )
            self.suggestion_button.setText(tr("Utiliser {rate}").format(rate=name))
            note = tr(
                "La cadence la plus proche de celle de la plupart de vos vidéos (au prorata de "
                "leur durée) ; BDStyler ne change jamais la cadence du disque tout seul"
            )
            self.suggestion_label.setToolTip(note)
            self.suggestion_button.setToolTip(note)

    def _picked(self) -> None:
        rate = self._rates.get(self.combo.currentData())
        if rate is not None:
            self.chosen.emit(rate)

    def _take_suggestion(self) -> None:
        if self._suggestion is not None:
            self.chosen.emit(self._suggestion)
