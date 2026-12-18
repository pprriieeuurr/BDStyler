# 4. The window

![The BDStyler window: the ribbon at the top, the menus and titles on the left, a menu being edited in the middle, and the properties of the selected button on the right](../../images/main-window.png)

From top to bottom and from left to right, the window holds:

1. the **header**, in the main color: save, undo and redo, the name of the project and whether it is
   saved, and the **command search** box;
2. the **ribbon**: tabs of commands, grouped by task;
3. the **menus and titles pane**, on the left, with the **size gauge** above the titles, and under them
   the **layers list**: the items of the open menu, the one in front at the top;
4. the **editor**, in the middle: the menu you are working on, as the television will show it;
5. the **Properties** or **Title** pane, on the right;
6. the **status bar**, at the bottom: messages, the **size gauge**, the editing and simulation buttons,
   and the zoom.

## The header

* **Save** (the disk icon, **Ctrl+S**), **Undo** (**Ctrl+Z**) and **Redo** (**Ctrl+Y**; **Ctrl+Shift+Z**
  on Linux).
* The name of the project, followed by whether it has unsaved changes.
* **Search for a command** (**Alt+Q**): type a few letters of what you want to do ("burn", "palette",
  "grid") and press **Enter**. Every command of the ribbon can be found this way.

## The ribbon

The ribbon has eight tabs. When the window is narrow, a group folds into a single button that opens it.
**Ctrl+F1** hides the ribbon to leave more room for the menu; press it again to bring it back. A change
of tab is animated, unless your system turns animations off.

### File

**File** opens the **File view**, which takes the whole window (press **Esc**, or click **Back to the
project**, to come back). Its pages:

* **Home**: the templates, to start a new project in one click, and your recent projects.
* **New**: every template, with what it holds and its color schemes; **Create the project** makes it.
  **Import a template…** adds a template that someone gave you (a `.bdtemplate` file).
* **Open**: your recent projects (ten at most) and **Open a project…**.
* **Info**: the project at a glance: its **Location**, its **Status**, its **Disc type**, its **Volume
  name**, what the disc plays first (**When the disc starts**: the main menu, or a title), how many
  **Menus** and **Titles** it has, and **Open the project folder**.
* **Help**: the help links, as in the **Help** tab.

On the left, under the pages, are the commands **Save**, **Save as**, **Save as template**, **Compile
disc**, **Burn an ISO image**, **Burn a disc folder**, **Diagnose a disc**, **Preferences** and **Quit**.

### Home

The commands of every day:

| Group | Commands |
|---|---|
| **Clipboard** | **Paste**, **Cut**, **Copy**, **Duplicate** |
| **Menus** | **New menu**, **Rename**, **Delete**, **Main menu** (makes the open menu the main menu) |
| **Insert** | **Text**, **Image**, **Shape** (with the list of shapes), **Button** |
| **Arrange** | **Align** (a list of alignments), **Bring to front**, **Send to back**, **Bring forward**, **Send backward**, **Group**, **Ungroup** |
| **Edit** | **Select all**, **Delete** |
| **Videos** | **Add videos** |
| **Disc** | **Compile** |

### Insert

**Items** (**Text**, **Image**, **Shape**, **Button**), **Menus** (**New menu**) and **Videos** (**Add
videos**): everything that adds something to the project.

### Design

| Group | Commands |
|---|---|
| **Background** | **Background color**, **Background image** |
| **Colors** | **Color palette**: change a color everywhere, or switch to another color scheme of the template |
| **Navigation** | **Automatic navigation**: computes which button the remote's arrows go to |
| **Menu** | **Rename**, **Delete**, **Main menu** |

### Titles

| Group | Commands |
|---|---|
| **Videos** | **Add videos**, **Remove the empty slots** (the titles still without a video, and the buttons that lead to them) |
| **Selected title** | **Choose the video**, **Analyze again**, **Analysis report**, **Rename**, **Delete**, **Play when the disc starts** (pressed for the title that starts the disc) |

### Disc

| Group | Commands |
|---|---|
| **Production** | **Compile** (**Ctrl+Shift+B**), **Burn an image**, **Burn a folder** |
| **Check** | **Diagnose** |
| **Settings** | **Preferences** |

### View

| Group | Commands |
|---|---|
| **Modes** | **Edit**, **Simulation** (**F5**) |
| **Show** | **Grid** (**Ctrl+'**), **Snapping**, **Safe areas**, **Navigation links**, **Button numbers**, **Rulers and guides** (**Ctrl+R**) |
| **Guides and grid** | **Clear guides**, **Grid step**: 5, 10, 20 or 40 pixels |
| **Button state** | **Normal**, **Selected**, **Activated**: shows every button of the menu in that state |
| **Zoom** | **Fit** (**Ctrl+0**), **Zoom in**, **Zoom out**, **100%** (**Ctrl+1**) |
| **Panes** | **Menus and titles**, **Layers**, **Properties**, **Collapse the ribbon** (**Ctrl+F1**) |
| **Interface** | **Main color**, **Classic interface (legacy)** |

### Help

**Documentation** (**F1** on Windows and Linux), **Latest version**, **Report a problem**, **Log folder**,
**About BDStyler** and **About Qt**. See [When something goes wrong](11-troubleshooting.md#getting-help).

## The menus and titles pane

On the left, the **menus** come first, as numbered pictures: click one to open it in the editor. The main
menu has a ★ before its name. Below them, the **titles**: each one with its symbol (✓, ↻, ⚠, ✗, ? or ○, explained in
[Videos and titles](05-videos-and-titles.md#the-analysis-of-a-video)), its length and its number of
chapters; the title that starts the disc also says **starts the disc**
([Play](05-videos-and-titles.md#play)). Click a title to see the **Title** pane on the right;
double-click a slot (a title without a video) to choose its video.

Above the titles, the **size gauge** says how full the disc may get
([below](#the-size-gauge)).

Under the titles, the **layers list** has one row for each item of the open menu, the one in front at
the top, with an eye to hide it and a lock to protect it. Click a row to select the item in the editor,
double-click its name to rename it, drag it to change its place in the stack. The
[Layers section of Menus](06-menus.md#layers) tells everything about it. **View › Panes › Layers** shows
or hides it; the dividers between the three parts of the pane can be dragged.

## The editor

The menu is shown at the size of a Blu-ray menu, 1920 × 1080 pixels (1280 × 720 on a 720p disc, an
experimental format), reduced or enlarged to fit the
window: the zoom changes the view, never the menu. Click an item to select it; **Ctrl**+click selects
several; drag on an empty part of the menu to select everything in a rectangle. A right-click opens the
commands that apply to what is under the mouse. [Menus](06-menus.md) explains everything you can do here.

## The right pane

* **Properties**, when the editor has the focus: the properties of the selected item (a text, a picture,
  a shape, a button), or of the menu itself when nothing is selected.
* **Title**, when a title is selected in the left pane.

## The status bar

On the left, messages: what a command just did, what the simulation is doing. On the right: the **size
gauge**, the **Edit** and **Simulation** buttons, then the zoom: **−**, a slider, **+** and the button that
fits the menu to the window.

## The size gauge

The size gauge tells you, as you work, how full the disc may get, without opening the **Compile disc**
dialog. You find it twice, always showing the same thing: in the status bar, and above the list of titles
(in the classic interface, above the project tree). It reads, for example, **≤ 18.4 GB / BD-25**: the
disc may take *up to* 18.4 GB, on a BD-25. It follows what you do a moment after your last change: adding
or deleting a title, analyzing a video, choosing a music for a menu, changing the disc or the video.

* **The size is an upper bound, never a promise.** Before the videos are converted, BDStyler cannot know
  how much room they will take. At **Standard quality** and **High quality** it counts every movie at the
  highest rate that Blu-ray allows (40 Mbit/s); the real disc is usually much smaller. The price of that
  caution: about 75 minutes of video already read as more than a BD-25 *may* hold. That is why the text
  says **≤** and the bar is **hatched**. With **Fitted to the disc**, the videos are converted at the
  average rate that is computed to fill the disc: the size shown is that of the disc so computed, and the
  bar is solid.
* **The color** says how much of the disc that is. **Green**: up to 90 % of its room. **Amber**: above
  90 % — no disc filled close to its capacity has been burned yet (see
  [Compatibility and limits](../../advanced-guide/10-compatibility-and-limits.md#burning)), so keep some
  margin —, or more than the disc chosen holds but less than a BD-50 would. **Red**: even a BD-50 may not
  hold it. A video fitted to a disc that it fills takes about 97 % of it, so it reads amber.
* **Size unknown**, with an empty bar: BDStyler has no number yet. Hover the gauge to see why: a title
  has not been analyzed (**Analyze again**), the length of a menu's music is not known, or the project
  cannot be compiled yet (a title without a video, a menu without a button…): the tooltip gives the first
  problem.
* **The tooltip** says all this in words: the size, how the videos will be converted, what **Fitted to
  the disc** would give when the size may be too much (its average rate), a warning when that rate is
  too low for high definition, and the caution about a nearly full disc. The first lines are those of the
  **Checks** of the **Compile disc** dialog ([Making the disc](09-making-the-disc.md#the-checks)).

**Click the gauge** to choose the **Disc type** (**BD-25** or **BD-50**) and the **Video quality**
(**Standard quality**, **High quality** or **Fitted to the disc**) without opening the dialog: the number
changes at once. Each choice is one step that **Undo** takes back. The gauge is greyed out, with the
reason in its tooltip, while the **Compile disc** dialog is open: close the dialog to change the disc.

In a narrow window, or in a language with long words, the status bar has no room for the gauge beside the
view buttons and the zoom: it leaves the bar rather than squeeze them, and comes back when you widen the
window. The one above the titles says the same meanwhile. It also steps aside while the status bar shows a
message that it would cut, such as the keys of the simulation, and is back when the message goes.

The gauge counts a disc as it will really be written, not a **Draft mode** one.

## The classic interface

![The classic interface on the same project: a menu bar, toolbars, the project tree on the left, the menu in a tab and the properties on the right](../../images/legacy-window.png)

BDStyler also offers the window of its earlier versions: a menu bar, toolbars, and side panels (the
project tree, the layers, the properties, the title). The [size gauge](#the-size-gauge) is above the project tree and
in the status bar. Choose it with **View › Classic interface (legacy)**, or in
**File › Preferences**; come back with **View › Modern interface**. The change happens at once: the
project stays open with its unsaved changes and its undo history.

Every command exists in both interfaces. In the classic one:

| Menu | Holds |
|---|---|
| **File** | **New project…**, **Open…**, **Recent projects**, **Save**, **Save as…**, **Save as template…**, **Compile disc…**, **Diagnose a disc…**, **Burn an ISO image…**, **Burn a disc folder…**, **Quit** |
| **Edit** | **Undo**, **Redo**, **Cut**, **Copy**, **Paste**, **Duplicate**, **Delete**, **Select all**, **Align**, **Group**, **Ungroup**, the four stacking commands, **Preferences…** |
| **Menu** | **New menu**, **Rename menu…**, **Delete menu**, **Set as main menu**, **Add** (text, image, shape, button), **Background** (color, image), **Color palette…**, **Automatic button navigation** |
| **Titles** | **Add videos…**, **Remove the empty slots** |
| **View** | the zoom, **Grid**, **Snapping**, **Safe areas**, **Navigation links**, **Button numbers**, **Rulers and guides**, **Clear guides**, **Grid step**, the three button states, **Simulation mode (remote control)**, the panels, **Modern interface** |
| **Help** | **Online documentation**, **Latest version online**, **Report a problem…**, **Open the log folder**, **About BDStyler**, **About Qt** |

The commands of a single title (choose its video, analyze it again, rename it, delete it, play it when
the disc starts) are in the menu that opens with a right-click on the title in the project tree.

The [reference of commands](../../reference/commands.md) lists every command with its place in both
interfaces and its shortcut.

Next: [Videos and titles](05-videos-and-titles.md).
