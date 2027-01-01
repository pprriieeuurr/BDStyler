# 11. Android in depth

The Android application makes the same discs as the computer, with the same core: the plan, the encoding,
the PGS writer, the ISO image and the judges are the code of the desktop application, run on the phone.
Only the interface and the drawing differ. The [user guide](../user-guide/en/12-android.md) tells how to
use it.

## How it is made

* **The interface** is written in Kotlin with Jetpack Compose. It calls the Python core through a bridge,
  each call answered in JSON (the pictures of the editor, in pixels).
* **The core** is BDStyler's Python package, embedded by [Chaquopy](https://chaquo.com/chaquopy/), with
  `bdmvkit` and `udfkit`. Qt is not there.
* **The drawing** of the menus and subtitles, which Qt does on a computer, is done in pure Python
  (`bdstyler.raster`), with a single family of fonts embedded in the application, Liberation Sans. The
  menus and subtitles of a disc made on a phone are therefore drawn with that font, whatever font the
  project names.
* **ffmpeg and ffprobe** are built for the application from pinned sources: ffmpeg 9.0.3 with x264, linked
  so that they need only what every Android has. Android runs programs only from the folder of the native
  libraries of an application: the APK carries them as `libffmpeg.so` and `libffprobe.so`, and the
  application links them as `ffmpeg` and `ffprobe` in a folder at the head of its `PATH`, again at each
  start (that folder changes with each update).
* **The compilation** runs in a foreground service, with a notification, so that it goes on with the screen
  off and while other applications are used. Its type is "special use": the types that would fit
  otherwise (data sync, media processing) are stopped by Android after six hours, less than some
  compilations take on a phone.

The application needs Android 8 or newer and a 64-bit Arm processor (`arm64-v8a`).

## The quick disc

**Disc of videos** fills a template with videos of the phone, as the computer does when videos are added to
a template and the empty slots removed:

1. the videos (up to eight) are analyzed with ffprobe, then fill the slots of the template in the order of
   their names;
2. the slots left empty are removed, with the buttons that led to them, and so are the buttons that ask a
   video for a chapter it does not have;
3. the frame rate of the disc is chosen from the videos: each one gets the closest frame rate of a disc
   (a video above 40 frames per second counts at half its rate, as many times as it takes), and the frame
   rate that covers most of the length wins; a video filmed at exactly 24 frames per second gets 23.976,
   the only one a disc has near it ([the frame rate of the disc](02-video-and-audio.md#the-frame-rate-of-the-disc));
   the quick disc is a 1080 disc, as a new project is;
4. the project is saved in a working folder, and the phone shows what the disc will hold, what prevents
   it and what degrades it, with the texts of its menus to change;
5. the disc and its ISO image are compiled, then checked by the judges against the plan; only the image
   is kept, in `Download/BDStyler`.

## The project editor

The editor opens and saves the same `.bdstyler` files as the computer. Its changes are made on the model
alone, one operation each, and undone by going back to a copy made before.

* **Paths**: each path read from the file is written back as it was, so that the file still works on the
  computer: a video found elsewhere on the phone keeps, in the file, its path for the computer. A new path
  is written as the computer writes it, relative inside the folder of the project.
* **Files the application cannot open where they are** (given by some applications, or from a cloud
  folder) are copied into `Download/BDStyler/Media`, under the same name (in a folder `2`, `3`… if
  another file already has it), so that the project keeps the name of the file.
* **Missing files**: a project copied from a computer lists the files not found on the phone; **Find them
  on this phone** looks for them by their names.
* **Recovery**: while a project has unsaved changes, a copy is kept in the storage of the application, from
  which they come back (**Resume**) if Android stops the application.
* **The Disc tab** shows a setting that the desktop interface has no field for yet, the **Volume label**
  ([Files and settings](06-files-and-settings.md#settings-the-interface-does-not-show-yet)), and **When the
  disc starts**: the main menu, any menu or any title. On a computer, the **Play when the disc starts** box
  of a title, in its **Title** tab, does the same for a title
  ([Menus in depth](04-menus-in-depth.md#main-menu-first-play-and-top-menu)). The frame rate, the video
  format and the **AC-3 bit rate** are in the **Compile disc** dialog of the computer too.
* **Video format (720p, experimental)**: the Python engine of the editor already does what the **Compile
  disc** dialog of the computer does ([720p discs](02-video-and-audio.md#720p-discs-experimental)):
  `set_disc` takes a `video_format` (`1080` or `720`), moves the frame rate to the rate of the same
  cadence in the new format (25 becomes 50, 29.97 becomes 59.94) and converts every menu, all in one
  undo step; `set_disc` refuses a frame rate that the format of the disc does not have; `set_menu`
  takes a `resolution` only to convert a menu to the size of the disc, and refuses any other size.
  `choices` lists the formats (`video_formats`) and the rates of each (`frame_rates_1080`,
  `frame_rates_720`; `frame_rates` stays the 1080 list). The **Disc** tab shows it as a **Video format**
  row, above the **Frame rate** one, whose list is the one of the format chosen (23.976, 25 and 29.97 on
  1080; 23.976, 50 and 59.94 on 720): choosing 720p moves the rate and converts the menus in one step, as
  on the computer, and the entry of the list says that the format is experimental. Nothing of 720p has been
  tried on a phone; a 720p disc at 50 fps, made on a computer, was played in part on one player (the checklist
  has not been run).
* **DVD discs (AVCHD, since 2.6.0, experimental)**: the disc types of the **Disc** tab include **DVD-5 AVCHD**
  and **DVD-9 AVCHD**, and the plan and the writer are those of the computer
  ([AVCHD discs on DVD](02-video-and-audio.md#avchd-discs-on-dvd-experimental)). The phone burns nothing: a
  computer burns the image. No phone has compiled such a disc, and no player has played one.
* **Analyze again**: next to **Choose the video…** of a title, as on the computer. `op_reanalyze_title` reads
  the video of the title again and applies the same `refreshed_fields` as the desktop
  (`bdstyler.core.media_import`): what the analysis learned is replaced, the tracks and their settings stay as
  long as their streams are in the file, the chapters stay if the title has any, and a video that cannot be
  read changes nothing. It is one undo step. Choosing a video makes the tracks anew. No phone has run it.
* **The Titles tab** has the same **Deinterlacing** choice as the computer (automatic, never, always, and the
  experimental **Native 1080i**), in the same words. The deinterlacer is the `bwdif` filter of the ffmpeg of
  the application, and the interlacer that builds the fields of a progressive video at twice the rate of the
  disc is its `interlace` filter; the ffmpeg is built with the GPL filters (`--enable-gpl`, no filter turned
  off): the CI checks that the build lists both, through qemu. No phone has run them yet, so the choice is as
  untried there as the rest of the editor.
* **The sound of each audio track and the AC-3 bit rate (#7, experimental)**: under the language of each audio
  track, the **Titles** tab has a **Sound on the disc** choice with the two values of the computer, in the
  same words (**Converted to AC-3 if needed**, **Original sound (experimental)**), what the track becomes on
  the disc (the text of the **Disc** column, in full: the inspector of the computer is narrow and abbreviates it), the reason when the original sound cannot be kept, and, when
  it is asked for, a note that nothing of it has been tried on a player. The choice is not offered for a track
  that is not ticked. `set_audio` takes an `audio_mode` (`auto` or `keep`; another value is refused and changes
  nothing) next to `enabled` and `language`, and `choices` lists the modes (`audio_modes`) and the rates
  (`ac3_bit_rates`); the **Disc** tab has an **AC-3 bit rate** row, `set_disc` taking an `ac3_bit_rate`. The
  plan and the writer are those of the computer, so a disc made on a phone keeps a DTS or an LPCM sound as a
  computer does ([Keeping the original sound](02-video-and-audio.md#keeping-the-original-sound-experimental)).
  The build script of the ffmpeg of the application turns no encoder, decoder or parser off
  (`android/ffmpeg/build.sh`), so the `pcm_bluray` encoder and the decoders of the sounds that are kept are
  in it, and the CI lists them through qemu next to the filters above; the refusal of 7.1 at 24 bits does not
  depend on the ffmpeg of the phone. No phone has compiled a disc that keeps its sound.
* **The loudness of the disc (#11, since 1.3.0)**: the **Disc** tab has a **Normalize the volume (-23 LUFS)**
  row after the **AC-3 bit rate** one, with the two choices of the computer (`choices` lists them as
  `normalize_loudness_options`, `off` and `on`, in the words of the interface), and a note under the
  settings that says what the setting does, since a phone has no tooltip. `set_disc` takes a
  `normalize_loudness` of `on` or `off`; any other value is refused (`EditError`) and changes nothing, and
  the state carries it as `disc.normalize_loudness`, with the same two values (the project file keeps a
  boolean, [Project file](../reference/project-file.md)). It is one undo step. The **Sound on the disc**
  text of an AC-3 track that would be copied says that it is **encoded again to set the volume** once the
  setting is on, as the plan does. The plan and the writer are those of the computer, so a phone that
  compiles a project with the setting measures each sound with `ebur128`, the filter of its own ffmpeg, then
  applies a constant gain, as a computer does ([Loudness normalization](02-video-and-audio.md#loudness-normalization)).
  **No phone has measured or compiled a sound this way**: the CI of the application lists neither the
  `ebur128` filter nor the `volume` one of the ffmpeg it builds, as it does the filters above.
* **The look of the subtitles (#10, since 1.5.0)**: the **Disc** tab has a **Subtitle outline** and a
  **Subtitle margin** row with the choices of the computer (`choices` lists them as `subtitle_outlines` and
  `subtitle_margins`), and a **Box behind the subtitles (experimental)** switch (`subtitle_box_options`,
  `off` and `on`) with a note that says it is experimental and why, since a phone has no tooltip. Each
  one is a `set_disc` field, one undo step, a wrong value refused (`EditError`) with nothing changed. The
  **Titles** tab gives each subtitle track drawn from a text a **Letter color** and a **Letter size**
  (`subtitle_track_colors` and `subtitle_track_sizes`, the first entry being the disc's: `op_set_subtitle`
  takes a `color` and a `size`, `""` clears one, one undo step); a PGS track that the disc copies shows them
  disabled with the sentence that says why. The pictures are drawn by the renderer without Qt
  ([The look of the subtitles](03-subtitles.md)), which gives the same box, outline and margin as the
  computer's. **The font is not editable here**: a project made on a computer that names a family keeps it
  when the phone saves it, the **Disc** tab says so (`disc.subtitle_font` is in the state and `set_disc`
  refuses it), and the phone draws every subtitle with **Liberation Sans**, the four files that the
  application bundles; its checks give the list `("Liberation Sans",)` as the families of the device, so a
  font chosen on a computer is reported as missing on the phone, as on a computer that lacks it. **There is
  no preview on the phone**: the renderer without Qt takes about 0.1 to 0.2 s for a screen of two lines on a
  PC and a phone several times that, and a preview would need a call off the interface thread, a PNG and an
  image to show it, which this release does not do. None of it has been tried on a phone, and the look
  itself has not been tried on a player.
* **The pop-up menu of a title (#13, since 2.4.0, experimental)**: the menu that the **Pop-up** key of the
  remote shows over the movie ([Menus in depth](04-menus-in-depth.md#pop-up-menus)). `op_create_popup` gives a
  title the standard one of the computer (`bdstyler.core.standard_popup`, which needs no Qt), in place of the
  one that it may have, in one undo step, and answers its identifier; `op_remove_popup` takes it away. Made
  again, it keeps the identifier of the one that it replaces, so that the screen that shows it goes on
  showing it, after an **Undo** too; the computer gives it a new one, the only difference between the two.
  The state of a title carries it as `popup`, written like a menu of `menus` (`null`: none).
  * **It is edited as any menu**: the operations on a menu, on an element or on a button take its identifier,
    and so do the pictures of the canvas. What a pop-up menu cannot have or be is refused (`EditError`) with
    nothing changed: its background (`set_menu`), its music, its copy, the main menu, `delete_menu`, and any
    action that would lead to it, of a button, of the end of a title or of the start of the disc. The look of
    a button given **to every button of the project** reaches the pop-up menus too. Its pictures are among
    the **Missing files**; a background or a music that a file written by hand gives it is not, since the disc
    does not use them.
  * **On the screen**: the section **Pop-up menu** of the title (`PopupMenu` of `TitlesTab.kt`), and the list
    of the menus, where it comes after the others. The canvas draws behind it the key frame of the movie
    that is nearest to a tenth of its length (many movies begin in the dark), or a dark gray, `#262626`, when
    the phone has no picture of it. The name, the background and the music are not offered, nor the commands
    that duplicate a menu, delete it or make it the main one: **Remove the pop-up menu** takes their place. A
    button without an action reads **Close the menu**, and an action added is a chapter of the title. The
    numbers of the tracks and of the chapters are typed, where the computer has lists. A button of a pop-up
    menu shows no video thumbnail (the play sign is burned in its place): the phone offers the thumbnail only
    for a button that has one already, to take it away.
  * **The simulation** (below, since 2.11.0) shows the menu opening over the movie, as that of the computer
    does. The plan, the writer and the judges are those of the computer, and the menu is drawn by the renderer
    without Qt; a test compiles such a disc on a computer, without Qt, and has it judged
    (`tests/integration/test_disc_without_qt.py`).
  * **The file**: every project that this version saves says schema 15 (12 came with the DVD discs of 2.6,
    13 with the texts that follow the names of videos, 14 with the lengths and fades of menu clips and the
    labels apart, 15 with what 2.11.0 adds), whether or not it has them, and the applications up to 2.10 refuse
    it, as BDStyler does on a computer ([Files and settings](06-files-and-settings.md#the-project-file)).
  * **Nothing of it has been run on a phone or a tablet** (it is compiled and checked by lint).
* **Menus that move, and labels apart (since 2.8.0, experimental)**: the music of a menu has a **Fade-in (s)**
  and a **Fade-out (s)** (whole seconds, 0 to 60; a fraction set on the computer is shown rounded up), and a
  menu with a music or a video behind it a **Menu length (s, 0 = automatic)** (0 to 3600, 1 to 4 becoming
  5). The **Background** of a menu can be a **Looping video**, chosen among the videos of the phone: it is
  measured when chosen or found again and refused if it cannot be read, and the canvas shows its first
  picture. Since the versions after 2.11.0, a menu of the disc has **At the end of its duration**
  (`set_menu_end_action`, [The end of a menu](04-menus-in-depth.md#the-end-of-a-menu), experimental); a still menu
  with an end has a **Menu length (s)** too (5 to 3600, 60 when none was chosen), and the simulation offers **End of
  the menu duration**.
  A video button has a **Label** choice with the places of the computer (**In the button**, **Under
  the picture**, **Right of the picture**, **Left of the picture**, **Above the picture**; a label that the
  computer laid over the picture reads **Placed by hand**). On the canvas, a tap or a drag on the plate takes
  the button, which is moved and resized with its plate; the plate alone cannot be dragged. The plan and the
  writer of the disc are those of the computer ([Menus in depth](04-menus-in-depth.md#a-video-behind-a-menu)).
  Resizing several elements together is on the computer only. Nothing of this has been run on a phone or a
  tablet.
* **Several elements, copy and paste (#26, since 2.11.0)**: a touch on an element selects it, with its group,
  and a second touch on a member of a wholly selected group keeps it alone; touching and holding adds an
  element to the selection or takes it out. A drag moves the selected elements that are not locked as one
  block, which stays inside the menu; the resize corner appears when one element is selected.
  **Duplicate**, **Delete**, **Order**, **Align** and **Distribute** act on the selection with the rules of the
  computer (`bdstyler.core.arrange`, shared by both editors). **Copy**, **Cut** and **Paste** work between the
  menus of a project and from one project to another (`bdstyler.core.clipboard`, the format of the computer's
  clipboard, in the memory of the application): the clipboard is not Android's, is lost when Android stops the
  application and is not shared with the computer. A pasted element keeps its place, unless it would land
  exactly on one already there: the block then moves 24 pixels. On a phone, these commands are a row of
  buttons above the menu; on a tablet, the **Clipboard** and **Arrange** groups of the toolbar.
* **The actions of 2.11.0**: a button's actions include **Play titles in a row** (its titles, ticked and put
  in order), **Choose by** for the sound and the subtitles (track number or language) and **Resume playback**
  (experimental), as on the computer ([Menus in depth](04-menus-in-depth.md#actions)).
* **Photo slideshows (experimental)**: a project that holds one opens; its title says that it shows photos, only
  the names of its chapters can be changed, and its missing photos and music are found with the other
  files. The application makes its disc but cannot make or edit a slideshow
  ([Photo slideshows](02-video-and-audio.md#photo-slideshows-experimental)); **Replace with a video…** asks
  first.
* **The simulation (#26, since 2.11.0)**: **Simulate** (above the menu on a phone; in the toolbar, the search
  of commands and with F5 on a tablet) tries the disc with a remote control, as the
  [simulation](../user-guide/en/08-trying-the-disc.md) of the computer does, with the same player
  (`bdstyler.core.playback`) on the plan of the disc. It starts from the menu shown (from a pop-up menu: with
  the movie playing and that menu open) and never plays the First Play; the movies are told in words, not
  played. The remote has **Top Menu**, **Pop-up menu**, the arrows and **OK**, the chapter keys and **End of
  the title**; a keyboard or a TV remote works too. Where the disc cannot be made yet, its menus alone are
  simulated, with the reason: there, **Top Menu** goes to the main menu, which the computer does not do in
  that mode.
* **Templates of your own (#26, since 2.11.0)**: the [`.bdtemplate` files](05-templates.md#the-bdtemplate-file)
  of the computer. **New project…** offers **My templates** before BDStyler's, each with **Export…**,
  **Rename…** and **Delete**, and **Import a template…** (a file over 600 MiB is refused); **Save as
  template…** (the menu of the editor on a phone, the **File** menu on a tablet) keeps the open project. The
  application keeps them in its private storage: uninstalling it or clearing its data deletes them, so export
  the ones to keep. A project made from one gets copies of its pictures and musics in
  `Download/BDStyler/Media/Templates` (in the application's own folder where `Download` cannot be written).
  **Add an empty slot** (`op_add_slot`, [`new_slot`](../../src/bdstyler/core/slots.py) of the core) gives a
  project more titles than it has videos, for such a template, as on the computer. There is no renaming of
  slots nor keeping of linked files, and the [quick disc](#the-quick-disc) uses
  BDStyler's templates only.

Nothing of what 2.11.0 adds, nor **Add an empty slot**, has been run on a phone or a tablet: they are compiled
and checked by lint, and their Python side is tested on a computer.

What neither editor does, compared with the computer: group elements, burn, make or edit a photo slideshow,
or import a DVDStyler project; the tablet window's full list is in [its own section](#the-tablet-window-20).

**Groups and guides** made on the computer ([Grouping](../user-guide/en/06-menus.md#grouping),
[Rulers and guides](../user-guide/en/06-menus.md#rulers-and-guides)) are kept as they are when the editor
saves a project, though it shows no guide and has no command to group, and it has no ruler to make a guide
with. Since 2.11.0 a group is selected together, duplicating a whole group makes a new one, and the order
commands move the whole group of a member, as on the computer; **Duplicate** on one member alone gives a copy
that is in no group, and a duplicated menu gets groups of its own and the same guides.

**The effects of the elements** ([Menus in depth](04-menus-in-depth.md#the-effects-of-the-elements)) are
set on the phone with the same fields and the same limits as on the computer: the outline and the shadow
of a text and of the label of a button, the opacity of an image, the rotation, the gradient and the shadow of a
shape. They are worked out by the same code as on the computer (`bdstyler.core.effects`, which needs no Qt),
so the editor of the phone and the menus of a disc made on it show them as the computer does, the font aside.
In the editor:

* the picture of an element is as large as what it draws and no larger — the box that it fills, which is
  not its own once a shape is turned, and what goes beyond it: a shadow, an outline, a border too wide —,
  and is laid where it belongs; the opacity of an image is applied when its picture is shown;
* the box that you drag and resize is the one by which the element is placed: for a shape turned by a
  quarter turn, the box that it fills, as on the computer;
* a drag of that box moves the element and never resizes it, as on the computer: a band turned by a
  quarter turn that is longer than the menu is high keeps its length. A width or a height typed alone
  changes that side alone: the other keeps its length, even longer than the menu. The side changed,
  typed or stepped, is made no longer than the menu, or than it was when it was longer, as on the
  computer: one step of **−** on a band that stands 1920 pixels high in a menu of 1080 makes it 1910
  high. The handle of the canvas offers no side longer than the editor gives, so that the box does not
  jump when the finger is lifted: a box that starts before the menu has more room to the far edge than
  the menu is long;
* **X** and **Y** admit the start of a box that starts before the menu, as on the computer (a shape
  turned by a quarter turn where it lies may start there), and a number typed or stepped keeps the box
  inside the menu, around it when the box is longer than the menu, or no further beyond it than it was
  (when the digits or the steps of that field began, below): one step of **+** takes a band that stands
  from 420 pixels above the menu 10 pixels down, as on the computer. At the right and the bottom edges
  the phone differs from the computer, whose **X** goes up to the width of the menu and **Y** to its
  height: a number that would take the box further beyond such an edge than it was is kept back. It is
  so for every kind of element: a text, an image or a button that already lies beyond the frame (the
  check of the frame refuses it, and a project file written by hand can hold one) is not brought back
  inside by one of these fields or by a resize, but stays where it is, as on the computer, where a field
  changes one number alone; a drag of the whole box keeps it inside the menu. As on the computer, a
  number may also take a shape wholly beyond the menu: the band that starts 420 pixels above the menu,
  made 300 high, lies wholly above it. The editor lets it be, and the check of the frame then refuses
  the disc, with the error that it gives for any element outside the frame;
* the fields of the place and of the size keep, while the item stays selected, the range that they had
  when it was selected or when they took the focus, widened as it widens, as the field of the computer
  keeps its range while it is used. The two buttons stay offered both ways: after one step of **+** on
  that band, **−** takes it back. The computer reads the range again when the element is read again
  (selected again, a change undone or redone, a drag included) and when the entry in the field is
  finished. The phone reads it again when the item is selected again, when a change is undone or
  redone, and when the field takes the focus; not after a drag, and not at the end of an entry. So,
  after one step of **+** on that band, touching the number takes **−** away at once, and a number typed
  after the touch must lie within the range that the touch showed, from −410 to the height of the menu
  (widened if the item goes beyond it while the field keeps the focus): **−415** is refused by the
  field, which leaves the box where the digits before it took it (−41), and the computer takes it. A
  change that the field did not make does not narrow the range: a box that starts before the menu and
  is dragged to its top edge still has **−** offered there, and a side that a step made shorter still
  has **+** offered once another change came between the steps. The editor judges a number by the box as
  it is, and gives nothing. A button may also give nothing, or less than a step: at the end of a number
  (0 for **X** and **Y**, 1 for a side) the step stops there, and at the right or the bottom edge, where
  the rule above keeps the box back, an item that reaches the edge, goes beyond it or is longer than the
  menu gets nothing, and one that ends a few pixels short of it gets what is left. After a step cut
  short at one of these ends, the other button makes a whole step, and the number is not the one it was:
  **X** at 3, **−** gives 0, and **+** then gives 10; **X** at 42 for a box that ends 4 pixels short of
  the right edge, **+** gives 46, and **−** then gives 36;
* a number typed is applied at each digit, and a field of the place or of the size has each digit
  judged from where the item was when the run of that field began (its first step or digit in a row),
  as the field of the computer keeps its range until its entry is finished. As long as nothing else
  has changed, a number typed digit by digit ends where the same number typed at once ends: **−300**
  typed in **Y** brings the top of that band to 300 pixels above the menu. The digits typed and the
  steps of one field are one step of **Undo**; a number of another field begins another, judged from
  where the item is then;
* while a box is resized, a picture that reaches every side of its box (a shadow or an outline around
  it, a square turned by 45 degrees) has only the box stretched, and one that falls short of a side (as
  a long, thin shape does when it is turned well away from lying flat, but not by a quarter turn: a band
  400 by 10 at 30 degrees) keeps its size about the middle of its box, until the element is drawn again
  at its new size. A step of **Rotation** away from a quarter turn shows the old picture in the new box
  for that moment;
* the **−** and **+** buttons of **Rotation** and of **Gradient angle** move by 15 degrees and go round,
  as the arrows of the computer do past 359 (345 + 15 is 0, 0 − 15 is 345); a number typed must be from 0
  to 359;
* the two offsets of a shadow, which may be negative, **Offset (ms)** of a subtitle track, and **X** and
  **Y** while the box starts before the menu, are typed on the keyboard of texts, asked without
  corrections nor capitals: the keyboard of numbers, as Compose asks Android for it, promises no minus
  sign. Every other number keeps the keyboard of numbers;
* **a shape turned by another angle** is drawn turned, but its frame and its handle are those of its box
  before it turns. On the computer they turn with the shape.

**The pictures of the buttons** ([the picture of a button](04-menus-in-depth.md#the-picture-of-a-button)) are
set with `set_element`, on the fields `style.image_path` (one picture for the three states, `""` takes it
off), `style.image_fit` (`contain`, `cover` or `stretch`) and `style.<state>.image_path` for one state; one
undo step each, a fit that does not exist refused with nothing changed. They are in `_element_state` under
`style` (`image_path`, `image_fit`, `image_missing`, and `image_path` and `image_missing` in each state), so
that **Give this look to the buttons** (`copy_style`, which copies the whole style) carries them. Every
picture a button names is a file of the project like any other: it is listed among the missing files
(kind `image`, under the name of the menu), found by **Find them on this phone**, and replaced by a
relink. The picker of the application chooses among the images of the phone, as for the image of an
element, and copies the file where it can be opened if it has to be.

The picture of a button in the editor is drawn by the same code as the disc (`draw_button`), so its
file is read by ffmpeg, in the application as on the computer. The name of the drawing (`picture_key`)
then holds the file, the date it was written, its size and the fit, so that a file replaced under the
same name is drawn again, and a button without a picture keeps the name it always had. Where that fails
(a picture the phone cannot read, ffmpeg that does not start, a program that fails), the button is drawn as
the box without any picture and the editor says nothing is wrong: the editor never fails for a picture. The
**compilation** is stricter: with a picture that is there and no ffmpeg, it stops and says so, as for the
other pictures of a menu. A project made on a computer with pictures on its buttons opens on the phone (schema 9), and a
version of the application before 2.2.0 refuses it ([the project file](../reference/project-file.md#the-schemas)).
The same goes for the shapes of the buttons (schema 10, which the application of 2.2.1 and before refuses): the
application draws a shape chosen on the computer (the name of the drawing holds it), and keeps it, but has no
control to choose one.
None of it has been tried on a phone, and the buttons with a picture are **not tried on a player yet**.

A button that shows a **video thumbnail** (experimental) keeps its play sign in the editor of the phone, which
takes no picture from a video. The **compilation** takes them, before it draws the menus: one picture for each
button (the same picture of the same video only once), by the ffmpeg of the application, one run at a time,
and burns it in the background of the menu, the area of the button being transparent in its three pictures,
as on a computer. A stop asked of the compilation ends that work first, and nothing is written. A picture that cannot be had (ffmpeg
that fails or does not answer, a file that is gone) leaves the play sign and is said in the warnings of the
compilation, with a line that counts the pictures got and the signs kept; it never stops the compilation. The
extraction asks of ffmpeg the filters `select`, `showinfo`, `split`, `scale` and `crop` and writes raw pictures
(`rawvideo`), which the ffmpeg of the application has like every other filter and format of its own; the CI of
the application lists the filters of its other features, not those of this one. **No phone has taken or burned
such a picture**, and a disc with one is **not tried on a player yet**.

**The chapter menu of a title** (since 2.2.0, **not tried on a player yet**) is made by the same code as on the
computer ([Menus in depth](04-menus-in-depth.md#chapter-menus-made-from-the-chapters-of-a-title)):
`bdstyler_android/chapter_menus.py` gives it what only the phone knows, how wide a text is in Liberation Sans (so that
a name too long for its button is cut to the room it has in the font that the phone draws, and the text is the same in
the editor and on the disc), and puts the result in the project. The **Titles** tab has **Generate the chapter menu**
under the chapters of a title, which reads **Update the chapter menu** once the title has pages. Each is one operation
of the editor (`generate_chapter_menu`, `update_chapter_menu`), one step of its history, and a refusal changes nothing
and says why under the button (the same sentences as on the computer, in the language of the phone). The pages have the
choices that the dialog of the computer starts from and the phone has no screen to change: a grid of 3 columns by 2
rows, **Back** to the main menu, the look of the main menu, **no picture of the video** on the buttons. They go after
the last menu of the project, and **nothing leads to the first one** until a **Go to a menu** button is added by hand
in the **Menus** tab. A chapter menu made on a computer, with another grid or with pictures of the video, is updated on
the phone in the grid it was made in (the mark of its pages holds it) and keeps its pictures of the video, with the
text of each where it was (since 2.8.0), as the update of the computer does. Pages made on a computer to be
[the disc's menu](04-menus-in-depth.md#chapter-pages-as-the-discs-menu) keep their links from title to title when they
are updated on the phone, and get no **Back**; the phone cannot make such pages, and removing a title on the phone does
not join the pages around it. None of it has been tried on a phone, and the pages are **not tried on a player yet**.

> [!WARNING]
> The editor has not been used on a phone yet: keep a copy of a project before you save over it on the
> phone.

## The tablet window (2.0)

On a large screen the project editor is not the three tabs of the phone but **the window of 2.0**, the one
of the computer's application, redrawn in Compose. It is the same application and the same engine: every
change still goes through an `Editor.op_*` of the Python side, one operation each, so a project is the
same file whichever screen edited it. What the two screens share are the fields themselves
(`Properties.kt`, `TitlesTab.kt`, `DiscTab.kt`, cut into small functions that both call).

* **When**: the window of the activity is at least **840 dp wide and 480 dp high**
  (`TABLET_MIN_WIDTH` and `TABLET_MIN_HEIGHT` of `Theme.kt`). It is the size of the window, not of the
  device: a phone in landscape is usually under 480 dp high, and a tablet held upright (about 800 dp
  wide) or in split screen usually under 840 dp wide; they get the phone's editor, and the screen
  changes when the window is resized, with the project as it was.
* **Looks**: `Theme.kt` holds `BD_DARK` and `BD_LIGHT`, the colors of `gui/design/tokens.py` (a test
  compares them name by name), and `bdColorScheme` gives them to the roles of Material 3, so that the
  fields, the dialogs and the buttons that the two screens share take the colors of the window. The look
  is **Follow the system** (until the user chooses: the light or the dark mode of the system, and it
  changes with it), **Dark** (as in the concept drawings) or **Light**; it is chosen in **View**, in the
  status bar, or by the search of commands, and kept in the preferences of the application
  (`bdstyler_ui`, key `appearance`, with the values of `core.settings.APPEARANCES`; a missing or unknown
  value is the system's). Under that size (a phone) the Material scheme of the system stays, as
  before; on a tablet the whole application, not the editor only (the list of projects, the list of
  videos, the licenses), takes the colors of the window. The panels
  have the widths of the desktop (`BdMetrics`: 280 and 372 dp, or 256 and 316 dp under 1500 dp).
* **Icons**: `Glyphs.kt` holds the drawings of `gui/design/icons.py` (made by
  `tools/android_glyphs.py write`; a test makes them again and compares) and `GlyphIcon.kt` draws them on
  a `Canvas`: no icon library.
* **Parts**: `TabletEditor.kt` (the layout, the keyboard, the commands), `TabletBars.kt` (the title bar, the
  toolbar with the gauge of the disc, the status bar), `TabletSidebar.kt` (the menus, drawn small from the
  project, the titles and the layers), `InspectorTabs.kt` (Properties, Title, Navigation, Style),
  `TabletCanvas.kt` (the menu and its zoom: 5 % to 800 %, two fingers or Ctrl and the wheel to zoom,
  one finger on the gray ground or the wheel to move it), `CommandSearch.kt` (the search of commands, as
  `gui/shell/commands.py`, for the main commands only: File, Edit, Add, Arrange, Menu and View, which
  holds the zoom and the looks).
* **The effects** ([Menus in depth](04-menus-in-depth.md#the-effects-of-the-elements)) are on the **Style**
  tab: `TextOutlineFields` and `ShadowFields` for a text and for the label of a button (under the font of its
  look), `PictureOpacityField` for an image, `ShapeGradientFields` and `ShadowFields` for a shape (each in its
  own section, as on the computer); the **Rotation** of a shape (`ShapeRotationField`) is on the **Properties** tab, in its **Shape** section. They
  are the functions of `Properties.kt` that the editor of the phone calls too, so the fields, the ranges
  and the changes (one `Editor.op_*` each) are the same on both screens.
* **The pop-up menu of a title** (experimental): the **Title** tab has the section of the phone, and the
  **Properties** tab has it too, in place of the name and the music, while the menu is on the canvas; the
  **Style** tab then has no background. The status bar says **Pop-up menu of “Film”** in place of **Menu 1 of
  2**, the side panel marks the row of the title, and the search of commands dims **Duplicate menu**, **Delete
  menu** and **Set as main menu**.
* **The gauge of the disc** shows what `Editor.usage()` answers (`bridge.editor_usage`): the disc and its
  picture, the room of its type, the most the project may take and how that reads, from the plan and the
  arithmetic of the writer, as `disc_usage` does on the computer. It is asked again 250 ms after the
  last change. A touch opens the compilation, a window with the **Disc** tab and the same sentences as the
  **Compile disc** dialog of the computer.
* **Keyboard**: Ctrl+S, Ctrl+Shift+S, Alt+Q (the search), Ctrl+0 (fit the menu), Ctrl+1 (100 %) and F5
  (the simulation); and, while no field has the keyboard, Ctrl+Z, Ctrl+Y or Ctrl+Shift+Z, Ctrl+A, Ctrl+C,
  Ctrl+X, Ctrl+V, Ctrl+D (duplicate), Delete, Escape and the arrows (1 pixel, 10 with Shift).

Not in the tablet window, compared with the computer: the grid and the safe areas, the rulers and guides,
grouping elements, burning, and a main color other than blue; and, of the **View** menu, snapping that can be
switched off, the navigation links and the button numbers drawn on the menu (the tablet snaps to 10 pixels,
always), nor can a layer be dragged to move it in the stack. The menus cannot be put in another order either.
A video chosen for a menu or for a title opens the list of videos of the phone, full screen, as on the
phone.

As on the phone, a shape turned by another angle than a quarter turn is drawn turned, but its frame
and its handle are those of its box before it turns: the canvas of the tablet is the one of the phone
(`TabletCanvas.kt` draws the menu with the same `MenuCanvas`).

> [!WARNING]
> **A tablet has shown it once, with the third beta** (a capture: the window opened on a new project, and
> showed the cut names that 2.0.0rc1 corrects), **and no whole project has been reported edited on one.**
> This version is compiled and checked by lint, and what can be tested without a device is (the colors, the
> icons, the operations and the gauge): its gestures, and its layout on other tablets, have not been seen.
> Keep a copy of a project before you save over it.

## The sample disc

**Compile a sample disc** makes a film of four seconds (a test pattern and a 440 Hz tone) with French
subtitles, accents and italics included, analyzes it, compiles a disc with a menu and its ISO image — the
real encoding, not a draft —, then checks it with the judges. The same runs on a computer:

```text
python -m bdstyler_android.sample_disc FOLDER
```

It prints its result as JSON, and fails if the disc is not right. The continuous integration runs it with
the ffmpeg of the application, through qemu.

## Building the application

The application is a Gradle project in `android/`. It needs JDK 17, the Android SDK (`ANDROID_HOME`) and
Python 3.15:

```powershell
cd android
.\gradlew :app:assembleDebug
```

The APK is in `android/app/build/outputs/apk/debug/`. Its ffmpeg and ffprobe are built by
`android/ffmpeg/build.sh`, on Linux or macOS with the Android NDK 29, from the commits that the script pins;
without them, the application builds all the same and says that ffmpeg is missing. The sources of ffmpeg
and x264 that a release carries are attached to it, since both are under the GPL.

Next: back to the [contents](README.md).
