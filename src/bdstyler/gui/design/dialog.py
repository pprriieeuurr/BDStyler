"""The look of BDStyler's dialogs, as in the concept drawing of the "Compile disc" window: a
header with the icon of the application and the title, a body, and a footer for the buttons.

A dialog derives from :class:`ShellDialog`, puts its content into :attr:`ShellDialog.body_layout`
and its buttons into :attr:`ShellDialog.footer_layout`. On Windows, the header is the title bar
of the window; elsewhere the system draws the title bar and the header only shows what the
dialog added to it.
"""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from bdstyler.i18n import tr

from . import icons
from .chrome import ChromeMixin, custom_chrome_supported
from .tokens import current
from .widgets import ElidedLabel

__all__ = ["DialogHeader", "ShellDialog", "app_badge", "window_button"]

_HEADER_HEIGHT = 52
#: Size of the close button of a header.
_BUTTON = QSize(46, _HEADER_HEIGHT - 1)


def window_button(icon_name: str, text: str, *, size: QSize = _BUTTON) -> QToolButton:
    """A button of a title bar: minimize, maximize or close."""
    button = QToolButton()
    button.setObjectName("windowButton")
    colors = current()
    button.setIcon(icons.icon(icon_name, colors.text_soft, colors.text_soft, colors.disabled))
    button.setIconSize(QSize(14, 14))
    button.setFixedSize(size)
    button.setToolTip(text)
    button.setAccessibleName(text)
    button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return button


def app_badge(diameter: int) -> QLabel:
    """The icon of the application, in a header."""
    from ..icon import app_icon

    badge = QLabel()
    badge.setFixedSize(diameter, diameter)
    badge.setPixmap(app_icon().pixmap(diameter, diameter))
    badge.setScaledContents(True)
    return badge


class DialogHeader(QWidget):
    """The icon, the title and the close button of a dialog; :attr:`extras` for more."""

    def __init__(self, dialog: QDialog) -> None:
        super().__init__(dialog)
        self.setObjectName("dialogHeader")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setFixedHeight(_HEADER_HEIGHT)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 0, 0)
        layout.setSpacing(10)
        self.badge = app_badge(22)
        layout.addWidget(self.badge)
        self.title = ElidedLabel(dialog.windowTitle(), "name")
        layout.addWidget(self.title, 1)
        layout.addStretch(0)  # keeps the extras at the right without the title beside them
        #: Widgets of the dialog at the right of the title.
        self.extras = QHBoxLayout()
        self.extras.setSpacing(8)
        layout.addLayout(self.extras)
        self.close_button = window_button("window_close", tr("Fermer"))
        self.close_button.setProperty("close", True)
        self.close_button.clicked.connect(dialog.reject)
        layout.addWidget(self.close_button)
        dialog.windowTitleChanged.connect(self.title.setText)

    def use_as_title_bar(self, used: bool) -> None:
        """Whether the header stands for the title bar of the window."""
        for widget in (self.badge, self.title, self.close_button):
            widget.setVisible(used)


class ShellDialog(ChromeMixin, QDialog):
    """A dialog with BDStyler's header, body and footer."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        #: The layout of the dialog: what ``layout()`` gives, which the stubs of Qt allow to be
        #: ``None``.
        self.outer_layout = outer
        self.header = DialogHeader(self)
        outer.addWidget(self.header)
        body = QWidget()
        self.body_layout = QVBoxLayout(body)
        self.body_layout.setContentsMargins(20, 16, 20, 16)
        outer.addWidget(body, 1)
        self.footer = QWidget()
        self.footer.setObjectName("dialogFooter")
        self.footer.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.footer_layout = QHBoxLayout(self.footer)
        self.footer_layout.setContentsMargins(20, 12, 20, 12)
        self.footer_layout.setSpacing(10)
        outer.addWidget(self.footer)
        self.footer.hide()

    def set_footer_buttons(self, buttons: QDialogButtonBox) -> None:
        """The buttons of the dialog, at the right of its footer."""
        self.footer_layout.addStretch(1)
        self.footer_layout.addWidget(buttons)
        self.footer.show()

    def add_footer(self, *widgets: QWidget) -> None:
        for widget in widgets:
            self.footer_layout.addWidget(widget)
        self.footer.show()

    def showEvent(self, event: QShowEvent) -> None:
        self._take_title_bar()
        super().showEvent(event)

    def _take_title_bar(self) -> None:
        if self.has_custom_chrome():
            return
        used = custom_chrome_supported() and self.install_chrome(self.header)
        self.header.use_as_title_bar(used)
        self.header.setVisible(used or self.header.extras.count() > 0)
