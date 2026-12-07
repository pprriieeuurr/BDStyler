"""The pane on the right: the properties of the menu or of the selected elements, and the panel
of a title, behind two headings — the same panels as in the legacy interface.
"""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QScrollArea,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from bdstyler.i18n import tr

from .icons import themed_icon
from .theme import Theme

__all__ = ["PROPERTIES", "TITLE", "FormatPane"]

PROPERTIES = "properties"
TITLE = "title"


class FormatPane(QFrame):
    """Holds the properties panel and the title panel, one at a time."""

    closeRequested = Signal()

    def __init__(
        self,
        properties: QWidget,
        title: QWidget,
        theme: Theme,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("pane")
        self._pages = {PROPERTIES: properties, TITLE: title}
        self.stack = QStackedWidget()
        for page in self._pages.values():
            if isinstance(page, QScrollArea) and (contents := page.widget()) is not None:
                contents.setObjectName("paneContents")  # on the color of the pane
                contents.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
            self.stack.addWidget(page)

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self.tabs: dict[str, QToolButton] = {}
        heading = QHBoxLayout()
        heading.setContentsMargins(4, 2, 2, 0)
        heading.setSpacing(2)
        for key, text in ((PROPERTIES, tr("Propriétés")), (TITLE, tr("Titre"))):
            button = QToolButton()
            button.setObjectName("segment")
            button.setText(text)
            button.setCheckable(True)
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            button.clicked.connect(self._on_segment_clicked)
            self._group.addButton(button)
            self.tabs[key] = button
            heading.addWidget(button)
        heading.addStretch(1)
        self.close_button = QToolButton()
        self.close_button.setObjectName("paneButton")
        self.close_button.setIcon(themed_icon("close", theme))
        self.close_button.setIconSize(QSize(14, 14))
        self.close_button.setToolTip(tr("Fermer le volet"))
        self.close_button.setAccessibleName(tr("Fermer le volet"))
        self.close_button.clicked.connect(self.closeRequested)
        heading.addWidget(self.close_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)
        layout.addLayout(heading)
        layout.addWidget(self.stack, 1)
        self.show_page(PROPERTIES)

    @property
    def current(self) -> str:
        """:data:`PROPERTIES` or :data:`TITLE`, whichever is shown."""
        return PROPERTIES if self.stack.currentWidget() is self._pages[PROPERTIES] else TITLE

    def show_page(self, key: str) -> None:
        self.stack.setCurrentWidget(self._pages[key])
        self.tabs[key].setChecked(True)

    def _on_segment_clicked(self) -> None:
        sender = self.sender()
        for key, button in self.tabs.items():
            if button is sender:
                self.show_page(key)

    def set_theme(self, theme: Theme) -> None:
        self.close_button.setIcon(themed_icon("close", theme))
