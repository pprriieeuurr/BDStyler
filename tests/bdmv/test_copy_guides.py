"""What the English guides, the reference and the README say of the copy of a video is the table
of the copy (``bdmv/copy_rules.py``): the formats of its rows, none that it has not, what has been
played by a player (a copy in 1080p at 23.976, nothing else), and none of the sentences that were
true of the copy before 1.3.0.

The guides in French, German, Spanish and Italian are the translations of these pages and are made
again by the pass that translates the documents: they are not read here. ``docs/BLURAY_MENUS.md``
and ``docs/ARCHITECTURE.md`` are read by ``test_copy_rules.py``, the checklist of the qualification
disc by ``tests/core/test_qualification_copy.py``.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from bdstyler.bdmv.copy_rules import COPY_RULES

ROOT = Path(__file__).resolve().parents[2]

README = "README.md"
USER_VIDEOS = "docs/user-guide/en/05-videos-and-titles.md"
USER_DISC = "docs/user-guide/en/09-making-the-disc.md"
ADVANCED_VIDEO = "docs/advanced-guide/02-video-and-audio.md"
ADVANCED_CLI = "docs/advanced-guide/07-command-line.md"
ADVANCED_LIMITS = "docs/advanced-guide/10-compatibility-and-limits.md"
CHECKS = "docs/reference/checks.md"
PROJECT_FILE = "docs/reference/project-file.md"
QUALIFICATION = "docs/QUALIFICATION.md"
EDITED = (
    README,
    USER_VIDEOS,
    USER_DISC,
    ADVANCED_VIDEO,
    ADVANCED_CLI,
    ADVANCED_LIMITS,
    CHECKS,
    PROJECT_FILE,
    QUALIFICATION,
)


def flat(path: str) -> str:
    """The text of a page on one line, without its bold and code marks, and with its sizes
    written as ``1440×1080`` (the guides put spaces around the sign): a sentence broken over two
    lines of the Markdown, or a size spaced out, is no other sentence.
    """
    text = (ROOT / path).read_text(encoding="utf-8").replace("**", "").replace("`", "")
    return " ".join(text.split()).replace(" × ", "×")


def lines(path: str) -> list[str]:
    """The lines of a page, as ``flat`` reads it (the lines of a table, which ``flat`` runs
    together).
    """
    text = (ROOT / path).read_text(encoding="utf-8").replace("**", "").replace("`", "")
    text = text.replace(" × ", "×")
    return text.splitlines()


def between(text: str, start: str, end: str) -> str:
    """What ``text`` says from ``start`` (kept) to the first ``end`` after it."""
    at = text.index(start)
    return text[at : text.index(end, at + len(start))]


def copy_bullet() -> str:
    """The setting "Copy without re-encoding" of the user guide (page of the videos, "Play")."""
    return between(
        flat(USER_VIDEOS), "Copy without re-encoding (experimental): a video", "* Deinterlacing:"
    )


def copy_section() -> str:
    """The section of the advanced guide that is about the copy."""
    return between(
        flat(ADVANCED_VIDEO),
        "## Copy without re-encoding (experimental)",
        "## Detecting chapters in the picture and the sound",
    )


def limits_bullet() -> str:
    """The sentence of the page of the limits that says what the copy takes."""
    return between(
        flat(ADVANCED_LIMITS), "The copy without re-encoding is experimental", "The sound"
    )


#: A row of the table of the advanced guide, said by its numbers and its words of scan.
ROW = re.compile(r"(\d+)×(\d+) (progressive|interlaced) at (\d+(?:\.\d+)?)")


class TestWhatIsNoLongerSaid:
    """Sentences that were true of the copy of 1.0 to 1.2 and are false now."""

    STALE = (
        "no copying without re-encoding",
        "no copy without re-encoding",
        "copying without re-encoding is not yet supported on a 720p disc",
        "interlaced video is never copied",
        "an interlaced video is never copied",
        "1080p at 23.976 for now",
        "has been played by one set-top player only",
        "One set-top player has played a copied video so far",
        "takes only H.264 at 1920×1080, progressive, 23.976 frames per second",
        "a 720p video cannot be copied yet",
        "the only copy allowed in 1.0",
        "a video cannot be copied onto it",
        "is encoded instead when its video is interlaced",
        "until they pass, the copy stays experimental",
        "is refused for a title that asks for its fields",
        "with Always deinterlace or Native 1080i, BDStyler converts it instead of copying it",
    )

    @pytest.mark.parametrize("path", EDITED)
    def test_the_page_does_not_say_it(self, path: str) -> None:
        text = flat(path)
        for sentence in self.STALE:
            assert sentence not in text, (path, sentence)

    def test_the_list_of_pages_has_every_page_that_said_it(self) -> None:
        """The pages that held one of the sentences are all read: the list is not a hope."""
        said = {
            "docs/advanced-guide/02-video-and-audio.md",
            "docs/advanced-guide/07-command-line.md",
            "docs/advanced-guide/10-compatibility-and-limits.md",
            "docs/reference/checks.md",
            "docs/reference/project-file.md",
            "docs/user-guide/en/05-videos-and-titles.md",
            "docs/user-guide/en/09-making-the-disc.md",
            "README.md",
            "docs/QUALIFICATION.md",
        }
        assert said == set(EDITED)


class TestTheUserGuide:
    def test_the_setting_names_every_size_and_every_rate_of_the_table(self) -> None:
        said = copy_bullet()
        for rule in COPY_RULES:
            width, height = rule.size
            assert f"{width}×{height}" in said, rule
            assert re.search(rf"(?<![\d.]){re.escape(rule.rate.label)}(?![\d.])", said), rule

    def test_the_setting_says_that_the_anamorphic_row_is_shown_at_16_9(self) -> None:
        assert "pixels flagged 4:3" in copy_bullet() and "16:9" in copy_bullet()

    def test_the_setting_says_since_which_release(self) -> None:
        assert "Since BDStyler 1.3.0" in copy_bullet() and "1.2.0" not in copy_bullet()

    def test_the_setting_says_what_is_left_out(self) -> None:
        said = copy_bullet()
        assert "24 frames per second" in said and "field pictures" in said
        assert "flagged interlaced" in said and "720p video on a 1080 disc" in said

    def test_the_setting_says_that_every_format_is_experimental_and_which_was_played(self) -> None:
        said = copy_bullet()
        assert "Every format is experimental" in said
        assert "1080p video at 23.976 has been played by two set-top players" in said
        assert "no other copied format has been tried on any player yet" in said

    def test_a_720p_disc_says_which_video_it_copies(self) -> None:
        for path in (USER_VIDEOS, USER_DISC):
            text = flat(path)
            assert "already 1280×720, progressive, at the rate of the disc" in text, path

    def test_native_1080i_says_that_an_interlaced_copy_keeps_its_half_pictures(self) -> None:
        text = flat(USER_VIDEOS)
        assert "With Copy without re-encoding, an interlaced video that the copy accepts" in text
        assert "goes through no filter" in text and "With Always deinterlace" in text


class TestTheAdvancedGuide:
    def lines_of_the_table(self) -> list[str]:
        return [line for line in lines(ADVANCED_VIDEO) if line.startswith("|") and ROW.search(line)]

    def test_the_section_has_one_line_for_each_row_of_the_table_and_no_other(self) -> None:
        said = [ROW.search(line) for line in self.lines_of_the_table()]
        assert [(int(m[1]), int(m[2]), m[3], m[4]) for m in said if m] == [
            (*rule.size, rule.scan.value, rule.rate.label) for rule in COPY_RULES
        ]

    def test_the_pixels_of_each_row_are_those_of_the_table(self) -> None:
        for rule, line in zip(COPY_RULES, self.lines_of_the_table(), strict=True):
            anamorphic = "4:3" in line
            assert anamorphic is (not rule.square_pixels), line
            assert ("square" in line) is rule.square_pixels, line

    def test_only_the_first_row_is_said_to_have_been_played(self) -> None:
        lines = self.lines_of_the_table()
        assert "LG BD350" in lines[0] and "Panasonic DP-UB150" in lines[0]
        for line in lines[1:]:
            assert line.rstrip(" |").endswith("not tried yet"), line

    def test_the_section_says_since_which_release_and_what_is_left_out(self) -> None:
        said = copy_section()
        assert "Since 1.3.0" in said and "1.2.0" not in said
        assert "Left out: 1080p at 24 frames per second" in said and "(24, 1)" in said
        assert "1440×1080 interlaced" in said and "field pictures" in said.lower()

    def test_the_section_says_how_a_refused_copy_goes_to_the_disc(self) -> None:
        said = copy_section()
        assert "as the title would have been encoded" in said
        assert "copy of the video refused after its check" in said

    def test_the_section_says_what_a_player_played(self) -> None:
        said = copy_section()
        assert "only a copied video in 1080p at 23.976" in said
        assert "No other format has been tried on any player" in said

    def test_the_rules_are_said_to_come_from_x264_and_not_from_the_specification(self) -> None:
        assert "None of these numbers comes from the specification" in copy_section()

    def test_an_interlaced_copy_is_said_in_the_part_on_interlaced_videos(self) -> None:
        text = flat(ADVANCED_VIDEO)
        assert "copied only if the copy accepts it" in text
        assert "A copy keeps fields, it does not make them" in text

    def test_a_720p_disc_is_said_to_copy_only_what_is_already_720p(self) -> None:
        assert "A copy only of what is already 720p" in flat(ADVANCED_VIDEO)


class TestTheLimitsAndTheReference:
    def test_the_limits_say_the_rows_and_that_only_the_first_was_played(self) -> None:
        said = limits_bullet()
        assert "only 1080p at 23.976 has been played by a player" in said
        assert "Since 1.3.0" in said and "1.2.0" not in said
        for rule in COPY_RULES:
            width, height = rule.size
            assert f"{width}×{height}" in said, rule
        assert "1080p at 24 frames per second" in said and "field pictures" in said

    def test_the_table_of_the_player_results_says_which_format(self) -> None:
        text = flat(ADVANCED_LIMITS)
        assert "(experimental; 1080p at 23.976 only: no other format has been tried)" in text

    def test_the_reference_of_the_checks_lists_the_formats_of_each_disc(self) -> None:
        text = flat(CHECKS)
        assert "1920×1080 progressive at 23.976 fps, 1440×1080 progressive (pixels 4:3)" in text
        assert "1280×720 progressive at 23.976, 50 or 59.94 fps" in text
        assert "24 frames per second: the disc does not declare them" in text
        assert "copy limited for now to H.264 in …" in text
        assert "Only the first has been played by a player" in text

    def test_the_reference_of_the_checks_says_where_the_clip_is_checked(self) -> None:
        assert "made when the disc is written" in flat(CHECKS)

    def test_the_project_file_says_what_a_copied_interlaced_title_does(self) -> None:
        text = flat(PROJECT_FILE)
        assert "with auto or off an interlaced video that the copy accepts" in text
        assert "with fields it is copied too when its video is interlaced" in text
        assert "(experimental; since 1.3.0 a row of one table:" in text

    def test_the_readme_says_which_formats_and_that_only_one_was_tried(self) -> None:
        text = flat(README)
        assert "can instead be copied without re-encoding" in text
        assert "Only a 1080p copy at 23.976 has been tried on players (two)" in text
        assert "the other formats are not tried on a player yet" in text
        assert "has a variant for each (--copy FORMAT)" in text
