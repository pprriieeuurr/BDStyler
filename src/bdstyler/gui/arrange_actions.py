"""The grouping commands of the main window: "Group" and "Ungroup".

:class:`ArrangeActions` is a mixin of :class:`~bdstyler.gui.main_window.MainWindow`, which keeps
its own file to the project, the tabs and the dialogs. The operations themselves are in
:mod:`bdstyler.gui.group_ops`; the window only chooses what they work on (the selection of the
canvas) and tells the user what came of it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from PySide6.QtGui import QAction

from bdstyler.i18n import tr, trn

from . import group_ops

if TYPE_CHECKING:
    from .main_window import MainWindow

__all__ = ["ArrangeActions"]


class ArrangeActions:
    """Mixin: the actions that group the elements of the menu and their slots."""

    act_group: QAction
    act_ungroup: QAction

    def _build_arrange_actions(self) -> None:
        """Creates ``act_group`` and ``act_ungroup`` (called with the other actions)."""
        window = cast("MainWindow", self)
        self.act_group = window._make_action(
            tr("Group&er"),
            window.group_selection,
            shortcut="Ctrl+G",
            tip=tr(
                "Réunir les éléments sélectionnés : ils se sélectionnent et se déplacent ensemble"
            ),
        )
        self.act_ungroup = window._make_action(
            tr("Dissoc&ier"),
            window.ungroup_selection,
            shortcut="Ctrl+Shift+G",
            tip=tr("Séparer les éléments du groupe sélectionné"),
        )

    def _update_arrange_actions(self, editing: bool, selected: list[str]) -> None:
        """Enables the grouping actions: "Group" for two elements or more that are not already
        a group, "Ungroup" for a selection that holds a group.
        """
        window = cast("MainWindow", self)
        scene = window.current_scene()
        menu = scene.menu() if scene is not None and editing else None
        self.act_group.setEnabled(menu is not None and group_ops.can_group(menu, selected))
        self.act_ungroup.setEnabled(menu is not None and group_ops.can_ungroup(menu, selected))

    def _on_arrangement_changed(self, *_args: object) -> None:
        """An element changed (a group made, dissolved or brought back by undo, a field edited):
        what the selection can do may have changed with it.
        """
        cast("MainWindow", self)._update_actions()

    def group_selection(self) -> str | None:
        """Groups the selected elements (one undo step) and keeps them selected; returns the
        identifier of the group, ``None`` if there was nothing to group.
        """
        window = cast("MainWindow", self)
        scene = window.current_scene()
        if scene is None or window._view_settings.simulation:
            return None
        group = group_ops.group_elements(window.document, scene.menu_id, scene.selected_ids())
        if group is None:
            window.statusBar().showMessage(tr("Rien à grouper"), 3000)
            return None
        scene.select_ids(scene.selected_ids())  # the whole group, in the new order
        return group

    def ungroup_selection(self) -> int:
        """Dissolves the groups of the selection (one undo step) and keeps its elements
        selected, each one alone; returns the number of elements that left a group.
        """
        window = cast("MainWindow", self)
        scene = window.current_scene()
        if scene is None or window._view_settings.simulation:
            return 0
        selected = scene.selected_ids()
        count = group_ops.ungroup_elements(window.document, scene.menu_id, selected)
        if not count:
            window.statusBar().showMessage(tr("Rien à dissocier"), 3000)
            return 0
        scene.select_ids(selected, whole_groups=False)
        window.statusBar().showMessage(
            trn("{count} élément dissocié", "{count} éléments dissociés", count).format(
                count=count
            ),
            4000,
        )
        return count
