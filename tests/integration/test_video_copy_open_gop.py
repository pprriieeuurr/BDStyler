"""The copy of a video whose key pictures are not all IDR pictures (an open GOP, ``open-gop`` of
x264), with the real x264, ffmpeg and ``bdmvkit``: a chapter goes on the I picture that opens a GOP
when a decoder can start there, and a film that x264 coded for a disc is copied once when its
key pictures carry the parameter sets (in a transport stream x264 writes them ahead of all of
them; ffmpeg puts them back ahead of the pictures that carry a buffering period message only since
its version 7.1, so a Matroska file is copied once or twice by the ffmpeg that has to do it).

The forced copy of a film that x264 made with its own settings, the one of the report, has its own
file: ``test_video_copy_open_gop_forced.py``. Nothing has been tried on a player.

ffmpeg and ffprobe, with libx264, must be in the PATH.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.bdmv.video_copy import scan_video
from bdstyler.models import FPS_23_976

from .copy_support import bluray_options, encode, framemd5, has_libx264, remux, write_copy
from .open_gop_support import (
    PLAIN_REASONS,
    chapters_at,
    copies,
    judged,
    key_pictures,
    open_gop_film,
    open_gop_for_the_disc,
    playlist_marks,
    spying,
    written,
)

pytest.importorskip("bdmvkit")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]


MOVED = (
    "« Film » : vidéo copiée sans ré-encodage ; ses chapitres ont été déplacés de 0.098 s au plus, "
    "sur ses images clés."
)
OPEN = (
    "« Film » : 1 chapitre est sur une image I qui n'est pas une image IDR (GOP ouvert) ; pas "
    "essayé sur une platine."
)


class TestAFilmMadeForTheDisc:
    """A film that x264 coded for a Blu-ray with an open GOP is a copy that passes every check:
    its key pictures that are not IDR pictures carry the sets, and ask for no second copy."""

    def test_its_chapters_go_on_its_key_pictures_and_it_is_copied_once(
        self, tmp_path: Path
    ) -> None:
        """In a transport stream, as a disc has it, x264 writes the sets ahead of every key
        picture itself: ffmpeg only passes them on, whatever its version."""
        source = open_gop_for_the_disc(tmp_path / "film.ts", muxer="mpegts")
        with spying() as commands:
            copied = write_copy(tmp_path, source, FPS_23_976, configure=chapters_at(0, 2.1))
        assert not copied.encoded() and len(copies(commands)) == 1
        assert "-bsf:v" not in copies(commands)[0]
        assert framemd5(copied.clip(1)) == framemd5(source)
        scan = scan_video(copied.clip(1))
        assert len(scan.idr_entries) == 1 and len(scan.chapter_entries) == 4
        keys = key_pictures(copied.clip(1))
        assert playlist_marks(copied) == [keys[0] // 2, keys[2] // 2]
        assert copied.result.warnings == (MOVED, OPEN)
        assert judged(copied) == []

    def test_in_a_matroska_file_it_is_copied_once_or_twice_by_what_ffmpeg_gives_it(
        self, tmp_path: Path
    ) -> None:
        """x264 writes the sets of a Matroska file into its header, and what ffmpeg puts back ahead
        of the key pictures when it copies the film depends on its version: ahead of IDR pictures
        always, and, since 7.1, of the pictures that carry a buffering period message too (the film
        has one at each key picture: it needs no second copy). With an older ffmpeg the I pictures
        of its open GOPs lack the sets, and the copy is made a second time to give them.
        Either way, the clip that is kept is the same."""
        source = open_gop_for_the_disc(tmp_path / "film.mkv")
        plain = scan_video(remux(source, tmp_path / "plain.m2ts"))  # what ffmpeg does by itself
        again = plain.entries_without_parameters > 0
        with spying() as commands:
            copied = write_copy(tmp_path, source, FPS_23_976, configure=chapters_at(0, 2.1))
        assert not copied.encoded() and len(copies(commands)) == 1 + again
        assert ("-bsf:v" in copies(commands)[-1]) == again
        assert framemd5(copied.clip(1)) == framemd5(source)
        scan = scan_video(copied.clip(1))
        assert len(scan.idr_entries) == 1 and len(scan.chapter_entries) == 4
        assert not scan.entries_without_parameters and scan.repeated_sets == 0
        keys = key_pictures(copied.clip(1))
        assert playlist_marks(copied) == [keys[0] // 2, keys[2] // 2]
        moved, open_gop, *repeated = copied.result.warnings
        assert (moved, open_gop) == (MOVED, OPEN)
        assert len(repeated) == again and all("seconde fois" in note for note in repeated)
        assert judged(copied) == []


class TestAClosedGopIsWhatItWas:
    def test_nothing_is_asked_of_ffmpeg_that_a_copy_never_was(self, tmp_path: Path) -> None:
        source = encode(
            tmp_path / "film.mkv", bluray_options(fast=True), frames=96, muxer="matroska"
        )
        with spying() as commands:
            copied = write_copy(tmp_path, source, FPS_23_976, configure=chapters_at(0, 2.1))
        (command,) = copies(commands)
        assert "-bsf:v" not in command
        assert not copied.encoded() and len(copied.result.warnings) == 1
        # the stream of the clip is the one that a plain copy makes of the file
        plain = scan_video(remux(source, tmp_path / "plain.m2ts"))
        written_clip = scan_video(copied.clip(1))
        assert written_clip.video_bytes == plain.video_bytes
        assert written_clip.chapter_entries == written_clip.idr_entries
        assert len(written_clip.idr_entries) == 4 and not written_clip.entries_without_parameters


class TestAFilmThatTheChecksRefuse:
    def test_it_is_refused_for_its_checks_and_not_for_its_chapters(self, tmp_path: Path) -> None:
        """What x264 makes with its own settings has no HRD and one slice a picture: a copy that
        is not forced is encoded, and the chapters are no part of what is told."""
        source = open_gop_film(tmp_path / "film.mkv")
        copied, _ = written(tmp_path / "w", source, chapters_at(0, 3.5))
        assert copied.encoded()
        (refused,) = [w for w in copied.result.warnings if "refusée après examen" in w]
        assert all(reason in refused for reason in PLAIN_REASONS)
        assert "image clé" not in refused
        assert judged(copied) == []  # the film that is on the disc is the encoding
