"""Native 1080i, EXPERIMENTAL, on a disc: the clip of a title that keeps the fields of its source is
coded with them (real ffmpeg, x264 and ``bdmvkit``), the disc around it is the same as any other,
and the copy of a video still refuses what is coded with fields.

Three judges, none of which is the writer: ffprobe (``field_order`` of the clip), ``idet`` (what
the pictures are made of: two fields of different times, the first one in time named) and the
parameter set of the stream, read by the examination of a copied video (``scan_video``) and by
``bdstyler.diagnostics`` for the disc. No player has been tried on these clips.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

from bdstyler.bdmv.compliance import check_copy
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.bdmv.video_copy import copy_problems, scan_video
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.models import FPS_25, FPS_29_97, Deinterlace, FieldOrder, FrameRate, VideoQuality

from .interlace_support import field_count, interlaced_source, psnr, write_disc

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

#: Video format and frame rate of the CLPI of a clip: 1080i (4) at 25 pictures a second (3), and
#: at 29.97 (4): the one declaration ``bdmvkit`` writes for these rates, whatever the stream is.
DECLARED_25 = "43"
DECLARED_29_97 = "44"


@dataclass(frozen=True)
class Written:
    plan: DiscPlan
    disc: Path

    def clip(self, number: int) -> Path:
        return self.disc / "BDMV" / "STREAM" / f"{number:05d}.m2ts"


def field_order_of(clip: Path) -> str:
    """The ``field_order`` that ffprobe reads in the first video stream of ``clip``."""
    ffprobe = shutil.which("ffprobe")
    assert ffprobe is not None
    command = [ffprobe, "-v", "error", "-select_streams", "v:0", "-print_format", "json"]
    done = subprocess.run(
        [*command, "-show_entries", "stream=field_order", str(clip)],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    return str(json.loads(done.stdout)["streams"][0]["field_order"])


def declared(written: Written, number: int) -> str:
    """The video format and frame rate (one byte, in hex) that the CLPI of a clip declares."""
    data = (written.disc / "BDMV" / "CLIPINF" / f"{number:05d}.clpi").read_bytes()
    (video,) = [
        s for s in bdparse.parse_clpi(data)["programs"][0]["streams"] if s["coding"] == "0x1B"
    ]
    return str(video["attr"][:2])


@pytest.fixture(scope="module")
def sources(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("native-sources")
    return {
        "tff": interlaced_source(root / "tff.mkv", order="tff"),
        "bff": interlaced_source(root / "bff.mkv", order="bff"),
        "tff 29.97": interlaced_source(root / "tff30.mkv", order="tff", fields="60000/1001"),
    }


@pytest.fixture(scope="module")
def mixed(tmp_path_factory: pytest.TempPathFactory, sources: dict[str, Path]) -> Written:
    """One 25 pictures a second disc: the fields kept (top first, bottom first) next to the same
    source deinterlaced as the others are, which is what makes a disc "mixed".
    """
    plan, disc = write_disc(
        tmp_path_factory.mktemp("native-mixed"),
        {
            "tff fields": (sources["tff"], Deinterlace.FIELDS),
            "bff fields": (sources["bff"], Deinterlace.FIELDS),
            "tff auto": (sources["tff"], Deinterlace.AUTO),
        },
        FPS_25,
    )
    return Written(plan, disc)


class TestTheClips:
    def test_the_plan_keeps_the_fields_of_the_two_titles_that_ask_for_it(
        self, mixed: Written
    ) -> None:
        assert [(t.field_coding, t.deinterlace) for t in mixed.plan.titles] == [
            (FieldOrder.TFF, False),
            (FieldOrder.BFF, False),
            (None, True),
        ]

    def test_ffprobe_reads_the_order_of_the_fields_in_the_clips(self, mixed: Written) -> None:
        # tt / bb: top / bottom field first, as the stream says it in every picture; the clip of
        # the deinterlaced title is progressive
        assert [field_order_of(mixed.clip(n)) for n in (1, 2, 3)] == ["tt", "bb", "progressive"]

    def test_the_pictures_are_made_of_fields_of_different_times_the_first_one_leading(
        self, mixed: Written
    ) -> None:
        assert field_count(mixed.clip(1)).mostly_combed("tff")
        assert field_count(mixed.clip(2)).mostly_combed("bff")
        assert field_count(mixed.clip(3)).mostly_progressive()

    def test_the_fields_are_the_ones_of_the_source_not_a_reconstruction_of_them(
        self, mixed: Written, sources: dict[str, Path]
    ) -> None:
        # the same source written twice: with its fields kept, and deinterlaced by bwdif (which
        # keeps the lines of one field and invents the others). Measured: about 50 dB against 31
        kept = psnr(mixed.clip(1), sources["tff"])
        deinterlaced = psnr(mixed.clip(3), sources["tff"])
        assert kept > 40 > deinterlaced, (kept, deinterlaced)
        assert kept - deinterlaced > 10

    def test_every_picture_of_the_source_is_there_once(self, mixed: Written) -> None:
        for number in (1, 2, 3):  # two seconds at 25 pictures a second
            assert 45 <= field_count(mixed.clip(number)).total <= 55

    @pytest.mark.parametrize("number", [1, 2])
    def test_the_stream_is_coded_as_mbaff_interlaced(self, mixed: Written, number: int) -> None:
        sps = scan_video(mixed.clip(number)).sps
        assert sps is not None
        assert not sps.frame_mbs_only and sps.mb_adaptive_frame_field
        assert sps.pic_struct_present
        assert (sps.width, sps.height) == (1920, 1080) and sps.level == "4.1"

    def test_the_stream_of_a_deinterlaced_title_is_the_one_bdmvkit_writes_for_all(
        self, mixed: Written
    ) -> None:
        sps = scan_video(mixed.clip(3)).sps
        assert sps is not None
        assert not sps.frame_mbs_only and not sps.mb_adaptive_frame_field  # fake-interlaced
        assert sps.pic_struct_present


class TestTheDisc:
    def test_every_clip_declares_the_same_1080i_at_25(self, mixed: Written) -> None:
        # bdmvkit declares the coding from the rate of the disc alone: no table to patch, and a
        # clip of fields next to clips of whole pictures is not told apart
        assert {declared(mixed, n) for n in (1, 2, 3)} == {DECLARED_25}
        index = bdparse.parse_index((mixed.disc / "BDMV" / "index.bdmv").read_bytes())
        assert (index["app_info"]["video_format"], index["app_info"]["frame_rate"]) == (4, 3)

    def test_the_independent_judges_find_what_the_plan_asks(self, mixed: Written) -> None:
        checks = semantics.check_disc(
            expectations_from_plan(mixed.plan), bdparse.read_disc(mixed.disc)
        )
        clips = [check for check in checks if check.text.startswith("clip ")]
        assert len(clips) >= 15 and all(check.ok for check in clips), semantics.failures(checks)
        # the disc has no menu: the one thing it cannot pass is the jump to the top menu
        assert semantics.failures(checks) == ["Top Menu: no jump"]


class TestACopyStillRefusesThem:
    def test_the_examination_of_a_copy_refuses_a_clip_coded_with_fields(
        self, mixed: Written
    ) -> None:
        for number in (1, 2):
            problems = copy_problems(scan_video(mixed.clip(number)), FPS_25)
            assert "codage entrelacé (images progressives attendues)" in problems

    def test_the_analysis_refuses_an_interlaced_source(self, sources: dict[str, Path]) -> None:
        video = probe_media(sources["tff"]).video
        assert video is not None
        assert check_copy(video, FPS_25) == (
            "copie limitée pour l'instant au H.264 1080p à 23.976 i/s",
        )


class TestOtherWaysToWriteIt:
    def test_a_disc_at_29_97_declares_1080i_at_29_97_and_keeps_the_fields(
        self, tmp_path: Path, sources: dict[str, Path]
    ) -> None:
        plan, disc = write_disc(
            tmp_path, {"tff": (sources["tff 29.97"], Deinterlace.FIELDS)}, FPS_29_97
        )
        written = Written(plan, disc)
        assert plan.titles[0].field_coding is FieldOrder.TFF
        assert declared(written, 1) == DECLARED_29_97
        assert field_order_of(written.clip(1)) == "tt"
        assert field_count(written.clip(1)).mostly_combed("tff")
        sps = scan_video(written.clip(1)).sps
        assert sps is not None and sps.mb_adaptive_frame_field

    @pytest.mark.parametrize(
        "quality", [VideoQuality.FIT, VideoQuality.HIGH], ids=["average rate", "high quality"]
    )
    def test_the_other_ways_to_set_the_rate_of_the_encoding_and_the_normal_preset(
        self, tmp_path: Path, sources: dict[str, Path], quality: VideoQuality
    ) -> None:
        # not the draft: the preset of the real discs, High profile, through -b:v or the CRF
        plan, disc = write_disc(
            tmp_path,
            {"bff": (sources["bff"], Deinterlace.FIELDS)},
            FPS_25,
            draft=False,
            quality=quality,
        )
        written = Written(plan, disc)
        assert field_order_of(written.clip(1)) == "bb"
        assert field_count(written.clip(1)).mostly_combed("bff")
        sps = scan_video(written.clip(1)).sps
        assert sps is not None and sps.mb_adaptive_frame_field and sps.profile == "High"

    def test_a_source_that_cannot_keep_its_fields_is_deinterlaced_instead(
        self, tmp_path: Path, sources: dict[str, Path]
    ) -> None:
        # the disc is at 23.976: the choice falls back, and the clip has no comb
        rate = FrameRate(24000, 1001)
        plan, disc = write_disc(tmp_path, {"tff": (sources["tff"], Deinterlace.FIELDS)}, rate)
        written = Written(plan, disc)
        assert plan.titles[0].field_coding is None and plan.titles[0].deinterlace
        assert field_order_of(written.clip(1)) == "progressive"
        assert field_count(written.clip(1)).mostly_progressive()
