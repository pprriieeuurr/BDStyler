"""Disque de qualification : un projet qui exerce tout ce que BDStyler grave, pour une platine.

Le contenu **se décrit lui-même**, pour que chaque test de la grille (``docs/QUALIFICATION.md``) ait
un résultat attendu visible ou audible sans autre outil que la télécommande :

* l'image porte, incrustés, le nom du titre, le numéro du chapitre en cours avec son début attendu,
  et le temps écoulé ;
* chaque piste audio a sa tonalité (440 Hz continu, 880 Hz avec bips, 660 Hz) ;
* chaque sous-titre annonce l'instant où il doit apparaître (« FR n° 3 — prévu à 0:25 ») : il suffit
  de le comparer au temps incrusté pour juger de la synchronisation.

Ce module ne fait que *décrire* : textes des sous-titres, titres, menus, boutons et actions. La
fabrication des médias (ffmpeg), la compilation et les contrôles logiciels sont l'affaire de
``tools/make_qualification_disc.py``. Pur : ni Qt, ni processus.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from bdstyler.core import media_import
from bdstyler.core.navigation import auto_navigation
from bdstyler.core.tracks import subtitle_file_track
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Chapter,
    FontStyle,
    MediaInfo,
    Menu,
    Project,
    Rect,
    ShapeElement,
    TextAlign,
    TextElement,
    Title,
)

__all__ = [
    "FULL",
    "QUICK",
    "QualificationSources",
    "QualificationSpec",
    "bonus_subtitles_en",
    "bonus_subtitles_fr",
    "build_project",
    "chapter_label",
    "clock",
    "film_subtitles_de",
    "film_subtitles_en",
    "film_subtitles_fr",
]

VOLUME_LABEL = "BDSTYLER_ESSAI"
FILM_NAME = "Film d'essai"
BONUS_NAME = "Bonus"


@dataclass(frozen=True, slots=True)
class QualificationSpec:
    """Durées et chapitres (secondes). ``FULL`` : titres d'au moins 180 s (seuil de libbluray)."""

    film_seconds: int
    film_chapters: tuple[int, ...]
    bonus_seconds: int
    bonus_chapters: tuple[int, ...]
    #: Écart entre deux sous-titres numérotés (s).
    cue_every: int = 10


FULL = QualificationSpec(
    film_seconds=240,
    film_chapters=(0, 60, 120, 180),
    bonus_seconds=185,
    bonus_chapters=(0, 170),
)
#: Version courte, pour les tests automatiques (pas de contrôle libbluray : titres < 180 s).
QUICK = QualificationSpec(
    film_seconds=40,
    film_chapters=(0, 10, 20, 30),
    bonus_seconds=20,
    bonus_chapters=(0, 15),
)

#: Tonalités des pistes audio (Hz), annoncées dans la grille.
FILM_FRENCH_TONE = 440
FILM_ENGLISH_TONE = 880
BONUS_TONE = 660


@dataclass(frozen=True, slots=True)
class QualificationSources:
    film: (
        Path  # vidéo + audio FR (AC-3 2.0) + audio EN (AAC 5.1) + sous-titres EN (texte), DE (PGS)
    )
    bonus: Path  # vidéo + audio FR (AC-3 2.0)
    film_srt: Path  # sous-titres français du film (fichier à part)
    bonus_srt: Path  # sous-titres français du bonus (piste 1)
    bonus_srt_en: Path  # sous-titres anglais du bonus (piste 2), affichés au lancement


# --------------------------------------------------------------------------- #
# Textes
# --------------------------------------------------------------------------- #
def clock(seconds: float) -> str:
    """``m:ss`` (ou ``h:mm:ss``), comme le temps incrusté dans l'image."""
    total = round(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def chapter_label(number: int, start: int) -> str:
    return f"Chapitre {number} · {clock(start)}"


def _timestamp(seconds: float) -> str:
    millis = round(seconds * 1000)
    hours, rest = divmod(millis, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    secs, millis = divmod(rest, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def _srt(cues: Sequence[tuple[float, float, str]]) -> str:
    blocks = [
        f"{n}\n{_timestamp(start)} --> {_timestamp(end)}\n{text}\n"
        for n, (start, end, text) in enumerate(sorted(cues), 1)
    ]
    return "\n".join(blocks)


def _numbered(spec_seconds: int, every: int, first: int = 5) -> list[tuple[int, int]]:
    """(numéro, début) des sous-titres réguliers : à 0:05, 0:15… jusqu'à 5 s de la fin."""
    return [(k, start) for k, start in enumerate(range(first, spec_seconds - 4, every), 1)]


def film_subtitles_fr(spec: QualificationSpec = FULL) -> str:
    """Piste française du film (fichier SRT à part) : un sous-titre toutes les 10 s, et des cas
    particuliers aux premiers numéros — italique, gras, haut de l'image, ligne coupée,
    chevauchement, accents."""
    cues: list[tuple[float, float, str]] = []
    for k, start in _numbered(spec.film_seconds, spec.cue_every):
        head = f"FR n° {k} — prévu à {clock(start)}"
        if k == 2:
            text = f"<i>{head}</i>\n<i>(en italique)</i>"
        elif k == 3:
            text = f"{{\\an8}}{head}\n(en haut de l'image)"
        elif k == 4:
            text = (
                f"{head} : une très longue ligne de sous-titre qui ne tient pas dans la zone "
                "de sécurité et doit être coupée en deux lignes centrées"
            )
        elif k == 5:
            text = f"{head}\n(un 2ᵉ sous-titre va s'afficher au-dessus)"
            cues.append((start + 1.5, start + 3.5, f"<b>FR n° {k} bis — chevauchement</b>"))
        elif k == 6:
            text = f"{head}\nÉté, à côté, œuvre, « guillemets » — ça marche ?"
        else:
            text = head
        cues.append((start, start + 4, text))
    return _srt(cues)


def film_subtitles_en(spec: QualificationSpec = FULL) -> str:
    """Piste anglaise du film : piste *texte* intégrée à la vidéo (extraite puis rendue)."""
    return _srt(
        [
            (start, start + 4, f"EN #{k} — due at {clock(start)}")
            for k, start in _numbered(spec.film_seconds, spec.cue_every)
        ]
    )


def film_subtitles_de(spec: QualificationSpec = FULL) -> str:
    """Piste allemande du film : devient une piste *PGS* intégrée à la vidéo (recopiée)."""
    return _srt(
        [
            (start, start + 4, f"DE Nr. {k} — erwartet um {clock(start)}")
            for k, start in _numbered(spec.film_seconds, spec.cue_every)
        ]
    )


def bonus_subtitles_fr(spec: QualificationSpec = FULL) -> str:
    """Piste française du bonus (piste 1) : visible seulement si on la choisit."""
    cues = [(1.0, 6.0, "Bonus — sous-titres français (piste 1)\nchoisis à la télécommande")]
    cues += [
        (start, start + 4, f"Bonus FR n° {k} — prévu à {clock(start)}")
        for k, start in _numbered(spec.bonus_seconds, 2 * spec.cue_every, first=10)
    ]
    return _srt(cues)


def bonus_subtitles_en(spec: QualificationSpec = FULL) -> str:
    """Piste anglaise du bonus (piste 2), « au lancement » : un titre qui démarre sur une autre
    piste que la première — l'objet du titre la choisit avant la lecture (essai D3)."""
    cues = [(1.0, 6.0, "Bonus — English subtitles (track 2)\nshown from the start")]
    cues += [
        (start, start + 4, f"Bonus EN #{k} — due at {clock(start)}")
        for k, start in _numbered(spec.bonus_seconds, 2 * spec.cue_every, first=10)
    ]
    return _srt(cues)


# --------------------------------------------------------------------------- #
# Projet
# --------------------------------------------------------------------------- #
def build_project(
    sources: QualificationSources,
    *,
    film_info: MediaInfo | None,
    bonus_info: MediaInfo | None,
    spec: QualificationSpec = FULL,
    stamp: str = "",
) -> Project:
    """Le projet du disque : deux titres, trois menus (principal, chapitres, essais de langues).

    ``stamp`` : repère écrit en bas à droite du menu principal (la date de fabrication, pour
    distinguer deux disques d'essai devant la platine).
    """
    project = Project.new("Disque d'essai BDStyler")
    project.disc.volume_label = VOLUME_LABEL

    film = _title(sources.film, film_info, FILM_NAME, spec.film_chapters)
    film.subtitle_tracks.insert(0, subtitle_file_track(sources.film_srt))  # FR = piste 1
    bonus = _title(sources.bonus, bonus_info, BONUS_NAME, spec.bonus_chapters)
    english = subtitle_file_track(sources.bonus_srt_en)
    english.default = True  # piste 2 affichée dès le lancement du bonus (essai D3)
    bonus.subtitle_tracks = [subtitle_file_track(sources.bonus_srt), english]
    project.add_title(film)
    project.add_title(bonus)

    main = project.menus[0]
    chapters = Menu(name="Chapitres")
    languages = Menu(name="Langues (essais)")
    project.add_menu(chapters)
    project.add_menu(languages)
    film.end_action = Action(kind=ActionKind.JUMP_MENU)  # menu principal
    bonus.end_action = Action(kind=ActionKind.JUMP_MENU, menu_id=chapters.id)

    play = Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)
    play_bonus = Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id)
    to_main = Action(kind=ActionKind.JUMP_MENU)
    _fill_menu(
        main,
        "Disque d'essai BDStyler",
        "Flèches : se déplacer · OK : valider · grille : docs/QUALIFICATION.md",
        [
            ("Lire le film", [play]),
            (
                "Film en VO sous-titrée",
                [
                    Action(kind=ActionKind.SET_AUDIO, stream_number=2),
                    Action(kind=ActionKind.SET_SUBTITLE, stream_number=2),
                    play,
                ],
            ),
            ("Chapitres", [Action(kind=ActionKind.JUMP_MENU, menu_id=chapters.id)]),
            ("Bonus", [play_bonus]),
            ("Bonus sans sous-titres", [Action(kind=ActionKind.SET_SUBTITLE), play_bonus]),
            ("Langues (essais)", [Action(kind=ActionKind.JUMP_MENU, menu_id=languages.id)]),
        ],
    )
    if stamp:
        main.elements.append(
            TextElement(
                name="repère",
                rect=Rect(1180, 960, 620, 50),
                text=stamp,
                font=FontStyle(size=28),
                color="#94A3B8FF",
                align=TextAlign.RIGHT,
            )
        )
    _fill_menu(
        chapters,
        "Chapitres du film",
        "Chaque bouton lance le film à ce chapitre : vérifiez le temps incrusté",
        [
            (
                chapter_label(number, start),
                [Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=number)],
            )
            for number, start in enumerate(spec.film_chapters, 1)
        ]
        + [("Retour au menu", [to_main])],
    )
    _fill_menu(
        languages,
        "Langues — comportements à observer",
        "Chaque essai est décrit dans la grille (section E) : notez ce que fait la platine",
        [
            # choix fait dans un menu, puis lancement depuis le menu principal : tient-il ?
            (
                "Sous-titres FR, puis menu",
                [Action(kind=ActionKind.SET_SUBTITLE, stream_number=1), to_main],
            ),
            ("Sous-titres coupés, puis menu", [Action(kind=ActionKind.SET_SUBTITLE), to_main]),
            # « audio seul » avant de lancer le film : les sous-titres en cours survivent-ils ?
            ("Film, audio 2 seul", [Action(kind=ActionKind.SET_AUDIO, stream_number=2), play]),
            ("Retour au menu", [to_main]),
        ],
    )
    return project


def _title(path: Path, info: MediaInfo | None, name: str, chapter_times: Sequence[int]) -> Title:
    analysis = media_import.Analysis(path, info=info) if info is not None else None
    title = media_import.new_title(path, analysis)
    title.name = name
    title.chapters = [
        Chapter(time_ms=start * 1000, name=f"Chapitre {number}")
        for number, start in enumerate(chapter_times, 1)
    ]
    return title


#: Disposition des boutons : deux colonnes de trois (flèches gauche/droite et haut/bas).
_COLUMNS = (240, 1060)
_ROWS = (330, 480, 630)
_BUTTON = (620, 110)


def _fill_menu(
    menu: Menu, heading: str, hint: str, buttons: Sequence[tuple[str, list[Action]]]
) -> None:
    menu.elements.append(ShapeElement(name="bandeau", rect=Rect(0, 0, 1920, 230), fill="#111827FF"))
    menu.elements.append(
        TextElement(
            name="titre",
            rect=Rect(120, 50, 1680, 100),
            text=heading,
            font=FontStyle(size=64, bold=True),
            align=TextAlign.CENTER,
        )
    )
    menu.elements.append(
        TextElement(
            name="aide",
            rect=Rect(120, 150, 1680, 56),
            text=hint,
            font=FontStyle(size=30),
            color="#CBD5E1FF",
            align=TextAlign.CENTER,
        )
    )
    if not 0 < len(buttons) <= len(_COLUMNS) * len(_ROWS):
        raise ValueError("Un menu d'essai a de 1 à 6 boutons.")
    created: list[Button] = []
    for position, (label, actions) in enumerate(buttons):
        column, row = divmod(position, len(_ROWS))
        button = Button(
            name=label,
            label=label,
            rect=Rect(_COLUMNS[column], _ROWS[row], *_BUTTON),
            font=FontStyle(size=38, bold=True),
            actions=actions,
        )
        created.append(button)
    neighbors = auto_navigation(created)  # haut/bas dans une colonne, gauche/droite entre elles
    for button in created:
        button.navigation = neighbors[button.id]
    menu.elements.extend(created)
    menu.default_button_id = created[0].id
