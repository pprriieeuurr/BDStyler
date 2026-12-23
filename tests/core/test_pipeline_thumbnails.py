"""What ``assess`` and ``prepare`` say and do about the thumbnails of the buttons (issue 1, since
2.1.0): the sentences come after every other warning, nothing is extracted and no process is run,
and ``prepare`` keeps the three arguments of the renderer of the menus.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from bdstyler.bdmv import DiscPlan
from bdstyler.core import frames as frames_module
from bdstyler.core import pipeline
from bdstyler.core.pipeline import CompileSettings, assess, prepare
from bdstyler.core.thumbnails import (
    extract_thumbnails,
    thumbnail_warnings,
    with_frames,
)
from bdstyler.models import Background, BackgroundKind, Project, Title

from .test_pipeline import FakeIso, FakeWriter, render
from .thumbnails_support import EXPERIMENTAL, PLAY, SCENES, Camera, show

# The sample project cites videos: they must exist to be compiled.
pytestmark = pytest.mark.usefixtures("sample_media")


class TestAssess:
    def test_a_project_that_shows_no_video_has_the_warnings_it_always_had(
        self, sample_project: Project
    ) -> None:
        result = assess(sample_project, writer=FakeWriter())
        assert not [w for w in result.warnings if "ignette" in w]
        assert result.warnings == tuple(
            issue.message for issue in (result.plan.warnings if result.plan else ())
        )

    def test_the_note_on_the_pictures_to_burn_closes_the_list(
        self, sample_project: Project, video: Callable[..., Title]
    ) -> None:
        show(sample_project, PLAY, video())
        result = assess(sample_project, writer=FakeWriter(), iso_backend=FakeIso())
        assert result.warnings[-1] == EXPERIMENTAL
        assert result.warnings.count(EXPERIMENTAL) == 1
        assert result.ready(iso=True)  # a note, not a reason to refuse

    def test_the_sentences_come_after_the_pictures_and_the_font_of_the_menus(
        self,
        sample_project: Project,
        video: Callable[..., Title],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        film, bonus = video(), video(1)
        show(sample_project, PLAY, film)
        show(sample_project, SCENES, bonus)
        bonus.media = None  # the picture of this one cannot be had
        monkeypatch.setattr(pipeline, "_missing_pictures", lambda project, readable: ("IMAGES",))
        monkeypatch.setattr(pipeline, "_missing_font", lambda project, plan, fonts: ("POLICE",))
        result = assess(sample_project, writer=FakeWriter())
        assert result.warnings[-4:] == (
            "IMAGES",
            "POLICE",
            *thumbnail_warnings(sample_project),
        )
        assert len(thumbnail_warnings(sample_project)) == 2  # the one that cannot, then the note
        assert result.warnings[-1] == EXPERIMENTAL

    def test_a_menu_background_that_is_missing_is_said_before_the_thumbnails(
        self, sample_project: Project, video: Callable[..., Title]
    ) -> None:
        show(sample_project, PLAY, video())
        sample_project.menus[0].background = Background(
            kind=BackgroundKind.IMAGE, image_path=Path("absent.png")
        )
        result = assess(sample_project, writer=FakeWriter())
        assert "absent.png" in result.warnings[-2]
        assert result.warnings[-1] == EXPERIMENTAL

    def test_what_is_said_of_a_button_that_cannot_have_its_picture_is_a_warning_not_an_error(
        self, sample_project: Project, video: Callable[..., Title]
    ) -> None:
        film = video()
        show(sample_project, PLAY, film)
        film.media = None
        result = assess(sample_project, writer=FakeWriter())
        assert result.ready(iso=False) and result.errors == ()
        assert "ne peut pas être extraite" in result.warnings[-1]
        assert EXPERIMENTAL not in result.warnings  # nothing will be burned

    def test_nothing_is_extracted_and_no_process_is_run(
        self,
        sample_project: Project,
        video: Callable[..., Title],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def refused(*args: object, **kwargs: object) -> None:
            raise AssertionError("assess extracts nothing")

        monkeypatch.setattr(frames_module, "extract_frame", refused)
        monkeypatch.setattr("subprocess.Popen", refused)
        show(sample_project, PLAY, video())
        assert assess(sample_project, writer=FakeWriter()).warnings[-1] == EXPERIMENTAL


class TestPrepare:
    def test_the_job_carries_the_note_and_the_renderer_is_given_three_arguments(
        self, sample_project: Project, video: Callable[..., Title], tmp_path: Path
    ) -> None:
        show(sample_project, PLAY, video())
        asked: list[tuple[object, ...]] = []

        def renderer(project: Project, plan: DiscPlan, directory: Path) -> object:
            asked.append((project, plan, directory))
            return render(project, plan, directory)

        job = prepare(
            sample_project,
            CompileSettings(disc_dir=tmp_path / "out", iso_path=None),
            render_assets=renderer,
            writer=FakeWriter(),
        )
        try:
            assert job.warnings[-1] == EXPERIMENTAL
            assert len(asked) == 1 and len(asked[0]) == 3
        finally:
            job.discard()

    def test_the_pictures_of_a_batch_reach_the_renderer_by_name(
        self, sample_project: Project, video: Callable[..., Title], tmp_path: Path
    ) -> None:
        show(sample_project, PLAY, video())
        batch = extract_thumbnails(sample_project, extract=Camera())
        assert batch.extracted == 1
        given: list[dict[str, object]] = []

        def renderer(
            project: Project, plan: DiscPlan, directory: Path, *, frames: object = None
        ) -> object:
            given.append({"frames": frames})
            return render(project, plan, directory)

        job = prepare(
            sample_project,
            CompileSettings(disc_dir=tmp_path / "out", iso_path=None),
            render_assets=with_frames(renderer, batch),
            writer=FakeWriter(),
            iso_backend=None,
        )
        job.discard()
        assert given == [{"frames": batch.frames}]
