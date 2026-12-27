"""Reading / writing of the ``.bdstyler`` project files (UTF-8 JSON).

File format::

    {
      "format": "bdstyler-project",
      "schema_version": 6,
      "app_version": "1.6.10",
      "saved_in": "C:/Users/…/My discs",
      "project": { ... }
    }

File paths (schema 2): relative to the project folder when they are stored in it, full
otherwise; ``saved_in`` is the folder where the project was saved. On opening, they are made
full again and found again if the project was moved along with its videos
(:mod:`bdstyler.core.locations`).

Writing is *atomic* (temporary file in the same folder, then ``os.replace``): a crash while
saving never destroys the previous version of the project.

Schema 3 adds the disc type and the video quality (``disc.disc_type``, ``disc.video_quality``);
a schema 2 project gets those it was made with: a BD-25 and the standard encoding.

Schema 4 adds the guides of a menu (``menus[].guides``) and the group of an element
(``elements[].group_id``); a schema 3 project has none. An earlier version of BDStyler refuses a
schema 4 file, as it would drop both when it saved it again.

Schema 5 adds the deinterlacing of a title (``titles[].deinterlace``: ``"auto"``, ``"off"``,
``"on"`` or ``"fields"``, the experimental native 1080i) and the order of the fields that the
analysis of a video keeps (``titles[].media.video.field_order``: ``"tff"`` or ``"bff"``, absent
when unknown); a schema 4 project has none of them and gets ``"auto"`` and no order, what a title
does without the fields. Versions 1.1 and 1.2 refuse a schema 5 file, as they would drop both when
they saved it again: a title set to ``"off"`` would be back to ``"auto"`` in the next version that
opens it.
It is the one bump of release 1.3: the other fields it adds have a default too and reuse it (the
average frame rate of a video, ``titles[].media.video.average_frame_rate``, absent when the
file does not say or was analyzed before; the frame rate of the disc is bounded to 0.001..1000000
a second; the video format of the disc, ``disc.video_format``, ``"1080"`` or ``"720"``, 1080
without it). The size of the menus of the disc, which version 1.1 kept as ``disc.menu_resolution``,
is that of its video format now: an older file's key is ignored when read and not written back.
The sound has four more, with a default that is what every disc had until then: the AC-3 bit
rate of the disc (``disc.ac3_bit_rate``, ``"auto"`` or ``"192"`` to ``"640"`` kb/s), whether the
disc brings every sound that it encodes to the same loudness (``disc.normalize_loudness``, ``true``
or ``false``: a boolean, ``false`` without it), what the disc does with the sound of each audio
track (``titles[].audio_tracks[].audio_mode``, ``"auto"``, or ``"keep"`` for the original sound,
experimental) and what the analysis reads of an audio stream
(``titles[].media.audio[].bit_depth`` and ``channel_layout``, absent in a file analyzed before). An
old file loads unchanged, and a value that is not in a list, or not a boolean, is refused with its
place.

Schema 6 adds the look of the subtitles that BDStyler draws from a text: the width of their outline
and their distance from the edge of the picture (``disc.subtitle_outline``: ``"thin"``,
``"normal"`` or ``"thick"``; ``disc.subtitle_margin``: ``"low"``, ``"normal"`` or ``"high"``) and
whether a black box is drawn behind the text (``disc.subtitle_box``, ``true`` or ``false``:
EXPERIMENTAL), and the family of their font (``disc.subtitle_font``, a text, empty for the usual
sans-serif of the machine: a computer draws with it and the Android application keeps it); a
schema 5 project has none of them and gets ``"normal"`` for the first two, ``false`` for the box
and no font, the subtitles that every disc had. Versions 1.4 and earlier refuse a schema 6
file, as they would drop what it holds when they saved it again: a disc set to thick letters would
be back to normal ones in the next version that opens it, and a colour chosen for one subtitle
track would be lost.
It is the one bump of release 1.5: the other fields that release adds have a default too and reuse
it, such as the colour and the size of one subtitle track, and whatever the bitmap subtitles, the
ASS and WebVTT files, the time offset and the forced flag need. A value that is not in a list, or
not a text where a text is expected, is refused with its place, as before.

A subtitle track of a schema 6 file may also carry a time offset (``titles[].subtitle_tracks[].
offset_ms``: a whole number of milliseconds, at most an hour either way, ``0`` without it, so that a
file saved before the offset existed is shown as it was). A value that is not such a number is
refused with its place. It may also carry the forced flag (``titles[].subtitle_tracks[].forced``,
true or false, ``false`` without it, EXPERIMENTAL): the pictures that BDStyler writes for the track
are flagged as forced subtitles; a value that is not a boolean is refused with its place. Last, it
may carry the choice to keep the styles of an ASS or SSA file or stream
(``titles[].subtitle_tracks[].keep_styles``, true or false, ``false`` without it, EXPERIMENTAL):
the track is drawn in the colors and at the places its file says; a value that is not a boolean is
refused with its place.

Format evolution: increment ``Project.SCHEMA_VERSION`` and register in ``_MIGRATIONS`` a
function that transforms the JSON from version N to N+1.
"""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from bdstyler.i18n import tr

from .. import __version__
from ..models.project import Project
from ..models.serialization import SerializationError, from_jsonable, to_jsonable
from .locations import from_stored, map_paths, to_stored

FORMAT_ID = "bdstyler-project"
FILE_EXTENSION = ".bdstyler"


class ProjectFormatError(Exception):
    """Unreadable or corrupted project file, or one produced by a more recent version."""


def _disc_choices(payload: dict[str, Any]) -> dict[str, Any]:
    """2 → 3: the disc type and the video quality, those of every schema 2 project: a BD-25 and
    the standard encoding (CRF 19). What a schema 2 file held under these names meant nothing.
    """
    disc = payload.get("disc")
    if not isinstance(disc, dict):  # absent: the defaults are the same; invalid: reported later
        return payload
    return {**payload, "disc": {**disc, "disc_type": "bd25", "video_quality": "standard"}}


def _unchanged(payload: dict[str, Any]) -> dict[str, Any]:
    """What a schema whose new fields all have a default needs: the project, as it is."""
    return payload


#: ``N -> function`` transforming the content of ``"project"`` from schema N to N+1.
_MIGRATIONS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {
    # 1 → 2: paths relative to the project allowed; the full paths of schema 1 remain valid.
    1: _unchanged,
    2: _disc_choices,
    # 3 → 4: no guides, no group; the fields are read with their defaults.
    3: _unchanged,
    # 4 → 5: no deinterlacing choice; the field is read with its default.
    4: _unchanged,
    # 5 → 6: no look of the subtitles; the fields are read with their defaults.
    5: _unchanged,
}


def project_to_dict(project: Project, location: Path | None = None) -> dict[str, Any]:
    """Complete JSON envelope of a project (without writing any file).

    ``location``: file where the project will be written; the paths stored in its folder are
    then recorded relative to it. Without ``location``, the paths are written as is.
    """
    data: dict[str, Any] = {
        "format": FORMAT_ID,
        "schema_version": Project.SCHEMA_VERSION,
        "app_version": __version__,
    }
    if location is not None:
        folder = Path(os.path.abspath(location)).parent
        data["saved_in"] = folder.as_posix()
        project = map_paths(project, lambda path: to_stored(path, folder))
    data["project"] = to_jsonable(project)
    return data


def project_from_dict(data: Any, location: Path | None = None) -> Project:
    """Rebuilds a project from its JSON envelope; raises :class:`ProjectFormatError`.

    ``location``: file the project comes from; its relative paths then start from its folder,
    and those that went missing are looked for where moving the project took them.
    """
    if not isinstance(data, dict) or data.get("format") != FORMAT_ID:
        raise ProjectFormatError(tr("Ce fichier n'est pas un projet BDStyler."))
    version = data.get("schema_version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise ProjectFormatError(tr("Version de schéma absente ou invalide."))
    if version > Project.SCHEMA_VERSION:
        raise ProjectFormatError(
            tr(
                "Ce projet a été créé par une version plus récente de BDStyler (schéma "
                "{version}, cette version comprend jusqu'au schéma {schema_version})."
            ).format(version=version, schema_version=Project.SCHEMA_VERSION)
        )
    payload = data.get("project")
    if not isinstance(payload, dict):
        raise ProjectFormatError(tr("Contenu du projet absent."))
    while version < Project.SCHEMA_VERSION:
        migrate = _MIGRATIONS.get(version)
        if migrate is None:
            raise ProjectFormatError(
                tr("Aucune migration disponible depuis le schéma {version}.").format(
                    version=version
                )
            )
        payload = migrate(payload)
        version += 1
    try:
        project: Project = from_jsonable(Project, payload)
    except SerializationError as exc:
        raise ProjectFormatError(tr("Projet invalide — {error}").format(error=exc)) from exc
    if location is not None:
        folder = Path(os.path.abspath(location)).parent
        saved_in = data.get("saved_in")
        origin = saved_in if isinstance(saved_in, str) and saved_in else None
        project = map_paths(project, lambda path: from_stored(path, folder, origin))
    return project


def save_project(project: Project, path: str | os.PathLike[str]) -> None:
    """Writes the project to ``path`` atomically (UTF-8, indented, readable in a diff)."""
    target = Path(path)
    text = json.dumps(project_to_dict(project, target), indent=2, ensure_ascii=False) + "\n"
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f"{target.name}.", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(tmp_name, target)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp_name)
        raise


def load_project(path: str | os.PathLike[str]) -> Project:
    """Reads a project file; ``OSError`` if unreadable, :class:`ProjectFormatError` if invalid.

    A byte order mark at the start is accepted: a text editor (the Notepad of Windows, for one)
    adds it when a project corrected by hand is saved, and the file is the same project.
    """
    raw = Path(path).read_bytes()
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, RecursionError) as exc:
        # ValueError: bytes that are not UTF-8, a text that is not JSON, or an integer of
        # thousands of digits, which Python refuses to read. RecursionError: brackets nested by
        # the thousand. No project holds either.
        raise ProjectFormatError(tr("Fichier JSON invalide : {error}").format(error=exc)) from exc
    return project_from_dict(data, Path(path))
