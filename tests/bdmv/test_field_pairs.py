"""The two fields of a frame put back in one PES packet in a copied video (``bdmv/field_pairs.py``,
issue 41), and the field pictures that the examination of a copy reads (``bdmv/video_copy.py``)."""

from __future__ import annotations

import dataclasses
from collections.abc import Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.field_pairs import field_pairs_problem, join_field_pairs
from bdstyler.bdmv.pes_check import pes_stamps
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.bdmv.video_copy import VideoCopyError, scan_video
from bdstyler.models import FPS_25, FPS_29_97
from bdstyler.tasks import BackendError

from .open_gop_support import forced, with_chapters, write
from .writer_support import FRAME, Prepared

#: ``bdmv/bounded_graphics.py`` imports it while a disc is written, and the simulated kit of the
#: writer's tests has none: imported here, the real one is there whatever tests ran before.
pytest.importorskip("bdmvkit.pgs")

PID = 0x1011
START = 126_000
_KINDS = {"P": 0, "B": 1, "I": 2}


def picture(
    avc: SimpleNamespace,
    kind: str = "P",
    *,
    frame_num: int = 0,
    bottom: bool | None = False,
    idr: bool = False,
    sps: bytes | None = None,
    aud: bool = True,
    recovery: bool = False,
    bits: int = 9,
    sets: tuple[bytes, ...] = (),
) -> bytes:
    """A picture with its delimiter (and the parameter sets if ``sps``): a field, or a whole frame
    (``bottom`` None) of a stream whose SPS allows field pictures and codes ``frame_num`` on
    ``bits`` bits; ``sets``: further parameter sets ahead of its slice."""
    head = avc.BitWriter().ue(0).ue(_KINDS[kind] + 5).ue(0)
    head.u(bits, frame_num).flag(bottom is not None)
    if bottom is not None:
        head.flag(bottom)
    head.ue(0)
    units = [avc.nal(9, avc.BitWriter().u(3, 7).rbsp(), ref_idc=0)] if aud else []
    if sps is not None:
        units += [sps, avc.pps()]
    units += sets
    if recovery:
        units.append(avc.sei(avc.recovery_point))
    units.append(avc.nal(5 if idr else 1, head.rbsp() + bytes(range(1, 120)), ref_idc=2))
    return avc.annex_b(*units)


def interlaced(avc: SimpleNamespace) -> bytes:
    """An SPS of 1920×1080 that allows field pictures."""
    return avc.Sps(frame_mbs_only=False, height_map_units=34, crop=(0, 0, 0, 2)).nal()


def field_frames(
    avc: SimpleNamespace, count: int, *, ticks: float = 3600, every: int = 24, start: int = START
) -> list[tuple[bytes, int, bool]]:
    """``count`` frames as ffmpeg copies them: a PES packet for each field, half a frame apart;
    an IDR frame (its top field an IDR picture) every ``every`` frames."""
    units = []
    for number in range(count):
        key = number % every == 0
        frame_num = number % every
        time = start + round(number * ticks)
        top = picture(
            avc,
            "I" if key else "P",
            frame_num=frame_num,
            idr=key,
            sps=interlaced(avc) if key else None,
        )
        bottom = picture(avc, "P", frame_num=frame_num, bottom=True)
        units += [(top, time, key), (bottom, time + round(ticks / 2), False)]
    return units


def streams(data: bytes) -> list[bytes]:
    """The stream that each PES packet of the video of a clip carries."""
    found: list[bytearray] = []
    for base in range(0, len(data), 192):
        packet = data[base : base + 192]
        if ((packet[5] & 0x1F) << 8 | packet[6]) != PID:
            continue
        start = 8 + (1 + packet[8] if packet[7] & 0x20 else 0)
        if packet[5] & 0x40:
            found.append(bytearray(packet[start + 9 + packet[start + 8] :]))
        else:
            found[-1] += packet[start:]
    return [bytes(stream) for stream in found]


def counters(data: bytes) -> list[int]:
    return [data[base + 7] & 0x0F for base in range(0, len(data), 192)]


class TestJoinFieldPairs:
    def test_the_second_field_goes_on_in_the_packet_of_the_first(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        units = field_frames(avc, 6, every=3)
        clip = avc.clip(tmp_path / "clip.m2ts", units, audio_every=5)
        before = clip.read_bytes()

        assert join_field_pairs(clip, FPS_25) == 6

        after = clip.read_bytes()
        assert len(after) == len(before) and counters(after) == counters(before)
        assert all(after[base + 4] == 0x47 for base in range(0, len(after), 192))
        times = [stamp.pts for stamp in pes_stamps(clip, PID)]
        assert times == [START + 3600 * n for n in range(6)]
        pairs = [
            top + bottom
            for (top, _, _), (bottom, _, _) in zip(units[::2], units[1::2], strict=True)
        ]
        assert streams(after) == pairs
        scan = scan_video(clip)
        assert (scan.pictures, scan.field_pictures, scan.odd_packets) == (6, 12, 0)
        assert scan.starts_with_idr and len(scan.idr_entries) == 2

    def test_the_examination_says_of_the_fields_what_it_says_of_them_once_joined(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """The copy is examined before the join: a field must not count as a picture, or the run
        of B pictures is doubled and the last key picture is half a frame late."""
        units = []
        reference = 0  # the frame_num of the last reference picture, which a B picture follows
        for number in range(50):
            key = number % 25 == 0
            kind = "I" if key else "B" if number % 25 % 3 else "P"
            reference = 0 if key else reference + (kind == "P")
            frame_num = reference + (kind == "B")  # two B frames in a row share theirs
            sps = interlaced(avc) if key else None
            top = picture(avc, kind, frame_num=frame_num, idr=key, sps=sps)
            bottom = picture(avc, "P" if key else kind, frame_num=frame_num, bottom=True)
            time = START + 3600 * number
            units += [(top, time, key), (bottom, time + 1800, False)]
        clip = avc.clip(tmp_path / "clip.m2ts", units)
        before = scan_video(clip)
        assert (before.pictures, before.field_pictures, before.longest_b_run) == (50, 100, 2)
        assert before.longest_gop == 25 * 3600 == before.last_gop + 3600  # 1 s, no more

        assert join_field_pairs(clip, FPS_25) == 50

        assert scan_video(clip) == before

    def test_a_clip_of_whole_frames_is_left_as_it_is(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        sps = interlaced(avc)
        units = [
            (picture(avc, "I", bottom=None, idr=n == 0, sps=sps if n == 0 else None), t, n == 0)
            for n, t in enumerate(range(START, START + 8 * 3600, 3600))
        ]
        clip = avc.clip(tmp_path / "clip.m2ts", units)
        before = clip.read_bytes()
        assert join_field_pairs(clip, FPS_25) == 0
        assert clip.read_bytes() == before

    def test_two_fields_in_one_packet_are_one_picture(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """As ffmpeg copies a Matroska file that holds the pair in one block."""
        units = field_frames(avc, 4)
        pairs = [
            (top + bottom, time, key)
            for (top, time, key), (bottom, _, _) in zip(units[::2], units[1::2], strict=True)
        ]
        clip = avc.clip(tmp_path / "clip.m2ts", pairs)
        assert join_field_pairs(clip, FPS_25) == 0
        scan = scan_video(clip)
        assert (scan.pictures, scan.field_pictures, scan.odd_packets) == (4, 8, 0)
        assert scan.starts_with_idr and scan.first_pts == START

    @pytest.mark.parametrize(
        "second",
        [
            {"frame_num": 2, "bottom": True},  # of another frame
            {"frame_num": 1, "bottom": False},  # the same parity
            {"frame_num": 1, "bottom": None},  # a frame picture
            {"frame_num": 1, "bottom": True, "idr": True},  # an IDR picture starts a frame
        ],
    )
    def test_only_the_two_fields_of_a_frame_are_joined(
        self, avc: SimpleNamespace, tmp_path: Path, second: dict[str, Any]
    ) -> None:
        units = [
            (picture(avc, "I", idr=True, sps=interlaced(avc)), START, True),
            (picture(avc, bottom=True), START + 1800, False),
            (picture(avc, frame_num=1), START + 3600, False),
            (picture(avc, **second), START + 7200, False),
        ]
        clip = avc.clip(tmp_path / "clip.m2ts", units)
        assert join_field_pairs(clip, FPS_25) == 1

    @pytest.mark.parametrize(
        "times",
        [
            [0, 1, 7200, 10800],  # the steps of a Matroska file of field pairs with B fields
            [0, 1800, 3600, 5400],  # half a frame
            [3600, 0, 7200, 10800],  # backwards
        ],
    )
    def test_times_that_do_not_go_from_a_frame_to_a_later_one_are_refused(
        self, avc: SimpleNamespace, tmp_path: Path, times: Sequence[int]
    ) -> None:
        units = []
        for number, time in enumerate(times):
            top = picture(avc, "I", frame_num=number, idr=number == 0, sps=interlaced(avc))
            bottom = picture(avc, frame_num=number, bottom=True)
            units += [(top, START + time, number == 0), (bottom, START + time + 1, False)]
        clip = avc.clip(tmp_path / "clip.m2ts", units)
        before = clip.read_bytes()
        with pytest.raises(VideoCopyError, match="horodatages"):
            join_field_pairs(clip, FPS_25)
        assert clip.read_bytes() == before

    def test_the_refusal_says_where_the_times_stop_following_each_other(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        units = field_frames(avc, 32)
        units = [
            (unit, time + (1800 if number >= 60 else 0), rai)
            for number, (unit, time, rai) in enumerate(units)
        ]
        clip = avc.clip(tmp_path / "clip.m2ts", units)
        with pytest.raises(VideoCopyError, match=r"\(vers 00:00:01\.160\)"):
            join_field_pairs(clip, FPS_25)
        assert "00:00:01.160" in (field_pairs_problem(clip, FPS_25) or "")

    def test_asking_whether_the_fields_can_be_joined_leaves_the_clip_alone(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        clip = avc.clip(tmp_path / "clip.m2ts", field_frames(avc, 4))
        before = clip.read_bytes()
        assert field_pairs_problem(clip, FPS_25) is None
        assert clip.read_bytes() == before

    @pytest.mark.parametrize(("aud", "missing"), [(True, 0), (False, 4)])
    def test_the_second_field_of_a_pair_in_one_packet_needs_its_delimiter(
        self, avc: SimpleNamespace, tmp_path: Path, aud: bool, missing: int
    ) -> None:
        units = []
        for number in range(4):
            sps = interlaced(avc) if not number else None
            top = picture(avc, "I", frame_num=number, idr=not number, sps=sps)
            bottom = picture(avc, frame_num=number, bottom=True, aud=aud)
            units.append((top + bottom, START + 3600 * number, not number))
        scan = scan_video(avc.clip(tmp_path / "clip.m2ts", units))
        assert (scan.pictures, scan.missing_delimiters) == (4, missing)

    def test_times_rounded_to_the_millisecond_are_accepted(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """Those of a Matroska file: 33 and 34 ms for a frame of 33.37 ms."""
        units = field_frames(avc, 6, ticks=90_000 * 1001 / 30_000)
        units = [(unit, START + 90 * round((time - START) / 90), rai) for unit, time, rai in units]
        clip = avc.clip(tmp_path / "clip.m2ts", units)
        assert join_field_pairs(clip, FPS_29_97) == 6

    def test_a_said_length_counts_the_second_field_and_a_pcr_is_kept(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        units = field_frames(avc, 1)
        first, second = (avc.pes(unit, time) for unit, time, _ in units)
        first = first[:4] + (len(first) - 6).to_bytes(2, "big") + first[6:]
        pcr = bytes([0x10, 0x12, 0x34, 0x56, 0x78, 0x9A, 0xBC])  # flags, then the PCR
        room = 184 - 1 - len(pcr)
        data = avc.ts_packet(PID, first[:182], start=True, rai=True, counter=0)
        data += avc.ts_packet(PID, first[182:], start=False, rai=False, counter=1)
        assert len(second) < room  # the whole of it in one packet, with the PCR
        data += bytes(4) + bytes([0x47, 0x40 | PID >> 8, PID & 0xFF, 0x32])
        data += bytes([len(pcr) + room - len(second)]) + pcr + b"\xff" * (room - len(second))
        data += second
        assert len(data) == 3 * 192
        clip = tmp_path / "clip.m2ts"
        clip.write_bytes(data)

        assert join_field_pairs(clip, FPS_25) == 1

        after = clip.read_bytes()
        joined = after[2 * 192 :]
        assert not joined[5] & 0x40 and joined[9 : 9 + len(pcr)] == pcr
        payload = joined[8 + 1 + joined[8] :]
        assert payload == second[14:]
        start = 8 + 1 + after[8]  # the PES header of the first field
        length = int.from_bytes(after[start + 4 : start + 6], "big")
        assert length == len(first) - 6 + len(second) - 14
        assert streams(after) == [units[0][0] + units[1][0]]


class TestTheSpsInForce:
    """A source may change its SPS as it goes (two recordings one after the other): each picture
    is read with the SPS that holds there, not with the first one of the clip."""

    def test_whole_frames_are_not_taken_for_fields(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """The headers of two progressive frames read as the two fields of a frame under the SPS
        of the field pictures before them."""
        units = field_frames(avc, 4, every=4)
        time = START + 4 * 3600
        units += [
            (picture(avc, "I", idr=True, sps=avc.Sps().nal()), time, True),
            (picture(avc, frame_num=1), time + 3600, False),
            (picture(avc, frame_num=1, bottom=True), time + 7200, False),
        ]
        clip = avc.clip(tmp_path / "clip.m2ts", units)
        scan = scan_video(clip)
        assert (scan.pictures, scan.field_pictures, scan.sps_changes) == (7, 8, 1)

        assert join_field_pairs(clip, FPS_25) == 4

        times = [stamp.pts for stamp in pes_stamps(clip, PID)]
        assert times == [START + 3600 * number for number in range(7)]

    def test_fields_behind_frames_of_another_sps_are_joined(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """MBAFF frames whose ``frame_num`` has 4 bits, then field pictures where it has 9."""
        frames = avc.Sps(
            frame_mbs_only=False, height_map_units=34, crop=(0, 0, 0, 2), log2_max_frame_num=4
        ).nal()
        units = [
            (picture(avc, "I", bottom=None, idr=True, sps=frames, bits=4), START, True),
            (picture(avc, bottom=None, frame_num=1, bits=4), START + 3600, False),
        ]
        units += field_frames(avc, 4, every=4, start=START + 2 * 3600)
        clip = avc.clip(tmp_path / "clip.m2ts", units)
        scan = scan_video(clip)
        assert (scan.pictures, scan.field_pictures) == (6, 8)

        assert join_field_pairs(clip, FPS_25) == 4

        assert len(pes_stamps(clip, PID)) == 6

    @pytest.mark.parametrize("used_first", [True, False], ids=["used-first", "unused-first"])
    @pytest.mark.parametrize("fields", [True, False], ids=["fields", "frames"])
    def test_a_slice_is_read_with_the_sps_that_its_pps_names(
        self, avc: SimpleNamespace, tmp_path: Path, fields: bool, used_first: bool
    ) -> None:
        """Two SPS sent together, of which the pictures use one: an unused one of whole frames
        beside field pictures, an unused one of field pictures beside whole frames."""
        whole = (avc.Sps().nal(), avc.pps())
        paired = (interlaced(avc), avc.pps())
        used = paired if fields else whole
        other = (
            avc.Sps(sps_id=1)
            if fields
            else avc.Sps(sps_id=1, frame_mbs_only=False, height_map_units=34, crop=(0, 0, 0, 2))
        )
        unused = (other.nal(), avc.pps(1, 1))
        sets = used + unused if used_first else unused + used
        first = picture(avc, "I", idr=True, sets=sets)
        if fields:
            units = field_frames(avc, 4, every=4)
            units[0] = (first, START, True)
        else:  # the second and third headers read as two fields under the unused SPS
            units = [
                (first, START, True),
                (picture(avc, frame_num=1), START + 3600, False),
                (picture(avc, frame_num=1, bottom=True), START + 7200, False),
            ]
        clip = avc.clip(tmp_path / "clip.m2ts", units)
        frames, field_count, joins = (4, 8, 4) if fields else (3, 0, 0)
        scan = scan_video(clip)
        assert (scan.pictures, scan.field_pictures) == (frames, field_count)

        assert join_field_pairs(clip, FPS_25) == joins

        assert len(pes_stamps(clip, PID)) == frames


def field_clip(avc: SimpleNamespace, folder: Path, *, seconds: int = 4) -> bytes:
    """What ffmpeg copies of a video of field pictures at the rate of the disc of the writer's
    tests: a PES packet for each field, an IDR frame each second."""
    units = field_frames(avc, 24 * seconds, ticks=FRAME)
    return avc.clip(folder / "fields.m2ts", units).read_bytes()


def open_fields(avc: SimpleNamespace, folder: Path, *, repeated: bool) -> bytes:
    """4 s of field pictures whose key frames are a second apart, the first an IDR one, the others
    open GOPs: the parameter sets at the first only, unless ``repeated``."""
    units = []
    for number in range(96):
        key = number % 24 == 0
        sps = interlaced(avc) if not number or (repeated and key) else None
        top = picture(
            avc,
            "I" if key else "P",
            frame_num=number,
            idr=not number,
            sps=sps,
            recovery=key and number > 0,
        )
        bottom = picture(avc, frame_num=number, bottom=True)
        time = START + round(number * FRAME)
        units += [(top, time, key), (bottom, time + round(FRAME / 2), False)]
    name = "repeated.m2ts" if repeated else "open.m2ts"
    return avc.clip(folder / name, units).read_bytes()


class TestTheWriter:
    @pytest.fixture
    def joined(self, monkeypatch: pytest.MonkeyPatch) -> list[int]:
        """The number of frames that the writer joined, for each clip that it asked to."""
        found: list[int] = []
        real = bdmvkit_writer.join_field_pairs

        def spy(*args: Any, **kwargs: Any) -> int:
            found.append(real(*args, **kwargs))
            return found[-1]

        monkeypatch.setattr(bdmvkit_writer, "join_field_pairs", spy)
        return found

    @staticmethod
    def with_fields(
        fake_kit: SimpleNamespace, avc: SimpleNamespace, tmp_path: Path, data: bytes | None = None
    ) -> None:
        fake_kit.copied_video = data or field_clip(avc, tmp_path)
        fake_kit.repeated_video = None

    def test_the_fields_of_a_forced_copy_are_joined(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
        joined: list[int],
    ) -> None:
        self.with_fields(fake_kit, avc, tmp_path)
        result = write(forced(copying), prepared)
        assert joined == [96]
        assert any("copie forcée" in warning for warning in result.warnings)

    def test_a_copy_that_is_not_forced_is_encoded(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
        joined: list[int],
    ) -> None:
        self.with_fields(fake_kit, avc, tmp_path)
        result = write(copying, prepared)
        assert joined == [] and any("PAFF" in warning for warning in result.warnings)

    def test_a_forced_copy_whose_fields_cannot_be_joined_is_refused(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        units = field_frames(avc, 96, ticks=FRAME)
        units = [(unit, START + (time - START) // 2, rai) for unit, time, rai in units]
        data = avc.clip(tmp_path / "half.m2ts", units).read_bytes()
        self.with_fields(fake_kit, avc, tmp_path, data)
        with pytest.raises(BackendError, match=r"copie forcée de la vidéo est impossible.*trames"):
            write(forced(copying), prepared)

    @pytest.mark.parametrize(("halved", "offered"), [(False, True), (True, False)])
    def test_forcing_the_copy_is_offered_only_if_its_fields_can_be_joined(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
        halved: bool,
        offered: bool,
    ) -> None:
        data = field_clip(avc, tmp_path)
        if halved:  # times half a frame apart: the join would refuse them
            units = field_frames(avc, 96, ticks=FRAME)
            units = [(unit, START + (time - START) // 2, rai) for unit, time, rai in units]
            data = avc.clip(tmp_path / "half.m2ts", units).read_bytes()
        self.with_fields(fake_kit, avc, tmp_path, data)
        result = write(copying, prepared)
        assert any("Forcer la copie" in warning for warning in result.warnings) is offered

    def test_the_progress_does_not_go_back_when_the_fields_are_joined_after_a_second_copy(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
        joined: list[int],
    ) -> None:
        fake_kit.copied_video = open_fields(avc, tmp_path, repeated=False)
        fake_kit.repeated_video = open_fields(avc, tmp_path, repeated=True)
        seen: list[tuple[str, float]] = []
        result = write(
            forced(with_chapters(copying, 0.0, 2.1)),
            prepared,
            progress=lambda message, fraction: seen.append((message, fraction)),
        )
        assert joined == [96]
        assert any("copiée une seconde fois" in warning for warning in result.warnings)
        joining = [
            fraction for message, fraction in seen if message.startswith("Réunion des trames")
        ]
        assert joining[-1] > joining[0]  # the bar moves while the fields are joined
        fractions = [fraction for _message, fraction in seen]
        assert fractions == sorted(fractions)

    def test_a_progressive_copy_is_not_touched(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        joined: list[int],
    ) -> None:
        write(copying, prepared)
        assert joined == []

    def test_the_rate_of_the_disc_is_that_of_the_frames(self, copying: DiscPlan) -> None:
        """The join takes the frame rate of the disc: two field times make one frame time."""
        film = dataclasses.replace(copying.titles[0])
        assert copying.rate_of(film).value == pytest.approx(24000 / 1001)
