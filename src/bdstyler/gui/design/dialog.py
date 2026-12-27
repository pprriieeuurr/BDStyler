"""The look of BDStyler's dialogs, as in the concept drawing of the "Compile disc" window: a
header with the icon of the application and the title, a body, and a footer for the buttons.

A dialog derives from :class:`ShellDialog`, puts its content into :attr:`ShellDialog.body_layout`
and its buttons into :attr:`ShellDialog.footer_layout`. On Windows, the header is the title bar
of the window; elsewhere the system draws the title bar and the header only shows what the
dialog added to it.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtGui import QEnterEvent, QShowEvent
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

from ..screen_fit import FittedDialog
from . import icons
from .chrome import ChromeMixin, custom_chrome_supported
from .tokens import current
from .widgets import ElidedLabel

__all__ = [
    "SIDE_MARGIN",
    "DialogHeader",
    "ShellDialog",
    "WindowButton",
    "app_badge",
    "window_button",
]

_HEADER_HEIGHT = 52

#: Where the title, the content and the footer of a dialog start and end, from its sides.
SIDE_MARGIN = 24
#: Size of the close button of a header.
_BUTTON = QSize(46, _HEADER_HEIGHT - 1)


class WindowButton(QToolButton):
    """A button of a title bar: minimize, maximize or close. Its icon is drawn in the colors of
    the interface, and again when they change; the close button turns red under the pointer, and
    its cross white.
    """

    def __init__(
        self, icon_name: str, text: str, size: QSize = _BUTTON, *, close: bool = False
    ) -> None:
        super().__init__()
        self._icon_name = icon_name
        self._pointed = False
        self.setObjectName("windowButton")
        if close:
            self.setProperty("close", True)
        self.setIconSize(QSize(14, 14))
        self.setFixedSize(size)
        self.setToolTip(text)
        self.setAccessibleName(text)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.restyle()

    def set_icon_name(self, icon_name: str) -> None:
        """Shows another icon (the maximize button becomes the restore one)."""
        self._icon_name = icon_name
        self.restyle()

    def restyle(self) -> None:
        """The colors changed: the icon is drawn again."""
        colors = current()
        red = self._pointed and bool(self.property("close"))
        drawn = colors.accent_text if red else colors.text_soft
        self.setIcon(icons.icon(self._icon_name, drawn, drawn, colors.disabled))

    def enterEvent(self, event: QEnterEvent) -> None:
        super().enterEvent(event)
        self._point(True)

    def leaveEvent(self, event: QEvent) -> None:
        super().leaveEvent(event)
        self._point(False)

    def _point(self, pointed: bool) -> None:
        self._pointed = pointed
        if self.property("close"):
            self.restyle()


def window_button(
    icon_name: str, text: str, *, size: QSize = _BUTTON, close: bool = False
) -> WindowButton:
    """A button of a title bar: minimize, maximize or close."""
    return WindowButton(icon_name, text, size, close=close)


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
        layout.setContentsMargins(SIDE_MARGIN, 0, 0, 0)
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
        self.close_button = window_button("window_close", tr("Fermer"), close=True)
        self.close_button.clicked.connect(dialog.reject)
        layout.addWidget(self.close_button)
        dialog.windowTitleChanged.connect(self.title.setText)

    def use_as_title_bar(self, used: bool) -> None:
        """Whether the header stands for the title bar of the window."""
        for widget in (self.badge, self.title, self.close_button):
            widget.setVisible(used)


class ShellDialog(ChromeMixin, FittedDialog):
    """A dialog with BDStyler's header, body and footer. It opens inside its screen and goes back
    inside it when what it shows makes it grow (:class:`~bdstyler.gui.screen_fit.FittedDialog`).
    """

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
        #: What the dialog shows between the header and the footer. It is a layout of the dialog,
        #: not a widget that holds one: Qt works out the least height of a dialog at its width
        #: through its layouts (a widget that holds a layout gives its preferred height at that
        #: width instead), which is what :mod:`~bdstyler.gui.screen_fit` counts on.
        self.body_layout = QVBoxLayout()
        self.body_layout.setContentsMargins(SIDE_MARGIN, 16, SIDE_MARGIN, 16)
        outer.addLayout(self.body_layout, 1)
        self.footer = QWidget()
        self.footer.setObjectName("dialogFooter")
        self.footer.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.footer_layout = QHBoxLayout(self.footer)
        self.footer_layout.setContentsMargins(SIDE_MARGIN, 12, SIDE_MARGIN, 12)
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

    def setVisible(self, visible: bool) -> None:
        if visible and not self.has_custom_chrome() and not custom_chrome_supported():
            # Where the system draws the title bar, the header is hidden unless it holds
            # something: before the size of the dialog is worked out (it opens at the first show),
            # not after it, which would leave the room of the header empty above the footer.
            self.header.use_as_title_bar(False)
            self.header.setVisible(self.header.extras.count() > 0)
            self.header_decided()
        super().setVisible(visible)

    def header_decided(self) -> None:
        """The header is shown or hidden for good (the system draws the title bar): a dialog that
        worked out its minimum height while the header was shown works it out again."""

    def showEvent(self, event: QShowEvent) -> None:
        self._take_title_bar()
        super().showEvent(event)

    def _take_title_bar(self) -> None:
        if self.has_custom_chrome():
            return
        used = custom_chrome_supported() and self.install_chrome(self.header)
        self.header.use_as_title_bar(used)
        self.header.setVisible(used or self.header.extras.count() > 0)
