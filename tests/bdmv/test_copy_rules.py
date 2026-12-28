"""The table of the copy of a video (``bdmv/copy_rules.py``): its rows, what it says of them, and
that it holds nothing that ``bdmvkit`` cannot declare.
"""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler import i18n
from bdstyler.bdmv.copy_rules import (
    COPY_RULES,
    CopyRule,
    admitted_formats,
    describe,
    describe_copy,
    describe_sizes,
    forced_interlaced_rule,
    rule_for,
    rule_of,
    rule_on_some_disc,
    rules_for,
)
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    FrameRate,
    ScanType,
    VideoFormat,
    VideoStreamInfo,
)

ROOT = Path(__file__).resolve().parents[2]
HD_1080, HD_720 = VideoFormat.HD_1080, VideoFormat.HD_720
PROGRESSIVE, INTERLACED = ScanType.PROGRESSIVE, ScanType.INTERLACED


class TestTheRows:
    def test_the_formats_that_a_copy_accepts(self) -> None:
        """Every row, as docs/BLURAY_MENUS.md §8 and ``bdmvkit`` have the formats."""
        assert [
            (rule.video_format, rule.size, rule.rate, rule.scan, rule.sar) for rule in COPY_RULES
        ] == [
            (HD_1080, (1920, 1080), FPS_23_976, PROGRESSIVE, (1, 1)),
            (HD_1080, (1440, 1080), FPS_23_976, PROGRESSIVE, (4, 3)),
            (HD_1080, (1920, 1080), FPS_25, INTERLACED, (1, 1)),
            (HD_1080, (1920, 1080), FPS_29_97, INTERLACED, (1, 1)),
            (HD_720, (1280, 720), FPS_23_976, PROGRESSIVE, (1, 1)),
            (HD_720, (1280, 720), FPS_50, PROGRESSIVE, (1, 1)),
            (HD_720, (1280, 720), FPS_59_94, PROGRESSIVE, (1, 1)),
        ]

    def test_the_limits_of_the_stream_are_those_of_the_encoding_of_the_branch(self) -> None:
        assert {(r.max_refs, r.min_slices, r.max_level_idc) for r in COPY_RULES} == {(4, 4, 41)}

    def test_a_key_picture_every_second(self) -> None:
        assert [rule.key_pictures for rule in COPY_RULES] == [24, 24, 25, 30, 24, 50, 60]

    def test_the_fields_of_an_interlaced_picture_are_announced_and_those_of_the_others_not(
        self,
    ) -> None:
        assert [rule.pic_struct_required for rule in COPY_RULES] == [False] * 2 + [True] * 2 + [
            False
        ] * 3

    def test_every_row_is_shown_at_16_to_9(self) -> None:
        """1440 pixels of 4:3 across make 1920: the anamorphic row is 16:9 too."""
        assert {rule.display_ratio for rule in COPY_RULES} == {Fraction(16, 9)}
        anamorphic = rule_for(HD_1080, FPS_23_976, (1440, 1080))
        assert anamorphic is not None
        assert Fraction(*anamorphic.size) == Fraction(4, 3)  # stored as 1440 × 1080
        assert anamorphic.display_ratio == Fraction(16, 9)  # shown as 1920 across

    def test_no_row_is_there_twice(self) -> None:
        keys = [(rule.video_format, rule.rate, rule.size) for rule in COPY_RULES]
        assert len(set(keys)) == len(keys)
        assert len({describe(rule) for rule in COPY_RULES}) == len(COPY_RULES)


class TestLookingARowUp:
    def test_the_rows_of_a_disc(self) -> None:
        assert len(rules_for(HD_1080)) == 4
        assert len(rules_for(HD_720)) == 3

    def test_a_1080_disc_at_23_976_copies_whole_or_anamorphic_progressive_pictures(self) -> None:
        rows = rules_for(HD_1080, FPS_23_976)
        assert [(rule.size, rule.scan, rule.sar) for rule in rows] == [
            ((1920, 1080), PROGRESSIVE, (1, 1)),
            ((1440, 1080), PROGRESSIVE, (4, 3)),
        ]

    @pytest.mark.parametrize("rate", [FPS_25, FPS_29_97])
    def test_a_1080_disc_at_25_or_29_97_copies_interlaced_1920_by_1080_only(
        self, rate: FrameRate
    ) -> None:
        (row,) = rules_for(HD_1080, rate)
        assert (row.size, row.scan, row.rate) == ((1920, 1080), INTERLACED, rate)

    @pytest.mark.parametrize("rate", [FPS_23_976, FPS_50, FPS_59_94])
    def test_a_720_disc_copies_1280_by_720_progressive_at_its_rate(self, rate: FrameRate) -> None:
        (row,) = rules_for(HD_720, rate)
        assert (row.size, row.scan, row.sar, row.rate) == ((1280, 720), PROGRESSIVE, (1, 1), rate)

    @pytest.mark.parametrize(
        ("video_format", "rate"),
        [
            (HD_1080, FPS_24),
            (HD_720, FPS_24),
            (HD_720, FPS_25),
            (HD_720, FPS_29_97),
            (HD_1080, FPS_50),
            (HD_1080, FPS_59_94),
            (HD_1080, FrameRate(30)),
        ],
    )
    def test_a_rate_that_a_disc_does_not_declare_has_no_row(
        self, video_format: VideoFormat, rate: FrameRate
    ) -> None:
        assert rules_for(video_format, rate) == ()

    def test_the_row_of_a_size(self) -> None:
        anamorphic = rule_for(HD_1080, FPS_23_976, (1440, 1080))
        assert anamorphic is not None and anamorphic.sar == (4, 3)
        whole = rule_for(HD_1080, FPS_23_976, (1920, 1080))
        assert whole is not None and whole.sar == (1, 1)
        assert rule_for(HD_720, FPS_50, (1280, 720)) is not None

    @pytest.mark.parametrize(
        ("video_format", "rate", "size"),
        [
            (HD_1080, FPS_25, (1440, 1080)),  # the anamorphic row is progressive, at 23.976 only
            (HD_1080, FPS_23_976, (1280, 720)),
            (HD_720, FPS_50, (1920, 1080)),
            (HD_720, FPS_25, (1280, 720)),
            (HD_1080, FPS_23_976, (1920, 1088)),
        ],
    )
    def test_a_size_without_a_row(
        self, video_format: VideoFormat, rate: FrameRate, size: tuple[int, int]
    ) -> None:
        assert rule_for(video_format, rate, size) is None

    def test_the_scan_type_tells_the_rows_of_a_size_apart(self) -> None:
        interlaced = rule_for(HD_1080, FPS_25, (1920, 1080), INTERLACED)
        assert interlaced is not None and interlaced.scan is INTERLACED
        assert rule_for(HD_1080, FPS_25, (1920, 1080), PROGRESSIVE) is None
        assert rule_for(HD_1080, FPS_23_976, (1920, 1080), INTERLACED) is None
        assert rule_for(HD_720, FPS_50, (1280, 720), INTERLACED) is None
        assert rule_for(HD_720, FPS_50, (1280, 720), PROGRESSIVE) is not None


def video_of(
    *,
    rate: FrameRate | None,
    size: tuple[int, int] = (1920, 1080),
    scan: ScanType = PROGRESSIVE,
    codec: str = "h264",
) -> VideoStreamInfo:
    return VideoStreamInfo(
        index=0, codec=codec, width=size[0], height=size[1], frame_rate=rate, scan_type=scan
    )


class TestTheRowOfAVideo:
    @pytest.mark.parametrize("row", COPY_RULES, ids=lambda row: describe(row))
    def test_a_video_that_is_a_row_has_it(self, row: CopyRule) -> None:
        video = video_of(rate=row.rate, size=row.size, scan=row.scan)
        assert rule_of(video, row.video_format) is row

    @pytest.mark.parametrize(
        "changes",
        [
            {"rate": FPS_25, "scan": PROGRESSIVE},  # 1080p25: the 25 row is interlaced
            {"rate": FPS_23_976, "scan": INTERLACED},  # 1080i at 23.976: the row is progressive
            {"rate": FPS_29_97, "scan": PROGRESSIVE},
            {"rate": FPS_25, "scan": INTERLACED, "size": (1440, 1080)},
            {"rate": FPS_24},  # no disc declares 24
            {"rate": None},  # no rate announced
            {"rate": FPS_23_976, "codec": "hevc"},
            {"rate": FPS_23_976, "codec": "mpeg2video"},
        ],
        ids=str,
    )
    def test_a_video_that_is_no_row_has_none_on_a_1080_disc(self, changes: dict[str, Any]) -> None:
        assert rule_of(video_of(**changes), HD_1080) is None

    @pytest.mark.parametrize("rate", [FPS_25, FPS_29_97], ids=["25", "29.97"])
    def test_progressive_pictures_coded_as_interlaced_are_of_the_interlaced_row(
        self, rate: FrameRate
    ) -> None:
        """PsF, which a 1080i disc carries, as BDStyler's own 25 and 29.97 discs do."""
        video = replace(video_of(rate=rate), interlaced_coding=True)
        row = rule_of(video, HD_1080)
        assert row is not None and (row.rate, row.scan) == (rate, INTERLACED)
        assert rule_on_some_disc(video) is row
        assert describe_copy(video, HD_1080) == f"{describe(row)}, images progressives (PsF)"
        frames = replace(video, interlaced_coding=False)
        assert rule_of(frames, HD_1080) is None and rule_on_some_disc(frames) is None

    @pytest.mark.parametrize("rate", [FPS_25, FPS_29_97], ids=["25", "29.97"])
    def test_a_forced_copy_takes_progressive_pictures_that_the_disc_has_interlaced(
        self, rate: FrameRate
    ) -> None:
        video = replace(video_of(rate=rate), interlaced_coding=False)  # its header was read
        row = forced_interlaced_rule(video, HD_1080)
        assert row is not None and row is rule_for(HD_1080, rate, (1920, 1080), INTERLACED)
        said = f"1920×1080 progressif à {rate.label} i/s, hors norme"
        assert describe_copy(video, HD_1080) == said
        # not read (analyzed by an earlier version): it may be a PsF, and both are said
        unread = replace(video, interlaced_coding=None)
        either = f"1920×1080 à {rate.label} i/s, progressif ou PsF"
        assert describe_copy(unread, HD_1080) == either
        assert forced_interlaced_rule(video, HD_720) is None
        # PsF is the interlaced row already, and interlaced pictures are too
        assert forced_interlaced_rule(replace(video, interlaced_coding=True), HD_1080) is None
        assert forced_interlaced_rule(video_of(rate=rate, scan=INTERLACED), HD_1080) is None

    @pytest.mark.parametrize(
        "changes",
        [
            {"rate": FPS_25, "codec": "hevc"},
            {"rate": FPS_25, "size": (1440, 1080)},
            {"rate": FPS_23_976},  # a row of its own: nothing to declare otherwise
            {"rate": FPS_50},  # a copy beyond the standard of another kind
            {"rate": None},
        ],
        ids=repr,
    )
    def test_other_videos_are_not_declared_interlaced(self, changes: dict[str, Any]) -> None:
        assert forced_interlaced_rule(video_of(**changes), HD_1080) is None

    def test_the_same_video_is_a_row_of_one_disc_only(self) -> None:
        video = video_of(rate=FPS_50, size=(1280, 720))
        assert rule_of(video, HD_1080) is None
        row = rule_of(video, HD_720)
        assert row is not None and row.rate == FPS_50


class TestInWords:
    def test_a_row(self) -> None:
        assert [describe(rule) for rule in COPY_RULES] == [
            "1920×1080 progressif à 23.976 i/s",
            "1440×1080 progressif (pixels 4:3) à 23.976 i/s",
            "1920×1080 entrelacé à 25 i/s",
            "1920×1080 entrelacé à 29.97 i/s",
            "1280×720 progressif à 23.976 i/s",
            "1280×720 progressif à 50 i/s",
            "1280×720 progressif à 59.94 i/s",
        ]

    def test_the_formats_of_a_1080_disc(self) -> None:
        assert admitted_formats(HD_1080) == (
            "1920×1080 progressif à 23.976 i/s, 1440×1080 progressif (pixels 4:3) à 23.976 i/s, "
            "1920×1080 entrelacé à 25 ou 29.97 i/s"
        )

    def test_the_formats_of_a_720_disc(self) -> None:
        assert admitted_formats(HD_720) == "1280×720 progressif à 23.976, 50 ou 59.94 i/s"

    def test_the_sizes_of_some_rows(self) -> None:
        assert describe_sizes(rules_for(HD_1080, FPS_23_976)) == "1920×1080 ou 1440×1080"
        assert describe_sizes(rules_for(HD_1080, FPS_25)) == "1920×1080"
        assert describe_sizes(rules_for(HD_1080)) == "1920×1080 ou 1440×1080"
        assert describe_sizes(rules_for(HD_720)) == "1280×720"

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize(
        ("name", "expected"),
        [
            (
                "en",
                "1920×1080 progressive at 23.976 fps, 1440×1080 progressive (pixels 4:3) at "
                "23.976 fps, 1920×1080 interlaced at 25 or 29.97 fps",
            ),
            (
                "de",
                "1920×1080 progressiv bei 23.976 fps, 1440×1080 progressiv (Pixel 4:3) bei "
                "23.976 fps, 1920×1080 interlaced bei 25 oder 29.97 fps",
            ),
            (
                "es",
                "1920×1080 progresivo a 23.976 fps, 1440×1080 progresivo (píxeles 4:3) a "
                "23.976 fps, 1920×1080 entrelazado a 25 o 29.97 fps",
            ),
            (
                "it",
                "1920×1080 progressivo a 23.976 fps, 1440×1080 progressivo (pixel 4:3) a "
                "23.976 fps, 1920×1080 interlacciato a 25 o 29.97 fps",
            ),
        ],
    )
    def test_in_the_language_of_the_interface(self, name: str, expected: str) -> None:
        assert i18n.install(name) == name
        assert admitted_formats(HD_1080) == expected


class TestWhatBdmvkitDeclares:
    """The table never admits a format that the disc cannot declare: the rates of ``bdmvkit``
    0.8.0 are the only ones a clip can have, and there is no 24 images a second in them.
    """

    @pytest.fixture
    def formats(self) -> ModuleType:
        return pytest.importorskip("bdmvkit.formats")

    def test_every_rate_of_a_row_is_declared_for_its_format(self, formats: ModuleType) -> None:
        for rule in COPY_RULES:
            table = formats.FORMATS if rule.video_format is HD_1080 else formats.FORMATS_720
            assert (rule.rate.numerator, rule.rate.denominator) in table, describe(rule)

    def test_the_scan_of_a_row_is_the_video_format_that_bdmvkit_declares(
        self, formats: ModuleType
    ) -> None:
        """1080i (video format 4) at 25 and 29.97, 1080p (6) at 23.976, 720p (5) at its rates."""
        for rule in COPY_RULES:
            table = formats.FORMATS if rule.video_format is HD_1080 else formats.FORMATS_720
            declared = table[(rule.rate.numerator, rule.rate.denominator)][0]
            progressive = {HD_1080: 6, HD_720: 5}[rule.video_format]
            assert declared == (4 if rule.scan is INTERLACED else progressive), describe(rule)

    def test_there_is_no_24_images_a_second(self, formats: ModuleType) -> None:
        assert (24, 1) not in formats.FORMATS and (24, 1) not in formats.FORMATS_720
        assert all(rule.rate != FPS_24 for rule in COPY_RULES)


def section_8() -> list[str]:
    """The lines of docs/BLURAY_MENUS.md §8 (media compliance), where the copy is documented."""
    text = (ROOT / "docs" / "BLURAY_MENUS.md").read_text(encoding="utf-8")
    start = text.index("\n## 8. ")
    return text[start : text.index("\n## 9. ", start)].splitlines()


#: A row of the table of §8, said by its numbers and its words of scan, which the languages of the
#: interface do not touch: "1920×1080 interlaced at 25".
ROW_OF_THE_TABLE = re.compile(r"(\d+)×(\d+) (progressive|interlaced) at (\d+(?:\.\d+)?)")


class TestTheDocuments:
    """What docs/BLURAY_MENUS.md §8 and docs/ARCHITECTURE.md say of the copy is the table."""

    @staticmethod
    def lines_of_the_table() -> list[str]:
        return [
            line for line in section_8() if line.startswith("|") and ROW_OF_THE_TABLE.search(line)
        ]

    def test_section_8_has_one_line_for_each_row_of_the_table_and_no_other(self) -> None:
        said = [
            (int(m[1]), int(m[2]), m[3], m[4])
            for m in (ROW_OF_THE_TABLE.search(line) for line in self.lines_of_the_table())
            if m
        ]
        assert said == [(*rule.size, rule.scan.value, rule.rate.label) for rule in COPY_RULES]

    def test_each_line_gives_the_pixels_of_its_row(self) -> None:
        for rule, line in zip(COPY_RULES, self.lines_of_the_table(), strict=True):
            columns = [column.strip() for column in line.strip("|").split("|")]
            assert columns[2] == "{}:{}".format(*rule.sar), describe(rule)

    def test_each_line_gives_the_code_that_bdmvkit_declares_for_its_row(self) -> None:
        formats = pytest.importorskip("bdmvkit.formats")
        for rule, line in zip(COPY_RULES, self.lines_of_the_table(), strict=True):
            table = formats.FORMATS if rule.video_format is HD_1080 else formats.FORMATS_720
            video_format, rate_code = table[(rule.rate.numerator, rule.rate.denominator)]
            assert f"`0x{video_format:x}{rate_code:x}`" in line, describe(rule)

    def test_the_formats_that_the_table_leaves_out_are_said_to_be_left_out(self) -> None:
        text = "\n".join(section_8())
        assert "Left out" in text and "1440×1080 interlaced" in text
        assert "24" in text.split("Left out", 1)[1].splitlines()[0]

    def test_what_was_true_of_the_first_copy_is_no_longer_said(self) -> None:
        stale = (
            "A copied video is never interlaced",
            "limited for now to H.264 1080p",
            "no copied video has been played by a player yet",
            "1080p at 23.976 for now",
            "no copy of a video, no native 1080i",
        )
        for name in ("BLURAY_MENUS.md", "ARCHITECTURE.md"):
            text = (ROOT / "docs" / name).read_text(encoding="utf-8")
            flat = " ".join(text.split())  # a sentence may be broken over two lines
            for sentence in stale:
                assert sentence not in flat, (name, sentence)

    def test_the_one_format_that_was_played_is_the_only_one_said_to_be(self) -> None:
        """No document says of another row what only 1080p at 23.976 has been through."""
        said = [line for line in section_8() if "G1 to G3" in line]
        assert len(said) == 1 and "1920×1080 progressive at 23.976" in said[0]
        architecture = (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
        assert "LG BD350" in architecture and "Panasonic DP-UB150" in architecture


def test_the_table_is_read_without_qt_and_without_the_disc_libraries() -> None:
    code = (
        "import sys\n"
        "from bdstyler.bdmv import copy_rules\n"
        "print(','.join(m for m in ('PySide6', 'bdmvkit', 'udfkit') if m in sys.modules))\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True, cwd=ROOT
    )
    assert done.stdout.strip() == ""


def test_a_row_is_frozen() -> None:
    rule: CopyRule = COPY_RULES[0]
    with pytest.raises(AttributeError):
        rule.max_refs = 5  # type: ignore[misc]
