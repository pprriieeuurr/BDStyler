"""Native 1080i, EXPERIMENTAL, on a disc: the clip of a title that keeps the fields of its source is
coded with them (real ffmpeg, x264 and ``bdmvkit``), the disc around it is the same as any other,
and the examination of a copied video takes the clips of the writer (fields kept, whole pictures
flagged interlaced) for what the table of the copy asks of a 25 disc.

Three judges, none of which is the writer: ffprobe (``field_order`` of the clip), ``idet`` (what
the pictures are made of: two fields of different times, the first one in time named) and the
parameter set of the stream, read by the examination of a copied video (``scan_video``) and by
``bdstyler.diagnostics`` for the disc. No player has been tried on these clips.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.bdmv.compliance import check_copy
from bdstyler.bdmv.video_copy import copy_problems, scan_video
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    Deinterlace,
    FieldOrder,
    FrameRate,
    ScanType,
    VideoFormat,
    VideoQuality,
)

from .interlace_support import (
    Written,
    field_count,
    field_order_of,
    interlaced_source,
    psnr,
    write_disc,
)

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

#: Video format and frame rate of the CLPI of a clip: 1080i (4) at 25 pictures a second (3), and
#: at 29.97 (4): the one declaration ``bdmvkit`` writes for these rates, whatever the stream is.
DECLARED_25 = "43"
DECLARED_29_97 = "44"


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
        assert {mixed.declared(n) for n in (1, 2, 3)} == {DECLARED_25}
        index = bdparse.parse_index((mixed.disc / "BDMV" / "index.bdmv").read_bytes())
        assert (index["app_info"]["video_format"], index["app_info"]["frame_rate"]) == (4, 3)

    def test_the_independent_judges_find_what_the_plan_asks(self, mixed: Written) -> None:
        checks = semantics.check_disc(
            expectations_from_plan(mixed.plan), bdparse.read_disc(mixed.disc)
        )
        clips = [check for check in checks if check.text.startswith("clip ")]
        assert len(clips) >= 15 and all(check.ok for check in clips), semantics.failures(checks)
        # the disc has no menu: its Top Menu key plays the first movie, which is not a fault
        assert semantics.failures(checks) == []


class TestTheCopyOfInterlacedVideo:
    @pytest.mark.parametrize("number", [1, 2, 3])
    def test_the_examination_of_a_copy_takes_what_the_writer_writes_at_25(
        self, mixed: Written, number: int
    ) -> None:
        """The fields kept (MBAFF, clips 1 and 2) and the whole pictures flagged interlaced
        (clip 3) are the 1080i of a 25 disc: nothing is found against them, and no picture of them
        is coded as two fields.
        """
        scan = scan_video(mixed.clip(number))
        assert scan.field_pictures == 0
        assert copy_problems(scan, FPS_25) == []

    @pytest.mark.parametrize("number", [1, 2, 3])
    def test_they_are_no_stream_for_a_720_disc_or_a_disc_at_another_rate(
        self, mixed: Written, number: int
    ) -> None:
        scan = scan_video(mixed.clip(number))
        assert copy_problems(scan, FPS_25, video_format=VideoFormat.HD_720)[0].startswith(
            "aucun format copiable à 25 i/s"
        )
        assert "cadence de 25 i/s annoncée par le flux (29.97 attendus)" in copy_problems(
            scan, FPS_29_97
        )
        assert "codage entrelacé (images progressives attendues)" in copy_problems(scan, FPS_23_976)

    def test_the_analysis_admits_an_interlaced_source_at_the_rate_of_the_disc(
        self, sources: dict[str, Path]
    ) -> None:
        # what ffprobe reads of the real sources is one row of the table of the copies
        for name, disc, rate in (("tff", FPS_25, FPS_25), ("tff 29.97", FPS_29_97, FPS_29_97)):
            video = probe_media(sources[name]).video
            assert video is not None and video.scan_type is ScanType.INTERLACED
            assert video.frame_rate == rate
            assert check_copy(video, disc) == ()
            assert check_copy(video, disc, VideoFormat.HD_1080) == ()
        video = probe_media(sources["tff"]).video
        assert video is not None
        # at another rate than the disc's, only the rate is against it
        assert check_copy(video, FPS_29_97) == (
            "cadence de 25 i/s, celle du disque est de 29.97 i/s",
        )
        # a 720 disc has no interlaced format at all
        assert check_copy(video, FPS_25, VideoFormat.HD_720)[0].startswith(
            "copie limitée pour l'instant au H.264 en 1280×720 progressif"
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
        assert written.declared(1) == DECLARED_29_97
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
