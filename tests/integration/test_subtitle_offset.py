"""The time offset of the subtitle tracks end to end with the real tools (since 1.5.0): a short disc
whose three kinds of track that BDStyler produces from a source are shifted, compiled, and their
``.sup`` streams read back.

The test movie (1920x1080, 8 s, a flat dark picture) carries a SubRip text track (English) and a PGS
track (French, made by ``write_pgs`` and muxed in); a French SRT file is added to it, as track 1.
The disc is compiled three times through ``core.pipeline`` (draft):

* **with no offset**: the reference;
* **with an offset on each track**: +1500 ms on the file, -800 ms on the text track of the video,
  and +1000 ms on the copied PGS track. Taken out of the finished clip by ffmpeg and read by
  ``bdmvkit.pgs.decode``, which shares no code with the writer, each stream shows the same pictures
  as the reference, each at its reference time moved by exactly the offset (to a tick), and
  **ffmpeg's decoder** shows each cue where it was moved to and nothing at the time it had;
* **with offsets that take screens out of the video**: the report says how many, for each track.

That a track with no offset is what it has always been, byte for byte, is proved by
``work/wp1-09/identity.py`` (the same streams on ``git archive`` of the commit before this release
and on the tree, both renderers, 1080 and 720, and the copy of a PGS track), which this repository
does not keep. Nothing here says what a player does with a shifted track: none was tried.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.models import SubtitleTrack

from .subtitle_disc_support import compile_title, make_film, streams_of
from .subtitle_support import FFMPEG, FFPROBE, changed

kit = pytest.importorskip("bdmvkit.pgs")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not (FFMPEG and FFPROBE), reason="ffmpeg and ffprobe required"),
]

#: The cues of the two text tracks (the file is track 1, the text track of the video is track 2).
FILE_SRT = (
    "1\n00:00:01,000 --> 00:00:02,500\nPiste du fichier\n\n"
    "2\n00:00:05,000 --> 00:00:06,500\nDeuxième réplique\n"
)
EMBEDDED_SRT = (
    "1\n00:00:01,000 --> 00:00:02,500\nPiste intégrée\n\n"
    "2\n00:00:05,000 --> 00:00:06,500\nSeconde ligne\n"
)
#: One tick of the clock of the stream.
TICK = 1 / 90_000


@dataclass
class Disc:
    """A disc compiled for the test: its clip, its warnings and the stream of each track."""

    clip: Path
    warnings: tuple[str, ...]
    streams: dict[int, bytes]

    def screens(self, track: int) -> list[tuple[float, float]]:
        """(start, end) of each picture of the track that the stream shows."""
        found = list(kit.decode(self.streams[track]))
        out = []
        for k, (pts, pictures, _) in enumerate(found):
            if pictures:
                out.append((pts / 90_000, found[k + 1][0] / 90_000 if k + 1 < len(found) else -1))
        return out

    def pictures(self, track: int) -> list[list[tuple[int, int, int, int, bytes]]]:
        return [pictures for _, pictures, _ in kit.decode(self.streams[track]) if pictures]


@pytest.fixture(scope="module")
def film(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("offset")
    srt = root / "film.fr.srt"
    srt.write_text(FILE_SRT, encoding="utf-8")
    return {"root": root, "film": make_film(root, EMBEDDED_SRT), "srt": srt}


def compile_disc(
    film: dict[str, Path], name: str, qapp: QApplication, offsets: tuple[int, int, int]
) -> Disc:
    """The disc of the project, its three tracks (the file, the text track of the video, the copied
    PGS track) shifted by ``offsets`` milliseconds."""

    def shift(tracks: list[SubtitleTrack]) -> None:
        assert [track.is_file for track in tracks] == [True, False, False]
        for track, offset in zip(tracks, offsets, strict=True):
            track.offset_ms = offset

    _, report, clip = compile_title(
        film["film"], film["root"], name, files=(film["srt"],), tweak=shift
    )
    return Disc(clip, report.warnings, streams_of(clip, film["root"], name, (1, 2, 3)))


@pytest.fixture(scope="module")
def plain(film: dict[str, Path], qapp: QApplication) -> Disc:
    return compile_disc(film, "plain", qapp, (0, 0, 0))


@pytest.fixture(scope="module")
def shifted(film: dict[str, Path], qapp: QApplication) -> Disc:
    return compile_disc(film, "shifted", qapp, (1500, -800, 1000))


@pytest.fixture(scope="module")
def far(film: dict[str, Path], qapp: QApplication) -> Disc:
    return compile_disc(film, "far", qapp, (9000, -3000, -3000))


def moved(plain: Disc, shifted: Disc, track: int, offset_ms: int) -> None:
    """The track shows the same pictures at the times of the reference moved by ``offset_ms``."""
    before, after = plain.screens(track), shifted.screens(track)
    assert len(before) == len(after) > 0
    for (start, end), (new_start, new_end) in zip(before, after, strict=True):
        assert new_start == pytest.approx(start + offset_ms / 1000, abs=2 * TICK), track
        assert new_end == pytest.approx(end + offset_ms / 1000, abs=2 * TICK), track
    assert shifted.pictures(track) == plain.pictures(track), track  # not a pixel of them changed


class TestEachKindOfTrackIsMoved:
    def test_the_file_is_delayed(self, plain: Disc, shifted: Disc) -> None:
        moved(plain, shifted, 1, 1500)
        assert [round(start, 3) for start, _ in shifted.screens(1)] == [2.5, 6.5]

    def test_the_text_track_of_the_video_is_advanced_and_may_start_at_the_start(
        self, plain: Disc, shifted: Disc
    ) -> None:
        assert [round(start, 3) for start, _ in plain.screens(2)] == [1.0, 5.0]
        assert [round(start, 3) for start, _ in shifted.screens(2)] == [0.2, 4.2]
        moved(plain, shifted, 2, -800)

    def test_the_copied_track_is_delayed(self, plain: Disc, shifted: Disc) -> None:
        assert [round(start, 3) for start, _ in plain.screens(3)] == [1.0, 4.0, 6.0]
        moved(plain, shifted, 3, 1000)
        assert [round(start, 3) for start, _ in shifted.screens(3)] == [2.0, 5.0, 7.0]

    def test_a_track_is_not_moved_by_the_offset_of_another(
        self, plain: Disc, shifted: Disc
    ) -> None:
        """Three tracks, three offsets: each stream follows its own."""
        starts = {t: [round(s, 3) for s, _ in shifted.screens(t)] for t in (1, 2, 3)}
        assert starts == {1: [2.5, 6.5], 2: [0.2, 4.2], 3: [2.0, 5.0, 7.0]}

    def test_the_streams_of_a_disc_without_an_offset_are_those_of_the_reference_twice(
        self, film: dict[str, Path], qapp: QApplication, plain: Disc
    ) -> None:
        """The compilation is deterministic: the reference compiled again is the same streams, so
        that a difference above is the offset and nothing else."""
        again = compile_disc(film, "plain-again", qapp, (0, 0, 0))
        assert again.streams == plain.streams


class TestFfmpegShowsTheCuesWhereTheyWereMoved:
    """ffmpeg's decoder lays each track over the picture: something changes where the cue is, and
    nothing where it was. Times are chosen inside the cue and well outside the ones it left."""

    def test_the_file(self, shifted: Disc) -> None:
        assert changed(shifted.clip, 3.0, 1) > 0  # 2.5-4.0
        assert changed(shifted.clip, 1.75, 1) == 0  # where the cue was: 1.0-2.5
        assert changed(shifted.clip, 7.0, 1) > 0  # 6.5-8.0
        assert changed(shifted.clip, 5.5, 1) == 0

    def test_the_text_track_of_the_video(self, shifted: Disc) -> None:
        assert changed(shifted.clip, 1.0, 2) > 0  # 0.2-1.7
        assert changed(shifted.clip, 2.0, 2) == 0  # where the cue was: 1.0-2.5
        assert changed(shifted.clip, 5.0, 2) > 0  # 4.2-5.7
        assert changed(shifted.clip, 6.0, 2) == 0

    def test_the_copied_track(self, shifted: Disc) -> None:
        assert changed(shifted.clip, 2.5, 3) > 0  # 2.0-3.0
        assert changed(shifted.clip, 1.5, 3) == 0  # where the screen was: 1.0-2.0
        assert changed(shifted.clip, 4.5, 3) == 0  # between the screens
        assert changed(shifted.clip, 5.5, 3) > 0  # 5.0-6.0
        assert changed(shifted.clip, 7.5, 3) > 0  # 7.0-8.0

    def test_the_reference_shows_them_where_the_files_say(self, plain: Disc) -> None:
        assert changed(plain.clip, 1.75, 1) > 0
        assert changed(plain.clip, 2.0, 2) > 0
        assert changed(plain.clip, 1.5, 3) > 0


class TestWhatTheOffsetTakesOutOfTheVideo:
    def test_a_disc_with_no_screen_lost_has_no_word_about_the_offset(
        self, plain: Disc, shifted: Disc
    ) -> None:
        assert not any("décalage" in warning for warning in plain.warnings)
        assert not any("décalage" in warning for warning in shifted.warnings)

    def test_each_track_says_how_many_of_its_screens_were_pushed_out(self, far: Disc) -> None:
        said = [warning for warning in far.warnings if "décalage" in warning]
        assert len(said) == 3
        assert any(
            "piste 1 (fre)" in each and "2 sous-titres repoussés" in each and "+9000 ms" in each
            for each in said
        ), said
        assert any(
            "piste 2 (eng)" in each and "1 sous-titre repoussé" in each and "-3000 ms" in each
            for each in said
        )
        assert any(
            "piste 3 (fre)" in each and "1 écran repoussé" in each and "-3000 ms" in each
            for each in said
        )

    def test_what_stays_is_where_it_was_moved_to(self, far: Disc) -> None:
        assert far.screens(1) == []  # both cues went past the end of the video
        assert [round(start, 3) for start, _ in far.screens(2)] == [2.0]  # 5.0 - 3.0
        assert [round(start, 3) for start, _ in far.screens(3)] == [1.0, 3.0]  # 4.0, 6.0 - 3.0
