"""Readable texts describing the actions (tooltips, list of actions, status bar), and the chapters
and tracks of a title, by the numbers that the actions give them. The desktop editor
(``bdstyler.gui.descriptions``) and the simulation of the Android editor say them. Nothing here
knows Qt.
"""

from __future__ import annotations

from bdstyler.bdmv.audio_chain import layout_name
from bdstyler.bdmv.plan import (
    MAX_AUDIO_TRACKS,
    MAX_SUBTITLE_TRACKS,
    SubtitleSource,
    audio_plan_for,
    subtitle_source_for,
)
from bdstyler.core.languages import language_label
from bdstyler.core.pipeline import format_duration
from bdstyler.core.tracks import disc_numbers
from bdstyler.i18n import tr, trn
from bdstyler.models import Action, ActionKind, Project, Title

__all__ = [
    "chapter_choices",
    "describe_action",
    "describe_actions",
    "sound_choices",
    "start_mark",
    "subtitle_choices",
]

#: Titles that the words of a list to play in turn name; the others are counted.
_NAMED = 3


def describe_action(project: Project, action: Action, owner: Title | None = None) -> str:
    """Short, translatable, plain-language sentence, e.g. ``Play title "Film"``.

    ``owner``: the title whose pop-up menu has the button. Its tracks are then known by more than
    their numbers, and to do nothing is to close that menu, as every button of it does.
    """
    kind = action.kind
    if kind is ActionKind.NONE:
        return tr("Aucune action") if owner is None else tr("Fermer le menu")
    if kind is ActionKind.JUMP_TITLE:
        title = project.get_title(action.title_id)
        return (
            tr("Lire le titre « {name} »").format(name=title.name)
            if title
            else tr("Lire un titre (introuvable)")
        )
    if kind is ActionKind.PLAY_TITLES:
        return _in_turn(project, action.title_ids)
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
    if kind is ActionKind.RESUME:
        return tr("Reprendre la lecture")
    if kind is ActionKind.PLAY_CHAPTER:
        title = project.get_title(action.title_id)
        name = tr("« {name} »").format(name=title.name) if title else tr("(titre introuvable)")
        return tr("Lire {name} au chapitre {chapter_number}").format(
            name=name, chapter_number=action.chapter_number
        )
    number = action.stream_number
    if action.language is not None:
        text = (
            tr("Choisir la piste audio : {language}")
            if kind is ActionKind.SET_AUDIO
            else tr("Choisir les sous-titres : {language}")
        )
        return text.format(language=_language(action.language))
    if kind is ActionKind.SET_AUDIO:
        names = dict(sound_choices(project, owner)) if owner is not None else {}
        return tr("Choisir la piste audio {stream_number}").format(
            stream_number=names.get(number or 0, number or "?")
        )
    if number is None:
        return tr("Désactiver les sous-titres")
    names = dict(subtitle_choices(project, owner)) if owner is not None else {}
    return tr("Choisir les sous-titres {stream_number}").format(
        stream_number=names.get(number, number)
    )


def _in_turn(project: Project, title_ids: list[str]) -> str:
    """The titles played one after the other, in words: the first ones by name."""
    if not title_ids:
        return tr("Lire des titres à la suite (aucun)")
    names = []
    for title_id in title_ids[:_NAMED]:
        title = project.get_title(title_id)
        name = tr("« {name} »").format(name=title.name) if title else tr("(titre introuvable)")
        names.append(name)
    listed = ", ".join(names)
    if (more := len(title_ids) - _NAMED) > 0:
        text = trn("{titles} et {count} autre", "{titles} et {count} autres", more)
        listed = text.format(titles=listed, count=more)
    return tr("Lire à la suite : {titles}").format(titles=listed)


def describe_actions(project: Project, actions: list[Action], owner: Title | None = None) -> str:
    """The actions of a button, in their order; ``owner`` as for :func:`describe_action`."""
    if not actions:
        return describe_action(project, Action(), owner)
    return tr(" puis ").join(describe_action(project, action, owner) for action in actions)


# --------------------------------------------------------------------------- #
# What the actions number
# --------------------------------------------------------------------------- #
def chapter_choices(title: Title) -> list[tuple[int, str]]:
    """The chapters of ``title``, by the numbers of the actions: number, name, instant."""
    return [
        (number, _choice(number, chapter.name, format_duration(chapter.time_ms / 1000)))
        for number, chapter in enumerate(title.sorted_chapters(), 1)
    ]


def sound_choices(project: Project, title: Title) -> list[tuple[int, str]]:
    """The sound tracks that ``title`` has on the disc, by their numbers there: number, language,
    channels — those of the disc, which has fewer than the file of a sound that is converted."""
    streams = {s.index: s for s in title.media.audio} if title.media is not None else {}
    numbers = disc_numbers(title.audio_tracks)
    choices: list[tuple[int, str]] = []
    for track in title.audio_tracks:
        index = track.stream_index
        if (number := numbers.get(index)) is None or number > MAX_AUDIO_TRACKS:
            continue
        channels = ""
        if (stream := streams.get(index)) is not None:
            louder = project.disc.normalize_loudness
            plan = audio_plan_for(
                stream,
                track.language,
                index,
                mode=track.audio_mode,
                normalize=louder,
                avchd=project.disc.disc_type.avchd,
            )
            channels = layout_name(plan.channels)
        choices.append((number, _choice(number, _language(track.language), channels)))
    return choices


def subtitle_choices(project: Project, title: Title) -> list[tuple[int, str]]:
    """The subtitle tracks that ``title`` has on the disc, by their numbers there: number,
    language, whether they are forced. A checked track that the disc cannot take has none."""
    frame = project.disc.video_format.size
    choices: list[tuple[int, str]] = []
    for track in title.subtitle_tracks:
        source = subtitle_source_for(track, title.media, frame) if track.enabled else None
        if source is None or len(choices) == MAX_SUBTITLE_TRACKS:
            continue
        forced = track.forced
        if source is SubtitleSource.PGS and title.media is not None:
            # a copied track keeps the flags of its own pictures, as the file says
            forced = any(s.forced for s in title.media.subtitles if s.index == track.stream_index)
        number = len(choices) + 1
        facts = _language(track.language), tr("forcés") if forced else ""
        choices.append((number, _choice(number, *facts)))
    return choices


def _choice(number: int, *facts: str) -> str:
    return " · ".join([str(number), *(fact for fact in facts if fact)])


def _language(code: str) -> str:
    """The language as the buttons of the menus write it, or its code when it has no name."""
    return language_label(code) or code


def start_mark() -> str:
    """What the lists of the project say of the title, or of the menu, where the disc starts."""
    return tr("démarre le disque")
