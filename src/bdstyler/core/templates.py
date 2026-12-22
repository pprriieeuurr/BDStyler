"""Ready-made projects, offered when BDStyler starts and by File → New project.

Each template gives menus already laid out and wired to *slots*: titles that wait for their
video (:mod:`bdstyler.core.slots`). The user brings the videos; the buttons, the menus, the
navigation and the end of playback are already there. The templates differ by their structure
(a movie and its chapters, a movie and its bonuses, episodes that follow one another, a
collection, a disc that starts the movie, a concert cut into songs, a wedding, a birthday, a
trip, a match, a show) and by their layout. Each one comes in *variants*, its colors: the first
one is the usual look.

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
from bdstyler.core.palette import coloring_of_variants, disc_color_uses
from bdstyler.core.video_format import apply_video_format
from bdstyler.i18n import tr, tr_noop, trc
from bdstyler.models import (
    TRANSPARENT,
    Action,
    ActionKind,
    Background,
    Button,
    ButtonStyle,
    Coloring,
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
    VideoFormat,
)

__all__ = [
    "BLANK",
    "Template",
    "Variant",
    "build_template",
    "get_template",
    "infer_coloring",
    "templates",
]

#: Key of the empty project (a main menu without elements).
BLANK = "blank"


@dataclass(frozen=True, slots=True)
class Variant:
    """A look of a template, one choice of its colors."""

    key: str
    name: str  # in the language of the interface


@dataclass(frozen=True, slots=True)
class _Theme:
    """Colors and fonts of a template in one of its variants."""

    background: str
    title_font: str
    font: str
    text: str
    muted: str
    accent: str
    buttons: ButtonStyle
    title_bold: bool = True
    button_bold: bool = True
    second: str = ""  # a second color of the decoration
    third: str = ""  # and a third one
    primary: ButtonStyle | None = None  # the style of the button that stands out


@dataclass(frozen=True, slots=True)
class _Look:
    key: str
    name: str  # translated when shown
    theme: _Theme


@dataclass(frozen=True, slots=True)
class Template:
    """A template of the catalog: what the File view shows, and how to build it."""

    key: str
    name: str
    description: str
    builder: Callable[..., Project] = field(repr=False)
    looks: tuple[_Look, ...] = field(default=(), repr=False)  # the usual one first

    @property
    def variants(self) -> list[Variant]:
        """Its looks, the usual one first; none for the empty project."""
        return [Variant(look.key, tr(look.name)) for look in self.looks]

    def build(self, variant: str | None = None, video_format: VideoFormat | None = None) -> Project:
        """A new project with the colors of ``variant`` (the usual ones by default), and how
        they follow the other variants (:attr:`~bdstyler.models.project.Project.coloring`);
        ``KeyError`` if the template has no such variant. ``video_format``: the format of the
        disc (1080 by default): the menus are drawn in 1080 coordinates and taken to 1280 × 720
        for a 720 disc (:mod:`bdstyler.core.menu_scaling`).
        """
        keys = [look.key for look in self.looks]
        if variant is not None and variant not in keys:
            raise KeyError(variant)
        if not self.looks:
            project = self.builder()
        else:
            chosen = 0 if variant is None else keys.index(variant)
            builds = [self.builder(look.theme) for look in self.looks]
            project = builds[chosen]
            project.coloring = coloring_of_variants(self.key, keys, builds, chosen)
        if video_format is not None:
            apply_video_format(project, video_format)
        return project


# --------------------------------------------------------------------------- #
# Building blocks
# --------------------------------------------------------------------------- #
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


def _faded(color: str, alpha: str) -> str:
    """``color`` ("#RRGGBB") with the opacity ``alpha`` (two hexadecimal digits)."""
    return color[:7] + alpha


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
    shape: ShapeKind = ShapeKind.RECTANGLE,
    stroke: str = TRANSPARENT,
    stroke_width: int = 0,
    radius: int = 0,
    rotation: int = 0,
) -> ShapeElement:
    """Decoration: locked, so that it does not move when the buttons around it are clicked."""
    return ShapeElement(
        name=tr("Décor"),
        rect=rect,
        shape=shape,
        fill=fill,
        stroke_color=stroke,
        stroke_width=stroke_width,
        corner_radius=radius,
        rotation=rotation,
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


def _follow_one_another(titles: list[Title]) -> None:
    """Each title goes on to the next one; the last one goes back to the menu."""
    for title, following in itertools.pairwise(titles):
        title.end_action = _play(following)


# --------------------------------------------------------------------------- #
# The templates
# --------------------------------------------------------------------------- #
def _blank() -> Project:
    return Project.new()


def _cinema(
    background: str,
    text: str,
    muted: str,
    accent: str,
    button_text: str = "#E5E5E5",
    on_accent: str = "#FFFFFF",
) -> _Theme:
    return _Theme(
        background=background,
        title_font="Impact",
        font="Arial",
        text=text,
        muted=muted,
        accent=accent,
        title_bold=False,
        buttons=_style(
            ("#FFFFFF0F", "#FFFFFF40", button_text),
            (accent, accent, on_accent),
            (text, text, background),
            border=2,
            radius=8,
        ),
    )


def _movie(theme: _Theme) -> Project:
    """One movie, a menu of six chapters; dark, with a colored frame."""
    film = Title(name=tr("Film"))
    main = _menu(tr("Menu principal"), theme)
    chapters = _menu(tr("Chapitres"), theme)
    letterbox = [
        _shape(Rect(0, 0, 1920, 8), theme.accent),
        _shape(Rect(0, 1072, 1920, 8), theme.accent),
    ]
    main.elements = [
        _shape(Rect(1180, 40, 700, 700), _faded(theme.accent, "14"), shape=ShapeKind.ELLIPSE),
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


def _classic(background: str, text: str, muted: str, accent: str, light: str) -> _Theme:
    return _Theme(
        background=background,
        title_font="Georgia",
        font="Georgia",
        text=text,
        muted=muted,
        accent=accent,
        title_bold=False,
        button_bold=False,
        buttons=_style(
            (TRANSPARENT, TRANSPARENT, text),
            (_faded(accent, "26"), accent, light),
            (accent, accent, background),
            border=0,
            focus_border=3,
            radius=4,
        ),
    )


def _classic_frame(theme: _Theme) -> list[ShapeElement]:
    return [
        _shape(
            Rect(80, 60, 1760, 960),
            TRANSPARENT,
            stroke=_faded(theme.accent, "B3"),
            stroke_width=3,
        ),
        _shape(
            Rect(100, 80, 1720, 920),
            TRANSPARENT,
            stroke=_faded(theme.accent, "59"),
            stroke_width=1,
        ),
    ]


def _movie_and_bonuses(theme: _Theme) -> Project:
    """A movie, four chapters and three bonuses, in a golden frame."""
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
        _shape(Rect(950, 421, 20, 20), theme.accent, shape=ShapeKind.ELLIPSE),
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


def _slate(
    background: str,
    card: str,
    edge: str,
    accent: str,
    accent_dark: str,
    text: str,
    muted: str,
    button_text: str,
    on_accent: str = "",
) -> _Theme:
    on_accent = on_accent or background
    return _Theme(
        background=background,
        title_font="Verdana",
        font="Verdana",
        text=text,
        muted=muted,
        accent=accent,
        buttons=_style(
            (card, edge, button_text),
            (accent, text, on_accent),
            (text, text, background),
            border=2,
            focus_border=3,
            radius=14,
        ),
        primary=_style(
            (accent, accent, on_accent),
            (text, accent, background),
            (accent_dark, text, text),
            border=2,
            focus_border=4,
            radius=14,
        ),
    )


def _series(theme: _Theme) -> Project:
    """Six episodes that follow one another, and "Play all"; flat."""
    episodes = [Title(name=tr("Épisode {number}").format(number=n)) for n in range(1, 7)]
    _follow_one_another(episodes)
    main = _menu(tr("Menu principal"), theme)
    cells = _grid(3, 2, x=140, y=520, width=520, height=180, gap_x=40, gap_y=40)
    main.elements = [
        _shape(Rect(1320, 40, 440, 440), _faded(theme.accent, "1F"), shape=ShapeKind.ELLIPSE),
        _shape(
            Rect(1560, 90, 220, 220),
            TRANSPARENT,
            shape=ShapeKind.ELLIPSE,
            stroke=theme.accent,
            stroke_width=3,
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
        _button(
            theme,
            tr("Tout lire"),
            Rect(140, 350, 400, 96),
            _play(episodes[0]),
            style=theme.primary,
        ),
        *(
            _button(theme, episode.name, cell, _play(episode))
            for episode, cell in zip(episodes, cells, strict=True)
        ),
    ]
    return _project(episodes, [_finish(main)])


def _bright(
    background: str,
    text: str,
    muted: str,
    accent: str,
    second: str,
    third: str,
    card: str = "#FFFFFFD9",
    on_accent: str = "#FFFFFF",
) -> _Theme:
    return _Theme(
        background=background,
        title_font="Trebuchet MS",
        font="Trebuchet MS",
        text=text,
        muted=muted,
        accent=accent,
        second=second,
        third=third,
        buttons=_style(
            (card, _faded(text, "33"), text),
            (accent, accent, on_accent),
            (second, second, on_accent),
            border=2,
            radius=50,
        ),
    )


def _memories(theme: _Theme) -> Project:
    """Eight videos, each one back to the menu; round shapes."""
    videos = [Title(name=tr("Vidéo {number}").format(number=n)) for n in range(1, 9)]
    main = _menu(tr("Menu principal"), theme)
    cells = _grid(2, 4, x=190, y=330, width=740, height=100, gap_x=60, gap_y=30)
    round_ = ShapeKind.ELLIPSE
    main.elements = [
        _shape(Rect(30, 30, 280, 280), _faded(theme.accent, "33"), shape=round_),
        _shape(Rect(1650, 830, 230, 230), _faded(theme.second, "40"), shape=round_),
        _shape(Rect(1660, 90, 120, 120), _faded(theme.third, "B3"), shape=round_),
        _shape(Rect(200, 860, 90, 90), _faded(theme.third, "B3"), shape=round_),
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


def _minimal(background: str, text: str, muted: str, accent: str, pressed: str = "") -> _Theme:
    return _Theme(
        background=background,
        title_font="Arial",
        font="Arial",
        text=text,
        muted=muted,
        accent=accent,
        title_bold=False,
        button_bold=False,
        buttons=_style(
            (TRANSPARENT, _faded(text, "59"), text),
            (accent, accent, background),
            (pressed or muted, accent, text),
            border=2,
            radius=45,
        ),
    )


def _direct_play(theme: _Theme) -> Project:
    """The movie starts as soon as the disc is in; its menu (Top Menu key) has six chapters."""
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


def _neon(
    background: str,
    muted: str,
    accent: str,
    second: str,
    button_text: str = "#F5F3FF",
    on_accent: str = "#FFFFFF",
) -> _Theme:
    return _Theme(
        background=background,
        title_font="Impact",
        font="Arial",
        text="#FFFFFF",
        muted=muted,
        accent=accent,
        second=second,
        title_bold=False,
        buttons=_style(
            ("#FFFFFF0D", _faded(accent, "A6"), button_text),
            (accent, "#FFFFFF", on_accent),
            (second, "#FFFFFF", background),
            border=2,
            focus_border=3,
            radius=42,
        ),
    )


def _concert(theme: _Theme) -> Project:
    """A concert cut into ten songs (its chapters); glowing lines on a dark stage."""
    concert = Title(name=tr("Concert"))
    main = _menu(tr("Menu principal"), theme)
    songs = _menu(tr("Morceaux"), theme)
    main.elements = [
        _shape(Rect(160, 262, 640, 16), _faded(theme.accent, "33")),
        _shape(Rect(160, 268, 640, 4), theme.accent),
        _shape(Rect(1120, 652, 640, 16), _faded(theme.second, "33")),
        _shape(Rect(1120, 658, 640, 4), theme.second),
        _text(theme, tr("EN CONCERT"), Rect(160, 300, 1600, 190), size=160, title=True),
        _text(theme, tr("Nom de l'artiste"), Rect(160, 500, 1600, 70), size=48, color=theme.second),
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


def _romance(background: str, text: str, muted: str, accent: str) -> _Theme:
    return _Theme(
        background=background,
        title_font="Georgia",
        font="Georgia",
        text=text,
        muted=muted,
        accent=accent,
        title_bold=False,
        button_bold=False,
        buttons=_style(
            ("#FFFFFFB3", _faded(accent, "80"), text),
            (accent, accent, "#FFFFFF"),
            (text, text, background),
            border=2,
            focus_border=3,
            radius=8,
        ),
        primary=_style(
            (accent, accent, "#FFFFFF"),
            (text, accent, background),
            (accent, text, background),
            border=2,
            focus_border=4,
            radius=45,
        ),
    )


def _wedding(theme: _Theme) -> Project:
    """The four moments of a wedding, which follow one another, under their names."""
    moments = [
        Title(name=name)
        for name in (tr("La cérémonie"), tr("Le vin d'honneur"), tr("Le repas"), tr("La soirée"))
    ]
    _follow_one_another(moments)
    main = _menu(tr("Menu principal"), theme)
    cells = _grid(2, 2, x=290, y=640, width=640, height=110, gap_x=60, gap_y=40)
    main.elements = [
        _shape(
            Rect(60, 60, 1800, 960), TRANSPARENT, stroke=_faded(theme.accent, "99"), stroke_width=2
        ),
        _text(
            theme,
            tr("Prénom & Prénom"),
            Rect(160, 140, 1600, 150),
            size=112,
            title=True,
            italic=True,
        ),
        _text(theme, tr("Date du mariage"), Rect(160, 310, 1600, 56), size=38, color=theme.muted),
        _shape(Rect(720, 410, 180, 2), theme.accent),
        _shape(Rect(932, 386, 56, 50), theme.accent, shape=ShapeKind.HEART),
        _shape(Rect(1020, 410, 180, 2), theme.accent),
        _button(
            theme,
            tr("Tout lire"),
            Rect(760, 490, 400, 90),
            _play(moments[0]),
            style=theme.primary,
        ),
        *(
            _button(theme, moment.name, cell, _play(moment))
            for moment, cell in zip(moments, cells, strict=True)
        ),
    ]
    return _project(moments, [_finish(main)])


def _party(
    background: str,
    text: str,
    muted: str,
    accent: str,
    second: str,
    third: str,
    card: str = "#FFFFFF",
) -> _Theme:
    return _Theme(
        background=background,
        title_font="Trebuchet MS",
        font="Trebuchet MS",
        text=text,
        muted=muted,
        accent=accent,
        second=second,
        third=third,
        buttons=_style(
            (card, _faded(accent, "66"), text),
            (accent, accent, "#FFFFFF"),
            (second, second, "#FFFFFF"),
            border=3,
            radius=60,
        ),
    )


def _balloon(theme: _Theme, x: int, y: int, width: int, color: str) -> list[ShapeElement]:
    """A balloon, its knot and its string."""
    height = width * 5 // 4
    middle = x + width // 2
    return [
        _shape(Rect(middle - 1, y + height + 18, 3, 150), _faded(theme.muted, "80")),
        _shape(Rect(x, y, width, height), color, shape=ShapeKind.ELLIPSE),
        _shape(Rect(middle - 16, y + height - 4, 32, 26), color, shape=ShapeKind.TRIANGLE),
    ]


def _birthday(theme: _Theme) -> Project:
    """Four videos of a party, each one back to the menu; balloons and confetti."""
    videos = [
        Title(name=name)
        for name in (tr("La fête"), tr("Le gâteau"), tr("Les cadeaux"), tr("Les messages"))
    ]
    main = _menu(tr("Menu principal"), theme)
    cells = _grid(2, 2, x=330, y=460, width=600, height=140, gap_x=60, gap_y=40)
    confetti = [
        (480, 70, 30, theme.third),
        (1420, 60, 26, theme.accent),
        (150, 690, 34, theme.second),
        (270, 870, 24, theme.third),
        (1760, 500, 30, theme.second),
        (1650, 700, 22, theme.accent),
        (560, 870, 26, theme.accent),
        (900, 930, 22, theme.second),
        (1160, 860, 30, theme.third),
    ]
    main.elements = [
        *_balloon(theme, 110, 100, 150, theme.accent),
        *_balloon(theme, 235, 210, 120, theme.second),
        *_balloon(theme, 1650, 100, 150, theme.third),
        *_balloon(theme, 1540, 220, 115, theme.accent),
        *(
            _shape(Rect(x, y, size, size), color, shape=ShapeKind.DIAMOND)
            for x, y, size, color in confetti
        ),
        _shape(Rect(160, 540, 80, 76), theme.third, shape=ShapeKind.STAR),
        _shape(Rect(1690, 580, 70, 66), theme.accent, shape=ShapeKind.STAR),
        _shape(Rect(1380, 830, 360, 180), theme.accent, shape=ShapeKind.SPEECH_BUBBLE, radius=40),
        _text(theme, tr("Surprise !"), Rect(1380, 866, 360, 70), size=48, color="#FFFFFF"),
        _text(theme, tr("Joyeux anniversaire !"), Rect(380, 140, 1160, 120), size=84, title=True),
        _text(theme, tr("Prénom, 10 ans"), Rect(380, 290, 1160, 60), size=40, color=theme.muted),
        *(
            _button(theme, video.name, cell, _play(video), size=44)
            for video, cell in zip(videos, cells, strict=True)
        ),
    ]
    return _project(videos, [_finish(main)])


def _voyage(
    background: str,
    text: str,
    muted: str,
    accent: str,
    second: str,
    card: str = "#FFFFFFCC",
    on_accent: str = "#FFFFFF",
) -> _Theme:
    return _Theme(
        background=background,
        title_font="Georgia",
        font="Verdana",
        text=text,
        muted=muted,
        accent=accent,
        second=second,
        buttons=_style(
            (card, _faded(text, "33"), text),
            (accent, accent, on_accent),
            (second, second, on_accent),
            border=2,
            radius=16,
        ),
        primary=_style(
            (accent, accent, on_accent),
            (text, accent, background),
            (second, text, on_accent),
            border=2,
            focus_border=4,
            radius=48,
        ),
    )


#: Where the pin of each stop of the trip stands (its point).
_STOPS = ((300, 600), (740, 500), (1180, 620), (1620, 510))


def _pin(theme: _Theme, x: int, y: int, color: str) -> list[ShapeElement]:
    """A pin of a map, its point at (x, y)."""
    return [
        _shape(Rect(x - 32, y - 72, 64, 72), color, shape=ShapeKind.TRIANGLE, rotation=180),
        _shape(Rect(x - 45, y - 140, 90, 90), color, shape=ShapeKind.ELLIPSE),
        _shape(Rect(x - 16, y - 111, 32, 32), theme.background, shape=ShapeKind.ELLIPSE),
    ]


def _route(theme: _Theme) -> list[ShapeElement]:
    """Dots from each stop to the next."""
    dots = []
    for (x0, y0), (x1, y1) in itertools.pairwise(_STOPS):
        for step in range(1, 10):
            along = step / 10
            x = x0 + (x1 - x0) * along
            y = y0 + (y1 - y0) * along - 70 * 4 * along * (1 - along)  # a gentle curve
            dots.append(
                _shape(
                    Rect(round(x) - 6, round(y) - 6, 12, 12),
                    _faded(theme.muted, "CC"),
                    shape=ShapeKind.ELLIPSE,
                )
            )
    return dots


def _travel(theme: _Theme) -> Project:
    """Four stops of a trip that follow one another, on a route, and "The whole trip"."""
    stops = [Title(name=tr("Étape {number}").format(number=n)) for n in range(1, 5)]
    _follow_one_another(stops)
    main = _menu(tr("Menu principal"), theme)
    main.elements = [
        *_route(theme),
        *(
            shape
            for number, (x, y) in enumerate(_STOPS)
            for shape in _pin(theme, x, y, theme.accent if number % 2 == 0 else theme.second)
        ),
        _text(theme, tr("Notre voyage"), Rect(160, 80, 1600, 130), size=100, title=True),
        _text(
            theme, tr("Pays, ville ou année"), Rect(160, 220, 1600, 56), size=36, color=theme.muted
        ),
        *(
            _button(theme, stop.name, Rect(x - 170, 680, 340, 100), _play(stop))
            for stop, (x, _y) in zip(stops, _STOPS, strict=True)
        ),
        _button(
            theme,
            tr("Tout le voyage"),
            Rect(710, 860, 500, 96),
            _play(stops[0]),
            style=theme.primary,
        ),
    ]
    return _project(stops, [_finish(main)])


def _stadium(
    background: str, muted: str, accent: str, second: str, on_accent: str = "#FFFFFF"
) -> _Theme:
    return _Theme(
        background=background,
        title_font="Impact",
        font="Arial",
        text="#FFFFFF",
        muted=muted,
        accent=accent,
        second=second,
        title_bold=False,
        buttons=_style(
            (_faded(second, "B3"), _faded(accent, "80"), "#FFFFFF"),
            (accent, accent, on_accent),
            ("#FFFFFF", "#FFFFFF", background),
            border=2,
            focus_border=3,
            radius=4,
        ),
        primary=_style(
            (accent, accent, on_accent),
            ("#FFFFFF", accent, background),
            (second, "#FFFFFF", "#FFFFFF"),
            border=2,
            focus_border=4,
            radius=4,
        ),
    )


def _stripes(theme: _Theme) -> list[ShapeElement]:
    """Slanted stripes in two corners; short enough to leave the long titles clear."""
    slanted = ShapeKind.PARALLELOGRAM
    return [
        _shape(Rect(0, 90, 470, 36), theme.accent, shape=slanted),
        _shape(Rect(0, 142, 350, 18), theme.second, shape=slanted),
        _shape(Rect(1450, 940, 470, 36), theme.accent, shape=slanted),
        _shape(Rect(1570, 992, 350, 18), theme.second, shape=slanted),
    ]


def _arrows(theme: _Theme, y: int, size: int) -> list[ShapeElement]:
    """Three chevrons side by side, centered at ``y``."""
    left = 960 - size * 5 // 3
    return [
        _shape(
            Rect(left + number * (size * 7 // 6), y, size, size),
            theme.accent,
            shape=ShapeKind.CHEVRON,
        )
        for number in range(3)
    ]


def _sport(theme: _Theme) -> Project:
    """A match, six of its highlights (chapters) and the interviews."""
    match = Title(name=tr("Match"))
    interviews = Title(name=tr("Interviews"))
    main = _menu(tr("Menu principal"), theme)
    highlights = _menu(tr("Temps forts"), theme)
    main.elements = [
        *_stripes(theme),
        _text(
            theme,
            tr("LE GRAND MATCH"),
            Rect(160, 250, 1600, 190),
            size=160,
            title=True,
            italic=True,
        ),
        *_arrows(theme, 460, 60),
        _text(theme, tr("Équipe A – Équipe B"), Rect(160, 550, 1600, 70), size=52),
        _button(
            theme, tr("Voir le match"), Rect(220, 730, 480, 100), _play(match), style=theme.primary
        ),
        _button(theme, tr("Temps forts"), Rect(740, 730, 440, 100), _show(highlights)),
        _button(theme, tr("Interviews"), Rect(1220, 730, 440, 100), _play(interviews)),
    ]
    cells = _grid(3, 2, x=160, y=350, width=500, height=150, gap_x=50, gap_y=40)
    highlights.elements = [
        *_stripes(theme),
        _text(
            theme,
            tr("TEMPS FORTS"),
            Rect(160, 100, 1600, 140),
            size=110,
            title=True,
            italic=True,
        ),
        *_arrows(theme, 260, 40),
        *(
            _button(theme, tr("Temps fort {number}").format(number=n), cell, _chapter(match, n))
            for n, cell in enumerate(cells, 1)
        ),
        _button(theme, tr("Retour"), Rect(810, 780, 300, 90), _show()),
    ]
    return _project([match, interviews], [_finish(main), _finish(highlights)])


def _stage(background: str, text: str, muted: str, accent: str, curtain: str, fold: str) -> _Theme:
    return _Theme(
        background=background,
        title_font="Georgia",
        font="Georgia",
        text=text,
        muted=muted,
        accent=accent,
        second=curtain,
        third=fold,
        button_bold=False,
        buttons=_style(
            (_faded(curtain, "CC"), _faded(accent, "80"), text),
            (accent, accent, background),
            (text, text, background),
            border=2,
            focus_border=3,
            radius=10,
        ),
        primary=_style(
            (accent, accent, background),
            (text, accent, background),
            (curtain, accent, text),
            border=2,
            focus_border=4,
            radius=50,
        ),
    )


def _curtains(theme: _Theme) -> list[ShapeElement]:
    """A curtain on each side, with its folds, and a valance of points along the top."""
    drapes = [
        _shape(Rect(0, 0, 180, 1080), theme.second),
        _shape(Rect(1740, 0, 180, 1080), theme.second),
        *(_shape(Rect(x, 0, 26, 1080), theme.third) for x in (36, 112, 1782, 1858)),
        _shape(Rect(180, 0, 1560, 44), theme.second),
    ]
    points = [
        _shape(
            Rect(180 + 130 * n, 44, 130, 50), theme.second, shape=ShapeKind.TRIANGLE, rotation=180
        )
        for n in range(12)
    ]
    return [*drapes, *points]


def _spectacle(theme: _Theme) -> Project:
    """A show in four acts (chapters) and its backstage, between two curtains."""
    show = Title(name=tr("Spectacle"))
    wings = Title(name=tr("Coulisses"))
    main = _menu(tr("Menu principal"), theme)
    cells = _grid(4, 1, x=250, y=690, width=330, height=90, gap_x=33, gap_y=0)
    main.elements = [
        *_curtains(theme),
        _shape(Rect(360, 180, 1200, 180), theme.accent, shape=ShapeKind.BANNER),
        _shape(Rect(260, 220, 64, 61), theme.accent, shape=ShapeKind.STAR),
        _shape(Rect(1596, 220, 64, 61), theme.accent, shape=ShapeKind.STAR),
        _text(
            theme,
            tr("LE SPECTACLE"),
            Rect(480, 212, 960, 120),
            size=88,
            title=True,
            color=theme.background,
        ),
        _text(
            theme, tr("Troupe, salle et date"), Rect(360, 400, 1200, 56), size=38, color=theme.muted
        ),
        _button(
            theme,
            tr("Voir le spectacle"),
            Rect(710, 520, 500, 100),
            _play(show),
            style=theme.primary,
        ),
        *(
            _button(theme, tr("Acte {number}").format(number=n), cell, _chapter(show, n))
            for n, cell in enumerate(cells, 1)
        ),
        _button(theme, tr("Coulisses"), Rect(760, 850, 400, 90), _play(wings)),
    ]
    return _project([show, wings], [_finish(main)])


# --------------------------------------------------------------------------- #
# The catalog
# --------------------------------------------------------------------------- #
_CINEMA = (
    _Look("red", tr_noop("Rouge"), _cinema("#0B0B10", "#F2F2F2", "#9CA3AF", "#C0262D")),
    _Look(
        "gold",
        tr_noop("Or"),
        _cinema("#0C0A06", "#F7F1E1", "#A89F8A", "#C9A227", "#EDE6D3", "#1A1405"),
    ),
    _Look(
        "midnight",
        tr_noop("Bleu nuit"),
        _cinema("#08101F", "#EAF1FF", "#8EA3C4", "#3B82F6", "#DCE6F7"),
    ),
)
_CLASSIC = (
    _Look(
        "navy", tr_noop("Marine"), _classic("#0E1A2F", "#F4ECD8", "#B8AE98", "#D4AF37", "#F6D77A")
    ),
    _Look(
        "burgundy",
        tr_noop("Bordeaux"),
        _classic("#2A0B12", "#F6EBDD", "#C3A99A", "#D8A657", "#F2C879"),
    ),
    _Look(
        "emerald",
        tr_noop("Émeraude"),
        _classic("#0B2A22", "#EFEBD8", "#A9B8A4", "#C8B273", "#E6D39B"),
    ),
)
_SLATE = (
    _Look(
        "teal",
        tr_noop("Sarcelle"),
        _slate(
            "#0F172A", "#1E293B", "#334155", "#14B8A6", "#0D9488", "#F8FAFC", "#94A3B8", "#E2E8F0"
        ),
    ),
    _Look(
        "amber",
        tr_noop("Ambre"),
        _slate(
            "#1C1917", "#292524", "#44403C", "#F59E0B", "#D97706", "#FAFAF9", "#A8A29E", "#E7E5E4"
        ),
    ),
    _Look(
        "violet",
        tr_noop("Violet"),
        _slate(
            "#16132B",
            "#231F42",
            "#38335E",
            "#8B5CF6",
            "#7C3AED",
            "#F7F5FF",
            "#A5A0C8",
            "#E4E0FA",
            "#FFFFFF",
        ),
    ),
)
_BRIGHT = (
    _Look(
        "coral",
        tr_noop("Corail"),
        _bright("#F5EEE6", "#3D405B", "#6B6E85", "#E07A5F", "#81B29A", "#F2CC8F"),
    ),
    _Look(
        "ocean",
        tr_noop("Océan"),
        _bright("#EAF4F7", "#1F3B4D", "#557184", "#1D7FA6", "#43AA8B", "#F9C74F"),
    ),
    _Look(
        "summer-night",
        tr_noop("Nuit d'été"),
        _bright("#1B1F3B", "#F4F1DE", "#B5B8D0", "#E07A5F", "#81B29A", "#F2CC8F", card="#FFFFFF14"),
    ),
)
_MINIMAL = (
    _Look("black", tr_noop("Noir"), _minimal("#000000", "#FFFFFF", "#8A8A8A", "#FFFFFF")),
    _Look("white", tr_noop("Blanc"), _minimal("#FFFFFF", "#111111", "#8A8A8A", "#111111")),
    _Look(
        "slate",
        tr_noop("Ardoise"),
        _minimal("#111827", "#F9FAFB", "#9CA3AF", "#60A5FA", pressed="#4B5563"),
    ),
)
_NEON = (
    _Look("neon", tr_noop("Néon"), _neon("#0A0314", "#C4B5FD", "#FF2BD6", "#22D3EE")),
    _Look(
        "electric",
        tr_noop("Électrique"),
        _neon("#030712", "#93C5FD", "#FACC15", "#3B82F6", "#EFF6FF", "#030712"),
    ),
    _Look(
        "embers",
        tr_noop("Braise"),
        _neon("#140604", "#FDBA74", "#F97316", "#EF4444", "#FFF1E6", "#140604"),
    ),
)
_ROMANCE = (
    _Look("ivory", tr_noop("Ivoire"), _romance("#F8F4EC", "#4A3F35", "#8C7B6B", "#B8935A")),
    _Look("blush", tr_noop("Rose poudré"), _romance("#FBEFF0", "#5C3A45", "#9A7480", "#C96B84")),
    _Look("sage", tr_noop("Sauge"), _romance("#EEF1EA", "#37433A", "#6F7F70", "#7C9A74")),
)
_PARTY = (
    _Look(
        "confetti",
        tr_noop("Confettis"),
        _party("#FFF8E7", "#3B2C59", "#6F5F8C", "#FF5D8F", "#3EC1D3", "#FFB703"),
    ),
    _Look(
        "blue",
        tr_noop("Bleu"),
        _party("#E8F1FF", "#14325C", "#4A678C", "#2F6FED", "#12B5A5", "#FFB703"),
    ),
    _Look(
        "night",
        tr_noop("Nuit festive"),
        _party("#1E1033", "#FFFFFF", "#C9B8E8", "#FF4FA3", "#39D0FF", "#FFD23F", card="#FFFFFF14"),
    ),
)
_VOYAGE = (
    _Look("sand", tr_noop("Sable"), _voyage("#F1E3C8", "#3E2F1C", "#7A6448", "#C0582B", "#2A7F7A")),
    _Look(
        "ocean",
        tr_noop("Océan"),
        _voyage(
            "#06283D",
            "#EAF6FF",
            "#9CC3DA",
            "#FF9F45",
            "#47B5FF",
            card="#FFFFFF14",
            on_accent="#06283D",
        ),
    ),
    _Look(
        "forest",
        tr_noop("Forêt"),
        _voyage(
            "#132A1B",
            "#EEF4E6",
            "#A7BFA0",
            "#E3B23C",
            "#6DA34D",
            card="#FFFFFF14",
            on_accent="#132A1B",
        ),
    ),
)
_STADIUM = (
    _Look(
        "pitch", tr_noop("Stade"), _stadium("#0B1F14", "#A8C3AF", "#9BE22D", "#1F7A3F", "#0B1F14")
    ),
    _Look("red", tr_noop("Rouge"), _stadium("#A4161A", "#F4C7C7", "#FFFFFF", "#660708", "#A4161A")),
    _Look("blue", tr_noop("Bleu"), _stadium("#0A1A3F", "#A9BCEB", "#FFD60A", "#1D4ED8", "#0A1A3F")),
)
_STAGE = (
    _Look(
        "red-curtain",
        tr_noop("Rideau rouge"),
        _stage("#1A0508", "#FFF3E0", "#D9B8A8", "#D4A017", "#8E1B22", "#6B1219"),
    ),
    _Look(
        "blue-stage",
        tr_noop("Bleu scène"),
        _stage("#050A18", "#EEF2FF", "#A5B1DC", "#C0C8E8", "#1E2A78", "#141D55"),
    ),
    _Look(
        "black-gold",
        tr_noop("Noir et or"),
        _stage("#0A0A0A", "#F5F5F5", "#BDB5A0", "#E6C35C", "#262626", "#1A1A1A"),
    ),
)


def templates() -> list[Template]:
    """The catalog, in the language of the interface; the empty project comes first."""
    return [
        Template(
            BLANK, tr("Projet vide"), tr("Un menu principal vide, à composer soi-même."), _blank
        ),
        Template(
            "movie",
            tr("Film"),
            tr("Un film et un menu de 6 chapitres, au style cinéma."),
            _movie,
            _CINEMA,
        ),
        Template(
            "movie-bonuses",
            tr("Film et bonus"),
            tr(
                "Un film, 4 chapitres et 3 bonus, dans un cadre élégant. "
                "Après un bonus, retour au menu des bonus."
            ),
            _movie_and_bonuses,
            _CLASSIC,
        ),
        Template(
            "series",
            tr("Série"),
            tr("6 épisodes et « Tout lire » : chaque épisode enchaîne sur le suivant."),
            _series,
            _SLATE,
        ),
        Template(
            "memories",
            tr("Souvenirs"),
            tr("8 vidéos et de grandes formes rondes ; chacune revient au menu."),
            _memories,
            _BRIGHT,
        ),
        Template(
            "direct-play",
            tr("Lecture directe"),
            tr(
                "Le film démarre dès l'insertion du disque ; "
                "son menu (touche Top Menu) donne accès à 6 chapitres."
            ),
            _direct_play,
            _MINIMAL,
        ),
        Template(
            "concert",
            tr("Concert"),
            tr("Un concert découpé en 10 morceaux, aux lignes lumineuses."),
            _concert,
            _NEON,
        ),
        Template(
            "wedding",
            tr("Mariage"),
            tr(
                "La cérémonie, le vin d'honneur, le repas et la soirée : chaque moment enchaîne "
                "sur le suivant."
            ),
            _wedding,
            _ROMANCE,
        ),
        Template(
            "birthday",
            tr("Anniversaire"),
            tr("4 vidéos d'une fête, avec ballons et confettis ; chacune revient au menu."),
            _birthday,
            _PARTY,
        ),
        Template(
            "travel",
            tr("Voyage"),
            tr("Un voyage en 4 étapes sur un itinéraire : chaque étape enchaîne sur la suivante."),
            _travel,
            _VOYAGE,
        ),
        Template(
            "sport",
            tr("Sport"),
            tr("Un match, 6 temps forts et les interviews."),
            _sport,
            _STADIUM,
        ),
        Template(
            "show",
            tr("Spectacle"),
            tr("Un spectacle en 4 actes et ses coulisses, sur une scène à rideaux."),
            _spectacle,
            _STAGE,
        ),
    ]


def get_template(key: str) -> Template:
    """The template ``key`` of the catalog; ``KeyError`` if it does not exist."""
    for template in templates():
        if template.key == key:
            return template
    raise KeyError(key)


def build_template(
    key: str, variant: str | None = None, video_format: VideoFormat | None = None
) -> Project:
    """New project made from the template ``key``, in the colors of ``variant`` (the usual ones
    by default) and for a disc of ``video_format`` (1080 by default); ``KeyError`` if the
    template or the variant does not exist.
    """
    return get_template(key).build(variant, video_format)


def infer_coloring(project: Project) -> Coloring | None:
    """The coloring of a project made from a template by an earlier version of BDStyler, which
    did not record it: found when its menus still have, field after field, the colors that a
    variant of a template gives them; ``None`` otherwise.

    The color of an effect that is switched off, in the project or in what the template builds,
    is no color of the menus (:attr:`~bdstyler.core.palette.ColorUse.idle`): the template gives
    none there, or the project shows none, and whatever the field holds is not compared. Neither are
    the pop-up menus of the titles, which no template draws.
    """
    wanted = disc_color_uses(project)

    def painted_alike(build: Project) -> bool:
        given = disc_color_uses(build)
        return len(given) == len(wanted) and all(
            mine.kind == theirs.kind and (mine.idle or theirs.idle or mine.color == theirs.color)
            for mine, theirs in zip(wanted, given, strict=True)
        )

    for template in templates():
        keys = [look.key for look in template.looks]
        if len(keys) < 2:
            continue
        builds = [template.builder(look.theme) for look in template.looks]
        for chosen, build in enumerate(builds):
            if painted_alike(build):
                builds[chosen] = project  # its own identifiers
                return coloring_of_variants(template.key, keys, builds, chosen)
    return None
