"""ASS, SSA and WebVTT subtitle files with the real tools (since 1.5.0).

Three things that only the real tools can say:

* **what the native reader of ASS reads is what ffmpeg's conversion of the same ASS stream to SRT
  gives**: the text, italic, bold, underline and alignment of the lines of a corpus with no
  drawing (ffmpeg keeps the commands of a drawing as visible text, a file read here drops them).
  A video's ASS stream is still converted by ffmpeg, so a file and a stream of one script look
  alike on the disc;
* **why the WebVTT reader is native**: ffmpeg reads no cue at all from a file that has a ``STYLE``
  block before its first cue (and says nothing), the reader of the project reads every one;
* **a disc that has an ``.ass`` file and a ``.vtt`` file** is compiled for real (draft): the
  ``.sup`` stream of each track taken out of the clip by ffmpeg and read by ``bdmvkit.pgs.decode``
  shows each cue at the time the file gives, and ffmpeg's own decoder shows it there and not
  elsewhere.

The behaviour of the disc of a project that has no such file is what it was before: that is proved
by ``work/wp1-09/identity.py`` (the plan and the streams of a disc, on ``git archive`` of the commit
before this release and on the tree), which this repository does not keep. Nothing here says what
a player does with these tracks: none was tried.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core import media_import
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.core.tracks import subtitle_file_track
from bdstyler.encoders.ffmpeg import extract_text_subtitles
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.models import Action, ActionKind, Button, Project, Rect
from bdstyler.subtitle_ass import parse_ass
from bdstyler.subtitle_files import read_subtitle_file
from bdstyler.subtitle_vtt import parse_vtt
from bdstyler.subtitles import Cue, parse_srt, screens

from .subtitle_support import FFMPEG, FFPROBE, changed, pgs_stream, run

kit = pytest.importorskip("bdmvkit.pgs")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not (FFMPEG and FFPROBE), reason="ffmpeg and ffprobe required"),
]

TICK = 1 / 90_000

STYLE_FORMAT = (
    "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
    "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
    "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding"
)


def style(name: str, *, bold: int = 0, italic: int = 0, underline: int = 0, alignment: int = 2):
    return (
        f"Style: {name},Arial,20,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,{bold},{italic},"
        f"{underline},0,100,100,0,0,1,2,2,{alignment},10,10,10,1"
    )


STYLES = "\n".join(
    [
        "[Script Info]",
        "Title: corpus",
        "ScriptType: v4.00+",
        "PlayResX: 640",
        "PlayResY: 360",
        "WrapStyle: 0",
        "",
        "[V4+ Styles]",
        STYLE_FORMAT,
        style("Default"),
        style("Slant", italic=-1),
        style("Strong", bold=-1, underline=-1),
        style("Top", alignment=8),
        style("Mid", alignment=5),
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        "",
    ]
)
#: Lines with no drawing: what ffmpeg's conversion and the reader of the project are compared on.
CORPUS = [
    ("0:00:01.00", "0:00:02.50", "Default", "Plain line"),
    ("0:00:02.50", "0:00:04.00", "Slant", "Italic by style"),
    ("0:00:04.00", "0:00:05.00", "Strong", "Bold and underlined by style"),
    ("0:00:05.00", "0:00:06.00", "Top", "Top by style"),
    ("0:00:06.00", "0:00:07.00", "Mid", "Middle by style"),
    ("0:00:01.00", "0:00:02.00", "Default", "{\\an7}Top left by tag"),
    (
        "0:00:03.00",
        "0:00:04.00",
        "Default",
        "{\\i1}Italic{\\i0} and {\\b1}bold{\\b0} and {\\u1}under{\\u0}\\Nsecond line",
    ),
    (
        "0:00:04.00",
        "0:00:05.00",
        "Default",
        "Mixed {\\i1\\b1}both{\\r} reset, and {\\c&H0000FF&}colour{\\r} ignored",
    ),
    ("0:00:05.00", "0:00:06.00", "Default", "Commas, many, in, a line"),
    ("0:00:06.00", "0:00:07.50", "Default", "{\\fad(100,100)}Faded {\\pos(100,200)}and placed"),
    ("0:00:02.00", "0:00:03.00", "Slant", "{\\i0}Slanted style, off by tag"),
    ("0:00:03.50", "0:00:04.50", "Default", "First\\NSecond\\NThird"),
    ("0:00:07.00", "0:00:07.60", "Default", "{\\an9}Top right by tag"),
    ("0:00:07.20", "0:00:07.90", "Default", "{\\an1\\an9}The first alignment of a line wins"),
]


def script(events: list[tuple[str, str, str, str]]) -> str:
    lines = [
        f"Dialogue: 0,{start},{end},{style},,0,0,0,,{text}" for start, end, style, text in events
    ]
    return STYLES + "\n".join(lines) + "\n"


def shape(
    cues: tuple[Cue, ...],
) -> list[tuple[float, float, int, list[list[tuple[str, bool, bool, bool]]]]]:
    """Each cue as what is compared: times to the millisecond, alignment, and its pieces."""
    rows = [
        (
            round(cue.start, 3),
            round(cue.end, 3),
            cue.alignment,
            [[(s.text, s.italic, s.bold, s.underline) for s in line] for line in cue.lines],
        )
        for cue in cues
    ]
    return sorted(rows, key=lambda row: (row[0], row[1], row[3][0][0][0]))


@pytest.fixture(scope="module")
def material(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("formats")


def mux_with(material: Path, name: str, subtitle: Path) -> Path:
    """A short movie that has ``subtitle`` as its subtitle stream, for ffmpeg to read it back."""
    assert FFMPEG is not None
    movie = material / f"{name}.mkv"
    run(
        FFMPEG, "-hide_banner", "-v", "error", "-y",
        "-f", "lavfi", "-i", "color=c=0x203040:size=640x360:rate=24:duration=8",
        "-i", str(subtitle), "-map", "0", "-map", "1", "-c:v", "libx264", "-preset", "ultrafast",
        "-c:s", "ass", str(movie),
    )  # fmt: skip
    return movie


class TestWhatFfmpegMakesOfAnAssStreamIsWhatTheReaderReads:
    def test_text_italic_bold_underline_and_alignment_are_those_of_ffmpegs_srt(
        self, material: Path
    ) -> None:
        assert FFMPEG is not None
        source = material / "corpus.ass"
        source.write_text(script(CORPUS), encoding="utf-8")
        movie = mux_with(material, "corpus", source)
        srt, raw = material / "corpus.srt", material / "corpus.raw.ass"
        extract_text_subtitles(movie, {1: srt}, duration_s=8.0, ffmpeg=FFMPEG)
        run(
            FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(movie),
            "-map", "0:1", "-c:s", "copy", "-f", "ass", str(raw),
        )  # fmt: skip
        converted = parse_srt(srt.read_text(encoding="utf-8"))
        # the raw stream that ffmpeg writes back, and the file itself, are read the same way
        native, original = (
            parse_ass(raw.read_text(encoding="utf-8")),
            parse_ass(source.read_text(encoding="utf-8")),
        )
        assert converted.skipped == native.skipped == original.skipped == 0
        assert len(converted.cues) == len(CORPUS)
        assert shape(native.cues) == shape(converted.cues)
        assert shape(original.cues) == shape(converted.cues)

    def test_the_corpus_has_what_it_claims(self) -> None:
        """A corpus that compared nothing would prove nothing: every kind of style is in it."""
        cues = parse_ass(script(CORPUS)).cues
        flags = {
            (s.italic, s.bold, s.underline) for cue in cues for line in cue.lines for s in line
        }
        assert {(True, False, False), (False, True, False), (False, True, True)} <= flags
        assert {cue.alignment for cue in cues} == {1, 2, 5, 7, 8, 9}
        assert any(len(cue.lines) == 3 for cue in cues)  # three lines
        assert any("," in cue.text for cue in cues)

    def test_a_tag_over_the_alignment_of_a_style_is_read_as_libass_reads_it(self) -> None:
        """Where ffmpeg's conversion writes the alignment of a style that is not at the bottom
        center and drops the ``\\an`` tag of the line that goes against it (checked on ffmpeg
        6.1), the reader does what the tag says."""
        (cue,) = parse_ass(script([("0:00:01.00", "0:00:02.00", "Top", "{\\an2}down")])).cues
        assert cue.alignment == 2
        (cue,) = parse_ass(script([("0:00:01.00", "0:00:02.00", "Top", "{\\an9}up")])).cues
        assert cue.alignment == 9

    def test_a_tag_that_turns_one_style_off_does_not_turn_another_off(self) -> None:
        """ffmpeg 6.1 loses the underline of a style at ``{\\b0}``; the reader keeps it."""
        (cue,) = parse_ass(script([("0:00:01.00", "0:00:02.00", "Strong", "{\\b0}a{\\b1}b")])).cues
        assert [(s.text, s.bold, s.underline) for s in cue.lines[0]] == [
            ("a", False, True),
            ("b", True, True),
        ]


WEBVTT = """WEBVTT - a file made by a tool

STYLE
::cue {
  color: yellow;
}

NOTE a comment

intro
00:00:01.000 --> 00:00:02.500 line:90% align:start
Hello <b>bold</b> and <c.yellow>yellow</c>

00:03.000 --> 00:04.500
Second &amp; <i>last</i>
line two

00:00:06.000 --> 00:00:07.000
Third
"""


class TestWhyTheWebvttReaderIsNative:
    def test_ffmpeg_reads_nothing_of_a_file_with_a_style_block_and_the_reader_reads_it_all(
        self, material: Path
    ) -> None:
        assert FFMPEG is not None
        source, converted = material / "style.vtt", material / "style.srt"
        source.write_text(WEBVTT, encoding="utf-8")
        run(
            FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(source),
            "-c:s", "srt", "-f", "srt", str(converted),
        )  # fmt: skip
        by_ffmpeg = parse_srt(converted.read_text(encoding="utf-8")).cues
        ours = parse_vtt(source.read_text(encoding="utf-8")).cues
        assert [cue.text for cue in ours] == [
            "Hello bold and yellow",
            "Second & last\nline two",
            "Third",
        ]
        if len(by_ffmpeg) == len(ours):
            pytest.skip("this ffmpeg reads a STYLE block: the native reader is not needed for it")
        assert by_ffmpeg == ()  # what ffmpeg 6.1 does: an empty file, and no error

    def test_without_the_style_block_ffmpeg_and_the_reader_agree_on_the_text(
        self, material: Path
    ) -> None:
        assert FFMPEG is not None
        plain = WEBVTT.replace("STYLE\n::cue {\n  color: yellow;\n}\n\n", "")
        assert "STYLE" not in plain and "NOTE" in plain
        source, converted = material / "plain.vtt", material / "plain.srt"
        source.write_text(plain, encoding="utf-8")
        run(
            FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(source),
            "-c:s", "srt", "-f", "srt", str(converted),
        )  # fmt: skip
        by_ffmpeg = parse_srt(converted.read_text(encoding="utf-8")).cues
        ours = parse_vtt(source.read_text(encoding="utf-8")).cues
        assert [(round(c.start, 3), round(c.end, 3), c.text) for c in ours] == [
            (round(c.start, 3), round(c.end, 3), c.text) for c in by_ffmpeg
        ]


# ---------------------------------------------------------------------------------------------
# A disc
# ---------------------------------------------------------------------------------------------
ASS_FILE = script(
    [
        ("0:00:01.00", "0:00:02.50", "Default", "Hello {\\i1}from{\\i0} the ASS file"),
        ("0:00:04.00", "0:00:05.50", "Top", "At the top\\Nin two lines"),
        ("0:00:06.50", "0:00:07.50", "Default", "{\\c&H0000FF&\\pos(100,100)}Last one"),
    ]
)
VTT_FILE = """WEBVTT

STYLE
::cue { color: red }

00:00:02.000 --> 00:00:03.500 align:start
Hello from the <b>WebVTT</b> file

00:00:05.000 --> 00:00:06.500
Second cue
"""


@pytest.fixture(scope="module")
def disc(material: Path, qapp: QApplication) -> tuple[Path, dict[int, bytes], tuple[str, ...]]:
    """A disc made of an 8 s movie with an ``.ass`` file as its track 1 and a ``.vtt`` file as its
    track 2: the clip, the stream of each track, and the warnings of the report."""
    assert FFMPEG is not None
    movie = material / "film.mkv"
    run(
        FFMPEG, "-hide_banner", "-v", "error", "-y",
        "-f", "lavfi", "-i", "color=c=0x203040:size=1920x1080:rate=24000/1001:duration=8",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=8",
        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(movie),
    )  # fmt: skip
    ass, vtt = material / "film.fr.ass", material / "film.en.vtt"
    ass.write_text(ASS_FILE, encoding="utf-8")
    vtt.write_text(VTT_FILE, encoding="utf-8")
    title = media_import.new_title(movie, media_import.analyze(movie))
    title.name = "Film"
    title.subtitle_tracks = [subtitle_file_track(ass), subtitle_file_track(vtt)]
    assert [track.language for track in title.subtitle_tracks] == ["fre", "eng"]
    project = Project.new("Formats")
    project.add_title(title)
    project.menus[0].elements.append(
        Button(
            id="play", label="Lire", rect=Rect(160, 300, 480, 90),
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
        )
    )  # fmt: skip
    folder = material / "disc"
    job = prepare(
        project,
        CompileSettings(folder, None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
        render_subtitles=render_screen,
    )
    report = execute(job)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    clip = folder / "BDMV" / "STREAM" / "00001.m2ts"
    streams = {
        track: pgs_stream(clip, 0x1200 + track - 1, material / f"disc-{track}.sup")
        for track in (1, 2)
    }
    return clip, streams, report.warnings


def displays(stream: bytes) -> list[tuple[float, float]]:
    """(start, end) of each picture that a stream shows, by ``bdmvkit.pgs.decode``."""
    found = list(kit.decode(stream))
    return [
        (pts / 90_000, found[k + 1][0] / 90_000 if k + 1 < len(found) else -1)
        for k, (pts, pictures, _) in enumerate(found)
        if pictures
    ]


class TestADiscWithAnAssFileAndAWebvttFile:
    def test_each_track_shows_each_cue_of_its_file_at_the_time_the_file_gives(
        self, disc: tuple[Path, dict[int, bytes], tuple[str, ...]], material: Path
    ) -> None:
        _, streams, _ = disc
        for track, name in ((1, "film.fr.ass"), (2, "film.en.vtt")):
            wanted = [
                (shot.start, shot.end)
                for shot in screens(read_subtitle_file(material / name).cues, duration=8.008)
            ]
            shown = displays(streams[track])
            assert len(shown) == len(wanted) > 0, name
            for (start, end), (want_start, want_end) in zip(shown, wanted, strict=True):
                assert start == pytest.approx(want_start, abs=2 * TICK), name
                assert end == pytest.approx(want_end, abs=2 * TICK), name

    def test_the_times_are_those_of_the_files(
        self, disc: tuple[Path, dict[int, bytes], tuple[str, ...]]
    ) -> None:
        _, streams, _ = disc
        assert [round(start, 3) for start, _ in displays(streams[1])] == [1.0, 4.0, 6.5]
        assert [round(start, 3) for start, _ in displays(streams[2])] == [2.0, 5.0]

    def test_ffmpegs_decoder_shows_a_cue_at_its_time_and_nothing_between_them(
        self, disc: tuple[Path, dict[int, bytes], tuple[str, ...]]
    ) -> None:
        clip, _, _ = disc
        assert (
            changed(clip, 1.75, 1) > 0 and changed(clip, 4.75, 1) > 0 and changed(clip, 7.0, 1) > 0
        )
        assert changed(clip, 3.0, 1) == 0 and changed(clip, 6.0, 1) == 0
        assert changed(clip, 2.75, 2) > 0 and changed(clip, 5.75, 2) > 0
        assert (
            changed(clip, 1.0, 2) == 0 and changed(clip, 4.0, 2) == 0 and changed(clip, 7.0, 2) == 0
        )

    def test_the_second_cue_of_the_ass_file_is_drawn_above_the_first_cue_of_the_webvtt_one(
        self, disc: tuple[Path, dict[int, bytes], tuple[str, ...]]
    ) -> None:
        """The ``Top`` style puts a cue at the top of the picture, where a WebVTT cue (settings
        ignored) never goes: the two tracks have each their own place."""
        _, streams, _ = disc
        top = [pictures for _, pictures, _ in kit.decode(streams[1]) if pictures][1]
        bottom = next(pictures for _, pictures, _ in kit.decode(streams[2]) if pictures)
        assert top[0][1] < 540 < bottom[0][1]  # the y of the picture: the upper and the lower half

    def test_the_plan_says_once_that_the_styles_of_the_ass_file_are_not_kept(
        self, disc: tuple[Path, dict[int, bytes], tuple[str, ...]]
    ) -> None:
        _, _, warnings = disc
        said = [w for w in warnings if "film.fr.ass" in w and "couleurs, polices" in w]
        assert len(said) == 1, warnings
        assert not any("film.en.vtt" in w for w in warnings)
