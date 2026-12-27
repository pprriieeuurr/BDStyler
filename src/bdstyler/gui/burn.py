"""The burning tool of the system, from the interface: what is asked and said before it opens.

BDStyler burns Blu-ray discs and DVD itself, in its own dialog (:mod:`.burn_dialog`). The other
way stays:
:mod:`bdstyler.burn.system_tool` hands the image to the burning program of the system, which
has its own window — for what BDStyler does not burn, and where it burns nothing itself.
:class:`Burner` is what a window of BDStyler uses for it: it says when no such program exists
or when it does not start, and asks before starting a tool that burns without asking.

Its four attributes are replaced by the tests: none of them ever starts a program of the
system or opens a modal box.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import QMessageBox, QWidget

from bdstyler.burn.system_tool import (
    BurnError,
    BurnTool,
    find_burn_tool,
    missing_tool_hint,
    start_burn,
)
from bdstyler.i18n import tr

__all__ = ["Burner"]


class Burner:
    """Hands a disc image to the burning tool of the system, for the window ``parent``."""

    def __init__(self, parent: QWidget) -> None:
        self._parent = parent
        #: The burning tool of this system, or ``None``.
        self.find: Callable[[], BurnTool | None] = find_burn_tool
        #: Opens the tool on the image; raises :class:`BurnError`.
        self.start: Callable[[BurnTool, Path], None] = start_burn
        #: Asks a question (yes or no); ``True``: yes.
        self.confirm: Callable[[str], bool] = self._confirm_box
        #: Says why nothing was opened.
        self.report: Callable[[str], None] = self._report_box

    def burn(self, image: Path) -> BurnTool | None:
        """Opens the tool of the system on ``image`` and returns it.

        ``None``: nothing was opened — the reason was said, or the user declined.
        """
        tool = self.find()
        if tool is None:
            self.report(missing_tool_hint())
            return None
        if tool.starts_at_once and not self.confirm(
            tr(
                "« {name} » ne pose aucune question : la gravure commence dès qu'un disque est "
                "dans le graveur. Graver l'image « {image} » ?"
            ).format(name=tool.name, image=image.name)
        ):
            return None
        try:
            self.start(tool, image)
        except BurnError as exc:
            self.report(str(exc))
            return None
        return tool

    def refuse_folder(self) -> None:
        """Says that a disc folder cannot be burned here: it is BDStyler that writes its image,
        and BDStyler burns nothing itself on this system, where the tool of the system takes an
        ISO image only."""
        self.report(
            tr(
                "BDStyler ne grave pas lui-même sur ce système, et l'outil de gravure du système "
                "ne grave qu'une image ISO, pas un dossier. Compilez le disque avec son image "
                "ISO, ou lancez « bdstyler-cli burn --system-tool » sur le dossier : il en fait "
                "une image à côté de lui."
            )
        )

    def _confirm_box(self, question: str) -> bool:
        answer = QMessageBox.question(
            self._parent,
            tr("Graver le disque"),
            question,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _report_box(self, text: str) -> None:
        QMessageBox.warning(self._parent, tr("Graver le disque"), text)
