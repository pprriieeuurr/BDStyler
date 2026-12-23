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

from bdstyler.i18n import join_list, tr, trn

from .action import Action, ActionKind
from .button import Button
from .chapter_pages import pages_of, staleness
from .menu import Menu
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
    issues.extend(_check_chapter_pages(project))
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
    disc_resolution = project.disc.menu_resolution
    if menu.resolution is not disc_resolution:
        # One video format for the whole disc (bdmvkit writes one): every menu has its size.
        width, height = menu.size
        disc_width, disc_height = disc_resolution.size
        issues.append(
            Issue(
                Severity.ERROR,
                "menu.resolution_mismatch",
                tr(
                    "Le menu « {name} » est en {width} × {height}, le disque en {disc_width} × "
                    "{disc_height} : convertissez-le au format du disque (ses éléments sont "
                    "déplacés et redimensionnés)."
                ).format(
                    name=menu.name,
                    width=width,
                    height=height,
                    disc_width=disc_width,
                    disc_height=disc_height,
                ),
                menu.id,
            )
        )
    bounds = menu.bounds
    for element in menu.elements:
        label = element.name or type(element).__name__
        if not element.in_frame(element.rect, bounds):
            # The objects of an IG stream must fit in the graphics plane: the box of a button, of
            # a text and of an image lies inside the frame. A shape is only painted into the
            # background picture, and may go beyond the frame, where it is cut: it is refused
            # when it is wholly outside, whatever its angle (``ShapeElement.in_frame``).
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


def _check_chapter_pages(project: Project) -> list[Issue]:
    """The pages that BDStyler generated for a title no longer list exactly its chapters.

    One warning for each title, on its first page. It is not said for a title that has no video
    yet (a slot of a template: the chapters come with the video, and the update then brings the
    pages right), nor for a title that is gone (``action.target_missing`` says it).
    """
    issues: list[Issue] = []
    for title in project.titles:
        pages = pages_of(project, title.id)
        if not pages or title.source_path is None:
            continue
        stale = staleness(project, title)
        if not stale:
            continue
        what = []
        if stale.missing:
            what.append(
                trn(
                    "{count} chapitre sans bouton",
                    "{count} chapitres sans bouton",
                    len(stale.missing),
                ).format(count=len(stale.missing))
            )
        if stale.surplus:
            what.append(
                trn(
                    "{count} bouton pour un chapitre qui n'existe plus",
                    "{count} boutons pour des chapitres qui n'existent plus",
                    stale.surplus,
                ).format(count=stale.surplus)
            )
        if stale.from_start_missing:
            what.append(tr("le bouton « Depuis le début » manque"))
        if stale.from_start_surplus:
            what.append(tr("un bouton « Depuis le début » est en trop"))
        if stale.renamed:
            what.append(
                trn(
                    "{count} bouton ne porte plus le nom de son chapitre",
                    "{count} boutons ne portent plus le nom de leur chapitre",
                    len(stale.renamed),
                ).format(count=len(stale.renamed))
            )
        message = tr(
            "Menu « {menu} » : les chapitres de « {title} » ont changé depuis la création du menu "
            "de chapitres ({what}). Mettre à jour le menu de chapitres."
        ).format(menu=pages[0].name, title=title.name, what=join_list(what))
        issues.append(
            Issue(Severity.WARNING, "menu.chapters_stale", message, pages[0].id, None, title.id)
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
    if button.thumbnail_title_id is not None:
        issues.extend(_check_thumbnail(project, menu, button, button.thumbnail_title_id))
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


def _check_thumbnail(project: Project, menu: Menu, button: Button, title_id: str) -> list[Issue]:
    """The video thumbnail of a button: its title is still there, and the instant is in it.

    An instant at or past the end of a title whose duration is known is a warning, not an error:
    the disc shows the last picture of the video (``core.thumbnails``). The duration is unknown
    until the video is analysed (``None``, or ``0`` when the analysis found none), and a slot
    waiting for its video has none: neither is judged, as for the chapters. Nor is a hidden
    button: its picture is neither extracted nor burned, so it has nothing to be told about.
    """
    title = project.get_title(title_id)
    if title is None:
        return [
            Issue(
                Severity.ERROR,
                "button.thumbnail_title_missing",
                tr("La vignette de « {label} » référence un titre supprimé.").format(
                    label=button.label
                ),
                menu.id,
                button.id,
            )
        ]
    duration = title.duration_ms
    if (
        not button.visible
        or title.source_path is None
        or not duration
        or button.thumbnail_time_ms < duration
    ):
        return []
    return [
        Issue(
            Severity.WARNING,
            "button.thumbnail_beyond_end",
            tr(
                "Le moment de la vignette de « {label} » est à la fin du titre « {title} » "
                "ou après ({time} pour {duration}) : la dernière image sera gravée."
            ).format(
                label=button.label,
                title=title.name,
                time=_timecode(button.thumbnail_time_ms),
                duration=_timecode(duration),
            ),
            menu.id,
            button.id,
        )
    ]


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
