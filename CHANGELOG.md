# Changelog

What each release of BDStyler changed, the newest first. The notes of a release, with its downloads, are on
its page: `https://github.com/pprriieeuurr/BDStyler/releases/tag/v<version>`. Versions follow
`major.minor.patch`; while the major number is 0, BDStyler is **pre-alpha**: a minor release may change
what a project file holds (older projects are migrated when they are opened), and no compatibility with
set-top players is promised (see the warning of the [README](README.md)).

## 0.10.0 — 2026-12-06

A safety net before a stable version: nothing new goes on the disc.

### Added

* **Unsaved changes are recovered.** While a project has unsaved changes, a copy of it is put aside every
  minute, and once more before a compilation — never over the project file. After a crash, a power cut or
  a killed process, the next start offers to open that copy, to delete it, or to decide later.
* **Unexpected errors are told.** An error that nothing expected used to pass in silence: a button that
  did nothing. A dialog now says so, once per error, with the details to copy into a report.
* **A journal** (`bdstyler.log`, and `crash.log` for a program that dies for good) in the configuration
  folder: what runs, the projects opened and saved, the steps of each compilation, the errors. Nothing is
  ever sent anywhere.
* **Help menu**: **Online documentation** (F1), **Latest version online**, **Report a problem…** and
  **Open the log folder**. BDStyler itself never reads the network: these open your browser or your file
  manager.
* **A project dropped on the window is opened**, after the question about unsaved changes.
* **macOS**: `.bdstyler` projects open with BDStyler from the Finder; the dialogs of the system itself
  are shown in your language when BDStyler speaks it (they were in English).
* **Linux**: the Debian package declares the type of the `.bdstyler` files, which the file manager then
  opens with BDStyler.
* `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, and the forms of the page that **Report a problem…**
  opens.

### Fixed

* **A project file with a number out of all proportion no longer crashes the editor.** A size of billions
  of pixels, a font of 100,000 pixels or an integer of twenty digits — in a file corrected by hand, or
  damaged — was accepted on opening, then fatal when the menu was drawn. Such a file is refused on
  opening, with the place of the number.
* **A sound stream without channels or without a sampling rate** in a project file is refused on opening
  rather than at the compilation.
* **`BDStyler -platform xcb project.bdstyler`**: the value of an option of Qt was taken for the project
  to open.
* **“Diagnose a disc” no longer calls a sound ISO image damaged.** The judge of the UDF structures (also
  behind `bdstyler-cli inspect`) looked for the optional third anchor one sector too far, and took file
  data that happened to start like one for a “damaged anchor”. It now reads the three places the standard
  gives, and two valid anchors are enough wherever they are. The images themselves were never at fault.

## 0.9.1 — 2026-12-06

* **The menu editor shows the background of the menu and the grid**, which it had never painted. The discs
  were not affected: they always drew the background on their own.
* New screenshots in the README, made by `tools/make_screenshots.py`.

## 0.9.0 — 2026-12-05

* **Burn the disc from BDStyler**: the "Compile" dialog, **File → Burn an ISO image…** and
  `bdstyler-cli burn` hand the image to the burning tool of the system (Windows Disc Image Burner; Brasero,
  K3b or Xfburn; `hdiutil` on macOS). BDStyler has no burning engine of its own, and no disc has been
  burned this way yet.

## 0.8.1 — 2026-12-05

* Values that are no numbers ("nan", "inf") in the analysis of a file are taken as missing.
* A damaged preferences file no longer keeps BDStyler from starting.
* The qualification disc can try the music of a menu on a player (`--music`).

## 0.8.0 — 2026-12-05

* **Music in the menus** (experimental): a sound file played again and again while a menu is shown.
* **Size and color of the subtitles**, chosen for the disc.

## 0.7.2 — 2026-12-05

* A subtitle that shows nothing no longer stops the compilation.
* Subtitle timings written with microseconds are read.
* A project file saved with a byte order mark opens; a file of brackets nested without end is refused
  cleanly.

## 0.7.1 — 2026-12-05

* Android: the templates with a chapter menu take any video, however short.
* A menu picture that cannot be read is announced before the compilation, like a missing one.

## 0.7.0 — 2026-12-05

* **BDStyler on Android**: a disc of the videos of the phone, compiled on the phone, from a template and
  its texts.

## 0.6.1 — 2026-12-05

* On Windows, the letters of the menus and of the subtitles are smoothed in gray, without the blue and
  orange edges of ClearType.

## 0.6.0 — 2026-12-04

* **The disc and the encoding, chosen**: BD-25 or BD-50; standard quality, high quality, or the video
  fitted to the disc.
* **Diagnose a disc**: a disc folder or an ISO image read back by independent judges, then by libbluray.
* **Command line** (`bdstyler-cli`): `validate`, `compile`, `inspect`.
* **The simulation follows the disc into its movies**: chapters, tracks, what follows their end.
* **Video copied without re-encoding** (experimental).
* The ISO image is read back with its progress, and can be cancelled; fewer freezes of the window.
* From source: Qt for Python 6.12.1 at least.

## 0.5.0 — 2026-12-04

* **German, Spanish and Italian** interface, besides English and French.
* The room on the disc and on the drive is checked before compiling; the chapters are checked against
  the real length of the video.
* Menus are 1920 × 1080 (a 1280 × 720 menu of an older project still opens, flagged).

## 0.4.0 — 2026-12-04

* **Templates at startup**, whose buttons lead to **video slots** that the videos fill without rebuilding
  the menus; chapters for the chapter menus; **Titles → Remove the empty slots**.
* **Button colors kept on the disc**: BDStyler chooses the 255 colors of each menu.

## 0.3.1 — 2026-12-04

* Bold shows in the rendered subtitles.

## 0.3.0 — 2026-12-04

* **License: GNU GPL, version 3 or later.**
* **Ready-to-use applications** for Windows, macOS and Linux, built, installed and started by the
  continuous integration.

## 0.2.0 — 2026-12-03

* Copy, cut and paste of menu elements; alignment and even spacing.
* **English interface**; the repository is in English; strict typing checked by mypy.

## 0.1.0 — 2026-12-03

* First public release: the menu editor, the titles with their chapters, audio tracks and subtitles, and
  the compilation of a `BDMV/` folder and of a UDF 2.50 ISO image.
