"""Copy of a video onto the disc: the readers and judges of ``bdmv/h264.py`` and
``bdmv/video_copy.py`` on streams that the real x264 makes (through ffmpeg).

The streams are encoded with ``bdmvkit``'s own Blu-ray settings (``encode.video_args``): what a
copy accepts is what BDStyler itself writes when it encodes.
"""

from __future__ import annotations

import importlib
import shutil
import subprocess
from pathlib import Path

import pytest

from bdstyler.bdmv.h264 import NalType, nal_units, parse_slice_start, parse_sps

FFMPEG = shutil.which("ffmpeg")
FPS = (24000, 1001)


def _has_libx264() -> bool:
    if FFMPEG is None:
        return False
    done = subprocess.run(
        [FFMPEG, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=60
    )
    return "libx264" in done.stdout


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not _has_libx264(), reason="ffmpeg with libx264 required"),
]


def bluray_stream(out: Path, *, frames: int = 12) -> Path:
    """A raw H.264 stream (annex B) at 1920×1080, 23.976 fps, encoded as bdmvkit encodes."""
    assert FFMPEG is not None
    encode = importlib.import_module("bdmvkit.encode")
    source = f"testsrc2=size=1920x1080:rate={FPS[0]}/{FPS[1]}"
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", source, "-vf", encode.fit_filter(FPS),
        *encode.video_args(FPS), "-frames:v", str(frames), "-f", "h264", str(out),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=300)
    return out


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
