"""The options of ``--loudness``, the filter that it needs, the checklist N of
``docs/QUALIFICATION.md`` and the documents that name the disc.

The project, the levels and the judges are in ``test_qualification_loudness.py``; what needs ffmpeg
is in ``tests/integration/test_qualification_loudness.py``. What a player makes of the disc is only
said as a sentence ("Not tried on a player yet"): nothing of it was tried.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import pytest

from bdstyler.core import qualification_loudness as levels

from .qualification_support import load_tool

ROOT = Path(__file__).resolve().parents[2]
GRID = ROOT / "docs" / "QUALIFICATION.md"


@pytest.fixture
def loud(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/qualification_loudness.py``, loaded by its path; nothing stays in ``sys.modules``."""
    yield from load_tool(monkeypatch, "qualification_loudness.py")


# --------------------------------------------------------------------------- #
# The options
# --------------------------------------------------------------------------- #
def parsed(loud: ModuleType, *arguments: str) -> argparse.Namespace:
    """The options of the tool that ``--loudness`` meets, as the main script declares them."""
    parser = argparse.ArgumentParser()
    for name in ("copy", "music", "interlaced", "fields", "keep-audio"):
        parser.add_argument(f"--{name}", action="store_true")
    parser.add_argument("--cadence", choices=["25", "29.97"])
    parser.add_argument("--video-format", choices=["1080", "720"], default="1080")
    loud.add_arguments(parser)
    return parser.parse_args(arguments)


class TestOptions:
    def test_the_default_is_the_disc_that_it_always_was(self, loud: ModuleType) -> None:
        args = parsed(loud)
        assert not loud.selected(args) and loud.refusal(args) is None

    def test_the_option_is_selected(self, loud: ModuleType) -> None:
        assert loud.selected(parsed(loud, "--loudness")) is True

    def test_the_option_alone_is_not_refused(self, loud: ModuleType) -> None:
        assert loud.refusal(parsed(loud, "--loudness", "--video-format", "1080")) is None

    def test_nothing_is_refused_without_the_option(self, loud: ModuleType) -> None:
        args = parsed(loud, "--copy", "--music", "--cadence", "25", "--video-format", "720")
        assert loud.refusal(args) is None

    @pytest.mark.parametrize(
        ("other", "named"),
        [
            (["--copy"], "--copy"), (["--music"], "--music"),
            (["--interlaced"], "--interlaced"), (["--fields"], "--fields"),
            (["--keep-audio"], "--keep-audio"),
            (["--cadence", "25"], "--cadence"), (["--cadence", "29.97"], "--cadence"),
            (["--video-format", "720"], "--video-format 720"),
        ],
    )  # fmt: skip
    def test_each_option_it_does_not_go_with_is_named(
        self, loud: ModuleType, other: list[str], named: str
    ) -> None:
        why = loud.refusal(parsed(loud, "--loudness", *other))
        assert why is not None and f"--loudness does not go with {named}:" in why
        assert "its music included" in why and "must be tried alone" in why

    def test_the_first_option_found_is_the_one_named(self, loud: ModuleType) -> None:
        why = loud.refusal(parsed(loud, "--loudness", "--music", "--copy"))
        assert why is not None and "does not go with --copy:" in why
        why = loud.refusal(parsed(loud, "--loudness", "--video-format", "720", "--music"))
        assert why is not None and "does not go with --music:" in why

    def test_the_help_names_what_it_does_not_go_with(
        self, loud: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("COLUMNS", "500")  # argparse would break "--video-format" at a hyphen
        parser = argparse.ArgumentParser()
        loud.add_arguments(parser)
        text = " ".join(parser.format_help().split())
        for option in ("--copy", "--music", "--interlaced", "--fields", "--cadence",
                       "--keep-audio"):  # fmt: skip
            assert option in text
        assert "--video-format 720" in text and "not tried on a player" in text


class TestFilters:
    @staticmethod
    def listing(*names: str) -> str:
        return "\n".join(f" ... {name:<16} A->A  Something" for name in names)

    def test_a_build_with_the_meter_is_enough(
        self, loud: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(loud, "tool", lambda name: name)
        monkeypatch.setattr(loud, "run", lambda command, **kw: self.listing("volume", "ebur128"))
        loud.require_filters()

    @pytest.mark.parametrize("names", [("volume",), ("volume", "ebur128x", "loudnorm"), ()])
    def test_a_build_without_it_is_refused_with_a_sentence(
        self, loud: ModuleType, monkeypatch: pytest.MonkeyPatch, names: tuple[str, ...]
    ) -> None:
        monkeypatch.setattr(loud, "tool", lambda name: name)
        monkeypatch.setattr(loud, "run", lambda command, **kw: self.listing(*names))
        with pytest.raises(loud.QualificationError, match="must have the ebur128 filter"):
            loud.require_filters()

    def test_the_filters_are_asked_of_ffmpeg(
        self, loud: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        asked: list[list[str]] = []
        monkeypatch.setattr(loud, "tool", lambda name: name)
        monkeypatch.setattr(
            loud, "run", lambda command, **kw: asked.append(command) or self.listing("ebur128")
        )
        loud.require_filters()
        assert asked == [["ffmpeg", "-hide_banner", "-filters"]]


# --------------------------------------------------------------------------- #
# The checklist N
# --------------------------------------------------------------------------- #
def block() -> str:
    text = GRID.read_text(encoding="utf-8")
    return text[text.index("<!-- loudness -->") : text.index("<!-- /loudness -->")]


class TestGrid:
    def test_the_checklist_follows_the_others_between_its_markers(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        start, end = text.index("<!-- loudness -->"), text.index("<!-- /loudness -->")
        assert (
            text.index("<!-- /keep-audio -->") < start < end < text.index("## 4. After the trials")
        )
        assert text.count("<!-- loudness -->") == text.count("<!-- /loudness -->") == 1
        assert "### N. " in text[start:end]

    def test_the_five_rows_say_that_nothing_is_tried_on_a_player_yet(self) -> None:
        rows = [line for line in block().splitlines() if re.match(r"\| N\d \|", line)]
        assert [row.split("|")[1].strip() for row in rows] == [f"N{k}" for k in range(1, 6)]
        for row in rows:
            assert row.count("|") == 7, row  # six cells, like the other tables
            assert row.split("|")[4].strip().endswith("Not tried on a player yet"), row
            assert not row.split("|")[5].strip() and not row.split("|")[6].strip(), row
        assert "**not tried on a player yet**" in block()

    def test_the_checklist_says_what_the_disc_is(self) -> None:
        text = " ".join(block().split())
        for wanted in ("-35 LUFS", "-30", "-12", "-20", "-23 LUFS", "-2 dBTP", "ebur128",
                       "about 1 LU", "Sections A to F apply as they are",
                       "title.audio_reencoded_loudness"):  # fmt: skip
            assert wanted in text, wanted
        for value in levels.LOUDNESS_LEVELS:
            assert f"{value:.0f}" in text, value  # the levels that the tool makes are the ones said

    def test_the_introduction_says_how_to_make_the_disc_and_how_not_to(self) -> None:
        intro = " ".join(GRID.read_text(encoding="utf-8").split("<!-- grille -->")[0].split())
        for wanted in (
            "`--loudness`", "since 1.3.0", "not tried on a player yet", "ebur128",
            "without `--draft`", "-23 LUFS", "within 1 LU", "checklist N", "qualification-volume",
        ):  # fmt: skip
            assert wanted in intro, wanted
        after = intro.split("`--loudness` does not go with")[1][:260]
        for other in ("`--copy`", "`--music`", "`--interlaced`", "`--fields`", "`--cadence`",
                      "`--keep-audio`", "`--video-format 720`"):  # fmt: skip
            assert other in after, other
        assert "1.2.0" not in intro.split("`--loudness` makes")[1].split("## 2. Burning")[0]

    def test_the_checklists_before_the_grid_point_at_it(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        before = " ".join(text.split("<!-- grille -->")[0].split())
        assert (
            "G to Q and S" in before
            and "**N** the one of a disc whose sounds were brought" in before
        )
        landmarks = text.split("### A. Recognition")[0]
        assert "`--loudness`" in landmarks and "(section N)" in landmarks

    def test_the_part_after_the_trials_has_its_paragraph(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        assert "* **N1 to N5** (`--loudness` disc)" in text
        assert text.index("* **M1 to M7**") < text.index("* **N1 to N5**")
        assert text.index("* **N1 to N5**") < text.index("* **I1, I2**")

    def test_the_architecture_names_the_files_and_the_deviation(self) -> None:
        text = " ".join((ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8").split())
        for wanted in (
            "├─ tools/qualification_loudness.py its `--loudness` variant",
            "qualification_loudness.py ✅", "Loudness: two passes, constant gain",
            "Deviation from the issue", "`loudnorm`", "measured and never enforced", "192 kHz",
            "nothing has been tried on a player",
        ):  # fmt: skip
            assert wanted in text, wanted
