"""The judges of the copy module of the qualification tool (``tools/qualification_copy.py``), on
records that are right and on records that are wrong: what ffprobe reads, the SPS of the clip, the
md5 of its pictures against its source's, what the disc declares, and what the plan and the steps
of the writing say. Each judge is shown to fail for each way in which a copied bonus can be wrong.

The seven formats are those of ``bdstyler.bdmv.copy_rules``; what a player makes of them is not
said here: none but the first was tried. What needs ffmpeg is in
``tests/integration/test_qualification_copy.py``.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.bdmv.h264 import Sps
from bdstyler.bdmv.video_copy import VideoCopyError, VideoScan
from bdstyler.core import qualification as q
from bdstyler.core import qualification_copy as qc
from bdstyler.models import FPS_25, FPS_50, VideoFormat

from .qualification_copy_support import CODES, EVERY, OTHER, planned
from .qualification_support import load_tool, make_sources


@pytest.fixture
def copy_tool(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/qualification_copy.py``, loaded by its path; nothing stays in ``sys.modules``."""
    yield from load_tool(monkeypatch, "qualification_copy.py")


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    return replace(make_sources(tmp_path), cadence=None)


# --------------------------------------------------------------------------- #
# The judges, on records that are right and on records that are wrong
# --------------------------------------------------------------------------- #
def good_seen(copy_tool: ModuleType, found: qc.CopyVariant) -> Any:
    return copy_tool.Seen(
        codec="h264",
        size=found.size,
        rate=Fraction(found.rate.numerator, found.rate.denominator),
        pixels=Fraction(*found.rule.sar),
        order="tt" if found.interlaced else "progressive",
    )


def good_sps(found: qc.CopyVariant) -> Sps:
    return Sps(
        profile_idc=100, constraint_flags=0, level_idc=41, sps_id=0, chroma_format_idc=1,
        bit_depth_luma=8, bit_depth_chroma=8, log2_max_frame_num=4,
        frame_mbs_only=not found.interlaced, mb_adaptive_frame_field=found.interlaced,
        max_num_ref_frames=4, width=found.size[0], height=found.size[1], sar=found.rule.sar,
        timing=(found.rate.denominator, 2 * found.rate.numerator, True),
        pic_struct_present=found.interlaced,
    )  # fmt: skip


def failed(checks: list[Any]) -> list[str]:
    return [check.name for check in checks if not check.ok]


CLIP = Path("00002.m2ts")


class TestSeen:
    @EVERY
    def test_ffprobe_reads_the_format_that_was_asked(self, copy_tool: ModuleType, key: str) -> None:
        found = qc.variant(key)
        check = copy_tool.check_seen(found, CLIP, good_seen(copy_tool, found))
        assert check.ok, check.detail
        assert f"bonus is {key}" in check.name and check.name.startswith("00002.m2ts: ")

    @EVERY
    def test_each_wrong_thing_is_found(self, copy_tool: ModuleType, key: str) -> None:
        found = qc.variant(key)
        seen = good_seen(copy_tool, found)
        changes: list[dict[str, Any]] = [
            {"codec": "mpeg2video"},
            {"size": (1920, 1088)},
            {"size": (1280, 720)},
            {"rate": Fraction(24)},
            {"rate": Fraction(50)},
            {"rate": None},
            {"pixels": Fraction(1, 1)},
            {"pixels": Fraction(4, 3)},
            {"pixels": Fraction(16, 11)},
            {"pixels": None},
            {"order": "progressive"},
            {"order": "tt"},
            {"order": "bb"},
            {"order": "unknown"},
        ]
        wrongs = [replace(seen, **change) for change in changes]
        wrongs = [wrong for wrong in wrongs if wrong != seen]  # a change that is what it is
        assert len(wrongs) >= 9
        assert [w for w in wrongs if copy_tool.check_seen(found, CLIP, w).ok] == []

    @EVERY
    def test_no_video_is_found(self, copy_tool: ModuleType, key: str) -> None:
        check = copy_tool.check_seen(qc.variant(key), CLIP, None)
        assert not check.ok and check.detail == "no video"

    def test_the_text_says_what_was_read(self, copy_tool: ModuleType) -> None:
        found = qc.variant("1080i29.97")
        text = good_seen(copy_tool, found).text
        assert text == "h264 1920×1080 at 30000/1001, pixels 1:1, tt"
        assert replace(good_seen(copy_tool, found), pixels=None, rate=None).text == (
            "h264 1920×1080 at no rate, pixels none, tt"
        )

    @pytest.mark.parametrize(
        ("text", "wanted"),
        [("24000/1001", Fraction(24000, 1001)), ("25/1", Fraction(25)), ("4:3", Fraction(4, 3))],
    )
    def test_a_ratio_as_ffprobe_writes_it(
        self, copy_tool: ModuleType, text: str, wanted: Fraction
    ) -> None:
        assert copy_tool._fraction(text, "/" if "/" in text else ":") == wanted

    @pytest.mark.parametrize("text", ["0/1", "0:1", "N/A", "", "1/0", None, "a/b"])
    def test_a_ratio_that_is_none_is_none(self, copy_tool: ModuleType, text: str | None) -> None:
        assert copy_tool._fraction(text, "/") is None and copy_tool._fraction(text, ":") is None


class TestSps:
    @EVERY
    def test_the_sps_of_the_format_is_that_of_the_format(
        self, copy_tool: ModuleType, key: str
    ) -> None:
        found = qc.variant(key)
        check = copy_tool.check_sps(found, CLIP, good_sps(found))
        assert check.ok, check.detail
        assert check.name == f"00002.m2ts: SPS of the bonus is that of {key}"

    @EVERY
    def test_each_wrong_thing_is_found(self, copy_tool: ModuleType, key: str) -> None:
        found = qc.variant(key)
        sps = good_sps(found)
        changes: list[dict[str, Any]] = [
            {"width": 1280},
            {"width": 1440},
            {"height": 1088},
            {"height": 720},
            {"sar": (4, 3)},
            {"sar": (1, 1)},
            {"sar": (16, 11)},
            {"timing": (1001, 2 * 24000, True)},
            {"timing": (1, 2 * 25, True)},
            {"timing": (1001, 2 * 60000, True)},
            {"timing": None},
            {"frame_mbs_only": True},
            {"frame_mbs_only": False},
            {"pic_struct_present": True},
            {"pic_struct_present": False},
        ]
        wrongs = [replace(sps, **change) for change in changes]
        wrongs = [wrong for wrong in wrongs if wrong != sps]  # a change that is what it is
        assert len(wrongs) >= 9
        assert [w for w in wrongs if copy_tool.check_sps(found, CLIP, w).ok] == []

    @pytest.mark.parametrize("key", ["1080p23.976", "720p50"])
    def test_pixels_that_are_not_said_are_square(self, copy_tool: ModuleType, key: str) -> None:
        found = qc.variant(key)
        assert copy_tool.check_sps(found, CLIP, replace(good_sps(found), sar=None)).ok

    def test_pixels_that_are_not_said_are_not_anamorphic(self, copy_tool: ModuleType) -> None:
        found = qc.variant("1440x1080p23.976")
        assert not copy_tool.check_sps(found, CLIP, replace(good_sps(found), sar=None)).ok

    def test_no_sps_is_found(self, copy_tool: ModuleType) -> None:
        check = copy_tool.check_sps(qc.variant("1080i25"), CLIP, None)
        assert not check.ok and check.detail == "no SPS read"


class TestPictures:
    def test_the_same_pictures_in_the_same_order_are_one_video(self, copy_tool: ModuleType) -> None:
        pictures = [f"{k:032x}" for k in range(12)]
        check = copy_tool.check_same_pictures(CLIP, pictures, list(pictures))
        assert check.ok and check.detail == "12 pictures, all the same"

    @pytest.mark.parametrize(
        ("source", "written", "where"),
        [
            (list("abc"), list("abd"), "the first difference at picture 3"),
            (list("abc"), list("xbc"), "the first difference at picture 1"),
            (list("abc"), list("acb"), "the first difference at picture 2"),
            (list("abc"), list("ab"), ""),
            (list("abc"), list("abcd"), ""),
            (list("abc"), [], ""),
        ],
    )
    def test_a_video_that_was_encoded_again_is_found(
        self, copy_tool: ModuleType, source: list[str], written: list[str], where: str
    ) -> None:
        check = copy_tool.check_same_pictures(CLIP, source, written)
        assert not check.ok and where in check.detail
        assert f"{len(source)} pictures in the source, {len(written)} in the clip" in check.detail

    def test_nothing_read_from_the_source_proves_nothing(self, copy_tool: ModuleType) -> None:
        assert not copy_tool.check_same_pictures(CLIP, [], []).ok


def read_of(found: qc.CopyVariant) -> dict[str, Any]:
    """What ``qualification_720.declared`` reads from a disc of ``found`` that is right."""
    code = CODES[found.key]
    return {
        "index": {code}, "clips": {code}, "playlists": {code},
        "menus": {(*found.frame, code[1])}, "files": (5, 9),
    }  # fmt: skip


class TestDeclared:
    @EVERY
    def test_a_disc_that_says_what_it_is(self, copy_tool: ModuleType, key: str) -> None:
        found = qc.variant(key)
        checks = copy_tool.check_declared(found, read_of(found))
        assert failed(checks) == []
        assert checks[0].name == f"disc: {key} declared (index.bdmv, 5 CLPI, 9 PlayLists)"
        size = found.frame
        assert checks[1].name == (
            f"menus: IG plane {size[0]}×{size[1]} at rate code {CODES[key][1]} (ICS of each menu)"
        )

    @EVERY
    @pytest.mark.parametrize("where", ["index", "clips", "playlists"])
    def test_each_file_that_says_another_format_is_found(
        self, copy_tool: ModuleType, key: str, where: str
    ) -> None:
        found = qc.variant(key)
        for other in (code for code in set(CODES.values()) if code != CODES[key]):
            read = read_of(found) | {where: {other}}
            assert failed(copy_tool.check_declared(found, read)) == [
                f"disc: {key} declared (index.bdmv, 5 CLPI, 9 PlayLists)"
            ]

    @EVERY
    def test_a_disc_that_says_two_things_is_found(self, copy_tool: ModuleType, key: str) -> None:
        found = qc.variant(key)
        read = read_of(found) | {"clips": {CODES[key], (9, 9)}}
        assert len(failed(copy_tool.check_declared(found, read))) == 1

    @EVERY
    @pytest.mark.parametrize(
        "menus",
        [set(), {(1920, 1080, 9)}, {(1280, 720, 9)}, {(3840, 2160, 1)}],
    )
    def test_menus_of_another_plane_or_rate_are_found(
        self, copy_tool: ModuleType, key: str, menus: set[tuple[int, int, int]]
    ) -> None:
        found = qc.variant(key)
        read = read_of(found) | {"menus": menus}
        assert len(failed(copy_tool.check_declared(found, read))) == 1

    @OTHER
    def test_the_menus_of_the_other_size_are_found(self, copy_tool: ModuleType, key: str) -> None:
        found = qc.variant(key)
        other = (1920, 1080) if found.frame == (1280, 720) else (1280, 720)
        read = read_of(found) | {"menus": {(*other, CODES[key][1])}}
        assert [c.ok for c in copy_tool.check_declared(found, read)] == [True, False]

    @EVERY
    def test_one_menu_that_differs_is_found(self, copy_tool: ModuleType, key: str) -> None:
        found = qc.variant(key)
        read = read_of(found)
        read["menus"] = read["menus"] | {(*found.frame, 9)}
        assert [c.ok for c in copy_tool.check_declared(found, read)] == [True, False]


STEPS = ["Encodage du film 1/2 : Film d'essai", "Copie de la vidéo du film 2/2 : Bonus"]


class TestPlanAndSteps:
    @EVERY
    def test_a_copy_that_the_plan_asked_and_the_writing_made(
        self, sources: q.QualificationSources, copy_tool: ModuleType, key: str
    ) -> None:
        found = qc.variant(key)
        plan, _ = planned(sources, key)
        checks = copy_tool.check_plan_and_steps(found, plan, STEPS, [], "500 pictures")
        assert failed(checks) == []
        assert [c.name for c in checks] == [
            "bonus: copy of its video accepted by the plan",
            "bonus: video copied, not re-encoded",
            "bonus: copied clip judged picture by picture",
        ]
        assert checks[0].detail == f"copy, announced as {copy_tool.description(found)}"
        assert checks[2].detail == "500 pictures"

    def test_a_copy_that_the_plan_refused_is_found(
        self, sources: q.QualificationSources, copy_tool: ModuleType
    ) -> None:
        found = qc.variant("1080i25")
        plan, _ = planned(sources, found.key)
        title = replace(plan.titles[1], copy_video=False)
        refused = replace(plan, titles=(plan.titles[0], title))
        assert failed(copy_tool.check_plan_and_steps(found, refused, STEPS, [], "")) == [
            "bonus: copy of its video accepted by the plan"
        ]

    def test_a_plan_that_says_nothing_of_the_format_is_found(
        self, sources: q.QualificationSources, copy_tool: ModuleType
    ) -> None:
        found = qc.variant("1080i25")
        plan, _ = planned(sources, found.key)
        silent = replace(
            plan, warnings=tuple(w for w in plan.warnings if w.code != "title.video_copied")
        )
        assert failed(copy_tool.check_plan_and_steps(found, silent, STEPS, [], "")) == [
            "bonus: copy of its video accepted by the plan"
        ]

    def test_a_plan_that_says_another_format_is_found(
        self, sources: q.QualificationSources, copy_tool: ModuleType
    ) -> None:
        plan, _ = planned(sources, "1080i25")
        assert failed(
            copy_tool.check_plan_and_steps(qc.variant("1080i29.97"), plan, STEPS, [], "")
        ) == ["bonus: copy of its video accepted by the plan"]

    def test_a_format_said_of_another_title_is_not_the_bonus(
        self, sources: q.QualificationSources, copy_tool: ModuleType
    ) -> None:
        found = qc.variant("720p50")
        plan, _ = planned(sources, found.key)
        elsewhere = tuple(replace(w, title_id=plan.titles[0].source_id) for w in plan.warnings)
        other = replace(plan, warnings=elsewhere)
        assert failed(copy_tool.check_plan_and_steps(found, other, STEPS, [], "")) == [
            "bonus: copy of its video accepted by the plan"
        ]

    def test_a_format_said_twice_is_found(
        self, sources: q.QualificationSources, copy_tool: ModuleType
    ) -> None:
        found = qc.variant("720p50")
        plan, _ = planned(sources, found.key)
        said = [w for w in plan.warnings if w.code == "title.video_copied"]
        twice = replace(plan, warnings=(*plan.warnings, *said))
        assert failed(copy_tool.check_plan_and_steps(found, twice, STEPS, [], "")) == [
            "bonus: copy of its video accepted by the plan"
        ]

    @pytest.mark.parametrize(
        ("steps", "said"),
        [
            (["Encodage du film 1/2 : Film d'essai"], "no copy step"),
            ([*STEPS, "Encodage du film 2/2 : Bonus"], "re-encoded"),
            (["Encodage du film 2/2 : Bonus"], "re-encoded"),
            ([], "no copy step"),
            (["Copie de la vidéo du film 1/2 : Film d'essai"], "no copy step"),
        ],
    )
    def test_a_video_that_was_encoded_again_is_found(
        self, sources: q.QualificationSources, copy_tool: ModuleType, steps: list[str], said: str
    ) -> None:
        found = qc.variant("1440x1080p23.976")
        plan, _ = planned(sources, found.key)
        checks = copy_tool.check_plan_and_steps(found, plan, steps, [], "")
        assert (
            failed(checks) == ["bonus: video copied, not re-encoded"] and checks[1].detail == said
        )

    def test_what_the_examination_of_the_clip_found_is_said(
        self, sources: q.QualificationSources, copy_tool: ModuleType
    ) -> None:
        found = qc.variant("720p59.94")
        plan, _ = planned(sources, found.key)
        checks = copy_tool.check_plan_and_steps(found, plan, STEPS, ["no B pictures", "HRD"], "x")
        assert failed(checks) == ["bonus: copied clip judged picture by picture"]
        assert checks[2].detail == "no B pictures; HRD"


class TestChecks:
    """``checks`` gives each judge what it reads: the clip, the source and the disc."""

    @pytest.fixture
    def read(self, copy_tool: ModuleType, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
        calls: dict[str, Any] = {
            "md5": [],
            "scan": [],
            "picture": [],
            "declared": [],
            "problems": [],
        }
        found = qc.variant("1080i25")
        scan = VideoScan(pictures=500, idr_entries=(1, 2, 3), sps=good_sps(found))

        def md5(path: Path) -> list[str]:
            calls["md5"].append(path.name)
            return ["a", "b", "c"]

        def scan_video(path: Path) -> VideoScan:
            calls["scan"].append(path.name)
            if calls.get("unreadable"):
                raise VideoCopyError("cannot read the clip")
            return scan

        def problems(scanned: VideoScan, rate: Any, video_format: Any = None) -> list[str]:
            calls["problems"].append((scanned, rate, video_format))
            return list(calls.get("found", []))

        def picture(path: Path) -> Any:
            calls["picture"].append(path.name)
            return good_seen(copy_tool, found)

        def declared(disc: Path) -> dict[str, Any]:
            calls["declared"].append(disc.name)
            return read_of(found)

        monkeypatch.setattr(copy_tool, "framemd5", md5)
        monkeypatch.setattr(copy_tool, "scan_video", scan_video)
        monkeypatch.setattr(copy_tool, "copy_problems", problems)
        monkeypatch.setattr(copy_tool, "read_picture", picture)
        monkeypatch.setattr(copy_tool, "declared", declared)
        calls["scan_result"] = scan
        return calls

    def run(
        self, copy_tool: ModuleType, sources: q.QualificationSources, steps: list[str] = STEPS
    ) -> list[Any]:
        plan, _ = planned(sources, "1080i25")
        found = qc.variant("1080i25")
        return copy_tool.checks(
            found, plan, Path("STREAM/00002.m2ts"), Path("medias/bonus.mkv"), steps, Path("disc")
        )

    def test_every_judge_reads_what_it_judges(
        self, copy_tool: ModuleType, sources: q.QualificationSources, read: dict[str, Any]
    ) -> None:
        checks = self.run(copy_tool, sources)
        assert failed(checks) == []
        assert [c.name.split(":")[0] for c in checks] == [
            "bonus", "bonus", "bonus", "00002.m2ts", "00002.m2ts", "00002.m2ts", "disc", "menus",
        ]  # fmt: skip
        # the source first, then the clip of the disc: a video copied has the pictures of its source
        assert read["md5"] == ["bonus.mkv", "00002.m2ts"]
        assert read["scan"] == ["00002.m2ts"] and read["picture"] == ["00002.m2ts"]
        assert read["declared"] == ["disc"]
        (scanned, rate, video_format) = read["problems"][0]
        assert (
            scanned is read["scan_result"]
            and rate == FPS_25
            and video_format is VideoFormat.HD_1080
        )

    def test_the_clip_is_judged_as_a_copy_of_the_format_of_the_disc(
        self, copy_tool: ModuleType, sources: q.QualificationSources, read: dict[str, Any]
    ) -> None:
        plan, _ = planned(sources, "720p50")
        found = qc.variant("720p50")
        copy_tool.checks(found, plan, Path("00002.m2ts"), Path("b.mkv"), STEPS, Path("disc"))
        assert read["problems"][0][1:] == (FPS_50, VideoFormat.HD_720)

    def test_what_the_examination_finds_is_said(
        self, copy_tool: ModuleType, sources: q.QualificationSources, read: dict[str, Any]
    ) -> None:
        read["found"] = ["a slice too many"]
        checks = self.run(copy_tool, sources)
        assert failed(checks) == ["bonus: copied clip judged picture by picture"]
        assert checks[2].detail == "a slice too many"

    def test_a_clip_that_cannot_be_read_fails_what_reads_it_and_not_the_rest(
        self, copy_tool: ModuleType, sources: q.QualificationSources, read: dict[str, Any]
    ) -> None:
        read["unreadable"] = True
        checks = self.run(copy_tool, sources)
        assert failed(checks) == [
            "bonus: copied clip judged picture by picture",
            "00002.m2ts: SPS of the bonus is that of 1080i25",
        ]
        assert checks[2].detail == "cannot read the clip" and read["problems"] == []

    def test_a_source_that_is_not_the_clip_is_found(
        self, copy_tool: ModuleType, sources: q.QualificationSources, read: dict[str, Any]
    ) -> None:
        copy_tool.framemd5 = lambda path: ["a"] if path.name == "bonus.mkv" else ["b"]
        assert failed(self.run(copy_tool, sources)) == [
            "00002.m2ts: bonus pictures are those of its source (copied bit for bit, framemd5)"
        ]
