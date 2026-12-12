"""A copied video next to the sound of its movie, on a disc written for real (EXPERIMENTAL, never
tried on a player): the video of a 1080i movie is copied while the disc brings the sound that it
encodes to the loudness of the disc and keeps another as the source has it.

The video and the sound of a clip are two jobs of one ffmpeg run; each has its own judge. The
pictures are those of the source (the md5 of each decoded picture), the sound that was kept is the
source's very packets, the one that was encoded is read by a meter that shares no code with the
writer (``loudness_support.meter``).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.bdmv.copy_rules import COPY_RULES, describe
from bdstyler.core.tracks import with_audio_mode
from bdstyler.models import FPS_25, AudioMode, Project, TrackSelection

from .audio_keep_support import ffmpeg_with
from .copy_support import framemd5, has_libx264, source_of, with_sound, write_copy
from .loudness_support import TARGET, Clip, Track, at_the_level, level, make_movie
from .test_disc_pipeline import audio_streams, frames

pytest.importorskip("bdmvkit")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]

#: The first sound of the movie, an AC-3 (stream 1 of the file; the second, an AAC, is stream 2),
#: is kept as it is; the other is encoded.
KEPT = 1


def keep_the_first_and_set_the_loudness(project: Project) -> None:
    project.disc.normalize_loudness = True
    (title,) = project.titles
    assert title.media is not None
    tracks = [TrackSelection(stream_index=a.index, language=a.language) for a in title.media.audio]
    title.audio_tracks = with_audio_mode(tracks, KEPT, AudioMode.KEEP)


def test_a_copied_1080i_video_with_a_sound_that_is_kept_and_one_at_the_loudness_of_the_disc(
    tmp_path: Path,
) -> None:
    ffmpeg_with("ebur128", kind="filter")
    rule = COPY_RULES[2]  # 1080i at 25
    movie = make_movie(
        tmp_path / "sound.mkv",
        [Track(-30.0, bit_rate="384k"), Track(-16.0, codec="aac", bit_rate="128k")],
        seconds=4,
    )
    source = with_sound(source_of(rule, tmp_path / "video.mkv"), movie, tmp_path / "film.mkv")
    written = write_copy(tmp_path, source, FPS_25, configure=keep_the_first_and_set_the_loudness)
    clip = written.clip(1)

    # the video: copied, as announced
    (title,) = written.plan.titles
    assert title.copy_video and not written.encoded()
    (note,) = written.notes("title.video_copied")
    assert f"({describe(rule)})" in note
    assert not any("refusée" in warning for warning in written.result.warnings)
    assert framemd5(clip) == framemd5(source)

    # the sound that is kept: the packets of the source, at the level of the source
    assert [(a.codec, a.copy) for a in title.audio] == [("ac3", True), ("ac3", False)]
    kept = frames(clip, "0:#0x1100")
    assert len(kept) > 100  # 4 s of 32 ms frames
    assert kept == frames(source, "0:a:0")[: len(kept)]
    assert abs(Clip(clip).level(0).integrated - level(source, "0:a:0")) <= 0.5

    # the sound that is encoded: AC-3, at the loudness of the disc
    assert audio_streams(clip)["0x1101"]["codec_name"] == "ac3"
    assert at_the_level(Clip(clip).level(1)), (Clip(clip).level(1), TARGET)
    assert abs(level(source, "0:a:1") - TARGET) > 5  # it was far from it
