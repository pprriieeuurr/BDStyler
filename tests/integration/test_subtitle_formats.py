"""The four features of the subtitles of 1.5.0 on one disc, compiled for real: an ASS file that
keeps its styles, a WebVTT file, a forced SRT file and an SRT file with two offsets, +1500 ms and
-800 ms. The Qt renderer, the writer of the disc, ``bdmvkit.pgs.decode`` and the reader of the
compositions of ``tests/bdmv/pgs_flags_support.py`` (which share nothing with the writer), and
ffmpeg's own decoder, whose option ``forced_subs_only`` shows only what is flagged.

The film is 8 s, 1920 x 1080, a flat dark picture, compiled in draft; its five subtitle tracks are,
in order:

1. ``film.styled.ass`` that keeps its styles (a script of 640 x 360: red then green in a line, a
   style in yellow, a style at the top left with margins of its own, a cue at a point);
2. ``film.web.vtt`` (a ``STYLE`` block before its first cue, which ffmpeg reads no cue of);
3. ``film.forced.srt`` (forced by its name);
4. ``film.shifted.srt`` delayed by 1500 ms, whose last cue is pushed beyond the end of the video;
5. the same file advanced by 800 ms, whose first cue ends before 0.

What it shows that the unit tests cannot: that the pieces work together on a real disc, that the
colors of the file are those of the palette of the stream, that the pictures are where the file puts
them, that the times of a shifted track are exact to the tick and that what the shift loses is
said once each in the report, that only the forced track has the flag byte (read by two readers),
and that the plan announces the styles and the forced track once each.

That a project that leaves the three new fields at their defaults writes the same disc files and
the same ``.sup`` streams as the commit before this release is proved by ``work/wp1-09/identity.py``
(the plan, the commands of ffmpeg and the streams of a disc, on ``git archive`` of that commit and
on the tree) and by ``tests/core/test_pipeline_subtitles.py``'s
``test_the_default_look_is_that_of_every_earlier_disc``, which this repository keeps unchanged; the
last tests here show, on the same files, what a track with the defaults is. Nothing here says what
a player does with these tracks: none was tried.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.core.tracks import subtitle_file_track
from bdstyler.models import SubtitleTrack

from ..bdmv.pgs_flags_support import FORCED, compositions
from .subtitle_support import FFMPEG, FFPROBE
from .test_subtitle_forced import shown_only_if_forced
from .test_subtitle_styles import ASS, CUES, TICK, colors, compiled, near, screens

kit = pytest.importorskip("bdmvkit.pgs")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not (FFMPEG and FFPROBE), reason="ffmpeg and ffprobe required"),
]

VTT = "\n\n".join(
    [
        "WEBVTT - un titre",
        "NOTE\nUn bloc STYLE avant le premier sous-titre : ffmpeg n'en lit aucun.",
        "STYLE\n::cue {\n  color: yellow;\n}",
        "un\n00:01.000 --> 00:02.000 line:10% align:start\nPremier",
        "deux\n00:03.000 --> 00:04.000\n<c.yellow>Deuxième</c>",
        "00:00:05.000 --> 00:00:06.000\n<i>Troisième</i>",
    ]
)
FORCED_SRT = (
    "1\n00:00:01,000 --> 00:00:02,500\nForcé un\n\n2\n00:00:05,000 --> 00:00:06,500\nForcé deux\n"
)
#: What the shifted file says: the first cue is gone with -800 ms (it ends at 0.7 s, so at -0.1 s
#: after the shift), the last is beyond the end of the video with +1500 ms (8.5 s).
SHIFTED = [(0.1, 0.7), (1.0, 2.0), (3.0, 4.0), (5.0, 6.0), (7.0, 7.9)]
STYLED_CUES = CUES  # the script's own four, from the styles test
DELAY, ADVANCE = 1500, -800


def srt(cues: list[tuple[float, float]]) -> str:
    def stamp(seconds: float) -> str:
        return f"00:00:{int(seconds):02d},{round(seconds % 1 * 1000):03d}"

    return "\n".join(
        f"{n}\n{stamp(a)} --> {stamp(b)}\nDécalé {n}\n" for n, (a, b) in enumerate(cues, 1)
    )


@pytest.fixture(scope="module")
def material(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("formats")
    (folder / "film.styled.ass").write_text(ASS, encoding="utf-8")
    (folder / "film.web.vtt").write_text(VTT, encoding="utf-8")
    (folder / "film.forced.srt").write_text(FORCED_SRT, encoding="utf-8")
    (folder / "film.shifted.srt").write_text(srt(SHIFTED), encoding="utf-8")
    return folder


def tracks_of(material: Path, *, options: bool) -> list[SubtitleTrack]:
    """The five tracks; ``options`` False: the new fields are left at their defaults."""
    found = [
        subtitle_file_track(material / name)
        for name in ("film.styled.ass", "film.web.vtt", "film.forced.srt")
    ]
    found += [subtitle_file_track(material / "film.shifted.srt") for _ in range(2)]
    if options:
        found[0].keep_styles = True
        found[3].offset_ms, found[4].offset_ms = DELAY, ADVANCE
    else:
        found[2].forced = False  # the name said so: the default is the flag off
    return found


Disc = tuple[Path, dict[int, bytes], tuple[str, ...]]


@pytest.fixture(scope="module")
def disc(material: Path, qapp: QApplication) -> Disc:
    return compiled(material, "1920x1080", tracks_of(material, options=True))


@pytest.fixture(scope="module")
def plain(material: Path, qapp: QApplication) -> Disc:
    """The same five files with the new fields at their defaults."""
    return compiled(material, "1920x1080", tracks_of(material, options=False))


def starts(stream: bytes) -> list[float]:
    return [start for start, _, _ in screens(stream)]


def box(stream: bytes, cue: int) -> tuple[int, int, int, int]:
    x, y, width, height, _ = screens(stream)[cue][1][0]
    return x, y, width, height


class TestTheAssFileThatKeepsItsStyles:
    def test_each_cue_is_shown_at_its_time(self, disc: Disc) -> None:
        shown = screens(disc[1][1])
        assert len(shown) == len(STYLED_CUES)
        for (start, _, _), (want, _) in zip(shown, STYLED_CUES, strict=True):
            assert start == pytest.approx(want, abs=2 * TICK)

    def test_the_colors_of_the_file_are_in_the_palette_of_the_stream(self, disc: Disc) -> None:
        first = colors(disc[1][1], 0)
        assert near(first, (255, 0, 0)) and near(first, (0, 255, 0))  # red then green
        assert near(colors(disc[1][1], 1), (255, 255, 0))  # yellow by its style
        assert not near(colors(disc[1][1], 1), (255, 0, 0))
        assert [len(palette) for _, _, palette in screens(disc[1][1])] != [241] * 4  # its own

    def test_the_pictures_are_where_the_script_of_640_by_360_puts_them(self, disc: Disc) -> None:
        x, y, width, height = box(disc[1][1], 2)  # the style "Left": 160 and 100, so 480 and 300
        assert abs(x - 480) <= 24 and 300 - 20 <= y <= 300 + 45
        x, y, width, height = box(disc[1][1], 3)  # {\an5\pos(160,90)}: 480 and 270
        assert abs(x + width / 2 - 480) <= 24 and abs(y + height / 2 - 270) <= 56
        x, y, width, height = box(disc[1][1], 0)  # at the bottom, at the margin of the disc
        assert abs(x + width / 2 - 960) <= 24 and 1080 - 72 - 44 <= y + height <= 1080 - 72 + 12


class TestTheWebVttFile:
    def test_its_three_cues_are_shown_though_ffmpeg_reads_none_of_them(self, disc: Disc) -> None:
        assert starts(disc[1][2]) == pytest.approx([1.0, 3.0, 5.0], abs=2 * TICK)

    def test_they_are_white_at_the_bottom_centre_whatever_the_class_and_the_settings_said(
        self, disc: Disc
    ) -> None:
        stream = disc[1][2]
        for cue in range(3):
            used = colors(stream, cue)
            assert near(used, (255, 255, 255)) and not near(used, (255, 255, 0))
            x, y, width, height = box(stream, cue)
            assert abs(x + width / 2 - 960) <= 24 and 1080 - 72 - 44 <= y + height <= 1080 - 72 + 12
        assert [len(palette) for _, _, palette in screens(stream)] == [241] * 3


class TestTheForcedFile:
    def flags(self, disc: Disc, track: int) -> list[int]:
        return [obj.flags for each in compositions(disc[1][track]) for obj in each.objects]

    def test_every_object_of_the_forced_track_has_the_flag_and_no_other_track_has_it(
        self, disc: Disc
    ) -> None:
        assert self.flags(disc, 3) == [FORCED, FORCED]
        for other in (1, 2, 4, 5):
            assert not any(self.flags(disc, other)), other

    def test_the_stream_of_the_forced_track_is_judged_by_ffmpegs_decoder_too(
        self, disc: Disc, tmp_path: Path
    ) -> None:
        paths = {track: tmp_path / f"{track}.sup" for track in (1, 2, 3, 4, 5)}
        for track, path in paths.items():
            path.write_bytes(disc[1][track])
        assert shown_only_if_forced(paths[3]) == pytest.approx([1.0, 5.0], abs=0.05)
        for other in (1, 2, 4, 5):
            assert shown_only_if_forced(paths[other]) == [], other


class TestTheTwoOffsets:
    def test_the_delayed_track_is_shown_exactly_1500_ms_later_and_its_last_cue_is_not_there(
        self, disc: Disc
    ) -> None:
        assert starts(disc[1][4]) == pytest.approx(
            [a + DELAY / 1000 for a, _ in SHIFTED[:4]], abs=2 * TICK
        )

    def test_the_advanced_track_is_shown_exactly_800_ms_earlier_and_its_first_cue_is_gone(
        self, disc: Disc
    ) -> None:
        assert starts(disc[1][5]) == pytest.approx(
            [a + ADVANCE / 1000 for a, _ in SHIFTED[1:]], abs=2 * TICK
        )

    def test_the_two_tracks_of_one_file_have_the_same_picture_each_time(self, disc: Disc) -> None:
        assert box(disc[1][4], 0)[2:] == box(disc[1][5], 0)[2:]  # the same text, the same size

    def test_what_each_shift_lost_is_said_once_in_the_report_with_its_count(
        self, disc: Disc
    ) -> None:
        notes = [w for w in disc[2] if "repoussé" in w]
        assert len(notes) == 2, notes
        late = next(n for n in notes if "+1500 ms" in n)
        early = next(n for n in notes if "-800 ms" in n)
        assert "piste 4" in late and "1 sous-titre repoussé hors de la vidéo" in late
        assert "piste 5" in early and "1 sous-titre repoussé hors de la vidéo" in early
        assert "non gravé" in late and "non gravé" in early


class TestThePlanSaysItOnceEach:
    def test_the_styles_and_the_forced_track_are_announced_once_for_the_movie(
        self, disc: Disc
    ) -> None:
        styles = [w for w in disc[2] if "garde les styles de son fichier ASS" in w]
        forced = [w for w in disc[2] if "est marquée comme forcée" in w]
        assert len(styles) == 1 and re.search(r"piste de sous-titres 1 garde", styles[0])
        assert len(forced) == 1 and re.search(r"piste de sous-titres 3 est marquée", forced[0])
        assert not [w for w in disc[2] if "couleurs, polices et positions" in w]  # none dropped
        assert not [w for w in disc[2] if "ne change rien" in w]  # no option ignored


class TestTheSameFilesWithTheFieldsAtTheirDefaults:
    """What a track that asks for nothing is: the disc that every earlier version made."""

    def test_the_ass_file_is_white_at_the_bottom_with_the_palette_of_every_text_track(
        self, plain: Disc
    ) -> None:
        shown = screens(plain[1][1])
        assert [len(palette) for _, _, palette in shown] == [241] * len(STYLED_CUES)
        for cue in range(len(STYLED_CUES)):
            assert near(colors(plain[1][1], cue), (255, 255, 255))
            assert not near(colors(plain[1][1], cue), (255, 0, 0))

    def test_nothing_is_flagged_and_nothing_is_shifted(self, plain: Disc) -> None:
        for track in range(1, 6):
            assert not any(
                obj.flags for each in compositions(plain[1][track]) for obj in each.objects
            ), track
        assert starts(plain[1][4]) == pytest.approx([a for a, _ in SHIFTED], abs=2 * TICK)
        assert starts(plain[1][5]) == pytest.approx([a for a, _ in SHIFTED], abs=2 * TICK)

    def test_the_report_has_no_word_of_the_new_options_but_the_dropped_styles(
        self, plain: Disc
    ) -> None:
        assert not [w for w in plain[2] if "repoussé" in w or "marquée comme forcée" in w]
        assert not [w for w in plain[2] if "garde les styles" in w]
        assert len([w for w in plain[2] if "couleurs, polices et positions" in w]) == 1
