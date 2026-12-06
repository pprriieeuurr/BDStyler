"""Burning from the interface: what is asked and said before the tool of the system opens.

The search of the tool and its start are replaced: nothing of the system is ever started.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
import shiboken6
from PySide6.QtWidgets import QApplication, QWidget

from bdstyler.burn.system_tool import BurnError, BurnTool, handed_over
from bdstyler.gui.burn import Burner

WINDOW_TOOL = BurnTool("Graveur d'essai", Path("graveur"), ("{image}",))
EAGER_TOOL = BurnTool("hdiutil", Path("hdiutil"), ("burn", "{image}"), True, Path("open"))
IMAGE = Path("disques") / "Mon film.iso"


class Driven:
    """A :class:`Burner` whose tool, start and boxes are those of the test."""

    def __init__(self, parent: QWidget, tool: BurnTool | None, *, answer: bool = True) -> None:
        self.burner = Burner(parent)
        self.started: list[tuple[BurnTool, Path]] = []
        self.questions: list[str] = []
        self.reports: list[str] = []
        self.failure: BurnError | None = None
        self.burner.find = lambda: tool
        self.burner.start = self._start
        self.burner.confirm = lambda question: self.questions.append(question) or answer
        self.burner.report = self.reports.append

    def _start(self, tool: BurnTool, image: Path) -> None:
        if self.failure is not None:
            raise self.failure
        self.started.append((tool, image))


@pytest.fixture
def parent(qapp: QApplication) -> Iterator[QWidget]:
    widget = QWidget()
    yield widget
    shiboken6.delete(widget)


def test_a_tool_with_a_window_is_opened_without_a_question(parent: QWidget) -> None:
    driven = Driven(parent, WINDOW_TOOL)
    assert driven.burner.burn(IMAGE) is WINDOW_TOOL
    assert driven.started == [(WINDOW_TOOL, IMAGE)]
    assert driven.questions == [] and driven.reports == []


def test_a_tool_that_burns_without_asking_is_confirmed_first(parent: QWidget) -> None:
    driven = Driven(parent, EAGER_TOOL, answer=False)
    assert driven.burner.burn(IMAGE) is None
    assert driven.started == [] and driven.reports == []
    [question] = driven.questions
    assert "« hdiutil » ne pose aucune question" in question and "« Mon film.iso »" in question

    accepted = Driven(parent, EAGER_TOOL, answer=True)
    assert accepted.burner.burn(IMAGE) is EAGER_TOOL
    assert accepted.started == [(EAGER_TOOL, IMAGE)]


def test_without_a_tool_the_reason_is_said(parent: QWidget) -> None:
    driven = Driven(parent, None)
    assert driven.burner.burn(IMAGE) is None
    assert driven.started == [] and len(driven.reports) == 1
    assert driven.reports[0].startswith("Aucun ")


def test_a_tool_that_does_not_start_is_reported(parent: QWidget) -> None:
    driven = Driven(parent, WINDOW_TOOL)
    driven.failure = BurnError("Impossible de lancer « Graveur d'essai » : accès refusé")
    assert driven.burner.burn(IMAGE) is None
    assert driven.reports == ["Impossible de lancer « Graveur d'essai » : accès refusé"]


def test_what_is_said_once_the_tool_is_open() -> None:
    assert handed_over(WINDOW_TOOL) == (
        "Gravure confiée à « Graveur d'essai ». Dans sa fenêtre, choisissez le graveur, "
        "demandez la vérification du disque si elle est proposée, puis lancez la gravure."
    )
    assert "fenêtre du Terminal" in handed_over(
        BurnTool("hdiutil", Path("hdiutil"), ("burn", "{image}"), True, Path("open"),
                 "Suivez la gravure dans la fenêtre du Terminal : hdiutil demande un disque, le "
                 "grave, puis le vérifie.")
    )  # fmt: skip
