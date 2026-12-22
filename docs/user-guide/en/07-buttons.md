# 7. Buttons

A button is what makes a menu interactive: the viewer highlights it with the arrows of the remote
control and activates it with **OK**. Each button has a **look** (in three states), one or more
**actions**, and **neighbors** (which button each arrow goes to).

Add one with **Button**, in the toolbar (or **B**). Its properties fill the right pane: its label and its
actions on the **Properties** tab, its looks on the **Style** tab, the arrows on the **Navigation** tab.

## The label and the font

* **Label** (**Properties** tab): the text written on the button, such as "Play" or "Chapter 3".
* **Font**, **Size**, **Bold**, **Italic** (**Style** tab): as for a text.

## The look, in three states

A button is drawn three times, because the viewer must see where the highlight is:

* **Normal**: the button when it is not highlighted;
* **Selected**: the button highlighted by the arrows;
* **Activated**: the button at the moment **OK** is pressed, before its action happens.

The **Appearance (3 states)** section of the **Style** tab has a tab for each state, with:

* **Background**: the color inside the button (fully transparent for a text-only button);
* **Border** and **Thickness**: the frame around it;
* **Text**: the color of the label.

**Corner radius** rounds the corners, for all three states. To see every button of the menu in a state,
use **View**, at the bottom of the window: **Normal state**, **Selected state** or **Activated state**.

> [!TIP]
> Make the **Selected** state stand out clearly: a different background color, or a thick border. On a
> television seen from a sofa, a subtle change goes unnoticed.

## What a button does: its actions

The **Actions on activation** section of the **Properties** tab lists what happens when the viewer presses
**OK**. The **+** button (**Add an action**) adds one; for each action, choose its kind:

| Action | Does | Settings |
|---|---|---|
| **No action** | nothing | |
| **Play a title** | plays a title from its beginning | **Title** |
| **Go to a menu** | shows a menu | **Menu**; **(main menu)** follows the main menu even if you change it later |
| **Play from a chapter** | plays a title from one of its chapters | **Title**, **Chapter** |
| **Choose audio track** | switches the soundtrack | **Audio track**: its number on the disc |
| **Choose subtitles** | shows a subtitle track, or none | **Subtitles**: its number, or **Off** |

A button can combine actions: **Choose audio track 2**, then **Choose subtitles 1**, then **Play a
title**: the viewer gets the film in the second language with the first subtitles. The order of the list
does not matter for the settings, but:

* a button makes **one jump**: only the first **Play** or **Go to** is kept, and the checks say so if
  there are more;
* the track numbers are those of the **On disc** column of the [Title tab](05-videos-and-titles.md#audio-tracks).

**Move up**, **Move down** and **Delete action** reorder and remove actions. BDStyler sums the actions
of a button up in one sentence, such as "Choose audio track 2 then Play title "Film"".

### The language you choose is remembered

When a button chooses an audio track or subtitles, the disc remembers it: **every title started
afterwards** plays that track, if it has a track of that number. A title without it plays its first audio
track, and its own subtitles **At start**. This is how a "Languages" menu works: the viewer chooses once,
and the whole disc follows.

> [!NOTE]
> The disc remembers a **number**, not a language. If "track 2" is English in one title and a commentary
> in another, the viewer gets the commentary there. Give the same order to the tracks of every title.

### In the pop-up menu of a title

The buttons of a [pop-up menu](05-videos-and-titles.md#pop-up-menu) have the same actions, with a few
differences:

* **Every button closes the menu.** A button without an action does only that: **Close the menu** stands where
  the other menus say **No action**.
* **Choose audio track** and **Choose subtitles** act at once on the film, which goes on. The tracks are those
  of the title, in a list that gives their numbers and their languages. The choice is remembered for the
  titles started afterwards, as above. If the title no longer has that track, the button leaves the sound or
  the subtitles as they are, and the checks say so.
* **Play from a chapter** of the same title goes there without starting the film again. The chapters are in a
  list too, with their names and their times.
* **Go to a menu**, and **Play a title** or **Play from a chapter** when it is another title, leave the film,
  as the buttons of any menu do.

## Moving between buttons: navigation

On a player, the arrows of the remote go from one button to the next. For each button and each arrow,
BDStyler records the button it leads to.

* **Compute the menu navigation**, on the **Navigation** tab of a button (or of the menu, with nothing
  selected), computes them all from the positions of the buttons: ↓ goes to the nearest button below, and
  so on. Run it again after you move buttons.
* To change one by hand, the **Navigation** tab of a button has a list for each direction (**Up**, **Down**,
  **Left**, **Right**); **(none)** means that this arrow does nothing.
* **Selected when the menu opens** makes this button the one highlighted when the menu appears (the
  **Default button** of the menu).

**View › Navigation links** draws arrows between the buttons, and **View › Button numbers** numbers
them, so that you can check the paths at a glance. The best check is the
[simulation](08-trying-the-disc.md): go everywhere with the arrows.

The checks of the **Compile disc** dialog warn you about a button that no arrow can reach.

## Video thumbnails

The **Video thumbnail** section of the **Properties** tab can reserve the top of a button for a picture of
a title (**Source title**, **Time**). Today that area shows a play sign, in the editor and on the disc:
taking the picture from the video is planned for a later version. For a real picture now, take a still of
your video with a video player, save it as a PNG or JPEG file, and add it as an **Image** under the button.

You can already choose the **time** on the picture instead of typing it: **Choose on the picture…**, under
the time, opens the picture of the source title. Move through it as in the
[chapters](05-videos-and-titles.md#placing-chapters-on-the-picture) (slider, keys, **‹** and **›**), or
type a time, then click **Choose this picture**. The choice is one step for **Ctrl+Z**, and the time is
that of a picture of the video. The button is dimmed, with the reason in its tooltip, until the button has
a source title whose video has been analyzed.

## Hidden buttons

A button whose **Visible** box is unticked is neither shown nor burned. The arrows of the other buttons
that led to it then do nothing: click **Compute the menu navigation** again. The checks list every
hidden button, in case one was hidden by mistake.

Next: [Trying your disc on the screen](08-trying-the-disc.md).
