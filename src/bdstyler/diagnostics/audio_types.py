"""The sound tracks of a movie as its files declare them: PMT, clip information and PlayList.

A disc whose sound is only AC-3, as every disc was until DTS, LPCM and TrueHD could be kept
(EXPERIMENTAL: **not tried on a player yet**), is not judged here: its report is the one it always
was. A movie that keeps a DTS or a TrueHD track as it is, or writes one as LPCM, must say so **the
same way in three places**, for each of its sound tracks, in the order of its PIDs (``0x1100`` for
the first, the next ones follow):

* the **PMT** of its clip, in the transport stream: the stream type of the PID;
* the **clip information** (CLPI): the coding type of the PID, then its attributes;
* the **PlayList** (MPLS): the same coding type and the same attributes, in the table of the
  streams of its first item.

The coding type is the one of the libbluray enumeration (``bd_stream_type_e``): ``0x80`` LPCM,
``0x81`` AC-3, ``0x82`` DTS, ``0x83`` TrueHD (its AC-3 core, on the same PID, has no type of its
own), ``0x85`` DTS-HD High Resolution, ``0x86`` DTS-HD Master Audio. The first byte of the
attributes holds the audio format in its high four bits (``bd_audio_format_e``: 3 stereo, 6
multichannel) and the sampling frequency in its low four (``bd_audio_rate_e``: 1 for 48 kHz, 4 for
96, 5 for 192; a DTS-HD or TrueHD track above 48 kHz is declared at the rate of its 48 kHz core,
14 for 96 kHz and 12 for 192). The depth of an LPCM track is in the header of its packets, not in
the attributes. A track of one or two channels is declared stereo: the writer makes mono AC-3 into
stereo, and mono LPCM and TrueHD are never kept.

Each place is compared with what the plan asks, so they agree with one another when all three
pass. The tables are this module's own, as everything of the judges is; a test compares them with
the library of the writer. Nothing but the standard library and the plan.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from bdstyler.bdmv.plan import AudioPlan

__all__ = [
    "CODINGS",
    "CORE_RATE_CODES",
    "FIRST_PID",
    "RATE_CODES",
    "ExpectedSound",
    "check_sounds",
    "expected_sounds",
]

#: The PID of the first sound track of a movie, as the writer multiplexes it; the next ones follow.
FIRST_PID = 0x1100
#: How far the PIDs of the sound tracks go: those of the primary sound of a Blu-ray, at most 32.
_PID_LIMIT = FIRST_PID + 0x20
#: The coding type of each kind of track of the plan.
CODINGS = {"lpcm": 0x80, "ac3": 0x81, "dts": 0x82, "truehd": 0x83, "dtshd": 0x85, "dtshd_ma": 0x86}
#: The sampling frequency codes of the attributes: 48, 96 and 192 kHz.
RATE_CODES = {48_000: 1, 96_000: 4, 192_000: 5}
#: What a DTS-HD or TrueHD track above 48 kHz declares: the code of its 48 kHz core.
CORE_RATE_CODES = {96_000: 14, 192_000: 12}
#: The audio format of a track of one or two channels, and of more.
_STEREO, _MULTICHANNEL = 3, 6
#: The kinds of track that make a movie worth judging: a DTS or a TrueHD kept as it is, LPCM
#: written.
_JUDGED = ("lpcm", "dts", "dtshd", "dtshd_ma", "truehd")
#: The kinds of track that have a 48 kHz core, and declare its rate above 48 kHz.
_WITH_CORE = ("dtshd", "dtshd_ma", "truehd")

#: A track as one place declares it: its PID, its coding type or stream type, and the first byte
#: of its attributes (``None`` in the PMT, which has none).
_Declared = tuple[int, int, int | None]


@dataclass(frozen=True, slots=True)
class ExpectedSound:
    """A sound track as the disc must declare it."""

    coding: int
    audio_format: int
    rate_code: int

    @property
    def attributes(self) -> int:
        """The first byte of the attributes: the format, then the sampling frequency."""
        return self.audio_format << 4 | self.rate_code


def expected_sounds(audio: Sequence[AudioPlan]) -> tuple[ExpectedSound, ...]:
    """The sound tracks that the disc must declare for a movie of ``audio`` (its plan), in order;
    nothing for a movie that has no DTS or TrueHD kept and no LPCM: it is not judged.

    ``ValueError``: a track at a rate that no code names.
    """
    if not any(track.codec in _JUDGED for track in audio):
        return ()
    return tuple(_expected(track) for track in audio)


def _expected(track: AudioPlan) -> ExpectedSound:
    rate = track.sample_rate if track.codec in ("lpcm", *_WITH_CORE) else 48_000
    core_code = CORE_RATE_CODES.get(rate) if track.codec in _WITH_CORE else None
    code = core_code or RATE_CODES.get(rate)
    if code is None:
        raise ValueError(f"a {track.codec} sound track at {rate} Hz has no rate code")
    return ExpectedSound(
        coding=CODINGS[track.codec],
        audio_format=_STEREO if track.channels <= 2 else _MULTICHANNEL,
        rate_code=code,
    )


def _first_byte(attributes: str | None) -> int | None:
    """The first byte of the attributes, as hexadecimal text; ``None``: there is none."""
    return int(attributes[:2], 16) if attributes and len(attributes) >= 2 else None


def _in_range(pid: int | None) -> bool:
    return pid is not None and FIRST_PID <= pid < _PID_LIMIT


def _described(tracks: Sequence[_Declared], *, with_attributes: bool = True) -> str:
    if not tracks:
        return "none"
    return ", ".join(
        f"{pid:#06x} {coding:#04x}"
        + (f" {attributes:#04x}" if with_attributes and attributes is not None else "")
        for pid, coding, attributes in tracks
    )


def _playlist(item: Mapping[str, Any]) -> list[_Declared]:
    return [
        (stream["pid"], int(stream["coding"], 16), _first_byte(stream.get("attr")))
        for stream in item["streams"]
        if stream.get("kind") == "audio" and _in_range(stream.get("pid"))
    ]


def _clip_information(clip: Mapping[str, Any] | None) -> list[_Declared]:
    programs = (clip or {}).get("programs") or [{"streams": []}]
    return sorted(
        (pid, int(stream["coding"], 16), _first_byte(stream.get("attr")))
        for stream in programs[0]["streams"]
        if _in_range(pid := int(stream["pid"], 16))
    )


def _pmt(stream: Mapping[str, Any] | None) -> list[_Declared]:
    found = ((stream or {}).get("pmt") or {}).get("streams") or []
    return sorted(
        (pid, int(entry["type"], 16), None)
        for entry in found
        if _in_range(pid := int(entry["pid"], 16))
    )


def check_sounds(
    movie: int,
    wanted: Sequence[ExpectedSound],
    disc: Mapping[str, Any],
    playlist: Mapping[str, Any],
) -> list[tuple[bool, str]]:
    """Whether the files of ``disc`` (a result of :func:`.bdparse.read_disc`) declare the sound
    tracks ``wanted`` of movie ``movie``, whose PlayList is ``playlist``: (passed, text) for the
    PlayList (MPLS), for the clip information (CLPI) of its clip and for the PMT of that clip.
    """
    items = playlist["items"]
    name = items[0]["clip"] if items else None
    asked: list[_Declared] = [
        (FIRST_PID + k, sound.coding, sound.attributes) for k, sound in enumerate(wanted)
    ]
    types: list[_Declared] = [(pid, coding, None) for pid, coding, _ in asked]
    places = (
        ("MPLS", _playlist(items[0]) if items else [], asked, True),
        (f"clip {name} CLPI", _clip_information(disc["clips"].get(name)), asked, True),
        (f"clip {name} PMT", _pmt(disc["streams"].get(name)), types, False),
    )
    return [
        (
            found == want,
            f"title {movie}: {place}: sound tracks (PID, "
            f"{'coding type, attributes' if with_attributes else 'stream type'}) "
            f"{_described(found, with_attributes=with_attributes)} "
            f"(expected {_described(want, with_attributes=with_attributes)})",
        )
        for place, found, want, with_attributes in places
    ]
