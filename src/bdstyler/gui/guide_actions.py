"""The commands of the guides and of the grid of the menu editor: the rulers, clearing the
guides, the step of the grid.

:class:`GuideActions` is a mixin of :class:`~bdstyler.gui.main_window.MainWindow`, like
:class:`~bdstyler.gui.arrange_actions.ArrangeActions`, so that the window keeps its own file to the
project, the tabs and the dialogs. The step of the grid is a preference of the person, not of the
project (it changes nothing on the disc): the window keeps it in the settings, and every open menu
shows and snaps to it. The rulers are an option of the view, like the grid: shown or not, in every
open menu; the guides themselves are in the project (:mod:`bdstyler.gui.guide_ops`).
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, cast

from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QMenu

from bdstyler.core.settings import GRID_STEPS
from bdstyler.i18n import tr

from . import guide_ops

if TYPE_CHECKING:
    from .main_window import MainWindow

__all__ = ["GuideActions"]


class GuideActions:
    """Mixin: the commands of the grid and their slots."""

    act_rulers: QAction
    act_clear_guides: QAction
    act_grid_step: QAction
    grid_step_actions: dict[int, QAction]

    def _build_guide_actions(self) -> None:
        """Creates ``act_rulers``, ``act_clear_guides`` and ``act_grid_step``, whose menu holds
        the ``grid_step_actions`` (called with the other actions)."""
        window = cast("MainWindow", self)
        self.act_rulers = window._make_action(
            tr("Règl&es et repères"),
            partial(window._set_view_flag, "rulers"),
            shortcut="Ctrl+R",
            checkable=True,
            checked=window._view_settings.rulers,
            tip=tr(
                "Afficher les règles ; tirer un repère hors d'une règle, le déplacer, le sortir "
                "du menu pour l'enlever"
            ),
        )
        self.act_clear_guides = window._make_action(
            tr("Effa&cer les repères"),
            window.clear_guides,
            tip=tr("Enlever tous les repères du menu affiché"),
        )
        self.act_clear_guides.setEnabled(False)  # until the menu shown has guides
        step_tip = tr("Écart des lignes de la grille et pas du magnétisme, en pixels du menu")
        steps = QActionGroup(window)
        steps.setExclusive(True)
        menu = QMenu(window)
        self.grid_step_actions = {}
        for step in GRID_STEPS:
            action = window._make_action(
                tr("{n} px").format(n=step),
                partial(window._choose_grid_step, step),
                checkable=True,
                checked=step == window._view_settings.grid_step,
                tip=step_tip,
            )
            steps.addAction(action)
            menu.addAction(action)
            self.grid_step_actions[step] = action
        self.act_grid_step = QAction(tr("&Pas de la grille"), window)
        self.act_grid_step.setStatusTip(step_tip)
        self.act_grid_step.setMenu(menu)

    def _choose_grid_step(self, step: int, checked: bool) -> None:
        """The person chose ``step`` for the grid: every open menu follows, and the settings keep
        it for the next menus and the next sessions."""
        if not checked:
            return
        window = cast("MainWindow", self)
        window._view_settings.grid_step = step
        for scene in window._scenes.values():
            scene.set_grid_size(step)
        window._settings_saved(window.settings_store.set_grid_step(step))

    def clear_guides(self) -> bool:
        """Removes every guide of the menu shown (one undo step); returns whether there was any."""
        window = cast("MainWindow", self)
        scene = window.current_scene()
        if scene is None or window._view_settings.simulation:
            return False
        return guide_ops.clear_guides(window.document, scene.menu_id)

    def _update_guide_actions(self, editing: bool) -> None:
        """Enables "Clear the guides" while the menu shown has some."""
        window = cast("MainWindow", self)
        scene = window.current_scene()
        menu = scene.menu() if scene is not None and editing else None
        self.act_clear_guides.setEnabled(menu is not None and bool(menu.guides))

    def _on_guides_changed(self, *_args: object) -> None:
        """The guides of a menu changed (a gesture, Undo, Redo): so may what can be cleared."""
        cast("MainWindow", self)._update_actions()
