"""Ready-made projects, offered when BDStyler starts and by File → New project.

Each template gives menus already laid out and wired to *slots*: titles that wait for their
video (:mod:`bdstyler.core.slots`). The user brings the videos; the buttons, the menus, the
navigation and the end of playback are already there. The templates differ by their structure
(a movie and its chapters, a movie and its bonuses, episodes that follow one another, a
collection, a disc that starts the movie, a concert cut into songs) and by their look.

Everything is drawn with the elements of the editor (texts, shapes and buttons on a solid
background): no image file to carry along, and everything stays editable. The texts of the
menus are in the language of the interface, like those of an empty project.
"""

from __future__ import annotations

import copy
import itertools
from collections.abc import Callable
from dataclasses import dataclass, field

from bdstyler.core.navigation import auto_navigation
from bdstyler.i18n import tr, trc
from bdstyler.models import (
    TRANSPARENT,
    Action,
    ActionKind,
    Background,
    Button,
    ButtonStyle,
    FontStyle,
    Menu,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    StateStyle,
    TextAlign,
    TextElement,
    Title,
)

__all__ = ["BLANK", "Template", "build_template", "get_template", "templates"]

#: Key of the empty project (a main menu without elements).
BLANK = "blank"


@dataclass(frozen=True, slots=True)
class Template:
    """A template of the catalog: what the start dialog shows, and how to build it."""

    key: str
    name: str
    description: str
    build: Callable[[], Project] = field(repr=False)


# --------------------------------------------------------------------------- #
# Building blocks
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class _Theme:
    background: str
    title_font: str
    font: str
    text: str
    muted: str
    accent: str
    buttons: ButtonStyle
    title_bold: bool = True
    button_bold: bool = True


def _style(
    normal: tuple[str, str, str],
    selected: tuple[str, str, str],
    activated: tuple[str, str, str],
    *,
    border: int,
    radius: int,
    focus_border: int | None = None,
) -> ButtonStyle:
    """Button style from (fill, border, text) colors for each state."""
    focus = border if focus_border is None else focus_border

    def state(colors: tuple[str, str, str], width: int) -> StateStyle:
        fill, border_color, text = colors
        return StateStyle(fill=fill, border_color=border_color, border_width=width, text_color=text)

    return ButtonStyle(
        normal=state(normal, border),
        selected=state(selected, focus),
        activated=state(activated, focus),
        corner_radius=radius,
    )


def _menu(name: str, theme: _Theme) -> Menu:
    return Menu(name=name, background=Background(color=theme.background))


def _text(
    theme: _Theme,
    text: str,
    rect: Rect,
    *,
    size: int,
    color: str | None = None,
    title: bool = False,
    italic: bool = False,
    align: TextAlign = TextAlign.CENTER,
) -> TextElement:
    font = FontStyle(
        family=theme.title_font if title else theme.font,
        size=size,
        bold=theme.title_bold if title else False,
        italic=italic,
    )
    return TextElement(
        rect=rect, text=text, font=font, color=color or theme.text, align=align, name=text
    )


def _shape(
    rect: Rect,
    fill: str,
    *,
    ellipse: bool = False,
    stroke: str = TRANSPARENT,
    stroke_width: int = 0,
) -> ShapeElement:
    """Decoration: locked, so that it does not move when the buttons around it are clicked."""
    return ShapeElement(
        name=tr("Décor"),
        rect=rect,
        shape=ShapeKind.ELLIPSE if ellipse else ShapeKind.RECTANGLE,
        fill=fill,
        stroke_color=stroke,
        stroke_width=stroke_width,
        locked=True,
    )


def _button(
    theme: _Theme,
    label: str,
    rect: Rect,
    action: Action,
    *,
    size: int = 40,
    style: ButtonStyle | None = None,
) -> Button:
    return Button(
        rect=rect,
        label=label,
        font=FontStyle(family=theme.font, size=size, bold=theme.button_bold),
        style=copy.deepcopy(style or theme.buttons),
        actions=[action],
    )


def _grid(
    columns: int, rows: int, *, x: int, y: int, width: int, height: int, gap_x: int, gap_y: int
) -> list[Rect]:
    """Cells of a grid, row by row."""
    return [
        Rect(x + column * (width + gap_x), y + row * (height + gap_y), width, height)
        for row in range(rows)
        for column in range(columns)
    ]


def _finish(menu: Menu) -> Menu:
    """Navigation computed from the layout; the first button is selected on opening."""
    buttons = menu.buttons()
    navigation = auto_navigation(buttons)
    for button in buttons:
        button.navigation = navigation[button.id]
    menu.default_button_id = buttons[0].id if buttons else None
    return menu


def _project(titles: list[Title], menus: list[Menu], first_play: Action | None = None) -> Project:
    project = Project(name=tr("Nouveau projet"), titles=titles, menus=menus)
    project.top_menu_id = menus[0].id
    if first_play is not None:
        project.first_play = first_play
    return project


def _play(title: Title) -> Action:
    return Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)


def _chapter(title: Title, number: int) -> Action:
    return Action(kind=ActionKind.PLAY_CHAPTER, title_id=title.id, chapter_number=number)


def _show(menu: Menu | None = None) -> Action:
    """Go to ``menu``; without one, to the main menu."""
    return Action(kind=ActionKind.JUMP_MENU, menu_id=menu.id if menu is not None else None)


# --------------------------------------------------------------------------- #
# The templates
# --------------------------------------------------------------------------- #
def _blank() -> Project:
    return Project.new()


_CINEMA = _Theme(
    background="#0B0B10",
    title_font="Impact",
    font="Arial",
    text="#F2F2F2",
    muted="#9CA3AF",
    accent="#C0262D",
    title_bold=False,
    buttons=_style(
        ("#FFFFFF0F", "#FFFFFF40", "#E5E5E5"),
        ("#C0262D", "#C0262D", "#FFFFFF"),
        ("#F2F2F2", "#F2F2F2", "#0B0B10"),
        border=2,
        radius=8,
    ),
)


def _movie() -> Project:
    """One movie, a menu of six chapters; dark, with red touches."""
    theme = _CINEMA
    film = Title(name=tr("Film"))
    main = _menu(tr("Menu principal"), theme)
    chapters = _menu(tr("Chapitres"), theme)
    letterbox = [
        _shape(Rect(0, 0, 1920, 8), theme.accent),
        _shape(Rect(0, 1072, 1920, 8), theme.accent),
    ]
    main.elements = [
        _shape(Rect(1180, 40, 700, 700), "#C0262D14", ellipse=True),
        *copy.deepcopy(letterbox),
        _text(theme, tr("TITRE DU FILM"), Rect(160, 290, 1600, 170), size=150, title=True),
        _shape(Rect(820, 480, 280, 6), theme.accent),
        _text(
            theme,
            tr("Sous-titre, année ou réalisateur"),
            Rect(160, 510, 1600, 60),
            size=36,
            color=theme.muted,
        ),
        _button(
            theme, trc("bouton de menu", "Lecture"), Rect(760, 650, 400, 96), _play(film), size=44
        ),
        _button(theme, tr("Chapitres"), Rect(760, 770, 400, 96), _show(chapters), size=44),
    ]
    cells = _grid(3, 2, x=160, y=320, width=480, height=150, gap_x=80, gap_y=40)
    chapters.elements = [
        *copy.deepcopy(letterbox),
        _text(theme, tr("CHAPITRES"), Rect(160, 80, 1600, 130), size=110, title=True),
        _shape(Rect(860, 220, 200, 6), theme.accent),
        *(
            _button(theme, tr("Chapitre {number}").format(number=n), cell, _chapter(film, n))
            for n, cell in enumerate(cells, 1)
        ),
        _button(theme, tr("Retour"), Rect(810, 830, 300, 90), _show()),
    ]
    return _project([film], [_finish(main), _finish(chapters)])


_CLASSIC = _Theme(
    background="#0E1A2F",
    title_font="Georgia",
    font="Georgia",
    text="#F4ECD8",
    muted="#B8AE98",
    accent="#D4AF37",
    title_bold=False,
    button_bold=False,
    buttons=_style(
        (TRANSPARENT, TRANSPARENT, "#F4ECD8"),
        ("#D4AF3726", "#D4AF37", "#F6D77A"),
        ("#D4AF37", "#D4AF37", "#0E1A2F"),
        border=0,
        focus_border=3,
        radius=4,
    ),
)


def _classic_frame(theme: _Theme) -> list[ShapeElement]:
    return [
        _shape(Rect(80, 60, 1760, 960), TRANSPARENT, stroke="#D4AF37B3", stroke_width=3),
        _shape(Rect(100, 80, 1720, 920), TRANSPARENT, stroke="#D4AF3759", stroke_width=1),
    ]


def _movie_and_bonuses() -> Project:
    """A movie, four chapters and three bonuses, in a golden frame on navy blue."""
    theme = _CLASSIC
    film = Title(name=tr("Film"))
    bonuses = [Title(name=tr("Bonus {number}").format(number=n)) for n in (1, 2, 3)]
    main = _menu(tr("Menu principal"), theme)
    chapters = _menu(tr("Chapitres"), theme)
    extras = _menu(tr("Bonus"), theme)
    for bonus in bonuses:
        bonus.end_action = _show(extras)  # after a bonus, back to the list of bonuses
    main.elements = [
        *_classic_frame(theme),
        _text(theme, tr("Titre du film"), Rect(160, 250, 1600, 150), size=110, title=True),
        _shape(Rect(760, 430, 400, 2), theme.accent),
        _shape(Rect(950, 421, 20, 20), theme.accent, ellipse=True),
        _text(
            theme,
            tr("Édition spéciale"),
            Rect(160, 470, 1600, 64),
            size=42,
            italic=True,
            color=theme.accent,
        ),
        _button(theme, trc("bouton de menu", "Lecture"), Rect(330, 760, 360, 90), _play(film)),
        _button(theme, tr("Chapitres"), Rect(780, 760, 360, 90), _show(chapters)),
        _button(theme, tr("Bonus"), Rect(1230, 760, 360, 90), _show(extras)),
    ]
    cells = _grid(2, 2, x=390, y=360, width=520, height=120, gap_x=100, gap_y=40)
    chapters.elements = [
        *_classic_frame(theme),
        _text(theme, tr("Chapitres"), Rect(160, 120, 1600, 120), size=84, title=True),
        _shape(Rect(810, 250, 300, 2), theme.accent),
        *(
            _button(theme, tr("Chapitre {number}").format(number=n), cell, _chapter(film, n))
            for n, cell in enumerate(cells, 1)
        ),
        _button(theme, tr("Retour"), Rect(810, 800, 300, 90), _show()),
    ]
    extras.elements = [
        *_classic_frame(theme),
        _text(theme, tr("Bonus"), Rect(160, 120, 1600, 120), size=84, title=True),
        _shape(Rect(810, 250, 300, 2), theme.accent),
        *(
            _button(theme, bonus.name, Rect(610, 340 + 130 * k, 700, 100), _play(bonus))
            for k, bonus in enumerate(bonuses)
        ),
        _button(theme, tr("Retour"), Rect(810, 800, 300, 90), _show()),
    ]
    return _project([film, *bonuses], [_finish(main), _finish(chapters), _finish(extras)])


_MODERN = _Theme(
    background="#0F172A",
    title_font="Verdana",
    font="Verdana",
    text="#F8FAFC",
    muted="#94A3B8",
    accent="#14B8A6",
    buttons=_style(
        ("#1E293B", "#334155", "#E2E8F0"),
        ("#14B8A6", "#F8FAFC", "#0F172A"),
        ("#F8FAFC", "#F8FAFC", "#0F172A"),
        border=2,
        focus_border=3,
        radius=14,
    ),
)


def _series() -> Project:
    """Six episodes that follow one another, and "Play all"; flat, slate and teal."""
    theme = _MODERN
    episodes = [Title(name=tr("Épisode {number}").format(number=n)) for n in range(1, 7)]
    for episode, following in itertools.pairwise(episodes):
        episode.end_action = _play(following)  # the last one goes back to the menu
    main = _menu(tr("Menu principal"), theme)
    primary = _style(
        ("#14B8A6", "#14B8A6", "#0F172A"),
        ("#F8FAFC", "#14B8A6", "#0F172A"),
        ("#0D9488", "#F8FAFC", "#F8FAFC"),
        border=2,
        focus_border=4,
        radius=14,
    )
    cells = _grid(3, 2, x=140, y=520, width=520, height=180, gap_x=40, gap_y=40)
    main.elements = [
        _shape(Rect(1320, 40, 440, 440), "#14B8A61F", ellipse=True),
        _shape(
            Rect(1560, 90, 220, 220), TRANSPARENT, ellipse=True, stroke="#14B8A6", stroke_width=3
        ),
        _shape(Rect(140, 128, 10, 170), theme.accent),
        _text(
            theme,
            tr("Saison 1"),
            Rect(180, 110, 1000, 120),
            size=96,
            title=True,
            align=TextAlign.LEFT,
        ),
        _text(
            theme,
            tr("Titre de la série"),
            Rect(180, 230, 1000, 60),
            size=38,
            color=theme.muted,
            align=TextAlign.LEFT,
        ),
        _button(theme, tr("Tout lire"), Rect(140, 350, 400, 96), _play(episodes[0]), style=primary),
        *(
            _button(theme, episode.name, cell, _play(episode))
            for episode, cell in zip(episodes, cells, strict=True)
        ),
    ]
    return _project(episodes, [_finish(main)])


_BRIGHT = _Theme(
    background="#F5EEE6",
    title_font="Trebuchet MS",
    font="Trebuchet MS",
    text="#3D405B",
    muted="#6B6E85",
    accent="#E07A5F",
    buttons=_style(
        ("#FFFFFFD9", "#3D405B33", "#3D405B"),
        ("#E07A5F", "#E07A5F", "#FFFFFF"),
        ("#81B29A", "#81B29A", "#FFFFFF"),
        border=2,
        radius=50,
    ),
)


def _memories() -> Project:
    """Eight videos, each one back to the menu; light and warm."""
    theme = _BRIGHT
    videos = [Title(name=tr("Vidéo {number}").format(number=n)) for n in range(1, 9)]
    main = _menu(tr("Menu principal"), theme)
    cells = _grid(2, 4, x=190, y=330, width=740, height=100, gap_x=60, gap_y=30)
    main.elements = [
        _shape(Rect(30, 30, 280, 280), "#E07A5F33", ellipse=True),
        _shape(Rect(1650, 830, 230, 230), "#81B29A40", ellipse=True),
        _shape(Rect(1660, 90, 120, 120), "#F2CC8FB3", ellipse=True),
        _shape(Rect(200, 860, 90, 90), "#F2CC8FB3", ellipse=True),
        _text(theme, tr("Nos souvenirs"), Rect(160, 90, 1600, 130), size=104, title=True),
        _text(
            theme,
            tr("Vacances, fêtes et moments partagés"),
            Rect(160, 220, 1600, 56),
            size=36,
            color=theme.muted,
        ),
        *(
            _button(theme, video.name, cell, _play(video))
            for video, cell in zip(videos, cells, strict=True)
        ),
    ]
    return _project(videos, [_finish(main)])


_MINIMAL = _Theme(
    background="#000000",
    title_font="Arial",
    font="Arial",
    text="#FFFFFF",
    muted="#8A8A8A",
    accent="#FFFFFF",
    title_bold=False,
    button_bold=False,
    buttons=_style(
        (TRANSPARENT, "#FFFFFF59", "#FFFFFF"),
        ("#FFFFFF", "#FFFFFF", "#000000"),
        ("#8A8A8A", "#FFFFFF", "#FFFFFF"),
        border=2,
        radius=45,
    ),
)


def _direct_play() -> Project:
    """The movie starts as soon as the disc is in; its menu (Top Menu key) has six chapters."""
    theme = _MINIMAL
    film = Title(name=tr("Film"))
    main = _menu(tr("Menu principal"), theme)
    main.elements = [
        _text(theme, tr("Titre du film"), Rect(160, 280, 1600, 120), size=84, title=True),
        _shape(Rect(910, 430, 100, 2), theme.accent),
        _button(theme, trc("bouton de menu", "Lecture"), Rect(810, 500, 300, 90), _play(film)),
        _text(theme, tr("Chapitres"), Rect(160, 680, 1600, 50), size=30, color=theme.muted),
        *(
            _button(
                theme, str(n), Rect(615 + 120 * (n - 1), 750, 90, 90), _chapter(film, n), size=36
            )
            for n in range(1, 7)
        ),
    ]
    return _project([film], [_finish(main)], first_play=_play(film))


_NEON = _Theme(
    background="#0A0314",
    title_font="Impact",
    font="Arial",
    text="#FFFFFF",
    muted="#C4B5FD",
    accent="#FF2BD6",
    title_bold=False,
    buttons=_style(
        ("#FFFFFF0D", "#FF2BD6A6", "#F5F3FF"),
        ("#FF2BD6", "#FFFFFF", "#FFFFFF"),
        ("#22D3EE", "#FFFFFF", "#0A0314"),
        border=2,
        focus_border=3,
        radius=42,
    ),
)


def _concert() -> Project:
    """A concert cut into ten songs (its chapters); neon on deep purple."""
    theme = _NEON
    concert = Title(name=tr("Concert"))
    main = _menu(tr("Menu principal"), theme)
    songs = _menu(tr("Morceaux"), theme)
    main.elements = [
        _shape(Rect(160, 262, 640, 16), "#FF2BD633"),
        _shape(Rect(160, 268, 640, 4), "#FF2BD6"),
        _shape(Rect(1120, 652, 640, 16), "#22D3EE33"),
        _shape(Rect(1120, 658, 640, 4), "#22D3EE"),
        _text(theme, tr("EN CONCERT"), Rect(160, 300, 1600, 190), size=160, title=True),
        _text(theme, tr("Nom de l'artiste"), Rect(160, 500, 1600, 70), size=48, color="#22D3EE"),
        _button(theme, tr("Tout le concert"), Rect(540, 760, 400, 96), _play(concert)),
        _button(theme, tr("Morceaux"), Rect(980, 760, 400, 96), _show(songs)),
    ]
    cells = _grid(2, 5, x=160, y=250, width=780, height=84, gap_x=40, gap_y=26)
    songs.elements = [
        _text(theme, tr("MORCEAUX"), Rect(160, 70, 1600, 120), size=100, title=True),
        _shape(Rect(860, 196, 200, 4), theme.accent),
        *(
            _button(
                theme,
                tr("{number:02d} · Morceau {number}").format(number=n),
                cell,
                _chapter(concert, n),
                size=36,
            )
            for n, cell in enumerate(cells, 1)
        ),
        _button(theme, tr("Retour"), Rect(810, 840, 300, 84), _show(), size=36),
    ]
    return _project([concert], [_finish(main), _finish(songs)])


def templates() -> list[Template]:
    """The catalog, in the language of the interface; the empty project comes first."""
    return [
        Template(
            BLANK, tr("Projet vide"), tr("Un menu principal vide, à composer soi-même."), _blank
        ),
        Template(
            "movie",
            tr("Film"),
            tr("Un film et un menu de 6 chapitres, sur un fond noir de cinéma."),
            _movie,
        ),
        Template(
            "movie-bonuses",
            tr("Film et bonus"),
            tr(
                "Un film, 4 chapitres et 3 bonus, dans un cadre doré. "
                "Après un bonus, retour au menu des bonus."
            ),
            _movie_and_bonuses,
        ),
        Template(
            "series",
            tr("Série"),
            tr("6 épisodes et « Tout lire » : chaque épisode enchaîne sur le suivant."),
            _series,
        ),
        Template(
            "memories",
            tr("Souvenirs"),
            tr("8 vidéos sur un fond clair et coloré ; chacune revient au menu."),
            _memories,
        ),
        Template(
            "direct-play",
            tr("Lecture directe"),
            tr(
                "Le film démarre dès l'insertion du disque ; "
                "son menu (touche Top Menu) donne accès à 6 chapitres."
            ),
            _direct_play,
        ),
        Template(
            "concert",
            tr("Concert"),
            tr("Un concert découpé en 10 morceaux, sur un fond néon."),
            _concert,
        ),
    ]


def get_template(key: str) -> Template:
    """The template ``key`` of the catalog; ``KeyError`` if it does not exist."""
    for template in templates():
        if template.key == key:
            return template
    raise KeyError(key)


def build_template(key: str) -> Project:
    """New project made from the template ``key``; ``KeyError`` if it does not exist."""
    return get_template(key).build()
