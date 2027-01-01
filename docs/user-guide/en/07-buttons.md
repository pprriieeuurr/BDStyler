# 7. Buttons

A button is what makes a menu interactive: the viewer highlights it with the arrows of the remote
control and activates it with **OK**. Each button has a **look** (in three states), one or more
**actions**, and **neighbors** (which button each arrow goes to).

Add one with **Button**, in the toolbar (or **B**). Its properties fill the right pane: its label and its
actions on the **Properties** tab, its looks on the **Style** tab, the arrows on the **Navigation** tab.

## The label and the font

* **Label** (**Properties** tab): the text written on the button, such as "Play" or "Chapter 3".
* **Font**, **Size**, **Bold**, **Italic** (**Style** tab): as for a text.

### The outline and the shadow of the label

The **Text outline** and **Text shadow** sections of the **Style** tab, under the font, keep a label readable
over a photo or a video behind the menu. They are set as those of a text ([Texts](06-menus.md#texts),
[Shadows](06-menus.md#shadows)) and are the same in the three states. The letters keep their size, their place
and their lines.

* They are part of the three pictures of the button: what would go beyond the button (its box, with the plate
  of a [text apart from the picture](#text-apart-from-the-picture)) is cut. Give the button some room around
  its letters for a wide outline or a far shadow.
* Their colors are among the 254 that the buttons of a menu share: a soft shadow adds shades.
* New buttons, the templates and the ready-made pop-up menus have none until you turn them on; a generated
  chapter menu takes those of the button that it is styled from. A pop-up menu that BDStyler makes again by
  itself keeps yours; **Make the pop-up menu again** starts without them.
* The **Android** application edits them too. **Not tried on a set-top player.**

## The look, in three states

A button is drawn three times, because the viewer must see where the highlight is:

* **Normal**: the button when it is not highlighted;
* **Selected**: the button highlighted by the arrows;
* **Activated**: the button at the moment **OK** is pressed, before its action happens.

The **Appearance (3 states)** section of the **Style** tab has a tab for each state, with:

* **Background**: the color inside the button (fully transparent for a text-only button);
* **Border** and **Thickness**: the frame around it;
* **Text**: the color of the label.

**Corner radius** rounds the corners of a rectangle or a speech bubble, for all three states (see
[The shape of a button](#the-shape-of-a-button)). To see every button of the menu in a state, use **View**, at
the bottom of the window: **Normal state**, **Selected state** or **Activated state**.

To give several buttons the same font and look at once, select them all
([the style of several items](06-menus.md#the-style-of-several-items-at-once)).

> [!TIP]
> Make the **Selected** state stand out clearly: a different background color, or a thick border. On a
> television seen from a sofa, a subtle change goes unnoticed.

## The shape of a button

**Shape** (since 2.3.0), at the top of the **Appearance (3 states)** section of the **Style** tab, gives a
button one of the fifteen [shapes of the decorations](06-menus.md#shapes): rectangle (the default, as before),
ellipse, triangle, diamond, star, heart, arrow, speech bubble and the others. A button has **one shape for its
three states**: what changes from state to state is its colors, its border and its picture. Each choice is one
step for **Ctrl+Z**.

* The **background**, the **border** and a [picture](#pictures-on-a-button) follow the outline, and the
  picture is cut to it. A [video thumbnail](#video-thumbnails) is placed inside the shape, where it can be
  much smaller than in a rectangle, above all in a narrow shape such as a triangle or a cross: make the
  button bigger to see it.
* The **label** keeps the width it has in a rectangle and is placed where the shape leaves the most room. In
  a shape that narrows, such as a triangle, a diamond or a star, a long label runs past the outline onto the
  menu: make the button bigger, or the letters smaller.
* **Corner radius** rounds the corners of a **rectangle** and of a **speech bubble** only; it is dimmed for
  the other shapes.
* For the disc a button stays its whole **box**, the rectangle that holds it: keep the boxes of two buttons
  apart, even when their shapes do not touch. When its [text is apart from the picture](#text-apart-from-the-picture),
  that box holds both.
* The **Android** application shows a shape chosen on the computer, and keeps it, but cannot choose one.

Shapes on the buttons are **not tried on a player yet**.

## Pictures on a button

Instead of a plain color, a button can show a picture: an illustration, a photograph, an icon. It is
chosen in the **Appearance (3 states)** section of the **Style** tab, with the same file types as a still
image of the menu (PNG, JPEG, BMP, GIF, WebP or TIFF). A button with no picture shows its plain color, as
before.

* **Image for the three states** (above the tabs of the states): one picture for the button, in its three
  states. **…** chooses the file, **×** takes it off, and the field also accepts a path typed or pasted.
  Below it, **Scaling** says how the picture fills the button: **Fill (crop)** (the default) covers it and
  cuts what overflows, **Fit inside** shows the whole picture and leaves the background around it, and
  **Stretch** gives it the shape of the button.
* **Image**, at the bottom of each tab of the states (**Normal**, **Selected**, **Activated**): a picture for
  that state alone, which that state shows **instead of** the one for the three states. Left empty, the
  state shows the picture of the three states, or none if there is none.

Each choice, change or removal is one step for **Ctrl+Z**. The picture is shown in the editor at once,
in the state chosen with **View** at the bottom of the window.

How it is drawn, from back to front: the **Background** color of the state, the picture, the **Border**,
then the **label**. So:

* the picture fills the whole button, the border included, and is cut to the outline of the button (its
  rounded corners, for a rectangle);
* the **Background** is the plate behind the picture: it shows where the picture is transparent, and
  through it where it is translucent. For a picture that should stand alone, make the background fully
  transparent;
* the **label** stays over the picture. Leave it empty for an illustration that carries its own text, or
  pick a **Text** color that reads on the picture;
* with one picture for the three states, what tells the states apart is what is drawn over it: a
  translucent **Background**, a thick **Border** in a clear color on **Selected**, the color of the text.
  Or give the **Selected** state a picture of its own.

> [!WARNING]
> A picture that is not there when the disc is made (moved, deleted) or that cannot be read leaves the
> plain box in that state: the background, the border and the label, with no mark on it. The **Compile
> disc** dialog warns about it, naming the menu, the button and the file, before anything is encoded, and
> the disc is still made. In the editor the plain box shows at once.

> [!NOTE]
> The buttons of a menu share **254 colors** in all. A picture made of a few flat colors keeps them; a
> photograph is reduced to the colors left, so it can show **bands** where it fades, and many buttons with
> many photographs make the reduction coarser for all of them. A picture is also reduced to the size of the
> button, so a very large photograph weighs no more on the disc than a small one. Pictures on the buttons
> are **not tried on a player yet**: make a rewritable disc or a folder first
> ([Making the disc](09-making-the-disc.md)), and try it on your player.

[How the picture is drawn and written to the disc](../../advanced-guide/04-menus-in-depth.md#the-picture-of-a-button).

## What a button does: its actions

The **Actions on activation** section of the **Properties** tab lists what happens when the viewer presses
**OK**. The **+** button (**Add an action**) adds one; for each action, choose its kind:

| Action | Does | Settings |
|---|---|---|
| **No action** | nothing | |
| **Play a title** | plays a title from its beginning | **Title** |
| **Play titles in a row** | plays several titles, one after the other ([below](#playing-titles-in-a-row)) | **Titles played in a row** |
| **Go to a menu** | shows a menu | **Menu**; **(main menu)** follows the main menu even if you change it later |
| **Play from a chapter** | plays a title from one of its chapters | **Title**, **Chapter** |
| **Resume playback** (experimental) | goes back to the video that was left, where it was ([below](#the-resume-button-experimental)) | none |
| **Choose audio track** | switches the soundtrack | **Choose by**: its number on the disc, or its [language](#choosing-by-language) |
| **Choose subtitles** | shows a subtitle track, or none | **Choose by**: its number (or **Off**), or its [language](#choosing-by-language) |

A button can combine actions: **Choose audio track 2**, then **Choose subtitles 1**, then **Play a
title**: the viewer gets the film in the second language with the first subtitles. The order of the list
does not matter for the settings, but:

* a button makes **one jump**: only the first **Play**, **Go to** or **Resume playback** is kept, and the
  checks say so if there are more;
* the track numbers are those of the **Disc** column of the [Title tab](05-videos-and-titles.md#audio-tracks).

**Move up**, **Move down** and **Delete action** reorder and remove actions. BDStyler sums the actions
of a button up in one sentence, such as "Choose audio track 2 then Play title "Film"".

### Playing titles in a row

New in 2.11.0. One button can play several titles one after the other, without coming back to the menu in
between: the episodes of an evening, or the moments of a wedding.

1. Select the button. In **Actions on activation**, click **+**, and choose **Play titles in a row** in
   **Action**.
2. The list **Titles played in a row** shows every title of the project, each with a box to tick. A new action
   has them all ticked, in the order of the project; the ticked ones are numbered in the order they will play.
3. Untick the titles that you do not want. To change the order, use the arrows **Move title up** and
   **Move title down**.

On the disc:

* the first title of the row starts at once, and each title is followed by the next one;
* after the last one, the disc does what that title says in **At the end** (usually, back to the menu). The
  **At the end** of the titles before it is not followed during the row;
* a title started by its own button still follows its own **At the end**: choose the menu there if "episode 3"
  alone must not go on with episode 4;
* the sound and subtitle choices of the same button apply to every title of the row;
* in the [pop-up menu](05-videos-and-titles.md#pop-up-menu), a button that stays in the title playing (a chapter,
  or its beginning) keeps the row going; a button that starts another video ends it.

Only a button can start a row (not the end of a title, nor the start of the disc). A row holds at least one
title, and each title only once. **Not tried on a set-top player.**

The templates **Series**, **Wedding**, **Travel** and **Baby** use it: each title goes back to the menu at its
end, and a **Play all** button (**The whole trip** in Travel) plays them in a row. A project made from one of
these templates before 2.11.0 keeps its titles chained one to the next by **At the end**: to change it, choose
the menu in each **At the end** and give the button this action.

### The language you choose is remembered

When a button chooses an audio track or subtitles, the disc remembers it: **every title started
afterwards** plays that track, if it has one (of that number, or in that language). A title without it plays
its first audio track, and its own subtitles **At start**. This is how a "Languages" menu works: the viewer
chooses once, and the whole disc follows.

> [!NOTE]
> With **Track number**, the disc remembers a **number**, not a language. If "track 2" is English in one title
> and a commentary in another, the viewer gets the commentary there. Give the same order to the tracks of
> every title, or [choose by language](#choosing-by-language).

### Choosing by language

New in 2.11.0. On a button of a disc menu, **Choose audio track** and **Choose subtitles** have a **Choose
by** setting:

* **Track number** (the default): the track with that number in the **Disc** column, as above;
* **Language**: the **Language** list offers the languages of the audio tracks, or subtitles, that your titles
  put on the disc, each written in itself ("Français", "English", "Deutsch"; a language written with another
  alphabet is named in the language of the window). **Choose by** is dimmed when no track has a known
  language.

Each title then plays its **first** track in that language, wherever it is in the list: when a title has
several, such as a soundtrack and a commentary, check their order. A title with no track in that language
plays its first audio track, or keeps its own subtitles **At start**. The checks of the **Compile disc**
dialog name such titles (except slideshows, and titles with no sound or no subtitles at all) and those with
several tracks in the language; if the first of several subtitle tracks is forced and a full one follows it,
they tell you to move the full one above it, with the arrows of the **Subtitles** section of the **Title** tab.
The choice lasts until another button chooses a number, **Off** or another language. **Not tried on a set-top
player.**

### The Resume button (experimental)

New in 2.11.0, **experimental: never tried on a set-top player**. **Resume playback** brings the viewer back
to the video that they left to go to the menus: put it on a button of the main menu, for instance.

* A video is "left" when the viewer presses **Top Menu** while it plays, or a button of its pop-up menu that
  goes to a menu. Moving through the menus, or pressing **Top Menu** again, does not change that.
* The button takes the video up where it was (a player may start again at a nearby picture), with the sound
  and subtitles it had. If it was part of a row of titles, the row goes on.
* Only the last video left is remembered: starting another one replaces it. With no video to resume (when the
  disc has just started, or after the video has ended), the button does nothing.
* A sound track or subtitles that the viewer chooses in the menus in the meantime are for the videos started
  afterwards: the resumed video keeps its own.
* Only the buttons of the disc menus have this action: not those of a pop-up menu. Do not make it the default
  button of the first menu, since there is nothing to resume when the disc starts.

### In the pop-up menu of a title

The buttons of a [pop-up menu](05-videos-and-titles.md#pop-up-menu) have the same actions, with a few
differences:

* **Every button closes the menu.** A button without an action does only that: **Close the menu** stands where
  the other menus say **No action**.
* **Choose audio track** and **Choose subtitles** act at once on the film, which goes on. The tracks are those
  of the title, in a list that gives their numbers and their languages (there is no choice by language here).
  The choice is remembered for the titles started afterwards, as above. If the title no longer has that track,
  the button leaves the sound or the subtitles as they are, and the checks say so.
* **Play from a chapter** of the same title goes there without starting the film again. The chapters are in a
  list too, with their names and their times. **Play a title** of the same title goes back to its beginning,
  without leaving the film either (**From the start** in the ready-made menu).
* **Go to a menu**, and **Play a title** or **Play from a chapter** when it is another title, leave the film,
  as the buttons of any menu do. **Play titles in a row** starts its row from the first title.
* **Resume playback** is not offered: the film is still playing under the menu.
* **No picture of a video.** A [video thumbnail](#video-thumbnails) is burned into the background of a menu,
  and a pop-up menu has no background: its buttons have no **Video thumbnail** section. A button that already
  has a thumbnail (copied from another menu, for instance) shows the play sign, on the disc too, and the
  checks say so; choose **(none — text only)** under **Source title** to take it off. A
  [picture](#pictures-on-a-button) and a [shape](#the-shape-of-a-button) work as on any button.

## Moving between buttons: navigation

On a player, the arrows of the remote go from one button to the next. For each button and each arrow,
BDStyler records the button it leads to.

* **Compute the menu navigation**, on the **Navigation** tab of a button (or of the menu, with nothing
  selected), computes them all from the positions of the buttons: ↓ goes to the nearest button below, and
  so on. Run it again after you move buttons. In a grid of buttons, such as a page of chapters, ← and →
  also go from the end of a row to the start of the next, and from the last button back to the first;
  ← from the first chapter of a page goes to **Previous**, → from its last one to **Next**.
* To change one by hand, the **Navigation** tab of a button has a list for each direction (**Up**, **Down**,
  **Left**, **Right**); **(none)** means that this arrow does nothing.
* **Selected when the menu opens** makes this button the one highlighted when the menu appears (the
  **Default button** of the menu).

**View › Navigation links** draws arrows between the buttons, and **View › Button numbers** shows their
numbers, so that you can check the paths at a glance. A button shown too small to hold its number has none
until you zoom in. The best check is the [simulation](08-trying-the-disc.md): go everywhere with the arrows.

The checks of the **Compile disc** dialog warn you about a button that no arrow can reach.

## Video thumbnails

*Experimental, since 2.2.0: the picture is burned in the menu, and **no player has shown it yet**.*

The **Video thumbnail** section of the **Properties** tab reserves the top of a button for a picture of a
video: choose a **Source title** and a **Time**. The button then shows that picture where the play sign was,
as soon as BDStyler has taken it from the video (a moment, in the background; the sign shows meanwhile), in
the menu you edit and in the pictures of the menus in the side panel. A button that shows no video is
drawn as before.

* **Where it goes.** The picture takes the top 62 % of what is inside the button, and the label stays under it
  (unless the [text is apart from the picture](#text-apart-from-the-picture)). It **fills** its area and what
  overflows is cut, so a wide and low button shows a band of the video: make the button taller to see more of
  it. It follows the outline of the button (its rounded corners, for a rectangle).
* **The label** has what is left under the picture. When one line of its letters is higher than that, they are
  drawn smaller, as large as that room takes, so that a label of one line is not cut: the 40-pixel letters of a
  new button, which is 90 pixels high, are drawn at 22. The **Size** of the button stays as you set it, and the
  letters are drawn at it again when the button is tall enough or shows no video. Where the room under the
  picture holds less than about a line and a half of the letters, as in a new button, a label too long for one
  line shows its first line: shorten it, or widen the button. A button of another
  [shape](#the-shape-of-a-button) has the letters of a rectangle of its size, and its picture makes room for
  them.
* **The time** is that of a **picture of the video**, as for a chapter: 20 seconds in a video of 23.976 pictures a
  second is the picture that shows at 20.020 s. After the end of the video, the last picture is taken (the
  checks say so).
* **On the cards of the templates**, the frame is chosen when their title gets its video (a tenth of
  the way through, or a second after the start of their chapter), and follows their chapter if you move
  it, or takes the picture of what the card plays once you give it another chapter or video, unless you have
  chosen the frame yourself.
* **Choose on the picture…**, under the time, opens the picture of the source title. Move through it as in
  the [chapters](05-videos-and-titles.md#placing-chapters-on-the-picture) (slider, keys, **‹** and **›**),
  or type a time, then click **Choose this picture**. The choice is one step for **Ctrl+Z**. The button is
  dimmed, with the reason in its tooltip, until the button has a source title whose video has been analyzed.
* **When it is taken from the video.** For the editor, as soon as the menu is shown or the button changes (when
  you resize a button, BDStyler waits a moment after you let go). For the disc, when you click **Compile**
  ([Making the disc](09-making-the-disc.md#compiling)), before the menus are drawn.
* **When there is no picture.** A video that is missing, not analyzed yet, or that ffmpeg cannot read, or a
  button too small to hold a picture, keeps the **play sign**, in the editor and on the disc, and the checks
  and the log say why. A title that is an empty slot has no picture either.
* **On the disc** the picture is part of the **background** of the menu, and the area of the button is cut out
  of the button's three pictures so that the background shows through: the picture is **compressed** with the
  menu and its **colors are slightly off**, more with a video that carries no color tags. Over a
  [video behind the menu](06-menus.md#a-video-behind-a-menu), it is a still picture on top of the moving video.
  The **Android** application shows the sign in its editor and takes the pictures when it compiles.
  [The limits](../../advanced-guide/10-compatibility-and-limits.md) are listed in the advanced guide.

A still of your own is still possible: add it as an **Image** under the button.

### Text apart from the picture

Since 2.8.0, the name of a button that shows a video can stand **apart from its picture**, on a plate of its own,
and the picture takes the whole button. In the **Video thumbnail** section of the **Properties** tab, tick **Text
separate from the picture** (it is shown only for a button that shows a video), then choose where the plate goes:
**Below**, **Right**, **Left** or **Above**. The plate takes its room inside the button when there is enough;
otherwise it goes next to the picture, outside it.

* **Move or resize the text alone.** Click the button, then click its plate: the frame and the handles are now
  around the text. Drag it, drag a handle or use the arrow keys. **Esc** goes back to the button, and **Delete**
  does not remove the text on its own. Under **Text area**, **X**, **Y**, **↔** and **↕** give its place and size.
  Until the text is selected, dragging the plate moves the whole button.
* **Several buttons.** Select them: under **Text of the video buttons**, the four places and **Inside the
  button** apply to all of them.
* **Back inside.** Untick the box (with several buttons, press **Inside the button**): the button gets back the
  size it had before you placed the text, if you have not resized it, moved its text or reopened the project
  since. Otherwise it takes the area that its picture and text cover; if you moved the text far from the picture,
  the picture keeps its box.
* **The look.** The plate has the **Background**, the **Border** and the rounded corners of each of the three states,
  but not their picture or the shape of the button; its corners are never rounder than 16 pixels, or the text would
  run out of them. The text is centered, on several lines if needed; the letters get smaller to fit, down to a small
  size, and are then cut. A button with an empty label has no plate.
* **On the disc**, the area of the button covers **both** its picture and its text. BDStyler refuses to make the
  disc if that area overlaps another button: move them apart.

**Generate the chapter menu…** can make its buttons this way: with pictures of the video on the buttons, choose
**Below**, **Right**, **Left** or **Above** in its **Button text** list ([chapters](05-videos-and-titles.md#chapters)).

## Hidden buttons

A button whose **Visible** box is unticked is neither shown nor burned. The arrows of the other buttons
that led to it then do nothing: click **Compute the menu navigation** again. The checks list every
hidden button, in case one was hidden by mistake.

Next: [Trying your disc on the screen](08-trying-the-disc.md).
