"""Chapters read from a file (:mod:`bdstyler.core.chapter_files`): the five forms, told apart by
their content, what is refused, and how what a file holds becomes the chapters of a video.
"""

from __future__ import annotations

import codecs
import gc
import subprocess
from collections.abc import Callable
from contextlib import suppress
from fractions import Fraction
from pathlib import Path

import pytest

from bdstyler.core import chapter_files
from bdstyler.core.chapter_files import (
    CHAPTER_FILE_LIMIT,
    NAME_LIMIT,
    ChapterEntry,
    ChapterFile,
    ChapterFileError,
    ChapterFileFormat,
    chapter_limit_ms,
    chapters_from_file,
    import_chapters,
    parse_chapter_file,
    picture_rate,
    read_chapter_file,
    summary,
)
from bdstyler.core.chapters import ChapterError
from bdstyler.core.frames import FrameSource, frame_index
from bdstyler.encoders.ffmpeg import extract_frame
from bdstyler.encoders.ffprobe import PictureDelay, ProbeError, probe_media
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    Chapter,
    FrameRate,
    MediaInfo,
    VideoStreamInfo,
)


def parsed(content: str | bytes) -> ChapterFile:
    data = content.encode("utf-8") if isinstance(content, str) else content
    return parse_chapter_file(data, "chapitres.txt")


def entries(content: str | bytes) -> list[tuple[int, str]]:
    return [(entry.at, entry.name) for entry in parsed(content).entries]


def times(chapters: tuple[Chapter, ...]) -> list[int]:
    return [chapter.time_ms for chapter in chapters]


def sound_first(picture: Path, out: Path, *, late: float) -> Path:
    """``picture`` (4 s) with a sound that starts ``late`` seconds before it, as a television
    capture does.
    """
    command = [
        "ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-itsoffset", str(late), "-i", str(picture),
        "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={4 + late}",
        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "ac3", str(out),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=120)
    return out


class TestOgm:
    def test_the_times_and_the_names_of_an_ogm_file(self) -> None:
        content = (
            "CHAPTER01=00:00:00.000\r\nCHAPTER01NAME=Intro\r\n"
            "CHAPTER02=00:05:00.5\r\nCHAPTER02NAME=a=b; c\r\n"
        )
        assert parsed(content).format is ChapterFileFormat.OGM
        assert entries(content) == [(0, "Intro"), (300_500, "a=b; c")]

    def test_names_may_come_first_in_lower_case_with_a_comma(self) -> None:
        content = "chapter02name=Two\nchapter02=0:05:00,000\nchapter01=00:00:00.000\n"
        assert sorted(entries(content)) == [(0, ""), (300_000, "Two")]

    def test_languages_and_links_are_left_out(self) -> None:
        content = "CHAPTER01=00:00:01.000\nCHAPTER01LANGUAGE=eng\nCHAPTER01URL=https://x.test\n"
        assert entries(content) == [(1000, "")]

    def test_nine_decimals_are_rounded_down_to_the_millisecond(self) -> None:
        assert entries("CHAPTER1=00:00:01.999999999\n") == [(1999, "")]

    @pytest.mark.parametrize(
        ("content", "line"),
        [
            ("CHAPTER01=00:00:00.000\nsomething else\n", 2),
            ("CHAPTER01=00:61:00.000\n", 1),
            ("CHAPTER01=00:00:00.000\nCHAPTER02NAME=x\n", 2),
            ("CHAPTER01=00:00:00.000\nCHAPTER01=00:01:00.000\n", 2),
            ("CHAPTER01=00:00:00.000\nCHAPTER01NAME=a\nCHAPTER01NAME=b\n", 3),
        ],
    )
    def test_a_line_that_is_not_understood_stops_the_reading(self, content: str, line: int) -> None:
        with pytest.raises(ChapterFileError, match=f"ligne {line}"):
            parsed(content)

    @pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "cp1252"])
    def test_the_encodings_of_a_text_file(self, encoding: str) -> None:
        content = "CHAPTER01=00:00:00.000\nCHAPTER01NAME=Début\n".encode(encoding)
        assert entries(content) == [(0, "Début")]


class TestMatroska:
    XML = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE Chapters SYSTEM "matroskachapters.dtd">\n'
        "<Chapters><EditionEntry><ChapterAtom>"
        "<ChapterTimeStart>00:00:00.000000000</ChapterTimeStart>"
        "<ChapterDisplay><ChapterString>Un</ChapterString></ChapterDisplay>"
        "<ChapterAtom><ChapterTimeStart>00:00:30.000</ChapterTimeStart></ChapterAtom>"
        "</ChapterAtom>"
        "<ChapterAtom><ChapterTimeStart>00:01:00.041708333</ChapterTimeStart></ChapterAtom>"
        "<ChapterAtom><ChapterTimeStart>00:02:00.000</ChapterTimeStart>"
        "<ChapterFlagHidden>1</ChapterFlagHidden></ChapterAtom>"
        "<ChapterAtom><ChapterTimeStart>00:03:00.000</ChapterTimeStart>"
        "<ChapterFlagEnabled>0</ChapterFlagEnabled></ChapterAtom>"
        "</EditionEntry></Chapters>"
    )

    def test_the_atoms_of_the_edition_without_sub_chapters_hidden_or_disabled(self) -> None:
        found = parsed(self.XML)
        assert found.format is ChapterFileFormat.MATROSKA
        assert [(e.at, e.name) for e in found.entries] == [(0, "Un"), (60_041, "")]

    def test_the_default_edition_is_taken(self) -> None:
        content = (
            "<Chapters>"
            "<EditionEntry><ChapterAtom><ChapterTimeStart>00:00:01.000</ChapterTimeStart>"
            "</ChapterAtom></EditionEntry>"
            "<EditionEntry><EditionFlagDefault>1</EditionFlagDefault>"
            "<ChapterAtom><ChapterTimeStart>00:00:02.000</ChapterTimeStart></ChapterAtom>"
            "</EditionEntry></Chapters>"
        )
        assert entries(content) == [(2000, "")]

    def test_the_declared_encoding_is_followed(self) -> None:
        content = (
            '<?xml version="1.0" encoding="ISO-8859-1"?><Chapters><EditionEntry><ChapterAtom>'
            "<ChapterTimeStart>00:00:00.000</ChapterTimeStart><ChapterDisplay>"
            "<ChapterString>Été</ChapterString></ChapterDisplay></ChapterAtom>"
            "</EditionEntry></Chapters>"
        ).encode("iso-8859-1")
        assert entries(content) == [(0, "Été")]

    @pytest.mark.parametrize(
        "content",
        [
            "<chapters><chapter/></chapters>",
            "<Chapters></Chapters>",
            '<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaa">]>'
            "<Chapters><EditionEntry>&a;</EditionEntry></Chapters>",
            "<Chapters><EditionEntry><ChapterAtom><ChapterTimeStart>soon</ChapterTimeStart>"
            "</ChapterAtom></EditionEntry></Chapters>",
            "<Chapters>\n<EditionEntry>\n",  # cut short right after a line: none to name
        ],
    )
    def test_other_xml_is_refused(self, content: str) -> None:
        with pytest.raises(ChapterFileError, match="Matroska"):
            parsed(content)

    @pytest.mark.parametrize(
        ("content", "line", "text"),
        [
            ("<Chapters><EditionEntry>", 1, "<Chapters><EditionEntry>"),
            ("<Chapters>\r\n<EditionEntry>\r\n</EditionEntri>\r\n", 3, "</EditionEntri>"),
            ("<Chapters>\n<EditionEntry>\n<ChapterAt", 3, "<ChapterAt"),
            # an entity of a DTD that is not read, whose text would be lost without a word
            (
                '<!DOCTYPE Chapters SYSTEM "x.dtd">\n<Chapters>a&b;c</Chapters>',
                2,
                "<Chapters>a&b;c</Chapters>",
            ),
        ],
    )
    def test_xml_that_does_not_parse_names_the_line_of_the_fault(
        self, content: str, line: int, text: str
    ) -> None:
        with pytest.raises(ChapterFileError, match=f"ligne {line} : « {text} »"):
            parsed(content)

    @pytest.mark.parametrize(
        ("atoms_before", "atoms_after", "shown"),
        [
            (40, 0, "A & B</ChapterString>"),  # far in the line: shown from just before
            (0, 40, "<Chapters><EditionEntry><ChapterString>A & B"),  # near: from the start
        ],
    )
    def test_a_long_line_of_xml_shows_the_fault(
        self, atoms_before: int, atoms_after: int, shown: str
    ) -> None:
        atom = "<ChapterAtom><ChapterString>Séquence d'été</ChapterString></ChapterAtom>"
        content = (
            f"<Chapters><EditionEntry>{atom * atoms_before}<ChapterString>A & B</ChapterString>"
            f"{atom * atoms_after}</EditionEntry></Chapters>"
        )
        with pytest.raises(ChapterFileError) as refused:
            parsed(content)
        message = str(refused.value)
        assert "ligne 1 : « " in message
        assert shown in message
        assert len(message) < 130  # a part of the line, not the whole

    @pytest.mark.parametrize(
        ("content", "shown"),
        [
            # a byte that is not UTF-8 makes the application read the whole file as
            # Windows-1252, while the parser counts its columns in UTF-8
            (
                ("<Chapters><EditionEntry>" + "<ChapterString>été</ChapterString>" * 40).encode()
                + b"<ChapterString>caf\xe9</ChapterString></EditionEntry></Chapters>",
                "caf\ufffd",
            ),
            # declared in ISO-8859-1, written in UTF-8: the parser reads it as declared
            (
                (
                    '<?xml version="1.0" encoding="ISO-8859-1"?><Chapters><EditionEntry>'
                    + "<ChapterString>été</ChapterString>" * 40
                    + "<ChapterString>A & B</ChapterString></EditionEntry></Chapters>"
                ).encode(),
                "A & B",
            ),
            # declared in UTF-16 and written in UTF-8: the parser refuses the declaration
            (
                b'<?xml version="1.0" encoding="UTF-16"?><Chapters></Chapters>',
                'encoding="UTF-16"',
            ),
            # a codec that is not of a byte a character is never run on the file
            (
                b'<?xml version="1.0" encoding="punycode" bad?><Chapters></Chapters>',
                'encoding="punycode"',
            ),
            # declared utf-8-sig (as ElementTree writes it under that name), then faulty
            (
                (
                    '\ufeff<?xml version="1.0" encoding="utf-8-sig"?><Chapters><EditionEntry>'
                    "<ChapterString>Générique</ChapterString></x>"
                ).encode(),
                "Générique",
            ),
            # cut short, with blanks at the end of its long line
            (
                b"<Chapters><EditionEntry>" + b"<ChapterAtom></ChapterAtom>" * 4 + b" " * 40,
                "</ChapterAtom>",
            ),
        ],
    )
    def test_a_long_line_of_xml_shows_the_fault_in_any_encoding(
        self, content: bytes, shown: str
    ) -> None:
        with pytest.raises(ChapterFileError) as refused:
            parse_chapter_file(content, "c.xml")
        assert shown in str(refused.value)

    @pytest.mark.parametrize("mark", [b"", codecs.BOM_UTF8], ids=["no mark", "mark"])
    @pytest.mark.parametrize("encoding", ["UTF8", "utf_8", "UTF-8", "utf-8-sig"])
    def test_utf_8_is_read_under_any_of_its_names(self, encoding: str, mark: bytes) -> None:
        content = (
            mark
            + (
                f'<?xml version="1.0" encoding="{encoding}"?><Chapters><EditionEntry><ChapterAtom>'
                "<ChapterTimeStart>00:00:00.000</ChapterTimeStart><ChapterDisplay>"
                "<ChapterString>Séquence d'été</ChapterString></ChapterDisplay></ChapterAtom>"
                "</EditionEntry></Chapters>"
            ).encode()
        )
        [entry] = parse_chapter_file(content, "c.xml").entries
        assert entry.name == "Séquence d'été"

    @pytest.mark.parametrize(
        "declared", [None, "UTF-8", "utf-8-sig", "ISO-8859-1", "windows-1252", "us-ascii"]
    )
    @pytest.mark.parametrize("atoms", [0, 40], ids=["short line", "long line"])
    def test_a_utf_8_mark_is_not_quoted_with_the_faulty_line(
        self, declared: str | None, atoms: int
    ) -> None:
        head = "" if declared is None else f'<?xml version="1.0" encoding="{declared}"?>'
        content = f"{head}<Chapters>{'<ChapterAtom></ChapterAtom>' * atoms}</x>".encode("ascii")
        messages = []
        for data in (content, codecs.BOM_UTF8 + content):
            with pytest.raises(ChapterFileError) as refused:
                parse_chapter_file(data, "c.xml")
            messages.append(str(refused.value))
        assert messages[1] == messages[0]  # the parser counts the columns of the mark

    @pytest.mark.parametrize("name", ["utf-16-le", "utf-16-be"])
    def test_a_utf_16_file_is_read_with_the_text_that_was_checked(self, name: str) -> None:
        mark = codecs.BOM_UTF16_LE if name == "utf-16-le" else codecs.BOM_UTF16_BE
        content = f'<?xml version="1.0" encoding="UTF-16"?><Chapters>{self.EDITION}</Chapters>'
        assert entries(mark + content.encode(name)) == [(0, "")]
        with pytest.raises(ChapterFileError, match="</x>"):  # its faulty line, as text
            parse_chapter_file(mark + "<Chapters></x>".encode(name), "c.xml")
        # A declaration of a byte a character switches the parser in the middle of the file:
        # what follows, an entity, must be checked as the parser would read it
        head = '<?xml version="1.0" encoding="windows-1252"?>'.encode(name)
        rest = (
            '<!DOCTYPE Chapters [<!ENTITY a "entity expanded">]><Chapters><EditionEntry>'
            "<ChapterAtom><ChapterTimeStart>00:00:00.000</ChapterTimeStart><ChapterDisplay>"
            "<ChapterString>&a;</ChapterString></ChapterDisplay></ChapterAtom>"
            "</EditionEntry></Chapters>"
        ).encode("ascii")
        with pytest.raises(ChapterFileError):
            parse_chapter_file(mark + head + rest, "c.xml")

    #: One chapter at 0: with it, only what a refusal looks for can refuse a file.
    EDITION = (
        "<EditionEntry><ChapterAtom><ChapterTimeStart>00:00:00.000</ChapterTimeStart>"
        "</ChapterAtom></EditionEntry>"
    )

    def test_an_attribute_default_that_every_element_would_copy_is_refused(self) -> None:
        content = (
            f'<!DOCTYPE Chapters [<!ATTLIST a d CDATA "{"x" * 1000}">]>'
            f"<Chapters>{self.EDITION}{'<a/>' * 100}</Chapters>"
        )
        with pytest.raises(ChapterFileError, match="Matroska"):
            parsed(content)

    def test_the_namespaces_of_an_xml_are_not_processed(self) -> None:
        # Processed, an address is copied into the name of every element and attribute of its
        # prefix, minutes for a file of 1 MiB; and the root here would be "{uuu…}Chapters"
        head = f'<Chapters xmlns="{"u" * 100_000}" xmlns:p="{"v" * 100_000}">'
        assert entries(f'{head}{self.EDITION}<p:x p:a=""/></Chapters>') == [(0, "")]

    @pytest.mark.parametrize(
        "head",
        [
            # as mkvextract writes it, its DOCTYPE in a comment
            '<?xml version="1.0"?>\n'
            '<!-- <!DOCTYPE Chapters SYSTEM "matroskachapters.dtd"> -->\n<Chapters>',
            '<Chapters xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
        ],
        ids=["mkvextract", "namespace"],
    )
    def test_what_tools_write_around_the_chapters_is_read(self, head: str) -> None:
        assert entries(f"{head}{self.EDITION}</Chapters>") == [(0, "")]

    @pytest.mark.parametrize(
        "content",
        [
            f"<Chapters>{EDITION}</Chapters>",
            f"<Tags>{EDITION}</Tags>",
            "<Chapters>\n<EditionEntry>",
            '<!DOCTYPE Chapters SYSTEM "x.dtd"><Chapters>a&b;c</Chapters>',
        ],
        ids=["read", "another root", "a fault", "an entity of a DTD not read"],
    )
    def test_nothing_of_a_reading_waits_for_the_garbage_collector(self, content: str) -> None:
        # A cycle keeps the tree of a file of 1 MiB, tens of MB, until a full collection
        gc.collect()
        gc.disable()
        try:
            with suppress(ChapterFileError):
                parsed(content)
            assert gc.collect() == 0
        finally:
            gc.enable()

    def test_a_text_cut_by_comments_is_read_whole(self) -> None:
        content = (
            "<Chapters><EditionEntry><ChapterAtom><ChapterTimeStart>00:00:<!-- s -->05.000"
            "</ChapterTimeStart><ChapterDisplay><ChapterString>Un<?a b?>Deux<!---->Trois"
            "</ChapterString></ChapterDisplay></ChapterAtom></EditionEntry></Chapters>"
        )
        assert entries(content) == [(5000, "UnDeuxTrois")]


class TestFfmetadata:
    def test_times_in_their_own_time_base_and_escaped_names(self) -> None:
        content = (
            ";FFMETADATA1\ntitle=x\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=5005\n"
            "title=Intro \\= a\\;b\n[CHAPTER]\nSTART=5005000000\nEND=9000000000\ntitle=Second\n"
            "[STREAM]\ntitle=no\n"
        )
        assert parsed(content).format is ChapterFileFormat.FFMETADATA
        assert entries(content) == [(0, "Intro = a;b"), (5005, "Second")]

    def test_a_tag_of_a_chapter_is_never_taken_for_its_line(self) -> None:
        content = ";FFMETADATA1\n[CHAPTER]\nSTART=5\nline=abc\nTIMEBASE=1/1\n"
        assert entries(content) == [(5000, "")]

    @pytest.mark.parametrize(
        ("tags", "line"),
        [
            ("START=abc", 3),
            ("TIMEBASE=1/0\nSTART=1", 3),
            ("START=1\nTIMEBASE=x", 4),
            ("END=5", 2),  # no START: the line of the section
            ("START=" + "9" * 5000, 3),
            ("line=999\nSTART=x", 4),
            ("TIMEBASE=1/1\nSTART=99999999999", 4),  # past the last instant of a timecode
        ],
    )
    def test_a_chapter_without_a_usable_start_is_refused(self, tags: str, line: int) -> None:
        with pytest.raises(ChapterFileError, match=f"ligne {line} :"):
            parsed(f";FFMETADATA1\n[CHAPTER]\n{tags}\n")


class TestInstants:
    def test_hours_minutes_and_names_after_any_separator(self) -> None:
        content = (
            "# made by hand\n00:00:00.000 Start\n0:05:00 Next\n12:34,500 SRT comma\n"
            "00:20:00,1984\n1:00:00;Last\n"
        )
        assert parsed(content).format is ChapterFileFormat.TIMECODES
        assert entries(content) == [
            (0, "Start"),
            (300_000, "Next"),
            (754_500, "SRT comma"),
            (1_200_000, "1984"),
            (3_600_000, "Last"),
        ]

    @pytest.mark.parametrize(
        ("line", "time", "name"),
        [
            ("00:05:00,5", 300_500, ""),
            ("00:05:00,50 Fin", 300_500, "Fin"),
            ("00:00:01,041708333", 1041, ""),
            ("00:20:00,1984", 1_200_000, "1984"),
            ("00:05:00, 5", 300_000, "5"),
        ],
    )
    def test_a_comma_of_a_decimal_is_read_as_the_window_reads_it(
        self, line: str, time: int, name: str
    ) -> None:
        assert entries(line) == [(time, name)]

    def test_a_long_run_of_spaces_is_read_at_once(self) -> None:
        line = "0:00 a" + " " * 500_000 + "x"
        assert entries(line) == [(0, "a")]

    def test_the_list_of_a_video_page(self) -> None:
        assert entries("0:00 - Intro\n1:23 - Main\n") == [(0, "Intro"), (83_000, "Main")]

    @pytest.mark.parametrize(
        "content",
        [
            "00:00:00.000;00:05:00.000;00:10:00.000\n",  # several on a line
            "1\n00:00:01,000 --> 00:00:02,000\nHello\n",  # SRT
            "WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nHello\n",
            'FILE "x.wav" WAVE\n  TRACK 01 AUDIO\n    INDEX 01 00:00:00\n',  # CUE
            "1 00:00:00:00 Opening\n",
            "12.5\n30.0\n",  # seconds with decimals are not an instant
            "00:00:99.000\n",
        ],
    )
    def test_what_is_not_a_list_of_instants_is_refused(self, content: str) -> None:
        with pytest.raises(ChapterFileError):
            parsed(content)

    @pytest.mark.parametrize(
        "content", ["00:00:10:12 Opening\n", "00:05:00;12 Drop frame\n", "00:00:00;00\n"]
    )
    def test_hours_minutes_seconds_and_pictures_are_said_not_to_be_read(self, content: str) -> None:
        with pytest.raises(ChapterFileError, match="HH:MM:SS:images"):
            parsed(content)


class TestPictureNumbers:
    def test_numbers_with_names_after_any_separator(self) -> None:
        content = "0\n1500\n3000 Third\n4500,Fourth\n6000;Fifth\n7500 - Sixth\n"
        assert parsed(content).format is ChapterFileFormat.PICTURES
        assert entries(content) == [
            (0, ""),
            (1500, ""),
            (3000, "Third"),
            (4500, "Fourth"),
            (6000, "Fifth"),
            (7500, "Sixth"),
        ]

    def test_the_picture_types_of_a_qpfile_are_not_names(self) -> None:
        assert entries("0 I\n1500 I -1\n3000 K\n") == [(0, ""), (1500, ""), (3000, "")]

    @pytest.mark.parametrize("content", ["1234 2345\n", "0, 1500, 3000\n"])
    def test_two_numbers_on_a_line_are_refused(self, content: str) -> None:
        with pytest.raises(ChapterFileError, match="ligne 1"):
            parsed(content)

    def test_numbers_and_instants_do_not_mix(self) -> None:
        with pytest.raises(ChapterFileError, match="ligne 2"):
            parsed("0\n00:05:00.000\n")


class TestFiles:
    @pytest.mark.parametrize(
        "content", [bytes(range(256)) * 10, b"{\\rtf1 hello}", b"CHAPTER01=00:00:00\x00"]
    )
    def test_what_is_not_text_is_refused(self, content: bytes) -> None:
        with pytest.raises(ChapterFileError, match="texte"):
            parsed(content)

    def test_a_file_without_chapter_is_refused(self) -> None:
        with pytest.raises(ChapterFileError, match="Aucun chapitre"):
            parsed("\n\n# nothing\n")

    def test_a_file_too_large_is_refused_without_being_read_whole(self, tmp_path: Path) -> None:
        path = tmp_path / "big.txt"
        path.write_bytes(b"0\n" * (CHAPTER_FILE_LIMIT // 2 + 1))
        with pytest.raises(ChapterFileError, match="trop gros"):
            read_chapter_file(path)

    def test_a_file_that_cannot_be_read_says_why(self, tmp_path: Path) -> None:
        with pytest.raises(ChapterFileError, match="Lecture impossible"):
            read_chapter_file(tmp_path / "missing.txt")

    def test_a_name_loses_its_control_characters_and_is_cut(self) -> None:
        name = "a\tb " + "x" * 300
        [(_, read)] = entries(f"CHAPTER01=00:00:00.000\nCHAPTER01NAME={name}\n")
        assert read.startswith("a b x")
        assert len(read) == NAME_LIMIT

    def test_the_error_is_a_chapter_error(self) -> None:
        # the window catches ValueError for every change of chapters
        assert issubclass(ChapterFileError, ChapterError)
        assert issubclass(ChapterFileError, ValueError)


class TestForAVideo:
    def test_pictures_are_read_at_the_rate_of_the_video(self) -> None:
        found = parsed("0\n24\n24000\n")
        at_ntsc = chapters_from_file(found, name="liste.txt", duration_ms=None, rate=FPS_23_976)
        assert times(at_ntsc.chapters) == [0, 1001, 1_001_000]
        assert at_ntsc.rate == FPS_23_976
        at_25 = chapters_from_file(found, name="liste.txt", duration_ms=None, rate=FPS_25)
        assert times(at_25.chapters) == [0, 960, 960_000]

    @pytest.mark.parametrize(
        "rate", [FPS_23_976, FrameRate(24), FPS_25, FPS_29_97, FPS_50, FPS_59_94]
    )
    def test_the_instant_of_a_picture_is_that_picture_in_the_editor(self, rate: FrameRate) -> None:
        source = FrameSource(
            path=Path("x.mkv"),
            stream=0,
            duration_ms=10 * 3_600_000,
            fps=Fraction(rate.numerator, rate.denominator),
            interlaced=False,
            stamp=(0, 0),
        )
        numbers = list(range(0, 300_000, 997))
        entries_ = tuple(ChapterEntry(at=n) for n in numbers)
        found = ChapterFile(ChapterFileFormat.PICTURES, entries_)
        chapters = chapters_from_file(found, name="liste.txt", duration_ms=None, rate=rate).chapters
        assert [frame_index(source, chapter.time_ms) for chapter in chapters] == numbers

    def test_sorted_without_the_repeated_and_those_after_the_end(self) -> None:
        found = parsed("00:00:30 B\n00:00:00\n00:00:30\n00:02:00 late\n00:01:00\n")
        imported = chapters_from_file(found, name="liste.txt", duration_ms=60_000)
        assert [(c.time_ms, c.name) for c in imported.chapters] == [
            (0, "Chapitre 1"),
            (30_000, "B"),
        ]
        assert (imported.beyond, imported.repeated) == (2, 1)

    def test_a_named_chapter_wins_over_an_unnamed_one_at_the_same_instant(self) -> None:
        found = parsed("0:10\n0:10 Named\n")
        [chapter] = chapters_from_file(found, name="liste.txt", duration_ms=None).chapters
        assert chapter.name == "Named"

    def test_nothing_before_the_end_is_an_error(self) -> None:
        with pytest.raises(ChapterFileError, match=r"« liste\.txt ».*avant la fin"):
            chapters_from_file(parsed("0:10\n"), name="liste.txt", duration_ms=5000)

    def test_more_chapters_than_a_title_takes_are_refused(self) -> None:
        found = parsed("".join(f"{n}\n" for n in range(0, 100_000, 100)))
        with pytest.raises(ChapterFileError, match=r"« liste\.txt » a 1000 chapitres.*999"):
            chapters_from_file(found, name="liste.txt", duration_ms=None, rate=FPS_25)

    def test_a_picture_that_starts_late_moves_every_picture_but_the_first(self) -> None:
        found = parsed("0\n1\n25\n")
        imported = chapters_from_file(
            found, name="liste.txt", duration_ms=None, rate=FPS_25, offset_ms=1000
        )
        assert times(imported.chapters) == [0, 1040, 2000]

    def test_picture_numbers_need_a_rate(self) -> None:
        with pytest.raises(ValueError, match="rate"):
            chapters_from_file(parsed("0\n"), name="liste.txt", duration_ms=None)

    def test_the_end_of_the_picture_counts_when_it_comes_before_that_of_the_file(self) -> None:
        video = VideoStreamInfo(codec="h264", width=1920, height=1080, duration_ms=9000)
        media = MediaInfo(path=Path("v.mkv"), duration_ms=10_000, video=video)
        assert chapter_limit_ms(media) == 9000
        assert chapter_limit_ms(MediaInfo(path=Path("v.mkv"), duration_ms=10_000)) == 10_000
        assert chapter_limit_ms(None) is None

    def test_a_picture_that_starts_late_ends_later_than_its_length(self) -> None:
        # 10 s of pictures that start a second after the sound
        video = VideoStreamInfo(
            codec="h264", width=1920, height=1080, duration_ms=10_000, end_ms=11_000
        )
        media = MediaInfo(path=Path("v.mp4"), duration_ms=11_004, video=video)
        limit = chapter_limit_ms(media)
        assert limit == 11_000
        instants = chapters_from_file(
            parsed("0:00\n0:10.500\n"), name="liste.txt", duration_ms=limit
        )
        assert times(instants.chapters) == [0, 10_500]
        pictures = chapters_from_file(
            parsed("0\n249\n250\n"),
            name="liste.txt",
            duration_ms=limit,
            rate=FPS_25,
            offset_ms=1000,
        )
        assert times(pictures.chapters) == [0, 10_960]
        assert pictures.beyond == 1


class TestPictureRate:
    def video(self, **fields: object) -> VideoStreamInfo:
        values: dict[str, object] = {"codec": "h264", "width": 1920, "height": 1080}
        return VideoStreamInfo(**{**values, **fields})  # type: ignore[arg-type]

    def test_the_rate_of_the_analysis(self) -> None:
        assert picture_rate(self.video(frame_rate=FPS_25), "Film") == FPS_25

    @pytest.mark.parametrize("video", [None, "without rate"])
    def test_an_unknown_rate_is_refused(self, video: str | None) -> None:
        with pytest.raises(ChapterFileError, match="inconnue"):
            picture_rate(None if video is None else self.video(), "Film")

    def test_a_variable_rate_is_refused(self) -> None:
        video = self.video(frame_rate=FPS_29_97, average_frame_rate=FrameRate(12))
        with pytest.raises(ChapterFileError, match="constante"):
            picture_rate(video, "Film")

    def test_a_grid_of_times_is_not_a_rate(self) -> None:
        with pytest.raises(ChapterFileError, match="constante"):
            picture_rate(self.video(frame_rate=FrameRate(90_000)), "Film")


class TestImport:
    def test_a_file_becomes_the_chapters_of_the_video(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # no video is there: ffprobe is not asked where its picture starts
        monkeypatch.setattr(chapter_files, "probe_delay", lambda video: PictureDelay())
        path = tmp_path / "frames.txt"
        path.write_text("0\n250\n9000 after\n", encoding="utf-8")
        video = VideoStreamInfo(codec="h264", width=1920, height=1080, frame_rate=FPS_25)
        media = MediaInfo(path=tmp_path / "v.mkv", duration_ms=60_000, video=video)
        imported = import_chapters(path, media, "Film")
        assert times(imported.chapters) == [0, 10_000]
        assert imported.rate == FPS_25
        assert summary(imported) == (
            "2 chapitres importés du fichier — numéros d'images lus à 25 i/s — 1 laissé de côté : "
            "après la fin de la vidéo."
        )

    def test_picture_numbers_need_a_video_that_ffprobe_reads(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def unreadable(video: Path) -> PictureDelay:
            raise ProbeError(f"« {video.name} » : illisible")

        monkeypatch.setattr(chapter_files, "probe_delay", unreadable)
        path = tmp_path / "frames.txt"
        path.write_text("0\n", encoding="utf-8")
        video = VideoStreamInfo(codec="h264", width=1920, height=1080, frame_rate=FPS_25)
        media = MediaInfo(path=tmp_path / "v.mkv", duration_ms=60_000, video=video)
        with pytest.raises(ChapterFileError, match=r"« v\.mkv » : illisible"):
            import_chapters(path, media, "Film")

    @pytest.mark.parametrize(
        ("rate", "late_s", "editor_s", "at_100"),
        [
            (FPS_25, 0.01, 0.0, 4010),  # however little: the chapter editor counts it
            (FPS_25, 0.12 - 0.1, 0.0, 4020),
            (FPS_23_976, 0.021, 0.0, 4191),
            (FPS_59_94, 0.012, 0.0, 1680),
            (FPS_25, 1.0, 1.0, 4000),  # a transport stream: its editor starts with the picture
        ],
    )
    def test_the_delay_of_the_picture_on_the_clock_of_the_editor_is_added(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        rate: FrameRate,
        late_s: float,
        editor_s: float,
        at_100: int,
    ) -> None:
        delay = PictureDelay(picture_s=late_s, editor_s=editor_s)
        monkeypatch.setattr(chapter_files, "probe_delay", lambda video: delay)
        path = tmp_path / "frames.txt"
        path.write_text("0\n100\n", encoding="utf-8")
        video = VideoStreamInfo(codec="h264", width=1920, height=1080, frame_rate=rate)
        media = MediaInfo(path=tmp_path / "v.mkv", duration_ms=60_000, video=video)
        assert times(import_chapters(path, media, "Film").chapters) == [0, at_100]

    @pytest.mark.integration
    @pytest.mark.usefixtures("real_tools")
    @pytest.mark.parametrize(
        ("container", "late", "expected"),
        [
            ("mkv", 1.0, [0, 1040, 2000, 3960]),
            ("mp4", 1.0, [0, 1040, 2000, 3960]),
            ("ts", 1.0, [0, 40, 1000, 2960]),  # its editor starts with the picture
            ("mkv", 0.01, [0, 50, 1010, 2970]),
            ("mp4", 0.01, [0, 50, 1010, 2970]),
        ],
    )
    def test_picture_numbers_are_the_pictures_of_the_editor_when_the_picture_starts_late(
        self,
        tmp_path: Path,
        numbered_clip: Callable[..., Path],
        reference_frames: Callable[[Path, int], list[bytes]],
        container: str,
        late: float,
        expected: list[int],
    ) -> None:
        picture = numbered_clip("mp4", seconds=4)  # 25 pictures a second
        source = sound_first(picture, tmp_path / f"film.{container}", late=late)
        listed = tmp_path / "frames.txt"
        listed.write_text("0\n1\n25\n74\n", encoding="utf-8")
        chapters = import_chapters(listed, probe_media(source), "Film").chapters
        # the AC-3 encoder puts 256 samples, 5 ms, before the sound: an ffmpeg that shifts an MKV
        # to keep its time stamps positive (that of the Linux CI) makes the picture that much later
        shift = times(chapters)[1] - expected[1]
        assert shift in ((0, 5) if container == "mkv" else (0,))
        assert times(chapters) == [0] + [time + shift for time in expected[1:]]
        pictures = reference_frames(picture, 64)
        assert [
            pictures.index(extract_frame(source, time / 1000, stream="V:0", width=64).rgba)
            for time in times(chapters)
        ] == [0, 1, 25, 74]

    def test_instants_need_no_analysis(self, tmp_path: Path) -> None:
        path = tmp_path / "list.txt"
        path.write_text("0:00 Start\n", encoding="utf-8")
        imported = import_chapters(path, None, "Film")
        assert [(c.time_ms, c.name) for c in imported.chapters] == [(0, "Start")]
        assert summary(imported) == "1 chapitre importé du fichier."
