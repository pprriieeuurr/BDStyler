"""What the tests of a kept sound share: a clip of LPCM written the way the writer writes it, and
a reader of its packets that shares nothing with ffmpeg's decoder (it follows the format of the
BDAV LPCM packet: a 4-byte header, then the samples of every slot one after the other).

The header of a packet says the channel assignment, the sampling frequency and the depth; the
samples of one instant come in slots (the channels rounded up to an even number), in the order of
the assignment — which is not the order of the source for a 5.1 sound (the LFE comes last).
"""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path

import pytest

from bdstyler.bdmv.audio_chain import lpcm_args

#: The code of a sampling frequency in the header of an LPCM packet.
RATE_NIBBLE = {48_000: 1, 96_000: 4, 192_000: 5}
#: The depth in the header: 16 bits, then 24 bits (20 bits has no use here).
DEPTH_FLAG = {16: 1, 24: 3}
#: ffprobe's name of an arrangement of the channels, and where ``pcm_bluray`` of ffmpeg 6.1.1 puts
#: it: its number of channels, the assignment that it writes in the header, and for each slot, the
#: number (from 1) of the source channel that the slot carries, ``0`` for a slot left empty.
PLACEMENT: dict[str, tuple[int, int, tuple[int, ...]]] = {
    "stereo": (2, 3, (1, 2)),
    "3.0": (3, 4, (1, 2, 3, 0)),
    "3.0(back)": (3, 5, (1, 2, 3, 0)),
    "4.0": (4, 6, (1, 2, 3, 4)),
    "quad": (4, 7, (1, 2, 3, 4)),
    "quad(side)": (4, 7, (1, 2, 3, 4)),
    "5.0(side)": (5, 8, (1, 2, 3, 4, 5, 0)),
    "5.1": (6, 9, (1, 2, 3, 5, 6, 4)),
    "5.1(side)": (6, 9, (1, 2, 3, 5, 6, 4)),
    "7.0": (7, 10, (1, 2, 3, 6, 4, 5, 7, 0)),
    "7.1": (8, 11, (1, 2, 3, 7, 5, 6, 8, 4)),
}
#: The frequency (Hz) of each channel of the 5.1 sound that :func:`distinct_channels` makes.
DISTINCT = (330, 440, 550, 110, 660, 770)
#: Level of the channel number n of a test sound, as a share of full scale: a constant n x 1 %.
STEP = 0.01


def level_source(ffmpeg: str, folder: Path, layout: str, channels: int, rate: int) -> Path:
    """0.5 s of constant levels, one for each channel (1 %, 2 %, 3 %…), in 32-bit samples: the
    sound's own order of channels is the one of ``layout``, so a channel that moves can be found.
    """
    path = folder / f"levels-{layout.replace('(', '_').replace(')', '')}-{rate}.wav"
    if not path.exists():
        expression = "|".join(f"{(number + 1) * STEP}" for number in range(channels))
        command = [
            ffmpeg, "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i",
            f"aevalsrc={expression}:d=0.5:s={rate}:c={layout}", "-c:a", "pcm_s32le", str(path),
        ]  # fmt: skip
        subprocess.run(command, check=True, timeout=60)
    return path


def lpcm_clip(ffmpeg: str, source: Path, folder: Path, rate: int, depth: int) -> Path:
    """The clip that the writer's graph and arguments make of ``source`` (``[0:0]apad``, then
    :func:`~bdstyler.bdmv.audio_chain.lpcm_args`): a transport stream of the BDAV kind with a
    sound alone, on the PID of the first sound track of a disc.
    """
    clip = folder / f"{source.stem}-{depth}.m2ts"
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(source),
        "-filter_complex", "[0:0]apad[a0]", "-map", "[a0]", *lpcm_args(0, depth, rate),
        "-streamid", "0:4352", "-t", "0.5", "-f", "mpegts", "-mpegts_m2ts_mode", "1", str(clip),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=60, capture_output=True)
    return clip


def packets(clip: Path, pid: int = 0x1100) -> list[bytes]:
    """The payload of each PES packet of the PID ``pid`` of a BDAV clip (192-byte packets): the
    LPCM header, then the samples.
    """
    data = clip.read_bytes()
    found: list[bytearray] = []
    for start in range(0, len(data), 192):
        ts = data[start + 4 : start + 192]
        assert ts[0] == 0x47, f"no sync byte at {start}"
        if ((ts[1] & 0x1F) << 8 | ts[2]) != pid:
            continue
        offset = 4
        if ts[3] >> 4 & 2:  # an adaptation field
            offset += 1 + ts[4]
        if not ts[3] >> 4 & 1:  # no payload
            continue
        body = ts[offset:]
        if ts[1] & 0x40:  # a PES packet starts here
            assert body[:3] == b"\x00\x00\x01", body[:8].hex()
            found.append(bytearray(body[9 + body[8] :]))
        else:
            found[-1] += body
    return [bytes(payload) for payload in found]


def header_of(payload: bytes) -> tuple[int, int, int, int]:
    """(payload size, channel assignment, rate code, depth flag) of the 4-byte header."""
    size = int.from_bytes(payload[:2], "big")
    return size, payload[2] >> 4, payload[2] & 0x0F, payload[3] >> 6


def placed(payload: bytes, slots: int, depth: int) -> tuple[int, ...]:
    """For each slot of the first instant of ``payload``, the number of the source channel whose
    level it carries (0: a silent slot).
    """
    width = depth // 8
    step = 1 << (depth - 1)
    body = payload[4:]
    samples = [
        int.from_bytes(body[width * slot : width * (slot + 1)], "big", signed=True)
        for slot in range(slots)
    ]
    return tuple(round(sample / step / STEP) for sample in samples)


#: The encoders that the tests of a kept sound make their sources with (a DTS core, LPCM, FLAC):
#: ``test_required_tools.py`` checks that the CI job with ffmpeg has them.
SOUND_ENCODERS = ("dca", "pcm_bluray", "flac")


def ffmpeg_with(*names: str, kind: str = "encoder") -> str:
    """The ffmpeg of the PATH, if it has the encoders (or, with ``kind="filter"``, the filters)
    ``names`` (many builds have no DTS encoder); the test is skipped otherwise — and fails where
    the tools are required (``BDSTYLER_REQUIRE_INTEGRATION``, the CI job with ffmpeg: a skip
    there would turn the real tests of the feature into skipped ones without a word).
    """
    path = shutil.which("ffmpeg")
    assert path is not None
    listing = subprocess.run(
        [path, "-hide_banner", f"-{kind}s"], capture_output=True, text=True, check=True, timeout=60
    ).stdout
    for name in names:
        if f" {name} " not in listing:
            message = f"this ffmpeg has no {name} {kind}"
            if os.environ.get("BDSTYLER_REQUIRE_INTEGRATION"):
                pytest.fail(message)
            pytest.skip(message)
    return path


def distinct_channels(seconds: float, rate: int = 48_000) -> list[str]:
    """The lavfi input of a 5.1 sound whose six channels each carry a tone of their own (the
    frequencies of :data:`DISTINCT`, in the order of ``5.1(side)``), all along: a channel that
    moves, or two that swap, cannot be mistaken for another.
    """
    waves = "|".join(f"0.3*sin(2*PI*{hertz}*t)" for hertz in DISTINCT)
    return ["-f", "lavfi", "-i", f"aevalsrc='{waves}':s={rate}:d={seconds}:c=5.1(side)"]


def decoded(
    ffmpeg: str, source: Path, track: int, seconds: float, channels: int = 6
) -> list[list[int]]:
    """The first ``seconds`` of the sound track number ``track`` of ``source``, decoded by ffmpeg to
    32-bit integers and cut to 24 bits (what a lossless track of 24 bits holds in its upper bits),
    one list of samples for each of its ``channels``.
    """
    done = subprocess.run(
        [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-i", str(source), "-map",
         f"0:a:{track}", "-t", str(seconds), "-f", "s32le", "-"],
        capture_output=True, check=True, timeout=120,
    )  # fmt: skip
    data = done.stdout
    values = [
        int.from_bytes(data[at : at + 4], "little", signed=True) >> 8
        for at in range(0, len(data) // 4 * 4, 4)
    ]
    return [values[channel::channels] for channel in range(channels)]


def unplaced(
    payloads: Sequence[bytes], order: Sequence[int], depth: int, instants: int
) -> list[list[int]]:
    """The first ``instants`` samples of each source channel, read from the packets of a LPCM
    track: each instant holds one sample for each slot, ``depth`` bits big-endian one after the
    other, and ``order`` says which source channel (from 1; 0: none) each slot carries. The
    channels come back in the order of the source.
    """
    width = depth // 8
    found: dict[int, list[int]] = {number: [] for number in order if number}
    for payload in payloads:
        body = payload[4:]  # after the header of the packet
        for start in range(0, len(body) - len(order) * width + 1, len(order) * width):
            for slot, number in enumerate(order):
                at = start + slot * width
                if number and len(found[number]) < instants:
                    found[number].append(int.from_bytes(body[at : at + width], "big", signed=True))
        if all(len(values) >= instants for values in found.values()):
            break
    return [found[number] for number in sorted(found)]
