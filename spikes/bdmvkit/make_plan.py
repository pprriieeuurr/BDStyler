"""Spike : projet BDStyler -> rasterisation Qt -> ``plan.json`` + PNG (entrée de l'adaptateur bdmvkit).

À lancer avec le venv **du projet** (PySide6 + bdstyler) :

    .venv\\Scripts\\python spikes\\bdmvkit\\make_plan.py --media <dossier_medias> --out <dossier_plan>
    .venv\\Scripts\\python spikes\\bdmvkit\\make_plan.py --project mon.bdstyler --out <dossier_plan>

Ce script est la moitié « BDStyler » du spike : il ne connaît pas bdmvkit. Il produit une description
neutre du disque (numéros de titres, actions résolues, images PNG de chaque état de bouton) que
``build_disc.py`` — lancé dans un venv isolé — transforme en dossier BDMV puis en ISO.

Choix de rasterisation (à valider) :
* le **fond** = couleur/image du menu + tous les éléments *non bouton* aplatis (donc toujours sous les boutons) ;
* chaque **bouton** = 3 images RGBA (normal / sélectionné / activé) de la taille exacte du bouton,
  dessinées par le *même code* que l'éditeur (``bdstyler.gui.painting``) : ce qu'on voit est ce qu'on grave.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# Vraies polices sous Windows (aucune fenêtre n'est créée : on ne fait que peindre dans des QImage).
os.environ.setdefault("QT_QPA_PLATFORM", "windows" if sys.platform == "win32" else "offscreen")

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

from bdstyler.core.navigation import auto_navigation
from bdstyler.core.project_io import load_project
from bdstyler.gui.painting import draw_pixmap_fitted, paint_button, paint_element
from bdstyler.gui.qt_utils import load_pixmap, to_qcolor
from bdstyler.models import (
    Action,
    ActionKind,
    BackgroundKind,
    Button,
    ButtonState,
    Chapter,
    FontStyle,
    Menu,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    TextElement,
    Title,
    TrackSelection,
)


# --------------------------------------------------------------------------- #
# Projet d'exemple
# --------------------------------------------------------------------------- #
def build_sample_project(media_dir: Path) -> Project:
    """1 film (3 chapitres, 2 pistes audio), 1 bonus, 2 menus : principal + chapitres."""
    project = Project.new("Spike BDStyler")
    project.disc.volume_label = "BDSTYLER_SPIKE"
    main = project.menus[0]
    main.name = "Menu principal"
    chapters_menu = Menu(name="Chapitres")
    project.add_menu(chapters_menu)

    audio = [
        TrackSelection(stream_index=1, language="fre"),
        TrackSelection(stream_index=2, language="eng"),
    ]
    film = Title(
        name="Le Film",
        source_path=media_dir / "feature_src.mkv",
        chapters=[
            Chapter(time_ms=t, name=f"Chapitre {i}") for i, t in enumerate((0, 70_000, 140_000), 1)
        ],
        audio_tracks=list(audio),
    )
    bonus = Title(
        name="Making of", source_path=media_dir / "bonus_src.mkv", audio_tracks=list(audio)
    )
    project.add_title(film)
    project.add_title(bonus)

    font = FontStyle(family="Segoe UI", size=44, bold=True)
    main.elements.append(ShapeElement(name="bandeau", rect=Rect(0, 0, 1920, 230), fill="#111C34F0"))
    main.elements.append(
        TextElement(
            name="titre",
            rect=Rect(120, 50, 1300, 110),
            text="Mon disque Blu-ray",
            font=FontStyle(family="Segoe UI", size=84, bold=True),
        )
    )
    main.elements.append(
        ShapeElement(
            name="médaillon",
            rect=Rect(1380, 330, 420, 420),
            shape=ShapeKind.ELLIPSE,
            fill="#2563EB55",
            stroke_color="#60A5FAFF",
            stroke_width=6,
        )
    )
    specs = [
        ("Lire le film", [Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)]),
        ("Chapitres", [Action(kind=ActionKind.JUMP_MENU, menu_id=chapters_menu.id)]),
        ("Making of", [Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id)]),
        ("Audio : anglais", [Action(kind=ActionKind.SET_AUDIO, stream_number=2)]),
        (
            "Anglais puis lecture",
            [
                Action(kind=ActionKind.SET_AUDIO, stream_number=2),
                Action(kind=ActionKind.JUMP_TITLE, title_id=film.id),
            ],
        ),
    ]
    buttons = [
        Button(label=label, rect=Rect(120, 320 + i * 130, 560, 100), actions=actions, font=font)
        for i, (label, actions) in enumerate(specs)
    ]
    for button, nav in zip(buttons, auto_navigation(buttons).values(), strict=True):
        button.navigation = nav
    main.elements.extend(buttons)
    main.default_button_id = buttons[0].id

    chapter_buttons = [
        Button(
            label=f"Chapitre {n}",
            rect=Rect(120, 250 + (n - 1) * 130, 560, 100),
            actions=[Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=n)],
            font=font,
        )
        for n in (1, 2, 3)
    ]
    chapter_buttons.append(
        Button(
            label="Retour",
            rect=Rect(120, 250 + 3 * 130, 560, 100),
            actions=[Action(kind=ActionKind.JUMP_MENU)],  # menu principal
            font=font,
        )
    )
    for button, nav in zip(chapter_buttons, auto_navigation(chapter_buttons).values(), strict=True):
        button.navigation = nav
    chapters_menu.elements.append(
        TextElement(
            rect=Rect(120, 60, 1200, 110),
            text="Chapitres",
            font=FontStyle(family="Segoe UI", size=80, bold=True),
        )
    )
    chapters_menu.elements.extend(chapter_buttons)
    return project


# --------------------------------------------------------------------------- #
# Rasterisation
# --------------------------------------------------------------------------- #
def render_background(menu: Menu) -> QImage:
    """Fond opaque : couleur/image + éléments non-bouton visibles, dans l'ordre d'empilement."""
    width, height = menu.size
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    painter = QPainter(image)
    painter.fillRect(0, 0, width, height, QColor("black"))
    background = menu.background
    painter.fillRect(0, 0, width, height, to_qcolor(background.color))
    if background.kind is BackgroundKind.IMAGE:
        pixmap = load_pixmap(background.image_path)
        if pixmap is not None:
            draw_pixmap_fitted(painter, pixmap, QRectF(0, 0, width, height), background.fit)
    for element in menu.elements:
        if isinstance(element, Button) or not element.visible:
            continue
        painter.save()
        painter.translate(element.rect.x, element.rect.y)
        paint_element(painter, element)
        painter.restore()
    painter.end()
    return image.convertToFormat(
        QImage.Format.Format_RGB32
    )  # opaque : pas de canal alpha dans le PNG


def render_button(button: Button, state: ButtonState) -> QImage:
    """Une image RGBA (alpha droit) de la taille du bouton, dans l'état demandé."""
    image = QImage(button.rect.width, button.rect.height, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    paint_button(painter, button, state)
    painter.end()
    return image.convertToFormat(QImage.Format.Format_ARGB32)


# --------------------------------------------------------------------------- #
# Résolution du projet en plan neutre
# --------------------------------------------------------------------------- #
def resolve_actions(
    project: Project, actions: list[Action], titles: dict[str, int], menus: dict[str, str]
) -> tuple[str | None, int | None, int | None, list[str]]:
    """Actions d'un bouton -> (action de saut, audio, sous-titres, avertissements).

    Le modèle de bdmvkit : *un* saut par bouton, plus un réglage audio / sous-titres exécuté avant.
    Un SET_AUDIO / SET_SUBTITLE seul devient l'action ``audio:n`` / ``subtitle:n`` (le bouton ne quitte pas le menu).
    """
    jump: str | None = None
    audio: int | None = None
    subtitle: int | None = None
    notes: list[str] = []
    main = project.main_menu()
    for action in actions:
        candidate: str | None = None
        if action.kind is ActionKind.JUMP_TITLE and action.title_id in titles:
            candidate = f"title:{titles[action.title_id]}"
        elif action.kind is ActionKind.PLAY_CHAPTER and action.title_id in titles:
            candidate = f"chapter:{titles[action.title_id]}:{action.chapter_number}"
        elif action.kind is ActionKind.JUMP_MENU:
            target = action.menu_id or (main.id if main else None)
            candidate = f"menu:{menus[target]}" if target in menus else None
        elif action.kind is ActionKind.SET_AUDIO:
            audio = action.stream_number
        elif action.kind is ActionKind.SET_SUBTITLE:
            subtitle = action.stream_number or 0
        if candidate is not None:
            if jump is None:
                jump = candidate
            else:
                notes.append(f"action « {candidate} » ignorée : un seul saut par bouton")
    if jump is None and audio is not None:
        jump = f"audio:{audio}"
        audio = None
    elif jump is None and subtitle is not None:
        jump = "subtitle:off" if subtitle == 0 else f"subtitle:{subtitle}"
        subtitle = None
    return jump, audio, subtitle, notes


def action_string(
    project: Project, action: Action, titles: dict[str, int], menus: dict[str, str]
) -> str:
    if action.kind is ActionKind.JUMP_TITLE and action.title_id in titles:
        return f"title:{titles[action.title_id]}"
    if action.kind is ActionKind.JUMP_MENU:
        main = project.main_menu()
        target = action.menu_id or (main.id if main else None)
        if target in menus:
            return f"menu:{menus[target]}"
    return "stop"


def build_plan(project: Project, out_dir: Path) -> dict:
    png_dir = out_dir / "png"
    png_dir.mkdir(parents=True, exist_ok=True)
    titles = {t.id: n for n, t in enumerate(project.titles, 1)}
    main = project.main_menu()
    # Le menu principal d'abord : c'est aussi le comportement par défaut de bdmvkit (premier menu).
    ordered = ([main] if main else []) + [
        m for m in project.menus if main is None or m.id != main.id
    ]
    menus = {m.id: f"m{i}" for i, m in enumerate(ordered, 1)}
    notes: list[str] = []

    plan_titles = []
    for number, title in enumerate(project.titles, 1):
        end = action_string(project, title.end_action, titles, menus)
        tracks = [t for t in title.audio_tracks if t.enabled] or [
            TrackSelection(stream_index=1, language="und")
        ]
        plan_titles.append(
            {
                "number": number,
                "name": title.name,
                "source": str(title.source_path),
                "chapters": sorted({0.0, *(c.time_ms / 1000 for c in title.chapters)}),
                "audio": [["ac3", 2, t.language] for t in tracks],
                "end": end,
            }
        )

    plan_menus = []
    for menu in ordered:
        slug = menus[menu.id]
        background = png_dir / f"{slug}_background.png"
        assert render_background(menu).save(str(background)), background
        buttons = []
        by_id = {b.id: b for b in menu.buttons()}
        for button in menu.buttons():
            pictures = {}
            for state in ButtonState:
                path = png_dir / f"{slug}_{button.id[:8]}_{state.value}.png"
                assert render_button(button, state).save(str(path)), path
                pictures[state.value] = str(path)
            jump, audio, subtitle, extra = resolve_actions(project, button.actions, titles, menus)
            notes += [f"{menu.name} / {button.label} : {n}" for n in extra]
            nav = {
                direction.value: (
                    button.navigation.get(direction) or button.id
                )  # None -> « ne bouge pas »
                for direction in __import__("bdstyler.models", fromlist=["Direction"]).Direction
            }
            assert all(target in by_id for target in nav.values())
            buttons.append(
                {
                    "id": button.id,
                    "label": button.label,
                    "x": button.rect.x,
                    "y": button.rect.y,
                    "w": button.rect.width,
                    "h": button.rect.height,
                    "pictures": pictures,
                    "action": jump,
                    "audio": audio,
                    "subtitle": subtitle,
                    "nav": nav,
                }
            )
        default = menu.default_button()
        plan_menus.append(
            {
                "id": slug,
                "name": menu.name,
                "background": str(background),
                "size": list(menu.size),
                "default": default.id if default else None,
                "buttons": buttons,
            }
        )
    return {
        "volume_label": project.disc.volume_label,
        "fps": [project.disc.frame_rate.numerator, project.disc.frame_rate.denominator],
        "first_play": action_string(project, project.first_play, titles, menus),
        "title_key": f"menu:{menus[main.id]}" if main else None,
        "titles": plan_titles,
        "menus": plan_menus,
        "notes": notes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--project", type=Path, help="fichier .bdstyler à compiler")
    source.add_argument("--media", type=Path, help="dossier des médias de test (projet d'exemple)")
    parser.add_argument("--out", type=Path, required=True, help="dossier de sortie du plan")
    args = parser.parse_args()

    app = QGuiApplication([])
    project = load_project(args.project) if args.project else build_sample_project(args.media)
    args.out.mkdir(parents=True, exist_ok=True)
    plan = build_plan(project, args.out)
    (args.out / "plan.json").write_text(
        json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    n_png = len(list((args.out / "png").glob("*.png")))
    print(
        f"plan : {args.out / 'plan.json'}  ({len(plan['titles'])} titres, {len(plan['menus'])} menus, {n_png} PNG)"
    )
    for note in plan["notes"]:
        print("  note :", note)
    del app
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
