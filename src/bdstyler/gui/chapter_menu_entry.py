"""What the commands of the chapter menu of a title say about themselves (since 2.2.0): their
text, whether they can be used, and why not.

The button of the Title panel, the right click on a title in the panel on the left and the
command of the window all offer the same thing, and ask this module, so that they agree: they
generate the chapter menu of a title that has none, and update the one that it has.
"""

from __future__ import annotations

from dataclasses import dataclass

from bdstyler.core.chapter_menus import refusal
from bdstyler.i18n import tr
from bdstyler.models import Project, pages_of, staleness

__all__ = ["ChapterMenuEntry", "chapter_menu_entry"]


@dataclass(frozen=True, slots=True)
class ChapterMenuEntry:
    """The command of the chapter menu of one title, as the project is now."""

    #: The title has pages already: the command updates them (it generates them otherwise).
    updating: bool
    #: Why the command cannot be used, in French; ``None`` when it can.
    reason: str | None = None
    #: The chapters of the title are not those that its pages were made for.
    stale: bool = False

    @property
    def enabled(self) -> bool:
        return self.reason is None

    @property
    def text(self) -> str:
        """What the command is called: it asks for choices where it generates."""
        if self.updating:
            return tr("Mettre à jour le menu de chapitres")
        return tr("Générer le menu de chapitres…")

    @property
    def tip(self) -> str:
        """What the command does, or why it cannot be used now."""
        if self.reason is not None:
            return self.reason
        if self.updating:
            tip = tr(
                "Met à jour les boutons de chapitres et de navigation d'après les chapitres du "
                "titre, et ajoute ou retire des pages. Le reste des pages (titres, décors, fonds, "
                "boutons faits à la main) reste comme il est."
            )
            if self.stale:
                return tr("Les chapitres ont changé depuis la création des pages.") + " " + tip
            return tip
        return tr(
            "Crée les pages du menu de chapitres du titre : un bouton par chapitre, avec "
            "« Précédent » et « Suivant » entre les pages, et « Retour » vers un menu, sauf si "
            "les pages sont le menu du disque."
        )


def chapter_menu_entry(project: Project, title_id: str) -> ChapterMenuEntry | None:
    """The command of the chapter menu of the title ``title_id``; ``None`` if there is no such
    title.
    """
    title = project.get_title(title_id)
    if title is None:
        return None
    updating = bool(pages_of(project, title_id))
    # a project without a menu is not refused: the pages can be the disc's menu
    reason = refusal(project, title_id, replacing=updating, standalone=True)
    stale = updating and reason is None and bool(staleness(project, title))
    return ChapterMenuEntry(updating, reason, stale)
