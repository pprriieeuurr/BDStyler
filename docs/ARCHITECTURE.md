# BDStyler architecture

> Status: **release candidate (2.2.0rc1)**. Legend: ✅ implemented and tested · 🔜 planned (not written).
> This document describes the intended architecture and the exact state of the code. For the Blu-ray part
> (IGS menus, `index.bdmv`, UDF) see [BLURAY_MENUS.md](BLURAY_MENUS.md); the `bdmvkit` + `udfkit` spike (disc
> produced and read back) is reported in [SPIKE_BDMVKIT.md](SPIKE_BDMVKIT.md).

## 1. What the code does today

* Data models `Project`, `Title`, `Menu`, `Button` (+ text, image, shape): typed, validatable, serialized to
  JSON (`.bdstyler`), without any dependency on Qt.
* WYSIWYG menu editor (PySide6, `QGraphicsScene` / `QGraphicsView`) at 1920×1080 (the menus of a 1280×720 disc, an
  experimental format played in part on one player at 50 images a second only, are drawn at 1280×720): adding (text, images, buttons, and
  fifteen **shapes** turned by any angle, `models/shapes.py`), their **effects** (the outline and the
  shadow of a text, the opacity of an image, the gradient and the shadow of a shape: `core/effects.py`),
  moving, resizing with handles, snapping, **alignment and distribution**, zoom, stacking, duplication,
  **copy / cut / paste** (between menus, projects and windows; right-click menu), unlimited undo/redo,
  preview of the **three button states**, **directional navigation** (manual or computed), button
  **actions**, remote-control **simulation mode** that plays the disc as `bdmvkit` writes it (menus,
  movies chapter by chapter, what follows their end, tracks, Top Menu: `core/playback.py`), a **layers list**,
  **groups**, **rulers with guides** dragged out of them (saved in the project, never burned) and helps (grid,
  safe areas, navigation arrows, numbered badges).
* **One interface** (`gui/main_window.py` with `gui/shell/` and `gui/design/`), the same on Windows,
  Linux and macOS, which replaced the two of the 1.x releases in 2.0. A **title bar** holds the File
  button (which opens the File view), save, undo, redo, the name of the project and whether it is
  saved, the choice between editing and simulation and a search of commands (Alt+Q); on Windows
  BDStyler draws it itself (a preference, "Use the system title bar", gives back that of the system
  from the next start), elsewhere it sits under that of the system. Below it, a **toolbar** (add a
  text, an image, a shape or a button; add videos or a menu; align, order and group; how full the disc
  is; compile and burn) that gives up its labels as the window narrows, a **side panel** on the left
  (the menus as numbered thumbnails, the titles with their state, duration and chapters, and the
  **layers list** with a filter and a "Background" row), the menu being edited, without tabs, an
  **inspector** on the right (tabs "Properties", "Title", "Navigation" and "Style", in sections that
  fold) and a status bar (what to do next, the number of the menu, the selection, a "View" button and
  the zoom). A **File view** takes the place of all this: Home (templates and recent projects), New
  (templates and their color variants) and Open; for the project and its disc, information, save,
  compile, burn and diagnose; Preferences, Help and Quit. The interface follows the light or the dark mode of
  the system as it changes (the default), or is dark or light as the user chooses ("View" button or
  Preferences; `Settings.appearance`), with
  a **main color** that is the user's (`Settings.accent`: one of eight, or any "#rrggbb"), and its icons are drawn by BDStyler (SVG paths in the code). The window has no
  menu bar; macOS keeps one at the top of the screen.
* **Templates and video slots** (`core/templates.py`, `core/slots.py`, `gui/shell/file_view.py`,
  `gui/template_gallery.py`): at startup without a project to open (the Home page of the File view, which
  shows the first of them and leads to all) and with "New" (its New page), eleven templates are offered
  besides the empty project — movie and chapters, movie and extras, series whose episodes follow one
  another, memories, direct play (the movie starts the disc), concert cut into songs, wedding, birthday,
  travel, sport, show —, each with its own layout, shown as a preview of its main menu, and in three
  **variants** (the same menus in other colors, previewed with what the chosen template holds); the Home
  page lists the recent projects too.
  Their buttons lead to **slots**: titles without a video yet. "Add videos" fills them first, in the
  natural order of the file names, then adds new titles; "Choose the video…" (side panel, "Title" tab
  of the inspector, double click on a slot) gives one slot its video, or replaces the video of a title,
  which keeps its name, its end of playback and the buttons that lead to it. A video without chapters
  gets as many chapters, spread evenly, as the chapter buttons need; the real chapters of a video are
  never replaced. "Remove the empty slots" takes out the titles still without a video and the buttons
  that lead to them, sends what followed them on (next episode kept, menu), and computes the navigation
  again; one undo step for each of these. A slot is tolerated in a draft (warning, chapter buttons not
  checked yet) but blocks compilation.
* **Color palette** (`core/palette.py`, `models/coloring.py`, `gui/palette_dialog.py`; "Style" tab of
  the inspector): the colors that the menus show, without their opacities, each one with
  what it paints, previewed on a menu of the project. A color changed changes in every field that has it,
  each one keeping its opacity. A project made from a template records its **coloring** (`Project.coloring`:
  for each color of the template, what it is in each variant and the fields it paints), which offers the
  variants again afterwards: a field follows its color from one variant to the next, one painted by hand in
  another color keeps it. A project of an earlier release gets its coloring when its menus still have,
  field after field, the colors of a variant (`infer_coloring`). One undo step. The color of an effect
  (the outline or the shadow of a text, the end of a gradient or the shadow of a shape) is a color of the
  menus only while that effect is on: switched off, it is not listed, not replaced, not compared when the
  coloring of an earlier project is looked for (`infer_coloring`: off in the project or in what the
  template builds), and follows a variant only if the template itself built the effect switched on.
* **Templates of the user** (`core/user_templates.py`, `gui/template_files.py`, `gui/template_form.py`):
  "Save as template" keeps the menus of the project with their pictures and musics, its titles as empty
  video slots (their names can be changed), what they play when they end, what the disc starts with, its
  coloring, the resolution of new menus and the look of the subtitles — no video, subtitle, chapter, pop-up
  menu or disc setting otherwise. They are offered with the templates of BDStyler on the New page of the
  File view,
  where they are renamed, deleted, exported and imported; a template file is also imported when dropped
  on the window or opened with BDStyler. Kept in `templates/` of the configuration folder; a project made
  from one refers to copies of its files in `template-files/`, named after their content, which deleting
  the template leaves in place. A picture or a music can be **kept as a link** (a box of the save dialog):
  the link is written in `template-links/`, beside the templates, bound to the SHA-256 of the template file
  (`core/template_links.py`), and a project made from the template reads the file itself; the copy of the
  template takes its place when the file cannot be used (`TemplateStore.apply_links`).
* Atomic saving / opening of projects; **recent projects** (Home and Open pages of the File view, ten at
  most; a project that has disappeared is removed from the list when it is chosen).
* **Movable projects** (`core/locations.py`, schema 2 of the project file): a file stored in the project
  folder is recorded relative to it; the others keep their full path, found again on opening if they followed
  the project (even to another drive or another system). Whatever remains missing is reported on opening,
  with the option to **search a folder** for it (by name, preferring the same parent folders); the "Compile"
  dialog refuses a missing video *before* any encoding and reports menu images missing or unreadable.
* **A project file that says anything is refused, not fatal** (`models/base.py`,
  `models/serialization.py`): positions and sizes (a million pixels), font sizes (2000), outlines and
  borders (1000), corner radii, the numbers of an effect (the outline of a text and a blur: 100 pixels;
  the offset of a shadow: 500 either way; an angle: 0 to 359; an opacity: 0 to 100) and the numbers of a
  sound stream are bounded where the objects are built,
  and an integer beyond 2⁵³ — what JSON keeps exact — is refused where it is read, with its place
  (`menus[0].elements[1].font.size`). A file corrected by hand, or damaged, used to open and then crash
  the editor, whose Qt counts in 32 bits.
* **Unsaved changes kept aside** (`core/recovery.py`, `gui/recovery.py`): while a project has unsaved
  changes, its window writes a copy of it every minute into the `recovery` folder of the configuration
  folder — atomically, and never over the project file: saving stays the user's decision —, and once more
  before the "Compile" dialog opens. The copy goes when the project is saved, when its changes are given
  up and when the window closes normally. Each window is a session that holds a lock (`QLockFile`) for as
  long as its process lives: at startup, the copies whose lock can be taken come from sessions that ended
  badly (a crash, a power cut, a killed process), and a dialog offers to open one — the project comes
  back as it was, marked as modified, its file untouched —, to delete it, or to decide later. A copy that
  cannot be read is reported and left where it is; the locks that dead sessions left without a copy are
  swept.
* **Journal and unexpected errors** (`core/logs.py`, `gui/crash.py`): the windowed application keeps a
  journal in the `logs` folder of the configuration folder, through the standard `logging` —
  `bdstyler.log`, a megabyte, then three older files: what runs (version, system, Qt, language), the
  projects opened and saved, the lines of the "Compile" dialog, what Qt complains about, and the trace of
  every unexpected error; `crash.log` receives what `faulthandler` can still say when the program dies
  for good. An exception that nothing catches — in a slot, an event handler or a thread — used to pass
  in silence, Qt going on and the packaged application having no console: it now goes to the journal,
  then a dialog tells it from the event loop, once per distinct error, with the details to copy into a
  report. **Nothing is ever sent**; a journal that cannot be written never blocks the application; the
  command line keeps none.
* **Help** (`gui/links.py`; Help page of the File view, Help menu on macOS): the documentation, the
  newest release and the page where a problem is reported open in the browser of the system, the folder
  of the journal in its file manager. BDStyler itself never reads the network: "Latest version online" is
  a link, not a check.
* **Files handed by the system**: a `.bdstyler` file dropped on the window is opened, once the unsaved
  changes are saved or given up, and a `.bdtemplate` file is added to the templates of the user (at
  startup, before the File view, which then offers it); the Windows installer, the macOS bundle
  (`CFBundleDocumentTypes`, and the `FileOpen` event that `gui.app.FileOpener` takes) and the Debian
  package (shared-mime-info types, `packaging/linux/bdstyler.xml`, which the menu entry names) declare both
  kinds of files, so that a double click opens them. The value of an option of Qt (`-platform xcb`) is no
  longer taken for a project.
* **Preferences** (`core/settings.py`, `gui/preferences_dialog.py`; "Preferences" of the File view, or
  of the application menu on macOS): ffmpeg and ffprobe folder, checked by running them (version,
  libx264 encoder) and found in the `bin` subfolder of an archive; the main color of the interface, the
  title bar of the system (Windows only, from the next start) and the language; kept in the
  `settings.json` file of the user's configuration folder (`BDSTYLER_CONFIG_DIR` replaces it).
  Application **icon** drawn by Qt at each size (`gui/icon.py`).
* **Interface in French, English, German, Spanish and Italian** (`i18n.py`, `locale/`): the code's strings
  are in French, the source language, marked with `tr()` / `trn()` (plurals) / `trc()` (context); gettext
  `.po` catalogs read at startup, without compilation; language chosen in the Preferences, otherwise the
  first system language that has a catalog, otherwise English. Qt's standard buttons and dialogs in the
  same language (PySide6's translations). `tools/i18n.py` extracts the strings (`bdstyler.pot`), updates and
  checks the catalogs.
* **Diagnosis of a finished disc** (`core/diagnosis.py`, `gui/diagnosis_dialog.py`; File → Diagnose a
  disc…, and the "Diagnose the disc" button of a successful compilation): a disc folder is read back by
  the judges of `diagnostics/`, its files checked with one another or compared with what the open project
  asks; an ISO image gets its UDF structures checked; both are then opened by libbluray through `ffprobe
  bluray:`, if ffprobe embeds it. The reading runs outside the interface thread and can be stopped; the
  report says what the disc holds, what was verified, what libbluray read, and what none of it proves.
* **Command line** (`cli.py`, `bdstyler-cli`): `templates` names BDStyler's templates that take videos, and
  yours, and what can be changed in one; `new` writes a project from a template and videos — slots filled in the order of the
  names, the others removed, pictures, musics, texts and subtitles replaced or added, linked files applied
  (`core/quick_disc.py`, which the disc of videos of the Android application uses too); `validate` runs the
  checks of the "Compile disc" dialog
  (`--json` for scripts); `compile` writes the disc folder, and the ISO image with `--iso`, through the same
  pipeline, its progress on the error output, Ctrl+C stopping it and removing what it wrote; `inspect`
  makes the diagnosis of "Diagnose a disc" and writes it as JSON (a folder compared with what a project
  asks, with `--project`); `burn` burns an ISO image, or a disc folder (the one that holds `BDMV`), on a
  blank BD-R or on a BD-RE as the "Burn the disc" dialog does (`--drive`, `--speed`, `--overwrite`,
  `--no-verify`, `--no-eject`, `--copies`, `--saved-settings` for the burner, speed and ejection of the last
  burn of the window; `--list-drives` names the burners and their disc;
  `--verify-only` reads a disc back and compares it with an image), its progress on the error output,
  Ctrl+C stopping it — or, with `--system-tool`, hands the image to the burning tool of the system and
  returns at once (for a folder, the image it makes stays beside it). Exit codes 0 (success), 1 (cannot
  be compiled, failed, problems found, burn failed or impossible, no burning tool opened), 2 (invalid
  command line, unreadable project, image, folder or burner not found, project that `new` cannot make) and
  130 (interrupted); messages in
  the language of the Preferences.
* **Standalone application** (`tools/build_app.py`, `package` extra): PyInstaller builds, for the system
  and the architecture it runs on, `dist/BDStyler/` (windowed `BDStyler.exe` with icon and version resource
  on Windows, `BDStyler` on Linux, the console `bdstyler-cli` next to it, `_internal/`, `licences/`) or the
  `dist/BDStyler.app` bundle on macOS (`.icns` icon, completed `Info.plist`, ad hoc signature renewed and
  checked; the oldest macOS, 13, checked too: what the wheel of Qt says, written into `Info.plist`, and
  the header of each program and library of the bundle), from a spec file that the script writes. It then checks the expected files and launches the
  application with `--self-test` (`gui/self_test.py`: JSON report, nothing displayed), which must report the
  native Qt platform, then `bdstyler-cli`: its version, and an empty project that `validate` and `compile`
  must refuse, `compile` once Qt runs without a window and finds fonts. ffmpeg is not bundled.
* **Packages** (`tools/package_app.py`): portable zip and Inno Setup installer on Windows
  (`packaging/windows/bdstyler.iss`), disk image on macOS (`hdiutil`), `.tar.gz` and Debian package on Linux
  (`dpkg-deb`). The continuous integration builds the application for Windows x64 and Arm64, macOS Arm64 and
  x64, Linux x64 and Arm64, makes the packages, installs each one and starts the installed application
  (`build_app.py --installed`; the Debian package also on a clean Debian, in a container); for a `v*` tag it
  attaches them to the release. Nothing is signed with a publisher certificate. On the test machine
  (Windows Arm64, 105 MB, ≈ 1 min), Smart App Control let two builds run, then refused the next ones
  (reported as "built, but not checked").
* **Android application** (`android/`; the core through Chaquopy, `raster/` instead of Qt): a disc of the
  videos of the phone (a template and its texts), and an **editor of `.bdstyler` projects**
  (`bdstyler_android/editor.py`): it opens a project of the desktop application or makes one from a
  template, and changes its menus (elements and their effects, buttons, actions, navigation), titles
  (videos, chapters, audio tracks and the choice of their original sound, subtitles, pop-up menu), disc
  settings (the AC-3 bit rate included) and colors, with undo and redo; the menus are shown with the drawing
  of the disc
  (`preview.py`: each picture as large as what its element draws, its shadow included). A shape turned by
  another angle than a quarter turn keeps there the frame of its box before it turns. A file saved back
  keeps the paths it had, those of a computer
  included, and a file found elsewhere on the phone is only remembered by the application; unsaved changes
  are kept in its storage. The disc is compiled on the phone. One element at a time: no selection of
  several, no copy and paste between menus, no change of the menu resolution, no simulation, no templates
  of the user, no burn. Its screens have never been run on a device. On a large screen (a window at least
  840 × 480 dp) the editor is the window of 2.0 instead (`TabletEditor.kt` and the files around it, with
  the colors and icons of `gui/design/` in `Theme.kt` and `Glyphs.kt`): the same operations, plus
  `Editor.usage()` for the gauge of the disc. Seen running on one tablet, with 2.0.0b3 (a capture of a new project); nothing more.
* **From project to disc**: `bdmv.compile_project` translates a project into a `DiscPlan` (movie, menu and
  chapter numbers, button targets, warnings); `gui.menu_raster` rasterizes the background and the three
  states of each button to PNG; `BdmvkitWriter` encodes the movies (ffmpeg + x264, **our own call**: real
  progress, immediate stop), writes the `BDMV/` folder with `bdmvkit`, **fixes the ATS**, then adds the
  pop-up menus of the titles, which it writes itself;
  `UdfkitBackend` turns it into a UDF 2.50 ISO image with a metadata partition, read back and verified.
  `bdmvkit` and `udfkit` are **optional extras, pinned with hashes** (`pip install -e ".[dev,disc]"`);
  without them, everything else works and the compile dialog says what is missing.
* **Compilation from the interface** (File → "Compile disc…", `Ctrl+Shift+B`, and the toolbar): disc folder
  and ISO image suggested next to the project (free names found automatically), the disc to burn on (BD-25
  or BD-50) and the **encoding of the movies** — standard quality (CRF 19), high quality (CRF 17) or fitted
  to the disc — chosen there and kept in the project (since schema 3 of the project file; undoable), checks
  before starting (burnable project, tools present, degradations announced, how the movies will be
  encoded, the most room the disc may take against the free space and the disc chosen — marked ⚠ instead
  of ✓ past 90 % of its room —, a fitted rate below 6 Mbit/s), draft mode flagged "NOT compliant".
  Compilation runs in a **worker thread** (`QThread`): progress bar to a tenth of a percent — each movie weighs in
  according to its duration —, current step, elapsed time and estimated time left, log. **Cancel** stops
  ffmpeg on the spot; Esc or the close button ask for confirmation; quitting BDStyler is refused while a
  compilation is running. Nothing is left of a failed or cancelled write, a complete folder is kept if only
  the image fails (an image without room enough is not even started), and no file that does not come from
  BDStyler is ever deleted. The real size of the disc is then compared with the disc chosen and a BD-50.
* **Size gauge** (`gui/size_gauge.py`, shown in the toolbar by `gui/shell/toolbar.py`;
  `core.pipeline.disc_usage` and `usage_lines`): how full the disc chosen may get, as the project is
  edited and without opening the "Compile" dialog — the disc and the video format, the size against the
  room of the disc ("≤ 18.4 GB / 25.0 GB") and a bar, with a menu to choose the disc and the quality of
  the video (the table of those choices, `core/disc_choices.py`, is the one that the "Compile" dialog and
  the editor of Android read too). The numbers are those of the checks of that
  dialog (`BdmvkitWriter.size_bound` and `video_rates`, through a helper that `assess` shares with
  `disc_usage`: a test compares them with the real writer) and an **upper bound**, never a prediction: at
  constant quality every movie counts at the peak of 40 Mbit/s, so about 76 minutes of a title with a
  stereo soundtrack already "may exceed" a BD-25 (measured: 25.07 GB). Hence the "≤" and a bar
  **hatched** until the video is fitted to the disc, whose average then fills it; the tooltip says it in
  words — the sentences of the dialog, then what "fitted to the disc" would give. The bar is of the main
  color up to 90 % of the room of the disc, **amber** above (the tooltip then says that no disc filled
  close to its capacity has been burned yet: a video fitted to a disc that it fills lands near 97 % of
  it, so it reads amber) and when only a BD-50 would hold it, red when even a BD-50 may not. The 90 % is
  where the display changes, not a safety margin, and nothing in the gauge says that a size is safe. With
  no size — a length not known yet, a project that cannot be compiled yet — the size is a dash and the
  tooltip says why. A choice from the menu is one undo step (`MainWindow._set_disc_field`, like the
  combos of the dialog), shown at once; the gauge is disabled while that dialog is shown, since the
  dialog assesses the project again only when its own combos change. It counts the bound of a disc as it
  is written, never that of a draft. The gauge keeps a width of its own whatever it says, so that nothing
  beside it moves. `StatusRoom`, in `gui/size_gauge.py` too, serves the status bar: a narrow window or
  long words (German, Italian) leave no room there for the selection and the place of the pointer beside
  the buttons, which the layout would squeeze, so it takes them out of the bar — also while a status
  message would be cut by them and whole without them (a tip, the keys of the simulation), and no other
  widget of the bar moves. The room the bar needs is measured without a message (a tip hides the widgets
  on its left; during a message the last measure is used) and given to the window as its minimum.
* **Burning** (`burn/`, `gui/burn_dialog.py`, `gui/burn.py`): BDStyler burns the ISO image on a blank
  **BD-R** or on a **BD-RE** itself. The "Burn the disc…" button of a successful compilation that made its
  ISO image, the "Burn the disc at the end of the compilation" box ticked before it (the burn then starts by
  itself if a disc to burn is in the drive), File → "Burn an ISO image…" and `bdstyler-cli burn` all reach
  the same burn (`burn.backend()`). So do File → "Burn a disc folder…", `bdstyler-cli burn FOLDER` and the
  "Burn the disc…" button of a compilation that made no ISO image: see **Burning a folder** below. On
  Windows and Linux, an engine written for BDStyler commands the drive with the SCSI commands of the
  optical drives (MMC; `burn/engine.py`), carried by the pass-through of each system (`burn/windows.py`:
  `IOCTL_SCSI_PASS_THROUGH_DIRECT`; `burn/linux.py`: `SG_IO`); on macOS, which keeps its drives for its own
  engine, `hdiutil burn -puppetstrings` is started and followed (`burn/macos.py`).
  The drive is taken away from the other programs (on Linux, a disc that the desktop mounted is unmounted
  first, with `udisksctl`), its disc examined (a BD-R blank and large enough, or a
  BD-RE large enough), the speed asked — by itself, the fastest one up to 2× —, the image written from the
  first sector, then **the whole disc read again and compared with the image**, and ejected. A BD-R has its
  track closed and the disc finalized. A BD-RE is not closed: its buffer is flushed; one that never was
  formatted is formatted first (FORMAT UNIT: spare areas of the size that the drive proposes; a quick
  certification when the drive offers one, none when it offers a full one only, which would check the whole
  disc for about an hour), and one that holds something is written over only once the user agreed
  (`BurnOptions.overwrite`) — `burn/volume.py` says whether it holds anything and under which name, from
  its volume descriptors. The dialog lists the burners and looks at the disc of the chosen one every two
  seconds, in a thread of its own (a disc that is put in is seen by itself); the burn runs in a worker
  thread, with its progress, its speed and a log. The dialog finds the burner, the speed wished and the
  ejection of the last burn again (`burn_drive`, `burn_speed`, `burn_eject` of `core/settings.py`, saved by
  `SettingsStore.set_burn_choices` when a burn starts; `Drive.key` — the location, else the name, never the
  address — names the burner, `find_drive` finds it again). They are preferences of the machine, not of the
  project (`core/project_io.py` and the project format do not know them), and besides the dialog only
  `bdstyler-cli burn --saved-settings` reads them: without it, a burn of the command line stays
  deterministic. Whether the disc is verified is never kept, since a write-once
  disc is proven good by that read-back alone: every dialog opens with it ticked. A burn stopped while it writes closes a BD-R properly and
  says that it is lost, or says that a BD-RE can be burned again; quitting BDStyler is refused while a disc
  burns, and while one is checked (`BurnDialog.is_running()` is the *busy* flag of both).
  **Burning a folder** (`core/folder_image.py`; the engine knows images only): a disc folder is turned
  into an ISO image by the same `udfkit` that writes the image of a compiled disc, then the image is burned
  and **erased, whatever the end** (done, failed, stopped, Ctrl+C). `udfkit` 0.2.1 writes to a path and tells
  no size in advance, so the image is a real file, as big as what the disc holds (up to 25 GB, or 50): it goes in a
  directory of its own (`bdstyler-image-…`) beside the folder if the volume has the room, else in the
  temporary folder of the system, and the whole directory is removed — with retries, for a file that a virus
  scanner still holds; what cannot be removed is told to the user, who erases it. It is written without the
  read-back of a compiled disc's image (the checksums are still computed): what the burn then checks is the
  disc against *this image*, not against the folder, and images of one folder made at different times
  differ (their UDF timestamps are to the second, and the time of the burned one is not kept), which is
  why `--verify-only` takes no folder. Both the command line (`--copies`) and
  the dialog (**Copies**) make one image for all the copies of a series; "Burn another disc" starts a new
  series, which writes it again (the disk is free in between). A BD-RE that holds data is asked about before the image is
  written, which takes minutes: the worker (`gui/burn_workers.py`) looks at the disc again once the image is
  ready and writes nothing if it is another one. "System tool…" is off for a folder (the tools of the system
  take an image); `bdstyler-cli burn --system-tool FOLDER` writes the image *beside* the folder and keeps it,
  since the tool reads it after BDStyler has returned. Streaming the image to the drive without a file is
  not possible with the public interface of `udfkit` 0.2.1. It has been tried on the simulated drive only.
  **Checking a disc that was burned before** (`bdstyler-cli burn --verify-only IMAGE`, `Backend.verify`):
  the read-back that ends a burn is one loop (`burn/readback.py`, `compare_with_image`), which the burn calls
  with its remedies (the disc is spun up again, then loaded again, when its first sectors do not read, for
  it was written a minute before) and which the check calls without any (a disc that is brought is not
  moved: a failure is said, and the user takes the disc out and puts it back). The check sends read commands
  only — never a write, a format, a closing —, reads from the first sector, and a test fails on any other
  opcode. It is refused on macOS, where `hdiutil` verifies a disc only while it burns. It has been tried on
  the simulated drive only.
  **Copies** (`bdstyler-cli burn --copies N IMAGE`): one image, one drive, N discs. The disc is ejected after
  each copy but the last, then the command looks at the drive again and again (`Backend.disc`) until the next
  disc is there — and **the disc that was just burned, put back at once, is not taken for the next one**: the
  drive does not say that a disc was changed, so `MediaChange` (`burn/job.py`) asks for a proof, which is to
  have seen the drive with no disc (`NO_DISC`, tray open or empty) or a media id different from the burned
  disc's (a second proof only: it is the same for every disc of one make, and empty on a closed BD-R). A
  closed BD-R put back at once is `NOT_BLANK` and refused; a BD-RE put back at once is not written over
  without that proof. A disc taken out and put back *after* the drive was seen empty counts as another disc
  — that is how a BD-RE is burned again, with `--overwrite` — whereas a disc swapped for another of the
  same make between two looks is not taken for the next one until the drive has been seen empty. Where the
  system cannot look at the disc (`UNKNOWN`: macOS), only one copy is burned. `SimulatedDrive.new_disc()` and `replaced_after` play
  the change of disc in the tests. Simulated drive only, like the rest.
  **The dialog burns copies and checks a disc too** (`gui/burn_dialog.py`, `gui/burn_series.py`,
  `gui/burn_workers.py`). The **Copies** box (1 to 99, `MAX_COPIES`) makes a `Series` — Qt-free: the copies
  done, the copy that comes, and the `MediaChange` of the disc awaited — which the dialog owns from the first
  copy to the end of the series. A copy is a `BurnWorker`; after one that closed its disc the dialog *waits*:
  the drive box is grey, **every look at the drive is told to the series** (`Series.seen`, so that the open
  tray is seen), the disc is the next one when `next_disc_ok` says so and `obstacle()` is empty
  (`why_not_next` says why not, in the tooltip of the grey **Burn copy 2 of 3**), and the burn then starts by
  itself with the options of the first, the ejection forced to *yes* but for the last copy and the choices of
  the user saved at the first copy only. A BD-RE that holds data goes through `confirm_overwrite` as for any
  burn, never answered by the dialog; a *no* makes the series await another disc (`Series.await_another`).
  A copy that fails, a stop, a disc the drive did not close, **Stop the series**, and closing the dialog end
  the series (its result says **Copies burned: 1 of 3**), and the image of a disc folder, which the copies
  shared, is erased then. **Verify a disc** runs `Backend.verify` in a `VerifyWorker`, the sibling of
  `BurnWorker` (same signals); it is offered for an ISO image and a disc that holds something
  (`BurnDialog.verify_obstacle`), hidden while a series waits, and stopped at once, with no question, by
  Stop or by closing: it writes nothing. The two ride on the same busy flag, so a look at the drive never
  starts during either. Layout: the dialog's minimum width stays 640 px in the five languages, which
  `tests/gui/test_burn_dialog_layout.py` holds in each state. On a screen too short for it the settings
  are put away while a burn or a check runs, and they scroll before it where the screen is too short for
  them alone (`gui/screen_fit.py`; `tests/gui/test_small_screen.py` on simulated screens).
  **Tried for real on Windows only**, with one drive (HL-DT-ST BU40N, USB) and CMC Magnetics discs of
  25 GB: one BD-R given up to the trials of the engine, then four BD-R burned and verified with the finished
  one, through the command line and through the dialog, with images of 313 MB; and a BD-RE formatted, burned
  through the command line, then written over with an image of 5.5 GB
  ([QUALIFICATION §2](QUALIFICATION.md)). **A disc filled to its capacity has never been burned**, nor a disc
  of two layers. (The size gauge and the size line of the "Compile" dialog say it past 90 % of the room of the disc,
  in `capacity_caution` of `core/pipeline.py`: that sentence must be revised the day such a disc has been
  burned.)
  **The Linux and macOS paths have never met a drive**: their structures and their commands
  are checked by the tests on every system, no more. DVD and CD are not burned.
  The other way stays (`burn/system_tool.py`, `gui/burn.py`; "System tool…" in the dialog, `bdstyler-cli
  burn --system-tool`, and the only way on a system where `burn.backend()` gives nothing): the image is
  handed to **the burning tool of the system**, started without being followed — the Windows Disc Image
  Burner (`isoburn.exe`, never with its `/Q` option: the drive, the verification and "Burn" stay in its
  window), Brasero, K3b or Xfburn on Linux (the one of the desktop first), `hdiutil burn` in a Terminal
  window on macOS, which burns as soon as a disc is in the drive, so the interface asks first. Without a
  tool, the interface says what to install. A draft is not offered for burning, by either way. The Linux
  and macOS tools have never been opened (their commands come from their manuals; the script of macOS is
  run by the tests with a stand-in).
* **Real video import**: each added file is analyzed by `ffprobe` (`encoders/ffprobe.py`); the title receives
  the media, all its audio tracks, its subtitles (checked if they can go on the disc: text, PGS and the DVD / DVB pictures that are converted) and the file's
  chapters. `bdmv/compliance.py` judges each stream against the BD-ROM rules (video, audio, subtitles); the
  list of titles in the side panel shows each title's status (✓ compliant, ↻ to convert, ⚠ forced
  copy, ✗ unusable, ? not analyzed), its report in a tooltip and in "Analysis report…", and can rerun the analysis.
  The plan uses it: **compliant AC-3 is
  copied** as is, the rest is encoded to AC-3 (5.1 or stereo, at the **AC-3 bit rate** of the disc: 192 kb/s in
  stereo and 448 kb/s from 6 channels unless another is chosen) — unless a track asks for **its original
  sound** (an **experimental** choice, tried on one player only: a DTS or DTS-HD is copied, a lossless sound is
  written as LPCM, see the decision row on the sound of a track) — and it warns about frame-rate conversions,
  losses (TrueHD, DTS-HD MA, PCM → AC-3, only when such a sound is really converted), a kept sound, an original
  sound that was asked for and is converted anyway (with its reason) and compliant videos that get re-encoded. A video the analysis
  calls **interlaced is deinterlaced** while it is encoded (`bwdif`, before the picture is fitted to the
  frame; the "Deinterlacing" choice of the title can switch it off or force it, see the decisions below):
  the plan says which (`title.deinterlaced`), and warns of the comb (`title.interlaced_source`) only for a
  source left interlaced. A fourth choice writes **real 1080i** (experimental; the fields kept at 25
  were played in part on one player, the fields built from a source at twice the rate were not tried on a player:
  `bdmv/field_coding.py`), only on a 25 or 29.97 disc: it keeps the fields of a 1920×1080 4:2:0 interlaced
  source at the rate of the disc (`title.fields_native`), or builds them from the pictures of a progressive
  source at twice that rate (50 on 25, 59.94 or 60 on 29.97, top field first, `title.frame_rate_interlaced`);
  any other title that asks for it is treated as in the automatic mode (`title.fields_unavailable`).
  A compliant H.264 video is **copied without re-encoding** if its title asks for it ("Copy without
  re-encoding (experimental)" in the "Title" panel) and it is a row of one table (`bdmv/copy_rules.py`, widened
  in 1.3.0) for the disc it goes onto: 1080p at 23.976 (1920×1080, or the anamorphic 1440×1080 whose pixels
  are 4:3), 1080i at 25 and 29.97 on a disc at that rate (frames, MBAFF or flagged interlaced, whose fields
  are kept as the source has them; field pictures are refused), and 1280×720 progressive at 23.976, 50 and
  59.94 on a 720 disc of that rate. A disc declares one format, so a video of another format or rate is
  encoded, never mixed in. Its clip, once copied, is read picture by picture (`bdmv/h264.py`: SPS, VUI, HRD,
  slice headers) and judged against the rules x264 follows for a Blu-ray, as the row gives them
  (`bdmv/video_copy.py`); its chapters move onto its key pictures (an IDR picture, or the I picture that opens a GOP
  of an open-GOP video when it carries a recovery point SEI message and the parameter sets; a copy made a second
  time, the sets repeated, when only that keeps two chapters apart), and a refused copy is re-encoded as its title
  would be encoded, with a warning. A forced copy that starts on an I picture that is not an IDR picture is
  rewritten by `bdmv/idr_start.py`, called from `_copy_clip` before the ATS pass; `first_picture_refusal` tells
  beforehand whether forcing would keep it. **Experimental**: a copied 1080p video at 23.976 passed G1 to G3 on the
  LG BD350 and played on the Panasonic DP-UB150 (a disc of 1.0.0, 2026-12-10); no other copied format has been
  tried on any player.
* **Music of a menu** (`Menu.music`: a sound file and its length, chosen in the "Music" group of the
  menu's properties, where `core.media_import.menu_music` analyzes it; one undo step): the plan carries
  the file to the writer (`MenuPlan.music`, `music_s`), which measures it again before encoding anything.
  A music shorter than 5 minutes is first repeated end to end by ffmpeg (`-stream_loop`, into a FLAC file
  of the working folder) until it lasts that long at least (`MUSIC_AT_LEAST_S`, `music_plays`); `bdmvkit`
  then encodes the clip of the menu (its first audio track in AC-3 stereo, its picture held), and the object
  of the menu plays it again without end. Each new start of the clip blacked the screen of the player of the
  trials for a few seconds (QUALIFICATION §5): a music of 20 s did so every 20 s, a repeated one does so
  every 5 minutes at most. The selection survives the new start: the page of such a menu names no default
  button (`0xFFFF`), so that a player starts on the button of PSR 10, the one chosen last, and the object
  of the menu selects the default button once, before it first plays the clip (`bdmv/kept_selection.py`,
  two methods of `bdmvkit.nav.Navigation` completed while a disc is written, as `stream_memory` does). The
  sizes count the clip as long as it is (8 Mbit/s allowed for the held picture, measured at 0.1 to 2
  Mbit/s), "fit to disc" leaves it its room, and the judges expect of such a menu a clip played to its end,
  one sound track, an object that loops, no default button and the default one selected before the clip
  plays (`diagnostics/semantics.py`). A missing file stops the compilation before it starts.
  **Experimental**: the LG BD350 played it, its buttons and the tracks that they choose included, but
  blacked the screen and lost the selection each time the music started again; the fix of 1.0.0 has not
  been played yet. The audio track chosen by a button, which a player may check against the one sound
  track of such a menu, is kept by the disc since 0.17.1 and set again when the movie starts.
* **Pop-up menu of a title** (`Title.popup`, since 2.2.0, issue 13, **EXPERIMENTAL**): a menu that the
  Pop-up key of the remote shows over the movie, which goes on behind it. The "Pop-up menu" group of the
  "Title" panel and the right-click menu of a title make the standard one (`core/standard_popup.py`: on a
  dark bar, a row for the sound tracks, one for the subtitles, one for the chapters, then "Main menu" and
  "Close"), open it in the editor and remove it; the group also makes it again, from the title as it has
  become. It is then edited like the other menus — the same canvas, elements, buttons and undo steps — but
  for what it cannot have: a background and a music (the movie is behind it), a name of its own, the place of
  the main menu, buttons that overlap (the checks stop on them). Every button closes it, and one without an
  action does nothing else. A choice of sound or of subtitles takes effect in the movie that plays and is kept by
  the disc like that of any menu; a chapter of the same movie is reached without starting the movie again.
  The simulation opens it over what stands for the movie (key P). On the disc, it is an IG stream alone in a
  clip of its own, which the player reads before the movie starts and which every PlayList of the movie
  names (`bdmv/popup.py`, `bdmv/popup_stream.py`, `bdmv/popup_clip.py`; [BLURAY_MENUS.md](BLURAY_MENUS.md)
  §10.4). The judges look for it there and run its buttons (`diagnostics/popup.py`,
  `diagnostics/semantics.py`), VLC played it, and **one set-top player**, on which the buttons of the chapters
  did not work: they have been corrected since, and not tried again (QUALIFICATION §5).

* **"Title" panel** (the "Title" tab of the inspector; opened by selecting a title in the side panel):
  name, file and analysis; end of playback (main menu, a menu, another title, stop) and video processing; **chapter editor**
  (`HH:MM:SS.mmm` input in the table or with the keyboard, adding after the last one, deletion, **automatic
  chapters** every N minutes, chapters taken from the file, **chapters detected** from black frames,
  silences or scene changes) with, above its table, **the picture of the
  title** at an instant (`gui/frame_preview.py`: a slider with a tick per chapter, steps of one picture, one
  second, ten seconds or a minute, the instant in `HH:MM:SS.mmm`), **"Add here"** and **"Move here"** to put
  a chapter at the instant shown, and, for a copied video, a note that its chapters will move onto key
  pictures; where no picture can be shown (a slot, a video not analysed, a file gone) a message takes its
  place and the typed input still works; the **detection** (`core/chapter_detection.py`: a method, a minimum
  gap and a sensitivity, one ffmpeg pass in a task with progress and Cancel) replaces the list in one undo
  step, and Cancel or a failure changes nothing; **audio tracks** (check, order, language code)
  with, for each one, its number on the disc, what it becomes (copied, AC-3 at the rate of the disc, LPCM or a DTS copy) and the choice of its sound (converted to AC-3, or the original one: experimental); **subtitles** (see
  below). Each change is an undo step; refusals (duplicate, instant outside the video, last track unchecked,
  invalid language) are shown in the panel. In the properties of a button, **"Choose on the picture…"**
  (`gui/frame_picker.py`) opens the same picture in a dialog to choose the instant of its video thumbnail.
* **Subtitles**: the video's tracks (SRT/ASS/WebVTT/mov_text text, PGS, or the pictures of a DVD or a TV recording) and **subtitle files** (SRT, ASS, SSA or WebVTT) added to the
  title (language guessed from the name: `film.fr.srt` → `fre`; a `forced` word at the end of the name marks the track as forced), checked, ordered (= numbers on the disc,
  targeted by "Choose subtitles n") and, optionally, one track **shown when the title starts**. At compile
  time, the text is read by the reader of its format (`subtitle_files.py`: tolerant SRT with its encodings, badly separated blocks, italics, bold and `{\an8}`; ASS and SSA by `subtitle_ass.py`; WebVTT by `subtitle_vtt.py`, native readers because ffmpeg reads no cue at all of a WebVTT file that has a `STYLE` block before its first cue; the text subtitles of a video are still converted to SRT by ffmpeg, but for an ASS or SSA stream whose track keeps its styles, which is extracted as it is), shifted by the offset of its track (`subtitle_shift.py`), overlaps
  are merged into screens, each screen is **drawn by Qt in the worker thread** then encoded into a **PGS**
  stream by our own encoder (`bdmv/pgs.py`); the video's PGS tracks keep their pictures, but are extracted
  to a `.sup` file and written again by the same module when the disc is written (`rewrite_pgs`: one
  segment per PES packet, bounded, with the PTS and DTS of the decoder model — copied straight from a
  Matroska file, a whole display set landed in each packet without a DTS, which a Panasonic DP-UB150 did
  not show). The **picture tracks** of a DVD (`dvd_subtitle`, the VobSub) or of a TV recording
  (`dvb_subtitle`) are **converted** to PGS (#8, since 1.5.0, **EXPERIMENTAL**: never played, and tried only
  on streams made by ffmpeg's own encoders): nothing is drawn, so no text renderer is needed and the look of
  the disc does not apply; `core/bitmap_subtitles.py` has ffmpeg decode them and scale them onto the
  rectangle that the video picture takes on the frame of the disc (`encoders/sub2video.py`, one run per title,
  PNG files; `bdmv/subtitle_geometry.py`), crops each picture and gives it a palette of its own of at most 254
  colors (`bdmv/pgs_bitmap.py`), normalizes the times (`bdmv/subtitle_timing.py`: a screen under 0.2 s is
  dropped, equal ones are merged, all counted in the log of the compilation) and writes the `.sup` before the
  disc is written. Three more settings belong to a track (`SubtitleTrack` and `SubtitlePlan`), each optional with the default that every earlier project had, so that a project that leaves them alone is compiled to the same disc byte for byte (since 1.5.0): the **time offset** (`offset_ms`, in whole milliseconds, positive to delay: it moves the cues of a text or a file before the screens are made, the spans of a converted picture track before their times are made acceptable, and the display sets of a copied PGS track (`bdmv/pgs_offset.py`), and what it pushes before 0 or past the end of the video is counted in the log of the compilation), the **forced flag** (`forced`, EXPERIMENTAL: `0x40` in the flag byte of the object of every composition of a drawn or converted track, a copied PGS track keeping its own flags; BDStyler writes no command that shows a forced track while the subtitles are off, so what a player does then is not known: `docs/BLURAY_MENUS.md`, 10.3) and the **styles of an ASS or SSA track** (`keep_styles`, EXPERIMENTAL: the colors of the text, the alignment, the margins and the `\pos` points are kept, scaled to the picture of the disc and never nearer an edge than the margins of the disc, and the track is written in true colors by the general palette of `bdmv/pgs_bitmap.py` through `core/subtitle_streams.py`, one picture covering the cues that are shown together at several places; fonts, sizes, movements, fades, karaoke, drawings and the rest are still dropped, and `subtitle_layout.py` places the blocks for both renderers, which agree by a test). The size of the
  letters (small, normal, large: 4, 5 and 6 % of the picture's height), their color (white or yellow),
  the width of their outline (thin, normal, thick: 1/36, 1/18 or 1/10 of the height of the letters) and
  their distance from the edge of the picture (60, 72 or 120 pixels of 1080 lines) are chosen for the
  whole disc in the "Compile" dialog, with a preview, and kept in the project
  (`DiscSettings.subtitle_size`, `subtitle_color`, `subtitle_outline`, `subtitle_margin`; the one mapping
  to what is drawn is `core.subtitle_look.subtitle_style`, which `core.pipeline` re-exports), and so is
  the **font** (`DiscSettings.subtitle_font`, a family of the computer: the Qt renderer tries it first and
  the usual ones after it, so a family that the machine lacks is drawn as the default font; `assess` and
  `prepare` announce it as a warning from the list of families that the interface gives them, `fonts=`,
  the one thing of this that needs Qt; the Qt-free renderer of the phone draws with Liberation Sans
  whatever the project says); a subtitle track may have a **color and a size of its own** (`SubtitleTrack.color` and `size`, `None` is the disc's, set under the table of the subtitle tracks of the title panel, `gui/subtitle_track_box.py`, and by the Android editor): the plan carries them (`SubtitlePlan.color` and `size`) for the tracks drawn from a text and drops them, with a warning (`title.subtitle_look_ignored`), for a PGS track that is copied and a picture track that is converted, which keep their own pictures (no box, outline, margin or font either), and the loop that writes the streams computes one style per track (`subtitle_style(disc, track)`: the outline, the box padding and the margins follow the size of the track; the outline, the margin, the box and the font stay the disc's). An audio track or subtitles chosen with a menu button are **kept
  by the disc**: each title started afterwards plays or shows them, if it has a track of that number (else
  its first audio track, and its own "at start" subtitles); a track other than the first one is also listed
  first, by a copy of the title's PlayList, for the set-top player that played and showed the first track
  listed whatever number was asked for (`bdmv/stream_memory.py`; seen to work on that player,
  2026-12-08). The plan warns about what is not burned (XSUB and the other picture formats, PGS for another frame size), says once for each title that its picture tracks are converted and experimental (`title.subtitle_converted_experimental`), and
  about navigation traps: a track chosen that a title lacks, or that is another one there (the disc keeps a
  number, not a language); a "Choose audio track" without subtitles turns them off in libbluray.

**Not yet**: copying a video that is not a row of the table of `bdmv/copy_rules.py` (1080p at 24, which `bdmvkit` cannot declare; 1440×1080 interlaced; field pictures; an interlaced video that ffprobe reads as progressive, as the 25 and 29.97 discs of BDStyler itself are), copying TrueHD (it needs an AC-3 core in the same stream, which ffmpeg does not make: it becomes LPCM when its original sound is asked for) or E-AC-3 (a secondary format), keeping a mono, 44.1 kHz or 7.1 24-bit lossless sound (it is converted to AC-3 instead, with its reason; a DTS-HD stream could not be tested at all: ffmpeg cannot write one), ASS fonts, sizes, movements, fades, karaoke, drawings and the moving apart of lines that collide (the colors, margins and points of an ASS or SSA track are kept when it asks, experimental), the cue settings of a WebVTT file (ignored), the picture subtitles of **real** DVD rips and broadcasts (only streams made by ffmpeg's encoders were tried: forced subpictures, several DVB regions, display definition segments, subtitles with no end and jumps of timestamps may differ; the forced flag of one subpicture is not carried over, a stream that says it is forced is flagged as a whole), XSUB, a font file chosen by the user (the phone draws with Liberation Sans only), an outline, a margin, a box or a font of one track's own (a track has a colour and a size of its own, nothing more), a preview of the look on the phone, knowing whether a player shows a forced track while the subtitles are off (nothing was tried, and BDStyler writes no command for it: `docs/BLURAY_MENUS.md`, 10.3), video backgrounds,
a music that starts again from a chosen point, a pop-up menu with several pages, a time-out or a mark on the
track that plays, video thumbnails, real 1080i beyond what `bdmv/field_coding.py` accepts (an interlaced source at 23.976, of another size or in 4:2:2 is deinterlaced instead, a progressive one at another rate than twice the disc's is converted as before; nothing of it is tried on a player). **Frame rates, left
out**: a change of speed (a PAL speed-up would take the sound, the chapters and the subtitles with it), the interpolation of pictures
(`minterpolate=mci` took 23.9 s for 2 s of 1080p25, measured, ffmpeg 6.1.1), a **rate per title**. (A 1280×720 disc, issue #3, is no longer in this list: it is written, as an experimental
format played in part on one player at 50 images a second only; see the decision row on the 720 disc.) The per-title rate is **not implemented, by choice, and not for want of the library**: `bdmvkit` 0.8.0
writes it for the 1080 rates (measured: a first title at 25 and a second at 23.976 give an index that declares 1080i25, a clip
information of 1080i25 for the first and of 1080p23.976 for the second, two PlayLists); what is missing is the evidence that a player
renegotiates its HDMI mode between two titles (none was tried: every disc that a player has read had one rate for all its titles) and
the work on BDStyler's side (plan, writer, diagnostics and the interface, which holds one rate per disc). What the player does on that
renegotiation is **unknown**. Writing the folder with `bdmvkit` (menu encoding, clip reading) remains a
blocking call: a cancellation requested during that step takes effect at its end.
Limits of the writer, reported before anything is written by `BdmvkitWriter.unsupported`: the `Disc`
facade of `bdmvkit` 0.8.0 writes 1080 discs only (frame rates 23.976, 25, 29.97; menus 1920×1080), so that a
1080 plan is judged by those limits; a 720 plan (experimental, played in part on one player at 50 images a second only) is written by
`bdmv/disc_720.py` driving the lower layer of the library, and is judged by its own limits (frame rates
23.976, 50, 59.94; menus 1280×720; a copy of a 1280×720 progressive video at the rate of the disc only, no
native 1080i).

**Validated without a player**: the package's pipeline reproduces the spike's disc — the same 109 checks
against the plan, UDF 2.50 read back by an independent parser, folder and image opened by libbluray
(`spikes/bdmvkit/validate_pipeline.py`, [SPIKE_BDMVKIT.md](SPIKE_BDMVKIT.md) §12); since 2026-12-04, these
judges are part of the package (`diagnostics/`) and read back every disc of the integration tests, in the
CI. **On a player**: first a single one, an LG BD350 (a second player came later, see the history of the releases below). It played qualification discs 1 and 2
(2026-12-03): menus, playback, sound, chapters and most subtitles work there, three defects are being
investigated ([QUALIFICATION.md](QUALIFICATION.md) §5). It then read the three discs that BDStyler
burned (2026-12-06) and drew none of their buttons: the palette of the menus, as releases 0.4.0 to
0.10.0 chose it, defined an entry that the format keeps transparent — fixed in 0.11.0: it draws the
buttons of the discs made since. On 2026-12-08, it followed the subtitle and audio tracks chosen in
menus, on discs that list the chosen track first (0.16.1, 0.17.1), then the discs of release candidate
1.0.0rc1: the whole checklist passed there — the video copy and the music of a menu included — but the
music starting again (H2), fixed in 1.0.0 and not played since. On 2026-12-12, the second player, a
Panasonic DP-UB150, passed the checklist of a disc of 1.3.0 that keeps a DTS and an LPCM sound track.

## 2. Source tree

The repository uses a **`src/`** layout with a `bdstyler` package (rather than `src/gui/` at the root):
imports always go through `bdstyler.…`, which avoids name collisions and allows `pip install -e .`.

```text
BDStyler/
├─ .github/workflows/ci.yml          CI: lint, catalogs, tests (Windows, Linux, macOS), mypy, applications
│                                    and their packages (6 targets, and Android), release for a v* tag
├─ LICENSE                           GNU GPL, version 3 (BDStyler: GPL-3.0-or-later)
├─ pyproject.toml                    metadata, dependencies, optional extras (disc, package), settings
├─ requirements-disc.txt             disc extras pinned with SHA-256 hashes (--require-hashes)
├─ requirements-package.txt          PyInstaller and its dependencies, pinned with hashes (build)
├─ README.md
├─ CHANGELOG.md                      what each release changed
├─ CONTRIBUTING.md                   reporting a problem, testing on a player, translating, changing the code
├─ SECURITY.md                       reporting a security problem; what BDStyler does with files and network
├─ .github/ISSUE_TEMPLATE/           the forms of the page that File → Help → "Report a problem…" opens
├─ docs/
│  ├─ ARCHITECTURE.md                (this file)
│  ├─ BLURAY_MENUS.md                verification: IGS, index/MovieObject, tools, UDF
│  ├─ QUALIFICATION.md               qualification disc: building, burning, test checklist on a player
│  ├─ SPIKE_BDMVKIT.md               spike report: disc produced with bdmvkit + udfkit, read back, risks
│  └─ images/                        screenshots of the README (made by tools/make_screenshots.py)
├─ android/                          Android application (Gradle): Kotlin and Compose, and the Python core
│                                    embedded by Chaquopy, without gui/: a disc of the videos of the phone
│                                    (a template and its texts, compiled by a foreground service), an
│                                    editor of projects and a sample disc; the fonts that raster/ draws
│                                    with: Liberation Sans; a screen of the licenses of what it embeds;
│                                    app/src/main/python/bdstyler_android: bridge.py (what Kotlin calls),
│                                    films_disc.py (the disc of videos), editor.py (the project and each
│                                    change of it), preview.py (the elements of a menu, drawn by raster/);
│                                    app/src/main/kotlin/…: Theme.kt, UiSettings.kt, Glyphs.kt and the
│                                    Tablet*.kt, InspectorTabs.kt, CommandSearch.kt: the tablet window (2.0);
│                                    ffmpeg/build.sh: its ffmpeg, from pinned sources
├─ packaging/                        what the packages need: licenses/ (LGPL-3.0 for Qt; Apache-2.0,
│                                    Chaquopy, libffi, bzip2, Zstandard for the APK),
│                                    windows/bdstyler.iss (Inno Setup), linux/bdstyler.desktop (menu),
│                                    linux/bdstyler.xml (the type of the project files)
├─ tools/make_qualification_disc.py  qualification disc: test media, compilation, checks, test sheet
├─ tools/qualification_cadence.py    its `--cadence 25 / 29.97` variant (played in part on one player, 2026-12-11; checklist K not run): the
│                                    source at twice the rate, the two titles'
│                                    judges (rates, declared format, fields, bar positions), the banner of the sheet
├─ tools/qualification_copy.py       its `--copy [FORMAT]` variant (since 1.3.0; only 1080p at 23.976 has been played, the six other formats are
│                                    not tried on a player yet): the bonus of a row of the table of the copy, made the way its format wants it
│                                    (squeezed to 1440×1080 with 4:3 pixels, real fields woven from a source at twice the rate, 720p) and the
│                                    white bar that shows the order of the fields; the judges (ffprobe, the SPS, the md5 of every decoded
│                                    picture of the clip against the source's — copied, not encoded again —, what the index, the CLPI, the
│                                    PlayLists and the menus declare); the checklist G cut to the row of the disc; the banner of the sheet
├─ tools/qualification_720.py        its `--video-format 720` variant (experimental; played in part on one player at 50, 2026-12-11, checklist L not run): the disc at 1280×720
│                                    and 50, the bar that crosses the movie, the judges (size and rate, the SPS, the position of the
│                                    bar at every picture, the size of the PGS pictures, what the index, the CLPI, the PlayLists and
│                                    the menus declare), the banner of the sheet
├─ tools/qualification_audio.py      its `--keep-audio` variant (experimental, tried on one player): two more sound tracks in the
│                                    movie, a DTS 5.1 and a lossless 5.1 kept as LPCM, each carrying six tones one after the other;
│                                    the judges (the four tracks of the clip, each tone heard in its own channel, libbluray, the
│                                    coding types read by the judge of `diagnostics/`), the banner of the sheet
├─ tools/qualification_loudness.py   its `--loudness` variant (since 1.3.0, not tried on a player yet): the sounds made at levels of
│                                    their own and measured, the judge that reads every written sound back with its own `ebur128` call
│                                    and its own target (-23 LUFS, 1 LU, peak under -1 dBFS), the announcement of the AC-3 tracks that
│                                    are encoded again, the lengths of the sounds, the banner of the sheet
├─ tools/qualification_subtitles.py  its `--subtitle-look low|high` variant (since 1.5.0, not tried on a player yet; the box is
│                                    experimental): ffmpeg takes each subtitle track of the movie out of the written clip, `bdmvkit.pgs.decode`
│                                    reads its pictures, `core/qualification_subtitles.py` judges them (box, thick outline, margin, colour, size,
│                                    the German PGS track as it was made), the announcement by the plan, the banner of the sheet
├─ tools/qualification_bitmap.py     its `--bitmap-subtitles` variant (since 1.5.0, experimental, not tried on a player yet): the six cues of
│                                    a DVD track and of a DVB track drawn by the renderer without Qt and encoded by ffmpeg's own `dvdsub` and
│                                    `dvbsub` encoders, both added to the movie; ffmpeg takes them out of the written clip (`-copyts`),
│                                    `bdmvkit.pgs.decode` reads their pictures, `core/qualification_bitmap.py` judges them, the announcement
│                                    by the plan, the banner of the sheet
├─ tools/qualification_formats.py    its `--subtitle-formats` variant (since 1.5.0, experimental, not tried on a player yet): the four files of
│                                    the disc written (ASS, WebVTT, SRT, SRT), ffmpeg takes each subtitle track of the movie out of the
│                                    written clip, `bdmvkit.pgs.decode` reads its pictures, `core/qualification_formats.py` judges them and the
│                                    flag byte of their objects, the announcement by the plan, the banner of the sheet
├─ tools/qualification_popup.py      its `--popup` variant (since 2.2.0, experimental, tried on one player): the standard pop-up menu
│                                    of the movie and none for the bonus, the announcement by the plan, the line of the sheet that gathers
│                                    what the judges of `diagnostics/` say of that menu, the banner of the sheet; goes with `--video-format 720`
├─ tools/qualification_support.py    what the tool and its variants share: the constants, `Check`, ffmpeg and ffprobe calls
├─ tools/make_screenshots.py         the screenshots of the README: sample media and project, the window
│                                    photographed offscreen, a real compilation and its diagnosis
├─ tools/build_app.py                standalone application (PyInstaller): icon, licenses, checks, self-test
├─ tools/android_licences.py         licenses of the APK and their inventory (run by its Gradle build)
├─ tools/android_glyphs.py           the icons of the tablet window (Glyphs.kt), drawn from gui/design/icons.py
├─ tools/package_app.py              its packages: zip + installer, disk image, tar.gz + Debian package
├─ tools/i18n.py                     translations: string extraction (.pot template), update, check
├─ spikes/bdmvkit/                   archived spike (its other scripts: commit 2a5010a) — OUTSIDE the package
│  ├─ README.md · requirements-spike.txt   (dependencies pinned with hashes, for an ISOLATED venv)
│  ├─ make_source_media.py           test sources (1080p, two audio tracks)
│  └─ validate_pipeline.py           THE PACKAGE's pipeline → disc of real length → judges
├─ src/bdstyler/
│  ├─ __init__.py                    ✅ __version__
│  ├─ __main__.py                    ✅ python -m bdstyler
│  ├─ cli.py                         ✅ bdstyler-cli: templates, new, validate, compile, inspect, burn — without the window
│  ├─ tasks.py                       ✅ long-task contract: progress, cancellation, tool errors
│  ├─ files.py                       ✅ erasing files and folders, even marked "read-only"
│  ├─ subtitles.py                   ✅ text subtitles: tolerant SRT reading, styles, non-overlapping screens (a span may carry a color and a
│  │                                    cue a place, since 1.5.0)
│  ├─ subtitle_files.py              ✅ the one set of suffixes of a subtitle file (`.srt`, `.ass`, `.ssa`, `.vtt`) and the reader that each has
│  ├─ subtitle_ass.py                ✅ ASS and SSA files: sections, styles, `Dialogue` lines, override tags, alignments (and, with `keep_styles`,
│  │                                    colors, margins and `\pos`), a line copied under another one of a higher layer left out;
│  │                                    `subtitle_ass_styles.py`: colors, `PlayRes` and the place of a cue
│  ├─ subtitle_vtt.py                ✅ WebVTT files: cues (also with no empty line between them), identifiers, `NOTE`, `STYLE` and `REGION` blocks skipped, settings ignored, `b` `i` `u`
│  ├─ subtitle_shift.py              ✅ the time offset of a track: cues moved, those pushed out of the video counted (offset 0: the same objects)
│  ├─ subtitle_layout.py             ✅ where a block of text goes on the frame, for both renderers (the margins of the disc as a minimum, a point,
│  │                                    the safe rectangle): place `None` gives the very expressions that every disc was drawn with
│  ├─ i18n.py                        ✅ tr/trn/trc/tr_noop, .po reading, language choice, numbers and sizes
│  ├─ locale/                        ✅ bdstyler.pot (template, generated) · en.po, de.po, es.po, it.po — French is in the code
│  │
│  ├─ models/                        ✅ pure data — NO Qt import
│  │  ├─ base.py                       new_id()
│  │  ├─ enums.py                      ButtonState, Direction, MenuResolution, FitMode, GuideOrientation, …
│  │  ├─ geometry.py                   Rect (integer, immutable)
│  │  ├─ guides.py                     Guide: a line of the editor across a menu (orientation, position), never burned
│  │  ├─ color.py                      RGBA, "#RRGGBBAA" colors
│  │  ├─ action.py                     Action / ActionKind (JUMP_TITLE, JUMP_MENU, PLAY_CHAPTER, SET_AUDIO, SET_SUBTITLE)
│  │  ├─ media.py                      FrameRate (exact fraction), MediaInfo, video/audio/subtitle streams
│  │  ├─ title.py                      Title (its pop-up menu included), Chapter, TrackSelection
│  │  ├─ elements.py                   ElementBase (with `group_id`, and the box that places it: `extent`), TextElement,
│  │  │                                 ImageElement, ShapeElement, FontStyle; the fields of their effects
│  │  ├─ shapes.py                     outlines of the shapes as polygons, their stroke inside, turned by any angle about
│  │  │                                 the centre of their box; the box a quarter turn fills (pure geometry)
│  │  ├─ button.py                     Button, ButtonStyle (3 states), Navigation
│  │  ├─ menu.py                       Menu, Background, MenuElement
│  │  ├─ project.py                    Project, DiscSettings
│  │  ├─ coloring.py                   Coloring, ColorSlot: how the colors follow the variants of a template
│  │  ├─ validation.py                 validate_project() → [Issue]
│  │  └─ serialization.py              generic to_jsonable / from_jsonable (dataclasses, discriminated unions)
│  │
│  ├─ core/                          business logic, without an interface
│  │  ├─ project_io.py               ✅ .bdstyler: versioned envelope, atomic write, migrations
│  │  ├─ locations.py                ✅ paths relative to the project, moved project, files found again
│  │  ├─ chapters.py                 ✅ HH:MM:SS.mmm timecodes, automatic chapters, marks to chapters (merge, cap),
│  │  │                                 editing a list
│  │  ├─ chapter_detection.py        ✅ chapters found in the video: methods, sensitivities, the request of a title,
│  │  │                                 intervals to marks, the job (a worker thread runs it, no Qt)
│  │  ├─ tracks.py                   ✅ audio and subtitle tracks: check, order (= numbers), language, SRT
│  │  ├─ languages.py                ✅ ISO 639-2/B codes; language guessed from a file name
│  │  ├─ navigation.py               ✅ automatic directional neighbors
│  │  ├─ alignment.py                ✅ aligning and evenly spacing rectangles (pure geometry)
│  │  ├─ groups.py                   ✅ the groups of elements (flat `group_id`): members, selection, fresh ids for copies,
│  │  │                                 stacking of a group as one, hidden members that follow (pure, shared with Android)
│  │  ├─ snapping.py                 ✅ the lines that attract a dragged box (elements, frame, guides, safe areas), the
│  │  │                                 nearest within a tolerance, the grid as fallback, the lines a box lies on (pure geometry)
│  │  ├─ media_import.py             ✅ ffprobe analysis → title (tracks, chapters), status, analysis report;
│  │  │                                 the frame rate of a disc that suits videos (`disc_frame_rate`, `suggest_disc_frame_rate`)
│  │  ├─ templates.py                ✅ the templates of a new project and their variants (colors): menus drawn
│  │  │                                 with the editor's elements
│  │  ├─ slots.py                    ✅ video slots: a video for a slot, chapters for its buttons, removal (a start left without destination goes to the main menu)
│  │  ├─ disc_start.py               ✅ what the disc plays first (`first_play`): the title or the menu that it leads to, the usual start, and the start that a removed title or menu leaves; no Qt
│  │  ├─ standard_popup.py           ✅ the standard pop-up menu of a title (since 2.2.0, experimental): a button for each sound track,
│  │  │                                 subtitle track and chapter that the disc will hold, the main menu, "close", and the arrows; no Qt
│  │  ├─ palette.py                  ✅ colors of the menus: what paints them, replacing one, a variant
│  │  ├─ effects.py                  ✅ what the effects of an element add to it, for both renderers: masks spread and
│  │  │                                 blurred, shadow and outline layers, the bands of a gradient, how far they reach
│  │  │                                 (pure Python, no Qt)
│  │  ├─ user_templates.py           ✅ templates of the user: .bdtemplate files, written, checked, kept
│  │  ├─ template_links.py           ✅ what a template keeps as links, written beside it, bound to its file
│  │  ├─ quick_disc.py               ✅ a project from a template and videos (command line, Android): slots, replacements
│  │  ├─ qualification.py            ✅ qualification disc project (content that describes itself; its `--cadence` variant: a disc at 25
│  │  │                                 or 29.97 with two titles made from a source at twice that rate; its `--video-format 720` variant:
│  │  │                                 the same disc at 1280×720 and 50, its menus converted by `video_format`; its `--loudness` variant:
│  │  │                                 the same disc with the switch of the loudness on and the music of the main menu; its `--copy [FORMAT]`
│  │  │                                 variant: the disc of the format of a row of the table of the copy, its bonus asked to be copied; its
│  │  │                                 `--subtitle-look` variant: the same disc with a box, the thick outline, a low or a high margin and a
│  │  │                                 yellow, larger English track)
│  │  ├─ qualification_copy.py       ✅ the variants of the `--copy [FORMAT]` disc: one for each row of the table of the copy
│  │  │                                 (`bdmv/copy_rules.py`), named by its height, its scan and its rate (`1080i25`, `720p50`), and what makes the
│  │  │                                 disc of each — its video format, its rate; no Qt, no process
│  │  ├─ qualification_loudness.py   ✅ the levels at which the sounds of the `--loudness` disc are made (-35, -30, -20 and -12 LUFS): a
│  │  │                                 leaf of data that shares nothing with `bdmv/loudness.py`, so that the judge's expectation is not the writer's
│  │  ├─ qualification_menu.py       ✅ what the main menu of the qualification disc shows below its buttons: the star and the word of test A4,
│  │  │                                 drawn with the effects of the elements (a turn, a gradient, a shadow, an outline), and the stamp
│  │  ├─ qualification_subtitles.py  ✅ the look of the `--subtitle-look` disc (box, thick outline, margin 60 or 120 px, track 2 yellow and
│  │  │                                 large) and the judge of the pictures that the written stream holds, with its thresholds and the numbers
│  │  │                                 they were set from; its numbers are its own (tests pin them to the writer's tables), no Qt, no bdmvkit
│  │  ├─ qualification_bitmap.py     ✅ the six cues of the `--bitmap-subtitles` disc and the judge of the pictures that the written stream
│  │  │                                 holds for its DVD and DVB tracks (their count, their place against the source stretched over the whole
│  │  │                                 frame, the colour of the letters, the times, the palettes); its numbers are its own, no Qt, no bdmvkit
│  │  ├─ qualification_formats.py    ✅ the four subtitle files of the `--subtitle-formats` disc (an ASS file that keeps its styles, a WebVTT
│  │  │                                 file, an SRT file delayed by 1500 ms, a forced SRT file) and the judge of what the written stream holds
│  │  │                                 (the colours, the places by plain arithmetic from the script's picture, the times, the palettes, and the
│  │  │                                 flag byte of every object, which its own reader takes from the bytes); no Qt, no bdmvkit
│  │  ├─ qualification_popup.py      ✅ the pop-up menu of the `--popup` disc: the standard one for the movie, none for the bonus, a case of its
│  │  │                                 own for a player; no Qt, no process
│  │  ├─ pipeline.py                 ✅ compilation: check, prepare (Qt), execute (worker thread), clean up;
│  │  │                                 `disc_usage`: the sizes of the checks from the plan alone, for the gauge
│  │  ├─ bitmap_subtitles.py         ✅ the conversion of the picture subtitles of a DVD or a DVB recording to PGS (since 1.5.0, experimental),
│  │  │                                 one title at a time: one probe, one ffmpeg run for all its tracks, the PNG files read in order of time
│  │  │                                 and removed as they are read, the displays found, normalized, written; the counts for the log — no Qt
│  │  ├─ subtitle_look.py            ✅ the one place where the settings of the look (size, colour, outline, margin, box, font) and the look of
│  │  │                                 a track become a `SubtitleStyle` for 1080 and 720 (`subtitle_style(disc, track)`, re-exported by
│  │  │                                 `pipeline`), and the check of a font that the machine lacks (`font_note`); no Qt
│  │  ├─ subtitle_reading.py         ✅ the cues of a track as the compilation draws them: read in their format, shifted by the offset of the
│  │  │                                 track, and the sentence for what the shift took out of the video; no Qt
│  │  ├─ subtitle_streams.py         ✅ writing the stream of a track drawn from a text: the two-colour palette of every disc (`write_pgs`), or the
│  │  │                                 general palette of `pgs_bitmap.py` for a track that keeps its colours; the forced flag; no Qt
│  │  ├─ subtitle_choices.py         ✅ the per-track lists of the look (colour and size, "like the disc" first) with their texts, read by the
│  │  │                                 title panel and the Android editor; no Qt
│  │  ├─ audio_choices.py            ✅ the choice of the sound of an audio track (`AUDIO_MODE_OPTIONS`: converted to AC-3 /
│  │  │                                 original sound, experimental) with its texts, read by the title panel and the Android editor; no Qt
│  │  ├─ disc_choices.py             ✅ the choices of the disc and of its encoding (disc, quality, look of the
│  │  │                                 subtitles, frame rate: `DISC_RATES`) with their texts: one table, read by the
│  │  │                                 "Compile" dialog, the size gauge, the undo texts, the command line and the editor of Android;
│  │  │                                 the one switch of the disc (`NORMALIZE_LOUDNESS`, a `DiscToggle`) is in `DISC_TOGGLES`, not in `DISC_SETTINGS`
│  │  ├─ video_format.py             ✅ the video formats (1080, 720), the frame rates of each, the nearest rate of a source, and
│  │  │                                 `apply_video_format`: the plan of a change of format (the menus that need it, the rate)
│  │  ├─ menu_scaling.py             ✅ a menu laid out for one frame laid out for the other: rectangles by their edges, rounding
│  │  │                                 half up, never empty, in the order that keeps every step inside the plane
│  │  ├─ video_choices.py            ✅ the choice of deinterlacing of a title with its texts: one table, read by the
│  │  │                                 "Title" panel and the editor of Android (no Qt, no bdmvkit)
│  │  ├─ diagnosis.py                ✅ diagnosis of a finished disc: judges, libbluray (ffprobe), report in words
│  │  ├─ folder_image.py             ✅ the ISO image of a disc folder, made to be burned: written, burned, erased
│  │  │                                 (`TemporaryImage`), or kept for the tool of the system — never imports `burn/`
│  │  ├─ playback.py                 ✅ the disc played without picture: menus, chapters, ends, tracks, Top Menu, Pop-up
│  │  ├─ frames.py                   ✅ the picture of a title at an instant: who can show one, exact picture arithmetic
│  │  │                                 (steps, last picture), the cache of pictures, `extract_for_preview` (the one door
│  │  │                                 of the interface to ffmpeg for a picture)
│  │  ├─ settings.py                 ✅ preferences (JSON): ffmpeg folder, language, interface, appearance,
│  │  │                                 main color, recent projects, the burner, speed and ejection of the last burn, the grid step
│  │  ├─ logs.py                     ✅ journal of the application (logging): rotating file, crash file, what runs
│  │  └─ recovery.py                 ✅ recovery copies of unsaved changes: written, listed, read, removed
│  │
│  ├─ encoders/                      wrappers around the external tools (imported on demand)
│  │  ├─ iso.py                      ✅ IsoBackend + UdfkitBackend: UDF 2.50 + metadata; manifest and read-back, cancellable
│  │  ├─ runner.py                   ✅ cancellable process: line-by-line output, error tail, terminate/kill, optional sink for the error output; run_capture: whole stdout as bytes, timeout
│  │  ├─ ffprobe.py                  ✅ analysis → MediaInfo (pure command, tolerant JSON reply, timeout)
│  │  ├─ sub2video.py                ✅ the picture subtitles of a source decoded and scaled by ffmpeg onto the video picture: what the source says
│  │  │                                 of itself (`probe_source`), the canvas to give a track that declares none, the command (one run, one folder of PNG
│  │  │                                 files a track, the time in milliseconds as file name, `-copyts`), a reader of the PNG files in the standard library
│  │  ├─ ffmpeg.py                   ✅ run followed through -progress (fraction, explained failure, cancellation); frame_command / extract_frame: one exact RGBA picture at an instant
│  │  ├─ detection.py                ✅ blackdetect / silencedetect / scdet in one pass: command, the log of the detectors read back, intervals
│  │  ├─ loudness.py                 ✅ the loudness of an audio stream (EBU R128: integrated, true peak, range): the command of the pass through
│  │  │                                 ffmpeg's `ebur128`, its summary read as it is written, the layout that will be written; no target in it
│  │  ├─ tools.py                    ✅ where ffmpeg and ffprobe are: folder at the head of PATH, version, libx264
│  │  └─ tsmuxer.py                  🔜 .meta file + execution (titles without menus)
│  │
│  ├─ burn/                          burning a disc image on a BD-R or a BD-RE — NO Qt import
│  │  ├─ job.py                      ✅ Drive, Disc, BurnOptions, BurnReport, VerifyReport, the errors; Backend: what burns and reads on a system
│  │  ├─ scsi.py                     ✅ a SCSI command and its answer: Transport, sense data, errors
│  │  ├─ mmc.py                      ✅ the commands of the optical drives (MMC) and their answers, decoded
│  │  ├─ engine.py                   ✅ the burn: examine, format a new BD-RE, write, close or flush, read back; MmcBackend
│  │  ├─ readback.py                 ✅ the loop that reads a disc and compares it with its image, shared by the burn and `--verify-only`
│  │  ├─ volume.py                   ✅ what a BD-RE holds, and under which name (UDF or ISO 9660 descriptors)
│  │  ├─ windows.py                  ✅ Windows: the drives, the SCSI pass-through, the drive taken from the system
│  │  ├─ linux.py                    ✅ Linux: /dev/sr*, SG_IO, O_EXCL, unmounting — never tried on a drive
│  │  ├─ macos.py                    ✅ macOS: hdiutil burn started and followed — never tried on a drive
│  │  ├─ simulator.py                ✅ a burner in memory that keeps the rules of a BD-R or BD-RE; recorded answers replayed
│  │  └─ system_tool.py              ✅ the other way: the tool of the system, its command, its environment, its start
│  │
│  ├─ bdmv/                          disc format behind the BdmvWriter interface — NO Qt import
│  │  ├─ plan.py                     ✅ DiscPlan + compile_project: the "neutral plan" boundary (JSON)
│  │  ├─ compliance.py               ✅ BD-ROM compliance of a MediaInfo: verdict and reasons per stream
│  │  ├─ backend.py                  ✅ BdmvWriter (Protocol), WriteOptions, WriteResult
│  │  ├─ capacity.py                 ✅ BD-25 / BD-50 capacities, room of a folder in a UDF image
│  │  ├─ bdmvkit_writer.py           ✅ BdmvkitWriter: adapter for the optional library (the 1080 disc, and the one `disc_720` hands over)
│  │  ├─ writer_loudness.py          ✅ the measure phase of the writer (`DiscPlan.normalize_loudness`): each AC-3 sound a clip encodes and each menu music read
│  │  │                                 once by the meter, the constant gain of each, the part of the progress it takes, what it could not do as notices — no Qt
│  │  ├─ disc_720.py                 ✅ the 720 disc (experimental): the only module that knows the lower layer of bdmvkit for it — the fit
│  │  │                                 filter, the x264 arguments, the menu command, the program made 720, the guard on the library
│  │  ├─ video_chain.py              ✅ what the picture goes through before bdmvkit's fit filter (the deinterlacer, the choice of one picture
│  │  │                                 in N for an exact multiple of the rate of the disc): one chain per title;
│  │  │                                 `picture_graph`: the whole chain of a title, the fit filter given by the writer;
│  │  │                                 `post_filters`: `format=yuv420p,interlace=scan=tff` of a title whose fields are built;
│  │  │                                 `coding_args`: the x264 marker of a title whose fields are kept or built
│  │  ├─ audio_chain.py              ✅ what the audio of a title costs on the disc: the AC-3 rates (192 kbit/s stereo, 448 kbit/s from 6 channels,
│  │  │                                 the chosen one, 640 kbit/s at most) and the bits a second of a track; what a track marked "keep" can stay as
│  │  │                                 (a DTS copied and declared by its profile, a lossless sound written as LPCM by `pcm_bluray` at its own rate
│  │  │                                 and depth, or the reason why not), the ffmpeg arguments of an LPCM track and what is declared to bdmvkit
│  │  │                                 — a leaf, standard library only
│  │  ├─ audio_notes.py              ✅ the warnings of the sound of a title: kept (experimental), not kept and why, converted with a loss, an AC-3
│  │  │                                 encoded again to be normalized, a sound kept that is not — no Qt
│  │  ├─ loudness.py                 ✅ the level that the sounds of a disc are brought to (-23 LUFS, -2 dBTP, the range of R128 measured and never
│  │  │                                 enforced), the gain that gets a measure there, its `volume` filter and the sentences about what it could not do — no Qt
│  │  ├─ rate_conversion.py          ✅ what becomes of a video at another rate than the disc's: the table of the numbers, its sentence for the
│  │  │                                 warning and the report, the pictures to pick (`frame_pick`) — no Qt, no bdmvkit
│  │  ├─ field_coding.py             ✅ when a title can have its fields (real 1080i, experimental: kept from an interlaced source, built from a progressive one at twice the rate of the disc): the conditions and their reasons, no Qt
│  │  ├─ stream_memory.py            ✅ the audio and subtitle choices of the menus kept by the disc: bdmvkit completed
│  │  ├─ popup.py                    ✅ the pop-up menu of a movie (since 2.2.0, experimental): its pictures read before anything is
│  │  │                                 encoded, its buttons declared to the program of bdmvkit, their commands for each PlayList of the
│  │  │                                 movie, its files added once the disc is written, the room that it takes
│  │  ├─ popup_stream.py             ✅ its IG stream: what lies around the buttons cut into parts, the second button behind that of a
│  │  │                                 chapter, the palette, the objects, the composition and the times of the decoder model; pure, from bytes
│  │  ├─ popup_clip.py               ✅ its clip (transport stream), the information of that clip, and its place in a PlayList (sub-path,
│  │  │                                 stream table); pure, from bytes
│  │  ├─ ats.py                      ✅ ATS rewritten from the PCRs (streamed, idempotent)
│  │  ├─ disc_format.py              ✅ what the plan says of the video format of the disc: the warning that comes with a 720
│  │  │                                 disc (experimental, tried in part on one player at 50 fps only) — no Qt, no bdmvkit
│  │  ├─ pgs.py                      ✅ PGS subtitle stream (.sup) from images: palette, RLE, compositions, DTS
│  │  ├─ pgs_bitmap.py               ✅ the general-palette path of the same stream, for the pictures of a DVD or a DVB recording (since 1.5.0): a
│  │  │                                 palette of at most 254 colors (+ the transparent one, id 255 never written) by a deterministic median cut,
│  │  │                                 one palette for each display; uses the segments, the times and the RLE of `pgs.py`, which it does not change
│  │  ├─ subtitle_timing.py          ✅ the times of a converted track made acceptable to the decoder model (clamped, cut at the end of the video,
│  │  │                                 an end 20 s after the start not believed, a screen under 0.2 s dropped, equal ones merged), with the counts; pure, any payload
│  │  ├─ subtitle_geometry.py        ✅ where the video picture lands on the frame of the disc (the rule of the fit filter: pure) and so
│  │  │                                 where a converted subtitle canvas goes
│  │  ├─ subtitle_bitmap.py          ✅ what the plan says of the converted picture tracks: the experimental warning, once for each title
│  │  ├─ subtitle_notes.py           ✅ what the plan says of the subtitle files and of the new options: styles dropped (an ASS file), styles kept
│  │  │                                 and the forced track (experimental, once for each title), the option that a track cannot have
│  │  ├─ pgs_offset.py               ✅ the offset of a PGS track that is copied: the display sets moved by the offset, those before 0 or past the
│  │  │                                 end dropped with the screens that follow them in the same epoch, and counted; pure, no `pgs.py`
│  │  ├─ pgs_preview.py              ✅ a picture as the palette of the stream shows it (quantized, recoloured): the preview of the look; no Qt
│  │  ├─ subtitle_look.py            ✅ what the plan says of the look: the experimental box, a copied or converted track that keeps its own pictures
│  │  ├─ menu_palette.py             ✅ palette shared by the buttons of a menu: 254 colors, flat areas exact
│  │  ├─ pes_check.py                ✅ judges: unbounded non-video PES (C9 on a player), PTS/DTS of a stream
│  │  ├─ copy_rules.py               ✅ what a copy accepts: one table, a row for each format, rate and scan type (size, shape of the
│  │  │                                 pixels, references, slices, key pictures…), read by the analysis, the examination of the clip,
│  │  │                                 the plan, the report and the qualification tool — a leaf: no Qt, no bdmvkit
│  │  ├─ h264.py                     ✅ H.264 read for a copy: NAL units, SPS (with the numbering of the pictures) and VUI (HRD), PPS, slice headers (field pictures), the head of an access unit (delimiter, parameter sets and whether they are the ones that the first slice names, a set written twice, recovery point SEI)
│  │  ├─ h264_headers.py             ✅ a whole slice header read and written again with other numbers (frame_num, order of display, marking, reference lists), the SEI messages that carry numbers; the slice data is never touched — no Qt, no ffmpeg
│  │  ├─ idr_start.py                ✅ the first picture of a copied video made an IDR picture without encoding it again: the planner of the new numbers, the rewriting of the clip in one pass in constant memory, the check by decoding — for the forced copy (#33; called by `bdmvkit_writer._start_on_idr`)
│  │  ├─ video_copy.py               ✅ a copied video judged picture by picture, against its row of the table; chapters on key pictures (IDR, or open-GOP I)
│  │  └─ hdmv.py · index.py · movie_object.py · playlist.py · clipinfo.py · igs.py · m2ts.py
│  │                                 🔜 native writer, only if the audit or the tests call for it
│  │
│  ├─ diagnostics/                   judges of a finished disc, sharing no code with the writer — NO Qt
│  │  ├─ bdparse.py                  ✅ second reader: index, MovieObject (HDMV), MPLS, CLPI, M2TS, IG
│  │  ├─ semantics.py                ✅ does the disc do what is expected: titles, menus, buttons, EP tables
│  │  ├─ popup.py                    ✅ the pop-up menu of a movie, for `semantics.py`: where a player looks for it, whole, alone in its clip,
│  │  │                                 its buttons apart from one another, the second buttons hidden behind those of the chapters
│  │  ├─ expectations.py             ✅ what a DiscPlan expects, derived without the writer's code
│  │  ├─ video_format.py             ✅ the video format and frame rate codes that a 720 disc declares in its index, clips,
│  │  │                                 PlayLists and menus (its own table, compared with the writer's by a test)
│  │  ├─ audio_types.py              ✅ the coding type and the attributes that a disc declares for each sound track (PlayList,
│  │  │                                 clip information, PMT), judged only for a movie that keeps a DTS or an LPCM sound (its own
│  │  │                                 tables, compared with the writer's by a test)
│  │  ├─ ig_pictures.py              ✅ buttons decoded from the IG stream, compared with their PNGs
│  │  └─ udfcheck.py                 ✅ UDF structures of an image: revision, metadata partition, tags
│  │
│  ├─ raster/                        menus and subtitles drawn in pure Python, for Android — NO Qt
│  │  ├─ menus.py                    ✅ the pictures of gui/menu_raster.py (ffmpeg reads the images of the menus), the
│  │  │                                 effects of core/effects.py with them
│  │  ├─ subtitles.py                ✅ the pictures of gui/subtitle_raster.py
│  │  ├─ fonts.py                    ✅ Liberation Sans: outlines, widths and kerning of its letters
│  │  └─ canvas.py                   ✅ outlines filled with smooth edges (in one color or the bands of a gradient),
│  │                                    their masks, pictures laid over them, PNG
│  │
│  └─ gui/                           PySide6 — the only package that imports Qt
│     ├─ app.py                      ✅ QApplication, Fusion style, icon, preferences, journal, project or
│     │                                 template as an argument or handed by the system (FileOpener)
│     ├─ crash.py                    ✅ unexpected errors: journal, then a dialog told once from the event loop
│     ├─ links.py                    ✅ the addresses of the Help page; the only doors to the browser and the
│     │                                 file manager
│     ├─ recovery.py                 ✅ the copy a window keeps of its unsaved changes, the offer at startup
│     ├─ self_test.py                ✅ --self-test: on-demand modules, Qt plugins, catalogs, Qt translations,
│     │                                 the window, templates
│     ├─ icon.py                     ✅ icon drawn by Qt (16 to 256 px) and the executable's .ico file
│     ├─ preferences_dialog.py       ✅ "Preferences": ffmpeg folder, status of the tools found, appearance,
│     │                                 main color, title bar of the system (Windows), language
│     ├─ main_window.py              ✅ the window (`MainWindow`): it assembles the parts of `shell/` around the
│     │                                 canvas (the menus in tabs without a tab bar) and the File view, holds
│     │                                 the project and answers what they ask; right-click menu of the canvas,
│     │                                 videos and projects dropped on it, the size gauge (one pause after the
│     │                                 last change, one computation)
│     ├─ actions.py                  ✅ every action of the window and its icons, and the menu bar of macOS
│     │                                 (`WindowActions`, base class)
│     ├─ shell/                      ✅ the parts of the window around the menu: they show what the window
│     │  │                              gives them and tell it what the user does; the window holds the project
│     │  ├─ title_bar.py             ✅ name of the project and whether it is saved, File button, save, undo,
│     │  │                              redo, Edit / Simulation, search; the buttons of the window
│     │  ├─ toolbar.py               ✅ add, media and menus, arrange, the size gauge, Compile and Burn; what
│     │  │                              gives up its labels as the window narrows, and sets the width
│     │  │                              under which the window cannot go (that of its narrowest level)
│     │  ├─ sidebar.py               ✅ left panel: thumbnails of the menus, titles (with the marker of the
│     │  │                              one that starts the disc), and the layers list
│     │  ├─ project_menu.py          ✅ right-click menu of the menus and the titles of that panel, with the
│     │  │                              entry that starts the disc with a title
│     │  ├─ inspector.py             ✅ right panel: the tabs "Properties", "Title", "Navigation" and "Style"
│     │  ├─ status_bar.py            ✅ the hint, the "View" button, Edit / Simulation and the zoom
│     │  ├─ file_view.py             ✅ File view: the rail, the pages (Home, New, Open, Information, Help); the
│     │  │                              Information page says how the disc starts
│     │  └─ commands.py              ✅ the names of the commands and the search that runs one (Alt+Q)
│     ├─ design/                     ✅ the look of the interface; knows nothing of projects or discs
│     │  ├─ tokens.py                ✅ colors and sizes (dark and light; compact below 1500 px), the main color
│     │  │                              kept readable in both
│     │  ├─ theme.py                 ✅ the palette and the style sheet over Fusion, for the whole application,
│     │  │                              and the mode of the system followed
│     │  ├─ style_*.py               ✅ the style rules of each part: editor, side panels, File view, the dialogs
│     │  │                              of compiling, burning and diagnosing, and the others
│     │  ├─ icons.py                 ✅ the icons, SVG paths drawn by Qt in the colors of the theme
│     │  ├─ widgets.py               ✅ collapsible sections, segmented controls, pills, dots, thin gauges,
│     │  │                              elided labels
│     │  ├─ chrome.py                ✅ the title bar that BDStyler draws itself on Windows
│     │  ├─ dialog.py                ✅ `ShellDialog`: header, body and footer of BDStyler's dialogs, on a
│     │  │                              `FittedDialog` (it holds on a small screen)
│     │  ├─ appearance.py            ✅ the names, descriptions and icons of the appearances: dark, light, the
│     │  │                              system's
│     │  └─ accent.py                ✅ the choice of the main color: swatches, a color of one's own
│     ├─ project_files.py            ✅ new, open, recent, save, missing files, recovery at startup
│     │                                 (`ProjectFiles`, base class)
│     ├─ background.py               ✅ a task outside the interface thread, behind a dialog that can stop it
│     ├─ frame_loader.py             ✅ the pictures of a title, one extraction at a time off the interface thread, the
│     │                                 latest request wins, threads joined at quit (`FrameLoader`, `stop_all_jobs`)
│     ├─ template_gallery.py         ✅ cards, details and color variants of the templates, for the File view
│     │                                 and the palette dialog
│     ├─ template_files.py           ✅ templates in the window: new project, save as template, import,
│     │                                 export, rename, delete (`TemplateFiles`, base class)
│     ├─ template_form.py            ✅ the dialogs that name a template
│     ├─ palette_dialog.py           ✅ "Color palette": colors, variants, preview
│     ├─ document.py                 ✅ ProjectDocument: model + QUndoStack + signals
│     ├─ commands.py                 ✅ QUndoCommand (mergeable SetField, Add/Remove/Reorder…)
│     ├─ operations.py               ✅ high-level editing operations (testable without widgets);
│     │                                 `set_disc_start`, the one rule of the start of the disc (the Title tab, the right-click menu
│     │                                 of a title, the window command)
│     ├─ group_ops.py                ✅ Group / Ungroup as undo steps (testable without widgets; the logic is `core/groups.py`)
│     ├─ arrange_actions.py          ✅ the Group and Ungroup actions, slots and enabled state (`ArrangeActions`, mixin of the window)
│     ├─ guide_ops.py                ✅ make, move, remove and clear the guides of a menu as undo steps (testable without widgets)
│     ├─ guide_actions.py            ✅ the rulers, Clear guides and the grid step with its four choices (`GuideActions`, mixin of the window)
│     ├─ clipboard.py                ✅ menu elements on the clipboard (JSON under a private MIME type)
│     ├─ painting.py                 ✅ element painters (shared by the editor and the rasterization), the effects of
│     │                                 core/effects.py with them
│     ├─ menu_raster.py              ✅ rasterization: background + 3 states per button → PNG (reads a DiscPlan), previews
│     ├─ subtitle_raster.py          ✅ subtitles rendered to images (QImage: usable in a worker thread); the outline, the box and the family of the font
│     ├─ layer_rows.py               ✅ the rows of the layers list from a menu, and where a drop puts the stack (pure: no
│     │                                 widget; the groups are rows over their members)
│     ├─ layer_ops.py                ✅ eye, lock, rename and reorder of the layers as undo steps (testable without widgets)
│     ├─ layer_glyphs.py             ✅ the symbols of the rows (kinds, eye, lock), drawn with a `QPainter`
│     ├─ layer_delegate.py           ✅ how a row is painted and a name edited: the colors of the interface or of the palette
│     ├─ layers_panel.py             ✅ the layers list (`LayersPanel`): follows the document and the scene of a tab,
│     │                                 selection in step with the canvas, clicks, rename, drag and drop
│     ├─ properties_panel.py         ✅ inspector: menu, text, image, shape (their effects included), button, action editor
│     ├─ descriptions.py · qt_utils.py   ✅ (`start_mark`: the words that the lists of the window use for the
│     │                                 title or the menu that starts the disc)
│     ├─ screen_fit.py               ✅ windows that hold on a small screen: `room`, `moved_inside`, `FitScrollArea` (no stop of the keyboard, no bar where it asks for all its contents, the background of its dialog) and `FitLog` (parts that give way where the screen is short), `FittedDialog` (the base of `ShellDialog`: opens inside its screen, as high as its wrapped texts need, comes back inside it; best effort: a failure is logged and the dialog is shown); imports nothing of `gui`, so that it is copied as it is onto the older lines
│     ├─ menu_editor/
│     │  ├─ scene.py                 ✅ MenuScene: model → items, selection (a group is selected as one), snapping,
│     │  │                              simulation (movie over it)
│     │  ├─ drag.py                  ✅ what a drag snaps to: `menu_lines`, `Snapper` (built once at the press), `DragSession`
│     │  │                              (the selection as one box, one offset)
│     │  ├─ overlay.py               ✅ the pink lines of what a dragged box lies on (editor only, never in a picture of the disc)
│     │  │                              and the cyan guides, with the one being made or moved (`paint_guides`)
│     │  ├─ rulers.py                ✅ the two rulers and their corner, along the viewport: ticks that follow the zoom and the
│     │  │                              scrolling, a mark for the mouse; `tick_step` (pure)
│     │  ├─ guides.py                ✅ the mouse on the guides: dragged out of a ruler, moved, taken off (`GuideEditor`); `grabbed_guide` (pure)
│     │  ├─ view.py                  ✅ MenuView: zoom, panning, fitting, image drop
│     │  ├─ items.py                 ✅ Text/Image/Shape/ButtonItem + handles
│     │  └─ geometry.py              ✅ resize computation (pure), with the snapping of the moving edges
│     ├─ title_panel.py              ✅ "Title" panel: identity, the box that starts the disc with the title, end of playback, video (and its deinterlacing),
│     │                                 audio and subtitle tracks
│     ├─ track_table.py              ✅ track table shared by its audio and subtitle lists; its "On the disc" column takes the width of its
│     │                                 longest text, no more than leaves "Track" its minimum: the table never scrolls sideways
│     ├─ audio_mode_box.py           ✅ "Sound of the selected track": the choice of the sound of an audio track and, in orange, why
│     │                                 a kept sound is converted
│     ├─ toggle_box.py               ✅ the check box of a choice of the disc that is a switch (`ToggleBox`, `chosen(bool)` on a click only,
│     │                                 `set_value` never emits): the box behind the subtitles and the volume
│     ├─ loudness_box.py             ✅ "Normalize the volume (EBU R128, -23 LUFS)": a `ToggleBox`, its tooltip says what it does and what it costs
│     ├─ subtitle_look_box.py        ✅ the "Subtitles" group of the "Compile" dialog: size, colour, outline, margin, font and the box (experimental),
│     │                                 with the live preview; `chosen(field, value)`, each one an undo step
│     ├─ subtitle_preview.py         ✅ the preview of the look: a fixed two-line sample drawn by `subtitle_raster` on the interface thread,
│     │                                 recoloured as the palette would, over a neutral 16:9 picture
│     ├─ font_choice.py              ✅ the list of the families of the machine, the project's family kept (and marked) when the machine lacks it
│     ├─ subtitle_track_box.py       ✅ "Settings of the selected track": colour, size, time offset, forced flag and styles kept of one subtitle track under its table, and why a
│     │                                 copied PGS track cannot have them
│     ├─ chapter_editor.py           ✅ chapter editor (input, adding, deleting, automatic, detected), the picture above
│     │                                 its table, "Add here" / "Move here", "Detect" (in a task)
│     ├─ frame_preview.py            ✅ the picture of a title at an instant, with slider, steps and the instant in
│     │                                 `HH:MM:SS.mmm`; asks only when shown, one picture at a time, a message in its
│     │                                 place when there is none (`FramePreview`)
│     ├─ chapter_slider.py           ✅ the slider of the preview: milliseconds, a tick per chapter, keys by picture,
│     │                                 second and minute (`ChapterSlider`)
│     ├─ frame_picker.py             ✅ "Choose on the picture…": the dialog that picks the instant of a button's
│     │                                 thumbnail on the picture of its title (`FramePickerDialog`)
│     ├─ media_browser.py            🔜 media browser / timeline
│     ├─ compile_dialog.py           ✅ "Compile disc": outputs, checks, QThread, progress, cancellation, burn
│     ├─ output_parts.py             ✅ what the compile, burn and diagnosis dialogs share: headings, header pill,
│     │                                 forms, rows of checks, size in the footer, a body that scrolls
│     ├─ disc_combos.py              ✅ the lists of the choices of the disc as widgets: `option_combo`, `FormatChoice`
│     │                                 (the video format and its note) and `RateChoice`, the row of the frame rate (the
│     │                                 list of the format, the suggestion, a rate a disc cannot have)
│     ├─ size_gauge.py               ✅ the size gauge: text, hatched bar, tooltip, menu of the disc and of the
│     │                                 quality of the video (built from `core/disc_choices.py`), lock; `StatusRoom`:
│     │                                 the selection and the pointer leave a status bar without room for them
│     ├─ burn_dialog.py              ✅ "Burn the disc": an image or a disc folder, burners, disc, speed, copies, progress, stop, another disc, check a disc
│     ├─ burn_workers.py             ✅ its threads: the look at the drives, the burn (and the image of a folder, first), the check of a disc
│     ├─ burn_series.py              ✅ the copies of a series (no Qt): how many are done, and when the disc of the next one is in the drive
│     ├─ burn.py                     ✅ the tool of the system from a window: none, one that asks nothing, one that fails
│     └─ diagnosis_dialog.py         ✅ "Diagnose a disc": folder or image, compared with the project, report
└─ tests/                            without a display (Qt "offscreen"); see §7 for the counts
   ├─ conftest.py                      sample project, session QApplication, --run-slow option
   ├─ models/ · core/ · test_tasks.py  pure logic
   ├─ test_cli.py                      the command line: its commands, help in each language, Ctrl+C
   ├─ cli/                             `templates` and `new`; `burn` of the command line on the simulated drive:
   │                                   copies, verify-only, saved settings, a disc folder, the next disc; `--frame-rate` and `--video-format` of `validate`, `compile`
   │                                   and `inspect` (shared fixtures in its conftest)
   ├─ test_repository.py               the forms that "Report a problem…" opens, the links of the documents, the version
   ├─ test_android_bridge.py           the Python side of the Android application: imports, ffmpeg, language
   ├─ test_android_films_disc.py       its disc of videos: slots of the template, chapter buttons, frame rate, texts, image name
   ├─ test_android_licences.py         the licenses of the APK: inventory, gaps, texts not shipped by a package
   ├─ test_android_editor.py           its editor: each change, the file written back, recovery, undo
   ├─ test_android_preview.py          the elements of a menu drawn one by one for its screen
   ├─ test_android_editor_kotlin.py    its screens against the core: operations, answers, strings
   ├─ test_android_glyphs.py           the tablet window: its colors and icons are those of gui/design/
   ├─ test_android_tablet.py           the tablet window: looks, sizes of the panels, gauge, what the documents say
   ├─ bdmv/                            plan, ATS (synthetic streams), simulated bdmvkit adapter, extras
   ├─ diagnostics/                     the judges on discs described by hand, udfkit images, their imports
   ├─ encoders/                        ISO image with the real udfkit (pure Python, fast)
   ├─ burn/                            the burn on a simulated drive and on the recorded answers of a real one
   │                                   (data/), the structures of each system, hdiutil as a stand-in; burning
   │                                   tools found and started as stand-ins (no test reaches a real drive)
   ├─ raster/                          the drawing without Qt against that of Qt: places, sizes, colors, the effects
   │                                   of the elements; the menus of earlier projects, byte for byte
   ├─ gui/                             document, commands, scene (real mouse events), the window and its
   │                                   parts (title bar, toolbar, panels, File view), rasterization, background
   │                                   tasks, compilation, burn and diagnosis dialogs, recovery (a session
   │                                   killed for real), unexpected errors, the entry point
   └─ integration/                     full pipeline with the real ffmpeg, bdmvkit and udfkit (libbluray,
                                       an image over 4 GiB: --run-slow)
```

### Dependency rules

```text
gui ─────▶ core ─────▶ models          models knows no one
 │          │
 │          └─▶ encoders, bdmv         (through core.pipeline only — the gui does not call them directly)
 └────────────────────▶ models
                       bdmv ─▶ encoders (ffprobe, ffmpeg, runner)    encoders does not know bdmv
gui, cli ─▶ burn                       burn knows tasks.py and i18n.py only: an image is a file to it
gui, cli ─▶ core.folder_image          the image of a folder, which they hand to burn: folder_image never imports burn

tasks.py, files.py, subtitles.py, i18n.py (leaves, without dependencies) ◀── all the others
gui/menu_raster ─▶ bdmv.plan (types only), bdmv.menu_palette    gui/subtitle_raster ─▶ subtitles (types only)
raster.menus, raster.subtitles ─▶ the same, and models
diagnostics ─▶ bdmv.plan (expectations only), standard library otherwise: never the writer
bdmv.audio_chain ◀── bdmv.plan, bdmv.compliance, bdmv.bdmvkit_writer    audio_chain imports the standard library only (the plan types for the checker alone)
bdmv.bdmvkit_writer ─▶ bdmv.writer_loudness ─▶ bdmv.loudness, encoders.loudness    the writer's own types (`_ClipJob`, `_ClipTrack`) only under TYPE_CHECKING: no cycle
bdmv.idr_start ─▶ bdmv.h264, bdmv.h264_headers, bdmv.video_copy (the PID only), encoders.runner (ffmpeg, for the check)    no Qt, no bdmvkit
```

* `models/`, `core/`, `encoders/`, `bdmv/`, `burn/`, `raster/` **must never import PySide6**: compilation
  runs in a worker thread/process and must stay testable without a display. A test starts a fresh
  interpreter and checks that importing the package loads neither Qt, nor `bdmvkit`, nor `udfkit`
  (`tests/bdmv/test_packaging.py`; for `burn/`, each of its modules, those of the other systems included:
  `tests/burn/test_job.py`).
  The Android application relies on it (`tests/test_android_bridge.py`); a disc is compiled as it will do it,
  without Qt, by `tests/integration/test_disc_without_qt.py`, its sample disc by
  `tests/integration/test_android_sample_disc.py`, and a disc of videos, up to its stop, by
  `tests/integration/test_android_films_disc.py`.
* `i18n.py` depends only on the standard library (gettext): the messages of `models/`, `core/`, `encoders/`
  and `bdmv/` are translated without Qt, in the worker thread as in the interface.
* The optional libraries (`bdmvkit`, `udfkit`) are only imported **when writing**, through `importlib`;
  `missing_requirements()` says what is missing without running anything.
* The only exceptions to "the gui does not call `bdmv`" are **pure** reads: the plan's types by
  `gui/menu_raster.py` (which rasterizes exactly what the plan names), and the compliance verdicts, which the
  side panel shows through `core/media_import.py`. The compile dialog only knows `core/pipeline.py`, which
  re-exports the `BdmvWriter` / `IsoBackend` interfaces it needs; the diagnosis dialog only knows
  `core/diagnosis.py`, which re-exports `PlanError` and reaches the judges of `diagnostics/` for it.
* Inside `gui/`, `design/` knows nothing of projects or discs (of `core`, it only reads the names of the
  main colors, `core/settings.py`), and `shell/` shows what the window gives it and tells it what the user
  does: the window holds the project. The layers list is the one part of it that changes the project itself,
  through the undo stack.
* `diagnostics/` judges what `bdmv` writes: it shares no code with the writer, `bdmvkit` or `udfkit`, so that
  a mistake of the writer is not repeated by its judge (`tests/diagnostics/test_independence.py`).
* `bdmv` may use `encoders` (the writer analyzes its sources with `ffprobe` and runs ffmpeg through
  `encoders/ffmpeg.py`); the reverse is forbidden: an encoder knows nothing about the disc format.
* Compliance lives in `bdmv/compliance.py` and not in `core/` (as originally planned): the plan needs it, and
  `bdmv` must not depend on `core` (it is `core` that depends on `bdmv`).
* `burn/` is a leaf of its own: it knows neither the project nor the disc format, and nothing but the
  interface and the command line calls it. Its modules for Windows, Linux and macOS are imported on every
  system (their structures are checked everywhere); only the functions that call a system need it.
* External programs are **always** called through `subprocess` (never with `shell=True`), with a list of
  arguments; paths come from the settings, never from a concatenated string.

## 3. Design decisions

| Decision | Why |
| --- | --- |
| **Dataclasses + home-made serializer** (`models/serialization.py`) rather than pydantic | No extra dependency, hence no native extension to install (the test machine blocks unsigned DLLs: compiled `mypy` is refused there). The serializer pinpoints the error (`menus[0].elements[2].rect.width: integer expected`), handles unions of elements through a `kind` field, ignores unknown fields. |
| **References by identifier** (`uuid`), BD numbers computed at compile time | Links (action target, neighbor, default button) survive insertions, deletions and reorderings. The numbers imposed by the format (title, 16-bit `button_id`, PlayList) are never stored. |
| **A single `QUndoStack` per project**, every change through a `QUndoCommand` | Consistent undo/redo across menus, titles and structure; the "modified" flag comes for free from `isClean()`. Repeated changes to the same field (typing, arrow keys) **merge** into one step. |
| **The document is the only one to mutate the model**, it emits signals; scene and panels listen | No duplicated state: a graphics item reflects the element, it does not own it. Dragging or resizing only writes to the model (undoable command) when the mouse is **released**. |
| **The palette of each menu chosen by BDStyler** (`bdmv/menu_palette.py`), not left to the writer | An IG stream gives a menu one palette for all the states of all its buttons. `bdmvkit` makes the pictures fit by dropping low bits of every channel, alpha included: the templates' menus fell to 4 or 3 bits — an opaque button 94 % opaque, a faint fill gone, up to 31/255 off on the disc (`ig_reconstruct.py`), where a menu with the default style stays at 5 bits. BDStyler now chooses the palette among the colors of the pictures (the most frequent first, then the color worst served, weighted by the square root of its pixel count), before writing the PNGs: flat areas exact, an antialiasing shade takes the nearest entry; `bdmvkit`, given 254 colors, keeps them. A color is only compared with the entries that can serve it better than its own, which changes the time and nothing else. Beyond 32,768 distinct colors, which photographs in a pop-up menu have (all its pictures share the palette) and which the buttons of an ordinary menu, a fill, a border and a label each, do not reach (32,003 for 48 buttons with nine colors of their own each), the 2048 most frequent stay and the others are first counted with those that differ from them by a few low bits: six photographs of 400×225 (110,000 colors) take 0.8 s instead of 8.5 for the same mean error (4.15 levels instead of 4.18) and a worst one of 31 instead of 23, one of 480×270 (35,000 colors) 0.55 s instead of 2.8 (2.53 instead of 2.57, 14 instead of 13). **254, not 255** (2026-12-06, release 0.11.0): a palette has 256 entries, `bdmvkit` keeps entry 0 for what is transparent and numbers the colors from 1, and entry 255 is transparent by definition of the format — a palette does not define it. Releases 0.4.0 to 0.10.0 chose 255 colors, and the last one took entry 255: libbluray shows such a palette as it is written, and a set-top player drew no button at all, though the buttons answered the remote (QUALIFICATION §5). The judge of a finished disc (`diagnostics/semantics.py`) now refuses a palette that defines entry 255. Measured against the editor's rendering, over the menu's background: mean error 0.01 to 0.08 level instead of 2 to 17, pixels more than 8 levels off 0.2 % at most instead of 33 to 99 %; 0.1 to 0.4 s per menu. |
| **Shapes as polygons, in the models** (`models/shapes.py`) | The editor (Qt) and the pictures made without Qt for Android (`raster/`) draw the very same outlines: a shape is a list of points in its box, and its stroke a ring inside it rather than the pen of one toolkit, so that both agree and the stroke never leaves the shape. Rectangles and ellipses keep their earlier painting, so existing menus look exactly as before: the pen of Qt, half of the stroke on each side of the edge, which comes out of the box once the stroke is wider than a side. The renderer without Qt draws such a border as what lies between its two moved edges as long as that is the same thing, and takes the polygons of the pen (`box_drawing`) when it is not (`box_stroke_fits`: a stroke as wide as the smaller side or wider, square corners whose inner edges cross, round corners or an ellipse whose moved edge would cut more than a quarter of a pixel). A shape turns by any angle about the centre of its box, rectangles and ellipses with the others (`figure`): the same points, turned, so that a turned shape may go beyond its box. |
| **A variant is the same builder with other colors** (`core/templates.py`) | Texts, positions, navigation and slots are written once per template; a variant only changes the theme given to it, which the tests check (same content, different colors). |
| **A palette read from the menus; the variants recorded in the project** (`core/palette.py`) | The colors are not names that the elements refer to: every element keeps its own colors, as before, and the palette is what the menus show at that moment. Colors are compared without opacity, so that a faded shade follows the color it fades. The variants cannot be read back from the menus, since two colors of one variant may be the same one in another: `Template.build` records them (`coloring_of_variants`, fields grouped when they agree in every variant), and a field follows its group only while it has its color. An earlier release ignores the record. |
| **A template of the user is a ZIP of a project and its files, read as a file from a stranger** (`core/user_templates.py`) | Sharing is the purpose, so a template may come from anyone. Nothing in it is run; only `template.json` and `assets/imageN.ext` / `assets/musicN.ext` are accepted, stored or deflated, within size limits; each file must start as its extension says (a "music" that is a playlist would let ffmpeg read other files of the machine); the project goes through the same reading as a project file, then through `template_project`, which keeps no video. Extracted files are named after their content, in a folder that BDStyler chooses. An imported template is written again rather than copied. A template of a later format or project schema is refused. |
| **Shared `gui/painting.py`** | Rendering a button in a given state is a pure function of a `QPainter`: the editor and the rasterization (`gui/menu_raster.py`: one PNG per state → `ODS` objects) use it identically — what you see is what you burn. |
| **The same pictures without Qt, in pure Python** (`raster/`), for Android | Chaquopy has neither PySide6 nor Pillow for Python 3.15, and the `Canvas` of Android only runs on a device, where no test could compare it with Qt. This code runs everywhere, and `tests/raster/` holds it to the pictures of Qt: same places (to a pixel or two), same colors, same palette shared by the buttons. Its price: a single family of fonts, Liberation Sans (as wide as Arial, in the Android application only), which replaces any other, and the Latin, Greek and Cyrillic alphabets only: text in another one is refused rather than drawn wrong. On the development PC, the menus of a template take 0.3 to 1.4 s (Qt: 0.2 to 0.8 s) and a subtitle 11 ms (Qt: 4 ms). It antialiases in gray, one coverage per pixel, like Qt on `RASTER_FORMAT` (below): never ClearType's colored edges. |
| **ffmpeg in the APK, as programs named like libraries** (`android/ffmpeg/build.sh`) | An application that targets Android 10 or later may only run programs from the folder where Android unpacks its native libraries: ffmpeg and ffprobe go there as `libffmpeg.so` and `libffprobe.so`, unpacked at installation, and the Python side links them as `ffmpeg` and `ffprobe` in a folder at the head of the PATH, again at each start since that folder moves at each update: the core and `bdmvkit` find them with `shutil.which`, unchanged. Each program holds the libraries of ffmpeg and x264, and needs only those that every Android offers (libc, libm, libdl, libz): a static program would carry the libc of the newest Android, whose system calls the seccomp filter of an older one may refuse. These programs need Android: the CI links the same objects statically and runs those through qemu, up to the sample disc of the application, checked by the judges. |
| **The videos of the phone read by their path, the image written into `Download/BDStyler`** (`android/…/Videos.kt`) | ffmpeg is a program of its own: it opens paths, not the `content://` addresses of the picker of Android, and copying each video first would take as much room again. The application lists the videos itself (MediaStore) and gives ffmpeg their paths, which Android lets its programs read through its file system of shared storage (Android 11 and later; before, with the permission to read storage): all the videos, or on Android 14 those the user chose, who can choose others at each new request. The image goes by path into `Download/BDStyler`, which every file manager shows and from which a computer copies it; its name carries the date and time, so it never meets a file left by an earlier installation, which the application could neither see nor replace. The disc itself is made in the storage of the application, emptied each time. |
| **The editor of Android: the changes in Python, the screens only show** (`editor.py`, `Editor.kt`) | The model, its validation and the file are those of the desktop: the screens show the state that Python answers (JSON) and send one operation at a time, named and checked in Python, which undo takes back by returning to a copy of the project made before it. No Qt, so no `QUndoCommand`: `tests/gui/test_android_parity.py` holds the operations on elements to those of the desktop. A menu is drawn element by element by `raster/` (`preview.py`), so what the screen shows is what is burned. No test can run the screens: `tests/test_android_editor_kotlin.py` reads the Kotlin code and checks every operation, argument, field and answer that it names against the Python side. |
| **A saved project keeps the paths it had** | A project made on a computer names files that the phone does not have at those paths: writing back the phone's paths would break it for the computer. The editor remembers, for each file found elsewhere, the path that the file had, and writes that one back; a file chosen anew is written as the desktop writes it, relative inside the folder of the project. Where the system gives the file chosen no path that ffmpeg can open, the application copies it into `Download/BDStyler/Media`, under the same name. |
| **The compilation in a foreground service** (`CompileService.kt`) | It lasts as long as the videos, often more, and Android stops an application in the background: the service shows its progress in a notification that can stop it, and a partial wake lock keeps the processor going with the screen off. Its type is `specialUse`: the types that would fit (`dataSync`, `mediaProcessing`) are stopped after 6 hours by Android 15, less than some compilations on a phone. The disc is prepared as on the desktop (`core.slots`, `core.pipeline.assess`), from a template whose empty slots are removed, at the Blu-ray frame rate closest to that of most of their duration; the judges then check it as “Diagnose a disc” does. |
| **The licenses of the APK inventoried at each build** (`tools/android_licences.py`) | What an APK embeds is decided by Chaquopy and Gradle, not listed anywhere by hand: the script reads it where they put it, the metadata of the Python packages in the zips of Chaquopy and the Android libraries in the graph of the variant, so that a new dependency appears in the inventory by itself. An Android library is under the Apache License 2.0 only if its group is known to be (AndroidX, Kotlin, kotlinx, and three named ones): any other is a gap, which the CI refuses. The texts that no package ships are kept in `packaging/licenses/`: that of Chaquopy (its tag 17.2.0), and those that python.org ships in its Windows build for libffi, bzip2 and Zstandard, the same libraries as in the Python of Chaquopy. |
| **Combos with Python values** (`ValueCombo`) | `QComboBox.itemData` converts a `StrEnum` to `str` through `QVariant`: the enumerated type would be silently lost. |
| **Connections through bound methods + `isValid` guard** | Qt destroys child widgets *before* cutting the window's connections; lambdas/`partial` would call deleted objects (`already deleted` errors seen, then fixed). |
| **One window, assembled from parts that only show and ask** (`gui/main_window.py`, `gui/shell/`, `gui/actions.py`) | 2.0 replaced the two interfaces of 1.x — the window with docks and toolbars, and one derived from it with a ribbon — by one: a feature is laid out once, the same on the three systems. The window holds the project; the title bar, the toolbar, the side panel, the inspector, the status bar and the File view show what it gives them and emit requests, or place its `QAction`s, whose text, state and shortcut they follow, so that a command is the same wherever it is reached. Without a menu bar, the window itself holds the actions, so their shortcuts work; macOS keeps a menu bar at the top of the screen, filled with the same actions. A test checks which commands no control or right click holds (`tests/gui/test_window.py`), so that none is lost. The place of the window, the panels shown or hidden and their widths are kept in the `QSettings` of BDStyler; the layouts that 1.x kept for its own windows (their docks, their ribbon) are left as they were, and the interface that 1.x wrote in the preferences is kept as read, for the installations that share them. **What reading the render found**, now pinned by `tests/gui/test_window.py`: a menu drawn by a style sheet shows no check mark for a checkable action that has an icon (`icons.icon(…, checked=…)` draws the icon of the checked state in the main color, and `QMenu::indicator:checked` draws the check of the others), and drops the title of a section (`widgets.menu_heading` puts a disabled `QWidgetAction` in its place); the status bar draws a message at a fixed x of 6 and its widgets at 2; the field of a combo box is its width less its padding and its drop-down (the padding is 4 px); a toolbar is never cut by a height shorter than its layout's minimum, and the Tab key does not stop on the tab bar. The command search runs a command once, however it was chosen (an arrow then Enter ran it twice). The layers list offers what the canvas offers (a right click opens the same menu as on an element, its heading holds Duplicate and Delete), so that no command needs the canvas to be reached. |
| **The title bar and the look are BDStyler's** (`gui/design/`) | Two schemes, the same on every system — a dark one, on which the menus being edited and their videos read best, and a light one — and the user's choice of the system's (the default, `DEFAULT_APPEARANCE`: followed live through `QStyleHints.colorSchemeChanged`, and dark where the system says nothing, as offscreen), dark or light (`Settings.appearance`; `tokens.theme(accent, scheme)`); the main color is the user's, and the shades drawn from it are made light or dark enough for what they carry to stay readable (`tokens.theme`). One palette and one style sheet over Fusion for the whole application, dialogs included (`theme.apply`); the side borders of the group boxes of the dialogs are transparent rather than `none`, which once squeezed the rows of the burn dialog (a test holds it). The icons are SVG paths in the code, drawn in the colors of the theme: no image file to ship or license; those that a widget keeps are drawn again when the mode or the color changes (a `restyle` method, called by `theme.restyle_all`), and a test compares every icon of the window in the two modes. On Windows the window keeps its system frame (shadow, rounded corners, resizing from the borders, snapping, the menu of the system) and only loses its caption (`WM_NCCALCSIZE`); the widgets of our bar are told apart from the empty room that moves the window (`WM_NCHITTEST`), and the maximize button answers as that of the system (`HTMAXBUTTON`), so that Windows 11 offers its layouts. Elsewhere, and on Windows with "Use the system title bar", the bar of the system stays and ours shows only what it holds. |
| **Versioned JSON project file, atomic write** | Readable in a diff, migratable (`_MIGRATIONS`), never a half-written project. |
| **Paths stored with `/`, relative to the project folder when they are inside it** (`core/locations.py`) | Windows / Linux portability, and a project that moves along with its videos. The other files keep their full path (a project moved alone finds them again); the folder it was saved in (`saved_in`) makes it possible to find those that followed the project (`../videos`, another drive, another system). In memory, all paths are full; a generic walk over the dataclasses (`map_paths`) handles every `Path` field, present or future. |
| **One bump of the project schema per release** (`Project.SCHEMA_VERSION` 8, `core/project_io.py`) | **Schema 4, release 1.1: guides and groups.** `Menu.guides` and `ElementBase.group_id` are optional fields, so the reader would load a schema 3 file without any migration — and so would BDStyler 1.0 load a file that has them — its reader ignores the fields it does not know — then save it again **without them**: guides and groups silently lost. Bumping to 4, with an identity migration, makes 1.0 refuse the file with the "more recent version" message instead. One bump serves both fields (and the whole release: no second bump for what is added later in it). Guides and groups are helps of the editor: no module that writes the disc (`bdmv/plan.py`, `raster/menus.py`, `gui/menu_raster.py`) reads them, and `tests/raster/test_disc_ignores_guides_and_groups.py` proves it (same plan, same pictures byte for byte, by both ways of drawing). **Schema 5, release 1.3: the deinterlacing of a title.** `Title.deinterlace` (`models/enums.py: Deinterlace`, `auto` / `off` / `on`) is an optional field of the same kind: 1.1 and 1.2 would read a file that holds `"off"`, ignore it and save it again without it, and the title would be deinterlaced again by the next version. `_MIGRATIONS[4]` is the identity, and 1.1 and 1.2 refuse the file. The bump is **the one of release 1.3**: the other fields that release adds, all with a default, reuse schema 5 — the fourth value `fields`, the field order of the analysis (`media.video.field_order`, `tff` / `bff`, absent in a file written before: the plan then says to analyze again) and the average frame rate of the analysis (`media.video.average_frame_rate`, absent in a file written before or when the file does not say: the plan then converts as 1.1 did and refuses to build fields) are three of them (`tests/core/test_project_schema_5.py`: a schema 4 file loads with every title `auto`, `off` and `on` round-trip, a file of a newer schema is refused, a template is written at the current schema). Unlike guides and groups, the choice reaches the disc (an `auto` title with an interlaced source is encoded differently from 1.1), but a template keeps no more of it than of the encoding: its titles are empty slots. **Another field of schema 5, no bump: the video format of the disc (#3).** `DiscSettings.video_format` (`models/enums.py: VideoFormat`, `"1080"` / `"720"`, written in the file as `disc.video_format`) is optional with the default `1080`, and takes the place of the persisted `disc.menu_resolution` of 1.1, which the reader ignores and the writer no longer writes (`DiscSettings.menu_resolution` stays, read only, the size of the format): the serialization already ignores a key it does not know, and the size of the menus was never a choice of the disc, only the default of a new menu. A file of 1.1 therefore loads as a 1080 disc, byte for byte what it was, and a project of a 720 disc is a project of 1.3 that 1.1 and 1.2 refuse with the others (`tests/core/test_project_schema_5.py: TestTheVideoFormat`). **Another field of schema 5, no bump: the AC-3 bit rate of the disc (#7).** `DiscSettings.ac3_bit_rate` (`models/enums.py: Ac3BitRate`, `"auto"` or `"192"` to `"640"` kb/s, written in the file as `disc.ac3_bit_rate`) is optional with the default `auto`, which is the 192 kb/s of a stereo track and the 448 kb/s of a 5.1 one that every disc has had: a file without the key loads as `auto` (schema 4 or 5), and 1.1 and 1.2 refuse a file of schema 5 anyway. The plan carries the rate of each converted track (`AudioPlan.bit_rate`, `None` for `auto`, a copied track and the music of a menu, which stay as they were), so a disc left at `auto` is compiled byte for byte as before (`tests/bdmv/test_writer_audio.py`, `tests/core/test_project_schema_5.py: TestTheAc3BitRate`). The rate is a choice of the disc and not of the template: a template keeps none. **Another field of schema 5, no bump: the sound of each track (#7).** `TrackSelection.audio_mode` (`models/enums.py: AudioMode`, `"auto"` / `"keep"`, written as `audio_mode` in each audio selection of a title) is optional with the default `auto`, which is exactly what every disc has had: a file without the key loads as `auto` and compiles to the disc it always did. The analysis of an audio stream (`media.audio[]`) gains two optional keys, `bit_depth` and `channel_layout`, which a file analysed before reads back as `null`: the sound of such a file is converted as before, and a lossless track whose original sound is asked for is refused with "analyze the file again" rather than written with a guessed depth. A value of `audio_mode` that is not in the list is refused with its path, as every enumeration, and a template keeps no choice of sound, its titles being empty slots (`tests/core/test_project_schema_5.py: TestTheSoundOfATrack`). **Another field of schema 5, no bump: the loudness of the disc (#11).** `DiscSettings.normalize_loudness` (a boolean, written as `disc.normalize_loudness`, since 1.3.0) is optional with the default `false`, which is the disc that every earlier project compiles to, byte for byte (the plan carries it as `DiscPlan.normalize_loudness`, the writer adds nothing to a command while it is off): a file without the key loads as `false`, a value that is not a boolean is refused with its path (`disc.normalize_loudness`), and a template keeps none, since whether the sound of a disc is brought to one level is a choice of the disc, not a look (`tests/core/test_project_schema_5.py: TestTheLoudness`). 1.1 and 1.2 refuse a file of schema 5 anyway, so none of them can load it and drop a choice. **Schema 6, release 1.5: the look of the subtitles (#10).** `DiscSettings.subtitle_outline` (`models/enums.py: SubtitleOutline`, `thin` / `normal` / `thick`) and `DiscSettings.subtitle_margin` (`SubtitleMargin`, `low` / `normal` / `high`) and `DiscSettings.subtitle_box` (a boolean, the EXPERIMENTAL box behind the text) are optional fields whose default, `normal` and `false`, is the look that every disc had, so a file of 1.4 would load without any migration. The bump is for the other direction, as for schema 5: 1.4 and the releases before it read a file with the fields they know and save only those, so a disc set to a thick outline and saved again by 1.4 would come back with the normal one. `_MIGRATIONS[5]` is the identity, and 1.4 refuses the file with the "more recent version" message instead; a project that uses none of the new fields is saved at 6 as well, because the version is that of the release and not of what a project uses. It is **the one bump of release 1.5**: the other fields that the release adds, all with a default, reuse schema 6 (the colour and the size of one subtitle track, below, and what the bitmap subtitles, the ASS and WebVTT files, the time offset and the forced flag need) (`tests/core/test_project_schema_6.py`: a schema 5 file loads with the usual look and is saved again at the current schema, the choices round-trip, a wrong value is refused with its path, the next schema is refused, what is saved now is refused when the schema is taken back to 5, which is what 1.4 knows, or to 6, which is what 1.5 and 1.6 know, a template is written at the current schema and refused by 1.4). A template keeps the look of its disc, size, colour, outline, margin, box and font, as it keeps its video format. **Another field of schema 6, no bump: the font of the subtitles (#10).** `DiscSettings.subtitle_font` (a text, written as `disc.subtitle_font`) is optional with the default `""`, the usual sans-serif that every disc was drawn with; a value that is not a text is refused with its path, and a family that the machine lacks is kept as it is (a project moved to another computer says so instead of changing its look in silence: `FontChoice` shows it as missing, `assess` warns, and the Qt renderer falls back to the usual font) (`tests/core/test_project_schema_6.py: TestTheFont`). **Another field of schema 6, no bump: the colour and the size of one subtitle track (#10).** `SubtitleTrack.color` (`SubtitleColor`) and `SubtitleTrack.size` (`SubtitleSize`), each `null` in the file for "the disc's", are optional with that default, so a file of 1.4 loads with every track like the disc, and 1.4 refuses a file that holds one for the reason above; a value that is not in the list is refused with its path (`titles[0].subtitle_tracks[1].color`). They belong to the track, so a template, whose titles are empty slots, keeps none, and an analysis made again keeps them as long as it keeps the track, as it keeps `audio_mode` (an SRT file keeps its look when the video is replaced, the tracks of a new video start with the disc's) (`tests/core/test_project_schema_6.py: TestTheLookOfATrack`, `tests/core/test_tracks_look.py`). **Another field of schema 6, no bump: the time offset of one subtitle track (#9).** `SubtitleTrack.offset_ms` is a whole number of milliseconds, `0` by default (a file saved before it loads with `0`), positive to delay the track and negative to advance it, at most an hour either way (`models/title.py: MAX_SUBTITLE_OFFSET_MS`). It applies to every kind of track, a copied PGS track included, and a number that is not a whole number is refused with its path (`titles[0].subtitle_tracks[1].offset_ms`) while a whole number out of range is refused with the path of the track and a message that names `offset_ms`, because `from_jsonable` gives a refusal of `__post_init__` the path of the object (`tests/core/test_project_schema_6.py: TestTheOffset`, `tests/core/test_tracks_offset.py`). **Another field of schema 6, no bump: the forced flag of one subtitle track (#9, EXPERIMENTAL).** `SubtitleTrack.forced` (a boolean, `false` by default: a file saved before it loads as `false`, and a value that is not true or false is refused with its path, `titles[0].subtitle_tracks[1].forced`) is set from the stream when a video is imported (a text or a picture stream, not a PGS one) and from a `forced` word at the end of the name of a subtitle file (`core/languages.py: has_forced_token`, which reads the name as `guess_language` does, so `The.Forced.Hand.fr.srt` is not forced). The writer flags the object of every composition of a drawn or converted track (`bdmv/pgs.py: write_pgs(..., forced=True)`, `bdmv/pgs_bitmap.py: write_bitmap_pgs(..., forced=True)`), and a copied PGS track keeps the flags of its own objects (`SubtitlePlan.forced` is never set for it and the plan says so with `title.subtitle_forced_ignored`); a track that is not forced is written byte for byte as before (`tests/bdmv/test_pgs_forced.py`, `tests/core/test_project_schema_6.py: TestTheForcedFlag`, `tests/core/test_tracks_forced.py`). **Another field of schema 6, no bump: the styles of an ASS or SSA track (#9, EXPERIMENTAL).** `SubtitleTrack.keep_styles` (a boolean, `false` by default: a file saved before it loads as `false`, and a value that is not true or false is refused with its path, `titles[0].subtitle_tracks[1].keep_styles`) asks an ASS or SSA file, or an ASS or SSA stream of the video, to keep the colors and the places it says (`bdmv/plan.py: subtitle_styled` is the one rule, shared by the plan, the panel and the phone; any other track that asks has the choice dropped with `title.subtitle_keep_styles_ignored`). A track that keeps nothing is read and written as before (`tests/core/test_project_schema_6.py: TestKeepStyles`, `tests/core/test_tracks_styles.py`). **Schema 7, release 2.0 (2.0.0rc1): the effects of the menu elements and the shapes turned about the centre of their box**: the row **Schema 7 for the effects** below, which says why that number is not 6. **Schema 8, release 2.2: the pop-up menu of a title**: the row **Schema 8 for the pop-up menus** below. |
| **Deinterlacing decided per title, before the picture is fitted** (`bdmv/plan.py: deinterlace_for`, `bdmv/video_chain.py`, `encoders/ffmpeg.py: DEINTERLACE_FILTER`) | Until release 1.1 an interlaced source was encoded as if it were progressive. Measured on 1.1: a 1920×1080 25 i/s source through `fit_filter` and `video_args` keeps its comb (`idet`: every picture top field first), and with the deinterlacer in front every picture is progressive. The default, `Deinterlace.AUTO`, therefore deinterlaces exactly when the analysis says the video is interlaced (`scan_type`): it **changes the encode of an existing project that holds such a source**, on purpose; `OFF` gives the old output (and the old warning, `title.interlaced_source`), `ON` deinterlaces whatever the analysis says, for a file that is wrongly flagged (`field_order` is stream metadata, not a measure of the pictures). The filter is `bwdif=mode=send_frame:parity=auto:deint=all`, one constant shared with the preview of the chapter editor: `bwdif` for its quality at a cost close to `yadif`'s (about a millisecond a picture at 1080: 0.41 s to 0.66 s for 10 s of 25 i/s, and 4.20 s to 4.24 s with the x264 pass); `send_frame`, one picture out for each picture in, as `send_field` would give 50 or 59.94 a second, which a 1080 disc cannot carry; `deint=all` because the plan has decided (`interlaced` would leave alone the pictures that are not flagged as interlaced, which is what a wrongly flagged file gives); `parity=auto` takes the order of the fields from the flag of each decoded picture, else the top field first: a bottom-field-first file whose pictures carry no flag is deinterlaced in the wrong order (measured), there is no choice of parity, telecined material is not handled, and progressive pictures stored as fields (PsF, flagged interlaced) are deinterlaced for nothing by `AUTO` (`tests/integration/test_deinterlacing.py` measures the loss; `OFF` is the way out). **Deinterlacer first, fit filter second** (`[0:N]bwdif…,scale…,pad…,setsar=1,fps=…[v]`): the fields are separated before anything scales the picture or drops pictures, which would blend or lose half of a field; a 59.94 i/s source on a 23.976 disc is deinterlaced at 29.97, then one picture in five is dropped (`title.frame_rate_resampled` says so, with the numbers). `bdmv/video_chain.py` is the one place that lists what comes before the fit filter and builds the graph, so that the conversions of the frame rate join it without touching the writer. **Never together with a copy**: a picture copied as is goes through no filter. `ON` refuses the copy (`title.copy_refused`: "désentrelacement demandé"). Since 1.3.0 an interlaced source that is a row of the table of `bdmv/copy_rules.py` (1080i at 25 or 29.97 on a disc at that rate) is copied with its fields in `AUTO`, `OFF` and `FIELDS` (the copy is no objection to the fields it keeps), and `check_copy` refuses any other interlaced source; a copied title carries the flags of the encode that would replace the copy (`deinterlace`, `field_coding`), because that is what the writer encodes if the examination of the copy refuses it (`bwdif` in `AUTO`), and `fields_built` is never set for a copy. Left as it is: a title asked to be copied, analysed as progressive, whose stream is coded with fields (field pictures, which the copy of 1.3.0 refuses too) is refused when the copy is examined, and is then encoded as the plan said, without deinterlacing; `ON` is the remedy. **The judge is `idet`**, run on the clip: the `field_order` that ffprobe reads in the written clip says nothing, `bdmvkit` writes the progressive pictures of a 25 or 29.97 i/s disc coded as interlaced whatever they were (`tests/integration/test_deinterlacing.py`). `ON` on a progressive source softens it a little (SSIM 0.99 against the original: one field is dropped and made again). **The report of the analysis says it too** (`core/media_import.describe_title`): a line of its own, "Désentrelacement : …", right after the one of the video, from `deinterlace_for` (the decision the plan takes), whatever the verdict on the video and the way it is encoded: it is not added to the verdict (the sentence about the fate of a compliant video is not told for a video to convert nor for a title forced to `TRANSCODE`), so that a title of either kind is told too. It says nothing for a progressive source left to `AUTO`, "forced" for `ON` on a source not announced interlaced, "none, the source is encoded as it is (combing possible)" for `OFF` on an interlaced one. The reasons why a copy is refused are one function, `bdmv/plan.py: copy_refusals` (the analysis's, "titre non analysé", and "désentrelacement demandé" for `ON`), read by `_video_copy` and by the report, so that a REMUX title forced to `ON` is no longer told "copied without re-encoding" while the plan re-encodes it. |
| **Real 1080i, experimental: the fields kept when nothing touches the picture or built from a progressive source at twice the rate of the disc, else the automatic mode** (`bdmv/field_coding.py`, `bdmv/video_chain.py: coding_args, picture_graph`, `bdmv/plan.py: TitlePlan.field_coding`, `encoders/ffprobe.py: _FIELD_ORDERS`, `core/media_import.py`) | Step 2 of the deinterlacing, **never chosen by `AUTO`**. `bdmvkit` 0.8.0 already codes the clips of a 25 or 29.97 disc as interlaced (`fake-interlaced=1:pic-struct=1`) and declares 1080i from the rate alone in the CLPI, PlayLists and index (`0x43`, `0x44`), so a native clip needs no patch of any table and a disc can mix both kinds of title; `coding_args` replaces that marker in the x264 command by `tff=1:pic-struct=1` or `bff=1:pic-struct=1`, the same post-editing as `_with_crf`, and stops with an error naming the title if the library's settings no longer carry the marker. The fields are kept only if **the fit filter changes nothing** (`field_coding_problems`, one function read by the plan, the report and the tests): the disc is at 25 or 29.97, the title is analysed, interlaced with a known `field_order`, 1920×1080, at the rate of the disc, in 4:2:0 (`yuv420p`, `yuvj420p`, deeper 4:2:0 too; 4:2:2 falls back): any scaling, bar or change of rate works on whole pictures and would mix the fields. **What is not met falls back to the automatic mode, not to `bwdif`**: asking for the fields never softens a progressive file, and the plan says why (`title.fields_unavailable`; a disc left out, `None`, skips the conditions that only the disc decides, as `check_copy(…, None)` does). `field_order` of ffprobe is read by its first letter, the field shown first (`tt` / `tb` top, `bb` / `bt` bottom: checked on x264 and MPEG-2 files against `idet`; an x264 stream coded top field first without a flag in each picture reads `tb`), the label of a container being metadata (measured by hand, no test pins it: an MKV written with `-field_order bb` over top-first pictures is read back as `bb`), so a wrongly labelled file is written with the wrong order, as `bwdif`'s `parity=auto` already follows the flags; and an analysis made before the order was kept says "analysez de nouveau". **A copy of a progressive video is refused** (`copy_refusals`: "1080i natif demandé": only an encoding makes the fields of a video that has none); since 1.3.0 the copy of an interlaced video that is a row of the table keeps its fields as they are, which is the 1080i that `FIELDS` asks for, and is told so (`title.video_copied`). Judged by four readers that are not the writer: ffprobe (`field_order` `tt` / `bb`), `idet` (top or bottom first, dominant), the SPS (`mb_adaptive_frame_field`, `pic_struct_present_flag`) and the independent judges of `bdstyler.diagnostics`; and the fields really are the source's: `tests/integration/test_native_1080i.py` measures the PSNR of the clip against its source (about 50 dB, 49 to 52 depending on the preset) and that of the same source deinterlaced by `bwdif` (31 dB), and asserts the gap between them. Not done: 1080i at 23.976 (no 1080i exists there), other sizes, 4:2:2, a change of field order inside a file, and the checklist J on a player (`--fields`: a disc at 25 with the fields kept was played in part on one player, 2026-12-11, the checklist not run) — the first three are about the kept route; see the built one below. **Second route (#5): the fields built from a progressive source at twice the rate of the disc** (50 on 25, 59.94 or 60 on 29.97, within the 0.4 % of `rate_conversion.conversion(…).kind is Kind.HALF`, the one tolerance, not a second constant), under the same choice (`Deinterlace.FIELDS`, renamed "1080i natif (expérimental)" in the table of `core/video_choices.py`; no new field, no bump of the schema (5 in release 1.3) and a project that holds `fields` simply gets the second route for such a source), never chosen by `AUTO`. `field_coding_problems` is now two functions: `_kept_problems` (the conditions above, minus the scan check, for an interlaced source) and `_built_problems` (disc at 25 or 29.97 — the only reason given otherwise —, a known source rate, a ratio of 2: no condition on the size, the colours or the order, since the picture is fitted and converted *before* the fields are made); `field_coding_for` gives the order of the source for the first and `BUILT_ORDER` (top field first, a progressive source has none of its own) for the second; `fields_built` (also `TitlePlan.fields_built`) says which. The chain is `[0:N]pre,<fit at twice the rate>,format=yuv420p,interlace=scan=tff[v]` (`video_chain.picture_graph`, the fit filter being bdmvkit's `fit_filter`, a pure formatter that takes the doubled rate), the encoder still gets the rate of the disc (`-r 25/1`) and `coding_args` replaces the marker by `tff=1:pic-struct=1`; `frame_pick` is 1 (a built title never picks one picture in two). **`format=yuv420p` before the weaving** makes the conversion of a 4:2:2 source happen on whole pictures; it was **measured not to be needed with ffmpeg 6.1.1** (a red bar in 4:2:2, the chroma of each field of the clip read back: a step of 16 px from field to field with and without it, the encoder's own conversion following the flags of the picture; `interlace` itself accepts 4:2:2 and gives it back as it is), so it is kept for not depending on that, and only the unit tests pin it. The `interlace` filter is GPL and has a vertical low-pass (`lowpass=linear`, its default, left as it is): added to the `-filters` check of the CI (qemu) next to `bwdif`. **One note, not two**: a built title gets `title.frame_rate_interlaced` ("vraies trames, 1080i : N positions de mouvement par seconde, la trame du haut en premier ; expérimental, non essayé sur une platine"), in place of `title.frame_rate_resampled` and `title.fields_native`, and the report says "1080i natif, trames fabriquées à partir des images de la source (expérimental)" on its deinterlacing line, so no text claims that a picture in two is dropped; the plain half-rate note of the other choices ends with "Le choix « 1080i natif (expérimental) » du titre garde tout le mouvement." when the fields could be built (`field_coding_problems` empty). **Measured** (real writer, 4 s of a white bar at a constant speed, draft preset, `tests/integration/test_built_fields.py`): 50p on 25: the bar moves 16 px from one field to the next, 100 fields in a row, `idet` 100 top first and none progressive, `r_frame_rate` 25/1, `field_order` `tt`, SPS MBAFF; the same source in `AUTO`: steps 0 and 32 (25 positions a second, whole pictures, `progressive`); 1280×720 and 4:2:2 50p give 1920×1080 `yuv420p` `tt`; 59.94 and 60 on 29.97 give 120 fields top first at `30000/1001`; 25p on 25 falls back to whole pictures with `title.fields_unavailable`. Synthetic cost (`testsrc2`, 8 s, 25 disc, written twice): 9.71 MB against 9.52 MB at the high quality preset (the fields built are not larger there), the draft 13.2 MB against 14.5 MB, +14 to +21 % of time at the normal preset and +14 to +15 % in the draft; the size at equal quality of a real film was not measured. Not done for the built route: a bottom-first order, another ratio than 2:1, a trial on a player. |
| **Rate conversion: one table, one place for the numbers, the exact multiples chosen by `select`** (`bdmv/rate_conversion.py`, `bdmv/plan.py: TitlePlan.frame_pick`, `bdmv/video_chain.py: pre_filters`, `core/media_import.py: describe_title`, `encoders/ffprobe.py: _frame_rate`) | Until release 1.1 a video at another rate than the disc's got one warning ("motion may judder") and went through the `fps` filter that ends bdmvkit's fit filter (`scale…,pad…,setsar=1,fps=N/D`, which shows for each picture of the disc the picture of the source nearest in time). `conversion(source, disc)` is now one pure function (no Qt, no bdmvkit; the plan reads it) that says the kind (`SAME`, `NEAR` within 0.2 % of the disc's rate: 24 on 23.976, 30 on 29.97; `HALF`: exactly twice; `DROP`; `REPEAT`), the pictures dropped or repeated a second, one in how many, whether the steps are even and the number of pictures to let go by. **The warning (`title.frame_rate_resampled`, the old code is gone) and the line of the report of the analysis ("Cadence : …", right under the line of the video, before the deinterlacing one) are built from the same sentence (`describe`)**, so that they cannot disagree: a test runs both over 11 rates and an unknown one × 3 discs × 2 encodings × 2 scans and compares the words. **The numbers were measured, not computed** (ffmpeg 6.1.1, a 64×36 clip whose pictures are numbered by 16 bits drawn in its top rows, run through the real `_clip_command` in the draft preset for 10 s, and read back: `tests/integration/test_rate_conversion.py` does it again): in Matroska, 25 → 23.976 drops 10 pictures (steps 1 ×229, 2 ×10), 23.976 → 25 repeats 10, 23.976 → 29.97 repeats 60, 29.97 → 23.976 drops 60 (1 ×179, 2 ×60), 29.97 → 25 drops 50, 25 → 29.97 repeats 50; 24 → 23.976 and 30 → 29.97 nothing in 10 s; 50 → 25 steps 2 ×249; 50 → 23.976 2 ×219, 3 ×20; 50 → 29.97 1 ×99, 2 ×200; 59.94 or 60 → 25 2 ×150, 3 ×99; 59.94 → 23.976 2 ×120, 3 ×119; 100 → 25 4 ×249; 100 → 23.976 4 ×199, 5 ×40; 100 → 29.97 3 ×198, 4 ×101. **A bug found by measuring, and the fix.** For a source at an exact multiple of the disc's rate each picture of the disc falls on a tie between two pictures of the source, and Matroska stores times rounded to the millisecond (its default timestamp scale), so the `fps` filter (`round=near`) decides by chance (the cause that fits the measures: the same material in MP4 or TS is regular): 59.94 on 29.97 in an MKV gave steps 1 ×109, 2 ×80, 3 ×110 (60: 1 ×3, 2 ×292, 3 ×4; 47.952 on 23.976: 1 ×69, 2 ×100, 3 ×70; 119.88 on 29.97: 3 ×109, 4 ×80, 5 ×110), where the same material in MP4 or TS has steps 2 (4) only. **The 50 on 25 MKV, the obvious suspect, is regular without help** (2 ×249). The fix is `select='not(mod(n\,N))'`, one picture in N, **after the deinterlacer and before the fit filter** (`[0:N]bwdif…,select=…,scale…,fps=…[v]`): the pictures kept keep their times, which fall on slot boundaries, so that the `fps` filter has nothing left to decide; steps are all 2 (4) in MKV, MP4 and TS (measured, all the exact multiples above). The plan chooses it (`TitlePlan.frame_pick`, 1 by default and in a plan JSON that predates it, no change of the project schema, which stayed 5 in release 1.3) for any whole ratio from 2 (tolerance 0.4 %: 60 on 29.97 is 2.002), generalised from the 2:1 the issue named once 119.88 showed the same bug; `Kind.HALF` stays for exactly 2:1. **Two guards**: never for a video that the analysis finds interlaced (the rate that ffprobe gives for such a stream can be that of its fields, and a select would then keep one field-picture in two of a stream that is already at the rate of the disc), and never for a copy (a copy goes through no filter; `check_copy` refuses a rate that is not the disc's, and the copy widened in 1.3.0 (#6) keeps that, every row of its table being at the rate of its disc, so the guard stays a second line, tested by patching `check_copy`). **PAFF**: for an interlaced stream coded in field pictures, `ffprobe` is said to give `r_frame_rate` 50 and `avg_frame_rate` 25; `ffprobe._frame_rate` takes the average when the video is interlaced and the base rate is exactly twice it (hand-written JSON tests; **not verified on a real PAFF file**, none was available). **PsF, measured on the disc** (`SPS` read by `scan_video`): the clip of a 25p source on a 25 disc, or of 29.97p on 29.97, is whole pictures in a stream that says it can hold fields (`frame_mbs_only_flag` 0, no MBAFF); at 23.976 it is a plain progressive stream; a source at the rate of the disc keeps every picture once, in order (steps all 1). **What is not done**: no blending, no interpolation, no change of speed (a PAL speed-up would move the sound, the chapters and the subtitles). The copied video is never told converted (`_rate_conversion` stays silent for a REMUX title that `copy_refusals` lets copy); Android shows the line through the same `describe_title`, no Kotlin changed. **Variable-rate videos, found by review (round 1): the pick was not safe without evidence of a steady rate.** `r_frame_rate` of a variable-rate file is the grid of its timestamps (60, 120, 600, 2000 for a phone or a screen recording), not the rate of its pictures: one in N of a 600 fps grid that holds 38 pictures a second would have left a slideshow. `avg_frame_rate` is the real rate for MP4 and TS, but **Matroska declares it (measured: a VFR clip of 390 pictures in 12 s says `120/1` for both)**, so only the times of the packets say the truth there. `VideoStreamInfo.average_frame_rate` (optional, schema 5, `encoders/ffprobe.py`) is the lower of `avg_frame_rate` and, for a progressive video at 40 fps or more, `ffprobe` calls over 240 packets at each of three places of the file, its start, a third and two thirds of the way in (`timing_command`, `parse_timing`: (n-1) divided by the span of the times once the last 16 are left out, about 50 ms a place; the average of the places counts, a place that cannot be read is left out, a timeout stops the reading and each place has 10 s at most; best effort: a failure leaves the average as it is; fewer than 30 times in a place is not measured). **Two defects of the first version of this measure, found by review (round 2) and measured**: the 240 first packets are in decoding order, so a deep pyramid of B-frames leaves holes among their times and the span is longer than the pictures it counts (libx265 `slower` at 60 a second read 58.8, libx264 with 16 B-frames 57.6: constant-rate files judged variable, with a false warning and the fields refused), which is why the last 16 times (the deepest reordering of an H.264 or HEVC stream) are left out of the count; and a Matroska file that begins at its grid and slows down (a screen recording: 5 s at 60 a second, then 4 a second for 60 s) was judged steady from its start alone and lost half of its pictures, which is why the packets are also read a third and two thirds of the way in (the seek lands on the keyframe before; measured on such a file: 23 a second on average over the three places, for 8 in all, so the figure in the warning is an indication, not a count). `rate_conversion.timing_of` compares it with `frame_rate` (steady within 2 %, irregular beyond, unknown when absent): irregular is `Kind.VARIABLE` (source rate = the average, no pick, so the plain `fps` filter chooses by time, as in 1.1; same warning code `title.frame_rate_resampled`, its own sentence), unknown (an analysis of 1.1, ffprobe says `0/0`) refuses to build fields (“analyze the file again”) and, for a progressive source at a whole multiple of the disc's rate, is `Conversion.left_to_filter` (`pick` stays the multiple the rates say, `frame_pick` is 1, `regular` is False): the plan chooses nothing and the warning says so (“about one picture of the source in N is kept, but the choice is left to the rate filter … can go by uneven steps … analyze the file again”) instead of the regular-intervals sentence of a known average, because **measured** (real writer, 10 s numbered clips, draft preset, average forgotten after the analysis) the plain `fps` filter gives in Matroska 59.94 on 29.97 steps 1 ×109, 2 ×80, 3 ×110, 60 on 29.97 1 ×3, 2 ×292, 3 ×4, 119.88 on 29.97 3 ×109, 4 ×80, 5 ×110 (with the average: 2 ×299, 2 ×299, 4 ×299), while 50 on 25 in Matroska and every MP4 are regular without it; an interlaced source is not told to analyze again (`frame_pick` leaves it to the filter whatever the average); the disc rate suggested at import counts such a video at its average (`effective_rate`). **A ratio cap on the pick was not added**: a steady 8x file legitimately picks one in eight; the guard is the evidence, not the ratio. **A quarter-slot shift of the times (`setpts`) instead of `select` was measured and rejected**: 60 on 29.97 is 2.002x, the shift gives steps of 1, 2 and 3, where `select` by count gives 2 everywhere. **The disc at 25 or 29.97 is declared 1080i by the writer** (bdmvkit 0.8.0 writes whole pictures flagged as interlaced, PsF) for every title, fields or not: `field_coding.disc_note` is the one experimental warning (`disc.frame_rate_interlaced`, in the plan, so in the checks of the dialog and in `validate`); a disc at 23.976 has none. `FrameRate` is bounded to 0.001..1000000 a second (a value that `1e-400` or `1e-320` made overflow `snapped()` into a traceback) so that the loader refuses an absurd rate with its path too. |
| **The choice of deinterlacing: one table, a combo that follows the group's rule, the picture that follows the choice** (`core/video_choices.py`, `gui/title_panel.py`, `core/frames.py`, `gui/frame_preview.py`, `bdstyler_android/editor.py`) | The four choices (`Deinterlace.AUTO`, `OFF`, `ON` and the experimental `FIELDS`) and their words are one table, `DEINTERLACE_OPTIONS`, as for the disc and the quality of the video (`core/disc_choices.py`): the combo of the panel and the list of the Android editor (`choices()["deinterlaces"]`, the name of each value) read it, so the two interfaces offer the same choices in the same order and in the same words (a test compares them in five languages), and the module imports neither Qt nor bdmvkit because the bundle of the phone imports it (a test starts a process to prove it). The label of the automatic choice is its own text ("Automatique (selon l'analyse)") and not the word that the burn dialog already translates: in Spanish and Italian that word is feminine and would not agree with the setting. Each choice has a hint (what it does, and for the automatic one what it does not recognise: a telecined film, a field order that the stream does not give, and what it deinterlaces for nothing: progressive pictures stored as fields (PsF), for which the second choice is the way out), shown as a tooltip on the entry of the open list and on the closed combo (a `ValueCombo` has no tooltip per entry, so the closed one is kept in step by hand, as the compile dialog does). **The group wraps all its rows** (`QFormLayout.RowWrapPolicy.WrapAllRows`, the label above each combo): a row of label and combo beside each other made the playback group wider, measured in the five languages (from 18 to 73 pixels depending on the language and the font: +69 in French, +60 in German, +69 in Italian with the default rule); with the labels above, the group needs no more than its widest combo (the minimum width of the content of the panel, with DejaVu Sans: French 334 to 297 pixels, English 370 to 301, German 385 to 325, Spanish 330 to 282, Italian 344 to 289), and `WrapLongRows` was rejected for what it did to the layout (in French a wrapped combo was right-aligned beside rows that were not). The form of the detection of the chapter editor wraps its rows the same way: its lists had room for their texts in a panel of 310 pixels only because the playback group, wider than the panel, widened the editor (once the group was narrowed, "Fotogramas negros" in Spanish was 116 pixels of text for a field of 111 in DejaVu Sans), and the test of that form (`tests/gui/test_chapter_preview.py`) measures it in the five languages. No name of a choice may be wider than the widest name of the video list (a test measures it with `QFontMetrics` in every language), so that neither the width of the list nor the one of its popup is this list's doing; a choice added later has to respect it too. **The picture of the chapter editor shows the video as the encoding will make it**: `core/frames.py` asks `deinterlace_for(title)`, the one decision that the encode, the preview and the media report share, so a title forced to `ON` is shown deinterlaced and one left to `OFF` is shown with its comb; `FramePreview` keeps the choice with the title and the path in the identity of its source (a change of choice asks for a picture again, a change that shows the same picture does not, and the shared cache of pictures is keyed by the choice), and the panel tells the chapter editor (`refresh_video_handling`) when the choice is changed, since it does not refresh itself for its own changes. The fourth choice is called "1080i natif (expérimental)" (it was "Garder les trames (expérimental)" before it also built fields from a progressive source) and its hint says both routes, where the rate of the disc is chosen (the "Cadence" row of the compile window, not the project file) and that it is experimental; the hint is not allowed to name the advanced guide any more (a test pins that the window is named instead), and the sentence that the plan adds to the plain 2:1 conversion names the choice as the table shows it (a test checks the four languages). |
| **The frame rate of the disc: one table, one suggestion rule, one override** (`core/disc_choices.py: DISC_RATES, FRAME_RATE`, `core/media_import.py: disc_frame_rate, suggest_disc_frame_rate`, `cli.py: --frame-rate`, `bdstyler_android/editor.py`, `films_disc.py`) | The three frame rates of a disc (23.976, 25, 29.97) and their words are one table in the module that Qt does not touch (a test starts a process to prove it, as for the others), read by the Android editor (`choices()["frame_rates"]`), by the command line and by the compile dialog; before, the Android bundle had a table of its own. **That table is pinned to the writer and to the library**: `DISC_RATES` equals `bdmvkit_writer._SUPPORTED_RATES` and the 1080 formats of `bdmvkit` 0.8.0 (`tests/core/test_media_import_rates.py`), and `BdmvkitWriter.unsupported` is shown to refuse 24, 30, 50 and 59.94 and to accept the three, so a rate added to the writer or to the library breaks a test instead of leaving an interface offering what the writer refuses. **The Android 24 was a mismatch, not a rate**: its table held 24 (and the editor offered it), which the writer refuses ("cadence de 24 i/s non prise en charge"); a video filmed at 24 fps made the quick disc choose it (measured on the old code: 24 → 24). It is gone from the table, a video at 24 gets 23.976, and a project that already holds 24 is shown and can be changed (the list of the editor shows the raw key when the value is not in it) and the editor refuses to set a rate that the table does not hold (`EditError`, nothing changed, no undo step). **One suggestion rule**, which the compile dialog uses too (`suggest_disc_frame_rate`): each video counts for the length it has, at the closest rate of the table, and the rate with the most length wins (the first video's on a tie; a video of no length counts for one millisecond; 23.976 when no video says its rate). A video above 40 fps counts at half its rate **for as long as it takes**: the old rule halved once (`if rate > 40`), so a 100 fps video was halved to 50 and sent to 29.97 (measured on the old code: 100 → 29.97, 200 → 29.97; now 25 and 25; 119.88 and 240 are 29.97 in both). **The command line can choose the rate for one command**: `validate` and `compile` take `--frame-rate`, read by `FrameRate.parse` (which snaps only within 0.01 fps: `30` stays 30 and the writer refuses it, as it refuses a project that holds it, so the user is told and nothing is written, instead of a silent 29.97), set on the project **in memory only** (the file is never written: its bytes and its time are tested unchanged) and shown by the checks as any other rate; an unreadable value is a `_Unusable` (one line on the error output, status 2, before anything starts). **A bug found on the way**: `FrameRate.parse("1e400")` raised `OverflowError`, not `ValueError`, which a caller that catches the second (the command line, the Android editor) did not handle: it is `ValueError` now (`tests/models/test_basics.py`). A template keeps no rate (`core/user_templates.py` keeps the resolution of the menus and the look of the subtitles only): pinned by a test, since the rate depends on the videos a project gets. **The compile dialog has the list and the suggestion** (`gui/compile_dialog.py`, `gui/disc_combos.py: RateChoice`, `MainWindow._set_disc_field`): a **Frame rate** row in the **Encoding** group, built from the same table as the other combos (`option_combo`, moved out of the dialog, 908 lines already, with the new row in a module of its own), `currentIndexChanged` → `_choose("frame_rate", rate)` → the main window's `SetFieldCommand.for_project` (one undo step titled like the setting, "Cadence du disque") → the checks made again, so that the warnings about the converted videos follow the rate. There is **no refresh after an undo**: the dialog is window-modal and the gauge is locked while it is open, so the project cannot change behind it; an undo is made once the dialog is closed, and the next dialog reads the project when it is built (tested: close, undo, reopen). **The suggestion** (a sentence and a button under the list) is shown only when `suggest_disc_frame_rate` says a rate and it is not the one chosen, and is computed again after each choice, so it goes away when taken and comes back when the user picks another rate; it never changes the rate by itself. **A rate that a disc cannot have** in a project (24, written by hand or by the Android editor of 1.1.1) cannot go through `option_combo` (`setting.option(current)` raises `KeyError`): `RateChoice` puts it first in the list as "24 fps (not supported)", disabled (shown, never offered again), so that the combo is never blank, the writer's refusal is the one that blocks the compile and is read next to what it names, and choosing one of the three clears it. Widgets are enabled in `Phase.SETUP` only (`_refresh`). The **Information** page of the File view has a **Frame rate** row (`gui/shell/file_view.py`, `core/disc_choices.frame_rate_name`, which also says a rate that is not in the table, with the same unit). The dialog's minimum width held in the five languages with the longest texts (an unsupported rate and a suggestion): measured, its content asked for 507 to 568 pixels (DejaVu Sans) against the 720 that it kept, and a test pinned that it never exceeded them (since release 1.5 the dialog has two columns, to make room for the look of the subtitles and its preview without making the dialog higher, and keeps `MIN_WIDTH`, 1000: its content asks for 875 to 942 pixels in DejaVu Sans, and the same tests pin it). No change to the project file: `Project.SCHEMA_VERSION` stayed 5 in release 1.3. |
| **A 720 disc (experimental) is planned and judged: the plan carries the format, and what the format cannot do is refused with its reason** (`bdmv/disc_format.py`, `bdmv/plan.py: DiscPlan.video_format, copy_refusals, subtitle_source_for`, `bdmv/field_coding.py`, `core/pipeline.py: subtitle_style`, `diagnostics/video_format.py`, `bdmv/bdmvkit_writer.py: unsupported`) | The 1280 × 720 format (`VideoFormat.HD_720`, a field of the disc settings) reaches the plan as `DiscPlan.video_format` (a default of 1080, so that a plan saved before it loads as it was); everything that was written for a 1920 × 1080 disc takes it as an argument that defaults to 1080, so that the 1080 plans, texts and checks stay as they were (a matrix of 7776 projects compared before and after, plan, report, refusals and notes, identical). On a 720 disc: **no native 1080i** (it is 1080i at 25 or 29.97, so `field_coding_problems` gives the one reason, the format, whatever the video, and no sentence offers or announces fields), **a copy only of a 1280×720 progressive video at the rate of the disc** (1.3.0: `check_copy` takes the format of the disc and judges the video against the rows of the table of `bdmv/copy_rules.py`, which has one for 23.976, 50 and 59.94; a 1080 video onto a 720 disc, a 720 video onto a 1080 disc and a rate other than the disc's are refused with the reason, because a disc declares one format and no title is mixed in; before 1.3.0 `copy_refusals` refused every copy onto a 720 disc with the reason of the format), a **PGS made for another picture size is not burned** and the sentence names both sizes, and a text subtitle is drawn for 1280 × 720 with letters at two thirds of the size they have on 1080 (the same share of the picture) and margins likewise. An interlaced source is deinterlaced picture by picture (bwdif, `mode=send_frame`): it keeps the rate of its own pictures, each shown twice at 50 or 59.94, and the warning that comes with every 720 disc says that it does not become 50p. The judges look for the codes of the format where a disc writes it (the application info of `index.bdmv`, the clips, the PlayLists and the frame rate code of each menu: `diagnostics/video_format.py`, a table of its own, equal to the one of `bdmvkit` by a test) only when the plan says 720, so that the checks of a 1080 disc are the ones they were. The writer judges a 720 plan by its own rules (`BdmvkitWriter.unsupported` gives the 720 rates, 23.976, 50 and 59.94, and the 1280 × 720 size of each menu; it refuses nothing else on account of the format), so that a plan with no menu at all is never written as a 1080 disc that nobody asked for. **Of all that, only the 720p disc at 50 images a second was played, in part, on one player** (a Panasonic DP-UB150, 2026-12-11: it started and the movie played with its subtitles; the checklist L was not run); 720p at 23.976 and 59.94 were not tried on a player. The writing itself is the next row. |
| **A 720 disc is written from `bdmv/disc_720.py`, driving the lower layer of `bdmvkit`; a 1080 disc is still written by `Disc.write`** (`bdmv/disc_720.py`, `bdmv/bdmvkit_writer.py: _clip_command, _build_disc, write`, `cli.py: --video-format`) | **What `bdmvkit` 0.8.0 does and does not do** (read in the installed package, then measured): the `Disc` facade and the `encode` helpers (`add_title` and `add_menu` accept the rates of `formats.FORMATS` only, `fit_filter` and `video_args` are 1920 × 1080, `encode_menu` and `ig_stream` default to 1920 × 1080) are **1080 only**; the **lower layer already writes 720**: `formats.FORMATS_720` and `FRAMES['720']`, `Program.video` (`"1080"` / `"720"`), `nav.write_program`, `igs.ig_stream(…, size=…)` carry the format 5 and the rate codes 1, 6 and 7 into the index, the clip information files, the PlayLists and the IG stream. "A 720p disc needs a change in `bdmvkit`" (what this document said) was therefore not true: the change is on BDStyler's side. **The design is a hybrid.** The writer fills the facade through its **public** API at a placeholder rate (`FACADE_RATE`, 23.976, the rate the facade accepts), asks it for its program (`disc.program(play_all=False)`, checked, then `probe=True`, as `Disc.write` does), makes that program a 720 one (`retarget`: the format, and the real rate of every movie and menu), builds `Navigation` and writes it with `nav.write_program(…, move=True)`, **inside the same `kept_selection()` and `remembered_streams()` block as a 1080 disc** (those hooks patch the `Navigation` class: one made outside them loses the audio and subtitle choices of the menus), then the arrival times are corrected as for any disc (`_fix_ats`). Each menu is encoded by **BDStyler's own command** (`menu_command`, run through the cancel-aware `run_ffmpeg`, at the 1280 × 720 frame and the real rate) and its IG stream made with `ig_stream(size=FRAMES['720'])`; each clip by `_clip_command(video_format=…)`, whose fit filter (`disc_720.fit_filter`, the one of `bdmvkit` at the 720 frame) and x264 arguments (`disc_720.video_args`: the key interval is the rate rounded, not 24; no `fake-interlaced` marker, a 720 disc being progressive at every rate; High@4.1) replace the 1080 ones **only when the plan says 720**. The 1080 branch is the code it was: a matrix of 22 cases (draft and normal presets, copy, fit, chapters, menus, music, subtitles, 23.976, 25 and 29.97) gives the same ffmpeg commands, the same `bdmvkit` calls and the same files byte for byte before and after the change. **One module knows it** (`disc_720.py`, under 500 lines, no private name of `bdmvkit` imported; the writer is the only module that imports it, and `write_disc` calls exactly `disc.write(str(out_dir), move=True, play_all=False, fast=draft)` for a 1080 plan), and **the library is guarded**: `missing()` lists every name it needs from the pinned version, the writer says so and writes nothing if one is gone, and the tests of the pinned library fail loudly at an upgrade (the reason for pinning with hashes). **Refused, with their reason, on a 720 disc**: the video background of a menu (its code is the 1080 facade's, as is that of the pop-up menu of `bdmvkit`; since 2.2.0 BDStyler writes its own, on both discs), native 1080i, a menu that is not 1280 × 720, a rate of 1080 (25, 29.97). The command line reaches it with `--video-format {1080,720,1080p,720p}` on `validate`, `compile` and `inspect --project`, applied **in memory before `--frame-rate`**, so that the rate follows the format (25 becomes 50) unless one is given; the file is never written. **Measured** on a real disc (ffmpeg 6.1, x264, draft preset): the clips are 1280 × 720, `r_frame_rate` 50/1, level 4.1, progressive; the index declares the format 5 and the rate 6 (7 at 59.94), each CLPI and PlayList starts with `0x56` (`0x57`), the IG plane is 1280 × 720 with the frame rate code 6, the subtitles open at 1280 × 720, and `inspect` finds nothing to say. A 1080 control written the same way still declares its own format. **Not done: the checklist L on a player** (the disc at 720p50 was played in part on one player, 2026-12-11; nothing at 23.976 or 59.94 has been tried on one), a video background. |
| **The video format is chosen in the windows: one operation, one undo step, and the menus follow** (`core/disc_choices.py: VIDEO_FORMAT`, `gui/operations.py: set_video_format, convert_menu, describe_format_change`, `gui/disc_combos.py: FormatChoice, RateChoice`, `gui/compile_dialog.py`, `gui/properties_panel.py`, `gui/qt_utils.py: WrappedLabel`, `bdstyler_android/editor.py`, `films_disc.py`) | **One setting, one operation.** `VIDEO_FORMAT` joins `DISC_SETTINGS` (before `FRAME_RATE`), so the table of the choices, the undo texts and the languages tests walk it as the others. The dialog's combo goes to `MainWindow._set_disc_field`, which sends `video_format` to `ops.set_video_format` instead of a plain field command: **one `doc.macro` (titled like the setting, “Format vidéo”, not a sentence of its own)** holds the format, the frame rate (to the rate of the same cadence, only if it changes) and the changes of every menu (`core/menu_scaling.scaling_changes`, one `SetFieldCommand` each, in the order that keeps every element in the plane), so one **Ctrl+Z** gives back the format, the rate and the menus together; a choice that changes nothing pushes nothing (`None`). The status bar says what was done (`describe_format_change`: “Disque en 1280 × 720, 2 menus convertis, cadence 50 i/s.”). **The same operation converts one menu** (`ops.convert_menu`, one macro, “Convertir au format du disque”): the properties of a menu show its size read-only (the old combo let a menu take a size that the disc does not have and the checks then refused the compile), and, when it does not fit, the red sentence of the check and the button; `convert_to_the_disc` raises `_pushing` as every edit of the panel does, then reads the model back. **The dialog:** a **Video format** row above the rate row (`FormatChoice`: the combo, and a note shown for 720 only, “Expérimental, essayé en partie sur une seule platine, à 50 i/s : films et menus en 1280 × 720 progressif…”); `_format_chosen` sets the format, then asks `FormatChoice.show_format` and `RateChoice.show_format` to follow what the project now holds (the list of rates, the suggestion for the new format, a rate the format does not have shown as “not supported”); the dialog has no refresh after an undo (it is window-modal), the next one reads the project, and `_set_directly` (no window) uses the model's `apply_video_format`, the same arithmetic. **A bug found on the way:** the note was never shown after the user chose 720 (only when the dialog was opened on a 720 project): `_format_chosen` did not refresh the `FormatChoice`. **`WrappedLabel`**: the note is a long sentence that has to wrap and never be cut; Qt's `QLabel.heightForWidth` is clamped by the label's own minimum height and a top-level dialog does not add height-for-width to its minimum size, so the first version showed one line in the dialog at its minimum width in every language (found by looking at the render, not by a test of the text). `WrappedLabel` remembers the height it needs at its current width and gives it as its `minimumSizeHint`, and the layout makes room; the older wrapped labels of the dialog share the risk and were left alone. **The Android editor (Python only)**: `op_set_disc` takes `video_format` (`apply_video_format`: the same macro as the desktop, tested equal to it), refuses a rate that the format does not have (`unsupported frame rate: …`), and `op_set_menu` converts a menu to the size of the disc and refuses any other (“menu resolution follows the disc format”); `choices()` adds `video_formats`, `frame_rates_1080` and `frame_rates_720` and keeps `frame_rates` as the 1080 list. **`video_format` is deliberately not in `editor._DISC_FIELDS`**: `tests/test_android_editor_kotlin.py` pins that list to the fields of the Kotlin Disc tab, which has no video-format row yet (the next step adds it and moves the field in); until then the engine handles it apart. `films_disc.py` passes the format of the disc to `disc_frame_rate`. No change to the project file: `Project.SCHEMA_VERSION` stayed 5 in release 1.3. 720 is worded **experimental** everywhere it is offered, with what was tried in part on one player (50 fps) or not tried (23.976, 59.94). |
| **The sound of a track: one choice per track with today's behaviour as its default, and every rule of what can be kept in one leaf module** (`models/enums.py: AudioMode`, `models/title.py: TrackSelection.audio_mode`, `bdmv/audio_chain.py`, `bdmv/plan.py: audio_decision`, `bdmv/audio_notes.py`, `core/audio_choices.py`, `core/tracks.py: with_audio_mode`, `gui/audio_mode_box.py`, `gui/operations.py: set_audio_track_mode`) | The choice is **per track**, because one disc holds the lossless 5.1 that a user wants to keep and the commentary that he does not, and it has **two values**: `auto` is what BDStyler has always done (a compliant AC-3 copied, any other sound converted to AC-3), so no project and no disc changes; `keep` is "the original sound, when the Blu-ray format allows it", the sub-choice (copy or LPCM) following from the codec of the source. What `keep` cannot honour is **converted, never refused**, and the plan says why (`title.audio_not_kept`; the sentence is also the tooltip of the track and a line of the import report); the "On disc" cell of the title panel, which is 310 px wide at its narrowest, says what a kept sound is **in a few words** (`audio_chain.describe`: *DTS-HD MA*, *LPCM 5.1*) and has the rest in its tooltip (`sound_name`: the arrangement, the depth, the rate), and `gui/track_table.py` never lets a long text of that column squeeze "Track" or make the table scroll sideways; the wish stays in the project, so an analysis that is made again can make it come true. **No "keep everything" choice for the whole disc**: telling it from "convert" on a track that has its own choice would need a third value, "inherit". **LPCM** is written by ffmpeg's `pcm_bluray` with the channels, the rate (48, 96 or 192 kHz) and the depth (16 or 24 bits) of the source, **with no `-ac`** and never through `bdmvkit.encode.audio_args("lpcm")`, which is 16-bit stereo at 48 kHz: `-ac N` loses a channel of quad, 6.0 and 6.1 and remixes 2.1, so ffmpeg is left to choose the layout and only the arrangements that it writes exactly are kept, checked against a reader of the packets that shares nothing with ffmpeg's decoder (`tests/integration/test_audio_keep.py`). **7.1 at 24 bits is refused**, because the `pcm_bluray` of ffmpeg 6.1.1 writes the low 16 bits of each sample there under a header that says 24: the refusal is **unconditional**, with no test of the version of ffmpeg (a fixed ffmpeg would only make it needlessly strict, and the integration test turns into a skip with a message the day one writes it right). **Mono is refused**, because `bdmvkit` declares every track of one or two channels as stereo; other rates (44.1 kHz) are refused rather than resampled, which would be a second conversion; a depth that the file does not give asks to analyze again. A **DTS** is copied and **declared by its profile** (DTS and DTS-ES `dts`, High Resolution `dtshd`, Master Audio `dtshd_ma`; Express, 96/24 and an unknown profile are converted), because ffmpeg's transport stream marks a DTS by its channels alone and `bdmvkit` re-types the clip to the declared type when it writes the disc, refusing a track of another kind: the writer therefore reads the file again **before it encodes anything** and refuses a track that is no longer what the plan says (`bdmv/bdmvkit_writer.py: _check_sound`), instead of failing after hours. TrueHD as such and E-AC-3 are never copied. All of it is **experimental and not tried on a player**: DTS-HD cannot be made by ffmpeg, so its path is tested at the level of the plan and of the declaration, and whether a player takes ffmpeg's framing of a DTS-HD stream copied from a Matroska file is unproven. |
| **A kept sound is counted for what it takes of the disc, and judged where the disc says what it holds** (`bdmv/audio_chain.py: audio_bps`, `bdmv/bdmvkit_writer.py: _max_video_bps`, `diagnostics/audio_types.py`, `tools/qualification_audio.py`) | A kept sound takes far more than 640 kb/s, and the same rate feeds the size gauge, **Fitted to the disc** and the limit of the transport stream, so it is counted in one place: an LPCM track by its slots × rate × depth (5.1 at 48 kHz and 24 bits is 6.9 Mb/s; a track of 3, 5 or 7 channels has an empty slot), a DTS by the bound of its kind (1.536, 6 and at most 24.5 Mb/s, the last, a variable rate, 1.5 times the average of the file: an **upper bound**, which can make the gauge say "does not fit" for a disc that fits), an AC-3 by the rate it is encoded at. The picture of a title that keeps a sound that is not AC-3 gets at most what the sound and the subtitles leave of 48 Mb/s / 1.08, and a title that would get less than 4 Mb/s is refused, naming it; a disc with AC-3 sound only keeps the 40 Mb/s that it always had (`tests/bdmv/test_writer_audio.py` pins the command text of a default disc). The disc is **judged apart from the writer** (`diagnostics/audio_types.py`, which shares nothing with it): for a movie that keeps a DTS or an LPCM track only, the coding type of each sound track in the PMT of its clip, in its clip information and in its PlayList is compared with the plan and with the other two, so that the report of a default disc is the one it was. The qualification disc made with `--keep-audio` carries a DTS 5.1 and an LPCM 5.1 track whose six tones are heard channel by channel by software, for the maintainer to play (checklist M of `docs/QUALIFICATION.md`, not tried on a player yet). |
| **Loudness: two passes, constant gain** (#11, since 1.3.0: `bdmv/loudness.py`, `encoders/loudness.py`, `bdmv/writer_loudness.py`, `DiscSettings.normalize_loudness`, `tools/qualification_loudness.py`) | **Deviation from the issue.** The issue asks for "two-pass `loudnorm`" at -23 LUFS; BDStyler does two passes, but **the first is `ebur128` (`ebur128=peak=true:framelog=quiet`, the integrated loudness and the true peak) and the second a constant `volume=<g>dB`** (`bdmv/bdmvkit_writer.py: _clip_command`, before `apad`), not `loudnorm`; the range (LRA, 11 LU in R128) is **measured and never enforced** (the program does not show it). Measured on this machine (ffmpeg 6.1.1) before the choice: `loudnorm` in its second pass stays linear only if the first pass gave a range no wider than the target one, a peak and a threshold that are not the extremes, and an offset that keeps the peak under the limit; otherwise it falls back to its dynamic mode **and writes 192 kHz**, and a film-like source (LRA 21.6) landed at -25.1 LUFS, **2 LU off**, where the same source with the range left wide landed at -22.9; its own first pass reads 0.05 to 0.35 LU below the `ebur128` meter that judges the result; and it is slower (67.6 s per hour of stereo, 87.9 s per 10 minutes of 5.1, against 25.4 s and 12.7 s). A constant gain changes the level and nothing else: a measure from `ebur128` and a `volume` put the written clips at -22.8 to -22.9 LUFS (0.2 LU of the AC-3 encoder), the peaks far under the limit, with no delay, no length change and no resampling. What it cannot do, it says: a quiet sound with sharp peaks is not raised past -2 dBTP and a gain is never above 30 dB, and the notice of the compilation names the level it reached (an unmeasurable sound - silent, shorter than 400 ms, unreadable - is encoded with no gain, at its own level, and announced, never a failed disc; a compliant AC-3 that the setting encodes again stays encoded again then, the plan having decided before the measure); a true-peak limiter and a night mode (compression) are **not done**. **The targets are in one module** (`bdmv/loudness.py`: -23 LUFS, -2 dBTP, 11 LU reported, 30 dB, 0.5 LU before a notice), read by the plan, the writer, the texts and the qualification; the measure is taken once per sound as it will be written (the same stream with the same channels is measured once for all the titles that carry it, the measured seconds are those of the clip), in the writer before anything is encoded (`bdmv/writer_loudness.py`, a share of the progress bar that its cost gives it, the cancellation honoured, a missing `ebur128` filter refused before any work). **Off, the disc is the one that was**: the plan carries the setting (`DiscPlan.normalize_loudness`, default `false`), no command, no progress fraction and no file changes while it is off (checked byte for byte against the preceding version on the discs of the tests). **On, a compliant AC-3 that was copied is encoded again** to take its gain, a small loss and perhaps another rate (a 384 kb/s copy becomes 192 kb/s at `auto`): the plan says so for each track (`title.audio_reencoded_loudness`) and says for a DTS, an LPCM or a kept sound that it is left as it is (`title.audio_not_normalized`); the music of a menu is written as a FLAC with the gain even for one play. **Judged where the disc says what it holds, not by the writer**: the qualification disc made with `--loudness` has sounds at -35, -30, -20 and -12 LUFS in the sources, and the tool reads every sound of every written clip back with its own `ebur128` call, its own regular expression and its own literal -23, within 1 LU and under -1 dBFS (`tests/core/test_qualification_loudness.py` pins the literal to `bdmv/loudness.py`, and the same disc with the switch off fails the same checks, `tests/integration/test_qualification_loudness.py`). The level is that of the samples at the BS.1770 weighting; the dialnorm of the AC-3 header stays at -31 dB, as in every disc BDStyler has written, and a player's downmix, dynamic range control or amplifier may differ: **nothing has been tried on a player** (checklist N of `docs/QUALIFICATION.md`). |
| **Schema 7 for the effects, with a migration that keeps every picture** (`_MIGRATIONS[6]`, `core/project_io.py`) | The fields of the effects are optional, like guides and groups: without a bump, an earlier version would open a file that has them and save it again without them. And `rotation` changes its meaning. Up to schema 6 a shape turned by 90 or 270 degrees was made in the turned box and laid in its `rect`, which it filled, and a rectangle or an ellipse ignored its rotation; a shape now turns about the centre of its `rect`, so that a quarter turn fills that `rect` turned. The migration (`_MIGRATIONS[6]`, `_quarter_turns`, which calls `turned_as_in_schema_7`) gives each shape turned by a quarter the `rect` whose turned box is the one it had (the sides exchanged, the corner moved by the whole-pixel offsets of `shapes.quarter_box`), and a rectangle or an ellipse a rotation of 0: the same pixels, which `tests/raster/test_menu_effects.py` holds against the very drawing instructions of 1.2 and 1.3, by both renderers, for a file of either (schema 4 goes through `_MIGRATIONS[4]` and `_MIGRATIONS[5]`, both the identity, then `_MIGRATIONS[6]`). **Why 7 and not 6**: 2.0.0b3 wrote the effects as schema 6, before release 1.5 took that number for the look of the subtitles. A shape of a schema 6 file that carries `gradient` or `shadow` was written by that beta, which turned its shapes about their centre already: the migration leaves it as it is, and what such a file lacks (the look of the subtitles) is read with its defaults (`TestFilesOfTheBeta` in `tests/core/test_schema_effects.py`). Releases 1.5 and 1.6 know schema 6 and none of the effects: they open a file of that beta without them and write it back without them, so such a file is to be opened by 2.0.0rc1 or later, which saves it as schema 7; and every release before 2.0.0rc1 refuses a file of schema 7, as it would drop the effects when it saved it again. The clipboard has the same history: its format is at version 2, what the earlier versions copied (version 1) is read through the same conversion (`turned_as_in_schema_7`), and those versions ignore what this version copies rather than paste shapes turned another way. |
| **Schema 8 for the pop-up menus, with nothing to migrate** (`_MIGRATIONS[7]`, `core/project_io.py`) | `Title.popup` is an optional field whose default, `None`, is what every title had, so that a file of 2.0 or 2.1 loads as it is: the migration is the identity. The bump is for the other direction, as for schemas 4 to 6: they would open a file that has a pop-up menu, ignore it and save it again without it. Every release before 2.2.0 refuses the file instead, with the "more recent version" message, whether the project has such a menu or not, the version being that of the release. It is **the one bump of release 2.2**. A template of the user is written at the current schema too and keeps no pop-up menu: its buttons are the tracks and the chapters of a video that the template does not have (`tests/core/test_project_schema_8.py`). |
| **The pop-up menu is a `Menu` kept in its title, not one of the menus of the disc** (`models/title.py: Title.popup`, `models/project.py: find_menu, popup_owner, every_menu`) | It has the elements, the buttons, the actions and the checks of a menu, hence the same editor, the same undo commands and the same painting: nothing is written twice. But it is no page of the disc: nothing jumps to it, it cannot be the main menu, and it goes when its title does. In `Project.menus` with a mark, it would have been offered wherever a menu is chosen (an action, the end of a title, the start of the disc), and every reader of that list would have had to leave it out. So `Project.get_menu` knows the menus of the disc only, as before; `find_menu` knows both kinds, for what edits one; `every_menu` gives them all to what looks at every picture, color or size of a project. |
| **The effects worked out once, on plain bytes, for both renderers** (`core/effects.py`; drawn by `gui/painting.py` and `raster/menus.py`) | The menus are drawn twice, by Qt on the computer and in pure Python on Android, and the phone must show what the computer burns. A blur, a widened outline and a gradient are where two painters differ most: nothing in pure Python gives the pixels of Qt's own blur, stroker or gradient. So each renderer draws by its own means only the silhouette of the element — its letters, the outer outline of its shape — as a mask of one byte a pixel, and one module without Qt makes the rest of it: the mask spread (the outline of a text), blurred by three box means whose radii add up to the blur, tinted, and laid under the element as layers, the shadow first; a gradient as bands of one color each, a level apart or, in a shape too short for that, a pixel wide, which each renderer fills as it fills any color. The two then differ only where they already did, on the smooth edge of a silhouette, and `tests/raster/test_menu_effects.py` holds them together. The arithmetic takes a row of pixels as one large integer, or through `bytes.translate`, never pixel by pixel: it must run on a phone, in Python. `effects.drawn_box` tells the box of all that an element draws, for the phone to size its pictures, and `effects.reach` how far that goes beyond the box of the element, for the editor to repaint. An element far larger than any menu gets no layer rather than hours of arithmetic. |
| **An element without effect is drawn by the code of before** (`gui/painting.py`, `raster/menus.py`) | A shape that is upright or turned by quarter turns, without a gradient, goes through the very calls of 1.3 in both renderers (the polygons of `shapes.drawing`; for a rectangle or an ellipse, the pen); so do a text without outline and an image at 100 %. A shadow and an outline are layers added under the element, never another way of drawing it. So no existing menu changes by a byte, in the pictures of Qt as in those of Android, whatever the fields of the effects that are off say, which a test holds on the files of 1.2 and 1.3. The price is two paths for a shape: the plain one, and `shapes.figure` for another angle or a gradient; `tests/models/test_shapes.py` holds them to the same points where they meet. |
| **A quarter turn keeps its own arithmetic** (`shapes.quarter_box`) | Turned by 90 degrees through sines and cosines about a centre that may lie on half a pixel, a shape would land between pixels: its straight edges would spread over two, and every arrow of every template would be redrawn a little softer. A quarter turn is made as an upright shape is, in the box turned with it, on whole pixels (when the sides differ by an odd number, the centre moves by half a pixel rather than every edge): what 1.2 and 1.3 drew, once the migration has exchanged the sides of the box. |
| **An element is placed by its `extent`, not by what it draws** (`ElementBase.extent`, `kept_inside`; read by `core/snapping.py`, `gui/operations.py`, `gui/menu_editor/` and the editor of the Android application) | Keeping an element inside the menu, snapping, alignment, distribution, the selection frame and the check of the frame all need one box per element. Up to 1.3 a shape turned by a quarter filled its `rect`, which was that box; it now fills its `rect` turned, and that is its `extent`: for those shapes the editor behaves as it did, and a project brought up to date passes the checks that it passed. At any other angle no such box exists on whole pixels: the bounding box of a shape turned by 45 degrees changes with every degree, would push the shape about when it is turned near an edge, and would forbid a star tilted in a corner of the screen. There the `extent` is the `rect` itself, and the shape may go beyond it and beyond the menu, where it is cut. Shadows and outlines never count, for the same reason: a shadow must be free to fall off the edge. The check of the frame (`ElementBase.in_frame`) wants the `rect` of a text, an image or a button inside the menu, and lets a shape go beyond it: a shape is only painted into the background picture, where both renderers cut what is beyond the menu. A shape is refused only when it is wholly outside, when neither its `rect` nor the box that it fills at a quarter turn has a part in the menu. Its angle is not read, so that turning a shape never makes a project that can no longer be burned; and whatever `kept_inside` gives a shape has a part in the menu, so that no move does either. Only the two boxes are read, never what the shape draws: a shape that passes may show nothing on the disc (`Rect(900, 1000, 20, 400)` at 90 degrees is drawn wholly below the menu), and one with a corner in the menu may be refused (`Rect(1930, 500, 100, 100)` at 45 degrees reaches 10.7 pixels into it). The resize handles keep to the rule (`gui/menu_editor/items.py`): the box of a shape that stands partly beyond the menu is resized within the menu joined to that box as it stood when the handle was pressed, so that it goes no further out on any side, and a step after which the check would refuse the shape is not taken. A handle never makes the box that it resizes wider than the larger of the width of the menu and the width of that box at the press, nor taller than the larger of the height of the menu and its height at the press: an edge stops there. Without that, numbers typed and handles in turn would make a shape grow without end: its shadow would be dropped (`_MOST_PIXELS` in `core/effects.py`), and the phone, which draws each element whole, would need an ever larger picture for it. |
| **Flat groups: a `group_id` on each element, no tree** (`models/elements.py`, `core/groups.py`, `gui/group_ops.py`, `gui/menu_editor/scene.py`) | A group is the elements of a menu that share a `group_id`; there are no nested groups and no container element, so the stacking order stays the single list that the disc, the Android editor and every older reader already understand, and a group is a rule about that list: its members are next to each other (`gathered` brings them together when they are grouped, `reordered` moves them as one unit, placed where the topmost member is). A `group_id` that only one element has (the others were deleted) is no group and is cleared by "Ungroup". **The selection of a group is settled by the scene after Qt has changed it** (`MenuScene._on_selection_changed`, with `core.groups.selection_with_groups` for the rule, applied once with the signals of the scene blocked): there is no hook on the mouse press, because Qt toggles a Ctrl+click at the *release* and narrows a click on a selected item at the release too, and a plain click is two emissions of `selectionChanged` at most, both showing the whole group, never half of it. Members that joined the selection bring their group; members that left take their group with them only for a Ctrl+click; a double-click on one member (`narrow_to`) leaves a selection narrowed to it until the selection changes. A hidden item cannot be selected (a hidden item deselects itself), so a hidden member **follows** (`with_followers`) when every visible, unlocked member of its group moves by the same shift (a drag, the arrow keys): moving one member, or resizing, never drags it along. A locked member stays where it is while the others move, and so does a hidden member that the shift would take beyond the limits of the coordinates (only a hand-edited file puts one so close to them). **Known limit:** Qt moves what the item under the mouse can move, so grabbing the locked member of a group moves nothing (documented in the user guide, pinned by a test); a drag moves the whole selection as one box (`DragSession`, see the snapping row below), so the spacing of a group is kept whatever the grid. The Android editor keeps `group_id` and the guides, shows neither, and uses the same `_copies` rule for fresh group ids; its stacking command moves one element, which can cut the run of a group, and the desktop `reordered` gathers it again at the next change. |
| **The layers list: a section of the side panel, and the document as its only door** (`gui/layers_panel.py`, `gui/layer_rows.py`, `gui/layer_ops.py`, `gui/layer_delegate.py`) | **Placement.** It is the third section of the splitter of the side panel (`gui/shell/sidebar.py`), under the menus and the titles (stretch 2 · 3 · 4), with a filter on the kind and name of its rows and a "Background" row that opens the background of the menu; the "View" button shows or hides it, and the choice is kept under `editor/layers_pane`. A window of its own, or a tab of the inspector, would take the editor's room or hide the list when the properties are needed. **The window owns `setEnabled`**: the panel is disabled in the simulation and while the File view hides the menu, and the empty-state text depends only on whether a menu is open. **Reading and writing.** The rows are computed by a pure function from the `Menu` (`layer_rows.layer_rows`, with `drop_order` for where a drop lands; no Qt, tested without a widget), the panel only shows them and keeps what the user sees (expansion, scroll, current row) across a rebuild. Every change goes through the document (`layer_ops`: `SetFieldCommand` for the eye, the lock and the name, `ReorderElementsCommand` for a drop, a macro for several elements), never through the scene: **a hidden element cannot be selected on the canvas, so the panel must reach it by the document**, and a click on its eye is the way back. **Synchronisation.** The panel listens to the signals of the document and to the selection of the scene, and writes to the scene only the *visible* ids, with `whole_groups=False`; a `_syncing` guard keeps the two selections from calling each other. A click on a group row selects its visible members on the canvas; the panel keeps only the group row (the echo is ignored), and when the canvas selects every visible member of a group the group row is selected too. The scene announces only a change of its own selection, so a project change that leaves it as it is (Ungroup, Group of selected rows, a hidden row shown again, an Undo) could leave the rows apart from it: the end of every refresh, and a change of the eye of a row, put them back in line (`_align_with_scene`: the elements that the selected rows stand for are those the scene selects, and a group row is selected when all it shows is); a hidden row that stays hidden keeps the highlight the user gave it. **Refreshes are coalesced**: grouping twenty elements of a menu of 500 emitted twenty `elementChanged` and cost 0.5 s with a rebuild for each (9-24 ms for 500 rows); a single-shot 0-ms timer now makes one rebuild after the burst, `flush()` applies a waiting one before any read (a click, a drag move, a lookup, a selection coming from the scene), and a change of one element that does not change the structure updates its row in place. **Drag and drop** runs in `DragDrop` mode with the move refused or applied by `drop_order` (a drop only reorders: loose rows and whole groups go among themselves, the members of a group stay in it, a drop between the members of a group, or one that takes a member out of it, is refused with no indicator); the drop is applied from the event loop (`QTimer.singleShot(0)`) because the view still holds the drag state when `dropEvent` returns. **Limit**: the real `QDrag` loop cannot run in an offscreen test, so the drag is tested with the events the viewport receives (`QDragEnterEvent`, `QDragMoveEvent`, `QDragLeaveEvent`, `QDropEvent`), not with the drag that starts from a mouse press. **Colors.** The style sheet of the interface leaves the panel a palette that is not that of the window, so the side panel gives it the theme's colors through `set_colors` and the delegate paints the selection itself, with `initViewItemOption` giving the strip under the branch arrow the same Highlight. Its symbols are drawn in `layer_glyphs.py`. |
| **ffmpeg folder put at the head of the process's PATH** (`encoders/tools.py`) | `bdmvkit` looks for ffmpeg and ffprobe itself (`shutil.which`, and a fragile name substitution): passing a path to our own calls only would not be enough. The chosen folder is therefore put at the head of the PATH — our calls, the library's and the programs they launch use the same executable — then removed or replaced cleanly (`BDSTYLER_TOOLS_DIR` marker). |
| **Preferences in JSON, outside Qt** (`core/settings.py`) | Readable without the interface (command-line tools, experiments), portable installation through `BDSTYLER_CONFIG_DIR`; an unreadable file never blocks startup. Window geometry stays in `QSettings`, which belongs to Qt. |
| **`BdmvWriter` / `IsoBackend` / (future) `Muxer` interfaces** | The Blu-ray tools are young or archived (see BLURAY_MENUS): we must be able to change them without touching the application. *Confirmed by the spike* (option D). |
| **"Neutral plan" boundary (`DiscPlan`)** between the application and the disc libraries | The spike already practiced it (`plan.json` + PNG): the BDStyler half (models, Qt rasterization) does not know `bdmvkit`, the library half does not know Qt. The plan carries BD numbers, resolved actions and images — nothing else. |
| **`bdmvkit` / `udfkit` as optional extras, pinned with hashes** | Young libraries (one maintainer, `bdmvkit` API declared experimental): the core stays "Qt only" and replacing a backend only touches an adapter. Pure Python, without dependencies: direct import possible. |
| **Standalone application with PyInstaller, as a folder** (`tools/build_app.py`) | An application that starts without Python installed (`BDStyler.exe`, `BDStyler.app`, `BDStyler`). A folder rather than a single file: immediate startup (nothing to unpack) and the Qt libraries left as separate files, replaceable by the user. PyInstaller is a build tool only (`package` extra, pinned with hashes, never imported by BDStyler). `bdmvkit` and `udfkit` are loaded through `importlib` at compile time: PyInstaller does not see them on its own, hence `collect_submodules` and `copy_metadata` in the spec file (a test checks that the `DISC_MODULES` list covers every call). **ffmpeg is not bundled**: each release would then have to provide the exact source code of that GPL build with libx264, follow its security updates on every system, and H.264 is covered by patents in some countries; the user installs it and points to it in the Preferences. |
| **Packages made and installed by the CI** (`tools/package_app.py`, `ci.yml`) | A package can be complete and still not install, or install an application that does not start: the CI installs each one on its system (installer in silent mode then uninstalled, disk image mounted, Debian package installed then removed, and installed again in a clean Debian container) and judges the self-test of the installed application (`build_app.py --installed`, `--judge`). Inno Setup rather than MSI: one script, installation without administrator rights by default. Debian package compressed with xz (older Debian versions cannot read zstd), application in `/opt/bdstyler` behind the `bdstyler` and `bdstyler-cli` scripts. Each Linux build needs a C library at least as recent as its build machine's: x64 is built on Ubuntu 22.04 (glibc 2.35), Arm64 on Ubuntu 24.04 (Qt for Python asks for 2.39). No signature: no certificate yet; the README says how to open the applications anyway. |
| **Self-test built into the application** (`BDStyler --self-test report.json`, `gui/self_test.py`) | A build can succeed while a module loaded on demand, a Qt plugin (JPEG, WebP, TIFF images) or a translation is missing: only the application actually launched can tell. The self-test displays nothing, writes only its JSON report, and `build_app.py` judges it (standalone application, embedded versions, native Qt platform). If Windows refuses to launch the unsigned executable, the application is reported as "built, but not checked": Smart App Control is never bypassed. |
| **Command line in a second executable** (`cli.py`, `bdstyler-cli`) | The windowed `BDStyler.exe` of Windows has no console: what it writes goes nowhere and the shell does not wait for it. Hence a console executable next to it, from the same spec file, sharing `_internal/` (on macOS, both in `Contents/MacOS`: the application stays the main executable of the bundle, and its `LSBackgroundOnly`, brought by the console executable, is removed). The commands call the pipeline of the dialog (`core/pipeline.py`) and the judges (`diagnostics/`): the same behavior whatever the entry. Qt still draws the menus and the subtitles, without a window: the native platform on Windows (its "offscreen" platform has no fonts), "offscreen" elsewhere (fontconfig, Core Text). Ctrl+C asks the compilation to stop, which removes what it wrote, like the Cancel button; on POSIX, ffmpeg receives Ctrl+C too and stops in error, which counts as a cancellation (`encoders/runner.py`). argparse's own error messages stay in English. Each build starts the built `bdstyler-cli`, with Preferences of its own, in French. |
| **One diagnosis for the dialog and the command line** (`core/diagnosis.py`) | "Diagnose a disc…" and `bdstyler-cli inspect` call the same `diagnose`: they cannot disagree about a disc. libbluray, the reference implementation for reading, is asked through `ffprobe bluray:` rather than through a binding of our own: nothing more to build or ship, and the usual ffmpeg builds embed it; an ffprobe without it is said, not counted as a problem. It lists only the PlayLists of at least 180 s and reads the longest, so a shorter disc is opened with nothing more to read: not a problem either. The judges read the clips at about 250 MB/s on the test machine (three minutes for a full BD-50) and report their progress; Cancel stops them, and ffprobe, at once. The words of the report (`report`, `verdict`) are made in `core`: the dialog only lays them out, each line after its mark, and its last section says that only a player proves that a disc plays. |
| **gettext translations read in Python** (`i18n.py`, `.po` catalogs) rather than `QTranslator` / Qt Linguist | Messages also originate outside Qt (`models/`, `core/`, `bdmv/`, `encoders/`, worker thread): a standard-library mechanism translates them everywhere. The `.po` files are read at startup and compiled in memory to the `.mo` format for `gettext.GNUTranslations`: no Babel, no `msgfmt`, no binary file under version control; Poedit and the gettext tools edit them. French stays in the code (the tests read it), English, German, Spanish and Italian are catalogs. Rules: named fields (`{count}`) that the translator can move, `trn()` for every plural (the catalog's rule, `Plural-Forms`), whole sentences (never "text" + variable: word order changes from one language to another), and the code never compares a translated string (the import summary counts by symbol, the sections of the inspector remember that they are folded under a fixed identifier). One test requires up-to-date and complete catalogs, others walk through the interface in each language looking for leftover French (in English, it found three compositions that had escaped extraction) and check that the access keys of each menu differ. The name of a new project, of the main menu or of a created chapter is taken in the interface language *at creation time*: from then on, it is data. Changing the language takes effect at the next startup (open windows are not retranslated live). |
| **Installation checked before building** (files of the `RECORD`) | On the test machine, two PyInstaller files disappeared after an installation verified by hashes (cause not identified, neither Defender nor Smart App Control), and PyInstaller failed on an obscure assertion. `importlib.metadata` may not show it (on Python 3.15, `Distribution.files` omits missing files): `build_app.py` reads the `RECORD` of PyInstaller, `bdmvkit` and `udfkit` itself and asks for a reinstall if a file is missing. |
| **Home-made ATS post-processing** (`bdmv/ats.py`) | ffmpeg writes ATS unrelated to time (seen, measured). The spike's fix (ATS = interpolated PCR) is built in: **streamed** (two passes, constant memory: a clip of several tens of GiB is never loaded), **idempotent** (rerunning repairs an interrupted write), copy bits preserved. Playback is smooth on the only player tried so far (QUALIFICATION §5). |
| **Progress and cancellation through Python callbacks** (`tasks.TaskContext`) | The writers know neither Qt nor signals: they receive `progress(message, fraction)` and `cancel()`; each report is also a cancellation point. `gui/compile_dialog.py` turns these callbacks into signals (rate limited to 10 per second, without losing a change of step); cancellation is a `threading.Event`. |
| **Movies encoded by our own call to ffmpeg**, with a command identical to that of `bdmvkit.encode.encode_clip` | `encode_clip` is a blocking `subprocess.run`: no progress, no way to stop before the end of an encode that lasts hours. `BdmvkitWriter` builds the same command from the functions of `bdmvkit.encode` (`video_args`, `audio_args`, `fit_filter`) and the PIDs of `bdmvkit.formats`, then runs it through `encoders/ffmpeg.py` (`-progress pipe:1`). A test runs the real `encode_clip` of the pinned version, with `subprocess.run` mocked, and compares the two commands: a `bdmvkit` update that changed its settings would make it fail. Only intended difference: streams designated by their absolute index (`0:2`), which leaves cover images out. |
| **"Fitted to the disc" computed by the writer, as `bdmvkit.plan` does** (`bdmv/bdmvkit_writer.py`) | `bdmvkit.plan.plan_disc` gives every movie the same average rate, from the room of the disc less a 3 % reserve, the sound and the overhead of the stream, capped by the peak of the stream; but it knows nothing of the menus, of the other files or of the slack of the video buffer. The writer takes those off first, as fixed bytes, then applies the same formula; a test compares its rates with `plan_disc`'s, given the reserve that the fixed bytes amount to, on a BD-25 and a BD-50. The rates follow the lengths measured when writing: the checks show them when the analysis gave the lengths. Below 6 Mbit/s, the floor of `bdmvkit.plan` for 1080p, a warning says the picture will suffer. High quality is CRF 17 and nothing else (a test compares the command with `encode_clip`'s); a draft ignores the encoding chosen. No hardware encoder (NVENC, Quick Sync, AMF): its Blu-ray compliance (buffer model, level, slices) is not assured, and not every machine has one. |
| **A copied video judged in its own stream, and re-encoded when in doubt; what it accepts is one table** (`bdmv/copy_rules.py`, `bdmv/compliance.py: check_copy`, `bdmv/video_copy.py`) | Copying keeps the picture bit for bit and saves hours of encoding, but nothing then makes the stream hold to the rules of the format, and ffprobe sees neither its buffer model (HRD) nor its slices. The copy is therefore asked title by title, never chosen by BDStyler; the analysis first keeps a video that is a row of the table (`compliance.check_copy`), then the clip, once made with `-c:v copy`, is read in a single pass (`bdmv/h264.py`: SPS, VUI, slice headers) and judged against what x264 does in "bluray-compat" mode: level 4.1, an HRD of at most 40 Mbit/s with a 30 Mbit buffer, 4 slices per picture, an IDR picture first then a key picture at least every second (with a slack of 90 ticks of the 90 kHz clock, one millisecond, because Matroska rounds the times to the millisecond: a 29.97 film whose key pictures are 30 pictures apart was read as 1.001 s and refused before the slack was there)… Chapters cannot become key pictures: each one moves onto the nearest key picture of `VideoScan.chapter_entries` — an IDR picture, or an I picture that is a random access point with a recovery point SEI message and its SPS and PPS in front (open GOP) —, the earlier of two as near, as `bdmvkit.nav.chapter_marks` does (two on the same one would shift the numbers that the menus use: refused, with how many key pictures the video has and how far apart). When two chapters would meet and some I pictures of the GOPs have no parameter sets (x264 writes them once in the header of a Matroska or MP4 file, and ffmpeg puts them back in front of IDR pictures and, from its version 7.1, of pictures with a buffering period SEI only), and `copy_problems(..., unchecked=True, idr_start=True)` finds nothing (what is left to ask is a size that the table has at the rate of the disc: the start of the clip is the business of `bdmv/idr_start.py`), the clip is made a second time with `-bsf:v h264_mp4toannexb,filter_units=remove_types=7|8|9,dump_extra=freq=keyframe` (the sets of the header written once in front of every key picture; the ones that the pictures carried are taken out first) and kept only if `repeat_problem` finds nothing else changed, no set written twice (`VideoScan.repeated_sets`) and none of the first copy lost (`VideoScan.parameter_sets`) (`_Copy.repeated`). The same second copy is made when the first picture of a video cut before its first IDR picture has no sets in front of it (`_Head.parameters`), which `bdmv/idr_start.py` needs there. A copy that is not forced and that the strict checks refuse gets the second pass all the same, to tell whether forcing would keep it, and the bar plans the encoding that follows it (`_plan_second_pass(..., encoded)`, `_ClipsBar.replan`). A refused copy is re-encoded with a warning, never burned. Copies are made first, so that "fitted to the disc" shares what their measured size leaves. **One table since 1.3.0** (#6, issue "Widen the experimental video copy"): the analysis, the judge of the clip, the plan, the report of the analysis, the writer and the documents read the same seven rows of `COPY_RULES` (1920×1080 and 1440×1080 progressive at 23.976 with the pixels 1:1 and 4:3; 1920×1080 interlaced at 25 and 29.97; 1280×720 progressive at 23.976, 50 and 59.94), so that no number is written twice: a format is added by a row, and `tests/bdmv/test_copy_rules.py` fails if a document lists a row that is not there or leaves one out. **What is not a row**: 1080p at 24 (bdmvkit refuses a rate of 24/1: a `(24, 1)` entry declaring video format 6 and rate code 2 would have to be added to its table of formats first), 1440×1080 interlaced, **field pictures (PAFF, refused by the examination: only frames, MBAFF or flagged, can keep their fields on a disc written as 1080i)**, every video that is not at the rate and in the format of the disc. **Judged on real streams** (`tests/integration/test_video_copy_formats.py`, from `libx264` settings of Blu-ray made for each row): the decoded pictures of the written clip equal those of the source (`framemd5`), the codes of the format of the disc (0x61, 0x43, 0x44, 0x51, 0x56, 0x57) are read back in the index, the clips and the PlayLists by a table written apart from bdmvkit, and a stream that misses a row falls back to an encode with its reason. **Experimental**: a copied 1080p video at 23.976 passed G1 to G3 on the LG BD350 and played on the Panasonic DP-UB150 (a disc of 1.0.0, 2026-12-10); no other format has been tried on any player (the `--copy` qualification disc). |
| **A forced copy of a video that starts on an I picture that is no IDR picture makes it start on an IDR picture, never encoding it again; what is not proved is refused** (#33, `bdmv/idr_start.py`, `bdmv/h264_headers.py`, called by `bdmv/bdmvkit_writer.py: _start_on_idr`) | A film cut in an open GOP starts on an I picture that no IDR picture precedes, and a clip must start on an IDR picture (the first chapter mark, random access). Only the headers are rewritten: the slices of the first picture become IDR slices, the leading pictures are dropped, and `frame_num`, `pic_order_cnt_lsb`, the marking operations and the list modifications are renumbered up to the next IDR picture; the slice data is never decoded (CABAC data keeps its bytes, CAVLC data moves by whole bytes or the clip is refused: an I_PCM macroblock pads to a byte of the slice). The planner follows the buffer of reference pictures **of the source** and keeps in the copy exactly the pictures of it that stay: a sliding window of the source that pops a picture that stays where the window of the copy would not becomes an explicit operation, a list modification is translated picture by picture, and a final list that holds a dropped picture is refused (a picture of the copy then never relies on a picture that is gone). All or nothing: progressive frames only, order of display of type 0, one SPS and one PPS, no gap in `frame_num`, marking by sliding window or operations of type 1, at most 16 leading pictures; the reason of a refusal is a sentence (`IdrStartRefused`, caught by name next to `VideoCopyError`: the clip is removed and the forced copy stops; an `OSError` is an error, not a refusal). One pass in memory that the length of the clip does not change (a picture at a time, refused above 32 MiB, and the packets of the other streams between two pictures, refused above 32 MiB too: SECURITY.md says what that comes to), a temporary file next to the clip replaced when done, 6144-byte alignment kept, time stamps, PCR and random access flags of the pictures that stay kept (the PCR of the dropped pictures go with them: the time between two PCR grows there by what they lasted, up to 0.63 s measured with 13 pictures dropped), other PIDs byte for byte. The result is checked by decoding (ffmpeg `framemd5`: the first seconds plus windows that start at I pictures spread over the pictures that were numbered again; `ffmpeg` is a required argument, `None` says that no check is wanted). **Called for a forced copy only**, after ffmpeg's copy and the scan, with the cancel check and a window of the bar (`_plan_idr_start`, handed to the copy by `functools.partial`), before the ATS pass; the clip is then examined again and its chapters aligned on that scan. Two chapters that would meet on one key picture of the clip as the conversion would make it (`video_copy.scan_after_idr_start`) are refused before it, `_refuse_before_conversion`, with the words of the refusal that the examination of the converted clip gives: the rewrite of the whole stretch that is numbered again, and the second copy, are not made for nothing (that look is not given when some key pictures lack the parameter sets, for the sets may part the chapters: a clip whose first picture lacks them too, the usual case of a film cut before its first IDR picture, is first copied a second time, and the same look is given to that second clip before it is converted; a clip whose first picture has them is converted first, and its second copy is converted in its turn; the look steps aside when a key picture still lacks the sets and when the module refuses the first picture for another reason). A copy that is not forced only gets a look (`first_picture_refusal`) to tell whether forcing would keep it. Experimental; no player has read such a clip. |
| **What starts the disc: one rule for every control, and what a removal leaves** (#34, `core/disc_start.py`, `gui/operations.py: set_disc_start`, `gui/commands.py: RemoveTitleCommand, RemoveMenuCommand`, `core/slots.py: plan_slot_removal`, `bdstyler_android/editor.py`) | The model field `Project.first_play`, the plan, the writer and the judges already did everything; what was missing was a control. **One rule** (`ops.set_disc_start`) is used by the box of the Title tab (`gui/title_panel.py`), by the entry of the right-click menu of a title (`fill_context_menu` in `gui/shell/project_menu.py`, signal `startRequested` of the side panel) and by the window command `act_title_start` (a raw checkable `QAction` on `triggered`: `toggled` would fire on the `setChecked` that shows the state; it is in the menu bar of macOS and in the search of commands). Ticking writes `jump_title`, in one undo step, over whatever the start was; unticking puts the main menu back only for the title that has the start, and a start on a chapter (file only) counts as the title's. **A removal repairs the start in the same command** (`RemoveTitleCommand`, `RemoveMenuCommand`, the Android `op_delete_*`): before, the start kept naming what was gone (`action.target_missing`, no compilation, no way back on the desktop). **`plan_slot_removal`** sends a start that would be left without destination to the main menu: the plan made a stop of it and `bdmvkit` writes a jump to the first title for a stop. **Left out on purpose**: a drop-down (another menu, a chapter: file and Android only), a warning of the plan for a start that is a stop (a setting alone already has one, `action.setting_ignored`), any restriction of the remote keys (BDStyler sets none, so a player may let the viewer skip the title), the simulation of the start (it starts from the open menu), a template. |
| **A burning engine of BDStyler's own for BD-R** (`burn/`): the SCSI commands of the drives, sent through the pass-through of Windows and of Linux; `hdiutil` followed on macOS | Burning from BDStyler itself, on every system, is what DVDStyler offers for DVDs. The engines of the systems are three different things — IMAPI2 (COM) on Windows, libburn or growisofs (programs to install) on Linux, DiscRecording (Objective-C) on macOS — while the drives speak one language everywhere: the MMC commands. A BD-R written in one go needs a dozen of them (no formatting, no mode page, no spare area), so one engine in pure Python (`ctypes`, no dependency) serves Windows and Linux, and a drive in memory that keeps the rules of a BD-R (`burn/simulator.py`) lets every test burn. macOS keeps its drives for DiscRecording: there the burn is `hdiutil burn -puppetstrings`, started and followed. On Windows the drive is opened by its device interface path, not by its letter (a letter opens the volume, and `cdrom.sys` refuses its exclusive lock to such a handle); the volume is locked and dismounted, the drive taken with `IOCTL_CDROM_EXCLUSIVE_ACCESS`, the data laid in page-aligned memory (a USB adapter refuses a misaligned buffer), and no administrator right is needed. What the trials on a real drive taught is kept in the engine: by itself the speed is the fastest one up to 2× (at its 6×, the drive of the trials answered "done" to the closings and had recorded nothing; at 4×, it refused the first sector of three BD-R, which served nothing once written again); the drive is asked whether the disc is closed indeed, and the closing is asked again at the slowest speed when it is not; a BD-R whose first write fails is not written again (the user is told to take a new one), a BD-RE is, at the slowest speed; a disc that the drive will not read after its closing is loaded again before the verification, unless the drive reads it and cannot correct it (a medium error), which no loading mends. The whole disc is read again and compared with the image unless the user declines: a write-once disc that a player refuses costs more than the minutes of the check. Only a blank BD-R is taken: BD-RE (formatting, overwriting), DVD and CD have other rules, and the tool of the system burns them. A burning engine can only be trusted after it has burned discs in many drives: this one has burned in one, the README says so, and "System tool…" stays one click away. In the tests, `burn.backend` gives nothing and every door to the drives of a system is shut, for every test: one that reaches a door fails, at once and at its end too, should the refusal have been swallowed on the way (`tests/conftest.py`, `no_real_drive`): a real disc could be in the drive. |
| **The tool of the system as the other way** (`burn/system_tool.py`) | Each system already has a tool that burns an image, with its drive choice, its progress and its verification; it burns what the engine does not (BD-RE, DVD) and on a drive where the engine fails: BDStyler opens it on the image and stops there. The command of each tool is built in a pure way (tested without the tool), and the start is detached: no pipe to BDStyler, its own session (POSIX) or process group (Windows), so the burn outlives BDStyler and a Ctrl+C in the terminal of `bdstyler-cli` — an interrupted burn loses the disc. `isoburn.exe` is never given `/Q`, which would start the burn without its window asking. `hdiutil` has no window: a script written for the occasion runs it in a Terminal (`open` on a `.command` file, each word quoted for the shell, removed by its own first line), and since it burns as soon as a disc is in, the caller must ask first (`BurnTool.starts_at_once`). A packaged BDStyler puts its own folders in `LD_LIBRARY_PATH`, `QT_PLUGIN_PATH`… (PyInstaller); K3b, a Qt program, would load BDStyler's Qt: the tool gets the environment without the entries inside the application (`system_environment`). In the tests, what starts a tool is replaced for every test and a test that got that far fails (`tests/conftest.py`, `no_burning_tool`): a disc could be in the drive. |
| **Processes launched by `encoders/runner.py`** | List of arguments, no standard input, no console on Windows; output read line by line in one thread, errors drained by another (a full pipe never blocks the tool), each line offered first to an optional `stderr_sink` that can keep it for itself (the findings of the detectors, which are no part of a failure message); `cancel` checked every 0.1 s; `terminate` then `kill`; an exception in the callback also stops the program. Measured: a one-hour 1080p encode stops in less than a second. |
| **Cleanup limited to what the compilation created** (`core/pipeline.py`) | On failure or cancellation, we remove `BDMV/`, `CERTIFICATE/` and the work folder — only if the output was empty or absent at the start —, the folder if it was created, the image and its companions (`.sha256`, `.manifest.json`) that did not exist before. Never anything else. If only the ISO image fails, the complete folder stays: hours of encoding are not thrown away because a disk is full. |
| **The image's SHA-256 manifest and its read-back computed by BDStyler** (`encoders/iso.py`), not by `udfkit` | `udfkit.manifest.write_manifest` and `verify` each read the whole image without progress or cancellation: on a BD-50, minutes with the bar frozen at 60 % then 80 %, and Cancel without effect. BDStyler reads the image itself, block after block (progress, cancellation, then the image and its manifest removed), and writes the same two files **byte for byte** (a test compares them with `write_manifest`'s): `udfkit verify` still reads them. `udfkit` itself is unchanged. |
| **Preparation in the interface thread, execution in a `QThread`** | The painters (`QPixmap`) require the menus to be rasterized in the interface thread; `prepare` does it (a few tenths of a second) and returns a `CompileJob` of immutable data: the project can change afterwards without effect. `CompileWorker` is a `QThread` whose `run` calls `execute` — nothing is moved from one thread to another — and its signals reach the interface thread through a queue. |
| **The compile dialog does not close while working** | Esc or the close button ask whether to interrupt: hours of encoding are not lost to a keystroke. The main window refuses to quit while a compilation is running. |
| **A dialog that cannot hold on its screen puts its settings away while the operation runs; before it, they scroll** (`gui/screen_fit.py`, `gui/compile_dialog.py`, `gui/burn_dialog.py`) | Qt never makes a window smaller than its layout asks, and the compile dialog asks for 842 px while it compiles (Segoe UI, 9 points). While an operation runs the settings are locked: what the user needs is the progress, the log and the button that stops it. The settings are a `FitScrollArea` (no stop of the keyboard, paints nothing of its own, no bar where it asks for all its contents), the log a `FitLog`; where the screen holds everything nothing changes (same minimum heights, no scroll), where it does not the settings are put away from the start of the operation. `FittedDialog.make_room` grows a dialog to the height its wrapped texts need (Qt leaves those lines out of the minimum of a window; the Windows platform adds them itself, the offscreen platform does not). `screen_fit.py` imports nothing of `gui` so that the fix can be copied onto the release lines. |
| **Fitting a dialog to its screen is best effort** (`gui/screen_fit.py`) | The error dialog reports a crash and its `exec()` waits for a window that must show: a screen that cannot be asked must never keep a dialog from showing. `FittedDialog.setVisible`, `make_room` and the timer that brings the dialog back inside its screen catch the exception, write it to the journal (`_LOG.exception`) and leave the dialog as it would be without the module. The query of the screen itself (`available_geometry`), which the dialogs make in the middle of an operation (the start of a compilation or of a burn, its end), never fails: a screen that cannot be asked puts no limit on a window, and the reason is written to the journal once. |
| **The size gauge reads the plan only, once per pause, on the interface thread** (`core.pipeline.disc_usage`, `MainWindow.update_size_gauge`, `gui/size_gauge.py`) | It is asked after every edit, so it cannot be `assess`, which also looks for the tools (`shutil.which`), for every video (`Path.is_file`) and, for the dialog, for the menu pictures. `disc_usage` calls `compile_project`, `writer.size_bound` and `writer.video_rates` and nothing else, the last two through `_sizes`, the helper `assess` uses: the numbers cannot differ, and a test compares them with the real writer for both discs, the three encodings and several lengths. Measured on the development machine: `compile_project` takes 0.2 to 0.6 ms for a template, 10 ms for 99 titles and 30 menus of 12 buttons (360 buttons), 93 ms for 6,000 buttons, and the arithmetic of the writer less than 0.4 ms. One single-shot timer of 200 ms, restarted by the ten signals of the document that `_bind` already listens to, makes a drag (an element changes at the rate of the mouse) cost one computation, which feeds every gauge of the window; a worker thread was left out, and with it a widget destroyed while a worker runs. Element signals are kept though the size never depends on an element: an element that leaves its menu or aims at nothing makes the project impossible to compile (`validate_project`), and without those signals a gauge that reads "size unknown" for that reason would keep reading it after the element is put right. **A limit**: `compile_project` also stats (`Path.is_file`) every enabled external subtitle file and every menu music, on the interface thread, at each pause after any edit, drags included: a network share that does not answer could freeze the window each time. Left as it is, since the dialog does the same and a gauge without those checks could disagree with it. The number is an upper bound (constant quality counts every movie at 40 Mbit/s), shown as such: "≤", a hatched bar, what the fitted video would give in the tooltip; amber past 90 % of the room, with the sentence that such a disc has never been burned. The choice goes through the same undoable command as the dialog's, and is refused while the dialog is shown: the dialog assesses the project again only when its own combos change, so a change made behind its back would leave its checks out of date. |
| **Video analysis and the search for lost files in a `QThread`, behind a modal dialog** (`gui/background.py`) | ffprobe can take up to a minute on a file that does not answer, and the search walks up to 200,000 files: in the interface thread, under a wait cursor, the window froze and nothing could stop them. `run_task` runs the task in a worker thread and returns its result, so the calling code stays sequential; the dialog, modal from the start, shows what the task reports through the same `TaskContext` as the compilation, and Cancel (Escape, the close button) asks it to stop. The dialog stays until the task has stopped, and a stop the task did not notice still cancels: a stopped analysis changes nothing in the project. ffprobe itself is not interrupted: the stop takes effect between two files. |
| **Our own PGS encoder** (`bdmv/pgs.py`) rather than `bdmvkit.pgs` | `bdmvkit`'s API stays confined to the writer, and the future native writer will need one. It is judged by **two independent decoders**: `bdmvkit.pgs.decode` (unit tests) and ffmpeg's, which shows our subtitles at the right moment on the burned clip (integration tests); libbluray lists the track. Notable choices: an empty composition at 0 s opens the stream (ffmpeg brings each input back to 0: without it, everything would be shifted), at least 0.2 s between two compositions, cropped object of at least 8 × 8, segments of at most 0xFFEF bytes (every PES stays bounded: a longer segment made a player lose its subtitles, QUALIFICATION §5), PTS/DTS timestamps following the decoder model like tsMuxeR — decoding starts early enough to clear the plane (64.8 ms) and transfer the window before display; without DTS, a player showed only a flash of the subtitles with a large object and of those after them (QUALIFICATION §5). |
| **The picture subtitles of a DVD or a DVB recording are decoded and scaled by ffmpeg, handed over as PNG files, and given a palette of their own by BDStyler (#8, since 1.5.0, EXPERIMENTAL)** (`encoders/sub2video.py`, `bdmv/subtitle_geometry.py`, `bdmv/pgs_bitmap.py`, `bdmv/subtitle_timing.py`, `core/bitmap_subtitles.py`, `bdmv/subtitle_bitmap.py`, `SubtitleSource.BITMAP`) | **What was settled, and measured on ffmpeg 6.1.1 and on a minimal 9.0.3 (the Android pin).** The subtitle stream is used by ffmpeg as the input of a filter graph (sub2video), which makes a picture of the whole canvas at each change: a decoder of the DVD and DVB formats that is already there, and the scaler. **PNG files** under the folder of the compilation (`-pred 0`, the time as the name of the file, in sixteenths of a millisecond: `settb=1/1000,settb=1/16000` and a `setpts` that gives a picture that comes at the time of the one before it the next sixteenth, so that the pictures of one moment keep a file and an order each; not finer, for ffmpeg writes the name from a 32-bit number, which microseconds would overflow after 36 minutes) and not a raw pipe: a pipe is as fast but cannot carry several tracks out of one read, loses the times and needs a new runner, where the files reuse `run_ffmpeg` (progress, cancellation) and are removed by `job.discard()`; a reader of ten lines of `zlib` replaces Pillow, and the pixel work is `bytes`, big integers and `Counter`, so no dependency is added. **One run for all the tracks of a title**, one read of the source (the plan says so: the film is read once more, the time of the disk; a title and not a file, since two titles of one file differ by the sounds they take, hence the clock, and by `copy_video`, hence the rectangle). **The scaling goes through premultiplied colors and comes back to straight ones** (`premultiply`, `scale=bicubic`, `unpremultiply`): scaling straight alpha darkens the edge of a colored letter (transparent is black); and since ffmpeg 8 tags what `premultiply` gives as premultiplied, the pair has to be symmetric or the bytes would change meaning between versions. **The canvas is stretched over the rectangle of the video picture** (the DVD and DVB convention; `video_rect` mirrors the square-pixels step and the fit filter that the video goes through, to the pixel for every size of the tests and a pixel or two off for an odd size or an extreme ratio that ffmpeg's scaler rounds otherwise, and a copied video gets the whole frame), whatever the size of the canvas; the frame is the disc's, never a constant. **`-copyts`, and the clock of the clip taken off**: without it a stream of subtitles alone starts at its first subtitle on an MPEG program or transport stream (a VOB whose first subtitle came a second after its picture had every cue a second early); the clip starts at the earliest start of the picture and of the sounds it takes, less the delay of the encoder of a sound (an AAC or AC-3 track of a file starts 21 or 5 ms before 0 and the decoder drops that delay: counted as a lead, it put every cue 21 ms late, found on the qualification disc). **The ends**: a decoder makes one up for a subtitle that nothing ends (745.6 s for a VobSub whose stop command says 0xFFFF, a 30 s time-out for DVB), so an end more than 20 s after the start is not believed (the display lasts until the next one, 10 s at most; `TimingReport.shortened` counts them and the step of the track says so), a picture with nothing visible ends a display, a copy of the picture that is up is ignored; and a VobSub with **no stop command** (or a stop after no time) is shown by the decoder for no time, its picture and the empty one that takes it away coming at one moment: both are kept, in order, and that empty picture is no end (the display lasts until the next one, 10 s at most). (Were the pictures of one moment given one file name, the empty one would overwrite the picture and every such subtitle would be lost, its track coming out empty.) **Our own quantizer**: the picture is cropped to its visible pixels (opacity of 8 or more, at least 8 × 8), a palette of at most 254 colors (+ the transparent one; id 255 is never written, some decoders keep it) by a median cut that is deterministic (same picture, same bytes) and works on premultiplied values, so the color noise of a nearly transparent pixel weighs nothing; the opacity of the edges is kept; one palette for each display. **The times** are normalized before the stream is written, counted and told in the log (a screen under 0.2 s dropped, equal ones merged, those after the end of the video cut), so a real stream never raises at write time. Measured on one core: 1,500 subtitles over 89 minutes in 128 s (ffmpeg 51 s), 31 kB a subtitle, 69 kbit/s, a quarter of what `_SUBTITLE_BPS` allows each track, 210 MB at most: the writer needed no change. **Honest status**: nothing was played; objects scaled up from 480 or 576 lines with several colors each have never been seen by a player; the decoding was tried on streams made by ffmpeg's own `dvdsub` and `dvbsub` encoders, not on real DVD rips or broadcasts (forced subpictures, several DVB regions, display definition segments, subtitles with no end, jumps of timestamps may differ; subpictures with no stop command were tried only as written by hand, by `tests/encoders/vobsub_support.py`). The plan warns once for each title, and the qualification disc `--bitmap-subtitles` (sheet P of `QUALIFICATION.md`) is the way to try it on a player: its two tracks are made by ffmpeg's own encoders from six cues (four colors, one at the top, one with a mark near each corner of the canvas, so as big as it), written to the disc by the real chain, and **read back from the clip by software that shares nothing with the writing** (`tools/qualification_bitmap.py`, `core/qualification_bitmap.py`): ffmpeg takes each track out with `-copyts`, since it starts every file it writes at 0 and would hide a track that was delayed as a whole, and `bdmvkit.pgs.decode` reads it; the count of the pictures, their place against the **source** stretched over the whole frame by plain arithmetic (within 24 px, 2 measured), the color of the letters (30 levels of Cb and Cr, 10 measured), the times (0.1 s, 0.007 measured: the DVD counts the length of a cue in units of 11.4 ms, its ends come early), several colors (511 and 796 opaque ones measured) and palettes of at most 255 entries without the entry 255 are judged, and a disc made without the two tracks fails the checks, at three levels (the judge on pictures, a clip, the whole tool). |
| **Subtitles drawn by Qt in the worker thread** | `QImage` + `QPainter` + `QFont` are allowed outside the interface thread (a test compares a rendering made in a thread byte for byte): 1,500 subtitles are rendered during compilation, with progress and cancellation, without freezing the interface. The outline comes from black text **offset in sixteen directions**, thirty-two above 4 pixels, where sixteen would show scallops on the diagonals of the letters (`subtitles.outline_directions`, the same for both renderers; ≈ 3 ms per screen, up to 8 ms with the thick outline, against ≈ 26 ms for a real outline stroke). A platform without fonts ("offscreen") is explicitly refused: never silently empty subtitles. |
| **The look of the subtitles (#10, since 1.5.0): one mapping, a box that grows outward inside the margins, a union of rectangles, and a fixed opacity that is an entry of the palette** (`core/subtitle_look.py`, `subtitles.py: box_rectangles`, `bdmv/pgs_preview.py`, `bdmv/subtitle_look.py`, `gui/subtitle_look_box.py`, `tools/qualification_subtitles.py`) | **One place** turns the settings (size, colour, outline, margin, box, font) and the look of a track into a `SubtitleStyle`: `subtitle_style(disc, track)`, for 1080 and for 720, which `core/pipeline.py` re-exports; the compilation holds a detached copy of the settings (`CompileJob.subtitle_disc`), so an edit made while the worker runs cannot reach it, and computes **one style per track**. **Every default is the look of every earlier disc, byte for byte**: the usual outline is the float division `size / 18` and not a product, the margin is 72 (48 on 720), and sixteen copies draw the outline up to 4 pixels (thirty-two above, where sixteen scallop: `subtitles.outline_directions`), so a project that asks for nothing writes the same streams as release 1.4 (proved on the 72 streams of an SRT file, a text track and a copied PGS track, 1080 and 720, both renderers, against `git archive` of the commit before the issue; the repository keeps `test_the_default_look_is_that_of_every_earlier_disc` and the structural tests, and no digest of pixels, which the three CI platforms could not agree on). **Margins** of 60, 72 and 120 pixels (40, 48 and 80) leave the worst case, accents on the first line and descenders on the last, inside the title safe area (5 % of the height) for every size, outline and renderer (a test draws it, with the fonts that BDStyler draws with by default: a font of the user's own, FreeSans for one, can leave it at the lowest margin by a few pixels, so the texts of the setting say "with the default font"); a thicker outline than the usual one takes its extra width from the room of the text. **The box grows outward**, so the margins that the renderers get are the nominal ones plus its padding (three tenths of the height of the letters) and its edge sits exactly at the margin that was chosen (60 and 120 measured on a written disc); it also makes the text area narrower by twice the padding (1696 pixels instead of 1728 at the usual size of a 1080 disc), so a long line may wrap differently, or to one more row. It is **black at the opacity 153 = 9 × 17, which is the entry 9 of the palette that every stream already has** (`bdmv/pgs.py`, `palette` and `quantize`, unchanged: a different box colour would need another palette), painted as **the union of the rectangles of the lines** (disjoint, `box_rectangles`: two lines that touch never darken each other) under the outline. Its object is 1.3 to 1.8 times as big as the one without it and the stream under 1.15 times as long (long runs of one entry), and **the decoder model needs no new refusal**: the pre-roll of a whole picture is at most 194.4 ms, below the 0.2 s that `write_pgs` keeps between two screens (a test pins the arithmetic; a refusal that cannot trigger would be dead code, and one that lowers the gap or raises the rates fails it). **A track has a colour and a size of its own, nothing more**: the plan carries them for the tracks drawn from a text and drops them, with a warning, for a PGS track that is copied. **The font is the desktop's**: the Qt renderer tries the family then the usual ones, the Qt-free one ignores it, and a family that the machine lacks is a warning that the interface's list of families makes possible (`fonts=`: the core stays Qt-free). **The preview** is the real renderer on the interface thread (about 3 ms a screen), recoloured by the same palette. **Not tried on a player, and the box is EXPERIMENTAL** (a bigger object and the use of a partial opacity of the palette have never been played): the label, the tooltip, the warning of the plan and the documents say so, and the two other settings are only "not tried". **The software judge** of the qualification discs (`--subtitle-look low` and `high`) reads the pictures of the **written** streams, taken out of the clip by ffmpeg and decoded by `bdmvkit.pgs.decode`, and measures the box, the outline, the margin, the colour and the size against thresholds set from real renders, with room on both sides and written out in the judge; it fails on a disc made with the default look, check by check (`tests/core/test_qualification_subtitles_judge.py`), and a short real disc, compiled with a boxed track and a yellow one, is read back the same way (`tests/integration/test_subtitle_look.py`). |
| **Subtitle files in four formats, a time offset, the forced flag and the styles of an ASS track: native readers, one shared layout, true colors through the general palette of #8, and every new field a default that is today's disc (#9, since 1.5.0; the colors, the places and the flag EXPERIMENTAL)** (`subtitle_files.py`, `subtitle_ass.py`, `subtitle_ass_styles.py`, `subtitle_vtt.py`, `subtitle_shift.py`, `subtitle_layout.py`, `bdmv/pgs_offset.py`, `core/subtitle_reading.py`, `core/subtitle_streams.py`, `bdmv/subtitle_notes.py`, `tools/qualification_formats.py`) | **Native readers and not ffmpeg's conversion for the files**: measured on ffmpeg 6.1.1, a `.vtt` with a `STYLE` block before its first cue gives an empty SRT with an exit code of 0, so every cue of such a file would be lost in silence, and the styles of step 3 need the same code. A video's own text streams are unchanged byte for byte (`-c:s srt`), but for an ASS or SSA stream whose track keeps its styles (`-c:s copy -f ass`, which writes the whole file back). **One offset for every kind of track**: the cues of a text or a file are moved before `screens()`, the spans of a converted picture before `subtitle_timing.normalise` (a span that ends at or before 0 would otherwise become a screen of 10 s at 0), and a copied PGS track by replacing the PTS of the composition of each display set before the decoder-model stamps are recomputed from it (`rewrite_pgs`: PTS and DTS of every segment of a set come from its PCS alone), with the sets before 0 and the normal-state sets that follow them in the epoch dropped and counted (an epoch's following sets cannot be cut safely: a copied screen that straddles 0 is dropped whole, where a text screen starts at 0). **A place is a share of the script's picture** (`Place`: margins and point over `PlayResX` and `PlayResY`, with the defaults libass has, measured: only X 1280 gives Y 1024, neither gives 384 × 288), resolved by `subtitle_layout.block_origin` for the picture of the disc (1920 × 1080 or 1280 × 720, never a constant), with the margins of the disc as a **minimum** (so the title safe area and the box stay true) and the block cut back into the safe rectangle; both renderers call that one function and, for a cue with no place, compute the expressions that every disc was drawn with (a test holds a copy of them and compares with `==`). **True colors take the general-palette path of the picture tracks** (`quantize_bitmap`, at most 254 colors and the transparent one, one palette for each display) and not a third encoder; the alpha byte of an ASS color is ignored (a translucent fill over the black outline copies under every glyph would not look translucent, and the two renderers would disagree), a top and a bottom cue shown together are one picture (one object for each display). **Identity**: the plan JSON gains three keys at their defaults, and a project that leaves the options alone writes the same plan, the same ffmpeg commands and the same `.sup` streams and disc files as the commit before this release, proved on `git archive` of that commit by a harness that is not kept in the repository, and by `tests/core/test_pipeline_subtitles.py: test_the_default_look_is_that_of_every_earlier_disc`, left unchanged. **What is not known**: whether a player shows a forced track with the subtitles off (`docs/BLURAY_MENUS.md`, 10.3: no command selects it), and anything about a player and these tracks: the qualification disc `--subtitle-formats` (sheet Q of `QUALIFICATION.md`; four files of the formats written by the tool, judged by software on the written clip, every row "not tried on a player yet") is what a player is to say. |
| **Menus and subtitles painted in `Format_RGBA8888_Premultiplied`** (`gui/qt_utils.RASTER_FORMAT`), not in Qt's usual `Format_ARGB32_Premultiplied` | Under Windows, Qt antialiases the text drawn on `Format_ARGB32_Premultiplied` and `Format_RGB32` with ClearType, by subpixel, for a computer screen, whatever the font asks (`NoSubpixelAntialias` changes nothing there). The menus burned blue and orange edges around their letters (2,805 colored pixels for one white text on gray), and the subtitles, whose stream keeps only the red channel, letters drawn by the red subpixel alone (a quarter of the visible pixels of a two-line subtitle took another blend, up to a third of the way from the outline to the text). This format holds the same premultiplied pixels, bytes in another order, and Qt antialiases text on it in gray: places and sizes unchanged, shapes, fills and images the same byte for byte; on the "offscreen" platform, where Qt never used ClearType, the edges of the letters at most one level apart (rounding of another blending routine). A subtitle takes ≈ 0.4 ms more. Qt uses ClearType only on its "windows" platform, and the tests run in "offscreen": a test draws a menu and a subtitle in a separate process, on that platform, and reads back the files a disc gets; it is skipped where Qt draws no ClearType at all (turned off). The editor, which draws on the screen, keeps ClearType: it is made for it. |
| **Overlapping subtitles merged into screens** (`subtitles.screens`) | A PGS stream shows only one composition at a time: during an overlap, both texts are drawn together (the most recent on top, like libass); screens shorter than 0.2 s are dropped, so nothing flickers. |
| **Subtitle tracks designated by their rank** | An SRT file has no stream in the source: the operations (check, order, language, at start) target a rank; the rule "what the track becomes" (`plan.subtitle_source_for`) is the same for the panel and for the plan (a test checks it). |
| **The subtitle choice of the menus kept in a register** (`bdmv/stream_memory.py`) | `bdmvkit` starts every title with its own "at start" subtitles, which erased the choice made in a menu: on a disc of episodes with a "Subtitles" menu, no episode showed any. A button that chooses now also writes its choice into a general register (`GPR[100]`, zero when the disc is loaded), and the object of each title applies it, after its own setting and only if it has that track. The library has no option for it and its pinned version is left as it is: two methods of its `Navigation` are replaced while a disc is written (under a lock, restored after), and a test on the real `bdmvkit` tells if they change. A disc that only ever shows first tracks is written as before. The audio track is kept the same way since 0.17.1; on a disc whose pop-up menus choose a sound, every title with two or more asks for its first one when it is the one chosen, since it may be second in the PlayList that was playing, and when it lacks the one chosen (#13). |
| **A copy of the PlayList lists the chosen track first** (`bdmv/stream_memory.py`, 0.16.1; the audio track since 0.17.1) | The one set-top player tried (an LG BD350) turned subtitles on and off as `SET_STREAM` asked but showed the first track listed whatever its number, set in the menu or just before playback (QUALIFICATION §5). Rather than rely on the number, a title that shows another track plays a copy of its PlayList whose stream table lists that track first, and asks for track 1: the number and the place agree. The copies cost a few hundred bytes each and keep the player's subtitle key useful; listing only the chosen track would be surer still, and would take the other languages away from that key. The judge checks both the number and the place. Seen to work on that player (2026-12-08). The same player ignored the audio track number too (2026-12-08): since 0.17.1 a disc where a button chooses a second audio track keeps it in `GPR[102]`, and each title branches on it first, then does its subtitles, in a copy that lists both chosen tracks first (one copy per pair of orders); asking for the audio track before the subtitles matters, as asking for it alone hides them in libbluray. The audio choice was seen to work there too, the same day. |
| **A pop-up menu is preloaded, from a clip of its own, and not multiplexed with its movie** (`bdmv/popup_clip.py`, `bdmv/popup.py`) | It is what a pop-up menu must be, by the documents that could be read ([BLURAY_MENUS.md](BLURAY_MENUS.md) §10.4), and it costs nothing to the movie. A menu mixed with the movie is only met where the clip carries it: once at the start, as `bdmvkit` 0.8.0 does it, hence not by a movie played from a chapter; or again and again along the clip, which means to write the whole movie once more, gigabytes that a copied video would otherwise keep as they are. A clip of its own is read whole before the movie starts: the menu is there from the first picture and after any jump, and the clip of the movie, its entry points and its arrival times are those of a movie without a menu. `bdmvkit` writes no such clip and no sub-path, so BDStyler makes these files itself, from bytes, and adds them once the library has written the others; `Disc.add_popup` is not used. The 720 disc gets the same files. |
| **One clip of a pop-up menu for each set of PlayLists whose buttons run the same** (`bdmv/popup.py: popup_files`) | A button names a track by its place in the stream table of the PlayList that plays, and the copies that list a chosen track first (the row above) have their tracks in other places: a button that asked for "track 2" in all of them would give another language after a choice. So its command is made for each PlayList of the movie, while the registers keep the number of the track on the disc, and the PlayLists whose buttons run the same share a clip. The judges run the buttons in each PlayList and compare what comes out. Whether the LG BD350, for which these copies exist, follows a track number asked for during the movie is not known. |
| **What a pop-up menu shows around its buttons is cut into buttons that do nothing** (`bdmv/popup_stream.py: parts_around`) | A player draws nothing of an IG stream but buttons, and two buttons shown together may not overlap: the panel and the captions cannot be one picture under the others. They are cut into rectangles that go around the buttons, each one a button with the same picture in its three states, without a command or a number, that no arrow leads to; what is behind a button is drawn into its own pictures. The cut goes from one side to the other wherever it can, so that rows of buttons give few pieces (21 for the 12 buttons of the standard menu of a movie with two sound tracks, three subtitle tracks and four chapters). A page has 255 groups of buttons at most, and BDStyler allows 16 MiB of decoded pictures, the memory that players are said to have: a menu that needs more is refused before anything is encoded. All of them share the 254 colors of the page. |
| **Two buttons, one behind the other, for a chapter of the movie that plays** (`bdmv/popup_stream.py: Program`, `bdmv/popup.py`) | Such a button jumps to a mark and closes the menu, and a set-top player leaves the commands of a button at either of the two: with the end of the menu first, as in 2.2.0rc1, a Panasonic DP-UB150 closed the menu and never jumped (2026-12-23, QUALIFICATION §5). VLC and libbluray run both, so that neither they nor the judge, which followed them, had said a word. The way out is the one of the studios' authoring guide: the button enables a second one of its group, then jumps; that one, with the same pictures and out of reach of the keys, runs by itself, puts the first back and closes the menu. In VLC it may never run, when a key or the mouse selects another button before the disc is read again: the first has the same two commands after its jump, where VLC goes on and a set-top player never comes. A jump to a movie object that starts the movie again at the chapter would have needed one button only, but the movie would start again, and its tracks would be those kept by the disc and not those of the keys of the remote. The judge now stops where a set-top player does, then goes on as VLC does, and wants the same end of both. |
| **The standard pop-up menu is made once from its title, and is then the user's** (`core/standard_popup.py`) | A menu that followed its title would undo what the user moved, renamed or took away, or need a rule for each of these cases. "Make the pop-up menu again" starts from the title once more, in one undo step. It has a button for each track that the disc will hold, by the numbers that the plan gives (`audio_plan_for`, `subtitle_source_for`), and as many lines as the picture and the format have room for. The color of its selected button is that of the main menu, or blue where that one would be lost on the dark bar (`core/palette.py: popup_accent`), and follows the color schemes. |
| **Navigation traps reported, not hidden** | The disc keeps the *number* of a subtitle track, not its language, and a "Choose audio track" without subtitles turns them off in libbluray: the plan says so button by button (`action.subtitle_track_missing`, `action.subtitle_track_differs`, `action.audio_clears_subtitles`) rather than promising what the disc will not do. |
| **A simulator in `core/`, on the plan** (`core/playback.py`) | The simulation plays the `DiscPlan` that the writer receives, following the commands that `bdmvkit` writes (`bdmvkit.nav`): a button sets its tracks then makes its jump; a movie starts with its own subtitles, then with those chosen in the menus if it has that track; the audio track stays from one movie to the next; at its end, its end action, or the stop; "Top Menu" goes to the main menu (to the first movie on a disc without a menu). Without Qt, it is tested on its own; the scene only draws what it says, and the main window gives it the keys. It shows what the disc **asks**, not what a given player makes of it: on the player of the qualification, the tracks chosen by a button just before a jump were not those shown (case D1 of `docs/QUALIFICATION.md`), until the disc listed them first (0.16.1, 0.17.1). A title of a template still without its video plays as a movie of one chapter (`compile_project(..., slots=True)`, for the simulation only); a disc that cannot be made for another reason is simulated as before, its menus only, and the status bar says why. The player is made again after any change of the project. It starts from the menu that is open: it never plays the First Playback of the project. From the pop-up menu of a title (since 2.2.0), it starts with that movie, its menu open; the Pop-up key shows and closes the menu of the movie that plays, whose buttons change its tracks at once and reach its chapters without starting it again. |
| **Empty output required; hidden work folder *inside* the output** | We never write into a folder that already contains something. Encoded clips are created on the same volume as the disc (instant move into `BDMV/STREAM`, no duplicate of tens of GiB) and the work folder is deleted at the end, unless the caller provided it. |
| **An element with "Visible" unchecked is neither drawn nor burned** | A hidden button is left out of the plan (no image, not selectable) and the neighbors that targeted it become "does not move"; a warning reports it. |
| **Explicit "draft" mode** (`WriteOptions.draft`) | Fast encoding produces H.264 Baseline, which is not compliant: reserved for trials, never the default, and the result carries a warning. It ignores the encoding chosen in the project (always CRF 24): the checks then take the size bound of a constant quality, and neither the fitted rate nor its warning. |
| **The order of the checked audio tracks gives their number on the disc**; no "default" checkbox | The "Choose audio track n" actions target that number. `bdmvkit` knows only *one* default track for the whole disc (the first one marked, applied at startup): a checkbox per title would have promised what it does not do. The first track is the one a player usually starts with. |
| **At least one audio track checked** | With no track checked, the plan would silently take the file's first one: unchecking the last one is refused instead, with a message. |
| **Templates drawn with the editor's own elements**, in code (`core/templates.py`) | No image file to ship or license, every part stays editable (texts, shapes, buttons, colors), the texts follow the interface language like those of an empty project, and a test builds, validates and compiles each template. Thumbnails are left out: they are not burned yet. Fonts are common ones (Arial, Georgia, Verdana, Trebuchet MS, Impact); Qt substitutes a missing one, and the editor shows exactly what will be burned. |
| **A slot is a title without a video** (`source_path` is `None`), not a new kind of object | Buttons, end of playback and startup already designate titles by identifier: filling a slot is setting fields of a title (one undo step), the file format does not change, and an old project simply has no slot. Removing the empty slots is planned on the model alone (`plan_slot_removal`), then applied through the usual undoable commands. |
| **Chapters made for the chapter buttons only when the video has none** | A template's chapter menu must work with a home video (no chapters); but the real chapters of a movie or of a concert are worth more than an even split: they are kept, and the validation points at the buttons left over (as at a video too short for a chapter a second). The disc of videos of the Android application removes those buttons (`films_disc.remove_missing_chapters`). |
| **Snapping by lines at a tolerance of the screen, the selection dragged as one box** (`core/snapping.py`, `gui/menu_editor/drag.py`, `overlay.py`, `scene.py`, `items.py`, `geometry.py`) | The arithmetic is pure and in menu pixels (`core/snapping.py`, shared with the tests that search every feature and line by brute force); the editor only decides which lines exist (`menu_lines`: the visible elements except those that move, a locked one included and a hidden one not; the frame; the safe areas while they are shown; guides join when shown) and how near is near: `SNAP_PX` = 6 pixels of the **screen** divided by the zoom of the first view (12 menu pixels at 50 %, 3 at 200 %, 6 with no view), so the feel does not change with the zoom. On each axis the nearest line within the tolerance wins over the grid (a guide, then an element, then the frame, then a safe area when equally near); the corner is a whole number of pixels, so a centre between two pixels is met to half a pixel. **Everything one drag needs is built once, when the mouse goes down** (`Snapper`: the lines, the tolerance, the grid, the frame; a menu may hold thousands of elements) and a `DragSession` is started only when the grabber is a movable element, not a resize handle. It moves the movable members of the selection as **one box by one offset** (the box is snapped and kept inside the frame once, so members off the grid keep their layout and a clamp does not squeeze them against the frame); a locked member takes no part in the box. A box larger than the frame is put against its top or left edge, which could take a member out of the frame: the offset is then bounded further, axis by axis, on the boxes of the members (`DragSession._bounded`), so that every member in the frame at the press (`ElementBase.in_frame`, judged where the release rounds it; a member already outside puts no bound) stays in it. Of the two ways round (x first, y first) the nearer to the snapped offset is taken. The bound never takes the offset past the press: along each axis it stays between the press and the snapped offset (`_toward_press`), so the selection may stop short of where the snapping puts it, never go the other way from both the mouse and the snapping. The texts, images and buttons on whole pixels are judged as one record (`_Folded`, the reaches they share), so that a move does not go through thousands of members one by one. Qt still moves the items (`QGraphicsItem.mouseMoveEvent` → `setPos` → `ItemPositionChange` → `constrain_position`), but the scene works the offset out first (`mouseMoveEvent`, before Qt moves anything) and `constrain_position` answers from the session. A Ctrl+press on an element that is not selected yet is in the session (it is selected at the first move) and in the positions committed at the release. The lines drawn pink are those that the box lies on **where it ends up** (`touching` of the final box), less those of an axis that the bound of the frame moved: the clamping and the bound can drop a line, never add one. A resize snaps each edge that the handle carries to a line, else the grid, and shows the lines its edges lie on (`edge_lines`). Snapping off is no lines and no grid, but the frame still holds the element. The step of the grid (5, 10, 20, 40; `Settings.grid_step`, default 10) is a preference of the person kept in `settings.json`, not project data. |
| **One ffmpeg call per picture, picked by its timestamp, off the interface thread** (`encoders/ffmpeg.py` `frame_command`, `core/frames.py`, `gui/frame_loader.py`) | The picture of a title at an instant is what a chapter or a thumbnail is placed on, so it must be the right one, whatever the container: `-ss` alone is exact on mkv and mp4 but, measured on ffmpeg 6.1, lands 1 to 45 pictures off on MPEG-TS and writes nothing near the end. The command therefore seeks only to skip ahead (`-copyts -start_at_zero -ss T-5`, five seconds before the instant) and lets `select=gte(t\,T-0.0005)` take the first picture at or after it, on the real timestamps. That skip is exact only if it lands on a key frame, which a container without an index (MPEG-TS, M2TS, MPEG-PS) does not do: ffmpeg lands anywhere near it and the decoder gives nothing before the next key frame, so with key frames more than five seconds apart (libx264's default of 250 pictures is 10 s) about half of the instants would show the picture of the next key frame, up to five seconds late, and the last seconds of a file none. A second branch of the filter graph (`split`, `select=eq(n\,0)`, `showinfo`) therefore reports the time of the first picture that the decoder gave: if it is before the instant (or at it, within 2 ms) every picture up to the instant was seen and the choice is right on any container and at any picture rate, and if it is after it, or no picture came, `extract_frame` repeats the run with a margin four times larger (5, 20, 80 s, up to the whole file), all within the one 30 s limit; a lost report only costs those runs, never a wrong picture. On mkv and mp4 the first run is sure whenever the source has a picture in the five seconds before the instant; a key frame every 10 s on a transport stream costs a second run on half of the instants (measured on a 1080p file: 1.0 s instead of 0.3 s); the half millisecond absorbs the double that falls one ulp below the decimal text when the instant is exactly a picture (every 24th one of 24000/1001, in mp4) and is far under the distance between two pictures (41.7 ms at 23.976). Every instant the interface offers is first snapped to a picture in whole numbers (`core/frames.py`: 20000 ms becomes 20020 at 23.976, the last picture of a 60 s title is at 59934 ms), so the instant read is the one that was extracted and a good chapter start. One run per picture, no decoder kept open: a held key would queue seconds of work, so `FrameLoader` runs one extraction at a time in a `QThread` and keeps only the latest request (what it was extracting is killed), seeks are debounced (150 ms), nothing is asked while the preview is hidden, and the threads are joined when the application quits (`stop_all_jobs`). What is shown is the picture of the *source*: a title that is copied without re-encoding (REMUX) gets its chapters on the nearest key picture, which can differ from the one shown (the editor says so), and a frame-rate conversion can shift the key frame the encoder forces by one picture. |
| **Chapters detected by one ffmpeg pass, its findings read from the log, a chapter at the end of each interval** (`encoders/detection.py`, `core/chapter_detection.py`, `chapters_from_marks` in `core/chapters.py`) | Black pictures, silences and scene changes come from `blackdetect`, `silencedetect` and `scdet`. One `-filter_complex` with one chain per stream read and `-f null`: the file is demuxed once, only the streams that the method needs are decoded (a search for silences never touches the picture), `-progress` follows it and Cancel kills it. The detectors write what they find to the **log** at the info level (on ffmpeg 6.1: `[blackdetect @ 0x…] black_start:… black_end:… black_duration:…` once a black picture has ended, `[silencedetect @ 0x…] silence_start: …` then `silence_end: … | silence_duration: …`, `[scdet @ 0x…] lavfi.scd.score: …, lavfi.scd.time: …`), and that log is what is read: `run_process` offers every line of stderr to an optional `stderr_sink` first (called by the thread that drains the pipe; a line it keeps is left out of the 30 lines of tail that explain a failure), `run_detection` keeps those of the three filters, and `parse_log` turns them into intervals. The pass runs with `-v repeat+info`, so that ffmpeg never folds two equal lines into "Last message repeated" (the stderr tail and the progress on stdout are unchanged). The detectors apply their minimum duration (`d`) themselves, so the log only holds intervals that count. **The first design read the reports of `metadata` and `ametadata` (`file=report0.txt`) and lost data**: when the picture changes size, or the sound its layout or sample rate, in the middle of a file (a programme in 5.1 and its adverts in stereo, two recordings joined), ffmpeg rebuilds the whole filter graph, the new `metadata` filters open their file again in write mode and truncate it, and everything found before the change was gone, with a return code of 0 and a plausible, shorter list ("N chapters detected."). Reproduced on ffmpeg 6.1.1 with one H.264 stream going from 64x36 to 96x54 and one AC-3 stream going from 5.1 to stereo. Rejected: `file=-` (the report would share the standard output with `-progress pipe:1`) and `-reinit_filter 0` (an audio change then fails). The log is not truncated: the old graph is flushed (its detectors report the interval they had open, closed at their last picture or sound) and the new filters go on. **The name in front of a line depends on the version of ffmpeg.** Up to 8.0 the three filters log through their private context and the line carries the name of the filter (`[blackdetect @ 0x…]`); from 8.1 they log through their filter context, which a `-filter_complex` names `Parsed_<filter>_<place in the graph>` (`[Parsed_blackdetect_1 @ 0x…]`; a filter that the graph names itself is `<filter>@<name>`). The words after the bracket did not change (read in the upstream sources of n8.0, n8.1 and n9.0.2; not run on a real ffmpeg of 8.1 or later, none is installed here). `_LOG_LINE` reads the three forms and takes the filter from the name, and nothing else. The first version of the parser knew the old form only: on an ffmpeg of 8.1 or later it found nothing, with a return code of 0, and every method ended in "no break found" on a file full of them; the tests that ran on ffmpeg 6.1 could not see it, and the CI runs the real-ffmpeg tests on that ffmpeg only, so the `ffmpeg_8_1_log` fixture of `tests/conftest.py` renames the lines of the real ffmpeg on their way to the parser. The place in the graph is not used to tie a line to one of two detections of the same kind (a rebuilt graph numbers its filters as the old one did, and ffmpeg up to 8.0 writes no instance at all): `detection_command` refuses a second detection of a kind in a pass. Nor does its address (`[name @ 0x…]`) tell the instances apart: ffmpeg frees the old filter and the allocator may hand its address to the new one (the log of 2 passes in 40, run side by side on a loaded machine, has one `blackdetect` address for both graphs), and a first join that wanted two addresses left a chapter in the middle of a break in 4 of 24 parallel runs of the real-clip tests. A black picture or a silence that straddles the change is logged in two parts, closed by the old filter and opened by the new one, so `parse_log` joins by the times alone: an interval that starts at most one second (`_JUNCTION_S`) after the end of the one before continues it (measured: black pictures 0.035 to 0.04 s apart, 0.16 s when it was the sound that changed; silences touch, the new one starting up to 0.02 s early). The price: two black pictures or two silences less than a second apart that a filter wrote itself are one too, and the chapter goes where the second ends (the least gap of the interface is 30 s). **Two limits remain**, written in both guides: a scene cut at the very picture where the size changes is not seen by `scdet`, and a black picture or a silence that the change cuts into two parts that are both shorter than the minimum duration is not seen (each filter drops its part). An interval still open at the end of the file, which the reports left without an end, is now closed by the log (at the last picture or the end of the sound); `Interval.end_s` stays optional for a build that would not flush, and the tail rule of `chapters_from_marks` drops that chapter (the last one is never shorter than the gap, and the least gap of the interface is 30 s). The only files written are the two of the clock alignment below, in a temporary folder (`bdstyler-detect-*`) that is also ffmpeg's working folder, under bare names (`start.txt`, `alone.txt`): no path enters the command but that of the source, and a pass that does not align makes no folder. A chapter goes at the **end** of a black picture or a silence (the programme starts again when it stops), at the cut for a scene change, at the end of the overlap for "black and silence". The times are on the **clock of the video alone** (that of the preview of the title, and of a pass that reads the picture only): ffmpeg starts the clock of an MPEG-TS at the earliest first time stamp of the streams that the command maps, so a pass that listened counted from the sound and put a silence at another instant than a black picture when the two start apart (measured on ffmpeg 6.1: a capture whose video starts 0.5 s after its audio gave the end of a silence at 6.005 s alone and 5.48 s on the picture clock, and a TS that ffmpeg wrote with both streams starting together still gave 6.005 s against 6.0 s). A pass that reads a sound therefore adds a second output that stream-copies the first video packet (`-c:v copy -copyinkf -frames:v 1 -f framecrc start.txt`: no decoding, from the first packet and not the first key frame, as the clock of a TS starts there), then `run_detection` runs a second, tiny ffmpeg that reads the video alone and writes the same packet to `alone.txt`; the difference of the two times (the presentation time, else the decoding time, in the time base of the stream) is taken off every interval of the pass, an interval that ends before the first picture is dropped and a start before it is 0. `-copyts` was tried and rejected: it loses precision (the log prints six significant digits of a time that then carries the time stamps of the file) and turns off ffmpeg's correction of timestamp discontinuities, so a joined capture gave a black at 505 s instead of 14 s. A pass for black pictures or scene changes reads the picture alone, so it is not moved, runs no second ffmpeg and makes no temporary folder (a Silences pass: about 0.15 s more on a 60 s 1080p file, the copy decodes nothing). `DetectionRequest.picture_stream` carries the video stream whatever the method. In Matroska and MP4 the clock starts at the start of the container for every method and for the preview, which agree with each other; a video that starts later than the sound there is counted from the container start. The times are rounded down to the millisecond (with a hair of slack for the float error), and ffmpeg's log prints six significant digits, i.e. 10 ms from 1000 s, harmless against a minimum gap of 30 s. `chapters_from_marks` merges them: the first of a group wins, the last chapter is never shorter than the gap (the length counted is the picture's, which the sound can outlast), and past 999 chapters (what authoring tools commonly allow; about 13,000 characters of the encoder's command line, which Windows limits to 32,767) the gap is raised, by bisection, instead of the end of the film being cut off. The detected list **replaces** the title's, in one undo step, like "Chapter every N minutes" and "Use the file's chapters" (merging was not asked for). The pass runs in a modal task (`run_task`) whose worker touches neither the model nor a widget and hands back a list: the document stays the only one to change the project, and Cancel or a failure changes nothing. The picture is reduced to 320 pixels wide before the video detectors so that a threshold means the same at every size, not for speed (measured up to a third slower on a 1080p and a 4K file). The levels **Low** and **High** are starting points checked only on generated clips; the chosen sensitivity is one table (`_LEVELS`). Nothing is stored in the project, nothing on the disc changes. |
| **Tables re-read after their signal, never during it** (`QTimer.singleShot(0, …)`) | Rebuilding a `QTableWidget` inside its own `itemChanged` destroys the item still being edited: re-reading the model is deferred by one turn of the event loop. |
| **Guides: an overlay of the view, one command per change, their own signal** (`gui/guide_ops.py`, `gui/commands.py` `SetGuidesCommand`, `gui/document.py`, `gui/menu_editor/guides.py`, `rulers.py`, `view.py`, `scene.py`, `overlay.py`) | **Data and commands.** The guides of a menu are changed only through `guide_ops` (add, move, remove, clear: positions are whole numbers; a call that would change nothing, because the index is wrong, the place is taken or it is the same place, returns `False` and pushes nothing), each one a `SetGuidesCommand` that swaps the whole list, so that one gesture is one undo step. **`ProjectDocument.apply_guides` emits `guidesChanged(menu_id)` and nothing else**: not `menuChanged`, which wakes the size gauge (a new plan of the disc and its size), the properties and title panels, the side panel, the layers list and the scene (every item synchronized again), for a change that can alter nothing on the disc. The scene listens to repaint, the window to refresh "Clear guides"; the recovery copy follows the undo stack, not the signals, so it is written all the same. A test pins that a guide step wakes none of the rest (`tests/gui/editor/test_guide_ops.py`, `TestWhatItWakes`, `TestTheWindowIsNotWoken`). **The rulers are widgets of the view, not items of the scene.** `setViewportMargins` makes the viewport smaller (20 pixels at the top and the left) so that nothing covers the menu and the scrollbars keep their place; a `Ruler` is placed along `viewport().geometry()` and reads `viewportTransform()` at each paint, so it follows the zoom, the scrolling and the size of the scene (the view tells it). The viewport is the rulers' *sibling*, not an ancestor, so a position over a ruler is mapped through the view and the viewport's own position taken off (`mapTo(viewport)` is refused by Qt). Changing the margins sends the view no resize event: `set_rulers_visible` fits the menu again itself when the view fits. **The gestures are the view's.** A ruler forwards its mouse events to the view's `GuideEditor`, which works in viewport pixels; the view hands it its own press, move and release as well (a guide is moved on the canvas), before the scene sees them, so a press that takes a guide never reaches an element. A guide is taken when the mouse goes down within `GRAB_PX` = 3 pixels of the **screen** (the same at every zoom), the nearest of them, one beyond the frame never; a resize handle of an element (an item whose parent is an `ElementItem`) keeps the mouse where a guide crosses it. The guide follows the mouse as a `GuidePreview` that the scene draws (the guide being moved is left out where it was); the project changes once, at the release, and where nothing can be made (over a ruler, off the view, off the menu) the guide being moved is removed and none is made. The place is the grid's (`snap_grid()`) when snapping is on, else the pixel under the mouse; the position is written beside the guide. `finish` checks that the guide at the index it grabbed is still that guide: Undo is a shortcut away from a mouse that is down. Escape and the rulers going away end a gesture without a step. **Drawn on the screen only.** `MenuScene.drawForeground` draws the guides (one device pixel, cosmetic, no anti-aliasing, over the elements, under the pink lines) when `show_guides and not simulation`; nothing in `painting.py`, `menu_raster.py` or `raster/menus.py` reads them. **The rulers and the guides are one switch** (`show_guides`): hidden rulers mean guides that are neither drawn nor handled and that do not attract (`menu_lines` takes them when shown), so a guide is never at work out of sight. The simulation hides the rulers (and cancels a gesture) and gives them back with it (`simulationChanged`), the choice staying in `ViewSettings.rulers`, which is not saved in the settings file (they start hidden, like the grid). The rulers take the colors of the side panels (`gui/design/tokens.py`), lighter along the menu, and the mark of the mouse takes the main color. |
| **Recovery copies beside the project, never over it** (`core/recovery.py`) | An autosave that writes the project file decides in the user's place and destroys the last state they chose to keep. The copy goes to the configuration folder, named after its session, its paths written in full (it is not next to the files of the project); opening it gives back a project marked as modified, and saving stays a decision. |
| **A lock per session tells the dead from the living** (`QLockFile`, `gui/recovery.py`) | A copy on disk belongs either to a BDStyler that still runs (two windows are allowed) or to one that died. Qt's lock knows whether the process that took it is alive, on each system: a copy whose lock can be taken is orphaned. No age rule (`setStaleLockTime(0)`): a session lasts for hours. The lock is held by the interface, the files are read and written by `core/`, without Qt. |
| **The journal through `logging`, started by the entry point only** (`core/logs.py`) | The lower layers log with `logging.getLogger(__name__)` and know nothing of the file; the package gives itself a handler that drops everything, so a library user or the command line gets no file and no noise. The handler never raises and never writes to the error output: two BDStyler share the file, and Windows then refuses to rename it. A megabyte and three older files bound it. |
| **Unexpected errors told from the event loop, once each** (`gui/crash.py`) | A dialog opened inside the handler that raised would run a nested event loop in the middle of a paint or of a drop; a defect that comes back at each repaint would open it without end. The hook only logs and emits a queued signal — which also brings the errors of the threads to the interface thread —, and the same error (same last frame, same message) is shown once. The report is a text the user copies: nothing is sent. |
| **One door to the browser and the file manager** (`gui/links.py`) | Every page or folder BDStyler opens goes through `open_url` and `open_folder`: the tests close them (a fixture records what would have been opened) so that no test opens a browser, and what the application may hand to the system is listed in one place. |

## 4. Flow of a change

```text
mouse or a panel ─▶ operations.* ─▶ undo_stack.push(Command)
                                      └▶ Command.redo()
                                           └▶ ProjectDocument.apply_*()   ← the only mutation of the model
                                                └▶ signal (elementChanged, menuChanged…)
                                                     ├▶ MenuScene   : item.sync_from_model()
                                                     ├▶ Properties  : refresh() without rebuilding
                                                     └▶ Sidebar     : lists rebuilt, thumbnails redrawn shortly after
```

What happens when a button is deleted (`RemoveElementsCommand`): the navigation neighbors that targeted it
are cleared, the default button is reset; `undo` restores everything exactly.

## 5. Compilation (✅ end-to-end pipeline, from the interface, subtitles included, video copy experimental)

```text
Project ─▶ validate_project ─▶ compile_project ─▶ DiscPlan (BD numbers, targets)               ✅
   ├─ analysis    : ffprobe → MediaInfo → bdmv.compliance (verdict per stream)              ✅
   │                (compliant AC-3 copied; a DTS copied or a lossless sound kept as LPCM if its
   │                 track asks; a compliant video copied if its title asks: experimental)
   ├─ menus       : gui.menu_raster (background + 3 states/button → PNG)                    ✅
   │                (the ≤ 255-color palette of each menu chosen by bdmv/menu_palette.py,
   │                 flat areas exact; the IG stream is made by bdmvkit)
   │                (the pop-up menu of a title: a transparent picture for its background; all
   │                 of it coded by bdmv/popup_stream.py before the movies are encoded)
   ├─ titles      : ffmpeg → H.264 High@4.1 + AC-3, DTS or LPCM → .m2ts (+ chapters)        ✅ bdmvkit's command,
   │                (encoders/ffmpeg.py: -progress, immediate stop; share ∝ duration)          run by us
   │                (CRF 19 or 17, or the average rate that fits the disc, as bdmvkit.plan)
   │                (an interlaced source deinterlaced first, bwdif: bdmv/video_chain.py;
   │                 or its fields kept or built as 1080i, experimental: bdmv/field_coding.py;
   │                 one picture in N for an exact multiple of the rate: bdmv/rate_conversion.py)
   │                (or -c:v copy, the clip then judged picture by picture: bdmv/video_copy.py)
   ├─ subtitles   : SRT / video's text → screens → images (Qt) → PGS (bdmv/pgs.py)           ✅
   │                (produced before writing, in the worker thread; the video's PGS extracted and
   │                written again by bdmv/pgs.py while the disc is written)
   │                DVD / DVB pictures → ffmpeg sub2video (PNG files) → palette of each display →
   │                PGS (core/bitmap_subtitles.py, bdmv/pgs_bitmap.py; experimental, since 1.5.0)
   └─ BdmvWriter  : index.bdmv · MovieObject.bdmv · MPLS · CLPI · BACKUP/ · CERTIFICATE/    ✅ bdmvkit
                       ├─▶ bdmv/ats.py : ATS rewritten from the PCRs (each .m2ts)           ✅
                       ├─▶ bdmv/popup.py : the clips of the pop-up menus added, and named   ✅
                       │                   by the PlayLists of their movies (experimental)
                       └─▶ IsoBackend  : UDF 2.50 image + manifest + read-back              ✅ udfkit
```

`core/pipeline.py` orchestrates it all; it is what the "Compile disc" dialog uses:

```python
writer, iso = default_writer(), default_iso_backend()
assessment = assess(project, writer=writer, iso_backend=iso)  # burnable? what is missing? (instant)
settings = CompileSettings(disc_dir, iso_path, draft=False)
check_outputs(settings)  # outputs free?
bound = assessment.bound(draft=settings.draft)  # most room the disc may take, so encoded
check_space(settings, bound)  # room enough? (warnings)
video_outlook(assessment.plan, assessment.video_rates)  # how the movies will be encoded
size_outlook(bound, assessment.plan)  # does the disc chosen hold it?
usage = disc_usage(project, writer=writer)  # the gauge: the bound of assess, no file checks
usage_lines(usage)  # its words: size, encoding, what fitting would give, floor, caution
job = prepare(  # interface thread: plan + images (Qt)
    project, settings, render_assets=render_menu_assets, writer=writer, iso_backend=iso
)
report = execute(job, progress=..., cancel=...)  # worker thread: disc, ATS, ISO
report.outcome, report.message, report.disc_dir, report.iso  # SUCCEEDED / CANCELLED / FAILED
```

`disc_usage` is the light form of `assess` for the size gauge of the main window, asked after every
edit: the plan, then the writer's own arithmetic, with no tool, video or picture looked at, and no error
for a project that cannot be compiled yet (`DiscUsage.problem` says why). Its level (`UsageLevel`: unknown,
incomplete, fits, tight, may exceed, exceeds) follows from the bound and the room of the disc; `tight`,
above 90 % of the room, is the one that carries the caution (`capacity_caution`, which the size line of the
dialog uses too) that no disc filled close to its capacity has been burned.

Overall progress: 90 % for the folder (80 % of it for encoding the movies, in proportion to their durations,
then writing by `bdmvkit` and fixing the ATS), 10 % for the ISO image. A copy of a video that is refused once its
clip is examined brings an encoding that these shares did not hold, ten times the cost of the copy: `_ClipsBar`
(`bdmv/bdmvkit_writer.py`) then shares what is left of the writer's bar again, from where it is (never back),
between what is left to do, the writing and the ATS keeping the cost they had, so the clips end past the 80 % and
the bar moves through that encoding (it stood at 80 % in 1.4.2 and before, and in 2.0.0b1, when every movie
of the disc was copied). The package's pipeline was validated end to end with independent software judges (SPIKE_BDMVKIT
§12). **On a player**, a single model has so far shown and navigated the menus, despite an IG stream
without DTS (QUALIFICATION §5); nothing is proven for the others (SPIKE_BDMVKIT §7).

## 6. Differences from the original specification (details in BLURAY_MENUS §3)

| Specification | Finding | Consequence |
| --- | --- | --- |
| `genisoimage` / `mkisofs` → **UDF 2.50** | `genisoimage` writes UDF **1.02** in a Joliet bridge | `IsoBackend` interface; **`udfkit` chosen** (spike: UDF 2.50 + metadata, read back by libbluray and Windows); `genisoimage` = fallback flagged "not compliant" |
| tsMuxeR → `.m2ts`, `.mpls`, `.clpi` | True, **without menus**; repository **archived** | Reserved for titles; not to become a structural dependency |
| `index.bdmv` / `MovieObject.bdmv` through "libbluray" | libbluray **reads**, it does not write | Native writing or `bdmvkit`; libbluray serves as a test oracle |
| tsMuxeR meta with `text-align` | Undocumented | Removed from the planned templates |
| Frame rates 25 / 29.97 "compliant" | On BD, they are coded as 1080i (25p / 29.97p not native) | Handled by `bdmv/compliance.py` (25p and 29.97p in 1080: "to convert") |
| `src/gui/`… tree | `src/bdstyler/gui/`… | See §2 |

## 7. Quality and tests

* `pytest`: **26502 tests** without a display, **58 of them slow** (`--run-slow`) — models (and the
  bounds of what they hold; the outlines of every shape, upright and at each quarter turn: filling its
  box, clockwise, the stroke inside; turned by any other angle: the same points, turned), serialization
  (pinpointed errors, tuples, numbers out of all proportion
  refused), project I/O, automatic navigation, undo commands, scene, **real mouse
  interactions** (moving and resizing by handle through `QTest`), simulation (the player on its own:
  menus, chapters, end actions, the tracks after a button, Top Menu, slots; then in the window: the movie
  drawn over the menu, the keys of the remote, a change of the project, a disc that cannot be made), main
  window driven end to end,
  and for the disc: plan (numbering, shifted chapters, hidden buttons, warnings, JSON), ATS (synthetic
  streams, wrap-around modulo 2³⁰, cancellation then resumption), *simulated* `bdmvkit` adapter (what it asks
  of the library, errors, cancellation, cleanup), the subtitle choice of the menus kept by the disc (the
  commands of the real `bdmvkit` completed and the PlayList copies, run and read back; the judge that runs
  them), ISO image with the real `udfkit` (its manifest
  identical to `udfkit`'s byte for byte, progress and cancellation while it is read back, a damaged file or
  structure named), rasterization (with Qt, and without it for Android: the same pictures), the
  inventory of the licenses of the APK (zips made like those of Chaquopy, gaps), consistency of the extras (`pyproject.toml` ↔ `requirements-disc.txt`); for analysis: translation of
  recorded ffprobe replies ("N/A" fields, levels, cover image), ffprobe errors and timeouts, compliance rules
  (one per case), import and re-analysis in the interface (a single undo step), and a real MKV made by
  ffmpeg then analyzed.
  For compilation: the process launcher with **real processes** (line order, UTF-8, saturated error pipe, no
  shell, stop on cancellation even without output, `kill` after the grace period), reading `-progress` and
  real ffmpeg encodes (a one-hour 1080p encode stopped in less than a second), the writer's encoding command —
  **compared with that of the real `encode_clip`** —, chapters checked again against the measured video,
  orchestration (sequence, shares of progress, cleanup that never touches a foreign file, even in folders
  marked read-only), free space and disc size (the writer's bound **compared with the settings of the real
  `bdmvkit`**, the room of a folder with an image written by the real `udfkit`), the encodings (high quality
  and the video fitted to the disc: their commands **compared with `encode_clip`'s**, the fitted rates
  **with `bdmvkit.plan`'s**, the floor warning, a draft that ignores them) and the "Compile" dialog with a
  real `QThread` (settings, disc and encoding chosen then undone from the main window, checks,
  cancellation, Esc, program failure, refusal to quit). For the size gauge: `disc_usage` against
  `assess` for the same project — the real writer, both discs, the three encodings, titles of several
  lengths, one not analyzed —, its sentences against those of the dialog, every level at its boundaries,
  the caution and no claim of safety, and only the plan and the arithmetic of the writer called; the
  widget alone (text, bar hatched or solid in light and dark colors, tooltip, menu and its check marks,
  one request per choice, width that no text changes in each language, lock), then in the window (the one
  gauge, in the toolbar before "Compile" and "Burn"; one computation after ten signals, a choice that is
  one undo step, undo and redo followed, locked while the dialog is shown or compiles) with the room of
  its bars (nothing squeezed at any width in any language, the selection and the pointer that leave the
  status bar and come back with the room, a status tip that moves nothing, the keys of the simulation
  whole at 1280 and 1366 px in every language, a window narrowed or widened while a message is shown, the
  room that a bar keeps for a message checked against what it paints); the choice tables of `core/disc_choices.py` against the dialog, the undo texts and the
  Android editor; the frame rate row of the dialog (`tests/gui/test_compile_dialog_rate.py`: its list, the
  suggestion for videos at 25, 50, 60 and 100 fps and for the rate of most of the length, a rate a disc
  cannot have shown and refused with the real writer's sentence, everything locked from the start of the
  compilation, the minimum width in five languages, one undo step in both languages) and the Information
  page of the File view. For burning: the engine on **a drive in memory
  that keeps the rules of a BD-R** — a disc written, closed, finalized and read back; a drive whose buffer
  is full, a sector that cannot be written or read, one that reads back differently, a closing answered
  "done" and not recorded, a write never answered, a disc to load again, a stop at each stage —, **and
  those of a BD-RE** — a new one formatted (a format refused, a drive without quick certification, with or
  without its insisting on one, a stop during it), one that holds data written over only once agreed, the
  name of what it holds —, and on **the recorded answers of the real drive** (a blank BD-R and one that
  BDStyler closed, a new BD-RE and a burned one: `tests/burn/data/`);
  each command and each answer of the drives, byte by byte; the structures of Windows and Linux, their
  sizes and offsets checked on every system, and their calls on a stand-in for the system; the request not
  to sleep of Linux with a real pipe and real programs (it ends with the burn, and with a BDStyler that is
  killed); `hdiutil` followed as a stand-in, its progress, its failures, its stop; the "Burn the disc"
  dialog with a real worker thread and a real look at the drive (a disc put in, a drive unplugged, the burn
  asked before the compilation, another disc from the same dialog, closing while it burns, a defect that is
  reported and not frozen, the room given to what appears) — **no test reaches a real drive**: the doors to
  the drives of each system are shut for every test, and one that reached a door fails. For the tool of the
  system: the tool found on each system (Windows, the Linux desktops in their order, macOS), its command,
  the environment without the folders of a packaged BDStyler, the start with stand-ins — **no test opens a
  real burning tool**, a fixture makes one that tried fail —, the script of macOS **run by a real shell**
  with a stand-in for `hdiutil` and a file name full of quotes (POSIX), a real program started detached, the
  questions and refusals of the interface, the button and the box of the "Compile" dialog, the entry of the
  File view. The command line: its commands, their exit codes, a burn on a simulated drive and its
  stop, Ctrl+C once then twice (a real `SIGINT`), help without French in each language, a real disc compiled
  through `bdstyler-cli` then accepted by `inspect`; the build script's spec file run with stand-ins for
  PyInstaller, and its check of `bdstyler-cli` against the real one.
  For subtitles: SRT reading (timing variants, encodings, styles, `{\anN}`, skipped blocks), merging of
  overlaps, guessed languages, plan (sources, numbering, track at start, button traps, rule shared with the
  panel), PGS encoder read back by `bdmvkit.pgs` (palette, cropping, ranges, compositions, split segments), Qt
  rendering (placement, styles, line wrapping, **worker thread identical byte for byte**, and, with the
  menus, **letters in gray on Qt's real Windows platform**, drawn in a separate process), production during
  compilation (one extraction per file, cancellation, broken rendering refused), writer command **compared
  with `encode_clip(sups=…)`**, real extraction of an SRT track and of an ASS track by ffmpeg, "Title" panel.
  Since the "offscreen" platform has no fonts, `tests/conftest.py` loads a real one (Arial, DejaVu Sans…).
  For the finishing touches: preferences (location per system, tolerant reading, atomic writing, write
  failure), ffmpeg folder in the PATH (placed, replaced, removed without touching the user's PATH), tools
  (`bin` subfolder, version and libx264, program that does not start, real ffmpeg), movable projects (project
  moved alone, with its videos, with a sibling folder, coming from another system, old schemas migrated;
  search by name
  that prefers the same parent folders), missing video refused before encoding, "Preferences" dialog, recent
  projects, files found again on opening, icon, Qt buttons in French. The tests that compile the sample
  project give it real files (`sample_media`).
  For the standalone application: `package` extra ↔ `requirements-package.txt` (hashes, platform markers,
  **all declared dependencies present**, since the installation uses `--no-deps`), `.ico` file read back by
  Qt, self-test (complete installation, missing module named, translations, missing icon or image format,
  broken window, `--self-test` dispatch, and the `DISC_MODULES` list compared with the `import_module` calls
  in `src/`), PyInstaller arguments, version resource **read back by PyInstaller**, licenses copied and gaps
  reported, checks of the folder, running the self-test (the real `python -m bdstyler --self-test`, missing
  program, refused by Windows, silent, without a report), damaged installation spotted before building,
  bundled catalogs and languages reported by the self-test, "read-only" folders from a previous build
  deleted; layout of the application on each system (folder, macOS bundle), `.icns` icon, `Info.plist`
  (its languages, the project and template files it declares and opens) and signature, licenses of Qt and of the Linux system libraries, native Qt platform of each system, display
  of Linux, `--installed` and `--judge`. For the packages: names, architecture, zip and tar contents,
  definitions of the Inno Setup script and the files it associates, `hdiutil` commands (tried again when
  busy), tree and `control` file of the Debian package, menu entry and types of the project and template
  files.
  For the templates, **in each of their variants**: valid as it is (only the videos missing, elements
  inside the menu, every button reachable), wired to its slots, saved and read back, then **compiled into a
  plan** once its videos are chosen; the variants of a template keep its content and change its colors,
  chosen on the New page of the File view; slots
  filled in the natural order of the names, chapters spread for the chapter buttons (never in place of
  real ones), removal of the empty slots (episode chains, disc startup, thumbnails, default button, a
  single undo step), File view, side panel, "Title" panel and messages, in French and in English.
  For the palette: every field that holds a color found, a color replaced everywhere with its opacities,
  the variants applied to a project (one painted by hand keeping its color), recorded by the templates and
  found again for a project of an earlier release; the dialog (colors, variants, preview, reset, long
  descriptions shown whole) and one undo step.
  For the templates of the user: what a template keeps of a project, written and read back with its files,
  and **refused** when it is not one (another ZIP, a foreign or oversized entry, a path outside, a
  compression BDStyler does not write, a "music" that is not a sound, a later format); import (twice, a
  name already taken), export, renaming and deletion, which leaves the projects their files; the dialogs
  and the File view, and a template file dropped on the window or given at startup.
  For the window (`tests/gui/test_window.py`): **every command within reach** of a control or of a right
  click (but a few run otherwise, listed by the test), the icons, shortcuts without a menu bar and the menu
  bar of macOS, an access key of its own for the File button in each language, the File view over the
  project (templates and their variants, recent projects, the information and help pages), the panels
  around the menu and their right clicks, the title bar and the status bar, the search of commands, the
  main color (each one kept readable, chosen in the list of the "View" button or in the Preferences, kept
  for the next start), the light mode (`test_appearance.py`: the colors of the two modes and their contrasts,
  the choice kept, every icon drawn again, the mode of the system followed), a dialog whose rows the style leaves whole, the toolbar giving up its labels as the
  window narrows, the layout kept and a first window no larger than the screen. The File view also has
  tests of its own (`test_file_view.py`), as do the canvas of the menu (`test_menu_canvas.py`) and the
  Preferences (`test_preferences.py`: the title bar, offered on Windows only, among them).
  For the palette of a menu: at most 254 colors, all taken from the pictures, flat areas and a faint fill
  exact, a rare shade far from the others kept, transparent pixels untouched, independent of the order of
  the pictures, then **judged by `bdmvkit.igs.quantize`**, which must keep every color as it is (and,
  without it, drops a faint fill and lets light through an opaque one); the palette that `bdmvkit` then
  writes ends at entry 254, where a 255th color would take entry 255, which the format keeps
  transparent; the rasterized buttons of a template's menu fit, their fill unchanged.
  For the judges of a disc (`diagnostics/`): HDMV instructions, CRCs (with their check values), PTS, PMT and
  RLE codes read back field by field, then index, MovieObject and MPLS files built by hand; a coherent disc
  described by hand passes every check, then **each fault slipped into it is found and named** (a jump, a
  chapter, a button's place or neighbors, a stream setting, an EP table, arrival times, a palette that
  defines the entry kept transparent, a `BACKUP` copy…); UDF images of the real `udfkit`, damaged on
  purpose, then sound ones that a judge must not call damaged (file data that starts like an anchor, a third
  anchor where the standard puts it, two anchors wherever they are); buttons decoded from a hand-made IG
  stream (fragments, palette updates, colors of the studio range); the expectations of the sample project;
  and the independence of the judges, which load neither Qt, nor `bdmvkit`, `udfkit` or the writer. The
  diagnosis built on them (`core/diagnosis.py`): ffprobe's answers with and without libbluray (copied from
  the real one), a folder compared with a project or not, an image, the progress and the stop, the report in
  words; then its dialog (a real worker thread, the File view, the button of a successful compilation) and
  `inspect`.
  For translations: reading `.po` files (errors located at their line), compiled catalog read back by
  `gettext`, plurals (the catalog's English rule, the source's French rule), fuzzy, empty or obsolete entries
  ignored, choice of language, extraction (non-literal calls reported) and merging, the repository's catalogs
  **up to date and complete**, and the interface **walked through in each language** (English, German,
  Spanish, Italian: the window and its parts, forms of each element, "Title" panel, File view,
  templates (those of the user and their dialogs too), color palette, Preferences,
  "Compile", "Burn", "Diagnose a disc"): no leftover French,
  access keys that differ in each menu, numbers, sizes and lists written the way of the language.
  For the video copy: the H.264 reader (bits, emulation prevention, SPS with its VUI and HRD, slice
  headers, field pictures) on synthetic streams and on those of the real x264, the judge (each refusal on
  its own), the chapters moved onto key pictures, the copy in the plan and in the "Title" panel, and the
  writer that copies, examines, measures the room of a copy and re-encodes a refused one. **Widened in
  1.3.0** (#6): the table of what a copy accepts (`tests/bdmv/test_copy_rules.py`, each row against the
  analysis, the examination and the documents), the plan and the report for each format
  (`tests/bdmv/test_plan_copy.py`, `tests/core/test_media_import_copy.py`), the examination of the clip by
  row (`tests/bdmv/test_video_copy_formats.py`), and, with real x264 streams made for each row
  (`tests/integration/copy_support.py`), `tests/integration/test_video_copy_formats.py` (each format copied
  bit for bit, its codes read back from the disc, every other source falling back to an encode with its
  reason, the examination that refuses a copy, the 29.97 film that Matroska rounds) and
  `tests/integration/test_video_copy_sound.py` (a copied 1080i25 video with a kept sound and a sound brought
  to a level).
  For what protects the work and tells the errors: the journal (its lines, its rotation, a folder that
  cannot be made, a file that Windows refuses to rename, `faulthandler` given back as it was, and **a
  real hard crash** in a separate process, found in `crash.log`); the recovery copies (atomic writing,
  an unreadable copy left where it is) and their keeper (a copy only while there are unsaved changes,
  removed by saving, by a new project and by a normal close; **a session killed for real**, whose copy
  the next one finds, while the copy of a session that still runs is left alone; locks swept); the offer
  at startup (recover, later, delete, a copy that cannot be read); the reporter of unexpected errors (an
  exception raised in a slot and one raised in a thread reach the dialog on the interface thread, the
  same error once, Ctrl+C left alone); the Help commands — **no test opens a browser**, a fixture records
  what would have been opened —; a project dropped on the window or handed by the system
  (`QFileOpenEvent`); the forms of the page that "Report a problem…" opens, the links of the
  Markdown documents, file and heading, and the version, which the package, the README, this document
  and the changelog name alike; and the entry point itself: `main()` with and without a project, then **in a
  separate process, with an option of Qt before the project**. No test may open a modal dialog (the
  suite would wait for ever): the windows of these tests fail on any question they did not replace.
* **A project from a template and videos, and the links of templates** (`tests/core/test_quick_disc.py`,
  `tests/cli/test_templates_new.py`, `tests/cli/test_saved_settings.py`, `tests/core/test_template_links.py`,
  `tests/gui/test_user_templates_gui.py`): the references of menus, pictures and texts, the slots and their
  removal, each option of `new` and each refusal of it (nothing written), real videos analyzed where ffmpeg
  is there; the links written, read, applied, refused for another kind of file or a changed template, kept by
  a renaming and removed with the template; the sounds that are refused as a music.
* **The picture of a title** (chapter editor and thumbnail dialog): the arithmetic on its own (the snapped
  instants and the steps at 23.976, 25 and 29.97 pictures a second, the last picture, the cache within its
  budget), the ffmpeg command (every option, the seek margin, the half millisecond, a failing or silent
  ffmpeg, a stop that kills the process), then the widgets over **a fake extractor** that records what it
  is asked, so that no window test starts a process: one request per burst of keys, the latest instant wins,
  nothing asked while hidden, every state of the message that replaces the picture, the slider's keys. The
  editor is driven by its table, its keyboard and its buttons: the preview follows the selected row but never
  moves under a refresh, "Add here" and "Move here" are one undo step each, the ticks follow every change of
  the chapters; the thumbnail dialog is checked for typing that is never rewritten under the cursor, Enter,
  Cancel and the instants past the end, and in each window for one end-to-end choice with its undo. The
  **exactness** is checked with **the real ffmpeg** on clips whose every picture is different
  (`numbered_clip`, `reference_frames`): in mkv, mp4, MPEG-TS and m2ts, and in a transport stream that does
  not start at zero, an instant gives the first picture at or after it, and at 24000/1001 pictures a second
  every picture is found on its own time (where the instant is exactly that of a picture, the pitfall of
  the comparison in floating point); in the editor, a chapter added at picture *k* is extracted back as
  that picture. After each test, the fixtures of the interface also stop every extraction thread and fail
  if one is left running (a thread outliving its test would take a later one down with it), and flush the
  `DeferredDelete` events of the widgets told to `deleteLater`, which `processEvents` does not do.
* **Chapter detection** (chapter editor): the marks-to-chapters rules on their own (the first mark of a
  group, the tail rule, the cap by raising the gap checked against an exhaustive count on small cases, the
  input never modified), the command and the parser of the detectors against recorded logs and every odd
  case (the filters of a rebuilt graph taking over, an interval that a rebuild cut in two and its junction, a line
  of another filter or of a file's tags, a start with no end, NaN, a slack for the digits that ffmpeg prints at 7200 s),
  the sink of the log in `run_process` and `run_ffmpeg` (with a real Python process and a real ffmpeg), the job with a fake pass (progress, the stop asked
  during the last poll, errors), and the editor over a fake detection (`fake_detection`: one undo step,
  Cancel and every failure changing nothing, the editor leaving its title while the dialog is open, both
  windows) plus the real `run_task` with a stop through the dialog's Cancel button. The **real ffmpeg**
  runs on a generated clip (`breaks_clip`: black windows, silent stretches, cuts of the picture; in mkv,
  mp4, MPEG-TS, m2ts, a transport stream that starts at 10 s, which must give the marks of the one that
  starts at 0 to the millisecond, and captures whose sound or picture starts half a second after the other,
  where each method must give the same instant for the same black picture or silence): black and silent intervals, an interval still open at the end (closed by the log),
  clips that change in the middle (`rebuilt_clip`: one H.264 stream going from 64x36 to 96x54, one AC-3 stream going from 5.1 to stereo; every method must find what the
  log of ffmpeg holds, the intervals across the change joined: the tests fail on the reports of the first design), the
  chapters of each method and level, a stream that does not exist, Cancel, a filter missing, odd names of
  folders and files, and no temporary folder or ffmpeg process left (the `spawned` fixture keeps every
  process that is started and the tests check that each one has ended after a Cancel or a failure, in the
  pass and in the second run). The form is checked in the five languages at 310 pixels, its combos
  without elision, and a failure message with no space in it (a Windows or a network path, the text of a
  filter graph) leaves the width of the panel as it was: the label takes the width it is given, breaks the
  long words at invisible places (U+200B) and holds the whole text as its tooltip.
* **Menu effects** (schema 7): the fields on their own (defaults, round trip, limits, what a file that is wrong says:
  `tests/models/test_effect_fields.py`); the shapes turned by any angle, the box that a quarter turn fills and the strokes wider
  than their box (`tests/models/test_shapes.py`); the migration from schema 6, and from schemas 5 and 4 through it — the box of each
  quarter turn, the rotation that a rectangle or an ellipse loses, the shapes that the beta 2.0.0b3 wrote with
  their effects under number 6 and that stay as they are — the refusal of a later schema, and of these
  fields by the releases that know schemas 5 and 6, user templates of schemas 4, 5 and 6 read and of a later
  schema refused
  (`tests/core/test_schema_effects.py`); the quick arithmetic of the effects held to plain loops that take the pixels one by
  one — a mask spread, blurred, tinted, a picture faded, the bands of a gradient — and how far an element reaches
  (`tests/core/test_effects.py`);
  the two renderers held together on gradients, shadows, outlines and turned shapes, and **the menus of 1.2 and 1.3 drawn again,
  byte for byte, by both** — their quarter turns against their very drawing instructions, and effects that are off whatever their
  fields say (`tests/raster/test_menu_effects.py`, `tests/raster/test_box_strokes.py`, `tests/raster/test_canvas.py`,
  `tests/gui/test_menu_raster.py`); the lengths of the effects scaled with their menu to 1280 × 720 and back, the angles, the
  opacity and the colors kept, a 720 menu with every effect checked, planned and drawn alike by both renderers
  (`tests/core/test_menu_scaling.py`, `tests/raster/test_menu_effects_720.py`); the clipboard of version 1 read as it looked (`tests/gui/test_clipboard.py`); the inspector, one
  undo step per change (`tests/gui/test_properties_effects.py`), the scene (`tests/gui/editor/`), the placement by the extent
  (`tests/core/test_snapping.py`, `tests/gui/test_document_operations.py`, `tests/models/test_validation.py`), the palette that
  leaves alone the colors of effects that are off (`tests/core/test_palette.py`), the Android editor and its pictures
  (`tests/test_android_editor.py`, `tests/test_android_preview.py`), and the star and the word of the qualification disc
  (`tests/core/test_qualification.py`; at 720, their effects in proportion: `tests/core/test_qualification_720.py`).
* **Guides and groups** (schema 4): the fields on their own (defaults, round trip, the limits of a guide, what a file that is wrong
  says), the migration from schemas 1 to 3 and the refusal of a later one, user templates of schema 3 and of a later one, the pure logic of
  groups (members, copies with fresh ids, the stacking commands against an independent reading of what they always did, on
  every selection of five elements, hidden members that follow) and of snapping (the lines, the nearest within the tolerance and
  its tie-breaks, the grid as fallback, a brute-force search on random boxes), and the proof that none of it reaches the disc:
  a project with guides and groups gives the same plan and the same menu pictures, byte for byte, by both ways of drawing
  (`tests/raster/test_disc_ignores_guides_and_groups.py`); a schema 3 project and one of the current schema
  give the same `validate` report.
* **Deinterlacing of a title, the plan and the clip** (`tests/bdmv/test_plan_deinterlace.py`, `test_video_chain.py`, `test_writer_deinterlace.py`,
  `tests/integration/test_deinterlacing.py`): which titles are deinterlaced for each choice and each analysis (interlaced, progressive, not analysed, no
  video stream), per title, the notes (the comb announced only when the choice is off, a forced deinterlacing saying so, also for a title not analysed,
  the rate conversion next to it), the copy never together with it over every choice × analysis × encoding; the graph of the clip (the deinterlacer first, then the fit filter, the
  video stream of the file, nothing for a copy, only the graph changing); and **the real clip**: a 1920×1080 source whose fields are 20 ms apart, top or
  bottom first, has no comb on the disc by default and keeps it with the choice off, judged by `idet` (not by the `field_order` of the clip), with as many
  pictures as the source.
* **Rate conversion** (`tests/bdmv/test_rate_conversion.py`, `test_plan_rates.py`, `test_writer_rates.py`, `test_video_chain.py`, `tests/core/test_media_import.py`, `tests/encoders/test_ffprobe.py`, `tests/integration/test_rate_conversion.py`): the table for 12 source rates × the 3 discs (kind, number a second, one in how many, even or not, pictures to pick), its limits just inside and outside (0.2 %, 0.4 %, the spread of 1.5), the sentences for each kind and their translation in four languages, the pick only for a progressive video of a whole multiple, never for an interlaced or a copied one, the plan JSON with the field and the plan JSON without; the graph of the clip (`select` after the deinterlacer, before the fit filter, the only difference between two commands); the line of the report with the rate of the disc, the copy and the translation, and **the report agreeing with the plan over every rate × disc × scan × encoding**; the reading of `r_frame_rate` and `avg_frame_rate` of an interlaced stream; and **the real clips**: the pictures of a numbered source dropped or repeated as many as the table says (±2 in 10 s) with the steps the sentence names, every exact multiple with all steps equal in MKV, MP4 and TS (without the `select`, the five MKV multiples fail), the rate of the disc kept picture by picture, the SPS of the clip.
* **Real 1080i, experimental** (`tests/bdmv/test_plan_fields.py`, `test_field_coding_built.py`, `test_writer_fields.py`, `test_video_chain.py`,
  `test_rate_conversion.py`, `tests/core/test_media_import_built.py`, `tests/encoders/test_ffprobe.py`, `tests/integration/test_native_1080i.py`,
  `tests/integration/test_built_fields.py`): the built route is tested the same way (the disc × source matrix with the exact reasons, the 0.39 % and 0.41 %
  limits, the size, the colours and the order of no consequence, only the choice building, the invariant that a built title is never together with a copy, a
  deinterlacing or a picked picture, the report agreeing with the plan, the graph with the real `fit_filter` at the doubled rate, and real clips judged by
  ffprobe, `idet`, the SPS and the position of a bar in every field). The kept route: the conditions one by one and all together with their reasons (disc rate, analysis, order, size, rate, chroma,
  a disc left out), only the choice turning the fields on, the invariant over every choice × encoding × disc × scan × order × size (never with a
  deinterlacing or a copy), the report agreeing with the plan for each of them; the mapping of `field_order` (every value, unknown ones);
  the arguments of x264 with the real `bdmvkit` (the marker replaced at 25 and 29.97, top and bottom first, draft or not, at constant quality or a
  given rate, the graph without the deinterlacer, a copy untouched, an error at 23.976); and **the real clips**: a mixed disc (fields top first, bottom
  first, deinterlaced) read by ffprobe, `idet`, the SPS, the CLPI and the independent judges, a 29.97 disc, a high quality and a normal preset, the fallback.
* **The choice of deinterlacing in the interfaces** (`tests/core/test_video_choices.py`, `tests/gui/test_title_deinterlace.py`,
  `tests/gui/test_chapter_preview.py`, `tests/core/test_frames.py`, `tests/test_android_editor.py`, `tests/gui/test_android_parity.py`,
  `tests/test_android_editor_kotlin.py`): the table (every value once, in the order of the enumeration, each with a text and a hint, the
  import of the module in a process that has neither Qt nor bdmvkit), the combo of the panel (the title's choice shown, a change pushed once
  with its undo text, undone and redone, nothing pushed for the choice already made, the hint of each choice on the closed list and on its
  entries) in five languages, with the room it takes measured against the other choices of the group (`QFontMetrics`, never a width in pixels);
  the picture of the chapter editor deinterlaced as the encoding will deinterlace it (`deinterlace_for`, for every choice × analysis),
  following the choice and its undo and asking for no new picture when the choice changes none; on Android the field of the state, the
  operation, the wrong value refused, the file saved at the schema of the release, the list of choices in the order and the words of the desktop table in five languages
  (the same as the combo of the panel), the selector of the screen and its string in five languages.
* **The report and the qualification disc of the deinterlacing** (`tests/core/test_media_import.py`,
  `tests/bdmv/test_plan_deinterlace.py`, `tests/core/test_qualification.py`, `tests/integration/test_qualification_tool.py`): the line of the report for
  each choice × analysis (said whatever the verdict and the way the video is encoded, not for a title not analysed, translated in four languages), the
  copy refused for `ON` as the plan says, and the report agreeing with the plan over every choice × analysis × encoding; the third title of the
  qualification disc (built without an analysis or with one, deinterlaced by default, ending in the language menu where it has the last button,
  six buttons at most with the music), the checklist I between its markers; and, slow, the tool run for real with `--interlaced`: the source combed,
  its clip on the disc whole pictures (`idet`), a clip of the length asked, the other judges unchanged. With `--fields`: the same title with its fields kept
  on a disc at 25 (its choice, the three videos at 25, no rate converted, the button and the end action unchanged, a source that does not run at 25 or whose
  analysis is missing falling back with its reason), the checklist J between its markers, and, slow, the clip read back (`tt`, `idet`, MBAFF) with the tool
  refusing `--copy`, `--music` and `--interlaced` beside it.
* **The qualification disc of the rates** (`tests/core/test_qualification_cadence.py`, `tests/integration/test_qualification_cadence.py`): the project of
  the disc at 25 and at 29.97 (its rate, the two titles added at the end of "Langues (essais)", the one with `Deinterlace.FIELDS` and the other
  automatic, the end actions, six buttons at most, the plan with its pictures picked and its fields built, every other variant of the project
  identical with and without the option, the combinations refused), the checklist K between its markers, every row saying that it is not tried
  on a player yet, the measure of the bar positions (steps, stills, wraps, a sequence that goes back), and, slow, the tool run for real with
  `--cadence 25` and `--cadence 29.97`, **without `--draft`** (a draft run fails the "High 4.1" check of each of the four clips): the source at
  twice the rate, the four clips at the rate of the disc, the format declared by the index and the clip information, the dropped title whole
  and in pairs of equal positions, the built title top field first, MBAFF and a step at every field, and the options that the variant refuses.
* **The qualification disc of the copy, in each format** (#6, `tests/core/test_qualification_copy.py`, `test_qualification_copy_judges.py`,
  `tests/integration/test_qualification_copy.py`; the helpers of the first two are in `tests/core/qualification_copy_support.py`): the variants are
  the rows of the table of the copy (`bdmv/copy_rules.py`) — a row without a variant fails —, their names, their sizes and rates, the project of each
  (the bonus copied, the disc of the format and rate of its row, the menus converted as `--video-format 720` converts them, the plan that
  announces the copy in that format and refuses nothing), `copy_bonus=True` still the disc that it always was, each combination refused with
  the first option named; the options and their help; the checklist G between its markers, its nine rows, the first three those of every copy and
  each other row ending in "Not tried on a player yet", and the sheet of a disc that keeps G1 to G3 and its own row; every judge of the tool with
  the readers replaced by what they read (ffprobe, the SPS, the md5 of the pictures, what the index, the CLPI and the PlayLists declare, the
  plan and the steps of the writing); and, with ffmpeg, the bonus that the tool makes for each format and the judges on real clips — each
  judge refusing the clip of every other format and each way a copied bonus can be wrong (pixels flagged otherwise, whole pictures flagged
  interlaced instead of fields, a video encoded again) — and, with `--run-slow`, the whole tool in its short version for a 1080i disc, a 720p
  disc and the anamorphic one, read back, and run again with a row patched so that the writer re-encodes the bonus: the checks then fail.
  `tests/bdmv/test_copy_rules.py: TestTheDocuments` and `tests/bdmv/test_copy_guides.py` keep the documents (BLURAY_MENUS §8, this file, then the
  English user guide, the advanced guide, the reference and the README) to the table: no format named that the table has not, what has been played
  said for the one format that was, and none of the sentences that were true of the copy before 1.3.0.
* **The qualification disc at 1280×720** (#3, `tests/core/test_qualification_720.py`, `tests/integration/test_qualification_720.py`; the helpers that
  it shares with the tests of the rates are in `tests/core/qualification_support.py`): the project of the disc (720p, 50 pictures a second, the three menus at
  1280×720 and every button inside the frame, equal to the project of the 1080 disc converted by `apply_video_format`, the same titles,
  buttons and jumps, no conversion asked of the plan, the warning that the format is experimental and tried in part on a single player, at 50 fps), a 1080 disc that is
  the same with the option left out in every variant, the schema and the shape of the project file unchanged, the combinations refused
  with the words of each; the checklist L between its markers, its eight rows each ending in "Not tried on a player yet"; the pure parts of
  the tool (the options and what they refuse, the graph of the bar, the motion judge on positions made up: steady, a wrap, a movie of 25
  shown twice, a step back, a picture without a bar, the first picture that ffmpeg's constant rate shows twice; the size of the PGS
  compositions read from segments made up; each judge with the reader replaced by what it read, the format and the rate of each place
  that declares them, a 1080 declaration found); and, with ffmpeg, the judges on clips made the way the tool makes its own, each
  one shown to refuse the clip it is meant to find (a 1080 clip, a movie at 25, a 25 movie shown twice, a bar that is not there, a 1920×1080
  subtitle stream) and, slow, the whole tool run for real with `--video-format 720`, **without `--draft`**, and the options that it refuses.
* **Deinterlacing of a title** (schema 5, `tests/core/test_project_schema_5.py`, `tests/models/test_serialization.py`): the field on
  its own (each value written by value and read back, an unknown one reported with its place, a title without the key is `auto`), the
  migration from schema 4 (nothing changes, saved again at the current schema with the key), the refusal of a file and of a template
  of a later schema, a template written at the current schema that keeps no choice (its titles are empty slots, as for the encoding).
* **The AC-3 bit rate** (#7, `tests/bdmv/test_audio_chain.py`, `test_writer_audio.py`, `test_plan_media.py: TestAc3BitRate`,
  `tests/core/test_project_schema_5.py: TestTheAc3BitRate`, `tests/integration/test_audio_bit_rate.py`): the enumeration (its values, none above
  640 kb/s, each one accepted by `bdmvkit`), the bits a second of a track, the plan (a rate only on a converted AC-3: a copied track and an LPCM one refuse it),
  the writer (the command of a default disc recorded as text, the same command for `auto` and for the rate it stands for, one `-b:a:k` per
  track, the sizes and the video rate that follow the real rate) and, with ffmpeg, a disc written at 384 kb/s whose tracks are read back
  at 384 kb/s by `ffprobe` and by the coding of the program tables; `audio_chain` imported in a fresh interpreter without Qt.
* **The original sound of a track** (#7, `tests/bdmv/test_audio_decisions.py`, `test_plan_audio_keep.py`, `test_writer_audio_keep.py`,
  `tests/integration/test_audio_keep.py` and `audio_keep_support.py`, `tests/encoders/test_ffprobe.py`, `tests/core/test_project_schema_5.py: TestTheSoundOfATrack`):
  the rules of what an LPCM or a DTS track can be (every arrangement of channels, rate and depth, each refusal with its reason, the
  numbers of the bits a second, the rates and the profiles that `bdmvkit` takes, taken from `bdmvkit` and compared with it), the plan
  of every kind of source with and without the choice (and the default left as it was, warnings included), the command of the writer
  for each codec, the early check of a file that changed since its analysis, and, with ffmpeg, **every** supported combination written
  and read back by a reader of the LPCM packets of its own (the place of each channel and the header included), a DTS clip declared
  and re-typed by `bdmvkit`, the refusal of a wrong declaration, and the refusal of 7.1 at 24 bits checked against what ffmpeg really
  writes; the depth and the layout read by `ffprobe`; the field of the project file.
* **The sound of a track and the AC-3 bit rate, on screen** (#7, `tests/core/test_audio_choices.py`, `tests/gui/test_audio_mode_box.py`,
  `tests/gui/test_title_panel.py: TestSoundOfTheTrack`, `tests/gui/test_compile_dialog_audio.py`, `tests/core/test_media_import_audio.py`,
  `tests/core/test_pipeline.py: TestTheFloorWarningAndTheSoundThatIsKept`, `tests/test_android_editor.py`, `tests/test_android_editor_kotlin.py`): the table of the choices of the
  sound, its texts in five languages and the Android editor offering the same (the row of an audio track, in Kotlin, read against the editor: the keys, the list, the operation and its argument); the box under the audio table (disabled without a selection
  or for a track not burned, the reason of a refusal, one undo step, nothing pushed for the same choice or by a refresh); the audio table at the narrowest width of the panel, in each language (`tests/gui/test_title_panel.py: TestTheNarrowestPanel`, `tests/gui/test_track_table.py: TestTheRoomOfTheColumns`: no sideways scroll bar, "Track" keeps its room, the cells are short and their tooltips whole); the **Débit AC-3**
  row of the compile dialog (disabled outside setup, the size and the video rate of **Fitted to the disc** rechecked) and the File
  view's Information page; the import report saying what becomes of each track; the quality-floor warning naming what a kept sound takes.
* **The sound that a disc keeps, judged and qualified** (#7, `tests/diagnostics/test_audio_types.py`, `audio_types_support.py`,
  `tests/diagnostics/test_semantics.py: TestSoundTypes`, `test_expectations.py`, `tests/core/test_qualification_audio.py`,
  `tests/integration/test_audio_keep.py`, `tests/integration/test_qualification_audio.py`; the helpers that the three integration tests of the
  variants share are in `tests/integration/qualification_tools_support.py`): what a plan asks (nothing for a default
  disc, so that its report is the one it was; every track once a DTS or an LPCM is kept; the rate codes, with the core code of a DTS-HD
  above 48 kHz), the tables equal to those of `bdmvkit`, each place spoiled alone and named alone (coding type, attributes, PID, a missing
  or an extra track, a missing file), the second movie judged under its own number; a real disc read back by ffprobe, the three parsers, the
  judge (also on copies where one byte is changed in each place), libbluray and a comparison of the LPCM packets with the sound that
  ffmpeg decodes from the source; the qualification disc (`--keep-audio`: two more tracks kept, the checklist M, the options it refuses, the
  judges that listen to each of the six tones in its channel, and the encoder that ffmpeg may lack).
* **The look of the subtitles** (#10, `tests/core/test_subtitle_look.py`, `test_pipeline_subtitle_look.py`, `test_project_schema_6.py`, `test_subtitle_fonts.py`, `test_tracks_look.py`, `tests/test_subtitle_box.py`, `tests/raster/test_subtitle_look.py`, `test_subtitle_box.py`, `tests/bdmv/test_pgs_box.py`, `test_pgs_preview.py`, `test_plan_subtitle_look.py`, `tests/gui/test_compile_dialog_subtitles.py`, `test_compile_dialog_font.py`, `test_subtitle_preview.py`, `test_font_choice.py`, `test_toggle_box.py`, `test_subtitle_track_box.py`, `test_title_subtitle_look.py`, `tests/test_android_editor_subtitles.py`, `test_android_editor_font.py`, `tests/core/test_qualification_subtitles.py`, `test_qualification_subtitles_judge.py`, `test_qualification_subtitles_sheet.py`, `tests/integration/test_subtitle_look.py`, `test_qualification_subtitles.py`): the tables of the mapping (size, outline, margin, box, font, per track, 1080 and 720, the usual outline `size / 18` exactly, the directions of the outline), the default look (the style of every track is `SubtitleStyle()` and the bytes of the stream are those of a project whose settings are all spelt out), the schema 6 (a schema 5 file loads with the usual look, a file of 1.4 refuses one that holds a look, a template is written at 6), the two renderers against each other for the three outlines, the margins and the box, and nothing painted inside the title safe area for every size, format, margin, outline and renderer, the union of the rectangles of the box (against a set of pixels, with no darker band), the palette entry of the box and the decoder model (the pre-roll of a whole picture), the plan's warnings (the box once, a copied PGS track that keeps its look), the dialog and its undo steps, the preview, the list of fonts with a family that the machine lacks, the box of a track in the title panel and the phone's editor with its parity test; the qualification disc `--subtitle-look` (the project, the judge shown to pass the look and to fail the default one check by check, each threshold at both its sides, the options it refuses, the checklist O, the run of the whole tool for each margin and with the look taken out of the project), and a real short disc with a boxed track and a yellow one, read back from the clip and shown by ffmpeg's decoder.
* **The subtitle files, the offset, the forced flag and the styles of ASS** (#9, since 1.5.0: the readers `tests/test_subtitle_files.py`, `test_subtitle_ass.py`, `test_subtitle_ass_styles.py`, `test_subtitle_ass_layers.py` (the copy of a line on a lower layer is left out), `test_subtitle_ass_corpus.py` (the plain reading pinned by a digest of 37 documents), `test_subtitle_vtt.py` (a file with no empty line between its cues is read cue by cue), `test_subtitle_text_fuzz.py` (seeded garbage and 200,000-character lines: only `SubtitleError`, in linear time); the shift `tests/test_subtitle_shift.py`, `tests/bdmv/test_pgs_offset.py`, `test_writer_pgs_offset.py`, `tests/core/test_pipeline_subtitle_offset.py`, `test_bitmap_subtitle_offset.py`, `test_tracks_offset.py`; the flag `tests/bdmv/test_pgs_forced.py` with `pgs_flags_support.py` (a reader of the flag byte that shares nothing with the writer), `test_plan_subtitle_forced.py`, `tests/core/test_pipeline_subtitle_forced.py`, `test_tracks_forced.py`; the styles `tests/test_subtitle_layout.py` (place `None` against a literal copy of the old expressions), `tests/raster/test_subtitle_colors.py` and `test_subtitles.py: test_like_qt` (both renderers on colors and places), `tests/bdmv/test_plan_subtitle_styles.py`, `tests/core/test_pipeline_subtitle_styles.py`, `test_tracks_styles.py`; `tests/core/test_project_schema_6.py` for the three fields; the interfaces `tests/gui/test_title_subtitle_offset.py`, `test_title_subtitle_forced.py`, `test_title_subtitle_styles.py`, `test_title_subtitle_formats.py` (the width of the panel at its narrowest, proven to fail), `tests/gui/test_android_parity.py` and the Android tests; real ffmpeg and `bdmvkit`: `tests/integration/test_subtitle_offset.py`, `test_subtitle_forced.py`, `test_subtitle_styles.py`, `test_subtitle_formats_real.py` (the native readers against ffmpeg's conversion, and the `.vtt` it reads no cue of) and `test_subtitle_formats.py`, one real disc with an ASS file that keeps its styles, a WebVTT file, a delayed track and a forced track, read back colors, places, times and the flag byte; the qualification `tests/core/test_qualification_formats.py`, `test_qualification_formats_judge.py` (each check fails for its own defect with its limit on both sides, and a disc made without the options fails the checks of the colors, the places, the offset and the flag), `test_qualification_formats_sheet.py`, `qualification_formats_support.py`, `tests/integration/test_qualification_formats.py`).
* **The picture subtitles of a DVD or a DVB recording** (#8, since 1.5.0: `tests/bdmv/test_pgs_bitmap.py`, `test_pgs_bitmap_decode.py`, `test_subtitle_timing.py`, `test_subtitle_geometry.py`, `test_geometry_real.py`, `test_plan_bitmap.py`, `tests/encoders/test_sub2video.py`, `test_sub2video_real.py`, `bitmap_stream_support.py` (the factory of the test streams), `vobsub_support.py` (a VobSub written byte by byte, for the subpictures that have no stop command), `test_encoders_know_no_disc.py` (an encoder loads nothing of `bdmv`), `tests/core/test_bitmap_subtitles.py`, `test_pipeline_bitmap.py`, `test_media_import_subtitles.py`, `tests/gui/test_title_subtitles.py`, `test_title_subtitle_look.py`, `test_window.py`, `tests/test_android_editor_subtitles.py`, `tests/integration/test_bitmap_subtitles.py` and `test_required_tools.py`): the palette (exact up to its limit, a median cut above it, never more than 254 entries plus the transparent one and never id 255, the same bytes whatever the hash seed, straight alpha kept, one palette for each display, a picture of more than 65,519 coded bytes split into bounded segments, the pre-roll of the decoder model under the gap between two compositions) read back by `bdmvkit.pgs` and by ffmpeg's own PGS decoder; the normalization of the times (each rule alone, then 300 seeded random lists: the counts add up, everything kept is accepted by the writer, twice the same); the rectangle where the picture lands, equal to what the real video chain draws, to the pixel, for ten usual shapes of picture and four more on a 1080 and on a 720 frame (and the same for every row of the table of the copy); the command of ffmpeg (its exact shape, one run for several tracks, the canvas given to a VobSub that declares none), the reading of its probe, the PNG reader (corrupt, truncated and oversized files, chunked data); on streams that ffmpeg's `dvdsub` and `dvbsub` encoders make (Matroska, MPEG transport stream, VOB): the times of the cues on the clock of the clip (a VOB whose subtitle starts a second after its picture, a sound that starts before the picture, the delay of the encoder of an AAC sound, which is not a lead), a track whose stop command says 0xFFFF that does not last 745 s, a subpicture with no stop command at all (or a stop after no time) that is kept and lasts until the next, two tracks out of one run, a file whose clock starts at one hour (the names of the pictures), cancellation, a track that is no picture subtitle of the file any more, refused before ffmpeg reads anything; the plan (a picture track is planned at any size, XSUB and the other formats still refused, produced and rendered told apart, the look asked for a converted track dropped with its own sentence, the warning once for each title) and the verdict of `bdmv/compliance.py` on the format, the import (checked, offered at start) and the analysis report (which no longer says that every stream is "not burned yet"), the pipeline (a project of picture tracks alone prepared with no text renderer, cancellation, the notes of the normalization in the report), the title panel, and the window that holds it (the cell, its tooltip, the hint, the look lists disabled, five languages, and the room of the word at the narrowest width: the panel asks for no more width than with a track drawn from a text) and the phone's editor (a converted track is numbered and not "drawn"); and **a real disc**: a short movie with a `dvdsub` track compiled in draft with no text renderer, the track read back as a PGS stream at the first PID, each cue at its time and in its colors in the picture of ffmpeg's decoder and nothing between them, the PES stamps of the decoder model, no PES of length 0, the objects inside the rectangle of the video picture (the middle 1440 pixels for a 4:3 DVD), the plan's warning; the tools that the CI job with ffmpeg needs (the encoders, the decoders, the filters, the `png` encoder, the `image2` muxer), guarded by `test_required_tools.py`; and **the qualification disc `--bitmap-subtitles`** (`tests/core/test_qualification_bitmap.py`, `test_qualification_bitmap_judge.py`, `test_qualification_bitmap_sheet.py`, `test_qualification_bitmap_main.py`, `tests/core/qualification_bitmap_support.py`, `tests/integration/test_qualification_bitmap.py`): the project (five subtitle tracks, the last two picture tracks, the plan's conversion and its one warning, every other disc unchanged, each thing that makes the disc another one refused), the judge on the pictures that the writer makes without ffmpeg (every check passing, each failing alone for one defect with its limit on both sides, a disc made without the tracks, with white text tracks in their place, or with the pictures of the other track failing), the tool (its options and refusals, the cues drawn inside their canvas with a mark near each corner of the last, the media, the reading of a clip with the times of the picture, the sheet P and the documents), the checks of the main script held to the five PG tracks of the movie, a clip made of the real conversion of the tool's tracks (passing, with a track late, swapped or missing failing) and, with `--run-slow`, the whole tool run in its short version (everything passes, and with the two tracks unticked eight checks fail).
* **The loudness of a disc, measured and qualified** (#11, `tests/encoders/test_loudness.py`, `tests/bdmv/test_loudness.py`, `tests/bdmv/test_plan_loudness.py`, `tests/bdmv/test_writer_loudness.py`, `test_writer_loudness_music.py`, `test_writer_loudness_progress.py`, `tests/core/test_project_schema_5.py: TestTheLoudness`, `tests/gui/test_loudness_box.py`, `test_compile_dialog_loudness.py`, `tests/integration/test_loudness.py` and its meter `loudness_support.py`, `tests/core/test_qualification_loudness.py`, `test_qualification_loudness_sheet.py`, `tests/integration/test_qualification_loudness.py`): the command of the first pass and the reading of its summary on real text (one block, silence at -70.0 and `-inf`, a stream that changes format refused); the gain rule (the table, the cap by the true peak, the cap of the boost, the rounding, the threshold of a notice, the filter written with a point whatever the locale); the plan (every source against automatic and kept, switch off and on: a copied AC-3 is encoded again and announced once per track, a DTS, an LPCM and a kept sound are not touched and announced as such; the plan of an off disc unchanged); the writer with a fake meter and a fake ffmpeg (what is measured once and for how long, the gain in the command before `apad`, none for a copy, a notice for what cannot be measured, the progress windows, the cancellation before anything is encoded, a missing `ebur128` filter); the file field (default, a file without the key, the refusal of a value that is not a boolean, a template that keeps none); the box of the "Compile" dialog and the undo step; a real disc (two sources 22 LU apart, a 5.1 one and a looped music, written at -23 LUFS within 1 LU by a meter that shares nothing with the writer, and not with the switch off); the qualification disc (`--loudness`: the levels of its sources and their spread, the judge on canned summaries and on a clip, at the edges of its tolerance, the plan's announcement counted by title, the lengths of the sounds, the options it refuses, the checklist N, the literal of its target pinned to `bdmv/loudness.py`, and the run of the whole tool with the switch on, which passes, and forced off, which fails the level and the announcement).
* **The video format of a disc** (#3, the model: `tests/models/test_video_format.py`, `tests/core/test_video_format.py`,
  `tests/core/test_menu_scaling.py`, `tests/core/test_project_schema_5.py: TestTheVideoFormat`): the enumeration and its sizes, the field
  with its default, round trip and the refusal of a wrong value with its place, a file of 1.1 (its `menu_resolution` ignored, not written
  back); the rates of each format pinned to `bdmvkit` (`FORMATS`, `FORMATS_720`, `disc_rate`), the nearest rate of any source (the
  tie that a float cannot decide, 30 on a 720 disc, 60 on a 1080 one), the plan of a change of format (only the menus that need it,
  idempotent, there and back valid); the scaling of a menu (rounding half up, rectangles by their edges so that neighbors stay
  neighbors, never empty, the limits of the model, the order of the changes so that no step leaves the plane, every template in both
  directions, one test that walks every number reachable from a `Menu` and says if it is scaled, kept or not a length); templates and
  user templates built for a 720 disc, the suggestion of the rate per format, the texts of the choices in five languages, the check
  `menu.resolution_mismatch` (both sizes named, the elements judged on the bounds of their own menu).
* **The 720 disc in the plan, the subtitles and the judges** (#3, `tests/bdmv/test_plan_720.py`, `test_field_coding_720.py`,
  `test_report_720.py`, `test_pgs.py: TestRewrite`, `test_compliance.py: TestTheFormatOf720`, `test_bdmvkit_writer.py`,
  `tests/core/test_pipeline_subtitles.py: TestSubtitleLook`, `tests/raster/test_subtitles.py`, `tests/diagnostics/test_video_format.py`,
  `tests/diagnostics/test_semantics.py: TestVideoFormat`): the plan of a 720 project (format, frame, rate, the warning that it is
  experimental and tried in part on a single player, and what it says of an interlaced source, JSON both ways, a plan without the field loading as 1080), the rates (25 and 29.97
  shown twice, the others by the rules that were), the choice of fields refused with its reason at every rate (also at the rates that a
  1080 disc has, which a project file can hold, and with a progressive source at twice the rate, whose fields a 1080 disc builds), the
  copy refused with the reason of the format first, the plan, the report and the notes telling the same story, the hint that offers a
  copy not given; a PGS made for the picture of the disc copied, another refused with both sizes, the sentence of the 1080 disc unchanged;
  the opening of an empty track at the size of the disc and a track that keeps its own; the style of the subtitles of a 720 disc (sizes,
  margins, color, the same share of the picture with Qt and without it, the picture size reaching the renderer and the stream); the codes
  of the judges for each of the three rates, each place that declares them named when it says another one (index, clip, PlayList, menu,
  a stream without an attribute), the table equal to the one of the writer, the checks of a 1080 disc textually unchanged; the writer
  refusing a 720 plan even without a menu. Each was run against the code it protects with that code made wrong, one mistake at a time.
* **The 720 disc written** (#3, `tests/bdmv/test_disc_720.py`, `test_disc_720_write.py`, `test_writer_720.py`, their fakes in
  `disc_720_support.py` and `writer_support.py`, `tests/cli/test_video_format.py`, `tests/raster/test_menus.py`,
  `tests/integration/test_disc_720.py`, `test_cli_video_format.py`): the pinned library (every name that `disc_720` uses exists in
  `bdmvkit` 0.8.0, the 720 table and frame, the `size` parameter of `ig_stream`, no private name imported by BDStyler, a library
  that lacks one refused with the list of what it lacks and nothing written); the pieces equal to those of `bdmvkit` (the fit filter and
  the x264 arguments of a 23.976 disc, a menu command at the 720 frame, the key interval of each rate, no `fake-interlaced`); the
  program made 720 (`Program.video`, the rate of every movie and menu); the whole write with the real `Disc`, `Navigation` and
  `ig_stream` and a patched ffmpeg (the hooks that keep the selection and the stream memory around it, the 1280×720 IG stream, the
  facade filled at the placeholder rate, the arrival times corrected); a 1080 disc that never reaches `disc_720`'s writing and writes the
  same commands and the same bdmvkit calls as before; the command of a clip at each rate; and **real discs** (ffmpeg, x264, `bdmvkit`:
  a 720p50 disc whose clips are 1280×720 at 50/1, level 4.1, progressive, whose index, CLPI and PlayList declare the format 5 and the
  rate code 6 (7 at 59.94), whose menu has an IG plane of 1280×720 and whose PGS opens at 1280×720; a 1080 control still at the
  format 4 or 6; `inspect` finding nothing; the work folder gone; the project file never written). Each test was run against the
  code it protects with that code made wrong, one mistake at a time (the 1080 fit filter in the 720 branch, the key interval of 24 at
  50, an IG stream without its size, the navigation made outside the hooks, the arrival times left alone, `video='1080'`, the
  subtitle opening without the frame of the disc, and the 720 branch taken for a 1080 disc).
* **The first picture made an IDR picture** (#33, `tests/bdmv/test_h264.py` (the PPS and the numbering of the SPS), `tests/bdmv/test_h264_headers.py` (a whole slice header read and written again, field by field, the join with the slice data at every bit offset, the SEI), `tests/bdmv/test_idr_start.py`, `test_idr_start_refusals.py` and `test_idr_start_checks.py` (the numbers of every picture, the transport stream, each refusal with its reason and the clip untouched, the check against a fake decoder, cancellation and failure, progress), `tests/bdmv/test_idr_start_model.py` (the lists and the marking against an independent model of a decoder, on generated streams), `tests/bdmv/test_idr_start_wiring.py` (the calls of the writer, with a fake module: a forced copy only, before the ATS pass, a refusal removes the clip, an `OSError` is an error, a cancellation propagates, the second copy keeps the converted clip, the notes and their reasons) and, with real x264, ffmpeg, bdmvkit and libbluray, `tests/integration/test_idr_start.py` (cases cut in an open GOP: the same pictures as the source, no complaint of the decoder, an independent judge of the marking in `marking_support.py`, the I_PCM samples of CAVLC slices, the windows of the check on real streams, a damaged clip gives a clip or an `IdrStartRefused`, nothing else) and `tests/integration/test_video_copy_idr_start.py` (a compilation of a film cut in an open GOP through the real pipeline, read back by the judges and by `ffprobe bluray:`, a late refusal and a cancellation inside the module).
* **Chapters on key pictures** (#31, `tests/bdmv/test_video_copy_open_gop.py`, `test_video_copy_open_gop_forced.py`, `test_clips_bar.py`, `tests/integration/test_video_copy_open_gop*.py`): the key pictures where a chapter can go, the earlier of two as near, the refusal that says what is wrong, the second copy and its checks, the bar that plans it and never goes back, the notes, and the refusal that comes before the first picture is converted (`tests/integration/test_video_copy_early_refusal.py`: real x264 films cut in an open GOP and chapter layouts, the refusal word for word as the late one, every other outcome as without it).
* **The start of the disc** (#34, `tests/core/test_disc_start.py`, `tests/core/test_slots.py: TestRemoval`, `tests/gui/test_document_operations.py: TestTheStartOfTheDisc, TestDeletingWhatStartsTheDisc`, `tests/gui/test_title_start.py`, `tests/gui/test_languages.py`, `tests/test_android_editor.py`, `tests/gui/test_android_parity.py`, `tests/integration/test_first_play.py`): the helpers, the rule (one undo step, none when nothing changes, a start that is not the title's is not taken back, a chapter start counts), the box (first row of Playback, read again, no loop on its own change, 310 px panel: no extra width in any language), the entry of the right-click menu of a title, the marker, the window command and the Information row, the repair after a deletion (desktop, Android, parity, undo), the walk of the languages with a title that starts the disc, and two real draft discs read back by the judges.
* **The pop-up menu of a title** (#13, since 2.2.0). The project (`tests/core/test_project_schema_8.py`): a
  file of schema 7 loads as it was, the releases that know schemas 5 to 7 refuse one of schema 8, a template
  leaves the menu out. The standard menu (`tests/core/test_standard_popup.py`, `test_languages.py`): each
  button asks for the track of the disc that it names, everything lies in the part of the picture that every
  television shows, the arrows reach every button, each label fits on its line, and what gives way when the
  menu would be too high. Its pictures (`tests/raster/test_menus.py`): the panel has a hole in the place of
  each button, which is drawn over what the panel shows there. The plan (`tests/bdmv/test_plan_popup.py`),
  the stream (`test_popup_stream.py`: what surrounds the buttons cut into parts, on menus made at random
  too, the pictures as a player composes them, the times, what is refused), the clip packet by packet
  (`test_popup_clip.py`) and the files of the disc (`test_popup.py`, where a button is judged by what it
  does to a small model of a player, in each PlayList of the movie; the model leaves a button at its link to
  a chapter and at the end of the menu, as the guide of Scenarist says (the player tried did so at the end of
  the menu; nobody has seen it at a link), then goes on, as libbluray does, and both have to come to the
  same): what the modules write is read back by
  readers made from the format (`popup_support.py`), not by the modules themselves. The writer
  (`test_writer_popup.py`): what it refuses before anything is encoded, the menus added once the disc is
  there, the room that they are given. `tests/integration/test_popup_disc.py` writes real discs, at 1080, at
  720 and with a movie that is copied, and has them read back by the judges and by those readers. On the same
  discs, `tests/integration/test_popup_libbluray.py` presses the keys of a remote in the real libbluray
  (`libbluray_player.py`: through ctypes, in a process of its own; the Linux jobs of the CI only): the key
  that shows the menu and hides it, every pixel of it, the tracks by their PIDs, the chapters. The judges
  (`tests/diagnostics/test_popup.py`, `test_semantics.py`): a menu described by hand passes, then one fault
  at a time is named by the check that it concerns. The simulation (`tests/core/test_playback.py`), the
  command line (`tests/cli/test_popup.py`), the window (`tests/gui/test_title_popup.py`,
  `test_descriptions.py`, `test_menu_scene.py`) and the Android editor
  (`tests/test_android_editor_popup.py`). The qualification disc of `--popup`
  (`tests/core/test_qualification_popup.py`, `test_qualification_popup_sheet.py`): the keys that checklist S
  asks for are followed arrow by arrow in the menu of the plan;
  `tests/integration/test_qualification_popup.py` makes the disc for real, at 1080 and at 720, and shows
  that its judge fails once the PlayLists of the movie do not name the menu any more.
* **The video format in the windows and in Android** (#3, `tests/gui/test_video_format_operations.py`,
  `tests/gui/test_compile_dialog_format.py`, `tests/gui/test_properties_panel_format.py`, `tests/gui/test_compile_dialog_rate.py`,
  `tests/gui/test_android_parity.py`, `tests/gui/test_qt_utils.py: TestWrappedLabel`, `tests/test_android_editor.py`,
  `tests/test_android_films_disc.py`, `tests/gui/test_title_subtitles.py`): the operation (one undo step for the format, the rate and
  every menu, redo, nothing pushed when nothing changes, the rulers converted, the way back, one menu on its own, the status
  sentence); the dialog (the list of rates of each format, the note shown for 720 only and at once after the choice,
  never cut at the minimum width in five languages, the suggestion per format, everything locked while compiling, the reopened
  dialog reading the project, undo and redo through the window); the properties of a menu (the size
  read-only, the red sentence and the button only when the size does not fit, the button converting in one step, the size row
  refreshed, five languages at the minimum width); the Android engine (the formats and the rate lists of `choices()`,
  a format change in one undo step, the rate refused on the wrong format, an unknown format refused, a menu taken to the disc's size
  and no other) and its parity with the desktop operations (the same project out of both, the rate lists equal to `RateChoice`'s
  in five languages for both formats, every setting of `DISC_SETTINGS` offered and accepted by the phone's engine); the PGS size
  that follows the format of the disc. The shared fixtures (`RefusingWriter`, `make_dialog`, `with_videos`, `reading`,
  `menu_size_row`) live in `tests/gui/conftest.py` (`--import-mode=importlib` does not let a test module import another). Each test
  was run against the code it protects with that code made wrong, one mistake at a time (three undo steps, the menus converted
  after the macro, the rate not moved, no macro for one menu, the dialog forgetting the list or the note, the note always shown, a
  button that does nothing, a size row not refreshed, the Android engine accepting 25 on 720, and a label that asks no room).
* **Grouping in the editor** (`tests/gui/editor/`): Group and Ungroup as undo steps (gathering at the topmost member, a lone `group_id`,
  locked and hidden members, what the enabled state says against what the operation does), copies and pastes that make a group of
  their own, the stacking commands on a group; the canvas driven with real mouse events (a click, a frame, Ctrl+click, a double-click
  that picks a member out, a drag in one undo step, a locked member that stays, a hidden member that follows, a resize that does not
  drag it along) and the signals heard by whoever listens to the selection; the window (the state of the two actions, Ctrl+G and
  Ctrl+Shift+G, the entries of the Edit menu of macOS and of the right-click menu, the toolbar, the File view and the search, the
  icons), and the texts in five languages with distinct access keys in the right-click menu. On the Android side: groups and guides kept through
  open, edit, undo and save, copies with groups of their own, parity with the desktop `_copies` (`tests/test_android_editor.py`,
  `tests/gui/test_android_parity.py`).
* **Snapping and the grid step** (`tests/gui/editor/`, `tests/gui/test_grid_step.py`, `tests/core/test_settings.py`): the tolerance (inclusive, the one given, 6 pixels of the screen at every zoom and 6 of the menu with no view), the lines of a menu (a hidden element attracts nothing, a locked one does, the elements that move do not, the safe areas and the guides only while shown), `Snapper` and `DragSession` with no scene (the grid as fallback, the nearest line, the clamping and the lines it drops, a selection moved by one offset that keeps the layout of members off the grid, snapped once, clamped once, only the edges of the box attracting), a selection whose box is larger than the frame bounded so that no member in the frame at the press leaves it and never taken past the press, also on a menu of 1280×720, the texts judged as one judged where the release puts them, a member beyond the limits of the coordinates left out, and left as the model has it at the release of a drag or of a handle while the others are written as one step, a group that holds one not moving whole, a hidden member that the shift takes beyond the limits staying where it is (`tests/core/test_groups.py` too), the nearer of the two ways round taken in a straight line (`test_drag_keeps_the_frame.py`, pure and with the real mouse at 100 % and 80 %), the edges of a resize, and the scene driven by the real mouse: one undo step, the pink lines shown while the mouse is down (read on the rendered scene) and gone at the release, snapping off, a locked element grabbed, a locked member of a selection, a group, a Ctrl+press on an element that is not selected, a resize handle; the grid step in the window (the four exclusive choices, every open and later menu, written at once and read at the next start, a stored value that is none of the four, a write that fails, the list of the "View" button at several widths, the menu bar of macOS, the search) and in five languages.
* **Rulers and guides** (`tests/gui/editor/`): the ticks (`tick_step` against the ladder 1, 2, 5, 10…, never closer than 50 pixels of the screen), the rulers placed
  against the viewport through a resize, scrollbars, a zoom and the simulation, and what they draw read off their pixels (`test_rulers.py`); the commands
  (`test_guide_ops.py`: no duplicate, no no-op, one signal and nothing else woken, undo texts, saved and read back, recovery); the real mouse on the
  rulers and the view at three zooms (`test_guide_gestures.py`: made, snapped to the grid or not, dragged back over a ruler or off the menu, moved,
  removed, Undo under a mouse that is down, the grip at 3 and 4 pixels, a resize handle that keeps the mouse, the pointer, Escape, hidden rulers
  and the simulation); what the scene draws and what the guides attract, and that the picture of a menu is the same byte for byte
  (`test_guide_display.py`); the window (`test_guide_actions.py`: Ctrl+R, every open menu, the state of Clear guides
  against undo, the simulation and the File view, the menu bar of macOS, the list of the "View" button, the search) and five languages (`test_guide_languages.py`), and the
  proof that guides made by the commands leave the plan and the pictures of the disc as they were
  (`tests/raster/test_disc_ignores_guides_and_groups.py`).
* **Layers list** (`tests/gui/editor/`): the rows and where a drop puts the stack against an independent reading
  (`test_layer_rows.py`, no widget), the operations and their undo texts (`test_layer_ops.py`), the panel with a scene
  (the rows and their tips, the eye and the lock of an element and of a group with the mixed state, hidden and locked
  elements, selection both ways with Ctrl and Shift, rename with Enter, Esc and an empty name), the signals of the
  document (an element added, removed or changed, a menu deleted, everything undone, a burst of changes making one
  rebuild, the scroll position and the expansion kept), the drag and drop with the events that the viewport receives
  (refused drops, groups moving as one, a drop outside the rows), the drawing read back from a grab (colors of the
  interface or of the palette, a hidden or a disabled row, the strip of a group), the window (`test_layers_windows.py`:
  the third section of the side panel, the toggle of the "View" button and of the View menu of macOS, the saved
  layout, the simulation, the File view, the menus in turn, a new project, the colors of the theme) and the texts
  in five languages.
* **The editor of the Android application**: every change that it makes on the core, the file written back
  and its paths, the recovery copy, undo and redo; the same result as the desktop editor for the same
  command on an element (`tests/gui/test_android_parity.py`); and, since no test can run its screens, the
  operations, arguments, fields and answers that its Kotlin code names, and its strings in five languages,
  checked against the core (`tests/test_android_editor_kotlin.py`).
* **Integration tests** (`tests/integration/`, `integration` marker): the full pipeline with the real
  ffmpeg, `bdmvkit` and `udfkit` (≈ 25 s; skipped if one is missing, except where
  `BDSTYLER_REQUIRE_INTEGRATION` is set, as in the CI: a missing tool then fails), including compilation through
  `core.pipeline` with its real progress and a **real cancellation** in the middle of encoding (nothing is
  left), and a movie carrying an SRT track and a PGS track, plus an SRT file: the three PGS streams are in the
  clip (PIDs 0x1200 to 0x1202) and **ffmpeg's decoder shows each track at its moment, and only then**; a movie
  whose three audio tracks are chosen out of the file's order — a compliant AC-3 **copied** frame for frame,
  an AAC stereo and an AAC 5.1 encoded — and a movie without sound: each track at its PID with its language,
  **the tone of its source** in each, and **silence** as long as the picture for the silent movie; a whole
  compilation from folders with **awkward names** (spaces, apostrophes, accents, `[ ] % , ; = # &`: the
  project, its movie, a subtitle file, a menu picture, the disc, its image and the temporary files), which
  the judges accept and libbluray opens. The judges of `diagnostics/` read back these discs: everything the
  plan asks (titles, chapters, menus, buttons and their neighbors, destinations, stream settings, EP tables
  against the real key frames, `BACKUP` copies), the UDF structures of the image, and the buttons decoded
  from the IG stream (within 4/255 of their PNGs). With `--run-slow` (or `BDSTYLER_RUN_SLOW=1`), 3 min 05 movies are encoded so that
  **libbluray** (through `ffprobe bluray:`) lists and opens the folder and the image, and sees the subtitle
  track: its list of titles ignores PlayLists shorter than 180 s; and a movie **fitted to the disc** is
  encoded by the real x264 at its Blu-ray settings: its clip takes the room its rate gives it, and the
  judges find on the disc what the plan asks. A movie that x264 made at those settings is also **copied**
  onto a disc: no encoding, the clip judged picture by picture, its chapter on a key picture in the
  playlist; and the qualification tool makes its short disc four times: as it is, with its bonus copied
  (`--copy`), with a music in its main menu (`--music`), whose clip it listens to, and with an interlaced
  title (`--interlaced`), whose clip it counts with `idet`, then once more with a 1080i title on a disc at 25 (`--fields`), then twice with the
  two titles at twice the source rate on a disc at 25 and at 29.97 (`--cadence`), then once at 1280×720 and 50 (`--video-format 720`), then in three of the formats of the copy (`--copy 1080i25`, `--copy 720p50` and
  `--copy 1440x1080p23.976`); the screenshot tool of
  the README makes its five images of the windows (the compilation, the burn and the diagnosis it also
  photographs are left out). Also slow, without ffmpeg: an image holding a file of **4 GiB + 123,456 bytes** (sparse
  sources), written by `UdfkitBackend`, then read back by a UDF reader of the test's own (anchor,
  partitions, metadata file, file entries, each descriptor checked): every byte is its source's, so are the
  digests of the manifest, and Python never holds more than a few MiB.
* `ruff` (lint + format, 100 columns): no errors in the whole repository, the Python blocks of the Markdown
  files included (the spike scripts get an `E501` / `RUF059` tolerance in `pyproject.toml`).
* **`mypy` (strict, configured in `pyproject.toml`)**: no errors in `src/bdstyler`, verified by continuous
  integration since 2026-12-03. The first pass found 33 errors, fixed without any change in behavior
  (including an `actions()` method that shadowed `QWidget`'s). PySide6 6.12's stubs want the format of
  `QImage.save` as bytes, which Qt refuses at runtime: two commented `type: ignore[call-overload]`. On the
  test machine, a Windows application control policy refused its compiled libraries at first; mypy runs
  there now.
* **Continuous integration** (`.github/workflows/ci.yml`, GitHub Actions): on every push to `main` and
  every pull request, ruff, `tools/i18n.py check` and pytest on Windows (Python 3.11 and 3.15), Linux
  (3.15) and macOS (3.14, with the Qt of its applications), without ffmpeg; the **same suite on Linux with the ffmpeg of Ubuntu 24.04** (libx264,
  libbluray), slow tests included: the integration tests encode there for real, and
  `BDSTYLER_REQUIRE_INTEGRATION=1` turns a missing tool into a failure (`test_required_tools.py`; a missing DTS, LPCM or FLAC encoder, which the tests of a kept sound make their sources with, included);
  strict mypy, with the Qt of `constraints.txt` and with that of the macOS applications; then, for each
  of the six targets, the application built, verified by its self-test, packaged and installed.
  **Versions** (2026-12-04): `constraints.txt` pins Qt for Python (6.12.1, a
  single line: PySide6 requires its other distributions at exact versions) for the tests and the
  applications, the `dev` extra pins pytest, ruff and mypy; the tests with Python 3.11 take instead the
  oldest Qt that `pyproject.toml` accepts (`constraints-oldest.txt`, 6.11.3 since 2026-12-11), so that
  this floor is tested: older versions failed the tests of 0.5.0 (6.6 crashed, 6.7 to 6.11 failed two
  tests on the menu bar) and were not tried again, and with 6.12.0 Python died on leaving them.
  **macOS 13** (2026-12-11, [issue 29](https://github.com/pprriieeuurr/BDStyler/issues/29)): the macOS
  wheels of Qt for Python ask for macOS 14 since 6.12.0, so the macOS tests and applications take 6.11.3
  (`constraints-macos.txt`) with Python 3.14, the newest that this Qt accepts; Windows and Linux stay on
  6.12.1 and Python 3.15. The cost: one more Qt to test and to type, and macOS without the fixes that
  only Qt 6.12 has. No runner has macOS 13: `tools/build_app.py` checks instead that `Info.plist` and
  every binary of the bundle accept it (`MACOS_MINIMUM`). The bindings of Qt for Python are the
  exception it tolerates: their headers say 15.0 in a wheel tagged 13.0, macOS does not refuse a library
  for that (the macOS 15 of the CI loads those of 6.12.1, which say 26.0), and they import nothing from
  the system that macOS 13 lacks. **Reported to work on a real macOS 13** on 2026-12-22;
  every Monday, `.github/workflows/latest.yml` runs the tests and mypy with the newest Qt, to tell when the
  pin can move.
* No hardware compatibility is claimed: the spike's disc was only read by software (libbluray, Windows,
  parsers written for the occasion) — see SPIKE_BDMVKIT §2; the results of the qualification discs on the
  only player tried are in QUALIFICATION §5.

Running the checks:

```powershell
.\.venv\Scripts\python -m pip install -e ".[dev]" -c constraints.txt   # Qt and tools: the versions of the CI
.\.venv\Scripts\python -m pip install --require-hashes --no-deps -r requirements-disc.txt
.\.venv\Scripts\python -m pytest                                # --run-slow: adds reading by libbluray
.\.venv\Scripts\ruff check .
.\.venv\Scripts\ruff format --check .                           # Python blocks of the .md files too
.\.venv\Scripts\python -m mypy        # on a machine that allows it; CI runs it on every push
```

## 8. License: GPL-3.0-or-later

Chosen on 2026-12-03: the **GNU General Public License, version 3 or later** (`LICENSE`, `license` field of
`pyproject.toml`, the Help page of the File view). Reasons:

* copyleft, like the programs BDStyler sits next to: DVDStyler (its inspiration; none of its code is
  reused), ffmpeg and x264 (GPL builds);
* compatible with every embedded component: PySide6/Qt (offered under LGPL-3.0, GPL-2.0 or GPL-3.0; used
  under the LGPL-3.0), `bdmvkit` (LGPL-3.0-or-later), `udfkit` (Apache-2.0: compatible with version 3 of
  the GPL, **not** with version 2, hence version 3), Python (PSF-2.0), the bootloader of PyInstaller (GPL
  with an exception that leaves the packaged program free of obligations);
* it leaves the door open to shipping, later, an ffmpeg built with libx264 next to the application (its
  source would then have to be offered as well). Today ffmpeg is called as a **subprocess** and is not
  embedded.

**Standalone application** (`tools/build_app.py`): it bundles Python, PySide6/Qt and shiboken6, `bdmvkit`,
`udfkit` and the bootloader of PyInstaller, but not ffmpeg; on Linux, also libraries of the build system
(glib, fontconfig, xcb…). The script copies into `licences/` BDStyler's `LICENSE`, the texts that ship with
each component, for PySide6 and shiboken6 (whose packages only ship a pointer to Qt's commercial license)
the texts of the LGPL-3.0 (`packaging/licenses/LGPL-3.0.txt`) and of the GPL-3.0 it builds on, and on Linux
the Debian `copyright` file of each system library. `licences/README.txt` is the inventory: versions,
where the source code is (tag of BDStyler, tags of Qt and Qt for Python, Debian source packages) and a link
to the licenses of the third-party code inside Qt. The Qt libraries stay separate files that the user can
replace, as the LGPL requires.

**Android application** (`tools/android_licences.py`, run by its Gradle build): the same inventory, in
`licences/` of the assets of the APK, which its “Licenses” screen shows. It covers BDStyler, Python (the
license of the build machine's, without the conditions of python.org's Windows build) and the libraries
inside the Python of Chaquopy (OpenSSL, libffi, bzip2, Zstandard; SQLite and xz ask for no notice),
Chaquopy and what its runtime holds (setuptools, pyelftools), `bdmvkit` and `udfkit` (read in the zips
that Chaquopy puts into the APK), the Liberation fonts, and the Android libraries of the variant, from
the graph of Gradle (AndroidX, Kotlin: Apache-2.0). ffmpeg and x264 keep their own `ffmpeg/` folder,
from `android/ffmpeg/build.sh`, and their sources go with each release. The texts that no package ships
are in `packaging/licenses/`. The CI shows the inventory and refuses one with a gap.

## 9. Proposed roadmap

1. ✅ **Playable disc spike** (2026-12-02): `bdmvkit` + `udfkit` in an isolated venv; a project with 2
   titles, 2 menus and 9 buttons → `BDMV/` folder + ISO, read back by libbluray 1.5.1, Windows and
   independent parsers (109 checks). **Option D confirmed**; three conditions before any promise of
   compatibility: ATS (fix ready), DTS of the IG stream (unresolved), playback on a player. See
   SPIKE_BDMVKIT.md.
2. ✅ **From project to disc, in the package** (2026-12-02): `bdmv/plan.py` (`DiscPlan`, `compile_project`),
   `gui/menu_raster.py` (rasterization promoted from the spike), `bdmv/backend.py` (`BdmvWriter`) and
   `bdmv/bdmvkit_writer.py` (`BdmvkitWriter`), `bdmv/ats.py`, `encoders/iso.py` (`IsoBackend`,
   `UdfkitBackend`), `tasks.py`, `bdmvkit` / `udfkit` / `disc` extras pinned with hashes — 156 more tests,
   and a disc identical to the spike's (`validate_pipeline.py`: 109 / 109, libbluray). Connected to the
   interface in step 5.
3. ✅ **Video analysis** (2026-12-02): `encoders/ffprobe.py`, `bdmv/compliance.py` (BD-ROM rules of level
   B/C, BLURAY_MENUS §8), `core/media_import.py`; import, re-analysis and report in the project tree;
   compliant AC-3 copied; conversion warnings. (DTS copy and the original sound of lossless tracks as LPCM, #7, release 1.3: experimental, see the decision row on the sound of a track.)
   (Video copy without re-encoding: done in step 8, experimental.)
4. ✅ **"Title" panel** (2026-12-02): chapter editor (input, automatic, taken from the file), choice and order
   of the audio tracks, language, end of playback, video processing — `gui/title_panel.py`,
   `gui/chapter_editor.py`, `core/tracks.py`, undoable operations in `gui/operations.py`. In release
   1.1.0: the **picture of the title** above the chapter table, with "Add here" and "Move here",
   and the instant of a button's thumbnail chosen on that picture (`core/frames.py`, `gui/frame_loader.py`,
   `gui/frame_preview.py`, `gui/chapter_slider.py`, `gui/frame_picker.py`); and the **detection of chapters**
   in the video (black frames, silences, scene changes: `core/chapter_detection.py`,
   `encoders/detection.py`, `chapters_from_marks` in `core/chapters.py`; the Android editor and the command
   line do not offer it yet).
5. ✅ **Compilation from the interface** (2026-12-02): `encoders/runner.py` (cancellable process),
   `encoders/ffmpeg.py` (`-progress`), movies encoded by our own call to ffmpeg (`bdmvkit`'s command checked
   by a test), `core/pipeline.py` (check, prepare, execute, clean up), `gui/compile_dialog.py` (`QThread`,
   progress, time left, log, cancellation) and the "Compile disc…" action. **Left**: video thumbnails,
   cancellation while `bdmvkit` writes the folder (blocking). (ffmpeg folder: done in step 8.)
6. ✅ **Subtitles** (2026-12-02): `subtitles.py` (SRT), `gui/subtitle_raster.py` (Qt rendering outside the
   interface thread), `bdmv/pgs.py` (PGS encoder, judged by `bdmvkit.pgs` and by ffmpeg's decoder),
   extraction of the video's text tracks (`encoders/ffmpeg.py`), PGS tracks copied (extracted and written
   again since 1.1.1), track at start, "Title"
   panel; the plan reports the audio-only `SET_STREAM` and, until release 0.16.0 kept the choice, the
   subtitle choices that did not hold. **Left** (when it was written):
   DVD/DVB image subtitles (converted since 1.5.0, experimental), ASS styles, adjustable style (since 1.5.0),
   "forced" flag.
7. 🟡 **Hardware qualification** — *discs 1 and 2 tried on one player* (2026-12-03), *three more on
   2026-12-06*, *the discs of the release candidate on 2026-12-08*, *five discs of the work in progress of 1.3.0, in part, on 2026-12-11*:
   `tools/make_qualification_disc.py` builds a disc that describes itself (title, chapter and time burned
   into the picture, one tone per audio track, subtitles that announce their time), checks it by software
   and produces a test sheet; the checklist to run in front of the player is in
   [QUALIFICATION.md](QUALIFICATION.md). Menus, playback, sound and chapters work on that player; the
   three defects found on the first discs (QUALIFICATION §5: C9, D1, D2) no longer show on the discs of
   the release candidate. Disc 4
   (disc 3 as 0.10.0 makes it), a disc made with `--copy` (its bonus copied without re-encoding,
   checklist G) and one made with `--music` (its main menu playing a music, checklist H) were burned by
   BDStyler itself on 2026-12-06 and read by the player, which drew **none of their buttons**: since
   release 0.4.0, the palette of a menu defined entry 255, which the format keeps transparent — fixed
   in 0.11.0 (QUALIFICATION §2 and §5). The discs made since draw their buttons there, and on 2026-12-08
   the discs of release candidate 1.0.0rc1 passed every checklist (C8 to C12, D1 to D5, E, F, G, H) but
   H2, the music of a menu starting again, fixed in 1.0.0. A disc made with `--interlaced` (a third title,
   coded with fields, that BDStyler deinterlaces: checklist I) is checked by software, `idet` finding its clip
   progressive and its source combed, and **played in part on one player** (2026-12-11, see below; checklist I not run); so is one made with `--fields` (the same title written as real 1080i on a disc at 25: checklist J, three readers on its clip; played in part on that player, with the fields of the source kept, checklist J not run); so are the two discs made with `--cadence 25` and `--cadence 29.97` (a disc at 25 and a disc at 29.97, each with a title that drops one picture in two and a title of built fields, both from a source at twice the rate: checklist K, the rates, the format declared and the pictures read back by software; both played in part on that player, as 1080i of whole pictures, checklist K not run; the fields built from a source at twice the rate have **not been tried on a player**); so is the one made with `--video-format 720` (the same disc at 1280×720 and 50 pictures a second: checklist L, the size and the rate of every clip, the position of a bar in each picture, the pictures of the subtitles and what each file declares read back by software; played in part on that player, checklist L not run; 720p at 23.976 and at 59.94 not tried on a player); the following discs are **not tried on a player yet**: the one made with `--keep-audio` (the same disc whose movie has two more sound tracks that it keeps, a DTS 5.1 and an LPCM 5.1 at 24 bits: checklist M, the coding type of each track read back from the clip, its clip information and its PlayList, and each of the six tones heard in its own channel by software); so is the one made with `--loudness` (the same disc whose sounds are made at very different levels and brought to -23 LUFS: checklist N, every sound of every clip read back by an `ebur128` call of the tool, within 1 LU of the target and under -1 dBFS, and the AC-3 tracks that are encoded again announced by the plan; **left** for it: nothing played on a player, the dialnorm and the night mode of the players unknown, no true-peak limiter and no compression); so are the six discs made with `--copy FORMAT` (`1440x1080p23.976`, `1080i25`, `1080i29.97`, `720p23.976`, `720p50`, `720p59.94`: the same disc in the format of one row of the table of the copy, its bonus copied: checklist G, rows G4 to G9, the pictures of the clip compared with the source's and what each file declares read back by software; the disc of `--copy` alone, 1080p at 23.976, is the one that a player played). **Left**: H2 on the player again, the checklists I, J, K and L run on the five discs that
   the Panasonic DP-UB150 played in part on 2026-12-11, then other players; results to be recorded in `docs/`.
8. 🟡 **Finishing touches** — *in progress* (2026-12-03): ✅ movable projects (relative paths, files found
   again, missing videos refused before encoding), ✅ recent projects, ✅ preferences (ffmpeg folder),
   ✅ icon, ✅ Qt standard buttons in French, ✅ **standalone application** (PyInstaller 6.22.3, accepted
   on 2026-12-03: `tools/build_app.py`, `--self-test`, built and verified on Windows ARM64),
   ✅ **license** (2026-12-03): GPL-3.0-or-later, ✅ **downloadable applications** (2026-12-04, release
   0.3.0): Windows, macOS and Linux packages, built, installed and started by the CI, attached to the
   releases,
   ✅ **translations** (2026-12-03): French and English interface, language chosen in the Preferences
   (`i18n.py`, `locale/en.po`, `tools/i18n.py`), catalogs bundled in the application, then German,
   Spanish and Italian (2026-12-04, release 0.5.0: `de.po`, `es.po`, `it.po`, installers included),
   ✅ **publication** (2026-12-03): public repository on GitHub, releases 0.1.0, 0.2.0, 0.3.0, 0.3.1, 0.4.0, 0.5.0, 0.6.0, 0.6.1, 0.7.0, 0.7.1, 0.7.2, 0.8.0, 0.8.1, 0.9.0, 0.9.1, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0, 0.15.0, 0.16.0, 0.16.1, 0.17.0, 0.17.1, 1.0.0rc2, 1.0.0, 1.0.1, 1.0.2, 1.0.3, 1.0.4, 1.0.5, 1.0.6, 1.0.7, 1.1.0, 1.1.1, 1.1.2, 1.1.3, 1.1.4, 1.1.5, 1.1.6, 1.1.7, 1.1.8, 1.2.0, 1.2.1, 1.2.2, 1.2.3, 1.2.4, 1.2.5, 1.2.6, 1.3.0, 1.3.1, 1.3.2, 1.3.3, 1.3.4, 1.4.0, 1.4.1, 1.4.2, 1.4.3, 1.4.4, 1.4.5, 1.4.6, 1.4.7, 1.4.8, 1.5.0, 1.5.1, 1.5.2, 1.5.3, 1.5.4, 1.6.0, 1.6.1, 1.6.2, 1.6.3, 2.0.0b1, 2.0.0b2, 2.0.0b3, 2.0.0rc1, 2.0.0, 2.0.1, 2.1.0 and 2.2.0rc1,
   continuous integration (tests on Windows under Python 3.11 and 3.15, on Linux under 3.15, on macOS under 3.14,
   real encodings on Linux with ffmpeg, slow tests included, and Qt pinned since 2026-12-04, strict typing
   with mypy, applications and packages for six targets, and the Android application), ✅ **repository in English** (2026-12-03): README and `docs/`, then
   code comments, docstrings, tool messages and commit messages (the interface source strings stay in
   French, translated by the catalogs), ✅ **menu editor**: copy / cut / paste, alignment and
   distribution (2026-12-03), ✅ **templates and video slots** (2026-12-04, release 0.4.0): start dialog
   with six templates, videos that fill the slots without rebuilding the menus, ✅ **button colors kept on
   the disc** (2026-12-04, release 0.4.0): BDStyler chooses the colors of each menu, flat areas exact
   (254 of them since release 0.11.0: a 255th took the palette entry that the format keeps transparent),
   ✅ **command line** (2026-12-04, release 0.6.0): `bdstyler-cli` validates, compiles and inspects without the window,
   ✅ **diagnosis of a finished disc** (2026-12-04, release 0.6.0): "Diagnose a disc…", also offered at the end of a
   compilation, and `inspect` share the judges and libbluray, ✅ **disc and encoding** (2026-12-04, release 0.6.0): BD-25
   or BD-50, standard or high quality, or the video fitted to the disc, chosen in the "Compile" dialog
   (added to the project file in schema 3, older projects migrated); only the standard encoding has been tried on
   a player, ✅ **playback simulator** (2026-12-04, release 0.6.0): the simulation mode plays the movies too, chapter by
   chapter, then what follows their end, the tracks chosen and the Top Menu key, as the disc asks for
   them (`core/playback.py`), ✅ **video copy without re-encoding** (2026-12-04, release 0.6.0, **experimental**): a
   compliant H.264 video copied if its title asks for it, judged picture by picture once copied, its
   chapters on its key pictures, a refused copy re-encoded — played by one player (2026-12-08; 1080p at 23.976 only: it passed G1 to G3 on the LG BD350 and played on the Panasonic DP-UB150 with a disc of 1.0.0, 2026-12-10), widened in 1.3.0 (#6) to the seven rows of one table (1080p at 23.976, 1440×1080 anamorphic, 1080i at 25 and 29.97, 720p at 23.976, 50 and 59.94), **none of the new rows tried on a player**, ✅ **music
   in the menus** (2026-12-05, release 0.8.0, **experimental**): a sound file played again and again while
   a menu is shown, in a clip of 5 minutes at least since 1.0.0 — played by one player, which lost the
   selection each time the music started again (fixed in 1.0.0, not played since), ✅ **look of the
   subtitles** (2026-12-05, release 0.8.0): the size and the color of the subtitles drawn from a text,
   chosen for the disc, ✅ **Android
   application** (2026-12-05, release 0.7.0): a disc of the videos of the phone, compiled on the phone
   (`android/`: Kotlin and Compose, the core embedded by Chaquopy, `raster/` instead of Qt, ffmpeg built
   for the APK), its licenses shown by the application, ✅ **a safety net before a stable version**
   (2026-12-06, release 0.10.0): unsaved changes recovered after a crash, a journal and a dialog for
   the unexpected errors, a Help menu, project files opened by the system on Windows, macOS and Linux,
   and a project file that says anything refused on opening instead of fatal to the editor,
   ✅ **burning from BDStyler** (2026-12-06, release 0.11.0): a blank BD-R burned, closed and read back
   by BDStyler itself, from a dialog or by `bdstyler-cli burn` — an engine of its own on Windows and
   Linux, `hdiutil` followed on macOS (`burn/`), ✅ **modern interface** (2026-12-07, release 0.12.0):
   a second window laid out like an office suite — ribbon, panes of thumbnails and properties, File
   view, search of commands, light and dark —, the default one; the earlier window stayed as the legacy
   interface, one command changing between the two without restarting (the one window of 2.0 has since
   replaced both, item 17), ✅ **shapes, templates and colors** (2026-12-07, release 0.13.0): thirteen new
   shapes, five new templates and three variants of each, a main color for the modern interface and the
   animation of its tabs, ✅ **colors changed afterwards, templates of the user** (2026-12-07, release
   0.14.0): a palette of the menus and the variants of their template, and templates of one's own, saved,
   shared as `.bdtemplate` files and imported, ✅ **rewritable discs** (2026-12-07, release 0.15.0): a
   BD-RE burned too, formatted first when it is new, written over only once the user agreed, with the name
   of what it holds (`burn/volume.py`), ✅ **subtitle choice kept** (2026-12-07, release 0.16.0): the
   subtitles chosen with a menu button stay from one title to the next, and the plan names the titles
   where that track number is missing or is another one, ✅ **chosen subtitle track listed first**
   (2026-12-08, release 0.16.1): on the player, "off" held but a second track did not show; the title now
   plays a copy of its PlayList that lists the chosen track first, and the player shows it, ✅ **editor of
   projects on Android** (2026-12-08, release 0.17.0): a `.bdstyler` project opened, changed (menus,
   titles, disc and colors), saved and compiled on the phone (`bdstyler_android/editor.py` and its
   Compose screens) — never run on a device.
   **Left**: signing the applications (a certificate for Windows, an Apple Developer ID and notarization
   for macOS); the macOS and Linux applications and the Windows x64 one have only been through their
   self-test, in the CI; the Android application has been tried on one phone only, its editor never, and
   its speed has not been measured; the burn has been tried with one drive, on Windows, and with images of
   19.9 GB at most: never on Linux nor on macOS, never on a full disc. The English translations (interface and documentation)
   have only been reviewed by their author: a review by a native English speaker is still to be done. The
   German, Spanish and Italian catalogs were drafted with an AI assistant: a review by native speakers is
   still to be done too.
9. ✅ **A first stable version** (2026-12-09, release 1.0.0), after two release candidates tried on
   2026-12-08: the defects that the first player showed (C9, D1, D2, the buttons that it did not draw,
   the tracks chosen in a menu) no longer show there; the experimental options (video copy, music of a
   menu) were played there, and keep their label; the burn went through "Burn the disc…" on Windows, BD-R
   and BD-RE, and three BD-R lost at 4× brought its speed down to 2×. **Left**, and said by the README:
   discs played by more than one player, the restart of a menu's music played again; burns on Linux and
   on macOS, on a full disc, on more than one drive; the macOS, Linux and Windows x64 applications used by
   someone, the Android editor run on a device; the translations reviewed by native speakers; the
   applications signed, or the warnings of the systems accepted and documented.
10. ✅ **The editor and the tools around the disc** (2026-12-10, release 1.1.0): a gauge of the size of
   the disc, the picture of a title and the detection of chapters in the chapter editor, copies, disc
   folders and the verification of a disc in the burning, and, in the menu editor, a list of layers, rulers
   with guides, smart snapping and groups (the project file went to schema 4 with them). Nothing written on the
   disc changes: a test shows that guides and groups reach neither the plan nor the pictures. **Left**:
   burning copies, a folder and the verification of a disc ran on the simulated burner only; the detection
   of chapters ran with ffmpeg 6.1 only (the log of 8.1 and later is read as its sources show); the drag
   and drop of the layers list is tested with simulated events only; the Android editor neither edits
   guides and groups (it keeps them) nor detects chapters.
11. ✅ **A second player, and the PGS tracks of a video** (2026-12-10, release 1.1.1): a Panasonic
   DP-UB150 played a disc of 1.0.0 and passed the checklist but C11 — the PGS track copied from the video
   was not shown. Such a track is now extracted and written again by `bdmv/pgs.py` (`rewrite_pgs`), as the
   tracks BDStyler draws are (QUALIFICATION §5). **Left**: C11 played again on that player (its German subtitles were shown, in passing, on the
   discs of item 15; the checklist was not run) and on the LG BD350.
12. ✅ **macOS 13** (2026-12-11, release 1.2.0,
   [issue 29](https://github.com/pprriieeuurr/BDStyler/issues/29)): the macOS applications embed Qt
   6.11.3 and Python 3.14 (`constraints-macos.txt`), the last Qt for Python whose macOS wheels accept
   macOS 13; their build checks that nothing in them asks for a newer macOS (`tools/build_app.py`,
   "oldest macOS"). BDStyler was reported to work on a real macOS 13 on 2026-12-22.
   **Left**: whether that was on Apple silicon or Intel, and the other of the two applications there.
13. ✅ **Lines that keep receiving fixes** (2026-12-11, releases 1.0.1 and 1.1.2): since 1.0, each minor
   version has a branch (`1.0.x`, `1.1.x`) that receives the fixes of the later versions for one month
   after the publication of the version that follows it, **for one week since 2026-12-18, when the lines
   1.0 to 1.3 stopped** (`SECURITY.md`, the steps in `CONTRIBUTING.md`).
   1.0.1 has the fixes of 1.1.0 (a Ctrl drag in the menu editor) and of 1.1.1 (the PGS tracks of a
   video); 1.1.2 the one of 1.2.0 (the time left for the picture of a video). macOS 13 is not a fix and
   stays with 1.2.
14. ✅ **A search for defects** (2026-12-11, release 1.2.1): the whole program was gone through by
   reproduction — the model and the project files, the menu editor, the files given to it, the disc and
   the command line, the windows and the burn — and what was found is fixed there, each fix with the test
   that failed before it: the shape of the videos whose pixels are not square (`_SQUARE_PIXELS` in
   `bdmv/bdmvkit_writer.py`), the order of the words of a subtitle read from the right
   (`visual_order` in `gui/subtitle_raster.py`), chapters too close to be two on the disc
   (`models/validation.py`), an image that cannot be read when it is burned (`burn/readback.py`:
   `opened_image`), numbers that a project file cannot hold (`core/chapters.py`: `MAX_TIMECODE_MS`,
   `encoders/ffprobe.py`: `_QUANTITY_LIMIT`), a template read back before it replaces another
   (`core/user_templates.py`), and the smaller ones that the [CHANGELOG](../CHANGELOG.md) lists. **Left**: what
   [Compatibility and limits](advanced-guide/10-compatibility-and-limits.md#known-problems-of-160) names
   (a video whose sound starts before its picture, the size by which a PGS track is judged). The 1.1 and 1.0 lines have the
   same fixes in 1.1.3 and 1.0.2. Release 1.2.2 (2026-12-12) fixes two faults of the pictures made
   without Qt, met while the next version was being written: a border too wide for its box
   (`models/shapes.py`: `box_drawing`, `box_stroke_fits`) and the sign of a video in a button too small
   for it (`box_outline`); the 1.1 and 1.0 lines have them in 1.1.4 and 1.0.3.
15. 🟡 **Five discs of release 1.3.0 played in part** (2026-12-11, the work in progress, commit 38b3977, before the audio, loudness and copy work): a Panasonic DP-UB150 played five discs made with `tools/make_qualification_disc.py`: `--video-format 720` (720p at 50 images a second), `--cadence 25` and `--cadence 29.97` (1080i of whole pictures), `--interlaced` (an interlaced source, deinterlaced, on a disc at 23.976) and `--fields` (native 1080i at 25, the fields of the source kept). Each disc started and its movie played with its subtitles (the French ones, and the German ones to try the fix of item 11), with no delay and nothing odd noticed. **The checklists I, J, K and L were not run** (menus, chapters, audio switching and every row stay unchecked), so all of these features keep their **experimental** label. **Left, not tried on a player**: 720p at 23.976 and 59.94, native 1080i at 29.97, the fields built from a source at twice the rate of the disc, the copy without re-encoding of any format but 1080p at 23.976, a kept DTS or LPCM sound, the normalization of the volume, and every row of every checklist ([QUALIFICATION.md](QUALIFICATION.md)).
16. ✅ **The picture and the sound of the disc** (2026-12-12, release 1.3.0, issues 3, 4, 5, 6, 7 and 11): an
   interlaced video is deinterlaced per title before it is fitted (`bwdif`: `bdmv/plan.py: deinterlace_for`,
   `bdmv/video_chain.py`) or keeps its fields as real 1080i (`bdmv/field_coding.py`); the rate of the disc is
   a choice between 23.976, 25 and 29.97, and what becomes of a video at another rate is one table
   (`bdmv/rate_conversion.py`), the exact multiples being thinned at regular steps by a `select`; a disc can
   be 1280×720 (`bdmv/disc_format.py`); a DTS sound can be copied and a lossless one kept as LPCM
   (`models/enums.py: AudioMode`), and the bit rate of the AC-3 is a setting of the disc; the volume of the
   sounds that BDStyler encodes can be brought to −23 LUFS (`bdmv/loudness.py`, `bdmv/writer_loudness.py`);
   and what a copy without re-encoding takes is one table of seven rows (`bdmv/copy_rules.py`). The project
   file went to schema 5 (1.2.2 refuses a file of 1.3.0). A disc made from a project of 1.2.2 is the same as
   before, but for the interlaced videos (now deinterlaced), the titles that copy a video of one of the new
   formats (now copied) and, once the title is analysed again, the videos at a whole multiple of the disc
   rate. **Left**: what is labelled **experimental** stays so, and what item 15 says was not tried on a
   player was not (nor were the volume normalization and the AC-3 bit rate, which are not labelled, as they
   only change an ordinary AC-3 sound); a DTS-HD Master Audio track, which ffmpeg cannot make, is tested on
   the plan and the declaration only; the range of the loudness is measured, never enforced and not shown (a
   constant gain cannot change it); 1080p at 24 images a second, an interlaced video of 1440×1080 and field
   pictures are not copied; the application of Android was not started on a phone. Release 1.3.1
   (2026-12-12) fixes a drag at a zoom where the mouse moves by a whole number of pixels of the menu and a
   half, which changed the size of an element by rounding each of its edges on its own: at the release each
   element's place is rounded once (`gui/menu_editor/drag.py`: `DragSession.released`). After a release
   lost to the context menu (a right click while the button is held), at any zoom, a drag starts from the
   sizes of the model, and a drag that moves nothing puts the elements back where the model has them
   (`gui/menu_editor/scene.py`); the 1.2, 1.1 and 1.0 lines have the fixes in 1.2.3, 1.1.5 and 1.0.4. Release 1.4.0 (2026-12-13) adds the forced copy of a video (#30: `Title.copy_unchecked`, no schema change), which no player was tried with. Release 1.4.1 (2026-12-16) fixes what made it look as if it did nothing: its box stayed grey until the title was selected again (`gui/title_panel.py: _show_forced_copy`), a stream whose SPS announced another rate than the disc's was refused once the clip was made (`bdmv/video_copy.py: copy_problems` takes no rate from the stream when the copy is forced) and a refused copy was encoded without a word until the end of the build. A forced copy is now made or stops the compilation with a reason (`BdmvkitWriter._forced_copy_failure`), a refusal is announced when the clip is examined with the way to force it, and the plan, the report of the analysis and the list of titles (`core/media_import.py: title_status`, ⚠ for a forced copy, ✗ when the disc cannot take it) say that a copy is forced. The plan stops (`title.copy_forced_refused`) a forced copy that the disc cannot take and names the disc that would (`bdmv/copy_rules.py: rule_on_some_disc`); an application that has no box (Android) runs the plan inside `plan.without_forced_copy_box()` so that no message sends to it.
   Release 1.4.2 (2026-12-16): a gesture of the menu editor whose release was lost (a right click while
   the button is held, another window, a dialog) is given up, and the elements go back where the model has
   them (`gui/menu_editor/scene.py`: `MenuScene.cancel_gesture`; `view.py`: `MenuView.cancel_gesture`);
   the 1.3, 1.2, 1.1 and 1.0 lines have the fix in 1.3.2, 1.2.4, 1.1.6 and 1.0.5.
   Release 1.4.3 (2026-12-16): the progress bar of the compilation goes on while a copy that was refused
   once its clip is examined is encoded again, instead of standing at 80 % when every movie of the disc was
   to be copied (`bdmv/bdmvkit_writer.py`: `_ClipsBar` plans the bar again at each refusal, and
   `_after_the_clips` brings the writing of the disc and the ATS correction into what the clips leave of
   it); the 1.3, 1.2, 1.1 and 1.0 lines have the fix in 1.3.3, 1.2.5, 1.1.7 and 1.0.6.
   Release 1.4.4 (2026-12-18): the windows that report on a long operation hold on a small screen
   (`gui/screen_fit.py`: the compile, burn, diagnosis and error dialogs open inside their screen, their
   settings are put away while the operation runs where the screen cannot hold them with the progress, and
   scroll before it where the screen is too short for them alone), the main window is fitted to the screen
   after its geometry is restored (`MainWindow._restore_geometry`: Qt gives up on a geometry kept on a screen
   whose width is under 0.8 or over 1.25 times this one's), and `core/slots.py: plan_slot_removal` no longer
   leaves a disc that starts on nothing; the 1.3, 1.2, 1.1 and 1.0 lines have the fixes in 1.3.4, 1.2.6,
   1.1.8 and 1.0.7.
17. ✅ **One interface** (2.0, from its first beta, 2.0.0b1): the ribbon and the classic window replaced by
   one window, the same on Windows, Linux and macOS (`gui/shell/`, `gui/design/`), drawn from concept
   drawings: a title bar that BDStyler draws itself on Windows, a toolbar, the menus, titles and layers on
   the left, an inspector with tabs on the right, a File view instead of the File view of the ribbon and of
   the *New project* dialog of the classic window, and a theme, dark or light (from the second beta,
   2.0.0b2) or the system's, which is the default (it was the dark one in the betas), around a main color
   that the user chooses. The features of the disc are those of 1.6 (those of 1.4 in the betas: items 19
   and 20 are what releases 1.5 and 1.6 added) and what is written on a disc does not change, but for the
   pictures of the menus that use the effects of item 18. The Android application keeps its own screens
   on a phone and, from 2.0.0b2, has the window of 2.0 on a tablet (`TabletEditor.kt`); the effects are
   in its two editors from 2.0.0b3.
   **Left**: the new window tried by the people who use BDStyler, on macOS and Linux among others, and the
   tablet window run on a tablet.
18. ✅ **Graphic effects for the menu elements** (first in 2.0.0b3; stable since 2.0.0,
   [issue 19](https://github.com/pprriieeuurr/BDStyler/issues/19)): an outline around a
   text, a shadow under a text or a shape, a gradient in a shape, a shape turned by any angle, the opacity of
   an image, in the window of the computer and in the Android application (phone and tablet); worked out
   once for both renderers (`core/effects.py`) and flattened into the background picture of the menu. The
   project file went to schema 7, the one bump of release 2.0 (2.0.0rc1): the beta wrote the effects as
   schema 6, before release 1.5 took that number for the look of the subtitles, so a file of that beta is
   read and its effects kept, while releases 1.5 and 1.6 would open it and drop them when they saved it
   again, and every release before 2.0.0rc1 refuses a file of schema 7 (the row **Schema 7 for the
   effects**, section 3). The menus of earlier projects are drawn as they were, byte for byte; on a 720
   disc (item 16) the lengths of the effects follow the menu (`core/menu_scaling.py`). **Left**: a close
   look at such a menu on a player (test A4 of the qualification disc: one player has shown it, on
   2026-12-23, A4 not run); the Android screens run on a phone or a
   tablet, where a shape turned by another angle than a quarter turn keeps the frame of its box; the new
   texts reviewed by native speakers; no effect on a button, and no rotation of a text or of an image.
19. ✅ **The subtitles of the disc** (2026-12-18, release 1.5.0, issues 8, 9 and 10): the look of the subtitles
   that BDStyler draws from a text can be chosen (the outline, the margin, a black box that is **experimental**,
   the font on a computer, the color and the size of one track: `core/subtitle_look.py` holds the tables and
   `subtitle_style(disc, track=None)`, still the one place that maps the settings to a `SubtitleStyle`, and the
   two renderers share the layout of `subtitle_layout.py`); the picture subtitles of a DVD (VobSub) and of a DVB
   recording are converted to PGS (**experimental**: `encoders/sub2video.py` has ffmpeg scale each track onto the
   rectangle where the video picture lands, `bdmv/subtitle_geometry.py`, and write PNG files, `bdmv/pgs_bitmap.py`
   quantizes them with a deterministic median cut to at most 254 colors and a palette of its own for each
   screen, `bdmv/subtitle_timing.py` makes the times fit for the decoder model and `core/bitmap_subtitles.py`
   joins all this to the pipeline); `.ass`, `.ssa` and `.vtt` files are read by readers of our own
   (`subtitle_ass.py`, `subtitle_vtt.py`, `subtitle_files.py` for the suffixes), a track can be shifted in time
   (`subtitle_shift.py`, and `bdmv/pgs_offset.py` inside `rewrite_pgs` for a copied PGS track), marked as forced
   (**experimental**: `write_pgs(..., forced=True)`) and keep the colors and the places of an ASS script
   (**experimental**, written by the writer of the picture tracks). The project file went to schema 6 (1.4.4
   refuses a file of 1.5.0), the one bump of the release (2.0 takes 7 for the effects of item 18). A disc made
   from a project of 1.4.4 is the same as before, but for what 1.4.4 left out (picture tracks, `.ass`, `.ssa`
   and `.vtt` files) and for the forced flag that a video added now sets. The Compile disc dialog has two
   columns in the part that scrolls
   (`gui/compile_dialog.py`: the output and the encoding, and `gui/subtitle_look_box.py` with its preview), at least
   1000 px wide, which costs it no height. **Left**: nothing of this was tried on a player (sheets O, P and Q of
   [QUALIFICATION](QUALIFICATION.md) wait for one), whether a player shows a forced track while the subtitles
   are off is not known, the display definition segments of a DVB stream are not read, a screen has one object
   (no composition of two), and the ASS alpha, fonts, moves, fades, karaoke, drawings, rotation and scaling are
   not kept.
20. ✅ **The copy of a video, and what starts the disc** (2026-12-18, release 1.6.0, issues 31, 33 and 34): a
   film cut in open GOPs can be copied: the chapters of a copy go on key pictures, an IDR picture or an I
   picture that opens a GOP with a recovery point SEI message and its parameter sets (`bdmv/video_copy.py:
   VideoScan.chapter_entries`, `align_chapters`), a second copy of the clip writes the parameter sets in front
   of the key pictures when only that keeps two chapters apart (`bdmv/bdmvkit_writer.py:
   _repeat_parameter_sets`), and a forced copy of a video that starts on an I picture that is not an IDR
   picture makes that picture an IDR picture without encoding anything again (`bdmv/idr_start.py`,
   `bdmv/h264_headers.py`, called by `_start_on_idr`; two chapters that would meet are refused before it,
   `_refuse_before_conversion`); a title can start the disc (the box of the Title tab and the entry of the
   right-click menu of a title, `core/disc_start.py`, `gui/operations.py: set_disc_start`), and deleting the
   title or the menu that starts it puts the start back on the main menu (`gui/commands.py`, the Android
   editor). **Left**: no clip rewritten this way and no disc that starts with a title was tried on a player
   (section R of [QUALIFICATION](QUALIFICATION.md) waits for one for the title that starts the disc); the
   earlier lines keep refusing such a copy, and the fix of the deleted start goes to the 1.5 and 1.4 lines
   only, in releases of their own (the older lines are no longer followed).
   Release 2.0.1 (2026-12-22) has two fixes: the diagnosis reads the discs of other tools to their end
   (`diagnostics/bdparse.py`: a table of programs that starts with program 0, the menu that a remote shows
   over a movie), and the project editor of Android gives a subtitle track the number that it has on the
   disc (`editor.py`: `_subtitle_numbers`). The 1.6, 1.5 and 1.4 lines have them in 1.6.3, 1.5.4 and 1.4.8.
21. ✅ **Links in templates, and a project from the command line** (2026-12-22, release 2.1.0, issues 35 and
   36): a picture or a music of a template of the user can stay a link to its file, written beside the
   templates and never in the `.bdtemplate` (`core/template_links.py`); `bdstyler-cli templates` and `new`
   make a project from a template and videos (`core/quick_disc.py`); the music of a menu is read only in
   formats that hold their sound (`encoders/tools.py: SOUND_INPUT`). **Left**: the new boxes of **Save as
   template** have not been seen on a real screen, and no player has played a disc made from a project of
   `new`.
22. ✅ **The pop-up menu of a title** (2026-12-22, release 2.2.0,
   [issue 13](https://github.com/pprriieeuurr/BDStyler/issues/13), **experimental**): a title can have a menu
   that the Pop-up key of the remote shows over its movie, to change the sound or the subtitles, to reach a
   chapter, to go back to the main menu (`Title.popup`; `core/standard_popup.py` makes it from the title). It
   is edited like the other menus, in the window and in the Android editor, and the simulation opens it with
   the key P. BDStyler writes it itself, as a preloaded IG stream in a clip of its own that a sub-path of each
   PlayList of the movie names (`bdmv/popup.py`, `popup_stream.py`, `popup_clip.py`;
   [BLURAY_MENUS.md](BLURAY_MENUS.md) §10.4), since a player meets the pop-up menu that `bdmvkit` 0.8.0 writes
   only at the start of the movie. The judges read it back and run its buttons in each PlayList of the movie
   (`diagnostics/popup.py`), and VLC 3.0.24 showed it and obeyed its buttons. The project file went to
   schema 8 (2.1 refuses a file of 2.2.0), the one bump of the release. One player was tried with the disc of
   `--popup` (a Panasonic DP-UB150, 2026-12-23; [QUALIFICATION](QUALIFICATION.md) §5): it shows the menu and
   obeys its buttons, but those of the chapters did nothing, and have been corrected since. **Left**: no
   player has played the corrected ones; whether one that ignores the track numbers before a movie starts (the
   LG BD350) follows them during the movie, and what a copied video of another size than the menu gives
   (1440×1080) are not known; the Android screens run on a device; the new
   texts reviewed by native speakers; one page, no time-out, no mark on the track that plays.
