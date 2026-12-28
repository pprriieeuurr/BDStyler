"""Copy of a video onto the disc: the readers and judges of ``bdmv/h264.py`` and
``bdmv/video_copy.py`` on streams that the real x264 makes (through ffmpeg), then the writer
copying a movie onto a disc with the real ``bdmvkit``.

The streams are encoded with ``bdmvkit``'s own Blu-ray settings (``encode.video_args``): what a
copy accepts is what BDStyler itself writes when it encodes.
"""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.h264 import NalType, nal_units, parse_slice_start, parse_sps
from bdstyler.bdmv.plan import AudioPlan, Destination, DiscPlan, TitlePlan
from bdstyler.bdmv.video_copy import align_chapters, copy_problems, scan_video
from bdstyler.diagnostics import bdparse
from bdstyler.models import FPS_23_976, FPS_25, FPS_29_97, FrameRate, ScanType

from .copy_support import FPS, bluray_options, bluray_source, encode, has_libx264, remux

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]


def bluray_stream(out: Path, *, frames: int = 12) -> Path:
    """A raw H.264 stream (annex B), encoded as bdmvkit encodes."""
    return encode(out, bluray_options(), frames=frames, muxer="h264")


@pytest.fixture(scope="module")
def stream(tmp_path_factory: pytest.TempPathFactory) -> bytes:
    return bluray_stream(tmp_path_factory.mktemp("h264") / "film.h264").read_bytes()


class TestX264Stream:
    def test_its_sps_says_what_bdmvkit_asked(self, stream: bytes) -> None:
        sps = next(
            parse_sps(stream[start:end])
            for start, end in nal_units(stream)
            if stream[start] & 0x1F == NalType.SPS
        )
        assert (sps.profile, sps.level, sps.width, sps.height) == ("High", "4.1", 1920, 1080)
        assert sps.frame_mbs_only and sps.max_num_ref_frames <= 4
        assert (sps.chroma_format_idc, sps.bit_depth_luma) == (1, 8)
        assert sps.sar == (1, 1)
        # the matrix as asked (-colorspace bt709); ffmpeg leaves the primaries and the transfer
        # of a lavfi source "unspecified" (2)
        assert sps.colour is not None and sps.colour[2] == 1
        assert sps.frame_rate == pytest.approx(FPS[0] / FPS[1])
        assert sps.nal_hrd is not None
        assert (sps.nal_hrd.bit_rates, sps.nal_hrd.cpb_sizes) == ((40_000_000,), (30_000_000,))

    def test_each_picture_has_four_slices_and_the_first_is_idr(self, stream: bytes) -> None:
        pictures: list[list[int]] = []
        for start, end in nal_units(stream):
            kind = stream[start] & 0x1F
            if kind in (NalType.SLICE, NalType.IDR):
                if parse_slice_start(stream[start:end]).first_mb == 0:
                    pictures.append([])
                pictures[-1].append(kind)
        assert len(pictures) == 12
        assert pictures[0] == [NalType.IDR] * 4
        assert all(len(slices) == 4 for slices in pictures)


@pytest.fixture(scope="module")
def copied(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Four seconds of a Blu-ray stream in a Matroska file, copied into a clip."""
    root = tmp_path_factory.mktemp("copy")
    source = encode(root / "film.mkv", bluray_options(fast=True), frames=96, muxer="matroska")
    return remux(source, root / "film.m2ts")


class TestCopiedClip:
    def test_a_bluray_stream_copied_has_no_problem(self, copied: Path) -> None:
        scan = scan_video(copied)
        assert scan.pictures == 96
        assert copy_problems(scan, FPS_23_976) == []
        assert len(scan.idr_entries) == 4  # a key picture every 24

    def test_its_chapters_are_where_bdmvkit_puts_its_marks(self, copied: Path) -> None:
        m2ts = importlib.import_module("bdmvkit.m2ts")
        nav = importlib.import_module("bdmvkit.nav")
        scan = scan_video(copied)
        aligned = align_chapters([0.0, 0.9, 2.1, 3.0], scan)
        assert aligned.merged is None
        marks = nav.chapter_marks(list(aligned.times), m2ts.scan_m2ts(str(copied)))
        assert marks == [pts // 2 for pts in scan.idr_entries]

    @pytest.mark.parametrize(
        ("rate", "disc", "frames"),
        [((25, 1), FPS_25, 100), ((30000, 1001), FPS_29_97, 120)],
        ids=["25", "29.97"],
    )
    def test_a_1080i_stream_through_matroska_is_copied_at_the_rate_of_its_disc(
        self, tmp_path: Path, rate: tuple[int, int], disc: FrameRate, frames: int
    ) -> None:
        """What bdmvkit writes at 25 and 29.97 fps, put in a Matroska file (timestamps of whole
        milliseconds) and copied: every key picture a second apart, and nothing else to say.
        """
        options = bluray_options(fast=True, rate=rate)
        source = encode(tmp_path / "film.mkv", options, frames=frames, muxer="matroska", rate=rate)
        scan = scan_video(remux(source, tmp_path / "film.m2ts"))
        assert scan.sps is not None and not scan.sps.frame_mbs_only
        assert scan.sps.pic_struct_present and scan.field_pictures == 0
        assert len(scan.idr_entries) == frames // round(disc.value)
        assert copy_problems(scan, disc) == []

    def test_an_ordinary_x264_stream_is_refused(self, tmp_path: Path) -> None:
        plain = ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p"]
        source = encode(tmp_path / "plain.mkv", plain, frames=48, muxer="matroska")
        problems = copy_problems(scan_video(remux(source, tmp_path / "plain.m2ts")), FPS_23_976)
        assert "aucun débit de crête ni tampon annoncé (HRD)" in problems
        assert "48 images en moins de 4 tranches" in problems
        assert "2.002 s entre deux images clés (1 s au plus)" in problems


class TestCopiedDisc:
    """The writer copies the video of a movie: no encoding, the copy examined, its chapters on
    its key pictures (the IDR pictures of a stream of closed GOPs) in the playlist that bdmvkit
    writes.
    """

    def test_a_movie_copied_onto_a_disc(self, tmp_path: Path) -> None:
        pytest.importorskip("bdmvkit")
        source = encode(
            tmp_path / "film.mkv", bluray_options(fast=True), frames=96, muxer="matroska"
        )
        film = TitlePlan(
            number=1,
            source_id="film",
            name="Film",
            source=source,
            chapters=(0.0, 2.1),
            audio=(AudioPlan(),),  # the file has no sound: silence
            duration_s=4.0,
            copy_video=True,
        )
        plan = DiscPlan(
            name="Copie",
            volume_label="COPIE",
            frame_rate=FPS_23_976,
            first_play=Destination.to_title(1),
            top_menu=None,
            titles=(film,),
            menus=(),
        )
        seen: list[str] = []
        disc = tmp_path / "disc"
        result = BdmvkitWriter().write(
            plan, tmp_path / "images", disc, progress=lambda text, _: seen.append(text)
        )
        assert "Copie de la vidéo du film 1/1 : Film" in seen
        assert not any(text.startswith("Encodage") for text in seen)
        scan = scan_video(disc / "BDMV" / "STREAM" / "00001.m2ts")
        assert scan.pictures == 96 and copy_problems(scan, FPS_23_976) == []
        marks = [
            [mark["time"] for mark in found["marks"] if mark["type"] == 1]
            for found in (
                bdparse.parse_mpls(playlist.read_bytes())
                for playlist in sorted((disc / "BDMV" / "PLAYLIST").glob("*.mpls"))
            )
        ]
        # the chapter at 2.1 s on the IDR picture of the third second (marks at 45 kHz)
        assert [scan.idr_entries[0] // 2, scan.idr_entries[2] // 2] in marks
        assert result.warnings == (
            "« Film » : vidéo copiée sans ré-encodage ; ses chapitres ont été déplacés de "
            "0.098 s au plus, sur ses images clés.",
        )

    def test_the_program_table_of_the_clip_declares_its_video_as_a_disc_does(
        self, tmp_path: Path
    ) -> None:
        """The case of issue 41: 1080i 29.97, top field first, copied; a disc of tsMuxeR, which
        an Xbox One played at its speed, declares its video in the PMT too.
        """
        pytest.importorskip("bdmvkit")
        source = bluray_source(
            tmp_path / "film.mkv", rate=(30000, 1001), scan=ScanType.INTERLACED, frames=60
        )
        film = TitlePlan(
            number=1,
            source_id="film",
            name="Film",
            source=source,
            chapters=(0.0,),
            audio=(AudioPlan(),),
            duration_s=2.0,
            copy_video=True,
        )
        plan = DiscPlan(
            name="Copie",
            volume_label="COPIE",
            frame_rate=FPS_29_97,
            first_play=Destination.to_title(1),
            top_menu=None,
            titles=(film,),
            menus=(),
        )
        disc = tmp_path / "disc"
        BdmvkitWriter().write(plan, tmp_path / "images", disc)
        data = (disc / "BDMV" / "STREAM" / "00001.m2ts").read_bytes()
        found = [
            bdparse.parse_pmt(data[at + 5 + data[at + 4] : at + 188])
            for at in range(4, len(data), 192)
            if data[at + 1] == 0x41 and data[at + 2] == 0x00  # the PMT, where it starts
        ]
        assert found and all(section["crc_ok"] for section in found)
        # "HDMV", H.264, 1080i at 29.97, 16:9, in every one of them
        assert {
            item["descriptors"]
            for section in found
            for item in section["streams"]
            if item["pid"] == "0x1011"
        } == {"050848444d56ff1b443f"}
