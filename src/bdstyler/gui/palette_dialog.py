"""The "Color palette" dialog: the colors that the menus show, each one changed everywhere it is
used, and the colorings of the template that the project was made from.

The dialog works on a copy of the project; once accepted, the window makes its changes in one
step that can be undone (:func:`bdstyler.gui.operations.recolor`).
"""

from __future__ import annotations

import copy
from collections.abc import Callable

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QPixmap, QResizeEvent
from PySide6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from bdstyler.core.palette import (
    Change,
    PaletteColor,
    apply_changes,
    color_uses,
    palette_of,
    replace_colors,
    replaced_coloring,
    use_variant,
)
from bdstyler.core.templates import get_template
from bdstyler.i18n import join_list, tr, tr_noop
from bdstyler.models import Coloring, Menu, Project
from bdstyler.models.validation import popup_name

from .design import icons
from .design.accent import swatch_icon
from .design.dialog import ShellDialog
from .design.style_dialogs import add_footer_box, section_title, size_to_content
from .design.tokens import current
from .design.widgets import label, separator
from .menu_raster import render_menu_preview
from .qt_utils import to_qcolor
from .template_gallery import VARIANT_SIZE, Choice, VariantPicker, preview_icon

__all__ = ["PaletteDialog", "describe_color"]

#: The least size of the preview of a menu (16:9, as the menus).
_PREVIEW = QSize(480, 270)
#: Height of the line above the colors and above the preview, so that both start level.
_HEADING = 30
#: Width of the list of the colors at the most: its descriptions read well in that, and a window
#: made wider gives the rest to the preview.
_WIDEST_COLORS = 480
#: Width of the list of the menus at the most: the preview under it does not get wider for the
#: name of a pop-up menu, which has that of its title.
_WIDEST_NAME = 360
#: Side of the swatch of a color.
_SWATCH = 20
#: The property of a button of a color: that color.
_RGB = "rgb"
#: What a color paints, by the start of the kinds of fields of :mod:`bdstyler.core.palette`.
_PAINTED = (
    ("background", tr_noop("fond des menus")),
    ("text", tr_noop("textes")),
    ("shape", tr_noop("décors")),
    ("button.normal.fill", tr_noop("fond des boutons")),
    ("button.normal.border", tr_noop("bords des boutons")),
    ("button.normal.text", tr_noop("texte des boutons")),
    ("button.text.outline", tr_noop("contour du texte des boutons")),
    ("button.text.shadow", tr_noop("ombre du texte des boutons")),
    ("button.selected", tr_noop("bouton sélectionné")),
    ("button.activated", tr_noop("bouton activé")),
)


def describe_color(color: PaletteColor) -> str:
    """What a color of the palette paints: "Menu backgrounds; texts"."""
    painted = [
        tr(name)
        for start, name in _PAINTED
        if any(kind == start or kind.startswith(f"{start}.") for kind in color.kinds)
    ]
    text = join_list(painted)
    return text[:1].upper() + text[1:]


class _Preview(QLabel):
    """The picture of a menu: as wide as the room that is left and 16:9, drawn again (by
    :attr:`resized`) when that changes."""

    resized = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(_PREVIEW)
        policy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    # Not the size of the pixmap, which is drawn for the size of the label: the dialog would grow
    # with each drawing, and could not be made smaller again.
    def sizeHint(self) -> QSize:
        return _PREVIEW

    def minimumSizeHint(self) -> QSize:
        return _PREVIEW

    def heightForWidth(self, width: int) -> int:
        return width * _PREVIEW.height() // _PREVIEW.width()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.resized.emit()

    def picture_width(self) -> int:
        """The width of the largest 16:9 picture that fits."""
        return min(self.width(), self.height() * _PREVIEW.width() // _PREVIEW.height())


class PaletteDialog(ShellDialog):
    """The palette of ``project``, previewed on the menu ``menu_id`` (the main one by default);
    ``coloring``: how its colors follow the variants of its template, if known.
    """

    def __init__(
        self,
        project: Project,
        menu_id: str | None = None,
        *,
        coloring: Coloring | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Palette de couleurs"))
        self._original = copy.deepcopy(project)
        self._project = copy.deepcopy(project)
        self._original_coloring = coloring
        self._coloring = copy.deepcopy(coloring)
        self._refreshing = False
        self._preview_width = 0  # of the picture drawn last
        #: Asks for the color that takes the place of another one, ``None`` to keep it; ``None``:
        #: the color dialog (extension point of the tests).
        self.pick_color: Callable[[str], str | None] | None = None

        layout = self.body_layout
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(10)
        intro = label(tr("Changez une couleur : elle change partout où elle sert."), "muted")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        self.variants_label = QLabel()
        self.variants_label.setTextFormat(Qt.TextFormat.PlainText)
        self.variants = VariantPicker()
        self.variants.itemSelectionChanged.connect(self._variant_selected)
        variants_title = section_title(self.variants_label)
        rule = separator()
        layout.addWidget(variants_title)
        layout.addWidget(self.variants)
        layout.addWidget(rule)
        if coloring is None:
            for widget in (variants_title, self.variants_label, self.variants, rule):
                widget.hide()
        else:
            self.variants_label.setText(self._variants_title(coloring))

        body = QHBoxLayout()
        body.setSpacing(20)
        layout.addLayout(body, 1)
        self._rows = QWidget()
        rows_layout = QVBoxLayout(self._rows)
        rows_layout.setContentsMargins(0, 0, 4, 0)
        self._grid = QGridLayout()
        self._grid.setHorizontalSpacing(12)
        self._grid.setVerticalSpacing(6)
        self._grid.setColumnStretch(1, 1)
        rows_layout.addLayout(self._grid)
        # from the top; a stretch, not an alignment, which would clip the descriptions that wrap
        rows_layout.addStretch(1)
        #: The buttons of the colors, by color ("#RRGGBB").
        self.color_buttons: dict[str, QPushButton] = {}
        scroll = QScrollArea()
        scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # its colors are the stops
        scroll.setWidgetResizable(True)
        scroll.setWidget(self._rows)
        scroll.setMinimumWidth(360)
        scroll.setMaximumWidth(_WIDEST_COLORS)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        # the rows on the background of the dialog, not on that of a list
        scroll.viewport().setAutoFillBackground(False)
        self._rows.setAutoFillBackground(False)
        colors = QVBoxLayout()
        heading = section_title(tr("Couleurs"))
        heading.setFixedHeight(_HEADING)
        colors.addWidget(heading)
        colors.addWidget(scroll, 1)
        body.addLayout(colors, 1)

        self.menu_combo = QComboBox()
        # beside the title of the preview; Linux and macOS take the menu shown for the name
        self.menu_combo.setAccessibleName(tr("Menu"))
        self.menu_combo.setAccessibleDescription(tr("Menu"))
        self.menu_combo.setMaximumWidth(_WIDEST_NAME)
        for menu in self._project.menus:
            self.menu_combo.addItem(menu.name, menu.id)
        for title in self._project.titles:
            if title.popup is not None:
                self.menu_combo.addItem(popup_name(title), title.popup.id)
        shown = menu_id or getattr(self._project.main_menu(), "id", None)
        self.menu_combo.setCurrentIndex(max(0, self.menu_combo.findData(shown)))
        self.menu_combo.setVisible(self.menu_combo.count() > 1)
        self.menu_combo.currentIndexChanged.connect(self._menu_chosen)
        heading = QWidget()
        heading.setFixedHeight(_HEADING)
        heading_layout = QHBoxLayout(heading)
        heading_layout.setContentsMargins(0, 0, 0, 0)
        heading_layout.addWidget(section_title(tr("Aperçu")))
        heading_layout.addStretch(1)
        heading_layout.addWidget(self.menu_combo)
        frame = QFrame()
        frame.setObjectName("palettePreview")
        frame_layout = QVBoxLayout(frame)
        frame_layout.setContentsMargins(8, 8, 8, 8)
        self.preview = _Preview()
        self.preview.resized.connect(self._preview_resized)
        frame_layout.addWidget(self.preview)
        side = QVBoxLayout()
        side.addWidget(heading)
        side.addWidget(frame)
        side.addStretch(1)
        body.addLayout(side, 1)  # a wider window shows the menu larger

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.Reset
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.reset_button = buttons.button(QDialogButtonBox.StandardButton.Reset)
        self.reset_button.clicked.connect(self.reset)
        self.reset_button.setIcon(icons.themed_icon("undo", current()))
        self.reset_button.setProperty("variant", "secondary")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setProperty("variant", "secondary")
        buttons.button(QDialogButtonBox.StandardButton.Ok).setProperty("variant", "primary")
        add_footer_box(self, buttons)
        self._refresh()
        size_to_content(self)

    # ------------------------------------------------------------------ result
    def changes(self) -> list[Change]:
        """The fields of the project given another color, with their new color."""
        return [
            (before, after.color)
            for before, after in zip(
                color_uses(self._original), color_uses(self._project), strict=True
            )
            if before.color != after.color
        ]

    def coloring(self) -> Coloring | None:
        """How the colors follow the variants of the template, after the changes."""
        return self._coloring

    def is_changed(self) -> bool:
        return bool(self.changes()) or self._coloring != self._original_coloring

    # ------------------------------------------------------------------ changes
    def colors(self) -> list[str]:
        """The colors of the palette ("#RRGGBB"), as shown."""
        return list(self.color_buttons)

    def change_color(self, rgb: str) -> None:
        """Asks for the color that takes the place of ``rgb``, then replaces it everywhere."""
        new = self.pick_color(rgb) if self.pick_color is not None else self._ask_color(rgb)
        if new is None or new.upper() == rgb:
            return
        replacements = {rgb: new.upper()[:7]}
        apply_changes(self._project, replace_colors(self._project, replacements))
        if self._coloring is not None:
            self._coloring = replaced_coloring(self._coloring, replacements)
        self._refresh()

    def select_variant(self, key: str) -> None:
        """Gives the menus the colors of the variant ``key``."""
        assert self._coloring is not None
        changes, self._coloring = use_variant(self._project, self._coloring, key)
        apply_changes(self._project, changes)
        self._refresh()

    def reset(self) -> None:
        """Back to the colors that the project had when the dialog opened."""
        self._project = copy.deepcopy(self._original)
        self._coloring = copy.deepcopy(self._original_coloring)
        self._refresh()

    # Bound methods and self.sender(), no lambda: the dialog is freed as soon as it is closed.
    def _color_clicked(self) -> None:
        button = self.sender()
        if button is not None:
            self.change_color(str(button.property(_RGB)))

    def _menu_chosen(self, _index: int) -> None:
        self._refresh()

    def _variant_selected(self) -> None:
        if self._refreshing or not self.variants.selectedItems():
            return
        key = self.variants.current_variant()
        if key is not None:
            self.select_variant(key)

    def _ask_color(self, rgb: str) -> str | None:
        chosen = QColorDialog.getColor(to_qcolor(f"{rgb}FF"), self, tr("Choisir une couleur"))
        return chosen.name() if chosen.isValid() else None

    # ------------------------------------------------------------------ showing
    def _shown_menu(self) -> Menu | None:
        return self._project.find_menu(self.menu_combo.currentData())

    def _refresh(self) -> None:
        self._refreshing = True
        try:
            self._show_variants()
            self._show_colors()
            self._show_preview()
        finally:
            self._refreshing = False

    def _show_preview(self) -> None:
        menu = self._shown_menu()
        if menu is None:
            return
        ratio = self.devicePixelRatioF()
        popup = self._project.popup_owner(menu.id) is not None
        self._preview_width = self.preview.picture_width()
        width = round(self._preview_width * ratio)
        pixmap = QPixmap.fromImage(render_menu_preview(menu, width, popup=popup))
        pixmap.setDevicePixelRatio(ratio)
        self.preview.setPixmap(pixmap)

    def _preview_resized(self) -> None:
        if self.preview.picture_width() != self._preview_width:
            self._show_preview()

    def _show_variants(self) -> None:
        coloring = self._coloring
        if coloring is None:
            return
        template = get_template(coloring.template) if _known(coloring.template) else None
        names = {v.key: v.name for v in template.variants} if template is not None else {}
        ratio = self.devicePixelRatioF()
        menu_id = self.menu_combo.currentData()
        choices: list[Choice] = []
        for key in coloring.variants:
            sample = copy.deepcopy(self._project)
            changes, _coloring = use_variant(sample, coloring, key)
            apply_changes(sample, changes)
            icon = preview_icon(template, sample, ratio, VARIANT_SIZE, menu_id)
            choices.append((key, names.get(key, key), icon))
        current = next(
            (
                key
                for index, key in enumerate(coloring.variants)
                if all(slot.current == slot.colors[index] for slot in coloring.slots)
            ),
            None,
        )
        self.variants.show_choices(choices, current)

    def _variants_title(self, coloring: Coloring) -> str:
        if not _known(coloring.template):
            return tr("Coloris")
        name = get_template(coloring.template).name
        return tr("Coloris du modèle « {name} »").format(name=name)

    def _show_colors(self) -> None:
        while (item := self._grid.takeAt(0)) is not None:
            if (widget := item.widget()) is not None:
                widget.hide()  # deleted later only: its click may be what asked for this
                widget.deleteLater()
        self.color_buttons = {}
        for row, color in enumerate(palette_of(self._project)):
            button = QPushButton(color.rgb)
            button.setObjectName("paletteColor")
            button.setIcon(swatch_icon(color.rgb, _SWATCH))
            button.setIconSize(QSize(_SWATCH, _SWATCH))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setAutoDefault(False)
            description = describe_color(color)
            button.setAccessibleName(f"{description} ({color.rgb})")
            button.setToolTip(tr("Choisir une autre couleur"))
            button.setProperty(_RGB, color.rgb)
            button.clicked.connect(self._color_clicked)
            what = QLabel(description)
            what.setWordWrap(True)
            self._grid.addWidget(button, row, 0)
            self._grid.addWidget(what, row, 1)
            self.color_buttons[color.rgb] = button


def _known(template: str) -> bool:
    try:
        get_template(template)
    except KeyError:
        return False
    return True
