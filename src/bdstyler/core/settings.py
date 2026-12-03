"""Préférences de BDStyler : dossier de ffmpeg, langue, projets récents (fichier JSON, sans Qt).

Le fichier ``settings.json`` vit dans le dossier de configuration de l'utilisateur
(:func:`config_dir`) ; la variable ``BDSTYLER_CONFIG_DIR`` le remplace (installation portable,
essais). Un fichier absent, illisible ou en partie invalide ne bloque jamais le démarrage : ce qui
ne se lit pas reprend sa valeur par défaut. L'écriture est atomique, comme celle des projets.

Le dossier de ffmpeg s'applique à tout le processus
(:func:`bdstyler.encoders.tools.use_tools_dir`) : analyse des vidéos, encodage, et les appels de
``bdmvkit``.
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
import tempfile
from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from bdstyler.encoders.tools import TOOLS, ToolInfo, inspect_tool, locate_tools_dir, use_tools_dir
from bdstyler.i18n import tr

__all__ = [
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
#: Nombre de projets récents retenus.
RECENT_LIMIT = 10


@dataclass(slots=True)
class Settings:
    """Préférences de l'utilisateur."""

    #: Dossier de ffmpeg et ffprobe ; ``None`` : ceux du PATH.
    tools_dir: Path | None = None
    #: Langue de l'interface (``"en"``, ``"fr"``…) ; ``None`` : celle du système
    #: (:func:`bdstyler.i18n.choose_language`). Prise en compte au démarrage.
    language: str | None = None
    #: Projets ouverts ou enregistrés dernièrement, le plus récent d'abord.
    recent_projects: list[Path] = field(default_factory=list)


def config_dir(environ: Mapping[str, str] | None = None, platform: str = sys.platform) -> Path:
    """Dossier de configuration de BDStyler pour ce système."""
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
    """Préférences lues dans ``path`` ; ce qui manque ou ne se lit pas prend sa valeur d'origine."""
    try:
        data: Any = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return Settings()
    if not isinstance(data, dict) or data.get("format") != FORMAT_ID:
        return Settings()
    tools = data.get("tools_dir")
    language = data.get("language")
    recent = data.get("recent_projects")
    settings = Settings(
        tools_dir=Path(tools) if isinstance(tools, str) and tools else None,
        language=(language.strip() or None) if isinstance(language, str) else None,
    )
    if isinstance(recent, list):
        for item in recent:
            if isinstance(item, str) and item and len(settings.recent_projects) < RECENT_LIMIT:
                remember_project(settings, Path(item), first=False)
    return settings


def write_settings(settings: Settings, path: Path) -> None:
    """Écrit les préférences de façon atomique ; ``OSError`` si c'est impossible."""
    data = {
        "format": FORMAT_ID,
        "version": 1,
        "tools_dir": str(settings.tools_dir) if settings.tools_dir is not None else None,
        "language": settings.language,
        "recent_projects": [str(project) for project in settings.recent_projects],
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
    """Ajoute ``project`` aux récents (en tête, ou en queue si ``first`` est faux), sans doublon."""
    project = Path(os.path.abspath(project))
    forget_project(settings, project)
    if first:
        settings.recent_projects.insert(0, project)
    else:
        settings.recent_projects.append(project)
    del settings.recent_projects[RECENT_LIMIT:]


def forget_project(settings: Settings, project: Path) -> None:
    """Retire ``project`` des récents (casse ignorée là où le système l'ignore)."""
    key = _key(project)
    settings.recent_projects[:] = [p for p in settings.recent_projects if _key(p) != key]


def inspect_tools(tools_dir: Path | None) -> list[ToolInfo]:
    """ffmpeg et ffprobe tels que BDStyler les emploierait avec ``tools_dir`` (lance les outils)."""
    return [inspect_tool(name, tools_dir) for name in TOOLS]


def _key(path: Path) -> str:
    return os.path.normcase(os.path.abspath(path))


class SettingsStore:
    """Préférences en mémoire, réécrites dans leur fichier à chaque changement.

    ``path`` à ``None`` : rien n'est lu ni écrit (essais, fenêtre sans persistance). Les méthodes
    qui modifient rendent le message d'erreur d'écriture, ou ``None`` : une préférence non
    enregistrée vaut quand même pour la session.
    """

    def __init__(
        self, path: Path | None = None, *, environ: MutableMapping[str, str] | None = None
    ) -> None:
        self.path = path
        self._environ = environ
        self.settings = read_settings(path) if path is not None else Settings()

    @classmethod
    def default(cls) -> SettingsStore:
        """Préférences de l'utilisateur, dans son dossier de configuration."""
        return cls(settings_file())

    def apply(self) -> None:
        """Rend effectif le dossier de ffmpeg (au démarrage)."""
        use_tools_dir(self.settings.tools_dir, self._environ)

    def set_tools_dir(self, tools_dir: Path | None) -> str | None:
        self.settings.tools_dir = tools_dir
        self.apply()
        return self._save()

    def set_language(self, language: str | None) -> str | None:
        """Langue de l'interface (``None`` : celle du système), effective au prochain démarrage."""
        self.settings.language = language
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
