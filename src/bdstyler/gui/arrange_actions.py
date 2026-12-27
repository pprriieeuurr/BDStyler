"""The grouping commands of the main window: "Group" and "Ungroup"; and the eye and the padlock
of the layers, as the right click offers them.

:class:`ArrangeActions` is a mixin of :class:`~bdstyler.gui.main_window.MainWindow`, which keeps
its own file to the project, the tabs and the dialogs. The operations themselves are in
:mod:`bdstyler.gui.group_ops`; the window only chooses what they work on (the selection of the
canvas) and tells the user what came of it.
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Literal, cast

from PySide6.QtGui import QAction

from bdstyler.i18n import tr, trn
from bdstyler.models import MenuElement

from . import group_ops, layer_ops

if TYPE_CHECKING:
    from .main_window import MainWindow

__all__ = ["ArrangeActions"]


class ArrangeActions:
    """Mixin: the actions that group the elements of the menu and their slots, and those that
    hide, show, lock and unlock them.
    """

    act_group: QAction
    act_ungroup: QAction
    flag_actions: dict[tuple[Literal["visible", "locked"], bool], QAction]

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
        # not commands of the search: what they do depends on what was clicked
        flags: tuple[tuple[str, Literal["visible", "locked"], bool], ...] = (
            (tr("Masquer"), "visible", False),
            (tr("Afficher"), "visible", True),
            (tr("Verrouiller"), "locked", True),
            (tr("Déverrouiller"), "locked", False),
        )
        self.flag_actions = {
            (field, value): window._make_action(text, partial(self.set_chosen_flag, field, value))
            for text, field, value in flags
        }

    def _update_arrange_actions(self, editing: bool, selected: list[str]) -> None:
        """Enables the grouping actions: "Group" for two elements or more that are not already
        a group, "Ungroup" for a selection that holds a group.
        """
        window = cast("MainWindow", self)
        scene = window.current_scene()
        menu = scene.menu() if scene is not None and editing else None
        self.act_group.setEnabled(menu is not None and group_ops.can_group(menu, selected))
        self.act_ungroup.setEnabled(menu is not None and group_ops.can_ungroup(menu, selected))

    def _chosen_elements(self) -> list[MenuElement]:
        """The elements that the canvas selects and those of the selected layers, where alone a
        hidden one can be chosen.
        """
        window = cast("MainWindow", self)
        scene = window.current_scene()
        panel = window._navigation.layers_panel
        panel.flush()
        menu = scene.menu() if scene is not None else None
        if scene is None or menu is None:
            return []
        chosen = set(scene.selected_ids())
        for item in panel.selectedItems():
            rows = [item.child(n) for n in range(item.childCount())] or [item]  # a group row
            chosen.update(panel.identifier(row) for row in rows if row is not None)
        return [element for element in menu.elements if element.id in chosen]

    def flag_entries(self) -> list[QAction]:
        """The entries of a right click on the elements for their eye and padlock: those that
        would change something, or "Hide" and "Lock", disabled, without a choice.
        """
        elements = self._chosen_elements()
        for (field, value), action in self.flag_actions.items():
            useful = any(getattr(element, field) is not value for element in elements)
            usual = value is (field == "locked")  # Hide, Lock
            action.setEnabled(useful)
            action.setVisible(useful or (not elements and usual))
        return list(self.flag_actions.values())

    def set_chosen_flag(self, field: Literal["visible", "locked"], value: bool) -> None:
        """Hides, shows, locks or unlocks the chosen elements, in one undo step."""
        window = cast("MainWindow", self)
        scene = window.current_scene()
        if scene is not None and not window._view_settings.simulation:
            ids = [element.id for element in self._chosen_elements()]
            layer_ops.set_flag(window.document, scene.menu_id, ids, field, value)
            if field == "visible" and value:  # what comes back stays chosen
                scene.select_ids(ids, whole_groups=False)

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
