"""The subtitle files that a title takes: the suffixes and the reader that each one gets."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from bdstyler.subtitle_ass import read_ass
from bdstyler.subtitle_files import (
    STYLED_FILE_SUFFIXES,
    SUBTITLE_FILE_SUFFIXES,
    dialog_patterns,
    is_styled_file,
    is_subtitle_file,
    read_subtitle_file,
)
from bdstyler.subtitle_vtt import read_vtt
from bdstyler.subtitles import SubtitleError, read_srt

SRT = "1\n00:00:01,000 --> 00:00:02,000\nfrom the SRT reader\n"
ASS = (
    "[Script Info]\nScriptType: v4.00+\n\n[Events]\n"
    "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    "Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,from the ASS reader\n"
)
VTT = "WEBVTT\n\n00:01.000 --> 00:02.000\nfrom the WebVTT reader\n"


def write(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


class TestTheSuffixes:
    def test_the_four_formats_and_no_other(self) -> None:
        assert SUBTITLE_FILE_SUFFIXES == (".srt", ".ass", ".ssa", ".vtt")
        assert STYLED_FILE_SUFFIXES == (".ass", ".ssa")
        assert set(STYLED_FILE_SUFFIXES) <= set(SUBTITLE_FILE_SUFFIXES)

    @pytest.mark.parametrize(
        "name",
        [
            "a.srt",
            "a.ass",
            "a.ssa",
            "a.vtt",
            "A.SRT",
            "a.Ass",
            "a.SSA",
            "a.VTT",
            "a.fr.srt",
            "a b.vtt",
        ],
    )
    def test_a_subtitle_file_is_known_by_its_suffix_in_any_case(self, name: str) -> None:
        assert is_subtitle_file(Path(name)) and is_subtitle_file(Path("dir") / name)

    @pytest.mark.parametrize(
        "name",
        [
            "a.txt",
            "a.sub",
            "a.sup",
            "a.idx",
            "a.sbv",
            "a.ttml",
            "a",
            "srt",
            ".srt.bak",
            "a.srt.txt",
            "",
        ],
    )
    def test_another_name_is_not_one(self, name: str) -> None:
        assert not is_subtitle_file(Path(name))

    def test_a_name_that_is_only_a_suffix_has_none(self) -> None:
        # a hidden file named ".srt" has no suffix for pathlib
        assert not is_subtitle_file(Path(".srt")) and not is_subtitle_file(Path("dir/.vtt"))

    @pytest.mark.parametrize(
        ("name", "styled"),
        [("a.ass", True), ("a.SSA", True), ("a.srt", False), ("a.vtt", False), ("a.txt", False)],
    )
    def test_the_styled_files_are_ass_and_ssa(self, name: str, styled: bool) -> None:
        assert is_styled_file(Path(name)) is styled

    def test_the_patterns_of_the_file_dialog_are_the_suffixes(self) -> None:
        assert dialog_patterns() == "*.srt *.ass *.ssa *.vtt"
        assert dialog_patterns().split() == [f"*{suffix}" for suffix in SUBTITLE_FILE_SUFFIXES]


class TestTheReading:
    def test_an_srt_file_goes_to_the_srt_reader_and_gives_what_it_gives(
        self, tmp_path: Path
    ) -> None:
        path = write(tmp_path, "film.srt", SRT)
        assert read_subtitle_file(path) == read_srt(path)
        assert read_subtitle_file(path).cues[0].text == "from the SRT reader"

    @pytest.mark.parametrize("name", ["film.ass", "film.ssa", "FILM.ASS", "film.fr.Ssa"])
    def test_an_ass_or_ssa_file_goes_to_the_ass_reader(self, tmp_path: Path, name: str) -> None:
        path = write(tmp_path, name, ASS)
        assert read_subtitle_file(path) == read_ass(path)
        assert read_subtitle_file(path).cues[0].text == "from the ASS reader"

    @pytest.mark.parametrize("name", ["film.vtt", "FILM.VTT"])
    def test_a_webvtt_file_goes_to_the_webvtt_reader(self, tmp_path: Path, name: str) -> None:
        path = write(tmp_path, name, VTT)
        assert read_subtitle_file(path) == read_vtt(path)
        assert read_subtitle_file(path).cues[0].text == "from the WebVTT reader"

    @pytest.mark.parametrize(
        ("name", "content"),
        [("film.srt", SRT), ("film.ass", ASS), ("film.vtt", VTT)],
    )
    def test_each_reader_takes_the_language_of_a_file_that_is_not_unicode(
        self, tmp_path: Path, name: str, content: str
    ) -> None:
        path = tmp_path / name
        path.write_bytes(re.sub(r"from the \w+ reader", "Zażółć jaźń", content).encode("cp1250"))
        assert read_subtitle_file(path, language="pol").cues[0].text == "Zażółć jaźń"
        assert read_subtitle_file(path).cues[0].text != "Zażółć jaźń"  # read as Windows-1252

    def test_the_suffix_decides_not_the_content(self, tmp_path: Path) -> None:
        """An SRT text in a file named .ass is read as ASS: it has no cue then, and says so."""
        path = write(tmp_path, "film.ass", SRT)
        with pytest.raises(SubtitleError, match="aucun sous-titre ASS lisible"):
            read_subtitle_file(path)

    @pytest.mark.parametrize("name", ["film.txt", "film.sub", "film", "film.sup"])
    def test_another_suffix_is_an_error_that_names_the_file_and_the_formats(
        self, tmp_path: Path, name: str
    ) -> None:
        path = write(tmp_path, name, SRT)
        with pytest.raises(SubtitleError) as error:
            read_subtitle_file(path)
        text = str(error.value)
        assert name in text and all(word in text for word in ("SRT", "ASS", "SSA", "WebVTT"))

    def test_a_file_that_is_missing_says_so_whatever_its_format(self, tmp_path: Path) -> None:
        for name in ("a.srt", "a.ass", "a.ssa", "a.vtt"):
            with pytest.raises(SubtitleError, match="Lecture impossible"):
                read_subtitle_file(tmp_path / name)

    def test_the_text_subtitles_of_a_video_are_read_as_srt_whatever_their_origin(
        self, tmp_path: Path
    ) -> None:
        """ffmpeg's extraction writes ``extraitNN.srt`` for an ASS or WebVTT stream too."""
        path = write(tmp_path, "extrait01.srt", SRT)
        assert read_subtitle_file(path).cues[0].text == "from the SRT reader"
