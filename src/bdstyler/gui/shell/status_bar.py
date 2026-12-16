"""The status bar, as in the concept drawing: what to do next, then where the mouse is, the view
options, the choice of editing or simulation, and the zoom.

The zoom slider has 100 % in its middle: 10 % to 100 % on its left half, 100 % to 400 % on its
right half.
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QSignalBlocker, QSize, Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMenu,
    QSizePolicy,
    QSlider,
    QToolButton,
    QWidget,
)

from bdstyler.core.slots import empty_slots
from bdstyler.core.templates import get_template
from bdstyler.i18n import tr, trn
from bdstyler.models import Project

from ..design import icons
from ..design.tokens import current
from ..design.widgets import IconButton
from .commands import tool_tip

__all__ = [
    "SLIDER_MIDDLE",
    "ViewButton",
    "ZoomControls",
    "editing_hint",
    "slider_position",
    "slider_zoom",
    "template_name",
]

#: Position of 100 % on the zoom slider, whose range is twice this.
SLIDER_MIDDLE = 100
_LOW, _HIGH = 0.10, 4.0


def slider_zoom(position: int) -> float:
    """The zoom at ``position`` on the slider."""
    if position <= SLIDER_MIDDLE:
        return _LOW + (1.0 - _LOW) * position / SLIDER_MIDDLE
    return 1.0 + (_HIGH - 1.0) * (position - SLIDER_MIDDLE) / SLIDER_MIDDLE


def slider_position(zoom: float) -> int:
    """The position of the slider for ``zoom``, clipped to its ends."""
    if zoom <= 1.0:
        position = (zoom - _LOW) / (1.0 - _LOW) * SLIDER_MIDDLE
    else:
        position = SLIDER_MIDDLE + (zoom - 1.0) / (_HIGH - 1.0) * SLIDER_MIDDLE
    return round(min(max(position, 0), 2 * SLIDER_MIDDLE))


def template_name(project: Project) -> str:
    """The name of the template the project was made from; "" when it is not recorded."""
    coloring = project.coloring
    if coloring is None or not coloring.template:
        return ""
    try:
        return get_template(coloring.template).name
    except KeyError:
        return ""


def editing_hint(project: Project) -> str:
    """What to do next, in one line."""
    parts = []
    if name := template_name(project):
        parts.append(tr("Modèle « {name} »").format(name=name))
    free = len(empty_slots(project))
    if free:
        parts.append(
            trn(
                "{count} emplacement vidéo à remplir",
                "{count} emplacements vidéo à remplir",
                free,
            ).format(count=free)
        )
    parts.append(tr("Glissez-déposez vos vidéos"))
    return "  •  ".join(parts)


def _follow(button: QToolButton, action: QAction) -> None:
    """A button that triggers ``action`` and follows its state."""

    def update() -> None:
        button.setEnabled(action.isEnabled())
        button.setToolTip(tool_tip(action))
        button.setAccessibleName(action.text().replace("&", ""))

    button.setIconSize(QSize(14, 14))
    button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    button.clicked.connect(action.trigger)
    action.changed.connect(update)
    update()


class ZoomControls(QWidget):
    """The view buttons, the zoom out, slider, zoom in, percentage and fit; follows the actions
    of the window.
    """

    #: The user moved the slider: this zoom is asked for.
    zoomRequested = Signal(float)

    def __init__(
        self,
        *,
        edit: QAction,
        simulation: QAction,
        zoom_out: QAction,
        zoom_in: QAction,
        fit: QAction,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        # As wide as its contents, never stretched (its slider would let it be): a status tip
        # hides the label on the left of the status bar, whose room would go in part to these
        # controls, and move the button under the mouse away from it.
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 4, 0)
        layout.setSpacing(2)

        def view_button(action: QAction) -> QToolButton:
            button = QToolButton()
            button.setDefaultAction(action)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.setIconSize(QSize(14, 14))
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            layout.addWidget(button)
            return button

        self.edit_button = view_button(edit)
        layout.addSpacing(10)
        self.zoom_out_button = IconButton("minus")
        _follow(self.zoom_out_button, zoom_out)
        layout.addWidget(self.zoom_out_button)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setObjectName("zoomSlider")
        self.slider.setRange(0, 2 * SLIDER_MIDDLE)
        self.slider.setValue(SLIDER_MIDDLE)
        self.slider.setFixedWidth(100)
        self.slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.slider.setAccessibleName(tr("Zoom"))
        self.slider.valueChanged.connect(self._on_value_changed)
        layout.addWidget(self.slider)
        self.zoom_in_button = IconButton("plus")
        _follow(self.zoom_in_button, zoom_in)
        layout.addWidget(self.zoom_in_button)
        #: The zoom of the menu shown, in words.
        self.percent = QLabel()
        self.percent.setMinimumWidth(42)
        self.percent.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.percent)
        self.fit_button = IconButton("zoom_fit")
        _follow(self.fit_button, fit)
        layout.addWidget(self.fit_button)
        layout.addSpacing(10)
        self.simulation_button = view_button(simulation)

    def set_zoom(self, zoom: float | None) -> None:
        """Shows ``zoom`` on the slider without asking for it (``None``: no menu shown)."""
        blocker = QSignalBlocker(self.slider)
        try:
            self.slider.setEnabled(zoom is not None)
            self.slider.setValue(slider_position(zoom) if zoom is not None else SLIDER_MIDDLE)
        finally:
            blocker.unblock()

    def _on_value_changed(self, position: int) -> None:
        self.zoomRequested.emit(slider_zoom(position))


class ViewButton(QToolButton):
    """The options of the view in one list: each section of ``sections`` between lines."""

    def __init__(
        self, sections: Sequence[Sequence[QAction]], parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setText(tr("Affichage"))
        self.setIcon(icons.muted_icon("view_options", current()))
        self.setIconSize(QSize(14, 14))
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        menu = QMenu(self)
        for index, actions in enumerate(sections):
            if index:
                menu.addSeparator()
            menu.addActions(list(actions))
        self.setMenu(menu)

    def restyle(self) -> None:
        """The colors changed: the icon is drawn again."""
        self.setIcon(icons.muted_icon("view_options", current()))
