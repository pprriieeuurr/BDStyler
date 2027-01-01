"""A project edited on the device: what the editor of the application shows of it, and every
change that it makes.

The desktop editor (``bdstyler.gui``) changes the model through the undo commands of Qt; here the
same changes are made on the model alone, one method each (``op_…``), and undone by going back to
a copy made before. The file stays the one that the desktop application reads: each path read from
it is written back as it was (a video found elsewhere on the device keeps, in the file, its path
for the computer), and a new one is written as the desktop writes it, relative inside the folder
of the project.

While a project has unsaved changes, a recovery copy of it is kept in the storage of the
application, from which they come back if Android stops the application.
"""

from __future__ import annotations

import contextlib
import copy
import json
import math
import os
import uuid
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import replace
from datetime import datetime
from pathlib import Path, PurePath, PureWindowsPath
from typing import Any, ClassVar, TypeVar

from bdstyler.bdmv.audio_chain import describe
from bdstyler.bdmv.plan import (
    FORCEABLE_SOURCES,
    MAX_AUDIO_TRACKS,
    SubtitleSource,
    audio_decision,
    disc_language,
    subtitle_source_for,
    subtitle_styled,
    track_languages,
    without_forced_copy_box,
)
from bdstyler.core import arrange, chapter_files, media_import
from bdstyler.core.audio_choices import AUDIO_MODE_OPTIONS
from bdstyler.core.chapter_menus import ChapterMenuError
from bdstyler.core.chapters import (
    auto_chapters,
    edit_chapter,
    format_timecode,
    insert_chapter,
    next_chapter_time,
    parse_timecode,
    remove_chapters,
)
from bdstyler.core.clipboard import decode_elements, encode_elements, named_elements
from bdstyler.core.disc_choices import (
    AC3_BIT_RATE,
    DISC_TYPE,
    NORMALIZE_LOUDNESS,
    SUBTITLE_BOX,
    SUBTITLE_COLOR,
    SUBTITLE_MARGIN,
    SUBTITLE_OUTLINE,
    SUBTITLE_SIZE,
    VIDEO_FORMAT,
    VIDEO_QUALITY,
    DiscSetting,
    frame_rate_key,
    frame_rate_setting,
)
from bdstyler.core.disc_start import start_after_menu_removal, start_after_title_removal
from bdstyler.core.groups import group_of, groups_of, reordered
from bdstyler.core.label_placement import PLACEMENTS, PlacementMemory
from bdstyler.core.locations import from_stored, map_paths, project_paths, relink, to_stored
from bdstyler.core.menu_copies import coloring_with_copy, copy_menu, copy_name
from bdstyler.core.menu_scaling import apply_menu_changes, scaling_changes
from bdstyler.core.navigation import auto_navigation
from bdstyler.core.palette import (
    apply_changes,
    palette_of,
    replace_colors,
    replaced_coloring,
    use_variant,
)
from bdstyler.core.pipeline import (
    assess,
    default_iso_backend,
    default_writer,
    disc_usage,
    usage_lines,
)
from bdstyler.core.project_io import (
    ProjectFormatError,
    load_project,
    project_from_dict,
    project_to_dict,
    save_project,
)
from bdstyler.core.slideshow import chapters_locked_text, slideshow_chapters
from bdstyler.core.slots import (
    empty_slots,
    lists_without,
    moments_following,
    natural_order,
    new_slot,
    picture_following_actions,
    set_moments,
    thumbnail_moments,
    video_fields,
)
from bdstyler.core.standard_popup import popups_follow, standard_popup, standard_titles
from bdstyler.core.subtitle_choices import SUBTITLE_TRACK_COLORS, SUBTITLE_TRACK_SIZES
from bdstyler.core.templates import (
    Template,
    build_template,
    get_template,
    infer_coloring,
    templates,
)
from bdstyler.core.title_names import name_following_actions, rename_title, showing_names
from bdstyler.core.tracks import (
    moved,
    moved_at,
    numbering,
    relabeled_at,
    subtitle_file_track,
    toggled_at,
    with_audio_mode,
    with_default_at,
    with_enabled,
    with_forced_at,
    with_keep_styles_at,
    with_language,
    with_look_at,
    with_offset_at,
    without_at,
)
from bdstyler.core.user_templates import (
    KEY_PREFIX,
    TemplateStore,
    UserTemplate,
    suggested_file_name,
)
from bdstyler.core.video_choices import DEINTERLACE_OPTIONS
from bdstyler.core.video_format import apply_video_format, picture_name, rates_of
from bdstyler.files import remove_tree
from bdstyler.i18n import tr
from bdstyler.models import (
    END_ACTION_KINDS,
    Ac3BitRate,
    Action,
    ActionKind,
    AudioMode,
    BackgroundKind,
    Button,
    ButtonState,
    Chapter,
    Coloring,
    Deinterlace,
    Direction,
    DiscType,
    ElementKind,
    EncodingMode,
    FitMode,
    FontStyle,
    FrameRate,
    ImageElement,
    Menu,
    MenuElement,
    MenuResolution,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    SubtitleColor,
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
    SubtitleTrack,
    TextAlign,
    TextElement,
    Title,
    VideoFormat,
    VideoQuality,
    label_after_resize,
    normalize_color,
    to_jsonable,
    valid_subtitle_offset,
    validate_project,
)
from bdstyler.models.menu import CLIP_MS_MAX, CLIP_OFFERED_S, FADE_MS_MAX
from bdstyler.models.validation import popup_name
from bdstyler_android import button_pictures, chapter_menus, films_disc, user_templates
from bdstyler_android.rendering import installed_fonts
from bdstyler_android.simulation import Simulation

#: Steps that can be undone.
UNDO_LIMIT = 100
#: Shift of a copy that would be exactly over an element already there, as on the desktop.
STEP = 24
#: What a recovery copy says it is.
RECOVERY_FORMAT = "bdstyler-android-recovery"
#: The files found elsewhere that the application remembers, so as to find them again.
LINKS_LIMIT = 500
#: The size of a new shape of each kind, and the radius of the corners of those that have some:
#: those of the desktop editor (``gui.operations``).
_SHAPE_SIZES: Mapping[ShapeKind, tuple[int, int]] = {
    ShapeKind.RECTANGLE: (360, 220),
    ShapeKind.ELLIPSE: (360, 220),
    ShapeKind.TRIANGLE: (300, 260),
    ShapeKind.DIAMOND: (280, 280),
    ShapeKind.PENTAGON: (280, 266),
    ShapeKind.HEXAGON: (320, 280),
    ShapeKind.OCTAGON: (280, 280),
    ShapeKind.STAR: (300, 286),
    ShapeKind.HEART: (300, 270),
    ShapeKind.ARROW: (360, 200),
    ShapeKind.CHEVRON: (240, 240),
    ShapeKind.PARALLELOGRAM: (360, 200),
    ShapeKind.CROSS: (260, 260),
    ShapeKind.BANNER: (560, 130),
    ShapeKind.SPEECH_BUBBLE: (420, 280),
}
_SHAPE_RADII = {ShapeKind.RECTANGLE: 16, ShapeKind.SPEECH_BUBBLE: 40}
#: The track languages offered: ISO 639-2/B code, and the two letters that name them.
LANGUAGES = (
    ("und", ""), ("fre", "fr"), ("eng", "en"), ("ger", "de"), ("spa", "es"), ("ita", "it"),
    ("por", "pt"), ("dut", "nl"), ("swe", "sv"), ("nor", "no"), ("dan", "da"), ("fin", "fi"),
    ("pol", "pl"), ("cze", "cs"), ("hun", "hu"), ("rum", "ro"), ("gre", "el"), ("rus", "ru"),
    ("ukr", "uk"), ("tur", "tr"), ("ara", "ar"), ("heb", "he"), ("hin", "hi"), ("chi", "zh"),
    ("jpn", "ja"), ("kor", "ko"), ("vie", "vi"), ("tha", "th"),
)  # fmt: skip
#: The fields that can be set on each kind of element, as dotted paths.
_COMMON = {"name", "visible", "locked"}
_FONT = {"font.size", "font.bold", "font.italic"}
_SHADOW = {"shadow", "shadow_color", "shadow_dx", "shadow_dy", "shadow_blur"}
#: The outline and the shadow of the label of a button, the same in its three states: those of a
#: text, under ``style.text_``.
_LABEL_EFFECTS = tuple(
    f"text_{name}" for name in sorted({"outline_color", "outline_width"} | _SHADOW)
)
_ELEMENT_FIELDS: Mapping[type[MenuElement], set[str]] = {
    TextElement: _COMMON
    | _FONT
    | _SHADOW
    | {"text", "color", "align", "outline_color", "outline_width"},
    ImageElement: _COMMON | {"path", "fit", "opacity"},
    ShapeElement: _COMMON
    | _SHADOW
    | {"shape", "fill", "stroke_color", "stroke_width", "corner_radius", "rotation"}
    | {"gradient", "gradient_color", "gradient_angle"},
    Button: _COMMON
    | _FONT
    | {"label", "style.corner_radius", "thumbnail_title_id", "thumbnail_time"}
    | {f"style.{name}" for name in _LABEL_EFFECTS}
    | button_pictures.FIELDS
    | {
        f"style.{state.value}.{field}"
        for state in ButtonState
        for field in ("fill", "border_color", "border_width", "text_color")
    },
}
_MENU_FIELDS = {
    "name", "resolution", "default_button_id", "background.kind", "background.color",
    "background.fit", "background.image_path", "background.video_path",
    "clip_duration", "music.fade_in", "music.fade_out",
}  # fmt: skip


class EditError(ValueError):
    """A change that cannot be made (message for the user)."""


_Look = TypeVar("_Look", SubtitleColor, SubtitleSize)


def _look_value(kind: type[_Look], text: str) -> _Look | None:
    """The color or the size of a subtitle track that the application sends as text: the empty
    text is the disc's (``None``); a text that is not one of the values is an error.
    """
    if not text:
        return None
    try:
        return kind(text)
    except ValueError:
        raise EditError(f"unknown subtitle {kind.__name__}: {text}") from None


def _switch(value: str) -> bool:
    """A setting that is on or off, as the application sends it (``"on"`` or ``"off"``)."""
    try:
        return NORMALIZE_LOUDNESS.value(value)
    except ValueError:
        raise EditError(f"not on or off: {value!r}") from None


#: The settings of the disc that the Disc screen of the application sets, with how each is read.
#: ``op_set_disc`` also checks a frame rate against the rates of the format of the disc; the
#: video format takes the rate and the menus with it.
_DISC_FIELDS: Mapping[str, Callable[[str], Any]] = {
    "volume_label": str,
    "video_format": VideoFormat,
    "frame_rate": FrameRate.parse,
    "disc_type": DiscType,
    "video_quality": VideoQuality,
    "subtitle_size": SubtitleSize,
    "subtitle_color": SubtitleColor,
    "subtitle_outline": SubtitleOutline,
    "subtitle_margin": SubtitleMargin,
    "subtitle_box": _switch,
    "ac3_bit_rate": Ac3BitRate,
    "normalize_loudness": _switch,
}


class Editor:
    """A project being edited. ``file_name``: that of the file it comes from (``None``: a project
    never saved); ``uri``: where the application writes it back; ``folder``: the folder of that
    file, if the application knows it; ``stored``: how the file writes each of its paths.
    """

    #: What was copied last (``core.clipboard``), and how the project that it was copied from
    #: writes the files of what was copied. Kept by the class, so that a copy can be pasted into
    #: another project opened after it; it goes when Android stops the application.
    clipboard: ClassVar[tuple[bytes, Mapping[Path, Path]]] = (b"", {})

    def __init__(
        self,
        project: Project,
        *,
        file_name: str | None = None,
        uri: str = "",
        folder: Path | None = None,
        saved_in: str | None = None,
        stored: Mapping[Path, Path] | None = None,
        recovery: Path | None = None,
        links: Path | None = None,
        session: str | None = None,
        changed: bool = False,
    ) -> None:
        self.project = project
        self.file_name = file_name
        self.uri = uri
        self.folder = folder
        self.session = session or uuid.uuid4().hex
        self._saved_in = saved_in
        self._stored = dict(stored or {})
        self._recovery = recovery
        self._links = links
        self._undo: list[tuple[int, Project]] = []
        self._redo: list[tuple[int, Project]] = []
        self._revision = 0
        self._counter = 0
        self._saved_revision = -1 if changed else 0
        self._merge: str | None = None
        # The project as the run of changes being made found it (see apply), None outside one.
        self._run: Project | None = None
        # Where the placements of the labels began (label_placement). Undo and redo keep it:
        # they bring back states that it knows. Another project comes with another editor.
        self._placement_memory = PlacementMemory()
        # A project made from a template by an earlier version records no colors: they are
        # found again once, as the desktop does when the palette is opened.
        self._template_colors = None if project.coloring is not None else infer_coloring(project)
        # The disc tried with the remote control, and the revision that it was made of.
        self._simulation: Simulation | None = None
        self._simulated_revision = 0
        if changed:
            self._autosave()

    # -- making ----------------------------------------------------------------
    @classmethod
    def new(
        cls,
        template: str,
        variant: str | None = None,
        *,
        user: TemplateStore | None = None,
        **places: Any,
    ) -> Editor:
        """A new project made from a template of the core (``KeyError`` if there is no such
        template or variant), or from one of those of the user, ``user``, whose key starts with
        ``user:`` (:class:`~bdstyler.core.user_templates.TemplateError` if it cannot be read).
        """
        if user is not None and template.startswith(KEY_PREFIX):
            return cls(user_templates.build(user, template, variant), **places)
        return cls(build_template(template, variant), **places)

    @classmethod
    def open(
        cls,
        source: Path,
        *,
        file_name: str,
        uri: str,
        folder: Path | None,
        links: Path | None = None,
        **places: Any,
    ) -> Editor:
        """The project of the file ``source`` (a copy of the file chosen), which lies in
        ``folder`` if known. Its relative paths start from there; a file missing is looked for as
        the desktop does after a move, then where the application found it before.
        ``ProjectFormatError`` if it is no project.
        """
        try:
            data = json.loads(source.read_bytes().decode("utf-8-sig"))
        except (ValueError, RecursionError) as exc:
            message = tr("Fichier JSON invalide : {error}").format(error=exc)
            raise ProjectFormatError(message) from exc
        project = project_from_dict(data)
        saved_in = data.get("saved_in")
        saved_in = saved_in if isinstance(saved_in, str) and saved_in else None
        known = _read_links(links)
        found: dict[Path, Path] = {}

        def resolve(path: Path) -> Path:
            if path not in found:
                there = from_stored(path, folder, saved_in) if folder is not None else path
                if not there.exists():
                    before = known.get(path.as_posix())
                    if before is not None and Path(before).exists():
                        there = Path(before)
                found[path] = there
            return found[path]

        project = map_paths(project, resolve)
        stored = {there: original for original, there in found.items()}
        return cls(
            project, file_name=file_name, uri=uri, folder=folder, saved_in=saved_in,
            stored=stored, links=links, **places,
        )  # fmt: skip

    @classmethod
    def prepared(cls, work_dir: Path, name: str, texts: Mapping[str, str], **places: Any) -> Editor:
        """The disc of videos prepared in ``work_dir`` (``films_disc.plan_disc``), with its name
        and the texts of its menus: a project not saved yet.
        """
        project = load_project(work_dir / films_disc.PROJECT_FILE)
        project.name = name
        project.disc.volume_label = name
        # the screen sends every text back: only those typed anew let their video go
        shown = {item["id"]: item["text"] for item in films_disc.menu_texts(project)}
        films_disc.set_texts(project, {k: v for k, v in texts.items() if v != shown.get(k)})
        return cls(project, changed=True, **places)

    @classmethod
    def restore(cls, recovery: Path, session: str, *, links: Path | None = None) -> Editor:
        """The unsaved changes of ``session``, from the recovery folder (:func:`recoverable`)."""
        data = _read_recovery(recovery / f"{session}.json")
        if data is None:
            raise ProjectFormatError(tr("Ce fichier n'est pas un projet BDStyler."))
        folder = data.get("folder")
        return cls(
            project_from_dict(data.get("document")),
            file_name=data.get("file_name"),
            uri=data.get("uri") or "",
            folder=Path(folder) if folder else None,
            saved_in=data.get("saved_in"),
            stored={Path(path): Path(original) for path, original in data.get("stored", [])},
            recovery=recovery,
            links=links,
            session=session,
            changed=True,
        )

    # -- changing --------------------------------------------------------------
    def apply(self, operation: str, arguments: Mapping[str, Any], merge: str = "") -> Any:
        """Makes the change ``op_<operation>(**arguments)`` and answers what it answers. A change
        with the same ``merge`` key as the one before is undone with it (a text being typed):
        both are of one run, and :meth:`op_set_rect` keeps a box by the element as the run found
        it. The application gives each number of the place and of the size a key of its own, so
        that a run is the digits and the steps of one field, and a number is never judged from
        where the element stood when another field was touched.
        """
        method = getattr(self, f"op_{operation}", None)
        if method is None:
            raise EditError(f"unknown operation: {operation}")
        before = (self._revision, copy.deepcopy(self.project))
        shape = self._shape()
        self._run = self._undo[-1][1] if merge and merge == self._merge and self._undo else None
        try:
            with popups_follow(self.project, before[1]):  # the standard pop-up menus follow
                result = method(**arguments)
        except BaseException:
            self.project = before[1]
            raise
        finally:
            self._run = None
        if self._shape() == shape:
            return result
        if not merge or merge != self._merge:
            self._undo.append(before)
            del self._undo[:-UNDO_LIMIT]
        self._merge = merge or None
        self._redo.clear()
        self._counter += 1
        self._revision = self._counter
        self._autosave()
        return result

    def undo(self) -> None:
        if self._undo:
            self._redo.append((self._revision, copy.deepcopy(self.project)))
            self._revision, self.project = self._undo.pop()
            self._merge = None
            self._autosave()

    def redo(self) -> None:
        if self._redo:
            self._undo.append((self._revision, copy.deepcopy(self.project)))
            self._revision, self.project = self._redo.pop()
            self._merge = None
            self._autosave()

    @property
    def dirty(self) -> bool:
        """True if the project differs from the file it was last read from or written to."""
        return self._revision != self._saved_revision

    def _shape(self) -> str:
        return json.dumps(to_jsonable(self.project), sort_keys=True)

    # -- saving ----------------------------------------------------------------
    def export(self, target: Path, folder: Path | None) -> None:
        """Writes into ``target`` the file of the project as it will be saved in ``folder``
        (``None``: a place whose folder is unknown); the application copies it there, then calls
        :meth:`saved`.
        """
        written, saved_in = self._written(folder)
        data = project_to_dict(map_paths(self.project, written))
        payload = data.pop("project")
        if saved_in is not None:
            data["saved_in"] = saved_in
        data["project"] = payload
        _write_atomically(target, json.dumps(data, indent=2, ensure_ascii=False) + "\n")

    def saved(self, file_name: str, folder: Path | None, uri: str) -> None:
        """The file written by :meth:`export` is now at ``uri``, in ``folder``."""
        written, saved_in = self._written(folder)
        now = {path: written(path) for path in project_paths(self.project)}
        if folder != self.folder:
            self._stored = self._kept_elsewhere()
        self._stored.update(now)
        self._saved_in = saved_in
        self.folder = folder
        self.file_name = file_name
        self.uri = uri
        self._saved_revision = self._revision
        self._merge = None
        self._autosave()

    def _written(self, folder: Path | None) -> tuple[Callable[[Path], Path], str | None]:
        """How a file saved in ``folder`` writes each path, and the folder that it remembers."""
        stays = folder == self.folder
        stored = self._stored if stays else self._kept_elsewhere()

        def written(path: Path) -> Path:
            if path in stored:
                return stored[path]
            return to_stored(path, folder) if folder is not None else path

        if stays:
            return written, self._saved_in
        return written, folder.as_posix() if folder is not None else None

    def _kept_elsewhere(self) -> dict[Path, Path]:
        """The written paths that stay valid in another folder: all but the relative ones of
        files found from the former folder.
        """
        return {
            path: original
            for path, original in self._stored.items()
            if _is_absolute(original) or not _is_absolute(path)
        }

    def _autosave(self) -> None:
        if self._recovery is None:
            return
        file = self._recovery / f"{self.session}.json"
        if not self.dirty:
            with contextlib.suppress(OSError):
                file.unlink()
            return
        data = {
            "format": RECOVERY_FORMAT,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "file_name": self.file_name,
            "uri": self.uri,
            "folder": self.folder.as_posix() if self.folder is not None else None,
            "saved_in": self._saved_in,
            "stored": [
                [path.as_posix(), original.as_posix()] for path, original in self._stored.items()
            ],
            "document": project_to_dict(self.project),
        }
        with contextlib.suppress(OSError):  # the editing goes on without the copy
            _write_atomically(file, json.dumps(data, ensure_ascii=False))

    def close(self) -> None:
        """Gives up the unsaved changes: their recovery copy goes."""
        if self._recovery is not None:
            discard(self._recovery, self.session)

    # -- compiling -------------------------------------------------------------
    def check(self, work_dir: Path) -> dict[str, Any]:
        """Whether the disc can be compiled here: the ``errors`` that prevent it, the
        ``warnings``, the most room it may take (``size_bound``, bytes) and the ``room``
        of the device (:func:`.films_disc.room`).
        """
        with without_forced_copy_box():
            assessment = assess(
                self.project,
                writer=default_writer(),
                iso_backend=default_iso_backend(),
                fonts=installed_fonts,
            )
        work_dir.mkdir(parents=True, exist_ok=True)
        return {
            "errors": [*assessment.errors, *assessment.iso_errors],
            "warnings": list(assessment.warnings),
            "size_bound": assessment.size_bound,
            "room": films_disc.room(work_dir, assessment.size_bound, assessment.plan),
        }

    def usage(self) -> dict[str, Any]:
        """How full the disc may get (what the size gauge of the tablet shows): the disc and its
        pictures, what it holds (``room``), the most the project may take (``size_bound``; null
        while it is not known), how that reads (``level``: ``unknown``, ``incomplete``, ``fits``,
        ``tight``, ``may_exceed`` or ``exceeds``), the share of the room that it takes
        (``fraction``, null as long as the size is not known) and the sentences that say it.
        Only the plan and the arithmetic of the writer are looked at, as on the desktop
        (:func:`~bdstyler.core.pipeline.disc_usage`): light enough to be asked after an edit.
        """
        usage = disc_usage(self.project, writer=default_writer())
        return {
            "disc": usage.disc_type.label,
            "picture": picture_name(self.project.disc),
            "room": usage.room,
            "size_bound": usage.size_bound,
            "fraction": usage.fraction,
            "level": usage.level.value,
            "fitted": usage.fitted,
            "below_floor": usage.below_floor,
            "problem": usage.problem,
            "lines": list(usage_lines(usage)),
        }

    def write_copy(self, work_dir: Path) -> str:
        """Writes the project, with the paths of the device, where the compilation reads it
        (``work_dir``, emptied first); answers its name.
        """
        remove_tree(work_dir)
        work_dir.mkdir(parents=True)
        save_project(self.project, work_dir / films_disc.PROJECT_FILE)
        return self.project.name

    # -- trying the disc -------------------------------------------------------
    def simulate(self, command: str, argument: str = "") -> dict[str, Any]:
        """The disc tried with the remote control (:mod:`.simulation`): ``start`` from the menu
        ``argument``, then the keys of the remote (:meth:`.simulation.Simulation.press`,
        ``argument`` being the button of ``activate``); answers what the player shows. A project
        changed meanwhile (videos that an analysis going on adds) is planned again, from the
        menu shown.
        """
        simulation = self._simulation
        if command == "start":
            simulation = Simulation(self.project, argument)
        elif simulation is None:
            raise EditError("no simulation to send a key to")
        elif self._revision != self._simulated_revision:
            simulation = Simulation(self.project, simulation.menu)
        if command != "start":
            simulation.press(command, argument)
        self._simulation, self._simulated_revision = simulation, self._revision
        return simulation.screen()

    # -- files -----------------------------------------------------------------
    def _uses(self) -> Iterator[tuple[Path, str, str]]:
        """Each file that the disc needs: its path, its kind and the name of what needs it."""
        for title in self.project.titles:
            for path, kind in _title_files(title):
                yield path, kind, title.name
            for track in title.subtitle_tracks:
                if track.path is not None and track.enabled:
                    yield track.path, "subtitle", title.name
        for menu in self.project.menus:
            background = menu.background
            if background.kind is BackgroundKind.IMAGE and background.image_path is not None:
                yield background.image_path, "image", menu.name
            if background.kind is BackgroundKind.VIDEO and background.video_path is not None:
                yield background.video_path, "video", menu.name
            if menu.music is not None:
                yield menu.music.path, "audio", menu.name
            for path in _image_files(menu):
                yield path, "image", menu.name
        for title in self.project.titles:
            if title.popup is not None:  # the disc uses neither its background nor its music
                for path in _image_files(title.popup):
                    yield path, "image", popup_name(title)

    def _missing(self) -> dict[Path, dict[str, Any]]:
        """The files that the disc needs and that are not there, by path."""
        found: dict[Path, dict[str, Any]] = {}
        for path, kind, user in self._uses():
            if path in found:
                if user not in found[path]["used_by"]:
                    found[path]["used_by"].append(user)
            elif not path.exists():
                original = self._stored.get(path, path)
                found[path] = {
                    "path": path.as_posix(),
                    "name": _name(original),
                    "written": original.as_posix(),
                    "kind": kind,
                    "used_by": [user],
                }
        return found

    def op_relink(self, old: str, new: str) -> None:
        """The file ``old`` is at ``new``: everything that used it now uses that one. A file of
        the same name is taken for the same file found elsewhere: the project file keeps the path
        it had, which the computer reads, and the application remembers where it is here.
        """
        old_path, new_path = Path(old), Path(new)
        original = self._stored.get(old_path, old_path)
        if _name(new_path).casefold() == _name(original).casefold():
            self._stored.setdefault(new_path, original)
            self._remember(original, new_path)
        self.project = relink(self.project, {old_path: new_path})
        # a video behind a menu may be another one of the same name: its length with it
        self.project = media_import.remeasured_videos(self.project, [new_path])

    def op_find_files(self, candidates: Sequence[str]) -> int:
        """Gives each missing file the candidate of the same name whose folders resemble its own
        the most; answers how many were found.
        """
        by_name: dict[str, list[Path]] = {}
        for candidate in map(Path, candidates):
            by_name.setdefault(candidate.name.casefold(), []).append(candidate)
        found = 0
        for path, entry in self._missing().items():
            original = Path(entry["written"])
            same = by_name.get(entry["name"].casefold())
            if same:
                best = max(same, key=lambda candidate: _common_tail(original, candidate))
                self.op_relink(path.as_posix(), best.as_posix())
                found += 1
        return found

    def _remember(self, original: Path, there: Path) -> None:
        if self._links is None:
            return
        links = _read_links(self._links)
        links.pop(original.as_posix(), None)
        links[original.as_posix()] = there.as_posix()
        kept = dict(list(links.items())[-LINKS_LIMIT:])
        with contextlib.suppress(OSError):
            _write_atomically(self._links, json.dumps(kept, ensure_ascii=False))

    # -- project and disc -------------------------------------------------------
    def op_set_name(self, name: str) -> None:
        self.project.name = name

    def op_set_disc(self, field: str, value: str) -> None:
        if field not in _DISC_FIELDS:
            raise EditError(f"unknown setting: {field}")
        parsed = _DISC_FIELDS[field](value)
        if field == "video_format":
            # EXPERIMENTAL 720p: the rate nearest to the new format and every menu go with it
            apply_video_format(self.project, parsed)
            return
        if field == "frame_rate" and parsed not in rates_of(self.project.disc.video_format):
            raise EditError(f"unsupported frame rate: {value}")
        setattr(self.project.disc, field, parsed)

    def _action(self, data: Mapping[str, Any]) -> Action:
        """An action sent by the application; none leads to a pop-up menu, which only the key of
        the remote shows, over its title.
        """
        action = _read_action(data)
        if self.project.popup_owner(action.menu_id) is not None:
            raise EditError(f"not a menu of the disc: {action.menu_id}")
        return action

    def op_set_first_play(self, action: Mapping[str, Any]) -> None:
        self.project.first_play = self._action(action)

    def op_set_top_menu(self, menu_id: str) -> None:
        self.project.top_menu_id = self._disc_menu(menu_id).id

    def _coloring(self) -> Coloring | None:
        return self.project.coloring or self._template_colors

    def op_replace_color(self, old: str, new: str) -> None:
        """Replaces a color everywhere in the menus, each field keeping its opacity."""
        replacements = {normalize_color(old)[:7]: normalize_color(new)[:7]}
        coloring = self._coloring()
        apply_changes(self.project, replace_colors(self.project, replacements))
        if coloring is not None:
            self.project.coloring = replaced_coloring(coloring, replacements)

    def op_use_variant(self, variant: str) -> None:
        """The colors of another variant of the template of the project."""
        coloring = self._coloring()
        if coloring is None:
            raise EditError(f"no variant: {variant}")
        changes, coloring = use_variant(self.project, coloring, variant)
        apply_changes(self.project, changes)
        self.project.coloring = coloring

    # -- menus -------------------------------------------------------------------
    def _menu(self, menu_id: str) -> Menu:
        """A menu of the disc, or the pop-up menu of a title."""
        menu = self.project.find_menu(menu_id)
        if menu is None:
            raise KeyError(menu_id)
        return menu

    def _disc_menu(self, menu_id: str) -> Menu:
        """A menu of the disc, for what a pop-up menu cannot have or be: a background, a music,
        the main menu, a place in the list of the menus.
        """
        menu = self._menu(menu_id)
        if self.project.popup_owner(menu_id) is not None:
            raise EditError(f"not a menu of the disc: {menu_id}")
        return menu

    def op_add_menu(self) -> dict[str, str]:
        number = len(self.project.menus) + 1
        menu = Menu(
            name=tr("Menu {number}").format(number=number),
            resolution=self.project.disc.menu_resolution,
        )
        self.project.add_menu(menu)
        return {"menu_id": menu.id}

    def op_duplicate_menu(self, menu_id: str) -> dict[str, str]:
        """A copy of the menu right after it, as the desktop makes it
        (:mod:`bdstyler.core.menu_copies`). The main menu stays the one it was, and the colors of
        the template of the project follow into the copy.
        """
        source = self._disc_menu(menu_id)
        names = [menu.name for menu in self.project.menus]
        menu, ids = copy_menu(source, copy_name(source.name, names))
        coloring = self._coloring()
        main = self.project.main_menu()
        if main is not None:  # named: a copy does not become the main menu
            self.project.top_menu_id = main.id
        self.project.add_menu(menu, self.project.menus.index(source) + 1)
        if coloring is not None:
            self.project.coloring = coloring_with_copy(coloring, ids)
        return {"menu_id": menu.id}

    def op_delete_menu(self, menu_id: str) -> None:
        self.project.remove_menu(self._disc_menu(menu_id).id)
        if self.project.top_menu_id == menu_id:
            menus = self.project.menus
            self.project.top_menu_id = menus[0].id if menus else None
        start = start_after_menu_removal(self.project, menu_id)
        if start is not None:  # the disc started on this menu: it starts on the main menu now
            self.project.first_play = start

    def op_set_menu_end_action(self, menu_id: str, action: Mapping[str, Any] | None = None) -> None:
        """What follows a menu of the disc once it has been shown for its length; ``None``: a
        still menu stays, one that moves starts over.
        """
        menu = self._disc_menu(menu_id)
        ending = None if action is None else self._action(action)
        if ending is not None and ending.kind not in END_ACTION_KINDS:
            raise EditError(f"not what can follow a menu: {ending.kind.value}")
        menu.end_action = ending

    def op_set_menu(self, menu_id: str, field: str, value: Any) -> None:
        menu = self._menu(menu_id)
        if field not in _MENU_FIELDS:
            raise EditError(f"unknown menu field: {field}")
        if field == "name":
            menu.name = str(value)
        elif field == "resolution":
            # a menu has the size of the disc: this converts it, with its elements, to that size
            if MenuResolution(value) is not self.project.disc.menu_resolution:
                raise EditError("menu resolution follows the disc format")
            apply_menu_changes(menu, scaling_changes(menu, self.project.disc.menu_resolution))
        elif field == "default_button_id":
            if value and menu.get_button(value) is None:
                raise KeyError(value)
            menu.default_button_id = value or None
        elif field == "clip_duration":  # of the clip of a menu that moves (s); 0: automatic
            menu = self._disc_menu(menu_id)
            seconds = int(value)
            if not 0 <= seconds <= CLIP_MS_MAX // 1000:
                raise EditError(f"not a menu length: {value!r}")
            # as on the desktop, no shorter than what is offered there
            menu.clip_duration_ms = max(seconds, CLIP_OFFERED_S) * 1000 if seconds else None
        elif field in ("music.fade_in", "music.fade_out"):  # s, once for the clip
            menu = self._disc_menu(menu_id)
            seconds = int(value)
            if menu.music is None or not 0 <= seconds <= FADE_MS_MAX // 1000:
                raise EditError(f"not a fade of the music of the menu: {value!r}")
            setattr(menu.music, f"{field.partition('.')[2]}_ms", seconds * 1000)
        else:
            menu = self._disc_menu(menu_id)
            name = field.partition(".")[2]
            background = replace(menu.background, **{name: _converted(name, value)})
            if name == "video_path":  # its length goes with it; an unreadable video is refused
                video = background.video_path
                background.video_duration_ms = (
                    None if video is None else media_import.menu_video(video)
                )
            menu.background = background

    def op_set_music(self, menu_id: str, path: str = "") -> None:
        """The music of a menu, from a sound file (``""``: none)."""
        menu = self._disc_menu(menu_id)
        if not path:
            menu.music = None
            return
        sound = media_import.menu_music(Path(path))
        menu.music = media_import.keeping_fades(sound, menu.music)

    def op_auto_navigation(self, menu_id: str) -> None:
        menu = self._menu(menu_id)
        for button_id, navigation in auto_navigation(menu.buttons()).items():
            button = menu.get_button(button_id)
            assert button is not None
            button.navigation = navigation

    # -- elements ------------------------------------------------------------------
    def _element(self, menu_id: str, element_id: str) -> tuple[Menu, MenuElement]:
        menu = self._menu(menu_id)
        element = menu.get_element(element_id)
        if element is None:
            raise KeyError(element_id)
        return menu, element

    def _button(self, menu_id: str, element_id: str) -> Button:
        button = self._menu(menu_id).get_button(element_id)
        if button is None:
            raise KeyError(element_id)
        return button

    def op_add_element(
        self,
        menu_id: str,
        kind: str,
        shape: str = ShapeKind.RECTANGLE.value,
        path: str = "",
        width: int = 0,
        height: int = 0,
    ) -> dict[str, str]:
        """A new element in the foreground, in the middle of the menu; ``width`` and ``height``:
        those of the picture ``path``, if known.
        """
        menu = self._menu(menu_id)
        size = (width, height) if width > 0 and height > 0 else None
        element = new_element(
            ElementKind(kind),
            menu,
            shape=ShapeKind(shape),
            path=Path(path) if path else None,
            image_size=size,
        )
        element.rect = _free_place(element, menu)
        menu.elements.append(element)
        return {"element_id": element.id}

    def _elements(self, menu_id: str, element_ids: Sequence[str]) -> tuple[Menu, list[MenuElement]]:
        """A menu and those of its elements that ``element_ids`` name, in stacking order;
        ``KeyError`` for one that it lacks.
        """
        menu = self._menu(menu_id)
        elements = arrange.selected(menu, element_ids)
        missing = set(element_ids) - {element.id for element in elements}
        if missing:
            raise KeyError(", ".join(sorted(missing)))
        return menu, elements

    def op_delete_elements(self, menu_id: str, element_ids: Sequence[str]) -> None:
        """Deletes elements as the desktop does: the buttons lose the ways that led to them, and
        the menu its default button if it goes.
        """
        menu, elements = self._elements(menu_id, element_ids)
        gone = {element.id for element in elements}
        menu.elements = [element for element in menu.elements if element.id not in gone]
        for button in menu.buttons():
            for element_id in gone:
                button.navigation.clear_target(element_id)
        if menu.default_button_id in gone:
            menu.default_button_id = None

    def op_duplicate_elements(
        self, menu_id: str, element_ids: Sequence[str]
    ) -> dict[str, list[str]]:
        """Adds shifted copies of elements in the foreground, as the desktop duplicates a
        selection (:func:`~bdstyler.core.arrange.copies_of`).
        """
        menu, sources = self._elements(menu_id, element_ids)
        copies = arrange.copies_of(sources, (STEP, STEP), menu.bounds)
        menu.elements.extend(copies)
        return {"element_ids": [element.id for element in copies]}

    def op_copy_elements(self, menu_id: str, element_ids: Sequence[str]) -> None:
        """Puts elements on the clipboard of the application, as the desktop puts them on that of
        the system; the project does not change.
        """
        _, elements = self._elements(menu_id, element_ids)
        if not elements:
            return
        copied = set(project_paths(elements))
        stored = {
            path: original for path, original in self._kept_elsewhere().items() if path in copied
        }
        content = encode_elements(elements, showing_names(self.project, elements))
        Editor.clipboard = (content, stored)

    def op_cut_elements(self, menu_id: str, element_ids: Sequence[str]) -> None:
        self.op_copy_elements(menu_id, element_ids)
        self.op_delete_elements(menu_id, element_ids)

    def op_paste_elements(self, menu_id: str) -> dict[str, list[str]]:
        """Adds what was copied, from any menu of any project, placed as the desktop pastes it
        (:func:`~bdstyler.core.arrange.pasted`).
        """
        menu = self._menu(menu_id)
        content, stored = Editor.clipboard
        elements = decode_elements(content)
        copies = arrange.pasted(self.project, menu, elements, named_elements(content))
        menu.elements.extend(copies)
        # the file keeps naming the files as the project that they come from did, for the computer
        for path, original in stored.items():
            self._stored.setdefault(path, original)
        return {"element_ids": [element.id for element in copies]}

    def op_reorder_elements(self, menu_id: str, element_ids: Sequence[str], mode: str) -> None:
        """Changes the stacking order as the desktop does: a group moves as one
        (:func:`~bdstyler.core.groups.reordered`).
        """
        menu, _ = self._elements(menu_id, element_ids)
        if mode not in _order_names():
            raise EditError(f"unknown order: {mode}")
        by_id = {element.id: element for element in menu.elements}
        order = reordered(
            list(by_id),
            set(element_ids),
            mode,  # type: ignore[arg-type]
            group_of(menu.elements),
        )
        menu.elements = [by_id[each] for each in order]

    def op_align_elements(self, menu_id: str, element_ids: Sequence[str], mode: str) -> None:
        """Aligns elements as the desktop does with them selected: several on the box that holds
        them all, a single one on the menu; the locked ones stay, but count in that box.
        """
        menu, _ = self._elements(menu_id, element_ids)
        if mode not in _alignment_names():
            raise EditError(f"unknown alignment: {mode}")
        rects = arrange.aligned_rects(menu, element_ids, mode)  # type: ignore[arg-type]
        arrange.apply_rects(menu, rects)

    def op_distribute_elements(self, menu_id: str, element_ids: Sequence[str], axis: str) -> None:
        """Leaves equal gaps between at least three elements, as the desktop does."""
        menu, _ = self._elements(menu_id, element_ids)
        if axis not in _distribution_names():
            raise EditError(f"unknown distribution: {axis}")
        rects = arrange.distributed_rects(menu, element_ids, axis)  # type: ignore[arg-type]
        arrange.apply_rects(menu, rects)

    def op_move_elements(self, menu_id: str, element_ids: Sequence[str], dx: int, dy: int) -> None:
        """Moves elements by ``(dx, dy)`` as one block that stays inside the menu, as the desktop
        moves a selection: the locked ones stay, and the hidden members of the groups that move
        whole go with them.
        """
        menu, _ = self._elements(menu_id, element_ids)
        arrange.apply_rects(menu, arrange.nudged_rects(menu, element_ids, int(dx), int(dy)))

    def op_set_rect(
        self, menu_id: str, element_id: str, x: int, y: int, width: int, height: int
    ) -> None:
        """Moves or resizes an element, kept by the menu (below); a locked one stays. The box given
        is the one that the state gives: the box by which the element is placed (its ``extent``).
        A label apart from the video picture of a button follows it
        (:func:`~bdstyler.models.label_after_resize`), and what is kept inside the menu is then
        both of them (the button's ``footprint``).

        The width and the height are each looked at on their own, as a field of the desktop
        changes one number of the box. A side given as long as the element has it keeps that
        length, even longer than the menu: a shape turned a quarter turn may stand taller than
        the menu, and stays so when it is moved or made wider. A side given another length is
        cut to the menu, or to the length that it had when that is longer, as the field of the
        desktop admits it: one step of − on a band 1920 high in a menu 1080 high gives 1910. So
        a box of the size that the element has is a move, which never resizes.

        Each way, the box is kept inside the menu, around it when it is longer than the menu, or
        as far beyond an edge as the element already went, and no further (:func:`_kept`): a
        shape turned a quarter turn on the spot may start above the menu, and the field of the
        place admits that start, on the desktop as here. This is so for every kind of element: a
        text, an image or a button that already lies beyond the frame (the check of the frame
        refuses it) is not brought back inside by a field or a resize, but kept where it is, as
        the field of the desktop keeps it; a box that is given inside the menu, as the canvas
        gives a move, is kept there.

        In a run of changes (:meth:`apply`), the length that a side had and how far the element
        went are those of the element when the run began: a field commits a number typed at each
        digit, and the first digits of a number may take the element anywhere, where the field of
        the desktop keeps its range until its entry is finished. Typed one digit at a time, −50
        takes an arrow that stands from 91 pixels above the menu to −50, not to −5. The run is
        that of one field, as its key is: a step of another field starts another one.
        """
        menu, element = self._element(menu_id, element_id)
        if element.locked:
            return
        bounds = menu.bounds
        extent = element.extent
        # the element as the run of changes found it: its sides, and where its label was
        began = self._began(menu_id, element_id) or copy.copy(element)
        across, down = int(width), int(height)
        if across != extent.width:
            across = max(1, min(across, max(bounds.width, began.extent.width)))
        if down != extent.height:
            down = max(1, min(down, max(bounds.height, began.extent.height)))
        if (across, down) == (extent.width, extent.height):
            rect = element.rect.moved(int(x) - extent.x, int(y) - extent.y)
        else:
            rect = element.rect_of(Rect(int(x), int(y), across, down))
        was, box = began.footprint(), began.footprint(rect)
        left, top = (
            _kept(start, length, was_start, was_length, low, high)
            for start, length, was_start, was_length, low, high in (
                (box.x, box.width, was.x, was.width, bounds.x, bounds.right),
                (box.y, box.height, was.y, was.height, bounds.y, bounds.bottom),
            )
        )
        element.rect = rect.moved(left - box.x, top - box.y)
        if isinstance(began, Button) and began.label_rect is not None:
            assert isinstance(element, Button)
            element.label_rect = label_after_resize(began.rect, element.rect, began.label_rect)

    def _began(self, menu_id: str, element_id: str) -> MenuElement | None:
        """An element as the run of changes being made found it (:meth:`apply`), or ``None``
        outside such a run.
        """
        menu = self._run.find_menu(menu_id) if self._run is not None else None
        return menu.get_element(element_id) if menu is not None else None

    def op_place_label(self, menu_id: str, element_id: str, placement: str) -> None:
        """Writes the label of a video button apart from its picture, on one side of it, or back in
        the button (``inside``), as the inspector of the desktop does
        (:meth:`~bdstyler.core.label_placement.PlacementMemory.place`): from the box that the
        button had before its placements. A button that is locked or shows no video stays.
        """
        button = self._button(menu_id, element_id)
        if placement not in PLACEMENTS:
            raise EditError(f"unknown placement: {placement}")
        if button.locked or button.thumbnail_title_id is None:
            return
        bounds = self._menu(menu_id).bounds
        button.rect, button.label_rect = self._placement_memory.place(
            menu_id, button, placement, bounds
        )

    def op_set_element(self, menu_id: str, element_id: str, field: str, value: Any) -> None:
        menu, element = self._element(menu_id, element_id)
        if field not in _ELEMENT_FIELDS[type(element)]:
            raise EditError(f"unknown field: {field}")
        if field == "thumbnail_time":
            field, value = "thumbnail_time_ms", parse_timecode(value)
        parts = field.split(".")
        updated = _with_field(element, parts, _converted(parts[-1], value))
        if field in ("text", "label") and getattr(updated, field) != getattr(element, field):
            updated.name_title_id = None  # a text written by hand no longer follows a video
        menu.elements[menu.index_of(element_id)] = updated

    def op_set_actions(
        self, menu_id: str, element_id: str, actions: Sequence[Mapping[str, Any]]
    ) -> None:
        button = self._button(menu_id, element_id)
        given = [self._action(action) for action in actions]
        following = picture_following_actions(self.project, button, given)
        following |= name_following_actions(self.project, button, given)
        for field, value in following.items():
            setattr(button, field, value)
        button.actions = given

    def op_set_navigation(
        self, menu_id: str, element_id: str, direction: str, target: str = ""
    ) -> None:
        button = self._button(menu_id, element_id)
        if target and self._menu(menu_id).get_button(target) is None:
            raise KeyError(target)
        way = Direction(direction).value
        button.navigation = replace(button.navigation, **{way: target or None})

    def op_copy_style(self, menu_id: str, element_id: str, everywhere: bool = False) -> None:
        """Gives the other buttons of the menu, or of the project, the look of this one. Given to
        the whole project, the standard pop-up menus only take its colors, with the outline and the
        shadow of its label: their sizes and their font fit their rows, and they go on following
        their titles.
        """
        source = self._button(menu_id, element_id)
        menus = self.project.every_menu() if everywhere else [self._menu(menu_id)]
        colors_only: set[str] = set()
        if everywhere:
            for title_id in standard_titles(self.project):
                popup = self._title(title_id).popup
                if popup is not None:
                    colors_only.add(popup.id)
        for menu in menus:
            for button in menu.buttons():
                if button.id == source.id:
                    continue
                if menu.id in colors_only:
                    for state in ButtonState:
                        given, kept = source.style.for_state(state), button.style.for_state(state)
                        kept.fill, kept.border_color = given.fill, given.border_color
                        kept.text_color = given.text_color
                    for name in _LABEL_EFFECTS:
                        setattr(button.style, name, getattr(source.style, name))
                else:
                    button.style = copy.deepcopy(source.style)
                    button.font = copy.deepcopy(source.font)

    # -- the pop-up menu of a title ------------------------------------------------------
    def op_create_popup(self, title_id: str) -> dict[str, str]:
        """Gives a title the standard pop-up menu, made from its tracks and its chapters as they
        are now, in place of the one that it may have. The new one takes the identifier of the
        old one: the screen that shows it goes on showing it, also when the step is undone.
        """
        title = self._title(title_id)
        popup = standard_popup(self.project, title)
        if title.popup is not None:
            popup.id = title.popup.id
        title.popup = popup
        return {"menu_id": popup.id}

    def op_remove_popup(self, title_id: str) -> None:
        self._title(title_id).popup = None

    # -- titles ----------------------------------------------------------------------
    def _title(self, title_id: str) -> Title:
        title = self.project.get_title(title_id)
        if title is None:
            raise KeyError(title_id)
        return title

    def _assign(self, title: Title, analysis: media_import.Analysis) -> None:
        fields = video_fields(self.project, title, analysis)
        set_moments(self.project, thumbnail_moments(self.project, title, fields))
        for name, value in fields.items():
            setattr(title, name, value)

    def op_add_slot(self) -> str:
        """Adds an empty slot, a title that waits for its video, as **Add an empty slot** does on
        the desktop; answers its identifier.
        """
        title = new_slot(self.project)
        self.project.add_title(title)
        return title.id

    def op_add_videos(self, paths: Sequence[str]) -> dict[str, Any]:
        """The videos fill the free slots first, then become new titles, as on the desktop;
        answers the titles added and what went wrong with the analyses.
        """
        videos = natural_order(list(map(Path, paths)))
        analyses = [media_import.analyze(video) for video in videos]
        free = empty_slots(self.project)
        added = []
        for number, analysis in enumerate(analyses):
            if number < len(free):
                self._assign(free[number], analysis)
            else:
                title = media_import.new_title(analysis.path, analysis)
                self.project.add_title(title)
                added.append(title.id)
        return {"added": added, "errors": [each.error for each in analyses if each.error]}

    def op_assign_video(self, title_id: str, path: str) -> dict[str, Any]:
        analysis = media_import.analyze(Path(path))
        self._assign(self._title(title_id), analysis)
        return {"errors": [analysis.error] if analysis.error else []}

    def op_reanalyze_title(self, title_id: str) -> dict[str, Any]:
        """Reads the video of the title again, as **Analyze again** does on the desktop
        (``gui.operations.apply_analysis``): what the analysis learned is replaced, and the choices
        that still hold stay, those of the audio and subtitle tracks among them
        (:func:`~bdstyler.core.media_import.refreshed_fields`). A video that cannot be read changes
        nothing; answers what went wrong. A title without a video is left as it is.
        """
        title = self._title(title_id)
        if title.source_path is None:
            return {"errors": []}
        analysis = media_import.analyze(title.source_path)
        if analysis.info is None:
            return {"errors": [analysis.error or tr("Erreur inconnue")]}
        fields = media_import.refreshed_fields(title, analysis.info)
        set_moments(self.project, moments_following(self.project, title, fields))
        for name, value in fields.items():
            setattr(title, name, value)
        return {"errors": []}

    def op_set_title(self, title_id: str, field: str, value: str) -> None:
        title = self._title(title_id)
        if field == "name":
            rename_title(self.project, title, value)  # the texts that show the name follow
        elif field == "encoding":
            title.encoding = EncodingMode(value)
        elif field == "deinterlace":
            title.deinterlace = Deinterlace(value)
        else:
            raise EditError(f"unknown title field: {field}")

    def op_set_end_action(self, title_id: str, action: Mapping[str, Any]) -> None:
        self._title(title_id).end_action = self._action(action)

    def op_move_title(self, title_id: str, delta: int) -> None:
        titles = self.project.titles
        position = titles.index(self._title(title_id))
        target = max(0, min(len(titles) - 1, position + int(delta)))
        titles.insert(target, titles.pop(position))

    def op_delete_title(self, title_id: str) -> None:
        for (menu_id, button_id), actions in lists_without(self.project, {title_id}).items():
            self._button(menu_id, button_id).actions = actions
        self.project.remove_title(title_id)
        start = start_after_title_removal(self.project, title_id)
        if start is not None:  # the disc started with this title: it starts on the main menu now
            self.project.first_play = start

    def op_remove_empty_slots(self) -> None:
        films_disc.remove_empty_slots(self.project)

    def _video_title(self, title_id: str) -> Title:
        """The title of id ``title_id``, whose chapters are its own: those of a slideshow follow
        its photos.
        """
        title = self._title(title_id)
        if title.slideshow is not None:
            raise EditError(chapters_locked_text())
        return title

    def _name_photo(self, title: Title, index: int, when: int | None, name: str | None) -> None:
        """:meth:`op_edit_chapter` of a slideshow: chapter ``index`` is photo ``index``, and only
        its name can change, which is the photo's.
        """
        show = title.slideshow
        assert show is not None
        chapters = title.sorted_chapters()
        if not 0 <= index < min(len(show.slides), len(chapters)):
            raise EditError(chapters_locked_text())
        if when is not None and when != chapters[index].time_ms:
            raise EditError(chapters_locked_text())
        if name is not None and name != chapters[index].name:
            slides = list(show.slides)
            slides[index] = replace(slides[index], name=name.strip())
            title.slideshow = replace(show, slides=slides)
            title.chapters = slideshow_chapters(title.slideshow)

    def _set_chapters(self, title: Title, chapters: list[Chapter]) -> None:
        """Gives the title these chapters, the pictures of the cards moved along
        (:func:`bdstyler.core.slots.moments_following`).
        """
        set_moments(self.project, moments_following(self.project, title, {"chapters": chapters}))
        title.chapters = chapters

    def op_add_chapter(self, title_id: str, time: str = "") -> None:
        title = self._video_title(title_id)
        duration = _duration(title)
        when = parse_timecode(time) if time else next_chapter_time(title.chapters, duration)
        chapters, _ = insert_chapter(title.chapters, when, "", duration_ms=duration)
        self._set_chapters(title, chapters)

    def op_edit_chapter(
        self, title_id: str, index: int, time: str = "", name: str | None = None
    ) -> None:
        title = self._title(title_id)
        when = parse_timecode(time) if time else None
        if title.slideshow is not None:
            self._name_photo(title, int(index), when, name)
            return
        chapters, _ = edit_chapter(
            title.chapters, int(index), time_ms=when, name=name, duration_ms=_duration(title)
        )
        self._set_chapters(title, chapters)

    def op_delete_chapter(self, title_id: str, index: int) -> None:
        title = self._video_title(title_id)
        self._set_chapters(title, remove_chapters(title.chapters, [int(index)]))

    def op_auto_chapters(self, title_id: str, minutes: float) -> None:
        title = self._video_title(title_id)
        duration = _duration(title)
        if duration is None:
            raise EditError(
                tr("Durée inconnue : analysez la vidéo avant le chapitrage automatique.")
            )
        self._set_chapters(title, auto_chapters(duration, float(minutes)))

    def op_import_chapters(self, title_id: str) -> None:
        title = self._video_title(title_id)
        if title.media is None or not title.media.chapters:
            raise EditError(tr("Le fichier vidéo ne contient aucun chapitre."))
        self._set_chapters(title, media_import.chapters_for(title.media))

    def op_import_chapter_file(self, title_id: str, path: str) -> dict[str, list[str]]:
        """Replaces the chapters with those of the file ``path`` (frame numbers, OGM text,
        Matroska XML, ffmetadata or a list of instants,
        :mod:`bdstyler.core.chapter_files`); answers what to tell of the instants left out.
        """
        title = self._video_title(title_id)
        try:
            imported = chapter_files.import_chapters(Path(path), title.media, title.name)
        except chapter_files.ChapterFileError as exc:
            raise EditError(str(exc)) from exc
        self._set_chapters(title, list(imported.chapters))
        left_out = imported.beyond or imported.repeated
        return {"warnings": [chapter_files.summary(imported)] if left_out else []}

    def op_generate_chapter_menu(self, title_id: str) -> dict[str, list[str]]:
        """Adds the pages of the chapter menu of the title after the last menu (a button for each
        chapter, 3 columns by 2 rows a page, "Retour" to the main menu); answers their ids.
        """
        try:
            return {"menu_ids": chapter_menus.generate(self.project, title_id)}
        except ChapterMenuError as exc:
            raise EditError(str(exc)) from exc

    def op_update_chapter_menu(self, title_id: str) -> None:
        """Brings the pages of the chapter menu of the title up to date with its chapters: only
        the buttons that the pages were made with change, and pages are added or taken away at the
        end.
        """
        try:
            chapter_menus.update(self.project, title_id)
        except ChapterMenuError as exc:
            raise EditError(str(exc)) from exc

    def op_set_audio(
        self,
        title_id: str,
        stream_index: int,
        enabled: bool | None = None,
        language: str | None = None,
        audio_mode: str | None = None,
    ) -> None:
        """Checks the track, changes its language, and/or what the disc does with its sound
        (``audio_mode``: ``"auto"``, or ``"keep"`` for the original sound, EXPERIMENTAL).
        """
        title = self._title(title_id)
        if enabled is not None:
            title.audio_tracks = with_enabled(title.audio_tracks, int(stream_index), enabled)
        if language is not None:
            title.audio_tracks = with_language(title.audio_tracks, int(stream_index), language)
        if audio_mode is not None:
            try:
                mode = AudioMode(audio_mode)
            except ValueError:
                raise EditError(f"unknown audio mode: {audio_mode}") from None
            title.audio_tracks = with_audio_mode(title.audio_tracks, int(stream_index), mode)

    def op_move_audio(self, title_id: str, stream_index: int, delta: int) -> None:
        title = self._title(title_id)
        title.audio_tracks = moved(title.audio_tracks, int(stream_index), int(delta))

    def op_add_subtitle_file(self, title_id: str, path: str) -> None:
        title = self._title(title_id)
        if all(track.path != Path(path) for track in title.subtitle_tracks):
            title.subtitle_tracks = [*title.subtitle_tracks, subtitle_file_track(Path(path))]

    def op_remove_subtitle(self, title_id: str, position: int) -> None:
        title = self._title(title_id)
        title.subtitle_tracks = without_at(title.subtitle_tracks, int(position))

    def op_set_subtitle(
        self,
        title_id: str,
        position: int,
        enabled: bool | None = None,
        language: str | None = None,
        color: str | None = None,
        size: str | None = None,
        offset_ms: int | None = None,
        forced: bool | None = None,
        keep_styles: bool | None = None,
    ) -> None:
        """Checks the track, changes its language, the color and the size of its letters
        (``color``: ``"white"``, ``"yellow"``; ``size``: ``"small"``, ``"normal"``, ``"large"``; the
        empty text: the disc's; ``None``: unchanged), shifts it in time (``offset_ms``, a whole
        number of milliseconds, positive to delay it, within an hour either way), and/or flags its
        subtitles as forced (``forced``, EXPERIMENTAL; a copied PGS track keeps its own flags and
        the plan says so), and/or have an ASS or SSA track keep the colors and the places of its
        file or stream (``keep_styles``, EXPERIMENTAL; the plan says that a track of another kind
        has none to keep).
        """
        title = self._title(title_id)
        if enabled is not None:
            title.subtitle_tracks = toggled_at(title.subtitle_tracks, int(position), enabled)
        if language is not None:
            title.subtitle_tracks = relabeled_at(title.subtitle_tracks, int(position), language)
        if color is not None or size is not None:
            tracks = title.subtitle_tracks
            if not 0 <= int(position) < len(tracks):
                raise KeyError(position)
            track = tracks[int(position)]
            look = (
                track.color if color is None else _look_value(SubtitleColor, color),
                track.size if size is None else _look_value(SubtitleSize, size),
            )
            title.subtitle_tracks = with_look_at(tracks, int(position), *look)
        if offset_ms is not None:
            if not valid_subtitle_offset(offset_ms):
                raise EditError(f"unknown subtitle offset: {offset_ms!r}")
            title.subtitle_tracks = with_offset_at(title.subtitle_tracks, int(position), offset_ms)
        if forced is not None:
            if not isinstance(forced, bool):
                raise EditError(f"unknown subtitle forced flag: {forced!r}")
            title.subtitle_tracks = with_forced_at(title.subtitle_tracks, int(position), forced)
        if keep_styles is not None:
            if not isinstance(keep_styles, bool):
                raise EditError(f"unknown subtitle keep styles flag: {keep_styles!r}")
            title.subtitle_tracks = with_keep_styles_at(
                title.subtitle_tracks, int(position), keep_styles
            )

    def op_move_subtitle(self, title_id: str, position: int, delta: int) -> None:
        title = self._title(title_id)
        title.subtitle_tracks = moved_at(title.subtitle_tracks, int(position), int(delta))

    def op_default_subtitle(self, title_id: str, position: int | None = None) -> None:
        title = self._title(title_id)
        title.subtitle_tracks = with_default_at(title.subtitle_tracks, position)

    # -- what the screens show ---------------------------------------------------------
    def state(self) -> dict[str, Any]:
        """Everything that the editor shows."""
        project = self.project
        main = project.main_menu()
        missing = self._missing()
        lost = set(missing)
        return {
            "name": project.name,
            "file_name": self.file_name,
            "uri": self.uri,
            "dirty": self.dirty,
            "can_undo": bool(self._undo),
            "can_redo": bool(self._redo),
            "can_paste": bool(Editor.clipboard[0]),
            "disc": {
                "volume_label": project.disc.volume_label,
                "video_format": project.disc.video_format.value,
                "frame_rate": frame_rate_key(project.disc.frame_rate),
                "disc_type": project.disc.disc_type.value,
                "video_quality": project.disc.video_quality.value,
                "subtitle_size": project.disc.subtitle_size.value,
                "subtitle_color": project.disc.subtitle_color.value,
                "subtitle_outline": project.disc.subtitle_outline.value,
                "subtitle_margin": project.disc.subtitle_margin.value,
                "subtitle_box": SUBTITLE_BOX.key(project.disc.subtitle_box),
                "subtitle_font": project.disc.subtitle_font,
                "ac3_bit_rate": project.disc.ac3_bit_rate.value,
                "normalize_loudness": NORMALIZE_LOUDNESS.key(project.disc.normalize_loudness),
            },
            "first_play": _action_state(project.first_play),
            "top_menu_id": main.id if main is not None else None,
            "menus": [_menu_state(menu, project, lost) for menu in project.menus],
            "titles": [_title_state(title, project, lost) for title in project.titles],
            # the languages by which a button can choose a sound or subtitles
            "sound_languages": track_languages(project, ActionKind.SET_AUDIO),
            "text_languages": track_languages(project, ActionKind.SET_SUBTITLE),
            "empty_slots": len(empty_slots(project)),
            "missing": list(missing.values()),
            "issues": [
                {
                    "severity": issue.severity.value,
                    "code": issue.code,
                    "message": issue.message,
                    "menu_id": issue.menu_id,
                    "element_id": issue.element_id,
                    "title_id": issue.title_id,
                }
                for issue in validate_project(project)
            ],
            "palette": [{"color": used.rgb, "count": used.count} for used in palette_of(project)],
            "variants": _variants(self._coloring()),
        }


# --------------------------------------------------------------------------- #
# Recovery copies
# --------------------------------------------------------------------------- #
def recoverable(folder: Path) -> list[dict[str, Any]]:
    """The unsaved changes kept in ``folder``, the latest first: ``session``, ``name`` and
    ``saved_at``.
    """
    found = []
    for file in folder.glob("*.json"):
        data = _read_recovery(file)
        if data is None:
            continue
        document = data.get("document") or {}
        name = data.get("file_name") or (document.get("project") or {}).get("name") or ""
        found.append(
            {"session": file.stem, "name": name, "saved_at": str(data.get("saved_at") or "")}
        )
    return sorted(found, key=lambda each: each["saved_at"], reverse=True)


def discard(folder: Path, session: str) -> None:
    with contextlib.suppress(OSError):
        (folder / f"{session}.json").unlink()


def _read_recovery(file: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(data, dict) or data.get("format") != RECOVERY_FORMAT:
        return None
    return data


# --------------------------------------------------------------------------- #
# The choices of the editor
# --------------------------------------------------------------------------- #
def choices(user: Sequence[UserTemplate] = ()) -> dict[str, Any]:
    """What the lists of the editor offer, with their names in the language of the interface;
    the templates of BDStyler, then those of the user, ``user``.
    """
    offered: list[Template | UserTemplate] = [*templates(), *user]
    return {
        "templates": [
            {
                "key": template.key,
                "name": template.name,
                "description": template.description,
                "variants": [{"key": v.key, "name": v.name} for v in template.variants],
                # the file of a template of the user, to share it
                "user": isinstance(template, UserTemplate),
                "file_name": (
                    suggested_file_name(template.name) if isinstance(template, UserTemplate) else ""
                ),
            }
            for template in offered
        ],
        "shapes": [{"key": shape.value, "name": name} for shape, name in _shape_names().items()],
        "orders": [{"key": key, "name": name} for key, name in _order_names().items()],
        "alignments": [{"key": key, "name": name} for key, name in _alignment_names().items()],
        "distributions": [
            {"key": key, "name": name} for key, name in _distribution_names().items()
        ],
        "video_formats": _options(VIDEO_FORMAT),
        # the rates of each video format; ``frame_rates`` stays the 1080 list, as it always was
        "frame_rates": _options(frame_rate_setting(VideoFormat.HD_1080)),
        **{f"frame_rates_{each.value}": _options(frame_rate_setting(each)) for each in VideoFormat},
        "disc_types": _options(DISC_TYPE),
        "video_qualities": _options(VIDEO_QUALITY),
        "subtitle_sizes": _options(SUBTITLE_SIZE),
        "subtitle_colors": _options(SUBTITLE_COLOR),
        "subtitle_outlines": _options(SUBTITLE_OUTLINE),
        "subtitle_margins": _options(SUBTITLE_MARGIN),
        "subtitle_box_options": [
            {"key": key, "name": name} for key, name in SUBTITLE_BOX.options()
        ],
        # for one subtitle track: "" is the disc's (the first entry), then the disc's own values
        "subtitle_track_colors": [
            {"key": option.key, "name": option.name} for option in SUBTITLE_TRACK_COLORS
        ],
        "subtitle_track_sizes": [
            {"key": option.key, "name": option.name} for option in SUBTITLE_TRACK_SIZES
        ],
        "ac3_bit_rates": _options(AC3_BIT_RATE),
        "normalize_loudness_options": [
            {"key": key, "name": name} for key, name in NORMALIZE_LOUDNESS.options()
        ],
        "audio_modes": [
            {"key": option.value.value, "name": option.name, "hint": option.tooltip}
            for option in AUDIO_MODE_OPTIONS
        ],
        "languages": [{"code": code, "two": two} for code, two in LANGUAGES],
        **{key: _named(names) for key, names in _property_names().items()},
    }


def _options(setting: DiscSetting) -> list[dict[str, str]]:
    """The values of a setting of the disc, from the table of the desktop editor."""
    return [{"key": option.key, "name": option.name} for option in setting.options]


def _named(names: Mapping[Any, str]) -> list[dict[str, str]]:
    return [{"key": key.value, "name": name} for key, name in names.items()]


def _property_names() -> dict[str, Mapping[Any, str]]:
    """The values of the properties, with the words of the desktop editor."""
    return {
        "encodings": {
            EncodingMode.AUTO: tr("Automatique (convertir si nécessaire)"),
            EncodingMode.TRANSCODE: tr("Toujours ré-encoder"),
            EncodingMode.REMUX: tr("Copier sans ré-encoder (expérimental)"),
        },
        "deinterlaces": {option.value: option.name for option in DEINTERLACE_OPTIONS},
        "action_kinds": {
            ActionKind.NONE: tr("Aucune action"),
            ActionKind.JUMP_TITLE: tr("Lire un titre"),
            ActionKind.PLAY_TITLES: tr("Lire des titres à la suite"),
            ActionKind.JUMP_MENU: tr("Aller à un menu"),
            ActionKind.PLAY_CHAPTER: tr("Lire à partir d'un chapitre"),
            ActionKind.RESUME: tr("Reprendre la lecture"),
            ActionKind.SET_AUDIO: tr("Choisir la piste audio"),
            ActionKind.SET_SUBTITLE: tr("Choisir les sous-titres"),
        },
        "background_kinds": {
            BackgroundKind.COLOR: tr("Couleur unie"),
            BackgroundKind.IMAGE: tr("Image fixe"),
            BackgroundKind.VIDEO: tr("Vidéo en boucle"),
        },
        "fits": {
            FitMode.COVER: tr("Remplir (rogner)"),
            FitMode.CONTAIN: tr("Contenir"),
            FitMode.STRETCH: tr("Étirer"),
        },
        "aligns": {
            TextAlign.LEFT: tr("Gauche"),
            TextAlign.CENTER: tr("Centré"),
            TextAlign.RIGHT: tr("Droite"),
        },
        "button_states": {
            ButtonState.NORMAL: tr("Normal"),
            ButtonState.SELECTED: tr("Sélectionné"),
            ButtonState.ACTIVATED: tr("Activé"),
        },
        "directions": {
            Direction.UP: tr("Haut"),
            Direction.DOWN: tr("Bas"),
            Direction.LEFT: tr("Gauche"),
            Direction.RIGHT: tr("Droite"),
        },
    }


def _order_names() -> dict[str, str]:
    return {
        "front": tr("Premier plan"),
        "forward": tr("Avancer"),
        "backward": tr("Reculer"),
        "back": tr("Arrière-plan"),
    }


def _alignment_names() -> dict[str, str]:
    return {
        "left": tr("Aligner à gauche"),
        "hcenter": tr("Centrer horizontalement"),
        "right": tr("Aligner à droite"),
        "top": tr("Aligner en haut"),
        "vcenter": tr("Centrer verticalement"),
        "bottom": tr("Aligner en bas"),
    }


def _distribution_names() -> dict[str, str]:
    return {
        "horizontal": tr("Répartir horizontalement"),
        "vertical": tr("Répartir verticalement"),
    }


def _shape_names() -> dict[ShapeKind, str]:
    return {
        ShapeKind.RECTANGLE: tr("Rectangle"),
        ShapeKind.ELLIPSE: tr("Ellipse"),
        ShapeKind.TRIANGLE: tr("Triangle"),
        ShapeKind.DIAMOND: tr("Losange"),
        ShapeKind.PENTAGON: tr("Pentagone"),
        ShapeKind.HEXAGON: tr("Hexagone"),
        ShapeKind.OCTAGON: tr("Octogone"),
        ShapeKind.STAR: tr("Étoile"),
        ShapeKind.HEART: tr("Cœur"),
        ShapeKind.ARROW: tr("Flèche"),
        ShapeKind.CHEVRON: tr("Chevron"),
        ShapeKind.PARALLELOGRAM: tr("Parallélogramme"),
        ShapeKind.CROSS: tr("Croix"),
        ShapeKind.BANNER: tr("Banderole"),
        ShapeKind.SPEECH_BUBBLE: tr("Bulle de dialogue"),
    }


# --------------------------------------------------------------------------- #
# Elements
# --------------------------------------------------------------------------- #
def new_element(
    kind: ElementKind,
    menu: Menu,
    *,
    shape: ShapeKind = ShapeKind.RECTANGLE,
    path: Path | None = None,
    image_size: tuple[int, int] | None = None,
) -> MenuElement:
    """A default element in the middle of the menu, as the desktop editor makes it
    (``gui.operations.new_element``).
    """
    bounds = menu.bounds
    if kind is ElementKind.TEXT:
        return TextElement(
            text=tr("Texte"), font=FontStyle(size=56, bold=True), rect=_centered((640, 100), bounds)
        )
    if kind is ElementKind.IMAGE:
        size = (480, 270)
        if image_size is not None:
            width, height = image_size
            scale = min(1.0, bounds.width / 2 / width, bounds.height / 2 / height)
            size = (max(1, round(width * scale)), max(1, round(height * scale)))
        return ImageElement(path=path, rect=_centered(size, bounds))
    if kind is ElementKind.SHAPE:
        return ShapeElement(
            shape=shape,
            corner_radius=_SHAPE_RADII.get(shape, 0),
            rect=_centered(_SHAPE_SIZES[shape], bounds),
        )
    return Button(
        label=tr("Bouton {number}").format(number=len(menu.buttons()) + 1),
        rect=_centered((400, 90), bounds),
    )


def _centered(size: tuple[int, int], bounds: Rect) -> Rect:
    width, height = size
    x, y = bounds.center
    return Rect(round(x - width / 2), round(y - height / 2), width, height).clamped_into(bounds)


def _free_place(element: MenuElement, menu: Menu) -> Rect:
    """The box of ``element``, shifted step by step while another element is exactly there: the
    box by which the one is placed on that of the other, which is the box that the phone shows,
    or on what a button with its label apart covers.
    """
    rect = element.rect
    taken = {box for other in menu.elements for box in (other.extent, other.footprint())}
    while element.extent_of(rect) in taken:
        further = element.kept_inside(rect.moved(STEP, STEP), menu.bounds)
        if further == rect:
            break
        rect = further
    return rect


def _kept(start: int, length: int, was: int, was_length: int, low: int, high: int) -> int:
    """Where a box ``length`` long that is given at ``start`` along one way of a menu, which goes
    from ``low`` to ``high`` that way, starts once it is kept (:meth:`Editor.op_set_rect`): the
    element was ``was_length`` long from ``was``.

    The box stays where it is given when it is inside the menu, around it when it is longer, or
    no further beyond an edge than the element already went; else it is brought back as far as
    that.
    """
    room = high - length
    first, last = min(low, room), max(low, room)
    return max(min(first, was), min(start, max(last, was + was_length - length)))


def _with_field(obj: Any, parts: Sequence[str], value: Any) -> Any:
    """``obj`` with the field at ``parts`` set, made anew so that its checks run."""
    head, tail = parts[0], parts[1:]
    if tail:
        value = _with_field(getattr(obj, head), tail, value)
    return replace(obj, **{head: value})


def _converted(name: str, value: Any) -> Any:
    """A value from JSON, as the field ``name`` holds it."""
    name = name.removeprefix("text_")  # those of the label of a button are kept as a text's are
    if name == "align":
        return TextAlign(value)
    if name in ("fit", "image_fit"):
        return FitMode(value)
    if name == "shape":
        return ShapeKind(value)
    if name == "kind":
        return BackgroundKind(value)
    if name in ("path", "image_path", "video_path"):
        return Path(value) if value else None
    if name in ("bold", "italic", "visible", "locked", "shadow", "gradient"):
        return bool(value)
    numbers = (
        "size", "border_width", "stroke_width", "corner_radius", "rotation", "thumbnail_time_ms",
        "outline_width", "shadow_dx", "shadow_dy", "shadow_blur", "opacity", "gradient_angle",
    )  # fmt: skip
    if name in numbers:
        return int(value)
    if name == "thumbnail_title_id":
        return str(value) if value else None
    return str(value)


def _read_action(data: Mapping[str, Any]) -> Action:
    stream = data.get("stream_number")
    return Action(
        kind=ActionKind(data["kind"]),
        title_id=data.get("title_id") or None,
        menu_id=data.get("menu_id") or None,
        chapter_number=int(data.get("chapter_number") or 1),
        stream_number=int(stream) if stream else None,
        title_ids=[str(title_id) for title_id in data.get("title_ids") or ()],
        language=data.get("language") or None,
    )


# --------------------------------------------------------------------------- #
# Paths
# --------------------------------------------------------------------------- #
def _is_absolute(path: PurePath) -> bool:
    """Absolute for the phone or for Windows (a path read from a project made there)."""
    return path.as_posix().startswith("/") or PureWindowsPath(path.as_posix()).is_absolute()


def _name(path: PurePath) -> str:
    """The name of the file, whatever the system the path was written on."""
    return PureWindowsPath(path.as_posix()).name


def _image_files(menu: Menu) -> list[Path]:
    """The pictures that a menu needs: those of its image elements and of its buttons."""
    files: list[Path] = []
    for element in menu.elements:
        if isinstance(element, ImageElement) and element.path is not None:
            files.append(element.path)
        elif isinstance(element, Button):
            files.extend(button_pictures.pictures_of(element))
    return files


def _common_tail(a: PurePath, b: PurePath) -> int:
    """Number of parent folders of the same name, going up from the file."""
    left = PureWindowsPath(a.as_posix()).parts[:-1]
    right = PureWindowsPath(b.as_posix()).parts[:-1]
    count = 0
    for first, second in zip(reversed(left), reversed(right), strict=False):
        if first.casefold() != second.casefold():
            break
        count += 1
    return count


def _read_links(file: Path | None) -> dict[str, str]:
    if file is None:
        return {}
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {key: value for key, value in data.items() if isinstance(value, str)}


def _write_atomically(file: Path, text: str) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    temporary = file.with_name(f"{file.name}.tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    os.replace(temporary, file)


# --------------------------------------------------------------------------- #
# States
# --------------------------------------------------------------------------- #
def _title_files(title: Title) -> Iterator[tuple[Path, str]]:
    """The files that the title plays, with their kinds: its video, or the photos and the music
    of its slideshow.
    """
    if title.source_path is not None:
        yield title.source_path, "video"
    if title.slideshow is not None:
        for slide in title.slideshow.slides:
            yield slide.path, "image"
        if title.slideshow.music is not None:
            yield title.slideshow.music, "audio"


def _duration(title: Title) -> int | None:
    return title.duration_ms or None


def _action_state(action: Action) -> dict[str, Any]:
    language = action.language
    return {
        "kind": action.kind.value,
        "title_id": action.title_id,
        "menu_id": action.menu_id,
        "chapter_number": action.chapter_number,
        "stream_number": action.stream_number,
        "title_ids": list(action.title_ids),
        # as the disc names it, which the languages of the lists are written as
        "language": None if language is None else disc_language(language) or language,
    }


def _menu_end_state(menu: Menu, project: Project) -> dict[str, Any] | None:
    """The end of ``menu`` as it is chosen: none for a menu that would show itself, which the disc
    reads as no end.
    """
    ending, main = menu.end_action, project.main_menu()
    if ending is None:
        return None
    shown = ending.menu_id or (main.id if main is not None else None)
    if ending.kind is ActionKind.JUMP_MENU and shown == menu.id:
        return None
    return _action_state(ending)


def _font_state(font: FontStyle) -> dict[str, Any]:
    return {"size": font.size, "bold": font.bold, "italic": font.italic}


def _text(path: Path | None) -> str | None:
    return path.as_posix() if path is not None else None


def _summary(element: MenuElement) -> str:
    """What names an element in the list of those of its menu."""
    if element.name:
        return element.name
    if isinstance(element, TextElement):
        return element.text.strip().split("\n")[0]
    if isinstance(element, Button):
        return element.label
    if isinstance(element, ImageElement):
        return element.path.name if element.path is not None else ""
    return _shape_names()[element.shape]


def _shadow_state(element: TextElement | ShapeElement) -> dict[str, Any]:
    return {
        "shadow": element.shadow,
        "shadow_color": element.shadow_color,
        "shadow_dx": element.shadow_dx,
        "shadow_dy": element.shadow_dy,
        "shadow_blur": element.shadow_blur,
    }


def _element_state(element: MenuElement, lost: set[Path]) -> dict[str, Any]:
    """What the editor shows of an element. Its place is the box by which it is placed in the
    menu (``extent``): the one that a shape turned a quarter turn fills, which
    :meth:`Editor.op_set_rect` takes back.
    """
    box = element.extent
    state: dict[str, Any] = {
        "id": element.id,
        "kind": element.KIND.value,
        "name": element.name,
        "summary": _summary(element),
        "x": box.x,
        "y": box.y,
        "width": box.width,
        "height": box.height,
        "visible": element.visible,
        "locked": element.locked,
    }
    if isinstance(element, TextElement):
        state.update(
            text=element.text,
            font=_font_state(element.font),
            color=element.color,
            align=element.align.value,
            outline_color=element.outline_color,
            outline_width=element.outline_width,
            **_shadow_state(element),
        )
    elif isinstance(element, ImageElement):
        state.update(
            path=_text(element.path),
            fit=element.fit.value,
            missing=element.path is None or element.path in lost,
            opacity=element.opacity,
        )
    elif isinstance(element, ShapeElement):
        state.update(
            shape=element.shape.value,
            fill=element.fill,
            stroke_color=element.stroke_color,
            stroke_width=element.stroke_width,
            corner_radius=element.corner_radius,
            rotation=element.rotation,
            gradient=element.gradient,
            gradient_color=element.gradient_color,
            gradient_angle=element.gradient_angle,
            **_shadow_state(element),
        )
    else:
        style = element.style
        looks = {
            each.value: {
                "fill": style.for_state(each).fill,
                "border_color": style.for_state(each).border_color,
                "border_width": style.for_state(each).border_width,
                "text_color": style.for_state(each).text_color,
                **button_pictures.look_state(style.for_state(each), lost),
            }
            for each in ButtonState
        }
        state.update(
            label=element.label,
            font=_font_state(element.font),
            style={
                "corner_radius": style.corner_radius,
                **{name: getattr(style, name) for name in _LABEL_EFFECTS},
                **button_pictures.style_state(style, lost),
                **looks,
            },
            navigation={way.value: element.navigation.get(way) for way in Direction},
            actions=[_action_state(action) for action in element.actions],
            thumbnail_title_id=element.thumbnail_title_id,
            thumbnail_time=format_timecode(element.thumbnail_time_ms),
            label_box=_label_box(element),
            label_place=_label_place(element),
        )
    return state


def _label_box(button: Button) -> list[int] | None:
    """The box of the label of a video button apart from its picture, on the menu: x, y, width
    and height; ``None`` for a label that is in the button.
    """
    label = button.active_label()
    return None if label is None else [label.x, label.y, label.width, label.height]


def _label_place(button: Button) -> str:
    """Where the label of a button is, for the choice of the phone: ``inside``, a side of the
    picture, or empty for one placed by hand over it.
    """
    label, rect = button.active_label(), button.rect
    if label is None:
        return "inside"
    if label.y >= rect.bottom:
        return "below"
    if label.bottom <= rect.y:
        return "above"
    if label.x >= rect.right:
        return "right"
    return "left" if label.right <= rect.x else ""


def _menu_state(menu: Menu, project: Project, lost: set[Path]) -> dict[str, Any]:
    width, height = menu.size
    background = menu.background
    default = menu.default_button()
    music, length = menu.music, menu.clip_duration_ms
    fades = (0, 0) if music is None else (music.fade_in_ms, music.fade_out_ms)
    return {
        "id": menu.id,
        "name": menu.name,
        "width": width,
        "height": height,
        "burnable": menu.resolution is project.disc.menu_resolution,  # the size of the disc
        "background": {
            "kind": background.kind.value,
            "color": background.color,
            "image": _text(background.image_path),
            "video": _text(background.video_path),
            "fit": background.fit.value,
        },
        "music": _text(music.path) if music is not None else None,
        "moves": menu.moves,
        "clip_duration": 0 if length is None else (length + 500) // 1000,  # s; 0: automatic
        "end_action": _menu_end_state(menu, project),
        "ends": project.end_of_menu(menu) is not None,  # its length counts, moving or not
        # whole seconds, up: a fade is never shown as none
        "fade_in": math.ceil(fades[0] / 1000),
        "fade_out": math.ceil(fades[1] / 1000),
        "default_button_id": menu.default_button_id,
        "shown_default_id": default.id if default is not None else None,
        # the members of each group of two elements or more: the phone selects a group whole
        "groups": list(groups_of(menu.elements).values()),
        "elements": [_element_state(element, lost) for element in menu.elements],
    }


def _audio_state(
    title: Title, normalize: bool = False, avchd: bool = False
) -> list[dict[str, Any]]:
    """The audio tracks of a title: as the table of the desktop panel shows each one, with what
    the disc does with its sound (``mode``), what it becomes (``becomes``: the text of the "On
    the disc" column, in full — ``audio_chain.describe``, where the narrow desktop table
    abbreviates it and keeps the rest in a tooltip; empty for a track that is not burned) and,
    when the original sound was asked for and cannot be kept, why (``why``). ``normalize``: the
    volume of the disc is set (``disc.normalize_loudness``), so an AC-3 that would be copied is
    encoded again, as the plan, and the Disc writer on the phone, do it. ``avchd``: the disc is a
    DVD, which takes no DTS.
    """
    streams = {stream.index: stream for stream in title.media.audio} if title.media else {}
    tracks = []
    for track, number in zip(title.audio_tracks, numbering(title.audio_tracks), strict=True):
        becomes, why = "", ""
        if number is not None and number > MAX_AUDIO_TRACKS:  # as the desktop panel says
            number, becomes = None, tr("ignorée")
            why = tr("Un titre du disque a au plus {count} pistes audio.").format(
                count=MAX_AUDIO_TRACKS
            )
        elif track.enabled:
            stream = streams.get(track.stream_index)
            decision = audio_decision(
                stream,
                track.language,
                track.stream_index,
                track.audio_mode,
                normalize=normalize,
                avchd=avchd,
            )
            becomes, why = describe(decision.plan, decision.reencoded), decision.reason or ""
        tracks.append(
            {
                "stream_index": track.stream_index,
                "enabled": track.enabled,
                "language": track.language,
                "label": track.label,
                "number": number,
                "mode": track.audio_mode.value,
                "becomes": becomes,
                "why": why,
            }
        )
    return tracks


def _title_state(title: Title, project: Project, lost: set[Path]) -> dict[str, Any]:
    avchd = project.disc.disc_type.avchd
    symbol, status = media_import.title_status(
        title, project.disc.frame_rate, project.disc.video_format, avchd
    )
    return {
        "id": title.id,
        "name": title.name,
        "path": _text(title.source_path),
        "file": title.source_path.name if title.source_path is not None else "",
        "slideshow": title.slideshow is not None,
        "missing": any(path in lost for path, _ in _title_files(title)),
        "symbol": symbol,
        "status": status,
        "details": media_import.describe_title(
            title,
            project.disc.frame_rate,
            project.disc.video_format,
            project.disc.normalize_loudness,
            avchd,
        ),
        "duration_ms": _duration(title) or 0,
        "encoding": title.encoding.value,
        "deinterlace": title.deinterlace.value,
        "end_action": _action_state(title.end_action),
        "popup": _menu_state(title.popup, project, lost) if title.popup is not None else None,
        "chapters": [
            {"time": format_timecode(chapter.time_ms), "name": chapter.name}
            for chapter in title.sorted_chapters()
        ],
        "source_chapters": len(title.media.chapters) if title.media is not None else 0,
        **chapter_menus.state(project, title.id),
        "audio": _audio_state(title, project.disc.normalize_loudness, avchd),
        "subtitles": [
            _subtitle_state(track, number, title, project)
            for track, number in zip(
                title.subtitle_tracks, _subtitle_numbers(title, project), strict=True
            )
        ],
    }


def _subtitle_numbers(title: Title, project: Project) -> list[int | None]:
    """The number of each subtitle track on the disc, which the buttons ask for: a checked track
    that the disc cannot take is not on it, and those after it have one less.
    """
    frame = project.disc.video_format.size
    numbers: list[int | None] = []
    count = 0
    for track in title.subtitle_tracks:
        burned = track.enabled and subtitle_source_for(track, title.media, frame) is not None
        count += burned
        numbers.append(count if burned else None)
    return numbers


def _subtitle_state(
    track: SubtitleTrack, number: int | None, title: Title, project: Project
) -> dict[str, Any]:
    """What the screens show of one subtitle track of a title (``number``: on the disc)."""
    source = subtitle_source_for(track, title.media, project.disc.video_format.size)
    return {
        "enabled": track.enabled,
        "language": track.language,
        "label": track.label,
        "default": track.default,
        "file": track.is_file,
        "number": number,
        # the look of its own ("" is the disc's), and whether it can have one: only a track that
        # is drawn from a text can (a copied PGS track and a converted DVD or DVB track keep
        # their pictures)
        "color": "" if track.color is None else track.color.value,
        "size": "" if track.size is None else track.size.value,
        "drawn": source in (SubtitleSource.FILE, SubtitleSource.TEXT),
        # the time shift of the track (whole milliseconds), and whether it has one to set: any
        # track that goes to the disc can be shifted, a copied one too
        "offset_ms": track.offset_ms,
        "on_disc": source is not None,
        # the forced flag (EXPERIMENTAL), and whether the track can have it: a track that is drawn
        # or converted can; a copied PGS track keeps the flags of its own pictures
        "forced": track.forced,
        "forceable": source in FORCEABLE_SOURCES,
        # keeping the colors and the places of an ASS or SSA track (EXPERIMENTAL), and whether the
        # track has any to keep: a track that is drawn from an ASS or SSA file or stream
        "keep_styles": track.keep_styles,
        "styled": source in (SubtitleSource.FILE, SubtitleSource.TEXT)
        and subtitle_styled(track, title.media),
    }


def _variants(coloring: Coloring | None) -> list[dict[str, Any]]:
    """The color variants of the template of the project, if it follows one."""
    if coloring is None:
        return []
    names: dict[str, str] = {}
    with contextlib.suppress(KeyError):  # a template of the user's, unknown here
        names = {each.key: each.name for each in get_template(coloring.template).variants}
    return [
        {
            "key": key,
            "name": names.get(key, key),
            "current": all(slot.current == slot.colors[index] for slot in coloring.slots),
        }
        for index, key in enumerate(coloring.variants)
    ]
