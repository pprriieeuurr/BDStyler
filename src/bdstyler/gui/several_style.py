"""The Style tab of several elements selected: the fields of the kinds among them, each given to
every one of them that has it.

The sections are those of the form of one element (:mod:`.properties_panel`), in the same order and
under the same names; where rows do not concern all the elements selected, they say which. A field
whose elements differ says "(plusieurs)", and writes nothing until it is changed. A change is one
undo step (:class:`~.commands.SetElementsFieldCommand`).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Sequence
from functools import partial
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QRectF, QSignalBlocker, Qt, QTimer, Signal
from PySide6.QtGui import (
    QFocusEvent,
    QFontInfo,
    QHideEvent,
    QKeyEvent,
    QPainter,
    QPaintEvent,
    QPalette,
)
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QStyle,
    QStyleOptionComboBox,
    QStylePainter,
    QTabWidget,
    QToolButton,
    QWidget,
)
from shiboken6 import isValid

from bdstyler.i18n import tr, trn
from bdstyler.models import (
    Button,
    ButtonState,
    ImageElement,
    MenuElement,
    ShapeElement,
    TextAlign,
    TextElement,
)
from bdstyler.models.base import BLUR_OFFERED, OUTLINE_OFFERED, SHADOW_OFFSET_OFFERED
from bdstyler.models.shapes import ROUNDED

from . import operations as ops
from .button_picture_rows import add_shared_rows, add_state_row
from .commands import SetElementsFieldCommand
from .document import get_by_path
from .properties_panel import (
    _LABEL_EFFECTS,
    _STATE_LABELS,
    ColorButton,
    ValueCombo,
    _FamilyCombo,
    _file_of,
    _hold_its_texts,
    _quiet,
    _ValueEdit,
)
from .qt_utils import to_qcolor
from .start_folders import PICTURES

if TYPE_CHECKING:
    from .document import _UndoStack
    from .properties_panel import PropertiesPanel

#: The kinds of elements that have each group of rows.
_ANY = (TextElement, ImageElement, ShapeElement, Button)
_WITH_FONT = (TextElement, Button)
_TEXTS = (TextElement,)
_BUTTONS = (Button,)
_SHAPES = (ShapeElement,)
_OUTLINED = (TextElement, Button)
_SHADOWED = (TextElement, ShapeElement, Button)
_IMAGES = (ImageElement,)
#: The settings of the outline and of the shadow, which a button keeps under other names.
_EFFECTS = frozenset(
    {
        "outline_color",
        "outline_width",
        "shadow",
        "shadow_color",
        "shadow_dx",
        "shadow_dy",
        "shadow_blur",
    }
)

_Kinds = tuple[type, ...]


def _path_of(element: MenuElement, path: str) -> str:
    """Where ``element`` keeps what the row of ``path`` shows."""
    if isinstance(element, Button) and path in _EFFECTS:
        return f"{_LABEL_EFFECTS}{path}"
    return path


def _value(element: MenuElement, path: str) -> Any:
    return get_by_path(element, _path_of(element, path))


def _several_text() -> str:
    """What a field shows when the elements differ."""
    return tr("(plusieurs)")


def _kinds_of(elements: Sequence[MenuElement]) -> str:
    """How many texts, pictures, shapes and buttons ``elements`` holds."""
    texts = sum(isinstance(element, TextElement) for element in elements)
    images = sum(isinstance(element, ImageElement) for element in elements)
    shapes = sum(isinstance(element, ShapeElement) for element in elements)
    buttons = sum(isinstance(element, Button) for element in elements)
    named = (
        (texts, trn("{count} texte", "{count} textes", texts)),
        (images, trn("{count} image", "{count} images", images)),
        (shapes, trn("{count} forme", "{count} formes", shapes)),
        (buttons, trn("{count} bouton", "{count} boutons", buttons)),
    )
    return ", ".join(text.format(count=count) for count, text in named if count)


def _muted(text: str) -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    label.setProperty("role", "muted")
    return label


# --------------------------------------------------------------------------- #
# Fields that may show several values
# --------------------------------------------------------------------------- #
class _SeveralSpin(QSpinBox):
    """A number of the elements selected, blank with "(plusieurs)" when they differ. A number typed
    is given to all of them; the arrows, when they differ, add to or take from each one's own. A
    number is taken once entered, as one step (keyboard tracking off). One typed and not entered
    yet is forgotten by an undo or a redo that leaves steps to redo, which writing it would drop,
    and when its row is greyed.
    """

    #: The arrows, while the values differ: how many steps, up (positive) or down.
    stepped = Signal(int)

    _several = False  # whether the values differ, also asked by Qt before __init__ is over

    def __init__(self, low: int, high: int, suffix: str, label: str, stack: _UndoStack) -> None:
        super().__init__()
        self._offered = (low, high)
        self._suffix = suffix
        self._label = label  # that of its row
        self._stack = stack
        self._shown: tuple[int, ...] | None = None  # the values as last given
        self.setKeyboardTracking(False)
        self.setRange(low, high)
        stack.indexChanged.connect(self._on_history_moved)

    def _on_history_moved(self, _index: int) -> None:
        if self._stack.redo_remains:  # an undo or a redo, not a new step
            self.drop_typed()

    def show_values(self, values: Sequence[int]) -> None:
        """Shows the values of the elements. A number being typed is left there while they have
        not changed.
        """
        shown = tuple(sorted(values))  # they come in the order of the menu, which may change
        if shown == self._shown and self.hasFocus() and self._typing():
            return
        self._shown = shown
        self._several = len(set(shown)) > 1
        value = Counter(shown).most_common(1)[0][0]  # the field holds it, shown or not
        low, high = self._offered
        admitted = (min(low, value), max(high, value))
        with QSignalBlocker(self):
            if (self.minimum(), self.maximum()) != admitted:
                self.setRange(*admitted)
            self.setSuffix("" if self._several else self._suffix)
            self.lineEdit().setPlaceholderText(_several_text() if self._several else "")
            self.setValue(value)
        # A screen reader also reads the number that the field holds, which is not that of all of
        # them: the name says that they differ, and the tooltip is then the description.
        self.setAccessibleName(f"{self._label} {_several_text()}" if self._several else "")
        self.setToolTip(
            tr(
                "Les valeurs diffèrent : un nombre saisi est donné à tous, les flèches augmentent "
                "ou diminuent chacune."
            )
            if self._several
            else ""
        )

    def stepped_value(self, value: int, steps: int) -> int:
        """``value`` after ``steps`` of the arrows, as this field steps: wrapping round, or
        stopping at the ends of the range offered (a value beyond one never moves against the
        arrow).
        """
        low, high = self._offered
        moved = value + steps * self.singleStep()
        if self.wrapping():
            return low + (moved - low) % (high - low + 1)
        return max(min(low, value), min(moved, max(high, value)))

    def typed_number(self) -> int | None:
        """The number typed and not entered yet; ``None`` when there is none."""
        if not self._typing() or not self.hasAcceptableInput():
            return None
        return self.valueFromText(self.lineEdit().text())

    def drop_typed(self) -> None:
        """Forgets what is typed and not entered yet: the field shows its value again."""
        if self._typing():
            with QSignalBlocker(self):
                self.setValue(self.value())  # Qt would else enter it when the field is left

    def _typing(self) -> bool:
        """Whether the field holds something else than the text of its value. Not
        ``QLineEdit.isModified``: Qt clears it when it puts the suffix back after the whole text
        was typed over.
        """
        return self.lineEdit().text() != self.textFromValue(self.value()) + self.suffix()

    def enter_in_place(self) -> None:
        """Writes the number typed without leaving the field, as
        :func:`~.pending_entry.enter_typed_field` asks.
        """
        typed, before = self.typed_number(), self.value()
        if typed is not None:
            self.interpretText()
            self._entered(typed, before)

    def _entered(self, typed: int | None, before: int) -> None:
        """Gives the number entered to all, also when Qt takes it for unchanged: the field of
        values that differ holds one of them.
        """
        if typed is not None and typed == before:
            self.valueChanged.emit(typed)

    def textFromValue(self, value: int) -> str:
        return "" if self._several else super().textFromValue(value)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        enters = event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
        typed, before = self.typed_number() if enters else None, self.value()
        super().keyPressEvent(event)
        self._entered(typed, before)

    def focusOutEvent(self, event: QFocusEvent) -> None:
        typed, before = self.typed_number(), self.value()
        super().focusOutEvent(event)
        self._entered(typed, before)

    def hideEvent(self, event: QHideEvent) -> None:
        # Another tab, the pane switched off or the File view hide the field before they take the
        # focus from it, and Qt then reads what is typed (QAbstractSpinBox): it says nothing of a
        # number that it takes for unchanged.
        typed, before = self.typed_number(), self.value()
        super().hideEvent(event)
        self._entered(typed, before)

    def stepBy(self, steps: int) -> None:
        typed = self.typed_number() if self._several else None
        if self._several and typed is None:
            self.stepped.emit(steps)  # each element from its own value
            return
        before = self.value()
        super().stepBy(steps)
        if self.value() == before:
            self._entered(typed, before)  # a step that ends where the field already was

    def stepEnabled(self) -> QAbstractSpinBox.StepEnabledFlag:
        # Qt looks at the number that the field holds, which is not shown when they differ, and
        # not yet entered when one is typed: an arrow would be refused at an end of the range.
        if self._several or self._typing():
            step = QAbstractSpinBox.StepEnabledFlag
            return step.StepUpEnabled | step.StepDownEnabled
        return super().stepEnabled()


class _SeveralCheck(QCheckBox):
    """A switch of the elements selected, half checked when they differ: a click then checks it."""

    def nextCheckState(self) -> None:
        # on or off, never back to half: a click says what they all become
        off = self.checkState() == Qt.CheckState.Checked
        self.setCheckState(Qt.CheckState.Unchecked if off else Qt.CheckState.Checked)

    def show_values(self, values: Sequence[bool]) -> None:
        if len(set(values)) > 1:
            state = Qt.CheckState.PartiallyChecked
        else:
            state = Qt.CheckState.Checked if values[0] else Qt.CheckState.Unchecked
        with QSignalBlocker(self):
            self.setCheckState(state)
            self.setTristate(state == Qt.CheckState.PartiallyChecked)


class _SeveralCombo(ValueCombo):
    """A list of the elements selected: no entry, and "(plusieurs)", when they differ."""

    def paintEvent(self, event: QPaintEvent) -> None:
        if self.currentIndex() >= 0:
            super().paintEvent(event)
            return
        # QComboBox shows the placeholder, ValueCombo does not; dimmed, as in the other fields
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
        painter.setPen(self.palette().color(QPalette.ColorRole.PlaceholderText))
        painter.drawText(room, Qt.AlignmentFlag.AlignVCenter, self.placeholderText())

    def show_values(self, values: Sequence[Any]) -> None:
        several = any(value != values[0] for value in values)
        with QSignalBlocker(self):
            if several or not self.select_value(values[0]):
                self.setCurrentIndex(-1)
        self.setAccessibleDescription(_several_text() if several else "")


class _SeveralFamilyCombo(_FamilyCombo):
    """The list of the font families: empty, with "(plusieurs)", when they differ."""

    _families: tuple[str, ...] = ()  # those of the elements, as last shown when they differ

    def show_family(self, family: str) -> None:
        if not isValid(self._line):
            return  # gone before the list itself, when a window is destroyed
        self._line.setPlaceholderText("")
        self.setAccessibleDescription("")
        super().show_family(family)
        if self.currentIndex() < 0 and self.typed_entry() is None:
            # Shown empty before: Qt takes the family given for the one that it still holds, and
            # leaves the line empty.
            shown = QFontInfo(self.currentFont()).family()
            _quiet(self, self.setCurrentIndex, self.findText(shown, Qt.MatchFlag.MatchFixedString))
            self.mark_shown(family)

    def show_several(self, families: Sequence[str]) -> None:
        """Shows no family, as they differ. A name being typed is left there while the families
        of the elements have not changed, as :meth:`show_family` does for one.
        """
        if not isValid(self._line):
            return  # as above
        shown = tuple(sorted(families))  # they come in the order of the menu, which may change
        unchanged, self._families = shown == self._families, shown
        if unchanged and not self._family and self.hasFocus() and self._typed_name() is not None:
            return
        with QSignalBlocker(self):
            self.setCurrentIndex(-1)
            self._line.clear()
        self._line.setPlaceholderText(_several_text())
        self.setAccessibleDescription(_several_text())
        self.mark_shown("")


class _SeveralColorButton(ColorButton):
    """A color of the elements selected: "(plusieurs)" and their colors side by side when they
    differ. The picker then starts from the commonest, and the color picked is given to all.
    """

    _several: tuple[str, ...] = ()  # the colors, when they differ

    def show_values(self, colors: Sequence[str]) -> None:
        distinct = tuple(dict.fromkeys(colors))
        self._several = distinct if len(distinct) > 1 else ()
        self._color = Counter(colors).most_common(1)[0][0]
        self._update_look()

    def set_color(self, color: str, *, notify: bool = False) -> None:
        if notify and self._several:  # also when picked unchanged: it is new to the others
            self._several = ()
            self._color = color
            self._update_look()
            self.colorChanged.emit(color)
        else:
            super().set_color(color, notify=notify)

    def shown_code(self) -> str:
        return _several_text() if self._several else super().shown_code()

    def _update_look(self) -> None:
        if not self._several:
            super()._update_look()
            return
        self.setText(_several_text())
        self.setAccessibleName(_several_text())
        self.update()

    def _fill_swatch(self, painter: QPainter, swatch: QRectF) -> None:
        if not self._several:
            super()._fill_swatch(painter, swatch)
            return
        colors = self._several[:3]
        width = swatch.width() / len(colors)
        for index, color in enumerate(colors):
            band = QRectF(swatch.left() + index * width, swatch.top(), width, swatch.height())
            painter.fillRect(band, to_qcolor(color))


# --------------------------------------------------------------------------- #
# The tab
# --------------------------------------------------------------------------- #
class SeveralStyle:
    """Builds the Style tab of the elements selected into ``panel``: see the module.

    Its builders of rows are named as those of the panel, which the rows of the pictures of a
    button are made with (:mod:`.button_picture_rows`).
    """

    def __init__(self, panel: PropertiesPanel) -> None:
        doc, menu = panel._doc, panel._menu()
        assert doc is not None and menu is not None
        self._panel = panel
        self._doc = doc
        self._menu_id = menu.id
        self._wanted = frozenset(panel._ids)
        #: The kinds of the elements that the rows being built set.
        self._kinds: _Kinds = _ANY

    def build(self) -> None:
        panel = self._panel
        present = self._targets(_ANY)
        if not present:
            return
        header = _muted(
            tr(
                "{count} éléments sélectionnés. Chaque réglage est appliqué à tous ceux qui le "
                "possèdent."
            ).format(count=len(present))
        )
        header.setContentsMargins(16, 16, 16, 8)
        panel._layout.addWidget(header)
        panel._style_header = header
        first = len(panel._refreshers)
        # In the order of the form of one element: the shadow of the label of a button comes
        # before its look, that of a shape after its gradient.
        shapes = bool(self._targets(_SHAPES))
        for kinds, add_sections in (
            (_WITH_FONT, self._build_font),
            (_OUTLINED, self._build_outline),
            (() if shapes else _SHADOWED, self._build_shadow),
            (_BUTTONS, self._build_appearance),
            (_SHAPES, self._build_shape),
            (_SHADOWED if shapes else (), self._build_shadow),
            (_IMAGES, self._build_opacity),
        ):
            if self._targets(kinds):
                add_sections()
        panel._layout.addStretch(1)
        # Read once every row is complete (some are given their placeholder after they are made).
        for read in panel._refreshers[first:]:
            read()

    # -- the sections, as PropertiesPanel builds them for one element --------------
    def _build_font(self) -> None:
        form = self._section(tr("Police"), "font", _WITH_FONT)
        self._add_font_controls(form, "font")
        if self._targets(_TEXTS):
            if self._targets(_BUTTONS):
                self._say_which(form, _TEXTS)  # the color and the alignment are the texts'
            self._kinds = _TEXTS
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

    def _build_appearance(self) -> None:
        look = self._section(tr("Apparence (3 états)"), "appearance", _BUTTONS)
        states = QTabWidget()
        states.setObjectName("buttonStates")
        for state in ButtonState:
            page = QWidget()
            sub = QFormLayout(page)
            sub.setContentsMargins(0, 10, 0, 0)
            sub.setHorizontalSpacing(0)  # each name holds it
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
        self._add_combo(
            look,
            tr("Forme"),
            "style.shape",
            [(shape, tr(label)) for shape, label in ops.SHAPE_LABELS.items()],
        )
        add_shared_rows(self, look)
        look.addRow(states)
        radius = self._add_spin(look, tr("Rayon des coins"), "style.corner_radius", 0, 200)
        self._enable_while([radius], "style.shape", ROUNDED.__contains__)

    def _build_outline(self) -> None:
        buttons_alone = len(self._targets(_BUTTONS)) == len(self._targets(_OUTLINED))
        title = tr("Contour du texte") if buttons_alone else tr("Contour")
        form = self._section(title, "outline", _OUTLINED)
        self._add_color(form, tr("Contour"), "outline_color")
        self._add_spin(form, tr("Épaisseur du contour"), "outline_width", 0, OUTLINE_OFFERED)

    def _build_shape(self) -> None:
        form = self._section(tr("Remplissage et contour"), "fill", _SHAPES)
        self._add_color(form, tr("Remplissage"), "fill")
        self._add_color(form, tr("Contour"), "stroke_color")
        self._add_spin(form, tr("Épaisseur"), "stroke_width", 0, 100)
        radius = self._add_spin(form, tr("Rayon des coins"), "corner_radius", 0, 500)
        self._enable_while([radius], "shape", ROUNDED.__contains__)

        gradient = self._section(tr("Dégradé"), "gradient", _SHAPES)
        self._add_checks(gradient, ((tr("Dégradé"), "gradient"),), across=True)
        fields = [
            self._add_color(gradient, tr("Couleur de fin"), "gradient_color"),
            self._add_angle(gradient, tr("Angle du dégradé"), "gradient_angle"),
        ]
        self._enable_while(fields, "gradient", bool)

    def _build_shadow(self) -> None:
        buttons_alone = len(self._targets(_BUTTONS)) == len(self._targets(_SHADOWED))
        title = tr("Ombre du texte") if buttons_alone else tr("Ombre")
        form = self._section(title, "shadow", _SHADOWED)
        self._add_checks(form, ((tr("Ombre"), "shadow"),), across=True)
        fields = [
            self._add_color(form, tr("Couleur de l'ombre"), "shadow_color"),
            self._add_spin(
                form,
                tr("Décalage horizontal"),
                "shadow_dx",
                -SHADOW_OFFSET_OFFERED,
                SHADOW_OFFSET_OFFERED,
            ),
            self._add_spin(
                form,
                tr("Décalage vertical"),
                "shadow_dy",
                -SHADOW_OFFSET_OFFERED,
                SHADOW_OFFSET_OFFERED,
            ),
            self._add_spin(form, tr("Flou"), "shadow_blur", 0, BLUR_OFFERED),
        ]
        self._enable_while(fields, "shadow", bool)

    def _build_opacity(self) -> None:
        form = self._section(tr("Opacité"), "opacity", _IMAGES)
        self._add_spin(form, tr("Opacité"), "opacity", 0, 100, suffix=tr(" %"))

    def _section(self, title: str, key: str, kinds: _Kinds) -> QFormLayout:
        """A section whose rows set the elements of ``kinds``, which it says when the others are
        left alone.
        """
        form = self._panel._section(title, key, "style")
        self._kinds = kinds
        if len(self._targets(kinds)) < len(self._targets(_ANY)):
            self._say_which(form, kinds)
        return form

    def _say_which(self, form: QFormLayout, kinds: _Kinds) -> None:
        """A note: the rows under it are for the elements of ``kinds`` only."""
        form.addRow(
            _muted(tr("Appliqué à : {kinds}").format(kinds=_kinds_of(self._targets(kinds))))
        )

    # -- reading and writing ------------------------------------------------------
    def _targets(self, kinds: _Kinds) -> list[MenuElement]:
        """The elements selected of these kinds, as the menu holds them now."""
        menu = self._doc.project.find_menu(self._menu_id)
        if menu is None:
            return []
        return [e for e in menu.elements if e.id in self._wanted and isinstance(e, kinds)]

    def _follow(self, path: str, show: Callable[[list[Any]], None]) -> Callable[[], None]:
        """Has ``show`` given the values at ``path`` of the elements that the rows set, each time
        that the form is read. Gives back what reads them.
        """
        kinds = self._kinds

        def read() -> None:
            values = [_value(element, path) for element in self._targets(kinds)]
            if values:
                show(values)

        self._panel._refreshers.append(read)
        return read

    def _command(
        self,
        kinds: _Kinds,
        path: str,
        label: str,
        value_of: Callable[[MenuElement], Any],
        *,
        mergeable: bool = False,
    ) -> SetElementsFieldCommand | None:
        targets = self._targets(kinds)
        if not targets:
            return None
        values = {element.id: value_of(element) for element in targets}
        paths = {element.id: _path_of(element, path) for element in targets}
        return SetElementsFieldCommand(
            self._doc, self._menu_id, path, values, label, mergeable=mergeable, paths=paths
        )

    def _write(
        self,
        kinds: _Kinds,
        path: str,
        label: str,
        value_of: Callable[[MenuElement], Any],
        *,
        mergeable: bool = False,
    ) -> None:
        command = self._command(kinds, path, label, value_of, mergeable=mergeable)
        if command is not None:
            self._panel._push(command)
            self._panel.refresh()

    def _give(
        self, kinds: _Kinds, path: str, label: str, value: Any, *, mergeable: bool = False
    ) -> None:
        """Gives ``value`` to the elements of ``kinds``."""
        self._write(kinds, path, label, lambda _element: value, mergeable=mergeable)

    def _step(
        self, path: str, label: str, parse: Callable[[str], Any]
    ) -> Callable[[str], SetElementsFieldCommand | None]:
        """Makes, from the text entered in a field, the step that gives its value to the elements
        that it sets (``PropertiesPanel._element_step``).
        """
        kinds = self._kinds

        def step(entry: str) -> SetElementsFieldCommand | None:
            try:
                value = parse(entry)
            except ValueError:
                return None
            return self._command(kinds, path, label, lambda _element: value)

        return step

    # -- the builders of rows -----------------------------------------------------
    def _add_spin(
        self,
        form: QFormLayout,
        label: str,
        path: str,
        low: int,
        high: int,
        suffix: str = " px",
    ) -> _SeveralSpin:
        kinds, panel = self._kinds, self._panel
        spin = _SeveralSpin(low, high, suffix, label, self._doc.undo_stack)

        def step(steps: int) -> None:
            def moved(element: MenuElement) -> int:
                return spin.stepped_value(_value(element, path), steps)

            self._write(kinds, path, label, moved, mergeable=True)

        entry_step = self._step(path, label, int)

        def leave() -> None:
            # A number typed and not entered when the form is taken down, as for a font name:
            # written once that change is over, and not if it would drop the steps to redo.
            number = spin.typed_number()
            if number is None or self._doc.undo_stack.redo_remains:
                return
            spin.drop_typed()  # written once: not by the focus that it loses
            write = partial(panel._write_left_entry, self._doc, entry_step, str(number))
            QTimer.singleShot(0, panel, write)

        spin.valueChanged.connect(
            lambda value: self._give(kinds, path, label, value, mergeable=True)
        )
        spin.stepped.connect(step)
        self._follow(path, spin.show_values)
        panel._entries.append(leave)
        form.addRow(label, spin)
        return spin

    def _add_angle(self, form: QFormLayout, label: str, path: str) -> _SeveralSpin:
        spin = self._add_spin(form, label, path, 0, 359, suffix="°")
        spin.setWrapping(True)
        return spin

    def _add_checks(
        self, form: QFormLayout, checks: Sequence[tuple[str, str]], *, across: bool = False
    ) -> None:
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(16)
        for label, path in checks:
            box = _SeveralCheck(label)
            box.clicked.connect(self._check(box, path, label))
            self._follow(path, box.show_values)
            row.addWidget(box)
        row.addStretch(1)
        if across:
            form.addRow(host)
        else:
            form.addRow("", host)

    def _check(self, box: QCheckBox, path: str, label: str) -> Callable[[], None]:
        kinds = self._kinds
        return lambda: self._give(kinds, path, label, box.checkState() == Qt.CheckState.Checked)

    def _enable_while(
        self, fields: Sequence[QWidget], path: str, turns_on: Callable[[Any], bool]
    ) -> None:
        """Keeps ``fields`` enabled while one of the elements has a value at ``path`` for which
        they change something that shows.
        """

        def follow(values: list[Any]) -> None:
            enabled = any(turns_on(value) for value in values)
            for field in fields:
                if not enabled and isinstance(field, _SeveralSpin):
                    field.drop_typed()  # it would be entered by the focus that it loses
                field.setEnabled(enabled)

        self._follow(path, follow)

    def _add_color(self, form: QFormLayout, label: str, path: str) -> ColorButton:
        kinds = self._kinds
        button = _SeveralColorButton(_value(self._targets(kinds)[0], path))
        button.colorChanged.connect(lambda color: self._give(kinds, path, label, color))
        self._follow(path, button.show_values)
        form.addRow(label, button)
        return button

    def _add_combo(
        self, form: QFormLayout, label: str, path: str, options: Sequence[tuple[Any, str]]
    ) -> ValueCombo:
        kinds = self._kinds
        combo = _SeveralCombo()
        combo.set_options(options)
        combo.setPlaceholderText(_several_text())
        combo.activated.connect(lambda index: self._give(kinds, path, label, combo.value_at(index)))
        self._follow(path, combo.show_values)
        _hold_its_texts(combo)
        form.addRow(label, combo)
        return combo

    def _add_font_controls(self, form: QFormLayout, base: str) -> None:
        kinds, panel = self._kinds, self._panel
        path = f"{base}.family"
        label = tr("Police")
        family = _SeveralFamilyCombo(get_by_path(self._targets(kinds)[0], path))
        family.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        family.setMinimumContentsLength(8)

        def choose(_index: int) -> None:
            chosen = family.currentFont().family()
            family.mark_shown(chosen)
            self._give(kinds, path, label, chosen)

        def show(values: list[Any]) -> None:
            if len(set(values)) > 1:
                family.show_several(values)
            else:
                family.show_family(values[0])

        family.activated.connect(choose)
        panel._bind_entry(family, self._step(path, label, str), self._follow(path, show))
        form.addRow(label, family)
        self._add_spin(form, tr("Taille"), f"{base}.size", 1, 600)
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
        panel = self._panel
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        edit = _ValueEdit("")
        edit.setAccessibleName(label)  # the name of the row goes to the box around it
        browse = QToolButton()
        browse.setText("…")
        browse.setToolTip(tr("Parcourir"))
        browse.setProperty("variant", "box")
        row.addWidget(edit, 1)
        row.addWidget(browse)
        usual: list[str] = []  # the placeholder of the row, given to it after this returns

        def show(values: list[Any]) -> None:
            if not usual:
                usual.append(edit.placeholderText())
            several = len(set(values)) > 1
            edit.setPlaceholderText(_several_text() if several else usual[0])
            edit.show_value("" if several else str(values[0] or ""))
            edit.setAccessibleDescription(_several_text() if several else "")

        read = self._follow(path, show)
        finished = panel._bind_entry(edit, self._step(path, label, _file_of), read)

        def choose() -> None:
            chosen = panel._choose_file_box(PICTURES, label, edit.text(), file_filter)
            if chosen:
                edit.setText(chosen)
                finished()

        def clear() -> None:
            edit.clear()
            edit.take_entry()
            edit.write("")  # also from the blank field of pictures that differ
            read()

        browse.clicked.connect(lambda _checked=False: choose())
        if clearable:
            remove = QToolButton()
            remove.setText("×")
            remove.setToolTip(tr("Retirer le fichier"))
            remove.setProperty("variant", "box")
            remove.clicked.connect(lambda _checked=False: clear())
            row.addWidget(remove)

        form.addRow(label, host)
        return edit
