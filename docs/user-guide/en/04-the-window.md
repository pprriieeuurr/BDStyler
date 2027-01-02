# 4. The window

![The BDStyler window: the title bar and the toolbar at the top, the menus, titles and layers on the left, a menu being edited in the middle, and the properties of the selected button on the right](../../images/main-window.png)

BDStyler has one window, the same on Windows, Linux and macOS (new in version 2.0, which replaces the two
interfaces of version 1). From top to bottom and from left to right, it holds:

1. the **title bar**: the name of the project and whether it is saved, the **File** button, save, undo and
   redo, the **Edit** / **Simulation** switch and the **command search** box;
2. the **toolbar**: add items, videos and menus, arrange the selection, see how full the disc may get,
   compile and burn;
3. the **menus and titles pane**, on the left: the menus as pictures, the titles, and the **layers list** of
   the open menu;
4. the **editor**, in the middle: the menu you are working on, as the television will show it;
5. the **Properties pane**, on the right, with its four tabs: **Properties**, **Title**, **Navigation** and
   **Style**;
6. the **status bar**, at the bottom: what to do next, the **View** button and the zoom.

Projects, templates and discs also have a view of their own that takes the whole window, the
[File view](#the-file-view).

## The title bar

* The name of the project, with **Saved**, **Unsaved changes** or **Not saved yet** under it. A
  narrow window has no room for that line: a **Modified** mark stays while changes are not saved.
* **File** opens the [File view](#the-file-view).
* **Save** (the disk icon, **Ctrl+S**), **Undo** (**Ctrl+Z**) and **Redo** (**Ctrl+Y**; **Ctrl+Shift+Z**
  on Linux and on a Mac).
* **Edit** and **Simulation**: try the disc on the screen, then go back to editing (**F5**; see
  [Trying your disc](08-trying-the-disc.md)).
* **Search for a command** (**Alt+Q**, **⌥Q** on a Mac): type a few letters of what you want to do ("burn",
  "palette", "grid") and press **Enter**. Nearly every command of BDStyler can be found this way, and the
  list shows the keyboard shortcuts.

On Windows, BDStyler draws this bar itself, with the buttons that minimize, maximize and close the window:
drag the window by an empty part of the bar. If you prefer the title bar of Windows, tick **Use the system
title bar** in **File › Preferences**, then start BDStyler again. On Linux and macOS, the title bar of the
system is above this one. Where the system draws its title bar (on Linux and macOS, or on Windows with that
box ticked), it shows the name of the project (and the icon, but not on a Mac), and the bar of BDStyler
does not repeat them.
On a Mac, the commands are also in the menu bar at the top of the screen.

## The toolbar

| Group | Commands |
|---|---|
| **Add** | **Text**, **Image**, **Shape** (choose one in the list), **Button** |
| **Media & menus** | **Add videos**, **New menu** |
| **Arrange** | **Align** (a list of alignments and of even spacing), **Front**, **Back**, **Forward**, **Backward** (the [stacking](06-menus.md#stacking) of the items), **Group**, **Ungroup** |

On the right are the [size gauge](#the-size-gauge), **Compile** (**Ctrl+Shift+B**) and **Burn**, which
offers to burn an ISO image or a disc folder ([Burning](10-burning.md)). Point at a button to read its name
and its keyboard shortcut. In a narrow window, buttons keep only their icon and the **Arrange** commands
gather in one button; the gauge stays.

## The menus and titles pane

The pane on the left has three parts, one under the other; drag the line between two of them to give one
more room.

* **Menus**: each menu as a small numbered picture, the main menu with a ★ in the corner of its picture. Click one to
  open it in the editor; the **+** button, or the **New menu** card, adds one. Drag one to another place to
  [change the order of the menus](06-menus.md#managing-the-menus). Right-click a menu to open, rename,
  duplicate, move or delete it, or to set it as the main menu.
* **Titles & videos**: one line per title, with a colored dot (explained in
  [Videos and titles](05-videos-and-titles.md#the-analysis-of-a-video)), a few words when its video is to
  be converted, copied by force or unusable, its length and its number of chapters; the title that starts
  the disc also says **starts the disc** ([Playback](05-videos-and-titles.md#playback)), and one that has a
  [pop-up menu](05-videos-and-titles.md#pop-up-menu) says **pop-up menu**, with a small menu sign at the
  end of its line; a slot without a video says **(to choose)**, and a title that shows photos says
  **slideshow**. A line too narrow for all of its words
  leaves out those that the signs at its end or the shape of its dot already say. Click a title to see the **Title** tab on the right; double-click a slot to choose
  its video; right-click a title for its commands (choose its video, or photos for a slot, analyze it again,
  rename it, delete it, play it when the disc starts, create, edit or remove its pop-up menu). Above the list,
  one button adds videos and another [an empty slot](05-videos-and-titles.md#adding-an-empty-slot); a
  right-click on the heading of the list adds a
  [slideshow of photos](05-videos-and-titles.md#photo-slideshows-experimental) (experimental).
* **Layers**: one row for each item of the open menu, the one in front at the top, with an eye to hide it
  and a lock to protect it, then a row for the **Background** of the menu. The funnel button filters the
  rows. The [Layers section of Menus](06-menus.md#layers) tells everything about it.

The **View** button of the status bar shows or hides the whole pane (**Menus and titles pane**) or only the
layers (**Layers pane**).

## The editor

The menu is shown at the size of a Blu-ray menu, 1920 × 1080 pixels (1280 × 720 on a 720p disc, an
experimental format), reduced or enlarged to fit the window: the zoom changes the view, never the menu.
Click an item to select it; **Ctrl**+click or **Shift**+click selects several; drag from an empty part of the
menu, or from a locked item, to select the items in a rectangle. A right-click opens the commands that apply
to what is under the mouse. [Menus](06-menus.md) explains everything you can do here. You can also drag files
from your file manager onto the window: videos become titles, and a picture dropped on the menu becomes an
image of the menu.

## The Properties pane

The pane on the right shows what you are working on, in four tabs:

* **Properties**: the selected item (its text or label, its position and size, what a button does); with
  several items selected, the [position and size of the selection](06-menus.md#resizing-several-items-at-once);
  with nothing selected, the menu itself: its name, background and music, and a short **Info** section.
* **Title**: the title selected in the left pane ([Videos and titles](05-videos-and-titles.md#the-title-tab)).
* **Navigation**: where the arrows of the remote lead from the selected button
  ([Buttons](07-buttons.md#moving-between-buttons-navigation)).
* **Style**: fonts, colors and outlines, and the look of a button; with several items selected, [those of all
  of them](06-menus.md#the-style-of-several-items-at-once); with nothing selected, the colors of the project.

Each tab is made of sections: click the heading of one to fold it away, and again to open it. Clicking a
title in the left pane opens the **Title** tab; selecting an item on the menu brings back its
**Properties**.

The mouse wheel scrolls a tab and leaves alone the lists, number boxes and sliders that it passes over. To
change a value with the wheel, click its control first.

The **Info** section of a menu also says whether the disc can be made: **Blu-ray check: ready** or
**Blu-ray check: needs fixing**, and **Details ›** lists what to fix and the warnings. As long as the project
has no title, it only says **Blu-ray check: no title yet**.

## The status bar

On the left, what the disc still waits for (for example **1 video slot to fill • Drag and drop your videos**,
and nothing once every video is in place), replaced for a moment by messages: what a command just did, or
what a key did in the simulation. Further right, which menu is open when there are several (**Menu 1 of 2**,
or **Pop-up menu of “Film”**), how many items are selected and where the mouse is on the menu. Then the **View** button and the zoom (**−**, a slider, **+**,
the percentage and the button that fits the menu to the window, **Ctrl+0**).

**View** opens the options of the editor:

* **Grid** (**Ctrl+'**), **Snapping**, **Safe areas**, **Navigation links**, **Button numbers**, **Rulers
  and guides** (**Ctrl+R**), **Clear guides** and **Grid step**: aids to place things, never burned
  ([Menus](06-menus.md#grid-snapping-and-safe-areas));
* **Normal state**, **Selected state**, **Activated state**: show every button of the menu in that state;
* **100%** (**Ctrl+1**): the menu at full size;
* **Menus and titles pane**, **Layers pane**, **Properties pane**: show or hide them;
* **Main color**: the color of BDStyler's own windows (never of your disc);
* **Appearance**: dark, light or the system's.

## The size gauge

The **size gauge**, in the toolbar, tells you as you work how full the disc may get, without opening the
**Compile disc** dialog. It reads, for example, **Disc: BD-25 (1080p)** and, on the right, **≤ 18.4 GB /
25.0 GB**, above a bar: on a BD-25, with video in 1080p (or another format of the disc), the disc may take
*up to* 18.4 GB of its 25 GB. It follows what you do a moment after your last change: adding or deleting a
title, analyzing a video, choosing music or a video for a menu, changing its [length](06-menus.md#the-length-of-a-menu),
the disc or the video.

* **The size is an upper bound, never a promise.** Before the videos are converted, BDStyler cannot know
  how much room they will take. At **Standard quality** and **High quality** it counts every movie at the
  highest rate that Blu-ray allows (40 Mbit/s; 16 Mbit/s for a
  [disc on DVD](09-making-the-disc.md#avchd-discs-on-dvd-experimental)); the real disc is usually much
  smaller. The price of that caution: about 75 minutes of video already read as more than a BD-25 *may* hold
  (about 35 minutes as more than a DVD-5 may). That is why the text says **≤** and the bar is **hatched**. A menu
  with a [video behind it](06-menus.md#a-video-behind-a-menu) is counted at the most its clip may take.
  With **Fitted to the disc**, the videos are converted at the average rate that is computed to fill the disc:
  the size shown is that of the disc so computed, and the bar is solid.
* **The color** of the bar says how much of the disc that is. The **main color** of BDStyler (blue unless
  you chose another): up to 90 % of its room. **Amber**: above 90 % — no disc filled close to its capacity
  has been burned yet (see
  [Compatibility and limits](../../advanced-guide/10-compatibility-and-limits.md#burning)), so keep some
  margin —, or more than the disc chosen holds but less than a disc of two layers of its kind (BD-50, DVD-9)
  would. **Red**: even that disc of two layers may not hold it. A video fitted to a disc that it fills takes
  about 97 % of it, so it reads amber.
* **—** in place of the size, with an empty bar: BDStyler has no number yet. Point at the gauge to see why:
  a title has not been analyzed (**Analyze again**), the length of a menu's music is not known, or the
  project cannot be compiled yet (a title without a video, a menu without a button…): the tooltip gives the
  first problem.
* **The tooltip** says all this in words: the size, how the videos will be converted, what **Fitted to
  the disc** would give when the size may be too much (its average rate), a warning when that rate is
  too low for high definition, and the caution about a nearly full disc. The first lines are those of the
  **Checks** of the **Compile disc** dialog ([Making the disc](09-making-the-disc.md#the-checks)).

**Click the gauge** to choose the **Disc type** (**BD-25**, **BD-50** or, since 2.6.0, **DVD-5 AVCHD** and
**DVD-9 AVCHD**, [experimental discs on DVD](09-making-the-disc.md#avchd-discs-on-dvd-experimental)) and the
**Video quality** (**Standard quality**, **High quality** or **Fitted to the disc**) without opening the
dialog: the number changes at once. Each choice is one step that **Undo** takes back. The gauge is grayed
out, with the reason in its tooltip, while the **Compile disc** dialog is open: close the dialog to change
the disc.

The gauge counts a disc as it will really be written, not a **Draft mode** one.

## The File view

**File**, in the title bar, opens the **File view**, which takes the whole window; the arrow at the top left,
or **Esc**, brings the project back. BDStyler opens on its **Home** page when it starts without a project to
open. The list on the left holds:

* **Home**: the first templates, to start a new project in one click, and your recent projects.
* **New** (**Ctrl+N**): every template, with what it holds and its color schemes; choose one, then click
  **Create the project**. The box at the top searches the templates. When the open project has videos (or
  slots to fill), **Apply to open project** gives it the menus of the chosen template instead
  ([how](06-menus.md#giving-your-project-the-menus-of-a-template)). **Import a template…** adds a template
  that someone gave you (a `.bdtemplate` file); your own templates can be exported, renamed and deleted
  here.
* **Open**: **Open a project…**, **Import a DVDStyler project…** (experimental,
  [below](#importing-a-dvdstyler-project-experimental)) and your recent projects (ten at most).
* under **Project & disc**: **Info** (the open project and the disc it will make: location, status, disc
  type, volume name, what the disc plays first (**When the disc starts**: the main menu, or a title),
  menus, titles…, and **Open the project folder**), **Save**, **Save as** and **Save as
  template**;
* under **Disc**: **Compile disc**, **Burn an ISO image**, **Burn a disc folder** and **Diagnose a disc**.
* at the bottom: **Preferences**, **Help** (the version of BDStyler and the help links: see
  [Getting help](11-troubleshooting.md#getting-help)) and **Quit**.

The [reference of commands](../../reference/commands.md) lists every command with its place and its
shortcut.

## Importing a DVDStyler project (experimental)

If you made a DVD with **DVDStyler**, BDStyler can start a Blu-ray disc from its project, a `.dvds` file (new
in 2.11.0, on a computer only). It is **experimental: never tried with a project made by DVDStyler itself**,
and no disc made this way has been tried on a set-top player.

1. Click **File**, then **Open**, then **Import a DVDStyler project…** (also in the command search and, on a
   Mac, in the **File** menu). BDStyler first asks what to do with the changes of the open project.
2. Choose the `.dvds` file. BDStyler looks for each file where the project says it is, then next to the
   `.dvds` file; for those it cannot find, it offers **Search a folder…** or **Open without them**.
3. It analyzes the videos, then opens the result as a new project. **Save it**: the `.dvds` file is never
   changed.
4. A window lists what could not be converted as it was. Read it, then check the menus, the buttons and the
   [arrows between them](07-buttons.md#moving-between-buttons-navigation) before you burn.

The videos and their chapters, the subtitle files (SRT, ASS, SSA, WebVTT), the menus with their background,
music, texts, shapes, pictures and buttons, and what the buttons do are converted. Among what is not:
slideshows, cuts and fades of videos, scripts, and the settings of the DVD encoding. Details:
[files and settings](../../advanced-guide/06-files-and-settings.md#importing-a-dvdstyler-project-experimental).

Next: [Videos and titles](05-videos-and-titles.md).
