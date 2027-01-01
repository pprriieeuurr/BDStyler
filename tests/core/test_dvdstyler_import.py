"""The import of a DVDStyler project (.dvds, issue #27): every fixture is written here, after the
format that DVDStyler's source code reads and writes.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import pytest

from bdstyler.bdmv.plan import compile_project
from bdstyler.core import dvdstyler_format, dvdstyler_import, dvdstyler_menus, media_import
from bdstyler.core.dvdstyler_format import (
    Command,
    CommandKind,
    DvdStylerError,
    Style,
    length,
    parse_color,
    parse_commands,
    parse_time,
    placed,
)
from bdstyler.core.dvdstyler_import import (
    DvdStylerImport,
    apply_analyses,
    import_dvdstyler,
    video_paths,
)
from bdstyler.core.media_import import Analysis
from bdstyler.core.playback import Player, RemoteKey, Screen
from bdstyler.core.project_io import load_project, save_project
from bdstyler.models import (
    FPS_25,
    FPS_29_97,
    Action,
    ActionKind,
    AudioStreamInfo,
    BackgroundKind,
    Button,
    FitMode,
    ImageElement,
    MediaInfo,
    Menu,
    Rect,
    Severity,
    ShapeElement,
    ShapeKind,
    SourceChapter,
    SubtitleStreamInfo,
    TextAlign,
    TextElement,
    VideoStreamInfo,
    validate_project,
)

XML = '<?xml version="1.0" encoding="utf-8"?>\n'

#: A disc of one title, its menu with a button that plays it in its second sound track without
#: subtitles.
EXAMPLE = (
    XML
    + """<dvdstyler format="4" name="Holidays" videoFormat="2" audioFormat="3" aspectRatio="2">
 <vmgm>
  <fpc>jump vmgm menu 1;</fpc>
  <menus>
   <video format="pal" aspect="16:9"/>
   <pgc entry="title">
    <vob pause="inf">
     <audio>music.mp3</audio>
     <menu videoFormat="PAL" aspectRatio="2">
      <svg width="720" height="405">
       <image id="background" width="720" height="405" xlink:href="back.jpg"/>
       <defs id="defs">
        <svg id="s_button01">
         <g id="gText" style="fill:#ffffff;">
          <text id="text" x="50%" y="50%" xml:space="preserve"
                style="font-size:26;text-anchor:middle">The beach</text>
         </g>
        </svg>
       </defs>
       <g id="objects"/>
       <g id="buttons">
        <use id="button01" x="90" y="200" width="160" height="40" xlink:href="#s_button01"/>
       </g>
      </svg>
      <button id="button01">
       <action tsi="0" pgci="1" audio="1" subtitle="0"/>
       <filename>text-v3.xml</filename>
       <parameter name="text_fill" normal="#ffffff" highlighted="#ffff00" selected="#ff0000"/>
      </button>
     </menu>
    </vob>
   </pgc>
  </menus>
 </vmgm>
 <titleset>
  <titles>
   <audio lang="FR"/>
   <audio lang="EN"/>
   <pgc>
    <vob file="beach.mp4" chapters="0:00,5:00,10:00.500">
     <video format="2"/>
     <audio format="3"/>
    </vob>
    <post>call last menu;</post>
   </pgc>
  </titles>
 </titleset>
</dvdstyler>
"""
)


# --------------------------------------------------------------------------- #
# Writing projects
# --------------------------------------------------------------------------- #
def document(vmgm: str = "", *titlesets: str, **attributes: str) -> str:
    """A project: the content of its ``vmgm`` and of its titlesets."""
    values = {"format": "4", "name": "Disque", "videoFormat": "2", "aspectRatio": "2"}
    values.update(attributes)
    head = " ".join(f'{name}="{value}"' for name, value in values.items())
    sets = "".join(f"<titleset>{each}</titleset>" for each in titlesets)
    return f"{XML}<dvdstyler {head}><vmgm>{vmgm}</vmgm>{sets}</dvdstyler>"


def menus(*pgcs: str, aspect: str = "16:9") -> str:
    return f'<menus><video format="pal" aspect="{aspect}"/>{"".join(pgcs)}</menus>'


def titles(*pgcs: str, languages: str = "") -> str:
    return f"<titles>{languages}{''.join(pgcs)}</titles>"


def title(*vobs: str, post: str | None = "call last menu;", pre: str = "") -> str:
    after = "" if post is None else f"<post>{post}</post>"
    before = f"<pre>{pre}</pre>" if pre else ""
    return f"<pgc>{''.join(vobs)}{before}{after}</pgc>"


def vob(file: str, chapters: str = "0:00", attributes: str = "", content: str = "") -> str:
    return f'<vob file="{file}" chapters="{chapters}" {attributes}>{content}</vob>'


@dataclass(frozen=True)
class Drawing:
    """A text, a picture, a shape or a button of a menu: where it is put, what it draws (its
    symbol, in <defs>) and its element in <menu>.
    """

    use: str
    symbol: str
    element: str


def button(
    ident: str,
    label: str,
    action: str = "",
    *,
    box: tuple[int, int, int, int] = (100, 100, 200, 40),
    symbol: str | None = None,
    direction: str = "",
    parameters: str = "",
    filename: str = "text-v3.xml",
    attributes: str = "",
) -> Drawing:
    """A button that draws a text, or ``symbol``."""
    element = (
        f'<button id="{ident}">{action}{direction}<filename>{filename}</filename>'
        f"{parameters}</button>"
    )
    return drawing(ident, symbol or text_symbol(label), element, box, attributes)


def item(ident: str, symbol: str, box: tuple[int, int, int, int], attributes: str = "") -> Drawing:
    """An object of the menu (not a button)."""
    element = f'<object id="{ident}"><filename>x.xml</filename></object>'
    return drawing(ident, symbol, element, box, attributes)


def drawing(
    ident: str, symbol: str, element: str, box: tuple[int, int, int, int], attributes: str
) -> Drawing:
    x, y, width, height = box
    use = (
        f'<use id="{ident}" x="{x}" y="{y}" width="{width}" height="{height}" '
        f'xlink:href="#s_{ident}" {attributes}/>'
    )
    return Drawing(use, f'<svg id="s_{ident}">{symbol}</svg>', element)


def menu(
    *buttons: Drawing,
    objects: Sequence[Drawing] = (),
    entry: str = "",
    background: str = "",
    size: tuple[int, int] = (720, 405),
    aspect: str = "2",
    pre: str = "",
    post: str = "",
    music: str = "",
) -> str:
    """A menu program chain."""
    drawn = (*objects, *buttons)
    width, height = size
    sound = f"<audio>{music}</audio>" if music else ""
    before = f"<pre>{pre}</pre>" if pre else ""
    after = f"<post>{post}</post>" if post else ""
    return (
        f'<pgc entry="{entry}"><vob pause="inf">{sound}'
        f'<menu videoFormat="PAL" aspectRatio="{aspect}">'
        f'<svg width="{width}" height="{height}">{background}'
        f"<defs>{''.join(each.symbol for each in drawn)}</defs>"
        f'<g id="objects">{"".join(each.use for each in objects)}</g>'
        f'<g id="buttons">{"".join(each.use for each in buttons)}</g></svg>'
        f"{''.join(each.element for each in drawn)}</menu></vob>{before}{after}</pgc>"
    )


def text_symbol(text: str, style: str = "font-size:24;text-anchor:middle") -> str:
    return (
        f'<g id="gText" style="fill:#ffffff;">'
        f'<text x="50%" y="50%" style="{style}">{text}</text></g>'
    )


def action(text: str = "", **attributes: str) -> str:
    values = " ".join(f'{name}="{value}"' for name, value in attributes.items())
    return f"<action {values}>{text}</action>"


def load(
    folder: Path, xml: str, files: Sequence[str] = (), name: str = "disc.dvds"
) -> DvdStylerImport:
    for each in files:
        (folder / each).parent.mkdir(parents=True, exist_ok=True)
        (folder / each).write_bytes(b"x")
    project = folder / name
    project.write_text(xml, encoding="utf-8")
    return import_dvdstyler(project)


def analysed(
    path: Path,
    duration_ms: int = 1_200_000,
    audio: Sequence[str] = ("und",),
    subtitles: Sequence[str] = (),
    chapters: Sequence[int] = (),
) -> Analysis:
    info = MediaInfo(
        path=path,
        duration_ms=duration_ms,
        video=VideoStreamInfo(codec="h264", width=1920, height=1080, frame_rate=FPS_25),
        audio=[
            AudioStreamInfo(index=index, codec="ac3", language=language)
            for index, language in enumerate(audio, start=1)
        ],
        subtitles=[
            SubtitleStreamInfo(index=10 + index, codec="subrip", language=language)
            for index, language in enumerate(subtitles)
        ],
        chapters=[SourceChapter(time_ms=time) for time in chapters],
    )
    return Analysis(path, info=info)


def errors(imported: DvdStylerImport) -> list[str]:
    return [
        issue.message
        for issue in validate_project(imported.project)
        if issue.severity is Severity.ERROR
    ]


def noted(imported: DvdStylerImport, words: str) -> bool:
    return any(words in note for note in imported.notes)


def buttons_named(menu: Menu) -> dict[str, Button]:
    return {each.label: each for each in menu.buttons()}


@pytest.fixture(autouse=True)
def sounds(monkeypatch: pytest.MonkeyPatch) -> None:
    """The music of the menus is measured without ffprobe."""
    monkeypatch.setattr(
        media_import,
        "probe_sound",
        lambda path: MediaInfo(path=path, duration_ms=90_000, audio=[AudioStreamInfo()]),
    )


# --------------------------------------------------------------------------- #
# A simple disc, from the file to the player
# --------------------------------------------------------------------------- #
def example(folder: Path) -> DvdStylerImport:
    return load(folder, EXAMPLE, files=("beach.mp4", "music.mp3", "back.jpg"))


def test_a_simple_disc(tmp_path: Path) -> None:
    imported = example(tmp_path)
    project = imported.project

    # only what every DVD loses: its encoding settings, and highlights drawn another way
    settings, highlight = imported.notes
    assert "encodage du DVD" in settings and "surlignage" in highlight
    assert project.name == "Holidays"
    assert project.disc.volume_label == "HOLIDAYS"
    assert project.disc.frame_rate == FPS_25
    [film] = project.titles
    assert (film.name, film.source_path) == ("beach", tmp_path / "beach.mp4")
    assert [chapter.time_ms for chapter in film.chapters] == [0, 300_000, 600_500]
    assert [chapter.name for chapter in film.chapters][:2] == ["Chapitre 1", "Chapitre 2"]

    [main] = project.menus
    assert (project.top_menu_id, main.name) == (main.id, "Menu principal")
    assert main.background.kind is BackgroundKind.IMAGE
    assert (main.background.image_path, main.background.fit) == (
        tmp_path / "back.jpg",
        FitMode.CONTAIN,
    )
    assert main.music is not None and main.music.path == tmp_path / "music.mp3"

    [play] = main.buttons()
    assert play.rect == Rect(240, 533, 427, 107)
    assert play.label == "The beach"
    assert (play.font.family, play.font.size) == ("Arial", 69)
    # the DVD's "highlighted" is the selected state of a Blu-ray button, its "selected" the
    # activated one
    assert [
        style.text_color for style in (play.style.normal, play.style.selected, play.style.activated)
    ] == ["#FFFFFFFF", "#FFFF00FF", "#FF0000FF"]
    assert play.style.normal.fill == "#00000000" and play.style.selected.border_width == 0
    assert play.actions == [
        Action(kind=ActionKind.SET_AUDIO, stream_number=2),
        Action(kind=ActionKind.SET_SUBTITLE, stream_number=None),
        Action(kind=ActionKind.JUMP_TITLE, title_id=film.id),
    ]
    assert main.default_button_id == play.id
    assert film.end_action == Action(kind=ActionKind.JUMP_MENU)
    assert project.first_play == Action(kind=ActionKind.JUMP_MENU)
    assert errors(imported) == []


def test_the_analysis_completes_the_titles_and_measures_the_menus(tmp_path: Path) -> None:
    imported = example(tmp_path)
    [film] = imported.project.titles
    assert video_paths(imported.project) == [film.source_path]

    apply_analyses(imported, [analysed(film.source_path, audio=("und", "eng"))])

    [film] = imported.project.titles
    assert [track.language for track in film.audio_tracks] == ["fre", "eng"]
    assert [chapter.time_ms for chapter in film.chapters] == [0, 300_000, 600_500]
    [main] = imported.project.menus
    assert main.music is not None and main.music.duration_ms == 90_000
    assert noted(imported, "Vérifiez les boutons qui choisissent le son")
    assert errors(imported) == []


def test_the_buttons_of_the_disc_lead_where_those_of_the_dvd_did(tmp_path: Path) -> None:
    imported = example(tmp_path)
    [film] = imported.project.titles
    apply_analyses(imported, [analysed(film.source_path, audio=("und", "und"))])
    project = imported.project
    [main] = project.menus
    [play] = main.buttons()

    player = Player(compile_project(project))
    player.show_menu(main.id)
    state = player.activate(play.id)

    assert state.screen is Screen.MOVIE and state.title is not None
    assert state.title.source_id == film.id
    assert (state.audio, state.subtitle) == (2, None)
    assert player.end_of_title().screen is Screen.MENU


def test_an_imported_project_is_saved_and_read_back_as_it_is(tmp_path: Path) -> None:
    imported = example(tmp_path)
    apply_analyses(imported, [analysed(imported.project.titles[0].source_path)])

    path = tmp_path / "holidays.bdstyler"
    save_project(imported.project, path)

    assert load_project(path) == imported.project


def test_without_ffprobe_the_videos_are_left_to_analyze(tmp_path: Path) -> None:
    imported = example(tmp_path)
    [film] = imported.project.titles

    apply_analyses(imported, [Analysis(film.source_path, error="ffprobe", tool_missing=True)])

    assert imported.project.titles[0].media is None
    assert [note for note in imported.notes if "ffprobe" in note] == [
        "ffprobe est introuvable : les vidéos n'ont pas été analysées. Indiquez son dossier dans "
        "les Préférences, puis analysez chaque vidéo."
    ]


def test_missing_and_unreadable_videos_are_listed(tmp_path: Path) -> None:
    xml = document(
        "",
        titles(title(vob("gone.mp4")), title(vob("broken.mp4"))),
    )
    imported = load(tmp_path, xml, files=("broken.mp4",))
    broken = tmp_path / "broken.mp4"
    assert video_paths(imported.project) == [broken]

    apply_analyses(imported, [Analysis(broken, error="pas une vidéo")])

    assert noted(imported, "« gone » : vidéo introuvable")
    assert noted(imported, "« broken » : analyse impossible (pas une vidéo).")


def test_chapters_after_the_end_of_the_video_are_left_out(tmp_path: Path) -> None:
    buttons = (
        button("button01", "Fin", action("jump titleset 1 title 1 chapter 3;")),
        button("button02", "Milieu", action("jump titleset 1 title 1 chapter 2;")),
    )
    xml = document(menus(menu(*buttons)), titles(title(vob("a.mp4", "0:00,5:00,30:00"))))
    imported = load(tmp_path, xml, files=("a.mp4",))
    [film] = imported.project.titles

    apply_analyses(imported, [analysed(film.source_path, duration_ms=600_000)])

    [film] = imported.project.titles
    assert [chapter.time_ms for chapter in film.chapters] == [0, 300_000]
    pressed = buttons_named(imported.project.menus[0])
    assert pressed["Fin"].actions == [Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)]
    assert pressed["Milieu"].actions[0].chapter_number == 2
    assert noted(imported, "« a » : 1 chapitre après la fin de la vidéo n'est pas repris.")
    assert errors(imported) == []


def test_the_chapters_of_the_file_when_the_dvd_listed_none(tmp_path: Path) -> None:
    xml = document("", titles(title('<vob file="a.mp4"/>')))
    imported = load(tmp_path, xml, files=("a.mp4",))
    [film] = imported.project.titles
    assert film.chapters == []

    apply_analyses(imported, [analysed(film.source_path, chapters=(0, 60_000))])

    assert [chapter.time_ms for chapter in imported.project.titles[0].chapters] == [0, 60_000]


# --------------------------------------------------------------------------- #
# Geometry
# --------------------------------------------------------------------------- #
def test_a_4_3_menu_is_placed_in_the_middle_of_the_frame(tmp_path: Path) -> None:
    background = (
        '<rect id="backgroundColour" x="0" y="0" width="720" height="540" style="fill:#102030"/>'
    )
    box = item(
        "obj01",
        '<g id="main" fill="#ff0000"><rect x="0" y="0" width="100%" height="100%"/></g>',
        (36, 54, 180, 54),
    )
    xml = document(
        menus(
            menu(
                button("button01", "Lire", action(pgci="1"), box=(360, 270, 180, 54)),
                objects=(box,),
                background=background,
                size=(720, 540),
                aspect="1",
            ),
            aspect="4:3",
        ),
        titles(title(vob("a.mp4"))),
        aspectRatio="1",
    )
    imported = load(tmp_path, xml, files=("a.mp4",))

    [main] = imported.project.menus
    assert main.background.color == "#000000FF"
    fill, shape, play = main.elements
    assert isinstance(fill, ShapeElement) and fill.locked
    assert (fill.rect, fill.fill) == (Rect(240, 0, 1440, 1080), "#102030FF")
    assert isinstance(shape, ShapeElement) and shape.shape is ShapeKind.RECTANGLE
    assert (shape.rect, shape.fill) == (Rect(312, 108, 360, 108), "#FF0000FF")
    assert play.rect.center == (240 + 450 * 2, 297 * 2)
    assert noted(imported, "Menus 4:3")
    assert errors(imported) == []


def test_the_texts_pictures_and_shapes_of_a_menu(tmp_path: Path) -> None:
    heading = item(
        "obj01",
        '<g id="gText" style="fill:#00ff00">'
        '<use id="shadow" xlink:href="#text" x="2" y="2" style="fill:#000000"/>'
        '<text id="text" x="0" y="50%" style="font-family:sans;font-size:32;font-weight:bold">'
        "My $DiscTitle<tbreak/>second line</text></g>",
        (50, 20, 300, 80),
    )
    picture = item(
        "obj02",
        '<image id="image" x="0" y="0" width="100%" height="100%" xlink:href="photo.png" '
        'opacity="0.5" preserveAspectRatio="none"/>',
        (500, 200, 100, 80),
    )
    circle = item(
        "obj03",
        '<g id="main" fill="none" stroke="#0000ff" stroke-width="3">'
        '<circle cx="50%" cy="50%" r="20"/></g>',
        (100, 300, 40, 40),
    )
    turned = item(
        "obj04",
        '<g id="main" style="fill:#ffffff"><rect id="rect" width="100%" height="100%" rx="5"/></g>',
        (300, 300, 100, 20),
        'transform="rotate(90,350,310)"',
    )
    drawn = item("obj05", '<path d="M0,0 L10,10" style="stroke:#fff"/>', (0, 0, 10, 10))
    beyond = item(
        "obj06", '<g style="fill:#fff"><rect width="100%" height="100%"/></g>', (900, 10, 20, 20)
    )
    xml = document(
        menus(
            menu(
                button("button01", "Lire", action(pgci="1")),
                objects=(heading, picture, circle, turned, drawn, beyond),
            )
        ),
        titles(title(vob("a.mp4"))),
        name="Été",
    )
    imported = load(tmp_path, xml, files=("a.mp4", "photo.png"))

    [main] = imported.project.menus
    text, image, ring, bar, _play = main.elements
    assert isinstance(text, TextElement)
    assert text.text == "My Été\nsecond line"
    assert (text.font.family, text.font.size, text.font.bold) == ("Arial", 85, True)
    assert (text.align, text.color) == (TextAlign.LEFT, "#00FF00FF")
    assert (text.shadow, text.shadow_blur, text.shadow_dx) == (True, 0, 5)
    assert text.rect.x == round(50 * 1920 / 720)
    assert isinstance(image, ImageElement)
    assert (image.path, image.opacity, image.fit) == (tmp_path / "photo.png", 50, FitMode.STRETCH)
    assert image.rect == Rect(1333, 533, 267, 213)
    assert isinstance(ring, ShapeElement) and ring.shape is ShapeKind.ELLIPSE
    assert (ring.fill, ring.stroke_color, ring.stroke_width) == ("#00000000", "#0000FFFF", 8)
    assert isinstance(bar, ShapeElement)
    assert (bar.rotation, bar.corner_radius) == (90, 13)
    # turned about (350, 310): its box, upright, is around the same centre
    assert bar.rect.center == pytest.approx((350 * 1920 / 720, 310 * 1080 / 405), abs=1)
    assert noted(imported, "les dessins SVG ne sont pas repris")
    assert noted(imported, "objet « obj06 » : hors de l'image, non repris.")
    assert errors(imported) == []


def test_the_pictures_of_buttons(tmp_path: Path) -> None:
    video = button(
        "button01",
        "",
        action(pgci="1"),
        symbol='<image id="image" width="100%" height="100%" xlink:href="a.mp4#5000"/>',
        box=(90, 90, 180, 100),
    )
    photo = button(
        "button02",
        "",
        action(pgci="1"),
        symbol='<image id="image" width="100%" height="100%" xlink:href="p.png" '
        'preserveAspectRatio="xMidYMid slice"/>',
        box=(400, 90, 180, 100),
    )
    arrow = button(
        "button03",
        "",
        action("jump vmgm menu 1;"),
        symbol='<path d="M0,0 L10,5 L0,10"/>',
        filename="arrow-next.xml",
        box=(600, 350, 30, 30),
    )
    xml = document(menus(menu(video, photo, arrow)), titles(title(vob("a.mp4"))))
    imported = load(tmp_path, xml, files=("a.mp4", "p.png"))

    [film] = imported.project.titles
    first, second, third = imported.project.menus[0].buttons()
    assert (first.thumbnail_title_id, first.thumbnail_time_ms) == (film.id, 5000)
    # the picture takes the top 62 % of a button of BDStyler: the button grows downwards
    assert first.rect.height > round(100 * 1080 / 405) and first.rect.y == round(90 * 1080 / 405)
    assert second.style.image_path == tmp_path / "p.png"
    assert second.style.image_fit is FitMode.COVER
    assert third.label == "\u25ba"
    assert errors(imported) == []


def test_a_menu_of_the_old_format(tmp_path: Path) -> None:
    old = (
        '<pgc entry="title"><vob><spumux><menu aspectRatio="2" bgColour="#004080">'
        '<button x="72" y="100"><text>Play</text><action pgci="1"/></button>'
        "</menu></spumux></vob></pgc>"
    )
    xml = document(menus(old), titles(title(vob("a.mp4"))))
    imported = load(tmp_path, xml, files=("a.mp4",))

    [main] = imported.project.menus
    assert main.background.color == "#004080FF"
    [play] = main.buttons()
    assert (play.label, play.rect) == ("Play", Rect(192, 188, 533, 75))
    assert play.actions[-1].title_id == imported.project.titles[0].id
    assert noted(imported, "Ancien format de DVDStyler")
    assert errors(imported) == []


# --------------------------------------------------------------------------- #
# Where the buttons, the titles and the disc lead
# --------------------------------------------------------------------------- #
def two_titlesets(tmp_path: Path) -> DvdStylerImport:
    main = menu(
        button("button01", "Chapitres", action(tsi="0", pgci="0"), box=(10, 10, 100, 40)),
        button(
            "button02",
            "Scène 2",
            action("jump titleset 1 title 1 chapter 2;"),
            box=(10, 60, 100, 40),
        ),
        button(
            "button03",
            "Anglais",
            action("audio=1; subtitle=65; jump title 2;"),
            box=(10, 110, 100, 40),
        ),
        button("button04", "Perdu", action("g1=3; jump vmgm menu 5;"), box=(10, 160, 100, 40)),
        button("button05", "Bonus", action(tsi="0", entry="root"), box=(10, 210, 100, 40)),
        button("button06", "Rester", action(audio="0"), box=(10, 260, 100, 40)),
        entry="title",
        pre="g0=1;button=2048;",
    )
    chapters = menu(
        button("button01", "Deuxième", action(pgci="1", chapter="1"), box=(10, 10, 100, 40)),
        button("button02", "Accueil", action("jump vmgm menu entry title;"), box=(10, 60, 100, 40)),
        entry="root,ptt",
    )
    xml = document(
        f"<fpc>jump title 2;</fpc>{menus(main)}",
        menus(chapters) + titles(title(vob("one.mp4", "0:00,1:00"))),
        titles(
            title(vob("two.mp4"), post="jump title 1;"),
            title(vob("three.mp4"), post="call vmgm menu 1;"),
            title(vob("four.mp4"), post="jump next title;"),
            title(vob("five.mp4"), post=None),
        ),
        defPostCommand="2",
    )
    return load(tmp_path, xml, files=("one.mp4", "two.mp4", "three.mp4", "four.mp4", "five.mp4"))


def test_buttons_go_to_menus_titles_and_chapters(tmp_path: Path) -> None:
    imported = two_titlesets(tmp_path)
    project = imported.project
    one, two = project.titles[:2]
    main, chapters = project.menus
    pressed = buttons_named(main)

    def jump(**values: object) -> Action:
        return Action(**values)  # type: ignore[arg-type]

    assert pressed["Chapitres"].actions == [jump(kind=ActionKind.JUMP_MENU, menu_id=chapters.id)]
    assert pressed["Scène 2"].actions == [
        jump(kind=ActionKind.PLAY_CHAPTER, title_id=one.id, chapter_number=2)
    ]
    assert pressed["Anglais"].actions == [
        jump(kind=ActionKind.SET_AUDIO, stream_number=2),
        jump(kind=ActionKind.SET_SUBTITLE, stream_number=2),
        jump(kind=ActionKind.JUMP_TITLE, title_id=two.id),
    ]
    assert pressed["Perdu"].actions == []
    assert pressed["Bonus"].actions == [jump(kind=ActionKind.JUMP_MENU, menu_id=chapters.id)]
    assert pressed["Rester"].actions == [jump(kind=ActionKind.SET_AUDIO, stream_number=1)]
    # pre "button=2048" chooses the second button
    assert main.default_button_id == pressed["Scène 2"].id

    submenu = buttons_named(chapters)
    assert submenu["Deuxième"].actions == [
        jump(kind=ActionKind.PLAY_CHAPTER, title_id=one.id, chapter_number=2)
    ]
    assert submenu["Accueil"].actions == [jump(kind=ActionKind.JUMP_MENU)]

    assert noted(imported, "commandes non reprises (g1=3)")
    assert noted(imported, "« Menu principal », bouton « button04 » : la cible n'existe pas")
    assert noted(imported, "commandes du menu non reprises (g0=1)")
    assert errors(imported) == []


def test_what_follows_the_titles_and_starts_the_disc(tmp_path: Path) -> None:
    imported = two_titlesets(tmp_path)
    project = imported.project
    one, two, three, four, five = project.titles

    # "call last menu": two menus play it, so back to the main one
    assert one.end_action == Action(kind=ActionKind.JUMP_MENU)
    assert noted(imported, "revient au dernier menu affiché")
    # "jump title 1" of its titleset
    assert two.end_action == Action(kind=ActionKind.JUMP_TITLE, title_id=two.id)
    assert three.end_action == Action(kind=ActionKind.JUMP_MENU)
    assert four.end_action == Action(kind=ActionKind.JUMP_TITLE, title_id=five.id)
    # the default of the project: the next title, the main menu after the last
    assert five.end_action == Action(kind=ActionKind.JUMP_MENU)
    assert project.first_play == Action(kind=ActionKind.JUMP_TITLE, title_id=two.id)


def test_a_disc_without_menus_starts_with_its_first_title(tmp_path: Path) -> None:
    xml = document("", titles(title(vob("a.mp4")), title(vob("b.mp4"), post="jump next title;")))
    imported = load(tmp_path, xml, files=("a.mp4", "b.mp4"))
    project = imported.project
    first, second = project.titles

    assert project.menus == [] and project.top_menu_id is None
    assert project.first_play == Action(kind=ActionKind.JUMP_TITLE, title_id=first.id)
    assert first.end_action == Action(kind=ActionKind.NONE)  # "call last menu" without menu
    assert second.end_action == Action(kind=ActionKind.NONE)
    assert errors(imported) == []


def test_a_menu_without_a_button_gives_its_place_to_what_it_leads_to(tmp_path: Path) -> None:
    intro = menu(entry="title", post="jump vmgm menu 2;")
    main = menu(button("button01", "Lire", action("jump title 1;")))
    loop = menu(post="jump cell 1;")
    xml = document(
        "<fpc>jump vmgm menu 1;</fpc>" + menus(intro, main, loop), titles(title(vob("a.mp4")))
    )
    imported = load(tmp_path, xml, files=("a.mp4",))
    project = imported.project

    main_menu, other = project.menus
    assert project.top_menu_id == main_menu.id
    assert project.first_play == Action(kind=ActionKind.JUMP_MENU)
    assert noted(imported, "Un menu sans bouton")
    # the menu that leads nowhere gets a button back to the main menu
    [back] = other.buttons()
    assert (back.label, back.actions) == ("Retour", [Action(kind=ActionKind.JUMP_MENU)])
    assert noted(imported, "n'avait pas de bouton")
    assert errors(imported) == []


def test_a_main_menu_without_a_button_gets_one_that_plays(tmp_path: Path) -> None:
    xml = document(menus(menu()), titles(title(vob("a.mp4"))))
    imported = load(tmp_path, xml, files=("a.mp4",))
    [main] = imported.project.menus
    [play] = main.buttons()
    assert play.label == "Lire"
    assert play.actions == [
        Action(kind=ActionKind.JUMP_TITLE, title_id=imported.project.titles[0].id)
    ]
    assert errors(imported) == []


def test_the_arrows_of_the_dvd_replace_those_computed(tmp_path: Path) -> None:
    first = button(
        "button01",
        "Un",
        action(pgci="1"),
        direction='<direction down="button03" up="button01" left="gone"/>',
    )
    second = button("button02", "Deux", action(pgci="1"), box=(100, 200, 200, 40))
    third = button("button03", "Trois", action(pgci="1"), box=(100, 300, 200, 40))
    xml = document(menus(menu(first, second, third)), titles(title(vob("a.mp4"))))
    imported = load(tmp_path, xml, files=("a.mp4",))

    one, two, three = imported.project.menus[0].buttons()
    assert (one.navigation.down, one.navigation.up) == (three.id, None)
    assert two.navigation.up == one.id and two.navigation.down == three.id
    assert noted(imported, "une touche fléchée menait à un bouton absent")


def test_play_all_plays_the_videos_in_turn(tmp_path: Path) -> None:
    """Also beside the buttons that play each video alone, which still come back to the menu."""
    buttons = (
        button("button01", "Tout", action(playAll="true", tsi="0", pgci="1")),
        button("button02", "Un", action(tsi="0", pgci="1"), box=(100, 200, 200, 40)),
        button("button03", "Deux", action(tsi="0", pgci="3"), box=(100, 300, 200, 40)),
    )
    videos = titles(title(vob("a.mp4")), title(vob("b.mp4")))
    imported = load(tmp_path, document(menus(menu(*buttons)), videos), files=("a.mp4", "b.mp4"))
    apply_analyses(imported, [analysed(each.source_path) for each in imported.project.titles])
    first, second = imported.project.titles
    [main] = imported.project.menus
    every, one, _two = main.buttons()

    assert every.actions == [Action(kind=ActionKind.PLAY_TITLES, title_ids=[first.id, second.id])]
    assert one.actions == [Action(kind=ActionKind.JUMP_TITLE, title_id=first.id)]
    assert first.end_action == second.end_action == Action(kind=ActionKind.JUMP_MENU)
    assert not noted(imported, "« Tout lire »")
    assert errors(imported) == []

    player = Player(compile_project(imported.project))
    player.show_menu(main.id)
    assert player.activate(every.id).title.source_id == first.id
    assert player.end_of_title().title.source_id == second.id
    assert player.end_of_title().screen is Screen.MENU
    assert player.activate(one.id).title.source_id == first.id
    assert player.end_of_title().screen is Screen.MENU


def test_a_video_with_its_own_button_comes_back_to_its_menu(tmp_path: Path) -> None:
    """Also when a "play all" of another menu plays it: a title of the DVD made of two videos
    comes back to the menu that offers it.
    """
    main = menu(
        button("button01", "Tout", action(playAll="true", tsi="0", pgci="1")),
        button("button02", "Épisodes", action(tsi="-1", pgci="2"), box=(100, 200, 200, 40)),
        entry="title",
    )
    episodes = menu(
        button("button01", "Un", action(tsi="0", pgci="1")),
        button("button02", "Deux", action(tsi="0", pgci="3"), box=(100, 200, 200, 40)),
    )
    videos = titles(title(vob("a.mp4")), title(vob("b.mp4"), vob("c.mp4")))
    xml = document(menus(main, episodes), videos)
    imported = load(tmp_path, xml, files=("a.mp4", "b.mp4", "c.mp4"))
    first, second, third = imported.project.titles
    top, sub = imported.project.menus
    every = buttons_named(top)["Tout"]

    ids = [first.id, second.id, third.id]
    assert every.actions == [Action(kind=ActionKind.PLAY_TITLES, title_ids=ids)]
    back = Action(kind=ActionKind.JUMP_MENU, menu_id=sub.id)
    assert first.end_action == third.end_action == back
    assert second.end_action == Action(kind=ActionKind.JUMP_TITLE, title_id=third.id)
    assert not noted(imported, "plusieurs menus")
    assert errors(imported) == []


def test_the_videos_of_a_play_all_alone_come_back_to_its_menu(tmp_path: Path) -> None:
    main = menu(button("button01", "Films", action(tsi="-1", pgci="2")), entry="title")
    films = menu(button("button01", "&lt;title&gt;", action(playAll="true", tsi="0", pgci="1")))
    videos = titles(title(vob("a.mp4")), title(vob("b.mp4")))
    imported = load(tmp_path, document(menus(main, films), videos), files=("a.mp4", "b.mp4"))
    first, second = imported.project.titles
    sub = imported.project.menus[1]
    [every] = sub.buttons()

    assert every.actions == [Action(kind=ActionKind.PLAY_TITLES, title_ids=[first.id, second.id])]
    # "<title>" names the first video that it plays
    assert (every.label, every.name_title_id) == ("a", first.id)
    back = Action(kind=ActionKind.JUMP_MENU, menu_id=sub.id)
    assert first.end_action == second.end_action == back
    assert errors(imported) == []


def test_play_all_says_that_a_cut_start_is_played(tmp_path: Path) -> None:
    buttons = (button("button01", "Tout", action(playAll="true", pgci="1")),)
    videos = titles(title(vob("a.mp4", "0:00", 'startTime="10"')), title(vob("b.mp4")))
    imported = load(tmp_path, document(menus(menu(*buttons)), videos), files=("a.mp4", "b.mp4"))
    [every] = imported.project.menus[0].buttons()

    assert every.actions[0].kind is ActionKind.PLAY_TITLES
    assert noted(imported, "« a » : avec « Tout lire », la vidéo est lue depuis son début")
    assert not noted(imported, "« b » : avec « Tout lire »")


def test_play_all_of_one_title_keeps_where_the_dvd_started_it(tmp_path: Path) -> None:
    """The videos of one title of the DVD go on to one another already: no list is needed."""
    buttons = (button("button01", "Tout", action(playAll="true", pgci="1")),)
    videos = titles(title(vob("a.mp4", "0:00", 'startTime="10"'), vob("b.mp4")))
    imported = load(tmp_path, document(menus(menu(*buttons)), videos), files=("a.mp4", "b.mp4"))
    first, second = imported.project.titles
    [every] = imported.project.menus[0].buttons()

    assert every.actions == [
        Action(kind=ActionKind.PLAY_CHAPTER, title_id=first.id, chapter_number=1)
    ]
    assert first.end_action == Action(kind=ActionKind.JUMP_TITLE, title_id=second.id)
    assert not noted(imported, "« Tout lire »")


def test_play_all_titlesets_starts_at_the_video_targeted(tmp_path: Path) -> None:
    def every(titleset: str, pgci: str) -> str:
        return action(playAll="1", playAllTitlesets="true", tsi=titleset, pgci=pgci)

    main = menu(
        button("button01", "Saison 2", every("1", "1")),
        button("button02", "Depuis b", every("0", "3"), box=(100, 160, 200, 40)),
        button("button03", "Fin", every("1", "3"), box=(100, 220, 200, 40)),
        button("button04", "Rien", every("1", "9"), box=(100, 280, 200, 40)),
        entry="title",
    )
    seasons = (
        titles(title(vob("a.mp4")), title(vob("b.mp4"))),
        titles(title(vob("c.mp4")), title(vob("d.mp4"))),
    )
    files = ("a.mp4", "b.mp4", "c.mp4", "d.mp4")
    imported = load(tmp_path, document(menus(main), *seasons), files=files)
    _a, b, c, d = imported.project.titles
    season, from_b, last, missing = imported.project.menus[0].buttons()

    assert season.actions == [Action(kind=ActionKind.PLAY_TITLES, title_ids=[c.id, d.id])]
    assert from_b.actions == [Action(kind=ActionKind.PLAY_TITLES, title_ids=[b.id, c.id, d.id])]
    assert last.actions == [Action(kind=ActionKind.JUMP_TITLE, title_id=d.id)]  # a single video
    assert missing.actions == []
    assert noted(imported, "bouton « button04 » : la cible n'existe pas")


def test_only_a_video_plays_all(tmp_path: Path) -> None:
    """DVDStyler writes its two flags apart, and follows playAll only, for a video."""
    main = menu(
        button("button01", "Deux", action(playAllTitlesets="true", tsi="0", pgci="3")),
        button(
            "button02",
            "Bonus",
            action(playAllTitlesets="true", tsi="-1", pgci="2"),
            box=(100, 160, 200, 40),
        ),
        button(
            "button03", "Suite", action(playAll="true", tsi="-1", pgci="2"), box=(100, 220, 200, 40)
        ),
        entry="title",
    )
    bonus = menu(button("button01", "Retour", action(tsi="-1", pgci="0")))
    videos = titles(title(vob("a.mp4")), title(vob("b.mp4")), title(vob("c.mp4")))
    xml = document(menus(main, bonus), videos)
    imported = load(tmp_path, xml, files=("a.mp4", "b.mp4", "c.mp4"))
    _a, b, _c = imported.project.titles
    top, sub = imported.project.menus
    pressed = buttons_named(top)

    assert pressed["Deux"].actions == [Action(kind=ActionKind.JUMP_TITLE, title_id=b.id)]
    shown = [Action(kind=ActionKind.JUMP_MENU, menu_id=sub.id)]
    assert pressed["Bonus"].actions == shown and pressed["Suite"].actions == shown
    assert b.end_action == Action(kind=ActionKind.JUMP_MENU)


def test_the_resume_buttons_of_the_dvd(tmp_path: Path) -> None:
    buttons = (
        button("button01", "Lire", action("jump title 1;")),
        button("button02", "Reprendre", action("resume;"), box=(100, 160, 200, 40)),
        button("button03", "En VO", action("audio=1; resume;"), box=(100, 220, 200, 40)),
        button("button04", "Autre", action("jump title 1; resume;"), box=(100, 280, 200, 40)),
    )
    videos = titles(title(vob("a.mp4")))
    imported = load(tmp_path, document(menus(menu(*buttons)), videos), files=("a.mp4",))
    apply_analyses(imported, [analysed(imported.project.titles[0].source_path)])
    [film] = imported.project.titles
    [main] = imported.project.menus
    pressed = buttons_named(main)

    assert pressed["Reprendre"].actions == [Action(kind=ActionKind.RESUME)]
    assert pressed["En VO"].actions == [
        Action(kind=ActionKind.SET_AUDIO, stream_number=2),
        Action(kind=ActionKind.RESUME),
    ]
    assert pressed["Autre"].actions == [Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)]
    assert noted(imported, "bouton « button04 » : commandes non reprises (resume)")
    assert not noted(imported, "bouton « button02 » : commandes non reprises")
    assert errors(imported) == []

    player = Player(compile_project(imported.project))
    player.show_menu(main.id)
    player.activate(pressed["Lire"].id)
    player.press(RemoteKey.TOP_MENU)
    assert player.activate(pressed["Reprendre"].id).screen is Screen.MOVIE


def test_a_title_of_several_videos_becomes_a_chain(tmp_path: Path) -> None:
    buttons = (
        button("button01", "Titre", action("jump titleset 1 title 1;")),
        button(
            "button02",
            "Trois",
            action("jump titleset 1 title 1 chapter 3;"),
            box=(100, 200, 200, 40),
        ),
    )
    xml = document(
        menus(menu(*buttons)),
        titles(
            title(
                vob("part.mp4", "0:00,2:00"), vob("other/part.mp4", "0:30"), post="call last menu;"
            )
        ),
    )
    imported = load(tmp_path, xml, files=("part.mp4", "other/part.mp4"))
    first, second = imported.project.titles

    assert (first.name, second.name) == ("part", "part (2)")
    assert [chapter.time_ms for chapter in first.chapters] == [0, 120_000]
    assert [chapter.time_ms for chapter in second.chapters] == [30_000]
    assert first.end_action == Action(kind=ActionKind.JUMP_TITLE, title_id=second.id)
    pressed = buttons_named(imported.project.menus[0])
    assert pressed["Titre"].actions == [Action(kind=ActionKind.JUMP_TITLE, title_id=first.id)]
    assert pressed["Trois"].actions == [
        Action(kind=ActionKind.PLAY_CHAPTER, title_id=second.id, chapter_number=1)
    ]
    assert noted(imported, "réunissait plusieurs vidéos")


def test_a_cut_start_is_kept_as_a_chapter(tmp_path: Path) -> None:
    buttons = (button("button01", "Lire", action("jump title 1;")),)
    xml = document(
        menus(menu(*buttons)),
        titles(
            title(vob("a.mp4", "0:00,1:00", 'startTime="10"'), post="jump next title;"),
            title(vob("b.mp4", "0:00", 'startTime="0.2"')),
        ),
    )
    imported = load(tmp_path, xml, files=("a.mp4", "b.mp4"))
    first, second = imported.project.titles
    [play] = imported.project.menus[0].buttons()

    assert [chapter.time_ms for chapter in first.chapters] == [10_000, 70_000]
    assert play.actions == [
        Action(kind=ActionKind.PLAY_CHAPTER, title_id=first.id, chapter_number=1)
    ]
    assert first.end_action == Action(kind=ActionKind.JUMP_TITLE, title_id=second.id)
    assert noted(imported, "le DVD commençait à 0:00:10")
    assert noted(imported, "« b » : la coupe du début faite pour le DVD n'est pas appliquée")


def test_a_cut_of_a_later_video_without_a_chapter_there_says_only_that(tmp_path: Path) -> None:
    videos = titles(title(vob("a.mp4"), vob("b.mp4", "0:30", 'startTime="10"')))
    xml = document(menus(menu()), videos)
    imported = load(tmp_path, xml, files=("a.mp4", "b.mp4"))
    first, second = imported.project.titles

    assert [chapter.time_ms for chapter in second.chapters] == [40_000]
    # the whole video, as the note says: not from its first chapter
    assert first.end_action == Action(kind=ActionKind.JUMP_TITLE, title_id=second.id)
    assert noted(imported, "« b » : la coupe du début faite pour le DVD n'est pas appliquée")
    assert not noted(imported, "le DVD commençait à")


def test_the_names_of_the_videos_in_buttons_and_texts(tmp_path: Path) -> None:
    buttons = (button("button01", "&lt;title&gt;", action("jump title 1;")),)
    xml = document(menus(menu(*buttons)), titles(title(vob("Les vacances.mp4"))))
    imported = load(tmp_path, xml, files=("Les vacances.mp4",))
    [film] = imported.project.titles
    [play] = imported.project.menus[0].buttons()

    assert (play.label, play.name_title_id) == ("Les vacances", film.id)


def test_what_a_video_cannot_keep_is_listed(tmp_path: Path) -> None:
    settings = vob(
        "a.mp4",
        attributes='recordingTime="30" fadeIn="1" pause="inf" videoFilters="eq" doNotTranscode="1"',
        content=(
            "<pad/><audio>other.ac3</audio>"
            '<textsub filename="a.srt" force="yes" fontsize="28"/>'
            '<textsub filename="a.sub"/>'
        ),
    )
    xml = document(
        "",
        titles(
            title(settings, pre="g0=1;", post="exit;"),
            title('<vob><slideshow><slide filename="p.jpg"/></slideshow></vob>'),
            title(vob("concat:b.mp4|c.mp4")),
            title(vob("http://example.com/d.mp4")),
            title(vob("photo.jpg")),
        ),
    )
    imported = load(tmp_path, xml, files=("a.mp4", "a.srt", "a.sub", "b.mp4", "photo.jpg"))
    first, second = imported.project.titles

    assert first.end_action == Action(kind=ActionKind.NONE)
    [subtitle] = first.subtitle_tracks
    assert (subtitle.path, subtitle.forced, subtitle.default) == (tmp_path / "a.srt", True, True)
    assert second.source_path == tmp_path / "b.mp4"
    for words in (
        "la coupe de la fin, les fondus, le recadrage et les bandes, les filtres vidéo, la copie "
        "sans ré-encodage (BDStyler décide seul), les pauses",
        "les pistes son venant d'un autre fichier",
        "La police des sous-titres",
        "sous-titres « a.sub » non repris",
        "ses commandes avant la lecture ne sont pas reprises (g0=1;)",
        "les diaporamas ne sont pas repris",
        "seul le premier est repris",
        "est une adresse, pas un fichier",
        "l'image fixe « photo.jpg »",
    ):
        assert noted(imported, words), words


def test_the_subtitle_files_take_the_languages_of_the_dvd(tmp_path: Path) -> None:
    """The DVD numbers them after the subtitles of the video, those left out counted; a name
    that gives a language keeps it.
    """
    languages = "".join(f'<subpicture lang="{code}"/>' for code in ("EN", "FR", "DE", "IT"))
    files = "".join(f'<textsub filename="{name}"/>' for name in ("x.sub", "a.srt", "b.es.srt"))
    videos = titles(title(vob("a.mp4", content=files)), languages=languages)
    imported = load(tmp_path, document("", videos), files=("a.mp4", "x.sub", "a.srt", "b.es.srt"))

    apply_analyses(imported, [analysed(imported.project.titles[0].source_path, subtitles=("und",))])

    embedded, first, second = imported.project.titles[0].subtitle_tracks
    assert (embedded.language, first.language, second.language) == ("eng", "ger", "spa")
    assert (first.path, second.path) == (tmp_path / "a.srt", tmp_path / "b.es.srt")


@pytest.mark.parametrize("there", [True, False], ids=["no ffprobe", "video missing"])
def test_subtitle_files_of_a_video_not_analyzed_take_their_languages(
    tmp_path: Path, there: bool
) -> None:
    videos = titles(
        title(vob("a.mp4", content='<textsub filename="a.srt"/>')),
        languages='<subpicture lang="FR"/>',
    )
    files = ("a.srt", "a.mp4") if there else ("a.srt",)
    imported = load(tmp_path, document("", videos), files=files)
    [film] = imported.project.titles

    analyses = [Analysis(film.source_path, error="ffprobe", tool_missing=True)] if there else []
    apply_analyses(imported, analyses)

    assert [track.language for track in imported.project.titles[0].subtitle_tracks] == ["fre"]


# --------------------------------------------------------------------------- #
# Files
# --------------------------------------------------------------------------- #
def test_paths_of_another_computer_are_found_beside_the_project(tmp_path: Path) -> None:
    xml = document(
        "",
        titles(title(vob("C:\\Users\\someone\\Videos\\a.mp4")), title(vob("videos\\b.mp4"))),
    )
    imported = load(tmp_path, xml, files=("a.mp4", "videos/b.mp4"))
    first, second = imported.project.titles
    assert first.source_path == tmp_path / "a.mp4"
    assert second.source_path == tmp_path / "videos" / "b.mp4"


def test_a_project_without_anything_is_empty(tmp_path: Path) -> None:
    imported = load(tmp_path, document())
    assert imported.is_empty


@pytest.mark.parametrize(
    ("content", "words"),
    [
        ('<!DOCTYPE dvdstyler [<!ENTITY a "b">]><dvdstyler/>', "DOCTYPE"),
        (
            '<!DOCTYPE d [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;">]>'
            "<dvdstyler>&b;</dvdstyler>",
            "DOCTYPE",
        ),
        ("<dvdstyler><vmgm></dvdstyler>", "XML invalide"),
        ('<?xml version="1.0" encoding="x-nothing"?><dvdstyler/>', "XML invalide"),
        ("<project/>", "pas un projet DVDStyler"),
        ("", "XML invalide"),
    ],
)
def test_files_that_are_refused(tmp_path: Path, content: str, words: str) -> None:
    path = tmp_path / "x.dvds"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(DvdStylerError, match=words):
        import_dvdstyler(path)


def test_files_beyond_the_bounds_are_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "x.dvds"
    path.write_text(EXAMPLE, encoding="utf-8")
    monkeypatch.setattr(dvdstyler_format, "MAX_ELEMENTS", 10)
    with pytest.raises(DvdStylerError, match="trop complexe"):
        import_dvdstyler(path)
    monkeypatch.undo()
    monkeypatch.setattr(dvdstyler_format, "MAX_FILE_BYTES", 100)
    with pytest.raises(DvdStylerError, match="trop gros"):
        import_dvdstyler(path)
    monkeypatch.undo()
    path.write_text("<dvdstyler>" * 100 + "</dvdstyler>" * 100, encoding="utf-8")
    with pytest.raises(DvdStylerError, match="trop complexe"):
        import_dvdstyler(path)
    with pytest.raises(DvdStylerError, match="illisible"):
        import_dvdstyler(tmp_path / "missing.dvds")


@pytest.mark.parametrize(
    "size", ['width="1e-320" height="405"', 'width="720" height="1e-320"'], ids=["width", "height"]
)
def test_a_canvas_too_small_is_that_of_a_dvd_picture(tmp_path: Path, size: str) -> None:
    buttons = menu(button("button01", "Lire", action(pgci="1")))
    xml = document(menus(buttons), titles(title(vob("a.mp4"))))
    imported = load(tmp_path, xml.replace('width="720" height="405"', size), files=("a.mp4",))

    [play] = imported.project.menus[0].buttons()
    assert play.rect.center == pytest.approx((200 * 1920 / 720, 120 * 1080 / 576), abs=1)
    assert errors(imported) == []


def test_a_hash_that_no_number_follows_is_part_of_the_name(tmp_path: Path) -> None:
    picture = button(
        "button01",
        "",
        action(pgci="1"),
        symbol='<image id="image" width="100%" height="100%" xlink:href="a.mp4#²"/>',
    )
    imported = load(tmp_path, document(menus(menu(picture)), titles(title(vob("a.mp4")))))

    [play] = imported.project.menus[0].buttons()
    assert play.style.image_path == tmp_path / "a.mp4#²"


def test_drawings_that_repeat_one_another_are_cut_short(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(dvdstyler_menus, "_MAX_VISITS", 40)
    again = '<use xlink:href="#s_obj02"/>' * 20
    objects = (
        item("obj01", again, (10, 10, 50, 50)),
        item("obj02", '<rect width="100%" height="100%"/>', (10, 100, 50, 50)),
        item("obj03", '<rect width="100%" height="100%"/>', (10, 200, 50, 50)),
    )
    imported = load(tmp_path, document(menus(menu(objects=objects))))

    assert noted(imported, "objet « obj01 » : dessin trop complexe, repris en partie seulement.")
    assert noted(imported, "les suivants ne sont pas repris")


def test_menus_without_any_video_say_that_one_is_needed(tmp_path: Path) -> None:
    imported = load(tmp_path, document(menus(menu(button("button01", "Rien")))))

    assert imported.project.titles == []
    assert noted(imported, "Aucune vidéo n'a été reprise")


def test_an_intro_leads_to_the_root_menu_of_a_titleset(tmp_path: Path) -> None:
    intro = menu(entry="title", post="jump titleset 1 menu entry root;")
    scenes = menu(button("button01", "Scènes", action(pgci="1")))
    root = menu(button("button01", "Racine", action(pgci="1")), entry="root")
    videos = menus(scenes, root) + titles(title(vob("a.mp4")))
    xml = document(f"<fpc>jump vmgm menu 1;</fpc>{menus(intro)}", videos)
    imported = load(tmp_path, xml, files=("a.mp4",))

    main = imported.project.main_menu()
    assert main is not None
    assert [each.label for each in main.buttons()] == ["Racine"]
    assert imported.project.first_play == Action(kind=ActionKind.JUMP_MENU)


def test_a_titleset_without_menus_goes_to_the_main_menu(tmp_path: Path) -> None:
    main = menu(button("button01", "Voir", action(pgci="1", tsi="0")), entry="title")
    videos = titles(title(vob("a.mp4"), post="call menu entry root;"))
    imported = load(tmp_path, document(menus(main), videos), files=("a.mp4",))

    (only,) = imported.project.titles
    assert only.end_action == Action(kind=ActionKind.JUMP_MENU)
    assert not noted(imported, "la cible n'existe pas")


def test_no_more_titles_and_menus_than_the_bounds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    videos = titles(title(vob("a.mp4")), title(vob("b.mp4")), title(vob("c.mp4")))
    xml = document(menus(menu(), menu()), videos, titles(title(vob("d.mp4"))))
    files = ("a.mp4", "b.mp4", "c.mp4", "d.mp4")

    monkeypatch.setattr(dvdstyler_import, "_MAX_TITLES", 2)
    monkeypatch.setattr(dvdstyler_import, "_MAX_MENUS", 1)
    imported = load(tmp_path, xml, files=files)
    assert [each.name for each in imported.project.titles] == ["a", "b"]
    assert len(imported.project.menus) == 1
    assert noted(imported, "Seules les 2 premières vidéos")
    assert noted(imported, "Seuls les 1 premiers menus")

    monkeypatch.undo()
    monkeypatch.setattr(dvdstyler_import, "_MAX_DVD_TITLES", 1)
    imported = load(tmp_path, xml, files=files)
    assert [each.name for each in imported.project.titles] == ["a"]
    assert noted(imported, "Seuls les 1 premiers titres")

    monkeypatch.undo()
    monkeypatch.setattr(dvdstyler_import, "_MAX_TITLESETS", 1)
    imported = load(tmp_path, xml, files=files)
    assert [each.name for each in imported.project.titles] == ["a", "b", "c"]
    assert noted(imported, "Seuls les 1 premiers titlesets")


def test_no_more_buttons_than_a_menu_takes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dvdstyler_menus, "MAX_BUTTONS", 1)
    buttons = (
        button("button01", "Un", action(pgci="1")),
        button("button02", "Deux", action(pgci="1"), box=(100, 200, 200, 40)),
    )
    imported = load(tmp_path, document(menus(menu(*buttons))))
    assert [each.label for each in imported.project.menus[0].buttons()] == ["Un"]
    assert noted(imported, "seuls les 1 premiers boutons")


# --------------------------------------------------------------------------- #
# The small languages of the file
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("text", "color"),
    [
        ("#fff", (255, 255, 255, 255)),
        ("#10203040", (16, 32, 48, 64)),
        (" RGB(255, 0, 50%) ", (255, 0, 128, 255)),
        ("rgba(1,2,3,0.5)", (1, 2, 3, 128)),
        ("yellow", (255, 255, 0, 255)),
        ("none", None),
        ("url(#gradient)", None),
        ("#12345", None),
        ("", None),
    ],
)
def test_colors(text: str, color: tuple[int, int, int, int] | None) -> None:
    assert parse_color(text) == color


@pytest.mark.parametrize(
    ("text", "milliseconds"),
    [
        ("0:00", 0),
        ("5:00", 300_000),
        ("10:00.500", 600_500),
        ("1:02:03", 3_723_000),
        ("0:00:01:10", 1_400),  # frames at 25
        ("90", 90_000),
        ("", None),
        ("1:-2", None),
        ("a:00", None),
        ("999999999:00:00", None),
    ],
)
def test_times(text: str, milliseconds: int | None) -> None:
    assert parse_time(text) == milliseconds


def test_lengths() -> None:
    assert length("50%", 200, 0) == 100
    assert length("12pt", 0, 0) == 16
    assert length("7.5px", 0, 0) == 7.5
    assert length("1e400", 0, 3) == 3
    assert length("nope", 0, 3) == 3


@pytest.mark.parametrize(
    "read",
    [
        lambda: length("1" + " " * 40_000 + "x", 200, 7),
        lambda: placed(0, 0, 10, 10, "a" * 30_000),
        lambda: parse_commands("/* " * 30_000),
    ],
    ids=["length", "transform", "comment"],
)
def test_long_values_are_read_at_once(read: Callable[[], object]) -> None:
    """A crafted file cannot hold the window: these took a time that grew with the square of
    their length.
    """
    started = time.perf_counter()
    read()
    assert time.perf_counter() - started < 3


def test_a_placement_turns_and_moves() -> None:
    box = placed(10, 0, 20, 10, "translate(5,5) rotate(90)")
    # turned about the origin first, then moved
    assert (box.x + box.width / 2, box.y + box.height / 2) == pytest.approx((0, 25))
    assert box.angle == 90 and not box.partial
    assert placed(0, 0, 1, 1, "scale(2)").partial


def test_styles_inherit_as_in_svg() -> None:
    from xml.etree import ElementTree

    outer = ElementTree.fromstring('<g fill="#ff0000" opacity="0.5" visibility="hidden"/>')
    inner = ElementTree.fromstring('<g style="fill-opacity:0.5;visibility:visible"/>')
    style = Style().of(outer)
    assert style.hidden
    style = style.of(inner)
    assert not style.hidden
    assert style.paint("fill") == (255, 0, 0, 64)


@pytest.mark.parametrize(
    ("script", "expected"),
    [
        ("jump title 2 chapter 3;", [(CommandKind.TITLE, None, 2, 3, "")]),
        ("call vmgm menu 1 resume 2;", [(CommandKind.MENU, -1, 1, None, "")]),
        ("jump titleset 3 menu entry root;", [(CommandKind.MENU, 2, None, None, "root")]),
        ("call last menu;", [(CommandKind.LAST_MENU, None, None, None, "")]),
        ("jump next title;", [(CommandKind.NEXT_TITLE, None, None, None, "")]),
        ("button=2048;", [(CommandKind.BUTTON, None, 2048, None, "")]),
        ("audio = 1 * 2;", [(CommandKind.AUDIO, None, 2, None, "")]),
        ("/* a comment */ exit;", [(CommandKind.EXIT, None, None, None, "")]),
        ("if (g0 eq 1) { jump title 1; }", [(CommandKind.OTHER, None, None, None, "")]),
        ("g0 = 2;", [(CommandKind.OTHER, None, None, None, "")]),
        ("   ", []),
    ],
)
def test_commands(script: str, expected: list[tuple[object, ...]]) -> None:
    found: list[Command] = parse_commands(script)
    assert [(c.kind, c.domain, c.number, c.chapter, c.entry) for c in found] == expected


def test_a_dvd_title_of_the_ntsc_system(tmp_path: Path) -> None:
    xml = document("", titles(title(vob("a.mp4"))), videoFormat="3")
    imported = load(tmp_path, xml, files=("a.mp4",))
    assert imported.project.disc.frame_rate == FPS_29_97
