"""What ffmpeg does with a too-long PGS segment — and why ``bdmv/pgs.py`` splits below 0xFFEF.

ffmpeg puts each segment of a ``.sup`` in its own PES packet. If the segment does not fit in the
16 bits of the PES length, ffmpeg writes a length of 0 ("unbounded"), which the MPEG-2 standard
reserves for video: that is how a player lost a subtitle, then the following ones (C9).
The first test pins down this behavior of ffmpeg (and the vigilance of the judge); the second
checks that a track written by BDStyler, even with an object of more than 200 KiB, produces
none. The third checks that ffmpeg carries the PTS and DTS of the decoder model into the PES
as they are. The last ones are about a PGS track that comes from a Matroska video: copied straight
from it, a whole display set lands in each PES packet, without a DTS — what a Panasonic DP-UB150
did not show (C11) —; extracted then written again by ``rewrite_pgs``, as the writing of the disc
does, it reaches the clip exactly as a track drawn by BDStyler.
"""

from __future__ import annotations

import shutil
import struct
import subprocess
from pathlib import Path

import pytest

from bdstyler.bdmv.pes_check import unbounded_pes
from bdstyler.bdmv.pgs import Display, rewrite_pgs, write_pgs
from bdstyler.encoders.ffmpeg import pgs_extraction_command
from bdstyler.encoders.ffprobe import sounds_of_unknown_rate
from bdstyler.subtitles import Picture

FFMPEG = shutil.which("ffmpeg")
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not FFMPEG, reason="ffmpeg required")]


def segment(kind: int, seconds: float, payload: bytes) -> bytes:
    return b"PG" + struct.pack(">IIBH", round(seconds * 90_000), 0, kind, len(payload)) + payload


def mux(tmp_path: Path, sup: Path, name: str = "clip.m2ts") -> Path:
    """The muxing of ``bdmv/bdmvkit_writer.py`` reduced to the essentials: image, copied track."""
    assert FFMPEG is not None
    out = tmp_path / name
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=black:size=1920x1080:rate=24000/1001:duration=3",
            "-i", str(sup), "-map", "0:v", "-map", "1:s",
            "-c:v", "libx264", "-preset", "ultrafast", "-c:s", "copy",
            "-f", "mpegts", "-mpegts_m2ts_mode", "1", str(out),
        ],
        capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    return out


def test_ffmpeg_leaves_a_too_long_segment_unbounded(tmp_path: Path) -> None:
    sup = tmp_path / "trop-long.sup"
    oversized = struct.pack(">HBB", 0, 0, 0x80) + b"\x55" * (0xFFFF - 4)  # payload 0xFFFF
    sup.write_bytes(segment(0x16, 0.0, b"\x00" * 11) + segment(0x15, 1.0, oversized))
    (found,) = unbounded_pes(mux(tmp_path, sup))
    assert found.stream_id == 0xBD and found.size == 3 + 5 + 3 + 0xFFFF  # header, PTS, segment


def pes_timestamps(clip: Path) -> list[tuple[int, int, int | None]]:
    """(segment type, PTS, DTS or ``None``) of each PES of the PG stream ("private stream 1")."""

    def stamp(field: bytes) -> int:
        return (
            (field[0] >> 1 & 7) << 30 | field[1] << 22 | (field[2] >> 1) << 15
            | field[3] << 7 | field[4] >> 1
        )  # fmt: skip

    data, found = clip.read_bytes(), []
    for offset in range(0, len(data), 192):
        packet = data[offset + 4 : offset + 192]
        if not packet[1] & 0x40:  # no start of PES
            continue
        start = 4 + (1 + packet[4] if packet[3] & 0x20 else 0)
        pes = packet[start:]
        if pes[:4] != bytes([0, 0, 1, 0xBD]):
            continue
        flags, length = pes[7], pes[8]
        dts = stamp(pes[14:19]) if flags & 0x40 else None
        found.append((pes[9 + length], stamp(pes[9:14]), dts))
    return found


def test_ffmpeg_keeps_the_decoder_timestamps(tmp_path: Path) -> None:
    """Up to the same offsets (ffmpeg shifts the whole stream by a constant): DTS of the segments
    that have one distinct from their PTS, and no DTS added or moved — those of the ``.sup``
    already increase strictly. Object 1691 × 188: decoding started 6727 ticks before display.
    """
    sup = tmp_path / "piste.sup"
    white = bytes([255]) * (1691 * 188 * 4)
    write_pgs(sup, [Display(1.0, 2.0, Picture(white, 1691, 188, 114, 850))])
    found = pes_timestamps(mux(tmp_path, sup))
    origin = found[0][1]  # opening, at 0 s in the .sup

    def moved(value: int | None) -> int | None:
        return None if value is None else value - origin

    start, transfer, decode = 90_000 - 6727, 895, 1789
    assert [(kind, moved(pts), moved(dts)) for kind, pts, dts in found] == [
        (0x16, 0, None), (0x17, 1, None), (0x80, 2, None),  # opening: PTS = DTS
        (0x16, 90_000, start),  # PCS: display at 1 s
        (0x17, 90_000 - transfer, start + 1),  # WDS
        (0x14, start + 2, None),  # PDS
        (0x15, start + decode, start + 3),  # ODS
        (0x80, start + decode, None),  # end
        (0x16, 180_000, 180_000 - transfer - 90),  # clearing at 2 s
        (0x17, 180_000 - transfer, 180_000 - transfer - 89),
        (0x80, 180_000 - 90, None),
    ]  # fmt: skip


def test_a_track_written_by_bdstyler_stays_bounded(tmp_path: Path) -> None:
    noisy = bytes([255, 255, 255, 255, 0, 0, 0, 255]) * (1800 * 120 // 2)  # ≈ 216 KiB coded
    sup = tmp_path / "piste.sup"
    write_pgs(sup, [Display(1.0, 2.0, Picture(noisy, 1800, 120, 60, 900))])
    assert unbounded_pes(mux(tmp_path, sup)) == []


def matroska(tmp_path: Path, sup: Path) -> Path:
    """A video that carries the track ``sup``, the way a copy of a Blu-ray does."""
    assert FFMPEG is not None
    out = tmp_path / "film.mkv"
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=black:size=320x180:rate=24000/1001:duration=3",
            "-i", str(sup), "-map", "0:v", "-map", "1:s",
            "-c:v", "libx264", "-preset", "ultrafast", "-c:s", "copy", str(out),
        ],
        capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    return out


def two_screens(tmp_path: Path) -> Path:
    """A small screen, then one whose object is too long for one bounded packet (≈ 216 KiB)."""
    sup = tmp_path / "piste.sup"
    white = bytes([255]) * (400 * 60 * 4)
    noisy = bytes([255, 255, 255, 255, 0, 0, 0, 255]) * (1800 * 120 // 2)
    write_pgs(
        sup,
        [
            Display(1.0, 1.5, Picture(white, 400, 60, 100, 900)),
            Display(2.0, 2.5, Picture(noisy, 1800, 120, 60, 900)),
        ],
    )
    return sup


def test_a_track_copied_straight_from_matroska_is_a_display_set_per_packet_without_dts(
    tmp_path: Path,
) -> None:
    """What BDStyler did up to 1.1.0 (``-map 0:<stream> -c:s copy``): pinned here as the reason
    why it no longer does.
    """
    film = matroska(tmp_path, two_screens(tmp_path))
    found = pes_timestamps(mux(tmp_path, film))
    assert [kind for kind, _, _ in found] == [0x16] * 5  # five sets, five packets
    assert all(dts is None for _, _, dts in found)
    assert len(unbounded_pes(tmp_path / "clip.m2ts")) == 1  # the set of the large object


def composition_times(sup: Path) -> list[float]:
    """The times, in seconds, of the compositions of a ``.sup``."""
    data, offset, found = sup.read_bytes(), 0, []
    while offset + 13 <= len(data):
        pts, _, kind, size = struct.unpack_from(">IIBH", data, offset + 2)
        if kind == 0x16:
            found.append(pts / 90_000)
        offset += 13 + size
    return found


def test_the_subtitles_of_a_transport_stream_keep_their_times(tmp_path: Path) -> None:
    """A .ts or .m2ts whose first subtitle comes in its first seconds, where ffmpeg's probing of
    the file finds it: extracted alone, ffmpeg counted the times from that subtitle and every one
    of them was shown early by 3 s here.
    """
    assert FFMPEG is not None
    sup = tmp_path / "piste.sup"
    # two compositions of nothing, at 0 and 2 s of the file, muxed 3 s after the start
    empty = struct.pack(">HHBHBBBB", 320, 180, 0x10, 0, 0x80, 0, 0, 0)
    sup.write_bytes(
        b"".join(segment(0x16, at, empty) + segment(0x80, at, b"") for at in (0.0, 2.0))
    )
    stream = tmp_path / "film.ts"
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=black:size=320x180:rate=25:duration=8",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=8",
            "-itsoffset", "3", "-i", str(sup), "-map", "0:v", "-map", "1:a", "-map", "2:s",
            "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "ac3", "-c:s", "copy",
            "-f", "mpegts", "-mpegts_m2ts_mode", "1", str(stream),
        ],
        capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    extracted = tmp_path / "source.sup"
    subprocess.run(
        pgs_extraction_command(FFMPEG, stream, {2: extracted}, (0, 1)),
        capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    assert composition_times(extracted) == pytest.approx([3.0, 5.0], abs=0.1)


def test_a_sound_that_starts_late_has_no_rate_and_is_decoded_for_the_subtitles(
    tmp_path: Path,
) -> None:
    """A sound of a transport stream that starts after what ffmpeg reads to analyze the file has
    no sample rate that ffmpeg finds: it cannot be copied, even to nothing. It is then decoded,
    and the subtitles keep their times."""
    assert FFMPEG is not None
    sup = tmp_path / "piste.sup"
    empty = struct.pack(">HHBHBBBB", 320, 180, 0x10, 0, 0x80, 0, 0, 0)
    sup.write_bytes(
        b"".join(segment(0x16, at, empty) + segment(0x80, at, b"") for at in (0.0, 2.0))
    )
    stream = tmp_path / "film.ts"
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=black:size=320x180:rate=25:duration=30",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=30",
            "-itsoffset", "20", "-f", "lavfi", "-i", "sine=frequency=880:duration=5",
            "-itsoffset", "3", "-i", str(sup),
            "-map", "0:v", "-map", "1:a", "-map", "2:a", "-map", "3:s",
            "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "ac3", "-c:s", "copy",
            "-f", "mpegts", "-mpegts_m2ts_mode", "1", str(stream),
        ],
        capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    assert sounds_of_unknown_rate(stream) == {2}
    extracted = tmp_path / "source.sup"
    subprocess.run(
        pgs_extraction_command(FFMPEG, stream, {3: extracted}, (0, 1), (2,)),
        capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    assert composition_times(extracted) == pytest.approx([3.0, 5.0], abs=0.1)


def test_a_late_sound_counts_from_the_start_of_the_file_as_in_the_clip(tmp_path: Path) -> None:
    """A sound that starts late and is left out of the extraction would move the subtitles
    when a sound that starts before the picture is not in the clip: ffmpeg counts the clip from
    the start of the file, which is that of the late sound for it."""
    assert FFMPEG is not None
    sup = tmp_path / "piste.sup"
    empty = struct.pack(">HHBHBBBB", 320, 180, 0x10, 0, 0x80, 0, 0, 0)
    sup.write_bytes(
        b"".join(segment(0x16, at, empty) + segment(0x80, at, b"") for at in (0.0, 2.0))
    )
    stream = tmp_path / "film.ts"
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-v", "error", "-y",
            "-itsoffset", "1", "-f", "lavfi", "-i", "color=black:size=320x180:rate=25:duration=29",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=30",
            "-itsoffset", "1", "-f", "lavfi", "-i", "sine=frequency=660:duration=29",
            "-itsoffset", "20", "-f", "lavfi", "-i", "sine=frequency=880:duration=5",
            "-itsoffset", "3", "-i", str(sup),
            "-map", "0:v", "-map", "1:a", "-map", "2:a", "-map", "3:a", "-map", "4:s",
            "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "ac3", "-c:s", "copy",
            "-f", "mpegts", "-mpegts_m2ts_mode", "1", str(stream),
        ],
        capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    assert sounds_of_unknown_rate(stream) == {3}
    extracted = tmp_path / "source.sup"
    subprocess.run(
        pgs_extraction_command(FFMPEG, stream, {4: extracted}, (0, 2), (3,)),  # not sound 1
        capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    assert composition_times(extracted) == pytest.approx([3.0, 5.0], abs=0.1)


def test_a_track_extracted_and_written_again_reaches_the_clip_as_one_drawn_by_bdstyler(
    tmp_path: Path,
) -> None:
    assert FFMPEG is not None
    ours = two_screens(tmp_path)
    film = matroska(tmp_path, ours)
    extracted, written = tmp_path / "source.sup", tmp_path / "copie.sup"
    subprocess.run(
        pgs_extraction_command(FFMPEG, film, {1: extracted}),
        capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    assert extracted.read_bytes() != ours.read_bytes()  # Matroska kept neither DTS nor segments
    rewrite_pgs(extracted, written)
    assert written.read_bytes() == ours.read_bytes()
    clip = mux(tmp_path, written, "copie.m2ts")
    found = pes_timestamps(clip)
    assert found == pes_timestamps(mux(tmp_path, ours))
    assert len(found) == 22 and unbounded_pes(clip) == []  # one segment per packet, all bounded
    assert sum(dts is not None for _, _, dts in found) == 13
