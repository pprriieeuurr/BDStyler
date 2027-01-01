"""The program map tables of the clips that run over several transport packets
(``bdstyler.bdmv.program_map``), on clips made by hand; the real ones are in
``tests/integration/test_many_tracks.py``.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from types import SimpleNamespace

import pytest

from bdstyler.bdmv import program_map
from bdstyler.bdmv.program_map import (
    remove_streams,
    set_stream_types,
    stream_pids,
    whole_program_maps,
)
from bdstyler.diagnostics import bdparse

m2ts = pytest.importorskip("bdmvkit.m2ts")
disc = pytest.importorskip("bdmvkit.disc")
nav = pytest.importorskip("bdmvkit.nav")
errors = pytest.importorskip("bdmvkit.errors")
formats = pytest.importorskip("bdmvkit.formats")
igs = pytest.importorskip("bdmvkit.igs")

PMT_PID, VIDEO_PID = 0x0100, 0x1011
H264, AC3, DTS, DTS_HD_MA, PGS = 0x1B, 0x81, 0x82, 0x86, 0x90

#: A stream of a table: its PID, its stream type and its descriptors.
Stream = tuple[int, int, bytes]


def streams_of(sounds: int, subtitles: int, sound_type: int = AC3) -> list[Stream]:
    """The streams of the table of a movie: its video, ``sounds`` sound tracks and ``subtitles``
    subtitle tracks, with the descriptors that ffmpeg writes."""
    descriptors = bytes([0x05, 4]) + b"AC-3" + bytes([0x81, 4, 0x06, 0x48, 0x0F, 0x00])
    return [
        (VIDEO_PID, H264, b""),
        *((0x1100 + n, sound_type, descriptors) for n in range(sounds)),
        *((0x1200 + n, PGS, b"") for n in range(subtitles)),
    ]


def pids_of(streams: Sequence[Stream]) -> dict[int, int]:
    return {pid: kind for pid, kind, _ in streams}


def section(streams: Sequence[Stream]) -> bytes:
    """A program map section, from its table id to its CRC."""
    info = bytes([0x05, 4]) + b"HDMV"  # the registration descriptor of a disc
    body = (1).to_bytes(2, "big") + b"\xc1\x00\x00" + (0xE000 | 0x1001).to_bytes(2, "big")
    body += (0xF000 | len(info)).to_bytes(2, "big") + info
    for pid, kind, descriptors in streams:
        body += bytes([kind]) + (0xE000 | pid).to_bytes(2, "big")
        body += (0xF000 | len(descriptors)).to_bytes(2, "big") + descriptors
    data = bytes([0x02]) + (0xB000 | len(body) + 4).to_bytes(2, "big") + body
    return data + igs.crc32(data).to_bytes(4, "big")


def source_packet(pid: int, payload: bytes, *, start: bool, adaptation: int = 0) -> bytes:
    """One packet of a clip (192 bytes) with ``payload``, the rest of the packet stuffed; with
    ``adaptation`` bytes of adaptation field before it."""
    header = bytes([0x47, (0x40 if start else 0) | pid >> 8, pid & 0xFF])
    header += bytes([0x30 if adaptation else 0x10])
    if adaptation:
        header += bytes([adaptation - 1]) + bytes(adaptation - 1)
    return bytes(4) + header + payload.ljust(188 - len(header), b"\xff")


def table_packets(streams: Sequence[Stream], *, adaptation: int = 0) -> list[bytes]:
    """The packets of the table of ``streams``: its pointer field, then as much of it as each
    packet takes."""
    data = b"\x00" + section(streams)
    room = 184 - adaptation
    return [
        source_packet(PMT_PID, data[at : at + room], start=at == 0, adaptation=adaptation)
        for at in range(0, len(data), room)
    ]


def video_packet() -> bytes:
    return source_packet(VIDEO_PID, b"\0\0\x01\xe0", start=True)


def clip_of(tmp_path: Path, *packets: bytes, name: str = "clip.m2ts") -> Path:
    path = tmp_path / name
    path.write_bytes(b"".join(packets))
    return path


def movie(streams: Sequence[Stream], **kwargs: int) -> bytes:
    """A clip with its table twice, between video packets (a table comes again all along)."""
    table = table_packets(streams, **kwargs)
    return b"".join([*table, video_packet(), video_packet(), *table, video_packet()])


def movie_clip(tmp_path: Path, streams: Sequence[Stream], **kwargs: int) -> Path:
    return clip_of(tmp_path, movie(streams, **kwargs))


@pytest.mark.parametrize(("sounds", "subtitles", "packets"), [(12, 24, 2), (32, 32, 4)])
def test_bdmvkit_reads_the_first_packet_only(
    tmp_path: Path, sounds: int, subtitles: int, packets: int
) -> None:
    streams = streams_of(sounds, subtitles)
    assert len(table_packets(streams)) == packets
    clip = movie_clip(tmp_path, streams)
    try:
        seen = m2ts.stream_pids(str(clip))
    except IndexError:  # the description of a stream is cut in two
        return
    assert seen != pids_of(streams)


@pytest.mark.parametrize(("sounds", "subtitles"), [(1, 2), (12, 24), (32, 32)])
def test_every_stream_of_the_table_is_read(tmp_path: Path, sounds: int, subtitles: int) -> None:
    streams = streams_of(sounds, subtitles)
    assert stream_pids(str(movie_clip(tmp_path, streams))) == pids_of(streams)


@pytest.mark.parametrize("adaptation", [1, 20, 170])
def test_the_table_is_read_after_an_adaptation_field(tmp_path: Path, adaptation: int) -> None:
    streams = streams_of(12, 24)
    clip = movie_clip(tmp_path, streams, adaptation=adaptation)
    assert stream_pids(str(clip)) == pids_of(streams)


def test_the_packets_of_other_streams_are_passed_over(tmp_path: Path) -> None:
    streams = streams_of(12, 24)
    first, second = table_packets(streams)
    clip = clip_of(tmp_path, video_packet(), first, video_packet(), video_packet(), second)
    assert stream_pids(str(clip)) == pids_of(streams)


def test_a_table_of_one_packet_is_read_as_bdmvkit_reads_it(tmp_path: Path) -> None:
    streams = streams_of(2, 3)
    clip = movie_clip(tmp_path, streams)
    assert stream_pids(str(clip)) == m2ts.stream_pids(str(clip))


def test_a_clip_without_a_table_is_refused(tmp_path: Path) -> None:
    clip = clip_of(tmp_path, video_packet(), video_packet())
    with pytest.raises(errors.BdmvError, match="no program map table"):
        stream_pids(str(clip))


@pytest.mark.parametrize("end", ["the clip ends", "the table comes again"])
def test_a_table_cut_short_is_refused(tmp_path: Path, end: str) -> None:
    first, _ = table_packets(streams_of(12, 24))
    packets = [first] if end == "the clip ends" else [first, first]
    clip = clip_of(tmp_path, *packets)
    with pytest.raises(errors.BdmvError, match="no program map table"):
        stream_pids(str(clip))
    with pytest.raises(errors.BdmvError, match="cut short"):
        set_stream_types(str(clip), {0x1100: DTS_HD_MA})


def test_a_table_that_does_not_match_its_checksum_is_not_retyped(tmp_path: Path) -> None:
    streams = streams_of(12, 24, DTS)
    first, second = table_packets(streams)
    # one byte of the second packet changed, as if a packet of another clip had been taken
    wrong = second[:20] + bytes([second[20] ^ 0xFF]) + second[21:]
    clip = clip_of(tmp_path, first, wrong)
    before = clip.read_bytes()
    with pytest.raises(errors.BdmvError, match="does not match its checksum"):
        set_stream_types(str(clip), {0x1100: DTS_HD_MA})
    assert clip.read_bytes() == before


def retyped(streams: Sequence[Stream], types: dict[int, int]) -> list[Stream]:
    return [(pid, types.get(pid, kind), descriptors) for pid, kind, descriptors in streams]


@pytest.mark.parametrize("chunk", [192, 3 * 192, 1 << 22])
def test_the_types_are_set_in_every_table_and_nothing_else(tmp_path: Path, chunk: int) -> None:
    streams = streams_of(12, 24, DTS)
    # the first sound is in the first packet of the table, the last one in the second
    types = {0x1100: DTS_HD_MA, 0x110B: DTS_HD_MA, 0x1217: PGS}
    clip = movie_clip(tmp_path, streams)
    set_stream_types(str(clip), types, chunk=chunk)
    assert clip.read_bytes() == movie(retyped(streams, types))  # the new CRC included
    # (the CRC of a section made here is one that the diagnostics reader finds right)
    assert bdparse.parse_pmt(section(retyped(streams, types)))["crc_ok"]


def test_the_types_are_set_in_a_table_cut_by_other_packets(tmp_path: Path) -> None:
    streams = streams_of(12, 24, DTS)
    types = {0x1100: DTS_HD_MA, 0x110B: DTS_HD_MA}
    first, second = table_packets(streams)
    clip = clip_of(tmp_path, first, video_packet(), second, video_packet())
    set_stream_types(str(clip), types)
    new_first, new_second = table_packets(retyped(streams, types))
    assert clip.read_bytes() == b"".join([new_first, video_packet(), new_second, video_packet()])
    assert stream_pids(str(clip))[0x110B] == DTS_HD_MA


@pytest.mark.parametrize(("sounds", "subtitles"), [(2, 3), (12, 24), (32, 32)])
def test_streams_are_taken_out_of_every_table_and_nothing_else(
    tmp_path: Path, sounds: int, subtitles: int
) -> None:
    """The AC-3 cores, once they are folded into their TrueHD tracks (``bdmv.truehd``)."""
    streams = [*streams_of(sounds, subtitles), (0x1F00, AC3, b""), (0x1F01, AC3, b"\x05\x00")]
    clip = movie_clip(tmp_path, streams)
    remove_streams(str(clip), {0x1F00, 0x1F01})
    kept = streams[:-2]
    assert stream_pids(str(clip)) == pids_of(kept)
    data = clip.read_bytes()
    assert len(data) == len(movie(streams))  # in place: what the table lost is stuffing
    # the payloads of each table: the one made without them, then stuffing; the rest as it was
    count = len(table_packets(streams))
    found = b"".join(data[at * 192 + 8 : (at + 1) * 192] for at in range(count))
    assert found == (b"\x00" + section(kept)).ljust(len(found), b"\xff")
    assert data[count * 192 : (count + 2) * 192] == video_packet() * 2
    assert bdparse.parse_pmt(section(kept))["crc_ok"]


def test_a_stream_that_the_table_does_not_name_changes_nothing(tmp_path: Path) -> None:
    clip = movie_clip(tmp_path, streams_of(2, 3))
    before = clip.read_bytes()
    remove_streams(str(clip), {0x1F00})
    assert clip.read_bytes() == before


def test_a_table_that_does_not_match_its_checksum_is_not_shortened(tmp_path: Path) -> None:
    first, second = table_packets(streams_of(12, 24))
    wrong = second[:20] + bytes([second[20] ^ 0xFF]) + second[21:]
    clip = clip_of(tmp_path, first, wrong)
    before = clip.read_bytes()
    with pytest.raises(errors.BdmvError, match="does not match its checksum"):
        remove_streams(str(clip), {0x1100})
    assert clip.read_bytes() == before


def test_a_table_of_one_packet_is_retyped_as_bdmvkit_retypes_it(tmp_path: Path) -> None:
    streams = streams_of(2, 3, DTS)
    types = {0x1100: DTS_HD_MA}
    ours = movie_clip(tmp_path, streams)
    theirs = clip_of(tmp_path, ours.read_bytes(), name="theirs.m2ts")
    set_stream_types(str(ours), types)
    m2ts.set_stream_types(str(theirs), types)
    assert ours.read_bytes() == theirs.read_bytes()


def test_the_pid_of_the_table_is_that_of_bdmvkit() -> None:
    assert program_map._PMT_PID == formats.PMT_PID == PMT_PID


def test_bdmvkit_checks_and_marks_the_tracks_of_a_long_table(tmp_path: Path) -> None:
    """The two places of ``bdmvkit`` that read the table of a clip: the check of the tracks of a
    title, and the types that its DTS-HD tracks must take."""
    streams = streams_of(12, 24, DTS)
    clip = str(movie_clip(tmp_path, streams))
    title = SimpleNamespace(
        id="film",
        clip=clip,
        audio=[SimpleNamespace(coding=DTS_HD_MA)] + [SimpleNamespace(coding=DTS)] * 11,
        subtitles=[None] * 24,
    )
    with whole_program_maps():
        disc._check_streams(1, title)
        assert nav.audio_stream_types(title) == {0x1100: DTS_HD_MA}
        nav.set_stream_types(clip, {0x1100: DTS_HD_MA})
        assert nav.stream_pids(clip)[0x1100] == DTS_HD_MA
        assert m2ts.stream_pids(clip)[0x1100] == DTS_HD_MA


@pytest.mark.parametrize("failing", [False, True])
def test_bdmvkit_gets_its_own_functions_back(failing: bool) -> None:
    names = [
        (m2ts, "stream_pids"),
        (m2ts, "set_stream_types"),
        (disc, "stream_pids"),
        (nav, "stream_pids"),
        (nav, "set_stream_types"),
    ]
    before = [getattr(module, name) for module, name in names]

    def inside() -> None:
        with whole_program_maps():
            assert [getattr(module, name) for module, name in names] == [
                stream_pids if name == "stream_pids" else set_stream_types for _, name in names
            ]
            if failing:
                raise RuntimeError

    if failing:
        with pytest.raises(RuntimeError):
            inside()
    else:
        inside()
    assert [getattr(module, name) for module, name in names] == before
