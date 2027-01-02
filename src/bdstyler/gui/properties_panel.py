"""Properties panel: edits the selected element, or the menu when nothing is selected.

The form is made of sections that fold (:class:`FormSection`), each on one of the tabs of the
inspector (:meth:`PropertiesPanel.set_tab`): "properties" (content, position, actions and video
thumbnail of an element; the settings of a menu), "navigation" (the neighbors of a button) and
"style" (fonts, colors, the three looks of a button, the palette of a menu). With several
elements selected, the "style" tab has the fields of their kinds (:mod:`.several_style`).

Every change goes through an undoable command (:class:`SetFieldCommand`). The panel is never
the source of truth: it *refreshes* itself from the model (:meth:`refresh`) when the model
changes elsewhere (drag in the scene, undo/redo), without rebuilding itself — which keeps the
keyboard focus while typing.
"""

from __future__ import annotations

import copy
import dataclasses
from collections.abc import Callable, Sequence
from fractions import Fraction
from functools import partial
from pathlib import Path
from typing import Any

from PySide6.QtCore import (
    QEvent,
    QModelIndex,
    QPersistentModelIndex,
    QRectF,
    QSignalBlocker,
    QSize,
    QStandardPaths,
    Qt,
    QTimer,
    Signal,
    SignalInstance,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QFocusEvent,
    QFont,
    QFontInfo,
    QFontMetrics,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QUndoCommand,
)
from PySide6.QtWidgets import (
    QAbstractScrollArea,
    QAbstractSpinBox,
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFontComboBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionComboBox,
    QStyleOptionViewItem,
    QStylePainter,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from bdstyler.bdmv.bdmvkit_writer import video_menu_estimate
from bdstyler.bdmv.plan import disc_language, track_languages
from bdstyler.core import media_import
from bdstyler.core.chapters import format_timecode, parse_timecode
from bdstyler.core.frames import availability
from bdstyler.core.group_resize import (
    GroupResize,
    ResizeOptions,
    Scaling,
    imposes_proportions,
    selection_box,
)
from bdstyler.core.label_placement import Placement
from bdstyler.core.languages import language_label
from bdstyler.core.palette import palette_of
from bdstyler.core.pipeline import format_duration
from bdstyler.core.slots import picture_following_actions
from bdstyler.core.title_names import name_following_actions
from bdstyler.i18n import format_size, tr, tr_noop, trn
from bdstyler.models import (
    RGBA,
    Action,
    ActionKind,
    BackgroundKind,
    Button,
    ButtonState,
    Direction,
    FitMode,
    ImageElement,
    Menu,
    MenuElement,
    MenuMusic,
    Project,
    ShapeElement,
    TextAlign,
    TextElement,
    Title,
    label_after_resize,
)
from bdstyler.models.base import BLUR_OFFERED, OUTLINE_OFFERED, SHADOW_OFFSET_OFFERED
from bdstyler.models.menu import (
    CLIP_MS_MAX,
    CLIP_OFFERED_S,
    DEFAULT_END_AFTER_MS,
    FADE_MS_MAX,
)
from bdstyler.models.shapes import ROUNDED
from bdstyler.tasks import ToolError

from . import operations as ops
from .button_picture_rows import add_shared_rows, add_state_row, fit_options
from .commands import (
    ResizeElementsCommand,
    SetElementsFieldCommand,
    SetFieldCommand,
    SetPlaceCommand,
    Target,
)
from .descriptions import chapter_choices, describe_action, sound_choices, subtitle_choices
from .design import icons
from .design.tokens import current as theme_colors
from .design.widgets import Dot, FocusRing, IconButton, clear_layout, separator
from .document import ProjectDocument, get_by_path
from .frame_picker import FramePickerDialog
from .frame_preview import unavailable_text
from .layer_rows import unnamed_label
from .palette_dialog import describe_color
from .pending_entry import LineState
from .qt_utils import (
    AUDIO_FILTER,
    IMAGE_FILTER,
    VIDEO_FILTER,
    BreakableLabel,
    breakable,
    color_swatch_icon,
    from_qcolor,
    literal_tooltip,
    plain_tooltip,
    to_qcolor,
)
from .screen_fit import WheelGuard
from .shell.status_bar import template_name
from .shell.title_bar import ActionButton
from .start_folders import (
    MUSIC,
    PICTURES,
    VIDEOS,
    dialog_start,
    last_folder,
    remember_folder,
)

# Labels translated when displayed (tr()), once the interface language is installed.
_DIRECTION_LABELS = {
    Direction.UP: tr_noop("Haut"),
    Direction.DOWN: tr_noop("Bas"),
    Direction.LEFT: tr_noop("Gauche"),
    Direction.RIGHT: tr_noop("Droite"),
}
_STATE_LABELS = {
    ButtonState.NORMAL: tr_noop("Normal"),
    ButtonState.SELECTED: tr_noop("Sélectionné"),
    ButtonState.ACTIVATED: tr_noop("Activé"),
}

#: The outline and the shadow of the label of a button are in its style, under the names of
#: those of a text.
_LABEL_EFFECTS = "style.text_"
#: Width given to the names of the rows, so that the fields line up from a section to the next; a
#: longer name widens its column, and past the second width it widens no other.
_NAME_WIDTH = 96
_WIDEST_NAME = 128
#: The room between the name of a row and its field, which the name holds: Qt leaves the spacing
#: of a form out of its test for a row that goes under its name (WrapLongRows), and a list kept as
#: wide as its texts would pass the edge of the panel over that many pixels of its widths.
_NAME_GAP = 10
#: Property of a label that names a row without being its label in a form.
_ROW_NAME = "rowName"


def _music_label(music: MenuMusic) -> str:
    """Name of the sound file, and how long it lasts when its analysis said so."""
    if music.duration_ms is None:
        return music.path.name
    seconds = round(music.duration_ms / 1000)
    return f"{music.path.name} ({seconds // 60}:{seconds % 60:02d})"


def _percent(alpha: int) -> int:
    """An alpha channel (0 to 255) as a percentage."""
    return round(alpha * 100 / 255)


def _show_number(spin: QSpinBox, value: int) -> None:
    """Gives ``spin``, whose number is taken once entered (keyboard tracking off), the value of
    the project. A number being typed in it is left there while that value has not changed, as
    a text of :class:`_ValueEdit`.
    """
    if spin.value() == value and spin.hasFocus() and spin.lineEdit().isModified():
        return
    _quiet(spin, spin.setValue, value)


def _quiet(widget: QWidget, setter: Callable[..., Any], *args: Any) -> None:
    """Applies ``setter`` without ``widget`` emitting a signal (update from the model)."""
    blocker = QSignalBlocker(widget)
    try:
        setter(*args)
    finally:
        blocker.unblock()


def _typed_text(editor: QPlainTextEdit) -> str:
    """The text of ``editor`` as it was typed: ``toPlainText`` would turn its no-break spaces into
    spaces.
    """
    return editor.document().toRawText().replace("\u2029", "\n").replace("\u2028", "\n")


def _file_of(entry: str) -> Path | None:
    """The file that a path field names; ``None`` for an empty field."""
    entry = entry.strip()
    return Path(entry) if entry else None


class _SelectionButton(ActionButton):
    """A command on the elements selected, in the panel: a click on it, on or off, leaves the
    keyboard to the menu, as on the toolbar. Qt gives it to the panel, which takes clicks.
    """

    def event(self, event: QEvent) -> bool:
        # The second press of a double click comes as an event of its own.
        presses = (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick)
        if event.type() in presses and not self.hasFocus():
            self.focusReleased.emit()
        return super().event(event)


class _PlacementButton(QPushButton):
    """A place for the text of the video buttons selected. It leaves the keyboard to the menu at a
    click, as :class:`_SelectionButton` does; Tab reaches it.
    """

    #: The panel was about to take the keyboard: the window takes it back.
    focusReleased = Signal()

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def event(self, event: QEvent) -> bool:
        presses = (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick)
        if event.type() in presses and not self.hasFocus():
            self.focusReleased.emit()
        return super().event(event)


class _ValueEdit(QLineEdit):
    """The field of a value that is written when its entry ends. It knows the text it was given
    to show: only another one was entered, and is written. A field that merely shows a value
    must not write it back, which would undo an Undo.
    """

    #: The keyboard went to another widget; what was typed is written by then.
    left = Signal()

    def __init__(self, value: str) -> None:
        super().__init__(value)
        self._shown = self.text()  # as Qt holds it, which may differ
        #: Writes the text that it is given; ``False`` when it is refused. See ``_bind_entry``.
        self.write: Callable[[str], bool] = lambda _entry: False

    def focusOutEvent(self, event: QFocusEvent) -> None:
        super().focusOutEvent(event)
        # A menu of the field, or another window: the keyboard is coming back.
        borrowed = (Qt.FocusReason.PopupFocusReason, Qt.FocusReason.ActiveWindowFocusReason)
        if event.reason() not in borrowed:
            self.left.emit()

    def show_value(self, value: str) -> None:
        """Shows a value of the project. A text being entered (the field has the focus and holds
        another text than the one it was given) is left there.
        """
        if self.hasFocus() and self.text() != self._shown:
            return
        if self.text() != value:
            _quiet(self, self.setText, value)
        self._shown = self.text()

    def typed_entry(self) -> str | None:
        """The text entered and not written yet; ``None`` when there is none."""
        entry = self.text()
        return entry if entry != self._shown else None

    def take_entry(self) -> str | None:
        """The text entered, to be written once; ``None`` when nothing was."""
        entry = self.typed_entry()
        if entry is not None:
            self._shown = entry
        return entry

    def enter_in_place(self) -> None:
        """Writes what is typed as the end of the entry does, and leaves the field as it is:
        typing goes on where it was. A text refused stays as typed, to be corrected.
        """
        entry = self.typed_entry()
        if entry is not None and self.write(entry):
            self._shown = entry  # an Undo now shows the value that it gives back


class _ClipLengthSpin(QSpinBox):
    """The length of a menu that moves or ends, in seconds: 0 is automatic (a menu that moves),
    and the arrows go from there to the shortest length offered
    (:data:`~bdstyler.models.menu.CLIP_OFFERED_S`) and back.
    """

    def stepBy(self, steps: int) -> None:
        # A number typed and not entered is the one to step from (keyboard tracking is off). It is
        # read quietly: the typing and the arrow are one change of the length, or none.
        entered = self.value()
        with QSignalBlocker(self):
            self.interpretText()
            value = self.value() + steps * self.singleStep()
            self.setValue(entered)
        if 0 < value < CLIP_OFFERED_S:
            value = CLIP_OFFERED_S if steps > 0 else 0
        self.setValue(value)  # kept in the range
        self.selectAll()

    def stepEnabled(self) -> QAbstractSpinBox.StepEnabledFlag:
        # Qt looks at the number that was entered: at an end of the range, it would refuse the
        # arrow before the number typed is read
        if self.lineEdit().isModified():
            step = QAbstractSpinBox.StepEnabledFlag
            return step.StepUpEnabled | step.StepDownEnabled
        return super().stepEnabled()


def _clip_length(seconds: int) -> int | None:
    """The length of a clip in milliseconds for the ``seconds`` of its field: 0 is automatic, and
    no length shorter than the shortest offered is given.
    """
    return max(seconds, CLIP_OFFERED_S) * 1000 if seconds else None


def _length_tip(moves: bool, ends: bool) -> str:
    """What the length of a menu means: for one that moves or stands still, ending or not."""
    if not moves:
        return tr(
            "Le menu reste affiché pendant cette durée, puis la platine fait ce qui est choisi "
            "à la fin."
        )
    if ends:
        return tr(
            "À la fin de cette durée, la platine fait ce qui est choisi au lieu de relancer le "
            "menu. En automatique, le menu dure au moins 5 minutes. Si la fin lit une vidéo, un "
            "bouton « Reprendre la lecture » ne sait plus où en était le film."
        )
    return tr(
        "À la fin de cette durée, la platine relance le menu après un court moment de noir : "
        "plus elle est courte, plus cela arrive souvent. En automatique, le menu dure au moins "
        "5 minutes, et au moins autant que sa vidéo (jusqu'à 10 minutes) ; sa musique est jouée "
        "en entier. Sans musique, sa vidéo est jouée en entier, 10 minutes au plus."
    )


def _restyle(widget: QWidget) -> None:
    """Applies the style sheet again, after a property that it reads has changed."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def align_names(*roots: QWidget) -> None:
    """Gives the names of the rows of the forms under ``roots`` one width, so that their fields
    line up from a section to the next."""
    names = [
        label for root in roots for label in root.findChildren(QLabel) if label.property(_ROW_NAME)
    ]
    for form in [form for root in roots for form in root.findChildren(QFormLayout)]:
        for row in range(form.rowCount()):
            item = form.itemAt(row, QFormLayout.ItemRole.LabelRole)
            widget = item.widget() if item is not None else None
            if isinstance(widget, QLabel):
                names.append(widget)
    for label in names:
        # QLabel counts its minimum width in the size that it asks, and keeps that size: both are
        # given up, or a width given before, wider, would stay (seen after a change of theme)
        label.setMinimumWidth(0)
        label.setContentsMargins(0, 0, 0, 0)
        label.setContentsMargins(0, 0, _NAME_GAP, 0)
    widest = max([_NAME_WIDTH + _NAME_GAP, *(label.sizeHint().width() for label in names)])
    for label in names:
        label.setProperty("role", "muted")
        label.setMinimumWidth(min(widest, _WIDEST_NAME + _NAME_GAP))
        _restyle(label)


# --------------------------------------------------------------------------- #
# Sections of an inspector
# --------------------------------------------------------------------------- #
class _SectionBody(QGroupBox):
    """The rows of a :class:`FormSection`: a group box with the title of the section, by which
    what it holds can be found. The header of the section draws the title, not the box."""

    def __init__(self, title: str, header: QToolButton) -> None:
        super().__init__()
        self._header = header
        self.setObjectName("formSectionBox")
        self.setTitle(title)

    def setTitle(self, title: str) -> None:
        super().setTitle(title)
        self._header.setText(title.upper().replace("&", "&&"))
        self._header.setAccessibleName(title)


class FormSection(QWidget):
    """A part of an inspector that folds: a header with a chevron over the rows of a form.

    :attr:`form` is the layout of :attr:`box`, a group box with the title of the section. Folding
    hides that box and nothing else: its rows stay shown or hidden as they were.
    """

    #: Folded (True) or unfolded, by a click on the header.
    foldedChanged = Signal(bool)

    def __init__(
        self,
        title: str,
        *,
        tab: str = "properties",
        folded: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        #: The tab of the inspector that shows the section.
        self.tab = tab
        self.setObjectName("formSection")
        header = QToolButton()
        header.setObjectName("formSectionHeader")
        header.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        header.setIconSize(QSize(12, 12))
        header.setCheckable(True)
        header.setChecked(not folded)
        header.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        header.setCursor(Qt.CursorShape.PointingHandCursor)
        font = header.font()
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.5)
        header.setFont(font)
        self.header = header
        self.box = _SectionBody(title, header)
        self.form = QFormLayout(self.box)
        self.form.setContentsMargins(0, 0, 0, 0)
        self.form.setHorizontalSpacing(0)  # each name holds it: see _NAME_GAP
        self.form.setVerticalSpacing(8)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        #: The line under the section; the last one of a tab has none.
        self.rule = separator()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 0)
        layout.setSpacing(6)
        layout.addWidget(header, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.box)
        layout.addSpacing(6)
        layout.addWidget(self.rule)
        header.toggled.connect(self._on_toggled)
        self._show_fold()

    def is_folded(self) -> bool:
        return not self.header.isChecked()

    def unfold(self) -> None:
        self.header.setChecked(True)

    def _on_toggled(self, unfolded: bool) -> None:
        self._show_fold()
        self.foldedChanged.emit(not unfolded)

    def _show_fold(self) -> None:
        self._show_chevron()
        self.box.setVisible(self.header.isChecked())

    def _show_chevron(self) -> None:
        chevron = "chevron_down" if self.header.isChecked() else "chevron_right"
        self.header.setIcon(icons.muted_icon(chevron, theme_colors()))

    def restyle(self) -> None:
        """The colors changed: the chevron is drawn again."""
        self._show_chevron()


# --------------------------------------------------------------------------- #
# Fields
# --------------------------------------------------------------------------- #
class _FamilyCombo(QFontComboBox):
    """The list of the font families, with a name that may be typed in it: a name typed and not
    yet entered is written when the entry ends, as a text of :class:`_ValueEdit`. A family not
    installed is shown as another one, so only a name that the user typed is ever written,
    never the one merely shown.
    """

    #: The entry ended (Enter, or the list left). Qt has by then chosen the family typed, when
    #: it is one of the list.
    editingFinished = Signal()

    def __init__(self, family: str) -> None:
        super().__init__()
        line = self.lineEdit()
        assert line is not None  # the list of font families is editable
        self._line = line
        self._family = ""  # the family of the project that the list was last given
        self._typed = False  # the user changed the name since it was given
        self._shown = ""  # the name in the line then: another one for a family not installed
        #: Writes the family that it is given; ``False`` when it is refused. See ``_bind_entry``.
        self.write: Callable[[str], bool] = lambda _family: False
        line.textEdited.connect(self._on_typed)
        line.editingFinished.connect(self.editingFinished)  # after Qt's own
        self.show_family(family)

    def show_family(self, family: str) -> None:
        """Shows the family of the project. A name being typed (the list has the focus and holds
        another name than the one it was given) is left there, unless the family itself has
        changed (an Undo of the font): the list then shows what the project holds.
        """
        if family == self._family and self.hasFocus() and self._typed_name() is not None:
            return
        _quiet(self, self.setCurrentFont, QFont(family))
        self.mark_shown(family)

    def mark_shown(self, family: str) -> None:
        """The line holds the name of ``family``, shown or chosen: nothing is left to enter."""
        self._family = family
        self._typed = False
        if isValid(self._line):  # gone before the list itself, when a window is destroyed
            self._shown = self._line.text()

    def typed_entry(self) -> str | None:
        """The family typed and not written yet; ``None`` when nothing was typed, or for a name
        that no family of the list has (Qt writes none either when the list is left).
        """
        name = self._typed_name()
        if name is None:
            return None
        index = self.findText(name, Qt.MatchFlag.MatchFixedString)  # whatever the case
        return self.itemText(index) if index >= 0 else None

    def take_entry(self) -> str | None:
        """The family typed and not chosen yet, to be written once; ``None`` as
        :meth:`typed_entry` says.
        """
        family, name = self.typed_entry(), self._typed_name()
        if name is not None:
            self._typed, self._shown = False, name
        return family

    def enter_in_place(self) -> None:
        """Writes the family typed without ending the entry, as :class:`_ValueEdit` does."""
        family = self.typed_entry()
        if family is None or not self.write(family):
            return
        state = LineState.of(self._line)
        # given to the list, which an Undo of the font would else find unchanged
        self.show_family(family)
        state.put_back(self._line)

    def _typed_name(self) -> str | None:
        if not isValid(self._line):
            return None
        name = self._line.text()
        return name if self._typed and name != self._shown else None

    def _on_typed(self, _name: str) -> None:
        self._typed = True


class ValueCombo(QComboBox):
    """``QComboBox`` associating an arbitrary Python value with each entry.

    ``itemData`` is avoided: PySide converts a ``StrEnum`` into a plain ``str`` when passing it
    through ``QVariant``, which would lose the enumerated type (and break the ``is`` tests).
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._values: list[Any] = []
        # A long entry (the name of a video) does not widen the panel: the list shows it whole.
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(8)

    def set_options(self, options: Sequence[tuple[Any, str]]) -> None:
        _quiet(self, self.clear)
        self._values = [value for value, _ in options]
        for _, text in options:
            _quiet(self, self.addItem, text)

    def value_at(self, index: int) -> Any:
        return self._values[index] if 0 <= index < len(self._values) else None

    def select_value(self, value: Any) -> bool:
        try:
            index = self._values.index(value)
        except ValueError:
            return False
        _quiet(self, self.setCurrentIndex, index)
        return True

    def paintEvent(self, event: QPaintEvent) -> None:
        # as QComboBox paints, the text of the entry cut short with "…" instead of clipped
        painter = QStylePainter(self)
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        painter.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, option)
        room = self.style().subControlRect(
            QStyle.ComplexControl.CC_ComboBox,
            option,
            QStyle.SubControl.SC_ComboBoxEditField,
            self,
        )
        option.currentText = self.fontMetrics().elidedText(
            option.currentText, Qt.TextElideMode.ElideRight, room.width() - 2
        )
        painter.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, option)


class ColorButton(QPushButton):
    """A ``#RRGGBBAA`` color, its code in a field and a swatch beside it; a click opens the color
    picker (alpha included). The field leaves out the ``FF`` of an opaque color, which says
    nothing; :meth:`text` and the accessible name keep the whole code.
    """

    colorChanged = Signal(str)

    #: Width of the swatch beside the code, and the room between them.
    _SWATCH = 40
    _GAP = 6

    def __init__(self, color: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = color
        self.setMinimumWidth(120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tr("Choisir une couleur"))
        self.clicked.connect(self._choose)
        self._update_look()

    def color(self) -> str:
        return self._color

    def shown_code(self) -> str:
        """The code as the field writes it: without the alpha of an opaque color."""
        code = self._color
        return code[:-2] if len(code) == 9 and code[-2:].upper() == "FF" else code

    def set_color(self, color: str, *, notify: bool = False) -> None:
        if color == self._color:
            return
        self._color = color
        self._update_look()
        if notify:
            self.colorChanged.emit(color)

    def sizeHint(self) -> QSize:
        code = self.fontMetrics().horizontalAdvance("#FFFFFFFF")
        return QSize(max(120, code + 20 + self._GAP + self._SWATCH), 30)

    def minimumSizeHint(self) -> QSize:
        return QSize(120, 30)

    def paintEvent(self, event: QPaintEvent) -> None:
        colors = theme_colors()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        enabled = self.isEnabled()
        lit = enabled and (self.hasFocus() or self.underMouse())
        edge = QPen(QColor(colors.accent if lit else colors.field_border), 1)
        area = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        field = area.adjusted(0, 0, -(self._SWATCH + self._GAP), 0)
        painter.setPen(edge)
        painter.setBrush(QColor(colors.field if enabled else colors.panel))
        painter.drawRoundedRect(field, 7, 7)
        painter.setPen(QColor(colors.text if enabled else colors.disabled))
        area_of_code = field.adjusted(8, 0, -4, 0)
        code, font = self.shown_code(), painter.font()
        pixels = QFontInfo(font).pixelSize()
        # The whole code, smaller, where a form of long names leaves the field less room than it.
        while pixels > 8 and QFontMetrics(font).horizontalAdvance(code) > area_of_code.width():
            pixels -= 1
            font.setPixelSize(pixels)
        painter.setFont(font)
        painter.drawText(area_of_code, code, Qt.AlignmentFlag.AlignVCenter)

        swatch = QRectF(area.right() - self._SWATCH, area.top(), self._SWATCH, area.height())
        shape = QPainterPath()
        shape.addRoundedRect(swatch, 7, 7)
        painter.save()
        painter.setClipPath(shape)
        painter.fillRect(swatch, QColor("#ffffff"))  # a checkerboard shows the transparency
        step = swatch.height() / 4
        for row in range(4):
            for column in range(int(swatch.width() / step) + 1):
                if (row + column) % 2:
                    square = QRectF(
                        swatch.left() + column * step, swatch.top() + row * step, step, step
                    )
                    painter.fillRect(square, QColor("#c4c4c4"))
        self._fill_swatch(painter, swatch)
        painter.restore()
        painter.setPen(edge)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(swatch, 7, 7)
        painter.end()

    def _fill_swatch(self, painter: QPainter, swatch: QRectF) -> None:
        painter.fillRect(swatch, to_qcolor(self._color))

    def _update_look(self) -> None:
        self.setText(self._color)
        self.setAccessibleName(self._color)
        self.update()

    def _choose(self) -> None:
        chosen = QColorDialog.getColor(
            to_qcolor(self._color),
            self,
            tr("Choisir une couleur"),
            QColorDialog.ColorDialogOption.ShowAlphaChannel,
        )
        if chosen.isValid():
            self.set_color(from_qcolor(chosen), notify=True)


class _OpacityStep(SetFieldCommand):
    """The color of the background while its opacity slider moves: the changes of one drag make
    one undo step, and none when the drag ends where it started."""

    def __init__(self, doc: ProjectDocument, menu_id: str, color: str, drag: int) -> None:
        super().__init__(
            doc,
            Target("menu", menu_id=menu_id),
            "background.color",
            color,
            tr("Opacité du fond"),
            mergeable=True,
        )
        self._drag = drag

    def mergeWith(self, other: QUndoCommand) -> bool:
        if not isinstance(other, _OpacityStep) or other._drag != self._drag:
            return False
        if not super().mergeWith(other):
            return False
        self.setObsolete(self.changes_nothing)
        return True


# --------------------------------------------------------------------------- #
# Editor of a button's list of actions
# --------------------------------------------------------------------------- #
_ACTION_KINDS: list[tuple[ActionKind, str]] = [
    (ActionKind.NONE, tr_noop("Aucune action")),
    (ActionKind.JUMP_TITLE, tr_noop("Lire un titre")),
    (ActionKind.PLAY_TITLES, tr_noop("Lire des titres à la suite")),
    (ActionKind.JUMP_MENU, tr_noop("Aller à un menu")),
    (ActionKind.PLAY_CHAPTER, tr_noop("Lire à partir d'un chapitre")),
    (ActionKind.RESUME, tr_noop("Reprendre la lecture")),
    (ActionKind.SET_AUDIO, tr_noop("Choisir la piste audio")),
    (ActionKind.SET_SUBTITLE, tr_noop("Choisir les sous-titres")),
]


class _ActionList(QListWidget):
    """The actions of a button. Without one, the list says how to add one: painted, not an item,
    which could be chosen and counted."""

    @staticmethod
    def empty_text() -> str:
        return tr("Aucune action. Ajoutez-en une avec +.")

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        if self.count():
            return
        painter = QPainter(self.viewport())
        painter.setPen(QColor(theme_colors().subtle))
        area = self.viewport().rect().adjusted(8, 4, -8, -4)
        flags = Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap
        painter.drawText(area, int(flags), self.empty_text())
        painter.end()


class _ItemsAsWideAsTheList(QStyledItemDelegate):
    """The items of a list as wide as it is, whatever their texts: a long one is cut short,
    instead of being scrolled to.
    """

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        return QSize(0, super().sizeHint(option, index).height())


def _cut_long_texts_short(view: QListWidget) -> None:
    view.setItemDelegate(_ItemsAsWideAsTheList(view))
    view.setTextElideMode(Qt.TextElideMode.ElideRight)
    view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)


def _say_whole(item: QListWidgetItem, text: str) -> None:
    """Gives a list item its text, and the tooltip that says it whole when it is cut short."""
    item.setText(text)
    item.setToolTip(literal_tooltip(text))


class ActionsEditor(QWidget):
    """Ordered list of actions + form of the current action.

    Emits ``changed(list[Action])`` (a copy) at each change; never touches the model.

    A button of a pop-up menu acts on one title, the ``owner`` of the menu: its chapters and its
    tracks are chosen in a list, by name, where the other buttons ask for a number. To do nothing
    is to close the menu, and a line says that every button closes it.

    The titles that an action plays one after the other are checked in a list, which numbers them
    in the order of play: the arrows under it change that order.

    A button of a menu of the disc chooses a sound or subtitles by their number or by their
    language; one of a pop-up menu by their number, unless it has a language already.

    Resuming the video left for the menus (EXPERIMENTAL) is offered to the buttons of the menus of
    the disc only, and a line says what it does while it is shown.
    """

    changed = Signal(list)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._project: Project | None = None
        self._owner: Title | None = None  # of the pop-up menu that the button is in
        self._actions: list[Action] = []
        self._loading = False

        self._list = _ActionList()
        self._list.setObjectName("actionList")
        self._list.setAccessibleName(tr("Actions à la validation"))  # the title of its section
        _cut_long_texts_short(self._list)
        self._list.setMaximumHeight(96)
        self._list.currentRowChanged.connect(self._on_row_changed)

        self._add_button = self._tool_button("plus", tr("Ajouter une action"), self._add)
        self._remove_button = self._tool_button("delete", tr("Supprimer l'action"), self._remove)
        self._up_button = self._tool_button("chevron_up", tr("Monter"), lambda: self._move(-1))
        self._down_button = self._tool_button(
            "chevron_down", tr("Descendre"), lambda: self._move(1)
        )
        buttons = QHBoxLayout()
        buttons.setContentsMargins(0, 0, 0, 0)
        buttons.setSpacing(4)
        for button in (self._add_button, self._remove_button, self._up_button, self._down_button):
            buttons.addWidget(button)
        buttons.addStretch(1)

        self._offers_resume = True
        self._kind = ValueCombo()
        self._show_kinds()
        self._kind.activated.connect(self._on_kind_activated)
        self._target_label = QLabel()
        self._target = ValueCombo()
        self._target.activated.connect(self._on_target_activated)
        self._by_label = QLabel(tr("Choisir par"))
        self._by = ValueCombo()  # a sound or subtitles: their number, or their language
        self._by.set_options([(False, tr("Numéro de piste")), (True, tr("Langue"))])
        _hold_its_texts(self._by)
        self._by.activated.connect(self._on_by_activated)
        self._language_label = QLabel(tr("Langue"))
        self._language = ValueCombo()
        self._language.activated.connect(self._on_language_activated)
        self._number_label = QLabel()
        self._number = QSpinBox()
        self._number.valueChanged.connect(self._on_number_changed)
        self._choice_label = QLabel()
        self._choice = ValueCombo()  # in place of the number: what it designates in the title
        self._choice.activated.connect(self._on_choice_activated)
        self._titles_label = QLabel(tr("Titres lus à la suite"))
        self._titles = QListWidget()
        self._titles.setObjectName("titleList")
        self._titles.setAccessibleName(tr("Titres lus à la suite"))
        _cut_long_texts_short(self._titles)
        self._titles.setSizeAdjustPolicy(QAbstractScrollArea.SizeAdjustPolicy.AdjustToContents)
        self._titles.setMaximumHeight(144)
        self._titles.itemChanged.connect(self._on_title_checked)
        self._titles.currentRowChanged.connect(lambda _row: self._show_title_moves())
        self._title_up = self._tool_button(
            "chevron_up", tr("Monter le titre"), lambda: self._move_title(-1)
        )
        self._title_down = self._tool_button(
            "chevron_down", tr("Descendre le titre"), lambda: self._move_title(1)
        )
        moves = QHBoxLayout()
        moves.setContentsMargins(0, 0, 0, 0)
        moves.setSpacing(4)
        moves.addWidget(self._title_up)
        moves.addWidget(self._title_down)
        moves.addStretch(1)
        self._titles_box = QWidget()
        box = QVBoxLayout(self._titles_box)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(4)
        box.addWidget(self._titles)
        box.addLayout(moves)
        self._closes = QLabel(
            tr("Chaque bouton referme le menu pop-up ; sans action, un bouton ne fait que cela.")
        )
        self._closes.setWordWrap(True)
        self._closes.setProperty("role", "subtle")
        self._closes.setVisible(False)
        self._resumes = QLabel(
            tr(
                "Reprend la vidéo quittée avec la touche Top Menu ou le menu pop-up, là où elle en "
                "était, avec son son et ses sous-titres. Sans vidéo à reprendre, le bouton ne fait "
                "rien. Expérimental : jamais essayé sur une platine."
            )
        )
        self._resumes.setWordWrap(True)
        self._resumes.setProperty("role", "subtle")
        self._resumes.setVisible(False)

        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(0)  # each name holds it: see _NAME_GAP
        form.setVerticalSpacing(8)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.addRow(tr("Action"), self._kind)
        form.addRow(self._target_label, self._target)
        form.addRow(self._by_label, self._by)
        form.addRow(self._language_label, self._language)
        form.addRow(self._number_label, self._number)
        form.addRow(self._choice_label, self._choice)
        form.addRow(self._titles_label)  # the list takes the whole width, under its name
        form.addRow(self._titles_box)
        self._titles_label.setBuddy(self._titles)
        # a row added with a label of its own gives its field no name: the label is its buddy
        self._target_label.setBuddy(self._target)
        self._by_label.setBuddy(self._by)
        self._language_label.setBuddy(self._language)
        self._number_label.setBuddy(self._number)
        self._choice_label.setBuddy(self._choice)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(self._list)
        layout.addLayout(buttons)
        layout.addLayout(form)
        layout.addWidget(self._closes)
        layout.addWidget(self._resumes)
        self._load_current()

    @staticmethod
    def _tool_button(icon: str, tip: str, slot: Callable[[], None]) -> QToolButton:
        button = IconButton(icon, muted=False)
        button.setIconSize(QSize(14, 14))
        button.setProperty("variant", "box")
        button.setToolTip(tip)
        button.setAccessibleName(tip)
        button.clicked.connect(lambda _checked=False: slot())
        return button

    # -- data -------------------------------------------------------------
    def set_data(
        self, actions: Sequence[Action], project: Project, owner: Title | None = None
    ) -> None:
        self._project = project
        # over a movie there is nothing to resume, but an action read from a file still shows
        offers = owner is None or any(action.kind is ActionKind.RESUME for action in actions)
        if owner is not self._owner or offers != self._offers_resume:
            self._owner, self._offers_resume = owner, offers
            self._show_kinds()
            self._closes.setVisible(owner is not None)
        self._actions = copy.deepcopy(list(actions))
        row = max(self._list.currentRow(), 0)
        self._refresh_list(select=min(row, len(self._actions) - 1))

    def current_actions(self) -> list[Action]:
        """Copy of the actions being edited."""
        return copy.deepcopy(self._actions)

    def _emit(self) -> None:
        self.changed.emit(copy.deepcopy(self._actions))

    def _show_kinds(self) -> None:
        options = [
            (kind, tr(text))
            for kind, text in _ACTION_KINDS
            if self._offers_resume or kind is not ActionKind.RESUME
        ]
        if self._owner is not None:
            options[0] = (ActionKind.NONE, tr("Fermer le menu"))
        self._kind.set_options(options)
        _hold_its_texts(self._kind)

    def _text_for(self, action: Action) -> str:
        if self._project is None:
            return action.kind.value
        return describe_action(self._project, action, self._owner)

    def _refresh_list(self, select: int) -> None:
        self._loading = True
        try:
            self._list.clear()
            for action in self._actions:
                item = QListWidgetItem(self._list)
                _say_whole(item, self._text_for(action))
            if self._actions:
                self._list.setCurrentRow(max(0, min(select, len(self._actions) - 1)))
            elif self._owner is not None:  # what a button without an action does in such a menu
                closing = QListWidgetItem(self._list)
                _say_whole(closing, self._text_for(Action()))
                closing.setFlags(Qt.ItemFlag.NoItemFlags)  # nothing to choose nor to remove
        finally:
            self._loading = False
        # what the empty list shows, for a screen reader too
        self._list.setAccessibleDescription("" if self._list.count() else self._list.empty_text())
        self._load_current()

    def _refresh_item(self, row: int) -> None:
        item = self._list.item(row)
        if item is not None:
            _say_whole(item, self._text_for(self._actions[row]))

    # -- form of the current action ---------------------------------------
    def _current(self) -> Action | None:
        row = self._list.currentRow()
        return self._actions[row] if 0 <= row < len(self._actions) else None

    def _load_current(self) -> None:
        self._loading = True
        try:
            action = self._current()
            has_action = action is not None
            for widget in (self._kind, self._remove_button):
                widget.setEnabled(has_action)
            row = self._list.currentRow()
            self._up_button.setEnabled(has_action and row > 0)
            self._down_button.setEnabled(has_action and row < len(self._actions) - 1)
            self._resumes.setVisible(action is not None and action.kind is ActionKind.RESUME)
            if action is None:
                self._set_target_visible(False)
                self._set_language_visible(False, False)
                self._set_number_visible(False)
                self._set_choice_visible(False)
                self._set_titles_visible(False)
                return
            self._kind.select_value(action.kind)
            self._populate_target(action)
            self._configure_number(action)
            self._populate_titles(action)
        finally:
            self._loading = False

    def _set_target_visible(self, visible: bool) -> None:
        self._target_label.setVisible(visible)
        self._target.setVisible(visible)

    def _set_language_visible(self, offered: bool, chosen: bool) -> None:
        """The row that chooses between a number and a language (``offered``), and that of the
        language (``chosen``).
        """
        self._by_label.setVisible(offered)
        self._by.setVisible(offered)
        self._language_label.setVisible(chosen)
        self._language.setVisible(chosen)

    def _set_number_visible(self, visible: bool) -> None:
        self._number_label.setVisible(visible)
        self._number.setVisible(visible)

    def _set_choice_visible(self, visible: bool) -> None:
        self._choice_label.setVisible(visible)
        self._choice.setVisible(visible)

    def _set_titles_visible(self, visible: bool) -> None:
        self._titles_label.setVisible(visible)
        self._titles_box.setVisible(visible)

    def _shown_titles(self) -> list[str]:
        """The titles of the rows of the list, from the top."""
        role = Qt.ItemDataRole.UserRole
        return [self._titles.item(row).data(role) for row in range(self._titles.count())]

    def _checked_rows(self) -> list[int]:
        checked = Qt.CheckState.Checked
        rows = range(self._titles.count())
        return [row for row in rows if self._titles.item(row).checkState() == checked]

    def _populate_titles(self, action: Action) -> None:
        """The titles of an action that plays several, checked in its order; the others unchecked.
        The rows stay as they are while they show that order (the list is not rebuilt under the
        hands of who checks a title).
        """
        project = self._project
        shows = project is not None and action.kind is ActionKind.PLAY_TITLES
        self._set_titles_visible(shows)
        if not shows or project is None:
            return
        chosen = list(dict.fromkeys(action.title_ids))
        shown = self._shown_titles()
        rows = _title_rows(shown, [title.id for title in project.titles], chosen)
        if rows != shown:
            current = shown[self._titles.currentRow()] if self._titles.currentRow() >= 0 else None
            self._titles.clear()
            for title_id in rows:
                item = QListWidgetItem()
                item.setData(Qt.ItemDataRole.UserRole, title_id)
                flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                item.setFlags(flags | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Unchecked)
                self._titles.addItem(item)
            self._titles.setCurrentRow(rows.index(current) if current in rows else 0)
        for row, title_id in enumerate(rows):
            state = Qt.CheckState.Checked if title_id in chosen else Qt.CheckState.Unchecked
            self._titles.item(row).setCheckState(state)
        self._number_titles()
        self._titles.updateGeometry()  # its height follows its rows

    def _number_titles(self) -> None:
        """Each title checked shows its place in the order of play, before its name."""
        project = self._project
        if project is None:
            return
        place = 0
        for row in range(self._titles.count()):
            item = self._titles.item(row)
            title = project.get_title(item.data(Qt.ItemDataRole.UserRole))
            name = title.name if title is not None else tr("(introuvable)")
            text = name
            if item.checkState() == Qt.CheckState.Checked:
                place += 1
                text = f"{place} · {name}"
            item.setText(text)
            item.setToolTip(literal_tooltip(name))
        self._show_title_moves()

    def _show_title_moves(self) -> None:
        """The arrows move a checked title past the checked one before or after it."""
        checked, row = self._checked_rows(), self._titles.currentRow()
        self._title_up.setEnabled(row in checked[1:])
        self._title_down.setEnabled(row in checked[:-1])

    def _take_titles(self, action: Action) -> None:
        """The titles checked, from the top, are those of ``action``."""
        ids = self._shown_titles()
        action.title_ids = [ids[row] for row in self._checked_rows()]
        self._refresh_item(self._list.currentRow())
        self._emit()

    def _on_title_checked(self, _item: QListWidgetItem) -> None:
        action = self._current()
        if self._loading or action is None or action.kind is not ActionKind.PLAY_TITLES:
            return
        self._loading = True  # the texts are numbered again: not a change of the user's
        try:
            self._number_titles()
        finally:
            self._loading = False
        self._take_titles(action)

    def _move_title(self, delta: int) -> None:
        action = self._current()
        checked, row = self._checked_rows(), self._titles.currentRow()
        if action is None or action.kind is not ActionKind.PLAY_TITLES or row not in checked:
            return
        place = checked.index(row) + delta
        if not 0 <= place < len(checked):
            return
        other = checked[place]
        first, second = self._titles.item(row), self._titles.item(other)
        role = Qt.ItemDataRole.UserRole
        moved, swapped = first.data(role), second.data(role)
        self._loading = True
        try:
            first.setData(role, swapped)
            second.setData(role, moved)
            self._titles.setCurrentRow(other)
            self._number_titles()
        finally:
            self._loading = False
        self._take_titles(action)

    def _populate_target(self, action: Action) -> None:
        project = self._project
        shows_target = project is not None and action.kind in (
            ActionKind.JUMP_TITLE,
            ActionKind.PLAY_CHAPTER,
            ActionKind.JUMP_MENU,
        )
        self._set_target_visible(shows_target)
        if not shows_target or project is None:
            return
        options: list[tuple[Any, str]]
        if action.kind is ActionKind.JUMP_MENU:
            self._target_label.setText(tr("Menu"))
            options = [(None, tr("(menu principal)"))] + [(m.id, m.name) for m in project.menus]
            current = action.menu_id
        else:
            self._target_label.setText(tr("Titre"))
            options = [(t.id, t.name) for t in project.titles]
            current = action.title_id
            if current is None:  # an action made when the project had no title: say so
                options.insert(0, (None, tr("(aucun)")))
        if current is not None and all(value != current for value, _ in options):
            options.append((current, tr("(introuvable)")))  # broken reference: show it
        self._target.set_options(options)
        if not self._target.select_value(current):
            self._target.setCurrentIndex(0 if options else -1)

    def _configure_language(self, action: Action) -> bool:
        """The rows that choose a sound or subtitles by their language; whether they do, and
        the number is then not asked for.
        """
        track = action.kind in (ActionKind.SET_AUDIO, ActionKind.SET_SUBTITLE)
        by_language = track and action.language is not None
        offered = track and (self._owner is None or by_language)
        self._set_language_visible(offered, by_language)
        if not offered or self._project is None:
            return by_language
        languages = track_languages(self._project, action.kind)
        self._by.select_value(by_language)
        self._by.setEnabled(by_language or bool(languages))
        self._by.setToolTip(
            "" if languages else tr("Aucune piste des titres n'a de langue connue.")
        )
        if action.language is not None:
            current = disc_language(action.language) or action.language
            options = [(code, language_label(code) or code) for code in languages]
            if current not in languages:  # no track of the titles has it any more: show it
                name = language_label(current) or current
                options.append((current, f"{name} · {tr('(introuvable)')}"))
            self._language.set_options(options)
            self._language.select_value(current)
        return by_language

    def _configure_number(self, action: Action) -> None:
        kind = action.kind
        by_language = self._configure_language(action)
        shows_number = not by_language and kind in (
            ActionKind.PLAY_CHAPTER,
            ActionKind.SET_AUDIO,
            ActionKind.SET_SUBTITLE,
        )
        choices = self._choices(action) if shows_number else []
        self._set_number_visible(shows_number and not choices)
        self._set_choice_visible(bool(choices))
        if not shows_number:
            return
        self._number.setSpecialValueText("")
        if kind is ActionKind.PLAY_CHAPTER:
            name, value = tr("Chapitre"), action.chapter_number
            self._set_number_range(1, 999)
        elif kind is ActionKind.SET_AUDIO:
            name, value = tr("Piste audio"), action.stream_number or 1
            self._set_number_range(1, 32)
        else:
            name, value = tr("Sous-titres"), action.stream_number or 0
            self._set_number_range(0, 32)
            self._number.setSpecialValueText(tr("Désactivés"))
        if choices:
            if all(number != value for number, _ in choices):
                choices.append((value, f"{value} · {tr('(introuvable)')}"))
            self._choice_label.setText(name)
            self._choice.set_options(choices)
            self._choice.select_value(value)
        else:
            self._number_label.setText(name)
            self._number.setValue(value)

    def _set_number_range(self, low: int, high: int) -> None:
        # set again while an arrow is held, even unchanged, a range stops the arrow repeating
        if (self._number.minimum(), self._number.maximum()) != (low, high):
            self._number.setRange(low, high)

    def _choices(self, action: Action) -> list[tuple[int, str]]:
        """What the number of the action can designate, each with its name. Nothing: the number is
        asked for, because any title may be playing when the button is pressed (a menu of the
        disc), or because the title has nothing to list (it is not analyzed yet).
        """
        project, owner = self._project, self._owner
        if project is None or owner is None:
            return []
        if action.kind is ActionKind.PLAY_CHAPTER:
            title = project.get_title(action.title_id)
            return chapter_choices(title) if title is not None else []
        if action.kind is ActionKind.SET_AUDIO:
            return sound_choices(project, owner)
        tracks = subtitle_choices(project, owner)
        return [(0, tr("Désactivés")), *tracks] if tracks else []

    # -- user reactions ----------------------------------------------
    def _default_action(self, kind: ActionKind) -> Action:
        titles = self._project.titles if self._project is not None else []
        title = self._owner or (titles[0] if titles else None)
        if kind in (ActionKind.JUMP_TITLE, ActionKind.PLAY_CHAPTER):
            return Action(kind=kind, title_id=title.id if title is not None else None)
        if kind is ActionKind.PLAY_TITLES:  # all of them, to take some out of
            return Action(kind=kind, title_ids=[each.id for each in titles])
        if kind is ActionKind.SET_AUDIO:
            return Action(kind=kind, stream_number=1)
        return Action(kind=kind)  # NONE, JUMP_MENU (main menu), SET_SUBTITLE (disabled)

    def _add(self) -> None:
        if self._owner is not None:  # its movie is playing: a chapter of it
            kind = ActionKind.PLAY_CHAPTER
        elif self._project and self._project.titles:
            kind = ActionKind.JUMP_TITLE
        else:
            kind = ActionKind.NONE
        self._actions.append(self._default_action(kind))
        self._refresh_list(select=len(self._actions) - 1)
        self._emit()

    def _remove(self) -> None:
        row = self._list.currentRow()
        if 0 <= row < len(self._actions):
            del self._actions[row]
            self._refresh_list(select=row)
            self._emit()

    def _move(self, delta: int) -> None:
        row = self._list.currentRow()
        target = row + delta
        if 0 <= row < len(self._actions) and 0 <= target < len(self._actions):
            self._actions[row], self._actions[target] = self._actions[target], self._actions[row]
            self._refresh_list(select=target)
            self._emit()

    def _on_row_changed(self, _row: int) -> None:
        if not self._loading:
            self._load_current()

    def _on_kind_activated(self, index: int) -> None:
        row = self._list.currentRow()
        if self._loading or not 0 <= row < len(self._actions):
            return
        kind = self._kind.value_at(index)
        if kind is self._actions[row].kind:
            return  # the same entry chosen again: the action keeps its target and its number
        self._actions[row] = self._default_action(kind)
        self._refresh_list(select=row)
        self._emit()

    def _on_target_activated(self, index: int) -> None:
        action = self._current()
        if self._loading or action is None:
            return
        value = self._target.value_at(index)
        if action.kind is ActionKind.JUMP_MENU:
            action.menu_id = value
        else:
            action.title_id = value
            self._loading = True
            try:
                self._configure_number(action)  # the chapters are those of that title
            finally:
                self._loading = False
        self._refresh_item(self._list.currentRow())
        self._emit()

    def _on_by_activated(self, index: int) -> None:
        action = self._current()
        if self._loading or action is None or self._project is None:
            return
        by_language = self._by.value_at(index)
        if by_language == (action.language is not None):
            return
        if by_language:
            languages = track_languages(self._project, action.kind)
            if not languages:
                return
            action.language, action.stream_number = languages[0], None
        else:  # as a new action of this kind: the first sound, no subtitles
            action.language = None
            action.stream_number = self._default_action(action.kind).stream_number
        self._loading = True
        try:
            self._configure_number(action)
        finally:
            self._loading = False
        self._refresh_item(self._list.currentRow())
        self._emit()

    def _on_language_activated(self, index: int) -> None:
        action = self._current()
        code = self._language.value_at(index)
        if self._loading or action is None or code is None or code == action.language:
            return
        action.language = code
        self._refresh_item(self._list.currentRow())
        self._emit()

    def _on_choice_activated(self, index: int) -> None:
        self._on_number_changed(self._choice.value_at(index))

    def _on_number_changed(self, value: int) -> None:
        action = self._current()
        if self._loading or action is None:
            return
        if action.kind is ActionKind.PLAY_CHAPTER:
            action.chapter_number = max(1, value)
        elif action.kind is ActionKind.SET_AUDIO:
            action.stream_number = max(1, value)
        elif action.kind is ActionKind.SET_SUBTITLE:
            action.stream_number = value or None
        self._refresh_item(self._list.currentRow())
        self._emit()


# --------------------------------------------------------------------------- #
# Main panel
# --------------------------------------------------------------------------- #
def _may_narrow(spin: QSpinBox) -> None:
    """Lets a spin box that shares its row take less than it asks for: it asks for the room of
    its longest value, and two side by side would widen a panel that has no room.
    """
    spin.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)


def _hold_its_texts(combo: QComboBox) -> None:
    """Keeps a list as wide as the longest of its texts: the names of its form would else take
    its room in the narrowest panel.
    """
    combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
    combo.ensurePolished()  # the style sheet gives its padding
    # Qt sizes it by the ink of its texts, which can be narrower than the room that they take (on
    # macOS, by a few pixels): what it misses is added.
    metrics = combo.fontMetrics()
    texts = [combo.itemText(row) for row in range(combo.count())]
    ink = max((metrics.boundingRect(text).width() for text in texts), default=0)
    taken = max((metrics.horizontalAdvance(text) for text in texts), default=0)
    combo.setMinimumWidth(combo.sizeHint().width() + max(taken - ink, 0) + 2)


def _title_rows(shown: list[str], titles: list[str], chosen: list[str]) -> list[str]:
    """The rows of the list of the titles that an action plays in turn: ``shown``, those on the
    screen, while they show the titles of the project (``titles``) with those of the action
    (``chosen``) in its order; else the titles of the project, those of the action taking their
    places in its order, then those of the action that the project no longer has.
    """
    if set(shown) == {*titles, *chosen} and [each for each in shown if each in chosen] == chosen:
        return shown
    known = [each for each in chosen if each in titles]
    places = iter(known)
    rows = [next(places) if each in known else each for each in titles]
    return rows + [each for each in chosen if each not in titles]


def _several_selected(count: int) -> str:
    """What several elements selected at once show: how many, and where the commands are that the
    buttons under the message do not offer (the stacking order).
    """
    return tr(
        "{count} éléments sélectionnés.\nPour changer leur ordre d'empilement, utilisez les "
        "outils « Organiser » de la barre d'outils."
    ).format(count=count)


@dataclasses.dataclass
class _GroupEdit:
    """A move or a resize of the elements selected being entered in the fields of their box:
    from what they were when it started, and what it has done. Its steps merge into one undo
    step, which ``token`` tells from others.
    """

    resize: GroupResize
    scaling: Scaling = dataclasses.field(default_factory=Scaling)
    token: object = dataclasses.field(default_factory=object)


def _goes_on(doc: ProjectDocument, edit: _GroupEdit) -> bool:
    """Whether the elements still are as the last step of ``edit`` left them: nothing was done,
    or undone, since.
    """
    stack = doc.undo_stack
    top = stack.command(stack.index() - 1) if stack.index() > 0 else None
    return not stack.busy and isinstance(top, ResizeElementsCommand) and top.session is edit.token


class PropertiesPanel(QScrollArea):
    """Inspector: menu (no selection), element (one selection), or (several) where their commands
    are and the box of those that can be moved and resized as one block, or their style.
    """

    #: "Details" of the check of the disc was clicked.
    checkDetailsRequested = Signal()
    #: The palette of the colors of the menus was asked for.
    paletteRequested = Signal()
    #: The button that had the keyboard is gone with its form, or about to be disabled: the
    #: window takes the keyboard back.
    focusReleased = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        FocusRing(self)  # a panel that scrolls is a stop of the keyboard of its own
        self.setMinimumWidth(310)
        self._doc: ProjectDocument | None = None
        self._menu_id: str | None = None
        self._ids: list[str] = []
        self._refreshers: list[Callable[[], None]] = []
        #: Those of the rows of the label of a video button, apart from its picture.
        self._label_readers: list[Callable[[], None]] = []
        self._primary_field: QWidget | None = None
        self._name_field: QLineEdit | None = None  # of the element shown
        self._pushing = False  # true while the panel itself pushes a command
        #: What the resizes of several elements keep: the window shares it with the menus.
        self.resize_options = ResizeOptions()
        self._group_edit: _GroupEdit | None = None
        # What writes the entry under way of each field written when its entry ends: run when
        # the form is taken down
        self._entries: list[Callable[[], None]] = []
        self._tab = "properties"
        self._sections: list[FormSection] = []
        self._folded: set[str] = set()  # the sections folded, kept from a form to the next
        self._nothing: QLabel | None = None  # what a tab with no section says
        # With several elements selected: what the other tabs show, and the top of their style
        self._commands_of_several: QWidget | None = None
        self._style_header: QWidget | None = None
        # the commands offered under the message of several elements
        self._selection_tools: Sequence[Sequence[Sequence[tuple[QAction, str]]]] = ()
        self._disc_problem = ""
        self._show_check: Callable[[], None] | None = None  # the status of the disc, if shown
        self._show_end: Callable[[], None] | None = (
            None  # the end of the menu, if its form is shown
        )
        self._background: FormSection | None = None  # of the form of a menu
        self._wheel = WheelGuard(self, always=True)  # the wheel changes what has the focus
        self._host = QWidget()
        self._layout = QVBoxLayout(self._host)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)
        self.setWidget(self._host)
        self._show_message(tr("Aucun menu ouvert."))

    # ----------------------------------------------------------------- context
    def set_tab(self, tab: str) -> None:
        """Shows the part of the form of that tab: "properties", "navigation" or "style"."""
        if tab == self._tab:
            return
        self._tab = tab
        if tab == "style" and self._commands_of_several is not None and not self._sections:
            self._build_style_of_several()  # when first shown: it takes a moment to build
            align_names(*self._sections)
            self._wheel.protect(self._host)
        elif self._sections:
            self.refresh()  # a tab shown again reads the model again
        self._show_tab()
        self.verticalScrollBar().setValue(0)

    def set_disc_check(self, problem: str) -> None:
        """What the check of the disc says of the project: "" when the disc can be made."""
        self._disc_problem = problem
        if self._show_check is not None:
            self._show_check()

    def set_context(
        self, doc: ProjectDocument | None, menu_id: str | None, element_ids: Sequence[str]
    ) -> None:
        """(Re)builds the form for the given selection. The keyboard on a button of a command of
        the selection goes to the new button of that command, or back to the window.
        """
        command = self._take_focused_command()
        self._doc, self._menu_id, self._ids = doc, menu_id, list(element_ids)
        self._clear()
        menu = self._menu()
        if doc is None or menu is None:
            self._show_message(tr("Aucun menu ouvert."))
        elif not self._ids:
            self._build_menu_form(menu)
        elif len(self._ids) == 1 and (element := self._element()) is not None:
            self._build_element_form(element)
        else:
            self._show_message(_several_selected(len(self._ids)))
            self._build_selection_tools()
            self._build_group_of_several(menu)
            self._build_labels_of_several(menu)
            self._wrap_commands_of_several()
            if self._tab == "style":
                self._build_style_of_several()
        if self._sections:
            # Each tab on its own: a long name on one would narrow the fields of the others.
            for tab in {section.tab for section in self._sections}:
                align_names(*(section for section in self._sections if section.tab == tab))
            if self._commands_of_several is None:  # else its commands are shown on other tabs
                nothing = QLabel()
                nothing.setWordWrap(True)
                nothing.setProperty("role", "muted")
                nothing.setContentsMargins(16, 16, 16, 16)
                self._layout.insertWidget(0, nothing)
                self._nothing = nothing
            self._show_tab()
        self._wheel.protect(self._host)
        if command is not None:
            self._focus_command(command)

    def _take_focused_command(self) -> QAction | None:
        """The command of the button of the form that has the keyboard, which leaves it: hidden
        with it, it would give the keyboard to the next widget of the window.
        """
        focused = QApplication.focusWidget()
        if not isinstance(focused, ActionButton) or not self._host.isAncestorOf(focused):
            return None
        focused.clearFocus()
        return focused.defaultAction()

    def _focus_command(self, command: QAction) -> None:
        for button in self._host.findChildren(ActionButton):
            if button.defaultAction() is command and button.isEnabled():
                button.setFocus(Qt.FocusReason.TabFocusReason)
                return
        self.focusReleased.emit()

    def set_selection_tools(self, rows: Sequence[Sequence[Sequence[tuple[QAction, str]]]]) -> None:
        """The commands that the message of several elements offers under it, in rows of groups:
        each an action and the name of its icon."""
        self._selection_tools = rows

    def _build_selection_tools(self) -> None:
        """A button for each command on the elements selected, under the message."""
        if not self._selection_tools:
            return
        host = QWidget()
        rows = QVBoxLayout(host)
        rows.setContentsMargins(16, 0, 16, 16)
        rows.setSpacing(8)
        for groups in self._selection_tools:
            row = QHBoxLayout()
            row.setSpacing(4)
            for index, group in enumerate(groups):
                if index:
                    row.addSpacing(8)
                for action, icon_name in group:
                    button = _SelectionButton(action, icon_name, 16)
                    button.setProperty("variant", "box")
                    button.setFocusPolicy(Qt.FocusPolicy.TabFocus)  # reached with Tab
                    button.focusReleased.connect(self.focusReleased)
                    row.addWidget(button)
            row.addStretch(1)
            rows.addLayout(row)
        self._layout.insertWidget(self._layout.count() - 1, host)  # before the stretch

    def _wrap_commands_of_several(self) -> None:
        """Puts what several elements selected show (the message, their commands) into one
        widget, which the Style tab hides to show their style instead.
        """
        host = QWidget()
        rows = QVBoxLayout(host)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(0)
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                rows.addWidget(widget)
        rows.addStretch(1)
        self._layout.addWidget(host)
        self._commands_of_several = host

    def _build_style_of_several(self) -> None:
        """The Style tab of several elements selected, under what the other tabs show."""
        from .several_style import SeveralStyle  # it imports this module

        SeveralStyle(self).build()

    def restyle(self) -> None:
        """The colors changed: what the form drew with them itself (the dot of the check of the
        disc) is drawn again; the rest follows the style sheet.
        """
        if self._show_check is not None:
            self._show_check()

    def refresh(self) -> None:
        """Reads the model's values again into the existing widgets (without rebuilding)."""
        if self._ids and self._element() is None:
            return  # the element has disappeared: the scene will send us a new context
        for refresher in self._refreshers:
            refresher()

    def on_element_changed(self, menu_id: str, element_id: str) -> None:
        if menu_id == self._menu_id and element_id in self._ids:
            self._show_default_name()  # what the panel changes itself counts too
        if not self._pushing and menu_id == self._menu_id and element_id in self._ids:
            self.refresh()
        elif not self._pushing and menu_id == self._menu_id and self._doc is not None:
            self._refresh_menu_lists()

    def on_elements_listed(self, menu_id: str, _element_id: str = "") -> None:
        """An element joined or left the menu while the form stays (an undo, a redo, a change
        from the layers): the lists of buttons and the count of the form follow. Not for each
        element of a pop-up menu made again, whose ``menuChanged`` follows."""
        if self._pushing or menu_id != self._menu_id or self._doc is None:
            return
        if not self._doc.replacing_elements:
            self._refresh_menu_lists()

    def on_menu_changed(self, menu_id: str) -> None:
        if self._pushing:
            return
        if menu_id != self._menu_id:
            if self._show_end is not None:  # the end of the menu shown may name this one
                self._show_end()
            return
        if self._ids:
            self.refresh()
        else:  # menu form: most of its fields read the model only when built
            self.set_context(self._doc, self._menu_id, [])

    def on_project_changed(self) -> None:
        """Titles / menus added, renamed or deleted: the lists of targets change."""
        if not self._pushing:
            self.refresh()

    def show_background(self) -> None:
        """Unfolds the settings of the background of the menu shown and brings them into view
        (they are in the form of the menu: without a selection).
        """
        if self._background is not None:
            self._background.unfold()
            self._layout.activate()
            self.ensureWidgetVisible(self._background, 0, 0)

    def focus_primary_field(self) -> None:
        field = self._primary_field
        if field is None:
            return
        for section in self._sections:
            if section.isAncestorOf(field):
                section.unfold()
        field.setFocus()
        if isinstance(field, QLineEdit):
            field.selectAll()

    def _refresh_menu_lists(self) -> None:
        if not self._ids:  # menu form: its default button and its count are read when built
            self.set_context(self._doc, self._menu_id, [])
        elif self._element() is not None:
            self.refresh()  # the labels of other buttons appear in the neighbors

    # ------------------------------------------------------------------- access
    def _menu(self) -> Menu | None:
        if self._doc is None or self._menu_id is None:
            return None
        return self._doc.project.find_menu(self._menu_id)

    def _owner(self) -> Title | None:
        """The title whose pop-up menu is shown; ``None`` for a menu of the disc."""
        return self._doc.project.popup_owner(self._menu_id) if self._doc is not None else None

    def _element(self) -> MenuElement | None:
        menu = self._menu()
        return menu.get_element(self._ids[0]) if menu is not None and self._ids else None

    def _read(self, path: str) -> Any:
        element = self._element()
        assert element is not None
        return get_by_path(element, path)

    def _read_menu(self, path: str) -> Any:
        menu = self._menu()
        assert menu is not None
        return get_by_path(menu, path)

    def _push_element(self, path: str, value: Any, text: str, *, mergeable: bool = True) -> None:
        if self._doc is None or self._menu_id is None or not self._ids:
            return
        command = SetFieldCommand.for_element(
            self._doc, self._menu_id, self._ids[0], path, value, text, mergeable=mergeable
        )
        self._push(command)

    def _push_actions(self, actions: list[Action]) -> None:
        """Gives the selected button these actions, and its video picture and the name that it
        shows what follows them (:func:`~bdstyler.core.slots.picture_following_actions`,
        :func:`~bdstyler.core.title_names.name_following_actions`), in one undo step.
        """
        text = tr("Actions du bouton")
        button = self._element()
        if self._doc is None or self._menu_id is None or not isinstance(button, Button):
            return
        following = picture_following_actions(self._doc.project, button, actions)
        # the label before its link: a label written lets the video go
        following |= name_following_actions(self._doc.project, button, actions)
        if not following:
            self._push_element("actions", actions, text, mergeable=False)
            return
        self._pushing = True
        try:
            with self._doc.macro(text):
                for field, value in {"actions": actions, **following}.items():
                    self._doc.undo_stack.push(
                        SetFieldCommand.for_element(
                            self._doc, self._menu_id, button.id, field, value, text
                        )
                    )
        finally:
            self._pushing = False
        self.refresh()

    def _push_menu(self, path: str, value: Any, text: str, *, mergeable: bool = False) -> None:
        if self._doc is None or self._menu_id is None:
            return
        self._push(
            SetFieldCommand.for_menu(
                self._doc, self._menu_id, path, value, text, mergeable=mergeable
            )
        )

    def _push(self, command: SetFieldCommand | SetElementsFieldCommand | SetPlaceCommand) -> None:
        assert self._doc is not None
        if command.changes_nothing:
            return  # the entry a list already shows, chosen again: not an undo step
        self._pushing = True
        try:
            self._doc.undo_stack.push(command)
        finally:
            self._pushing = False

    # -------------------------------------------------------------- construction
    def _clear(self) -> None:
        # A text being entered in a field bound by ``_bind_entry`` is written to what the form
        # was made for. Nothing else is written through a form taken down: hiding a field moves
        # the focus away from it, when the selection may already be another one, or an undo be
        # under way.
        entries, self._entries = self._entries, []
        for leave in entries:
            leave()
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                for part in (widget, *widget.findChildren(QWidget)):
                    part.blockSignals(True)
                # Hidden first: a form replaced in the turn of the event loop that built it (an
                # element added, then selected) still has its "show" to come, and would be shown
                # without a parent — as a window of its own — until it is deleted.
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self._refreshers.clear()
        self._show_end = None
        self._label_readers.clear()
        self._primary_field = None
        self._name_field = None
        self._group_edit = None
        self._sections.clear()
        self._nothing = None
        self._commands_of_several = None
        self._style_header = None
        self._show_check = None
        self._background = None

    def _show_message(self, text: str) -> None:
        self._clear()
        label = QLabel(text)
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        label.setProperty("role", "muted")
        label.setContentsMargins(16, 16, 16, 16)
        self._layout.addWidget(label)
        self._layout.addStretch(1)

    def _section(self, title: str, key: str, tab: str = "properties") -> QFormLayout:
        """A new section of the form, under the ones there; ``key`` remembers if it is folded."""
        section = FormSection(title, tab=tab, folded=key in self._folded)
        section.foldedChanged.connect(partial(self._keep_fold, key))
        self._layout.addWidget(section)
        self._sections.append(section)
        return section.form

    def _keep_fold(self, key: str, folded: bool) -> None:
        if folded:
            self._folded.add(key)
        else:
            self._folded.discard(key)

    def _show_tab(self) -> None:
        shown = [section for section in self._sections if section.tab == self._tab]
        for section in self._sections:
            section.setVisible(section in shown)
            section.rule.setVisible(bool(shown) and section is not shown[-1])
        if self._commands_of_several is not None:
            self._commands_of_several.setVisible(self._tab != "style")
        if self._style_header is not None:
            self._style_header.setVisible(self._tab == "style")
        if self._nothing is not None:
            self._nothing.setText("" if shown else self._nothing_on_the_tab())
            self._nothing.setVisible(not shown)

    def _nothing_on_the_tab(self) -> str:
        if self._tab == "navigation":
            return tr("Cet élément n'a pas de navigation : seuls les boutons en ont.")
        return tr("Cet élément n'a pas de réglages de style.")

    # -- fields written when their entry ends -------------------------------------
    def _bind_entry(
        self,
        edit: _ValueEdit | _FamilyCombo,
        step: Callable[[str], SetFieldCommand | SetElementsFieldCommand | None],
        entered: Callable[[], None] | None = None,
    ) -> Callable[[], None]:
        """Writes what is entered in ``edit`` when its entry ends: Enter, the focus leaving it,
        or its form taken down under it (:meth:`_clear`). ``step`` makes the undo step from the
        text, for what the form was made for; ``entered`` then shows the field again, also when
        nothing was entered: a field whose text was restored by hand may show a value that an
        Undo has replaced meanwhile. Gives back what ends the entry, for a text put in the field
        by other means (a file chosen).
        """
        doc = self._doc

        def write(entry: str) -> bool:
            command = step(entry)
            if command is not None:
                self._push(command)
            return command is not None

        def finished() -> None:
            entry = edit.take_entry()
            if entry is not None:
                write(entry)
            if entered is not None and not (self._ids and self._element() is None):
                entered()

        def leave() -> None:
            entry = edit.take_entry()
            if entry is None:
                return
            # A font name is not written after an undo or a redo that leaves steps to redo: the
            # write would drop them.
            if isinstance(edit, _FamilyCombo) and doc is not None and doc.undo_stack.redo_remains:
                return
            # Once the change that takes the form down is over: a step is not pushed into an undo
            # or a redo under way.
            QTimer.singleShot(0, self, partial(self._write_left_entry, doc, step, entry))

        edit.write = write
        edit.editingFinished.connect(finished)
        self._entries.append(leave)
        return finished

    def _write_left_entry(
        self,
        doc: ProjectDocument | None,
        step: Callable[[str], SetFieldCommand | SetElementsFieldCommand | None],
        entry: str,
    ) -> None:
        """Writes what was entered in a field whose form was taken down before the entry ended."""
        if doc is None or doc is not self._doc:
            return  # another project is open
        command = step(entry)
        if command is not None and not command.changes_nothing:
            doc.undo_stack.push(command)  # not ``_push``: the form shown now follows the change

    def _element_step(
        self, path: str, label: str, parse: Callable[[str], Any]
    ) -> Callable[[str], SetFieldCommand | None]:
        """Makes, from the text entered in a field of the element shown, the step that gives that
        element the value: none once the element is gone, or for a text that ``parse`` refuses
        with a ``ValueError``.
        """
        doc, menu_id, element_id = self._doc, self._menu_id, self._ids[0]

        def step(entry: str) -> SetFieldCommand | None:
            if doc is None or menu_id is None:
                return None
            menu = doc.project.find_menu(menu_id)
            if menu is None or menu.get_element(element_id) is None:
                return None  # removed since
            try:
                value = parse(entry)
            except ValueError:
                return None
            return SetFieldCommand.for_element(doc, menu_id, element_id, path, value, label)

        return step

    def _menu_step(self, path: str, label: str) -> Callable[[str], SetFieldCommand | None]:
        """:meth:`_element_step` for a file field of the menu shown."""
        doc, menu_id = self._doc, self._menu_id

        def step(entry: str) -> SetFieldCommand | None:
            if doc is None or menu_id is None or doc.project.find_menu(menu_id) is None:
                return None
            return SetFieldCommand.for_menu(doc, menu_id, path, _file_of(entry), label)

        return step

    # -- widgets bound to an element field ---------------------------------------
    def _add_line(
        self, form: QFormLayout, label: str, path: str, *, primary: bool = False
    ) -> QLineEdit:
        edit = QLineEdit(str(self._read(path) or ""))
        edit.textEdited.connect(lambda text, p=path, t=label: self._push_element(p, text, t))

        def refresh() -> None:
            value = str(self._read(path) or "")
            if edit.text() != value:
                edit.setText(value)

        self._refreshers.append(refresh)
        if path == "name":
            self._name_field = edit
            self._refreshers.append(self._show_default_name)
            self._show_default_name()
        if primary:
            self._primary_field = edit
        form.addRow(label, edit)
        return edit

    def _show_default_name(self) -> None:
        """The placeholder of the name: what the element is called without one, as the layers
        show it."""
        element = self._element()
        if self._name_field is not None and element is not None:
            self._name_field.setPlaceholderText(unnamed_label(element))

    def _add_spin(
        self, form: QFormLayout, label: str, path: str, low: int, high: int, suffix: str = " px"
    ) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(low, high)
        spin.setSuffix(suffix)
        spin.setValue(int(self._read(path)))
        spin.valueChanged.connect(lambda value, p=path, t=label: self._push_element(p, value, t))
        self._refreshers.append(lambda: _quiet(spin, spin.setValue, int(self._read(path))))
        form.addRow(label, spin)
        return spin

    def _add_angle(self, form: QFormLayout, label: str, path: str) -> QSpinBox:
        """Adds a row for an angle in whole degrees: past 359, it starts again from 0."""
        spin = self._add_spin(form, label, path, 0, 359, suffix="°")
        spin.setWrapping(True)
        return spin

    def _add_checks(
        self, form: QFormLayout, checks: Sequence[tuple[str, str]], *, across: bool = False
    ) -> list[QCheckBox]:
        """Check boxes of boolean fields, ``(label, path)``, side by side: under the fields, or
        across the whole width. Gives the boxes back, in the order of ``checks``."""
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(16)
        boxes: list[QCheckBox] = []
        for label, path in checks:
            box = QCheckBox(label)
            box.setChecked(bool(self._read(path)))
            box.toggled.connect(
                lambda checked, p=path, t=label: self._push_element(p, checked, t, mergeable=False)
            )
            self._refreshers.append(partial(self._refresh_check, box, path))
            row.addWidget(box)
            boxes.append(box)
        row.addStretch(1)
        if across:
            form.addRow(host)
        else:
            form.addRow("", host)
        return boxes

    def _refresh_check(self, box: QCheckBox, path: str) -> None:
        _quiet(box, box.setChecked, bool(self._read(path)))

    def _wait_for(self, box: QCheckBox, path: str, fields: Sequence[QWidget]) -> None:
        """Keeps ``fields`` enabled only while the value at ``path``, which ``box`` edits, is on:
        they set what it turns on, and would change nothing that shows while it is off.
        """

        def follow() -> None:
            on = bool(self._read(path))
            for field in fields:
                field.setEnabled(on)

        box.toggled.connect(lambda _checked: follow())  # the panel ignores its own changes
        self._refreshers.append(follow)
        follow()

    def _add_combo(
        self, form: QFormLayout, label: str, path: str, options: Sequence[tuple[Any, str]]
    ) -> ValueCombo:
        combo = ValueCombo()
        combo.set_options(options)
        combo.select_value(self._read(path))
        combo.activated.connect(
            lambda index, c=combo, p=path, t=label: self._push_element(
                p, c.value_at(index), t, mergeable=False
            )
        )

        def refresh() -> None:
            combo.select_value(self._read(path))

        self._refreshers.append(refresh)
        _hold_its_texts(combo)  # fixed choices: none is cut beside the name of its row
        form.addRow(label, combo)
        return combo

    def _add_named_above(self, form: QFormLayout, label: str, field: QWidget) -> None:
        """A row with its name over its field: beside it, a long name would widen the names of
        every row, and a list would be too narrow for what it says.
        """
        named = QWidget()
        column = QVBoxLayout(named)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(3)
        name = QLabel(label)
        name.setProperty("role", "muted")  # as the names of the other rows
        name.setBuddy(field)  # what a screen reader calls the field
        column.addWidget(name)
        column.addWidget(field)
        form.addRow(named)

    def _add_color(self, form: QFormLayout, label: str, path: str) -> ColorButton:
        button = ColorButton(self._read(path))
        button.colorChanged.connect(
            lambda color, p=path, t=label: self._push_element(p, color, t, mergeable=False)
        )
        self._refreshers.append(lambda: button.set_color(self._read(path)))
        form.addRow(label, button)
        return button

    def _add_font_controls(self, form: QFormLayout, base: str) -> None:
        path = f"{base}.family"
        family = _FamilyCombo(self._read(path))
        family.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        family.setMinimumContentsLength(8)

        def choose(_index: int) -> None:
            # currentFont(), not the text of the line: for a family not installed it keeps its name
            chosen = family.currentFont().family()
            family.mark_shown(chosen)  # the line has nothing left to enter
            self._push_element(path, chosen, tr("Police"), mergeable=False)

        def refresh() -> None:
            family.show_family(self._read(path))

        family.activated.connect(choose)
        # A name typed and neither chosen nor entered: written when the list is left, or when the
        # form is taken down under it.
        self._bind_entry(family, self._element_step(path, tr("Police"), str), refresh)
        self._refreshers.append(refresh)
        form.addRow(tr("Police"), family)
        self._add_spin(form, tr("Taille"), f"{base}.size", 1, 600)
        # across the panel: under the fields only, the two boxes are cut in some languages
        self._add_checks(
            form,
            ((tr("Gras"), f"{base}.bold"), (tr("Italique"), f"{base}.italic")),
            across=True,
        )

    def _add_path(
        self,
        form: QFormLayout,
        label: str,
        path: str,
        file_filter: str,
        *,
        clearable: bool = False,
    ) -> QLineEdit:
        """A row for a file: its path, and the button that opens the file dialog. A field that
        may hold no file (a picture that a button can do without) has a button that empties it;
        emptied by hand, it is the same step.
        """
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        edit = _ValueEdit(str(self._read(path) or ""))
        edit.setAccessibleName(label)  # the name of the row goes to the box around it
        browse = QToolButton()
        browse.setText("…")
        browse.setToolTip(tr("Parcourir"))
        browse.setProperty("variant", "box")
        row.addWidget(edit, 1)
        row.addWidget(browse)

        def refresh() -> None:
            edit.show_value(str(self._read(path) or ""))

        finished = self._bind_entry(edit, self._element_step(path, label, _file_of), refresh)

        def choose() -> None:
            chosen = self._choose_file_box(PICTURES, label, edit.text(), file_filter)
            if chosen:
                edit.setText(chosen)
                finished()

        def clear() -> None:
            edit.clear()
            finished()

        browse.clicked.connect(lambda _checked=False: choose())
        if clearable:
            remove = QToolButton()
            remove.setText("×")
            remove.setToolTip(tr("Retirer le fichier"))
            remove.setProperty("variant", "box")
            remove.clicked.connect(lambda _checked=False: clear())
            row.addWidget(remove)

        self._refreshers.append(refresh)
        form.addRow(label, host)
        return edit

    def _refresh_rect_spin(self, spin: QSpinBox, attr: str, low: int, high: int) -> None:
        """Makes a field of the place show what the element holds, from ``low`` to ``high`` or
        as far beyond as that value is: the range follows the value, and comes back with it.
        """
        value: int = getattr(self._read("extent"), attr)
        admitted = (min(low, value), max(high, value))
        if (spin.minimum(), spin.maximum()) != admitted:
            _quiet(spin, spin.setRange, *admitted)
        _quiet(spin, spin.setValue, value)

    def _geometry_row(
        self, fields: Sequence[tuple[str, str, str, int, int]]
    ) -> tuple[QWidget, list[Callable[[], None]]]:
        """Spin boxes of the place or of the size of the element, side by side; each field is
        ``(attribute, mark, name, low, high)``. They show the box by which the element is placed
        in its menu (its ``extent``), which the editor frames: only a shape turned a quarter turn
        has another ``rect`` than that box.

        A field offers what the frame of the menu holds, and always admits the value it shows:
        the box that places a shape may start before the menu, or be taller than it. That wider
        range comes back to the ordinary one with the value: when the element is read again, and
        when an entry in the field is finished (not at each key: a number is typed one digit at
        a time, and its first digits may be anywhere).

        Returns the row, and what makes its fields read the element again.
        """
        shown = self._element()
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        readers: list[Callable[[], None]] = []

        def entered(read: Callable[[], None]) -> None:
            # A field also finishes its entry when it loses the focus to a form made for another
            # selection: it then has nothing to read.
            if shown is not None and self._element() is shown:
                read()

        for attr, mark, name, low, high in fields:
            spin = QSpinBox()
            spin.setRange(low, high)
            spin.setPrefix(mark)
            spin.setSuffix(tr(" px"))
            spin.setToolTip(name)
            spin.setAccessibleName(name)
            _may_narrow(spin)
            read = partial(self._refresh_rect_spin, spin, attr, low, high)
            read()
            spin.valueChanged.connect(lambda value, a=attr: self._set_rect(a, value))
            spin.editingFinished.connect(partial(entered, read))
            readers.append(read)
            row.addWidget(spin, 1)
        self._refreshers.extend(readers)
        return host, readers

    def _set_rect(self, attr: str, value: int) -> None:
        element = self._element()
        if element is None:
            return
        extent = dataclasses.replace(element.extent, **{attr: value})
        rect = element.rect_of(extent)
        if not isinstance(element, Button) or element.label_rect is None:
            self._push_element("rect", rect, tr("Géométrie"))
            return
        if self._doc is None or self._menu_id is None:
            return
        # The label follows from where it was before the number being typed, not from the
        # sizes that its first digits give.
        before, label = SetPlaceCommand.base(self._doc, self._menu_id, element.id)
        label = label_after_resize(before, rect, label or element.label_rect)
        self._push(
            SetPlaceCommand(
                self._doc,
                self._menu_id,
                element.id,
                rect,
                label,
                tr("Géométrie"),
                mergeable=True,
            )
        )
        for read in self._label_readers:  # the fields of the label show where it went
            read()

    # -- the label of a video button apart from its picture ------------------------
    def _build_label_rows(self, form: QFormLayout) -> None:
        """Where the label of the button selected is: inside it or apart from its picture, the
        four places it can be put in, and its box, in the pixels of the menu, while it is apart.
        """
        menu = self._menu()
        assert menu is not None
        apart = QCheckBox(tr("Texte séparé de l'image"))
        apart.setToolTip(
            tr(
                "Le texte est écrit sur une plaque à part, qu'on place autour de l'image : la "
                "zone du bouton, sur le disque, réunit les deux."
            )
        )
        form.addRow(apart)
        places = self._placement_buttons(self._ids[:1])
        form.addRow(places)
        caption = QLabel(tr("Zone du texte"))
        caption.setProperty("role", "muted")
        form.addRow(caption)
        width, height = menu.size
        place = self._label_row(
            (
                ("x", "X ", tr("Position horizontale du texte"), 0, width),
                ("y", "Y ", tr("Position verticale du texte"), 0, height),
            )
        )
        form.addRow(place)
        size = self._label_row(
            (
                ("width", "↔ ", tr("Largeur du texte"), 1, width),
                ("height", "↕ ", tr("Hauteur du texte"), 1, height),
            )
        )
        form.addRow(size)

        def follow() -> None:
            button = self._element()
            if not isinstance(button, Button):
                return
            shown = button.thumbnail_title_id is not None
            detached = button.active_label() is not None
            _quiet(apart, apart.setChecked, detached)
            for row in (apart, places):  # nothing to place without the picture of a video
                form.setRowVisible(row, shown)
            for row in (caption, place, size):
                form.setRowVisible(row, detached)

        def toggled(checked: bool) -> None:
            self._place_labels(self._ids[:1], "below" if checked else "inside")

        apart.toggled.connect(toggled)
        follow()
        self._label_readers.append(follow)
        self._refreshers.append(follow)

    def _placement_buttons(self, ids: Sequence[str]) -> QWidget:
        """The four places around the picture that the label of the buttons ``ids`` can be put
        in, two by two so that they fit the narrowest panel.
        """
        host = QWidget()
        grid = QGridLayout(host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(6)
        chosen = list(ids)
        for index, (placement, text) in enumerate(
            (
                ("below", tr("Dessous")),
                ("right", tr("À droite")),
                ("left", tr("À gauche")),
                ("above", tr("Au-dessus")),
            )
        ):
            button = _PlacementButton(text)
            button.focusReleased.connect(self.focusReleased)
            button.setObjectName(f"labelPlace-{placement}")
            button.clicked.connect(
                lambda _checked=False, p=placement: self._place_labels(chosen, p)
            )
            grid.addWidget(button, index // 2, index % 2)
        return host

    # -- several elements moved and resized as one ---------------------------------
    def _build_group_of_several(self, menu: Menu) -> None:
        """With several elements selected, the place and the size of the box of those that are not
        locked, which move them or resize them as one block (:mod:`bdstyler.core.group_resize`),
        and what a resize of them does. They hide while there are none.
        """
        host = QWidget()
        rows = QVBoxLayout(host)
        rows.setContentsMargins(16, 0, 16, 16)
        rows.setSpacing(8)
        caption = QLabel(tr("Zone de la sélection"))
        caption.setProperty("role", "muted")
        rows.addWidget(caption)
        width, height = menu.size
        spins: list[tuple[QSpinBox, str, int, int]] = []
        for fields in (
            (
                ("x", "X ", tr("Position horizontale de la sélection"), 0, width),
                ("y", "Y ", tr("Position verticale de la sélection"), 0, height),
            ),
            (
                ("width", "↔ ", tr("Largeur de la sélection"), 1, width),
                ("height", "↕ ", tr("Hauteur de la sélection"), 1, height),
            ),
        ):
            row = QHBoxLayout()
            row.setSpacing(8)
            for attr, mark, name, low, high in fields:
                spin = QSpinBox()
                spin.setRange(low, high)
                spin.setPrefix(mark)
                spin.setSuffix(tr(" px"))
                spin.setToolTip(name)
                spin.setAccessibleName(name)
                _may_narrow(spin)
                # a step for each number entered, not for each of its digits
                spin.setKeyboardTracking(False)
                spins.append((spin, attr, low, high))
                row.addWidget(spin, 1)
            rows.addLayout(row)
        keep = QCheckBox(tr("Conserver les proportions"))
        texts = QCheckBox(tr("Redimensionner aussi les textes"))
        texts.setToolTip(
            tr(
                "Les lettres, les bordures, les coins arrondis, les contours et les ombres "
                "changent aussi, du plus petit des deux facteurs (largeur et hauteur)."
            )
        )
        rows.addWidget(keep)
        rows.addWidget(texts)
        self._layout.insertWidget(self._layout.count() - 1, host)  # above the room left

        def follow() -> None:
            shown = self._menu()
            box = None if shown is None else selection_box(shown.elements, self._ids)
            host.setVisible(box is not None)
            if shown is None or box is None:
                return
            for spin, attr, low, high in spins:
                value: int = getattr(box, attr)
                admitted = (min(low, value), max(high, value))
                if (spin.minimum(), spin.maximum()) != admitted:
                    _quiet(spin, spin.setRange, *admitted)
                _show_number(spin, value)
            imposed = imposes_proportions(shown.elements, self._ids)
            keep.setEnabled(not imposed)
            keep.setToolTip(
                tr("Avec une forme inclinée, toute la sélection garde ses proportions.")
                if imposed
                else tr(
                    "Changer la largeur ou la hauteur, ou tirer un coin, conserve les "
                    "proportions. Maj, en tirant un coin, fait le contraire."
                )
            )
            _quiet(keep, keep.setChecked, imposed or self.resize_options.keep_proportions)
            _quiet(texts, texts.setChecked, self.resize_options.texts)

        follow()
        self._refreshers.append(follow)
        for spin, attr, _low, _high in spins:
            spin.valueChanged.connect(lambda value, a=attr: self._set_group(a, value))
            spin.editingFinished.connect(follow)  # the range of before, once it is back in
        keep.toggled.connect(partial(setattr, self.resize_options, "keep_proportions"))
        texts.toggled.connect(partial(setattr, self.resize_options, "texts"))
        doc, menu_id, ids = self._doc, self._menu_id, tuple(self._ids)

        def leave() -> None:
            # A number typed but not entered (keyboard tracking off) when the form is taken
            # down is written to the elements that the form was made for, once the change that
            # takes it down is over (see _write_left_entry).
            for spin, attr, _low, _high in spins:
                with QSignalBlocker(spin):
                    before = spin.value()
                    spin.interpretText()
                    typed = spin.value()
                if typed != before:
                    edit = self._group_edit
                    QTimer.singleShot(
                        0,
                        self,
                        partial(self._write_left_group, doc, menu_id, ids, edit, attr, typed),
                    )

        self._entries.append(leave)

    def _set_group(self, attr: str, value: int) -> None:
        """Gives ``attr`` of the box of the elements selected ``value`` (:meth:`_write_group`)."""
        doc = self._doc
        if doc is None or self._menu_id is None:
            return
        self._pushing = True
        try:
            self._group_edit = self._write_group(
                doc, self._menu_id, self._ids, self._group_edit, attr, value
            )
        finally:
            self._pushing = False
        self.refresh()  # the fields show what was held within the limits

    def _write_left_group(
        self,
        doc: ProjectDocument | None,
        menu_id: str | None,
        ids: Sequence[str],
        edit: _GroupEdit | None,
        attr: str,
        value: int,
    ) -> None:
        """Writes what was typed in a field of the box of a selection whose form was taken down
        before the entry ended.
        """
        if doc is None or menu_id is None or doc is not self._doc:
            return  # another project is open
        self._write_group(doc, menu_id, ids, edit, attr, value)

    def _write_group(
        self,
        doc: ProjectDocument,
        menu_id: str,
        ids: Sequence[str],
        edit: _GroupEdit | None,
        attr: str,
        value: int,
    ) -> _GroupEdit | None:
        """Gives ``attr`` of the box of the elements ``ids`` ``value``: moves them, or resizes
        them about its top left corner, from what they were when the editing ``edit`` started,
        so that an arrow held down drifts by nothing. The steps of one editing make one undo
        step; it ends with the form, or once anything else is done. Returns the editing under
        way.
        """
        menu = doc.project.find_menu(menu_id)
        if menu is None or selection_box(menu.elements, ids) is None:
            return edit
        if edit is None or not _goes_on(doc, edit):
            edit = _GroupEdit(GroupResize(menu.elements, ids, menu.bounds))
        resize, now = edit.resize, edit.scaling
        box = resize.box
        anchor = (Fraction(box.x), Fraction(box.y))
        if attr == "x":
            scaling = resize.moved(anchor, value - box.x, now.dy, now)
        elif attr == "y":
            scaling = resize.moved(anchor, now.dx, value - box.y, now)
        else:
            factor = Fraction(value, getattr(box, attr))
            uniform = self.resize_options.keep_proportions or resize.uniform
            sx = factor if uniform or attr == "width" else now.sx
            sy = factor if uniform or attr == "height" else now.sy
            scaling = resize.scaled(anchor, sx, sy, now, uniform=uniform)
        edit.scaling = scaling
        elements = resize.elements(anchor, scaling, texts=self.resize_options.texts)
        step = tr("Déplacer") if scaling.sx == 1 == scaling.sy else tr("Redimensionner")
        ops.resize_elements(doc, menu_id, elements, text=step, session=edit.token)
        return edit

    def _build_labels_of_several(self, menu: Menu) -> None:
        """With several elements selected, the places of the labels of the buttons among them
        that show a video, while one of them is not locked: none for a pop-up menu, which shows
        no picture of a video.
        """
        chosen = set(self._ids)
        videos = [
            element.id
            for element in menu.elements
            if element.id in chosen
            and isinstance(element, Button)
            and element.thumbnail_title_id is not None
        ]
        if not videos or self._owner() is not None:
            return
        stretch = self._layout.takeAt(self._layout.count() - 1)
        host = QWidget()
        rows = QVBoxLayout(host)
        rows.setContentsMargins(16, 0, 16, 16)
        rows.setSpacing(8)
        caption = QLabel(tr("Texte des boutons vidéo"))
        caption.setProperty("role", "muted")
        caption.setWordWrap(True)
        rows.addWidget(caption)
        rows.addWidget(self._placement_buttons(videos))
        inside = _PlacementButton(tr("Dans le bouton"))
        inside.focusReleased.connect(self.focusReleased)
        inside.setObjectName("labelPlace-inside")
        inside.clicked.connect(lambda _checked=False: self._place_labels(videos, "inside"))
        rows.addWidget(inside)
        self._layout.addWidget(host)
        if stretch is not None:
            self._layout.addItem(stretch)

        def follow() -> None:  # the places leave the locked buttons alone
            shown = self._menu()
            host.setVisible(
                shown is not None and any(e.id in videos and not e.locked for e in shown.elements)
            )

        follow()
        self._refreshers.append(follow)

    def _place_labels(self, ids: Sequence[str], placement: Placement) -> None:
        if self._doc is None or self._menu_id is None:
            return
        self._pushing = True
        try:
            ops.place_labels(self._doc, self._menu_id, ids, placement)
        finally:
            self._pushing = False
        self.refresh()

    def _label_row(self, fields: Sequence[tuple[str, str, str, int, int]]) -> QWidget:
        """Spin boxes of the place or of the size of the label apart, as :meth:`_geometry_row`
        makes those of the element, in the coordinates of the menu.
        """
        shown = self._element()
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        def entered(read: Callable[[], None]) -> None:
            if shown is not None and self._element() is shown:
                read()

        for attr, mark, name, low, high in fields:
            spin = QSpinBox()
            spin.setRange(low, high)
            spin.setPrefix(mark)
            spin.setSuffix(tr(" px"))
            spin.setToolTip(name)
            spin.setAccessibleName(name)
            _may_narrow(spin)
            read = partial(self._refresh_label_spin, spin, attr, low, high)
            read()
            spin.valueChanged.connect(lambda value, a=attr: self._set_label(a, value))
            spin.editingFinished.connect(partial(entered, read))
            self._label_readers.append(read)
            self._refreshers.append(read)
            row.addWidget(spin, 1)
        return host

    def _refresh_label_spin(self, spin: QSpinBox, attr: str, low: int, high: int) -> None:
        element = self._element()
        label = element.active_label() if isinstance(element, Button) else None
        if label is None:
            return
        value: int = getattr(label, attr)
        admitted = (min(low, value), max(high, value))
        if (spin.minimum(), spin.maximum()) != admitted:
            _quiet(spin, spin.setRange, *admitted)
        _quiet(spin, spin.setValue, value)

    def _set_label(self, attr: str, value: int) -> None:
        element = self._element()
        label = element.active_label() if isinstance(element, Button) else None
        if element is None or label is None or self._doc is None or self._menu_id is None:
            return
        moved = dataclasses.replace(label, **{attr: value}).moved(-element.rect.x, -element.rect.y)
        self._push(
            SetPlaceCommand(
                self._doc,
                self._menu_id,
                element.id,
                element.rect,
                moved,
                tr("Géométrie du texte"),
                kind="label",
                mergeable=True,
            )
        )

    # -------------------------------------------------------------- form: menu
    def _build_menu_form(self, menu: Menu) -> None:
        popup = self._owner() is not None
        self._build_menu_identity(menu)
        if not popup:  # behind a pop-up menu there is the movie, with its sound
            self._build_menu_background(menu)
            self._build_menu_music()
        self._build_menu_information()
        self._build_menu_navigation(menu)
        self._build_menu_palette()
        self._layout.addStretch(1)

    def _build_menu_identity(self, menu: Menu) -> None:
        if self._owner() is not None:
            form = self._section(tr("Menu pop-up"), "menu")
            self._add_popup_owner(form)
        else:
            form = self._section(tr("Menu"), "menu")
            name = QLineEdit(menu.name)
            name.textEdited.connect(
                lambda text: self._push_menu("name", text, tr("Renommer le menu"), mergeable=True)
            )
            self._primary_field = name
            form.addRow(tr("Nom"), name)

        # The size of a menu is the one of the disc: it is shown, not chosen. A menu of the other
        # size (a project of another disc, a menu of an older version) says so and is converted,
        # with its elements, in one step.
        size = QLabel()
        size.setObjectName("menu-size")  # what the tests (and a stylesheet) call these widgets
        size.setWordWrap(True)
        size.setIndent(0)  # the padding of the style gives it a frame: no indent of its own
        mismatch = QWidget()
        mismatch.setObjectName("menu-mismatch")
        mismatch_layout = QVBoxLayout(mismatch)
        mismatch_layout.setContentsMargins(0, 0, 0, 0)
        note = QLabel()
        note.setObjectName("menu-size-note")
        note.setWordWrap(True)
        note.setProperty("role", "danger")  # in the colors of the interface, whichever they are
        convert = QPushButton(tr("Convertir au format du disque"))
        convert.setObjectName("menu-convert")
        convert.setToolTip(
            tr(
                "Le menu prend la taille du disque : ses éléments sont déplacés et "
                "redimensionnés dans la même proportion, en une seule étape d'annulation"
            )
        )
        mismatch_layout.addWidget(note)
        mismatch_layout.addWidget(convert, 0, Qt.AlignmentFlag.AlignLeft)

        def show_resolution() -> None:
            current, doc = self._menu(), self._doc
            if current is None or doc is None:
                return
            disc = doc.project.disc.menu_resolution
            width, height = current.size
            fits = current.resolution is disc
            if fits:
                size.setText(
                    tr("{width} × {height} (celle du disque)").format(width=width, height=height)
                )
            else:
                size.setText(f"{width} × {height}")
            note.setText(
                tr(
                    "Ce menu fait {width} × {height} et le disque {disc_width} × {disc_height} : "
                    "il ne pourra pas être gravé tant qu'il n'est pas converti."
                ).format(
                    width=width, height=height, disc_width=disc.size[0], disc_height=disc.size[1]
                )
            )
            mismatch.setVisible(not fits)

        def convert_to_the_disc() -> None:
            if self._doc is None or self._menu_id is None:
                return
            self._pushing = True
            try:
                ops.convert_menu(self._doc, self._menu_id)
            finally:
                self._pushing = False
            show_resolution()  # the panel ignores its own changes: update the size and the note

        form.addRow(tr("Résolution"), size)
        form.addRow(mismatch)  # placed before being shown: never a window of its own
        show_resolution()
        self._refreshers.append(show_resolution)
        convert.clicked.connect(convert_to_the_disc)

        buttons = menu.buttons()
        default = ValueCombo()
        default.set_options(
            [(None, tr("(premier bouton)"))]
            + [(b.id, f"{n}. {b.label}") for n, b in enumerate(buttons, 1)]
        )
        default.select_value(menu.default_button_id)
        default.activated.connect(lambda i: self._set_default_button(default.value_at(i)))
        self._add_named_above(form, tr("Bouton par défaut"), default)
        if self._owner() is None:  # a pop-up menu has no clip of its own to last
            self._add_end_action(form)
            self._add_clip_length(form)

    def _add_end_action(self, form: QFormLayout) -> None:
        """What the disc does once a menu of the disc has been shown for its length
        (:attr:`Menu.end_action`); none: a still menu stays, one that moves starts over.
        """
        combo = ValueCombo()
        combo.setObjectName("menu-end-action")
        combo.setToolTip(
            tr(
                "Ce que fait la platine quand le menu a été affiché pendant sa durée. Le "
                "décompte continue pendant qu'on se déplace dans le menu. Fonction "
                "expérimentale, jamais essayée sur une platine."
            )
        )
        self._add_named_above(form, tr("À la fin de sa durée"), combo)

        def show_end() -> None:
            menu, doc = self._menu(), self._doc
            if menu is None or doc is None:
                return
            project = doc.project
            stays = tr("Le menu recommence") if menu.moves else tr("Le menu reste affiché")
            options: list[tuple[Action | None, str]] = [
                (None, stays),
                (Action(kind=ActionKind.NONE), tr("Arrêter la lecture")),
            ]
            options += [
                (
                    Action(kind=ActionKind.JUMP_TITLE, title_id=title.id),
                    tr("Lire « {name} »").format(name=title.name),
                )
                for title in project.titles
            ]
            main = project.main_menu()
            if main is not None and main.id != menu.id:
                options.append((Action(kind=ActionKind.JUMP_MENU), tr("Retour au menu principal")))
            options += [
                (
                    Action(kind=ActionKind.JUMP_MENU, menu_id=other.id),
                    tr("Menu « {name} »").format(name=other.name),
                )
                for other in project.menus
                if other.id != menu.id
            ]
            value = menu.end_action
            if value is not None and value.kind is ActionKind.JUMP_MENU:
                shown_by_itself = value.menu_id == menu.id or (
                    value.menu_id is None and main is not None and main.id == menu.id
                )
                if shown_by_itself:  # the disc reads it as no end at all
                    value = None
            if all(value != each for each, _ in options):
                assert value is not None
                options.append((value, describe_action(project, value)))
            combo.set_options(options)
            combo.select_value(value)

        def choose_end(index: int) -> None:
            self._push_menu("end_action", combo.value_at(index), tr("Fin du menu"))
            self.refresh()  # the length of a still menu comes and goes with its end

        show_end()
        self._refreshers.append(show_end)
        self._show_end = show_end
        combo.activated.connect(choose_end)

    def _has_length(self, project: Project, menu: Menu) -> bool:
        """Whether the length of ``menu`` counts: it moves, or something follows it."""
        return menu.moves or project.end_of_menu(menu) is not None

    def _add_clip_length(self, form: QFormLayout) -> None:
        """The length of a menu that moves (:attr:`Menu.moves`, that of its clip) or that ends
        (:attr:`Menu.end_action`); hidden for a still menu without an end, so what changes that
        has to refresh the form.
        """
        spin = _ClipLengthSpin()
        spin.setRange(0, CLIP_MS_MAX // 1000)
        spin.setSingleStep(5)
        spin.setSuffix(tr(" s"))
        spin.setKeyboardTracking(False)  # "45" is one value, not 4 then 45
        form.addRow(tr("Durée du menu"), spin)

        def show_length() -> None:
            menu, doc = self._menu(), self._doc
            if menu is None or doc is None:
                return
            ends = doc.project.end_of_menu(menu) is not None
            length = menu.clip_duration_ms
            if length is not None:
                seconds = max(1, round(length / 1000))
            else:  # a still menu with an end and no length is shown this long
                seconds = 0 if menu.moves else DEFAULT_END_AFTER_MS // 1000
            lowest = 0 if menu.moves else min(CLIP_OFFERED_S, seconds)
            # short: the field must hold it in the inspector at its narrowest
            special = tr("Automatique (≥ 5 min)") if menu.moves else ""
            # only what changes: either call writes over a number being typed
            if spin.minimum() != lowest:
                _quiet(spin, spin.setMinimum, lowest)
            if spin.specialValueText() != special:
                spin.setSpecialValueText(special)
            spin.setToolTip(_length_tip(menu.moves, ends))
            _show_number(spin, seconds)
            form.setRowVisible(spin, menu.moves or ends)

        def choose_length(seconds: int) -> None:
            menu, doc = self._menu(), self._doc
            if menu is None or doc is None or not self._has_length(doc.project, menu):
                return  # typed, and left in a menu that an undo has made still
            length = _clip_length(seconds)
            if length is not None and length > seconds * 1000:  # typed too short
                _quiet(spin, spin.setValue, length // 1000)
            self._push_menu("clip_duration_ms", length, tr("Durée du menu"), mergeable=True)
            self.refresh()  # what a video behind the menu takes follows its length

        show_length()
        self._refreshers.append(show_length)
        spin.valueChanged.connect(choose_length)
        doc, menu_id = self._doc, self._menu_id

        def leave() -> None:
            # A length typed but not entered (keyboard tracking off) when the form is taken down
            # is written to the menu that the form was made for, once the change that takes it
            # down is over (see _write_left_entry).
            with QSignalBlocker(spin):
                before = spin.value()
                spin.interpretText()
                typed = spin.value()
            if typed != before:
                length = _clip_length(typed)
                QTimer.singleShot(0, self, partial(self._write_left_length, doc, menu_id, length))

        self._entries.append(leave)

    def _write_left_length(
        self, doc: ProjectDocument | None, menu_id: str | None, length: int | None
    ) -> None:
        """Writes the length of a menu typed in a form taken down before the entry ended."""
        if doc is None or menu_id is None or doc is not self._doc:
            return  # another project is open
        menu = doc.project.get_menu(menu_id)
        if menu is None or not self._has_length(doc.project, menu):
            return
        command = SetFieldCommand.for_menu(
            doc, menu_id, "clip_duration_ms", length, tr("Durée du menu"), mergeable=True
        )
        if not command.changes_nothing:
            doc.undo_stack.push(command)  # not ``_push``: the form shown now follows the change

    def _add_popup_owner(self, form: QFormLayout) -> None:
        """What a pop-up menu has where the other menus have their name: the title that it is
        shown over, and why it has neither background nor music to set."""
        shown = QLabel()
        shown.setObjectName("popup-owner")
        shown.setTextFormat(Qt.TextFormat.PlainText)  # the name of the title as it was typed
        shown.setWordWrap(True)
        form.addRow(shown)

        def show_owner() -> None:
            if (owner := self._owner()) is not None:
                text = tr(
                    "La touche Pop-up de la télécommande l'affiche sur « {title} », qui "
                    "continue : il n'a ni fond ni musique."
                ).format(title=owner.name)
                # A title starts with the name of its file, often one long word, which would widen
                # the whole panel.
                shown.setText(breakable(text))

        show_owner()
        self._refreshers.append(show_owner)

    def _build_menu_background(self, menu: Menu) -> None:
        form = self._section(tr("Fond"), "background")
        self._background = self._sections[-1]
        kind = ValueCombo()
        kind.set_options(
            [
                (BackgroundKind.COLOR, tr("Couleur unie")),
                (BackgroundKind.IMAGE, tr("Image fixe")),
                (BackgroundKind.VIDEO, tr("Vidéo en boucle")),
            ]
        )
        _hold_its_texts(kind)
        form.addRow(tr("Type"), kind)
        color = ColorButton(menu.background.color)
        form.addRow(tr("Couleur"), color)
        opacity, show_opacity = self._opacity_row(color)
        form.addRow(opacity)
        image = self._menu_path_row(form, tr("Image"), "background.image_path", tr(IMAGE_FILTER))
        video = self._menu_video_row(form)
        fit = ValueCombo()
        fit.set_options(
            [
                (FitMode.COVER, tr("Remplir (rogner)")),
                (FitMode.CONTAIN, tr("Contenir")),
                (FitMode.STRETCH, tr("Étirer")),
            ]
        )
        fit.select_value(menu.background.fit)
        fit.activated.connect(
            lambda i: self._push_menu("background.fit", fit.value_at(i), tr("Ajustement du fond"))
        )
        _hold_its_texts(fit)
        form.addRow(tr("Ajustement"), fit)
        estimate = QLabel()
        estimate.setObjectName("menu-video-estimate")
        estimate.setProperty("role", "muted")
        estimate.setWordWrap(True)
        form.addRow(estimate)
        # Rows of some types only: all built, those of the other types hidden.
        kind_rows: list[tuple[QWidget, set[BackgroundKind]]] = [
            (opacity, {BackgroundKind.COLOR}),
            (image, {BackgroundKind.IMAGE}),
            (video, {BackgroundKind.VIDEO}),
            (fit, {BackgroundKind.IMAGE, BackgroundKind.VIDEO}),
        ]

        def choose_color(value: str) -> None:
            self._push_menu("background.color", value, tr("Couleur de fond"))
            show_opacity()

        def show_background() -> None:
            current = self._menu()
            if current is None:
                return
            kind.select_value(current.background.kind)
            color.set_color(current.background.color)
            show_opacity()
            for field, row_kinds in kind_rows:
                form.setRowVisible(field, current.background.kind in row_kinds)
            self._show_video_estimate(form, estimate, current)

        def choose_kind(index: int) -> None:
            self._push_menu("background.kind", kind.value_at(index), tr("Type de fond"))
            # the panel ignores its own changes: the rows of the new type, and the length of the
            # menu, which a video makes move
            self.refresh()

        color.colorChanged.connect(choose_color)
        show_background()
        self._refreshers.append(show_background)
        kind.activated.connect(choose_kind)

    def _show_video_estimate(self, form: QFormLayout, estimate: QLabel, menu: Menu) -> None:
        """How long the clip of a menu with a video behind it lasts, and the room it may take."""
        found = None
        if self._doc is not None:
            found = video_menu_estimate(menu, avchd=self._doc.project.disc.disc_type.avchd)
        form.setRowVisible(estimate, found is not None)
        if found is not None:
            seconds, room = found
            estimate.setText(
                tr("Clip du menu : {duration}, au plus environ {size} sur le disque.").format(
                    duration=format_duration(seconds), size=format_size(room, 1)
                )
            )

    def _menu_video_row(self, form: QFormLayout) -> QWidget:
        """:meth:`_menu_path_row` for the video behind the menu, whose length is measured and kept
        with it: a file that cannot be read is told of, and the video stays what it was.
        """
        doc, menu_id = self._doc, self._menu_id
        label = tr("Vidéo")

        def step(entry: str) -> SetFieldCommand | None:
            if doc is None or menu_id is None:
                return None
            menu = doc.project.find_menu(menu_id)
            if menu is None:
                return None
            path = _file_of(entry)
            length: int | None = None
            failure = ""
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)  # ffprobe reads the file
            try:
                if path is not None:
                    length = media_import.menu_video(path)
            except ToolError as exc:
                failure = str(exc)
            finally:
                QApplication.restoreOverrideCursor()
            if failure:
                QMessageBox.warning(self, tr("Vidéo de fond"), failure)
                return None
            background = dataclasses.replace(
                menu.background, video_path=path, video_duration_ms=length
            )
            return SetFieldCommand.for_menu(doc, menu_id, "background", background, label)

        def show_chosen() -> None:
            menu = self._menu()
            if menu is not None:
                edit.show_value(str(menu.background.video_path or ""))
            self.refresh()  # the estimate of its clip

        host, edit = self._path_row(form, label, "background.video_path", tr(VIDEO_FILTER), step,
                                    show_chosen, kind=VIDEOS)  # fmt: skip
        return host

    def _opacity_row(self, swatch: ColorButton) -> tuple[QWidget, Callable[[], None]]:
        """The opacity of the color of the background, and what reads it again from the model."""
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)  # as in the forms, the name holds it: the slider lines up with the fields
        name = QLabel(tr("Opacité"))
        name.setProperty(_ROW_NAME, True)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, 100)
        slider.setPageStep(10)
        slider.setMinimumWidth(60)
        slider.setAccessibleName(tr("Opacité"))
        name.setBuddy(slider)
        percent = QLabel()
        percent.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        widest = tr("{percent} %").format(percent=100)
        percent.setMinimumWidth(percent.fontMetrics().horizontalAdvance(widest) + 2)
        row.addWidget(name)
        row.addWidget(slider, 1)
        row.addSpacing(_NAME_GAP)
        row.addWidget(percent)
        # The alpha the slider left: back to its percentage, it gives that alpha back exactly.
        start = [255]
        drag = [0]

        def alpha_of_the_menu() -> int | None:
            menu = self._menu()
            return None if menu is None else RGBA.from_hex(menu.background.color).a

        def show() -> None:
            alpha = alpha_of_the_menu()
            if alpha is None:
                return
            if not slider.isSliderDown():
                start[0] = alpha
            _quiet(slider, slider.setValue, _percent(alpha))
            percent.setText(tr("{percent} %").format(percent=_percent(alpha)))

        def new_drag() -> None:
            drag[0] += 1
            if (alpha := alpha_of_the_menu()) is not None:
                start[0] = alpha

        def move(value: int) -> None:
            menu = self._menu()
            if menu is None or self._doc is None or self._menu_id is None:
                return
            red, green, blue, _alpha = RGBA.from_hex(menu.background.color)
            alpha = start[0] if value == _percent(start[0]) else round(value * 255 / 100)
            color = RGBA(red, green, blue, alpha).to_hex()
            percent.setText(tr("{percent} %").format(percent=value))
            swatch.set_color(color)
            self._push(_OpacityStep(self._doc, self._menu_id, color, drag[0]))

        slider.sliderPressed.connect(new_drag)
        slider.sliderReleased.connect(new_drag)
        slider.valueChanged.connect(move)
        show()
        return host, show

    def _build_menu_music(self) -> None:
        """The music of the menu: a sound file played again and again while the menu is shown."""
        form = self._section(tr("Musique"), "music")
        name = BreakableLabel()
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        choose = QPushButton(tr("Choisir…"))
        remove = QPushButton(tr("Retirer"))
        row.addWidget(choose)
        row.addWidget(remove)
        row.addStretch(1)
        form.addRow(tr("Fichier"), name)
        form.addRow(host)
        fades = [
            (
                "fade_in_ms",
                self._add_fade(
                    form,
                    tr("Fondu d'entrée"),
                    "fade_in_ms",
                    tr(
                        "La musique monte peu à peu au début du menu, une seule fois : pas à "
                        "chaque répétition du fichier. 0 : pas de fondu."
                    ),
                ),
            ),
            (
                "fade_out_ms",
                self._add_fade(
                    form,
                    tr("Fondu de sortie"),
                    "fade_out_ms",
                    tr(
                        "La musique baisse peu à peu à la fin du menu, avant que la platine le "
                        "relance. 0 : pas de fondu."
                    ),
                ),
            ),
        ]

        def show_music() -> None:
            menu = self._menu()
            if menu is None:
                return
            music = menu.music
            remove.setEnabled(music is not None)
            for field, spin in fades:  # of the music: none to set without it
                if music is not None:
                    _quiet(spin, spin.setValue, getattr(music, field) / 1000)
                form.setRowVisible(spin, music is not None)
            if music is None:
                name.setText(tr("Aucune : le menu est silencieux."))
                name.setToolTip("")
                return
            name.setText(_music_label(music))
            name.setToolTip(literal_tooltip(str(music.path)))

        def choose_music() -> None:
            menu = self._menu()
            start = str(menu.music.path) if menu is not None and menu.music is not None else ""
            chosen = self._choose_file_box(MUSIC, tr("Musique du menu"), start, tr(AUDIO_FILTER))
            if not chosen:
                return
            failure = ""
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)  # ffprobe reads the file
            try:
                music = media_import.menu_music(Path(chosen))
            except ToolError as exc:
                failure = str(exc)
            finally:
                QApplication.restoreOverrideCursor()
            if failure:
                QMessageBox.warning(self, tr("Musique du menu"), failure)
                return
            current = self._menu()
            music = media_import.keeping_fades(music, current.music if current else None)
            self._push_menu("music", music, tr("Musique du menu"))
            # the panel ignores its own changes: the music and the length of the menu are shown
            self.refresh()

        def remove_music() -> None:
            self._push_menu("music", None, tr("Retirer la musique du menu"))
            self.refresh()

        show_music()
        self._refreshers.append(show_music)
        choose.clicked.connect(lambda _checked=False: choose_music())
        remove.clicked.connect(lambda _checked=False: remove_music())

    def _add_fade(self, form: QFormLayout, label: str, field: str, tooltip: str) -> QDoubleSpinBox:
        """A row for a fade of the music of the menu, in seconds."""
        spin = QDoubleSpinBox()
        spin.setRange(0, FADE_MS_MAX / 1000)
        spin.setDecimals(1)
        spin.setSingleStep(0.5)
        spin.setSuffix(tr(" s"))
        spin.setToolTip(tooltip)

        def choose_fade(seconds: float) -> None:
            self._push_menu(f"music.{field}", round(seconds * 1000), label, mergeable=True)

        spin.valueChanged.connect(choose_fade)
        form.addRow(label, spin)
        return spin

    def _build_menu_information(self) -> None:
        """What the menu holds, the template of the project and what the check of the disc says."""
        form = self._section(tr("Informations"), "information")
        counts = QLabel()
        counts.setWordWrap(True)
        template = QLabel()
        template.setWordWrap(True)
        template.setProperty("role", "muted")

        card = QFrame()
        card.setObjectName("discCheck")
        card_row = QHBoxLayout(card)
        card_row.setContentsMargins(12, 6, 6, 6)
        card_row.setSpacing(9)
        dot = Dot(theme_colors().success, 9)
        status = QLabel()
        status.setObjectName("discCheckText")
        status.setWordWrap(True)
        details = QPushButton(tr("Détails ›"))
        details.setProperty("variant", "link")
        details.setCursor(Qt.CursorShape.PointingHandCursor)
        details.clicked.connect(lambda _checked=False: self.checkDetailsRequested.emit())
        card_row.addWidget(dot)
        card_row.addWidget(status, 1)
        card_row.addWidget(details)

        form.addRow(counts)
        form.addRow(template)
        form.addRow(card)

        def show_information() -> None:
            menu, doc = self._menu(), self._doc
            if menu is None or doc is None:
                return
            elements, buttons = len(menu.elements), len(menu.buttons())
            counts.setText(
                tr("{elements} dont {buttons}").format(
                    elements=trn("{count} élément", "{count} éléments", elements).format(
                        count=elements
                    ),
                    buttons=trn("{count} bouton", "{count} boutons", buttons).format(count=buttons),
                )
            )
            name = template_name(doc.project)
            template.setText(tr("Modèle « {name} »").format(name=name) if name else "")
            form.setRowVisible(template, bool(name))

        def show_check() -> None:
            problem = self._disc_problem
            colors = theme_colors()
            if self._doc is not None and not self._doc.project.titles:
                # nothing to correct in a project that has no title yet
                state, color = "empty", colors.muted
                text = tr("Vérification Blu-ray : aucun titre pour l'instant")
            elif problem:
                state, color = "warning", colors.warning
                text = tr("Vérification Blu-ray : à corriger")
            else:
                state, color = "ready", colors.success
                text = tr("Vérification Blu-ray : prêt")
            dot.set_color(color)
            status.setText(text)
            card.setProperty("state", state)
            _restyle(card)
            _restyle(status)
            tip = plain_tooltip(problem) if problem else ""
            card.setToolTip(tip)
            status.setToolTip(tip)

        show_information()
        show_check()
        self._refreshers.append(show_information)
        self._show_check = show_check

    def _build_menu_navigation(self, menu: Menu) -> None:
        form = self._section(tr("Navigation"), "menu-navigation", "navigation")
        hint = QLabel(tr("Les flèches de la télécommande passent d'un bouton à l'autre."))
        hint.setWordWrap(True)
        hint.setProperty("role", "muted")
        form.addRow(hint)
        auto = self._auto_navigation_button()
        auto.setEnabled(len(menu.buttons()) > 1)
        form.addRow(auto)

    def _build_menu_palette(self) -> None:
        form = self._section(tr("Palette de couleurs"), "palette", "style")
        swatches = QWidget()
        grid = QGridLayout(swatches)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(4)
        grid.setColumnStretch(8, 1)
        edit = QPushButton(tr("Palette de &couleurs…").replace("&", ""))
        edit.clicked.connect(lambda _checked=False: self.paletteRequested.emit())
        form.addRow(swatches)
        form.addRow(edit)

        def show_palette() -> None:
            if self._doc is None:
                return
            clear_layout(grid)
            for index, color in enumerate(palette_of(self._doc.project)):
                swatch = QToolButton()
                swatch.setObjectName("paletteSwatch")
                swatch.setIcon(color_swatch_icon(color.rgb, 20))
                swatch.setIconSize(QSize(20, 20))
                swatch.setToolTip(plain_tooltip(color.rgb, describe_color(color)))
                swatch.setAccessibleName(f"{color.rgb}, {describe_color(color)}")
                swatch.setCursor(Qt.CursorShape.PointingHandCursor)
                swatch.clicked.connect(lambda _checked=False: self.paletteRequested.emit())
                grid.addWidget(swatch, index // 8, index % 8)

        show_palette()
        self._refreshers.append(show_palette)

    def _menu_path_row(self, form: QFormLayout, label: str, path: str, file_filter: str) -> QWidget:
        """Adds a "path + browse" row bound to a menu field; returns its field widget."""
        step = self._menu_step(path, label)
        host, _edit = self._path_row(form, label, path, file_filter, step, kind=PICTURES)
        return host

    def _path_row(
        self,
        form: QFormLayout,
        label: str,
        path: str,
        file_filter: str,
        step: Callable[[str], SetFieldCommand | None],
        entered: Callable[[], None] | None = None,
        *,
        kind: QStandardPaths.StandardLocation,
    ) -> tuple[QWidget, _ValueEdit]:
        """A "path + browse" row for the menu field ``path``, which holds a file of ``kind``,
        written as ``step`` says (see :meth:`_bind_entry`); returns the row and its field.
        """
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        edit = _ValueEdit(str(self._read_menu(path) or ""))
        edit.setAccessibleName(label)  # the name of the row goes to the box around it
        browse = QToolButton()
        browse.setText("…")
        browse.setToolTip(tr("Parcourir"))
        browse.setProperty("variant", "box")
        row.addWidget(edit, 1)
        row.addWidget(browse)
        finished = self._bind_entry(edit, step, entered)

        def choose() -> None:
            chosen = self._choose_file_box(kind, label, edit.text(), file_filter)
            if chosen:
                edit.setText(chosen)
                finished()

        browse.clicked.connect(lambda _checked=False: choose())
        form.addRow(label, host)
        return host, edit

    def _choose_file_box(
        self, kind: QStandardPaths.StandardLocation, caption: str, current: str, file_filter: str
    ) -> str:
        """The file that a dialog answers, which starts from ``current``; "" if cancelled."""
        path = self._doc.path if self._doc else None
        start = dialog_start(
            kind, last_folder(kind), path.parent if path else None, current=current
        )
        chosen, _ = QFileDialog.getOpenFileName(self, caption, start, file_filter)
        if chosen:
            remember_folder(kind, chosen)
        return chosen

    # ------------------------------------------------------------ form: element
    def _build_element_form(self, element: MenuElement) -> None:
        menu = self._menu()
        assert menu is not None
        if isinstance(element, TextElement):
            form = self._section(tr("Texte"), "text")
            self._add_line(form, tr("Nom"), "name")
            content = self._add_text_content(form, element)
            self._add_video_name(form, content.textChanged)
            self._build_position(menu)
            self._build_text_style()
        elif isinstance(element, ImageElement):
            form = self._section(tr("Image"), "image")
            self._add_line(form, tr("Nom"), "name")
            self._add_image_content(form)
            self._build_position(menu)
            self._build_image_style()
        elif isinstance(element, ShapeElement):
            form = self._section(tr("Forme"), "shape")
            self._add_line(form, tr("Nom"), "name")
            kind, turn = self._add_shape_content(form)
            place = self._build_position(menu)
            # A quarter turn changes the box by which the shape is placed, which the fields of the
            # position show (the panel ignores its own changes: nothing else would make them read
            # it again).
            turn.valueChanged.connect(lambda _degrees: place())
            self._build_shape_style(kind)
        elif isinstance(element, Button):
            form = self._section(tr("Bouton"), "button")
            self._add_line(form, tr("Nom"), "name")
            written = self._add_line(form, tr("Libellé"), "label", primary=True)
            self._add_video_name(form, written.textEdited)
            self._build_position(menu)
            self._build_button(element, menu)
        self._layout.addStretch(1)

    def _build_position(self, menu: Menu) -> Callable[[], None]:
        """The place, the size and the visibility of the element. Gives back what makes the fields
        of the place and of the size read the element again."""
        width, height = menu.size
        form = self._section(tr("Position"), "position")
        place, read_place = self._geometry_row(
            (
                ("x", "X ", tr("Position horizontale"), 0, width),
                ("y", "Y ", tr("Position verticale"), 0, height),
            )
        )
        form.addRow(place)
        size, read_size = self._geometry_row(
            (
                ("width", "↔ ", tr("Largeur"), 1, width),
                ("height", "↕ ", tr("Hauteur"), 1, height),
            )
        )
        form.addRow(size)
        self._add_checks(
            form, ((tr("Visible"), "visible"), (tr("Verrouillé"), "locked")), across=True
        )
        readers = [*read_place, *read_size]

        def read_again() -> None:
            for read in readers:
                read()

        return read_again

    def _add_text_content(self, form: QFormLayout, element: TextElement) -> QPlainTextEdit:
        editor = QPlainTextEdit(element.text)
        editor.setTabChangesFocus(True)  # Tab goes to the next control; no tabulation in a menu
        editor.setFixedHeight(76)
        editor.textChanged.connect(
            lambda: self._push_element("text", _typed_text(editor), tr("Modifier le texte"))
        )

        def refresh_text() -> None:
            if _typed_text(editor) != self._read("text"):
                _quiet(editor, editor.setPlainText, self._read("text"))

        self._refreshers.append(refresh_text)
        self._primary_field = editor
        form.addRow(tr("Contenu"), editor)
        return editor

    def _add_video_name(self, form: QFormLayout, typed: SignalInstance) -> None:
        """The video whose name the text or the label shows, if any. ``typed``: the signal of its
        field when something is written in it, which lets the video go.
        """
        assert self._doc is not None
        doc = self._doc
        combo = ValueCombo()
        combo.setObjectName("videoName")
        combo.setToolTip(
            tr(
                "Le texte suit le nom de la vidéo quand elle est renommée, à la main ou d'après "
                "une liste de noms. Écrire un autre texte détache la vidéo."
            )
        )

        def fill() -> None:
            current = self._read("name_title_id")
            options: list[tuple[Any, str]] = [(None, tr("(aucune — texte libre)"))]
            options += [(title.id, title.name) for title in doc.project.titles]
            if current is not None and all(value != current for value, _ in options):
                options.append((current, tr("(titre introuvable)")))
            combo.set_options(options)
            combo.select_value(current)

        def choose(index: int) -> None:
            title_id = combo.value_at(index)
            if self._menu_id is None or title_id == self._read("name_title_id"):
                return
            if title_id is None or doc.project.get_title(title_id) is not None:
                # Not through ``_push``: the field of the text must take the name of the video.
                ops.show_name_of(doc, self._menu_id, self._ids[0], title_id)

        fill()
        self._refreshers.append(fill)
        combo.activated.connect(choose)
        typed.connect(lambda *_args: fill())  # the panel ignores its own changes
        self._add_named_above(form, tr("Nom de la vidéo"), combo)

    def _build_text_style(self) -> None:
        form = self._section(tr("Police"), "font", "style")
        self._add_font_controls(form, "font")
        self._add_color(form, tr("Couleur"), "color")
        self._add_combo(
            form,
            tr("Alignement"),
            "align",
            [
                (TextAlign.LEFT, tr("Gauche")),
                (TextAlign.CENTER, tr("Centré")),
                (TextAlign.RIGHT, tr("Droite")),
            ],
        )
        self._build_outline(tr("Contour"))
        self._build_shadow(tr("Ombre"))

    def _build_outline(self, title: str, prefix: str = "") -> None:
        """The outline around the letters of a text, or of the label of a button (``prefix``)."""
        form = self._section(title, "outline", "style")
        self._add_color(form, tr("Contour"), f"{prefix}outline_color")
        width = f"{prefix}outline_width"
        self._add_spin(form, tr("Épaisseur du contour"), width, 0, OUTLINE_OFFERED)

    def _add_image_content(self, form: QFormLayout) -> None:
        self._add_path(form, tr("Fichier"), "path", tr(IMAGE_FILTER))
        self._add_combo(form, tr("Ajustement"), "fit", fit_options())

    def _build_image_style(self) -> None:
        form = self._section(tr("Opacité"), "opacity", "style")
        self._add_spin(form, tr("Opacité"), "opacity", 0, 100, suffix=tr(" %"))

    def _add_shape_content(self, form: QFormLayout) -> tuple[ValueCombo, QSpinBox]:
        """The type of a shape, and the angle that it is turned by."""
        kind = self._add_combo(
            form,
            tr("Type"),
            "shape",
            [(shape, tr(label)) for shape, label in ops.SHAPE_LABELS.items()],
        )
        turn = self._add_angle(form, tr("Rotation"), "rotation")
        return kind, turn

    def _build_shape_style(self, kind: ValueCombo) -> None:
        form = self._section(tr("Remplissage et contour"), "fill", "style")
        self._add_color(form, tr("Remplissage"), "fill")
        self._add_color(form, tr("Contour"), "stroke_color")
        self._add_spin(form, tr("Épaisseur"), "stroke_width", 0, 100)
        radius = self._add_spin(form, tr("Rayon des coins"), "corner_radius", 0, 500)

        def follow_kind() -> None:  # only a rectangle and a speech bubble have corners to round
            radius.setEnabled(self._read("shape") in ROUNDED)

        kind.activated.connect(lambda _index: follow_kind())
        self._refreshers.append(follow_kind)
        follow_kind()

        gradient = self._section(tr("Dégradé"), "gradient", "style")
        (switch,) = self._add_checks(gradient, ((tr("Dégradé"), "gradient"),), across=True)
        self._wait_for(
            switch,
            "gradient",
            [
                self._add_color(gradient, tr("Couleur de fin"), "gradient_color"),
                self._add_angle(gradient, tr("Angle du dégradé"), "gradient_angle"),
            ],
        )
        self._build_shadow(tr("Ombre"))

    def _build_shadow(self, title: str, prefix: str = "") -> None:
        """The shadow under a text, under a shape or under the label of a button (``prefix``):
        the same rows for all.
        """
        form = self._section(title, "shadow", "style")
        switch_path = f"{prefix}shadow"
        (switch,) = self._add_checks(form, ((tr("Ombre"), switch_path),), across=True)
        self._wait_for(
            switch,
            switch_path,
            [
                self._add_color(form, tr("Couleur de l'ombre"), f"{prefix}shadow_color"),
                self._add_spin(
                    form,
                    tr("Décalage horizontal"),
                    f"{prefix}shadow_dx",
                    -SHADOW_OFFSET_OFFERED,
                    SHADOW_OFFSET_OFFERED,
                ),
                self._add_spin(
                    form,
                    tr("Décalage vertical"),
                    f"{prefix}shadow_dy",
                    -SHADOW_OFFSET_OFFERED,
                    SHADOW_OFFSET_OFFERED,
                ),
                self._add_spin(form, tr("Flou"), f"{prefix}shadow_blur", 0, BLUR_OFFERED),
            ],
        )

    def _build_button(self, button: Button, menu: Menu) -> None:
        self._build_actions(button)
        # A pop-up menu shows no picture of a video: the section is only there for a button that
        # has one set already (pasted, or set in the candidate of 2.2.0), to take it away.
        popup = self._owner() is not None
        if not popup or button.thumbnail_title_id is not None:
            self._build_thumbnail(button, popup=popup)
        self._build_button_style()
        self._build_button_navigation(button, menu)

    def _build_button_style(self) -> None:
        font = self._section(tr("Police"), "font", "style")
        self._add_font_controls(font, "font")
        self._build_outline(tr("Contour du texte"), _LABEL_EFFECTS)
        self._build_shadow(tr("Ombre du texte"), _LABEL_EFFECTS)

        # -- the three visual states of a Blu-ray button
        states = QTabWidget()
        states.setObjectName("buttonStates")
        for state in ButtonState:
            page = QWidget()
            sub = QFormLayout(page)
            sub.setContentsMargins(0, 10, 0, 0)
            sub.setHorizontalSpacing(0)  # each name holds it: see _NAME_GAP
            sub.setVerticalSpacing(8)
            sub.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
            sub.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
            base = f"style.{state.value}"
            self._add_color(sub, tr("Fond"), f"{base}.fill")
            self._add_color(sub, tr("Bordure"), f"{base}.border_color")
            self._add_spin(sub, tr("Épaisseur"), f"{base}.border_width", 0, 50)
            self._add_color(sub, tr("Texte"), f"{base}.text_color")
            add_state_row(self, sub, state)
            states.addTab(page, tr(_STATE_LABELS[state]))
        look = self._section(tr("Apparence (3 états)"), "appearance", "style")
        kind = self._add_combo(
            look,
            tr("Forme"),
            "style.shape",
            [(shape, tr(label)) for shape, label in ops.SHAPE_LABELS.items()],
        )
        add_shared_rows(self, look)
        look.addRow(states)
        radius = self._add_spin(look, tr("Rayon des coins"), "style.corner_radius", 0, 200)

        def follow_shape() -> None:  # only a rectangle and a speech bubble have corners to round
            radius.setEnabled(self._read("style.shape") in ROUNDED)

        kind.activated.connect(lambda _index: follow_shape())
        self._refreshers.append(follow_shape)
        follow_shape()

    def _build_button_navigation(self, button: Button, menu: Menu) -> None:
        """The neighbors of the button, for the arrows of the remote control."""
        form = self._section(tr("Navigation"), "navigation", "navigation")
        for direction in Direction:
            self._add_navigation_combo(form, direction)
        form.addRow(self._auto_navigation_button())
        is_default = QCheckBox(tr("Sélectionné à l'ouverture du menu"))
        default = menu.default_button()
        is_default.setChecked(default is not None and default.id == button.id)
        is_default.toggled.connect(lambda checked: self._toggle_default(checked, button.id))
        self._refreshers.append(
            lambda: _quiet(
                is_default,
                is_default.setChecked,
                (m := self._menu()) is not None
                and (d := m.default_button()) is not None
                and d.id == button.id,
            )
        )
        form.addRow(is_default)

    def _build_actions(self, button: Button) -> None:
        assert self._doc is not None
        doc = self._doc
        form = self._section(tr("Actions à la validation"), "actions")
        editor = ActionsEditor()
        editor.set_data(button.actions, doc.project, self._owner())
        editor.changed.connect(self._push_actions)
        self._refreshers.append(
            lambda: editor.set_data(self._read("actions"), doc.project, self._owner())
        )
        form.addRow(editor)

    def _build_thumbnail(self, button: Button, *, popup: bool = False) -> None:
        """The picture of a video on the button. In a pop-up menu (``popup``), which shows none,
        only the title that was chosen, to set it back to none, and why.
        """
        assert self._doc is not None
        doc = self._doc
        form = self._section(tr("Vignette vidéo"), "thumbnail")
        if popup:
            note = tr(
                "Un menu pop-up ne montre pas l'image d'une vidéo : le signe de lecture est gravé "
                "à sa place. Choisissez « (aucune — texte seul) » pour retirer la vignette."
            )
        else:
            note = tr(
                "Le bouton montre l'image de la vidéo à cet instant ; elle est gravée dans le "
                "fond du menu à la compilation du disque. Expérimental : jamais essayé sur une "
                "platine. Une vidéo introuvable ou illisible laisse le signe de lecture à sa place."
            )
        self._sections[-1].setToolTip(note)
        title_combo = ValueCombo()
        title_combo.setToolTip(note)

        def fill_titles() -> None:
            options: list[tuple[Any, str]] = [(None, tr("(aucune — texte seul)"))]
            options += [(t.id, t.name) for t in doc.project.titles]
            current = self._read("thumbnail_title_id")
            if current is not None and all(v != current for v, _ in options):
                options.append((current, tr("(titre introuvable)")))
            title_combo.set_options(options)
            title_combo.select_value(current)

        fill_titles()
        self._refreshers.append(fill_titles)
        self._add_named_above(form, tr("Titre source"), title_combo)

        def set_title(index: int) -> None:
            self._push_element(
                "thumbnail_title_id", title_combo.value_at(index), tr("Vignette"), mergeable=False
            )

        if popup:
            title_combo.activated.connect(set_title)
            said = QLabel(note)  # in sight, not only as a tip: nothing else says it
            said.setWordWrap(True)
            said.setProperty("role", "subtle")
            form.addRow(said)
            return
        moment = _ValueEdit(format_timecode(button.thumbnail_time_ms))
        moment.setPlaceholderText(tr("HH:MM:SS.mmm"))
        moment.setToolTip(note)

        def apply_moment(value: int) -> None:
            self._push_element(
                "thumbnail_time_ms", value, tr("Instant de la vignette"), mergeable=False
            )
            show_moment()

        def show_moment() -> None:
            moment.show_value(format_timecode(self._read("thumbnail_time_ms")))

        step = self._element_step("thumbnail_time_ms", tr("Instant de la vignette"), parse_timecode)
        self._bind_entry(moment, step, show_moment)
        self._refreshers.append(show_moment)

        choose = QPushButton(tr("Choisir sur l'image…"))

        def thumbnail_title() -> Title | None:
            return doc.project.get_title(self._read("thumbnail_title_id"))

        def refresh_choose() -> None:
            title = thumbnail_title()
            reason: str | None = None
            if title is None:
                reason = tr("Choisissez d'abord le titre source de la vignette.")
            elif (why := availability(title)) is not None:
                reason = unavailable_text(why)
            # An instant of no video is nothing to type; but a field that has the keyboard keeps
            # it until it leaves: disabled, it would pass it on and write what was typed, over an
            # Undo.
            moment.setEnabled(title is not None or moment.hasFocus())
            choose.setEnabled(reason is None)
            choose.setToolTip(
                reason or tr("Ouvre l'image de la vidéo pour choisir l'instant de la vignette.")
            )

        def choose_on_picture() -> None:
            title = thumbnail_title()
            if title is None:
                return
            current = self._read("thumbnail_time_ms")
            dialog = FramePickerDialog(title, current, self.window())
            try:
                accepted = dialog.exec() == FramePickerDialog.DialogCode.Accepted
                if accepted and dialog.time_ms != current:
                    apply_moment(dialog.time_ms)
            finally:
                dialog.deleteLater()

        def choose_title(index: int) -> None:
            set_title(index)
            refresh_choose()  # the panel does not refresh itself for its own change
            for read in self._label_readers:
                read()

        def left() -> None:
            if self._element() is not None:  # gone, by an undo under way: nothing to show
                refresh_choose()

        title_combo.activated.connect(choose_title)
        choose.clicked.connect(lambda _checked=False: choose_on_picture())
        moment.left.connect(left)
        refresh_choose()
        self._refreshers.append(refresh_choose)
        form.addRow(tr("Instant"), moment)
        # on a line of its own: beside the field it would leave it narrower than its timecode
        # at the narrowest width of the panel (the field is 43 px wide in English, 60 in French)
        form.addRow(choose)
        self._build_label_rows(form)

    def _add_navigation_combo(self, form: QFormLayout, direction: Direction) -> None:
        path = f"navigation.{direction.value}"
        label = tr(_DIRECTION_LABELS[direction])
        combo = ValueCombo()

        def populate() -> None:
            menu = self._menu()
            if menu is None or not self._ids:
                return
            current = self._read(path)
            options: list[tuple[Any, str]] = [(None, tr("(aucun)"))]
            for number, other in enumerate(menu.buttons(), 1):
                if other.id != self._ids[0]:
                    options.append((other.id, f"{number}. {other.label}"))
            if current is not None and all(value != current for value, _ in options):
                options.append((current, tr("(bouton introuvable)")))
            combo.set_options(options)
            combo.select_value(current)

        populate()
        combo.activated.connect(
            lambda i: self._push_element(
                path,
                combo.value_at(i),
                tr("Navigation {direction}").format(direction=label.lower()),
                mergeable=False,
            )
        )
        self._refreshers.append(populate)
        form.addRow(label, combo)

    def _auto_navigation_button(self) -> QPushButton:
        button = QPushButton(tr("Calculer la navigation du menu"))
        button.setToolTip(tr("Recalcule les voisins de tous les boutons d'après leur position"))
        button.clicked.connect(lambda _checked=False: self._auto_navigation())
        return button

    def _auto_navigation(self) -> None:
        if self._doc is None or self._menu_id is None:
            return
        self._pushing = True
        try:
            ops.apply_auto_navigation(self._doc, self._menu_id)
        finally:
            self._pushing = False
        self.refresh()

    def _toggle_default(self, checked: bool, button_id: str) -> None:
        self._set_default_button(button_id if checked else None)

    def _set_default_button(self, button_id: str | None) -> None:
        if self._doc is None or self._menu_id is None:
            return
        self._pushing = True
        try:
            ops.set_default_button(self._doc, self._menu_id, button_id)
        finally:
            self._pushing = False
        self.refresh()
