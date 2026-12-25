"""Qualification disc made with ``--subtitle-look`` (since 1.5.0): the project, the plan, the
numbers of the judge, and what it reads of a picture.

The look is a box behind the text (experimental), the thick outline, a low or a high margin, and a
yellow and larger English track; the German track, a PGS track of the video, is asked for the same
and must keep the pictures it has. What a player makes of any of it is only said as a sentence
("Not tried on a player yet"): nothing of it was tried. The judge itself, on the pictures that the
writer makes, is in ``test_qualification_subtitles_judge.py``; the options, the sheet and the
documents are in ``test_qualification_subtitles_sheet.py``; what needs ffmpeg is in
``tests/integration/test_qualification_subtitles.py``.
"""

from __future__ import annotations

import ast
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.pgs import palette
from bdstyler.bdmv.plan import compile_project
from bdstyler.core import qualification as q
from bdstyler.core import qualification_subtitles as looks
from bdstyler.core.subtitle_look import COLORS, MARGINS, subtitle_style
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_50,
    AudioMode,
    DiscSettings,
    EncodingMode,
    MenuMusic,
    Project,
    SubtitleColor,
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
    VideoFormat,
)
from bdstyler.subtitles import BOX_OPACITY

from .qualification_subtitles_support import FRAME, YELLOW_LARGE, Studio, looks_disc
from .qualification_support import make_sources, media, normalized
from .test_qualification_audio import four_tracks

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    return replace(make_sources(tmp_path), cadence=None)


def project_of(sources: q.QualificationSources, **options: Any) -> Project:
    return q.build_project(sources, **media(sources, FPS_23_976), **options)


# --------------------------------------------------------------------------- #
# The project of the disc
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("key", ["low", "high"])
class TestProject:
    def test_the_disc_has_the_box_the_thick_outline_and_the_margin(
        self, sources: q.QualificationSources, key: str
    ) -> None:
        disc = project_of(sources, subtitle_look=key).disc
        assert disc.subtitle_box is True
        assert disc.subtitle_outline is SubtitleOutline.THICK
        assert disc.subtitle_margin is {"low": SubtitleMargin.LOW, "high": SubtitleMargin.HIGH}[key]
        assert (disc.subtitle_size, disc.subtitle_color) == (
            SubtitleSize.NORMAL,
            SubtitleColor.WHITE,
        )
        assert disc.subtitle_font == ""

    def test_the_english_track_is_yellow_and_large_and_so_is_the_german_one_asked_to_be(
        self, sources: q.QualificationSources, key: str
    ) -> None:
        film, bonus = project_of(sources, subtitle_look=key).titles
        looked = [(track.color, track.size) for track in film.subtitle_tracks]
        assert looked == [
            (None, None), (SubtitleColor.YELLOW, SubtitleSize.LARGE),
            (SubtitleColor.YELLOW, SubtitleSize.LARGE),
        ]  # fmt: skip
        assert [track.enabled for track in film.subtitle_tracks] == [True, True, True]
        assert [(t.color, t.size) for t in bonus.subtitle_tracks] == [(None, None), (None, None)]

    def test_it_is_the_usual_disc_and_the_look_alone(
        self, sources: q.QualificationSources, key: str
    ) -> None:
        text = normalized(project_of(sources, subtitle_look=key))
        undone = (
            ('"subtitle_box": true', '"subtitle_box": false', 1),
            ('"subtitle_outline": "thick"', '"subtitle_outline": "normal"', 1),
            (f'"subtitle_margin": "{key}"', '"subtitle_margin": "normal"', 1),
            ('"color": "yellow"', '"color": null', 2),
            ('"size": "large"', '"size": null', 2),
        )
        for look, usual, count in undone:
            assert text.count(look) == count, look
            text = text.replace(look, usual)
        assert text == normalized(project_of(sources))

    def test_the_plan_announces_the_box_and_the_track_that_keeps_its_look(
        self, sources: q.QualificationSources, key: str
    ) -> None:
        plan = compile_project(project_of(sources, subtitle_look=key))
        codes = [warning.code for warning in plan.warnings]
        assert codes.count("disc.subtitle_box_experimental") == 1
        assert codes.count("title.subtitle_look_ignored") == 1
        ignored = next(w for w in plan.warnings if w.code == "title.subtitle_look_ignored")
        assert ignored.title_id == plan.titles[0].source_id and " 3 " in ignored.message

    def test_the_plan_gives_the_english_track_its_look_and_the_others_none(
        self, sources: q.QualificationSources, key: str
    ) -> None:
        film = compile_project(project_of(sources, subtitle_look=key)).titles[0]
        assert [(s.color, s.size) for s in film.subtitles] == [
            (None, None), (SubtitleColor.YELLOW, SubtitleSize.LARGE), (None, None),
        ]  # fmt: skip
        assert [s.rendered for s in film.subtitles] == [True, True, False]


class TestTheOtherDiscsStayWhatTheyWere:
    def test_the_option_is_off_by_default(self) -> None:
        assert q.build_project.__kwdefaults__["subtitle_look"] is None

    def test_the_option_left_out_changes_nothing(self, sources: q.QualificationSources) -> None:
        infos = media(sources, FPS_23_976)
        explicit = q.build_project(sources, **infos, subtitle_look=None)
        assert normalized(explicit) == normalized(q.build_project(sources, **infos))
        plan = compile_project(explicit)
        assert not [w for w in plan.warnings if w.code.startswith(("disc.subtitle", "title.sub"))]

    def test_an_unknown_look_is_refused_and_the_discs_are_listed(
        self, sources: q.QualificationSources
    ) -> None:
        with pytest.raises(ValueError, match="unknown look of the subtitles 'middle': the discs"):
            project_of(sources, subtitle_look="middle")
        with pytest.raises(ValueError, match="low, high"):
            looks.look_of("")


class TestTheLookIsTriedAlone:
    """The look goes with none of the other variants: each refusal is its own condition."""

    match = "a disc with the look of its subtitles set does not go with"

    def test_a_music_is_refused(self, sources: q.QualificationSources, tmp_path: Path) -> None:
        song = tmp_path / "musique.flac"
        song.write_bytes(b"fLaC")
        music = MenuMusic(path=song, duration_ms=q.FULL.music_seconds * 1000)
        with pytest.raises(ValueError, match=self.match):
            project_of(sources, subtitle_look="low", music=music)

    def test_an_interlaced_source_is_refused(
        self, sources: q.QualificationSources, tmp_path: Path
    ) -> None:
        made = replace(sources, interlaced=tmp_path / "entrelace.mkv")
        with pytest.raises(ValueError, match=self.match):
            project_of(made, subtitle_look="low")

    def test_a_copied_bonus_is_refused_in_every_format(
        self, sources: q.QualificationSources
    ) -> None:
        with pytest.raises(ValueError, match=self.match):
            project_of(sources, subtitle_look="low", copy_bonus=True)
        with pytest.raises(ValueError, match=self.match):
            project_of(sources, subtitle_look="low", copy_variant="720p50")

    def test_a_cadence_disc_is_refused(self, tmp_path: Path) -> None:
        twice = make_sources(tmp_path)
        infos = media(twice, FPS_25, FPS_50)
        with pytest.raises(ValueError, match=self.match):
            q.build_project(twice, **infos, cadence_rate=FPS_25, subtitle_look="low")

    def test_a_720p_disc_is_refused(self, sources: q.QualificationSources) -> None:
        with pytest.raises(ValueError, match=self.match):
            project_of(sources, subtitle_look="low", video_format=VideoFormat.HD_720)

    def test_a_kept_sound_is_refused(self, sources: q.QualificationSources) -> None:
        infos = four_tracks(sources)
        with pytest.raises(ValueError, match=self.match):
            q.build_project(sources, **infos, keep_audio=True, subtitle_look="low")

    def test_a_loudness_setting_is_refused(
        self, sources: q.QualificationSources, tmp_path: Path
    ) -> None:
        song = tmp_path / "musique.flac"
        song.write_bytes(b"fLaC")
        music = MenuMusic(path=song, duration_ms=q.FULL.music_seconds * 1000)
        with pytest.raises(ValueError, match=self.match):
            project_of(sources, subtitle_look="low", music=music, loudness=True)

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
            looks.configure(project, "low")

    def test_a_movie_without_its_three_subtitle_tracks_is_refused(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        del project.titles[0].subtitle_tracks[2]
        with pytest.raises(ValueError, match="needs a movie that has its three subtitle tracks"):
            looks.configure(project, "low")
        project.titles[0].subtitle_tracks.append(project.titles[0].subtitle_tracks[0])
        project.titles[0].subtitle_tracks.append(project.titles[0].subtitle_tracks[0])
        with pytest.raises(ValueError, match="three subtitle tracks"):
            looks.configure(project, "high")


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
    def test_the_two_discs_are_named_and_the_margin_that_each_asks_is_the_writers(self) -> None:
        assert looks.KEYS == ("low", "high") == tuple(looks.LOOKS)
        assert looks.look_of("low").margin is SubtitleMargin.LOW
        assert looks.look_of("high").margin is SubtitleMargin.HIGH

    @pytest.mark.parametrize("key", ["low", "high"])
    def test_the_gap_that_it_expects_is_the_margin_of_the_writer_but_written_out_here(
        self, key: str
    ) -> None:
        look = looks.look_of(key)
        assert look.gap == MARGINS[look.margin]
        assert subtitle_style(DiscSettings(subtitle_margin=look.margin)).margin_bottom == look.gap
        assert subtitle_style(DiscSettings(subtitle_margin=look.margin)).margin_top == look.gap
        assert {"low": 60, "high": 120}[key] == look.gap  # a literal, not a lookup

    def test_the_black_of_the_box_is_the_entry_9_of_the_palette_that_the_writer_makes(self) -> None:
        assert looks.BOX_ALPHA == BOX_OPACITY == 153
        entry = palette("#FFFFFF", "#000000")[9]
        assert entry == (9, looks.BLACK_Y, looks.BLACK_C, looks.BLACK_C, looks.BOX_ALPHA)
        assert palette("#FFE600", "#000000")[9] == entry  # the color of the letters moves it not

    def test_white_and_yellow_letters_are_on_the_two_sides_of_the_colour_thresholds(self) -> None:
        light = {
            color: palette(fill, "#000000")[-1] for color, fill in COLORS.items()
        }  # the opaque letter entry: (index, Y, Cr, Cb, opacity)
        assert light[SubtitleColor.WHITE][3] >= looks.WHITE_CB
        assert light[SubtitleColor.YELLOW][3] <= looks.YELLOW_CB
        assert light[SubtitleColor.YELLOW][3] < looks.YELLOW_CB / 2  # far from it: 24 against 60
        assert light[SubtitleColor.WHITE][1] >= looks.LIGHT and light[SubtitleColor.WHITE][4] == 255
        assert looks.BLACK_Y <= looks.DARK < looks.LIGHT

    def test_the_title_safe_area_is_five_percent_of_the_height(self) -> None:
        assert looks.SAFE_AREA == 0.05 and round(looks.SAFE_AREA * looks.FRAME[1]) == 54
        assert looks.FRAME == FRAME
        assert looks.look_of("low").gap > round(looks.SAFE_AREA * looks.FRAME[1])

    def test_the_tracks_are_the_pids_of_the_movie_and_the_look_asks_the_last_two(self) -> None:
        assert looks.TRACKS == ((0x1200, "FR"), (0x1201, "EN"), (0x1202, "DE"))
        assert (looks.ENGLISH, looks.GERMAN) == (1, 2)

    def test_the_module_shares_no_code_with_the_writer_that_it_judges(self) -> None:
        names = imported(ROOT / "src" / "bdstyler" / "core" / "qualification_subtitles.py")
        assert {name for name in names if name.startswith("bdstyler")} == {"bdstyler.models"}
        assert not {
            name for name in names if name.split(".")[0] in {"bdmvkit", "PySide6", "ffmpeg"}
        }

    def test_the_modules_stay_short_enough_to_read(self) -> None:
        for path in (
            ROOT / "src" / "bdstyler" / "core" / "qualification_subtitles.py",
            ROOT / "tools" / "qualification_subtitles.py",
        ):
            assert len(path.read_text(encoding="utf-8").splitlines()) < 450, path.name
        core = ROOT / "src" / "bdstyler" / "core" / "qualification.py"
        assert len(core.read_text(encoding="utf-8").splitlines()) < 610  # --popup took 10


# --------------------------------------------------------------------------- #
# What is read of a picture
# --------------------------------------------------------------------------- #
#: Entries (Y, Cr, Cb, opacity) of a made-up palette: transparent, the box, black at an opacity
#: next to the box's, the opaque black of an outline, grey and white and yellow letters.
ENTRIES = {
    0: (16, 128, 128, 0),
    1: (16, 128, 128, 153),
    2: (16, 128, 128, 152),
    3: (16, 128, 128, 154),
    4: (16, 128, 128, 255),
    5: (60, 128, 128, 255),
    6: (235, 128, 128, 255),
    7: (204, 150, 24, 255),
    8: (235, 128, 128, 120),
    9: (17, 129, 128, 153),
}


def decoded(*pictures: tuple[int, int, int, int, bytes], palette_: Any = ENTRIES) -> Any:
    return [(0, [], {}), (90_000, list(pictures), palette_), (180_000, [], {})]


class TestRead:
    def test_what_the_pixels_are_is_counted_by_the_palette_entry_they_name(self) -> None:
        pixels = bytes([0, 1, 1, 4, 4, 4, 6, 6, 5, 5])  # 10 pixels
        read = looks.read(decoded((10, 20, 5, 2, pixels)))
        assert read.shots == (looks.Shot(10, 20, 5, 2, 0.2, 3, 2),)
        assert read.fill == (235, 128, 128)

    def test_only_the_black_at_exactly_the_opacity_of_the_box_is_the_box(self) -> None:
        pixels = bytes([1, 2, 3, 9])  # the box, a hair less opaque, a hair more, another black
        (shot,) = looks.read(decoded((0, 0, 2, 2, pixels))).shots
        assert shot.box == 0.25 and shot.black == 0

    def test_the_opaque_black_is_the_outline_and_the_opaque_light_the_letters(self) -> None:
        (shot,) = looks.read(decoded((0, 0, 4, 1, bytes([4, 4, 6, 7])))).shots
        assert (shot.black, shot.light) == (2, 2)

    def test_a_grey_or_a_translucent_pixel_is_neither(self) -> None:
        # Y 60 is between the dark and the light thresholds; the 8th entry is not opaque
        (shot,) = looks.read(decoded((0, 0, 4, 1, bytes([5, 8, 0, 0])))).shots
        assert (shot.black, shot.light, shot.box) == (0, 0, 0)

    def test_the_colour_of_the_letters_is_the_lightest_opaque_entry_that_is_used(self) -> None:
        assert looks.read(decoded((0, 0, 2, 2, bytes([4, 6, 7, 5])))).fill == (235, 128, 128)
        assert looks.read(decoded((0, 0, 2, 2, bytes([4, 4, 7, 5])))).fill == (204, 150, 24)

    def test_an_entry_that_no_pixel_uses_is_not_the_colour_of_the_letters(self) -> None:
        assert looks.read(decoded((0, 0, 2, 2, bytes([4, 4, 4, 5])))).fill == (60, 128, 128)
        # the white entry is in the palette of every stream, used or not
        assert looks.read(decoded((0, 0, 2, 2, bytes([4, 4, 4, 4])))).fill == (16, 128, 128)

    def test_a_picture_without_letters_has_the_black_of_its_outline_for_colour(self) -> None:
        assert looks.read(decoded((0, 0, 2, 2, bytes([1, 1, 0, 0])))).fill is None

    def test_an_index_that_the_palette_does_not_have_is_transparent(self) -> None:
        (shot,) = looks.read(decoded((0, 0, 2, 1, bytes([200, 201])))).shots
        assert (shot.box, shot.black, shot.light) == (0, 0, 0)

    def test_the_compositions_that_clear_the_screen_have_no_picture(self) -> None:
        read = looks.read([(0, [], {}), (1, [], dict(ENTRIES))])
        assert read == looks.Reading((), None)

    def test_every_picture_of_every_composition_is_read_with_its_own_palette(self) -> None:
        other = {**ENTRIES, 4: (16, 128, 128, 255), 6: (235, 128, 100, 255)}
        found = looks.read(
            [
                (0, [(1, 2, 2, 1, bytes([4, 6]))], dict(ENTRIES)),
                (1, [(3, 4, 2, 1, bytes([4, 6]))], other),
            ]
        )
        assert [(s.x, s.y) for s in found.shots] == [(1, 2), (3, 4)]
        assert found.fill == (235, 128, 128)  # the first of the two lightest entries, kept

    def test_a_picture_read_from_a_stream_that_the_writer_made(self, bundled_fonts: Path) -> None:
        studio = Studio(bundled_fonts)
        fr, _, _ = studio.tracks(looks_disc("low"), YELLOW_LARGE)
        assert len(fr.shots) == 4 and fr.fill == (235, 128, 128)
        assert all(shot.width * shot.height > 0 for shot in fr.shots)


def test_the_module_exports_what_the_tool_and_the_tests_use() -> None:
    assert set(looks.__all__) >= {
        "FRAME", "KEYS", "LOOKS", "TRACKS", "Look", "Reading", "Shot", "Verdict",
        "configure", "judge", "look_of", "read",
    }  # fmt: skip
