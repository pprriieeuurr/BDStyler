"""The copy of a video that the user forces (``Title.copy_unchecked``, since 1.4.0) whose key
pictures are not all IDR pictures (an open GOP, ``open-gop`` of x264), with the real x264, ffmpeg
and ``bdmvkit``: a clip whose I pictures lack the parameter sets (what x264 writes into a Matroska
or MP4 file for its IDR pictures only) is made a second time with them repeated when two chapters
need it, and the hint to force a copy is told only when forcing keeps it.

What is proven: the copy keeps the very pictures of the source (the md5 of each decoded picture)
with the chapters of the report that was made of it (0 and 3.5 s of a film with a key picture a
second) on pictures that a decoder can start from — cut at each of them, the clip decodes all that
follows, where the first copy decodes nothing —; the marks of the playlist are where the writer
said; what needs no second copy does not get one. Nothing has been tried on a player.

ffmpeg and ffprobe, with libx264, must be in the PATH.
"""

from __future__ import annotations

import importlib
import subprocess
from pathlib import Path

import pytest

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.video_copy import scan_video
from bdstyler.tasks import BackendError

from .copy_support import FFMPEG, Copied, framemd5, has_libx264, remux
from .open_gop_support import (
    OPEN_GOP,
    PLAIN_REASONS,
    chapters_at,
    copies,
    judged,
    key_pictures,
    open_gop_film,
    open_gop_for_the_disc,
    open_gop_transport_stream,
    option,
    parameter_sets_of,
    playlist_marks,
    written,
)

pytest.importorskip("bdmvkit")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]

BOX = "Forcer la copie (à vos risques)"
RECOVERY_POINT_MESSAGE = 6  # NAL unit type of an SEI message
#: The filters of the second copy, written out here and not read from the writer: the argument of
#: ffmpeg is the contract, and it is not the same thing to change it and to change the test.
REPEAT_HEADERS = "h264_mp4toannexb,filter_units=remove_types=7|8|9,dump_extra=freq=keyframe"


@pytest.fixture(scope="module", params=["matroska", "mp4", "mpegts"])
def film(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Six seconds of 720p50, an open GOP: in the three kinds of file where the parameter sets
    are with the IDR pictures only."""
    container = request.param
    folder = tmp_path_factory.mktemp(f"open-gop-{container}")
    name = {"matroska": "film.mkv", "mp4": "film.mp4", "mpegts": "film.ts"}[container]
    return open_gop_film(folder / name, container=container)


@pytest.fixture(scope="module")
def matroska_film(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The same film in a Matroska file, for what is tried once and not in each kind of file."""
    return open_gop_film(tmp_path_factory.mktemp("open-gop") / "film.mkv")


@pytest.fixture(scope="module")
def source(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Six seconds of 720p50 with a picture timing message ahead of every picture (``pic-struct``)
    and an IDR picture every 2 s, an I picture of an open GOP between them."""
    return open_gop_film(
        tmp_path_factory.mktemp("pic-struct") / "film.mkv",
        x264=OPEN_GOP + ":pic-struct=1",
        idr_every_2_s=True,
    )


@pytest.fixture(scope="module")
def forced(film: Path, tmp_path_factory: pytest.TempPathFactory) -> tuple[Copied, list[list[str]]]:
    """The report: chapters at 0 and 3.5 s, the copy forced."""
    return written(tmp_path_factory.mktemp("forced"), film, chapters_at(0, 3.5, force=True))


class TestTheFilmOfTheReport:
    """A film of 720p50 with an open GOP and chapters at 0 and 3.5 s: the compilation stopped
    "the chapters would fall on the same IDR picture", and a copy that was not forced was
    encoded again, without a word of it."""

    def test_the_forced_copy_is_made_with_the_sets_repeated_at_its_key_pictures(
        self, forced: tuple[Copied, list[list[str]]]
    ) -> None:
        copied, commands = forced
        assert not copied.encoded()
        first, second = copies(commands)
        assert "-bsf:v" not in first  # the copy that was always made
        assert option(second, "-bsf:v") == REPEAT_HEADERS
        assert second[: second.index("-bsf:v")] == first[: second.index("-bsf:v")]
        (title,) = copied.plan.titles
        assert title.copy_video and title.copy_unchecked

    def test_each_key_picture_has_one_sps_and_one_pps_and_the_others_have_none(
        self, forced: tuple[Copied, list[list[str]]]
    ) -> None:
        """What the sets of the second copy are for, counted by the test itself: the six key
        pictures (one a second) carry them once each, and no other picture does; the filters
        that write them ahead of every picture, or a second time ahead of a message, do not
        pass."""
        copied, _ = forced
        sets = parameter_sets_of(copied.clip(1))
        assert len(sets) == 300
        assert sets.count((1, 1)) == 6 and sets.count((0, 0)) == 294
        assert scan_video(copied.clip(1)).repeated_sets == 0

    def test_it_holds_the_pictures_of_the_source_and_says_what_it_did(
        self, film: Path, forced: tuple[Copied, list[list[str]]]
    ) -> None:
        copied, _ = forced
        assert framemd5(copied.clip(1)) == framemd5(film)
        moved, open_gop, repeated, skipped = copied.result.warnings
        assert moved == (
            "« Film » : vidéo copiée sans ré-encodage ; ses chapitres ont été déplacés de "
            "0.500 s au plus, sur ses images clés."
        )
        assert open_gop == (
            "« Film » : 1 chapitre est sur une image I qui n'est pas une image IDR (GOP ouvert) ; "
            "pas essayé sur une platine."
        )
        assert repeated.startswith("« Film » : la vidéo a été copiée une seconde fois, avec les")
        assert repeated.endswith("pas essayé sur une platine.")
        assert skipped.startswith("« Film » : copie forcée de la vidéo, malgré ce que l'examen")
        assert all(reason in skipped for reason in PLAIN_REASONS)
        again = "Copie de la vidéo du film 1/1 : Film, jeux de paramètres répétés aux images clés"
        assert again in copied.messages

    def test_every_key_picture_of_the_clip_has_the_sets_and_a_chapter_can_go_there(
        self, forced: tuple[Copied, list[list[str]]]
    ) -> None:
        copied, _ = forced
        scan = scan_video(copied.clip(1))
        assert len(scan.idr_entries) == 1 and len(scan.chapter_entries) == 6  # one a second
        assert (scan.entries_without_recovery, scan.entries_without_parameters) == (0, 0)
        assert scan.missing_delimiters == 0

    def test_the_chapter_of_3_5_s_is_on_the_picture_a_half_second_before(
        self, forced: tuple[Copied, list[list[str]]]
    ) -> None:
        """Halfway between two key pictures: the earlier one, as bdmvkit chooses."""
        copied, _ = forced
        keys = key_pictures(copied.clip(1))
        assert playlist_marks(copied) == [keys[0] // 2, keys[3] // 2]
        assert judged(copied) == []

    def test_the_marks_are_where_bdmvkit_puts_them_for_the_times_it_is_given(
        self, forced: tuple[Copied, list[list[str]]]
    ) -> None:
        m2ts = importlib.import_module("bdmvkit.m2ts")
        nav = importlib.import_module("bdmvkit.nav")
        copied, _ = forced
        first = scan_video(copied.clip(1)).first_pts
        assert first is not None
        keys = key_pictures(copied.clip(1))
        times = [0.0, (keys[3] - first) / 90_000]
        assert nav.chapter_marks(times, m2ts.scan_m2ts(str(copied.clip(1)))) == playlist_marks(
            copied
        )

    def test_the_same_film_not_forced_is_told_to_force_its_copy_when_that_keeps_it(
        self, matroska_film: Path, tmp_path: Path
    ) -> None:
        copied, commands = written(tmp_path, matroska_film, chapters_at(0, 3.5))
        assert copied.encoded()
        refused, advice = [
            w for w in copied.result.warnings if "refusée après examen" in w or "cochez" in w
        ]
        assert all(reason in refused for reason in PLAIN_REASONS)
        assert "image clé" not in refused  # the chapters were no reason
        assert advice == (
            f"« Film » : pour garder la copie malgré tout, cochez « {BOX} » dans le panneau du "
            "titre."
        )
        assert len(copies(commands)) == 2  # told that forcing keeps it, so it was tried
        assert judged(copied) == []  # the film that is on the disc is the encoding

    def test_chapters_that_do_not_meet_ask_for_no_second_copy(
        self, film: Path, tmp_path: Path
    ) -> None:
        copied, commands = written(tmp_path, film, chapters_at(0, force=True))
        (only,) = copies(commands)
        assert "-bsf:v" not in only
        assert framemd5(copied.clip(1)) == framemd5(film)
        assert len(copied.result.warnings) == 1  # what a forced copy goes without, only


class TestAFilmWithAMessageAheadOfEveryPicture:
    """With ``pic-struct`` x264 writes a picture timing message ahead of the slices of every
    picture, the IDR pictures included: the sets that ffmpeg puts there stand behind the message,
    and the filters that repeat the sets must not write them a second time ahead of it."""

    def test_the_first_copy_has_the_sets_at_its_idr_pictures_only(
        self, source: Path, tmp_path: Path
    ) -> None:
        sets = parameter_sets_of(remux(source, tmp_path / "first.m2ts"))
        assert sets.count((1, 1)) == 3 and sets.count((0, 0)) == 297

    def test_the_second_copy_has_one_pair_of_sets_at_each_of_its_six_key_pictures(
        self, source: Path, tmp_path: Path
    ) -> None:
        """Chapters at 0 and 1 s, halfway between the first two IDR pictures: they meet until the
        I picture between has its sets."""
        copied, commands = written(tmp_path, source, chapters_at(0, 1.0, force=True))
        assert len(copies(commands)) == 2 and not copied.encoded()
        sets = parameter_sets_of(copied.clip(1))
        assert sets.count((1, 1)) == 6 and sets.count((0, 0)) == 294
        scan = scan_video(copied.clip(1))
        assert (len(scan.idr_entries), len(scan.chapter_entries)) == (3, 6)
        assert (scan.repeated_sets, scan.late_delimiters) == (0, 0)
        assert framemd5(copied.clip(1)) == framemd5(source)
        assert judged(copied) == []


class TestTheFiltersOnTheirOwn:
    """The chain of filters, whatever the writer asks of it and whatever ffmpeg puts ahead of the
    pictures by itself (it puts the sets ahead of a buffering period message only since 7.1)."""

    def test_a_film_made_for_the_disc_has_the_sets_once_at_each_key_picture(
        self, tmp_path: Path
    ) -> None:
        """Buffering period and picture timing messages ahead of the key pictures, an I picture
        that is no IDR picture every 24 pictures."""
        film = open_gop_for_the_disc(tmp_path / "film.mkv")
        clip = remux(film, tmp_path / "clip.m2ts", bsf=REPEAT_HEADERS)
        expected = [(1, 1) if number % 24 == 0 else (0, 0) for number in range(96)]
        assert parameter_sets_of(clip) == expected
        assert framemd5(clip) == framemd5(film)

    def test_a_film_whose_sets_are_in_its_pictures_already_keeps_them_once(
        self, tmp_path: Path
    ) -> None:
        """A transport stream that x264 wrote with its sets ahead of every key picture: the ones
        in the pictures are taken out and the ones of the header written, the same."""
        source = open_gop_transport_stream(tmp_path / "film.ts")
        sets = parameter_sets_of(remux(source, tmp_path / "first.m2ts"))
        assert sets.count((1, 1)) == 6  # what the film is, before
        again = parameter_sets_of(remux(source, tmp_path / "again.m2ts", bsf=REPEAT_HEADERS))
        assert again.count((1, 1)) == 6 and again.count((0, 0)) == 294


class TestAFilmWhoseDelimitersAreWrittenBehindAMessage:
    """With ``aud=1`` x264 writes its version message ahead of the delimiter of the first picture:
    the filters that repeat the sets put the delimiter in front, which is no harm."""

    def test_the_second_copy_is_kept(self, tmp_path_factory: pytest.TempPathFactory) -> None:
        root = tmp_path_factory.mktemp("aud")
        source = open_gop_film(root / "film.mkv", x264=OPEN_GOP + ":aud=1")
        copied, commands = written(root / "disc", source, chapters_at(0, 3.5, force=True))
        assert len(copies(commands)) == 2 and not copied.encoded()
        assert framemd5(copied.clip(1)) == framemd5(source)
        scan = scan_video(copied.clip(1))
        assert (scan.missing_delimiters, scan.late_delimiters) == (0, 0)
        assert judged(copied) == []


# --------------------------------------------------------------------------- #
# A decoder starts at the key pictures where the chapters go
# --------------------------------------------------------------------------- #
def packets_that_open_a_random_access_picture(clip: Path) -> list[int]:
    """The offsets of the source packets that carry the first bytes of a picture flagged as a random
    access point (the video PID's, with the flag of the adaptation field)."""
    data = clip.read_bytes()
    found = []
    for base in range(0, len(data), 192):
        packet = data[base + 4 : base + 192]
        if ((packet[1] & 0x1F) << 8 | packet[2]) != 0x1011 or not packet[1] & 0x40:
            continue
        if packet[3] >> 4 & 2 and packet[4] > 0 and packet[5] & 0x40:
            found.append(base)
    return found


def decoded_from(clip: Path, offset: int, folder: Path) -> int:
    """Pictures that ffmpeg decodes of ``clip`` cut at ``offset``: what a player that jumps to a
    chapter finds."""
    assert FFMPEG is not None
    cut = folder / "cut.m2ts"
    cut.write_bytes(clip.read_bytes()[offset:])
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-i", str(cut), "-map", "0:v:0",
        "-fps_mode", "passthrough", "-f", "framemd5", "-",
    ]  # fmt: skip
    done = subprocess.run(command, capture_output=True, text=True, timeout=300)
    return sum(1 for line in done.stdout.splitlines() if line and not line.startswith("#"))


class TestADecoderStartsAtTheKeyPictures:
    def test_the_copy_that_was_always_made_cannot_be_started_at_its_i_pictures(
        self, matroska_film: Path, tmp_path: Path
    ) -> None:
        """Why the I pictures that lack the sets are no places for a chapter: nothing is decoded."""
        first = remux(matroska_film, tmp_path / "first.m2ts")
        offsets = packets_that_open_a_random_access_picture(first)
        assert len(offsets) == 6
        assert decoded_from(first, offsets[0], tmp_path) == 300  # the IDR picture
        assert [decoded_from(first, offset, tmp_path) for offset in offsets[1:]] == [0] * 5

    def test_the_clip_with_the_sets_repeated_can_be_started_at_each_of_them(
        self, matroska_film: Path, tmp_path: Path
    ) -> None:
        copied, _ = written(tmp_path, matroska_film, chapters_at(0, 3.5, force=True))
        clip = copied.clip(1)
        offsets = packets_that_open_a_random_access_picture(clip)
        assert len(offsets) == 6
        # the pictures from there on, less the B pictures that precede it by the display and refer
        # to the GOP before (what a decoder that starts there does not show: three at most)
        for number, offset in enumerate(offsets):
            decoded = decoded_from(clip, offset, tmp_path)
            assert 300 - 50 * number - 3 <= decoded <= 300 - 50 * number, number


class TestWhatTheSecondCopyCannotGive:
    def test_a_second_copy_that_still_lacks_the_sets_is_not_kept(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """The filters that were meant to repeat the sets do nothing: ffmpeg's own insertion of the
        parameter sets (before the IDR pictures) is all there is, and the examination of the new
        clip says so."""
        source = open_gop_film(tmp_path / "film.mkv")
        monkeypatch.setattr(bdmvkit_writer, "_REPEAT_HEADERS", "h264_mp4toannexb")
        with pytest.raises(BackendError) as stopped:
            written(tmp_path / "w", source, chapters_at(0, 3.5, force=True))
        message = str(stopped.value)
        assert message.startswith("« Film » : la copie forcée de la vidéo est impossible (")
        assert (
            "5 images I qui ne sont pas des images IDR n'ont pas de jeux de paramètres (SPS, PPS) "
            ": un chapitre ne peut pas y aller ; ces jeux de paramètres n'ont pas pu y être "
            "répétés : 5 images I n'ont toujours pas de jeux de paramètres)"
        ) in message
        assert not (tmp_path / "w" / "disc" / "BDMV" / "STREAM" / "00001.m2ts").exists()

    def test_the_same_not_forced_is_encoded_and_the_reason_is_told(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        source = open_gop_film(tmp_path / "film.mkv")
        monkeypatch.setattr(bdmvkit_writer, "_REPEAT_HEADERS", "h264_mp4toannexb")
        copied, commands = written(tmp_path / "w", source, chapters_at(0, 3.5))
        assert copied.encoded() and len(copies(commands)) == 2
        (refused,) = [w for w in copied.result.warnings if "refusée après examen" in w]
        assert "tomberaient sur la même image clé" in refused
        assert "n'ont toujours pas de jeux de paramètres" in refused
        assert not any("cochez" in w for w in copied.result.warnings)  # forcing would not keep it
        assert judged(copied) == []


class TestWhatIsNoPlaceForAChapter:
    def test_i_pictures_without_the_recovery_point_message_take_no_chapter(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """The same film, its copy without the SEI messages: its key pictures are I pictures of
        which nothing says that a decoder can start there."""
        source = open_gop_film(tmp_path / "film.mkv")
        real = bdmvkit_writer._clip_command

        def without_messages(*arguments: object, **options: object) -> list[str]:
            command: list[str] = real(*arguments, **options)  # type: ignore[arg-type]
            if option(command, "-c:v") == "copy" and not options.get("repeat_headers"):
                at = command.index("copy", command.index("-c:v")) + 1
                command[at:at] = ["-bsf:v", f"filter_units=remove_types={RECOVERY_POINT_MESSAGE}"]
            return command

        monkeypatch.setattr(bdmvkit_writer, "_clip_command", without_messages)
        with pytest.raises(BackendError) as stopped:
            written(tmp_path / "w", source, chapters_at(0, 3.5, force=True))
        message = str(stopped.value)
        assert (
            "la vidéo n'a qu'une image clé où un chapitre puisse aller ; 5 images I qui ne sont "
            "pas des images IDR n'ont pas de message SEI de point de reprise : un chapitre ne "
            "peut pas y aller" in message
        )

    def test_p_pictures_of_an_intra_refresh_take_none(self, tmp_path: Path) -> None:
        """Each wave of an intra refresh opens with a P picture that says it is a recovery point:
        a decoder that starts there lacks what it refers to."""
        source = open_gop_film(
            tmp_path / "film.mkv", x264="intra-refresh=1:keyint=50:bframes=0:scenecut=0"
        )
        with pytest.raises(BackendError) as stopped:
            written(tmp_path / "w", source, chapters_at(0, 3.5, force=True))
        assert (
            "tomberaient sur la même image clé ; la vidéo n'a qu'une image clé où un chapitre "
            "puisse aller" in str(stopped.value)
        )
        copied, commands = written(tmp_path / "x", source, chapters_at(0, 3.5))
        (refused,) = [w for w in copied.result.warnings if "refusée après examen" in w]
        assert "5 images clés ne sont pas des images I" in refused
        assert len(copies(commands)) == 1  # there was nothing to repeat
