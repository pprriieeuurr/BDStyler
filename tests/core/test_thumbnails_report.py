"""What the pictures of the buttons say and give: an instant past the end of the video (said once,
by the project or by the batch), the line of the log, and how the renderer of the menus is handed
the pictures (issue 1, since 2.2.0). ffmpeg is a fake camera: see ``thumbnails_support``."""

from __future__ import annotations

import dataclasses
import functools
import re
from collections.abc import Callable
from pathlib import Path

import pytest

from bdstyler import i18n
from bdstyler.core.chapters import format_timecode
from bdstyler.core.frames import frame_source, last_frame_ms
from bdstyler.core.thumbnails import (
    ThumbnailBatch,
    extract_thumbnails,
    wanted_thumbnails,
    with_frames,
)
from bdstyler.encoders.ffmpeg import Frame
from bdstyler.models import Project, Title, validate_project

from .thumbnails_support import (
    PLAY,
    SCENES,
    Camera,
    show,
)


# --------------------------------------------------------------------------- #
class TestPastTheEnd:
    """The instant is compared with the end of the video BEFORE it is snapped to a picture: the
    last picture is before the end, and an instant between the two is not past it."""

    @pytest.fixture
    def film(self, sample_project: Project, video: Callable[..., Title]) -> Title:
        """A file of 60 s whose video stream ends at 50 s (last picture: 49 924 ms)."""
        return video(0, 60_000, duration_ms=50_000)

    def say(self, project: Project) -> list[str]:
        """What the project and the batch say of its thumbnails, in a real compilation."""
        camera = Camera()
        batch = extract_thumbnails(project, extract=camera)
        found = [
            issue.message for issue in validate_project(project) if "vignette" in issue.message
        ]
        return [*found, *batch.warnings]

    def test_an_instant_before_the_end_says_nothing(
        self, sample_project: Project, film: Title
    ) -> None:
        show(sample_project, PLAY, film, 40_000)
        assert self.say(sample_project) == []

    def test_an_instant_between_the_last_picture_and_the_end_is_not_past_the_end(
        self, sample_project: Project, film: Title
    ) -> None:
        show(sample_project, PLAY, film, 49_950)  # after the last picture (49 924), before 50 s
        assert self.say(sample_project) == []
        (request,) = wanted_thumbnails(sample_project)
        assert request.key.time_ms == 49_924 and not request.past_the_end

    def test_an_instant_at_the_end_of_the_stream_is_past_it(
        self, sample_project: Project, film: Title
    ) -> None:
        show(sample_project, PLAY, film, 50_000)  # the stream lasts 50 s: no picture starts there
        (said,) = self.say(sample_project)
        assert said.startswith("La vignette de « Lire le film » est prise à 00:00:50.000")
        (request,) = wanted_thumbnails(sample_project)
        assert request.past_the_end and request.unannounced and request.key.time_ms == 49_924

    def test_an_instant_past_the_end_of_the_stream_but_before_the_end_of_the_file_is_said_once(
        self, sample_project: Project, film: Title
    ) -> None:
        show(sample_project, PLAY, film, 55_000)
        (said,) = self.say(sample_project)
        assert said == (
            "La vignette de « Lire le film » est prise à 00:00:55.000, après la dernière image "
            "de la vidéo (00:00:49.924) : la dernière image sera gravée."
        )
        (request,) = wanted_thumbnails(sample_project)
        assert request.key.time_ms == 49_924 == last_frame_ms(frame_source(film))  # type: ignore[arg-type]
        assert format_timecode(55_000) in said

    @pytest.mark.parametrize("time_ms", [60_000, 61_000, 3_600_000])
    def test_an_instant_past_the_end_of_the_file_is_said_once_by_the_project_not_the_batch(
        self, sample_project: Project, film: Title, time_ms: int
    ) -> None:
        show(sample_project, PLAY, film, time_ms)
        (said,) = self.say(sample_project)
        assert said.startswith("Le moment de la vignette de « Lire le film » est à la fin du titre")
        (request,) = wanted_thumbnails(sample_project)
        assert request.past_the_end and request.announced and not request.unannounced

    def test_the_last_picture_is_what_is_extracted_either_way(
        self, sample_project: Project, film: Title, camera: Camera
    ) -> None:
        show(sample_project, PLAY, film, 55_000)
        show(sample_project, SCENES, film, 61_000)
        extract_thumbnails(sample_project, extract=camera)
        assert camera.times == [49_924]  # one picture, for both


# --------------------------------------------------------------------------- #
class TestTheLogLine:
    @pytest.mark.parametrize(
        ("extracted", "kept", "line"),
        [
            (1, 0, "Vignettes vidéo : 1 extraite."),
            (3, 0, "Vignettes vidéo : 3 extraites."),
            (0, 1, "Vignettes vidéo : 1 gardée avec le signe de lecture."),
            (0, 2, "Vignettes vidéo : 2 gardées avec le signe de lecture."),
            (1, 1, "Vignettes vidéo : 1 extraite, 1 gardée avec le signe de lecture."),
            (2, 3, "Vignettes vidéo : 2 extraites, 3 gardées avec le signe de lecture."),
            (0, 0, "Vignettes vidéo : aucune."),
        ],
    )
    def test_it_counts_the_pictures_and_the_signs_that_stay(
        self, extracted: int, kept: int, line: str
    ) -> None:
        frames = {("menu", f"b{n}"): Frame(2, 1, bytes(8)) for n in range(extracted)}
        batch = ThumbnailBatch(frames=frames, kept=kept)
        assert batch.extracted == extracted
        assert batch.log_line() == line

    @pytest.mark.parametrize("code", ["en", "de", "es", "it", "pl"])
    def test_it_is_translated(self, code: str, language: None) -> None:
        batch = ThumbnailBatch(frames={("m", "a"): Frame(2, 1, bytes(8))}, kept=2)
        french = batch.log_line()
        i18n.install(code)
        line = batch.log_line()
        assert line != french and not re.search(r"vignette|gardée|extraite", line.lower())
        assert "1" in line and "2" in line and "{" not in line

    @pytest.mark.parametrize(
        ("code", "one", "many"),
        [
            ("es", "1 extraída, 1 conservada", "2 extraídas, 2 conservadas"),
            ("it", "1 estratta, 1 mantenuta", "2 estratte, 2 mantenute"),
            ("pl", "1 wyodrębniona, 1 pozostawiona", "2 wyodrębnione, 2 pozostawione"),
        ],
    )
    def test_the_words_agree_with_the_numbers(
        self, code: str, one: str, many: str, language: None
    ) -> None:
        i18n.install(code)
        single = ThumbnailBatch(frames={("m", "a"): Frame(2, 1, bytes(8))}, kept=1)
        pair = ThumbnailBatch(
            frames={("m", "a"): Frame(2, 1, bytes(8)), ("m", "b"): Frame(2, 1, bytes(8))}, kept=2
        )
        assert one in single.log_line() and many in pair.log_line()

    def test_a_batch_is_a_value(self) -> None:
        batch = ThumbnailBatch()
        with pytest.raises(dataclasses.FrozenInstanceError):
            batch.kept = 1  # type: ignore[misc]
        assert batch == ThumbnailBatch() and batch.extracted == 0 and batch.warnings == ()


# --------------------------------------------------------------------------- #
class TestHandedToTheRenderer:
    def test_without_a_picture_the_renderer_is_given_as_it_is(self) -> None:
        def render(project: Project, plan: object, directory: Path) -> object:
            return None

        assert with_frames(render, ThumbnailBatch()) is render
        assert with_frames(render, ThumbnailBatch(kept=3, warnings=("a",))) is render

    def test_with_pictures_the_renderer_gets_them_by_name_and_keeps_its_three_arguments(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        asked: list[tuple[tuple[object, ...], dict[str, object]]] = []

        def render(*args: object, **kwargs: object) -> object:
            asked.append((args, kwargs))
            return "assets"

        picture = Frame(2, 1, bytes(8))
        batch = ThumbnailBatch(frames={("menu", "button"): picture})
        handed = with_frames(render, batch)
        assert isinstance(handed, functools.partial)
        assert handed(sample_project, "plan", tmp_path) == "assets"
        assert asked == [((sample_project, "plan", tmp_path), {"frames": batch.frames})]
        assert asked[0][1]["frames"] is batch.frames  # not a copy: the pictures are held once

    def test_a_renderer_that_takes_three_arguments_is_not_given_a_fourth(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        seen: list[int] = []

        def render(project: Project, plan: object, directory: Path) -> object:
            seen.append(3)
            return None

        with_frames(render, ThumbnailBatch(kept=1))(sample_project, "plan", tmp_path)  # type: ignore[arg-type]
        assert seen == [3]
