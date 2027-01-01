# 12. BDStyler on Android

BDStyler also runs on Android phones and tablets (Android 8 or newer, 64-bit Arm processor, which is
almost every recent phone). It makes the disc on the phone; you then burn its ISO image on a computer,
since phones have no Blu-ray burner.

> [!WARNING]
> The quick disc has been tried on one phone. The **project editor** has never been used on a phone yet, and on a
> tablet it has only been seen running, in the third beta of 2.0: keep a copy of a project before you save
> over it on the phone, and please report what goes wrong.

## Installing

1. On the phone, open the [latest release](https://github.com/pprriieeuurr/BDStyler/releases/latest) and
   download `BDStyler-<version>-android-arm64.apk`.
2. Open the downloaded file. Android asks, once, to allow your browser (or your file manager) to install
   unknown apps: allow it, then install.

BDStyler does not come from Google Play, but it is signed with the key of the project: each new version
installs over the previous one and keeps your data.

## A disc of your videos, quickly

The **Disc of videos** part of the application makes a disc in a few touches:

1. **Choose videos**: up to eight videos of the phone, then **OK**.
2. **Template**: the look of the menu, as on a computer.
3. **Prepare the disc**: the phone analyzes the videos, then shows the frame rate of the disc and its
   size at most. If the phone lacks room, it says so.
4. Change the **Name of the disc** and the **Texts of the menus** (each button and each text).
5. **Compile the disc**. **Draft mode** makes a fast, non-compliant disc, only to try; leave it off for a
   disc to burn.

The compilation goes on with the screen off and while you use other applications; a notification shows
its progress. It takes about as long as the videos, often longer: keep the phone plugged in. At the end,
the phone checks the disc with the same checks as **Diagnose a disc** on a computer, and the ISO image is
in the `Download/BDStyler` folder of the phone.

To burn it: copy the image to a computer (with a USB cable, a memory card or a cloud folder), then, in
BDStyler on the computer, **File › Burn an ISO image** (see [Burning](10-burning.md)).

## Editing a project

The **Projects** part opens the same `.bdstyler` projects as the computer, or makes new ones:

* **Open a project…** opens a project copied to the phone; **New project…** makes one from a template,
  [yours](#your-own-templates) or one of BDStyler's; **Resume** brings back changes that were not saved.
* Three tabs: **Menus**, **Titles** and **Disc**.
  * **Menus**: touch an element to select it (touch and hold to
    [select several](#selecting-several-elements-copy-and-paste)), drag what is selected to move it, drag the
    corner of a single element to resize it. Add texts,
    images, shapes and buttons; set their colors, the actions of the buttons and their navigation; the
    background and the music of the menu; add, duplicate or delete menus, and choose the main menu. Since
    2.11.0, the actions include **Play titles in a row** ([how](07-buttons.md#playing-titles-in-a-row)),
    **Resume playback** ([experimental](07-buttons.md#the-resume-button-experimental)) and the choice of a sound
    or subtitles **by their language** ([how](07-buttons.md#choosing-by-language)).
    Since 2.8.0, a video can play behind a menu (experimental, never tried on a player): **Looping video** in
    **Background**, then **Video** to choose a file of the phone, and **Scaling**. The phone measures the video
    and refuses a file that it cannot read ([A video behind a menu](06-menus.md#a-video-behind-a-menu)). A menu with
    music or a video has **Menu length (s, 0 = automatic)**, and its music has **Fade-in (s)** and **Fade-out (s)**,
    in whole seconds ([The length of a menu](06-menus.md#the-length-of-a-menu)). Since 2.13.0, **At the end of its duration** says what follows a menu (experimental: [What happens after a menu](06-menus.md#what-happens-after-a-menu)). A button that shows a video has
    a **Label** choice: **In the button**, **Under the picture**, **Right of the picture**, **Left of the picture**
    or **Above the picture** ([text apart from the picture](07-buttons.md#text-apart-from-the-picture)). Dragging
    the plate moves the whole button; the text alone cannot be moved on the phone, and **Placed by hand** says
    that it was laid over the picture on a computer.
    A button can show a picture ([Buttons](07-buttons.md#pictures-on-a-button)): in its **Look**, **Picture of
    the three states** with its **Scaling**, and **Picture of this state** for the state chosen above it;
    **Choose…** takes a picture of the phone and **Remove** takes it off. A picture that is missing is said
    under its name, and **Give this look to the buttons** carries the pictures with the colors. A
    picture that is missing or that cannot be read leaves the plain box for that button, in the editor and on
    the disc, as on a computer; a disc whose picture is there but that the application cannot draw because
    ffmpeg is missing is not made, as for any other picture of a menu.
    The effects of a text, an image and a shape are set here too, with the same fields and the same
    limits as on a computer: **Outline**, **Shadow**, **Opacity**, **Rotation** and **Gradient** (see
    [Menus](06-menus.md#texts)), and so are the **Outline** and the **Shadow** of the
    [label of a button](07-buttons.md#the-outline-and-the-shadow-of-the-label), under its font. The menu is
    drawn with them. The **−** and **+** buttons of an angle go
    round: from 345 on to 0, and from 0 back to 345. The two offsets of a shadow can be negative, so their
    fields open the keyboard of letters, where the minus sign is among the symbols (the keyboard of
    numbers of some phones has none); the **−** button goes below zero too. **X** and **Y** open the
    keyboard of letters too while the item starts before the menu, which a shape turned a quarter turn can
    do. The fields of **Position and size** admit what they show, even beyond the menu: an item that
    starts above the menu, or stands taller than it, keeps its number, and **+** and **−** change it from
    there: after a step of one of them, the other takes it back, unless that step was cut short at an end
    (at 0, at 1 for a size, or at the right or bottom edge of the menu): the other button then makes a
    whole step, and the number is not the one it was. A button may give nothing, or less than a step, when
    the item reaches the right or bottom edge of the menu, ends a few pixels short of it, goes beyond it
    or is longer than the menu, and after the item was changed by something other than that field, such as
    a drag. If you touch the number or undo a change, these limits are taken again from where the item
    stands then.
  * **Titles**: add videos or [an empty slot](05-videos-and-titles.md#adding-an-empty-slot) that waits for one
    (**Add an empty slot**); choose the video of a title or read it again (**Analyze again**: your tracks and
    their settings are kept, whereas choosing a video makes them anew; versions of the application up to 2.10.5
    lack it), set its chapters (also automatic chapters, those of the video, or those of a
    [chapter file](05-videos-and-titles.md#chapter-files)), the pages of its chapter menu (**Generate the chapter menu**, then **Update the chapter menu**
    when the chapters change: pages of 3 columns by 2 rows, **Back** to the main menu, the look of the main menu, no
    picture of the video; see [Menus](06-menus.md#managing-the-menus), the pages are not tried on a player yet, and
    nothing leads to the first one until you add a **Go to a menu** button toward it), its audio tracks and subtitles,
    and what happens at its end. Its pop-up menu is [below](#the-pop-up-menu-of-a-title). Under each subtitle
    track that is drawn from a text (a subtitle file, a text track of the video), **Letter color** and **Letter
    size** give it a look of its own instead of the disc's (since 1.5.0); a copied picture track keeps the
    pictures it has, and a note says so. **Offset (ms)** moves the whole track in time, for any track that
    goes on the disc, a copied one too: a positive number delays it, a negative one advances it. The
    field opens the keyboard of letters, where the minus sign is among the symbols, and the **−** and **+**
    buttons move it by 100 ms (a negative number that was typed on the computer is shown and kept). **Forced subtitles
    (experimental)** marks the track as a forced one, for a track that BDStyler draws or converts (a copied
    PGS track keeps its own flags, and the switch is off for it); no player has been tried with it, and what a
    player does with a forced track while the subtitles are off is not known. **Keep the styles of the file
    (experimental)** is for a track from an ASS or SSA file or stream: it is drawn in the colors and at the
    places its script says, instead of the look of the disc (the switch is off for any other track); no
    player has been tried with it (see
    [Videos and titles](05-videos-and-titles.md#subtitles)). Under each audio track,
    **Sound on the disc** chooses, as on the computer, between **Converted to AC-3 if needed** and **Original
    sound (experimental)**, and says what the track becomes on the disc (see
    [Videos and titles](05-videos-and-titles.md#the-sound-of-a-track-converted-or-the-original)).
    A [photo slideshow](05-videos-and-titles.md#photo-slideshows-experimental) (experimental) made on a computer
    shows its number of photos: you can rename its chapters, or put a video in its place with **Replace with a
    video…**, but not make one, nor change its photos, their times or its music.
  * **Disc**: the name of the project, the **Volume label** (the name of the disc), the disc type (since
    2.6.0, DVD-5 and DVD-9 too: [AVCHD discs on DVD](09-making-the-disc.md#avchd-discs-on-dvd-experimental),
    experimental), the video
    quality, the **Video format** (1080, or 720p, experimental: played in part on one player, at 50 pictures a second only; choosing it
    converts the menus and moves the frame rate, as on the computer), the frame rate (the list is the one of
    the format), the size, color, outline and margin of the subtitles, and the box behind them (since 1.5.0,
    the last three; the box is experimental and has its note under its row; there is no preview on the
    phone), the **AC-3 bit rate** (the rate of the sound that is
    converted to AC-3: [Making the disc](09-making-the-disc.md#encoding)), **Normalize the volume** (since
    1.3.0: every sound that is encoded is brought to -23 LUFS, off by default, with a note under the
    settings that says what it does), **When the disc starts**, the colors of the project, and **Check**,
    which lists the problems. The font of the subtitles chosen on a computer is kept and saved, and a note
    shows it, but it cannot be changed here: the phone draws the subtitles with Liberation Sans, and
    **Check** says so when the project names another font.
* **Undo** and **Redo**, **Save** and **Save as…**.

When you compile a project on the phone, it is compiled with the settings it holds, **Normalize the volume**
included: the phone then measures each sound with its own ffmpeg, and an AC-3 track that would be copied is
encoded again, which **Sound on the disc** says. The level was verified by software measurement on a computer
(see [Making the disc](09-making-the-disc.md#encoding)); **the measurement has not been tried on a phone yet**,
and compiling takes longer with it.

A project saved on the phone keeps the paths that the computer uses. If a video or a picture of the
project is not on the phone, the application lists the **Missing files**: copy them to the phone, then
**Find them on this phone**; they are found by their names.

What the phone does not do: group or ungroup elements (a group made on a computer is selected and moved as
one), make or change a slideshow, import a DVDStyler project, and burn discs. A shape turned by another angle
than a quarter turn is drawn turned, but the frame around it, the one that you drag and resize, is that of its
box before it turns.

### Selecting several elements, copy and paste

Since 2.11.0.

* **Touch** an element to select it; the whole of a group made on a computer is selected, and a second touch
  keeps that element alone. **Touch and hold** to add an element to the selection, or to take it out. Touch an
  empty place to select nothing. In the list of elements under the menu (on a tablet, in the layers of the side
  panel), a touch selects one element alone, and a touch and hold adds it to the selection or takes it out.
* Drag the selection to move it as one; locked elements stay where they are.
* Above the menu, buttons act on the selection: **Duplicate**, **Delete**, **Order**, **Align**, **Distribute**
  (with three elements or more), **Copy** and **Cut**; once something was copied, **Paste**. Several elements
  are aligned on the box that holds them all, one element alone on the menu. On a tablet, copy, cut, paste,
  align, distribute and the order are in the toolbar, and a keyboard works too: **Ctrl+C**, **Ctrl+X**,
  **Ctrl+V**, **Ctrl+A** (select all), **Ctrl+D** (duplicate), **Delete**, **Escape**, and the arrows to move
  the selection (10 pixels at a time with **Shift**).
* What you copy can be pasted into another menu, or another project, while the application stays open. It is
  BDStyler's own clipboard, not the phone's: it is lost when Android closes the application, and nothing goes
  from the phone to the computer. What is pasted keeps its place, or moves slightly aside when it would cover an
  element exactly. Buttons pasted together keep the arrows between them.

### Trying the disc on the screen

Since 2.11.0, **▶ Simulate** (above the menu; on a tablet, **Simulate** in the toolbar, or **F5** on a
keyboard) plays the disc on the screen, as [on a computer](08-trying-the-disc.md). Nothing can be changed
meanwhile; **Back to editing**, or the Back gesture, returns to the editor, on the last menu seen.

* It starts on the menu shown (from a pop-up menu, with its film playing and the menu open). It does not play
  what the disc plays first.
* Touch a button of the menu to press it, or use the remote control drawn on the screen: **Top Menu**,
  **Pop-up menu**, the arrows and **OK**, **Previous chapter**, **Next chapter** and **End of the title** (in a menu with an end, **End of the menu duration**). A
  keyboard works too (the arrows, **Enter**, **Home** for Top Menu, **Page up**, **Page down**, **End** and
  **P**), and so do the arrows and **OK** of a remote control.
* The videos are not shown: a dark screen gives the title, the chapter and the tracks, over a bar of the
  chapters.
* If the disc cannot be made yet, a message says why, and only the menus are tried: the arrows and the buttons
  that lead to a menu work, the videos do not start.

### Your own templates

Since 2.11.0, the phone makes and keeps templates of yours, like the computer.

* In the editor, **⋮ › Save as template…** (on a tablet, **File › Save as template…**): give it a **Name** (and,
  if you like, a **Description**), then **Save template**. The menus are kept, with their pictures and music;
  the videos, subtitles, chapters and pop-up menus are not: each title becomes a slot to fill.
* **New project…** lists them under **My templates**. The **⋮** of one offers **Export…** (a `.bdtemplate`
  file, the same as on a computer), **Rename…** and **Delete**. **Import a template…** adds one that you were
  given, or that you exported from your computer. The **Disc of videos** part offers only the templates of
  BDStyler.
* The templates are kept inside the application: uninstalling it, or clearing its data, deletes them. Export
  those that you want to keep. A project made from a template of yours gets a copy of its files, in
  `Download/BDStyler/Media/Templates`.

> [!WARNING]
> Selecting several elements, copy and paste, the simulation and your own templates have not been tried on a
> phone or a tablet yet. Keep a copy of a project before you change it.

### The pop-up menu of a title

A title can have a **pop-up menu** (since 2.4.0, experimental): the menu that the **Pop-up** key of the
remote opens over the film while it plays ([Videos and titles](05-videos-and-titles.md#pop-up-menu)). The
phone makes the same one as the computer.

* In the **Titles** tab, under the subtitles of the title, **Create the pop-up menu** makes a ready-made menu
  from the tracks and the chapters of the title and from the other videos, and opens it in the **Menus** tab. **Edit the pop-up menu**
  opens the one that the title already has.
* **Make the pop-up menu again** puts a new ready-made one in its place. You seldom need it: as long as you
  have changed nothing in the menu but its colors, and the outline and shadow of its labels, it follows the
  title by itself, as on the computer. Making it again loses all that you changed in it, colors, outline and
  shadow included. **Remove the pop-up menu** takes it away. Neither asks you to confirm: **Undo** brings the
  menu back.
* In the **Menus** tab, the list of the menus has it after the others, as **Pop-up menu of “Film”**. It is
  edited like them, over a picture of the film, or a dark gray when the phone has none to show; this is never
  burned. It has no name to give, no background and no music. It cannot be duplicated or made the main menu,
  and no button can lead to it.
* **Every button closes it.** One without an action does only that, and says **Close the menu**. **Add
  action** starts with a chapter of the same title. You type the number of a track or of a chapter, as for any
  button on the phone: the lists that the computer has for this menu are not there.
* To see the menu open over the film before you burn, press [**▶ Simulate**](#trying-the-disc-on-the-screen)
  from that menu: the film is shown as a dark screen with its name.

> [!WARNING]
> Nothing of this has been tried on a phone or on a tablet yet, and only one player has shown a pop-up menu,
> one made on a computer. And a project saved by this version of BDStyler, with a pop-up menu or without one,
> can no longer be opened by version 2.10 or older, on a phone or on a computer: update BDStyler on each of
> them.

## On a tablet

On a large screen the editor shows **the window of 2.0**, the one of the computer: the same projects,
the same changes, the same discs. What decides is the size of the window, not the device: at least
**840 dp wide and 480 dp high**. A tablet held in landscape has that. A phone in landscape is usually
under 480 dp high, and a tablet held upright or in split screen is usually under 840 dp wide: they keep
the three tabs above, and the screen changes when the window is resized, with the project as it was. On
a tablet the whole application (the list of projects, the list of videos, the licenses) takes the
colors of the window.

* **Top**: the name of the project and whether it is saved, the **File** menu (save, save as, save as
  template, compile, close), undo, redo, save, and the **search of commands** (on a keyboard: Alt+Q), which
  finds the main commands of the window by their names (File, Edit, Add, Arrange, Menu and View, which holds
  the zoom and the looks). At the right of the bar, two buttons show or hide the side panel
  and the inspector.
* **Toolbar**: add a text, an image, a shape or a button; add videos or a menu; copy, cut and paste; align,
  distribute and order what is selected; **Simulate**. At the right, the **gauge of the disc** says how big the
  disc may get against the room of its type, in blue, amber or red; it opens **Compile**, which has
  the settings, the colors, the problems and the compilation.
* **Left**: the **menus**, as small pictures (touch one to open it, touch and hold to duplicate it,
  delete it, make it the main menu or set its automatic navigation), the **titles and videos**, and the
  **layers** of the menu: the one in front first, with an eye (show or hide) and a padlock (lock) on each,
  and a filter by kind.
* **Middle**: the menu. Pinch to zoom, drag a finger on the gray ground to move it; the bar at the
  bottom has the zoom (5 % to 800 %), 100 % and **Fit to the window**.
* **Right**: the **inspector**: **Properties**, **Title**, **Navigation** and **Style** of what is
  selected (the element, else the menu, or the title chosen in the side panel). The effects of an
  element ([Menus](06-menus.md#texts)) are on its **Style** tab: **Outline** and **Shadow** of a text or of the
  label of a button, **Opacity** of an image, **Gradient** and **Shadow** of a shape; the **Rotation** of a shape is in the
  **Shape** section of the **Properties** tab. With several elements selected, it says how many, with buttons to
  duplicate or delete them; **Navigation** and **Style** are for one element only.
* **The pop-up menu of a title** ([above](#the-pop-up-menu-of-a-title)): the commands that create it, open
  it, make it again and remove it are in the **Title** tab of the inspector; those for the menu on the screen
  are in its **Properties** tab too. The status bar then says **Pop-up menu of “Film”**, and the line of that
  title is marked in the side panel, whose small pictures are those of the other menus.
* **Dark or light**: **View**, in the status bar, offers **Follow the system** (the default), **Dark**
  or **Light**.

The window makes the same changes as the editor of the phone. Not there yet, compared with the
computer, among other things: the grid and the safe areas, the rulers and guides, grouping elements, burning,
and a main color other than blue. The videos that you choose for a menu or a title still open the list
of the phone, full screen.

As on the phone, a shape turned by another angle than a quarter turn is drawn turned, but the frame
around it, the one that you drag and resize, is that of its box before it turns.

> [!WARNING]
> A tablet has shown this window once, in the third beta of 2.0 (it opened on a new project), but no whole
> project has been reported edited on one, and this version has only been compiled and checked. Keep a copy
> of a project before you save over it, and report what looks or works wrong.

## The sample disc

**Compile a sample disc** makes a 4-second film with subtitles and a menu, compiles it and checks it: a
quick way to check that BDStyler works on your phone.

## Licenses

The **Licenses** screen shows the license of every component that the application embeds, ffmpeg among
them.

Next: [Glossary and questions](13-glossary-and-faq.md).
