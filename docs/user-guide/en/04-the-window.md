# 4. The window

![The BDStyler window: the ribbon at the top, the menus and titles on the left, a menu being edited in the middle, and the properties of the selected button on the right](../../images/main-window.png)

From top to bottom and from left to right, the window holds:

1. the **header**, in the main color: save, undo and redo, the name of the project and whether it is
   saved, and the **command search** box;
2. the **ribbon**: tabs of commands, grouped by task;
3. the **menus and titles pane**, on the left;
4. the **editor**, in the middle: the menu you are working on, as the television will show it;
5. the **Properties** or **Title** pane, on the right;
6. the **status bar**, at the bottom: messages, the editing and simulation buttons, and the zoom.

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
  name**, how many **Menus** and **Titles** it has, and **Open the project folder**.
* **Help**: the help links, as in the **Help** tab.

On the left, under the pages, are the commands **Save**, **Save as**, **Save as template**, **Compile
disc**, **Burn an ISO image**, **Diagnose a disc**, **Preferences** and **Quit**.

### Home

The commands of every day:

| Group | Commands |
|---|---|
| **Clipboard** | **Paste**, **Cut**, **Copy**, **Duplicate** |
| **Menus** | **New menu**, **Rename**, **Delete**, **Main menu** (makes the open menu the main menu) |
| **Insert** | **Text**, **Image**, **Shape** (with the list of shapes), **Button** |
| **Arrange** | **Align** (a list of alignments), **Bring to front**, **Send to back**, **Bring forward**, **Send backward** |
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
| **Selected title** | **Choose the video**, **Analyze again**, **Analysis report**, **Rename**, **Delete** |

### Disc

| Group | Commands |
|---|---|
| **Production** | **Compile** (**Ctrl+Shift+B**), **Burn** |
| **Check** | **Diagnose** |
| **Settings** | **Preferences** |

### View

| Group | Commands |
|---|---|
| **Modes** | **Edit**, **Simulation** (**F5**) |
| **Show** | **Grid** (**Ctrl+'**), **Snapping**, **Safe areas**, **Navigation links**, **Button numbers** |
| **Button state** | **Normal**, **Selected**, **Activated**: shows every button of the menu in that state |
| **Zoom** | **Fit** (**Ctrl+0**), **Zoom in**, **Zoom out**, **100%** (**Ctrl+1**) |
| **Panes** | **Menus and titles**, **Properties**, **Collapse the ribbon** (**Ctrl+F1**) |
| **Interface** | **Main color**, **Classic interface (legacy)** |

### Help

**Documentation** (**F1** on Windows and Linux), **Latest version**, **Report a problem**, **Log folder**,
**About BDStyler** and **About Qt**. See [When something goes wrong](11-troubleshooting.md#getting-help).

## The menus and titles pane

On the left, the **menus** come first, as numbered pictures: click one to open it in the editor. The main
menu has a ★ before its name. Below them, the **titles**: each one with its symbol (✓, ↻, ✗, ? or ○, explained in
[Videos and titles](05-videos-and-titles.md#the-analysis-of-a-video)), its length and its number of
chapters. Click a title to see the **Title** pane on the right; double-click a slot (a title without a
video) to choose its video.

## The editor

The menu is shown at the size of a Blu-ray menu, 1920 × 1080 pixels, reduced or enlarged to fit the
window: the zoom changes the view, never the menu. Click an item to select it; **Ctrl**+click selects
several; drag on an empty part of the menu to select everything in a rectangle. A right-click opens the
commands that apply to what is under the mouse. [Menus](06-menus.md) explains everything you can do here.

## The right pane

* **Properties**, when the editor has the focus: the properties of the selected item (a text, a picture,
  a shape, a button), or of the menu itself when nothing is selected.
* **Title**, when a title is selected in the left pane.

## The status bar

On the left, messages: what a command just did, what the simulation is doing. On the right: the **Edit** and **Simulation** buttons, then the zoom: **−**, a slider, **+** and the button that
fits the menu to the window.

## The classic interface

![The classic interface on the same project: a menu bar, toolbars, the project tree on the left, the menu in a tab and the properties on the right](../../images/legacy-window.png)

BDStyler also offers the window of its earlier versions: a menu bar, toolbars, and side panels (the
project tree, the properties, the title). Choose it with **View › Classic interface (legacy)**, or in
**File › Preferences**; come back with **View › Modern interface**. The change happens at once: the
project stays open with its unsaved changes and its undo history.

Every command exists in both interfaces. In the classic one:

| Menu | Holds |
|---|---|
| **File** | **New project…**, **Open…**, **Recent projects**, **Save**, **Save as…**, **Save as template…**, **Compile disc…**, **Diagnose a disc…**, **Burn an ISO image…**, **Quit** |
| **Edit** | **Undo**, **Redo**, **Cut**, **Copy**, **Paste**, **Duplicate**, **Delete**, **Select all**, **Align**, the four stacking commands, **Preferences…** |
| **Menu** | **New menu**, **Rename menu…**, **Delete menu**, **Set as main menu**, **Add** (text, image, shape, button), **Background** (color, image), **Color palette…**, **Automatic button navigation** |
| **Titles** | **Add videos…**, **Remove the empty slots** |
| **View** | the zoom, **Grid**, **Snapping**, **Safe areas**, **Navigation links**, **Button numbers**, the three button states, **Simulation mode (remote control)**, the panels, **Modern interface** |
| **Help** | **Online documentation**, **Latest version online**, **Report a problem…**, **Open the log folder**, **About BDStyler**, **About Qt** |

The commands of a single title (choose its video, analyze it again, rename it, delete it) are in the
menu that opens with a right-click on the title in the project tree.

The [reference of commands](../../reference/commands.md) lists every command with its place in both
interfaces and its shortcut.

Next: [Videos and titles](05-videos-and-titles.md).
