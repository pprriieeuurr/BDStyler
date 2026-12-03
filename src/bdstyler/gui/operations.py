"""Opérations d'édition de haut niveau.

Fonctions simples (document + identifiants → effet annulable) utilisées par la fenêtre
principale, la scène et les panneaux. Elles ne dépendent d'aucun widget, donc testables
telles quelles.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

from bdstyler.core.chapters import (
    ChapterError,
    auto_chapters,
    edit_chapter,
    insert_chapter,
    next_chapter_time,
    remove_chapters,
)
from bdstyler.core.media_import import Analysis, chapters_for, new_title, refreshed_fields
from bdstyler.core.navigation import auto_navigation
from bdstyler.core.tracks import (
    moved,
    moved_at,
    relabeled_at,
    subtitle_file_track,
    toggled_at,
    with_default_at,
    with_enabled,
    with_language,
    without_at,
)
from bdstyler.i18n import tr, tr_noop
from bdstyler.models import (
    Button,
    ElementKind,
    FontStyle,
    ImageElement,
    MediaInfo,
    Menu,
    MenuElement,
    MenuResolution,
    Navigation,
    Rect,
    ShapeElement,
    TextElement,
    Title,
    new_id,
)

from .commands import (
    AddElementCommand,
    AddMenuCommand,
    AddTitleCommand,
    RemoveElementsCommand,
    RemoveMenuCommand,
    RemoveTitleCommand,
    ReorderElementsCommand,
    SetFieldCommand,
)
from .document import ProjectDocument

ReorderMode = Literal["front", "back", "forward", "backward"]


# --------------------------------------------------------------------------- #
# Éléments
# --------------------------------------------------------------------------- #
def _placed(size: tuple[int, int], center: tuple[float, float], bounds: Rect) -> Rect:
    width, height = size
    rect = Rect(round(center[0] - width / 2), round(center[1] - height / 2), width, height)
    return rect.clamped_into(bounds)


def new_element(
    kind: ElementKind,
    menu: Menu,
    center: tuple[float, float],
    *,
    image_path: Path | None = None,
    image_size: tuple[int, int] | None = None,
) -> MenuElement:
    """Fabrique un élément par défaut, centré sur ``center`` (coordonnées du menu)."""
    bounds = menu.bounds
    element: MenuElement
    if kind is ElementKind.TEXT:
        element = TextElement(
            text=tr("Texte"),
            font=FontStyle(size=56, bold=True),
            rect=_placed((640, 100), center, bounds),
        )
    elif kind is ElementKind.IMAGE:
        size = (480, 270)
        if image_size is not None:
            width, height = image_size
            scale = min(1.0, bounds.width / 2 / width, bounds.height / 2 / height)
            size = (max(1, round(width * scale)), max(1, round(height * scale)))
        element = ImageElement(path=image_path, rect=_placed(size, center, bounds))
    elif kind is ElementKind.SHAPE:
        element = ShapeElement(corner_radius=16, rect=_placed((360, 220), center, bounds))
    else:
        number = len(menu.buttons()) + 1
        element = Button(
            label=tr("Bouton {number}").format(number=number),
            rect=_placed((400, 90), center, bounds),
        )
    return element


def add_element(doc: ProjectDocument, menu_id: str, element: MenuElement) -> str:
    """Ajoute ``element`` au premier plan du menu ; retourne son identifiant."""
    doc.undo_stack.push(AddElementCommand(doc, menu_id, element, text=tr("Ajouter un élément")))
    return element.id


def delete_elements(doc: ProjectDocument, menu_id: str, element_ids: Sequence[str]) -> None:
    if element_ids:
        doc.undo_stack.push(RemoveElementsCommand(doc, menu_id, element_ids))


def duplicate_elements(
    doc: ProjectDocument,
    menu_id: str,
    element_ids: Sequence[str],
    offset: tuple[int, int] = (24, 24),
) -> list[str]:
    """Duplique des éléments (décalés) et retourne les nouveaux identifiants.

    La navigation des boutons copiés est remappée entre copies ; les liens vers des
    boutons *non* dupliqués sont effacés pour ne pas créer de liens croisés surprenants.
    """
    menu = doc.require_menu(menu_id)
    wanted = set(element_ids)
    sources = [element for element in menu.elements if element.id in wanted]
    if not sources:
        return []
    id_map = {source.id: new_id() for source in sources}
    copies: list[MenuElement] = []
    for source in sources:
        clone = copy.deepcopy(source)
        clone.id = id_map[source.id]
        clone.rect = source.rect.moved(*offset).clamped_into(menu.bounds)
        if isinstance(clone, Button):
            old = clone.navigation
            clone.navigation = Navigation(
                up=id_map.get(old.up or ""),
                down=id_map.get(old.down or ""),
                left=id_map.get(old.left or ""),
                right=id_map.get(old.right or ""),
            )
        copies.append(clone)
    with doc.macro(tr("Dupliquer")):
        for clone in copies:
            doc.undo_stack.push(AddElementCommand(doc, menu_id, clone, text=tr("Dupliquer")))
    return [clone.id for clone in copies]


def _reordered(order: list[str], selected: set[str], mode: ReorderMode) -> list[str]:
    result = list(order)
    if mode == "front":
        return [i for i in result if i not in selected] + [i for i in result if i in selected]
    if mode == "back":
        return [i for i in result if i in selected] + [i for i in result if i not in selected]
    if mode == "forward":  # d'un cran vers le premier plan
        for index in range(len(result) - 2, -1, -1):
            if result[index] in selected and result[index + 1] not in selected:
                result[index], result[index + 1] = result[index + 1], result[index]
    else:  # backward
        for index in range(1, len(result)):
            if result[index] in selected and result[index - 1] not in selected:
                result[index], result[index - 1] = result[index - 1], result[index]
    return result


_REORDER_TEXT: Mapping[str, str] = {  # traduits à l'affichage
    "front": tr_noop("Premier plan"),
    "back": tr_noop("Arrière-plan"),
    "forward": tr_noop("Avancer"),
    "backward": tr_noop("Reculer"),
}


def reorder_elements(
    doc: ProjectDocument, menu_id: str, element_ids: Sequence[str], mode: ReorderMode
) -> bool:
    """Modifie l'ordre d'empilement ; retourne ``False`` si rien ne change."""
    menu = doc.require_menu(menu_id)
    current = [element.id for element in menu.elements]
    new_order = _reordered(current, set(element_ids), mode)
    if new_order == current:
        return False
    doc.undo_stack.push(ReorderElementsCommand(doc, menu_id, new_order, tr(_REORDER_TEXT[mode])))
    return True


def set_geometries(
    doc: ProjectDocument,
    menu_id: str,
    rects: Mapping[str, Rect],
    *,
    text: str,
    mergeable: bool = False,
) -> int:
    """Applique de nouveaux rectangles (une seule étape d'annulation) ; retourne le nombre de
    changements réels."""
    changes = {
        element_id: rect
        for element_id, rect in rects.items()
        if doc.require_element(menu_id, element_id).rect != rect
    }
    if not changes:
        return 0

    def push(element_id: str, rect: Rect) -> None:
        doc.undo_stack.push(
            SetFieldCommand.for_element(
                doc, menu_id, element_id, "rect", rect, text, mergeable=mergeable
            )
        )

    if len(changes) == 1:
        ((element_id, rect),) = changes.items()
        push(element_id, rect)
    else:
        with doc.macro(text):
            for element_id, rect in changes.items():
                push(element_id, rect)
    return len(changes)


def nudge_elements(
    doc: ProjectDocument, menu_id: str, element_ids: Sequence[str], dx: int, dy: int
) -> int:
    """Déplace des éléments au pixel près, sans sortir du cadre ; les flèches consécutives
    sur un même élément fusionnent en une seule étape d'annulation."""
    menu = doc.require_menu(menu_id)
    rects: dict[str, Rect] = {}
    for element_id in element_ids:
        element = menu.get_element(element_id)
        if element is not None and not element.locked:
            rects[element_id] = element.rect.moved(dx, dy).clamped_into(menu.bounds)
    return set_geometries(doc, menu_id, rects, text=tr("Déplacer"), mergeable=True)


def apply_auto_navigation(doc: ProjectDocument, menu_id: str) -> int:
    """Recalcule la navigation de tous les boutons ; retourne le nombre de boutons modifiés."""
    menu = doc.require_menu(menu_id)
    buttons = menu.buttons()
    proposed = auto_navigation(buttons)
    changed = [button for button in buttons if proposed[button.id] != button.navigation]
    if not changed:
        return 0
    text = tr("Navigation automatique")
    with doc.macro(text):
        for button in changed:
            doc.undo_stack.push(
                SetFieldCommand.for_element(
                    doc, menu_id, button.id, "navigation", proposed[button.id], text
                )
            )
    return len(changed)


def set_default_button(doc: ProjectDocument, menu_id: str, button_id: str | None) -> None:
    doc.undo_stack.push(
        SetFieldCommand.for_menu(
            doc, menu_id, "default_button_id", button_id, tr("Bouton par défaut"), mergeable=False
        )
    )


# --------------------------------------------------------------------------- #
# Menus et titres
# --------------------------------------------------------------------------- #
def add_menu(doc: ProjectDocument, name: str | None = None) -> str:
    """Crée un menu vide (résolution par défaut du disque) et retourne son identifiant."""
    resolution: MenuResolution = doc.project.disc.menu_resolution
    label = name or tr("Menu {number}").format(number=len(doc.project.menus) + 1)
    menu = Menu(name=label, resolution=resolution)
    doc.undo_stack.push(AddMenuCommand(doc, menu))
    return menu.id


def delete_menu(doc: ProjectDocument, menu_id: str) -> None:
    doc.undo_stack.push(RemoveMenuCommand(doc, menu_id))


def add_title(doc: ProjectDocument, path: Path, analysis: Analysis | None = None) -> str:
    """Ajoute un titre à partir d'un fichier vidéo, enrichi de son analyse si elle a réussi
    (média, pistes, chapitres du fichier : voir :func:`bdstyler.core.media_import.new_title`)."""
    title = new_title(path, analysis)
    doc.undo_stack.push(AddTitleCommand(doc, title))
    return title.id


def apply_analysis(doc: ProjectDocument, title_id: str, info: MediaInfo) -> list[str]:
    """Met à jour un titre après une nouvelle analyse, en une seule étape d'annulation ;
    retourne les champs modifiés (les choix de l'utilisateur encore valables sont gardés)."""
    fields = refreshed_fields(doc.require_title(title_id), info)
    with doc.macro(tr("Analyser le titre")):
        for field, value in fields.items():
            doc.undo_stack.push(
                SetFieldCommand.for_title(doc, title_id, field, value, tr("Analyser le titre"))
            )
    return list(fields)


def delete_title(doc: ProjectDocument, title_id: str) -> None:
    doc.undo_stack.push(RemoveTitleCommand(doc, title_id))


# --------------------------------------------------------------------------- #
# Titres : chapitres et pistes (une étape d'annulation chacune ; ValueError si impossible)
# --------------------------------------------------------------------------- #
def _push_title(doc: ProjectDocument, title_id: str, field: str, value: Any, text: str) -> None:
    doc.undo_stack.push(SetFieldCommand.for_title(doc, title_id, field, value, text))


def _duration(title: Title) -> int | None:
    """Durée connue de la vidéo (après analyse), sinon ``None``."""
    return title.media.duration_ms if title.media is not None and title.media.duration_ms else None


def add_chapter(
    doc: ProjectDocument, title_id: str, time_ms: int | None = None, name: str = ""
) -> int:
    """Ajoute un chapitre (à ``time_ms``, ou après le dernier) ; retourne sa position."""
    title = doc.require_title(title_id)
    duration = _duration(title)
    when = next_chapter_time(title.chapters, duration) if time_ms is None else time_ms
    chapters, index = insert_chapter(title.chapters, when, name, duration_ms=duration)
    _push_title(doc, title_id, "chapters", chapters, tr("Ajouter un chapitre"))
    return index


def update_chapter(
    doc: ProjectDocument,
    title_id: str,
    index: int,
    *,
    time_ms: int | None = None,
    name: str | None = None,
) -> int:
    """Modifie le chapitre ``index`` (ordre chronologique) ; retourne sa nouvelle position."""
    title = doc.require_title(title_id)
    chapters, position = edit_chapter(
        title.chapters, index, time_ms=time_ms, name=name, duration_ms=_duration(title)
    )
    if chapters != sorted(title.chapters, key=lambda chapter: chapter.time_ms):
        _push_title(doc, title_id, "chapters", chapters, tr("Modifier un chapitre"))
    return position


def delete_chapters(doc: ProjectDocument, title_id: str, indices: Sequence[int]) -> None:
    if indices:
        chapters = remove_chapters(doc.require_title(title_id).chapters, indices)
        _push_title(doc, title_id, "chapters", chapters, tr("Supprimer des chapitres"))


def auto_chapter_title(doc: ProjectDocument, title_id: str, every_minutes: float) -> int:
    """Remplace les chapitres par un toutes les ``every_minutes`` minutes ; retourne leur nombre."""
    duration = _duration(doc.require_title(title_id))
    if duration is None:
        raise ChapterError(
            tr("Durée inconnue : analysez la vidéo avant le chapitrage automatique.")
        )
    chapters = auto_chapters(duration, every_minutes)
    _push_title(doc, title_id, "chapters", chapters, tr("Chapitrage automatique"))
    return len(chapters)


def import_source_chapters(doc: ProjectDocument, title_id: str) -> int:
    """Remplace les chapitres par ceux du fichier vidéo ; retourne leur nombre."""
    title = doc.require_title(title_id)
    if title.media is None or not title.media.chapters:
        raise ChapterError(tr("Le fichier vidéo ne contient aucun chapitre."))
    chapters = chapters_for(title.media)
    _push_title(doc, title_id, "chapters", chapters, tr("Reprendre les chapitres du fichier"))
    return len(chapters)


def set_audio_track_enabled(
    doc: ProjectDocument, title_id: str, stream_index: int, enabled: bool
) -> None:
    tracks = with_enabled(doc.require_title(title_id).audio_tracks, stream_index, enabled)
    _push_title(doc, title_id, "audio_tracks", tracks, tr("Choisir les pistes audio"))


def move_audio_track(doc: ProjectDocument, title_id: str, stream_index: int, delta: int) -> None:
    current = doc.require_title(title_id).audio_tracks
    tracks = moved(current, stream_index, delta)
    if tracks != current:
        _push_title(doc, title_id, "audio_tracks", tracks, tr("Réordonner les pistes audio"))


def set_audio_track_language(
    doc: ProjectDocument, title_id: str, stream_index: int, language: str
) -> None:
    current = doc.require_title(title_id).audio_tracks
    tracks = with_language(current, stream_index, language)
    if tracks != current:
        _push_title(doc, title_id, "audio_tracks", tracks, tr("Langue de la piste audio"))


# -- pistes de sous-titres (désignées par leur rang : un fichier SRT n'a pas de flux) ----------
def add_subtitle_files(doc: ProjectDocument, title_id: str, paths: Sequence[Path]) -> int:
    """Ajoute des fichiers SRT au titre (cochés, langue devinée) ; retourne leur nombre."""
    current = doc.require_title(title_id).subtitle_tracks
    known = {track.path for track in current if track.path is not None}
    added = [subtitle_file_track(path) for path in paths if path not in known]
    if added:
        label = (
            tr("Ajouter des sous-titres")
            if len(added) > 1
            else tr("Ajouter un fichier de sous-titres")
        )
        _push_title(doc, title_id, "subtitle_tracks", [*copy.deepcopy(current), *added], label)
    return len(added)


def remove_subtitle_file(doc: ProjectDocument, title_id: str, position: int) -> None:
    tracks = without_at(doc.require_title(title_id).subtitle_tracks, position)
    _push_title(doc, title_id, "subtitle_tracks", tracks, tr("Retirer un fichier de sous-titres"))


def set_subtitle_track_enabled(
    doc: ProjectDocument, title_id: str, position: int, enabled: bool
) -> None:
    current = doc.require_title(title_id).subtitle_tracks
    tracks = toggled_at(current, position, enabled)
    if tracks != current:
        _push_title(doc, title_id, "subtitle_tracks", tracks, tr("Choisir les sous-titres"))


def move_subtitle_track(doc: ProjectDocument, title_id: str, position: int, delta: int) -> None:
    current = doc.require_title(title_id).subtitle_tracks
    tracks = moved_at(current, position, delta)
    if tracks != current:
        _push_title(doc, title_id, "subtitle_tracks", tracks, tr("Réordonner les sous-titres"))


def set_subtitle_track_language(
    doc: ProjectDocument, title_id: str, position: int, language: str
) -> None:
    current = doc.require_title(title_id).subtitle_tracks
    tracks = relabeled_at(current, position, language)
    if tracks != current:
        _push_title(doc, title_id, "subtitle_tracks", tracks, tr("Langue des sous-titres"))


def set_default_subtitle(doc: ProjectDocument, title_id: str, position: int | None) -> None:
    """Piste affichée au lancement du titre (``None`` : aucune)."""
    current = doc.require_title(title_id).subtitle_tracks
    tracks = with_default_at(current, position)
    if tracks != current:
        _push_title(doc, title_id, "subtitle_tracks", tracks, tr("Sous-titres au lancement"))
