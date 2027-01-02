"""Playback of a disc as a player runs it: the simulation mode of the editor.

A :class:`Player` plays a :class:`~bdstyler.bdmv.plan.DiscPlan` — what the disc will do — with
neither picture nor sound: its menus and their buttons, its movies chapter by chapter, the pop-up
menu of a movie, what follows the end of each one and of a menu that ends, the audio and subtitle
tracks chosen, the "Top Menu" and "Pop-up" keys of the remote. It knows nothing of Qt: the menu
scene shows its state
(``gui/menu_editor/scene.py``) and the main window gives it the keys. Its words are made here, as
those of the diagnosis are.

It follows the commands that ``bdmvkit`` writes (``bdmvkit.nav``), as BDStyler completes them
(:mod:`bdstyler.bdmv.stream_memory`, :mod:`bdstyler.bdmv.title_sequences`):

* a button sets its audio and subtitle tracks, then makes its one jump, or stays in its menu;
* a button that plays several titles in turn starts the first one; each of them then goes on to
  the next one, and the last one does what its end action says. The disc keeps the list until
  another button starts a movie: showing a menu, "Top Menu" (on a disc with a menu) and a button
  of the pop-up menu that stays in the movie do not change it;
* the audio track stays the last one chosen: every movie started afterwards plays it, if it has
  it;
* the subtitles that a button chose are kept the same way: every movie started afterwards shows
  that track, if it has it ("none": shows no subtitles);
* a button may choose a language instead of a number: every movie started afterwards plays its
  first sound track of that language, else its first one, and shows its first subtitles of it,
  else its own "at start" ones, until a number is chosen;
* otherwise a movie starts with its own subtitles (its track "at start", or none), unless the
  button that started it chose its tracks;
* at its end, a movie goes where its end action says, or the playback stops;
* a menu with an end action (EXPERIMENTAL) goes there once it has been shown for its length, or
  stops the playback; a movie that it plays starts on its own, not in a list of videos;
* "Top Menu" shows the main menu from anywhere (on a disc without a menu: the first movie);
* a button that resumes (EXPERIMENTAL, :mod:`bdstyler.bdmv.resume`) goes back to the movie that
  was last left for a menu, by "Top Menu" or a button of its pop-up menu, where it was and with
  the sound and subtitles that it had; the tracks chosen in the menus meanwhile are for the movies
  started later. It does nothing when there is none: at the start, or once a movie has started
  or ended since;
* "Pop-up" opens the pop-up menu of the movie playing, if it has one, over it, or closes it. Its
  buttons set the tracks as those of a menu do, but at once: the movie goes on. Each one closes
  the menu; a chapter of the same movie is reached without starting it again, and another movie
  starts with its own subtitles when the button asks for a sound alone
  (:mod:`bdstyler.bdmv.popup`).

The plan is that of the disc (:func:`~bdstyler.bdmv.plan.compile_project`), its slots
included (``slots=True``): a title of a template still without its video plays as a movie of a
single chapter. A movie is played chapter by chapter, without a clock: the keys go to the next or
the previous chapter, or to its end. The words say what the disc asks; what a given player makes
of it is not simulated.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum

from bdstyler.bdmv.plan import (
    ButtonPlan,
    Destination,
    DestinationKind,
    DiscPlan,
    MenuPlan,
    TitlePlan,
)
from bdstyler.core.languages import language_label
from bdstyler.core.pipeline import format_duration
from bdstyler.i18n import tr, trn

__all__ = [
    "Playback",
    "Player",
    "RemoteKey",
    "Screen",
    "Suspended",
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
    END = "end"  # the movie reaches its end, or the menu the end of its length
    POPUP = "popup"  # opens or closes the pop-up menu of the movie


@dataclass(frozen=True, slots=True)
class Suspended:
    """The movie that was left for a menu, which a button that resumes goes back to: where it
    was, and the tracks that it had.
    """

    title: TitlePlan
    chapter: int
    audio: int
    subtitle: int | None


@dataclass(frozen=True, slots=True)
class Playback:
    """The state of the player: each key gives a new one."""

    screen: Screen
    #: The menu shown (``MENU``); otherwise the last one shown.
    menu: MenuPlan | None = None
    #: The movie playing (``MOVIE``), and its chapter, from 1.
    title: TitlePlan | None = None
    chapter: int = 1
    #: The pop-up menu open over the movie (``MOVIE``), whose buttons then have the keys.
    popup: MenuPlan | None = None
    #: Audio track, from 1: kept from one movie to the next.
    audio: int = 1
    #: Subtitle track shown, from 1; ``None``: none.
    subtitle: int | None = None
    #: The audio track that a button chose, which the disc keeps, from 1; ``None`` until a button
    #: chooses one.
    audio_choice: int | None = None
    #: Subtitles that a button chose, which the disc keeps: a track from 1, or 0 for none;
    #: ``None`` until a button chooses.
    choice: int | None = None
    #: The languages that buttons chose, which the disc keeps in place of a track number (ISO
    #: 639-2): ``None`` until a button chooses one, or once a number is chosen.
    audio_language: str | None = None
    subtitle_language: str | None = None
    #: The movies (by number) being played one after the other since a button that plays
    #: several titles; empty otherwise.
    sequence: tuple[int, ...] = ()
    #: The movie left for a menu, which a button that resumes goes back to; ``None``: none.
    suspended: Suspended | None = None
    #: What the last key did, in words; then what the plan warns of about it.
    message: str = ""
    notes: tuple[str, ...] = ()
    #: The last key entered the screen: a jump, the end of a movie, "Top Menu", a menu shown or a
    #: pop-up menu opened (a menu then starts again from its default button); not a key that
    #: changed only the tracks or the chapter, or closed the pop-up menu.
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
        state = replace(_leaving(self.state), screen=Screen.MENU, menu=menu, title=None, chapter=1)
        return self._set(replace(state, popup=None, message=message, notes=(), entered=True))

    def show_popup(self, title_id: str) -> Playback:
        """The movie ``title_id`` (identifier of the project) plays, from its start unless it is
        the one already playing, with its pop-up menu open; without it if the disc has none for
        this movie, which the message says. Raises ``KeyError`` for a title that is not in the
        plan.
        """
        titles = {each.source_id: each for each in self.plan.titles}
        title, state = titles[title_id], self.state
        if state.screen is not Screen.MOVIE or state.title is not title:
            alone = replace(state, sequence=())
            state = self._go(Destination.to_title(title.number), alone, keep_tracks=False)
        self._set(replace(state, popup=None))
        return self.popup_key()

    def press(self, key: RemoteKey) -> Playback:
        """A key of the remote other than those of a menu."""
        if key is RemoteKey.TOP_MENU:
            return self.top_menu()
        if key is RemoteKey.NEXT_CHAPTER:
            return self.next_chapter()
        if key is RemoteKey.PREVIOUS_CHAPTER:
            return self.previous_chapter()
        if key is RemoteKey.POPUP:
            return self.popup_key()
        if self.state.screen is Screen.MENU:
            return self.end_of_menu()
        return self.end_of_title()

    def activate(self, button_id: str) -> Playback:
        """The button ``button_id`` of the menu shown (or of the pop-up menu open) is pressed: its
        tracks, then its jump.
        """
        state = self.state
        menu = state.menu if state.screen is Screen.MENU else state.popup
        if menu is None:
            return state
        button = next((each for each in menu.buttons if each.id == button_id), None)
        if button is None:  # hidden: not on the disc
            message = tr("Ce bouton n'est pas sur le disque.")
            return self._set(replace(state, message=message, notes=(), entered=False))
        notes = tuple(
            issue.message
            for issue in self.plan.warnings
            if issue.element_id == button.id and issue.menu_id == menu.source_id
        )
        chosen = _chosen(state, button)
        stays = button.jump is None or (self._own(button.jump) and button.sequence is None)
        if state.popup is not None and stays:
            return self._from_popup(button, chosen, notes)
        if button.jump is None:  # the tracks alone: the menu stays
            message = tr("« {label} » : {tracks}").format(
                label=button.label, tracks=tracks_line(chosen)
            )
            return self._set(replace(chosen, message=message, notes=notes, entered=False))
        if button.jump.kind is DestinationKind.RESUME and state.suspended is None:
            message = tr("« {label} » : aucune lecture à reprendre").format(label=button.label)
            return self._set(replace(chosen, message=message, notes=notes, entered=False))
        sound_alone = button.audio is not None and state.popup is None
        keep = sound_alone or button.subtitle is not None
        if button.jump.kind in (DestinationKind.TITLE, DestinationKind.CHAPTER):
            number = button.sequence
            chosen = replace(chosen, sequence=self.plan.sequences[number - 1] if number else ())
        elif state.popup is not None:  # the button leaves the movie for a menu
            chosen = _leaving(chosen)
        after = self._go(button.jump, chosen, keep_tracks=keep)
        message = tr("« {label} » → {where}").format(label=button.label, where=_where(after))
        return self._set(replace(after, message=message, notes=notes + after.notes))

    def popup_key(self) -> Playback:
        """The pop-up menu of the movie playing opens, or closes if it is open."""
        state = self.state
        if state.screen is not Screen.MOVIE or state.title is None:
            return state
        title, menu = state.title, state.title.popup
        if menu is None:
            message = tr("« {title} » n'a pas de menu pop-up.").format(title=title.name)
            return self._set(replace(state, message=message, notes=(), entered=False))
        if state.popup is not None:
            message = tr("Menu pop-up fermé")
            return self._set(replace(state, popup=None, message=message, notes=(), entered=False))
        return self._set(replace(state, popup=menu, message=menu.name, notes=(), entered=True))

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
        """The movie playing reaches its end: the next one of the list that it plays in, else what
        its end action says.
        """
        state = self.state
        if state.screen is not Screen.MOVIE or state.title is None:
            return state
        title = state.title
        destination, number = title.end, title.number
        if number in state.sequence:
            following = state.sequence[state.sequence.index(number) + 1 :]
            if following:
                destination = Destination.to_title(following[0])
            else:
                state = replace(state, sequence=())
        after = self._go(destination, state, keep_tracks=False)
        message = tr("Fin de « {title} » → {where}").format(title=title.name, where=_where(after))
        return self._set(replace(after, message=message))

    def end_of_menu(self) -> Playback:
        """The menu shown has been shown for its length: what its end action says, if it has one.
        Nobody counts the time here: the key stands for it.
        """
        state = self.state
        if state.screen is not Screen.MENU or state.menu is None or state.menu.end is None:
            return state
        menu, destination = state.menu, state.menu.end
        if destination.kind in (DestinationKind.TITLE, DestinationKind.CHAPTER):
            state = replace(state, sequence=())
        after = self._go(destination, state, keep_tracks=False)
        message = tr("Fin du menu « {name} » → {where}").format(name=menu.name, where=_where(after))
        return self._set(replace(after, message=message))

    def top_menu(self) -> Playback:
        """The main menu, from anywhere; the first movie on a disc without a menu (bdmvkit)."""
        target = self.plan.top_menu or Destination.to_title(1)
        state = _leaving(self.state)
        if target.kind is not DestinationKind.MENU:
            state = replace(state, sequence=())
        after = self._go(target, state, keep_tracks=False)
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

    def _own(self, jump: Destination) -> bool:
        """Whether ``jump`` leads to the movie playing, or to one of its chapters."""
        title = self.state.title
        films = (DestinationKind.TITLE, DestinationKind.CHAPTER)
        return title is not None and jump.kind in films and jump.number == title.number

    def _from_popup(self, button: ButtonPlan, state: Playback, notes: tuple[str, ...]) -> Playback:
        """A button of the pop-up menu that stays in the movie: the menu closes, the movie goes on
        with the tracks of ``state``, at the chapter of the button if it has one.
        """
        state = replace(state, popup=None, entered=False)
        jump, title = button.jump, state.title
        if jump is not None and title is not None:
            chapter, short = _chapter_of(title, jump)
            state = replace(state, chapter=chapter)
            message = tr("« {label} » → {where}").format(label=button.label, where=_where(state))
            return self._set(replace(state, message=message, notes=notes + short))
        settings = (button.audio, button.subtitle)
        languages = (button.audio_language, button.subtitle_language)
        if all(setting is None for setting in (*settings, *languages)):
            message = tr("« {label} » : menu pop-up fermé").format(label=button.label)
        else:
            message = tr("« {label} » : {tracks}").format(
                label=button.label, tracks=tracks_line(state)
            )
        return self._set(replace(state, message=message, notes=notes))

    def _go(self, destination: Destination, state: Playback, *, keep_tracks: bool) -> Playback:
        """Where ``destination`` leads from ``state``; a movie starts with the subtitles that a
        button chose, if it has them, else with its own unless the button that started it chose
        its tracks (``keep_tracks``). A language chosen takes the movie's first track of it, else
        its first sound track, or its own subtitles.
        """
        state = replace(state, popup=None)
        if destination.kind is DestinationKind.RESUME:
            movie = state.suspended
            if movie is None:
                return state
            return replace(
                state,
                screen=Screen.MOVIE,
                title=movie.title,
                chapter=movie.chapter,
                audio=movie.audio,
                subtitle=movie.subtitle,
                suspended=None,
                notes=(),
                entered=True,
            )
        if destination.kind is DestinationKind.MENU:
            menu = self.plan.menus[destination.number - 1]
            state = replace(state, screen=Screen.MENU, menu=menu, title=None, chapter=1)
            return replace(state, notes=(), entered=True)
        if destination.kind is DestinationKind.STOP:
            state = replace(state, screen=Screen.STOPPED, title=None, chapter=1)
            return replace(state, notes=(), entered=True)
        title = self.plan.titles[destination.number - 1]
        chapter, notes = _chapter_of(title, destination)
        subtitle = state.subtitle if keep_tracks else title.default_subtitle
        choice = state.choice
        if choice is not None and title.subtitles and choice <= len(title.subtitles):
            subtitle = choice or None
        if state.subtitle_language is not None:
            subtitle = title.subtitle_shown(state.subtitle_language) or None
        audio = state.audio if state.audio_choice is None else state.audio_choice
        if state.audio_language is not None:
            audio = title.audio_played(state.audio_language) or 1
        return replace(
            state,
            screen=Screen.MOVIE,
            title=title,
            chapter=chapter,
            audio=audio,
            subtitle=subtitle,
            suspended=None,  # a movie that starts forgets the one left
            notes=notes,
            entered=True,
        )


def _chosen(state: Playback, button: ButtonPlan) -> Playback:
    """``state`` once the player has taken the settings of ``button``: a button of a pop-up menu
    that chooses a language also asks for the track of its movie (``button.audio`` and
    ``button.subtitle``).
    """
    audio = state.audio if button.audio is None else button.audio
    audio_choice = state.audio_choice if button.audio is None else button.audio
    audio_language = state.audio_language
    if button.audio_language is not None or button.audio is not None:
        audio_language = button.audio_language
    subtitle = state.subtitle if button.subtitle is None else (button.subtitle or None)
    choice, subtitle_language = state.choice, state.subtitle_language
    if button.subtitle_language is not None:
        choice, subtitle_language = None, button.subtitle_language
    elif button.subtitle is not None:
        choice, subtitle_language = button.subtitle, None
    return replace(
        state,
        audio=audio,
        audio_choice=audio_choice,
        audio_language=audio_language,
        subtitle=subtitle,
        choice=choice,
        subtitle_language=subtitle_language,
    )


def _leaving(state: Playback) -> Playback:
    """``state`` as the movie playing, if one does, is left for a menu: suspended where it is,
    with its tracks.
    """
    if state.screen is not Screen.MOVIE or state.title is None:
        return state
    movie = Suspended(state.title, state.chapter, state.audio, state.subtitle)
    return replace(state, suspended=movie)


def _chapter_of(title: TitlePlan, destination: Destination) -> tuple[int, tuple[str, ...]]:
    """The chapter of ``title`` where ``destination`` leads, and a note if it is not the one
    asked for.
    """
    wanted = destination.chapter if destination.kind is DestinationKind.CHAPTER else 1
    count = len(title.chapters)
    if wanted <= count:
        return wanted, ()
    # a slot: its chapters come with its video
    note = trn(
        "« {title} » n'a qu'un chapitre : la lecture part de celui-ci.",
        "« {title} » n'a que {count} chapitres : la lecture part du dernier.",
        count,
    )
    return count, (note.format(title=title.name, count=count),)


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
    if title is None and state.audio_language is not None:
        audio = tr("Audio : {language}").format(language=_language(state.audio_language))
    elif title is None:
        audio = tr("Audio : piste {number}").format(number=state.audio)
    elif state.audio > len(title.audio):
        audio = tr("Audio : piste {number}, absente de ce titre").format(number=state.audio)
    else:
        audio = tr("Audio : piste {number} ({language})").format(
            number=state.audio, language=title.audio[state.audio - 1].language
        )
    if title is None and state.subtitle_language is not None:
        language = _language(state.subtitle_language)
        subtitles = tr("Sous-titres : {language}").format(language=language)
    elif state.subtitle is None:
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


def _language(code: str) -> str:
    return language_label(code) or code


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
        if title.number in state.sequence:
            chapter = tr("{chapter} · à la suite : titre {place} sur {total}").format(
                chapter=chapter,
                place=state.sequence.index(title.number) + 1,
                total=len(state.sequence),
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
