"""Burning a disc image with the burning program of the system: the other way.

BDStyler burns a BD-R or a BD-RE itself (:mod:`.engine`). What it does not burn — another kind
of disc, a drive on a system where its engine has no way to the drives — and whoever prefers the
program they know can hand the image to the burning program of the system, which shows the
drive, the progress and the check of the disc in its own window.

* **Windows**: the disc image burner of Windows (``isoburn.exe``, the one behind "Burn disc
  image" in the Explorer), opened on the image. The drive is chosen and "Burn" is clicked
  there; without a burner, its window says so.
* **Linux**: Brasero, K3b or Xfburn — the one of the desktop first —, opened on the image in
  their "burn an image" dialog.
* **macOS**: ``hdiutil burn``, shown in a Terminal window through a small script. It asks
  nothing and burns as soon as a disc is in the drive: :attr:`BurnTool.starts_at_once` says so,
  for the caller to ask first.

BDStyler starts the program and does not follow it (:func:`start_burn` returns at once): the
burn goes on when BDStyler is closed, and a Ctrl+C in the terminal of ``bdstyler-cli`` does not
reach it — an interrupted burn loses the disc.

A packaged BDStyler runs with its own libraries ahead of those of the system (PyInstaller:
``LD_LIBRARY_PATH``, ``QT_PLUGIN_PATH``…). A program of the system that inherited them — K3b is
a Qt program too — would load libraries that are not its own: :func:`system_environment` gives
it the environment without them. They are also taken off the process itself, for every other
program: the path of the libraries as it starts (:func:`restore_library_path`, ffmpeg first),
those of Qt once the window has its application (:func:`restore_qt_paths`, the file manager and
the browser).

The commands are built in a pure way, and the tests replace the search of the programs and
their start: nothing here needs a drive. No Qt import.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
from collections.abc import Callable, Mapping, MutableMapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from bdstyler.i18n import tr, tr_noop

from .job import BurnError

__all__ = [
    "BurnError",
    "BurnTool",
    "Spawn",
    "Which",
    "burn_command",
    "find_burn_tool",
    "handed_over",
    "missing_tool_hint",
    "restore_library_path",
    "restore_qt_paths",
    "start_burn",
    "system_environment",
    "terminal_script",
]

#: Starts a program with its arguments and its environment, without waiting for it.
Spawn = Callable[[Sequence[str], Mapping[str, str]], None]
#: Full path of a program of the PATH, or ``None`` (``shutil.which``).
Which = Callable[[str], str | None]

#: Stands for the path of the image in the arguments of a tool.
_IMAGE = "{image}"
#: Burning programs of the Linux desktops: executable, name, arguments, desktop they belong to
#: (as ``XDG_CURRENT_DESKTOP`` names it). All three open a dialog and wait for the user.
_LINUX_TOOLS: tuple[tuple[str, str, tuple[str, ...], str], ...] = (
    ("brasero", "Brasero", ("--image=" + _IMAGE,), "GNOME"),
    ("k3b", "K3b", ("--image", _IMAGE), "KDE"),
    ("xfburn", "Xfburn", ("--burn-image=" + _IMAGE,), "XFCE"),
)
#: Lists of folders that a packaged BDStyler changes for itself.
_SEARCH_PATHS = (
    "LD_LIBRARY_PATH",
    "LIBPATH",
    "DYLD_LIBRARY_PATH",
    "QT_PLUGIN_PATH",
    "QML2_IMPORT_PATH",
    "PATH",
)
#: On Windows, its own group: a Ctrl+C in the console of BDStyler is not for the burner.
_CREATION_FLAGS = (
    getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if sys.platform == "win32" else 0
)

_WINDOW_ADVICE = tr_noop(
    "Dans sa fenêtre, choisissez le graveur, demandez la vérification du disque si elle est "
    "proposée, puis lancez la gravure."
)
_WINDOWS_ADVICE = tr_noop(
    "Dans sa fenêtre, choisissez le graveur, cochez « Vérifier le disque après la gravure », "
    "puis cliquez sur « Graver »."
)
_TERMINAL_ADVICE = tr_noop(
    "Suivez la gravure dans la fenêtre du Terminal : hdiutil demande un disque, le grave, puis "
    "le vérifie."
)


@dataclass(frozen=True, slots=True)
class BurnTool:
    """A program of the system that burns a disc image."""

    #: Its name, as the user knows it.
    name: str
    #: The program to start.
    program: Path
    #: Its arguments; ``{image}`` stands for the path of the image.
    arguments: tuple[str, ...]
    #: It asks nothing and burns as soon as a disc is in the drive: ask before starting it.
    starts_at_once: bool = False
    #: The program that shows a script in a terminal window (``open`` of macOS), for a tool
    #: that has no window of its own; ``None``: the tool is started directly.
    terminal: Path | None = None
    #: What to do once it is open (source text: translate it when it is displayed).
    advice: str = _WINDOW_ADVICE


def _which(name: str) -> str | None:
    return shutil.which(name)


def find_burn_tool(
    *,
    platform: str = sys.platform,
    environ: Mapping[str, str] | None = None,
    which: Which = _which,
) -> BurnTool | None:
    """The burning program of this system, or ``None`` when there is none that BDStyler knows.

    A tool that is found says nothing of the drive: without a burner, the tool itself says so.
    """
    env = os.environ if environ is None else environ
    if platform == "win32":
        root = env.get("SystemRoot") or env.get("SYSTEMROOT") or r"C:\Windows"
        program = Path(root) / "System32" / "isoburn.exe"
        if not program.is_file():
            return None
        return BurnTool(
            tr("Graveur d'image disque Windows"), program, (_IMAGE,), advice=_WINDOWS_ADVICE
        )
    if platform == "darwin":
        hdiutil, opener = which("hdiutil"), which("open")
        if hdiutil is None or opener is None:
            return None
        return BurnTool(
            "hdiutil",
            Path(hdiutil),
            ("burn", _IMAGE),
            starts_at_once=True,
            terminal=Path(opener),
            advice=_TERMINAL_ADVICE,
        )
    if platform.startswith(("linux", "freebsd", "openbsd", "netbsd")):
        desktops = env.get("XDG_CURRENT_DESKTOP", "").upper().split(":")
        # the tool of the desktop first, then the others in their order
        for program_name, name, arguments, _desktop in sorted(
            _LINUX_TOOLS, key=lambda tool: tool[3] not in desktops
        ):
            found = which(program_name)
            if found is not None:
                return BurnTool(name, Path(found), arguments)
    return None


def missing_tool_hint(platform: str = sys.platform) -> str:
    """What to do when :func:`find_burn_tool` finds nothing."""
    if platform.startswith(("linux", "freebsd", "openbsd", "netbsd")):
        return tr(
            "Aucun logiciel de gravure connu n'est installé : installez Brasero, K3b ou Xfburn, "
            "ou gravez l'image avec un autre logiciel."
        )
    return tr(
        "Aucun outil de gravure n'a été trouvé sur ce système : gravez l'image avec un logiciel "
        "de gravure."
    )


def handed_over(tool: BurnTool) -> str:
    """What to tell the user once ``tool`` is open on the image."""
    return tr("Gravure confiée à « {name} ». {advice}").format(
        name=tool.name, advice=tr(tool.advice)
    )


def burn_command(tool: BurnTool, image: Path) -> list[str]:
    """The command that makes ``tool`` burn ``image``."""
    return [str(tool.program), *(part.replace(_IMAGE, str(image)) for part in tool.arguments)]


def terminal_script(command: Sequence[str], *, done: str, failed: str) -> str:
    """A shell script that runs ``command`` in a terminal window, then says how it ended.

    The script removes its own file first: it serves once. Every word of the command and both
    messages are quoted for the shell, whatever they hold.
    """
    line = shlex.join(command)
    return "\n".join(
        [
            "#!/bin/sh",
            'rm -f -- "$0"',
            f"printf '%s\\n\\n' {shlex.quote(line)}",
            line,
            "status=$?",
            "echo",
            'if [ "$status" -eq 0 ]; then',
            f"    printf '%s\\n' {shlex.quote(done)}",
            "else",
            f"    printf '%s\\n' {shlex.quote(failed)}",
            "fi",
            'exit "$status"',
            "",
        ]
    )


def system_environment(
    environ: Mapping[str, str] | None = None, *, bundle: str | None = None
) -> dict[str, str]:
    """The environment for a program of the system: without the folders of a packaged BDStyler.

    ``bundle``: the folder of BDStyler's own libraries (by default, the one PyInstaller gives a
    packaged application; none when BDStyler runs from its sources, and nothing changes then).
    Each entry of the search paths that is this folder or inside it is removed, and a search
    path left empty is removed with it.
    """
    env = dict(os.environ if environ is None else environ)
    own: str | None = getattr(sys, "_MEIPASS", None) if bundle is None else bundle
    if not own:
        return env
    root = os.path.normcase(os.path.normpath(own))
    for name in _SEARCH_PATHS:
        value = env.get(name)
        if value is None:
            continue
        kept = [entry for entry in value.split(os.pathsep) if not _inside(entry, root)]
        if kept:
            env[name] = os.pathsep.join(kept)
        else:
            del env[name]
    return env


def restore_library_path(
    environ: MutableMapping[str, str] | None = None, *, bundle: str | None = None
) -> None:
    """Takes the folders of a packaged BDStyler off ``LD_LIBRARY_PATH``, for the whole process.

    PyInstaller puts its folder there before the application starts. The loader of this process
    has read the variable already and goes on finding the libraries of BDStyler; every program
    started afterwards would inherit it and load them too. The ffmpeg of a system newer than the
    one BDStyler was built on may then not start at all (``version `GLIBCXX_3.4.32' not found``
    on Ubuntu 24.04). Called first by the application and by ``bdstyler-cli``, so that every
    program they start gets the path of the system: ffmpeg and ffprobe, those that bdmvkit starts
    with no environment of their own included, and what Qt opens. ``bundle`` as for
    :func:`system_environment`.

    A BDStyler started from one of these programs (a project opened from the file manager that
    the window opened) needs the folders again, and PyInstaller would not put them back: it
    takes a process of its own executable for a subprocess of this one, which has them. So
    ``PYINSTALLER_RESET_ENVIRONMENT`` is set when folders are taken off: that BDStyler then
    starts as a first one does.
    """
    env = os.environ if environ is None else environ
    if _give_back(env, "LD_LIBRARY_PATH", bundle=bundle):
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"


def restore_qt_paths(
    environ: MutableMapping[str, str] | None = None, *, bundle: str | None = None
) -> None:
    """Takes the folders of a packaged BDStyler off ``QT_PLUGIN_PATH`` and ``QML2_IMPORT_PATH``,
    for the whole process.

    PyInstaller points them inside the application as it starts, and every program started
    afterwards would inherit them. A Qt program of the system (a file manager, a browser) would
    then look for its plugins among BDStyler's first, made for another build of Qt, and might
    not start. Call it only once the ``QApplication`` exists: Qt has read the folders by then
    and keeps them. ``environ`` and ``bundle`` as for :func:`restore_library_path`.
    """
    env = os.environ if environ is None else environ
    for name in ("QT_PLUGIN_PATH", "QML2_IMPORT_PATH"):
        _give_back(env, name, bundle=bundle)


def _give_back(env: MutableMapping[str, str], name: str, *, bundle: str | None) -> bool:
    """Gives ``name`` in ``env`` the value that a program of the system gets
    (:func:`system_environment`); ``True`` if that changed it.
    """
    value = system_environment(env, bundle=bundle).get(name)
    if value == env.get(name):
        return False
    if value is None:
        del env[name]
    else:
        env[name] = value
    return True


def _inside(entry: str, root: str) -> bool:
    path = os.path.normcase(os.path.normpath(entry)) if entry else ""
    return path == root or path.startswith(root + os.sep)


def start_burn(
    tool: BurnTool,
    image: Path,
    *,
    spawn: Spawn | None = None,
    environ: Mapping[str, str] | None = None,
    script_dir: Path | None = None,
) -> None:
    """Opens ``tool`` on ``image`` and returns at once: the burn is followed in its window.

    ``spawn`` starts the program (the tests replace it); ``script_dir``: where the script of a
    tool shown in a terminal is written (by default, the temporary folder).
    Raises :class:`BurnError` if the image is not a file or if the program does not start.
    """
    if not image.is_file():
        raise BurnError(tr("L'image « {path} » est introuvable.").format(path=image))
    command = burn_command(tool, Path(os.path.abspath(image)))
    try:
        if tool.terminal is not None:
            command = [str(tool.terminal), str(_write_script(command, script_dir))]
        (spawn or _spawn)(command, system_environment(environ))
    except OSError as exc:
        raise BurnError(
            tr("Impossible de lancer « {name} » : {error}").format(
                name=tool.name, error=exc.strerror or exc
            )
        ) from exc


def _write_script(command: Sequence[str], folder: Path | None) -> Path:
    """The script of :func:`terminal_script` in a file that the terminal can run."""
    text = terminal_script(
        command,
        done=tr("Gravure terminée."),
        failed=tr("La gravure a échoué : voyez ce qui est écrit ci-dessus."),
    )
    handle, name = tempfile.mkstemp(prefix="bdstyler-burn-", suffix=".command", dir=folder)
    with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as script:
        script.write(text)
    path = Path(name)
    path.chmod(0o700)
    return path


def _spawn(command: Sequence[str], environ: Mapping[str, str]) -> None:
    """Starts a program that lives its own life: no pipe to BDStyler, its own session."""
    process = subprocess.Popen(
        list(command),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=dict(environ),
        start_new_session=sys.platform != "win32",
        creationflags=_CREATION_FLAGS,
    )
    # nobody waits for the burn, but the program is collected when it ends
    threading.Thread(target=process.wait, name="burn-tool", daemon=True).start()
