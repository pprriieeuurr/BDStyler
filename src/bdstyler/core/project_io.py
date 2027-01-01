"""Reading / writing of the ``.bdstyler`` project files (UTF-8 JSON).

File format::

    {
      "format": "bdstyler-project",
      "schema_version": 16,
      "app_version": "2.11.0",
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

Schema 7 adds the graphic effects of the menu elements: the outline and the shadow of a text
(``outline_…``, ``shadow…``), the opacity of an image (``opacity``), the gradient and the shadow
of a shape (``gradient…``, ``shadow…``), whose ``rotation`` is now any angle, about the centre of
its box. A project of schema 6 or before has none of them and looks the same: its shapes turned a
quarter turn filled their box, so the migration gives each of them the box turned with it, and a
rectangle or an ellipse, which ignored its rotation, is no longer turned, were it by a half turn (a
gradient turns with its shape). Every version before 2.0.0rc1 refuses a schema 7 file, as it
would drop the effects when it saved it again.
Release 2.0.0b3 wrote the effects as schema 6, before release 1.5 took that number for the
subtitles: a shape of a schema 6 file that carries the effects (``gradient``, ``shadow``) was
written by it and is turned as schema 7 turns it already, so the migration leaves it as it is (the
look of the subtitles that such a file lacks is read with its defaults). Versions 1.5 and 1.6 read
a schema 6 file but know none of the effects: they open it without them and write it back without
them, so a file of 2.0.0b3 is to be opened by 2.0.0rc1 or later, which saves it as schema 7.

Schema 8 is the number of the release candidate 2.2.0rc1, which gave each title a pop-up menu
(``titles[].popup``). Releases 2.2.0 to 2.3.0 have none, and refuse a project of that candidate
that has one. This version reads a file of schema 8 as it reads one of schema 7, and keeps its
pop-up menus. 2.1.3 and the releases before it refuse a schema 8 file, as they would drop the
menu when they saved it again.

Schema 9 adds the pictures of the buttons: the picture that the three states of a button share
(``menus[].elements[].style.image_path``, a path, or ``null`` for none) with the way it fills the
button (``style.image_fit``: ``"cover"``, ``"contain"`` or ``"stretch"``, ``"cover"`` without it),
and the picture of each state (``style.normal.image_path``, ``style.selected.image_path`` and
``style.activated.image_path``, which win for their state). A project of schema 7 or before has
none of them, so its buttons are the boxes that they were, and the migration changes nothing. Every
version before 2.2.0 refuses a schema 9 file, the release candidate 2.2.0rc1 included, as it
would drop the pictures when it saved it again. A path is made relative to the project folder,
found again and relinked like the others. A value that is not a path, or not in the list of
``image_fit``, is refused with its place.
Schema 9 also holds the mark of the pages that the chapter menu of a title is made of
(``menus[].chapter_pages``: ``null`` for an ordinary menu, otherwise an object with the ``title_id``
of the title, the ``columns`` of the grid, from 1 to 5, and its ``rows``, from 1 to 4). A file
without it has only ordinary menus; a version that does not know it ignores it and keeps such a page
as an ordinary menu. A number out of its limits, a value that is not a number or not an object, is
refused with its place.
It is the one bump of release 2.2.0: the other fields that release adds have a default too and
reuse it.

Schema 10 adds the shape of the buttons (``menus[].elements[].style.shape``, one of the shapes of
the decorations, such as ``"ellipse"`` or ``"star"``, ``"rectangle"`` without it), the same in the
three states. A project of schema 9 or before has none, so its buttons are the rectangles that they
were, and the migration changes nothing. Every version that reads no further than schema 9, release
2.2.1 included, refuses a schema 10 file, as it would drop the shapes when it saved it again. A
value that is not in the list is refused with its place.

Schema 11 brings the pop-up menu of a title (``titles[].popup``, EXPERIMENTAL) to a release: a menu
like those of ``menus``, whose background and music are not used, or ``null`` for none. A project
of schema 9 or 10 has no such key, and gets none: the migration changes nothing. Every version
before 2.4.0 refuses a schema 11 file, 2.2.0rc1, 2.2.x and 2.3.0 included, as it would drop the
pop-up menus when it saved it again.

Schema 12 adds two values of the disc type, ``disc.disc_type`` ``"dvd5"`` and ``"dvd9"`` (an
AVCHD disc on a DVD, EXPERIMENTAL). A project of schema 11 or before has neither, and the
migration changes nothing. Every earlier version refuses a schema 12 file, as it does not know
these discs.

Schema 13 adds the texts that show the name of a title (``menus[].elements[].name_title_id``, on
a text and on a button, the identifier of the title, or ``null``): renamed, the title renames them.
A project of schema 12 or before has none, so the migration changes nothing. Every version that
reads no further than schema 12, release 2.6.0 included, refuses a schema 13 file, as it would
drop the links when it saved it again.

Schema 14 adds the length of the clip of a menu that moves (``menus[].clip_duration_ms``, ``null``
for an automatic one), the fades of its music (``menus[].music.fade_in_ms`` and ``fade_out_ms``, 0
for none), the length of its video background (``menus[].background.video_duration_ms``, from
its analysis) and the box of a button label apart from its video picture
(``menus[].elements[].label_rect``, relative to the button, ``null`` when the label is in the
button's box). A project of schema 13 or before has none, so the migration changes nothing.
Every version that reads no further than schema 13, release 2.7.0 included, refuses a schema 14
file, as it would drop these when it saved it again.

The analysis of a video whose picture comes after the start of the file also says where it ends
(``titles[].media.video.end_ms``), without a new schema: the analysis alone makes it, a version
that does not know it ignores it and drops it when it saves, and a new analysis brings it back.

Schema 15 adds what release 2.11.0 brings: a button that plays several titles one after the
other (the action ``"play_titles"`` with its ``title_ids``), a button that resumes the film left
for the menu (``"resume"``), sound and subtitles chosen by their language (``language`` of an
action) and the slideshow of photos of a title (``titles[].slideshow``). A project of schema 14
or before has none of them, so the migration changes nothing. Every version that reads no
further than schema 14, release 2.10.6 included, refuses a schema 15 file, as it would drop these
when it saved it again.

A slideshow (experimental) is ``null`` for a title that plays a video, else its photos
(``slides``: ``path``, ``duration_ms``, ``name``), its ``transition`` (``"cut"`` or ``"fade"``)
and ``transition_ms``, its ``fit`` and its ``music`` (a path or ``null``). The chapters of such a
title follow its photos: they are written again on opening if they do not
(:func:`bdstyler.core.slideshow.sync_chapters`).

Schema 16 adds the outline and the shadow of the label of a button, the same in its three states
(``menus[].elements[].style``: ``text_outline_color``, ``text_outline_width``, ``text_shadow``,
``text_shadow_color``, ``text_shadow_dx``, ``text_shadow_dy`` and ``text_shadow_blur``), and what
the disc does once a menu has been shown for its length (``menus[].end_action``, an action, with
``clip_duration_ms`` then holding that length for a still menu too). A project of schema 15 or
before has none of them, so the migration changes nothing. Every version that reads no further
than schema 15, release 2.11.0 included, refuses a schema 16 file, as it would drop these when it
saved it again.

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
from ..models.geometry import Rect
from ..models.project import Project
from ..models.serialization import SerializationError, from_jsonable, to_jsonable
from .locations import from_stored, map_paths, to_stored
from .slideshow import sync_chapters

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


def _quarter_turns(payload: dict[str, Any]) -> dict[str, Any]:
    """6 → 7: a shape is turned about the centre of its box, while a quarter turn of schema 6 (and
    of those before it) made it fill the box. Each shape keeps its picture: see
    :func:`turned_as_in_schema_7`. A shape that carries the effects is left as it is: 2.0.0b3 wrote
    them as schema 6, and turned its shapes about their centre already.
    """
    menus = payload.get("menus")
    if not isinstance(menus, list):  # absent: nothing to turn; invalid: reported later
        return payload
    return {**payload, "menus": [_with_shapes_turned_as_before(menu) for menu in menus]}


#: What a shape carries in a schema 6 file only if 2.0.0b3 wrote it (a version writes every field):
#: the effects. That version gave them schema 6, before release 1.5 took the number for the
#: subtitles, and its shapes turn about their centre as those of schema 7 do.
_EFFECTS_OF_A_SHAPE = ("gradient", "shadow")


def _written_with_the_effects(element: Any) -> bool:
    return isinstance(element, dict) and any(key in element for key in _EFFECTS_OF_A_SHAPE)


def _with_shapes_turned_as_before(menu: Any) -> Any:
    elements = menu.get("elements") if isinstance(menu, dict) else None
    if not isinstance(elements, list):
        return menu
    return {
        **menu,
        "elements": [
            element if _written_with_the_effects(element) else turned_as_in_schema_7(element)
            for element in elements
        ],
    }


def turned_as_in_schema_7(element: Any) -> Any:
    """The JSON of a menu element written before schema 7, as schema 7 writes what it showed:
    schema 6 and those before it only turned shapes by quarter turns, and not about the centre of
    their box.

    A rectangle or an ellipse ignored its rotation: it has none any more, were it a half turn,
    which shows on no picture of schema 6 but would turn a gradient given later. Any other shape
    turned by 90° or 270° was made in the box turned with it, then laid in its own: it gets that
    turned box, at the whole pixels where schema 7 draws it, and the picture is the same to the
    last bit. What is not such a shape, or is too damaged to tell, is returned as it is, and
    ``element`` is never changed.

    The migration of a project goes through it, and so does whatever else an earlier version
    wrote elements in (the clipboard).
    """
    if not isinstance(element, dict) or element.get("kind") != "shape":
        return element
    rotation = element.get("rotation")  # 90.0 is a quarter turn as well
    if element.get("shape", "rectangle") in ("rectangle", "ellipse"):
        return {**element, "rotation": 0} if rotation in (90, 180, 270) else element
    if rotation not in (90, 270):
        return element
    rect = element.get("rect")
    if not isinstance(rect, dict):
        return element
    box = _turned_box(rect)
    return element if box is None else {**element, "rect": {**rect, **box}}


def _turned_box(rect: dict[str, Any]) -> dict[str, int] | None:
    """The box of a schema 7 shape that covers, turned a quarter turn, what ``rect`` covered;
    ``None`` unless ``rect`` and that box are rectangles a project may hold.
    """
    sides: list[Any] = [rect.get(name) for name in ("x", "y", "width", "height")]
    if not all(_whole(side) for side in sides):
        return None
    x, y, width, height = (int(side) for side in sides)
    box = {
        "x": x - (height - width) // 2,
        "y": y - (width - height) // 2,
        "width": height,
        "height": width,
    }
    try:
        Rect(x, y, width, height)
        Rect(**box)
    except ValueError:
        # No rectangle, which is reported later, or one whose turned box goes beyond the limits:
        # the shape is far out of sight, and stays so where it is.
        return None
    return box


def _whole(value: Any) -> bool:
    """A whole number of JSON, as the model reads one: 12 or 12.0, but not ``true``."""
    if isinstance(value, bool):
        return False
    return isinstance(value, int) or (isinstance(value, float) and value.is_integer())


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
    # 6 → 7: no effect, read with their defaults; the quarter turns of the shapes are rewritten.
    6: _quarter_turns,
    # 7 → 8: the pop-up menu of a title (release candidate 2.2.0rc1); schema 7 has none.
    7: _unchanged,
    # 8 → 9: no picture on the buttons, read with their defaults; the pop-up menus stay.
    8: _unchanged,
    # 9 → 10: no shape on the buttons; the field is read with its default.
    9: _unchanged,
    # 10 → 11: releases 2.2.0 to 2.3.0 have no pop-up menu; the field is read with its default.
    10: _unchanged,
    # 11 → 12: the disc types of DVD (AVCHD); a schema 11 file has a Blu-ray one.
    11: _unchanged,
    # 12 → 13: no text shows the name of a title; the field is read with its default.
    12: _unchanged,
    # 13 → 14: no length of a menu clip, no fade, no video length, no label box: the fields
    # are read with their defaults.
    13: _unchanged,
    # 14 → 15: no button that plays several titles or resumes a film, no language of a track and
    # no slideshow: the fields are read with their defaults.
    14: _unchanged,
    # 15 → 16: no outline nor shadow on the labels of the buttons and no end of a menu; the
    # fields are read with their defaults.
    15: _unchanged,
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
    for title in project.titles:
        sync_chapters(title)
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
