"""Qualification disc at 25 and at 29.97 frames per second (``--cadence``): the project, the plan,
the checklist K of ``docs/QUALIFICATION.md`` and the pure parts of the tool's cadence module.

Every claim of the checklist is one of a title or a button here: the disc runs at the rate asked,
two titles play the same source at twice that rate (one of them with the choice "1080i natif"),
their buttons are the last two of the language menu, and nothing of the other discs moves. What is
only said by a player ("not tried on a player yet") is checked as a sentence. The measures that
need ffmpeg are in ``tests/integration/test_qualification_cadence.py``.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from collections.abc import Iterator
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.bdmv.plan import DestinationKind, DiscPlan, compile_project
from bdstyler.core import qualification as q
from bdstyler.core.project_io import project_to_dict
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    ActionKind,
    AudioStreamInfo,
    Deinterlace,
    EncodingMode,
    FieldOrder,
    FrameRate,
    MediaInfo,
    MenuMusic,
    Project,
    ScanType,
    SubtitleStreamInfo,
    VideoStreamInfo,
)

ROOT = Path(__file__).resolve().parents[2]
GRID = ROOT / "docs" / "QUALIFICATION.md"
TOOLS = ROOT / "tools"

#: The two discs: the rate of the disc and the rate of the source of the two last titles.
RATES = [
    pytest.param(FPS_25, FPS_50, id="25"),
    pytest.param(FPS_29_97, FPS_59_94, id="29.97"),
]
LANGUAGES = "Langues (essais)"
PLAIN_LANGUAGES = [
    "Sous-titres FR, puis menu",
    "Sous-titres coupés, puis menu",
    "Film, audio 2 seul",
    "Retour au menu",
]


# --------------------------------------------------------------------------- #
# The tool, loaded the way the maintainer runs it (``tools/`` is on its path)
# --------------------------------------------------------------------------- #
@pytest.fixture
def cadence_tool(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/qualification_cadence.py``, loaded by its path; nothing stays in ``sys.modules``."""
    monkeypatch.syspath_prepend(str(TOOLS))
    spec = importlib.util.spec_from_file_location(
        "bdstyler_qualification_cadence_unit", TOOLS / "qualification_cadence.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses looks for it there
    try:
        spec.loader.exec_module(module)
        yield module
    finally:
        for name in (spec.name, "qualification_support"):
            sys.modules.pop(name, None)


# --------------------------------------------------------------------------- #
# The project of the disc
# --------------------------------------------------------------------------- #
def video(seconds: int, rate: FrameRate) -> VideoStreamInfo:
    found = VideoStreamInfo(
        index=0, codec="h264", width=1920, height=1080, frame_rate=rate, average_frame_rate=rate,
        duration_ms=seconds * 1000,
    )  # fmt: skip
    found.scan_type = ScanType.PROGRESSIVE
    found.pixel_format = "yuv420p"
    return found


def analysis(path: Path, seconds: int, rate: FrameRate, **tracks: Any) -> MediaInfo:
    """What the analysis of a medium that the tool makes gives."""
    audio = tracks.get("audio") or [
        AudioStreamInfo(index=1, codec="ac3", channels=2, bit_rate=192_000, language="fre")
    ]
    return MediaInfo(
        path=path,
        duration_ms=seconds * 1000,
        video=video(seconds, rate),
        audio=audio,
        subtitles=tracks.get("subtitles") or [],
    )


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    result = q.QualificationSources(
        film=tmp_path / "film.mkv",
        bonus=tmp_path / "bonus.mkv",
        film_srt=tmp_path / "film.fr.srt",
        bonus_srt=tmp_path / "bonus.fr.srt",
        bonus_srt_en=tmp_path / "bonus.en.srt",
        cadence=tmp_path / "cadence.mkv",
    )
    result.film_srt.write_text(q.film_subtitles_fr(), encoding="utf-8")
    result.bonus_srt.write_text(q.bonus_subtitles_fr(), encoding="utf-8")
    result.bonus_srt_en.write_text(q.bonus_subtitles_en(), encoding="utf-8")
    return result


def plain_sources(sources: q.QualificationSources) -> q.QualificationSources:
    return replace(sources, cadence=None)


def media(
    sources: q.QualificationSources, rate: FrameRate, twice: FrameRate | None = None
) -> dict[str, Any]:
    """The analyses that ``build_project`` takes: media at ``rate``, a source at ``twice``."""
    film = analysis(
        sources.film,
        240,
        rate,
        audio=[
            AudioStreamInfo(index=1, codec="ac3", channels=2, bit_rate=192_000, language="fre"),
            AudioStreamInfo(index=2, codec="aac", channels=6, bit_rate=384_000, language="eng"),
        ],
        subtitles=[
            SubtitleStreamInfo(index=3, codec="subrip", language="eng"),
            SubtitleStreamInfo(index=4, codec="hdmv_pgs_subtitle", language="ger"),
        ],
    )
    found: dict[str, Any] = {
        "film_info": film,
        "bonus_info": analysis(sources.bonus, 185, rate),
    }
    if twice is not None and sources.cadence is not None:
        found["cadence_info"] = analysis(sources.cadence, 185, twice)
    return found


def cadence_project(
    sources: q.QualificationSources, rate: FrameRate, twice: FrameRate
) -> tuple[Project, DiscPlan]:
    """Project and plan of the disc that the tool makes with ``--cadence``."""
    project = q.build_project(
        sources, **media(sources, rate, twice), cadence_rate=rate
    )  # fmt: skip
    return project, compile_project(project)


def plain_project(sources: q.QualificationSources, **options: Any) -> Project:
    made = plain_sources(sources)
    return q.build_project(made, **media(made, FPS_23_976), **options)


def buttons(plan: DiscPlan, menu: str) -> list[Any]:
    return list(next(m for m in plan.menus if m.name == menu).buttons)


def normalized(project: Project) -> str:
    """The JSON of a project, its identifiers numbered by their first appearance (they are drawn
    at random, and say nothing about what the project is).
    """
    text = json.dumps(project_to_dict(project), sort_keys=True, ensure_ascii=False)
    seen: dict[str, int] = {}
    return re.sub(r"\b[0-9a-f]{32}\b", lambda m: f"#{seen.setdefault(m.group(0), len(seen))}", text)


def key_paths(value: Any, prefix: str = "") -> set[str]:
    """Every path of keys of a JSON value (the list items under one name): its shape."""
    if isinstance(value, dict):
        found = {f"{prefix}/{key}" for key in value}
        for key, item in value.items():
            found |= key_paths(item, f"{prefix}/{key}")
        return found
    if isinstance(value, list):
        return set().union(*(key_paths(item, prefix) for item in value)) if value else set()
    return set()


class TestDisc:
    @pytest.mark.parametrize(("rate", "twice"), RATES)
    def test_the_disc_runs_at_the_rate_asked(
        self, sources: q.QualificationSources, rate: FrameRate, twice: FrameRate
    ) -> None:
        project, plan = cadence_project(sources, rate, twice)
        assert project.disc.frame_rate == rate
        assert plan.frame_rate == rate

    @pytest.mark.parametrize(("rate", "twice"), RATES)
    def test_four_titles_in_this_order(
        self, sources: q.QualificationSources, rate: FrameRate, twice: FrameRate
    ) -> None:
        project, plan = cadence_project(sources, rate, twice)
        names = [q.FILM_NAME, q.BONUS_NAME, q.CADENCE_DROPPED_NAME, q.CADENCE_FIELDS_NAME]
        assert [title.name for title in project.titles] == names
        assert [title.name for title in plan.titles] == names
        assert [title.encoding for title in project.titles] == [EncodingMode.AUTO] * 4

    @pytest.mark.parametrize(("rate", "twice"), RATES)
    def test_the_two_new_titles_play_the_same_source_without_chapters(
        self, sources: q.QualificationSources, rate: FrameRate, twice: FrameRate
    ) -> None:
        project, _ = cadence_project(sources, rate, twice)
        dropped, built = project.titles[2:]
        assert dropped.source_path == built.source_path == sources.cadence
        assert dropped.media is not None and built.media is not None
        assert dropped.media.video is not None and dropped.media.video.frame_rate == twice
        assert dropped.chapters == [] and built.chapters == []

    @pytest.mark.parametrize(("rate", "twice"), RATES)
    def test_one_title_asks_for_its_fields_and_the_others_do_not(
        self, sources: q.QualificationSources, rate: FrameRate, twice: FrameRate
    ) -> None:
        project, _ = cadence_project(sources, rate, twice)
        assert [title.deinterlace for title in project.titles] == [
            Deinterlace.AUTO,
            Deinterlace.AUTO,
            Deinterlace.AUTO,
            Deinterlace.FIELDS,
        ]

    @pytest.mark.parametrize(("rate", "twice"), RATES)
    def test_the_language_menu_holds_its_six_buttons_the_new_ones_last(
        self, sources: q.QualificationSources, rate: FrameRate, twice: FrameRate
    ) -> None:
        _, plan = cadence_project(sources, rate, twice)
        found = buttons(plan, LANGUAGES)
        assert [button.label for button in found] == [
            *PLAIN_LANGUAGES,
            q.CADENCE_DROPPED_NAME,
            q.CADENCE_FIELDS_NAME,
        ]
        assert all(len(menu.buttons) <= 6 for menu in plan.menus)  # as the other menus
        assert len(found) == 6
        jumps = [(button.jump.kind, button.jump.number) for button in found[-2:]]
        assert jumps == [(DestinationKind.TITLE, 3), (DestinationKind.TITLE, 4)]

    @pytest.mark.parametrize(("rate", "twice"), RATES)
    def test_the_arrows_reach_the_new_buttons_from_the_first_one(
        self, sources: q.QualificationSources, rate: FrameRate, twice: FrameRate
    ) -> None:
        _, plan = cadence_project(sources, rate, twice)
        found = buttons(plan, LANGUAGES)
        by_id = {button.id: button for button in found}
        reached, todo = {found[0].id}, [found[0]]
        while todo:
            neighbors = todo.pop().neighbors
            for key in ("up", "down", "left", "right"):
                target = getattr(neighbors, key)
                if target is not None and target not in reached:
                    reached.add(target)
                    todo.append(by_id[target])
        assert reached == set(by_id)  # no button that an arrow cannot reach
        # and the last one is not a dead end: one arrow takes back from it
        assert any(getattr(found[-1].neighbors, key) for key in ("up", "left"))

    @pytest.mark.parametrize(("rate", "twice"), RATES)
    def test_each_new_title_ends_in_the_language_menu(
        self, sources: q.QualificationSources, rate: FrameRate, twice: FrameRate
    ) -> None:
        project, plan = cadence_project(sources, rate, twice)
        languages = next(menu for menu in project.menus if menu.name == LANGUAGES)
        for title in project.titles[2:]:
            assert title.end_action.kind is ActionKind.JUMP_MENU
            assert title.end_action.menu_id == languages.id
        number = next(m.number for m in plan.menus if m.name == LANGUAGES)
        for title in plan.titles[2:]:
            assert (title.end.kind, title.end.number) == (DestinationKind.MENU, number)

    @pytest.mark.parametrize(("rate", "twice"), RATES)
    def test_the_other_menus_are_those_of_the_plain_disc(
        self, sources: q.QualificationSources, rate: FrameRate, twice: FrameRate
    ) -> None:
        _, plan = cadence_project(sources, rate, twice)
        plain = compile_project(plain_project(sources))
        for name in ("Menu principal", "Chapitres"):
            assert [b.label for b in buttons(plan, name)] == [b.label for b in buttons(plain, name)]
        assert [b.label for b in buttons(plain, LANGUAGES)] == PLAIN_LANGUAGES


class TestPlan:
    @pytest.mark.parametrize(("rate", "twice"), RATES)
    def test_one_picture_in_two_is_dropped_by_the_first_title_alone(
        self, sources: q.QualificationSources, rate: FrameRate, twice: FrameRate
    ) -> None:
        _, plan = cadence_project(sources, rate, twice)
        assert [title.frame_pick for title in plan.titles] == [1, 1, 2, 1]
        assert [title.fields_built for title in plan.titles] == [False, False, False, True]
        assert [title.field_coding for title in plan.titles] == [None, None, None, FieldOrder.TFF]
        assert [title.copy_video for title in plan.titles] == [False] * 4
        assert [title.deinterlace for title in plan.titles] == [False] * 4

    @pytest.mark.parametrize(("rate", "twice"), RATES)
    def test_the_plan_says_what_it_does_to_each_title_and_that_it_is_experimental(
        self, sources: q.QualificationSources, rate: FrameRate, twice: FrameRate
    ) -> None:
        _, plan = cadence_project(sources, rate, twice)
        (dropped,) = [w for w in plan.warnings if w.code == "title.frame_rate_resampled"]
        assert dropped.message.startswith(f"« {q.CADENCE_DROPPED_NAME} » : ")
        assert f"{twice.label} i/s convertis en {rate.label} i/s" in dropped.message
        assert "une image sur deux supprimée" in dropped.message
        assert "1080i natif" in dropped.message  # where the motion is kept
        (built,) = [w for w in plan.warnings if w.code == "title.frame_rate_interlaced"]
        assert built.message.startswith(f"« {q.CADENCE_FIELDS_NAME} » : ")
        assert f"{twice.label} positions de mouvement par seconde" in built.message
        assert "expérimental" in built.message and "non essayé sur une platine" in built.message
        codes = {w.code for w in plan.warnings}
        assert not codes & {"title.fields_unavailable", "title.deinterlaced"}

    @pytest.mark.parametrize(("rate", "twice"), RATES)
    def test_the_movie_and_the_bonus_convert_nothing(
        self, sources: q.QualificationSources, rate: FrameRate, twice: FrameRate
    ) -> None:
        _, plan = cadence_project(sources, rate, twice)
        named = [w for w in plan.warnings if w.code.startswith("title.frame_rate")]
        assert not [w for w in named if q.FILM_NAME in w.message or q.BONUS_NAME in w.message]

    def test_a_source_that_is_not_analysed_is_still_built_and_converts_nothing_it_knows(
        self, sources: q.QualificationSources
    ) -> None:
        # without its analysis the plan does not know the rate of the source: it makes no pick
        # and cannot build fields, and says so for the second title
        project = q.build_project(
            sources, **{**media(sources, FPS_25), "cadence_info": None}, cadence_rate=FPS_25
        )
        plan = compile_project(project)
        assert [title.frame_pick for title in plan.titles] == [1, 1, 1, 1]
        assert not any(title.fields_built for title in plan.titles)
        assert [w.code for w in plan.warnings if w.code.startswith("title.fields")] == [
            "title.fields_unavailable"
        ]

    @pytest.mark.parametrize("rate", [FPS_25, FPS_29_97])
    def test_a_source_at_the_rate_of_the_disc_is_not_a_double_one(
        self, sources: q.QualificationSources, rate: FrameRate
    ) -> None:
        # what the plan does when the tool is wrong about its source: it says it, it does not
        # write a built 1080i that the disc cannot hold
        _, plan = cadence_project(sources, rate, rate)
        assert [title.frame_pick for title in plan.titles] == [1, 1, 1, 1]
        assert not plan.titles[3].fields_built
        assert "title.fields_unavailable" in {w.code for w in plan.warnings}


class TestOtherDiscsStayWhatTheyWere:
    def test_a_disc_without_the_option_has_two_titles_and_nothing_of_the_cadence(
        self, sources: q.QualificationSources
    ) -> None:
        project = plain_project(sources)
        assert project.disc.frame_rate == FPS_23_976
        assert [title.name for title in project.titles] == [q.FILM_NAME, q.BONUS_NAME]
        assert [title.deinterlace for title in project.titles] == [Deinterlace.AUTO] * 2
        text = normalized(project)
        assert "Cadence" not in text and "cadence" not in text

    def test_the_option_left_out_changes_nothing_in_any_variant(
        self, sources: q.QualificationSources, tmp_path: Path
    ) -> None:
        song = tmp_path / "musique.flac"
        song.write_bytes(b"fLaC")
        music = MenuMusic(path=song, duration_ms=q.FULL.music_seconds * 1000)
        made = replace(plain_sources(sources), interlaced=tmp_path / "entrelace.mkv")
        info = analysis(made.interlaced or tmp_path, 185, FPS_25)
        assert info.video is not None
        info.video.scan_type, info.video.field_order = ScanType.INTERLACED, FieldOrder.TFF
        variants: list[dict[str, Any]] = [
            {},
            {"copy_bonus": True},
            {"music": music},
            {"stamp": "fabriqué le 03/12/2026 à 15:42"},
            {"interlaced_info": info},
            {"interlaced_info": info, "native_fields": True},
        ]
        for options in variants:
            sources_of = made if "interlaced_info" in options else plain_sources(sources)
            infos = media(sources_of, FPS_25 if options.get("native_fields") else FPS_23_976)
            if options.get("copy_bonus"):  # a copy needs a stream that a Blu-ray holds
                assert infos["bonus_info"].video is not None
                bonus = infos["bonus_info"].video
                bonus.profile, bonus.level = "High", "4.1"
            explicit = q.build_project(
                sources_of, **infos, **options, cadence_rate=None, cadence_info=None
            )
            default = q.build_project(sources_of, **infos, **options)
            assert normalized(explicit) == normalized(default), options

    @pytest.mark.parametrize(("rate", "twice"), RATES)
    def test_the_project_keeps_its_schema_and_its_shape(
        self, sources: q.QualificationSources, rate: FrameRate, twice: FrameRate
    ) -> None:
        project, _ = cadence_project(sources, rate, twice)
        asked, plain = project_to_dict(project), project_to_dict(plain_project(sources))
        assert asked["schema_version"] == plain["schema_version"] == Project.SCHEMA_VERSION == 5
        assert key_paths(asked["project"]) == key_paths(plain["project"])


class TestRefusals:
    def test_the_rate_and_the_source_go_together(self, sources: q.QualificationSources) -> None:
        infos = media(sources, FPS_25, FPS_50)
        with pytest.raises(ValueError, match="cadence needs the rate of the disc"):
            q.build_project(sources, **infos)  # a source at twice the rate, no rate asked
        with pytest.raises(ValueError, match="cadence needs the rate of the disc"):
            q.build_project(
                plain_sources(sources), **infos, cadence_rate=FPS_25
            )  # a rate asked, no source

    @pytest.mark.parametrize("rate", [FPS_23_976, FPS_50, FPS_59_94, FrameRate(24)])
    def test_only_25_and_29_97_are_possible(
        self, sources: q.QualificationSources, rate: FrameRate
    ) -> None:
        with pytest.raises(ValueError, match=r"cadence is 25 or 29\.97 frames per second"):
            q.build_project(sources, **media(sources, rate, FPS_50), cadence_rate=rate)

    @pytest.mark.parametrize("option", ["music", "interlaced", "copy"])
    def test_what_it_does_not_go_with(
        self, sources: q.QualificationSources, tmp_path: Path, option: str
    ) -> None:
        made, options = sources, {}
        if option == "music":
            song = tmp_path / "musique.flac"
            song.write_bytes(b"fLaC")
            options["music"] = MenuMusic(path=song, duration_ms=1000)
        elif option == "interlaced":
            made = replace(sources, interlaced=tmp_path / "entrelace.mkv")
        else:
            options["copy_bonus"] = True
        with pytest.raises(ValueError, match="cadence does not go with music"):
            q.build_project(made, **media(made, FPS_25, FPS_50), cadence_rate=FPS_25, **options)

    def test_the_fields_of_the_interlaced_title_are_not_a_cadence_option(
        self, sources: q.QualificationSources
    ) -> None:
        with pytest.raises(ValueError, match="native_fields needs an interlaced source"):
            q.build_project(
                sources, **media(sources, FPS_25, FPS_50), cadence_rate=FPS_25, native_fields=True
            )


class TestSpec:
    def test_the_titles_are_long_enough_for_libbluray_in_the_full_version_only(self) -> None:
        assert q.FULL.cadence_seconds == 185 >= 180
        assert q.QUICK.cadence_seconds == 20 < 180

    def test_the_tones_are_distinct(self) -> None:
        tones = [
            q.FILM_FRENCH_TONE, q.FILM_ENGLISH_TONE, q.BONUS_TONE, q.INTERLACED_TONE, q.CADENCE_TONE
        ]  # fmt: skip
        assert len(set(tones)) == 5 and q.CADENCE_TONE == 770

    def test_the_rates_are_the_two_of_1080i(self) -> None:
        assert q.CADENCE_RATES == (FPS_25, FPS_29_97)

    def test_the_names_are_the_words_of_the_buttons(self) -> None:
        assert q.CADENCE_DROPPED_NAME == "Cadence double : images supprimées"
        assert q.CADENCE_FIELDS_NAME == "Cadence double : trames (1080i)"


# --------------------------------------------------------------------------- #
# The checklist K
# --------------------------------------------------------------------------- #
def block() -> str:
    text = GRID.read_text(encoding="utf-8")
    return text[text.index("<!-- cadence -->") : text.index("<!-- /cadence -->")]


class TestGrid:
    def test_the_checklist_follows_the_others_between_its_markers(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        start, end = text.index("<!-- cadence -->"), text.index("<!-- /cadence -->")
        assert text.index("<!-- /champs -->") < start < end
        assert text.count("<!-- cadence -->") == text.count("<!-- /cadence -->") == 1
        assert "### K. " in text[start:end]

    def test_the_seven_rows_say_that_nothing_is_tried_on_a_player_yet(self) -> None:
        rows = [line for line in block().splitlines() if re.match(r"\| K\d \|", line)]
        assert [row.split("|")[1].strip() for row in rows] == [f"K{k}" for k in range(1, 8)]
        for row in rows:
            assert row.count("|") == 7, row  # six cells, like the other tables
            assert "Not tried on a player yet" in row, row
        assert "not tried on a player yet" in block()

    def test_the_checklist_names_the_titles_the_tone_and_the_rates(self) -> None:
        text = block()
        for name in (q.CADENCE_DROPPED_NAME, q.CADENCE_FIELDS_NAME, LANGUAGES):
            assert f'"{name}"' in text, name
        assert f"{q.CADENCE_TONE} Hz" in text and "TITRE 3 · CADENCE DOUBLE" in text
        assert "`--cadence 25`" in text and "`--cadence 29.97`" in text
        assert "50 or 59.94" in text and "3 min 05" in text

    def test_the_grid_names_every_button_of_the_two_discs(
        self, sources: q.QualificationSources
    ) -> None:
        text = GRID.read_text(encoding="utf-8")
        for rate, twice in ((FPS_25, FPS_50), (FPS_29_97, FPS_59_94)):
            _, plan = cadence_project(sources, rate, twice)
            labels = [b.label for menu in plan.menus for b in menu.buttons]
            assert [x for x in labels if x not in text and "Chapitre " not in x] == []

    def test_the_introduction_says_how_to_make_each_disc_and_how_not_to(self) -> None:
        intro = " ".join(GRID.read_text(encoding="utf-8").split("<!-- grille -->")[0].split())
        for wanted in (
            "`--cadence 25`", "`--cadence 29.97`", "not tried on a player yet",
            "Run it without `--draft`", "does not go with `--copy`",
        ):  # fmt: skip
            assert wanted in intro, wanted
        for other in ("`--music`", "`--interlaced`", "`--fields`"):
            assert other in intro.split("`--cadence` does not go with")[1][:200], other

    def test_the_architecture_says_what_was_left_out_and_why(self) -> None:
        text = " ".join((ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8").split())
        for wanted in (
            "tools/qualification_cadence.py", "tools/qualification_support.py",
            "not implemented, by choice", "issue #3", "unknown",
        ):  # fmt: skip
            assert wanted in text, wanted
        assert "blocked by" not in text.split("not implemented, by choice")[1][:300]


# --------------------------------------------------------------------------- #
# The pure parts of the tool
# --------------------------------------------------------------------------- #
class TestCadences:
    def test_the_two_discs(self, cadence_tool: ModuleType) -> None:
        found = cadence_tool.CADENCES
        assert sorted(found) == ["25", "29.97"]
        for name, rate, twice in (("25", FPS_25, FPS_50), ("29.97", FPS_29_97, FPS_59_94)):
            cadence = found[name]
            assert cadence.rate == rate and cadence.name == name
            assert Fraction(cadence.text) == Fraction(rate.numerator, rate.denominator)
            assert Fraction(cadence.double) == 2 * Fraction(cadence.text)
            assert cadence.label == rate.label and cadence.double_label == twice.label
        assert [found[k].rate for k in found] == list(q.CADENCE_RATES)

    def test_the_codes_are_those_of_the_bd_rom_tables(self, cadence_tool: ModuleType) -> None:
        assert (cadence_tool.CADENCES["25"].code, cadence_tool.CADENCES["29.97"].code) == (3, 4)
        assert cadence_tool.VIDEO_FORMAT_1080I == 4

    def test_the_lane_holds_the_row_that_is_read(self, cadence_tool: ModuleType) -> None:
        top, height, row = cadence_tool.LANE_TOP, cadence_tool.LANE_HEIGHT, cadence_tool.LANE_ROW
        assert top < row < top + height <= 1080
        assert row % 2 == 0  # a field of the picture holds it: the row of the field is row // 2

    def test_the_clips_are_the_third_and_the_fourth(self, cadence_tool: ModuleType) -> None:
        assert (cadence_tool.DROPPED_CLIP, cadence_tool.FIELDS_CLIP) == ("00003.m2ts", "00004.m2ts")

    def test_the_lengths_libbluray_lists(self, cadence_tool: ModuleType) -> None:
        assert cadence_tool.durations(q.QUICK) == {"00003": 20, "00004": 20}
        assert cadence_tool.durations(q.FULL) == {"00003": 185, "00004": 185}

    def test_the_banner_of_the_sheet(self, cadence_tool: ModuleType) -> None:
        for name, double in (("25", "50"), ("29.97", "59.94")):
            text = " ".join(cadence_tool.banner(cadence_tool.CADENCES[name]))
            assert f"`--cadence {name}`" in text and f"a source at {double}" in text
            assert "experimental, not tried on a player yet" in text
            assert q.CADENCE_DROPPED_NAME in text and q.CADENCE_FIELDS_NAME in text
            assert "checklist K" in text


class TestOptions:
    def parser(self, cadence_tool: ModuleType) -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(exit_on_error=False)
        for name in ("copy", "music", "interlaced", "fields"):
            parser.add_argument(f"--{name}", action="store_true")
        cadence_tool.add_arguments(parser)
        return parser

    def test_the_option_takes_one_of_the_two_rates(self, cadence_tool: ModuleType) -> None:
        parser = self.parser(cadence_tool)
        assert cadence_tool.selected(parser.parse_args([])) is None
        for name in ("25", "29.97"):
            args = parser.parse_args(["--cadence", name])
            assert cadence_tool.selected(args) is cadence_tool.CADENCES[name]

    @pytest.mark.parametrize("wrong", ["24", "23.976", "30", "50", "2997", ""])
    def test_any_other_rate_is_refused(self, cadence_tool: ModuleType, wrong: str) -> None:
        with pytest.raises(argparse.ArgumentError):
            self.parser(cadence_tool).parse_args(["--cadence", wrong])

    def test_nothing_is_refused_without_the_option(self, cadence_tool: ModuleType) -> None:
        parser = self.parser(cadence_tool)
        assert cadence_tool.refusal(parser.parse_args([])) is None
        everything = parser.parse_args(["--copy", "--music", "--interlaced", "--fields"])
        assert cadence_tool.refusal(everything) is None  # the others have their own rules

    def test_the_option_alone_is_not_refused(self, cadence_tool: ModuleType) -> None:
        assert (
            cadence_tool.refusal(self.parser(cadence_tool).parse_args(["--cadence", "25"])) is None
        )

    @pytest.mark.parametrize("other", ["copy", "music", "interlaced", "fields"])
    @pytest.mark.parametrize("name", ["25", "29.97"])
    def test_each_option_it_does_not_go_with_is_named(
        self, cadence_tool: ModuleType, other: str, name: str
    ) -> None:
        args = self.parser(cadence_tool).parse_args(["--cadence", name, f"--{other}"])
        why = cadence_tool.refusal(args)
        assert why is not None and why.startswith(f"--cadence does not go with --{other}: ")
        assert f"the disc is at {name} frames per second" in why

    def test_the_first_option_found_is_the_one_named(self, cadence_tool: ModuleType) -> None:
        args = self.parser(cadence_tool).parse_args(["--cadence", "25", "--fields", "--copy"])
        assert "with --copy:" in (cadence_tool.refusal(args) or "")


class TestMotion:
    """What the judges make of the positions of the bar, field after field (no ffmpeg)."""

    def steady(self, count: int, step: float, start: float = 100.0) -> list[float | None]:
        return [start + i * step for i in range(count)]

    def test_a_bar_that_moves_at_every_field_is_steady(self, cadence_tool: ModuleType) -> None:
        seen = cadence_tool.motion(self.steady(30, 14.4))
        assert (seen.forward, seen.still, seen.back, seen.wraps) == (29, 0, 0, 0)
        assert seen.steady and not seen.pairs and seen.size == pytest.approx(14.4)
        assert str(seen) == "29 steps forward (of 14 px), 0 still, 0 back"

    def test_a_bar_that_moves_every_second_field_comes_in_pairs(
        self, cadence_tool: ModuleType
    ) -> None:
        positions: list[float | None] = []
        for i in range(15):
            positions += [100.0 + i * 28.8] * 2
        seen = cadence_tool.motion(positions)
        assert (seen.forward, seen.still, seen.back) == (14, 15, 0)
        assert seen.pairs and not seen.steady
        assert seen.size == pytest.approx(28.8)

    def test_a_bar_that_starts_again_is_a_wrap_not_a_step_back(
        self, cadence_tool: ModuleType
    ) -> None:
        positions = [*self.steady(10, 200.0, 0.0), 40.0, 240.0, 440.0]  # 1800 → 40
        seen = cadence_tool.motion(positions)
        assert (seen.wraps, seen.back) == (1, 0)
        assert seen.steady  # the wrap is not a jump back
        assert str(seen).startswith("12 steps forward")  # the wrap counts as one

    def test_a_wrap_in_the_middle_of_a_pair_keeps_the_pairs(self, cadence_tool: ModuleType) -> None:
        pairs = [
            x for x in (1600.0, 1628.0, 1656.0, 1684.0, 20.0, 48.0, 76.0, 104.0) for _ in (0, 1)
        ]
        seen = cadence_tool.motion(pairs)  # type: ignore[arg-type]
        assert seen.wraps == 1 and seen.back == 0 and seen.pairs

    def test_a_bar_that_goes_back_is_found(self, cadence_tool: ModuleType) -> None:
        positions = [100.0, 114.0, 128.0, 114.0, 128.0, 142.0, 156.0]
        seen = cadence_tool.motion(positions)
        assert seen.back == 1 and not seen.steady and not seen.pairs

    def test_a_bar_that_stops_is_not_steady(self, cadence_tool: ModuleType) -> None:
        seen = cadence_tool.motion([100.0] * 10)
        assert (seen.forward, seen.still, seen.back) == (0, 9, 0)
        assert not seen.steady and not seen.pairs
        assert seen.size == 0.0

    def test_the_jitter_of_two_pixels_is_not_a_move(self, cadence_tool: ModuleType) -> None:
        positions = [100.0, 102.0, 100.0, 101.0, 100.0, 102.0]
        seen = cadence_tool.motion(positions)
        assert (seen.forward, seen.still, seen.back) == (0, 5, 0)

    def test_one_field_without_a_bar_or_too_few_fields_tell_nothing(
        self, cadence_tool: ModuleType
    ) -> None:
        positions = self.steady(10, 14.4)
        positions[4] = None
        assert cadence_tool.motion(positions) is None
        assert cadence_tool.motion(self.steady(3, 14.4)) is None
        assert cadence_tool.motion([]) is None

    def test_one_picture_repeated_is_a_stall_not_a_pair(self, cadence_tool: ModuleType) -> None:
        # a picture shown three times (a still, then a step): the alternation is broken
        positions = [100.0, 100.0, 100.0, 128.0, 128.0, 156.0, 156.0, 184.0, 184.0]
        assert not cadence_tool.motion(positions).pairs

    @pytest.mark.parametrize(
        ("rate", "wanted", "result"),
        [
            (25.0, "25", True),
            (25.004, "25", True),
            (24.97, "25", False),
            (29.97003, "30000/1001", True),
            (30.0, "30000/1001", False),
            (59.94006, "60000/1001", True),
            (None, "25", False),
        ],
    )
    def test_a_rate_is_read_to_a_hundredth(
        self, cadence_tool: ModuleType, rate: float | None, wanted: str, result: bool
    ) -> None:
        assert cadence_tool._is(rate, wanted) is result
