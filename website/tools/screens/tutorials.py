"""The steps of the tutorials, done as their texts say, and photographed.

One function for each text of ``website/tutorials/``: it goes through the same steps, by the
methods that the buttons and the menus of BDStyler call. The pictures bear the name of the tutorial
followed by that of the step.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from .films import assemble
from .stage import (
    STEP,
    Stage,
    bench,
    canvas,
    choose,
    file_page,
    scroll_to,
    shelf,
    widen,
    write,
)


# -------------------------------------------------------------------------- what several of them do
def _new_page(window: Any, key: str, variant: str = "") -> Any:
    """The page "New" of the File view, with a template and one of its schemes chosen."""
    window.new_project()
    page = window._backstage
    page.gallery.setCurrentRow(page.gallery.values().index(key))
    if variant:
        page.variants.select_variant(variant)
    return page


def _scroll_to_looks(window: Any) -> None:
    """Scrolls the panel of a button to its section "Appearance (3 states)"."""
    from PySide6.QtWidgets import QGroupBox

    from bdstyler.i18n import tr

    boxes = window._props.findChildren(QGroupBox)
    looks = next(box for box in boxes if box.title() == tr("Apparence (3 états)"))
    scroll_to(window._props, looks.parentWidget())


def _texts(menu: Any) -> list[Any]:
    from bdstyler.models import TextElement

    return [element for element in menu.elements if isinstance(element, TextElement)]


def _name(window: Any, menu: Any, *texts: str) -> None:
    """Writes the texts of a menu, in their order."""
    for element, text in zip(_texts(menu), texts, strict=False):
        write(window, element, "text", text)


def _label(window: Any, buttons: Sequence[Any], labels: Sequence[str]) -> None:
    for button, label in zip(buttons, labels, strict=True):
        write(window, button, "label", label)


def _place(window: Any, element: Any, x: int, y: int, width: int, height: int) -> None:
    """What the four boxes of "Position" do."""
    from bdstyler.gui import operations
    from bdstyler.models import Rect

    menu = window.current_scene().menu_id
    operations.set_geometries(
        window.document, menu, {element.id: Rect(x, y, width, height)}, text="Move"
    )


def _set_menu(window: Any, field: str, value: Any) -> None:
    """Changes a field of the menu that is open, as the panel on the right does."""
    from bdstyler.gui.commands import SetFieldCommand

    document, menu = window.document, window.current_scene().menu_id
    document.undo_stack.push(SetFieldCommand.for_menu(document, menu, field, value, "Menu"))


def _sections(window: Any, menus: int, titles: int, layers: int) -> None:
    """Shares the panel on the left out between its three parts."""
    window._navigation.splitter.setSizes([menus, titles, layers])


def _open(window: Any, button: Any) -> tuple[Any, Any]:
    """Opens the list of a button; gives it, and its place in the window. The screen of this
    platform is too small for the place that Qt gives it."""
    from PySide6.QtCore import QPoint

    menu = button.menu() or button.defaultAction().menu()
    place = button.mapTo(window, QPoint(0, button.height() + 2))
    menu.popup(button.mapToGlobal(QPoint(0, button.height())))
    return menu, QPoint(min(place.x(), window.width() - menu.sizeHint().width() - 8), place.y())


def _tool(window: Any, action: Any) -> Any:
    """The button of a command in the toolbar."""
    from PySide6.QtWidgets import QToolButton

    buttons = window._toolbar.findChildren(QToolButton)
    return next(button for button in buttons if button.defaultAction() is action)


def _action(kind: str, **target: Any) -> Any:
    """An action of a button: ``_action("JUMP_TITLE", title_id=…)``."""
    from bdstyler.models import Action, ActionKind

    return Action(kind=ActionKind[kind], **target)


def _press(stage: Stage, window: Any, *names: str) -> None:
    """Presses keys of the remote control of the simulation: "Down", "Return", "End"…"""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    for name in names:
        QApplication.sendEvent(window.current_view(), stage.tools.key(Qt.Key[f"Key_{name}"]))
        stage.settle()


def _answer(stage: Stage, ask: Callable[[], object], look: Callable[[Any], None]) -> None:
    """Does what opens a box that waits for an answer; ``look`` is given the box, then "Yes"."""
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QMessageBox

    def answer() -> None:
        box = QApplication.activeModalWidget()
        assert isinstance(box, QMessageBox), box
        look(box)
        box.button(QMessageBox.StandardButton.Yes).click()

    QTimer.singleShot(300, answer)
    ask()


# --------------------------------------------------------------------------- the nine tutorials
def first_disc(stage: Stage) -> None:
    """The holiday disc: a film, two extras, a photograph behind the menu."""
    words = stage.words
    film, *extras = stage.holiday_films()
    window = stage.open_window(size=(1180, 700))
    _new_page(window, "movie-bonuses", "navy")
    stage.shoot(window, "first-disc-template", file_page(window, 48, 652), STEP)
    window.close()

    window = stage.bench()
    window.new_from_template("movie-bonuses", "navy")
    titles = window.document.project.titles
    stage.choose_video(window, titles[0].id, film)
    window.add_title_paths(extras)
    _shoot_titles(stage, window, "first-disc-titles")
    window.remove_empty_slots()

    main = window.document.project.main_menu()
    _name(window, main, words["title"], words["subtitle"])
    choose(window, _texts(main)[:1])
    window._format_pane.show_page("properties")
    stage.shoot(window, "first-disc-text", bench(window), STEP)

    write(window, _texts(main)[1], "color", _texts(main)[0].color)
    window.set_background(image_path=stage.picture("sunset", words["background"]))
    window._show_background()
    stage.shoot(window, "first-disc-photo", bench(window), STEP)
    stage.cover(window, "first-disc")

    chapters = window.document.project.menus[1]
    window.open_menu(chapters.id)
    _label(window, chapters.buttons()[:4], words["chapters"])
    window.show_title(titles[0].id)
    editor = window._title_panel.chapters
    editor.table.selectRow(2)
    editor.preview.seek(125_000, now=True)  # the first pictures come from black
    stage.wait(lambda: _seen(editor.preview), "the picture of the chapter", 30)
    scroll_to(window._title_panel, window._title_panel.chapters_box)
    stage.shoot(window, "first-disc-chapters", bench(window), STEP)
    window.close()


def _seen(preview: Any) -> bool:
    """Whether the picture asked for is there."""
    from PySide6.QtGui import QColor

    image = preview.current_image()
    return image is not None and QColor(image.pixel(image.rect().center())).lightness() > 30


def _shoot_titles(stage: Stage, window: Any, name: str) -> None:
    """The panel on the left, with all of its titles, and the beginning of the menu."""
    height = window.height()
    window.resize(window.width(), 760)
    widen(window, 360)
    window._navigation.splitter.setSizes([110, 290, 240])
    window.zoom_fit()
    stage.shoot(window, name, shelf(window, 660, 400), STEP)
    widen(window, 0)
    window.resize(window.width(), height)
    window.zoom_fit()


def wedding(stage: Stage) -> None:
    """Four long parts that follow each other, a photograph faded behind the names."""
    from bdstyler.gui.properties_panel import ActionsEditor
    from bdstyler.models import ActionKind, ElementKind, FitMode

    words = stage.words["wedding"]
    minutes = ((2, 40), (3, 25), (4, 45), (1, 50))
    films = [
        stage.make(words["project"], name, part, times=times)
        for name, (part, times) in zip(words["films"], minutes, strict=True)
    ]
    window = stage.bench()
    window.new_from_template("wedding", "blush")
    window.add_title_paths(films)
    _shoot_titles(stage, window, "wedding-titles")

    main = window.document.project.main_menu()
    _name(window, main, words["names"], words["date"])
    photo = stage.picture("photo-1", words["photo"], words["project"])
    image = main.get_element(window.add_element(ElementKind.IMAGE, photo))
    _place(window, image, 0, 0, 1920, 1080)
    write(window, image, "fit", FitMode.COVER)
    write(window, image, "opacity", 30)
    window.reorder("back")
    write(window, image, "locked", True)
    choose(window, [image])
    window._format_pane.show_page("style")
    stage.shoot(window, "wedding-photo", bench(window), STEP)
    stage.cover(window, "wedding")

    everything = next(b for b in main.buttons() if b.actions[0].kind is ActionKind.PLAY_TITLES)
    choose(window, [everything])
    window._format_pane.show_page("properties")
    stage.settle()  # the editor of the actions of the button selected before is gone
    (editor,) = window._props.findChildren(ActionsEditor)
    scroll_to(window._props, editor, 40)  # the action and the titles that it plays
    stage.shoot(window, "wedding-play-all", bench(window), STEP)

    dialog = stage.burn_dialog(window, _image(stage, words["project"]), size=24_200_000_000)
    dialog.copies_spin.setValue(5)
    stage.shoot(dialog, "wedding-copies", None, STEP)
    dialog.close()
    window.close()


def series(stage: Stage) -> None:
    """Six episodes and a film about them, which gets its own button."""
    words = stage.words["series"]
    project = words["project"]
    films = [
        stage.make(project, words["film"].format(number=number), 1 + number % 4, times=25)
        for number in range(1, 7)
    ]
    films.append(stage.make(project, words["extra"], 2, times=12))
    window = stage.bench()
    window.new_from_template("series", "violet")
    window.add_title_paths(films)
    _shoot_titles(stage, window, "series-titles")

    main = window.document.project.main_menu()
    write(window, _texts(main)[1], "text", words["title"])
    everything, *episodes = main.buttons()
    _label(window, episodes, words["episodes"])
    choose(window, [everything])
    window.duplicate_selection()
    copy = main.get_element(window.current_scene().selected_ids()[0])
    _place(window, copy, 640, everything.rect.y, everything.rect.width, everything.rect.height)
    write(window, copy, "label", words["extra"])
    extra = window.document.project.titles[-1]
    write(window, copy, "actions", [_action("JUMP_TITLE", title_id=extra.id)])
    choose(window, [copy])
    window._format_pane.show_page("properties")
    height = window.height()
    window.resize(window.width(), 760)  # down to the title that the button plays
    window.zoom_fit()
    stage.shoot(window, "series-button", bench(window), STEP)
    window.resize(window.width(), height)
    window.zoom_fit()
    stage.cover(window, "series")

    window.auto_navigation()
    window.act_links.setChecked(True)
    window._format_pane.show_page("navigation")
    stage.shoot(window, "series-arrows", bench(window), STEP)
    window.act_links.setChecked(False)

    window.update_size_gauge()
    opened = _open(window, window._toolbar.gauge)
    stage.shoot(window, "series-size", (396, 48, 640, 360), STEP, over=opened)
    opened[0].close()
    window.close()


def languages(stage: Stage) -> None:
    """A film with two sounds and two sets of subtitles, and the menu that chooses them."""
    from bdstyler.gui import operations
    from bdstyler.gui.properties_panel import ActionsEditor

    words = stage.words["languages"]
    project = words["project"]
    film = stage.make(project, project, 2, 1, 4, 3, languages=words["tracks"])
    lines = "1\n00:00:02,000 --> 00:00:05,000\n…\n"
    subtitles = [film.with_suffix(f".{code}.srt") for code in words["codes"]]
    for path in subtitles:
        path.write_text(lines, encoding="utf-8")
    window = stage.bench()
    window.new_from_template("movie", "midnight")
    document = window.document
    title = document.project.titles[0]
    stage.choose_video(window, title.id, film)
    main, chapters = document.project.menus
    _name(window, main, words["title"], words["subtitle"])
    sea = stage.picture("photo-1", words["background"], project, night=150)
    window.set_background(image_path=sea)

    panel = window._title_panel
    panel.choose_subtitle_files = lambda: subtitles
    panel.add_subtitle_button.click()
    window.show_title(title.id)
    window.resize(window.width(), 720)
    window.zoom_fit()
    scroll_to(panel, panel.audio_tracks, 40)
    stage.shoot(window, "languages-tracks", bench(window), STEP)
    window.resize(window.width(), 600)
    window.zoom_fit()

    window.new_menu()
    menu = document.project.menus[-1]
    _set_menu(window, "name", words["menu"])
    window.set_background(image_path=sea)
    operations.paste_elements(document, menu.id, chapters.elements)
    _name(window, menu, words["heading"])
    choose(window, menu.buttons()[3:6])
    window.delete_selection()
    buttons = menu.buttons()
    _label(window, buttons[:3], words["buttons"])
    for button, sound, text in zip(buttons, (1, 2, 2), (None, None, 1), strict=False):
        chosen = [
            _action("SET_AUDIO", stream_number=sound),
            _action("SET_SUBTITLE", stream_number=text),
            _action("JUMP_MENU"),
        ]
        write(window, button, "actions", chosen)
    window.auto_navigation()
    operations.set_default_button(document, menu.id, buttons[0].id)
    choose(window, buttons[2:3])
    window._format_pane.show_page("properties")
    stage.settle()  # the editor of the actions of the button selected before is gone
    (editor,) = window._props.findChildren(ActionsEditor)
    scroll_to(window._props, editor, 40)  # the list of the actions and the settings of the first
    stage.shoot(window, "languages-button", bench(window), STEP)
    stage.cover(window, "languages", menu)

    window.open_menu(main.id)
    play, second = main.buttons()
    choose(window, [second])
    window.duplicate_selection()
    copy = main.get_element(window.current_scene().selected_ids()[0])
    step = second.rect.y - play.rect.y
    _place(window, copy, second.rect.x, second.rect.y + step, second.rect.width, second.rect.height)
    write(window, copy, "label", words["menu"])
    write(window, copy, "actions", [_action("JUMP_MENU", menu_id=menu.id)])
    window.auto_navigation()
    choose(window, [copy])
    window._format_pane.show_page("properties")
    window._props.verticalScrollBar().setValue(0)
    stage.shoot(window, "languages-main", bench(window), STEP)

    window.open_menu(menu.id)
    window.act_simulation.setChecked(True)
    for pane in (window.act_navigation_pane, window.act_format_pane):
        pane.setChecked(False)
    window.zoom_fit()
    _press(stage, window, "Right", "Right", "Return", "Return")
    stage.shoot(window, "languages-simulation", canvas(window, margin=0), STEP)
    window.close()


def look(stage: Stage) -> None:
    """The colours of a template changed, a title with an outline, a badge, the three states."""
    from PySide6.QtCore import QPointF
    from PySide6.QtWidgets import QTabBar

    from bdstyler.models import ButtonState, ElementKind, ShapeKind, TextAlign

    words = stage.words["look"]
    window = stage.bench()
    window.new_from_template("concert", "neon")
    main = window.document.project.main_menu()
    _name(window, main, words["title"], words["artist"])
    dialog = window.edit_palette()
    dialog.select_variant("embers")
    stage.shoot(dialog, "look-palette", None, STEP)
    dialog.accept()
    stage.settle()
    window.set_background(image_path=stage.picture("lights", words["background"], words["project"]))

    title = _texts(main)[0]
    write(window, title, "outline_width", 8)
    write(window, title, "outline_color", "#2A0E04")
    write(window, title, "shadow", True)
    write(window, title, "shadow_blur", 14)
    write(window, _texts(main)[1], "color", "#FFC078")
    choose(window, [title])
    window._format_pane.show_page("style")
    stage.shoot(window, "look-text", bench(window), STEP)

    badge = main.get_element(
        window.add_element(ElementKind.SHAPE, at=QPointF(1660, 220), shape=ShapeKind.STAR)
    )
    _place(window, badge, 1490, 40, 350, 350)
    write(window, badge, "fill", "#FFD60A")
    write(window, badge, "gradient", True)
    write(window, badge, "gradient_color", "#FF6B1A")
    write(window, badge, "rotation", 12)
    write(window, badge, "shadow", True)
    choose(window, [badge])
    stage.shoot(window, "look-shape", bench(window), STEP)
    text = main.get_element(window.add_element(ElementKind.TEXT, at=QPointF(1665, 225)))
    write(window, text, "text", words["badge"])
    _place(window, text, 1490, 185, 350, 80)
    write(window, text, "align", TextAlign.CENTER)
    write(window, text, "font.size", 40)
    write(window, text, "color", "#2A0E04")

    window.act_badges.setChecked(False)
    window.state_actions[ButtonState.SELECTED].trigger()
    choose(window, main.buttons()[:1])
    window._props.findChild(QTabBar).setCurrentIndex(1)
    scroll_to(window._props, window._props.findChild(QTabBar), 60)
    stage.shoot(window, "look-states", bench(window), STEP)
    stage.cover(window, "look")
    window.close()


def scratch(stage: Stage) -> None:
    """An empty page: a picture, a title, a band, a button made three times more, the arrows."""
    from PySide6.QtCore import QPointF

    from bdstyler.models import ElementKind, TextAlign

    words = stage.words["scratch"]
    films = [
        stage.make(words["project"], f"{number} - {name}", number)
        for number, name in enumerate(words["buttons"], 1)
    ]
    window = stage.bench()
    window.new_from_template("blank")
    window.add_title_paths(films)
    window.act_safe.setChecked(True)
    garden = stage.picture("photo-3", words["background"], words["project"], night=60)
    window.set_background(image_path=garden)
    main = window.document.project.main_menu()

    title = main.get_element(window.add_element(ElementKind.TEXT, at=QPointF(960, 220)))
    write(window, title, "text", words["title"])
    _place(window, title, 160, 300, 1600, 160)
    write(window, title, "font.size", 120)
    write(window, title, "align", TextAlign.CENTER)
    write(window, title, "shadow", True)
    window._format_pane.show_page("style")
    stage.shoot(window, "menu-from-scratch-title", bench(window), STEP)

    band = main.get_element(window.add_element(ElementKind.SHAPE, at=QPointF(960, 860)))
    _place(window, band, 0, 760, 1920, 200)
    write(window, band, "fill", "#0B1A2BB3")
    write(window, band, "corner_radius", 0)

    first = main.get_element(window.add_element(ElementKind.BUTTON, at=QPointF(330, 860)))
    _place(window, first, 140, 810, 370, 100)
    write(window, first, "label", words["buttons"][0])
    _scroll_to_looks(window)  # the three states are under the font and its effects
    stage.shoot(window, "menu-from-scratch-button", bench(window), STEP)
    window._props.verticalScrollBar().setValue(0)  # back to the top for the next pictures

    for label in words["buttons"][1:]:
        window.duplicate_selection()
        copy = main.get_element(window.current_scene().selected_ids()[0])
        write(window, copy, "label", label)
    last = main.buttons()[-1]
    _place(window, last, 1410, 830, 370, 100)
    choose(window, main.buttons())
    opened = _open(window, _tool(window, window._align_menu.menuAction()))
    stage.shoot(window, "menu-from-scratch-align", (256, 48, 640, 420), STEP, over=opened)
    opened[0].close()
    window.align("top")
    window.distribute("horizontal")
    titles = window.document.project.titles
    for button, film in zip(main.buttons(), titles, strict=True):
        write(window, button, "actions", [_action("JUMP_TITLE", title_id=film.id)])
    window.auto_navigation()
    window.act_links.setChecked(True)
    choose(window, main.buttons()[:1])
    window._format_pane.show_page("navigation")
    stage.shoot(window, "menu-from-scratch-arrows", bench(window), STEP)
    stage.cover(window, "menu-from-scratch")
    window.close()


def _travel_disc(stage: Stage) -> tuple[Any, Path]:
    """The disc of a trip in four short films; its window, and its folder."""
    words = stage.words["travel"]
    project = words["project"]
    films = [
        assemble([stage.films / f"short-{number}.mp4"], stage.film(f"{number} - {stop}", project))
        for number, stop in enumerate(words["stops"], 1)
    ]
    window = stage.bench()
    window.new_from_template("travel", "forest")
    window.add_title_paths(films)
    main = window.document.project.main_menu()
    _name(window, main, words["title"], words["subtitle"])
    _label(window, main.buttons()[: len(films)], words["stops"])
    return window, stage.save_disc(window, project)


def _image(stage: Stage, folder: str, name: str = "BDSTYLER") -> Path:
    """The ISO image of the disc of the trip in another folder: a disc is a disc."""
    project = stage.words["travel"]["project"]
    made = stage.film(project, project).with_name("BDSTYLER.iso")
    if not made.exists():
        window, _folder = _travel_disc(stage)
        _compile(stage, window).close()
        window.close()
    copy = stage.film(name, folder).with_name(f"{name}.iso")  # a name may hold dots
    copy.parent.mkdir(parents=True, exist_ok=True)
    if not copy.exists():
        shutil.copyfile(made, copy)
    return copy


def _compile(stage: Stage, window: Any) -> Any:
    """The dialog of a compilation that has ended, with its ISO image."""
    from bdstyler.gui.compile_dialog import Phase

    for old in window.document.path.parent.glob("BDSTYLER*"):  # of a run before
        shutil.rmtree(old) if old.is_dir() else old.unlink()
    dialog = window.compile_disc()
    stage.settle()
    dialog.iso_check.setChecked(True)
    assert dialog.start(), "the compilation did not start"
    stage.wait(lambda: dialog.phase is Phase.FINISHED, "the end of the compilation", 600)
    return dialog


def test_disc(stage: Stage) -> None:
    """A disc compiled and examined, burned twice on a rewritable disc, then on a final one."""
    from bdstyler.burn.mmc import PROFILE_BD_RE

    window, folder = _travel_disc(stage)
    stage.cover(window, "test-disc")
    dialog = window.compile_disc()
    w, h = dialog.width(), dialog.height()
    stage.shoot(dialog, "test-disc-checks", (0, 0.4 * h, w, 0.6 * h), STEP)
    dialog.close()
    dialog = _compile(stage, window)
    dialog.diagnose_button.click()
    stage.wait(
        lambda: window.diagnosis_dialog is not None and window.diagnosis_dialog.found is not None,
        "the diagnosis",
        120,
    )
    stage.shoot(window.diagnosis_dialog, "test-disc-diagnosis", None, STEP)
    window.diagnosis_dialog.close()
    dialog.close()

    image = folder / "BDSTYLER.iso"
    trial = stage.burn_dialog(window, image, profile=PROFILE_BD_RE)
    trial.start()
    _burned(stage, trial)
    stage.drive.ejected = False  # the same disc, pushed back into the drive
    stage.wait(trial.burn_button.isEnabled, "the look at the same disc", 60)
    _answer(
        stage,
        trial.start,
        lambda box: stage.shoot(trial, "test-disc-erase", None, STEP, over=(box, None)),
    )
    _burned(stage, trial)
    trial.close()
    final = stage.burn_dialog(window, image)
    final.start()
    _burned(stage, final)
    stage.shoot(final, "test-disc-verified", None, STEP)
    final.close()
    window.close()


def _burned(stage: Stage, dialog: Any) -> None:
    stage.wait(lambda: not dialog.is_running(), "the end of the simulated burn", 300)
    assert dialog.report is not None and dialog.report.verified, dialog.result_label.text()


def phone(stage: Stage) -> None:
    """The menu that a phone makes for eight videos, and its image burned by a computer.

    The phone offers no choice of colors: it takes the first ones of the template. It names its
    image after the disc, with the date and the time (``films_disc.iso_name``).
    """
    from bdstyler.core.templates import build_template
    from bdstyler.gui.document import ProjectDocument

    words = stage.words["phone"]
    window = stage.bench()
    window.set_document(ProjectDocument(build_template("memories")))
    main = window.document.project.main_menu()
    _name(window, main, words["title"], words["subtitle"])
    _label(window, main.buttons(), words["videos"])
    stage.cover(window, "android")
    image = _image(stage, words["project"], f"{words['title']} 2026-12-20 18.32.07")
    dialog = stage.burn_dialog(window, image, size=6_300_000_000)
    stage.shoot(dialog, "android-burn", None, STEP)
    dialog.close()
    window.close()


def share(stage: Stage) -> None:
    """The menus of a gala kept as a template, and that template on the page "New"."""
    from bdstyler.gui.template_form import SaveTemplateDialog

    words = stage.words["share"]
    window = stage.bench()
    window.new_from_template("show", "black-gold")
    main = window.document.project.main_menu()
    _name(window, main, words["title"], words["subtitle"])
    stage.cover(window, "share-a-template")
    window.document.project.name = words["project"]
    dialog = SaveTemplateDialog(window.document.project, parent=window)
    dialog.name_edit.setText(words["template"])
    dialog.description_edit.setPlainText(words["description"])
    for edit, name in zip(
        (dialog.slot_edits[0], dialog.slot_edits[-1]), words["slots"], strict=True
    ):
        edit.setText(name)
    dialog.show()
    stage.shoot(dialog, "share-a-template-save", None, STEP)
    form = dialog.form()
    dialog.close()
    window.ask_new_template = lambda _project: form
    window.save_as_template()
    window.close()

    window = stage.open_window(size=(1180, 700))
    kept = window.template_store.templates()[0]
    _new_page(window, kept.key)
    stage.shoot(window, "share-a-template-new", file_page(window, 48, 652), STEP)
    window.template_store.delete(kept)  # the other tutorials do not have it
    window.close()


PARTS: dict[str, Callable[[Stage], None]] = {
    "first-disc": first_disc,
    "wedding": wedding,
    "series": series,
    "languages": languages,
    "look": look,
    "menu-from-scratch": scratch,
    "test-disc": test_disc,
    "android": phone,
    "share-a-template": share,
}
