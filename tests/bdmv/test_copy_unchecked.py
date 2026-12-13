"""A forced copy (``Title.copy_unchecked``, issue #30) skips the checks, not the declarations."""

from dataclasses import replace

from bdstyler.bdmv.compliance import check_copy
from bdstyler.models import FrameRate, VideoStreamInfo

_VIDEO = VideoStreamInfo(
    index=0, codec="h264", profile="High", level=52, width=1920, height=1080,
    pixel_format="yuv420p", frame_rate=FrameRate(24000, 1001),
)  # fmt: skip


def test_a_forced_copy_keeps_only_what_the_disc_declares() -> None:
    rate = FrameRate(24000, 1001)
    assert check_copy(_VIDEO, rate)  # level 5.2 is refused by default
    assert check_copy(_VIDEO, rate, unchecked=True) == ()
    assert check_copy(_VIDEO, FrameRate(25, 1), unchecked=True)  # another rate than the disc's
    assert check_copy(replace(_VIDEO, codec="hevc"), rate, unchecked=True)
    assert check_copy(replace(_VIDEO, height=800), rate, unchecked=True)
