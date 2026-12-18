"""The copy that the user forces (``Title.copy_unchecked``) of a film cut in an open GOP, with the
real x264, ffmpeg, ``bdmvkit`` and libbluray (issue #33): the film starts on an I picture that is
not an IDR picture, which a disc cannot start from, and the compilation makes that picture an IDR
picture (``bdmv/idr_start.py``) without encoding anything again, where it stopped before.

What is proven, of a disc folder written through the real pipeline (the plan, the copy by ffmpeg,
the examination of the clip, the module, the correction of the arrival times, ``bdmvkit``):

* the clip of the disc starts on an IDR picture, with no picture that leads it on the screen, and
  the judges of ``bdstyler.diagnostics`` (which share no code with the writer) find nothing to say
  of the disc, its first-play object and its title; the disc has the format and the rate of the
  project, its first chapter is at the start of the clip and another is on a key picture;
* the pictures that ffmpeg decodes of the clip are those that it decodes of the film that was cut,
  one for one (the md5 of each), and the sound was left alone;
* libbluray, the reference implementation of a player, opens the disc through ``ffprobe
  bluray:``, plays its title and decodes the very pictures of the clip, as it does for a disc whose
  film starts on an IDR picture;
* a film that comes from a Matroska file, whose first picture has no parameter sets, is copied a
  second time first, and what stays is the converted second clip;
* what cannot be done (CAVLC data that would have to be shifted by a number of bits that is not a
  multiple of 8) stops the compilation, saying why, and leaves nothing on the disk; a film that
  starts on an IDR picture is left alone (the module is not called); a copy that is not forced is
  refused after the examination, and encoded, as it always was.

Nothing was tried on a player.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.backend import WriteOptions
from bdstyler.bdmv.idr_start import IdrStartRefused, first_picture_refusal, make_first_picture_idr
from bdstyler.bdmv.video_copy import scan_video
from bdstyler.diagnostics import bdparse
from bdstyler.models import FPS_50, VideoFormat
from bdstyler.tasks import BackendError, OperationCancelled

from .copy_support import (
    FFMPEG,
    REPEAT_HEADERS,
    Copied,
    cut_at_non_idr,
    framemd5,
    has_libx264,
    open_gop_source,
    remux,
    write_copy,
)
from .open_gop_support import (
    PLAIN_REASONS,
    chapters_at,
    copies,
    judged,
    key_pictures,
    open_gop_film,
    option,
    playlist_marks,
    written,
)

pytest.importorskip("bdmvkit")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]

NOT_IDR = "ne commence pas par une image IDR"
BOX = "Forcer la copie (à vos risques)"
REFUSED = (
    "« Film » : la copie forcée de la vidéo est impossible (ne commence pas par une image IDR, et "
    "sa première image ne peut pas en devenir une : "
)
NOTE = (
    "« Film » : la vidéo commençait par une image I qui n'est pas une image IDR ; elle en est "
    "devenue une, sans ré-encodage ("
)
NO_REWRITE = "pas essayé sur une platine."
#: What libbluray lists of a title only if it lasts three minutes or more (libavformat's own rule).
LONG_S = 190


def source_of(folder: Path, *, frames: int, idr_at: int | None, settings: str = "") -> Path:
    """A film of 720p50 as bdmvkit's settings code it (HRD, four slices, the parameter sets ahead
    of every key picture), in open GOPs, cut at its second key picture (an I picture that is not an
    IDR picture) without a picture coded again: what a person who trims a film with a tool that
    copies has. ``idr_at``: the number of the picture that is forced to be an IDR picture.
    """
    source = open_gop_source(
        folder / "source.mkv",
        size=(1280, 720),
        rate=(50, 1),
        frames=frames,
        idr_at=idr_at,
        settings=settings,
    )
    return cut_at_non_idr(source, folder / "cut.mkv")


@pytest.fixture(scope="module")
def cut(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The film that stays after the cut: 2.7 s, an IDR picture at the picture 100 of the source."""
    return source_of(tmp_path_factory.mktemp("cut"), frames=140, idr_at=100)


@pytest.fixture(scope="module")
def forced(cut: Path, tmp_path_factory: pytest.TempPathFactory) -> tuple[Copied, list[list[str]]]:
    """The disc of ``cut`` with the copy forced, chapters at 0 and 1 s."""
    return written(tmp_path_factory.mktemp("forced"), cut, chapters_at(0, 1.0, force=True))


@pytest.fixture(scope="module")
def plain(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A film as x264 codes it with its own settings (no HRD, one slice a picture) in a Matroska
    file, which keeps the parameter sets in its header: cut at its second key picture, the first
    picture of what is left has none in front of it.
    """
    folder = tmp_path_factory.mktemp("plain")
    return cut_at_non_idr(open_gop_film(folder / "film.mkv"), folder / "cut.mkv")


def late_refusal_film(folder: Path) -> Path:
    """The cut film with a picture taken out of its stream (``noise`` bitstream filter), where a
    picture that is refered to is missing: the head of the clip is fine, and the decoding that
    checks the conversion says so. Which packet is a reference depends on the encoder, so the
    first that the module refuses late (with the quick look finding nothing) is the one taken. The
    clips that are tried have the parameter sets ahead of their key pictures
    (``REPEAT_HEADERS``), as the second copy of the writer has: without them the quick look
    refuses every one of them, whatever the picture that is taken out.
    """
    folder.mkdir()
    cut = source_of(folder, frames=140, idr_at=100)
    for number in (60, 80, 40, 90, 120, 70, 50):
        dropped = folder / f"without{number}.mkv"
        command = [
            FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(cut), "-map", "0",
            "-c", "copy", "-bsf:v", f"noise=drop='eq(n\\,{number})'", str(dropped),
        ]  # fmt: skip
        subprocess.run(command, check=True, timeout=120)
        clip = remux(dropped, folder / f"without{number}.m2ts", bsf=REPEAT_HEADERS)
        if first_picture_refusal(clip) is not None:
            continue
        try:
            make_first_picture_idr(clip, ffmpeg=FFMPEG)
        except IdrStartRefused:
            return dropped
    message = "this x264 leaves no picture to take out that the whole pass refuses"
    if os.environ.get("BDSTYLER_REQUIRE_INTEGRATION"):  # the CI job: no silent skip
        pytest.fail(message)
    pytest.skip(message)


def frames_of(clip: Path) -> list[tuple[str, int]]:
    """``(type, pts)`` of the pictures that ffprobe finds in a clip, as it decodes them."""
    ffprobe = shutil.which("ffprobe")
    assert ffprobe is not None
    command = [
        ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries",
        "frame=pict_type,pts", "-of", "json", str(clip),
    ]  # fmt: skip
    done = subprocess.run(command, capture_output=True, text=True, check=True, timeout=120)
    return [(f["pict_type"], int(f["pts"])) for f in json.loads(done.stdout)["frames"]]


def leading_pictures(clip: Path) -> list[tuple[str, int]]:
    """The pictures of the clip that are shown before its first picture (the pictures that lead
    an I picture of an open GOP): ``ffprobe`` decodes the clip and says what each one is.
    """
    frames = frames_of(clip)
    return [frame for frame in frames if frame[1] < frames[0][1]]


def leftovers(root: Path) -> list[str]:
    """What the compilation may leave behind that is not a disc: a work folder, a ``.idr`` file."""
    return sorted(
        str(path.relative_to(root))
        for path in root.rglob("*")
        if path.name.startswith(".bdstyler-work") or path.suffix == ".idr"
    )


class TestAForcedCopyOfAFilmCutInAnOpenGop:
    def test_the_film_does_not_start_on_an_idr_picture_to_begin_with(
        self, cut: Path, tmp_path: Path
    ) -> None:
        scan = scan_video(remux(cut, tmp_path / "probe.m2ts"))
        assert scan.pictures and not scan.starts_with_idr

    def test_the_clip_of_the_disc_starts_on_an_idr_picture_and_the_video_was_not_encoded(
        self, forced: tuple[Copied, list[list[str]]], cut: Path, tmp_path: Path
    ) -> None:
        copied, commands = forced
        scan = scan_video(copied.clip(1))
        assert scan.starts_with_idr and scan.idr_entries
        assert not copied.encoded()
        # What ffmpeg writes ahead of a key picture that is not an IDR picture depends on its
        # version. Where its own copy has the sets in front of the first picture (a recent one),
        # one copy is enough; where it has not (the one of Ubuntu 24.04), the film is copied a
        # second time with them, and the copy that stays is that one.
        refusal = first_picture_refusal(remux(cut, tmp_path / "probe.m2ts"))
        sets_missing = refusal is not None and refusal.parameters
        made = copies(commands)
        assert len(made) == (2 if sets_missing else 1)
        assert "-bsf:v" not in made[0] and option(made[0], "-c:v") == "copy"
        if sets_missing:
            assert option(made[1], "-bsf:v") == REPEAT_HEADERS

    def test_no_picture_is_shown_before_the_first_one_and_the_first_is_the_idr_picture(
        self, forced: tuple[Copied, list[list[str]]]
    ) -> None:
        copied, _ = forced
        frames = frames_of(copied.clip(1))
        assert frames[0][0] == "I" and leading_pictures(copied.clip(1)) == []
        assert min(pts for _, pts in frames) == frames[0][1]

    def test_the_judges_find_nothing_to_say_of_the_disc(
        self, forced: tuple[Copied, list[list[str]]]
    ) -> None:
        copied, _ = forced
        assert judged(copied) == []
        disc = bdparse.read_disc(copied.disc)
        assert (
            disc["index"]["app_info"]["video_format"],
            disc["index"]["app_info"]["frame_rate"],
        ) == (5, 6)
        assert disc["backup_identical"] == dict.fromkeys(disc["backup_identical"], True)

    def test_the_title_and_the_first_play_object_are_those_of_the_disc(
        self, forced: tuple[Copied, list[list[str]]]
    ) -> None:
        copied, _ = forced
        disc = bdparse.read_disc(copied.disc)
        objects = disc["mobj"]["objects"]
        first = disc["index"]["first_playback"]["movie_object"]
        (title,) = disc["index"]["titles"]
        assert objects[first]["asm"] == ["JUMP_TITLE #1"]
        assert objects[title["movie_object"]]["asm"] == ["PLAY_PL #1"]
        (item,) = disc["playlists"]["00001"]["items"]
        stream = disc["streams"]["00001"]
        assert item["in_time"] * 2 == stream["video_first_pts"]  # the playlist starts on the clip
        assert item["out_time"] * 2 >= stream["video_last_pts"]
        assert stream["video_pictures"] == len(frames_of(copied.clip(1)))

    def test_the_pictures_are_those_of_the_film_that_was_cut(
        self, cut: Path, forced: tuple[Copied, list[list[str]]]
    ) -> None:
        copied, _ = forced
        assert framemd5(copied.clip(1)) == framemd5(cut)

    def test_the_first_chapter_is_at_the_start_of_the_clip_and_the_other_on_a_key_picture(
        self, forced: tuple[Copied, list[list[str]]]
    ) -> None:
        copied, _ = forced
        keys = key_pictures(copied.clip(1))
        first, second = playlist_marks(copied)
        assert first == scan_video(copied.clip(1)).first_pts // 2  # 45 kHz, from the start
        assert first == keys[0] // 2 and second * 2 in keys
        assert abs((second - first) / 45_000 - 1.0) <= 0.5  # the key picture nearest, below

    def test_the_user_is_told_what_was_done_and_that_a_player_has_not_seen_it(
        self, forced: tuple[Copied, list[list[str]]]
    ) -> None:
        copied, _ = forced
        note, *others = copied.result.warnings
        assert note.startswith(NOTE) and note.endswith(NO_REWRITE)
        assert "1 image retirée" in note and re.search(
            r"jusqu'à la prochaine image IDR, à \d+\.\d s", note
        )
        assert not any("ré-encod" in other for other in others)  # nothing was encoded again
        assert (
            "Début de la vidéo du film 1/1 : Film, la première image devient une image IDR"
            in copied.messages
        )
        order = [m for m in copied.messages if m.startswith(("Examen", "Début", "Écriture"))]
        assert [m.split(" ")[0] for m in order] == ["Examen", "Début", "Écriture"]

    def test_nothing_but_the_disc_is_left_on_the_disk(
        self, forced: tuple[Copied, list[list[str]]]
    ) -> None:
        copied, _ = forced
        assert leftovers(copied.disc.parent) == []
        assert sorted(path.name for path in copied.disc.iterdir()) == ["BDMV", "CERTIFICATE"]


@pytest.fixture(scope="module")
def forced_plain(
    plain: Path, tmp_path_factory: pytest.TempPathFactory
) -> tuple[Copied, list[list[str]]]:
    """The disc of ``plain`` with the copy forced, chapters at 0 and 2.5 s."""
    return written(tmp_path_factory.mktemp("plain-disc"), plain, chapters_at(0, 2.5, force=True))


class TestAFilmFromAMatroskaFile:
    """x264 keeps the parameter sets of a Matroska or MP4 file in its header: the first picture of
    a film that is cut before its first IDR picture has none in front of it, which the module
    needs. The copy that writes them ahead of the key pictures (issue #31) is made first."""

    def test_the_film_is_copied_a_second_time_first_and_the_second_clip_is_the_one_converted(
        self, forced_plain: tuple[Copied, list[list[str]]]
    ) -> None:
        copied, commands = forced_plain
        first, second = copies(commands)
        assert "-bsf:v" not in first and "-bsf:v" in second
        assert not copied.encoded()
        assert scan_video(copied.clip(1)).starts_with_idr
        again = "Copie de la vidéo du film 1/1 : Film, jeux de paramètres répétés aux images clés"
        assert copied.messages.index(again) < copied.messages.index(
            "Début de la vidéo du film 1/1 : Film, la première image devient une image IDR"
        )

    def test_its_pictures_are_those_of_the_film_that_was_cut(
        self, plain: Path, forced_plain: tuple[Copied, list[list[str]]]
    ) -> None:
        copied, _ = forced_plain
        assert framemd5(copied.clip(1)) == framemd5(plain)
        assert judged(copied) == []
        assert leading_pictures(copied.clip(1)) == []

    def test_the_notes_say_the_second_copy_and_the_first_picture(
        self, forced_plain: tuple[Copied, list[list[str]]]
    ) -> None:
        copied, _ = forced_plain
        notes = copied.result.warnings
        assert notes[0].startswith(NOTE)
        assert any("copiée une seconde fois" in note for note in notes)
        assert all(reason in notes[-1] for reason in PLAIN_REASONS)  # what a forced copy skips
        assert leftovers(copied.disc.parent) == []

    def test_the_same_film_not_forced_is_refused_as_it_always_was_and_told_to_force_it(
        self, plain: Path, tmp_path: Path
    ) -> None:
        copied, _ = written(tmp_path, plain, chapters_at(0, 2.5))
        assert copied.encoded()
        (refused,) = [w for w in copied.result.warnings if "refusée après examen" in w]
        assert NOT_IDR in refused
        assert any(f"cochez « {BOX} »" in w for w in copied.result.warnings)  # forcing keeps it
        assert judged(copied) == []  # the disc has the encoding


class TestWhatCannotBeDone:
    def test_a_film_in_cavlc_stops_the_compilation_with_the_reason_and_leaves_nothing(
        self, tmp_path: Path
    ) -> None:
        """CAVLC data is not byte aligned: the slice header cannot be rewritten in place."""
        folder = tmp_path / "cavlc"
        folder.mkdir()
        film = source_of(folder, frames=140, idr_at=100, settings="cabac=0")
        root = tmp_path / "out"
        root.mkdir()
        with pytest.raises(BackendError) as stopped:
            written(root, film, chapters_at(0, 1.0, force=True))
        message = str(stopped.value)
        assert message.startswith(REFUSED)
        assert "CAVLC" in message
        assert message.endswith(
            f"). Décochez « {BOX} » pour que la vidéo soit ré-encodée, ou corrigez ce qui l'en "
            "empêche."
        )
        assert leftovers(root) == []
        assert not list(root.rglob("*.m2ts"))  # not a clip, nothing encoded behind the refusal

    def test_a_refusal_that_only_the_whole_pass_sees_stops_the_compilation_the_same_way(
        self, tmp_path: Path
    ) -> None:
        """The quick look at the head of the clip finds nothing in the way; the conversion, and
        the decoding that checks it, refuse: the reason is the module's, the clip is deleted.
        """
        root = tmp_path / "out"
        root.mkdir()
        film = late_refusal_film(tmp_path / "film")
        with pytest.raises(BackendError) as stopped:
            written(root, film, chapters_at(0, 1.0, force=True))
        assert str(stopped.value).startswith(REFUSED)
        assert "la relecture de contrôle signale des erreurs de décodage" in str(stopped.value)
        assert leftovers(root) == []
        assert not list(root.rglob("*.m2ts"))

    def test_a_cancellation_inside_the_module_stops_the_compilation_and_leaves_nothing(
        self, monkeypatch: pytest.MonkeyPatch, cut: Path, tmp_path: Path
    ) -> None:
        inside = {"yes": False}
        real = bdmvkit_writer.make_first_picture_idr

        def spy(clip: Path, **kwargs: object) -> object:
            inside["yes"] = True  # from here on, the task is asked to stop
            return real(clip, **kwargs)  # type: ignore[arg-type]

        monkeypatch.setattr(bdmvkit_writer, "make_first_picture_idr", spy)
        root = tmp_path / "out"
        root.mkdir()
        mine = root / "work"  # a work folder that stays: what the compilation left in it is seen
        with pytest.raises(OperationCancelled):
            written(
                root,
                cut,
                chapters_at(0, 1.0, force=True),
                cancel=lambda: inside["yes"],
                options=WriteOptions(work_dir=mine),
            )
        assert inside["yes"]
        assert list(mine.iterdir()) == []  # a canceled copy leaves no clip, no .idr file
        assert not list(root.rglob("*.idr"))
        assert not list(root.rglob("*.m2ts"))

    def test_the_same_film_not_forced_is_encoded_and_the_box_is_no_help(
        self, tmp_path: Path
    ) -> None:
        folder = tmp_path / "cavlc"
        folder.mkdir()
        film = source_of(folder, frames=140, idr_at=100, settings="cabac=0")
        copied, _ = written(tmp_path / "out", film, chapters_at(0, 1.0))
        assert copied.encoded() and judged(copied) == []
        (refused,) = [w for w in copied.result.warnings if "refusée après examen" in w]
        assert NOT_IDR in refused and "CAVLC" in refused
        assert not any("cochez" in w for w in copied.result.warnings)  # forcing would not keep it


class TestAFilmThatStartsOnAnIdrPicture:
    def test_it_is_left_alone_and_the_module_is_not_called(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        film = open_gop_film(tmp_path / "film.mkv")
        calls: list[Path] = []
        real = bdmvkit_writer.make_first_picture_idr

        def spy(clip: Path, **kwargs: object) -> object:
            calls.append(clip)
            return real(clip, **kwargs)  # type: ignore[arg-type]

        monkeypatch.setattr(bdmvkit_writer, "make_first_picture_idr", spy)
        copied, _ = written(tmp_path / "w", film, chapters_at(0, force=True))
        assert calls == [] and not copied.encoded()
        assert framemd5(copied.clip(1)) == framemd5(film)
        assert not any(NOTE[:40] in note for note in copied.result.warnings)


@contextmanager
def without_the_random_access_flag() -> Iterator[None]:
    """Within, the clip that ffmpeg copies a video into has the random access flag of the packet
    that starts its first picture taken out: the picture is what it was, an IDR picture, and the
    clip does not say that a player may start there.
    """
    real = bdmvkit_writer.run_ffmpeg

    def run(command: list[str], **kwargs: object) -> None:
        real(command, **kwargs)  # type: ignore[arg-type]
        if option(command, "-c:v") != "copy":
            return
        clip = Path(command[-1])
        data = bytearray(clip.read_bytes())
        for base in range(0, len(data), 192):
            packet = data[base + 4 : base + 192]
            pid = (packet[1] & 0x1F) << 8 | packet[2]
            if pid == 0x1011 and packet[1] & 0x40 and packet[3] & 0x20:
                data[base + 9] &= 0xBF  # the flags of the adaptation field: 0x40, random access
                break
        clip.write_bytes(bytes(data))

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(bdmvkit_writer, "run_ffmpeg", run)
        yield


@pytest.fixture(scope="module")
def whole(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A film that starts on an IDR picture (the source of ``cut``, before the cut)."""
    return open_gop_source(
        tmp_path_factory.mktemp("whole") / "whole.mkv",
        size=(1280, 720),
        rate=(50, 1),
        frames=140,
        idr_at=100,
    )


class TestAnIdrPictureThatNothingSaysAPlayerMayStartOn:
    """The film starts on an IDR picture, but the first packet of its clip lacks the random access
    flag: refused, forced or not, and told in words that are true (the first picture cannot
    become an IDR picture, said of a picture that is one, was not).
    """

    CLAUSE = (
        "sa première image est une image IDR, mais le premier paquet de transport ne dit pas "
        "qu'un lecteur peut y commencer (l'indicateur d'accès aléatoire manque)"
    )

    def test_a_forced_copy_stops_the_compilation_with_the_true_reason_and_leaves_nothing(
        self, whole: Path, tmp_path: Path
    ) -> None:
        with without_the_random_access_flag(), pytest.raises(BackendError) as stopped:
            written(tmp_path, whole, chapters_at(0, 1.0, force=True))
        message = str(stopped.value)
        assert f"({self.CLAUSE})" in message
        assert "ne peut pas en devenir une" not in message and "déjà une image IDR" not in message
        assert leftovers(tmp_path) == [] and not list(tmp_path.rglob("*.m2ts"))

    def test_a_copy_that_is_not_forced_is_encoded_and_the_box_is_no_help(
        self, whole: Path, tmp_path: Path
    ) -> None:
        with without_the_random_access_flag():
            copied, _ = written(tmp_path, whole, chapters_at(0, 1.0))
        assert copied.encoded()
        (refused,) = [w for w in copied.result.warnings if "refusée après examen" in w]
        assert f"({self.CLAUSE})" in refused and "ne peut pas en devenir une" not in refused
        assert not any("cochez" in w for w in copied.result.warnings)  # forcing would not keep it

    def test_the_same_film_with_its_flag_is_copied_as_it_always_was(
        self, whole: Path, tmp_path: Path
    ) -> None:
        copied, _ = written(tmp_path, whole, chapters_at(0, 1.0, force=True))
        assert not copied.encoded() and scan_video(copied.clip(1)).starts_with_idr


@pytest.fixture(scope="module")
def long(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Copied]:
    """The cut film (the source, whole, is ``source.mkv`` beside it) and the disc made of it: three
    minutes and ten seconds, chapters at 0 and 90 s."""
    folder = tmp_path_factory.mktemp("long")
    frames = LONG_S * 50
    film = source_of(folder, frames=frames + 60, idr_at=frames)
    copied, _ = written(folder / "w", film, chapters_at(0, 90.0, force=True))
    return film, copied


class TestThePlayerThatReadsTheDisc:
    """libbluray lists the titles of three minutes or more only (the rule of ffmpeg's protocol): a
    film of that length, cut in an open GOP, forced; the checks are on what libbluray plays."""

    @staticmethod
    def first_pictures(path: Path, pictures: int) -> list[str]:
        """The md5 of the first ``pictures`` that ffmpeg decodes of a file (``framemd5`` of the
        whole of a three-minute film takes most of a minute)."""
        assert FFMPEG is not None
        command = [
            FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-i", str(path),
            "-map", "0:v:0", "-frames:v", str(pictures), "-fps_mode", "passthrough",
            "-f", "framemd5", "-",
        ]  # fmt: skip
        done = subprocess.run(command, capture_output=True, text=True, check=True, timeout=300)
        return [
            line.rsplit(",", 1)[-1].strip()
            for line in done.stdout.splitlines()
            if line and not line.startswith("#")
        ]

    @staticmethod
    def libbluray_pictures(disc: Path, pictures: int) -> tuple[list[str], str]:
        """The md5 of the first ``pictures`` that libbluray plays of the title, and what ffmpeg
        says of the way (errors only)."""
        assert FFMPEG is not None
        command = [
            FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-i", f"bluray:{disc}",
            "-map", "0:v:0", "-frames:v", str(pictures), "-fps_mode", "passthrough",
            "-f", "framemd5", "-",
        ]  # fmt: skip
        done = subprocess.run(command, capture_output=True, text=True, timeout=300)
        assert done.returncode == 0, done.stderr
        md5 = [
            line.rsplit(",", 1)[-1].strip()
            for line in done.stdout.splitlines()
            if line and not line.startswith("#")
        ]
        return md5, done.stderr

    def test_libbluray_opens_the_disc_and_lists_its_title(self, long: tuple[Path, Copied]) -> None:
        _, copied = long
        ffprobe = shutil.which("ffprobe")
        assert ffprobe is not None
        command = [
            ffprobe, "-hide_banner", "-v", "info", "-show_entries",
            "stream=codec_name,width,height", "-of", "json", f"bluray:{copied.disc}",
        ]  # fmt: skip
        done = subprocess.run(command, capture_output=True, text=True, timeout=120)
        if "usable playlists" in done.stderr and "0 usable" in done.stderr:
            message = "this ffprobe has no libbluray, or does not list this title"
            if os.environ.get("BDSTYLER_REQUIRE_INTEGRATION"):  # the CI job: no silent skip
                pytest.fail(message)
            pytest.skip(message)
        assert done.returncode == 0, done.stderr
        assert "playlist 00001.mpls (0:03:" in done.stderr
        video = [s for s in json.loads(done.stdout)["programs"][0]["streams"] if "width" in s]
        assert [(s["codec_name"], s["width"], s["height"]) for s in video] == [("h264", 1280, 720)]

    def test_libbluray_plays_the_pictures_of_the_clip_from_the_first_one(
        self, long: tuple[Path, Copied]
    ) -> None:
        film, copied = long
        assert scan_video(copied.clip(1)).starts_with_idr and judged(copied) == []
        played, errors = self.libbluray_pictures(copied.disc, 400)
        assert len(played) == 400 and played == self.first_pictures(copied.clip(1), 400)
        assert played == self.first_pictures(film, 400)  # and those of the film that was cut
        assert "error" not in errors.lower().replace("no timestamp for spn", "")

    def test_the_first_chapter_is_the_start_and_the_other_a_key_picture_a_minute_and_a_half_on(
        self, long: tuple[Path, Copied]
    ) -> None:
        _, copied = long
        keys = key_pictures(copied.clip(1))
        first, second = playlist_marks(copied)
        assert first == keys[0] // 2 and second * 2 in keys
        assert abs((second - first) / 45_000 - 90.0) <= 1.0
        assert not copied.encoded() and "1 image retirée" in copied.result.warnings[0]

    def test_a_disc_whose_film_starts_on_an_idr_picture_gets_the_same_messages(
        self, long: tuple[Path, Copied], tmp_path: Path
    ) -> None:
        """libbluray says "no timestamp for SPN 0" of this disc; if it says it of any disc, it is
        no finding: the same film, whole (it starts on an IDR picture), is the reference."""
        film, copied = long
        reference = write_copy(
            tmp_path / "w",
            film.with_name("source.mkv"),
            FPS_50,
            VideoFormat.HD_720,
            configure=chapters_at(0, force=True),
        )
        _, ours = self.libbluray_pictures(copied.disc, 50)
        _, theirs = self.libbluray_pictures(reference.disc, 50)
        assert ("no timestamp" in ours) == ("no timestamp" in theirs)
