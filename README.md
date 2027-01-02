# BDStyler

### ⬇️ [Download the latest release](https://github.com/pprriieeuurr/BDStyler/releases/latest)

Installers for Windows, macOS and Linux, and the Android application: the files are under **Assets** on
that page, and [Download](#download) says which one to take. The
**[web site](https://pprriieeuurr.github.io/BDStyler/)** offers the one that fits your computer, with written
tutorials and the documentation.

[![CI](https://github.com/pprriieeuurr/BDStyler/actions/workflows/ci.yml/badge.svg)](https://github.com/pprriieeuurr/BDStyler/actions/workflows/ci.yml)

**Make Blu-ray discs with real interactive menus**, the way DVDStyler does for DVDs: import your videos,
draw the menus with the mouse, set chapters, audio tracks and subtitles, then compile a `BDMV/` folder and
an ISO image, and burn it on a BD-R or a BD-RE. Since 2.6.0 the disc can also be an **AVCHD disc on a DVD**,
and BDStyler burns DVDs too: both are **experimental**, no player has played such a disc and no DVD was ever
burned with it.

![BDStyler main window: the toolbar with the disc gauge; on the left the menu, the six titles and the layers; in the middle the main menu of a series being edited; on the right the properties of the selected “Play all” button](docs/images/main-window.png)

> [!WARNING]
> **Version 2.14.0.** With **Original sound**, a **TrueHD is now copied**, Dolby Atmos included, with an AC-3
> core that BDStyler makes from it (**experimental**, tried on no player), and an ffmpeg built without libx264
> is refused before anything is encoded ([issue 52](https://github.com/pprriieeuurr/BDStyler/issues/52)). **A disc of a project
> that already asked for the original sound of a TrueHD changes**: write it to a rewritable disc or a folder
> first. Project files do not change ([CHANGELOG](CHANGELOG.md)).
> 2.13.0 added what was asked for on the forum: the **outline and shadow of the text of
> buttons**, a **template applied to the project that is open** (**Apply to open project**), **chapters from a
> file** (OGM and Matroska chapters, ffmpeg metadata, lists of times or of frame numbers) and **what follows a
> menu after a set time** (**experimental**, never tried on a player); **Left** and **Right** now go from one
> row of a grid of buttons to the next. **Nothing of it has been tried on a set-top player, a phone or a
> tablet. The project file moved to schema 16.**
> 2.12.0 added **Add an empty slot**: a title that waits for its video, added by hand, so
> that a template can take more videos than you have yet
> ([issue 51](https://github.com/pprriieeuurr/BDStyler/issues/51)). The Android editor has it too (tried on
> no phone or tablet). Discs and project files did not change.
> 2.11.0 added a real **Play all** (a button plays several videos in a row), the **choice of the sound and
> subtitles by their language**, a **Resume** button and **slideshows of photos** (both **experimental**),
> the **import of DVDStyler projects** (**experimental**, not tried on projects made with DVDStyler) and, in
> the Android editor, the selection of several elements, copy and paste, the simulation and templates of
> your own. **Nothing of it has been tried on a set-top player, a phone or a tablet**. It also kept
> **Delete**, pressed in the **Title** tab, from removing an element of the menu. **The project file moved
> to schema 15.**
> 2.10.6 fixed subtitle lines missing at the end of a video whose sound starts before
> its picture (from a subtitle file, or a text, DVD or DVB track), and warns of the lines that a negative
> time offset takes before the first picture of a copied video; compile such a disc again if a line was
> missing at the end of its film. It also added **Analyze again** to the Android application.
> 2.10.5 fixed the names that BDStyler writes, such as “Depuis le début” or
> “Chapitre 10”, cut inside the buttons of chapter menus, or below or above their pictures, mostly in
> five columns: delete the pages of such a menu, generate it again, point at its new first page the
> buttons and the ends of videos that led to it, and compile again.
> 2.10.4 fixed a video that could not be put on a disc when its file has a very long
> title, of more than 255 bytes: the compilation failed (“Too long service or provider name”).
> 2.10.3 fixed PGS subtitles shown late when their track starts before the picture and
> the sound of its video, the first line of a video copied without re-encoding missing when its picture
> comes after its sound, a sound of a transport stream that starts late being converted to stereo or
> stopping the compilation, some keys pressed after an Undo acting on the menu or on another subtitle
> track, and the handles of a button hiding its number. Compile a disc again if its PGS subtitles
> showed late, or a line was missing at the start of a copied video; if a 5.1 that starts late came
> out in stereo, use **Analyze again** on its title first (on an Android application without that
> button, choose the same video again).
> 2.10.2 fixed the names that BDStyler writes, such as “Chapitre 1”, cut beside their pictures
> (“Chapit…”) in chapter menus of five columns, mostly on 720p discs: delete the pages of such a menu,
> generate it again, point at its new first page the buttons and the ends of videos that led to it, and
> compile again.
> 2.10.1 fixed chapters that could open a picture away from the one that the chapter
> editor shows, the arrows of the preview that could skip a picture, and the end of a video whose picture
> starts after its sound, which the editor could not reach. Compile a disc again for its chapters.
> 2.10.0 let **Generate the chapter menu…** put the chapter names below, right, left or above the
> pictures, and the **Style** tab set several selected items at once, in the applications for
> computers ([CHANGELOG](CHANGELOG.md)). The project file does not change.
> 2.9.3 fixed a video whose picture starts after its sound, as a television capture or an
> MKV can be: pictures could be lost and doubled all along the film, and some chapters landed a picture
> away. Compile such a disc again.
> 2.9.2 fixed saving a new project: it was proposed in the folder of BDStyler, where Windows refuses
> to write when BDStyler is installed for all users. It is now proposed in Documents or beside your last
> project, and the other file dialogs open in your folders too. It also fixed the arrows of the remote in a
> chapter menu with the text beside the picture.
> 2.9.1 fixed a video whose sound starts before its picture, as a television capture in a `.ts` can
> be: its last moment was missing from the disc and its chapters came early. Compile such a disc again. 2.9.0
> looked over the interface of the computer application: the mouse wheel no longer
> changes a value that you scroll past, Tab leaves the tables and the text box, a line shows where the keyboard
> is, both themes are easier to read, and several selected items are aligned, grouped or deleted from the
> **Properties** tab ([CHANGELOG](CHANGELOG.md)). The project file does not change.
> Since 2.8.3, a 1080 video at 25 or 29.97 pictures a second whose progressive pictures are coded as
> interlaced (PsF) can be copied without re-encoding, and **Force the copy** takes a truly progressive one at
> these rates (**experimental**, outside the Blu-ray standard, tried on no player). 2.8.2 fixed PGS subtitles
> of a `.ts`, `.m2ts` or `.mts` video that could show a few seconds early, a movie with many sound and
> subtitle tracks (7 sounds and 10 subtitles could be enough) that failed after all its encoding, and the
> console windows that opened during a compilation on Windows. New since 2.7: a menu with music can last **as
> long as you choose**, the music **faded in and out**; a **video can play behind a menu** (**experimental**,
> tried on no player); the **text of a video button** can be set **apart from its picture**, and **several
> elements resized at once** (on a computer). A project saved by 2.8 does not open in any earlier version.
> New since 2.6: a text or a button can **show the name of a video**, which it follows when the video is
> renamed, and the names can come from **a list**, a text file with one name per line (on the **New** page, in
> an open project or with `bdstyler-cli new --names`); the compiled discs can be suggested in **a folder of your
> choice**, and whether to also make an ISO image is remembered ([CHANGELOG](CHANGELOG.md)). 2.6.2 fixed a video
> coded as field pictures and copied with **Force the copy**, which could play at twice its speed, and a text
> that lost its no-break spaces when edited, and 2.6.1 what was typed in a field and not entered yet. New since
> 2.5: a disc can be made on a **DVD**, as an **AVCHD disc** (DVD-5 or DVD-9, for the Blu-ray players that read
> AVCHD), and BDStyler burns DVDs too. Both are **experimental**: no player has played such a disc and no real
> DVD has been burned (the burn was tried on a simulated drive only). 2.6.0 also fixed a series of copies that
> asked again and again about a refused disc.
> New since 2.4: **chapter pages can be the disc's menu**, without a main menu (on a computer); a **1080p video
> at 50 or 59.94 pictures a second** can be copied without re-encoding onto a Blu-ray disc (**experimental**,
> outside the Blu-ray standard, tried on no player); and three faults of the menus of a disc in Kodi 21 are
> fixed, such as a disc that stayed behind the busy wheel. New since 2.3: a title can have a **pop-up menu**,
> which the Pop-up key of the remote shows
> over the movie ([issue 13](https://github.com/pprriieeuurr/BDStyler/issues/13)); it is **experimental**, and one
> player has shown it. The templates use it, with the shapes, the effects and the frames of the videos, and four
> templates are new: no disc made from them has been played yet. New since 2.2: a menu can be **duplicated** ([issue 37](https://github.com/pprriieeuurr/BDStyler/issues/37)) and the menus
> **reordered** ([issue 38](https://github.com/pprriieeuurr/BDStyler/issues/38)), **selecting** several items
> works as one would expect ([issue 39](https://github.com/pprriieeuurr/BDStyler/issues/39)), and a button takes
> one of fifteen **shapes** ([issue 40](https://github.com/pprriieeuurr/BDStyler/issues/40)).
> New since 2.1: a button can show a **picture** instead of its rounded box, one for its
> three states or one for each ([issue 18](https://github.com/pprriieeuurr/BDStyler/issues/18)); a button
> that shows a title can show a **frame of its video** (**experimental**,
> [issue 1](https://github.com/pprriieeuurr/BDStyler/issues/1)); and the **pages of the chapter menu** of a
> title can be made for it ([issue 16](https://github.com/pprriieeuurr/BDStyler/issues/16)).
> New since 2.0: templates can keep pictures and musics as links to their files
> ([issue 35](https://github.com/pprriieeuurr/BDStyler/issues/35)), and the command line makes a project from a template and videos
> ([issue 36](https://github.com/pprriieeuurr/BDStyler/issues/36)).
> Since 2.0: a new interface (one window in place of the two of 1.x), dark or light as you
> choose, a window for an Android tablet and the graphic effects of the menus (an outline, a shadow, a gradient, a
> turned shape, a translucent image: [issue 19](https://github.com/pprriieeuurr/BDStyler/issues/19)):
> the discs it writes are those of 1.6.0 but for the menus that use an effect, a picture on a button, a
> frame of a video or a button of another shape, for the movies with a pop-up menu, for the discs on DVD,
> since 2.5.0, for what Kodi needs (the menu clips, large button pictures and the first milliseconds of a
> sound, tried on no set-top player), since 2.8.0, for the menus with a video behind them or a chosen
> length and, since 2.11.0, for the buttons that play videos in a row, choose by language or resume the
> film and for the slideshows, and what follows is about them.
> **A project saved by this version no longer opens in 2.10, in 2.9, in 2.8, in 2.7, in 2.6, in 2.5, in
> 2.4, in 2.3, in 2.2, in 2.1, in 2.0 or in 1.x** (the project file is at schema 15). The whole pipeline
> works and its output is read back by independent software (libbluray, VLC), but **only two set-top
> players have tried it**, an LG BD350 and a Panasonic DP-UB150.
> On the discs of the release candidate of 1.0.0, the LG passed every test of the qualification checklist
> but one: a menu with music blacked the screen and lost the button chosen each time its music started
> again — fixed in 1.0.0, which the Panasonic played without that fault and the LG has not played since.
> On a disc of 1.0.0, the Panasonic passed the checklist but one line too: it did not show a PGS subtitle
> track taken from the video — fixed in 1.1.1, and shown by the Panasonic on a disc of 1.3.0 (2026-12-12)
> ([QUALIFICATION §5](docs/QUALIFICATION.md)). What 1.3.0 adds to the picture and the sound is
> **experimental** (but for the normalized volume and the AC-3 bit rate, which only change an ordinary
> AC-3 sound, and which no player has played either): five discs of the work in progress (720p at 50
> images a second, the rates 25 and 29.97, a deinterlaced video, native 1080i at 25) started on the
> Panasonic and played their movie with its subtitles — the German ones, that PGS track, included — with
> no delay, **but their checklists were not run**. A disc with **DTS and LPCM sound** passed its checklist
> on that Panasonic, and on no other player (2026-12-12, sound going to a television: which speaker plays
> what was not checked). No disc with a normalized volume or one of the new copies has been played.
> What 1.5.0 adds to the subtitles has not been played either: the box behind the text, the DVD and DVB
> picture subtitles converted to PGS, the forced flag and the kept ASS styles are **experimental**; the
> look of the letters, the time offset and the new subtitle file formats change objects that a disc
> already has, and were not tried on a player. No disc that uses a forced copy (1.4.0), a chapter on an I
> picture that is not an IDR picture, a first picture made an IDR picture or a title that starts the disc
> (1.6.0) has been played either. What 2.2.0 adds to the menus has not been played either: the pictures on
> buttons, the frames of a video on buttons (**experimental**) and the generated chapter menus. Nor have the
> shaped buttons of 2.3.0. The pop-up menu has been shown by the Panasonic (2026-12-23 and 2026-12-25), with discs
> made before 2.4.0 was put together; the LG has not tried it.
> **No compatibility is promised** with other players: do not
> burn anything counting on it. Burning has been tried on Windows only, with one drive —
> and what 1.1.0 adds to it (copies, a disc folder, checking a disc) on the simulated burner of the tests
> only. The applications for Windows and Linux have only been started by the CI (BDStyler was
> tried from its sources, on Windows). BDStyler **was reported to work on macOS 13** (2026-12-22), for
> which the macOS applications are built since 1.2.0; the Macs of the CI run macOS 15, and no macOS 14 has
> started them yet. The project editor of the Android application has
> not run on a phone yet, and its tablet window has only been seen once, with the third beta. Please report
> what goes wrong. A project of the release candidate
> [2.2.0rc1](https://github.com/pprriieeuurr/BDStyler/releases/tag/v2.2.0rc1) opens in this version with its pop-up
> menus ([CHANGELOG](CHANGELOG.md)).

**New to BDStyler?** The [tutorials](https://pprriieeuurr.github.io/BDStyler/tutorials/) make a whole disc
with you, picture by picture. The [user guide](docs/user-guide/README.md) takes you from installing it to watching
your disc, step by step, in [English](docs/user-guide/en/README.md), [français](docs/user-guide/fr/README.md),
[Deutsch](docs/user-guide/de/README.md), [español](docs/user-guide/es/README.md) and
[italiano](docs/user-guide/it/README.md). The [advanced guide](docs/advanced-guide/README.md) and the
[reference](docs/reference/README.md) go further.

## Contents

* [Features](#features)
* [Download](#download)
* [Installation from source](#installation-from-source)
* [Usage](#usage)
* [Getting help](#getting-help)
* [Command line](#command-line)
* [Building the application](#building-the-application)
* [Development](#development)
* [Documentation](#documentation)
* [License](#license)

## Features

* **One interface**, new in 2.0 in place of the two of 1.x, the same on Windows, Linux and macOS: dark or
  light (or the system's), in the main color of your choice. At the top, the **File** button (the templates, the recent projects, and
  the project and its disc), saving, undo and redo, the **Edit** / **Simulation** switch and a search of
  commands (`Alt+Q`); under them, a toolbar that adds elements, videos and menus, arranges the selection,
  shows how full the disc may get, compiles it and burns an image or a folder. On the left, the menus as
  thumbnails, the titles and the layers of the menu; on the right, the **Properties**, **Title**,
  **Navigation** and **Style** tabs; at the bottom, the **View** button (grid, safe areas, rulers, panes,
  appearance, main color…) and the zoom. On Windows, BDStyler draws its own title bar (a preference gives the one of the
  system back); on macOS, the commands are also in the menu bar at the top of the screen.
* **Ready-made templates** at startup (and with **File → New**): a movie and its chapters, a
  movie and its extras, a series with a **Play all** button, a collection of memories, a disc that
  starts the movie right away, a concert cut into songs, a wedding, a birthday, a trip, a match, a show,
  a double feature, a gallery of videos, Christmas, a baby's first year — or an empty project. Each one
  comes in **three colorings**, previewed before you choose. Their buttons already lead to **video slots**:
  add your videos and they fill the slots in the order of their names (“Episode 2” before “Episode 10”),
  without touching the menus; a chapter menu gets its chapters, spread over a video that has none. Unused
  slots go away in one click, with their buttons. Since 2.4.0, their menus use the shapes, the effects and,
  on the cards of many of them, a frame of the video that a card plays, and every video of theirs gets a
  pop-up menu: all **experimental** (see above), and each can be taken off. Since 2.11.0, each video of the
  series, wedding, travel and baby templates goes back to the menu at its end, and **Play all** (**The whole
  trip**) plays them in a row (tried on no set-top player). Since 2.13.0, **Apply to open project** gives the
  project that you work on the menus of another template: its videos take the places of the template and keep
  their tracks, chapters and settings.
* **Video names that follow**: the heading and the video buttons of the templates show the names of the videos,
  and renaming a video rewrites them. A **list of names** (a text file, one name per line) names all the videos
  at once, also each time a project is made from a template; any text or button can be made to show a video's
  name.
* **Colors that can change at any time**: the **color palette** (**Style** tab, with nothing selected in the
  menu) lists the colors that the menus show, each one with what it paints; change one and it changes
  everywhere it is used. A project made from a template switches between its three colorings, previewed,
  whenever you like.
* **Your own templates**: **Save as template** (**File** view) keeps the menus of your project,
  with their images and music, and its titles as video slots to fill. A picture or a music can stay a link
  to its file, read again by each new project (a thumbnail made anew for each disc, for instance). Your
  templates are offered with the others, can be renamed or deleted, and are shared as `.bdtemplate` files:
  **Export…** writes one, **Import a template…** (or a drop on the window, or a double click where BDStyler
  is installed) adds one that you received. A template holds no video, photo, subtitle, chapter or pop-up
  menu: a slideshow becomes an empty video slot. Since 2.11.0, the Android editor keeps and shares them too
  (tried on no phone or tablet). Since 2.12.0, **Add an empty slot** adds video slots by hand, for a
  template with more videos than you have.
* **WYSIWYG menu editor** (1920×1080, or 1280×720 on a 720p disc): text, images, shapes (fifteen, from the rectangle to the heart, the
  star or the speech bubble) and buttons; **graphic effects** for what is not a button — an outline around
  a text, a shadow under a text or a shape, a gradient in a shape, a shape turned by any angle, an image
  more or less opaque — drawn into the picture of the menu, in full color (one player has shown some of
  them, not looked at closely yet), and an outline and a shadow for the **label of a button**, drawn in the
  pictures of the button, in its colors (tried on no player); moving, resizing (several selected elements together too, since 2.8.0),
  snapping (to the other items, the frame, the safe areas, the guides and the grid), rulers with guides you drag
  out of them, alignment and even spacing, grouping, a layers list (hide, lock, rename, reorder), copy and paste
  (from one menu or project to another), zoom, undo/redo.
  Since 2.13.0, a menu of the disc can also stop the playback, play a title or show another menu **once it has
  been shown for a set time** (**experimental, never tried on a player**).
  Each button takes one of these shapes, a rectangle by default (since 2.3.0; the label keeps the width of
  a rectangle; no player has shown one yet), and has its three states (normal, selected, activated), which can show
  **a picture** instead of its plain color (one for the three states or one for each, since 2.2.0; no player
  has shown one yet, and the qualification disc has a variant for it, `--image-buttons`:
  [QUALIFICATION](docs/QUALIFICATION.md)), or **a frame of one of your videos** (a title and an instant,
  taken by ffmpeg and burned in the background of the menu behind a transparent area of the button, since
  2.2.0, not in a pop-up menu; **experimental**, no player has shown one yet, and the qualification disc has a variant for it,
  `--thumbnails`: [QUALIFICATION](docs/QUALIFICATION.md)) — the text of such a button can then stand beside
  the picture instead of in it, since 2.8.0, **experimental** —, its
  remote-control navigation (manual or automatic) and its actions: play a title or a chapter, go to a menu,
  choose the audio track or the subtitles, by the number of the track or, since 2.11.0, by its
  **language**; since 2.11.0 too, **play several titles in a row**, and, on the menus of the disc, **resume**
  the video that was left (**experimental**, tried with libbluray). None of these three new actions has been
  tried on a set-top player. A **simulation mode** lets you try the disc as with a remote
  control: its menus, the movies they start (chapter by chapter, with the tracks chosen), what follows the
  end of each one, the Top Menu key and the Pop-up key, as the disc asks for them. On the disc, the buttons
  keep their colors: BDStyler itself chooses the 254 colors that it gives a Blu-ray menu, its flat areas
  exact.
* **Music in the menus**: a sound file (MP3, AAC, FLAC, WAV…) chosen in the properties of a menu is
  played while the menu is shown, again and again from its start; a short one is repeated on the disc
  until it lasts five minutes, as a player may black the screen for a moment each time it starts the
  music of a menu again. Since 2.8.0, you can choose how long the menu plays before it starts again, and
  fade the music in and out. An **experimental** option: the one player tried plays such a menu, its buttons
  and the tracks that they choose; that the button chosen stays chosen when the music starts again is
  fixed in 1.0.0 and has not been tried there yet.
* **A video behind a menu** (since 2.8.0, **experimental, never tried on a player**): the background of a menu
  can be a video that plays again and again behind its texts and buttons, covering the screen or fitted inside
  it; the menu's music is its only sound. Its clip takes room on the disc, up to about 445 MB for five
  minutes. The [qualification disc](docs/QUALIFICATION.md) has a variant to try it on a player,
  `--video-menu`.
* **Chapter menus made for you** (since 2.2.0): one command makes the pages of the menu of a title's chapters, a grid of buttons per page with **Previous**, **Back** and **Next**, in the look of your main menu, and brings them up to date when the chapters change (a button of the **Title** tab, and on Android); with pictures on the buttons, their names can stand beside them (since 2.8.0); no player has shown one yet, and the qualification disc has a variant for it, `--chapter-menus`: [QUALIFICATION](docs/QUALIFICATION.md). On a computer, they can also be the disc's only menu, without a main menu: **Previous** and **Next** then cross from title to title.
* **A pop-up menu for a title** (new in 2.4.0, **experimental, tried on one player**): the Pop-up key
  of the remote shows it over the movie, which goes on behind it. BDStyler makes it in one click from the
  title — a button for each sound track, subtitle track and chapter where there is a choice, one for each of
  the other videos, then the main menu, one that plays the title from the start and one that closes it —,
  and you change it like any other menu; a menu that you leave as it is, its colors and the outline and shadow
  of its labels aside, follows its title by itself. A track chosen there changes at once and stays chosen for
  the titles that follow, a chapter is reached without starting the movie again, and every button closes the
  menu. The simulation shows it (key `P`). BDStyler's own judges read such a disc
  back and VLC played it; the [qualification disc](docs/QUALIFICATION.md) has a variant to try it on a
  player, `--popup`.
* **Titles**: video import and analysis (`ffprobe`), Blu-ray compliance of each stream (✓ compliant,
  ↻ to convert), chapters (typed in, automatic every N minutes, taken from the video or from a
  **chapter file** (frame numbers, OGM, Matroska XML, ffmetadata), or **detected** at
  the black pictures, the silences or the scene changes of the video, in one step that Undo takes back;
  placed on the picture of the video, with a slider and steps of one picture), **deinterlacing** of an
  interlaced video (automatic from the analysis, or chosen for each title; an experimental choice
  writes real 1080i on a disc at 25 or 29.97 frames per second, from the fields of an interlaced video or
  from a progressive video at twice that rate; the fields kept were played in part on one player at 25
  frames per second, the others not tried), choice, order and
  language of the audio tracks, and what the disc does with the sound of each one: a compliant AC-3 track
  is copied and any other is converted to AC-3 (the default, as always), or, as an **experimental** choice
  that only one player has tried, **the original sound is kept** when the Blu-ray format allows it — a DTS,
  DTS-HD or TrueHD track is copied (a TrueHD, Atmos included, with an AC-3 core that BDStyler adds to it; no
  player has tried that), another lossless one (FLAC, ALAC, PCM) is written as multichannel LPCM, and what the
  format cannot carry (mono, 44.1 kHz, 7.1 LPCM at 24 bits, E-AC-3…) is converted, with the reason
  (the [qualification disc](docs/QUALIFICATION.md) has a variant with a DTS and an LPCM track,
  `--keep-audio`). On a DVD (AVCHD), a DTS is converted too, a TrueHD is written as LPCM when LPCM takes it,
  and LPCM is written at 48 kHz at most.
  An audio track chosen by its number with a menu button plays in every title started
  afterwards that has it (the disc remembers the number of the track, not its language), also on a set-top
  player that plays the first track listed whatever number is asked for. Since 2.11.0, a button can choose by
  **language** instead: each title then plays its first sound track of that language, whatever the order of
  its tracks, and a title without one plays its first sound track, which a warning says (tried on no player).
* **Subtitles**: the video's own tracks (text, PGS, or the pictures of a DVD or a TV recording) and subtitle
  files (SRT, ASS, SSA or WebVTT). Text is rendered to images and written
  in the Blu-ray format (PGS), italics, bold and top placement included, in the size (small, normal,
  large), the color (white or yellow), the outline (thin, normal, thick), the distance to the edge of the
  picture (small, normal, large) and, on a computer, the font chosen for the disc, with a **preview** in
  the Compile window; a **box behind the text** is an **experimental** option, and a track drawn from a
  text can have a color and a size of its own. A track can be shifted in time (in milliseconds, whatever its kind)
  and marked as **forced** (**experimental**: the flag of a forced subtitle is written on every picture, and
  whether a player shows it with the subtitles off is not known). An ASS or SSA track can keep **the colors and
  the places of its script** (**experimental**: several colors in one line, margins, `\pos`, scaled to the picture
  of the disc and never nearer to an edge than the margins of the disc; fonts, fades, moves and karaoke are not
  kept). No player has been tried with any of these looks, offsets or flags (qualification discs for them:
  `--subtitle-look` and `--subtitle-formats`, [QUALIFICATION](docs/QUALIFICATION.md)). The **picture subtitles of a
  DVD** (VobSub, `dvd_subtitle`) **or of a DVB recording** (`dvb_subtitle`) are **converted to PGS** when the
  disc is compiled, scaled onto the picture of the video with the colors they have (**experimental**, new
  in 1.5.0: tried only on streams made by ffmpeg's own encoders, not on real DVDs or recordings, and no
  player has played them; the XSUB subtitles of DivX files are still not burned; the qualification disc has
  a variant for them, `--bitmap-subtitles`). Subtitles chosen by their number with a menu
  button stay on from one title to the next (the disc remembers the number of the track, not its
  language), also on a set-top player that shows the first track listed whatever number is asked for. Since
  2.11.0, a button can choose them by **language** too: a title without subtitles in it keeps what it shows
  at start.
* **Slideshows of photos** (since 2.11.0, **experimental, never tried on a player**): a title can show photos
  (JPEG, PNG, WebP, BMP, TIFF or GIF) in place of a video, each for its own time, cross-faded or cut, with
  music of your choice repeated to the end; each photo is a chapter. The applications for computers make and
  change it (**Add a slideshow…**, a right click in the titles); the Android application shows one, and can
  put a video in its place.
* **Compilation from the interface** (`Ctrl+Shift+B`): preflight checks, encoding (ffmpeg / x264), `BDMV/`
  folder (`bdmvkit`), UDF 2.50 ISO image read back and verified (`udfkit`). Progress bar, estimated time
  left, log and immediate cancellation. The disc to burn on (BD-25 or BD-50, or, since 2.6.0, a DVD-5 or
  DVD-9 **AVCHD** disc, **experimental**: [AVCHD discs on
  DVD](docs/advanced-guide/02-video-and-audio.md#avchd-discs-on-dvd-experimental)), the **frame rate of the disc**
  (23.976, 25 or 29.97, with the rate that suits the videos suggested; 25 and 29.97 are written as
  1080i, played in part on one player, and the [qualification disc](docs/QUALIFICATION.md) has a variant
  at each rate to try them; also `--frame-rate` on `validate` and `compile`), the **video format** of the
  disc (1080, the default, or **720p, experimental, played in part on one player at 50 frames per second
  only**: movies and menus at
  1280×720, progressive, at 23.976, 50 or 59.94 frames per second, the menus converted with the format in
  one undo step; also `--video-format` on `validate`, `compile` and `inspect`, and a variant of the
  qualification disc, `--video-format 720`), the **AC-3 bit rate** of the sound that is converted
  (automatic, which is 192 kbit/s in stereo and 448 kbit/s from 6 channels as always, or 192 to
  640 kbit/s), the **loudness** of the disc (a box that brings every sound that is encoded to -23 LUFS,
  EBU R128: verified by software measurement, not tried on a player yet) and the encoding of
  the movies are chosen there, and kept in the project: standard quality (CRF 19, the default), high quality (CRF 17,
  larger files) or **fitted to the disc**, an average rate computed to fill it, with a warning below the
  6 Mbit/s advised for high definition. Before starting, the most room the disc may take is compared with
  the free space and with the disc chosen; once written, its real size is checked against it, and an ISO
  image is not started without room for it. A **size gauge** on the toolbar shows as you edit the most room
  the disc may take, against what the disc chosen holds (“≤ 18.4 GB / 25.0 GB”): an upper bound, hatched
  until the video is fitted to the disc, amber past 90 % of the disc — no disc filled close to its capacity
  has been burned yet —, with the sentences of the checks in its tooltip. Its menu chooses the disc and the
  quality of the video (one undo step), except while the Compile dialog is open. The properties of a menu
  also say whether the project can be compiled as it is (**Blu-ray check**), and if not, what to fix.
  A draft mode encodes quickly for trials (the disc is **not compliant**), whatever the encoding chosen.
  A compliant H.264 video can instead be **copied without re-encoding**, title by title, if it is in a
  format of the disc (1080p at 23.976, also in 1440×1080 with 4:3 pixels; 1080i at 25 or 29.97 on a disc at
  that rate, progressive pictures coded as interlaced (PsF) included; 720p on a 720p disc at its rate; on a
  DVD, at 16 Mbit/s at most, unless the copy is forced): an **experimental** option — the copy is examined
  picture by picture and re-encoded if it is refused. Only a 1080p copy at 23.976 has been tried on players (two): they
  played it without fault, its chapters and fast playback included; the other formats are **not tried on a
  player yet**, and the [qualification disc](docs/QUALIFICATION.md) has a variant for each (`--copy FORMAT`).
  The chapters of a copy go on the nearest key picture of the clip: an IDR picture or, in a film made with
  open GOPs, the I picture that opens a group of pictures. A video that fails the checks of a copy can still be
  copied if **Force the copy (at your own risk)** is ticked in the **Title** pane, and a film that starts in the
  middle of a group of pictures (it does not start on an IDR picture) then has its first picture made an IDR
  picture, without encoding anything again; what cannot be proved is refused. None of this has been tried on a
  player. A forced copy also takes a 1920×1080 progressive video at 25 or 29.97 pictures a second onto a 1080
  disc at that rate (its files declare 1080p), and one at 50 or 59.94 (level 4.2 and 40 Mbit/s of video at most) onto a
  1080 Blu-ray disc (never a DVD): both are **outside the Blu-ray standard**, were tried on no player either,
  and a player may refuse to play them.
* **Diagnose a disc** (**File → Diagnose a disc**, or the button that a successful compilation shows): a
  disc folder or an ISO image is read back by the independent judges of BDStyler — the files of a folder
  checked with one another or compared with the open project, the UDF structures of an image —, then
  opened by libbluray if ffprobe embeds it. The report says what the disc holds, what was verified and
  what is wrong; it does not prove that a player plays the disc.
* **Burn the disc**: BDStyler burns the ISO image of a compiled disc itself, on a blank **BD-R**, on a
  rewritable **BD-RE** or, since 2.6.0, on a recordable **DVD** (DVD+R, DVD+R DL, DVD+RW, DVD-R, DVD-RW;
  **experimental**). The **Burn the disc…** button of a successful compilation — or, for any image,
  **File → Burn an ISO image**, also in the menu of the toolbar's **Burn** button — opens a dialog that
  names the burners of the machine, says what the chosen one holds (a disc to burn and its size, what a
  rewritable disc already holds, or why that disc cannot be burned) and offers the speeds of the drive for
  it; **Automatic** goes up to 2× on a Blu-ray disc and 4× on a DVD (2× on macOS) and no faster, the careful
  choice. A new BD-RE is formatted first, once, with spare areas for defective blocks, and a new DVD+RW is
  formatted too; a rewritable disc that holds something is erased only once you agreed. The image is written,
  a BD-R or DVD±R is closed, then the disc is **read again in full and compared with the image, byte for
  byte**, and ejected. The dialog shows the progress, the speed and a log; **Stop the burn** stops it: a
  BD-R or DVD±R whose writing has begun is then lost, a rewritable disc can be burned again. With “Burn the
  disc at the end of the compilation” ticked before, the burn starts by itself as soon as the disc is
  compiled, if a disc to burn is in the drive (after your agreement if it would be erased). A draft is not
  offered for burning.
  **File → Burn a disc folder…** (and the **Burn the disc…** button of a compilation that made no ISO image)
  burns a disc folder, the one that holds `BDMV`: BDStyler first writes the ISO image of the folder, as a
  temporary file as big as what the disc holds (the disk needs that room, and the pass takes a while before
  the drive starts), burns it and **erases it**, whatever the end. That image is what the disc is compared
  with, not the folder; the burn of a folder has been tried on the simulated drive only. The dialog's
  **Copies** box burns the same image on several discs in a row (the burner ejects each disc and the burn
  resumes by itself once another disc is put in: the disc that was just burned, put back at once, is not
  taken for it), and **Verify a disc** reads a disc that was burned before and compares it with the ISO
  image, writing nothing — both tried on the simulated drive only, like `bdstyler-cli burn --copies` and
  `--verify-only`. On Windows and Linux, BDStyler commands the drive itself
  (SCSI commands: nothing else to install; on Linux, a disc that the desktop mounted is unmounted first);
  on macOS it starts `hdiutil` and follows it, which erases a rewritable disc only with
  `bdstyler-cli burn --overwrite`. **What has been tried**: on Windows, with one burner (an
  HL-DT-ST BU40N on USB) and CMC Magnetics discs of 25 GB, four BD-R were burned and verified with images of
  313 MB, three of them then read back file by file through the system and opened by libbluray; and BD-RE
  were formatted, burned and verified, written over again and again with images of up to 19.9 GB. Three
  BD-R of the same make were lost at 4×: the drive refused their first sector, and the discs written again
  at once did not serve. A BD-R whose first sector is refused is therefore not written again — take a new
  one — and the automatic speed stopped at 2× ([QUALIFICATION §2](docs/QUALIFICATION.md)). A disc filled to its capacity has not
  been burned yet. **On Linux and on macOS, no disc has been burned yet.** **No DVD was ever burned**: the
  DVD commands were only checked against a simulated drive, so take a rewritable disc for a first try. No CD,
  DVD-R DL, DVD-RAM or DVD+RW DL is burned. For those, or if the burn fails on your drive,
  **System tool…** hands the image to the burning tool of the system instead (the Windows Disc Image
  Burner; Brasero, K3b or Xfburn on Linux; `hdiutil` in a Terminal window on macOS), which burns in its own
  window.
* **[Command line](#command-line)** (`bdstyler-cli`): make a project from a template and videos or from a
  DVDStyler project, check a project, compile it, read a finished disc back or burn its image, without the
  window — for scripts.
* **`.bdstyler` projects** (JSON) that move along with their videos; recent projects. A project opens
  when it is dropped on the window, or by a double click where BDStyler is installed (Windows installer,
  macOS application, Debian package).
* **Import of DVDStyler projects** (since 2.11.0, **experimental**): **Import a DVDStyler project…** (**File**
  view, **Open** page) makes a BDStyler project from a `.dvds` file, with its videos and chapters, its menus
  and buttons, and lists what could not be converted as it was; `bdstyler-cli import-dvdstyler` does the same.
  It was written from DVDStyler's file format and has not been tried on projects made with DVDStyler. The
  Android application does not have it.
* **Unsaved changes are not lost**: while a project has unsaved changes, BDStyler puts a copy of it aside
  every minute — never over the project file. After a crash, a power cut or a killed process, the next
  start offers to open that copy, to delete it, or to decide later.
* **Errors are told, and nothing is sent**: an unexpected error shows a dialog with the details to copy
  into a report instead of passing in silence, and BDStyler keeps a journal of what it did
  ([Getting help](#getting-help)).
* **Interface in English, French, German, Spanish and Italian**: the system language by default (English
  for any other language), changeable in the Preferences.
* **Standalone application** for Windows, macOS and Linux, built with PyInstaller, that checks itself.

## Download

Each [release](https://github.com/pprriieeuurr/BDStyler/releases/latest) offers BDStyler ready to use,
Python and Qt included:

| System | Installer | Portable |
|---|---|---|
| Windows 10 (1809 or newer) or 11, x64 | `BDStyler-<version>-windows-x64-setup.exe` | `BDStyler-<version>-windows-x64-portable.zip` |
| Windows 11 on Arm | `BDStyler-<version>-windows-arm64-setup.exe` | `BDStyler-<version>-windows-arm64-portable.zip` |
| macOS 13 or newer, Apple silicon | `BDStyler-<version>-macos-arm64.dmg` | |
| macOS 13 or newer, Intel | `BDStyler-<version>-macos-x64.dmg` | |
| Linux x64: Ubuntu 22.04 or Debian 12, or newer (glibc 2.35) | `bdstyler_<version>_amd64.deb` | `BDStyler-<version>-linux-x64.tar.gz` |
| Linux Arm64: Ubuntu 24.04 or Debian 13, or newer (glibc 2.39) | `bdstyler_<version>_arm64.deb` | `BDStyler-<version>-linux-arm64.tar.gz` |

`SHA256SUMS.txt` gives the SHA-256 sum of each file. **ffmpeg is not included**: install it, built with
`libx264`, and point to its folder in the Preferences (**File → Preferences**) if it is not on the
`PATH`.

**Earlier versions keep receiving fixes for a week.** Each minor version (1.4, 1.5…) receives the fixes of
the later ones that apply to it, in patch releases, for one week after the publication of the version that
follows it: [SECURITY](SECURITY.md#supported-versions) lists the lines and their dates. It was one month
until 2026-12-18, and the 1.0 to 1.3 lines stopped that day. New features only come with the latest release.

* **Windows**: the installer works without administrator rights (for you alone) or for all users, and can
  open `.bdstyler` projects and `.bdtemplate` templates with BDStyler. The portable version is a folder to
  unzip anywhere: start `BDStyler.exe`.
* **macOS**: open the disk image and drag BDStyler to Applications; `.bdstyler` projects and `.bdtemplate`
  templates then open with it.
* **Linux**: `sudo apt install ./bdstyler_<version>_amd64.deb ffmpeg` installs ffmpeg and BDStyler, with
  its entry in the menu and the `bdstyler` and `bdstyler-cli` commands, and tells the file manager that
  BDStyler opens `.bdstyler` projects and `.bdtemplate` templates. Elsewhere, unpack the archive and start
  `BDStyler/BDStyler`: it uses the OpenGL, EGL and X11 (or Wayland) libraries of your desktop. Before
  2.1.3 (on the earlier lines, before 2.0.5, 1.6.6, 1.5.7 and 1.4.11), BDStyler cannot use the ffmpeg of
  most recent Linux systems.
* **Android** 8 or newer, arm64 (`BDStyler-<version>-android-arm64.apk`, in the releases since 0.7.0):
  a disc of the videos of the phone, and, from 0.17.0 on, an **editor of `.bdstyler` projects**. For a quick disc, choose up
  to 8 videos and a template, change the name of the disc and the texts of its menus: the phone compiles
  the ISO image into `Download/BDStyler`, checks the disc with the judges of “Diagnose a disc”, and you
  burn it on a computer. The compilation takes about as long as the videos, often longer, and goes on with
  the screen off. The **editor** opens a project made on a computer, makes one from a template, or takes
  over the quick disc above, then changes its menus (texts, images, shapes and buttons, moved and resized
  with a finger; their colors, their graphic effects, actions and navigation; their music and its fades, a
  looping video behind them, the length of their clips, the text of a video button beside its picture), its
  titles (videos, chosen or analyzed again, chapters, audio tracks, subtitles, pop-up menu) and the settings
  and colors of the disc, with undo and redo, and compiles it. Since 2.11.0, several elements are selected
  and moved at once and copied between menus and projects, **Simulate** tries the disc with a remote control
  (the films are told in words, not played), and templates of your own are saved, imported and shared as
  `.bdtemplate` files. A project saved back keeps the paths that the computer reads; a file missing on the
  phone is searched for by its name, or chosen by hand (a file that Android gives no path to is copied into
  `Download/BDStyler/Media`). Not there: grouping elements, burning, making a slideshow and importing a
  DVDStyler project. **The editor has not been used on a phone yet** (its screens are only compiled
  and checked by lint): keep a copy of a project before saving over it. A sample disc (a film of 4 seconds
  that it makes, with subtitles and a menu) checks that the core of BDStyler runs on the device, with the
  ffmpeg that it carries. Its “Licenses” screen shows the license of every component it embeds.
  In a window at least 840 dp wide and 480 dp high (a tablet held in landscape, whatever the device) the
  editor is **the window of 2.0**, redrawn for a finger, dark or light: the title bar with its search of
  commands, the toolbar with the gauge of the disc, the menus, titles and layers on the left, the menu
  with its zoom in the middle and the inspector on the right, and the whole application in its colors.
  It makes the same changes to the same projects as the editor of the phone. Not there, compared with
  the computer, among other things: the grid and the safe areas, the rulers and guides, grouping elements,
  burning, and a main color other than blue. A smaller window (a phone, a tablet held
  upright, split screen) keeps the three tabs of the editor. **A tablet has shown it once, with the third beta; no whole project has been reported edited on one, and this version has not run on one.**

**Where BDStyler keeps its own files**: its preferences (`settings.json`), its journal (`logs/`), the
copies of unsaved changes (`recovery/`), your templates (`templates/`), the links of their pictures and
music (`template-links/`) and the images and music of the projects made from them (`template-files/`) are
in one folder — `%APPDATA%\BDStyler` on Windows,
`~/Library/Application Support/BDStyler` on macOS, `~/.config/bdstyler` on Linux (or under
`$XDG_CONFIG_HOME`). The `BDSTYLER_CONFIG_DIR` environment variable names another folder, for a portable
installation. Uninstalling BDStyler leaves that folder in place.

**The applications are not signed** with a publisher certificate:

* **Windows**: SmartScreen says “Windows protected your PC”: **More info → Run anyway**. Where **Smart App
  Control** is on, Windows refuses unsigned programs and offers no exception: install BDStyler from source
  there (below).
* **macOS**: the first opening is refused (“Apple could not verify…”): in **System Settings → Privacy &
  Security**, click **Open Anyway** next to the message about BDStyler, once.
* **Android**: the APK is signed with the key of the project, but does not come from Google Play: Android
  asks once to let your browser or your file manager install unknown apps. From 0.7.0 on, each version
  installs over the previous one.

Each package is built, installed and started (self-test) by the continuous integration on its system; the
Debian packages are also installed on a clean Debian (the x64 one on a clean Ubuntu too), where they
compile a disc. Beyond that, the Linux version has not been used by anyone yet; the macOS one was reported
to work on macOS 13 (2026-12-22). The APK is only built there: the same ffmpeg, linked statically, compiles the
sample disc of the application in an emulator. The application itself has been tried on one phone, before
it had an editor.

## Installation from source

Requirements:

* **Python 3.11 or newer**;
* **ffmpeg and ffprobe**, built with `libx264`, for analysis and compilation: on the `PATH`, or in a folder
  set later in the Preferences.

```powershell
git clone https://github.com/pprriieeuurr/BDStyler.git
cd BDStyler
python -m venv .venv
.\.venv\Scripts\python -m pip install -e . -c constraints.txt
.\.venv\Scripts\python -m pip install --require-hashes --no-deps -r requirements-disc.txt
.\.venv\Scripts\python -m bdstyler
```

`constraints.txt` keeps Qt for Python at the version that the continuous integration tests. On macOS 13,
which that version refuses, use `constraints-macos.txt` instead, with Python 3.14 or older: the Qt of the
macOS applications. The second install adds `bdmvkit` and `udfkit`, the two libraries that write the disc and the ISO image.
Without them you can design menus, but not compile. They are pinned to an exact version and verified by
SHA-256 hashes.

BDStyler is developed on **Windows**; the continuous integration also runs its tests on Linux and macOS,
where the same commands use `.venv/bin/python`.

## Usage

1. **At startup** (or with **File → New**), pick a template (one of BDStyler's, in its colors, or one of
   yours) or the empty project, then **Add videos** (on the toolbar, or drop the files on the window): the
   videos fill the free slots of the template first, in the order of their names, then become new titles,
   each one analyzed right away (tracks, chapters, compliance). Double-click a free slot in the list of the
   titles, on the left, to choose its video alone; **Remove the empty slots**, above that list, takes out
   the slots left over and the buttons that lead to them. **Add an empty slot**, above that list too, adds
   a title that waits for its video.

   ![The templates in the File view: an empty project and fifteen templates, the “Series” one selected with what it holds and its three colorings, and the buttons that import a template and apply the selected one to the open project](docs/images/start-page.png)

2. Click a title in the list on the left: the **Title** tab on the right sets its chapters, audio tracks
   and subtitles, and makes its pop-up menu. A right click in that list also adds a slideshow of photos
   (**Add a slideshow…**, experimental).

   <details>
   <summary>The Title tab of a video with four chapters, two audio tracks and two subtitle tracks</summary>

   ![The Title tab of “Day 1”: what follows it, its four chapters, and its audio and subtitle tracks with what becomes of each on the disc](docs/images/title-panel.png)

   </details>

3. Compose the main menu: add a text, an image, a shape (**Shape** lists them) or a button from the
   toolbar, and set the background of the menu, a color, a picture or a looping video (the **Background** row
   under the layers). For each button,
   the tabs on the right set what it does (**Properties**), how it looks in its three states (**Style**) and
   where the remote-control arrows lead from it (**Navigation**). With nothing selected, **Style** shows the
   colors of the menus. **Simulation** (the switch at the top, or F5) lets you try the disc with the remote
   control: arrows and Enter in the menus, Home for the Top Menu, P for the pop-up menu of a movie, Page Up
   and Page Down for the chapters of a movie, End for its end. A movie shows over the menu with its
   chapters and its tracks, and the status bar says what each key did.

   <details>
   <summary>The color palette: change a color everywhere, or switch to another coloring of the template</summary>

   ![The color palette of the series: the three colorings of its template, each color of the menus with what it paints, and the main menu in these colors](docs/images/color-palette.png)

   </details>

   ![The simulation mode: the first title started from the menu and stopped at its second chapter, with the chapters, the tracks chosen and the keys of the remote control](docs/images/simulation.png)

4. **Compile** (the button of the toolbar, or `Ctrl+Shift+B`): the disc folder and the ISO image are
   suggested next to the project, or in the folder chosen for your discs (the star of the window, or
   **File → Preferences**), and BDStyler remembers whether you make an ISO image. Once the disc is written, **Diagnose the disc** reads it back and
   compares it with the project (**File → Diagnose a disc** does it for any disc folder or ISO image).

   ![The Compile disc dialog once the disc is written: the checks, the log, and the buttons to open the folder, diagnose or burn the disc](docs/images/compile-dialog.png)

   ![The diagnosis of that disc: what it holds, the checks of the independent judges, and what libbluray makes of it](docs/images/diagnosis.png)

5. **Burn the disc…**, in the same dialog: put a blank BD-R or a BD-RE in the burner (a recordable DVD for
   a DVD-5 or DVD-9 disc) — the dialog sees it by itself —, keep the automatic speed and the verification,
   and click **Burn** (before it erases a rewritable disc that holds something, BDStyler asks). The disc is
   written, a BD-R or DVD±R is closed, then it is read again and compared with the image, and ejected; the
   first megabyte can take half a minute, while the drive adjusts its laser. **System tool…** opens the
   burning tool of your system on the image instead, and any other burning software does as well.

   ![The Burn the disc dialog while it writes: the burner and its blank BD-R, the speed, the verification and the ejection, the progress and the log](docs/images/burn-dialog.png)

## Getting help

**File → Help** shows the version of BDStyler that you have, and leads to the documentation on the
[web site](https://pprriieeuurr.github.io/BDStyler/docs/), in the language of the interface (**Online
documentation**: F1, or ⌘? on a Mac; up to version 2.1.1, it opens this page), to the newest release
(**Latest version online**: compare its version with yours; BDStyler itself never goes on the network), and
to the page where a problem is reported (**Report a problem…**).

* **A project that was not saved**: if BDStyler or the computer stopped while a project had unsaved
  changes, start BDStyler again: it offers the copy it had put aside. **Recover** reopens the project as
  it was, without touching its file — save it to keep it —, **Later** asks again at the next start.
* **An unexpected error**: the dialog that says so shows what happened; **Copy details** puts it on the
  clipboard, for a report.
* **The journal**: **File → Help → Open the log folder** shows `bdstyler.log` (what BDStyler did: the
  projects opened and saved, the steps of each compilation, every unexpected error; older files are
  numbered `.1` to `.3`) and `crash.log` (what Python could still say if the program died for good). These
  files stay on your computer: **nothing is ever sent**. They name the files and folders you worked on:
  read them before attaching them to a report.

A useful report says what you did, what you expected and what happened, with the version of BDStyler, your
system and, for a disc that a player refuses, the make and model of the player and what
**File → Diagnose a disc** says about the disc. See [CONTRIBUTING.md](CONTRIBUTING.md), and
[SECURITY.md](SECURITY.md) for a security problem.

## Command line

`bdstyler-cli` makes a project from a template and videos, or from a DVDStyler project, and does without
the window what the **Compile disc** dialog does, to script a whole disc, to check it or to burn it:

```powershell
bdstyler-cli templates                                # BDStyler's templates that take videos, and yours
# a project from a template and videos, the slots left empty removed:
bdstyler-cli new season.bdstyler ep1.mkv ep2.mkv --template series
# a project from a DVDStyler project (experimental):
bdstyler-cli import-dvdstyler holiday.dvds --out holiday.bdstyler
bdstyler-cli validate movie.bdstyler                  # can it be compiled? what blocks, what is degraded
bdstyler-cli compile movie.bdstyler --out DISC --iso movie.iso
bdstyler-cli inspect DISC --project movie.bdstyler > report.json
bdstyler-cli burn --list-drives                       # the burners of the machine, and their disc
bdstyler-cli burn movie.iso                           # burn the image on the disc in the burner, verify it
bdstyler-cli burn movie.iso --verify-only             # read a disc burned before and compare it with its image
bdstyler-cli burn movie.iso --copies 3                # three discs in a row, changing the disc between two
bdstyler-cli burn DISC                                # burn the disc folder (the one that holds BDMV) through a temporary image
```

* `templates [TEMPLATE] [--json]` names BDStyler's templates that take videos, and all of yours; with a
  template, its menus, with the pictures, texts and linked files that `new` can change, numbered.
* `new PROJECT VIDEO... --template TEMPLATE` makes a project from a template: the videos take its slots in the
  order of their names, the slots left empty are removed, and its linked files are used. Options set the
  name, the disc, the quality, the frame rate, the video format and the size and color of the subtitles,
  replace backgrounds, musics, pictures and texts, put videos behind menus, set how long a menu plays and
  the fades of its music, and add subtitle files; `new --help` lists them
  ([the command line](docs/advanced-guide/07-command-line.md#new-a-project-from-a-template-and-videos)).
* `import-dvdstyler FILE.dvds --out PROJECT [--overwrite] [--language CODE] [--json]` makes a project from a
  DVDStyler project (**experimental**, not tried on projects made with DVDStyler): its videos and chapters,
  its menus and buttons, and the list of what could not be converted as it was.
* `validate PROJECT [--iso] [--json]` runs the checks of the dialog: errors, warnings, how the movies will be
  encoded and whether the disc chosen in the project holds them. With `--iso`, the ISO image is wanted too,
  so what it lacks blocks as well.
* `compile PROJECT --out FOLDER [--iso IMAGE] [--draft]` writes the disc folder (empty or missing), and its
  ISO image with `--iso`; the progress goes to the error output. **Ctrl+C** stops it and removes what it
  wrote. `--draft` encodes fast, but not to the Blu-ray specification: for a test, never for burning. The
  disc and the encoding of the movies are those chosen in the project (“Compile” dialog).
* `inspect DISC [--project PROJECT]` makes the diagnosis of **Diagnose a disc** and writes it as JSON: a
  disc folder is read back by the independent judges of BDStyler, which check its files with one another
  or, with `--project`, compare it with what the project asks (`checks`, `compared`); an ISO image gets its
  UDF structures checked (`udf`); for both, `libbluray` says what libbluray makes of them, if ffprobe
  embeds it. `problems` lists everything found wrong. The progress goes to the error output; **Ctrl+C**
  stops the reading.
* `burn IMAGE [--drive DRIVE] [--speed SPEED] [--overwrite] [--no-verify] [--no-eject] [--saved-settings]`
  burns an ISO image
  on a blank BD-R, on a BD-RE or, since 2.6.0, on a recordable DVD (experimental), as **Burn the disc** does:
  the image is written (a new BD-RE or DVD+RW is formatted first), a BD-R or DVD±R is closed, the disc is read
  again and compared with the image, then ejected; the progress goes to the error output. A rewritable disc
  that holds something is erased only with `--overwrite`. `--drive` names the burner (`D:`, `/dev/sr0`), as
  `burn --list-drives` lists them; without it, the burner is the one whose disc the image fits on, then one of
  the image's family (a Blu-ray image on a Blu-ray disc, an AVCHD one on a DVD), then one that erases nothing;
  when no disc seen suits, the burners still looking at theirs are waited for. The speed goes up to 2× on a
  Blu-ray disc and 4× on a DVD (2× on macOS) and no faster unless `--speed` asks (`4`, `6`…, `max`).
  `--saved-settings` takes the burner, the speed and the ejection of the last burn of the window instead,
  where the options do not say.
  **Ctrl+C** stops the burn: a BD-R or DVD±R whose writing has begun is lost, a
  rewritable disc can be burned again. `burn IMAGE --system-tool` opens the burning tool of the system on the image
  instead, and returns at once: the burn is started and followed in the window of that tool (on macOS,
  `hdiutil` in a Terminal window, which burns as soon as a disc is in the drive).
  `burn IMAGE --verify-only` burns nothing: it reads back the disc that was burned before (without
  `--drive`, that of the first burner with a written disc of the image's family, large enough when the
  burner tells its size; a pressed DVD comes last) and compares it with the image, sending only read commands; the disc is ejected unless
  `--no-eject` is given. macOS refuses it (`hdiutil` only verifies while it burns).
  `burn IMAGE --copies N` burns N discs in a row: each disc is ejected, then the command waits for another
  one, and does not take for it the disc it has just burned, put back at once (a closed BD-R or DVD±R is
  refused, a rewritable disc is not written over; one that was seen out of the drive counts as another disc,
  and is burned again with `--overwrite`: do not put the same one back); a failed copy, a disc that cannot be
  closed or Ctrl+C ends the series and says how many discs were burned. macOS, where the disc cannot be looked
  at, burns one copy at a time.
  `burn FOLDER` burns a disc folder (the one that holds `BDMV`) like an image: BDStyler writes its ISO image
  first — one for all the copies, as a temporary file as big as what the disc holds, beside the folder if the
  volume has the room, else in the temporary folder of the system —, burns it, and erases it whatever the
  end (burn failed, Ctrl+C). The disc is compared with that image. `--verify-only` takes no folder: an
  image made later differs from the one that was burned (each carries the time it was made, to the second),
  and the one that was burned is gone. `burn FOLDER
  --system-tool` keeps its image, `NAME.iso`, beside the folder for the tool of the system to burn, and
  tells you to erase it afterwards.
  Like the rest of the burning, these were tried on the simulated drive only.

Exit codes: 0 success; 1 the project cannot be compiled, its compilation failed, the disc has problems,
the burn failed or cannot be done, no burning tool could be opened, or the DVDStyler project holds neither a
video nor a menu; 2 invalid command line, unreadable project (a DVDStyler one included), image, folder or
burner not found, project that `new` or `import-dvdstyler` cannot make;
130 interrupted. The messages follow the language of the
Preferences, and `--help` details each command. `bdstyler-cli.exe` is next to `BDStyler.exe` (the
installer does not add its folder to the `PATH`), in `BDStyler.app/Contents/MacOS/` on macOS, next to
`BDStyler` in the Linux archive; from source, `bdstyler-cli` or `python -m bdstyler.cli`.

## Building the application

`tools/build_app.py` uses PyInstaller to build the application, Python and Qt included, for the system and
the architecture it runs on: `dist/BDStyler/` (`BDStyler.exe` on Windows, `BDStyler` on Linux, with the
`bdstyler-cli` command line next to it) or `dist/BDStyler.app` on macOS. It then checks it: expected files,
then the application actually started with `--self-test` (modules, image plugins, translation catalogs,
main window, templates, embedded versions, native Qt platform), then `bdstyler-cli` (its version, and an
empty project that it must refuse). `tools/package_app.py` then makes the packages of the
[Download](#download) table in `packages/`; the Windows installer needs
[Inno Setup](https://jrsoftware.org/isinfo.php) 6.3 or newer. On macOS, the application accepts the oldest
macOS that the installed Qt for Python does: the continuous integration builds it with Python 3.14 and the
Qt of [`constraints-macos.txt`](constraints-macos.txt), for macOS 13, and the build fails if Qt, Python or
another library of the bundle asks for a newer one.

```powershell
.\.venv\Scripts\python -m pip install --require-hashes --no-deps -r requirements-disc.txt -r requirements-package.txt
.\.venv\Scripts\python tools\build_app.py
.\.venv\Scripts\python tools\package_app.py
```

* The application only starts on the system and the architecture that built it; on Linux, with a C library
  at least as recent as the build machine's.
* `licences/` in the application gathers the license texts of the embedded components, with an inventory
  (`README.txt`) that says where their source code is.
* The continuous integration does the same on each system for every change, then installs each package and
  starts the installed application (`build_app.py --installed`); for a `v*` tag, it attaches the packages
  to the release.
* On the development machine (Windows 11 Arm64), Smart App Control sometimes refuses the unsigned executable
  that was just built: the build is then reported as “built, but not checked”.

The Android application is a Gradle project in `android/`: Kotlin and Jetpack Compose, with the Python core
embedded by [Chaquopy](https://chaquo.com/chaquopy/), without Qt. It needs JDK 17, the Android SDK
(`ANDROID_HOME`) and Python 3.15:

```powershell
cd android
.\gradlew :app:assembleDebug    # android/app/build/outputs/apk/debug/app-debug.apk
```

Its ffmpeg and ffprobe are built for arm64 from pinned sources (ffmpeg 9.0.3 and x264) by
[`android/ffmpeg/build.sh`](android/ffmpeg/build.sh), on Linux or macOS with the Android NDK 29: the
continuous integration does it. Without them, on Windows for instance, the application builds all the same
and says that ffmpeg is missing.

## Development

```powershell
.\.venv\Scripts\python -m pip install -e ".[dev]" -c constraints.txt
.\.venv\Scripts\python -m pytest                              # tests, without a window (Qt "offscreen")
.\.venv\Scripts\python -m pytest --run-slow                   # + the slow ones: long encodings, an image over 4 GiB
.\.venv\Scripts\ruff check .                                  # lint
.\.venv\Scripts\ruff format --check .                         # formatting, Python blocks of the .md files too
.\.venv\Scripts\python -m mypy                                # strict typing (settings in pyproject.toml)
```

The integration tests run the real ffmpeg, `bdmvkit` and `udfkit`, and are skipped when those are missing,
unless `BDSTYLER_REQUIRE_INTEGRATION=1` is set: a missing tool then fails, as in the continuous integration.

Identifiers, comments, docstrings, the messages of the developer tools and the commit messages are in
English. French stays, on purpose, in the interface source strings (translated through the catalogs, see
below), on the qualification disc and in the test data.

**Screenshots.** The images of this page (`docs/images/`) are made again from the sources by
`tools/make_screenshots.py`: it makes sample videos and a sample project, photographs the application on
Qt's “offscreen” platform (no window opens and the system clipboard is untouched), compiles the disc for
real, burns its image on a drive that exists in memory only (no real drive is asked anything) and
diagnoses it. The folder given to `--work` appears in three of the images: choose a neutral path. The user
guide shows the same images in its own language: `--language fr` (`de`, `es`, `it`) makes those of
`docs/images/fr/`, from a sample disc in that language.

```powershell
.\.venv\Scripts\python tools\make_screenshots.py --work "C:\Movies\Summer Holiday" --clean
```

**Continuous integration.** On every push to `main` and every pull request, GitHub Actions
([`ci.yml`](.github/workflows/ci.yml)) runs the lint, the catalog check and the tests on Windows (Python 3.11
and 3.15), Linux (3.15) and macOS (3.14, with the Qt of its applications); the same tests on Linux with
ffmpeg, where the integration tests, slow ones included, encode for real; strict typing (mypy), with both
Qt versions; then builds the application for each of the six
targets, checks it with its self-test, makes its packages and installs them, and builds the Android
application with its ffmpeg, whose sample disc it compiles and checks through qemu. Qt for Python is
pinned by [`constraints.txt`](constraints.txt), the tools by the `dev` extra; the tests with Python 3.11
take the oldest Qt that BDStyler accepts instead ([`constraints-oldest.txt`](constraints-oldest.txt)), the
macOS tests and applications an older Qt whose wheels accept macOS 13
([`constraints-macos.txt`](constraints-macos.txt)), and every Monday, [`latest.yml`](.github/workflows/latest.yml) tries the newest Qt.

**Translations.** The interface strings are written in French in the code and go through `tr()` (`trn()`
for a plural) from `bdstyler.i18n`. Each language is a gettext catalog `src/bdstyler/locale/<language>.po`,
read at startup and editable with Poedit:

```powershell
.\.venv\Scripts\python tools\i18n.py update   # rebuilds the bdstyler.pot template and updates each .po
.\.venv\Scripts\python tools\i18n.py check    # untranslated or fuzzy strings, differing {…} fields
```

New language: copy `bdstyler.pot` to `<code>.po` (for example `pt.po`), fill in `Language` and
`Plural-Forms`, translate, then give the language its name in `_AUTONYMS` (`src/bdstyler/i18n.py`) and its
place in the installers (`packaging/`). The test suite fails while a catalog is incomplete or behind the
code; tests also walk through the interface in each language looking for text left in French, and check
that the access keys of each menu differ. The German, Spanish and Italian catalogs were drafted with an AI
assistant and still await a review by native speakers: corrections are welcome.

## Documentation

| Document | Contents |
| --- | --- |
| [Web site](https://pprriieeuurr.github.io/BDStyler/) | The downloads, the tutorials, and the documentation with a search ([how it is made](website/README.md)) |
| [docs/README.md](docs/README.md) | The home of the documentation |
| [docs/user-guide/](docs/user-guide/README.md) | The user guide, for everyone, in English, French, German, Spanish and Italian |
| [docs/advanced-guide/](docs/advanced-guide/README.md) | The advanced guide: what goes on the disc and why, files, command line, checks, burning, limits |
| [docs/reference/](docs/reference/README.md) | Every command and shortcut, every check message, every field of the project file |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Source tree, module roles, design decisions, tests, roadmap |
| [docs/BLURAY_MENUS.md](docs/BLURAY_MENUS.md) | How to produce interactive Blu-ray menus: what is verified, tools, recommendation |
| [docs/SPIKE_BDMVKIT.md](docs/SPIKE_BDMVKIT.md) | Trial of `bdmvkit` + `udfkit`: disc produced and read back, measurements, hardware risks |
| [docs/QUALIFICATION.md](docs/QUALIFICATION.md) | Qualification disc: building it, burning it, the checklist to run on a set-top player |
| [spikes/bdmvkit/README.md](spikes/bdmvkit/README.md) | The archived trial, and how to validate the package on a disc of real length |
| [CHANGELOG.md](CHANGELOG.md) | What each release changed |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Reporting a problem, testing on a player, translating, changing the code |
| [SECURITY.md](SECURITY.md) | Reporting a security problem; what BDStyler does with your files and with the network |

## License

BDStyler is free software: you can redistribute it and modify it under the terms of the
[GNU General Public License](LICENSE), version 3 or (at your option) any later version. It comes with no
warranty. Copyright © 2026 the BDStyler authors.

Why this license: BDStyler sits next to programs under the GPL (DVDStyler, which inspired it, ffmpeg and
x264), and every component it embeds allows it: PySide6/Qt (used under the LGPL-3.0), `bdmvkit` (LGPL-3.0 or
later), `udfkit` (Apache-2.0, compatible with version 3 of the GPL but not with version 2) and the bootloader
of PyInstaller (GPL with an exception for the programs it packages). The standalone application carries
their license texts in its `licences/` folder. ffmpeg is not provided: install it yourself. The Android
application contains the Liberation Sans fonts (SIL Open Font License 1.1), and ffmpeg and x264 (GPL,
version 2 or later), built from their sources, which go with each release
(`BDStyler-<version>-android-arm64-ffmpeg-sources.tar`); it carries the license texts of everything it
embeds (Python, Chaquopy, the Android libraries…), which its “Licenses” screen shows.
