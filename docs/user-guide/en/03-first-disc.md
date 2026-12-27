# 3. Your first disc, step by step

This chapter makes a complete disc in one sitting: a film with a main menu and a menu of six chapters,
from the **Movie** template. Allow a few minutes of work, then the time that BDStyler needs to convert
the video (about as long as the video, often more) and to burn the disc (a few minutes for a small
disc, up to an hour or more for a full one). The following chapters explain each step in depth.

## Before you start

* [Install BDStyler and ffmpeg](02-installing.md), and check ffmpeg in **File › Preferences**.
* Put your video in a folder of its own, for example `Documents\Our film\film.mp4`. The project will be
  saved there too: a project kept next to its videos can be moved or copied with them, to another disk
  or another computer.

## 1. Start from a template

Start BDStyler. Its [File view](04-the-window.md#the-file-view) opens on the **Home** page, which shows the
first templates and your recent projects.

![The New page of the File view: the empty project and the fifteen templates, one of them selected with its three color schemes](../../images/start-page.png)

* Click **Movie** on the **Home** page: the project is created at once, in the usual colors of the
  template.
* Or click **All templates** to open the **New** page: it shows every template with what it holds, and its
  **color schemes** (three per template). Choose one, then click **Create the project**.

The window now shows the project. On the left, the **menus and titles pane** shows the two menus of the
template (**Main menu** and **Chapters**) as small pictures and, under them, its title, **Movie**, which has
no video yet: it reads **(to choose)** and is a **slot**, waiting for one. In the middle, the main menu is
open in the editor.

## 2. Add your video

Use any of these three ways:

* click **Add videos** in the toolbar, then choose your file;
* drag the video file from your file manager and drop it on the window;
* double-click the **Movie** slot in the left pane, then choose the file.

BDStyler **analyzes** the video right away: its length, its picture, its soundtracks, its subtitles and
its chapters. The title then shows a colored dot in the left pane, and the result in words on the **Title**
tab, on the right:

| Dot | In words | Meaning |
|---|---|---|
| gray | ○ **video to choose** | a slot still waiting for its video (amber for the next one to fill) |
| green | ✓ **compliant** | the video can go on the disc as it is |
| amber | ↻ **needs conversion** | the video will be converted to the Blu-ray format when the disc is made (the usual case: nothing to do) |
| amber | ⚠ **forced copy** | the video is copied although it fails the checks of a copy, because you ticked **Force the copy** (see [Videos and titles](05-videos-and-titles.md#playback)) |
| red | ✗ **no video track** | the file holds no picture that BDStyler can use: see [When something goes wrong](11-troubleshooting.md#a-video-has-no-video-track) |
| red | ✗ **forced copy impossible** | the disc cannot take that video as it is, the compilation would stop (see [Videos and titles](05-videos-and-titles.md#playback)) |
| gray | ? **not analyzed** | ffprobe could not read the file, or ffmpeg was not found: see [When something goes wrong](11-troubleshooting.md#a-video-is-not-analyzed) |

The **Chapters** menu of the template has six chapter buttons. If your video has no chapters of its own,
BDStyler creates six, spread evenly over its length, so that each button leads somewhere. You will
place them better in step 5.

## 3. Save the project

Press **Ctrl+S** (or click the disk icon at the top of the window). Choose the folder of your video and a
name, such as `Our film.bdstyler`. From now on, **Ctrl+S** saves in one keystroke. Under the name of the
project, at the top, **Saved** or **Unsaved changes** says whether everything is saved.

> [!TIP]
> If BDStyler or the computer stops before you saved, BDStyler offers your work back at its next start:
> it keeps a copy of unsaved changes every minute.

## 4. Write your own texts

The main menu shows **MOVIE TITLE** and **Tagline, year or director**.

1. Double-click **MOVIE TITLE**: on the right, the **Properties** tab shows the text, its cursor in the
   **Content** field. Type the title of your film.
2. Do the same with the line below it, or delete it: click it once, then press **Delete**.
3. To move an item, drag it with the mouse; to resize it, drag one of the small squares around it.

Everything can be undone: **Ctrl+Z** undoes, **Ctrl+Y** redoes (**Ctrl+Shift+Z** on Linux and on a Mac), as many
steps back as you like.

Optionally, give the menu a photo as background: click the **Background** row at the bottom of the
[layers](06-menus.md#layers), choose **Still image** as its **Type**, then pick a picture (JPEG or PNG)
with the **…** button. It fills the menu; [Menus](06-menus.md#the-background) explains the other choices.

## 5. Place the chapters

Click the **Movie** title in the left pane: the right pane shows the **Title** tab.

![The Title tab of a video: what follows it, its chapters, and its audio and subtitle tracks with what each becomes on the disc](../../images/title-panel.png)

Under **Chapters**, each line is a chapter with its start time (hours, minutes, seconds and
milliseconds, such as `00:12:30.000`). Click a time to change it. The six buttons of the **Chapters**
menu lead to chapters 1 to 6, in order.

The names of the buttons are not taken from the chapters: open the **Chapters** menu (click it in the
left pane), double-click a button, and type its new label, such as "The wedding" instead of "Chapter 2".

## 6. Try the disc

Press **F5** (or click **Simulation** at the top of the window): the editor now behaves like a player. The
keyboard is the remote control:

| Key | Remote control key |
|---|---|
| ↑ ↓ ← → | the arrows: move between buttons |
| Enter | OK: activate the highlighted button |
| Home | Top Menu: back to the main menu |
| Page Down / Page Up | next / previous chapter, during a title |
| End | jump to the end of the title |

The video itself is not shown: the editor shows which title and which chapter would be playing, and the
status bar says what each key did. Check that **Play** starts the film, that **Chapters** shows the
chapters menu, that each chapter button starts the right chapter, and that **Back** comes back. Press
**F5** again to go back to editing. [Trying your disc](08-trying-the-disc.md) tells more.

## 7. Make the disc

Click **Compile** in the toolbar (or press **Ctrl+Shift+B**). The **Compile disc** dialog opens:

![The Compile disc dialog once the disc is written: the checks, the log, and the buttons that open the folder, diagnose or burn the disc](../../images/compile-dialog.png)

* **Disc folder** and **ISO image**: BDStyler suggests them next to the project. Keep **Also create an
  ISO image** ticked: the image is what gets burned.
* **Disc**: **BD-25** for a disc of 25 GB, the usual one; **BD-50** for 50 GB. Keep **BD-25** here. (Since
  2.6.0, the list also has **DVD-5 AVCHD** and **DVD-9 AVCHD**, to make the disc on a DVD, an experiment:
  [AVCHD discs on DVD](09-making-the-disc.md#avchd-discs-on-dvd-experimental).)
* **Video**: keep **Standard quality (CRF 19)**.
* **Checks**: read this list. A line marked ✗, in red, blocks the disc and says why; ⚠ is a warning to
  read, ✓ is good news. [Making the disc](09-making-the-disc.md#the-checks) explains each kind. With this
  template, two ⚠ lines say that the pop-up menus and the pictures of the videos in the buttons are
  experimental: this is expected, and there is nothing to fix.

Click **Compile**. The bar shows the progress, the current step, the time spent and the time left.
You can keep using your computer meanwhile. **Cancel compilation** stops everything and deletes what was
written.

When the dialog says **Done.**, the disc exists on your hard disk, and three buttons appear:

* **Diagnose the disc** reads the disc back with checks that do not depend on how it was written. Use
  it: it takes a minute and catches problems before you burn. It closes this dialog.
* **Open folder** shows the disc folder.
* **Burn the disc…** opens the burning dialog with the ISO image.

## 8. Burn

1. Put a blank **BD-R** or a **BD-RE** in the burner (see [which disc to buy](10-burning.md#which-disc-to-buy)).
2. Click **Burn the disc…**. After a diagnosis, use **File › Burn an ISO image** instead, and choose the
   ISO image that you have just made. The dialog finds the burner and the disc by itself; if it shows
   nothing, wait a few seconds or click **Refresh**.
3. Keep **Speed: Automatic**, **Copies: 1**, **Verify the disc after the burn** and **Eject the disc at
   the end**.
4. Click **Burn**.

![The Burn the disc dialog while it writes: the burner and its blank BD-R, the speed, the verification and the ejection, the progress and the log](../../images/burn-dialog.png)

The first megabyte can take half a minute, while the drive adjusts its laser. BDStyler then writes the
disc, closes it, reads it all again to compare it with the image, and ejects it. **Do not unplug the
burner and do not let the computer go to sleep** while it burns: a BD-R whose writing was interrupted is
lost.

Later, to burn the same disc for friends, set **Copies** to the number of discs wanted
([Burning several copies](10-burning.md#burning-several-copies)); to look again at a disc that was burned
before, click **Verify a disc** ([Checking a disc](10-burning.md#checking-a-disc)).

## 9. Play it

Put the disc into your Blu-ray player. The main menu should appear by itself. Try every button, the
chapters, and the **Top Menu** key during the film.

Something does not work as expected? [When something goes wrong](11-troubleshooting.md) lists the usual
causes, and a report helps BDStyler a lot: only two players have played its discs so far.

Next: [The window](04-the-window.md), for a tour of everything the interface offers.
