"""Qualification disc whose sounds sit at very different levels (``--loudness``): the project, the
plan, the levels, the judges of ``tools/qualification_loudness.py`` fed with readings that the
tests make up, and the checklist N of ``docs/QUALIFICATION.md``.

The disc has the setting that brings every sound it encodes to -23 LUFS on (``normalize_loudness``,
since 1.3.0). What a player makes of it is only said as a sentence ("Not tried on a player yet"):
nothing of it was tried. What needs ffmpeg is in
``tests/integration/test_qualification_loudness.py``.
"""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.bdmv import loudness as writer
from bdstyler.bdmv.plan import DiscPlan, compile_project
from bdstyler.core import qualification as q
from bdstyler.core import qualification_loudness as levels
from bdstyler.core.project_io import project_to_dict
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_50,
    Issue,
    MenuMusic,
    Project,
    Severity,
    VideoFormat,
)

from .qualification_support import load_tool, make_sources, media, normalized

ROOT = Path(__file__).resolve().parents[2]
GRID = ROOT / "docs" / "QUALIFICATION.md"
TOOLS = ROOT / "tools"
ANNOUNCED = "title.audio_reencoded_loudness"


@pytest.fixture
def loud(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/qualification_loudness.py``, loaded by its path; nothing stays in ``sys.modules``."""
    yield from load_tool(monkeypatch, "qualification_loudness.py")


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    return replace(make_sources(tmp_path), cadence=None)


@pytest.fixture
def song(tmp_path: Path) -> MenuMusic:
    path = tmp_path / "musique.flac"
    path.write_bytes(b"fLaC")
    return MenuMusic(path=path, duration_ms=q.FULL.music_seconds * 1000)


def project_of(sources: q.QualificationSources, song: MenuMusic | None, **options: Any) -> Project:
    return q.build_project(sources, **media(sources, FPS_23_976), music=song, **options)


@pytest.fixture
def plan(sources: q.QualificationSources, song: MenuMusic) -> DiscPlan:
    return compile_project(project_of(sources, song, loudness=True))


@pytest.fixture
def silent_plan(sources: q.QualificationSources, song: MenuMusic) -> DiscPlan:
    """The same disc, its setting off: what the disc does when the writer ignores the switch."""
    return compile_project(project_of(sources, song, loudness=False))


# --------------------------------------------------------------------------- #
# The project of the disc
# --------------------------------------------------------------------------- #
class TestProject:
    def test_the_setting_is_on_and_the_main_menu_plays_the_music(
        self, sources: q.QualificationSources, song: MenuMusic
    ) -> None:
        project = project_of(sources, song, loudness=True)
        assert project.disc.normalize_loudness is True
        assert project.menus[0].music == song
        assert [menu.music for menu in project.menus[1:]] == [None, None]

    def test_it_is_the_disc_of_the_music_and_the_setting_alone(
        self, sources: q.QualificationSources, song: MenuMusic
    ) -> None:
        asked = project_to_dict(project_of(sources, song, loudness=True))
        plain = project_to_dict(project_of(sources, song))
        assert asked["project"]["disc"].pop("normalize_loudness") is True
        assert plain["project"]["disc"].pop("normalize_loudness") is False
        assert normalized(project_of(sources, song, loudness=True)).replace(
            '"normalize_loudness": true', '"normalize_loudness": false'
        ) == normalized(project_of(sources, song))
        assert asked["schema_version"] == plain["schema_version"] == Project.SCHEMA_VERSION

    def test_the_titles_keep_the_sound_that_they_always_had(
        self, sources: q.QualificationSources, song: MenuMusic
    ) -> None:
        film, bonus = project_of(sources, song, loudness=True).titles
        modes = [track.audio_mode.value for track in film.audio_tracks + bonus.audio_tracks]
        assert modes == ["auto"] * 3

    def test_the_option_is_off_by_default(self) -> None:
        assert q.build_project.__kwdefaults__["loudness"] is False

    def test_the_option_left_out_changes_nothing_in_any_variant(
        self, sources: q.QualificationSources, song: MenuMusic
    ) -> None:
        for options in ({}, {"music": song}, {"stamp": "fabriqué le 03/12"}):
            infos = media(sources, FPS_23_976)
            explicit = q.build_project(sources, **infos, **options, loudness=False)
            default = q.build_project(sources, **infos, **options)
            assert normalized(explicit) == normalized(default), options
            assert explicit.disc.normalize_loudness is False

    def test_the_plan_announces_the_setting_and_the_music_gets_none_of_the_other_discs(
        self, plan: DiscPlan, silent_plan: DiscPlan
    ) -> None:
        assert plan.normalize_loudness is True and silent_plan.normalize_loudness is False
        assert [m.music is not None for m in plan.menus] == [True, False, False]

    def test_the_plan_encodes_again_the_two_copied_tracks_and_says_so(
        self, plan: DiscPlan, silent_plan: DiscPlan
    ) -> None:
        film, bonus = plan.titles
        assert [(a.codec, a.copy) for a in film.audio] == [("ac3", False), ("ac3", False)]
        assert [(a.codec, a.copy) for a in bonus.audio] == [("ac3", False)]
        assert [(a.codec, a.copy) for t in silent_plan.titles for a in t.audio] == [
            ("ac3", True), ("ac3", False), ("ac3", True),
        ]  # fmt: skip
        assert [w.code for w in silent_plan.warnings].count(ANNOUNCED) == 0
        assert [w.code for w in plan.warnings].count(ANNOUNCED) == 2

    def test_the_disc_without_its_music_is_refused(self, sources: q.QualificationSources) -> None:
        with pytest.raises(ValueError, match="loudness needs the music of the main menu"):
            project_of(sources, None, loudness=True)

    def test_a_720p_disc_does_not_take_it(
        self, sources: q.QualificationSources, song: MenuMusic
    ) -> None:
        with pytest.raises(ValueError, match="does not go with"):
            project_of(sources, song, loudness=True, video_format=VideoFormat.HD_720)

    def test_a_copy_and_an_interlaced_source_are_refused_by_its_own_rule(
        self, sources: q.QualificationSources, song: MenuMusic, tmp_path: Path
    ) -> None:
        match = "a disc with its loudness set does not go with"
        with pytest.raises(ValueError, match=match):
            project_of(sources, song, loudness=True, copy_bonus=True)
        made = replace(sources, interlaced=tmp_path / "entrelace.mkv")
        with pytest.raises(ValueError, match=match):
            project_of(made, song, loudness=True)

    def test_a_cadence_disc_does_not_take_it_either(self, song: MenuMusic, tmp_path: Path) -> None:
        twice = replace(make_sources(tmp_path), cadence=tmp_path / "cadence.mkv")
        infos = media(twice, FPS_25, FPS_50)
        with pytest.raises(ValueError, match="does not go with"):
            q.build_project(twice, **infos, music=song, cadence_rate=FPS_25, loudness=True)


# --------------------------------------------------------------------------- #
# The levels
# --------------------------------------------------------------------------- #
class TestLevels:
    def test_the_sources_are_far_apart_and_far_from_the_target(self, loud: ModuleType) -> None:
        found = levels.LOUDNESS_LEVELS
        assert levels.SourceLevels._fields == ("film_french", "film_english", "bonus", "music")
        assert found.spread >= loud.SPREAD
        for name, value in found._asdict().items():
            assert abs(value - loud.TARGET) >= 3.0, name  # where the judge allows 1
            assert abs(value - loud.TARGET) > 2 * loud.TOLERANCE, name

    def test_the_levels_are_on_both_sides_of_the_target(self, loud: ModuleType) -> None:
        values = levels.LOUDNESS_LEVELS
        assert min(values) < loud.TARGET < max(values)
        assert values.film_french < values.film_english < values.bonus < values.music

    def test_a_spread_is_the_loudest_minus_the_quietest(self) -> None:
        assert levels.SourceLevels(-40.0, -30.0, -20.0, -10.0).spread == 30.0
        assert levels.SourceLevels(-20.0, -20.0, -20.0, -20.0).spread == 0.0
        assert set(levels.__all__) == {"LOUDNESS_LEVELS", "SourceLevels"}

    def test_the_module_imports_nothing_of_the_writer(self) -> None:
        path = ROOT / "src" / "bdstyler" / "core" / "qualification_loudness.py"
        assert {name.split(".")[0] for name in imported(path)} <= {"__future__", "typing"}


# --------------------------------------------------------------------------- #
# The tool's own numbers
# --------------------------------------------------------------------------- #
def imported(path: Path) -> set[str]:
    """The modules that a file imports, by their full names."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            found.add(node.module)
            found |= {f"{node.module}.{alias.name}" for alias in node.names}
    return found


class TestConstants:
    def test_the_target_is_the_one_of_the_writer_but_written_out_in_the_tool(
        self, loud: ModuleType
    ) -> None:
        assert loud.TARGET == writer.TARGET_I == -23.0
        source = (TOOLS / "qualification_loudness.py").read_text(encoding="utf-8")
        assert re.search(r"^TARGET = -23\.0$", source, re.MULTILINE)  # a literal, not an import

    def test_the_judge_is_stricter_than_the_writer_and_not_more_than_a_tolerance(
        self, loud: ModuleType
    ) -> None:
        assert loud.TOLERANCE == 1.0
        assert writer.TARGET_TP <= loud.PEAK_CEILING < 0  # the writer keeps 2 dB, the judge 1
        assert loud.PEAK_CEILING == -1.0
        assert loud.TOLERANCE > writer.NOTICE_LU  # the AC-3 encoder's tenths do not fail it
        assert loud.SPREAD == 10.0 <= levels.LOUDNESS_LEVELS.spread

    def test_the_tool_shares_no_code_with_the_writer_that_it_judges(self) -> None:
        names = imported(TOOLS / "qualification_loudness.py")
        assert {n for n in names if "loudness" in n} == {
            "bdstyler.core.qualification_loudness",
            "bdstyler.core.qualification_loudness.LOUDNESS_LEVELS",
        }
        assert not {n for n in names if n.startswith("bdstyler.encoders")}
        assert not {n for n in names if n.startswith("bdstyler.bdmv.") and n != "bdstyler.bdmv.plan"
                    and not n.startswith("bdstyler.bdmv.plan.")}  # fmt: skip

    def test_the_markers_of_the_sheet_are_those_of_the_grid(self, loud: ModuleType) -> None:
        assert (loud.START, loud.END) == ("<!-- loudness -->", "<!-- /loudness -->")
        text = GRID.read_text(encoding="utf-8")
        assert text.count(loud.START) == text.count(loud.END) == 1

    def test_the_code_of_the_warning_is_the_plan_s(self, loud: ModuleType, plan: DiscPlan) -> None:
        assert loud.ANNOUNCED == ANNOUNCED
        assert {w.code for w in plan.warnings if "loudness" in w.code} == {ANNOUNCED}

    def test_the_banner_of_the_sheet(self, loud: ModuleType) -> None:
        text = " ".join(loud.banner())
        for wanted in ("`--loudness`", "not tried on a player yet", "-23 LUFS", "checklist N"):
            assert wanted in text, wanted
        assert loud.banner()[-1] == ""  # a blank line before what follows

    def test_the_module_is_short_enough_to_read(self) -> None:
        for path in (
            TOOLS / "qualification_loudness.py",
            ROOT / "src" / "bdstyler" / "core" / "qualification_loudness.py",
        ):
            assert len(path.read_text(encoding="utf-8").splitlines()) < 450, path.name
        core = ROOT / "src" / "bdstyler" / "core" / "qualification.py"
        assert len(core.read_text(encoding="utf-8").splitlines()) < 610  # --popup took 10


# --------------------------------------------------------------------------- #
# The meter's reading
# --------------------------------------------------------------------------- #
SUMMARY = """\
[Parsed_ebur128_0 @ 0x55d2c0a3c0c0] Summary:

  Integrated loudness:
    I:         -23.1 LUFS
    Threshold: -33.1 LUFS

  Loudness range:
    LRA:         1.6 LU
    Threshold: -43.1 LUFS
    LRA low:   -24.0 LUFS
    LRA high:  -22.4 LUFS

  True peak:
    Peak:      -22.0 dBFS
"""
RUNNING = (
    "[Parsed_ebur128_0 @ 0x55d2c0a3c0c0] t: 0.4  TARGET:-23 LUFS    M: -12.0 S: -70.0     "
    "I: -15.0 LUFS       LRA:   0.0 LU  FTPK: -5.0 -5.0 dBFS  TPK: -5.0 -5.0 dBFS\n"
)


class TestSummary:
    def test_a_summary_is_read(self, loud: ModuleType) -> None:
        reading = loud.parse_summary("size=N/A time=00:00:10\n" + SUMMARY)
        assert tuple(reading) == (-23.1, 1.6, -22.0)
        assert reading.integrated == -23.1 and reading.lra == 1.6 and reading.peak == -22.0

    def test_the_lines_before_the_summary_are_not_read(self, loud: ModuleType) -> None:
        reading = loud.parse_summary(RUNNING + SUMMARY)
        assert tuple(reading) == (-23.1, 1.6, -22.0)

    def test_the_lines_after_the_summary_are_not_the_summary(self, loud: ModuleType) -> None:
        reading = loud.parse_summary(SUMMARY + "video:0kB audio:1875kB\n")
        assert tuple(reading) == (-23.1, 1.6, -22.0)

    def test_the_last_of_two_summaries_is_the_one_that_counts(self, loud: ModuleType) -> None:
        second = SUMMARY.replace("-23.1", "-30.5").replace("-22.0 dBFS", "-9.5 dBFS")
        assert tuple(loud.parse_summary(SUMMARY + second)) == (-30.5, 1.6, -9.5)

    def test_a_silence_reads_as_the_floor_and_a_peak_that_is_not_there(
        self, loud: ModuleType
    ) -> None:
        silent = (
            SUMMARY.replace("-23.1 LUFS", "-70.0 LUFS")
            .replace("-22.0 dBFS", "-inf dBFS")
            .replace("1.6 LU", "0.0 LU")
        )
        reading = loud.parse_summary(silent)
        assert reading.integrated == -70.0 and reading.lra == 0.0
        assert reading.peak == float("-inf")
        assert not loud.level_check("x", reading).ok

    def test_a_positive_number_and_an_integer_are_numbers_too(self, loud: ModuleType) -> None:
        text = SUMMARY.replace("-22.0 dBFS", "0.3 dBFS").replace("-23.1 LUFS", "-23 LUFS")
        assert tuple(loud.parse_summary(text)) == (-23.0, 1.6, 0.3)

    @pytest.mark.parametrize(
        "text",
        [
            "",
            "nothing at all",
            RUNNING,  # a running line is not a summary
            "Summary:\n",
            SUMMARY.replace("Summary:", "Details:"),  # three good lines under no summary
            SUMMARY.replace("    I:         -23.1 LUFS\n", ""),
            SUMMARY.replace("    LRA:         1.6 LU\n", ""),
            SUMMARY.replace("    Peak:      -22.0 dBFS\n", ""),
            SUMMARY.replace("-23.1 LUFS", "abc LUFS"),
        ],
    )
    def test_what_is_not_a_complete_summary_is_not_read(self, loud: ModuleType, text: str) -> None:
        assert loud.parse_summary(text) is None

    def test_the_text_of_a_reading(self, loud: ModuleType) -> None:
        assert loud.Reading(-23.04, 1.55, -22.0).text == "I -23.0 LUFS, LRA 1.6 LU, peak -22.0 dBFS"

    def test_the_arguments_that_ffmpeg_is_given_for_a_clip_and_for_a_source(
        self, loud: ModuleType
    ) -> None:
        assert loud.clip_sound(Path("00001.m2ts"), 0x1101) == [
            "-i", "00001.m2ts", "-map", "0:#0x1101",
        ]  # fmt: skip
        assert loud.source_sound(Path("film.mkv"), 1) == ["-i", "film.mkv", "-map", "0:a:1"]


# --------------------------------------------------------------------------- #
# One sound judged
# --------------------------------------------------------------------------- #
class TestLevelCheck:
    @pytest.mark.parametrize(
        ("integrated", "peak", "ok"),
        [
            (-23.0, -10.0, True),
            (-22.5, -10.0, True),
            (-23.4, -10.0, True),
            (-22.0, -10.0, True),  # the edge of the tolerance, above
            (-24.0, -10.0, True),  # and below
            (-21.9, -10.0, False),
            (-24.1, -10.0, False),
            (-35.0, -10.0, False),  # the source that nothing touched
            (-12.3, -10.0, False),
            (-70.0, -10.0, False),
            (-23.0, -1.0, True),  # the highest peak
            (-23.0, -0.9, False),
            (-23.0, -0.5, False),
            (-23.0, 0.3, False),
            (-24.1, -0.5, False),
        ],
    )
    def test_the_level_and_the_peak(
        self, loud: ModuleType, integrated: float, peak: float, ok: bool
    ) -> None:
        check = loud.level_check("a sound", loud.Reading(integrated, 1.0, peak))
        assert check.ok is ok
        assert check.name == "a sound" and f"I {integrated:.1f} LUFS" in check.detail

    def test_a_sound_that_cannot_be_read_fails_and_says_why(self, loud: ModuleType) -> None:
        check = loud.level_check("a sound", None, "no such stream")
        assert not check.ok and check.detail == "no such stream"
        assert loud.level_check("a sound", None).detail == "no reading"


# --------------------------------------------------------------------------- #
# Every sound of the disc
# --------------------------------------------------------------------------- #
Readings = dict[tuple[str, int], Any]


def meter_of(loud: ModuleType, readings: Readings) -> Callable[[list[str]], Any]:
    """A meter that reads what ``readings`` says of each ``(clip, PID)`` that it is given."""

    def measure(source: list[str]) -> Any:
        assert source[0] == "-i" and source[2] == "-map", source
        key = (Path(source[1]).name, int(source[3].split("#")[1], 16))
        if key not in readings:
            raise loud.QualificationError(f"no stream {key[1]:#x} in {key[0]}")
        return readings[key]

    return measure


def at(loud: ModuleType, integrated: float = -23.0, peak: float = -12.0) -> Any:
    return loud.Reading(integrated, 1.0, peak)


def every_sound(loud: ModuleType, **changes: Any) -> Readings:
    """What a disc that did its work reads: every sound at the target; ``changes``: by
    ``clip_pid`` (``"00001_1100"``), another reading.
    """
    found: Readings = {
        ("00001.m2ts", 0x1100): at(loud),
        ("00001.m2ts", 0x1101): at(loud),
        ("00002.m2ts", 0x1100): at(loud),
        ("00003.m2ts", 0x1100): at(loud),
    }
    for key, reading in changes.items():
        clip, pid = key.split("_")
        found[(f"{clip}.m2ts", int(pid, 16))] = reading
    return found


class TestSounds:
    def test_the_sounds_of_the_disc_are_those_of_its_titles_and_of_its_music(
        self, loud: ModuleType, plan: DiscPlan
    ) -> None:
        found = [(s.clip, s.name, s.pids) for s in loud.sounds_of(plan)]
        assert found == [
            ("00001.m2ts", q.FILM_NAME, (0x1100, 0x1101)),
            ("00002.m2ts", q.BONUS_NAME, (0x1100,)),
            ("00003.m2ts", plan.menus[0].name, (0x1100,)),
        ]

    def test_the_menus_without_music_have_no_sound_to_read(
        self, loud: ModuleType, silent_plan: DiscPlan, sources: q.QualificationSources
    ) -> None:
        without = compile_project(project_of(sources, None))
        assert [s.clip for s in loud.sounds_of(without)] == ["00001.m2ts", "00002.m2ts"]
        assert [s.clip for s in loud.sounds_of(silent_plan)][-1] == "00003.m2ts"

    def test_a_title_with_more_tracks_has_more_pids(self, loud: ModuleType, plan: DiscPlan) -> None:
        film = replace(plan.titles[0], audio=(*plan.titles[0].audio, plan.titles[0].audio[0]))
        found = loud.sounds_of(replace(plan, titles=(film, *plan.titles[1:])))
        assert found[0].pids == (0x1100, 0x1101, 0x1102)
        assert found[1].clip == "00002.m2ts" and found[2].clip == "00003.m2ts"


class TestCheckLevels:
    def test_every_sound_at_the_target_passes(self, loud: ModuleType, plan: DiscPlan) -> None:
        checks = loud.check_levels(plan, Path("stream"), meter_of(loud, every_sound(loud)))
        assert len(checks) == 4 and all(c.ok for c in checks), [c.detail for c in checks]
        names = " | ".join(c.name for c in checks)
        for wanted in (
            f"00001.m2ts ({q.FILM_NAME}): sound 1 (PID 0x1100) at -23 LUFS ±1",
            "sound 2 (PID 0x1101)",
            f"00002.m2ts ({q.BONUS_NAME}): sound 1",
            f"00003.m2ts ({plan.menus[0].name}): sound 1",
            "true peak under -1 dBFS",
        ):
            assert wanted in names, wanted

    @pytest.mark.parametrize(
        ("key", "position"),
        [("00001_1100", 0), ("00001_1101", 1), ("00002_1100", 2), ("00003_1100", 3)],
    )
    def test_each_sound_that_is_off_fails_alone(
        self, loud: ModuleType, plan: DiscPlan, key: str, position: int
    ) -> None:
        wrong = every_sound(loud, **{key: at(loud, -24.1)})
        checks = loud.check_levels(plan, Path("."), meter_of(loud, wrong))
        assert [c.ok for c in checks] == [k != position for k in range(4)]

    def test_a_peak_that_is_too_high_fails_the_sound(
        self, loud: ModuleType, plan: DiscPlan
    ) -> None:
        wrong = every_sound(loud, **{"00001_1101": at(loud, -23.0, -0.5)})
        checks = loud.check_levels(plan, Path("."), meter_of(loud, wrong))
        assert [c.ok for c in checks] == [True, False, True, True]
        assert "peak -0.5 dBFS" in checks[1].detail

    def test_a_clip_without_the_stream_fails_that_sound_only_and_says_why(
        self, loud: ModuleType, plan: DiscPlan
    ) -> None:
        readings = every_sound(loud)
        del readings[("00001.m2ts", 0x1101)]
        checks = loud.check_levels(plan, Path("."), meter_of(loud, readings))
        assert [c.ok for c in checks] == [True, False, True, True]
        assert "no stream 0x1101 in 00001.m2ts" in checks[1].detail

    def test_the_clips_are_read_in_the_folder_that_it_is_given(
        self, loud: ModuleType, plan: DiscPlan
    ) -> None:
        seen: list[str] = []

        def measure(source: list[str]) -> Any:
            seen.append(source[1])
            return at(loud)

        loud.check_levels(plan, Path("some") / "STREAM", measure)
        assert seen == [str(Path("some") / "STREAM" / name) for name in (
            "00001.m2ts", "00001.m2ts", "00002.m2ts", "00003.m2ts",
        )]  # fmt: skip

    def test_a_disc_that_did_not_do_its_work_fails_every_sound(
        self, loud: ModuleType, plan: DiscPlan
    ) -> None:
        found = levels.LOUDNESS_LEVELS
        untouched = {
            ("00001.m2ts", 0x1100): at(loud, found.film_french),
            ("00001.m2ts", 0x1101): at(loud, found.film_english),
            ("00002.m2ts", 0x1100): at(loud, found.bonus),
            ("00003.m2ts", 0x1100): at(loud, found.music),
        }
        checks = loud.check_levels(plan, Path("."), meter_of(loud, untouched))
        assert [c.ok for c in checks] == [False] * 4


class TestCheckSources:
    def sources_at(self, loud: ModuleType, *values: float) -> tuple[list[Any], Any]:
        named = [(f"s{k}", ["-i", f"s{k}"]) for k in range(len(values))]
        found = {f"s{k}": value for k, value in enumerate(values)}
        return named, lambda source: at(loud, found[source[1]])

    def test_sources_far_apart_pass_and_the_detail_says_where_they_are(
        self, loud: ModuleType
    ) -> None:
        named, measure = self.sources_at(loud, -35.0, -30.0, -20.0, -12.3)
        check = loud.check_sources(named, measure)
        assert check.ok and "22.7 LU apart" in check.detail
        assert "s0 -35.0" in check.detail and "s3 -12.3" in check.detail

    @pytest.mark.parametrize(
        ("values", "ok"),
        [((-35.0, -25.0), True), ((-35.0, -25.1), False), ((-23.0, -23.0, -23.0), False),
         ((-20.0, -35.0, -30.0), True), ((-12.0, -21.9), False), ((-12.0, -22.0), True)],
    )  # fmt: skip
    def test_the_spread_is_at_least_ten(
        self, loud: ModuleType, values: tuple[float, ...], ok: bool
    ) -> None:
        named, measure = self.sources_at(loud, *values)
        assert loud.check_sources(named, measure).ok is ok

    def test_a_source_that_cannot_be_read_fails_the_check(self, loud: ModuleType) -> None:
        def measure(source: list[str]) -> Any:
            raise loud.QualificationError("ffmpeg cannot read the sound: no such file")

        check = loud.check_sources([("film", ["-i", "film.mkv"])], measure)
        assert not check.ok and "no such file" in check.detail


# --------------------------------------------------------------------------- #
# What the plan announces
# --------------------------------------------------------------------------- #
class TestAnnounced:
    def test_one_warning_for_the_movie_and_one_for_the_bonus(
        self, loud: ModuleType, plan: DiscPlan
    ) -> None:
        check = loud.check_announced(plan)
        assert check.ok and check.detail == f"{q.FILM_NAME}: 1, {q.BONUS_NAME}: 1"

    def test_a_plan_whose_setting_is_off_announces_nothing(
        self, loud: ModuleType, silent_plan: DiscPlan
    ) -> None:
        check = loud.check_announced(silent_plan)
        assert not check.ok and check.detail == "no warning"

    def test_a_warning_twice_for_a_title_fails(self, loud: ModuleType, plan: DiscPlan) -> None:
        twice = next(w for w in plan.warnings if w.code == ANNOUNCED)
        wrong = replace(plan, warnings=(*plan.warnings, twice))
        assert not loud.check_announced(wrong).ok

    def test_a_missing_warning_fails(self, loud: ModuleType, plan: DiscPlan) -> None:
        kept = tuple(w for w in plan.warnings if w.code != ANNOUNCED)
        film = next(w for w in plan.warnings if w.code == ANNOUNCED)
        assert not loud.check_announced(replace(plan, warnings=kept)).ok
        assert not loud.check_announced(replace(plan, warnings=(*kept, film))).ok

    def test_a_warning_of_another_kind_or_for_another_title_is_not_the_one(
        self, loud: ModuleType, plan: DiscPlan
    ) -> None:
        film = plan.titles[0]
        other = Issue(Severity.WARNING, "title.audio_not_normalized", "x", title_id=film.source_id)
        assert loud.check_announced(replace(plan, warnings=(*plan.warnings, other))).ok
        elsewhere = Issue(Severity.WARNING, ANNOUNCED, "x", title_id="nobody")
        assert not loud.check_announced(replace(plan, warnings=(*plan.warnings, elsewhere))).ok
        nowhere = Issue(Severity.WARNING, ANNOUNCED, "x")
        assert not loud.check_announced(replace(plan, warnings=(*plan.warnings, nowhere))).ok


# --------------------------------------------------------------------------- #
# The lengths
# --------------------------------------------------------------------------- #
def lengths_of(**clips: dict[str, tuple[str, float]]) -> Callable[[Path], Any]:
    def found(clip: Path) -> dict[str, tuple[str, float]]:
        return clips[clip.stem]

    return found


def usual(
    picture: float = 40.04, sound: float = 40.06, *, sounds: int = 2
) -> dict[str, tuple[str, float]]:
    found = {"0x1011": ("video", picture)}
    found.update({f"0x{0x1100 + k:04x}": ("audio", sound) for k in range(sounds)})
    return found


class TestCheckLengths:
    @staticmethod
    def full(**changes: Any) -> Callable[[Path], Any]:
        clips = {
            "00001": usual(),
            "00002": usual(20.02, 20.00, sounds=1),
            "00003": usual(12.01, 11.94, sounds=1),
        }
        clips.update(changes)
        return lengths_of(**clips)

    def test_sounds_as_long_as_their_picture_pass(self, loud: ModuleType, plan: DiscPlan) -> None:
        checks = loud.check_lengths(plan, Path("."), self.full())
        assert len(checks) == 3 and all(c.ok for c in checks), [c.detail for c in checks]
        assert checks[0].detail == "picture 40.04 s; sound 40.06 s, 40.06 s"
        assert checks[0].name == f"00001.m2ts ({q.FILM_NAME}): no sound shorter than the picture"

    def test_a_sound_a_little_shorter_is_within_the_margin(
        self, loud: ModuleType, plan: DiscPlan
    ) -> None:
        clips = {"00001": usual(40.00, 39.86)}
        assert loud.check_lengths(plan, Path("."), self.full(**clips))[0].ok
        clips = {"00001": usual(40.00, 39.84)}
        assert not loud.check_lengths(plan, Path("."), self.full(**clips))[0].ok
        # a source whose picture starts after its sound: the lengths measured on its disc
        clips = {"00001": usual(40.08, 39.97)}
        assert loud.check_lengths(plan, Path("."), self.full(**clips))[0].ok

    def test_one_short_sound_among_the_others_fails_its_clip_only(
        self, loud: ModuleType, plan: DiscPlan
    ) -> None:
        short = usual()
        short["0x1101"] = ("audio", 30.0)
        checks = loud.check_lengths(plan, Path("."), self.full(**{"00001": short}))
        assert [c.ok for c in checks] == [False, True, True]

    def test_a_missing_stream_fails_and_names_the_streams_found(
        self, loud: ModuleType, plan: DiscPlan
    ) -> None:
        clips = {"00001": usual(sounds=1), "00002": {"0x1100": ("audio", 20.0)}}
        checks = loud.check_lengths(plan, Path("."), self.full(**clips))
        assert [c.ok for c in checks] == [False, False, True]
        assert checks[0].detail == "a stream is missing: 0x1011, 0x1100"
        assert checks[1].detail == "a stream is missing: 0x1100"

    def test_a_clip_that_cannot_be_read_fails_with_the_reason(
        self, loud: ModuleType, plan: DiscPlan
    ) -> None:
        def broken(clip: Path) -> Any:
            if clip.stem == "00002":
                raise loud.QualificationError("ffprobe failed")
            return self.full()(clip)

        checks = loud.check_lengths(plan, Path("."), broken)
        assert [c.ok for c in checks] == [True, False, True]
        assert checks[1].detail == "ffprobe failed"

    def test_the_longest_picture_is_the_one_that_counts(
        self, loud: ModuleType, plan: DiscPlan
    ) -> None:
        both = usual(40.0, 39.0)
        both["0x1012"] = ("video", 38.0)
        assert not loud.check_lengths(plan, Path("."), self.full(**{"00001": both}))[0].ok


class TestDurations:
    def test_the_length_and_the_kind_of_each_stream_by_pid(
        self, loud: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        streams = [
            {"id": "0x1011", "codec_type": "video", "duration": "10.010000"},
            {"id": "0x1100", "codec_type": "audio", "duration": "10.016000"},
            {"id": "0x1101", "codec_type": "audio"},  # a length that ffprobe does not give
            {"id": "0x1200", "codec_type": "subtitle", "duration": "N/A"},
            {"id": "0x1fff", "codec_type": "video", "duration": "1.0"},  # the phantom stream
        ]
        monkeypatch.setattr(loud, "tool", lambda name: name)
        monkeypatch.setattr(loud, "run", lambda command, **kw: json.dumps({"streams": streams}))
        assert loud.durations(Path("00001.m2ts")) == {
            "0x1011": ("video", 10.01),
            "0x1100": ("audio", 10.016),
        }

    def test_ffprobe_is_asked_for_the_streams_of_the_clip(
        self, loud: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        asked: list[list[str]] = []
        monkeypatch.setattr(loud, "tool", lambda name: name)
        monkeypatch.setattr(loud, "run", lambda command, **kw: asked.append(command) or "{}")
        assert loud.durations(Path("clip.m2ts")) == {}
        assert asked[0][0] == "ffprobe" and asked[0][-1] == "clip.m2ts"
        assert "stream=id,codec_type,duration" in asked[0]


# --------------------------------------------------------------------------- #
# The media of the tool
# --------------------------------------------------------------------------- #
TONES = (q.FILM_FRENCH_TONE, q.FILM_ENGLISH_TONE, q.BONUS_TONE, q.MUSIC_NOTES[1])


class FakeMeter:
    """A meter that reads each sine that it is given at the level that its pitch is assigned."""

    def __init__(self, loud: ModuleType, readings: dict[int, float]) -> None:
        self.loud, self.readings, self.graphs = loud, readings, []  # type: ignore[var-annotated]

    def __call__(self, source: list[str]) -> Any:
        assert source[:3] == ["-f", "lavfi", "-i"], source
        self.graphs.append(source[3])
        found = re.search(r"frequency=(\d+)", source[3])
        assert found is not None and "volume" not in source[3]
        return at(self.loud, self.readings[int(found.group(1))])


class TestGains:
    def test_each_sound_gets_what_is_missing_to_its_level(self, loud: ModuleType) -> None:
        found = levels.LOUDNESS_LEVELS
        measured = dict(zip(TONES, (-20.0, -25.0, -30.0, -10.0), strict=True))
        gains = loud.gains(FakeMeter(loud, measured))
        assert gains == loud.Gains(
            film_french=found.film_french + 20.0,
            film_english=found.film_english + 25.0,
            bonus=found.bonus + 30.0,
            music=found.music + 10.0,
        )

    def test_the_gain_is_rounded_to_the_hundredth_of_a_decibel(self, loud: ModuleType) -> None:
        gains = loud.gains(FakeMeter(loud, dict.fromkeys(TONES, -26.3719)))
        assert gains.film_french == round(-35.0 + 26.3719, 2) == -8.63
        assert gains.music == round(-12.0 + 26.3719, 2)

    def test_the_sounds_measured_are_the_ones_that_the_disc_is_made_of(
        self, loud: ModuleType
    ) -> None:
        meter = FakeMeter(loud, dict.fromkeys(TONES, -20.0))
        loud.gains(meter)
        found = [re.search(r"frequency=(\d+)", graph) for graph in meter.graphs]
        assert [int(m.group(1)) for m in found if m] == list(TONES)
        assert ["beep_factor" in graph for graph in meter.graphs] == [False, True, False, False]
        assert all(f"duration={loud.MEASURED_S}" in graph for graph in meter.graphs)

    def test_a_disc_without_the_option_has_no_gain(self, loud: ModuleType) -> None:
        assert loud.Gains(None, None, None, None) == loud.NO_GAINS
        assert loud.NO_GAINS._fields == ("film_french", "film_english", "bonus", "music")

    def test_a_sine_with_a_gain_and_without(self, loud: ModuleType) -> None:
        support = loud.sine
        assert support(440, 2) == [
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=2",
        ]  # fmt: skip
        assert support(880, 3, beeps=True, gain_db=-12.5)[3] == (
            "sine=frequency=880:beep_factor=2:sample_rate=48000:duration=3,volume=-12.50dB"
        )
        assert support(440, 2, gain_db=0.0)[3].endswith(",volume=0.00dB")
        assert "volume" not in support(440, 2, gain_db=None)[3]
