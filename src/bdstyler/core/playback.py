"""Playback of a disc as a player runs it: the simulation mode of the editor.

A :class:`Player` plays a :class:`~bdstyler.bdmv.plan.DiscPlan` — what the disc will do — with
neither picture nor sound: its menus and their buttons, its movies chapter by chapter, what
follows the end of each one, the audio and subtitle tracks chosen, the "Top Menu" key of the
remote. It knows nothing of Qt: the menu scene shows its state (``gui/menu_editor/scene.py``)
and the main window gives it the keys. Its words are made here, as those of the diagnosis are.

It follows the commands that ``bdmvkit`` writes (``bdmvkit.nav``), as BDStyler completes them
(:mod:`bdstyler.bdmv.stream_memory`):

* a button sets its audio and subtitle tracks, then makes its one jump, or stays in its menu;
* the audio track stays the last one chosen: every movie started afterwards plays it, if it has
  it;
* the subtitles that a button chose are kept the same way: every movie started afterwards shows
  that track, if it has it ("none": shows no subtitles);
* otherwise a movie starts with its own subtitles (its track "at start", or none), unless the
  button that started it chose its tracks;
* at its end, a movie goes where its end action says, or the playback stops;
* "Top Menu" shows the main menu from anywhere (on a disc without a menu: the first movie).

The plan is that of the disc (:func:`~bdstyler.bdmv.plan.compile_project`), its slots
included (``slots=True``): a title of a template still without its video plays as a movie of a
single chapter. A movie is played chapter by chapter, without a clock: the keys go to the next or
the previous chapter, or to its end. The words say what the disc asks; what a given player makes
of it is not simulated.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum

from bdstyler.bdmv.plan import Destination, DestinationKind, DiscPlan, MenuPlan, TitlePlan
from bdstyler.core.pipeline import format_duration
from bdstyler.i18n import tr, trn

__all__ = [
    "Playback",
    "Player",
    "RemoteKey",
    "Screen",
    "chapter_spans",
    "screen_lines",
    "tracks_line",
]


class Screen(StrEnum):
    """What the player shows."""

    MENU = "menu"  # a menu, waiting for a button
    MOVIE = "movie"  # a movie, at one of its chapters
    STOPPED = "stopped"  # nothing more: the playback ended without anything after it


class RemoteKey(StrEnum):
    """The keys of the remote that are not those of a menu (arrows, OK)."""

    TOP_MENU = "top_menu"
    NEXT_CHAPTER = "next_chapter"
    PREVIOUS_CHAPTER = "previous_chapter"
    END = "end"  # the movie reaches its end


@dataclass(frozen=True, slots=True)
class Playback:
    """The state of the player: each key gives a new one."""

    screen: Screen
    #: The menu shown (``MENU``); otherwise the last one shown.
    menu: MenuPlan | None = None
    #: The movie playing (``MOVIE``), and its chapter, from 1.
    title: TitlePlan | None = None
    chapter: int = 1
    #: Audio track, from 1: kept from one movie to the next.
    audio: int = 1
    #: Subtitle track shown, from 1; ``None``: none.
    subtitle: int | None = None
    #: Subtitles that a button chose, which the disc keeps: a track from 1, or 0 for none;
    #: ``None`` until a button chooses.
    choice: int | None = None
    #: What the last key did, in words; then what the plan warns of about it.
    message: str = ""
    notes: tuple[str, ...] = ()
    #: The last key entered the screen: a jump, the end of a movie, "Top Menu" or a menu shown (a
    #: menu then starts again from its default button); not a key that changed only the tracks
    #: or the chapter.
    entered: bool = False


class Player:
    """Plays ``plan`` from one of its menus (:meth:`show_menu`), as a remote control would."""

    def __init__(self, plan: DiscPlan) -> None:
        self.plan = plan
        self.state = Playback(Screen.STOPPED)

    def show_menu(self, menu_id: str) -> Playback:
        """Shows the menu ``menu_id`` (identifier of the project), the tracks unchanged; raises
        ``KeyError`` for a menu that is not in the plan.
        """
        menus = {each.source_id: each for each in self.plan.menus}
        menu = menus[menu_id]
        message = tr("Menu « {name} »").format(name=menu.name)
        state = replace(self.state, screen=Screen.MENU, menu=menu, title=None, chapter=1)
        return self._set(replace(state, message=message, notes=(), entered=True))

    def press(self, key: RemoteKey) -> Playback:
        """A key of the remote other than those of a menu."""
        if key is RemoteKey.TOP_MENU:
            return self.top_menu()
        if key is RemoteKey.NEXT_CHAPTER:
            return self.next_chapter()
        if key is RemoteKey.PREVIOUS_CHAPTER:
            return self.previous_chapter()
        return self.end_of_title()

    def activate(self, button_id: str) -> Playback:
        """The button ``button_id`` of the menu shown is pressed: its tracks, then its jump."""
        state = self.state
        if state.screen is not Screen.MENU or state.menu is None:
            return state
        menu = state.menu
        button = next((each for each in menu.buttons if each.id == button_id), None)
        if button is None:  # hidden: not on the disc
            message = tr("Ce bouton n'est pas sur le disque.")
            return self._set(replace(state, message=message, notes=(), entered=False))
        notes = tuple(
            issue.message
            for issue in self.plan.warnings
            if issue.element_id == button.id and issue.menu_id == menu.source_id
        )
        chosen = replace(
            state,
            audio=state.audio if button.audio is None else button.audio,
            subtitle=state.subtitle if button.subtitle is None else (button.subtitle or None),
            choice=state.choice if button.subtitle is None else button.subtitle,
        )
        if button.jump is None:  # the tracks alone: the menu stays
            message = tr("« {label} » : {tracks}").format(
                label=button.label, tracks=tracks_line(chosen)
            )
            return self._set(replace(chosen, message=message, notes=notes, entered=False))
        keep = button.audio is not None or button.subtitle is not None
        after = self._go(button.jump, chosen, keep_tracks=keep)
        message = tr("« {label} » → {where}").format(label=button.label, where=_where(after))
        return self._set(replace(after, message=message, notes=notes + after.notes))

    def next_chapter(self) -> Playback:
        state = self.state
        if state.screen is not Screen.MOVIE or state.title is None:
            return state
        if state.chapter >= len(state.title.chapters):
            message = tr("« {title} » n'a pas d'autre chapitre après celui-ci.").format(
                title=state.title.name
            )
            return self._set(replace(state, message=message, notes=(), entered=False))
        return self._at_chapter(state.chapter + 1)

    def previous_chapter(self) -> Playback:
        state = self.state
        if state.screen is not Screen.MOVIE or state.title is None:
            return state
        return self._at_chapter(max(1, state.chapter - 1))

    def end_of_title(self) -> Playback:
        """The movie playing reaches its end: what its end action says."""
        state = self.state
        if state.screen is not Screen.MOVIE or state.title is None:
            return state
        after = self._go(state.title.end, state, keep_tracks=False)
        message = tr("Fin de « {title} » → {where}").format(
            title=state.title.name, where=_where(after)
        )
        return self._set(replace(after, message=message))

    def top_menu(self) -> Playback:
        """The main menu, from anywhere; the first movie on a disc without a menu (bdmvkit)."""
        target = self.plan.top_menu or Destination.to_title(1)
        after = self._go(target, self.state, keep_tracks=False)
        return self._set(
            replace(after, message=tr("Top Menu → {where}").format(where=_where(after)))
        )

    # ------------------------------------------------------------------ internals
    def _set(self, state: Playback) -> Playback:
        self.state = state
        return state

    def _at_chapter(self, chapter: int) -> Playback:
        state = replace(self.state, chapter=chapter, notes=(), entered=False)
        return self._set(replace(state, message=_where(state)))

    def _go(self, destination: Destination, state: Playback, *, keep_tracks: bool) -> Playback:
        """Where ``destination`` leads from ``state``; a movie starts with the subtitles that a
        button chose, if it has them, else with its own unless the button that started it chose
        its tracks (``keep_tracks``).
        """
        if destination.kind is DestinationKind.MENU:
            menu = self.plan.menus[destination.number - 1]
            state = replace(state, screen=Screen.MENU, menu=menu, title=None, chapter=1)
            return replace(state, notes=(), entered=True)
        if destination.kind is DestinationKind.STOP:
            state = replace(state, screen=Screen.STOPPED, title=None, chapter=1)
            return replace(state, notes=(), entered=True)
        title = self.plan.titles[destination.number - 1]
        wanted = destination.chapter if destination.kind is DestinationKind.CHAPTER else 1
        count = len(title.chapters)
        notes: tuple[str, ...] = ()
        if wanted > count:  # a slot: its chapters come with its video
            notes = (
                trn(
                    "« {title} » n'a qu'un chapitre : la lecture part de celui-ci.",
                    "« {title} » n'a que {count} chapitres : la lecture part du dernier.",
                    count,
                ).format(title=title.name, count=count),
            )
        subtitle = state.subtitle if keep_tracks else title.default_subtitle
        choice = state.choice
        if choice is not None and title.subtitles and choice <= len(title.subtitles):
            subtitle = choice or None
        return replace(
            state,
            screen=Screen.MOVIE,
            title=title,
            chapter=min(wanted, count),
            subtitle=subtitle,
            notes=notes,
            entered=True,
        )


def _where(state: Playback) -> str:
    """Where the player is, in words."""
    if state.screen is Screen.MOVIE and state.title is not None:
        return tr("« {title} », chapitre {chapter}").format(
            title=state.title.name, chapter=state.chapter
        )
    if state.screen is Screen.MENU and state.menu is not None:
        return tr("menu « {name} »").format(name=state.menu.name)
    return tr("arrêt de la lecture")


def tracks_line(state: Playback) -> str:
    """The audio and subtitle tracks, in words; with their languages during a movie."""
    title = state.title
    if title is None:
        audio = tr("Audio : piste {number}").format(number=state.audio)
    elif state.audio > len(title.audio):
        audio = tr("Audio : piste {number}, absente de ce titre").format(number=state.audio)
    else:
        audio = tr("Audio : piste {number} ({language})").format(
            number=state.audio, language=title.audio[state.audio - 1].language
        )
    if state.subtitle is None:
        subtitles = tr("Sous-titres : aucun")
    elif title is None:
        subtitles = tr("Sous-titres : piste {number}").format(number=state.subtitle)
    elif state.subtitle > len(title.subtitles):
        subtitles = tr("Sous-titres : piste {number}, absente de ce titre").format(
            number=state.subtitle
        )
    else:
        subtitles = tr("Sous-titres : piste {number} ({language})").format(
            number=state.subtitle, language=title.subtitles[state.subtitle - 1].language
        )
    return f"{audio} · {subtitles}"


def screen_lines(state: Playback) -> tuple[str, ...]:
    """What the screen shows instead of a menu: the movie, its chapter and its tracks; or the
    stop. Nothing for a menu.
    """
    if state.screen is Screen.MOVIE and state.title is not None:
        title = state.title
        chapter = tr("Chapitre {chapter} sur {count} · {time}").format(
            chapter=state.chapter,
            count=len(title.chapters),
            time=format_duration(title.chapters[state.chapter - 1]),
        )
        return title.name, chapter, tracks_line(state)
    if state.screen is Screen.STOPPED:
        return (tr("Lecture arrêtée"),)
    return ()


def chapter_spans(title: TitlePlan) -> tuple[tuple[float, float], ...]:
    """Where each chapter starts and ends on a timeline of the movie, from 0 to 1: in proportion
    to its length when that of the movie is known, all alike otherwise.
    """
    starts = title.chapters
    duration = title.duration_s
    if duration is None or duration <= starts[-1]:
        count = len(starts)
        return tuple((number / count, (number + 1) / count) for number in range(count))
    ends = (*starts[1:], duration)
    return tuple(
        (start / duration, end / duration) for start, end in zip(starts, ends, strict=True)
    )
