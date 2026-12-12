"""Qualification disc made with ``--copy [FORMAT]``: one variant for each row of the table of the
copy (``bdstyler.bdmv.copy_rules``), the project and the plan of each, the options, the sheet and
the checklist G of ``docs/QUALIFICATION.md``.

The disc of ``--copy`` without a format is the one that it always was, and a player played it
(G1 to G3); every other format is experimental and **not tried on a player yet**, which is said as
a sentence here. The judges of the tool are in ``test_qualification_copy_judges.py``; what needs
ffmpeg is in ``tests/integration/test_qualification_copy.py``.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Iterator
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.bdmv.copy_rules import COPY_RULES, describe
from bdstyler.bdmv.plan import compile_project
from bdstyler.core import qualification as q
from bdstyler.core import qualification_copy as qc
from bdstyler.core.video_format import apply_video_format
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    EncodingMode,
    MenuMusic,
    MenuResolution,
    VideoFormat,
)

from .qualification_copy_support import (
    CODES,
    EVERY,
    FACTS,
    KEYS,
    OTHER,
    OTHERS,
    RATES,
    TWICE,
    analyses,
    copied,
)
from .qualification_support import load_tool, make_sources, normalized

ROOT = Path(__file__).resolve().parents[2]
GRID = ROOT / "docs" / "QUALIFICATION.md"
TOOLS = ROOT / "tools"


@pytest.fixture
def copy_tool(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/qualification_copy.py``, loaded by its path; nothing stays in ``sys.modules``."""
    yield from load_tool(monkeypatch, "qualification_copy.py")


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    return replace(make_sources(tmp_path), cadence=None)


# --------------------------------------------------------------------------- #
# The variants
# --------------------------------------------------------------------------- #
class TestVariants:
    def test_there_is_one_for_each_row_of_the_table_in_its_order(self) -> None:
        assert [found.rule for found in qc.VARIANTS.values()] == list(COPY_RULES)
        assert list(qc.KEYS) == list(qc.VARIANTS) == KEYS
        assert len(set(qc.KEYS)) == len(COPY_RULES) == 7

    def test_the_default_is_the_first_one_that_a_player_played(self) -> None:
        assert qc.DEFAULT == "1080p23.976" == qc.KEYS[0]
        assert qc.variant(qc.DEFAULT).rule == COPY_RULES[0]

    @EVERY
    def test_what_each_one_is(self, key: str) -> None:
        found = qc.variant(key)
        video_format, size, frame, interlaced, rate = FACTS[key]
        assert found.key == key and found.rule in COPY_RULES
        assert (found.video_format, found.size, found.frame) == (video_format, size, frame)
        assert found.interlaced is interlaced
        assert (found.rate_text, found.field_rate_text) == (rate, TWICE[key])
        assert found.rate == RATES[key]

    def test_only_the_anamorphic_bonus_is_not_the_size_of_the_disc(self) -> None:
        differing = [key for key in KEYS if qc.variant(key).size != qc.variant(key).frame]
        assert differing == ["1440x1080p23.976"]

    def test_the_names_are_those_of_a_height_a_scan_and_a_rate(self) -> None:
        for key in KEYS:
            assert re.fullmatch(r"(\d+x)?(1080|720)[ip]\d+(\.\d+)?", key), key
        assert [qc.key_of(rule) for rule in COPY_RULES] == KEYS

    @pytest.mark.parametrize(
        ("rate", "text"),
        [
            (FPS_23_976, "24000/1001"),
            (FPS_25, "25"),
            (FPS_29_97, "30000/1001"),
            (FPS_50, "50"),
            (FPS_59_94, "60000/1001"),
        ],
    )
    def test_a_rate_is_written_as_ffmpeg_reads_it(self, rate: Any, text: str) -> None:
        assert qc.ffmpeg_rate(rate) == text

    @pytest.mark.parametrize("key", ["", "1080", "1080i", "1080I25", "1080i25 ", "720p24", "4k"])
    def test_a_name_that_is_none_is_refused_with_the_list(self, key: str) -> None:
        with pytest.raises(ValueError, match="unknown format of copy") as error:
            qc.variant(key)
        assert all(name in str(error.value) for name in KEYS)

    def test_a_variant_does_not_change(self) -> None:
        with pytest.raises(FrozenInstanceError):
            qc.variant("1080i25").rule = COPY_RULES[0]  # type: ignore[misc]


class TestProject:
    @EVERY
    def test_the_bonus_is_copied_and_the_disc_is_of_its_format(
        self, sources: q.QualificationSources, key: str
    ) -> None:
        found = qc.variant(key)
        project = copied(sources, key)
        assert [title.encoding for title in project.titles] == [
            EncodingMode.AUTO,
            EncodingMode.REMUX,
        ]
        assert project.disc.video_format is found.video_format
        assert project.disc.frame_rate == found.rate

    @EVERY
    def test_the_plan_copies_the_video_and_says_in_which_format(
        self, sources: q.QualificationSources, key: str
    ) -> None:
        found = qc.variant(key)
        project = copied(sources, key)
        plan = compile_project(project)
        assert [title.copy_video for title in plan.titles] == [False, True]
        said = [w for w in plan.warnings if w.code == "title.video_copied"]
        assert len(said) == 1 and said[0].title_id == project.titles[1].id
        assert describe(found.rule) in said[0].message
        assert not [w for w in plan.warnings if w.code == "title.copy_refused"]
        assert (plan.video_format, plan.frame_rate) == (found.video_format, found.rate)

    @EVERY
    def test_every_menu_is_of_the_size_of_the_disc(
        self, sources: q.QualificationSources, key: str
    ) -> None:
        found = qc.variant(key)
        project = copied(sources, key)
        resolution = MenuResolution.HD_720 if found.frame == (1280, 720) else MenuResolution.HD_1080
        assert {menu.resolution for menu in project.menus} == {resolution}
        assert {(menu.width, menu.height) for menu in compile_project(project).menus} == {
            found.frame
        }

    def test_the_menus_of_a_720p_disc_are_those_of_the_1080_disc_converted(
        self, sources: q.QualificationSources
    ) -> None:
        # nothing else moves: the project of the 1080 disc converted as ``--video-format 720``
        # does, with the rate of the variant
        found = qc.variant("720p59.94")
        converted = q.build_project(sources, **analyses(sources, found), copy_bonus=True)
        apply_video_format(converted, VideoFormat.HD_720)
        converted.disc.frame_rate = found.rate
        assert normalized(copied(sources, found.key)) == normalized(converted)

    @pytest.mark.parametrize("key", ["1080i25", "1080i29.97"])
    def test_the_title_and_the_menus_of_a_1080i_disc_are_those_of_the_default_one(
        self, sources: q.QualificationSources, key: str
    ) -> None:
        # only the rate of the disc differs
        found = qc.variant(key)
        default = q.build_project(sources, **analyses(sources, found), copy_bonus=True)
        made = copied(sources, key)
        default.disc.frame_rate = found.rate
        assert normalized(made) == normalized(default)

    def test_the_default_variant_is_what_copy_bonus_always_was(
        self, sources: q.QualificationSources
    ) -> None:
        infos = analyses(sources, qc.variant(qc.DEFAULT))
        old = q.build_project(sources, **infos, copy_bonus=True)
        new = q.build_project(sources, **infos, copy_variant="1080p23.976")
        assert normalized(old) == normalized(new)
        assert [t.encoding for t in old.titles] == [EncodingMode.AUTO, EncodingMode.REMUX]
        assert old.disc.frame_rate == FPS_23_976 and old.disc.video_format is VideoFormat.HD_1080

    def test_no_copy_is_the_disc_that_it_always_was(self, sources: q.QualificationSources) -> None:
        infos = analyses(sources, qc.variant(qc.DEFAULT))
        plain = q.build_project(sources, **infos)
        assert [t.encoding for t in plain.titles] == [EncodingMode.AUTO, EncodingMode.AUTO]
        assert normalized(plain) == normalized(q.build_project(sources, **infos, copy_bonus=False))
        assert normalized(plain) == normalized(q.build_project(sources, **infos, copy_variant=None))

    def test_the_default_variant_keeps_going_with_a_music(
        self, sources: q.QualificationSources, tmp_path: Path
    ) -> None:
        # as ``--copy --music`` always did: the disc of the player that played it
        music = replace(sources, music=tmp_path / "music.ac3")
        infos = analyses(sources, qc.variant(qc.DEFAULT))
        options = {"music": MenuMusic(path=music.music, duration_ms=300_000)}  # type: ignore[arg-type]
        old = q.build_project(music, **infos, copy_bonus=True, **options)
        new = q.build_project(music, **infos, copy_variant=qc.DEFAULT, **options)
        assert normalized(old) == normalized(new)
        assert old.titles[1].encoding is EncodingMode.REMUX and old.menus[0].music is not None

    def test_a_720p_bonus_of_the_default_disc_is_still_refused_by_the_old_guard(
        self, sources: q.QualificationSources
    ) -> None:
        infos = analyses(sources, qc.variant("720p50"))
        with pytest.raises(ValueError, match="a 720p disc does not go with"):
            q.build_project(sources, **infos, copy_bonus=True, video_format=VideoFormat.HD_720)


class TestRefusals:
    def test_two_asks_for_the_same_thing_are_an_error(
        self, sources: q.QualificationSources
    ) -> None:
        infos = analyses(sources, qc.variant(qc.DEFAULT))
        for key in KEYS:
            with pytest.raises(ValueError, match="give one of them"):
                q.build_project(sources, **infos, copy_bonus=True, copy_variant=key)

    @pytest.mark.parametrize("key", ["", "1080", "720p24", "1080I25"])
    def test_a_format_that_is_none_is_an_error(
        self, sources: q.QualificationSources, key: str
    ) -> None:
        with pytest.raises(ValueError, match="unknown format of copy"):
            q.build_project(sources, **analyses(sources, qc.variant(qc.DEFAULT)), copy_variant=key)

    @OTHER
    @pytest.mark.parametrize(
        "option",
        [
            "music",
            "interlaced",
            "native_fields",
            "cadence",
            "keep_audio",
            "loudness",
            "video_format",
        ],
    )
    def test_a_format_other_than_the_default_is_tried_alone(
        self, sources: q.QualificationSources, tmp_path: Path, key: str, option: str
    ) -> None:
        infos = analyses(sources, qc.variant(key))
        options: dict[str, Any] = {
            "music": {"music": MenuMusic(path=tmp_path / "m.ac3", duration_ms=1000)},
            "interlaced": {},
            "native_fields": {"native_fields": True},
            "cadence": {"cadence_rate": FPS_25},
            "keep_audio": {"keep_audio": True},
            "loudness": {"loudness": True},
            "video_format": {"video_format": VideoFormat.HD_720},
        }[option]
        asked = (
            replace(sources, interlaced=tmp_path / "i.mkv") if option == "interlaced" else sources
        )
        if option == "cadence":
            asked = replace(sources, cadence=tmp_path / "c.mkv")
        with pytest.raises(ValueError, match=f"a copy of {re.escape(key)} does not go with"):
            q.build_project(asked, **infos, copy_variant=key, **options)

    def test_the_default_one_is_refused_where_it_always_was(
        self, sources: q.QualificationSources, tmp_path: Path
    ) -> None:
        infos = analyses(sources, qc.variant(qc.DEFAULT))
        with pytest.raises(ValueError, match="cadence does not go with"):
            q.build_project(
                replace(sources, cadence=tmp_path / "c.mkv"),
                **infos,
                copy_variant=qc.DEFAULT,
                cadence_rate=FPS_25,
            )
        with pytest.raises(ValueError, match="a 720p disc does not go with"):
            q.build_project(sources, **infos, copy_bonus=True, video_format=VideoFormat.HD_720)


# --------------------------------------------------------------------------- #
# The options
# --------------------------------------------------------------------------- #
def parser_of(copy_tool: ModuleType) -> argparse.ArgumentParser:
    """The options that ``--copy`` meets, as the main script declares them."""
    parser = argparse.ArgumentParser(prog="tool")
    for name in ("music", "interlaced", "fields", "keep-audio", "loudness"):
        parser.add_argument(f"--{name}", action="store_true")
    parser.add_argument("--cadence", choices=["25", "29.97"])
    parser.add_argument("--video-format", choices=["1080", "720"], default="1080")
    copy_tool.add_arguments(parser)
    return parser


def parsed(copy_tool: ModuleType, *arguments: str) -> argparse.Namespace:
    return parser_of(copy_tool).parse_args(arguments)


ASKED = [
    (["--music"], "--music"),
    (["--interlaced"], "--interlaced"),
    (["--fields"], "--fields"),
    (["--keep-audio"], "--keep-audio"),
    (["--loudness"], "--loudness"),
    (["--cadence", "25"], "--cadence"),
    (["--video-format", "720"], "--video-format 720"),
]


class TestOptions:
    def test_without_the_option_there_is_no_copy(self, copy_tool: ModuleType) -> None:
        args = parsed(copy_tool)
        assert copy_tool.selected(args) is None and copy_tool.refusal(args) is None

    def test_the_option_alone_is_the_bonus_that_a_player_played(
        self, copy_tool: ModuleType
    ) -> None:
        found = copy_tool.selected(parsed(copy_tool, "--copy"))
        assert found is qc.variant("1080p23.976") and found.key == qc.DEFAULT

    @EVERY
    def test_each_format_is_chosen_by_its_name(self, copy_tool: ModuleType, key: str) -> None:
        for arguments in (["--copy", key], [f"--copy={key}"]):
            args = parsed(copy_tool, *arguments)
            assert copy_tool.selected(args) is qc.variant(key)
            assert copy_tool.refusal(args) is None

    def test_the_option_may_come_last_or_before_another(self, copy_tool: ModuleType) -> None:
        assert copy_tool.selected(parsed(copy_tool, "--music", "--copy")).key == qc.DEFAULT
        assert copy_tool.selected(parsed(copy_tool, "--copy", "--music")).key == qc.DEFAULT
        assert (
            copy_tool.selected(parsed(copy_tool, "--copy", "1080i25", "--fields")).key == "1080i25"
        )

    @pytest.mark.parametrize("key", ["1080", "1080p", "720p24", "all", "1080p23.976x"])
    def test_a_format_that_is_none_exits_2(
        self, copy_tool: ModuleType, capsys: pytest.CaptureFixture[str], key: str
    ) -> None:
        with pytest.raises(SystemExit) as stop:
            parsed(copy_tool, "--copy", key)
        assert stop.value.code == 2
        assert "invalid choice" in capsys.readouterr().err

    def test_the_help_names_every_format_and_the_default(self, copy_tool: ModuleType) -> None:
        text = " ".join(parser_of(copy_tool).format_help().split())
        assert all(key in text for key in KEYS)
        assert "default 1080p23.976" in text and "tried alone" in text

    def test_the_default_format_goes_with_what_it_always_went_with(
        self, copy_tool: ModuleType
    ) -> None:
        # the others refuse it by themselves, it does not refuse them
        for arguments, _ in ASKED:
            assert copy_tool.refusal(parsed(copy_tool, "--copy", *arguments)) is None
        assert copy_tool.refusal(parsed(copy_tool, "--copy", "1080p23.976", "--music")) is None

    @OTHER
    @pytest.mark.parametrize(("arguments", "named"), ASKED)
    def test_each_other_format_is_tried_alone(
        self, copy_tool: ModuleType, key: str, arguments: list[str], named: str
    ) -> None:
        why = copy_tool.refusal(parsed(copy_tool, "--copy", key, *arguments))
        assert why is not None
        assert why.startswith(f"--copy {key} does not go with {named}:")
        assert "must be tried alone" in why

    def test_the_first_option_met_is_the_one_named(self, copy_tool: ModuleType) -> None:
        args = parsed(copy_tool, "--loudness", "--copy", "720p50", "--music", "--cadence", "25")
        assert copy_tool.refusal(args).startswith("--copy 720p50 does not go with --music:")  # type: ignore[union-attr]
        args = parsed(copy_tool, "--copy", "720p50", "--loudness", "--video-format", "720")
        assert copy_tool.refusal(args).startswith("--copy 720p50 does not go with --loudness:")  # type: ignore[union-attr]

    def test_a_1080_video_format_is_no_objection(self, copy_tool: ModuleType) -> None:
        args = parsed(copy_tool, "--copy", "1080i25", "--video-format", "1080")
        assert copy_tool.refusal(args) is None


# --------------------------------------------------------------------------- #
# The words
# --------------------------------------------------------------------------- #
class TestWords:
    def test_the_banner_of_the_default_one_is_the_one_it_always_had(
        self, copy_tool: ModuleType
    ) -> None:
        assert copy_tool.banner(qc.variant(qc.DEFAULT)) == [
            "> **Bonus copied without re-encoding** (`--copy`, experimental): its video is the"
            " file's, examined picture by picture — checklist G at the end.",
            "",
        ]

    @OTHER
    def test_the_banner_of_another_one_says_it_is_not_tried(
        self, copy_tool: ModuleType, key: str
    ) -> None:
        lines = copy_tool.banner(qc.variant(key))
        text = " ".join(lines)
        assert (
            lines[-1] == "" and f"(`--copy {key}`, experimental, not tried on a player yet)" in text
        )
        assert "checklist G" in text and copy_tool.description(qc.variant(key)) in text

    @pytest.mark.parametrize(
        ("key", "text"),
        [
            ("1080p23.976", "1920×1080 progressive at 23.976 pictures a second"),
            ("1440x1080p23.976", "1440×1080 progressive (pixels 4:3) at 23.976 pictures a second"),
            ("1080i25", "1920×1080 interlaced at 25 pictures a second"),
            ("720p59.94", "1280×720 progressive at 59.94 pictures a second"),
        ],
    )
    def test_a_format_in_words(self, copy_tool: ModuleType, key: str, text: str) -> None:
        assert copy_tool.description(qc.variant(key)) == text

    @EVERY
    def test_each_format_declares_what_a_player_reads(
        self, copy_tool: ModuleType, key: str
    ) -> None:
        assert copy_tool.DECLARED[key] == CODES[key]

    def test_there_is_a_declaration_for_each_format_and_no_more(
        self, copy_tool: ModuleType
    ) -> None:
        assert list(copy_tool.DECLARED) == KEYS


# --------------------------------------------------------------------------- #
# The checklist G
# --------------------------------------------------------------------------- #
def block() -> str:
    text = GRID.read_text(encoding="utf-8")
    return text[
        text.index("<!-- copie -->") + len("<!-- copie -->") : text.index("<!-- /copie -->")
    ]


def rows(text: str) -> list[str]:
    return [line for line in text.splitlines() if re.match(r"^\| G\d+ \|", line)]


class TestChecklist:
    def test_it_follows_the_grid_between_its_markers(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        assert text.count("<!-- copie -->") == text.count("<!-- /copie -->") == 1
        assert text.index("<!-- /grille -->") < text.index("<!-- copie -->")
        assert text.index("<!-- /copie -->") < text.index("<!-- musique -->")

    def test_the_tool_reads_the_markers_of_the_document(self, copy_tool: ModuleType) -> None:
        assert (copy_tool.START, copy_tool.END) == ("<!-- copie -->", "<!-- /copie -->")

    def test_there_are_nine_rows_numbered_from_g1(self) -> None:
        found = rows(block())
        assert [row.split(" | ")[0] for row in found] == [f"| G{k}" for k in range(1, 10)]
        assert all(len(row.strip().strip("|").split("|")) == 6 for row in found)

    def test_the_first_three_are_those_of_every_copy_and_name_no_format(self) -> None:
        for row in rows(block())[:3]:
            assert "--copy" not in row
        assert "watch it to the end (3:05)" in rows(block())[0]
        assert "CHAPITRE 2 / 2" in rows(block())[1] and q.clock(q.FULL.bonus_chapters[1]) in block()

    def test_each_other_row_is_that_of_one_format_in_the_order_of_the_table(self) -> None:
        tags = [re.findall(r"`--copy ([^`\s]+)`", row) for row in rows(block())[3:]]
        assert tags == [[key] for key in OTHERS]

    def test_each_other_row_says_that_it_is_not_tried_on_a_player_yet(self) -> None:
        for row in rows(block())[3:]:
            tests = row.strip().strip("|").split("|")[3].strip()
            assert tests.endswith("Not tried on a player yet"), row

    def test_what_a_row_expects_is_what_its_format_is(self) -> None:
        found = dict(zip(OTHERS, rows(block())[3:], strict=True))
        assert "1440×1080" in found["1440x1080p23.976"] and "4:3" in found["1440x1080p23.976"]
        assert "1080i (50 Hz)" in found["1080i25"] and "top field first" in found["1080i25"]
        assert "1080i (60 Hz)" in found["1080i29.97"] and "29.97" in found["1080i29.97"]
        for key, hertz in (("720p23.976", "24"), ("720p50", "50"), ("720p59.94", "60")):
            assert f"720p ({hertz} Hz)" in found[key] and "1280×720" in found[key]

    def test_the_default_disc_has_the_three_rows_that_it_always_had(
        self, copy_tool: ModuleType
    ) -> None:
        text = copy_tool.checklist(block(), qc.variant(qc.DEFAULT))
        assert [row.split(" | ")[0] for row in rows(text)] == ["| G1", "| G2", "| G3"]
        assert text.splitlines()[:3] == block().splitlines()[:3]  # the heading, as it is
        assert text.rstrip().endswith("| | |") and "G4" not in text

    @OTHER
    def test_another_disc_has_the_three_and_its_own_row(
        self, copy_tool: ModuleType, key: str
    ) -> None:
        text = copy_tool.checklist(block(), qc.variant(key))
        found = rows(text)
        assert [row.split(" | ")[0] for row in found[:3]] == ["| G1", "| G2", "| G3"]
        assert len(found) == 4 and f"`--copy {key}`" in found[3]
        # the rest of the checklist (its heading, its sentence, its table head) is kept
        assert [line for line in text.splitlines() if line not in rows(block())] == [
            line for line in block().splitlines() if line not in rows(block())
        ]

    def test_a_line_that_names_no_row_stays(self, copy_tool: ModuleType) -> None:
        lines = ["### G.", "", "see `--copy 1080i25`", "| G1 | a |"]
        text = "\n".join([*lines, "| G2 | `--copy 720p50` |", "| H1 | `--copy 720p50` |"])
        assert copy_tool.checklist(text, qc.variant("1080i25")).splitlines() == [
            "### G.", "", "see `--copy 1080i25`", "| G1 | a |", "| H1 | `--copy 720p50` |",
        ]  # fmt: skip

    def test_the_document_says_what_the_option_is(self) -> None:
        text = " ".join(GRID.read_text(encoding="utf-8").split())
        assert "`--copy`" in text.split("<!-- grille -->")[0]


def flat(text: str) -> str:
    """``text`` on one line, without its bold and code marks: a sentence broken over two lines of
    the Markdown is no other sentence.
    """
    return " ".join(text.replace("**", "").replace("`", "").split())


def document() -> str:
    return GRID.read_text(encoding="utf-8")


def cells(row: str) -> list[str]:
    return [cell.strip() for cell in row.strip().strip("|").split("|")]


class TestTheDocumentSaysWhatWasPlayed:
    """``docs/QUALIFICATION.md`` keeps the history exact: a copied 1080p video at 23.976 passed
    G1 to G3 on the LG BD350 and played on the Panasonic DP-UB150; no other format was tried.
    """

    def test_the_checklist_says_what_has_been_played_and_what_has_not(self) -> None:
        said = flat(block().split("| No. |")[0])
        assert "A copied video in 1080p at 23.976 — G1 to G3 — passed on the LG BD350" in said
        assert "(a disc of 1.0.0rc1, 2026-12-08)" in said
        assert "played on the Panasonic DP-UB150 (a disc of 1.0.0, 2026-12-10)" in said
        assert "No other format has been tried on any player" in said
        assert "the row of each other format says so" in said
        assert "the copy stays experimental" in said
        assert "not tried on a player yet" not in said  # the sheet of the played disc

    def test_the_dates_are_those_that_section_5_records(self) -> None:
        text = document()
        assert "### Discs of release candidate 1.0.0rc1 — built on 2026-12-08" in text
        assert "### A disc of 1.0.0 on a second player, a Panasonic DP-UB150 — 2026-12-10" in text
        assert "* **Disc with the copied bonus**: G1 to G3 pass" in text

    def test_no_result_is_written_in_the_document(self) -> None:
        """The results of a trial are written on the sheet of the disc, not in the document."""
        for row in rows(block()):
            assert cells(row)[4:] == ["", ""], row

    def test_a_row_of_a_format_that_no_player_has_played_claims_no_pass(self) -> None:
        for row in rows(block())[3:]:
            assert not re.search(r"\b(passed|passes|works|played well)\b", row), row
            assert cells(row)[3].endswith(". Not tried on a player yet"), row

    def test_the_hertz_that_a_row_says_follow_from_the_table(self) -> None:
        """ "1080i (50 Hz)", "720p (60 Hz)": the pictures a second of a progressive format, the
        fields of an interlaced one, as a TV says them.
        """
        found = dict(zip(OTHERS, rows(block())[3:], strict=True))
        for key in OTHERS[1:]:
            found_variant = qc.variant(key)
            hertz = round(found_variant.rate.value * (2 if found_variant.interlaced else 1))
            height = found_variant.size[1]
            word = f"{height}{'i' if found_variant.interlaced else 'p'}"
            assert f"{word} ({hertz} Hz)" in found[key], key

    @OTHER
    def test_the_sheet_of_a_disc_has_its_row_as_the_document_has_it(
        self, copy_tool: ModuleType, key: str
    ) -> None:
        found = dict(zip(OTHERS, rows(block())[3:], strict=True))
        sheet = copy_tool.checklist(block(), qc.variant(key))
        assert rows(sheet) == [*rows(block())[:3], found[key]]
        assert all(sheet.count(row) == 1 for row in rows(sheet))

    def test_the_paragraph_of_the_tool_names_the_option_and_every_format(self) -> None:
        said = paragraph_of_the_option()
        for key in KEYS:
            assert key in said, key
        assert "Since 1.3.0, --copy FORMAT" in said and "1.2.0" not in said
        assert "None of those six formats has been tried on a player yet" in said
        assert "a player has played such a copy (§5)" in said
        assert "--copy alone is the disc that it has always made" in said

    def test_it_says_that_a_format_other_than_the_default_is_tried_alone(self) -> None:
        said = paragraph_of_the_option()
        assert "is tried alone" in said and "with status 2" in said
        refused = said.split("does not go with ")[1].split(" (the disc is")[0]
        for _, option in ASKED:
            assert option in refused, option

    def test_the_landmarks_of_section_4_say_which_rows_a_player_has_passed(self) -> None:
        text = flat(document())
        assert (
            "G1 to G3 (--copy disc, in every format): the copied stream" in text
            and "They passed for 1080p at 23.976 on the LG BD350 (§5); the copy stays experimental"
            in text
        )
        landmark = text.split("G4 to G9 (--copy FORMAT disc")[1].split("H1 to H5")[0]
        assert "none tried on a player yet" in landmark
        for key in OTHERS:
            video_format, rate_code = CODES[key]
            assert f"{video_format} and {rate_code}" in landmark or str(rate_code) in landmark, key


def paragraph_of_the_option() -> str:
    """The paragraph of step 1 that tells what ``--copy [FORMAT]`` makes, on one line."""
    found = [p for p in document().split("\n\n") if p.startswith("`--copy [FORMAT]` makes")]
    assert len(found) == 1
    return flat(found[0])


class TestTheTools:
    def test_the_modules_are_short_enough_to_read(self) -> None:
        assert len((TOOLS / "qualification_copy.py").read_text(encoding="utf-8").splitlines()) < 600
        source = ROOT / "src" / "bdstyler" / "core" / "qualification_copy.py"
        assert len(source.read_text(encoding="utf-8").splitlines()) < 300

    def test_the_main_script_keeps_the_copy_in_its_module(self) -> None:
        text = (TOOLS / "make_qualification_disc.py").read_text(encoding="utf-8")
        assert "import qualification_copy as copy_tool" in text
        assert "def check_copied_bonus" not in text and "COPY_START" not in text
