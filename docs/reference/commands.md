# Commands

Every command of BDStyler on a computer: where it is in the **modern** interface (a tab of the ribbon and
its group, written *Tab › Group*, or the **File** view) and in the **classic** interface (a menu of the
menu bar, written *Menu › Command*), and its shortcut. The names are those of the interface in English.

Shortcuts are given for Windows and Linux; on a Mac, **Ctrl** is the **⌘ Command** key. Every command of
the modern interface can also be found with **Search for a command** (**Alt+Q**). The Android application
has its own screens: see the [user guide](../user-guide/en/12-android.md).

## Project and disc

| Command | Modern interface | Classic interface | Shortcut |
|---|---|---|---|
| **New project…**: start from a template or an empty project | File › **Home** or **New**, then **Create the project** | File › **New project…** | Ctrl+N |
| **Import a template…**: add a `.bdtemplate` file to your templates | File › **New** | in the **New project…** dialog | |
| **Open…** a project | File › **Open** › **Open a project…** | File › **Open…** | Ctrl+O |
| **Recent projects** (ten at most) | File › **Home** and **Open** | File › **Recent projects** (and **Clear list**) | |
| **Save** | the disk in the header; File | File › **Save** | Ctrl+S |
| **Save as…** | File | File › **Save as…** | Ctrl+Shift+S |
| **Save as template…**: keep these menus as a template, to reuse and share | File | File › **Save as template…** | |
| The project at a glance, **Open the project folder** | File › **Info** | | |
| **Compile disc…**: encode the movies, write the disc folder and, if asked, the ISO image; the dialog also sets the **video format of the disc** (1080, or 720p, experimental: the menus are converted with it in one undo step) and the **frame rate of the disc** (23.976, 25 or 29.97 on a 1080 disc; 23.976, 50 or 59.94 on a 720p one; the command line has `--frame-rate`, see [the command line](../advanced-guide/07-command-line.md#another-frame-rate-for-one-command), and `--video-format 720` for a 1280 × 720 disc, see [the video format of one command](../advanced-guide/07-command-line.md#another-video-format-for-one-command-experimental)) and the **AC-3 bit rate** (automatic, or 192 to 640 kbit/s for the sound that is encoded; the command line has no option for it, nor for the choice of the original sound of a track, an experimental choice of the title panel: both are settings of the project file, `disc.ac3_bit_rate` and `audio_mode`, which the command line reads, see [the AC-3 bit rate](../advanced-guide/02-video-and-audio.md#the-ac-3-bit-rate)) and the box **Normalize the volume (EBU R128, -23 LUFS)** (since 1.3.0, off by default: every sound that is encoded is brought to the same level, a Dolby Digital track that would be copied is encoded again, a sound that is kept is not touched; the command line has no option for it either: `disc.normalize_loudness` of the project file, which it reads, see [loudness normalisation](../advanced-guide/02-video-and-audio.md#loudness-normalisation)) and the **look of the subtitles** drawn from a text, in the **Subtitles** group with its preview (size, color, outline, margin, the box behind the text, experimental, and the font; since 1.5.0, the last four: the command line has no option for them either, they are `disc.subtitle_*` of the project file, which it reads, and it announces a font that the machine lacks, see [the look of the subtitles](../advanced-guide/07-command-line.md#the-look-of-the-subtitles-has-no-option)) | Home › Disc › **Compile**; Disc › Production › **Compile**; File | File › **Compile disc…**; the **File** toolbar | Ctrl+Shift+B |
| **Burn an ISO image…** on a BD-R or a BD-RE | Disc › Production › **Burn an image**; File | File › **Burn an ISO image…** | |
| **Burn a disc folder…**: a folder that holds `BDMV` is written as a temporary ISO image, burned, then the image is erased | Disc › Production › **Burn a folder**; File | File › **Burn a disc folder…** | |
| **Diagnose a disc…**: read back a disc folder or an ISO image with the independent judges | Disc › Check › **Diagnose**; File | File › **Diagnose a disc…** | |
| **Preferences…**: the ffmpeg folder, the interface, its main color, the language | Disc › Settings › **Preferences**; File | Edit › **Preferences…** | ⌘, on a Mac |
| **Quit** | File | File › **Quit** | Ctrl+Q on Linux, ⌘Q on a Mac; Alt+F4 on Windows closes the window |

## Editing a menu

These commands act on the items selected in the menu editor. What is cut or copied can be pasted into
another menu, another project or another window of BDStyler.

| Command | Modern interface | Classic interface | Shortcut |
|---|---|---|---|
| **Undo**, **Redo** | the two arrows of the header | Edit › **Undo**, **Redo**; the **Edit** toolbar | Ctrl+Z; Ctrl+Y (Ctrl+Shift+Z on Linux and on a Mac) |
| **Cut**, **Copy**, **Paste** | Home › **Clipboard**; right-click in the menu | Edit; right-click in the menu | Ctrl+X, Ctrl+C, Ctrl+V, in the menu editor |
| **Duplicate** | Home › **Clipboard**; right-click | Edit › **Duplicate**; right-click | Ctrl+D |
| **Delete** | Home › **Edit**; right-click | Edit › **Delete**; right-click | Delete; Backspace in the menu editor |
| **Select all** | Home › **Edit**; right-click | Edit › **Select all**; right-click | Ctrl+A |
| **Align**: **Align left**, **Center horizontally**, **Align right**, **Align top**, **Center vertically**, **Align bottom**; a single item is aligned on the menu | Home › Arrange › **Align**; right-click | Edit › **Align**; the **Items** toolbar; right-click | |
| **Distribute horizontally**, **Distribute vertically**: equal spaces between three items or more, the two outer ones staying put | in the **Align** list | in the **Align** list | |
| **Group**: two items or more, or a group and items, become one group (see [Grouping](../user-guide/en/06-menus.md#grouping)) | Home › **Arrange**; right-click | Edit › **Group**; right-click | Ctrl+G |
| **Ungroup**: dissolves the groups of the selection | Home › **Arrange**; right-click | Edit › **Ungroup**; right-click | Ctrl+Shift+G |
| **Bring to front** | Home › **Arrange**; right-click | Edit; right-click | Ctrl+Shift+] |
| **Bring forward** | Home › **Arrange**; right-click | Edit; right-click | Ctrl+] |
| **Send backward** | Home › **Arrange**; right-click | Edit; right-click | Ctrl+[ |
| **Send to back** | Home › **Arrange**; right-click | Edit; right-click | Ctrl+Shift+[ |
| Move the selection by 1 pixel, by 10 pixels | | | the arrows; Shift+the arrows |
| Clear the selection | | | Esc |

With the mouse: a click selects an item (the whole group, if it is in one), a frame drawn around items
selects them, **Ctrl**+click adds an item to the selection or takes it out of it; a drag moves the selection, the handles resize it; a
double-click on an item puts the cursor in its main field of the **Properties** pane (the text of a text or
a button) and, on an item of a group, picks it out of the group until the selection changes. **Ctrl**+the wheel zooms around the mouse; the middle button moves the view.

## Layers

The layers list ([Layers](../user-guide/en/06-menus.md#layers)) is under the menus and titles in the modern
interface and in the **Layers** panel in the classic one; its commands are the same in both. Each is one
step of **Undo**.

| Command | How | Shortcut |
|---|---|---|
| Select an item on the menu | a click on its row; **Ctrl**+click adds or removes a row, **Shift**+click selects a range | |
| **Hide** / **Show** an item (a hidden item cannot be selected on the menu) | the eye of its row; on a group row, every item of the group | |
| **Lock** / **Unlock** an item | the lock of its row; on a group row, every item of the group | |
| **Rename** an item | a double-click on its name, or select its row; type; **Enter** keeps, **Esc** gives up | F2 |
| **Reorder layers**: change the place of an item in the stack | drag its row (or the selected rows) between two others; at the bottom, to the back | |

## Menus

| Command | Modern interface | Classic interface | Shortcut |
|---|---|---|---|
| **New menu** | Home › **Menus**; Insert › **Menus**; right-click in the menus pane (**Add menu**) | Menu › **New menu**; right-click in the **Project** panel (**Add menu**) | |
| Open a menu | a click on it in the menus pane | a double-click on it in the **Project** panel, or right-click › **Open** | |
| **Rename menu…** | Home › Menus › **Rename**; Design › Menu › **Rename**; right-click on the menu (**Rename…**) | Menu › **Rename menu…**; right-click (**Rename…**) | |
| **Delete menu** | Home › Menus › **Delete**; Design › Menu › **Delete**; right-click (**Delete**) | Menu › **Delete menu**; right-click (**Delete**) | |
| **Set as main menu**: the menu the disc starts on, and **Top Menu** | Home › Menus › **Main menu**; Design › Menu › **Main menu**; right-click | Menu › **Set as main menu**; right-click | |
| Add a **Text** | Home › **Insert**; Insert › **Items** | Menu › Add › **Text**; the **Items** toolbar | T |
| Add an **Image…** (or drop an image file on the menu) | Home › **Insert**; Insert › **Items** | Menu › Add › **Image…**; the **Items** toolbar | |
| Add a **Shape**: **Rectangle**, **Ellipse**, **Triangle**, **Diamond**, **Pentagon**, **Hexagon**, **Octagon**, **Star**, **Heart**, **Arrow**, **Chevron**, **Parallelogram**, **Cross**, **Banner**, **Speech bubble** | Home › **Insert**; Insert › **Items** (the arrow of **Shape** lists them) | Menu › Add › **Shape**; the **Items** toolbar | |
| Add a **Button** | Home › **Insert**; Insert › **Items** | Menu › Add › **Button**; the **Items** toolbar | B |
| **Background: color…** | Design › Background › **Background color** | Menu › Background › **Background: color…** | |
| **Background: image…** | Design › Background › **Background image** | Menu › Background › **Background: image…** | |
| **Color palette…**: change a color in every menu, or the color scheme of the template | Design › Colors › **Color palette** | Menu › **Color palette…** | |
| **Automatic button navigation**: the neighbors up, down, left and right of each button, from their places | Design › Navigation › **Automatic navigation** | Menu › **Automatic button navigation** | |
| **Convert to the disc format**: takes a menu whose size is not the one of the disc (1920 × 1080 or 1280 × 720) to that size, with its items (one undo step); the button is in the properties of the menu, which shows the size | the **Properties** pane of the menu | the **Properties** panel of the menu | |

The music of a menu, its background, the actions of its buttons and everything else about the selected
item are set in the **Properties** pane.

## Titles

| Command | Modern interface | Classic interface |
|---|---|---|
| **Add videos…**: they fill the empty slots first, in the order of their names; the others become new titles | Home › **Videos**; Insert › **Videos**; Titles › **Videos**; right-click in the titles pane | Titles › **Add videos…**; the **File** toolbar; right-click in the **Project** panel |
| **Remove the empty slots**, and the buttons that lead to them | Titles › **Videos**; right-click on the heading of the titles | Titles › **Remove the empty slots**; right-click on **Titles** |
| **Choose the video…** of a slot, **Replace the video…** of a title | Titles › Selected title › **Choose the video**; right-click on the title; a double-click on an empty slot | right-click on the title; a double-click on an empty slot |
| **Analyze again** | Titles › **Selected title**; right-click | right-click on the title |
| **Analysis report…**: what ffprobe found in the file | Titles › **Selected title**; right-click | right-click on the title |
| **Rename the title…** | Titles › Selected title › **Rename**; right-click (**Rename…**) | right-click (**Rename…**) |
| **Delete title** | Titles › Selected title › **Delete**; right-click (**Delete**) | right-click (**Delete**) |
| **Play when the disc starts**: a box; the disc begins with this title, before any menu (one title at a time; unticked, the disc starts on the main menu) | Titles › Selected title › **Play when the disc starts**; the **Title** pane (**Playback**); right-click on the title | the **Title** panel (**Playback**); right-click on the title |

The chapters, the tracks, the subtitles, the encoding and the end of a title are set in the **Title** pane; the
time offset, the forced flag and the styles kept of a subtitle track (release 1.5) are under the table of its
subtitle tracks, and the command line has no option for them: they are `offset_ms`, `forced` and `keep_styles` of
the project file, which `validate` and `compile` read ([the command line](../advanced-guide/07-command-line.md#the-offset-the-forced-flag-and-the-styles-of-a-subtitle-track-have-no-option)).

## View

| Command | Modern interface | Classic interface | Shortcut |
|---|---|---|---|
| **Zoom in**, **Zoom out** | View › **Zoom**; the slider of the status bar | View; the **View** toolbar | Ctrl++, Ctrl+-; Ctrl+the wheel |
| **Fit to window**, **100%** | View › Zoom › **Fit**, **100%** | View; the **View** toolbar | Ctrl+0, Ctrl+1 |
| **Grid** | View › **Show** | View › **Grid** | Ctrl+' |
| **Snapping** to the other items, the frame, the safe areas and the guides (when shown) and the grid | View › **Show** | View › **Snapping** | |
| **Rulers and guides**: a ruler along the top and the left of the menu, and the guides dragged out of them (see [Rulers and guides](../user-guide/en/06-menus.md#rulers-and-guides)) | View › **Show** | View › **Rulers and guides** | Ctrl+R |
| **Clear guides**: removes every guide of the menu shown | View › **Guides and grid** | View › **Clear guides** | |
| **Grid step** (5, 10, 20 or 40 px): the gap of the grid lines and the step of the snapping, kept in the settings | View › **Guides and grid** | View › **Grid step** | |
| **Safe areas (action 93%, title 90%)** | View › Show › **Safe areas** | View | |
| **Navigation links** between the buttons | View › **Show** | View | |
| **Button numbers** | View › **Show** | View | |
| **Normal state**, **Selected state**, **Activated state**: how the buttons are drawn in the editor | View › Button state › **Normal**, **Selected**, **Activated** | View; the **View** toolbar | |
| **Editing mode** | View › Modes › **Editing**; the status bar | | |
| **Simulation mode (remote control)** | View › Modes › **Simulation**; the status bar | View; the **View** toolbar | F5, again to come back |
| The **Menus and titles pane**, the **Layers pane**, the **Properties pane** | View › **Panes** | View › **Project**, **Layers**, **Properties** | |
| **Collapse the ribbon** | View › **Panes**; the arrow at the right end of the tabs | | Ctrl+F1 |
| **Main color** of the interface: **Blue**, **Teal**, **Green**, **Purple**, **Pink**, **Red**, **Orange**, **Graphite**, **Other main color…** | View › Interface › **Main color** | | |
| **Classic interface (legacy)**, **Modern interface**: change interfaces without closing the project | View › **Interface** | View › **Modern interface** | |
| **Search for a command** | the box of the header | | Alt+Q |

## Help

| Command | Modern interface | Classic interface | Shortcut |
|---|---|---|---|
| **Online documentation** | Help › Help › **Documentation**; File › **Help** | Help › **Online documentation** | F1 (⌘? on a Mac) |
| **Latest version online**, to compare with yours | Help › Help › **Latest version**; File › **Help** | Help › **Latest version online** | |
| **Report a problem…**: the page of the project where to describe it; nothing is sent by itself | Help › **Troubleshooting**; File › **Help** | Help › **Report a problem…** | |
| **Open the log folder**: the files to attach to a report | Help › Troubleshooting › **Log folder**; File › **Help** | Help › **Open the log folder** | |
| **About BDStyler**, **About Qt** | Help › **About** | Help | |

## The remote control, in simulation

| Key | Remote control |
|---|---|
| ↑ ↓ ← → | the arrows: move between the buttons |
| Enter, Space | **OK**: activate the selected button |
| Home | **Top Menu** |
| Page Down, Page Up | next chapter, previous chapter |
| End | the end of the title: what the disc does when it ends |
| F5 | leave the simulation |

## In the File view

**Esc**, or **Back to the project**, closes the **File** view (modern interface).

See also: [the window](../user-guide/en/04-the-window.md), [the command line](../advanced-guide/07-command-line.md).
