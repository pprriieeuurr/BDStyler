# 4. Menus in depth

## What a menu becomes on the disc

A menu is a title of the disc ([How a disc is built](01-how-a-disc-is-built.md#titles)): a clip that holds
a picture on screen, and an **Interactive Graphics** (IG) stream with its buttons, on one page. The menu
stays on screen until a button is pressed: it has no time-out.

When the disc is written, each menu is drawn at 1920 × 1080 (1280 × 720 on a 720p disc, the size of the
video format of the disc) by the painters of the editor itself:

* **one background picture**: the **Background** (**Solid color**, or a **Still image** with its
  **Scaling**: **Fill (crop)**, **Fit inside** or **Stretch**), with every visible element that is not a
  button — texts, images, shapes — flattened on it in stacking order. It becomes the video of the clip,
  in full color;
* **three pictures for each visible button**, of its exact size: **Normal**, **Selected** (the button
  that the arrows of the remote have reached) and **Activated** (shown for a moment when **OK** is
  pressed; how long depends on the player, and the simulation shows it for a quarter of a second). They
  go into the IG stream.

So only the buttons change on screen. A text, an image or a shape placed over a button belongs to the
background: it stays the same whatever the state of the button. Put into the button itself (its **Text**,
its fills, its borders, its picture) what must change when it is selected.

Other things to know:

* a menu has **the size of the video format of the disc**: 1920 × 1080 on a 1080 disc, 1280 × 720 on a
  720p disc (experimental, tried in part on one player at 50 fps, the checklist not run; see
  [720p discs](02-video-and-audio.md#720p-discs-experimental)). The **Resolution** of the properties is
  shown but cannot be edited; a menu of the other size (an old project, or a disc whose format changed
  by hand) is refused by the checks until you convert it, see
  [A menu in the other format](#a-menu-in-the-other-format) below;
* a **Looping video** background is not burned yet: the background color is used instead, and the checks
  warn;
* a button whose **Visible** box is unticked is not burned; the arrows that led to it do nothing;
* the **Video thumbnail** of a button shows a picture of the video (since 2.2.0, **experimental**, not tried on
  a player yet; see [The video thumbnail of a button](#the-video-thumbnail-of-a-button) below), and the
  play sign where the picture cannot be had;
* the text is antialiased in gray, never with ClearType (whose colored edges are made for a computer
  screen), on every system.

## The effects of the elements

A text can have an **Outline** and a **Shadow**, an image an **Opacity**, a shape a **Rotation** by any
angle, a **Gradient** and a **Shadow** ([Menus](../user-guide/en/06-menus.md#texts) in the user guide; the
fields are in [The project file](../reference/project-file.md#elements)). All of them are **flattened into
the background picture** with the element that has them:

* they are in **full color**: a blurred shadow or a gradient uses as many colors as it needs, and none of
  the [254 entries](#the-palette-of-the-buttons) of the buttons;
* they **never change on screen**: like the element, they are the same whatever button is selected;
* **the buttons have none**. For a shadow under a button, put a shape with a shadow under it: it belongs to
  the background, and stays when the button changes state.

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

The background picture is then encoded as video like any other. **One player has shown a menu with
some of these effects, and nobody has looked at them closely**: how a set-top player shows a soft
shadow or a gradient once encoded is what test A4 of [QUALIFICATION.md](../QUALIFICATION.md) looks
at.

## A menu in the other format

Choosing the **Video format** of the disc in the **Compile disc** dialog converts **every menu** of the
project in the same step, so that **Ctrl+Z** brings back the old format, the old frame rate and the old
menus together. The same conversion is offered for one menu: when its size is not the one of the disc, the
properties of the menu show the size in red with the sentence of the check and a **Convert to the disc
format** button. The Android editor does the same (`set_disc` with a new `video_format`; `set_menu` with
a `resolution` converts only to the size of the disc and refuses another one).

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
4. **the text**, over everything.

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
it has been tried on a player yet.

**Where it goes.** The picture takes the top 62 % of the content of the button, inside its padding (8 pixels, more
for a border wider than 4 pixels, taken from the widest of the three states so that the picture does not move
when the selection does); the label has what is left under it, 4 pixels further down. A button of 480 × 90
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
slightly closer one that is offset. On a tie, the first button of the list wins. A side without any button
stays empty: no wrap-around from the last button to the first, which you can add by hand.

When the menu opens, the **Default button** is selected (the first button if none is chosen, or if the
chosen one is hidden). In a menu with music, the button chosen last stays selected when the music starts
again ([How a disc is built](01-how-a-disc-is-built.md#commands)).

The checks warn about a button that no arrow can reach from the default button, an arrow that leads back
to its own button and a hidden button, and stop on an arrow that leads to a button that no longer exists.

## Actions

| Action | On the disc |
|---|---|
| **No action** | the button does nothing; the menu stays |
| **Play a title** | plays the movie from its start |
| **Play from a chapter** | plays the movie from that chapter (chapter 1 is its start); each chapter that a button asks for gets a movie object of its own |
| **Go to a menu** | shows that menu; **(main menu)** is the menu that is the main one when the disc is compiled |
| **Choose audio track** | sets the sound track of that number, and the disc remembers it |
| **Choose subtitles** | shows the subtitle track of that number, or none (**Off**), and the disc remembers it |

* The track choices are made first, then the **one jump** of the button. Only the first **Play** or **Go
  to** of its list is kept; the checks say so if there are more.
* A track number that a movie does not have is a warning: that movie keeps its own setting. The numbers
  are those of the **On disc** column, title by title.
* An action whose title or menu was deleted, a chapter beyond those of the title, or an audio choice
  without a number stops the compilation, with the button named.
* **At the end** of a title and **When the disc starts** (the First Play) are jumps too. A track setting
  alone there goes nowhere: it is ignored, with a warning.

The [simulation](../user-guide/en/08-trying-the-disc.md) runs these rules — the remembered tracks
included — without a picture: what it shows is what the disc asks of a player. What a given player makes
of it is not simulated.

## Chapter menus made from the chapters of a title

> [!WARNING]
> **Not tried on a player yet.** The pages are menus like any other, and the disc that holds them is read back
> by independent software, but no generated page has been played on a set-top player. The qualification disc
> that does it (`--chapter-menus`, checklist U of [QUALIFICATION.md](../QUALIFICATION.md)) waits for one.

**Generate the chapter menu…** (the button under the chapters of the **Title** tab, the right-click menu of
the title and the **Titles** menu of the menu bar; on Android, the **Titles** tab) makes the pages of the menu
that lists the chapters of a title, in one undo step. Nothing is computed by the disc: each page is an ordinary
menu, one interactive page in a clip of its own, and the disc has no command that the other menus do not have.
The title needs its video and at least two chapters, and the project needs a menu to go back to. The
reference lists what is refused and says why ([Commands](../reference/commands.md)).

* **The grid.** Each page holds a grid of chapter buttons: 3 columns by 2 rows to start from, from 1 to 5
  columns and from 1 to 4 rows. The chapters fill the pages in order and the last page may be less full.
  Under the grid a row has **Previous** (from the second page), **Back** and **Next** (until the last
  page); the pages lead to each other and nowhere else, whatever the grid is. A page therefore holds the cells of
  the grid (the chapters, and **From the start** where there is one) plus one to three buttons of navigation.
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
  menu with music lasts at least five minutes ([Music](#music)), about 300 MB of picture alone at the rate that
  the disc counts, which would be written again for each page. The colors of a page are ordinary colors of the project: the **Color palette** lists
  them with those of the other menus, replacing a color changes them too, and the variants of a template give
  them their colors as they do to the menu the pages were copied from (tried on the movie template).
* **The pictures of the video on the buttons** are an experiment of the dialog, off to start from, which
  needs the video thumbnails of [the video thumbnail of a button](#the-video-thumbnail-of-a-button) and shares all their
  limits, none of them tried on a player. The phone makes none.
* **Nothing leads to the first page** until you add it: a **Go to a menu** button toward it is still to be placed
  on the menu you want, and the dialog says so, then the status bar names the page to aim at. The pages go after
  the last menu of the project, never first, so that they cannot become the main menu.
* **The name of a page** is “Page *n* — *Title*” (“Seite”, “Página”, “Pagina” in the other languages of the
  interface), the number first: the cards of the panel on the left, the tabs and the choice of a menu cut a long
  name at its end, and names that began with the title would read the same. An update never renames a page.

**The mark of a page** is one field of the menu, `chapter_pages` (the title and the grid, schema 9: see
[the project file](../reference/project-file.md#chapter-pages)). The buttons carry none: a button is generated when it
does what a generated button does, that is when its only action plays a chapter of the title, plays the title, or
goes to a menu. A button that you make yourself with one of these actions on such a page counts as generated, and one
with another action (or with two) is yours. A copy of a page (**Duplicate menu**) does not carry the mark: an update
leaves it alone.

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
  `menu.chapters_stale` does not judge them. Delete the pages as you delete any menu.
* **Removing chapters can leave a page with no button** if you also took the buttons away by hand: the
  check `menu.no_buttons` says it. When the last chapters of a page are removed, the page is taken away.
* **A page that you deleted by hand is made again.** The ordinary command that deletes a menu leaves the buttons
  that led to it aimed at nothing (`action.target_missing`), and the check says that the pages are out of date
  (the chapters of the page have no button). The update reads such a button by its place, since the page it
  led to is gone: at the left of the page it is the link to the page before, at the right the link to the page
  after, and a button in the middle is the button that goes back (its target is not the update's to change). A button
  of yours with such a target, at the left or the right of a page, is therefore taken for a link as well (and taken
  away on the first or the last page, where there is no page to go to).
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

## Music

> [!WARNING]
> Menu music is **experimental**: heard on a set-top player, but not yet confirmed in every case. Check it
> on your player before you burn several discs.

* **The file**: a sound file (the dialog offers MP3, M4A, AAC, FLAC, OGG, Opus, WAV, WMA, AC-3 and MKA), or
  a video that has sound (MP4, MKV, AVI, MPEG, FLV). Its first audio track is encoded as AC-3 stereo. Since
  2.1.0, a file that names other files (a playlist, a DASH or HLS manifest) is refused, as is a music in an
  unusual format, which is to be converted to FLAC or MP3.
* **The clip**: the background picture held for the whole length, with the music played several times in
  a row, so that the clip lasts **at least five minutes** (a 32-second music is played ten times). The
  length of each music is measured before anything is encoded.
* **When the clip ends**, the menu plays it again from its start. A player shows a moment of black when it
  starts a clip again: the longer the clip, the rarer that moment.
* **The button chosen stays chosen** when the clip starts again (1.0.0;
  [How a disc is built](01-how-a-disc-is-built.md#commands)).
* **Encoding**: the clip of such a menu is encoded while the disc folder is written, without its own
  progress: about a quarter of its length (75 seconds for 5 minutes on the development machine).
* **Room**: a menu with music takes its picture (about 8 Mbit/s are counted) and its sound for the whole
  length of its clip, which **Fitted to the disc** counts.

What was seen on the LG BD350: the music played, with a moment of black and a selection that went back to
the default button each time it started again (test H2 of [QUALIFICATION.md](../QUALIFICATION.md)). The
clip of five minutes and the kept selection answer both; they wait to be played on that player.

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
