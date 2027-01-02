"""Consistency checks of a project, independent of the interface.

Each issue is an :class:`Issue` carrying a stable code (testable, translatable), a level
(blocking error or warning) and the location of the object concerned. The compliance of the
*media* (resolution, frame rate, codecs) belongs to ``bdstyler.bdmv.compliance``; here only
the structure of the project is checked.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from itertools import pairwise

from bdstyler.i18n import format_decimal, join_list, tr, trn

from .action import Action, ActionKind
from .button import Button
from .chapter_pages import pages_of, staleness
from .elements import ImageElement, TextElement
from .enums import SlideTransition
from .menu import CLIP_MS_MAX, CLIP_MS_MIN, END_ACTION_KINDS, FADE_MS_MAX, Menu, MenuElement
from .project import Project
from .slideshow import MAX_SLIDES, MAX_TRANSITION_MS, MIN_SLIDE_MS, MIN_TRANSITION_MS
from .title import Title

#: The least width and height of a picture of a menu, in pixels: what the authoring tools of the
#: format accept (``bdstyler.bdmv.popup_stream`` cuts none that is smaller).
_LEAST_PICTURE = 8
#: The pixels that the pictures of the buttons of a menu take once decoded, three states each, that
#: a player is taken to hold: the limit of the pop-up menus
#: (``bdstyler.bdmv.popup_stream.MAX_DECODED``), asked too of a menu of the disc whose labels are
#: apart from their video pictures, which makes their pictures large.
_MAX_DECODED = 16 * 1024 * 1024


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
def popup_name(title: Title) -> str:
    """How the messages call the pop-up menu of a title: by its title, not by a name of its own."""
    return tr("Menu pop-up de « {title} »").format(title=title.name)


def in_popup(issue: Issue, title: Title) -> Issue:
    """``issue``, about something of the pop-up menu of ``title``, whose message says so: the menus
    that BDStyler makes for the titles of a disc have the same buttons, and a message that names one
    of them would not tell which.
    """
    popup = popup_name(title)
    named = issue.message.startswith(popup)
    message = issue.message if named else f"{popup} — {issue.message}"
    return replace(issue, message=message, title_id=title.id)


def _check_menu(project: Project, menu: Menu, owner: Title | None = None) -> list[Issue]:
    """The checks of a menu of the disc, or of the pop-up menu of the title ``owner``."""
    issues: list[Issue] = []
    popup = popup_name(owner) if owner is not None else None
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
    if not buttons and owner is None:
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
                tr("Le bouton par défaut de « {name} » n'existe plus.").format(name=menu.name)
                if popup is None
                else tr("{popup} : son bouton par défaut n'existe plus.").format(popup=popup),
                menu.id,
            )
        )
    if owner is None:
        issues.extend(_check_motion(menu))
        issues.extend(_check_labels_apart(menu))
        issues.extend(_check_end_action(project, menu))
    disc_resolution = project.disc.menu_resolution
    if menu.resolution is not disc_resolution:
        # One video format for the whole disc (bdmvkit writes one): every menu has its size.
        width, height = menu.size
        disc_width, disc_height = disc_resolution.size
        text = (
            tr(
                "Le menu « {name} » est en {width} × {height}, le disque en {disc_width} × "
                "{disc_height} : convertissez-le au format du disque (ses éléments sont "
                "déplacés et redimensionnés)."
            )
            if popup is None
            else tr(
                "{name} : il est en {width} × {height}, le disque en {disc_width} × "
                "{disc_height} ; convertissez-le au format du disque (ses éléments sont "
                "déplacés et redimensionnés)."
            )
        )
        issues.append(
            Issue(
                Severity.ERROR,
                "menu.resolution_mismatch",
                text.format(
                    name=popup or menu.name,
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
        label = _called(element)
        if not element.in_frame(element.rect, bounds):
            # The objects of an IG stream must fit in the graphics plane: the box of a button, of
            # a text and of an image lies inside the frame. A shape is only painted into the
            # background picture, and may go beyond the frame, where it is cut: it is refused
            # when it is wholly outside, whatever its angle (``ShapeElement.in_frame``).
            text = (
                tr("« {label} » dépasse du cadre {width}×{height} du menu « {name} ».")
                if popup is None
                else tr("{name} : « {label} » dépasse du cadre {width}×{height}.")
            )
            issues.append(
                Issue(
                    Severity.ERROR,
                    "element.outside",
                    text.format(
                        label=label,
                        width=bounds.width,
                        height=bounds.height,
                        name=popup or menu.name,
                    ),
                    menu.id,
                    element.id,
                )
            )
    button_ids = {button.id for button in buttons}
    for button in buttons:
        issues.extend(_check_button(project, menu, button, button_ids, owner))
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
    if popup is not None:
        issues.extend(_check_overlaps(menu, popup))
        issues.extend(_check_small_buttons(menu, popup))
    return issues


def _check_end_action(project: Project, menu: Menu) -> list[Issue]:
    """What the disc does once the menu has been shown for its length: a target that exists, and
    a kind that the end of a menu can have. The disc is written without another kind, which only a
    file written by hand holds. The action of a pop-up menu is not used, and not checked.
    """
    action = menu.end_action
    if action is None:
        return []
    where = tr("Fin du menu « {name} »").format(name=menu.name)
    if action.kind not in END_ACTION_KINDS:
        message = tr(
            "{where} : un menu ne peut qu'arrêter la lecture, lire un titre ou aller à un menu : "
            "le disque est écrit sans cette action."
        )
        return [
            Issue(
                Severity.WARNING,
                "menu.end_action_ignored",
                message.format(where=where),
                menu.id,
            )
        ]
    return _check_action(project, action, where=where, menu_id=menu.id)


def _check_motion(menu: Menu) -> list[Issue]:
    """The length of the clip of a menu that moves, which is also how long a still menu with an
    end action is shown, and the fades of its music, within the limits that the editor offers (a
    file written by hand may hold anything).
    """
    issues: list[Issue] = []
    length = menu.clip_duration_ms
    if length is not None and not CLIP_MS_MIN <= length <= CLIP_MS_MAX:
        message = tr("Menu « {name} » : sa durée doit aller de 1 seconde à 1 heure.")
        issues.append(
            Issue(Severity.ERROR, "menu.duration_invalid", message.format(name=menu.name), menu.id)
        )
    music = menu.music
    if music is not None and not (
        0 <= music.fade_in_ms <= FADE_MS_MAX and 0 <= music.fade_out_ms <= FADE_MS_MAX
    ):
        message = tr("Menu « {name} » : les fondus de sa musique doivent durer de 0 à 60 secondes.")
        issues.append(
            Issue(Severity.ERROR, "menu.fade_invalid", message.format(name=menu.name), menu.id)
        )
    return issues


def _check_labels_apart(menu: Menu) -> list[Issue]:
    """The buttons of a menu of the disc whose label is apart from their video picture: the
    pictures of such a button hold both, so that it must cover no other button, and all the
    pictures of the menu must fit the memory of a player. A menu without such a button, which
    every menu was before 2.8.0, is asked nothing.
    """
    shown = [button for button in menu.buttons() if button.visible]
    apart = [button for button in shown if button.active_label() is not None]
    if not apart:
        return []
    issues: list[Issue] = []
    reported: set[frozenset[str]] = set()
    for button in apart:
        footprint = button.footprint()
        other = next(
            (
                each
                for each in shown
                if each.id != button.id
                and footprint.intersects(each.footprint())
                and frozenset((button.id, each.id)) not in reported
            ),
            None,
        )
        if other is None:
            continue
        reported.add(frozenset((button.id, other.id)))
        message = tr(
            "Menu « {name} » : la zone du bouton « {first} », qui réunit son image et son texte "
            "séparé, chevauche le bouton « {second} » ; écartez-les."
        )
        issues.append(
            Issue(
                Severity.ERROR,
                "button.label_overlap",
                message.format(name=menu.name, first=button.label, second=other.label),
                menu.id,
                button.id,
            )
        )
    pixels = 3 * sum(each.footprint().width * each.footprint().height for each in shown)
    if pixels > _MAX_DECODED:
        message = tr(
            "Menu « {name} » : avec des textes séparés de leur image, les images de ses boutons "
            "sont trop grandes pour la mémoire d'une platine ({most} millions de pixels au plus, "
            "en comptant les trois états de chaque bouton) ; rapprochez les textes de leur image "
            "ou réduisez les textes."
        )
        issues.append(
            Issue(
                Severity.ERROR,
                "menu.pictures_too_large",
                message.format(name=menu.name, most=_MAX_DECODED // 1_000_000),
                menu.id,
            )
        )
    return issues


def _called(element: MenuElement) -> str:
    """What a message calls an element: its name or, without one, what it shows, as the lists of
    the window do."""
    shown = ""
    if isinstance(element, Button):
        shown = element.label
    elif isinstance(element, TextElement):
        shown = next((line for line in element.text.splitlines() if line.strip()), "")
    elif isinstance(element, ImageElement) and element.path is not None:
        shown = element.path.name
    return element.name or shown.strip() or type(element).__name__


def _check_overlaps(menu: Menu, popup: str) -> list[Issue]:
    """The buttons of a pop-up menu that cover another one: everything that such a menu shows is
    on the screen at the same time, each picture in a place of its own, and two of them on the
    same place would erase each other. At most one issue for a button.
    """
    issues: list[Issue] = []
    shown = [button for button in menu.buttons() if button.visible]
    for position, button in enumerate(shown):
        area = button.footprint()
        under = next((b for b in shown[:position] if b.footprint().intersects(area)), None)
        if under is not None:
            if under.active_label() is None and button.active_label() is None:
                message = tr(
                    "{popup} : les boutons « {first} » et « {second} » se chevauchent ; le "
                    "format des disques ne le permet pas, écartez-les."
                )
            else:
                message = tr(
                    "{popup} : les boutons « {first} » et « {second} » se chevauchent (la zone "
                    "d'un bouton au texte séparé réunit son image et son texte) ; le format des "
                    "disques ne le permet pas, écartez-les."
                )
            issues.append(
                Issue(
                    Severity.ERROR,
                    "popup.buttons_overlap",
                    message.format(popup=popup, first=under.label, second=button.label),
                    menu.id,
                    button.id,
                )
            )
    return issues


def _check_small_buttons(menu: Menu, popup: str) -> list[Issue]:
    """The buttons of a pop-up menu whose pictures are less than 8 pixels wide or high: they are
    written as they are, and some decoders are said to take none that small.
    """
    return [
        Issue(
            Severity.WARNING,
            "popup.button_small",
            tr(
                "{popup} : le bouton « {label} » fait {width} × {height} pixels ; une platine "
                "peut ne pas afficher une image de moins de {least} × {least}."
            ).format(
                popup=popup,
                label=button.label,
                width=area.width,
                height=area.height,
                least=_LEAST_PICTURE,
            ),
            menu.id,
            button.id,
        )
        for button, area in ((each, each.footprint()) for each in menu.buttons() if each.visible)
        if min(area.width, area.height) < _LEAST_PICTURE
    ]


def _check_chapter_pages(project: Project) -> list[Issue]:
    """The pages that BDStyler generated for a title no longer list exactly its chapters.

    One warning for each title, on its first page. It is not said for a title that has no video
    yet (a slot of a template: the chapters come with the video, and the update then brings the
    pages right), nor for a title that is gone (``action.target_missing`` says it).
    """
    issues: list[Issue] = []
    for title in project.titles:
        pages = pages_of(project, title.id)
        if not pages or _is_slot(title):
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
    project: Project, menu: Menu, button: Button, button_ids: set[str], owner: Title | None
) -> list[Issue]:
    """The checks of a button of a menu of the disc, or of the pop-up menu of the title
    ``owner``.
    """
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
        if owner is None:
            issues.extend(_check_thumbnail(project, menu, button, button.thumbnail_title_id))
        elif button.visible:  # a hidden one is not burned: there is nothing to tell
            issues.append(_thumbnail_not_shown(menu, button))
    for action in button.actions:
        issues.extend(
            _check_action(
                project,
                action,
                where=tr("Bouton « {label} »").format(label=button.label),
                menu_id=menu.id,
                element_id=button.id,
                on_button=True,
                on_popup=owner is not None,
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
    if not button.visible or _is_slot(title) or not duration or button.thumbnail_time_ms < duration:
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


def _thumbnail_not_shown(menu: Menu, button: Button) -> Issue:
    """A button of a pop-up menu that asks for the picture of a video: there is no background to
    show it in, so the play sign is burned in its place, whatever the title and the instant
    (``in_popup`` adds the name of the menu).
    """
    return Issue(
        Severity.WARNING,
        "popup.button_thumbnail",
        tr(
            "La vignette de « {label} » n'est pas montrée dans un menu pop-up : le signe de "
            "lecture sera gravé à sa place."
        ).format(label=button.label),
        menu.id,
        button.id,
    )


def _is_slot(title: Title) -> bool:
    """A title that waits for its video (``core.slots.is_slot``): no video, no slideshow."""
    return title.source_path is None and title.slideshow is None


def _check_slideshow(title: Title) -> list[Issue]:
    """The checks of the slideshow of a title (none for a title that plays a video)."""
    show = title.slideshow
    if show is None:
        return []
    name = title.name

    def issue(severity: Severity, code: str, message: str) -> Issue:
        return Issue(severity, code, message, title_id=title.id)

    issues: list[Issue] = []
    if title.source_path is not None:
        message = tr(
            "« {name} » a à la fois une vidéo et un diaporama : retirez l'un des deux."
        ).format(name=name)
        issues.append(issue(Severity.ERROR, "title.source_and_slideshow", message))
    if not show.slides:
        message = tr(
            "« {name} » : le diaporama n'a aucune photo. Ajoutez-en ou retirez ce titre."
        ).format(name=name)
        issues.append(issue(Severity.WARNING, "title.slideshow_empty", message))
    if len(show.slides) > MAX_SLIDES:
        message = tr("« {name} » : le diaporama a {found} photos, {limit} au plus.").format(
            name=name, found=len(show.slides), limit=MAX_SLIDES
        )
        issues.append(issue(Severity.ERROR, "title.slideshow_too_long", message))
    if show.transition is SlideTransition.FADE and not (
        MIN_TRANSITION_MS <= show.transition_ms <= MAX_TRANSITION_MS
    ):
        message = tr("« {name} » : un fondu du diaporama doit durer de {low} à {high} s.").format(
            name=name, low=_seconds(MIN_TRANSITION_MS), high=_seconds(MAX_TRANSITION_MS)
        )
        issues.append(issue(Severity.ERROR, "title.slideshow_transition", message))
    # a photo is on screen for its fades and for itself: at least as long as the two fades
    least = max(MIN_SLIDE_MS, 2 * show.fade_ms)
    for number, slide in enumerate(show.slides, start=1):
        if slide.duration_ms < least:
            message = tr(
                "« {name} » : la photo {number} reste {seconds} s à l'écran, moins que le "
                "minimum de {least} s."
            ).format(
                name=name,
                number=number,
                seconds=_seconds(slide.duration_ms),
                least=_seconds(least),
            )
            issues.append(issue(Severity.ERROR, "title.slide_too_short", message))
            break  # one is enough to say what to look for
    return issues


def _seconds(milliseconds: int) -> str:
    """A duration in seconds, as the messages of the slideshows write it: "5", "0,2"."""
    decimals = 0 if milliseconds % 1000 == 0 else 1
    return format_decimal(milliseconds / 1000, decimals)


def _check_title(project: Project, title: Title) -> list[Issue]:
    issues: list[Issue] = []
    issues.extend(_check_slideshow(title))
    if _is_slot(title):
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
    if title.popup is not None:
        issues.extend(
            in_popup(issue, title) for issue in _check_menu(project, title.popup, owner=title)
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
    on_button: bool = False,
    on_popup: bool = False,
) -> list[Issue]:
    """The problems of ``action``; ``where`` says what has it, ``on_button`` that it is a
    button, which alone can play several titles one after the other, and ``on_popup`` that the
    button is of a pop-up menu: only a button of a menu of the disc can resume a video.
    """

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
        if kind is ActionKind.PLAY_CHAPTER and not _is_slot(title):
            show = title.slideshow  # a chapter a photo, as the plan counts them
            chapter_count = max(1, len(title.chapters if show is None else show.slides))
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
    elif kind in (ActionKind.SET_AUDIO, ActionKind.SET_SUBTITLE) and action.language is not None:
        if action.stream_number is not None:
            text = tr("un numéro de piste et une langue à la fois : gardez l'un des deux.")
            return error("action.stream_invalid", text)
        code = action.language.strip().lower()
        if len(code) not in (2, 3) or not (code.isascii() and code.isalpha()) or code == "und":
            text = tr("« {code} » ne désigne aucune langue (ISO 639-2 : « fre », « eng »…).")
            return error("action.language_invalid", text.format(code=action.language))
    elif kind is ActionKind.SET_AUDIO and action.stream_number is None:
        return error("action.stream_invalid", tr("numéro de piste audio manquant."))
    elif kind is ActionKind.PLAY_TITLES:
        if not on_button:
            return error(
                "action.titles_not_allowed",
                tr("plusieurs titres à la suite ne se lancent que depuis un bouton."),
            )
        if not action.title_ids:
            text = tr("aucun titre à lire : choisissez-en au moins un.")
            return error("action.titles_empty", text)
        seen: set[str] = set()
        for each in action.title_ids:
            listed = project.get_title(each)
            if listed is None:
                return error("action.target_missing", tr("un des titres à lire n'existe pas."))
            if each in seen:
                text = tr("« {name} » est deux fois dans la liste des titres à lire.")
                return error("action.titles_repeated", text.format(name=listed.name))
            seen.add(each)
    elif kind is ActionKind.RESUME and (not on_button or on_popup):
        text = tr("la lecture ne se reprend que depuis un bouton d'un menu du disque.")
        return error("action.resume_not_allowed", text)
    return []
