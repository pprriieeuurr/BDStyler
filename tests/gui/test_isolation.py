"""What one test of the interface leaves behind is not seen by the next one."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import QApplication, QLabel

from .conftest import top_level_widgets

LEFT_BEHIND = "left behind by the test before"


def labels_left() -> list[str]:
    return [
        widget.text()
        for widget in top_level_widgets()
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


def test_the_widgets_are_only_listed_with_the_collector_off() -> None:
    """A test that lists them otherwise crashes the CI on Python 3.11 now and then, at whatever
    point the collector happens to start (``top_level_widgets``).
    """
    listing = re.compile(r"\.(?:topLevelWidgets|allWidgets)\(\)")
    tests = Path(__file__).resolve().parents[1]
    unguarded = [
        path.relative_to(tests).as_posix()
        for path in tests.rglob("*.py")
        if listing.search(text := path.read_text(encoding="utf-8")) and "gc.disable()" not in text
    ]
    assert unguarded == []
