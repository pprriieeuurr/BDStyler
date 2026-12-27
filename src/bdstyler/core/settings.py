"""BDStyler preferences: ffmpeg folder, language, appearance (dark, light or the system's), main
color and title bar of the interface, recent projects, the folder proposed for the compiled discs
and whether an ISO image is made of them, the burner, the speed and the ejection of the last burn,
the step of the grid of the menu editor, and the interface chosen in BDStyler 1.x (JSON file, no
Qt).

The ``settings.json`` file lives in the user's configuration folder (:func:`config_dir`);
the ``BDSTYLER_CONFIG_DIR`` variable replaces it (portable installation, trials). A missing,
unreadable or partly invalid file never blocks startup: whatever cannot be read takes its
default value back. Writing is atomic, like that of projects.

The ffmpeg folder applies to the whole process (:func:`bdstyler.encoders.tools.use_tools_dir`):
video analysis, encoding, and the calls of ``bdmvkit``.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import sys
import tempfile
from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TypeGuard

from bdstyler.encoders.tools import TOOLS, ToolInfo, inspect_tool, locate_tools_dir, use_tools_dir
from bdstyler.i18n import tr

__all__ = [
    "ACCENT_COLORS",
    "APPEARANCES",
    "DEFAULT_ACCENT",
    "DEFAULT_APPEARANCE",
    "DEFAULT_GRID_STEP",
    "GRID_STEPS",
    "INTERFACES",
    "LEGACY_INTERFACE",
    "MODERN_INTERFACE",
    "RECENT_LIMIT",
    "Settings",
    "SettingsStore",
    "ToolInfo",
    "config_dir",
    "forget_project",
    "inspect_tools",
    "locate_tools_dir",
    "read_settings",
    "remember_project",
    "settings_file",
    "write_settings",
]

FORMAT_ID = "bdstyler-settings"
#: Number of recent projects kept.
RECENT_LIMIT = 10
#: The interfaces of BDStyler 1.x: the modern one (a ribbon, like office suites) and the classic
#: one, "legacy" (menu bar, toolbars, side panels). BDStyler 2.0 has a single interface, but 1.x
#: installations share the preferences: their choice is read and written back.
MODERN_INTERFACE = "modern"
LEGACY_INTERFACE = "legacy"
INTERFACES = (MODERN_INTERFACE, LEGACY_INTERFACE)
#: The main colors of the interface offered by name, each with its color; one of one's own is
#: written as "#rrggbb".
ACCENT_COLORS = {
    "blue": "#2563eb",
    "teal": "#0f766e",
    "green": "#217346",
    "purple": "#7c3aed",
    "pink": "#be185d",
    "red": "#c42b1c",
    "orange": "#c2410c",
    "graphite": "#475569",
}
DEFAULT_ACCENT = "blue"
#: How the interface looks: dark (the concept drawings), light, or as the system is, and as it
#: becomes when the system changes ("system"). It is the system's until the user chooses (dark
#: until 2.0.0b3): where the system does not say, dark, as the interface always was.
APPEARANCES = ("dark", "light", "system")
DEFAULT_APPEARANCE = "system"
#: The steps of the grid of the menu editor that can be chosen, in pixels of the menu, and the one
#: that is used until another is chosen.
GRID_STEPS = (5, 10, 20, 40)
DEFAULT_GRID_STEP = 10
_HEX_COLOR = re.compile(r"#[0-9a-fA-F]{6}")


@dataclass(slots=True)
class Settings:
    """The user's preferences."""

    #: Folder of ffmpeg and ffprobe; ``None``: those of the PATH.
    tools_dir: Path | None = None
    #: Interface language (``"en"``, ``"fr"``…); ``None``: the system's
    #: (:func:`bdstyler.i18n.choose_language`). Taken into account at startup.
    language: str | None = None
    #: Projects recently opened or saved, the most recent first.
    recent_projects: list[Path] = field(default_factory=list)
    #: Interface chosen in BDStyler 1.x, one of :data:`INTERFACES`, or ``None``: kept as read.
    interface: str | None = None
    #: Main color of the interface, a name of :data:`ACCENT_COLORS` or "#rrggbb"; ``None``:
    #: :data:`DEFAULT_ACCENT`.
    accent: str | None = None
    #: Dark or light interface, or that of the system: one of :data:`APPEARANCES`; ``None``:
    #: :data:`DEFAULT_APPEARANCE`, the system's.
    appearance: str | None = None
    #: Keep the title bar of the system instead of the one BDStyler draws (on Windows; other
    #: systems always keep theirs). Taken into account at startup.
    system_title_bar: bool = False
    #: The folder proposed for the compiled discs, a complete path; ``None``: next to the project
    #: (else in the videos folder). Kept while it cannot be reached (a drive that is unplugged):
    #: nothing is proposed in it meanwhile (:func:`~bdstyler.gui.compile_dialog.
    #: default_output_base`).
    output_dir: Path | None = None
    #: "Also create an ISO image", as the person chose it last, in the "Compile disc" dialog or in
    #: the preferences.
    compile_iso: bool = True
    #: The list of the names of the videos (:mod:`bdstyler.core.title_names`), a complete path,
    #: and whether a project made from a template takes its names from it. The path is kept while
    #: the list is not used.
    names_file: Path | None = None
    use_names_file: bool = False
    #: The burner of the last burn, as :attr:`bdstyler.burn.Drive.key` names it (its location,
    #: else its name); ``None``: none yet. The burn window reads it; the command line only when
    #: asked (``burn --saved-settings``), so that a script does the same thing every time.
    burn_drive: str | None = None
    #: The speed wished for the last burn, in thousands of bytes per second; ``None``: the
    #: automatic one. The wish is kept even when a disc does not offer that speed.
    burn_speed: int | None = None
    #: Open the tray at the end of a burn. Whether the burn is checked afterwards is NOT kept:
    #: a write-once disc is proven good by that check alone, so every burn starts with it asked.
    burn_eject: bool = True
    #: Step of the grid of the menu editor, one of :data:`GRID_STEPS`: what dragged elements snap
    #: to where no other element is near, and the lines of the grid shown. It is a preference of
    #: the person, not of the project: it changes nothing on the disc.
    grid_step: int = DEFAULT_GRID_STEP

    def chosen_accent(self) -> str:
        """The main color of the interface: the one chosen, or the default one."""
        return self.accent or DEFAULT_ACCENT

    def chosen_appearance(self) -> str:
        """Dark, light or the system's: the one chosen, or the system's."""
        return self.appearance or DEFAULT_APPEARANCE


def _is_accent(value: object) -> bool:
    return isinstance(value, str) and (
        value in ACCENT_COLORS or _HEX_COLOR.fullmatch(value) is not None
    )


def _is_speed(value: object) -> bool:
    """A burning speed: a whole number of thousands of bytes per second above zero (``True`` is
    an ``int`` for Python, not a speed)."""
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _complete_path(value: object) -> Path | None:
    """``value`` as a path if it is a complete one (a relative one would mean another folder at
    each run), else ``None``.
    """
    if not isinstance(value, str) or not value:
        return None
    path = Path(value)
    return path if path.is_absolute() else None


def _is_grid_step(value: object) -> TypeGuard[int]:
    """A step of the grid: one of :data:`GRID_STEPS` as a whole number (neither ``True``, which
    is 1 for Python, nor ``20.0``)."""
    return isinstance(value, int) and not isinstance(value, bool) and value in GRID_STEPS


def config_dir(environ: Mapping[str, str] | None = None, platform: str = sys.platform) -> Path:
    """BDStyler's configuration folder for this system."""
    env = os.environ if environ is None else environ
    override = env.get("BDSTYLER_CONFIG_DIR")
    if override:
        return Path(override)
    if platform == "win32":
        appdata = env.get("APPDATA")
        return (Path(appdata) if appdata else Path.home() / "AppData" / "Roaming") / "BDStyler"
    if platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "BDStyler"
    xdg = env.get("XDG_CONFIG_HOME")
    return (Path(xdg) if xdg else Path.home() / ".config") / "bdstyler"


def settings_file(environ: Mapping[str, str] | None = None) -> Path:
    return config_dir(environ) / "settings.json"


def read_settings(path: Path) -> Settings:
    """Preferences read from ``path``; whatever is missing or unreadable takes its default value."""
    try:
        data: Any = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        # ValueError: not UTF-8, not JSON, or an integer that Python refuses to read (thousands
        # of digits); RecursionError: brackets nested by the thousand. The application starts
        # all the same, with its defaults.
        return Settings()
    if not isinstance(data, dict) or data.get("format") != FORMAT_ID:
        return Settings()
    tools = data.get("tools_dir")
    language = data.get("language")
    recent = data.get("recent_projects")
    interface = data.get("interface")
    accent = data.get("accent")
    appearance = data.get("appearance")
    system_title_bar = data.get("system_title_bar")
    compile_iso = data.get("compile_iso")
    use_names_file = data.get("use_names_file")
    burn_drive = data.get("burn_drive")
    burn_speed = data.get("burn_speed")
    burn_eject = data.get("burn_eject")
    grid_step = data.get("grid_step")
    settings = Settings(
        tools_dir=Path(tools) if isinstance(tools, str) and tools else None,
        language=(language.strip() or None) if isinstance(language, str) else None,
        interface=interface if interface in INTERFACES else None,
        accent=accent if _is_accent(accent) else None,
        appearance=appearance if appearance in APPEARANCES else None,
        system_title_bar=system_title_bar if isinstance(system_title_bar, bool) else False,
        output_dir=_complete_path(data.get("output_dir")),
        compile_iso=compile_iso if isinstance(compile_iso, bool) else True,
        names_file=_complete_path(data.get("names_file")),
        use_names_file=use_names_file if isinstance(use_names_file, bool) else False,
        burn_drive=(burn_drive.strip() or None) if isinstance(burn_drive, str) else None,
        burn_speed=burn_speed if _is_speed(burn_speed) else None,
        burn_eject=burn_eject if isinstance(burn_eject, bool) else True,
        grid_step=grid_step if _is_grid_step(grid_step) else DEFAULT_GRID_STEP,
    )
    if isinstance(recent, list):
        for item in recent:
            if isinstance(item, str) and item and len(settings.recent_projects) < RECENT_LIMIT:
                remember_project(settings, Path(item), first=False)
    return settings


def write_settings(settings: Settings, path: Path) -> None:
    """Writes the preferences atomically; ``OSError`` if that is impossible."""
    data = {
        "format": FORMAT_ID,
        "version": 1,
        "tools_dir": str(settings.tools_dir) if settings.tools_dir is not None else None,
        "language": settings.language,
        "recent_projects": [str(project) for project in settings.recent_projects],
        "interface": settings.interface,
        "accent": settings.accent,
        "appearance": settings.appearance,
        "system_title_bar": settings.system_title_bar,
        "output_dir": str(settings.output_dir) if settings.output_dir is not None else None,
        "compile_iso": settings.compile_iso,
        "names_file": str(settings.names_file) if settings.names_file is not None else None,
        "use_names_file": settings.use_names_file,
        "burn_drive": settings.burn_drive,
        "burn_speed": settings.burn_speed,
        "burn_eject": settings.burn_eject,
        "grid_step": settings.grid_step,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f"{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        os.replace(tmp_name, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp_name)
        raise


def remember_project(settings: Settings, project: Path, *, first: bool = True) -> None:
    """Adds ``project`` to the recent ones (at the top, or at the end if ``first`` is false), no
    duplicates.
    """
    project = Path(os.path.abspath(project))
    forget_project(settings, project)
    if first:
        settings.recent_projects.insert(0, project)
    else:
        settings.recent_projects.append(project)
    del settings.recent_projects[RECENT_LIMIT:]


def forget_project(settings: Settings, project: Path) -> None:
    """Removes ``project`` from the recent ones (case ignored where the system ignores it)."""
    key = _key(project)
    settings.recent_projects[:] = [p for p in settings.recent_projects if _key(p) != key]


def inspect_tools(tools_dir: Path | None) -> list[ToolInfo]:
    """ffmpeg and ffprobe as BDStyler would use them with ``tools_dir`` (runs the tools)."""
    return [inspect_tool(name, tools_dir) for name in TOOLS]


def _key(path: Path) -> str:
    return os.path.normcase(os.path.abspath(path))


class SettingsStore:
    """Preferences in memory, written back to their file at each change.

    ``path`` set to ``None``: nothing is read or written (trials, window without persistence).
    The methods that modify return the write error message, or ``None``: a preference that was
    not saved still applies for the session.
    """

    def __init__(
        self, path: Path | None = None, *, environ: MutableMapping[str, str] | None = None
    ) -> None:
        self.path = path
        self._environ = environ
        self.settings = read_settings(path) if path is not None else Settings()

    @classmethod
    def default(cls) -> SettingsStore:
        """The user's preferences, in their configuration folder."""
        return cls(settings_file())

    def apply(self) -> None:
        """Applies the ffmpeg folder (at startup)."""
        use_tools_dir(self.settings.tools_dir, self._environ)

    def set_tools_dir(self, tools_dir: Path | None) -> str | None:
        self.settings.tools_dir = tools_dir
        self.apply()
        return self._save()

    def set_language(self, language: str | None) -> str | None:
        """Interface language (``None``: the system's), effective at the next startup."""
        self.settings.language = language
        return self._save()

    def set_accent(self, accent: str | None) -> str | None:
        """Main color of the interface (:data:`ACCENT_COLORS` or "#rrggbb"); ``None``: the
        default one.
        """
        if accent is not None and not _is_accent(accent):
            raise ValueError(f"unknown accent color: {accent!r}")
        self.settings.accent = accent
        return self._save()

    def set_appearance(self, appearance: str | None) -> str | None:
        """Dark, light or the system's interface (:data:`APPEARANCES`); ``None``: the default
        one, the system's.
        """
        if appearance is not None and appearance not in APPEARANCES:
            raise ValueError(f"unknown appearance: {appearance!r}")
        self.settings.appearance = appearance
        return self._save()

    def set_system_title_bar(self, system_title_bar: bool) -> str | None:
        """Whether windows keep the title bar of the system, effective at the next startup."""
        self.settings.system_title_bar = system_title_bar
        return self._save()

    def set_output_dir(self, folder: Path | None) -> str | None:
        """The folder proposed for the compiled discs, a complete path; ``None``: next to the
        project. Nothing is written when it does not change.
        """
        if folder is not None and not folder.is_absolute():
            raise ValueError(f"a complete path is expected: {folder}")
        if folder == self.settings.output_dir:
            return None
        self.settings.output_dir = folder
        return self._save()

    def set_compile_iso(self, compile_iso: bool) -> str | None:
        """Whether an ISO image is made of the compiled discs unless said otherwise; nothing is
        written when it does not change.
        """
        if compile_iso == self.settings.compile_iso:
            return None
        self.settings.compile_iso = compile_iso
        return self._save()

    def set_names_file(self, path: Path | None, use: bool) -> str | None:
        """The list of the names of the videos, a complete path or ``None``, and whether a project
        made from a template takes its names from it. Nothing is written when nothing changes.
        """
        if path is not None and not path.is_absolute():
            raise ValueError(f"a complete path is expected: {path}")
        use = use and path is not None
        if (path, use) == (self.settings.names_file, self.settings.use_names_file):
            return None
        self.settings.names_file = path
        self.settings.use_names_file = use
        return self._save()

    def set_burn_choices(self, drive: str | None, speed: int | None, eject: bool) -> str | None:
        """What the burn window finds again at the next burn: the burner (``drive``, as
        :attr:`bdstyler.burn.Drive.key` names it), the speed wished (``None``: automatic) and
        whether the tray opens at the end. Nothing is written when nothing changes.
        """
        drive = (drive.strip() or None) if drive is not None else None
        if speed is not None and not _is_speed(speed):
            raise ValueError(f"unknown burn speed: {speed!r}")
        settings = self.settings
        if (drive, speed, eject) == (settings.burn_drive, settings.burn_speed, settings.burn_eject):
            return None
        settings.burn_drive, settings.burn_speed, settings.burn_eject = drive, speed, eject
        return self._save()

    def set_grid_step(self, step: int) -> str | None:
        """Step of the grid of the menu editor, one of :data:`GRID_STEPS`; nothing is written
        when it does not change.
        """
        if not _is_grid_step(step):
            raise ValueError(f"unknown grid step: {step!r}")
        if step == self.settings.grid_step:
            return None
        self.settings.grid_step = step
        return self._save()

    def remember(self, project: Path) -> str | None:
        remember_project(self.settings, project)
        return self._save()

    def forget(self, project: Path) -> str | None:
        forget_project(self.settings, project)
        return self._save()

    def clear_recent(self) -> str | None:
        self.settings.recent_projects.clear()
        return self._save()

    def _save(self) -> str | None:
        if self.path is None:
            return None
        try:
            write_settings(self.settings, self.path)
        except OSError as exc:
            return tr("Préférences non enregistrées ({path}) : {error}").format(
                path=self.path, error=exc.strerror or exc
            )
        return None
