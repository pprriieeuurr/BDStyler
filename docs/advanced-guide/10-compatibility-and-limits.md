# 10. Compatibility and limits

## What was tried, on what

BDStyler is young, and it was tried on little hardware. What follows is all of it; the details are in
[QUALIFICATION.md](../QUALIFICATION.md) §5.

### On a set-top player

Two players: an **LG BD350** and a **Panasonic DP-UB150**.

On the **LG BD350**, the qualification discs of release candidate 1.0.0rc1 were played on 2026-12-08;
BDStyler 1.2.6 writes them in the same way, but for the menus with music (last line) and the PGS tracks
that come from a video (see the Panasonic):

| What | Result |
|---|---|
| Startup, main menu, navigation with the arrows, the activated state of the buttons | works |
| Movie: picture, H.264 High 4.1, arrival time stamps, chapters, fast forward and rewind | works |
| Sound: an AC-3 track copied, an AAC 5.1 track converted to AC-3 5.1, the audio key | works |
| Subtitles: an SRT file, a text track of the video, a PGS track of the video (copied as it was, then); on time, in italics, at the top, on two lines, overlapping, with accents | works |
| Sound and subtitles chosen in a menu, and remembered for the next titles | works (since 0.16.1 for the subtitles, 0.17.1 for the sound) |
| End of a title back to a menu; Top Menu; chapters from a menu, after an ejection too | works |
| A video copied without re-encoding (experimental) | works: smooth to its end, chapter and fast forward |
| Music in a menu (experimental) | heard in its menu only, buttons drawn, tracks kept; **but** a moment of black and a lost selection each time the music starts again |

The last line is answered by 1.0.0 (a clip of five minutes at least, and the selection kept), which this
player has not played since.

On the **Panasonic DP-UB150**, a qualification disc of 1.0.0 with the copied bonus and the music was played
on 2026-12-10 ([issue 28](https://github.com/pprriieeuurr/BDStyler/issues/28)): every line of the checklist
passes, the menu with music included, **except one**: the German subtitles, the PGS track taken from the
video, were not shown. Up to 1.1.0 such a track went onto the disc as the video kept it: from a Matroska
file, a whole display set in each packet and no decoding time. Since 1.1.1 it is written like the tracks
that BDStyler draws ([Subtitles](03-subtitles.md)); **that fix has not been played on this player yet**.

Other players were not tried: if you try yours, tell the project how it went
([CONTRIBUTING.md](../../CONTRIBUTING.md)).

### In software

libbluray (and so VLC) opened every disc of the trials, and the trials compared its behavior with the
player's. **Diagnose a disc…** runs it on any disc, when your ffprobe was built with it
([Checks and diagnosis](08-checks-and-diagnosis.md)).

### Burning

One burner, an **LG BU40N** on USB, on **Windows**, with 25 GB BD-R and BD-RE discs of media code
`CMCMAG-BA5`. Linux and macOS burning, the system's burning tools, and the 50 GB discs were never tried
([The burning engine](09-burning-engine.md)), and no disc filled close to its capacity has been burned
yet: the size gauge turns amber above 90 % of the disc for that reason
([The window](../user-guide/en/04-the-window.md#the-size-gauge)).

### Systems

BDStyler runs on Windows, macOS and Linux: its tests run on all three for every change, and the continuous
integration installs and starts each package there. On a real machine, BDStyler has been used from its
sources, on Windows. The macOS applications are built for macOS 13 and newer, with an older Qt than those
of Windows and Linux (6.11, the last one that accepts macOS 13); the machines of the continuous integration
run macOS 15, and **no macOS 13 or 14 has started them yet**: the build only checks that nothing in the
application asks for a newer system. On Android, the quick disc was tried on one phone; the project editor has not been
used on a phone yet ([Android in depth](11-android.md)).

### Screens

The windows that report on a long operation (**Compile disc**, **Burn the disc**, **Diagnose a disc** and the
window of an unexpected error) are made to hold on a small screen: each opens no larger than the usable part
of its screen, with its messages and its buttons in view, and where the screen cannot hold the settings of the
compilation or of the burn together with its progress, the settings are hidden while the operation runs.
Before it starts, where the screen is too short for all of the settings, they scroll in a part of the window
of their own. The tests simulate a screen of 1024 × 576 points (a 1280 × 720 screen scaled to 125 %, less a
taskbar of 40 points), one of 1920 × 1080, and for the window of an error one of 911 × 512 (a 1366 × 768
screen scaled to 150 %); the compile and burn windows were tried in the five languages with the text at 9
points and in German at 11.25 points. The Windows platform of Qt was also tried on one real screen of 1280 ×
800 points (150 %), 752 of them usable, where the four windows stay inside the screen (to within a pixel).
**No real small screen was used**: everything else was seen on simulated screens. On the simulated screen of
911 × 512 points with the text at 11.25 points, the window of a burn or of a check that has ended is still a
few pixels too high (see the known problems below). The two main windows also open no larger than their screen
when the size that they kept was made on a screen of another size. They cannot be made smaller than 616 points
in height (modern interface, 702 to 747 points wide according to the language, 724 in French) and 529 × 275
points (legacy interface), measured with Segoe UI at 9 points: on a screen of 1024 × 576 points the modern
window is taller than the 536 points that the screen leaves it. The other windows were not changed.

## What BDStyler 1.0 does not do

**The disc**

* High definition in 1080 lines only: no 720p disc, no DVD-quality disc, no Ultra HD (4K), no 3D.
* One frame rate for the whole disc: 23.976, 25 or 29.97 frames per second; a video at another rate is
  converted by repeating or dropping pictures.
* One disc per project, BD-25 or BD-50: no splitting over several discs.
* HDMV navigation only: no BD-J, no pop-up menu over a movie, no random or shuffled playback.
* No region code and no copy protection, which a disc you burn does not need.

**The picture**

* **HDR is not converted.** A video in HDR (HDR10, HLG, Dolby Vision: what recent phones film by default)
  is encoded as a standard (SDR) video without converting its colors: they come out pale or dull. Film in
  SDR, or convert the video first, for instance with an ffmpeg built with zimg (the "full" builds of
  gyan.dev are):

  ```text
  ffmpeg -i hdr.mov -vf "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p" -c:v libx264 -crf 16 -c:a copy sdr.mkv
  ```

* Interlaced videos are encoded without deinterlacing
  ([Video and audio](02-video-and-audio.md#interlaced-videos)).
* The copy without re-encoding takes only H.264 at 1920 × 1080, progressive, 23.976 frames per second.

**The sound**

* Every track on the disc is AC-3 (Dolby Digital), 5.1 at most: no LPCM, DTS, Dolby TrueHD or DTS-HD on the
  disc. A lossless track is turned into AC-3.

**The subtitles**

* No DVD (VobSub) or television (DVB) picture subtitles, no PGS made for another picture size, no file in
  another format than SRT; 32 tracks per title at most.
* The look is one for the whole disc: three sizes, white or yellow, a black outline.

**The menus**

* 1920 × 1080 only; one page per menu; no time-out.
* No video background yet: the background color is used.
* No real thumbnail on a button yet: a play sign holds its place.
* No sound on the buttons, no animated buttons.
* Music is experimental.

**The interface**

* On a computer, the name of the disc, its frame rate and what it does when it is put in have no field yet
  ([Files and settings](06-files-and-settings.md#settings-the-interface-does-not-show-yet)).
* On Android: no simulation, no burning, no templates of your own, no selection of several items, no
  copy and paste between menus.

## Known problems of 1.2.6

* **Menu music**: the fix of 1.0.0 for the moment of black and the lost selection was played without
  fault on the Panasonic DP-UB150, and waits to be played on the LG BD350, the player that showed it.
* **PGS tracks taken from a video**: the fix of 1.1.1 waits to be played on the Panasonic DP-UB150, the
  player that did not show them.
* **macOS 13 and 14**: the macOS applications are built for them since 1.2.0, and no Mac that old has
  started them yet ([Systems](#systems)).
* **A video whose sound starts before its picture** (seen with an MPEG-TS file, as a television capture
  can be): the build counts the chapters and the end of the video from the start of the sound. With a
  sound 0.7 s ahead, each chapter started 0.7 s before the picture that the chapter editor showed, and
  the last 0.7 s of the picture was not on the disc. An MP4 file with such a sound loses the end of its
  picture in the same way; its chapters are right. A Matroska file is not concerned.
* **A PGS track of a video is judged by the size of the video**, not by the size that the track was
  drawn for: the track of a film cropped to 1920 × 800 is refused although it was drawn for 1920 × 1080,
  and a track drawn for 1280 × 720 in a 1920 × 1080 video is written as it is
  ([Subtitles](03-subtitles.md)).
* **`bdstyler-cli inspect` of a disc folder whose path is longer than about 245 characters** (Windows)
  reports what libbluray could not open as a fault of the disc.
* **Android: a border wider than a side of its element is cut at the box of the element** in the menu
  shown while it is edited. The compiled disc has the whole border, as the computer shows it.
* **The modern main window cannot be made lower than 616 points** (702 to 747 wide according to the language,
  724 in French; the legacy window, 275 high and 529 wide; Segoe UI at 9 points): on a screen that leaves it
  less than 616 points of height, its bottom is below the screen ([Screens](#screens)).
* **On the smallest screens, with large text, the window of a burn or of a check that has ended can still be a
  few pixels too high**: on a simulated screen of 911 × 512 points with the text at 11.25 points it is 7 px
  too high after a burn and 27 px after a check, the log being at the five lines that it keeps at the least
  (the frame of a real window comes on top), so that its bottom buttons can be partly below the screen. At 9
  points, and on every other screen that was tried, it holds ([Screens](#screens)).

The [CHANGELOG](../../CHANGELOG.md) lists what each release changed, and the
[issues](https://github.com/pprriieeuurr/BDStyler/issues) of the project what is known since.

Next: [Android in depth](11-android.md).
