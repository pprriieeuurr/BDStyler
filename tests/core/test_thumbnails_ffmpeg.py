"""The pictures of the videos that buttons show, with the real ffmpeg (issue 1, since 2.1.0): the
picture is the size of the box of its button, it is the picture of the instant asked, and a tool
that is missing or a file that cannot be read leave the play sign without ever raising.

The clips are those of ``numbered_clip``: the number of each picture is written in its top rows.
The test without ffmpeg runs everywhere (it empties the PATH); the others skip where it is missing.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from bdstyler.core.thumbnail_area import layout_of
from bdstyler.core.thumbnails import ThumbnailBatch, extract_thumbnails
from bdstyler.encoders.ffmpeg import Frame
from bdstyler.models import (
    Button,
    FrameRate,
    MediaInfo,
    Project,
    Rect,
    Title,
    VideoStreamInfo,
)

from .thumbnails_support import EXTRAS, PLAY, SCENES, show

#: A button whose box is 160 x 90, the 16:9 of the clips: the picture is scaled by 2.5, not cropped.
BUTTON = Rect(160, 400, 176, 153)
BOX = (160, 90)


def analysed(path: Path, rate: int = 25, seconds: int = 6) -> Title:
    """A title whose video is the clip at ``path``, as ffprobe would have told it."""
    video = VideoStreamInfo(
        codec="h264",
        width=64,
        height=36,
        frame_rate=FrameRate(rate, 1),
        duration_ms=seconds * 1000,
    )
    media = MediaInfo(path=path, duration_ms=seconds * 1000, video=video)
    return Title(name="Clip", source_path=path, media=media)


def number_of(frame: Frame, references: list[bytes]) -> int:
    """The number of the picture that ``frame`` is: the one of the whole decode that it looks most
    like, in the 12 top rows where the number is written (the encoder blurs the pictures a little,
    and the scaling to the box is not the one of the reference, so the bytes are not equal).
    """
    top = 4 * BOX[0] * 12
    seen = frame.rgba[:top]
    distances = [
        sum(abs(a - b) for a, b in zip(seen, each[:top], strict=True)) for each in references
    ]
    best = min(range(len(distances)), key=distances.__getitem__)
    assert sorted(distances)[1] > 4 * distances[best]  # and no other picture looks like it
    return best


@pytest.fixture
def project(sample_project: Project) -> Project:
    """The sample project, whose three buttons of the first menu have the size of ``BUTTON``."""
    for button_id in (PLAY, SCENES, EXTRAS):
        button = sample_project.menus[0].get_button(button_id)
        assert isinstance(button, Button)
        button.rect = BUTTON
    return sample_project


@pytest.mark.usefixtures("real_tools")
class TestTheRealTool:
    def test_each_button_gets_its_instant_at_the_size_of_its_box(
        self,
        project: Project,
        numbered_clip: Callable[..., Path],
        reference_frames: Callable[[Path, int], list[bytes]],
    ) -> None:
        film = project.titles[0]
        clip = numbered_clip("mkv", fps=25)
        film.source_path, film.media = clip, analysed(clip).media
        play = show(project, PLAY, film, 2_000)  # the 50th picture at 25 a second
        scenes = show(project, SCENES, film, 3_000)  # the 75th
        layout = layout_of(play)
        assert layout is not None and layout.size == BOX
        batch = extract_thumbnails(project)
        assert batch.warnings == () and batch.kept == 0
        menu = project.menus[0].id
        first, second = batch.frames[(menu, PLAY)], batch.frames[(menu, SCENES)]
        assert (first.width, first.height) == (second.width, second.height) == BOX
        assert len(first.rgba) == 4 * BOX[0] * BOX[1] and first.rgba != second.rgba
        references = reference_frames(clip, BOX[0])
        assert (number_of(first, references), number_of(second, references)) == (50, 75)
        assert scenes.thumbnail_time_ms == 3_000

    def test_the_buttons_that_show_the_same_picture_share_it(
        self,
        project: Project,
        numbered_clip: Callable[..., Path],
        reference_frames: Callable[[Path, int], list[bytes]],
    ) -> None:
        film = project.titles[0]
        clip = numbered_clip("mkv", fps=25)
        film.source_path, film.media = clip, analysed(clip).media
        show(project, PLAY, film, 2_000)
        show(project, SCENES, film, 2_000)
        batch = extract_thumbnails(project)
        first, second = batch.frames.values()
        assert batch.extracted == 2 and first is second
        assert number_of(first, reference_frames(clip, BOX[0])) == 50

    def test_a_file_that_cannot_be_decoded_leaves_the_sign_and_says_why(
        self, project: Project, tmp_path: Path
    ) -> None:
        broken = tmp_path / "broken.mkv"
        broken.write_bytes(b"this is not a video")
        film = project.titles[0]
        film.source_path, film.media = broken, analysed(broken).media
        show(project, PLAY, film, 2_000)
        batch = extract_thumbnails(project)  # never raises
        assert batch.extracted == 0 and batch.kept == 1
        (warning,) = batch.warnings
        assert warning.startswith("La vignette de « Lire le film » ne peut pas être extraite : ")
        assert warning.endswith(" ; le signe de lecture sera gravé à sa place.")
        assert "ffmpeg" in warning


class TestWithoutTheTool:
    def test_the_default_extractor_is_the_real_one(self) -> None:
        defaults = extract_thumbnails.__kwdefaults__
        assert defaults is not None and defaults["extract"].__name__ == "extract_for_preview"

    def test_the_buttons_keep_their_sign_and_nothing_is_raised(
        self, project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        clip = tmp_path / "clip.mkv"
        clip.write_bytes(b"video")
        film = project.titles[0]
        film.source_path, film.media = clip, analysed(clip).media
        show(project, PLAY, film, 2_000)
        show(project, SCENES, film, 3_000)
        show(project, EXTRAS, film, 4_000)
        empty = tmp_path / "empty"
        empty.mkdir()
        monkeypatch.setenv("PATH", str(empty))  # a machine where ffmpeg cannot be found
        batch = extract_thumbnails(project)
        assert batch == ThumbnailBatch(
            frames={}, kept=3, warnings=(batch.warnings[0],)
        )  # one sentence for the three
        assert batch.warnings[0].startswith("Les vignettes ne peuvent pas être extraites : ")
        assert "ffmpeg" in batch.warnings[0]
        assert batch.warnings[0].endswith(" ; le signe de lecture sera gravé à leur place.")
