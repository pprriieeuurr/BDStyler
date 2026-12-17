"""The forced flag of the objects of a PGS stream (since 1.5.0, EXPERIMENTAL).

A track that is marked as forced is written with the "forced" flag (0x40, the same byte that says
whether an object is cropped) on the object of every composition that shows something; a track that
is not, and every track that was written before the flag existed, has not one byte more. The flag
is read back by ``pgs_flags_support`` (a reader of the compositions that shares nothing with the
writer), by ``bdmvkit.pgs.decode`` (which must go on reading what is written) and by ffmpeg's
decoder, whose option ``forced_subs_only`` is the judge that shows only what is flagged.
"""

from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path

import pytest

from bdstyler.bdmv import pgs
from bdstyler.bdmv.pgs import Display, rewrite_pgs, write_pgs
from bdstyler.bdmv.pgs_bitmap import BitmapDisplay, quantize_bitmap, write_bitmap_pgs
from bdstyler.subtitles import Picture

from .pgs_flags_support import CROPPED, FORCED, Composition, CompositionObject, compositions
from .test_pgs import ODS, PCS, as_matroska_keeps_it, block, stamped

kit = pytest.importorskip("bdmvkit.pgs")

SIZE = (1920, 1080)
DISPLAYS = (
    Display(1.0, 2.0, block(400, 60)),
    Display(2.5, 2.9, block(1691, 188, x=114, y=850)),
    Display(6.0, 7.5, block(300, 40, x=300, y=700)),
)
#: sha256 of what ``write_pgs`` and ``write_bitmap_pgs`` made of DISPLAYS before the flag existed
#: (recorded on the commit that precedes it): the streams of a track that is not forced.
PLAIN = "4f42434f2c738ca18bb42ad85569f3580416aa26ce1fb0c9254cdaefa14bc6fe"
PLAIN_BITMAP = "e05b6d596b1adc65289e4140bed1f61b71267e6c5c22d443106c673532d3a50f"


def written(path: Path, *, forced: bool | None = None, displays: tuple[Display, ...] = DISPLAYS):
    """The bytes of the stream of ``displays``; ``forced`` None leaves the argument out."""
    if forced is None:
        write_pgs(path, displays)
    else:
        write_pgs(path, displays, forced=forced)
    return path.read_bytes()


def bitmap_stream(path: Path, *, forced: bool | None = None) -> bytes:
    shots = []
    for display in DISPLAYS:
        obj = quantize_bitmap(display.picture)
        assert obj is not None
        shots.append(BitmapDisplay(display.start, display.end, obj))
    if forced is None:
        write_bitmap_pgs(path, shots)
    else:
        write_bitmap_pgs(path, shots, forced=forced)
    return path.read_bytes()


def shown(data: bytes) -> list[Composition]:
    """The compositions that show an object (the others clear the screen or open the stream)."""
    return [each for each in compositions(data) if each.objects]


class TestTheReader:
    """The reader that judges the writer is checked on a composition made by hand."""

    def test_it_reads_the_flags_the_identifier_the_window_and_the_place(self) -> None:
        payload = bytes.fromhex("0780 0438 10 0007 80 00 00 02")  # 1920 x 1080, number 7, 2 objects
        payload += bytes.fromhex("0001 00 40 0064 0384") + bytes.fromhex("0002 01 C0 0010 0020")
        data = b"PG" + (900).to_bytes(4, "big") + (800).to_bytes(4, "big") + bytes([PCS])
        data += len(payload).to_bytes(2, "big") + payload
        assert compositions(data) == [
            Composition(
                pts=900,
                dts=800,
                state=0x80,
                number=7,
                objects=(
                    CompositionObject(1, 0, FORCED, 100, 900),
                    CompositionObject(2, 1, FORCED | CROPPED, 16, 32),
                ),
            )
        ]

    def test_it_skips_the_other_segments(self, tmp_path: Path) -> None:
        data = written(tmp_path / "a.sup")
        assert len(compositions(data)) == len([1 for kind, *_ in stamped(data) if kind == PCS])


class TestWritePgs:
    def test_every_object_of_a_forced_stream_carries_the_flag(self, tmp_path: Path) -> None:
        data = written(tmp_path / "a.sup", forced=True)
        found = shown(data)
        assert len(found) == len(DISPLAYS)
        assert [obj.flags for each in found for obj in each.objects] == [FORCED] * len(DISPLAYS)
        assert all(len(each.objects) == 1 for each in found)  # one object per screen, as always

    def test_the_opening_and_the_clearings_have_no_object_to_flag(self, tmp_path: Path) -> None:
        data = written(tmp_path / "a.sup", forced=True)
        empty = [each for each in compositions(data) if not each.objects]
        # the opening, then a clearing after each screen that is not replaced at once
        assert len(empty) == 1 + 3
        assert [each.pts for each in empty] == [0, 180_000, 261_000, 675_000]

    def test_a_stream_that_is_not_forced_has_no_flag_at_all(self, tmp_path: Path) -> None:
        for forced in (False, None):
            data = written(tmp_path / "a.sup", forced=forced)
            assert [obj.flags for each in shown(data) for obj in each.objects] == [0] * 3

    def test_the_bytes_of_a_stream_that_is_not_forced_are_those_of_every_earlier_disc(
        self, tmp_path: Path
    ) -> None:
        for forced in (False, None):
            data = written(tmp_path / "a.sup", forced=forced)
            assert hashlib.sha256(data).hexdigest() == PLAIN

    def test_the_flag_is_the_only_difference(self, tmp_path: Path) -> None:
        plain = written(tmp_path / "plain.sup", forced=False)
        forced = written(tmp_path / "forced.sup", forced=True)
        assert len(plain) == len(forced)
        differences = [k for k, (a, b) in enumerate(zip(plain, forced, strict=True)) if a != b]
        assert len(differences) == len(DISPLAYS)  # one byte per screen
        assert {(plain[k], forced[k]) for k in differences} == {(0x00, FORCED)}

    def test_each_difference_is_the_flag_byte_of_an_object_of_a_composition(
        self, tmp_path: Path
    ) -> None:
        """Not a byte of a palette, a window, an image or a timestamp: the flags byte, the fourth
        of the object, in a segment of type 0x16."""
        plain = written(tmp_path / "plain.sup", forced=False)
        forced = written(tmp_path / "forced.sup", forced=True)
        position, flagged = 0, []
        while position < len(forced):
            kind = forced[position + 10]
            length = int.from_bytes(forced[position + 11 : position + 13], "big")
            if kind == PCS and forced[position + 13 + 10]:
                flagged.append(position + 13 + 11 + 3)  # the first object, its fourth byte
            position += 13 + length
        assert [k for k, (a, b) in enumerate(zip(plain, forced, strict=True)) if a != b] == flagged

    def test_the_images_the_times_and_the_palette_are_not_touched(self, tmp_path: Path) -> None:
        plain = written(tmp_path / "plain.sup", forced=False)
        forced = written(tmp_path / "forced.sup", forced=True)
        assert [(k, p, d) for k, p, d, _ in stamped(plain)] == [
            (k, p, d) for k, p, d, _ in stamped(forced)
        ]
        for (kind, _, _, before), (_, _, _, after) in zip(
            stamped(plain), stamped(forced), strict=True
        ):
            if kind != PCS:
                assert before == after

    def test_an_object_in_several_segments_keeps_the_flags_of_its_sequence(
        self, tmp_path: Path
    ) -> None:
        """0x80 and 0x40 of an image segment say first and last of its sequence: another thing."""
        picture = Picture((bytes([255] * 4) + bytes([0, 0, 0, 255])) * 108_000, 1800, 120, 60, 900)
        data = written(tmp_path / "a.sup", forced=True, displays=(Display(1.0, 2.0, picture),))
        images = [payload for kind, _, _, payload in stamped(data) if kind == ODS]
        assert [payload[3] for payload in images] == [0x80, 0x00, 0x00, 0x40]
        assert [obj.flags for each in shown(data) for obj in each.objects] == [FORCED]

    def test_screens_that_replace_each_other_without_a_clearing_are_all_flagged(
        self, tmp_path: Path
    ) -> None:
        close = (
            Display(1.0, 2.0, block(40, 20)),
            Display(2.1, 3.0, block(40, 20)),
            Display(3.1, 4.0, block(40, 20)),
        )
        data = written(tmp_path / "a.sup", forced=True, displays=close)
        assert [obj.flags for each in shown(data) for obj in each.objects] == [FORCED] * 3
        assert len([each for each in compositions(data) if not each.objects]) == 2  # open, close

    def test_the_other_decoders_go_on_reading_a_forced_stream(self, tmp_path: Path) -> None:
        """``bdmvkit.pgs.decode`` unpacks the object without keeping its flags: same screens."""
        plain = kit.decode(written(tmp_path / "plain.sup", forced=False))
        forced = kit.decode(written(tmp_path / "forced.sup", forced=True))
        assert forced == plain
        assert [pts for pts, _, _ in forced] == [
            0,
            90_000,
            180_000,
            225_000,
            261_000,
            540_000,
            675_000,
        ]
        assert forced[1][1][0][:4] == (100, 900, 400, 60)

    def test_the_flag_does_not_change_what_the_stats_say(self, tmp_path: Path) -> None:
        plain = write_pgs(tmp_path / "plain.sup", DISPLAYS)
        forced = write_pgs(tmp_path / "forced.sup", DISPLAYS, forced=True)
        assert plain == forced

    def test_a_forced_stream_with_nothing_to_show_has_nothing_to_flag(self, tmp_path: Path) -> None:
        data = written(tmp_path / "a.sup", forced=True, displays=())
        assert [each.objects for each in compositions(data)] == [()]  # the opening alone

    def test_a_composition_made_by_the_module_is_flagged_only_when_asked(self) -> None:
        for forced, flags in ((True, FORCED), (False, 0)):
            payload = pgs._composition(SIZE, 5, 0x80, (7, 9), forced)
            assert payload[-8:] == b"\x00\x00\x00" + bytes([flags]) + b"\x00\x07\x00\x09"
        assert pgs._composition(SIZE, 5, 0x00, None, True)[-1] == 0  # a clearing: no object


class TestWriteBitmapPgs:
    """The pictures that have their own colors (a DVD, a DVB recording) are written with the same
    segments: their objects are flagged the same way."""

    def test_every_object_of_a_forced_stream_carries_the_flag(self, tmp_path: Path) -> None:
        data = bitmap_stream(tmp_path / "a.sup", forced=True)
        assert [obj.flags for each in shown(data) for obj in each.objects] == [FORCED] * 3

    def test_a_stream_that_is_not_forced_is_what_it_always_was(self, tmp_path: Path) -> None:
        for forced in (False, None):
            data = bitmap_stream(tmp_path / "a.sup", forced=forced)
            assert hashlib.sha256(data).hexdigest() == PLAIN_BITMAP
            assert [obj.flags for each in shown(data) for obj in each.objects] == [0] * 3

    def test_the_flag_is_the_only_difference(self, tmp_path: Path) -> None:
        plain = bitmap_stream(tmp_path / "plain.sup", forced=False)
        forced = bitmap_stream(tmp_path / "forced.sup", forced=True)
        differences = [k for k, (a, b) in enumerate(zip(plain, forced, strict=True)) if a != b]
        assert len(plain) == len(forced) and len(differences) == 3
        assert {(plain[k], forced[k]) for k in differences} == {(0x00, FORCED)}

    def test_the_clearings_have_no_flag(self, tmp_path: Path) -> None:
        data = bitmap_stream(tmp_path / "a.sup", forced=True)
        assert all(each.objects == () for each in compositions(data) if each.state == 0x00)
        assert [len(each.objects) for each in compositions(data)] == [0, 1, 0, 1, 0, 1, 0]


class TestACopiedTrackKeepsItsOwnFlags:
    """``rewrite_pgs`` gives the segments of a track copied from a video the timestamps of the
    decoder model and nothing else: the flags that its objects have stay as they are."""

    @pytest.mark.parametrize("forced", [True, False])
    def test_what_the_track_says_stays(self, tmp_path: Path, forced: bool) -> None:
        source = tmp_path / "source.sup"
        source.write_bytes(as_matroska_keeps_it(written(tmp_path / "a.sup", forced=forced)))
        out = tmp_path / "copied.sup"
        rewrite_pgs(source, out, SIZE)
        flags = [obj.flags for each in shown(out.read_bytes()) for obj in each.objects]
        assert flags == [FORCED if forced else 0] * 3

    def test_a_shifted_copy_keeps_them_too(self, tmp_path: Path) -> None:
        source = tmp_path / "source.sup"
        source.write_bytes(as_matroska_keeps_it(written(tmp_path / "a.sup", forced=True)))
        out = tmp_path / "copied.sup"
        rewrite_pgs(source, out, SIZE, offset_ms=1500)
        flags = [obj.flags for each in shown(out.read_bytes()) for obj in each.objects]
        assert flags == [FORCED] * 3

    def test_a_cropped_object_keeps_its_cropping(self, tmp_path: Path) -> None:
        """A copied track may have other flags than ours (0x80: cropped): bytes as they are."""
        data = bytearray(written(tmp_path / "a.sup", forced=False))
        position = 0
        while position < len(data):
            kind = data[position + 10]
            length = int.from_bytes(data[position + 11 : position + 13], "big")
            if kind == PCS and data[position + 13 + 10]:
                data[position + 13 + 11 + 3] = CROPPED | FORCED
            position += 13 + length
        source = tmp_path / "source.sup"
        source.write_bytes(as_matroska_keeps_it(bytes(data)))
        out = tmp_path / "copied.sup"
        rewrite_pgs(source, out, SIZE)
        flags = [obj.flags for each in shown(out.read_bytes()) for obj in each.objects]
        assert flags == [CROPPED | FORCED] * 3


@pytest.mark.usefixtures("real_ffmpeg")
class TestFfmpegsDecoderReadsTheFlag:
    """ffmpeg's decoder shares nothing with ours and has the option ``forced_subs_only``: with it,
    only the objects that are flagged are shown."""

    def pictures(self, path: Path, *, only_forced: bool) -> list[float]:
        """The instants at which what the decoder shows changes to a picture that is not blank."""
        command = ["ffmpeg", "-hide_banner", "-nostdin", "-v", "info", "-copyts"]
        if only_forced:
            command += ["-forced_subs_only", "1"]
        command += [
            "-i", str(path), "-filter_complex", "[0:s:0]format=rgba,showinfo[s]", "-map", "[s]",
            "-fps_mode", "passthrough", "-f", "null", "-",
        ]  # fmt: skip
        done = subprocess.run(command, capture_output=True, text=True, timeout=120, check=True)
        found = re.findall(r"pts_time:(\S+) .*?checksum:([0-9A-F]{8})", done.stderr)
        changes, previous = [], "00000000"
        for time, checksum in found:
            if checksum not in (previous, "00000000"):
                changes.append(float(time))
            previous = checksum
        return changes

    def test_a_forced_stream_is_shown_by_a_decoder_that_wants_forced_subtitles_only(
        self, tmp_path: Path
    ) -> None:
        path = tmp_path / "forced.sup"
        path.write_bytes(written(tmp_path / "a.sup", forced=True))
        wanted = [each.start for each in DISPLAYS]
        assert self.pictures(path, only_forced=True) == pytest.approx(wanted, abs=0.001)
        assert self.pictures(path, only_forced=False) == pytest.approx(wanted, abs=0.001)

    def test_a_stream_that_is_not_forced_is_not(self, tmp_path: Path) -> None:
        path = tmp_path / "plain.sup"
        path.write_bytes(written(tmp_path / "a.sup", forced=False))
        assert self.pictures(path, only_forced=True) == []
        wanted = [each.start for each in DISPLAYS]
        assert self.pictures(path, only_forced=False) == pytest.approx(wanted, abs=0.001)

    def test_the_stream_of_a_converted_picture_track_is_read_the_same_way(
        self, tmp_path: Path
    ) -> None:
        for forced in (True, False):
            path = tmp_path / f"bitmap-{forced}.sup"
            path.write_bytes(bitmap_stream(tmp_path / "b.sup", forced=forced))
            times = self.pictures(path, only_forced=True)
            assert times == (
                pytest.approx([each.start for each in DISPLAYS], abs=0.001) if forced else []
            )
