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


def test_the_pgs_command_copies_each_stream_into_its_own_sup_file() -> None:
    outputs = {3: Path("a.sup"), 5: Path("b.sup")}
    command = pgs_extraction_command("ffmpeg", Path("film.mkv"), outputs)
    assert command == [
        "ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", "film.mkv",
        "-map", "0:3", "-c:s", "copy", "-f", "sup", "a.sup",
        "-map", "0:5", "-c:s", "copy", "-f", "sup", "b.sup",
    ]  # fmt: skip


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
