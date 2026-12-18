"""The forced flag of the subtitle tracks end to end with the real tools (1.5.0, EXPERIMENTAL):
a short disc whose tracks come from a file name, from a video stream and from a copied PGS track,
compiled, and the ``.sup`` of each track read back.

The test movie (1920x1080, 8 s, a flat dark picture) carries a SubRip text track (English) that the
file says is forced, and a PGS track (French, made by ``write_pgs`` with the forced flag and muxed
in, which the disc copies); two French and English SRT files are added to it, ``film.forced.fr.srt``
and ``film.en.srt``. The disc is compiled (draft) through ``core.pipeline``:

* the file whose name says ``forced`` and the text stream that the video says is forced are
  written with the forced flag on **every** object of their stream, read by a reader of the
  compositions that shares nothing with the writer (``tests/bdmv/pgs_flags_support.py``);
* the other file has none;
* the copied PGS track keeps the flags of its own objects, whatever they are;
* **ffmpeg's decoder**, whose option ``forced_subs_only`` shows only what is flagged, shows the
  pictures of the forced tracks and nothing of the other;
* the plan says once that two tracks are forced, naming them, and nothing about the copied one.

That a track that is not forced is what it has always been, byte for byte, is proved by
``work/wp1-09/identity.py`` (the streams on ``git archive`` of the commit before this release and
on the tree), which this repository does not keep. Nothing here says what a player does with a
forced track: none was tried, and whether one is shown while the subtitles are off is not known.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.models import SubtitleTrack

from ..bdmv.pgs_flags_support import FORCED, compositions
from .subtitle_disc_support import compile_title, make_film, streams_of
from .subtitle_support import FFMPEG, FFPROBE

pytest.importorskip("bdmvkit.pgs")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not (FFMPEG and FFPROBE), reason="ffmpeg and ffprobe required"),
]

FORCED_SRT = (
    "1\n00:00:01,000 --> 00:00:02,500\nSous-titre forcé\n\n"
    "2\n00:00:05,000 --> 00:00:06,500\nDeuxième forcé\n"
)
PLAIN_SRT = (
    "1\n00:00:01,000 --> 00:00:02,500\nA full subtitle\n\n"
    "2\n00:00:05,000 --> 00:00:06,500\nAnother one\n"
)
EMBEDDED_SRT = (
    "1\n00:00:01,000 --> 00:00:02,500\nPiste intégrée forcée\n\n"
    "2\n00:00:05,000 --> 00:00:06,500\nSeconde ligne\n"
)


@dataclass
class Disc:
    """A disc compiled for the test: its warnings (by code) and the stream of each track."""

    codes: list[str]
    messages: list[str]
    streams: dict[int, bytes]
    folder: Path

    def flags(self, track: int) -> list[int]:
        return [obj.flags for each in compositions(self.streams[track]) for obj in each.objects]


@pytest.fixture(scope="module")
def film(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("forced")
    forced_file, plain_file = root / "film.forced.fr.srt", root / "film.en.srt"
    forced_file.write_text(FORCED_SRT, encoding="utf-8")
    plain_file.write_text(PLAIN_SRT, encoding="utf-8")
    movie = make_film(root, EMBEDDED_SRT, forced=True)
    return {"root": root, "film": movie, "forced": forced_file, "plain": plain_file}


def compile_disc(
    film: dict[str, Path], name: str, qapp: QApplication, *, edit: bool = False
) -> Disc:
    """The disc of the project: the two files (tracks 1 and 2), then the text track of the video
    (3) and the copied PGS track (4), as the import makes them. ``edit``: the flags are set on the
    tracks by hand instead (the file that is not named forced, and the copied track, asked)."""

    def set_flags(tracks: list[SubtitleTrack]) -> None:
        tracks[1].forced = True
        tracks[3].forced = True

    job, _, clip = compile_title(
        film["film"],
        film["root"],
        name,
        files=(film["forced"], film["plain"]),
        tweak=set_flags if edit else None,
    )
    return Disc(
        [issue.code for issue in job.plan.warnings],
        [issue.message for issue in job.plan.warnings],
        streams_of(clip, film["root"], name, (1, 2, 3, 4)),
        film["root"],
    )


@pytest.fixture(scope="module")
def disc(film: dict[str, Path], qapp: QApplication) -> Disc:
    return compile_disc(film, "forced", qapp)


@pytest.fixture(scope="module")
def asked(film: dict[str, Path], qapp: QApplication) -> Disc:
    return compile_disc(film, "asked", qapp, edit=True)


def shown_only_if_forced(path: Path) -> list[float]:
    """The instants at which ffmpeg's decoder, asked for the forced subtitles only, shows a
    picture that is not blank."""
    assert FFMPEG is not None
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "info", "-copyts", "-forced_subs_only", "1",
        "-i", str(path), "-filter_complex", "[0:s:0]format=rgba,showinfo[s]", "-map", "[s]",
        "-fps_mode", "passthrough", "-f", "null", "-",
    ]  # fmt: skip
    done = subprocess.run(command, capture_output=True, text=True, timeout=120, check=True)
    changes, previous = [], "00000000"
    for time, checksum in re.findall(r"pts_time:(\S+) .*?checksum:([0-9A-F]{8})", done.stderr):
        if checksum not in (previous, "00000000"):
            changes.append(float(time))
        previous = checksum
    return changes


class TestWhatTheNameAndTheVideoSay:
    def test_the_file_named_forced_has_the_flag_on_every_object(self, disc: Disc) -> None:
        assert disc.flags(1) == [FORCED, FORCED]

    def test_the_file_that_is_not_has_none(self, disc: Disc) -> None:
        assert disc.flags(2) == [0, 0]

    def test_the_text_track_that_the_video_says_is_forced_has_it_too(self, disc: Disc) -> None:
        assert disc.flags(3) == [FORCED, FORCED]

    def test_the_copied_track_keeps_the_flags_of_its_own_objects(self, disc: Disc) -> None:
        """Its source was written forced: the copy says what the source said, not what the plan
        does for the others (the import does not set the flag of a PGS stream)."""
        assert disc.flags(4) == [FORCED] * 3

    def test_every_composition_that_shows_something_is_flagged_and_the_others_show_nothing(
        self, disc: Disc
    ) -> None:
        for track in (1, 3):
            for each in compositions(disc.streams[track]):
                assert (len(each.objects) == 0) or all(o.flags == FORCED for o in each.objects)
            assert any(each.objects for each in compositions(disc.streams[track]))


class TestFfmpegsDecoder:
    def test_the_forced_tracks_are_shown_and_the_other_is_not(
        self, disc: Disc, film: dict[str, Path]
    ) -> None:
        shown = {
            track: shown_only_if_forced(film["root"] / f"forced-{track}.sup")
            for track in (1, 2, 3, 4)
        }
        assert shown[1] == pytest.approx([1.0, 5.0], abs=0.001)
        assert shown[2] == []  # not flagged: nothing is shown to a decoder that wants the forced
        assert shown[3] == pytest.approx([1.0, 5.0], abs=0.001)
        assert shown[4] == pytest.approx([1.0, 4.0, 6.0], abs=0.001)


class TestWhatThePlanSays:
    def test_it_names_the_two_tracks_that_are_written_forced_once(self, disc: Disc) -> None:
        notes = [
            m
            for c, m in zip(disc.codes, disc.messages, strict=True)
            if c.endswith("forced_experimental")
        ]
        assert len(notes) == 1
        assert "les pistes de sous-titres 1, 3 sont marquées comme forcées" in notes[0]
        assert "jamais essayé sur une platine" in notes[0]

    def test_it_says_nothing_of_a_copied_track_that_was_not_asked(self, disc: Disc) -> None:
        assert "title.subtitle_forced_ignored" not in disc.codes


class TestAskingForTheFlag:
    def test_a_file_that_is_asked_to_be_forced_is(self, asked: Disc) -> None:
        assert asked.flags(2) == [FORCED, FORCED]

    def test_a_copied_track_that_is_asked_keeps_what_it_has_and_the_plan_says_so(
        self, asked: Disc
    ) -> None:
        assert asked.flags(4) == [FORCED] * 3
        sentences = [
            m
            for c, m in zip(asked.codes, asked.messages, strict=True)
            if c == "title.subtitle_forced_ignored"
        ]
        assert len(sentences) == 1 and "piste de sous-titres 4 est une piste PGS" in sentences[0]
        (note,) = [
            m
            for c, m in zip(asked.codes, asked.messages, strict=True)
            if c.endswith("forced_experimental")
        ]
        assert "1, 2, 3 sont" in note  # the copied track is not among those that are written

    def test_the_stream_of_a_file_differs_only_by_the_flag(self, disc: Disc, asked: Disc) -> None:
        plain, forced = disc.streams[2], asked.streams[2]
        assert len(plain) == len(forced)
        differences = [(a, b) for a, b in zip(plain, forced, strict=True) if a != b]
        assert len(differences) == 2 and set(differences) == {(0x00, FORCED)}
