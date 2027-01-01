"""TrueHD on a disc (``bdstyler.bdmv.truehd``): the AC-3 core folded into its track, on clips made
by hand — the real ones, written by ffmpeg, are in ``tests/integration/test_truehd.py`` —, and what
``bdmvkit`` is taught about TrueHD.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.bdmv.program_map import stream_pids
from bdstyler.bdmv.truehd import (
    CODING_TRUEHD,
    CORE_PID,
    TrueHdError,
    interleave,
    truehd_tracks,
)

from .test_program_map import section, source_packet, table_packets, video_packet

pytest.importorskip("bdmvkit")
formats = pytest.importorskip("bdmvkit.formats")
errors = pytest.importorskip("bdmvkit.errors")

VIDEO_PID, TRACK, H264, AC3 = 0x1011, 0x1100, 0x1B, 0x81
PMT = [(VIDEO_PID, H264, b""), (TRACK, CODING_TRUEHD, b""), (CORE_PID, AC3, b"")]
PTS = bytes([0x21, 0x00, 0x07, 0xD8, 0x61])  # a PTS of 126000


def truehd_pes(sound: bytes) -> bytes:
    """A PES of TrueHD as ffmpeg writes it: stream_id 0xBD, a PTS, no extension."""
    header = bytes([0x80, 0x80, len(PTS)]) + PTS
    return b"\x00\x00\x01\xbd" + (len(header) + len(sound)).to_bytes(2, "big") + header + sound


def core_pes(sound: bytes) -> bytes:
    """A PES of the AC-3 of a Blu-ray as ffmpeg writes it: stream_id 0xFD, extension 0x71."""
    header = bytes([0x80, 0x81, len(PTS) + 3]) + PTS + bytes([0x01, 0x81, 0x71])
    return b"\x00\x00\x01\xfd" + (len(header) + len(sound)).to_bytes(2, "big") + header + sound


def sound(size: int, seed: int) -> bytes:
    return bytes((seed + number) % 251 for number in range(size))


def packets_of(pid: int, pes: bytes, counter: int) -> list[bytes]:
    """The source packets of ``pes``: the last one stuffed by an adaptation field."""
    packets = []
    for at in range(0, len(pes), 184):
        part = pes[at : at + 184]
        room = 184 - len(part)
        header = bytes([0x47, (0x40 if at == 0 else 0) | pid >> 8, pid & 0xFF])
        control = (0x30 if room else 0x10) | (counter + len(packets)) % 16
        stuffing = (b"\x00" + b"\xff" * room)[: max(room - 1, 0)]  # no flag, then 0xFF
        field = bytes([room - 1]) + stuffing if room else b""
        packets.append(bytes(4) + header + bytes([control]) + field + part)
    return packets


def clip(folder: Path, packets: list[bytes]) -> Path:
    path = folder / "clip.m2ts"
    path.write_bytes(b"".join(packets))
    assert path.stat().st_size % 192 == 0
    return path


def read(path: Path) -> tuple[dict[int, list[int]], dict[int, list[bytes]]]:
    """The continuity counters and the PES packets of each PID of a clip."""
    data = path.read_bytes()
    counters: dict[int, list[int]] = {}
    found: dict[int, list[bytes]] = {}
    for at in range(0, len(data), 192):
        packet = data[at + 4 : at + 192]
        assert packet[0] == 0x47
        pid = (packet[1] & 0x1F) << 8 | packet[2]
        if not packet[3] & 0x10 or pid in (0x0100, 0x1FFF):
            continue
        counters.setdefault(pid, []).append(packet[3] & 0x0F)
        start = 4 + (1 + packet[4] if packet[3] & 0x20 else 0)
        if packet[1] & 0x40:
            found.setdefault(pid, []).append(packet[start:])
        else:
            found[pid][-1] += packet[start:]
    return counters, found


def contents(pes: bytes) -> tuple[int, int | None, bytes]:
    """(stream_id, stream_id_extension, sound) of a PES, its length checked."""
    assert pes[:3] == b"\x00\x00\x01"
    assert len(pes) == 6 + int.from_bytes(pes[4:6], "big")
    header = pes[8]
    extension = pes[9 + header - 1] if pes[7] & 0x01 else None
    return pes[3], extension, pes[9 + header :]


class TestTheCoreIsFoldedIntoItsTrack:
    def test_the_packets_go_to_the_track_which_the_two_extensions_tell_apart(
        self, tmp_path: Path
    ) -> None:
        first, core, second = sound(400, 1), sound(420, 2), sound(90, 3)
        path = clip(
            tmp_path,
            [
                *table_packets(PMT),
                *packets_of(TRACK, truehd_pes(first), 0),
                *packets_of(CORE_PID, core_pes(core), 0),
                video_packet(),
                *packets_of(TRACK, truehd_pes(second), 3),
            ],
        )
        interleave(path, {CORE_PID: TRACK})
        counters, found = read(path)
        assert sorted(found) == [VIDEO_PID, TRACK]  # the PID of the core is gone
        assert [contents(pes) for pes in found[TRACK]] == [
            (0xFD, 0x72, first),
            (0xFD, 0x76, core),
            (0xFD, 0x72, second),
        ]
        assert counters[TRACK] == [number % 16 for number in range(len(counters[TRACK]))]
        assert stream_pids(str(path)) == {VIDEO_PID: H264, TRACK: CODING_TRUEHD}
        assert path.stat().st_size % 6144 == 0  # aligned units, as libbluray reads them
        assert not path.with_name("clip.m2ts.truehd").exists()

    def test_a_header_that_no_longer_fits_takes_one_more_packet(self, tmp_path: Path) -> None:
        # a PES of two packets filled to the last byte: 3 bytes more need a third
        header = len(truehd_pes(b""))
        exact = sound(2 * 184 - header, 5)
        path = clip(tmp_path, [*table_packets(PMT), *packets_of(TRACK, truehd_pes(exact), 0)])
        interleave(path, {CORE_PID: TRACK})
        counters, found = read(path)
        assert counters[TRACK] == [0, 1, 2]
        assert [contents(pes) for pes in found[TRACK]] == [(0xFD, 0x72, exact)]

    def test_the_counters_of_two_tracks_are_their_own(self, tmp_path: Path) -> None:
        table = [*PMT, (TRACK + 1, CODING_TRUEHD, b""), (CORE_PID + 1, AC3, b"")]
        parts = [sound(300, number) for number in range(4)]
        path = clip(
            tmp_path,
            [
                *table_packets(table),
                *packets_of(TRACK, truehd_pes(parts[0]), 0),
                *packets_of(TRACK + 1, truehd_pes(parts[1]), 0),
                *packets_of(CORE_PID, core_pes(parts[2]), 0),
                *packets_of(CORE_PID + 1, core_pes(parts[3]), 0),
            ],
        )
        interleave(path, {CORE_PID: TRACK, CORE_PID + 1: TRACK + 1})
        counters, found = read(path)
        assert counters[TRACK] == counters[TRACK + 1] == [0, 1, 2, 3]
        assert [contents(pes)[2] for pes in found[TRACK]] == [parts[0], parts[2]]
        assert [contents(pes)[2] for pes in found[TRACK + 1]] == [parts[1], parts[3]]

    def test_the_progress_is_given_and_may_stop_the_work(self, tmp_path: Path) -> None:
        packets = [*table_packets(PMT), *packets_of(TRACK, truehd_pes(sound(300, 1)), 0)]
        path = clip(tmp_path, packets)
        before = path.read_bytes()

        def cancelled(fraction: float) -> None:
            assert 0 < fraction <= 1
            raise KeyboardInterrupt

        with pytest.raises(KeyboardInterrupt):
            interleave(path, {CORE_PID: TRACK}, cancelled)
        assert path.read_bytes() == before and list(tmp_path.iterdir()) == [path]
        done: list[float] = []
        interleave(path, {CORE_PID: TRACK}, done.append)
        assert done == sorted(done) and done[-1] == 1.0

    def test_a_stop_while_the_program_maps_are_read_leaves_the_clip(self, tmp_path: Path) -> None:
        """The second part of the folding, which reads the clip again for its tables."""
        packets = [*table_packets(PMT), *packets_of(TRACK, truehd_pes(sound(300, 1)), 0)]
        path = clip(tmp_path, packets)
        before = path.read_bytes()

        def cancelled(fraction: float) -> None:
            if fraction > 0.8:  # the packets are written: the tables are being read
                raise KeyboardInterrupt

        with pytest.raises(KeyboardInterrupt):
            interleave(path, {CORE_PID: TRACK}, cancelled)
        assert path.read_bytes() == before and list(tmp_path.iterdir()) == [path]

    def test_a_program_map_that_is_damaged_is_refused_and_left_as_it_is(
        self, tmp_path: Path
    ) -> None:
        (table,) = table_packets(PMT)
        damaged = bytearray(table)
        damaged[table.index(section(PMT)) + len(section(PMT)) - 1] ^= 0xFF  # its checksum
        path = tmp_path / "clip.m2ts"
        path.write_bytes(bytes(damaged) + b"".join(packets_of(TRACK, truehd_pes(sound(3, 1)), 0)))
        before = path.read_bytes()
        with pytest.raises(TrueHdError, match="checksum"):
            interleave(path, {CORE_PID: TRACK})
        assert path.read_bytes() == before and list(tmp_path.iterdir()) == [path]

    @pytest.mark.parametrize(
        ("packets", "message"),
        [
            ([video_packet()[:-1]], "192-byte"),
            # a PES of TrueHD that the clip does not finish
            (packets_of(TRACK, truehd_pes(sound(400, 1)), 0)[:1], "cut short"),
            # a TrueHD that already has an extension: not what ffmpeg writes
            (packets_of(TRACK, core_pes(sound(40, 1)), 0), "not as ffmpeg writes it"),
            # a core that is not the AC-3 of a Blu-ray
            (packets_of(CORE_PID, truehd_pes(sound(40, 1)), 0), "not that of an AC-3"),
        ],
    )
    def test_a_clip_that_is_not_as_ffmpeg_writes_it_is_refused_and_left_as_it_is(
        self, tmp_path: Path, packets: list[bytes], message: str
    ) -> None:
        path = tmp_path / "clip.m2ts"
        path.write_bytes(b"".join(table_packets(PMT) + packets))
        before = path.read_bytes()
        with pytest.raises(TrueHdError, match=message):
            interleave(path, {CORE_PID: TRACK})
        assert path.read_bytes() == before and list(tmp_path.iterdir()) == [path]


class TestWhatBdmvkitIsTaught:
    def test_within_the_context_it_takes_a_truehd_track(self) -> None:
        playlist = pytest.importorskip("bdmvkit.playlist")
        original = formats.rate_code
        assert "truehd" not in formats.CODECS
        with truehd_tracks():
            assert formats.CODECS["truehd"] == CODING_TRUEHD == 0x83
            assert [formats.rate_code(CODING_TRUEHD, rate) for rate in (48_000, 96_000)] == [1, 14]
            assert playlist.rate_code(CODING_TRUEHD, 192_000) == 12
            assert formats.rate_code(formats.CODECS["lpcm"], 96_000) == 4  # the others stay
            with pytest.raises(errors.BdmvError, match="44100"):
                formats.rate_code(CODING_TRUEHD, 44_100)
            with truehd_tracks():  # two discs written at once
                pass
            assert "truehd" in formats.CODECS
        assert "truehd" not in formats.CODECS
        assert formats.rate_code is original and playlist.rate_code is original


def test_the_video_packet_of_the_tests_is_one_packet() -> None:
    assert len(video_packet()) == 192 == len(source_packet(VIDEO_PID, b"x", start=True))
