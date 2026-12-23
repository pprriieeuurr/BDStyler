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
its fills, its borders) what must change when it is selected.

Other things to know:

* the menu that a movie shows when the **Pop-up** key is pressed is another kind of menu, described
  [below](#pop-up-menus);
* a menu has **the size of the video format of the disc**: 1920 × 1080 on a 1080 disc, 1280 × 720 on a
  720p disc (experimental, tried in part on one player at 50 fps, the checklist not run; see
  [720p discs](02-video-and-audio.md#720p-discs-experimental)). The **Resolution** of the properties is
  shown but cannot be edited; a menu of the other size (an old project, or a disc whose format changed
  by hand) is refused by the checks until you convert it, see
  [A menu in the other format](#a-menu-in-the-other-format) below;
* a **Looping video** background is not burned yet: the background color is used instead, and the checks
  warn;
* a button whose **Visible** box is unticked is not burned; the arrows that led to it do nothing;
* the **Video thumbnail** of a button shows a play sign, in the editor and on the disc: taking the picture
  from the video is planned for a later version. For a real picture, place a still of the video as an
  **Image** element under the button;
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
* **A turned shape** is made in its box and turned as a whole about the centre of the box, border and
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

In practice:

* buttons in a few flat colors are reproduced exactly; many colors, gradients of opacity or a busy
  picture inside the buttons of one menu share the 254 entries;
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

## Pop-up menus

> [!WARNING]
> Pop-up menus are **experimental**: read back by software (BDStyler's judges, VLC), and **tried on one
> player** ([Compatibility](10-compatibility-and-limits.md#on-a-set-top-player)). Try such a disc on yours, on
> a rewritable disc if you can, before you burn several discs.

The **pop-up menu** of a title (since 2.2.0) is shown over the movie when the **Pop-up** key of the remote is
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

* **Every button closes the menu**, whatever it does. A list of actions is cut to one jump, as elsewhere.
* A track number that the title does not have is a warning, and the button leaves the sound, or the
  subtitles, as they are. The chapters are those of any action: one beyond the last stops the compilation.
* A button that chooses a sound and says nothing of the subtitles leaves them as they are, and another title
  that it starts shows its own. In an ordinary menu, the same button turns them off on some players, and the
  checks say so.
* No button, no **At the end** and no **When the disc starts** can lead to a pop-up menu: the key alone opens
  it.

**The standard menu**, which **Create the pop-up menu** makes, is a dark, translucent bar at the bottom of
the picture, inside the part that every television shows. Its rows hold the sound tracks (when the title has
two or more), the subtitles (**None** first, when it has any), the chapters (when it has two or more, 60 at
most), then **Main menu**, when the disc has one, and **Close**:

* a button has the name of the language of its track, written in that language, or in the one of the interface
  when that language is not written in the Latin alphabet; two tracks of the same language are told apart by
  the channels that the sound has on the disc (`5.1`, `2.0`), by “(forced)”, or by a number;
* only the tracks that the disc will hold have a button, by their numbers in the **On disc** column;
* a long row goes on with a second line. The picture has room for 12 lines, and the format for 115 buttons on
  them: a title that would need more has no button for its last chapters, then for the last tracks of its
  longest row. The keys of the remote still go through all of them;
* the arrows go along a row, and up and down to the nearest button of the next line, from the first line to
  the last one too: **Main menu** is one key away from the button that is selected first;
* the button selected has the color that the default button of the main menu takes when it is selected, or
  blue if that color would be lost on the bar; it follows the
  [color schemes](../user-guide/en/06-menus.md#colors-of-the-whole-project), and the bar stays dark.

It is made **from the title as it is at that moment**, and does not follow it afterwards: tracks checked,
unchecked or moved, chapters added or another video leave its buttons as they were. **Make the pop-up menu
again** starts from the title once more, and forgets what was changed by hand.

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
