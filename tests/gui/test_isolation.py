"""What one test of the interface leaves behind is not seen by the next one."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QApplication, QLabel

LEFT_BEHIND = "left behind by the test before"


def labels_left() -> list[str]:
    return [
        widget.text()
        for widget in QApplication.topLevelWidgets()
        if isinstance(widget, QLabel) and widget.text() == LEFT_BEHIND
    ]


def test_a_widget_told_to_delete_later_is_gone_once_the_test_is_cleaned_up(
    qapp: QApplication, clean_up_now: Callable[[], None]
) -> None:
    # the inspector drops the labels of its form like this: out of its layout, deleteLater
    label = QLabel(LEFT_BEHIND)
    label.show()
    label.setParent(None)
    label.deleteLater()
    del label  # the application owns it now: it waits for the event loop, which never runs here
    qapp.processEvents()
    assert labels_left() == [LEFT_BEHIND]  # a turn of the loop does not delete it
    clean_up_now()  # the end of the test does, so the next one does not find it
    assert labels_left() == []
