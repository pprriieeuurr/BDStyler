"""A real disc with buttons that resume the film left for the menus (``ActionKind.RESUME``,
EXPERIMENTAL), made from movies of a few seconds, for the tests that play it with libbluray
(``test_resume_libbluray.py``).

ffmpeg and ffprobe must be in the PATH, with libx264.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from bdstyler.core.tracks import subtitle_file_track
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    Button,
    Menu,
    Navigation,
    Project,
    Rect,
    Title,
)

from .popup_disc_support import PopupDisc, movie, subtitle_file, title_of, write_disc

__all__ = ["CHAPTERS_MENU", "FILM_SECONDS", "MAIN_MENU", "POPUP", "disc_that_resumes"]

#: The length of the film, long enough to be left in its middle.
FILM_SECONDS = 24
#: The buttons of the two menus of the disc and of the pop-up menu of the film, from the top; up
#: and down stop at the ends.
MAIN_MENU = (
    "Lire",
    "Chapitre 2",
    "Reprendre",
    "Scènes",
    "Bonus",
    "Film en VO sous-titrée",
    "VO sous-titrée",
    "Français, sans sous-titres",
)
CHAPTERS_MENU = ("Scène 3", "Reprendre", "Retour", "Reprendre en VO", "Tout lire")
# the last two choose tracks, then leave the film for a menu
POPUP = (
    "VO sous-titrée",
    "Menu principal",
    "Scènes",
    "Fermer",
    "VO, menu principal",
    "Sous-titres anglais, scènes",
)


def _column(menu: Menu, buttons: Sequence[tuple[str, Sequence[Action]]], top: int) -> None:
    """Adds ``buttons`` (label and actions) to ``menu``; up and down stop at the ends."""
    found = [
        Button(
            id=f"{menu.id}-{place}",
            label=label,
            rect=Rect(240, top + 105 * place, 640, 80),
            actions=list(actions),
        )
        for place, (label, actions) in enumerate(buttons)
    ]
    for place, button in enumerate(found):
        button.navigation = Navigation(
            up=found[max(place - 1, 0)].id, down=found[min(place + 1, len(found) - 1)].id
        )
    menu.elements.extend(found)


def disc_that_resumes(root: Path) -> PopupDisc:
    """A 1080 disc in ``root``:

    * « Film »: two sounds, two subtitle tracks, three chapters (0, 8 and 16 s) and a pop-up menu;
    * « Bonus »: one sound;

    a main menu with a button that resumes and another menu, « Scènes », with one too, one that
    chooses the second sound and subtitles besides, and one that plays both videos in a row.
    """
    project = Project.new("Reprise")
    project.disc.frame_rate = FPS_23_976
    source = movie(root / "film.mkv", FILM_SECONDS, sounds=2)
    film = title_of("Film", source, 2, (0, 8, 16))
    for language, text in (("fra", "En français"), ("eng", "In English")):
        subtitles = subtitle_file(root / f"film.{language}.srt", text, FILM_SECONDS)
        track = subtitle_file_track(subtitles)
        track.language = language
        film.subtitle_tracks.append(track)
    bonus = title_of("Bonus", movie(root / "bonus.mkv", 6), 1, (0,))
    for title in (film, bonus):
        project.add_title(title)
    _main_menu(project, film, bonus)
    return write_disc(project, root / "disc")


def _main_menu(project: Project, film: Title, bonus: Title) -> None:
    """The two menus of the disc and the pop-up menu of the film."""

    def play(title: Title) -> Action:
        return Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)

    def chapter(number: int) -> Action:
        return Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=number)

    def menu(found: Menu | None = None) -> Action:
        return Action(kind=ActionKind.JUMP_MENU, menu_id=found.id if found else None)

    def sound(number: int) -> Action:
        return Action(kind=ActionKind.SET_AUDIO, stream_number=number)

    def subtitles(number: int | None) -> Action:
        return Action(kind=ActionKind.SET_SUBTITLE, stream_number=number)

    resume = Action(kind=ActionKind.RESUME)
    main = project.menus[0]
    scenes = Menu(name="Scènes")
    project.menus.append(scenes)
    english = [sound(2), subtitles(2)]
    main_actions = [
        [play(film)],
        [chapter(2)],
        [resume],
        [menu(scenes)],
        [play(bonus)],
        [*english, play(film)],
        english,
        [sound(1), subtitles(None)],
    ]
    _column(main, list(zip(MAIN_MENU, main_actions, strict=True)), 180)
    both = Action(kind=ActionKind.PLAY_TITLES, title_ids=[film.id, bonus.id])
    scene_actions = [[chapter(3)], [resume], [menu()], [*english, resume], [both]]
    _column(scenes, list(zip(CHAPTERS_MENU, scene_actions, strict=True)), 340)
    popup = Menu(name="Pendant le film")
    popup_actions = [
        [sound(2), subtitles(2)],
        [menu()],
        [menu(scenes)],
        [],
        [sound(2), menu()],
        [menu(scenes), Action(kind=ActionKind.SET_SUBTITLE, language="eng")],
    ]
    _column(popup, list(zip(POPUP, popup_actions, strict=True)), 340)
    film.popup = popup
