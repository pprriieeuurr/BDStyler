"""The qualification disc made with ``--copy [FORMAT]``, really made.

Two groups. The first is quick (a few seconds of ffmpeg for each of the seven formats, no disc):
the bonus that the tool's own graph and encoding options make, its clip, and the judges of
``tools/qualification_copy.py`` that read them: each judge takes the clip of its format and
refuses the clip of every other, and is shown to refuse each way in which a copied bonus can be
wrong (the pixels flagged otherwise, whole pictures flagged interlaced instead of fields, a video
that was encoded again). The text burned into the picture (a font and the drawtext filter) is left
out there: it is cosmetic, and the second group, slow (``--run-slow``), runs the whole tool in its
short version, text included, for a 1080i disc and for a 720p one, reads the disc back, and runs
it again with a format that the writer then cannot copy, to see the checks fail.

Nothing here says what a player does with these discs: none but the first format was tried
(``docs/QUALIFICATION.md``, checklist G).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from types import ModuleType
from typing import Any, NamedTuple

import pytest

from bdstyler.bdmv.compliance import Verdict, check_copy, check_video
from bdstyler.bdmv.video_copy import VideoScan, copy_problems, scan_video
from bdstyler.core import qualification as q
from bdstyler.core import qualification_copy as qc
from bdstyler.encoders.ffprobe import probe_media

from .copy_support import bluray_options, remux
from .qualification_tools_support import TOOLS, loaded_tool, make, probe, run_ffmpeg

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]
slow = pytest.mark.slow
#: The bonus of the quick group: 3 s, its chapter at 2 s.
SPEC = replace(q.QUICK, bonus_seconds=3, bonus_chapters=(0, 2))
KEYS = list(qc.KEYS)
EVERY = pytest.mark.parametrize("key", KEYS)
CLIP = "00002.m2ts"


def no_text(
    folder: Path,
    source: str,
    seconds: int,
    heading: str,
    chapters: tuple[int, ...],
    key: str,
    rate: str = "24000/1001",
    size: tuple[int, int] = (1920, 1080),
) -> str:
    """``qualification_support.picture`` without its text: the test pattern alone."""
    return f"{source}=size={size[0]}x{size[1]}:rate={rate}:duration={seconds}"


@pytest.fixture(scope="module")
def tool() -> Iterator[ModuleType]:
    """``tools/qualification_copy.py`` loaded by its path, as the script finds it."""
    pytest.importorskip("bdmvkit")
    yield from loaded_tool("qualification_copy.py")


@pytest.fixture(scope="module")
def bare(tool: ModuleType) -> Iterator[ModuleType]:
    """The tool whose test picture has no text: no font is needed to make a bonus."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(tool, "picture", no_text)
        yield tool


class Bonus(NamedTuple):
    """The bonus of a format as the tool makes it (Matroska) and the clip made of it."""

    found: qc.CopyVariant
    source: Path
    clip: Path


class Record(NamedTuple):
    """What the judges read of a bonus and of its clip."""

    seen: Any
    scan: VideoScan
    source_md5: list[str]
    clip_md5: list[str]


@pytest.fixture(scope="module")
def every(bare: ModuleType, tmp_path_factory: pytest.TempPathFactory) -> dict[str, Bonus]:
    """The bonus of each format, its video encoded with the options of the tool."""
    made: dict[str, Bonus] = {}
    for key in KEYS:
        found = qc.variant(key)
        folder = tmp_path_factory.mktemp(f"bonus-{key}")
        graph = bare.bonus_graph(folder, SPEC, found)
        source = folder / "bonus.mkv"
        run_ffmpeg("-f", "lavfi", "-i", graph, "-an", *bare.bonus_video(found, [2]), source)
        made[key] = Bonus(found, source, remux(source, folder / CLIP))
    return made


@pytest.fixture(scope="module")
def records(every: dict[str, Bonus], bare: ModuleType) -> dict[str, Record]:
    return {
        key: Record(
            bare.read_picture(bonus.clip),
            scan_video(bonus.clip),
            bare.framemd5(bonus.source),
            bare.framemd5(bonus.clip),
        )
        for key, bonus in every.items()
    }


# --------------------------------------------------------------------------- #
# What the tool asks of the encoding
# --------------------------------------------------------------------------- #
class TestTheEncoding:
    @EVERY
    def test_an_interlaced_bonus_is_coded_in_fields_and_a_progressive_one_is_not(
        self, tool: ModuleType, key: str
    ) -> None:
        found = qc.variant(key)
        options = tool.bonus_video(found, [2])
        params = options[options.index("-x264-params") + 1]
        assert "fake-interlaced" not in params and "bluray-compat=1" in params
        assert ("tff=1:pic-struct=1" in params) is found.interlaced
        assert ("+ildct+ilme" in options) is found.interlaced
        assert ("-flags" in options) is found.interlaced

    @EVERY
    def test_it_runs_at_the_rate_of_the_disc_with_a_key_picture_a_second(
        self, tool: ModuleType, key: str
    ) -> None:
        found = qc.variant(key)
        options = tool.bonus_video(found, [2])
        assert (
            options[options.index("-r") + 1] == f"{found.rate.numerator}/{found.rate.denominator}"
        )
        assert f"keyint={found.rule.key_pictures}:" in options[options.index("-x264-params") + 1]
        assert "2" in options[options.index("-force_key_frames") + 1]
        assert options[options.index("-profile:v") + 1] == "high"
        assert options[options.index("-level") + 1] == "4.1"

    @EVERY
    def test_the_picture_is_fitted_to_the_frame_and_the_pixels_are_flagged(
        self, tool: ModuleType, key: str
    ) -> None:
        found = qc.variant(key)
        fit = tool.bonus_video(found, [2])[1]
        width, height = found.size
        assert f"scale={width}:{height}" in fit
        assert ("setsar=4/3" in fit) is (not found.rule.square_pixels)
        assert ("setsar=1," in fit) is found.rule.square_pixels
        assert ("lanczos" in fit) is (not found.rule.square_pixels)

    @EVERY
    def test_the_graph_is_at_the_frame_and_the_rate_of_the_disc(
        self, tool: ModuleType, tmp_path: Path, key: str
    ) -> None:
        found = qc.variant(key)
        graph = tool.bonus_graph(tmp_path, SPEC, found)
        width, height = found.frame
        assert "TITRE 2 · BONUS" in (tmp_path / "bonus_titre.txt").read_text(encoding="utf-8")
        assert f"smptehdbars=size={width}x{height}:rate=" in graph
        assert ("interlace=scan=tff" in graph) is found.interlaced
        rate = found.field_rate_text if found.interlaced else found.rate_text
        assert f":rate={rate}:duration={SPEC.bonus_seconds}" in graph
        assert ("color=c=white" in graph) is found.interlaced  # the bar that shows the fields


# --------------------------------------------------------------------------- #
# The bonus of each format, as its judges read it
# --------------------------------------------------------------------------- #
class TestTheBonusOfEachFormat:
    @EVERY
    def test_the_analysis_admits_the_source(self, every: dict[str, Bonus], key: str) -> None:
        found, source = every[key].found, every[key].source
        video = probe_media(source).video
        assert video is not None
        assert (video.codec, (video.width, video.height)) == ("h264", found.size)
        assert (video.scan_type, video.frame_rate) == (found.rule.scan, found.rate)
        assert video.display_aspect_ratio == "16:9"
        assert check_video(video).verdict is Verdict.KEEP
        assert check_copy(video, found.rate, found.video_format) == ()

    @EVERY
    def test_the_examination_of_the_clip_has_nothing_against_it(
        self, every: dict[str, Bonus], records: dict[str, Record], key: str
    ) -> None:
        found, scan = every[key].found, records[key].scan
        assert copy_problems(scan, found.rate, video_format=found.video_format) == []
        assert scan.pictures == round(SPEC.bonus_seconds * found.rate.value)
        assert len(scan.idr_entries) >= SPEC.bonus_seconds
        assert scan.first_pts is not None
        # the chapter of the bonus (2 s) is on a key picture
        assert any(abs((pts - scan.first_pts) / 90_000 - 2) < 0.1 for pts in scan.idr_entries)

    @EVERY
    def test_every_judge_takes_it(
        self, bare: ModuleType, every: dict[str, Bonus], records: dict[str, Record], key: str
    ) -> None:
        found, clip, record = every[key].found, every[key].clip, records[key]
        checks = [
            bare.check_seen(found, clip, record.seen),
            bare.check_sps(found, clip, record.scan.sps),
            bare.check_same_pictures(clip, record.source_md5, record.clip_md5),
        ]
        assert [(c.name, c.detail) for c in checks if not c.ok] == []
        assert len(record.source_md5) == record.scan.pictures

    @EVERY
    def test_ffprobe_says_what_the_sheet_says(self, records: dict[str, Record], key: str) -> None:
        found, seen = qc.variant(key), records[key].seen
        assert seen.text == (
            f"h264 {found.size[0]}×{found.size[1]} at {found.rate.numerator}/"
            f"{found.rate.denominator}, pixels {found.rule.sar[0]}:{found.rule.sar[1]}, "
            + ("tt" if found.interlaced else "progressive")
        )


# --------------------------------------------------------------------------- #
# Each judge refuses what is wrong
# --------------------------------------------------------------------------- #
class TestEachJudgeRefusesWhatIsWrong:
    def test_a_judge_takes_the_clip_of_its_format_and_no_other(
        self, bare: ModuleType, every: dict[str, Bonus], records: dict[str, Record]
    ) -> None:
        wrong: list[str] = []
        for judged in KEYS:
            found = qc.variant(judged)
            for key in KEYS:
                record, clip = records[key], every[key].clip
                same = judged == key
                verdicts = {
                    "ffprobe": bare.check_seen(found, clip, record.seen).ok,
                    "sps": bare.check_sps(found, clip, record.scan.sps).ok,
                    "pictures": bare.check_same_pictures(
                        clip, records[judged].source_md5, record.clip_md5
                    ).ok,
                }
                wrong += [
                    f"{judged} judges {key} by {k}" for k, ok in verdicts.items() if ok != same
                ]
        assert wrong == []

    def test_the_rate_alone_is_judged(
        self, bare: ModuleType, every: dict[str, Bonus], records: dict[str, Record]
    ) -> None:
        # the formats that differ by their rate only: two 1080i, three 720p
        for judged, key in (
            ("1080i25", "1080i29.97"),
            ("720p50", "720p59.94"),
            ("720p23.976", "720p50"),
        ):
            found, record = qc.variant(judged), records[key]
            assert not bare.check_seen(found, every[key].clip, record.seen).ok
            assert not bare.check_sps(found, every[key].clip, record.scan.sps).ok

    @pytest.mark.parametrize(
        ("key", "flagged"), [("1440x1080p23.976", "1/1"), ("1080p23.976", "4/3")]
    )
    def test_the_shape_of_the_pixels_alone_is_judged(
        self, bare: ModuleType, every: dict[str, Bonus], tmp_path: Path, key: str, flagged: str
    ) -> None:
        # the very same pictures, their pixels flagged the other way in the stream
        found = every[key].found
        clip = remux(
            every[key].source, tmp_path / CLIP, bsf=f"h264_metadata=sample_aspect_ratio={flagged}"
        )
        scan = scan_video(clip)
        assert scan.sps is not None and scan.sps.sar == tuple(map(int, flagged.split("/")))
        assert not bare.check_seen(found, clip, bare.read_picture(clip)).ok
        assert not bare.check_sps(found, clip, scan.sps).ok
        assert bare.check_same_pictures(
            clip, bare.framemd5(every[key].source), bare.framemd5(clip)
        ).ok

    def test_whole_pictures_flagged_interlaced_are_not_fields(
        self, bare: ModuleType, every: dict[str, Bonus], tmp_path: Path
    ) -> None:
        # what BDStyler's own encoding makes at 25 (bdmvkit's ``fake-interlaced``): ffprobe reads
        # it as progressive, and the sheet must not take it for the fields of a 1080i video
        found = qc.variant("1080i25")
        source = tmp_path / "flagged.mkv"
        graph = no_text(tmp_path, "smptehdbars", SPEC.bonus_seconds, "", (), "bonus", "25")
        run_ffmpeg("-f", "lavfi", "-i", graph, "-an", *bluray_options(rate=(25, 1)), source)
        clip = remux(source, tmp_path / CLIP)
        seen = bare.read_picture(clip)
        assert seen.order == "progressive" and seen.size == found.size
        assert not bare.check_seen(found, clip, seen).ok
        real = every["1080i25"].clip  # the fields that the tool codes are read as fields
        assert bare.check_seen(found, real, bare.read_picture(real)).ok

    def test_a_video_encoded_again_has_other_pictures(
        self, bare: ModuleType, every: dict[str, Bonus], tmp_path: Path
    ) -> None:
        bonus = every["1080p23.976"]
        again = tmp_path / "again.mkv"
        options = ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "30", "-pix_fmt", "yuv420p"]
        run_ffmpeg("-i", bonus.source, "-an", *options, again)
        clip = remux(again, tmp_path / CLIP)
        check = bare.check_same_pictures(clip, bare.framemd5(bonus.source), bare.framemd5(clip))
        assert not check.ok and "the first difference at picture 1" in check.detail
        # the same video, copied twice, has the same pictures: the judge is not a coin
        twice = remux(bonus.source, tmp_path / "twice.m2ts")
        assert bare.check_same_pictures(twice, bare.framemd5(bonus.source), bare.framemd5(twice)).ok


# --------------------------------------------------------------------------- #
# The whole tool
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Made:
    """The tool run in its short version for a format: its folder and what it said."""

    out: Path
    done: subprocess.CompletedProcess[str]

    @property
    def sheet(self) -> str:
        return (self.out / "fiche-de-test.md").read_text(encoding="utf-8")

    @property
    def disc(self) -> Path:
        return self.out / "BDSTYLER_ESSAI"

    def rows(self) -> list[str]:
        """The rows of the checklist G of the sheet."""
        return [line.split(" | ")[0] for line in self.sheet.splitlines() if line.startswith("| G")]


def made_by(key: str, tmp_path_factory: pytest.TempPathFactory) -> Made:
    out = tmp_path_factory.mktemp(f"disc-{key}") / "disc"
    return Made(out, make(out, "--copy", key))


@pytest.fixture(scope="module")
def i25(tmp_path_factory: pytest.TempPathFactory) -> Made:
    return made_by("1080i25", tmp_path_factory)


@pytest.fixture(scope="module")
def p720(tmp_path_factory: pytest.TempPathFactory) -> Made:
    return made_by("720p50", tmp_path_factory)


def said(made: Made) -> str:
    return made.done.stdout[-3000:] + made.done.stderr[-2000:]


@slow
class TestTheDiscOfAFormat:
    def test_a_1080i_disc_is_made_and_every_check_passes(self, i25: Made) -> None:
        assert i25.done.returncode == 0, said(i25)
        assert "RESULT: all passed" in i25.done.stdout
        sheet = i25.sheet
        assert "✗" not in sheet.split("## Player")[0]
        for name in (
            "| 00002.m2ts: bonus is 1080i25 (1920×1080 interlaced at 25 pictures a second)"
            " as ffprobe reads it | ✓ | h264 1920×1080 at 25/1, pixels 1:1, tt |",
            "| bonus: video copied, not re-encoded | ✓ | copied |",
            "| 00002.m2ts: bonus pictures are those of its source"
            " (copied bit for bit, framemd5) | ✓ |",
            "| disc: 1080i25 declared (index.bdmv, 5 CLPI, 9 PlayLists) | ✓ |",
            "| menus: IG plane 1920×1080 at rate code 3 (ICS of each menu) | ✓ |",
        ):
            assert name in sheet, name

    def test_its_sheet_has_the_checklist_of_its_format_alone(self, i25: Made) -> None:
        sheet = i25.sheet
        assert i25.rows() == ["| G1", "| G2", "| G3", "| G5"]
        assert "### G. " in sheet and "`--copy 1080i25`" in sheet
        assert "Bonus copied without re-encoding, 1080i25" in sheet
        assert "not tried on a player yet" in sheet

    def test_its_bonus_is_real_fields_at_25_on_a_disc_at_25(self, i25: Made) -> None:
        stream = i25.disc / "BDMV" / "STREAM"
        assert probe(stream / CLIP, "stream=field_order") == "tt"
        for clip in ("00001.m2ts", CLIP):
            assert probe(stream / clip, "stream=r_frame_rate") == "25/1"

    def test_the_judge_reads_what_the_disc_declares(
        self, tool: ModuleType, i25: Made, tmp_path: Path
    ) -> None:
        found = qc.variant("1080i25")
        assert [c.ok for c in tool.check_declared(found, tool.declared(i25.disc))] == [True, True]
        # one byte of the index, the video format and the rate, says 1080p at 25: found
        other = tmp_path / "disc"
        shutil.copytree(i25.disc, other)
        index = other / "BDMV" / "index.bdmv"
        data = bytearray(index.read_bytes())
        assert data[45] == 0x43  # 1080i (4), 25 (3): the video format and the frame rate
        data[45] = 0x63
        index.write_bytes(bytes(data))
        checks = tool.check_declared(found, tool.declared(other))
        assert [c.ok for c in checks] == [False, True]
        assert "index [(6, 3)]" in checks[0].detail
        # and the disc is not the disc of another format
        read = tool.declared(i25.disc)
        for key in KEYS:
            checks = tool.check_declared(qc.variant(key), read)
            assert all(c.ok for c in checks) is (key == "1080i25"), key

    def test_a_720p_disc_is_made_and_every_check_passes(self, p720: Made) -> None:
        assert p720.done.returncode == 0, said(p720)
        assert "RESULT: all passed" in p720.done.stdout
        assert "✗" not in p720.sheet.split("## Player")[0]
        assert p720.rows() == ["| G1", "| G2", "| G3", "| G8"]
        assert "| disc: 720p50 declared (index.bdmv, 5 CLPI, 9 PlayLists) | ✓ |" in p720.sheet
        assert "| menus: IG plane 1280×720 at rate code 6 (ICS of each menu) | ✓ |" in p720.sheet

    def test_its_clips_are_720p_at_50(self, p720: Made) -> None:
        stream = p720.disc / "BDMV" / "STREAM"
        for clip in ("00001.m2ts", CLIP):
            assert (
                probe(stream / clip, "stream=width"),
                probe(stream / clip, "stream=height"),
            ) == (
                "1280",
                "720",
            )
            assert probe(stream / clip, "stream=r_frame_rate") == "50/1"

    def test_an_anamorphic_disc_is_made_and_every_check_passes(
        self, tmp_path_factory: pytest.TempPathFactory
    ) -> None:
        made = made_by("1440x1080p23.976", tmp_path_factory)
        assert made.done.returncode == 0, said(made)
        assert "RESULT: all passed" in made.done.stdout
        assert made.rows() == ["| G1", "| G2", "| G3", "| G4"]
        # the movie is 1920x1080, the bonus 1440x1080 with its pixels flagged 4:3, on one disc
        stream = made.disc / "BDMV" / "STREAM"
        assert probe(stream / "00001.m2ts", "stream=width") == "1920"
        assert probe(stream / CLIP, "stream=width") == "1440"
        assert probe(stream / CLIP, "stream=sample_aspect_ratio") == "4:3"
        line = "| 00002.m2ts: H.264 High 4.1 video, 1440×1080 | ✓ | High 41 1440×1080 |"
        assert line in made.sheet

    def test_a_format_that_the_writer_cannot_copy_fails_the_checks(self, tmp_path: Path) -> None:
        # the table asks for pixels 1:1 where the bonus has 4:3: the plan refuses the copy, the
        # writing encodes the video again, and the checks that say so fail (exit 1)
        script = """
import sys
from dataclasses import replace
from bdstyler.bdmv import copy_rules
import make_qualification_disc as tool

copy_rules.COPY_RULES = tuple(
    replace(row, sar=(1, 1)) if row.size == (1440, 1080) else row for row in copy_rules.COPY_RULES
)
sys.exit(tool.main(["--quick", "--copy", "1440x1080p23.976", "--no-iso", "--out", sys.argv[1]]))
"""
        out = tmp_path / "refused"
        done = subprocess.run(
            [sys.executable, "-c", script, str(out)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1200,
            check=False, env={**os.environ, "PYTHONPATH": str(TOOLS)},
        )  # fmt: skip
        assert done.returncode == 1, done.stdout[-3000:] + done.stderr[-2000:]
        assert "RESULT: all passed" not in done.stdout
        failed = [line for line in done.stdout.splitlines() if line.lstrip().startswith("✗")]
        names = " ".join(failed)
        assert "bonus: copy of its video accepted by the plan" in names
        assert "bonus: video copied, not re-encoded" in names
        assert "bonus pictures are those of its source" in names


@slow
class TestOptionsThatDoNotGoTogether:
    @pytest.mark.parametrize(
        ("extra", "named"),
        [
            (["--music"], "--music"),
            (["--interlaced"], "--interlaced"),
            (["--fields"], "--fields"),
            (["--keep-audio"], "--keep-audio"),
            (["--loudness"], "--loudness"),
            (["--cadence", "25"], "--cadence"),
            (["--video-format", "720"], "--video-format 720"),
        ],
    )
    def test_another_format_is_tried_alone(
        self, tmp_path: Path, extra: list[str], named: str
    ) -> None:
        out = tmp_path / "refuse"
        done = make(out, "--copy", "1080i29.97", *extra, timeout=300)
        assert done.returncode == 2, done.stdout[-1500:] + done.stderr[-1500:]
        assert f"--copy 1080i29.97 does not go with {named}:" in done.stderr
        assert not out.exists()  # nothing was made before the refusal

    def test_the_format_must_be_one_of_the_table(self, tmp_path: Path) -> None:
        out = tmp_path / "unknown"
        done = make(out, "--copy", "1080i", timeout=300)
        assert done.returncode == 2 and "invalid choice" in done.stderr
        assert all(key in done.stderr for key in KEYS)
        assert not out.exists()
