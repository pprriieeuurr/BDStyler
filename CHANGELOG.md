# Changelog

What each release of BDStyler changed, by version, the highest first: a release that brings later fixes
to an earlier version (1.1.2, 1.0.1) is at the place of its number. Since 1.0, a minor version receives
the fixes of the later ones for one week after the version that follows it
([SECURITY](SECURITY.md#supported-versions)). The notes of a release, with its downloads, are on its
page: `https://github.com/pprriieeuurr/BDStyler/releases/tag/v<version>`. Versions follow
`major.minor.patch`, with `b` and a number added for a beta (2.0.0b1) and `rc` and a number for a release
candidate.
Before 1.0.0, BDStyler was **pre-alpha**: a minor release could change what a project file holds (older
projects are migrated when they are opened). No compatibility with set-top players is promised (see the
warning of the [README](README.md)).

## 2.14.0 — 2027-01-02

**A TrueHD can now be copied, Dolby Atmos included**, as asked on
[issue 52](https://github.com/pprriieeuurr/BDStyler/issues/52). An ffmpeg built without libx264 is now
refused with a clear message, and two defects of a TrueHD read from a Blu-ray stream are fixed. The copy is
experimental: **no player has been tried**. The project file does not change (schema 16).

### Changed

* **With “Original sound”, a TrueHD is now copied, Dolby Atmos included** (experimental,
  [issue 52](https://github.com/pprriieeuurr/BDStyler/issues/52)). Its sound is copied bit for bit, with an AC-3
  core that BDStyler makes from it and puts with it in the same stream, as on a commercial Blu-ray: a player or
  an amplifier that does not read TrueHD plays the core. Before, a 5.1 TrueHD was written as multichannel LPCM,
  without the Atmos, and a 7.1 one at 24 bits (the usual Atmos) was converted to AC-3 5.1. The core is 5.1 for
  six channels or more, stereo otherwise, at 640 kbit/s in 5.1 and 192 kbit/s in stereo, or at the **AC-3 bit
  rate** of the disc. A TrueHD that a Blu-ray cannot take (mono, more than 8 channels, more than 6 at 192 kHz,
  another rate than 48, 96 or 192 kHz), and every TrueHD on a DVD (AVCHD), is treated as before. **No player has
  been tried**: the copy is checked bit for bit and the files of the disc are read back by software. A project
  that already asked for the original sound of a TrueHD changes with this version: write it to a rewritable disc
  or a folder first. As beside a DTS-HD or an LPCM, the picture has less room beside a TrueHD than beside
  AC-3: a video copy whose announced peak rate does not fit is encoded again, and BDStyler says why. A
  standard pop-up menu made earlier stays one: it follows its title as before, and says 7.1 for a 7.1 TrueHD
  once it is made again.

### Fixed

* **An ffmpeg built without libx264 is refused before anything is encoded**
  ([issue 52](https://github.com/pprriieeuurr/BDStyler/issues/52)). Some builds of ffmpeg (the “LGPL” ones, for
  example) leave this encoder out, and the compilation stopped in the middle, on an error of `-x264-params` that
  said nothing of it. **Compile** now says so at once, with the path of the ffmpeg in question and what to
  install.
* **A TrueHD without an AC-3 core no longer comes with an empty second track**: in a Blu-ray stream (`.m2ts`)
  whose TrueHD has no core, the analysis listed a stereo AC-3 that held nothing. Analyzing such a file again
  removes it and keeps the choices made for the other tracks.
* **The AC-3 core of a Blu-ray TrueHD is measured for the loudness normalization**: in a Blu-ray stream
  (`.m2ts`), the core of a TrueHD read alone could give nothing. Converted to AC-3 with the normalization on,
  it was taken for silence: its volume was not set, with a warning that it is silent, too faint or too short.

## 2.13.0 — 2027-01-02

**The outline and the shadow of button labels, a template applied to the open project, chapter files,
arrows that go through a grid of buttons, and what follows a menu after a set time**, all asked for on the
forum. None has been tried on a set-top player, a phone or a tablet. **The project file moves to schema 16**:
2.12.0 and every earlier release refuse a project or a template saved by this version.

### Added

* **What follows a menu once it has been shown for a set time** (experimental, never tried on a player). In the
  properties of a menu, **At the end of its duration** stops the playback, plays a title (a film that starts by
  itself if nobody chooses) or shows another menu, after the **Menu length**, which a still menu gets too (60
  seconds to start with, from 5 seconds to 1 hour). The time runs while the viewer moves from button to button and
  starts again each time the menu is shown. A menu with music or video on **Automatic** only reaches its end after
  at least five minutes. The disc asks the player to refuse next chapter, fast forward and the searches on such a
  menu, but a player may still end a still menu early, for instance on **Play**. An end that plays a video forgets
  where **Resume playback** would have gone back. The simulation does not count the time: **End**, in a menu, goes
  there. Offered in the Android editor too; the command line has no option to choose it (`--menu-length` sets
  the length of a menu that has one, from a template). A disc whose menus have no end is written as before.
* **An outline and a shadow for the label of a button**, so that it stays readable over a photo or a video. The
  **Style** tab of a button has the **Text outline** and **Text shadow** sections, under the font, with the
  settings of those of a text; they are the same in the three states, and with several elements selected that tab
  sets them for the buttons too. The Android editor has them as well. They are part of the pictures of the button:
  they are cut to what it covers and drawn in the 254 colors of the buttons of its menu. New buttons, the
  templates and the ready-made pop-up menus have none; a generated chapter menu takes those of the button it is
  styled from, and a pop-up menu that BDStyler makes again by itself (to follow its title, or when a template is
  applied) keeps yours; **Make the pop-up menu again** starts without them. A label without them is drawn as
  before, to the pixel.
* **A template applied to the open project** (on a computer). On the **New** page, choose a template and click
  **Apply to open project**: the videos keep their tracks, chapters and settings and take the slots of the
  template, in an order that you can change, and the menus of the disc become those of the template. A box
  says first which menus are replaced, which videos have no slot, what happens to the chapter menus and to the
  titles without a video, and what the videos get that they had not: a ready-made pop-up menu if the template
  has them, and chapters spread over a video without any where the menus of the template show chapters. The
  title written on the main menu (in smaller letters if it needs them to fit; not one that shows the name of a
  video) and its music can be kept, the pop-up menus that you edited stay, and **Ctrl+Z** undoes it all.
* **Chapters from a file**: in the chapters of a title, **Import a chapter file…** reads the text of OGM and
  mkvmerge (`CHAPTER01=…`), the chapter XML of Matroska, the metadata text of ffmpeg, a list of times or a
  list of frame numbers, counted from 0; on the command line, `bdstyler-cli new --chapters VIDEO=FILE`; on
  Android too. Until now only the chapters that the video itself holds could be taken, so a `.ts` had to be
  remuxed first.

### Fixed

* **The arrows of a grid of buttons go from row to row.** **Compute the menu navigation**, which the chapter
  menus use, did not take **Right** at the end of a row to the next row, nor **Left** at its start to the row
  above: there was no direct way from chapter 4 to chapter 5, or from 8 to 9. They now go on to the next row
  and back to the one above, and from the last button to the first. The buttons above and below a grid, such
  as **Play all** or the buttons of the pages, are read with it: **Left** from the first chapter of a page
  goes to **Previous** and **Right** from its last one to **Next**, also with five buttons a row. Menus made
  before keep their arrows: use **Compute the menu navigation** on each of them, chapter pages too. The arrows
  of a list filled column after column stay as they were where linking its rows would make them go round a few
  buttons only. Reported on the forum.

## 2.12.0 — 2027-01-02

**An empty video slot can be added by hand**, to compose a template with more videos than you have yet
([issue 51](https://github.com/pprriieeuurr/BDStyler/issues/51)). The project file and the `.bdtemplate` file
do not change: 2.11.0 opens a project or a template that has such a slot, like any other.

### Added

* **Add an empty slot**: the button with the dashed square in the **Titles & videos** heading, the right-click
  menu of that heading and of the room beside the titles, the command search, and the **Titles** menu of a Mac.
  The new title is added at the end of the list, named after its place (**Video 3** for the third one), and
  waits for its video as the slots of the templates do: the videos added afterwards fill it, and **Remove the
  empty slots** takes it away. No button of a menu leads to it until you give it one.
* **Add an empty slot on Android** too: beside **Add videos** on a phone; in the heading of the titles of the
  side panel and in the search for a command on a tablet. The slot that it adds opens on the screen. It has not
  been run on a phone or a tablet.

## 2.11.0 — 2027-01-01

**Play all, sound and subtitles by their language, Resume, slideshows of photos, more of the computer in the
Android editor, and the import of DVDStyler projects**: issues
[12](https://github.com/pprriieeuurr/BDStyler/issues/12), [15](https://github.com/pprriieeuurr/BDStyler/issues/15),
[14](https://github.com/pprriieeuurr/BDStyler/issues/14), [21](https://github.com/pprriieeuurr/BDStyler/issues/21),
[26](https://github.com/pprriieeuurr/BDStyler/issues/26) and [27](https://github.com/pprriieeuurr/BDStyler/issues/27).
Resume, the slideshows and the import are **experimental**, and **nothing of this release has been tried on a
set-top player, a phone or a tablet**. **The project file moves to schema 15**: 2.10.x and every earlier
release refuse a project or a template saved by this version. The `.bdtemplate` format itself does not change.

On a tablet, the editor now has several elements at once, copy and paste, the simulation and your own
templates. Still not there, compared with the computer: the grid and the safe areas, the rulers and guides,
grouping elements, burning, and a main color other than blue.

### Added

* **Play titles in a row**, a real “Play all” ([issue 12](https://github.com/pprriieeuurr/BDStyler/issues/12)).
  On a button of a menu or of a pop-up menu, choose this action, tick the titles and put them in order. Each
  one goes on to the next, and after the last one the disc does what that title's **At the end** says; a title
  started by its own button still does what its own **At the end** says. The editors for computers and for
  Android both offer it, and the simulation shows it. Deleting a title, or removing the empty slots, takes it
  out of the lists.
* **Sound and subtitles chosen by their language** ([issue 15](https://github.com/pprriieeuurr/BDStyler/issues/15)).
  **Choose audio track** and **Choose subtitles**, on the buttons of the disc's menus, now ask **Choose by**:
  **Track number**, as before, or **Language**, among the languages of your titles' tracks, on a computer and on
  Android. The choice holds for every title played afterwards, whatever the order of its tracks: a film in
  French and English and a bonus in English and French both play French. Each title takes its first track of the
  language; one without it plays its first sound track and keeps its own subtitles “at start”, and a warning
  names these titles. Another warning names the titles with several tracks of the language: the first one is
  taken, and when that is a forced subtitle track with a full one after it, the warning says to move the full one
  above it. Buttons of a pop-up menu keep choosing by number, and the simulation follows the choice. Such a disc
  was read back by BDStyler's own checks; no player has been tried with it. A disc that does not use it is
  compiled as before.
* **Resume playback** ([issue 14](https://github.com/pprriieeuurr/BDStyler/issues/14), experimental). A button of
  the disc's menus (not of a pop-up menu) goes back to the video left with the **Top Menu** key of the remote,
  or with a button of its pop-up menu that leads to a menu, at the same place and with the sound and subtitles
  it had. Tracks chosen in the menus meanwhile are for the videos started afterwards. Only the last video left
  is remembered, and with nothing to resume (at the start of the disc, or after the video has ended) the button
  does nothing. A disc without such a button is written as before. Tried with libbluray, never on a set-top
  player.
* **Slideshows of photos** ([issue 21](https://github.com/pprriieeuurr/BDStyler/issues/21), experimental).
  **Add a slideshow…** (a right click in the titles, the command search, the **Titles** menu on macOS) makes a
  title of photos (JPEG, PNG, WebP, BMP, TIFF or GIF, turned as the camera held them), each shown for its own
  time, cut or faded into the next, with music repeated to the end and faded out there. A title without a video
  can be given photos too. Each photo is a chapter. The **Title** tab changes them, one **Undo** step for each
  change, and putting a video in place of a slideshow asks first. The video of the slideshow is made during the
  compilation, and a template made from the project keeps an empty video slot in its place. The Android
  application opens a slideshow, can find its missing files again, rename its chapters and replace it by a video,
  but neither makes nor changes one.
* **Several elements at once, copy and paste, and the simulation in the Android editor**, on phones and tablets
  ([issue 26](https://github.com/pprriieeuurr/BDStyler/issues/26)). Touch an element to select it with its group,
  touch and hold to add others or take them out, and drag to move them together; duplicate, delete, order, align
  and distribute act on the whole selection. Copy, cut and paste between the menus of a project and from one
  project to another (the clipboard is that of the application: it is lost when Android stops it, and the
  computer does not share it). **Simulate** (above the menu on a phone; in the toolbar, the search of commands
  and with F5 on a tablet) tries the disc with a remote control: the films are told in words, not played, and
  where the disc cannot be made yet its menus alone are simulated.
* **Your own templates in the Android application** ([issue 26](https://github.com/pprriieeuurr/BDStyler/issues/26)),
  the same `.bdtemplate` files as on a computer. A new project offers them, with **Export…**, **Rename…** and
  **Delete**, and **Import a template…**; **Save as template…** makes one from the open project. The application
  keeps them (uninstalling it deletes them), and the pictures and music of a project made from one are copied
  into `Download/BDStyler/Media/Templates`. Naming the slots of a template and keeping its pictures as links are
  on the computer only.
* **Import of a DVDStyler project** ([issue 27](https://github.com/pprriieeuurr/BDStyler/issues/27),
  experimental). **Import a DVDStyler project…**, on the **Open** page of the **File** view and in the command
  search, makes a BDStyler project from a `.dvds` file: its videos and chapters, its menus with their
  backgrounds, music, texts, pictures and buttons, and where the buttons and the ends of the videos lead. A
  DVD's “play all” becomes **Play titles in a row**, a “resume” button that goes nowhere else becomes **Resume
  playback** (experimental), and subtitle files whose names give no language take the DVD's. Menus in 4:3 go in
  the middle of the 16:9 picture. The project opens unsaved, and a window lists everything that could not be
  converted as it was, such as slideshows, conditional scripts, animations or the DVD's encoding settings:
  check the menus before you burn. Nothing in the file is executed, and a file that declares a DOCTYPE
  or XML entities is refused. It was written from DVDStyler's file format and **has not been tried on projects
  made with DVDStyler**. On the command line, `bdstyler-cli import-dvdstyler FILE.dvds --out PROJECT.bdstyler`.
  The Android application does not have it.

### Changed

* **The project file moves to schema 15**: 2.10.x and every earlier release refuse a project or a template saved
  by this version.
* **The Series, Wedding, Travel and Baby templates play their titles in a row** with **Play all** (**The whole
  trip**). Their titles no longer go on to the next one at their end, so an episode chosen alone comes back to
  the menu. A project already made from one of these templates keeps what its titles do at their end.
* The check of the free space before a compilation counts the temporary video made of each slideshow.
* In the Android editor, the elements of a group made on the computer are now selected together, and ordering
  one of them moves the whole group, as on the computer.
* The phone now says in a brief notice that a project was saved, as the status bar of the tablet did.
* In the properties of a button, a long action is cut short in the list, with its whole text in a tooltip,
  instead of scrolling sideways.

### Fixed

* **The first of the cases that the notes of 2.10.3 leave open is mended.** When an **Undo** or a **Redo**
  disables or hides the control of the panel of a title that had the keys (**Force the copy**, the sound list
  of an audio track, **Remove** under the subtitle tracks, the buttons of the pop-up menu, the chapter and
  picture controls, among others), the panel now keeps them: **Delete**, **B**, **T** and the arrows do not
  reach the menu until another control is chosen. The function keys and the shortcuts with **Ctrl** or
  **Alt** still work, and **Tab** goes on from the top of the panel. The same holds when a button takes itself
  away (**Remove**, an arrow that brings a track to the end of its list), and when an **Undo** turns the panel
  to the properties of the selection. The other case that those notes name, about the offset box, remains.
* **Delete pressed in the Title tab removed an element of the menu.** With a button selected on the menu and
  the keyboard on a button, a list or a box of the **Title** tab (after a click on the arrow that moves an
  audio track, for example), **Delete** removed that button from the menu, and **T** or **B** added a text or
  a button to it. From there, these keys no longer change the menu. The shortcuts with Ctrl or Alt and the
  function keys work as before, and so does typing in a field.
* **Editing a title whose chapter menu has hundreds of thumbnails is faster** (a film with hundreds of
  chapters, or a long slideshow).

Nothing was tried on a set-top player.

## 2.10.7 — 2027-01-01

Two fixes for the panel of a title, from which **Delete** could erase the selected element of the menu,
and a faster edit of a title whose chapter menu has many thumbnails: all three come from 2.11.0. The
project file and the `.bdtemplate` file do not change.

### Fixed

* **The first of the cases that the notes of 2.10.3 leave open is mended.** When an **Undo** or a **Redo**
  disables or hides the control of the panel of a title that had the keys (**Force the copy**, the sound
  list of an audio track, **Remove** under the subtitle tracks, the buttons of the pop-up menu, the
  chapter and picture controls, among others), the panel now keeps them: **Delete**, **B**, **T** and the
  arrows do not reach the menu until another control is chosen. The function keys and the shortcuts with
  **Ctrl** or **Alt** still work, and **Tab** goes on from the top of the panel. The same holds when a
  button takes itself away (**Remove**, an arrow that brings a track to the end of its list), and when an
  **Undo** turns the panel to the properties of the selection. The other case that those notes name, about
  the offset box, remains.
* **Delete pressed in the Title tab removed an element of the menu.** With a button selected on the menu
  and the keyboard on a button, a list or a box of the **Title** tab (after a click on the arrow that
  moves an audio track, for example), **Delete** removed that button from the menu, and **T** or **B**
  added a text or a button to it. From there, these keys no longer change the menu. The shortcuts with
  Ctrl or Alt and the function keys work as before, and so does typing in a field.
* **Editing a title whose chapter menu has hundreds of thumbnails is faster** (a film with hundreds of
  chapters).

Nothing was tried on a set-top player.

## 2.10.6 — 2026-12-31

Two fixes for the subtitles of a video whose sound starts before its picture, and **Analyze again** in the
Android application. The project file and the `.bdtemplate` file do not change. Compile such a disc again
if a line was missing at the end of its film. For a line missing at the start of a copied one, reduce the
track's negative time offset: the compilation now says what it takes there.

### Added

* **Analyze again in the Android application**, on phones and tablets, next to **Choose the video…** of a
  title. It reads the same video once more and keeps what you chose: the audio and subtitle tracks and their
  settings (as long as the file still holds those tracks), the chapters and the other settings of the title.
  Choosing a video makes the tracks anew. A video that cannot be read changes nothing. Where the notes of
  2.10.3 say to **Choose the video…** again on Android, **Analyze again** does it and keeps your tracks, and
  the messages that ask to analyze a title again can now be followed on the phone.

### Fixed

* **The last subtitle lines of a video whose sound starts before its picture could be missing.** The disc
  holds the first picture until it comes, so its film lasts that much longer than the picture, but the
  subtitles that BDStyler draws (from a text, or from the pictures of a DVD or a TV recording) were cut at
  the length of the picture: a line of the last moments, as long as the sound's lead, was missing or cut
  short, and one that a time offset moved there was reported as pushed out of the video. A television
  capture in a `.ts` could show it, and so could an `.mp4` or a `.vob`; an `.mkv` written by ffmpeg did not.
* **A negative time offset could take a line of a text, DVD or DVB track before the first picture of a
  video copied without re-encoding without a word**, when that picture comes after the sound. The
  compilation now warns of it, as it does for a PGS track copied from the video.

Nothing was tried on a phone, a tablet or a set-top player.

## 2.10.5 — 2026-12-31

A fix: chapter menus could cut the names that BDStyler writes inside their buttons (“Depuis le…”,
“Chapitre…”), mostly in five columns. The project file and the `.bdtemplate` file do not change. A menu
already made keeps its cut names, even after **Update the chapter menu**: to mend only the button that plays
from the start, type a shorter text on it, such as “Début”, which an update keeps (unless it writes the same
word on a chapter button); to have all the names that BDStyler writes whole, delete all its pages, generate
it again, point your own buttons, and the end of any video, that led to it at its new first page, and
compile again.

### Fixed

* **The names that BDStyler writes are no longer cut inside the buttons of chapter menus, or below or above
  their pictures.** In five columns, and in four in some languages, the button that plays from the start
  could read “Depuis le…” (“From the…” in English). It now says “Début” (Start, Anfang, Comienzo, Inizio)
  where its name would be cut, unless a chapter is called that: the letters of the chapter buttons are then
  made smaller instead. With wide fonts (Verdana on 720p discs; wider ones, such as Stencil, on 1080p discs
  too), “Chapitre 10” could read “Chapitre…”, mostly in five columns: the letters of all the chapter buttons
  are now smaller there, until such names are whole (the widest fonts can still cut them). Under a picture,
  these names are measured in the letters that draw them. Menus where no such name was cut come out as
  before, and a name of your own, typed or read from the video, is still cut when it is too long, unless it
  is a plain numbered one, such as “Chapter 9”, which is treated like BDStyler's. An arrow added later to
  pages that had none, as pages that are the disc's menu can get, now has the usual letter size of an arrow
  rather than that of the chapter buttons. **Update the chapter menu** keeps the size of the letters, so a
  number that it adds can still be cut.

Nothing was tried on a set-top player.

## 2.10.4 — 2026-12-31

A fix: a video whose file carries a very long title could not be put on a disc. The project file and the
`.bdtemplate` file do not change.

### Fixed

* **A video whose file has a title of more than 255 bytes could not be compiled** (255 plain letters, or about
  85 characters of Japanese or Chinese). ffmpeg wrote that title into each clip as its name and refused one
  this long (“Too long service or provider name”): the copy of the video failed, then its encoding, and no
  disc was made. A menu with such a video behind it failed the same way. Each clip now has a name of its own.

Nothing was tried on a set-top player.

## 2.10.3 — 2026-12-31

Fixes: PGS subtitles shown late, the first line of a copied video missing when its picture comes after its
sound, a sound that starts late in a transport stream converted to stereo or stopping the compilation,
keys pressed after an Undo editing the menu or another subtitle track (not all of them: see below), and
the handles of a button hiding its number. The project file and the `.bdtemplate` file do not change.
Compile a disc again if its PGS subtitles showed late, or a line was missing at the start of a copied
video. If a 5.1 that starts late in a `.ts`, `.m2ts` or `.mts` video came out in stereo, use **Analyze
again** on its title (on an Android application without that button, **Choose the video…** and pick the
same file, then set its tracks again), then compile the disc again.

### Fixed

* **A sound of a `.ts`, `.m2ts` or `.mts` video that starts late** (more than a second and a half into a
  video at the rate of a Blu-ray) has its channels and its rate read: a 5.1 was converted to stereo, and
  an AC-3 to copy stopped the compilation (`sample rate not set`). The analysis and the compilation read
  further into such a file (up to 100 MB or 100 seconds of it); a sound that starts later still is as
  before. A title analyzed by an earlier version keeps its stereo until **Analyze again** (on Android,
  until its video is chosen again), and an AC-3 that it copies asks for it.
* **PGS subtitles of a track that starts before the picture and the sound** of its `.ts`, `.m2ts` or `.mts`
  video, or a second or more before those of an `.mkv` video, showed late by as much. Their times are now
  counted on the clock of the clip, a screen already on at the first picture showing from it: compile such a
  disc again, after removing a time offset set on the track to make up for the delay.
* **Subtitles of a video copied without re-encoding whose picture comes after its sound**, or which was
  cut between two key pictures: a line already on screen at the first picture did not show. The subtitles
  of such a copy (PGS, text, DVD or DVB) now take that picture into account: a line already on screen
  there is shown from it, and the other lines keep their times (a screen of a PGS track that a negative
  time offset makes start before that picture is still left out, with a warning). Compile such a disc
  again.
* **An offset that takes screens of a copied PGS track out of the video warns of each of them, once**: a
  screen that the track shows again without drawing it anew was dropped without a word, and one that it
  sends again could be counted twice.
* **Keys pressed after an Undo had taken away the control in use in the panel of a title** (the offset box
  or a setting of a subtitle track removed or no longer burned, a list left with nothing to choose, the
  whole video) acted on the menu (**Delete** removed an element, **B** or **T** added one, the arrows moved
  it) or changed another subtitle track. The list of subtitle tracks, or the panel, now keeps them until a
  row is chosen or it is left. Other cases remain: when the Undo disables or hides another control that had
  the keys (**Force the copy** once the video is no longer copied, the sound list of an audio track no
  longer burned, **Remove** under the subtitle tracks, the buttons of the pop-up menu), another control of
  the panel gets them, and **Delete** still removes the selected element of the menu; and when the track of
  the offset box is removed and the track then selected is burned, the box keeps the keys for that track.
* **The handles of a selected button, or of its selected label, no longer cover the button's number** where
  it stays inside the button, as between the close buttons of a pop-up menu, except a handle that stands
  right on it (on a very narrow button, or one of a label laid over the picture).

Nothing was tried on a set-top player.

## 2.10.2 — 2026-12-31

A fix: chapter menus of five columns could cut the names that BDStyler writes beside their pictures
(“Chapit…”), mostly on 720p discs. The project file and the `.bdtemplate` file do not change. A menu already
made keeps its cut names, even after **Update the chapter menu**: to have whole ones, delete all its pages,
generate it again, point your own buttons, and the end of any video, that led to it at its new first page,
and compile again.

### Fixed

* **The names that BDStyler writes, such as “Chapitre 1”, are no longer cut beside their pictures in menus
  of five columns.** Many of the plates beside the pictures could not hold a word such as “Chapitre”,
  “Capítulo” or the Italian “Dall'inizio” (the button that plays from the start), even in the smallest
  letters of these menus. There the pictures of all the pages are now a little narrower, and the plates as
  much wider, unless a picture would then be too small. Menus where no such name was cut come out as before,
  and a name of your own, typed or read from the video, is still cut when it is too long.

Nothing was tried on a set-top player.

## 2.10.1 — 2026-12-31

Fixes for the chapters and the preview of a title: a chapter could open a picture away from the one that the
chapter editor shows, the arrows of the preview could skip a picture, and the end of a video whose picture
starts after its sound was out of reach. The project file keeps its schema (the analysis of a video has one
more field, `end_ms`, which earlier versions ignore) and the `.bdtemplate` file does not change. Compile a
disc again for its chapters.

### Fixed

* **A chapter could open a picture after the one that the chapter editor shows** (or before it). The time of a
  chapter is kept in whole milliseconds and can fall just after its picture (most often for the chapters taken
  from the video or found by **Detect**, at 23.976 and 29.97 pictures a second); and a disc can run at another
  rate than its video (24 on 23.976, 30 on 29.97, 25 on 23.976, 23.976 on 25), take one picture in two, or
  weave built fields. Each chapter of an encoded video is now on the picture of the disc that shows what the
  editor shows; where a change of rate leaves that picture out, on the next one. A copied video keeps its
  chapters on its key pictures, as before.
* **◀ and ▶ in the preview** could show the same picture twice and then skip one, from an instant about a
  millisecond after a picture. On a video of a variable frame rate, **▶** also showed the same picture press
  after press: it now goes to the next picture each time.
* **The end of a video whose picture starts after its sound** (MP4, and Matroska files written by
  mkvmerge): the chapter editor and the preview could not reach its last moments, as long as the delay,
  and compiling refused a chapter there. Use **Analyze again** on the title for the editor to reach them;
  compiling already does.

Nothing was tried on a set-top player.

## 2.10.0 — 2026-12-30

**Two additions to the menus, asked for on the forum**: a chapter menu can put the name of each chapter
beside, below or above its picture, and the **Style** tab sets several selected items at once. Both are in the
applications for computers only; the Android application has neither. The project file and the `.bdtemplate`
file do not change.

### Added

* **Where the chapter names go.** In **Generate the chapter menu…**, with the pictures of the video on the
  buttons, the **Button text** list puts each name **Inside the button** (as before), or **Below**, **Right**,
  **Left** or **Above** its picture, on a plate of its own; it replaces the box **The text beside the picture**,
  whose layout **Right** gives. **Update the chapter menu** keeps the place of each name. Where a dense grid or
  a wide border of the buttons leaves no room for the picture and the plate, the names stay inside the buttons,
  and the window says so.
* **The Style tab for several items.** With several items selected, it sets the font, the three states of the
  buttons, outlines, fills and gradients, shadows and opacity of all of them at once, and one **Ctrl+Z** undoes a
  change. Where the items differ, a field says **(mixed)**, and in a number box the arrows move each item from
  its own number.

## 2.9.10 — 2027-01-01

Two fixes for the panel of a title, from which **Delete** could erase the selected element of the menu,
and a faster edit of a title whose chapter menu has many thumbnails: all three come from 2.11.0. The
project file and the `.bdtemplate` file do not change.

### Fixed

* **The first of the cases that the notes of 2.9.6 leave open is mended.** When an **Undo** or a **Redo**
  disables or hides the control of the panel of a title that had the keys (**Force the copy**, the sound
  list of an audio track, **Remove** under the subtitle tracks, the buttons of the pop-up menu, the
  chapter and picture controls, among others), the panel now keeps them: **Delete**, **B**, **T** and the
  arrows do not reach the menu until another control is chosen. The function keys and the shortcuts with
  **Ctrl** or **Alt** still work, and **Tab** goes on from the top of the panel. The same holds when a
  button takes itself away (**Remove**, an arrow that brings a track to the end of its list), and when an
  **Undo** turns the panel to the properties of the selection. The other case that those notes name, about
  the offset box, remains.
* **Delete pressed in the Title tab removed an element of the menu.** With a button selected on the menu
  and the keyboard on a button, a list or a box of the **Title** tab (after a click on the arrow that
  moves an audio track, for example), **Delete** removed that button from the menu, and **T** or **B**
  added a text or a button to it. From there, these keys no longer change the menu. The shortcuts with
  Ctrl or Alt and the function keys work as before, and so does typing in a field.
* **Editing a title whose chapter menu has hundreds of thumbnails is faster** (a film with hundreds of
  chapters).

Nothing was tried on a set-top player.

## 2.9.9 — 2026-12-31

Two fixes, those of 2.10.6, for the subtitles of a video whose sound starts before its picture. The
project file and the `.bdtemplate` file do not change. Compile such a disc again if a line was missing at
the end of its film. For a line missing at the start of a copied one, reduce the track's negative time
offset: the compilation now says what it takes there.

### Fixed

* **The last subtitle lines of a video whose sound starts before its picture could be missing.** The disc
  holds the first picture until it comes, so its film lasts that much longer than the picture, but the
  subtitles that BDStyler draws (from a text, or from the pictures of a DVD or a TV recording) were cut at
  the length of the picture: a line of the last moments, as long as the sound's lead, was missing or cut
  short, and one that a time offset moved there was reported as pushed out of the video. A television
  capture in a `.ts` could show it, and so could an `.mp4` or a `.vob`; an `.mkv` written by ffmpeg did not.
* **A negative time offset could take a line of a text, DVD or DVB track before the first picture of a
  video copied without re-encoding without a word**, when that picture comes after the sound. The
  compilation now warns of it, as it does for a PGS track copied from the video.

Nothing was tried on a set-top player.

## 2.9.8 — 2026-12-31

A fix, that of 2.10.5. Chapter menus could cut the names that BDStyler writes inside their buttons (“Depuis
le…”, “Chapitre…”), mostly in five columns. The project file and the `.bdtemplate` file do not change. A
menu already made keeps its cut names, even after **Update the chapter menu**: to mend only the button that
plays from the start, type a shorter text on it, such as “Début”, which an update keeps (unless it writes
the same word on a chapter button); to have all the names that BDStyler writes whole, delete all its pages,
generate it again, point your own buttons, and the end of any video, that led to it at its new first page,
and compile again.

### Fixed

* **The names that BDStyler writes are no longer cut inside the buttons of chapter menus.** In five columns,
  and in four in some languages, the button that plays from the start could read “Depuis le…” (“From the…”
  in English). It now says “Début” (Start, Anfang, Comienzo, Inizio) where its name would be cut, unless a
  chapter is called that: the letters of the chapter buttons are then made smaller instead. With wide fonts
  (Verdana on 720p discs; wider ones, such as Stencil, on 1080p discs too), “Chapitre 10” could read
  “Chapitre…”, mostly in five columns: the letters of all the chapter buttons are now smaller there, until
  such names are whole (the widest fonts can still cut them). Under a picture, these names are measured in
  the letters that draw them. Menus where no such name was cut come out as before, and a name of your own,
  typed or read from the video, is still cut when it is too long, unless it is a plain numbered one, such as
  “Chapter 9”, which is treated like BDStyler's. An arrow added later to pages that had none, as pages that
  are the disc's menu can get, now has the usual letter size of an arrow rather than that of the chapter
  buttons. **Update the chapter menu** keeps the size of the letters, so a number that it adds can still be
  cut.

Nothing was tried on a set-top player.

## 2.9.7 — 2026-12-31

A fix, that of 2.10.4: a video whose file carries a very long title could not be put on a disc. The project
file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose file has a title of more than 255 bytes could not be compiled** (255 plain letters, or about
  85 characters of Japanese or Chinese). ffmpeg wrote that title into each clip as its name and refused one
  this long (“Too long service or provider name”): the copy of the video failed, then its encoding, and no
  disc was made. A menu with such a video behind it failed the same way. Each clip now has a name of its own.

Nothing was tried on a set-top player.

## 2.9.6 — 2026-12-31

Fixes, those of 2.10.3: PGS subtitles shown late, the first line of a copied video missing when its
picture comes after its sound, a sound that starts late in a transport stream converted to stereo or
stopping the compilation, keys pressed after an Undo editing the menu or another subtitle track (not all
of them: see below), and the handles of a button hiding its number. The project file and the `.bdtemplate`
file do not change. Compile a disc again if its PGS subtitles showed late, or a line was missing at the
start of a copied video. If a 5.1 that starts late in a `.ts`, `.m2ts` or `.mts` video came out in stereo,
use **Analyze again** on its title (on Android, **Choose the video…** and pick the same file, then set its
tracks again), then compile the disc again.

### Fixed

* **A sound of a `.ts`, `.m2ts` or `.mts` video that starts late** (more than a second and a half into a
  video at the rate of a Blu-ray) has its channels and its rate read: a 5.1 was converted to stereo, and
  an AC-3 to copy stopped the compilation (`sample rate not set`). The analysis and the compilation read
  further into such a file (up to 100 MB or 100 seconds of it); a sound that starts later still is as
  before. A title analyzed by an earlier version keeps its stereo until **Analyze again** (on Android,
  until its video is chosen again), and an AC-3 that it copies asks for it.
* **PGS subtitles of a track that starts before the picture and the sound** of its `.ts`, `.m2ts` or `.mts`
  video, or a second or more before those of an `.mkv` video, showed late by as much. Their times are now
  counted on the clock of the clip, a screen already on at the first picture showing from it: compile such a
  disc again, after removing a time offset set on the track to make up for the delay.
* **Subtitles of a video copied without re-encoding whose picture comes after its sound**, or which was
  cut between two key pictures: a line already on screen at the first picture did not show. The subtitles
  of such a copy (PGS, text, DVD or DVB) now take that picture into account: a line already on screen
  there is shown from it, and the other lines keep their times (a screen of a PGS track that a negative
  time offset makes start before that picture is still left out, with a warning). Compile such a disc
  again.
* **An offset that takes screens of a copied PGS track out of the video warns of each of them, once**: a
  screen that the track shows again without drawing it anew was dropped without a word, and one that it
  sends again could be counted twice.
* **Keys pressed after an Undo had taken away the control in use in the panel of a title** (the offset box
  or a setting of a subtitle track removed or no longer burned, a list left with nothing to choose, the
  whole video) acted on the menu (**Delete** removed an element, **B** or **T** added one, the arrows moved
  it) or changed another subtitle track. The list of subtitle tracks, or the panel, now keeps them until a
  row is chosen or it is left. Other cases remain: when the Undo disables or hides another control that had
  the keys (**Force the copy** once the video is no longer copied, the sound list of an audio track no
  longer burned, **Remove** under the subtitle tracks, the buttons of the pop-up menu), another control of
  the panel gets them, and **Delete** still removes the selected element of the menu; and when the track of
  the offset box is removed and the track then selected is burned, the box keeps the keys for that track.
* **The handles of a selected button, or of its selected label, no longer cover the button's number** where
  it stays inside the button, as between the close buttons of a pop-up menu, except a handle that stands
  right on it (on a very narrow button, or one of a label laid over the picture).

Nothing was tried on a set-top player.

## 2.9.5 — 2026-12-31

A fix, that of 2.10.2: with **The text beside the picture**, chapter menus of five columns could cut
the names that BDStyler writes (“Chapit…”), mostly on 720p discs. The project file and the `.bdtemplate`
file do not change. A menu already made keeps its cut names, even after **Update the chapter menu**: to have
whole ones, delete all its pages, generate it again, point your own buttons, and the end of any video, that
led to it at its new first page, and compile again.

### Fixed

* **The names that BDStyler writes, such as “Chapitre 1”, are no longer cut beside their pictures in menus
  of five columns.** Many of the plates beside the pictures could not hold a word such as “Chapitre”,
  “Capítulo” or the Italian “Dall'inizio” (the button that plays from the start), even in the smallest
  letters of these menus. There the pictures of all the pages are now a little narrower, and the plates as
  much wider, unless a picture would then be too small. Menus where no such name was cut come out as before,
  and a name of your own, typed or read from the video, is still cut when it is too long.

Nothing was tried on a set-top player.

## 2.9.4 — 2026-12-31

A fix, that of 2.10.1: a chapter could open a picture away from the one that the chapter editor shows, the
arrows of the preview could skip a picture, and the end of a video whose picture starts after its sound was
out of reach. The project file keeps its schema (the analysis of a video has one more field, `end_ms`,
which earlier versions ignore) and the `.bdtemplate` file does not change. Compile a disc again for its
chapters.

### Fixed

* **A chapter could open a picture after the one that the chapter editor shows** (or before it). The time of a
  chapter is kept in whole milliseconds and can fall just after its picture (most often for the chapters taken
  from the video or found by **Detect**, at 23.976 and 29.97 pictures a second); and a disc can run at another
  rate than its video (24 on 23.976, 30 on 29.97, 25 on 23.976, 23.976 on 25), take one picture in two, or
  weave built fields. Each chapter of an encoded video is now on the picture of the disc that shows what the
  editor shows; where a change of rate leaves that picture out, on the next one. A copied video keeps its
  chapters on its key pictures, as before.
* **◀ and ▶ in the preview** could show the same picture twice and then skip one, from an instant about a
  millisecond after a picture. On a video of a variable frame rate, **▶** also showed the same picture press
  after press: it now goes to the next picture each time.
* **The end of a video whose picture starts after its sound** (MP4, and Matroska files written by
  mkvmerge): the chapter editor and the preview could not reach its last moments, as long as the delay,
  and compiling refused a chapter there. Use **Analyze again** on the title for the editor to reach them;
  compiling already does.

Nothing was tried on a set-top player.

## 2.9.3 — 2026-12-30

Fixes for videos whose picture starts after their sound (television captures, MKV and MP4 files): some
lost and doubled pictures all along the film, and some chapters landed a picture away from where they were
set. A video without such a delay gives the same pictures as before. The project file and the
`.bdtemplate` file do not change. Compile a disc made from such a video again.

### Fixed

* **A picture that starts about half a picture of the disc after its sound no longer drops and doubles
  pictures.** An MKV gives its times in whole milliseconds, so each picture was rounded one way or the other:
  an MKV at 29.97 pictures a second, 17 ms late, lost 44 pictures out of 120 and showed 44 twice (at
  23.976 and 21 ms, 28 out of 96). Deinterlaced videos, native 1080i and fields built from a 50 or 59.94
  video were hit too. Nothing was lost at 8 ms, or in an MP4. The disc now shows the same pictures as
  without the delay, after the wait for the first one.
* **Fields built from a 50 or 59.94 pictures a second video** (1080i): chapters came a picture early for
  some delays, and the end of the film could lose its last picture (59.94 pictures a second, 9 ms).
* **A delay of half a picture** could be counted a picture short (580 ms at 25 pictures a second), and the
  chapters then came a picture early.
* **A picture less than half a picture late**: a chapter detected in the video, or taken from its file,
  could open a picture late.
* **The chapter editor** shows a chapter at its own instant (on a video whose picture starts late, it could
  show the next picture), and **◀** and **▶** step from it by whole pictures.

Nothing was tried on a set-top player.

## 2.9.2 — 2026-12-30

Two fixes: a new project was proposed in the folder of BDStyler, where it could not be saved, and the arrows
of the remote could lose a button of a chapter menu. The project file and the `.bdtemplate` file do not
change.

### Fixed

* **Saving a new project** proposes your Documents folder, or the folder of the project you used last, instead
  of the folder of BDStyler: installed for all users, under `C:\Program Files`, it refused the file
  (“Permission denied”). Exporting a template did the same, and is proposed there too.
* **Every other file dialog** opens in a folder of yours instead of the folder of BDStyler: where you last
  chose a file of the same kind, beside the project, or else in Documents, Pictures, Videos or Music.
* **A folder that is gone** (an unplugged drive, a renamed folder) no longer makes a dialog open in the
  folder of BDStyler: **Save as** on such a project proposes it elsewhere.
* A project given by a relative path on the command line no longer has its disc folder and ISO image refused
  (“must be a full path”).
* **Arrows of a chapter menu with the text beside the picture**: they were computed from the pictures alone,
  so that Left from the first chapter of a page did not reach **Previous**. They are computed from the whole
  buttons. For a menu already made: **Compute the menu navigation** (the menu's Navigation tab) on each of its
  pages, then compile again. The arrows that the editor draws for them
  (**View → Navigation links**) no longer cross the names.

## 2.9.1 — 2026-12-29

A fix: a video whose sound starts before its picture lost its last moment, and its chapters came early. The
project file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose sound starts before its picture** (a television capture in a `.ts`, for example) keeps the
  end of its picture, and its chapters fall on the pictures that the chapter editor shows: they came that much
  early, and the last moment of the film was missing. If you typed chapters later to make up for it, move them
  back. A copy without re-encoding of such an MP4 or MKV video no longer puts its chapters late by that much.
  Compile such a disc again.

## 2.9.0 — 2026-12-29

**The interface of the computer application has been looked over**, without moving its views or removing
its commands: what the keyboard and the mouse wheel do, how it reads in both themes, and what it says while
it works. The project file and the `.bdtemplate` file do not change.

### Changed

* **The mouse wheel no longer changes a value as you scroll past it.** In the tabs on the right, a number, a
  list or a slider takes the wheel only once it has the focus (click it, or reach it with Tab), and the states
  of a button (**Normal**, **Selected**, **Activated**) no longer change under it.
* **Tab leaves the tables and the text box.** From the chapter and track tables of the **Title** tab, and from
  the text of an element, Tab goes to the next control (the arrows move between the cells; while you type in
  a cell, Tab still goes to the next one). A tabulation can no longer be typed into the text of a menu.
* **Edit and Simulation are chosen in the title bar only** (F5 as before); the status bar keeps the zoom.
* **Easier to see and to read**, in both themes: where the keyboard is, on every control; faint words,
  unchecked boxes, the lock of a layer, the resolution badge, the words of the main buttons and the rail of
  the sliders (that of the zoom could not be seen in the light theme); the states (checks, verdicts, errors) in
  the same red, green and amber everywhere.
* **Title tab**: long track names go on to a second and a third line, the file names of subtitles after their
  dots too (a longer one is whole in its tooltip), and what **Disc** says takes two lines where the names need
  the room; the track tables have a check box column without a title and **Disc** (was *On disc*); the tools
  that make chapters in one go are folded under **Create automatically**; the long explanations are shorter,
  the rest in tooltips; a title without a video offers **Choose the video…** first.
* **Narrow windows**: the inspector no longer scrolls sideways, the title bar still marks changes that are not
  saved, and the list of videos keeps durations and chapters where the names leave room, leaving out the words
  that its signs say.
* **The status bar says only what helps**, and the project's name is not shown twice under the system's title
  bar. The File view groups **Compile**, **Burn** and **Diagnose** under **Disc**.
* **Dialogs**: the same margins and section titles; the result of a compilation or a burn above its progress,
  in a card colored by its outcome; the **Delete** and **Replace** buttons of templates drawn in red, as what
  cannot be undone, and Enter answers **No** to the question before a menu is deleted. The palette shows the
  menu larger in a larger window.
* **Diagnose**: a report with problems opens at the first one and says in your language that a check failed;
  the names of the checks stay in English, which it says.

### Added

* **What an empty place is for**: an empty menu says how to fill it, a project without titles offers
  **Add videos…**, as does the Compile disc dialog when a title has no video yet, dragging videos or a project
  over the window says what dropping them does, and a button without an action says so.
* **Several items selected**: the **Properties** tab offers to align, distribute, group, ungroup, duplicate and
  delete them.
* **Feedback while it works**: the system is told when the compilation or the burn ends or waits for you, the
  menus being prepared are announced, a missing ffprobe is said in a box that opens the Preferences, deleting a
  title or making its pop-up menu is said in the status bar, a **Compile** button that is off says why, and after
  a failed compilation **Back to the settings** keeps your choices.
* **Keyboard and screen readers**: the shortcuts are listed by the command search and by the right-click
  menus, which can also hide and lock elements; Tab reaches the status bar (not in the macOS app); lists and
  fields have names for a screen reader.

### Fixed

* **The entries of the list of projects to recover no longer overlap.**
* **Generate the chapter menu** scrolls on a small screen when a video plays behind the main menu, where it
  squeezed the boxes of the columns and rows.
* **The pointer shows a wait** while the video chosen to play behind a menu is read.
* **A click on a button that places the text of a video button** leaves the keyboard to the menu, so that
  the arrows move the elements.
* **The places of the text of several video buttons** hide once all of them are locked, instead of doing nothing.
* **A click on a row of the list of layers, or Escape in it,** lets go of the text of a video button selected
  on the canvas.
* **The lists of the inspector with fixed choices** are read whole in the narrowest window: the action of a
  button, the shape of a button and the way its picture fits, the background and the default button of a menu,
  where some were cut in French, German, Spanish and Italian.
* **The list of checks of the Compile disc dialog no longer cuts a row in half** at its foot.
* **The dashed frame around several selected elements** no longer crosses the squares of its handles.
* **A second press of Space after Group no longer ungroups the elements again**: the keyboard goes back to the
  menu, which shows it.
* **The explanation under the settings of a subtitle track no longer covers them** when another track is
  chosen.
* **The columns of the track tables, the states of the titles and the number badges of small buttons** are no
  longer cut off or in the way; a button shown less than 16 pixels high has no number until you zoom in. The
  heading of the videos, too long for the narrowest window in English, French and Spanish, now goes on to a
  second line.
* **Videos, projects and templates dropped on a text field are added or opened**, as elsewhere in the window,
  instead of their address being typed into the field.
* **Why the original sound of a track cannot be kept is read whole** in the Title tab, where it could be cut in
  German or in French.
* **Escape closes the box of missing files**, which opens the project without them.
* **The code of a color that is not opaque is written whole** where a form leaves its field little room, as in
  Italian or Spanish: smaller, instead of cut.
* **The Source title list of a video thumbnail is read whole** with the fonts of Linux too, where
  "(none — text only)" was cut in the narrowest window: the name of the list stands over it.
* **F2 (Return on macOS) no longer renames a layer that is out of sight**: one that the filter hides or of a
  closed group is left alone, and one scrolled out of the list is brought into view first. A closed group
  also stays closed when the list of layers is made again.

## 2.8.13 — 2027-01-01

Two fixes for the panel of a title, from which **Delete** could erase the selected element of the menu,
and a faster edit of a title whose chapter menu has many thumbnails: all three come from 2.11.0. The
project file and the `.bdtemplate` file do not change.

### Fixed

* **The first of the cases that the notes of 2.8.9 leave open is mended.** When an **Undo** or a **Redo**
  disables or hides the control of the panel of a title that had the keys (**Force the copy**, the sound
  list of an audio track, **Remove** under the subtitle tracks, the buttons of the pop-up menu, the
  chapter and picture controls, among others), the panel now keeps them: **Delete**, **B**, **T** and the
  arrows do not reach the menu until another control is chosen. The function keys and the shortcuts with
  **Ctrl** or **Alt** still work, and **Tab** goes on from the top of the panel. The same holds when a
  button takes itself away (**Remove**, an arrow that brings a track to the end of its list), and when an
  **Undo** turns the panel to the properties of the selection. The other case that those notes name, about
  the offset box, remains.
* **Delete pressed in the Title tab removed an element of the menu.** With a button selected on the menu
  and the keyboard on a button, a list or a box of the **Title** tab (after a click on the arrow that
  moves an audio track, for example), **Delete** removed that button from the menu, and **T** or **B**
  added a text or a button to it. From there, these keys no longer change the menu. The shortcuts with
  Ctrl or Alt and the function keys work as before, and so does typing in a field.
* **Editing a title whose chapter menu has hundreds of thumbnails is faster** (a film with hundreds of
  chapters).

Nothing was tried on a set-top player.

## 2.8.12 — 2026-12-31

Two fixes, those of 2.10.6, for the subtitles of a video whose sound starts before its picture. The
project file and the `.bdtemplate` file do not change. Compile such a disc again if a line was missing at
the end of its film. For a line missing at the start of a copied one, reduce the track's negative time
offset: the compilation now says what it takes there.

### Fixed

* **The last subtitle lines of a video whose sound starts before its picture could be missing.** The disc
  holds the first picture until it comes, so its film lasts that much longer than the picture, but the
  subtitles that BDStyler draws (from a text, or from the pictures of a DVD or a TV recording) were cut at
  the length of the picture: a line of the last moments, as long as the sound's lead, was missing or cut
  short, and one that a time offset moved there was reported as pushed out of the video. A television
  capture in a `.ts` could show it, and so could an `.mp4` or a `.vob`; an `.mkv` written by ffmpeg did not.
* **A negative time offset could take a line of a text, DVD or DVB track before the first picture of a
  video copied without re-encoding without a word**, when that picture comes after the sound. The
  compilation now warns of it, as it does for a PGS track copied from the video.

Nothing was tried on a set-top player.

## 2.8.11 — 2026-12-31

A fix, that of 2.10.5. Chapter menus could cut the names that BDStyler writes inside their buttons (“Depuis
le…”, “Chapitre…”), mostly in five columns. The project file and the `.bdtemplate` file do not change. A
menu already made keeps its cut names, even after **Update the chapter menu**: to mend only the button that
plays from the start, type a shorter text on it, such as “Début”, which an update keeps (unless it writes
the same word on a chapter button); to have all the names that BDStyler writes whole, delete all its pages,
generate it again, point your own buttons, and the end of any video, that led to it at its new first page,
and compile again.

### Fixed

* **The names that BDStyler writes are no longer cut inside the buttons of chapter menus.** In five columns,
  and in four in some languages, the button that plays from the start could read “Depuis le…” (“From the…”
  in English). It now says “Début” (Start, Anfang, Comienzo, Inizio) where its name would be cut, unless a
  chapter is called that: the letters of the chapter buttons are then made smaller instead. With wide fonts
  (Verdana on 720p discs; wider ones, such as Stencil, on 1080p discs too), “Chapitre 10” could read
  “Chapitre…”, mostly in five columns: the letters of all the chapter buttons are now smaller there, until
  such names are whole (the widest fonts can still cut them). Under a picture, these names are measured in
  the letters that draw them. Menus where no such name was cut come out as before, and a name of your own,
  typed or read from the video, is still cut when it is too long, unless it is a plain numbered one, such as
  “Chapter 9”, which is treated like BDStyler's. An arrow added later to pages that had none, as pages that
  are the disc's menu can get, now has the usual letter size of an arrow rather than that of the chapter
  buttons. **Update the chapter menu** keeps the size of the letters, so a number that it adds can still be
  cut.

Nothing was tried on a set-top player.

## 2.8.10 — 2026-12-31

A fix, that of 2.10.4: a video whose file carries a very long title could not be put on a disc. The project
file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose file has a title of more than 255 bytes could not be compiled** (255 plain letters, or about
  85 characters of Japanese or Chinese). ffmpeg wrote that title into each clip as its name and refused one
  this long (“Too long service or provider name”): the copy of the video failed, then its encoding, and no
  disc was made. A menu with such a video behind it failed the same way. Each clip now has a name of its own.

Nothing was tried on a set-top player.

## 2.8.9 — 2026-12-31

Fixes, those of 2.10.3: PGS subtitles shown late, the first line of a copied video missing when its
picture comes after its sound, a sound that starts late in a transport stream converted to stereo or
stopping the compilation, keys pressed after an Undo editing the menu or another subtitle track (not all
of them: see below), and the handles of a button hiding its number. The project file and the `.bdtemplate`
file do not change. Compile a disc again if its PGS subtitles showed late, or a line was missing at the
start of a copied video. If a 5.1 that starts late in a `.ts`, `.m2ts` or `.mts` video came out in stereo,
use **Analyze again** on its title (on Android, **Choose the video…** and pick the same file, then set its
tracks again), then compile the disc again.

### Fixed

* **A sound of a `.ts`, `.m2ts` or `.mts` video that starts late** (more than a second and a half into a
  video at the rate of a Blu-ray) has its channels and its rate read: a 5.1 was converted to stereo, and
  an AC-3 to copy stopped the compilation (`sample rate not set`). The analysis and the compilation read
  further into such a file (up to 100 MB or 100 seconds of it); a sound that starts later still is as
  before. A title analyzed by an earlier version keeps its stereo until **Analyze again** (on Android,
  until its video is chosen again), and an AC-3 that it copies asks for it.
* **PGS subtitles of a track that starts before the picture and the sound** of its `.ts`, `.m2ts` or `.mts`
  video, or a second or more before those of an `.mkv` video, showed late by as much. Their times are now
  counted on the clock of the clip, a screen already on at the first picture showing from it: compile such a
  disc again, after removing a time offset set on the track to make up for the delay.
* **Subtitles of a video copied without re-encoding whose picture comes after its sound**, or which was
  cut between two key pictures: a line already on screen at the first picture did not show. The subtitles
  of such a copy (PGS, text, DVD or DVB) now take that picture into account: a line already on screen
  there is shown from it, and the other lines keep their times (a screen of a PGS track that a negative
  time offset makes start before that picture is still left out, with a warning). Compile such a disc
  again.
* **An offset that takes screens of a copied PGS track out of the video warns of each of them, once**: a
  screen that the track shows again without drawing it anew was dropped without a word, and one that it
  sends again could be counted twice.
* **Keys pressed after an Undo had taken away the control in use in the panel of a title** (the offset box
  or a setting of a subtitle track removed or no longer burned, a list left with nothing to choose, the
  whole video) acted on the menu (**Delete** removed an element, **B** or **T** added one, the arrows moved
  it) or changed another subtitle track. The list of subtitle tracks, or the panel, now keeps them until a
  row is chosen or it is left. Other cases remain: when the Undo disables or hides another control that had
  the keys (**Force the copy** once the video is no longer copied, the sound list of an audio track no
  longer burned, **Remove** under the subtitle tracks, the buttons of the pop-up menu), another control of
  the panel gets them, and **Delete** still removes the selected element of the menu; and when the track of
  the offset box is removed and the track then selected is burned, the box keeps the keys for that track.
* **The handles of a selected button, or of its selected label, no longer cover the button's number**, as
  they did on small buttons, such as those of a pop-up menu, except where a handle still stands right on it:
  on a button 15 pixels or less high or wide on screen, or with a handle of a label laid over the picture.

Nothing was tried on a set-top player.

## 2.8.8 — 2026-12-31

A fix, that of 2.10.2: with **The text beside the picture**, chapter menus of five columns could cut
the names that BDStyler writes (“Chapit…”), mostly on 720p discs. The project file and the `.bdtemplate`
file do not change. A menu already made keeps its cut names, even after **Update the chapter menu**: to have
whole ones, delete all its pages, generate it again, point your own buttons, and the end of any video, that
led to it at its new first page, and compile again.

### Fixed

* **The names that BDStyler writes, such as “Chapitre 1”, are no longer cut beside their pictures in menus
  of five columns.** Many of the plates beside the pictures could not hold a word such as “Chapitre”,
  “Capítulo” or the Italian “Dall'inizio” (the button that plays from the start), even in the smallest
  letters of these menus. There the pictures of all the pages are now a little narrower, and the plates as
  much wider, unless a picture would then be too small. Menus where no such name was cut come out as before,
  and a name of your own, typed or read from the video, is still cut when it is too long.

Nothing was tried on a set-top player.

## 2.8.7 — 2026-12-31

A fix, that of 2.10.1: a chapter could open a picture away from the one that the chapter editor shows, the
arrows of the preview could skip a picture, and the end of a video whose picture starts after its sound was
out of reach. The project file keeps its schema (the analysis of a video has one more field, `end_ms`,
which earlier versions ignore) and the `.bdtemplate` file does not change. Compile a disc again for its
chapters.

### Fixed

* **A chapter could open a picture after the one that the chapter editor shows** (or before it). The time of a
  chapter is kept in whole milliseconds and can fall just after its picture (most often for the chapters taken
  from the video or found by **Detect**, at 23.976 and 29.97 pictures a second); and a disc can run at another
  rate than its video (24 on 23.976, 30 on 29.97, 25 on 23.976, 23.976 on 25), take one picture in two, or
  weave built fields. Each chapter of an encoded video is now on the picture of the disc that shows what the
  editor shows; where a change of rate leaves that picture out, on the next one. A copied video keeps its
  chapters on its key pictures, as before.
* **◀ and ▶ in the preview** could show the same picture twice and then skip one, from an instant about a
  millisecond after a picture. On a video of a variable frame rate, **▶** also showed the same picture press
  after press: it now goes to the next picture each time.
* **The end of a video whose picture starts after its sound** (MP4, and Matroska files written by
  mkvmerge): the chapter editor and the preview could not reach its last moments, as long as the delay,
  and compiling refused a chapter there. Use **Analyze again** on the title for the editor to reach them;
  compiling already does.

Nothing was tried on a set-top player.

## 2.8.6 — 2026-12-30

A fix, that of 2.9.3: a video whose picture starts after its sound (a television capture, an MKV or an
MP4) could lose and double pictures all along the film, and some of its chapters landed a picture away.
The project file and the `.bdtemplate` file do not change. Compile such a disc again.

### Fixed

* **A picture that starts about half a picture of the disc after its sound no longer drops and doubles
  pictures.** An MKV gives its times in whole milliseconds, so each picture was rounded one way or the other:
  an MKV at 29.97 pictures a second, 17 ms late, lost 44 pictures out of 120 and showed 44 twice (at
  23.976 and 21 ms, 28 out of 96). Deinterlaced videos, native 1080i and fields built from a 50 or 59.94
  video were hit too. Nothing was lost at 8 ms, or in an MP4. The disc now shows the same pictures as
  without the delay, after the wait for the first one.
* **Fields built from a 50 or 59.94 pictures a second video** (1080i): chapters came a picture early for
  some delays, and the end of the film could lose its last picture (59.94 pictures a second, 9 ms).
* **A delay of half a picture** could be counted a picture short (580 ms at 25 pictures a second), and the
  chapters then came a picture early.
* **A picture less than half a picture late**: a chapter detected in the video, or taken from its file,
  could open a picture late.
* **The chapter editor** shows a chapter at its own instant (on a video whose picture starts late, it could
  show the next picture), and **◀** and **▶** step from it by whole pictures.

Nothing was tried on a set-top player.

## 2.8.5 — 2026-12-30

Two fixes, those of 2.9.2: a new project was proposed in the folder of BDStyler, where it could not be saved, and the arrows
of the remote could lose a button of a chapter menu. The project file and the `.bdtemplate` file do not
change.

### Fixed

* **Saving a new project** proposes your Documents folder, or the folder of the project you used last, instead
  of the folder of BDStyler: installed for all users, under `C:\Program Files`, it refused the file
  (“Permission denied”). Exporting a template did the same, and is proposed there too.
* **Every other file dialog** opens in a folder of yours instead of the folder of BDStyler: where you last
  chose a file of the same kind, beside the project, or else in Documents, Pictures, Videos or Music.
* **A folder that is gone** (an unplugged drive, a renamed folder) no longer makes a dialog open in the
  folder of BDStyler: **Save as** on such a project proposes it elsewhere.
* A project given by a relative path on the command line no longer has its disc folder and ISO image refused
  (“must be a full path”).
* **Arrows of a chapter menu with the text beside the picture**: they were computed from the pictures alone,
  so that Left from the first chapter of a page did not reach **Previous**. They are computed from the whole
  buttons. For a menu already made: **Compute the menu navigation** (the menu's Navigation tab) on each of
  its pages, then compile again. The arrows that the editor draws for them
  (**View → Navigation links**) no longer cross the names.

## 2.8.4 — 2026-12-29

A fix, that of 2.9.1: a video whose sound starts before its picture lost its last moment, and its chapters came early. The
project file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose sound starts before its picture** (a television capture in a `.ts`, for example) keeps the
  end of its picture, and its chapters fall on the pictures that the chapter editor shows: they came that much
  early, and the last moment of the film was missing. If you typed chapters later to make up for it, move them
  back. A copy without re-encoding of such an MP4 or MKV video no longer puts its chapters late by that much.
  Compile such a disc again.

## 2.8.3 — 2026-12-29

**1920 × 1080 H.264 videos in progressive pictures at 25 and 29.97 a second can now be copied without
re-encoding** (experimental), after a user's comment on a forum: BDStyler never copied those (interlaced
1080i videos have been copied since 1.3.0). They were converted, and ticking **Force the copy (at your own
risk)** only stopped the compilation. Those coded as interlaced (PsF) are copied when you ask for a copy,
if they pass the other checks of a copy; truly progressive ones only when you force it, on a disc at their
rate. The project file keeps its schema.

### Changed

* **Force the copy (at your own risk) now takes a truly progressive 1920 × 1080 H.264 video at 25 or 29.97
  onto a 1080 disc at its rate, a DVD (AVCHD) included** (experimental, **outside the Blu-ray standard**,
  tried on no player), in the applications for computers (the Android application has no such box): set the
  title to **Copy without re-encoding (experimental)**, tick **Force the copy (at your own risk)** and set the
  frame rate of the disc to that of the video in the compile window. Blu-ray has these rates in 1080i only:
  the clip information and the PlayList of such a title declare it 1080p at its rate, while the index, the
  menus and the other titles stay 1080i; its pictures stay progressive. The checks warn of each such title,
  and a player may refuse it or show it wrongly. Unlike a forced copy at 50 or 59.94, its profile, its level,
  its sampling, its constant rate and its bit rate do not stop it (the checks name what the analysis sees of
  them; a `.mts` file says no bit rate): a 10-bit video, one at a variable rate, or one above 40 Mbit/s (16 on a
  DVD) goes onto the disc as it is. A video that its file
  says to turn stops the compilation.

### Fixed

* **A 25 or 29.97 video coded as interlaced with progressive pictures (PsF) can be copied as it is.** ffprobe
  reads it as progressive, so BDStyler refused to copy it, even the videos that BDStyler itself writes for a
  disc at 25 or 29.97. The analysis now also reads the stream's parameter sets: **Copy without re-encoding**
  takes such a video onto a 1080 disc at its rate, if it passes the other checks of a copy (on a DVD its peak
  rate must be 16 Mbit/s at most, so a video that BDStyler made for a Blu-ray disc is re-encoded there). A
  video that its file says to turn is encoded, which turns it. A video analyzed by an earlier version has to
  be analyzed again (**Analyze again**): the checks ask for it.
* **A forced copy of a video at a variable rate (as many phones record) says so**, among the checks that it
  goes without: it was made without a word about it.

## 2.8.2 — 2026-12-28

Fixes of 2.8.1 and of earlier versions: PGS subtitles of a `.ts`, `.m2ts` or `.mts` video could show a few
seconds early, a movie with many sound and subtitle tracks failed after all its encoding, and console windows
opened while a disc was compiled on Windows. The project file and the `.bdtemplate` file do not change.

### Fixed

* **PGS subtitles taken from a `.ts`, `.m2ts` or `.mts` video no longer show a few seconds early** when the
  first one comes in the first seconds of the video (since 1.1.1): compile such a disc again.
* **A movie with many sound and subtitle tracks now compiles.** Such a movie (7 sounds and 10 subtitles
  could be enough) failed after all its encoding, with `IndexError: index out of range` or a track said to
  be missing from its clip: the table of its streams (the PMT) runs over one transport packet, and
  the library that writes the disc (`bdmvkit` 0.8.0) read the first one only. BDStyler now reads it whole, and
  marks the DTS-HD tracks in it whatever its length. The **Diagnose a disc** check of such a clip reads it
  whole too. Such a disc has not been tried on a player.
* **No more than 32 sound tracks per title**, the most that a Blu-ray title holds, as for the subtitles: the
  checked tracks after the thirty-second are left out of the disc, with a warning before the compilation
  starts; the report of the analysis, and the track list of the title (on a computer as on Android), say
  which ones.
* **Many AC-3 sounds leave the picture less of the stream**: past 5.76 Mbit/s of them together (nine of
  640 kbit/s; a copied track counts for 640 whatever its rate), the peak rate of the picture is what their
  rates leave of a disc's stream, its packet headers counted (36.8 Mbit/s with twelve sounds of 640 kbit/s),
  instead of 40 Mbit/s, which could go over with them. A video copied without re-encoding that announces
  more is now re-encoded, unless the copy is forced. A forced copy at 1080p 50 or
  59.94 that averages more than that stops the compilation.
* **No console window opens any more on Windows** while videos are analyzed and a disc is compiled:
  ffmpeg and ffprobe, those that the disc library starts too, run without a window of their own.
* **A compilation stopped with Ctrl+C in `bdstyler-cli` while a menu is encoded** is reported as
  cancelled, not as failed.

## 2.8.1 — 2026-12-28

A fix of 2.8.0 and of earlier versions: **Copy without re-encoding** wrote a video that its file says to
turn sideways or upside down. The project file and the `.bdtemplate` file do not change.

### Fixed

* **A video that its file says to turn is no longer copied sideways or upside down.** A phone records a video
  held upright, or upside down, with pictures stored as the sensor sees them and a note in the file for players to
  turn them. **Copy without re-encoding** took those pictures as they are stored, onto a disc that has no such
  note, and said nothing: it now encodes such a video, which turns it, and says why. A forced copy stops the
  compilation with that reason before anything is written, as a forced copy at 1080p 50 or 59.94 did already.
  Videos that are encoded were always turned. Compile again a disc with such a video.

## 2.8.0 — 2026-12-28

**Menus: a chosen length with fades, a video behind the menu, the text of a video button apart from its
picture, and several elements resized at once**, the four suggestions of a user who tested 2.6.0.
**Nothing of it has been tried on a player.**

### Added

* **The length and the fades of a menu with music** ([issue 45](https://github.com/pprriieeuurr/BDStyler/issues/45)).
  In the properties of the menu, **Menu length**: **Automatic (≥ 5 min)**, as before, or from 5 seconds to an
  hour, the music repeated and cut there; a short clip makes a much smaller menu, made much faster, which the
  player starts again more often. **Fade-in** and **Fade-out** of the music, 0 to 60 seconds, once over the
  whole clip. On the command line, `bdstyler-cli new --menu-length`, `--fade-in` and `--fade-out`; on
  Android too.
* **A video behind a menu** ([issue 2](https://github.com/pprriieeuurr/BDStyler/issues/2), experimental). The
  **Looping video** background is now burned, on a Blu-ray at 1080 or 720 and on an AVCHD disc: the video plays
  in a loop behind the buttons, filled, fitted or stretched; its own sound is not used, and the menu music
  plays with it. Such a menu takes more room on the disc, which the size gauge counts, and a few minutes to
  encode. On the command line, `--video-background`; on Android too. The editor shows the first picture of
  the video.
* **The text of a video button apart from its picture** ([issue 47](https://github.com/pprriieeuurr/BDStyler/issues/47)).
  In the properties of a button that shows a video, **Text separate from the picture**, then **Below**,
  **Right**, **Left** or **Above**, or place it by hand: the text gets a plate of its own, where it wraps on
  several lines; a name too long for its plate is drawn in smaller letters, then cut, and a bigger plate shows
  it larger. The chapter menus can put **The text beside the picture**: the letters of the chapter names then get
  smaller as needed so that long names fit (a very long one is still cut, and with 4 or 5 columns a long one can
  be). On Android, a **Label** choice puts the text under, right of, left of or above the picture; moving or
  resizing the text by hand, and **The text beside the picture** in the chapter menus, are on the computer only.
* **Several elements resized at once** ([issue 48](https://github.com/pprriieeuurr/BDStyler/issues/48), on a
  computer). Handles around the selection, or a group, resize all of it as one block, keeping the spaces
  between the elements in proportion; its position and size can also be typed. **Keep proportions** and
  **Resize the text too** say what changes with it.

### Changed

* **The project file moves to schema 14**: 2.7 and every earlier release refuse a project or a template saved
  by this version.
* A project that already had a looping video background, which was ignored until now with a warning, puts the
  video on the disc on every menu that has it, including chapter pages made from such a menu, each with a clip
  of its own (up to about 400 MB per 5 minutes on a Blu-ray). A video that is missing, cannot be read or holds
  no video now stops the compilation. Until you choose the video again, the size gauge counts at least 10
  minutes of it for each of these menus.

### Fixed

* The length of the music of a menu is now read from its sound, not from the header of its file, which some
  files get wrong (some AAC or MP3 files, music taken from a video): a menu could end in silence, or cut the
  music.
* A music of a menu made of several sounds put end to end (a chained Ogg or Opus file, FLAC files glued
  together) is repeated whole: earlier versions repeated only a part of it, which could make the menu start
  again after a few seconds. (Of a chained Ogg or Opus file whose parts differ in number of channels or sample
  rate, only the first part is used, as ffmpeg reads no further.)

## 2.7.11 — 2027-01-01

Two fixes for the panel of a title, from which **Delete** could erase the selected element of the menu,
and a faster edit of a title whose chapter menu has many thumbnails: all three come from 2.11.0. The
project file and the `.bdtemplate` file do not change.

### Fixed

* **The first of the cases that the notes of 2.7.7 leave open is mended.** When an **Undo** or a **Redo**
  disables or hides the control of the panel of a title that had the keys (**Force the copy**, the sound
  list of an audio track, **Remove** under the subtitle tracks, the buttons of the pop-up menu, the
  chapter and picture controls, among others), the panel now keeps them: **Delete**, **B**, **T** and the
  arrows do not reach the menu until another control is chosen. The function keys and the shortcuts with
  **Ctrl** or **Alt** still work, and **Tab** goes on from the top of the panel. The same holds when a
  button takes itself away (**Remove**, an arrow that brings a track to the end of its list), and when an
  **Undo** turns the panel to the properties of the selection. The other case that those notes name, about
  the offset box, remains.
* **Delete pressed in the Title tab removed an element of the menu.** With a button selected on the menu
  and the keyboard on a button, a list or a box of the **Title** tab (after a click on the arrow that
  moves an audio track, for example), **Delete** removed that button from the menu, and **T** or **B**
  added a text or a button to it. From there, these keys no longer change the menu. The shortcuts with
  Ctrl or Alt and the function keys work as before, and so does typing in a field.
* **Editing a title whose chapter menu has hundreds of thumbnails is faster** (a film with hundreds of
  chapters).

Nothing was tried on a set-top player.

## 2.7.10 — 2026-12-31

Two fixes, those of 2.10.6, for the subtitles of a video whose sound starts before its picture. The
project file and the `.bdtemplate` file do not change. Compile such a disc again if a line was missing at
the end of its film. For a line missing at the start of a copied one, reduce the track's negative time
offset: the compilation now says what it takes there.

### Fixed

* **The last subtitle lines of a video whose sound starts before its picture could be missing.** The disc
  holds the first picture until it comes, so its film lasts that much longer than the picture, but the
  subtitles that BDStyler draws (from a text, or from the pictures of a DVD or a TV recording) were cut at
  the length of the picture: a line of the last moments, as long as the sound's lead, was missing or cut
  short, and one that a time offset moved there was reported as pushed out of the video. A television
  capture in a `.ts` could show it, and so could an `.mp4` or a `.vob`; an `.mkv` written by ffmpeg did not.
* **A negative time offset could take a line of a text, DVD or DVB track before the first picture of a
  video copied without re-encoding without a word**, when that picture comes after the sound. The
  compilation now warns of it, as it does for a PGS track copied from the video.

Nothing was tried on a set-top player.

## 2.7.9 — 2026-12-31

A fix, that of 2.10.5. Chapter menus could cut the names that BDStyler writes inside their buttons (“Depuis
le…”, “Chapitre…”), mostly in five columns. The project file and the `.bdtemplate` file do not change. A
menu already made keeps its cut names, even after **Update the chapter menu**: to mend only the button that
plays from the start, type a shorter text on it, such as “Début”, which an update keeps (unless it writes
the same word on a chapter button); to have all the names that BDStyler writes whole, delete all its pages,
generate it again, point your own buttons, and the end of any video, that led to it at its new first page,
and compile again.

### Fixed

* **The names that BDStyler writes are no longer cut inside the buttons of chapter menus.** In five columns,
  and in four in some languages, the button that plays from the start could read “Depuis le…” (“From the…”
  in English). It now says “Début” (Start, Anfang, Comienzo, Inizio) where its name would be cut, unless a
  chapter is called that: the letters of the chapter buttons are then made smaller instead. With wide fonts
  (Verdana on 720p discs; wider ones, such as Stencil, on 1080p discs too), “Chapitre 10” could read
  “Chapitre…”, mostly in five columns: the letters of all the chapter buttons are now smaller there, until
  such names are whole (the widest fonts can still cut them). Under a picture, these names are measured in
  the letters that draw them. Menus where no such name was cut come out as before, and a name of your own,
  typed or read from the video, is still cut when it is too long, unless it is a plain numbered one, such as
  “Chapter 9”, which is treated like BDStyler's. An arrow added later to pages that had none, as pages that
  are the disc's menu can get, now has the usual letter size of an arrow rather than that of the chapter
  buttons. **Update the chapter menu** keeps the size of the letters, so a number that it adds can still be
  cut.

Nothing was tried on a set-top player.

## 2.7.8 — 2026-12-31

A fix, that of 2.10.4: a video whose file carries a very long title could not be put on a disc. The project
file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose file has a title of more than 255 bytes could not be compiled** (255 plain letters, or about
  85 characters of Japanese or Chinese). ffmpeg wrote that title into each clip as its name and refused one
  this long (“Too long service or provider name”): the copy of the video failed, then its encoding, and no
  disc was made. Each clip now has a name of its own.

Nothing was tried on a set-top player.

## 2.7.7 — 2026-12-31

Fixes, those of 2.10.3: PGS subtitles shown late, the first line of a copied video missing when its
picture comes after its sound, a sound that starts late in a transport stream converted to stereo or
stopping the compilation, keys pressed after an Undo editing the menu or another subtitle track (not all
of them: see below), and the handles of a button hiding its number. The project file and the `.bdtemplate`
file do not change. Compile a disc again if its PGS subtitles showed late, or a line was missing at the
start of a copied video. If a 5.1 that starts late in a `.ts`, `.m2ts` or `.mts` video came out in stereo,
use **Analyze again** on its title (on Android, **Choose the video…** and pick the same file, then set its
tracks again), then compile the disc again.

### Fixed

* **A sound of a `.ts`, `.m2ts` or `.mts` video that starts late** (more than a second and a half into a
  video at the rate of a Blu-ray) has its channels and its rate read: a 5.1 was converted to stereo, and
  an AC-3 to copy stopped the compilation (`sample rate not set`). The analysis and the compilation read
  further into such a file (up to 100 MB or 100 seconds of it); a sound that starts later still is as
  before. A title analyzed by an earlier version keeps its stereo until **Analyze again** (on Android,
  until its video is chosen again), and an AC-3 that it copies asks for it.
* **PGS subtitles of a track that starts before the picture and the sound** of its `.ts`, `.m2ts` or `.mts`
  video, or a second or more before those of an `.mkv` video, showed late by as much. Their times are now
  counted on the clock of the clip, a screen already on at the first picture showing from it: compile such a
  disc again, after removing a time offset set on the track to make up for the delay.
* **Subtitles of a video copied without re-encoding whose picture comes after its sound**, or which was
  cut between two key pictures: a line already on screen at the first picture did not show. The subtitles
  of such a copy (PGS, text, DVD or DVB) now take that picture into account: a line already on screen
  there is shown from it, and the other lines keep their times (a screen of a PGS track that a negative
  time offset makes start before that picture is still left out, with a warning). Compile such a disc
  again.
* **An offset that takes screens of a copied PGS track out of the video warns of each of them, once**: a
  screen that the track shows again without drawing it anew was dropped without a word, and one that it
  sends again could be counted twice.
* **Keys pressed after an Undo had taken away the control in use in the panel of a title** (the offset box
  or a setting of a subtitle track removed or no longer burned, a list left with nothing to choose, the
  whole video) acted on the menu (**Delete** removed an element, **B** or **T** added one, the arrows moved
  it) or changed another subtitle track. The list of subtitle tracks, or the panel, now keeps them until a
  row is chosen or it is left. Other cases remain: when the Undo disables or hides another control that had
  the keys (**Force the copy** once the video is no longer copied, the sound list of an audio track no
  longer burned, **Remove** under the subtitle tracks, the buttons of the pop-up menu), another control of
  the panel gets them, and **Delete** still removes the selected element of the menu; and when the track of
  the offset box is removed and the track then selected is burned, the box keeps the keys for that track.
* **The handles of a selected button no longer cover the button's number**, as they did on small buttons,
  such as those of a pop-up menu, except on a button 15 pixels or less high or wide on screen, where a
  handle can still stand right on it.

Nothing was tried on a set-top player.

## 2.7.6 — 2026-12-31

A fix, that of 2.10.1: a chapter could open a picture away from the one that the chapter editor shows, the
arrows of the preview could skip a picture, and the end of a video whose picture starts after its sound was
out of reach. The project file keeps its schema (the analysis of a video has one more field, `end_ms`,
which earlier versions ignore) and the `.bdtemplate` file does not change. Compile a disc again for its
chapters.

### Fixed

* **A chapter could open a picture after the one that the chapter editor shows** (or before it). The time of a
  chapter is kept in whole milliseconds and can fall just after its picture (most often for the chapters taken
  from the video or found by **Detect**, at 23.976 and 29.97 pictures a second); and a disc can run at another
  rate than its video (24 on 23.976, 30 on 29.97, 25 on 23.976, 23.976 on 25), take one picture in two, or
  weave built fields. Each chapter of an encoded video is now on the picture of the disc that shows what the
  editor shows; where a change of rate leaves that picture out, on the next one. A copied video keeps its
  chapters on its key pictures, as before.
* **◀ and ▶ in the preview** could show the same picture twice and then skip one, from an instant about a
  millisecond after a picture. On a video of a variable frame rate, **▶** also showed the same picture press
  after press: it now goes to the next picture each time.
* **The end of a video whose picture starts after its sound** (MP4, and Matroska files written by
  mkvmerge): the chapter editor and the preview could not reach its last moments, as long as the delay,
  and compiling refused a chapter there. Use **Analyze again** on the title for the editor to reach them;
  compiling already does.

Nothing was tried on a set-top player.

## 2.7.5 — 2026-12-30

A fix, that of 2.9.3: a video whose picture starts after its sound (a television capture, an MKV or an
MP4) could lose and double pictures all along the film, and some of its chapters landed a picture away.
The project file and the `.bdtemplate` file do not change. Compile such a disc again.

### Fixed

* **A picture that starts about half a picture of the disc after its sound no longer drops and doubles
  pictures.** An MKV gives its times in whole milliseconds, so each picture was rounded one way or the other:
  an MKV at 29.97 pictures a second, 17 ms late, lost 44 pictures out of 120 and showed 44 twice (at
  23.976 and 21 ms, 28 out of 96). Deinterlaced videos, native 1080i and fields built from a 50 or 59.94
  video were hit too. Nothing was lost at 8 ms, or in an MP4. The disc now shows the same pictures as
  without the delay, after the wait for the first one.
* **Fields built from a 50 or 59.94 pictures a second video** (1080i): chapters came a picture early for
  some delays, and the end of the film could lose its last picture (59.94 pictures a second, 9 ms).
* **A delay of half a picture** could be counted a picture short (580 ms at 25 pictures a second), and the
  chapters then came a picture early.
* **A picture less than half a picture late**: a chapter detected in the video, or taken from its file,
  could open a picture late.
* **The chapter editor** shows a chapter at its own instant (on a video whose picture starts late, it could
  show the next picture), and **◀** and **▶** step from it by whole pictures.

Nothing was tried on a set-top player.

## 2.7.4 — 2026-12-30

A fix, that of 2.9.2: a new project was proposed in the folder of BDStyler, where it could not be saved. The project
file and the `.bdtemplate` file do not change.

### Fixed

* **Saving a new project** proposes your Documents folder, or the folder of the project you used last, instead
  of the folder of BDStyler: installed for all users, under `C:\Program Files`, it refused the file
  (“Permission denied”). Exporting a template did the same, and is proposed there too.
* **Every other file dialog** opens in a folder of yours instead of the folder of BDStyler: where you last
  chose a file of the same kind, beside the project, or else in Documents, Pictures, Videos or Music.
* **A folder that is gone** (an unplugged drive, a renamed folder) no longer makes a dialog open in the
  folder of BDStyler: **Save as** on such a project proposes it elsewhere.
* A project given by a relative path on the command line no longer has its disc folder and ISO image refused
  (“must be a full path”).

## 2.7.3 — 2026-12-29

A fix, that of 2.9.1: a video whose sound starts before its picture lost its last moment, and its chapters came early. The
project file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose sound starts before its picture** (a television capture in a `.ts`, for example) keeps the
  end of its picture, and its chapters fall on the pictures that the chapter editor shows: they came that much
  early, and the last moment of the film was missing. If you typed chapters later to make up for it, move them
  back. A copy without re-encoding of such an MP4 or MKV video no longer puts its chapters late by that much.
  Compile such a disc again.

## 2.7.2 — 2026-12-28

Fixes: PGS subtitles of a `.ts`, `.m2ts` or `.mts` video could show a few seconds early, a movie with many sound
and subtitle tracks failed after all its encoding, and console windows opened while a disc was compiled on
Windows. They are those of 2.8.2. The project file and the `.bdtemplate` file do not change.

### Fixed

* **PGS subtitles taken from a `.ts`, `.m2ts` or `.mts` video no longer show a few seconds early** when the
  first one comes in the first seconds of the video (since 1.1.1): compile such a disc again.
* **A movie with many sound and subtitle tracks now compiles.** Such a movie (7 sounds and 10 subtitles
  could be enough) failed after all its encoding, with `IndexError: index out of range` or a track said to
  be missing from its clip: the table of its streams (the PMT) runs over one transport packet, and
  the library that writes the disc (`bdmvkit` 0.8.0) read the first one only. BDStyler now reads it whole, and
  marks the DTS-HD tracks in it whatever its length. The **Diagnose a disc** check of such a clip reads it
  whole too. Such a disc has not been tried on a player.
* **No more than 32 sound tracks per title**, the most that a Blu-ray title holds, as for the subtitles: the
  checked tracks after the thirty-second are left out of the disc, with a warning before the compilation
  starts; the report of the analysis, and the track list of the title (on a computer as on Android), say
  which ones.
* **Many AC-3 sounds leave the picture less of the stream**: past 5.76 Mbit/s of them together (nine of
  640 kbit/s; a copied track counts for 640 whatever its rate), the peak rate of the picture is what their
  rates leave of a disc's stream, its packet headers counted (36.8 Mbit/s with twelve sounds of 640 kbit/s),
  instead of 40 Mbit/s, which could go over with them. A video copied without re-encoding that announces
  more is now re-encoded, unless the copy is forced. A forced copy at 1080p 50 or
  59.94 that averages more than that stops the compilation.
* **No console window opens any more on Windows** while videos are analyzed and a disc is compiled:
  ffmpeg and ffprobe, those that the disc library starts too, run without a window of their own.
* **A compilation stopped with Ctrl+C in `bdstyler-cli` while a menu is encoded** is reported as
  cancelled, not as failed.

## 2.7.1 — 2026-12-28

Fixes: **Copy without re-encoding** wrote a video that its file says to turn sideways or upside down, and a menu
with music could end in silence, cut its music or repeat only a part of it. The project file and the
`.bdtemplate` file do not change.

### Fixed

* **A video that its file says to turn is no longer copied sideways or upside down.** A phone records a video
  held upright, or upside down, with pictures stored as the sensor sees them and a note in the file for players to
  turn them. **Copy without re-encoding** took those pictures as they are stored, onto a disc that has no such
  note, and said nothing: it now encodes such a video, which turns it, and says why. A forced copy stops the
  compilation with that reason before anything is written, as a forced copy at 1080p 50 or 59.94 did already.
  Videos that are encoded were always turned. Compile again a disc with such a video.
* **A menu with music could end in silence, or cut the music**, when the header of its sound file tells a wrong
  length (some AAC or MP3 files, music taken from a video): a music that lasts five minutes or more by that
  header, on a disc without **Normalize the volume**, was given to the disc as it is. It is now written to the
  working folder first, and the menu lasts what the music plays. How many times a music is repeated still comes
  from that header, so a header that overstates the length can make a menu shorter than five minutes. Compile
  again a disc with such a music.
* **A menu music made of several sounds put end to end** (a chained Ogg or Opus file, FLAC files glued
  together) is now repeated whole: only a part of it was repeated, which could make a menu much shorter than
  five minutes. (Of a chained Ogg or Opus file whose parts differ in number of channels or sample rate, only
  the first part is used, as ffmpeg reads no further; a chained Opus file that ffmpeg gives no length for,
  such as a long one, is still refused.) Compile again a disc with such a music.

## 2.7.0 — 2026-12-28

**Texts can follow the names of the videos, and compiled discs can have a folder of their own** (issues
[42](https://github.com/pprriieeuurr/BDStyler/issues/42) and
[43](https://github.com/pprriieeuurr/BDStyler/issues/43), asked by a viewer): a text or a button shows the name
of a video and follows it when the video is renamed, the names can come from a list, and **Compile disc**
proposes its outputs in the folder that you chose and remembers whether you also make an ISO image. The
project file moves to schema 13: 2.6 and every earlier release refuse a project saved by 2.7.0.

### Added

* **A folder for your discs** ([issue 43](https://github.com/pprriieeuurr/BDStyler/issues/43)). The
  **Compile disc** window proposes its outputs in the folder chosen for the discs, instead of next to the
  project: keep it with the **star** next to **Browse…** (it keeps the folder that holds the disc shown,
  or an empty folder that you chose, and the disc then goes in it), or set it in **File → Preferences**,
  under **Compiled discs**. While that folder is missing (a drive that is unplugged), the outputs are
  proposed as before and the checks say so.
* **"Also create an ISO image" is remembered** from one disc to the next, once you tick or untick it and
  compile; it is also in the preferences. "Burn the disc at the end" and the draft mode are deliberately
  not remembered.
* **Texts that follow the names of the videos** ([issue 42](https://github.com/pprriieeuurr/BDStyler/issues/42)).
  A text or a button can show the name of a video (**Video name** in the **Properties** tab): renaming the
  video rewrites it, writing another text by hand detaches it, and a button that shows the name of its
  video and is set to play another one takes that one's name. In BDStyler's templates, the movie's heading
  (**Movie**, **Movie and extras**, **Direct play**) does, and so do the buttons that bear the name of a
  video. Projects and templates made before 2.7.0 have no such links: choose **Video name** for the texts
  that should follow. On Android, renaming a video in the project editor updates the texts that follow it;
  **Video name**, the lists and the folder of the discs are in the applications for computers.
* **Names read from a list**: a plain text file, one name per line, in the order of the videos. On the **New**
  page, **Name the videos from a list** applies it to each project made from a template (BDStyler remembers the
  file); in an open project, **Name the videos from a list…** renames them in one step (and the buttons that
  bore their old names then follow them); on the command line, `bdstyler-cli new --names FILE`.

### Changed

* **The project file moves to schema 13** (for the texts that follow names): 2.6 and every earlier release
  refuse a project or a template saved by this version.
* On Windows, a disc folder on a drive that is not there is now said before the compilation starts, like an
  ISO image there.
* The preferences scroll on a screen too short for them.

## 2.6.13 — 2027-01-01

Two fixes for the panel of a title, from which **Delete** could erase the selected element of the menu,
and a faster edit of a title whose chapter menu has many thumbnails: all three come from 2.11.0. The
project file and the `.bdtemplate` file do not change.

### Fixed

* **The first of the cases that the notes of 2.6.9 leave open is mended.** When an **Undo** or a **Redo**
  disables or hides the control of the panel of a title that had the keys (**Force the copy**, the sound
  list of an audio track, **Remove** under the subtitle tracks, the buttons of the pop-up menu, the
  chapter and picture controls, among others), the panel now keeps them: **Delete**, **B**, **T** and the
  arrows do not reach the menu until another control is chosen. The function keys and the shortcuts with
  **Ctrl** or **Alt** still work, and **Tab** goes on from the top of the panel. The same holds when a
  button takes itself away (**Remove**, an arrow that brings a track to the end of its list), and when an
  **Undo** turns the panel to the properties of the selection. The other case that those notes name, about
  the offset box, remains.
* **Delete pressed in the Title tab removed an element of the menu.** With a button selected on the menu
  and the keyboard on a button, a list or a box of the **Title** tab (after a click on the arrow that
  moves an audio track, for example), **Delete** removed that button from the menu, and **T** or **B**
  added a text or a button to it. From there, these keys no longer change the menu. The shortcuts with
  Ctrl or Alt and the function keys work as before, and so does typing in a field.
* **Editing a title whose chapter menu has hundreds of thumbnails is faster** (a film with hundreds of
  chapters).

Nothing was tried on a set-top player.

## 2.6.12 — 2026-12-31

Two fixes, those of 2.10.6, for the subtitles of a video whose sound starts before its picture. The
project file and the `.bdtemplate` file do not change. Compile such a disc again if a line was missing at
the end of its film. For a line missing at the start of a copied one, reduce the track's negative time
offset: the compilation now says what it takes there.

### Fixed

* **The last subtitle lines of a video whose sound starts before its picture could be missing.** The disc
  holds the first picture until it comes, so its film lasts that much longer than the picture, but the
  subtitles that BDStyler draws (from a text, or from the pictures of a DVD or a TV recording) were cut at
  the length of the picture: a line of the last moments, as long as the sound's lead, was missing or cut
  short, and one that a time offset moved there was reported as pushed out of the video. A television
  capture in a `.ts` could show it, and so could an `.mp4` or a `.vob`; an `.mkv` written by ffmpeg did not.
* **A negative time offset could take a line of a text, DVD or DVB track before the first picture of a
  video copied without re-encoding without a word**, when that picture comes after the sound. The
  compilation now warns of it, as it does for a PGS track copied from the video.

Nothing was tried on a set-top player.

## 2.6.11 — 2026-12-31

A fix, that of 2.10.5. Chapter menus could cut the names that BDStyler writes inside their buttons (“Depuis
le…”, “Chapitre…”), mostly in five columns. The project file and the `.bdtemplate` file do not change. A
menu already made keeps its cut names, even after **Update the chapter menu**: to mend only the button that
plays from the start, type a shorter text on it, such as “Début”, which an update keeps (unless it writes
the same word on a chapter button); to have all the names that BDStyler writes whole, delete all its pages,
generate it again, point your own buttons, and the end of any video, that led to it at its new first page,
and compile again.

### Fixed

* **The names that BDStyler writes are no longer cut inside the buttons of chapter menus.** In five columns,
  and in four in some languages, the button that plays from the start could read “Depuis le…” (“From the…”
  in English). It now says “Début” (Start, Anfang, Comienzo, Inizio) where its name would be cut, unless a
  chapter is called that: the letters of the chapter buttons are then made smaller instead. With wide fonts
  (Verdana on 720p discs; wider ones, such as Stencil, on 1080p discs too), “Chapitre 10” could read
  “Chapitre…”, mostly in five columns: the letters of all the chapter buttons are now smaller there, until
  such names are whole (the widest fonts can still cut them). Under a picture, these names are measured in
  the letters that draw them. Menus where no such name was cut come out as before, and a name of your own,
  typed or read from the video, is still cut when it is too long, unless it is a plain numbered one, such as
  “Chapter 9”, which is treated like BDStyler's. An arrow added later to pages that had none, as pages that
  are the disc's menu can get, now has the usual letter size of an arrow rather than that of the chapter
  buttons. **Update the chapter menu** keeps the size of the letters, so a number that it adds can still be
  cut.

Nothing was tried on a set-top player.

## 2.6.10 — 2026-12-31

A fix, that of 2.10.4: a video whose file carries a very long title could not be put on a disc. The project
file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose file has a title of more than 255 bytes could not be compiled** (255 plain letters, or about
  85 characters of Japanese or Chinese). ffmpeg wrote that title into each clip as its name and refused one
  this long (“Too long service or provider name”): the copy of the video failed, then its encoding, and no
  disc was made. Each clip now has a name of its own.

Nothing was tried on a set-top player.

## 2.6.9 — 2026-12-31

Fixes, those of 2.10.3: PGS subtitles shown late, the first line of a copied video missing when its
picture comes after its sound, a sound that starts late in a transport stream converted to stereo or
stopping the compilation, keys pressed after an Undo editing the menu or another subtitle track (not all
of them: see below), and the handles of a button hiding its number. The project file and the `.bdtemplate`
file do not change. Compile a disc again if its PGS subtitles showed late, or a line was missing at the
start of a copied video. If a 5.1 that starts late in a `.ts`, `.m2ts` or `.mts` video came out in stereo,
use **Analyze again** on its title (on Android, **Choose the video…** and pick the same file, then set its
tracks again), then compile the disc again.

### Fixed

* **A sound of a `.ts`, `.m2ts` or `.mts` video that starts late** (more than a second and a half into a
  video at the rate of a Blu-ray) has its channels and its rate read: a 5.1 was converted to stereo, and
  an AC-3 to copy stopped the compilation (`sample rate not set`). The analysis and the compilation read
  further into such a file (up to 100 MB or 100 seconds of it); a sound that starts later still is as
  before. A title analyzed by an earlier version keeps its stereo until **Analyze again** (on Android,
  until its video is chosen again), and an AC-3 that it copies asks for it.
* **PGS subtitles of a track that starts before the picture and the sound** of its `.ts`, `.m2ts` or `.mts`
  video, or a second or more before those of an `.mkv` video, showed late by as much. Their times are now
  counted on the clock of the clip, a screen already on at the first picture showing from it: compile such a
  disc again, after removing a time offset set on the track to make up for the delay.
* **Subtitles of a video copied without re-encoding whose picture comes after its sound**, or which was
  cut between two key pictures: a line already on screen at the first picture did not show. The subtitles
  of such a copy (PGS, text, DVD or DVB) now take that picture into account: a line already on screen
  there is shown from it, and the other lines keep their times (a screen of a PGS track that a negative
  time offset makes start before that picture is still left out, with a warning). Compile such a disc
  again.
* **An offset that takes screens of a copied PGS track out of the video warns of each of them, once**: a
  screen that the track shows again without drawing it anew was dropped without a word, and one that it
  sends again could be counted twice.
* **Keys pressed after an Undo had taken away the control in use in the panel of a title** (the offset box
  or a setting of a subtitle track removed or no longer burned, a list left with nothing to choose, the
  whole video) acted on the menu (**Delete** removed an element, **B** or **T** added one, the arrows moved
  it) or changed another subtitle track. The list of subtitle tracks, or the panel, now keeps them until a
  row is chosen or it is left. Other cases remain: when the Undo disables or hides another control that had
  the keys (**Force the copy** once the video is no longer copied, the sound list of an audio track no
  longer burned, **Remove** under the subtitle tracks, the buttons of the pop-up menu), another control of
  the panel gets them, and **Delete** still removes the selected element of the menu; and when the track of
  the offset box is removed and the track then selected is burned, the box keeps the keys for that track.
* **The handles of a selected button no longer cover the button's number**, as between the close buttons of
  a pop-up menu, except on a button 15 pixels or less high or wide on screen, where a handle can still stand
  right on it.

Nothing was tried on a set-top player.

## 2.6.8 — 2026-12-31

A fix, that of 2.10.1: a chapter could open a picture away from the one that the chapter editor shows, the
arrows of the preview could skip a picture, and the end of a video whose picture starts after its sound was
out of reach. The project file keeps its schema (the analysis of a video has one more field, `end_ms`,
which earlier versions ignore) and the `.bdtemplate` file does not change. Compile a disc again for its
chapters.

### Fixed

* **A chapter could open a picture after the one that the chapter editor shows** (or before it). The time of a
  chapter is kept in whole milliseconds and can fall just after its picture (most often for the chapters taken
  from the video or found by **Detect**, at 23.976 and 29.97 pictures a second); and a disc can run at another
  rate than its video (24 on 23.976, 30 on 29.97, 25 on 23.976, 23.976 on 25), take one picture in two, or
  weave built fields. Each chapter of an encoded video is now on the picture of the disc that shows what the
  editor shows; where a change of rate leaves that picture out, on the next one. A copied video keeps its
  chapters on its key pictures, as before.
* **◀ and ▶ in the preview** could show the same picture twice and then skip one, from an instant about a
  millisecond after a picture. On a video of a variable frame rate, **▶** also showed the same picture press
  after press: it now goes to the next picture each time.
* **The end of a video whose picture starts after its sound** (MP4, and Matroska files written by
  mkvmerge): the chapter editor and the preview could not reach its last moments, as long as the delay,
  and compiling refused a chapter there. Use **Analyze again** on the title for the editor to reach them;
  compiling already does.

Nothing was tried on a set-top player.

## 2.6.7 — 2026-12-30

A fix, that of 2.9.3: a video whose picture starts after its sound (a television capture, an MKV or an
MP4) could lose and double pictures all along the film, and some of its chapters landed a picture away.
The project file and the `.bdtemplate` file do not change. Compile such a disc again.

### Fixed

* **A picture that starts about half a picture of the disc after its sound no longer drops and doubles
  pictures.** An MKV gives its times in whole milliseconds, so each picture was rounded one way or the other:
  an MKV at 29.97 pictures a second, 17 ms late, lost 44 pictures out of 120 and showed 44 twice (at
  23.976 and 21 ms, 28 out of 96). Deinterlaced videos, native 1080i and fields built from a 50 or 59.94
  video were hit too. Nothing was lost at 8 ms, or in an MP4. The disc now shows the same pictures as
  without the delay, after the wait for the first one.
* **Fields built from a 50 or 59.94 pictures a second video** (1080i): chapters came a picture early for
  some delays, and the end of the film could lose its last picture (59.94 pictures a second, 9 ms).
* **A delay of half a picture** could be counted a picture short (580 ms at 25 pictures a second), and the
  chapters then came a picture early.
* **A picture less than half a picture late**: a chapter detected in the video, or taken from its file,
  could open a picture late.
* **The chapter editor** shows a chapter at its own instant (on a video whose picture starts late, it could
  show the next picture), and **◀** and **▶** step from it by whole pictures.

Nothing was tried on a set-top player.

## 2.6.6 — 2026-12-30

A fix, that of 2.9.2: a new project was proposed in the folder of BDStyler, where it could not be saved. The project
file and the `.bdtemplate` file do not change.

### Fixed

* **Saving a new project** proposes your Documents folder, or the folder of the project you used last, instead
  of the folder of BDStyler: installed for all users, under `C:\Program Files`, it refused the file
  (“Permission denied”). Exporting a template did the same, and is proposed there too.
* **Every other file dialog** opens in a folder of yours instead of the folder of BDStyler: where you last
  chose a file of the same kind, beside the project, or else in Documents, Pictures, Videos or Music.
* **A folder that is gone** (an unplugged drive, a renamed folder) no longer makes a dialog open in the
  folder of BDStyler: **Save as** on such a project proposes it elsewhere.
* A project given by a relative path on the command line no longer has its disc folder and ISO image refused
  (“must be a full path”).

## 2.6.5 — 2026-12-29

A fix, that of 2.9.1: a video whose sound starts before its picture lost its last moment, and its chapters came early. The
project file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose sound starts before its picture** (a television capture in a `.ts`, for example) keeps the
  end of its picture, and its chapters fall on the pictures that the chapter editor shows: they came that much
  early, and the last moment of the film was missing. If you typed chapters later to make up for it, move them
  back. A copy without re-encoding of such an MP4 or MKV video no longer puts its chapters late by that much.
  Compile such a disc again.

## 2.6.4 — 2026-12-28

Fixes: PGS subtitles of a `.ts`, `.m2ts` or `.mts` video could show a few seconds early, a movie with many sound
and subtitle tracks failed after all its encoding, and console windows opened while a disc was compiled on
Windows. They are those of 2.8.2. The project file and the `.bdtemplate` file do not change.

### Fixed

* **PGS subtitles taken from a `.ts`, `.m2ts` or `.mts` video no longer show a few seconds early** when the
  first one comes in the first seconds of the video (since 1.1.1): compile such a disc again.
* **A movie with many sound and subtitle tracks now compiles.** Such a movie (7 sounds and 10 subtitles
  could be enough) failed after all its encoding, with `IndexError: index out of range` or a track said to
  be missing from its clip: the table of its streams (the PMT) runs over one transport packet, and
  the library that writes the disc (`bdmvkit` 0.8.0) read the first one only. BDStyler now reads it whole, and
  marks the DTS-HD tracks in it whatever its length. The **Diagnose a disc** check of such a clip reads it
  whole too. Such a disc has not been tried on a player.
* **No more than 32 sound tracks per title**, the most that a Blu-ray title holds, as for the subtitles: the
  checked tracks after the thirty-second are left out of the disc, with a warning before the compilation
  starts; the report of the analysis, and the track list of the title (on a computer as on Android), say
  which ones.
* **Many AC-3 sounds leave the picture less of the stream**: past 5.76 Mbit/s of them together (nine of
  640 kbit/s; a copied track counts for 640 whatever its rate), the peak rate of the picture is what their
  rates leave of a disc's stream, its packet headers counted (36.8 Mbit/s with twelve sounds of 640 kbit/s),
  instead of 40 Mbit/s, which could go over with them. A video copied without re-encoding that announces
  more is now re-encoded, unless the copy is forced. A forced copy at 1080p 50 or
  59.94 that averages more than that stops the compilation.
* **No console window opens any more on Windows** while videos are analyzed and a disc is compiled:
  ffmpeg and ffprobe, those that the disc library starts too, run without a window of their own.
* **A compilation stopped with Ctrl+C in `bdstyler-cli` while a menu is encoded** is reported as
  cancelled, not as failed.

## 2.6.3 — 2026-12-28

Fixes: **Copy without re-encoding** wrote a video that its file says to turn sideways or upside down, and a menu
with music could end in silence, cut its music or repeat only a part of it. The project file and the
`.bdtemplate` file do not change.

### Fixed

* **A video that its file says to turn is no longer copied sideways or upside down.** A phone records a video
  held upright, or upside down, with pictures stored as the sensor sees them and a note in the file for players to
  turn them. **Copy without re-encoding** took those pictures as they are stored, onto a disc that has no such
  note, and said nothing: it now encodes such a video, which turns it, and says why. A forced copy stops the
  compilation with that reason before anything is written, as a forced copy at 1080p 50 or 59.94 did already.
  Videos that are encoded were always turned. Compile again a disc with such a video.
* **A menu with music could end in silence, or cut the music**, when the header of its sound file tells a wrong
  length (some AAC or MP3 files, music taken from a video): a music that lasts five minutes or more by that
  header, on a disc without **Normalize the volume**, was given to the disc as it is. It is now written to the
  working folder first, and the menu lasts what the music plays. How many times a music is repeated still comes
  from that header, so a header that overstates the length can make a menu shorter than five minutes. Compile
  again a disc with such a music.
* **A menu music made of several sounds put end to end** (a chained Ogg or Opus file, FLAC files glued
  together) is now repeated whole: only a part of it was repeated, which could make a menu much shorter than
  five minutes. (Of a chained Ogg or Opus file whose parts differ in number of channels or sample rate, only
  the first part is used, as ffmpeg reads no further; a chained Opus file that ffmpeg gives no length for,
  such as a long one, is still refused.) Compile again a disc with such a music.

## 2.6.2 — 2026-12-28

Two fixes: **Copy without re-encoding** with **Force the copy (at your own risk)**, for videos coded as field
pictures, and a text that lost its no-break spaces when edited. The project file and the `.bdtemplate` file do
not change.

### Changed

* **A forced copy of field pictures whose times do not step by whole frames now stops the compilation**, and
  says around where: some Matroska files that ffmpeg made from such a recording (the discs that BDStyler wrote
  from them had broken picture times), or a damaged recording that lost the first field of a frame. Untick
  **Force the copy**, and the video is re-encoded.

### Fixed

* **A forced copy of a video coded as field pictures (PAFF) could play at twice its speed**, its sound at the
  right one: most such sources give ffmpeg one packet for each field, and BDStyler now puts the two fields of
  each frame back in one packet, as a disc has them, on a Blu-ray disc and on an AVCHD disc. Not tried on a
  player. It is not what [issue 41](https://github.com/pprriieeuurr/BDStyler/issues/41) reports on an Xbox
  One, as was first supposed: that copy was not forced.
* **A Matroska file that holds both fields of each frame in one block could not be force-copied**: it was
  refused at its first picture. It is now copied.
* **The warning of such a copy, and the reasons of a refusal, measured it field by field**: twice as many B
  pictures in a row as it has, and half a frame too much between two key pictures (20 ms at 25 frames a
  second, 17 ms at 29.97).
* **A no-break space in a text element** (as French typography writes it before a colon) became an ordinary
  space once the text was edited.

## 2.6.1 — 2026-12-27

Fixes of 2.6.0, and of earlier versions, about what is typed in a field and not entered yet (no Enter, the
field not left): it could be lost without a word, written to another chapter, track or title, or left out of
the saved file. The project file and the `.bdtemplate` file do not change.

### Fixed

* **In the panel of a title** (a chapter's name or time, the language of a track, the offset of a subtitle
  track), what was being typed was dropped when the panel was filled again: an undo or a redo, the elements
  of a menu reordered or grouped, a menu added, the default button deleted. It now stays with its chapter or
  its track, even when the rows move, and it is dropped only if that is gone, if the track is no longer
  burned, or if the value itself has changed meanwhile.
* **It could be written to another chapter, track or title**: after an undo that removed a row above or
  gave a title its previous video back, what was typed on in a cell went to whatever had taken that row,
  and a redo that brought back the pop-up menu of another title moved the panel there while the cell kept
  the keys.
* **Keys typed on after an Undo had removed the track being typed in** acted on the menu: **Delete** removed
  an element, **B** or **T** added one. The list now keeps them until a cell is chosen.
* **Clicking another chapter or track while typing in a cell** jumped back to the row typed in: **Delete**
  then removed that chapter instead of the one clicked, and an offset went to the wrong subtitle track.
* **Tab from one chapter cell to the next** closed the cell that it had just opened.
* **The selection of the chapter and track lists goes with its chapter or track**: an undo, a redo or a
  new time that moved the rows left it on the same row, and **Delete** then acted on another chapter. A
  chapter that an undo takes away no longer leaves another one selected.
* **Saving, compiling, closing and opening another project now enter first what is still in a field**:
  Ctrl+S and the Save button wrote the project without it, and the window could close without asking.
* **A font family typed without Enter** was lost when the form of its element was taken down (a menu added,
  an element duplicated or added, the simulation), or replaced by an undo of another step.
* **A layer name typed without Enter** was lost when another menu came to the editor while the line stayed
  open: a menu added or duplicated, the pop-up menu of a title made or opened, a Redo that brings a menu
  back.
* **A field of a file could go on showing what an Undo had replaced**, when its text had been typed again,
  and choosing that file with **…** or removing it with **×** then did nothing.
* **An Undo could not be redone** when a layer name was being typed and the Undo made the list of layers
  again (an element added or brought to front, then undone): the name was written after it. It is now
  dropped instead.

## 2.6.0 — 2026-12-27

**A disc can be made on a DVD, as an AVCHD disc** (experimental): the high definition and the menus of a
Blu-ray on a DVD, for the Blu-ray players that read AVCHD (a DVD player cannot). **The built-in burner also
burns DVD** (experimental). **Nothing of it has been tried on a player or on a real DVD**: the AVCHD discs
were read back with libbluray, and the burn was tried on a simulated drive only. Try a rewritable DVD first
(DVD+RW or DVD-RW).

### Added

* **Two disc types: DVD-5 AVCHD** (4.7 GB, one layer) **and DVD-9 AVCHD** (8.5 GB, two layers), in the lists
  where the BD-25 and BD-50 are, on the computer and on Android. The disc is made as a Blu-ray is, with the
  limits of AVCHD: a video of 16 Mbit/s at most (18 Mbit/s for the whole stream) and sounds in AC-3 or in LPCM
  at 48 kHz. A DTS track that you asked to keep is converted to AC-3, an LPCM track of 96 or 192 kHz is
  written at 48 kHz, and a video above 16 Mbit/s is not copied as it is, unless you force it (the copy of
  1080p at 50 or 59.94 that 2.5.0 added is for a Blu-ray disc only). **Fitted to the
  disc** fits the DVD, and the size gauge shows its room. The checks say that the disc is experimental.
* **Burning DVD**: DVD+R, DVD+R DL, DVD+RW, DVD-R and DVD-RW, from the **Burn the disc** dialog and from
  `bdstyler-cli burn`, with any drive that writes DVD, DVD burners included. A blank disc is burned as it is;
  one that holds data is erased or written over only once you agree. By itself the speed is at most 4× (2× on macOS). The
  disc is read back and compared with the image, as a Blu-ray is. DVD-R DL, DVD-RAM and CD are not burned (on
  macOS, where `hdiutil` burns, BDStyler cannot see the disc and so cannot refuse them).
* **BDStyler says so when the image and the disc do not go together**: a Blu-ray image on a DVD, which most
  players will not read, and an AVCHD image, made for a DVD, on a Blu-ray disc. The dialog asks before burning
  it, `bdstyler-cli burn` warns and goes on; on macOS, where the disc cannot be seen, neither says anything.
  With several drives, the command takes the one whose disc goes with the image, and the next discs of a
  series of copies are of the family of the first one or of the image. To burn a DVD, compile the project for
  a DVD-5 or a DVD-9.

### Fixed

* **A series of copies no longer asks about a refused disc every two seconds** when that disc was of another
  make than the one just burned (a rewritable disc holding data, for instance): it waits for the disc to leave
  the drive, then looks at the next one.

### Compatibility

The project file and the `.bdtemplate` file are at **schema 12**, whatever the project uses. A project or a
template of 2.5.0 or of an earlier version opens as before; one saved with this version opens in no earlier
one. Keep a copy of the projects that you still want to open there.

## 2.5.13 — 2027-01-01

Two fixes for the panel of a title, from which **Delete** could erase the selected element of the menu,
and a faster edit of a title whose chapter menu has many thumbnails: all three come from 2.11.0. The
project file and the `.bdtemplate` file do not change.

### Fixed

* **The first of the cases that the notes of 2.5.9 leave open is mended.** When an **Undo** or a **Redo**
  disables or hides the control of the panel of a title that had the keys (**Force the copy**, the sound
  list of an audio track, **Remove** under the subtitle tracks, the buttons of the pop-up menu, the
  chapter and picture controls, among others), the panel now keeps them: **Delete**, **B**, **T** and the
  arrows do not reach the menu until another control is chosen. The function keys and the shortcuts with
  **Ctrl** or **Alt** still work, and **Tab** goes on from the top of the panel. The same holds when a
  button takes itself away (**Remove**, an arrow that brings a track to the end of its list), and when an
  **Undo** turns the panel to the properties of the selection. The other case that those notes name, about
  the offset box, remains.
* **Delete pressed in the Title tab removed an element of the menu.** With a button selected on the menu
  and the keyboard on a button, a list or a box of the **Title** tab (after a click on the arrow that
  moves an audio track, for example), **Delete** removed that button from the menu, and **T** or **B**
  added a text or a button to it. From there, these keys no longer change the menu. The shortcuts with
  Ctrl or Alt and the function keys work as before, and so does typing in a field.
* **Editing a title whose chapter menu has hundreds of thumbnails is faster** (a film with hundreds of
  chapters).

Nothing was tried on a set-top player.

## 2.5.12 — 2026-12-31

Two fixes, those of 2.10.6, for the subtitles of a video whose sound starts before its picture. The
project file and the `.bdtemplate` file do not change. Compile such a disc again if a line was missing at
the end of its film. For a line missing at the start of a copied one, reduce the track's negative time
offset: the compilation now says what it takes there.

### Fixed

* **The last subtitle lines of a video whose sound starts before its picture could be missing.** The disc
  holds the first picture until it comes, so its film lasts that much longer than the picture, but the
  subtitles that BDStyler draws (from a text, or from the pictures of a DVD or a TV recording) were cut at
  the length of the picture: a line of the last moments, as long as the sound's lead, was missing or cut
  short, and one that a time offset moved there was reported as pushed out of the video. A television
  capture in a `.ts` could show it, and so could an `.mp4` or a `.vob`; an `.mkv` written by ffmpeg did not.
* **A negative time offset could take a line of a text, DVD or DVB track before the first picture of a
  video copied without re-encoding without a word**, when that picture comes after the sound. The
  compilation now warns of it, as it does for a PGS track copied from the video.

Nothing was tried on a set-top player.

## 2.5.11 — 2026-12-31

A fix, that of 2.10.5. Chapter menus could cut the names that BDStyler writes inside their buttons (“Depuis
le…”, “Chapitre…”), mostly in five columns. The project file and the `.bdtemplate` file do not change. A
menu already made keeps its cut names, even after **Update the chapter menu**: to mend only the button that
plays from the start, type a shorter text on it, such as “Début”, which an update keeps (unless it writes
the same word on a chapter button); to have all the names that BDStyler writes whole, delete all its pages,
generate it again, point your own buttons, and the end of any video, that led to it at its new first page,
and compile again.

### Fixed

* **The names that BDStyler writes are no longer cut inside the buttons of chapter menus.** In five columns,
  and in four in some languages, the button that plays from the start could read “Depuis le…” (“From the…”
  in English). It now says “Début” (Start, Anfang, Comienzo, Inizio) where its name would be cut, unless a
  chapter is called that: the letters of the chapter buttons are then made smaller instead. With wide fonts
  (Verdana on 720p discs; wider ones, such as Stencil, on 1080p discs too), “Chapitre 10” could read
  “Chapitre…”, mostly in five columns: the letters of all the chapter buttons are now smaller there, until
  such names are whole (the widest fonts can still cut them). Under a picture, these names are measured in
  the letters that draw them. Menus where no such name was cut come out as before, and a name of your own,
  typed or read from the video, is still cut when it is too long, unless it is a plain numbered one, such as
  “Chapter 9”, which is treated like BDStyler's. An arrow added later to pages that had none, as pages that
  are the disc's menu can get, now has the usual letter size of an arrow rather than that of the chapter
  buttons. **Update the chapter menu** keeps the size of the letters, so a number that it adds can still be
  cut.

Nothing was tried on a set-top player.

## 2.5.10 — 2026-12-31

A fix, that of 2.10.4: a video whose file carries a very long title could not be put on a disc. The project
file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose file has a title of more than 255 bytes could not be compiled** (255 plain letters, or about
  85 characters of Japanese or Chinese). ffmpeg wrote that title into each clip as its name and refused one
  this long (“Too long service or provider name”): the copy of the video failed, then its encoding, and no
  disc was made. Each clip now has a name of its own.

Nothing was tried on a set-top player.

## 2.5.9 — 2026-12-31

Fixes, those of 2.10.3: PGS subtitles shown late, the first line of a copied video missing when its
picture comes after its sound, a sound that starts late in a transport stream converted to stereo or
stopping the compilation, keys pressed after an Undo editing the menu or another subtitle track (not all
of them: see below), and the handles of a button hiding its number. The project file and the `.bdtemplate`
file do not change. Compile a disc again if its PGS subtitles showed late, or a line was missing at the
start of a copied video. If a 5.1 that starts late in a `.ts`, `.m2ts` or `.mts` video came out in stereo,
use **Analyze again** on its title (on Android, **Choose the video…** and pick the same file, then set its
tracks again), then compile the disc again.

### Fixed

* **A sound of a `.ts`, `.m2ts` or `.mts` video that starts late** (more than a second and a half into a
  video at the rate of a Blu-ray) has its channels and its rate read: a 5.1 was converted to stereo, and
  an AC-3 to copy stopped the compilation (`sample rate not set`). The analysis and the compilation read
  further into such a file (up to 100 MB or 100 seconds of it); a sound that starts later still is as
  before. A title analyzed by an earlier version keeps its stereo until **Analyze again** (on Android,
  until its video is chosen again), and an AC-3 that it copies asks for it.
* **PGS subtitles of a track that starts before the picture and the sound** of its `.ts`, `.m2ts` or `.mts`
  video, or a second or more before those of an `.mkv` video, showed late by as much. Their times are now
  counted on the clock of the clip, a screen already on at the first picture showing from it: compile such a
  disc again, after removing a time offset set on the track to make up for the delay.
* **Subtitles of a video copied without re-encoding whose picture comes after its sound**, or which was
  cut between two key pictures: a line already on screen at the first picture did not show. The subtitles
  of such a copy (PGS, text, DVD or DVB) now take that picture into account: a line already on screen
  there is shown from it, and the other lines keep their times (a screen of a PGS track that a negative
  time offset makes start before that picture is still left out, with a warning). Compile such a disc
  again.
* **An offset that takes screens of a copied PGS track out of the video warns of each of them, once**: a
  screen that the track shows again without drawing it anew was dropped without a word, and one that it
  sends again could be counted twice.
* **Keys pressed after an Undo had taken away the control in use in the panel of a title** (the offset box
  or a setting of a subtitle track removed or no longer burned, a list left with nothing to choose, the
  whole video) acted on the menu (**Delete** removed an element, **B** or **T** added one, the arrows moved
  it) or changed another subtitle track. The list of subtitle tracks, or the panel, now keeps them until a
  row is chosen or it is left. Other cases remain: when the Undo disables or hides another control that had
  the keys (**Force the copy** once the video is no longer copied, the sound list of an audio track no
  longer burned, **Remove** under the subtitle tracks, the buttons of the pop-up menu), another control of
  the panel gets them, and **Delete** still removes the selected element of the menu; and when the track of
  the offset box is removed and the track then selected is burned, the box keeps the keys for that track.
* **The handles of a selected button no longer cover the button's number**, as between the close buttons of
  a pop-up menu, except on a button 15 pixels or less high or wide on screen, where a handle can still stand
  right on it.

Nothing was tried on a set-top player.

## 2.5.8 — 2026-12-31

A fix, that of 2.10.1: a chapter could open a picture away from the one that the chapter editor shows, the
arrows of the preview could skip a picture, and the end of a video whose picture starts after its sound was
out of reach. The project file keeps its schema (the analysis of a video has one more field, `end_ms`,
which earlier versions ignore) and the `.bdtemplate` file does not change. Compile a disc again for its
chapters.

### Fixed

* **A chapter could open a picture after the one that the chapter editor shows** (or before it). The time of a
  chapter is kept in whole milliseconds and can fall just after its picture (most often for the chapters taken
  from the video or found by **Detect**, at 23.976 and 29.97 pictures a second); and a disc can run at another
  rate than its video (24 on 23.976, 30 on 29.97, 25 on 23.976, 23.976 on 25), take one picture in two, or
  weave built fields. Each chapter of an encoded video is now on the picture of the disc that shows what the
  editor shows; where a change of rate leaves that picture out, on the next one. A copied video keeps its
  chapters on its key pictures, as before.
* **◀ and ▶ in the preview** could show the same picture twice and then skip one, from an instant about a
  millisecond after a picture. On a video of a variable frame rate, **▶** also showed the same picture press
  after press: it now goes to the next picture each time.
* **The end of a video whose picture starts after its sound** (MP4, and Matroska files written by
  mkvmerge): the chapter editor and the preview could not reach its last moments, as long as the delay,
  and compiling refused a chapter there. Use **Analyze again** on the title for the editor to reach them;
  compiling already does.

Nothing was tried on a set-top player.

## 2.5.7 — 2026-12-30

A fix, that of 2.9.3: a video whose picture starts after its sound (a television capture, an MKV or an
MP4) could lose and double pictures all along the film, and some of its chapters landed a picture away.
The project file and the `.bdtemplate` file do not change. Compile such a disc again.

### Fixed

* **A picture that starts about half a picture of the disc after its sound no longer drops and doubles
  pictures.** An MKV gives its times in whole milliseconds, so each picture was rounded one way or the other:
  an MKV at 29.97 pictures a second, 17 ms late, lost 44 pictures out of 120 and showed 44 twice (at
  23.976 and 21 ms, 28 out of 96). Deinterlaced videos, native 1080i and fields built from a 50 or 59.94
  video were hit too. Nothing was lost at 8 ms, or in an MP4. The disc now shows the same pictures as
  without the delay, after the wait for the first one.
* **Fields built from a 50 or 59.94 pictures a second video** (1080i): chapters came a picture early for
  some delays, and the end of the film could lose its last picture (59.94 pictures a second, 9 ms).
* **A delay of half a picture** could be counted a picture short (580 ms at 25 pictures a second), and the
  chapters then came a picture early.
* **A picture less than half a picture late**: a chapter detected in the video, or taken from its file,
  could open a picture late.
* **The chapter editor** shows a chapter at its own instant (on a video whose picture starts late, it could
  show the next picture), and **◀** and **▶** step from it by whole pictures.

Nothing was tried on a set-top player.

## 2.5.6 — 2026-12-30

A fix, that of 2.9.2: a new project was proposed in the folder of BDStyler, where it could not be saved. The project
file and the `.bdtemplate` file do not change.

### Fixed

* **Saving a new project** proposes your Documents folder, or the folder of the project you used last, instead
  of the folder of BDStyler: installed for all users, under `C:\Program Files`, it refused the file
  (“Permission denied”). Exporting a template did the same, and is proposed there too.
* **Every other file dialog** opens in a folder of yours instead of the folder of BDStyler: where you last
  chose a file of the same kind, beside the project, or else in Documents, Pictures, Videos or Music.
* **A folder that is gone** (an unplugged drive, a renamed folder) no longer makes a dialog open in the
  folder of BDStyler: **Save as** on such a project proposes it elsewhere.
* A project given by a relative path on the command line no longer has its disc folder and ISO image refused
  (“must be a full path”).

## 2.5.5 — 2026-12-29

A fix, that of 2.9.1: a video whose sound starts before its picture lost its last moment, and its chapters came early. The
project file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose sound starts before its picture** (a television capture in a `.ts`, for example) keeps the
  end of its picture, and its chapters fall on the pictures that the chapter editor shows: they came that much
  early, and the last moment of the film was missing. If you typed chapters later to make up for it, move them
  back. A copy without re-encoding of such an MP4 or MKV video no longer puts its chapters late by that much.
  Compile such a disc again.

## 2.5.4 — 2026-12-28

Fixes: PGS subtitles of a `.ts`, `.m2ts` or `.mts` video could show a few seconds early, a movie with many sound
and subtitle tracks failed after all its encoding, and console windows opened while a disc was compiled on
Windows. They are those of 2.8.2. The project file and the `.bdtemplate` file do not change.

### Fixed

* **PGS subtitles taken from a `.ts`, `.m2ts` or `.mts` video no longer show a few seconds early** when the
  first one comes in the first seconds of the video (since 1.1.1): compile such a disc again.
* **A movie with many sound and subtitle tracks now compiles.** Such a movie (7 sounds and 10 subtitles
  could be enough) failed after all its encoding, with `IndexError: index out of range` or a track said to
  be missing from its clip: the table of its streams (the PMT) runs over one transport packet, and
  the library that writes the disc (`bdmvkit` 0.8.0) read the first one only. BDStyler now reads it whole, and
  marks the DTS-HD tracks in it whatever its length. The **Diagnose a disc** check of such a clip reads it
  whole too. Such a disc has not been tried on a player.
* **No more than 32 sound tracks per title**, the most that a Blu-ray title holds, as for the subtitles: the
  checked tracks after the thirty-second are left out of the disc, with a warning before the compilation
  starts; the report of the analysis, and the track list of the title (on a computer as on Android), say
  which ones.
* **Many AC-3 sounds leave the picture less of the stream**: past 5.76 Mbit/s of them together (nine of
  640 kbit/s; a copied track counts for 640 whatever its rate), the peak rate of the picture is what their
  rates leave of a disc's stream, its packet headers counted (36.8 Mbit/s with twelve sounds of 640 kbit/s),
  instead of 40 Mbit/s, which could go over with them. A video copied without re-encoding that announces
  more is now re-encoded, unless the copy is forced. A forced copy at 1080p 50 or
  59.94 that averages more than that stops the compilation.
* **No console window opens any more on Windows** while videos are analyzed and a disc is compiled:
  ffmpeg and ffprobe, those that the disc library starts too, run without a window of their own.
* **A compilation stopped with Ctrl+C in `bdstyler-cli` while a menu is encoded** is reported as
  cancelled, not as failed.

## 2.5.3 — 2026-12-28

Fixes: **Copy without re-encoding** wrote a video that its file says to turn sideways or upside down, and a menu
with music could end in silence, cut its music or repeat only a part of it. The project file and the
`.bdtemplate` file do not change.

### Fixed

* **A video that its file says to turn is no longer copied sideways or upside down.** A phone records a video
  held upright, or upside down, with pictures stored as the sensor sees them and a note in the file for players to
  turn them. **Copy without re-encoding** took those pictures as they are stored, onto a disc that has no such
  note, and said nothing: it now encodes such a video, which turns it, and says why. A forced copy stops the
  compilation with that reason before anything is written, as a forced copy at 1080p 50 or 59.94 did already.
  Videos that are encoded were always turned. Compile again a disc with such a video.
* **A menu with music could end in silence, or cut the music**, when the header of its sound file tells a wrong
  length (some AAC or MP3 files, music taken from a video): a music that lasts five minutes or more by that
  header, on a disc without **Normalize the volume**, was given to the disc as it is. It is now written to the
  working folder first, and the menu lasts what the music plays. How many times a music is repeated still comes
  from that header, so a header that overstates the length can make a menu shorter than five minutes. Compile
  again a disc with such a music.
* **A menu music made of several sounds put end to end** (a chained Ogg or Opus file, FLAC files glued
  together) is now repeated whole: only a part of it was repeated, which could make a menu much shorter than
  five minutes. (Of a chained Ogg or Opus file whose parts differ in number of channels or sample rate, only
  the first part is used, as ffmpeg reads no further; a chained Opus file that ffmpeg gives no length for,
  such as a long one, is still refused.) Compile again a disc with such a music.

## 2.5.2 — 2026-12-28

Two fixes: **Copy without re-encoding** with **Force the copy (at your own risk)**, for videos coded as field
pictures, and a text that lost its no-break spaces when edited. The project file and the `.bdtemplate` file do
not change.

### Changed

* **A forced copy of field pictures whose times do not step by whole frames now stops the compilation**, and
  says around where: some Matroska files that ffmpeg made from such a recording (the discs that BDStyler wrote
  from them had broken picture times), or a damaged recording that lost the first field of a frame. Untick
  **Force the copy**, and the video is re-encoded.

### Fixed

* **A forced copy of a video coded as field pictures (PAFF) could play at twice its speed**, its sound at the
  right one: most such sources give ffmpeg one packet for each field, and BDStyler now puts the two fields of
  each frame back in one packet, as a disc has them. Not tried on a player. It is not what [issue
  41](https://github.com/pprriieeuurr/BDStyler/issues/41) reports on an Xbox One, as was first supposed:
  that copy was not forced.
* **A Matroska file that holds both fields of each frame in one block could not be force-copied**: it was
  refused at its first picture. It is now copied.
* **The warning of such a copy, and the reasons of a refusal, measured it field by field**: twice as many B
  pictures in a row as it has, and half a frame too much between two key pictures (20 ms at 25 frames a
  second, 17 ms at 29.97).
* **A no-break space in a text element** (as French typography writes it before a colon) became an ordinary
  space once the text was edited.

## 2.5.1 — 2026-12-27

Fixes of 2.6.1 and 2.6.0 that apply to this line. The project file and the `.bdtemplate` file do not change.

### Fixed

* **In the panel of a title** (a chapter's name or time, the language of a track, the offset of a subtitle
  track), what was being typed was dropped when the panel was filled again: an undo or a redo, the elements
  of a menu reordered or grouped, a menu added, the default button deleted. It now stays with its chapter or
  its track, even when the rows move, and it is dropped only if that is gone, if the track is no longer
  burned, or if the value itself has changed meanwhile.
* **It could be written to another chapter, track or title**: after an undo that removed a row above or
  gave a title its previous video back, what was typed on in a cell went to whatever had taken that row,
  and a redo that brought back the pop-up menu of another title moved the panel there while the cell kept
  the keys.
* **Keys typed on after an Undo had removed the track being typed in** acted on the menu: **Delete** removed
  an element, **B** or **T** added one. The list now keeps them until a cell is chosen.
* **Clicking another chapter or track while typing in a cell** jumped back to the row typed in: **Delete**
  then removed that chapter instead of the one clicked, and an offset went to the wrong subtitle track.
* **Tab from one chapter cell to the next** closed the cell that it had just opened.
* **The selection of the chapter and track lists goes with its chapter or track**: an undo, a redo or a
  new time that moved the rows left it on the same row, and **Delete** then acted on another chapter. A
  chapter that an undo takes away no longer leaves another one selected.
* **Saving, compiling, closing and opening another project now enter first what is still in a field**:
  Ctrl+S and the Save button wrote the project without it, and the window could close without asking.
* **A font family typed without Enter** was lost when the form of its element was taken down (a menu added,
  an element duplicated or added, the simulation), or replaced by an undo of another step.
* **A layer name typed without Enter** was lost when another menu came to the editor while the line stayed
  open: a menu added or duplicated, the pop-up menu of a title made or opened, a Redo that brings a menu
  back.
* **A field of a file could go on showing what an Undo had replaced**, when its text had been typed again,
  and choosing that file with **…** or removing it with **×** then did nothing.
* **An Undo could not be redone** when a layer name was being typed and the Undo made the list of layers
  again (an element added or brought to front, then undone): the name was written after it. It is now
  dropped instead.
* **A layer name being typed** was replaced by the name of its row when the Undo or the Redo button of the
  title bar changed that row (an element shown again, its former name given back): it is now kept.
* **A series of copies no longer asks about a refused disc every two seconds** when that disc was of another
  make than the one just burned (a rewritable disc holding data, for instance): it waits for the disc to leave
  the drive, then looks at the next one.

## 2.5.0 — 2026-12-27

After a viewer's report on 2.4.0: the menus of a disc did not work well in Kodi, and two things were missing.
The project file and the `.bdtemplate` file do not change. A project with chapter pages of several titles
opens in 2.4, but the **Update the chapter menu** of 2.4 does not know the links between the titles: after
more chapters, it can put a second **Next** on a page. Update such a project in 2.5.0.

### Added

* **A 1080p video at 50 or 59.94 pictures a second can be copied onto a 1080 disc without re-encoding it**
  (experimental, **outside the Blu-ray standard**, tried on no player): set the title to **Copy without
  re-encoding** and tick **Force the copy (at your own risk)**. Many cameras record such `.MTS` files,
  1920 × 1080 H.264 High at level 4.2, and Blu-ray has no 1080p at these rates. The video must be Main or High
  profile, level 4.2 at most, 4:2:0 in 8 bits, progressive, and at a constant 50 or 59.94 pictures a second
  (exactly 60 is not possible); those are still checked, from the analysis and on the copied clip, and so is
  the room of the video: on average no more than 40 Mbit/s (less beside a heavy sound that is kept), where some
  cameras record 50 and more. A video that its file says to turn (a phone held upright) is refused too, and the
  **Compile disc** dialog does not count such a title when it suggests a frame rate for the disc. The files of
  that title declare it (format 1080p, rate code 6 or 7); `index.bdmv`, the menus and the other titles keep the
  format and the rate of the disc. The plan warns of each such title, and a player may refuse the title, or the
  disc. A project that does not force the copy of such a video converts it as before, and no project file
  changes.
* **Chapter pages can be the disc's menu, without a main menu** (on a computer). In **Generate the chapter
  menu…**, **Back button leads to** also offers **None: the pages are the disc's menu**: the pages have no
  **Back**, the first one becomes the main menu, and an empty main menu (that of a new project) is removed. Pages
  made this way for several titles make one series, in the order of the titles: **Next** and **Previous** cross
  from a title to the next and back. **Update the chapter menu** keeps these links (the phone's too), and removing
  a title or an empty slot takes its pages away and joins those around it. No new project schema. Not tried on a
  player.

### Changed

* **The arrows computed from the positions of the buttons stay on the row.** **Left** and **Right** now go to a
  button at the same height when there is one, however far: in chapter menus, they could go up from
  **Previous** to a chapter button, or down from a chapter button to **Back**, while a button was beside it. In a
  menu where this would leave a button that the arrows cannot reach, the arrows are computed as before. A
  project keeps its arrows until **Compute the menu navigation** or an update of its chapter menu computes them
  again.

### Fixed

* **Menus in Kodi.** Some menus of a disc that BDStyler wrote did not work in Kodi 21.3: a disc whose first menu
  had no music stayed behind the busy dialog. FFmpeg, which Kodi uses to read the clips, took the menu of a clip
  for an MP3 sound track and waited for it. The clips of the menus now declare it as data, which changes nothing
  else of the disc.
* **Buttons of a menu with music in Kodi.** They acted only after a minute or more. The AC-3 sound that BDStyler
  encodes started 5 ms before its pictures, as the encoder writes it, and libbluray, which Kodi reads discs
  with, drops the packet of sound that starts before them (the first 0.1 s): FFmpeg then read far ahead to make
  sense of what remained of it. Such a sound is now delayed by those few milliseconds.
* **Large pictures of menu buttons.** A button that showed a large picture, a photo for instance, could be
  missing in Kodi: its graphics were written in packets too long to announce their length, which libbluray
  drops, and which a set-top player may refuse too. They are now cut to fit.

  These corrections were checked with a copy of Kodi 21.3 on Windows; not tried on a set-top player, nor with
  Kodi on Android. The screen that the report described, a chapter page with the buttons of the main menu left
  on it, was not reproduced. **Compile the disc again** to have them: the project does not change.

* **The room of a forced copy.** A forced copy above 40 Mbit/s now counts at its own rate in the room that the
  disc takes. It counted at 40 at most, so a disc could be said to fit that did not.

## 2.4.15 — 2027-01-01

Two fixes for the panel of a title, from which **Delete** could erase the selected element of the menu,
and a faster edit of a title whose chapter menu has many thumbnails: all three come from 2.11.0. The
project file and the `.bdtemplate` file do not change.

### Fixed

* **The first of the cases that the notes of 2.4.11 leave open is mended.** When an **Undo** or a **Redo**
  disables or hides the control of the panel of a title that had the keys (**Force the copy**, the sound
  list of an audio track, **Remove** under the subtitle tracks, the buttons of the pop-up menu, the
  chapter and picture controls, among others), the panel now keeps them: **Delete**, **B**, **T** and the
  arrows do not reach the menu until another control is chosen. The function keys and the shortcuts with
  **Ctrl** or **Alt** still work, and **Tab** goes on from the top of the panel. The same holds when a
  button takes itself away (**Remove**, an arrow that brings a track to the end of its list), and when an
  **Undo** turns the panel to the properties of the selection. The other case that those notes name, about
  the offset box, remains.
* **Delete pressed in the Title tab removed an element of the menu.** With a button selected on the menu
  and the keyboard on a button, a list or a box of the **Title** tab (after a click on the arrow that
  moves an audio track, for example), **Delete** removed that button from the menu, and **T** or **B**
  added a text or a button to it. From there, these keys no longer change the menu. The shortcuts with
  Ctrl or Alt and the function keys work as before, and so does typing in a field.
* **Editing a title whose chapter menu has hundreds of thumbnails is faster** (a film with hundreds of
  chapters).

Nothing was tried on a set-top player.

## 2.4.14 — 2026-12-31

Two fixes, those of 2.10.6, for the subtitles of a video whose sound starts before its picture. The
project file and the `.bdtemplate` file do not change. Compile such a disc again if a line was missing at
the end of its film. For a line missing at the start of a copied one, reduce the track's negative time
offset: the compilation now says what it takes there.

### Fixed

* **The last subtitle lines of a video whose sound starts before its picture could be missing.** The disc
  holds the first picture until it comes, so its film lasts that much longer than the picture, but the
  subtitles that BDStyler draws (from a text, or from the pictures of a DVD or a TV recording) were cut at
  the length of the picture: a line of the last moments, as long as the sound's lead, was missing or cut
  short, and one that a time offset moved there was reported as pushed out of the video. A television
  capture in a `.ts` could show it, and so could an `.mp4` or a `.vob`; an `.mkv` written by ffmpeg did not.
* **A negative time offset could take a line of a text, DVD or DVB track before the first picture of a
  video copied without re-encoding without a word**, when that picture comes after the sound. The
  compilation now warns of it, as it does for a PGS track copied from the video.

Nothing was tried on a set-top player.

## 2.4.13 — 2026-12-31

A fix, that of 2.10.5. Chapter menus could cut the names that BDStyler writes inside their buttons (“Depuis
le…”, “Chapitre…”), mostly in five columns. The project file and the `.bdtemplate` file do not change. A
menu already made keeps its cut names, even after **Update the chapter menu**: to mend only the button that
plays from the start, type a shorter text on it, such as “Début”, which an update keeps (unless it writes
the same word on a chapter button); to have all the names that BDStyler writes whole, delete all its pages,
generate it again, point your own buttons, and the end of any video, that led to it at its new first page,
and compile again.

### Fixed

* **The names that BDStyler writes are no longer cut inside the buttons of chapter menus.** In five columns,
  and in four in some languages, the button that plays from the start could read “Depuis le…” (“From the…”
  in English). It now says “Début” (Start, Anfang, Comienzo, Inizio) where its name would be cut, unless a
  chapter is called that: the letters of the chapter buttons are then made smaller instead. With wide fonts
  (Verdana on 720p discs; wider ones, such as Stencil, on 1080p discs too), “Chapitre 10” could read
  “Chapitre…”, mostly in five columns: the letters of all the chapter buttons are now smaller there, until
  such names are whole (the widest fonts can still cut them). Under a picture, these names are measured in
  the letters that draw them. Menus where no such name was cut come out as before, and a name of your own,
  typed or read from the video, is still cut when it is too long, unless it is a plain numbered one, such as
  “Chapter 9”, which is treated like BDStyler's. An arrow added later to pages whose **Back** buttons were
  all deleted now has the usual letter size of an arrow rather than that of the chapter buttons. **Update
  the chapter menu** keeps the size of the letters, so a number that it adds can still be cut.

Nothing was tried on a set-top player.

## 2.4.12 — 2026-12-31

A fix, that of 2.10.4: a video whose file carries a very long title could not be put on a disc. The project
file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose file has a title of more than 255 bytes could not be compiled** (255 plain letters, or about
  85 characters of Japanese or Chinese). ffmpeg wrote that title into each clip as its name and refused one
  this long (“Too long service or provider name”): the copy of the video failed, then its encoding, and no
  disc was made. Each clip now has a name of its own.

Nothing was tried on a set-top player.

## 2.4.11 — 2026-12-31

Fixes, those of 2.10.3: PGS subtitles shown late, the first line of a copied video missing when its
picture comes after its sound, a sound that starts late in a transport stream converted to stereo or
stopping the compilation, keys pressed after an Undo editing the menu or another subtitle track (not all
of them: see below), and the handles of a button hiding its number. The project file and the `.bdtemplate`
file do not change. Compile a disc again if its PGS subtitles showed late, or a line was missing at the
start of a copied video. If a 5.1 that starts late in a `.ts`, `.m2ts` or `.mts` video came out in stereo,
use **Analyze again** on its title (on Android, **Choose the video…** and pick the same file, then set its
tracks again), then compile the disc again.

### Fixed

* **A sound of a `.ts`, `.m2ts` or `.mts` video that starts late** (more than a second and a half into a
  video at the rate of a Blu-ray) has its channels and its rate read: a 5.1 was converted to stereo, and
  an AC-3 to copy stopped the compilation (`sample rate not set`). The analysis and the compilation read
  further into such a file (up to 100 MB or 100 seconds of it); a sound that starts later still is as
  before. A title analyzed by an earlier version keeps its stereo until **Analyze again** (on Android,
  until its video is chosen again), and an AC-3 that it copies asks for it.
* **PGS subtitles of a track that starts before the picture and the sound** of its `.ts`, `.m2ts` or `.mts`
  video, or a second or more before those of an `.mkv` video, showed late by as much. Their times are now
  counted on the clock of the clip, a screen already on at the first picture showing from it: compile such a
  disc again, after removing a time offset set on the track to make up for the delay.
* **Subtitles of a video copied without re-encoding whose picture comes after its sound**, or which was
  cut between two key pictures: a line already on screen at the first picture did not show. The subtitles
  of such a copy (PGS, text, DVD or DVB) now take that picture into account: a line already on screen
  there is shown from it, and the other lines keep their times (a screen of a PGS track that a negative
  time offset makes start before that picture is still left out, with a warning). Compile such a disc
  again.
* **An offset that takes screens of a copied PGS track out of the video warns of each of them, once**: a
  screen that the track shows again without drawing it anew was dropped without a word, and one that it
  sends again could be counted twice.
* **Keys pressed after an Undo had taken away the control in use in the panel of a title** (the offset box
  or a setting of a subtitle track removed or no longer burned, a list left with nothing to choose, the
  whole video) acted on the menu (**Delete** removed an element, **B** or **T** added one, the arrows moved
  it) or changed another subtitle track. The list of subtitle tracks, or the panel, now keeps them until a
  row is chosen or it is left. Other cases remain: when the Undo disables or hides another control that had
  the keys (**Force the copy** once the video is no longer copied, the sound list of an audio track no
  longer burned, **Remove** under the subtitle tracks, the buttons of the pop-up menu), another control of
  the panel gets them, and **Delete** still removes the selected element of the menu; and when the track of
  the offset box is removed and the track then selected is burned, the box keeps the keys for that track.
* **The handles of a selected button no longer cover the button's number**, as between the close buttons of
  a pop-up menu, except on a button 15 pixels or less high or wide on screen, where a handle can still stand
  right on it.

Nothing was tried on a set-top player.

## 2.4.10 — 2026-12-31

A fix, that of 2.10.1: a chapter could open a picture away from the one that the chapter editor shows, the
arrows of the preview could skip a picture, and the end of a video whose picture starts after its sound was
out of reach. The project file keeps its schema (the analysis of a video has one more field, `end_ms`,
which earlier versions ignore) and the `.bdtemplate` file does not change. Compile a disc again for its
chapters.

### Fixed

* **A chapter could open a picture after the one that the chapter editor shows** (or before it). The time of a
  chapter is kept in whole milliseconds and can fall just after its picture (most often for the chapters taken
  from the video or found by **Detect**, at 23.976 and 29.97 pictures a second); and a disc can run at another
  rate than its video (24 on 23.976, 30 on 29.97, 25 on 23.976, 23.976 on 25), take one picture in two, or
  weave built fields. Each chapter of an encoded video is now on the picture of the disc that shows what the
  editor shows; where a change of rate leaves that picture out, on the next one. A copied video keeps its
  chapters on its key pictures, as before.
* **◀ and ▶ in the preview** could show the same picture twice and then skip one, from an instant about a
  millisecond after a picture. On a video of a variable frame rate, **▶** also showed the same picture press
  after press: it now goes to the next picture each time.
* **The end of a video whose picture starts after its sound** (MP4, and Matroska files written by
  mkvmerge): the chapter editor and the preview could not reach its last moments, as long as the delay,
  and compiling refused a chapter there. Use **Analyze again** on the title for the editor to reach them;
  compiling already does.

Nothing was tried on a set-top player.

## 2.4.9 — 2026-12-30

A fix, that of 2.9.3: a video whose picture starts after its sound (a television capture, an MKV or an
MP4) could lose and double pictures all along the film, and some of its chapters landed a picture away.
The project file and the `.bdtemplate` file do not change. Compile such a disc again.

### Fixed

* **A picture that starts about half a picture of the disc after its sound no longer drops and doubles
  pictures.** An MKV gives its times in whole milliseconds, so each picture was rounded one way or the other:
  an MKV at 29.97 pictures a second, 17 ms late, lost 44 pictures out of 120 and showed 44 twice (at
  23.976 and 21 ms, 28 out of 96). Deinterlaced videos, native 1080i and fields built from a 50 or 59.94
  video were hit too. Nothing was lost at 8 ms, or in an MP4. The disc now shows the same pictures as
  without the delay, after the wait for the first one.
* **Fields built from a 50 or 59.94 pictures a second video** (1080i): chapters came a picture early for
  some delays, and the end of the film could lose its last picture (59.94 pictures a second, 9 ms).
* **A delay of half a picture** could be counted a picture short (580 ms at 25 pictures a second), and the
  chapters then came a picture early.
* **A picture less than half a picture late**: a chapter detected in the video, or taken from its file,
  could open a picture late.
* **The chapter editor** shows a chapter at its own instant (on a video whose picture starts late, it could
  show the next picture), and **◀** and **▶** step from it by whole pictures.

Nothing was tried on a set-top player.

## 2.4.8 — 2026-12-30

A fix, that of 2.9.2: a new project was proposed in the folder of BDStyler, where it could not be saved. The project
file and the `.bdtemplate` file do not change.

### Fixed

* **Saving a new project** proposes your Documents folder, or the folder of the project you used last, instead
  of the folder of BDStyler: installed for all users, under `C:\Program Files`, it refused the file
  (“Permission denied”). Exporting a template did the same, and is proposed there too.
* **Every other file dialog** opens in a folder of yours instead of the folder of BDStyler: where you last
  chose a file of the same kind, beside the project, or else in Documents, Pictures, Videos or Music.
* **A folder that is gone** (an unplugged drive, a renamed folder) no longer makes a dialog open in the
  folder of BDStyler: **Save as** on such a project proposes it elsewhere.
* A project given by a relative path on the command line no longer has its disc folder and ISO image refused
  (“must be a full path”).

## 2.4.7 — 2026-12-29

A fix, that of 2.9.1: a video whose sound starts before its picture lost its last moment, and its chapters came early. The
project file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose sound starts before its picture** (a television capture in a `.ts`, for example) keeps the
  end of its picture, and its chapters fall on the pictures that the chapter editor shows: they came that much
  early, and the last moment of the film was missing. If you typed chapters later to make up for it, move them
  back. A copy without re-encoding of such an MP4 or MKV video no longer puts its chapters late by that much.
  Compile such a disc again.

## 2.4.6 — 2026-12-28

Fixes: PGS subtitles of a `.ts`, `.m2ts` or `.mts` video could show a few seconds early, a movie with many sound
and subtitle tracks failed after all its encoding, and console windows opened while a disc was compiled on
Windows. They are those of 2.8.2. The project file and the `.bdtemplate` file do not change.

### Fixed

* **PGS subtitles taken from a `.ts`, `.m2ts` or `.mts` video no longer show a few seconds early** when the
  first one comes in the first seconds of the video (since 1.1.1): compile such a disc again.
* **A movie with many sound and subtitle tracks now compiles.** Such a movie (7 sounds and 10 subtitles
  could be enough) failed after all its encoding, with `IndexError: index out of range` or a track said to
  be missing from its clip: the table of its streams (the PMT) runs over one transport packet, and
  the library that writes the disc (`bdmvkit` 0.8.0) read the first one only. BDStyler now reads it whole, and
  marks the DTS-HD tracks in it whatever its length. The **Diagnose a disc** check of such a clip reads it
  whole too. Such a disc has not been tried on a player.
* **No more than 32 sound tracks per title**, the most that a Blu-ray title holds, as for the subtitles: the
  checked tracks after the thirty-second are left out of the disc, with a warning before the compilation
  starts; the report of the analysis, and the track list of the title (on a computer as on Android), say
  which ones.
* **Many AC-3 sounds leave the picture less of the stream**: past 5.76 Mbit/s of them together (nine of
  640 kbit/s; a copied track counts for 640 whatever its rate), the peak rate of the picture is what their
  rates leave of a disc's stream, its packet headers counted (36.8 Mbit/s with twelve sounds of 640 kbit/s),
  instead of 40 Mbit/s, which could go over with them. A video copied without re-encoding that announces
  more is now re-encoded, unless the copy is forced.
* **No console window opens any more on Windows** while videos are analyzed and a disc is compiled:
  ffmpeg and ffprobe, those that the disc library starts too, run without a window of their own.
* **A compilation stopped with Ctrl+C in `bdstyler-cli` while a menu is encoded** is reported as
  cancelled, not as failed.

## 2.4.5 — 2026-12-28

Fixes: **Copy without re-encoding** wrote a video that its file says to turn sideways or upside down, and a menu
with music could end in silence, cut its music or repeat only a part of it. The project file and the
`.bdtemplate` file do not change.

### Fixed

* **A video that its file says to turn is no longer copied sideways or upside down.** A phone records a video
  held upright, or upside down, with pictures stored as the sensor sees them and a note in the file for players to
  turn them. **Copy without re-encoding** took those pictures as they are stored, onto a disc that has no such
  note, and said nothing: it now encodes such a video, which turns it, and says why. A forced copy stops the
  compilation with that reason before anything is written.
  Videos that are encoded were always turned. Compile again a disc with such a video.
* **A menu with music could end in silence, or cut the music**, when the header of its sound file tells a wrong
  length (some AAC or MP3 files, music taken from a video): a music that lasts five minutes or more by that
  header, on a disc without **Normalize the volume**, was given to the disc as it is. It is now written to the
  working folder first, and the menu lasts what the music plays. How many times a music is repeated still comes
  from that header, so a header that overstates the length can make a menu shorter than five minutes. Compile
  again a disc with such a music.
* **A menu music made of several sounds put end to end** (a chained Ogg or Opus file, FLAC files glued
  together) is now repeated whole: only a part of it was repeated, which could make a menu much shorter than
  five minutes. (Of a chained Ogg or Opus file whose parts differ in number of channels or sample rate, only
  the first part is used, as ffmpeg reads no further; a chained Opus file that ffmpeg gives no length for,
  such as a long one, is still refused.) Compile again a disc with such a music.

## 2.4.4 — 2026-12-28

Two fixes: **Copy without re-encoding** with **Force the copy (at your own risk)**, for videos coded as field
pictures, and a text that lost its no-break spaces when edited. The project file and the `.bdtemplate` file do
not change.

### Changed

* **A forced copy of field pictures whose times do not step by whole frames now stops the compilation**, and
  says around where: some Matroska files that ffmpeg made from such a recording (the discs that BDStyler wrote
  from them had broken picture times), or a damaged recording that lost the first field of a frame. Untick
  **Force the copy**, and the video is re-encoded.

### Fixed

* **A forced copy of a video coded as field pictures (PAFF) could play at twice its speed**, its sound at the
  right one: most such sources give ffmpeg one packet for each field, and BDStyler now puts the two fields of
  each frame back in one packet, as a disc has them. Not tried on a player. It is not what [issue
  41](https://github.com/pprriieeuurr/BDStyler/issues/41) reports on an Xbox One, as was first supposed:
  that copy was not forced.
* **A Matroska file that holds both fields of each frame in one block could not be force-copied**: it was
  refused at its first picture. It is now copied.
* **The warning of such a copy, and the reasons of a refusal, measured it field by field**: twice as many B
  pictures in a row as it has, and half a frame too much between two key pictures (20 ms at 25 frames a
  second, 17 ms at 29.97).
* **A no-break space in a text element** (as French typography writes it before a colon) became an ordinary
  space once the text was edited.

## 2.4.3 — 2026-12-27

Fixes of 2.6.1 and 2.6.0 that apply to this line. The project file and the `.bdtemplate` file do not change.

### Fixed

* **In the panel of a title** (a chapter's name or time, the language of a track, the offset of a subtitle
  track), what was being typed was dropped when the panel was filled again: an undo or a redo, the elements
  of a menu reordered or grouped, a menu added, the default button deleted. It now stays with its chapter or
  its track, even when the rows move, and it is dropped only if that is gone, if the track is no longer
  burned, or if the value itself has changed meanwhile.
* **It could be written to another chapter, track or title**: after an undo that removed a row above or
  gave a title its previous video back, what was typed on in a cell went to whatever had taken that row,
  and a redo that brought back the pop-up menu of another title moved the panel there while the cell kept
  the keys.
* **Keys typed on after an Undo had removed the track being typed in** acted on the menu: **Delete** removed
  an element, **B** or **T** added one. The list now keeps them until a cell is chosen.
* **Clicking another chapter or track while typing in a cell** jumped back to the row typed in: **Delete**
  then removed that chapter instead of the one clicked, and an offset went to the wrong subtitle track.
* **Tab from one chapter cell to the next** closed the cell that it had just opened.
* **The selection of the chapter and track lists goes with its chapter or track**: an undo, a redo or a
  new time that moved the rows left it on the same row, and **Delete** then acted on another chapter. A
  chapter that an undo takes away no longer leaves another one selected.
* **Saving, compiling, closing and opening another project now enter first what is still in a field**:
  Ctrl+S and the Save button wrote the project without it, and the window could close without asking.
* **A font family typed without Enter** was lost when the form of its element was taken down (a menu added,
  an element duplicated or added, the simulation), or replaced by an undo of another step.
* **A layer name typed without Enter** was lost when another menu came to the editor while the line stayed
  open: a menu added or duplicated, the pop-up menu of a title made or opened, a Redo that brings a menu
  back.
* **A field of a file could go on showing what an Undo had replaced**, when its text had been typed again,
  and choosing that file with **…** or removing it with **×** then did nothing.
* **An Undo could not be redone** when a layer name was being typed and the Undo made the list of layers
  again (an element added or brought to front, then undone): the name was written after it. It is now
  dropped instead.
* **A layer name being typed** was replaced by the name of its row when the Undo or the Redo button of the
  title bar changed that row (an element shown again, its former name given back): it is now kept.

## 2.4.2 — 2026-12-27

Fixes of 2.5.0, for the menus of a disc in Kodi and the room of a forced copy, and one of 2.6.0, for a
series of copies. The project file and the `.bdtemplate` file do not change.

### Fixed

* **Menus in Kodi.** Some menus of a disc that BDStyler wrote did not work in Kodi 21.3: a disc whose first
  menu had no music stayed behind the busy dialog. FFmpeg, which Kodi uses to read the clips, took the menu
  of a clip for an MP3 sound track and waited for it. The clips of the menus (not those of the pop-up menus)
  now declare it as data, which changes nothing else of the disc.
* **Buttons of a menu with music in Kodi.** They acted only after a minute or more. The AC-3 sound that
  BDStyler encodes started 5 ms before its pictures, as the encoder writes it, and libbluray, which Kodi
  reads discs with, drops the packet of sound that starts before them (the first 0.1 s): FFmpeg then read
  far ahead to make sense of what remained of it. Such a sound is now delayed by those few milliseconds.
* **Large pictures of menu buttons.** A button that showed a large picture, a photo for instance, or a very
  large button full of text could be missing in Kodi: its graphics were written in packets too long to
  announce their length, which libbluray drops, and which a set-top player may refuse too. They are now cut
  to fit.

  These corrections were checked with a copy of Kodi 21.3 on Windows on discs of the development version of
  2.5.0, not of this line; not tried on a set-top player, nor with Kodi on Android. The screen that a viewer
  reported with 2.4.0, a chapter page with the buttons of the main menu left on it, was not reproduced.
  **Compile the disc again** to have them: the project does not change.

* **The room of a forced copy.** A forced copy above 40 Mbit/s now counts at its own rate in the room that
  the disc takes. Except with **Fitted to the disc**, it counted at 40 at most, so a disc could be said to
  fit that did not.
* **A series of copies** no longer asks about a refused disc every two seconds when that disc was of another
  make than the one just burned (a rewritable disc holding data, for instance): it waits for the disc to
  leave the drive, then looks at the next one.

## 2.4.1 — 2026-12-26

Fixes of 2.4.0. The project file and the `.bdtemplate` file do not change.

### Fixed

What a field writes when its entry ends (Enter, or the field left): the values typed in the panel of
a title, the instant of a video thumbnail, the file of an image, the picture files of a button and
the background of a menu.

* **The application could close on Redo, without a word**, when a value typed without Enter was
  written while the step was redone. It did, for instance, with the picture or video file of a
  menu's background (a redo that changed that menu), the instant of a thumbnail or the file of an
  image or of a button's picture (a redo that removed another menu), and, in the panel of a title, a
  chapter's name or time, the language of a track or the offset of a subtitle (a redo that removed
  one of several elements selected in the menu). What no recovery copy held yet was lost.
* **On Undo, such a write left the typed value in the project**, where no Undo took it back, and the
  project could even be marked as saved. A value written while a step is undone or redone now comes
  after it, and is dropped if the step removed what it was typed for.
* **An undone value could come back.** The instant of a thumbnail, typed and entered, then undone
  with the field still selected, was written again when the field was left, and the redo was lost.
  The file of an image or of a button's picture, or the background of a menu, chosen with “…”, could
  come back too if its field was selected again before the Undo. The field of an image or of a
  button's picture also went on showing the undone file.
* **A value typed but not entered could go to another element or menu**, or end in an unexpected
  error, in the instant field and those file fields, when the selection changed while the field was
  still selected (an element duplicated or added from the toolbar, another menu opened). It now goes
  to the element or menu it was typed for, and is dropped if that one is gone.
* **An error message appeared on Redo of the deletion of a title with a pop-up menu** while a cell
  of its chapters was still open.
* **Deleting in a pop-up menu while a value was typed but not entered could spoil the menu.** A
  subtitle delay typed right after another one could bring deleted buttons back; the language of a
  track could make Undo lose an element of one's own, and Redo then failed. A value written while
  elements are deleted now comes after the deletion, as a step of its own.

## 2.4.0 — 2026-12-26

**A title can have a pop-up menu** ([issue 13](https://github.com/pprriieeuurr/BDStyler/issues/13)): the menu
that the **Pop-up** key of the remote shows over the movie, which goes on behind it, to change the sound or
the subtitles, to reach a chapter or another video, or to go back to the main menu. It is **experimental**. It was first
published in the release candidate
[2.2.0rc1](https://github.com/pprriieeuurr/BDStyler/releases/tag/v2.2.0rc1); releases 2.2.0 to 2.3.0 did not
have it, and **a project of that candidate opens in this release with its pop-up menus**. A project saved by
2.4.0 is a **schema 11** file, which no earlier version opens, whether it has a pop-up menu or not (see
**Compatibility**). This release is made on top of 2.3.0, so it includes it. **The Polish of the release
candidate [2.4.0rc1](https://github.com/pprriieeuurr/BDStyler/releases/tag/v2.4.0rc1) is not in it**: it
comes in a later release.

**The templates use what the editor gained since they were drawn**: the shapes, the effects, the frames of the
videos in the buttons and the pop-up menus, and there are **four new ones**.

**One player has shown a pop-up menu, the Panasonic DP-UB150**, with discs made before this release was put
together: on 2026-12-23 with the candidate, where everything passed but the buttons of the chapters, and on
2026-12-25 with those buttons corrected, which reached their chapter. The LG BD350 has not been tried. This
release itself has not been tried on a player or a burner, no disc made from its templates has been played,
what is new in the Android application has not been run on a device, and the new texts in English, German,
Spanish and Italian have not been reviewed by a native speaker.

### Added

* **The pop-up menu of a title** (experimental). **Create the pop-up menu**, in the **Title** tab or with a
  right click on a title, makes it from the title and the disc: a row of buttons for the sound tracks, one
  for the subtitles (**None** first), one for the chapters, one for the other videos, then **Main menu**,
  **From the start** and **Close**, on a dark, translucent bar at the bottom of the picture. It then opens in
  the editor like any menu: its texts, images, shapes and buttons, their three states, their pictures and
  shapes, the navigation, the colors. **As long as nothing in it is changed but its colors, it follows the
  title by itself**: its tracks, its chapters, its video, and the other videos of the disc: added, removed or
  renamed. **Make the pop-up menu again** starts from the title once more, **Remove the pop-up menu**
  takes it away; each is one undo step. A pop-up menu stays with its title: it is not duplicated, reordered,
  renamed or made the main menu.
* **What its buttons do**: a sound track or subtitles change at once in the movie that is playing, and the
  disc remembers the choice for the titles that follow; a chapter of the same movie is reached without
  starting it again; an action that leads elsewhere leaves the movie. **Every button closes the menu**, and
  one without an action does only that.
* **The simulation has the Pop-up key**: `P` shows the pop-up menu of the movie that is playing, and closes
  it. Started from a pop-up menu, the simulation begins with its movie, the menu open.
* **On the disc**, the menu is in a small clip of its own (about 60 kB for a menu of 7 buttons,
  500 kB for one of 76), which the player reads before the movie starts. The movie itself is not touched: a
  video that is copied stays the copy that it is. It works on a 1080 disc and on a 720p one, and the disc
  gauge counts it.
* **The checks** stop on buttons of a pop-up menu that overlap, which the format does not allow. They warn
  about a menu that will not be on the disc (no visible button), a background or a music that it cannot have,
  a video thumbnail that it cannot show, a track that the title does not have, a button of less than 8 pixels,
  buttons so close that what is drawn between them cannot be on the disc, and a copied video that does not
  have the size of the menu. Each of these messages says whose pop-up menu it is about, and one more says that
  pop-up menus are experimental. A picture that is missing or cannot be read is announced before the disc is
  made, as for the other menus.
* **Diagnose a disc** names the movies that have such a menu and, when the disc is compared with its project,
  reads the menus back: whether they are where a player looks for them, their pictures, and what each of their
  buttons does in every playlist of the movie, the tracks that it does not choose included.
* **Android**: the project editor, on a phone and on a tablet, makes, changes and removes the pop-up menu of a
  title. It has no simulation, as before.
* **The qualification disc has a variant for it**, `--popup`, with a sheet of its own (W of
  [QUALIFICATION](docs/QUALIFICATION.md)).
* **Four templates**: **Double feature** (two movies, each with its chapters), **Gallery** (twelve videos on two
  pages), **Christmas** and **Baby** (the first year), each in three color schemes; fifteen with the eleven
  that were there.

### Changed

* **The templates** now draw shapes and effects (shadows, gradients, outlines), many of their buttons are
  cards that show **a frame of the video** they play (chosen when the card gets its video; a chapter card's
  follows its chapter when you move them, or takes the picture of what the card plays once you give it
  another, unless you have chosen another frame), and every video of
  theirs has its **ready-made pop-up menu**, which follows the videos put in the slots. All of this is
  **experimental**: the checks say so for the frames and for the pop-up menus when such a disc is compiled,
  and each can be taken off (**Remove the pop-up menu** on a title; **(none — text only)** under **Source
  title** on a card). A project made from a template by an earlier version is not changed.
* **The messages of the checks** call an element that has no name by what it shows (the label of a button,
  the first line of a text, the file of an image), as the lists of the window do, instead of “Button” or
  “TextElement”; the names that they list are quoted as the language of the interface does.
* **Remove the empty slots** also removes a page of videos, or of chapters, that has none left and nothing
  but buttons to other menus, with the buttons that showed it, unless a menu or a video could no longer be
  reached without it, or a menu would be left without any button. A button that showed it and also chooses
  a sound or subtitle track stays, and shows the main menu instead.

### Known limits

* A pop-up menu has one page and no time-out, and does not show which track is playing. One that you changed
  (beyond its colors) no longer follows its title: **Make the pop-up menu again** brings it up to date, and
  your changes are lost. All that it shows shares 254 colors: a photograph in it loses some of its shades.
* **A button of a pop-up menu shows no video thumbnail**: there is no background to draw the frame in, so the
  play sign is burned in its place, and the checks say so.
* **Pictures and shapes on the buttons of a pop-up menu have not been tried on a player.**
* With several dozen videos, typing the name of one is slow: the pop-up menus that name it are made again at
  each letter.
* On a remote that has **one key for both menus** (TOP MENU / POP-UP MENU), that key opens the pop-up menu
  during a movie that has one: the main menu is then reached through the **Main menu** button. A menu that you
  draw yourself needs one.
* The LG BD350 plays the first track that is listed, whatever number a disc asks for before a movie starts;
  whether it follows the number that a pop-up menu asks for during the movie is not known.
* A movie copied in another picture size than the one of the disc (1440×1080) has not been tried with a pop-up
  menu; the checks say so.

### Compatibility

The project file is at **schema 11**, whatever the project uses, and so is the `.bdtemplate` file. A project or
a template of 2.3.0 or of an earlier version opens as before. A project saved with this release opens in no
earlier one: every earlier release, 2.3.0 and the Polish candidate 2.4.0rc1 included, refuses it, as it would
drop the pop-up menus when it saved it again. Keep a copy of the projects that you still want to open there. A
template keeps no pop-up menu: its buttons are the tracks and the chapters of a video that the template does
not have.

**If you used 2.2.0rc1**: 2.4.0 replaces it and opens its projects with their pop-up menus. Compile them
again: on the Panasonic, the chapter buttons of a disc made by the candidate only close the menu. Their menus
have neither the buttons of the other videos nor **From the start**, and do not follow their titles: **Make
the pop-up menu again** on each title gives them both. 2.4.0 also has what releases 2.1.1 to 2.3.0 brought
(see [their releases](https://github.com/pprriieeuurr/BDStyler/releases)).

**If you used 2.4.0rc1 for its Polish**: 2.4.0 has none of it (no Polish interface, nor the fixes for the
letter **ł** and for Polish subtitle files), and installing it replaces the candidate. Keep the candidate if
you need them; it receives no fix.

## 2.3.15 — 2027-01-01

Two fixes for the panel of a title, from which **Delete** could erase the selected element of the menu,
and a faster **Update the chapter menu** on a chapter menu with many thumbnails: all three come from
2.11.0. The project file and the `.bdtemplate` file do not change.

### Fixed

* **The first of the cases that the notes of 2.3.11 leave open is mended.** When an **Undo** or a **Redo**
  disables or hides the control of the panel of a title that had the keys (**Force the copy**, the sound
  list of an audio track, **Remove** under the subtitle tracks, the chapter and picture controls, among
  others), the panel now keeps them: **Delete**, **B**, **T** and the arrows do not reach the menu until
  another control is chosen. The function keys and the shortcuts with **Ctrl** or **Alt** still work, and
  **Tab** goes on from the top of the panel. The same holds when a button takes itself away (**Remove**,
  an arrow that brings a track to the end of its list), and when an **Undo** turns the panel to the
  properties of the selection. The other case that those notes name, about the offset box, remains.
* **Delete pressed in the Title tab removed an element of the menu.** With a button selected on the menu
  and the keyboard on a button, a list or a box of the **Title** tab (after a click on the arrow that
  moves an audio track, for example), **Delete** removed that button from the menu, and **T** or **B**
  added a text or a button to it. From there, these keys no longer change the menu. The shortcuts with
  Ctrl or Alt and the function keys work as before, and so does typing in a field.
* **“Update the chapter menu”, and its Undo and Redo, are faster** on a chapter menu with hundreds of
  thumbnails (a film with hundreds of chapters).

Nothing was tried on a set-top player.

## 2.3.14 — 2026-12-31

Two fixes, those of 2.10.6, for the subtitles of a video whose sound starts before its picture. The
project file and the `.bdtemplate` file do not change. Compile such a disc again if a line was missing at
the end of its film. For a line missing at the start of a copied one, reduce the track's negative time
offset: the compilation now says what it takes there.

### Fixed

* **The last subtitle lines of a video whose sound starts before its picture could be missing.** The disc
  holds the first picture until it comes, so its film lasts that much longer than the picture, but the
  subtitles that BDStyler draws (from a text, or from the pictures of a DVD or a TV recording) were cut at
  the length of the picture: a line of the last moments, as long as the sound's lead, was missing or cut
  short, and one that a time offset moved there was reported as pushed out of the video. A television
  capture in a `.ts` could show it, and so could an `.mp4` or a `.vob`; an `.mkv` written by ffmpeg did not.
* **A negative time offset could take a line of a text, DVD or DVB track before the first picture of a
  video copied without re-encoding without a word**, when that picture comes after the sound. The
  compilation now warns of it, as it does for a PGS track copied from the video.

Nothing was tried on a set-top player.

## 2.3.13 — 2026-12-31

A fix, that of 2.10.5. Chapter menus could cut the names that BDStyler writes inside their buttons (“Depuis
le…”, “Chapitre…”), mostly in five columns. The project file and the `.bdtemplate` file do not change. A
menu already made keeps its cut names, even after **Update the chapter menu**: to mend only the button that
plays from the start, type a shorter text on it, such as “Début”, which an update keeps (unless it writes
the same word on a chapter button); to have all the names that BDStyler writes whole, delete all its pages,
generate it again, point your own buttons, and the end of any video, that led to it at its new first page,
and compile again.

### Fixed

* **The names that BDStyler writes are no longer cut inside the buttons of chapter menus.** In five columns,
  and in four in some languages, the button that plays from the start could read “Depuis le…” (“From the…”
  in English). It now says “Début” (Start, Anfang, Comienzo, Inizio) where its name would be cut, unless a
  chapter is called that: the letters of the chapter buttons are then made smaller instead. With wide fonts
  (Verdana on 720p discs; wider ones, such as Stencil, on 1080p discs too), “Chapitre 10” could read
  “Chapitre…”, mostly in five columns: the letters of all the chapter buttons are now smaller there, until
  such names are whole (the widest fonts can still cut them). Under a picture, these names are measured in
  the letters that draw them. Menus where no such name was cut come out as before, and a name of your own,
  typed or read from the video, is still cut when it is too long, unless it is a plain numbered one, such as
  “Chapter 9”, which is treated like BDStyler's. An arrow added later to pages whose **Back** buttons were
  all deleted now has the usual letter size of an arrow rather than that of the chapter buttons. **Update
  the chapter menu** keeps the size of the letters, so a number that it adds can still be cut.

Nothing was tried on a set-top player.

## 2.3.12 — 2026-12-31

A fix, that of 2.10.4: a video whose file carries a very long title could not be put on a disc. The project
file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose file has a title of more than 255 bytes could not be compiled** (255 plain letters, or about
  85 characters of Japanese or Chinese). ffmpeg wrote that title into each clip as its name and refused one
  this long (“Too long service or provider name”): the copy of the video failed, then its encoding, and no
  disc was made. Each clip now has a name of its own.

Nothing was tried on a set-top player.

## 2.3.11 — 2026-12-31

Fixes, those of 2.10.3: PGS subtitles shown late, the first line of a copied video missing when its
picture comes after its sound, a sound that starts late in a transport stream converted to stereo or
stopping the compilation, keys pressed after an Undo editing the menu or another subtitle track (not all
of them: see below), and the handles of a button hiding its number. The project file and the `.bdtemplate`
file do not change. Compile a disc again if its PGS subtitles showed late, or a line was missing at the
start of a copied video. If a 5.1 that starts late in a `.ts`, `.m2ts` or `.mts` video came out in stereo,
use **Analyze again** on its title (on Android, **Choose the video…** and pick the same file, then set its
tracks again), then compile the disc again.

### Fixed

* **A sound of a `.ts`, `.m2ts` or `.mts` video that starts late** (more than a second and a half into a
  video at the rate of a Blu-ray) has its channels and its rate read: a 5.1 was converted to stereo, and
  an AC-3 to copy stopped the compilation (`sample rate not set`). The analysis and the compilation read
  further into such a file (up to 100 MB or 100 seconds of it); a sound that starts later still is as
  before. A title analyzed by an earlier version keeps its stereo until **Analyze again** (on Android,
  until its video is chosen again), and an AC-3 that it copies asks for it.
* **PGS subtitles of a track that starts before the picture and the sound** of its `.ts`, `.m2ts` or `.mts`
  video, or a second or more before those of an `.mkv` video, showed late by as much. Their times are now
  counted on the clock of the clip, a screen already on at the first picture showing from it: compile such a
  disc again, after removing a time offset set on the track to make up for the delay.
* **Subtitles of a video copied without re-encoding whose picture comes after its sound**, or which was
  cut between two key pictures: a line already on screen at the first picture did not show. The subtitles
  of such a copy (PGS, text, DVD or DVB) now take that picture into account: a line already on screen
  there is shown from it, and the other lines keep their times (a screen of a PGS track that a negative
  time offset makes start before that picture is still left out, with a warning). Compile such a disc
  again.
* **An offset that takes screens of a copied PGS track out of the video warns of each of them, once**: a
  screen that the track shows again without drawing it anew was dropped without a word, and one that it
  sends again could be counted twice.
* **Keys pressed after an Undo had taken away the control in use in the panel of a title** (the offset box
  or a setting of a subtitle track removed or no longer burned, a list left with nothing to choose, the
  whole video) acted on the menu (**Delete** removed an element, **B** or **T** added one, the arrows moved
  it) or changed another subtitle track. The list of subtitle tracks, or the panel, now keeps them until a
  row is chosen or it is left. Other cases remain: when the Undo disables or hides another control that had
  the keys (**Force the copy** once the video is no longer copied, the sound list of an audio track no
  longer burned, **Remove** under the subtitle tracks), another control of the panel gets them, and
  **Delete** still removes the selected element of the menu; and when the track of the offset box is removed
  and the track then selected is burned, the box keeps the keys for that track.
* **The handles of a selected button no longer cover the button's number**, as they did on one that is small
  on screen, except on a button 15 pixels or less high or wide on screen, where a handle can still stand
  right on it.

Nothing was tried on a set-top player.

## 2.3.10 — 2026-12-31

A fix, that of 2.10.1: a chapter could open a picture away from the one that the chapter editor shows, the
arrows of the preview could skip a picture, and the end of a video whose picture starts after its sound was
out of reach. The project file keeps its schema (the analysis of a video has one more field, `end_ms`,
which earlier versions ignore) and the `.bdtemplate` file does not change. Compile a disc again for its
chapters.

### Fixed

* **A chapter could open a picture after the one that the chapter editor shows** (or before it). The time of a
  chapter is kept in whole milliseconds and can fall just after its picture (most often for the chapters taken
  from the video or found by **Detect**, at 23.976 and 29.97 pictures a second); and a disc can run at another
  rate than its video (24 on 23.976, 30 on 29.97, 25 on 23.976, 23.976 on 25), take one picture in two, or
  weave built fields. Each chapter of an encoded video is now on the picture of the disc that shows what the
  editor shows; where a change of rate leaves that picture out, on the next one. A copied video keeps its
  chapters on its key pictures, as before.
* **◀ and ▶ in the preview** could show the same picture twice and then skip one, from an instant about a
  millisecond after a picture. On a video of a variable frame rate, **▶** also showed the same picture press
  after press: it now goes to the next picture each time.
* **The end of a video whose picture starts after its sound** (MP4, and Matroska files written by
  mkvmerge): the chapter editor and the preview could not reach its last moments, as long as the delay,
  and compiling refused a chapter there. Use **Analyze again** on the title for the editor to reach them;
  compiling already does.

Nothing was tried on a set-top player.

## 2.3.9 — 2026-12-30

A fix, that of 2.9.3: a video whose picture starts after its sound (a television capture, an MKV or an
MP4) could lose and double pictures all along the film, and some of its chapters landed a picture away.
The project file and the `.bdtemplate` file do not change. Compile such a disc again.

### Fixed

* **A picture that starts about half a picture of the disc after its sound no longer drops and doubles
  pictures.** An MKV gives its times in whole milliseconds, so each picture was rounded one way or the other:
  an MKV at 29.97 pictures a second, 17 ms late, lost 44 pictures out of 120 and showed 44 twice (at
  23.976 and 21 ms, 28 out of 96). Deinterlaced videos, native 1080i and fields built from a 50 or 59.94
  video were hit too. Nothing was lost at 8 ms, or in an MP4. The disc now shows the same pictures as
  without the delay, after the wait for the first one.
* **Fields built from a 50 or 59.94 pictures a second video** (1080i): chapters came a picture early for
  some delays, and the end of the film could lose its last picture (59.94 pictures a second, 9 ms).
* **A delay of half a picture** could be counted a picture short (580 ms at 25 pictures a second), and the
  chapters then came a picture early.
* **A picture less than half a picture late**: a chapter detected in the video, or taken from its file,
  could open a picture late.
* **The chapter editor** shows a chapter at its own instant (on a video whose picture starts late, it could
  show the next picture), and **◀** and **▶** step from it by whole pictures.

Nothing was tried on a set-top player.

## 2.3.8 — 2026-12-30

A fix, that of 2.9.2: a new project was proposed in the folder of BDStyler, where it could not be saved. The project
file and the `.bdtemplate` file do not change.

### Fixed

* **Saving a new project** proposes your Documents folder, or the folder of the project you used last, instead
  of the folder of BDStyler: installed for all users, under `C:\Program Files`, it refused the file
  (“Permission denied”). Exporting a template did the same, and is proposed there too.
* **Every other file dialog** opens in a folder of yours instead of the folder of BDStyler: where you last
  chose a file of the same kind, beside the project, or else in Documents, Pictures, Videos or Music.
* **A folder that is gone** (an unplugged drive, a renamed folder) no longer makes a dialog open in the
  folder of BDStyler: **Save as** on such a project proposes it elsewhere.
* A project given by a relative path on the command line no longer has its disc folder and ISO image refused
  (“must be a full path”).

## 2.3.7 — 2026-12-29

A fix, that of 2.9.1: a video whose sound starts before its picture lost its last moment, and its chapters came early. The
project file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose sound starts before its picture** (a television capture in a `.ts`, for example) keeps the
  end of its picture, and its chapters fall on the pictures that the chapter editor shows: they came that much
  early, and the last moment of the film was missing. If you typed chapters later to make up for it, move them
  back. A copy without re-encoding of such an MP4 or MKV video no longer puts its chapters late by that much.
  Compile such a disc again.

## 2.3.6 — 2026-12-28

Fixes: PGS subtitles of a `.ts`, `.m2ts` or `.mts` video could show a few seconds early, a movie with many sound
and subtitle tracks failed after all its encoding, and console windows opened while a disc was compiled on
Windows. They are those of 2.8.2. The project file and the `.bdtemplate` file do not change.

### Fixed

* **PGS subtitles taken from a `.ts`, `.m2ts` or `.mts` video no longer show a few seconds early** when the
  first one comes in the first seconds of the video (since 1.1.1): compile such a disc again.
* **A movie with many sound and subtitle tracks now compiles.** Such a movie (7 sounds and 10 subtitles
  could be enough) failed after all its encoding, with `IndexError: index out of range` or a track said to
  be missing from its clip: the table of its streams (the PMT) runs over one transport packet, and
  the library that writes the disc (`bdmvkit` 0.8.0) read the first one only. BDStyler now reads it whole, and
  marks the DTS-HD tracks in it whatever its length. The **Diagnose a disc** check of such a clip reads it
  whole too. Such a disc has not been tried on a player.
* **No more than 32 sound tracks per title**, the most that a Blu-ray title holds, as for the subtitles: the
  checked tracks after the thirty-second are left out of the disc, with a warning before the compilation
  starts; the report of the analysis, and the track list of the title (on a computer as on Android), say
  which ones.
* **Many AC-3 sounds leave the picture less of the stream**: past 5.76 Mbit/s of them together (nine of
  640 kbit/s; a copied track counts for 640 whatever its rate), the peak rate of the picture is what their
  rates leave of a disc's stream, its packet headers counted (36.8 Mbit/s with twelve sounds of 640 kbit/s),
  instead of 40 Mbit/s, which could go over with them. A video copied without re-encoding that announces
  more is now re-encoded, unless the copy is forced.
* **No console window opens any more on Windows** while videos are analyzed and a disc is compiled:
  ffmpeg and ffprobe, those that the disc library starts too, run without a window of their own.
* **A compilation stopped with Ctrl+C in `bdstyler-cli` while a menu is encoded** is reported as
  cancelled, not as failed.

## 2.3.5 — 2026-12-28

Fixes: **Copy without re-encoding** wrote a video that its file says to turn sideways or upside down, and a menu
with music could end in silence, cut its music or repeat only a part of it. The project file and the
`.bdtemplate` file do not change.

### Fixed

* **A video that its file says to turn is no longer copied sideways or upside down.** A phone records a video
  held upright, or upside down, with pictures stored as the sensor sees them and a note in the file for players to
  turn them. **Copy without re-encoding** took those pictures as they are stored, onto a disc that has no such
  note, and said nothing: it now encodes such a video, which turns it, and says why. A forced copy stops the
  compilation with that reason before anything is written.
  Videos that are encoded were always turned. Compile again a disc with such a video.
* **A menu with music could end in silence, or cut the music**, when the header of its sound file tells a wrong
  length (some AAC or MP3 files, music taken from a video): a music that lasts five minutes or more by that
  header, on a disc without **Normalize the volume**, was given to the disc as it is. It is now written to the
  working folder first, and the menu lasts what the music plays. How many times a music is repeated still comes
  from that header, so a header that overstates the length can make a menu shorter than five minutes. Compile
  again a disc with such a music.
* **A menu music made of several sounds put end to end** (a chained Ogg or Opus file, FLAC files glued
  together) is now repeated whole: only a part of it was repeated, which could make a menu much shorter than
  five minutes. (Of a chained Ogg or Opus file whose parts differ in number of channels or sample rate, only
  the first part is used, as ffmpeg reads no further; a chained Opus file that ffmpeg gives no length for,
  such as a long one, is still refused.) Compile again a disc with such a music.

## 2.3.4 — 2026-12-28

Two fixes: **Copy without re-encoding** with **Force the copy (at your own risk)**, for videos coded as field
pictures, and a text that lost its no-break spaces when edited. The project file and the `.bdtemplate` file do
not change.

### Changed

* **A forced copy of field pictures whose times do not step by whole frames now stops the compilation**, and
  says around where: some Matroska files that ffmpeg made from such a recording (the discs that BDStyler wrote
  from them had broken picture times), or a damaged recording that lost the first field of a frame. Untick
  **Force the copy**, and the video is re-encoded.

### Fixed

* **A forced copy of a video coded as field pictures (PAFF) could play at twice its speed**, its sound at the
  right one: most such sources give ffmpeg one packet for each field, and BDStyler now puts the two fields of
  each frame back in one packet, as a disc has them. Not tried on a player. It is not what [issue
  41](https://github.com/pprriieeuurr/BDStyler/issues/41) reports on an Xbox One, as was first supposed:
  that copy was not forced.
* **A Matroska file that holds both fields of each frame in one block could not be force-copied**: it was
  refused at its first picture. It is now copied.
* **The warning of such a copy, and the reasons of a refusal, measured it field by field**: twice as many B
  pictures in a row as it has, and half a frame too much between two key pictures (20 ms at 25 frames a
  second, 17 ms at 29.97).
* **A no-break space in a text element** (as French typography writes it before a colon) became an ordinary
  space once the text was edited.

## 2.3.3 — 2026-12-27

Fixes of 2.6.1 and 2.6.0 that apply to this line. The project file and the `.bdtemplate` file do not change.

### Fixed

* **In the panel of a title** (a chapter's name or time, the language of a track, the offset of a subtitle
  track), what was being typed was dropped when the panel was filled again: an undo or a redo, the elements
  of a menu reordered or grouped, a menu added, the default button deleted. It now stays with its chapter or
  its track, even when the rows move, and it is dropped only if that is gone, if the track is no longer
  burned, or if the value itself has changed meanwhile.
* **It could be written to another chapter or track**: after an undo that removed a row above or gave a
  title its previous video back, what was typed on in a cell went to whatever had taken that row.
* **Keys typed on after an Undo had removed the track being typed in** acted on the menu: **Delete** removed
  an element, **B** or **T** added one. The list now keeps them until a cell is chosen.
* **Clicking another chapter or track while typing in a cell** jumped back to the row typed in: **Delete**
  then removed that chapter instead of the one clicked, and an offset went to the wrong subtitle track.
* **Tab from one chapter cell to the next** closed the cell that it had just opened.
* **The selection of the chapter and track lists goes with its chapter or track**: an undo, a redo or a
  new time that moved the rows left it on the same row, and **Delete** then acted on another chapter. A
  chapter that an undo takes away no longer leaves another one selected.
* **Saving, compiling, closing and opening another project now enter first what is still in a field**:
  Ctrl+S and the Save button wrote the project without it, and the window could close without asking.
* **A font family typed without Enter** was lost when the form of its element was taken down (a menu added,
  an element duplicated or added, the simulation), or replaced by an undo of another step.
* **A layer name typed without Enter** was lost when another menu came to the editor while the line stayed
  open: a menu added or duplicated, a Redo that brings a menu back.
* **A field of a file could go on showing what an Undo had replaced**, when its text had been typed again,
  and choosing that file with **…** or removing it with **×** then did nothing.
* **An Undo could not be redone** when a layer name was being typed and the Undo made the list of layers
  again (an element added or brought to front, then undone): the name was written after it. It is now
  dropped instead.
* **A layer name being typed** was replaced by the name of its row when the Undo or the Redo button of the
  title bar changed that row (an element shown again, its former name given back): it is now kept.

## 2.3.2 — 2026-12-27

Fixes of 2.5.0, for the menus of a disc in Kodi and the room of a forced copy, and one of 2.6.0, for a
series of copies. The project file and the `.bdtemplate` file do not change.

### Fixed

* **Menus in Kodi.** Some menus of a disc that BDStyler wrote did not work in Kodi 21.3: a disc whose first
  menu had no music stayed behind the busy dialog. FFmpeg, which Kodi uses to read the clips, took the menu
  of a clip for an MP3 sound track and waited for it. The clips of the menus now declare it as data, which
  changes nothing else of the disc.
* **Buttons of a menu with music in Kodi.** They acted only after a minute or more. The AC-3 sound that
  BDStyler encodes started 5 ms before its pictures, as the encoder writes it, and libbluray, which Kodi
  reads discs with, drops the packet of sound that starts before them (the first 0.1 s): FFmpeg then read
  far ahead to make sense of what remained of it. Such a sound is now delayed by those few milliseconds.
* **Large pictures of menu buttons.** A button that showed a large picture, a photo for instance, or a very
  large button full of text could be missing in Kodi: its graphics were written in packets too long to
  announce their length, which libbluray drops, and which a set-top player may refuse too. They are now cut
  to fit.

  These corrections were checked with a copy of Kodi 21.3 on Windows on discs of the development version of
  2.5.0, not of this line; not tried on a set-top player, nor with Kodi on Android. The screen that a viewer
  reported with 2.4.0, a chapter page with the buttons of the main menu left on it, was not reproduced.
  **Compile the disc again** to have them: the project does not change.

* **The room of a forced copy.** A forced copy above 40 Mbit/s now counts at its own rate in the room that
  the disc takes. Except with **Fitted to the disc**, it counted at 40 at most, so a disc could be said to
  fit that did not.
* **A series of copies** no longer asks about a refused disc every two seconds when that disc was of another
  make than the one just burned (a rewritable disc holding data, for instance): it waits for the disc to
  leave the drive, then looks at the next one.

## 2.3.1 — 2026-12-26

Fixes of 2.4.1. The project file and the `.bdtemplate` file do not change.

### Fixed

What a field writes when its entry ends (Enter, or the field left): the values typed in the panel of
a title, the instant of a video thumbnail, the file of an image, the picture files of a button and
the background of a menu.

* **The application could close on Redo, without a word**, when a value typed without Enter was
  written while the step was redone. It did, for instance, with the picture or video file of a
  menu's background (a redo that changed that menu), the instant of a thumbnail or the file of an
  image or of a button's picture (a redo that removed another menu), and, in the panel of a title, a
  chapter's name or time, the language of a track or the offset of a subtitle (a redo that removed
  one of several elements selected in the menu). What no recovery copy held yet was lost.
* **On Undo, such a write left the typed value in the project**, where no Undo took it back, and the
  project could even be marked as saved. A value written while a step is undone or redone now comes
  after it, and is dropped if the step removed what it was typed for.
* **An undone value could come back.** The instant of a thumbnail, typed and entered, then undone
  with the field still selected, was written again when the field was left, and the redo was lost.
  The file of an image or of a button's picture, or the background of a menu, chosen with “…”, could
  come back too if its field was selected again before the Undo. The field of an image or of a
  button's picture also went on showing the undone file.
* **A value typed but not entered could go to another element or menu**, or end in an unexpected
  error, in the instant field and those file fields, when the selection changed while the field was
  still selected (an element duplicated or added from the toolbar, another menu opened). It now goes
  to the element or menu it was typed for, and is dropped if that one is gone.

## 2.3.0 — 2026-12-24

**2.3.0 has no pop-up menu either.** The release candidate
[2.2.0rc1](https://github.com/pprriieeuurr/BDStyler/releases/tag/v2.2.0rc1) had one: keep it for the projects
that have a pop-up menu, and do not install 2.3.0 over it (see 2.2.0 below).

Four things that users asked for: a menu can be **duplicated** ([issue
37](https://github.com/pprriieeuurr/BDStyler/issues/37)) and the menus **reordered** ([issue
38](https://github.com/pprriieeuurr/BDStyler/issues/38)), **selecting** several items works as one
would expect ([issue 39](https://github.com/pprriieeuurr/BDStyler/issues/39)), and each button takes a
**shape** ([issue 40](https://github.com/pprriieeuurr/BDStyler/issues/40)). A project saved by 2.3.0 is
a **schema 10** file, which no earlier version opens, whether it uses the new things or not (see
**Compatibility** below). This release is made on top of 2.2.1, so it includes its fixes.

**Nothing of this release has been tried on a player or a burner.** The new features were run by the automated
tests and drawn off screen: they were not tried by hand with a real mouse, nor on a Mac, a phone or a tablet. The
shapes change what is written on a disc: make a rewritable disc or a folder first and try it on your player
([QUALIFICATION](docs/QUALIFICATION.md) has a sheet for them, V). The new texts in English, German, Spanish and
Italian have not been reviewed by a native speaker.

### Added

* **Duplicate a menu** ([issue 37](https://github.com/pprriieeuurr/BDStyler/issues/37)): **Duplicate** in the
  right-click menu of a menu in the left pane, **Duplicate menu** in the command search (and in the **Menu**
  menu on a Mac), or **Ctrl+D** just after a click on the menu in the list. The copy comes right after its menu,
  with a number after its name, and has all that it holds: background, music, guides, items and their groups,
  navigation and default button. A button that leads to its own menu leads to the copy, the main menu stays
  the same, and one **Undo** takes the copy away. In a project made from a template, the copy follows the
  color schemes as its menu does. A copy of a page of a chapter menu is an ordinary menu, which an update of
  the chapter menu leaves alone.
* **Reorder the menus** ([issue 38](https://github.com/pprriieeuurr/BDStyler/issues/38)): drag the picture of
  a menu to another place in the left pane, or use **Move up** and **Move down** in its right-click menu,
  **Move menu up** and **Move menu down** in the command search (and in the **Menu** menu on a Mac), or
  **Ctrl** with an arrow just after a click on the menu in the list. The main menu stays the same and each
  button leads where it did, and one **Undo** puts the menus back. On the disc, the main menu comes first,
  then the others in their new order. In a project made from a template, the color schemes keep working. The
  pages of a chapter menu can be moved too: each keeps its chapters, and an update of the chapter menu takes
  them in the order of their chapters, not of the list, so that **Previous** and **Next** lead where they did.
* **A shape for each button** ([issue 40](https://github.com/pprriieeuurr/BDStyler/issues/40)). **Shape**, at
  the top of the look of a button (**Style** tab), makes it one of the fifteen shapes of the decorations
  (ellipse, star, heart, arrow, speech bubble…), the same in its three states. Its fill, its border, its
  picture and its video thumbnail follow the outline, in the editor, in the simulation and on the disc. The
  label keeps the width that it has in a rectangle, so no shape cuts it, and may run past the outline of a
  narrow shape onto the menu; a video thumbnail in such a shape is smaller. A button is a rectangle by
  default, and a rectangle is drawn exactly as before. A video button of another shape has the letters of a
  rectangle of its size. The Android application draws a shape chosen on the computer and keeps it, but cannot
  choose one. **Not tried on a player yet.**

### Changed

* **Selecting several items** ([issue 39](https://github.com/pprriieeuurr/BDStyler/issues/39)):
  **Shift**+click and **Shift**+drag add to the selection, as **Ctrl** does. A selection rectangle can now
  start on a locked item, such as the frame of the **Movie and extras** and **Wedding** templates, and it no
  longer picks up locked items (a click, **Ctrl+A** and the layers list still select them, and a locked item
  of a group still comes with its group), so **Delete** after a rectangle no longer removes the frames. Two
  quick **Shift**+clicks on an item are two clicks, as two quick **Ctrl**+clicks are.

### Fixed

* **A menu duplicated on Android** (it could already be): a button that led to its own menu now leads to the
  copy, the copy no longer becomes the main menu when the project named none, it follows the color schemes of
  the template as its menu does, and a second copy gets the next number (**Menu (3)**) rather than the same
  name twice.

### Compatibility

The project file is at **schema 10**, whatever the project uses, and so is the `.bdtemplate` file. The shape
of a button is optional, and a project or a
template of 2.2.1 or of an earlier version opens as before: its
buttons are rectangles. A project saved with this release opens in no earlier one: 2.2.1 and the releases
before it refuse it, as they would drop the shapes when they saved it again. Keep a copy of the projects that
you still want to open there. A project of the release candidate 2.2.0rc1 opens as it does in 2.2.0.

## 2.2.16 — 2026-12-31

Two fixes, those of 2.10.6, for the subtitles of a video whose sound starts before its picture. The
project file and the `.bdtemplate` file do not change. Compile such a disc again if a line was missing at
the end of its film. For a line missing at the start of a copied one, reduce the track's negative time
offset: the compilation now says what it takes there.

### Fixed

* **The last subtitle lines of a video whose sound starts before its picture could be missing.** The disc
  holds the first picture until it comes, so its film lasts that much longer than the picture, but the
  subtitles that BDStyler draws (from a text, or from the pictures of a DVD or a TV recording) were cut at
  the length of the picture: a line of the last moments, as long as the sound's lead, was missing or cut
  short, and one that a time offset moved there was reported as pushed out of the video. A television
  capture in a `.ts` could show it, and so could an `.mp4` or a `.vob`; an `.mkv` written by ffmpeg did not.
* **A negative time offset could take a line of a text, DVD or DVB track before the first picture of a
  video copied without re-encoding without a word**, when that picture comes after the sound. The
  compilation now warns of it, as it does for a PGS track copied from the video.

Nothing was tried on a set-top player.

## 2.2.15 — 2026-12-31

A fix, that of 2.10.5. Chapter menus could cut the names that BDStyler writes inside their buttons (“Depuis
le…”, “Chapitre…”), mostly in five columns. The project file and the `.bdtemplate` file do not change. A
menu already made keeps its cut names, even after **Update the chapter menu**: to mend only the button that
plays from the start, type a shorter text on it, such as “Début”, which an update keeps (unless it writes
the same word on a chapter button); to have all the names that BDStyler writes whole, delete all its pages,
generate it again, point your own buttons, and the end of any video, that led to it at its new first page,
and compile again.

### Fixed

* **The names that BDStyler writes are no longer cut inside the buttons of chapter menus.** In five columns,
  and in four in some languages, the button that plays from the start could read “Depuis le…” (“From the…”
  in English). It now says “Début” (Start, Anfang, Comienzo, Inizio) where its name would be cut, unless a
  chapter is called that: the letters of the chapter buttons are then made smaller instead. With wide fonts
  (Verdana on 720p discs; wider ones, such as Stencil, on 1080p discs too), “Chapitre 10” could read
  “Chapitre…”, mostly in five columns: the letters of all the chapter buttons are now smaller there, until
  such names are whole (the widest fonts can still cut them). Under a picture, these names are measured in
  the letters that draw them. Menus where no such name was cut come out as before, and a name of your own,
  typed or read from the video, is still cut when it is too long, unless it is a plain numbered one, such as
  “Chapter 9”, which is treated like BDStyler's. An arrow added later to pages whose “Retour” buttons were
  all deleted now has the usual letters of an arrow rather than those of the chapter buttons. **Update the
  chapter menu** keeps the size of the letters, so a number that it adds can still be cut.

Nothing was tried on a set-top player.

## 2.2.14 — 2026-12-31

A fix, that of 2.10.4: a video whose file carries a very long title could not be put on a disc. The project
file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose file has a title of more than 255 bytes could not be compiled** (255 plain letters, or about
  85 characters of Japanese or Chinese). ffmpeg wrote that title into each clip as its name and refused one
  this long (“Too long service or provider name”): the copy of the video failed, then its encoding, and no
  disc was made. Each clip now has a name of its own.

Nothing was tried on a set-top player.

## 2.2.13 — 2026-12-31

Fixes, those of 2.10.3: PGS subtitles shown late, the first line of a copied video missing when its
picture comes after its sound, a sound that starts late in a transport stream converted to stereo or
stopping the compilation, keys pressed after an Undo editing the menu or another subtitle track (not all
of them: see below), and the handles of a button hiding its number. The project file and the `.bdtemplate`
file do not change. Compile a disc again if its PGS subtitles showed late, or a line was missing at the
start of a copied video. If a 5.1 that starts late in a `.ts`, `.m2ts` or `.mts` video came out in stereo,
use **Analyze again** on its title (on Android, **Choose the video…** and pick the same file, then set its
tracks again), then compile the disc again.

### Fixed

* **A sound of a `.ts`, `.m2ts` or `.mts` video that starts late** (more than a second and a half into a
  video at the rate of a Blu-ray) has its channels and its rate read: a 5.1 was converted to stereo, and
  an AC-3 to copy stopped the compilation (`sample rate not set`). The analysis and the compilation read
  further into such a file (up to 100 MB or 100 seconds of it); a sound that starts later still is as
  before. A title analyzed by an earlier version keeps its stereo until **Analyze again** (on Android,
  until its video is chosen again), and an AC-3 that it copies asks for it.
* **PGS subtitles of a track that starts before the picture and the sound** of its `.ts`, `.m2ts` or `.mts`
  video, or a second or more before those of an `.mkv` video, showed late by as much. Their times are now
  counted on the clock of the clip, a screen already on at the first picture showing from it: compile such a
  disc again, after removing a time offset set on the track to make up for the delay.
* **Subtitles of a video copied without re-encoding whose picture comes after its sound**, or which was
  cut between two key pictures: a line already on screen at the first picture did not show. The subtitles
  of such a copy (PGS, text, DVD or DVB) now take that picture into account: a line already on screen
  there is shown from it, and the other lines keep their times (a screen of a PGS track that a negative
  time offset makes start before that picture is still left out, with a warning). Compile such a disc
  again.
* **An offset that takes screens of a copied PGS track out of the video warns of each of them, once**: a
  screen that the track shows again without drawing it anew was dropped without a word, and one that it
  sends again could be counted twice.
* **Keys pressed after an Undo had taken away the control in use in the panel of a title** (the offset box
  or a setting of a subtitle track removed or no longer burned, a list left with nothing to choose, the
  whole video) acted on the menu (**Delete** removed an element, **B** or **T** added one, the arrows moved
  it) or changed another subtitle track. The list of subtitle tracks, or the panel, now keeps them until a
  row is chosen or it is left. Other cases remain: when the Undo disables or hides another control that had
  the keys (**Force the copy** once the video is no longer copied, the sound list of an audio track no
  longer burned, **Remove** under the subtitle tracks), another control of the panel gets them, and
  **Delete** still removes the selected element of the menu; and when the track of the offset box is removed
  and the track then selected is burned, the box keeps the keys for that track.
* **The handles of a selected button no longer cover the button's number**, as they did on one that is small
  on screen, except on a button 15 pixels or less high or wide on screen, where a handle can still stand
  right on it.

Nothing was tried on a set-top player.

## 2.2.12 — 2026-12-31

A fix, that of 2.10.1: a chapter could open a picture away from the one that the chapter editor shows, the
arrows of the preview could skip a picture, and the end of a video whose picture starts after its sound was
out of reach. The project file keeps its schema (the analysis of a video has one more field, `end_ms`,
which earlier versions ignore) and the `.bdtemplate` file does not change. Compile a disc again for its
chapters.

### Fixed

* **A chapter could open a picture after the one that the chapter editor shows** (or before it). The time of a
  chapter is kept in whole milliseconds and can fall just after its picture (most often for the chapters taken
  from the video or found by **Detect**, at 23.976 and 29.97 pictures a second); and a disc can run at another
  rate than its video (24 on 23.976, 30 on 29.97, 25 on 23.976, 23.976 on 25), take one picture in two, or
  weave built fields. Each chapter of an encoded video is now on the picture of the disc that shows what the
  editor shows; where a change of rate leaves that picture out, on the next one. A copied video keeps its
  chapters on its key pictures, as before.
* **◀ and ▶ in the preview** could show the same picture twice and then skip one, from an instant about a
  millisecond after a picture. On a video of a variable frame rate, **▶** also showed the same picture press
  after press: it now goes to the next picture each time.
* **The end of a video whose picture starts after its sound** (MP4, and Matroska files written by
  mkvmerge): the chapter editor and the preview could not reach its last moments, as long as the delay,
  and compiling refused a chapter there. Use **Analyze again** on the title for the editor to reach them;
  compiling already does.

Nothing was tried on a set-top player.

## 2.2.11 — 2026-12-30

A fix, that of 2.9.3: a video whose picture starts after its sound (a television capture, an MKV or an
MP4) could lose and double pictures all along the film, and some of its chapters landed a picture away.
The project file and the `.bdtemplate` file do not change. Compile such a disc again.

### Fixed

* **A picture that starts about half a picture of the disc after its sound no longer drops and doubles
  pictures.** An MKV gives its times in whole milliseconds, so each picture was rounded one way or the other:
  an MKV at 29.97 pictures a second, 17 ms late, lost 44 pictures out of 120 and showed 44 twice (at
  23.976 and 21 ms, 28 out of 96). Deinterlaced videos, native 1080i and fields built from a 50 or 59.94
  video were hit too. Nothing was lost at 8 ms, or in an MP4. The disc now shows the same pictures as
  without the delay, after the wait for the first one.
* **Fields built from a 50 or 59.94 pictures a second video** (1080i): chapters came a picture early for
  some delays, and the end of the film could lose its last picture (59.94 pictures a second, 9 ms).
* **A delay of half a picture** could be counted a picture short (580 ms at 25 pictures a second), and the
  chapters then came a picture early.
* **A picture less than half a picture late**: a chapter detected in the video, or taken from its file,
  could open a picture late.
* **The chapter editor** shows a chapter at its own instant (on a video whose picture starts late, it could
  show the next picture), and **◀** and **▶** step from it by whole pictures.

Nothing was tried on a set-top player.

## 2.2.10 — 2026-12-30

A fix, that of 2.9.2: a new project was proposed in the folder of BDStyler, where it could not be saved. The project
file and the `.bdtemplate` file do not change.

### Fixed

* **Saving a new project** proposes your Documents folder, or the folder of the project you used last, instead
  of the folder of BDStyler: installed for all users, under `C:\Program Files`, it refused the file
  (“Permission denied”). Exporting a template did the same, and is proposed there too.
* **Every other file dialog** opens in a folder of yours instead of the folder of BDStyler: where you last
  chose a file of the same kind, beside the project, or else in Documents, Pictures, Videos or Music.
* **A folder that is gone** (an unplugged drive, a renamed folder) no longer makes a dialog open in the
  folder of BDStyler: **Save as** on such a project proposes it elsewhere.
* A project given by a relative path on the command line no longer has its disc folder and ISO image refused
  (“must be a full path”).

## 2.2.9 — 2026-12-29

A fix, that of 2.9.1: a video whose sound starts before its picture lost its last moment, and its chapters came early. The
project file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose sound starts before its picture** (a television capture in a `.ts`, for example) keeps the
  end of its picture, and its chapters fall on the pictures that the chapter editor shows: they came that much
  early, and the last moment of the film was missing. If you typed chapters later to make up for it, move them
  back. A copy without re-encoding of such an MP4 or MKV video no longer puts its chapters late by that much.
  Compile such a disc again.

## 2.2.8 — 2026-12-28

Fixes: PGS subtitles of a `.ts`, `.m2ts` or `.mts` video could show a few seconds early, a movie with many sound
and subtitle tracks failed after all its encoding, and console windows opened while a disc was compiled on
Windows. They are those of 2.8.2. The project file and the `.bdtemplate` file do not change.

### Fixed

* **PGS subtitles taken from a `.ts`, `.m2ts` or `.mts` video no longer show a few seconds early** when the
  first one comes in the first seconds of the video (since 1.1.1): compile such a disc again.
* **A movie with many sound and subtitle tracks now compiles.** Such a movie (7 sounds and 10 subtitles
  could be enough) failed after all its encoding, with `IndexError: index out of range` or a track said to
  be missing from its clip: the table of its streams (the PMT) runs over one transport packet, and
  the library that writes the disc (`bdmvkit` 0.8.0) read the first one only. BDStyler now reads it whole, and
  marks the DTS-HD tracks in it whatever its length. The **Diagnose a disc** check of such a clip reads it
  whole too. Such a disc has not been tried on a player.
* **No more than 32 sound tracks per title**, the most that a Blu-ray title holds, as for the subtitles: the
  checked tracks after the thirty-second are left out of the disc, with a warning before the compilation
  starts; the report of the analysis, and the track list of the title (on a computer as on Android), say
  which ones.
* **Many AC-3 sounds leave the picture less of the stream**: past 5.76 Mbit/s of them together (nine of
  640 kbit/s; a copied track counts for 640 whatever its rate), the peak rate of the picture is what their
  rates leave of a disc's stream, its packet headers counted (36.8 Mbit/s with twelve sounds of 640 kbit/s),
  instead of 40 Mbit/s, which could go over with them. A video copied without re-encoding that announces
  more is now re-encoded, unless the copy is forced.
* **No console window opens any more on Windows** while videos are analyzed and a disc is compiled:
  ffmpeg and ffprobe, those that the disc library starts too, run without a window of their own.
* **A compilation stopped with Ctrl+C in `bdstyler-cli` while a menu is encoded** is reported as
  cancelled, not as failed.

## 2.2.7 — 2026-12-28

Fixes: **Copy without re-encoding** wrote a video that its file says to turn sideways or upside down, and a menu
with music could end in silence, cut its music or repeat only a part of it. The project file and the
`.bdtemplate` file do not change.

### Fixed

* **A video that its file says to turn is no longer copied sideways or upside down.** A phone records a video
  held upright, or upside down, with pictures stored as the sensor sees them and a note in the file for players to
  turn them. **Copy without re-encoding** took those pictures as they are stored, onto a disc that has no such
  note, and said nothing: it now encodes such a video, which turns it, and says why. A forced copy stops the
  compilation with that reason before anything is written.
  Videos that are encoded were always turned. Compile again a disc with such a video.
* **A menu with music could end in silence, or cut the music**, when the header of its sound file tells a wrong
  length (some AAC or MP3 files, music taken from a video): a music that lasts five minutes or more by that
  header, on a disc without **Normalize the volume**, was given to the disc as it is. It is now written to the
  working folder first, and the menu lasts what the music plays. How many times a music is repeated still comes
  from that header, so a header that overstates the length can make a menu shorter than five minutes. Compile
  again a disc with such a music.
* **A menu music made of several sounds put end to end** (a chained Ogg or Opus file, FLAC files glued
  together) is now repeated whole: only a part of it was repeated, which could make a menu much shorter than
  five minutes. (Of a chained Ogg or Opus file whose parts differ in number of channels or sample rate, only
  the first part is used, as ffmpeg reads no further; a chained Opus file that ffmpeg gives no length for,
  such as a long one, is still refused.) Compile again a disc with such a music.

## 2.2.6 — 2026-12-28

Two fixes: **Copy without re-encoding** with **Force the copy (at your own risk)**, for videos coded as field
pictures, and a text that lost its no-break spaces when edited. The project file and the `.bdtemplate` file do
not change.

### Changed

* **A forced copy of field pictures whose times do not step by whole frames now stops the compilation**, and
  says around where: some Matroska files that ffmpeg made from such a recording (the discs that BDStyler wrote
  from them had broken picture times), or a damaged recording that lost the first field of a frame. Untick
  **Force the copy**, and the video is re-encoded.

### Fixed

* **A forced copy of a video coded as field pictures (PAFF) could play at twice its speed**, its sound at the
  right one: most such sources give ffmpeg one packet for each field, and BDStyler now puts the two fields of
  each frame back in one packet, as a disc has them. Not tried on a player. It is not what [issue
  41](https://github.com/pprriieeuurr/BDStyler/issues/41) reports on an Xbox One, as was first supposed:
  that copy was not forced.
* **A Matroska file that holds both fields of each frame in one block could not be force-copied**: it was
  refused at its first picture. It is now copied.
* **The warning of such a copy, and the reasons of a refusal, measured it field by field**: twice as many B
  pictures in a row as it has, and half a frame too much between two key pictures (20 ms at 25 frames a
  second, 17 ms at 29.97).
* **A no-break space in a text element** (as French typography writes it before a colon) became an ordinary
  space once the text was edited.

## 2.2.5 — 2026-12-27

Fixes of 2.6.1 and 2.6.0 that apply to this line. The project file and the `.bdtemplate` file do not change.

### Fixed

* **In the panel of a title** (a chapter's name or time, the language of a track, the offset of a subtitle
  track), what was being typed was dropped when the panel was filled again: an undo or a redo, the elements
  of a menu reordered or grouped, a menu added, the default button deleted. It now stays with its chapter or
  its track, even when the rows move, and it is dropped only if that is gone, if the track is no longer
  burned, or if the value itself has changed meanwhile.
* **It could be written to another chapter or track**: after an undo that removed a row above or gave a
  title its previous video back, what was typed on in a cell went to whatever had taken that row.
* **Keys typed on after an Undo had removed the track being typed in** acted on the menu: **Delete** removed
  an element, **B** or **T** added one. The list now keeps them until a cell is chosen.
* **Clicking another chapter or track while typing in a cell** jumped back to the row typed in: **Delete**
  then removed that chapter instead of the one clicked, and an offset went to the wrong subtitle track.
* **Tab from one chapter cell to the next** closed the cell that it had just opened.
* **The selection of the chapter and track lists goes with its chapter or track**: an undo, a redo or a
  new time that moved the rows left it on the same row, and **Delete** then acted on another chapter. A
  chapter that an undo takes away no longer leaves another one selected.
* **Saving, compiling, closing and opening another project now enter first what is still in a field**:
  Ctrl+S and the Save button wrote the project without it, and the window could close without asking.
* **A font family typed without Enter** was lost when the form of its element was taken down (a menu added,
  an element duplicated or added, the simulation), or replaced by an undo of another step.
* **A layer name typed without Enter** was lost when another menu came to the editor while the line stayed
  open: a menu added, a Redo that brings a menu back.
* **A field of a file could go on showing what an Undo had replaced**, when its text had been typed again,
  and choosing that file with **…** or removing it with **×** then did nothing.
* **An Undo could not be redone** when a layer name was being typed and the Undo made the list of layers
  again (an element added or brought to front, then undone): the name was written after it. It is now
  dropped instead.
* **A layer name being typed** was replaced by the name of its row when the Undo or the Redo button of the
  title bar changed that row (an element shown again, its former name given back): it is now kept.

## 2.2.4 — 2026-12-27

Fixes of 2.5.0, for the menus of a disc in Kodi and the room of a forced copy, and one of 2.6.0, for a
series of copies. The project file and the `.bdtemplate` file do not change.

### Fixed

* **Menus in Kodi.** Some menus of a disc that BDStyler wrote did not work in Kodi 21.3: a disc whose first
  menu had no music stayed behind the busy dialog. FFmpeg, which Kodi uses to read the clips, took the menu
  of a clip for an MP3 sound track and waited for it. The clips of the menus now declare it as data, which
  changes nothing else of the disc.
* **Buttons of a menu with music in Kodi.** They acted only after a minute or more. The AC-3 sound that
  BDStyler encodes started 5 ms before its pictures, as the encoder writes it, and libbluray, which Kodi
  reads discs with, drops the packet of sound that starts before them (the first 0.1 s): FFmpeg then read
  far ahead to make sense of what remained of it. Such a sound is now delayed by those few milliseconds.
* **Large pictures of menu buttons.** A button that showed a large picture, a photo for instance, or a very
  large button full of text could be missing in Kodi: its graphics were written in packets too long to
  announce their length, which libbluray drops, and which a set-top player may refuse too. They are now cut
  to fit.

  These corrections were checked with a copy of Kodi 21.3 on Windows on discs of the development version of
  2.5.0, not of this line; not tried on a set-top player, nor with Kodi on Android. The screen that a viewer
  reported with 2.4.0, a chapter page with the buttons of the main menu left on it, was not reproduced.
  **Compile the disc again** to have them: the project does not change.

* **The room of a forced copy.** A forced copy above 40 Mbit/s now counts at its own rate in the room that
  the disc takes. Except with **Fitted to the disc**, it counted at 40 at most, so a disc could be said to
  fit that did not.
* **A series of copies** no longer asks about a refused disc every two seconds when that disc was of another
  make than the one just burned (a rewritable disc holding data, for instance): it waits for the disc to
  leave the drive, then looks at the next one.

## 2.2.3 — 2026-12-26

Fixes of 2.4.1. The project file and the `.bdtemplate` file do not change.

### Fixed

What a field writes when its entry ends (Enter, or the field left): the values typed in the panel of
a title, the instant of a video thumbnail, the file of an image, the picture files of a button and
the background of a menu.

* **The application could close on Redo, without a word**, when a value typed without Enter was
  written while the step was redone. It did, for instance, with the picture or video file of a
  menu's background (a redo that changed that menu), the instant of a thumbnail or the file of an
  image or of a button's picture (a redo that removed another menu), and, in the panel of a title, a
  chapter's name or time, the language of a track or the offset of a subtitle (a redo that removed
  one of several elements selected in the menu). What no recovery copy held yet was lost.
* **On Undo, such a write left the typed value in the project**, where no Undo took it back, and the
  project could even be marked as saved. A value written while a step is undone or redone now comes
  after it, and is dropped if the step removed what it was typed for.
* **An undone value could come back.** The instant of a thumbnail, typed and entered, then undone
  with the field still selected, was written again when the field was left, and the redo was lost.
  The file of an image or of a button's picture, or the background of a menu, chosen with “…”, could
  come back too if its field was selected again before the Undo. The field of an image or of a
  button's picture also went on showing the undone file.
* **A value typed but not entered could go to another element or menu**, or end in an unexpected
  error, in the instant field and those file fields, when the selection changed while the field was
  still selected (an element duplicated or added from the toolbar, another menu opened). It now goes
  to the element or menu it was typed for, and is dropped if that one is gone.

## 2.2.2 — 2026-12-24

One fix of 2.3.0. The project file and the `.bdtemplate` file do not change.

### Fixed

* **A menu duplicated on Android is a copy of its own** (a fix of 2.3.0). A button that led to its
  own menu now leads to the copy, not to the original; the copy no longer becomes the main menu when
  the project named none; it follows the color variants of the template as its menu does; and a
  second copy gets the next number (**Menu (3)**) rather than the same name twice.

## 2.2.1 — 2026-12-24

Fixes of the editor, of the window and of the labels under videos. The project file and the `.bdtemplate`
file do not change.

### Fixed

* **A label under a video keeps its words** (a fix of 2.2.0). Where 2.2.0 draws one line of a label, it could
  lose words: a label that starts with a line break was not drawn (nor, by the Android application, one that
  starts with a space before a word too long for the line), a tab hid its end in the editor and on the disc, and
  a carriage return, a soft hyphen or the rounding of a width brought back two cut lines. It now shows its first
  line, and a byte order mark before a label no longer costs it its last letter. Letters chosen small enough to
  fit under the picture still wrapped onto two cut lines, as in 2.1: where the room under the picture is less
  than 1.6 times as high as the letters, the label now takes one line too. Above that, two lines are drawn as
  before: they can still be cut at the top and the bottom, losing accents or the tails of their letters, more
  with a tall font such as Segoe UI. Compile again a disc that has such buttons.
* **The grid shows through a clear background**. A plain background that lets the editor show through was
  weighed by its own color: a clear black one got white lines on the light canvas of the light theme, and a
  clear white one black lines on the dark canvas, which could not be seen. The color is now weighed as the
  editor shows it.
* **The list of menus stays where you scrolled it**. After a change of a setting of the disc or of the main
  menu, after its undo, or after another menu was deleted from the list, the list jumped back to the menu shown
  in the editor. It now scrolls only when another menu comes to the editor, or to keep the card of that menu in
  view when the cards move under it (the panel resized, a menu deleted above it).
* **The foot of the settings of "Compile disc" shows**. While a message about the disc folder or the image was
  among the settings, their last pixels could be hidden with no bar to reach them (with the fonts of Windows,
  the bottom of the "Draft mode" box): in a window as low as it goes, and at any height where a long path made
  the settings scroll sideways.

## 2.2.0 — 2026-12-24

**Before you install: 2.2.0 has no pop-up menu.** The release candidate
[2.2.0rc1](https://github.com/pprriieeuurr/BDStyler/releases/tag/v2.2.0rc1) had one; this release does not,
and the pop-up menu comes back in a later release. **Keep 2.2.0rc1 for the projects that have a pop-up menu,
and do not install 2.2.0 over it**: the installers and the packages replace it, while a portable version
replaces nothing (unzip it in a folder of its own; on a Mac, rename the application of the candidate before
you drag the new one to Applications). 2.2.0 opens a project of the candidate as long as no title has a
pop-up menu, and refuses one that has it, naming the title, rather than drop the menu the next time you save
it. A project saved by 2.2.0 does not open in 2.2.0rc1 (“created by a newer version”). The candidate was
made from 2.1.0, so it has none of the fixes of 2.1.1 to 2.1.3, and it receives no fix
([SECURITY](SECURITY.md#supported-versions)).

Three things: a button can **show a picture** ([issue
18](https://github.com/pprriieeuurr/BDStyler/issues/18)); a button that shows a title can **show a real
picture of it** ([issue 1](https://github.com/pprriieeuurr/BDStyler/issues/1)); and the **chapter menu of a
title can be made for it, in pages** ([issue 16](https://github.com/pprriieeuurr/BDStyler/issues/16)). A
project saved by 2.2.0 is a **schema 9** file, which no earlier version opens, whether it uses the new
things or not. This release is made on top of 2.1.3, so it includes the fixes of 2.1.1, 2.1.2 and 2.1.3,
which the release candidate 2.2.0rc1 did not have; what follows is what changes since 2.1.3. Four defects of
the menu editor that 2.1.3 has are corrected too (see **Fixed**): an element dragged right after a click was
not saved.

**Nothing of this release has been tried on a player or a burner, nor by hand on a Mac, a phone or a
tablet.** What was measured or run, on a Linux development machine, is told in the items below and in the
notes of the release: among it, a disc with a picture on a button, a button that shows a video and two pages
of a chapter menu was compiled and read back by the independent checks of `bdstyler-cli inspect`, which
found no problem. The **video thumbnails are experimental**, and so is the box of the chapter menu dialog
that puts such a picture on the buttons of the pages: the picture is burned into the background of the menu
and the area of the button is made transparent, which no player has shown. The pictures on buttons and the
pages of the chapter menus are not labeled experimental, but they are as untried: make a rewritable disc or
a folder first and try it on your player ([QUALIFICATION](docs/QUALIFICATION.md) has a sheet for each of the
three). The new texts in English, German, Spanish and Italian have not been reviewed by a native speaker.

### Added

* **A button can show a picture** ([issue 18](https://github.com/pprriieeuurr/BDStyler/issues/18)). In the
  **Appearance (3 states)** section of the **Style** tab, **Image for the three states** gives a button one
  picture (**…** chooses the file, **×** takes it off, and the field also takes a path typed or pasted), and
  **Scaling** says how it fills the button: **Fill (crop)**, the default, **Fit inside** or **Stretch**. The
  tab of each state (**Normal**, **Selected**, **Activated**) has an **Image** of its own, which that state
  shows instead of the shared one. A button is drawn, from back to front, with the background color of the
  state (the plate behind the picture), the picture (it fills the whole button, the border included, and is
  cut to the rounded corners), the border and the label. Each choice, change or removal is one step for
  **Ctrl+Z**. A picture that is missing when the disc is made, or that cannot be read, leaves the plain box
  in that state (background, border and label), and a state whose own picture fails does not borrow the
  shared one: the **Compile disc** dialog says so, naming the menu, the button and the file, before anything
  is encoded, and the disc is still made. The buttons of a menu share 254 colors, with no dithering: flat
  colors are kept, and a photograph is reduced to the colors left, so it can show bands where it fades.
  Above 16,384 different colors in the pictures of a menu, BDStyler first gathers the colors in groups, so
  that the choice no longer grows with their number: for twelve photographic buttons of 620 × 110 pixels,
  about forty seconds became about 2.5, with a mean difference of 4.0 levels out of 255 against 4.4 for the
  full choice (and 52 levels for the worst pixel against 33). A menu of 16,384 colors or fewer is written as
  it always was. The pictures weigh in the stream of the menu: 1.1 MB for those twelve buttons, with a
  different photograph for each state, against 0.14 MB for plain boxes.
* **A button that shows a title shows a real picture of it (experimental)** ([issue
  1](https://github.com/pprriieeuurr/BDStyler/issues/1)). A button with a **Source title** and a **Time** in
  the **Video thumbnail** section of the **Properties** tab (**Choose on the picture…** picks the instant on
  the video) showed a play sign; it now shows the picture of the video at that time, in the editor, in the
  pictures of the menus in the panel on the left, and on the disc. The picture takes the top 62 % of what is
  inside the button, fills that area (what overflows is cut), follows the rounded corners, and leaves the
  label under it, in letters that fit the room that is left: when one line of the letters of the button is
  higher than that (a new button is 90 pixels high, which leaves 27 pixels for letters of 40), they are
  drawn smaller, 22 pixels there, so that a label of one line is not cut (a label too long for one line of
  these letters shows its first line only); the size of the button's font is not changed. The time is snapped
  to a picture of the video: 20 s in a video of 23.976 pictures a second is the picture at 20.020 s. On the
  disc, the picture is part of the **background** of the menu, and the
  area of the button is made transparent, in whole pixels, in the three pictures of the button (normal,
  selected, activated), so that the background shows through; the border is drawn over it, and the highlight
  is the border. So the page of buttons stays small: about 0.15 MB of interactive data for a page of twelve
  buttons of 620 × 110 pixels with a label on each (measured; 66 KB without the labels), against 2.3 to 2.5
  MB if the frames sat inside the objects of the buttons. The picture is compressed with the menu and its
  colors are slightly off, more with an HD video that carries no color tags, which ffmpeg reads as BT.601
  (19 levels off on flat bars, more for saturated colors); an HDR video is not tone-mapped. When a picture
  cannot be had (the video is missing, not analyzed yet or without a picture, ffmpeg is missing or fails,
  the button is too small, or a file does not answer in 30 seconds, after which the other thumbnails of that
  file are not tried), the button keeps its play sign, the checks and the log say why, and the compilation
  goes on. A time at or after the end of the title gives the last picture, with a warning. The compilation
  starts with a step, **Extracting the thumbnails…**, that **Cancel** stops before anything is written, and
  its log says, for instance, “Video thumbnails: 3 extracted, 1 kept with the play sign.”.
  `bdstyler-cli compile` takes the pictures before it draws the menus and tells its progress on the error
  output (a line for each 5 percent), **Ctrl+C** stops it (exit code 130, nothing written), and
  `bdstyler-cli validate` says what would keep a play sign without running ffmpeg; there is no new option. A
  compilation that is refused afterwards has already paid for the extraction.
* **The chapter menu of a title, made in pages** ([issue
  16](https://github.com/pprriieeuurr/BDStyler/issues/16)). **Generate the chapter menu…** (under the
  chapters in the **Title** tab, in the right-click menu of a title in the panel on the left, in the command
  search and, on a Mac, in the **Titles** menu of the menu bar) makes the menus that a title with many
  chapters needs. The dialog asks the number of **Columns** (1 to 5, 3 to start from) and **Rows** (1 to 4,
  2), the menu that **Back** leads to (the main menu to start from) and, as an experiment, whether each
  button shows a picture of the video (a box, unchecked), tells how many pages and buttons result and warns
  above 12 buttons on a page (“the largest number tried on a player is 12; beyond that nothing is
  guaranteed”). A page is a menu of its own, named “Page 1 — *Title*”, “Page 2 — *Title*”…, with a button
  for each chapter (its name, cut with “…” if it is long, or “Chapter *n*”) and, under them, **Previous**
  (from page 2), **Back** and **Next** (up to the last page); when the first chapter starts after 0 s, the
  first page also has a **From the start** button, since the disc adds a chapter at 0 s. The command needs a
  video with at least two chapters and a project that has a menu. The pages are added after your last menu,
  in one undo step, with the background, the button style (pictures included) and the font of the main menu,
  copied; **the music is not copied**, since each page is a clip of its own. Only the first page opens in a
  tab; the others are in the panel on the left. **Nothing leads to the first page yet**: place a **Go to a
  menu** button toward it (the status bar names the page).
* **Update the chapter menu.** When the chapters change, the same command reads **Update the chapter menu**
  (no dialog, one undo step): it brings up to date the buttons that BDStyler made (a button on one of its
  pages whose only action plays a chapter of the title, or goes to the page before or after, counts as made
  by it even if you made it), adds or removes pages at the end, and leaves the rest alone: **Back**,
  decorations, texts, backgrounds, music, guides, your own buttons and the names of the pages that stay. A
  label that is the name of its chapter is up to date; one that you wrote is written again. A second update
  changes nothing. The number of columns and rows cannot change when you update: delete the pages and
  generate them again. A page that you deleted is not put back in its place: an update shares its chapters
  among the pages that stay and a page made at the end. A new warning of the checks, “the chapters of
  “*title*” have changed since the chapter menu was made”, appears in `validate` and in the compilation when
  the pages are out of date; it never stops a compilation. A template made from a project keeps its pages
  (its titles become slots: update them once a video is in each slot).
* **What the chapter menu does not do.** It adds no button toward the first page; it has no choice of style
  (the pages take the look of the main menu); the buttons of yours that led to a page that an update removes
  lead nowhere (the checks say so); deleting a title leaves its pages with buttons that lead nowhere, and
  removing chapters leaves buttons for chapters that are gone until you update, which needs two chapters at
  least (these are errors of the checks); and it does not fill a template whose chapter menu has room for
  fewer chapters than the video has (the **Chapters** menu of the Movie template has six chapter buttons,
  that of Movie and extras four and the songs menu of Concert ten: the others get none until you run the
  command, which adds pages and leaves that menu alone). The command line has no command for it, and
  BDStyler sets no limit on the number of pages.
* **On Android.** The editor of a button has **Picture of the three states**, **Scaling** and **Picture of
  this state**, the pictures are in the list of the missing files and are found again with the others, and
  **Give this look to the buttons** carries them; the preview draws the picture when it can and the plain
  box otherwise. The editor keeps the play sign on a thumbnail, and the compilation takes the pictures with
  the ffmpeg of the application. The **Titles** tab has **Generate the chapter menu** and **Update the
  chapter menu**, with a grid of 3 columns by 2 rows, **Back** to the main menu, the look of the main menu,
  no picture of the video and no screen of options. None of it has run on a phone or a tablet: the Kotlin
  code was type-checked, not built or run, on the development machine; the APK is built by the continuous
  integration.
* **Pictures of buttons in templates.** A template made with **Save as template** keeps the pictures of the
  buttons, in its `assets` (once, when several buttons use the same file), and the window lists them with
  the pictures of the menus, with a box to keep each as a link to its file, as for the others. The links
  stay beside the templates, never in the `.bdtemplate`.
* **Three sheets for the qualification disc** ([QUALIFICATION](docs/QUALIFICATION.md)):
  `tools/make_qualification_disc.py --image-buttons` (sheet S, pictures on buttons), `--thumbnails` (sheet
  T, frames of a video on buttons) and `--chapter-menus` (sheet U, the menu of chapters made by the
  generator, two pages). The software checks of each fail on a disc made without its option, and every row
  says **not tried on a player yet**.

### Changed

* **A button that shows a title shows its picture.** A project of 2.1.3 with a **Source title** on a button
  had a play sign there; in 2.2.0 the button shows the picture of the video, and the disc, compiled again,
  has it: the menu of that disc is not the one that 2.1.3 made. The label of the button is drawn smaller where
  one line of its letters does not fit under the picture (22 pixels instead of 40 on a button 90 pixels high).
  A video that cannot be read keeps the play sign, as before, with the label drawn smaller in the same way
  under it. Also, a button with a source title and a border of more than 4 pixels in one of its states now
  places its picture, play sign and label for the widest of its borders in all its states: a state with a
  thinner border has them a little further in (the default borders, 2, 4 and 4, do not move).
* **The panel of menus on the left draws less.** It keeps the picture of each menu and draws it again only
  when that menu, the width of the panel or the video pictures it shows change; each rebuild of the list
  drew them all again. With the change that opens only the first page of a chapter menu in a tab, making 19
  or 20 pages together took 0.6 s instead of 5.7 s on the development machine (20 drawings and 2 tabs
  instead of 378 drawings and 19 tabs).
* **The window keeps the pictures it has read in a cache bounded in bytes**: at most 64 pictures and 256
  MiB, the least recently used going first. 2.1.3 emptied the whole cache when it reached 64 pictures.
* **The guides tell the three things.** The chapters of the user guide on videos and titles, menus, buttons,
  making the disc and Android are written for them in English, French, German, Spanish and Italian (each
  language checked against the English pages by an independent reader), and so are, in English, the advanced
  guide (menus in depth, templates, files and settings, the command line, compatibility and limits,
  Android), the references of the checks, of the commands and of the project file, and the qualification
  document.

### Fixed

* **A picture whose path holds a null character no longer stops the drawing of a menu.** Only a project file
  edited by hand can hold such a path. In 2.1.3 and before, drawing a menu with an image of that path
  stopped with an error (`ValueError: stat: embedded null character in path`); the picture is now treated as
  a file that is missing.
* **A drag that follows a click moves the elements, and the move is saved.** In 2.1.3, elements dragged right
  after a click (the second press of a double click, as the system sees it) moved on the screen and saved
  nothing: they were back where they had been at the next change, and the disc was made with them there. The
  drag now moves them as any drag does, takes a guide lying over an element rather than the element, and no
  longer opens a hidden pane on the right under the mouse: a double click now opens the properties when the
  button is let go. Two quick **Ctrl**+clicks on an element are two clicks, one that adds it to the selection
  and one that takes it out, instead of leaving nothing selected.
* **A selection can be drawn, and the canvas panned, right after a click.** In 2.1.3, a selection drawn right
  after a click on an empty spot selected nothing, and a drag with the middle button right after a middle
  click did not pan the canvas. Both now do what they do after a pause. A quick second middle click on an
  element no longer opens its properties.
* **A click on a guide leaves it where it is.** In 2.1.3, it could move the guide, by a pixel or a few or onto
  the grid, and added a step to **Undo**: the pixel of the screen under the mouse is often not the pixel of
  the menu where the guide is. It could even remove a guide lying on the edge of the menu. A guide now stays
  where it is until the mouse moves.
* **F5 pressed during a drag gives the drag up**, as **Esc** does. In 2.1.3, the drag was saved when the
  button was let go, while the menu was being simulated, at a place that was not shown.

### Compatibility

The project file is at **schema 9**, whatever the project uses, and so is the `.bdtemplate` file. The new
fields (the picture of a button and its scaling, the mark of the pages of a chapter menu) are optional, and
a project or a template of 2.1.3 or of an earlier version opens as before. A project saved by 2.2.0 opens in
no earlier version: 2.1.3 and the versions before it refuse it, each naming the schema that it understands
(2.1.3: “This project was created by a newer version of BDStyler (schema 9; this version understands up to
schema 7).”), and so does 2.2.0rc1, which says “up to schema 8”; a template of 2.2.0 is refused in the same
way (“This template was created by a newer version of BDStyler.”). Keep a copy of the projects that you
still want to open there. A project of the release candidate 2.2.0rc1 opens in 2.2.0 as long as no title has
a pop-up menu, and is then saved at schema 9; when a title has one, 2.2.0 refuses the project and says which
title: “This project was saved by version 2.2.0rc1 of BDStyler: its title “*title*” has a pop-up menu, which
this version does not have and would lose if it saved the project again. Open it with 2.2.0rc1.” The
templates of the candidate open, and a template edited by hand to hold a pop-up menu is refused in the same
way.

A project that uses none of the new things writes the same disc as 2.1.3. Each of the three changes was
compared with the code just before it, by a check that shows a change of one pixel: for the pictures, both
renderers (the one of the window and the one of the phone), every built-in template and custom menus (radii,
borders, labels, three states, 1080 and 720), 90 projects and 4,604 files gave the same bytes; for the
thumbnails, a project without any writes the same menus, the same plan and the same disc files (the same
check, also on the phone renderer), and where the pictures are all unavailable, only the labels drawn smaller
and the borders of more than 4 pixels change the menus; for the chapter menus, the
grid code that moved out of the templates left every built-in template identical (160 projects and 6,844
files, 1080 and 720, both renderers). And, on the development machine, six projects made from built-in
templates and one to three copies of a video of two seconds, compiled by 2.1.3 and by this release, gave the
same files, byte for byte (draft encoding for four of them, the full encoding for two). The differences are
the ones told above: a button that shows a title shows its picture, its label smaller where it did not fit,
and a border of more than 4 pixels can move what is on that button. Installed over 2.1.3 or an earlier
version, 2.2.0 replaces it and keeps its preferences, its journal, its recovery copies and its templates. The
version code of the APK, 20200, is that of 2.2.0rc1 and is above that of 2.1.3 (20103).

## 2.2.0rc1 — 2026-12-22

**A title can have a pop-up menu** ([issue 13](https://github.com/pprriieeuurr/BDStyler/issues/13)): the menu
that the **Pop-up** key of the remote shows over the movie, which goes on behind it, to change the sound or
the subtitles, to reach a chapter or to go back to the main menu. It is **experimental**. A project saved by
this version **no longer opens in 2.1 or in any earlier version**, whether it has a pop-up menu or not (see
Compatibility). **Not tried when it was released**: **no player had shown such a menu** — it had been read back by
BDStyler's own judges and played in VLC; one player has shown it since (see Known limits) —, what is new in the
Android application has not been run on a device, and the new texts in English, German, Spanish and Italian have
not been reviewed by a native speaker.

### Added

* **The pop-up menu of a title** (experimental). **Create the pop-up menu**, in the **Title** tab or with a
  right click on a title, makes it from the tracks and the chapters that the title has: a row of buttons for
  the sound tracks, one for the subtitles (**None** first), one for the chapters, then **Main menu** and
  **Close**, on a dark, translucent bar at the bottom of the picture. It then opens in the editor like any
  menu: its texts, images, shapes and buttons, their three states, the navigation, the colors. **Make the
  pop-up menu again** starts from the title once more, **Remove the pop-up menu** takes it away; each is one
  undo step.
* **What its buttons do**: a sound track or subtitles change at once in the movie that is playing, and the
  disc remembers the choice for the titles that follow, as it does for one made in an ordinary menu; a chapter
  of the same movie is reached without starting it again; an action that leads elsewhere leaves the movie.
  **Every button closes the menu**, and one without an action does only that.
* **The simulation has the Pop-up key**: `P` shows the pop-up menu of the movie that is playing, and closes
  it. Started from a pop-up menu, the simulation begins with its movie, the menu open.
* **On the disc**, the menu is in a small clip of its own (about 60 kB for the menu of 7 buttons that BDStyler
  makes, 350 kB for one of 68), which the player reads before the movie starts. The movie itself is not
  touched: a video that is copied stays the copy that it is. It works on a 1080 disc and on a 720p one, and
  the disc gauge counts it. A project without a pop-up menu gives the disc that 2.1.0 makes.
* **The checks** stop on buttons of a pop-up menu that overlap, which the format does not allow. They warn
  about a menu that will not be on the disc (no visible button), a background or a music that it cannot have,
  a track that the title does not have, a button of less than 8 pixels, buttons so close that what is drawn
  between them cannot be on the disc, and a copied video that does not have the size of the menu. Each
  message says whose pop-up menu it is about.
* **Diagnose a disc** names the movies that have such a menu and, when the disc is compared with its project,
  reads the menus back: whether they are where a player looks for them, their pictures, and what each of their
  buttons does in every playlist of the movie.
* **Android**: the project editor, on a phone and on a tablet, makes, changes and removes the pop-up menu of a
  title. It has no simulation, as before.
* **The qualification disc has a variant for it**, `--popup`, with a checklist of its own (section S of
  [QUALIFICATION](docs/QUALIFICATION.md) then, W since 2.4.0).

### Changed

* **The messages of the checks** call an element that has no name by what it shows — the label of a button,
  the first line of a text, the file of an image —, as the lists of the window do, instead of “Button” or
  “TextElement”; the names that they list are quoted as the language of the interface does.

### Known limits

* **The buttons of the chapters of a pop-up menu only close the menu on a set-top player**: found on
  2026-12-23 on a Panasonic DP-UB150, where the rest of the menu works, and corrected after this release
  candidate. The same player reached the chapters with the corrected ones on 2026-12-25 (VLC goes to the
  chapter in both cases).
* A pop-up menu has one page and no time-out, does not show which track is playing, and does not follow its
  title when the tracks or the chapters change. All that it shows shares 254 colors: a photograph in it loses
  some of its shades.
* On a remote that has **one key for both menus** (TOP MENU / POP-UP MENU), that key opens the pop-up menu
  during a movie that has one: the main menu is then reached through the **Main menu** button. A menu that you
  draw yourself needs one.
* The LG BD350 plays the first track that is listed, whatever number a disc asks for before a movie starts;
  whether it follows the number that a pop-up menu asks for during the movie is not known.
* A movie copied in another picture size than the one of the disc (1440×1080) has not been tried with a pop-up
  menu; the checks say so.

### Compatibility

Projects and templates are at **schema 8**: every version before 2.2.0, 2.1.0 included, refuses them (“more
recent”), since it would drop the pop-up menus when it saved them again. A project or a template of any
earlier version opens in this one and looks the same. A template of yours keeps no pop-up menu: its buttons
are the tracks and the chapters of a video that the template does not have.

## 2.1.18 — 2026-12-31

Two fixes, those of 2.10.6, for the subtitles of a video whose sound starts before its picture. The
project file and the `.bdtemplate` file do not change. Compile such a disc again if a line was missing at
the end of its film. For a line missing at the start of a copied one, reduce the track's negative time
offset: the compilation now says what it takes there.

### Fixed

* **The last subtitle lines of a video whose sound starts before its picture could be missing.** The disc
  holds the first picture until it comes, so its film lasts that much longer than the picture, but the
  subtitles that BDStyler draws (from a text, or from the pictures of a DVD or a TV recording) were cut at
  the length of the picture: a line of the last moments, as long as the sound's lead, was missing or cut
  short, and one that a time offset moved there was reported as pushed out of the video. A television
  capture in a `.ts` could show it, and so could an `.mp4` or a `.vob`; an `.mkv` written by ffmpeg did not.
* **A negative time offset could take a line of a text, DVD or DVB track before the first picture of a
  video copied without re-encoding without a word**, when that picture comes after the sound. The
  compilation now warns of it, as it does for a PGS track copied from the video.

Nothing was tried on a set-top player.

## 2.1.17 — 2026-12-31

A fix, that of 2.10.4: a video whose file carries a very long title could not be put on a disc. The project
file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose file has a title of more than 255 bytes could not be compiled** (255 plain letters, or about
  85 characters of Japanese or Chinese). ffmpeg wrote that title into each clip as its name and refused one
  this long (“Too long service or provider name”): the copy of the video failed, then its encoding, and no
  disc was made. Each clip now has a name of its own.

Nothing was tried on a set-top player.

## 2.1.16 — 2026-12-31

Fixes, those of 2.10.3: PGS subtitles shown late, the first line of a copied video missing when its
picture comes after its sound, a sound that starts late in a transport stream converted to stereo or
stopping the compilation, keys pressed after an Undo editing the menu or another subtitle track (not all
of them: see below), and the handles of a button hiding its number. The project file and the `.bdtemplate`
file do not change. Compile a disc again if its PGS subtitles showed late, or a line was missing at the
start of a copied video. If a 5.1 that starts late in a `.ts`, `.m2ts` or `.mts` video came out in stereo,
use **Analyze again** on its title (on Android, **Choose the video…** and pick the same file, then set its
tracks again), then compile the disc again.

### Fixed

* **A sound of a `.ts`, `.m2ts` or `.mts` video that starts late** (more than a second and a half into a
  video at the rate of a Blu-ray) has its channels and its rate read: a 5.1 was converted to stereo, and
  an AC-3 to copy stopped the compilation (`sample rate not set`). The analysis and the compilation read
  further into such a file (up to 100 MB or 100 seconds of it); a sound that starts later still is as
  before. A title analyzed by an earlier version keeps its stereo until **Analyze again** (on Android,
  until its video is chosen again), and an AC-3 that it copies asks for it.
* **PGS subtitles of a track that starts before the picture and the sound** of its `.ts`, `.m2ts` or `.mts`
  video, or a second or more before those of an `.mkv` video, showed late by as much. Their times are now
  counted on the clock of the clip, a screen already on at the first picture showing from it: compile such a
  disc again, after removing a time offset set on the track to make up for the delay.
* **Subtitles of a video copied without re-encoding whose picture comes after its sound**, or which was
  cut between two key pictures: a line already on screen at the first picture did not show. The subtitles
  of such a copy (PGS, text, DVD or DVB) now take that picture into account: a line already on screen
  there is shown from it, and the other lines keep their times (a screen of a PGS track that a negative
  time offset makes start before that picture is still left out, with a warning). Compile such a disc
  again.
* **An offset that takes screens of a copied PGS track out of the video warns of each of them, once**: a
  screen that the track shows again without drawing it anew was dropped without a word, and one that it
  sends again could be counted twice.
* **Keys pressed after an Undo had taken away the control in use in the panel of a title** (the offset box
  or a setting of a subtitle track removed or no longer burned, a list left with nothing to choose, the
  whole video) acted on the menu (**Delete** removed an element, **B** or **T** added one, the arrows moved
  it) or changed another subtitle track. The list of subtitle tracks, or the panel, now keeps them until a
  row is chosen or it is left. Other cases remain: when the Undo disables or hides another control that had
  the keys (**Force the copy** once the video is no longer copied, the sound list of an audio track no
  longer burned, **Remove** under the subtitle tracks), another control of the panel gets them, and
  **Delete** still removes the selected element of the menu; and when the track of the offset box is removed
  and the track then selected is burned, the box keeps the keys for that track.
* **The handles of a selected button no longer cover the button's number**, as they did on one that is small
  on screen, except on a button 15 pixels or less high or wide on screen, where a handle can still stand
  right on it.

Nothing was tried on a set-top player.

## 2.1.15 — 2026-12-31

A fix, that of 2.10.1: a chapter could open a picture away from the one that the chapter editor shows, the
arrows of the preview could skip a picture, and the end of a video whose picture starts after its sound was
out of reach. The project file keeps its schema (the analysis of a video has one more field, `end_ms`,
which earlier versions ignore) and the `.bdtemplate` file does not change. Compile a disc again for its
chapters.

### Fixed

* **A chapter could open a picture after the one that the chapter editor shows** (or before it). The time of a
  chapter is kept in whole milliseconds and can fall just after its picture (most often for the chapters taken
  from the video or found by **Detect**, at 23.976 and 29.97 pictures a second); and a disc can run at another
  rate than its video (24 on 23.976, 30 on 29.97, 25 on 23.976, 23.976 on 25), take one picture in two, or
  weave built fields. Each chapter of an encoded video is now on the picture of the disc that shows what the
  editor shows; where a change of rate leaves that picture out, on the next one. A copied video keeps its
  chapters on its key pictures, as before.
* **◀ and ▶ in the preview** could show the same picture twice and then skip one, from an instant about a
  millisecond after a picture. On a video of a variable frame rate, **▶** also showed the same picture press
  after press: it now goes to the next picture each time.
* **The end of a video whose picture starts after its sound** (MP4, and Matroska files written by
  mkvmerge): the chapter editor and the preview could not reach its last moments, as long as the delay,
  and compiling refused a chapter there. Use **Analyze again** on the title for the editor to reach them;
  compiling already does.

Nothing was tried on a set-top player.

## 2.1.14 — 2026-12-30

A fix, that of 2.9.3: a video whose picture starts after its sound (a television capture, an MKV or an
MP4) could lose and double pictures all along the film, and some of its chapters landed a picture away.
The project file and the `.bdtemplate` file do not change. Compile such a disc again.

### Fixed

* **A picture that starts about half a picture of the disc after its sound no longer drops and doubles
  pictures.** An MKV gives its times in whole milliseconds, so each picture was rounded one way or the other:
  an MKV at 29.97 pictures a second, 17 ms late, lost 44 pictures out of 120 and showed 44 twice (at
  23.976 and 21 ms, 28 out of 96). Deinterlaced videos, native 1080i and fields built from a 50 or 59.94
  video were hit too. Nothing was lost at 8 ms, or in an MP4. The disc now shows the same pictures as
  without the delay, after the wait for the first one.
* **Fields built from a 50 or 59.94 pictures a second video** (1080i): chapters came a picture early for
  some delays, and the end of the film could lose its last picture (59.94 pictures a second, 9 ms).
* **A delay of half a picture** could be counted a picture short (580 ms at 25 pictures a second), and the
  chapters then came a picture early.
* **A picture less than half a picture late**: a chapter detected in the video, or taken from its file,
  could open a picture late.
* **The chapter editor** shows a chapter at its own instant (on a video whose picture starts late, it could
  show the next picture), and **◀** and **▶** step from it by whole pictures.

Nothing was tried on a set-top player.

## 2.1.13 — 2026-12-30

A fix, that of 2.9.2: a new project was proposed in the folder of BDStyler, where it could not be saved. The project
file and the `.bdtemplate` file do not change.

### Fixed

* **Saving a new project** proposes your Documents folder, or the folder of the project you used last, instead
  of the folder of BDStyler: installed for all users, under `C:\Program Files`, it refused the file
  (“Permission denied”). Exporting a template did the same, and is proposed there too.
* **Every other file dialog** opens in a folder of yours instead of the folder of BDStyler: where you last
  chose a file of the same kind, beside the project, or else in Documents, Pictures, Videos or Music.
* **A folder that is gone** (an unplugged drive, a renamed folder) no longer makes a dialog open in the
  folder of BDStyler: **Save as** on such a project proposes it elsewhere.
* A project given by a relative path on the command line no longer has its disc folder and ISO image refused
  (“must be a full path”).

## 2.1.12 — 2026-12-29

A fix, that of 2.9.1: a video whose sound starts before its picture lost its last moment, and its chapters came early. The
project file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose sound starts before its picture** (a television capture in a `.ts`, for example) keeps the
  end of its picture, and its chapters fall on the pictures that the chapter editor shows: they came that much
  early, and the last moment of the film was missing. If you typed chapters later to make up for it, move them
  back. A copy without re-encoding of such an MP4 or MKV video no longer puts its chapters late by that much.
  Compile such a disc again.

## 2.1.11 — 2026-12-28

Fixes: PGS subtitles of a `.ts`, `.m2ts` or `.mts` video could show a few seconds early, a movie with many sound
and subtitle tracks failed after all its encoding, and console windows opened while a disc was compiled on
Windows. They are those of 2.8.2. The project file and the `.bdtemplate` file do not change.

### Fixed

* **PGS subtitles taken from a `.ts`, `.m2ts` or `.mts` video no longer show a few seconds early** when the
  first one comes in the first seconds of the video (since 1.1.1): compile such a disc again.
* **A movie with many sound and subtitle tracks now compiles.** Such a movie (7 sounds and 10 subtitles
  could be enough) failed after all its encoding, with `IndexError: index out of range` or a track said to
  be missing from its clip: the table of its streams (the PMT) runs over one transport packet, and
  the library that writes the disc (`bdmvkit` 0.8.0) read the first one only. BDStyler now reads it whole, and
  marks the DTS-HD tracks in it whatever its length. The **Diagnose a disc** check of such a clip reads it
  whole too. Such a disc has not been tried on a player.
* **No more than 32 sound tracks per title**, the most that a Blu-ray title holds, as for the subtitles: the
  checked tracks after the thirty-second are left out of the disc, with a warning before the compilation
  starts; the report of the analysis, and the track list of the title (on a computer as on Android), say
  which ones.
* **Many AC-3 sounds leave the picture less of the stream**: past 5.76 Mbit/s of them together (nine of
  640 kbit/s; a copied track counts for 640 whatever its rate), the peak rate of the picture is what their
  rates leave of a disc's stream, its packet headers counted (36.8 Mbit/s with twelve sounds of 640 kbit/s),
  instead of 40 Mbit/s, which could go over with them. A video copied without re-encoding that announces
  more is now re-encoded, unless the copy is forced.
* **No console window opens any more on Windows** while videos are analyzed and a disc is compiled:
  ffmpeg and ffprobe, those that the disc library starts too, run without a window of their own.
* **A compilation stopped with Ctrl+C in `bdstyler-cli` while a menu is encoded** is reported as
  cancelled, not as failed.

## 2.1.10 — 2026-12-28

Fixes: **Copy without re-encoding** wrote a video that its file says to turn sideways or upside down, and a menu
with music could end in silence, cut its music or repeat only a part of it. The project file and the
`.bdtemplate` file do not change.

### Fixed

* **A video that its file says to turn is no longer copied sideways or upside down.** A phone records a video
  held upright, or upside down, with pictures stored as the sensor sees them and a note in the file for players to
  turn them. **Copy without re-encoding** took those pictures as they are stored, onto a disc that has no such
  note, and said nothing: it now encodes such a video, which turns it, and says why. A forced copy stops the
  compilation with that reason before anything is written.
  Videos that are encoded were always turned. Compile again a disc with such a video.
* **A menu with music could end in silence, or cut the music**, when the header of its sound file tells a wrong
  length (some AAC or MP3 files, music taken from a video): a music that lasts five minutes or more by that
  header, on a disc without **Normalize the volume**, was given to the disc as it is. It is now written to the
  working folder first, and the menu lasts what the music plays. How many times a music is repeated still comes
  from that header, so a header that overstates the length can make a menu shorter than five minutes. Compile
  again a disc with such a music.
* **A menu music made of several sounds put end to end** (a chained Ogg or Opus file, FLAC files glued
  together) is now repeated whole: only a part of it was repeated, which could make a menu much shorter than
  five minutes. (Of a chained Ogg or Opus file whose parts differ in number of channels or sample rate, only
  the first part is used, as ffmpeg reads no further; a chained Opus file that ffmpeg gives no length for,
  such as a long one, is still refused.) Compile again a disc with such a music.

## 2.1.9 — 2026-12-28

Two fixes: **Copy without re-encoding** with **Force the copy (at your own risk)**, for videos coded as field
pictures, and a text that lost its no-break spaces when edited. The project file and the `.bdtemplate` file do
not change.

### Changed

* **A forced copy of field pictures whose times do not step by whole frames now stops the compilation**, and
  says around where: some Matroska files that ffmpeg made from such a recording (the discs that BDStyler wrote
  from them had broken picture times), or a damaged recording that lost the first field of a frame. Untick
  **Force the copy**, and the video is re-encoded.

### Fixed

* **A forced copy of a video coded as field pictures (PAFF) could play at twice its speed**, its sound at the
  right one: most such sources give ffmpeg one packet for each field, and BDStyler now puts the two fields of
  each frame back in one packet, as a disc has them. Not tried on a player. It is not what [issue
  41](https://github.com/pprriieeuurr/BDStyler/issues/41) reports on an Xbox One, as was first supposed:
  that copy was not forced.
* **A Matroska file that holds both fields of each frame in one block could not be force-copied**: it was
  refused at its first picture. It is now copied.
* **The warning of such a copy, and the reasons of a refusal, measured it field by field**: twice as many B
  pictures in a row as it has, and half a frame too much between two key pictures (20 ms at 25 frames a
  second, 17 ms at 29.97).
* **A no-break space in a text element** (as French typography writes it before a colon) became an ordinary
  space once the text was edited.

## 2.1.8 — 2026-12-27

Fixes of 2.6.1 and 2.6.0 that apply to this line. The project file and the `.bdtemplate` file do not change.

### Fixed

* **In the panel of a title** (a chapter's name or time, the language of a track, the offset of a subtitle
  track), what was being typed was dropped when the panel was filled again: an undo or a redo, the elements
  of a menu reordered or grouped, a menu added, the default button deleted. It now stays with its chapter or
  its track, even when the rows move, and it is dropped only if that is gone, if the track is no longer
  burned, or if the value itself has changed meanwhile.
* **It could be written to another chapter or track**: after an undo that removed a row above or gave a
  title its previous video back, what was typed on in a cell went to whatever had taken that row.
* **Keys typed on after an Undo had removed the track being typed in** acted on the menu: **Delete** removed
  an element, **B** or **T** added one. The list now keeps them until a cell is chosen.
* **Clicking another chapter or track while typing in a cell** jumped back to the row typed in: **Delete**
  then removed that chapter instead of the one clicked, and an offset went to the wrong subtitle track.
* **Tab from one chapter cell to the next** closed the cell that it had just opened.
* **The selection of the chapter and track lists goes with its chapter or track**: an undo, a redo or a
  new time that moved the rows left it on the same row, and **Delete** then acted on another chapter. A
  chapter that an undo takes away no longer leaves another one selected.
* **Saving, compiling, closing and opening another project now enter first what is still in a field**:
  Ctrl+S and the Save button wrote the project without it, and the window could close without asking.
* **A font family typed without Enter** was lost when the form of its element was taken down (a menu added,
  an element duplicated or added, the simulation), or replaced by an undo of another step.
* **A layer name typed without Enter** was lost when another menu came to the editor while the line stayed
  open: a menu added, a Redo that brings a menu back.
* **A field of a file could go on showing what an Undo had replaced**, when its text had been typed again,
  and choosing that file with **…** then did nothing.
* **An Undo could not be redone** when a layer name was being typed and the Undo made the list of layers
  again (an element added or brought to front, then undone): the name was written after it. It is now
  dropped instead.
* **A layer name being typed** was replaced by the name of its row when the Undo or the Redo button of the
  title bar changed that row (an element shown again, its former name given back): it is now kept.

## 2.1.7 — 2026-12-27

Fixes of 2.5.0, for the menus of a disc in Kodi and the room of a forced copy, and one of 2.6.0, for a
series of copies. The project file and the `.bdtemplate` file do not change.

### Fixed

* **Menus in Kodi.** Some menus of a disc that BDStyler wrote did not work in Kodi 21.3: a disc whose first
  menu had no music stayed behind the busy dialog. FFmpeg, which Kodi uses to read the clips, took the menu
  of a clip for an MP3 sound track and waited for it. The clips of the menus now declare it as data, which
  changes nothing else of the disc.
* **Buttons of a menu with music in Kodi.** They acted only after a minute or more. The AC-3 sound that
  BDStyler encodes started 5 ms before its pictures, as the encoder writes it, and libbluray, which Kodi
  reads discs with, drops the packet of sound that starts before them (the first 0.1 s): FFmpeg then read
  far ahead to make sense of what remained of it. Such a sound is now delayed by those few milliseconds.
* **Large buttons with much text.** A very large button full of text could be missing in Kodi: its graphics
  were written in packets too long to announce their length, which libbluray drops (a button with a large
  picture was seen missing so in the development of 2.5.0), and which a set-top player may refuse too. They
  are now cut to fit.

  These corrections were checked with a copy of Kodi 21.3 on Windows on discs of the development version of
  2.5.0, not of this line; not tried on a set-top player, nor with Kodi on Android. The screen that a viewer
  reported with 2.4.0, a chapter page with the buttons of the main menu left on it, was not reproduced.
  **Compile the disc again** to have them: the project does not change.

* **The room of a forced copy.** A forced copy above 40 Mbit/s now counts at its own rate in the room that
  the disc takes. Except with **Fitted to the disc**, it counted at 40 at most, so a disc could be said to
  fit that did not.
* **A series of copies** no longer asks about a refused disc every two seconds when that disc was of another
  make than the one just burned (a rewritable disc holding data, for instance): it waits for the disc to
  leave the drive, then looks at the next one.

## 2.1.6 — 2026-12-26

Fixes of 2.4.1. The project file and the `.bdtemplate` file do not change.

### Fixed

What a field writes when its entry ends (Enter, or the field left): the values typed in the panel of
a title, the instant of a video thumbnail, the file of an image and the background of a menu.

* **The application could close on Redo, without a word**, when a value typed without Enter was
  written while the step was redone. It did, for instance, with the picture or video file of a
  menu's background (a redo that changed that menu), the instant of a thumbnail or the file of an
  image (a redo that removed another menu), and, in the panel of a title, a chapter's name or time,
  the language of a track or the offset of a subtitle (a redo that removed one of several elements
  selected in the menu). What no recovery copy held yet was lost.
* **On Undo, such a write left the typed value in the project**, where no Undo took it back, and the
  project could even be marked as saved. A value written while a step is undone or redone now comes
  after it, and is dropped if the step removed what it was typed for.
* **An undone value could come back.** The instant of a thumbnail, typed and entered, then undone
  with the field still selected, was written again when the field was left, and the redo was lost.
  The file of an image or the background of a menu, chosen with “…”, could come back too if its
  field was selected again before the Undo. The field of an image also went on showing the undone
  file.
* **A value typed but not entered could go to another element or menu**, or end in an unexpected
  error, in those three fields, when the selection changed while the field was still selected (an
  element duplicated or added from the toolbar, another menu opened). It now goes to the element or
  menu it was typed for, and is dropped if that one is gone.

## 2.1.5 — 2026-12-24

One fix of 2.3.0. The project file and the `.bdtemplate` file do not change.

### Fixed

* **A menu duplicated on Android is a copy of its own** (a fix of 2.3.0). A button that led to its
  own menu now leads to the copy, not to the original; the copy no longer becomes the main menu when
  the project named none; it follows the color variants of the template as its menu does; and a
  second copy gets the next number (**Menu (3)**) rather than the same name twice.

## 2.1.4 — 2026-12-24

The fixes of 2.2.0 and 2.2.1 that apply to 2.1, for those who stay on it: the line receives the fixes of the
later versions until 2026-12-31, one week after the publication of 2.2.0 ([SECURITY](SECURITY.md)). The project
file and the `.bdtemplate` file do not change.

### Fixed

* **A drag right after a click** (to the system, a double click; a fix of 2.2.0) moved the elements on the
  screen and saved nothing: they were back where they had been at the next change, and the disc was made with
  them there. It now moves them as any drag does, takes a guide lying over an element rather than the element,
  and no longer opens a hidden pane on the right under the mouse: a double click now opens the properties when
  the button is let go. Two quick **Ctrl**+clicks on an element are two clicks, one that adds it to the
  selection and one that takes it out, instead of leaving nothing selected.
* **A selection drawn right after a click** on an empty spot selected nothing, and a drag with the middle button
  right after a middle click did not pan the canvas (a fix of 2.2.0). Both now do what they do after a pause; a
  quick second middle click on an element no longer opens its properties.
* **A click on a guide** could move it (a fix of 2.2.0), by a pixel or a few or onto the grid, and added a step
  to undo: the pixel of the screen under the mouse is often not the pixel of the menu where the guide is. It
  could even remove a guide lying on the edge of the menu. A guide now stays where it is until the mouse moves.
* **F5 pressed during a drag** left the drag to be saved when the button was let go (a fix of 2.2.0), while the
  menu was being simulated, at a place that was not shown. The simulation now gives the drag up, as **Esc**
  does.
* **The label of a button that shows a video is no longer cut at the bottom** (a fix of 2.2.0, finished in
  2.2.1). Under the box that stands for the video, a new button leaves 27 pixels for a line of 48, so the label
  lost its bottom, in the editor and on the disc. Its letters are now as large as that room takes, the same in
  the three states of the button; the font size kept in the project does not change, and other buttons are drawn
  as before. Where that room is less than 1.6 times as high as the letters, a label too long for one line shows
  its first line instead of two cut lines. A font with unusually tall lines, such as Comic Sans MS, can still
  lose a few pixels. Compile again a disc that has such buttons.
* **The grid shows through a clear background** (a fix of 2.2.1). A plain background that lets the editor show
  through was weighed by its own color: a clear black one got white lines on the light canvas of the light
  theme, and a clear white one black lines on the dark canvas, which could not be seen. The color is now weighed
  as the editor shows it.
* **The list of menus stays where you scrolled it** (a fix of 2.2.1). After a change of a setting of the disc or
  of the main menu, after its undo, or after another menu was deleted from the list, the list jumped back to the
  menu shown in the editor. It now scrolls only when another menu comes to the editor, or to keep the card of
  that menu in view when the cards move under it (the panel resized, a menu deleted above it).
* **A picture whose path holds a null character no longer stops the drawing of a menu** (a fix of 2.2.0). Only a
  project file edited by hand can hold such a path. Drawing a menu with a picture of that path stopped with an
  error (`ValueError: stat: embedded null character in path`); the picture is now treated as a file that is
  missing.
* **The foot of the settings of "Compile disc" shows** (a fix of 2.2.1). While a message about the disc folder
  or the image was among the settings, their last pixels could be hidden with no bar to reach them (with the
  fonts of Windows, the bottom of the "Draft mode" box): in a window as low as it goes, and at any height where
  a long path made the settings scroll sideways.

## 2.1.3 — 2026-12-23

Three fixes: the Linux packages read videos on recent Linux systems, videos added together are put in the
order of their names whatever the accents, and a few key names and words are corrected. Nothing changes
in the project file or in the templates.

### Fixed

* **The Linux packages read videos on recent Linux systems.** BDStyler made the ffmpeg and ffprobe of the
  system load its own libraries, which are older there: the two programs did not start
  (``version `GLIBCXX_3.4.32' not found``, for instance), and no video could be read, in the window or by
  `bdstyler-cli`. This was so on most systems newer than Ubuntu 22.04 and Debian 12 on x64, and on a few
  on Arm64 (Ubuntu 26.10, Fedora 43 and 44). If you made the `bdstyler-ffmpeg` folder to get around it,
  it is no longer needed: clear the field under **ffmpeg and ffprobe folder** in **File › Preferences**,
  then delete `bdstyler-ffmpeg` from your home folder, unless you keep an older version or 2.2.0rc1:
  they still need both the folder and the field.
* **Videos added together are put in the order of their names whatever the accents.** A letter with an accent
  was sorted after all the others: `Été.mkv` came after `Zoo.mkv`, and `Épisode 2.mkv` after `Making of.mkv`.
  This order decides which slot of a template each video fills, in the window, on Android and with
  `bdstyler-cli new`. The accents are now left aside; the Spanish `ñ` is still a letter of its own, after `n`.
* **Key names and words corrected.** A simulation calls the Home key by the name that is on the keyboard, in
  French (**Début**, not “Origine”) and in Italian (**Home**, not “Inizio”). In Spanish, the Page keys have one
  name everywhere, **RePág** and **AvPág**. Fifteen Spanish texts, seven of them on Android, and three Italian
  ones now address the user as all the others do. Two words were wrong in Spanish, and one in German.

## 2.1.2 — 2026-12-23

Two fixes, in the panel on the right of the window, and one change: **Online documentation** opens the
documentation of the web site. Nothing changes in the project file, in the templates or in what is written
on a disc.

### Changed

* **Online documentation** (**File › Help**; F1, or ⌘? on a Mac) opens the documentation on the
  [web site](https://pprriieeuurr.github.io/BDStyler/docs/), which has a search, in the language of the
  interface. It opened the page of the project on GitHub. BDStyler itself still never goes on the network:
  it hands the address to your browser.

### Fixed

* **The look of a subtitle track shows in full in the table of the tracks.** A track with a color or a size
  of its own (since 1.5.0) says it on a second line of its **On disc** cell, but the row kept the height of
  one line: the first line ended in “…”, and the look could only be read in the tool tip. Such a row is now
  two lines tall. The 2.0, 1.6 and 1.5 lines have the fix in 2.0.3, 1.6.5 and 1.5.6.
* **The last lines of a very long file name are no longer cut** when another title is chosen in a narrow
  panel. The 2.0, 1.6, 1.5 and 1.4 lines have the fix in 2.0.3, 1.6.5, 1.5.6 and 1.4.10.

## 2.1.1 — 2026-12-23

One fix, in the panel on the right of the window. Nothing changes in the project file, in the templates or
in what is written on a disc.

### Fixed

* **A long file name no longer widens the panel that shows it.** Files are often named in one long word
  (`Holiday.2026.Episode.03.The.Lighthouse.1080p.BluRay.x265.mkv`). The **File** row of a title, and that of
  the music of a menu, asked for room for the whole of it: the panel then scrolled sideways, and the right
  end of its fields was out of view. Such a name now takes several lines, and the name of a title's file is
  still copied as it is written. Both rows also show a name that looks like HTML (`<b>`, which Linux and
  macOS accept in a name) as it is written. The 2.0, 1.6, 1.5 and 1.4 lines have the fix in 2.0.2, 1.6.4,
  1.5.5 and 1.4.9.

## 2.1.0 — 2026-12-22

Two requests of users: a template can **keep some of its pictures and musics as links** to their files
([issue 35](https://github.com/pprriieeuurr/BDStyler/issues/35)), and the command line **makes a project from a template and videos**
([issue 36](https://github.com/pprriieeuurr/BDStyler/issues/36)). A security fix for the music of the menus comes with them
([SECURITY](SECURITY.md)). The project file and the `.bdtemplate` file do not change. **Not tried yet**: the
new boxes of **Save as template** have not been seen on a real screen, and no player has played a disc made
from a project of the new command.

### Added

* **Links in templates** ([issue 35](https://github.com/pprriieeuurr/BDStyler/issues/35)). **Save as template** now lists the pictures and musics
  of the menus, with a box for each file of yours: a checked file stays linked, and a project made from the
  template then reads the file itself, as it is — a thumbnail made anew for each disc, for instance. The
  copy that a template gave to a project has no box, unless the template being replaced linked to its file:
  to link it, choose your own file again. The boxes are unchecked, but for those of the template being
  replaced. The template keeps a copy of each linked file all the same: in the window, it takes the place of
  a file that is missing, unreadable or of another kind, with a warning (`bdstyler-cli new` stops instead,
  unless `--use-copies` is given), and it is what **Export…** shares. The links are written beside the
  templates (`template-links/` in the configuration folder), never in the `.bdtemplate`: a template shared
  carries no path of your computer, and one received carries no link.
* **A project from a template and videos, on the command line** ([issue 36](https://github.com/pprriieeuurr/BDStyler/issues/36)).
  `bdstyler-cli new PROJECT VIDEO... --template TEMPLATE` writes a project: the videos fill the slots of the
  template in the order of their names, the slots left empty are removed with the buttons that led to them,
  and the linked files of the template are used. Options set the name, the disc, the quality, the frame rate,
  the video format and the size and color of the subtitles, choose the colors of a template of BDStyler,
  replace the backgrounds, musics, pictures and texts of the menus, and add subtitle files to videos.
  `bdstyler-cli templates` names the templates and lists what `new` can change in one. The project is then
  checked, compiled and burned like any other ([the command line](docs/advanced-guide/07-command-line.md)).
* **`burn --saved-settings`** takes the burner, the speed and the ejection of the last burn of the **Burn the
  disc** window, where the command line does not say otherwise. Without it, a script does the same thing
  every time, as before.

### Fixed

* **The music of a menu is read only as a sound.** A file named and begun like a sound can be a list that
  sends ffmpeg to other files of the computer, which a template received from someone else could carry. The
  music of a menu is now read first with ffmpeg restricted to formats that hold their sound, and refused if
  that fails, before anything else reads it. Video files used as a music (MP4, MKV, AVI, MPEG, FLV) are
  still read; a music in an unusual format is refused with a message, to be converted to FLAC or MP3.
* **`bdstyler-cli validate` no longer crashes** on a project with an SVG picture that holds text.
* **Names and paths show in tool tips as they are written**, even those that look like HTML.
* **Templates**: one that uses an identifier twice, or holds text that no file can store, is refused when it
  is read; the pictures of your templates are found again when `BDSTYLER_CONFIG_DIR` is a relative path.

### Compatibility

The project file stays at **schema 7** and the `.bdtemplate` file does not change: 2.0 opens the projects
and the templates that 2.1.0 saves. It does not read the links of 2.1.0: in 2.0, a new project made from
a template takes the copies that the template keeps. Installed over 2.0, 2.1.0 replaces it and keeps its
preferences and templates.

## 2.0.15 — 2026-12-30

A fix, that of 2.9.3: a video whose picture starts after its sound (a television capture, an MKV or an
MP4) could lose and double pictures all along the film, and some of its chapters landed a picture away.
The project file and the `.bdtemplate` file do not change. Compile such a disc again.

### Fixed

* **A picture that starts about half a picture of the disc after its sound no longer drops and doubles
  pictures.** An MKV gives its times in whole milliseconds, so each picture was rounded one way or the other:
  an MKV at 29.97 pictures a second, 17 ms late, lost 44 pictures out of 120 and showed 44 twice (at
  23.976 and 21 ms, 28 out of 96). Deinterlaced videos, native 1080i and fields built from a 50 or 59.94
  video were hit too. Nothing was lost at 8 ms, or in an MP4. The disc now shows the same pictures as
  without the delay, after the wait for the first one.
* **Fields built from a 50 or 59.94 pictures a second video** (1080i): chapters came a picture early for
  some delays, and the end of the film could lose its last picture (59.94 pictures a second, 9 ms).
* **A delay of half a picture** could be counted a picture short (580 ms at 25 pictures a second), and the
  chapters then came a picture early.
* **A picture less than half a picture late**: a chapter detected in the video, or taken from its file,
  could open a picture late.
* **The chapter editor** shows a chapter at its own instant (on a video whose picture starts late, it could
  show the next picture), and **◀** and **▶** step from it by whole pictures.

Nothing was tried on a set-top player.

## 2.0.14 — 2026-12-30

A fix, that of 2.9.2: a new project was proposed in the folder of BDStyler, where it could not be saved. The project
file and the `.bdtemplate` file do not change.

### Fixed

* **Saving a new project** proposes your Documents folder, or the folder of the project you used last, instead
  of the folder of BDStyler: installed for all users, under `C:\Program Files`, it refused the file
  (“Permission denied”). Exporting a template did the same, and is proposed there too.
* **Every other file dialog** opens in a folder of yours instead of the folder of BDStyler: where you last
  chose a file of the same kind, beside the project, or else in Documents, Pictures, Videos or Music.
* **A folder that is gone** (an unplugged drive, a renamed folder) no longer makes a dialog open in the
  folder of BDStyler: **Save as** on such a project proposes it elsewhere.
* A project given by a relative path on the command line no longer has its disc folder and ISO image refused
  (“must be a full path”).

## 2.0.13 — 2026-12-29

A fix, that of 2.9.1: a video whose sound starts before its picture lost its last moment, and its chapters came early. The
project file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose sound starts before its picture** (a television capture in a `.ts`, for example) keeps the
  end of its picture, and its chapters fall on the pictures that the chapter editor shows: they came that much
  early, and the last moment of the film was missing. If you typed chapters later to make up for it, move them
  back. A copy without re-encoding of such an MP4 or MKV video no longer puts its chapters late by that much.
  Compile such a disc again.

## 2.0.12 — 2026-12-28

Fixes: PGS subtitles of a `.ts`, `.m2ts` or `.mts` video could show a few seconds early, a movie with many sound
and subtitle tracks failed after all its encoding, and console windows opened while a disc was compiled on
Windows. They are those of 2.8.2. The project file and the `.bdtemplate` file do not change.

### Fixed

* **PGS subtitles taken from a `.ts`, `.m2ts` or `.mts` video no longer show a few seconds early** when the
  first one comes in the first seconds of the video (since 1.1.1): compile such a disc again.
* **A movie with many sound and subtitle tracks now compiles.** Such a movie (7 sounds and 10 subtitles
  could be enough) failed after all its encoding, with `IndexError: index out of range` or a track said to
  be missing from its clip: the table of its streams (the PMT) runs over one transport packet, and
  the library that writes the disc (`bdmvkit` 0.8.0) read the first one only. BDStyler now reads it whole, and
  marks the DTS-HD tracks in it whatever its length. The **Diagnose a disc** check of such a clip reads it
  whole too. Such a disc has not been tried on a player.
* **No more than 32 sound tracks per title**, the most that a Blu-ray title holds, as for the subtitles: the
  checked tracks after the thirty-second are left out of the disc, with a warning before the compilation
  starts; the report of the analysis, and the track list of the title (on a computer as on Android), say
  which ones.
* **Many AC-3 sounds leave the picture less of the stream**: past 5.76 Mbit/s of them together (nine of
  640 kbit/s; a copied track counts for 640 whatever its rate), the peak rate of the picture is what their
  rates leave of a disc's stream, its packet headers counted (36.8 Mbit/s with twelve sounds of 640 kbit/s),
  instead of 40 Mbit/s, which could go over with them. A video copied without re-encoding that announces
  more is now re-encoded, unless the copy is forced.
* **No console window opens any more on Windows** while videos are analyzed and a disc is compiled:
  ffmpeg and ffprobe, those that the disc library starts too, run without a window of their own.
* **A compilation stopped with Ctrl+C in `bdstyler-cli` while a menu is encoded** is reported as
  cancelled, not as failed.

## 2.0.11 — 2026-12-28

Fixes: **Copy without re-encoding** wrote a video that its file says to turn sideways or upside down, and a menu
with music could end in silence, cut its music or repeat only a part of it. The project file and the
`.bdtemplate` file do not change.

### Fixed

* **A video that its file says to turn is no longer copied sideways or upside down.** A phone records a video
  held upright, or upside down, with pictures stored as the sensor sees them and a note in the file for players to
  turn them. **Copy without re-encoding** took those pictures as they are stored, onto a disc that has no such
  note, and said nothing: it now encodes such a video, which turns it, and says why. A forced copy stops the
  compilation with that reason before anything is written.
  Videos that are encoded were always turned. Compile again a disc with such a video.
* **A menu with music could end in silence, or cut the music**, when the header of its sound file tells a wrong
  length (some AAC or MP3 files, music taken from a video): a music that lasts five minutes or more by that
  header, on a disc without **Normalize the volume**, was given to the disc as it is. It is now written to the
  working folder first, and the menu lasts what the music plays. How many times a music is repeated still comes
  from that header, so a header that overstates the length can make a menu shorter than five minutes. Compile
  again a disc with such a music.
* **A menu music made of several sounds put end to end** (a chained Ogg or Opus file, FLAC files glued
  together) is now repeated whole: only a part of it was repeated, which could make a menu much shorter than
  five minutes. (Of a chained Ogg or Opus file whose parts differ in number of channels or sample rate, only
  the first part is used, as ffmpeg reads no further; a chained Opus file that ffmpeg gives no length for,
  such as a long one, is still refused.) Compile again a disc with such a music.

## 2.0.10 — 2026-12-28

Two fixes: **Copy without re-encoding** with **Force the copy (at your own risk)**, for videos coded as field
pictures, and a text that lost its no-break spaces when edited. The project file and the `.bdtemplate` file do
not change.

### Changed

* **A forced copy of field pictures whose times do not step by whole frames now stops the compilation**, and
  says around where: some Matroska files that ffmpeg made from such a recording (the discs that BDStyler wrote
  from them had broken picture times), or a damaged recording that lost the first field of a frame. Untick
  **Force the copy**, and the video is re-encoded.

### Fixed

* **A forced copy of a video coded as field pictures (PAFF) could play at twice its speed**, its sound at the
  right one: most such sources give ffmpeg one packet for each field, and BDStyler now puts the two fields of
  each frame back in one packet, as a disc has them. Not tried on a player. It is not what [issue
  41](https://github.com/pprriieeuurr/BDStyler/issues/41) reports on an Xbox One, as was first supposed:
  that copy was not forced.
* **A Matroska file that holds both fields of each frame in one block could not be force-copied**: it was
  refused at its first picture. It is now copied.
* **The warning of such a copy, and the reasons of a refusal, measured it field by field**: twice as many B
  pictures in a row as it has, and half a frame too much between two key pictures (20 ms at 25 frames a
  second, 17 ms at 29.97).
* **A no-break space in a text element** (as French typography writes it before a colon) became an ordinary
  space once the text was edited.

## 2.0.9 — 2026-12-27

Fixes of 2.6.1 and 2.6.0 that apply to this line. The project file and the `.bdtemplate` file do not change.

### Fixed

* **In the panel of a title** (a chapter's name or time, the language of a track, the offset of a subtitle
  track), what was being typed was dropped when the panel was filled again: an undo or a redo, the elements
  of a menu reordered or grouped, a menu added, the default button deleted. It now stays with its chapter or
  its track, even when the rows move, and it is dropped only if that is gone, if the track is no longer
  burned, or if the value itself has changed meanwhile.
* **It could be written to another chapter or track**: after an undo that removed a row above or gave a
  title its previous video back, what was typed on in a cell went to whatever had taken that row.
* **Keys typed on after an Undo had removed the track being typed in** acted on the menu: **Delete** removed
  an element, **B** or **T** added one. The list now keeps them until a cell is chosen.
* **Clicking another chapter or track while typing in a cell** jumped back to the row typed in: **Delete**
  then removed that chapter instead of the one clicked, and an offset went to the wrong subtitle track.
* **Tab from one chapter cell to the next** closed the cell that it had just opened.
* **The selection of the chapter and track lists goes with its chapter or track**: an undo, a redo or a
  new time that moved the rows left it on the same row, and **Delete** then acted on another chapter. A
  chapter that an undo takes away no longer leaves another one selected.
* **Saving, compiling, closing and opening another project now enter first what is still in a field**:
  Ctrl+S and the Save button wrote the project without it, and the window could close without asking.
* **A font family typed without Enter** was lost when the form of its element was taken down (a menu added,
  an element duplicated or added, the simulation), or replaced by an undo of another step.
* **A layer name typed without Enter** was lost when another menu came to the editor while the line stayed
  open: a menu added, a Redo that brings a menu back.
* **A field of a file could go on showing what an Undo had replaced**, when its text had been typed again,
  and choosing that file with **…** then did nothing.
* **An Undo could not be redone** when a layer name was being typed and the Undo made the list of layers
  again (an element added or brought to front, then undone): the name was written after it. It is now
  dropped instead.
* **A layer name being typed** was replaced by the name of its row when the Undo or the Redo button of the
  title bar changed that row (an element shown again, its former name given back): it is now kept.

## 2.0.8 — 2026-12-27

Fixes of 2.5.0, for the menus of a disc in Kodi and the room of a forced copy, and one of 2.6.0, for a
series of copies. The project file and the `.bdtemplate` file do not change.

### Fixed

* **Menus in Kodi.** Some menus of a disc that BDStyler wrote did not work in Kodi 21.3: a disc whose first
  menu had no music stayed behind the busy dialog. FFmpeg, which Kodi uses to read the clips, took the menu
  of a clip for an MP3 sound track and waited for it. The clips of the menus now declare it as data, which
  changes nothing else of the disc.
* **Buttons of a menu with music in Kodi.** They acted only after a minute or more. The AC-3 sound that
  BDStyler encodes started 5 ms before its pictures, as the encoder writes it, and libbluray, which Kodi
  reads discs with, drops the packet of sound that starts before them (the first 0.1 s): FFmpeg then read
  far ahead to make sense of what remained of it. Such a sound is now delayed by those few milliseconds.
* **Large buttons with much text.** A very large button full of text could be missing in Kodi: its graphics
  were written in packets too long to announce their length, which libbluray drops (a button with a large
  picture was seen missing so in the development of 2.5.0), and which a set-top player may refuse too. They
  are now cut to fit.

  These corrections were checked with a copy of Kodi 21.3 on Windows on discs of the development version of
  2.5.0, not of this line; not tried on a set-top player, nor with Kodi on Android. The screen that a viewer
  reported with 2.4.0, a chapter page with the buttons of the main menu left on it, was not reproduced.
  **Compile the disc again** to have them: the project does not change.

* **The room of a forced copy.** A forced copy above 40 Mbit/s now counts at its own rate in the room that
  the disc takes. Except with **Fitted to the disc**, it counted at 40 at most, so a disc could be said to
  fit that did not.
* **A series of copies** no longer asks about a refused disc every two seconds when that disc was of another
  make than the one just burned (a rewritable disc holding data, for instance): it waits for the disc to
  leave the drive, then looks at the next one.

## 2.0.7 — 2026-12-26

Fixes of 2.4.1. The project file and the `.bdtemplate` file do not change.

### Fixed

What a field writes when its entry ends (Enter, or the field left): the values typed in the panel of
a title, the instant of a video thumbnail, the file of an image and the background of a menu.

* **The application could close on Redo, without a word**, when a value typed without Enter was
  written while the step was redone. It did, for instance, with the picture or video file of a
  menu's background (a redo that changed that menu), the instant of a thumbnail or the file of an
  image (a redo that removed another menu), and, in the panel of a title, a chapter's name or time,
  the language of a track or the offset of a subtitle (a redo that removed one of several elements
  selected in the menu). What no recovery copy held yet was lost.
* **On Undo, such a write left the typed value in the project**, where no Undo took it back, and the
  project could even be marked as saved. A value written while a step is undone or redone now comes
  after it, and is dropped if the step removed what it was typed for.
* **An undone value could come back.** The instant of a thumbnail, typed and entered, then undone
  with the field still selected, was written again when the field was left, and the redo was lost.
  The file of an image or the background of a menu, chosen with “…”, could come back too if its
  field was selected again before the Undo. The field of an image also went on showing the undone
  file.
* **A value typed but not entered could go to another element or menu**, or end in an unexpected
  error, in those three fields, when the selection changed while the field was still selected (an
  element duplicated or added from the toolbar, another menu opened). It now goes to the element or
  menu it was typed for, and is dropped if that one is gone.

## 2.0.6 — 2026-12-24

One fix of 2.3.0. The project file and the `.bdtemplate` file do not change.

### Fixed

* **A menu duplicated on Android is a copy of its own** (a fix of 2.3.0). A button that led to its
  own menu now leads to the copy, not to the original; the copy no longer becomes the main menu when
  the project named none; it follows the color variants of the template as its menu does; and a
  second copy gets the next number (**Menu (3)**) rather than the same name twice.

## 2.0.5 — 2026-12-24

2.0.4 was tagged but never published: a test of its own run failed, on Windows with Python 3.11 only. This
release takes its place, with the same application and that test put right.

The fixes of 2.1.3, 2.2.0 and 2.2.1, for those who stay on 2.0: the line receives the fixes of the later
versions until 2026-12-30, one week after the publication of 2.1.0 ([SECURITY](SECURITY.md)). The project file
and the `.bdtemplate` file do not change.

### Fixed

* **The Linux packages read videos on recent Linux systems** (a fix of 2.1.3). BDStyler made the ffmpeg and
  ffprobe of the system load its own libraries, which are older there: the two programs did not start
  (``version `GLIBCXX_3.4.32' not found``, for instance), and no video could be read, in the window or by
  `bdstyler-cli`. This was so on most systems newer than Ubuntu 22.04 and Debian 12 on x64, and on a few on
  Arm64 (Ubuntu 26.10, Fedora 43 and 44). If you made the `bdstyler-ffmpeg` folder to get around it, it is no
  longer needed: clear the field under **ffmpeg and ffprobe folder** in **File › Preferences**, then delete
  `bdstyler-ffmpeg` from your home folder.
* **Videos added together are put in the order of their names whatever the accents** (a fix of 2.1.3). A letter
  with an accent was sorted after all the others: `Été.mkv` came after `Zoo.mkv`, and `Épisode 2.mkv` after
  `Making of.mkv`. This order decides which slot of a template each video fills, in the window and on Android.
  The accents are now left aside; the Spanish `ñ` is still a letter of its own, after `n`. A name with a
  superscript digit between two numbers, such as `Film 2²3.mkv`, no longer stops the sort with an error (a fix
  of 2.1.0).
* **Key names and words corrected** (a fix of 2.1.3). A simulation calls the Home key by the name that is on the
  keyboard, in French (**Début**, not “Origine”) and in Italian (**Home**, not “Inizio”). In Spanish, the Page
  keys have one name everywhere, **RePág** and **AvPág**. Fifteen Spanish texts, seven of them on Android, and
  three Italian ones now address the user as all the others do. Two words were wrong in Spanish, and one in
  German.
* **A drag right after a click** (to the system, a double click; a fix of 2.2.0) moved the elements on the
  screen and saved nothing: they were back where they had been at the next change, and the disc was made with
  them there. It now moves them as any drag does, takes a guide lying over an element rather than the element,
  and no longer opens a hidden pane on the right under the mouse: a double click now opens the properties when
  the button is let go. Two quick **Ctrl**+clicks on an element are two clicks, one that adds it to the
  selection and one that takes it out, instead of leaving nothing selected.
* **A selection drawn right after a click** on an empty spot selected nothing, and a drag with the middle button
  right after a middle click did not pan the canvas (a fix of 2.2.0). Both now do what they do after a pause; a
  quick second middle click on an element no longer opens its properties.
* **A click on a guide** could move it (a fix of 2.2.0), by a pixel or a few or onto the grid, and added a step
  to undo: the pixel of the screen under the mouse is often not the pixel of the menu where the guide is. It
  could even remove a guide lying on the edge of the menu. A guide now stays where it is until the mouse moves.
* **F5 pressed during a drag** left the drag to be saved when the button was let go (a fix of 2.2.0), while the
  menu was being simulated, at a place that was not shown. The simulation now gives the drag up, as **Esc**
  does.
* **The label of a button that shows a video is no longer cut at the bottom** (a fix of 2.2.0, finished in
  2.2.1). Under the box that stands for the video, a new button leaves 27 pixels for a line of 48, so the label
  lost its bottom, in the editor and on the disc. Its letters are now as large as that room takes, the same in
  the three states of the button; the font size kept in the project does not change, and other buttons are drawn
  as before. Where that room is less than 1.6 times as high as the letters, a label too long for one line shows
  its first line instead of two cut lines. A font with unusually tall lines, such as Comic Sans MS, can still
  lose a few pixels. Compile again a disc that has such buttons.
* **The grid shows through a clear background** (a fix of 2.2.1). A plain background that lets the editor show
  through was weighed by its own color: a clear black one got white lines on the light canvas of the light
  theme, and a clear white one black lines on the dark canvas, which could not be seen. The color is now weighed
  as the editor shows it.
* **The list of menus stays where you scrolled it** (a fix of 2.2.1). After a change of a setting of the disc or
  of the main menu, after its undo, or after another menu was deleted from the list, the list jumped back to the
  menu shown in the editor. It now scrolls only when another menu comes to the editor, or to keep the card of
  that menu in view when the cards move under it (the panel resized, a menu deleted above it).
* **A picture whose path holds a null character no longer stops the drawing of a menu** (a fix of 2.2.0). Only a
  project file edited by hand can hold such a path. Drawing a menu with a picture of that path stopped with an
  error (`ValueError: stat: embedded null character in path`); the picture is now treated as a file that is
  missing.
* **The foot of the settings of "Compile disc" shows** (a fix of 2.2.1). Their last pixels could be hidden with no bar to
  reach them (with the fonts of Windows, the bottom of the "Draft mode" box): in a window as low as it
  goes while a message about the disc folder or the image was among them, and wherever the settings
  scrolled sideways (a narrow window, or a long path in a message).

## 2.0.3 — 2026-12-23

The fixes of 2.1.2 for those who stay on 2.0: the line receives the fixes of the later versions until
2026-12-30, one week after the publication of 2.1.0 ([SECURITY](SECURITY.md)); the files of 2.0.2 said
the 29th, a day short. The project file and the `.bdtemplate` file do not change, and the discs are the
same.

### Fixed

* **The look of a subtitle track shows in full in the table of the tracks.** A track with a color or a size
  of its own (since 1.5.0) says it on a second line of its **On disc** cell, but the row kept the height of
  one line: the first line ended in “…”, and the look could only be read in the tool tip. Such a row is now
  two lines tall.
* **The last lines of a very long file name are no longer cut** when another title is chosen in a narrow
  panel.

## 2.0.2 — 2026-12-23

The fixes for those who stay on 2.0: the line receives the fixes of the later versions until
2026-12-30, one week after the publication of 2.1.0 ([SECURITY](SECURITY.md)). They are those of 2.1.0,
**a security fix first**, for the music of the menus, and the one of 2.1.1, for long file names. The project
file and the `.bdtemplate` file do not change, and the discs are the same, but a music in an unusual format
is now refused.

### Fixed

* **The music of a menu is read only as a sound.** A file named and begun like a sound can be a list that
  sends ffmpeg to other files of the computer, which a template received from someone else could carry. The
  music of a menu is now read first with ffmpeg restricted to formats that hold their sound, and refused if
  that fails, before anything else reads it. Video files used as a music (MP4, MKV, AVI, MPEG, FLV) are
  still read; a music in an unusual format is refused with a message, to be converted to FLAC or MP3.
* **A long file name no longer widens the panel that shows it.** Files are often named in one long word
  (`Holiday.2026.Episode.03.The.Lighthouse.1080p.BluRay.x265.mkv`). The **File** row of a title, and that of
  the music of a menu, asked for room for the whole of it: the panel then scrolled sideways, and the right
  end of its fields was out of view. Such a name now takes several lines, and the name of a title's file is
  still copied as it is written.
* **Names and paths show as they are written**, even those that look like HTML, in the tool tips, in both of
  these rows and in the **Burn the disc** window.
* **`bdstyler-cli validate` no longer crashes** on a project with an SVG picture that holds text.
* **Templates**: one that uses an identifier twice, or holds text that no file can store, is refused when it
  is read; the pictures of your templates are found again when `BDSTYLER_CONFIG_DIR` is a relative path.

## 2.0.1 — 2026-12-22

Two fixes: the diagnosis of the discs that other tools make, and the subtitle tracks that a button asks for
in the project editor of the Android application. The lines that are still followed
([SECURITY](SECURITY.md)) have the same defects, and the fixes in 1.6.3, 1.5.4 and 1.4.8. Nothing changes in
the project file or in what is written on a disc.

### Fixed

* **The diagnosis of a disc made by another tool goes to its end.** **Diagnose a disc** (and
  `bdstyler-cli inspect`) stopped with “not a PMT”, and judged nothing, on a disc whose clips name another
  table before their program, as discs made by other tools can. The menus that a remote shows over a movie,
  which such discs also have, are read too: a movie that has one is described as a movie, no longer as a menu,
  and its playlist is no longer said to be wrong.
* **Android: a button made from the list of the subtitle tracks shows the track that was meant.** In the
  project editor, the number of a track also counted the checked tracks that the disc cannot take (a PGS
  track made for another size of picture, for instance), which are left out of it: the button showed the next
  track, or none. The numbers are those of the disc now, as they were in the window on a computer. A button
  made before keeps its number: choose its track again if the title has such a track.

### Compatibility

BDStyler was reported to work on **macOS 13** on 2026-12-22, for which the macOS applications are built since
1.2.0; no macOS 14 has started them yet.

## 2.0.0 — 2026-12-22

The first stable release of 2.0: **one window** for the whole application, the same on Windows, Linux and
macOS, a **choice of dark, light or the system's appearance**, a window for an Android tablet and the
**graphic effects** of the menus. This
entry lists everything that is new since **1.6.0** (1.6.1, published the same day, adds only two fixes of the
editor, which 2.0.0 has too), whichever beta or release candidate announced it first (their entries are
below). **For a project that uses none of the new
menu features, 2.0.0 writes the same disc as 1.6.0.** A project saved by 2.0.0 **no longer opens in 1.x**, nor
in the betas (see Compatibility). **Not tried yet**: no player has played a disc made by 2.0 or shown a menu
with the new effects; the Android tablet window has been seen on a tablet only once, with the third beta, and
the screens of this release were compiled, not run; the texts new in English, German, Spanish and Italian
have not been reviewed by a native speaker.

### Added

* **One window replaces both interfaces of 1.x**, the ribbon and the classic one, on Windows, Linux and macOS:
  a title bar (the **File** button, saving, undo and redo, the **Edit** / **Simulation** switch and the search
  of commands), a toolbar (elements, videos, a new menu, arranging the selection, the disc gauge, **Compile**
  and **Burn**), on the left the menus, the titles and the layers, the menu being edited, on the right the
  **Properties**, **Title**, **Navigation** and **Style** tabs (their sections fold), and a status bar with
  **View** and the zoom. The menus are numbered thumbnails, a colored dot shows the state of each title, and
  the status bar says what to do next (the video slots still to fill, for instance).
* **Appearance can be chosen**: dark, light or the system's (the default, which the ribbon of 1.x followed
  with no choice), in the Preferences, with **View** at the bottom of the window or with the search of
  commands. The main color, one of eight or your own, which only the ribbon had, applies everywhere and is
  kept readable in both.
* **On Windows, BDStyler draws its own title bar**, with the name of the project and whether it is saved;
  a preference gives the one of the system back.
* **A Blu-ray check of the project** in the properties of a menu (select nothing to see it): ready, or needs
  fixing, with a **Details** button that lists errors and warnings without opening the Compile dialog (missing
  files and tools are still reported only there).
* **Layers**: a filter by kind or name, a row for the background of the menu, the commands of the menu on a
  right click, and buttons to duplicate and delete the selected layers.
* **Graphic effects of the menus** ([issue 19](https://github.com/pprriieeuurr/BDStyler/issues/19)): an
  **outline** around a text (up to 50 pixels), a **shadow** under a text or a shape (color, offset up to 200
  pixels each way, blur up to 50), a **gradient** in a shape at any angle, a shape **turned by any angle**
  (rectangles and ellipses included, about the centre of its box) and an image made more or less **opaque**.
  They are drawn into the background picture of the menu (buttons have none), follow the menu when its format
  changes between 1080p and 720p, and count in the color palette only while they are on. The qualification
  disc shows some, with a line **A4** in its checklist.
* **Android: the window of 2.0 on a tablet.** In a window at least 840 dp wide and 480 dp high (typically a
  tablet in landscape), the project editor is the window of the computer redrawn for a finger: title bar with
  a File menu and the search of commands, toolbar, side panel, inspector, status bar, zoom from 5 to 800 %,
  keyboard shortcuts, a disc gauge that opens the compilation, and the appearance (dark, light, system).
  Smaller windows, phones included, keep the screens they had; the same APK serves both.
* **Android: the graphic effects**, on phones and tablets, with the same limits as on the computer; discs
  compiled on the device include them.

### Changed

* **The File view**, a full window as in the ribbon of 1.x (Home, New, Open, the project and its disc, the
  Preferences), is drawn anew and also takes the place of the **New project** dialog of the classic
  interface: it opens at startup when no project is opened. Its **New** page has a box that searches the
  templates by name and description.
* **The search of commands** (Alt+Q), which only the ribbon interface of 1.x had, is in the window for
  everyone.
* **A shape that goes partly beyond its menu is cut at the edge** instead of stopping the compilation, and a
  shape that is turned keeps its box and turns about its centre (at a quarter turn too, where 1.x made it
  fill its box). Rectangles and ellipses, which ignored their rotation, turn.
* **The menu editor looks different**: the selection, the button numbers, the safe areas, the rulers and the
  grid; the menu casts a shadow on the editor, is outlined while image files are dragged over it and is fitted
  to the window again when it changes size.
* **The dialogs have a new design.** The Compile dialog counts errors and warnings, draws the estimated size
  against the disc and colors the progress bar by the result; the Burn dialog shows the image in a card and its
  options in a grid. A plain-color background of a menu has an **Opacity** slider, and with nothing selected the
  **Style** tab shows the colors of the project.
* **The disc gauge** is in the toolbar, names the disc type and picture format, and is drawn in the main color
  below 90 % (green until now; a warm main color keeps green).
* **Android**: the rotation is a number stepped by 15 degrees; **X**, **Y**, **Width** and **Height** accept a
  shape that goes beyond the menu, each field being its own undo step; the subtitle offset opens a keyboard
  that has a minus sign; on a wide screen the first screen is a centered column.

### Removed

* The ribbon (and Ctrl+F1, which folded it) and the classic interface, with its menu bar on Windows and Linux
  (macOS keeps one), its toolbars, its panels that could be moved and floated and its tabs of open menus; the
  command and the preference that switched between the two.
* The Alt+letter keys of the classic menus and ribbon tabs (but for the **File** button).
* **Buttons for some commands**: Cut, Copy, Paste and Select all, Rename, Delete and Set as main menu, and
  Delete title are reached by a right click, a keyboard shortcut or the search of commands (and the menu bar
  on macOS).

### Fixed

Defects of 1.6.0, corrected here (the first two are also corrected in 1.6.1, 1.5.2 and 1.4.6, the two of
the Burn the disc window in 1.6.2, 1.5.3 and 1.4.7):

* A command chosen in the search of commands of the ribbon with the arrow keys and Enter ran twice ("New
  menu" added two menus): it runs once.
* An element locked while it was selected kept its handles, and dragging one resized it: the handles now
  follow the lock.
* Return typed in a field of the **Burn the disc** window, the number of **Copies** for instance, started the
  burn at once, for good on a blank disc: it only takes the value now, and the **Burn** button answers Return
  when it has the focus.
* When a burn started, the focus went to **Stop the burn**: a single Return or Space stopped it without a
  question, and lost a blank disc whose writing had begun. The focus goes to the log now; Tab reaches the
  button, and Esc still asks.
* The Simulation still drew the grid, the safe areas and the outline of the menu.
* The grid could not be seen on a light plain-color background.
* The menu no longer filled the editor after the picture format of the disc changed (1080p to 720p, for
  instance): it is fitted again.
* The warnings of the audio and subtitle settings did not follow a change between light and dark.
* A long message from the burning tool could make the Burn dialog taller than the screen.
* Importing twice the same template saved by an earlier version added a second copy.
* The About box said that discs had been read by one player: two have.
* Android: a border wider than a side of its rectangle or ellipse was cut in the menu being edited; the
  settings of a subtitle track were squeezed into a narrow column.

### Since 2.0.0rc1

Made while this release was prepared: in the **Burn the disc** window, a key pressed in passing no longer
starts or stops a burn (see Fixed); and the tablet window (1.6.0 has none) has two corrections: choosing a
missing video in the **Compile** window opened the list of videos behind it, and the reason why an element
cannot be drawn was not written. Those two are compiled, **not run on a tablet**.

### Compatibility

Projects and templates are at **schema 7**: every version before 2.0.0rc1, 1.0 to 1.6 and the three betas,
refuses them (“more recent”). A project or a template of any earlier version opens in 2.0.0 and looks the
same. **A file of 2.0.0b3 says schema 6**, as those of 1.5 and 1.6 do: open it in 2.0.0, not in 1.5 or 1.6,
which drop its effects, or refuse it when a shape is turned by another angle than a quarter turn
([the project file](docs/reference/project-file.md)). Elements copied in a window of 1.x can be pasted into
2.0.0; a window of 1.x ignores what 2.0.0 copies. Installed over a version 1, a beta or the release
candidate, 2.0.0 is meant to replace it, and it keeps its preferences.

## 2.0.0rc1 — 2026-12-18

The first release candidate of 2.0: the one window that replaces the two interfaces of 1.x, with its light
mode, its window for an Android tablet and the graphic effects of the menus of the betas, **and everything
that the stable line made since the first beta**: 1.4.4, 1.4.5, 1.5.0, 1.5.1 and 1.6.0 are merged into it
(their entries are below). **The discs it writes are those of 1.6.0, the latest stable version**, but for
the pictures of the menus that use an effect. It has all that the stable line added: the forced copy of a
film that starts on a picture that is not an IDR one, the chapters on the key pictures of a film made with
open GOPs, the title that starts the disc, the look of the subtitles, the picture subtitles of DVDs and TV
recordings, the ASS, SSA and WebVTT files. Those entries speak of the two interfaces of 1.x: in the window of 2.0, read the **Title** pane as the
**Title** tab, the ribbon as the toolbar and the File view, and a menu of the classic interface as the
command search or a right-click.

It also corrects what the third beta showed and what an independent review of this release found (see
Fixed and Changed), and changes the project
file: it is now at **schema 7**, since 1.5.0 and 2.0.0b3 had both taken schema 6. **A project saved by
2.0.0rc1 no longer opens in 1.x, nor in the betas**, so keep a copy of the projects that you still want to
open there; and **a project saved by 2.0.0b3 is to be opened by this version, not by 1.5 or 1.6**, which
would open it as one of theirs, without its effects. **Not tried yet**: **no player has played a disc made by
2.0**, none has shown a menu with these effects, and none has played what 1.5.0 and 1.6.0 added; the Android
application has run on a tablet (the window of 2.0, in its third beta) but its screens of this release were
compiled, not run, and not on a phone; the texts of the guide and of the interface that are new in English,
German, Spanish and Italian have **not been reviewed by a native speaker**. It is a release candidate, to
try and to report what is missing or wrong: 1.6.0 is still the latest stable version. Its installers
replace a 1.x version or a beta, and it shares their preferences.

### Changed

* **The appearance is the system's until you choose one** (it was the dark one by default in the betas): the
  window takes the light or the dark mode that the system is in, and changes with it. What you chose
  (**Appearance** in the Preferences, **View** at the bottom of the window, the search of commands) is
  kept as it was; a system that says nothing (a Linux without a desktop that tells, a window made without a
  screen) is still taken for a dark one. The window of 2.0 on an Android tablet does the same.
* **The project file is now at schema 7.** Release 1.5.0 gave schema 6 to the look of the subtitles, and
  2.0.0b3 had already given it to the graphic effects of the menus: a file of one could not be told from a
  file of the other. Schema 7 holds both, with the shapes turned about the centre of their box. A project or a
  template of 1.x (any line), of 2.0.0b1 or of 2.0.0b2 opens as before and looks the same, and so does one
  of 1.5 or 1.6: a shape turned a quarter turn gets, as it opens, the box that gives the same picture (see
  2.0.0b3), a rectangle or an ellipse forgets the rotation that it ignored. A file of 2.0.0b3, which says
  schema 6 and has its effects, is read as it was written: its shapes are not turned a second time, which
  the effects in its shapes tell. A file or a template saved by this version says schema 7, which every
  earlier version refuses (“more recent”) instead of opening it without what it holds: 1.5, 1.6 and
  2.0.0b3 know schema 6 at most, the first two betas schema 5 at most. A template of this version is
  refused the same way when an earlier version imports it, and is not listed by one that reads a folder of
  templates. The same goes for the copies of **Copy** and **Paste** between two windows of different
  versions, as in 2.0.0b3.
* **The window of 2.0 has what 1.4.4 to 1.6.0 added to the two interfaces of 1.x**: the Compile disc and
  Burn the disc dialogs, the diagnosis and the report of a crash hold on a small screen (issue 32: a window
  is never taller or wider than the room that the screen leaves, the settings scroll and the log gives way,
  and the main window comes back inside the screen if it was kept on another one or is larger than this
  one); the **Compile disc** dialog has the look of the subtitles in a second column, with its preview; the
  **Title** tab has **Play when the disc starts** (the first row of **Playback**), the right-click menu of a
  title has it too, the left pane says **starts the disc** on that title, and marks it with the sign of play at the end of its
  row, and the **Info** page of the File
  view says **When the disc starts**; the subtitles of a title have their **Settings of the selected
  track** (color, size, offset, forced track, kept styles of an ASS or SSA track), **Add…** for SRT, ASS,
  SSA and WebVTT files, and the picture tracks of DVDs and TV recordings that are converted. Deleting the
  title or the menu that starts the disc gives the start back to the main menu, in the same step of
  **Undo**. The Android application has the ones that concern its screens: the settings of each subtitle
  track and the adding of subtitle files, in the **Titles** tab of a phone and in the **Title** tab of the
  inspector of a tablet, and the choice of what plays when the disc starts, in its **Disc** tab (on a tablet,
  in the **Compile disc** dialog), as before.

### Fixed

* **An element that is locked no longer keeps its handles** (the eight squares that resize it), and one that
  is unlocked while it is selected gets them at once. Only the selection used to put them there: an element
  locked while it was selected kept its handles, and a drag of one of them resized an element whose lock says
  that it stays as it is; one unlocked while it was selected had none until it was selected again. The
  handles now follow the lock whoever changes it (the **Properties** tab, the layers, **Undo** and
  **Redo**), and a handle ignores a press on a locked element. The Android editors draw their handles from the
  state of the element and were not concerned. **1.6.0 and the earlier 1.x versions have the same defect**:
  they are not fixed there.
* **The toolbar of the window on an Android tablet no longer cuts the names of its groups** (**Add**, **Media
  & menus**, **Arrange**, at the foot of the bar), a capture of the third beta on a tablet showed it. A text
  that gives only its size has the line of 24 sp of the theme, so a button of the bar (its icon, its name)
  and the name of its group asked for 80 dp or more in a bar fixed at 72 dp. The names now have lines of
  their own (14 sp for a button, 12 sp for a group), which fit the bar of the computer, and the bar grows
  with a larger font in place of cutting what does not fit. The name of the project and its state, one over
  the other in the title bar, have their own lines too (18 and 14 sp, in place of 24 sp each). The same capture showed the card of the chosen
  menu in the left panel cutting its name (“Menu princi…”) and the mention of the main menu under it: its
  **⋯** button took a column of its own, which left 48 dp to the text of a panel of 256 dp. It now stands
  on the line of the name: the mention of the main menu has the whole width of the card's text (102 dp), and
  the name has 58 dp beside the button, on two lines, so **a long name is still cut** (a long touch on the
  card opens the same menu). Compiled and tested without a device (the sizes are checked by a test),
  **not run on a tablet since**.
* **The settings of a subtitle track no longer lose the end of their last paragraph.** In the **Title** tab,
  selecting a picture track and then a text one (or the other way round) gave the settings sentences that the
  panel had not made room for: the paragraph that closes the section was cut at its foot, in a panel from 320
  to 450 px wide.
* **The sentences of the settings of a subtitle track, and the one that says that the original sound cannot be
  kept, follow the appearance** when it changes between light and dark: they kept the tone of warnings of the
  mode that the window had when it was built, hard to read on the other one.
* **The dialog of an unexpected error is as wide as its three buttons ask**: at its least width (640 px) they
  cut their words in French and in Spanish, and in Italian and in German with wide fonts.
* **The Burn the disc dialog opens as high as its content where the system draws the title bar** (Linux and
  macOS): it kept the room of its own header, hidden there, as an empty band above its buttons (39 px). A long
  message from a tool can no longer make it taller than the screen.
* **On Android, the settings of a subtitle track have the whole width** (the look, the offset, the forced
  flag, the styles of an ASS or SSA file, since 1.5.0): beside the checkbox and the buttons of the track they
  had a narrow column, now they stand under its row, on a phone and in the inspector of a tablet. The sentence
  that says how to reach a negative offset said that the number keyboard has no minus sign, when the field
  opens the keyboard of letters, which has one: it now says to type the minus sign first, in the five
  languages. **1.5.0 and 1.6.0 have the narrow column** (not the wrong sentence: their field opens the number
  keyboard). Compiled, **not run on a device**.

### Compatibility

Projects are at schema 7. A project or a template of any earlier version, a file of 2.0.0b3 and its effects
included, opens in 2.0.0rc1 and looks the same: the pictures of the menus of a project made without any
effect do not change by a pixel. Saved again, it says schema 7, which **no earlier version opens**: 1.0 to 1.6
and the three betas refuse it (“more recent”). The same goes for a template. **A file of 2.0.0b3 says
schema 6**, as the files of 1.5 and 1.6 do, so these two open it, but they know none of its effects: they
drop them, and draw its shapes the old way, when they save it again. Open it in 2.0.0rc1 first
([the project file](docs/reference/project-file.md)).

## 2.0.0b3 — 2026-12-17

The third beta of 2.0: the **graphic effects** of the elements of a menu
([issue 19](https://github.com/pprriieeuurr/BDStyler/issues/19)) — an outline around a text, a shadow under a
text or a shape, a gradient in a shape, a shape turned by any angle, an image made more or less opaque — in
the window of 2.0, and in the Android application, on a phone and on a tablet. They are drawn into the
background picture of the menu, with the element that has them; the buttons have none. They were made on the
1.4 line and are in no stable version yet: 1.4.3 is still the latest. **A project made without any effect
makes the same disc as in 2.0.0b2**: the pictures of its menus do not change by a pixel, the shapes that it
had turned by a quarter included. **A project saved by 2.0.0b3 no longer opens in 1.x, nor in the first two
betas**: the project file is at **schema 6** (see Changed), so keep a copy of the projects that you still want
to open there. **Not tried yet**: **no player has shown a menu with these effects** (the qualification disc
now has some to look at); the screens of the Android application that edit them were compiled, **never run on
a phone or on a tablet**; the new texts in English, German, Spanish and Italian, in the interface and in the
guide, have **not been reviewed by a native speaker**. It is a beta, to try and to report what is missing or
wrong. Its installers replace a 1.x version or an earlier beta, and it shares their preferences.

### Added

* **Menu editor: an outline around a text** (**Outline** and **Outline thickness**, on the **Style** tab of
  the inspector): a line of the chosen color around each letter, up to 50 pixels wide. The letters are drawn over
  it as before: a text that is not opaque shows its outline through.
* **Menu editor: a shadow under a text or a shape** (**Shadow**, with **Shadow color**, **Horizontal
  offset**, **Vertical offset** and **Blur**, on the **Style** tab): the outline of the letters or of the shape — the outline of a
  text and the border of a shape with it —, in one color, moved by up to 200 pixels each way and blurred over
  up to 50 pixels. A new shadow is a black at 60 % of opacity, 4 pixels to the right and down, blurred over
  6 pixels.
* **Menu editor: a gradient in a shape** (**Gradient**, with **End color** and **Gradient angle**, on the **Style** tab): the
  inside of the shape goes from its **Fill** color to the end color, opacity included, along the angle
  chosen (0°: from left to right; 90°: from top to bottom). The gradient turns with its shape; the border
  keeps its color.
* **Menu editor: a shape turned by any angle** (**Rotation**, on the **Properties** tab next to the **Type**, 0 to 359
  degrees, in place of the four quarter turns), about the centre of its box, rectangles and ellipses included. A turned shape may go
  beyond its box, and what goes beyond the menu is cut off; its selection frame and its handles turn with
  it. Turning a shape never stops a disc from being made: the check of the frame does not read the angle
  of a shape, and refuses only a shape that is wholly outside the menu, when neither its box nor the box
  that it fills at a quarter turn has a part in it. Only these two boxes are read, so a shape that passes
  may show nothing on the disc, and one with a corner in the menu may be refused. A selection whose box is
  larger than the menu, as such shapes can make it, is dragged against the top or left edge of the menu,
  but no further than the place where an element would leave the frame, and never back past the place
  where the mouse was pressed: an element that the check of the frame accepted when the mouse was pressed
  is never refused after the drag.
* **Menu editor: the opacity of an image** (**Opacity**, 0 to 100 %, on the **Style** tab, which an image has now): the picture is blended with what is
  under it; at 0 % it is not drawn.
* Each of these is one step of **Undo**. What the editor shows inside the menu is what
  is burned: the effects are worked out once (`core/effects.py`) for the painter of the computer and for
  the one of the Android application, which draws without Qt.
* **Android: the same effects**, on the phone and on the tablet (on the **Style** tab of its inspector, the
  rotation on the **Properties** tab), with the same fields and the same limits as on the computer, in the
  properties of a text, an image and a shape, and the menu drawn with them; the **−** and **+** buttons of an angle go
  round, from 345 on to 0 and back. A shape turned by another angle than a quarter turn keeps, on the
  phone and on the tablet, the frame of its box before it turns. The fields **X**, **Y**, **Width** and **Height** admit
  what they show, as on the computer: a shape turned a quarter turn may start above the menu or stand
  taller than it, one step of **+** takes a band that starts 420 pixels above the menu 10 pixels down
  and **−** takes it back. A number typed digit by digit (−300, 1500) ends where the same number typed
  at once ends. **X** and **Y** open the keyboard of letters too while the item starts before the menu,
  for the minus sign. The box stays inside the menu, around it when it is longer, or no further beyond
  it than it already was (where the computer's **X** goes up to the width of the menu, and **Y** to its
  height); a text, an image or a button that already lies beyond the frame stays where it is when one
  number of its place or size is changed, as a shape does, and is not brought back inside. As on the
  computer, a number may take a shape wholly beyond the menu (a band that starts 420 pixels above it,
  made 300 high), and the check of the frame then refuses the disc with its usual error. The handle of
  the canvas offers no side that the editor would cut when the finger is lifted. The digits and the
  steps of one field are one step of **Undo**, another field is another step. A button may be offered
  and give nothing, or less than a step: at an edge of the menu (an item that reaches the far edge, goes
  beyond it or is longer than the menu gets nothing, one that ends a few pixels short of it gets what is
  left), at 0 or, for a side, at 1, where the step stops, and after a change that the field did not
  make, such as a drag. After a step cut short at an end, the other button makes a whole step, and the
  number is not the one it was. Never run on a phone or on a tablet.
* **Qualification disc: a star and a word on the main menu** — the star turned by 15 degrees, with a
  gradient and a blurred shadow, the word "EFFETS" with an outline — and a line **A4** in the checklist that
  says what to look at ([QUALIFICATION](docs/QUALIFICATION.md)). The discs made before do not have them.
* **720p discs (experimental, 1.3.0): the effects follow the menu when the video format changes.** The
  width of an outline, the offsets of a shadow and its blur are scaled with the rest of the menu, by 2/3
  to 1280 × 720 and by 3/2 back, to the nearest pixel (a shadow moved to the left stays the mirror of one
  moved as far to the right), and going up no further than the properties offer (50, 200 and 50 pixels);
  the angles, the opacity of an image and the colors are kept. A shape turned a quarter turn is scaled by
  the box it fills, as 1.3 scaled it.

### Changed

* **The project file is now at schema 6**, which holds the effects of the elements and a `rotation` of any
  angle. Projects and templates of earlier versions open as before and look the same; a file saved by this
  version is refused by every earlier one (1.4.3 and the 1.x lines before it, 2.0.0b1 and 2.0.0b2: "more
  recent") instead of being opened without its effects and with its turned shapes drawn another way.
* **A shape turns about the centre of its box**, at a quarter turn as at any other angle. Until now a
  shape turned by 90 or 270 degrees was made to fill its box. A project of an earlier version gets, when it
  opens, the box that gives the same picture: the one of the shape before it turns (in the file, a width of
  300 and a height of 100 become 100 and 300, around the same centre). Such a shape is still placed by the
  box that it fills: that box is the one that **X**, **Y**, **Width** and **Height** show, stays inside the
  menu, snaps, and is aligned and distributed, as before.
* **Rectangles and ellipses turn too.** They ignored their rotation: one that an earlier project gave them
  is forgotten when the project opens, so that they look the same.
* **Color palette, color schemes**: the color of an outline, of a shadow or of the end of a gradient counts
  among the colors of the menus only while that effect is on. Switched off, it is not listed in the palette,
  a color replaced leaves it alone, and so does a color scheme of the template (unless the template itself
  had that effect on, which none of BDStyler's has).
* **Copy and paste between two windows of different versions**: elements copied in a window of an earlier
  version are pasted as they looked there, as when its project is opened; a window of an earlier version
  ignores what this version copies (**Paste** does nothing there).

### Fixed

* **On Android, a border wider than a side of its rectangle or its ellipse was cut at the box of the
  shape** in the menu shown while it is edited, a known problem of 1.3.1: the picture of a shape is now as
  large as what it draws, so the phone and the tablet show the whole border, as the compiled disc has it. The border of
  a button too wide for it is still cut there. Never run on a phone or on a tablet.

### Compatibility

Projects are at schema 6. A project or a template of an earlier version opens as before, with none of the
effects, and its menus are drawn exactly as that version drew them; saved again, it is a schema 6 file,
which BDStyler 1.4.3 and earlier refuse to open, the 1.4, 1.3, 1.2, 1.1 and 1.0 lines included, and so do
2.0.0b1 and 2.0.0b2. So is a
template saved or exported by this version. In a project file, a `rotation` that is not a whole number
from 0 to 359 is refused when the file opens, like an outline, an offset, a blur or an opacity beyond its
limits ([the project file](docs/reference/project-file.md)). A shape that goes partly beyond its menu —
numbers typed in **X**, **Y**, **Width** or **Height** could put it there, as could a project file written
by hand — was an error of the checks in the earlier versions: it is now drawn, cut at the edge of the
menu.

## 2.0.0b2 — 2026-12-16

The second beta of 2.0: a **light mode**, the window of 2.0 on an **Android tablet**, and the fixes that
the stable line made after the first beta, which was built on 1.4.0 (1.4.1, 1.4.2 and 1.4.3, below). What
is written on a disc does not change: 2.0.0b2 makes the disc 1.4.3 makes. It is a beta, to try and to
report what is missing or wrong: 1.4.3 is the latest stable version. Its installers replace a 1.x version
or the first beta, and it shares their preferences; the project files are the same, so a project saved
by 2.0.0b2 opens in 1.3 and 1.4 (not in 1.2 and earlier, which already refuse those of 1.3 and 1.4).

### Added

* **A light mode.** The window of 2.0 is dark, as in 2.0.0b1, or **light**, or whichever the system is in:
  **Appearance** in the Preferences, **View › Appearance** at the bottom of the window, or the search of
  commands (*Dark mode*, *Light mode*, *System mode*). With **Follow the system**, the window changes as
  the system goes from light to dark and back, and it starts in the mode the system is in. The main color
  works in both modes and is kept readable in each. The choice is the `appearance` of the preferences
  file ([Files and settings](docs/advanced-guide/06-files-and-settings.md)).
* **The window of 2.0 on an Android tablet.** In a window at least 840 dp wide and 480 dp high (a tablet
  held in landscape), the project editor of the Android application is no longer the three tabs of the
  phone but the window of 2.0, redrawn in Compose for a finger: a title bar with the **File** menu,
  undo, redo, save and the search of commands; a toolbar that adds elements, videos and menus, arranges
  the selection and shows how full the disc may get, with the button that opens the compilation; on the
  left the menus (as small pictures), the titles and the layers (with an eye, a padlock and a filter by
  kind); in the middle the menu, which a pinch zooms from 5 % to 800 %; on the right the inspector
  (properties, title, navigation, style); and a status bar with the zoom, the menu shown and **View**,
  which chooses **Dark** (the default), **Light** or **Follow the system**. It makes the same changes as
  the editor of the phone, to the same files, through the same engine (`Editor.usage()` is new: the
  gauge of the disc). Not there, compared with the computer, among other things: selecting several
  elements, copy and paste between menus, your own templates, the grid and the safe areas, the rulers
  and guides, grouping and distributing elements, the simulation, burning, and a main color other than
  blue. The size of the window decides, not the device: a phone in landscape is usually under 480 dp
  high, and a tablet held upright or in split screen usually under 840 dp wide, so they keep the three
  tabs. On a tablet the whole application (the list of projects, the videos, the licenses) takes the
  colors of the window. **No tablet has run it**: its screens are compiled and checked by lint, and its
  colors, its icons and what it asks of the engine are tested, but its layout, its gestures and its
  looks have never been seen on a screen. The same APK serves phones and tablets.

### Fixed

* **The forced copy of 1.4.1 is in the list of titles of the window of 2.0.** The list judges each title
  against the disc of the project, and says what the option **Force the copy (at your own risk)** of the
  **Title** tab does ([#30](https://github.com/pprriieeuurr/BDStyler/issues/30)): a copy that goes onto
  the disc as it is, whatever the checks of a copy say of it, has an amber square before its name and the
  words **forced copy** before its length; a copy that the disc cannot take (another size or frame rate
  than the disc's, a deinterlacing asked for) has a red triangle and **forced copy impossible**, because
  the compilation would stop. The list follows the box, the choice of encoding and the format of the
  disc at once, on undo and redo too, as the **Analysis** line of the tab does.
* **The fix of 1.4.2 is in the menu editor of the window of 2.0, with the menu of the layers.** A
  gesture whose release never came (a right click while the left button is held, another window, a
  dialog) is given up before the menu of a right click opens, on the layers list as on the canvas.
* **The progress bar of the compilation of 1.4.3**: it moves while a video whose copy was refused is
  encoded again, instead of standing at 80 % while the compilation seems stuck (the engine is the same
  in the window of 2.0 and in the Android application).

## 2.0.0b1 — 2026-12-16

The first beta of 2.0: **a new interface**, the same on Windows, Linux and macOS, which replaces both
interfaces of 1.x, the modern one (the ribbon) and the classic one (the menu bar). What is written on a
disc does not change: 2.0.0b1 makes the disc 1.4.0 makes. The Android application keeps its own screens.
It is a beta, to try and to report what is missing or wrong: 1.4.0 stays the latest stable version. Its
installers replace a 1.x version, and it shares its preferences; the project files are the same, so a
project saved by 2.0.0b1 opens in 1.3 and 1.4 (not in 1.2 and earlier, which already refuse those of 1.3
and 1.4).

### Changed

* **One window**, dark on every system: a title bar with the **File** button, saving, undo and redo, the
  **Edit** / **Simulation** switch and the search of commands (Alt+Q); a toolbar that adds elements,
  videos and menus, arranges the selection, shows how full the disc may get, compiles it and burns an
  image or a folder; on the left the menus (as pictures), the titles and the layers; on the right the
  **Properties**, **Title**, **Navigation** and **Style** tabs; at the bottom the **View** menu and the
  zoom.
* **The File view** holds what the File view of the ribbon and the *New project* dialog of the classic
  interface held: the templates and their color schemes, the recent projects, and the project and its
  disc (information, save, compile, burn, diagnose).
* **On Windows, BDStyler draws its own title bar**; a preference gives the one of the system back.
* The dialogs (compile, burn, diagnosis, preferences, color palette…) have the look of the new interface.

### Added

* **A Blu-ray check of the project**, in the **Info** section of the properties of a menu (select nothing
  to see it): ready, or needs fixing, with a **Details** button that lists what to fix before compiling and
  the warnings.
* **A filter of the layers**, and a row for the background of the menu.
* **A right click on the layers**, with the commands of the canvas, and buttons to duplicate and delete
  the selected layers in their heading.

### Removed

* The ribbon (folded with Ctrl+F1) and the classic interface, with its menu bar (macOS keeps a menu bar
  at the top of the screen, with most of the commands), toolbars, dock panels and tabs of menus; the
  command that switched from one interface to the other; and the choice between the two in the
  Preferences (a choice made in a 1.x version stays in the preferences, for that version).

### Fixed

* **A command chosen in the search of commands with the arrow keys and Enter ran twice** ("New menu"
  added two menus, "Grid" turned itself on and off): it runs once. 1.4.0 does it, and the earlier 1.x
  versions have the same code.

## 1.6.15 — 2026-12-29

A fix, that of 2.9.1: a video whose sound starts before its picture lost its last moment, and its chapters came early. The
project file and the `.bdtemplate` file do not change.

### Fixed

* **A video whose sound starts before its picture** (a television capture in a `.ts`, for example) keeps the
  end of its picture, and its chapters fall on the pictures that the chapter editor shows: they came that much
  early, and the last moment of the film was missing. If you typed chapters later to make up for it, move them
  back. A copy without re-encoding of such an MP4 or MKV video no longer puts its chapters late by that much.
  Compile such a disc again.

## 1.6.14 — 2026-12-28

Fixes: PGS subtitles of a `.ts`, `.m2ts` or `.mts` video could show a few seconds early, a movie with many sound
and subtitle tracks failed after all its encoding, and console windows opened while a disc was compiled on
Windows. They are those of 2.8.2. The project file and the `.bdtemplate` file do not change.

### Fixed

* **PGS subtitles taken from a `.ts`, `.m2ts` or `.mts` video no longer show a few seconds early** when the
  first one comes in the first seconds of the video (since 1.1.1): compile such a disc again.
* **A movie with many sound and subtitle tracks now compiles.** Such a movie (7 sounds and 10 subtitles
  could be enough) failed after all its encoding, with `IndexError: index out of range` or a track said to
  be missing from its clip: the table of its streams (the PMT) runs over one transport packet, and
  the library that writes the disc (`bdmvkit` 0.8.0) read the first one only. BDStyler now reads it whole, and
  marks the DTS-HD tracks in it whatever its length. The **Diagnose a disc** check of such a clip reads it
  whole too. Such a disc has not been tried on a player.
* **No more than 32 sound tracks per title**, the most that a Blu-ray title holds, as for the subtitles: the
  checked tracks after the thirty-second are left out of the disc, with a warning before the compilation
  starts; the report of the analysis, and the track list of the title (on a computer as on Android), say
  which ones.
* **Many AC-3 sounds leave the picture less of the stream**: past 5.76 Mbit/s of them together (nine of
  640 kbit/s; a copied track counts for 640 whatever its rate), the peak rate of the picture is what their
  rates leave of a disc's stream, its packet headers counted (36.8 Mbit/s with twelve sounds of 640 kbit/s),
  instead of 40 Mbit/s, which could go over with them. A video copied without re-encoding that announces
  more is now re-encoded, unless the copy is forced.
* **No console window opens any more on Windows** while videos are analyzed and a disc is compiled:
  ffmpeg and ffprobe, those that the disc library starts too, run without a window of their own.
* **A compilation stopped with Ctrl+C in `bdstyler-cli` while a menu is encoded** is reported as
  cancelled, not as failed.

## 1.6.13 — 2026-12-28

Fixes: **Copy without re-encoding** wrote a video that its file says to turn sideways or upside down, and a menu
with music could end in silence, cut its music or repeat only a part of it. The project file and the
`.bdtemplate` file do not change.

### Fixed

* **A video that its file says to turn is no longer copied sideways or upside down.** A phone records a video
  held upright, or upside down, with pictures stored as the sensor sees them and a note in the file for players to
  turn them. **Copy without re-encoding** took those pictures as they are stored, onto a disc that has no such
  note, and said nothing: it now encodes such a video, which turns it, and says why. A forced copy stops the
  compilation with that reason before anything is written.
  Videos that are encoded were always turned. Compile again a disc with such a video.
* **A menu with music could end in silence, or cut the music**, when the header of its sound file tells a wrong
  length (some AAC or MP3 files, music taken from a video): a music that lasts five minutes or more by that
  header, on a disc without **Normalize the volume**, was given to the disc as it is. It is now written to the
  working folder first, and the menu lasts what the music plays. How many times a music is repeated still comes
  from that header, so a header that overstates the length can make a menu shorter than five minutes. Compile
  again a disc with such a music.
* **A menu music made of several sounds put end to end** (a chained Ogg or Opus file, FLAC files glued
  together) is now repeated whole: only a part of it was repeated, which could make a menu much shorter than
  five minutes. (Of a chained Ogg or Opus file whose parts differ in number of channels or sample rate, only
  the first part is used, as ffmpeg reads no further; a chained Opus file that ffmpeg gives no length for,
  such as a long one, is still refused.) Compile again a disc with such a music.

## 1.6.12 — 2026-12-28

Two fixes: **Copy without re-encoding** with **Force the copy (at your own risk)**, for videos coded as field
pictures, and a text that lost its no-break spaces when edited. The project file and the `.bdtemplate` file do
not change.

### Changed

* **A forced copy of field pictures whose times do not step by whole frames now stops the compilation**, and
  says around where: some Matroska files that ffmpeg made from such a recording (the discs that BDStyler wrote
  from them had broken picture times), or a damaged recording that lost the first field of a frame. Untick
  **Force the copy**, and the video is re-encoded.

### Fixed

* **A forced copy of a video coded as field pictures (PAFF) could play at twice its speed**, its sound at the
  right one: most such sources give ffmpeg one packet for each field, and BDStyler now puts the two fields of
  each frame back in one packet, as a disc has them. Not tried on a player. It is not what [issue
  41](https://github.com/pprriieeuurr/BDStyler/issues/41) reports on an Xbox One, as was first supposed:
  that copy was not forced.
* **A Matroska file that holds both fields of each frame in one block could not be force-copied**: it was
  refused at its first picture. It is now copied.
* **The warning of such a copy, and the reasons of a refusal, measured it field by field**: twice as many B
  pictures in a row as it has, and half a frame too much between two key pictures (20 ms at 25 frames a
  second, 17 ms at 29.97).
* **A no-break space in a text element** (as French typography writes it before a colon) became an ordinary
  space once the text was edited.

## 1.6.11 — 2026-12-27

Fixes of 2.6.1 and 2.6.0 that apply to this line. The project file and the `.bdtemplate` file do not change.

### Fixed

* **In the panel of a title** (a chapter's name or time, the language of a track, the offset of a subtitle
  track), what was being typed was dropped when the panel was filled again: an undo or a redo, the elements
  of a menu reordered or grouped, a menu added, the default button deleted. It now stays with its chapter or
  its track, even when the rows move, and it is dropped only if that is gone, if the track is no longer
  burned, or if the value itself has changed meanwhile.
* **It could be written to another chapter or track**: after an undo that removed a row above or gave a
  title its previous video back, what was typed on in a cell went to whatever had taken that row.
* **Keys typed on after an Undo had removed the track being typed in** acted on the menu: **Delete** removed
  an element, **B** or **T** added one. The list now keeps them until a cell is chosen.
* **Clicking another chapter or track while typing in a cell** jumped back to the row typed in: **Delete**
  then removed that chapter instead of the one clicked, and an offset went to the wrong subtitle track.
* **Tab from one chapter cell to the next** closed the cell that it had just opened.
* **The selection of the chapter and track lists goes with its chapter or track**: an undo, a redo or a
  new time that moved the rows left it on the same row, and **Delete** then acted on another chapter. A
  chapter that an undo takes away no longer leaves another one selected.
* **Saving, compiling, closing and opening another project now enter first what is still in a field**:
  Ctrl+S and the Save button wrote the project without it, and the window could close without asking.
* **A font family typed without Enter** was lost when the form of its element was taken down (a menu added,
  an element duplicated or added, the simulation), or replaced by an undo of another step.
* **A layer name typed without Enter** was lost when another menu came to the editor while the line stayed
  open: a menu added, a Redo that brings a menu back.
* **A field of a file could go on showing what an Undo had replaced**, when its text had been typed again,
  and choosing that file with **…** then did nothing.
* **An Undo could not be redone** when a layer name was being typed and the Undo made the list of layers
  again (an element added or brought to front, then undone): the name was written after it. It is now
  dropped instead.
* **A layer name being typed** was replaced by the name of its row when the Undo or the Redo button of the
  toolbar changed that row (an element shown again, its former name given back): it is now kept.
* **Switching between the two interfaces** lost a font family, a layer name or a thumbnail instant typed
  and not entered: it is now entered first.

## 1.6.10 — 2026-12-27

Fixes of 2.5.0, for the menus of a disc in Kodi and the room of a forced copy, and one of 2.6.0, for a
series of copies. The project file and the `.bdtemplate` file do not change.

### Fixed

* **Menus in Kodi.** Some menus of a disc that BDStyler wrote did not work in Kodi 21.3: a disc whose first
  menu had no music stayed behind the busy dialog. FFmpeg, which Kodi uses to read the clips, took the menu
  of a clip for an MP3 sound track and waited for it. The clips of the menus now declare it as data, which
  changes nothing else of the disc.
* **Buttons of a menu with music in Kodi.** They acted only after a minute or more. The AC-3 sound that
  BDStyler encodes started 5 ms before its pictures, as the encoder writes it, and libbluray, which Kodi
  reads discs with, drops the packet of sound that starts before them (the first 0.1 s): FFmpeg then read
  far ahead to make sense of what remained of it. Such a sound is now delayed by those few milliseconds.
* **Large buttons with much text.** A very large button full of text could be missing in Kodi: its graphics
  were written in packets too long to announce their length, which libbluray drops (a button with a large
  picture was seen missing so in the development of 2.5.0), and which a set-top player may refuse too. They
  are now cut to fit.

  These corrections were checked with a copy of Kodi 21.3 on Windows on discs of the development version of
  2.5.0, not of this line; not tried on a set-top player, nor with Kodi on Android. The screen that a viewer
  reported with 2.4.0, a chapter page with the buttons of the main menu left on it, was not reproduced.
  **Compile the disc again** to have them: the project does not change.

* **The room of a forced copy.** A forced copy above 40 Mbit/s now counts at its own rate in the room that
  the disc takes. Except with **Fitted to the disc**, it counted at 40 at most, so a disc could be said to
  fit that did not.
* **A series of copies** no longer asks about a refused disc every two seconds when that disc was of another
  make than the one just burned (a rewritable disc holding data, for instance): it waits for the disc to
  leave the drive, then looks at the next one.

## 1.6.9 — 2026-12-26

Fixes of 2.4.1. The project file and the `.bdtemplate` file do not change.

### Fixed

What a field writes when its entry ends (Enter, or the field left): the values typed in the panel of
a title, the instant of a video thumbnail, the file of an image and the background of a menu.

* **The application could close on Redo, without a word**, when a value typed without Enter was
  written while the step was redone. It did, for instance, with the picture or video file of a
  menu's background (a redo that changed that menu), the instant of a thumbnail or the file of an
  image (a redo that removed another menu), and, in the panel of a title, a chapter's name or time,
  the language of a track or the offset of a subtitle (a redo that removed one of several elements
  selected in the menu; this last case in the modern interface only). What no recovery copy held yet
  was lost.
* **On Undo, such a write left the typed value in the project**, where no Undo took it back, and the
  project could even be marked as saved. A value written while a step is undone or redone now comes
  after it, and is dropped if the step removed what it was typed for.
* **An undone value could come back.** The instant of a thumbnail, typed and entered, then undone
  with the field still selected, was written again when the field was left, and the redo was lost.
  The file of an image or the background of a menu, chosen with “…”, could come back too if its
  field was selected again before the Undo. The field of an image also went on showing the undone
  file.
* **A value typed but not entered could go to another element or menu**, or end in an unexpected
  error, in those three fields, when the selection changed while the field was still selected (an
  element duplicated or added from the toolbar, another menu opened). It now goes to the element or
  menu it was typed for, and is dropped if that one is gone.

## 1.6.8 — 2026-12-24

One fix of 2.3.0. The project file and the `.bdtemplate` file do not change.

### Fixed

* **A menu duplicated on Android is a copy of its own** (a fix of 2.3.0). A button that led to its
  own menu now leads to the copy, not to the original; the copy no longer becomes the main menu when
  the project named none; it follows the color variants of the template as its menu does; and a
  second copy gets the next number (**Menu (3)**) rather than the same name twice.

## 1.6.7 — 2026-12-24

One fix of 2.2.1 that the last release of this line did not have. The project file and the `.bdtemplate`
file do not change.

### Fixed

* **The foot of the settings of "Compile disc" shows** (a fix of 2.2.1). Where the settings scrolled sideways (a narrow window
  or screen, or a long path in a message about the disc folder or the image), their last pixels, at the
  bottom of the "Draft mode" box, were hidden with no bar to reach them.

## 1.6.6 — 2026-12-24

The fixes of 2.1.3, 2.2.0 and 2.2.1, and fixes of 2.0.0 that the line had not received, for those who stay on
1.6: the line receives the fixes of the later versions until 2026-12-29, one week after the publication of 2.0.0
([SECURITY](SECURITY.md)). The project file and the `.bdtemplate` file do not change.

### Fixed

* **The Linux packages read videos on recent Linux systems** (a fix of 2.1.3). BDStyler made the ffmpeg and
  ffprobe of the system load its own libraries, which are older there: the two programs did not start
  (``version `GLIBCXX_3.4.32' not found``, for instance), and no video could be read, in the window or by
  `bdstyler-cli`. This was so on most systems newer than Ubuntu 22.04 and Debian 12 on x64, and on a few on
  Arm64 (Ubuntu 26.10, Fedora 43 and 44). If you made the `bdstyler-ffmpeg` folder to get around it, it is no
  longer needed: clear the field under **ffmpeg and ffprobe folder** in **File › Preferences**
  (**Edit › Preferences** in the classic interface), then delete `bdstyler-ffmpeg` from your home folder.
* **Videos added together are put in the order of their names whatever the accents** (a fix of 2.1.3). A letter
  with an accent was sorted after all the others: `Été.mkv` came after `Zoo.mkv`, and `Épisode 2.mkv` after
  `Making of.mkv`. This order decides which slot of a template each video fills, in the window and on Android.
  The accents are now left aside; the Spanish `ñ` is still a letter of its own, after `n`. A name with a
  superscript digit between two numbers, such as `Film 2²3.mkv`, no longer stops the sort with an error (a fix
  of 2.1.0).
* **Key names and words corrected** (a fix of 2.1.3). A simulation calls the Home key by the name that is on the
  keyboard, in French (**Début**, not “Origine”) and in Italian (**Home**, not “Inizio”). In Spanish, the Page
  keys have one name everywhere, **RePág** and **AvPág**. Thirteen Spanish texts, five of them on Android, and
  three Italian ones now address the user as all the others do. Two words were wrong in Spanish.
* **A drag right after a click** (to the system, a double click; a fix of 2.2.0) moved the elements on the
  screen and saved nothing: they were back where they had been at the next change, and the disc was made with
  them there. It now moves them as any drag does, takes a guide lying over an element rather than the element,
  and no longer opens, under the mouse, the hidden pane on the right of the modern interface: a double click now
  brings up the properties when the button is let go. Two quick **Ctrl**+clicks on an element are two clicks,
  one that adds it to the selection and one that takes it out, instead of leaving nothing selected.
* **A selection drawn right after a click** on an empty spot selected nothing, and a drag with the middle button
  right after a middle click did not pan the canvas (a fix of 2.2.0). Both now do what they do after a pause; a
  quick second middle click on an element no longer opens its properties.
* **A click on a guide** could move it (a fix of 2.2.0), by a pixel or a few or onto the grid, and added a step
  to undo: the pixel of the screen under the mouse is often not the pixel of the menu where the guide is. It
  could even remove a guide lying on the edge of the menu. A guide now stays where it is until the mouse moves.
* **F5 pressed during a drag** left the drag to be saved when the button was let go (a fix of 2.2.0), while the
  menu was being simulated, at a place that was not shown. The simulation now gives the drag up, as **Esc**
  does.
* **The label of a button that shows a video is no longer cut at the bottom** (a fix of 2.2.0, finished in
  2.2.1). Under the box that stands for the video, a new button leaves 27 pixels for a line of 48, so the label
  lost its bottom, in the editor and on the disc. Its letters are now as large as that room takes, the same in
  the three states of the button; the font size kept in the project does not change, and other buttons are drawn
  as before. Where that room is less than 1.6 times as high as the letters, a label too long for one line shows
  its first line instead of two cut lines. A font with unusually tall lines, such as Comic Sans MS, can still
  lose a few pixels. Compile again a disc that has such buttons.
* **A picture whose path holds a null character no longer stops the drawing of a menu** (a fix of 2.2.0). Only a
  project file edited by hand can hold such a path. Drawing a menu with a picture of that path stopped with an
  error (`ValueError: stat: embedded null character in path`); the picture is now treated as a file that is
  missing.
* **A second press of Delete in the Titles list no longer deletes what is selected in the menu**
  (a fix of 2.0.0, modern interface). After a title was deleted, no title of the list was current, and the next
  press of **Delete** deleted what was selected in the open menu.
* **The simulation shows the menu without the lines of the editor** (a fix of 2.0.0). The grid, the safe areas
  and the outline of the menu stayed drawn over it when they were shown in the editor.
* **The grid can be seen on a light background** (fixes of 2.0.0 and 2.2.1). Its lines were white on every menu:
  they could not be seen on a white or very light plain color, nor through a clear background on the light theme
  of the modern interface. They are now black there, and stay white elsewhere.
* **The menu fills the editor again after the disc changes between 1080p and 720p** (a fix of 2.0.0), unless you
  set the zoom yourself. It kept the old zoom until the window was resized or **Fit to window** was chosen.
* **The lists of titles and menus stay where you scrolled them** (fixes of 2.0.0 and 2.2.1). A change of the
  project no longer scrolls them back to the current item, nor the project tree of the classic interface. A
  card that was in view stays so when the cards move under it (the panel resized, a menu deleted above it).
* **The warnings under the settings of a sound or a subtitle track follow the light or dark mode**
  (a fix of 2.0.0). After a switch of the system, they stayed in the color of the other mode, hard to read,
  until BDStyler was started again.
* **The Burn the disc window is never taller than the screen** (a fix of 2.0.0). A very long message of a
  burning tool made it taller, and after a burn or a check on a screen of 911 × 512 points with large text it
  could be a few pixels taller too: its buttons were out of reach. The whole message is still in its log; on a
  screen that small, the result of a burn or of a check can cover the last lines of the log.
* **A template saved by an earlier version is imported once** (a fix of 2.0.0). Importing the same file a second
  time added a copy, “Name (2)”; the template that is already there is now found. As in 2.0, a file that differs
  only by the description of the template counts as the same one.
* **The text of the empty Diagnose a disc window is no longer cut** (a fix of 2.0.0).
* **The field for the time of a new chapter shows its format whole** (a fix of 2.0.0); a tooltip says that an
  empty field places the chapter after the last one.
* **About BDStyler counts two players, not one** (a fix of 2.0.0): two set-top players have read the discs.
* **Android: the settings of a subtitle track have the whole width** (a fix of 2.0.0). They were squeezed into a
  narrow column between its checkbox and its buttons, too narrow on a phone for its lists and its offset. They
  now stand under the name and the buttons.

## 1.6.5 — 2026-12-23

The fixes of 2.1.2 for those who stay on 1.6: the line receives the fixes of the later versions until
2026-12-29, one week after the publication of 2.0.0 ([SECURITY](SECURITY.md)). The project file and the
`.bdtemplate` file do not change, and the discs are the same.

### Fixed

* **The look of a subtitle track shows in full in the table of the tracks.** A track with a color or a size
  of its own (since 1.5.0) says it on a second line of its **On disc** cell, but the row kept the height of
  one line: the first line ended in “…”, and the look could only be read in the tool tip. Such a row is now
  two lines tall.
* **The last lines of a very long file name are no longer cut** when another title is chosen in a narrow
  panel.

## 1.6.4 — 2026-12-23

The fixes for those who stay on 1.6: the line receives the fixes of the later versions until
2026-12-29, one week after the publication of 2.0.0 ([SECURITY](SECURITY.md)). They are those of 2.1.0,
**a security fix first**, for the music of the menus, and the one of 2.1.1, for long file names. The project
file and the `.bdtemplate` file do not change, and the discs are the same, but a music in an unusual format
is now refused.

### Fixed

* **The music of a menu is read only as a sound.** A file named and begun like a sound can be a list that
  sends ffmpeg to other files of the computer, which a template received from someone else could carry. The
  music of a menu is now read first with ffmpeg restricted to formats that hold their sound, and refused if
  that fails, before anything else reads it. Video files used as a music (MP4, MKV, AVI, MPEG, FLV) are
  still read; a music in an unusual format is refused with a message, to be converted to FLAC or MP3.
* **A long file name no longer widens the panel that shows it.** Files are often named in one long word
  (`Holiday.2026.Episode.03.The.Lighthouse.1080p.BluRay.x265.mkv`). The **File** row of a title, and that of
  the music of a menu, asked for room for the whole of it: the panel then scrolled sideways, and the right
  end of its fields was out of view. Such a name now takes several lines, and the name of a title's file is
  still copied as it is written.
* **Names and paths show as they are written**, even those that look like HTML, in the tool tips, in both of
  these rows and in the **Burn the disc** window.
* **`bdstyler-cli validate` no longer crashes** on a project with an SVG picture that holds text.
* **Templates**: one that uses an identifier twice, or holds text that no file can store, is refused when it
  is read; the pictures of your templates are found again when `BDSTYLER_CONFIG_DIR` is a relative path.

## 1.6.3 — 2026-12-22

The fixes for those who stay on 1.6: the line receives the fixes of the later versions until
2026-12-29, one week after the publication of 2.0.0 ([SECURITY](SECURITY.md)). They are the two fixes that
2.0.1 has, for the diagnosis of a disc and for the project editor of the Android application. Nothing changes
in the project file or in what is written on a disc.

### Fixed

* **The diagnosis of a disc made by another tool goes to its end.** **Diagnose a disc** (and
  `bdstyler-cli inspect`) stopped with “not a PMT”, and judged nothing, on a disc whose clips name another
  table before their program, as discs made by other tools can. The menus that a remote shows over a movie,
  which such discs also have, are read too: a movie that has one is described as a movie, no longer as a menu,
  and its playlist is no longer said to be wrong.
* **Android: a button made from the list of the subtitle tracks shows the track that was meant.** In the
  project editor, the number of a track also counted the checked tracks that the disc cannot take (a PGS
  track made for another size of picture, for instance), which are left out of it: the button showed the next
  track, or none. The numbers are those of the disc now, as they were in the window on a computer. A button
  made before keeps its number: choose its track again if the title has such a track.

## 1.6.2 — 2026-12-22

Two fixes of the **Burn the disc** window: a key pressed in passing no longer starts or stops a burn. Every
1.x version with its own burning, since 0.11.0, had both defects; 2.0.0 has the fixes, the 1.5 and 1.4 lines
receive them in releases of their own (1.5.3 and 1.4.7), and the earlier lines, which are no longer
followed, do not ([SECURITY](SECURITY.md)). Nothing changes in the project file or in what is written on a
disc.

### Fixed

* **Return typed in a field of the Burn the disc window no longer starts the burn.** The window gave that
  key to its default button, **Burn**: Return typed in the number of **Copies**, for instance, or pressed
  when the window had just opened (the list of drives has the focus then), started the burn at once, for
  good on a blank disc (a disc that holds data is still asked about first, and the answer is **No** by
  default). It only takes the value now, and the **Burn** button answers Return when it has the focus.
* **A key pressed as a burn starts no longer stops it.** When a burn started, the focus went to **Stop the
  burn**: a single Return or Space stopped it without a question, and lost a blank disc whose writing had
  begun. The focus goes to the log now; Tab reaches the button, and Esc still asks.

## 1.6.1 — 2026-12-22

Two fixes of the editor that came out of the work on 2.0: an element that is locked while it is selected no
longer keeps the handles that resize it, and a command chosen with the arrows and Enter in the command
search of the modern interface runs once instead of twice. Both were in every 1.x version until now (the
second since 0.12.0); 2.0.0rc1 has both fixes, the 1.5 and 1.4 lines receive them in releases of their own
(1.5.2 and 1.4.6), and the earlier lines, which are no longer followed, do not ([SECURITY](SECURITY.md)).
Nothing changes in the project file or in what is written on a disc.

### Fixed

* **Locking an element while it is selected takes its resize handles away** (both interfaces of the
  computer; the Android editor is not concerned). Locking a selected element, with the box **Locked** of the
  **Properties** tab, the padlock of the layers, or Undo and Redo, left its eight handles on the menu, and
  dragging one of them resized the element that the lock was to keep as it is. Unlocking a selected element
  gave no handles back until it was selected again. The handles now follow the lock, and a handle ignores a
  press on a locked element.
* **A command chosen with the arrows and Enter in the command search runs once** (modern interface, since
  0.12.0). The choice reached the search twice, from the field and from the list of results, so a command
  that opens a dialog opened it twice, and a toggle was switched back. A click on a result already ran it
  once.

## 1.6.0 — 2026-12-18

Three changes to what a disc is made of. A video copied without encoding can have its chapters on the I
pictures that open the groups of pictures of a film made with open GOPs, instead of being refused or of
stopping the compilation when two chapters fell on the same IDR picture
([#31](https://github.com/pprriieeuurr/BDStyler/issues/31)); a forced copy of a film that starts on an I
picture that is not an IDR picture is made, by making that picture an IDR picture without encoding
anything again, instead of stopping the compilation
([#33](https://github.com/pprriieeuurr/BDStyler/issues/33)); and the title that starts the disc can be
chosen in the **Title** pane ([#34](https://github.com/pprriieeuurr/BDStyler/issues/34)). **No disc made
with any of the three has been tried on a player.** A disc that copies no video, or only videos that have
IDR pictures at every key point, and whose project does not start with a title, is written as before.
Deleting the title or the menu that starts a disc no longer leaves the disc without a start: the 1.5 and
1.4 lines have that defect and receive the fix in releases of their own (1.5.1 and 1.4.5), the earlier
lines have it and receive nothing more, since the lines are followed for one week now
([SECURITY](SECURITY.md)); of the rest, only one test (see **Changed**) goes to those two.

### Added

* **A title can start the disc: the box “Play when the disc starts”**
  ([#34](https://github.com/pprriieeuurr/BDStyler/issues/34)). A disc starts on its main menu unless its
  project says otherwise, and until now only the project file and the **Disc** tab of the Android editor
  could say so (the **Direct play** template does). In the **Title** pane, the new box **Play when the
  disc starts** (the first row of **Playback**) makes the disc begin with that title, before any menu: an
  intro that the menu follows, or the film itself. Unticking it gives the start back to the main menu,
  and ticking it on another title takes the start from the first one. When the title ends, the disc goes
  where its **At the end** says (the main menu, by default). The command is also in the right-click menu
  of a title, in both interfaces, and, in the modern interface, in the **Selected title** group of the
  **Titles** tab (a toggle button); each change is one step of **Undo**. The left pane writes “starts the
  disc” after the title that starts the disc, and after a menu other than the main one when the disc
  starts on it (the file and the phone can say so, the box does not offer it); a start on a chapter, set
  in the file, shows the box ticked on its title; the information page of the modern **File** view has a
  row **When the disc starts**. The user guide (five languages), the advanced guide and the reference
  describe it, and the qualification document has a section for it (cases R1 to R9, none tried).

* **A forced copy of a film that starts on an I picture that is not an IDR picture is now made instead of
  stopping** ([#33](https://github.com/pprriieeuurr/BDStyler/issues/33)). A film cut in the middle of a
  group of pictures (x264 with `open-gop` leaves such a picture at every key point) used to stop the
  compilation of a forced copy, because a clip must start on an IDR picture. BDStyler now makes that
  first picture an IDR picture without encoding anything again: the headers of its slices are rewritten
  (an IDR slice, its identifier, `frame_num` 0, the order of display 0, the marking of an IDR picture),
  the pictures that follow it in the stream but precede it on the screen (up to 16: they refer to what
  the cut removed, and no decoder shows them) are dropped, and the numbers of the pictures after it are
  made again (`frame_num`, `pic_order_cnt_lsb`, the operations that unmark pictures, the reordering of
  the reference lists) up to the next IDR picture, or to the end of the video if it has none, which is
  usually the case for x264 with `open-gop`. The pictures themselves are never decoded or changed (the
  data of a CABAC slice keeps its bytes; the data of a CAVLC slice moves by whole bytes only, so that the
  samples of an I_PCM macroblock stay where the byte alignment puts them), and from the next IDR picture
  on the clip is copied as it is. The time stamps, the PCR and the random access flags of the pictures
  that stay are kept (the PCR that the dropped pictures carried go with them: see the known limits), and
  the clip still holds a whole number of 6144-byte units. The result is checked by decoding up to 15
  seconds of both clips with ffmpeg before the clip is replaced, and a note says how many pictures were
  dropped and how far the numbers were redone. The step costs about a second for every 40 to 70 MB when
  the whole video is renumbered (a minute per 3 or 4 GB, much less when an IDR picture follows soon),
  plus about ten seconds for the check, and needs the room of one more copy of the clip in the work
  folder (measured on one computer). The plan text and the tooltip of **Force the copy (at your own
  risk)** say that it is done, the progress bar gives it a part of its own, and the user guide in five
  languages, the advanced guide and the references describe it. Experimental; not tried on a player.

* **What cannot be proved is refused, with its reason, and nothing is left on the disk.** A video that is
  flagged as interlaced (coded as fields, in MBAFF, or whole frames that are only flagged, as BDStyler
  itself writes at 25 and 29.97), has an order of display other than type 0, more than one SPS or PPS, a
  gap in the numbering of its pictures, a marking that is neither the sliding window nor operations of
  type 1, more than 16 pictures before the first one in the order of display, or one of those pictures
  that a picture which stays relies on (or whose removal would change the reference lists of a picture
  that stays), a first picture whose marking has an operation other than type 1 (those of type 1 name
  pictures from before the cut, and are dropped), or a CAVLC slice whose header would grow or shrink by a
  number of bits that is not a multiple of 8 (that is most of what x264 writes with `cabac=0`; CABAC,
  which every Blu-ray encoder uses by default, is not concerned), or whose result a decoder does not show
  as the source stop the compilation with the reason, as any refusal of a forced copy.

* **A video from a Matroska or MP4 file cut before its first IDR picture is copied a second time first
  when its first picture has no parameter sets in front of it**: the sets are in the header of such a
  file, ffmpeg puts them back in front of the IDR pictures only (and, from its version 7.1, of a picture
  that carries a buffering period message), and the module that makes the picture an IDR picture needs
  them. The second copy has the sets repeated at its key pictures, and that clip is the one rewritten;
  the note says whether the second copy was made for the chapters, for the first picture, or for both.

* Two notes in the report of the compilation ([#31](https://github.com/pprriieeuurr/BDStyler/issues/31)):
  **a chapter sits on an I picture that is not an IDR picture** (an open GOP) and **the video was copied
  a second time**, the parameter sets repeated at its key pictures. No player was tried with either.

### Changed

* **The chapters of a video copied without re-encoding go on the nearest key picture, not on the nearest
  IDR picture** ([#31](https://github.com/pprriieeuurr/BDStyler/issues/31)). A film made with x264's open
  GOPs has a key picture every `keyint` pictures (250 by default, about every second in a film made for a
  disc) but an IDR picture only now and then: the I picture that opens a GOP is a random access point
  that is not an IDR picture. A chapter went on the nearest IDR picture only, so two chapters a few
  seconds apart could land on the same one: a forced copy stopped the compilation (“the chapters at
  00:00:00.000 and at 00:03:53.500 would fall on the same IDR picture”), and a copy that was not forced
  was refused after its examination and the video encoded again (the warning named the two chapters, but
  not how many key pictures the video has, nor why its I pictures were set aside). A chapter now goes on
  the nearest key picture where a decoder can start: an IDR picture, or an I picture that is a random
  access point, carries a recovery point SEI message and has in front of it the SPS and the PPS that its
  first slice names. An IDR picture is taken as it is. A P picture (an intra refresh makes them), an I
  picture without the message and an I picture without the sets are no place for a chapter. Of two
  pictures as near, the earlier one is taken, as bdmvkit does, and the first chapter stays at the start
  of the clip. A copy that needs none of this is the clip it always was; the chapters of a film that has
  IDR pictures only are where they were.

* **The parameter sets that the I pictures of an open GOP lack are written in front of them, once, when
  two chapters would meet for want of them.** x264 writes the SPS and the PPS of a Matroska or MP4 file
  once, in its header, and ffmpeg puts them back in front of the IDR pictures only (and, since its
  version 7.1, of a picture that carries a buffering period message, which a film made for a disc has:
  with that ffmpeg such a film needs nothing); a decoder cannot start at an I picture that has none. When
  two chapters would meet, some I pictures lack the sets and nothing else keeps the copy from the disc at
  the level of a forced copy (a size that the table of the copy has at the rate of the disc), the video
  is copied a second time with the sets of the header written once in front of every key picture (those
  that a filter or the stream had put in the pictures are taken out first, so that none is written
  twice), and the new clip is kept only if its examination finds the same pictures, an access unit
  delimiter in front of each, the sets where they were lacking, no set written twice, none of the first
  copy lost and nothing else changed; otherwise the first clip stays and the chapters stay refused, with
  the reason. The progress bar plans that second pass from where it is (it never goes back), and a cancel
  during it removes the clip. A copy that is not forced and that the checks of a copy refuse for other
  reasons (the HRD, the slices) is made a second time all the same, so that the advice to tick “Force the
  copy” is told only when forcing would keep the copy; the bar then plans the encoding that follows that
  second pass with it.

* **The refusal says what is wrong with the chapters.** When two chapters would fall on the same key
  picture, the reasons now give how many key pictures the video has where a chapter can go and the
  longest time between two of them (or that there is only one), which I pictures that are not IDR
  pictures were set aside and why (no recovery point message, no parameter sets), and, if the second copy
  was tried, why it could not be kept. “IDR picture” becomes “key picture” wherever a chapter is
  concerned: in the warning of the plan and in the advice of a forced copy that stops (“move the chapters
  named away from each other by at least the gap between two key pictures of the video”). **A forced copy
  of a film that starts on an I picture that is not an IDR picture is refused for these chapters before
  that picture is made an IDR picture**: the clip is looked at, the key pictures that it will have once
  its first picture starts it are known, and if two chapters meet on one the compilation stops at once,
  with the same words, instead of rewriting the stretch that is numbered again (the whole film when it
  has no other IDR picture) and perhaps copying it a second time. When some I pictures lack the parameter
  sets (x264 into a Matroska or an MP4 file, copied by an ffmpeg older than 7.1, the one of Ubuntu 24.04
  for example), that look is not given at once, for the sets may part the chapters: if the first picture
  lacks them too, which is the usual case of a film cut before its first IDR picture, the second copy is
  made first and the same look is given to it before it is converted (the chapters that the sets do not
  part refuse the copy without the film being rewritten, with the same words, and the ones that they part
  go on to the conversion as before); if the first picture has them, the clip is converted first, and its
  second copy is converted in its turn.

* **A copy that is not forced is still refused and re-encoded, but it is looked at more.** For a video
  cut before its first IDR picture whose first picture has no parameter sets in front of it (or whose
  chapters would meet for want of them) it now makes the second copy too (the one described above), only
  to tell whether forcing the copy would keep it, so that an extra pass of ffmpeg may run. The advice to
  tick **Force the copy (at your own risk)** is given only if the first picture could be taken and the
  chapters would stay apart once the leading pictures are left out. It is a look at the first 64
  pictures, not a promise: a later refusal still stops the forced copy, with its own reason.

* The tool of the qualification disc (`tools/qualification_copy.py`) counts the key pictures where a
  chapter can go in the summary of its examination.

* **A test of the windows is firmer.** The test of the lists that follow the project listed the windows
  that the application shows while the garbage collector could run, and one job of the continuous
  integration failed once on it (on Windows with Python 3.11) and passed when it was run again; it now
  lists them with the collector off. The program is not concerned.

* **The tests of the windows free the main windows that they build.** A test that builds a main window
  left it behind, about 14 MB each, and the garbage collector did not free it: the 3661 tests of the
  windows made the test process 7 GB large and took 9 minutes (and a minute and a half more for the
  process to exit), where they now take 4 minutes and 800 MB (measured on one computer, Windows 11 on
  Arm). On the macOS runner of the continuous integration, which has 7 GB, the tests of the candidate of
  this version all passed but took 42 minutes 39 seconds, where the whole job of 1.5.0 took 32, and the
  job, which has 45 minutes, was cut off while the process was exiting. The main windows that a test
  leaves are now deleted after it, their undo stack first. The program is not concerned.

* **The tests of the copy of a video no longer depend on the version of ffmpeg.** They took for granted
  that ffmpeg writes the parameter sets in front of every key picture when it copies a film from a
  Matroska or MP4 file into a transport stream, which a recent version does and the one of Ubuntu 24.04
  (6.1.1, that of the continuous integration job that runs the slow tests) does not (it writes them in
  front of the IDR pictures only): the clips that the module of the first picture is given now have the
  sets as the second copy of the writer makes them, and the tests that count the copies of a film say
  what ffmpeg did by itself. The film that is refused late, which a test builds, now fails the job
  instead of skipping it when it cannot be built.

### Fixed

* **Deleting the title or the menu that starts the disc no longer leaves the disc without a start** (on
  the computer and in the Android editor). The start of the disc kept naming what was deleted: the check
  of the project then reported an error (“Disc startup: the target title does not exist.”), the disc
  could not be compiled, and nothing in the desktop interface could set the start again. The start now
  goes back to the main menu, in the same step of **Undo** as the deletion (**Undo** gives back the title
  or the menu and the start); a start on another title or menu, and the usual start, are left alone. The
  **Direct play** template starts the disc on its film, so that deleting that title was enough to reach
  the defect, as was deleting a title or a menu on which the start had been set in the project file or on
  a phone. The 1.5 and 1.4 lines have the same defect and receive the fix in releases of their own (1.5.1
  and 1.4.5); the 1.3 line and the earlier ones have it too, and receive nothing more since the lines are
  followed for one week now ([SECURITY](SECURITY.md)).

### Known limits

* **No clip rewritten this way has been tried on a player, nor any disc whose title starts it, nor a
  chapter on an I picture that is not an IDR picture.** The clips are read back by ffmpeg, by libbluray
  (`ffprobe bluray:`) and by the judges of the diagnosis, and the written discs of a title that starts
  the disc by the same independent judges (First Playback leads to the title; the end of each movie and
  the Top Menu key lead to the main menu), which is not what a set-top player does: a player is stricter
  than a decoder, and the timing messages (buffering period, picture timing) of the pictures that stay
  are those of the source. BDStyler locks no key of the remote during the title that starts the disc, so
  a player may let the viewer skip it. The simulation starts from the menu that is open: it does not play
  that title.

* **Two chapters that fall on the same key picture still stop a forced copy** (x264 puts a key picture
  every 250 pictures by default, open GOPs or not, and a film made for a disc has one about every
  second): move or delete one of them. The refusal says how many key pictures the video has where a
  chapter can go and the longest time between two of them.

* **After the first picture of a clip rewritten this way, the time between two PCR is longer than in the
  clip that ffmpeg made**: the PCR that the dropped pictures carried go with them, and the next PCR is
  that of the first picture that stays and carries one. Measured on twelve real x264 films (2 to 13
  pictures dropped), the longest time between two PCR was 0.083 to 0.125 s in the clip that ffmpeg made
  and 0.125 to 0.21 s with 2 or 3 pictures dropped, 0.29 s with 5 and 0.63 s with 13 in the clip made
  here. A packet of its own that carried the PCR of a dropped picture was tried and not kept: it brings
  every PCR back, but on the films whose first PCR after the IDR picture sits several pictures later it
  makes the arrival times that the PCR give to the pictures that stay worse (a peak of 147 against 87
  Mbit/s over 100 ms in one film, 208 against 85 in another). No player was tried with such a clip.

* The check of a rewritten clip looks at windows, not at every picture: a mistake of the numbering that
  falls between two windows is not seen by it (the numbering is checked against a model of a decoder on
  generated streams, which is where such mistakes are looked for: 400 in the tests, and the seeds 0 to
  2999 of their generator, 2842 of which make a stream, were swept for this release without a mistake).

* The estimate of the room that a compilation needs does not count the second copy of a clip that the
  rewrite makes in the work folder.

### Compatibility

The project file does not change (schema 6, as in 1.5.0): the box writes the `first_play` field that the
file already had, and a project that already started with a title gives the disc that it gave. A disc is
written differently in two cases only: a copied video made with open GOPs has its chapters on the key
pictures that open them, where they were on IDR pictures (or the copy was refused), and a forced copy of
a video that starts on an I picture that is not an IDR picture starts on an IDR picture, which stopped
the compilation before.

## 1.5.9 — 2026-12-24

One fix of 2.3.0. The project file and the `.bdtemplate` file do not change.

### Fixed

* **A menu duplicated on Android is a copy of its own** (a fix of 2.3.0). A button that led to its
  own menu now leads to the copy, not to the original; the copy no longer becomes the main menu when
  the project named none; it follows the color variants of the template as its menu does; and a
  second copy gets the next number (**Menu (3)**) rather than the same name twice.

## 1.5.8 — 2026-12-24

One fix of 2.2.1 that the last release of this line did not have. The project file and the `.bdtemplate`
file do not change.

### Fixed

* **The foot of the settings of "Compile disc" shows** (a fix of 2.2.1). Where the settings scrolled sideways (a narrow window
  or screen, or a long path in a message about the disc folder or the image), their last pixels, at the
  bottom of the "Draft mode" box, were hidden with no bar to reach them.

## 1.5.7 — 2026-12-24

The fixes of 2.1.3, 2.2.0 and 2.2.1, and fixes of 2.0.0 that the line had not received, for those who stay on
1.5: the line receives the fixes of the later versions until 2026-12-25, one week after the publication of 1.6.0
([SECURITY](SECURITY.md)). The project file and the `.bdtemplate` file do not change.

### Fixed

* **The Linux packages read videos on recent Linux systems** (a fix of 2.1.3). BDStyler made the ffmpeg and
  ffprobe of the system load its own libraries, which are older there: the two programs did not start
  (``version `GLIBCXX_3.4.32' not found``, for instance), and no video could be read, in the window or by
  `bdstyler-cli`. This was so on most systems newer than Ubuntu 22.04 and Debian 12 on x64, and on a few on
  Arm64 (Ubuntu 26.10, Fedora 43 and 44). If you made the `bdstyler-ffmpeg` folder to get around it, it is no
  longer needed: clear the field under **ffmpeg and ffprobe folder** in **File › Preferences**
  (**Edit › Preferences** in the classic interface), then delete `bdstyler-ffmpeg` from your home folder.
* **Videos added together are put in the order of their names whatever the accents** (a fix of 2.1.3). A letter
  with an accent was sorted after all the others: `Été.mkv` came after `Zoo.mkv`, and `Épisode 2.mkv` after
  `Making of.mkv`. This order decides which slot of a template each video fills, in the window and on Android.
  The accents are now left aside; the Spanish `ñ` is still a letter of its own, after `n`. A name with a
  superscript digit between two numbers, such as `Film 2²3.mkv`, no longer stops the sort with an error (a fix
  of 2.1.0).
* **Key names and words corrected** (a fix of 2.1.3). A simulation calls the Home key by the name that is on the
  keyboard, in French (**Début**, not “Origine”) and in Italian (**Home**, not “Inizio”). In Spanish, the Page
  keys have one name everywhere, **RePág** and **AvPág**. Thirteen Spanish texts, five of them on Android, and
  three Italian ones now address the user as all the others do. Two words were wrong in Spanish.
* **A drag right after a click** (to the system, a double click; a fix of 2.2.0) moved the elements on the
  screen and saved nothing: they were back where they had been at the next change, and the disc was made with
  them there. It now moves them as any drag does, takes a guide lying over an element rather than the element,
  and no longer opens, under the mouse, the hidden pane on the right of the modern interface: a double click now
  brings up the properties when the button is let go. Two quick **Ctrl**+clicks on an element are two clicks,
  one that adds it to the selection and one that takes it out, instead of leaving nothing selected.
* **A selection drawn right after a click** on an empty spot selected nothing, and a drag with the middle button
  right after a middle click did not pan the canvas (a fix of 2.2.0). Both now do what they do after a pause; a
  quick second middle click on an element no longer opens its properties.
* **A click on a guide** could move it (a fix of 2.2.0), by a pixel or a few or onto the grid, and added a step
  to undo: the pixel of the screen under the mouse is often not the pixel of the menu where the guide is. It
  could even remove a guide lying on the edge of the menu. A guide now stays where it is until the mouse moves.
* **F5 pressed during a drag** left the drag to be saved when the button was let go (a fix of 2.2.0), while the
  menu was being simulated, at a place that was not shown. The simulation now gives the drag up, as **Esc**
  does.
* **The label of a button that shows a video is no longer cut at the bottom** (a fix of 2.2.0, finished in
  2.2.1). Under the box that stands for the video, a new button leaves 27 pixels for a line of 48, so the label
  lost its bottom, in the editor and on the disc. Its letters are now as large as that room takes, the same in
  the three states of the button; the font size kept in the project does not change, and other buttons are drawn
  as before. Where that room is less than 1.6 times as high as the letters, a label too long for one line shows
  its first line instead of two cut lines. A font with unusually tall lines, such as Comic Sans MS, can still
  lose a few pixels. Compile again a disc that has such buttons.
* **A picture whose path holds a null character no longer stops the drawing of a menu** (a fix of 2.2.0). Only a
  project file edited by hand can hold such a path. Drawing a menu with a picture of that path stopped with an
  error (`ValueError: stat: embedded null character in path`); the picture is now treated as a file that is
  missing.
* **A second press of Delete in the Titles list no longer deletes what is selected in the menu**
  (a fix of 2.0.0, modern interface). After a title was deleted, no title of the list was current, and the next
  press of **Delete** deleted what was selected in the open menu.
* **The simulation shows the menu without the lines of the editor** (a fix of 2.0.0). The grid, the safe areas
  and the outline of the menu stayed drawn over it when they were shown in the editor.
* **The grid can be seen on a light background** (fixes of 2.0.0 and 2.2.1). Its lines were white on every menu:
  they could not be seen on a white or very light plain color, nor through a clear background on the light theme
  of the modern interface. They are now black there, and stay white elsewhere.
* **The menu fills the editor again after the disc changes between 1080p and 720p** (a fix of 2.0.0), unless you
  set the zoom yourself. It kept the old zoom until the window was resized or **Fit to window** was chosen.
* **The lists of titles and menus stay where you scrolled them** (fixes of 2.0.0 and 2.2.1). A change of the
  project no longer scrolls them back to the current item, nor the project tree of the classic interface. A
  card that was in view stays so when the cards move under it (the panel resized, a menu deleted above it).
* **The warnings under the settings of a sound or a subtitle track follow the light or dark mode**
  (a fix of 2.0.0). After a switch of the system, they stayed in the color of the other mode, hard to read,
  until BDStyler was started again.
* **The Burn the disc window is never taller than the screen** (a fix of 2.0.0). A very long message of a
  burning tool made it taller, and after a burn or a check on a screen of 911 × 512 points with large text it
  could be a few pixels taller too: its buttons were out of reach. The whole message is still in its log; on a
  screen that small, the result can cover the last lines of the log.
* **A template saved by an earlier version is imported once** (a fix of 2.0.0). Importing the same file a second
  time added a copy, “Name (2)”; the template that is already there is now found. As in 2.0, a file that differs
  only by the description of the template counts as the same one.
* **The text of the empty Diagnose a disc window is no longer cut** (a fix of 2.0.0).
* **The field for the time of a new chapter shows its format whole** (a fix of 2.0.0); a tooltip says that an
  empty field places the chapter after the last one.
* **About BDStyler counts two players, not one** (a fix of 2.0.0): two set-top players have read the discs.
* **Android: the settings of a subtitle track have the whole width** (a fix of 2.0.0). They were squeezed into a
  narrow column between its checkbox and its buttons, too narrow on a phone for its lists and its offset. They
  now stand under the name and the buttons.

## 1.5.6 — 2026-12-23

The fixes of 2.1.2 for those who stay on 1.5: the line receives the fixes of the later versions until
2026-12-25, one week after the publication of 1.6.0 ([SECURITY](SECURITY.md)). The project file and the
`.bdtemplate` file do not change, and the discs are the same.

### Fixed

* **The look of a subtitle track shows in full in the table of the tracks.** A track with a color or a size
  of its own (since 1.5.0) says it on a second line of its **On disc** cell, but the row kept the height of
  one line: the first line ended in “…”, and the look could only be read in the tool tip. Such a row is now
  two lines tall.
* **The last lines of a very long file name are no longer cut** when another title is chosen in a narrow
  panel.

## 1.5.5 — 2026-12-23

The fixes for those who stay on 1.5: the line receives the fixes of the later versions until
2026-12-25, one week after the publication of 1.6.0 ([SECURITY](SECURITY.md)). They are those of 2.1.0,
**a security fix first**, for the music of the menus, and the one of 2.1.1, for long file names. The project
file and the `.bdtemplate` file do not change, and the discs are the same, but a music in an unusual format
is now refused.

### Fixed

* **The music of a menu is read only as a sound.** A file named and begun like a sound can be a list that
  sends ffmpeg to other files of the computer, which a template received from someone else could carry. The
  music of a menu is now read first with ffmpeg restricted to formats that hold their sound, and refused if
  that fails, before anything else reads it. Video files used as a music (MP4, MKV, AVI, MPEG, FLV) are
  still read; a music in an unusual format is refused with a message, to be converted to FLAC or MP3.
* **A long file name no longer widens the panel that shows it.** Files are often named in one long word
  (`Holiday.2026.Episode.03.The.Lighthouse.1080p.BluRay.x265.mkv`). The **File** row of a title, and that of
  the music of a menu, asked for room for the whole of it: the panel then scrolled sideways, and the right
  end of its fields was out of view. Such a name now takes several lines, and the name of a title's file is
  still copied as it is written.
* **Names and paths show as they are written**, even those that look like HTML, in the tool tips, in both of
  these rows and in the **Burn the disc** window.
* **`bdstyler-cli validate` no longer crashes** on a project with an SVG picture that holds text.
* **Templates**: one that uses an identifier twice, or holds text that no file can store, is refused when it
  is read; the pictures of your templates are found again when `BDSTYLER_CONFIG_DIR` is a relative path.

## 1.5.4 — 2026-12-22

The fixes for those who stay on 1.5: the line receives the fixes of the later versions until
2026-12-25, one week after the publication of 1.6.0 ([SECURITY](SECURITY.md)). They are the two fixes that
2.0.1 has, for the diagnosis of a disc and for the project editor of the Android application. Nothing changes
in the project file or in what is written on a disc.

### Fixed

* **The diagnosis of a disc made by another tool goes to its end.** **Diagnose a disc** (and
  `bdstyler-cli inspect`) stopped with “not a PMT”, and judged nothing, on a disc whose clips name another
  table before their program, as discs made by other tools can. The menus that a remote shows over a movie,
  which such discs also have, are read too: a movie that has one is described as a movie, no longer as a menu,
  and its playlist is no longer said to be wrong.
* **Android: a button made from the list of the subtitle tracks shows the track that was meant.** In the
  project editor, the number of a track also counted the checked tracks that the disc cannot take (a PGS
  track made for another size of picture, for instance), which are left out of it: the button showed the next
  track, or none. The numbers are those of the disc now, as they were in the window on a computer. A button
  made before keeps its number: choose its track again if the title has such a track.

## 1.5.3 — 2026-12-22

The fixes for those who stay on 1.5: the line receives the fixes of the later versions until 2026-12-25, one
week after the publication of 1.6.0 ([SECURITY](SECURITY.md)). They are the two fixes that 1.6.2 has, as
does 2.0.0. Every 1.x version with its own burning, since 0.11.0, had both defects, and the lines before
1.4, which are no longer followed, keep them. Nothing changes in the project file or in what is written on a
disc.

### Fixed

* **Return typed in a field of the Burn the disc window no longer starts the burn.** The window gave that
  key to its default button, **Burn**: Return typed in the number of **Copies**, for instance, or pressed
  when the window had just opened (the list of drives has the focus then), started the burn at once, for
  good on a blank disc (a disc that holds data is still asked about first, and the answer is **No** by
  default). It only takes the value now, and the **Burn** button answers Return when it has the focus.
* **A key pressed as a burn starts no longer stops it.** When a burn started, the focus went to **Stop the
  burn**: a single Return or Space stopped it without a question, and lost a blank disc whose writing had
  begun. The focus goes to the log now; Tab reaches the button, and Esc still asks.

## 1.5.2 — 2026-12-22

The fixes for those who stay on 1.5: the line receives the fixes of the later versions until 2026-12-25, one
week after the publication of 1.6.0 ([SECURITY](SECURITY.md)). They are the two fixes that 1.6.1 has too, as
does 2.0.0rc1. Both defects were in every 1.x version until now (the second since 0.12.0), and the lines
before 1.4, which are no longer followed, keep them. Nothing changes in the project file or in what is
written on a disc.

### Fixed

* **Locking an element while it is selected takes its resize handles away** (both interfaces of the
  computer; the Android editor is not concerned). Locking a selected element, with the box **Locked** of the
  **Properties** tab, the padlock of the layers, or Undo and Redo, left its eight handles on the menu, and
  dragging one of them resized the element that the lock was to keep as it is. Unlocking a selected element
  gave no handles back until it was selected again. The handles now follow the lock, and a handle ignores a
  press on a locked element.
* **A command chosen with the arrows and Enter in the command search runs once** (modern interface, since
  0.12.0). The choice reached the search twice, from the field and from the list of results, so a command
  that opens a dialog opened it twice, and a toggle was switched back. A click on a result already ran it
  once.

## 1.5.1 — 2026-12-18

The fix for those who stay on 1.5: the line receives the fixes of the later versions until 2026-12-25,
one week after the publication of 1.6.0 ([SECURITY](SECURITY.md)). Deleting the title or the menu that
starts the disc left the disc without a start in 1.5.0, and in the versions before it: the fix is in
1.6.0 and 1.4.5, and the lines before 1.4 are no longer followed, so they do not have it. Nothing changes
in the project file or in what is written on a disc.

### Fixed

* **Deleting the title or the menu that starts the disc no longer leaves the disc without a start** (on
  the computer and in the Android editor). A disc can start with a title, or on a menu other than the
  main one: the **Direct play** template starts it on its film, and the project file or a phone can say
  so for any title or menu. Deleting that title or that menu left the start of the disc naming what was
  gone: the check of the project reported an error (“Disc startup: the target title does not exist.”),
  the disc could not be compiled, and nothing in the desktop interface could set the start again. The
  start now goes back to the main menu, in the same step of **Undo** as the deletion (**Undo** gives back
  the title or the menu and the start); a start on another title or menu, and the usual start, are left
  alone.

### Changed

* **A test of the windows is firmer.** The test of the lists that follow the project listed the windows
  that the application shows while the garbage collector could run, and one job of the continuous
  integration failed once on it (on Windows with Python 3.11) and passed when it was run again; it now
  lists them with the collector off. The program is not concerned.

## 1.5.0 — 2026-12-18

The subtitles of a disc, set the way the video and the player ask for them. **The look of the subtitles that
BDStyler draws from a text can be chosen**: the width of the outline, the distance to the edge of the
picture, a black box behind the text, the font on a computer, and the color and the size of one track, with
a preview in the Compile dialog ([#10](https://github.com/pprriieeuurr/BDStyler/issues/10)); **the picture
subtitles of a DVD and of a TV recording are converted to Blu-ray PGS** instead of being left out
([#8](https://github.com/pprriieeuurr/BDStyler/issues/8)); and **ASS, SSA and WebVTT files are accepted**
next to SRT ones, a track can be **shifted in time** and marked as **forced**, and an ASS or SSA track can
**keep the colors and the places** of its script ([#9](https://github.com/pprriieeuurr/BDStyler/issues/9)).

**Never played, on any player.** Nothing that 1.5.0 adds to the subtitles was tried on a player, and the
Android editor of this release has not run on a phone. Four things are marked **experimental** in the
program, in the documentation and in the checks, because they write what no disc of BDStyler held: the **box
behind the text** (a bigger picture, in a partial opacity of the palette of the stream), the **converted DVD
and DVB picture tracks** (pictures scaled up from 480 or 576 lines, with several colors each, tried only on
streams that ffmpeg's own encoders made, not on real DVDs or recordings), the **forced flag** (nobody knows
whether a player shows a forced track while the subtitles are off) and the **kept styles of an ASS or SSA
track** (colors and places, a palette of its own for each screen). The rest is not labelled experimental,
because it only changes the pixels or the times of objects that a disc of BDStyler already has, but no
player has played it either: the outline, the margin, the color and the size of the letters, the font, the
look of one track, the time offset (on a copied PGS track too) and the new subtitle file formats. No
compatibility is claimed with any player. Each of the three issues has its qualification disc and its sheet
(O, P and Q of [QUALIFICATION](docs/QUALIFICATION.md)), judged by software on the written streams and
waiting for a player.

### Added

* **The look of the subtitles drawn from a text**
  ([#10](https://github.com/pprriieeuurr/BDStyler/issues/10)). A **Subtitles** group in the **Compile disc**
  dialog, the same in both interfaces, replaces the two lists of the size and the color: **Size** and
  **Color** (as before), **Outline** (**Thin**, **Normal** or **Thick**: 1/36, 1/18 or 1/10 of the height of
  the letters, **Normal** being the outline of every disc so far), **Margin** (**Small**, **Normal** or
  **Large**: 60, 72 or 120 pixels from the bottom edge of a 1080-line picture, and from the top edge for a
  subtitle placed there; 40, 48 or 80 on a 720p disc; **Normal** is the margin of every disc so far),
  **Font** and **Box behind the text (experimental)** (both below). A **preview** shows a two-line sample
  drawn the way BDStyler draws it for the disc, recoloured through the real PGS palette and following the
  720p format, and follows each choice; its dotted line is the title safe area. Every choice is one undo
  step. The three margins stay inside the title safe area with the usual font, and a thicker outline takes
  its extra width from the text area, so that the safe area holds. An outline wider than 4 pixels (the thick
  one, at every size of a 1080 disc) is drawn with 32 shifted copies of the text instead of 16, which
  scallop at large radii (looked at and measured). The choices are `disc.subtitle_outline`,
  `disc.subtitle_margin`, `disc.subtitle_box` and `disc.subtitle_font` of the project file: no new command
  line option, and a template of your own keeps the look of the disc. The defaults (**Normal** outline,
  **Normal** margin, no box, **Default font**) write the same disc as 1.4.4, byte for byte (see
  Compatibility). Not tried on a player yet; the box is experimental.
* **A black box behind the text (experimental)**: **Box behind the text (experimental)**, off by default,
  draws a black box behind each line of the subtitles drawn from a text. It is 60 % opaque (153 of 255,
  exactly the ninth of the fifteen levels of opacity that the palette of every stream already has, so the
  palette is unchanged and the box asks nothing new of it), larger than the line by 30 % of the height of
  the letters on every side (13, 16 or 20 pixels at the three sizes of a 1080 disc), drawn once where two
  lines meet (the union of the rectangles, a staircase for a centered text: a translucent box laid twice
  would be darker where the lines touch) and under the outline. It grows outward from the text, so that its
  edge is at the margin chosen: the text moves up by the padding, and the lines are narrower by twice the
  padding (a long subtitle may take one more row). The picture of each subtitle is bigger and its black is a
  partial opacity of the palette, two things that no player has been tried with: the box is labelled
  experimental in the interface, in its tooltip, in the plan (`disc.subtitle_box_experimental`) and in the
  documents. A PGS track copied from a video is not touched.
* **The font of the subtitles, on a computer**: the **Font** list of the **Subtitles** group offers the
  families installed on the computer, after **Default font** (the first one installed among Arial,
  Helvetica, Liberation Sans, DejaVu Sans and Segoe UI: the font of every earlier disc). The family chosen
  is tried first and the usual ones after it. A family that the computer lacks, because the project was made
  on another one, stays chosen in the list marked **missing**, is announced as a warning by the Compile
  dialog, `validate` and `compile`, and the subtitles are drawn with the usual font; the project keeps the
  name. The font changes the pixels inside pictures that every disc has and depends on the computer: it has
  not been tried on a player.
* **A look of its own for one subtitle track**: under the table of the subtitle tracks of the title panel
  (both windows), **Settings of the selected track** has two lists, **Color** and **Size**, whose first
  entry, **Like the disc**, is what every track has until it is given another one; the **On disc** column
  says it under the number of the track (*2 · rendered / yellow, large*). It is meant for a film with, say,
  yellow subtitles for one language and white ones for another; a track with a size of its own has the
  outline, the box padding and the margins of that size, and writes its own palette. Only a track that
  BDStyler draws from a text can have one: a PGS track copied from a video and a converted DVD or DVB track
  keep the pictures they have, the lists are disabled with a sentence that says so, and the plan says it
  (`title.subtitle_look_ignored`). The outline, the margin, the box and the font stay those of the disc, and
  the preview shows the look of the disc, not that of a track. `color` and `size` of the track in the
  project file. Not tried on a player yet.
* **DVD and DVB picture subtitles, converted to PGS (experimental)**
  ([#8](https://github.com/pprriieeuurr/BDStyler/issues/8)). The picture subtitles of a DVD (VobSub,
  `dvd_subtitle`) and of a TV recording (`dvb_subtitle`) are no longer left out: when a video is added,
  their tracks are ticked (and one that the file marks as forced can be the track shown **At start**), the
  **On disc** column says *3 · converted*, and when the disc is compiled they are converted to Blu-ray PGS,
  scaled onto the rectangle that the video picture takes on the frame of the disc (the whole frame for a
  16:9 video or a copied one, the middle of it for a 4:3 or a letterboxed one, on a 1080 and on a 720p
  disc), each picture keeping the colors it has: a palette of its own for each picture, at most 254 colors
  and the transparent one, in BT.709. ffmpeg decodes and scales them, one run for all the picture tracks of
  a title (the video is read once more, which takes minutes on a large file), and BDStyler crops, quantizes
  and writes the stream; there is no new dependency, but ffmpeg must be 5.1 or newer, which the program says
  when it is not. The times are made fit for the decoder model: a screen shorter than 0.2 s is dropped,
  touching screens that show the same picture are merged, a subpicture that no stop command ends lasts until
  the next one (10 seconds at most), an end more than 20 seconds after the start is not believed, and a
  screen is cut at the end of the video; the log says how many screens were merged, dropped or cut, and the
  report warns only when screens were lost. **Experimental, and never tried on a player**: it is labelled so
  in the title panel, in the check of the track, in the plan (`title.subtitle_converted_experimental`) and
  in the documents, and it was tried only on streams that ffmpeg's own `dvdsub` and `dvbsub` encoders made,
  not on real DVD rips or recordings, where forced subpictures, several DVB regions, display definition
  segments (the HD canvas of a DVB stream is not read) and jumps in the timestamps may differ. **Still
  refused**: XSUB (DivX), closed captions (`eia_608`), teletext, and a PGS track made for another picture
  size (it is not scaled); the table marks them **ignored**, the plan warns for each
  (`title.subtitle_unsupported`, `title.subtitle_pgs_resized`) and the report of the analysis of the title
  gives the reason. Left out: a composition of two objects, the forced flag of a single subpicture inside a
  stream. Measured on one core of the development machine (ffmpeg 6.1.1): 1500 subtitles over 89 minutes
  convert in about 130 seconds (128: ffmpeg 51, BDStyler 78), into 46 MB, 31 kB a subtitle or 69 kbit/s,
  which is 27 % of the 256 kbit/s that the size of the disc counts for a subtitle track (so that figure
  stays), with a peak of 210 MB of memory.
* **Subtitle files in four formats**: `.srt`, `.ass`, `.ssa` and `.vtt` (in capitals as well) are accepted
  wherever a subtitle file is chosen: the plan, the file dialog, the **Add…** button (**Add SRT…** before)
  and the Android application. The language is guessed from the name as for SRT. They are read by readers of
  BDStyler's own, not converted by ffmpeg, because ffmpeg 6.1.1 reads no cue at all (and exits with no
  error) from a `.vtt` file that has a `STYLE` block before its first cue. **From an ASS or SSA file**
  BDStyler keeps the text, the italic, bold and underline, and where a line is placed (its alignment: left,
  center or right, at the bottom, in the middle or at the top); colors, fonts and sizes, outlines and
  shadows, margins, `\pos`, moves, fades, karaoke, rotation and scaling are read and not drawn, and the plan
  says so for each such track (`title.subtitle_styles_simplified`, as for an ASS stream of a video), unless
  the track keeps its styles (below); a drawing is left out; the layers are not drawn, except that a line
  that a line of a higher layer repeats (same text, times and alignment: the copy that gives a text its
  shadow) is shown once. **From a WebVTT file** it keeps the text, the italic, bold and underline, and every
  cue is at the bottom center: the `line`, `position` and `align` settings, the `STYLE` blocks and the
  colors are not read. What cannot be read is counted and left out; a file in which nothing can be read is
  an error that names it. The text subtitles of a video still go through ffmpeg's conversion to SRT, byte
  for byte as before, but for the ASS or SSA stream of a track that keeps its styles (below). Not
  experimental, and not tried on a player yet: a track from such a file is a PGS stream drawn like any track
  drawn from a text.
* **A time offset, for every kind of track**: **Offset** in milliseconds, under the table of the subtitle
  tracks (**Settings of the selected track**), and **Offset (ms)** in the Android editor. A positive number
  delays the track, a negative one advances it, by an hour either way at most; the arrows move it by 100 ms.
  It is for a subtitle file, a text track of the video, a converted DVD or DVB track and a **PGS track
  copied from the video**: the times of the cues, of the converted pictures or of every screen of the copied
  stream are moved (a copied stream keeps its pictures, and the PTS and DTS of its decoder model are worked
  out again from the new time). What the shift pushes before the start of the video or past its end is not
  burned, and the log and the warnings of the compilation say how many (*3 subtitles pushed out of the video
  by the -1500 ms offset: not burned*; *3 screens…* for a copied track, *3 before the start of the video*
  for a converted one). A text or picture screen that straddles the start begins at the start; a copied PGS
  screen that would straddle it is dropped whole, with the screens after it that cannot show without it,
  because its objects and its palette cannot be cut safely. Each change is one undo step, consecutive
  changes of one track making one. An offset of 0 writes the same bytes as before. Not experimental (it
  moves the times of what a disc already has), and not tried on a player yet.
* **A forced flag, per track (experimental)**: **Forced track (experimental)**, under the offset (**Forced
  subtitles (experimental)** on the phone), writes the flag of a forced subtitle (`forced_on_flag`, 0x40 of
  the flags byte of the composition object) on the object of every picture of the track; the clearings have
  none, and a track that is not forced has the byte at 0, as it always had. It is for the tracks that
  BDStyler draws (a file, a text track of the video) or converts (DVD, DVB). BDStyler ticks it when a video
  is added whose text or picture track the file marks as forced, and when a subtitle file is added whose
  name says `forced` after its title (`film.forced.fr.srt`, `film.fr.forced.srt`, `film.forced.pt-BR.srt`;
  `The.Forced.Hand.fr.srt` is not forced). A PGS track copied from a video keeps the flags of its own
  pictures: the box is disabled for it, and the plan says so (`title.subtitle_forced_ignored`) if a project
  file asks for it all the same. The flag of one subpicture inside a stream is not carried over, only that
  of the whole track. **Open point, not solved: nobody knows whether a player shows a forced track while the
  subtitles are off.** That depends on the subtitle track that the player keeps selected, which BDStyler
  does not choose: the navigation writes 0 to the subtitle field for "off" (no stream number, display flag
  cleared, so that the stream the player had selected is left alone), and no command selects a forced track
  or shows one; only a forced track shown **At start**, with the subtitles on, does not depend on it. What
  was measured is the flag itself: ffmpeg's PGS decoder, with `-forced_subs_only`, shows a stream written
  with it and not the same stream without it. Experimental, never tried on a player
  (`title.subtitle_forced_experimental`).
* **Keeping the styles of an ASS or SSA track (experimental)**: **Keep styles (experimental)**, under the
  forced box (**Keep the styles of the file (experimental)** on the phone), is a choice of each ASS or SSA
  track, a file or a stream of the video, off by default: the track is drawn in **the colors and at the
  places that its script says**, in place of the look of the disc. Kept: the color of each style and of each
  color tag of the text (several colors in one line work), the alignment, the margins and the `\pos` points,
  brought from the picture of the script (`PlayResX` by `PlayResY`) to the picture of the disc, 1920 × 1080
  or 1280 × 720, and never nearer to an edge than the margins of the disc (the title safe area, and the
  padding of the box when there is one). The letters are opaque and the outline stays black, so black or
  very dark letters are lost in it; the **Color** list of the track is disabled, with a sentence that says
  why, and its **Size** still counts. Not kept: transparency, the colors of the outline and of the shadow,
  fonts and sizes, moves, fades, karaoke, drawings, rotation and scaling; the picture of the script is
  stretched over the whole picture of the disc, not over the rectangle of a letterboxed video. A line at the
  top and one at the bottom shown together are written as **one picture** that covers both (a screen of the
  disc has one object here); lines of one alignment that the script puts really apart are drawn over each
  other if they meet, where a player of ASS would move them apart. Each screen is written with a palette of
  its own, up to 254 colors and the transparent one, by the writer of the converted picture tracks; a track
  that does not ask is written byte for byte as before. For a stream of the video, ffmpeg writes the ASS
  stream as it is (`-c:s copy -f ass`) and BDStyler reads it as it reads a file. The plan says what is kept
  and what is not, once for each movie (`title.subtitle_styles_experimental`). **Experimental: a palette of
  that size for each screen and a picture that covers two places have never been tried on a player.**
* **New warnings and checks**, all of them warnings that stop nothing: `disc.subtitle_box_experimental`,
  `title.subtitle_converted_experimental`, `title.subtitle_look_ignored`,
  `title.subtitle_forced_experimental`, `title.subtitle_forced_ignored`,
  `title.subtitle_styles_experimental` and `title.subtitle_keep_styles_ignored` (a track that is not ASS or
  SSA is set to keep its styles), described in the [checks](docs/reference/checks.md); a font that the
  machine lacks, which the Compile dialog, `validate` and `compile` give; and, in the report of the
  compilation, the screens that an offset pushed out of the video.
* **Qualification discs** (`tools/make_qualification_disc.py`, [QUALIFICATION](docs/QUALIFICATION.md)) for
  the three issues, each judged by software and each with its sheet for the day a player plays it:
  `--subtitle-look low|high` (O: a box, the thick outline, a margin of 60 or 120 pixels, a yellow and larger
  English track, the German PGS track copied as it was made), `--bitmap-subtitles` (P: a converted DVD track
  and a converted DVB track, six cues each) and `--subtitle-formats` (Q: an ASS file that keeps its styles,
  a WebVTT file, an SRT file delayed by 1500 ms and a forced SRT file; row Q5 is the open point of the
  forced flag). The judge of each decodes the written `.sup` streams (the pictures, their colors, places and
  times, and, for Q, the forced byte) and **fails on a disc made without the option**. Every row of the
  three sheets says *not tried on a player yet*.

### Changed

* **The Compile disc dialog has two columns**: the output and the encoding of the disc at the left, the
  **Subtitles** group with its preview at the right. The group costs the dialog no height: the window is 28
  pixels lower than in 1.4.4 in each of its states (setup, compiling, finished; DejaVu Sans at 9 points, in
  the five languages), the row of the size and of the color having left the encoding group, and the
  settings still scroll, or are put away while it compiles, where the screen is too short (1.4.4). It is
  at least 1000 pixels wide (720 before). On a screen that leaves less (a 1366 × 768 screen at 150 % leaves
  879 points), the window takes the width of the screen and the settings scroll sideways: the two columns
  need 853 to 920 points in the five languages (DejaVu Sans at 9 points; Segoe UI was not measured).
* **The buttons and the messages of the subtitle files** name the four formats: **Add SRT…** is **Add…**,
  its file dialog lists the SRT, ASS, SSA and WebVTT files, and the message of a file that is not one of
  them (`title.subtitle_unsupported`) names the four. The warning that ASS colors, fonts and positions are
  not kept (`title.subtitle_styles_simplified`) is now given for an `.ass` or `.ssa` file too, once for each
  such track.
* **The picture subtitles of a DVD or a TV recording are ticked** when a video is added, where they were
  listed and unticked, and their check no longer says "not converted to PGS yet, not burned" but that they
  are converted (experimental); XSUB has a sentence of its own.
* **A text track that the video marks as forced is now also written with the forced flag** (experimental)
  when the video is added, where it could only be the track shown **At start** (the first one); a picture
  track (DVD, TV) that it marks as forced is converted and flagged too. Untick **Forced track
  (experimental)** to write the track as before.
* **A project of 1.4.4 that holds what 1.4.4 left out gives another disc**: a title whose project ticks a
  DVD or DVB picture track, or holds a subtitle file of the `.ass`, `.ssa` or `.vtt` kind, now burns it,
  where 1.4.4 left it out with a warning (`title.subtitle_unsupported`). No other project of 1.4.4 changes
  (see Compatibility).

### Fixed

* **The report of the analysis of a title said "not burned yet" of every subtitle track of the video**, the
  text and PGS tracks that BDStyler does burn included (a defect of 1.4.4, there since 1.0.0 at least). Each
  subtitle line of the report now says what the plan does with the track: left out when its track is not
  ticked, copied as it is (PGS), or why it is drawn, converted or not burned (a PGS track made for another
  picture size names both sizes).
* **An SRT file that starts with a UTF-8 mark but holds Windows-1252 bytes** (a script edited by hand), and
  a UTF-16 file cut short, **stopped the compilation with a decoding error** in 1.4.4 (and since 1.0.0 at
  least). The first is now read as Windows-1252, as a file with no mark is, and what a truncated or unpaired
  UTF-16 file has of broken bytes becomes the replacement character.

### Compatibility

The project file is at **schema 6** (5 since 1.3.0): it holds the outline, the margin, the box and the font
of the subtitles (`disc.subtitle_outline`, `disc.subtitle_margin`, `disc.subtitle_box`,
`disc.subtitle_font`) and, for each subtitle track, its `color`, `size`, `offset_ms`, `forced` and
`keep_styles`. Projects and templates of the earlier versions open as before and are saved at schema 6 (the
step from 5 changes nothing in them); **a file saved by 1.5.0, a template included, is refused by 1.4.4 and
the versions before it** ("created by a newer version of BDStyler"), whatever the project uses, since every
file it saves says schema 6: a version that does not know these fields would drop them when it saved the
file again (a disc set to thick letters would be back to normal ones, a color chosen for one track would be
lost). It is the one bump of the release: the three issues share it. All the new fields are optional, and a
field that is missing has the value that writes the disc of before. **What a project made with 1.4.4
writes**: a project that leaves the new choices at their defaults, ticks no DVD or DVB track and holds no
`.ass`, `.ssa` or `.vtt` file writes the same ffmpeg commands, the same subtitle streams and the same files
of the disc as before, byte for byte, and the same plan but for the new fields of each subtitle track, at
their default values. Each of the three changes was checked against the code just before it: the look, on
1080 and on 720p discs, for SRT files, text tracks of a video and copied PGS tracks, with both renderers, by
a harness of 72 streams in 43 runs that found them identical and was shown to see a change when there is
one; the picture tracks, on every project without one (ffmpeg commands, subtitle streams and files of the
disc); the offset, the formats, the forced flag and the styles, on 1080 and on 720p discs, against an
archive of the code before. What differs is said in Changed. The command line has no new option: the project
file carries the choices. The Windows, Linux and macOS applications (macOS 13 and newer, Qt 6.11.3) are
those of 1.4.4 with the changes above, and no macOS 13 or 14 has started them yet ([README](README.md)).
**The Android application** has the look in its editor: **Subtitle outline**, **Subtitle margin** and **Box
behind the subtitles (experimental)** in the **Disc** tab, and, under each subtitle track of the **Titles**
tab, **Letter color** and **Letter size** (for a track drawn from a text), **Offset (ms)** (with − and +
buttons that move it by 100 ms), **Forced subtitles (experimental)** and **Keep the styles of the file
(experimental)**; it takes the four formats of subtitle files and compiles with the same code as the
computer. It **has no preview and cannot change the font**: a font chosen on a computer is kept and saved by
the phone, which draws every subtitle with Liberation Sans and says in its checks that the font is missing.
It has **never run on a phone**: its new choices are held by the tests of its editor, and the continuous
integration checks, through qemu, that the ffmpeg of its APK has the decoders (`dvdsub`, `dvbsub`), the
filters (`format`, `premultiply`, `unpremultiply`, `scale`, `pad`, `settb`, `setpts`), the `png` encoder and
the `image2` muxer that the conversion of DVD and DVB pictures needs.

## 1.4.13 — 2026-12-24

One fix of 2.3.0. The project file and the `.bdtemplate` file do not change.

### Fixed

* **A menu duplicated on Android is a copy of its own** (a fix of 2.3.0). A button that led to its
  own menu now leads to the copy, not to the original; the copy no longer becomes the main menu when
  the project named none; it follows the color variants of the template as its menu does; and a
  second copy gets the next number (**Menu (3)**) rather than the same name twice.

## 1.4.12 — 2026-12-24

One fix of 2.2.1 that the last release of this line did not have. The project file and the `.bdtemplate`
file do not change.

### Fixed

* **The foot of the settings of "Compile disc" shows** (a fix of 2.2.1). Where a long path in a message
  about the disc folder or the image made the settings scroll sideways, their last pixels, at the bottom
  of the "Draft mode" box, were hidden with no bar to reach them.

## 1.4.11 — 2026-12-24

The fixes of 2.1.3, 2.2.0 and 2.2.1, and fixes of 1.5.0 and 2.0.0 that the line had not received, for those who
stay on 1.4: the line receives the fixes of the later versions until 2026-12-25, one week after the publication
of 1.5.0 ([SECURITY](SECURITY.md)). The project file and the `.bdtemplate` file do not change.

### Fixed

* **The Linux packages read videos on recent Linux systems** (a fix of 2.1.3). BDStyler made the ffmpeg and
  ffprobe of the system load its own libraries, which are older there: the two programs did not start
  (``version `GLIBCXX_3.4.32' not found``, for instance), and no video could be read, in the window or by
  `bdstyler-cli`. This was so on most systems newer than Ubuntu 22.04 and Debian 12 on x64, and on a few on
  Arm64 (Ubuntu 26.10, Fedora 43 and 44). If you made the `bdstyler-ffmpeg` folder to get around it, it is no
  longer needed: clear the field under **ffmpeg and ffprobe folder** in **File › Preferences**
  (**Edit › Preferences** in the classic interface), then delete `bdstyler-ffmpeg` from your home folder.
* **Videos added together are put in the order of their names whatever the accents** (a fix of 2.1.3). A letter
  with an accent was sorted after all the others: `Été.mkv` came after `Zoo.mkv`, and `Épisode 2.mkv` after
  `Making of.mkv`. This order decides which slot of a template each video fills, in the window and on Android.
  The accents are now left aside; the Spanish `ñ` is still a letter of its own, after `n`. A name with a
  superscript digit between two numbers, such as `Film 2²3.mkv`, no longer stops the sort with an error (a fix
  of 2.1.0).
* **Key names and words corrected** (a fix of 2.1.3). A simulation calls the Home key by the name that is on the
  keyboard, in French (**Début**, not “Origine”) and in Italian (**Home**, not “Inizio”). In Spanish, the Page
  keys have one name everywhere, **RePág** and **AvPág**. Thirteen Spanish texts, five of them on Android, and
  three Italian ones now address the user as all the others do. Two words were wrong in Spanish.
* **A drag right after a click** (to the system, a double click; a fix of 2.2.0) moved the elements on the
  screen and saved nothing: they were back where they had been at the next change, and the disc was made with
  them there. It now moves them as any drag does, takes a guide lying over an element rather than the element,
  and no longer opens, under the mouse, the hidden pane on the right of the modern interface: a double click now
  brings up the properties when the button is let go. Two quick **Ctrl**+clicks on an element are two clicks,
  one that adds it to the selection and one that takes it out, instead of leaving nothing selected.
* **A selection drawn right after a click** on an empty spot selected nothing, and a drag with the middle button
  right after a middle click did not pan the canvas (a fix of 2.2.0). Both now do what they do after a pause; a
  quick second middle click on an element no longer opens its properties.
* **A click on a guide** could move it (a fix of 2.2.0), by a pixel or a few or onto the grid, and added a step
  to undo: the pixel of the screen under the mouse is often not the pixel of the menu where the guide is. It
  could even remove a guide lying on the edge of the menu. A guide now stays where it is until the mouse moves.
* **F5 pressed during a drag** left the drag to be saved when the button was let go (a fix of 2.2.0), while the
  menu was being simulated, at a place that was not shown. The simulation now gives the drag up, as **Esc**
  does.
* **The label of a button that shows a video is no longer cut at the bottom** (a fix of 2.2.0, finished in
  2.2.1). Under the box that stands for the video, a new button leaves 27 pixels for a line of 48, so the label
  lost its bottom, in the editor and on the disc. Its letters are now as large as that room takes, the same in
  the three states of the button; the font size kept in the project does not change, and other buttons are drawn
  as before. Where that room is less than 1.6 times as high as the letters, a label too long for one line shows
  its first line instead of two cut lines. A font with unusually tall lines, such as Comic Sans MS, can still
  lose a few pixels. Compile again a disc that has such buttons.
* **A picture whose path holds a null character no longer stops the drawing of a menu** (a fix of 2.2.0). Only a
  project file edited by hand can hold such a path. Drawing a menu with a picture of that path stopped with an
  error (`ValueError: stat: embedded null character in path`); the picture is now treated as a file that is
  missing.
* **A second press of Delete in the Titles list no longer deletes what is selected in the menu**
  (a fix of 2.0.0, modern interface). After a title was deleted, no title of the list was current, and the next
  press of **Delete** deleted what was selected in the open menu.
* **The simulation shows the menu without the lines of the editor** (a fix of 2.0.0). The grid, the safe areas
  and the outline of the menu stayed drawn over it when they were shown in the editor.
* **The grid can be seen on a light background** (fixes of 2.0.0 and 2.2.1). Its lines were white on every menu:
  they could not be seen on a white or very light plain color, nor through a clear background on the light theme
  of the modern interface. They are now black there, and stay white elsewhere.
* **The menu fills the editor again after the disc changes between 1080p and 720p** (a fix of 2.0.0), unless you
  set the zoom yourself. It kept the old zoom until the window was resized or **Fit to window** was chosen.
* **The lists of titles and menus stay where you scrolled them** (fixes of 2.0.0 and 2.2.1). A change of the
  project no longer scrolls them back to the current item, nor the project tree of the classic interface. A
  card that was in view stays so when the cards move under it (the panel resized, a menu deleted above it).
* **The analysis report of a title says what the disc does with each subtitle track** (a fix of 1.5.0). Every
  track was said to be “not burned yet”, although text and PGS tracks are burned. Each line now says that the
  track is copied as it is, drawn as images, not selected, or why it cannot be burned.
* **A SubRip file with damaged or mixed encoding no longer stops the compilation** (a fix of 1.5.0). A `.srt`
  file with a UTF-8 byte order mark but Windows-1252 text (an old file saved again by an editor), or a UTF-16
  file that is cut short, stopped it with a decoding error. Both are read now.
* **The warning under the sound settings follows the light or dark mode of the system** (a fix of 2.0.0). After
  a switch, the sentence that says why a sound cannot be kept stayed in the color of the other mode, hard to
  read.
* **A long message of a burning tool no longer makes the Burn window taller than the screen** (a fix of 2.0.0).
  Its buttons went out of reach; the whole message is still in the log. On the smallest screens with large text,
  the window of an ended burn or check now holds as well, though the last lines of its log can be hidden there.
* **A template saved by an earlier version is imported once** (a fix of 2.0.0). Importing the same file a second
  time added a copy, “Name (2)”; the template that is already there is now found. As in 2.0, a file that differs
  only by the description of the template counts as the same one.
* **The text of the empty Diagnose a disc window is no longer cut** (a fix of 2.0.0).
* **The field for the time of a new chapter shows its format whole** (a fix of 2.0.0); a tooltip says that an
  empty field places the chapter after the last one.
* **About BDStyler counts two players, not one** (a fix of 2.0.0): two set-top players have read the discs.
* **Android: the language of a subtitle track has the whole width** (a fix of 2.0.0). In the Titles tab it stood
  in a narrow column beside the buttons, where the name of the language could be cut in two. It now stands on
  its own line, under the number and name of the track.

## 1.4.10 — 2026-12-23

A fix of 2.1.2 for those who stay on 1.4: the line receives the fixes of the later versions until
2026-12-25, one week after the publication of 1.5.0 ([SECURITY](SECURITY.md)). The project file and the
`.bdtemplate` file do not change, and the discs are the same.

### Fixed

* **The last lines of a very long file name are no longer cut** when another title is chosen in a narrow
  panel.

## 1.4.9 — 2026-12-23

The fixes for those who stay on 1.4: the line receives the fixes of the later versions until
2026-12-25, one week after the publication of 1.5.0 ([SECURITY](SECURITY.md)). They are those of 2.1.0,
**a security fix first**, for the music of the menus, and the one of 2.1.1, for long file names. The project
file and the `.bdtemplate` file do not change, and the discs are the same, but a music in an unusual format
is now refused.

### Fixed

* **The music of a menu is read only as a sound.** A file named and begun like a sound can be a list that
  sends ffmpeg to other files of the computer, which a template received from someone else could carry. The
  music of a menu is now read first with ffmpeg restricted to formats that hold their sound, and refused if
  that fails, before anything else reads it. Video files used as a music (MP4, MKV, AVI, MPEG, FLV) are
  still read; a music in an unusual format is refused with a message, to be converted to FLAC or MP3.
* **A long file name no longer widens the panel that shows it.** Files are often named in one long word
  (`Holiday.2026.Episode.03.The.Lighthouse.1080p.BluRay.x265.mkv`). The **File** row of a title, and that of
  the music of a menu, asked for room for the whole of it: the panel then scrolled sideways, and the right
  end of its fields was out of view. Such a name now takes several lines, and the name of a title's file is
  still copied as it is written.
* **Names and paths show as they are written**, even those that look like HTML, in the tool tips, in both of
  these rows and in the **Burn the disc** window.
* **`bdstyler-cli validate` no longer crashes** on a project with an SVG picture that holds text.
* **Templates**: one that uses an identifier twice, or holds text that no file can store, is refused when it
  is read; the pictures of your templates are found again when `BDSTYLER_CONFIG_DIR` is a relative path.

## 1.4.8 — 2026-12-22

The fixes for those who stay on 1.4: the line receives the fixes of the later versions until
2026-12-25, one week after the publication of 1.5.0 ([SECURITY](SECURITY.md)). They are the two fixes that
2.0.1 has, for the diagnosis of a disc and for the project editor of the Android application. Nothing changes
in the project file or in what is written on a disc.

### Fixed

* **The diagnosis of a disc made by another tool goes to its end.** **Diagnose a disc** (and
  `bdstyler-cli inspect`) stopped with “not a PMT”, and judged nothing, on a disc whose clips name another
  table before their program, as discs made by other tools can. The menus that a remote shows over a movie,
  which such discs also have, are read too: a movie that has one is described as a movie, no longer as a menu,
  and its playlist is no longer said to be wrong.
* **Android: a button made from the list of the subtitle tracks shows the track that was meant.** In the
  project editor, the number of a track also counted the checked tracks that the disc cannot take (a PGS
  track made for another size of picture, for instance), which are left out of it: the button showed the next
  track, or none. The numbers are those of the disc now, as they were in the window on a computer. A button
  made before keeps its number: choose its track again if the title has such a track.

## 1.4.7 — 2026-12-22

The fixes for those who stay on 1.4: the line receives the fixes of the later versions until 2026-12-25, one
week after the publication of 1.5.0 ([SECURITY](SECURITY.md)). They are the two fixes that 1.6.2 has, as
does 2.0.0. Every 1.x version with its own burning, since 0.11.0, had both defects, and the lines before
1.4, which are no longer followed, keep them. Nothing changes in the project file or in what is written on a
disc.

### Fixed

* **Return typed in a field of the Burn the disc window no longer starts the burn.** The window gave that
  key to its default button, **Burn**: Return typed in the number of **Copies**, for instance, or pressed
  when the window had just opened (the list of drives has the focus then), started the burn at once, for
  good on a blank disc (a disc that holds data is still asked about first, and the answer is **No** by
  default). It only takes the value now, and the **Burn** button answers Return when it has the focus.
* **A key pressed as a burn starts no longer stops it.** When a burn started, the focus went to **Stop the
  burn**: a single Return or Space stopped it without a question, and lost a blank disc whose writing had
  begun. The focus goes to the log now; Tab reaches the button, and Esc still asks.

## 1.4.6 — 2026-12-22

The fixes for those who stay on 1.4: the line receives the fixes of the later versions until 2026-12-25, one
week after the publication of 1.5.0 ([SECURITY](SECURITY.md)). They are the two fixes that 1.6.1 has too, as
does 2.0.0rc1. Both defects were in every 1.x version until now (the second since 0.12.0), and the lines
before 1.4, which are no longer followed, keep them. Nothing changes in the project file or in what is
written on a disc.

### Fixed

* **Locking an element while it is selected takes its resize handles away** (both interfaces of the
  computer; the Android editor is not concerned). Locking a selected element, with the box **Locked** of the
  **Properties** tab, the padlock of the layers, or Undo and Redo, left its eight handles on the menu, and
  dragging one of them resized the element that the lock was to keep as it is. Unlocking a selected element
  gave no handles back until it was selected again. The handles now follow the lock, and a handle ignores a
  press on a locked element.
* **A command chosen with the arrows and Enter in the command search runs once** (modern interface, since
  0.12.0). The choice reached the search twice, from the field and from the list of results, so a command
  that opens a dialog opened it twice, and a toggle was switched back. A click on a result already ran it
  once.

## 1.4.5 — 2026-12-18

The fix for those who stay on 1.4: the line receives the fixes of the later versions until 2026-12-25,
one week after the publication of 1.5.0 ([SECURITY](SECURITY.md)). Deleting the title or the menu that
starts the disc left the disc without a start in 1.4.4, and in the versions before it: the fix is in
1.6.0 and 1.5.1, and the lines before 1.4 are no longer followed, so they do not have it. Nothing changes
in the project file or in what is written on a disc.

### Fixed

* **Deleting the title or the menu that starts the disc no longer leaves the disc without a start** (on
  the computer and in the Android editor). A disc can start with a title, or on a menu other than the
  main one: the **Direct play** template starts it on its film, and the project file or a phone can say
  so for any title or menu. Deleting that title or that menu left the start of the disc naming what was
  gone: the check of the project reported an error (“Disc startup: the target title does not exist.”),
  the disc could not be compiled, and nothing in the desktop interface could set the start again. The
  start now goes back to the main menu, in the same step of **Undo** as the deletion (**Undo** gives back
  the title or the menu and the start); a start on another title or menu, and the usual start, are left
  alone.

### Changed

* **A test of the windows is firmer.** The test of the lists that follow the project listed the windows
  that the application shows while the garbage collector could run, and one job of the continuous
  integration failed once on it (on Windows with Python 3.11) and passed when it was run again; it now
  lists them with the collector off. The program is not concerned.

## 1.4.4 — 2026-12-18

Fixes of the desktop application: the windows that report on a long operation hold on a small screen
(issue #32), a disc no longer starts on nothing after the empty slots are removed, and the commands of
the title that is shown come with it when the interface is changed. Nothing changes in what is written on
a disc, but for the start of a disc whose first title was an empty slot that stopped. The 1.3, 1.2, 1.1
and 1.0 lines had the same defects and receive the fixes in releases of their own, 1.3.4, 1.2.6, 1.1.8
and 1.0.7 ([SECURITY](SECURITY.md)).

### Fixed

* **The windows that report on a long operation hold on a small screen** (issue #32). While it compiled,
  the Compile disc dialog asked for 842 px in height, and the Burn the disc dialog for 592 to 678 px
  while a disc was burned or checked and after it (Segoe UI, 9 pt): more than many laptop screens leave a
  window, so that the log, the messages and the buttons of a modal window were below the screen. Both
  dialogs now open inside the usable part of the screens that were tried, but for one case (below). Where
  the screen cannot hold the settings together with the progress, the settings (the output and the
  encoding of a compilation; the drive, the options and the note of a burn), which are locked at that
  moment, are put away while the operation runs, and what is left is made to fit: the log gives up room
  where it must (down to five lines of text), and the dialog stays inside the screen when the result
  appears, as high as its messages need. Where the screen is too short for the settings alone, they
  scroll in a part of the window of their own, which keeps the background of the window, is not a stop of
  the keyboard (Tab goes from field to field as before, and the field that it reaches is brought into
  view) and shows no scroll bar where it needs none. The burn dialog gets its settings back when the burn
  or the check is over. Where the screen holds the dialog with everything in it, the minimum heights are
  the same as before (compile 599, 842 and 864 px; burn 359 to 429 px at rest and 592 to 678 px with an
  operation; Segoe UI at 9 pt, in the five languages), the settings do not scroll, and the compile dialog
  (setup) and the burn dialog (idle, disc folder) open 16 to 40 px taller than before, according to the
  language and the font. The window of an unexpected error (640 × 420 at least) and the Diagnose a disc
  window (720 × 540 at least) open inside a small screen too: where the screen leaves them less than
  their minimum, the minimum is lowered to what the screen holds. If a dialog cannot be fitted to its
  screen, it is shown as it is, and the reason is written to the journal. This was tried on simulated
  screens (1024 × 576 and 1920 × 1080 points in the tests, in the five languages, and 911 × 512 for the
  window of an error; seven screens from 911 × 512 to 1536 × 864 with three fonts at 9 and 11.25 points
  in a matrix of measurements, in French) and on the Windows platform of Qt on one real screen (1280 ×
  800 points at 150 %, 752 of them usable), where the four windows stay inside the screen to within a
  pixel; no real screen as small as the simulated ones was used. One case is not held: on the smallest
  simulated screen, 911 × 512 points, with the text at 11.25 points, the window of a finished burn is 7
  px too high (27 px for a finished check): the log and the settings are then at the least that they
  keep, and the frame of a real window comes on top. The modern main window still cannot be made lower
  than 616 points (Segoe UI at 9 points).
* **The main window fits the screen when Qt does not restore the size that it had kept.** Qt's
  `restoreGeometry` gives up, and changes nothing, when the width of the screen is under 0.8 or over 1.25
  times that of the screen where the geometry was kept (measured on the offscreen platform of the tests;
  a laptop panel 1366 pixels wide after a 1920-wide monitor, or a change of the scaling, would be such a
  case: not seen on a real system). The window then kept its default size, 1440 × 900, whatever its
  screen, because it was fitted to the screen at the very first start only. Both interfaces now fit the
  window to the screen after restoring it, in every case.
* **Removing the empty slots no longer leaves a disc that starts on nothing.** When the start of a disc
  played a slot that was removed, and that slot ended with **Stop playback** (or with a change of audio
  track or subtitles alone, which leads nowhere), the start became "no action": the written disc then
  began with its first movie and the check of the disc reported "First Playback: no jump". The start now
  goes to the main menu in that case (to the first title that is kept, on a disc that has no menu), as it
  already did for a loop of removed titles; a start that goes on to a title that is kept still follows
  it, and a start that is not on a removed slot is not touched.
* **Switching to the modern interface with a title shown no longer leaves the commands of that title
  unavailable.** When the interface was changed from the classic one to the modern one while the
  **Title** pane showed a title, the commands of the **Selected title** group of the **Titles** tab
  (choose the video, analyze again, analysis report, rename, delete) stayed grayed out until a title was
  shown again or the project changed, although the pane beside them showed that title. The window that
  takes over now enables the ones that apply to the title of the pane. Nothing changes in the project
  file.

### Changed

* The CI gives the tests of each system 45 minutes, not 30: the tests of one commit (that of 1.4.3) took
  26 minutes on the macOS runner of GitHub in the run of its tag and 16 in the run of the main branch
  that started at the same time, and a job that is stopped at its limit holds back the release job of a
  tag.

## 1.4.3 — 2026-12-16

One fix of the progress bar of the compilation, a known problem of 1.4.1 and 1.4.2. Nothing changes in
what is written on a disc. The 1.3, 1.2, 1.1 and 1.0 lines had the same defect and receive the fix in
releases of their own, 1.3.3, 1.2.5, 1.1.7 and 1.0.6 ([SECURITY](SECURITY.md)).

### Fixed

* **The bar of the progress of the compilation moves while a video whose copy was refused is encoded
  again** (a known problem of 1.4.1 and 1.4.2). When every movie of a disc was to be copied, the copies
  took the whole of the 80 % of the bar that the clips have, so a copy that was refused once its clip was
  examined (the clip is deleted and the title encoded with x264, hours on a slow computer) left nothing of
  the bar for that encoding: it stood at 80 % and the time left grew, as if the compilation were stuck.
  What is left of the bar is now shared again when a copy is refused, from where the bar is, between what
  is left to do: the copies to come, the encoding of that title (by its length, like the titles that are
  encoded from the start), and the writing of the disc and the correction of the arrival times, which keep
  the weight they had. The bar goes on, more slowly, through the encoding, never goes back and ends at
  100 %. The message that names the encoding, and its place (said when the copy is refused, before the
  encoding), are those of 1.4.1. Nothing changes for a disc whose copies are all taken, or whose movies
  are all encoded.

### Changed

* The CI logs out of Docker Hub before it pulls the clean Debian and Ubuntu images that the Debian
  package is installed on: the runner images of GitHub carry credentials that Docker Hub has refused
  since 2026-12-16, and with them even the pull of a public image failed.

## 1.4.2 — 2026-12-16

One fix of the menu editor of the desktop application. Nothing changes in what is written on a disc, nor
in the Android application, which has a menu editor of its own. The 1.3, 1.2, 1.1 and 1.0 lines receive
the fix in releases of their own, 1.3.2, 1.2.4, 1.1.6 and 1.0.5 ([SECURITY](SECURITY.md)).

### Fixed

* **A gesture of the menu editor could be left half done by a release that never came.** A right click
  while the left button is held opens a menu, which takes the release of the button; so do another window
  and a dialog. The editor then never learned that the drag, the resize, the selection box, the guide in
  hand or the panning was over. The element dragged stayed under the mouse, and, if the mouse did not move
  before the next press, a drag of another element could move the first one instead, as far as the second
  was dragged, and write it to the project; a resize left its preview on the element, at a size the
  project never had, and a click on its handle saved it; a selection box could go on selecting under the
  next press, a guide could follow the mouse and the view could go on panning with no button down. The
  right click now gives the gesture up before its menu opens: the elements go back where the project has
  them, nothing is written and no undo step is added. A gesture whose release was lost is also given up at
  the next click and at the first move of the mouse with no button down, so that the next press reaches
  the element under the mouse.
* **Escape did not give up a drag, and saved some resizes.** Escape in the middle of a drag let it go on
  and be written at the release; in the middle of a resize by a handle of the top or the left edge, it
  still saved the new size. Escape now gives up both, for every handle.
* **Loose ends of the same defect.** A resize no longer saves when the right button is clicked with Ctrl
  held; after Ctrl+A in the middle of a drag, the other elements no longer jump to the corner of the menu;
  the middle button that ends a panning no longer leaves an element or a selection box holding the mouse;
  a press on a ruler gives up a guide still in hand.

## 1.4.1 — 2026-12-16

Fixes for the option that 1.4.0 added to force the copy of a video
([#30](https://github.com/pprriieeuurr/BDStyler/issues/30)), after a report that it did not work: the
video of a 45-minute film was encoded again, which took an hour on a slow computer. Nothing changes in what
is written on a disc for a project that does not use the option. The Android application gets no control for
it, but its list of titles and its check now say what the compilation does, and never send to the box that
it does not have.

### Fixed

* **The box "Force the copy (at your own risk)" stayed grey after a title was set to Copy without
  re-encoding.** The panel of the title did not update it while it was itself the one that changed the
  choice, so the box came back only when another title was selected and this one again. Without it, the
  video goes through the checks of a copy, and a video that x264 coded with its own settings (no buffer
  model announced, fewer than four slices in a picture, a key picture every 250 pictures) fails them: the
  clip was made, refused, and the video encoded again. The box now follows the choice at once, in both
  interfaces and on undo and redo, and its tooltip says when it is available.
* **A forced copy no longer ends as an encoding that nobody asked for.** A forced copy was still held to
  the frame rate that the stream announces in its parameters, so a stream that announces 25 pictures a
  second for its 50, or a time base of 1000 or 90000 a second as some muxers write it, was refused after
  its clip was made and encoded again. What the disc declares is now the only check left: H.264, the
  size, the scan type and the frame rate of a row of the table, the frame rate being the disc's whatever
  the stream announces, and a clip that starts on an IDR picture (a clip that does not would have fewer
  chapters than the project, without a word). When a forced copy cannot be made after all, the
  compilation **stops** with the reason and what to do about it, instead of encoding the video: at once,
  before anything is written, when the disc cannot take the video as it is (a 1280×720 video on the
  1080 disc that a new project has, another frame rate than the disc's, a deinterlacing that is asked for,
  a title that is not analyzed or has no video track), where 1.4.0 encoded it all the same, and the message
  gives the reasons of the disc (the level or the bit rate that a forced copy goes without are not among
  them) and says which disc to choose in the compile window (“the disc must be 720p at 50 fps”); after the
  clip is examined when two chapters fall on the same IDR picture, when the clip does not start on an IDR
  picture, when ffmpeg cannot copy it, or when its picture is not the size that the disc declares. Once a
  forced copy is written, a warning lists the checks that it went without.
* **A copy that is refused when its clip is examined is announced when it happens**, in the progress of
  the compilation, before the title is encoded again (it was said at the end only), and the warning says,
  when forcing the copy would have kept it, to tick **Force the copy (at your own risk)** in the panel of
  the title. The plan says the same of a copy that it refuses itself, when forcing would lift every reason.
* **A frame rate that the stream announces and that is no frame rate ended the compilation with an
  error**, for a copy forced or not, instead of refusing the copy: a timing of twenty million ticks a
  second, say. The reason of the refusal now gives the rate that was found.
* **A forced copy is said to be one.** The plan says that the video goes onto the disc without the checks
  of a copy, and names those that the analysis would have made; the report of the analysis says "copied
  without re-encoding, forced copy" for a video that a copy takes (level 5.1, High 10, 90 Mbit/s) where it
  said "to convert"; the list of titles shows **⚠ forced copy**, or **✗ forced copy impossible** when the
  disc cannot take the video; and the line "Analysis" of the panel of the title follows the box at once. The
  warning of a forced copy also names the check of the shape of the picture that it went without (a picture
  that is not shown as 16:9, or an anamorphic 1440×1080 video whose shape is not stated), and the report of
  a title at which the compilation stops no longer says that its frame rate is converted or that it is
  deinterlaced. The flag of a title that was set back to Automatic or to Always re-encode no longer changes
  what the plan says of it.

## 1.4.0 — 2026-12-13

One option of the desktop application, for the video that is copied without re-encoding
([#30](https://github.com/pprriieeuurr/BDStyler/issues/30)). Nothing changes for a project that does not
turn it on.

### Added

* **Force the copy (at your own risk)**, under the **Video** setting of a title set to **Copy without
  re-encoding**: the video is copied even if it fails the checks of a copy (level, reference frames,
  announced bit rate and the others). It must still be H.264 with the size, scan type and frame rate that
  the disc declares, so a 1280×720 video at 50 pictures a second needs a 720p disc. Off by default. **No
  forced copy was tried on a player, and a player may refuse it.** An earlier version of BDStyler ignores
  the option. The Android application does not show it.

## 1.3.4 — 2026-12-18

The fixes of 1.4.4, for those who stay on 1.3: the line receives the fixes of the later versions until
2027-01-13 ([SECURITY](SECURITY.md)). These defects were in 1.3.3 too. Nothing changes in what is written
on a disc, but for the start of a disc whose first title was an empty slot that stopped.

### Fixed

* **The windows that report on a long operation hold on a small screen** (issue #32). While it compiled,
  the Compile disc dialog asked for more height than a small screen leaves a window, and so did the Burn
  the disc dialog while a disc was burned or checked: the log, the messages and the buttons of a modal
  window were below the screen. Both dialogs now open inside the usable part of the screens that were
  tried, but for one case (below). Where the screen cannot hold the settings together with the progress,
  the settings (the output and the encoding of a compilation; the drive, the options and the note of a
  burn), which are locked at that moment, are put away while the operation runs, and what is left is made
  to fit: the log gives up room where it must, and the dialog stays inside the screen when the result
  appears, as high as its messages need. Where the screen is too short for the settings alone, they
  scroll in a part of the window of their own, which keeps the background of the window, is not a stop of
  the keyboard (Tab goes from field to field as before, and the field that it reaches is brought into
  view) and shows no scroll bar where it needs none. The burn dialog gets its settings back when the burn
  or the check is over. Where the screen holds the dialog with everything in it, the settings stay in
  view and do not scroll. The window of an unexpected error and the Diagnose a disc window open inside a
  small screen too: where the screen leaves them less than their minimum, the minimum is lowered to what
  the screen holds. If a dialog cannot be fitted to its screen, it is shown as it is, and the reason is
  written to the journal. This was tried on simulated screens (1024 × 576 and 1920 × 1080 points in the
  tests, in the five languages, and 911 × 512 for the window of an error) and on the Windows platform of
  Qt on one real screen (1280 × 800 points at 150 %, 752 of them usable), where the four windows stay
  inside the screen to within a pixel; no real screen as small as the simulated ones was used. One case
  is not held: on the smallest simulated screen, 911 × 512 points, with the text at 11.25 points, the
  window of a finished burn is 7 px too high (27 px for a finished check). The modern main window still
  cannot be made lower than 616 points (Segoe UI at 9 points).
* **The main window fits the screen when Qt does not restore the size that it had kept.** Qt's
  `restoreGeometry` gives up, and changes nothing, when the width of the screen is under 0.8 or over 1.25
  times that of the screen where the geometry was kept (measured on the offscreen platform of the tests;
  a laptop panel 1366 pixels wide after a 1920-wide monitor, or a change of the scaling, would be such a
  case: not seen on a real system). The window then kept its default size, 1440 × 900, whatever its
  screen, because it was fitted to the screen at the very first start only. Both interfaces now fit the
  window to the screen after restoring it, in every case.
* **Removing the empty slots no longer leaves a disc that starts on nothing.** When the start of a disc
  played a slot that was removed, and that slot ended with **Stop playback** (or with a change of audio
  track or subtitles alone, which leads nowhere), the start became "no action": the written disc then
  began with its first movie and the check of the disc reported "First Playback: no jump". The start now
  goes to the main menu in that case (to the first title that is kept, on a disc that has no menu), as it
  already did for a loop of removed titles; a start that goes on to a title that is kept still follows
  it, and a start that is not on a removed slot is not touched.
* **Switching to the modern interface with a title shown no longer leaves the commands of that title
  unavailable.** When the interface was changed from the classic one to the modern one while the
  **Title** pane showed a title, the commands of the **Selected title** group of the **Titles** tab
  (choose the video, analyze again, analysis report, rename, delete) stayed grayed out until a title was
  shown again or the project changed, although the pane beside them showed that title. The window that
  takes over now enables the ones that apply to the title of the pane. Nothing changes in the project
  file.

### Changed

* The CI gives the tests of each system 45 minutes, not 30, as it does on the main line: the tests of one
  commit of the main line (that of 1.4.3) took 26 minutes on the macOS runner of GitHub in one run and 16
  in another that started at the same time, and a job that is stopped at its limit holds back the release
  job of a tag.

## 1.3.3 — 2026-12-16

The fix of the progress bar of 1.4.3, for those who stay on 1.3: the line receives the fixes of the
later versions until 2027-01-13 ([SECURITY](SECURITY.md)). This defect was in 1.3.2 too. Nothing
changes in what is written on a disc.

### Fixed

* **The bar of the progress of the compilation moves while a video whose copy was refused is encoded
  again.** When every movie of a disc was to be copied, the copies took the whole of the 80 % of the bar
  that the clips have, so a copy that was refused once its clip was examined (the clip is deleted and the
  title encoded with x264, hours on a slow computer) left nothing of the bar for that encoding: it stood
  at 80 % and the time left grew, as if the compilation were stuck. What is left of the bar is now shared
  again when a copy is refused, from where the bar is, between what is left to do: the copies to come, the
  encoding of that title (by its length, like the titles that are encoded from the start), and the writing
  of the disc and the correction of the arrival times, which keep the weight they had. The bar goes on,
  more slowly, through the encoding, never goes back and ends at 100 %. Nothing changes for a disc whose
  copies are all taken, or whose movies are all encoded.

## 1.3.2 — 2026-12-16

The fix of the menu editor of 1.4.2, for those who stay on 1.3: the line receives the fixes of the later
versions until 2027-01-13 ([SECURITY](SECURITY.md)). This defect was in 1.3.1 too. Nothing changes in what
is written on a disc, nor in the Android application, which has a menu editor of its own.

### Fixed

* **A gesture of the menu editor could be left half done by a release that never came.** A right click
  while the left button is held opens a menu, which takes the release of the button; so do another window
  and a dialog. The editor then never learned that the drag, the resize, the selection box, the guide in
  hand or the panning was over. The element dragged stayed under the mouse, and, if the mouse did not move
  before the next press, a drag of another element could move the first one instead, as far as the second
  was dragged, and write it to the project; a resize left its preview on the element, at a size the
  project never had, and a click on its handle saved it; a selection box could go on selecting under the
  next press, a guide could follow the mouse and the view could go on panning with no button down. The
  right click now gives the gesture up before its menu opens: the elements go back where the project has
  them, nothing is written and no undo step is added. A gesture whose release was lost is also given up at
  the next click and at the first move of the mouse with no button down, so that the next press reaches
  the element under the mouse.
* **Escape did not give up a drag, and saved some resizes.** Escape in the middle of a drag let it go on
  and be written at the release; in the middle of a resize by a handle of the top or the left edge, it
  still saved the new size. Escape now gives up both, for every handle.
* **Loose ends of the same defect.** A resize no longer saves when the right button is clicked with Ctrl
  held; after Ctrl+A in the middle of a drag, the other elements no longer jump to the corner of the menu;
  the middle button that ends a panning no longer leaves an element or a selection box holding the mouse;
  a press on a ruler gives up a guide still in hand.

## 1.3.1 — 2026-12-12

Two fixes of the menu editor of the desktop application, and fixes of the documents: the user guide names
what the window names, and the reference of the project file the size of the menus of a 720 disc. Nothing
changes in what is written on a disc, nor in the Android application, which has a menu editor of its own.
The 1.2, 1.1 and 1.0 lines receive the fixes of the editor in releases of their own, 1.2.3, 1.1.5 and
1.0.4, and the 1.2 and 1.1 lines that of the guide ([SECURITY](SECURITY.md)).

### Fixed

* **A drag with snapping off could make an element a pixel wider, narrower, taller or shorter** at some
  zooms, such as 80 % (one step out from 100 %), or 160 % and 400 % on the zoom slider of the modern
  interface, where a small move of the mouse comes to a whole number of pixels of the menu and a half.
  Each edge of each element was rounded on its own to whole pixels, so an element of an odd width or
  height came out a pixel smaller or larger. The undo step was then named "Resize" instead of "Move", the
  hidden members of its group stayed where they were, and two elements dragged together could end a pixel
  nearer or further apart. The elements now land on whole pixels, each at its place rounded once, halves
  going up: a drag keeps their sizes and their layout, and an element may land one pixel to the right of
  or below where 1.3.0 put it, never further.
* **A drag after a lost release could resize an element.** A right click in the middle of a drag or of a
  resize opens a menu, which takes the release of the left button: the element stayed drawn between two
  pixels, or at the size of the preview, and the next drag rounded what was drawn edge by edge and wrote
  it as a resize; with snapping on, the elements dragged with it could be resized too. A drag now starts
  from the sizes of the model and lands each element on whole pixels, and a drag that moves nothing, or an
  arrow key pressed while the button is held, no longer leaves an element drawn away from its place.
* **The user guide named a group of the properties that the window does not have**: the position and the
  size of an element are in its first group, named after its kind (**Text**, **Image**, **Shape** or
  **Button**), not **Geometry**, and the kind of a shape is chosen in **Type**. The Spanish guide called
  the **View** tab of the ribbon **Ver**, the name of a menu of the classic interface: it is **Vista**;
  the Italian one called the **Livelli** command of the classic interface **Riquadro dei livelli**.
* **The reference of the project file gave the positions and the sizes in pixels of a menu of 1920 × 1080
  only**: on a 720 disc they are in pixels of its menus, of 1280 × 720.

## 1.3.0 — 2026-12-12

The picture and the sound of a disc, set the way the video and the player ask for them. **An interlaced
video is deinterlaced**, and a title can keep its fields instead; the **frame rate of the disc is chosen**
(23.976, 25 or 29.97 images a second), and every conversion between the rate of a video and the rate of the
disc is defined and announced; a disc can be **1280 × 720**; **DTS can be copied as it is and lossless sound
kept as Blu-ray LPCM**, and the AC-3 bit rate chosen; the **volume of the sounds BDStyler encodes can be
made the same from one title to the next** (EBU R128); and the video that a disc **copies without
re-encoding** is no longer only 1080p at 23.976 images a second.

**Played in part, and by one player**: five discs of the work in progress (720p at 50 images a second, the
rates 25 and 29.97, a deinterlaced video and native 1080i at 25) started on a Panasonic DP-UB150 on
2026-12-11 and played their movie with its subtitles (French, and German ones that try an earlier fix), with
no delay; the checklists of those discs were not run. 1.3.0 writes the same files for these five
configurations, byte for byte. **No disc with DTS or LPCM sound, a normalized volume, a 720p disc at 23.976
or 59.94, a native 1080i at 29.97, fields built from a source or one of the new copies has been tried on a
player so far.** Each feature that no player has played is marked **experimental** in the program, in the
documentation and in the checks, but for two that only change an ordinary AC-3 sound: the volume
normalization, whose description says that no player has played it, and the AC-3 bit rate, whose rates (192
to 640 kbit/s) are those of the format.

A project made with 1.2.2 writes the same disc as before, but for the interlaced videos (now deinterlaced)
and for the titles set to *Copy without re-encoding* whose video is one of the new formats (now copied); a
video at a whole multiple of the disc rate is thinned at regular steps once its title is analysed again (see
Changed and Fixed). The project file is at **schema 5** (see Compatibility).

### Added

* **Deinterlacing, per title** (*Deinterlacing* in the *Playback* group of the title panel, below *Video*,
  in both interfaces and in the Android editor). *Automatic (from the analysis)*, the default, deinterlaces
  what the analysis says is interlaced (with `bwdif`, one picture per frame, before the picture is fitted to
  the disc); *Do not deinterlace* and *Always deinterlace* (for a file whose fields are wrongly flagged)
  override it. *Automatic* does not recognise a telecined source (pull-down), and it deinterlaces for
  nothing a progressive video that is stored as fields (PsF): *Do not deinterlace* leaves that one as it is.
  A fourth choice, *Native 1080i (experimental)*, writes real 1080i when nothing has to change in the
  picture: the fields of an interlaced source are kept as they are, on a disc at 25 or 29.97 images a
  second, for a source at that rate, exactly 1920 × 1080, in 4:2:0, with its order of fields read from the
  stream; or the fields are built, one field per image, from a progressive source at twice the rate of the
  disc (50 images a second on a disc at 25, 59.94 or 60 on a disc at 29.97). When the video does not fit,
  the title is treated as in *Automatic*, and a warning says why. The preview of the chapter editor shows
  the picture as the encoding will make it (a title that keeps its fields is shown deinterlaced). A video
  that is copied is never deinterlaced: *Always deinterlace* refuses the copy and the title is encoded, and
  an interlaced video that a copy accepts keeps its fields.
* **The frame rate of the disc is a choice**: *Frame rate* in the Compile dialog (23.976, 25 or 29.97 on a
  1080 disc; one undo step; the rate that suits the videos is suggested, only when it differs from the
  current one, and BDStyler never changes the rate by itself, but when the video format changes), a row of
  the information page of the modern interface (*Disc frame rate*), and `--frame-rate RATE` on `validate`,
  `compile` and `inspect --project` (in memory: the project file is never written). The Android editor,
  which already offered the three rates, now takes its list from the video format and refuses a rate that
  the format does not have. A video at another rate gets one defined conversion
  (`title.frame_rate_resampled`, which replaces `title.frame_rate_converted`), with one warning that says
  how many pictures are dropped or repeated each second and whether the steps are even; the analysis report
  has a matching *Frame rate:* line (*Cadence :* in French), and a copied video, which is never converted,
  has none. A progressive video at a whole multiple of the disc rate (50 images on 25; 59.94 or 60 on 29.97;
  47.952 or 48 on 23.976; 100 on 25; 119.88 or 120 on 29.97; and so on) is now thinned at regular steps; a
  title analysed by an earlier version keeps its old choice until it is analysed again. The format has
  progressive 1080 at 23.976 only, so a disc at 25 or 29.97 is declared as 1080i (its whole pictures are
  flagged as interlaced) and carries a warning that says it is experimental.
* **Discs at 1280 × 720 (720p, experimental)**: *Video format* in the Compile dialog of both interfaces and
  in the Android Disc tab, and `--video-format FORMAT` (1080 or 720; 1080p and 720p are accepted) on
  `validate`, `compile` and `inspect --project` (in memory too). A 720 disc has its menus at 1280 × 720 and
  its titles at 23.976, 50 or 59.94 images a second (a video at 25 or 29.97 images a second goes on a disc
  at 50 or 59.94, each picture shown twice); the subtitles are drawn for 1280 × 720. Changing the format is
  **one undo step**: it sets the format, moves the rate to the same cadence (25 to 50, 29.97 to 59.94) and
  converts every menu. A menu that does not match the disc is an error of the checks
  (`menu.resolution_mismatch`, which names both sizes), and the desktop application shows a note and a
  **Convert to the disc format** button for it. Adding the 720 format changes nothing in a disc at 1080: the
  same files, byte for byte, for a progressive video (the exceptions are those of the introduction). On a
  720 disc the rates 25 and 29.97 are refused; *Native 1080i (experimental)* is treated as in *Automatic*,
  and a video that a copy does not take (see below) is encoded instead of copied, each with a warning that
  says why; a subtitle track that already is a picture (PGS) made for another image size, 1920 × 1080 for
  instance, is not written, as it is not scaled, and a note names the two sizes.
* **Sound kept as it is (experimental)**: each audio track of a movie has its own choice, *Converted to AC-3
  if needed* (the default, as before) or *Original sound (experimental)*. A DTS, DTS-HD High Resolution or
  DTS-HD Master Audio track is copied and declared by its profile (DTS Express, DTS 96/24 and a track whose
  profile is not known are converted instead); a lossless sound (TrueHD, MLP, FLAC, ALAC, PCM) is written as
  Blu-ray LPCM, sample for sample, with its own channels and rate (48, 96 or 192 kHz) and in 16 or 24 bits;
  an AC-3 that fits is copied. A sound that the format cannot carry (a mono lossless track, 44.1 kHz, 7.1 at
  24 bits, E-AC-3, AAC…) is converted anyway, and the track says why. A kept sound takes room from the
  picture (a title whose kept sounds leave it less than 4 Mbit/s is refused), and a copied sound is not
  completed with silence: if it is shorter than the film, it stops before the end. **The AC-3 bit rate is a
  setting of the disc** (*AC-3 bit rate*: *Automatic*, which is 192 kbit/s for a stereo track and 448 kbit/s
  from 6 channels, as before, or one of nine rates from 192 to 640 kbit/s; it concerns the tracks that are
  converted to AC-3: a copied AC-3 keeps its rate, and the music of the menus stays at 192 kbit/s). The
  gauge of the disc, *Fitted to the disc* and the limit of the transport stream count a kept sound for what
  it takes. **Never played**: no DTS or LPCM track has been tried on a player, and ffmpeg cannot make DTS-HD
  Master Audio, so that path is tested on the plan and on the declaration only.
* **Volume normalization (EBU R128)**: *Normalize the volume (EBU R128, -23 LUFS)* in the Compile dialog
  and, as *Normalize the volume (-23 LUFS)*, in the Android Disc tab; the information page of the modern
  interface shows it (*Volume normalization*). It is `disc.normalize_loudness` in the project file, off by
  default, which writes exactly the disc of before. Every sound that BDStyler writes by encoding (the AC-3
  of the movies, whatever becomes of their video, and the music of the menus) is measured on its own, then
  written with one constant gain that brings it to **-23 LUFS** without letting its true peak pass -2 dBTP
  or raising it by more than 30 dB, so that the titles of a disc have the same volume. A sound that cannot
  get there (a quiet one with sharp peaks, a very quiet one) is written at the level it reaches, and a
  warning says which; a sound that cannot be measured (silent, shorter than about 0.4 s) is encoded as it
  is, and a warning says so. The compilation takes longer (each sound is read once more) and stops before
  anything is encoded if ffmpeg has no `ebur128` filter. The measure is one pass of ffmpeg's `ebur128` and
  the write a constant gain, not `loudnorm`: its linear mode falls back to its dynamic mode, with the gain
  riding, on a film whose range is wider than the one it is asked for (11 LU in R128), and its own measure
  reads 0.05 to 0.35 LU under the meter that checks the result (see `docs/ARCHITECTURE.md`). The loudness
  range is neither enforced nor shown: a constant gain moves the level and leaves the range as it is (11 LU
  is the figure of R128, which the documents quote, not a limit that BDStyler applies). An AC-3 that
  BDStyler would copy is encoded again, at the AC-3 bit rate of the disc, with the checks saying so; a sound
  that is kept as it is (DTS, LPCM, or an AC-3 set to *Original sound*) is never touched, and the checks say
  that the disc will not be even for it. **Checked by software only**: the sounds of the test discs read
  back at -22.8 to -23.1 LUFS (the program says about 1 LU); no player has played one, and what a listener
  hears depends on its downmix and its own volume setting.
* **Copy without re-encoding, wider (experimental)**: the video of a title that asks to be copied as it is
  (*Copy without re-encoding (experimental)*) was taken only if it was H.264 at 1920 × 1080, progressive, at
  23.976 images a second. What a copy takes is now **one table** (`bdmv/copy_rules.py`) of seven rows:
  **1080p at 23.976** (1920 × 1080, and the anamorphic **1440 × 1080** whose pixels are 4:3, shown as 16:9),
  **1080i at 25 and at 29.97** on a disc at that rate (the fields of the source are kept as they are), and
  **720p at 23.976, 50 and 59.94** on a 720 disc of that rate. A disc declares one format and one rate: a
  video of another format is encoded, never mixed in, and the refusal lists what the disc copies. The clip
  is still examined picture by picture once it is copied, and a copy that it refuses is encoded again, with
  a warning that says why. Interlaced videos are judged on their frames (MBAFF, or whole pictures flagged
  interlaced); **field pictures (PAFF) are refused**, by name. A copied title carries no deinterlacing:
  *Automatic (from the analysis)* and *Do not deinterlace* copy a video that fits, *Always deinterlace*
  still asks for an encoding, and *Native 1080i (experimental)* is what the copy of an interlaced video is.
  **Not copied**: 1080p at 24 images a second (`bdmvkit` has no format that declares it), a 1440 × 1080
  video that is interlaced, a video that ffprobe reads as progressive although it is coded interlaced (the
  25 and 29.97 discs of BDStyler are of that kind). **Played**: only the first row, 1920 × 1080 progressive
  at 23.976, which passed G1 to G3 of the checklist on an LG BD350 (a disc of 1.0.0rc1) and played on a
  Panasonic DP-UB150 (a disc of 1.0.0); **none of the six other formats has been tried as a copy on any
  player** (the 720p and 1080i discs of the work in progress that the Panasonic played in part were encoded,
  not copied). The copy was tried on streams that x264 made for each row, not on files from a camera or from
  television: how many of those pass the examination is not known.
* **Qualification discs** (`tools/make_qualification_disc.py`, [QUALIFICATION](docs/QUALIFICATION.md)) for
  the features above that a player can judge, the AC-3 bit rate excepted, each judged by software and each
  with its sheet for the day a player plays it: `--interlaced` (I: no comb on a moving picture), `--fields`
  (J: native 1080i), `--cadence 25|29.97` (K), `--video-format 720` (L), `--keep-audio` (M: a DTS 5.1 and an
  LPCM 5.1 track, each carrying six tones), `--loudness` (N: four sounds from -35 to -12 LUFS that must come
  out at the same level), and `--copy FORMAT` (G4 to G9: a bonus copied in each of the six other formats of
  the table, whose pictures the tool checks to be those of its source, not encoded again; plain `--copy` is
  the disc it has always made).

### Changed

* **A video that is interlaced is deinterlaced by default**, where it came out with its comb (measured on
  the written clip of a source with the top field first: interlaced, top field first, on every picture). *Do
  not deinterlace* gives the old encoding back, with its warning (`title.interlaced_source`); a deinterlaced
  title carries a note instead (`title.deinterlaced`). Apart from the copy of the new formats (see Added)
  and the regular steps of a title that is analysed again (see Fixed), this is the only change in the disc
  that a project made with 1.2.2 gives.
* **The rate chosen for a video above 40 images a second** (by the Android editor when it builds a disc, and
  suggested in the Compile dialog) is found by halving it for as long as it is above 40, then taking the
  nearest rate of the disc; it used to be halved once (100 images a second gave 29.97, and now gives 25; 90
  gave 29.97, and now gives 23.976).
* The menu resolution of a disc is no longer a setting of its own: it follows the video format
  (`menu.resolution_unsupported` is replaced by `menu.resolution_mismatch`, which names both sizes), and in
  the properties of a menu of the desktop application the *Resolution* list becomes a line of text, with the
  **Convert to the disc format** button.

### Fixed

* **A video at a whole multiple of the disc rate came out with irregular steps** from a Matroska file (or,
  at 47.952 images a second on 23.976, from a transport stream): 59.94 or 60 images a second on a disc at
  29.97, 47.952 or 48 on 23.976, 119.88 or 120 on 29.97, 96 on 23.976. The pictures kept were 1, 2 and 3
  apart instead of 2, or 3, 4 and 5 apart instead of 4, because Matroska writes the time of each picture in
  whole milliseconds, which leaves it half-way between two pictures of the disc, and the `fps` filter breaks
  the tie unevenly. A `select` before the `fps` filter gives regular steps in every container; **a title
  analysed by an earlier version must be analysed again** for it (its warning says so).

### Compatibility

The project file is at **schema 5** (4 since 1.1.0, in the 1.1 and 1.2 lines alike): it holds the
deinterlacing of a title, the video format of the disc, the way an audio track is written, the AC-3 bit rate
and the normalization of the volume. Projects and templates of the earlier versions open as before and are
saved at schema 5; **a file saved by 1.3.0, a template included, is refused by 1.2.2 and the versions before
it** ("created by a newer version of BDStyler") instead of being opened without these choices and saved
again without them. All the new choices are optional and have the value that writes the disc of before; what
changes the disc of a project made with 1.2.2 is said above (Added, Changed and Fixed). The Windows, Linux
and Android applications and the macOS ones (macOS 13 and newer, Qt 6.11.3) are those of 1.2.2 with the
changes above; no macOS 13 or 14 has started them yet ([README](README.md)). The Android application of
1.3.0 has not been started on a phone either: its new choices are held by the tests of its editor, and its
APK was built and its ffmpeg checked by the continuous integration only.

## 1.2.6 — 2026-12-18

The fixes of 1.4.4, for those who stay on 1.2: the line receives the fixes of the later versions until
2027-01-12 ([SECURITY](SECURITY.md)). These defects were in 1.2.5 too. Nothing changes in what is written
on a disc, but for the start of a disc whose first title was an empty slot that stopped.

### Fixed

* **The windows that report on a long operation hold on a small screen** (issue #32). While it compiled,
  the Compile disc dialog asked for more height than a small screen leaves a window, and so did the Burn
  the disc dialog while a disc was burned or checked: the log, the messages and the buttons of a modal
  window were below the screen. Both dialogs now open inside the usable part of the screens that were
  tried, but for one case (below). Where the screen cannot hold the settings together with the progress,
  the settings (the output and the encoding of a compilation; the drive, the options and the note of a
  burn), which are locked at that moment, are put away while the operation runs, and what is left is made
  to fit: the log gives up room where it must, and the dialog stays inside the screen when the result
  appears, as high as its messages need. Where the screen is too short for the settings alone, they
  scroll in a part of the window of their own, which keeps the background of the window, is not a stop of
  the keyboard (Tab goes from field to field as before, and the field that it reaches is brought into
  view) and shows no scroll bar where it needs none. The burn dialog gets its settings back when the burn
  or the check is over. Where the screen holds the dialog with everything in it, the settings stay in
  view and do not scroll. The window of an unexpected error and the Diagnose a disc window open inside a
  small screen too: where the screen leaves them less than their minimum, the minimum is lowered to what
  the screen holds. If a dialog cannot be fitted to its screen, it is shown as it is, and the reason is
  written to the journal. This was tried on simulated screens (1024 × 576 and 1920 × 1080 points in the
  tests, in the five languages, and 911 × 512 for the window of an error) and on the Windows platform of
  Qt on one real screen (1280 × 800 points at 150 %, 752 of them usable), where the four windows stay
  inside the screen to within a pixel; no real screen as small as the simulated ones was used. One case
  is not held: on the smallest simulated screen, 911 × 512 points, with the text at 11.25 points, the
  window of a finished burn is 7 px too high (27 px for a finished check). The modern main window still
  cannot be made lower than 616 points (Segoe UI at 9 points).
* **The main window fits the screen when Qt does not restore the size that it had kept.** Qt's
  `restoreGeometry` gives up, and changes nothing, when the width of the screen is under 0.8 or over 1.25
  times that of the screen where the geometry was kept (measured on the offscreen platform of the tests;
  a laptop panel 1366 pixels wide after a 1920-wide monitor, or a change of the scaling, would be such a
  case: not seen on a real system). The window then kept its default size, 1440 × 900, whatever its
  screen, because it was fitted to the screen at the very first start only. Both interfaces now fit the
  window to the screen after restoring it, in every case.
* **Removing the empty slots no longer leaves a disc that starts on nothing.** When the start of a disc
  played a slot that was removed, and that slot ended with **Stop playback** (or with a change of audio
  track or subtitles alone, which leads nowhere), the start became "no action": the written disc then
  began with its first movie and the check of the disc reported "First Playback: no jump". The start now
  goes to the main menu in that case (to the first title that is kept, on a disc that has no menu), as it
  already did for a loop of removed titles; a start that goes on to a title that is kept still follows
  it, and a start that is not on a removed slot is not touched.
* **Switching to the modern interface with a title shown no longer leaves the commands of that title
  unavailable.** When the interface was changed from the classic one to the modern one while the
  **Title** pane showed a title, the commands of the **Selected title** group of the **Titles** tab
  (choose the video, analyze again, analysis report, rename, delete) stayed grayed out until a title was
  shown again or the project changed, although the pane beside them showed that title. The window that
  takes over now enables the ones that apply to the title of the pane. Nothing changes in the project
  file.

### Changed

* The CI gives the tests of each system 45 minutes, not 20, and the tests with ffmpeg 60, not 30, as it
  does on the main line: the tests of one commit of the main line (that of 1.4.3) took 26 minutes on the
  macOS runner of GitHub in one run and 16 in another that started at the same time, and the tests of
  this line, which take 14 minutes there, would have gone past their 20 minutes on a runner as slow as
  the first (a job that is stopped at its limit holds back the release job of a tag).

## 1.2.5 — 2026-12-16

The fix of the progress bar of 1.4.3, for those who stay on 1.2: the line receives the fixes of the
later versions until 2027-01-12 ([SECURITY](SECURITY.md)). This defect was in 1.2.4 too. Nothing
changes in what is written on a disc.

### Fixed

* **The bar of the progress of the compilation moves while a video whose copy was refused is encoded
  again.** When every movie of a disc was to be copied, the copies took the whole of the 80 % of the bar
  that the clips have, so a copy that was refused once its clip was examined (the clip is deleted and the
  title encoded with x264, hours on a slow computer) left nothing of the bar for that encoding: it stood
  at 80 % and the time left grew, as if the compilation were stuck. What is left of the bar is now shared
  again when a copy is refused, from where the bar is, between what is left to do: the copies to come, the
  encoding of that title (by its length, like the titles that are encoded from the start), and the writing
  of the disc and the correction of the arrival times, which keep the weight they had. The bar goes on,
  more slowly, through the encoding, never goes back and ends at 100 %. Nothing changes for a disc whose
  copies are all taken, or whose movies are all encoded.

## 1.2.4 — 2026-12-16

The fix of the menu editor of 1.4.2, for those who stay on 1.2: the line receives the fixes of the later
versions until 2027-01-12 ([SECURITY](SECURITY.md)). This defect was in 1.2.3 too. Nothing changes in what
is written on a disc, nor in the Android application, which has a menu editor of its own.

### Fixed

* **A gesture of the menu editor could be left half done by a release that never came.** A right click
  while the left button is held opens a menu, which takes the release of the button; so do another window
  and a dialog. The editor then never learned that the drag, the resize, the selection box, the guide in
  hand or the panning was over. The element dragged stayed under the mouse, and, if the mouse did not move
  before the next press, a drag of another element could move the first one instead, as far as the second
  was dragged, and write it to the project; a resize left its preview on the element, at a size the
  project never had, and a click on its handle saved it; a selection box could go on selecting under the
  next press, a guide could follow the mouse and the view could go on panning with no button down. The
  right click now gives the gesture up before its menu opens: the elements go back where the project has
  them, nothing is written and no undo step is added. A gesture whose release was lost is also given up at
  the next click and at the first move of the mouse with no button down, so that the next press reaches
  the element under the mouse.
* **Escape did not give up a drag, and saved some resizes.** Escape in the middle of a drag let it go on
  and be written at the release; in the middle of a resize by a handle of the top or the left edge, it
  still saved the new size. Escape now gives up both, for every handle.
* **Loose ends of the same defect.** A resize no longer saves when the right button is clicked with Ctrl
  held; after Ctrl+A in the middle of a drag, the other elements no longer jump to the corner of the menu;
  the middle button that ends a panning no longer leaves an element or a selection box holding the mouse;
  a press on a ruler gives up a guide still in hand.

## 1.2.3 — 2026-12-12

The fixes of the menu editor of 1.3.1, and its fix of the user guide, for those who stay on 1.2: the line
receives the fixes of the later versions until 2027-01-12 ([SECURITY](SECURITY.md)). These defects were in
1.2.2 too. Nothing changes in what is written on a disc, nor in the Android application, which has a menu
editor of its own.

### Fixed

* **A drag with snapping off could make an element a pixel wider, narrower, taller or shorter** at some
  zooms, such as 80 % (one step out from 100 %), or 160 % and 400 % on the zoom slider of the modern
  interface, where a small move of the mouse comes to a whole number of pixels of the menu and a half.
  Each edge of each element was rounded on its own to whole pixels, so an element of an odd width or
  height came out a pixel smaller or larger. The undo step was then named "Resize" instead of "Move", the
  hidden members of its group stayed where they were, and two elements dragged together could end a pixel
  nearer or further apart. The elements now land on whole pixels, each at its place rounded once, halves
  going up: a drag keeps their sizes and their layout, and an element may land one pixel to the right of
  or below where 1.2.2 put it, never further.
* **A drag after a lost release could resize an element.** A right click in the middle of a drag or of a
  resize opens a menu, which takes the release of the left button: the element stayed drawn between two
  pixels, or at the size of the preview, and the next drag rounded what was drawn edge by edge and wrote
  it as a resize; with snapping on, the elements dragged with it could be resized too. A drag now starts
  from the sizes of the model and lands each element on whole pixels, and a drag that moves nothing, or an
  arrow key pressed while the button is held, no longer leaves an element drawn away from its place.
* **The user guide named a group of the properties that the window does not have**: the position and the
  size of an element are in its first group, named after its kind (**Text**, **Image**, **Shape** or
  **Button**), not **Geometry**, and the kind of a shape is chosen in **Type**. The Spanish guide called
  the **View** tab of the ribbon **Ver**, the name of a menu of the classic interface: it is **Vista**;
  the Italian one called the **Livelli** command of the classic interface **Riquadro dei livelli**.

## 1.2.2 — 2026-12-12

Two fixes, both for the Android application: the menus it draws while they are edited, and for the discs
it compiles. The desktop application and the command line draw the menus with Qt: nothing changes there,
and a disc compiled on a computer is written as 1.2.1 wrote it. The application of 1.2.2 has not been
started on a phone: the fixes are held by the tests that draw the same menus with and without Qt. The 1.1
and 1.0 lines receive both fixes in releases of their own, 1.1.4 and 1.0.3 ([SECURITY](SECURITY.md)).

### Fixed

On Android:

* **A rectangle, an ellipse or a button whose border is wider than both its sides stopped the drawing of
  its menu**: its pictures could not be made, so the editor reported an error instead of drawing the menu
  again, and the compilation was refused ("menu rendering failed: expected a nonnegative input"). One
  pixel more than the larger side was enough: a border of 41 around a shape of 40 × 40. The properties
  offer borders up to 100 for a shape and up to 50 for a button.
* **A button that shows a video and is too small for the sign of the video did the same**: narrower than
  its two margins and lower than one of them, a margin being the border plus 4 pixels, 8 at least. That is
  15 × 7 without a border, 107 × 53 with a border of 50.
* **A border too wide for its box was not drawn as on the computer**, even where the menu was drawn: a
  border as wide as the smaller side of its box or wider (a band of 120 × 16 with a border of 16 lost its
  flat ends); square corners under a border so wide that its inner edges cross, three times the border
  being more than the two sides together (a hole in the shape of a diamond in a square of 40 with a
  border of 27 to 39); round corners or an ellipse under a border wide for them (pointed ends on a flat
  ellipse). Such a border is now drawn as the computer draws it. Where its corners are square, it is
  within one level of color (but for a translucent border of 1 pixel around a box 1 pixel thin, which
  keeps the difference that it had). Where they are round, its two ends are still not the computer's to
  the pixel: a few pixels differ as a rule, some 150 on a long flat shape whose border is nearly as wide
  as it is high (640 × 99 under a border of 100, where 1.2.1 had 2,600). A border that fits its box is
  drawn exactly as before, to the byte, and so are the menus of the built-in templates in every color
  variant.

**Left**: in the menu editor of the phone, what such a border has beyond the box of its element is not
shown; the compiled disc has it
([Compatibility and limits](docs/advanced-guide/10-compatibility-and-limits.md#known-problems-of-160)).

## 1.2.1 — 2026-12-11

Fixes only, found by a search for defects through the whole program. **Compile again a disc made from
videos whose pixels are not square** (a copy of a DVD, HDV, some AVCHD camcorders): they came out
distorted. A disc made from other videos is written as 1.2.0 wrote it, but for the subtitles in Arabic or
Hebrew. No player has played a disc of 1.2.1. The 1.1 and 1.0 lines receive the fixes that concern them in
releases of their own, 1.1.3 and 1.0.2 ([SECURITY](SECURITY.md)): all of them for the 1.1 line; for the 1.0
line, all but the Ctrl drag of a member of a group and the test of the chapter detection, which are about
what came with 1.1.

### Fixed

On the disc:

* **A video whose pixels are not square came out distorted**: a 16:9 DVD at 720 × 576 filled 1350 × 1080
  of the frame instead of 1920 × 1080, a 4:3 one 1620 × 1080 instead of 1440 × 1080, an HDV video at
  1440 × 1080 stayed 1440 wide. The picture is now given square pixels, by its shape on a screen, before
  it is fitted to the frame. A video with square pixels is encoded exactly as before.
* **Subtitles in Arabic or Hebrew had their words in the reverse order**: each word was right, but the
  line was read backwards, word by word. The words are now placed as they are read, from the right, the
  Latin words and the numbers among them from the left. Other subtitles are drawn exactly as before.
* **Two chapters on the same picture made the chapter buttons go to the wrong chapter**, or the build fail
  at its very end ("bdmvkit: … has fewer chapters"): the disc kept one chapter of the two, and every
  chapter after them had another number than the one the buttons asked for. A first chapter a few
  milliseconds after the start did the same. The checks now refuse, before anything is encoded, two
  chapters less than two pictures apart, and say which.
* **A title whose duration is unknown (a raw H.264 stream, for one) could not be built**: each of its
  chapters, the one at the start included, was "past the end of the title".

In the menu editor:

* **A Ctrl drag of a member of a group that was not selected moved that member alone**, then put it back
  when the mouse was released; a Ctrl click made the members jump. The group now moves whole.
* **Arrow keys, Duplicate and Paste crushed a selection against the edge of the menu**: each element was
  stopped by the edge on its own, so a group lost its layout, and the keys the other way did not bring it
  back. The selection now stops as one block, as when the mouse drags it.
* **After an undo or a redo that added or removed a button or a title, the lists of the inspector and of
  the title panel still offered what was gone**, or lacked what had come back: choosing such an entry
  wrote a neighbor, a default button or an end of playback that pointed at nothing.
* **Choosing again the kind of action that a button already has reset its target** to the first title and
  its chapter to 1; and an action made while the project had no title showed the first title as its
  target once there was one. The same kind chosen again changes nothing, and such an action shows
  "(none)".
* **Choosing again the entry that a list already shows, or "Set as main menu" on the main menu, recorded
  an undo step that undid nothing**: a project just saved was marked as modified, and what could be
  redone was lost.
* **A picture file dropped on a menu while the simulation played it was added to the menu.** The
  simulation refuses it, as it refuses every other change.
* **The tab of a menu did not show the "&" of its name** ("Films & bonus"), and took the next character
  for an access key.
* **The tooltip of a title, and of a check in the build dialog, read the name of a title as rich text**:
  "<b>Film</b>" was shown in bold without its tags.

In the projects, the templates and the build:

* **A speech bubble of some sizes could be neither drawn nor built** (about one size in a hundred, 301 ×
  207 for one): the menu that held it stayed empty in the editor, and the build refused with "menu
  rendering impossible:" and no reason. Every size has its outline now, and a menu that cannot be rendered
  always says why.
* **A project could be saved that BDStyler then refused to open**: with a chapter typed at a number of
  hours without end ("99999999999:00:00"), or with a damaged video for which ffprobe gives a chapter, a
  duration, a size or a bit rate beyond what a project file holds. A timecode now names an instant up to
  99:59:59.999, and such numbers of a video count as missing.
* **"Save as template" could lose the template it replaced**: with a project of 200 pictures and pieces
  of music or more, the file written was one that BDStyler refuses to read, and it had taken the place of
  the earlier template. Such a project is refused before anything is written, and a template is read back
  before it replaces another.
* **The language of an .srt file was taken from any word of its name**: "La.Vie.en.Rose.srt" was in
  English, "Film.en.hi.srt" (for the hearing impaired) in Hindi, "Film.fr-CA.srt" in Catalan. The language
  is now read at the end of the name, past "forced", "sdh", "hi", "cc", "default" or "full" and past the
  region of a tag ("pt-BR").
* **An ISO image asked for in a folder that does not exist failed at the very end of the build**, once
  everything was encoded. The folder is now made, like the disc folder; a file standing in its way, or a
  volume that is not there, is refused before anything is encoded.

Burning and diagnosis:

* **An image that could not be read ended the burn with "Internal error … the disc is lost"**, after the
  drive had been taken and, for a new BD-RE, the disc formatted: an image held by another program, or
  whose reading is denied. "Verify a disc" did the same. The image is now opened before the drive is asked
  anything, and a refusal says so and leaves the drive alone. An image that stops reading later (its disk
  or its share went away) is named with what is true of the disc: not touched, rewritable, unusable, or
  burned but not compared.
* **"Diagnose a disc" faulted every disc without a menu** when it compared it with its project ("Top Menu:
  no jump"), although the key plays the first movie, as the guide says.
* **"Diagnose a disc" and `bdstyler-cli inspect` ended with a Python error on some damaged files** instead
  of naming the damage: a clip information file, a stream or a menu cut short, an index with a title of an
  unknown type, a PlayList without an item.

On Android:

* **The disc settings offered 24 frames per second, which no disc of BDStyler can have**: the build
  refused it at its end. The rate is no longer offered; a project that has it is refused by the checks,
  which say what to choose.

### Changed

* **Tests**: the count of the filter graphs that ffmpeg configured holds with ffmpeg 9 too.

### Compatibility

Projects are unchanged (schema 4, as in 1.1.0 and 1.2.0). A project that 1.2.0 accepted with two chapters
less than two pictures apart is now refused by the checks until they are moved apart: its disc was wrong.
An .srt file whose name has a language code in its middle only ("Film.fr.2019.srt") is no longer given that
language when it is added: choose it in the list.

## 1.2.0 — 2026-12-11

The macOS applications are built for **macOS 13** and newer, instead of macOS 14
([issue 29](https://github.com/pprriieeuurr/BDStyler/issues/29)). Nothing in BDStyler needed macOS 14: the
limit came from Qt for Python, whose macOS wheels ask for it since 6.12.0. **Not started on a real
macOS 13 yet**: the machines that build and start the applications run macOS 15. What stands for it: the
applications declare macOS 13, and their build checks that no program or library in them asks for a newer
one.

### Changed

* **The macOS applications embed Qt 6.11.3 and Python 3.14**, the last Qt for Python whose wheels accept
  macOS 13 and the newest Python that it accepts ([`constraints-macos.txt`](constraints-macos.txt)). Those
  of Windows and Linux keep Qt 6.12.1 and Python 3.15. The fixes that only Qt 6.12 has are missing on
  macOS.
* **From source: Qt for Python 6.11.3 at least**, instead of 6.12.1. On macOS 13, install with
  `constraints-macos.txt` and Python 3.14 or older: `constraints.txt` pins a Qt that macOS 13 refuses.
* **The build of the macOS application checks the oldest macOS** (`tools/build_app.py`, "oldest macOS"):
  it fails if the wheel of Qt, written into `LSMinimumSystemVersion`, or the header of a program or library
  of the bundle asks for more than macOS 13. The bindings of Qt for Python are counted apart: their
  headers name macOS 15, in a wheel tagged for macOS 13, but they take nothing from the system that
  macOS 13 lacks.
* The continuous integration runs the macOS tests with the Qt and the Python of the macOS applications,
  and mypy with both Qt versions.

### Fixed

* **The picture of a video could be asked of ffmpeg with a hair more time than its timeout**
  (30.00000000000003 s for 30 s, on a clock that had not moved between two readings): nothing a user could
  see, but a test failed on it once, on Windows, in the continuous integration of 1.1.1.

### Compatibility

Projects and discs are unchanged (schema 4, as in 1.1.0). The Windows, Linux and Android applications are
those of 1.1.1 but for the fix above. On macOS 14 and newer, the application now runs on Qt 6.11.3 instead
of 6.12.1.

## 1.1.8 — 2026-12-18

The fixes of 1.4.4, for those who stay on 1.1: the line receives the fixes of the later versions until
2027-01-11 ([SECURITY](SECURITY.md)). These defects were in 1.1.7 too. Nothing changes in what is written
on a disc, but for the start of a disc whose first title was an empty slot that stopped.

### Fixed

* **The windows that report on a long operation hold on a small screen** (issue #32). While it compiled,
  the Compile disc dialog asked for more height than a small screen leaves a window, and so did the Burn
  the disc dialog while a disc was burned or checked: the log, the messages and the buttons of a modal
  window were below the screen. Both dialogs now open inside the usable part of the screens that were
  tried, but for one case (below). Where the screen cannot hold the settings together with the progress,
  the settings (the output and the encoding of a compilation; the drive, the options and the note of a
  burn), which are locked at that moment, are put away while the operation runs, and what is left is made
  to fit: the log gives up room where it must, and the dialog stays inside the screen when the result
  appears, as high as its messages need. Where the screen is too short for the settings alone, they
  scroll in a part of the window of their own, which keeps the background of the window, is not a stop of
  the keyboard (Tab goes from field to field as before, and the field that it reaches is brought into
  view) and shows no scroll bar where it needs none. The burn dialog gets its settings back when the burn
  or the check is over. Where the screen holds the dialog with everything in it, the settings stay in
  view and do not scroll. The window of an unexpected error and the Diagnose a disc window open inside a
  small screen too: where the screen leaves them less than their minimum, the minimum is lowered to what
  the screen holds. If a dialog cannot be fitted to its screen, it is shown as it is, and the reason is
  written to the journal. This was tried on simulated screens (1024 × 576 and 1920 × 1080 points in the
  tests, in the five languages, and 911 × 512 for the window of an error) and on the Windows platform of
  Qt on one real screen (1280 × 800 points at 150 %, 752 of them usable), where the four windows stay
  inside the screen to within a pixel; no real screen as small as the simulated ones was used. One case
  is not held: on the smallest simulated screen, 911 × 512 points, with the text at 11.25 points, the
  window of a finished burn is 7 px too high (27 px for a finished check). The modern main window still
  cannot be made lower than 616 points (Segoe UI at 9 points).
* **The main window fits the screen when Qt does not restore the size that it had kept.** Qt's
  `restoreGeometry` gives up, and changes nothing, when the width of the screen is under 0.8 or over 1.25
  times that of the screen where the geometry was kept (measured on the offscreen platform of the tests;
  a laptop panel 1366 pixels wide after a 1920-wide monitor, or a change of the scaling, would be such a
  case: not seen on a real system). The window then kept its default size, 1440 × 900, whatever its
  screen, because it was fitted to the screen at the very first start only. Both interfaces now fit the
  window to the screen after restoring it, in every case.
* **Removing the empty slots no longer leaves a disc that starts on nothing.** When the start of a disc
  played a slot that was removed, and that slot ended with **Stop playback** (or with a change of audio
  track or subtitles alone, which leads nowhere), the start became "no action": the written disc then
  began with its first movie and the check of the disc reported "First Playback: no jump". The start now
  goes to the main menu in that case (to the first title that is kept, on a disc that has no menu), as it
  already did for a loop of removed titles; a start that goes on to a title that is kept still follows
  it, and a start that is not on a removed slot is not touched.
* **Switching to the modern interface with a title shown no longer leaves the commands of that title
  unavailable.** When the interface was changed from the classic one to the modern one while the
  **Title** pane showed a title, the commands of the **Selected title** group of the **Titles** tab
  (choose the video, analyze again, analysis report, rename, delete) stayed grayed out until a title was
  shown again or the project changed, although the pane beside them showed that title. The window that
  takes over now enables the ones that apply to the title of the pane. Nothing changes in the project
  file.

### Changed

* The CI gives the tests of each system 45 minutes, not 20, and the tests with ffmpeg 60, not 30, as it
  does on the main line: the tests of one commit of the main line (that of 1.4.3) took 26 minutes on the
  macOS runner of GitHub in one run and 16 in another that started at the same time, and the tests of
  this line, which take 14 minutes there, would have gone past their 20 minutes on a runner as slow as
  the first (a job that is stopped at its limit holds back the release job of a tag).

## 1.1.7 — 2026-12-16

The fix of the progress bar of 1.4.3, for those who stay on 1.1: the line receives the fixes of the
later versions until 2027-01-11 ([SECURITY](SECURITY.md)). This defect was in 1.1.6 too. Nothing
changes in what is written on a disc.

### Fixed

* **The bar of the progress of the compilation moves while a video whose copy was refused is encoded
  again.** When every movie of a disc was to be copied, the copies took the whole of the 80 % of the bar
  that the clips have, so a copy that was refused once its clip was examined (the clip is deleted and the
  title encoded with x264, hours on a slow computer) left nothing of the bar for that encoding: it stood
  at 80 % and the time left grew, as if the compilation were stuck. What is left of the bar is now shared
  again when a copy is refused, from where the bar is, between what is left to do: the copies to come, the
  encoding of that title (by its length, like the titles that are encoded from the start), and the writing
  of the disc and the correction of the arrival times, which keep the weight they had. The bar goes on,
  more slowly, through the encoding, never goes back and ends at 100 %. Nothing changes for a disc whose
  copies are all taken, or whose movies are all encoded.

## 1.1.6 — 2026-12-16

The fix of the menu editor of 1.4.2, for those who stay on 1.1: the line receives the fixes of the later
versions until 2027-01-11 ([SECURITY](SECURITY.md)). This defect was in 1.1.5 too. Nothing changes in what
is written on a disc, nor in the Android application, which has a menu editor of its own.

### Fixed

* **A gesture of the menu editor could be left half done by a release that never came.** A right click
  while the left button is held opens a menu, which takes the release of the button; so do another window
  and a dialog. The editor then never learned that the drag, the resize, the selection box, the guide in
  hand or the panning was over. The element dragged stayed under the mouse, and, if the mouse did not move
  before the next press, a drag of another element could move the first one instead, as far as the second
  was dragged, and write it to the project; a resize left its preview on the element, at a size the
  project never had, and a click on its handle saved it; a selection box could go on selecting under the
  next press, a guide could follow the mouse and the view could go on panning with no button down. The
  right click now gives the gesture up before its menu opens: the elements go back where the project has
  them, nothing is written and no undo step is added. A gesture whose release was lost is also given up at
  the next click and at the first move of the mouse with no button down, so that the next press reaches
  the element under the mouse.
* **Escape did not give up a drag, and saved some resizes.** Escape in the middle of a drag let it go on
  and be written at the release; in the middle of a resize by a handle of the top or the left edge, it
  still saved the new size. Escape now gives up both, for every handle.
* **Loose ends of the same defect.** A resize no longer saves when the right button is clicked with Ctrl
  held; after Ctrl+A in the middle of a drag, the other elements no longer jump to the corner of the menu;
  the middle button that ends a panning no longer leaves an element or a selection box holding the mouse;
  a press on a ruler gives up a guide still in hand.

## 1.1.5 — 2026-12-12

The fixes of the menu editor of 1.3.1, and its fix of the user guide, for those who stay on 1.1: the line
receives the fixes of the later versions until 2027-01-11 ([SECURITY](SECURITY.md)). These defects were in
1.1.4 too. Nothing changes in what is written on a disc, nor in the Android application, which has a menu
editor of its own.

### Fixed

* **A drag with snapping off could make an element a pixel wider, narrower, taller or shorter** at some
  zooms, such as 80 % (one step out from 100 %), or 160 % and 400 % on the zoom slider of the modern
  interface, where a small move of the mouse comes to a whole number of pixels of the menu and a half.
  Each edge of each element was rounded on its own to whole pixels, so an element of an odd width or
  height came out a pixel smaller or larger. The undo step was then named "Resize" instead of "Move", the
  hidden members of its group stayed where they were, and two elements dragged together could end a pixel
  nearer or further apart. The elements now land on whole pixels, each at its place rounded once, halves
  going up: a drag keeps their sizes and their layout, and an element may land one pixel to the right of
  or below where 1.1.4 put it, never further.
* **A drag after a lost release could resize an element.** A right click in the middle of a drag or of a
  resize opens a menu, which takes the release of the left button: the element stayed drawn between two
  pixels, or at the size of the preview, and the next drag rounded what was drawn edge by edge and wrote
  it as a resize; with snapping on, the elements dragged with it could be resized too. A drag now starts
  from the sizes of the model and lands each element on whole pixels, and a drag that moves nothing, or an
  arrow key pressed while the button is held, no longer leaves an element drawn away from its place.
* **The user guide named a group of the properties that the window does not have**: the position and the
  size of an element are in its first group, named after its kind (**Text**, **Image**, **Shape** or
  **Button**), not **Geometry**, and the kind of a shape is chosen in **Type**. The Spanish guide called
  the **View** tab of the ribbon **Ver**, the name of a menu of the classic interface: it is **Vista**;
  the Italian one called the **Livelli** command of the classic interface **Riquadro dei livelli**.

## 1.1.4 — 2026-12-12

The fixes of 1.2.2, for those who stay on 1.1: the line receives the fixes of the later versions until
2027-01-11 ([SECURITY](SECURITY.md)). Both were made in 1.2.2 and were in 1.1.3 too. They are for the Android
application: the menus it draws while they are edited, and for the discs it compiles. The desktop
application and the command line draw the menus with Qt: nothing changes there, and a disc compiled on a
computer is written as 1.1.3 wrote it. The application of 1.1.4 has not been started on a phone: the fixes
are held by the tests that draw the same menus with and without Qt.

### Fixed

On Android:

* **A rectangle, an ellipse or a button whose border is wider than both its sides stopped the drawing of
  its menu**: its pictures could not be made, so the editor reported an error instead of drawing the menu
  again, and the compilation was refused ("menu rendering failed: expected a nonnegative input"). One
  pixel more than the larger side was enough: a border of 41 around a shape of 40 × 40. The properties
  offer borders up to 100 for a shape and up to 50 for a button.
* **A button that shows a video and is too small for the sign of the video did the same**: narrower than
  its two margins and lower than one of them, a margin being the border plus 4 pixels, 8 at least. That is
  15 × 7 without a border, 107 × 53 with a border of 50.
* **A border too wide for its box was not drawn as on the computer**, even where the menu was drawn: a
  border as wide as the smaller side of its box or wider (a band of 120 × 16 with a border of 16 lost its
  flat ends); square corners under a border so wide that its inner edges cross, three times the border
  being more than the two sides together (a hole in the shape of a diamond in a square of 40 with a
  border of 27 to 39); round corners or an ellipse under a border wide for them (pointed ends on a flat
  ellipse). Such a border is now drawn as the computer draws it. Where its corners are square, it is
  within one level of color (but for a translucent border of 1 pixel around a box 1 pixel thin, which
  keeps the difference that it had). Where they are round, its two ends are still not the computer's to
  the pixel: a few pixels differ as a rule, some 150 on a long flat shape whose border is nearly as wide
  as it is high (640 × 99 under a border of 100, where 1.1.3 had 2,600). A border that fits its box is
  drawn exactly as before, to the byte, and so are the menus of the built-in templates in every color
  variant.

**Left**: in the menu editor of the phone, what such a border has beyond the box of its element is not
shown; the compiled disc has it
([Compatibility and limits](docs/advanced-guide/10-compatibility-and-limits.md#known-problems-of-160)).

## 1.1.3 — 2026-12-11

The fixes of 1.2.1 that concern the 1.1 line, for those who stay on 1.1: it receives the fixes of
the later versions until 2027-01-11 ([SECURITY](SECURITY.md)). Every fix below was made in 1.2.1, where a
search for defects through the whole program found them; they were in 1.1.2 too. **Compile again a disc
made from videos whose pixels are not square** (a copy of a DVD, HDV, some AVCHD camcorders): they came
out distorted. A disc made from other videos is written as 1.1.2 wrote it, but for the subtitles in
Arabic or Hebrew. No player has played a disc of 1.1.3.

### Fixed

On the disc:

* **A video whose pixels are not square came out distorted**: a 16:9 DVD at 720 × 576 filled 1350 × 1080
  of the frame instead of 1920 × 1080, a 4:3 one 1620 × 1080 instead of 1440 × 1080, an HDV video at
  1440 × 1080 stayed 1440 wide. The picture is now given square pixels, by its shape on a screen, before
  it is fitted to the frame. A video with square pixels is encoded exactly as before.
* **Subtitles in Arabic or Hebrew had their words in the reverse order**: each word was right, but the
  line was read backwards, word by word. The words are now placed as they are read, from the right, the
  Latin words and the numbers among them from the left. Other subtitles are drawn exactly as before.
* **Two chapters on the same picture made the chapter buttons go to the wrong chapter**, or the build fail
  at its very end ("bdmvkit: … has fewer chapters"): the disc kept one chapter of the two, and every
  chapter after them had another number than the one the buttons asked for. A first chapter a few
  milliseconds after the start did the same. The checks now refuse, before anything is encoded, two
  chapters less than two pictures apart, and say which.
* **A title whose duration is unknown (a raw H.264 stream, for one) could not be built**: each of its
  chapters, the one at the start included, was "past the end of the title".

In the menu editor:

* **A Ctrl drag of a member of a group that was not selected moved that member alone**, then put it back
  when the mouse was released; a Ctrl click made the members jump. The group now moves whole.
* **Arrow keys, Duplicate and Paste crushed a selection against the edge of the menu**: each element was
  stopped by the edge on its own, so a group lost its layout, and the keys the other way did not bring it
  back. The selection now stops as one block, as when the mouse drags it.
* **After an undo or a redo that added or removed a button or a title, the lists of the inspector and of
  the title panel still offered what was gone**, or lacked what had come back: choosing such an entry
  wrote a neighbor, a default button or an end of playback that pointed at nothing.
* **Choosing again the kind of action that a button already has reset its target** to the first title and
  its chapter to 1; and an action made while the project had no title showed the first title as its
  target once there was one. The same kind chosen again changes nothing, and such an action shows
  "(none)".
* **Choosing again the entry that a list already shows, or "Set as main menu" on the main menu, recorded
  an undo step that undid nothing**: a project just saved was marked as modified, and what could be
  redone was lost.
* **A picture file dropped on a menu while the simulation played it was added to the menu.** The
  simulation refuses it, as it refuses every other change.
* **The tab of a menu did not show the "&" of its name** ("Films & bonus"), and took the next character
  for an access key.
* **The tooltip of a title, and of a check in the build dialog, read the name of a title as rich text**:
  "<b>Film</b>" was shown in bold without its tags.

In the projects, the templates and the build:

* **A speech bubble of some sizes could be neither drawn nor built** (about one size in a hundred, 301 ×
  207 for one): the menu that held it stayed empty in the editor, and the build refused with "menu
  rendering impossible:" and no reason. Every size has its outline now, and a menu that cannot be rendered
  always says why.
* **A project could be saved that BDStyler then refused to open**: with a chapter typed at a number of
  hours without end ("99999999999:00:00"), or with a damaged video for which ffprobe gives a chapter, a
  duration, a size or a bit rate beyond what a project file holds. A timecode now names an instant up to
  99:59:59.999, and such numbers of a video count as missing.
* **"Save as template" could lose the template it replaced**: with a project of 200 pictures and pieces
  of music or more, the file written was one that BDStyler refuses to read, and it had taken the place of
  the earlier template. Such a project is refused before anything is written, and a template is read back
  before it replaces another.
* **The language of an .srt file was taken from any word of its name**: "La.Vie.en.Rose.srt" was in
  English, "Film.en.hi.srt" (for the hearing impaired) in Hindi, "Film.fr-CA.srt" in Catalan. The language
  is now read at the end of the name, past "forced", "sdh", "hi", "cc", "default" or "full" and past the
  region of a tag ("pt-BR").
* **An ISO image asked for in a folder that does not exist failed at the very end of the build**, once
  everything was encoded. The folder is now made, like the disc folder; a file standing in its way, or a
  volume that is not there, is refused before anything is encoded.

Burning and diagnosis:

* **An image that could not be read ended the burn with "Internal error … the disc is lost"**, after the
  drive had been taken and, for a new BD-RE, the disc formatted: an image held by another program, or
  whose reading is denied. "Verify a disc" did the same. The image is now opened before the drive is asked
  anything, and a refusal says so and leaves the drive alone. An image that stops reading later (its disk
  or its share went away) is named with what is true of the disc: not touched, rewritable, unusable, or
  burned but not compared.
* **"Diagnose a disc" faulted every disc without a menu** when it compared it with its project ("Top Menu:
  no jump"), although the key plays the first movie, as the guide says.
* **"Diagnose a disc" and `bdstyler-cli inspect` ended with a Python error on some damaged files** instead
  of naming the damage: a clip information file, a stream or a menu cut short, an index with a title of an
  unknown type, a PlayList without an item.

On Android:

* **The disc settings offered 24 frames per second, which no disc of BDStyler can have**: the build
  refused it at its end. The rate is no longer offered; a project that has it is refused by the checks,
  which say what to choose.

### Changed

* **Tests**: the count of the filter graphs that ffmpeg configured holds with ffmpeg 9 too.

### Compatibility

Projects are unchanged (schema 4, as in 1.1.0). A project that 1.1.2 accepted with two chapters less than two
pictures apart is now refused by the checks until they are moved apart: its disc was wrong. An .srt file
whose name has a language code in its middle only ("Film.fr.2019.srt") is no longer given that language
when it is added: choose it in the list.

## 1.1.2 — 2026-12-11

The fix of 1.2.0, for those who stay on 1.1: the 1.1 line receives the fixes of the later versions until
2027-01-11, one month after 1.2.0 ([SECURITY](SECURITY.md)). **Nothing a user can see changes**, and
nothing of what is written on a disc: a project makes the same disc as with 1.1.1. The macOS applications
still ask for macOS 14: macOS 13 came with 1.2.0, with another Qt, and is not a fix.

### Fixed

* **The picture of a video could be asked of ffmpeg with a hair more time than its timeout**
  (30.00000000000003 s for 30 s, on a clock that had not moved between two readings): nothing a user could
  see, but a test failed on it once, on Windows, in the continuous integration of 1.1.1. Fixed in 1.2.0.

### Compatibility

Projects and discs are unchanged (schema 4, as in 1.1.0).

## 1.1.1 — 2026-12-10

One fix, for the discs whose movies bring their own PGS subtitles (the picture subtitles of a Blu-ray
copy). Compile such a disc again to get it; nothing else of what is written on a disc changes.
**Not played by a player yet**: the fix makes these tracks the same, on the disc, as the ones BDStyler draws
from a text, which both players of the trials show, but no player has played a disc of 1.1.1.

### Fixed

* **A PGS subtitle track taken from a video was not shown by a Panasonic DP-UB150**
  ([issue 28](https://github.com/pprriieeuurr/BDStyler/issues/28)), which showed the subtitles that BDStyler
  draws, on the same disc; an LG BD350 showed both. Such a track was copied straight from the video: from a
  Matroska file, each subtitle reached the disc as one packet holding its composition, its palette and its
  picture together, with no time at which to decode them. BDStyler now extracts the track and writes it
  again the way it writes its own: the same pictures at the same instants, one segment per packet, each with
  its decoding and display times. The writing of the disc reads the video once more for that, all its PGS
  tracks at once ("Preparing the PGS subtitles of title…").
* **A PGS track taken from a video could carry a picture too large for one packet** (more than 64 KiB once
  encoded), which ffmpeg then wrote with an "unbounded" length that a player may refuse: a known limit of
  such tracks. These pictures are now split as the ones BDStyler draws are.

### Changed

* The qualification tool (`tools/make_qualification_disc.py`) holds the German track of its movie — the one
  that comes from the video — to the checks of the two others: decoding times, and a packet per segment.

## 1.1.0 — 2026-12-10

The tools around the disc: the menu editor gets a list of layers, rulers with guides, snapping and groups;
the chapter editor shows the pictures of the video and finds chapters by itself; a gauge says how full the
disc is; burning remembers the burner, makes copies, burns a disc folder and checks a disc. **Nothing
written on the disc changes**: a project makes the same disc as with 1.0.0. **Not tried by hand yet**:
burning copies, a disc folder and the verification of a disc ran on the **simulated burner of the tests
only**, never on a real burner nor on a player; the detection of chapters ran with ffmpeg 6.1 only (the log
of ffmpeg 8.1 and later is read as its sources show); the drag and drop of the list of layers was tested
with simulated events only. The project file is at **schema 4** (see Changed).

### Added

* **A gauge of the disc**, in the status bar and above the list of titles, in both interfaces: how much of
  the chosen disc the project may fill, given as an upper bound (with a hatched bar) until the video is
  fitted to the disc, in amber above 90 %, and "Size unknown" with its reason in the tooltip when no
  number exists. Click it to choose the disc (BD-25 or BD-50) and the video quality, one undo step each.
  No disc filled close to its capacity, nor on two layers, has been burned yet.
* **The picture of the title in the chapter editor**: the real picture at the instant chosen, with a slider
  that shows the chapters, steps of one picture and of one second, a timecode, and **Add here** and
  **Move here** buttons that add or move a chapter on the picture shown. The instant of the thumbnail of a
  button is chosen the same way (**Choose on the picture…**). Without ffmpeg, or for a slot, a message
  replaces the picture and a typed timecode still works.
* **Detection of chapters**, in the chapter editor: by black pictures, by silences, by black and silence at
  once (the usual shape of an advert break) or by scene changes, with a minimum gap (0.5 to 240 minutes) and
  a sensitivity, then **Detect**: one pass of ffmpeg, with a progress window and a Cancel button, replaces
  the chapters in a single undo step. A chapter starts where the black or the silence ends. The Android
  editor and the command line do not offer it yet.
* **Burning**
  * The burner, the speed and the eject choice of the last burn are remembered (Preferences, never the
    project); the verification is not: every dialog opens with it ticked. `bdstyler-cli` never reads them.
  * **Verify a disc**: a button of the dialog and `bdstyler-cli burn IMAGE --verify-only` compare a disc
    with its image from its first sector, without any write command (not possible on macOS).
  * **Copies**: a *Copies* field and `burn --copies N` (1 to 99); a disc is never taken for the next blank
    one without a change of disc seen by the drive.
  * **Burn a disc folder** (**File → Burn a disc folder…**, a ribbon button, `bdstyler-cli burn FOLDER`; the
    Compile dialog burns the folder when no ISO image was made): through a temporary image, removed
    afterwards.
* **Menu editor: a list of layers** (**Layers**: a dock in the classic interface, a section of the
  navigation pane in the modern one, shown from the **View** menu or tab): the elements of the menu, front
  first, with the eye and the lock of each, rename (F2 or double click), selection in step with the canvas,
  and drag and drop to change the stacking order. A hidden element stays within reach: its eye shows it
  again, with no need for Undo.
* **Menu editor: rulers and guides** (Ctrl+R): drag a guide out of a ruler, move it, drop it back on a ruler
  or off the menu to remove it; **Clear guides** removes them all in one step. Guides are saved in the
  project and in the templates made from it, and never reach the disc.
* **Menu editor: snapping and grid step**: a moved or resized element is drawn to the edges and centres of
  the other elements, to the frame of the menu, to the guides and to the safe areas, then to the grid, with
  the same reach on the screen at any zoom; the lines met show in pink while dragging. The **grid step**
  (5, 10, 20 or 40 pixels) is chosen in the **View** menu or tab and remembered. Several elements move and
  snap as one block.
* **Menu editor: groups** (Ctrl+G, Ctrl+Shift+G): the selection of one element of a group takes the whole
  group, a group moves as one block, copies get a group of their own, and the stacking order treats a group
  as one block. A double click on an element of a group picks that element alone.

### Changed

* **The project file is now at schema 4**, which holds the guides of the menus and the groups of the
  elements. Projects and templates of earlier versions open as before; a file saved by 1.1.0 is refused by
  1.0.0 and the versions before it ("more recent") instead of being opened without its guides and groups
  and saved again without them. The Android editor keeps them without editing them.
* The Compile dialog shows a warning, with the same caution as the gauge, above 90 % of the disc, where it
  showed a green tick up to 100 %.

### Fixed

* **Menu editor: moving an element with Ctrl pressed, when it was not selected, moved it on the screen but
  did not keep the move**: the element went back to its place when the mouse was released.

## 1.0.7 — 2026-12-18

The fixes of 1.4.4, for those who stay on 1.0: the line receives the fixes of the later versions until
2027-01-10 ([SECURITY](SECURITY.md)). These defects were in 1.0.6 too. Nothing changes in what is written
on a disc, but for the start of a disc whose first title was an empty slot that stopped.

### Fixed

* **The windows that report on a long operation hold on a small screen** (issue #32). While it compiled,
  the Compile disc dialog asked for more height than a small screen leaves a window, and so did the Burn
  the disc dialog while a disc was burned: the log, the messages and the buttons of a modal window were
  below the screen. Both dialogs now open inside the usable part of the screens that were tried, but for
  one case (below). Where the screen cannot hold the settings together with the progress, the settings
  (the output and the encoding of a compilation; the drive, the options and the note of a burn), which
  are locked at that moment, are put away while the operation runs, and what is left is made to fit: the
  log gives up room where it must, and the dialog stays inside the screen when the result appears, as
  high as its messages need. Where the screen is too short for the settings alone, they scroll in a part
  of the window of their own, which keeps the background of the window, is not a stop of the keyboard
  (Tab goes from field to field as before, and the field that it reaches is brought into view) and shows
  no scroll bar where it needs none. The burn dialog gets its settings back when the burn is over. Where
  the screen holds the dialog with everything in it, the settings stay in view and do not scroll. The
  window of an unexpected error and the Diagnose a disc window open inside a small screen too: where the
  screen leaves them less than their minimum, the minimum is lowered to what the screen holds. If a
  dialog cannot be fitted to its screen, it is shown as it is, and the reason is written to the journal.
  This was tried on simulated screens (1024 × 576 and 1920 × 1080 points in the tests, in the five
  languages, and 911 × 512 for the window of an error) and on the Windows platform of Qt on one real
  screen (1280 × 800 points at 150 %, 752 of them usable), where the four windows stay inside the screen
  to within a pixel; no real screen as small as the simulated ones was used. One case is not held: on the
  smallest simulated screen, 911 × 512 points, with the text at 11.25 points, the window of a finished
  burn is 7 px too high. The modern main window still cannot be made lower than 580 points (Segoe UI at 9
  points).
* **The main window fits the screen when Qt does not restore the size that it had kept.** Qt's
  `restoreGeometry` gives up, and changes nothing, when the width of the screen is under 0.8 or over 1.25
  times that of the screen where the geometry was kept (measured on the offscreen platform of the tests;
  a laptop panel 1366 pixels wide after a 1920-wide monitor, or a change of the scaling, would be such a
  case: not seen on a real system). The window then kept its default size, 1440 × 900, whatever its
  screen, because it was fitted to the screen at the very first start only. Both interfaces now fit the
  window to the screen after restoring it, in every case.
* **Removing the empty slots no longer leaves a disc that starts on nothing.** When the start of a disc
  played a slot that was removed, and that slot ended with **Stop playback** (or with a change of audio
  track or subtitles alone, which leads nowhere), the start became "no action": the written disc then
  began with its first movie and the check of the disc reported "First Playback: no jump". The start now
  goes to the main menu in that case (to the first title that is kept, on a disc that has no menu), as it
  already did for a loop of removed titles; a start that goes on to a title that is kept still follows
  it, and a start that is not on a removed slot is not touched.
* **Switching to the modern interface with a title shown no longer leaves the commands of that title
  unavailable.** When the interface was changed from the classic one to the modern one while the
  **Title** pane showed a title, the commands of the **Selected title** group of the **Titles** tab
  (choose the video, analyze again, analysis report, rename, delete) stayed grayed out until a title was
  shown again or the project changed, although the pane beside them showed that title. The window that
  takes over now enables the ones that apply to the title of the pane. Nothing changes in the project
  file.

## 1.0.6 — 2026-12-16

The fix of the progress bar of 1.4.3, for those who stay on 1.0: the line receives the fixes of the
later versions until 2027-01-10 ([SECURITY](SECURITY.md)). This defect was in 1.0.5 too. Nothing
changes in what is written on a disc.

### Fixed

* **The bar of the progress of the compilation moves while a video whose copy was refused is encoded
  again.** When every movie of a disc was to be copied, the copies took the whole of the 80 % of the bar
  that the clips have, so a copy that was refused once its clip was examined (the clip is deleted and the
  title encoded with x264, hours on a slow computer) left nothing of the bar for that encoding: it stood
  at 80 % and the time left grew, as if the compilation were stuck. What is left of the bar is now shared
  again when a copy is refused, from where the bar is, between what is left to do: the copies to come, the
  encoding of that title (by its length, like the titles that are encoded from the start), and the writing
  of the disc and the correction of the arrival times, which keep the weight they had. The bar goes on,
  more slowly, through the encoding, never goes back and ends at 100 %. Nothing changes for a disc whose
  copies are all taken, or whose movies are all encoded.

## 1.0.5 — 2026-12-16

The fix of the menu editor of 1.4.2, for those who stay on 1.0: the line receives the fixes of the later
versions until 2027-01-10 ([SECURITY](SECURITY.md)). This defect was in 1.0.4 too. Nothing changes in what
is written on a disc, nor in the Android application, which has a menu editor of its own.

### Fixed

* **A gesture of the menu editor could be left half done by a release that never came.** A right click
  while the left button is held opens a menu, which takes the release of the button; so do another window
  and a dialog. The editor then never learned that the drag, the resize, the selection box or the panning
  was over. The element dragged stayed under the mouse, and, if the mouse did not move before the next
  press, a drag of another element could move the first one instead, as far as the two elements are apart,
  and write it to the project; a resize left its preview on the element, at a size the project never had,
  and a click on its handle saved it; a selection box could go on selecting under the next press, and the
  view could go on panning with no button down. The right click now gives the gesture up before its menu
  opens: the elements go back where the project has them, nothing is written and no undo step is added. A
  gesture whose release was lost is also given up at the next click and at the first move of the mouse
  with no button down, so that the next press reaches the element under the mouse.
* **Escape in the middle of a drag or of a resize did not put the elements back.** The element stayed
  drawn at the size of the preview until the release, and a drag that the mouse went on moving after
  Escape was written at the release. Escape now puts the element back at once and gives up the drag.
* **Loose ends of the same defect.** A resize no longer saves when the right button is clicked with Ctrl
  held; after Ctrl+A in the middle of a drag, the other elements, which Qt takes to the corner of the menu
  while the button is held, are drawn back where the project has them at the release instead of staying
  there; the middle button that ends a panning no longer leaves an element or a selection box holding the
  mouse.

## 1.0.4 — 2026-12-12

The fixes of the menu editor of 1.3.1, for those who stay on 1.0: the line receives the fixes of the later
versions until 2027-01-10 ([SECURITY](SECURITY.md)). These defects were in 1.0.3 too. Nothing changes in
what is written on a disc, nor in the Android application, which has a menu editor of its own.

### Fixed

* **A drag with snapping off could make an element a pixel wider, narrower, taller or shorter** at some
  zooms, such as 80 % (one step out from 100 %), or 160 % and 400 % on the zoom slider of the modern
  interface, where a small move of the mouse comes to a whole number of pixels of the menu and a half.
  Each edge of each element was rounded on its own to whole pixels, so an element of an odd width or
  height came out a pixel smaller or larger. The undo step was then named "Resize" instead of "Move", and
  two elements dragged together could end a pixel nearer or further apart. The elements now land on whole
  pixels, each at its place rounded once, halves going up: a drag keeps their sizes and their layout, and
  an element may land one pixel to the right of or below where 1.0.3 put it, never further.
* **A drag after a lost release or an Escape could resize an element.** A right click in the middle of a
  drag or of a resize opens a menu, which takes the release of the left button, and Escape in the middle
  of a drag takes the element out of the selection: the element stayed drawn away from its place, between
  two pixels or at the size of the preview, and the next drag rounded what was drawn edge by edge and
  wrote it as a resize. A drag now starts from the sizes of the model and lands each element on whole
  pixels, and at the release each element that the drag did not write (after Escape, an arrow key pressed
  while the button is held, or a mere click) is drawn where the model has it.

## 1.0.3 — 2026-12-12

The fixes of 1.2.2, for those who stay on 1.0: the line receives the fixes of the later versions until
2027-01-10 ([SECURITY](SECURITY.md)). Both were made in 1.2.2 and were in 1.0.2 too. They are for the Android
application: the menus it draws while they are edited, and for the discs it compiles. The desktop
application and the command line draw the menus with Qt: nothing changes there, and a disc compiled on a
computer is written as 1.0.2 wrote it. The application of 1.0.3 has not been started on a phone: the fixes
are held by the tests that draw the same menus with and without Qt.

### Fixed

On Android:

* **A rectangle, an ellipse or a button whose border is wider than both its sides stopped the drawing of
  its menu**: its pictures could not be made, so the editor reported an error instead of drawing the menu
  again, and the compilation was refused ("menu rendering failed: expected a nonnegative input"). One
  pixel more than the larger side was enough: a border of 41 around a shape of 40 × 40. The properties
  offer borders up to 100 for a shape and up to 50 for a button.
* **A button that shows a video and is too small for the sign of the video did the same**: narrower than
  its two margins and lower than one of them, a margin being the border plus 4 pixels, 8 at least. That is
  15 × 7 without a border, 107 × 53 with a border of 50.
* **A border too wide for its box was not drawn as on the computer**, even where the menu was drawn: a
  border as wide as the smaller side of its box or wider (a band of 120 × 16 with a border of 16 lost its
  flat ends); square corners under a border so wide that its inner edges cross, three times the border
  being more than the two sides together (a hole in the shape of a diamond in a square of 40 with a
  border of 27 to 39); round corners or an ellipse under a border wide for them (pointed ends on a flat
  ellipse). Such a border is now drawn as the computer draws it. Where its corners are square, it is
  within one level of color (but for a translucent border of 1 pixel around a box 1 pixel thin, which
  keeps the difference that it had). Where they are round, its two ends are still not the computer's to
  the pixel: a few pixels differ as a rule, some 150 on a long flat shape whose border is nearly as wide
  as it is high (640 × 99 under a border of 100, where 1.0.2 had 2,600). A border that fits its box is
  drawn exactly as before, to the byte, and so are the menus of the built-in templates in every color
  variant.

**Left**: in the menu editor of the phone, what such a border has beyond the box of its element is not
shown; the compiled disc has it.

## 1.0.2 — 2026-12-11

The fixes of 1.2.1 that concern the 1.0 line, for those who stay on 1.0: it receives the fixes of
the later versions until 2027-01-10 ([SECURITY](SECURITY.md)). Every fix below was made in 1.2.1, where a
search for defects through the whole program found them; they were in 1.0.1 too. **Compile again a disc
made from videos whose pixels are not square** (a copy of a DVD, HDV, some AVCHD camcorders): they came
out distorted. A disc made from other videos is written as 1.0.1 wrote it, but for the subtitles in
Arabic or Hebrew. No player has played a disc of 1.0.2. Two fixes of 1.2.1 are not here, being about what
came with 1.1: the Ctrl drag of a member of a group, and a test of the chapter detection.

### Fixed

On the disc:

* **A video whose pixels are not square came out distorted**: a 16:9 DVD at 720 × 576 filled 1350 × 1080
  of the frame instead of 1920 × 1080, a 4:3 one 1620 × 1080 instead of 1440 × 1080, an HDV video at
  1440 × 1080 stayed 1440 wide. The picture is now given square pixels, by its shape on a screen, before
  it is fitted to the frame. A video with square pixels is encoded exactly as before.
* **Subtitles in Arabic or Hebrew had their words in the reverse order**: each word was right, but the
  line was read backwards, word by word. The words are now placed as they are read, from the right, the
  Latin words and the numbers among them from the left. Other subtitles are drawn exactly as before.
* **Two chapters on the same picture made the chapter buttons go to the wrong chapter**, or the build fail
  at its very end ("bdmvkit: … has fewer chapters"): the disc kept one chapter of the two, and every
  chapter after them had another number than the one the buttons asked for. A first chapter a few
  milliseconds after the start did the same. The checks now refuse, before anything is encoded, two
  chapters less than two pictures apart, and say which.
* **A title whose duration is unknown (a raw H.264 stream, for one) could not be built**: each of its
  chapters, the one at the start included, was "past the end of the title".

In the menu editor:

* **Arrow keys, Duplicate and Paste crushed a selection against the edge of the menu**: each element was
  stopped by the edge on its own, so the selection lost its layout, and the keys the other way did not
  bring it back. The selection now stops as one block.
* **After an undo or a redo that added or removed a button or a title, the lists of the inspector and of
  the title panel still offered what was gone**, or lacked what had come back: choosing such an entry
  wrote a neighbor, a default button or an end of playback that pointed at nothing.
* **Choosing again the kind of action that a button already has reset its target** to the first title and
  its chapter to 1; and an action made while the project had no title showed the first title as its
  target once there was one. The same kind chosen again changes nothing, and such an action shows
  "(none)".
* **Choosing again the entry that a list already shows, or "Set as main menu" on the main menu, recorded
  an undo step that undid nothing**: a project just saved was marked as modified, and what could be
  redone was lost.
* **A picture file dropped on a menu while the simulation played it was added to the menu.** The
  simulation refuses it, as it refuses every other change.
* **The tab of a menu did not show the "&" of its name** ("Films & bonus"), and took the next character
  for an access key.
* **The tooltip of a title, and of a check in the build dialog, read the name of a title as rich text**:
  "<b>Film</b>" was shown in bold without its tags.

In the projects, the templates and the build:

* **A speech bubble of some sizes could be neither drawn nor built** (about one size in a hundred, 301 ×
  207 for one): the menu that held it stayed empty in the editor, and the build refused with "menu
  rendering impossible:" and no reason. Every size has its outline now, and a menu that cannot be rendered
  always says why.
* **A project could be saved that BDStyler then refused to open**: with a chapter typed at a number of
  hours without end ("99999999999:00:00"), or with a damaged video for which ffprobe gives a chapter, a
  duration, a size or a bit rate beyond what a project file holds. A timecode now names an instant up to
  99:59:59.999, and such numbers of a video count as missing.
* **"Save as template" could lose the template it replaced**: with a project of 200 pictures and pieces
  of music or more, the file written was one that BDStyler refuses to read, and it had taken the place of
  the earlier template. Such a project is refused before anything is written, and a template is read back
  before it replaces another.
* **The language of an .srt file was taken from any word of its name**: "La.Vie.en.Rose.srt" was in
  English, "Film.en.hi.srt" (for the hearing impaired) in Hindi, "Film.fr-CA.srt" in Catalan. The language
  is now read at the end of the name, past "forced", "sdh", "hi", "cc", "default" or "full" and past the
  region of a tag ("pt-BR").
* **An ISO image asked for in a folder that does not exist failed at the very end of the build**, once
  everything was encoded. The folder is now made, like the disc folder; a file standing in its way, or a
  volume that is not there, is refused before anything is encoded.

Burning and diagnosis:

* **An image that could not be read ended the burn with "Internal error … the disc is lost"**, after the
  drive had been taken and, for a new BD-RE, the disc formatted: an image held by another program, or
  whose reading is denied. The image is now opened before the drive is asked anything, and a refusal says
  so and leaves the drive alone. An image that stops reading later (its disk or its share went away) is
  named with what is true of the disc: not touched, to burn again, unusable, or burned but not compared.
  Written again for this line, whose burner has no "Verify a disc".
* **"Diagnose a disc" faulted every disc without a menu** when it compared it with its project ("Top Menu:
  no jump"), although the key plays the first movie, as the guide says.
* **"Diagnose a disc" and `bdstyler-cli inspect` ended with a Python error on some damaged files** instead
  of naming the damage: a clip information file, a stream or a menu cut short, an index with a title of an
  unknown type, a PlayList without an item.

On Android:

* **The disc settings offered 24 frames per second, which no disc of BDStyler can have**: the build
  refused it at its end. The rate is no longer offered; a project that has it is refused by the checks,
  which say what to choose.

### Compatibility

Projects are unchanged (schema 3, as in 1.0.0). A project that 1.0.1 accepted with two chapters less than two
pictures apart is now refused by the checks until they are moved apart: its disc was wrong. An .srt file
whose name has a language code in its middle only ("Film.fr.2019.srt") is no longer given that language
when it is added: choose it in the list.

## 1.0.1 — 2026-12-11

The fixes of 1.1.0 and 1.1.1, for those who stay on 1.0: the 1.0 line receives the fixes of the later
versions until 2027-01-10, one month after 1.1.0 ([SECURITY](SECURITY.md)). Nothing of what 1.1.0 and
1.2.0 added is here. Compile again a disc whose movies bring their own PGS subtitles to get the fix;
nothing else of what is written on a disc changes. **Not played by a player yet**: the fix makes these
tracks the same, on the disc, as the ones BDStyler draws from a text, which both players of the trials
show, but no player has played a disc of 1.0.1.

### Fixed

* **A PGS subtitle track taken from a video was not shown by a Panasonic DP-UB150**
  ([issue 28](https://github.com/pprriieeuurr/BDStyler/issues/28)), which showed the subtitles that BDStyler
  draws, on the same disc; an LG BD350 showed both. Such a track was copied straight from the video: from a
  Matroska file, each subtitle reached the disc as one packet holding its composition, its palette and its
  picture together, with no time at which to decode them. BDStyler now extracts the track and writes it
  again the way it writes its own: the same pictures at the same instants, one segment per packet, each with
  its decoding and display times. The writing of the disc reads the video once more for that, all its PGS
  tracks at once ("Preparing the PGS subtitles of title…"). Fixed in 1.1.1.
* **A PGS track taken from a video could carry a picture too large for one packet** (more than 64 KiB once
  encoded), which ffmpeg then wrote with an "unbounded" length that a player may refuse: a known limit of
  such tracks. These pictures are now split as the ones BDStyler draws are. Fixed in 1.1.1.
* **Menu editor: moving an element with Ctrl pressed, when it was not selected, moved it on the screen but
  did not keep the move**: the element went back to its place when the mouse was released. Fixed in 1.1.0.

### Compatibility

Projects are unchanged (schema 3): 1.0.1 opens what 1.0.0 saved, and 1.0.0 what 1.0.1 saved. A project
saved by 1.1.0 or later is still refused ("more recent").

## 1.0.0 — 2026-12-09

The first stable version. Its release candidates were tried on the LG BD350, where every test of the
qualification checklist passed but one, fixed below, and burned on Windows; BDStyler itself was used from
its sources, on Windows. Not tried by hand yet: the applications for Windows, macOS and Linux, the project
editor of the Android application, burning on Linux and on macOS, other players (see the README). Compile
again a disc whose menu plays a music to get the fix below.

### Fixed

* **A menu with music blacked the screen for a few seconds each time its music started again, and put the
  selection back on its default button** (seen on the LG BD350, every 20 s with the music of the
  qualification disc). The button chosen now stays chosen when the music starts again, and a music shorter
  than five minutes is repeated end to end on the disc, so that its clip starts again — and the player may
  black the screen — once every five minutes at most. Not played by a player yet.
* **Burning: three BD-R lost.** The drive of the trials refused at 4× the first sector of three CMC Magnetics
  BD-R, a make that it had burned well before, while saying them still blank; written again at once at 2×,
  none of them could be used. The automatic speed now goes up to 2×, and a BD-R whose first write is
  refused is no longer written again: the message tells you to take a new one. After a burn, a disc whose
  first sector cannot be read back is no longer loaded again for ten minutes, to be called "burned but not
  verified": the burn fails at once, naming the error.
* **Modern interface: after a right click on the menu being edited, each change of the selection raised an
  "unexpected error".**

### Changed

* The judges of a finished disc (**Diagnose a disc**, `bdstyler-cli inspect`) check that a menu with music
  names no default button and selects one before its music plays: compared with its project, a disc with a
  menu music made by an earlier version fails them.

## 1.0.0rc2 — 2026-12-08

The release candidate to try: it replaces 1.0.0rc1, tagged the same day and never published.

### Fixed

* **Android: a symbol such as "▶" in a button or a text showed as a box**, in the editor and on the disc:
  the phone draws with Liberation Sans, which lacks it. The triangles, stop, record, check, cross and arrow
  signs that a menu is likely to use are now drawn as the nearest sign the font has ("▶" as "►").
* `SHA256SUMS.txt` named the Debian packages of a release candidate with a "~" that GitHub turns into
  "." when they are attached: they are renamed before the sums are made.

## 1.0.0rc1 — 2026-12-08

The first release candidate of 1.0.0: what its trials find is fixed before 1.0.0 is published.

### Fixed

* **Burning from Linux a disc that holds something** was refused as "used by another program": a desktop
  mounts such a disc as soon as it is put in. BDStyler now unmounts it before the burn; files of the disc
  open elsewhere still stop it. Found by reading the code; no disc has been burned from Linux yet.

### Changed

* The warning about menu music no longer says that no player has played it, and Help → About no longer says
  pre-alpha.
* The CI also installs the Debian package on a clean Ubuntu 26.04.

## 0.17.1 — 2026-12-08

The audio track chosen in a menu is now followed by the set-top player that ignored its number (an LG
BD350), and the subtitles chosen along with it: tried on that player. Compile your project again to make
such a disc.

### Fixed

* **A second audio track chosen in a menu did not play on that player**: whatever a button chose, it played
  the first track listed by the PlayList, as it did for the subtitles before 0.16.1. On a disc where a button
  chooses another track than the first one, the disc now keeps the choice, and every title that has that
  track plays a copy of its PlayList that lists it first, with the subtitles chosen listed first too. A title
  that lacks the track plays its first one. A disc whose buttons choose no second audio track is written as
  before.

### Added

* Warnings when a button chooses an audio track that the title it starts does not have, that other titles
  with several tracks lack, or that is another track there (the disc keeps a number, not a language).

### Changed

* The warning that a player might forget the audio track chosen while a menu plays its music is gone: the
  disc sets it again when each title starts.

## 0.17.0 — 2026-12-08

The Android application edits `.bdstyler` projects. **Its new screens have not been used on a phone yet**:
keep a copy of a project before saving over it. The desktop applications are unchanged.

### Added

* **An editor of projects on Android**: open a project made on a computer, make one from a template, or
  take over the disc of the videos of the phone; change its menus (texts, images, shapes and buttons,
  moved and resized with a finger, their looks, actions and navigation, backgrounds and music), its titles
  (videos, chapters, audio tracks, subtitles), the settings and colors of the disc, with undo and redo;
  save it, and compile it on the phone. A project saved back keeps the paths that the computer reads; a
  file missing on the phone is searched for by its name, or chosen by hand. Changes not saved are offered
  again if Android stops the application.
* The application asks for access to pictures and music too, for those of the menus.

Selecting several elements, copy and paste between menus, the resolution of a menu, the simulation, your
own templates and burning stay on the computer.

## 0.16.1 — 2026-12-08

The subtitle track chosen in a menu now shows on the set-top player that ignored its number (an LG BD350,
tried with a short disc made for it). Compile your project again to make such a disc.

### Fixed

* **A second subtitle track chosen in a menu did not show on that player**: "off" held, but every choice
  showed the first track. The player applied the "shown" flag of the command, not its track number, and
  showed the first track listed by the PlayList. A title that shows another track than its first one,
  chosen in a menu or "at start", now plays a copy of its PlayList that lists that track first, and asks
  for track 1. The player's subtitle key still goes through all the tracks. Software that lists the
  PlayLists of the disc (VLC's list of titles) shows such a copy as a title of its own; the menus are not
  concerned.

### Changed

* Checked against its project ("Diagnose a disc…", `bdstyler-cli inspect --project`), a disc has its
  subtitle tracks judged by their number and by their order in the PlayList.

### Known limit

* The audio track chosen with a button is still set by its number alone: that player may ignore it too
  (not checked).

## 0.16.0 — 2026-12-07

The disc keeps the subtitles chosen in a menu: each title started afterwards shows them. **Not tried on a
set-top player yet.** Compile your project again to make such a disc.

### Fixed

* **Subtitles chosen with a menu button were lost as soon as a title started**: each title set its own "at
  start" subtitles, none by default, so a "Subtitles" menu had no effect on a disc of episodes. The disc now
  remembers the choice (including "no subtitles"), and every title started afterwards applies it, if it has a
  track of that number; otherwise it keeps its own setting. What is remembered is the **number** of the
  track, not its language. The audio track is not remembered this way. A disc whose buttons choose no
  subtitle is made as before.
* **The buttons at the bottom of the window moved away from the mouse** (modern interface): hovering one
  showed its tip on the left of the status bar, and the view and zoom controls stretched into part of the
  room it freed. They keep their width, close together on the right, and their place.

### Changed

* The playback simulation keeps the choice too.
* The warning that a subtitle choice would not hold is gone. Two warnings take its place: a button chooses a
  track that some titles do not have, or one whose language or name differs from one title to another.
* **Diagnose a disc** and `bdstyler-cli inspect` check that the movies keep the choice of each button: a disc
  made by an earlier release, compared with its project, is now reported as not keeping it.

The new texts in English, German, Spanish and Italian have not been reviewed by a native speaker.

## 0.15.0 — 2026-12-07

BDStyler burns rewritable Blu-ray discs (BD-RE) too. The disc is made as before.

### Added

* **BD-RE**: **Burn the disc** and `bdstyler-cli burn` write a BD-RE as well as a blank BD-R. A new one is
  formatted first, once, with spare areas for defective blocks, of the size that the drive proposes: it is
  certified quickly when the drive can do so, and not certified at all by a drive that offers a full
  certification only, which would check the whole disc for about an hour (the full one if it refuses). One
  that already holds something is written over from its start, only once you agreed: the dialog names what it
  holds, and the command line asks for `--overwrite`. A BD-RE is not closed; it is read again and compared
  with the image like a BD-R, and a burn that fails or stops leaves it ready to be burned again. On macOS,
  `hdiutil` erases one only with `bdstyler-cli burn --overwrite` (never tried on a Mac).

### Changed

* The burn dialog shows in an amber color a disc that a burn would erase. Its note, its tooltips and the
  messages that spoke of blank BD-R only now name BD-RE too.

The new texts in English, German, Spanish and Italian have not been reviewed by a native speaker.

## 0.14.0 — 2026-12-07

The colors of a project can be changed once it is made, and you can make templates of your own, to use
again and to share. The disc is made as before.

### Added

* **A color palette** (Design tab of the modern interface, **Menu** menu of the legacy one): the colors that
  the menus show, each one with what it paints. Change one and it changes everywhere it is used, each
  element keeping its transparency. A project made from a template also offers its three variants, previewed:
  choose one and the menus take its colors, those that you painted by hand in other colors keeping theirs.
  Projects made by 0.13.0 or earlier get them too, as long as their menus still have the colors of a
  variant. One step to undo.
* **Your own templates**: **Save as template** (File view, or **File** menu) keeps the menus of the project,
  with their images and music, and its titles as empty video slots, whose names you can change. Your
  templates are offered with the others, in **File → New** and at startup, where they can be renamed,
  deleted, or **exported** to a `.bdtemplate` file to share. A template holds no video, subtitle or chapter.
* **Importing a template** received from someone else: **Import a template…** beside the templates, or drop
  the file on the window. The installers now associate `.bdtemplate` files with BDStyler, as they do
  projects, so that a double click imports one. A template is read as a file from a stranger: nothing in it
  is run, its pictures and music must be what their names say, and its size is limited.

### Changed

* In the start dialog of the legacy interface, the selected template keeps its colors: the selection no
  longer tints its preview.

A project saved by 0.14.0 still opens in 0.13.0, which ignores what records the variants of its template.
The templates of BDStyler and the shapes are those of 0.13.0; the Android application has neither the
palette nor your templates. The new texts in English, German, Spanish and Italian have not been reviewed by a
native speaker.

## 0.13.0 — 2026-12-07

More shapes, more templates, each one in three colorings; in the modern interface, a ribbon that moves and
a main color of your choice. The disc is made as before.

### Added

* **Thirteen new shapes**, besides the rectangle and the ellipse: triangle, diamond, pentagon, hexagon,
  octagon, star, heart, arrow, chevron, parallelogram, cross, banner and speech bubble. **Shape** now opens
  their list (Insert tab of the modern interface; menu and toolbar of the legacy one). A shape turns by
  quarter turns (**Rotation**, in its properties), and the corners of a speech bubble are rounded like
  those of a rectangle.
* **Five new templates**: wedding, birthday, travel (the stops of a trip along a route), sport (a match,
  its highlights and the interviews) and show (acts and backstage, between two curtains).
* **Three variants of each template**: the same menus in other colors, previewed beside the chosen template
  (start dialog of the legacy interface, **File → New** in the modern one).
* **A main color for the modern interface**: the blue of 0.12.0, seven others or one of your own, with
  **View → Main color** or in the Preferences. Whatever the color, it is darkened or lightened where text
  must stay readable on it.
* **The ribbon of the modern interface moves** from one tab to the next: the line under the current tab
  slides to the new one, whose commands come in from its side. Not where Windows turns animations off
  (accessibility settings, “Animation effects”).

### Changed

* In **File → New** (modern interface), the templates scroll above the chosen one, which stays in view with
  its colors and **Create the project**.
* The descriptions of four templates no longer name their colors, which now depend on the variant.
* The Android application offers the five new templates too, in their first coloring.

A project that holds one of the new shapes, as those made from the five new templates do, cannot be opened
by an earlier version of BDStyler, which says so; other projects still open there. The new texts in English,
German, Spanish and Italian have not been reviewed by a native speaker.

## 0.12.0 — 2026-12-07

A modern interface, laid out like an office suite. The earlier one stays, as the **legacy** interface, and
you choose between the two. Nothing new goes on the disc.

### Added

* **A modern interface.** A **ribbon** of tabs (Home, Insert, Design, Titles, Disc, View, Help), which
  folds away with Ctrl+F1 and whose groups fold into a button in a narrow window. Above it: Save, Undo,
  Redo, the name of the project and whether it is saved, and a **search of commands** (`Alt+Q`). On the
  left, the menus as numbered thumbnails and the titles with their state, duration and chapters; on the
  right, the **Properties** and **Title** panels; in the status bar, the editing and simulation views and a
  zoom slider. A **File** view holds the templates and the recent projects, New, Open, the information
  about the project, Help, and the commands on the whole project: save, compile, burn, diagnose,
  preferences. It follows the light or dark colors of the system, and its dialogs take its look.
* **The choice of the interface**: in the Preferences (**Modern** or **Classic (legacy)**), or by one
  command — **View → Classic interface (legacy)** in the modern one, **View → Modern interface** in the
  legacy one. The window changes at once, without closing BDStyler: the open project, its unsaved changes,
  its undo history and its open menus stay. Not while a disc compiles or burns.

### Changed

* **BDStyler now starts with the modern interface.** The window of the earlier releases is unchanged, but
  for the command and the preference above. Each interface keeps the sizes of its own panes. On macOS,
  the menu bar stays at the top of the screen with both.
* The screenshots of the README show the modern interface.
* The self-test of the application (`--self-test`) opens the modern window too.

### Fixed

* At its first start, the window no longer opens larger than the screen, which hid its status bar under the
  taskbar on a Full HD laptop whose display is enlarged to 150 %.

The modern interface has been tried on Windows only, and otherwise by the tests and by the self-test of
the applications that the CI builds: **it has not been used on macOS nor on Linux yet**, and the new texts
in English, German, Spanish and Italian have not been reviewed by a native speaker.

## 0.11.0 — 2026-12-06

BDStyler burns the disc itself — and a fault of the menus, which the first discs it burned showed on a
set-top player, is fixed.

### Added

* **Burning a BD-R from BDStyler.** The **Burn the disc…** button of a successful compilation and
  **File → Burn an ISO image…** now open a dialog of BDStyler: the burners of the machine, what the chosen
  one holds, the speeds that the drive offers for that disc (**Automatic**: up to 4×, no faster), then the
  burn — the image written, the disc closed, **read again in full and compared with the image, byte for
  byte**, and ejected — with its progress, its speed and a log. **Stop the burn** stops it: a disc whose
  writing has begun is then lost, and it is closed properly. A disc that is put in the drive is seen by
  itself, and another disc can be burned from the same dialog. With “Burn the disc at the end of the
  compilation”, the burn starts by itself if a blank BD-R is in the drive.
* On **Windows** and **Linux**, BDStyler commands the drive itself, with the SCSI commands of the optical
  drives: nothing else to install, and no administrator rights on Windows. On **macOS**, it starts
  `hdiutil` and follows it.
* **`bdstyler-cli burn IMAGE`** burns too: `--drive`, `--speed`, `--no-verify`, `--no-eject`, and
  `--list-drives` to name the burners and their disc. Ctrl+C stops the burn.
* **What has been tried**: on Windows, with one burner (HL-DT-ST BU40N, USB) and one kind of disc (CMC
  Magnetics BD-R, 25 GB), three discs of 313 MB burned and verified — three qualification discs, which a
  set-top player then read ([QUALIFICATION §2](docs/QUALIFICATION.md)); a disc filled to its capacity has
  not been burned yet. **On Linux and on macOS, no disc has been burned yet.** Only a blank BD-R is burned:
  no BD-RE, DVD or CD.

### Changed

* **`bdstyler-cli burn IMAGE` used to open the burning tool of the system and return at once**: that is
  now `bdstyler-cli burn IMAGE --system-tool`. In the interface, the tool of the system is the **System
  tool…** button of the burn dialog — for a rewritable disc, a DVD, or a drive on which the burn of
  BDStyler fails.
* The self-test of the application (`--self-test`) also says how BDStyler burns on the system and names
  the optical drives that it finds.

### Fixed

* **Menus whose buttons a set-top player did not draw.** Since 0.4.0, BDStyler chose 255 colors for the
  buttons of a menu, and the last one took entry 255 of the palette — an entry that the Blu-ray format
  keeps transparent, and that a palette does not define. Software players show such a palette as it is
  written; the one set-top player that has tried such discs, an LG BD350, showed the picture of the menu
  and **none of its buttons**, which answered the remote all the same. BDStyler now chooses 254 colors,
  and the entry stays free. **A disc made by 0.4.0 to 0.10.0 has this fault as soon as its menu holds
  antialiased text**: compile it again for a set-top player. The fixed menus are verified by software;
  that player has not played them yet ([QUALIFICATION §5](docs/QUALIFICATION.md)).
* **“Diagnose a disc…” and `bdstyler-cli inspect` report such a palette** in any disc folder: “palette
  0 of the buttons defines entries up to 255”.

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
