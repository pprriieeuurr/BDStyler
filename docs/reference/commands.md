# Commands

Every command of BDStyler on a computer: where it is in the window, and its shortcut. The window is the
same on Windows, Linux and macOS (since 2.0). The names are those of the interface in English. In the
tables:

* **title bar** is the top of the window: the **File** button, the name of the project, save, undo and redo,
  the **Edit** and **Simulation** switch, and the search;
* **toolbar** is under it: **Text**, **Image**, **Shape**, **Button**, **Add videos**, **New menu**, the
  arrangement commands, the size gauge, **Compile** and **Burn**. A narrow window shows icons alone, then
  folds the arrangement commands into one button;
* **side panel** is on the left: the menus as pictures, the titles and videos, and the layers of the open
  menu;
* **Properties**, **Title**, **Navigation** and **Style** are the tabs of the pane on the right;
* **status bar** is at the bottom: the **View** button and the zoom;
* **File view** takes the whole window: the **File** button of the title bar opens it, **Esc** or the arrow
  of the title bar goes back to the project. Its pages are **Home**, **New**, **Open**, **Info** and
  **Help**; the commands of the project and of the disc are in the same column.

Shortcuts are given for Windows and Linux; on a Mac, **Ctrl** is the **⌘ Command** key and **Alt** the
**⌥ Option** key, and most commands are also in the menu bar at the top of the screen (**File**, **Edit**, **Menu**, **Titles**, **View**,
**Help**). Most commands can also be found with **Search for a command** (**Alt+Q**, the box of the title
bar), which offers those that can be used at that moment. The Android application has its own screens: see
the [user guide](../user-guide/en/12-android.md).

## Project and disc

| Command | Where | Shortcut |
|---|---|---|
| **New project…**: start from a template or an empty project | File view › **Home** (a click on a template) or **New** (choose a template, then **Create the project**) | Ctrl+N, opens **New** |
| **Apply to open project**: the open project keeps its videos and takes the menus of a template ([templates](../advanced-guide/05-templates.md#applying-a-template-to-an-open-project)) | File view › **New** (choose a template, then **Apply to open project**) | |
| **Import a template…**: add a `.bdtemplate` file to your templates | File view › **New** | |
| **Export…**, **Rename…**, **Delete…** a template of yours | File view › **New**, under the templates, once one of yours is chosen | |
| **Open…** a project | File view › **Open** or **Home** › **Open a project…** | Ctrl+O |
| **Import a DVDStyler project…** (**experimental**, since 2.11.0): a new, unsaved project made from a `.dvds` file, with its videos, their chapters, its menus and their buttons; a window then lists what was not imported as it was ([importing a DVDStyler project](../advanced-guide/06-files-and-settings.md#importing-a-dvdstyler-project-experimental)) | File view › **Open**, under **Open a project…**; the search; on a Mac, the **File** menu of the menu bar | |
| **Recent projects** (ten at most), **Clear list** | File view › **Home** and **Open**; **Clear list** on **Open** | |
| **Save** | the disk of the title bar; File view | Ctrl+S |
| **Save as…** | File view | Ctrl+Shift+S |
| **Save as template…**: keep these menus as a template, to reuse and share | File view | |
| The project at a glance, **Open the project folder** | File view › **Info** | |
| **Compile disc…**: encode the movies, write the disc folder and, if asked, the ISO image; the dialog also sets the **video format of the disc** (1080, or 720p, experimental: the menus are converted with it in one undo step) and the **frame rate of the disc** (23.976, 25 or 29.97 on a 1080 disc; 23.976, 50 or 59.94 on a 720p one; the command line has `--frame-rate`, see [the command line](../advanced-guide/07-command-line.md#another-frame-rate-for-one-command), and `--video-format 720` for a 1280 × 720 disc, see [the video format of one command](../advanced-guide/07-command-line.md#another-video-format-for-one-command-experimental)) and the **AC-3 bit rate** (automatic, or 192 to 640 kbit/s for the sound that is encoded; the command line has no option for it, nor for the choice of the original sound of a track, an experimental choice of the **Title** tab: both are settings of the project file, `disc.ac3_bit_rate` and `audio_mode`, which the command line reads, see [the AC-3 bit rate](../advanced-guide/02-video-and-audio.md#the-ac-3-bit-rate)) and the box **Normalize the volume (EBU R128, -23 LUFS)** (since 1.3.0, off by default: every sound that is encoded is brought to the same level, a Dolby Digital track that would be copied is encoded again, a sound that is kept is not touched; the command line has no option for it either: `disc.normalize_loudness` of the project file, which it reads, see [loudness normalization](../advanced-guide/02-video-and-audio.md#loudness-normalization)) and the **look of the subtitles** drawn from a text, in the **Subtitles** group with its preview (size, color, outline, margin, the box behind the text, experimental, and the font; since 1.5.0, the last four: `validate` and `compile` have no option for them either (`new` sets the size and the color of a project that it makes), they are `disc.subtitle_*` of the project file, which it reads, and it announces a font that the machine lacks, see [the look of the subtitles](../advanced-guide/07-command-line.md#the-look-of-the-subtitles-has-no-option-for-one-command)). When a button shows a **video thumbnail** (since 2.2.0, experimental), the dialog first takes the pictures, one at a time, in a step of its own (**Extracting the thumbnails…**) that the **Cancel** button stops before anything is written, and then draws the menus with them; a picture that cannot be taken leaves the play sign and is said in the log; the command line does the same, with its progress on the error output ([video thumbnails](../advanced-guide/07-command-line.md#video-thumbnails-experimental)) | **Compile** in the toolbar; File view (also on **Info**) | Ctrl+Shift+B |
| **Disc type** and **Video quality**, without opening the dialog | a click on the size gauge of the toolbar | |
| What keeps the disc from being made: the **Blu-ray check**, and its **Details** | **Properties** tab, **Info**, with nothing selected on the menu | |
| **Burn an ISO image…** on a BD-R, a BD-RE or a recordable DVD (experimental) | **Burn** in the toolbar; File view | |
| **Burn a disc folder…**: a folder that holds `BDMV` is written as a temporary ISO image, burned, then the image is erased | **Burn** in the toolbar; File view | |
| **Diagnose a disc…**: read back a disc folder or an ISO image with the independent judges | File view | |
| **Preferences…**: the ffmpeg folder, the folder of the compiled discs and **Also create an ISO image**, the appearance, the main color, the title bar (on Windows), the language | File view | ⌘, on a Mac |
| **Quit** | File view | Ctrl+Q on Linux, ⌘Q on a Mac; Alt+F4 on Windows closes the window |

## Editing a menu

These commands act on the items selected in the menu editor. What is cut or copied can be pasted into
another menu, another project or another window of BDStyler.

| Command | Where | Shortcut |
|---|---|---|
| **Undo**, **Redo** | the two arrows of the title bar | Ctrl+Z; Ctrl+Y (Ctrl+Shift+Z on Linux and on a Mac) |
| **Cut**, **Copy**, **Paste** | right-click on the menu | Ctrl+X, Ctrl+C, Ctrl+V, in the menu editor |
| **Duplicate** | right-click; the **Properties** tab, with several items selected | Ctrl+D |
| **Delete** | right-click; the **Properties** tab, with several items selected | Delete; Backspace in the menu editor |
| **Select all** | right-click | Ctrl+A |
| **Align**: **Align left**, **Center horizontally**, **Align right**, **Align top**, **Center vertically**, **Align bottom**; a single item is aligned on the menu | **Align** in the toolbar; right-click; the **Properties** tab, with several items selected | |
| **Distribute horizontally**, **Distribute vertically**: equal spaces between three items or more, the two outer ones staying put | in the **Align** list; the **Properties** tab, with several items selected | |
| **Group**: two items or more, or a group and items, become one group (see [Grouping](../user-guide/en/06-menus.md#grouping)) | **Group** in the toolbar; right-click; the **Properties** tab, with several items selected | Ctrl+G |
| **Ungroup**: dissolves the groups of the selection | **Ungroup** in the toolbar; right-click; the **Properties** tab, with several items selected | Ctrl+Shift+G |
| **Bring to front** | **Front** in the toolbar; right-click | Ctrl+Shift+] |
| **Bring forward** | **Forward** in the toolbar; right-click | Ctrl+] |
| **Send backward** | **Backward** in the toolbar; right-click | Ctrl+[ |
| **Send to back** | **Back** in the toolbar; right-click | Ctrl+Shift+[ |
| Move the selection by 1 pixel, by 10 pixels | the keyboard | the arrows; Shift+the arrows |
| Clear the selection | the keyboard | Esc |

With the mouse: a click selects an item (the whole group, if it is in one), a rectangle drawn over items
selects them, **Ctrl**+click or **Shift**+click adds an item to the selection or takes it out of it, and a
rectangle drawn with either key held adds to the selection. A rectangle can also start on a locked item,
unless its group has items that are not locked, and does not pick up locked items, but for those of a group,
which come with their group when the rectangle touches an item of it that is not locked. A drag moves the
selection, the handles resize it; a double-click
on an item puts the cursor in its main field of the **Properties** tab (the text of a text or a button) and,
on an item of a group, picks it out of the group until the selection changes. **Ctrl**+the wheel zooms around
the mouse; the middle button moves the view. With two or more items selected that are not locked, a frame with
handles surrounds them all and a drag of one handle resizes them together (since 2.8.0), in one step of
**Undo**: a corner keeps the proportions (**Shift** does the contrary), a side stretches one way, and the
**Selection area** of the **Properties** tab has the **Keep proportions** and **Resize the text too** boxes
([resizing several elements](../advanced-guide/04-menus-in-depth.md#resizing-several-elements-together)).

## Layers

The layers list ([Layers](../user-guide/en/06-menus.md#layers)) is under the menus and titles in the side
panel. Each of its changes to the items is one step of **Undo**.

| Command | How | Shortcut |
|---|---|---|
| Select an item on the menu | a click on its row; **Ctrl**+click adds or removes a row, **Shift**+click selects a range | |
| **Hide** / **Show** an item (a hidden item cannot be selected on the menu) | the eye of its row (on a group row, every item of the group); right-click on the menu or on the layers, for the items selected | |
| **Lock** / **Unlock** an item | the lock of its row (on a group row, every item of the group); right-click on the menu or on the layers, for the items selected | |
| **Rename** an item | a double-click on its name, or select its row; type; **Enter** keeps, **Esc** gives up | F2 |
| **Reorder layers**: change the place of an item in the stack | drag its row (or the selected rows) between two others; at the bottom, to the back | |
| **Filter layers**: show only those of a name or a kind | the button of the **LAYERS** heading | Esc closes the filter |
| The background of the menu | the **Background** row under the list opens its settings | |

## Menus

| Command | Where | Shortcut |
|---|---|---|
| **New menu** | **New menu** in the toolbar; the **+** of the **MENUS** heading; the **New menu** card under the menus; right-click there (**Add menu**) | |
| Open a menu | a click on its picture in the side panel; right-click › **Open** | |
| **Rename menu…** | right-click on the picture (**Rename…**); the **Name** field of the **Properties** tab | F2 on the picture |
| **Duplicate menu**: a copy right after it, with all that it holds (background, music, guides, items, groups, navigation and default button); a button that leads to its own menu leads to the copy, and the main menu stays the same | right-click on the picture (**Duplicate**); the search | Ctrl+D on the picture |
| **Move menu up**, **Move menu down**: the menu one place earlier or later in the list; the main menu stays the same, and no button leads anywhere else (on the disc, the main menu is numbered first, then the others in the order of the list) | drag its picture to another place; right-click on the picture (**Move up**, **Move down**); the search | Ctrl+↑ or Ctrl+←, Ctrl+↓ or Ctrl+→ on the picture |
| **Delete menu** | right-click on the picture (**Delete**) | Delete or Backspace on the picture |
| **Set as main menu**: the menu the disc starts on (unless a title starts it), and **Top Menu** (a ★ marks it) | right-click on the picture | |
| Add a **Text** | **Text** in the toolbar | T |
| Add an **Image…** (or drop an image file on the menu) | **Image** in the toolbar | |
| Add a **Shape**: **Rectangle**, **Ellipse**, **Triangle**, **Diamond**, **Pentagon**, **Hexagon**, **Octagon**, **Star**, **Heart**, **Arrow**, **Chevron**, **Parallelogram**, **Cross**, **Banner**, **Speech bubble** | **Shape** in the toolbar, which lists them | |
| Add a **Button** | **Button** in the toolbar | B |
| **Background: color…**, **Background: image…** | the **Background** section of the **Properties** tab, with nothing selected on the menu; the search | |
| **Color palette…**: change a color in every menu, the pop-up menus included, or the color scheme of the template | **Color palette…** in the **Style** tab, with nothing selected | |
| **Automatic button navigation**: the neighbors up, down, left and right of each button, from their places | **Compute the menu navigation** in the **Navigation** tab | |
| **Convert to the disc format**: takes a menu whose size is not the one of the disc (1920 × 1080 or 1280 × 720) to that size, with its items (one undo step) | the button in the **Properties** tab of the menu, which shows the size | |

The music of a menu and its fades, its background (a color, a picture or a looping video), the length of a menu
that moves, the actions of its buttons and everything else about the selected item are set in the pane on the
right.

The pop-up menu of a title is not in the list of the menus: it opens from its title (below). It is edited
with the same commands, but it has no name, no background and no music of its own, is not duplicated,
reordered or renamed, and cannot be the main menu.

## Titles

| Command | Where | Shortcut |
|---|---|---|
| **Add videos…**: they fill the empty slots first, in the order of their names; the others become new titles | **Add videos** in the toolbar; the button of the **TITLES & VIDEOS** heading; right-click beside the titles; drop the files on the window | |
| **Add a slideshow…** (**experimental**, since 2.11.0): a new title that shows the photos you choose, sorted by name, one chapter a photo, with the music of your choice ([photo slideshows](../advanced-guide/02-video-and-audio.md#photo-slideshows-experimental)); not in the toolbar | right-click on the **TITLES & VIDEOS** heading or beside the titles; the command search; on a Mac, the **Titles** menu of the menu bar | |
| **Name the videos from a list…**: a plain text file, one name per line, in the order of the videos; the texts and buttons that show a name follow ([names of the videos](../user-guide/en/05-videos-and-titles.md#the-names-of-the-videos)) | the list button of the **TITLES & VIDEOS** heading, shown when there are titles; right-click on the heading or beside the titles; the command search; on a Mac, the **Titles** menu of the menu bar | |
| **Add an empty slot**: a title that waits for its video, named after its place in the list, to compose a [template](../advanced-guide/05-templates.md#slots) with more videos than you have; the videos added afterwards fill it, and no button of a menu leads to it until you give it one | the button of the **TITLES & VIDEOS** heading; right-click on the heading or beside the titles; the command search; on a Mac, the **Titles** menu of the menu bar | |
| **Remove the empty slots**, and the buttons that lead to them | the button of the **TITLES & VIDEOS** heading, shown when there are empty slots; right-click beside the titles | |
| **Choose the video…** of a slot, **Replace the video…** of a title, **Replace with a video…** of a slideshow (which asks first, then removes the photos, their durations, the transition and the music; **Undo** brings them back) | the button of the **Title** tab; right-click on the title; a double-click on an empty slot | |
| **Choose photos…** (since 2.11.0): an empty slot becomes a slideshow, keeping its name, its end of playback and the buttons that lead to it | the button of the **Title** tab; right-click on the title | |
| **Analyze again** (not for a slideshow) | the **Title** tab; right-click on the title | |
| **Analysis report…**: what ffprobe found in the file; for a slideshow, its photos, transition and music | **Report…** in the **Title** tab; right-click on the title | |
| **Rename the title…** | the **Name** field of the **Title** tab; right-click (**Rename…**) | F2 on the title |
| **Delete title** | right-click (**Delete**) | Delete or Backspace on the title |
| **Generate the chapter menu…** (since 2.2.0, not tried on a player yet): the pages of a menu with one button per chapter of the title, in a grid of 3 columns by 2 rows by default (up to 5 by 4), with **Previous**, **Next** and **Back** buttons between the pages; the dialog also sets the menu that **Back** leads to (or **None: the pages are the disc's menu**, [chapter pages as the disc's menu](../advanced-guide/04-menus-in-depth.md#chapter-pages-as-the-discs-menu)) and, as an experiment, a picture of the video on each button, with its name inside the button or on a plate apart from the picture, below, right, left or above it (the **Button text** list; a plate since 2.8.0, where the grid leaves room for it). All the pages are added in one undo step; with a **Back** button, nothing leads to them yet: a button with the action **Go to a menu** toward the first page is still to be placed. Once the pages exist, the same command reads **Update the chapter menu**: it adds, removes and renames the chapter buttons, and adds or removes pages, as the chapters changed, in one undo step, without asking anything. The command cannot be used on an empty slot or on a title with fewer than two chapters; the button and the entry say why | the button under the chapters in the **Title** tab; right-click on the title; the command search; on a Mac, the **Titles** menu of the menu bar | |
| **Play when the disc starts**: a box; the disc begins with this title, before any menu (one title at a time; unticked, the disc starts on the main menu) | the **Playback** section of the **Title** tab; right-click on the title | |
| **Create the pop-up menu**, called **Edit the pop-up menu** once the title has one: the menu that the **Pop-up** key of the remote shows over the title (experimental, since 2.4.0; see [Pop-up menu](../user-guide/en/05-videos-and-titles.md#pop-up-menu)) | the **Pop-up menu** section of the **Title** tab; right-click on the title; the search | |
| **Make the pop-up menu again**: the ready-made menu, from the tracks and the chapters that the title has now | the **Pop-up menu** section of the **Title** tab, when the title has one | |
| **Remove the pop-up menu** | the **Pop-up menu** section of the **Title** tab; right-click on the title | |

What follows a menu once it has been shown for its length (**At the end of its duration**, experimental) is set
in the properties of the menu, and in the project file (`end_action`); the command line has no option for it.

The chapters, the tracks, the subtitles, the encoding and the end of a title are set in the **Title** tab;
the time offset, the forced flag and the styles kept of a subtitle track (since 1.5.0) are under the table of
its subtitle tracks, and the command line has no option for them: they are `offset_ms`, `forced` and
`keep_styles` of the project file, which `validate` and `compile` read
([the command line](../advanced-guide/07-command-line.md#the-offset-the-forced-flag-and-the-styles-of-a-subtitle-track-have-no-option)).

While the keyboard is on a control of the **Title** tab, **Delete**, **T** and **B** leave the menu as it
is: to remove or add an item with them, click on the menu first. The shortcuts with Ctrl or Alt and the
function keys are not affected.

A slideshow (since 2.11.0) has a **Photos** section in the **Title** tab: **Add…**, **Remove**, **Move up**,
**Move down**, the **Duration** of the selected photos (**Apply to all photos**), the **Transition** and its
**Fade duration**, the **Scaling** of the photos and the **Music**. In its list, **Delete** or **Backspace**
removes the selected photos, **Ctrl+↑** and **Ctrl+↓** move them, **Ctrl+A** selects them all; photos can be
dragged to reorder them, and picture files dragged from a folder are added where they are dropped.

## View

| Command | Where | Shortcut |
|---|---|---|
| **Zoom in**, **Zoom out** | **+**, **−** and the slider of the status bar | Ctrl++, Ctrl+-; Ctrl+the wheel |
| **Fit to window** | the button after the percentage, in the status bar | Ctrl+0 |
| **100%** | **View** in the status bar | Ctrl+1 |
| **Grid** | **View** | Ctrl+' |
| **Snapping** to the other items, the frame, the safe areas and the guides (when shown) and the grid | **View** | |
| **Rulers and guides**: a ruler along the top and the left of the menu, and the guides dragged out of them (see [Rulers and guides](../user-guide/en/06-menus.md#rulers-and-guides)) | **View** | Ctrl+R |
| **Clear guides**: removes every guide of the menu shown | **View** | |
| **Grid step** (5, 10, 20 or 40 px): the gap of the grid lines and the step of the snapping, kept in the settings | **View** | |
| **Safe areas (action 93%, title 90%)** | **View** | |
| **Navigation links** between the buttons | **View** | |
| **Button numbers** | **View** | |
| **Normal state**, **Selected state**, **Activated state**: how the buttons are drawn in the editor | **View** | |
| **Editing mode** (**Edit**) | the title bar | |
| **Simulation mode (remote control)** (**Simulation**) | the title bar | F5, again to come back |
| The **Menus and titles pane**, the **Layers pane**, the **Properties pane**: show or hide | **View** | |
| **Appearance** of the interface: **Dark mode**, **Light mode**, **System mode** (the one the system is in, and again when it changes) | **View** › **Appearance**; **Preferences**; the search of commands | |
| **Main color** of the interface: **Blue**, **Teal**, **Green**, **Purple**, **Pink**, **Red**, **Orange**, **Graphite**, **Other main color…** | **View** › **Main color**; **Preferences** | |
| **Search for a command** | the box of the title bar | Alt+Q |

## Help

| Command | Where | Shortcut |
|---|---|---|
| **Online documentation**: the documentation on the [web site](https://pprriieeuurr.github.io/BDStyler/docs/), in the language of the interface (up to 2.1.1, the page of the project) | File view › **Help** | F1 (⌘? on a Mac) |
| **Latest version online**, to compare with yours | File view › **Help** | |
| **Report a problem…**: the page of the project where to describe it; nothing is sent by itself | File view › **Help** | |
| **Open the log folder**: the files to attach to a report | File view › **Help** | |
| **About Qt** | File view › **Help** | |
| **About BDStyler**: the version and the license | the search; File view › **Help** shows the same text | |

## The remote control, in simulation

| Key | Remote control |
|---|---|
| ↑ ↓ ← → | the arrows: move between the buttons |
| Enter, Space | **OK**: activate the selected button |
| Home | **Top Menu** |
| P | **Pop-up**: opens the pop-up menu of the title that is playing, or closes it (since 2.4.0) |
| Page Down, Page Up | next chapter, previous chapter |
| End | the end of the title: what the disc does when it ends (in a list of titles played in a row, the next one of the list) |
| F5 | leave the simulation |

The simulation starts from the menu that is in the editor; from the pop-up menu of a title, it starts that
title, with the menu open.

## From the command line

Since 2.11.0, `bdstyler-cli import-dvdstyler FILE.dvds --out PROJECT.bdstyler` (**experimental**) makes a
project from a DVDStyler project without the window; `--overwrite` replaces a BDStyler project already
there, `--language` sets the language of the texts that it adds, and `--json` writes the result as JSON. See
[the command line](../advanced-guide/07-command-line.md#import-dvdstyler-a-project-from-a-dvdstyler-project-experimental),
which describes all the other commands too.

See also: [the window](../user-guide/en/04-the-window.md), [the command line](../advanced-guide/07-command-line.md).
