# 9. Making the disc

**Compiling** turns the project into a real disc, on your hard disk: the videos are converted to the
Blu-ray format, the menus are drawn, the subtitles are drawn, and the files of the disc are written,
then packed into an ISO image ready to burn. Nothing is burned yet.

Open the **Compile disc** dialog with **Compile** in the toolbar, **File › Compile disc** or
**Ctrl+Shift+B**. Save your project first: BDStyler keeps a copy of your changes before compiling, but a
saved project is safer.

![The Compile disc dialog once the disc is written: the checks, the log, and the buttons that open the folder, diagnose or burn the disc](../../images/compile-dialog.png)

## Output

* **Disc folder**: the folder where the disc is written. It must be empty or not exist yet; BDStyler
  suggests a free name next to the project, or in the folder that you chose for your discs. It will hold two
  folders, `BDMV` and `CERTIFICATE`: the disc, exactly as it will be burned. The **star** next to
  **Browse…** keeps the folder that holds this one (an empty folder that you chose is kept itself, and the
  disc goes in it): your next discs are suggested there (click again to go back next to the project). That
  folder is also set in **File › Preferences**, under **Compiled discs**.
* **Also create an ISO image (UDF 2.50, read back and verified)**: the disc packed into one `.iso` file,
  the file that gets burned. Keep it ticked. Once made, BDStyler reads the image back to check it. It is
  also what lets you check a burned disc later ([Checking a disc](10-burning.md#checking-a-disc)).
  BDStyler remembers your choice for the next discs.
* **ISO image**: where the image goes, suggested next to the disc folder.
* **Burn the disc at the end of the compilation**: tick it to burn without waiting, if a blank disc is
  already in the burner (see [Burning](10-burning.md)).

## Encoding

These settings are saved with the project.

* **Disc**: **BD-25 (25 GB, one layer)**, **BD-50 (50 GB, two layers)**, or, since 2.6.0, **DVD-5 AVCHD
  (4.7 GB, one layer)** or **DVD-9 AVCHD (8.5 GB, two layers)**, to make the disc on a DVD (experimental, see
  [AVCHD discs on DVD](#avchd-discs-on-dvd-experimental)): the blank disc you will burn. BDStyler checks that
  the disc can hold everything.
* **Video**: how the videos are converted.
  * **Standard quality (CRF 19)**: a constant, very good quality, with the Blu-ray settings of x264. The
    size depends on the videos. The right choice almost always.
  * **High quality (CRF 17)**: a picture even more faithful, and larger files.
  * **Fitted to the disc**: BDStyler computes the quality that fills the chosen disc, no more. Useful
    when the videos are long: three hours of video on a BD-25, for example. The checks warn you if the
    quality would become too low for high definition.
* **Video format**: **1080 (1920 × 1080)**, the format of Blu-ray discs, or **720p (1280 × 720),
  experimental**. **One player has played a 720p disc in part, at 50 pictures a second only** (the disc started and the movie played; nothing else was checked): 23.976 and 59.94 are **not tried on a player yet**, so keep 1080 for a disc you depend on.
  On a 720p disc the movies and the menus are 1280 × 720 and progressive, at 23.976, 50 or 59.94 pictures
  a second; there is no native 1080i (the **Deinterlacing** choice of the title still works), and a video is
  copied without re-encoding only if it is already 1280 × 720, progressive, at the rate of the disc
  (experimental too). Choosing the format changes three things **in one step** for **Ctrl+Z**
  (close the dialog first): the format, the frame rate (to the rate of the same cadence in the new
  format: 25 becomes 50, 29.97 becomes 59.94, 23.976 stays, and back) and **every menu**, converted to
  the size of the disc with its items. The status bar says what was done.
* **Frame rate**: the number of pictures per second of the whole disc. On a 1080 disc, **23.976** (the
  rate of cinema), **25** or **29.97**; on a 720p disc, **23.976**, **50** or **59.94**. The list
  follows the video format. Choose the rate of most of your videos: a video at another rate is converted,
  which repeats or leaves out pictures, and the checks say how many for each title (on a 720p disc, a
  video at 25 or 29.97 goes at 50 or 59.94, each picture twice). One exception: a 1080p video at 50 or 59.94
  whose copy you force onto a Blu-ray disc ([Videos and titles](05-videos-and-titles.md#playback)) is not converted. Under the list, BDStyler names the rate
  that suits your videos when it is not the one chosen (a video at 50 or 60 pictures per second counts as
  one at 25 or 30), with a button to use it. BDStyler never changes the rate by itself, except when you
  change the video format of the disc: then it takes the rate of the same cadence. A disc at 25 or 29.97
  is written as 1080i, **played in part on one player** (the disc started and the movie played; nothing else was checked); keep 23.976 for a disc you depend on unless your
  videos are at 25 or 30. The choice is one step for **Ctrl+Z** (close the dialog first). A project that
  holds a rate that BDStyler cannot write on its format (24, for instance, or 25 on a 720p disc) shows it
  as **not supported** and cannot be compiled until you choose one of the list. See also
  [the frame rate of the disc](../../advanced-guide/02-video-and-audio.md#the-frame-rate-of-the-disc) and
  [720p discs](../../advanced-guide/02-video-and-audio.md#720p-discs-experimental).
* **Subtitles**: the look of all the subtitles drawn from text, at the right of the dialog, with a preview
  of a two-line sample that follows each choice: the **Size** (**Small**, **Normal**, **Large**), the
  **Color** (**White**, **Yellow**), the **Outline** (**Thin**, **Normal**, **Thick**: the width of the black
  line around the letters) and the **Margin** (**Small**, **Normal**, **Large**: the distance from the bottom
  edge of the picture, and from the top edge for a subtitle placed there; the dotted line of the preview is
  the title safe area, which the subtitles stay inside with the usual font: with a font of your own, take
  a larger margin if its accents or its descending letters come out of it), and a check box, **Box behind
  the text (experimental)**: a black box, 60 % opaque, behind each line, which shows in the preview (the
  text moves up by the padding of the box, so the box stays at the margin chosen, and the lines are
  narrower by twice that padding, so a long subtitle may take one more row). The **Font** list offers the fonts
  installed on your computer, after **Default font** (the usual sans-serif, which every earlier disc
  used). A font that your computer lacks, because the project was made on another one, stays chosen in the
  list as **missing**, and the checks say that the subtitles will be drawn with the usual font; choose
  another one, or open the project on a computer that has it (the project keeps the name). Each choice is
  one step for **Ctrl+Z**. Subtitles copied from a Blu-ray video, and picture subtitles converted from a
  DVD or a TV recording (experimental, since 1.5.0), keep their own look. The outline, the margin and the
  font have not been tried on a player yet, and **the box is experimental**: its pictures are bigger and
  its black is one of the partial opacities of the palette of the stream, two things that no player has
  been tried with (the checks say so when it is on). With the usual look, **Normal** and no box, the disc
  is the one that every earlier version made.
* **AC-3 bit rate**: how much room each sound that BDStyler **converts** to Dolby Digital (AC-3) takes.
  **Automatic (192 / 448 kb/s)**, the default, writes what BDStyler has always written: 192 kb/s for a
  stereo track and 448 kb/s for a 5.1 track. The other entries, from **192 kb/s** to **640 kb/s** (the most
  a Blu-ray allows), set the rate of every converted track. A higher rate keeps more of the sound and takes
  more room from the picture; a rate above 448 kb/s gains nothing on a stereo track. Only converted tracks
  follow it, and the AC-3 core of a kept TrueHD (640 kb/s in 5.1 on automatic): an AC-3 track that is copied as it is keeps its own rate, and the music of the menus stays at
  192 kb/s. The size gauge follows the choice. It is one step for **Ctrl+Z** (close the dialog first). To
  keep the original sound of a track instead of converting it, see
  [the sound of a track](05-videos-and-titles.md#the-sound-of-a-track-converted-or-the-original)
  (experimental).
* **Normalize the volume (EBU R128, -23 LUFS)** (since 1.3.0): when it is ticked, every sound that BDStyler
  **encodes** is brought to the same level, so that you do not have to adjust the volume when you go from
  one title to another, or from a menu to its movie. BDStyler measures each sound first, then raises or lowers it by
  one fixed amount, never more than what keeps its peaks from clipping (a track that cannot reach the level,
  or that cannot be measured, says so in the log of the compilation, among its warnings, once the sound is
  measured: the checks before it cannot know). It is **off by default**: a disc made without it is written exactly as it always
  was. Three things to know:
  * **A sound that is kept as it is is never touched**: a DTS, TrueHD or LPCM track kept as the original, or a
    Dolby Digital track you chose to keep, stays at its own level, and the checks name each of them.
  * **A Dolby Digital (AC-3) track that would be copied is encoded again**, with a small loss of quality,
    because a copy cannot be adjusted. The checks name each track, with the rate it is encoded at.
  * **The compilation takes longer**: each sound is read once more to be measured (about 25 seconds for an
    hour of stereo, 2.5 minutes for two hours of 5.1).

  The level was **verified by software measurement** (ffmpeg's `ebur128` meter, within about 1 LU of the
  target) and the result was **not tried on a player yet**: make a rewritable disc or a folder first if you
  depend on it. The size gauge and the checks follow the choice. It is one step for **Ctrl+Z** (close the
  dialog first). See also
  [the volume of the disc](05-videos-and-titles.md#the-volume-of-the-disc).
* **Draft mode: fast encoding, NOT compliant (for tests)**: converts much faster, but not to the Blu-ray
  rules. Useful to check a project quickly on a computer; **never burn a draft**: BDStyler does not offer
  it for burning.

You do not have to open this dialog to see what the **Disc** and **Video** settings do to the size, or to
change them: the **size gauge** of the toolbar shows, as you edit, the most room the disc may take, and
its menu chooses the disc and the video quality, in the same project settings. It counts every video at
its highest rate, so it is an upper bound, never a promise, and it turns amber past 90 % of the disc
([The size gauge](04-the-window.md#the-size-gauge)). It is grayed out while this dialog is open. The
gauge also counts the sound at the rate it will have on the disc: choose a higher **AC-3 bit rate**, or
keep the original sound of a DTS track (not on a DVD, where it is converted), and the number rises. The room
of a DTS-HD Master Audio track is estimated from above (see
[the sound of a track](05-videos-and-titles.md#the-sound-of-a-track-converted-or-the-original)),
so the gauge may say that a disc does not fit when it would.

## AVCHD discs on DVD (experimental)

Since 2.6.0, **Disc** can be **DVD-5 AVCHD** or **DVD-9 AVCHD**: the disc is then an **AVCHD** disc, in high
definition on a DVD, with the same pictures and menus as a Blu-ray disc.

> [!WARNING]
> **No AVCHD disc made by BDStyler has been tried on any player.** It takes a **Blu-ray player that reads
> AVCHD discs**: a DVD player cannot play it. The checks of the **Compile disc** dialog say so, and the disc
> shown at the top of the dialog is in amber. Try such a disc on your player before you count on it.

Menus, chapter menus, pop-up menus and subtitles work as on a Blu-ray disc, and the disc can be 720p too.
The differences:

* **Rates**: the video at 16 Mbit/s at most, and the whole stream (video, sound and subtitles) at
  18 Mbit/s at most. A video that you asked to copy without re-encoding is converted instead when its average
  rate, or the peak rate that it announces, is above 16 Mbit/s, unless you
  [force the copy](05-videos-and-titles.md#playback). A [video behind a menu](06-menus.md#a-video-behind-a-menu)
  is converted at 8 Mbit/s at most (10 on a Blu-ray disc).
* **Sound**: AC-3 or LPCM, at 48 kHz. A DTS track that you asked to keep is converted to AC-3, a TrueHD is
  written as LPCM (as AC-3 for a 7.1 at 24 bits, which LPCM cannot take), and an LPCM track of 96 or 192 kHz is
  written at 48 kHz; the checks say so.
* **Room**: 4.7 GB on a DVD-5, 8.5 GB on a DVD-9. At the highest rate, a DVD-5 holds about 35 minutes of
  video. **Fitted to the disc** fills the DVD.

The compilation writes the same disc folder (`BDMV` and `CERTIFICATE`) and the same kind of ISO image
(UDF 2.50) as for a Blu-ray disc, with the files marked as AVCHD; software players that use libbluray open
it. To burn it, see [A DVD](10-burning.md#a-dvd-experimental).

## The checks

Before you click **Compile**, the **Checks** list says what BDStyler found, line by line:

* **✗**, in red: an **error**. The disc cannot be made until you fix it. The line says what and where.
* **⚠**: a **warning**. The disc can be made, but something will not be as you might expect: a video
  whose frame rate is converted, a soundtrack that loses quality, a hidden button, a menu with music or a
  video behind it, a pop-up menu, a photo slideshow or a **Resume playback** button (all experimental), a size
  above 90 % of the disc chosen (no disc filled close to its capacity has been burned yet)…
* **✓**: good news, such as the size fitting on the disc chosen with room to spare.

The list also says how the videos will be converted, and how much room the disc may take compared with
the free space on your disk.

The errors you are most likely to meet, and what to do:

| Error | What to do |
|---|---|
| A title has no video | fill the slot (**Add videos…**, to the right of **Checks**, closes the window and asks for the files), or click **Remove the empty slots** above the titles |
| A menu has no button | add a button: a disc menu needs at least one |
| An item goes beyond the frame of the menu | move it back inside the frame of the menu (the size of the disc) |
| A menu is not the size of the disc | click an empty part of the menu, then **Convert to the disc format** on the **Properties** tab (or change the video format in the Compile window, which converts every menu) |
| Two buttons of a pop-up menu overlap | move them apart: the format of the discs does not allow it |
| The area of a button, with its [separate text](07-buttons.md#text-apart-from-the-picture), overlaps another button | move them apart |
| A file is missing (video, subtitles, music, video behind a menu, photo of a slideshow) | put it back, or choose it again |
| ffmpeg cannot be found | see [Installing ffmpeg](02-installing.md#installing-ffmpeg) |

The [reference of checks](../../reference/checks.md) lists every message.

## Compiling

Click **Compile**. The **Progress** part shows the percentage, the current step (converting each title,
drawing the menus and subtitles, writing the disc, making the image, reading it back), the time spent and
an estimate of the time left. The log below records each step. On a small screen, the window opens no larger
than the screen, and if the screen cannot hold the settings together with the progress, the settings are
hidden once the compilation starts, so that the progress, the log and the buttons stay in view.

* Converting the videos is the long part: allow roughly as long as the videos last, more on a modest
  computer or in high quality. Each menu with a [video behind it](06-menus.md#a-video-behind-a-menu) is also
  converted, in a few minutes: the log says *Encoding menu “…” with its video background (a few minutes)…*.
* A [photo slideshow](05-videos-and-titles.md#photo-slideshows-experimental) (experimental, since 2.11.0) is first
  made into a video (*Slideshow “…”: photo 3 of 40*, then its music), which is then converted like the others.
  This takes some room for a temporary file in the folder of the disc. **Not tried on a set-top player.**
* You can keep working on other things. BDStyler refuses to quit while it compiles. If another window is
  in front when the compilation ends, BDStyler asks for your attention (on Windows, its button in the
  taskbar flashes), unless the burn starts by itself.
* **Cancel compilation** stops at once and deletes what was written. Closing the dialog asks first.
* When a button shows a **video thumbnail** (experimental, since 2.2.0), the first thing done is taking the
  pictures from the videos: a small window, **Extracting the thumbnails…**, with a **Cancel** button, shows the
  work and the dialog cannot be closed meanwhile. **Cancel** there stops it before anything is made, and the
  dialog is as it was. A picture that cannot be taken (the video is gone, ffmpeg fails or does not answer)
  leaves the play sign on its button and is said in the log. Then the log says how many were taken: *Video
  thumbnails: 3 extracted, 1 kept with the play sign.* The pictures are taken before the last checks of the
  compilation, so a compilation that is refused afterwards has already taken them. **Nothing of it has been tried on a player yet**
  ([Video thumbnails](07-buttons.md#video-thumbnails)).
* The log also says what the **subtitles** lost, when something was lost (and nothing when not). A track
  with an **offset** (from 1.5.0) that pushes subtitles before the start of the video, or to or past its end,
  does not burn them, and says how many: *3 subtitles pushed out of the video by the -1500 ms offset: not
  burned* for a track drawn from a text, *3 screens…* for a PGS track copied from the video, *3 before the
  start of the video* for a converted DVD or TV track. The same sentences are in the warnings that the dialog
  shows at the end. Subtitles that were not pushed out, and a track with no offset, add nothing.

At the end the dialog says **Done.**, and compares the real size of the disc with the disc chosen: a disc
too large for one layer (BD-25, DVD-5) is reported, with the advice to burn it on a disc of two layers
(BD-50, DVD-9).

* **Open folder** shows the disc folder.
* **Diagnose the disc** closes this dialog and checks the disc (below). To burn it afterwards, use **File ›
  Burn an ISO image**.
* **Burn the disc…** burns the ISO image (see [Burning](10-burning.md)), on as many discs as you ask
  ([Burning several copies](10-burning.md#burning-several-copies)). Without an ISO image, it burns the
  disc folder instead, through a temporary image that BDStyler writes first and erases afterwards
  ([Burning a folder](10-burning.md#burning-a-folder)).

If something fails, the dialog says **Failed.** and why, in the log; nothing half-written is kept. If only
the ISO image failed, the disc folder is kept. After a failure or a cancellation, **Back to the
settings** opens the dialog again with the same choices; where the disc folder was kept, it offers a free one
beside it.

## Checking the disc

The **diagnosis** reads a finished disc back with checks of its own, which do not depend on the code that
wrote it, then opens it with **libbluray**, the library that many players and VLC use (if your ffprobe
includes it). Do it before burning: a minute now can save a disc.

* After a compilation: **Diagnose the disc**, which compares the disc with the project.
* For any disc folder or ISO image: **File › Diagnose a disc**. Choose the disc with **Folder…** or
  **ISO image…**; tick **Compare with the open project** to check it against the project you have open.
  Then click **Diagnose**.

![The diagnosis of a disc: what it holds, the checks of the independent judges, and what libbluray makes of it](../../images/diagnosis.png)

The report says what the disc holds (titles, menus, tracks), every check made and its result, what
libbluray found, and what none of these checks can prove: only a player can show how a player behaves.
Reading a full disc takes a few minutes; you can stop it. The checks are named in English, whatever the
language of BDStyler; each one that failed is introduced with **Failed check**.

You can also diagnose a disc after burning it: choose the burner's drive (such as `D:\`) with
**Folder…**.

## Trying the disc without burning it

* **VLC** opens a disc folder or an ISO image: a quick way to watch the videos, hear the sound and see
  the subtitles. It is not a test of the menus: VLC does not handle every kind of Blu-ray menu.
* On Windows, double-clicking an ISO image opens it like a disc in a drive, to look at its files.

Next: [Burning](10-burning.md).
