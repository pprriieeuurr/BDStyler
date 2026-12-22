"""The options of ``--bitmap-subtitles``, checklist P of ``docs/QUALIFICATION.md``, the documents
that name the disc, and the parts of ``tools/qualification_bitmap.py`` that need no ffmpeg.

The project and the judge are in ``test_qualification_bitmap.py`` and
``test_qualification_bitmap_judge.py``; what needs ffmpeg is in
``tests/integration/test_qualification_bitmap.py``. What a player makes of the converted tracks is
only said as a sentence ("Not tried on a player yet"): nothing of it was tried, and the decoding
was tried on tracks that ffmpeg's own encoders made, not on a real DVD or a real recording.
"""

from __future__ import annotations

import argparse
import ast
import re
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.bdmv.pgs import visible_box
from bdstyler.bdmv.plan import DiscPlan, compile_project
from bdstyler.bdmv.subtitle_bitmap import SUBTITLE_CONVERTED
from bdstyler.core import qualification as q
from bdstyler.core import qualification_bitmap as bitmaps
from bdstyler.models import FPS_23_976

from .qualification_bitmap_support import Studio, project_of, sources_in
from .qualification_support import load_tool, media

kit = pytest.importorskip("bdmvkit.pgs")

ROOT = Path(__file__).resolve().parents[2]
GRID = ROOT / "docs" / "QUALIFICATION.md"
TOOLS = ROOT / "tools"


@pytest.fixture
def tool(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/qualification_bitmap.py``, loaded by its path; nothing stays in ``sys.modules``."""
    yield from load_tool(monkeypatch, "qualification_bitmap.py")


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    return sources_in(tmp_path)


def plan_of(sources: q.QualificationSources, **options: Any) -> DiscPlan:
    return compile_project(project_of(sources, **options))


# --------------------------------------------------------------------------- #
# The options
# --------------------------------------------------------------------------- #
def parsed(tool: ModuleType, *arguments: str) -> argparse.Namespace:
    """The options that ``--bitmap-subtitles`` meets, as the main script declares them."""
    parser = argparse.ArgumentParser()
    for name in ("copy", "music", "interlaced", "fields", "keep-audio", "loudness"):
        parser.add_argument(f"--{name}", action="store_true")
    parser.add_argument("--cadence", choices=["25", "29.97"])
    parser.add_argument("--subtitle-look", choices=["low", "high"])
    parser.add_argument("--video-format", choices=["1080", "720"], default="1080")
    tool.add_arguments(parser)
    return parser.parse_args(arguments)


class TestOptions:
    def test_the_default_is_the_disc_that_it_always_was(self, tool: ModuleType) -> None:
        args = parsed(tool)
        assert tool.selected(args) is False and tool.refusal(args) is None

    def test_the_option_asks_for_the_disc(self, tool: ModuleType) -> None:
        assert tool.selected(parsed(tool, "--bitmap-subtitles")) is True

    def test_the_option_alone_is_not_refused(self, tool: ModuleType) -> None:
        assert tool.refusal(parsed(tool, "--bitmap-subtitles", "--video-format", "1080")) is None

    def test_nothing_is_refused_without_the_option(self, tool: ModuleType) -> None:
        args = parsed(tool, "--copy", "--music", "--loudness", "--cadence", "25")
        assert tool.refusal(args) is None

    @pytest.mark.parametrize(
        ("other", "named"),
        [
            (["--copy"], "--copy"), (["--music"], "--music"),
            (["--interlaced"], "--interlaced"), (["--fields"], "--fields"),
            (["--keep-audio"], "--keep-audio"), (["--loudness"], "--loudness"),
            (["--cadence", "25"], "--cadence"), (["--cadence", "29.97"], "--cadence"),
            (["--subtitle-look", "low"], "--subtitle-look"),
            (["--subtitle-look", "high"], "--subtitle-look"),
            (["--video-format", "720"], "--video-format 720"),
        ],
    )  # fmt: skip
    def test_each_option_it_does_not_go_with_is_named(
        self, tool: ModuleType, other: list[str], named: str
    ) -> None:
        why = tool.refusal(parsed(tool, "--bitmap-subtitles", *other))
        assert why is not None and f"--bitmap-subtitles does not go with {named}:" in why
        assert "picture subtitle tracks" in why and "must be tried alone" in why

    def test_the_first_option_found_is_the_one_named(self, tool: ModuleType) -> None:
        why = tool.refusal(parsed(tool, "--bitmap-subtitles", "--loudness", "--copy"))
        assert why is not None and "does not go with --copy:" in why
        why = tool.refusal(
            parsed(tool, "--bitmap-subtitles", "--video-format", "720", "--subtitle-look", "low")
        )
        assert why is not None and "does not go with --subtitle-look:" in why

    def test_the_help_says_what_it_is_and_what_it_does_not_go_with(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("COLUMNS", "500")  # argparse would break "--video-format" at a hyphen
        parser = argparse.ArgumentParser()
        tool.add_arguments(parser)
        text = " ".join(parser.format_help().split())
        for wanted in ("--bitmap-subtitles", "DVD", "DVB", "PGS", "--copy", "--music",
                       "--interlaced", "--fields", "--cadence", "--keep-audio", "--loudness",
                       "--subtitle-look", "--video-format 720", "not tried on a player",
                       "experimental"):  # fmt: skip
            assert wanted in text, wanted


# --------------------------------------------------------------------------- #
# The tool's own numbers
# --------------------------------------------------------------------------- #
def imported(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            found.add(node.module)
            found |= {f"{node.module}.{alias.name}" for alias in node.names}
    return found


class TestConstants:
    def test_the_code_of_the_warning_is_the_plans_but_written_out_in_the_tool(
        self, tool: ModuleType
    ) -> None:
        assert tool.CONVERTED_NOTE == SUBTITLE_CONVERTED == "title.subtitle_converted_experimental"
        source = (TOOLS / "qualification_bitmap.py").read_text(encoding="utf-8")
        pattern = r'^CONVERTED_NOTE = "title\.subtitle_converted_experimental"$'
        assert re.search(pattern, source, re.MULTILINE)

    def test_the_tool_does_not_use_what_it_judges_to_read_or_to_judge(self) -> None:
        """It uses the writer of the PGS streams to make its sources (the cues, at their canvas),
        and nothing of the conversion: not the decoding, the geometry, the timing nor the pipeline.
        """
        names = imported(TOOLS / "qualification_bitmap.py")
        converting = ("bdstyler.encoders", "bdstyler.core.bitmap_subtitles",
                      "bdstyler.bdmv.subtitle_geometry", "bdstyler.bdmv.subtitle_timing",
                      "bdstyler.core.pipeline")  # fmt: skip
        assert not {n for n in names if n.startswith(converting)}
        assert not {n for n in names if n.startswith("bdstyler.gui") or "PySide6" in n}
        assert "bdmvkit" in names or "bdmvkit.pgs" in names  # the independent reader

    def test_the_markers_of_the_sheet_are_those_of_the_grid(self, tool: ModuleType) -> None:
        assert (tool.START, tool.END) == ("<!-- bitmap-subtitles -->", "<!-- /bitmap-subtitles -->")
        text = GRID.read_text(encoding="utf-8")
        assert text.count(tool.START) == text.count(tool.END) == 1

    def test_the_encoders_are_the_ones_that_make_each_kind_of_track(self, tool: ModuleType) -> None:
        assert tool.ENCODERS == {"dvd_subtitle": "dvdsub", "dvb_subtitle": "dvbsub"}
        assert {track.codec for track in bitmaps.TRACKS} == set(tool.ENCODERS)

    def test_the_languages_are_the_ones_that_the_playlist_check_knows(
        self, tool: ModuleType
    ) -> None:
        assert tool.LANGUAGES == ("fre", "eng") and len(tool.TITLES) == 2
        assert tool.FILM_LANGUAGES == ["fre", "eng", "fre", "eng", "ger", "fre", "eng"]

    def test_the_names_the_checks_give_the_tracks(self, tool: ModuleType) -> None:
        assert tool.PG_NAMES == {0x1203: "DVD (converted)", 0x1204: "DVB (converted)"}
        assert tool.SHOWN == [(3, "DVD (converted)"), (4, "DVB (converted)")]

    def test_the_banner_of_the_sheet(self, tool: ModuleType) -> None:
        banner = tool.banner()
        text = " ".join(banner)
        for wanted in ("`--bitmap-subtitles`", "not tried on a player yet", "since 1.5.0",
                       "experimental", "DVD", "DVB", "720 × 480", "720 × 576", "checklist P",
                       "converted to PGS", "several colors"):  # fmt: skip
            assert wanted in text, wanted
        assert banner[-1] == ""  # a blank line before what follows
        assert "1.4.0" not in text and "1.3.0" not in text


# --------------------------------------------------------------------------- #
# The cues, as pictures
# --------------------------------------------------------------------------- #
class TestTheCues:
    def test_each_cue_says_its_track_its_number_and_its_time(self, tool: ModuleType) -> None:
        dvd, dvb = bitmaps.TRACKS
        assert tool.cue_text(dvd, 1, bitmaps.CUES[0]) == "DVD n° 1 — prévu à 0:05"
        assert tool.cue_text(dvb, 4, bitmaps.CUES[3]) == "DVB n° 4 — prévu à 0:23"

    def test_the_second_cue_has_two_lines_the_third_is_at_the_top_the_last_has_the_marks(
        self, tool: ModuleType
    ) -> None:
        track = bitmaps.TRACKS[0]
        texts = [tool.cue_text(track, k, cue) for k, cue in enumerate(bitmaps.CUES, 1)]
        assert texts[1].count("\n") == 1 and texts[2].startswith("{\\an8}")
        assert "coin" in texts[5] and texts[5].count("\n") == 1
        assert [text.count("\n") for text in (texts[0], texts[3], texts[4])] == [0, 0, 0]

    @pytest.mark.parametrize("track", bitmaps.TRACKS, ids=lambda t: t.name)
    def test_every_picture_is_inside_its_canvas_in_the_color_of_its_cue(
        self, tool: ModuleType, track: bitmaps.Track
    ) -> None:
        width, height = track.canvas
        for number, cue in enumerate(bitmaps.CUES, 1):
            picture = tool.draw(track, number, cue)
            assert picture.x >= 0 and picture.y >= 0
            assert picture.x + picture.width <= width and picture.y + picture.height <= height
            assert len(picture.rgba) == picture.width * picture.height * 4
            assert bytes((*cue.fill, 255)) in picture.rgba  # the letters
            assert bytes((0, 0, 0, 255)) in picture.rgba  # and their outline

    def test_the_last_cue_has_a_square_near_each_corner_of_the_canvas_and_the_others_have_none(
        self, tool: ModuleType
    ) -> None:
        track = bitmaps.TRACKS[0]
        width, height = track.canvas
        *others, corners = (tool.draw(track, k, c) for k, c in enumerate(bitmaps.CUES, 1))
        assert all(p.width < width and p.height < height for p in others)
        assert (corners.x, corners.y, corners.width, corners.height) == (0, 0, width, height)
        inset_x, inset_y = round(width * 0.04), round(height * 0.04)
        fill = (*bitmaps.CUES[-1].fill, 255)
        for x in (inset_x + 3, width - inset_x - 3):
            for y in (inset_y + 3, height - inset_y - 3):
                at = (y * width + x) * 4
                assert tuple(corners.rgba[at : at + 4]) == fill, (x, y)
        for x, y in ((inset_x - 1, inset_y + 3), (width - inset_x + 1, height - inset_y - 3)):
            at = (y * width + x) * 4
            assert tuple(corners.rgba[at : at + 4]) == (0, 0, 0, 255), (x, y)  # the black edge
        centre = ((height // 2) * width + width // 2) * 4
        assert corners.rgba[centre + 3] == 0  # nothing between the marks and the text

    def test_the_marks_are_not_at_the_very_edge_of_the_picture_where_a_television_cuts(
        self, tool: ModuleType
    ) -> None:
        for track in bitmaps.TRACKS:
            width, height = track.canvas
            box = visible_box(tool.draw(track, 6, bitmaps.CUES[-1]))
            assert box is not None
            assert box.left >= 0.03 * width and box.right <= 0.97 * width
            assert box.top >= 0.03 * height and box.bottom <= 0.97 * height

    def test_the_source_is_written_at_the_canvas_of_its_track_and_kept(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        for track in bitmaps.TRACKS:
            sup = tool.write_source(tmp_path, track)
            assert sup == tool.source_of(tmp_path, track) and sup.is_file()
            assert sup.name == f"film.{track.name.lower()}.sup"
            data = sup.read_bytes()
            assert data[:2] == b"PG"
            assert int.from_bytes(data[13:15], "big") == track.canvas[0]  # the PCS: width, height
            assert int.from_bytes(data[15:17], "big") == track.canvas[1]
            reading = bitmaps.read(kit.decode(data))
            assert [(p.start, p.end) for p in reading.pictures] == [
                (cue.start, cue.end) for cue in bitmaps.CUES
            ]


# --------------------------------------------------------------------------- #
# The media
# --------------------------------------------------------------------------- #
class TestTheMedia:
    def test_the_movie_gets_both_files_as_its_next_inputs_and_tracks(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        files = [tmp_path / "film.dvd.mkv", tmp_path / "film.dvb.mkv"]
        inputs, maps, options = tool.film_arguments(files, first_input=5)
        assert inputs == [
            "-i",
            "film.dvd.mkv",
            "-i",
            "film.dvb.mkv",
        ]  # relative: the command runs there
        assert maps == ["-map", "5:s", "-map", "6:s"]
        assert options == [
            "-c:s:2", "copy", "-metadata:s:s:2", "language=fre",
            "-metadata:s:s:2", "title=Français (DVD, images)",
            "-c:s:3", "copy", "-metadata:s:s:3", "language=eng",
            "-metadata:s:s:3", "title=English (DVB, pictures)",
        ]  # fmt: skip

    def test_the_first_input_is_wherever_the_movie_has_its_other_inputs(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        _, maps, _ = tool.film_arguments([tmp_path / "a.mkv"], first_input=9)
        assert maps == ["-map", "9:s"]

    def test_each_track_is_encoded_by_its_own_encoder_with_the_length_of_its_cues(
        self, tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        asked: list[list[str]] = []
        monkeypatch.setattr(tool, "tool", lambda name: name)
        monkeypatch.setattr(tool, "run", lambda command, **options: asked.append(command) or "")
        made = tool.make_tracks(tmp_path)
        assert made == [tmp_path / "film.dvd.mkv", tmp_path / "film.dvb.mkv"]
        assert len(asked) == 2
        for command, track, encoder in zip(
            asked, bitmaps.TRACKS, ("dvdsub", "dvbsub"), strict=True
        ):
            assert command[0] == "ffmpeg" and "-nostdin" in command
            assert command.index("-fix_sub_duration") < command.index("-i")  # an input option
            assert command[command.index("-i") + 1] == str(tool.source_of(tmp_path, track))
            assert command[command.index("-c:s") + 1] == encoder
            assert command[-1] == str(tmp_path / f"film.{track.name.lower()}.mkv")
        assert all(tool.source_of(tmp_path, track).is_file() for track in bitmaps.TRACKS)

    def test_an_ffmpeg_without_the_encoders_is_refused_with_the_name_of_the_missing_one(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        listing = (
            " V....D libx264              libx264 H.264\n"
            " S..... dvdsub               DVD subtitles (codec dvd_subtitle)\n"
            " S..... dvbsub               DVB subtitles (codec dvb_subtitle)\n"
        )
        monkeypatch.setattr(tool, "tool", lambda name: name)
        monkeypatch.setattr(tool, "run", lambda command, **options: listing)
        tool.require_encoders()  # both there: nothing said
        for missing in ("dvdsub", "dvbsub"):
            partial = "".join(
                line for line in listing.splitlines(keepends=True)
                if f" {missing} " not in line
            )  # fmt: skip
            monkeypatch.setattr(tool, "run", lambda command, text=partial, **options: text)
            with pytest.raises(tool.QualificationError, match=f"must have the {missing} encoder"):
                tool.require_encoders()

    def test_a_name_that_is_only_in_a_description_is_not_an_encoder(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        listing = " S..... other               a dvdsub and dvbsub lookalike\n"
        monkeypatch.setattr(tool, "tool", lambda name: name)
        monkeypatch.setattr(tool, "run", lambda command, **options: listing)
        with pytest.raises(tool.QualificationError, match="dvdsub encoder"):
            tool.require_encoders()


# --------------------------------------------------------------------------- #
# Reading the clip back
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def studio_tool() -> Iterator[ModuleType]:
    from ..integration.qualification_tools_support import loaded_tool

    yield from loaded_tool("qualification_bitmap.py")


@pytest.fixture(scope="module")
def studio(studio_tool: ModuleType, tmp_path_factory: pytest.TempPathFactory) -> Studio:
    return Studio(studio_tool, tmp_path_factory.mktemp("bitmap-sheet"))


class TestReadingAClip:
    def test_a_stream_that_is_not_one_fails_with_where_it_was(self, tool: ModuleType) -> None:
        with pytest.raises(tool.QualificationError, match=r"the stream 0x1203 cannot be read"):
            tool.decode(b"not a sup file", "the stream 0x1203")

    def test_a_stream_with_nothing_in_it_reads_as_nothing_and_the_judge_says_what_is_missing(
        self, tool: ModuleType
    ) -> None:
        found = tool.decode(b"", "an empty one")
        assert found.pictures == () and (found.colours, found.highest, found.entries) == (0, 0, 0)

    def test_the_two_tracks_are_taken_out_of_the_clip_by_their_pids_and_read(
        self, tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, studio: Studio
    ) -> None:
        asked: list[tuple[Path, int]] = []
        wanted = {
            track.pid: studio.tool.source_of(studio.folder, track) for track in bitmaps.TRACKS
        }
        for track in bitmaps.TRACKS:
            studio.source(track)  # written

        def extract(clip: Path, pid: int, folder: Path) -> bytes:
            asked.append((clip, pid))
            assert folder.is_dir()
            return wanted[pid].read_bytes()

        monkeypatch.setattr(tool, "extract", extract)
        monkeypatch.setattr(tool, "video_start", lambda clip: 0.0)
        found = tool.read_tracks(tmp_path / "00001.m2ts")
        assert asked == [(tmp_path / "00001.m2ts", 0x1203), (tmp_path / "00001.m2ts", 0x1204)]
        assert list(found) == ["DVD", "DVB"]
        assert all(len(reading.pictures) == 6 for reading in found.values())

    def test_the_stream_is_taken_out_of_the_clip_by_its_pid_with_the_times_of_the_clip(
        self, tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        asked: list[list[str]] = []

        def fake_run(command: list[str], **options: Any) -> str:
            asked.append(command)
            Path(command[-1]).write_bytes(b"PG-stream")
            return ""

        monkeypatch.setattr(tool, "tool", lambda name: name)
        monkeypatch.setattr(tool, "run", fake_run)
        assert tool.extract(tmp_path / "00001.m2ts", 0x1204, tmp_path) == b"PG-stream"
        (command,) = asked
        assert command[0] == "ffmpeg" and "-nostdin" in command
        assert command[command.index("-map") + 1] == "0:#0x1204"
        assert command[command.index("-c:s") + 1] == "copy"
        assert command[command.index("-f") + 1] == "sup"
        assert command[command.index("-i") + 1] == str(tmp_path / "00001.m2ts")
        assert "-copyts" in command[: command.index("-i")]  # an input option: the times are kept
        assert Path(command[-1]).parent == tmp_path and Path(command[-1]).suffix == ".sup"

    def test_a_clip_that_lacks_a_track_fails_with_what_ffmpeg_said(
        self, tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def broken(clip: Path, pid: int, folder: Path) -> bytes:
            raise tool.QualificationError(
                "ffmpeg failed: Stream map '0:#0x1203' matches no streams"
            )

        monkeypatch.setattr(tool, "extract", broken)
        monkeypatch.setattr(tool, "video_start", lambda clip: 0.0)
        with pytest.raises(tool.QualificationError, match="matches no streams"):
            tool.read_tracks(tmp_path / "00001.m2ts")

    def test_the_times_are_counted_from_the_start_of_the_picture_of_the_clip(
        self, tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, studio: Studio
    ) -> None:
        sup = studio.tool.write_source(studio.folder, bitmaps.TRACKS[0]).read_bytes()
        monkeypatch.setattr(tool, "extract", lambda clip, pid, folder: sup)
        monkeypatch.setattr(tool, "video_start", lambda clip: 1.25)
        found = tool.read_tracks(tmp_path / "00001.m2ts")["DVD"]
        assert [t for p in found.pictures for t in (p.start, p.end)] == pytest.approx(
            [t - 1.25 for cue in bitmaps.CUES for t in (cue.start, cue.end)]
        )

    def test_the_start_of_the_picture_is_what_ffprobe_says_of_its_first_stream(
        self, tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        asked: list[list[str]] = []

        def fake_run(command: list[str], **options: Any) -> str:
            asked.append(command)
            return "1.483422\n"

        monkeypatch.setattr(tool, "tool", lambda name: name)
        monkeypatch.setattr(tool, "run", fake_run)
        assert tool.video_start(tmp_path / "00001.m2ts") == 1.483422
        (command,) = asked
        assert command[0] == "ffprobe" and command[command.index("-select_streams") + 1] == "v:0"
        assert "stream=start_time" in command and command[-1] == str(tmp_path / "00001.m2ts")

    @pytest.mark.parametrize("said", ["", "N/A\n", "\n"])
    def test_a_clip_whose_picture_has_no_start_fails_with_its_name(
        self, tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, said: str
    ) -> None:
        monkeypatch.setattr(tool, "tool", lambda name: name)
        monkeypatch.setattr(tool, "run", lambda command, **options: said)
        with pytest.raises(tool.QualificationError, match=r"00001\.m2ts has no picture"):
            tool.video_start(tmp_path / "00001.m2ts")

    def test_the_sources_are_read_where_the_tool_wrote_them(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        for track in bitmaps.TRACKS:
            tool.write_source(tmp_path, track)
        found = tool.read_sources(tmp_path)
        assert [len(found[track.name].pictures) for track in bitmaps.TRACKS] == [6, 6]

    def test_a_source_that_is_missing_fails_with_its_name(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        with pytest.raises(tool.QualificationError, match=r"film\.dvd\.sup cannot be read"):
            tool.read_sources(tmp_path)


class TestChecks:
    @pytest.fixture
    def good(self, studio: Studio, monkeypatch: pytest.MonkeyPatch, tool: ModuleType) -> None:
        monkeypatch.setattr(tool, "read_tracks", lambda clip: studio.readings())
        monkeypatch.setattr(tool, "read_sources", lambda folder: studio.sources())

    @pytest.mark.usefixtures("good")
    def test_every_check_of_the_pictures_follows_the_one_that_says_they_were_read(
        self, tool: ModuleType, sources: q.QualificationSources, studio: Studio
    ) -> None:
        found = tool.checks(plan_of(sources), Path("00001.m2ts"), Path("medias"))
        assert [c.ok for c in found] == [True] * 8
        assert found[0].name == "the picture subtitle tracks of the movie are read back"
        assert found[0].detail == "DVD 6, DVB 6"
        assert [c.name for c in found[1:7]] == [
            v.name for v in bitmaps.judge(studio.readings(), studio.sources())
        ]
        assert found[-1].name.startswith("the plan announces that the picture tracks 4 and 5")

    def test_a_clip_that_cannot_be_read_fails_one_check_and_the_plan_is_still_judged(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def broken(clip: Path) -> dict[str, bitmaps.Reading]:
            raise tool.QualificationError("no clip here")

        monkeypatch.setattr(tool, "read_tracks", broken)
        found = tool.checks(plan_of(sources), Path("00001.m2ts"), Path("medias"))
        assert [(c.name, c.ok) for c in found] == [
            ("the picture subtitle tracks of the movie are read back", False),
            ("the plan announces that the picture tracks 4 and 5 of the movie are converted", True),
        ]
        assert found[0].detail == "no clip here"

    def test_a_source_that_cannot_be_read_fails_that_check_too(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        studio: Studio,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(tool, "read_tracks", lambda clip: studio.readings())
        found = tool.checks(plan_of(sources), Path("00001.m2ts"), Path("nowhere"))
        assert not found[0].ok and "film.dvd.sup" in found[0].detail and len(found) == 2

    def test_a_disc_whose_pictures_are_not_there_fails_the_checks_that_ask_for_them(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        studio: Studio,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        nothing = {track.name: bitmaps.Reading((), 0, 0, 0) for track in bitmaps.TRACKS}
        monkeypatch.setattr(tool, "read_tracks", lambda clip: nothing)
        monkeypatch.setattr(tool, "read_sources", lambda folder: studio.sources())
        found = tool.checks(plan_of(sources), Path("00001.m2ts"), Path("medias"))
        assert [c.ok for c in found] == [True, False, False, False, False, False, True, True]


class TestAnnounced:
    def test_the_disc_announces_the_conversion_once_for_the_movie(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        check = tool.check_announced(plan_of(sources))
        assert check.ok, check.detail
        assert check.detail == "title.subtitle_converted_experimental (Film d'essai)"

    def test_a_disc_made_without_the_picture_tracks_announces_nothing_and_fails(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        plan = compile_project(q.build_project(sources, **media(sources, FPS_23_976)))
        check = tool.check_announced(plan)
        assert not check.ok and check.detail == "no warning"

    def test_a_warning_twice_or_for_another_title_or_other_tracks_fails(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        plan = plan_of(sources)
        note = next(w for w in plan.warnings if w.code == tool.CONVERTED_NOTE)
        assert not tool.check_announced(replace(plan, warnings=[*plan.warnings, note])).ok
        elsewhere = replace(note, title_id=plan.titles[1].source_id)
        moved = replace(plan, warnings=[elsewhere if w is note else w for w in plan.warnings])
        check = tool.check_announced(moved)
        assert not check.ok and "title.subtitle_converted_experimental" in check.detail
        other = replace(note, message=note.message.replace(" 4, 5 ", " 3, 4 "))
        changed = replace(plan, warnings=[other if w is note else w for w in plan.warnings])
        assert not tool.check_announced(changed).ok


# --------------------------------------------------------------------------- #
# The checklist P
# --------------------------------------------------------------------------- #
def block() -> str:
    text = GRID.read_text(encoding="utf-8")
    return text[text.index("<!-- bitmap-subtitles -->") : text.index("<!-- /bitmap-subtitles -->")]


def intro() -> str:
    text = GRID.read_text(encoding="utf-8").split("<!-- grille -->")[0]
    return " ".join(text.split())


class TestGrid:
    def test_the_checklist_follows_the_others_between_its_markers(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        start, end = (
            text.index("<!-- bitmap-subtitles -->"),
            text.index("<!-- /bitmap-subtitles -->"),
        )
        assert (
            text.index("<!-- /subtitle-look -->")
            < start
            < end
            < text.index("## 4. After the trials")
        )
        assert (
            text.count("<!-- bitmap-subtitles -->") == text.count("<!-- /bitmap-subtitles -->") == 1
        )
        assert "### P. " in text[start:end]

    def test_the_six_rows_say_that_nothing_is_tried_on_a_player_yet(self) -> None:
        rows = [line for line in block().splitlines() if re.match(r"\| P\d \|", line)]
        assert [row.split("|")[1].strip() for row in rows] == [f"P{k}" for k in range(1, 7)]
        for row in rows:
            assert row.count("|") == 7, row  # six cells, like the other tables
            assert row.split("|")[4].strip().endswith("Not tried on a player yet"), row
            assert not row.split("|")[5].strip() and not row.split("|")[6].strip(), row
        assert "**not tried on a player yet**" in block()
        assert "**experimental**" in block()

    def test_the_rows_are_the_ones_that_the_conversion_is_judged_by(self) -> None:
        rows = {
            line.split("|")[1].strip(): " ".join(line.split()) for line in block().splitlines()
            if re.match(r"\| P\d \|", line)
        }  # fmt: skip
        assert (
            "track 4 (the DVD one)" in rows["P1"]
            and "whole" in rows["P1"]
            and "no flash" in rows["P1"]
        )
        assert "194.4 ms" in rows["P1"]
        assert "yellow" in rows["P2"] and "cyan" in rows["P2"] and "red" in rows["P2"]
        assert (
            "white" in rows["P2"] and "premultiplied" in rows["P2"] and "254 colours" in rows["P2"]
        )
        assert (
            "bottom centre" in rows["P3"] and "top" in rows["P3"] and "four corners" in rows["P3"]
        )
        assert "track 5 (the DVB one)" in rows["P4"] and "720 × 576" in rows["P4"]
        assert "at once" in rows["P5"] and "nothing of a picture stays" in rows["P5"]
        assert "free text" in rows["P6"] and "overscan" in rows["P6"]

    def test_the_sheet_describes_the_six_cues_as_the_tool_makes_them(self) -> None:
        text = " ".join(block().split())
        colours = {bitmaps.YELLOW: "yellow", bitmaps.CYAN: "cyan", bitmaps.RED: "red",
                   bitmaps.WHITE: "white"}  # fmt: skip
        for number, cue in enumerate(bitmaps.CUES, 1):  # "no. 3 **red** at the **top** … (0:17)"
            sentence = (
                rf"no\. {number} (\*\*)?{colours[cue.fill]}(\*\*)?[^()]*\({q.clock(cue.start)}\)"
            )
            assert re.search(sentence, text), (number, cue)
        for wanted in ("**yellow**", "**cyan**", "**red**", "**white**", "**top**",
                       "square near each of the four corners", "6 s apart and 4 s long",
                       "DVD n° k — prévu à m:ss", "DVB n° k"):  # fmt: skip
            assert wanted in text, wanted

    def test_the_sheet_says_what_the_tracks_are_and_what_was_not_tried(self) -> None:
        text = " ".join(block().split())
        for wanted in ("since 1.5.0", "converted to PGS", "720 × 480", "720 × 576",
                       "up to 254 colours", "sections A to F apply as they are",
                       "five subtitle tracks"):  # fmt: skip
            assert wanted in text, wanted
        assert "1.4.0" not in text and "1.3.0" not in text

    def test_the_numbers_of_the_checklist_and_of_the_building_paragraph_are_those_of_the_judge(
        self,
    ) -> None:
        text = intro()
        for wanted in (f"within {bitmaps.POSITION_TOLERANCE} px",
                       f"within {bitmaps.COLOUR_TOLERANCE} levels",
                       f"within {bitmaps.TIMING_TOLERANCE_S} s",
                       f"at most {bitmaps.MAX_ENTRIES} entries",
                       f"more than {bitmaps.SEVERAL} opaque ones"):  # fmt: skip
            assert wanted in text, wanted

    def test_the_introduction_says_how_to_make_the_disc_and_how_not_to(self) -> None:
        text = intro()
        for wanted in ("`--bitmap-subtitles` makes", "not tried on a player yet", "experimental",
                       "bdmvkit.pgs.decode", "without `--draft`", "checklist P",
                       "qualification-bitmap", "ffmpeg's own encoders",
                       "not on a real DVD or a real recording",
                       "title.subtitle_converted_experimental"):  # fmt: skip
            assert wanted in text, wanted
        after = text.split("`--bitmap-subtitles` does not go with")[1][:200]
        for other in ("`--copy`", "`--music`", "`--interlaced`", "`--fields`", "`--cadence`",
                      "`--keep-audio`", "`--loudness`", "`--subtitle-look`",
                      "`--video-format 720`"):  # fmt: skip
            assert other in after, other
        building = text.split("`--bitmap-subtitles` makes")[1].split("## 2. Burning")[0]
        assert "1.4.0" not in building and "1.2.0" not in building

    def test_the_checklists_before_the_grid_point_at_it(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        before = " ".join(text.split("<!-- grille -->")[0].split())
        assert (
            "G to Q and S" in before
            and "**P** the one of a disc whose movie has two converted" in before
        )
        assert (
            "G to O" not in before and "(`--bitmap-subtitles`, not tried on a player yet)" in before
        )
        landmarks = text.split("### A. Recognition")[0]
        assert "`--bitmap-subtitles`" in landmarks and "(section P)" in landmarks

    def test_the_part_after_the_trials_has_its_paragraph(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        assert "* **P1 to P6** (`--bitmap-subtitles` disc)" in text
        assert (
            text.index("* **O1 to O6**") < text.index("* **P1 to P6**") < text.index("* **I1, I2**")
        )
        paragraph = " ".join(text.split("* **P1 to P6**")[1].split("* **I1, I2**")[0].split())
        for wanted in ("size and the palette of the object", "194.4 ms", "premultiplied",
                       "geometry", "canvas", "overscan",
                       "not on a real DVD or a real recording"):  # fmt: skip
            assert wanted in paragraph, wanted

    def test_the_documents_that_name_the_disc_say_it_is_experimental_and_for_1_5_0(self) -> None:
        guide = " ".join(
            (ROOT / "docs" / "advanced-guide" / "03-subtitles.md").read_text("utf-8").split()
        )
        assert "`--bitmap-subtitles`" in guide and "sheet P" in guide
        architecture = (ROOT / "docs" / "ARCHITECTURE.md").read_text("utf-8")
        assert "`--bitmap-subtitles` (sheet P of `QUALIFICATION.md`)" in architecture
        assert "EXPERIMENTAL" in architecture and "1.5.0" in architecture
