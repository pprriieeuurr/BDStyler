# 6. Menus

A menu is a screen of the disc: a background, and on it texts, pictures, shapes and buttons. You design
it as you would a slide: click, drag, type. This chapter covers everything except the buttons, which
have [their own chapter](07-buttons.md).

## Managing the menus

* **Home › New menu** adds an empty menu.
* **Home › Rename** and **Home › Delete** act on the menu shown in the editor (also in **Design ›
  Menu**, and with a right-click on a menu in the left pane).
* **Home › Main menu** makes the menu shown the **main menu**: the one the disc shows when it starts,
  the one the **Top Menu** key of the remote brings back, and the one "back to main menu" leads to. The
  main menu has a ★ in the left pane. A disc always has one: the first menu, unless you choose another.

A disc can have as many menus as you like: one for the chapters, one for the languages, one for the
extras… Buttons lead from one to the other.

## The properties of a menu

Click an empty part of the menu (or press **Esc**): the **Properties** pane shows the menu itself.

* **Name**: the name of the menu in BDStyler. The viewer does not see it.
* **Resolution**: **1920 × 1080**, the size of every Blu-ray menu that BDStyler burns. A project made
  with an old version of BDStyler may have 1280 × 720 menus: they open, but cannot be burned. Choose
  1920 × 1080 for them, then rearrange their items.
* **Default button**: the button highlighted when the menu appears; **(first button)** means the first
  button of the menu.
* **Background** and **Music**: see below.

## The background

**Design › Background color** and **Design › Background image**, or the **Background** group of the
menu's properties, where **Type** offers:

* **Solid color**: one color for the whole menu.
* **Still image**: a picture (PNG, JPEG, BMP, GIF, WebP or TIFF), with a **Scaling**:
  * **Fill (crop)**: the picture fills the menu; what goes beyond the 16:9 shape is cut off.
  * **Fit inside**: the whole picture is shown, with the background color around it if its shape is
    not 16:9.
  * **Stretch**: the picture is stretched to the menu, deformed if needed.
* **Looping video**: offered, but **not burned yet**: the disc uses the background color instead, and
  the checks say so.

Best results: a picture of 1920 × 1080 pixels, or larger in the 16:9 shape.

## Music

A menu can play music while it is shown. In the **Music** group of the menu's properties, **Choose…**
picks a sound file (MP3, M4A, AAC, FLAC, OGG, Opus, WAV, WMA, AC-3, MKA); **Remove** takes it away; a
menu without music is silent.

The music plays in a loop for as long as the menu is shown. A short music is repeated end to end so
that it lasts at least five minutes.

> [!WARNING]
> **Menu music is experimental.** On the only player that has played it, each time the music started
> again the screen went black for a few seconds and the highlight went back to the first button. Version
> 1.0 changes how the disc handles this, but it has not been played on a player since. Try it on a
> rewritable disc first.

## Adding items

The **Insert** tab (or the **Insert** group of **Home**) adds:

| Item | What it is | Shortcut |
|---|---|---|
| **Text** | a line or a paragraph of text | **T** |
| **Image** | a picture file: a logo, a photo, a drawing with transparency (PNG) | |
| **Shape** | a colored shape: Rectangle, Ellipse, Triangle, Diamond, Pentagon, Hexagon, Octagon, Star, Heart, Arrow, Chevron, Parallelogram, Cross, Banner, Speech bubble | |
| **Button** | something the viewer can activate: see [Buttons](07-buttons.md) | **B** |

The new item appears in the middle of the part of the menu you see, selected: its properties are on
the right.

## Selecting, moving, resizing

* **Click** an item to select it. **Ctrl**+click adds an item to the selection, or removes it. Drag on an
  empty part of the menu to select every item in a rectangle. **Ctrl+A** selects everything; **Esc**
  selects nothing.
* **Drag** a selected item to move it. The **arrow keys** move it by one pixel, **Shift**+arrows by ten.
* **Drag a handle** (the small squares around the selection) to resize it.
* **Delete** removes the selection.
* **Double-click** an item to jump to its main field in the **Properties** pane (the text of a text, the
  label of a button).

### Exact positions

The **Geometry** group of the properties gives the position (**X**, **Y**: the top left corner, in
pixels, from the top left corner of the menu) and the size (**Width**, **Height**) of the item. Type the
numbers for an exact layout. The menu measures 1920 × 1080 pixels.

### Visible and locked

* **Visible**: untick it to hide an item. A hidden item is not shown in the editor and is not burned.
  Useful to try a variant without deleting anything.
* **Locked**: a locked item cannot be moved or resized by mistake, for example a background picture.

## Arranging

### Aligning and distributing

**Home › Align** opens the list:

* **Align left**, **Center horizontally**, **Align right**;
* **Align top**, **Center vertically**, **Align bottom**;
* **Distribute horizontally**, **Distribute vertically**: equal spaces between three items or more; the
  two outermost items do not move.

The alignments apply to the whole selection. A single item aligns with the menu: **Center
horizontally** puts it in the middle of the screen.

### Stacking

Items lie on top of one another, the last added on top. To change that:

| Command | Shortcut |
|---|---|
| **Bring to front** | **Ctrl+Shift+]** |
| **Bring forward** (one step) | **Ctrl+]** |
| **Send backward** (one step) | **Ctrl+[** |
| **Send to back** | **Ctrl+Shift+[** |

### Grid, snapping and safe areas

In the **View** tab:

* **Grid** (**Ctrl+'**) draws a grid over the menu, to line things up by eye.
* **Snapping**: moved and resized items land on steps of ten pixels.
* **Safe areas**: two frames. Some televisions cut the edges of the picture: keep buttons inside the
  outer frame (93 % of the screen, the "action" area) and texts inside the inner one (90 %, the "title"
  area).

None of these are burned: they only help you in the editor.

## Copy, paste, duplicate

* **Ctrl+C**, **Ctrl+X** and **Ctrl+V** copy, cut and paste items, within a menu, from one menu to
  another, and even between two projects open in two BDStyler windows.
* **Ctrl+D** duplicates the selection, slightly shifted.
* Everything can be undone with **Ctrl+Z**, as many times as you like, and redone with **Ctrl+Y**.

## Texts

The properties of a text:

* **Content**: the text itself; **Enter** starts a new line.
* **Font**, **Size**, **Bold**, **Italic**.
* **Color**: click the swatch to choose a color, with its opacity.
* **Alignment**: **Left**, **Centered** or **Right**, within the frame of the text. The text starts at
  the top of its frame.

The fonts are those of your computer. The menu is drawn into pictures when the disc is made, so the
player needs no font; but a project opened on another computer that lacks the font shows another one.

## Images

* **File**: the picture, with **Browse**. Pictures with transparency (PNG) keep it.
* **Scaling**: **Fill (crop)**, **Fit inside** or **Stretch**, as for the background.

## Shapes

* **Shape**: one of the fifteen shapes.
* **Fill**: the color inside, with its opacity: a half-transparent dark rectangle behind a text makes it
  readable on any photo.
* **Outline** and **Thickness**: the border.
* **Corner radius**: rounded corners, for rectangles and speech bubbles.
* **Rotation**: 0, 90, 180 or 270 degrees, to point an arrow or a chevron another way.

## Colors of the whole project

**Design › Color palette** lists every color that the menus use, each with what it paints, and a preview
of a menu.

![The color palette of a series: the three color schemes of its template, each color of the menus with what it paints, and the main menu in these colors](../../images/color-palette.png)

* Click a color to change it: it changes **everywhere** it is used, in every menu, each item keeping
  its opacity.
* For a project made from a template, the **Color schemes** of the template are offered too: one click
  repaints every menu in another scheme. An item that you painted yourself in another color keeps it.

The whole change is one step of **Ctrl+Z**.

## Saving your menus as a template

**File › Save as template** keeps the menus of the project, with their pictures and music, as a template
of your own. It is then offered on the **Home** and **New** pages, next to BDStyler's templates. See
[Templates](../../advanced-guide/05-templates.md) to share a template with someone else.

Next: [Buttons](07-buttons.md).
