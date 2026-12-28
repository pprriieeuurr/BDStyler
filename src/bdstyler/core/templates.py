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

The buttons that play a video show it: once the video is chosen, the picture of its chapter
or of a moment of it (:func:`bdstyler.core.slots.thumbnail_moments`). Every video also has the
standard pop-up menu (:mod:`bdstyler.core.standard_popup`), which follows the video once it is
chosen (:func:`~bdstyler.core.standard_popup.popups_follow`).
"""

from __future__ import annotations

import copy
import itertools
from collections.abc import Callable
from dataclasses import dataclass, field

from bdstyler.core.page_layout import finish as _finish
from bdstyler.core.page_layout import grid as _grid
from bdstyler.core.palette import coloring_of_variants, disc_color_uses
from bdstyler.core.standard_popup import standard_popup
from bdstyler.core.title_names import link_names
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
    normalize_color,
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


def _card(
    theme: _Theme,
    label: str,
    rect: Rect,
    action: Action,
    *,
    size: int = 36,
    style: ButtonStyle | None = None,
) -> Button:
    """A button that shows the video that it plays, its label under the picture."""
    button = _button(theme, label, rect, action, size=size, style=style)
    button.thumbnail_title_id = action.title_id
    return button


def _shaped(button: Button, shape: ShapeKind) -> Button:
    button.style.shape = shape
    return button


def _shadowed(
    element: TextElement, color: str = "#00000099", *, dx: int = 0, dy: int = 6, blur: int = 14
) -> TextElement:
    """``element`` with a shadow, a soft one by default (a halo with ``dy=0``)."""
    element.shadow = True
    element.shadow_color = normalize_color(color)
    element.shadow_dx, element.shadow_dy, element.shadow_blur = dx, dy, blur
    return element


def _outlined(element: TextElement, color: str, width: int) -> TextElement:
    element.outline_color, element.outline_width = normalize_color(color), width
    return element


def _graded(element: ShapeElement, to: str, angle: int) -> ShapeElement:
    """``element``, its fill going to the color ``to`` in the direction ``angle``."""
    element.gradient, element.gradient_angle = True, angle
    element.gradient_color = normalize_color(to)
    return element


def _named(element: TextElement, title: Title) -> TextElement:
    """``element``, which shows the name of ``title`` once that video is renamed."""
    element.name_title_id = title.id
    return element


def _project(titles: list[Title], menus: list[Menu], first_play: Action | None = None) -> Project:
    project = Project(name=tr("Nouveau projet"), titles=titles, menus=menus)
    project.top_menu_id = menus[0].id
    if first_play is not None:
        project.first_play = first_play
    link_names(project)  # the cards follow the videos whose names they bear
    for title in titles:  # the Pop-up key works on every video of the disc
        title.popup = standard_popup(project, title)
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
        _shadowed(
            _named(
                _text(theme, tr("TITRE DU FILM"), Rect(160, 290, 1600, 170), size=150, title=True),
                film,
            )
        ),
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
    cells = _grid(3, 2, x=240, y=250, width=440, height=300, gap_x=60, gap_y=30)
    chapters.elements = [
        *copy.deepcopy(letterbox),
        _text(theme, tr("CHAPITRES"), Rect(160, 80, 1600, 130), size=110, title=True),
        _shape(Rect(860, 220, 200, 6), theme.accent),
        *(
            _card(theme, tr("Chapitre {number}").format(number=n), cell, _chapter(film, n))
            for n, cell in enumerate(cells, 1)
        ),
        _button(theme, tr("Retour"), Rect(810, 915, 300, 84), _show()),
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
        _named(
            _text(theme, tr("Titre du film"), Rect(160, 250, 1600, 150), size=110, title=True), film
        ),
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
    cells = _grid(2, 2, x=470, y=280, width=440, height=260, gap_x=100, gap_y=30)
    chapters.elements = [
        *_classic_frame(theme),
        _text(theme, tr("Chapitres"), Rect(160, 120, 1600, 120), size=84, title=True),
        _shape(Rect(810, 250, 300, 2), theme.accent),
        *(
            _card(theme, tr("Chapitre {number}").format(number=n), cell, _chapter(film, n))
            for n, cell in enumerate(cells, 1)
        ),
        _button(theme, tr("Retour"), Rect(810, 870, 300, 84), _show()),
    ]
    extras.elements = [
        *_classic_frame(theme),
        _text(theme, tr("Bonus"), Rect(160, 120, 1600, 120), size=84, title=True),
        _shape(Rect(810, 250, 300, 2), theme.accent),
        *(
            _card(theme, bonus.name, cell, _play(bonus))
            for bonus, cell in zip(
                bonuses,
                _grid(3, 1, x=180, y=360, width=480, height=340, gap_x=60, gap_y=0),
                strict=True,
            )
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
    play_all = _button(
        theme, tr("Tout lire"), Rect(200, 290, 400, 90), _play(episodes[0]), style=theme.primary
    )
    play_all.style.corner_radius = 45  # a pill: the round ends leave the label its width
    cells = _grid(3, 2, x=200, y=405, width=480, height=290, gap_x=40, gap_y=25)
    main.elements = [
        _shape(Rect(1320, 40, 440, 440), _faded(theme.accent, "1F"), shape=ShapeKind.ELLIPSE),
        _shape(
            Rect(1560, 90, 220, 220),
            TRANSPARENT,
            shape=ShapeKind.ELLIPSE,
            stroke=theme.accent,
            stroke_width=3,
        ),
        _shape(Rect(140, 98, 10, 170), theme.accent),
        _text(
            theme,
            tr("Saison 1"),
            Rect(180, 80, 1000, 120),
            size=96,
            title=True,
            align=TextAlign.LEFT,
        ),
        _text(
            theme,
            tr("Titre de la série"),
            Rect(180, 200, 1000, 60),
            size=38,
            color=theme.muted,
            align=TextAlign.LEFT,
        ),
        play_all,  # room for one more button at its right (a tutorial of the website adds one)
        *(
            _card(theme, episode.name, cell, _play(episode))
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
    cells = _grid(4, 2, x=100, y=300, width=400, height=320, gap_x=40, gap_y=30)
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
            _card(theme, video.name, cell, _play(video), size=34)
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
        _named(
            _text(theme, tr("Titre du film"), Rect(160, 280, 1600, 120), size=84, title=True), film
        ),
        _shape(Rect(910, 430, 100, 2), theme.accent),
        _button(theme, trc("bouton de menu", "Lecture"), Rect(810, 500, 300, 90), _play(film)),
        _text(theme, tr("Chapitres"), Rect(160, 680, 1600, 50), size=30, color=theme.muted),
        *(
            _shaped(
                _button(
                    theme,
                    str(n),
                    Rect(615 + 120 * (n - 1), 750, 90, 90),
                    _chapter(film, n),
                    size=36,
                ),
                ShapeKind.ELLIPSE,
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
        _outlined(
            _shadowed(
                _text(theme, tr("EN CONCERT"), Rect(160, 300, 1600, 190), size=160, title=True),
                theme.accent,
                dy=0,
                blur=36,
            ),
            theme.accent,
            3,
        ),
        _text(theme, tr("Nom de l'artiste"), Rect(160, 500, 1600, 70), size=48, color=theme.second),
        _shaped(
            _button(theme, tr("Tout le concert"), Rect(500, 750, 440, 110), _play(concert)),
            ShapeKind.HEXAGON,
        ),
        _shaped(
            _button(theme, tr("Morceaux"), Rect(980, 750, 440, 110), _show(songs)),
            ShapeKind.HEXAGON,
        ),
    ]
    cells = _grid(2, 5, x=160, y=250, width=780, height=84, gap_x=40, gap_y=26)
    songs.elements = [
        _shadowed(
            _text(theme, tr("MORCEAUX"), Rect(160, 70, 1600, 120), size=100, title=True),
            theme.accent,
            dy=0,
            blur=24,
        ),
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
    cells = _grid(4, 1, x=115, y=640, width=400, height=330, gap_x=30, gap_y=0)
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
            _card(theme, moment.name, cell, _play(moment), size=34)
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
    cells = _grid(4, 1, x=100, y=470, width=405, height=330, gap_x=33, gap_y=0)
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
        _shape(Rect(60, 870, 80, 76), theme.third, shape=ShapeKind.STAR),
        _shape(Rect(1800, 880, 70, 66), theme.accent, shape=ShapeKind.STAR),
        _shape(Rect(1380, 830, 360, 180), theme.accent, shape=ShapeKind.SPEECH_BUBBLE, radius=40),
        _text(theme, tr("Surprise !"), Rect(1380, 866, 360, 70), size=48, color="#FFFFFF"),
        _text(theme, tr("Joyeux anniversaire !"), Rect(380, 140, 1160, 120), size=84, title=True),
        _text(theme, tr("Prénom, 10 ans"), Rect(380, 290, 1160, 60), size=40, color=theme.muted),
        *(
            _card(theme, video.name, cell, _play(video), size=38)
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
            _card(theme, stop.name, Rect(x - 190, 640, 380, 270), _play(stop))
            for stop, (x, _y) in zip(stops, _STOPS, strict=True)
        ),
        _shaped(
            _button(
                theme,
                tr("Tout le voyage"),
                Rect(690, 930, 540, 96),
                _play(stops[0]),
                style=theme.primary,
            ),
            ShapeKind.BANNER,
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
        _shaped(
            _button(
                theme,
                tr("Voir le match"),
                Rect(200, 730, 520, 100),
                _play(match),
                style=theme.primary,
            ),
            ShapeKind.PARALLELOGRAM,
        ),
        _shaped(
            _button(theme, tr("Temps forts"), Rect(740, 730, 460, 100), _show(highlights)),
            ShapeKind.PARALLELOGRAM,
        ),
        _shaped(
            _button(theme, tr("Interviews"), Rect(1220, 730, 460, 100), _play(interviews)),
            ShapeKind.PARALLELOGRAM,
        ),
    ]
    cells = _grid(3, 2, x=240, y=320, width=440, height=290, gap_x=60, gap_y=30)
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
            _card(theme, tr("Temps fort {number}").format(number=n), cell, _chapter(match, n))
            for n, cell in enumerate(cells, 1)
        ),
        _shaped(
            _button(theme, tr("Retour"), Rect(810, 944, 300, 80), _show()),
            ShapeKind.PARALLELOGRAM,
        ),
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
        _graded(_shape(Rect(0, 0, 180, 1080), theme.second), theme.third, 180),
        _graded(_shape(Rect(1740, 0, 180, 1080), theme.second), theme.third, 0),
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
    cells = _grid(4, 1, x=250, y=650, width=330, height=250, gap_x=33, gap_y=0)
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
            _card(theme, tr("Acte {number}").format(number=n), cell, _chapter(show, n))
            for n, cell in enumerate(cells, 1)
        ),
        _button(theme, tr("Coulisses"), Rect(760, 925, 400, 84), _play(wings)),
    ]
    return _project([show, wings], [_finish(main)])


# --------------------------------------------------------------------------- #
# The catalog
# --------------------------------------------------------------------------- #
# --------------------------------------------------------------------------- #
# Since 2.4.0
# --------------------------------------------------------------------------- #
def _lamps(theme: _Theme, y: int) -> list[ShapeElement]:
    """A row of the small lamps of an old cinema front."""
    return [
        _shape(Rect(122 + 104 * n, y, 24, 24), theme.accent, shape=ShapeKind.ELLIPSE)
        for n in range(17)
    ]


def _double_feature(theme: _Theme) -> Project:
    """Two movies side by side, each with its chapters, under the lamps of an old cinema."""
    movies = [Title(name=tr("Film {number}").format(number=n)) for n in (1, 2)]
    main = _menu(tr("Menu principal"), theme)
    pages = [_menu(tr("Chapitres du film {number}").format(number=n), theme) for n in (1, 2)]
    main.elements = [
        *_lamps(theme, 40),
        *_lamps(theme, 1016),
        _shadowed(
            _text(theme, tr("Double programme"), Rect(160, 100, 1600, 140), size=108, title=True)
        ),
        _shape(Rect(810, 250, 300, 6), theme.accent),
        *(
            _card(theme, movie.name, Rect(x, 300, 700, 470), _play(movie), size=44)
            for movie, x in zip(movies, (200, 1020), strict=True)
        ),
        *(
            _button(theme, tr("Chapitres"), Rect(x + 150, 830, 400, 96), _show(page))
            for page, x in zip(pages, (200, 1020), strict=True)
        ),
    ]
    cells = _grid(3, 2, x=240, y=250, width=440, height=300, gap_x=60, gap_y=30)
    for movie, page in zip(movies, pages, strict=True):
        heading = tr("Chapitres du film {number}").format(number=movies.index(movie) + 1)
        page.elements = [
            *_lamps(theme, 40),
            _text(theme, heading, Rect(160, 90, 1600, 120), size=84, title=True),
            _shape(Rect(860, 220, 200, 6), theme.accent),
            *(
                _card(theme, tr("Chapitre {number}").format(number=n), cell, _chapter(movie, n))
                for n, cell in enumerate(cells, 1)
            ),
            _button(theme, tr("Retour"), Rect(810, 915, 300, 84), _show()),
        ]
    return _project(movies, [_finish(main), *(_finish(page) for page in pages)])


def _gallery(theme: _Theme) -> Project:
    """Twelve videos in pictures, six to a page; each one goes back to the page it is on."""
    videos = [Title(name=tr("Vidéo {number}").format(number=n)) for n in range(1, 13)]
    first = _menu(tr("Menu principal"), theme)
    second = _menu(tr("Page {number}").format(number=2), theme)
    for video in videos[6:]:
        video.end_action = _show(second)
    cells = _grid(3, 2, x=150, y=230, width=500, height=310, gap_x=60, gap_y=30)
    turns = (
        (trc("bouton de menu", "Page suivante"), Rect(1310, 920, 460, 86), _show(second)),
        (trc("bouton de menu", "Page précédente"), Rect(150, 920, 460, 86), _show()),
    )
    for number, (menu, (label, rect, action)) in enumerate(
        zip((first, second), turns, strict=True), 1
    ):
        shown = videos[6 * number - 6 : 6 * number]
        menu.elements = [
            _shape(Rect(150, 190, 1620, 3), theme.accent),
            _text(
                theme,
                tr("Ma galerie"),
                Rect(150, 64, 1100, 116),
                size=84,
                title=True,
                align=TextAlign.LEFT,
            ),
            *(
                _card(theme, video.name, cell, _play(video), size=34)
                for video, cell in zip(shown, cells, strict=True)
            ),
            _shaped(_button(theme, label, rect, action, size=30), ShapeKind.HEXAGON),
        ]
    return _project(videos, [_finish(first), _finish(second)])


def _festive_tree(theme: _Theme) -> list[ShapeElement]:
    """A Christmas tree: three tiers, its trunk, its baubles and the star on top."""
    round_ = ShapeKind.ELLIPSE
    tiers = [
        _shape(Rect(170, 330, 260, 230), theme.third, shape=ShapeKind.TRIANGLE),
        _shape(Rect(125, 455, 350, 260), theme.third, shape=ShapeKind.TRIANGLE),
        _shape(Rect(80, 590, 440, 290), theme.third, shape=ShapeKind.TRIANGLE),
    ]
    baubles = [
        _shape(Rect(x, y, 30, 30), color, shape=round_)
        for x, y, color in (
            (282, 470, theme.accent),
            (235, 590, theme.second),
            (340, 640, theme.accent),
            (185, 760, theme.accent),
            (290, 735, theme.second),
            (395, 790, theme.accent),
        )
    ]
    return [
        _shape(Rect(265, 875, 70, 80), theme.second),
        *tiers,
        *baubles,
        _shape(Rect(248, 250, 104, 100), theme.accent, shape=ShapeKind.STAR),
    ]


#: Where the flakes of the snow lie, and how large they are.
_FLAKES = (
    (90, 110, 14),
    (330, 60, 10),
    (560, 200, 8),
    (700, 70, 14),
    (1180, 40, 10),
    (1420, 190, 8),
    (1600, 80, 16),
    (1830, 150, 10),
    (1845, 520, 14),
    (40, 470, 10),
    (500, 960, 12),
    (1870, 960, 12),
)


def _christmas(theme: _Theme) -> Project:
    """Four moments of a Christmas, beside a tree under the snow; each one goes back to the menu."""
    moments = [
        Title(name=name)
        for name in (tr("Le réveillon"), tr("Les cadeaux"), tr("Le repas"), tr("Les vœux"))
    ]
    main = _menu(tr("Menu principal"), theme)
    cells = _grid(2, 2, x=600, y=350, width=580, height=310, gap_x=40, gap_y=30)
    main.elements = [
        *(
            _shape(Rect(x, y, size, size), "#FFFFFF80", shape=ShapeKind.ELLIPSE)
            for x, y, size in _FLAKES
        ),
        *_festive_tree(theme),
        _shadowed(
            _text(theme, tr("Joyeux Noël !"), Rect(600, 100, 1200, 160), size=112, title=True)
        ),
        _text(
            theme,
            tr("Les fêtes en famille"),
            Rect(600, 260, 1200, 56),
            size=38,
            italic=True,
            color=theme.muted,
        ),
        *(
            _card(theme, moment.name, cell, _play(moment))
            for moment, cell in zip(moments, cells, strict=True)
        ),
    ]
    return _project(moments, [_finish(main)])


def _cloud(x: int, y: int, color: str) -> list[ShapeElement]:
    """A little cloud, made of three rounds."""
    return [
        _shape(Rect(x, y + 40, 170, 90), color, shape=ShapeKind.ELLIPSE),
        _shape(Rect(x + 60, y, 150, 140), color, shape=ShapeKind.ELLIPSE),
        _shape(Rect(x + 130, y + 45, 170, 90), color, shape=ShapeKind.ELLIPSE),
    ]


def _first_year(theme: _Theme) -> Project:
    """A baby's first year in four moments, among clouds and hearts, one after the other."""
    moments = [
        Title(name=name)
        for name in (
            tr("Les premiers jours"),
            tr("Les premiers sourires"),
            tr("Les premiers pas"),
            tr("Le premier anniversaire"),
        )
    ]
    _follow_one_another(moments)
    main = _menu(tr("Menu principal"), theme)
    cells = _grid(4, 1, x=100, y=620, width=405, height=330, gap_x=33, gap_y=0)
    main.elements = [
        *_cloud(90, 90, _faded(theme.accent, "40")),
        *_cloud(1530, 150, _faded(theme.second, "66")),
        _shape(Rect(1470, 90, 70, 66), theme.third, shape=ShapeKind.STAR),
        _shape(Rect(400, 250, 50, 48), theme.third, shape=ShapeKind.STAR),
        _shape(Rect(935, 410, 50, 46), theme.second, shape=ShapeKind.HEART),
        _shadowed(
            _text(theme, tr("Notre bébé"), Rect(360, 120, 1200, 150), size=116, title=True),
            "#00000033",
        ),
        _text(
            theme,
            tr("Prénom, sa première année"),
            Rect(360, 280, 1200, 60),
            size=40,
            color=theme.muted,
        ),
        _button(
            theme,
            tr("Tout lire"),
            Rect(760, 480, 400, 96),
            _play(moments[0]),
            style=theme.primary,
        ),
        *(
            _card(theme, moment.name, cell, _play(moment), size=30)
            for moment, cell in zip(moments, cells, strict=True)
        ),
    ]
    return _project(moments, [_finish(main)])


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


_PREMIERE = (
    _Look(
        "velvet",
        tr_noop("Velours"),
        _cinema("#1A0609", "#FFF4E0", "#C9A992", "#E8B931", "#F3E6CC", "#1A1003"),
    ),
    _Look(
        "blue-night",
        tr_noop("Bleu nuit"),
        _cinema("#0A1028", "#EEF3FF", "#9AA8CC", "#E5484D", "#E1E7F5"),
    ),
    _Look(
        "black-white",
        tr_noop("Noir et blanc"),
        _cinema("#0E0E0E", "#F5F5F5", "#9E9E9E", "#E0E0E0", "#E5E5E5", "#111111"),
    ),
)
_ALBUM = (
    _Look(
        "graphite",
        tr_noop("Graphite"),
        _slate(
            "#14151A",
            "#22242C",
            "#3A3D48",
            "#F59E0B",
            "#B45309",
            "#F5F5F4",
            "#A8A29E",
            "#F5F5F4",
            "#1C1917",
        ),
    ),
    _Look(
        "ocean",
        tr_noop("Océan"),
        _slate(
            "#06202B", "#0C3342", "#1B4D61", "#38BDF8", "#0369A1", "#F0F9FF", "#93C5D9", "#E0F2FE"
        ),
    ),
    _Look(
        "paper",
        tr_noop("Papier"),
        _slate(
            "#F5F2EA",
            "#FFFFFF",
            "#D6CFC0",
            "#B45309",
            "#92400E",
            "#2B2A27",
            "#7C766B",
            "#2B2A27",
            "#FFFFFF",
        ),
    ),
)
_FESTIVE = (
    _Look(
        "fir",
        tr_noop("Sapin"),
        _stage("#0B2419", "#FFF8E7", "#BFD3C3", "#E7B84B", "#A4161A", "#2E7D46"),
    ),
    _Look(
        "snow",
        tr_noop("Neige"),
        _stage("#0F1D38", "#F4F8FF", "#B7C7E6", "#A9DBFF", "#27467A", "#2F7D6B"),
    ),
    _Look(
        "red-gold",
        tr_noop("Rouge et or"),
        _stage("#3B0A10", "#FFF3D6", "#E2BFA0", "#F0C24B", "#7A1018", "#2F6B3F"),
    ),
)
_CRADLE = (
    _Look(
        "cloud",
        tr_noop("Nuage"),
        _bright("#EAF4FF", "#23395B", "#5E7397", "#4C7FE0", "#F4A3B8", "#FFC94D"),
    ),
    _Look(
        "rose",
        tr_noop("Rose tendre"),
        _bright("#FFF0F4", "#5A2A3E", "#9A6275", "#D9527C", "#8FC9CC", "#FFC94D"),
    ),
    _Look(
        "mint",
        tr_noop("Menthe"),
        _bright("#ECF9F2", "#1F4037", "#557A6C", "#22936C", "#F2A65A", "#F4845F"),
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
        Template(
            "double-feature",
            tr("Double programme"),
            tr("Deux films côte à côte, chacun avec ses 6 chapitres en vignettes."),
            _double_feature,
            _PREMIERE,
        ),
        Template(
            "gallery",
            tr("Galerie"),
            tr("12 vidéos en vignettes sur deux pages ; chacune revient à sa page."),
            _gallery,
            _ALBUM,
        ),
        Template(
            "christmas",
            tr("Noël"),
            tr("4 moments des fêtes, avec un sapin et de la neige ; chacun revient au menu."),
            _christmas,
            _FESTIVE,
        ),
        Template(
            "baby",
            tr("Bébé"),
            tr("La première année d'un enfant en 4 moments, qui s'enchaînent."),
            _first_year,
            _CRADLE,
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
    the pop-up menus of the titles, which no template draws. The effects that templates switch on
    since 2.4.0 (:data:`_EFFECTS_SINCE_2_4`) are also tried switched off, as they were before.
    """
    wanted = disc_color_uses(project)

    def painted_alike(build: Project) -> bool:
        given = disc_color_uses(build)
        return len(given) == len(wanted) and all(
            mine.kind == theirs.kind and (mine.idle or theirs.idle or mine.color == theirs.color)
            for mine, theirs in zip(wanted, given, strict=True)
        )

    for before_2_4 in (False, True):
        for template in templates():
            keys = [look.key for look in template.looks]
            if len(keys) < 2 or (before_2_4 and template.key not in _EFFECTS_SINCE_2_4):
                continue
            builds = [template.builder(look.theme) for look in template.looks]
            if before_2_4:
                builds = [_without_effects(build) for build in builds]
            for chosen, build in enumerate(builds):
                if painted_alike(build):
                    builds[chosen] = project  # its own identifiers
                    return coloring_of_variants(template.key, keys, builds, chosen)
    return None


#: The templates that switch effects on since 2.4.0, those of the versions before having none: a
#: project that they made has one on only where its user put it.
_EFFECTS_SINCE_2_4 = frozenset({"movie", "concert", "show"})


def _without_effects(project: Project) -> Project:
    """``project``, its effects switched off: the menus of a template as the versions before
    2.4.0 built them, for their colors.
    """
    for menu in project.menus:
        for element in menu.elements:
            if isinstance(element, TextElement):
                element.shadow, element.outline_width = False, 0
            elif isinstance(element, ShapeElement):
                element.shadow = element.gradient = False
    return project
