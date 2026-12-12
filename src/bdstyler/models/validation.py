"""Consistency checks of a project, independent of the interface.

Each issue is an :class:`Issue` carrying a stable code (testable, translatable), a level
(blocking error or warning) and the location of the object concerned. The compliance of the
*media* (resolution, frame rate, codecs) belongs to ``bdstyler.bdmv.compliance``; here only
the structure of the project is checked.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise

from bdstyler.i18n import tr

from . import shapes
from .action import Action, ActionKind
from .button import Button
from .elements import ShapeElement
from .geometry import Rect
from .menu import Menu, MenuElement
from .project import Project
from .title import Title


class Severity(StrEnum):
    ERROR = "error"  # the compilation must not start
    WARNING = "warning"  # compilable, but probably not intended


@dataclass(frozen=True, slots=True)
class Issue:
    severity: Severity
    code: str
    message: str
    menu_id: str | None = None
    element_id: str | None = None
    title_id: str | None = None


def validate_project(project: Project) -> list[Issue]:
    """Returns all the issues found (empty list = consistent project)."""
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
    if not menu.resolution.burnable:
        width, height = menu.size
        issues.append(
            Issue(
                Severity.ERROR,
                "menu.resolution_unsupported",
                tr(
                    "Le menu « {name} » est en {width} × {height} : seuls les menus 1920 × 1080 "
                    "peuvent être gravés. Choisissez 1920 × 1080 dans ses propriétés, puis "
                    "replacez ses éléments."
                ).format(name=menu.name, width=width, height=height),
                menu.id,
            )
        )
    bounds = menu.bounds
    for element in menu.elements:
        label = element.name or type(element).__name__
        if not _in_frame(element, bounds):
            # The objects of an IG stream must fit in the graphics plane. The angle of a shape is
            # not read (see ``_in_frame``): turning a shape never changes what is said of it here.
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


def _in_frame(element: MenuElement, bounds: Rect) -> bool:
    """Whether ``element`` is in the frame ``bounds`` of its menu.

    It is when its ``rect`` lies inside them. A shape is as well when the box that it fills at a
    quarter turn is where the frame keeps it (:meth:`Rect.clamped_into`): inside the bounds or,
    larger than them, at their corner — where the editor puts a shape that stands, and where an
    earlier version drew one. Its rotation is not read: a shape that passes at one angle passes
    at every angle.

    That much room is safe for a shape: it is only painted into the background picture, where
    both renderers cut what goes beyond the frame. It is given to shapes alone: a button is an
    object of the disc, which must fit in the graphics plane, and a text or an image has no
    other box to stand in.
    """
    if bounds.contains(element.rect):
        return True
    if not isinstance(element, ShapeElement):
        return False
    standing = shapes.extent(element.rect, 90)
    return standing.clamped_into(bounds) == standing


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
                tr(
                    "« {name} » n'a pas encore de vidéo : choisissez-en une ou retirez ce titre."
                ).format(name=title.name),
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
    issues.extend(_check_chapter_gaps(project, title))
    duration = title.duration_ms  # 0: the analysis found none, as for a raw video stream
    if duration and any(t >= duration for t in times):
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


def _check_chapter_gaps(project: Project, title: Title) -> list[Issue]:
    """Chapters too close to be two chapters on the disc: less than two pictures apart.

    The encoder starts a chapter on the first picture at or after its instant, and the writer
    marks it on the key picture *nearest* to that instant: two chapters less than two pictures
    apart can get the same mark, the disc then keeps one, and every chapter after it has another
    number than the one the buttons ask for. Two pictures apart, the marks always differ. The
    start of the video counts: the disc always starts a chapter there.
    """
    rate = project.disc.frame_rate
    gap_ms = 2000 * rate.denominator / rate.numerator
    marks = sorted({chapter.time_ms for chapter in title.chapters})
    if not marks:
        return []
    issues: list[Issue] = []
    if 0 < marks[0] < gap_ms:
        issues.append(
            Issue(
                Severity.ERROR,
                "title.chapters_too_close",
                tr(
                    "Le premier chapitre de « {name} » ({time}) est à moins de deux images du "
                    "début de la vidéo, où le disque commence toujours un chapitre : il "
                    "n'en resterait qu'un, et les boutons de chapitre viseraient à côté. "
                    "Placez-le à 0 ou retirez-le."
                ).format(name=title.name, time=_timecode(marks[0])),
                title_id=title.id,
            )
        )
    for first, second in pairwise(marks):
        if second - first < gap_ms:
            issues.append(
                Issue(
                    Severity.ERROR,
                    "title.chapters_too_close",
                    tr(
                        "« {name} » a deux chapitres à moins de deux images l'un de l'autre "
                        "({first} et {second}) : le disque n'en garderait qu'un, et les boutons "
                        "de chapitre viseraient à côté. Écartez-les ou retirez-en un."
                    ).format(name=title.name, first=_timecode(first), second=_timecode(second)),
                    title_id=title.id,
                )
            )
            break  # one is enough to say what to look for
    return issues


def _timecode(milliseconds: int) -> str:
    """``HH:MM:SS.mmm``, as the chapter editor writes an instant."""
    total_seconds, millis = divmod(milliseconds, 1000)
    total_minutes, seconds = divmod(total_seconds, 60)
    hours, minutes = divmod(total_minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{millis:03d}"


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
        # A title without its video yet (a slot of a template) gets its chapters with the video:
        # only "title.no_source" applies to it until then.
        if kind is ActionKind.PLAY_CHAPTER and title.source_path is not None:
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
