"""What the tests of the judge of the sound tracks share: a disc that declares sound tracks, as
``bdparse.read_disc`` would return it, as far as the sound is concerned.
"""

from __future__ import annotations

from typing import Any

#: The PID of the first sound track of a movie (the next ones follow): the writer's layout, written
#: here again so that a test of the judge does not follow a change of the judge's own constant.
FIRST_PID = 0x1100
#: What a movie of a stereo AC-3, a DTS 5.1 and an LPCM 5.1 at 96 kHz declares: the coding type
#: and the first byte of the attributes of each track.
DECLARED = [(0x81, 0x31), (0x82, 0x61), (0x80, 0x64)]


def stream_entries(tracks: list[tuple[int, int]]) -> tuple[list[Any], list[Any], list[Any]]:
    """The audio streams of the table of the PlayList, of the clip information and of the PMT."""
    mpls, clpi, pmt = [], [], []
    for k, (coding, attributes) in enumerate(tracks):
        pid, language = FIRST_PID + k, "656e67"  # "eng"
        mpls.append(
            {
                "kind": "audio",
                "entry_type": 1,
                "pid": pid,
                "coding": f"0x{coding:02X}",
                "attr": f"{attributes:02x}{language}",
            }
        )
        clpi.append(
            {"pid": f"0x{pid:04X}", "coding": f"0x{coding:02X}", "attr": f"{attributes:02x}656e67"}
        )
        pmt.append({"type": f"0x{coding:02X}", "pid": f"0x{pid:04X}", "descriptors": ""})
    return mpls, clpi, pmt


def disc(tracks: list[tuple[int, int]] | None = None) -> dict[str, Any]:
    """A disc of one movie (PlayList 00001, clip 00001) that declares ``tracks`` three times, next
    to a video and a subtitle track, which the judge must not take for sounds.
    """
    mpls, clpi, pmt = stream_entries(DECLARED if tracks is None else tracks)
    video = {"kind": "video", "entry_type": 1, "pid": 0x1011, "coding": "0x1B", "attr": "6130"}
    subtitle = {"kind": "pg", "entry_type": 1, "pid": 0x1200, "coding": "0x90", "attr": "656e6700"}
    return {
        "playlists": {"00001": {"items": [{"clip": "00001", "streams": [video, *mpls, subtitle]}]}},
        "clips": {
            "00001": {
                "programs": [
                    {
                        "streams": [
                            {"pid": "0x1011", "coding": "0x1B", "attr": "6130"},
                            *clpi,
                            {"pid": "0x1200", "coding": "0x90", "attr": "656e6700"},
                        ]
                    }
                ]
            }
        },
        "streams": {
            "00001": {
                "pmt": {
                    "streams": [
                        {"type": "0x1B", "pid": "0x1011", "descriptors": ""},
                        *pmt,
                        {"type": "0x90", "pid": "0x1200", "descriptors": ""},
                    ]
                }
            }
        },
    }
