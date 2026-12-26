"""A disc of the videos of a phone (``android/``: ``bdstyler_android.films_disc``), on the model
alone: a template, its slots filled, its empty slots removed, the frame rate, the texts.
"""

from __future__ import annotations

import shutil
import time
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from bdstyler.bdmv import compile_project
from bdstyler.bdmv.bdmvkit_writer import _SUPPORTED_RATES
from bdstyler.bdmv.plan import forced_copy_hint
from bdstyler.core.disc_choices import DISC_RATES
from bdstyler.core.media_import import Analysis, disc_frame_rate
from bdstyler.core.slots import empty_slots
from bdstyler.core.video_format import rates_of
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    ActionKind,
    AudioStreamInfo,
    Button,
    FrameRate,
    MediaInfo,
    MenuResolution,
    Project,
    SourceChapter,
    TextElement,
    VideoFormat,
    VideoStreamInfo,
)

ANDROID_PYTHON = Path(__file__).resolve().parents[1] / "android" / "app" / "src" / "main" / "python"


@pytest.fixture
def films_disc(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    monkeypatch.syspath_prepend(str(ANDROID_PYTHON))
    from bdstyler_android import films_disc

    yield films_disc


#: What phones film at.
FPS_30 = FrameRate(30)


def video(name: str, rate: FrameRate | None = FPS_30, seconds: int = 60) -> Analysis:
    """The analysis of a video filmed by a phone: 1080 lines, AAC sound."""
    path = Path("/storage/emulated/0/DCIM/Camera") / name
    info = MediaInfo(
        path=path,
        container="mov,mp4,m4a,3gp,3g2,mj2",
        duration_ms=seconds * 1000,
        video=VideoStreamInfo(codec="h264", width=1920, height=1080, frame_rate=rate),
        audio=[AudioStreamInfo(codec="aac", channels=2)],
    )
    return Analysis(path, info=info)


def buttons(project: Project) -> list[Button]:
    return [button for menu in project.menus for button in menu.buttons()]


def test_the_templates_that_take_videos(films_disc: ModuleType) -> None:
    choices = {choice["key"]: choice["slots"] for choice in films_disc.template_choices()}
    assert choices == {
        "movie": 1,
        "movie-bonuses": 4,
        "series": 6,
        "memories": 8,
        "direct-play": 1,
        "concert": 1,
        "wedding": 4,
        "birthday": 4,
        "travel": 4,
        "sport": 2,
        "show": 2,
        "double-feature": 2,
        "gallery": 12,
        "christmas": 4,
        "baby": 4,
    }  # the empty project takes none


def test_the_videos_fill_the_slots_and_the_empty_ones_go(films_disc: ModuleType) -> None:
    videos = [video("a.mp4"), video("b.mp4"), video("c.mp4")]
    project = films_disc.build_project("series", videos)

    assert [title.source_path for title in project.titles] == [v.path for v in videos]
    assert empty_slots(project) == []
    main = project.menus[0]
    leads_to = [
        action.title_id
        for button in main.buttons()
        for action in button.actions
        if action.kind is ActionKind.JUMP_TITLE
    ]
    assert leads_to == [project.titles[0].id] + [title.id for title in project.titles]  # all + 3
    # The third episode went on to the fourth, which is gone: it goes on to what ended the
    # series, the menu.
    assert project.titles[2].end_action.kind is ActionKind.JUMP_MENU
    assert project.titles[1].end_action.title_id == project.titles[2].id
    # The navigation leads only to buttons that are still there, and one of them is selected first.
    kept = {button.id for button in main.buttons()}
    for button in main.buttons():
        assert set(button.navigation.targets()) <= kept
    default = main.default_button()
    assert default is not None and default.id in kept


def test_a_chapter_menu_gets_its_chapters(films_disc: ModuleType) -> None:
    project = films_disc.build_project("movie", [video("film.mp4", seconds=600)])
    (film,) = project.titles  # 10 minutes, 6 chapter buttons: one chapter every 100 s
    assert [chapter.time_ms for chapter in film.chapters] == [n * 100_000 for n in range(6)]


def chapters_asked(project: Project) -> list[int]:
    """The chapter that each button of the menus asks for."""
    return [
        action.chapter_number
        for button in buttons(project)
        for action in button.actions
        if action.kind is ActionKind.PLAY_CHAPTER
    ]


def assert_navigation_kept(project: Project) -> None:
    """The navigation of each menu only leads to its buttons, and its default one is there."""
    for menu in project.menus:
        kept = {button.id for button in menu.buttons()}
        for button in menu.buttons():
            assert set(button.navigation.targets()) <= kept
        assert menu.default_button_id is None or menu.default_button_id in kept


@pytest.mark.parametrize(
    ("template", "seconds", "asked"),
    [
        pytest.param("movie", 5, [1], id="film: 5 s, too short for 6 chapters of a second"),
        pytest.param("movie", 6, [1, 2, 3, 4, 5, 6], id="film: 6 s, a chapter each second"),
        pytest.param("movie-bonuses", 3, [1], id="film and bonuses: 3 s, 4 chapter buttons"),
        pytest.param("direct-play", 2, [1], id="direct play: 2 s, 6 chapter buttons"),
        pytest.param("concert", 9, [1], id="concert: 9 s, 10 songs"),
    ],
)
def test_a_video_too_short_for_the_chapter_menu_keeps_the_buttons_it_can_play(
    films_disc: ModuleType, template: str, seconds: int, asked: list[int]
) -> None:
    # Before, the plan refused the disc ("chapter 2 asked, « Film » has only 1"), and there is
    # no editor on the phone to remove the buttons left over.
    project = films_disc.build_project(template, [video("clip.mp4", seconds=seconds)])
    assert chapters_asked(project) == asked
    compile_project(project)  # no PlanError
    assert_navigation_kept(project)


def test_the_chapters_of_a_video_stay_and_the_buttons_left_over_go(films_disc: ModuleType) -> None:
    analysis = video("film.mkv", seconds=600)
    assert analysis.info is not None
    analysis.info.chapters = [SourceChapter(time_ms=time) for time in (0, 120_000, 300_000)]
    project = films_disc.build_project("movie", [analysis])
    (film,) = project.titles  # its own 3 chapters, not 6 spread over it
    assert [chapter.time_ms for chapter in film.chapters] == [0, 120_000, 300_000]
    assert chapters_asked(project) == [1, 2, 3]
    compile_project(project)
    assert_navigation_kept(project)


def test_more_videos_than_slots_or_none_are_refused(films_disc: ModuleType) -> None:
    with pytest.raises(ValueError, match="movie: 1 videos at most, not 2"):
        films_disc.build_project("movie", [video("a.mp4"), video("b.mp4")])
    with pytest.raises(ValueError):
        films_disc.build_project("series", [])


@pytest.mark.parametrize(
    ("rates", "expected"),
    [
        pytest.param([FPS_30], FPS_29_97, id="a phone: 30"),
        pytest.param([FrameRate(60)], FPS_29_97, id="60: one image out of two"),
        pytest.param([FrameRate(50)], FPS_25, id="50: one image out of two"),
        pytest.param([FPS_25], FPS_25, id="25"),
        pytest.param([FPS_24], FPS_23_976, id="24: the writer has no 24"),
        pytest.param([FrameRate(100)], FPS_25, id="100: halved twice, not once"),
        pytest.param([FPS_23_976], FPS_23_976, id="a film"),
        pytest.param([None], FPS_23_976, id="unknown: as on the desktop"),
    ],
)
def test_the_frame_rate_of_the_disc_follows_the_videos(
    films_disc: ModuleType, rates: list[FrameRate | None], expected: FrameRate
) -> None:
    analyses = [video(f"{number}.mp4", rate) for number, rate in enumerate(rates)]
    assert films_disc.disc_frame_rate(analyses) == expected
    assert films_disc.build_project("memories", analyses).disc.frame_rate == expected


def test_a_disc_of_the_videos_of_a_phone_is_a_1080_disc_at_a_rate_it_can_have(
    films_disc: ModuleType,
) -> None:
    # the phone makes no 720p disc: the rate is chosen among those of the format of the project
    project = films_disc.build_project("memories", [video("a.mp4", FPS_25)])
    assert project.disc.video_format is VideoFormat.HD_1080
    assert project.disc.frame_rate in rates_of(project.disc.video_format)
    assert {menu.resolution for menu in project.menus} == {MenuResolution.HD_1080}


def test_the_disc_frame_rate_is_the_one_of_the_core(films_disc: ModuleType) -> None:
    # moved to the core (the desktop suggests with it): the application keeps the name
    assert films_disc.disc_frame_rate is disc_frame_rate


def test_every_frame_rate_offered_is_one_the_writer_accepts() -> None:
    """The **Disc** tab of the editor lists the rates of the core and the quick disc chooses among
    them: one that the writer refuses (24, up to 1.2.0) made a project that could not be
    compiled."""
    offered = {(rate.numerator, rate.denominator) for rate in DISC_RATES}
    assert offered == _SUPPORTED_RATES
    assert (FPS_24.numerator, FPS_24.denominator) not in offered


def test_the_frame_rate_of_most_of_the_length_wins(films_disc: ModuleType) -> None:
    short_film, long_clip = video("a.mkv", FPS_23_976, 100), video("b.mp4", FPS_30, 300)
    assert films_disc.disc_frame_rate([short_film, long_clip]) == FPS_29_97
    tie = [video("a.mkv", FPS_25, 100), video("b.mp4", FPS_23_976, 100)]
    assert films_disc.disc_frame_rate(tie) == FPS_25  # the first video's


def test_the_texts_of_the_menus_can_be_changed(films_disc: ModuleType) -> None:
    project = films_disc.build_project("memories", [video("a.mp4"), video("b.mp4")])
    texts = films_disc.menu_texts(project)
    kinds = [(text["menu"], text["kind"]) for text in texts]
    main = project.menus[0].name
    assert kinds == [(main, "text"), (main, "text"), (main, "button"), (main, "button")]

    first_text, _, first_button, _ = texts
    films_disc.set_texts(project, {first_text["id"]: "Nos vacances", first_button["id"]: "Plage"})
    elements = {element.id: element for element in project.menus[0].elements}
    title = elements[first_text["id"]]
    assert isinstance(title, TextElement) and title.text == "Nos vacances"
    assert buttons(project)[0].label == "Plage"
    assert buttons(project)[1].label == texts[3]["text"]  # what is not named keeps its text


def test_the_check_of_the_disc_runs_without_the_box_that_the_application_has_not(
    films_disc: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str | None] = []

    def assess(*_: object, **__: object) -> SimpleNamespace:
        seen.append(forced_copy_hint("Film"))
        return SimpleNamespace(errors=[], iso_errors=[], warnings=[], size_bound=None)

    monkeypatch.setattr(films_disc, "assess", assess)
    monkeypatch.setattr(films_disc.media_import, "analyze", lambda path: video(Path(path).name))
    films_disc.plan_disc([Path("a.mp4")], "movie", tmp_path / "work")
    assert seen == [None]
    assert forced_copy_hint("Film") is not None  # the box is back outside


def test_the_room_counts_the_disc_and_its_image(
    films_disc: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert films_disc.room(tmp_path, None) is None  # the size of the disc unknown
    assert films_disc.room(tmp_path / "missing", 1_000) is None

    usage = shutil.disk_usage(tmp_path)
    monkeypatch.setattr(shutil, "disk_usage", lambda path: usage._replace(free=5_000))
    room = films_disc.room(tmp_path, 1_000)
    assert room == {"free": 5_000, "needed": 2_000 + films_disc.IMAGE_MARGIN}


@pytest.mark.parametrize(
    ("name", "start"),
    [
        ("Nos vacances", "Nos vacances "),
        ('Été 2026 : "la mer"', "Été 2026 la mer "),
        ("../../etc", "etc "),
        ("AC/DC\tlive", "AC DC live "),
        ("  ...  ", "BDStyler "),
    ],
)
def test_the_name_of_the_image(films_disc: ModuleType, name: str, start: str) -> None:
    when = time.mktime((2026, 12, 5, 9, 41, 7, 0, 0, -1))
    assert films_disc.iso_name(name, when) == f"{start}2026-12-05 09.41.07.iso"
