# 12. BDStyler on Android

BDStyler also runs on Android phones and tablets (Android 8 or newer, 64-bit Arm processor, which is
almost every recent phone). It makes the disc on the phone; you then burn its ISO image on a computer,
since phones have no Blu-ray burner.

> [!WARNING]
> The quick disc has been tried on one phone. The **project editor** has never been used on a phone yet:
> keep a copy of a project before you save over it on the phone, and please report what goes wrong.

## Installing

1. On the phone, open the [latest release](https://github.com/pprriieeuurr/BDStyler/releases/latest) and
   download `BDStyler-<version>-android-arm64.apk`.
2. Open the downloaded file. Android asks, once, to allow your browser (or your file manager) to install
   unknown apps: allow it, then install.

BDStyler does not come from Google Play, but it is signed with the key of the project: each new version
installs over the previous one and keeps your data.

## A disc of your videos, quickly

The **Disc of videos** part of the application makes a disc in a few touches:

1. **Choose videos**: up to eight videos of the phone, then **OK**.
2. **Template**: the look of the menu, as on a computer.
3. **Prepare the disc**: the phone analyzes the videos, then shows the frame rate of the disc and its
   size at most. If the phone lacks room, it says so.
4. Change the **Name of the disc** and the **Texts of the menus** (each button and each text).
5. **Compile the disc**. **Draft mode** makes a fast, non-compliant disc, only to try; leave it off for a
   disc to burn.

The compilation goes on with the screen off and while you use other applications; a notification shows
its progress. It takes about as long as the videos, often longer: keep the phone plugged in. At the end,
the phone checks the disc with the same checks as **Diagnose a disc** on a computer, and the ISO image is
in the `Download/BDStyler` folder of the phone.

To burn it: copy the image to a computer (with a USB cable, a memory card or a cloud folder), then, in
BDStyler on the computer, **File › Burn an ISO image** (see [Burning](10-burning.md)).

## Editing a project

The **Projects** part opens the same `.bdstyler` projects as the computer, or makes new ones:

* **Open a project…** opens a project copied to the phone; **New project…** makes one from a template;
  **Resume** brings back changes that were not saved.
* Three tabs: **Menus**, **Titles** and **Disc**.
  * **Menus**: touch an item to select it, drag it to move it, drag its corner to resize it. Add texts,
    images, shapes and buttons; set their colors, the actions of the buttons and their navigation; the
    background and the music of the menu; add, duplicate or delete menus, and choose the main menu.
    The effects of a text, an image and a shape are set here too, with the same fields and the same
    limits as on a computer: **Outline**, **Shadow**, **Opacity**, **Rotation** and **Gradient** (see
    [Menus](06-menus.md#texts)). The menu is drawn with them. The **−** and **+** buttons of an angle go
    round: from 345 on to 0, and from 0 back to 345. The two offsets of a shadow can be negative, so their
    fields open the keyboard of letters, where the minus sign is among the symbols (the keyboard of
    numbers of some phones has none); the **−** button goes below zero too. **X** and **Y** open the
    keyboard of letters too while the item starts before the menu, which a shape turned a quarter turn can
    do. The fields of **Position and size** admit what they show, even beyond the menu: an item that
    starts above the menu, or stands taller than it, keeps its number, and **+** and **−** change it from
    there: after a step of one of them, the other takes it back, unless that step was cut short at an end
    (at 0, at 1 for a size, or at the right or bottom edge of the menu): the other button then makes a
    whole step, and the number is not the one it was. A button may give nothing, or less than a step, when
    the item reaches the right or bottom edge of the menu, ends a few pixels short of it, goes beyond it
    or is longer than the menu, and after the item was changed by something other than that field, such as
    a drag. If you touch the number or undo a change, these limits are taken again from where the item
    stands then.
  * **Titles**: add videos, choose the video of a title, set its chapters (also automatic chapters, or
    those of the file), its audio tracks and subtitles, and what happens at its end. Under each audio track,
    **Sound on the disc** chooses, as on the computer, between **Converted to AC-3 if needed** and **Original
    sound (experimental)**, and says what the track becomes on the disc (see
    [Videos and titles](05-videos-and-titles.md#the-sound-of-a-track-converted-or-the-original)).
  * **Disc**: the name of the project, the **Volume label** (the name of the disc), the disc type, the video
    quality, the **Video format** (1080, or 720p, experimental: played in part on one player, at 50 pictures a second only; choosing it
    converts the menus and moves the frame rate, as on the computer), the frame rate (the list is the one of
    the format), the size and color of the subtitles, the **AC-3 bit rate** (the rate of the sound that is
    converted to AC-3: [Making the disc](09-making-the-disc.md#encoding)), **Normalize the volume** (since
    1.3.0: every sound that is encoded is brought to -23 LUFS, off by default, with a note under the
    settings that says what it does), **When the disc starts**, the colors of the project, and **Check**,
    which lists the problems.
* **Undo** and **Redo**, **Save** and **Save as…**.

When you compile a project on the phone, it is compiled with the settings it holds, **Normalize the volume**
included: the phone then measures each sound with its own ffmpeg, and an AC-3 track that would be copied is
encoded again, which **Sound on the disc** says. The level was verified by software measurement on a computer
(see [Making the disc](09-making-the-disc.md#encoding)); **the measurement has not been tried on a phone yet**,
and compiling takes longer with it.

A project saved on the phone keeps the paths that the computer uses. If a video or a picture of the
project is not on the phone, the application lists the **Missing files**: copy them to the phone, then
**Find them on this phone**; they are found by their names.

What the phone does not do: select several items at once, copy and paste between menus, the simulation,
your own templates, and burning. A shape turned by another angle than a quarter turn is drawn turned, but
the frame around it, the one that you drag and resize, is that of its box before it turns.

## The sample disc

**Compile a sample disc** makes a 4-second film with subtitles and a menu, compiles it and checks it: a
quick way to check that BDStyler works on your phone.

## Licenses

The **Licenses** screen shows the license of every component that the application embeds, ffmpeg among
them.

Next: [Glossary and questions](13-glossary-and-faq.md).
