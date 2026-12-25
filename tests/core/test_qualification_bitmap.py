"""Qualification disc made with ``--bitmap-subtitles`` (since 1.5.0): the project, the plan, the
numbers of the judge, and what it reads of a stream.

The movie of that disc has two subtitle tracks that are pictures, a DVD one and a DVB one, which
BDStyler converts to PGS when it writes the disc. What a player makes of them is only said as a
sentence ("Not tried on a player yet"): nothing of it was tried, and the decoding itself was tried
on tracks that ffmpeg's own encoders made, not on a real DVD or a real recording. The judge on the
pictures that the writer makes is in ``test_qualification_bitmap_judge.py``; the options, the
sheet, the documents and the tool are in ``test_qualification_bitmap_sheet.py``; what needs ffmpeg
is in ``tests/integration/test_qualification_bitmap.py``.
"""

from __future__ import annotations

import ast
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv import pgs
from bdstyler.bdmv.pgs_bitmap import MAX_COLORS
from bdstyler.bdmv.plan import SubtitleSource, compile_project
from bdstyler.bdmv.subtitle_bitmap import SUBTITLE_CONVERTED
from bdstyler.core import qualification as q
from bdstyler.core import qualification_bitmap as bitmaps
from bdstyler.core import qualification_subtitles as looks
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_50,
    AudioMode,
    EncodingMode,
    MenuMusic,
    VideoFormat,
)
from bdstyler.subtitles import MIN_DISPLAY_S

from .qualification_bitmap_support import bitmap_media, project_of, sources_in
from .qualification_support import make_sources, media, normalized
from .test_qualification_audio import four_tracks

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    return sources_in(tmp_path)


# --------------------------------------------------------------------------- #
# The project of the disc
# --------------------------------------------------------------------------- #
class TestProject:
    def test_the_movie_has_five_subtitle_tracks_the_last_two_the_pictures(
        self, sources: q.QualificationSources
    ) -> None:
        film = project_of(sources).titles[0]
        assert len(film.subtitle_tracks) == 5
        assert [track.is_file for track in film.subtitle_tracks] == [
            True,
            False,
            False,
            False,
            False,
        ]
        assert [track.enabled for track in film.subtitle_tracks] == [True] * 5
        assert [track.stream_index for track in film.subtitle_tracks] == [None, 3, 4, 5, 6]
        assert [track.language for track in film.subtitle_tracks][3:] == ["fre", "eng"]

    def test_the_plan_converts_tracks_4_and_5_and_the_three_others_are_as_they_were(
        self, sources: q.QualificationSources
    ) -> None:
        film = compile_project(project_of(sources)).titles[0]
        assert [track.source for track in film.subtitles] == [
            SubtitleSource.FILE, SubtitleSource.TEXT, SubtitleSource.PGS,
            SubtitleSource.BITMAP, SubtitleSource.BITMAP,
        ]  # fmt: skip
        assert [track.produced for track in film.subtitles] == [True, True, False, True, True]
        assert [track.rendered for track in film.subtitles] == [True, True, False, False, False]
        assert [track.stream_index for track in film.subtitles][3:] == [5, 6]
        assert all(track.asset for track in film.subtitles[3:])
        assert [(t.color, t.size) for t in film.subtitles[3:]] == [(None, None)] * 2

    def test_the_plan_announces_the_conversion_once_for_the_movie_and_not_for_the_bonus(
        self, sources: q.QualificationSources
    ) -> None:
        plan = compile_project(project_of(sources))
        (note,) = [w for w in plan.warnings if w.code == SUBTITLE_CONVERTED]
        assert note.title_id == plan.titles[0].source_id and " 4, 5 " in note.message
        assert not [w for w in plan.warnings if w.code.startswith(("disc.subtitle", "title.sub"))
                    and w.code != SUBTITLE_CONVERTED]  # fmt: skip

    def test_the_languages_are_among_those_that_the_checks_of_the_playlist_look_for(
        self, sources: q.QualificationSources
    ) -> None:
        film = compile_project(project_of(sources)).titles[0]
        assert [track.language for track in film.subtitles] == ["fre", "eng", "ger", "fre", "eng"]

    def test_the_variant_only_judges_it_changes_nothing_of_the_project(
        self, sources: q.QualificationSources
    ) -> None:
        plain = q.build_project(sources, **bitmap_media(sources))
        assert normalized(project_of(sources)) == normalized(plain)

    def test_it_is_the_usual_disc_in_every_other_respect(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        assert [title.name for title in project.titles] == [q.FILM_NAME, q.BONUS_NAME]
        assert len(project.menus) == 3 and project.menus[0].music is None
        disc = project.disc
        assert (disc.video_format, disc.frame_rate) == (VideoFormat.HD_1080, FPS_23_976)
        assert not disc.subtitle_box and not disc.normalize_loudness


class TestTheOtherDiscsStayWhatTheyWere:
    def test_the_option_is_off_by_default(self) -> None:
        assert q.build_project.__kwdefaults__["bitmap_subtitles"] is False

    def test_the_usual_disc_has_no_picture_track_and_the_plan_says_nothing_of_a_conversion(
        self, sources: q.QualificationSources
    ) -> None:
        plan = compile_project(q.build_project(sources, **media(sources, FPS_23_976)))
        assert [t.source for t in plan.titles[0].subtitles] == [
            SubtitleSource.FILE, SubtitleSource.TEXT, SubtitleSource.PGS,
        ]  # fmt: skip
        assert not [w for w in plan.warnings if w.code == SUBTITLE_CONVERTED]

    def test_the_option_left_out_changes_nothing(self, sources: q.QualificationSources) -> None:
        infos = media(sources, FPS_23_976)
        explicit = q.build_project(sources, **infos, bitmap_subtitles=False)
        assert normalized(explicit) == normalized(q.build_project(sources, **infos))

    def test_the_look_of_the_subtitles_goes_on_its_way_without_the_pictures(
        self, sources: q.QualificationSources
    ) -> None:
        project = q.build_project(sources, **media(sources, FPS_23_976), subtitle_look="low")
        assert project.disc.subtitle_box and len(project.titles[0].subtitle_tracks) == 3

    def test_the_module_of_the_project_stays_short_enough_to_read(self) -> None:
        for path in (
            ROOT / "src" / "bdstyler" / "core" / "qualification_bitmap.py",
            ROOT / "tools" / "qualification_bitmap.py",
        ):
            assert len(path.read_text(encoding="utf-8").splitlines()) < 450, path.name
        core = ROOT / "src" / "bdstyler" / "core" / "qualification.py"
        assert len(core.read_text(encoding="utf-8").splitlines()) < 610  # --popup took 10


class TestTheDiscIsTriedAlone:
    """The picture tracks go with none of the other variants: each refusal is its own condition."""

    match = "a disc with picture subtitle tracks does not go with"

    def test_a_music_is_refused(self, sources: q.QualificationSources, tmp_path: Path) -> None:
        song = tmp_path / "musique.flac"
        song.write_bytes(b"fLaC")
        music = MenuMusic(path=song, duration_ms=q.FULL.music_seconds * 1000)
        with pytest.raises(ValueError, match=self.match):
            project_of(sources, music=music)

    def test_an_interlaced_source_is_refused(
        self, sources: q.QualificationSources, tmp_path: Path
    ) -> None:
        made = replace(sources, interlaced=tmp_path / "entrelace.mkv")
        with pytest.raises(ValueError, match=self.match):
            project_of(made)

    def test_a_copied_bonus_is_refused_in_every_format(
        self, sources: q.QualificationSources
    ) -> None:
        with pytest.raises(ValueError, match=self.match):
            project_of(sources, copy_bonus=True)
        with pytest.raises(ValueError, match=self.match):
            project_of(sources, copy_variant="720p50")

    def test_a_cadence_disc_is_refused(self, tmp_path: Path) -> None:
        twice = make_sources(tmp_path)
        infos = media(twice, FPS_25, FPS_50)
        with pytest.raises(ValueError, match=self.match):
            q.build_project(twice, **infos, cadence_rate=FPS_25, bitmap_subtitles=True)

    def test_a_720p_disc_is_refused(self, sources: q.QualificationSources) -> None:
        with pytest.raises(ValueError, match=self.match):
            project_of(sources, video_format=VideoFormat.HD_720)

    def test_a_kept_sound_is_refused(self, sources: q.QualificationSources) -> None:
        infos = four_tracks(sources)
        with pytest.raises(ValueError, match=self.match):
            q.build_project(sources, **infos, keep_audio=True, bitmap_subtitles=True)

    def test_a_loudness_setting_is_refused(
        self, sources: q.QualificationSources, tmp_path: Path
    ) -> None:
        song = tmp_path / "musique.flac"
        song.write_bytes(b"fLaC")
        music = MenuMusic(path=song, duration_ms=q.FULL.music_seconds * 1000)
        with pytest.raises(ValueError, match=self.match):
            project_of(sources, music=music, loudness=True)

    @pytest.mark.parametrize(
        "spoil",
        [
            lambda p: setattr(p.menus[0], "music", MenuMusic(path=Path("m.flac"), duration_ms=1)),
            lambda p: p.titles.append(p.titles[0]),
            lambda p: setattr(p.disc, "video_format", VideoFormat.HD_720),
            lambda p: setattr(p.disc, "frame_rate", FPS_25),
            lambda p: setattr(p.disc, "normalize_loudness", True),
            lambda p: setattr(p.titles[1], "encoding", EncodingMode.REMUX),
            lambda p: setattr(p.titles[0].audio_tracks[0], "audio_mode", AudioMode.KEEP),
        ],
        ids=["music", "third title", "720p", "25 pictures", "loudness", "copy", "kept sound"],
    )
    def test_each_thing_that_makes_the_disc_another_one_refuses_it(
        self, sources: q.QualificationSources, spoil: Any
    ) -> None:
        project = project_of(sources)
        spoil(project)
        with pytest.raises(ValueError, match=self.match):
            bitmaps.configure(project)


class TestThePictureTracksAreThere:
    """What the post-condition asks of the movie: five tracks, the last two a ticked DVD track and
    a ticked DVB track."""

    match = "subtitle tracks 4 and 5 are a ticked DVD track and a ticked DVB track"

    def test_a_movie_without_its_two_picture_tracks_is_refused(
        self, sources: q.QualificationSources
    ) -> None:
        project = q.build_project(sources, **media(sources, FPS_23_976))
        with pytest.raises(ValueError, match=self.match):
            bitmaps.configure(project)
        with pytest.raises(ValueError, match=self.match):
            q.build_project(sources, **media(sources, FPS_23_976), bitmap_subtitles=True)

    def test_one_picture_track_is_not_enough_and_nor_is_a_sixth_track(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        film = project.titles[0]
        extra = film.subtitle_tracks.pop()
        with pytest.raises(ValueError, match=self.match):
            bitmaps.configure(project)
        film.subtitle_tracks += [extra, replace(extra)]
        with pytest.raises(ValueError, match=self.match):
            bitmaps.configure(project)

    @pytest.mark.parametrize("position", [3, 4])
    def test_an_unticked_picture_track_is_refused(
        self, sources: q.QualificationSources, position: int
    ) -> None:
        project = project_of(sources)
        project.titles[0].subtitle_tracks[position].enabled = False
        with pytest.raises(ValueError, match=self.match):
            bitmaps.configure(project)

    def test_the_two_tracks_in_the_wrong_order_are_refused(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        tracks = project.titles[0].subtitle_tracks
        tracks[3], tracks[4] = tracks[4], tracks[3]
        with pytest.raises(ValueError, match=self.match):
            bitmaps.configure(project)

    def test_a_track_that_is_not_a_picture_one_is_refused(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        project.titles[0].subtitle_tracks[3].stream_index = 3  # the English text track's
        with pytest.raises(ValueError, match=self.match):
            bitmaps.configure(project)

    def test_a_movie_that_was_not_analysed_is_refused(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        project.titles[0].media = None
        with pytest.raises(ValueError, match=self.match):
            bitmaps.configure(project)


# --------------------------------------------------------------------------- #
# The numbers of the judge are its own
# --------------------------------------------------------------------------- #
def imported(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            found.add(node.module)
    return found


class TestConstants:
    def test_the_tracks_are_the_next_two_pids_of_the_movie_and_the_next_two_positions(self) -> None:
        assert [(t.pid, t.name) for t in bitmaps.TRACKS] == [(0x1203, "DVD"), (0x1204, "DVB")]
        assert bitmaps.TRACKS[0].pid == looks.TRACKS[-1][0] + 1  # after FR, EN and DE
        assert len(looks.TRACKS) == bitmaps.FIRST
        assert bitmaps.FRAME == looks.FRAME == (1920, 1080)

    def test_the_canvases_are_the_ones_of_a_dvd_and_of_a_dvb_recording(self) -> None:
        assert [t.canvas for t in bitmaps.TRACKS] == [(720, 480), (720, 576)]
        assert [t.codec for t in bitmaps.TRACKS] == ["dvd_subtitle", "dvb_subtitle"]

    def test_the_cues_are_six_and_the_fills_are_four_colours_far_from_each_other(self) -> None:
        assert len(bitmaps.CUES) == 6
        assert {cue.fill for cue in bitmaps.CUES} == {
            bitmaps.YELLOW, bitmaps.CYAN, bitmaps.RED, bitmaps.WHITE,
        }  # fmt: skip
        chromas = {fill: bitmaps.chroma(fill) for fill in {c.fill for c in bitmaps.CUES}}
        nearest = min(
            max(abs(a - b) for a, b in zip(one, other, strict=True))
            for one in chromas.values()
            for other in chromas.values()
            if one != other
        )
        assert nearest == 102 and nearest > 3 * bitmaps.COLOUR_TOLERANCE  # yellow and red

    def test_the_cues_have_their_places_and_the_times_of_the_other_tracks(self) -> None:
        assert [cue.where for cue in bitmaps.CUES] == [
            bitmaps.BOTTOM, bitmaps.BOTTOM, bitmaps.TOP, bitmaps.BOTTOM, bitmaps.BOTTOM,
            bitmaps.CORNERS,
        ]  # fmt: skip
        assert bitmaps.CUES[0].start == 5.0  # the first of every track of the movie: 0:05
        starts = [cue.start for cue in bitmaps.CUES]
        assert starts == sorted(starts)

    def test_the_cues_are_apart_long_enough_and_inside_the_short_disc(self) -> None:
        for before, after in zip(bitmaps.CUES, bitmaps.CUES[1:], strict=False):
            assert after.start - before.end >= 3 * pgs.MIN_GAP_S
        assert all(cue.end - cue.start >= 10 * MIN_DISPLAY_S for cue in bitmaps.CUES)
        assert bitmaps.CUES[-1].end < q.QUICK.film_seconds <= q.FULL.film_seconds

    @pytest.mark.parametrize("fill", [bitmaps.YELLOW, bitmaps.CYAN, bitmaps.RED, bitmaps.WHITE])
    def test_the_hue_that_it_expects_is_the_writers_but_written_out_here(
        self, fill: tuple[int, int, int]
    ) -> None:
        luma, cr, cb = pgs.ycrcb(fill)
        assert bitmaps.chroma(fill) == (cb, cr)
        assert (
            luma > bitmaps.LETTER > pgs.ycrcb((0, 0, 0))[0]
        )  # a letter is not the outline's black

    def test_the_colours_that_it_expects_are_those_of_a_sheet_that_a_tester_reads(self) -> None:
        assert bitmaps.chroma(bitmaps.YELLOW) == (16, 138)
        assert bitmaps.chroma(bitmaps.CYAN) == (154, 16)
        assert bitmaps.chroma(bitmaps.RED) == (102, 240)
        assert bitmaps.chroma(bitmaps.WHITE) == (128, 128)

    def test_the_palette_limits_are_the_encoders(self) -> None:
        assert bitmaps.MAX_ID == MAX_COLORS == 254  # the id 255 is never written
        assert bitmaps.MAX_ENTRIES == bitmaps.MAX_ID + 1  # ids 0 to 254
        assert bitmaps.OPAQUE <= 255 and bitmaps.SEVERAL == 3

    def test_the_tolerances_sit_between_what_was_measured_and_what_a_defect_gives(self) -> None:
        assert 1.7 < bitmaps.POSITION_TOLERANCE < 240  # measured 1.7 px; the 4:3 area is 240 px in
        assert 10 < bitmaps.COLOUR_TOLERANCE < 100  # measured 10; the nearest colour 102 away
        assert 0.007 < bitmaps.TIMING_TOLERANCE_S < pgs.MIN_GAP_S  # measured 7 ms

    def test_the_module_shares_no_code_with_the_writer_that_it_judges(self) -> None:
        names = imported(ROOT / "src" / "bdstyler" / "core" / "qualification_bitmap.py")
        assert {n for n in names if n.startswith("bdstyler")} == {
            "bdstyler.core.qualification_subtitles", "bdstyler.models",
        }  # fmt: skip
        assert not {n for n in names if n.split(".")[0] in {"bdmvkit", "PySide6", "subprocess"}}

    def test_the_module_exports_what_the_tool_and_the_tests_use(self) -> None:
        assert set(bitmaps.__all__) >= {
            "CUES", "FRAME", "TRACKS", "Cue", "Picture", "Reading", "Track", "Verdict",
            "chroma", "configure", "judge", "read", "stretched",
        }  # fmt: skip


# --------------------------------------------------------------------------- #
# What is read of a stream
# --------------------------------------------------------------------------- #
#: Entries (Y, Cr, Cb, opacity) of a made-up palette: transparent, the opaque black of an outline,
#: a translucent yellow, an opaque yellow, an opaque white, an opaque dark blue (as dark as an
#: outline), an opaque cyan.
ENTRIES = {
    0: (16, 128, 128, 0),
    1: (16, 128, 128, 255),
    2: (200, 138, 20, 120),
    3: (200, 138, 16, 255),
    4: (235, 128, 128, 255),
    5: (30, 120, 200, 255),
    6: (170, 16, 154, 255),
}


def decoded(*pictures: tuple[int, int, int, int, bytes], palette: Any = ENTRIES) -> Any:
    """A stream: the opening, a composition with ``pictures`` at 1 s, the clearing at 3 s."""
    return [(0, [], {}), (90_000, list(pictures), palette), (270_000, [], palette)]


class TestRead:
    def test_a_picture_is_where_it_is_and_lasts_until_the_next_composition(self) -> None:
        found = bitmaps.read(decoded((10, 20, 4, 1, bytes([3, 3, 1, 0]))))
        assert found.pictures == (bitmaps.Picture(1.0, 3.0, 10, 20, 4, 1, (16, 138)),)

    def test_the_times_are_counted_from_the_origin_that_is_given(self) -> None:
        found = bitmaps.read(decoded((0, 0, 4, 1, bytes([3, 3, 1, 0]))), origin=0.25)
        assert (found.pictures[0].start, found.pictures[0].end) == (0.75, 2.75)
        assert bitmaps.read(decoded((0, 0, 1, 1, bytes([3])))[:2], 0.5).pictures[0].end is None

    def test_the_last_picture_of_a_stream_that_nothing_clears_has_no_end(self) -> None:
        found = bitmaps.read(decoded((0, 0, 2, 1, bytes([3, 3])))[:2])
        assert found.pictures[0].end is None

    def test_the_colour_of_the_letters_is_the_opaque_entry_that_has_most_pixels(self) -> None:
        found = bitmaps.read(decoded((0, 0, 6, 1, bytes([4, 3, 3, 3, 1, 1]))))
        assert found.pictures[0].fill == (16, 138)
        found = bitmaps.read(decoded((0, 0, 6, 1, bytes([4, 4, 3, 3, 3, 1]))))
        assert found.pictures[0].fill == (16, 138)
        found = bitmaps.read(decoded((0, 0, 6, 1, bytes([4, 4, 4, 3, 3, 1]))))
        assert found.pictures[0].fill == (128, 128)

    def test_the_black_of_the_outline_and_what_is_not_opaque_are_not_letters(self) -> None:
        found = bitmaps.read(
            decoded((0, 0, 6, 1, bytes([1, 1, 1, 1, 2, 2])))
        )  # outline, translucent
        assert found.pictures[0].fill is None
        found = bitmaps.read(
            decoded((0, 0, 6, 1, bytes([5, 5, 5, 5, 0, 0])))
        )  # dark as the outline
        assert found.pictures[0].fill is None

    def test_an_index_that_the_palette_does_not_have_is_no_letter(self) -> None:
        found = bitmaps.read(decoded((0, 0, 3, 1, bytes([200, 200, 3]))))
        assert found.pictures[0].fill == (16, 138)
        assert found.highest == 200  # but it is an entry that a picture uses: the judge sees it

    def test_the_compositions_that_clear_the_screen_have_no_picture(self) -> None:
        found = bitmaps.read([(0, [], {}), (1, [], dict(ENTRIES))])
        assert found.pictures == () and found.entries == len(ENTRIES)

    def test_every_picture_of_every_composition_is_read_with_its_own_palette(self) -> None:
        other = {**ENTRIES, 3: (200, 100, 30, 255)}
        found = bitmaps.read(
            [
                (0, [(1, 2, 2, 1, bytes([3, 3]))], dict(ENTRIES)),
                (90_000, [(3, 4, 2, 1, bytes([3, 3]))], other),
            ]
        )
        assert [(p.x, p.y, p.fill) for p in found.pictures] == [
            (1, 2, (16, 138)),
            (3, 4, (30, 100)),
        ]
        assert found.pictures[0].end == 1.0 and found.pictures[1].end is None

    def test_how_many_colours_how_big_a_palette_and_how_high_an_entry(self) -> None:
        found = bitmaps.read(
            decoded((0, 0, 2, 1, bytes([3, 6])), palette={**ENTRIES, 254: (1, 1, 1, 255)})
        )
        assert found.entries == len(ENTRIES) + 1 and found.highest == 254
        # opaque entries only: black, yellow, white, dark blue, cyan and the one at 254
        assert found.colours == 6
        plain = bitmaps.read(decoded((0, 0, 2, 1, bytes([3, 6]))))
        assert (plain.entries, plain.highest, plain.colours) == (7, 6, 5)

    def test_an_entry_a_picture_uses_counts_even_if_the_palette_does_not_define_it(self) -> None:
        found = bitmaps.read(decoded((0, 0, 2, 1, bytes([3, 255]))))
        assert found.highest == 255

    def test_a_stream_with_nothing_in_it_reads_as_nothing(self) -> None:
        found = bitmaps.read([])
        assert (found.pictures, found.colours, found.highest, found.entries) == ((), 0, 0, 0)


class TestStretched:
    def test_the_canvas_of_a_dvd_goes_over_the_whole_frame(self) -> None:
        picture = bitmaps.Picture(0.0, 1.0, 72, 48, 144, 96, None)
        assert bitmaps.stretched(picture, (720, 480)) == pytest.approx((192, 108, 576, 324))

    def test_the_canvas_of_a_dvb_recording_is_scaled_less_in_height(self) -> None:
        picture = bitmaps.Picture(0.0, 1.0, 0, 0, 720, 576, None)
        assert bitmaps.stretched(picture, (720, 576)) == pytest.approx((0, 0, 1920, 1080))
        assert bitmaps.stretched(picture, (720, 288), (1440, 576)) == pytest.approx(
            (0, 0, 1440, 1152)
        )

    def test_the_frame_is_a_parameter(self) -> None:
        picture = bitmaps.Picture(0.0, 1.0, 360, 240, 360, 240, None)
        assert bitmaps.stretched(picture, (720, 480), (1280, 720)) == pytest.approx(
            (640, 360, 1280, 720)
        )
        assert bitmaps.stretched(picture, (720, 480)) == pytest.approx((960, 540, 1920, 1080))
