"""Qualification disc made with ``--subtitle-formats`` (since 1.5.0): the project, the plan, the
four source files, the numbers of the judge and what it reads of a stream.

The movie of that disc has four subtitle files after its three usual tracks: an ASS file that keeps
its styles (colors, places), a WebVTT file, an SRT file that the project delays by 1500 ms and an
SRT file that is forced. What a player makes of them is only said as a sentence ("Not tried on a
player yet"): nothing of it was tried. The judge on the pictures that the writer makes is in
``test_qualification_formats_judge.py``; the options, the sheet, the documents and the tool are in
``test_qualification_formats_sheet.py``; what needs ffmpeg is in
``tests/integration/test_qualification_formats.py``.
"""

from __future__ import annotations

import re
import struct
from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path
from types import ModuleType

import pytest

from bdstyler.bdmv import pgs
from bdstyler.bdmv.plan import SubtitleSource, compile_project
from bdstyler.bdmv.subtitle_notes import SUBTITLE_FORCED_EXPERIMENTAL, SUBTITLE_STYLES_EXPERIMENTAL
from bdstyler.core import qualification as q
from bdstyler.core import qualification_bitmap as bitmaps
from bdstyler.core import qualification_formats as formats
from bdstyler.core.subtitle_look import MARGINS, SIDE_MARGIN
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    MAX_SUBTITLE_OFFSET_MS,
    AudioMode,
    EncodingMode,
    MenuMusic,
    Project,
    SubtitleMargin,
    SubtitleTrack,
    VideoFormat,
)
from bdstyler.subtitle_files import read_subtitle_file

from .qualification_formats_support import project_of, sources_in
from .qualification_support import load_tool, make_sources, media, normalized

kit = pytest.importorskip("bdmvkit.pgs")

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def tool(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/qualification_formats.py``, loaded by its path; nothing stays in ``sys.modules``."""
    pytest.importorskip("PySide6.QtGui")
    yield from load_tool(monkeypatch, "qualification_formats.py")


@pytest.fixture
def sources(tmp_path: Path, tool: ModuleType) -> q.QualificationSources:
    return sources_in(tmp_path, tool)


# --------------------------------------------------------------------------- #
# The project of the disc
# --------------------------------------------------------------------------- #
class TestProject:
    def test_the_movie_has_seven_subtitle_tracks_the_last_four_the_files(
        self, sources: q.QualificationSources
    ) -> None:
        film = project_of(sources).titles[0]
        assert len(film.subtitle_tracks) == 7
        assert [track.is_file for track in film.subtitle_tracks] == [True, False, False] + [
            True
        ] * 4
        assert [track.enabled for track in film.subtitle_tracks] == [True] * 7
        assert [track.stream_index for track in film.subtitle_tracks] == [
            None,
            3,
            4,
            None,
            None,
            None,
            None,
        ]
        assert [track.path.name for track in film.subtitle_tracks[3:] if track.path] == [
            "film.styled.ass", "film.web.vtt", "film.shifted.srt", "film.forced.srt",
        ]  # fmt: skip

    def test_the_four_files_are_the_ones_the_judge_names_in_order(
        self, sources: q.QualificationSources
    ) -> None:
        assert [path.name for path in sources.formats] == [t.file for t in formats.TRACKS]
        assert [t.name for t in formats.TRACKS] == ["ASS", "VTT", "OFFSET", "FORCED"]
        assert [t.pid for t in formats.TRACKS] == [0x1203, 0x1204, 0x1205, 0x1206]
        assert [name for _, name in formats.PLAIN] == ["FR", "EN", "DE"]
        assert [pid for pid, _ in formats.PLAIN] == [0x1200, 0x1201, 0x1202]
        assert formats.FIRST == 3

    def test_only_the_track_that_needs_each_option_has_it(
        self, sources: q.QualificationSources
    ) -> None:
        tracks = project_of(sources).titles[0].subtitle_tracks
        assert [t.keep_styles for t in tracks] == [False, False, False, True, False, False, False]
        assert [t.offset_ms for t in tracks] == [0, 0, 0, 0, 0, 1500, 0]
        assert [t.forced for t in tracks] == [False, False, False, False, False, False, True]
        assert formats.OFFSET_MS == 1500 and formats.EARLY_S == 1.5

    def test_each_file_has_a_language_of_its_own_and_the_forced_one_that_of_the_sound(
        self, sources: q.QualificationSources
    ) -> None:
        tracks = project_of(sources).titles[0].subtitle_tracks
        assert [t.language for t in tracks[3:]] == ["ita", "spa", "por", "fre"]
        assert [t.language for t in formats.TRACKS] == ["ita", "spa", "por", "fre"]
        sound = compile_project(project_of(sources)).titles[0].audio[0].language
        assert sound == formats.TRACKS[3].language == "fre"  # the first sound track of the movie

    def test_the_plan_carries_the_options_of_each_track(
        self, sources: q.QualificationSources
    ) -> None:
        film = compile_project(project_of(sources)).titles[0]
        assert [t.source for t in film.subtitles] == [
            SubtitleSource.FILE, SubtitleSource.TEXT, SubtitleSource.PGS, *[SubtitleSource.FILE] * 4
        ]  # fmt: skip
        assert [t.keep_styles for t in film.subtitles] == [False] * 3 + [True, False, False, False]
        assert [t.offset_ms for t in film.subtitles] == [0, 0, 0, 0, 0, 1500, 0]
        assert [t.forced for t in film.subtitles] == [False] * 6 + [True]
        assert [t.language for t in film.subtitles][3:] == ["ita", "spa", "por", "fre"]

    def test_the_plan_announces_the_styles_and_the_forced_track_once_for_the_movie(
        self, sources: q.QualificationSources
    ) -> None:
        plan = compile_project(project_of(sources))
        (styles,) = [w for w in plan.warnings if w.code == SUBTITLE_STYLES_EXPERIMENTAL]
        (forced,) = [w for w in plan.warnings if w.code == SUBTITLE_FORCED_EXPERIMENTAL]
        assert styles.title_id == forced.title_id == plan.titles[0].source_id
        assert " 4 " in styles.message and " 7 " in forced.message
        said = {w.code for w in plan.warnings if w.code.startswith("title.subtitle")}
        assert said == {SUBTITLE_STYLES_EXPERIMENTAL, SUBTITLE_FORCED_EXPERIMENTAL}
        # no warning for the offset: it needs none; none that a style is dropped or ignored

    def test_the_variant_only_adds_the_four_tracks_and_their_options(
        self, sources: q.QualificationSources
    ) -> None:
        plain = q.build_project(sources, **media(sources, FPS_23_976))
        project = project_of(sources)
        del project.titles[0].subtitle_tracks[formats.FIRST :]
        assert normalized(project) == normalized(plain)

    def test_it_is_the_usual_disc_in_every_other_respect(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        assert [title.name for title in project.titles] == [q.FILM_NAME, q.BONUS_NAME]
        assert len(project.menus) == 3 and project.menus[0].music is None
        disc = project.disc
        assert (disc.video_format, disc.frame_rate) == (VideoFormat.HD_1080, FPS_23_976)
        assert not disc.subtitle_box and not disc.normalize_loudness
        assert len(project.titles[1].subtitle_tracks) == 2  # the bonus keeps its two tracks

    def test_a_track_that_is_unticked_is_not_judged_a_disc_made_with_it_unticked_fails_plan(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        project.titles[0].subtitle_tracks[3].enabled = False
        plan = compile_project(project)
        assert not [w for w in plan.warnings if w.code == SUBTITLE_STYLES_EXPERIMENTAL]


class TestTheOtherDiscsStayWhatTheyWere:
    def test_the_option_is_off_by_default(self) -> None:
        assert q.build_project.__kwdefaults__["subtitle_formats"] is False
        assert q.QualificationSources.__dataclass_fields__["formats"].default == ()

    def test_the_usual_disc_has_three_tracks_and_says_nothing_of_the_new_options(
        self, sources: q.QualificationSources
    ) -> None:
        plan = compile_project(q.build_project(sources, **media(sources, FPS_23_976)))
        assert [t.source for t in plan.titles[0].subtitles] == [
            SubtitleSource.FILE, SubtitleSource.TEXT, SubtitleSource.PGS,
        ]  # fmt: skip
        assert not [w for w in plan.warnings if w.code.startswith("title.subtitle")]

    def test_the_option_left_out_changes_nothing_even_with_the_files_made(
        self, sources: q.QualificationSources
    ) -> None:
        infos = media(sources, FPS_23_976)
        explicit = q.build_project(sources, **infos, subtitle_formats=False)
        assert normalized(explicit) == normalized(q.build_project(sources, **infos))

    @pytest.mark.parametrize("count", [0, 3, 5])
    def test_the_four_files_are_needed_no_more_and_no_less(
        self, tmp_path: Path, count: int
    ) -> None:
        made = replace(make_sources(tmp_path), cadence=None)  # the tool has not written them
        files = tuple(tmp_path / f"film.{k}.srt" for k in range(count))
        sources = replace(made, formats=files)
        with pytest.raises(ValueError, match="needs the four subtitle files"):
            q.build_project(sources, **media(sources, FPS_23_976), subtitle_formats=True)

    def test_the_look_of_the_subtitles_does_not_go_with_it(
        self, sources: q.QualificationSources
    ) -> None:
        with pytest.raises(ValueError, match="tried alone"):
            project_of(sources, subtitle_look="low")

    def test_the_picture_tracks_do_not_go_with_it_either(
        self, sources: q.QualificationSources
    ) -> None:
        with pytest.raises(ValueError, match="picture tracks need a movie"):
            project_of(sources, bitmap_subtitles=True)


# --------------------------------------------------------------------------- #
# What the project must be
# --------------------------------------------------------------------------- #
def with_music(p: Project) -> None:
    p.menus[0].music = MenuMusic(path=Path("m.flac"))


def with_one_title(p: Project) -> None:
    del p.titles[1]


def in_720(p: Project) -> None:
    p.disc.video_format = VideoFormat.HD_720


def at_25(p: Project) -> None:
    p.disc.frame_rate = FPS_25


def loud(p: Project) -> None:
    p.disc.normalize_loudness = True


def boxed(p: Project) -> None:
    p.disc.subtitle_box = True


def copied(p: Project) -> None:
    p.titles[1].encoding = EncodingMode.REMUX


def kept(p: Project) -> None:
    p.titles[0].audio_tracks[0].audio_mode = AudioMode.KEEP


class TestConfigure:
    @pytest.mark.parametrize(
        "change",
        [with_music, with_one_title, in_720, at_25, loud, boxed, copied, kept],
        ids=lambda f: f.__name__,
    )
    def test_each_condition_that_makes_it_a_disc_to_be_tried_alone(
        self, sources: q.QualificationSources, change: Callable[[Project], None]
    ) -> None:
        built = project_of(sources)
        change(built)
        with pytest.raises(ValueError, match="does not go with music"):
            formats.configure(built)

    @pytest.mark.parametrize(
        "break_it",
        [
            lambda tracks: tracks.pop(),
            lambda tracks: tracks.append(tracks[0]),
            lambda tracks: setattr(tracks[4], "enabled", False),
            lambda tracks: tracks.insert(3, tracks.pop(4)),
            lambda tracks: setattr(tracks[5], "path", None),
            lambda tracks: setattr(tracks[6], "path", Path("film.other.srt")),
        ],
        ids=["lacks one", "has one more", "unticked", "out of order", "a stream", "another file"],
    )
    def test_the_movie_must_have_its_seven_tracks_the_last_four_the_files_in_order_and_ticked(
        self, sources: q.QualificationSources, break_it: Callable[[list[SubtitleTrack]], object]
    ) -> None:
        formats.configure(project_of(sources))  # a project that is right passes, again
        project = project_of(sources)
        break_it(project.titles[0].subtitle_tracks)
        with pytest.raises(
            ValueError, match="need a movie whose three tracks are followed by the four files"
        ):
            formats.configure(project)

    def test_it_sets_the_options_and_the_languages_of_the_four_tracks_only(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        for track in project.titles[0].subtitle_tracks[3:]:
            track.keep_styles, track.offset_ms, track.forced, track.language = (
                False,
                0,
                False,
                "und",
            )
        formats.configure(project)
        tracks = project.titles[0].subtitle_tracks
        assert [t.keep_styles for t in tracks[3:]] == [True, False, False, False]
        assert [t.offset_ms for t in tracks[3:]] == [0, 0, 1500, 0]
        assert [t.forced for t in tracks[3:]] == [False, False, False, True]
        assert [t.language for t in tracks[3:]] == ["ita", "spa", "por", "fre"]
        assert [t.language for t in tracks[:3]] == ["fre", "eng", "ger"]  # the usual three: as is


# --------------------------------------------------------------------------- #
# The numbers of the judge
# --------------------------------------------------------------------------- #
class TestNumbers:
    def test_the_frame_and_the_script_are_stretched_by_three(self) -> None:
        assert formats.FRAME == (1920, 1080) and formats.SCRIPT == (640, 360)
        assert formats.FRAME[0] / formats.SCRIPT[0] == formats.FRAME[1] / formats.SCRIPT[1] == 3

    def test_the_margin_of_the_disc_is_the_one_the_writer_uses(self) -> None:
        assert formats.DISC_MARGIN == MARGINS[SubtitleMargin.NORMAL] == 72
        assert SIDE_MARGIN == 96

    def test_the_margins_of_the_file_are_far_from_what_the_disc_would_give_them(self) -> None:
        """The checks of the places can fail: a picture put at the disc's margin instead of the
        file's is outside the window, by more than the tolerance and more than the windows."""
        left = formats.LEFT_MARGIN * 3
        assert left - SIDE_MARGIN > 4 * formats.SIDE_TOLERANCE
        top = formats.TOP_MARGIN * 3
        assert top - formats.OUTWARD - formats.DISC_MARGIN > formats.SPREAD
        at_x, at_y = (v * 3 for v in formats.POINT_AT)
        assert abs(at_x - formats.FRAME[0] / 2) > 4 * formats.SIDE_TOLERANCE
        assert abs(at_y - formats.FRAME[1] / 2) > 3 * formats.SPREAD

    def test_the_offset_is_inside_what_the_model_allows_and_far_from_the_tolerance(self) -> None:
        assert 0 < formats.OFFSET_MS <= MAX_SUBTITLE_OFFSET_MS
        assert formats.EARLY_S > 10 * formats.TIMING_TOLERANCE_S

    def test_the_forced_flag_is_the_one_the_writer_writes(self, tmp_path: Path) -> None:
        shot = pgs.Display(1.0, 2.0, _picture())
        for forced in (True, False):
            sup = tmp_path / f"{forced}.sup"
            pgs.write_pgs(sup, [shot], size=formats.FRAME, forced=forced)
            found = formats.compositions(sup.read_bytes())
            flags = [flag for c in found for flag in c.flags]
            assert flags == [formats.FORCED_FLAG if forced else 0]
        assert formats.FORCED_FLAG == 0x40 and formats.CROPPED_FLAG == 0x80

    def test_the_chroma_is_the_one_that_the_picture_tracks_judge_pins_to_the_writer(self) -> None:
        assert formats.chroma is bitmaps.chroma


def _picture() -> object:
    from bdstyler.subtitles import Picture

    return Picture(bytes([255, 255, 255, 255]) * 64, 8, 8, 100, 900)


# --------------------------------------------------------------------------- #
# The four files the tool writes
# --------------------------------------------------------------------------- #
DUE = re.compile(r"n° (\d+) — prévu à (\d+:\d{2})")


def hexcolour(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


class TestTheFiles:
    def test_the_tool_writes_the_four_files_in_utf8_in_the_order_of_the_judge(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        written = tool.write_sources(tmp_path)
        assert [path.name for path in written] == [t.file for t in formats.TRACKS]
        texts = (tool.ass_text(), tool.vtt_text(), tool.shifted_srt_text(), tool.forced_srt_text())
        for path, text in zip(written, texts, strict=True):
            assert path.read_bytes() == text.encode("utf-8") and not text.startswith("\ufeff")

    def test_every_cue_of_every_file_says_its_track_its_number_and_the_time_it_is_due_at(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        for track, path in zip(formats.TRACKS, tool.write_sources(tmp_path), strict=True):
            parsed = read_subtitle_file(path, keep_styles=True)
            said = [DUE.search("".join(span.text for span in cue.lines[0])) for cue in parsed.cues]
            said = [m for m in said if m and "bis" not in m.string]
            assert [(int(m[1]), m[2]) for m in said if m] == [
                (number, q.clock(cue.start)) for number, cue in enumerate(formats.CUES, 1)
            ], track.name
            assert all(cue.lines[0][0].text.startswith(track.name) for cue in parsed.cues)

    def test_the_ass_file_is_what_the_judge_expects_cue_by_cue(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        cues = read_subtitle_file(tool.write_sources(tmp_path)[0], keep_styles=True).cues
        assert len(cues) == len(formats.CUES) + 1  # the 5th is two cues shown together
        order = [0, 1, 2, 3, 4, 4, 5]  # the cue of CUES each one is
        for cue, which in zip(cues, order, strict=True):
            assert (cue.start, cue.end) == (formats.CUES[which].start, formats.CUES[which].end)
        colours = [[s.color for line in c.lines for s in line] for c in cues]
        assert [sorted(set(c)) for c in colours] == [
            sorted({hexcolour(rgb) for rgb in formats.CUES[which].colours}) for which in order[:4]
        ] + [[hexcolour(formats.YELLOW)], [hexcolour(formats.CYAN)], [hexcolour(formats.WHITE)]]
        assert [c.alignment for c in cues] == [2, 7, 9, 5, 2, 8, 2]

    def test_the_places_of_the_ass_file_are_the_margins_and_the_point_the_judge_computes_with(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        cues = read_subtitle_file(tool.write_sources(tmp_path)[0], keep_styles=True).cues
        width, height = formats.SCRIPT
        left, right = cues[1].place, cues[2].place
        assert left is not None and right is not None and cues[3].place is not None
        assert (
            left.left * width == formats.LEFT_MARGIN
            and left.vertical * height == formats.TOP_MARGIN
        )
        assert (
            right.right * width == formats.RIGHT_MARGIN
            and right.vertical * height == formats.TOP_MARGIN
        )
        assert cues[3].place.point == (formats.POINT_AT[0] / width, formats.POINT_AT[1] / height)
        assert cues[0].place is not None and cues[0].place.point is None  # the bottom: no point

    def test_the_same_file_read_without_keeping_its_styles_has_no_color_and_no_place(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        cues = read_subtitle_file(tool.write_sources(tmp_path)[0], keep_styles=False).cues
        assert all(c.place is None for c in cues)
        assert {s.color for c in cues for line in c.lines for s in line} == {None}
        assert [c.alignment for c in cues] == [2, 7, 9, 5, 2, 8, 2]  # the alignment is kept

    def test_the_webvtt_file_has_the_block_that_ffmpeg_reads_no_cue_of_and_six_cues_for_ours(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        text = tool.vtt_text()
        assert text.startswith("WEBVTT - ") and "\nNOTE\n" in text and "\nSTYLE\n::cue {" in text
        assert text.index("STYLE") < text.index("cue-1")  # before the first cue
        assert "line:10% position:20% align:start" in text and "<c.yellow>" in text
        assert re.search(r"^00:00:29\.000 --> 00:00:33\.000$", text, re.MULTILINE)  # with hours
        assert re.search(r"^00:05\.000 --> 00:09\.000 ", text, re.MULTILINE)  # without
        cues = read_subtitle_file(tool.write_sources(tmp_path)[1]).cues
        assert [(c.start, c.end) for c in cues] == [(c.start, c.end) for c in formats.CUES]
        assert [c.lines[0][0].italic for c in cues] == [False, True, False, False, False, False]
        assert [c.lines[0][0].bold for c in cues] == [False, False, False, True, False, False]
        assert {s.color for c in cues for line in c.lines for s in line} == {None}
        assert [c.alignment for c in cues] == [2] * 6 and all(c.place is None for c in cues)

    def test_the_delayed_file_gives_every_cue_early_by_what_the_project_delays_it(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        cues = read_subtitle_file(tool.write_sources(tmp_path)[2]).cues
        for cue, due in zip(cues, formats.CUES, strict=True):
            assert (cue.start, cue.end) == (due.start - formats.EARLY_S, due.end - formats.EARLY_S)
            assert cue.start + formats.OFFSET_MS / 1000 == due.start

    def test_the_forced_file_is_on_time(self, tool: ModuleType, tmp_path: Path) -> None:
        cues = read_subtitle_file(tool.write_sources(tmp_path)[3]).cues
        assert [(c.start, c.end) for c in cues] == [(c.start, c.end) for c in formats.CUES]

    def test_the_cues_are_six_seconds_apart_and_four_long_inside_the_short_disc(self) -> None:
        assert [c.start for c in formats.CUES] == [5.0, 11.0, 17.0, 23.0, 29.0, 35.0]
        assert {c.end - c.start for c in formats.CUES} == {4.0}
        assert formats.CUES[-1].end <= q.QUICK.film_seconds  # all inside the 40 s of the short disc
        assert formats.CUES[0].start - formats.EARLY_S > 0  # the early file starts after 0

    @pytest.mark.parametrize(
        ("rgb", "text"),
        [((255, 0, 0), "&H0000FF&"), ((0, 255, 0), "&H00FF00&"), ((0, 128, 255), "&HFF8000&")],
    )
    def test_a_color_is_written_blue_green_red_as_an_override_tag_wants_it(
        self, tool: ModuleType, rgb: tuple[int, int, int], text: str
    ) -> None:
        assert tool.ass_colour(rgb) == text

    def test_the_times_of_an_ass_file_are_hours_minutes_seconds_and_hundredths(
        self, tool: ModuleType
    ) -> None:
        assert tool._ass_clock(5.0) == "0:00:05.00" and tool._ass_clock(3661.5) == "1:01:01.50"


# --------------------------------------------------------------------------- #
# Reading a stream
# --------------------------------------------------------------------------- #
def segment(kind: int, pts: int, payload: bytes) -> bytes:
    return b"PG" + struct.pack(">IIBH", pts, 0, kind, len(payload)) + payload


def composition(pts: int, *flags: int) -> bytes:
    """A composition (PCS) with one object for each flag byte (a cropped one is 16 bytes)."""
    objects = b"".join(
        struct.pack(">HBBHH", k, 0, flag, 10 * k, 20 * k) + (b"\0" * 8 if flag & 0x80 else b"")
        for k, flag in enumerate(flags)
    )
    head = struct.pack(">HHBHBBBB", 1920, 1080, 0x10, 1, 0x80, 0, 0, len(flags))
    return segment(0x16, pts, head + objects)


class TestTheFlagReader:
    def test_it_reads_the_flag_byte_of_each_object_of_each_composition(self) -> None:
        stream = composition(90_000) + segment(0x80, 90_000, b"") + composition(180_000, 0x40, 0)
        assert formats.compositions(stream) == [
            formats.Composition(90_000, ()),
            formats.Composition(180_000, (0x40, 0)),
        ]

    def test_the_other_segments_are_skipped_and_an_empty_stream_has_no_composition(self) -> None:
        palette, end = segment(0x14, 5, b"\x00" * 7), segment(0x80, 5, b"")
        assert formats.compositions(palette + composition(7, 0x40) + end) == [
            formats.Composition(7, (0x40,))
        ]
        assert formats.compositions(b"") == []

    def test_a_cropped_object_is_sixteen_bytes_and_the_next_one_is_still_read(self) -> None:
        found = formats.compositions(composition(1, 0xC0, 0x40, 0x80, 0))
        assert found == [formats.Composition(1, (0xC0, 0x40, 0x80, 0))]

    def test_it_agrees_with_the_independent_reader_of_the_tests_on_what_the_writer_writes(
        self, tmp_path: Path
    ) -> None:
        from ..bdmv.pgs_flags_support import compositions as other

        shots = [pgs.Display(1.0, 2.0, _picture()), pgs.Display(3.0, 4.0, _picture())]
        for forced in (True, False):
            sup = tmp_path / f"{forced}.sup"
            pgs.write_pgs(sup, shots, size=formats.FRAME, forced=forced)
            mine = formats.compositions(sup.read_bytes())
            theirs = other(sup.read_bytes())
            assert [(c.pts, c.flags) for c in mine] == [
                (c.pts, tuple(o.flags for o in c.objects)) for c in theirs
            ]
            assert [flag for c in mine for flag in c.flags] == [0x40 if forced else 0] * 2

    @pytest.mark.parametrize(
        ("stream", "where"),
        [(b"not a sup file at all", "byte 0"), (composition(1)[:-3], "cut short"),
         (composition(1) + b"PG", "byte"), (composition(1) + b"XX" + b"\0" * 20, "byte"),
         (b"XX" + b"\0" * 11, "no segment of a PGS stream at byte 0")],
    )  # fmt: skip
    def test_what_is_not_a_stream_is_refused_with_where(self, stream: bytes, where: str) -> None:
        with pytest.raises(ValueError, match=where):
            formats.compositions(stream)


class TestRead:
    def test_what_the_writer_wrote_is_read_back_picture_by_picture(self, tmp_path: Path) -> None:
        shots = [pgs.Display(2.0, 3.0, _picture()), pgs.Display(5.0, 6.0, _picture())]
        sup = tmp_path / "a.sup"
        pgs.write_pgs(sup, shots, size=formats.FRAME, forced=True)
        stream = sup.read_bytes()
        found = formats.read(kit.decode(stream), stream, origin=0.5)
        assert [(p.start, p.end) for p in found.pictures] == [(1.5, 2.5), (4.5, 5.5)]
        assert [(p.x, p.y, p.width, p.height) for p in found.pictures] == [(100, 900, 8, 8)] * 2
        assert (found.objects, found.flagged, [p.objects for p in found.pictures]) == (2, 2, [1, 1])
        assert found.highest <= 254 and found.entries == 241 and found.colours == 1  # one hue: grey

    def test_the_last_picture_has_no_end_and_a_clearing_ends_the_one_before(
        self, tmp_path: Path
    ) -> None:
        sup = tmp_path / "b.sup"
        pgs.write_pgs(sup, [pgs.Display(1.0, 2.0, _picture())], size=formats.FRAME)
        stream = sup.read_bytes()
        (only,) = formats.read(kit.decode(stream), stream).pictures
        assert only.start == 1.0 and only.end == pytest.approx(2.0)

    def test_two_readers_that_do_not_find_the_same_compositions_are_an_error(
        self, tmp_path: Path
    ) -> None:
        sup = tmp_path / "c.sup"
        pgs.write_pgs(sup, [pgs.Display(1.0, 2.0, _picture())], size=formats.FRAME)
        stream = sup.read_bytes()
        other = tmp_path / "d.sup"
        pgs.write_pgs(other, [pgs.Display(1.0, 2.0, _picture())] * 1, size=formats.FRAME)
        with pytest.raises(ValueError, match="do not find the same compositions"):
            formats.read(kit.decode(stream)[:-1], stream)
        later = tmp_path / "e.sup"
        pgs.write_pgs(later, [pgs.Display(7.0, 8.0, _picture())], size=formats.FRAME)
        with pytest.raises(ValueError, match="do not find the same compositions"):
            formats.read(kit.decode(later.read_bytes()), stream)

    def test_a_stream_with_nothing_in_it_reads_as_nothing(self) -> None:
        found = formats.read([], b"")
        assert found.pictures == () and (found.colours, found.highest, found.entries) == (0, 0, 0)
        assert (found.objects, found.flagged) == (0, 0)


def one_object(pixels: bytes, width: int = 5) -> tuple[int, int, int, int, bytes]:
    return (10, 20, width, len(pixels) // width, pixels)


class TestWhatIsReadOfAPicture:
    """``read`` on streams made by hand, where each number is known."""

    palette = {  # index: (Y, Cr, Cb, opacity)
        1: (100, 128, 128, 250),  # a letter, opaque from 250
        2: (100, 130, 120, 249),  # not opaque
        3: (40, 140, 90, 255),  # the outline: not a letter up to a luma of 40
        4: (41, 200, 50, 255),  # a letter
    }
    pixels = bytes([1] * 3 + [2] * 4 + [3] * 5 + [4] * 6 + [9] * 7)  # 25 pixels; 9 has no entry

    def reading(self) -> formats.Reading:
        stream = composition(90_000, 0) + composition(180_000)
        decoded = [(90_000, [one_object(self.pixels)], self.palette), (180_000, [], {})]
        return formats.read(decoded, stream)

    def test_the_letters_are_the_opaque_entries_that_are_lighter_than_the_outline(self) -> None:
        (picture,) = self.reading().pictures
        assert picture.colours == ((128, 128, 3), (50, 200, 6))  # (Cb, Cr, pixels)

    def test_the_hues_are_the_opaque_ones_only_whatever_their_luma(self) -> None:
        assert self.reading().colours == 3  # (128, 128), (90, 140) and (50, 200); not entry 2

    def test_a_picture_has_its_place_its_times_and_its_number_of_objects(self) -> None:
        (picture,) = self.reading().pictures
        assert (picture.x, picture.y, picture.width, picture.height) == (10, 20, 5, 5)
        assert (picture.start, picture.end, picture.objects) == (1.0, 2.0, 1)

    def test_the_highest_entry_is_the_one_a_palette_defines_or_a_picture_uses(self) -> None:
        palette = {**self.palette, 7: (100, 128, 128, 255)}
        stream = composition(90_000, 0)
        found = formats.read([(90_000, [one_object(bytes([1, 2, 3, 4, 1]))], palette)], stream)
        assert (found.highest, found.entries) == (7, 5)
        found = formats.read(
            [(90_000, [one_object(bytes([1, 12, 1, 1, 1]))], {1: (1, 1, 1, 1)})], stream
        )
        assert (found.highest, found.entries) == (12, 1)  # an entry that has no definition

    def test_only_the_forced_bit_counts_as_forced_not_the_cropped_one(self) -> None:
        stream = composition(90_000, 0xC0, 0x80, 0x40, 0)
        objects = [one_object(bytes([1] * 5)) for _ in range(4)]
        found = formats.read([(90_000, objects, self.palette)], stream)
        assert (found.objects, found.flagged) == (4, 2)  # 0xC0 and 0x40
        assert {picture.objects for picture in found.pictures} == {4}

    def test_a_composition_that_has_another_number_of_objects_in_the_two_readers_is_an_error(
        self,
    ) -> None:
        stream = composition(90_000, 0x40, 0x40)
        with pytest.raises(ValueError, match="do not find the same compositions"):
            formats.read([(90_000, [one_object(bytes([1] * 5))], self.palette)], stream)

    def test_two_pictures_of_a_stream_are_each_ended_by_the_next_composition(self) -> None:
        stream = composition(90_000, 0) + composition(270_000, 0)
        both = [(90_000, [one_object(bytes([1] * 5))], self.palette),
                (270_000, [one_object(bytes([1] * 5))], self.palette)]  # fmt: skip
        first, last = formats.read(both, stream, origin=0.5).pictures
        assert (first.start, first.end, last.start, last.end) == (0.5, 2.5, 2.5, None)
