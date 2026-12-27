"""What the window shows over itself while videos, or a project or template file, are held over
it: that dropping them there takes them, and what it does with them.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class DropOverlay(QWidget):
    """Covers its window until the files leave it or are dropped. It takes no drag of its own,
    but keeps them from what it covers: they reach the window, which does what it says (a text
    field under them would take them for text, and type the address of the file).
    """

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("dropOverlay")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)  # painted by the style sheet
        self.setMouseTracking(True)  # for mouseMoveEvent
        self.label = QLabel()
        layout = QVBoxLayout(self)
        layout.addWidget(self.label, 0, Qt.AlignmentFlag.AlignCenter)
        self.hide()

    def offer(self, text: str) -> None:
        """Shows ``text`` over the whole window."""
        window = self.window()
        handle = window.windowHandle()
        if handle is not None:
            # The window of the system is told that the files left it, or fell: a widget of the
            # window that took the drag (the canvas) is told alone.
            handle.installEventFilter(self)
        self.label.setText(text)
        self.setGeometry(window.rect())
        self.raise_()
        self.show()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() in (QEvent.Type.DragLeave, QEvent.Type.Drop):
            self.hide()
        return False

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """No mouse reaches the window while files are held over it: one that does says that
        they are gone, though the system never said so. The window must not stay covered.
        """
        if not event.buttons():
            self.hide()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self.hide()  # as above
