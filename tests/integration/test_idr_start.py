"""The first picture of a copied video made an IDR picture (``bdmv/idr_start.py``, issue #33), with
the real x264 and ffmpeg: a film cut in an open GOP, which starts on an I picture that is not an IDR
picture, then the pictures that lead it.

What is proven, for each shape of stream: the clip that results starts on an IDR picture and the
examination of the copy (``copy_problems``) finds nothing more to say of it; its pictures, once
decoded, are those of the clip that was cut, where the decoder of ffmpeg says nothing of them and a
judge that shares no code with the module (``marking_support``) finds the numbers and the marking of
the pictures right; the time stamps of the pictures that stay, and everything after the next IDR
picture, are what they were; the sound is not touched; and what cannot be done is refused, the
clip left as it was.

The decoder is run over the first seconds of the video, and over windows of the pictures that
were numbered again if they last long, by the module itself (``ffmpeg=`` of
``make_first_picture_idr``): the module's own check of the pictures, which refuses a difference, is
therefore on real streams in all of these tests.
"""

from __future__ import annotations

import dataclasses
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv import idr_start
from bdstyler.bdmv.idr_start import (
    IdrStartRefused,
    IdrStartResult,
    first_picture_problem,
    make_first_picture_idr,
)
from bdstyler.bdmv.pes_check import PesStamp, pes_stamps
from bdstyler.bdmv.video_copy import VIDEO_PID, copy_problems, scan_video
from bdstyler.models import FPS_23_976, FPS_50, FrameRate, ScanType, VideoFormat
from bdstyler.tasks import OperationCancelled

from ..bdmv.idr_support import build, open_gop
from ..bdmv.stream_support import Coding
from .copy_support import (
    FFMPEG,
    REPEAT_HEADERS,
    bluray_source,
    cut_at_non_idr,
    framemd5,
    has_libx264,
    open_gop_source,
    remux,
    remux_with_sound,
    with_sound,
)
from .marking_support import (
    decoder_complaints,
    elementary_stream,
    last_idr_access_unit,
    marking_problems,
)

pytest.importorskip("bdmvkit")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]

HD_1080, HD_720 = VideoFormat.HD_1080, VideoFormat.HD_720
PACKET = 192
AUDIO_PID = 0x1100
NOT_IDR = "ne commence pas par une image IDR"
INTERLACED = "vidéo signalée entrelacée (trames, MBAFF ou images entières)"


@dataclass(frozen=True)
class Case:
    """A shape of stream: how x264 codes it, and the disc that would take it."""

    name: str
    video_format: VideoFormat
    frame_rate: FrameRate
    #: What the source is made of: the arguments of ``open_gop_source``.
    source: dict[str, Any] = field(default_factory=dict)
    #: The video has another IDR picture after its first one.
    idr_later: bool = True


CASES = [
    # case (a): an IDR picture comes later, at the picture 60 of the source
    Case("idr-later", HD_1080, FPS_23_976, {"idr_at": 60}),
    # case (b): there is none, and the numbers are made again to the end of the video
    Case("no-idr-later", HD_1080, FPS_23_976, {}, idr_later=False),
    Case("no-b-pyramid", HD_1080, FPS_23_976, {"idr_at": 60, "settings": "b-pyramid=none"}),
    Case("four-references", HD_1080, FPS_23_976, {"idr_at": 60, "settings": "ref=4:weightp=0"}),
    Case(
        "720p50",
        HD_720,
        FPS_50,
        {"size": (1280, 720), "rate": (50, 1), "frames": 140, "idr_at": 100},
    ),
    # more than twice the window that the module decodes: it decodes others, spread over the video
    Case("long", HD_720, FPS_23_976, {"size": (1280, 720), "frames": 190}, idr_later=False),
]


@dataclass(frozen=True)
class Converted:
    """A clip cut in the middle of a GOP, and the same clip once it starts on an IDR picture."""

    case: Case
    original: Path
    clip: Path
    result: IdrStartResult


def cut_clip(folder: Path, case: Case) -> Path:
    """The video of ``case`` cut at its second key picture, in a clip, with the parameter sets
    ahead of its key pictures (``REPEAT_HEADERS``: the module needs those of the first picture,
    and ffmpeg does not always write them there).
    """
    source = open_gop_source(folder / "source.mkv", **case.source)
    return remux(
        cut_at_non_idr(source, folder / "cut.mkv"), folder / "original.m2ts", bsf=REPEAT_HEADERS
    )


@pytest.fixture(scope="module", params=CASES, ids=lambda case: case.name)
def converted(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> Converted:
    case: Case = request.param
    folder = tmp_path_factory.mktemp(case.name)
    original = cut_clip(folder, case)
    clip = folder / "clip.m2ts"
    shutil.copyfile(original, clip)
    result = make_first_picture_idr(clip, ffmpeg=FFMPEG)
    return Converted(case, original, clip, result)


@pytest.fixture(scope="module")
def cut(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A clip that starts on an I picture that is not an IDR picture; the tests that follow work
    on a copy of it, as the module works on the clip of a disc.
    """
    return cut_clip(tmp_path_factory.mktemp("cut"), CASES[0])


def leading(stamps: list[PesStamp]) -> list[int]:
    """The numbers of the pictures that stand before the first one in the order of display."""
    assert stamps[0].pts is not None
    return [
        number
        for number, stamp in enumerate(stamps)
        if number and stamp.pts is not None and stamp.pts < stamps[0].pts
    ]


def arrivals(clip: Path, stamps: list[PesStamp]) -> list[bytes]:
    """The arrival time stamp of the source packet that opens each of the pictures ``stamps``."""
    data = clip.read_bytes()
    return [data[stamp.packet * PACKET : stamp.packet * PACKET + 4] for stamp in stamps]


class TestTheClipThatResults:
    def test_it_starts_with_an_idr_picture(self, converted: Converted) -> None:
        before, after = scan_video(converted.original), scan_video(converted.clip)
        assert not before.starts_with_idr
        assert after.starts_with_idr
        assert not first_picture_problem(converted.original)
        assert first_picture_problem(converted.clip) == "la première image est déjà une image IDR"

    def test_the_copy_has_nothing_more_to_say_of_it(self, converted: Converted) -> None:
        case = converted.case
        before = scan_video(converted.original)
        after = scan_video(converted.clip)
        for unchecked in (True, False):
            problems = copy_problems(
                before, case.frame_rate, video_format=case.video_format, unchecked=unchecked
            )
            assert NOT_IDR in problems
            now = copy_problems(
                after, case.frame_rate, video_format=case.video_format, unchecked=unchecked
            )
            assert NOT_IDR not in now
            # the IDR picture was all that kept the clip from being copied: nothing is new
            assert [problem for problem in now if problem not in problems] == []
        assert (
            copy_problems(after, case.frame_rate, video_format=case.video_format, unchecked=True)
            == []
        )

    def test_the_pictures_are_the_same_but_the_leading_ones(self, converted: Converted) -> None:
        stamps = pes_stamps(converted.original, VIDEO_PID)
        old, new = framemd5(converted.original), framemd5(converted.clip)
        assert old
        assert new == old
        assert len(new) == len(stamps) - converted.result.dropped
        assert scan_video(converted.clip).pictures == len(stamps) - converted.result.dropped

    def test_the_decoder_has_nothing_to_say_of_it(self, converted: Converted) -> None:
        assert decoder_complaints(converted.clip) == []

    def test_the_numbers_and_the_marking_are_right(self, converted: Converted) -> None:
        # the judge finds what is wrong in the clip that was cut, so that its silence means
        assert "the stream does not start with an IDR picture" in marking_problems(
            converted.original
        )
        assert marking_problems(converted.clip) == []

    def test_the_leading_pictures_are_left_out_and_the_others_stay(
        self, converted: Converted
    ) -> None:
        old = pes_stamps(converted.original, VIDEO_PID)
        new = pes_stamps(converted.clip, VIDEO_PID)
        gone = leading(old)
        assert gone
        assert converted.result.dropped == len(gone)
        stays = [stamp for number, stamp in enumerate(old) if number not in gone]
        assert [(stamp.pts, stamp.dts) for stamp in new] == [
            (stamp.pts, stamp.dts) for stamp in stays
        ]
        assert arrivals(converted.clip, new) == arrivals(converted.original, stays)

    def test_the_clip_is_a_whole_number_of_units_of_6144_bytes(self, converted: Converted) -> None:
        assert converted.original.stat().st_size % 6144 == 0
        assert converted.clip.stat().st_size % 6144 == 0

    def test_the_numbers_are_made_again_up_to_the_next_idr_picture(
        self, converted: Converted
    ) -> None:
        before, after = scan_video(converted.original), scan_video(converted.clip)
        result = converted.result
        if not converted.case.idr_later:
            assert result.until is None
            assert after.idr_entries == (after.first_pts,)
            assert result.renumbered == after.pictures
            return
        assert result.until is not None
        assert before.idr_entries
        assert after.first_pts is not None
        assert result.until == pytest.approx(
            (before.idr_entries[0] - after.first_pts) / 90_000, abs=1e-3
        )
        # the IDR pictures of the source are still where they were, and the clip has one more
        assert after.idr_entries == (after.first_pts, *before.idr_entries)
        assert 0 < result.renumbered < after.pictures
        # from the next IDR picture on, the clip is the clip that was cut, byte for byte
        old = last_idr_access_unit(elementary_stream(converted.original))
        assert last_idr_access_unit(elementary_stream(converted.clip)) == old

    def test_the_result_tells_the_work(self, converted: Converted) -> None:
        result = converted.result
        assert result.dropped > 0
        assert result.renumbered > 1
        assert result.seconds > 0


@pytest.fixture(scope="module")
def with_a_sound(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """A clip with an AC-3 sound next to its video, as it was cut, and the same clip made to start
    on an IDR picture.
    """
    assert FFMPEG is not None
    folder = tmp_path_factory.mktemp("with-sound")
    video = open_gop_source(folder / "video.mkv", idr_at=60)
    movie = folder / "sine.mka"
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", "-f", "lavfi",
        "-i", "sine=frequency=440:sample_rate=48000:duration=4",
        "-c:a", "ac3", str(movie),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=120)
    both = with_sound(video, movie, folder / "both.mkv")
    original = remux_with_sound(
        cut_at_non_idr(both, folder / "cut.mkv"), folder / "o.m2ts", bsf=REPEAT_HEADERS
    )
    clip = folder / "clip.m2ts"
    shutil.copyfile(original, clip)
    make_first_picture_idr(clip, ffmpeg=FFMPEG)
    return original, clip


class TestTheOtherStreamsOfTheClip:
    @staticmethod
    def others(clip: Path) -> list[bytes]:
        """The source packets of the clip that carry neither the video nor padding."""
        data = clip.read_bytes()
        packets = (data[at : at + PACKET] for at in range(0, len(data), PACKET))
        return [
            packet
            for packet in packets
            if ((packet[5] & 0x1F) << 8 | packet[6]) not in (VIDEO_PID, 0x1FFF)
        ]

    def test_the_other_packets_are_the_same_ones(self, with_a_sound: tuple[Path, Path]) -> None:
        original, clip = with_a_sound
        before = self.others(original)
        assert len(before) > 100
        assert {(packet[5] & 0x1F) << 8 | packet[6] for packet in before} >= {0, AUDIO_PID}
        assert self.others(clip) == before

    def test_the_sound_has_the_time_stamps_that_it_had(
        self, with_a_sound: tuple[Path, Path]
    ) -> None:
        original, clip = with_a_sound
        # (the packets that open them are not where they were: the video before them is shorter)
        stamps = [(stamp.pts, stamp.dts, stamp.first) for stamp in pes_stamps(original, AUDIO_PID)]
        assert stamps
        assert [(s.pts, s.dts, s.first) for s in pes_stamps(clip, AUDIO_PID)] == stamps

    def test_the_video_is_the_same_as_without_the_sound(
        self, with_a_sound: tuple[Path, Path]
    ) -> None:
        original, clip = with_a_sound
        assert scan_video(clip).starts_with_idr
        assert framemd5(clip) == framemd5(original)
        assert marking_problems(clip) == []


#: ``recovery_point``: recovery_frame_cnt 0, exact_match_flag 1, broken_link_flag 0, as x264 says
#: it of the key picture of an open GOP (without it, ffmpeg does not show the I picture of a clip
#: that does not start on an IDR picture, and the two clips would not be compared).
RECOVERY_POINT = (6, b"\xc4")


@pytest.fixture(scope="module")
def pcm_clips(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """A CAVLC clip whose pictures hold nothing but I_PCM macroblocks, as it was cut and as the
    module made it start on an IDR picture; the module decoded the two itself (``ffmpeg=``) and
    refused a difference.
    """
    pictures = [
        dataclasses.replace(pic, pcm=16, seed=n + 1)  # the 16 macroblocks of the picture
        for n, pic in enumerate(open_gop())
    ]
    pictures[0] = dataclasses.replace(pictures[0], messages=(RECOVERY_POINT,))
    built = build(tmp_path_factory.mktemp("pcm"), pictures, Coding(cabac=False))
    assert make_first_picture_idr(built.path, ffmpeg=FFMPEG).dropped == 2
    return built.original, built.path


class TestTheSamplesOfIPcmMacroblocks:
    """The pictures of the clip are written by the builder of the unit tests and decoded by the
    real ffmpeg: every sample of every picture is in the slice data, behind bits that pad it to a
    byte of the RBSP, so that any shift of the data by other than whole bytes shows in the
    decoded pictures. Where the unit tests read the samples back, this says that a decoder reads
    them as it did.
    """

    def test_the_new_clip_decodes_as_the_old_one_did(self, pcm_clips: tuple[Path, Path]) -> None:
        old, new = pcm_clips
        assert len(framemd5(old)) == 8
        assert framemd5(new) == framemd5(old)
        assert decoder_complaints(new) == []

    def test_the_new_clip_starts_with_an_idr_picture(self, pcm_clips: tuple[Path, Path]) -> None:
        old, new = pcm_clips
        assert not scan_video(old).starts_with_idr
        assert scan_video(new).starts_with_idr


def small_clip(folder: Path, **source: Any) -> Path:
    """A clip cut in the middle of a GOP, of a small picture (the decoder and the headers are what
    the tests that use it are about): ``source`` are the arguments of ``open_gop_source``.
    """
    stream = open_gop_source(folder / "source.mkv", size=(320, 180), **source)
    return remux(
        cut_at_non_idr(stream, folder / "cut.mkv"), folder / "clip.m2ts", bsf=REPEAT_HEADERS
    )


class Windows:
    """The windows that the module has the decoder look at, and the pictures that it shows of each
    in the clip and in the new one: (clip, ``-ss``, number of pictures).
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.seen: list[tuple[str, float, int]] = []
        capture = idr_start.run_capture

        def spy(command: Any, **options: Any) -> Any:
            arguments = [str(argument) for argument in command]
            at = float(arguments[arguments.index("-ss") + 1]) if "-ss" in arguments else 0.0
            result = capture(command, **options)
            pictures = [line for line in result.stdout.decode().splitlines() if line[:1] != "#"]
            name = Path(arguments[arguments.index("-i") + 1]).name
            self.seen.append((name, at, len(pictures)))
            return result

        monkeypatch.setattr(idr_start, "run_capture", spy)

    def starts(self) -> list[float]:
        return [at for name, at, _ in self.seen if name == "clip.m2ts"]

    def shown(self, name: str) -> list[int]:
        return [count for seen, _, count in self.seen if seen == name]


class TestTheWindowsOfTheCheck:
    """The module decodes the first seconds of the video and windows spread over the pictures
    that it numbered again, from an I picture each: a decoder starts at one, and ``-ss`` goes to
    about the time that it is given. A video whose I pictures are further apart than a window is
    long (a key picture every ten seconds is what x264 does by default) shows nothing in windows
    that are put anywhere else.
    """

    def test_a_video_whose_i_pictures_are_far_apart_is_looked_at_where_they_are(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # a key picture every 250 pictures (10.4 s): a cut at the first, and the next one 10.4 s on
        clip = small_clip(tmp_path, frames=540, settings="keyint=250:min-keyint=250:scenecut=0")
        before = framemd5(clip)
        windows = Windows(monkeypatch)
        result = make_first_picture_idr(clip, ffmpeg=FFMPEG)
        assert result.until is None and result.renumbered > 250
        # the first seconds, and a window that starts a little before the second I picture: where
        # a window that was put at 2.4 s, 4.8 s, 7.3 s or 9.7 s shows nothing of either clip
        assert len(windows.starts()) == 2 and windows.starts()[0] == 0.0
        assert 9.0 < windows.starts()[1] < 10.4
        assert all(count > 20 for count in windows.shown("clip.m2ts"))
        assert windows.shown("clip.m2ts") == windows.shown("clip.m2ts.idr")
        assert framemd5(clip) == before

    def test_a_clip_that_a_later_idr_picture_ends_is_looked_at_beyond_its_first_seconds(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # the cut is at the key picture 120, the IDR picture at 290 (7.1 s on), an I picture
        # between them 5 s from the cut
        settings = "keyint=120:min-keyint=60:scenecut=0"
        clip = small_clip(tmp_path, frames=400, settings=settings, idr_at=290)
        windows = Windows(monkeypatch)
        result = make_first_picture_idr(clip, ffmpeg=FFMPEG)
        assert result.until is not None and result.until > 2 * 3.0
        assert len(windows.starts()) == 2 and 4.0 < windows.starts()[1] < 5.0
        assert all(count > 20 for count in windows.shown("clip.m2ts"))

    @pytest.mark.parametrize(
        "picture", [60, 150], ids=["in the first window", "in the second window"]
    )
    def test_a_numbering_that_goes_wrong_late_is_found(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, picture: int
    ) -> None:
        # the order of display of the pictures from the ``picture``-th on is two pictures later
        # than it was, which only a window that has that picture in it can see
        clip = small_clip(
            tmp_path, frames=400, settings="keyint=120:min-keyint=60:scenecut=0", idr_at=290
        )
        before = clip.read_bytes()
        written = [0]
        feed, rewrite = idr_start._Rewriter.feed, idr_start.rewrite_slice

        def counting(self: Any, unit: Any) -> bool:
            written[0] += 1
            return feed(self, unit)

        def spoilt(header: Any, sps: Any, pps: Any, **options: Any) -> bytes:
            if written[0] >= picture and options.get("poc_lsb") is not None:
                options["poc_lsb"] = (options["poc_lsb"] + 4) % (1 << sps.log2_max_poc_lsb)
            return rewrite(header, sps, pps, **options)

        monkeypatch.setattr(idr_start._Rewriter, "feed", counting)
        monkeypatch.setattr(idr_start, "rewrite_slice", spoilt)
        with pytest.raises(IdrStartRefused, match=r"diffère de l'original"):
            make_first_picture_idr(clip, ffmpeg=FFMPEG)
        assert clip.read_bytes() == before
        assert not list(clip.parent.glob("*.idr"))


def deblocking_idcs(clip: Path) -> set[int]:
    """The ``disable_deblocking_filter_idc`` that the slices of the video of ``clip`` hold, as
    ffmpeg's ``trace_headers`` says them.
    """
    assert FFMPEG is not None
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-i", str(clip), "-map", "0:v:0",
        "-c", "copy", "-bsf:v", "trace_headers", "-f", "null", "-",
    ]  # fmt: skip
    done = subprocess.run(command, capture_output=True, text=True, check=True, timeout=120)
    return {
        int(m[1]) for m in re.finditer(r"disable_deblocking_filter_idc\s+\S+ = (\d+)", done.stderr)
    }


class TestTheDeblockingFilter:
    """x264 writes ``disable_deblocking_filter_idc`` 0 in the slices that the other tests make; 1
    (the filter is off: no offsets follow) and 2 (it is on, but not across the edges of slices)
    change the length of what the header says of the filter.
    """

    @pytest.mark.parametrize(
        ("settings", "idc"),
        [("no-deblock=1", 1), ("sliced-threads=1:slices=4", 2)],
        ids=["off", "off across slices"],
    )
    def test_the_pictures_are_the_same_whatever_the_filter_says(
        self, tmp_path: Path, settings: str, idc: int
    ) -> None:
        original = small_clip(tmp_path, frames=90, settings=settings)
        assert deblocking_idcs(original) == {idc}  # the stream is what the test says it is
        clip = tmp_path / "again.m2ts"
        shutil.copyfile(original, clip)
        result = make_first_picture_idr(clip, ffmpeg=FFMPEG)
        assert result.dropped > 0 and result.renumbered > 1
        assert deblocking_idcs(clip) == {idc}
        assert framemd5(clip) == framemd5(original)
        assert decoder_complaints(clip) == []
        assert marking_problems(clip) == []


class TestWhatCannotBeDone:
    """The clip stays as it was, and no file is left next to it."""

    @staticmethod
    def untouched(clip: Path, before: bytes) -> None:
        assert clip.read_bytes() == before
        assert not list(clip.parent.glob("*.idr"))

    @pytest.fixture
    def clip(self, cut: Path, tmp_path: Path) -> Path:
        return Path(shutil.copyfile(cut, tmp_path / "clip.m2ts"))

    def test_a_video_that_has_no_numbers_to_follow_in_its_order_of_display(
        self, tmp_path: Path
    ) -> None:
        # no B picture: the order of display is that of the decoding (type 2), x264 says so; x264
        # has no I picture that is not an IDR picture then (an open GOP needs B pictures), so the
        # film starts on an IDR picture: the module has nothing to do for it and says that, not
        # that its order of display is not one that it follows (the unit tests have the other)
        source = open_gop_source(tmp_path / "source.mkv", settings="bframes=0", idr_at=60)
        clip = remux(
            cut_at_non_idr(source, tmp_path / "cut.mkv"), tmp_path / "clip.m2ts", bsf=REPEAT_HEADERS
        )
        scan = scan_video(clip)
        assert scan.sps is not None and scan.sps.poc_type == 2
        before = clip.read_bytes()
        reason = "la première image est déjà une image IDR"
        assert first_picture_problem(clip) == reason
        with pytest.raises(IdrStartRefused) as refused:
            make_first_picture_idr(clip, ffmpeg=FFMPEG)
        assert refused.value.reason == reason and refused.value.already_idr
        self.untouched(clip, before)

    @pytest.mark.parametrize(
        ("settings", "picture"),
        [
            pytest.param("cabac=0", "1", id="the I picture of a pyramid"),
            pytest.param("cabac=0:b-pyramid=none", r"\d+", id="the P picture that follows"),
        ],
    )
    def test_a_cavlc_video_whose_headers_would_not_move_its_data_by_whole_bytes(
        self, tmp_path: Path, settings: str, picture: str
    ) -> None:
        # x264 marks with an operation the I picture that it cuts a pyramid of B pictures at (6
        # bits: the IDR picture takes 2, and an identifier an odd number) and the first P picture
        # after any cut (operations that name pictures from before the cut, which the copy does
        # not have: they go, and some bits with them): the CAVLC data of the slice would move by
        # a number of bits that is not a multiple of 8, and the samples of its I_PCM macroblocks,
        # if it has any, would not be where they were
        source = open_gop_source(tmp_path / "source.mkv", settings=settings, idr_at=60)
        clip = remux(
            cut_at_non_idr(source, tmp_path / "cut.mkv"), tmp_path / "clip.m2ts", bsf=REPEAT_HEADERS
        )
        before = clip.read_bytes()
        reason = f"image {picture} : données CAVLC à décaler d'un nombre de bits qui n'est pas un"
        assert re.match(reason, first_picture_problem(clip) or "")
        with pytest.raises(IdrStartRefused, match=reason):
            make_first_picture_idr(clip, ffmpeg=FFMPEG)
        self.untouched(clip, before)

    def test_a_video_whose_whole_pictures_are_flagged_interlaced(self, tmp_path: Path) -> None:
        """What BDStyler itself writes at 25 and 29.97 (x264's ``fake-interlaced``): whole frames,
        which the SPS says may hold fields (``frame_mbs_only_flag`` 0). The reason does not say
        that its pictures are coded as fields or in MBAFF: they are not.
        """
        source = open_gop_source(tmp_path / "source.mkv", rate=(25, 1), frames=60, idr_at=30)
        clip = remux(
            cut_at_non_idr(source, tmp_path / "cut.mkv"), tmp_path / "clip.m2ts", bsf=REPEAT_HEADERS
        )
        scan = scan_video(clip)
        assert scan.sps is not None and not scan.sps.frame_mbs_only and not scan.field_pictures
        assert not scan.sps.mb_adaptive_frame_field  # whole frames, not MBAFF
        before = clip.read_bytes()
        assert first_picture_problem(clip) == INTERLACED
        with pytest.raises(IdrStartRefused) as refused:
            make_first_picture_idr(clip, ffmpeg=FFMPEG)
        assert refused.value.reason == INTERLACED
        assert "champs" not in refused.value.reason and "MBAFF ou images entières" in INTERLACED
        self.untouched(clip, before)

    def test_a_video_flagged_interlaced_that_starts_on_an_idr_picture_is_refused_for_that_alone(
        self, tmp_path: Path
    ) -> None:
        """The film is flagged interlaced (the SPS of a 25 fps film) and starts on an IDR picture
        whose first packet does not say that a player may start there: the module has nothing to do
        for it, and that is what it says, not that its sets are in the way.
        """
        source = open_gop_source(tmp_path / "source.mkv", rate=(25, 1), frames=60)
        clip = remux(source, tmp_path / "clip.m2ts")
        data = bytearray(clip.read_bytes())
        for base in range(0, len(data), PACKET):
            packet = data[base + 4 : base + PACKET]
            if (packet[1] & 0x1F) << 8 | packet[2] == VIDEO_PID and packet[1] & 0x40:
                assert packet[3] & 0x20 and packet[5] & 0x40  # an adaptation field, random access
                data[base + 9] &= 0xBF
                break
        clip.write_bytes(data)
        scan = scan_video(clip)
        assert scan.sps is not None and not scan.sps.frame_mbs_only and not scan.starts_with_idr
        before = clip.read_bytes()
        refusal = idr_start.first_picture_refusal(clip)
        assert refusal is not None and refusal.already_idr
        assert refusal.reason == "la première image est déjà une image IDR"
        with pytest.raises(IdrStartRefused) as refused:
            make_first_picture_idr(clip, ffmpeg=FFMPEG)
        assert refused.value.already_idr and refused.value.reason == refusal.reason
        self.untouched(clip, before)

    def test_an_interlaced_video_that_starts_on_an_idr_picture(self, tmp_path: Path) -> None:
        # coded as interlaced, it starts on an IDR picture (the sets are in the way of nothing:
        # there is nothing to do for the first picture, and that is all that the module says)
        source = bluray_source(tmp_path / "source.mkv", scan=ScanType.INTERLACED, frames=48)
        clip = remux(source, tmp_path / "clip.m2ts")
        scan = scan_video(clip)
        assert scan.sps is not None and not scan.sps.frame_mbs_only
        before = clip.read_bytes()
        reason = "la première image est déjà une image IDR"
        assert first_picture_problem(clip) == reason
        with pytest.raises(IdrStartRefused) as refused:
            make_first_picture_idr(clip, ffmpeg=FFMPEG)
        assert refused.value.reason == reason and refused.value.already_idr
        self.untouched(clip, before)

    def test_a_video_that_starts_on_an_idr_picture_already(self, tmp_path: Path) -> None:
        source = bluray_source(tmp_path / "source.mkv", frames=48)
        clip = remux(source, tmp_path / "clip.m2ts")
        before = clip.read_bytes()
        assert scan_video(clip).starts_with_idr
        with pytest.raises(IdrStartRefused, match="déjà une image IDR"):
            make_first_picture_idr(clip, ffmpeg=FFMPEG)
        self.untouched(clip, before)

    def test_a_check_that_cannot_be_made_is_a_refusal(self, clip: Path) -> None:
        before = clip.read_bytes()
        gone = str(clip.parent / "no-such-ffmpeg")
        with pytest.raises(IdrStartRefused, match="la relecture de contrôle"):
            make_first_picture_idr(clip, ffmpeg=gone)
        self.untouched(clip, before)

    def test_no_check_is_made_without_ffmpeg(self, clip: Path) -> None:
        # the numbers alone are made again: the decoding of the new clip is the caller's to prove
        result = make_first_picture_idr(clip, ffmpeg=None)
        assert result.dropped > 0
        assert scan_video(clip).starts_with_idr
        assert [path.name for path in clip.parent.iterdir()] == [clip.name]

    def test_a_stop_while_the_new_clip_is_written(self, clip: Path) -> None:
        before = clip.read_bytes()
        reported: list[float] = []
        asked = 0

        def stop() -> None:
            nonlocal asked
            asked += 1
            if asked > 3:
                raise OperationCancelled

        with pytest.raises(OperationCancelled):
            make_first_picture_idr(clip, ffmpeg=FFMPEG, progress=reported.append, check=stop)
        assert max(reported) < 0.9
        self.untouched(clip, before)

    def test_a_stop_while_the_pictures_are_compared(self, clip: Path) -> None:
        # the new clip is written, and the decoder is running when the stop comes: it is killed
        before = clip.read_bytes()
        reported: list[float] = []

        def stop() -> None:
            if reported and reported[-1] >= 0.9:
                raise OperationCancelled

        with pytest.raises(OperationCancelled):
            make_first_picture_idr(clip, ffmpeg=FFMPEG, progress=reported.append, check=stop)
        assert 0.9 <= reported[-1] < 1.0
        self.untouched(clip, before)

    def test_the_progress_goes_forward_to_the_end(self, clip: Path) -> None:
        reported: list[float] = []
        make_first_picture_idr(clip, ffmpeg=FFMPEG, progress=reported.append)
        assert reported == sorted(reported)
        assert reported[0] < 0.01  # the tables of the clip come first
        assert reported[-1] == 1.0
        # the checking of the pictures is the last tenth of the work, and it is told
        assert any(0.9 <= value < 1.0 for value in reported)
