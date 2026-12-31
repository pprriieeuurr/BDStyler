"""What the Kotlin code of the Android application calls: each function answers in JSON, but
:func:`editor_picture`, which answers pixels.

The editor keeps one project open (:class:`.editor.Editor`), changed by one call at a time.
"""

from __future__ import annotations

import importlib
import json
import pkgutil
import platform
import threading
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

import bdstyler
from bdstyler import i18n
from bdstyler.encoders.tools import TOOLS, inspect_tool
from bdstyler.models import ButtonState
from bdstyler_android import tools

if TYPE_CHECKING:  # imported when needed, to start faster
    from bdstyler.core.user_templates import TemplateStore

#: Packages that the application needs, all their modules included.
PACKAGES = (
    "bdstyler.models",
    "bdstyler.core",
    "bdstyler.diagnostics",
    "bdstyler.raster",
    "bdstyler_android",
)


#: The storage of the application (``set_up``), where the editor keeps its recovery copies.
_files_dir: Path | None = None
#: The media folders (``set_up``) where the copies of the pictures and musics of the templates of
#: the user go: that of the phone, then, where it cannot be written, one of the application.
_media_dirs: tuple[Path, ...] = ()
#: The project open in the editor, and the pictures of its menus.
_editor: Any = None
_pictures: Any = None
_lock = threading.RLock()


class ProgressListener(Protocol):
    """What the Kotlin code gives to follow a long task (``ProgressListener`` in Kotlin): see
    :data:`.compiling.Report`."""

    def report(self, phase: str, message: str, done: float) -> None: ...


class StopSignal(Protocol):
    """What the Kotlin code gives to stop a long task (``StopSignal`` in Kotlin): asked regularly
    whether the user wants it stopped."""

    def stopRequested(self) -> bool: ...  # named as in Kotlin


def set_up(
    native_library_dir: str,
    files_dir: str,
    languages: str,
    media_dir: str = "",
    own_media_dir: str = "",
) -> str:
    """Prepares this process for the core, once Python has started: ffmpeg and ffprobe of the
    application in the PATH (:func:`.tools.link_tools`, links in ``files_dir/bin``), and the
    language of the messages, the first of ``languages`` (those of the device, in order of
    preference: "fr-FR,en-US") that the core knows. ``media_dir`` and ``own_media_dir``: the media
    folder of the phone and that of the application, for the templates of the user
    (:mod:`.user_templates`).

    Answers ``{"language": ...}``, the language chosen.
    """
    global _files_dir, _media_dirs
    _files_dir = Path(files_dir)
    _media_dirs = tuple(Path(folder) for folder in (media_dir, own_media_dir) if folder)
    tools.link_tools(Path(native_library_dir), Path(files_dir) / "bin")
    tags = [tag for tag in languages.split(",") if tag]
    return json.dumps({"language": i18n.install(i18n.choose_language(None, tags))})


def get_environment_info() -> str:
    """The versions of Python and BDStyler, what stops each package from being imported here
    (``imports``: null if nothing does), and the version of each tool with what is wrong with it
    (``tools``: ``problem`` null if nothing is).
    """
    info = {
        "python": platform.python_version(),
        "bdstyler": bdstyler.__version__,
        "imports": {name: _import_error(name) for name in PACKAGES},
        "tools": {name: _tool(name) for name in TOOLS},
    }
    return json.dumps(info)


def compile_sample_disc(work_dir: str, listener: ProgressListener | None = None) -> str:
    """The sample disc, made in ``work_dir`` (:func:`.sample_disc.compile_sample_disc`)."""
    from bdstyler_android import sample_disc  # here: a module that fails to import fails here

    report = None if listener is None else listener.report
    return json.dumps(sample_disc.compile_sample_disc(Path(work_dir), report))


def get_templates() -> str:
    """The templates that take videos (:func:`.films_disc.template_choices`)."""
    from bdstyler_android import films_disc

    return json.dumps(films_disc.template_choices())


def plan_disc(
    videos: str, template: str, work_dir: str, listener: ProgressListener | None = None
) -> str:
    """The disc of the videos (a JSON list of their paths) with a template, prepared in
    ``work_dir`` (:func:`.films_disc.plan_disc`).
    """
    from bdstyler_android import films_disc

    paths = [Path(path) for path in json.loads(videos)]
    report = None if listener is None else listener.report
    return json.dumps(films_disc.plan_disc(paths, template, Path(work_dir), report))


def compile_disc(
    work_dir: str,
    name: str,
    texts: str,
    output_dir: str,
    draft: bool,
    listener: ProgressListener | None = None,
    stop: StopSignal | None = None,
) -> str:
    """The disc prepared in ``work_dir``, named ``name``, with the ``texts`` of its menus (a JSON
    object: identifier of an element → its text), compiled into an ISO image in ``output_dir``
    (:func:`.films_disc.compile_disc`).
    """
    from bdstyler_android import films_disc

    result = films_disc.compile_disc(
        Path(work_dir),
        name,
        json.loads(texts),
        Path(output_dir),
        None if listener is None else listener.report,
        draft=bool(draft),
        cancel=None if stop is None else lambda: bool(stop.stopRequested()),
    )
    return json.dumps(result)


def compile_project(
    work_dir: str,
    output_dir: str,
    draft: bool,
    listener: ProgressListener | None = None,
    stop: StopSignal | None = None,
) -> str:
    """The project that the editor wrote in ``work_dir`` (:func:`editor_write_copy`), compiled
    into an ISO image in ``output_dir`` (:func:`.films_disc.compile_project`).
    """
    from bdstyler_android import films_disc

    result = films_disc.compile_project(
        Path(work_dir),
        Path(output_dir),
        None if listener is None else listener.report,
        draft=bool(draft),
        cancel=None if stop is None else lambda: bool(stop.stopRequested()),
    )
    return json.dumps(result)


# --------------------------------------------------------------------------- #
# The editor (:mod:`.editor`)
# --------------------------------------------------------------------------- #
def editor_choices() -> str:
    """The lists of the editor: templates (those of BDStyler, then those of the user), shapes,
    disc settings, languages.
    """
    from bdstyler_android import editor

    user = () if _files_dir is None else _templates().templates()
    return json.dumps(editor.choices(user))


def editor_new(template: str, variant: str) -> str:
    """A new project from a template of BDStyler or of the user ("" for ``variant``: its usual
    colors). Answers ``state`` or ``error``.
    """
    from bdstyler.core.user_templates import KEY_PREFIX
    from bdstyler_android import editor

    return _open(
        lambda: editor.Editor.new(
            template,
            variant or None,
            user=_templates(copying=True) if template.startswith(KEY_PREFIX) else None,
            **_places(),
        )
    )


# --------------------------------------------------------------------------- #
# The templates of the user (:mod:`.user_templates`)
# --------------------------------------------------------------------------- #
def editor_template_name() -> str:
    """``name``: the one proposed to make a template of the open project."""
    from bdstyler_android import user_templates

    with _lock:
        return json.dumps({"name": user_templates.suggested_name(_open_editor().project)})


def editor_save_template(name: str, description: str, replace: bool) -> str:
    """Makes a template of the open project (:func:`.user_templates.save`)."""
    from bdstyler_android import user_templates

    with _lock:
        project = _open_editor().project
        return json.dumps(
            user_templates.save(_templates(), project, name, description, bool(replace))
        )


def editor_import_template(source: str) -> str:
    """Adds the template of the file ``source``, a copy of the one chosen
    (:func:`.user_templates.import_file`).
    """
    from bdstyler_android import user_templates

    return json.dumps(user_templates.import_file(_templates(copying=True), Path(source)))


def editor_export_template(key: str, destination: str) -> str:
    """Writes the template ``key`` to ``destination`` (:func:`.user_templates.export`)."""
    from bdstyler_android import user_templates

    return json.dumps(user_templates.export(_templates(), key, Path(destination)))


def editor_rename_template(key: str, name: str, description: str) -> str:
    """Another name and description for the template ``key`` (:func:`.user_templates.rename`)."""
    from bdstyler_android import user_templates

    return json.dumps(user_templates.rename(_templates(), key, name, description))


def editor_delete_template(key: str) -> str:
    """Removes the template ``key`` (:func:`.user_templates.delete`)."""
    from bdstyler_android import user_templates

    return json.dumps(user_templates.delete(_templates(), key))


def editor_open(source: str, file_name: str, folder: str, uri: str) -> str:
    """The project of the file ``source``, a copy of the file at ``uri`` (named ``file_name``,
    in ``folder``, "" if unknown). Answers ``state`` or ``error``.
    """
    from bdstyler_android import editor

    return _open(
        lambda: editor.Editor.open(
            Path(source),
            file_name=file_name,
            uri=uri,
            folder=Path(folder) if folder else None,
            **_places(),
        )
    )


def editor_open_prepared(work_dir: str, name: str, texts: str) -> str:
    """The disc of videos prepared in ``work_dir``, with its name and texts, as a project."""
    from bdstyler_android import editor

    return _open(
        lambda: editor.Editor.prepared(Path(work_dir), name, json.loads(texts), **_places())
    )


def editor_recoverable() -> str:
    """The unsaved changes kept from before: ``session``, ``name``, ``saved_at``."""
    from bdstyler_android import editor

    return json.dumps(editor.recoverable(_state_dir() / "recovery"))


def editor_restore(session: str) -> str:
    """The unsaved changes of ``session``, back in the editor. Answers ``state`` or ``error``."""
    from bdstyler_android import editor

    places = _places()
    return _open(lambda: editor.Editor.restore(places["recovery"], session, links=places["links"]))


def editor_discard(session: str) -> str:
    from bdstyler_android import editor

    editor.discard(_state_dir() / "recovery", session)
    return json.dumps({})


def editor_close() -> str:
    """The editor is closed, its unsaved changes given up."""
    global _editor
    with _lock:
        if _editor is not None:
            _editor.close()
        _editor = None
    return json.dumps({})


def editor_simulate(command: str, argument: str = "") -> str:
    """The disc of the open project tried with the remote control
    (:meth:`.editor.Editor.simulate`): what the player shows.
    """
    with _lock:
        return json.dumps(_open_editor().simulate(command, argument))


def editor_state() -> str:
    """The state of the open project (``{"state": null}`` without one)."""
    with _lock:
        return json.dumps({"state": None if _editor is None else _editor.state()})


def editor_edit(operation: str, arguments: str, merge: str) -> str:
    """Makes a change (``Editor.apply``; ``arguments``: a JSON object). Answers the ``state``,
    the ``result`` of the change and the ``error`` that refused it (null if none).
    """
    with _lock:
        session = _open_editor()
        result, error = None, None
        try:
            result = session.apply(operation, json.loads(arguments), merge)
        except Exception as exc:  # the project is as before: the message is shown
            error = _message(exc)
        return json.dumps({"state": session.state(), "result": result, "error": error})


def editor_undo() -> str:
    with _lock:
        session = _open_editor()
        session.undo()
        return json.dumps({"state": session.state()})


def editor_redo() -> str:
    with _lock:
        session = _open_editor()
        session.redo()
        return json.dumps({"state": session.state()})


def editor_export(target: str, folder: str) -> str:
    """Writes into ``target`` the file to save in ``folder`` ("": unknown); ``error`` if it
    cannot.
    """
    with _lock:
        try:
            _open_editor().export(Path(target), Path(folder) if folder else None)
        except (OSError, ValueError) as exc:
            return json.dumps({"error": _message(exc)})
        return json.dumps({"error": None})


def editor_saved(file_name: str, folder: str, uri: str) -> str:
    """The exported file is saved at ``uri``."""
    with _lock:
        session = _open_editor()
        session.saved(file_name, Path(folder) if folder else None, uri)
        return json.dumps({"state": session.state()})


def editor_pictures(
    menu_id: str, button_state: str, focus: str = "", focus_state: str = "selected"
) -> str:
    """The pictures of the elements of a menu, its buttons in ``button_state`` but the button
    ``focus``, the one that has the keys of a simulation, in ``focus_state``
    (:meth:`.preview.Pictures.of_menu`); their pixels come from :func:`editor_picture`.
    """
    global _pictures
    from bdstyler_android import preview

    with _lock:
        if _pictures is None:
            _pictures = preview.Pictures()
        menu = _open_editor().project.find_menu(menu_id)
        if menu is None:
            return json.dumps({})
        state, focused = ButtonState(button_state), ButtonState(focus_state)
        return json.dumps(_pictures.of_menu(menu, state, focus, focused))


def editor_picture(key: str) -> bytes:
    """The pixels of a picture of :func:`editor_pictures`: premultiplied RGBA, ``b""`` if it
    is forgotten.
    """
    with _lock:
        if _pictures is None:
            return b""
        try:
            return _pictures.pixels(key)
        except KeyError:
            return b""


def editor_check(work_dir: str) -> str:
    """Whether the open project can be compiled here (``Editor.check``)."""
    with _lock:
        try:
            return json.dumps(_open_editor().check(Path(work_dir)))
        except Exception as exc:
            return json.dumps({"errors": [_message(exc)], "warnings": [], "size_bound": None})


def editor_usage() -> str:
    """How full the disc of the open project may get (``Editor.usage``)."""
    with _lock:
        return json.dumps(_open_editor().usage())


def editor_write_copy(work_dir: str) -> str:
    """Writes the open project into ``work_dir`` for :func:`compile_project`; answers its
    ``name``, or the ``error``.
    """
    with _lock:
        try:
            name = _open_editor().write_copy(Path(work_dir))
        except (OSError, ValueError) as exc:
            return json.dumps({"error": _message(exc)})
        return json.dumps({"name": name, "error": None})


def _state_dir() -> Path:
    if _files_dir is None:
        raise RuntimeError("set_up was not called")
    return _files_dir / "editor"


def _templates(*, copying: bool = False) -> TemplateStore:
    """The templates of the user; ``copying``: copies of their files are about to be made."""
    from bdstyler_android import user_templates

    if _files_dir is None:
        raise RuntimeError("set_up was not called")
    return user_templates.store(_files_dir, _media_dirs, copying=copying)


def _places() -> dict[str, Path]:
    folder = _state_dir()
    return {"recovery": folder / "recovery", "links": folder / "links.json"}


def _open(make: Callable[[], Any]) -> str:
    """Opens the project that ``make`` makes, in place of the open one."""
    global _editor
    with _lock:
        try:
            session = make()
        except Exception as exc:  # a file that is no project, or cannot be read
            return json.dumps({"state": None, "error": _message(exc)})
        _editor = session
        return json.dumps({"state": session.state(), "error": None})


def _open_editor() -> Any:
    if _editor is None:
        raise RuntimeError("no project is open")
    return _editor


def _message(exc: BaseException) -> str:
    """What an error says to the user."""
    text = str(exc)
    return text if text and not isinstance(exc, KeyError) else f"{type(exc).__name__}: {text}"


def _import_error(package: str) -> str | None:
    try:
        path = importlib.import_module(package).__path__
        for module in pkgutil.iter_modules(path, f"{package}."):
            importlib.import_module(module.name)
    except Exception as exc:
        return f"{type(exc).__name__}: {exc}"
    return None


def _tool(name: str) -> dict[str, str | None]:
    info = inspect_tool(name, tools.linked_dir())  # the links of set_up, then the system PATH
    return {"version": info.version, "problem": info.problem}
