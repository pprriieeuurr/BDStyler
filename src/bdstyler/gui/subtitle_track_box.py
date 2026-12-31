"""The settings of one subtitle track, under the table of the subtitle tracks of the title panel:
its color and its size, each a list whose first entry is "like the disc" (what a track has until it
is given one of its own), and, for a track that is copied from the video, the sentence that says
that it keeps the pictures it has; and its time offset, a number of milliseconds that moves every
screen of the track.

Without a track there is nothing to set: one line says so, the settings are hidden.

Like the other widgets of the panels, it shows what it is told and says what the user chose
(``chosen``, ``offsetChosen``): the panel makes the choice a step that can be undone, then shows
the track again. Only a track that is drawn from a text has a look to choose; for the others the
lists are shown disabled, with the values the project holds (a track that is not checked keeps its
look). The offset is for every track that is on the disc, a copied one included.

The forced flag (EXPERIMENTAL) is a check box under the offset: it is for the tracks that are drawn
or converted; a copied PGS track keeps the flags it has, and a sentence says so under the box.

Keeping the styles of an ASS or SSA file or stream (EXPERIMENTAL) is a check box under the forced
flag, for those tracks only: the track is then drawn in the colors and at the places its file says,
so the list of colors is shown disabled, with a sentence that says where the colors come from.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtWidgets import QCheckBox, QFormLayout, QLabel, QSpinBox, QVBoxLayout, QWidget

from bdstyler.core.subtitle_choices import (
    SUBTITLE_TRACK_COLORS,
    SUBTITLE_TRACK_SIZES,
    TrackLookOption,
    track_look_option,
)
from bdstyler.i18n import tr
from bdstyler.models import MAX_SUBTITLE_OFFSET_MS, SubtitleColor, SubtitleSize

from .design.widgets import set_tone
from .properties_panel import ValueCombo
from .qt_utils import WrappedLabel

__all__ = ["SubtitleTrackBox"]

#: What the arrows of the offset move it by (ms): a few frames; any whole number can be typed.
_OFFSET_STEP_MS = 100


class SubtitleTrackBox(QWidget):
    """The color, the size and the time offset of the subtitle track selected: two lists and a
    number, and what the track keeps of its own when it cannot have a look of its own.
    """

    #: The user chose a color and a size (a ``SubtitleColor`` and a ``SubtitleSize``, or ``None``
    #: for the disc's) for the selected track: both lists, as they stand after the choice.
    chosen = Signal(object, object)
    #: The user chose a time offset, in whole milliseconds, for the selected track.
    offsetChosen = Signal(int)
    #: The user ticked or cleared the forced flag of the selected track.
    forcedChosen = Signal(bool)
    #: The user ticked or cleared "keep the styles of the file" of the selected track.
    stylesChosen = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.none_label = WrappedLabel(tr("Sélectionnez une piste pour la régler."))
        self.none_label.setProperty("role", "subtle")
        self.settings = QWidget()
        layout = QVBoxLayout(self.settings)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.label = QLabel(tr("Réglages de la piste sélectionnée"))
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
        # the offset has nothing to do with the look: it comes after what says why the look cannot
        # be chosen, not between the lists and that sentence
        timing = QFormLayout()
        timing.setContentsMargins(0, 0, 0, 0)
        timing.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        self.offset_spin = _offset_spin()
        timing.addRow(tr("Décalage"), self.offset_spin)
        self.forced_check = _forced_check()
        self.forced_reason = WrappedLabel()
        self.styles_check = _styles_check()
        for sentence in (self.reason, self.forced_reason):
            set_tone(sentence, "warning")
        layout.addWidget(self.label)
        layout.addLayout(form)
        layout.addWidget(self.reason)
        layout.addLayout(timing)
        layout.addWidget(self.forced_check)
        layout.addWidget(self.forced_reason)
        layout.addWidget(self.styles_check)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.none_label)
        outer.addWidget(self.settings)
        self.color_combo.activated.connect(self._activated)
        self.size_combo.activated.connect(self._activated)
        self.offset_spin.valueChanged.connect(self.offsetChosen)
        self._offset_key: object = None  # the track whose offset the spin box shows
        self.forced_check.clicked.connect(self.forcedChosen)  # the user's click, not show_track
        self.styles_check.clicked.connect(self.stylesChosen)
        self.show_none()

    @property
    def track_key(self) -> object:
        """The ``key`` of the track shown (:meth:`show_track`); ``None``: none."""
        return self._offset_key

    def show_track(
        self,
        color: SubtitleColor | None,
        size: SubtitleSize | None,
        *,
        editable: bool = True,
        reason: str = "",
        offset_ms: int = 0,
        offset_editable: bool = True,
        forced: bool = False,
        forced_editable: bool = True,
        forced_reason: str = "",
        keep_styles: bool = False,
        keep_styles_editable: bool = False,
        color_editable: bool | None = None,
        key: object = None,
    ) -> None:
        """Shows the settings of the track selected: its ``color`` and ``size`` (``None``: the
        disc's), its ``offset_ms``, whether it is ``forced`` and whether it ``keep_styles``.
        ``editable`` False: the lists are shown disabled (the track is not checked, or it is
        copied), and ``reason`` is the sentence that says why when there is one to say;
        ``color_editable`` False (``None``: as ``editable``): the list of colors alone is shown
        disabled (the colors come from the file); ``offset_editable`` False: the offset is shown
        disabled (the track is not on the disc); ``forced_editable`` False: the box is shown
        disabled, with ``forced_reason`` under it when there is one to say;
        ``keep_styles_editable`` False: the box of the styles is shown disabled (the track is not
        checked, or it is no ASS or SSA one). Asks for nothing: what is shown is not what the
        user chose.
        """
        self._show(self.color_combo, SUBTITLE_TRACK_COLORS, color)
        self._show(self.size_combo, SUBTITLE_TRACK_SIZES, size)
        self.color_combo.setEnabled(editable if color_editable is None else color_editable)
        self.size_combo.setEnabled(editable)
        # An offset being typed stays while the same track (``key``) keeps the same one: the
        # spin box holds the offset entered last until then.
        spin = self.offset_spin
        if key != self._offset_key or spin.value() != offset_ms or not offset_editable:
            was = spin.blockSignals(True)
            spin.setValue(offset_ms)
            spin.blockSignals(was)
            if key != self._offset_key and spin.hasFocus():
                spin.selectAll()  # another track: typing replaces its offset, Delete stays here
        self._offset_key = key
        spin.setEnabled(offset_editable)
        self.forced_check.setChecked(forced)  # ``clicked`` is the user's: this announces nothing
        self.forced_check.setEnabled(forced_editable)
        self.styles_check.setChecked(keep_styles)
        self.styles_check.setEnabled(keep_styles_editable)
        self.reason.setText(reason)
        self.reason.setVisible(bool(reason))
        self.forced_reason.setText(forced_reason)
        self.forced_reason.setVisible(bool(forced_reason))
        self._show_settings(True)

    def show_none(self) -> None:
        """No track can be chosen (none is selected): the settings, disabled on "like the disc", 0,
        not forced and not kept, give way to a line that says to select one."""
        self.show_track(None, None, editable=False, offset_editable=False, forced_editable=False)
        self._show_settings(False)

    def _show_settings(self, shown: bool) -> None:
        self.settings.setVisible(shown)
        self.none_label.setVisible(not shown)

    def event(self, event: QEvent) -> bool:
        handled = super().event(event)
        # sentences came, went or wrapped anew: the box takes the height of all its lines at its
        # width (the form that holds it kept a row height from before, and its controls were
        # drawn over each other)
        layout = self.layout()
        if event.type() == QEvent.Type.LayoutRequest and layout is not None and self.width() > 0:
            # -1 without a sentence that wraps: the layout needs no height for this width
            needed = max(0, layout.totalHeightForWidth(self.width()))
            if needed != self.minimumHeight():
                self.setMinimumHeight(needed)
                self._have_the_rows_measured_again()
        return handled

    def _have_the_rows_measured_again(self) -> None:
        """The form that holds the box may have measured its rows with the height that the box
        had before, and QFormLayout can go on with what it worked out then: the text under the
        box was drawn over its last lines. Once every change has reached it, it measures again.
        """
        holder = self.parentWidget()
        form = holder.layout() if holder is not None else None
        if form is not None:
            QTimer.singleShot(0, form, form.invalidate)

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


def _offset_spin() -> QSpinBox:
    """The offset of the track, in milliseconds. A change is announced when it is entered (the
    arrows, the wheel, Enter or leaving the field), not at every digit typed."""
    spin = QSpinBox()
    spin.setRange(-MAX_SUBTITLE_OFFSET_MS, MAX_SUBTITLE_OFFSET_MS)
    spin.setSingleStep(_OFFSET_STEP_MS)
    spin.setSuffix(" ms")
    spin.setKeyboardTracking(False)
    spin.setToolTip(
        tr(
            "Décale toute la piste, en millisecondes : un nombre positif retarde les sous-titres, "
            "un nombre négatif les avance. Ce que le décalage pousse avant le début de la vidéo "
            "ou après sa fin n'est pas gravé ; la compilation en donne le nombre."
        )
    )
    return spin


def _forced_check() -> QCheckBox:
    """The forced flag of the track: EXPERIMENTAL, and the tooltip says what is not known."""
    check = QCheckBox(tr("Piste forcée (expérimental)"))
    check.setToolTip(
        tr(
            "Marque chaque sous-titre de la piste comme « forcé » (expérimental : jamais essayé "
            "sur une platine). Qu'une platine affiche une piste forcée quand les sous-titres sont "
            "coupés dépend de la piste de sous-titres qu'elle garde sélectionnée, ce que BDStyler "
            "ne commande pas (voir le guide avancé, en anglais : « Compatibility and limits »). "
            "Une piste PGS reprise de la vidéo garde ses propres indicateurs."
        )
    )
    return check


def _styles_check() -> QCheckBox:
    """Keeping the colors and the places of an ASS or SSA track: EXPERIMENTAL, and the tooltip says
    what is kept and what is not."""
    check = QCheckBox(tr("Garder les styles (expérimental)"))
    check.setToolTip(
        tr(
            "Dessine la piste ASS ou SSA avec les couleurs, l'alignement, les marges et les "
            "positions de son fichier, au lieu de l'aspect du disque (expérimental : jamais "
            "essayé sur une platine). Ne sont pas repris : la transparence, les couleurs du "
            "contour et de l'ombre, les polices et les tailles, les déplacements, les fondus, le "
            "karaoké, les dessins, la rotation et l'échelle. L'image du script est étirée sur "
            "toute l'image du disque et le texte reste dans les marges du disque. La couleur "
            "choisie plus haut ne sert plus. Seules les pistes ASS et SSA ont des styles à garder."
        )
    )
    return check
