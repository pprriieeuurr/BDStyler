"""The look of the subtitles end to end with the real tools (since 1.5.0): a short disc with a boxed
track and a yellow track, compiled, and its ``.sup`` streams read back.

The test movie (1920x1080, 8 s, a flat dark picture) carries a SubRip text track (English); a
French SRT file is added to it. The disc is compiled three times through ``core.pipeline`` (draft):

* **with the defaults**: the style that the renderer is given for each track is
  ``SubtitleStyle()``, and the stream of each track is the same, byte for byte, as that of a project
  whose every look setting is written out at its default value (the colour and size of each track
  equal to the disc's, the outline, margin, box and font of the disc): the proof that a disc that
  does not ask for the look is the disc it always was is ``work/wp1-10/identity.py``'s (the same
  streams on ``git archive`` of the commit before this release and on the tree, both renderers, 1080
  and 720), which this repository does not keep;
* **with the look**: a box, the thick outline, the high margin, and the second track yellow and
  large.

The streams are taken out of the finished clip by ffmpeg and read by ``bdmvkit.pgs.decode``, which
shares no code with the writer: the box is the commonest entry of the objects of the first track
(palette entry 9, black at 60 %), the second track has the yellow chroma in its palette and the
first has none, the objects sit at the margin that was asked, the timestamps of the decoder model
hold, and **ffmpeg's decoder** shows each cue at its time and nothing between them. Nothing here
says what a player does with the box or the margin: none was tried (``docs/QUALIFICATION.md``,
sheet O).
"""

from __future__ import annotations

import shutil
import subprocess
from collections import Counter
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.pes_check import pes_stamps
from bdstyler.bdmv.pgs import MIN_GAP_S
from bdstyler.core import media_import
from bdstyler.core.pipeline import CompileJob, CompileSettings, Outcome, execute, prepare
from bdstyler.core.tracks import subtitle_file_track
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Project,
    Rect,
    SubtitleColor,
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
)
from bdstyler.subtitles import BOX_OPACITY, Block, Picture, SubtitleStyle

kit = pytest.importorskip("bdmvkit.pgs")
FFMPEG, FFPROBE = shutil.which("ffmpeg"), shutil.which("ffprobe")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not (FFMPEG and FFPROBE), reason="ffmpeg and ffprobe required"),
]

#: The English text track of the video (track 2), and the French file (track 1: first of the title).
EMBEDDED_SRT = "1\n00:00:03,000 --> 00:00:04,500\nPiste intégrée\n"
FILE_SRT = (
    "1\n00:00:01,000 --> 00:00:02,500\nPiste du fichier\n\n"
    "2\n00:00:05,000 --> 00:00:06,500\nDeuxième réplique\n"
)
#: Cue times (s) of each track: where its subtitle is shown, and where it is not.
SHOWN = {1: (1.75, 5.75), 2: (3.75,)}
HIDDEN = {1: (0.5, 3.75, 7.0), 2: (0.5, 2.0, 5.75)}
FRAME_HEIGHT = 1080
HIGH_MARGIN = 120
#: The black of the box in the palette, and where its entry is.
BOX_INDEX = 9
BOX_ENTRY = (16, 128, 128, BOX_OPACITY)


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=300, check=True)


@dataclass
class Disc:
    """A disc compiled for the test: its job (the plan and the warnings), the clip of its movie,
    the styles that the renderer was given in the order of the tracks, and the streams read back."""

    job: CompileJob
    clip: Path
    styles: list[SubtitleStyle]
    streams: dict[int, bytes]

    def decoded(self, track: int) -> Any:
        return kit.decode(self.streams[track])

    def pictures(self, track: int) -> list[tuple[int, int, int, int, bytes]]:
        return [picture for _, found, _ in self.decoded(track) for picture in found]

    def palette(self, track: int) -> dict[int, tuple[int, int, int, int]]:
        return next(palette for _, found, palette in self.decoded(track) if found)

    def gaps(self, track: int) -> list[int]:
        """How far the bottom of each object is from the bottom edge of the picture."""
        return [FRAME_HEIGHT - (y + height) for _, y, _, height, _ in self.pictures(track)]


@pytest.fixture(scope="module")
def film(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    assert FFMPEG is not None
    root = tmp_path_factory.mktemp("look")
    video, embedded = root / "image.mkv", root / "integree.srt"
    embedded.write_text(EMBEDDED_SRT, encoding="utf-8")
    run(
        FFMPEG, "-hide_banner", "-v", "error", "-y",
        "-f", "lavfi", "-i", "color=c=0x203040:size=1920x1080:rate=24000/1001:duration=8",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=8",
        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(video),
    )  # fmt: skip
    movie = root / "film.mkv"
    run(
        FFMPEG, "-hide_banner", "-v", "error", "-y", "-i", str(video), "-i", str(embedded),
        "-map", "0", "-map", "1", "-c", "copy", "-c:s", "srt", "-metadata:s:s:0", "language=eng",
        str(movie),
    )  # fmt: skip
    srt = root / "film.fr.srt"
    srt.write_text(FILE_SRT, encoding="utf-8")
    return {"root": root, "film": movie, "srt": srt}


def compile_disc(
    film: dict[str, Path],
    name: str,
    qapp: QApplication,
    *,
    look: bool = False,
    written: bool = False,
) -> Disc:
    """The disc of the project: the French file is track 1 and the English text track of the video
    track 2. ``look``: a box, the thick outline, the high margin, the second track yellow and large.
    ``written``: every look setting spelt out at the value that the default has.
    """
    assert FFMPEG is not None
    title = media_import.new_title(film["film"], media_import.analyze(film["film"]))
    title.name = "Film"
    title.subtitle_tracks.insert(0, subtitle_file_track(film["srt"]))
    project = Project.new("Aspect")
    project.add_title(title)
    project.menus[0].elements.append(
        Button(
            id="play", label="Lire", rect=Rect(160, 300, 480, 90),
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
        )
    )  # fmt: skip
    disc = project.disc
    if written:  # what the settings are without anyone asking: a track with the disc's own look
        disc.subtitle_box, disc.subtitle_outline = False, SubtitleOutline.NORMAL
        disc.subtitle_margin, disc.subtitle_font = SubtitleMargin.NORMAL, ""
        for track in title.subtitle_tracks:
            track.color, track.size = disc.subtitle_color, disc.subtitle_size
    if look:
        disc.subtitle_box, disc.subtitle_outline = True, SubtitleOutline.THICK
        disc.subtitle_margin = SubtitleMargin.HIGH
        title.subtitle_tracks[1].color = SubtitleColor.YELLOW
        title.subtitle_tracks[1].size = SubtitleSize.LARGE
    styles: list[SubtitleStyle] = []

    def spy(blocks: list[Block], style: SubtitleStyle) -> Picture | None:
        styles.append(style)
        return render_screen(blocks, style)

    folder = film["root"] / name
    job = prepare(
        project,
        CompileSettings(folder, None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
        render_subtitles=spy,
    )
    report = execute(job)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    clip = folder / "BDMV" / "STREAM" / "00001.m2ts"
    streams = {}
    for track in (1, 2):
        out = film["root"] / f"{name}-{track}.sup"
        run(
            FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(clip),
            "-map", f"0:#0x{0x1200 + track - 1:04x}", "-c:s", "copy", "-f", "sup", str(out),
        )  # fmt: skip
        streams[track] = out.read_bytes()
    return Disc(job, clip, styles, streams)


@pytest.fixture(scope="module")
def usual(film: dict[str, Path], qapp: QApplication) -> Disc:
    return compile_disc(film, "usual", qapp)


@pytest.fixture(scope="module")
def written(film: dict[str, Path], qapp: QApplication) -> Disc:
    return compile_disc(film, "written", qapp, written=True)


@pytest.fixture(scope="module")
def looked(film: dict[str, Path], qapp: QApplication) -> Disc:
    return compile_disc(film, "looked", qapp, look=True)


def gray(clip: Path, at: float, track: int | None) -> bytes:
    assert FFMPEG is not None
    graph = (
        f"[0:v:0][0:s:{track - 1}]overlay,scale=192:108[v]"
        if track is not None
        else "[0:v:0]scale=192:108[v]"
    )
    done = subprocess.run(
        [
            FFMPEG, "-hide_banner", "-v", "error", "-i", str(clip), "-filter_complex", graph,
            "-map", "[v]", "-ss", f"{at}", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray",
            "-",
        ],
        capture_output=True, timeout=120, check=True,
    )  # fmt: skip
    return done.stdout


def changed(clip: Path, at: float, track: int) -> int:
    """How many pixels ffmpeg's decoder changes at ``at`` s by showing the subtitle track ``track``
    (a 192 x 108 picture): none when the track shows nothing."""
    plain, covered = gray(clip, at, None), gray(clip, at, track)
    return sum(1 for a, b in zip(plain, covered, strict=True) if abs(a - b) > 10)


# --------------------------------------------------------------------------- #
# The disc that asks for nothing is the disc that it always was
# --------------------------------------------------------------------------- #
class TestTheUsualDisc:
    def test_every_track_is_drawn_with_the_default_style(self, usual: Disc) -> None:
        assert usual.styles and all(style == SubtitleStyle() for style in usual.styles)

    def test_the_plan_has_nothing_to_say_of_a_look(self, usual: Disc) -> None:
        codes = {warning.code for warning in usual.job.plan.warnings}
        assert not codes & {"disc.subtitle_box_experimental", "title.subtitle_look_ignored"}

    def test_the_streams_are_the_same_when_every_setting_is_written_out_at_its_default(
        self, usual: Disc, written: Disc
    ) -> None:
        assert written.styles == usual.styles
        assert written.streams == usual.streams
        assert usual.streams[1] != usual.streams[2]  # two tracks, two streams: not a trivial truth

    def test_there_is_no_box_and_the_letters_are_white_in_both_tracks(self, usual: Disc) -> None:
        for track in (1, 2):
            palette = usual.palette(track)
            for _, _, width, height, pixels in usual.pictures(track):
                # the black of the box is the soft edge of the outline here, a hair of the object
                assert pixels.count(BOX_INDEX) < 0.02 * width * height
            used = {b for *_, pixels in usual.pictures(track) for b in pixels}
            letters = max((palette[i] for i in used if palette[i][3] == 255), key=lambda e: e[0])
            assert letters[2] == 128  # Cb: white

    def test_the_objects_sit_at_the_usual_distance_from_the_bottom(self, usual: Disc) -> None:
        assert all(70 <= gap <= 100 for track in (1, 2) for gap in usual.gaps(track))


# --------------------------------------------------------------------------- #
# The disc with the look
# --------------------------------------------------------------------------- #
class TestTheLook:
    def test_the_renderer_is_given_a_style_for_each_track_of_each_cue(self, looked: Disc) -> None:
        fills = [style.fill for style in looked.styles]
        assert fills.count("#FFE600") == 1 and fills.count("#FFFFFF") == 2  # 1 + 2 cues of track 1
        for style in looked.styles:
            assert style.box > 0 and style.outline_px == pytest.approx(style.size_px / 10)
            assert style.margin_bottom - style.box == HIGH_MARGIN
        sizes = {style.fill: style.size_px for style in looked.styles}
        assert sizes["#FFE600"] > sizes["#FFFFFF"]

    def test_the_box_is_the_commonest_entry_of_the_objects_of_the_first_track(
        self, looked: Disc
    ) -> None:
        palette = looked.palette(1)
        assert palette[BOX_INDEX] == BOX_ENTRY
        for *_, pixels in looked.pictures(1):
            assert Counter(pixels).most_common(1)[0][0] == BOX_INDEX

    def test_the_second_track_has_a_yellow_chroma_and_the_first_has_none(
        self, looked: Disc
    ) -> None:
        def chroma(track: int) -> int:
            """Cb of the lightest opaque entry that an object of the track uses."""
            palette = looked.palette(track)
            used = {b for *_, pixels in looked.pictures(track) for b in pixels}
            return max((palette[i] for i in used if palette[i][3] == 255), key=lambda e: e[0])[2]

        assert chroma(1) == 128 and chroma(2) < 60
        opaque = {
            track: {e for i, e in looked.palette(track).items() if e[3] == 255} for track in (1, 2)
        }  # the palette that the writer gives each stream: the same entries, another colour
        assert opaque[1] != opaque[2]

    def test_the_letters_of_the_second_track_are_larger(self, looked: Disc) -> None:
        first = [height for _, _, _, height, _ in looked.pictures(1)]
        second = [height for _, _, _, height, _ in looked.pictures(2)]
        assert min(second) > min(first)

    def test_the_objects_sit_at_the_margin_that_was_asked_and_higher_than_without_it(
        self, usual: Disc, looked: Disc
    ) -> None:
        for track in (1, 2):
            assert {abs(gap - HIGH_MARGIN) <= 3 for gap in looked.gaps(track)} == {True}
            assert min(looked.gaps(track)) - max(usual.gaps(track)) >= 10

    def test_the_boxed_objects_are_bigger_than_the_others(self, usual: Disc, looked: Disc) -> None:
        def area(disc: Disc, track: int) -> int:
            return max(w * h for _, _, w, h, _ in disc.pictures(track))

        assert area(looked, 1) > 1.3 * area(usual, 1)

    def test_the_plan_announces_the_box_once_and_no_track_that_keeps_its_look(
        self, looked: Disc
    ) -> None:
        codes = [warning.code for warning in looked.job.plan.warnings]
        assert codes.count("disc.subtitle_box_experimental") == 1
        assert "title.subtitle_look_ignored" not in codes  # both tracks are drawn from a text

    @pytest.mark.parametrize("track", [1, 2])
    def test_the_timestamps_of_the_decoder_model_hold(self, looked: Disc, track: int) -> None:
        stamps = pes_stamps(looked.clip, 0x1200 + track - 1)
        decoded = [s.dts if s.dts is not None else s.pts for s in stamps]
        assert None not in decoded and all(b > a for a, b in pairwise(decoded))
        compositions = [s for s in stamps if s.first == 0x16][1:]  # the opening has a PTS only
        leads = [(s.pts - s.dts) / 90 for s in compositions if s.pts and s.dts]
        assert leads and len(leads) == len(compositions)
        assert min(leads) > 0 and max(leads) < 1000 * MIN_GAP_S  # decoded in time, below the gap


class TestWhatAnotherDecoderShows:
    @pytest.mark.parametrize("track", [1, 2])
    def test_ffmpeg_shows_each_cue_of_the_boxed_track_at_its_time_only(
        self, looked: Disc, track: int
    ) -> None:
        for at in SHOWN[track]:
            assert changed(looked.clip, at, track) > 200, (track, at)
        for at in HIDDEN[track]:
            assert changed(looked.clip, at, track) == 0, (track, at)

    def test_the_box_is_seen_darker_than_the_picture_behind_it(self, looked: Disc) -> None:
        """Over the flat dark picture (gray 55) the box lowers the grey of the area under the text,
        and the letters, which are light, raise it: both are seen, and the box is most of it.
        """
        plain, covered = gray(looked.clip, 1.75, None), gray(looked.clip, 1.75, 1)
        darker = sum(1 for a, b in zip(plain, covered, strict=True) if b < a - 10)
        lighter = sum(1 for a, b in zip(plain, covered, strict=True) if b > a + 10)
        assert darker > lighter > 0
