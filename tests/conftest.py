"""Configuration pytest commune.

* Qt tourne en mode « offscreen » : aucune fenêtre réelle, aucun serveur d'affichage requis
  (CI, SSH, session sans écran). La variable doit être posée *avant* le premier import de Qt.
* ``sample_project`` fournit un projet réaliste (2 titres, 2 menus, boutons, navigation,
  actions) partagé par les tests des modèles, de la sérialisation et de l'interface.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication

from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Chapter,
    ImageElement,
    Menu,
    Navigation,
    Project,
    Rect,
    ShapeElement,
    TextElement,
    Title,
)


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--run-slow",
        action="store_true",
        default=False,
        help="exécute aussi les tests marqués « slow » (encodages de plusieurs minutes de vidéo)",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if config.getoption("--run-slow") or os.environ.get("BDSTYLER_RUN_SLOW"):
        return
    skip = pytest.mark.skip(reason="test lent : lancer avec --run-slow (ou BDSTYLER_RUN_SLOW=1)")
    for item in items:
        if "slow" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(scope="session")
def qapp() -> Iterator[QApplication]:
    """Une unique ``QApplication`` pour toute la session (interface et rasterisation)."""
    from PySide6.QtWidgets import QApplication  # import différé : Qt n'est pas toujours requis

    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    _load_a_font()
    yield app


#: Polices système chargées quand la plateforme « offscreen » n'en a aucune (Windows, Linux, macOS).
_SYSTEM_FONTS = (
    Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "arial.ttf",
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/usr/share/fonts/TTF/DejaVuSans.ttf"),
    Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
)


def _load_a_font() -> None:
    """La plateforme « offscreen » n'a pas de police : on en charge une vraie, pour que le texte
    (menus, sous-titres) soit réellement dessiné dans les tests."""
    from PySide6.QtGui import QFontDatabase

    if QFontDatabase.families():
        return
    for path in _SYSTEM_FONTS:
        if path.is_file() and QFontDatabase.addApplicationFont(str(path)) >= 0:
            return


@pytest.fixture
def sample_media(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Fichiers cités par ``sample_project`` (chemins relatifs), dans le dossier courant.

    La compilation refuse une vidéo introuvable : les essais qui compilent le projet d'exemple
    demandent ce décor. Contenu factice : seuls l'existence et le nom comptent.
    """
    folder = tmp_path / "medias"
    for name in ("films/demo.mkv", "films/bonus.mp4", "img/logo.png"):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(b"factice")
    monkeypatch.chdir(folder)
    return folder


@pytest.fixture
def sample_project() -> Project:
    """Projet cohérent : aucune erreur de validation (voir tests/models/test_validation.py)."""
    project = Project.new("Démo")
    main = project.menus[0]
    chapters_menu = Menu(name="Chapitres")
    project.add_menu(chapters_menu)

    film = Title(
        name="Film",
        source_path=Path("films/demo.mkv"),
        chapters=[Chapter(time_ms=0, name="Début"), Chapter(time_ms=600_000, name="Milieu")],
    )
    bonus = Title(name="Bonus", source_path=Path("films/bonus.mp4"))
    project.add_title(film)
    project.add_title(bonus)

    play = Button(
        id="btn-play",
        label="Lire le film",
        rect=Rect(160, 400, 480, 90),
        actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)],
    )
    scenes = Button(
        id="btn-scenes",
        label="Chapitres",
        rect=Rect(160, 520, 480, 90),
        actions=[Action(kind=ActionKind.JUMP_MENU, menu_id=chapters_menu.id)],
    )
    extras = Button(
        id="btn-extras",
        label="Bonus",
        rect=Rect(160, 640, 480, 90),
        actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id)],
    )
    play.navigation = Navigation(down=scenes.id)
    scenes.navigation = Navigation(up=play.id, down=extras.id)
    extras.navigation = Navigation(up=scenes.id)
    main.elements.extend(
        [
            ShapeElement(name="bandeau", rect=Rect(0, 0, 1920, 220)),
            TextElement(name="titre", rect=Rect(160, 60, 1200, 120), text="Mon disque Blu-ray"),
            ImageElement(name="logo", rect=Rect(1500, 60, 300, 120), path=Path("img/logo.png")),
            play,
            scenes,
            extras,
        ]
    )
    main.default_button_id = play.id

    chapter_1 = Button(
        id="btn-ch1",
        label="Début",
        rect=Rect(160, 300, 480, 90),
        actions=[Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=1)],
    )
    chapter_2 = Button(
        id="btn-ch2",
        label="Milieu",
        rect=Rect(160, 420, 480, 90),
        actions=[Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2)],
    )
    chapter_1.navigation = Navigation(down=chapter_2.id)
    chapter_2.navigation = Navigation(up=chapter_1.id)
    chapters_menu.elements.extend([chapter_1, chapter_2])
    return project
