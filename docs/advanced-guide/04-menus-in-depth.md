# 4. Menus in depth

## What a menu becomes on the disc

A menu is a title of the disc ([How a disc is built](01-how-a-disc-is-built.md#titles)): a clip that holds
a picture on screen, and an **Interactive Graphics** (IG) stream with its buttons, on one page. The menu
stays on screen until a button is pressed, unless something is chosen for the end of its duration
([The end of a menu](#the-end-of-a-menu)).

When the disc is written, each menu is drawn at 1920 × 1080 (1280 × 720 on a 720p disc, the size of the
video format of the disc) by the painters of the editor itself:

* **one background picture**: the **Background** (**Solid color**, or a **Still image** with its
  **Scaling**: **Fill (crop)**, **Fit inside** or **Stretch**), with every visible element that is not a
  button — texts, images, shapes — flattened on it in stacking order. It becomes the video of the clip,
  in full color. With a **Looping video** background (since 2.8.0, experimental), a video plays where that
  picture was, under the same elements ([A video behind a menu](#a-video-behind-a-menu));
* **three pictures for each visible button**, of its exact size: **Normal**, **Selected** (the button
  that the arrows of the remote have reached) and **Activated** (shown for a moment when **OK** is
  pressed; how long depends on the player, and the simulation shows it for a quarter of a second). They
  go into the IG stream.

So only the buttons change on screen. A text, an image or a shape placed over a button belongs to the
background: it stays the same whatever the state of the button. Put into the button itself (its **Text**,
its fills, its borders, its picture) what must change when it is selected.

Other things to know:

* the menu that a movie shows when the **Pop-up** key is pressed is another kind of menu, described
  [below](#pop-up-menus);
* a menu has **the size of the video format of the disc**: 1920 × 1080 on a 1080 disc, 1280 × 720 on a
  720p disc (experimental, tried in part on one player at 50 fps, the checklist not run; see
  [720p discs](02-video-and-audio.md#720p-discs-experimental)). The **Resolution** of the properties is
  shown but cannot be edited; a menu of the other size (an old project, or a disc whose format changed
  by hand) is refused by the checks until you convert it, see
  [A menu in the other format](#a-menu-in-the-other-format) below;
* a **Looping video** background is burned since 2.8.0, **experimental and never tried on a player**
  ([A video behind a menu](#a-video-behind-a-menu)); before 2.8.0 it was not, and the background color took
  its place, so a project that holds one now burns it;
* a button whose **Visible** box is unticked is not burned; the arrows that led to it do nothing;
* the **Video thumbnail** of a button shows a picture of the video (since 2.2.0, **experimental**, not tried on
  a player yet; see [The video thumbnail of a button](#the-video-thumbnail-of-a-button) below), and the
  play sign where the picture cannot be had, as always in a [pop-up menu](#pop-up-menus);
* the text is antialiased in gray, never with ClearType (whose colored edges are made for a computer
  screen), on every system.

## The effects of the elements

A text can have an **Outline** and a **Shadow**, an image an **Opacity**, a shape a **Rotation** by any
angle, a **Gradient** and a **Shadow** ([Menus](../user-guide/en/06-menus.md#texts) in the user guide; the
fields are in [The project file](../reference/project-file.md#elements)), and the label of a button an
**Outline** and a **Shadow** [of its own](#the-outline-and-the-shadow-of-a-button-label). All of them, except
those of the label of a button, are **flattened into the background picture** with the element that has them:

* they are in **full color**: a blurred shadow or a gradient uses as many colors as it needs, and none of
  the [254 entries](#the-palette-of-the-buttons) of the buttons;
* they **never change on screen**: like the element, they are the same whatever button is selected;
* **the box of a button has none**. For a shadow under a button, put a shape with a shadow under it: it belongs
  to the background, and stays when the button changes state. The [label](#the-outline-and-the-shadow-of-a-button-label)
  is the exception, and its effects are part of the pictures of the button.

How they are drawn:

* **Under the element**, first its shadow, then the outline of its text; the element is drawn over them as
  it is without them. An element that is not opaque shows them through.
* **The outline of a text** is its letters made wider by the thickness, all round, in one color. **A
  shadow** is the silhouette of the element — the letters with their outline, a shape with its border, as
  it is turned — in one color, blurred, then moved by whole pixels.
* **A gradient** runs across the whole box of the shape, along its angle, and turns with the shape. The
  two colors are mixed with their opacity. It is cut into bands of one color each, one level of red,
  green, blue or opacity apart, or a pixel wide where the shape is too short for that: no finer gradient
  fits in the picture.
* **A turned shape** is made in its box and turned as a whole about the center of the box, border and
  rounded corners with it. A quarter turn is drawn exactly, on whole pixels, as before the effects.
* **What goes beyond the menu is cut** on the disc; the editor on the computer shows it around the menu.
  Nothing checks a shadow, an outline or the points of a turned shape: the
  [check of the frame](../reference/checks.md#menus) reads the box of the element. For a text, an image or
  a button, that box must be inside the menu. A shape may go beyond the menu: it is refused only when it
  is wholly outside, when neither its box nor the box that it fills at a quarter turn has a part in the
  menu, and its angle is not read. Only these two boxes are read, so a shape that passes may show nothing
  on the disc (a thin upright bar whose box only just reaches into the menu across the bottom edge lies
  below the menu once turned a quarter turn), and one with a corner in the menu may be refused (a square
  whose box is just beyond the right edge, turned by 45 degrees). In the editor, a shape gets beyond the
  menu when it is turned next to an edge, or when numbers typed in **X**, **Y**, **Width** or **Height**
  put it there. A move by the arrow keys, an alignment, a distribution or a copy brings its box back
  inside (at a quarter turn, the box that it then fills), unless that box is larger than the menu — as
  the box of a shape longer than the menu is high can be once the shape is turned to or from a quarter
  turn —, which such a move puts against the top or left edge of the menu. A drag with the mouse moves
  the selection as one box, which stays inside the menu, or against its top or left edge when it is
  larger than the menu, as such a shape can make it; but it goes no further than the place where an
  element of the selection would leave the frame (a text, an image or a button would cross an edge of the
  menu, a shape would have no part of its two boxes left in it), and never back past the place where the
  mouse was pressed. An element that is outside the frame when the mouse is pressed puts no such limit.
* A shadow or an outline in a wholly transparent color is not drawn.

The editor and the disc show the same thing inside the menu: the effects are worked out once, by the same
code, for the painter of the computer and for the one of the Android application
([ARCHITECTURE](../ARCHITECTURE.md)). A menu without any effect is drawn exactly as before them, to the
pixel.

The background picture is then encoded as video like any other. **One player has shown a menu with some of
these effects, and nobody has looked at them closely**: how a set-top player shows a soft shadow or a
gradient once encoded is what test A4 of [QUALIFICATION.md](../QUALIFICATION.md) looks at.

### The outline and the shadow of a button label

The label of a button has an **Outline** and a **Shadow** too, in the **Text outline** and **Text shadow** sections
of its **Style** tab, kept in its [style](../reference/project-file.md#button-style) (schema 16) with the same
limits as those of a text, and the same in the three states. Unlike those of a text, they are **part of the three
pictures of the button**:

* they are drawn under the letters, the shadow first, then the outline, from the silhouette of the letters, by
  the same code as those of a text (`bdstyler.core.effects.label_underlays`). The letters keep their size, their
  place and their lines, and a label without a visible effect is drawn as it was, to the pixel;
* they are **cut to what the button covers** (its box, with the plate of a
  [label placed apart](#the-text-apart-from-the-picture)), which is all that the disc holds of the button: a wide
  outline or a far shadow on a button that is too small for it is cut at its edges;
* they share the [254 colors](#the-palette-of-the-buttons) of the buttons of their menu: a soft shadow is many
  shades, which leave fewer to the rest of a menu whose buttons already have many colors;
* the [conversion to the other format](#a-menu-in-the-other-format) scales their width, offsets and blur, and
  **Resize the text too** does so when [several elements are resized](#resizing-several-elements-together).

A generated chapter menu, a chapter menu made again and a standard pop-up menu that BDStyler makes again by
itself, or when a template is applied, keep those of the buttons that they take their look from (**Make the
pop-up menu again** does not), and a pop-up menu that only differs in them still follows its title. **No
player has been tried with them.**

## A menu in the other format

Choosing the **Video format** of the disc in the **Compile disc** dialog converts **every menu** of the
project, the pop-up menus of the titles included, in the same step, so that **Ctrl+Z** brings back the old
format, the old frame rate and the old menus together. The same conversion is offered for one menu: when its
size is not the one of the disc, the properties of the menu show the size in red with the sentence of the
check and a **Convert to the disc format** button. The Android editor does the same (`set_disc` with a new
`video_format`; `set_menu` with a `resolution` converts only to the size of the disc and refuses another
one).

The conversion scales everything the menu holds, by 2/3 to go to 1280 × 720 and by 3/2 to come back:

* **a rectangle is scaled by its edges**: its left and its right edge are rounded, and its width is what
  lies between them. Two rectangles that touch still touch, one that fills the plane still fills it, and
  none becomes empty or leaves the plane. A shape turned a quarter turn is scaled by the box it fills;
* **a length is rounded to the nearest pixel, half up**: the size of the letters, the width of an outline
  or of a border, the radius of a corner, the offsets and the blur of a shadow. A length that was not zero
  is at least one pixel, and a shadow moved to the left or up goes as far as the same shadow moved to the
  right or down. Going up to 1920 × 1080, the outline, the offsets and the blur go no further than the
  properties offer (50, 200 and 50 pixels), or than they were if a file held more;
* **the angles** (of a turned shape, of a gradient), **the opacity of an image and the colors** do not
  change: they are not lengths;
* **the guides** (the rulers of the editor) are moved by the same factor, their position rounded to the
  nearest pixel;
* **the order**: a menu that shrinks has its elements converted first and its size last, one that grows
  takes its size first, so that no element is ever outside the plane of the menu between two steps.

Going to 720p and back does not always give the same pixels: 2/3 then 3/2 can move an edge by one pixel.
The undo is the exact way back, since it restores the saved values. The elements keep their identifiers,
so the navigation of the buttons and the default button of the menu are those of the menu before. The
checks of a converted menu are the same as for any menu, in the pixels of its new size.

## Resizing several elements together

Since 2.8.0, on the computer (the Android editor selects one element at a time). With **two or more elements**
selected that are not locked, a dashed frame with eight handles surrounds them all. Dragging a handle resizes
them together, in one step of **Undo**, and the **Selection area** of the inspector gives the X, the Y, the
width and the height of the frame: X and Y move the selection, the width and the height resize it from its top
left corner.

* **Places and sizes are scaled together** about the corner or the side opposite the handle, so the arrangement
  keeps its shape. A corner keeps the proportions unless **Keep proportions** is unticked (**Shift** does the
  contrary), a side handle stretches in one direction only, and a shape turned by an angle that is not a
  multiple of 90 degrees makes the whole selection keep its proportions.
* **The texts keep their size** unless **Resize the text too** is ticked: the letters, the borders, the
  corners, the outlines and the shadows are then scaled by the smaller of the two factors, and a length that
  was not zero stays at least one pixel.
* **Limits**: no side longer than 16 pixels is made shorter than 16, and what is inside the menu stays inside.
  Locked elements are left out, the hidden members of a group that is resized whole follow it, and a text apart
  from its picture ([below](#the-text-apart-from-the-picture)) is scaled with its button.
* **Esc**, a right click or another selection during the drag gives the resize up.

## The shape of a button

A button is a rectangle with rounded corners, or one of the fifteen shapes of the decorations
(`style.shape`, [the project file](../reference/project-file.md#button-style)), the same in its three
states. The editor, the disc written on the computer and the Android application draw it from the same
outline, computed on the box of the button: the **fill** and the **border** of each state follow it (the
border is a band inside it, as wide as it is thick; in a shape other than a rectangle and an ellipse, a very
thick one is made thinner, so that its two sides never cross), and a picture and the picture of a video are
cut to it. **Corner radius** is used by a rectangle and a speech bubble only. A rectangle is drawn exactly
as it was before shapes existed.

**The label** keeps the width that it has in a rectangle and is placed over the middle of the part of the
shape that has room, so it is never cut by the outline: in a shape that narrows, a long label runs past
the outline onto the menu. **A video thumbnail** takes its place inside the shape, in that same part; in a
narrow shape it is smaller than in a rectangle, and smaller still where the label needs the room. The
letters of the label under it are those of a rectangle of the same size.

On the disc a button is still a rectangle of pixels: what is outside its shape is transparent, and the
boxes of two buttons should not overlap, even when their shapes do not touch. Shapes on the buttons are
**not tried on a player yet**.

## The picture of a button

Since 2.2.0 a button can show a picture instead of its plain color. The fields are in
[the project file](../reference/project-file.md#button-style): one picture for the three states of the
button, or one for each state (which wins for that state), and how the picture fills the button. The editor,
the disc written on the computer and the Android application draw it the same way, in this order:

1. **the fill** of the state, which is the plate behind the picture. A plate that is not clear shows where
   the picture is transparent, and through it where it is translucent; nothing tints the picture and
   nothing changes the fill by itself, so a picture with no plate is a button with a clear fill;
2. **the picture**, fitted into the **whole** button, the border included (not into the space left for the
   text), and cut to the outline of the fill (rounded corners, or the
   [shape of the button](#the-shape-of-a-button)), whatever the picture is. The fit is the one of the button: **cover** fills the button and cuts what overflows, **contain**
   shows all of the picture and lets the plate show around it, **stretch** gives it the shape of the
   button. A picture of exactly the size of the button is not scaled, whatever the fit;
3. **the border** of the state, over the picture: a translucent border lets the picture show under it;
4. **the text**, over everything, its [shadow and outline](#the-outline-and-the-shadow-of-a-button-label), if it
   has any, just under its letters.

With one picture for the three states, what tells them apart is what is drawn over it: the fill (a
translucent plate tints it), the border and the color of the text. A **Selected** state with a thick
colored border over the picture that the other two share is one way.

A picture that cannot be read (the file is missing, it is not a picture, or the program that reads it,
ffmpeg, gives up) leaves the plain box in that state: fill, border and text, with no mark on it, and the
disc is still written. A state whose own picture cannot be read does not show the shared one instead. A file
that is missing is reported with the others of the project ([Paths, and moving a
project](06-files-and-settings.md#paths-and-moving-a-project)). Both cases are also **announced before
anything is encoded**, in the checks of the compilation and of `bdstyler-cli validate`, one sentence for
each picture of each button that is burned, with the name of the menu, of the button and of the file
([the checks](../reference/checks.md#menus-and-buttons)): a warning, which does not stop the compilation.
Without ffmpeg, a picture that is there cannot be drawn, as for the other pictures of a menu.

On the disc, the pictures of all the buttons of a menu share the 254 colors of [the
palette](#the-palette-of-the-buttons): a picture made of a few flat colors is kept as it is, a
photograph is reduced with the others. How a player shows these pictures is **not tried on a player yet**.

## The video thumbnail of a button

Since 2.2.0 a button can show **a picture of a video**: the **Video thumbnail** group of its properties takes a
title and an instant (or **Choose on the picture…**, [The video thumbnail of a
button](../user-guide/en/07-buttons.md#video-thumbnails) in the user guide). This is **experimental**: nothing of
it has been tried on a player yet. A [pop-up menu](#pop-up-menus) shows none: it has no background to burn the
picture in.

**Where it goes.** The picture takes the top 62 % of the content of the button, inside its padding (8 pixels, more
for a border wider than 4 pixels, taken from the widest of the three states so that the picture does not move
when the selection does); the label has what is left under it, 4 pixels further down (unless it is
[apart from the picture](#the-text-apart-from-the-picture)). A button of 480 × 90
pixels with the default style has a box of 464 × 51 pixels, and a button too small for a box of 2 × 1 pixels keeps
the play sign. The picture is **fitted to the box as cover** (it fills the box and what overflows is cut), so a
wide, low box shows a band of the video: make the button taller to see more of it.

**The label.** What is left under the picture is the room of the label: 27.2 pixels in a button 90 pixels high, as
a new one is. When one line of the letters of the button is higher than that room, **both renderers draw
them smaller**, at the largest size whose line fits. A line is taken to be 1.2 times the size, a little more
than the 1.11 to 1.16 of Arial, Georgia, Times New Roman and Trebuchet MS (Verdana, Segoe UI and Comic Sans MS
take more), because nothing measures a font there: the 40 pixels of the letters of a new button become 22. The
font of the button is not changed (its letters are drawn at their own size again when the button is tall enough
or shows no video), both renderers and the three states get the same size, and only the height is looked
at: a label that is too wide wraps, as in any button, except where the room is less than 1.6 times as high as
the letters are large, as it always is for letters drawn smaller. Two lines would each show only a part of their
letters there, and both renderers draw the first line of the label that says something, its tabs as spaces
(`one_line_label`, `one_line_text`; the generated chapter menus elide theirs). Above that, two lines are drawn,
cut at the top and the bottom until the room is about 2.25 times the letters with Arial and 2.7 with Segoe UI.
`label_font` in `core/thumbnail_area.py` is the one place that says the size. The chapter menus that BDStyler
generates choose their sizes by the same rule, so at 1080 nothing is reduced; at 720 the scaling rounds the size
and the room each by itself, which can leave the size up to two pixels above what the room takes, and the
renderers draw those that much smaller.

**Which picture.** The instant is **snapped to a picture of the video** (at 23.976 pictures a second, 20 s becomes
20.020 s: the picture that shows there), after the end of the video it is the last picture, and the picture is the
one of the **source**, as the chapter editor shows it. It is taken by ffmpeg, one run for each picture (two
buttons that show the same picture of the same video, at the same size, take it once), **before the menus are
drawn**: the renderers of the menus never run ffmpeg.

**How it is burned.** The three pictures of a button share at most 254 colors with all the buttons of the page,
and the picture of a video has thousands, so it cannot be in them. It goes **in the background of the menu**,
a full-color picture that is encoded as video with the rest of the background, **at the place of the button among
the elements** (what is over the button in the editor stays over its picture), and the area of the thumbnail is
made **exactly transparent** in the three pictures of the button (alpha 0, whole pixels, the palette is not
touched). The player shows the background through the hole, so the interactive data of the page stays that of a
page of boxes. Over the hole the button still draws its **border**, which can bring the picture an outline in
the state that is selected or activated, and its **label**. The **play sign** is drawn, over the border, only where
there is no picture: a button whose picture could not be had keeps its sign and has no hole.

**In the editor.** The editor and the cards of the menu panel show the picture itself where the sign was, cut to the
rounded outline of the button, as soon as it is extracted (one run of ffmpeg at a time, in the background; the
sign shows meanwhile). It asks again when the title, the instant, the size of the button or the file of the
video changes, after a pause of a quarter of a second so that dragging a handle asks once, and it remembers a
picture that ffmpeg could not make so that it is not tried again at every repaint. The menu that is shown is done
first, then the others, a few at a time. The Android editor keeps the play sign (the compilation of the phone takes
the pictures, [Android](11-android.md)).

**What to know.** The limits of a frame on a disc are listed in [Compatibility and
limits](10-compatibility-and-limits.md): the picture is **compressed** with the rest of the background, its colors
are shifted by the menu encoder and by an untagged source, an HDR video is not tone mapped, and the transparent
area is not tried on any player.

### The text apart from the picture

Since 2.8.0, **experimental, never tried on a player**, the label of a button that shows a video can be on a
**plate of its own** beside the picture: the box **Text separate from the picture** of the **Video thumbnail**
group, then **Below**, **Right**, **Left** or **Above**. With several buttons selected, **Text of the video
buttons** does it for all of them, in one undo step (**Inside the button** brings their labels back).

* **The picture** then takes the whole content of the button, inside its padding, instead of its top 62 %.
* **The plate** is a box with the fill and the border of the button in that state, its corners rounded by the button's
  **Corner radius** (whatever its shape), at most 16 pixels so that no line of the text runs out of it, but neither
  its picture nor its shape, and the label in the color of the text of that state, centered, on as many lines as it
  needs, with the [outline and the shadow](#the-outline-and-the-shadow-of-a-button-label) of the label. Letters that do not fit are drawn smaller, down to 12 pixels (or the size of the letters of the button, if
  smaller), and cut beyond that. An empty label draws no plate.
* **What the button covers** is the picture and the plate: the three pictures of the button are of that size on the
  disc, transparent between the two, and the checks of the frame and of overlaps look at all of it
  ([checks](../reference/checks.md#menus-and-buttons)). The pictures of the buttons of a menu are limited by the
  memory of a player, which only buttons laid over one another can reach.
* **The places.** Under or above, the plate takes room from the button: two lines of the label if they take at
  most 40 % of its height, one if it takes at most half, and else one line outside the box, which the picture
  keeps. At a side, the plate takes 45 % of the width, or goes outside the box if that is narrower than four times
  the height of its letters. The plate is 8 pixels from the picture and is kept inside the menu.
* **Back again.** Unticking the box, or **Inside the button**, gives the button back the box that it had before
  the placements, moved as far as the button was: BDStyler remembers it while the project is open. After saving
  and reopening, on a copy, after a resize or once the label was moved on its own, it takes what the button
  covers, or the box of the picture alone if the plate stands more than 24 pixels away from it.
* **By hand.** The **Text area** group gives the X, Y, width and height of the plate. On the menu, a click
  selects the button and a drag from the plate moves both; a second click on the plate of the selected button
  selects the label alone, which the handles, a drag or the arrows move and resize, and **Esc** goes back to
  the button. The label cannot be deleted on its own.
* In the [project file](../reference/project-file.md#button), `label_rect`, from the corner of the button. A
  change of the video format of the disc scales it; copying a style does not copy it; the command line has no
  option for it. Android offers the same places ([Android](11-android.md)).

## The palette of the buttons

An IG stream gives a menu **one palette of 256 entries**, shared by the three pictures of all its buttons.
Two entries are not for colors: `bdmvkit` keeps entry 0 for what is transparent, and entry 255 is
transparent by definition of the format. So the buttons of a menu have **254 colors** at most, edges and
transparency included.

BDStyler 0.4.0 to 0.10.0 gave `bdmvkit` up to 255 colors: software players showed such menus as they were,
but the LG BD350 drew none of the buttons, which still answered the remote. BDStyler 0.11.0 brought the
palette down to 254 colors, and that player then showed the buttons
([QUALIFICATION.md](../QUALIFICATION.md) §5).

BDStyler chooses the palette itself, among the colors of the pictures: the most frequent color first,
then, one at a time, the color worst served by those already chosen (its distance to the nearest one,
weighted by the square root of its number of pixels). The flat areas — fills, borders, texts — keep their
exact colors, a rare shade far from the others still gets its entry, and each remaining color, a shade of
antialiasing, takes the nearest one. Left to itself, `bdmvkit` would drop the low bits of every channel
until few enough colors remain: a faint fill would disappear, and colors would move by up to 31 levels
out of 255 on the templates.

A menu of boxes and text has a thousand colors or so, and the choice above looks at all of them. The
pictures that a button may show (since 2.2.0) have far more: a photograph of 620 × 110 pixels easily has
tens of thousands, and twelve buttons of three photographs each, hundreds of thousands, where looking at
every one would take about forty seconds on the computer and the window would wait. **Up to 16,384 different
colors in the pictures of a menu nothing changes**: the choice is the one described above, and a menu of
boxes and text, which is far below that number, is written as it always was. Above it, BDStyler first gathers
the colors that share their five upper bits in each channel (more bits are dropped if that still leaves more
than 16,384 groups), stands for each group by the color that most pixels have, and chooses the 254 colors
among the groups with the same rule; each pixel then takes the entry of its group. The work no longer grows
with the number of colors: the twelve buttons above take about 2.5 seconds, and the pictures lose about as much as with
the full choice (measured: a mean difference of 4.0 levels out of 255 against 4.4 with the full choice, and
52 levels for the worst pixel against 33). **There is no dithering**: a smooth gradient or a sky is cut into
bands, the more visibly the more pictures the buttons of the menu hold, since they all share the 254
entries. The pictures of a menu also weigh: about half a byte for each pixel of each state in the stream of
the menu for the photographs measured (twelve buttons of 620 × 110 pixels with a different photograph for
each state: 1.1 MB, against 0.14 MB for plain boxes), and a photograph with grain will weigh more. Nothing of
this has been **tried on a player yet**.

In practice:

* buttons in a few flat colors are reproduced exactly; many colors, gradients of opacity or a busy
  picture inside the buttons of one menu share the 254 entries;
* a logo or a flat drawing on a button is kept as it is as long as all the pictures of the menu together
  have 254 colors or fewer; a photograph is reduced, and shows bands where its colors are smooth;
* the background has no such limit: put photos and gradients there.

## Navigation

Each button records, for each arrow of the remote, the button it leads to (`navigation` in the project
file), or none: that arrow then does nothing.

**Compute the menu navigation** (in the **Navigation** tab, or **Automatic button navigation** in the
search) computes them from the positions of the buttons, as DVDStyler does: for each arrow, among the
buttons whose center lies on that side of the button's center, it takes the one that minimizes *the
distance in that direction + 2 × the sideways offset*: a well-aligned button wins over a
slightly closer one that is offset. **Left** and **Right** stay on the row: a button whose center is
within half the button's height wins over any other, so that **Right** goes from **Previous** to **Back**
(to **Next** on a page without **Back**) rather than up to a chapter button. In a menu where that would
leave a button that the arrows cannot reach, such as one between two rows, distance and offset alone
decide, for the whole menu. On a tie, the first button of the list wins.

In a grid, **Left** and **Right** also go on from one row to the next, as text is read (since 2.13.0):
**Right** at the end of a row leads to the start of the next one (from chapter 4 to chapter 5 in rows of
four), **Left** at the start of a row to the end of the one above, and from the last button back to the
first. A grid is two rows or more, at least one of them with several buttons, of buttons of about one size
that do more than lead to a menu (or, in a menu of links only, of any). The buttons above and under it are
read with it, such as a **Play all** above the episodes or the buttons of the pages under the chapters:
**Left** from the first chapter of a page goes to the leftmost button of the pages (**Previous**, or
**Back** or **Next** on the first page), **Right** from the last one to the rightmost (**Next**, or **Back**
or **Previous** on the last page). An arrow keeps the button that is beside it on that side. It goes straight
up or down only in a grid filled row after row (every row as long as the first one, but for a shorter last one):
with seven chapters in rows of three, **Right** from the seventh goes straight up to the first. The rows are not
linked where that would put a button out of reach, or make the arrows go round a few of the buttons only, as in
some lists filled column after column. Elsewhere, a side without any button stays empty: you can fill it by hand.
**Up** and **Down** never go round. A menu that you already have keeps its arrows until they are computed again.

When the menu opens, the **Default button** is selected (the first button if none is chosen, or if the
chosen one is hidden). In a menu that moves (with music, or with a video behind it), the button chosen
last stays selected when its clip starts again ([How a disc is built](01-how-a-disc-is-built.md#commands)).

The checks warn about a button that no arrow can reach from the default button, an arrow that leads back
to its own button and a hidden button, and stop on an arrow that leads to a button that no longer exists.

## Actions

| Action | On the disc |
|---|---|
| **No action** | the button does nothing; the menu stays |
| **Play a title** | plays the movie from its start |
| **Play from a chapter** | plays the movie from that chapter (chapter 1 is its start); each chapter that a button asks for gets a movie object of its own |
| **Go to a menu** | shows that menu; **(main menu)** is the menu that is the main one when the disc is compiled |
| **Play titles in a row** (since 2.11.0) | plays the movies of its list one after the other; the last one then does its own **At the end** ([below](#titles-played-in-a-row)) |
| **Resume playback** (since 2.11.0, experimental) | goes back to the video that was left for the menus ([below](#resume-playback-experimental)) |
| **Choose audio track** | sets the sound track of that number, or of that [language](#sound-and-subtitles-chosen-by-language), and the disc remembers it |
| **Choose subtitles** | shows the subtitle track of that number or language, or none (**Off**), and the disc remembers it |

* The track choices are made first, then the **one jump** of the button. Only the first **Play**, **Go
  to** or **Resume playback** of its list is kept; the checks say so if there are more.
* A track number that a movie does not have is a warning: that movie keeps its own setting. The numbers
  are those of the **Disc** column, title by title.
* An action whose title or menu was deleted, a chapter beyond those of the title, an audio choice with
  neither a number nor a language, or a list of titles to play with none stops the compilation, with the
  button named.
* **At the end** of a title and **When the disc starts** (the First Play) are jumps too. A track setting
  alone there goes nowhere: it is ignored, with a warning. A list of titles and **Resume playback** are for
  buttons only.

The [simulation](../user-guide/en/08-trying-the-disc.md) runs these rules — the remembered tracks
included — without a picture: what it shows is what the disc asks of a player. What a given player makes
of it is not simulated.

### Titles played in a row

**Play titles in a row** (since 2.11.0) is an action of the buttons of the menus and of the pop-up menus,
never of the end of a title nor of the start of the disc. The titles are ticked under **Titles played in a
row** (in the **Properties** tab, section **Actions on activation**), and put in order with **Move title up**
and **Move title down**: each one once, one at least (a list of one is the same as **Play a title**).

* The first movie starts; each one then goes on to the next, and the last one does what its own **At the
  end** says.
* A title started any other way does what its own **At the end** says. A disc can so have an “Episode 2”
  button that comes back to the menu after episode 2, and a “Play all” button that plays them all.
* The disc keeps the list until another button starts a movie: showing a menu, **Top Menu** and a button of
  the pop-up menu that stays in the movie do not change it. The start of the disc clears it, and so does
  **Top Menu** on a disc without menus.
* A pop-up menu button whose list begins with the title that is playing starts it again from its
  beginning.
* Deleting a title takes it out of the lists, except a list of deleted titles only, which the checks then
  report.

The templates **Series**, **Wedding**, **Travel** and **Baby** use it for their “Play all” (“The whole
trip”) button, and their titles each come back to the menu; projects made from them earlier are not
changed. The disc holds the number of the list in a register of the player
([How a disc is built](01-how-a-disc-is-built.md#commands)). Checked by BDStyler's judges; **never tried on
a player**. A player that lets the remote jump straight to another title in the middle of a list keeps the
list: a later title of it could go on to the next one, until another button starts a movie.

### Sound and subtitles chosen by language

Since 2.11.0, **Choose by** (in the **Properties** tab, for a button of a menu of the disc) offers **Track
number** or **Language**, and **Language** lists the languages of the tracks that the titles put on the
disc: the checked sound tracks (the file's first one when none is checked) and the checked subtitle tracks
that can be burned. A language cannot be chosen while no such track has a known one.

* Every movie started afterwards plays **its first sound track in that language**, whatever the order of
  its tracks; a movie without one plays its first sound track. The checks name the movies that have sound of
  their own but lack it (not a slideshow, nor a video without sound).
* For the subtitles, it shows its first subtitle track in that language; without one, it keeps its own **At
  start** setting, shown or not. The checks name the movies that have subtitle tracks but none in it.
* Languages are ISO 639-2 codes, compared whichever way they are written (`fra` and `fre` are one);
  `und` matches none. With two tracks of one language, the first one is taken, even if it is a track of
  forced subtitles or a commentary. The checks name the movies that have several; when the first subtitle
  track of the language is forced and a full one follows it, they say to move the full one above it in the
  title's list of subtitles.
* The disc keeps the language until another choice of the same kind, by number or by language, replaces it.
* A button of a pop-up menu chooses by number; one that has a language already (copied from a menu of the
  disc, for instance) also changes the track of the movie playing at once.

A disc whose buttons choose by number only is the one it was, byte for byte. Checked by BDStyler's judges;
**never tried on a player**, nor with libbluray.

### Resume playback (experimental)

**Resume playback** (since 2.11.0) goes back to the video that was left for the menus: by the **Top Menu**
key of the remote while it played, or by a button of its pop-up menu that leads to a menu. It is offered to
the buttons of the menus of the disc only.

* The video restarts where it was left (a player may restart from a nearby key picture), with the sound and
  subtitle tracks that it had. Tracks chosen in the menus meanwhile are for the videos started afterwards. A
  video of a list of titles goes on with its list.
* Browsing the menus, or pressing **Top Menu** again, keeps it. Only the last video left is remembered:
  starting another one forgets it.
* With nothing to resume — at the start of the disc, or once the video has ended — the button does nothing.
  Do not make it the **Default button** of the first menu: **OK** would do nothing when the disc starts.
* A button that chooses tracks and resumes leaves the resumed video its tracks; its choice is for the videos
  started afterwards, and the checks warn of it.

A disc without such a button is written as before, byte for byte. This navigation was checked by BDStyler's
judges and by automated tests with libbluray 1.3.4, and **never tried on a set-top player**: how it takes the
suspended movie and gives it back is the part of the format that BDStyler uses least. Try such a disc on
yours, on a rewritable disc if you can.

## Chapter menus made from the chapters of a title

> [!WARNING]
> **Not tried on a player yet.** The pages are menus like any other, and the disc that holds them is read back
> by independent software, but no generated page has been played on a set-top player. The qualification disc
> that does it (`--chapter-menus`, checklist U of [QUALIFICATION.md](../QUALIFICATION.md)) waits for one.

**Generate the chapter menu…** (the button under the chapters of the **Title** tab, the right-click menu of
the title and the **Titles** menu of the menu bar; on Android, the **Titles** tab) makes the pages of the menu
that lists the chapters of a title, in one undo step. Nothing is computed by the disc: each page is an ordinary
menu, one interactive page in a clip of its own, and the disc has no command that the other menus do not have.
The title needs its video and at least two chapters, and pages with a **Back** button need a menu to go back to
([pages that are the disc's menu](#chapter-pages-as-the-discs-menu) need none). The reference lists what is refused
and says why ([Commands](../reference/commands.md)).

* **The grid.** Each page holds a grid of chapter buttons: 3 columns by 2 rows to start from, from 1 to 5
  columns and from 1 to 4 rows. The chapters fill the pages in order and the last page may be less full.
  Under the grid a row has **Previous** (from the second page), **Back** and **Next** (until the last
  page); the pages of a title lead to each other and nowhere else, whatever the grid is. A page therefore holds
  the cells of the grid (the chapters, and **From the start** where there is one) plus one to three buttons of
  navigation; pages that are the disc's menu have no **Back** ([below](#chapter-pages-as-the-discs-menu)).
  The dialog warns about a page that holds more than 12 buttons, the largest number a player was tried with (the
  home menu of disc B on the LG BD350, [On a set-top player](10-compatibility-and-limits.md#on-a-set-top-player));
  the pages are made all the same.
* **What a button does.** The button of chapter *n* plays the *n*-th chapter of the title, in time.
  When the first chapter starts after the beginning of the video, the disc adds a chapter at 0 s that no number
  reaches, and the first page starts with a button **From the start**, which plays the title from its start.
  **Back** leads to the menu chosen in the dialog (the main menu to start from; the action is “Go to a menu” with
  no menu, which follows the main menu at the compilation, so that a main menu that changes is followed).
* **The label** is the name of the chapter, on one line, or **Chapter *n*** (in the language of the interface)
  for a chapter that has none. A name too long for its button is cut and ends with “…”: the width of the text is
  that of the font the editor draws with (the font of the phone on Android, Liberation Sans), so that the cut text is the same
  in the editor, in the preview and on the disc, and it never wraps. The name stays whole in the chapter. A name that
  BDStyler writes itself is not cut when the pages are made: where **From the start** would be, as on a grid of 5
  columns, the button says **Start**, unless a chapter is called that, and where wide letters would cut **Chapter 10**,
  those of all the chapter buttons are smaller, down to 22 pixels of a 1080 menu.
* **The look** is copied from a menu of the project, the main one to start from: its background, the style of its
  buttons (their pictures included) and their font. They are copies, never objects that the pages share with
  that menu or with each other. **The music is never copied**: every page is a clip of its own, and the clip of a
  menu with music lasts at least five minutes unless you choose otherwise ([Music](#music)), about 300 MB of picture alone at the rate that
  the disc counts, which would be written again for each page. **A video behind the menu is copied** with the
  background: each page then has a clip of its own with that video, encoded for each page and counted in full
  (the dialog says how long it lasts and what it may take; [A video behind a menu](#a-video-behind-a-menu)).
  The colors of a page are ordinary colors of the project: the **Color palette** lists
  them with those of the other menus, replacing a color changes them too, and the variants of a template give
  them their colors as they do to the menu the pages were copied from (tried on the movie template).
* **The pictures of the video on the buttons** are an experiment of the dialog, off to start from, which needs the
  video thumbnails of [the video thumbnail of a button](#the-video-thumbnail-of-a-button) and shares all their limits,
  none of them tried on a player. The phone makes none. With them, the **Button text** list says where the name of each
  chapter goes: **Inside the button**, under the picture (to start with), or **Below**, **Right**, **Left** or
  **Above** the picture, on a plate of its own ([The text apart from the picture](#the-text-apart-from-the-picture)).
  The picture and its plate fill the cell of the grid that the button would have filled. With **Right**
  or **Left**, the picture is 16:9 and at most 60 % of the cell wide, and the name is beside it, on as many lines as
  its plate holds. With **Below** or **Above**, both keep the width of the cell: the plate holds one line and the
  picture takes what is left of the height, a wide band of the video, as inside the button. A name goes on a plate only
  where there is room for both: a picture at least half as high as with the name inside (and 16 pixels each way), and a
  plate with room for a line of the letters and, beside the picture, for a text five times as wide as their size. Where
  a cell leaves less, as with a wide border on a grid of 5 by 4, the names stay inside the buttons on all the pages, and
  the dialog says so. A narrow plate gets smaller letters from the start; when names are longer than the plates hold,
  the letters of the chapter names of all the pages of the title get smaller still, the same on each, until the names
  are whole: down to 22 pixels of a 1080 menu beside the picture (with 5 columns, or 4 columns of at most 3 rows, the
  letters start smaller than that, and long names are cut), and to four fifths of their size below or above it (further, down to 22 pixels, for a name that BDStyler writes). A name
  that even those letters would cut does not make the others smaller: it is cut, with “…”, in the letters that they
  take. A plate counts its letters a little wider than Arial draws them, to be on the safe side, so a name may be cut a
  little sooner there than inside a button of the same width. An update keeps the size of the letters, and cuts a longer
  name to it (delete the pages and generate them again to fit it); it keeps the arrangement of each button, and gives
  the new buttons that of the first chapter button.
* **With a Back button, nothing leads to the first page** until you add it: a **Go to a menu** button toward it
  is still to be placed on the menu you want, and the dialog says so, then the status bar names the page to aim at.
  The pages go after the last menu of the project, never first, so that they cannot become the main menu by their
  place.
* **The name of a page** is “Page *n* — *Title*” (“Seite”, “Página”, “Pagina” in the other languages of the
  interface), the number first: the cards of the panel on the left, the tabs and the choice of a menu cut a long
  name at its end, and names that began with the title would read the same. An update never renames a page.

**The mark of a page** is one field of the menu, `chapter_pages` (the title and the grid, schema 9: see
[the project file](../reference/project-file.md#chapter-pages)). The buttons carry none: a button is generated when it
does what a generated button does, that is when its only action plays a chapter of the title, plays the title, or
goes to a menu. A button that you make yourself with one of these actions on such a page counts as generated, and one
with another action (or with two) is yours. A copy of a page (**Duplicate menu**) does not carry the mark: an update
leaves it alone. A button that goes to a page of **another** title is yours, unless it is a link of
[a series](#chapter-pages-as-the-discs-menu); in the middle of the page it counts as a button that goes back, as any
button to a menu does.

**When the chapters change**, the same command reads **Update the chapter menu** and the check
`menu.chapters_stale` says that the pages are out of date ([the checks](../reference/checks.md#menus-and-buttons);
`validate` reports it too, and it never stops a compilation). The update is a plan, made once and
applied in one undo step; the plan is the difference between the pages as they are and the pages as the
generator would lay them out now, kept to the generated buttons:

* the *n*-th generated button of a page is the *n*-th cell of the grid that page was made in (the grid is in the
  mark): it gets that cell's action, place and, when the name of its chapter changed, label;
* pages are added after the last one, or taken away from the end, and the links between them are made again; the
  pages are taken in the order of the chapters they play, so that moving them in the list of menus changes neither
  what each one lists nor where its links lead;
* **the links across titles** of [a series](#chapter-pages-as-the-discs-menu) stay: the **Next** of the last page
  moves, with its label and its look, to the page that is last once the update is done, and the links of the other
  titles that led into these pages follow; no **Back** is added to pages that have none (the update of the phone does
  the same). Only the links of the series move: a button of yours that leads to another title stays as it is, where
  it is, and on pages with **Back** all of them do;
* **what stays as it is**: the decorations, the texts and the heading, the background, the music, the guides, the
  name of every page, the buttons you made, the button that goes back (its target is the choice of whoever generated
  the pages, so an update never rewrites it) and the look of every button that stays;
* a label that shows the name of its chapter, whole or cut and ended with “…”, is up to date, and so is
  **Chapter *n*** in any language of the interface; a label that you wrote yourself counts as out of date and is
  rewritten (a button you made with another action is left alone). A label that was cut stays as it was cut,
  wherever that was (which letter it is depends on the font of whoever made the page), except one that is
  nothing but “…”, which gets the name of its chapter as far as it fits;
* the picture of the video on a button stays where its moment falls inside its chapter.

Some things the update does not do, or does in a particular way:

* **The grid does not change on update.** To use another one, delete the pages and generate them again.
* **A title that is deleted leaves its pages**, whose buttons then point at nothing: their own check stops the
  compilation, button by button ([Actions](#actions)), the update refuses (the title is not there) and
  `menu.chapters_stale` does not judge them. Delete the pages as you delete any menu. Pages that are the disc's menu
  are the exception on a computer ([below](#chapter-pages-as-the-discs-menu)).
* **Removing chapters can leave a page with no button** if you also took the buttons away by hand: the
  check `menu.no_buttons` says it. When the last chapters of a page are removed, the page is taken away.
* **A page that you deleted by hand is made again.** The ordinary command that deletes a menu leaves the buttons
  that led to it aimed at nothing (`action.target_missing`), and the check says that the pages are out of date
  (the chapters of the page have no button). The update reads such a button by its place, since the page it
  led to is gone: at the left of the page it is the link to the page before, at the right the link to the page
  after, and a button in the middle is the button that goes back (its target is not the update's to change). A button
  of yours with such a target, at the left or the right of a page, is therefore taken for a link as well (and taken
  away on the first or the last page, where there is no page to go to). On pages that are the disc's menu it is taken
  for a link only where BDStyler puts **Previous** or **Next**, or with those words, and if no other link of the kind
  leads anywhere.
  The links of the pages that stay are aimed at their neighbors as they are now, the chapters of the page that went
  fall to the pages that follow and to the page that is made at the end, and the page that comes is named with the
  next number that no menu of the project has in its name yet, so that the pages stay told apart (an update never
  renames a page that stays).
* **A button of yours that leads to a page that an update takes away** (a button on another menu, or one you made on
  a page) points at nothing afterwards: `action.target_missing` says it, and the button is yours to aim at another
  page. The update does not guess where it should go.
* **A template made from a project with chapter pages keeps them**, and its titles become slots. The pages are not
  judged while the slot waits for a video (the check skips them); the update, asked once a video is in the slot,
  brings them up to the chapters of that video.

### Chapter pages as the disc's menu

A disc can be made of chapter pages alone, with no main menu of its own. On a computer (the phone has no such choice),
the list **Back button leads to** of the dialog also offers **None: the pages are the disc's menu**. It is chosen
already when the main menu is a generated chapter page, and it is the only choice in a project that has no menu (which
then needs none: the pages take the look of a new menu). With that choice:

* the pages have no **Back**. A title whose chapters fill one page makes a single page, which has **Previous** or
  **Next** only when other titles are in the series. A title that already has chapter pages offers **Update the
  chapter menu**, which keeps their **Back**: to turn them into the disc's menu, delete them, generate them again,
  and only then delete the old main menu, whose look the new pages copy (if a title's **At the end**, or a button of a
  menu you kept, led to one of the deleted menus, choose its target again: the checks of **Compile disc** name it);
* the pages of the titles that have such pages make **one series**, in the order of the titles of the project at the
  time the pages are made: **Next** on the last page of a title leads to the first page of the next title of the
  series, and **Previous** on the first page of a title leads to the last page of the one before. Pages made for a
  title that comes between two others are put between them. Changing the order of the titles changes no link until
  the pages of another title are generated, which links the whole series in the order of the titles again; an
  update keeps the links as they are;
* **the first page of the series becomes the main menu**. A main menu with nothing on it (no element, no music, the
  default background: that of a new project) is removed, and the buttons, the ends of playback and the start of the
  disc that named it show the main menu instead. [What followed it](#the-end-of-a-menu), and after how long, goes
  to the new main menu, unless that page has an end of its own. A main menu with something on it is kept, but nothing
  leads to it any more, and the dialog says so;
* all of it is one step of **Ctrl+Z**.

Nothing more is written in the project: the series is read from the buttons. A title is part of it when none of its
pages has a button that goes back, when one of its pages is the main menu, or when it is linked both ways to such a
title: a button on your own pages that leads there does not make them part of it. The link from a title to the next is
one button at each end of its pages: the one where BDStyler puts **Previous** or **Next**, or with those words, that
leads to the title before or after in the series (or, if the order of the titles was changed since, to a title whose
own link leads back). Every other button that leads to another title is yours: nothing moves it or takes it away, and a
link that you both move and rename counts as yours from then on. The update of a chapter menu keeps the links of the
series (above).

**Removing titles.** Deleting a title of the series deletes its pages with it, joins the pages around them, and keeps
the main menu and the start of the disc on a menu that is left; **Remove the empty slots**, and `bdstyler-cli new`, do
the same. [The end](#the-end-of-a-menu) of a main menu that is deleted passes to the page that takes its place, with
its length, unless that page has one of its own, or the end played a removed title or showed a deleted page or that
page itself: it is then gone with the menu. A page that holds a button of yours that does not play the removed title stays, and stays in the series. The
pages of a title that have a **Back** button stay, as before. A button of yours that showed a page that is deleted with
a title has no destination then (the check `action.target_missing` says it); **Remove the empty slots** takes such a
button away with the page, as one that plays a slot, and a menu left with no button goes too (the main menu, or a page
that stays for a button of yours, keeps it: it then plays the first video kept, or shows the main menu). On the phone,
removing a title does not join the pages around it.

## Music

> [!WARNING]
> Menu music is **experimental**: heard on a set-top player, but not yet confirmed in every case. Check it
> on your player before you burn several discs.

* **The file**: a sound file (the dialog offers MP3, M4A, AAC, FLAC, OGG, Opus, WAV, WMA, AC-3 and MKA), or
  a video that has sound (MP4, MKV, AVI, MPEG, FLV). Its first audio track is encoded as AC-3 stereo. Since
  2.1.0, a file that names other files (a playlist, a DASH or HLS manifest) is refused, as is a music in an
  unusual format, which is to be converted to FLAC or MP3.
* **The clip**: the background picture held for the whole length, with the music played several times in
  a row, so that the clip lasts **at least five minutes** (a 32-second music is played ten times), unless
  you choose its length. The length of each music is measured before anything is encoded, since 2.8.0 from
  its decoded sound: the header of a file, such as some AAC or MP3 files, can say another length. A music
  behind a menu that has a video is explained [below](#a-video-behind-a-menu).
* **When the clip ends**, the menu plays it again from its start. A player shows a moment of black when it
  starts a clip again: the longer the clip, the rarer that moment.
* **The button chosen stays chosen** when the clip starts again (1.0.0;
  [How a disc is built](01-how-a-disc-is-built.md#commands)).
* **Encoding**: the clip of a menu that has a music and no video is encoded while the disc folder is
  written, without its own progress: about a quarter of its length (75 seconds for 5 minutes on the
  development machine).
* **Room**: a menu with music takes its picture (about 8 Mbit/s are counted) and its sound for the whole
  length of its clip, which **Fitted to the disc** counts.

What was seen on the LG BD350: the music played, with a moment of black and a selection that went back to
the default button each time it started again (test H2 of [QUALIFICATION.md](../QUALIFICATION.md)). The
clip of five minutes and the kept selection answer both; they wait to be played on that player.

### The length of a menu clip and the fades of its music

Since 2.8.0, a menu that moves, with a music or a video behind it, has a **Menu length** in the **Menu**
section of its properties, and a music has a **Fade-in** and a **Fade-out** (experimental, never tried on
a player). A still menu has no fade, and a length only when [something follows it](#the-end-of-a-menu); a pop-up
menu has neither.

* **Menu length**: **Automatic (≥ 5 min)**, the lengths that this page describes, or from 5 to
  3600 seconds (`--menu-length` of [the command line](07-command-line.md) also takes 1 to 4). The clip
  lasts exactly that long: the music is repeated and cut there, and so is the video behind the menu. A
  shorter clip makes the player start the menu again, with its moment of black, more often.
* **Fades**: 0 to 60 seconds, 0 for none. They apply **once to the whole clip**, the fade-in at its start
  and the fade-out at its end, not at each repeat of the music. With an automatic length, the fade-out ends
  where the last play of the music ends.
* In the [project file](../reference/project-file.md#menu), `clip_duration_ms` of the menu, and
  `fade_in_ms` and `fade_out_ms` of its music. Replacing the music keeps its fades, removing it drops them.

### The end of a menu

> [!WARNING]
> **Experimental, never tried on a player** (the versions after 2.11.0).

**At the end of its duration**, in the **Menu** section of the properties of a menu of the disc, says what the
player does once the menu has been shown for its length: stop the playback, play a title, or show another menu.
Without it, a still menu stays and a menu that moves starts over, and the disc is written exactly as before.

* **The length** is **Menu length** (`clip_duration_ms`). A still menu has one only with an end: 60 seconds when
  none is chosen. A menu that moves with an **Automatic** length ends after its clip, at least five minutes.
* **A menu that moves** is played once and its movie object then goes to the destination. Music is repeated and
  cut to the length as usual.
* **A still menu** is a clip of a few pictures held for a finite time: the PlayItem says `still_mode` 1 and a
  `still_time` of the length less the second of the clip, in whole seconds (at least 1, so that a length of one
  second, which `--menu-length` takes, holds two). Its object waits there, then goes on.
* **The countdown** runs while the viewer moves from button to button, and starts again each time the menu is
  shown.
* **Keys**: the PlayList and the PlayItem of such a menu prohibit the next chapter, fast forward and the title,
  chapter and time searches, which would reach the end at once. `bdmvkit` has no name for the "still off"
  operation of the remote: a player may end a still menu early, for instance on **Play**.
* **Stop playback** is the end of the menu's object: BDStyler adds a `Break` after it (`bdmv/menu_end.py`), so
  that it does not run into anything else.
* **Titles played in a row and resume**: an end that plays a title or a chapter clears the list of **Play all**
  first; an end to another menu keeps it. A movie that starts forgets where **Resume playback** would go.
* A menu set to show itself has no end: it stays, or starts over.
* `--menu-length` of [the command line](07-command-line.md) sets the length of a menu that has an end, but no
  option sets the end itself: it is chosen in the application, or in the project file.

## A video behind a menu

> [!WARNING]
> **Experimental, never tried on a player** (since 2.8.0). BDStyler reads such clips back by software, no
> set-top player has shown one. Try such a disc on yours, on a rewritable disc if you can, before you burn
> several discs.

The **Background** of a menu can be a **Looping video**: the video is chosen in the **Video** field, and fitted
as the **Scaling** says (**Fill (crop)**, **Fit inside** or **Stretch**). The color of the background shows
around a video that does not cover the menu, and through its transparent parts. A pop-up menu cannot have one:
the movie is behind it.

* **The file**: the dialog offers MKV, MP4, MOV, AVI, M2TS, MTS, TS, M4V and WMV; with **All files**, other
  files that hold their pictures themselves are read too (MPEG and VOB, FLV, OGG, WebM, animated GIF). A
  playlist or a manifest is refused, as for a music. Its **sound is never used**: the only sound of the menu
  is its **Music**, and a menu without music is silent. The video is measured when it is chosen
  (`video_duration_ms` of the project file).
* **What the clip holds**: the video from its first picture, deinterlaced where it is interlaced, fitted into
  the frame of the disc at its frame rate, over the background color; over it, the texts, images and shapes of
  the menu, and the pictures of the videos in its buttons, as one transparent picture; the buttons, as in any
  menu; and the music.
* **How long**, with an automatic length: at least five minutes, and at least as long as the video, up to ten
  minutes. A video alone is repeated a whole number of times (a video of 30 seconds, ten times, for five
  minutes; one of four minutes, twice, for eight); one longer than ten minutes is cut at ten. With a music,
  the music is played whole as many times as it takes, the video looping under it and cut where it ends. A
  chosen **Menu length** cuts both there.
* **Encoding**: BDStyler makes these clips with ffmpeg itself (`bdmvkit` would not lay the menu over a
  video), for 1080 and 720p discs, at constant quality and at most 10 Mbit/s (8 Mbit/s on an AVCHD disc).
  It takes a few minutes for each menu, shown in the progress of the compilation, which can be canceled. A
  video shorter than the clip is first made into a clean copy of one play of it, which then loops exactly.
* **Room**: it is counted at the peak rate: at most about 445 MB for a clip of five minutes with a music, 437 MB
  without one (364 and 356 MB on an AVCHD disc), about 860 and 840 MB for ten. The **Background** section of the
  properties says it (**Menu clip: …, at most about … on the disc.**), and **Fitted to the disc** counts it.
* **Chapter menus** made from a menu with a video have it too: each page has its own clip of it
  ([above](#chapter-menus-made-from-the-chapters-of-a-title)).
* **In the editor** and in the simulation, the first picture of the video stands for it. A file that is gone
  stops the compilation; no file chosen is a warning, and the background color is used
  ([checks](../reference/checks.md#menus)).

## Pop-up menus

> [!WARNING]
> Pop-up menus are **experimental**: read back by software (BDStyler's judges, VLC), and **tried on one
> player** ([Compatibility](10-compatibility-and-limits.md#on-a-set-top-player)). Try such a disc on yours, on
> a rewritable disc if you can, before you burn several discs.

The **pop-up menu** of a title (since 2.4.0) is shown over the movie when the **Pop-up** key of the remote is
pressed, and the movie goes on behind it. The user guide tells how to
[create one](../user-guide/en/05-videos-and-titles.md#pop-up-menu) and how to
[change it](../user-guide/en/06-menus.md#the-pop-up-menu-of-a-title);
[How a disc is built](01-how-a-disc-is-built.md#pop-up-menus-experimental) tells where it is on the disc. In
the project file it is a menu like the others, kept in its title
([`popup`](../reference/project-file.md#title)). This is what sets it apart:

* **Behind it is the movie.** Its texts, images and shapes are flattened into one picture, as those of any
  menu, but a transparent one: the movie shows wherever nothing is drawn, and through what is translucent.
  The **Background** and the **Music** of the menu are not used; a project file edited by hand can hold them,
  and the checks then say that they are ignored.
* **Everything is a button for the player.** An IG stream holds nothing else, and the format does not let two
  buttons that are shown together overlap. So the buttons of the menu may not overlap (the checks stop on
  it); what lies around them is cut into parts that never go under a button, each one a button with a single
  picture, without a command, and that no arrow reaches; and the pictures of a real button hold what the menu
  shows behind it. All together, the buttons and the parts are **255 at most**: with more, the compilation
  stops before anything is encoded, and says to bring the elements closer or to remove some. No picture is
  less than 8 pixels wide or high, the least that the authoring tools of the format accept: a place
  narrower than that (between two buttons that nearly touch, beside those of two rows that are close and
  not aligned, between a button and the edge of the picture) is left empty, and the movie shows through it.
  The checks warn about it when something is drawn there, and about a button that small, which is written
  as it is.
* **One palette of 254 colors for everything**, the texts, images and shapes included, where those of an
  ordinary menu are in the full colors of its background. A photo, a gradient or a blurred shadow shares
  these entries with the buttons ([The palette of the buttons](#the-palette-of-the-buttons)).
* **Its buttons take pictures and shapes** like those of any menu ([The picture of a
  button](#the-picture-of-a-button), [The shape of a button](#the-shape-of-a-button)): where both the picture
  and the fill of a button let through, what the menu shows behind it is seen. Photographs share the one
  palette of the menu, so they may band. **No player has shown them.**
* **No video thumbnail**: a picture of a video is burned in the background of a menu, which a pop-up menu
  does not have. A button that asks for one shows the play sign, and the checks say so.
* **Its size is that of the pictures of the disc**, 1920 × 1080 or 1280 × 720. A video that is encoded has
  that size; one that is **copied** in another one (1440 × 1080) keeps its own, and the checks warn: users of
  other programs tell of players that show no menu, or a distorted one, when it does not have the size of the
  video. No such disc of BDStyler was tried.
* **It stays until a button or the key closes it**: no time-out, one page. It always opens on its default
  button, and does not show which track is playing.

What its buttons do:

| Action | In a pop-up menu |
|---|---|
| **Close the menu** (no action) | the menu closes, the movie goes on |
| **Choose audio track**, **Choose subtitles** | the movie that is playing changes track at once and goes on; the disc remembers the choice, as it does for an ordinary menu |
| **Play from a chapter**, of the same title | the movie goes on from that chapter, without starting again; **Play a title** with the same title goes back to its first picture |
| **Play a title**, **Play from a chapter** of another title, **Go to a menu** | leaves the movie, as from any menu |
| **Play titles in a row** | plays its list from its first title, which starts again if it is the one playing |

* **Every button closes the menu**, whatever it does. A list of actions is cut to one jump, as elsewhere.
* A track number that the title does not have is a warning, and the button leaves the sound, or the
  subtitles, as they are. The chapters are those of any action: one beyond the last stops the compilation.
* A button that chooses a sound and says nothing of the subtitles leaves them as they are, and another title
  that it starts shows its own. In an ordinary menu, the same button turns them off on some players, and the
  checks say so.
* **Resume playback** is not offered there (the checks stop on one): the movie is playing. A button of a
  pop-up menu that goes to a menu leaves the movie for [Resume](#resume-playback-experimental) to go back to.
* No button, no **At the end** and no **When the disc starts** can lead to a pop-up menu: the key alone opens
  it.

**The standard menu**, which **Create the pop-up menu** makes, is a dark, translucent bar at the bottom of
the picture, inside the part that every television shows. Its rows hold the sound tracks (when the title has
two or more), the subtitles (“None” first, when it has any), the chapters (when it has two or more, 60 at
most), the other videos of the disc (a button per video, by its name, cut where it is too long), then **Main
menu**, when the disc has one, **From the start** and **Close**:

* a button has the name of the language of its track, written in that language, or in the one of the interface
  when that language is not written in the Latin alphabet; two tracks of the same language are told apart by
  the channels that the sound has on the disc (`5.1`, `2.0`), by “(forced)”, or by a number;
* only the tracks that the disc will hold have a button, by their numbers in the **Disc** column;
* a long row goes on with a second line. The picture has room for 12 lines, and the format for 115 buttons on
  them: a title that would need more has no button for its last chapters or videos (the longer of the two
  rows gives first), then for the last tracks of its longest row. The keys of the remote still go through all
  of the chapters and tracks;
* the arrows go along a row, and up and down to the nearest button of the next line, from the first line to
  the last one too: **Main menu** is one key away from the button that is selected first;
* the button selected has the color that the default button of the main menu takes when it is selected, or
  blue if that color would be lost on the bar; it follows the
  [color schemes](../user-guide/en/06-menus.md#colors-of-the-whole-project), and the bar stays dark.

It is made from the title and the disc as they are at that moment, and **follows them as long as nothing in it
is changed but its colors, and the outline and shadow of its labels**: tracks checked, unchecked or moved,
chapters added, another video file, or another video of the disc added, removed or renamed, make it again,
with the colors, outline and shadow that it has (in the language in which it was made, after a change of the
disc format too). A menu changed otherwise stays as it is, and an
update of the chapter menu does not touch it; **Make the pop-up menu again** starts from the title once more,
and forgets what was changed by hand.

**Room**: the clip of a standard menu takes from about 60 kB (7 buttons) to 500 kB (76 buttons), once for each
PlayList of the movie that needs its own, which is nearly every pair of a sound and a subtitle track. The size
gauge counts it from above, a byte for each pixel, since the menu is not drawn yet: 27 MB for a title with two
sounds and three subtitle tracks, 120 MB with four and eight (7 MB in fact), and nearly 1 GB with eight and
twenty-five (100 MB in fact), which a video [**Fitted to the disc**](02-video-and-audio.md#fitted-to-the-disc)
gives up.

## Main menu, First Play and Top Menu

* **Set as main menu** (on a right-click on a menu in the left pane) makes a menu the main menu of the
  project (`top_menu_id`): the first one on the disc (unless a title starts the disc, below), the one that
  **Top Menu** shows, and the one that **(main menu)** means.
* **When the disc starts** (`first_play`) is what the disc does when it is put in: it shows the main menu
  (the default), plays a title, or goes to another menu.
  * On a computer, the **Play when the disc starts** box of a title, in the **Playback** section of its
    **Title** tab, makes it the start of the disc, before any menu
    ([Videos and titles](../user-guide/en/05-videos-and-titles.md#playback); the command is also in the
    right-click menu of the title). A project made from the **Direct play** template has such a start.
    Unticking the box gives the start back to the main menu, and only when the title has it: a start on
    another title or on a menu stays.
  * The title that starts the disc goes on to its **At the end** (the main menu, by default), as after a
    button. BDStyler locks no key of the remote during it, so a player may let the viewer skip it.
  * The title that starts the disc says **starts the disc** in the left pane, and so does a menu that
    starts it, if it is not the main menu. The **Info** page of the **File** view says in words what
    starts the disc, in its **When the disc starts** row.
  * The **Disc** tab on Android offers the main menu, any menu or any title. The project file takes any
    action, a chapter of a title included, and the box of that title then shows ticked
    ([Files and settings](06-files-and-settings.md#what-the-disc-does-when-it-is-put-in)).
  * Deleting the title or the menu that starts the disc gives the start back to the main menu, and
    **Undo** brings both back (on Android too).
* A disc without any menu must start on a movie: with the start left on the main menu, the checks stop on
  "there is no menu to go to". On a computer, keep a menu, or tick **Play when the disc starts** on a
  movie and give every title an **At the end** that goes to no menu (**Stop playback**, or another
  title). On such a disc, **Top Menu** plays the first movie.

Next: [Templates](05-templates.md).
