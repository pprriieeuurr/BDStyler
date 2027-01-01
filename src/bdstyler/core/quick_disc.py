"""A disc made from a template and videos without the editor, as the Android application makes it
and as ``bdstyler-cli new`` does: the slots of the template are filled with the videos, those left
empty removed, and the pictures, videos behind the menus, musics, texts and subtitles that are
asked for put in place of those of the template. No Qt.
"""

from __future__ import annotations

import contextlib
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from bdstyler.core.chapter_series import SeriesRemoval, apply_series_removal
from bdstyler.core.media_import import (
    Analysis,
    disc_frame_rate,
    keeping_fades,
    menu_music,
    menu_video,
)
from bdstyler.core.navigation import auto_navigation
from bdstyler.core.slots import (
    SlotRemoval,
    empty_slots,
    is_slot,
    plan_slot_removal,
    set_moments,
    thumbnail_moments,
    video_fields,
)
from bdstyler.core.standard_popup import popups_follow
from bdstyler.core.templates import Template, get_template
from bdstyler.core.tracks import subtitle_file_track
from bdstyler.core.user_templates import (
    FILE_EXTENSION,
    KEY_PREFIX,
    TemplateError,
    TemplateStore,
    UserTemplate,
    name_key,
)
from bdstyler.i18n import join_list, tr
from bdstyler.models import (
    Action,
    ActionKind,
    BackgroundKind,
    Button,
    Chapter,
    ImageElement,
    Menu,
    MenuMusic,
    Project,
    TextElement,
    Title,
)
from bdstyler.subtitle_files import read_subtitle_file
from bdstyler.subtitles import SubtitleError
from bdstyler.tasks import ToolError

__all__ = [
    "Changes",
    "MenuItem",
    "QuickDiscError",
    "absolute",
    "add_subtitles",
    "apply_changes",
    "fill_slots",
    "find_items",
    "find_menus",
    "find_template",
    "menu_texts",
    "navigate_again",
    "picture_items",
    "remove_empty_slots",
    "remove_missing_chapters",
    "set_texts",
    "shown_text",
    "text_items",
]


_Value = TypeVar("_Value")


class QuickDiscError(Exception):
    """Why a disc cannot be made as asked; the message says why, in the language of the
    interface.
    """


def absolute(path: str | Path) -> Path:
    """``path`` from the current folder, as the system reads it: a ".." after a symbolic link to a
    folder leads to the parent of where the link goes, not to what the text of the path says.
    """
    made = Path(path).absolute()
    if ".." not in made.parts:
        return made
    # Windows reads ".." as text; elsewhere the system follows the links that come before it
    return Path(os.path.abspath(made)) if sys.platform == "win32" else _followed(made)


def _followed(made: Path) -> Path:
    """``made`` resolved up to its last "..", as the system goes; the rest is kept as written."""
    end = len(made.parts) - made.parts[::-1].index("..")
    return Path(*made.parts[:end]).resolve().joinpath(*made.parts[end:])


# --------------------------------------------------------------------------- #
# The template
# --------------------------------------------------------------------------- #
def find_template(store: TemplateStore, reference: str) -> Template | UserTemplate:
    """The template that ``reference`` names: a template of BDStyler by its key ("series"), one of
    the user by its key ("user:Series"), by the path of its file (".bdtemplate", one of the store
    or not) or by its name; :class:`QuickDiscError`.
    """
    with contextlib.suppress(KeyError):
        return get_template(reference)
    unknown = QuickDiscError(
        tr("modèle « {name} » introuvable : la commande templates les nomme").format(name=reference)
    )
    try:
        if reference.startswith(KEY_PREFIX):
            return store.get(reference)
        if reference.lower().endswith(FILE_EXTENSION):
            path = absolute(reference)
            if not path.is_file():
                raise QuickDiscError(tr("Fichier introuvable : {path}").format(path=path))
            return store.at(path)
        named = [t for t in store.templates() if name_key(t.name) == name_key(reference)]
    except KeyError:
        raise unknown from None
    except TemplateError as exc:
        raise QuickDiscError(str(exc)) from exc
    if len(named) > 1:
        raise QuickDiscError(
            tr("plusieurs modèles s'appellent « {name} » : {keys}").format(
                name=reference, keys=join_list(t.key for t in named)
            )
        )
    if not named:
        raise unknown
    return named[0]


# --------------------------------------------------------------------------- #
# Its pictures and texts, and what takes their place
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class MenuItem:
    """A picture or a text of a menu, numbered as the command line names it: from 1, the pictures
    on one hand and the texts on the other, in the order of the menus and then of their elements.
    """

    number: int
    menu: Menu
    element: ImageElement | TextElement | Button


def picture_items(project: Project) -> list[MenuItem]:
    """The pictures placed on the menus (not their backgrounds)."""
    return _items(project, (ImageElement,))


def text_items(project: Project) -> list[MenuItem]:
    """The texts and the buttons of the menus."""
    return _items(project, (TextElement, Button))


def _items(project: Project, kinds: tuple[type, ...]) -> list[MenuItem]:
    found = [
        (menu, element)
        for menu in project.menus
        for element in menu.elements
        if isinstance(element, kinds)
    ]
    return [
        MenuItem(number, menu, element)  # type: ignore[arg-type]
        for number, (menu, element) in enumerate(found, start=1)
    ]


def shown_text(element: TextElement | Button | ImageElement) -> str:
    """The text of a text, the label of a button; "" for a picture."""
    if isinstance(element, Button):
        return element.label
    return element.text if isinstance(element, TextElement) else ""


def find_items(
    items: Sequence[MenuItem], reference: str, shown: Callable[[MenuItem], str]
) -> list[MenuItem]:
    """Those of ``items`` that ``reference`` names: a number (digits only) names the one of that
    number. Otherwise, or when none has it, what ``shown`` gives of them (the text, the label or
    the file name that ``templates`` lists), as it is or else without regard to capitals, names
    every one that has it; failing that, the name of an element does. Spaces do not count.
    """
    if reference.isdecimal():
        numbered = [item for item in items if item.number == int(reference)]
        if numbered:
            return numbered
    written = _spaced(reference)
    if not written:
        return []
    wanted = written.casefold()
    return (
        [item for item in items if _spaced(shown(item)) == written]
        or [item for item in items if _spaced(shown(item)).casefold() == wanted]
        or [item for item in items if _spaced(item.element.name).casefold() == wanted]
    )


def _spaced(text: str) -> str:
    return " ".join(text.split())


def find_menus(project: Project, reference: str) -> list[Menu]:
    """The menus that ``reference`` names: a number (from 1), or a name (made of digits too,
    when no menu has that number).
    """
    if reference.isdecimal() and 0 < int(reference) <= len(project.menus):
        return [project.menus[int(reference) - 1]]
    wanted = name_key(reference)
    return [menu for menu in project.menus if name_key(menu.name) == wanted]


@dataclass(frozen=True, slots=True)
class Changes:
    """What takes the place of parts of a template. A menu is named as :func:`find_menus` reads it
    ("": every menu; for a length or a fade, every menu that it can be given to), a picture or a
    text as :func:`find_items` does.
    """

    texts: Sequence[tuple[str, str]] = ()  # (reference, text or label)
    pictures: Sequence[tuple[str, Path]] = ()  # (reference, file)
    backgrounds: Sequence[tuple[str, Path]] = ()  # (menu, picture)
    musics: Sequence[tuple[str, Path]] = ()  # (menu, sound)
    lengths: Sequence[tuple[str, int]] = ()  # (menu, ms of its clip; 0: automatic)
    fades_in: Sequence[tuple[str, int]] = ()  # (menu, ms of the fade of its music)
    fades_out: Sequence[tuple[str, int]] = ()  # (menu, ms of the fade of its music)
    videos: Sequence[tuple[str, Path]] = ()  # (menu, video that plays behind it)


def apply_changes(
    project: Project,
    changes: Changes,
    *,
    linked: Mapping[Path, Path] | None = None,
    readable: Callable[[Path], bool] | None = None,
) -> list[tuple[str, tuple[str, ...]]]:
    """Makes ``changes`` to ``project``, a project just made from a template, its pictures and
    texts numbered as they are now; :class:`QuickDiscError` for a reference that names nothing,
    a picture, a text or a menu changed twice, or a file that cannot be used (``readable``:
    whether a picture can be read). ``linked``: the file that each copy of a linked picture
    stands for (:meth:`~bdstyler.core.user_templates.TemplateStore.linked_files`), by whose name
    it is named. Returns, for each text and then each picture changed, its reference and the
    identifiers of the elements that it named; then, for each menu named for a background, a
    video, a music, a length or a fade, its reference and its identifier.
    """
    linked = linked or {}
    pictures, texts = picture_items(project), text_items(project)

    def file_name(item: MenuItem) -> str:
        assert isinstance(item.element, ImageElement)
        path = item.element.path
        return "" if path is None else linked.get(path, path).name

    originals = {item.element.id: shown_text(item.element) for item in texts}
    new_texts, named_texts = _resolved(
        changes.texts, texts, lambda item: originals[item.element.id]
    )
    new_pictures, named_pictures = _resolved(changes.pictures, pictures, file_name)
    backgrounds, videos = _backgrounds(project, changes)
    musics = _by_menu(project, changes.musics)
    named_menus = dict.fromkeys(
        (reference, tuple(menu.id for menu in find_menus(project, reference)))
        for reference, _value in (
            *changes.backgrounds,
            *changes.videos,
            *changes.musics,
            *changes.lengths,
            *changes.fades_in,
            *changes.fades_out,
        )
        if reference
    )
    # every file given is checked, even one that every menu named replaces with another
    files = [path for _reference, path in (*changes.pictures, *changes.backgrounds)]
    for path in dict.fromkeys(files):
        _check(path, "image", readable)
    sounds = {path: _music(path) for path in dict.fromkeys(p for _menu, p in changes.musics)}
    lengths = {path: _video(path) for path in dict.fromkeys(p for _menu, p in changes.videos)}
    set_texts(project, new_texts)
    for menu in project.menus:
        for element in menu.elements:
            if isinstance(element, ImageElement) and element.id in new_pictures:
                element.path = new_pictures[element.id]
        if menu.id in backgrounds:
            menu.background.kind = BackgroundKind.IMAGE
            menu.background.image_path = backgrounds[menu.id]
        if menu.id in videos:
            menu.background.kind = BackgroundKind.VIDEO
            menu.background.video_path = videos[menu.id]
            menu.background.video_duration_ms = lengths[videos[menu.id]]
        if menu.id in musics:
            sound = sounds[musics[menu.id]]
            menu.music = keeping_fades(
                MenuMusic(path=sound.path, duration_ms=sound.duration_ms), menu.music
            )
    _set_motion(project, changes)  # once the musics and videos that make menus move are there
    return [*named_texts, *named_pictures, *named_menus]


def _set_motion(project: Project, changes: Changes) -> None:
    """The lengths of the menus that move or have an end action, and the fades of their music."""
    lengths = _menu_settings(
        project,
        changes.lengths,
        "--menu-length",
        applies=lambda menu: menu.moves or project.end_of_menu(menu) is not None,
        refused=tr(
            "le menu « {name} » ne s'anime pas (ni musique ni vidéo de fond) et n'a pas d'action "
            "de fin : il n'a pas de durée à choisir"
        ),
        nothing=tr(
            "aucun menu ne s'anime (ni musique ni vidéo de fond) ni n'a d'action de fin : "
            "--menu-length ne peut rien changer"
        ),
    )
    fades: dict[str, dict[str, int]] = {}
    for field, option, values in (
        ("fade_in_ms", "--fade-in", changes.fades_in),
        ("fade_out_ms", "--fade-out", changes.fades_out),
    ):
        fades[field] = _menu_settings(
            project,
            values,
            option,
            applies=lambda menu: menu.music is not None,
            refused=tr(
                "le menu « {name} » n'a pas de musique : {option} ne peut pas s'y appliquer"
            ),
            nothing=tr("aucun menu n'a de musique : {option} ne peut rien changer").format(
                option=option
            ),
        )
    for menu in project.menus:
        if menu.id in lengths:
            menu.clip_duration_ms = lengths[menu.id] or None
        for field, by_menu in fades.items():
            if menu.id in by_menu:
                assert menu.music is not None
                setattr(menu.music, field, by_menu[menu.id])


def _menu_settings(
    project: Project,
    changes: Sequence[tuple[str, int]],
    option: str,
    *,
    applies: Callable[[Menu], bool],
    refused: str,
    nothing: str,
) -> dict[str, int]:
    """The value of ``option`` for each menu it is given to, by its identifier: a menu named takes
    precedence over every menu (""), which are those that it ``applies`` to — ``nothing`` says
    that there is none —, and a menu named that it does not apply to is an error: ``refused``,
    with its ``{name}`` and the ``{option}``.
    """
    every = [value for reference, value in changes if not reference]
    if len(every) > 1:
        raise QuickDiscError(
            tr("{option} est donné deux fois pour tous les menus").format(option=option)
        )
    found: dict[str, int] = {}
    if every:
        found = {menu.id: every[0] for menu in project.menus if applies(menu)}
        if not found:
            raise QuickDiscError(nothing)
    named: dict[str, int] = {}
    for reference, value in changes:
        if not reference:
            continue
        menus = find_menus(project, reference)
        if not menus:
            raise QuickDiscError(
                tr("aucun menu « {name} » : la commande templates les nomme").format(name=reference)
            )
        for menu in menus:
            if not applies(menu):
                raise QuickDiscError(refused.format(name=menu.name, option=option))
            if menu.id in named:
                raise QuickDiscError(
                    tr("{option} est donné deux fois pour le menu « {name} »").format(
                        option=option, name=menu.name
                    )
                )
            named[menu.id] = value
    return {**found, **named}


def _resolved(
    changes: Sequence[tuple[str, _Value]],
    items: Sequence[MenuItem],
    shown: Callable[[MenuItem], str],
) -> tuple[dict[str, _Value], list[tuple[str, tuple[str, ...]]]]:
    """The new value of each element named, by its identifier; and the identifiers that each
    reference names.
    """
    found: dict[str, _Value] = {}
    targets: list[tuple[str, tuple[str, ...]]] = []
    for reference, value in changes:
        named = find_items(items, reference, shown)
        if not named:
            raise QuickDiscError(
                tr(
                    "« {name} » ne désigne rien dans les menus : la commande templates nomme les "
                    "images et les textes"
                ).format(name=reference)
            )
        for item in named:
            if item.element.id in found:
                raise QuickDiscError(tr("« {name} » est remplacé deux fois").format(name=reference))
            found[item.element.id] = value
        targets.append((reference, tuple(item.element.id for item in named)))
    return found, targets


def _backgrounds(project: Project, changes: Changes) -> tuple[dict[str, Path], dict[str, Path]]:
    """The picture and the video put behind each menu (:func:`_by_menu`): a menu named takes
    precedence over every menu, and none is given both.
    """
    pictures, videos = _by_menu(project, changes.backgrounds), _by_menu(project, changes.videos)
    named_pictures = _by_menu(project, [change for change in changes.backgrounds if change[0]])
    named_videos = _by_menu(project, [change for change in changes.videos if change[0]])
    if all(any(not menu for menu, _ in given) for given in (changes.backgrounds, changes.videos)):
        raise QuickDiscError(
            tr("une image et une vidéo sont données pour le fond de tous les menus")
        )
    for menu in project.menus:
        if menu.id in named_pictures:
            if menu.id in named_videos:
                raise QuickDiscError(
                    tr(
                        "une image et une vidéo sont données pour le fond du menu « {name} »"
                    ).format(name=menu.name)
                )
            videos.pop(menu.id, None)
        elif menu.id in named_videos:
            pictures.pop(menu.id, None)
    return pictures, videos


def _by_menu(project: Project, changes: Sequence[tuple[str, Path]]) -> dict[str, Path]:
    """The file of each menu named, by its identifier; a menu named takes precedence over every
    menu (""), and none is given two files.
    """
    every = [path for reference, path in changes if not reference]
    if len(every) > 1:
        raise QuickDiscError(
            tr("deux fichiers sont donnés pour tous les menus : {first} et {second}").format(
                first=every[0], second=every[1]
            )
        )
    if every and not project.menus:
        raise QuickDiscError(
            tr("le modèle n'a aucun menu : « {file} » ne peut pas y être placé").format(
                file=every[0]
            )
        )
    found = {menu.id: every[0] for menu in project.menus} if every else {}
    named: dict[str, Path] = {}
    for reference, path in changes:
        if not reference:
            continue
        menus = find_menus(project, reference)
        if not menus:
            raise QuickDiscError(
                tr("aucun menu « {name} » : la commande templates les nomme").format(name=reference)
            )
        for menu in menus:
            if menu.id in named:
                raise QuickDiscError(
                    tr(
                        "deux fichiers sont donnés pour le menu « {name} » : {first} et {second}"
                    ).format(name=menu.name, first=named[menu.id], second=path)
                )
            named[menu.id] = path
    return {**found, **named}


def _check(path: Path, kind: str, readable: Callable[[Path], bool] | None) -> None:
    if not path.is_file():
        raise QuickDiscError(tr("Fichier introuvable : {path}").format(path=path))
    if readable is not None and not readable(path):
        raise QuickDiscError(tr("Image illisible : {path}").format(path=path))


def _video(path: Path) -> int | None:
    """:func:`~bdstyler.core.media_import.menu_video` of a video given for a menu."""
    if not path.is_file():
        raise QuickDiscError(tr("Fichier introuvable : {path}").format(path=path))
    try:
        return menu_video(path)
    except ToolError as exc:
        raise QuickDiscError(str(exc)) from exc


def _music(path: Path) -> MenuMusic:
    if not path.is_file():
        raise QuickDiscError(tr("Fichier introuvable : {path}").format(path=path))
    try:
        return menu_music(path)
    except ToolError as exc:
        raise QuickDiscError(str(exc)) from exc


# --------------------------------------------------------------------------- #
# Its videos
# --------------------------------------------------------------------------- #
def fill_slots(
    project: Project,
    analyses: Sequence[Analysis],
    *,
    relink_series: bool = False,
    chapters: Mapping[Path, Sequence[Chapter]] | None = None,
) -> list[Title]:
    """The empty slots of ``project`` play the videos of ``analyses``, in this order; the slots
    left empty are removed, with the buttons that led to them, and so are the buttons that ask a
    video for a chapter that it does not have (:func:`remove_missing_chapters`). The disc takes
    the frame rate of the videos. ``relink_series``: see :func:`remove_empty_slots`.
    ``chapters``: chapters of some of the videos, by the path of the video, instead of those of
    the file (:func:`video_fields`). Returns the titles filled; ``ValueError`` without any video,
    or for more videos than there are slots.
    """
    slots = empty_slots(project)
    if not analyses or len(analyses) > len(slots):
        raise ValueError(f"{len(slots)} videos at most, not {len(analyses)}")
    filled = slots[: len(analyses)]
    with popups_follow(project):
        for slot, analysis in zip(filled, analyses, strict=True):
            fields = video_fields(project, slot, analysis, (chapters or {}).get(analysis.path))
            set_moments(project, thumbnail_moments(project, slot, fields))
            for name, value in fields.items():
                setattr(slot, name, value)
        remove_empty_slots(project, relink_series=relink_series)
    remove_missing_chapters(project)
    project.disc.frame_rate = disc_frame_rate(analyses, project.disc.video_format)
    return filled


def add_subtitles(title: Title, paths: Sequence[Path]) -> None:
    """Adds the subtitle files ``paths`` to ``title``, as "Add a subtitle file" does;
    :class:`QuickDiscError` for a file that holds no subtitle.
    """
    for path in paths:
        if not path.is_file():
            raise QuickDiscError(tr("Fichier introuvable : {path}").format(path=path))
        try:
            read_subtitle_file(path)  # its suffix, its encoding, at least one subtitle
        except SubtitleError as exc:
            raise QuickDiscError(str(exc)) from exc
        if path not in {track.path for track in title.subtitle_tracks}:
            title.subtitle_tracks.append(subtitle_file_track(path))


def remove_empty_slots(project: Project, *, relink_series: bool = False) -> None:
    """The titles without a video and the buttons that led to them are removed, as by "Remove
    the empty slots" of the desktop application (``gui.operations.remove_empty_slots``): what went
    on to a removed title goes on to what followed it, the pages left without any of their videos
    go too, with the buttons that showed them (those that also choose a track show the main menu
    instead, :func:`~bdstyler.core.slots.plan_slot_removal`), and the menus that lost buttons get
    their navigation computed again. ``relink_series``: the chapter pages of an empty slot that
    are part of a series go too, and the pages around them are joined.
    """
    with popups_follow(project):
        _remove(project, plan_slot_removal(project, relink_series=relink_series))


def _remove(project: Project, removal: SlotRemoval) -> None:
    joined = SeriesRemoval(
        edits=tuple(removal.relinks),
        top_menu_id=removal.top_menu_id,
        top_menu_end=removal.top_menu_end,
    )
    apply_series_removal(project, joined)
    for menu_id, button_ids in removal.buttons.items():
        menu = _menu(project, menu_id)
        gone = set(button_ids)
        menu.elements = [element for element in menu.elements if element.id not in gone]
        if menu.default_button_id in gone:
            menu.default_button_id = None
    for menu_id, button_id in removal.thumbnails:
        button = _menu(project, menu_id).get_button(button_id)
        if button is not None:
            button.thumbnail_title_id = None
    for (menu_id, button_id), actions in removal.actions.items():
        button = _menu(project, menu_id).get_button(button_id)
        if button is not None:
            button.actions = actions
    for title_id, action in removal.end_actions.items():
        title = project.get_title(title_id)
        if title is not None:
            title.end_action = action
    for menu_id, ending in removal.menu_end_actions.items():
        _menu(project, menu_id).end_action = ending
    if removal.first_play is not None:
        project.first_play = removal.first_play
    for title_id in removal.titles:
        project.remove_title(title_id)
    project.menus = [menu for menu in project.menus if menu.id not in removal.menus]
    if project.top_menu_id in removal.menus:
        project.top_menu_id = project.menus[0].id if project.menus else None
    for menu_id in removal.buttons:
        navigate_again(_menu(project, menu_id))


def remove_missing_chapters(project: Project) -> None:
    """The buttons that ask a video for a chapter that it does not have are removed, and the menus
    that lose some get their navigation computed again. So is the end of a menu
    (``Menu.end_action``) that asks for one, which only a file written by hand holds.

    A chapter menu of a template gets as many chapters as it has buttons, spread over a video
    without any (``core.slots.video_fields``), unless the video is too short for them (a second
    each at least); the chapters of a video that has some are kept, even fewer than the buttons.
    The desktop application then points at the buttons left over, for the user to remove them:
    a disc made without the editor would be refused.
    """
    chapters = {
        title.id: max(1, len(title.chapters))  # a title without chapters has its start
        for title in project.titles
        if not is_slot(title)
    }

    def asks_too_much(action: Action) -> bool:
        number = action.chapter_number
        return action.kind is ActionKind.PLAY_CHAPTER and number > chapters.get(
            action.title_id or "", number
        )

    for menu in project.menus:
        if menu.end_action is not None and asks_too_much(menu.end_action):
            menu.end_action = None
        gone = {button.id for button in menu.buttons() if any(map(asks_too_much, button.actions))}
        if gone:
            menu.elements = [element for element in menu.elements if element.id not in gone]
            if menu.default_button_id in gone:
                menu.default_button_id = None
            navigate_again(menu)


def navigate_again(menu: Menu) -> None:
    """The navigation of the buttons left in ``menu``, computed again; without a default button,
    the first one is selected.
    """
    for button_id, navigation in auto_navigation(menu.buttons()).items():
        button = menu.get_button(button_id)
        if button is not None:
            button.navigation = navigation


# --------------------------------------------------------------------------- #
# Its texts
# --------------------------------------------------------------------------- #
def menu_texts(project: Project) -> list[dict[str, str]]:
    """The texts of the menus and the labels of their buttons, menu after menu."""
    return [
        {
            "id": item.element.id,
            "menu": item.menu.name,
            "kind": "button" if isinstance(item.element, Button) else "text",
            "text": shown_text(item.element),
        }
        for item in text_items(project)
    ]


def set_texts(project: Project, texts: Mapping[str, str]) -> None:
    """Gives the elements named in ``texts`` (by identifier) their text or their label; such a
    text of its own no longer follows the name of a video.
    """
    for menu in project.menus:
        for element in menu.elements:
            text = texts.get(element.id)
            if text is None:
                continue
            if isinstance(element, Button):
                element.label = text
            elif isinstance(element, TextElement):
                element.text = text
            else:
                continue
            element.name_title_id = None


def _menu(project: Project, menu_id: str) -> Menu:
    menu = project.find_menu(menu_id)
    assert menu is not None, menu_id
    return menu
