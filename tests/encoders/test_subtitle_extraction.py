"""Extraction of a video's text subtitles to SRT: command, then real ffmpeg (SRT and ASS)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from bdstyler.encoders import ffmpeg
from bdstyler.encoders.ffmpeg import (
    extract_text_subtitles,
    extraction_command,
    pgs_extraction_command,
)
from bdstyler.subtitle_ass import read_ass
from bdstyler.subtitles import Span, read_srt
from bdstyler.tasks import BackendUnavailableError

SRT = "1\n00:00:01,000 --> 00:00:02,500\n<i>Bonjour</i> à tous\n"
_STYLE_FIELDS = (
    "Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
    "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
    "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding"
)
_STYLE = (
    "Default,Arial,54,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,"
    "0,0,0,0,100,100,0,0,1,3,0,2,10,10,10,1"
)
ASS = "\n".join(
    [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1920",
        "PlayResY: 1080",
        "",
        "[V4+ Styles]",
        f"Format: {_STYLE_FIELDS}",
        f"Style: {_STYLE}",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        r"Dialogue: 0,0:00:02.00,0:00:03.50,Default,,0,0,0,,{\an8}En haut, {\b1}gras{\b0}",
        "",
    ]
)


def test_the_command_maps_each_stream_to_its_own_file() -> None:
    command = extraction_command("ffmpeg", Path("film.mkv"), {3: Path("a.srt"), 5: Path("b.srt")})
    assert command[:8] == [
        "ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-v",
        "error",
        "-y",
        "-i",
        "film.mkv",
    ]
    assert command[8:] == [
        "-map", "0:3", "-c:s", "srt", "-f", "srt", "a.srt",
        "-map", "0:5", "-c:s", "srt", "-f", "srt", "b.srt",
    ]  # fmt: skip


def test_a_stream_that_keeps_its_styles_is_written_as_it_is_as_an_ass_file() -> None:
    command = extraction_command(
        "ffmpeg", Path("film.mkv"), {3: Path("a.srt")}, styled={5: Path("b.ass")}
    )
    assert command[8:] == [
        "-map", "0:3", "-c:s", "srt", "-f", "srt", "a.srt",
        "-map", "0:5", "-c:s", "copy", "-f", "ass", "b.ass",
    ]  # fmt: skip


def test_a_stream_may_be_written_both_ways_when_two_tracks_ask_it_differently() -> None:
    command = extraction_command(
        "ffmpeg", Path("film.mkv"), {3: Path("a.srt")}, styled={3: Path("a.ass")}
    )
    assert command[8:] == [
        "-map", "0:3", "-c:s", "srt", "-f", "srt", "a.srt",
        "-map", "0:3", "-c:s", "copy", "-f", "ass", "a.ass",
    ]  # fmt: skip


def test_only_styled_streams_are_a_command_of_their_own() -> None:
    command = extraction_command("ffmpeg", Path("film.mkv"), {}, {2: Path("x.ass")})
    assert command[8:] == ["-map", "0:2", "-c:s", "copy", "-f", "ass", "x.ass"]


@pytest.mark.parametrize("styled", [None, {}])
def test_without_a_stream_that_keeps_its_styles_the_command_is_what_it_has_always_been(
    styled: dict[int, Path] | None,
) -> None:
    outputs = {3: Path("a.srt"), 5: Path("b.srt")}
    assert extraction_command("ffmpeg", Path("film.mkv"), outputs, styled) == extraction_command(
        "ffmpeg", Path("film.mkv"), outputs
    )
    assert extraction_command("ffmpeg", Path("film.mkv"), outputs)[8:] == [
        "-map", "0:3", "-c:s", "srt", "-f", "srt", "a.srt",
        "-map", "0:5", "-c:s", "srt", "-f", "srt", "b.srt",
    ]  # fmt: skip


def test_styled_streams_alone_start_ffmpeg_and_none_at_all_starts_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ran: list[list[str]] = []
    monkeypatch.setattr(ffmpeg, "run_ffmpeg", lambda command, **k: ran.append(command))
    extract_text_subtitles(Path("film.mkv"), {}, styled={}, duration_s=1.0, ffmpeg="ffmpeg")
    assert ran == []
    extract_text_subtitles(
        Path("film.mkv"), {}, styled={2: Path("x.ass")}, duration_s=1.0, ffmpeg="ffmpeg"
    )
    assert len(ran) == 1
    assert ran[0][-7:] == ["-map", "0:2", "-c:s", "copy", "-f", "ass", "x.ass"]


def test_the_pgs_command_copies_each_stream_into_its_own_sup_file() -> None:
    outputs = {3: Path("a.sup"), 5: Path("b.sup")}
    command = pgs_extraction_command("ffmpeg", Path("film.mkv"), outputs)
    assert command == [
        "ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", "film.mkv",
        "-map", "0:3", "-c:s", "copy", "-avoid_negative_ts", "disabled", "-f", "sup", "a.sup",
        "-map", "0:5", "-c:s", "copy", "-avoid_negative_ts", "disabled", "-f", "sup", "b.sup",
    ]  # fmt: skip


def test_the_pgs_command_reads_the_streams_of_the_clip_so_that_the_times_are_its_own() -> None:
    command = pgs_extraction_command("ffmpeg", Path("film.ts"), {3: Path("a.sup")}, (0, 1, 1))
    assert command[7:] == [
        "film.ts",
        "-map", "0:0", "-map", "0:1", "-c", "copy", "-f", "null", "-",
        "-map", "0:3", "-c:s", "copy", "-avoid_negative_ts", "disabled", "-f", "sup", "a.sup",
    ]  # fmt: skip


def test_the_pgs_command_reads_a_late_sound_as_the_clip_does() -> None:
    command = pgs_extraction_command(
        "ffmpeg", Path("film.ts"), {3: Path("a.sup")}, (0, 1), input_options=("-probesize", "100M")
    )
    assert command[6:10] == ["-probesize", "100M", "-i", "film.ts"]


def test_nothing_to_extract_runs_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ffmpeg, "run_ffmpeg", lambda *a, **k: pytest.fail("ffmpeg started"))
    extract_text_subtitles(Path("film.mkv"), {}, duration_s=1.0, ffmpeg="ffmpeg")


def test_a_missing_ffmpeg_is_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ffmpeg.shutil, "which", lambda *a, **k: None)
    with pytest.raises(BackendUnavailableError, match="ffmpeg"):
        extract_text_subtitles(Path("film.mkv"), {3: Path("a.srt")}, duration_s=1.0)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not in the PATH")
def test_real_srt_and_ass_streams_become_readable_srt_files(tmp_path: Path) -> None:
    executable = shutil.which("ffmpeg")
    assert executable is not None
    (tmp_path / "a.srt").write_text(SRT, encoding="utf-8")
    (tmp_path / "b.ass").write_text(ASS, encoding="utf-8")
    film = tmp_path / "film.mkv"
    subprocess.run(
        [
            executable, "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=black:size=320x180:rate=25:duration=4",
            "-i", str(tmp_path / "a.srt"), "-i", str(tmp_path / "b.ass"),
            "-map", "0", "-map", "1", "-map", "2", "-c:v", "libx264", "-preset", "ultrafast",
            "-c:s:0", "srt", "-c:s:1", "ass", str(film),
        ],
        check=True, timeout=60,
    )  # fmt: skip
    outputs = {1: tmp_path / "piste1.srt", 2: tmp_path / "piste2.srt"}
    fractions: list[float] = []
    extract_text_subtitles(film, outputs, duration_s=4.0, on_fraction=fractions.append)
    assert fractions and fractions[-1] == 1.0
    (first,) = read_srt(outputs[1]).cues
    assert (first.start, first.end) == (1.0, 2.5)
    assert first.lines == ((Span("Bonjour", italic=True), Span(" à tous")),)
    (second,) = read_srt(outputs[2]).cues
    assert (second.start, second.end, second.alignment) == (2.0, 3.5, 8)
    assert second.lines == ((Span("En haut, "), Span("gras", bold=True)),)


KEPT_ASS = "\n".join(
    [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 640",
        "PlayResY: 360",
        "",
        "[V4+ Styles]",
        f"Format: {_STYLE_FIELDS}",
        "Style: Default,Arial,54,&H0000FFFF,&H000000FF,&H00000000,&H00000000,"
        "0,0,0,0,100,100,0,0,1,3,0,2,64,32,36,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        r"Dialogue: 0,0:00:01.00,0:00:02.50,Default,,0,0,0,,"
        r"Yellow {\c&H0000FF&}red{\r} {\pos(320,90)}",
        "",
    ]
)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not in the PATH")
def test_a_real_ass_stream_is_written_back_whole_and_read_with_its_colors_and_places(
    tmp_path: Path,
) -> None:
    """The extraction as an ASS file keeps what the SRT conversion drops: the colors of the style
    and of the tags, the margins, the points. The same stream is written both ways at once."""
    executable = shutil.which("ffmpeg")
    assert executable is not None
    (tmp_path / "b.ass").write_text(KEPT_ASS, encoding="utf-8")
    film = tmp_path / "film.mkv"
    subprocess.run(
        [
            executable, "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=black:size=320x180:rate=25:duration=4",
            "-i", str(tmp_path / "b.ass"),
            "-map", "0", "-map", "1", "-c:v", "libx264", "-preset", "ultrafast",
            "-c:s", "ass", str(film),
        ],
        check=True, timeout=60,
    )  # fmt: skip
    srt, ass = tmp_path / "piste1.srt", tmp_path / "piste1.ass"
    extract_text_subtitles(film, {1: srt}, styled={1: ass}, duration_s=4.0)
    plain = read_srt(srt).cues[0]
    assert plain.text == "Yellow red"  # the conversion keeps the words and loses the colors
    parsed = read_ass(ass, keep_styles=True)
    (cue,) = parsed.cues
    assert [(span.text, span.color) for span in cue.lines[0]] == [
        ("Yellow ", "#FFFF00"),  # the PrimaryColour of the style
        ("red", "#FF0000"),  # the tag; the blank that follows {\r} is the end of the line
    ]
    assert cue.place is not None and cue.place.point == (0.5, 0.25)
    assert (cue.place.left, cue.place.right, cue.place.vertical) == (64 / 640, 32 / 640, 36 / 360)
    assert (cue.start, cue.end) == (1.0, 2.5)
