"""Picture subtitles end to end with the real tools (since 1.5.0, EXPERIMENTAL): a short disc whose
movie carries a ``dvd_subtitle`` track (the VobSub of a DVD), compiled with no text renderer, and
the ``.sup`` stream that reached the clip read back.

The movie (8 s, a flat dark picture, a tone) is made here; its picture track is a real stream that
**ffmpeg's own dvdsub encoder** made from four cues of this repository (yellow and cyan, one at the
top of the picture): no real DVD was available, so what is tested is the conversion of such a
stream, not of what a disc or a broadcast would hold (forced subpictures, several regions,
display definitions and subpictures with no end may differ). The disc is compiled through
``core.pipeline`` (draft) **without** ``render_subtitles``: a project of picture tracks only has
nothing to draw. Three movies are compiled:

* **16:9**: a 1920x1080 picture, a 720x480 track: its canvas is stretched over the whole frame;
* **4:3**: a 720x480 picture whose pixels are 8:9 wide (a 4:3 DVD): the picture is 1440x1080 in
  the middle of the frame and the track is stretched over it, not over the frame;
* **a DVD file**: a VOB whose picture starts at 0.533 s and whose first subtitle comes a second
  after it: the cues must come at their times on the clock of the clip;
* **the 16:9 movie again with the track delayed (+1000 ms) and flagged as forced, then advanced
  (-2000 ms)**: the displays move by that much, the one that the advance pushes across the start of
  the video begins at 0, and every object of a forced track carries the forced flag (a track that
  is not forced, none).

The stream is taken out of the finished clip by ffmpeg and read by ``bdmvkit.pgs.decode``, the
judge of ``diagnostics`` reads the disc against its plan, and **ffmpeg's decoder** shows each cue
at its time and nothing between them. None of this says what a player does with a picture that is
scaled up from 480 lines and has up to 254 colors: none was tried (``docs/QUALIFICATION.md``,
sheet P).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Final

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.pes_check import pes_stamps, unbounded_pes
from bdstyler.bdmv.pgs import MIN_GAP_S
from bdstyler.bdmv.plan import SubtitleSource
from bdstyler.bdmv.subtitle_bitmap import SUBTITLE_CONVERTED
from bdstyler.core import media_import
from bdstyler.core.pipeline import (
    CompileJob,
    CompileReport,
    CompileSettings,
    Outcome,
    execute,
    prepare,
)
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.models import Action, ActionKind, Button, Project, Rect

from ..bdmv.pgs_bitmap_support import to_rgb
from ..bdmv.pgs_flags_support import FORCED, compositions
from ..encoders.bitmap_stream_support import BitmapStreams, Cue
from .subtitle_support import FFMPEG, FFPROBE, changed, pgs_stream, run

kit = pytest.importorskip("bdmvkit.pgs")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not (FFMPEG and FFPROBE), reason="ffmpeg and ffprobe required"),
]

YELLOW, CYAN = (255, 255, 0), (0, 255, 255)
#: Four cues of two colors, the second at the top of the picture (``{\an8}``).
CUES: Final[tuple[Cue, ...]] = (
    (1.0, 2.5, "Bonjour", YELLOW),
    (3.0, 4.5, "{\\an8}En haut", CYAN),
    (5.0, 6.0, "Deuxième réplique", YELLOW),
    (6.5, 7.5, "Fin", CYAN),
)
#: Where ffmpeg's decoder shows a cue (in the middle of each), and where it shows nothing.
SHOWN = (1.75, 3.75, 5.5, 7.0)
HIDDEN = (0.5, 2.75, 4.75, 6.25, 7.75)
#: The pixels that a cue changes in ffmpeg's picture of 192x108: the words are short, so a few dozen
#: (16 to 165 measured), where the picture between the cues is not changed at all.
SEEN = 8
#: A DVD counts the length of a cue in units of 11.4 ms: the ends come up to that much early.
TOLERANCE_S = 0.03
FRAME = (1920, 1080)
#: The picture of a 4:3 DVD on that frame: 1440 wide, in the middle (the "pillarbox").
PILLARBOX = (240, 0, 1680, 1080)
FIRST_PID = 0x1200


@dataclass(frozen=True)
class Shown:
    """A display of the stream: its times (s), where its object is (x, y, width, height) and the
    lightest opaque color that it uses (R, G, B), which is the fill of the text."""

    start: float
    end: float
    box: tuple[int, int, int, int]
    color: tuple[int, int, int]


def read_displays(stream: bytes) -> list[Shown]:
    """The displays of a ``.sup`` as ``bdmvkit.pgs`` reads it (no code of the writer)."""
    compositions = kit.decode(stream)
    shown = []
    for number, (pts, pictures, palette) in enumerate(compositions):
        if not pictures:  # the opening, or the clearing of the display before it
            continue
        assert len(pictures) == 1, "one object for each display"
        x, y, width, height, pixels = pictures[0]
        following = compositions[number + 1 :]
        assert following and not following[0][1], "every display is cleared"
        used = {index for index in pixels if palette[index][3] == 255}
        lightest = max(used, key=lambda index: palette[index][0])
        color = tuple(round(value) for value in to_rgb(*palette[lightest][:3]))
        assert len(color) == 3
        shown.append(Shown(pts / 90000, following[0][0] / 90000, (x, y, width, height), color))
    return shown


@dataclass
class Disc:
    """A disc compiled for the test: its job (the plan and the warnings that preceded the run),
    the report, the clip of its movie and the stream of the first subtitle track read from it."""

    job: CompileJob
    report: CompileReport
    folder: Path
    clip: Path
    stream: bytes

    @property
    def displays(self) -> list[Shown]:
        return read_displays(self.stream)


def make_film(root: Path, name: str, *, size: tuple[int, int], sar: str, subtitles: Path) -> Path:
    """A Matroska movie, made in one run as a movie is: an H.264 picture ``size`` wide whose pixels
    have the shape ``sar`` (it starts at 0), a tone coded as AAC (the file starts it 21 ms before 0,
    the delay of the encoder), and the picture track ``subtitles`` copied as it is."""
    assert FFMPEG is not None
    film = root / f"{name}.mkv"
    run(
        FFMPEG, "-hide_banner", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"color=c=0x203040:size={size[0]}x{size[1]}:rate=24000/1001:d=8",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=8",
        "-i", str(subtitles), "-map", "0:v", "-map", "1:a", "-map", "2:s",
        "-vf", f"setsar={sar}", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
        "-c:s", "copy", "-metadata:s:s:0", "language=fre", str(film),
    )  # fmt: skip
    return film


def start_time(path: Path, stream: str) -> float:
    """When ``stream`` (``"v:0"``, ``"a:0"``) of ``path`` starts, in seconds, as ffprobe says."""
    assert FFPROBE is not None
    done = run(
        FFPROBE, "-v", "error", "-select_streams", stream, "-show_entries", "stream=start_time",
        "-of", "default=nokey=1:noprint_wrappers=1", str(path),
    )  # fmt: skip
    return float(done.stdout.split()[0])


def compile_disc(
    root: Path,
    source: Path,
    name: str,
    qapp: QApplication,
    *,
    offset_ms: int = 0,
    forced: bool = False,
) -> Disc:
    """The disc of one movie, with no renderer for the text: nothing of it is drawn. The picture
    track is delayed by ``offset_ms`` (advanced if negative) and flagged as forced if ``forced``."""
    title = media_import.new_title(source, media_import.analyze(source))
    title.name = "Film"
    title.subtitle_tracks[0].offset_ms = offset_ms
    title.subtitle_tracks[0].forced = forced
    project = Project.new("Images")
    project.add_title(title)
    project.menus[0].elements.append(
        Button(
            id="play", label="Lire", rect=Rect(160, 300, 480, 90),
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
        )
    )  # fmt: skip
    folder = root / name
    job = prepare(
        project,
        CompileSettings(folder, None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
    )
    report = execute(job)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    clip = folder / "BDMV" / "STREAM" / "00001.m2ts"
    return Disc(job, report, folder, clip, pgs_stream(clip, FIRST_PID, root / f"{name}.sup"))


@pytest.fixture(scope="module")
def root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("images")


@pytest.fixture(scope="module")
def stream(bitmap_stream: BitmapStreams) -> Path:
    return bitmap_stream("dvd", "mkv", CUES)


@pytest.fixture(scope="module")
def wide(root: Path, stream: Path, qapp: QApplication) -> Disc:
    film = make_film(root, "wide", size=(1920, 1080), sar="1", subtitles=stream)
    return compile_disc(root, film, "wide", qapp)


@pytest.fixture(scope="module")
def narrow(root: Path, stream: Path, qapp: QApplication) -> Disc:
    """A 4:3 DVD: 720x480 pixels that are 8:9 wide."""
    film = make_film(root, "narrow", size=(720, 480), sar="8/9", subtitles=stream)
    return compile_disc(root, film, "narrow", qapp)


@pytest.fixture(scope="module")
def later(root: Path, stream: Path, qapp: QApplication) -> Disc:
    """The 16:9 movie whose track is delayed by a second and flagged as forced."""
    film = make_film(root, "later", size=(1920, 1080), sar="1", subtitles=stream)
    return compile_disc(root, film, "later", qapp, offset_ms=1000, forced=True)


@pytest.fixture(scope="module")
def earlier(root: Path, stream: Path, qapp: QApplication) -> Disc:
    """The 16:9 movie whose track is advanced by two seconds (not forced)."""
    film = make_film(root, "earlier", size=(1920, 1080), sar="1", subtitles=stream)
    return compile_disc(root, film, "earlier", qapp, offset_ms=-2000)


@pytest.fixture(scope="module")
def vob(root: Path, bitmap_stream: BitmapStreams, qapp: QApplication) -> Disc:
    """A DVD file (MPEG-2 in a program stream) whose subtitle comes a second after its picture,
    which starts at 0.533 s: the cues are at 1, 3, 5 and 6.5 s of the picture."""
    source = bitmap_stream("dvd", "vob", CUES, video=(720, 480), aspect="16:9")
    return compile_disc(root, source, "vob", qapp)


# --------------------------------------------------------------------------- #
# The plan, the clip and the judge of the disc
# --------------------------------------------------------------------------- #
class TestTheDisc:
    def test_no_text_renderer_is_needed(self, wide: Disc) -> None:
        assert wide.job.render_subtitles is None
        [title] = wide.job.plan.titles
        [track] = title.subtitles
        assert track.source is SubtitleSource.BITMAP
        assert track.asset is not None and not track.rendered and track.produced

    def test_the_plan_announces_the_conversion_once_as_experimental(self, wide: Disc) -> None:
        codes = [warning.code for warning in wide.job.plan.warnings]
        assert codes.count(SUBTITLE_CONVERTED) == 1
        [text] = [w for w in wide.report.warnings if "image 1 (DVD ou DVB)" in w]
        assert "expérimental" in text and "jamais essayé sur une platine" in text

    def test_nothing_was_lost_on_the_way(self, wide: Disc) -> None:
        assert not [w for w in wide.report.warnings if "n'a pas pu être gravé" in w]
        assert not [w for w in wide.report.warnings if "n'ont pas pu être gravés" in w]

    def test_the_clip_has_the_track_as_a_pgs_stream_at_the_first_pid_and_no_other(
        self, wide: Disc
    ) -> None:
        assert FFPROBE is not None
        done = run(
            FFPROBE, "-v", "error", "-show_entries", "stream=id,codec_name",
            "-of", "json", str(wide.clip),
        )  # fmt: skip
        streams = {s["id"]: s["codec_name"] for s in json.loads(done.stdout)["streams"]}
        assert streams["0x1200"] == "hdmv_pgs_subtitle"
        assert "0x1201" not in streams

    def test_the_judge_that_shares_nothing_with_the_writer_finds_the_disc_as_planned(
        self, wide: Disc
    ) -> None:
        judged = semantics.check_disc(
            expectations_from_plan(wide.job.plan), bdparse.read_disc(wide.folder)
        )
        assert semantics.failures(judged) == []
        assert "title 1: 1 subtitle track(s) in the MPLS (expected 1)" in [c.text for c in judged]


# --------------------------------------------------------------------------- #
# What the stream holds
# --------------------------------------------------------------------------- #
class TestTheStream:
    def test_each_cue_is_a_display_at_its_time_and_ends_with_it(self, wide: Disc) -> None:
        shown = wide.displays
        assert len(shown) == len(CUES)
        for display, (start, end, _, _) in zip(shown, CUES, strict=True):
            assert display.start == pytest.approx(start, abs=TOLERANCE_S)
            assert display.end == pytest.approx(end, abs=TOLERANCE_S)

    def test_the_cues_start_with_their_pictures_not_the_delay_of_an_encoder_late(
        self, wide: Disc
    ) -> None:
        """The sound of this movie is AAC, which the file starts 21 ms before 0 (the delay of its
        encoder, which the decoder drops): the clip begins with the picture, so a cue that is at
        4 s of the picture starts at 4 s. Taken for a lead of the sound, that delay put every cue
        21 ms late, which is the half of a picture, and a cue that falls just after one was shown
        with the next."""
        film = wide.job.plan.titles[0].source
        if start_time(film, "a:0") > -0.01:  # not every build of ffmpeg writes the delay
            pytest.skip("this ffmpeg does not start the AAC sound of a Matroska file before 0")
        assert start_time(film, "v:0") == 0.0
        for display, (start, *_) in zip(wide.displays, CUES, strict=True):
            assert display.start == pytest.approx(start, abs=0.006)

    def test_the_text_is_in_the_colors_of_the_cues(self, wide: Disc) -> None:
        for display, (_, _, _, fill) in zip(wide.displays, CUES, strict=True):
            assert all(abs(a - b) <= 30 for a, b in zip(display.color, fill, strict=True)), (
                display.color,
                fill,
            )

    def test_the_cues_are_where_they_were_drawn_in_the_picture(self, wide: Disc) -> None:
        """Centered, the bottom ones near the bottom of the frame and the other near its top."""
        shown = wide.displays
        for display in shown:
            x, y, width, height = display.box
            assert x >= 0 and x + width <= FRAME[0] and y >= 0 and y + height <= FRAME[1]
            assert abs(x + width / 2 - FRAME[0] / 2) <= 12
        bottoms = [FRAME[1] - (y + height) for _, y, _, height in (d.box for d in shown)]
        assert [gap < 150 for gap in bottoms] == [True, False, True, True]
        assert shown[1].box[1] < 150

    def test_a_display_has_a_palette_of_its_own_with_at_most_255_entries(self, wide: Disc) -> None:
        palettes = [palette for _, pictures, palette in kit.decode(wide.stream) if pictures]
        assert len(palettes) == len(CUES)
        for palette in palettes:
            assert 8 < len(palette) <= 255 and max(palette) <= 254  # not 255: it stays unused
        assert len({tuple(sorted(palette.items())) for palette in palettes}) > 1

    def test_the_timestamps_of_the_decoder_model_hold(self, wide: Disc) -> None:
        stamps = pes_stamps(wide.clip, FIRST_PID)
        decoded = [s.dts if s.dts is not None else s.pts for s in stamps]
        assert None not in decoded and all(b > a for a, b in pairwise(decoded))
        compositions = [s for s in stamps if s.first == 0x16][1:]  # the opening has a PTS only
        leads = [(s.pts - s.dts) / 90 for s in compositions if s.pts and s.dts]
        assert len(leads) == len(compositions) >= len(CUES)
        assert min(leads) > 0 and max(leads) < 1000 * MIN_GAP_S  # decoded in time, below the gap

    def test_no_packet_of_the_track_is_unbounded(self, wide: Disc) -> None:
        """A PES whose length is 0 is the one that a set-top player refused
        (``docs/QUALIFICATION.md``, C9): every segment of the stream has its own length."""
        assert [found for found in unbounded_pes(wide.clip) if found.pid == FIRST_PID] == []


class TestWhatAnotherDecoderShows:
    def test_ffmpeg_shows_each_cue_at_its_time_only(self, wide: Disc) -> None:
        for at in SHOWN:
            assert changed(wide.clip, at, 1) >= SEEN, at
        for at in HIDDEN:
            assert changed(wide.clip, at, 1) == 0, at


# --------------------------------------------------------------------------- #
# Where the track lands: on the picture, not on the frame
# --------------------------------------------------------------------------- #
class TestThePlace:
    def test_a_4_3_picture_has_its_track_in_the_middle_of_the_frame(self, narrow: Disc) -> None:
        left, _, right, _ = PILLARBOX
        for x, y, width, height in (d.box for d in narrow.displays):
            assert left - 2 <= x and x + width <= right + 2
            assert y >= 0 and y + height <= FRAME[1]

    def test_it_is_stretched_over_that_picture_and_not_over_the_frame(
        self, wide: Disc, narrow: Disc
    ) -> None:
        """The same cues on the same 720x480 canvas: 1440 wide on the 4:3 picture, 1920 on the
        16:9 one, so each object is 3/4 as wide, as high as the other and as centered."""
        for each, other in zip(narrow.displays, wide.displays, strict=True):
            (x, y, width, height), (_, wy, wwidth, wheight) = each.box, other.box
            assert width == pytest.approx(0.75 * wwidth, abs=4)
            assert height == pytest.approx(wheight, abs=2) and y == pytest.approx(wy, abs=2)
            assert x + width / 2 == pytest.approx(FRAME[0] / 2, abs=12)

    def test_ffmpeg_sees_the_cue_on_the_picture_and_nothing_between(self, narrow: Disc) -> None:
        assert changed(narrow.clip, SHOWN[0], 1) >= SEEN
        assert changed(narrow.clip, HIDDEN[1], 1) == 0


# --------------------------------------------------------------------------- #
# The clock of the clip
# --------------------------------------------------------------------------- #
class TestTheClockOfTheClip:
    def test_the_cues_of_a_dvd_file_come_at_their_times_whatever_its_start(self, vob: Disc) -> None:
        """The picture of the file starts at 0.533 s and the subtitle at 1.533 s: on the clock of
        the clip, where the picture starts at 0, the first cue is at 1 s, not at 1.533 or 0."""
        shown = vob.displays
        assert len(shown) == len(CUES)
        for display, (start, end, _, _) in zip(shown, CUES, strict=True):
            assert display.start == pytest.approx(start, abs=TOLERANCE_S)
            assert display.end == pytest.approx(end, abs=TOLERANCE_S)

    def test_a_16_9_dvd_picture_has_its_track_over_the_whole_frame_like_the_wide_movie(
        self, vob: Disc, wide: Disc
    ) -> None:
        """The same cues on the same canvas: the objects are where those of the 1920x1080 movie
        are (the frame rate of the file, and what its undeclared canvas is, change nothing)."""
        for each, other in zip(vob.displays, wide.displays, strict=True):
            assert each.box == pytest.approx(other.box, abs=2)

    def test_ffmpeg_shows_the_first_cue_at_its_time(self, vob: Disc) -> None:
        assert changed(vob.clip, SHOWN[0], 1) >= SEEN
        assert changed(vob.clip, HIDDEN[0], 1) == 0


# --------------------------------------------------------------------------- #
# The offset and the forced flag of a converted track
# --------------------------------------------------------------------------- #
def flags(disc: Disc) -> list[int]:
    """The flags of every object that the stream shows, read by a reader that shares no code with
    the writer."""
    return [obj.flags for each in compositions(disc.stream) for obj in each.objects]


class TestTheOffsetAndTheForcedFlag:
    def test_a_delayed_track_shows_each_display_that_much_later(
        self, later: Disc, wide: Disc
    ) -> None:
        shown = later.displays
        assert len(shown) == len(CUES)  # the last one starts at 7.5 s of a video of 8 s
        for display, (start, _, _, _) in zip(shown, CUES, strict=True):
            assert display.start == pytest.approx(start + 1.0, abs=TOLERANCE_S)
        for each, plain in zip(shown, wide.displays, strict=True):
            assert each.box == plain.box and each.color == plain.color  # the same pictures

    def test_the_last_display_of_a_delayed_track_is_cut_at_the_end_of_the_video(
        self, later: Disc
    ) -> None:
        assert later.displays[-1].end == pytest.approx(8.0, abs=TOLERANCE_S)
        assert not [w for w in later.report.warnings if "n'a pas pu être gravé" in w]

    def test_every_object_of_a_forced_track_has_the_forced_flag_and_a_plain_track_none(
        self, later: Disc, wide: Disc
    ) -> None:
        assert flags(later) == [FORCED] * len(CUES)
        assert flags(wide) == [0] * len(CUES)

    def test_ffmpeg_shows_the_delayed_cue_at_its_new_time_and_not_at_the_old_one(
        self, later: Disc
    ) -> None:
        assert changed(later.clip, SHOWN[0] + 1.0, 1) >= SEEN
        assert changed(later.clip, HIDDEN[1] - 1.0, 1) == 0

    def test_an_advanced_track_moves_every_display_and_the_first_begins_at_zero(
        self, earlier: Disc
    ) -> None:
        shown = earlier.displays
        # 1.0-2.5 s becomes -1.0-0.5 s: it begins with the video; the others move by two seconds
        assert [d.start for d in shown[:1]] == [pytest.approx(0.0, abs=TOLERANCE_S)]
        assert shown[0].end == pytest.approx(0.5, abs=TOLERANCE_S)
        for display, (start, _, _, _) in zip(shown[1:], CUES[1:], strict=True):
            assert display.start == pytest.approx(start - 2.0, abs=TOLERANCE_S)
        assert len(shown) == len(CUES)
        assert flags(earlier) == [0] * len(CUES)

    def test_an_advance_that_takes_a_display_out_of_the_video_is_counted(
        self, root: Path, stream: Path, qapp: QApplication
    ) -> None:
        film = make_film(root, "advanced-far", size=(1920, 1080), sar="1", subtitles=stream)
        far = compile_disc(root, film, "advanced-far", qapp, offset_ms=-5000)
        # the cues end at 2.5, 4.5, 6.0 and 7.5 s: the first two end before the start of the video
        (warning,) = [w for w in far.report.warnings if "avant le début de la vidéo" in w]
        assert "2 écrans n'ont pas pu être gravés (2 avant le début de la vidéo)" in warning
        starts = [display.start for display in far.displays]
        assert starts == [pytest.approx(0.0, abs=TOLERANCE_S), pytest.approx(1.5, abs=TOLERANCE_S)]
