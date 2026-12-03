# BDStyler

[![CI](https://github.com/pprriieeuurr/BDStyler/actions/workflows/ci.yml/badge.svg)](https://github.com/pprriieeuurr/BDStyler/actions/workflows/ci.yml)

**Make Blu-ray discs with real interactive menus**, the way DVDStyler does for DVDs: import your videos,
draw the menus with the mouse, set chapters, audio tracks and subtitles, then compile a `BDMV/` folder and
an ISO image ready to burn.

![BDStyler main window: project tree, main menu editor and properties of the selected “Play” button](docs/images/main-window.png)

> [!WARNING]
> **Version 0.2.0, pre-alpha.** The whole pipeline works and its output has been read back by independent
> software (libbluray, VLC), but only one set-top player has tried it: menus, playback, sound, chapters and
> most subtitles work there; three defects it revealed are being fixed
> ([QUALIFICATION §5](docs/QUALIFICATION.md)). **No compatibility is promised** with other players: do not
> burn anything counting on it.

## Contents

* [Features](#features)
* [Installation](#installation)
* [Usage](#usage)
* [Standalone application (Windows)](#standalone-application-windows)
* [Development](#development)
* [Documentation](#documentation)
* [License](#license)

## Features

* **WYSIWYG menu editor** (1920×1080 or 1280×720): text, images, shapes and buttons; moving, resizing,
  snapping, alignment and even spacing, copy and paste (from one menu or project to another), zoom,
  undo/redo. Each button has its three states (normal, selected, activated), its
  remote-control navigation (manual or automatic) and its actions: play a title or a chapter, go to a menu,
  choose the audio track or the subtitles. A **simulation mode** lets you try the menu as with a remote
  control.
* **Titles**: video import and analysis (`ffprobe`), Blu-ray compliance of each stream (✓ compliant,
  ↻ to convert), chapters (typed in, automatic every N minutes, or taken from the file), choice, order and
  language of the audio tracks.
* **Subtitles**: the video's own tracks (text or PGS) and SRT files. Text is rendered to images and written
  in the Blu-ray format (PGS), italics, bold and top placement included.
* **Compilation from the interface** (`Ctrl+Shift+B`): preflight checks, encoding (ffmpeg / x264), `BDMV/`
  folder (`bdmvkit`), UDF 2.50 ISO image read back and verified (`udfkit`). Progress bar, estimated time
  left, log and immediate cancellation. A draft mode encodes quickly for trials (the disc is **not
  compliant**).
* **`.bdstyler` projects** (JSON) that move along with their videos; recent projects.
* **English and French interface**: the system language by default (English for any other language),
  changeable in the Preferences.
* **Standalone Windows application**, built with PyInstaller, that checks itself.

## Installation

Requirements:

* **Python 3.11 or newer**;
* **ffmpeg and ffprobe**, built with `libx264`, for analysis and compilation: on the `PATH`, or in a folder
  set later in **Edit → Preferences**.

```powershell
git clone https://github.com/pprriieeuurr/BDStyler.git
cd BDStyler
python -m venv .venv
.\.venv\Scripts\python -m pip install -e .
.\.venv\Scripts\python -m pip install --require-hashes --no-deps -r requirements-disc.txt
.\.venv\Scripts\python -m bdstyler
```

The second install adds `bdmvkit` and `udfkit`, the two libraries that write the disc and the ISO image.
Without them you can design menus, but not compile. They are pinned to an exact version and verified by
SHA-256 hashes.

BDStyler is developed and tested on **Windows**. On Linux or macOS the same commands use
`.venv/bin/python`, but nothing has been tried there yet.

## Usage

1. **File → New project**, then **Titles → Add videos…**: each video becomes a title, analyzed right away
   (tracks, chapters, compliance).
2. Select a title in the project tree: the **Title** panel sets its chapters, audio tracks and subtitles.
3. Compose the main menu: **Menu → Add** (text, image, shape, button) and **Menu → Background**, then, in
   the **Properties** panel, the appearance, navigation and action of each button. **Simulation mode**
   (**View** menu) lets you try the menu with the remote control.
4. **File → Compile disc…**: the disc folder and the ISO image are suggested next to the project. Burn the
   image to a BD-R with the burning software of your choice.

## Standalone application (Windows)

`tools/build_app.py` uses PyInstaller to build a `dist/BDStyler/` folder, with `BDStyler.exe` and its
libraries, that starts without Python installed. It then checks it: expected files, then the application
actually launched with `--self-test` (modules, image plugins, translation catalogs, main window, embedded
versions).

```powershell
.\.venv\Scripts\python -m pip install --require-hashes --no-deps -r requirements-disc.txt -r requirements-package.txt
.\.venv\Scripts\python tools\build_app.py
```

* **ffmpeg is not included**: install it separately, then point to it in Edit → Preferences.
* The application only starts on the system and architecture that built it.
* It is **not signed**. On the test machine, Smart App Control let two builds run, then refused the next one
  (same code but for one line): nothing guarantees that it starts, even there. SmartScreen usually warns
  about an unsigned downloaded program.
* **No executable is distributed**: that first needs a license for BDStyler and Qt's license text (see
  [License](#license)). `licences/` gathers the texts shipped by the embedded components and reports what is
  missing.

## Development

```powershell
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m pytest                              # tests, without a window (Qt "offscreen")
.\.venv\Scripts\python -m pytest --run-slow                   # + the tests that encode for several minutes
.\.venv\Scripts\ruff check src tests spikes tools             # lint
.\.venv\Scripts\ruff format --check src tests spikes tools    # formatting
.\.venv\Scripts\python -m mypy                                # strict typing (settings in pyproject.toml)
```

The integration tests run the real ffmpeg, `bdmvkit` and `udfkit`, and are skipped when those are missing.

Identifiers, comments, docstrings, the messages of the developer tools and the commit messages are in
English. French stays, on purpose, in the interface source strings (translated through the catalogs, see
below), on the qualification disc and in the test data.

**Continuous integration.** On every push to `main` and every pull request, GitHub Actions
([`ci.yml`](.github/workflows/ci.yml)) runs on Windows the lint, strict typing (mypy), the catalog check and
the tests (Python 3.11 and 3.15), then builds the standalone application and checks it with its self-test.
The built executable is not uploaded.

**Translations.** The interface strings are written in French in the code and go through `tr()` (`trn()`
for a plural) from `bdstyler.i18n`. Each language is a gettext catalog `src/bdstyler/locale/<language>.po`,
read at startup and editable with Poedit:

```powershell
.\.venv\Scripts\python tools\i18n.py update   # rebuilds the bdstyler.pot template and updates each .po
.\.venv\Scripts\python tools\i18n.py check    # untranslated or fuzzy strings, differing {…} fields
```

New language: copy `bdstyler.pot` to `<code>.po` (for example `de.po`), fill in `Language` and
`Plural-Forms`, then translate. The test suite fails while a catalog is incomplete or behind the code; a
test also walks through the English interface looking for text left in French.

## Documentation

| Document | Contents |
| --- | --- |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Source tree, module roles, design decisions, tests, roadmap |
| [docs/BLURAY_MENUS.md](docs/BLURAY_MENUS.md) | How to produce interactive Blu-ray menus: what is verified, tools, recommendation |
| [docs/SPIKE_BDMVKIT.md](docs/SPIKE_BDMVKIT.md) | Trial of `bdmvkit` + `udfkit`: disc produced and read back, measurements, hardware risks |
| [docs/QUALIFICATION.md](docs/QUALIFICATION.md) | Qualification disc: building it, burning it, the checklist to run on a set-top player |
| [spikes/bdmvkit/README.md](spikes/bdmvkit/README.md) | The trial's scripts and how to reproduce it |

## License

BDStyler is free software: you can redistribute it and modify it under the terms of the
[GNU General Public License](LICENSE), version 3 or (at your option) any later version. It comes with no
warranty. Copyright © 2026 the BDStyler authors.

Why this license: BDStyler sits next to programs under the GPL (DVDStyler, which inspired it, ffmpeg and
x264), and every component it embeds allows it: PySide6/Qt (used under the LGPL-3.0), `bdmvkit` (LGPL-3.0 or
later), `udfkit` (Apache-2.0, compatible with version 3 of the GPL but not with version 2) and the bootloader
of PyInstaller (GPL with an exception for the programs it packages). The standalone application carries
their license texts in its `licences/` folder. ffmpeg is not provided: install it yourself.
