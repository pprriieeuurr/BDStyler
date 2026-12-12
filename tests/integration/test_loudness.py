"""The loudness of a disc, written for real (real ffmpeg, x264 and ``bdmvkit``, the draft preset).

Sources whose sound sits at very different levels (a quiet title, a loud one, a 5.1 one, a menu
music) are written onto a disc with the loudness of the disc set and without it, and the sound of
every written clip is read back by a meter that shares no code with the writer
(``loudness_support.meter``: its own ffmpeg ``ebur128`` call and its own reading of the
summary). With the setting every sound that BDStyler encodes lands within 1 LU of -23 LUFS, a copied
AC-3 is encoded again and announced, a sound that is kept is not touched and announced, a sound that
cannot be measured is written as it is with a notice; without it the disc is the one of the
earlier releases.

This is a measurement of the files that BDStyler writes (about 1 LU), never a trial on a player.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.loudness import title_subject
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core.pipeline import (
    CompileJob,
    CompileReport,
    CompileSettings,
    Outcome,
    execute,
    prepare,
)
from bdstyler.core.tracks import with_audio_mode
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.models import (
    Action,
    ActionKind,
    AudioMode,
    Button,
    EncodingMode,
    MenuMusic,
    Project,
    Rect,
    Title,
    TrackSelection,
)

from .audio_keep_support import SOUND_ENCODERS, ffmpeg_with
from .loudness_support import (
    FLOOR,
    TARGET,
    Clip,
    Reading,
    Track,
    at_the_level,
    level,
    make_movie,
    make_music,
    meter,
    silences,
    written_clips,
)
from .qualification_tools_support import run_ffmpeg
from .test_disc_pipeline import audio_streams, frames
from .test_video_copy import bluray_options, encode

pytest.importorskip("bdmvkit")
pytest.importorskip("udfkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

#: The two code names of the plan's notes on the loudness.
REENCODED = "title.audio_reencoded_loudness"
NOT_NORMALIZED = "title.audio_not_normalized"


@pytest.fixture(scope="module", autouse=True)
def _meter() -> None:
    """The tests read the clips with ffmpeg's ``ebur128``: skipped without it, failing where the
    tools are required (the CI job with ffmpeg)."""
    ffmpeg_with("ebur128", kind="filter")


class Sources(NamedTuple):
    """The files of the discs: each movie lasts 8 s, the music 20 s."""

    quiet: Path  # AC-3 stereo at 384 kb/s, -35 LUFS: compliant, so a disc copies it
    loud: Path  # AAC stereo, -13 LUFS
    surround: Path  # AC-3 5.1 at 384 kb/s, -28 LUFS: compliant too
    two: Path  # two sounds: AC-3 stereo at 192 kb/s (-30 LUFS), then AAC stereo (-16 LUFS)
    music: Path  # -33 LUFS


@pytest.fixture(scope="module")
def sources(tmp_path_factory: pytest.TempPathFactory) -> Sources:
    root = tmp_path_factory.mktemp("levels")
    return Sources(
        quiet=make_movie(root / "quiet.mkv", [Track(-35.0)], seconds=8),
        loud=make_movie(root / "loud.mkv", [Track(-13.0, codec="aac", bit_rate="128k")], seconds=8),
        surround=make_movie(root / "surround.mkv", [Track(-28.0, layout="5.1")], seconds=8),
        two=make_movie(
            root / "two.mkv",
            [Track(-30.0, bit_rate="192k"), Track(-16.0, codec="aac", bit_rate="128k")],
            seconds=8,
        ),
        music=make_music(root / "theme.wav", -33.0, seconds=20),
    )


def title(name: str, source: Path, *, keep: tuple[int, ...] = ()) -> Title:
    """A movie analysed by the real ffprobe, with every sound of its file chosen; the streams
    (absolute indexes) of ``keep`` are asked to be kept as they are."""
    media = probe_media(source)
    tracks = [TrackSelection(stream_index=a.index, language=a.language) for a in media.audio]
    for index in keep:
        tracks = with_audio_mode(tracks, index, AudioMode.KEEP)
    return Title(name=name, source_path=source, media=media, audio_tracks=tracks)


def project_of(
    titles: list[Title], *, normalize: bool, music: Path | None = None, name: str = "Volume"
) -> Project:
    """A disc of ``titles``, with a menu that plays the first (and ``music``), the loudness set
    or not."""
    project = Project.new(name)
    for movie in titles:
        project.add_title(movie)
    play = Action(kind=ActionKind.JUMP_TITLE, title_id=titles[0].id)
    project.menus[0].elements.append(
        Button(id="play", label="Lire", rect=Rect(160, 300, 480, 90), actions=[play])
    )
    if music is not None:
        project.menus[0].music = MenuMusic(path=music)
    project.disc.normalize_loudness = normalize
    return project


@contextmanager
def music_at_least(seconds: float) -> Iterator[None]:
    """The menu music repeated for ``seconds`` at least, not the five minutes of a disc."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(bdmvkit_writer, "MUSIC_AT_LEAST_S", seconds)
        yield


@dataclass(frozen=True)
class Written:
    """A disc written through the pipeline of the application."""

    folder: Path
    plan: DiscPlan
    report: CompileReport
    messages: tuple[str, ...]  # the messages of the progress, in order, each once

    def clip(self, number: int) -> Clip:
        return Clip(self.folder / "BDMV" / "STREAM" / f"{number:05d}.m2ts")

    def codes(self) -> list[str]:
        return [issue.code for issue in self.plan.warnings]

    def notes(self, code: str) -> list[str]:
        """The texts of the plan's warnings of kind ``code``."""
        return [issue.message for issue in self.plan.warnings if issue.code == code]


def prepared(root: Path, project: Project, qapp: QApplication) -> tuple[CompileJob, Path]:
    """The job that compiles ``project`` (draft preset) into ``root/disc``."""
    settings = CompileSettings(root / "disc", None, draft=True)
    job = prepare(project, settings, render_assets=render_menu_assets, writer=BdmvkitWriter())
    return job, settings.disc_dir


def write(root: Path, project: Project, qapp: QApplication) -> Written:
    job, folder = prepared(root, project, qapp)
    seen: list[str] = []
    report = execute(job, progress=lambda message, fraction: seen.append(message))
    assert report.outcome is Outcome.SUCCEEDED, report.message
    return Written(folder, job.plan, report, tuple(dict.fromkeys(seen)))


def coded(clip: Clip, tracks: int) -> list[tuple[object, object, object]]:
    """(codec, channels, bit rate) of each of the first ``tracks`` sounds of ``clip``, by PID."""
    found = audio_streams(clip.path)
    pids = [f"0x{0x1100 + number:04x}" for number in range(tracks)]
    return [(found[p]["codec_name"], found[p]["channels"], found[p]["bit_rate"]) for p in pids]


def disc_of(sources: Sources, *, normalize: bool) -> Project:
    """Five movies: the quiet, the loud, the 5.1 and the two-sound one, each with its sound as the
    file has it, and the quiet again with its sound kept as it is; a menu with a music."""
    return project_of(
        [
            title("Quiet", sources.quiet),
            title("Loud", sources.loud),
            title("Surround", sources.surround),
            title("Two", sources.two),
            title("Kept", sources.quiet, keep=(1,)),
        ],
        normalize=normalize,
        music=sources.music,
    )


#: The clips of the disc of :func:`disc_of`: how many sounds each has (the sixth is the menu's).
SOUNDS = {1: 1, 2: 1, 3: 1, 4: 2, 5: 1, 6: 1}


@pytest.fixture(scope="module")
def on(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication, sources: Sources) -> Written:
    root = tmp_path_factory.mktemp("on")
    with music_at_least(60.0):  # three plays of the music
        return write(root, disc_of(sources, normalize=True), qapp)


@pytest.fixture(scope="module")
def off(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication, sources: Sources) -> Written:
    root = tmp_path_factory.mktemp("off")
    with music_at_least(60.0):
        return write(root, disc_of(sources, normalize=False), qapp)


@pytest.fixture(scope="module")
def heard_on(on: Written) -> dict[tuple[int, int], Reading]:
    """What the meter reads in each sound of each clip of the disc with the loudness set."""
    return {(n, k): on.clip(n).level(k) for n, sounds in SOUNDS.items() for k in range(sounds)}


class TestTheLoudnessIsSet:
    def test_every_sound_that_is_encoded_lands_on_the_target(
        self, heard_on: dict[tuple[int, int], Reading]
    ) -> None:
        encoded = {key: heard for key, heard in heard_on.items() if key[0] != 5}  # 5: the kept one
        assert len(encoded) == 6  # four movies (one with two sounds) and the menu
        for key, heard in encoded.items():
            assert at_the_level(heard), (key, heard)

    def test_the_movies_and_the_menu_sound_alike_whatever_their_sources(
        self, heard_on: dict[tuple[int, int], Reading], sources: Sources
    ) -> None:
        """The sources of the first three movies are 22 LU apart: no jump of level between films,
        nor between the menu and a film."""
        movies = [heard_on[(n, 0)].integrated for n in (1, 2, 3, 4)]
        assert max(movies) - min(movies) <= 1.0, movies
        assert abs(heard_on[(6, 0)].integrated - sum(movies) / len(movies)) <= 1.0
        starts = [level(path) for path in (sources.quiet, sources.loud, sources.surround)]
        assert max(starts) - min(starts) > 20

    def test_a_title_of_two_sounds_has_a_gain_for_each(
        self, heard_on: dict[tuple[int, int], Reading], sources: Sources
    ) -> None:
        """The two sounds of one file are 14 LU apart and each ends at the target."""
        before = [level(sources.two, f"0:a:{k}") for k in (0, 1)]
        assert before[1] - before[0] > 13
        assert at_the_level(heard_on[(4, 0)]) and at_the_level(heard_on[(4, 1)])
        assert abs(heard_on[(4, 0)].integrated - heard_on[(4, 1)].integrated) <= 1.0

    def test_each_sound_is_coded_as_the_plan_says(self, on: Written) -> None:
        """The AC-3 that was copied at 384 kb/s is encoded at the automatic rate: 192 kb/s in
        stereo, 448 kb/s in 5.1."""
        assert coded(on.clip(1), 1) == [("ac3", 2, "192000")]
        assert coded(on.clip(2), 1) == [("ac3", 2, "192000")]
        assert coded(on.clip(3), 1) == [("ac3", 6, "448000")]
        assert coded(on.clip(4), 2) == [("ac3", 2, "192000")] * 2
        assert coded(on.clip(6), 1) == [("ac3", 2, "192000")]  # the menu's music
        assert [[(a.codec, a.copy) for a in t.audio] for t in on.plan.titles] == [
            [("ac3", False)],
            [("ac3", False)],
            [("ac3", False)],
            [("ac3", False), ("ac3", False)],
            [("ac3", True)],  # the sound that is kept
        ]

    def test_the_music_is_measured_with_the_sounds_of_the_movies(self, on: Written) -> None:
        names = [m for m in on.messages if m.startswith("Mesure du volume sonore")]
        assert names == [
            "Mesure du volume sonore du film 1/5 : Quiet",
            "Mesure du volume sonore du film 2/5 : Loud",
            "Mesure du volume sonore du film 3/5 : Surround",
            "Mesure du volume sonore du film 4/5 : Two",
            "Mesure du volume sonore de la musique du menu « Menu principal »",
        ]  # nothing for the fifth movie: its only sound is kept; the order is the disc's
        assert on.messages.index(names[-1]) < on.messages.index("Encodage du film 1/5 : Quiet")


class TestTheSameProjectWithoutIt:
    def test_every_sound_stays_where_its_source_is(self, off: Written, sources: Sources) -> None:
        """So the tests above could fail: the levels written are the sources' (an AC-3 that is
        copied is the source itself, a sound that is encoded is within a few tenths of it)."""
        files = {1: sources.quiet, 2: sources.loud, 3: sources.surround, 4: sources.two}
        for number, source in files.items():
            for track in range(SOUNDS[number]):
                written = off.clip(number).level(track).integrated
                assert abs(written - level(source, f"0:a:{track}")) <= 0.5, (number, track)
        assert abs(off.clip(5).level(0).integrated - level(sources.quiet)) <= 0.5
        assert abs(off.clip(6).level(0).integrated - level(sources.music)) <= 0.5

    def test_the_movies_are_as_far_apart_as_their_sources(self, off: Written) -> None:
        movies = [off.clip(n).level(0).integrated for n in (1, 2, 3)]
        assert max(movies) - min(movies) > 10
        assert not any(at_the_level(off.clip(n).level(0)) for n in (1, 2, 3))

    def test_the_ac3_that_is_conformant_is_copied_as_it_was(
        self, off: Written, sources: Sources
    ) -> None:
        assert [(a.codec, a.copy) for a in off.plan.titles[0].audio] == [("ac3", True)]
        assert coded(off.clip(1), 1) == [("ac3", 2, "384000")]
        assert coded(off.clip(3), 1) == [("ac3", 6, "384000")]
        written = frames(off.clip(1).path, "0:#0x1100")
        assert len(written) >= 200  # 8 s of 32 ms frames
        assert written == frames(sources.quiet, "0:a:0")[: len(written)]  # the very frames

    def test_the_report_says_nothing_of_the_loudness(self, off: Written) -> None:
        assert not {REENCODED, NOT_NORMALIZED} & set(off.codes())
        assert not any("LUFS" in warning for warning in off.report.warnings)
        assert not any(m.startswith("Mesure du volume") for m in off.messages)


class TestACopiedAc3IsEncodedAgainAndAnnounced:
    def test_each_ac3_that_a_disc_copies_gets_one_warning_that_names_it(self, on: Written) -> None:
        texts = on.notes(REENCODED)
        assert len(texts) == 3  # the quiet movie, the 5.1 one and the first sound of the two-sound
        for movie, number, rate in (("Quiet", 1, "192"), ("Surround", 1, "448"), ("Two", 1, "192")):
            found = [t for t in texts if f"« {movie} »" in t]
            assert len(found) == 1, (movie, texts)
            assert f"la piste audio {number} (" in found[0] and f"à {rate} kb/s" in found[0]
            assert "-23 LUFS" in found[0] and "perte" in found[0]

    def test_the_report_of_the_compilation_carries_each_of_them_once(self, on: Written) -> None:
        notes = on.notes(REENCODED) + on.notes(NOT_NORMALIZED)
        assert len(notes) == 4  # three AC-3 encoded again, one sound kept
        for text in notes:
            assert on.report.warnings.count(text) == 1, text

    def test_the_sound_of_the_aac_is_not_announced_it_was_never_copied(self, on: Written) -> None:
        assert not [t for t in on.notes(REENCODED) if "« Loud »" in t]
        assert not [t for t in on.notes(REENCODED) if "piste audio 2" in t]  # the AAC of "Two"

    def test_a_sound_that_is_kept_stays_as_it_is_and_says_so(
        self, on: Written, sources: Sources
    ) -> None:
        """The same file, with its sound kept: copied frame for frame, at its own level, with a
        warning that says the disc will not be uniform for it."""
        (text,) = on.notes(NOT_NORMALIZED)
        assert "« Kept »" in text and "la piste audio 1 (" in text and "pas réglé" in text
        written = frames(on.clip(5).path, "0:#0x1100")
        assert len(written) >= 200
        assert written == frames(sources.quiet, "0:a:0")[: len(written)]
        assert abs(on.clip(5).level(0).integrated - level(sources.quiet)) <= 0.1


@pytest.fixture(scope="module")
def kept(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> tuple[Written, Path]:
    """One movie with four sounds: AAC stereo, DTS 5.1 and FLAC stereo (16 bits), the last two
    kept as they are, all three at -30 LUFS."""
    ffmpeg_with(*SOUND_ENCODERS)
    root = tmp_path_factory.mktemp("kept")
    source = make_movie(
        root / "kept.mkv",
        [
            Track(-30.0, codec="aac", bit_rate="128k"),
            Track(-30.0, layout="5.1", codec="dca", bit_rate=None, options=("-strict", "-2")),
            Track(-30.0, codec="flac", bit_rate=None, options=("-sample_fmt:a:{n}", "s16")),
        ],
        seconds=8,
    )
    project = project_of([title("Gardé", source, keep=(2, 3))], normalize=True, name="Gardé")
    return write(root, project, qapp), source


class TestASoundThatIsKeptIsNotTouched:
    def test_the_plan_copies_the_dts_writes_the_flac_as_lpcm_and_converts_the_aac(
        self, kept: tuple[Written, Path]
    ) -> None:
        written, _ = kept
        assert [(a.codec, a.copy) for a in written.plan.titles[0].audio] == [
            ("ac3", False),
            ("dts", True),
            ("lpcm", False),
        ]

    def test_the_aac_alone_is_brought_to_the_level(self, kept: tuple[Written, Path]) -> None:
        written, _ = kept
        assert at_the_level(written.clip(1).level(0))

    def test_the_dts_is_the_source_frame_for_frame_at_its_own_level(
        self, kept: tuple[Written, Path]
    ) -> None:
        written, source = kept
        clip = written.clip(1)
        copied = frames(clip.path, "0:#0x1101")
        assert len(copied) >= 200
        assert copied == frames(source, "0:a:1")[: len(copied)]
        assert abs(clip.level(1).integrated - level(source, "0:a:1")) <= 0.1

    def test_the_lpcm_has_the_level_of_its_flac(self, kept: tuple[Written, Path]) -> None:
        written, source = kept
        assert abs(written.clip(1).level(2).integrated - level(source, "0:a:2")) <= 0.1

    def test_each_of_the_two_says_so(self, kept: tuple[Written, Path]) -> None:
        written, _ = kept
        notes = written.notes(NOT_NORMALIZED)
        assert len(notes) == 2
        assert "la piste audio 2 (DTS 5.1)" in notes[0]
        assert "la piste audio 3 (LPCM stéréo 16 bits 48 kHz)" in notes[1]
        assert written.notes(REENCODED) == []


@pytest.fixture(scope="module")
def edge(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> tuple[Written, Path]:
    """One movie whose sounds cannot all be brought to the level: a normal one, a silent one, one
    that lasts 0.3 s, one so faint (-60 LUFS) that 30 dB do not reach the target, and one whose
    sharp peaks stop the gain (a quiet tone and a burst each second) before it does."""
    root = tmp_path_factory.mktemp("edge")
    source = make_movie(
        root / "edge.mkv",
        [
            Track(-30.0, codec="aac", bit_rate="128k"),
            Track(None, codec="aac", bit_rate="64k"),
            Track(-30.0, codec="aac", bit_rate="128k", seconds=0.3),
            Track(-60.0, codec="aac", bit_rate="128k"),
            Track(-35.0, codec="aac", bit_rate="128k", bursts=0.5),
        ],
        seconds=8,
    )
    return write(root, project_of([title("Edge", source)], normalize=True), qapp), source


class TestWhatCannotBeBroughToTheLevel:
    def test_the_disc_is_written_and_the_sound_that_can_be_measured_is_on_the_target(
        self, edge: tuple[Written, Path]
    ) -> None:
        written, _ = edge
        assert at_the_level(written.clip(1).level(0))

    def test_a_silent_sound_stays_silent_and_a_short_one_is_not_boosted(
        self, edge: tuple[Written, Path]
    ) -> None:
        written, source = edge
        silent = written.clip(1).level(1)
        assert silent.integrated == FLOOR and silent.peak < -60
        assert written.clip(1).level(2).peak == pytest.approx(meter(source, "0:a:2").peak, abs=1.0)

    def test_a_faint_sound_is_raised_by_30_db_at_most(self, edge: tuple[Written, Path]) -> None:
        written, source = edge
        faint = meter(source, "0:a:3")
        assert faint.integrated == pytest.approx(-60.0, abs=0.5)
        assert written.clip(1).level(3).integrated == pytest.approx(faint.integrated + 30, abs=1.0)

    def test_a_sound_of_sharp_peaks_stops_where_its_peak_allows(
        self, edge: tuple[Written, Path]
    ) -> None:
        written, source = edge
        sharp = meter(source, "0:a:4")
        assert sharp.integrated == pytest.approx(-35.0, abs=1.0)
        assert sharp.peak < -9.0  # a gain up to the target would carry it above full scale
        reading = written.clip(1).level(4)
        assert reading.peak < -1.0  # as high as the peak of the standard allows, -2 dBTP
        assert reading.peak > -3.0
        assert reading.integrated == pytest.approx(sharp.integrated - 2.0 - sharp.peak, abs=1.0)
        assert reading.integrated < TARGET - 2.0  # and the target is not reached

    def test_the_report_names_each_sound_that_is_not_at_the_level(
        self, edge: tuple[Written, Path]
    ) -> None:
        written, _ = edge
        notices = [w for w in written.report.warnings if "« Edge »" in w and "volume" in w]
        assert len(notices) == 4
        for number in (2, 3, 4, 5):
            assert len([w for w in notices if title_subject("Edge", number) in w]) == 1
        assert not [w for w in notices if title_subject("Edge", 1) in w]
        (faint,) = [w for w in notices if title_subject("Edge", 4) in w]
        assert "30 dB" in faint
        (sharp,) = [w for w in notices if title_subject("Edge", 5) in w]
        assert "-2 dBTP" in sharp and "30 dB" not in sharp


@pytest.fixture(scope="module")
def remuxable(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """4 s of a picture written as bdmvkit writes it (so that a disc may copy it), with an AAC
    sound at -35 LUFS."""
    root = tmp_path_factory.mktemp("remux")
    video = encode(root / "video.mkv", bluray_options(fast=True), frames=96, muxer="matroska")
    sound = make_movie(root / "sound.mkv", [Track(-35.0, codec="aac", bit_rate="128k")], seconds=4)
    film = root / "film.mkv"
    run_ffmpeg("-i", video, "-i", sound, "-map", "0:v", "-map", "1:a", "-c", "copy", film)
    return film


class TestARemuxedMovie:
    """A movie whose picture is copied keeps the sound that is encoded, and it is brought to the
    level: the graph of its clip holds the gain with the video copied."""

    @staticmethod
    def remux(root: Path, film: Path, qapp: QApplication, *, normalize: bool) -> Written:
        movie = title("Remux", film)
        movie.encoding = EncodingMode.REMUX
        return write(root, project_of([movie], normalize=normalize), qapp)

    def test_the_sound_is_at_the_level_and_the_picture_is_copied(
        self, remuxable: Path, tmp_path: Path, qapp: QApplication
    ) -> None:
        written = self.remux(tmp_path, remuxable, qapp, normalize=True)
        assert written.plan.titles[0].copy_video
        assert "Copie de la vidéo du film 1/1 : Remux" in written.messages
        assert not [m for m in written.messages if m.startswith("Encodage")]
        assert "Mesure du volume sonore du film 1/1 : Remux" in written.messages
        assert at_the_level(written.clip(1).level(0))

    def test_it_stays_where_it_was_without_the_setting(
        self, remuxable: Path, tmp_path: Path, qapp: QApplication
    ) -> None:
        written = self.remux(tmp_path, remuxable, qapp, normalize=False)
        assert written.plan.titles[0].copy_video
        assert abs(written.clip(1).level(0).integrated - level(remuxable)) <= 0.5


class TestTheMenuMusic:
    def test_the_loop_has_no_gap_and_the_length_of_the_disc_without_the_setting(
        self, on: Written, off: Written
    ) -> None:
        """Three plays of the music of 20 s, written as a FLAC with its gain: the clip lasts as
        long as the one of the disc without the setting, and neither holds a silence."""
        lasting = [probe_media(w.clip(6).path).duration_ms for w in (on, off)]
        assert lasting[0] == pytest.approx(60_000, abs=200)
        assert abs(lasting[0] - lasting[1]) <= 100
        assert silences(on.clip(6).path, Clip.stream(0)) == []
        assert silences(off.clip(6).path, Clip.stream(0)) == []

    def test_the_level_is_the_same_all_along_the_loop(self, on: Written) -> None:
        """The first and the last seconds of the clip (the first and the third play) are at the
        same level: the gain does not change on the way."""
        menu = on.clip(6)
        assert at_the_level(menu.level(0))
        first, last = (menu.level(0, (start, 8.0)).integrated for start in (0.0, 50.0))
        assert abs(first - last) <= 0.5

    def test_a_music_that_is_long_enough_is_written_with_its_gain_all_the_same(
        self, tmp_path: Path, qapp: QApplication, sources: Sources
    ) -> None:
        """One play lasts more than the minimum: the file of the user used to go to the menu as it
        was. With the setting it is written again, with its gain (and still not looped)."""
        results: dict[bool, Written] = {}
        with music_at_least(10.0):  # the music lasts 20 s: one play
            for normalize in (False, True):
                disc = project_of(
                    [title("Quiet", sources.quiet)], normalize=normalize, music=sources.music
                )
                results[normalize] = write(tmp_path / str(normalize), disc, qapp)
        for written in results.values():
            assert probe_media(written.clip(2).path).duration_ms == pytest.approx(20_000, abs=200)
        assert abs(results[False].clip(2).level(0).integrated - level(sources.music)) <= 0.5
        assert at_the_level(results[True].clip(2).level(0))

    @pytest.mark.slow
    def test_the_minimum_of_five_minutes_is_fifteen_plays_of_twenty_seconds(
        self, tmp_path: Path, qapp: QApplication, sources: Sources
    ) -> None:
        disc = project_of([title("Quiet", sources.quiet)], normalize=True, music=sources.music)
        written = write(tmp_path, disc, qapp)
        clip = written.clip(2)
        assert probe_media(clip.path).duration_ms == pytest.approx(300_000, abs=300)
        assert at_the_level(clip.level(0))
        assert silences(clip.path, Clip.stream(0)) == []


class TestCancelling:
    def test_a_cancel_in_the_measure_leaves_nothing_and_encodes_nothing(
        self, tmp_path: Path, qapp: QApplication, sources: Sources
    ) -> None:
        project = project_of(
            [title("Quiet", sources.quiet), title("Loud", sources.loud)], normalize=True
        )
        job, folder = prepared(tmp_path, project, qapp)
        seen: list[str] = []

        def progress(message: str, fraction: float) -> None:
            seen.append(message)

        report = execute(
            job,
            progress=progress,
            cancel=lambda: any(m.startswith("Mesure du volume sonore") for m in seen),
        )
        assert report.outcome is Outcome.CANCELLED, report.message
        assert [m for m in seen if m.startswith("Mesure du volume sonore")] == [
            "Mesure du volume sonore du film 1/2 : Quiet"
        ]
        assert not [m for m in seen if m.startswith(("Encodage", "Copie", "Écriture"))]
        assert not folder.exists() and not job.assets_dir.exists()


def test_the_disc_has_a_clip_for_each_movie_and_one_for_the_menu(on: Written) -> None:
    assert [clip.path.name for clip in written_clips(on.folder)] == [
        f"{number:05d}.m2ts" for number in SOUNDS
    ]


def test_a_missing_filter_skips_here_and_fails_where_the_tools_are_required(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The meter of these tests is a filter (``ebur128``) that a minimal ffmpeg lacks: where
    ``BDSTYLER_REQUIRE_INTEGRATION`` is set (the CI job with ffmpeg) its absence must fail them,
    and the filters are looked up in the filters of ffmpeg, not in its encoders."""

    def outcome(name: str, kind: str) -> str:
        try:
            ffmpeg_with(name, kind=kind)
        except pytest.skip.Exception:
            return "skipped"
        except pytest.fail.Exception:
            return "failed"
        return "went on"

    assert outcome("ebur128", "filter") == "went on"
    assert outcome("libx264", "encoder") == "went on"
    assert outcome("libx264", "filter") != "went on"  # an encoder is no filter
    monkeypatch.delenv("BDSTYLER_REQUIRE_INTEGRATION", raising=False)
    assert outcome("no_such_filter", "filter") == "skipped"
    monkeypatch.setenv("BDSTYLER_REQUIRE_INTEGRATION", "1")
    assert outcome("no_such_filter", "filter") == "failed"
