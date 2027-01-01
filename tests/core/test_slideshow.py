"""A slideshow of photos as a title (issue #21): the model and its file, the chapters that follow
the photos, the checks, the plan, the pictures of the buttons and what the pipeline says before a
compilation. The video made of it: ``tests/bdmv/test_slideshow_clip.py`` and
``tests/integration/test_slideshow_disc.py``.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import PlanError, compile_project, plan_from_json, plan_to_json
from bdstyler.bdmv.slideshow_clip import work_bytes
from bdstyler.core import media_import
from bdstyler.core.chapter_detection import Method, Sensitivity, request_for
from bdstyler.core.chapter_menus import chapter_pages, refusal
from bdstyler.core.chapters import ChapterError
from bdstyler.core.frames import FrameFit, FrameSource, Unavailable, frame_key, frame_source
from bdstyler.core.pipeline import CompileSettings, assess, check_space, disc_usage
from bdstyler.core.project_io import load_project, project_from_dict, project_to_dict, save_project
from bdstyler.core.quick_disc import remove_missing_chapters
from bdstyler.core.slideshow import (
    chapters_locked_text,
    new_slideshow_title,
    slideshow_chapters,
    slideshow_fields,
)
from bdstyler.core.slots import (
    automatic_moments,
    empty_slots,
    is_slot,
    moments_following,
    video_fields,
)
from bdstyler.core.user_templates import template_project
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Chapter,
    EncodingMode,
    FitMode,
    MediaInfo,
    Project,
    Rect,
    Slide,
    Slideshow,
    SlideTransition,
    Title,
    VideoStreamInfo,
    validate_project,
)


def photos(folder: Path, *names: str) -> list[Path]:
    paths = []
    for name in names:
        path = folder / name
        path.write_bytes(b"photo")
        paths.append(path)
    return paths


def with_slideshow(title: Title, *chapters: int) -> Project:
    """A project of this title alone, its main menu with a button that plays it and one for
    each chapter of ``chapters``.
    """
    project = Project.new("Photos")
    project.add_title(title)
    actions = [Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)]
    actions += [
        Action(kind=ActionKind.PLAY_CHAPTER, title_id=title.id, chapter_number=number)
        for number in chapters
    ]
    for k, action in enumerate(actions):
        button = Button(
            id=f"button-{k}", label=f"B{k}", rect=Rect(100, 100 + 120 * k, 400, 100),
            actions=[action],
        )  # fmt: skip
        project.menus[0].elements.append(button)
    return project


def codes(project: Project) -> list[str]:
    return [issue.code for issue in validate_project(project)]


# --------------------------------------------------------------------------- #
# The model and the file
# --------------------------------------------------------------------------- #
class TestTimeline:
    def test_each_photo_is_on_screen_for_its_duration_fades_included(self) -> None:
        show = Slideshow(
            slides=[Slide(path=Path(n), duration_ms=d) for n, d in (("a", 5000), ("b", 3000))]
        )
        assert show.fade_ms == 1000  # the default transition is a fade of a second
        assert show.starts_ms() == [0, 5000] and show.duration_ms == 7000
        assert [show.slide_at(t) for t in (0, 4999, 5000, 99_000)] == [0, 0, 1, 1]

    def test_cuts_and_a_single_photo_overlap_nothing(self) -> None:
        slides = [Slide(path=Path(n)) for n in "abc"]
        cuts = Slideshow(slides=slides, transition=SlideTransition.CUT)
        assert cuts.fade_ms == 0 and cuts.starts_ms() == [0, 5000, 10_000]
        assert cuts.duration_ms == 15_000
        alone = Slideshow(slides=slides[:1])
        assert alone.fade_ms == 0 and alone.duration_ms == 5000

    def test_no_photo_lasts_nothing(self) -> None:
        empty = Slideshow()
        assert empty.duration_ms == 0 and empty.starts_ms() == [] and empty.slide_at(0) is None
        assert Title(slideshow=empty).duration_ms is None
        assert Title(slideshow=Slideshow(slides=[Slide(path=Path("a"))])).duration_ms == 5000


def test_a_slideshow_is_saved_and_read_back(tmp_path: Path) -> None:
    pictures = photos(tmp_path, "plage.jpg", "port été.png")
    title = new_slideshow_title(pictures, "Été")
    assert title.slideshow is not None
    title.slideshow = replace(
        title.slideshow,
        transition=SlideTransition.CUT,
        transition_ms=1500,
        fit=FitMode.COVER,
        music=tmp_path / "air.mp3",
    )
    title.slideshow.slides[1].name = "Le port"
    title.chapters = slideshow_chapters(title.slideshow)
    project = with_slideshow(title, 2)
    file = tmp_path / "vacances.bdstyler"
    save_project(project, file)
    stored = json.loads(file.read_text(encoding="utf-8"))["project"]["titles"][0]["slideshow"]
    assert stored["slides"][0] == {"path": "plage.jpg", "duration_ms": 5000, "name": ""}
    assert (stored["transition"], stored["fit"], stored["music"]) == ("cut", "cover", "air.mp3")
    assert load_project(file) == project


def test_a_project_without_a_slideshow_reads_as_before(sample_project: Project) -> None:
    data = project_to_dict(sample_project)
    assert all(title["slideshow"] is None for title in data["project"]["titles"])
    for title in data["project"]["titles"]:
        del title["slideshow"]  # as a file that never had the field
    assert project_from_dict(data) == sample_project


def test_the_chapters_are_those_of_the_photos_after_a_change_by_hand(tmp_path: Path) -> None:
    title = new_slideshow_title(photos(tmp_path, "a", "b", "c"))
    assert title.slideshow is not None
    title.slideshow.slides[1].name = "Le port"
    project = with_slideshow(title)
    data = project_to_dict(project)
    stored = data["project"]["titles"][0]
    stored["chapters"] = [{"time_ms": 123, "name": "à la main"}]
    read = project_from_dict(data).titles[0]
    assert [(c.time_ms, c.name) for c in read.chapters] == [
        (0, "Photo 1"),
        (5000, "Le port"),
        (9000, "Photo 3"),
    ]
    # a list that stands where the photos are keeps the names of its unnamed ones
    stored["chapters"] = [
        {"time_ms": 0, "name": "Beach"},
        {"time_ms": 5000, "name": "Harbour"},
        {"time_ms": 9000, "name": ""},
    ]
    read = project_from_dict(data).titles[0]
    assert [c.name for c in read.chapters] == ["Beach", "Le port", "Photo 3"]


def test_a_video_title_made_into_a_slideshow_and_back(tmp_path: Path) -> None:
    title = Title(
        name="Film", source_path=tmp_path / "film.mkv", encoding=EncodingMode.REMUX,
        chapters=[Chapter(time_ms=0), Chapter(time_ms=30_000)],
    )  # fmt: skip
    show = Slideshow(slides=[Slide(path=p) for p in photos(tmp_path, "a", "b")])
    fields = slideshow_fields(title, show)
    assert fields["source_path"] is None and fields["media"] is None
    assert fields["encoding"] is EncodingMode.AUTO
    assert [c.time_ms for c in fields["chapters"]] == [0, 5000]
    for name, value in fields.items():
        setattr(title, name, value)
    assert not is_slot(title)

    project = with_slideshow(title)
    video = MediaInfo(
        path=tmp_path / "film2.mkv",
        duration_ms=60_000,
        video=VideoStreamInfo(codec="h264", width=1920, height=1080),
    )
    analysis = media_import.Analysis(path=video.path, info=video)
    back = video_fields(project, title, analysis)
    assert back["slideshow"] is None and back["source_path"] == video.path
    assert back["chapters"] == []  # the chapters of the photos do not go to the video


def test_the_pictures_of_the_buttons_move_with_the_photos(tmp_path: Path) -> None:
    title = new_slideshow_title(photos(tmp_path, "a", "b", "c"))
    project = with_slideshow(title, 3)
    button = project.menus[0].buttons()[1]
    button.thumbnail_title_id = title.id
    key = (project.menus[0].id, button.id)
    button.thumbnail_time_ms = automatic_moments(project, title)[key]
    assert 9000 < button.thumbnail_time_ms < 13_000  # a little into the third photo
    assert title.slideshow is not None
    longer = replace(
        title.slideshow,
        slides=[replace(slide, duration_ms=8000) for slide in title.slideshow.slides],
    )
    [(menu_id, button_id, moved)] = moments_following(
        project, title, slideshow_fields(title, longer)
    )
    assert (menu_id, button_id) == key and 15_000 < moved < 22_000


def test_a_slideshow_is_no_slot_and_a_template_of_the_project_drops_it(tmp_path: Path) -> None:
    project = with_slideshow(new_slideshow_title(photos(tmp_path, "a", "b")))
    assert empty_slots(project) == []
    [title] = template_project(project).titles
    assert title.slideshow is None and title.chapters == [] and is_slot(title)


def test_a_disc_of_a_template_keeps_the_buttons_of_the_chapters_of_a_slideshow(
    tmp_path: Path,
) -> None:
    project = with_slideshow(new_slideshow_title(photos(tmp_path, "a", "b")), 2, 3)
    remove_missing_chapters(project)
    actions = [button.actions[0].chapter_number for button in project.menus[0].buttons()]
    assert actions == [1, 2]  # the one that asks a third photo goes


def test_the_title_says_what_it_is(tmp_path: Path) -> None:
    title = new_slideshow_title(photos(tmp_path, "a", "b"))
    symbol, status = media_import.title_status(title)
    assert symbol == "✓" and status == "diaporama de 2 photos"
    lines = media_import.describe_title(title)
    assert lines[0] == "Diaporama : 2 photos, 0:00:09"
    assert "Sans musique" in lines[2]
    assert media_import.title_status(Title(slideshow=Slideshow()))[0] == "✗"


def test_nothing_of_a_slideshow_is_detected(tmp_path: Path) -> None:
    title = new_slideshow_title(photos(tmp_path, "a", "b"))
    with pytest.raises(ChapterError) as refused:
        request_for(title, Method.BLACK, Sensitivity.NORMAL, 1000)
    assert str(refused.value) == chapters_locked_text()


def test_a_chapter_menu_of_a_slideshow(tmp_path: Path) -> None:
    title = new_slideshow_title(photos(tmp_path, "a", "b"))
    project = with_slideshow(title)
    assert refusal(project, title.id) is None
    pages = chapter_pages(project, title.id)
    assert pages


# --------------------------------------------------------------------------- #
# The checks and the plan
# --------------------------------------------------------------------------- #
class TestChecks:
    def test_a_slideshow_with_photos_is_fine(self, tmp_path: Path) -> None:
        project = with_slideshow(new_slideshow_title(photos(tmp_path, "a", "b")), 2)
        assert [code for code in codes(project) if code.startswith("title.")] == []

    def test_an_empty_one_is_refused_at_the_compilation_only(self) -> None:
        project = with_slideshow(Title(name="Vide", slideshow=Slideshow()))
        [issue] = [i for i in validate_project(project) if i.code == "title.slideshow_empty"]
        assert issue.severity.value == "warning"
        with pytest.raises(PlanError) as refused:
            compile_project(project)
        assert [i.code for i in refused.value.issues] == ["title.slideshow_empty"]
        assert compile_project(project, slots=True).titles[0].duration_s is None

    @pytest.mark.parametrize(
        ("change", "code"),
        [
            (lambda t: setattr(t, "source_path", Path("v.mkv")), "title.source_and_slideshow"),
            (lambda t: setattr(t.slideshow.slides[0], "duration_ms", 900), "title.slide_too_short"),
            (
                lambda t: setattr(t.slideshow.slides[1], "duration_ms", 1900),
                "title.slide_too_short",
            ),
            (lambda t: setattr(t.slideshow, "transition_ms", 100), "title.slideshow_transition"),
            (lambda t: setattr(t.slideshow, "transition_ms", 6000), "title.slideshow_transition"),
            (
                lambda t: t.slideshow.slides.extend([Slide(path=Path("p"))] * 1000),
                "title.slideshow_too_long",
            ),
        ],
    )
    def test_what_it_refuses(
        self, tmp_path: Path, change: Callable[[Title], object], code: str
    ) -> None:
        title = new_slideshow_title(photos(tmp_path, "a", "b"))
        project = with_slideshow(title)
        change(title)
        assert code in codes(project)
        with pytest.raises(PlanError):
            compile_project(project)

    def test_a_fade_out_of_range_is_said_as_a_requirement(self, tmp_path: Path) -> None:
        title = new_slideshow_title(photos(tmp_path, "a", "b"))
        project = with_slideshow(title)
        assert title.slideshow is not None
        title.slideshow.transition_ms = 6000
        [issue] = [i for i in validate_project(project) if i.code == "title.slideshow_transition"]
        assert issue.message.endswith("un fondu du diaporama doit durer de 0,2 à 5 s.")

    def test_short_photos_without_fades_are_fine(self, tmp_path: Path) -> None:
        title = new_slideshow_title(photos(tmp_path, "a", "b"), duration_ms=1000)
        assert title.slideshow is not None
        title.slideshow.transition = SlideTransition.CUT
        title.chapters = slideshow_chapters(title.slideshow)
        assert [c for c in codes(with_slideshow(title)) if c.startswith("title.")] == []


class TestPlan:
    def test_what_the_writer_is_given(self, tmp_path: Path) -> None:
        pictures = photos(tmp_path, "a.jpg", "b.jpg", "c.jpg")
        title = new_slideshow_title(pictures, "Été")
        assert title.slideshow is not None
        title.slideshow.music = tmp_path / "air.mp3"
        plan = compile_project(with_slideshow(title, 2))
        [movie] = plan.titles
        assert movie.slideshow is not None
        assert [slide.start_ms for slide in movie.slideshow.slides] == [0, 5000, 9000]
        assert (movie.slideshow.fade_ms, movie.slideshow.duration_ms) == (1000, 13_000)
        assert movie.slideshow.music == tmp_path / "air.mp3"
        assert movie.source == Path(f"{title.id}.mov")  # made by the writer
        assert movie.chapters == (0.0, 5.0, 9.0) and movie.duration_s == 13.0
        assert not movie.copy_video and not movie.deinterlace and movie.frame_pick == 1
        [audio] = movie.audio
        assert audio.stream_index is None and audio.codec == "ac3" and audio.channels == 2
        warnings = [issue.code for issue in plan.warnings if issue.code.startswith("title.")]
        assert warnings == ["title.slideshow_experimental"]
        assert plan_from_json(plan_to_json(plan)) == plan

    def test_a_chapter_button_asks_the_photo_of_its_number(self, tmp_path: Path) -> None:
        title = new_slideshow_title(photos(tmp_path, "a", "b", "c"))
        title.chapters = [Chapter(time_ms=12_345)]  # stale: the plan reads the photos
        plan = compile_project(with_slideshow(title, 3))
        assert plan.titles[0].chapters == (0.0, 5.0, 9.0)
        jumps = [button.jump for button in plan.menus[0].buttons]
        assert [jump.chapter for jump in jumps if jump is not None][-1] == 3

    def test_the_disc_is_sized_and_the_work_files_counted(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        project = with_slideshow(new_slideshow_title(photos(tmp_path, "a", "b")))
        usage = disc_usage(project, writer=BdmvkitWriter())
        assert usage.fits is True
        plan = compile_project(project)
        assert work_bytes(plan) > 0
        settings = CompileSettings(tmp_path / "disc")
        assert check_space(settings, 1, plan) == []
        [warning] = check_space(settings, 10**18, plan)
        assert str(tmp_path / "disc") in warning


def test_the_missing_files_of_a_slideshow_are_said_before_compiling(tmp_path: Path) -> None:
    title = new_slideshow_title(photos(tmp_path, "a.jpg", "b.jpg", "c.jpg"), "Été")
    assert title.slideshow is not None
    title.slideshow.music = tmp_path / "air.mp3"
    (tmp_path / "b.jpg").unlink()
    (tmp_path / "c.jpg").unlink()
    errors = assess(with_slideshow(title), writer=BdmvkitWriter()).errors
    lost = [error for error in errors if "diaporama" in error]
    assert len(lost) == 2
    assert "2 photos" in lost[0] and str(tmp_path / "b.jpg") in lost[0]
    assert "musique" in lost[1] and str(tmp_path / "air.mp3") in lost[1]


# --------------------------------------------------------------------------- #
# The pictures of its instants (thumbnails, the chapter editor)
# --------------------------------------------------------------------------- #
def test_the_picture_of_an_instant_is_the_photo_of_its_chapter(tmp_path: Path) -> None:
    pictures = photos(tmp_path, "a.jpg", "b.jpg")
    title = new_slideshow_title(pictures)
    source = frame_source(title)
    assert isinstance(source, FrameSource) and source.duration_ms == 9000
    keys = [frame_key(source, time, 320, 180, FrameFit.COVER) for time in (0, 4999, 5000, 9000)]
    assert [key.path for key in keys] == [pictures[0], pictures[0], pictures[1], pictures[1]]
    assert all(key.photo_fit is FitMode.CONTAIN and key.time_ms == 0 for key in keys)
    assert keys[0] == keys[1]  # one extraction for the instants of one photo
    assert frame_source(Title(slideshow=Slideshow())) is Unavailable.NO_PHOTO
