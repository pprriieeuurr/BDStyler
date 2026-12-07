"""The controls of the status bar: view buttons (editing, simulation) and zoom, as in office
suites.

The zoom slider has 100 % in its middle: 10 % to 100 % on its left half, 100 % to 400 % on its
right half.
"""

from __future__ import annotations

from PySide6.QtCore import QSignalBlocker, QSize, Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QSlider, QToolButton, QWidget

from bdstyler.i18n import tr

__all__ = ["SLIDER_MIDDLE", "ZoomControls", "slider_position", "slider_zoom"]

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


class ZoomControls(QWidget):
    """View buttons, zoom out, slider, zoom in and fit; follows the actions of the window, which
    give their icons and the text of the view buttons (``iconText``).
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
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        def button(action: QAction, *, with_text: bool = False) -> QToolButton:
            result = QToolButton()
            result.setDefaultAction(action)
            result.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            result.setIconSize(QSize(16, 16))
            if with_text:
                result.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            layout.addWidget(result)
            return result

        self.edit_button = button(edit, with_text=True)
        self.simulation_button = button(simulation, with_text=True)
        layout.addSpacing(10)
        button(zoom_out)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setObjectName("zoomSlider")
        self.slider.setRange(0, 2 * SLIDER_MIDDLE)
        self.slider.setValue(SLIDER_MIDDLE)
        self.slider.setFixedWidth(110)
        self.slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.slider.setAccessibleName(tr("Zoom"))
        self.slider.valueChanged.connect(self._on_value_changed)
        layout.addWidget(self.slider)
        button(zoom_in)
        self.fit_button = button(fit)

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
