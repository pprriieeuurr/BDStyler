"""Makes the BDStyler qualification disc: test media → project → BDMV → ISO.

    .venv\\Scripts\\python tools\\make_qualification_disc.py [--out FOLDER] [--quick] [--draft]
        [--copy [FORMAT]] [--music] [--video-menu] [--interlaced | --fields | --cadence {25,29.97} |
        --video-format 720 | --keep-audio | --loudness | --subtitle-look {low,high} |
        --bitmap-subtitles | --subtitle-formats | --popup [--video-format 720] |
        --image-buttons | --thumbnails | --chapter-menus]

Steps:

1. **test media** (ffmpeg): two 1080p 23.976 fps videos whose picture carries, burned in, the
   title, the current chapter with its expected start and the elapsed time; one tone per audio
   track (AC-3 2.0 copied, AAC 5.1 converted to AC-3 5.1); a text subtitle track and a PGS track
   inside the movie, two separate SRT files (``bdstyler.core.qualification``);
2. **project** ``essai.bdstyler`` (can be opened in BDStyler) and **compilation** through the
   application's chain (``core.pipeline``): the ``BDSTYLER_ESSAI/`` folder and the
   ``BDSTYLER_ESSAI.iso`` image;
3. **software checks** before any burning: streams of each clip (H.264 High 4.1, audio tracks,
   PGS tracks), ATS, bounded PES packets outside video, subtitles shown by ffmpeg's decoder at
   their time, the independent judges of ``bdstyler.diagnostics`` (the disc does what the plan
   asks, the palette of the buttons of each menu, UDF structures of the image), libbluray on the
   folder and on the image;
4. **test sheet** ``fiche-de-test.md``: identity of the disc (SHA-256), result of the checks,
   and the checklist to fill in in front of the player (copied from ``docs/QUALIFICATION.md``).

``--quick``: short titles (≈ 1 min in all) to check the tool itself — without the libbluray
check, which ignores titles shorter than 180 s. ``--draft``: fast encoding, **not compliant**:
do not burn. ``--copy``: the bonus is encoded the way a Blu-ray wants it (bdmvkit's settings,
a key picture on its chapter) and its video **copied** onto the disc without re-encoding
(experimental); more checks make sure it was copied, and judge its clip picture by picture.
``--copy FORMAT`` copies a bonus of another format that the copy accepts since 1.3.0 (1440x1080
anamorphic, 1080i at 25 or 29.97, 720p; experimental, not tried on a player yet), on a disc of
that format that is tried alone (``qualification_copy.py``, rows of checklist G).
``--music``: the main menu plays a music again and again (experimental): three rising
notes then a silence, so that the moment it starts again is heard, played as many times in a row
as the clip of the menu takes (5 minutes; 3 times only with ``--quick``, a clip of 5 minutes being
long to encode); five more checks listen to the clip of that menu and make sure that the other
menus stay silent. ``--video-menu``: a video plays behind the main menu, again and again (since
2.8.0, experimental, not tried on a player yet; ``qualification_video_menu.py``, checklist X),
alone or with ``--music``. ``--interlaced``: a third title, a source coded with fields (23.976
pictures
of two fields, top field first, a white bar crossing the picture) that BDStyler deinterlaces by
default (experimental, not tried on a player yet); its button is the last one of the "Langues
(essais)" menu, and more checks make sure that the source does comb and that its clip on the disc
no longer does (``idet``). ``--fields``: the same third title, but whose fields are **kept** and
written as 1080i (experimental, not tried on a player yet): the disc is then at 25 frames per
second, the three videos of the disc too (the source of that title: 25 pictures of two fields,
50 fields a second, the bar moving at each field); its checks read the clip back with ffprobe
(``field_order``), ``idet`` (fields still of different times, the top one first) and the SPS of
the stream (fields coded as MBAFF), and the sheet adds checklist J instead of checklist I. Not
to be combined with ``--copy`` (the copied bonus is at 23.976) nor ``--music``: one more thing to
tell apart on a disc that is already an experiment. ``--cadence 25`` or ``--cadence 29.97``: a disc
at that rate (experimental, not tried on a player yet) with two more titles made from one source at
twice the rate, one picture in two dropped or real 1080i fields built (``qualification_cadence.py``
says how it is judged, checklist K of the sheet); it goes with none of the options above.
``--video-format 720``: the same disc as a 1280x720 disc at 50 pictures a second (experimental, not
tried on a player yet; ``qualification_720.py``, checklist L), alone too. ``--keep-audio``: the
movie has two sound tracks more, a DTS 5.1 and a lossless 5.1 that the disc keeps (the DTS copied,
the other written as LPCM; experimental, tried on one player; ``qualification_audio.py``,
checklist M), alone too. ``--loudness``: the sounds of the disc at very different levels, and the
setting that brings them to one level on (the AC-3 tracks that are copied are encoded again;
not tried on a player yet; ``qualification_loudness.py``, checklist N), alone too, with a music
of its own in the main menu. ``--subtitle-look low`` or ``high``: the subtitles with a box behind
the text (experimental), the thick outline, a low or a high margin and a look of their own for the
English track of the movie, yellow and larger (since 1.5.0, not tried on a player yet;
``qualification_subtitles.py``, checklist O), alone too. ``--bitmap-subtitles``: two picture
subtitle tracks more in the movie, a DVD one and a DVB one, converted to PGS (since 1.5.0,
experimental, not tried on a player yet; ``qualification_bitmap.py``, checklist P), alone too.
``--subtitle-formats``: four subtitle files more in the movie, an ASS file that keeps its colors and
places, a WebVTT file, an SRT file that is delayed by 1500 ms and a forced SRT file (since 1.5.0,
the colors, the places and the forced flag experimental, not tried on a player yet;
``qualification_formats.py``, checklist Q), alone too. ``--image-buttons``: pictures on the six
buttons of the main menu, one for each state, one for the three states with a border of its own in
each, one with transparent parts on a plate, a smooth one of many colors, one that is not found
and none (since 2.2.0, not tried on a player yet; ``qualification_buttons.py``, checklist S), alone
too. ``--thumbnails``: five buttons show a video, the four of the "Chapitres" menu the movie at
their chapter and "Bonus" the bonus, the picture burned in the background of the menu with a hole
in the button over it (since 2.2.0, not tried on a player yet; ``qualification_thumbnails.py``,
checklist T), alone too. ``--chapter-menus``: the "Chapitres" menu is made by the generator of
the application, two pages of two chapter buttons with "Retour", "Suivant" and "Précédent" (since
2.2.0, not tried on a player yet; ``qualification_chapters.py``, checklist U), alone too.
``--popup``: the movie has the pop-up menu that BDStyler makes of a title, which the Pop-up key
of the remote shows over the picture while it plays on (since 2.4.0, experimental, tried on one
player; ``qualification_popup.py``, checklist W), alone too but for ``--video-format 720``, which
goes with it.
Return code: 0 if all the checks pass.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.metadata
import itertools
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from array import array
from collections.abc import Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

os.environ.setdefault("QT_QPA_PLATFORM", "windows" if sys.platform == "win32" else "offscreen")

import qualification_720 as hd720_tool
import qualification_audio as audio_tool
import qualification_bitmap as bitmap_tool
import qualification_buttons as buttons_tool
import qualification_cadence as cadence_tool
import qualification_chapters as chapters_tool
import qualification_copy as copy_tool
import qualification_formats as formats_tool
import qualification_loudness as loudness_tool
import qualification_popup as popup_tool
import qualification_subtitles as subtitles_tool
import qualification_thumbnails as thumbnails_tool
import qualification_video_menu as video_menu_tool
from PySide6.QtGui import QFontDatabase, QGuiApplication
from qualification_support import (
    BAR_HEIGHT,
    BAR_SPEED,
    BAR_WIDTH,
    FPS,
    Check,
    QualificationError,
    idet,
    picture,
    run,
    sine,
    streams,
    tool,
)

from bdstyler import __version__
from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.ats import ats_regressions
from bdstyler.bdmv.pes_check import pes_stamps, unbounded_pes
from bdstyler.bdmv.pgs import Display, write_pgs
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.bdmv.video_copy import VideoCopyError, scan_video
from bdstyler.core import media_import
from bdstyler.core import qualification as q
from bdstyler.core.pipeline import (
    CompileSettings,
    Outcome,
    default_iso_backend,
    default_writer,
    execute,
    prepare,
)
from bdstyler.core.project_io import save_project
from bdstyler.core.qualification_copy import CopyVariant
from bdstyler.diagnostics import bdparse, semantics, udfcheck
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.models import VideoFormat
from bdstyler.subtitles import SubtitleStyle, parse_srt, screens

ROOT = Path(__file__).resolve().parent.parent
GRID = ROOT / "docs" / "QUALIFICATION.md"
GRID_START, GRID_END = "<!-- grille -->", "<!-- /grille -->"
#: Checklist of a disc whose main menu plays a music (``--music``), after the others.
MUSIC_START, MUSIC_END = "<!-- musique -->", "<!-- /musique -->"
#: Checklist of a disc with an interlaced title (``--interlaced``), after the others.
INTERLACED_START, INTERLACED_END = "<!-- entrelace -->", "<!-- /entrelace -->"
#: Checklist of a disc whose interlaced title keeps its fields (``--fields``), instead of it.
FIELDS_START, FIELDS_END = "<!-- champs -->", "<!-- /champs -->"
FONTS = (
    Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "arialbd.ttf",
    Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "arial.ttf",
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    Path("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"),
    Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
)
#: Twice the rate of the disc: the pictures of an interlaced source are made of two of these.
FIELDS = "48000/1001"
#: The same two rates for the disc of ``--fields``, which runs at 25 frames per second.
FPS_25_TEXT, FIELDS_50_TEXT = "25", "50"


# --------------------------------------------------------------------------- #
# External tools
# --------------------------------------------------------------------------- #
def check_prerequisites(filters_needed: tuple[str, ...] = ()) -> Path:
    ffmpeg = tool("ffmpeg")
    tool("ffprobe")
    encoders = run([ffmpeg, "-hide_banner", "-encoders"])
    filters = run([ffmpeg, "-hide_banner", "-filters"])
    if "libx264" not in encoders:
        raise QualificationError("ffmpeg must be built with libx264.")
    if re.search(r"\bdrawtext\b", filters) is None:
        raise QualificationError("ffmpeg must have the drawtext filter (libfreetype).")
    for name in filters_needed:  # a variant of the disc that makes or writes with another filter
        if re.search(rf"\b{name}\b", filters) is None:
            raise QualificationError(f"ffmpeg must have the {name} filter (a GPL build).")
    for module in ("bdmvkit", "udfkit"):
        try:
            importlib.metadata.version(module)
        except importlib.metadata.PackageNotFoundError as exc:
            raise QualificationError(
                f'The {module} library is missing: pip install -e ".[dev,disc]".'
            ) from exc
    font = next((path for path in FONTS if path.is_file()), None)
    if font is None:
        raise QualificationError("No TrueType font found to burn in the text.")
    return font


# --------------------------------------------------------------------------- #
# Test media
# --------------------------------------------------------------------------- #
def interlaced_picture(folder: Path, seconds: int, fields: str = FIELDS) -> str:
    """lavfi graph of the interlaced source: the test pattern, the title, the elapsed time and a
    white bar crossing the picture, drawn at twice the disc's rate (``fields``: 1/47.95 s between
    two instants at 23.976 pictures a second, 1/50 s at 25) then woven two by two into pictures
    of two fields, the top one first (``interlace``). Each picture holds two instants: a title
    that is not deinterlaced shows a comb on the edges of the bar. One generator for both
    discs: ``--interlaced`` (deinterlaced) and ``--fields`` (kept) differ by the rate only.
    """
    base = picture(
        folder, "testsrc2", seconds, "TITRE 3 · SOURCE ENTRELACÉE", (), "entrelace", rate=fields
    )
    bar = f"color=c=white:size={BAR_WIDTH}x{BAR_HEIGHT}:rate={fields}:duration={seconds}"
    across = f"mod(t*{BAR_SPEED},{1920 - BAR_WIDTH})"
    return (
        f"{base}[fond];{bar}[barre];"
        f"[fond][barre]overlay=x='{across}':y=300,interlace=scan=tff,format=yuv420p"
    )


def render_pgs(srt_text: str, out: Path, video720: bool = False) -> None:
    """Test PGS track, made by BDStyler's own subtitle chain, for the frame of the disc."""
    style = hd720_tool.subtitle_style_720() if video720 else SubtitleStyle()
    displays = []
    for shot in screens(parse_srt(srt_text).cues):
        image = render_screen(shot.blocks, style)
        if image is None:
            raise QualificationError("Rendering the subtitles drew nothing (font?).")
        displays.append(Display(shot.start, shot.end, image))
    write_pgs(out, displays, size=(style.frame_width, style.frame_height))


def make_media(
    folder: Path,
    font: Path,
    spec: q.QualificationSpec,
    *,
    copy: CopyVariant | None = None,
    music: bool = False,
    interlaced: bool = False,
    fields: bool = False,
    cadence: cadence_tool.Cadence | None = None,
    video720: bool = False,
    keep_audio: bool = False,
    loudness: bool = False,
    bitmap: bool = False,
    formats: bool = False,
    image_buttons: bool = False,
    thumbnails: bool = False,
) -> q.QualificationSources:
    """The test media; ``copy``: the bonus encoded the way a Blu-ray wants it in the format of
    that variant (bdmvkit's settings, a key picture on its chapter), to be copied onto the disc as
    it is, the movie and the disc being of that format too (``qualification_copy.py``); ``music``:
    the music of the main menu too, three notes then a silence; ``interlaced``: a third movie,
    coded with fields (x264 ``tff``), at the rate of the disc; ``fields`` (with ``interlaced``):
    the disc is at 25 pictures a second, and so are the three movies; ``cadence``: the disc is
    at its rate, the movie and the bonus too, and a fourth movie runs at twice that rate;
    ``video720``: the movie and the bonus are 1280x720 at 50 pictures a second;
    ``keep_audio``: two sound tracks more in the movie, a DTS 5.1 and a lossless 5.1;
    ``loudness``: each sound at a level of its own, and the music of the main menu;
    ``bitmap``: two picture subtitle tracks more in the movie, a DVD and a DVB one;
    ``formats``: four subtitle files more, written beside the others (ASS, WebVTT, SRT, SRT);
    ``image_buttons``: the pictures of the buttons of the main menu, written in a folder of theirs;
    ``thumbnails``: a band across the middle of the movie, of the color of its chapter.
    """
    rate, field_rate = (FPS_25_TEXT, FIELDS_50_TEXT) if fields else (FPS, FIELDS)
    if cadence is not None:
        rate = cadence.text
    size = (1920, 1080)
    if video720:
        rate, size = hd720_tool.RATE, hd720_tool.SIZE
    elif copy is not None:  # the disc, its movie and its bonus are of the format of the copy
        rate, size = copy.rate_text, copy.frame
    ffmpeg = tool("ffmpeg")
    levels = loudness_tool.gains() if loudness else loudness_tool.NO_GAINS
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(font, folder / "police.ttf")
    sources = q.QualificationSources(
        film=folder / "film.mkv",
        bonus=folder / "bonus.mkv",
        film_srt=folder / "film.fr.srt",
        bonus_srt=folder / "bonus.fr.srt",
        bonus_srt_en=folder / "bonus.en.srt",
        music=folder / "musique.flac" if music or loudness else None,
        interlaced=folder / "entrelace.mkv" if interlaced else None,
        cadence=folder / "cadence.mkv" if cadence is not None else None,
        formats=formats_tool.write_sources(folder) if formats else (),
        buttons=buttons_tool.write_sources(folder) if image_buttons else None,
    )
    sources.film_srt.write_text(q.film_subtitles_fr(spec), encoding="utf-8")
    sources.bonus_srt.write_text(q.bonus_subtitles_fr(spec), encoding="utf-8")
    sources.bonus_srt_en.write_text(q.bonus_subtitles_en(spec), encoding="utf-8")
    english = folder / "film.en.srt"
    english.write_text(q.film_subtitles_en(spec), encoding="utf-8")
    german = folder / "film.de.sup"
    render_pgs(q.film_subtitles_de(spec), german, size == hd720_tool.SIZE)

    film_graph = picture(
        folder, "testsrc2", spec.film_seconds, "TITRE 1 · FILM D'ESSAI", spec.film_chapters, "film",
        rate, size,
    )  # fmt: skip
    if video720:  # the bar that judges the 50 pictures a second
        film_graph = hd720_tool.moving(film_graph, spec.film_seconds)
    if thumbnails:  # the strips that the buttons show of it must look nothing alike
        film_graph = thumbnails_tool.with_bands(film_graph, spec.film_chapters, spec.film_seconds)
    print("  test movie…", flush=True)
    more_inputs, more_maps, more_options = (
        audio_tool.film_arguments(spec.film_seconds, first_input=5) if keep_audio else ([], [], [])
    )
    picture_maps: list[str] = []  # the picture subtitle tracks come after the three others
    if bitmap:
        print("  picture subtitle tracks…", flush=True)
        added_inputs, picture_maps, added_options = bitmap_tool.film_arguments(
            bitmap_tool.make_tracks(folder), first_input=5
        )
        more_inputs, more_options = more_inputs + added_inputs, more_options + added_options
    run(
        [
            ffmpeg, "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i", film_graph,
            *sine(q.FILM_FRENCH_TONE, spec.film_seconds, gain_db=levels.film_french),
            *sine(q.FILM_ENGLISH_TONE, spec.film_seconds, beeps=True, gain_db=levels.film_english),
            "-i", english.name, "-i", german.name, *more_inputs,
            "-map", "0:v", "-map", "1:a", "-map", "2:a", *more_maps, "-map", "3:s", "-map", "4:s",
            *picture_maps,
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a:0", "ac3", "-b:a:0", "192k", "-ac:a:0", "2",
            "-c:a:1", "aac", "-b:a:1", "384k", "-ac:a:1", "6",
            "-c:s:0", "srt", "-c:s:1", "copy",
            "-metadata:s:a:0", "language=fre", "-metadata:s:a:0", "title=Français 2.0 · 440 Hz",
            "-metadata:s:a:1", "language=eng", "-metadata:s:a:1", "title=English 5.1 · 880 Hz",
            "-metadata:s:s:0", "language=eng", "-metadata:s:s:0", "title=English (texte)",
            "-metadata:s:s:1", "language=ger", "-metadata:s:s:1", "title=Deutsch (PGS)",
            *more_options, str(sources.film),
        ],
        cwd=folder,
    )  # fmt: skip
    if copy is not None:  # encoded as the writing encodes, its chapter on a key picture
        keys = [start for start in spec.bonus_chapters if start > 0]
        bonus_graph = copy_tool.bonus_graph(folder, spec, copy)
        bonus_video = copy_tool.bonus_video(copy, keys)
    else:
        bonus_graph = picture(
            folder, "smptehdbars", spec.bonus_seconds, "TITRE 2 · BONUS", spec.bonus_chapters,
            "bonus", rate, size,
        )  # fmt: skip
        bonus_video = [
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
        ]
    print("  bonus…", flush=True)
    run(
        [
            ffmpeg, "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i", bonus_graph,
            *sine(q.BONUS_TONE, spec.bonus_seconds, gain_db=levels.bonus),
            "-map", "0:v", "-map", "1:a", *bonus_video,
            "-c:a", "ac3", "-b:a", "192k", "-ac", "2",
            "-metadata:s:a:0", "language=fre", "-metadata:s:a:0", "title=Français 2.0 · 660 Hz",
            str(sources.bonus),
        ],
        cwd=folder,
    )  # fmt: skip
    if sources.interlaced is not None:
        print("  interlaced source…", flush=True)
        run(
            [
                ffmpeg, "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i",
                interlaced_picture(folder, spec.interlaced_seconds, field_rate),
                *sine(q.INTERLACED_TONE, spec.interlaced_seconds),
                "-map", "0:v", "-map", "1:a",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p",
                "-x264-params", "tff=1", "-c:a", "ac3", "-b:a", "192k", "-ac", "2",
                "-metadata:s:a:0", "language=fre",
                "-metadata:s:a:0", f"title=Français 2.0 · {q.INTERLACED_TONE} Hz",
                str(sources.interlaced),
            ],
            cwd=folder,
        )  # fmt: skip
    if cadence is not None:
        print(f"  source at {cadence.double_label} pictures a second…", flush=True)
        cadence_tool.make_source(folder, spec, cadence)
    if sources.music is not None:
        print("  music of the main menu…", flush=True)
        notes = list(itertools.chain.from_iterable(sine(n, spec.music_note) for n in q.MUSIC_NOTES))
        joined = "".join(f"[{k}:a]" for k in range(len(q.MUSIC_NOTES)))
        louder = "" if levels.music is None else f",volume={levels.music:.2f}dB"
        pad = f"apad=pad_dur={spec.music_note}"
        graph = f"{joined}concat=n={len(q.MUSIC_NOTES)}:v=0:a=1,{pad}{louder}[a]"
        run(
            [
                ffmpeg, "-hide_banner", "-v", "error", "-y", *notes, "-filter_complex", graph,
                "-map", "[a]", "-c:a", "flac", str(sources.music),
            ],
            cwd=folder,
        )  # fmt: skip
    (folder / "police.ttf").unlink()  # working copy for drawtext: no use afterwards
    return sources


# --------------------------------------------------------------------------- #
# Software checks
# --------------------------------------------------------------------------- #
def check_clip(
    clip: Path, *, audio: dict[str, int], subtitles: int, size: tuple[int, int] = (1920, 1080)
) -> list[Check]:
    """Streams of a clip: compliant video, the expected audio (PID → channels), PGS tracks, ATS."""
    found = streams(clip)
    checks: list[Check] = []
    video = [s for s in found if s.get("codec_name") == "h264"]
    v = video[0] if video else {}
    checks.append(
        Check(
            f"{clip.name}: H.264 High 4.1 video, {size[0]}×{size[1]}",
            (v.get("profile"), v.get("level"), v.get("width"), v.get("height"))
            == ("High", 41, *size),
            f"{v.get('profile')} {v.get('level')} {v.get('width')}×{v.get('height')}",
        )
    )
    got_audio = {
        str(s.get("id")): int(str(s.get("channels") or 0))
        for s in found
        if s.get("codec_name") == "ac3"
    }
    checks.append(
        Check(
            f"{clip.name}: AC-3 audio tracks (PID: channels)",
            got_audio == audio,
            ", ".join(f"{pid}: {ch}" for pid, ch in sorted(got_audio.items())) or "none",
        )
    )
    pg = sorted(str(s.get("id")) for s in found if s.get("codec_name") == "hdmv_pgs_subtitle")
    expected_pg = [f"0x{0x1200 + k:04x}" for k in range(subtitles)]
    checks.append(Check(f"{clip.name}: PGS tracks", pg == expected_pg, ", ".join(pg) or "none"))
    regressions = ats_regressions(clip)
    checks.append(
        Check(f"{clip.name}: increasing ATS", regressions == 0, f"{regressions} regression(s)")
    )
    return checks


def gray_frame(clip: Path, at: float, subtitle: int | None) -> bytes:
    graph = (
        f"[0:v:0][0:s:{subtitle}]overlay,scale=480:270[v]"
        if subtitle is not None
        else "[0:v:0]scale=480:270[v]"
    )
    done = subprocess.run(
        [
            tool("ffmpeg"), "-hide_banner", "-v", "error", "-i", str(clip), "-filter_complex",
            graph, "-map", "[v]", "-ss", f"{at:.3f}", "-frames:v", "1", "-f", "rawvideo",
            "-pix_fmt", "gray", "-",
        ],
        capture_output=True, timeout=300, check=True,
    )  # fmt: skip
    return done.stdout


def subtitle_visible(clip: Path, at: float, subtitle: int) -> int:
    """Pixels changed by the ``subtitle`` track at the instant ``at`` (0: nothing shown)."""
    plain, covered = gray_frame(clip, at, None), gray_frame(clip, at, subtitle)
    return sum(1 for a, b in zip(plain, covered, strict=False) if abs(a - b) > 40)


def check_subtitles(film: Path, bonus: Path, more: Sequence[tuple[int, str]] = ()) -> list[Check]:
    """ffmpeg's PGS decoder shows each track during a subtitle, and nothing in between (``more``:
    the tracks of the movie that a variant adds, their position and name)."""
    checks = []
    first = 5.0  # first numbered subtitle of each track of the movie: 0:05 → 0:09
    tracks = ((0, "FR (SRT file)"), (1, "EN (video's text track)"), (2, "DE (PGS)"), *more)
    for track, label in tracks:
        try:
            shown, hidden = (subtitle_visible(film, at, track) for at in (first + 1, 2.0))
        except subprocess.CalledProcessError:  # a disc made without the track: the clip lacks it
            checks.append(Check(f"movie: {label} subtitles shown on time", False, "no such track"))
            continue
        checks.append(
            Check(
                f"movie: {label} subtitles shown on time",
                shown > 200 and hidden == 0,
                f"{shown} px at {q.clock(first + 1)}, {hidden} px at 0:02",
            )
        )
    split = 37.0  # FR no. 4 (0:35 → 0:39): two lines, object of more than 64 KiB in two segments
    shown = subtitle_visible(film, split, 0)
    checks.append(
        Check(
            "movie: FR subtitle no. 4 (object in several segments) shown",
            shown > 200,
            f"{shown} px at {q.clock(split)}",
        )
    )
    for track, label in ((0, "FR (track 1)"), (1, "EN (track 2, at startup)")):
        shown = subtitle_visible(bonus, 2.0, track)
        checks.append(
            Check(f"bonus: {label} subtitles from 0:01", shown > 200, f"{shown} px at 0:02")
        )
    return checks


def check_interlaced(source: Path, clip: Path) -> list[Check]:
    """``--interlaced``: the source made by the tool has two fields of different times per picture
    (or the next check would prove nothing), and its clip on the disc has none any more: ``idet``
    finds whole pictures there, deinterlaced by the encoding (the plan's ``deinterlace``).
    """
    tff, bff, whole = idet(source)
    combed = tff > 4 * (whole + bff)
    tff2, bff2, whole2 = idet(clip)
    deinterlaced = whole2 > 4 * (tff2 + bff2)
    return [
        Check(
            f"{source.name}: pictures of two fields, the top one first (idet)",
            combed,
            f"{tff} top field first, {bff} bottom field first, {whole} whole",
        ),
        Check(
            f"{clip.name}: interlaced source deinterlaced, no comb (idet)",
            deinterlaced,
            f"{whole2} whole, {tff2} top field first, {bff2} bottom field first",
        ),
    ]


def check_fields(source: Path, clip: Path) -> list[Check]:
    """``--fields``: the clip of the interlaced title holds the fields of its source, written as
    1080i, the top one first, as three readers agree: ``idet`` finds that the source made by the
    tool does comb (or the next checks would prove nothing) and that its clip still does, ffprobe
    reads ``field_order`` ``tt`` in the clip, and its SPS says that the fields are coded as
    MBAFF (``bdmv/video_copy.py`` reads it back: no code shared with the writing).
    """
    tff, bff, whole = idet(source)
    combed = tff > 4 * (whole + bff)
    tff2, bff2, whole2 = idet(clip)
    kept = tff2 > 4 * (whole2 + bff2)
    video = [s for s in streams(clip) if s.get("codec_name") == "h264"]
    order = str(video[0].get("field_order")) if video else "no video"
    try:
        sps = scan_video(clip).sps
    except VideoCopyError:  # a clip that cannot be read
        sps = None
    coded = sps is not None and not sps.frame_mbs_only and sps.mb_adaptive_frame_field
    return [
        Check(
            f"{source.name}: pictures of two fields, the top one first (idet)",
            combed,
            f"{tff} top field first, {bff} bottom field first, {whole} whole",
        ),
        Check(
            f"{clip.name}: 1080i, top field first (ffprobe field_order)",
            order == "tt",
            order,
        ),
        Check(
            f"{clip.name}: fields kept, still of different times, the top one first (idet)",
            kept,
            f"{tff2} top field first, {bff2} bottom field first, {whole2} whole",
        ),
        Check(
            f"{clip.name}: fields coded as MBAFF (SPS)",
            coded,
            "no SPS read"
            if sps is None
            else f"frame_mbs_only={sps.frame_mbs_only}, mbaff={sps.mb_adaptive_frame_field}",
        ),
    ]


def heard(clip: Path, start: float, seconds: float) -> tuple[float, int]:
    """What the first sound track of ``clip`` holds over a window: the frequency of its tone
    (Hz: a pure tone crosses zero twice per period) and its loudest sample (of 32,768).
    """
    done = subprocess.run(
        [
            tool("ffmpeg"), "-hide_banner", "-v", "error", "-ss", f"{start:.3f}",
            "-t", f"{seconds:.3f}", "-i", str(clip), "-map", "0:a:0", "-ac", "1",
            "-ar", "48000", "-f", "s16le", "-",
        ],
        capture_output=True, timeout=300, check=True,
    )  # fmt: skip
    samples = array("h")
    samples.frombytes(done.stdout[: len(done.stdout) // 2 * 2])
    if sys.byteorder == "big":
        samples.byteswap()
    if not samples:
        return 0.0, 0
    crossings = sum((a < 0) != (b < 0) for a, b in itertools.pairwise(samples))
    return crossings / 2 / (len(samples) / 48000), max(abs(sample) for sample in samples)


def check_music(plan: DiscPlan, stream_dir: Path, spec: q.QualificationSpec) -> list[Check]:
    """``--music``: the clip of the main menu holds its music — one stereo AC-3 track, the sound
    file played as many times in a row as the writer plays it, its three notes in their order then
    its silence, and its first note again after them — and the clips of the other menus have no
    sound. The clips of the menus follow those of the titles, in order.
    """
    clips = [
        stream_dir / f"{number:05d}.m2ts"
        for number, _ in enumerate(plan.menus, len(plan.titles) + 1)
    ]
    main, others = clips[0], clips[1:]
    sound = [s for s in streams(main) if s.get("codec_name") == "ac3"]
    tracks = [(str(s.get("id")), int(str(s.get("channels") or 0))) for s in sound]
    length = float(
        run(
            [
                tool("ffprobe"), "-v", "error", "-show_entries", "format=duration",
                "-of", "default=nokey=1:noprint_wrappers=1", str(main),
            ]
        ).strip()
        or 0
    )  # fmt: skip
    note, margin = spec.music_note, spec.music_note / 4  # away from the change of note
    plays = bdmvkit_writer.music_plays(spec.music_seconds)
    tones, silence, again = [], (0.0, 0), 0.0
    if sound:
        tones = [
            heard(main, k * note + margin, note - 2 * margin)[0] for k in range(len(q.MUSIC_NOTES))
        ]
        silence = heard(main, len(q.MUSIC_NOTES) * note + margin, note - 2 * margin)
        if plays > 1:
            again = heard(main, spec.music_seconds + margin, note - 2 * margin)[0]
    noisy = [
        clip.name for clip in others if any(s.get("codec_type") == "audio" for s in streams(clip))
    ]
    return [
        Check(
            f"{main.name} (main menu): its music, one stereo AC-3 track",
            tracks == [("0x1100", 2)],
            ", ".join(f"{pid}: {channels}" for pid, channels in tracks) or "no sound",
        ),
        Check(
            f"{main.name} (main menu): its music {plays} time(s) in a row"
            f" ({plays * spec.music_seconds} s)",
            abs(length - plays * spec.music_seconds) <= 0.2,
            f"{length:.2f} s",
        ),
        Check(
            f"{main.name} (main menu): its three notes in order, then a silence",
            len(tones) == len(q.MUSIC_NOTES)
            and all(abs(tone - want) <= 5 for tone, want in zip(tones, q.MUSIC_NOTES, strict=True))
            and silence[1] < 330,  # 1 % of the full scale
            ", ".join(f"{tone:.0f} Hz" for tone in tones) + f", then a peak of {silence[1]}"
            if tones
            else "nothing to listen to",
        ),
        Check(
            f"{main.name} (main menu): its first note again at {spec.music_seconds} s",
            plays == 1 or abs(again - q.MUSIC_NOTES[0]) <= 5,
            f"{again:.0f} Hz" if plays > 1 else "played once: nothing after it",
        ),
        Check(
            "other menus: silent",
            not noisy,
            ", ".join(noisy) or f"{len(others)} clip(s) without sound",
        ),
    ]


def check_pes(stream_dir: Path) -> list[Check]:
    """No "unbounded" PES packet (length 0) outside video: ffmpeg wrote some for PGS segments
    of more than 64 KiB, and a player lost its subtitles there (QUALIFICATION, C9).
    """
    clips = sorted(stream_dir.glob("*.m2ts"))
    found = [(clip.name, item) for clip in clips for item in unbounded_pes(clip)]
    detail = ", ".join(
        f"{name}: PID 0x{item.pid:04X}, packet no. {item.packet}, {item.size} bytes"
        for name, item in found[:3]
    )
    return [
        Check(
            "bounded PES packets outside video (sound, subtitles, menus)",
            not found,
            detail or f"{len(clips)} clips read back, no unbounded packet",
        )
    ]


#: PG tracks of the movie: the French and English ones drawn by BDStyler, the German one (0x1202)
#: a PGS track of the video, extracted then written again (``bdmv/pgs.py`` for the three); a disc
#: made with ``--bitmap-subtitles`` has two more, converted pictures (``bdmv/pgs_bitmap.py``).
MOVIE_PG = {0x1200: "FR", 0x1201: "EN", 0x1202: "DE"}
PLANE_CLEARING_MS = 64.8  # clearing a 1920 × 1080 plane at 256 Mb/s (PG decoder model)


def check_pg_timing(
    film: Path, size: tuple[int, int] = (1920, 1080), tracks: dict[int, str] = MOVIE_PG
) -> list[Check]:
    """The PG tracks of the movie carry, in the finished clip, the timestamps of the decoder
    model: each composition (PCS) is decoded before it is displayed (DTS), a screen at least the
    plane clearing time ahead, and the decoding times never go backwards. Disc no. 2 had no DTS;
    its FR subtitles no. 4 and following only appeared as a flash (QUALIFICATION, C9). The
    German track, a PGS track of the video, is held to it too: up to 1.1.0 it was copied as it
    was, a whole display set per PES packet and without DTS, and a Panasonic DP-UB150 did not
    show it (C11). Hence the last condition: a PES packet per segment, so as many packets that
    open on an end segment as on a composition.
    """
    checks = []
    clearing = PLANE_CLEARING_MS * (size[0] * size[1] / (1920 * 1080))  # a smaller plane: less
    for pid, label in tracks.items():
        stamps = pes_stamps(film, pid)
        decoded = [s.dts if s.dts is not None else s.pts for s in stamps]
        ordered = None not in decoded and all(
            b > a for a, b in itertools.pairwise(d for d in decoded if d is not None)
        )
        compositions = [s for s in stamps if s.first == 0x16][1:]  # the opening, at 0 s: PTS only
        leads = [
            (s.pts - s.dts) / 90 for s in compositions if s.pts is not None and s.dts is not None
        ]
        timed = bool(leads) and len(leads) == len(compositions) and min(leads) > 0
        ends = sum(s.first == 0x80 for s in stamps)
        split = ends == len(compositions) + 1
        checks.append(
            Check(
                f"movie: {label} subtitles timestamped per the decoder model (DTS)",
                ordered and timed and split and max(leads) >= clearing,
                f"{len(leads)}/{len(compositions)} compositions with DTS, decoded "
                f"{min(leads, default=0):.1f} to {max(leads, default=0):.1f} ms before display"
                + ("" if ordered else "; DTS going backwards")
                + ("" if split else f"; {ends} end segments in a packet of their own"),
            )
        )
    return checks


def _seconds(text: str) -> int:
    hours, minutes, seconds = (int(part) for part in text.split(":"))
    return hours * 3600 + minutes * 60 + seconds


#: The shortest PlayList that libbluray lists as a title when ffmpeg's ``bluray:`` asks it (s).
_LISTED_FROM_S = 180


def listed_menu_clips(plan: DiscPlan) -> dict[str, float]:
    """The menus that libbluray lists as titles of their own, by clip, with the length of their
    clip: those of at least :data:`_LISTED_FROM_S`, as is a menu with a music or a video behind it
    (:func:`~bdstyler.bdmv.bdmvkit_writer.clip_seconds`). The clips of the menus follow those of
    the titles, in order.
    """
    listed = {}
    for number, menu in enumerate(plan.menus, len(plan.titles) + 1):
        video_s = None if menu.video is None else menu.video_s or bdmvkit_writer.VIDEO_AT_MOST_S
        seconds = bdmvkit_writer.clip_seconds(
            music=menu.music is not None,
            music_s=menu.music_s,
            chosen_s=menu.length_s,
            video_s=video_s,
        )
        if seconds is not None and seconds >= _LISTED_FROM_S:
            listed[f"{number:05d}"] = seconds
    return listed


def check_libbluray(
    target: Path,
    spec: q.QualificationSpec,
    disc: Path,
    *,
    more: Mapping[str, float] | None = None,
    subtitles: int = 3,
) -> list[Check]:
    """libbluray (via ``ffprobe bluray:``): titles listed with their duration, movie tracks
    (``more``: the length of what it lists after the movie and the bonus, by clip — the other
    titles, and the menus of :func:`listed_menu_clips`; ``subtitles``: how many PG tracks the
    movie has).

    libbluray lists as a title of its own a copy of a PlayList that lists its sound or subtitle
    tracks in another order (``bdmv/stream_memory.py``): the titles are told apart by their clip,
    which the PlayLists of the disc folder ``disc`` name.
    """
    ffprobe = tool("ffprobe")
    listing = subprocess.run(
        [ffprobe, "-v", "info", f"bluray:{target}"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
    )  # fmt: skip
    playlists = re.findall(r"playlist (\d{5})\.mpls \((\d+:\d{2}:\d{2})\)", listing.stderr)
    clips = {
        path.stem: bdparse.parse_mpls(path.read_bytes())["items"][0]["clip"]
        for path in (disc / "BDMV" / "PLAYLIST").glob("*.mpls")
    }
    wanted = {"00001": spec.film_seconds, "00002": spec.bonus_seconds, **(more or {})}
    listed = {clips.get(name, name) for name, _ in playlists} == set(wanted) and all(
        abs(_seconds(duration) - wanted.get(clips.get(name, name), 0)) <= 2
        for name, duration in playlists
    )
    checks = [
        Check(
            f"libbluray ({target.name}): all the titles, at their duration",
            listed,
            ", ".join(f"{name}.mpls {duration}" for name, duration in playlists) or "none",
        )
    ]
    done = subprocess.run(
        [
            ffprobe, "-v", "error", "-playlist", "1", "-show_entries", "stream=id,codec_name",
            "-of", "json", f"bluray:{target}",
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
    )  # fmt: skip
    found = json.loads(done.stdout or "{}").get("streams", []) if done.returncode == 0 else []
    # the "phantom" 0x1FFF stream that ffprobe sometimes adds does not exist on the disc
    codecs = [s.get("codec_name") for s in found if s.get("id") != "0x1fff"]
    checks.append(
        Check(
            f"libbluray ({target.name}): tracks of the movie",
            codecs.count("ac3") == 2 and codecs.count("hdmv_pgs_subtitle") == subtitles,
            ", ".join(map(str, codecs)) or "none",
        )
    )
    return checks


#: Language codes that the playlists of the test disc must declare, in order
#: (stream table: audio, then subtitles).
LANGUAGES = {
    "00001.mpls": ["fre", "eng", "fre", "eng", "ger"],
    "00002.mpls": ["fre", "fre", "eng"],
}


def check_languages(disc: Path, languages: dict[str, list[str]] = LANGUAGES) -> list[Check]:
    """Languages declared by each playlist (STN table): the ones the player shows."""
    checks = []
    for name, wanted in languages.items():
        data = (disc / "BDMV" / "PLAYLIST" / name).read_bytes()
        found = [code.decode() for code in re.findall(rb"fre|eng|ger", data)]
        checks.append(
            Check(f"{name}: languages of the tracks (audio, then subtitles)", found == wanted,
                  ", ".join(found) or "none")
        )  # fmt: skip
    return checks


def check_palettes(read: dict[str, Any]) -> Check:
    """The palette of the buttons of each menu, among the checks of the judge: it must end before
    entry 255, transparent by definition of the format. A set-top player drew no button of the
    menus whose palette defined it (docs/QUALIFICATION.md §5): the sheet says where each ends.
    """
    last = {
        name: max((palette["max_index"] or 0 for palette in stream["ig"]["palettes"]), default=0)
        for name, stream in read["streams"].items()
        if "ig" in stream
    }
    return Check(
        "menus: palette of the buttons, entry 255 left alone (independent judge)",
        bool(last) and all(entry < semantics.TRANSPARENT_ENTRY for entry in last.values()),
        ", ".join(f"{name}.m2ts: entries up to {entry}" for name, entry in last.items())
        or "no menu found",
    )


def check_judges(
    plan: DiscPlan, disc: Path, iso: Path | None, *, sounds: bool = False, popup: bool = False
) -> list[Check]:
    """The independent judges of ``bdstyler.diagnostics``, which share no code with the writer:
    the disc does what the plan asks (titles, chapters, menus, buttons, EP tables, BACKUP), the
    palette of its menus leaves alone the entry that the format keeps transparent, and the image
    has sound UDF structures. ``sounds`` (``--keep-audio``): one more check says what the judge
    found about the coding type of each sound track; ``popup`` (``--popup``): one more, what it
    found about the pop-up menu of the movie."""
    read = bdparse.read_disc(disc)
    judged = semantics.check_disc(expectations_from_plan(plan), read)
    failed = semantics.failures(judged)
    passed = f"{len(judged) - len(failed)} checks out of {len(judged)}"
    checks = [
        Check(
            "the disc does what the plan asks (independent judge)",
            not failed,
            "; ".join([passed, *failed[:3]]),
        ),
        check_palettes(read),
    ]
    if sounds:
        checks.append(audio_tool.check_judged(judged))
    if popup:
        checks.append(popup_tool.check_judged(judged, read))
    if iso is not None:
        report = udfcheck.check_image(iso)
        found = (
            f"UDF {udfcheck.revision_text(report.revision)}"
            if report.revision is not None
            else "no UDF revision"
        )
        if report.metadata_partition:
            found += ", metadata partition"
        checks.append(
            Check(
                "UDF structures of the image (independent judge)",
                report.ok,
                "; ".join([found, *report.problems[:3]]),
            )
        )
    return checks


# --------------------------------------------------------------------------- #
# Test sheet
# --------------------------------------------------------------------------- #
def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def grid(start: str = GRID_START, end: str = GRID_END) -> str:
    """The checklist of ``docs/QUALIFICATION.md`` between the markers ``start`` and ``end``."""
    text = GRID.read_text(encoding="utf-8")
    first, last = text.find(start), text.find(end)
    if first < 0 or last < 0:
        raise QualificationError(f"Markers {start} / {end} missing from {GRID.name}.")
    return text[first + len(start) : last].strip()


def write_sheet(
    out: Path,
    iso: Path | None,
    checks: list[Check],
    spec: q.QualificationSpec,
    *,
    draft: bool,
    elapsed: float,
    made: datetime,
    stamp: str,
    copy: CopyVariant | None = None,
    music: bool = False,
    video_menu: bool = False,
    interlaced: bool = False,
    fields: bool = False,
    cadence: cadence_tool.Cadence | None = None,
    video720: bool = False,
    keep_audio: bool = False,
    loudness: bool = False,
    subtitle_look: str | None = None,
    bitmap: bool = False,
    subtitle_formats: bool = False,
    popup: bool = False,
    image_buttons: bool = False,
    thumbnails: bool = False,
    chapter_menus: bool = False,
) -> Path:
    versions = {
        "BDStyler": __version__,
        "bdmvkit": importlib.metadata.version("bdmvkit"),
        "udfkit": importlib.metadata.version("udfkit"),
        "ffmpeg": run([tool("ffmpeg"), "-hide_banner", "-version"]).splitlines()[0],
        "System": f"{platform.system()} {platform.release()} ({platform.machine()})",
    }
    lines = [
        "# Test sheet — BDStyler qualification disc",
        "",
        f"Made on {made:%Y-%m-%d at %H:%M} in {q.clock(elapsed)}. Mark written at the bottom"
        f" right of the main menu: '{stamp}' (it tells this disc apart from another test disc).",
        "",
    ]
    if draft:
        lines += ["> ⚠ **Draft mode: video NOT compliant — do not burn.**", ""]
    if copy is not None:
        lines += copy_tool.banner(copy)
    if music:
        lines += [
            "> **Music in the main menu** (`--music`, experimental): three rising notes"
            f" ({', '.join(str(note) for note in q.MUSIC_NOTES)} Hz, {spec.music_note} s each)"
            f" then {spec.music_note} s of silence,"
            f" {bdmvkit_writer.music_plays(spec.music_seconds)} times in a row in the clip of the"
            " menu, which then starts again — checklist H at the end.",
            "",
        ]
    if video_menu:
        lines += video_menu_tool.banner(spec, music)
    if fields:
        lines += [
            "> **1080i title** (`--fields`, experimental, not tried on a player yet): the disc is"
            " at 25 frames per second, and a third title, coded with fields, keeps them and is"
            f' written as 1080i ("{q.INTERLACED_NAME}", the last button of the "Langues (essais)"'
            " menu) — checklist J at the end.",
            "",
        ]
    elif cadence is not None:
        lines += cadence_tool.banner(cadence)
    elif video720:
        lines += hd720_tool.banner()
    elif keep_audio:
        lines += audio_tool.banner()
    elif loudness:
        lines += loudness_tool.banner()
    elif subtitle_look is not None:
        lines += subtitles_tool.banner(subtitle_look)
    elif bitmap:
        lines += bitmap_tool.banner()
    elif subtitle_formats:
        lines += formats_tool.banner()
    elif image_buttons:
        lines += buttons_tool.banner()
    elif thumbnails:
        lines += thumbnails_tool.banner()
    elif chapter_menus:
        lines += chapters_tool.banner()
    elif interlaced:
        lines += [
            "> **Interlaced source** (`--interlaced`, experimental, not tried on a player yet): a"
            f' third title, coded with fields, that BDStyler deinterlaces ("{q.INTERLACED_NAME}",'
            ' the last button of the "Langues (essais)" menu) — checklist I at the end.',
            "",
        ]
    if popup:  # a 720p disc may have it too
        lines += popup_tool.banner()
    lines += ["| Item | Value |", "| --- | --- |"]
    lines += [f"| {name} | {value} |" for name, value in versions.items()]
    if iso is not None:
        lines += [
            f"| Image | `{iso.name}` — {iso.stat().st_size:,} bytes |",
            f"| SHA-256 | `{sha256(iso)}` |",
        ]
    lines += [
        "",
        "## Software checks (done before burning)",
        "",
        "| Check | Result | Detail |",
        "| --- | --- | --- |",
    ]
    lines += [f"| {c.name} | {'✓' if c.ok else '✗'} | {c.detail} |" for c in checks]
    lines += [
        "",
        "## Player, disc and burning",
        "",
        "| Item | To fill in |",
        "| --- | --- |",
        "| Player (brand, model) | |",
        "| Firmware version | |",
        "| Disc (BD-R / BD-RE, brand) | |",
        "| Burning software and speed | |",
        "| TV / amplifier (5.1 sound?) | |",
        "",
        grid(),
        "",
    ]
    if copy is not None:
        lines += [copy_tool.checklist(grid(copy_tool.START, copy_tool.END), copy), ""]
    if music:
        lines += [grid(MUSIC_START, MUSIC_END), ""]
    if video_menu:
        lines += [grid(video_menu_tool.START, video_menu_tool.END), ""]
    if fields:
        lines += [grid(FIELDS_START, FIELDS_END), ""]
    elif interlaced:
        lines += [grid(INTERLACED_START, INTERLACED_END), ""]
    elif cadence is not None:
        lines += [grid(cadence_tool.CADENCE_START, cadence_tool.CADENCE_END), ""]
    elif video720:
        lines += [grid(hd720_tool.START, hd720_tool.END), ""]
    elif keep_audio:
        lines += [grid(audio_tool.START, audio_tool.END), ""]
    elif loudness:
        lines += [grid(loudness_tool.START, loudness_tool.END), ""]
    elif subtitle_look is not None:
        lines += [grid(subtitles_tool.START, subtitles_tool.END), ""]
    elif bitmap:
        lines += [grid(bitmap_tool.START, bitmap_tool.END), ""]
    elif subtitle_formats:
        lines += [grid(formats_tool.START, formats_tool.END), ""]
    elif image_buttons:
        lines += [grid(buttons_tool.START, buttons_tool.END), ""]
    elif thumbnails:
        lines += [grid(thumbnails_tool.START, thumbnails_tool.END), ""]
    elif chapter_menus:
        lines += [grid(chapters_tool.START, chapters_tool.END), ""]
    if popup:
        lines += [grid(popup_tool.START, popup_tool.END), ""]
    sheet = out / "fiche-de-test.md"
    sheet.write_text("\n".join(lines), encoding="utf-8")
    return sheet


# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=ROOT / "out" / "qualification")
    parser.add_argument("--quick", action="store_true", help="short titles (to check the tool)")
    parser.add_argument("--draft", action="store_true", help="fast encoding, NOT compliant")
    parser.add_argument("--no-iso", action="store_true", help="disc folder only")
    copy_tool.add_arguments(parser)
    parser.add_argument(
        "--music", action="store_true", help="music in the main menu (experimental)"
    )
    parser.add_argument(
        "--interlaced",
        action="store_true",
        help="a third title, an interlaced source that is deinterlaced (not tried on a player)",
    )
    parser.add_argument(
        "--fields",
        action="store_true",
        help="a third title, an interlaced source whose fields are kept (1080i, 25 fps disc;"
        " experimental, not tried on a player); not with --copy, --music or --interlaced",
    )
    cadence_tool.add_arguments(parser)
    hd720_tool.add_arguments(parser)
    audio_tool.add_arguments(parser)
    loudness_tool.add_arguments(parser)
    subtitles_tool.add_arguments(parser)
    bitmap_tool.add_arguments(parser)
    formats_tool.add_arguments(parser)
    popup_tool.add_arguments(parser)
    buttons_tool.add_arguments(parser)
    thumbnails_tool.add_arguments(parser)
    chapters_tool.add_arguments(parser)
    video_menu_tool.add_arguments(parser)
    args = parser.parse_args(argv)
    copy = copy_tool.selected(args)
    cadence = cadence_tool.selected(args)
    video720 = hd720_tool.selected(args)
    keep_audio = audio_tool.selected(args)
    loudness = loudness_tool.selected(args)
    subtitle_look = subtitles_tool.selected(args)
    bitmap = bitmap_tool.selected(args)
    subtitle_formats = formats_tool.selected(args)
    popup = popup_tool.selected(args)
    image_buttons = buttons_tool.selected(args)
    thumbnails = thumbnails_tool.selected(args)
    chapter_menus = chapters_tool.selected(args)
    video_menu = video_menu_tool.selected(args)
    why = (
        copy_tool.refusal(args)
        or cadence_tool.refusal(args)
        or hd720_tool.refusal(args)
        or audio_tool.refusal(args)
        or loudness_tool.refusal(args)
        or subtitles_tool.refusal(args)
        or bitmap_tool.refusal(args)
        or formats_tool.refusal(args)
        or popup_tool.refusal(args)
        or buttons_tool.refusal(args)
        or thumbnails_tool.refusal(args)
        or chapters_tool.refusal(args)
        or video_menu_tool.refusal(args)
    )
    if why is not None:
        print(f"ERROR: {why}", file=sys.stderr)
        return 2
    for name in ("copy", "music", "interlaced"):
        if args.fields and getattr(args, name):
            print(
                f"ERROR: --fields does not go with --{name}: the disc is at 25 frames per"
                " second and this one must be tried alone.",
                file=sys.stderr,
            )
            return 2
    spec = q.QUICK if args.quick else q.FULL
    if spec is q.QUICK:  # a clip of 5 minutes is long to encode: three plays of the music
        bdmvkit_writer.MUSIC_AT_LEAST_S = 3 * spec.music_seconds
    out: Path = args.out.resolve()
    started, made = time.monotonic(), datetime.now()
    stamp = f"fabriqué le {made:%d/%m/%Y à %H:%M}"
    try:
        if out.exists() and any(out.iterdir()):
            raise QualificationError(f"'{out}' is not empty: choose another folder.")
        font = check_prerequisites(("interlace",) if cadence is not None else ())
        if keep_audio:
            audio_tool.require_encoders()
        if loudness:
            loudness_tool.require_filters()
        if bitmap:
            bitmap_tool.require_encoders()
        _app = QGuiApplication.instance() or QGuiApplication([])  # kept alive until the end
        if not QFontDatabase.families():
            QFontDatabase.addApplicationFont(str(font))
        print("1/4 Test media", flush=True)
        sources = make_media(
            out / "medias",
            font,
            spec,
            copy=copy,
            music=args.music,
            interlaced=args.interlaced or args.fields,
            fields=args.fields,
            cadence=cadence,
            video720=video720,
            keep_audio=keep_audio,
            loudness=loudness,
            bitmap=bitmap,
            formats=subtitle_formats,
            image_buttons=image_buttons,
            thumbnails=thumbnails,
        )

        print("2/4 Project and compilation", flush=True)
        film_info = media_import.analyze(sources.film).info
        bonus_info = media_import.analyze(sources.bonus).info
        interlaced_info = (
            media_import.analyze(sources.interlaced).info if sources.interlaced else None
        )
        cadence_info = media_import.analyze(sources.cadence).info if sources.cadence else None
        if (
            film_info is None
            or bonus_info is None
            or ((args.interlaced or args.fields) and not interlaced_info)
            or (cadence is not None and not cadence_info)
        ):
            raise QualificationError("The analysis of the test media failed.")
        project = q.build_project(
            sources,
            film_info=film_info,
            bonus_info=bonus_info,
            spec=spec,
            stamp=stamp,
            copy_variant=copy.key if copy is not None else None,
            music=media_import.menu_music(sources.music) if sources.music is not None else None,
            interlaced_info=interlaced_info,
            native_fields=args.fields,
            cadence_rate=cadence.rate if cadence is not None else None,
            cadence_info=cadence_info,
            video_format=VideoFormat(args.video_format),
            keep_audio=keep_audio,
            loudness=loudness,
            subtitle_look=subtitle_look,
            bitmap_subtitles=bitmap,
            subtitle_formats=subtitle_formats,
            popup=popup,
            image_buttons=image_buttons,
        )
        if thumbnails:
            thumbnails_tool.configure(project)
        if chapter_menus:
            chapters_tool.configure(project)
        if video_menu:
            source = video_menu_tool.make_source(out / "medias", font, spec)
            video_menu_tool.configure(project, source)
        save_project(project, out / "essai.bdstyler")
        disc = out / q.VOLUME_LABEL
        iso = None if args.no_iso else out / f"{q.VOLUME_LABEL}.iso"
        render_assets, batch = thumbnails_tool.burned(project, render_menu_assets, thumbnails)
        job = prepare(
            project,
            CompileSettings(disc, iso, draft=args.draft),
            render_assets=render_assets,
            writer=default_writer(),
            iso_backend=default_iso_backend(),
            render_subtitles=render_screen,
        )
        for warning in job.warnings:
            print(f"  ⚠ {warning}")
        steps: list[str] = []  # the steps announced by the compilation, in order

        def progress(message: str, fraction: float) -> None:
            if not steps or message != steps[-1]:
                steps.append(message)
                print(f"  {fraction:6.1%}  {message}", flush=True)

        report = execute(job, progress=progress)
        if report.outcome is not Outcome.SUCCEEDED:
            raise QualificationError(report.message)
        print(f"  {report.message}", flush=True)
        for warning in report.warnings:
            if warning not in job.warnings:  # the writing's own (chapters of a copy…)
                print(f"  ⚠ {warning}")

        print("3/4 Software checks", flush=True)
        stream_dir = disc / "BDMV" / "STREAM"
        film_clip, bonus_clip = stream_dir / "00001.m2ts", stream_dir / "00002.m2ts"
        frame = (copy.video_format if copy else VideoFormat(args.video_format)).size
        more_pg, more_shown, more_languages = (  # the PG tracks that a variant adds to the movie
            (bitmap_tool.PG_NAMES, bitmap_tool.SHOWN, bitmap_tool.FILM_LANGUAGES)
            if bitmap
            else (formats_tool.PG_NAMES, formats_tool.SHOWN, formats_tool.FILM_LANGUAGES)
            if subtitle_formats
            else ({}, [], LANGUAGES["00001.mpls"])
        )
        pg = 3 + len(more_pg)  # the PG tracks of the movie
        checks = check_clip(film_clip, audio={"0x1100": 2, "0x1101": 6}, subtitles=pg, size=frame)
        checks += check_clip(
            bonus_clip, audio={"0x1100": 2}, subtitles=2, size=copy.size if copy else frame
        )
        if sources.interlaced is not None:
            interlaced_clip = stream_dir / "00003.m2ts"
            checks += check_clip(interlaced_clip, audio={"0x1100": 2}, subtitles=0)
            if args.fields:
                checks += check_fields(sources.interlaced, interlaced_clip)
            else:
                checks += check_interlaced(sources.interlaced, interlaced_clip)
        if cadence is not None and sources.cadence is not None:
            for clip in (cadence_tool.DROPPED_CLIP, cadence_tool.FIELDS_CLIP):
                checks += check_clip(stream_dir / clip, audio={"0x1100": 2}, subtitles=0)
            checks += cadence_tool.checks(cadence, sources.cadence, stream_dir, disc)
        if video720:
            checks += hd720_tool.checks(disc)
        if keep_audio:
            checks += audio_tool.checks(film_clip)
        if loudness:
            checks += loudness_tool.checks(job.plan, stream_dir, sources)
        if subtitle_look is not None:
            checks += subtitles_tool.checks(job.plan, film_clip, subtitle_look)
        if bitmap:
            checks += bitmap_tool.checks(job.plan, film_clip, sources.film.parent)
        if subtitle_formats:
            checks += formats_tool.checks(job.plan, film_clip)
        if popup:
            checks.append(popup_tool.check_announced(job.plan))
        if image_buttons:
            checks += buttons_tool.checks(job.plan, job.warnings, stream_dir)
        if thumbnails:
            checks += thumbnails_tool.checks(
                job.plan, job.warnings, stream_dir, sources, spec, batch, project
            )
        if chapter_menus:
            checks += chapters_tool.checks(job.plan, disc, spec)
        checks += check_pes(stream_dir)
        checks += check_pg_timing(film_clip, frame, {**MOVIE_PG, **more_pg})
        checks += check_subtitles(film_clip, bonus_clip, more_shown)
        if copy is not None:
            checks += copy_tool.checks(copy, job.plan, bonus_clip, sources.bonus, steps, disc)
        if args.music:
            checks += check_music(job.plan, stream_dir, spec)
        if video_menu:
            checks += video_menu_tool.checks(job.plan, stream_dir, project, spec)
        film_languages = audio_tool.FILM_LANGUAGES if keep_audio else more_languages
        checks += check_languages(disc, {**LANGUAGES, "00001.mpls": film_languages})
        image = report.iso.path if report.iso is not None else None
        checks += check_judges(job.plan, disc, image, sounds=keep_audio, popup=popup)
        if spec is q.FULL:
            more = {"00003": spec.interlaced_seconds} if sources.interlaced else {}
            if cadence is not None:
                more = cadence_tool.durations(spec)
            listed = {**more, **listed_menu_clips(job.plan)}
            checks += check_libbluray(disc, spec, disc, more=listed, subtitles=pg)
            if iso is not None:
                checks += check_libbluray(iso, spec, disc, more=listed, subtitles=pg)
            if keep_audio:
                checks.append(audio_tool.check_libbluray(disc))
        if report.iso is not None:
            checks.append(
                Check(
                    "ISO image read back and verified (udfkit)",
                    report.iso.verified,
                    f"SHA-256 fingerprint of the manifest: {report.iso.sha256[:16]}…",
                )
            )
        for check in checks:
            print(f"  {'✓' if check.ok else '✗'} {check.name} — {check.detail}", flush=True)

        print("4/4 Test sheet", flush=True)
        sheet = write_sheet(
            out,
            iso,
            checks,
            spec,
            draft=args.draft,
            elapsed=time.monotonic() - started,
            made=made,
            stamp=stamp,
            copy=copy,
            music=args.music,
            video_menu=video_menu,
            interlaced=args.interlaced,
            fields=args.fields,
            cadence=cadence,
            video720=video720,
            keep_audio=keep_audio,
            loudness=loudness,
            subtitle_look=subtitle_look,
            bitmap=bitmap,
            subtitle_formats=subtitle_formats,
            popup=popup,
            image_buttons=image_buttons,
            thumbnails=thumbnails,
            chapter_menus=chapter_menus,
        )
    except QualificationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    failed = [check for check in checks if not check.ok]
    print(f"\nSheet: {sheet}\nDisc: {disc}" + (f"\nImage: {iso}" if iso else ""))
    print("RESULT: " + ("all passed" if not failed else f"{len(failed)} check(s) failed"))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
