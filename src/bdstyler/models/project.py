"""Projet BDStyler : réglages du disque, titres, menus et point d'entrée."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar

from bdstyler.i18n import tr

from .action import Action, ActionKind
from .enums import MenuResolution
from .media import FPS_23_976, FrameRate
from .menu import Menu
from .title import Title


@dataclass(kw_only=True)
class DiscSettings:
    """Réglages globaux du disque."""

    volume_label: str = "BDSTYLER"
    #: Cadence des clips de menu et de la vidéo transcodée.
    frame_rate: FrameRate = FPS_23_976
    #: Résolution proposée pour les nouveaux menus.
    menu_resolution: MenuResolution = MenuResolution.HD_1080


@dataclass(kw_only=True)
class Project:
    """Racine du modèle ; c'est ce que sérialise le fichier ``.bdstyler``."""

    #: Version du schéma JSON ; à incrémenter (avec une migration) à chaque changement incompatible.
    SCHEMA_VERSION: ClassVar[int] = 2  # 2 : chemins relatifs au dossier du projet

    name: str = "Nouveau projet"
    disc: DiscSettings = field(default_factory=DiscSettings)
    titles: list[Title] = field(default_factory=list)
    menus: list[Menu] = field(default_factory=list)
    #: Menu principal (« Top Menu » de l'index) ; ``None`` → premier menu de la liste.
    top_menu_id: str | None = None
    #: Ce qui est lancé à l'insertion du disque (« First Playback » de l'index) ;
    #: ``JUMP_MENU`` sans cible = menu principal.
    first_play: Action = field(default_factory=lambda: Action(kind=ActionKind.JUMP_MENU))

    # -- fabrique ------------------------------------------------------------
    @classmethod
    def new(cls, name: str | None = None) -> Project:
        """Projet vide contenant un menu principal sans élément ; ``name`` : « Nouveau projet »
        par défaut, dans la langue de l'interface."""
        project = cls(name=tr("Nouveau projet") if name is None else name)
        main = Menu(name=tr("Menu principal"), resolution=project.disc.menu_resolution)
        project.menus.append(main)
        project.top_menu_id = main.id
        return project

    # -- accès ---------------------------------------------------------------
    def get_title(self, title_id: str | None) -> Title | None:
        return next((t for t in self.titles if t.id == title_id), None) if title_id else None

    def get_menu(self, menu_id: str | None) -> Menu | None:
        return next((m for m in self.menus if m.id == menu_id), None) if menu_id else None

    def main_menu(self) -> Menu | None:
        """Menu principal effectif : celui désigné, sinon le premier."""
        return self.get_menu(self.top_menu_id) or (self.menus[0] if self.menus else None)

    # -- édition de la structure (sans annulation : voir gui/commands.py) ----
    def add_title(self, title: Title, index: int | None = None) -> None:
        self.titles.insert(len(self.titles) if index is None else index, title)

    def remove_title(self, title_id: str) -> Title:
        for index, title in enumerate(self.titles):
            if title.id == title_id:
                return self.titles.pop(index)
        raise KeyError(title_id)

    def add_menu(self, menu: Menu, index: int | None = None) -> None:
        self.menus.insert(len(self.menus) if index is None else index, menu)
        if self.top_menu_id is None:
            self.top_menu_id = menu.id

    def remove_menu(self, menu_id: str) -> Menu:
        for index, menu in enumerate(self.menus):
            if menu.id == menu_id:
                return self.menus.pop(index)
        raise KeyError(menu_id)
