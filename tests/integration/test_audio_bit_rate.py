"""The AC-3 bit rate of the disc, written for real (real ffmpeg, x264 and ``bdmvkit``, the draft
preset): what ffprobe says of the clip, what the independent parser reads of its PMT, its clip
information file and its PlayList, and the room that the disc was said to need.

A disc that keeps the setting automatic is still written as it always was (192 kbit/s in stereo,
448 kbit/s from 6 channels).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from bdstyler.bdmv import WriteOptions
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.diagnostics import bdparse
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.models import Ac3BitRate, Project, Title, TrackSelection

from .interlace_support import disc_of

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

#: The AC-3 coding type of a disc (BD-ROM: 0x81), as the PMT, the clip information file and the
#: PlayList each declare it.
AC3 = "0x81"


@pytest.fixture(scope="module")
def film(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A 3 s movie with two sound tracks, both AAC, that the disc converts: a stereo one and a
    5.1 one.
    """
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    path = tmp_path_factory.mktemp("films-ac3") / "film.mkv"
    tone = "sine=frequency={}:sample_rate=48000:duration=3"
    five_one = "pan=5.1|c0=c0|c1=c0|c2=c0|c3=c0|c4=c0|c5=c0"
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=24000/1001:duration=3",
        "-f", "lavfi", "-i", tone.format(440), "-f", "lavfi", "-i", tone.format(330),
        "-map", "0:v", "-map", "1:a", "-map", "2:a", "-c:v", "libx264", "-preset", "ultrafast",
        "-ac:a:0", "2", "-filter:a:1", five_one, "-c:a", "aac", str(path),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=180)
    return path


def written(root: Path, film: Path, rate: Ac3BitRate) -> tuple[DiscPlan, Path]:
    """The disc of ``film`` (every track of it) with the AC-3 bit rate ``rate``."""
    project = Project.new("Son AC-3")
    media = probe_media(film)
    project.add_title(
        Title(
            name="Film",
            source_path=film,
            media=media,
            audio_tracks=[
                TrackSelection(stream_index=a.index, language="eng") for a in media.audio
            ],
        )
    )
    project.disc.ac3_bit_rate = rate
    plan = disc_of(project)
    disc = root / f"disc-{rate.value}"
    BdmvkitWriter().write(plan, root / "images", disc, options=WriteOptions(draft=True))
    return plan, disc


def sound_of(clip: Path) -> list[tuple[str, int, int]]:
    """(codec, channels, bit rate) of each sound track of ``clip``, from ffprobe."""
    ffprobe = shutil.which("ffprobe")
    assert ffprobe is not None
    done = subprocess.run(
        [ffprobe, "-v", "error", "-select_streams", "a", "-print_format", "json",
         "-show_entries", "stream=codec_name,channels,bit_rate", str(clip)],
        capture_output=True, text=True, check=True, timeout=60,
    )  # fmt: skip
    return [
        (s["codec_name"], int(s["channels"]), int(s["bit_rate"]))
        for s in json.loads(done.stdout)["streams"]
    ]


@pytest.fixture(scope="module")
def discs(
    tmp_path_factory: pytest.TempPathFactory, film: Path
) -> dict[Ac3BitRate, tuple[DiscPlan, Path]]:
    root = tmp_path_factory.mktemp("discs-ac3")
    return {rate: written(root, film, rate) for rate in (Ac3BitRate.AUTO, Ac3BitRate.K384)}


class TestTheRateIsWritten:
    def test_a_disc_at_384_kbit_has_two_tracks_at_384_kbit(
        self, discs: dict[Ac3BitRate, tuple[DiscPlan, Path]]
    ) -> None:
        _, disc = discs[Ac3BitRate.K384]
        assert sound_of(disc / "BDMV" / "STREAM" / "00001.m2ts") == [
            ("ac3", 2, 384_000),
            ("ac3", 6, 384_000),
        ]

    def test_an_automatic_disc_is_192_kbit_in_stereo_and_448_kbit_in_5_1(
        self, discs: dict[Ac3BitRate, tuple[DiscPlan, Path]]
    ) -> None:
        _, disc = discs[Ac3BitRate.AUTO]
        assert sound_of(disc / "BDMV" / "STREAM" / "00001.m2ts") == [
            ("ac3", 2, 192_000),
            ("ac3", 6, 448_000),
        ]

    @pytest.mark.parametrize("rate", [Ac3BitRate.AUTO, Ac3BitRate.K384])
    def test_the_disc_declares_ac_3_in_its_pmt_clip_information_and_playlist(
        self, discs: dict[Ac3BitRate, tuple[DiscPlan, Path]], rate: Ac3BitRate
    ) -> None:
        """The rate is not declared anywhere (only the coding, the channels and the language):
        the three files say what they always said of an AC-3 track.
        """
        _, disc = discs[rate]
        found = bdparse.read_disc(disc)
        pmt = [
            s["type"] for s in found["streams"]["00001"]["pmt"]["streams"] if s["pid"] != "0x1011"
        ]
        clip = [
            (s["coding"], s["attr"][:2])
            for s in found["clips"]["00001"]["programs"][0]["streams"]
            if s["pid"] != "0x1011"
        ]
        playlist = [
            (s["coding"], s["attr"][:2])
            for s in found["playlists"]["00001"]["items"][0]["streams"]
            if s["kind"] == "audio"
        ]
        assert pmt == [AC3, AC3]
        assert clip == playlist == [(AC3, "31"), (AC3, "61")]  # stereo, then multichannel

    def test_the_size_that_was_announced_holds_the_disc_that_was_written(
        self, discs: dict[Ac3BitRate, tuple[DiscPlan, Path]]
    ) -> None:
        for plan, disc in discs.values():
            real = sum(f.stat().st_size for f in disc.rglob("*") if f.is_file())
            bound = BdmvkitWriter().size_bound(plan)
            assert bound is not None and bound >= real

    def test_the_larger_sound_takes_more_room_in_the_clip_and_in_the_announcement(
        self, discs: dict[Ac3BitRate, tuple[DiscPlan, Path]]
    ) -> None:
        (auto_plan, auto_disc), (rated_plan, rated_disc) = (
            discs[Ac3BitRate.AUTO],
            discs[Ac3BitRate.K384],
        )
        clip = Path("BDMV") / "STREAM" / "00001.m2ts"
        assert (rated_disc / clip).stat().st_size > (auto_disc / clip).stat().st_size
        auto_bound = BdmvkitWriter().size_bound(auto_plan)
        rated_bound = BdmvkitWriter().size_bound(rated_plan)
        assert auto_bound is not None and rated_bound is not None and rated_bound > auto_bound
