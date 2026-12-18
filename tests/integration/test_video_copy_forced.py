"""The copy of a video that the user forces (``Title.copy_unchecked``, issue #30), with the real
x264, ffmpeg and ``bdmvkit``: the box "Forcer la copie (à vos risques)" of a title copied
without re-encoding, on the streams that a copy refuses by default — a film that x264 made for
another use (no HRD, one slice a picture, a key picture every ten seconds) is what a person has.

What is proven: a forced copy holds the very pictures of the source (the md5 of each decoded
picture) where the same copy, not forced, is refused when its clip is examined and encoded again;
the clip is the disc's own (the codes of its format and rate, the judges of ``bdstyler.diagnostics``
find nothing to say); and a forced copy that cannot be made stops the compilation, saying what and
what to do, instead of encoding the film for an hour that the user did not want: at the plan when
the disc cannot take the video (another size, rate or scan type), after the examination of the
clip when its chapters or its first picture are in the way.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from bdstyler.bdmv.copy_rules import COPY_RULES, CopyRule
from bdstyler.bdmv.plan import PlanError
from bdstyler.bdmv.video_copy import copy_problems, scan_video
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.models import FPS_23_976, FPS_50, Chapter, FrameRate, Project, VideoFormat
from bdstyler.tasks import BackendError

from .copy_support import (
    DECLARED,
    FFMPEG,
    Copied,
    encode,
    framemd5,
    has_libx264,
    label,
    planned,
    remux,
    source_of,
    write_copy,
)

pytest.importorskip("bdmvkit")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]

HD_1080, HD_720 = VideoFormat.HD_1080, VideoFormat.HD_720
BOX = "Forcer la copie (à vos risques)"
#: What the examination of the clip finds against a stream that x264 made with its own settings.
PLAIN_REASONS = ("aucun débit de crête ni tampon annoncé (HRD)", "en moins de 4 tranches")


def force(project: Project) -> None:
    """The user ticks the box of every title of the project."""
    for title in project.titles:
        title.copy_unchecked = True


def chapters_at(*seconds: float) -> Callable[[Project], None]:
    """A project whose film has a chapter at each of ``seconds``, its copy forced or not."""

    def configure(project: Project) -> None:
        project.titles[0].chapters = [Chapter(time_ms=round(s * 1000)) for s in seconds]

    return configure


def forced_with(*seconds: float) -> Callable[[Project], None]:
    def configure(project: Project) -> None:
        chapters_at(*seconds)(project)
        force(project)

    return configure


def plain_source(
    out: Path,
    *,
    size: tuple[int, int] = (1280, 720),
    rate: tuple[int, int] = (50, 1),
    frames: int = 200,
    keyint: int | None = None,
) -> Path:
    """The pictures of a film as x264 codes them with its own settings (High, one slice a picture,
    no HRD); ``keyint``: a key picture every that many pictures, none between (x264 puts one
    every ten seconds when it is not given, so that a short film has one only).
    """
    video = ["-c:v", "libx264", "-preset", "superfast", "-pix_fmt", "yuv420p"]
    if keyint is not None:
        video += ["-g", str(keyint), "-keyint_min", str(keyint), "-sc_threshold", "0"]
    return encode(out, video, frames=frames, muxer="matroska", rate=rate, size=size)


def run_ffmpeg(*arguments: str) -> None:
    assert FFMPEG is not None
    command = [FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", *arguments]
    subprocess.run(command, check=True, timeout=600)


def with_vui_rate(source: Path, out: Path, tick_rate: int) -> Path:
    """``source`` with a timing of its SPS that says another rate: ``tick_rate`` ticks a second,
    twice the pictures of a second for a stream of whole pictures. Nothing is coded again.
    """
    assert FFMPEG is not None
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(source),
        "-map", "0:v", "-c:v", "copy", "-bsf:v", f"h264_metadata=tick_rate={tick_rate}",
        "-f", "matroska", str(out),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=300)
    return out


def judged(copied: Copied) -> list[str]:
    """What the judges of the disc (which share no code with the writer) find to say."""
    checks = semantics.check_disc(
        expectations_from_plan(copied.plan), bdparse.read_disc(copied.disc)
    )
    return [str(check) for check in semantics.failures(checks)]


def skipped(copied: Copied) -> list[str]:
    """The notes of the writer that tell what a forced copy went without."""
    return [w for w in copied.result.warnings if "copie forcée de la vidéo, malgré" in w]


# --------------------------------------------------------------------------- #
# Every row of the table, on the stream that x264 makes by itself
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module", params=COPY_RULES, ids=label)
def plain(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> tuple[CopyRule, Path]:
    rule: CopyRule = request.param
    root = tmp_path_factory.mktemp(f"plain-{label(rule)}")
    return rule, source_of(rule, root / "film.mkv", plain=True)


@pytest.fixture(scope="module")
def forced(plain: tuple[CopyRule, Path], tmp_path_factory: pytest.TempPathFactory) -> Copied:
    """The disc of the row, the copy forced, of the stream that a copy refuses."""
    rule, source = plain
    root = tmp_path_factory.mktemp(f"forced-{label(rule)}")
    return write_copy(root, source, rule.rate, rule.video_format, configure=force)


class TestEveryRowOnTheStreamOfAnotherUse:
    def test_the_copy_that_is_not_forced_is_refused_when_the_clip_is_examined(
        self, plain: tuple[CopyRule, Path], tmp_path: Path
    ) -> None:
        """This is the stream of the forum report: the analysis admits it, the examination does
        not (no HRD, one slice a picture), and the film is encoded again."""
        rule, source = plain
        copied = write_copy(tmp_path, source, rule.rate, rule.video_format)
        (title,) = copied.plan.titles
        assert title.copy_video and not title.copy_unchecked
        assert copied.encoded()
        (refused, advice) = [
            w for w in copied.result.warnings if "refusée après examen" in w or "cochez" in w
        ]
        assert all(reason in refused for reason in PLAIN_REASONS)
        assert refused.endswith("; elle a été ré-encodée.")
        assert advice == (
            f"« Film » : pour garder la copie malgré tout, cochez « {BOX} » dans le panneau du "
            "titre."
        )
        # said as soon as it is known, before the encoding that takes the time it takes
        said = [m for m in copied.messages if m.startswith("Copie de la vidéo refusée (")]
        assert len(said) == 1 and said[0].endswith("la vidéo de « Film » va être ré-encodée")
        assert copied.messages.index(said[0]) < copied.messages.index("Encodage du film 1/1 : Film")

    def test_the_copy_that_is_forced_is_a_copy(
        self, plain: tuple[CopyRule, Path], forced: Copied
    ) -> None:
        rule, source = plain
        (title,) = forced.plan.titles
        assert title.copy_video and title.copy_unchecked
        assert "Copie de la vidéo du film 1/1 : Film" in forced.messages
        assert not forced.encoded()
        assert not any("refusée" in w or "ré-encodée" in w for w in forced.result.warnings)
        pictures = framemd5(source)
        assert len(pictures) == 4 * rule.key_pictures
        assert framemd5(forced.clip(1)) == pictures  # the very pictures: nothing was encoded

    def test_it_says_what_it_went_without(self, forced: Copied) -> None:
        (note,) = skipped(forced)
        assert note.startswith(
            "« Film » : copie forcée de la vidéo, malgré ce que l'examen d'une copie lui reproche ("
        )
        assert all(reason in note for reason in PLAIN_REASONS) and note.endswith(").")
        (plan_note,) = forced.notes("title.video_copied")
        assert plan_note.startswith("« Film » : copie forcée de la vidéo, sans ré-encodage (")
        assert "à vos risques" in plan_note

    def test_the_stream_of_the_clip_is_the_stream_of_the_source(
        self, plain: tuple[CopyRule, Path], forced: Copied, tmp_path: Path
    ) -> None:
        rule, source = plain
        written = scan_video(forced.clip(1))
        original = scan_video(remux(source, tmp_path / "film.m2ts"))
        assert written.sps == original.sps and written.pictures == original.pictures
        # the very problems that the writer was told of: none of them was solved on the way
        assert copy_problems(written, rule.rate, video_format=rule.video_format) == copy_problems(
            original, rule.rate, video_format=rule.video_format
        )

    def test_the_disc_declares_its_own_format_and_rate(
        self, plain: tuple[CopyRule, Path], forced: Copied
    ) -> None:
        rule, _ = plain
        code = DECLARED[(rule.video_format, rule.rate)]
        assert forced.declared(1) == f"{code[0]:x}{code[1]:x}"

    def test_the_judges_of_the_disc_find_nothing_to_say(self, forced: Copied) -> None:
        assert judged(forced) == []


# --------------------------------------------------------------------------- #
# The chapters of a forced copy
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def one_key_picture(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A film of 720p50 with its only key picture at the start: the long GOP of x264."""
    return plain_source(tmp_path_factory.mktemp("long-gop") / "film.mkv", frames=300)


@pytest.fixture(scope="module")
def key_each_second(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The same film with a key picture every second."""
    return plain_source(tmp_path_factory.mktemp("short-gop") / "film.mkv", frames=300, keyint=50)


class TestTheChaptersOfAForcedCopy:
    def test_chapters_on_key_pictures_of_their_own_are_marked_on_them(
        self, key_each_second: Path, tmp_path: Path
    ) -> None:
        copied = write_copy(
            tmp_path, key_each_second, FPS_50, HD_720, configure=forced_with(0, 2, 4)
        )
        assert not copied.encoded()
        assert framemd5(copied.clip(1)) == framemd5(key_each_second)
        (title,) = copied.plan.titles
        assert title.copy_unchecked and len(title.chapters) == 3
        assert judged(copied) == []  # the three chapters are in the playlist

    def test_chapters_that_move_onto_the_key_pictures_are_told(
        self, key_each_second: Path, tmp_path: Path
    ) -> None:
        copied = write_copy(
            tmp_path, key_each_second, FPS_50, HD_720, configure=forced_with(0, 1.4, 3.6)
        )
        assert not copied.encoded() and judged(copied) == []
        assert any("ses chapitres" in w for w in copied.result.warnings)

    def test_chapters_that_share_a_key_picture_stop_the_compilation(
        self, one_key_picture: Path, tmp_path: Path
    ) -> None:
        """The film is not encoded for an hour behind the back of the user who asked for a copy:
        what stops it is said, with what to do."""
        with pytest.raises(BackendError) as stopped:
            write_copy(tmp_path, one_key_picture, FPS_50, HD_720, configure=forced_with(0, 2, 4))
        message = str(stopped.value)
        assert message.startswith("« Film » : la copie forcée de la vidéo est impossible (")
        assert "tomberaient sur la même image clé" in message
        # how many places the chapters have, and how far apart: the key pictures that x264 makes
        # with its own settings are the IDR pictures a keyint (250 pictures, 5 s) apart
        assert (
            "la vidéo a 2 images clés où un chapitre puisse aller, avec au plus 5.000 s d'écart "
            "entre deux voisines" in message
        )
        assert f"Décochez « {BOX} » pour que la vidéo soit ré-encodée" in message
        assert message.endswith("ou supprimez-en un.")
        assert not (tmp_path / "disc" / "BDMV" / "STREAM" / "00001.m2ts").exists()

    def test_the_same_chapters_not_forced_are_encoded_and_say_so(
        self, one_key_picture: Path, tmp_path: Path
    ) -> None:
        copied = write_copy(
            tmp_path, one_key_picture, FPS_50, HD_720, configure=chapters_at(0, 2, 4)
        )
        assert copied.encoded()
        (refused,) = [w for w in copied.result.warnings if "refusée après examen" in w]
        assert "tomberaient sur la même image clé" in refused
        # forcing would not help: the chapters, not the checks, are what is in the way
        assert not any("cochez" in w for w in copied.result.warnings)
        assert judged(copied) == []

    def test_a_single_chapter_is_no_problem_on_a_long_gop(
        self, one_key_picture: Path, tmp_path: Path
    ) -> None:
        copied = write_copy(tmp_path, one_key_picture, FPS_50, HD_720, configure=force)
        assert not copied.encoded()
        assert framemd5(copied.clip(1)) == framemd5(one_key_picture)


# --------------------------------------------------------------------------- #
# What the stream says of its own rate is not what a forced copy is held to
# --------------------------------------------------------------------------- #
def container_rate(rate: FrameRate, *, forced: bool) -> Callable[[Project], None]:
    """The analysis of the film says ``rate``, the rate of its container, whatever its SPS says:
    ffprobe reads the one or the other according to its version, and what is tried here is the
    examination of the clip, which reads the SPS.
    """

    def configure(project: Project) -> None:
        for title in project.titles:
            assert title.media is not None and title.media.video is not None
            video = title.media.video
            video.frame_rate = video.average_frame_rate = rate
            title.copy_unchecked = forced

    return configure


class TestWhatTheStreamSaysOfItsOwnRate:
    @pytest.mark.parametrize("tick_rate", [50, 120, 180_000, 20_000_000])
    def test_a_forced_copy_goes_through_whatever_the_stream_announces(
        self, tick_rate: int, tmp_path: Path
    ) -> None:
        """25 and 60 a second (not the disc's), a time base of 90000 a second as some muxers write
        it, and a rate that no fraction of the disc could say: the pictures are 50 a second, as the
        container tells and as the disc declares, and the copy is made."""
        source = with_vui_rate(
            plain_source(tmp_path / "film.mkv", keyint=50), tmp_path / "v.mkv", tick_rate
        )
        configure = container_rate(FPS_50, forced=True)
        copied = write_copy(tmp_path / "w", source, FPS_50, HD_720, configure=configure)
        (title,) = copied.plan.titles
        assert title.copy_video and title.copy_unchecked
        assert not copied.encoded() and not any("refusée" in w for w in copied.result.warnings)
        assert framemd5(copied.clip(1)) == framemd5(source)
        (note,) = skipped(copied)
        assert "annoncée par le flux (50 attendus)" in note
        assert judged(copied) == []

    @pytest.mark.parametrize("tick_rate", [50, 20_000_000])
    def test_the_same_stream_not_forced_is_refused_with_the_rate_it_announces(
        self, tick_rate: int, tmp_path: Path
    ) -> None:
        """No crash on a rate that cannot be written as a frame rate: it is told, and refused."""
        source = with_vui_rate(
            plain_source(tmp_path / "film.mkv", keyint=50), tmp_path / "v.mkv", tick_rate
        )
        configure = container_rate(FPS_50, forced=False)
        copied = write_copy(tmp_path / "w", source, FPS_50, HD_720, configure=configure)
        assert copied.encoded()
        (refused,) = [w for w in copied.result.warnings if "refusée après examen" in w]
        said = "25 i/s" if tick_rate == 50 else "10000000.000 i/s"
        assert f"cadence de {said} annoncée par le flux (50 attendus)" in refused


# --------------------------------------------------------------------------- #
# What the disc does not declare is no forced copy
# --------------------------------------------------------------------------- #
class TestWhatNoRowOfTheTableAdmits:
    """The disc declares one video format and one rate: a video that is not them cannot be copied
    onto it, forced or not. What is not forced is encoded, as it ever was; what is forced stops
    the compilation at its plan, before a film is encoded behind the back of the user.
    """

    def test_a_video_of_another_size_than_the_disc_is_encoded_and_the_plan_says_why(
        self, tmp_path: Path
    ) -> None:
        source = plain_source(
            tmp_path / "film.mkv", size=(1280, 720), frames=100, rate=(24000, 1001)
        )
        copied = write_copy(tmp_path / "w", source, FPS_23_976, HD_1080)
        (title,) = copied.plan.titles
        assert not title.copy_video and not title.copy_unchecked
        (note,) = copied.notes("title.copy_refused")
        assert "copie de la vidéo impossible (" in note and note.endswith("elle sera ré-encodée.")
        assert copied.notes("title.copy_forceable") == []  # forcing would not make it fit
        assert copied.encoded() and judged(copied) == []

    def test_the_same_video_forced_stops_the_compilation_at_its_plan(self, tmp_path: Path) -> None:
        """The case of a video of 720p whose copy is ticked on the disc that is 1080 by default."""
        source = plain_source(
            tmp_path / "film.mkv", size=(1280, 720), frames=100, rate=(24000, 1001)
        )
        with pytest.raises(PlanError) as stopped:
            write_copy(tmp_path / "w", source, FPS_23_976, HD_1080, configure=force)
        (issue,) = stopped.value.issues
        assert issue.code == "title.copy_forced_refused"
        assert issue.message.startswith("« Film » : la copie forcée de la vidéo est impossible (")
        assert f"Décochez « {BOX} » pour que la vidéo soit ré-encodée" in issue.message
        # ... and the way out that the report of the forum needed: the disc that takes the video
        assert "il faut un disque 720p à 23.976 i/s, à régler dans la fenêtre de compilation" in (
            issue.message
        )

    def test_a_video_of_the_other_format_is_copied_on_the_disc_of_its_format(
        self, tmp_path: Path
    ) -> None:
        source = plain_source(tmp_path / "film.mkv", frames=100)  # 720p50
        copied = write_copy(tmp_path / "w", source, FPS_50, HD_720, configure=force)
        assert not copied.encoded() and framemd5(copied.clip(1)) == framemd5(source)

    def test_a_video_that_no_row_admits_stops_the_plan_of_a_forced_copy(
        self, tmp_path: Path
    ) -> None:
        source = plain_source(
            tmp_path / "film.mkv", size=(1000, 500), frames=50, rate=(24000, 1001)
        )
        plain_plan = planned(source, FPS_23_976, HD_1080)
        assert [(w.code, w.message) for w in plain_plan.warnings] == [
            (
                "title.copy_refused",
                "« Film » : copie de la vidéo impossible (résolution 1000×500 non admise), elle "
                "sera ré-encodée.",
            )
        ]
        (unforced,) = plain_plan.titles
        assert not unforced.copy_video and not unforced.copy_unchecked
        # what a forced copy is refused for is what the disc declares, not what the analysis finds
        with pytest.raises(
            PlanError, match=r"impossible \(copie limitée pour l'instant au H\.264 en"
        ):
            planned(source, FPS_23_976, HD_1080, configure=force)


# --------------------------------------------------------------------------- #
# A stream that does not start on an IDR picture
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def cut_in_an_open_gop(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A film of 720p50 cut (not coded again) where its pictures refer to those that came before:
    x264 with open GOPs, an IDR picture every four seconds only, cut a little after one of its
    key pictures, as a person who trims a film with a tool that copies does: the first key picture
    of what is left is no IDR one.
    """
    root = tmp_path_factory.mktemp("open-gop")
    whole = root / "open.ts"
    run_ffmpeg(
        "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=50", "-c:v", "libx264",
        "-preset", "superfast", "-pix_fmt", "yuv420p",
        "-x264-params", "open-gop=1:keyint=50:min-keyint=25:scenecut=0",
        "-forced-idr", "1", "-force_key_frames", "expr:gte(t,n_forced*4)",
        "-frames:v", "900", "-f", "mpegts", str(whole),
    )  # fmt: skip
    for seconds in ("1.3", "2.3", "3.3", "5.3", "6.3"):  # an open GOP is on each whole second
        cut = root / f"film-{seconds}.mkv"
        run_ffmpeg("-ss", seconds, "-i", str(whole), "-c:v", "copy", str(cut))
        if not scan_video(remux(cut, root / f"probe-{seconds}.m2ts")).starts_with_idr:
            return cut
    message = "this ffmpeg cuts a stream that it copies on an IDR picture only"
    if os.environ.get("BDSTYLER_REQUIRE_INTEGRATION"):  # the CI job with ffmpeg: no silent skip
        pytest.fail(message)
    pytest.skip(message)


class TestAStreamThatDoesNotStartOnAnIdrPicture:
    """The marks of the chapters go on IDR pictures and the first is at the start of the clip:
    from such a stream the disc would have fewer chapters than the plan, which nothing tells.
    """

    def test_the_clip_does_not_start_on_an_idr_picture(
        self, cut_in_an_open_gop: Path, tmp_path: Path
    ) -> None:
        scan = scan_video(remux(cut_in_an_open_gop, tmp_path / "probe.m2ts"))
        assert scan.pictures and not scan.starts_with_idr
        assert copy_problems(scan, FPS_50, 40_000_000, HD_720, True) == [
            "ne commence pas par une image IDR"
        ]

    def test_a_forced_copy_of_it_makes_the_first_picture_an_idr_picture(
        self, cut_in_an_open_gop: Path, tmp_path: Path
    ) -> None:
        """Until issue #33 this stopped the compilation ("ne commence pas par une image IDR"):
        the first picture is now made an IDR picture, without encoding anything again (what is
        proven of it is in ``test_video_copy_idr_start.py``; what is still refused, there too).
        """
        copied = write_copy(
            tmp_path, cut_in_an_open_gop, FPS_50, HD_720, configure=forced_with(0, 5)
        )
        assert not copied.encoded() and scan_video(copied.clip(1)).starts_with_idr
        assert framemd5(copied.clip(1)) == framemd5(cut_in_an_open_gop)
        assert judged(copied) == []
        assert copied.result.warnings[0].startswith(
            "« Film » : la vidéo commençait par une image I qui n'est pas une image IDR ; elle en "
            "est devenue une, sans ré-encodage ("
        )

    def test_the_same_stream_not_forced_is_encoded_and_told_that_the_box_would_keep_the_copy(
        self, cut_in_an_open_gop: Path, tmp_path: Path
    ) -> None:
        """Until issue #33 the box was no help for it: a forced copy stopped the compilation. It
        keeps the copy now, and the advice to tick it is true."""
        copied = write_copy(
            tmp_path, cut_in_an_open_gop, FPS_50, HD_720, configure=chapters_at(0, 5)
        )
        assert copied.encoded() and judged(copied) == []
        (refused,) = [w for w in copied.result.warnings if "refusée après examen" in w]
        assert "ne commence pas par une image IDR" in refused
        assert any(f"cochez « {BOX} »" in w for w in copied.result.warnings)
