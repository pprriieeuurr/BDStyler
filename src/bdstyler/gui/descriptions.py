"""Readable texts describing the actions (tooltips, list of actions, status bar)."""

from __future__ import annotations

from bdstyler.i18n import tr
from bdstyler.models import Action, ActionKind, Project


def describe_action(project: Project, action: Action) -> str:
    """Short, translatable, plain-language sentence, e.g. ``Play title "Film"``."""
    kind = action.kind
    if kind is ActionKind.NONE:
        return tr("Aucune action")
    if kind is ActionKind.JUMP_TITLE:
        title = project.get_title(action.title_id)
        return (
            tr("Lire le titre « {name} »").format(name=title.name)
            if title
            else tr("Lire un titre (introuvable)")
        )
    if kind is ActionKind.JUMP_MENU:
        if action.menu_id is None:
            main = project.main_menu()
            return (
                tr("Aller au menu principal « {name} »").format(name=main.name)
                if main
                else tr("Aller au menu principal")
            )
        menu = project.get_menu(action.menu_id)
        return (
            tr("Aller au menu « {name} »").format(name=menu.name)
            if menu
            else tr("Aller à un menu (introuvable)")
        )
    if kind is ActionKind.PLAY_CHAPTER:
        title = project.get_title(action.title_id)
        name = tr("« {name} »").format(name=title.name) if title else tr("(titre introuvable)")
        return tr("Lire {name} au chapitre {chapter_number}").format(
            name=name, chapter_number=action.chapter_number
        )
    if kind is ActionKind.SET_AUDIO:
        return tr("Choisir la piste audio {stream_number}").format(
            stream_number=action.stream_number or "?"
        )
    if action.stream_number is None:
        return tr("Désactiver les sous-titres")
    return tr("Choisir les sous-titres {stream_number}").format(stream_number=action.stream_number)


def describe_actions(project: Project, actions: list[Action]) -> str:
    if not actions:
        return tr("Aucune action")
    return tr(" puis ").join(describe_action(project, action) for action in actions)


def start_mark() -> str:
    """What the lists of the project say of the title, or of the menu, where the disc starts."""
    return tr("démarre le disque")
