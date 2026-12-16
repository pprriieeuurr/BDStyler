"""The panel on the right: four tabs, as in the concept drawing. "Properties", "Navigation" and
"Style" show the inspector of the menu or of the selected elements, each its part of it;
"Title" shows the title of a video.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QScrollArea,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from bdstyler.i18n import tr

from ..design.tokens import Metrics
from ..properties_panel import PropertiesPanel

__all__ = ["NAVIGATION", "PROPERTIES", "STYLE", "TITLE", "Inspector"]

PROPERTIES = "properties"
TITLE = "title"
NAVIGATION = "navigation"
STYLE = "style"


class Inspector(QWidget):
    """Holds the inspector and the panel of a title, behind four tabs."""

    def __init__(
        self,
        properties: PropertiesPanel,
        title: QWidget,
        metrics: Metrics,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("inspector")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.properties = properties
        self.title = title
        self.stack = QStackedWidget()
        for page in (properties, title):
            if isinstance(page, QScrollArea):
                page.setFrameShape(QScrollArea.Shape.NoFrame)
            self.stack.addWidget(page)

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        #: The buttons of the tabs, by their key.
        self.tabs: dict[str, QToolButton] = {}
        bar = QWidget()
        bar.setObjectName("inspectorTabs")
        bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        row = QHBoxLayout(bar)
        row.setContentsMargins(8, 4, 8, 0)
        row.setSpacing(0)
        for key, text in (
            (PROPERTIES, tr("Propriétés")),
            (TITLE, tr("Titre")),
            (NAVIGATION, tr("Navigation")),
            (STYLE, tr("Style")),
        ):
            button = QToolButton()
            button.setObjectName("inspectorTab")
            button.setText(text)
            button.setCheckable(True)
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            button.clicked.connect(self._on_tab_clicked)
            self._group.addButton(button)
            self.tabs[key] = button
            row.addWidget(button, 1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(bar)
        layout.addWidget(self.stack, 1)
        self._current = PROPERTIES
        self.set_metrics(metrics)
        self.show_page(PROPERTIES)

    def set_metrics(self, metrics: Metrics) -> None:
        # Never narrower than its pages: an explicit minimum below theirs would let the splitter
        # cut off their right side, scroll bar included.
        pages = (self.properties, self.title)
        self.setMinimumWidth(
            max(metrics.inspector_width - 44, *(page.minimumWidth() for page in pages))
        )

    @property
    def current(self) -> str:
        """The key of the tab shown."""
        return self._current

    def show_page(self, key: str) -> None:
        self._current = key
        self.tabs[key].setChecked(True)
        if key == TITLE:
            self.stack.setCurrentWidget(self.title)
        else:
            self.properties.set_tab(key)
            self.stack.setCurrentWidget(self.properties)

    def show_selection(self) -> None:
        """Something was selected in the menu: the inspector comes back from the title panel,
        and stays on the tab of the inspector that was chosen.
        """
        if self._current == TITLE:
            self.show_page(PROPERTIES)

    def _on_tab_clicked(self) -> None:
        sender = self.sender()
        for key, button in self.tabs.items():
            if button is sender:
                self.show_page(key)
