"""A movie with many sound and subtitle tracks.

The program map table of its clip does not fit in one transport packet. ``bdmvkit`` reads the first
packet only, so such a movie failed to compile after all the encoding (an ``IndexError``, or a
track said to be missing): :mod:`bdstyler.bdmv.program_map` reads and retypes the table whole. Here
real films are compiled through ``core.pipeline`` in draft mode, and their clips are read back by
ffprobe, by the judges of the disc and by a count of the packets of the table.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core import media_import
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.core.tracks import subtitle_file_track
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.models import Action, ActionKind, AudioMode, Button, Project, Rect

from .audio_keep_support import ffmpeg_with
from .subtitle_support import run

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

#: The tracks of the movie: the table of its clip then takes two packets.
SOUNDS, SUBTITLES = 12, 24
LANGUAGES = ("eng", "fre", "ger", "spa", "ita", "por", "dut", "swe")
PMT_PID = 0x0100


@dataclass(frozen=True)
class Film:
    video: Path
    #: The subtitle files that the title adds, one for each of its subtitle tracks.
    subtitles: tuple[Path, ...]


@dataclass(frozen=True)
class Compiled:
    plan: DiscPlan
    folder: Path

    @property
    def clip(self) -> Path:
        return self.folder / "BDMV" / "STREAM" / "00001.m2ts"

    def judged(self) -> list[str]:
        """What the judges of the disc find wrong with it (nothing is expected)."""
        disc = bdparse.read_disc(self.folder)
        return semantics.failures(semantics.check_disc(expectations_from_plan(self.plan), disc))


@pytest.fixture(scope="module")
def film(tmp_path_factory: pytest.TempPathFactory) -> Film:
    """4 s of a flat picture with :data:`SOUNDS` sound tracks, a DTS first and AC-3 after it, and
    :data:`SUBTITLES` subtitle files."""
    ffmpeg = ffmpeg_with("dca")
    root = tmp_path_factory.mktemp("many-tracks")
    video = root / "film.mkv"
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", "color=c=0x203040:size=1920x1080:rate=24000/1001:duration=4",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=4",
        "-map", "0:v", *("-map", "1:a") * SOUNDS, "-ac", "2",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-c:a", "ac3", "-b:a", "192k", "-c:a:0", "dca", "-b:a:0", "768k", "-strict", "-2",
    ]  # fmt: skip
    for number in range(SOUNDS):
        command += [f"-metadata:s:a:{number}", f"language={LANGUAGES[number % len(LANGUAGES)]}"]
    run(*command, str(video))

    subtitles = []
    for number in range(SUBTITLES):
        path = root / f"piste{number + 1:02d}.{LANGUAGES[number % len(LANGUAGES)]}.srt"
        text = f"1\n00:00:01,000 --> 00:00:03,000\nPiste {number + 1}\n"
        path.write_text(text, encoding="utf-8")
        subtitles.append(path)
    return Film(video, tuple(subtitles))


def compile_film(film: Film, root: Path, *, keep_first: bool = False) -> Compiled:
    """A disc of one title, played by a button, with all the tracks of ``film``. ``keep_first``: the
    first sound, a DTS core, is kept and declared DTS-HD Master Audio."""
    title = media_import.new_title(film.video, media_import.analyze(film.video))
    title.name = "Film"
    title.subtitle_tracks[0:0] = [subtitle_file_track(path) for path in film.subtitles]
    if keep_first:
        assert title.media is not None
        title.media.audio[0] = replace(title.media.audio[0], profile="DTS-HD MA")
        title.audio_tracks[0].audio_mode = AudioMode.KEEP
    project = Project.new("Pistes")
    project.add_title(title)
    project.menus[0].elements.append(
        Button(
            id="play", label="Lire", rect=Rect(160, 300, 480, 90),
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
        )
    )  # fmt: skip
    folder = root / "disc"
    job = prepare(
        project,
        CompileSettings(folder, None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
        render_subtitles=render_screen,
    )
    report = execute(job)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    return Compiled(job.plan, folder)


def table_packets(clip: Path) -> int:
    """How many transport packets the first program map table of ``clip`` takes."""
    data = clip.read_bytes()
    packets = 0
    for at in range(0, len(data), 192):
        header = data[at + 4 : at + 8]  # (4 bytes of arrival time come first)
        if (header[1] & 0x1F) << 8 | header[2] != PMT_PID:
            continue
        if header[1] & 0x40 and packets:  # the table comes again
            break
        packets += 1
    return packets


@pytest.fixture(scope="module")
def compiled(film: Film, tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> Compiled:
    return compile_film(film, tmp_path_factory.mktemp("compiled"))


def test_the_table_of_the_clip_takes_more_than_one_packet(compiled: Compiled) -> None:
    assert table_packets(compiled.clip) > 1


def test_every_track_is_in_the_clip(compiled: Compiled) -> None:
    media = probe_media(compiled.clip)
    assert (len(media.audio), len(media.subtitles)) == (SOUNDS, SUBTITLES)


def test_the_disc_is_as_the_plan_says(compiled: Compiled) -> None:
    assert compiled.judged() == []
    disc = bdparse.read_disc(compiled.folder)
    counts = disc["playlists"]["00001"]["items"][0]["stn_counts"]
    assert (counts["audio"], counts["pg"]) == (SOUNDS, SUBTITLES)


def test_a_dts_hd_track_is_marked_in_a_table_of_two_packets(
    film: Film,
    tmp_path: Path,
    qapp: QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # ffmpeg makes no DTS-HD: a DTS core declared as one takes the path of a real one, whose type
    # is written in the table after muxing. The writer reads the file again and would refuse it.
    monkeypatch.setattr(bdmvkit_writer, "_check_sound", lambda *_: None)
    disc = compile_film(film, tmp_path, keep_first=True)
    assert table_packets(disc.clip) > 1
    table = bdparse.read_disc(disc.folder)["streams"]["00001"]["pmt"]
    assert table["crc_ok"]
    types = {int(entry["pid"], 16): int(entry["type"], 16) for entry in table["streams"]}
    assert types[0x1100] == 0x86  # DTS-HD Master Audio
    assert types[0x1101] == 0x81  # AC-3
    assert disc.judged() == []
