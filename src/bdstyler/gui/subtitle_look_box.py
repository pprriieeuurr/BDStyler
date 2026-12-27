"""The "Subtitles" group of the Compile dialog: the look of the subtitles that BDStyler draws from
a text (subtitle files, text tracks of a video), and the preview of it.

One list for the size of the letters, one for their color, one for the width of their outline and
one for the distance to the edge of the picture, from
:data:`~bdstyler.core.disc_choices.SUBTITLE_SIZE` and the like, one for the font, which lists the
families of the machine (:mod:`bdstyler.gui.font_choice`), a check box for the box behind the text
(EXPERIMENTAL, :data:`~bdstyler.core.disc_choices.SUBTITLE_BOX`), and under them the sample that
shows what they make together (:mod:`bdstyler.gui.subtitle_preview`). The group changes nothing of
the project: it shows the disc settings it is told (:meth:`show_disc`, which tells nothing back)
and says what the user chose (``chosen``: the field and its new value, a ``bool`` for the box and
a ``str`` for the font), and the Compile dialog makes the choice a step that can be undone.
"""

from __future__ import annotations

from collections.abc import Collection

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import QComboBox, QGridLayout, QGroupBox, QLabel, QVBoxLayout, QWidget

from bdstyler.core.disc_choices import (
    SUBTITLE_BOX,
    SUBTITLE_COLOR,
    SUBTITLE_FONT_FIELD,
    SUBTITLE_MARGIN,
    SUBTITLE_OUTLINE,
    SUBTITLE_SIZE,
    DiscSetting,
    DiscValue,
)
from bdstyler.gui.disc_combos import option_combo
from bdstyler.gui.font_choice import FontChoice
from bdstyler.gui.qt_utils import plain_tooltip
from bdstyler.gui.subtitle_preview import SubtitlePreview
from bdstyler.gui.toggle_box import ToggleBox
from bdstyler.i18n import tr
from bdstyler.models import DiscSettings

__all__ = ["SubtitleLookBox"]


class SubtitleLookBox(QGroupBox):
    """The look of the subtitles of the disc, with its preview."""

    #: The user chose a value: the field of the disc settings and the value, an option of a list,
    #: a ``bool`` for the box or the family (a ``str``) of the font (not emitted by
    #: :meth:`show_disc`).
    chosen = Signal(str, object)

    def __init__(
        self,
        disc: DiscSettings,
        families: Collection[str] = (),
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(tr("Sous-titres"), parent)
        self.setToolTip(
            plain_tooltip(
                tr(
                    "Aspect des sous-titres dessinés à partir d'un texte (fichiers de sous-titres, "
                    "pistes texte des vidéos) : taille, couleur, contour, marge, fond et police. "
                    "Une piste PGS copiée d'une vidéo garde le sien."
                )
            )
        )
        # Two lists to a row: the group is as high as a row of lists and a preview, and no higher
        # than the output and the encoding at its left, whatever the lists that come to it.
        grid = QGridLayout()
        self.size_combo = self._combo(grid, tr("Taille :"), SUBTITLE_SIZE, disc.subtitle_size)
        self.color_combo = self._combo(grid, tr("Couleur :"), SUBTITLE_COLOR, disc.subtitle_color)
        self.outline_combo = self._combo(
            grid, tr("Contour :"), SUBTITLE_OUTLINE, disc.subtitle_outline
        )
        self.margin_combo = self._combo(grid, tr("Marge :"), SUBTITLE_MARGIN, disc.subtitle_margin)
        self.font_choice = FontChoice(disc.subtitle_font, families)
        font_label = QLabel(tr("Police :"))
        # the label names the box: a screen reader does not follow it to the list inside, which
        # takes it as its name and, for Linux and macOS, as its description
        font_label.setBuddy(self.font_choice)
        self.font_choice.combo.setAccessibleName(font_label.text())
        self.font_choice.combo.setAccessibleDescription(font_label.text())
        grid.addWidget(font_label, 2, 0)
        grid.addWidget(self.font_choice, 2, 1, 1, 3)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        self._combos = {
            setting.field: combo
            for setting, combo in (
                (SUBTITLE_SIZE, self.size_combo),
                (SUBTITLE_COLOR, self.color_combo),
                (SUBTITLE_OUTLINE, self.outline_combo),
                (SUBTITLE_MARGIN, self.margin_combo),
            )
        }
        self.box_check = ToggleBox(SUBTITLE_BOX, disc.subtitle_box)
        self.preview = SubtitlePreview(disc)
        self.preview.setToolTip(
            plain_tooltip(
                tr(
                    "Aperçu avec les réglages du disque : un sous-titre de deux lignes, dessiné "
                    "comme BDStyler le fera pour le disque. Le pointillé est la zone sûre des "
                    "titres, que les sous-titres ne quittent pas avec la police par défaut. Une "
                    "piste qui a sa propre couleur ou sa propre taille n'est pas montrée ici."
                )
            )
        )
        layout = QVBoxLayout(self)
        layout.addLayout(grid)
        layout.addWidget(self.box_check)
        layout.addWidget(self.preview, 0, Qt.AlignmentFlag.AlignHCenter)
        for setting in self._settings():
            combo = self._combos[setting.field]
            combo.currentIndexChanged.connect(lambda _=0, name=setting: self._picked(name))
        self.box_check.chosen.connect(lambda checked: self.chosen.emit(SUBTITLE_BOX.field, checked))
        self.font_choice.chosen.connect(
            lambda family: self.chosen.emit(SUBTITLE_FONT_FIELD, family)
        )

    def show_disc(self, disc: DiscSettings) -> None:
        """Shows the look of ``disc``: the four lists, the font and the box as it says, and the
        sample. Tells nothing.
        """
        for setting in self._settings():
            combo = self._combos[setting.field]
            with QSignalBlocker(combo):
                combo.setCurrentIndex(
                    combo.findData(setting.option(getattr(disc, setting.field)).key)
                )
            self._explain(combo)
        self.font_choice.show_font(disc.subtitle_font)
        self.box_check.set_value(disc.subtitle_box)
        self.preview.show_look(disc)

    # ------------------------------------------------------------------ internals
    @staticmethod
    def _settings() -> tuple[DiscSetting, ...]:
        return SUBTITLE_SIZE, SUBTITLE_COLOR, SUBTITLE_OUTLINE, SUBTITLE_MARGIN

    def _combo(
        self, grid: QGridLayout, label: str, setting: DiscSetting, current: DiscValue
    ) -> QComboBox:
        """A list and its label, in the next cell of ``grid``: two lists to a row."""
        combo = option_combo(setting, current)
        text = QLabel(label)
        text.setBuddy(combo)
        row, column = divmod(grid.count() // 2, 2)
        grid.addWidget(text, row, 2 * column)
        grid.addWidget(combo, row, 2 * column + 1)
        self._explain(combo)
        return combo

    @staticmethod
    def _explain(combo: QComboBox) -> None:
        """The closed list says what the option chosen does, as the open list does for each."""
        combo.setToolTip(combo.currentData(Qt.ItemDataRole.ToolTipRole) or "")

    def _picked(self, setting: DiscSetting) -> None:
        combo = self._combos[setting.field]
        self._explain(combo)
        value = setting.options[combo.currentIndex()].value
        self.chosen.emit(setting.field, value)
