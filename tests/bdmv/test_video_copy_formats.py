"""What the table of the copy (``bdmv/copy_rules.py``) accepts and refuses of a stream, one stream
for each of its rows: the size and the shape of the pixels, the coding (frames, interlaced pictures,
field pictures), the limits of the level, the references, the slices, the key pictures, and the
rate of the disc. Streams written picture by picture (``avc``, tests/bdmv/conftest.py); the real
x264 streams are in tests/integration.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

import pytest

from bdstyler.bdmv.copy_rules import COPY_RULES
from bdstyler.bdmv.video_copy import VideoScan, copy_problems, scan_video
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    FrameRate,
    VideoFormat,
)

from .copy_support import gop, pts, scan_of, write_clip

HD_1080, HD_720 = VideoFormat.HD_1080, VideoFormat.HD_720


@dataclass(frozen=True)
class Format:
    """A stream that holds to one row of the table: its SPS, and what its slices say."""

    video_format: VideoFormat
    rate: FrameRate
    size: tuple[int, int]
    sps: dict[str, object] = field(default_factory=dict)
    #: The slices of an interlaced stream say that their pictures are frames.
    field_pic: bool | None = None
    #: Seconds of a key picture interval that is one picture too long.
    too_long: str = ""

    @property
    def pictures(self) -> int:
        """A key picture every second: this many pictures."""
        return round(self.rate.value)


_INTERLACED = {
    "frame_mbs_only": False,
    "height_map_units": 34,
    "crop": (0, 0, 0, 2),
    "pic_struct_present": True,
}
_SIZE_720 = {"width_mbs": 80, "height_map_units": 45, "crop": None}
#: One stream for each row of the table, written the way x264 writes it for a Blu-ray.
FORMATS = {
    "1080p23.976": Format(HD_1080, FPS_23_976, (1920, 1080), too_long="1.043"),
    "1440x1080p23.976": Format(
        HD_1080, FPS_23_976, (1440, 1080), {"width_mbs": 90, "sar_idc": 14}, too_long="1.043"
    ),
    "1080i25": Format(
        HD_1080, FPS_25, (1920, 1080), {**_INTERLACED, "timing": (1, 50, True)}, False, "1.040"
    ),
    "1080i29.97": Format(
        HD_1080,
        FPS_29_97,
        (1920, 1080),
        {**_INTERLACED, "timing": (1001, 60000, True)},
        False,
        "1.034",
    ),
    "720p23.976": Format(HD_720, FPS_23_976, (1280, 720), _SIZE_720, too_long="1.043"),
    "720p50": Format(
        HD_720, FPS_50, (1280, 720), {**_SIZE_720, "timing": (1, 100, True)}, too_long="1.020"
    ),
    "720p59.94": Format(
        HD_720,
        FPS_59_94,
        (1280, 720),
        {**_SIZE_720, "timing": (1001, 120000, True)},
        too_long="1.018",
    ),
}
EACH_FORMAT = pytest.mark.parametrize("name", FORMATS)


def stream_of(
    avc: SimpleNamespace,
    tmp_path: Path,
    name: str,
    *,
    letters: str | None = None,
    slices: int = 4,
    milliseconds: bool = False,
    field_pic: bool | None = None,
    **sps: object,
) -> VideoScan:
    """Three seconds of the stream of format ``name``; ``sps``: what its SPS says otherwise;
    ``field_pic``: what its slices say, if it is not what the format has.
    """
    kind = FORMATS[name]
    parameters = avc.Sps(**{**kind.sps, **sps}).nal()
    clip = write_clip(
        avc,
        tmp_path / "clip.m2ts",
        letters or gop(kind.pictures) * 3,
        slices=slices,
        sps=parameters,
        rate=kind.rate,
        milliseconds=milliseconds,
        field_pic=kind.field_pic if field_pic is None else field_pic,
    )
    return scan_video(clip)


def refusals(scan: VideoScan, name: str) -> list[str]:
    """What keeps the stream of format ``name`` off the disc of that format."""
    kind = FORMATS[name]
    return copy_problems(scan, kind.rate, video_format=kind.video_format)


class TestEachFormat:
    """What the table accepts: a stream for each of its rows, and what it refuses in each."""

    def test_there_is_a_stream_for_each_row_of_the_table(self) -> None:
        assert {(f.video_format, f.rate, f.size) for f in FORMATS.values()} == {
            (rule.video_format, rule.rate, rule.size) for rule in COPY_RULES
        }

    @EACH_FORMAT
    def test_its_stream_is_accepted(self, avc: SimpleNamespace, tmp_path: Path, name: str) -> None:
        scan = stream_of(avc, tmp_path, name)
        kind = FORMATS[name]
        assert scan.sps is not None and (scan.sps.width, scan.sps.height) == kind.size
        assert scan.sps.frame_rate == Fraction(kind.rate.numerator, kind.rate.denominator)
        assert scan.pictures == 3 * kind.pictures and scan.field_pictures == 0
        assert refusals(scan, name) == []

    @EACH_FORMAT
    def test_its_stream_through_matroska_is_accepted(
        self, avc: SimpleNamespace, tmp_path: Path, name: str
    ) -> None:
        """Whole milliseconds for timestamps: no GOP of a second is refused for a rounding."""
        assert refusals(stream_of(avc, tmp_path, name, milliseconds=True), name) == []

    @EACH_FORMAT
    def test_five_reference_frames(self, avc: SimpleNamespace, tmp_path: Path, name: str) -> None:
        scan = stream_of(avc, tmp_path, name, max_num_ref_frames=5)
        assert refusals(scan, name) == ["5 images de référence (4 au plus)"]

    @EACH_FORMAT
    def test_level_5(self, avc: SimpleNamespace, tmp_path: Path, name: str) -> None:
        assert refusals(stream_of(avc, tmp_path, name, level_idc=50), name) == [
            "niveau 5.0 (4.1 au plus)"
        ]

    @EACH_FORMAT
    def test_three_slices_a_picture(self, avc: SimpleNamespace, tmp_path: Path, name: str) -> None:
        scan = stream_of(avc, tmp_path, name, slices=3)
        assert refusals(scan, name) == [
            f"{3 * FORMATS[name].pictures} images en moins de 4 tranches"
        ]

    @EACH_FORMAT
    def test_a_key_picture_every_second_and_not_a_picture_later(
        self, avc: SimpleNamespace, tmp_path: Path, name: str
    ) -> None:
        kind = FORMATS[name]
        letters = "D" + "P" * kind.pictures + gop(kind.pictures) * 2
        scan = stream_of(avc, tmp_path, name, letters=letters)
        assert refusals(scan, name) == [f"{kind.too_long} s entre deux images clés (1 s au plus)"]

    @EACH_FORMAT
    def test_a_stream_that_says_no_hrd(
        self, avc: SimpleNamespace, tmp_path: Path, name: str
    ) -> None:
        scan = stream_of(avc, tmp_path, name, nal_hrd=None)
        assert refusals(scan, name) == ["aucun débit de crête ni tampon annoncé (HRD)"]

    @pytest.mark.parametrize("mbaff", [True, False])
    @pytest.mark.parametrize("name", ["1080i25", "1080i29.97"])
    def test_interlaced_pictures_are_macroblock_pairs_or_whole_frames(
        self, avc: SimpleNamespace, tmp_path: Path, name: str, mbaff: bool
    ) -> None:
        """What x264 writes for fields kept (MBAFF), and for frames flagged interlaced."""
        scan = stream_of(avc, tmp_path, name, mbaff=mbaff)
        assert scan.sps is not None and scan.sps.mb_adaptive_frame_field is mbaff
        assert refusals(scan, name) == []

    @pytest.mark.parametrize("name", ["1080p23.976", "720p50"])
    def test_progressive_pictures_may_say_their_structure(
        self, avc: SimpleNamespace, tmp_path: Path, name: str
    ) -> None:
        assert refusals(stream_of(avc, tmp_path, name, pic_struct_present=True), name) == []


class TestCodingOfTheFormat:
    @pytest.mark.parametrize("name", ["1080i25", "1080i29.97"])
    def test_interlaced_pictures_without_their_structure(
        self, avc: SimpleNamespace, tmp_path: Path, name: str
    ) -> None:
        scan = stream_of(avc, tmp_path, name, pic_struct_present=False)
        assert refusals(scan, name) == [
            "structure des images (pic_struct) non annoncée, exigée en entrelacé"
        ]

    @pytest.mark.parametrize("name", ["1080i25", "1080i29.97"])
    def test_progressive_pictures_where_the_row_is_interlaced(
        self, avc: SimpleNamespace, tmp_path: Path, name: str
    ) -> None:
        """A stream of whole pictures at 25 or 29.97 — 25p — is no stream for a 1080i disc."""
        scan = stream_of(
            avc, tmp_path, name, frame_mbs_only=True, height_map_units=68, crop=(0, 0, 0, 4)
        )
        assert refusals(scan, name) == ["codage progressif (images entrelacées attendues)"]

    @pytest.mark.parametrize("name", ["1080p23.976", "1440x1080p23.976", "720p23.976", "720p50"])
    def test_interlaced_pictures_where_the_row_is_progressive(
        self, avc: SimpleNamespace, tmp_path: Path, name: str
    ) -> None:
        scan = stream_of(avc, tmp_path, name, frame_mbs_only=False, field_pic=False)
        assert "codage entrelacé (images progressives attendues)" in refusals(scan, name)


class TestSizeAndPixels:
    def test_a_picture_of_another_format_names_the_sizes_of_the_disc(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        on_1080 = stream_of(avc, tmp_path, "720p23.976")
        assert copy_problems(on_1080, FPS_23_976) == [
            "image de 1280×720 (1920×1080 ou 1440×1080 attendu)"
        ]
        on_720 = stream_of(avc, tmp_path, "1080p23.976")
        assert copy_problems(on_720, FPS_23_976, video_format=HD_720) == [
            "image de 1920×1080 (1280×720 attendu)"
        ]

    def test_the_anamorphic_size_is_for_a_disc_at_23_976_only(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        scan = stream_of(avc, tmp_path, "1080i25", width_mbs=90, sar_idc=14)
        assert refusals(scan, "1080i25") == ["image de 1440×1080 (1920×1080 attendu)"]

    @pytest.mark.parametrize(
        ("changes", "expected"),
        [
            ({"sar_idc": 1}, "pixels de rapport 1:1 (4:3 attendu)"),
            ({"sar_idc": 255, "extended_sar": (1, 1)}, "pixels de rapport 1:1 (4:3 attendu)"),
            ({"sar_idc": 2}, "pixels de rapport 12:11 (4:3 attendu)"),
            ({"sar_idc": None}, "forme des pixels non indiquée (4:3 attendu)"),
        ],
    )
    def test_anamorphic_pixels_must_say_that_they_are_4_to_3(
        self, avc: SimpleNamespace, tmp_path: Path, changes: dict[str, object], expected: str
    ) -> None:
        scan = stream_of(avc, tmp_path, "1440x1080p23.976", **changes)
        assert refusals(scan, "1440x1080p23.976") == [expected]

    @pytest.mark.parametrize(
        "changes",
        [
            {"sar_idc": 14},
            {"sar_idc": 255, "extended_sar": (160, 120)},
            {"sar_idc": 255, "extended_sar": (4, 3)},
        ],
        ids=["idc 14", "extended 160:120", "extended 4:3"],
    )
    def test_anamorphic_pixels_of_4_to_3_in_whatever_words(
        self, avc: SimpleNamespace, tmp_path: Path, changes: dict[str, object]
    ) -> None:
        assert (
            refusals(stream_of(avc, tmp_path, "1440x1080p23.976", **changes), "1440x1080p23.976")
            == []
        )

    @pytest.mark.parametrize("name", ["1080p23.976", "1080i25", "720p50"])
    def test_square_pixels_are_the_default(
        self, avc: SimpleNamespace, tmp_path: Path, name: str
    ) -> None:
        assert refusals(stream_of(avc, tmp_path, name, sar_idc=None), name) == []
        assert (
            refusals(stream_of(avc, tmp_path, name, sar_idc=255, extended_sar=(2, 2)), name) == []
        )

    @pytest.mark.parametrize("name", ["1080p23.976", "1080i29.97", "720p59.94"])
    @pytest.mark.parametrize("sar_idc", [14, 4])
    def test_pixels_of_another_shape_where_squares_are_wanted(
        self, avc: SimpleNamespace, tmp_path: Path, name: str, sar_idc: int
    ) -> None:
        text = {14: "4:3", 4: "16:11"}[sar_idc]
        scan = stream_of(avc, tmp_path, name, sar_idc=sar_idc)
        assert refusals(scan, name) == [f"pixels de rapport {text} (carrés attendus)"]

    def test_the_size_of_the_picture_shown_is_the_size_after_cropping(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """1088 lines are coded, 8 of them are cropped: the 1080 that are shown are judged."""
        cropped = stream_of(avc, tmp_path, "1080p23.976", crop=(0, 0, 0, 4))
        assert cropped.sps is not None and cropped.sps.height == 1080
        assert refusals(cropped, "1080p23.976") == []
        # interlaced: the unit of the cropping is four lines, so that 2 of them are 8
        interlaced = stream_of(avc, tmp_path, "1080i25", crop=(0, 0, 0, 2))
        assert interlaced.sps is not None and interlaced.sps.height == 1080
        assert refusals(interlaced, "1080i25") == []

    @pytest.mark.parametrize(
        ("name", "crop", "text"),
        [
            ("1080p23.976", None, "image de 1920×1088 (1920×1080 ou 1440×1080 attendu)"),
            ("1080i25", None, "image de 1920×1088 (1920×1080 attendu)"),
            ("1080i25", (0, 0, 0, 4), "image de 1920×1072 (1920×1080 attendu)"),
        ],
    )
    def test_a_picture_that_is_not_cropped_to_1080_lines(
        self,
        avc: SimpleNamespace,
        tmp_path: Path,
        name: str,
        crop: tuple[int, ...] | None,
        text: str,
    ) -> None:
        assert refusals(stream_of(avc, tmp_path, name, crop=crop), name) == [text]


class TestTheRateOfTheDisc:
    @pytest.mark.parametrize(
        ("name", "disc", "video_format", "rate_text"),
        [
            (
                "1080p23.976",
                FPS_25,
                HD_1080,
                "cadence de 23.976 i/s annoncée par le flux (25 attendus)",
            ),
            (
                "1080i25",
                FPS_23_976,
                HD_1080,
                "cadence de 25 i/s annoncée par le flux (23.976 attendus)",
            ),
            (
                "1080i25",
                FPS_29_97,
                HD_1080,
                "cadence de 25 i/s annoncée par le flux (29.97 attendus)",
            ),
            (
                "1080i29.97",
                FPS_25,
                HD_1080,
                "cadence de 29.97 i/s annoncée par le flux (25 attendus)",
            ),
            (
                "720p50",
                FPS_59_94,
                HD_720,
                "cadence de 50 i/s annoncée par le flux (59.94 attendus)",
            ),
            (
                "720p59.94",
                FPS_50,
                HD_720,
                "cadence de 59.94 i/s annoncée par le flux (50 attendus)",
            ),
            (
                "720p23.976",
                FPS_50,
                HD_720,
                "cadence de 23.976 i/s annoncée par le flux (50 attendus)",
            ),
        ],
    )
    def test_a_stream_at_another_rate_than_the_disc(
        self,
        avc: SimpleNamespace,
        tmp_path: Path,
        name: str,
        disc: FrameRate,
        video_format: VideoFormat,
        rate_text: str,
    ) -> None:
        scan = stream_of(avc, tmp_path, name)
        assert rate_text in copy_problems(scan, disc, video_format=video_format)

    @pytest.mark.parametrize(
        ("name", "disc", "video_format", "listed"),
        [
            ("720p50", FPS_25, HD_720, "1280×720 progressif à 23.976, 50 ou 59.94 i/s"),
            ("720p50", FPS_29_97, HD_720, "1280×720 progressif à 23.976, 50 ou 59.94 i/s"),
            (
                "1080p23.976",
                FPS_24,
                HD_1080,
                "1920×1080 progressif à 23.976 i/s, 1440×1080 progressif (pixels 4:3) à "
                "23.976 i/s, 1920×1080 entrelacé à 25 ou 29.97 i/s",
            ),
            ("1080p23.976", FPS_50, HD_1080, "1920×1080 progressif à 23.976 i/s, "),
        ],
    )
    def test_a_disc_rate_that_has_no_row_says_what_the_disc_copies(
        self,
        avc: SimpleNamespace,
        tmp_path: Path,
        name: str,
        disc: FrameRate,
        video_format: VideoFormat,
        listed: str,
    ) -> None:
        (reason,) = copy_problems(stream_of(avc, tmp_path, name), disc, video_format=video_format)
        assert reason.startswith(
            f"aucun format copiable à {disc.label} i/s sur ce disque (admis : "
        )
        assert listed in reason and reason.endswith(")")

    def test_the_other_sizes_than_that_of_the_disc_format(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        scan = stream_of(avc, tmp_path, "720p50")
        assert copy_problems(scan, FPS_50, video_format=HD_1080) != []
        assert copy_problems(scan, FPS_50, video_format=HD_720) == []


class TestFieldPictures:
    """A picture coded as two fields (PAFF) is no picture of a stream that is copied."""

    @pytest.mark.parametrize("mbaff", [True, False])
    def test_a_stream_of_field_pictures_is_refused_and_counted(
        self, avc: SimpleNamespace, tmp_path: Path, mbaff: bool
    ) -> None:
        scan = stream_of(avc, tmp_path, "1080i25", mbaff=mbaff, field_pic=True)
        assert scan.field_pictures == 75
        assert refusals(scan, "1080i25") == [
            "75 images codées en trames séparées (« field pictures », PAFF) : seul le codage "
            "en images entières, MBAFF compris, est admis"
        ]

    def test_one_field_picture(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        sps = avc.Sps(**FORMATS["1080i25"].sps).nal()
        units = [(avc.access_unit("I", idr=True, sps=sps, field_pic=False), pts(0, FPS_25), True)]
        units += [
            (avc.access_unit("P", field_pic=number == 7), pts(number, FPS_25), False)
            for number in range(1, 25)
        ]
        scan = scan_video(avc.clip(tmp_path / "clip.m2ts", units))
        assert scan.field_pictures == 1
        assert refusals(scan, "1080i25") == [
            "1 image codée en trames séparées (« field pictures », PAFF) : seul le codage en "
            "images entières, MBAFF compris, est admis"
        ]

    def test_an_sps_that_allows_mbaff_over_pictures_that_are_frames_is_accepted(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """What the SPS allows is not what the pictures are: the slice headers are read."""
        scan = stream_of(avc, tmp_path, "1080i25", mbaff=True, field_pic=False)
        assert scan.sps is not None and scan.sps.mb_adaptive_frame_field
        assert scan.field_pictures == 0
        assert refusals(scan, "1080i25") == []

    def test_fields_where_the_row_is_progressive_are_both_things_wrong(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        scan = stream_of(avc, tmp_path, "1080p23.976", frame_mbs_only=False, field_pic=True)
        problems = refusals(scan, "1080p23.976")
        assert "codage entrelacé (images progressives attendues)" in problems
        assert any("field pictures" in problem for problem in problems)

    def test_a_progressive_stream_has_none(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        assert stream_of(avc, tmp_path, "1080p23.976").field_pictures == 0
        assert stream_of(avc, tmp_path, "720p50").field_pictures == 0

    def test_a_slice_too_short_to_say_is_no_field_picture(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """Its first fields are there, then ``frame_num`` of 7 bits, and the header ends before the
        flag: unknown, which is not a field, nor a slice that cannot be read.
        """
        sps = avc.Sps(**{**FORMATS["1080i25"].sps, "log2_max_frame_num": 7}).nal()
        header = avc.BitWriter().ue(0).ue(7).ue(0).u(7, 0)
        assert header.size == 16
        short = avc.nal(1, header.value.to_bytes(2, "big"))
        units = [(avc.access_unit("I", idr=True, sps=sps, field_pic=False), pts(0, FPS_25), True)]
        units += [(b"\x00\x00\x00\x01\x09\xf0\x00\x00\x00\x01" + short, pts(1, FPS_25), False)]
        scan = scan_video(avc.clip(tmp_path / "clip.m2ts", units))
        assert (scan.pictures, scan.field_pictures, scan.unreadable) == (2, 0, 0)


class TestKeyPicturesAtTheRateOfTheDisc:
    """A second is as many pictures as the disc has per second; the timestamps of a Matroska file
    are whole milliseconds, which makes no picture later.
    """

    @staticmethod
    def problems(
        avc: SimpleNamespace, tmp_path: Path, letters: str, **options: object
    ) -> list[str]:
        sps = avc.Sps(timing=(1001, 60000, True), **_INTERLACED).nal()
        clip = write_clip(
            avc,
            tmp_path / "clip.m2ts",
            letters,
            sps=sps,
            rate=FPS_29_97,
            field_pic=False,
            **options,
        )  # type: ignore[arg-type]
        return copy_problems(scan_video(clip), FPS_29_97)

    def test_gops_of_30_pictures_with_milliseconds_for_timestamps(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        assert self.problems(avc, tmp_path, gop(30) * 4, milliseconds=True) == []

    def test_gops_of_30_pictures_with_exact_timestamps(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        assert self.problems(avc, tmp_path, gop(30) * 4) == []

    @pytest.mark.parametrize("milliseconds", [False, True])
    @pytest.mark.parametrize(
        ("letters", "seconds"),
        [
            ("D" + "P" * 30 + gop(30) * 3, "1.034"),  # 31 pictures
            (gop(30) * 3 + "D" + "P" * 30, "1.034"),  # the last one is 31 pictures long
            ("D" + "P" * 59, "2.002"),
        ],
    )
    def test_a_gop_that_is_longer_than_30_pictures_is_refused(
        self, avc: SimpleNamespace, tmp_path: Path, milliseconds: bool, letters: str, seconds: str
    ) -> None:
        assert self.problems(avc, tmp_path, letters, milliseconds=milliseconds) == [
            f"{seconds} s entre deux images clés (1 s au plus)"
        ]

    def test_the_same_at_25_and_23_976(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        assert copy_problems(scan_of(avc, tmp_path, gop(24) * 4), FPS_23_976) == []
        sps = avc.Sps(timing=(1, 50, True), **_INTERLACED).nal()
        write = write_clip(
            avc, tmp_path / "i.m2ts", gop(25) * 4, sps=sps, rate=FPS_25, field_pic=False
        )
        assert copy_problems(scan_video(write), FPS_25) == []
        long = write_clip(
            avc,
            tmp_path / "l.m2ts",
            "D" + "P" * 25 + gop(25) * 3,
            sps=sps,
            rate=FPS_25,
            field_pic=False,
        )
        assert copy_problems(scan_video(long), FPS_25) == [
            "1.040 s entre deux images clés (1 s au plus)"
        ]
