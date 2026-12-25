"""Buttons that show a picture of a video, from project to disc with the real tools (issue 1, since
2.2.0).

It proves what the chain keeps of the pictures: ffmpeg gets the picture of the instant asked, the
menu draws it in its background and leaves a hole in the pictures of the button, and the disc that
results is read back by the independent judges: the first picture of the clip of the menu shows the
frame in the box of its button, and the streams of the buttons are transparent there. It does NOT
prove that a player shows them: not tried on a player yet.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import DiscPlan, plan_from_json
from bdstyler.core.pipeline import CompileSettings, prepare
from bdstyler.core.project_io import save_project
from bdstyler.core.thumbnail_area import layout_of
from bdstyler.core.thumbnails import (
    ThumbnailBatch,
    extract_thumbnails,
    thumbnail_warnings,
    with_frames,
)
from bdstyler.diagnostics import bdparse, ig_pictures, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.encoders.ffmpeg import Frame
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.gui import menu_raster
from bdstyler.models import Action, ActionKind, Button, ButtonState, Project, Rect, Title
from bdstyler.tasks import ToolError

from ..core.thumbnails_support import EXPERIMENTAL
from . import test_disc_pipeline
from .test_disc_pipeline import FFMPEG, Built, build_disc, judge
from .test_disc_without_qt import ANDROID_PYTHON
from .test_image_buttons_disc import stream

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

FIRST, SECOND, PLAIN = "first", "second", "plain"
LABELS = {FIRST: "Début", SECOND: "Milieu", PLAIN: "Texte"}
#: The instants of the two buttons: two pictures of the test film that look nothing alike.
INSTANTS = {FIRST: 1_000, SECOND: 4_000}
#: What the chain keeps of a picture, in levels of a channel, through one encoding of the video
#: (4:2:0 at the quality of a draft, BT.709) of a picture of a busy test pattern: measured at 10.
CLOSE = 16.0
#: Python where Qt cannot be imported, as on Android: the project, its pictures got by the real
#: ffmpeg, the disc compiled with the renderer of the phone (``frames=`` given as the application
#: gives it), the plan and the first picture asked for written beside it.
NO_QT = """
import sys
sys.modules["PySide6"] = None  # importing it fails, as on Android
"""
COMPILE = (
    NO_QT
    + """
from pathlib import Path
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import plan_to_json
from bdstyler.core.frames import extract_for_preview
from bdstyler.core.pipeline import CompileSettings, execute, prepare
from bdstyler.core.project_io import load_project
from bdstyler.core.thumbnails import extract_thumbnails, with_frames
from bdstyler_android.rendering import render_menu_assets, render_screen

project = load_project("project.bdstyler")
batch = extract_thumbnails(project, extract=extract_for_preview)
assert batch.extracted == 2 and batch.kept == 0 and batch.warnings == (), batch
menu = project.menus[0].id
for name in ("first", "second"):
    frame = batch.frames[(menu, name)]
    Path(name + ".rgba").write_bytes(frame.rgba)
    Path(name + ".size").write_text(f"{frame.width} {frame.height}")
job = prepare(
    project,
    CompileSettings(Path("DISC").resolve(), None, draft=True),
    render_assets=with_frames(render_menu_assets, batch),
    writer=BdmvkitWriter(),
    render_subtitles=render_screen,
)
report = execute(job)
assert report.outcome == "succeeded", report.message
Path("plan.json").write_text(plan_to_json(job.plan), encoding="utf-8")
"""
)
#: The modules of the pictures of the videos, imported where Qt cannot be: none may need it.
MODULES = (
    "bdstyler.core.thumbnails",
    "bdstyler.core.thumbnail_area",
    "bdstyler.core.frames",
    "bdstyler.raster.thumbnails",
)
IMPORT = (
    NO_QT
    + f"""
import importlib
for name in {MODULES!r}:
    importlib.import_module(name)
    assert name in sys.modules, name
assert not [n for n in sys.modules if n.startswith("PySide6.") or n == "bdstyler.gui"], "Qt loaded"
"""
)


def failing(key: object, cancel: object) -> Frame:
    """ffmpeg, that gives nothing."""
    raise ToolError("ffmpeg ne répond pas")


def project_of(film: Path) -> Project:
    """A disc whose menu has three buttons: two show the video at an instant, one shows nothing."""
    project = Project.new("Vignettes")
    title = Title(name="Film", source_path=film, media=probe_media(film))
    project.add_title(title)
    play = Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)
    places = {FIRST: (100, 200), SECOND: (560, 200), PLAIN: (1020, 200)}
    for button_id, (left, top) in places.items():
        button = Button(
            id=button_id, label=LABELS[button_id], rect=Rect(left, top, 400, 300), actions=[play]
        )
        if button_id in INSTANTS:
            button.thumbnail_title_id, button.thumbnail_time_ms = title.id, INSTANTS[button_id]
        project.menus[0].elements.append(button)
    return project


def first_picture(disc: Path, plan: DiscPlan) -> tuple[int, int, bytes]:
    """The first picture of the clip of the first menu, decoded by ffmpeg: its size and its RGBA."""
    assert FFMPEG is not None
    number = plan.menu_title_number(plan.menus[0].number)
    clip = disc / "BDMV" / "STREAM" / f"{number:05d}.m2ts"
    done = subprocess.run(
        [
            FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-i", str(clip), "-frames:v", "1",
            "-f", "rawvideo", "-pix_fmt", "rgba", "-",
        ],
        capture_output=True, timeout=120, check=True,
    )  # fmt: skip
    width, height = plan.frame_size
    assert len(done.stdout) == 4 * width * height
    return width, height, done.stdout


def distance(picture: tuple[int, int, bytes], frame: Frame, at: tuple[int, int]) -> float:
    """The mean difference of a channel (red, green, blue) between ``frame`` and the part of
    ``picture`` that it would cover with its corner at ``at``."""
    width, _, rgba = picture
    total = 0
    for row in range(frame.height):
        start = 4 * ((at[1] + row) * width + at[0])
        seen = rgba[start : start + 4 * frame.width]
        wanted = frame.rgba[4 * row * frame.width : 4 * (row + 1) * frame.width]
        for channel in range(3):
            total += sum(
                abs(a - b) for a, b in zip(seen[channel::4], wanted[channel::4], strict=True)
            )
    return total / (3 * frame.width * frame.height)


def corner(project: Project, button_id: str) -> tuple[int, int]:
    """Where the box of a button begins on the menu."""
    button = project.menus[0].get_button(button_id)
    assert isinstance(button, Button)
    layout = layout_of(button)
    assert layout is not None and layout.box is not None
    return button.rect.x + layout.box[0], button.rect.y + layout.box[1]


def make_film(path: Path) -> None:
    """Six seconds of the test pattern whose colors turn with the time (60 degrees of hue a second):
    the pictures of two instants are far apart, as those of two scenes of a film are."""
    assert FFMPEG is not None
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24000/1001:duration=6,hue=h=t*60",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=6",
            "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "ultrafast",
            "-c:a", "aac", str(path),
        ],
        check=True, timeout=120,
    )  # fmt: skip


@pytest.fixture(scope="module")
def film(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("film") / "film.mkv"
    make_film(path)
    return path


@pytest.fixture(scope="module")
def project(film: Path, qapp: QApplication) -> Project:
    return project_of(film)


@pytest.fixture(scope="module")
def batch(project: Project) -> ThumbnailBatch:
    """The pictures of the two buttons, got by the real ffmpeg."""
    got = extract_thumbnails(project)
    assert got.extracted == 2 and got.kept == 0 and got.warnings == ()
    return got


@pytest.fixture(scope="module")
def burned(
    tmp_path_factory: pytest.TempPathFactory, project: Project, batch: ThumbnailBatch
) -> Built:
    """The disc whose menu burns those pictures."""
    patch = pytest.MonkeyPatch()
    patch.setattr(
        test_disc_pipeline, "render_menu_assets", with_frames(menu_raster.render_menu_assets, batch)
    )
    try:
        return build_disc(tmp_path_factory.mktemp("burned"), project)
    finally:
        patch.undo()


@pytest.fixture(scope="module")
def plain(tmp_path_factory: pytest.TempPathFactory, project: Project, burned: Built) -> Built:
    """The same project compiled without pictures: its buttons show the play sign."""
    return build_disc(tmp_path_factory.mktemp("plain"), project)


class TestTheMenuShowsTheVideo:
    def test_the_first_picture_of_the_menu_has_each_frame_in_the_box_of_its_button(
        self, burned: Built, batch: ThumbnailBatch
    ) -> None:
        picture = first_picture(burned.disc, burned.plan)
        menu = burned.project.menus[0].id
        for button_id in INSTANTS:
            frame = batch.frames[(menu, button_id)]
            at = corner(burned.project, button_id)
            assert distance(picture, frame, at) <= CLOSE, button_id

    def test_each_box_shows_its_own_instant_and_not_the_other(
        self, burned: Built, batch: ThumbnailBatch
    ) -> None:
        picture = first_picture(burned.disc, burned.plan)
        menu = burned.project.menus[0].id
        mine, other = batch.frames[(menu, FIRST)], batch.frames[(menu, SECOND)]
        assert mine.rgba != other.rgba  # two instants, two pictures
        at = corner(burned.project, FIRST)
        assert distance(picture, other, at) > 2 * distance(picture, mine, at)

    def test_the_button_that_shows_nothing_has_no_picture_in_its_place(
        self, burned: Built, batch: ThumbnailBatch
    ) -> None:
        picture = first_picture(burned.disc, burned.plan)
        menu = burned.project.menus[0].id
        frame = batch.frames[(menu, FIRST)]  # any picture, of the size of a box
        assert distance(picture, frame, (1020 + 8, 200 + 8)) > 2 * CLOSE

    def test_the_judges_accept_the_disc_and_its_image(self, burned: Built) -> None:
        assert len(judge(burned.plan, burned.disc, burned.iso.path)) >= 40


class TestTheButtonsLeaveTheHole:
    def test_the_pictures_of_the_streams_are_transparent_where_the_frame_is(
        self, burned: Built
    ) -> None:
        segments = stream(burned.disc, burned.plan, 0)
        page = bdparse.summarize_ig(segments)["ics"]["pages"][0]
        shown = ig_pictures.pictures(segments, page["palette_id"])
        written = [button for group in page["bogs"] for button in group["buttons"]]
        buttons = [e for e in burned.project.menus[0].elements if isinstance(e, Button)]
        assert [button.id for button in buttons] == [FIRST, SECOND, PLAIN]
        for button, ids in zip(buttons, written, strict=True):
            layout = layout_of(button)
            for state in ButtonState:
                picture = shown[ids[state.value]["start"]]
                assert any(picture.rgba[3::4]), (button.id, state)  # not blank: its look is there
                if button.id == PLAIN:
                    assert layout is None  # drawn all over, as always
                    continue
                assert layout is not None and layout.box is not None
                left, top, right, bottom = layout.box
                radius = button.style.corner_radius
                for y in range(top, bottom):
                    for x in range(left, right):
                        if picture.rgba[4 * (y * picture.width + x) + 3]:
                            # only the rounded corner of the border, which is drawn over the frame
                            assert min(x - left, right - 1 - x) < radius, (button.id, state, x, y)
                            assert min(y - top, bottom - 1 - y) < radius, (button.id, state, x, y)
                transparent = sum(
                    not picture.rgba[4 * (y * picture.width + x) + 3]
                    for y in range(top, bottom)
                    for x in range(left, right)
                )
                assert transparent >= 0.999 * (right - left) * (bottom - top), (button.id, state)


class TestWhenNothingIsGot:
    def test_a_batch_without_pictures_gives_the_disc_of_before_byte_for_byte(
        self,
        tmp_path_factory: pytest.TempPathFactory,
        project: Project,
        plain: Built,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Every picture failed: the compilation is the one of a project whose buttons show the
        sign of play, as it was before the pictures could be got."""
        empty = extract_thumbnails(project, extract=failing)
        assert empty.frames == {} and empty.kept == 2 and len(empty.warnings) == 2
        monkeypatch.setattr(
            test_disc_pipeline,
            "render_menu_assets",
            with_frames(menu_raster.render_menu_assets, empty),
        )
        after = build_disc(tmp_path_factory.mktemp("after"), project)
        assert files(after.disc) == files(plain.disc)
        assert after.plan == plain.plan

    def test_the_pictures_are_in_the_images_of_the_menus_and_not_in_the_plan(
        self, burned: Built, plain: Built
    ) -> None:
        assert burned.plan == plain.plan  # the plan only names the images
        assert files(burned.disc) != files(plain.disc)  # and the disc holds the pictures


class TestWithoutQt:
    def test_the_modules_of_the_pictures_import_without_qt(self) -> None:
        done = subprocess.run(
            [sys.executable, "-c", IMPORT],
            capture_output=True, text=True, timeout=120, check=False,
            env={**os.environ, "PYTHONPATH": str(ANDROID_PYTHON)},
        )  # fmt: skip
        assert done.returncode == 0, done.stderr

    def test_the_disc_of_the_phone_shows_the_pictures_as_the_desktop_does(
        self, project: Project, tmp_path: Path
    ) -> None:
        save_project(project, tmp_path / "project.bdstyler")
        done = subprocess.run(
            [sys.executable, "-c", COMPILE],
            capture_output=True, text=True, timeout=600, check=False, cwd=tmp_path,
            env={**os.environ, "PYTHONPATH": str(ANDROID_PYTHON)},
        )  # fmt: skip
        assert done.returncode == 0, done.stderr
        plan = plan_from_json((tmp_path / "plan.json").read_text(encoding="utf-8"))
        disc = tmp_path / "DISC"
        checks = semantics.check_disc(expectations_from_plan(plan), bdparse.read_disc(disc))
        assert semantics.failures(checks) == []
        picture = first_picture(disc, plan)
        for name in INSTANTS:
            width, height = map(int, (tmp_path / f"{name}.size").read_text().split())
            frame = Frame(width, height, (tmp_path / f"{name}.rgba").read_bytes())
            assert distance(picture, frame, corner(project, name)) <= CLOSE, name


class TestWhatIsSaid:
    def test_a_picture_beyond_the_end_is_announced_once_by_the_check_and_not_again(
        self, tmp_path: Path, film: Path, qapp: QApplication
    ) -> None:
        project = project_of(film)
        first = project.menus[0].get_button(FIRST)
        assert isinstance(first, Button)
        first.thumbnail_time_ms = 600_000  # ten minutes in a film of six seconds
        batch = extract_thumbnails(project)
        assert batch.extracted == 2  # the last picture is got: the button is not left blank
        assert [w for w in batch.warnings if "dernière image" in w] == []  # the check says it
        job = prepare(
            project,
            CompileSettings(tmp_path / "disc", None, draft=True),
            render_assets=with_frames(menu_raster.render_menu_assets, batch),
            writer=BdmvkitWriter(),
        )
        job.discard()  # nothing is written here: the images of the menus are not kept
        (beyond,) = [w for w in job.warnings if "la dernière image sera gravée" in w]
        assert "« Début »" in beyond and "est à la fin du titre « Film » ou après" in beyond
        assert job.warnings.count(EXPERIMENTAL) == 1
        assert thumbnail_warnings(project)[-1] == EXPERIMENTAL


def files(disc: Path) -> dict[str, str]:
    """Every file of a disc folder and the hash of its bytes."""
    return {
        str(path.relative_to(disc)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(disc.rglob("*"))
        if path.is_file()
    }
