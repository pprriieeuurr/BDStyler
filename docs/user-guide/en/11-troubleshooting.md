# 11. When something goes wrong

Find your problem below. If it is not there, or the solution does not help, see
[Getting help](#getting-help) at the end.

## Installing and starting

### Windows refuses to start BDStyler

* "Windows protected your PC": click **More info**, then **Run anyway** (see
  [Installing](02-installing.md#windows)).
* Smart App Control refuses unsigned programs without exception: BDStyler can then only run from its
  source code.

### macOS says "Apple could not verify…"

Open **System Settings › Privacy & Security** and click **Open Anyway** next to the message about
BDStyler, once.

### ffmpeg cannot be found, or has no libx264

The videos show **? not analyzed** (a gray dot in the left pane) and the **Compile disc** dialog says that
ffmpeg cannot be found. Install ffmpeg, then set its folder in **File › Preferences** and click **Check**:
both lines must start with ✓, and the one of ffmpeg must say **with libx264**. See [Installing
ffmpeg](02-installing.md#installing-ffmpeg). After that, select each title and click **Analyze again** on
the **Title** tab.

Before 2.1.3 (and, on the earlier lines, before 2.0.5, 1.6.6, 1.5.7 and 1.4.11), BDStyler cannot use the ffmpeg of most recent Linux systems, even when it is
installed (**✗ ffmpeg: failed**, with code 1 or 127).

### The interface is in the wrong language

**File › Preferences › Interface language**, then start BDStyler again.

### A panel has disappeared

Click **View**, at the bottom of the window, and tick **Menus and titles pane**, **Layers pane** or
**Properties pane**.

## Videos and projects

### A video is not analyzed

The title shows **? not analyzed** (a gray dot): ffprobe could not read the file, or ffmpeg was not found or
does not start. The status bar said why when the video was added. If none of your videos is analyzed, the
cause is most often ffmpeg: see [above](#ffmpeg-cannot-be-found-or-has-no-libx264). If the other videos are
analyzed, check that this file opens in a video player such as VLC. If it does, re-save it with a video
converter (MP4 with H.264 video is the safest), then choose the converted file with **Replace the video…**
(on the **Title** tab, or right-click the title). If it does not, the file is damaged.

### A video has no video track

The title shows **✗ no video track** (a red dot): the file holds sound only, or no picture that BDStyler
can use. Choose another file with **Replace the video…**.

### A video is marked ↻ (needs conversion)

That is normal (an amber dot in the left pane): the video will be converted to the Blu-ray format when the
disc is made. Nothing to do.

### Files are missing when a project opens

A project remembers where its videos, pictures, subtitles and music are. If you moved or renamed them, or
opened the project on another computer, BDStyler lists the **Missing files** and offers **Search a
folder…**: choose the folder where they are now, and BDStyler finds them by their names. Keep your files
in the folder of the project (or in folders inside it) to move everything together.

### The movements look jerky on the disc

A video filmed at 25, 30, 50 or 60 frames per second is converted to the frame rate of the disc (23.976
unless you chose another), which repeats or leaves out frames. The checks of the **Compile disc** dialog
say so for each title, with how many frames are lost. On a 23.976 disc a video at 25 frames per second
loses one frame a second and one at 30 loses six; a video at 59.94 or 60 on a 25 disc loses frames
unevenly, which shows as a judder in a pan. A video at 24 on a 23.976 disc, or at 30 on a 29.97 disc,
loses one frame every 40 seconds or so, which nobody sees. If most of your videos are at 25 or 30 frames
per second, open that dialog and
choose **Frame rate** 25 or 29.97 (the dialog suggests the rate that suits your videos): they are then
played as they were filmed. See [Making the disc](09-making-the-disc.md#encoding) and
[Videos and titles](05-videos-and-titles.md#good-to-know).

## Making the disc

### The Compile button stays gray

A line marked ✗ in the **Checks** blocks the disc: read it and fix what it says. The most frequent ones
are listed in [Making the disc](09-making-the-disc.md#the-checks).

### The disc is too large

The checks, or the end of the compilation, say that the disc takes more than the disc chosen holds.

* Choose **BD-50** in **Disc**, if you have 50 GB discs (for a disc on DVD, **DVD-9 AVCHD**, if you have
  DVD+R DL discs).
* Or choose **Video: Fitted to the disc**: the quality adapts to fill the disc, no more.
* Or remove a title, or spread the titles over two discs (two projects).
* Menus with music or a [video behind them](06-menus.md#a-video-behind-a-menu) take room too: choose a shorter
  [**Menu length**](06-menus.md#the-length-of-a-menu), or a still background instead of a video.

### There is not enough free space

The disc folder and the ISO image each take the size of the disc, plus room while BDStyler works. Free
space on your disk, or choose a **Disc folder** and an **ISO image** on another disk.

### The compilation failed

The log of the dialog says what failed. The usual causes: the disk is full, a video file was moved or
is on a disk that was unplugged, or ffmpeg stopped on a damaged file. Fix the cause and compile again.
Otherwise, keep the log and [ask for help](#getting-help).

## Burning

### The burner is not found

* Check that it is plugged in and switched on (some USB burners need their power supply), then click
  **Refresh**.
* Close the other programs that may be using it (a player, another burning program).
* On Windows, check that the burner appears in the File Explorer.

### The burner refuses the disc

The **Disc** line of the **Burn the disc** dialog says why:

* **The disc in the burner is already burned: a blank or rewritable disc is needed.**, or **The BD-R in the
  burner has already been burned: a blank or rewritable disc is needed.** (the kind of disc may be another):
  put in a blank disc, or a rewritable one (BD-RE, DVD±RW), which BDStyler erases after asking you.
* **The disc in the burner is a DVD-R DL, which BDStyler does not burn: use a DVD+R DL.**
* **The disc in the burner is a CD-R: BDStyler burns BD-R, BD-RE, DVD±R and DVD±RW.** (or another kind of
  disc): put in one of those.
* **The disc in the burner is neither a recordable BD nor a recordable DVD.**
* **This burner does not burn Blu-ray discs: it needs a blank or rewritable DVD.**: a DVD burner burns only
  a [disc on DVD](09-making-the-disc.md#avchd-discs-on-dvd-experimental). Use a Blu-ray burner for a
  Blu-ray disc.
* **This drive burns neither Blu-ray discs nor DVDs.**: use another drive.
* **The image (…) does not fit on the disc (…).**: put in a larger disc (the image of a DVD-9 takes a DVD+R
  DL), or make a smaller one.

### The burn failed

* Try another disc, ideally of another make. Note the message of the log.
* Keep the speed **Automatic** (2× at most on a Blu-ray disc, 4× on a DVD).
* Plug the burner directly into the computer, with its power supply.
* A disc written once (BD-R, DVD±R) whose writing had begun is lost; a rewritable one (BD-RE, DVD±RW) can be
  burned again. The message says which: **The disc can be burned again.**, **The disc is unusable.** or
  **The disc was not touched.**; on a DVD-R, **The track had been reserved: the disc may be unusable.** is
  possible too.
* Try **System tool…**, or another burning program, with the same ISO image: if it fails too, the disc or
  the burner is the cause.

### "The disc is burned, but … it was not verified"

The burner did not read the disc back after the burn. Take the disc out, put it back, and click **Verify a
disc** in the **Burn the disc** dialog (with the ISO image that was burned): that tells whether the disc is
good ([Checking a disc](10-burning.md#checking-a-disc)).

### "The disc in the burner was not changed"

While burning several copies, BDStyler waits for a disc that is not the one just burned
([How BDStyler knows that you changed the disc](10-burning.md#how-bdstyler-knows-that-you-changed-the-disc)).
Open the tray, take the burned disc out, put the next one in, and close the tray.

## Playing the disc

### The player does not read the disc at all

* Check the disc: **File › Diagnose a disc**, choosing the burner's drive with **Folder…**.
* Try the disc in another player, or in a computer.
* Some players do not read BD-R "LTH" discs, or BD-RE discs: try an ordinary BD-R.
* A [disc on DVD](09-making-the-disc.md#avchd-discs-on-dvd-experimental) takes a Blu-ray player that reads
  AVCHD discs; a DVD player cannot play it, and no player has been tried with one yet. The image of a Blu-ray
  disc burned on a DVD is not an AVCHD disc: compile a project whose disc is a DVD-5 or a DVD-9.
* Clean the disc, and check that the player is up to date (its manufacturer offers updates).

### The menu appears without buttons

Discs made by BDStyler before version 0.11.0 drew no buttons on some players: compile the project again
with a current version. If a disc made by BDStyler 1.0 or later does this, please report it.

### The wrong language or subtitles play

A menu button chooses a track by its **number**, unless it is set to choose [by
language](07-buttons.md#choosing-by-language). With a number, check on the **Title** tab of each title that the
tracks are in the same order everywhere ([more](07-buttons.md#the-language-you-choose-is-remembered)). With a
language, each title plays its first track in that language: check the language and the order of its tracks.

### The Pop-up key does nothing

Pop-up menus are experimental. What to check is in the
[questions](13-glossary-and-faq.md#the-pop-up-key-does-nothing-on-my-player).

### The screen goes black when the music of a menu starts again

Menu music is experimental (see [Menus](06-menus.md#music)). Remove the music from the menu if your player
does this, and report it. A menu with music, or with a video behind it, starts again when its clip ends: a longer
[**Menu length**](06-menus.md#the-length-of-a-menu), such as **Automatic (≥ 5 min)**, makes that happen less often.

## When BDStyler stops

### BDStyler closed unexpectedly, or the computer stopped

Start BDStyler again. If a project had unsaved changes, BDStyler offers the copy it had put aside
(**Project recovery**):

* **Recover** reopens the project as it was, marked as modified, without touching its file: save it to
  keep it.
* **Delete the copy** gives it up.
* **Later** asks again at the next start.

### "Unexpected error"

A dialog tells you that something went wrong inside BDStyler. You can usually go on working; save your
project under a new name to be safe. **Copy details** puts the technical details on the clipboard, for a
report; **Report the problem…** opens the page where problems are reported; **Open the log folder** shows
the journal.

## Getting help

**File › Help** shows the version of BDStyler and gathers:

* **Online documentation** (**F1**, or **Cmd+?** on a Mac): this guide on the
  [web site of BDStyler](https://pprriieeuurr.github.io/BDStyler/docs/), with a search box, in the language of
  the interface. Up to version 2.1.1, it opens the page of BDStyler on GitHub, which leads to this guide too.
* **Latest version online**: the page of the newest release. Compare it with your version: your problem may
  already be fixed.
* **Report a problem…**: the page where problems are reported, with a form to fill in. It needs a free
  GitHub account.
* **Open the log folder**: the folder of the journal, `bdstyler.log` (what BDStyler did: the projects
  opened and saved, the steps of each compilation, every unexpected error) and `crash.log` (what could be
  said when BDStyler stopped for good).

A useful report says:

1. what you did, what you expected, and what happened instead;
2. the version of BDStyler (**File › Help**) and your system;
3. for a disc that a player refuses: the make and model of the player, and what **File › Diagnose a disc**
   says about the disc;
4. the journal, if it helps.

> [!NOTE]
> The journal stays on your computer: BDStyler never sends anything. It contains the names of your files
> and folders: read it before you attach it to a report.

Next: [BDStyler on Android](12-android.md).
