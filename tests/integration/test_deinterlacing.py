"""An interlaced source on a disc: the clip the writer makes has no comb (real ffmpeg, x264 and
``bdmvkit``).

``idet`` is the judge: the ``field_order`` that ffprobe reads in the clip says nothing here,
``bdmvkit`` writes the progressive pictures of a 25 or 29.97 pictures a second disc coded as
interlaced (``fake-interlaced``) whatever they were.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.encoders.ffprobe import probe_media
from bdstyler.models import FPS_25, Deinterlace, ScanType

from .interlace_support import (
    FieldCount,
    field_count,
    interlaced_source,
    psf_source,
    psnr,
    write_disc,
)

ORDERS = ("tff", "bff")

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]


def write_clips(root: Path, sources: dict[str, tuple[Path, Deinterlace]]) -> dict[str, FieldCount]:
    """Writes a 25 pictures a second disc with a movie for each source (in the draft preset) and
    counts the fields of the clip of each, by name.
    """
    _, disc = write_disc(root, sources, FPS_25)
    return {
        name: field_count(disc / "BDMV" / "STREAM" / f"{number:05d}.m2ts")
        for number, name in enumerate(sources, 1)
    }


@pytest.fixture(scope="module")
def sources(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("interlaced")
    sources = {
        order: interlaced_source(root / f"{order}.mkv", order=order) for order in ("tff", "bff")
    }
    # the same comb with nothing in the file to say so (the case "Always deinterlace" is for)
    sources["unflagged"] = interlaced_source(root / "unflagged.mkv", flagged=False)
    return sources


@pytest.fixture(scope="module")
def clips(
    tmp_path_factory: pytest.TempPathFactory, sources: dict[str, Path]
) -> dict[str, FieldCount]:
    """Every movie of one disc: the two sources as they come, the first one with the choice
    switched off (the control: the comb must show where the filter is not asked for).
    """
    return write_clips(
        tmp_path_factory.mktemp("disc"),
        {
            "tff auto": (sources["tff"], Deinterlace.AUTO),
            "tff off": (sources["tff"], Deinterlace.OFF),
            "bff auto": (sources["bff"], Deinterlace.AUTO),
            "bff off": (sources["bff"], Deinterlace.OFF),
            "unflagged auto": (sources["unflagged"], Deinterlace.AUTO),
            "unflagged on": (sources["unflagged"], Deinterlace.ON),
            "unflagged off": (sources["unflagged"], Deinterlace.OFF),
        },
    )


class TestTheSources:
    @pytest.mark.parametrize("order", ORDERS)
    def test_the_analysis_calls_them_interlaced_and_the_filter_sees_the_comb(
        self, sources: dict[str, Path], order: str
    ) -> None:
        video = probe_media(sources[order]).video
        assert video is not None and video.scan_type is ScanType.INTERLACED
        assert (video.width, video.height) == (1920, 1080)
        assert field_count(sources[order]).mostly_combed(order)


class TestTheClipOfAnInterlacedSource:
    @pytest.mark.parametrize("order", ORDERS)
    def test_it_has_no_comb_by_default(self, clips: dict[str, FieldCount], order: str) -> None:
        found = clips[f"{order} auto"]
        assert found.mostly_progressive(), found

    @pytest.mark.parametrize("order", ORDERS)
    def test_it_keeps_its_comb_when_deinterlacing_is_off(
        self, clips: dict[str, FieldCount], order: str
    ) -> None:
        found = clips[f"{order} off"]
        assert found.mostly_combed(order), found

    @pytest.mark.parametrize("name", ["tff auto", "tff off", "bff auto", "bff off"])
    def test_it_is_as_long_as_the_source(self, clips: dict[str, FieldCount], name: str) -> None:
        # two seconds at 25 pictures a second: none lost, none made twice
        assert 45 <= clips[name].total <= 55, clips[name]


class TestTheClipOfAFileThatDoesNotSayItIsInterlaced:
    """The flags of a file are what the automatic choice goes by: a comb that nothing announces
    stays, unless the title is told to deinterlace whatever the flags say.
    """

    def test_the_analysis_takes_it_for_progressive_though_the_filter_sees_the_comb(
        self, sources: dict[str, Path]
    ) -> None:
        video = probe_media(sources["unflagged"]).video
        assert video is not None and video.scan_type is ScanType.PROGRESSIVE
        assert field_count(sources["unflagged"]).mostly_combed("tff")

    def test_deinterlacing_on_gives_a_clip_without_comb(self, clips: dict[str, FieldCount]) -> None:
        assert clips["unflagged on"].mostly_progressive(), clips["unflagged on"]

    @pytest.mark.parametrize("choice", ["auto", "off"])
    def test_the_other_choices_leave_the_comb_as_it_is(
        self, clips: dict[str, FieldCount], choice: str
    ) -> None:
        found = clips[f"unflagged {choice}"]
        assert found.mostly_combed("tff"), found


class TestWholePicturesStoredAsFields:
    """A file that says interlaced over pictures that are whole (PsF) is deinterlaced by the
    automatic choice for nothing: the picture is a little less sharp. Not deinterlacing is the
    way out that the tooltip and the guides name.
    """

    def test_the_automatic_choice_softens_them_and_not_deinterlacing_does_not(
        self, tmp_path: Path
    ) -> None:
        source = psf_source(tmp_path / "psf.mkv")
        video = probe_media(source).video
        assert video is not None and video.scan_type is ScanType.INTERLACED
        assert field_count(source).mostly_progressive()  # nothing to deinterlace in it
        plan, disc = write_disc(
            tmp_path,
            {"auto": (source, Deinterlace.AUTO), "off": (source, Deinterlace.OFF)},
            FPS_25,
        )
        assert [title.deinterlace for title in plan.titles] == [True, False]
        stream = disc / "BDMV" / "STREAM"
        auto, off = psnr(stream / "00001.m2ts", source), psnr(stream / "00002.m2ts", source)
        assert off > auto + 6, (off, auto)
