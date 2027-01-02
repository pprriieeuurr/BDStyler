# 6. Menus

A menu is a screen of the disc: a background, and on it texts, pictures, shapes and buttons. You design
it as you would a slide: click, drag, type. This chapter covers everything except the buttons, which
have [their own chapter](07-buttons.md).

## Managing the menus

* **New menu**, in the toolbar (or the **+** button and the **New menu** card of the menus, in the left
  pane), adds an empty menu.
* Right-click a menu in the left pane to **Open**, **Rename…** or **Delete** it (**F2** and **Del** rename
  and delete the selected one).
* **Duplicate** (since 2.3.0), in the same right-click menu (or **Ctrl+D** just after a click on the menu in the
  left pane), makes a copy of the menu right after it, with a number after its name (**Chapters (2)**). The copy
  has all that the menu has: background, music, guides, items and groups, buttons, their navigation and the
  default button. A button that leads to its own menu leads to the copy; the other links stay as they are, so
  nothing leads to the copy until you choose it for a button, or for the [end of a
  title](05-videos-and-titles.md#playback). The main menu stays the same, and **Ctrl+Z** takes the copy away.
  The [command search](04-the-window.md#the-title-bar) lists the command as **Duplicate menu**. A copy of a page
  of a chapter menu is an ordinary menu: **Update the chapter menu** leaves it alone.
* **Set as main menu**, in the same right-click menu, makes it the **main menu**: the one the disc shows
  when it starts (unless a title starts the disc: [Videos and titles](05-videos-and-titles.md#playback)), the
  one the **Top Menu** key of the remote brings back, and the one "back to main menu" leads to. The main
  menu has a ★ in the left pane. A disc always has one: the first menu, unless you choose another.
* **Change the order of the menus** (since 2.3.0) by dragging the picture of a menu to another place in the left
  pane, or with **Move up** and **Move down** in its right-click menu (**Move menu up** and **Move menu down**
  in the [command search](04-the-window.md#the-title-bar)). Just after a click on a menu in the left pane,
  **Ctrl+↑** or **Ctrl+←** moves it one place earlier, **Ctrl+↓** or **Ctrl+→** one place later. Nothing else
  changes: the main menu stays the same, each button leads where it did, and **Ctrl+Z** puts the menus back. On
  the disc, the main menu comes first, then the others in this order.

A disc can have as many menus as you like: one for the chapters, one for the languages, one for the
extras… Buttons lead from one to the other.

The menu that the **Pop-up** key of the remote opens over a film is not one of these: it belongs to its title
([below](#the-pop-up-menu-of-a-title)).

**The pages of a chapter menu.** When a title has many chapters, **Generate the chapter menu…** (under the chapters
in the **Title** tab, [Videos and titles](05-videos-and-titles.md#chapters)) makes the pages for you, since 2.2.0: each
one is a menu of its own, named “Page 1 — *Title*”, “Page 2 — *Title*”… (the number comes first, so that the panel on the left, which cuts a long name at its end, still tells the pages apart), with a button for each chapter and, under them,
**Previous**, **Back** and **Next** (no **Back** when the pages are the disc's menu). They are menus like the
others, and you can open and change them as you like. What to know about them (not tried on a player yet):

* They are added after your last menu, with the look of the main menu: its background, its buttons and its font,
  copied. **The music of a menu is not copied**, because each page is a clip of its own. A
  [video behind the main menu](#a-video-behind-a-menu) is copied, and each page then has a clip of its own with that
  video, which takes room on the disc (the **Generate** window says how much).
* **With a Back button, nothing leads to the first page**: put a button with the action **Go to a menu** toward it
  in the menu where you want it ([Buttons](07-buttons.md)). Pages that are the disc's menu have nothing to place: the
  first one is the main menu ([Videos and titles](05-videos-and-titles.md#chapters)).
* When the chapters change, **Update the chapter menu** brings the buttons that BDStyler made up to date, adds or takes
  away pages at the end, and leaves your changes: decorations, texts, backgrounds, the buttons you made and the menu
  that **Back** leads to. A button that plays a chapter of the title, or goes to the page before or after, counts as
  made by BDStyler even if you made it yourself, and one whose label you changed gets the name of its chapter again.
  Each button keeps where its name is (inside it, or apart from its picture, below, right, left or above it), and a new
  button takes that of the first chapter button. The number of columns and rows cannot change when you update: delete
  the pages and generate them again.
* If you delete a page by hand, **Update the chapter menu** makes it again, and the buttons that led to it are aimed
  at the pages that stay. A button of yours that led to a page that an update takes away points at nothing afterwards:
  aim it at another page.
* If you delete the title, its pages stay, with buttons that lead nowhere: delete them as any menu. Pages that are
  the disc's menu go with their title instead, and the pages around them are joined (a page to which you added a
  button that leads elsewhere stays). A template that you make from a project keeps its pages: once a video is in each
  slot, bring them up to date with **Update the chapter menu**.
* Pictures of the video on the buttons are an experiment (the **Generate** dialog has a box for them). With them, its
  **Button text** list (since 2.10.0) says where the name of each chapter goes: **Inside the button**, under the picture, to start
  with, or **Below**, **Right**, **Left** or **Above** the picture, on a plate of its own
  ([text apart from the picture](07-buttons.md#text-apart-from-the-picture)). The picture and its plate fill the room
  of the button: with the name at the right or at the left, the picture is smaller and keeps its shape, and the name
  takes several lines if needed; with the name below or above, the picture keeps the width of the button and shows a
  wide band of the video, as inside it. Where a dense grid or a wide border of the buttons leaves no room for that (the
  picture would be a sliver, or the plate too narrow), the names stay inside the buttons, and the dialog says so. When
  names are long, the letters of the chapter names get smaller, the same on every page, so that they fit on the plates
  (below and above, by one fifth at most for your own names); a very long name, or a long one with 4 or 5 columns, can still be cut, with
  “…”, sometimes shorter on a plate than it would be inside the button. Updating the menu later keeps that size. A
  button of a page is like any other for the **Color palette**, which changes its colors with those of the other menus.

## The properties of a menu

Click an empty part of the menu (or press **Esc**): the **Properties** tab of the right pane shows the menu
itself, in sections: **Menu**, **Background**, **Music** and **Info**.

* **Name**: the name of the menu in BDStyler. The viewer does not see it.
* **Resolution**: the size of the menu, which is **the size of the disc**: 1920 × 1080 on a normal disc,
  1280 × 720 on a **720p disc** (an experimental format, played in part on one player at 50 pictures a second only: see
  [Making the disc](09-making-the-disc.md)). It is shown, not chosen. A menu of the other size (a
  project made for another disc, or with an old version of BDStyler) says so in red under the size,
  and cannot be burned until it is converted: press **Convert to the disc format**. The menu takes the
  size of the disc, and its items, their text, their borders, the outlines and the shadows of their
  effects, and your guides are moved and resized in the same proportion, in one step for **Ctrl+Z**. A
  1280 × 720 menu converted to 1920 × 1080 and back can end up a pixel off here and there; **Ctrl+Z** is
  the exact way back. Changing the video format of the disc converts all its menus at once.
* **Default button**: the button highlighted when the menu appears; **(first button)** means the first
  button of the menu.
* **At the end of its duration** (since 2.13.0, experimental): what the player does once the menu has been
  shown for its length ([What happens after a menu](#what-happens-after-a-menu)).
* **Menu length** (since 2.8.0), only for a menu with music or a video behind it, or with something to do at
  its end: how long its clip lasts on the disc, or the menu stays on screen
  ([The length of a menu](#the-length-of-a-menu)).
* **Background** and **Music**: see below.
* **Info**: how many items and buttons the menu holds, the template of the project, and the
  [Blu-ray check](04-the-window.md#the-properties-pane).

## The background

The background is in the **Background** section of the menu's properties (or click the **Background** row
at the bottom of the [layers list](#layers)), where **Type** offers:

* **Solid color**: one color for the whole menu.
* **Still image**: a picture (PNG, JPEG, BMP, GIF, WebP or TIFF), with a **Scaling**:
  * **Fill (crop)**: the picture fills the menu; what goes beyond the 16:9 shape is cut off.
  * **Fit inside**: the whole picture is shown, with the background color around it if its shape is
    not 16:9.
  * **Stretch**: the picture is stretched to the menu, deformed if needed.
* **Looping video** (since 2.8.0): a video plays behind the menu, again and again. It has a **Scaling**
  too. See [A video behind a menu](#a-video-behind-a-menu).

Best results: a picture of 1920 × 1080 pixels, or larger in the 16:9 shape.

### A video behind a menu

Choose **Looping video** as **Type**, then pick the file with the **…** button of the **Video** row (MKV, MP4,
MOV, AVI, M2TS, MTS, TS, M4V, WMV; other files through "All files"). The buttons, texts and pictures of the menu stay
on top of the video. **Scaling** fits the video to the menu as it does a picture: **Fill (crop)**, **Fit inside**
(the background color shows around it) or **Stretch**. A file that BDStyler cannot read, or that holds no video,
is refused, and the menu does not change.

> [!WARNING]
> **A video behind a menu is experimental: it has never been tried on a player.** Try it on a rewritable disc
> first.

* **The sound of the video is not heard.** A menu plays only its [music](#music); without music, it is silent.
* The video plays **in a loop** for as long as the menu is shown. It is repeated to fill the
  [length of the menu](#the-length-of-a-menu), and cut if it is longer.
* The editor, the pictures of the menus in the left pane and the [simulation](08-trying-the-disc.md) show only
  the **first picture** of the video.
* When the disc is made, each menu with a video gets a clip of its own, made from the video. This takes a few
  minutes for each menu, and the clip takes **room on the disc**: at most about 450 MB for a five-minute clip on a
  Blu-ray disc. Under the fields, BDStyler says how long the clip of this menu lasts and how much it takes at
  most. A shorter **Menu length** makes a much smaller clip.
* If the file is moved, renamed or deleted, BDStyler refuses to make the disc until you choose it again. While
  no video is chosen, the background color is used.
* A project made with an older version that already had a looping video now puts it on the disc.
* A pop-up menu has no background: it has no video.

## Music

A menu can play music while it is shown. In the **Music** section of the menu's properties, **Choose…**
picks a sound file (MP3, M4A, AAC, FLAC, OGG, Opus, WAV, WMA, AC-3, MKA); **Remove** takes it away; a
menu without music is silent.

The music plays in a loop for as long as the menu is shown. A short piece of music is repeated end to end so
that it lasts at least five minutes, unless you choose a [length for the menu](#the-length-of-a-menu).

Since 2.8.0, **Fade-in** and **Fade-out**, shown once a music is chosen, make the music rise at the start of the
menu and fall at its end, over 0 to 60 seconds (0: no fade). Each is applied **once for the whole clip**, not at
each repeat of the music: the fade-out comes just before the player starts the menu again. A fade longer than the
clip is shortened. Changing the music keeps the fades.

> [!WARNING]
> **Menu music is experimental.** Two players have played it. On the first, each time the music started
> again the screen went black for a few seconds and the highlight went back to the first button. Version
> 1.0 changed how the disc handles this: the second player, with a disc of version 1.0, showed neither;
> the first has not been tried again. Try it on a rewritable disc first.

## The length of a menu

A menu with music, or with a video behind it, is a short film that the player starts again when it ends. This
can show a short moment of black. Since 2.8.0, **Menu length**, in the **Menu** section, says how long the film
is:

* **Automatic (≥ 5 min)**, the starting value: at least five minutes, so that the menu seldom starts over. The
  music is played whole, as many times as it takes; with a video too, the menu lasts at least as long as the video
  (up to 10 minutes). With a video and no music, the video is played whole, as many times as it takes; one longer
  than 10 minutes is cut there.
* A time of your own, from 5 seconds to 1 hour: the music and the video are repeated, or cut, to fill it exactly.

A short length makes the disc smaller and quicker to make, but the menu starts over more often. A still menu
(with neither music nor video) is not a film of this kind: it has this field only once something is chosen for
[its end](#what-happens-after-a-menu). A pop-up menu has none.

## What happens after a menu

Since 2.13.0, **At the end of its duration**, in the **Menu** section of a menu's properties, says what the player
does once the menu has been shown for its length:

* **The menu starts over** (a menu with music or a video) or **The menu stays on screen** (a still menu): the
  starting value, what a disc did before;
* **Stop playback**: nothing is played any more;
* **Play “…”**: a title of the disc, such as the film, which then starts by itself if nobody chooses;
* **Back to main menu**, or **Menu “…”**: another menu.

**Menu length** then says after how long. A still menu shows that field once an end is chosen: 60 seconds to start
with, from 5 seconds to 1 hour. A menu with music or a video keeps its own length; on **Automatic (≥ 5 min)**, the
end only comes after at least five minutes.

> [!WARNING]
> **Experimental: never tried on a player.** Try it on a rewritable disc first.

* The time is counted from the moment the menu appears. Moving from button to button does not start it again:
  someone still reading the menu is taken away when it is over. Showing the menu again does start it again.
* So that the end is not reached by hand, the disc asks the player to refuse next chapter, fast forward and the
  jump to a time while such a menu is shown. A player may still end a still menu early, for instance with its
  **Play** key.
* An end that plays a title plays it alone, even after **Play all**. A
  [**Resume playback**](07-buttons.md#the-resume-button-experimental) button then no longer knows where the movie
  was. An end that shows another menu keeps that.
* The [simulation](08-trying-the-disc.md) does not count the time: press **End** in a menu to see what follows it.

## Adding items

The **Add** buttons of the toolbar add:

| Item | What it is | Shortcut |
|---|---|---|
| **Text** | a line or a paragraph of text | **T** |
| **Image** | a picture file: a logo, a photo, a drawing with transparency (PNG) | |
| **Shape** | a colored shape: Rectangle, Ellipse, Triangle, Diamond, Pentagon, Hexagon, Octagon, Star, Heart, Arrow, Chevron, Parallelogram, Cross, Banner, Speech bubble | |
| **Button** | something the viewer can activate: see [Buttons](07-buttons.md) | **B** |

The new item appears in the middle of the part of the menu you see, selected: its properties are on
the right. You can also drag a picture from your file manager and drop it on the menu: it becomes an image.

## Selecting, moving, resizing

* **Click** an item to select it. **Ctrl**+click, or **Shift**+click, adds an item to the selection, or
  removes it. **Ctrl+A** selects everything, locked items included; **Esc** selects nothing.
* **Drag a rectangle** from an empty part of the menu to select every item it touches; with **Ctrl** or
  **Shift** held, the rectangle adds to the selection. It can also start on a [locked](#visible-and-locked)
  item, such as a background picture or the frame of some templates, and it does not pick up locked items,
  so **Delete** does not remove them afterwards. The one exception is a locked item of a
  [group](#grouping) that also has items that are not locked: it comes with its group when the rectangle
  touches one of those, and no rectangle starts on it.
* **Drag** a selected item to move it. The **arrow keys** move it by one pixel, **Shift**+arrows by ten.
* **Drag a handle** (the small squares around the selection) to resize it. With several items selected, see
  [Resizing several items at once](#resizing-several-items-at-once).
* **Delete** removes the selection.
* **Double-click** an item to jump to its main field in the **Properties** tab (the text of a text, the
  label of a button). On an item of a [group](#grouping), it also picks that item out of its group.

### Exact positions

The **Position** section of the **Properties** tab gives the position (**X**, **Y**: the top left corner, in
pixels, from the top left corner of the menu) and the size (**↔** width, **↕** height) of the item. Type the
numbers for an exact layout. The menu measures 1920 × 1080 pixels (1280 × 720 on a 720p disc: the size of
the menu is the size of the disc). The section above, named after the kind of item (**Text**, **Image**,
**Shape** or **Button**), holds its **Name**, which is only for you.

### Resizing several items at once

Since 2.8.0, when two items or more that are not locked are selected (or a group), a dashed frame with eight
handles surrounds them. Drag a handle to resize them all together: they keep their places among themselves.

* A **corner** keeps the proportions while **Keep proportions** (below) is ticked, as it is at the start; holding
  **Shift** does the opposite. A **side** stretches one direction only.
* The opposite corner or side stays where it is, and the edges [snap](#grid-snapping-and-safe-areas). An item that
  was inside the menu stays inside it, and no side longer than 16 pixels becomes shorter than that.
* A shape turned by an angle other than a quarter turn makes the whole selection keep its proportions. A locked
  item is left as it is; a hidden item of a group resized as a whole follows its group.
* A video button whose text is [apart from its picture](07-buttons.md#text-apart-from-the-picture) is resized with
  its text.
* One **Ctrl+Z** undoes the whole resize.

In the **Properties** tab, with several items selected, **Selection area** gives the box around them all: **X**,
**Y**, **↔** (width) and **↕** (height). Type **X** or **Y** to move the items together, **↔** or **↕** to resize
them from the top left corner. Two boxes decide how, for the fields and for the handles:

* **Keep proportions**, ticked at the start: the width and the height change together.
* **Resize the text too**, not ticked at the start: the letters, borders, rounded corners, outlines and shadows
  are resized as well, by the smaller of the two factors. Without it, they keep their size.

BDStyler does not keep the two boxes once you close the window.

### The style of several items at once

Since 2.10.0, with several items selected, the **Style** tab sets them together. It has the sections of each kind of item
among them: **Font** for texts and buttons, **Appearance (3 states)** for buttons, **Outline** for texts and
buttons, **Fill and outline** and **Gradient** for shapes, **Shadow** for texts, shapes and buttons, **Opacity**
for images. On a button, **Outline** and **Shadow** are those of [its label](07-buttons.md#the-outline-and-the-shadow-of-the-label).
A section that concerns only buttons is called **Text outline** or **Text shadow**. Where only some of the items
are concerned, an **Applies to:** line says which.

* Where the items differ, a field says **(mixed)**, a color shows theirs side by side and a box is half
  checked. Nothing changes until you change a field yourself.
* A value you give goes to every item that has that setting, locked ones included; one **Ctrl+Z**
  undoes it.
* In a number box that says **(mixed)**, the arrows raise or lower each item from its own number, and a number
  you type is given to all of them.
* A picture chosen for a button is given to all the buttons selected; **×** removes it from all of them.

### Visible and locked

* **Visible**: untick it to hide an item. A hidden item is not shown in the editor and is not burned.
  Useful to try a variant without deleting anything. A hidden item cannot be selected on the menu any
  more: to show it again, click its eye in the [layers list](#layers).
* **Locked**: a locked item cannot be moved or resized by mistake, for example a background picture.

The eye and the lock of the [layers list](#layers) do the same, without selecting the item.

## Arranging

### Aligning and distributing

**Align**, in the toolbar (or in the right-click menu), opens the list:

* **Align left**, **Center horizontally**, **Align right**;
* **Align top**, **Center vertically**, **Align bottom**;
* **Distribute horizontally**, **Distribute vertically**: equal spaces between three items or more; the
  two outermost items do not move.

The alignments apply to the whole selection. A single item aligns with the menu: **Center
horizontally** puts it in the middle of the screen.

### Stacking

Items lie on top of one another, the last added on top. To change that, use the **Front**, **Back**,
**Forward** and **Backward** buttons of the toolbar, or the right-click menu, which gives their full names:

| Command | Shortcut |
|---|---|
| **Bring to front** | **Ctrl+Shift+]** |
| **Bring forward** (one step) | **Ctrl+]** |
| **Send backward** (one step) | **Ctrl+[** |
| **Send to back** | **Ctrl+Shift+[** |

You can also drag a row of the [layers list](#layers) to the place you want it in the stack.

### Grouping

Select two items or more and press **Ctrl+G** (the **Group** button of the toolbar, or right-click) to
make them a **group**. The items of a group are handled as one:

* a click on one of them, or a selection rectangle drawn across one that is not locked, selects the whole
  group, locked items included; **Ctrl**+click (or **Shift**+click) on one of them adds the whole group to
  the selection, or takes it out of it;
* a drag or the arrow keys move the group as a block;
* the stacking commands (**Bring to front**…) move the whole group and keep its items next to each other:
  a group never gets another item slipped in between;
* **Duplicate** and **Paste** of a whole group make a new group of their own; the copy of one item of a
  group joins no group.

To work on one item of a group without leaving it, **double-click** it: the item is picked out of the
selection, and moving, resizing or the properties apply to it alone, until you select something else
(the group is then back as one). Grouping again items that already belong to groups joins them in one
group.

**Ctrl+Shift+G** (**Ungroup**) dissolves the groups of the selection: the items stay where they are,
selected. Both commands are one step of **Undo**.

A **hidden** item of a group follows the group when the group is moved as a whole, so that showing it
again finds it in its place; it stays where it is when only one item is moved or resized. A **locked**
item stays where it is when the group moves, the others move around it: to move a group that holds a
locked item, grab another item of it (grabbing the locked one moves nothing).

Groups are saved in the project file, and do nothing on the disc: they are not burned.

### Grid, snapping and safe areas

With the **View** button, at the bottom of the window:

* **Grid** (**Ctrl+'**) draws a grid over the menu, to line things up by eye. When you zoom out so far
  that its lines would be closer than 6 pixels of the screen, they are not drawn, but the grid still
  works.
* **Grid step** is the gap between two lines of the grid, and the step of the snapping: **5**, **10** (the
  starting value), **20** or **40** pixels of the menu. It applies to every open menu and is remembered
  for the next ones and the next sessions (it is a preference, not part of the project).
* **Snapping**: while you move or resize an item, it is attracted by what is on the menu, and by the grid
  where nothing is near (below).
* **Safe areas**: two frames. Some televisions cut the edges of the picture: keep buttons inside the
  outer frame (93 % of the screen, the "action" area) and texts inside the inner one (90 %, the "title"
  area).

**What attracts an item.** When the item you move comes within **6 pixels of the screen** of a line, it
jumps onto it, and a **pink line** across the menu shows what it lies on, until you release the mouse.
Six pixels of the screen, not of the menu: the feel is the same at every zoom (at 50 % that is 12 pixels
of the menu, at 200 % it is 3). The lines are:

* the **left edge, the center and the right edge** of the other items, and their top edge, center and
  bottom edge (a left edge goes to a right edge as well as to another left edge);
* the same lines of the **frame of the menu**: its edges and its two center lines;
* the **safe areas**, only while they are shown;
* the **guides** of the menu, only while the [rulers](#rulers-and-guides) are shown.

Each direction is on its own: an item can meet a line across and none along. Where several lines are
within reach, the nearest wins. Where there is none, the item lands on the **grid**. A **locked** item
attracts the others (it is on the screen and a good reference); a **hidden** one does not. The item you
move, or the ones you move with it, never attract themselves. An item always stays inside the frame.

When you **resize**, the edge you pull is attracted in the same way (by the lines across, or along,
that it can reach) and shows its pink line; the other edges stay where they are.

**Several items at once.** A selection, or a group, moves as **one box**: the box that holds all the
items is what snaps (to a line, or to the grid) and what is kept inside the frame, and every item moves
by the same distance. When that box is larger than the menu (a shape may go beyond the menu), it is put
against the top or left edge of the menu, but no further than the checks allow: an item that they
accept when you press the mouse is not refused after the drag. The items keep their layout among
themselves, even if they are not on the grid. A **locked** item of the selection stays where it is and
takes no part in the box.

**Snapping** off turns everything off: no line, no grid, the item goes where the mouse is (it still
cannot leave the frame). The arrow keys are not changed.

None of these are burned: they only help you in the editor.

### Rulers and guides

**View › Rulers and guides** (**Ctrl+R**) shows a **ruler** along the top and one along the left of the
menu. They are graduated in pixels of the menu, with a number every so often that depends on the zoom (every
100 pixels at 50 %, every 50 at 100 %…), and a mark on each follows the mouse. The lighter part of a ruler
is the menu. The rulers apply to every open menu, also to the menus you open later; they are not remembered
for the next session (they start hidden) and they go away during the **simulation**, which plays the menu,
and come back with it.

A **guide** is a line across the whole menu that you lay by hand to line things up: it is drawn in cyan
over the menu, and it attracts the items you move (see [above](#grid-snapping-and-safe-areas)). There are
two kinds, **horizontal** and **vertical**, as many as you like in each menu.

* **Make a guide**: press the mouse on a ruler and drag out of it. A horizontal guide comes out of the top
  ruler, a vertical one out of the left ruler. While you drag, the guide follows the mouse and its
  position, in pixels of the menu, is written beside it. Release the mouse over the menu to make it.
  **Esc** gives up. A guide released back over the ruler, or beyond the menu, is not made.
* **Where it lands**: on the **grid** while snapping is on (at the step of the grid), on the pixel under the
  mouse when snapping is off. Two guides of one direction are never at the same place.
* **Move a guide**: press the mouse on it, within 3 pixels of the screen (the same at every zoom), and
  drag; the pointer shows that you hold it. It follows the grid in the same way. A guide goes before the
  items it crosses: pressing on it does not select or move them. The exception is the **resize handle** of
  a selected item: it keeps the mouse, so that a guide along the edge of an item does not take its
  handles away.
* **Remove a guide**: drag it back onto a ruler, or out of the menu, and release.
* **Clear guides** (**View › Clear guides**) removes every guide of the menu you are in. It is grayed while
  that menu has no guide and during the simulation.

Every guide made, moved, removed or cleared is a step of **Undo** of its own. While the rulers are
hidden, the guides are neither drawn nor handled and attract nothing; showing the rulers again gives them
back. A guide that lies outside the frame of the menu (after the resolution was changed) is kept, but is
not drawn and attracts nothing.

Guides belong to their menu: they are saved in the project file, copied with a menu and brought back by
**Undo**. They do nothing on the disc: they are not burned. The [Android
editor](../../advanced-guide/11-android.md) keeps them in the project, without showing or editing them.

## Layers

The **layers list** shows the items of the open menu in one list, the one in front at the top: it reads
like the stack of items on the menu, from the front to the back. It is in the left pane, under the menus
and the titles; show or hide it with **View › Layers pane**. It follows the menu shown in the editor.

Each row has the symbol of the kind of item (button, text, image or shape), its name, an **eye** and a
**lock**. An item that has no name of its own is called by what it shows: the label of a button, the first
line of a text, the file of an image, the shape of a shape. The funnel button above the list keeps only the
rows whose name or kind holds what you type (**Esc** closes the field). The last row, **Background**, opens
the [settings of the background](#the-background).

* **Select**: click a row to select the item on the menu; **Ctrl**+click adds a row to the selection or
  takes it out, **Shift**+click selects the rows between two clicks. The selection of the menu is shown in
  the list as well, so both agree, also after **Group**, **Ungroup** or **Undo**. The one row that can be
  selected without the menu following is that of a hidden item (the menu cannot select it): it stays
  highlighted until it is shown again, then the highlight goes, as nothing is selected on the menu.
* **Eye**: click it to hide the item or show it again. A hidden item is dimmed in the list, and the list is
  the way back to it, since a hidden item cannot be selected on the menu. Hovering the eye says what the
  click will do.
* **Lock**: click it to lock the item or unlock it, as with **Locked** in the properties.
* **Rename**: double-click a name, or select the row and press **F2**; type the new name and press
  **Enter** (**Esc** gives up). Leaving the name empty gives the item back the name it shows by itself.
  The name is only for you: it is not burned.
* **Reorder**: drag a row between two others; a line shows where it will land. Select several rows first
  to move them together; they keep their order. Dropped at the very bottom, an item goes to the back.
* **Duplicate and delete**: the two buttons in the heading of the list, before the funnel, duplicate or
  delete the selected items, as **Ctrl+D** and **Del** do on the menu. A right click on the list opens the
  commands of the menu: cut, copy, paste, duplicate, delete, select all, align, group, ungroup, the place in
  the stack, hide or show, and lock or unlock. A hidden item is shown again this way too: select its row
  first.

Every change made in the list is a step of **Undo** of its own, like the same change made on the menu.

A [group](#grouping) is a row with its items under it (open or close it with the arrow). The eye and the
lock of the group row apply to every item of the group; when the items differ, they show half a symbol,
and a click then hides or locks all of them. A group row is selected on the menu as a whole and cannot be
renamed. In the list, items move among themselves and the items of a group stay in it: dropping an item
between the items of a group, or an item of a group outside it, is refused (the line does not show).
**Group** and **Ungroup** are the ways to change who is in a group.

The list is not available (it is grayed) during the simulation. Layers are only a help of the editor:
what is burned is the menu as the list gives it.

## Copy, paste, duplicate

* **Ctrl+C**, **Ctrl+X** and **Ctrl+V** copy, cut and paste items, within a menu, from one menu to
  another, and even between two projects open in two BDStyler windows.
* **Ctrl+D** duplicates the selection, slightly shifted. A duplicated or pasted [group](#grouping) is a
  new group, separate from the original.
* Everything can be undone with **Ctrl+Z**, as many times as you like, and redone with **Ctrl+Y**.

## Texts

A text has its **Content** on the **Properties** tab, and its looks on the **Style** tab:

* **Content**: the text itself; **Enter** starts a new line, and **Tab** goes to the next field instead of
  writing a tabulation.
* **Font**, **Size**, **Bold**, **Italic**.
* **Color**: click the swatch to choose a color, with its opacity.
* **Alignment**: **Left**, **Centered** or **Right**, within the frame of the text. The text starts at
  the top of its frame.
* **Outline** and **Outline thickness**: a line of the chosen color around each letter, from 0 to 50
  pixels wide; at 0 there is no outline. A dark outline keeps a light text readable on any photo.
* **Shadow**: tick it to lay a [shadow](#shadows) under the text.

The fonts are those of your computer. The menu is drawn into pictures when the disc is made, so the
player needs no font; but a project opened on another computer that lacks the font shows another one.

## Images

**File** and **Scaling** are on the **Properties** tab, **Opacity** on the **Style** tab:

* **File**: the picture, with the **…** button to browse. Pictures with transparency (PNG) keep it.
* **Scaling**: **Fill (crop)**, **Fit inside** or **Stretch**, as for the background.
* **Opacity**: from 0 to 100 %. At 100 % the picture is shown as it is; lower, what is under it shows
  through, for a watermark or a photo that must not draw the eye; at 0 % it is not drawn at all.

## Shapes

**Type** and **Rotation** are on the **Properties** tab, the rest on the **Style** tab:

* **Type**: one of the fifteen shapes.
* **Rotation**: any angle from 0 to 359 degrees, clockwise, to point an arrow another way or to tilt a
  star. See [Turning a shape](#turning-a-shape).
* **Fill**: the color inside, with its opacity: a half-transparent dark rectangle behind a text makes it
  readable on any photo.
* **Outline** and **Thickness**: the border.
* **Corner radius**: rounded corners, for rectangles and speech bubbles.
* **Gradient**: tick it to make the inside of the shape go from the **Fill** color to the **End color**,
  opacity included (a gradient to a transparent color fades out). **Gradient angle** gives its direction,
  from 0 to 359 degrees: at 0° it runs from left to right, at 90° from top to bottom, at 180° from right to
  left. The gradient turns with the shape, and the border keeps its own color.
* **Shadow**: tick it to lay a [shadow](#shadows) under the shape.

### Turning a shape

A shape turns about the center of its box, the rectangle that **X**, **Y**, **Width** and **Height**
give. The box itself does not turn, so a turned shape may go beyond it; what goes beyond the menu is cut
off on the disc, though the editor shows it around the menu. The frame and the handles of the selection
turn with the shape: drag a handle to resize the shape along its own sides.

A **quarter turn** (90 or 270 degrees) is handled by the box that the shape then fills, a wide box turned
into a tall one: that box is the one that **X**, **Y**, **Width** and **Height** then show, that stays
inside the menu (against its top or left edge when it is larger than the menu), that snaps, and that the
commands of **Align** go by. At any other angle these go by the box of the shape before it turns, and a
resize is not attracted by the lines of the menu.

At such an angle a long shape cannot always be brought against an edge of the menu: a long, thin rectangle
turned by 80 degrees stops well short of the left and right sides, because the box that stays inside the
menu is the one before it turns. For the same reason, when that box touches an edge of the menu, some
handles do not enlarge the shape, even on the side away from that edge: move the shape away from the edge
first. Changing the angle never moves a shape: if it then goes beyond the menu, it is cut off there, and
the disc can still be made.

Rectangles and ellipses turn like the other shapes. In a project made with an earlier version of
BDStyler, the shapes look as they did: one that was turned by a quarter is in the same place, and a
rectangle or an ellipse, which did not turn then, has its rotation back at 0.

## Shadows

A text, a shape or the label of a button can cast a shadow: its own outline in one color, moved and blurred,
drawn under it. Tick **Shadow** in its properties, then set:

* **Shadow color**: the color of the shadow, with its opacity. A new shadow is black, at 60 %.
* **Horizontal offset** and **Vertical offset**: how far the shadow is moved to the right and down, from
  −200 to 200 pixels. A negative number moves it to the left or up; 0 and 0 leave it right under the item,
  where a blur makes it a halo.
* **Blur**: over how many pixels the edge of the shadow fades, from 0 to 50; at 0 the edge is sharp.

The shadow of a text or of a label follows its letters, with their outline if they have one; the shadow of a
shape follows the shape as it is turned, border included. A shadow shows through an item that is not opaque.

A shadow and an outline of a text or a shape are drawn around their item: they may go beyond its frame, and
beyond the menu, where they are cut. They do not count when the item is moved, snapped or aligned, and a click
on them does not select it. Like the rest of the menu they are part of its background picture, in full color.
Those of [the label of a button](07-buttons.md#the-outline-and-the-shadow-of-the-label) are part of the pictures
of the button instead: they are cut at its edges and share the colors of the buttons
([Menus in depth](../../advanced-guide/04-menus-in-depth.md)).

## The pop-up menu of a title

A title can have a menu of its own that opens over the film: its **pop-up menu**, an experimental feature.

![The pop-up menu of the title “Day 1” in the editor: a dark bar with a row for the sound, one for the subtitles, one for the chapters and one for the other videos, over the gray screen that stands for the film](../../images/popup-menu.png)

Its commands are on the title, not in the list of menus:
[Videos and titles](05-videos-and-titles.md#pop-up-menu) says how to make it, open it and remove it. Once it
is open in the editor, its texts, pictures, shapes, buttons, layers and guides are those of any menu, and so
is **Ctrl+Z**. This is what is different:

* **The film is behind it.** The editor shows a dark gray screen in its place, which is never burned. The menu
  has no background and no music: its properties do not offer them. Keep most of the picture free, and put
  the texts and the buttons on a shape, such as the dark bar of the ready-made menu: they must be readable
  over a bright scene as over a dark one. The bar and the names of the rows of that menu are
  [locked](#visible-and-locked): unlock them to move them.
* **It has no name to give.** BDStyler calls it **Pop-up menu of “Film”**, after its title, whose line is the
  one selected in the left pane while the menu is in the editor. It cannot be the main menu, and no button
  can lead to it: only the key of the remote opens it.
* **Its buttons may not overlap.** The format of the discs forbids it, and the checks refuse the disc until
  they are moved apart. Leave **8 pixels or more** between two buttons, or none at all: where they nearly
  touch, the disc cannot show what is drawn between them (the bar, for instance), and the checks warn you.
* **It shares 254 colors** between its buttons, its texts, its shapes and its pictures, whereas the
  background of an ordinary menu keeps all of its colors. Plain colors and texts do not suffer from it; a
  photo, a gradient or a wide shadow may show steps.
* **It holds about a hundred buttons**, all of them on the screen at once. The ready-made menu stays within
  what the format allows; a menu of your own that does not is refused when the compilation starts, with what
  to do.

## Colors of the whole project

**Color palette…**, on the **Style** tab when nothing is selected (click an empty part of the menu), lists
every color that the menus use, each with what it paints, and a preview of a menu. Typing "palette" in the
[command search](04-the-window.md#the-title-bar) opens it too.

![The color palette of a series: the three color schemes of its template, each color of the menus with what it paints, and the main menu in these colors](../../images/color-palette.png)

* Click a color to change it: it changes **everywhere** it is used, in every menu, each item keeping
  its opacity.
* For a project made from a template, the **Color schemes** of the template are offered too: one click
  repaints every menu in another scheme. An item that you painted yourself in another color keeps it. A
  [pop-up menu](#the-pop-up-menu-of-a-title) stays dark: only its selected buttons follow the scheme.
* The color of an outline, of a shadow or of the end of a gradient is one of the colors of the menus only
  while that effect is on. Switched off (an outline of 0 pixels, **Shadow** or **Gradient** unticked), it is
  not listed, and neither a change of color nor a color scheme touches it.

The whole change is one step of **Ctrl+Z**.

## Giving your project the menus of a template

A project made earlier can take the menus of a template (one of BDStyler's or one of yours) without
starting over: its videos stay, with their names, tracks, chapters and settings.

1. With the project open, click **File**, then **New**.
2. Choose a template and one of its color schemes, then click **Apply to open project** (next to
   **Create the project**).
3. A box shows which video takes which slot of the template, in the order of the project; **Move up** and
   **Move down** change it. It also says what the change does: which menus are replaced, which videos the
   template has no slot for, and what happens to the chapter menus.
4. Click **Apply**. **Ctrl+Z** gives back the project as it was.

* **All the menus of the disc are replaced** by those of the template, with their pictures and texts. The
  name of the project and the settings of the disc stay.
* The **title** written on the main menu and its **music** are kept, even when the template has its own,
  unless you untick their boxes. A title too long for the template's is written in smaller letters, and the
  box says when it would still be cut. A title that shows the name of a video is not carried over.
* What the **main menu** does [at its end](#what-happens-after-a-menu), and after how long, is kept too. The ends
  of the other menus go with them, and the box says which.
* A **slot without a video** is removed with its buttons, unless you untick **Remove the slots without a
  video**. A **video without a slot** stays on the disc, without a button in the menus (but for a
  **Play all** button, which plays it too).
* A [chapter menu that BDStyler generated](05-videos-and-titles.md#chapters) is made again in the style of
  the template when the template has a chapter menu for that video; else it is removed, and the box says so:
  **Generate the chapter menu** makes it again.
* A **video without chapters** gets some, spread over its length, if the menus of the template have chapter
  buttons for it; the box says so.
* [Pop-up menus](05-videos-and-titles.md#pop-up-menu) that you changed are kept (a button that showed a menu
  which is gone shows the menu of the same name, else the main menu); the ready-made ones are made again in
  the colors of the new menus, with the outline and shadow that their buttons had. A video that had none gets
  a ready-made one if the template has them (**Remove the pop-up menu** takes it away).

## Saving your menus as a template

**File › Save as template** keeps the menus of the project, with their pictures and music, as a template
of your own. It is then offered on the **Home** and **New** pages, next to BDStyler's templates. In the
window that asks for its name, a box of **Pictures and music** keeps a file **linked** instead of copied
only: each new project then reads that file as it is (a thumbnail made anew for each disc, for instance).
A [video behind a menu](#a-video-behind-a-menu) is not kept: the menu gets its plain background color instead.
The pop-up menus of the titles are left out: their buttons are the tracks and the chapters of your videos. A
[photo slideshow](05-videos-and-titles.md#photo-slideshows-experimental) becomes an empty slot, like any video. For a
template with more titles than you have videos, [add empty slots](05-videos-and-titles.md#adding-an-empty-slot). See
[Templates](../../advanced-guide/05-templates.md) to share a template with someone else.

Next: [Buttons](07-buttons.md).
