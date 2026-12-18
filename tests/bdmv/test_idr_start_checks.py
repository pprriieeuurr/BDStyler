"""The work around the rewriting of ``bdmv/idr_start.py``: the comparison of the decoded pictures
(a decoder stands in for ffmpeg here: what it "decodes" of a picture is what its slices hold),
what is reported while it works, stopping it, what the quick look sees, and what happens to the
clip when something fails.
"""

from __future__ import annotations

import dataclasses
import hashlib
import inspect
import io
import os
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv import idr_start
from bdstyler.bdmv.idr_start import (
    IdrStartRefused,
    _first_difference,
    _spread,
    first_picture_problem,
    make_first_picture_idr,
)
from bdstyler.bdmv.video_copy import scan_video
from bdstyler.encoders.runner import CaptureResult
from bdstyler.tasks import BackendUnavailableError, OperationCancelled

from .clip_support import VideoUnit, packets_of, video_units
from .idr_support import CODING, FIRST, Built, build, leftovers, open_gop, with_idr
from .stream_support import Coding, Pic, headers_of, slice_data


class FakeDecoder:
    """What ``run_capture`` is made to run in place of ffmpeg: it shows the pictures of the video of
    the clip that the command names, in the order of display, from ``-ss`` for ``-t`` seconds
    (counted from the first time stamp of the clip, as ffmpeg counts them), each by a hash of what
    its slices hold: two clips that are cut differently show the same picture the same way.
    """

    def __init__(
        self,
        coding: Coding = CODING,
        *,
        complaint: str = "",
        returncode: int = 0,
        complaint_from: float = 0.0,
        corrupt: tuple[float, int] | None = None,
        lost: tuple[float, int] | None = None,
        shown: bool = True,
        silent: tuple[float, ...] = (),
        error: Exception | None = None,
    ) -> None:
        self.coding = coding
        #: What it says on the error output of the new clip, for the windows that start at
        #: ``complaint_from`` seconds or later; ``returncode`` for every run.
        self.complaint = complaint
        self.complaint_from = complaint_from
        self.returncode = returncode
        #: (window, picture): the hash of that picture of the new clip is not the right one.
        self.corrupt = corrupt
        #: (window, count): the new clip shows its first ``count`` pictures of that window no more.
        self.lost = lost
        self.shown = shown
        #: The windows (by their start) where it shows nothing of any clip: it found no I picture
        #: to start from.
        self.silent = silent
        self.error = error
        self.calls: list[tuple[str, float]] = []
        self.commands: list[list[str]] = []
        self.timeouts: list[float] = []

    def picture(self, unit: VideoUnit) -> str:
        datas = [
            slice_data(h, cabac=self.coding.cabac) for h in headers_of(unit.picture, self.coding)
        ]
        return hashlib.md5(repr(datas).encode(), usedforsecurity=False).hexdigest()

    def __call__(
        self,
        command: Sequence[str | Path],
        *,
        timeout: float,
        cancel: Callable[[], bool] | None = None,
    ) -> CaptureResult:
        assert timeout > 0 and cancel is not None
        self.timeouts.append(timeout)
        if cancel():
            raise OperationCancelled
        if self.error is not None:
            raise self.error
        arguments = [str(argument) for argument in command]
        self.commands.append(arguments)
        clip = Path(arguments[arguments.index("-i") + 1])
        start = float(arguments[arguments.index("-ss") + 1]) if "-ss" in arguments else 0.0
        length = float(arguments[arguments.index("-t") + 1])
        self.calls.append((clip.name, start))
        new = clip.suffix == ".idr"
        units = sorted(video_units(packets_of(clip)), key=lambda unit: unit.pts)
        hashes = [
            self.picture(unit)
            for unit in units
            if self.shown
            and start not in self.silent
            and start <= (unit.pts - units[0].pts) / 90_000 < start + length
        ]
        if new and self.corrupt == (start, 0) and hashes:
            hashes[0] = "0" * 32
        if new and self.lost and self.lost[0] == start:
            hashes = hashes[self.lost[1] :]
        lines = ["#format: frame checksums"]
        lines += [f"0, {n}, {n}, 1, 100, {digest}" for n, digest in enumerate(hashes)]
        complaint = "this clip starts in the middle of a GOP"
        if new:
            complaint = self.complaint if start >= self.complaint_from else ""
        return CaptureResult(self.returncode, "\n".join(lines).encode(), complaint)


def decode_with(monkeypatch: pytest.MonkeyPatch, **options: Any) -> FakeDecoder:
    decoder = FakeDecoder(**options)
    monkeypatch.setattr(idr_start, "run_capture", decoder)
    return decoder


def long_stream(*, leading: bool, count: int = 150, intra_at: Sequence[int] = ()) -> list[Pic]:
    """A clip of a little more than six seconds (24 pictures to the second), whose pictures all
    differ: an I picture, perhaps leading pictures, and ``count`` P pictures. ``intra_at``: the
    orders of display, from the first picture, where an I picture that is no IDR picture stands (48
    to the second): in the place of the P picture there, or as one more picture where there is none.
    """
    pictures = [FIRST]
    if leading:
        pictures += [Pic("B", poc=12, ref=False), Pic("B", poc=14, ref=False)]
    shown = sorted({2 * k for k in range(1, count + 1)} | set(intra_at))
    pictures += [Pic("I" if at in intra_at else "P", poc=16 + at) for at in shown]
    return [dataclasses.replace(p, seed=n + 1) for n, p in enumerate(pictures)]


#: A clip of 18.75 seconds with an I picture every 3.125 s: the check looks at four more windows.
EVERY_75 = {"count": 450, "intra_at": tuple(150 * n for n in range(1, 7))}
#: Where the check starts them: the places that cut the 18.75 seconds in five are at 3.75, 7.5,
#: 11.25 and 15 s, and the I pictures that are nearest are at 3.125, 6.25, 12.5 and 15.625 s, half a
#: second before which the windows start.
WINDOWS = [0.0, 2.625, 5.75, 12.0, 15.125]


class TestTheDecodedPicturesAreTheSame:
    def test_a_clip_whose_pictures_are_the_same_is_taken(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        decoder = decode_with(monkeypatch)
        built = build(tmp_path, long_stream(leading=True))
        result = make_first_picture_idr(built.path, ffmpeg="ffmpeg")
        assert (result.dropped, result.renumbered) == (2, 151)
        assert scan_video(built.path).starts_with_idr
        assert decoder.calls[:2] == [("clip.m2ts", 0.0), ("clip.m2ts.idr", 0.0)]

    def test_the_command_that_decodes(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        decoder = decode_with(monkeypatch)
        built = build(tmp_path, long_stream(leading=False))
        make_first_picture_idr(built.path, ffmpeg="the-ffmpeg")
        first, second = decoder.commands[:2]
        assert first[0] == second[0] == "the-ffmpeg"
        for command, name in ((first, "clip.m2ts"), (second, "clip.m2ts.idr")):
            assert Path(command[command.index("-i") + 1]).name == name
            assert command[command.index("-map") + 1] == "0:v:0"
            assert command[command.index("-v") + 1] == "error"
            assert command[command.index("-fps_mode") + 1] == "passthrough"
            assert command[command.index("-f") + 1] == "framemd5"
            assert command[-1] == "-"
            assert float(command[command.index("-t") + 1]) == 3.0
            assert "-nostdin" in command and "-ss" not in command

    def test_when_the_pictures_numbered_again_last_long_it_is_looked_at_in_other_places_too(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        decoder = decode_with(monkeypatch)
        built = build(tmp_path, long_stream(leading=False, **EVERY_75))
        make_first_picture_idr(built.path, ffmpeg="ffmpeg")
        starts = [start for _, start in decoder.calls]
        assert starts == [start for start in WINDOWS for _ in range(2)]
        assert [name for name, _ in decoder.calls] == ["clip.m2ts", "clip.m2ts.idr"] * 5
        assert ["-ss" in command for command in decoder.commands] == [False] * 2 + [True] * 8
        for command in decoder.commands[2:]:  # the time is where the decoder goes to, not skips to
            assert command.index("-ss") < command.index("-i")

    def test_a_window_starts_before_its_i_picture_by_the_time_that_the_leading_pictures_take(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # the two leading pictures are a twelfth of a second before the first one: the new clip
        # starts that much later than the old one, and a decoder that goes to the same number of
        # seconds in both would be a twelfth of a second further on in the new one
        decoder = decode_with(monkeypatch)
        built = build(tmp_path, long_stream(leading=True, **EVERY_75))
        make_first_picture_idr(built.path, ffmpeg="ffmpeg")
        starts = [start for _, start in decoder.calls][::2]
        assert starts == pytest.approx([w - 1 / 12 if w else w for w in WINDOWS], abs=0.001)

    def test_the_windows_beyond_the_first_start_where_the_i_pictures_are(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # I pictures at 1.25 s (too near the start), 3.125, 4.17 (too near the last one) and 6.25
        # s; of the four places that cut the 12.5 seconds in five, one is nearest to the second
        # of them and three to the last one
        decoder = decode_with(monkeypatch)
        pictures = long_stream(leading=False, count=300, intra_at=(60, 150, 200, 300))
        make_first_picture_idr(build(tmp_path, pictures).path, ffmpeg="ffmpeg")
        assert [start for _, start in decoder.calls][::2] == [0.0, 2.625, 5.75]

    def test_when_the_next_idr_picture_ends_the_work_the_pictures_before_it_are_looked_at_too(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        decoder = decode_with(monkeypatch)
        pictures = [*long_stream(leading=False, **EVERY_75), *with_idr()[10:]]
        built = build(tmp_path, pictures)
        assert make_first_picture_idr(built.path, ffmpeg="ffmpeg").until is not None
        assert [start for _, start in decoder.calls][::2] == WINDOWS

    def test_the_windows_are_laid_over_the_longest_time_the_video_lasts(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # the last picture of the stream, a B picture, is shown a unit (a 48th of a second) before
        # the one that was decoded before it. Of the places that cut the 18.75 seconds in five, the
        # last is at 15 s, where the I picture at 17.479 s is nearer than the one at 12.5 s by
        # 0.02 s; if the video ended at the last picture of the stream, it would not be
        decoder = decode_with(monkeypatch)
        pictures = long_stream(leading=False, count=450, intra_at=(150, 330, 600, 839))
        built = build(tmp_path, [*pictures, Pic("B", poc=16 + 899, ref=False, seed=999)])
        make_first_picture_idr(built.path, ffmpeg="ffmpeg")
        starts = [start for _, start in decoder.calls][::2]
        assert starts == pytest.approx([0.0, 2.625, 6.375, 12.0, 16.979], abs=0.001)

    def test_a_clip_of_two_windows_exactly_is_looked_at_once(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        decoder = decode_with(monkeypatch)
        built = build(tmp_path, long_stream(leading=False, count=144, intra_at=(160,)))
        old = built.old_units()
        assert (old[-1].pts - old[0].pts) / 90_000 == 6.0
        make_first_picture_idr(built.path, ffmpeg="ffmpeg")
        assert len(decoder.calls) == 2

    @pytest.mark.parametrize(
        "pictures", [open_gop(), long_stream(leading=True, count=98, intra_at=(160,))]
    )
    def test_a_clip_of_less_than_two_windows_is_looked_at_once(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pictures: list[Pic]
    ) -> None:
        decoder = decode_with(monkeypatch)
        built = build(tmp_path, pictures)
        make_first_picture_idr(built.path, ffmpeg="ffmpeg")
        assert len(decoder.calls) == 2

    def test_without_a_decoder_nothing_is_looked_at(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        decoder = decode_with(monkeypatch)
        built = build(tmp_path, long_stream(leading=True))
        make_first_picture_idr(built.path, ffmpeg=None)
        assert decoder.calls == []

    def test_the_argument_that_names_the_decoder_cannot_be_left_out(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # a caller that forgets the argument must not get a clip that nothing was compared with
        decoder = decode_with(monkeypatch)
        built = build(tmp_path, long_stream(leading=True))
        convert: Any = make_first_picture_idr
        with pytest.raises(TypeError, match="ffmpeg"):
            convert(built.path)
        parameter = inspect.signature(make_first_picture_idr).parameters["ffmpeg"]
        assert parameter.default is inspect.Parameter.empty
        assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
        assert built.path.read_bytes() == built.before()
        assert decoder.calls == [] and leftovers(built.path) == []

    @pytest.mark.parametrize("later_idr", [False, True], ids=["to the end", "to an IDR picture"])
    @pytest.mark.parametrize("window", WINDOWS)
    def test_a_picture_that_is_not_the_same_ends_it(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, window: float, later_idr: bool
    ) -> None:
        decode_with(monkeypatch, corrupt=(window, 0))
        pictures = long_stream(leading=False, **EVERY_75)
        built = build(tmp_path, [*pictures, *with_idr()[10:]] if later_idr else pictures)
        with pytest.raises(IdrStartRefused, match=r"diffère de l'original"):
            make_first_picture_idr(built.path, ffmpeg="ffmpeg")
        assert built.path.read_bytes() == built.before()
        assert leftovers(built.path) == []

    def test_the_number_of_the_picture_that_differs_is_told(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        decode_with(monkeypatch, corrupt=(0.0, 0))
        built = build(tmp_path, long_stream(leading=False))
        with pytest.raises(IdrStartRefused, match=r"\(image 1\)"):
            make_first_picture_idr(built.path, ffmpeg="ffmpeg")

    def test_pictures_that_the_new_clip_does_not_show_are_the_ones_left_out_and_two_more(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # the two windows do not start on the same picture: the two leading pictures stand in front
        # of the old one, and the two ways of counting from the first time stamp of a clip may
        # differ by a picture or two
        decode_with(monkeypatch, lost=(0.0, 2))
        built = build(tmp_path, long_stream(leading=True))
        assert make_first_picture_idr(built.path, ffmpeg="ffmpeg").dropped == 2

    def test_more_pictures_that_are_not_shown_are_a_difference(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        decode_with(monkeypatch, lost=(0.0, 3))
        built = build(tmp_path, long_stream(leading=True))
        with pytest.raises(IdrStartRefused, match=r"diffère de l'original"):
            make_first_picture_idr(built.path, ffmpeg="ffmpeg")
        assert built.path.read_bytes() == built.before()

    def test_the_decoder_is_given_the_time_to_look_and_hears_of_a_stop(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        decoder = decode_with(monkeypatch)
        built = build(tmp_path, long_stream(leading=False, **EVERY_75))
        make_first_picture_idr(built.path, ffmpeg="ffmpeg")
        assert len(decoder.timeouts) == 10 and min(decoder.timeouts) >= 60

    def test_a_decoder_that_shows_nothing_is_no_proof(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        decode_with(monkeypatch, shown=False)
        built = build(tmp_path, long_stream(leading=False))
        with pytest.raises(IdrStartRefused, match=r"diffère de l'original"):
            make_first_picture_idr(built.path, ffmpeg="ffmpeg")
        assert built.path.read_bytes() == built.before()

    def test_a_first_window_that_shows_nothing_is_no_proof_whatever_comes_after(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        decode_with(monkeypatch, silent=(0.0,))
        built = build(tmp_path, long_stream(leading=False, **EVERY_75))
        with pytest.raises(IdrStartRefused, match=r"diffère de l'original \(image 1\)"):
            make_first_picture_idr(built.path, ffmpeg="ffmpeg")
        assert built.path.read_bytes() == built.before()

    def test_a_window_where_the_decoder_shows_nothing_of_either_clip_is_left_out(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # it found no I picture to start from, as it does not in a video whose I pictures are
        # further apart than the window is long: that says nothing of the clips
        decoder = decode_with(monkeypatch, silent=tuple(WINDOWS[1:]))
        built = build(tmp_path, long_stream(leading=False, **EVERY_75))
        assert make_first_picture_idr(built.path, ffmpeg="ffmpeg").dropped == 0
        assert [start for _, start in decoder.calls][::2] == WINDOWS  # they were all tried
        assert scan_video(built.path).starts_with_idr

    def test_the_windows_that_show_something_are_still_compared_when_others_do_not(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        decode_with(monkeypatch, silent=(2.625, 5.75, 12.0), corrupt=(15.125, 0))
        built = build(tmp_path, long_stream(leading=False, **EVERY_75))
        with pytest.raises(IdrStartRefused, match=r"diffère de l'original"):
            make_first_picture_idr(built.path, ffmpeg="ffmpeg")
        assert built.path.read_bytes() == built.before()

    @pytest.mark.parametrize("window", WINDOWS[1:])
    def test_a_window_where_the_decoder_shows_nothing_of_only_the_new_clip_is_a_difference(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, window: float
    ) -> None:
        decode_with(monkeypatch, lost=(window, 10_000))
        built = build(tmp_path, long_stream(leading=False, **EVERY_75))
        with pytest.raises(IdrStartRefused, match=r"diffère de l'original"):
            make_first_picture_idr(built.path, ffmpeg="ffmpeg")
        assert built.path.read_bytes() == built.before()
        assert leftovers(built.path) == []

    def test_a_complaint_of_the_decoder_about_the_new_clip_ends_it(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        decode_with(monkeypatch, complaint="[h264 @ 0x1] mmco: unref short failure")
        built = build(tmp_path, long_stream(leading=True))
        with pytest.raises(IdrStartRefused, match="signale des erreurs de décodage"):
            make_first_picture_idr(built.path, ffmpeg="ffmpeg")
        assert built.path.read_bytes() == built.before()
        assert leftovers(built.path) == []

    def test_a_complaint_about_a_place_further_on_does_not(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # a window that starts inside the video starts where a decoder may have to guess
        decoder = decode_with(monkeypatch, complaint="[h264 @ 0x1] error", complaint_from=1.0)
        built = build(tmp_path, long_stream(leading=True, **EVERY_75))
        assert make_first_picture_idr(built.path, ffmpeg="ffmpeg").dropped == 2
        assert len(decoder.calls) == 10

    def test_a_complaint_about_the_original_does_not(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # the fake says something of every clip that is not new: the old one starts in the middle
        # of a GOP, and a decoder complains of it
        decode_with(monkeypatch)
        built = build(tmp_path, long_stream(leading=True))
        assert make_first_picture_idr(built.path, ffmpeg="ffmpeg").dropped == 2

    @pytest.mark.parametrize(
        "options",
        [
            pytest.param({"returncode": 1}, id="the decoder fails"),
            pytest.param({"error": BackendUnavailableError("no ffmpeg")}, id="no decoder"),
        ],
    )
    def test_a_decoder_that_cannot_look_ends_it(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, options: dict[str, Any]
    ) -> None:
        decode_with(monkeypatch, **options)
        built = build(tmp_path, long_stream(leading=False))
        with pytest.raises(IdrStartRefused, match="la relecture de contrôle de la vidéo a échoué"):
            make_first_picture_idr(built.path, ffmpeg="ffmpeg")
        assert built.path.read_bytes() == built.before()
        assert leftovers(built.path) == []


class TestTheRestartsOfTheWindows:
    @staticmethod
    def restarts(tmp_path: Path, pictures: list[Pic]) -> list[float]:
        """The I pictures that the work notes, in seconds from the first picture."""
        built = build(tmp_path, pictures)
        with built.path.open("rb") as source:
            rewriter = idr_start._convert(
                source,
                io.BytesIO(),
                built.path.stat().st_size,
                idr_start.VIDEO_PID,
                lambda _: None,
                lambda: None,
            )
        assert rewriter.first_pts is not None
        return [(pts - rewriter.first_pts) / 90_000 for pts in rewriter.restarts]

    def test_the_i_pictures_a_window_apart_are_noted(self, tmp_path: Path) -> None:
        pictures = long_stream(leading=True, **EVERY_75)
        assert self.restarts(tmp_path, pictures) == [3.125, 6.25, 9.375, 12.5, 15.625, 18.75]

    def test_one_less_than_a_window_after_the_last_one_noted_is_not(self, tmp_path: Path) -> None:
        # the window that starts at an I picture is not one of the next, however near they are
        pictures = long_stream(leading=False, count=300, intra_at=(60, 150, 200, 250, 300, 600))
        assert self.restarts(tmp_path, pictures) == [3.125, 6.25, 12.5]

    def test_a_picture_that_is_not_an_i_picture_is_not_noted(self, tmp_path: Path) -> None:
        assert self.restarts(tmp_path, long_stream(leading=True, count=450)) == []

    def test_a_picture_with_a_slice_that_is_not_an_i_slice_is_not_noted(
        self, tmp_path: Path
    ) -> None:
        pictures = long_stream(leading=False, count=300, intra_at=(150, 300))
        at = next(n for n, picture in enumerate(pictures) if picture.poc == 16 + 150)
        pictures[at] = dataclasses.replace(
            pictures[at], kind="P", slices=2, kinds=("I", "P"), mixed_types=True
        )
        assert self.restarts(tmp_path, pictures) == [6.25]

    def test_an_idr_picture_ends_the_pictures_that_are_noted(self, tmp_path: Path) -> None:
        pictures = [*long_stream(leading=False, count=200, intra_at=(150,)), *with_idr()[10:]]
        assert self.restarts(tmp_path, pictures) == [3.125]


class TestTheWindowsThatAreSpreadOverTheVideo:
    def test_a_video_without_an_i_picture_has_none(self) -> None:
        assert _spread([], 30.0, 0.5) == []

    def test_each_place_takes_the_nearest_i_picture_and_a_window_starts_before_it(self) -> None:
        # the places that cut 15 seconds in five: 3, 6, 9 and 12
        assert _spread([3.5, 7.0, 13.0], 15.0, 0.5) == [3.0, 6.5, 12.5]

    def test_an_i_picture_that_is_the_nearest_to_two_places_is_one_window(self) -> None:
        assert _spread([5.0], 20.0, 0.5) == [4.5]

    def test_the_lead_is_taken_off_each_start(self) -> None:
        assert _spread([5.0, 15.0], 20.0, 1.25) == [3.75, 13.75]


class TestFirstDifference:
    PICTURES = [f"picture {n}" for n in range(40)]

    def test_the_same_pictures(self) -> None:
        assert _first_difference(self.PICTURES, list(self.PICTURES), 2) is None

    @pytest.mark.parametrize("shift", [1, 2, 3, 4])
    def test_pictures_that_were_left_out_stand_in_front_of_the_other_window(
        self, shift: int
    ) -> None:
        assert _first_difference(self.PICTURES, self.PICTURES[shift:], 4) is None

    def test_a_shift_that_is_more_than_the_pictures_that_were_left_out(self) -> None:
        assert _first_difference(self.PICTURES, self.PICTURES[5:], 4) is not None

    def test_the_new_window_may_hold_pictures_the_old_one_has_not(self) -> None:
        assert _first_difference(self.PICTURES[2:], self.PICTURES, 4) is None

    def test_a_picture_that_is_not_the_same(self) -> None:
        new = list(self.PICTURES[2:])
        new[10] = "another"
        assert _first_difference(self.PICTURES, new, 4) == 10

    def test_nothing_is_not_the_same_pictures(self) -> None:
        # nothing against pictures, and nothing against nothing (which is no proof of anything):
        # which windows are asked for, and which are left out, is for ``_verify`` to say
        assert _first_difference(self.PICTURES, [], 4) == 0
        assert _first_difference([], [], 4) == 0
        assert _first_difference([], self.PICTURES, 4) == 0

    @pytest.mark.parametrize("kept", [0, 5, 10])
    def test_a_window_that_stops_early_is_not_the_same_pictures(self, kept: int) -> None:
        # the decoder gave up: what it showed is the start of the pictures of the other window
        assert _first_difference(self.PICTURES, self.PICTURES[:kept], 4) is not None
        assert _first_difference(self.PICTURES[:kept], self.PICTURES, 4) is not None

    def test_a_window_that_stops_a_few_pictures_early_is_the_same_pictures(self) -> None:
        assert _first_difference(self.PICTURES, self.PICTURES[:-8], 4) is None
        assert _first_difference(self.PICTURES, self.PICTURES[:-9], 4) is not None

    def test_windows_that_have_too_few_pictures_in_common(self) -> None:
        # the two windows only share a few pictures: nothing says they are alike
        assert _first_difference(["a"] * 20 + self.PICTURES[:5], self.PICTURES, 2) is not None


def total_checks(tmp_path: Path, pictures: list[Pic]) -> int:
    """How many times ``check`` is called while the work is done, without a decoder."""
    folder = tmp_path / "count"
    folder.mkdir(parents=True)
    built = build(folder, pictures)
    calls: list[None] = []
    make_first_picture_idr(built.path, check=lambda: calls.append(None), ffmpeg=None)
    return len(calls)


class Stop(Exception):
    """What a ``check`` raises to stop the work."""


def stop_at(
    number: int, temporary: Path, error: type[BaseException] = Stop
) -> tuple[Callable[[], None], list[bool]]:
    """A ``check`` that raises ``error`` the ``number``-th time it is called, and what it saw each
    time: was the new clip there?
    """
    seen: list[bool] = []

    def check() -> None:
        seen.append(temporary.exists())
        if len(seen) == number:
            raise error

    return check, seen


class TestStoppingAndFailing:
    def test_the_work_asks_whether_to_go_on_at_every_picture(self, tmp_path: Path) -> None:
        assert total_checks(tmp_path / "a", open_gop()) == 10
        # up to the next IDR picture (the eleventh), then once more for each chunk that is copied
        assert total_checks(tmp_path / "b", with_idr()) == 11 + 1

    def test_a_stop_at_any_moment_leaves_the_clip_as_it_was(self, tmp_path: Path) -> None:
        pictures = with_idr()
        for number in range(1, total_checks(tmp_path, pictures) + 1):
            folder = tmp_path / f"stop{number}"
            folder.mkdir()
            built = build(folder, pictures)
            check, seen = stop_at(number, built.path.with_name(built.path.name + ".idr"))
            with pytest.raises(Stop):
                make_first_picture_idr(built.path, check=check, ffmpeg=None)
            assert len(seen) == number and all(seen)  # the new clip was there to be removed
            assert built.path.read_bytes() == built.before()
            assert leftovers(built.path) == []

    def test_an_interrupt_leaves_the_clip_as_it_was(self, tmp_path: Path) -> None:
        built = build(tmp_path, with_idr())
        check, _ = stop_at(5, built.path.with_name(built.path.name + ".idr"), KeyboardInterrupt)
        with pytest.raises(KeyboardInterrupt):
            make_first_picture_idr(built.path, check=check, ffmpeg=None)
        assert built.path.read_bytes() == built.before()
        assert leftovers(built.path) == []

    def test_a_stop_while_the_decoder_looks_leaves_the_clip_as_it_was(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        decoder = decode_with(monkeypatch)
        pictures = long_stream(leading=True)
        written = total_checks(tmp_path, pictures)
        folder = tmp_path / "run"
        folder.mkdir()
        built = build(folder, pictures)
        # the call after the first of the check of the new clip is made from the decoder's run
        check, seen = stop_at(written + 2, built.path.with_name(built.path.name + ".idr"))
        with pytest.raises(Stop):
            make_first_picture_idr(built.path, ffmpeg="ffmpeg", check=check)
        assert len(seen) == written + 2 and all(seen)
        assert decoder.calls == []  # stopped by the decoder's own call for a stop, before it ran
        assert built.path.read_bytes() == built.before()
        assert leftovers(built.path) == []

    def test_a_disk_that_fails_when_the_new_clip_takes_the_place_of_the_old_one(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        built = build(tmp_path, open_gop())

        def refuse(source: object, target: object) -> None:
            raise PermissionError("the clip is in use")

        monkeypatch.setattr(os, "replace", refuse)
        with pytest.raises(PermissionError):
            make_first_picture_idr(built.path, ffmpeg=None)
        assert built.path.read_bytes() == built.before()
        assert leftovers(built.path) == []

    def test_a_clip_that_is_not_there(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError):
            make_first_picture_idr(tmp_path / "nothing.m2ts", ffmpeg=None)
        assert list(tmp_path.iterdir()) == []


class TestProgress:
    @staticmethod
    def reports(built: Built, **options: Any) -> list[float]:
        values: list[float] = []
        make_first_picture_idr(built.path, progress=values.append, **options, ffmpeg=None)
        return values

    @pytest.mark.parametrize("pictures", [open_gop(), with_idr()], ids=["open GOP", "with an IDR"])
    def test_it_goes_forward_from_nothing_to_all(self, tmp_path: Path, pictures: list[Pic]) -> None:
        values = self.reports(build(tmp_path, pictures, audio_every=2))
        assert values == sorted(values)
        assert values[0] == 0.0 and values[-1] == 1.0
        assert all(0 <= value <= 1 for value in values)
        assert len(values) > 10 and values[-2] > 0.3  # it climbs with the clip

    def test_without_a_decoder_the_work_is_all_of_the_rewriting(self, tmp_path: Path) -> None:
        values = self.reports(build(tmp_path, with_idr()))
        assert values[-2] == 1.0  # the end of the clip was copied

    def test_what_the_decoder_does_is_the_last_tenth(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        decoder = decode_with(monkeypatch)
        seen: list[tuple[int, float]] = []
        built = build(tmp_path, long_stream(leading=True, **EVERY_75))
        make_first_picture_idr(
            built.path, ffmpeg="ffmpeg", progress=lambda v: seen.append((len(decoder.calls), v))
        )
        values = [value for _, value in seen]
        assert values == sorted(values)
        assert all(0 <= value <= 1 for value in values) and values[-1] == 1.0
        # before the decoder runs, nine tenths at most; then the windows, in the last tenth
        assert 0.8 < max(value for calls, value in seen if not calls) <= 0.9
        assert {0.9 <= value <= 1.0 for calls, value in seen if calls} == {True}
        assert [value for calls, value in seen if calls][-2] > 0.95
        # five windows of two runs of the decoder each: the work done is told before each window
        before_each = {calls: value for calls, value in seen if value >= 0.9 and calls < 10}
        assert before_each == pytest.approx({0: 0.9, 2: 0.92, 4: 0.94, 6: 0.96, 8: 0.98})

    def test_it_never_goes_back_when_the_end_of_the_clip_is_copied(self, tmp_path: Path) -> None:
        # a picture of several chunks (3 MiB): what the reading of the next one has gone through
        # is further than where the copy of that picture starts
        pictures = with_idr()
        pictures[10] = dataclasses.replace(pictures[10], data=bytes(range(256)) * 32_000)
        values = self.reports(build(tmp_path, pictures))
        assert values == sorted(values)
        assert values[-1] == 1.0


class TestTheQuickLook:
    def test_a_clip_that_can_be_made_is_not_in_the_way(self, tmp_path: Path) -> None:
        built = build(tmp_path, open_gop())
        assert first_picture_problem(built.path) is None
        assert built.path.read_bytes() == built.before()
        assert leftovers(built.path) == []

    def test_it_says_why_not(self, tmp_path: Path) -> None:
        built = build(tmp_path, [Pic("I", poc=0, idr=True), Pic("P", poc=2)])
        assert first_picture_problem(built.path) == "la première image est déjà une image IDR"

    def test_it_copies_nothing_when_an_idr_picture_comes_soon(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # the copy goes on from the next IDR picture to the end of the clip (25 GB, perhaps): a look
        # at the first pictures has nothing to copy, and what it holds in memory must stay small
        def forbidden(*_: object) -> None:
            raise AssertionError("the quick look copied the end of the clip")

        monkeypatch.setattr(idr_start._Output, "copy_from", forbidden)
        built = build(tmp_path, with_idr())
        assert first_picture_problem(built.path) is None
        assert built.path.read_bytes() == built.before()

    def test_it_judges_the_next_idr_picture_like_the_copy_does(self, tmp_path: Path) -> None:
        pictures = [*open_gop()[:1], Pic("I", poc=0, idr=True, idr_pic_id=0, sets=True)]
        built = build(tmp_path, pictures)
        problem = first_picture_problem(built.path)
        assert problem == "deux images IDR de suite portant le même identifiant"

    @pytest.mark.parametrize(
        ("number", "limit", "seen"),
        [(64, None, True), (65, None, False), (30, 29, False), (30, 30, True), (30, 31, True)],
    )
    def test_it_looks_at_the_first_pictures_only(
        self, tmp_path: Path, number: int, limit: int | None, seen: bool
    ) -> None:
        # the picture ``number`` (counted from 1) has a frame_num that is not the one that follows
        pictures = [FIRST, *[Pic("P", poc=16 + 2 * k) for k in range(1, 70)]]
        pictures[number - 1] = Pic("P", poc=16 + 2 * (number - 1), frame_num=(5 + number + 1) % 16)
        built = build(tmp_path, pictures)
        problem = first_picture_problem(built.path, **({"pictures": limit} if limit else {}))
        assert problem == (
            f"image {number} : trou dans la numérotation des images" if seen else None
        )
        with pytest.raises(IdrStartRefused, match=f"image {number} : trou dans la numérotation"):
            make_first_picture_idr(built.path, ffmpeg=None)
        assert built.path.read_bytes() == built.before()
