"""The disc of the project of the editor tried with the remote control, as the simulation of the
desktop editor tries it: the player of the core (:mod:`bdstyler.core.playback`) on the plan of the
disc, the slots of a template included. Where the disc cannot be planned yet, the menus alone are
simulated: the arrows and OK follow the buttons of the menus, and Top Menu goes to the main menu.

The application shows what :meth:`Simulation.screen` says and sends the keys to
:meth:`Simulation.press`.
"""

from __future__ import annotations

from typing import Any

from bdstyler.bdmv.plan import MenuPlan, PlanError, compile_project
from bdstyler.core.descriptions import describe_actions
from bdstyler.core.playback import (
    Playback,
    Player,
    RemoteKey,
    Screen,
    chapter_spans,
    screen_lines,
)
from bdstyler.i18n import tr
from bdstyler.models import ActionKind, Button, Direction, Menu, Project

__all__ = ["Simulation"]


class Simulation:
    """The disc of ``project`` being tried from its menu ``menu_id``, a menu of the disc or the
    pop-up menu of a title. ``menu`` is the one on the screen (empty: none, a film plays or the
    playback stopped) and ``focus`` the button of it that has the keys.
    """

    def __init__(self, project: Project, menu_id: str) -> None:
        self._project = project
        self._player: Player | None = None
        #: Why only the menus are simulated; empty: the whole disc is.
        self.problem = ""
        self.menu = ""
        self.focus = ""
        self._message = ""  # without a player: what the last key did, in words
        try:
            plan = compile_project(project, slots=True)
        except PlanError as error:
            why = error.issues[0].message if error.issues else str(error)
            self.problem = tr(
                "Simulation des menus seulement, le disque ne peut pas encore être fait : {problem}"
            ).format(problem=why)
            self._enter(project.find_menu(menu_id) or project.main_menu())
        else:
            self._player = Player(plan)
            self._start(self._player, menu_id)

    def press(self, key: str, button_id: str = "") -> None:
        """A key of the remote: an arrow (``up``, ``down``, ``left``, ``right``), ``activate``
        the button ``button_id`` (a touch on it, or OK on the one that has the keys), or one of
        the other keys (:class:`~bdstyler.core.playback.RemoteKey`). ``ValueError`` for anything
        else.
        """
        if key == "activate":
            self._activate(button_id)
        elif key in {direction.value for direction in Direction}:
            self._move(Direction(key))
        else:
            self._remote(RemoteKey(key))

    def screen(self) -> dict[str, Any]:
        """What the player shows: ``screen`` (``menu``, ``movie`` or ``stopped``), ``menu`` and
        ``focus`` as above, the ``lines`` that stand for the film or the stop, the ``chapter``
        playing and the places of all of them on a timeline of the film (``chapters``, from 0 to
        1), whether the menu shown ends after its length, which the ``end`` key then stands for
        (``ends``), what the last key did (``message``) and why only the menus are simulated
        (``problem``).
        """
        lines: tuple[str, ...] = ()
        ends = False
        if self._player is None:
            state, message = Screen.MENU, self._message
            film, chapter = None, 0
        else:
            playback = self._player.state
            state, lines = playback.screen, screen_lines(playback)
            message = " — ⚠ ".join((playback.message, *playback.notes))
            film = playback.title if playback.screen is Screen.MOVIE else None
            shown = playback.menu if state is Screen.MENU else None
            ends = shown is not None and shown.end is not None
            chapter = playback.chapter if film is not None else 0
        return {
            "screen": state.value,
            "menu": self.menu,
            "focus": self.focus,
            "lines": list(lines),
            "chapter": chapter,
            "chapters": [list(span) for span in chapter_spans(film)] if film is not None else [],
            "ends": ends,
            "message": message,
            "problem": self.problem,
        }

    # -- the whole disc ----------------------------------------------------------
    def _start(self, player: Player, menu_id: str) -> None:
        owner = self._project.popup_owner(menu_id)
        if owner is not None:  # its film plays, the menu open over it
            self._follow(player.show_popup(owner.id))
        elif any(menu.source_id == menu_id for menu in player.plan.menus):
            self._follow(player.show_menu(menu_id))
        else:
            self._follow(player.top_menu())

    def _shown(self, state: Playback) -> MenuPlan | None:
        """The menu on the screen of ``state``: a menu, or a pop-up menu over its film."""
        return state.menu if state.screen is Screen.MENU else state.popup

    def _follow(self, state: Playback) -> None:
        """Takes what ``state`` shows: a menu entered starts again from its default button."""
        shown = self._shown(state)
        self.menu = shown.source_id if shown is not None else ""
        if shown is None:
            self.focus = ""
        elif state.entered or self.focus not in {button.id for button in shown.buttons}:
            self.focus = shown.default_button

    # -- the keys ----------------------------------------------------------------
    def _move(self, direction: Direction) -> None:
        if self._player is None:
            menu = self._project.find_menu(self.menu)
            button = menu.get_button(self.focus) if menu is not None else None
            target = button.navigation.get(direction) if button is not None else None
            if target is not None and target in {each.id for each in _seen(menu)}:
                self.focus = target
            return
        shown = self._shown(self._player.state)
        for each in shown.buttons if shown is not None else ():
            if each.id == self.focus:
                self.focus = getattr(each.neighbors, direction.value) or self.focus
                return

    def _activate(self, button_id: str) -> None:
        if self._player is None:
            self._jump(button_id)
            return
        shown = self._shown(self._player.state)
        if shown is not None and any(button.id == button_id for button in shown.buttons):
            self.focus = button_id
            self._follow(self._player.activate(button_id))

    def _remote(self, key: RemoteKey) -> None:
        if self._player is None:
            main = self._project.main_menu()
            if key is RemoteKey.TOP_MENU and main is not None:
                where = tr("menu « {name} »").format(name=main.name)
                self._message = tr("Top Menu → {where}").format(where=where)
                self._enter(main)
            return
        before = self._player.state
        state = self._player.press(key)
        if state is not before:  # a key that does nothing leaves everything as it was
            self._follow(state)

    # -- the menus alone ---------------------------------------------------------
    def _enter(self, menu: Menu | None) -> None:
        """Shows ``menu``, its default button having the keys, the first one seen if that one is
        hidden.
        """
        self.menu = menu.id if menu is not None else ""
        seen = [button.id for button in _seen(menu)]
        wanted = menu.default_button() if menu is not None else None
        if wanted is not None and wanted.id in seen:
            self.focus = wanted.id
        else:
            self.focus = seen[0] if seen else ""

    def _jump(self, button_id: str) -> None:
        """What the button does, in words, and its first jump to a menu, followed as the player
        would.
        """
        menu = self._project.find_menu(self.menu)
        button = menu.get_button(button_id) if menu is not None else None
        if menu is None or button is None or not button.visible:
            return
        self.focus = button.id
        owner = self._project.popup_owner(menu.id)
        actions = describe_actions(self._project, button.actions, owner)
        self._message = tr("« {label} » → {actions}").format(label=button.label, actions=actions)
        for action in button.actions:
            if action.kind is ActionKind.JUMP_MENU:
                target = self._project.get_menu(action.menu_id) or self._project.main_menu()
                if target is not None and target.id != menu.id:
                    self._enter(target)
                break


def _seen(menu: Menu | None) -> list[Button]:
    """The buttons of a menu that are on the disc."""
    return [button for button in menu.buttons() if button.visible] if menu is not None else []
