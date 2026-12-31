"""The PGS tracks that the disc copies, with their time offset (``BdmvkitWriter._own_subtitles``):
one read of the video for all of them, one stream written for each stream and offset that the
tracks ask for, named as it has always been when there is no offset.

ffmpeg is a stand-in that writes the ``.sup`` files that the command asks for; the streams are
those of ``write_pgs`` and the judge of what comes out is ``bdmvkit.pgs``.
"""

from __future__ import annotations

import dataclasses
import re
import struct
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.backend import WriteOptions
from bdstyler.bdmv.bdmvkit_writer import (
    BdmvkitWriter,
    _clip_subtitle,
    _ClipJob,
    _ClipSubtitle,
    _ClipTrack,
)
from bdstyler.bdmv.pgs import Display, write_pgs
from bdstyler.bdmv.pgs_offset import lost_note
from bdstyler.bdmv.plan import SubtitlePlan, SubtitleSource, TitlePlan
from bdstyler.encoders.ffmpeg import FfmpegError
from bdstyler.encoders.ffprobe import DEEP_PROBE, FileStarts
from bdstyler.models import MediaInfo
from bdstyler.tasks import BackendError, TaskContext

from .test_pgs import block
from .writer_support import Prepared, media, real_clip_command

kit = pytest.importorskip("bdmvkit.pgs")

DISPLAYS = (
    Display(1.0, 2.0, block(40, 20)),
    Display(3.0, 4.0, block(40, 20)),
    Display(5.0, 6.0, block(40, 20)),
)
FILM = Path("film.mkv")


class Ffmpeg:
    """Stands in for ``run_ffmpeg``: writes the ``.sup`` file that each ``-map 0:N`` asks for
    (not the streams of the clip, copied to nothing by the same command)."""

    def __init__(self, tmp_path: Path, streams: dict[int, tuple[Display, ...]]) -> None:
        self.calls: list[list[str]] = []
        self.sources: dict[int, bytes] = {}
        for index, displays in streams.items():
            path = tmp_path / f"source{index}.sup"
            write_pgs(path, displays)
            self.sources[index] = path.read_bytes()

    def __call__(self, command: list[str], **_: Any) -> None:
        self.calls.append(command)
        for k, part in enumerate(command):
            if part == "-map" and command[k + 6 : k + 8] == ["-f", "sup"]:
                Path(command[k + 8]).write_bytes(self.sources[int(command[k + 1].split(":")[1])])


@pytest.fixture
def ffmpeg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Ffmpeg:
    fake = Ffmpeg(tmp_path, {3: DISPLAYS, 4: DISPLAYS[:1]})
    monkeypatch.setattr(bdmvkit_writer, "run_ffmpeg", fake)
    return fake


def job(*tracks: tuple[int | None, int], duration: float = 60.0) -> tuple[Any, _ClipJob]:
    """A movie whose tracks are (stream of the video, offset in ms), a stream of ``None`` being a
    track that is already a produced ``.sup`` file."""
    subtitles = tuple(
        SubtitlePlan(
            source=SubtitleSource.PGS if stream is not None else SubtitleSource.FILE,
            language="fre",
            stream_index=stream,
            offset_ms=offset,
        )
        for stream, offset in tracks
    )
    title = TitlePlan(
        number=1,
        source_id="t1",
        name="Film",
        source=FILM,
        chapters=(0.0,),
        audio=(),
        subtitles=subtitles,
        duration_s=duration,
    )
    clip = tuple(
        _ClipSubtitle(stream=stream, offset_ms=offset)
        if stream is not None
        else _ClipSubtitle(sup=Path("t01_s01.sup"))
        for stream, offset in tracks
    )
    plan = SimpleNamespace(frame_size=(1920, 1080), titles=[title])
    return plan, _ClipJob(
        title=title, video_stream=0, tracks=(), duration_s=duration, subtitles=clip
    )


def own_all(tmp_path: Path, plan: Any, clip: _ClipJob) -> Any:
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    return BdmvkitWriter()._own_subtitles("ffmpeg", plan, clip, work, TaskContext(), 0.0)


def own(tmp_path: Path, plan: Any, clip: _ClipJob) -> tuple[_ClipJob, list[str]]:
    found = own_all(tmp_path, plan, clip)
    return found.job, found.lost


def moved(sup: bytes, seconds: float) -> bytes:
    """``sup`` with its times moved by ``seconds``, as ffmpeg writes them from another zero: one
    before 0 as 2**32 ticks minus itself."""
    data, at, ticks = bytearray(sup), 0, round(seconds * 90_000)
    while at < len(data):
        times = struct.unpack_from(">II", data, at + 2)
        struct.pack_into(">II", data, at + 2, *((time + ticks) % (1 << 32) for time in times))
        at += 13 + struct.unpack_from(">H", data, at + 11)[0]
    return bytes(data)


def screens_of(path: Path) -> list[float]:
    return [
        round(pts / 90_000, 3) for pts, pictures, _ in kit.decode(path.read_bytes()) if pictures
    ]


class TestOneStreamOneRead:
    def test_two_tracks_of_a_stream_are_one_read_of_the_video(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        plan, clip = job((3, 0), (3, 1500), (4, -500))
        own(tmp_path, plan, clip)
        (command,) = ffmpeg.calls
        assert [command[k + 1] for k, part in enumerate(command) if part == "-map"] == [
            "0:0",  # the picture of the clip, so that the times are its own
            "0:3",
            "0:4",
        ]

    def test_a_job_without_a_copied_track_is_given_back_as_it_is_and_reads_nothing(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        plan, clip = job((None, 0))
        result, notes = own(tmp_path, plan, clip)
        assert result is clip and notes == []
        assert ffmpeg.calls == []


class TestOneFileForEachStreamAndOffset:
    def test_a_track_that_is_not_shifted_keeps_the_name_it_has_always_had(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        plan, clip = job((3, 0))
        result, _ = own(tmp_path, plan, clip)
        assert [s.sup for s in result.subtitles] == [tmp_path / "work" / "title01-pgs3.sup"]
        assert all(s.stream is None for s in result.subtitles)

    def test_the_tracks_of_a_stream_with_two_offsets_have_two_files(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        plan, clip = job((3, 0), (3, 1500), (3, -1000), (4, 1500))
        result, _ = own(tmp_path, plan, clip)
        names = [s.sup.name for s in result.subtitles if s.sup is not None]
        assert names == [
            "title01-pgs3.sup",
            "title01-pgs3-p1500.sup",
            "title01-pgs3-m1000.sup",
            "title01-pgs4-p1500.sup",
        ]
        assert len(set(names)) == 4  # the name of one track is never the name of another

    def test_two_tracks_that_ask_for_the_same_thing_share_a_file(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        plan, clip = job((3, 500), (3, 500))
        result, _ = own(tmp_path, plan, clip)
        assert result.subtitles[0].sup == result.subtitles[1].sup

    def test_each_file_has_the_screens_at_the_time_of_its_own_offset(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        plan, clip = job((3, 0), (3, 1500), (3, -1000))
        result, _ = own(tmp_path, plan, clip)
        files = [s.sup for s in result.subtitles]
        assert [screens_of(path) for path in files if path is not None] == [
            [1.0, 3.0, 5.0],
            [2.5, 4.5, 6.5],
            [0.0, 2.0, 4.0],
        ]

    def test_a_track_that_is_already_a_stream_stays_what_it_is(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        plan, clip = job((None, 0), (3, 250))
        result, _ = own(tmp_path, plan, clip)
        assert result.subtitles[0] == clip.subtitles[0]
        assert result.subtitles[1].sup is not None

    def test_the_streams_taken_out_of_the_video_are_removed(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        plan, clip = job((3, 0), (3, 1500), (4, 0))
        own(tmp_path, plan, clip)
        left = sorted(path.name for path in (tmp_path / "work").iterdir())
        assert not any("source" in name for name in left)
        assert len(left) == 3


class TestWhatTheOffsetTakesOutOfTheVideo:
    def test_the_screens_that_fall_before_zero_are_said(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        plan, clip = job((3, 0), (3, -2000))
        result, notes = own(tmp_path, plan, clip)
        assert notes == [lost_note(1, 2, "fre", -2000, 1)]
        sup = result.subtitles[1].sup
        assert sup is not None and screens_of(sup) == [1.0, 3.0]

    def test_the_screens_pushed_past_the_end_are_said(self, tmp_path: Path, ffmpeg: Ffmpeg) -> None:
        plan, clip = job((3, 2000), duration=6.0)
        _, notes = own(tmp_path, plan, clip)
        assert notes == [lost_note(1, 1, "fre", 2000, 1)]

    def test_the_note_names_the_track_by_its_number_on_the_disc(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        plan, clip = job((None, 0), (3, 0), (3, -5000))
        _, notes = own(tmp_path, plan, clip)
        (note,) = notes
        assert "piste 3 (fre)" in note and re.search(r"2 écrans", note)  # 1.0 and 3.0 s: gone

    def test_a_track_that_is_not_shifted_says_nothing_even_with_screens_past_the_end(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        plan, clip = job((3, 0), duration=2.5)
        _, notes = own(tmp_path, plan, clip)
        assert notes == []

    def test_a_shifted_track_that_loses_nothing_says_nothing(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        plan, clip = job((3, 100), (4, -200))
        _, notes = own(tmp_path, plan, clip)
        assert notes == []


class TestTheClockOfTheClip:
    """A transport stream: ffmpeg counts the times of the extraction from the earliest stream that
    it reads, never before the start of the file (``_ClipJob.starts``)."""

    def test_subtitles_that_start_just_before_the_picture_are_moved_back(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        plan, clip = job((3, 0), (3, 1000))
        # the track starts half a second before the picture: the file starts with it
        clip = dataclasses.replace(
            clip,
            tracks=(SimpleNamespace(stream=1),),
            starts=FileStarts(1.5, {0: 2.0, 1: 2.5, 3: 1.5}),
        )
        result, notes = own(tmp_path, plan, clip)
        files = [s.sup for s in result.subtitles]
        assert [screens_of(path) for path in files if path is not None] == [
            [0.5, 2.5, 4.5],  # 1, 3 and 5 s of the extraction, half a second earlier
            [1.5, 3.5, 5.5],
        ]
        assert notes == []  # what the clock takes out of the clip is not lost by an offset

    @pytest.mark.parametrize("zero", [0.0, 2.0], ids=["ffmpeg-7.1", "ffmpeg-9"])
    def test_a_track_that_starts_long_before_the_picture_keeps_its_place(
        self, tmp_path: Path, ffmpeg: Ffmpeg, zero: float
    ) -> None:
        """The track starts 2 s before the picture, so the file starts with its picture: ffmpeg
        up to 7.1 counts the extraction from the track, later versions from the picture."""
        plan, clip = job((3, 0))
        ffmpeg.sources[3] = moved(ffmpeg.sources[3], -zero)  # its opening: the start of the track
        clip = dataclasses.replace(
            clip, tracks=(SimpleNamespace(stream=1),), starts=FileStarts(2.0, {0: 2.0, 3: 0.0})
        )
        result, _ = own(tmp_path, plan, clip)
        assert screens_of(result.subtitles[0].sup) == [1.0, 3.0]  # type: ignore[arg-type]
        assert len(ffmpeg.calls) == 1

    def test_a_packet_that_ffmpeg_moved_by_a_jump_of_the_clock_says_nothing(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        """Two files put end to end: the second brings the track, with lower times than the
        first, and ffmpeg moves its packets onto the clock of the first."""
        plan, clip = job((3, 0))
        ffmpeg.sources[3] = moved(ffmpeg.sources[3], 10.0)
        clip = dataclasses.replace(
            clip,
            tracks=(SimpleNamespace(stream=1),),
            starts=FileStarts(20.0, {0: 20.0, 1: 20.0, 3: 2.0}),
        )
        result, _ = own(tmp_path, plan, clip)
        assert screens_of(result.subtitles[0].sup) == [11.0, 13.0, 15.0]  # type: ignore[arg-type]

    def test_a_track_more_than_10_s_before_the_picture_is_read_again_alone(
        self, tmp_path: Path, ffmpeg: Ffmpeg, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """ffmpeg up to 7.1, which counts from the track, takes the picture for a jump of the
        clock: it moves it back, and the subtitles after it. Alone, they keep their times."""
        plan, clip = job((3, 0))
        screen = block(40, 20)
        written = {}
        for name, start in (("alone", 13.0), ("moved", 2.0)):
            path = tmp_path / f"{name}.sup"
            write_pgs(
                path, [Display(start, start + 1, screen), Display(start + 2, start + 3, screen)]
            )
            written[name] = path.read_bytes()

        def with_or_without_the_picture(command: list[str], **kwargs: Any) -> None:
            ffmpeg.sources[3] = written["moved" if "null" in command else "alone"]
            ffmpeg(command, **kwargs)

        monkeypatch.setattr(bdmvkit_writer, "run_ffmpeg", with_or_without_the_picture)
        clip = dataclasses.replace(
            clip,
            tracks=(SimpleNamespace(stream=1),),
            starts=FileStarts(15.0, {0: 15.0, 1: 15.0, 3: 4.0}),
        )
        result, _ = own(tmp_path, plan, clip)
        assert ["null" in command for command in ffmpeg.calls] == [True, False]
        assert screens_of(result.subtitles[0].sup) == [2.0, 4.0]  # type: ignore[arg-type]

    def test_a_sound_not_taken_does_not_hide_the_jump(
        self, tmp_path: Path, ffmpeg: Ffmpeg, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A sound that the title does not take starts the file at 4 s: ffmpeg measures its jump
        from the picture, at 15 s, not from there, and the track at 4.5 s is read again alone."""
        plan, clip = job((3, 0))
        screen = block(40, 20)
        written = {}
        for name, start in (("alone", 12.5), ("moved", 2.0)):
            path = tmp_path / f"{name}.sup"
            write_pgs(
                path, [Display(start, start + 1, screen), Display(start + 2, start + 3, screen)]
            )
            written[name] = path.read_bytes()

        def with_or_without_the_picture(command: list[str], **kwargs: Any) -> None:
            ffmpeg.sources[3] = written["moved" if "null" in command else "alone"]
            ffmpeg(command, **kwargs)

        monkeypatch.setattr(bdmvkit_writer, "run_ffmpeg", with_or_without_the_picture)
        clip = dataclasses.replace(
            clip,
            tracks=(SimpleNamespace(stream=1),),
            starts=FileStarts(4.0, {0: 15.0, 1: 15.0, 2: 4.0, 3: 4.5}),
        )
        result, _ = own(tmp_path, plan, clip)
        assert ["null" in command for command in ffmpeg.calls] == [True, False]
        assert screens_of(result.subtitles[0].sup) == [2.0, 4.0]  # type: ignore[arg-type]

    def test_a_track_that_the_analysis_did_not_reach_is_not_read_for_the_zero(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        plan, clip = job((3, 0))
        ffmpeg.sources[3] = moved(ffmpeg.sources[3], 10.0)  # its first packet is far in the file
        # it starts with the file, up to the rounding of the two times
        clip = dataclasses.replace(
            clip,
            tracks=(SimpleNamespace(stream=1),),
            starts=FileStarts(2.0, {0: 2.0, 3: 1.999999}),
        )
        result, _ = own(tmp_path, plan, clip)
        assert screens_of(result.subtitles[0].sup) == [11.0, 13.0, 15.0]  # type: ignore[arg-type]

    def test_the_subtitles_alone_are_moved_later(
        self, tmp_path: Path, ffmpeg: Ffmpeg, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def refuses_the_clip(command: list[str], **kwargs: Any) -> None:
            if "null" in command:
                raise FfmpegError("sample rate not set")
            ffmpeg(command, **kwargs)

        monkeypatch.setattr(bdmvkit_writer, "run_ffmpeg", refuses_the_clip)
        monkeypatch.setattr(bdmvkit_writer, "sounds_of_unknown_rate", lambda _: frozenset())
        plan, clip = job((3, 0))
        clip = dataclasses.replace(
            clip,
            tracks=(SimpleNamespace(stream=1),),
            starts=FileStarts(0.5, {0: 0.5, 1: 0.5, 3: 2.5}),
        )
        result, _ = own(tmp_path, plan, clip)
        assert screens_of(result.subtitles[0].sup) == [3.0, 5.0, 7.0]  # type: ignore[arg-type]

    def test_the_extraction_reads_a_late_sound_as_the_clip_does(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        plan, clip = job((3, 0))
        own(tmp_path, plan, dataclasses.replace(clip, probing=DEEP_PROBE))
        (command,) = ffmpeg.calls
        assert command[6:12] == [*DEEP_PROBE, "-i", str(FILM)]

    def test_only_a_transport_or_program_stream_is_asked_for_its_starts(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        found = FileStarts(1.4, {0: 1.4})
        monkeypatch.setattr(bdmvkit_writer, "file_starts", lambda source: found)
        writer = BdmvkitWriter()
        containers = (("mpegts", found), ("matroska,webm", FileStarts()), (None, FileStarts()))
        for container, expected in containers:
            info = MediaInfo(path=FILM, container=container)
            assert writer._starts(FILM, info) == expected


class TestACopyWhosePictureComesLate:
    """A copy starts its playlist on its first picture: a player drops what is timed before it."""

    @pytest.fixture(autouse=True)
    def no_lead(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """The video of the file starts on a key picture: ffprobe is not asked."""
        monkeypatch.setattr(bdmvkit_writer, "key_lead_s", lambda *_: 0.0)

    def copy_of(
        self, *tracks: tuple[int, int], picture_s: float = 1.5, **changes: Any
    ) -> tuple[Any, _ClipJob]:
        plan, clip = job(*tracks)
        sound = (SimpleNamespace(stream=1),)  # the clip starts with it, the picture after
        return plan, dataclasses.replace(
            clip, copy=True, picture_s=picture_s, tracks=sound, **changes
        )

    def test_its_files_are_timed_from_its_first_picture(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        plan, clip = self.copy_of((3, 0))
        found = own_all(tmp_path, plan, clip)
        (track,) = found.job.subtitles
        assert track.sup == tmp_path / "work" / "title01-pgs3.sup"  # for an encoding, if refused
        assert track.copy_sup == tmp_path / "work" / "title01-pgs3-copy.sup"
        assert screens_of(track.sup) == [1.0, 3.0, 5.0]
        assert screens_of(track.copy_sup) == [1.5, 3.0, 5.0]  # the screen on at its first one
        assert found.lost == found.lost_if_copied == []

    def test_the_screens_that_the_offset_takes_before_it_are_told_of_the_copy_alone(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        plan, clip = self.copy_of((3, -1000))  # the first screen, from 0 to 1 s
        found = own_all(tmp_path, plan, clip)
        assert found.lost == []
        assert found.lost_if_copied == [lost_note(1, 1, "fre", -1000, 1)]

    @pytest.mark.parametrize(("copy", "picture_s"), [(False, 1.5), (True, 0.0)])
    def test_an_encoding_or_a_picture_that_is_not_late_has_one_file(
        self, tmp_path: Path, ffmpeg: Ffmpeg, copy: bool, picture_s: float
    ) -> None:
        plan, clip = self.copy_of((3, 0), picture_s=picture_s)
        found = own_all(tmp_path, plan, dataclasses.replace(clip, copy=copy))
        assert [track.copy_sup for track in found.job.subtitles] == [None]

    def test_a_video_cut_between_key_pictures_starts_on_the_next(
        self, tmp_path: Path, ffmpeg: Ffmpeg, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        asked: list[tuple[Path, int]] = []

        def key_lead_s(path: Path, stream: int) -> float:
            asked.append((path, stream))
            return 1.0

        monkeypatch.setattr(bdmvkit_writer, "key_lead_s", key_lead_s)
        plan, clip = self.copy_of((3, 0), picture_s=0.5)
        found = own_all(tmp_path, plan, clip)
        assert asked == [(FILM, 0)]
        assert screens_of(found.job.subtitles[0].copy_sup) == [1.5, 3.0, 5.0]

    def test_a_first_key_picture_that_is_not_found_changes_nothing(
        self, tmp_path: Path, ffmpeg: Ffmpeg, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(bdmvkit_writer, "key_lead_s", lambda *_: None)
        plan, clip = self.copy_of((3, 0))
        found = own_all(tmp_path, plan, clip)
        assert screens_of(found.job.subtitles[0].copy_sup) == [1.5, 3.0, 5.0]

    def test_the_tracks_that_bdstyler_made_have_a_file_of_the_copy_too(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        drawn = tmp_path / "t01_s01.sup"
        write_pgs(drawn, DISPLAYS)
        plan, clip = self.copy_of((None, 0))
        found = own_all(
            tmp_path, plan, dataclasses.replace(clip, subtitles=(_ClipSubtitle(sup=drawn),))
        )
        (track,) = found.job.subtitles
        assert track.sup == drawn  # what the encoding takes, if the copy is refused
        assert track.copy_sup == tmp_path / "work" / "title01-sub1-copy.sup"
        assert screens_of(track.copy_sup) == [1.5, 3.0, 5.0]
        assert ffmpeg.calls == []  # no track of the video to read
        assert found.lost == found.lost_if_copied == []

    @pytest.mark.parametrize(("offset", "count"), [(-1000, 1), (-400, 0), (1000, 0)])
    def test_a_drawn_track_tells_what_its_offset_took_before_the_picture(
        self, tmp_path: Path, ffmpeg: Ffmpeg, offset: int, count: int
    ) -> None:
        drawn = tmp_path / "t01_s01.sup"
        write_pgs(drawn, DISPLAYS)  # as drawn, the offset already in its times
        plan, clip = self.copy_of((None, offset), picture_s=2.5)
        found = own_all(
            tmp_path, plan, dataclasses.replace(clip, subtitles=(_ClipSubtitle(sup=drawn),))
        )
        assert found.lost == []  # the draw of the track told what it left out itself
        note = [lost_note(1, 1, "fre", offset, count)] if count else []
        assert found.lost_if_copied == note

    def test_the_clip_of_a_copy_takes_its_files_and_that_of_an_encoding_the_others(
        self, tmp_path: Path, ffmpeg: Ffmpeg
    ) -> None:
        plan, clip = self.copy_of((3, 0))
        track = own_all(tmp_path, plan, clip).job.subtitles[0]
        for copy, expected in ((True, track.copy_sup), (False, track.sup)):
            command = real_clip_command((_ClipTrack(1, "ac3", 2),), subtitles=(track,), copy=copy)
            assert str(expected) in command


class TestFailures:
    def test_a_video_whose_streams_cannot_be_read_is_a_failure_with_the_reason(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def broken(command: list[str], **_: Any) -> None:
            raise FfmpegError("pas de flux")

        monkeypatch.setattr(bdmvkit_writer, "run_ffmpeg", broken)
        plan, clip = job((3, 1500))
        with pytest.raises(BackendError, match="n'ont pas pu être extraits"):
            own(tmp_path, plan, clip)

    def test_a_sound_that_ffmpeg_cannot_copy_is_decoded_in_a_second_read(
        self, tmp_path: Path, ffmpeg: Ffmpeg, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A sound that starts late has no sample rate that ffmpeg finds: it refuses to copy
        it, even to nothing. Decoded, it counts as in the clip."""

        def refuses_to_copy_it(command: list[str], **kwargs: Any) -> None:
            if "0:2" in command[: command.index("copy")]:
                ffmpeg.calls.append(command)
                raise FfmpegError("sample rate not set")
            ffmpeg(command, **kwargs)

        monkeypatch.setattr(bdmvkit_writer, "run_ffmpeg", refuses_to_copy_it)
        monkeypatch.setattr(bdmvkit_writer, "sounds_of_unknown_rate", lambda _: frozenset({2}))
        plan, clip = job((3, 0))
        sounds = (SimpleNamespace(stream=1), SimpleNamespace(stream=2))
        own(tmp_path, plan, dataclasses.replace(clip, tracks=sounds))
        _, second = ffmpeg.calls
        assert second[second.index("-map") : -1] == [
            "-map", "0:0", "-map", "0:1", "-c", "copy", "-f", "null", "-",
            "-map", "0:2", "-f", "null", "-",
            "-map", "0:3", "-c:s", "copy", "-avoid_negative_ts", "disabled", "-f", "sup",
        ]  # fmt: skip

    def test_a_sound_that_cannot_be_decoded_either_is_left_out(
        self, tmp_path: Path, ffmpeg: Ffmpeg, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A sound with no packet at all, such as the empty AC-3 core that ffmpeg reports
        beside a TrueHD without one."""

        def refuses_the_empty_sound(command: list[str], **kwargs: Any) -> None:
            if "0:2" in command:
                ffmpeg.calls.append(command)
                raise FfmpegError("sample rate not set")
            ffmpeg(command, **kwargs)

        monkeypatch.setattr(bdmvkit_writer, "run_ffmpeg", refuses_the_empty_sound)
        monkeypatch.setattr(bdmvkit_writer, "sounds_of_unknown_rate", lambda _: frozenset({2}))
        plan, clip = job((3, 0))
        sounds = (SimpleNamespace(stream=1), SimpleNamespace(stream=2))
        own(tmp_path, plan, dataclasses.replace(clip, tracks=sounds))
        assert [
            [command[k + 1] for k, part in enumerate(command) if part == "-map"]
            for command in ffmpeg.calls
        ] == [["0:0", "0:1", "0:2", "0:3"]] * 2 + [["0:0", "0:1", "0:3"]]

    @pytest.mark.parametrize(
        ("late", "reads"),
        [
            ({7}, [["0:0", "0:1", "0:3"], ["0:3"]]),  # no sound of the clip is late
            ({1}, [["0:0", "0:1", "0:3"]] * 2 + [["0:0", "0:3"], ["0:3"]]),
        ],
    )
    def test_the_subtitles_alone_are_the_last_resort(
        self,
        tmp_path: Path,
        ffmpeg: Ffmpeg,
        monkeypatch: pytest.MonkeyPatch,
        late: set[int],
        reads: list[list[str]],
    ) -> None:
        """A read that no sound can make fail, as before the streams of the clip were taken with
        the subtitles."""

        def refuses_the_clip(command: list[str], **kwargs: Any) -> None:
            if "null" in command:
                ffmpeg.calls.append(command)
                raise FfmpegError("sample rate not set")
            ffmpeg(command, **kwargs)

        monkeypatch.setattr(bdmvkit_writer, "run_ffmpeg", refuses_the_clip)
        monkeypatch.setattr(bdmvkit_writer, "sounds_of_unknown_rate", lambda _: frozenset(late))
        plan, clip = job((3, 0))
        own(tmp_path, plan, dataclasses.replace(clip, tracks=(SimpleNamespace(stream=1),)))
        assert [
            [command[k + 1] for k, part in enumerate(command) if part == "-map"]
            for command in ffmpeg.calls
        ] == reads

    def test_a_stream_that_is_not_pgs_is_refused_with_its_number(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def junk(command: list[str], **_: Any) -> None:
            for k, part in enumerate(command):
                if part == "-map" and command[k + 6 : k + 8] == ["-f", "sup"]:
                    Path(command[k + 8]).write_bytes(b"not pgs")

        monkeypatch.setattr(bdmvkit_writer, "run_ffmpeg", junk)
        plan, clip = job((3, 1500))
        with pytest.raises(BackendError, match="flux 3"):
            own(tmp_path, plan, clip)


class TestThroughTheWholeWriting:
    """What ``write()`` does with the copied tracks of a movie that are shifted: the streams of the
    source are read once, each track has the file of its own offset in the clip, and what an
    offset took out of the video is in the warnings of the result."""

    def plan(self, prepared: Prepared, *tracks: tuple[int, int]) -> Any:
        film, bonus = prepared.plan.titles
        subtitles = tuple(
            SubtitlePlan(
                source=SubtitleSource.PGS, language="eng", stream_index=stream, offset_ms=offset
            )
            for stream, offset in tracks
        )
        film = dataclasses.replace(film, subtitles=subtitles)
        return dataclasses.replace(prepared.plan, titles=(film, bonus))

    def write(
        self, fake_kit: Any, prepared: Prepared, tmp_path: Path, *tracks: tuple[int, int]
    ) -> tuple[Any, Path]:
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), pgs=(5, 6))
        source = tmp_path / "source.sup"
        write_pgs(source, DISPLAYS)
        fake_kit.extracted = source.read_bytes()
        work = tmp_path / "travail"
        result = BdmvkitWriter().write(
            self.plan(prepared, *tracks),
            prepared.assets,
            prepared.out,
            options=WriteOptions(work_dir=work, keep_work_dir=True),
        )
        return result, work

    def test_a_track_that_is_not_shifted_is_muxed_from_the_file_it_always_had(
        self, fake_kit: Any, prepared: Prepared, tmp_path: Path
    ) -> None:
        _, work = self.write(fake_kit, prepared, tmp_path, (5, 0))
        command = fake_kit.encodes[0]["command"]
        inputs = [Path(command[k + 1]).name for k, arg in enumerate(command) if arg == "-i"]
        assert inputs == ["film.mkv", "title01-pgs5.sup"]
        assert screens_of(work / "title01-pgs5.sup") == [1.0, 3.0, 5.0]

    def test_each_track_is_muxed_from_the_file_of_its_own_offset(
        self, fake_kit: Any, prepared: Prepared, tmp_path: Path
    ) -> None:
        _, work = self.write(fake_kit, prepared, tmp_path, (5, 1500), (5, 0), (6, -1000))
        (extraction,) = fake_kit.extractions  # a read for the two streams
        assert [extraction[k + 1] for k, arg in enumerate(extraction) if arg == "-map"] == [
            "0:0",  # the picture and the sound of the clip
            "0:2",
            "0:5",
            "0:6",
        ]
        command = fake_kit.encodes[0]["command"]
        inputs = [Path(command[k + 1]).name for k, arg in enumerate(command) if arg == "-i"]
        assert inputs == [
            "film.mkv",
            "title01-pgs5-p1500.sup",
            "title01-pgs5.sup",
            "title01-pgs6-m1000.sup",
        ]
        assert screens_of(work / "title01-pgs5-p1500.sup") == [2.5, 4.5, 6.5]
        assert screens_of(work / "title01-pgs5.sup") == [1.0, 3.0, 5.0]
        assert screens_of(work / "title01-pgs6-m1000.sup") == [0.0, 2.0, 4.0]

    def test_what_an_offset_takes_out_of_the_video_is_in_the_warnings_of_the_result(
        self, fake_kit: Any, prepared: Prepared, tmp_path: Path
    ) -> None:
        result, _ = self.write(fake_kit, prepared, tmp_path, (5, 0), (5, -2000))
        assert list(result.warnings).count(lost_note(1, 2, "eng", -2000, 1)) == 1
        assert not any("décalage" in warning for warning in lost_free(result))

    def test_a_disc_without_an_offset_has_no_such_warning(
        self, fake_kit: Any, prepared: Prepared, tmp_path: Path
    ) -> None:
        result, _ = self.write(fake_kit, prepared, tmp_path, (5, 0), (6, 0))
        assert not any("décalage" in warning for warning in result.warnings)

    def test_the_offset_of_the_plan_reaches_the_track_of_the_clip(self, prepared: Prepared) -> None:
        film = prepared.plan.titles[0]
        info = media(Path("film.mkv"), pgs=(5,))
        track = SubtitlePlan(source=SubtitleSource.PGS, stream_index=5, offset_ms=-1500)
        assert _clip_subtitle(film, track, info, prepared.assets) == _ClipSubtitle(
            stream=5, offset_ms=-1500
        )
        produced = SubtitlePlan(source=SubtitleSource.FILE, asset="subtitles/a.sup", offset_ms=40)
        assert _clip_subtitle(film, produced, info, prepared.assets).offset_ms == 0  # not a stream


def lost_free(result: Any) -> list[str]:
    """The warnings of ``result`` that are not the note about the screen that the offset took."""
    return [each for each in result.warnings if "repoussé" not in each]
