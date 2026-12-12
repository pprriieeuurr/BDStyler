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
    numbers of some phones has none); the **−** button goes below zero too.
  * **Titles**: add videos, choose the video of a title, set its chapters (also automatic chapters, or
    those of the file), its audio tracks and subtitles, and what happens at its end.
  * **Disc**: the name of the project, the **Volume label** (the name of the disc), the disc type, the video
    quality, the frame rate, the size and color of the subtitles, **When the disc starts**, the colors of
    the project, and **Check**, which lists the problems.
* **Undo** and **Redo**, **Save** and **Save as…**.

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
