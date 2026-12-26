"""Redoes the screenshots of the README and of the user guide (``docs/images/``) from the sources of
the application.

    .venv\\Scripts\\python tools\\make_screenshots.py --work "C:\\Movies\\Summer Holiday"
        [--language en] [--out docs\\images] [--scale 1.5] [--fonts FOLDER] [--only NAME[,NAME…]]

The application runs on Qt's "offscreen" platform and is photographed with ``QWidget.grab``: no
window appears, the real desktop and the system clipboard are never touched, and no optical drive
is asked anything: the burn that is photographed runs on a drive that exists in memory only.
The Windows fonts (Segoe UI…) are loaded from ``--fonts``, since the offscreen platform has none
(on another system, the fonts of the system).

The README and the English guide show the pictures of ``docs/images/``. ``--language`` makes those
of the guide in another language, in ``docs/images/<language>/``: the interface and the sample
disc are in that language (:data:`SAMPLES`), and the pictures are WebP files without loss, half as
heavy.

Steps:

1. **sample media** (ffmpeg) in ``WORK/media``: six three-minute 1080p videos of plain colour with
   silent AC-3 tracks, ``Day 1`` also with four chapters, a second audio track and two subtitle
   tracks (it is the one that is Blu-ray compliant, the others have to be converted);
2. **sample project** ``WORK/<its name>.bdstyler``, made from the "Series" template: its
   videos are added the way the window adds them (ffprobe analysis);
3. **screenshots** of the project reopened in the application: ``main-window.png``,
   ``title-panel.png`` (with the picture of the title, once ffmpeg has extracted it),
   ``color-palette.png`` (its colors and the variants of its template),
   ``popup-menu.png`` (the pop-up menu of ``Day 1``, in the editor),
   ``start-page.png`` (the templates, in the File view) and ``simulation.png``;
4. a **real compilation** (encoding, ``BDMV/`` folder, ISO image) in the dialog of the
   application, photographed when it ends (``compile-dialog.png``); then the burn of that image
   in the dialog of the application, photographed while it writes (``burn-dialog.png``) — on a
   simulated drive (:mod:`bdstyler.burn.simulator`) that bears the name of the drive of
   BDStyler's own trials and goes at the pace of a real one at 2×; then the diagnosis of the disc
   that was written (``diagnosis.png``).

``--work`` is required: **its path is visible** in the compile, burn and diagnosis dialogs, so
take a neutral one (nothing with a user name). The folder must be empty or missing; the disc written
by step 4 stays in it, which is why a second run needs ``--clean``: it removes what a previous run
made there (the media, the project, the disc folder, its image and the two files beside the
image), and nothing else.
``--only`` makes some of the images only (the compilation is the slow one, about two minutes).
Each image is framed by a thin gray line, so that a window does not melt into the page (light or
dark).
Return code: 0 if every image was made.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QEvent, QEventLoop, QLocale, QRect, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QKeyEvent, QPainter
from PySide6.QtWidgets import QApplication, QTextBrowser, QWidget

from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.job import BD_1X_BYTES, Drive
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.core.pipeline import Outcome
from bdstyler.core.project_io import FILE_EXTENSION
from bdstyler.core.settings import SettingsStore
from bdstyler.core.standard_popup import popups_follow
from bdstyler.core.templates import build_template
from bdstyler.core.user_templates import TemplateStore
from bdstyler.gui import screen_fit
from bdstyler.gui.app import create_application, install_language
from bdstyler.gui.compile_dialog import CompileDialog, Phase
from bdstyler.gui.design.dialog import ShellDialog
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.frame_loader import stop_all_jobs
from bdstyler.gui.frame_preview import PreviewState
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.shell.inspector import PROPERTIES
from bdstyler.i18n import tr
from bdstyler.models import ActionKind, Button, Project, TextElement

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Sample:
    """What is written on the sample disc, in a language (the interface has its own catalog)."""

    locale: str  # the one that writes the numbers of the interface
    name: str  # of the project, and the title of its main menu, which has room for 14 letters
    volume: str  # the volume label of the disc: its folder and its image
    subtitle: str  # the line under the title
    day: str  # the names of the six videos
    chapters: tuple[str, str, str, str]  # of the first one
    tracks: tuple[str, str]  # the languages of its sounds and of its subtitles

    @property
    def days(self) -> tuple[str, ...]:
        return tuple(self.day.format(number=number) for number in range(1, len(LENGTHS) + 1))

    @property
    def own_files(self) -> tuple[str, ...]:
        """What the tool makes in the work folder, and what ``--clean`` removes (nothing else)."""
        image = f"{self.volume}.iso"
        companions = (f"{image}{suffix}" for suffix in IMAGE_COMPANIONS)
        return ("media", f"{self.name}{FILE_EXTENSION}", self.volume, image, *companions)


SAMPLES = {
    "en": Sample(
        "en_US", "Summer Holiday", "SUMMER_HOLIDAY", "Six days by the sea", "Day {number}",
        ("Arrival", "The beach", "The hike", "Sunset"), ("eng", "fra"),
    ),
    "fr": Sample(
        "fr_FR", "Vacances d'été", "VACANCES_D_ETE", "Six jours au bord de la mer", "Jour {number}",
        ("L'arrivée", "La plage", "La randonnée", "Le coucher de soleil"), ("fra", "eng"),
    ),
    "de": Sample(
        "de_DE", "Sommerurlaub", "SOMMERURLAUB", "Sechs Tage am Meer", "Tag {number}",
        ("Ankunft", "Am Strand", "Die Wanderung", "Sonnenuntergang"), ("deu", "eng"),
    ),
    "es": Sample(
        "es_ES", "Nuestro verano", "NUESTRO_VERANO", "Seis días junto al mar", "Día {number}",
        ("La llegada", "La playa", "La excursión", "La puesta de sol"), ("spa", "eng"),
    ),
    "it": Sample(
        "it_IT", "Vacanze estive", "VACANZE_ESTIVE", "Sei giorni al mare", "Giorno {number}",
        ("L'arrivo", "La spiaggia", "L'escursione", "Il tramonto"), ("ita", "eng"),
    ),
}  # fmt: skip
#: What the application writes beside an ISO image: its checksum and its manifest (``udfkit``).
IMAGE_COMPANIONS = (".sha256", ".manifest.json")
#: The lengths of the six videos of the series, in seconds. The first one is the rich one.
LENGTHS = (190, 186, 183, 188, 181, 184)
CHAPTER_STARTS = (0, 47, 95, 142)
#: Its subtitles: when each is shown, and what it says.
CUES = ((4.0, 7.5), (52.0, 56.0), (100.0, 104.5), (148.0, 152.0))
SUBTITLES = {
    "eng": (
        "We finally made it.",
        "Look at the colour of that water!",
        "<i>Are we sure this is the right path?</i>",
        "Best holiday ever.",
    ),
    "fra": (
        "On y est enfin arrivés.",
        "Regardez la couleur de l'eau !",
        "<i>Êtes-vous sûrs que c'est le bon chemin ?</i>",
        "Les meilleures vacances.",
    ),
    "deu": (
        "Endlich sind wir da.",
        "Schaut euch die Farbe des Wassers an!",
        "<i>Sind wir sicher, dass das der richtige Weg ist?</i>",
        "Der schönste Urlaub aller Zeiten.",
    ),
    "spa": (
        "Por fin hemos llegado.",
        "¡Mirad qué color tiene el agua!",
        "<i>¿Seguro que es por aquí?</i>",
        "Las mejores vacaciones.",
    ),
    "ita": (
        "Finalmente siamo arrivati.",
        "Guardate che colore ha l'acqua!",
        "<i>Siamo sicuri che sia la strada giusta?</i>",
        "Le vacanze più belle di sempre.",
    ),
}
COLORS = ("0x16202e", "0x2a1f3d", "0x1f3d2a", "0x3d2a1f", "0x1f2a3d", "0x3d1f2a")
FONT_FILES = (
    "segoeui*.ttf", "seguisym.ttf", "arial*.ttf", "georgia*.ttf", "impact.ttf", "verdana*.ttf",
    "trebuc*.ttf",
)  # fmt: skip
# Size of the main window, in interface pixels (1.5 times more in the image). Its height makes the
# Properties panel, which scrolls, end between two rows instead of in the middle of one.
WINDOW = (1440, 940)
SIMULATION_HEIGHT = 780
# The report of the diagnosis ends on its first lines of "Details of the checks" (see fit_report).
DETAILS_LINES = 3
FRAME = QColor("#a6a6a6")
#: The usable part of the screen that the pictures are taken on: a Full HD one, a taskbar of 40 px
#: taken out. The offscreen platform has a screen of 800 × 600 (533 × 400 interface pixels at the
#: scale of the tool), where the dialogs that fit themselves to the screen would be photographed as
#: they are on a small one.
SCREEN = QRect(0, 0, 1920, 1040)
# The drive of the burn dialog: it exists in memory only, under the name and the letter of the drive
# on which BDStyler was tried, with a disc named as those that it burned. The dialog chooses 2x by
# itself, and the progress, which counts the time of the beginning, says about 2x at this pace. The
# picture is taken at this share of the bar.
BURNER = ("HL-DT-ST", "BD-RE BU40N", "D:")
BURNER_DISC = ("CMCMAG", "BA5", 0)
BURNER_SPEED = 2.3
BURN_SHOWN = 0.3
IMAGES = (
    "main-window", "title-panel", "popup-menu", "color-palette", "start-page", "simulation",
    "compile-dialog", "burn-dialog", "diagnosis",
)  # fmt: skip


class ScreenshotError(RuntimeError):
    """The tool cannot go on; the message says why."""


# --------------------------------------------------------------------------- #
# Sample media
# --------------------------------------------------------------------------- #
def remove_own_files(work: Path, sample: Sample) -> None:
    """What a previous run left in ``work``: its media, project, disc folder and ISO image (with
    the checksum and the manifest that the application writes beside it)."""
    for name in sample.own_files:
        path = work / name
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()


def run(command: list[str]) -> None:
    done = subprocess.run(
        command, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False
    )
    if done.returncode != 0:
        raise ScreenshotError(f"{Path(command[0]).name} failed: {done.stderr.strip()[-600:]}")


def srt(texts: tuple[str, ...]) -> str:
    def stamp(seconds: float) -> str:
        whole, millis = divmod(round(seconds * 1000), 1000)
        return f"{whole // 3600:02d}:{whole // 60 % 60:02d}:{whole % 60:02d},{millis:03d}"

    return "\n".join(
        f"{number}\n{stamp(start)} --> {stamp(end)}\n{text}\n"
        for number, ((start, end), text) in enumerate(zip(CUES, texts, strict=True), 1)
    )


def make_media(folder: Path, sample: Sample) -> list[Path]:
    """The six videos of the series in ``folder``; ``Day 1`` has two audio tracks, two subtitle
    tracks and four chapters, and is the only one that the analysis (ffprobe) finds compliant
    with the Blu-ray format (x264 "veryfast" gives a High profile, "ultrafast" a Constrained
    Baseline one, which has to be converted).
    """
    first, second = sample.tracks
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None or shutil.which("ffprobe") is None:
        raise ScreenshotError("ffmpeg and ffprobe cannot be found in the PATH.")
    folder.mkdir(parents=True, exist_ok=True)
    metadata = folder / "chapters.ffmeta"
    ends = (*CHAPTER_STARTS[1:], LENGTHS[0])
    metadata.write_text(
        ";FFMETADATA1\n"
        + "".join(
            f"[CHAPTER]\nTIMEBASE=1/1000\nSTART={start * 1000}\nEND={end * 1000}\ntitle={name}\n"
            for start, end, name in zip(CHAPTER_STARTS, ends, sample.chapters, strict=True)
        ),
        encoding="utf-8",
    )
    for language in sample.tracks:
        (folder / f"{language}.srt").write_text(srt(SUBTITLES[language]), encoding="utf-8")

    def source(kind: str, seconds: int) -> list[str]:
        return ["-f", "lavfi", "-i", f"{kind}:d={seconds}"]

    paths: list[Path] = []
    for name, seconds, color in zip(sample.days, LENGTHS, COLORS, strict=True):
        path = folder / f"{name}.mkv"
        video = ["-c:v", "libx264", "-profile:v", "high", "-level:v", "4.1", "-pix_fmt", "yuv420p"]
        picture = source(f"color=c={color}:s=1920x1080:r=24000/1001", seconds)
        if not paths:
            command = [
                ffmpeg, "-y", "-v", "error", *picture,
                *source("anullsrc=r=48000:cl=5.1", seconds),
                *source("anullsrc=r=48000:cl=stereo", seconds),
                "-i", str(folder / f"{first}.srt"), "-i", str(folder / f"{second}.srt"),
                "-i", str(metadata),
                "-map", "0:v", "-map", "1:a", "-map", "2:a", "-map", "3", "-map", "4",
                "-map_metadata", "5", "-map_chapters", "5",
                *video, "-preset", "veryfast",
                "-c:a:0", "ac3", "-b:a:0", "640k", "-c:a:1", "ac3", "-b:a:1", "192k", "-c:s", "srt",
                "-metadata:s:a:0", f"language={first}", "-metadata:s:a:1", f"language={second}",
                "-metadata:s:s:0", f"language={first}", "-metadata:s:s:1", f"language={second}",
                str(path),
            ]  # fmt: skip
        else:
            command = [
                ffmpeg, "-y", "-v", "error", *picture,
                *source("anullsrc=r=48000:cl=stereo", seconds),
                "-map", "0:v", "-map", "1:a", *video, "-preset", "ultrafast",
                "-c:a", "ac3", "-b:a", "192k", "-metadata:s:a:0", f"language={first}", str(path),
            ]  # fmt: skip
        run(command)
        paths.append(path)
    return paths


# --------------------------------------------------------------------------- #
# Sample project
# --------------------------------------------------------------------------- #
def sample_project(sample: Sample) -> Project:
    """The "Series" template, renamed: six days by the sea."""
    project = build_template("series")
    project.name = sample.name
    project.disc.volume_label = sample.volume
    renamed: dict[str, str] = {}  # the old name of a title -> its new one
    with popups_follow(project):  # their buttons to the other videos take the new names
        for title, name in zip(project.titles, sample.days, strict=True):
            renamed[title.name] = name
            title.name = name
    main = project.main_menu()
    if main is None:
        raise ScreenshotError("the template has no main menu")
    texts = sorted(
        (element for element in main.elements if isinstance(element, TextElement)),
        key=lambda element: element.font.size,
        reverse=True,
    )
    for text, words in zip(texts, (sample.name, sample.subtitle), strict=False):
        text.text = text.name = words
    for button in main.buttons():
        button.label = renamed.get(button.label, button.label)
    return project


def prepare_project(app: QApplication, work: Path, media: list[Path], sample: Sample) -> Path:
    """Adds the videos to the sample project the way the window does, and saves it."""
    path = work / f"{sample.name}{FILE_EXTENSION}"
    window = MainWindow(
        ProjectDocument(sample_project(sample)), restore_state=False, settings=SettingsStore()
    )
    window.resize(*WINDOW)
    window.show()
    settle(app)
    window.add_title_paths(media)
    if any(title.media is None for title in window.document.project.titles):
        raise ScreenshotError("the sample videos were not analyzed (is ffprobe working?)")
    # the first subtitles are shown from the start of the first day
    for number, track in enumerate(window.document.project.titles[0].subtitle_tracks):
        track.default = number == 0
    if not window.save_to(path):
        raise ScreenshotError(f"{path} cannot be written")
    window.close()
    window.deleteLater()
    settle(app)
    return path


# --------------------------------------------------------------------------- #
# The application, photographed
# --------------------------------------------------------------------------- #
def settle(app: QApplication, rounds: int = 8) -> None:
    for _ in range(rounds):
        app.processEvents()


def wait_until(app: QApplication, done: Callable[[], bool], what: str, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    while not done():
        if time.monotonic() > deadline:
            raise ScreenshotError(f"timeout while waiting for {what}")
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 50)
        time.sleep(0.02)


def key(code: Qt.Key) -> QKeyEvent:
    return QKeyEvent(QEvent.Type.KeyPress, code, Qt.KeyboardModifier.NoModifier)


class Shooter:
    """Takes the pictures: ``grab`` of a widget, a thin frame around it, a file in ``out`` (a PNG,
    or a WebP without loss)."""

    def __init__(self, app: QApplication, out: Path, scale: float, webp: bool = False) -> None:
        self.app, self.out, self.webp = app, out, webp
        self.frame = max(1, round(scale))  # a line of about one pixel for the page
        self.made: list[Path] = []

    def shoot(self, widget: QWidget, name: str) -> Path:
        settle(self.app)
        as_on_windows(widget)
        settle(self.app)
        picture = widget.grab().toImage()
        picture.setDevicePixelRatio(1.0)  # drawn pixel for pixel, not at its (smaller) logical size
        framed = QImage(
            picture.width() + 2 * self.frame,
            picture.height() + 2 * self.frame,
            QImage.Format.Format_RGB32,
        )
        framed.fill(FRAME)
        painter = QPainter(framed)
        painter.drawImage(self.frame, self.frame, picture)
        painter.end()
        path = self.out / (f"{name}.webp" if self.webp else f"{name}.png")
        self.out.mkdir(parents=True, exist_ok=True)
        # 100: a WebP without loss; 0: the most compressed PNG
        kind, quality = ("WEBP", 100) if self.webp else ("PNG", 0)
        if not framed.save(str(path), kind, quality):
            raise ScreenshotError(f"{path} cannot be written")
        print(
            f"  {path.name}: {framed.width()}x{framed.height()}, {path.stat().st_size // 1024} KiB"
        )
        self.made.append(path)
        return path


def as_on_windows(widget: QWidget) -> None:
    """The title bars BDStyler draws on Windows, which the offscreen platform does without."""
    if isinstance(widget, ShellDialog):
        widget.header.use_as_title_bar(True)
        widget.header.show()
    elif isinstance(widget, MainWindow):
        widget._header.set_custom_chrome(True)


def load_fonts(folder: Path) -> int:
    count = 0
    for pattern in FONT_FILES:
        for path in sorted(folder.glob(pattern)):
            if QFontDatabase.addApplicationFont(str(path)) >= 0:
                count += 1
    return count


def open_window(project: Path) -> MainWindow:
    # a folder of templates, empty, so that the windows offer to save and import templates
    templates = TemplateStore(project.parent / "config")
    window = MainWindow(restore_state=False, settings=SettingsStore(), template_store=templates)
    window.resize(*WINDOW)
    window.show()
    if not window.open_project_path(project):
        raise ScreenshotError(f"{project} cannot be opened")
    window.statusBar().clearMessage()
    return window


def select_button(window: MainWindow, label: str) -> Button:
    scene = window.current_scene()
    menu = scene.menu() if scene is not None else None
    button = next((b for b in menu.buttons() if b.label == label), None) if menu else None
    if scene is None or button is None:
        raise ScreenshotError(f"no button '{label}' in the main menu")
    scene.select_ids([button.id])
    return button


def wait_for_thumbnails(app: QApplication, window: MainWindow) -> None:
    """Waits for the pictures of the videos that the buttons of the main menu show: ffmpeg
    extracts them one after the other."""
    menu = window.document.project.main_menu()
    if menu is None:
        raise ScreenshotError("the project has no main menu")
    count = sum(button.thumbnail_title_id is not None for button in menu.buttons())
    loader = window._thumbnails
    wait_until(
        app, lambda: len(loader.frames_for(menu)) == count, "the pictures of the videos", 120
    )
    # the panel of the menus draws its pictures again a moment after they arrive
    timer = window._navigation._timer
    wait_until(app, lambda: not timer.isActive(), "the pictures of the panel of the menus", 30)


def shoot_window(shooter: Shooter, window: MainWindow, wanted: set[str]) -> None:
    wait_for_thumbnails(shooter.app, window)
    if "main-window" in wanted:
        select_button(window, tr("Tout lire"))
        window.statusBar().clearMessage()
        shooter.shoot(window, "main-window")
    if "title-panel" in wanted:
        window.show_title(window.document.project.titles[0].id)
        window.statusBar().clearMessage()
        # the picture of the title is extracted by ffmpeg in a thread: it is waited for
        preview = window._title_panel.chapters.preview
        wait_until(
            shooter.app, lambda: preview.state is PreviewState.SHOWN, "the picture of the title", 60
        )
        # the panel scrolls: its content is photographed whole, whatever the height of the window
        content = window._title_panel.widget()
        content.resize(content.width(), content.sizeHint().height())
        shooter.shoot(content, "title-panel")
        window._format_pane.show_page(PROPERTIES)
    if "simulation" in wanted:
        scene = window.current_scene()
        if scene is None:
            raise ScreenshotError("no menu is open")
        scene.select_ids([])
        window.act_simulation.setChecked(True)
        settle(shooter.app)
        scene.keyPressEvent(key(Qt.Key.Key_Return))  # "Play all": the first day, from its start
        scene.keyPressEvent(key(Qt.Key.Key_PageDown))  # its second chapter
        panes = (window.act_navigation_pane, window.act_format_pane)
        for pane in panes:
            pane.setChecked(False)  # the disc takes the whole window
        window.resize(WINDOW[0], SIMULATION_HEIGHT)  # a lower one: the disc is wider than high
        shooter.shoot(window, "simulation")
        window.resize(*WINDOW)
        for pane in panes:
            pane.setChecked(True)
        window.act_simulation.setChecked(False)


def shoot_popup(shooter: Shooter, window: MainWindow) -> None:
    """The pop-up menu that BDStyler makes for the first day, in the editor, the button of its
    second subtitles selected. The main menu is opened again after it."""
    document = window.document
    title = document.project.titles[0]
    window.edit_title_popup(title.id)
    scene = window.current_scene()
    if title.popup is None or scene is None or scene.menu_id != title.popup.id:
        raise ScreenshotError("the pop-up menu is not in the editor")
    scene.select_ids(
        [
            button.id
            for button in title.popup.buttons()
            for action in button.actions
            if action.kind is ActionKind.SET_SUBTITLE and action.stream_number == 2
        ]
    )
    window.statusBar().clearMessage()
    shooter.shoot(window, "popup-menu")
    main = document.project.main_menu()
    if main is not None:
        window.open_menu(main.id)
    settle(shooter.app)


def shoot_palette(shooter: Shooter, window: MainWindow) -> None:
    """The color palette of the sample project, made from the "Series" template."""
    dialog = window.edit_palette()
    shooter.shoot(dialog, "color-palette")
    dialog.reject()
    settle(shooter.app)


def shoot_start_page(shooter: Shooter, window: MainWindow) -> None:
    """The templates in the File view, as "New" shows them, the "Series" one chosen."""
    window.new_project()
    backstage = window._backstage
    assert backstage is not None
    backstage.gallery.setCurrentRow(backstage.gallery.values().index("series"))
    window.resize(WINDOW[0], SIMULATION_HEIGHT)
    shooter.shoot(window, "start-page")
    window.resize(*WINDOW)
    window.close_backstage()


def fit_report(view: QTextBrowser, heading: str, lines: int) -> None:
    """Grows or shrinks the dialog of ``view`` until the report ends ``lines`` lines after the
    first paragraph that reads ``heading``, whole lines only: the report goes on for hundreds of
    lines (the details of the checks), so the whole of it would make an image of 6000 pixels."""
    document = view.document()
    block = document.find(heading).block()
    if not block.isValid():
        return  # the report has changed: the dialog keeps its natural size
    for _ in range(lines):
        if block.next().isValid():
            block = block.next()
    end = document.documentLayout().blockBoundingRect(block).bottom() + document.documentMargin()
    dialog = view.window()
    dialog.resize(dialog.width(), dialog.height() + round(end) - view.viewport().height())


def shoot_burn_dialog(shooter: Shooter, compiling: CompileDialog) -> None:
    """The burn of the image just compiled, photographed while it writes: on a drive that exists
    in memory only, opened by the "Burn the disc" button as a real one would be."""
    app = shooter.app
    megabyte = 1_000_000
    simulated = SimulatedDrive(
        vendor=BURNER[0],
        product=BURNER[1],
        media_id=BURNER_DISC,
        settle_polls=0,
        seconds_per_megabyte=megabyte / (BURNER_SPEED * BD_1X_BYTES),
    )

    def open_drive(_: Drive) -> SimulatedDrive:
        simulated.closed = False
        return simulated

    drive = Drive("simulated:0", " ".join(BURNER[:2]), BURNER[2])
    compiling.burn_backend = lambda: MmcBackend(lambda: [drive], open_drive)
    compiling.burn_button.click()
    dialog = compiling.burn_dialog
    if dialog is None:
        raise ScreenshotError("the burn dialog did not open")
    wait_until(app, dialog.burn_button.isEnabled, "the look at the simulated drive", 60)
    if not dialog.start():
        raise ScreenshotError("the simulated burn did not start")
    bar = dialog.progress_bar
    wait_until(app, lambda: bar.value() >= BURN_SHOWN * bar.maximum(), "the simulated burn", 600)
    if not dialog.is_running():
        raise ScreenshotError("the simulated burn ended before its picture")
    shooter.shoot(dialog, "burn-dialog")
    wait_until(app, lambda: not dialog.is_running(), "the end of the simulated burn", 1800)
    if dialog.report is None or not dialog.report.verified:
        raise ScreenshotError("the simulated burn failed: " + dialog.result_label.text())
    dialog.stop_looking(5.0)
    dialog.close()
    settle(app)


def compile_and_diagnose(shooter: Shooter, window: MainWindow, wanted: set[str]) -> None:
    """A real compilation in the dialog, the burn of its image on a simulated drive, then the
    diagnosis of what was written."""
    app = shooter.app
    dialog = window.compile_disc()
    settle(app)
    if not isinstance(dialog, CompileDialog) or not dialog.start():
        raise ScreenshotError("the compilation did not start")
    wait_until(app, lambda: dialog.phase is Phase.FINISHED, "the end of the compilation", 1800)
    report = dialog.report
    if report is None or report.outcome is not Outcome.SUCCEEDED:
        raise ScreenshotError(f"the compilation failed: {report.message if report else '?'}")
    if "compile-dialog" in wanted:
        shooter.shoot(dialog, "compile-dialog")
    if "burn-dialog" in wanted:
        shoot_burn_dialog(shooter, dialog)
    if "diagnosis" in wanted:
        dialog.diagnose_button.click()
        wait_until(
            app,
            lambda: (
                window.diagnosis_dialog is not None and window.diagnosis_dialog.found is not None
            ),
            "the diagnosis",
            600,
        )
        diagnosis = window.diagnosis_dialog
        assert diagnosis is not None
        if diagnosis.found is not None and diagnosis.found.problems:
            raise ScreenshotError("the disc has problems: " + "; ".join(diagnosis.found.problems))
        fit_report(diagnosis.report_view, tr("Détail des contrôles"), DETAILS_LINES)
        shooter.shoot(diagnosis, "diagnosis")


# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="make_screenshots", description="Redoes the screenshots of the README and the guide."
    )
    parser.add_argument("--work", type=Path, required=True, help="empty or missing work folder")
    parser.add_argument("--language", choices=list(SAMPLES), default="en")
    parser.add_argument(
        "--out", type=Path, help="docs/images by default, or its folder of the language"
    )
    parser.add_argument("--scale", type=float, default=1.5, help="pixels per interface pixel")
    parser.add_argument(
        "--fonts",
        type=Path,
        default=Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
        help="folder of the fonts to load (Segoe UI, Arial, Georgia, Impact, Verdana, Trebuchet)",
    )
    parser.add_argument("--only", default=",".join(IMAGES), help="comma-separated image names")
    parser.add_argument(
        "--clean", action="store_true", help="first removes what a previous run made in --work"
    )
    args = parser.parse_args(argv)
    wanted = {name.strip() for name in args.only.split(",") if name.strip()}
    unknown = wanted - set(IMAGES)
    if unknown:
        parser.error(f"unknown image(s): {', '.join(sorted(unknown))}; known: {', '.join(IMAGES)}")
    work: Path = args.work.resolve()
    sample, english = SAMPLES[args.language], args.language == "en"
    images = ROOT / "docs" / "images"
    out: Path = args.out or (images if english else images / args.language)
    if args.clean:
        remove_own_files(work, sample)
    if work.exists() and any(work.iterdir()):
        left = ", ".join(sorted(path.name for path in work.iterdir())[:6])
        parser.error(
            f"{work} is not empty ({left}); --clean removes what a previous run made, no more"
        )

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_SCALE_FACTOR"] = str(args.scale)
    try:
        print("Sample media...")
        media = make_media(work / "media", sample)
        app = create_application(["make_screenshots"])
        screen_fit.available_geometry = lambda widget: SCREEN
        if not load_fonts(args.fonts):
            print(
                f"Warning: no font in {args.fonts}: the images use the fonts of this system.",
                file=sys.stderr,
            )
        app.setFont(QFont("Segoe UI", 9))
        install_language(app, args.language, [args.language])
        QLocale.setDefault(QLocale(sample.locale))  # "5.0 min", not as the system writes it
        print("Sample project...")
        project = prepare_project(app, work, media, sample)
        shooter = Shooter(app, out, args.scale, webp=not english)
        window = open_window(project)
        print("Screenshots...")
        shoot_window(shooter, window, wanted)
        if "popup-menu" in wanted:
            shoot_popup(shooter, window)
        if "color-palette" in wanted:
            shoot_palette(shooter, window)
        if "start-page" in wanted:
            shoot_start_page(shooter, window)
        if wanted & {"compile-dialog", "burn-dialog", "diagnosis"}:
            print("Compilation (encoding, disc folder, ISO image)...")
            compile_and_diagnose(shooter, window, wanted)
    except ScreenshotError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    finally:
        stop_all_jobs()  # no extraction (thread, ffmpeg) outlives the run
    print(f"{len(shooter.made)} image(s) in {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
