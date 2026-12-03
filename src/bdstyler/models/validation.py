"""Contrôles de cohérence d'un projet, indépendants de l'interface.

Chaque anomalie est un :class:`Issue` portant un code stable (testable, traduisible),
un niveau (erreur bloquante ou avertissement) et la localisation de l'objet concerné.
La conformité des *médias* (résolution, cadence, codecs) relève de
``bdstyler.core.compliance`` (à venir) ; ici on ne contrôle que la structure du projet.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from bdstyler.i18n import tr

from .action import Action, ActionKind
from .button import Button
from .menu import Menu
from .project import Project
from .title import Title


class Severity(StrEnum):
    ERROR = "error"  # la compilation ne doit pas démarrer
    WARNING = "warning"  # compilable, mais probablement pas voulu


@dataclass(frozen=True, slots=True)
class Issue:
    severity: Severity
    code: str
    message: str
    menu_id: str | None = None
    element_id: str | None = None
    title_id: str | None = None


def validate_project(project: Project) -> list[Issue]:
    """Retourne toutes les anomalies détectées (liste vide = projet cohérent)."""
    issues: list[Issue] = []
    if not project.titles:
        issues.append(
            Issue(Severity.WARNING, "project.no_title", tr("Le projet ne contient aucun titre."))
        )
    if project.top_menu_id is not None and project.get_menu(project.top_menu_id) is None:
        issues.append(
            Issue(
                Severity.ERROR,
                "project.top_menu_missing",
                tr("Le menu principal désigné n'existe plus."),
            )
        )
    issues.extend(_check_action(project, project.first_play, where=tr("Lancement du disque")))
    for menu in project.menus:
        issues.extend(_check_menu(project, menu))
    for title in project.titles:
        issues.extend(_check_title(project, title))
    return issues


# --------------------------------------------------------------------------- #
def _check_menu(project: Project, menu: Menu) -> list[Issue]:
    issues: list[Issue] = []
    buttons = menu.buttons()
    ids = [element.id for element in menu.elements]
    for duplicate in sorted({i for i in ids if ids.count(i) > 1}):
        issues.append(
            Issue(
                Severity.ERROR,
                "menu.duplicate_id",
                tr("Identifiant en double : {duplicate}").format(duplicate=duplicate),
                menu.id,
                duplicate,
            )
        )
    if not buttons:
        issues.append(
            Issue(
                Severity.WARNING,
                "menu.no_buttons",
                tr("Le menu « {name} » n'a aucun bouton : il ne sera pas navigable.").format(
                    name=menu.name
                ),
                menu.id,
            )
        )
    if menu.default_button_id is not None and menu.get_button(menu.default_button_id) is None:
        issues.append(
            Issue(
                Severity.ERROR,
                "menu.default_button_missing",
                tr("Le bouton par défaut de « {name} » n'existe plus.").format(name=menu.name),
                menu.id,
            )
        )
    bounds = menu.bounds
    for element in menu.elements:
        label = element.name or type(element).__name__
        if not bounds.contains(element.rect):
            # Les objets d'un flux IG doivent tenir dans le plan graphique.
            issues.append(
                Issue(
                    Severity.ERROR,
                    "element.outside",
                    tr("« {label} » dépasse du cadre {width}×{height} du menu « {name} ».").format(
                        label=label, width=bounds.width, height=bounds.height, name=menu.name
                    ),
                    menu.id,
                    element.id,
                )
            )
    button_ids = {button.id for button in buttons}
    for button in buttons:
        issues.extend(_check_button(project, menu, button, button_ids))
    if buttons:
        reachable = menu.reachable_buttons()
        for button in buttons:
            if button.id not in reachable:
                issues.append(
                    Issue(
                        Severity.WARNING,
                        "button.unreachable",
                        tr("Le bouton « {label} » n'est pas atteignable à la télécommande.").format(
                            label=button.label
                        ),
                        menu.id,
                        button.id,
                    )
                )
    return issues


def _check_button(
    project: Project, menu: Menu, button: Button, button_ids: set[str]
) -> list[Issue]:
    issues: list[Issue] = []
    for target in button.navigation.targets():
        if target not in button_ids:
            issues.append(
                Issue(
                    Severity.ERROR,
                    "button.nav_target_missing",
                    tr("« {label} » pointe vers un bouton absent de ce menu.").format(
                        label=button.label
                    ),
                    menu.id,
                    button.id,
                )
            )
        elif target == button.id:
            issues.append(
                Issue(
                    Severity.WARNING,
                    "button.nav_self",
                    tr("« {label} » se désigne lui-même comme voisin.").format(label=button.label),
                    menu.id,
                    button.id,
                )
            )
    if (
        button.thumbnail_title_id is not None
        and project.get_title(button.thumbnail_title_id) is None
    ):
        issues.append(
            Issue(
                Severity.ERROR,
                "button.thumbnail_title_missing",
                tr("La vignette de « {label} » référence un titre supprimé.").format(
                    label=button.label
                ),
                menu.id,
                button.id,
            )
        )
    for action in button.actions:
        issues.extend(
            _check_action(
                project,
                action,
                where=tr("Bouton « {label} »").format(label=button.label),
                menu_id=menu.id,
                element_id=button.id,
            )
        )
    return issues


def _check_title(project: Project, title: Title) -> list[Issue]:
    issues: list[Issue] = []
    if title.source_path is None:
        issues.append(
            Issue(
                Severity.WARNING,
                "title.no_source",
                tr("Le titre « {name} » n'a pas de fichier source.").format(name=title.name),
                title_id=title.id,
            )
        )
    times = [chapter.time_ms for chapter in title.chapters]
    if times != sorted(times):
        issues.append(
            Issue(
                Severity.WARNING,
                "title.chapters_unsorted",
                tr("Les chapitres de « {name} » ne sont pas triés.").format(name=title.name),
                title_id=title.id,
            )
        )
    if len(set(times)) != len(times):
        issues.append(
            Issue(
                Severity.ERROR,
                "title.chapters_duplicate",
                tr("« {name} » a deux chapitres au même instant.").format(name=title.name),
                title_id=title.id,
            )
        )
    duration = title.duration_ms
    if duration is not None and any(t >= duration for t in times):
        issues.append(
            Issue(
                Severity.ERROR,
                "title.chapter_beyond_duration",
                tr("Un chapitre de « {name} » dépasse la durée du titre.").format(name=title.name),
                title_id=title.id,
            )
        )
    issues.extend(
        _check_action(
            project,
            title.end_action,
            where=tr("Fin du titre « {name} »").format(name=title.name),
            title_id=title.id,
        )
    )
    return issues


def _check_action(
    project: Project,
    action: Action,
    *,
    where: str,
    menu_id: str | None = None,
    element_id: str | None = None,
    title_id: str | None = None,
) -> list[Issue]:
    def error(code: str, message: str) -> list[Issue]:
        text = tr("{where} : {message}").format(where=where, message=message)
        return [Issue(Severity.ERROR, code, text, menu_id, element_id, title_id)]

    kind = action.kind
    if kind in (ActionKind.JUMP_TITLE, ActionKind.PLAY_CHAPTER):
        title = project.get_title(action.title_id)
        if title is None:
            return error("action.target_missing", tr("le titre cible n'existe pas."))
        if kind is ActionKind.PLAY_CHAPTER:
            chapter_count = max(1, len(title.chapters))
            if action.chapter_number > chapter_count:
                return error(
                    "action.chapter_range",
                    tr("chapitre {number} demandé, « {name} » n'en a que {count}.").format(
                        number=action.chapter_number, name=title.name, count=chapter_count
                    ),
                )
    elif kind is ActionKind.JUMP_MENU:
        if action.menu_id is not None and project.get_menu(action.menu_id) is None:
            return error("action.target_missing", tr("le menu cible n'existe pas."))
        if action.menu_id is None and project.main_menu() is None:
            return error("action.target_missing", tr("il n'y a aucun menu vers lequel aller."))
    elif kind is ActionKind.SET_AUDIO and action.stream_number is None:
        return error("action.stream_invalid", tr("numéro de piste audio manquant."))
    return []
