"""Diagnosis of a finished disc: the judges, libbluray through ffprobe, and the report in words.

ffprobe is replaced by a runner that answers what the real one answers (its messages copied
from ffprobe 9 with libbluray 1.5.1): these tests do not depend on the ffmpeg of the machine.
The real one runs on real discs in ``tests/integration/test_disc_pipeline.py``.
"""

from __future__ import annotations

import json
import shutil
import struct
from collections.abc import Callable, Iterator, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from bdstyler import i18n
from bdstyler.core import diagnosis
from bdstyler.core.diagnosis import (
    Diagnosis,
    DiagnosisError,
    Libbluray,
    Line,
    Stream,
    diagnose,
    probe_libbluray,
    report,
    verdict,
)
from bdstyler.diagnostics import semantics
from bdstyler.diagnostics.semantics import Check
from bdstyler.diagnostics.udfcheck import UdfReport
from bdstyler.encoders.runner import ProcessResult
from bdstyler.models import Project
from bdstyler.tasks import BackendUnavailableError, OperationCancelled, TaskContext

PROTOCOLS = ["Supported file protocols:", "Input:", "  async", "  bluray", "  cache", "Output:"]
SHORT_DISC = "[bluray @ 000002839fe739c0] 0 usable playlists:\nbluray:{target}: I/O error"
NOT_A_DISC = (
    "../src/libbluray/disc/disc.c:437: error opening file BDMV/BACKUP/index.bdmv\n"
    "[bluray @ 000001d60b36e440] bd_open() failed\n"
    "bluray:{target}: I/O error"
)
LONG_DISC = (
    "[bluray @ 0x5581c0] 2 usable playlists:\n"
    "[bluray @ 0x5581c0] playlist 00001.mpls (0:03:05)\n"
    "[bluray @ 0x5581c0] playlist 00003.mpls (1:02:03)\n"
    "[bluray @ 0x5581c0] selected 00003.mpls"
)
STREAMS = {
    "streams": [
        {
            "id": "0x1011",
            "codec_name": "h264",
            "codec_type": "video",
            "width": 1920,
            "height": 1080,
        },
        {"id": "0x1100", "codec_name": "ac3", "codec_type": "audio", "tags": {"language": "fre"}},
        {"id": "0x1200", "codec_name": "hdmv_pgs_subtitle", "codec_type": "subtitle"},
        {"id": "0x1fff", "codec_name": "", "codec_type": "data"},
    ]
}


class FakeFfprobe:
    """Answers as ffprobe: its protocols, then what ``bluray:`` gives for the disc."""

    def __init__(
        self,
        *,
        protocols: Sequence[str] = PROTOCOLS,
        returncode: int = 0,
        stderr: str = "",
        stdout: object = None,
    ) -> None:
        self.protocols = protocols
        self.returncode, self.stderr, self.stdout = returncode, stderr, stdout
        self.commands: list[list[str]] = []
        self.cancels: list[object] = []

    def __call__(
        self,
        command: Sequence[str | Path],
        *,
        on_line: Callable[[str], None],
        cancel: object = None,
        check: bool = True,
        stderr_lines: int = 30,
    ) -> ProcessResult:
        arguments = [str(argument) for argument in command]
        self.commands.append(arguments)
        self.cancels.append(cancel)
        assert not check  # the return code is read, not raised
        if "-protocols" in arguments:
            for line in self.protocols:
                on_line(line)
            return ProcessResult(0, "")
        assert stderr_lines >= 1000  # every title listed is kept
        target = arguments[-1].removeprefix("bluray:")
        if self.stdout is not None:
            for line in json.dumps(self.stdout, indent=2).splitlines():
                on_line(line)
        return ProcessResult(self.returncode, self.stderr.format(target=target))


def probe(target: Path, fake: FakeFfprobe, cancel: Callable[[], bool] | None = None) -> Libbluray:
    return probe_libbluray(target, ffprobe="ffprobe", cancel=cancel, run=fake)


# --------------------------------------------------------------------------- #
# libbluray
# --------------------------------------------------------------------------- #
class TestLibbluray:
    def test_a_long_title_is_listed_and_read(self, tmp_path: Path) -> None:
        fake = FakeFfprobe(stderr=LONG_DISC, stdout=STREAMS)
        found = probe(tmp_path, fake, cancel=bool)
        assert found == Libbluray(
            opened=True,
            playlists=(("00001", 185), ("00003", 3723)),
            streams=(
                Stream("video", "h264", 1920, 1080),
                Stream("audio", "ac3", language="fre"),
                Stream("subtitle", "hdmv_pgs_subtitle"),
            ),  # without the null PID that ffprobe sometimes adds
        )
        assert fake.commands[1][:4] == ["ffprobe", "-hide_banner", "-v", "info"]
        assert fake.commands[1][-1] == f"bluray:{tmp_path}"
        assert fake.cancels == [bool, bool]

    def test_a_disc_without_a_title_of_3_minutes_is_opened_all_the_same(
        self, tmp_path: Path
    ) -> None:
        found = probe(tmp_path, FakeFfprobe(returncode=1, stderr=SHORT_DISC, stdout={}))
        assert found == Libbluray(opened=True)

    def test_what_libbluray_cannot_open_is_said_in_its_words(self, tmp_path: Path) -> None:
        found = probe(tmp_path, FakeFfprobe(returncode=1, stderr=NOT_A_DISC, stdout={}))
        assert found == Libbluray(problem="bd_open() failed")

    def test_a_silent_failure(self, tmp_path: Path) -> None:
        found = probe(tmp_path, FakeFfprobe(returncode=1))
        assert found == Libbluray(problem="aucun message")

    def test_an_ffprobe_without_libbluray(self, tmp_path: Path) -> None:
        fake = FakeFfprobe(protocols=["Input:", "  file", "  http"])
        found = probe(tmp_path, fake)
        assert found == Libbluray(skipped="le ffprobe utilisé est construit sans libbluray")
        assert len(fake.commands) == 1  # the disc is not opened

    def test_no_ffprobe(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(shutil, "which", lambda name, *args, **kwargs: None)
        found = probe_libbluray(tmp_path, run=FakeFfprobe())
        assert found.skipped is not None and found.skipped.startswith("ffprobe est introuvable")

    def test_an_ffprobe_that_cannot_start(self, tmp_path: Path) -> None:
        def broken(command: Sequence[str | Path], **kwargs: Any) -> ProcessResult:
            raise BackendUnavailableError("Impossible de lancer « ffprobe » : accès refusé")

        found = probe_libbluray(tmp_path, ffprobe="ffprobe", run=broken)
        assert found == Libbluray(skipped="Impossible de lancer « ffprobe » : accès refusé")

    def test_unreadable_streams_are_none(self, tmp_path: Path) -> None:
        fake = FakeFfprobe(stderr=LONG_DISC, stdout="pas du JSON")
        assert probe(tmp_path, fake).streams == ()


# --------------------------------------------------------------------------- #
# Diagnosis
# --------------------------------------------------------------------------- #
def index_file(titles: list[tuple[int, int]]) -> bytes:
    """An ``index.bdmv``: First Playback, Top Menu, then HDMV titles (playback, object)."""

    def entry(playback: int, movie_object: int) -> bytes:
        return struct.pack(">IHH4x", 1 << 30, playback << 14, movie_object)

    app_info = struct.pack(">I", 34) + bytes([0x00, 0x61]) + bytes(32)
    start = 8 + 8 + 24 + len(app_info)
    indexes = entry(0, 0) + entry(0, 0) + struct.pack(">H", len(titles))
    indexes += b"".join(entry(playback, number) for playback, number in titles)
    return (
        b"INDX0200"
        + struct.pack(">II", start, 0)
        + bytes(24)
        + app_info
        + struct.pack(">I", len(indexes))
        + indexes
    )


def movie_object_file() -> bytes:
    body = bytes(4) + struct.pack(">H", 1) + struct.pack(">HH", 0x8000, 0)
    return b"MOBJ0200" + struct.pack(">I", 0) + bytes(28) + struct.pack(">I", len(body)) + body


def write_disc(root: Path, *, index: bytes | None = None, backup: bool = True) -> Path:
    """A disc folder: an index, its movie object and their copies in ``BACKUP``."""
    files = {
        "index.bdmv": index_file([(0, 0)]) if index is None else index,
        "MovieObject.bdmv": movie_object_file(),
    }
    folders = [root / "BDMV", root / "BDMV" / "BACKUP"]
    for folder in folders if backup else folders[:1]:
        folder.mkdir(parents=True)
        for name, data in files.items():
            (folder / name).write_bytes(data)
    return root


@pytest.fixture
def skipped() -> FakeFfprobe:
    """An ffprobe without libbluray: the diagnosis is the judges' only."""
    return FakeFfprobe(protocols=[])


class TestFolder:
    def test_its_files_are_checked_with_one_another(
        self, tmp_path: Path, skipped: FakeFfprobe
    ) -> None:
        disc = write_disc(tmp_path / "DISQUE")
        found = diagnose(disc, ffprobe="ffprobe", run=skipped)
        assert (found.path, found.kind, found.compared, found.problems) == (
            disc,
            "folder",
            False,
            [],
        )
        assert found.disc is not None and len(found.disc["index"]["titles"]) == 1
        assert [check.text for check in found.checks] == [
            "index.bdmv: consistent lengths",
            "MovieObject.bdmv: consistent lengths",
            "BACKUP/index.bdmv identical to index.bdmv",
            "BACKUP/MovieObject.bdmv identical to MovieObject.bdmv",
        ]
        assert found.libbluray.skipped is not None

    def test_the_bdmv_folder_designates_its_disc(
        self, tmp_path: Path, skipped: FakeFfprobe
    ) -> None:
        disc = write_disc(tmp_path / "DISQUE")
        assert diagnose(disc / "BDMV", ffprobe="ffprobe", run=skipped).path == disc

    def test_a_fault_of_the_files_is_a_problem(self, tmp_path: Path, skipped: FakeFfprobe) -> None:
        disc = write_disc(tmp_path / "DISQUE")
        (disc / "BDMV" / "BACKUP" / "MovieObject.bdmv").write_bytes(b"MOBJ0100")
        found = diagnose(disc, ffprobe="ffprobe", run=skipped)
        assert found.problems == ["BACKUP/MovieObject.bdmv identical to MovieObject.bdmv"]

    def test_an_unreadable_disc_is_a_problem(self, tmp_path: Path, skipped: FakeFfprobe) -> None:
        disc = write_disc(tmp_path / "DISQUE", index=b"INDY0200" + bytes(100))
        found = diagnose(disc, ffprobe="ffprobe", run=skipped)
        assert (found.disc, found.checks) == (None, ())
        assert found.problems == ["signature b'INDY' instead of b'INDX'"]

    def test_compared_with_a_project(
        self, tmp_path: Path, sample_project: Project, skipped: FakeFfprobe
    ) -> None:
        disc = write_disc(tmp_path / "DISQUE")  # one title: the project asks for 2 films, 2 menus
        expected = diagnosis.expectations(sample_project)
        found = diagnose(disc, expected=expected, ffprobe="ffprobe", run=skipped)
        assert found.compared
        assert "index: 1 titles = 2 movies + 2 menus" in found.problems
        assert found.problems == semantics.failures(found.checks)

    def test_a_damaged_index_compared_with_a_project_is_a_problem(
        self, tmp_path: Path, sample_project: Project, skipped: FakeFfprobe
    ) -> None:
        """Zeroed bytes where the index lists its last title: the reader takes it for a title of
        a type it does not know, and a traceback ended the comparison.
        """
        index = index_file([(0, 0), (0, 0), (1, 0), (1, 0)])
        disc = write_disc(tmp_path / "DISQUE", index=index[:-12] + bytes(12))
        expected = diagnosis.expectations(sample_project)
        found = diagnose(disc, expected=expected, ffprobe="ffprobe", run=skipped)
        assert found.compared
        assert "title 4 (menu Chapitres): 'interactive' playback" in found.problems
        assert "title 3 (menu Menu principal): 'interactive' playback" not in found.problems
        assert report(found)  # put in words all the same

    def test_libbluray_opens_the_disc_folder(self, tmp_path: Path) -> None:
        disc = write_disc(tmp_path / "DISQUE")
        fake = FakeFfprobe(returncode=1, stderr=NOT_A_DISC)
        found = diagnose(disc / "BDMV", ffprobe="ffprobe", run=fake)
        assert fake.commands[-1][-1] == f"bluray:{disc}"
        assert found.problems == ["libbluray : bd_open() failed"]

    def test_a_folder_that_is_not_a_disc(self, tmp_path: Path, skipped: FakeFfprobe) -> None:
        with pytest.raises(DiagnosisError, match=r"BDMV/index\.bdmv est introuvable"):
            diagnose(tmp_path, ffprobe="ffprobe", run=skipped)

    def test_nothing_there(self, tmp_path: Path, skipped: FakeFfprobe) -> None:
        with pytest.raises(DiagnosisError, match="est introuvable"):
            diagnose(tmp_path / "absent", ffprobe="ffprobe", run=skipped)


class TestProgress:
    def test_the_reading_then_libbluray(self, tmp_path: Path, skipped: FakeFfprobe) -> None:
        disc = write_disc(tmp_path / "DISQUE")
        (disc / "BDMV" / "STREAM").mkdir()
        (disc / "BDMV" / "STREAM" / "00001.m2ts").write_bytes(bytes(192 * 10))
        reports: list[tuple[str, float]] = []
        context = TaskContext(progress=lambda text, share: reports.append((text, share)))
        diagnose(disc, context=context, ffprobe="ffprobe", run=skipped)
        assert reports == [
            ("Lecture du disque…", 0.0),
            ("Lecture du disque…", 0.0),  # start of the clip
            ("Lecture du disque…", 0.9),  # end of the clip
            ("Ouverture par libbluray…", 0.9),
        ]

    def test_a_stop_asked_stops_the_reading(self, tmp_path: Path, skipped: FakeFfprobe) -> None:
        disc = write_disc(tmp_path / "DISQUE")
        reports: list[float] = []
        context = TaskContext(
            progress=lambda text, share: reports.append(share), cancel=lambda: bool(reports)
        )
        with pytest.raises(OperationCancelled):
            diagnose(disc, context=context, ffprobe="ffprobe", run=skipped)
        assert skipped.commands == []  # stopped before libbluray


class TestImage:
    @pytest.fixture
    def image(self, tmp_path: Path) -> Path:
        pytest.importorskip("udfkit")
        from bdstyler.encoders.iso import UdfkitBackend

        disc = write_disc(tmp_path / "DISQUE")
        backend = UdfkitBackend(date=datetime(2026, 12, 4, tzinfo=UTC))
        return backend.build(disc, "DIAGNOSTIC", tmp_path / "disque.iso").path

    def test_its_udf_structures_then_libbluray(self, image: Path) -> None:
        fake = FakeFfprobe(returncode=1, stderr=SHORT_DISC)
        found = diagnose(image, ffprobe="ffprobe", run=fake)
        assert (found.kind, found.path, found.problems) == ("image", image, [])
        assert found.udf is not None and found.udf.revision == 0x0250
        assert found.libbluray == Libbluray(opened=True)
        assert fake.commands[-1][-1] == f"bluray:{image}"

    def test_a_file_that_is_not_an_image(self, tmp_path: Path, skipped: FakeFfprobe) -> None:
        image = tmp_path / "vide.iso"
        image.write_bytes(bytes(2048 * 600))
        found = diagnose(image, ffprobe="ffprobe", run=skipped)
        assert found.udf is not None and found.udf.revision is None
        assert found.problems == list(found.udf.problems) != []

    def test_a_project_needs_the_folder(
        self, tmp_path: Path, sample_project: Project, skipped: FakeFfprobe
    ) -> None:
        image = tmp_path / "vide.iso"
        image.write_bytes(bytes(2048))
        expected = diagnosis.expectations(sample_project)
        with pytest.raises(DiagnosisError, match="demande le dossier du disque"):
            diagnose(image, expected=expected, ffprobe="ffprobe", run=skipped)


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #
def playlist(seconds: float, streams: list[tuple[str, str]], chapters: int) -> dict[str, Any]:
    """A PlayList read back: one item, its streams (kind, attributes in hexadecimal)."""
    return {
        "items": [
            {
                "duration_s": seconds,
                "streams": [{"kind": kind, "attr": attr} for kind, attr in streams],
            }
        ],
        "marks": [{"type": 1}] * chapters + [{"type": 2}],  # a link point is not a chapter
    }


DISC = {
    "index": {
        "titles": [{"playback": "movie"}, {"playback": "movie"}, {"playback": "interactive"}]
    },
    "playlists": {
        # audio: format byte, then the language; subtitles: the language
        "00001": playlist(
            3723.4,
            [("video", "61"), ("audio", "31667265"), ("audio", "31656e67"), ("pg", "667265")],
            12,
        ),
        "00002": playlist(30, [("video", "61"), ("audio", "31")], 1),
        "00003": playlist(1, [("video", "61"), ("ig", "667265")], 1),
    },
    "streams": {"00001": {"bytes": 4_000_000_000}, "00002": {"bytes": 370_000_000}},
}


def texts(lines: Sequence[Line]) -> list[str]:
    return [line.text for line in lines]


def sections(found: Diagnosis) -> dict[str, tuple[Line, ...]]:
    return {section.title: section.lines for section in report(found)}


class TestReport:
    def test_a_folder_in_words(self) -> None:
        checks = (Check(True, "index.bdmv: consistent lengths"), Check(False, "clip 00001: …"))
        found = Diagnosis(Path("DISQUE"), "folder", disc=DISC, checks=checks)
        assert verdict(found) == "1 problème trouvé."
        report_ = sections(found)
        assert list(report_) == [
            "Contenu",
            "Juges indépendants",
            "libbluray",
            "Limites",
            "Détail des contrôles",
        ]
        assert texts(report_["Contenu"]) == [
            "Index : 2 films et 1 menu.",
            "00001.mpls : 1:02:03, 12 chapitres, 2 pistes audio (fre, eng), 1 sous-titre (fre)",
            "00002.mpls : 0:30, 1 chapitre, 1 piste audio, 0 sous-titre",
            "00003.mpls : menu, 0:01",
            "2 flux, 4,4 Go en tout.",
        ]
        judges = report_["Juges indépendants"]
        assert judges[0].text.startswith("Sans projet : seule la cohérence des fichiers")
        assert judges[1:] == (
            Line("1 contrôle réussi sur 2.", False),
            Line("Vérification en échec : clip 00001: …", False),
        )
        assert report_["Détail des contrôles"] == (
            Line("Les intitulés des contrôles sont en anglais."),
            Line("index.bdmv: consistent lengths", True),
            Line("clip 00001: …", False),
        )
        assert "seul un essai sur une platine" in report_["Limites"][0].text

    def test_a_film_with_a_popup_is_no_menu(self) -> None:
        """Both have an IG stream: that of a pop-up is in a clip that a sub-path of the PlayList
        plays (type 3). A sub-path for something else (type 5: a second sound) is none.
        """
        film = playlist(3723.4, [("video", "61"), ("audio", "31667265"), ("ig", "756e64")], 12)
        film["subpaths"] = [{"type": 3, "items": [{"clip": "00009"}]}]
        other = playlist(30, [("video", "61"), ("audio", "31")], 1)
        other["subpaths"] = [{"type": 5, "items": [{"clip": "00008"}]}]
        menu = {**playlist(1, [("video", "61"), ("ig", "667265")], 1), "subpaths": []}
        found = Diagnosis(
            Path("DISQUE"),
            "folder",
            disc={**DISC, "playlists": {"00001": film, "00002": other, "00003": menu}},
        )
        assert texts(sections(found)["Contenu"])[1:4] == [
            "00001.mpls : 1:02:03, 12 chapitres, 1 piste audio (fre), 0 sous-titre, menu pop-up",
            "00002.mpls : 0:30, 1 chapitre, 1 piste audio, 0 sous-titre",
            "00003.mpls : menu, 0:01",
        ]

    def test_compared_with_a_project(self) -> None:
        found = Diagnosis(
            Path("DISQUE"), "folder", disc=DISC, checks=(Check(True, "a"),), compared=True
        )
        judges = sections(found)["Juges indépendants"]
        assert judges[0].text.startswith("Comparé au projet")
        assert judges[1] == Line("1 contrôle réussi sur 1.", True)
        assert verdict(found) == "Aucun problème trouvé."

    def test_an_unreadable_folder(self) -> None:
        found = Diagnosis(Path("DISQUE"), "folder", unreadable="signature b'INDY'")
        report_ = sections(found)
        assert "Contenu" not in report_ and "Détail des contrôles" not in report_
        assert report_["Juges indépendants"] == (
            Line("Le disque n'a pas pu être relu : signature b'INDY'", False),
        )

    @pytest.mark.parametrize(
        ("revision", "metadata", "first"),
        [
            (
                0x0250,
                True,
                Line("UDF 2.50 avec une partition de métadonnées, comme sur un BD-ROM.", True),
            ),
            (
                0x0260,
                False,
                Line(
                    "UDF 2.60, sans partition de métadonnées : BDStyler écrit UDF 2.50 avec une "
                    "partition de métadonnées."
                ),
            ),
        ],
    )
    def test_an_image(self, revision: int, metadata: bool, first: Line) -> None:
        udf = udf_report(revision=revision, metadata_partition=metadata)
        report_ = sections(Diagnosis(Path("disque.iso"), "image", udf=udf))
        assert list(report_) == ["Image ISO", "libbluray", "Limites", "Détail des contrôles"]
        assert report_["Image ISO"] == (first, Line("Descripteurs intacts.", True))
        assert texts(report_["Détail des contrôles"]) == [
            "Les intitulés des contrôles sont en anglais.",
            "disque.iso: 2,048 bytes",
        ]

    def test_a_damaged_image(self) -> None:
        udf = udf_report(revision=None, problems=("no valid anchor (AVDP)",))
        found = Diagnosis(Path("disque.iso"), "image", udf=udf)
        assert sections(found)["Image ISO"] == (
            Line("Aucune structure UDF lisible.", False),
            Line("Vérification en échec : no valid anchor (AVDP)", False),
        )
        assert verdict(found) == "1 problème trouvé."

    @pytest.mark.parametrize(
        ("libbluray", "lines"),
        [
            (
                Libbluray(skipped="ffprobe est introuvable"),
                [Line("Non essayé : ffprobe est introuvable.")],
            ),
            (
                Libbluray(problem="bd_open() failed"),
                [Line("libbluray n'ouvre pas le disque : bd_open() failed", False)],
            ),
            (
                Libbluray(opened=True),
                [
                    Line("libbluray ouvre le disque.", True),
                    Line(
                        "Aucun titre d'au moins 3 minutes : libbluray ne liste que ceux-là, il n'y "
                        "a rien de plus à lire."
                    ),
                ],
            ),
            (
                Libbluray(
                    opened=True,
                    playlists=(("00001", 185), ("00003", 3723)),
                    streams=(
                        Stream("video", "h264", 1920, 1080),
                        Stream("audio", "ac3", language="fre"),
                        Stream("subtitle", "hdmv_pgs_subtitle"),
                        Stream("data", "bin_data"),
                    ),
                ),
                [
                    Line("libbluray ouvre le disque.", True),
                    Line("Titres d'au moins 3 minutes : 00001.mpls (3:05) ; 00003.mpls (1:02:03)."),
                    Line(
                        "Le plus long se lit : vidéo h264 1920×1080, audio ac3 (fre), "
                        "sous-titres hdmv_pgs_subtitle, data bin_data.",
                        True,
                    ),
                ],
            ),
        ],
    )
    def test_libbluray(self, libbluray: Libbluray, lines: list[Line]) -> None:
        found = Diagnosis(Path("DISQUE"), "folder", unreadable="x", libbluray=libbluray)
        assert list(sections(found)["libbluray"]) == lines

    def test_libbluray_not_tried(self) -> None:
        found = Diagnosis(Path("DISQUE"), "folder", unreadable="x")
        assert list(sections(found)["libbluray"]) == [Line("Non essayé.")]

    def test_a_problem_of_libbluray_counts(self) -> None:
        found = Diagnosis(Path("D"), "folder", libbluray=Libbluray(problem="bd_open() failed"))
        assert found.problems == ["libbluray : bd_open() failed"]

    def test_in_english(self, english: None) -> None:
        found = Diagnosis(Path("DISQUE"), "folder", disc=DISC, checks=(Check(False, "x"),))
        assert verdict(found) == "1 problem found."
        report_ = sections(found)
        assert texts(report_["Content"])[:2] == [
            "Index: 2 titles and 1 menu.",
            "00001.mpls: 1:02:03, 12 chapters, 2 audio tracks (fre, eng), 1 subtitle (fre)",
        ]
        assert report_["Independent judges"][1] == Line("0 checks out of 1 passed.", False)
        # no note that the checks are in English: so is the rest
        assert texts(report_["Details of the checks"]) == ["x"]


@pytest.fixture
def english() -> Iterator[None]:
    i18n.install("en")
    yield
    i18n.install(None)


def udf_report(
    *, revision: int | None, metadata_partition: bool = True, problems: tuple[str, ...] = ()
) -> UdfReport:
    return UdfReport(
        lines=("disque.iso: 2,048 bytes",),
        problems=problems,
        revision=revision,
        metadata_partition=metadata_partition,
    )
